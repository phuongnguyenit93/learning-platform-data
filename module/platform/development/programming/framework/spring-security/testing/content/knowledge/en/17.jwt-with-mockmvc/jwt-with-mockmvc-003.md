# scope, scp, and Default Mapping to Authorities

> **Chapter:** JWT with MockMvc  
> **Module:** `SPRING_SECURITY_TESTING` — verifying authentication, authorization, and HTTP protection with `spring-security-test` on Servlet and Reactive applications. This lesson focuses on how JWT `scope`/`scp` claims are converted into `GrantedAuthority` instances and how to test that mapping with `MockMvc`.

## 1. From Scopes in a Token to Authorities Checked by Spring Security

OAuth2 access tokens typically contain scopes describing the actions a client is permitted to perform. For example, a partner token has:

```json
{
  "sub": "partner-42",
  "scope": "reports.read reports.export",
  "tenant_id": "acme"
}
```

A Spring Security application usually does not compare the raw `scope` string directly in every rule. The resource server converts scopes into `GrantedAuthority` instances and uses them in request authorization or method security.

With the default converter, the mapping is typically:

| Scope in JWT | Authority in Spring Security |
|---|---|
| `reports.read` | `SCOPE_reports.read` |
| `reports.export` | `SCOPE_reports.export` |
| `orders.read` | `SCOPE_orders.read` |

Thus, a rule can be written as:

```java
.requestMatchers(HttpMethod.GET, "/api/reports")
    .hasAuthority("SCOPE_reports.read")
```

Or in method security:

```java
@PreAuthorize("hasAuthority('SCOPE_reports.export')")
public ExportJob exportReports() {
    // ...
}
```

The key point is that **a scope and an authority are not the same string**. The scope is data in the token; the authority is the permission Spring Security uses after the conversion step.

This lesson helps you:

- Understand how `scope` and `scp` claims are commonly represented.
- Know how the default `JwtGrantedAuthoritiesConverter` selects claims and adds the `SCOPE_` prefix.
- Use `jwt()` in MockMvc to verify that scopes map to authorities.
- Distinguish claim-driven mapping tests from tests that assign authorities directly.
- Recognize when a custom converter is needed and when to test with a real Bearer token.

## 2. Two Common Claim Formats: scope and scp

Issuers do not necessarily use the same claim name or the same data type.

### String scope Claim

A common format is a space-delimited scope string:

```json
{
  "scope": "reports.read reports.export orders.read"
}
```

Each entry is an individual scope. With the default converter, the delimiter is a space, resulting in three authorities:

- `SCOPE_reports.read`
- `SCOPE_reports.export`
- `SCOPE_orders.read`

Do not include the `SCOPE_` prefix inside the scope value on the issuer side if the application also uses the default prefix. If the claim already contains `SCOPE_reports.read`, the converter could produce `SCOPE_SCOPE_reports.read`.

### Collection scp Claim

Some identity providers use an array-style `scp` claim:

```json
{
  "scp": [
    "reports.read",
    "reports.export"
  ]
}
```

Each element of the collection is converted into an authority. Use the collection form when that is the token schema defined by the issuer; do not change the claim's data type just to make tests more convenient.

### Data Type Is Part of the Contract

| Claim | Common format | Example |
|---|---|---|
| `scope` | Space-delimited string | `"reports.read reports.export"` |
| `scp` | Collection of strings | `["reports.read", "reports.export"]` |

Spring Security's default converter recognizes both `scope` and `scp` claim names; whether the value is a string or a collection, it creates the corresponding authorities. Keep the exact schema that your application's issuer actually issues.

## 3. How Does the Default JwtGrantedAuthoritiesConverter Work?

`JwtGrantedAuthoritiesConverter` is the standard converter used to translate scopes in a JWT into a collection of `GrantedAuthority`.

Key default rules:

1. Look for well-known authorities claims: `scope` or `scp`.
2. When no custom claim name is configured, the converter checks `scope` first and then `scp`.
3. If the value is a string, the converter splits it using the default space delimiter.
4. If the value is a collection, the converter processes each element.
5. Each value is turned into a `SimpleGrantedAuthority` with the default `SCOPE_` prefix.

Example:

```text
JWT claim:
  scope = "reports.read reports.export"

JwtGrantedAuthoritiesConverter:
  "reports.read"   -> SCOPE_reports.read
  "reports.export" -> SCOPE_reports.export
```

If a token contains both `scope` and `scp`, the default converter picks the first present claim in its known claim-name order (by default, `scope` before `scp`). Avoid issuing tokens containing both claims with conflicting contents. Align the schema with the issuer so one party does not assume read permission while the converter selects the other claim.

If the `scope` claim is present but empty, do not expect the converter to automatically skip it and fall back to `scp`. That case must be handled per the token contract and tested explicitly.

### Scopes Do Not Automatically Become Roles

The default converter prepends `SCOPE_`, not `ROLE_`. Therefore:

- `hasAuthority("SCOPE_reports.read")` matches the default authority.
- `hasRole("reports.read")` typically checks `ROLE_reports.read` and does not match the authority above.
- `hasAuthority("reports.read")` also does not match if the default prefix is still active.

Write matchers using the exact authority name after conversion.

## 4. Configuring a Resource Server with Default Mapping

If custom mapping is not needed, the resource server configuration can use the default JWT support:

```java
@Configuration
@EnableWebSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/reports")
                    .hasAuthority("SCOPE_reports.read")
                .requestMatchers(HttpMethod.POST, "/api/reports/export")
                    .hasAuthority("SCOPE_reports.export")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
            )
            .build();
    }
}
```

With this configuration, the resource server uses the default `JwtAuthenticationConverter` and `JwtGrantedAuthoritiesConverter` to build authorities from scope claims.

An illustrative controller:

```java
@RestController
class ReportController {

    @GetMapping("/api/reports")
    Map<String, String> reports() {
        return Map.of("reportId", "R-100");
    }

    @PostMapping("/api/reports/export")
    ResponseEntity<Void> export() {
        return ResponseEntity.accepted().build();
    }
}
```

If the API uses a string `scope`, a token with `reports.read` accesses GET. A token with only `reports.export` cannot read reports. For POST export, the corresponding authority is `SCOPE_reports.export`.

The examples omit decoder/JWKS configuration to focus on authorization. In a real application, the resource server also needs configuration for key retrieval and token validation per issuer, audience, and system policies.

## 5. Using jwt() to Test scope Claims via MockMvc

`SecurityMockMvcRequestPostProcessors.jwt()` creates a mock JWT authentication for the request. When using the builder to set the `scope` claim without overriding authorities, the helper uses the default converter to build authorities for the test authentication.

Example:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReportScopeAuthorizationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void reportReadScopeCanRead() throws Exception {
        mvc.perform(get("/api/reports")
                .with(jwt().jwt(jwt -> jwt
                    .subject("partner-42")
                    .claim("scope", "reports.read"))))
            .andExpect(status().isOk());
    }

    @Test
    void reportExportScopeCannotRead() throws Exception {
        mvc.perform(get("/api/reports")
                .with(jwt().jwt(jwt -> jwt
                    .subject("partner-42")
                    .claim("scope", "reports.export"))))
            .andExpect(status().isForbidden());
    }
}
```

These two tests form a control pair:

- Sufficient scope: request is permitted.
- Valid JWT authentication present, but wrong scope: request is denied with `403`.

This is an **authorization test with a mock JWT**. The test does not send a compact Bearer token and does not verify signature, issuer, audience, or expiration through a decoder.

### Inspecting the Generated Authorities

You can verify the authentication state in the MockMvc result:

```java
mvc.perform(get("/api/reports")
        .with(jwt().jwt(jwt -> jwt
            .subject("partner-42")
            .claim("scope", "reports.read"))))
    .andExpect(status().isOk())
    .andExpect(authenticated().withUsername("partner-42")
        .withAuthorities(
            new SimpleGrantedAuthority("SCOPE_reports.read")));
```

This assertion makes clear that the scope was converted into the authority expected by the policy. It still only verifies the authentication constructed by the helper in the test.

## 6. Testing Collection scp Claims

If the issuer emits `scp` as a collection, construct the same type in the mock JWT:

```java
@Test
void scpCollectionMapsToAuthorities() throws Exception {
    mvc.perform(get("/api/reports")
            .with(jwt().jwt(jwt -> jwt
                .subject("partner-42")
                .claim("scp", List.of(
                    "reports.read",
                    "reports.export")))))
        .andExpect(status().isOk())
        .andExpect(authenticated().withAuthorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"),
            new SimpleGrantedAuthority("SCOPE_reports.export")));
}
```

A missing-scope case:

```java
@Test
void scpWithoutReadScopeCannotReadReports() throws Exception {
    mvc.perform(get("/api/reports")
            .with(jwt().jwt(jwt -> jwt
                .subject("partner-42")
                .claim("scp", List.of("reports.export")))))
        .andExpect(status().isForbidden());
}
```

These tests are useful when the API accepts tokens from an issuer using `scp`. Ensure the claim is a collection of strings matching the expected schema; do not pass a JSON-serialized text string instead of a real collection in the `Jwt` object.

## 7. Multi-Valued Scopes and Independent Permission Checks

A token can carry multiple scopes. Each endpoint must verify the exact scope it requires; having one scope must not imply having all permissions.

Suppose:

| Token | Scope |
|---|---|
| T1 | `reports.read` |
| T2 | `reports.export` |
| T3 | `reports.read reports.export` |
| T4 | No scope |

Policy:

| Endpoint | T1 | T2 | T3 | T4 |
|---|---:|---:|---:|---:|
| `GET /api/reports` | Allow | Deny | Allow | Deny |
| `POST /api/reports/export` | Deny | Allow | Allow | Deny |

Parameterized test:

```java
static Stream<Arguments> reportReadCases() {
    return Stream.of(
        Arguments.of("reports.read", 200),
        Arguments.of("reports.export", 403),
        Arguments.of("reports.read reports.export", 200),
        Arguments.of("", 403)
    );
}

@ParameterizedTest
@MethodSource("reportReadCases")
void reportReadRequiresItsOwnScope(
        String scope,
        int expectedStatus) throws Exception {

    mvc.perform(get("/api/reports")
            .with(jwt().jwt(jwt -> jwt
                .subject("partner-42")
                .claim("scope", scope))))
        .andExpect(status().is(expectedStatus));
}
```

The empty-string case illustrates a mock token that is authenticated but lacks read authority. If you want to test an **absent claim**, build a separate JWT with neither `scope` nor `scp`; an empty claim and an absent claim are not necessarily equivalent for all custom converters.

## 8. Do Not Override Authorities When the Goal Is Testing Mapping

`jwt()` can set authorities directly:

```java
mvc.perform(get("/api/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

This is very useful if the only question is "does the policy allow the `SCOPE_reports.read` authority?". However, it skips converting claims into authorities.

Comparing the two approaches:

| How it is built | What is being tested | What is not proven |
|---|---|---|
| `jwt().jwt(jwt -> jwt.claim("scope", "reports.read"))` | Default claim-driven mapping in the helper and policy | Real decoder/token signature |
| `jwt().authorities(new SimpleGrantedAuthority("SCOPE_reports.read"))` | Authorization policy with granted authority | That the `scope` claim maps properly |
| Real Bearer token through decoder/converter | Authentication path and mapping configured in the app | Does not automatically cover workflows outside the test scope |

If a test is meant to verify the default `JwtGrantedAuthoritiesConverter`, set the claim and **do not call `authorities(...)`**.

## 9. Unit-Testing JwtGrantedAuthoritiesConverter Directly

You can test the converter independently without constructing HTTP requests:

```java
class JwtGrantedAuthoritiesConverterTest {

    private final JwtGrantedAuthoritiesConverter converter =
        new JwtGrantedAuthoritiesConverter();

    @Test
    void scopeStringCreatesPrefixedAuthorities() {
        Jwt jwt = Jwt.withTokenValue("test-token")
            .header("alg", "none")
            .subject("partner-42")
            .claim("scope", "reports.read reports.export")
            .build();

        Collection<GrantedAuthority> authorities =
            converter.convert(jwt);

        assertThat(authorities)
            .extracting(GrantedAuthority::getAuthority)
            .containsExactlyInAnyOrder(
                "SCOPE_reports.read",
                "SCOPE_reports.export");
    }

    @Test
    void scpCollectionCreatesPrefixedAuthorities() {
        Jwt jwt = Jwt.withTokenValue("test-token")
            .header("alg", "none")
            .subject("partner-42")
            .claim("scp", List.of("reports.read", "orders.read"))
            .build();

        Collection<GrantedAuthority> authorities =
            converter.convert(jwt);

        assertThat(authorities)
            .extracting(GrantedAuthority::getAuthority)
            .containsExactlyInAnyOrder(
                "SCOPE_reports.read",
                "SCOPE_orders.read");
    }
}
```

This unit test directly verifies the converter behavior of your Spring Security version. It does not prove the resource server has wired that converter into its filter chain. Therefore, combine:

1. Converter unit tests for conversion rules.
2. MockMvc tests for claim-based authorization.
3. Integration tests with real Bearer tokens when you need to verify the converter is wired into the decoder/resource server configuration.

## 10. When a Token Has Both scope and scp

The default converter recognizes both `scope` and `scp`. In the default implementation, it checks `scope` first; only if that claim is absent does it inspect `scp`.

Example token that should not be issued:

```json
{
  "scope": "reports.write",
  "scp": ["reports.read"]
}
```

If the application expects `reports.read` from `scp` while the converter picks `scope`, read requests will be denied. Conversely, if `scope` holds broader permissions, the policy may grant unintended authorities.

You can write a test to observe the converter's behavior:

```java
@Test
void scopeClaimTakesPrecedenceWhenBothKnownClaimsExist() {
    Jwt jwt = Jwt.withTokenValue("test-token")
        .header("alg", "none")
        .claim("scope", "reports.write")
        .claim("scp", List.of("reports.read"))
        .build();

    Collection<GrantedAuthority> authorities =
        new JwtGrantedAuthoritiesConverter().convert(jwt);

    assertThat(authorities)
        .extracting(GrantedAuthority::getAuthority)
        .containsExactly("SCOPE_reports.write");
}
```

This verifies the default converter behavior for your library version. In the application's token contract, it is better to standardize on a single authorities claim or explicitly configure the claim name to avoid two conflicting permission sources.

## 11. Roles Differ from Scopes: Avoid Confusing ROLE_ and SCOPE_

Spring Security supports both roles and authorities, but the two naming conventions are not automatically interchangeable:

- `hasRole("ADMIN")` usually looks for `ROLE_ADMIN`.
- `hasAuthority("REPORT_ADMIN")` looks for the exact string `REPORT_ADMIN`.
- A `reports.read` scope becomes `SCOPE_reports.read` under the default converter.
- A scope does not automatically become `ROLE_REPORTS_READ`.

Incorrect example:

```java
.requestMatchers("/api/reports")
    .hasRole("reports.read")
```

If the token only has the `reports.read` scope, the resulting authority is `SCOPE_reports.read`, so the rule above does not match.

Correct example:

```java
.requestMatchers("/api/reports")
    .hasAuthority("SCOPE_reports.read")
```

If the application intentionally maps a `roles` claim to `ROLE_`, use a custom converter and test that mapping separately. Do not convert scopes into roles just to shorten matchers if the issuer's semantics are OAuth2 scopes.

## 12. Customizing Claim Name, Prefix, and Delimiter

When an issuer does not follow the default schema, you can configure `JwtGrantedAuthoritiesConverter`:

```java
@Bean
JwtAuthenticationConverter jwtAuthenticationConverter() {
    JwtGrantedAuthoritiesConverter authorities =
        new JwtGrantedAuthoritiesConverter();

    authorities.setAuthoritiesClaimName("permissions");
    authorities.setAuthorityPrefix("PERM_");

    JwtAuthenticationConverter converter =
        new JwtAuthenticationConverter();
    converter.setJwtGrantedAuthoritiesConverter(authorities);

    return converter;
}
```

Example token:

```json
{
  "sub": "partner-42",
  "permissions": "reports.read reports.export"
}
```

Result:

- `PERM_reports.read`
- `PERM_reports.export`

Wiring the converter into the resource server:

```java
@Bean
SecurityFilterChain apiChain(
        HttpSecurity http,
        JwtAuthenticationConverter jwtAuthenticationConverter)
        throws Exception {

    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/reports")
                .hasAuthority("PERM_reports.read")
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(jwt -> jwt
                .jwtAuthenticationConverter(jwtAuthenticationConverter)))
        .build();
}
```

Some versions of Spring Security also allow customizing the claim string delimiter via the corresponding setter. Check the API for your project's managed dependency version before using it.

If you want to extract authorities from a collection-style `roles` claim, configure the claim name `roles` and an appropriate prefix such as `ROLE_`. Make sure the issuer clearly defines whether it is emitting roles or scopes; do not mix both semantics in one unschematized claim.

## 13. Testing a Custom Converter: Unit Tests and Wiring Tests

Once you customize the claim name or prefix, you need at least two kinds of tests.

### Converter Unit Test

```java
@Test
void permissionsClaimUsesCustomPrefix() {
    JwtGrantedAuthoritiesConverter authorities =
        new JwtGrantedAuthoritiesConverter();
    authorities.setAuthoritiesClaimName("permissions");
    authorities.setAuthorityPrefix("PERM_");

    Jwt jwt = Jwt.withTokenValue("test-token")
        .header("alg", "none")
        .claim("permissions", "reports.read reports.export")
        .build();

    assertThat(authorities.convert(jwt))
        .extracting(GrantedAuthority::getAuthority)
        .containsExactlyInAnyOrder(
            "PERM_reports.read",
            "PERM_reports.export");
}
```

### Wiring Test

A correct converter that is not wired into `oauth2ResourceServer().jwt()` still has no effect on real requests. To test wiring, send a Bearer token signed with a test key through a real decoder and verify that the final authorities allow/deny the endpoint.

MockMvc's `jwt()` is a helper that constructs request authentication; do not assume the application's custom converter bean is invoked the same way as when a decoder processes a Bearer token. When you need to test that the production converter is wired into the chain, use an integration test with a real token or test the configuration/converter directly at the appropriate boundary.

## 14. Missing, Empty, or Wrong-Type Claims

Not every token contains scopes. A converter that finds no matching authorities claim produces no scope authorities. For an endpoint requiring `SCOPE_reports.read`, an authenticated principal without this authority typically receives `403`.

Cases worth testing:

| JWT | Expected mapping result |
|---|---|
| Neither `scope` nor `scp` present | No scope authorities |
| `scope` = `"reports.read"` | `SCOPE_reports.read` present |
| `scope` = `""` | No useful scope authority |
| `scp` = `["reports.read"]` | `SCOPE_reports.read` present |
| `scp` = `[]` | No scope authorities |
| `scope` present while `scp` has a different value | Claim chosen per converter rules; avoid conflicting tokens |
| Claim contains non-string elements | Invalid scope schema; validate at issuer/decoder boundary or in a custom converter |

For an absent claim, you can construct a JWT without scopes:

```java
mvc.perform(get("/api/reports")
        .with(jwt().jwt(jwt -> jwt
            .subject("partner-42")
            .claim("tenant_id", "acme"))))
    .andExpect(status().isForbidden());
```

Do not write fail-open logic like "if there is no scope, allow any authenticated user." Protected endpoints must require explicit authorities; if the scope is missing, the request does not satisfy the policy.

## 15. Separating Scope Mapping Tests from JWT Signature Tests

Using `jwt()` is a fast way to verify claim-to-authority conversion and authorization, but it does not verify that a token is validly signed or issued.

| Question | Use `jwt()`? | How to test |
|---|---|---|
| Does `scope` claim create `SCOPE_` authorities? | Yes, with default claim-driven mapping | MockMvc test and converter unit test |
| Does `scp` collection create authorities? | Yes | MockMvc test and converter unit test |
| Does the endpoint require the right scope? | Yes | Allow/deny pair |
| Does a custom converter handle a custom claim? | Unit-test the converter; do not assume the helper runs the converter bean | Converter test + Bearer integration |
| Does the token have a valid signature? | No | Bearer token through a real decoder |
| Is the token expired? | No | Real signed token with past `exp` |
| Are issuer/audience valid? | No | Real decoder and validators |
| Is the `Authorization` header parsed? | No | Send `Authorization: Bearer` header through the filter chain |

When testing the decoder, create a compact token signed with a test private key, configure the public key/JWKS on the decoder, and send a Bearer header. Include a valid positive-control token to confirm the decoder does not reject all tokens.

## 16. Data-Driven Tests for Scopes and Endpoints

When multiple endpoints use different scopes, parameterizing tests helps keep policies consistent:

```java
static Stream<Arguments> reportCases() {
    return Stream.of(
        Arguments.of("reports.read", 200),
        Arguments.of("reports.export", 403),
        Arguments.of("orders.read", 403),
        Arguments.of("", 403)
    );
}

@ParameterizedTest(name = "scope={0}, expected={1}")
@MethodSource("reportCases")
void reportReadRequiresReadScope(
        String scope,
        int expectedStatus) throws Exception {

    mvc.perform(get("/api/reports")
            .with(jwt().jwt(jwt -> jwt
                .subject("partner-42")
                .claim("scope", scope))))
        .andExpect(status().is(expectedStatus));
}
```

For `scp` collections, use a separate data source returning `List<String>`. Do not convert the list into a JSON string in the claim; pass the real collection into the builder.

Write separate tests for:

- String `scope` claim.
- Collection `scp` claim.
- Absent claims.
- Both claims present if the system needs to verify precedence.
- Custom converter if the app changes the claim name or prefix.
- Real tokens through a decoder if authentication needs to be verified.

## 17. Common Mistakes When Working with scope and scp

| Mistake | Consequence | Fix |
|---|---|---|
| Writing `hasAuthority("reports.read")` | Missing the default prefix | Use `SCOPE_reports.read` |
| Using `hasRole("reports.read")` | Rule looks for `ROLE_` | Use `hasAuthority` for scopes |
| Putting `SCOPE_` inside the `scope` claim itself | Can become `SCOPE_SCOPE_...` | Issuer should send raw scope values |
| Using `authorities(...)` and concluding mapping works | Skips the converter | Set `scope`/`scp` claims |
| Testing only the valid scope | Rule might be overly broad | Add an authenticated token missing the scope |
| Issuing tokens with conflicting `scope` and `scp` | Result depends on whichever claim is picked | Standardize the contract and use one claim |
| Assuming `scp` is always a string | Schema mismatch when issuer emits a collection | Build the proper collection type |
| Using `@WithMockUser` to test scope mapping | Principal is not `Jwt` and no converter runs | Use `jwt()` or a real Bearer token depending on goal |
| Mocking `JwtDecoder` and concluding production scope mapping works | Production decoder/converter do not run | Unit-test the converter + Bearer integration test |
| Confusing scopes with token signatures | Authorization tests get misinterpreted as authentication | Separate decoder/validator tests |

## 18. Practice Exercise: Partner Report Resource Server

An API has the following endpoints:

- `GET /api/reports` requires `reports.read`.
- `POST /api/reports/export` requires `reports.export`.
- `GET /api/orders` requires `orders.read`.
- Issuers may emit either a string `scope` claim or a collection `scp` claim.
- The application uses the default converter with no custom prefix.

Write tests for:

1. `scope = "reports.read"` reads reports successfully.
2. `scope = "reports.export"` cannot read reports.
3. `scope = "reports.read reports.export"` can both read and export on their respective endpoints.
4. `scp = ["reports.read"]` maps to `SCOPE_reports.read`.
5. `scp = ["orders.read"]` cannot read reports.
6. With neither `scope` nor `scp`, no scope authorities are granted.
7. Both claims present with conflicting values: verify converter behavior on your project version and decide whether the token contract should forbid this case.
8. Use a `JwtGrantedAuthoritiesConverter` unit test to verify the prefix and authority set.
9. Write a custom converter test if the issuer switches to a `permissions` claim.
10. Send a real token through a decoder to test signature/issuer/expiry; explain why `jwt()` cannot replace that test.

For each test, note the input claims, expected authorities, endpoint, status, and what the test does not prove.

**Completion criteria:** You can trace a scope from a `scope`/`scp` claim to a `GrantedAuthority`, write accurate matchers with the `SCOPE_` prefix, verify both allow and deny cases with MockMvc, and clearly distinguish claim-driven mapping from direct authority assignment. That enables you to accurately diagnose "token has the scope yet the API still returns 403" bugs without confusing converter errors with signature or decoder configuration errors.
