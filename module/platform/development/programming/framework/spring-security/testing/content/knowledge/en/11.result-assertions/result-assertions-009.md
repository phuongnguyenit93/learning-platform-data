# Verifying Responses Do Not Leak Protected Resource Data

## 1. Goal: Confirming Confidential Data Does Not Appear in the Response

A protected endpoint can return the right HTTP 401 or 403 and still leak data in the response body, headers, redirect URL, or error message. For example, an API rejects an unauthorized user yet includes a customer name, account number, report content, or internal details in the `message` field. An error response can also accidentally contain a stack trace, SQL query, file path, JWT claim, or principal data.

In the **SPRING_SECURITY_TESTING** module, learners use `spring-security-test` to verify authentication, authorization, and HTTP protection on Servlet and Reactive applications, with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mocked JWT/OAuth2/OIDC. This lesson in the **Result Assertions** chapter focuses on a critical security requirement: **an unauthorized request must not expose protected resource data**.

A thorough test must prove both sides:

1. The request is rejected per policy: matching status and authentication state.
2. The response contains no data the caller is not allowed to see: body, headers, and redirects do not reveal sensitive information.

At the same time, you need a control test for an authorized user. If an endpoint always returns an empty body, a "no data leak" test will stay green without proving the protection mechanism is working properly.

## 2. Places Where Data Can Be Leaked Accidentally

Protected data does not only appear in successful JSON payloads. When testing, inspect the entire response the client receives:

| Location | Risk Example | What to Assert |
| --- | --- | --- |
| JSON response body | `data`, `accountNumber`, `internalNotes`, `ownerEmail` appear in a 403 response | Protected data fields do not exist or contain no secret values |
| Error message | Exception message includes table names, SQL, paths, or resource contents | Return only a public, stable error code and message |
| Stack trace/debug details | Class names, files, line numbers, dependencies, or internal config | Do not return stack traces or exception details to clients |
| Response headers | Custom headers containing tenant, token, principal, or internal data | Emit only headers belonging to the public contract |
| `Location` | Redirect URL contains an access token, secret code, or personal data in query params | URL contains only the navigation target and necessary parameters |
| Cache metadata | Sensitive responses cached and served to another user by mistake | Appropriate cache policy, typically `Cache-Control: no-store` |
| Error for non-existent resources | Message reveals a resource exists even though caller lacks permission | Follow existence-concealment policy if required by the system |

Not all metadata is secret. For example, `WWW-Authenticate: Bearer` is a valid protocol challenge; status 403 is also information the client needs. What must be avoided is placing resource data or internal details where an unauthorized client can receive them.

## 3. Sample Application: Document Only `ADMIN` May View

Suppose a document management system has a report resource containing sensitive data:

```java
public record Report(
        String id,
        String title,
        String customerName,
        String accountNumber,
        String internalNotes) {
}
```

Service loading the report from a repository:

```java
@Service
class ReportService {

    Report findReport(String id) {
        return new Report(
                id,
                "Quarterly revenue",
                "Nguyen Van A",
                "ACC-9988-SECRET",
                "Internal forecast: acquisition plan");
    }
}
```

Controller:

```java
@RestController
@RequestMapping("/api/reports")
class ReportController {

    private final ReportService reportService;

    ReportController(ReportService reportService) {
        this.reportService = reportService;
    }

    @GetMapping("/{id}")
    Report getReport(@PathVariable String id) {
        return reportService.findReport(id);
    }
}
```

Security policy allowing only `ADMIN` to read reports:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/reports/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
}
```

With this policy, Spring Security URL authorization rejects a regular user before the request reaches the controller. When the filter chain is properly integrated into MockMvc, tests can verify that the service is not invoked and the response does not contain the secret fixture.

The data in this example is purely a test fixture. Never use real customer data or real credentials in test snapshots, logs, or lesson content.

The examples omit routine imports. Depending on the snippet, you will need `Authentication`, `GrantedAuthority`, `SimpleGrantedAuthority`, `HttpHeaders`, `MediaType`, `HttpStatus`, `HttpServletResponse`, `MvcResult`, `@MockitoBean`, Hamcrest `not`/`containsString` matchers, AssertJ assertions, and `Mockito.verifyNoInteractions`.

## 4. Checking That the Body Contains No Data When Rejected

### 4.1. Checking Status and Identity

Use `user()` to create a test identity with the `USER` role:

```java
@Test
void ordinaryUserCannotReadReport() throws Exception {
    mockMvc.perform(get("/api/reports/report-42")
                .with(user("mai").roles("USER")))
           .andExpect(status().isForbidden())
           .andExpect(authenticated()
                   .withUsername("mai")
                   .withRoles("USER"));
}
```

This test confirms the request is denied while the user remains authenticated. However, it has not yet checked the response content. Add assertions ensuring the fixture never appears.

### 4.2. Preventing Secret Values from Appearing in the Response Body

If the handler returns a JSON error per the API contract, you can assert that data fields are absent and secret values do not appear:

```java
@Test
void forbiddenResponseDoesNotContainProtectedReportData() throws Exception {
    mockMvc.perform(get("/api/reports/report-42")
                .with(user("mai").roles("USER"))
                .accept(MediaType.APPLICATION_JSON))
           .andExpect(status().isForbidden())
           .andExpect(authenticated().withUsername("mai"))
           .andExpect(jsonPath("$.code").value("ACCESS_DENIED"))
           .andExpect(jsonPath("$.data").doesNotExist())
           .andExpect(jsonPath("$.accountNumber").doesNotExist())
           .andExpect(content().string(
                   not(containsString("ACC-9988-SECRET"))))
           .andExpect(content().string(
                   not(containsString("Internal forecast"))));
}
```

`jsonPath(...).doesNotExist()` matchers apply when the response is JSON. If the application returns an empty body or another format, do not invoke JSONPath; assert the body according to the actual response contract instead.

`content().string(not(containsString(...)))` is a negative check across the entire response body. It is useful for catching data nested in an unexpected field, even when the JSON schema changes.

### 4.3. Do Not Echo Exception Messages to the Client

A common mistake is putting `exception.getMessage()` directly into JSON:

```java
// Do not return the raw exception message to the client
return ResponseEntity.status(HttpStatus.FORBIDDEN)
        .body(Map.of("message", exception.getMessage()));
```

An exception can contain resource names, queries, internal IDs, or implementation details. Instead, the handler should return a public error code and message:

```java
public record ApiError(String code, String message) {
}

ApiError error = new ApiError(
        "ACCESS_DENIED",
        "You do not have permission to access this resource");
```

The test should confirm that the public message is present and internal details are absent:

```java
.andExpect(jsonPath("$.code").value("ACCESS_DENIED"))
.andExpect(jsonPath("$.message")
        .value("You do not have permission to access this resource"))
.andExpect(content().string(not(containsString("SQLSyntaxErrorException"))))
.andExpect(content().string(not(containsString("jdbc:"))))
.andExpect(content().string(not(containsString("internalNotes"))));
```

This example assumes the application configured an `AccessDeniedHandler` or appropriate exception handler to return `ApiError`. The default `AccessDeniedHandler` does not automatically return JSON with this structure. Configure the response contract before adding these body assertions.

## 5. Proving the Controller/Service Does Not Run When URL Authorization Denies

When the policy is enforced in the filter chain, an unauthorized request is normally blocked before reaching the controller. You can confirm this with Mockito.

With Spring Framework 6.2+/Spring Boot 3.4+, you can use `@MockitoBean` to replace the service with a mock in tests:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReportAuthorizationTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    ReportService reportService;

    @Test
    void deniedRequestDoesNotLoadProtectedReport() throws Exception {
        mockMvc.perform(get("/api/reports/report-42")
                    .with(user("mai").roles("USER")))
               .andExpect(status().isForbidden())
               .andExpect(authenticated().withUsername("mai"));

        verifyNoInteractions(reportService);
    }
}
```

This test confirms the request is stopped at URL authorization before the controller calls the service. If using an older Spring Boot version without `@MockitoBean`, use the mock-bean mechanism supported by that version, such as `@MockBean` in earlier releases.

This is supplementary evidence and does not replace checking the response body. A handler could still accidentally leak data obtained elsewhere even when the report service is never called.

**Note on method security:** if the controller runs first and calls a `@PreAuthorize`-annotated service, the controller/service invocation happens before method security throws an access-denied exception. In that case, asserting `verifyNoInteractions(reportService)` targets the wrong boundary. Instead, verify the repository or downstream component behind the method guard, and assert that no sensitive data-loading operation occurs before permissions are verified.

## 6. Verifying Authorized Users Still Receive the Right Data

A security test suite needs an `ADMIN` control case:

```java
@Test
void adminCanReadReportData() throws Exception {
    mockMvc.perform(get("/api/reports/report-42")
                .with(user("quantri").roles("ADMIN")))
           .andExpect(status().isOk())
           .andExpect(authenticated().withUsername("quantri"))
           .andExpect(jsonPath("$.accountNumber")
                   .value("ACC-9988-SECRET"));
}
```

This test assumes `ReportService` returns the fixture from section 3. It proves the endpoint supplies data when the policy allows it. Together with the denied `USER` test, the suite clearly demonstrates both **confidentiality** and **legitimate accessibility**.

If the API intentionally returns a trimmed DTO, the `ADMIN` test should also verify the exact permitted fields. Do not expect an entire internal entity to be serialized if the public contract exposes only a subset of fields.

## 7. Concealing Resource Existence When Policy Requires It

Some systems do not want callers to know whether a resource exists. For example, a user outside a tenant may receive the exact same response for both cases:

- The report ID does not exist.
- The report ID exists, but belongs to another tenant.

This is a resource concealment policy, commonly implemented by returning 404 in both cases. Not every application needs this; many APIs openly return 403 when an authenticated user lacks access.

If the policy requires the two scenarios to be indistinguishable, compare both responses:

In this variant, URL configuration must allow authenticated users to reach the tenant-handling layer (for example `authenticated()`), while the service/repository checks ownership and normalizes both missing resources and cross-tenant resources to 404. Do not reuse the `hasRole("ADMIN")` rule from section 3 for these two requests, because that rule would block both before the concealment logic executes.

```java
@Test
void inaccessibleAndMissingReportsHaveSamePublicResponse() throws Exception {
    MvcResult forbiddenByTenant = mockMvc.perform(
                    get("/api/reports/tenant-b/report-42")
                        .with(user("mai").roles("USER")))
            .andReturn();

    MvcResult missingReport = mockMvc.perform(
                    get("/api/reports/does-not-exist")
                        .with(user("mai").roles("USER")))
            .andReturn();

    assertThat(forbiddenByTenant.getResponse().getStatus())
            .isEqualTo(HttpStatus.NOT_FOUND.value());
    assertThat(missingReport.getResponse().getStatus())
            .isEqualTo(HttpStatus.NOT_FOUND.value());

    assertThat(forbiddenByTenant.getResponse().getContentAsString())
            .isEqualTo(missingReport.getResponse().getContentAsString());
}
```

This example assumes the application deliberately normalizes both outcomes to 404 and the same error body. If the policy uses 403 for existing-but-forbidden resources, do not apply this assertion. Normalizing the response body also does not eliminate all side channels such as response timing; MockMvc is not a timing-attack measurement tool.

## 8. Checking That Headers and Redirects Contain No Sensitive Data

### 8.1. Headers Should Contain Only Necessary Protocol Information

A 401 response may need `WWW-Authenticate: Basic` or `Bearer`. Headers must not include passwords, access tokens, raw claims, or resource data.

```java
@Test
void unauthorizedChallengeDoesNotExposeCredentials() throws Exception {
    mockMvc.perform(get("/api/reports/report-42"))
           .andExpect(status().isUnauthorized())
           .andExpect(unauthenticated())
           .andExpect(header().string(
                   HttpHeaders.WWW_AUTHENTICATE,
                   startsWith("Basic")))
           .andExpect(header().doesNotExist("X-Internal-Account"))
           .andExpect(header().doesNotExist("X-Debug-Token"));
}
```

`X-Internal-Account` and `X-Debug-Token` are examples of internal headers outside the public contract. Replace them with the actual header names your application must guard against emitting. Do not assert that all custom headers must be absent; check only values that must not be exposed.

### 8.2. `Location` Must Not Carry Tokens or Personal Data

Form login usually redirects to an internal URL. An OAuth2 authorization redirect may include `state`, `nonce`, `client_id`, and required protocol parameters. However, access tokens, refresh tokens, passwords, account numbers, or sensitive data must not appear in query strings.

Example checking a redirect URL:

```java
@Test
void loginRedirectDoesNotContainSensitiveValues() throws Exception {
    MvcResult result = mockMvc.perform(get("/account/profile"))
            .andExpect(status().is3xxRedirection())
            .andReturn();

    String location = result.getResponse().getHeader(HttpHeaders.LOCATION);

    assertThat(location).isNotNull();
    assertThat(location).contains("/login");
    assertThat(location).doesNotContain("ACC-9988-SECRET");
    assertThat(location).doesNotContain("access_token");
    assertThat(location).doesNotContain("password");
}
```

This is a test for a form login redirect, not an OAuth2 authorization request. With OAuth2, `state` and PKCE code challenges are legitimate protocol parameters; do not forbid them with broad assertions. Instead, assert that the URL does not contain credentials or resource data, while verifying required OAuth2 parameters per configuration.

## 9. Cache Policy for Sensitive Responses

If a response contains account data, reports, or private profiles, improper caching can expose one user's data to another user. For sensitive data, applications commonly choose `Cache-Control: no-store` to instruct caches never to store the response.

Spring Security can add default cache-control headers via security headers. If the application customizes caching configuration, verify the active policy:

```java
@Test
void sensitiveReportResponseIsNotStoredByCaches() throws Exception {
    mockMvc.perform(get("/api/reports/report-42")
                .with(user("quantri").roles("ADMIN")))
           .andExpect(status().isOk())
           .andExpect(header().string(
                   HttpHeaders.CACHE_CONTROL,
                   containsString("no-store")));
}
```

Denied responses may also require a matching cache policy:

```java
@Test
void forbiddenResponseIsNotCached() throws Exception {
    mockMvc.perform(get("/api/reports/report-42")
                .with(user("mai").roles("USER")))
           .andExpect(status().isForbidden())
           .andExpect(header().string(
                   HttpHeaders.CACHE_CONTROL,
                   containsString("no-store")));
}
```

These assertions assume the response is actually configured with `Cache-Control: no-store`. Not every endpoint requires the same cache policy; decide based on data sensitivity, sessions, shared caches, and authentication method. For responses that vary by `Authorization` or cookies, design appropriate cache keys and `Vary` headers; `Vary` does not replace `no-store` when data must never be stored.

## 10. Safe Error Responses: Sample API Contract

A good error response has a stable code and public message without reflecting resource objects:

```json
{
  "code": "ACCESS_DENIED",
  "message": "You do not have permission to access this resource"
}
```

Do not return:

```json
{
  "code": "ACCESS_DENIED",
  "message": "User mai cannot read account ACC-9988-SECRET from table customer_private",
  "exception": "org.springframework.security.access.AccessDeniedException",
  "stackTrace": "..."
}
```

The second response exposes the username, account number, table name, and implementation details. Tests should check both allowed fields and disallowed fields:

```java
.andExpect(jsonPath("$.code").value("ACCESS_DENIED"))
.andExpect(jsonPath("$.message").isNotEmpty())
.andExpect(jsonPath("$.exception").doesNotExist())
.andExpect(jsonPath("$.stackTrace").doesNotExist())
.andExpect(content().string(not(containsString("ACC-9988-SECRET"))))
.andExpect(content().string(not(containsString("customer_private"))));
```

If the application uses RFC 9457 Problem Details, verify `application/problem+json`, `status`, `title`, `detail`, and extension fields. `detail` must be a public message; do not put raw exception messages or stack traces into that field.

## 11. Reactive: Checking Body and Headers with `WebTestClient`

`SecurityMockMvcResultMatchers` is only for Servlet/MockMvc. With WebFlux, use `WebTestClient` and Reactive security configurers such as `mockUser()` or `mockJwt()`.

Example of a rejected regular-user request:

```java
webTestClient.mutateWith(mockUser("mai").roles("USER"))
        .get()
        .uri("/api/reports/report-42")
        .exchange()
        .expectStatus().isForbidden()
        .expectBody()
        .jsonPath("$.code").isEqualTo("ACCESS_DENIED")
        .jsonPath("$.accountNumber").doesNotExist()
        .jsonPath("$.internalNotes").doesNotExist();
```

This example assumes the Reactive application has a custom JSON access-denied response with code `ACCESS_DENIED`. If the handler returns an empty body, use `expectBody().isEmpty()` or assert the body per the actual contract.

Checking the cache header:

```java
webTestClient.mutateWith(mockUser("quantri").roles("ADMIN"))
        .get()
        .uri("/api/reports/report-42")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueMatches(
                HttpHeaders.CACHE_CONTROL, ".*no-store.*");
```

`WebTestClient` lets you verify status, headers, and body in a manner similar to MockMvc. However, do not use Servlet result matchers for WebFlux. If you need to verify that a service/repository is not invoked, use mock beans and verify in a way suited to reactive execution; note that subscription can defer execution until the body is consumed.

## 12. Anti-Leak Verification Matrix

| Scenario | Status / Authentication | Body Assertion | Header / Side Effect |
| --- | --- | --- | --- |
| Anonymous calls protected API | `401` + `unauthenticated()` (Basic/Bearer) | No resource data | Correct challenge scheme, no secret custom headers |
| Regular user calls `ADMIN` endpoint | `403` + `authenticated()` | No account number, notes, or secrets | Appropriate cache policy |
| JWT missing scope | `403` + `JwtAuthenticationToken` | Public error contract only | No sensitive tokens/claims in headers/body |
| Request blocked by URL authorization | `403` + valid identity | Error body contains no data | Service/repository not invoked |
| Method security denies | `403` + valid identity | Does not reflect exception details | Repository performs no sensitive operations |
| Concealed non-existent resource | Same status per policy, usually 404 | Same public body if required | No resource ID/name leaked via `Location` |
| Authorized user | `200` + authenticated | Exact permitted fields present | Cached per data policy |

Not every row is mandatory for every API. Choose the checks corresponding to the endpoint's policy and data sensitivity.

## 13. Common Mistakes When Writing Tests

| Symptom | Cause | Resolution |
| --- | --- | --- |
| 403 test passes yet data still leaks | Only asserted status, did not inspect body | Add JSONPath checks and negative checks across the full body |
| JSONPath fails because body is empty | Handler does not return JSON | Assert empty body or check the actual content type/contract |
| Service-never-invoked test fails | Authorization lives in method security after the controller calls the service | Verify the repository or data operation behind the method guard |
| Test misses a leak in a new field | Checked only a few JSONPaths | Combine sensitive-string checks across the body with schema allowlists where suitable |
| Error response contains exception message | Handler serializes the exception directly | Return a public code/message, and log details internally under access control |
| Redirect query contains sensitive data | Credentials or personal data placed in URL | Pass only `state`/`nonce` and required navigation parameters |
| Cache serves another user's data | Sensitive response has an unsafe cache policy | Review `no-store`, cache keys, and `Vary` |
| 404 concealment test has different bodies | Two error paths use different handlers or messages | Standardize responses if the policy requires concealing existence |

A negative check is only meaningful when the protected value is well chosen. Use mock fixtures with unmistakable markers, such as `ACC-9988-SECRET`, so tests reliably catch accidental exposure.

## 14. Hands-On Exercise

Using the report API in this lesson, complete the following:

1. Write tests for anonymous and regular users calling `/api/reports/report-42`. Assert the corresponding status/authentication and verify the response contains no account number, customer name, or internal notes.
2. Create a custom `AccessDeniedHandler` returning JSON with `code` and `message`. Assert the response does not contain exception class names, stack traces, SQL, or secret resource IDs.
3. Use a mock service/repository to verify URL authorization blocks the request before data is loaded.
4. Add a test where `ADMIN` is permitted to read the report and verify that public fields are returned accurately.
5. If the system conceals resource existence, compare status and body between a non-existent ID and an ID belonging to another tenant.
6. Check `Cache-Control: no-store` on responses carrying private data according to application policy.
7. Write an equivalent `WebTestClient` test for a Reactive API, verifying status, body, and headers without Servlet matchers.

**Completion criteria:** The learner proves that denied requests do not leak resource data; distinguishes status assertions from security and content assertions; checks body/headers/redirects/caching when required; and retains passing tests confirming authorized users can still access the proper data.

## Official References

- [Spring Security — Testing Spring MVC Applications](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — MockMvc Result Matchers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/result-matchers.html)
- [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html)
- [Spring Security — Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security — CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
