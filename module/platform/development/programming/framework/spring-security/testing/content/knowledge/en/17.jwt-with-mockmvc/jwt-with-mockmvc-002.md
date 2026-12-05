# Customizing Subject, Header, and Claims in a Mock Jwt

> **Chapter:** JWT with MockMvc  
> **Module:** `SPRING_SECURITY_TESTING` — verifying authentication, authorization, and HTTP protection with `spring-security-test` on Servlet and Reactive applications. This lesson guides you through building mock JWTs with per-scenario subjects, JOSE headers, and claims to test a resource server with `MockMvc`.

## 1. Why Customize Jwt in Tests?

A request to a resource server is typically authenticated from a Bearer token. After the decoder accepts the token, the application may read several attributes:

- `sub` identifies the subject, usually a user or service account.
- `iss` indicates the issuer that minted the token.
- `aud` identifies the API or group of APIs the token is intended for.
- `exp` and `iat` represent the expiration time and issued-at time.
- `scope` or `scp` describes OAuth2 scope permissions.
- `tenant_id`, `roles`, `groups`, or custom claims carry business data provided by a trusted issuer.
- JOSE headers such as `kid`, `typ`, and `alg` describe token metadata in the header section.

In authorization testing, we often want to vary individual attributes without creating a genuinely signed token for every case. The `jwt()` helper in `spring-security-test` lets you construct a mock `Jwt` and attach a `JwtAuthenticationToken` to the `MockMvc` request.

Example:

```java
mvc.perform(get("/api/reports")
        .with(jwt().jwt(jwt -> jwt
            .subject("partner-42")
            .claim("tenant_id", "acme")
            .claim("scope", "reports.read"))))
    .andExpect(status().isOk());
```

This test can verify policies that use the principal's subject, tenant, or scope. It does not need to send a signed compact JWT in an HTTP header.

Key distinctions to keep in mind:

- **Mock JWT:** a `Jwt` object created in the test; the test controls headers and claims.
- **Real JWT:** a token string sent in `Authorization: Bearer ...` and verified by `JwtDecoder`.
- **Mock authentication:** `jwt()` supplies authentication to the request to test post-authentication logic.
- **Real authentication:** the Bearer filter reads the token, the decoder/validators verify the token, and the converter maps authorities.

This lesson focuses on building `Jwt` objects with the right data for each test scenario and understanding the boundaries of that evidence.

## 2. Distinguishing JOSE Headers from Claims

A JWS compact JWT typically consists of three parts: header, payload, and signature. JWE has a different compact structure. Both the header and payload of a JWS contain JSON data, but serve different purposes.

```text
BASE64URL(header) . BASE64URL(payload) . signature

Header:
  alg, kid, typ, ...

Claims / payload:
  iss, sub, aud, exp, iat, jti, scope, tenant_id, ...
```

| Component | Example | Role |
|---|---|---|
| JOSE header `alg` | `RS256` | Signing algorithm declared in the token |
| JOSE header `kid` | `rsa-test-01` | Key identifier hint in a JWKS/key set |
| JOSE header `typ` | `JWT` | Token media/content type |
| Claim `iss` | `https://idp.example.test` | Issuer |
| Claim `sub` | `partner-42` | Subject |
| Claim `aud` | `["reports-api"]` | Audience |
| Claim `exp` | Future/past timestamp | Expiration timestamp |
| Claim `scope` | `reports.read reports.export` | Scope |
| Claim `tenant_id` | `acme` | Tenant per the issuer's contract |

In Spring Security's `Jwt`:

- Headers are read via `jwt.getHeaders()` or `jwt.getHeaders().get("kid")`.
- Claims are read via `jwt.getClaims()`, `jwt.getClaim("tenant_id")`, or accessors such as `getSubject()`, `getIssuer()`, `getAudience()`, and `getExpiresAt()`.
- `sub` is not a header; `kid` is not a claim.
- Setting the `alg` header or `iss` claim on a mock object does not prove that the signature or issuer was verified.

A common test mistake is putting `kid` in the payload when testing header-reading code, or putting `tenant_id` in the header and expecting the controller to read it as a claim. Put data in the section the application actually uses.

## 3. Jwt.Builder Structure and Two Ways to Pass It to jwt()

`SecurityMockMvcRequestPostProcessors.jwt()` supports creating an authentication with a default JWT or accepting a custom-built JWT.

First approach: configure the builder via a consumer:

```java
mvc.perform(get("/api/reports")
        .with(jwt().jwt(jwt -> jwt
            .subject("partner-42")
            .claim("tenant_id", "acme")
            .claim("scope", "reports.read"))))
    .andExpect(status().isOk());
```

Second approach: construct the `Jwt` object beforehand and pass it in:

```java
Jwt mockToken = Jwt.withTokenValue("mock-token")
    .header("alg", "none")
    .subject("partner-42")
    .claim("tenant_id", "acme")
    .claim("scope", "reports.read")
    .issuedAt(Instant.parse("2026-01-01T00:00:00Z"))
    .expiresAt(Instant.parse("2027-01-01T00:00:00Z"))
    .build();

mvc.perform(get("/api/reports")
        .with(jwt().jwt(mockToken)))
    .andExpect(status().isOk());
```

Common fluent methods on `Jwt.Builder`:

| Method | Data set |
|---|---|
| `header(name, value)` | A single JOSE header |
| `headers(consumer)` or equivalent builder header operation | Multiple headers |
| `claim(name, value)` | A single claim |
| `claims(consumer)` | Update multiple claims |
| `subject(value)` | `sub` claim |
| `issuer(uri)` | `iss` claim |
| `audience(list)` | `aud` claim |
| `issuedAt(instant)` | `iat` claim |
| `expiresAt(instant)` | `exp` claim |
| `id(value)` | `jti` claim |

API names and overloads must match the Spring Security version used by your project. The examples above use common fluent methods on `Jwt.Builder`.

`tokenValue("mock-token")` only sets the token string stored on the object. It does not sign anything, does not produce a valid compact JWT, and does not cause a decoder to verify any signature.

## 4. Customizing Subject and the Meaning of Principal Name

`sub` is the JWT's subject. With the default `JwtAuthenticationToken`, the authentication name is typically taken from the subject claim. Therefore, changing the subject can change the result of `Authentication.getName()`.

Example:

```java
@Test
void subjectBecomesAuthenticationName() throws Exception {
    mvc.perform(get("/api/me")
            .with(jwt().jwt(jwt -> jwt
                .subject("partner-42")
                .claim("tenant_id", "acme"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.subject").value("partner-42"));
}
```

Controller:

```java
@GetMapping("/api/me")
Map<String, String> me(Authentication authentication) {
    JwtAuthenticationToken jwtAuth =
        (JwtAuthenticationToken) authentication;

    return Map.of(
        "subject", jwtAuth.getName(),
        "tenant", jwtAuth.getToken().getClaimAsString("tenant_id")
    );
}
```

You can verify the authentication state using a matcher:

```java
mvc.perform(get("/api/me")
        .with(jwt().jwt(jwt -> jwt.subject("partner-42"))))
    .andExpect(authenticated().withUsername("partner-42"));
```

Notes:

- `@AuthenticationPrincipal Jwt jwt` receives the `Jwt` object as the principal in the resource server flow.
- `Authentication.getName()` typically defaults to the `sub` claim of `JwtAuthenticationToken`.
- An application may configure a different claim as the principal name via a converter. In that case, do not assume the username is always `sub`.
- If the code uses a custom principal instead of `Jwt`, test the exact principal type the application actually produces.

## 5. Customizing JOSE Headers

Headers can be added via `header(name, value)` when building the JWT:

```java
mvc.perform(get("/api/me")
        .with(jwt().jwt(jwt -> jwt
            .subject("partner-42")
            .header("kid", "rsa-test-01")
            .header("typ", "JWT")
            .claim("scope", "reports.read"))))
    .andExpect(status().isOk());
```

A controller or service can read headers via `Jwt.getHeaders()` if the application has a legitimate use case. Normally `kid` is used for key selection when the decoder processes a signed token; business code should not use arbitrary headers as a source of permissions.

### The alg Header in a Mock JWT

A test object might have headers like:

```java
Jwt token = Jwt.withTokenValue("mock-token")
    .header("alg", "RS256")
    .header("kid", "test-key-01")
    .subject("partner-42")
    .claim("scope", "reports.read")
    .build();
```

This **does not mean the token was signed with RS256**. The header is merely data in the object. You cannot use this example to test signing algorithms, key selection, signature verification, or the decoder's algorithm allow-list.

If you want to verify that `kid` actually selects the right public key, generate a compact token signed with a test private key, configure an appropriate JWKS/key source, and send a Bearer header through a real decoder.

## 6. Customizing Standard Claims

Standard claims are typically supplied via fluent methods to preserve their expected data types:

```java
Jwt token = Jwt.withTokenValue("mock-token")
    .header("alg", "none")
    .subject("partner-42")
    .issuer(URI.create("https://idp.example.test"))
    .audience(List.of("reports-api"))
    .issuedAt(Instant.parse("2026-11-25T08:00:00Z"))
    .expiresAt(Instant.parse("2026-11-25T09:00:00Z"))
    .id("jwt-test-100")
    .claim("scope", "reports.read")
    .build();
```

| Claim | Common Accessor | Meaning |
|---|---|---|
| `iss` | `getIssuer()` | Issuer URI |
| `sub` | `getSubject()` | Subject |
| `aud` | `getAudience()` | Audience list |
| `exp` | `getExpiresAt()` | Expiration instant |
| `iat` | `getIssuedAt()` | Issued-at instant |
| `jti` | `getId()` | JWT identifier |
| Custom | `getClaim(name)` | Claim by name |

You can use `claim("custom_name", value)` for custom data. For standard claims, fluent methods clearly express intent and expected data types.

### Pinning Timestamps in Tests

Avoid using `Instant.now()` arbitrarily in tests for time-independent policies. Dynamic timestamps make tests harder to reproduce and can introduce flakiness around expiration boundaries.

Use fixed instants or a controlled `Clock` if business code actually reads the current time. However, remember that a mock JWT via `jwt()` does not run an expiration validator automatically; expiration tests must go through a real decoder.

## 7. Customizing Custom Claims

Custom claims typically describe tenant, organization, groups, data region, or business attributes:

```java
mvc.perform(get("/api/partner/profile")
        .with(jwt().jwt(jwt -> jwt
            .subject("partner-42")
            .claim("tenant_id", "acme")
            .claim("partner_type", "reseller")
            .claim("region", "south")
            .claim("account_status", "ACTIVE"))))
    .andExpect(status().isOk());
```

Some common data types:

| Type | Example | Used when |
|---|---|---|
| String | `"acme"` | ID, code, status |
| Number | `3` or `125000` | Quota, tier |
| Boolean | `true` | Contract flags |
| List | `List.of("REPORT_READ", "EXPORT")` | Collection-style groups or scopes |
| Map | `Map.of("region", "south")` | Schema-nested claims |
| Instant | Use fluent `issuedAt`/`expiresAt` for standard timestamps | `iat`/`exp` |

The final claims must match the data types expected by the converter, controller, and policy. A `tenant_id` claim expected to be a string but supplied as a number in a test can lead to different behavior; do not check only response status while ignoring data types.

### Nested Claims

For example, if the issuer sends:

```json
{
  "sub": "partner-42",
  "organization": {
    "tenant": "acme",
    "region": "south"
  }
}
```

You can build:

```java
mvc.perform(get("/api/partner/profile")
        .with(jwt().jwt(jwt -> jwt
            .subject("partner-42")
            .claim("organization", Map.of(
                "tenant", "acme",
                "region", "south")))))
    .andExpect(status().isOk());
```

If a policy reads nested claims, also test cases where keys are missing or values have the wrong type. Do not assume claims are always complete just because the issuer normally sends them; boundary tests help catch null dereferences or fail-open bugs.

## 8. Using claims(consumer) to Build Multiple Claims

When there are many claims, you can group them inside a consumer instead of chaining many `claim` calls:

```java
mvc.perform(get("/api/reports")
        .with(jwt().jwt(jwt -> jwt
            .subject("partner-42")
            .claims(claims -> {
                claims.put("tenant_id", "acme");
                claims.put("scope", "reports.read reports.export");
                claims.put("partner_type", "reseller");
            }))))
    .andExpect(status().isOk());
```

This is useful when fixtures are built from test data or when claims need to be removed or modified in one block. Keep each fixture concise and include only claims relevant to the scenario.

Helper example:

```java
private static RequestPostProcessor partnerJwt(
        String subject,
        String tenant,
        String scope) {

    return jwt().jwt(jwt -> jwt
        .subject(subject)
        .claim("tenant_id", tenant)
        .claim("scope", scope));
}
```

Using the helper:

```java
mvc.perform(get("/api/reports")
        .with(partnerJwt("partner-42", "acme", "reports.read")))
    .andExpect(status().isOk());
```

Helpers should be named after business roles such as `partnerReaderJwt` or `tenantAdminJwt`, avoiding generic names like `defaultJwt` when different policies require different claims.

## 9. Distinguishing Absent, Null, Empty, and Wrong-Type Claims

These are distinct cases that can change authorization decisions:

| State | Example | What to verify |
|---|---|---|
| Absent claim | `tenant_id` omitted | How does the policy handle a missing tenant? |
| Null claim value | `tenant_id = null` if fixture/API permits | Does it fail closed? |
| Empty string | `tenant_id = ""` | Is it treated as a valid tenant? |
| Whitespace string | `tenant_id = " "` | Is it normalized/validated? |
| Wrong type | `tenant_id = 123` | Do the converter/policy handle it safely? |
| Non-existent value | `tenant_id = "unknown"` | Does it accidentally access default data? |

To create a null claim, do not use `Map.of` because Java disallows null values; use the consumer:

```java
mvc.perform(get("/api/reports")
        .with(jwt().jwt(jwt -> jwt
            .subject("partner-42")
            .claims(claims -> claims.put("tenant_id", null)))))
    .andExpect(status().isForbidden());
```

Expecting `403` is only appropriate if the endpoint's policy specifies that missing/null tenants are forbidden. If the API intentionally returns `404` to hide resource existence, assert that status per contract.

In application code, distinguish `containsClaim("tenant_id")` from `getClaimAsString("tenant_id")` returning null. Never fall back a missing claim to a default tenant such as `public` or a system tenant without an explicit policy.

## 10. Scope Claims: String, scp Collection, and Authorities

With the common default configuration, scopes in a string `scope` claim are whitespace-delimited and converted to authorities prefixed with `SCOPE_`:

```java
mvc.perform(get("/api/reports")
        .with(jwt().jwt(jwt -> jwt
            .subject("partner-42")
            .claim("scope", "reports.read reports.export"))))
    .andExpect(status().isOk());
```

Expected authorities include `SCOPE_reports.read` and `SCOPE_reports.export` when using the corresponding default converter.

Another issuer might emit a collection-style `scp` claim:

```java
mvc.perform(get("/api/reports")
        .with(jwt().jwt(jwt -> jwt
            .subject("partner-42")
            .claim("scp", List.of("reports.read", "reports.export")))))
    .andExpect(status().isOk());
```

The actual mapping depends on `JwtGrantedAuthoritiesConverter`/custom converters and how `jwt()` constructs the authentication. If a test needs to verify custom production mapping, do not just assign final authorities via `authorities(...)`. Write converter unit tests and integration tests with real Bearer tokens passing through the configured decoder/converter.

### Setting Authorities Directly

`jwt().authorities(...)` lets you grant specific authorities directly:

```java
mvc.perform(get("/api/admin/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("REPORT_ADMIN"))))
    .andExpect(status().isOk());
```

This isolates authorization policy testing. It does not prove that `roles`, `groups`, or `scope` claims are properly converted into `REPORT_ADMIN`.

## 11. How Headers and Claims Can Be Read in Controllers

If a controller receives `Jwt` via `@AuthenticationPrincipal`, it can read headers and claims:

```java
@GetMapping("/api/token-info")
Map<String, Object> tokenInfo(@AuthenticationPrincipal Jwt jwt) {
    return Map.of(
        "subject", jwt.getSubject(),
        "tenant", jwt.getClaimAsString("tenant_id"),
        "keyId", String.valueOf(jwt.getHeaders().get("kid"))
    );
}
```

Test:

```java
mvc.perform(get("/api/token-info")
        .with(jwt().jwt(jwt -> jwt
            .subject("partner-42")
            .header("kid", "test-key-01")
            .claim("tenant_id", "acme"))))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.subject").value("partner-42"))
    .andExpect(jsonPath("$.tenant").value("acme"))
    .andExpect(jsonPath("$.keyId").value("test-key-01"));
```

This example only illustrates how the `Jwt` object exposes headers and claims. In production APIs, do not return internal token metadata solely for testing. If `kid` is not necessary public data, verify it at the converter/decoder layer or in component tests rather than exposing it in user responses.

**Never use JOSE headers for business authorization.** `kid` only identifies a key, `alg` describes the algorithm, and `typ` describes the token type. Never allow admin operations just because a header contains `typ = "admin"` or a special `kid`.

## 12. Using Mock Jwt in @WebMvcTest

`@WebMvcTest` loads an MVC slice. When testing resource server authorization, include the security configuration under test in the context and ensure filters are applied.

Example:

```java
@WebMvcTest(ReportController.class)
@Import(ApiSecurityConfiguration.class)
class ReportClaimsMvcTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    JwtDecoder jwtDecoder;

    @Test
    void reportReaderFromAcmeCanRead() throws Exception {
        mvc.perform(get("/api/reports")
                .with(jwt().jwt(jwt -> jwt
                    .subject("partner-42")
                    .claim("tenant_id", "acme")
                    .claim("scope", "reports.read"))))
            .andExpect(status().isOk());
    }

    @Test
    void writerScopeCannotRead() throws Exception {
        mvc.perform(get("/api/reports")
                .with(jwt().jwt(jwt -> jwt
                    .subject("partner-42")
                    .claim("tenant_id", "acme")
                    .claim("scope", "reports.write"))))
            .andExpect(status().isForbidden());
    }
}
```

In some web slices, a `JwtDecoder` bean may need to be present for resource server configuration to initialize; you can provide a mock bean if the tests only use `jwt()` and do not test the decoder. The `jwt()` request post-processor constructs authentication directly and does not call the mock decoder.

In Spring Framework versions supporting `@MockitoBean`, use that annotation; older projects can use the corresponding mock-bean annotation. Do not use `addFilters = false` and do not replace the security configuration with `permitAll()`.

## 13. Using Jwt Fixtures in @SpringBootTest

When you need a broader application context, use `@SpringBootTest` and `@AutoConfigureMockMvc`:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReportTenantJwtIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void acmePartnerReadsAcmeReport() throws Exception {
        mvc.perform(get("/api/reports/R-100")
                .with(jwt().jwt(jwt -> jwt
                    .subject("partner-42")
                    .claim("tenant_id", "acme")
                    .claim("scope", "reports.read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.tenant").value("acme"));
    }

    @Test
    void betaPartnerCannotReadAcmeReport() throws Exception {
        mvc.perform(get("/api/reports/R-100")
                .with(jwt().jwt(jwt -> jwt
                    .subject("partner-99")
                    .claim("tenant_id", "beta")
                    .claim("scope", "reports.read"))))
            .andExpect(status().isForbidden());
    }
}
```

This example assumes the tenant policy actually uses the `tenant_id` claim and report `R-100` belongs to `acme`. If a service checks the tenant, that service and policy must be real components in the test; mocking the repository is only appropriate when unit-testing the policy. If you want to prove database queries include a tenant filter, run an integration test against a test database.

`@SpringBootTest` does not turn a mock JWT into a real token. It only widens the application context scope.

## 14. Testing Custom Claims with Method Security

Method security can use authorities or invoke a policy bean to inspect claims/tenants. Example service protected by an authority:

```java
@Service
class PartnerReportService {

    @PreAuthorize("hasAuthority('SCOPE_reports.read')")
    public String read() {
        return "partner-report";
    }
}
```

MockMvc test:

```java
mvc.perform(get("/partner/reports")
        .with(jwt().jwt(jwt -> jwt
            .subject("partner-42")
            .claim("scope", "reports.read"))))
    .andExpect(status().isOk());

mvc.perform(get("/partner/reports")
        .with(jwt().jwt(jwt -> jwt
            .subject("partner-42")
            .claim("scope", "reports.write"))))
    .andExpect(status().isForbidden());
```

To verify `@PreAuthorize`, the service must be a real Spring-managed bean, method security must be enabled, and the controller must call it through its proxy. If the service is mocked, annotations on the implementation do not run.

For complex tenant policies, you can use a policy bean:

```java
@PreAuthorize("@tenantPolicy.canRead(authentication, #tenantId)")
public Report read(String tenantId) {
    return repository.load(tenantId);
}
```

The test must construct valid/invalid tenant claims, invoke the real service through its proxy, and verify dependencies. If the expression reads `JwtAuthenticationToken.getToken()` or a custom principal, the fixture must supply the exact authentication type and claims.

## 15. What Customizing Jwt Does Not Prove

Even though you can customize `alg`, `kid`, `iss`, `aud`, `exp`, and `iat`, the helper still builds a `Jwt` object inside the test request. It does not replace the decoder.

| What you want to prove | Is customizing Jwt with `jwt()` enough? | Additional evidence needed |
|---|---|---|
| Controller reads `sub` correctly | Yes | Body/principal assertions |
| Policy uses `tenant_id` correctly | Possibly, if the real policy executes | Different tenant fixtures and integration tests |
| Matcher requires the right scope | Yes | Sufficient and insufficient scope cases |
| Custom converter maps `roles` | No if the helper sets authorities directly; the converter must be tested | Converter unit test + integration wiring |
| `kid` selects the right public key | No | Real signed token, JWKS/key source, and real decoder |
| `alg` is allow-listed properly | No | Signed token through real decoder with configured algorithm |
| `exp` is validated | No | Real expired signed token through decoder/validators |
| `iss` is verified | No | Real decoder and issuer validator |
| `aud` is verified | No | Configured audience validator and real token |
| Bearer header is parsed | No | Request `Authorization` header through the filter chain |
| Token revocation/introspection | No | Real introspection/revocation mechanism |

A claim having a "valid" value in a mock object does not mean an issuer signed or validated that claim. Use precise terminology in reports: **authorization test with a mock JWT principal**, rather than calling it token authentication testing.

## 16. Testing Real JWTs with MockMvc When the Decoder Is the Target

When you need to verify signatures, issuer, audience, or expiration, create a compact JWT signed with a test private key and send a Bearer header:

```java
mvc.perform(get("/api/reports")
        .header(HttpHeaders.AUTHORIZATION,
            "Bearer " + signedAccessToken))
    .andExpect(status().isOk());
```

Minimal test design:

- Valid token: valid signature, issuer, audience, unexpired, and sufficient scope.
- Insufficient-scope token: authentication succeeds, but authorization is denied.
- Expired token: valid signature, but `exp` is in the past.
- Wrong-issuer token: valid signature, but `iss` is untrusted.
- Wrong-audience token: valid signature and issuer, but `aud` does not include the API audience.
- Bad signature or unknown `kid`: rejected by the decoder.

If you want to specifically test audience validation, the application must configure an audience validator. Default validators should not be assumed to validate every custom claim automatically. Every test suite should include a positive control to avoid false confidence when the decoder rejects all tokens.

## 17. Parameterized Tests for Subject, Tenant, and Claim Variants

You can use `@MethodSource` to test multiple tenants/subjects:

```java
static Stream<Arguments> tenantCases() {
    return Stream.of(
        Arguments.of("partner-42", "acme", 200),
        Arguments.of("partner-99", "beta", 403),
        Arguments.of("partner-00", "", 403)
    );
}

@ParameterizedTest
@MethodSource("tenantCases")
void reportAccessUsesTenantClaim(
        String subject,
        String tenant,
        int expectedStatus) throws Exception {

    mvc.perform(get("/api/reports/R-100")
            .with(jwt().jwt(jwt -> jwt
                .subject(subject)
                .claim("tenant_id", tenant)
                .claim("scope", "reports.read"))))
        .andExpect(status().is(expectedStatus));
}
```

This example assumes report `R-100` belongs to tenant `acme` and the policy returns `403` for empty or mismatched tenants. If the API hides resources, `404` may be used per contract.

When testing multiple claim variants, avoid changing subject, tenant, scope, and state simultaneously if the goal is isolating a single condition. Paired tests that differ by only one claim help confirm why a policy made its decision.

## 18. Common Mistakes When Customizing Subject, Headers, and Claims

| Mistake | Consequence | Correct approach |
|---|---|---|
| Treating `kid` as a claim | Code reading headers does not find the value | Use `header("kid", ...)` |
| Treating `sub` as a header | Principal name is not set as expected | Use `subject(...)` or the `sub` claim |
| Setting `alg = RS256` and concluding the token is signed | No signature is actually verified | Send a genuinely signed compact token through a decoder |
| Using `jwt()` to test `exp` | Expiration validator does not run | Send a real token through a decoder |
| Setting `authorities(...)` and concluding scope mapping works | Converter is not proven | Unit-test the converter and run a real-token integration test |
| Testing only valid claims | Policy may fail open when claims are missing | Test absent/null/empty/wrong-type claims |
| Using a tenant claim sent by the client in the request body | Does not prove tenant identity from issuer/principal | Read tenant from the verified JWT principal |
| Using `Instant.now()` making tests time-dependent | Tests become flaky | Use fixed instants or a controlled `Clock` |
| Using the default principal when the controller needs `Jwt` | Wrong principal type or missing claims | Build a `Jwt` with the required subject/claims |
| Bundling multiple changes in one test | Unclear which claim changed the decision | Vary one factor per case |
| Asserting only HTTP status | Misses wrong subject/body/tenant bugs | Assert principal, response, and data |
| Returning all claims in responses | May leak token data | Expose only permitted fields |

## 19. Practice Exercise: Multi-Tenant Partner JWT

A resource server provides:

- `GET /partner/reports/{id}` requires the `reports.read` scope.
- Reports belong to an owning tenant.
- JWTs contain `sub`, `iss`, `aud`, `exp`, `scope`, and `tenant_id`.
- Some partners have `partner_type` and `region` claims for custom policies.
- A custom converter maps the `roles` claim to admin authorities.

Write tests for:

1. **Subject:** change `sub` and verify `Authentication.getName()`/principal per contract.
2. **Header:** set `kid`/`typ` and verify header-reading code if applicable; explain why headers must not be used for authorization.
3. **Standard claims:** set issuer, audience, issuedAt, expiresAt, and id with proper data types.
4. **Custom claims:** set tenant, partner type, and region, and test the policy.
5. **Boundary claims:** missing tenant, null, empty, wrong type, and non-existent tenant all fail closed.
6. **Scope:** sufficient scope is allowed; missing scope is rejected.
7. **Converter:** unit-test `roles` claim to authority mapping, and integration-test that the converter is wired into the resource server.
8. **Decoder:** real tokens with bad signature, expired timestamp, or wrong issuer/audience are rejected; a positive-control valid token is accepted.
9. **Tenant isolation:** same scope with a different tenant cannot read another tenant's report.
10. **Side effects:** a token lacking permissions or with the wrong tenant does not invoke export/gateway calls and does not create files.

For each test, note which part uses `jwt()`, which part must send a real Bearer token, which components execute for real, and what the test does not prove.

**Completion criteria:** You can build mock JWTs with properly typed subject, JOSE headers, standard claims, and custom claims; clearly distinguish claims read by controllers/policies from authorities generated by converters; and avoid confusing mock `Jwt` objects with signed tokens. That makes `jwt()` a precise tool for MockMvc authorization tests while decoder integration tests handle real JWT credential verification.
