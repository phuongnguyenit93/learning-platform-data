# Asserting Location, WWW-Authenticate, and Error Bodies

## 1. Why Check Response Headers and Error Bodies?

A denied request can return the right status code and still violate the HTTP contract that clients rely on. For instance, an API returns 401 without a `WWW-Authenticate` header to tell the client which authentication scheme to use; form login returns 302 with a `Location` pointing to the wrong page; or an API returns 403 whose JSON body lacks the error code the frontend needs to show an appropriate message.

In the **SPRING_SECURITY_TESTING** module, learners verify real authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. The **Result Assertions** chapter focuses on evidence after a request. This lesson shows how to check three groups of response data in Spring MVC with MockMvc:

- **Location**: redirect target when unauthenticated, after successful/failed login, or the URI of a newly created resource.
- **WWW-Authenticate**: challenge sent to the client when the server requires authentication, common with HTTP Basic and Bearer tokens.
- **Error body**: JSON or Problem Details defined by the application, along with the matching status and content type.

These headers and bodies complement status assertions and security matchers. They confirm that **the client actually receives instructions or error details matching the contract**.

## 2. Setting Up MockMvc and the Matchers

For a Spring Boot Servlet application, the security test dependency is:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Integration test setup:

```java
@SpringBootTest
@AutoConfigureMockMvc
class SecurityResponseContractTest {

    @Autowired
    MockMvc mockMvc;
}
```

`@AutoConfigureMockMvc` integrates the application's servlet filters. If you build `MockMvc` manually from `WebApplicationContext`, apply `springSecurity()` so requests flow through the Spring Security filter chain.

Commonly used matchers:

| Matcher | Purpose |
| --- | --- |
| `header().exists(name)` | Header must be present |
| `header().doesNotExist(name)` | Header must not be present |
| `header().string(name, value)` | Compares the header value |
| `header().string(name, matcher)` | Compares the header using a Hamcrest matcher |
| `header().stringValues(name, values...)` | Compares the list of header values |
| `redirectedUrl(url)` | Checks the redirect URL |
| `redirectedUrlPattern(pattern)` | Checks the redirect URL against a pattern |
| `content().contentTypeCompatibleWith(type)` | Checks for a compatible media type |
| `content().json(json)` | Checks the JSON response |
| `jsonPath(expression).value(value)` | Checks a single JSON field |

Common static imports:

```java
import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.startsWith;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

The examples omit routine imports to focus on the matchers. Depending on the snippet, you will need classes such as `HttpHeaders`, `MediaType`, `URI`, `UriComponents`, `UriComponentsBuilder`, `MultiValueMap`, `MvcResult`, `Authentication`, `SimpleGrantedAuthority`, and the corresponding Spring Security APIs.

Header names are case-insensitive in HTTP. However, header values such as the scheme or error codes should be verified according to the protocol and application contract.

## 3. Checking `Location` on Login Redirects

### 3.1. Anonymous User Is Redirected to the Login Page

For a web application with form login enabled:

```java
@Bean
SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
    return http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .requestMatchers("/account/**").authenticated()
                .anyRequest().permitAll()
            )
            .formLogin(Customizer.withDefaults())
            .build();
}
```

An anonymous request accessing a protected page is typically redirected to the default login page:

```java
@Test
void anonymousIsRedirectedToLogin() throws Exception {
    mockMvc.perform(get("/account/profile"))
           .andExpect(status().is3xxRedirection())
           .andExpect(redirectedUrl("/login"))
           .andExpect(header().string(
                   HttpHeaders.LOCATION, "/login"))
           .andExpect(unauthenticated());
}
```

`redirectedUrl(...)` is the specialized matcher for redirects; checking `Location` directly makes explicit the exact header the client receives. You do not need to use both in every test, though combining them is helpful when verifying both redirect status and header value.

If a custom login page is configured:

```java
.formLogin(form -> form
    .loginPage("/signin")
    .permitAll()
)
```

then the expected redirect target must also change to `/signin`:

```java
mockMvc.perform(get("/account/profile"))
       .andExpect(status().is3xxRedirection())
       .andExpect(redirectedUrl("/signin"));
```

If the application has multiple `SecurityFilterChain` beans or an `AuthenticationEntryPoint` using content negotiation, send the exact URL and `Accept` header a real client would use. A JSON API might return 401 while an HTML page redirects to the login page.

### 3.2. Redirect URLs with Query Strings or Dynamic Parts

Some applications append query strings to the target URL, such as `/signin?continue=/account/profile`. You can use `redirectedUrlPattern(...)` when a pattern is clear enough:

```java
mockMvc.perform(get("/account/profile"))
       .andExpect(status().is3xxRedirection())
       .andExpect(redirectedUrlPattern("/signin*"));
```

When you need to verify exact query parameters, inspect the response and parse the URI instead of comparing a long URL string:

```java
MvcResult result = mockMvc.perform(get("/account/profile"))
        .andExpect(status().is3xxRedirection())
        .andReturn();

String location = result.getResponse().getHeader(HttpHeaders.LOCATION);
URI uri = URI.create(location);
UriComponents components = UriComponentsBuilder.fromUri(uri).build();

assertThat(components.getPath()).isEqualTo("/signin");
assertThat(components.getQueryParams().getFirst("continue"))
        .isEqualTo("/account/profile");
```

This example assumes the application actually generates a `continue` query parameter. Adjust the parameter name and value to match your contract. `Location` may be a relative or absolute URL depending on how the response is generated; parsing with `URI` avoids coupling to host/port when those are not what you are testing.

### 3.3. Request Cache Affects Post-Login Redirects

Spring Security can save the original request so it can send the user back to the requested page after login. Therefore, the post-login redirect is not always `/`. It may be the URL saved in the request cache.

When writing tests, be clear about your objective:

- If you only want to test that login succeeded, use `status().is3xxRedirection()` and `authenticated().withUsername(...)`.
- If you want to test the post-login destination, preserve the same session/request cache between the initial request and the login request, and only then assert `Location`.
- If a custom success handler always sends users to a dashboard, assert the exact dashboard URL per the application's contract.

Do not assert a default redirect when the application uses `SavedRequestAwareAuthenticationSuccessHandler` or a custom success handler.

## 4. Checking `WWW-Authenticate` with HTTP Basic

### 4.1. Request Missing Credentials

With HTTP Basic, the server typically returns 401 along with a `WWW-Authenticate` challenge. Example test:

```java
@Test
void basicApiChallengesAnonymousRequest() throws Exception {
    mockMvc.perform(get("/api/me"))
           .andExpect(status().isUnauthorized())
           .andExpect(unauthenticated())
           .andExpect(header().exists(HttpHeaders.WWW_AUTHENTICATE))
           .andExpect(header().string(
                   HttpHeaders.WWW_AUTHENTICATE,
                   startsWith("Basic")));
}
```

The challenge usually has the form `Basic realm="..."`. Because the realm can vary by configuration, checking the scheme with `startsWith("Basic")` is usually more stable than comparing the whole string.

If the API commits to a specific realm as part of its contract, you can assert it more strictly:

```java
.andExpect(header().string(
        HttpHeaders.WWW_AUTHENTICATE,
        "Basic realm=\"api\""))
```

Only assert a specific value after configuring `BasicAuthenticationEntryPoint` to fix that realm.

### 4.2. Wrong Credentials

Wrong Basic credentials also typically produce 401 and a challenge:

```java
@Test
void invalidBasicCredentialsAreRejectedWithChallenge() throws Exception {
    mockMvc.perform(get("/api/me")
                .with(httpBasic("mai", "wrong")))
           .andExpect(status().isUnauthorized())
           .andExpect(unauthenticated())
           .andExpect(header().string(
                   HttpHeaders.WWW_AUTHENTICATE,
                   startsWith("Basic")));
}
```

The `unauthenticated()` check confirms no valid identity remains after the request. The challenge header tells the client that the server still requires Basic authentication.

### 4.3. Not Every 401 Has the Same Challenge

`WWW-Authenticate` describes the scheme the server accepts. An API may support multiple schemes or use custom handlers. Therefore:

- Check for `Basic` when the endpoint is configured for HTTP Basic.
- Check for `Bearer` when the endpoint is an OAuth2 Resource Server.
- If multiple challenges are supported, use `header().stringValues(...)` or inspect the matching values rather than assuming a single header.
- If a custom handler omits the challenge, verify whether that is an intentional application contract. Under standard HTTP authentication, the challenge is an important part of a 401 response.

Do not expect a `Basic` header on an endpoint configured only for `Bearer`, or vice versa.

## 5. Checking `WWW-Authenticate` with Bearer Tokens

A resource server typically returns a `Bearer` challenge when it cannot authenticate a request:

```java
@Test
void resourceServerChallengesMissingBearerToken() throws Exception {
    mockMvc.perform(get("/api/reports"))
           .andExpect(status().isUnauthorized())
           .andExpect(unauthenticated())
           .andExpect(header().string(
                   HttpHeaders.WWW_AUTHENTICATE,
                   startsWith("Bearer")));
}
```

For an invalid token, the Bearer response may include error parameters per RFC 6750, such as `error="invalid_token"`. Not every failure must return the same detailed parameters; base expectations on the failure kind and actual handler.

Another case is a valid token lacking a scope. In that case, the resource server usually returns 403. With the default `BearerTokenAccessDeniedHandler`, the challenge may include `error="insufficient_scope"` and the required scope:

```java
@Test
void validJwtWithoutRequiredScopeReturnsInsufficientScope() throws Exception {
    mockMvc.perform(get("/api/reports")
                .with(jwt()
                    .jwt(token -> token.subject("account-42"))
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_report:write"))))
           .andExpect(status().isForbidden())
           .andExpect(authenticated())
           .andExpect(header().string(
                   HttpHeaders.WWW_AUTHENTICATE,
                   containsString("Bearer")));
}
```

The assertion above checks the `Bearer` scheme. If the application uses the standard RFC handler and you want to verify the insufficient-scope error, you can add:

```java
.andExpect(header().string(
        HttpHeaders.WWW_AUTHENTICATE,
        containsString("error=\"insufficient_scope\"")))
```

Only add this assertion if your active response genuinely uses a handler that emits that parameter. `jwt()` creates a mocked token and does not check JWT signature, issuer, audience, or expiration; this test checks authorization given a mocked JWT identity.

## 6. Checking JSON Error Bodies

### 6.1. Why Check the Body?

Status and headers describe protocol-level request handling, yet clients often also need a stable error code to decide how to respond. For example:

```json
{
  "code": "AUTHENTICATION_REQUIRED",
  "message": "Please log in to continue"
}
```

A frontend may rely on `code` to show a notification or navigate. Tests should verify stable data fields rather than coupling to full sentences that may change across locales.

A JSON response test assuming the API configured a custom `AuthenticationEntryPoint`:

```java
@Test
void unauthenticatedApiReturnsStructuredError() throws Exception {
    mockMvc.perform(get("/api/me")
                .accept(MediaType.APPLICATION_JSON))
           .andExpect(status().isUnauthorized())
           .andExpect(unauthenticated())
           .andExpect(content().contentTypeCompatibleWith(
                   MediaType.APPLICATION_JSON))
           .andExpect(jsonPath("$.code")
                   .value("AUTHENTICATION_REQUIRED"))
           .andExpect(jsonPath("$.message").isNotEmpty());
}
```

This example assumes the entry point writes a JSON body containing the two fields above. The default `BasicAuthenticationEntryPoint` has no obligation to return JSON in this structure. If there is no custom error handler yet, inspect the application's actual response and do not add expectations outside the contract.

### 6.2. Checking Error Bodies When Lacking Authority

For an authenticated user missing a role, the application might return:

```json
{
  "code": "ACCESS_DENIED",
  "message": "You do not have permission to perform this action"
}
```

Test:

```java
@Test
void forbiddenApiReturnsAccessDeniedError() throws Exception {
    mockMvc.perform(get("/api/admin/report")
                .with(user("mai").roles("USER"))
                .accept(MediaType.APPLICATION_JSON))
           .andExpect(status().isForbidden())
           .andExpect(authenticated().withUsername("mai"))
           .andExpect(content().contentTypeCompatibleWith(
                   MediaType.APPLICATION_JSON))
           .andExpect(jsonPath("$.code").value("ACCESS_DENIED"));
}
```

The `authenticated()` matcher is important here: it proves the request was rejected while already holding an identity. If the error body uses the same code for both 401 and 403, the test should also assert the status code to distinguish the two situations.

### 6.3. Checking JSON with `jsonPath` or `content().json()`

Use `jsonPath` when you only need to verify a few fields:

```java
.andExpect(jsonPath("$.code").value("ACCESS_DENIED"))
.andExpect(jsonPath("$.details.reason").value("MISSING_ROLE"))
```

Use `content().json(...)` when comparing a larger JSON structure:

```java
.andExpect(content().json("""
    {
      "code": "ACCESS_DENIED",
      "details": {
        "reason": "MISSING_ROLE"
      }
    }
    """, false))
```

The `false` argument allows non-strict matching per the corresponding overload, suitable when the body includes extra fields you do not need to assert. If your project uses a Spring Test version without Java text blocks, pass the JSON as a regular string.

Do not compare the entire JSON when the body contains timestamps, trace IDs, or dynamic fields; assert stable contract fields instead.

## 7. Problem Details and `application/problem+json`

Spring Framework supports `ProblemDetail` to represent errors in Problem Details format. Responses typically use the `application/problem+json` media type and standard fields such as `type`, `title`, `status`, `detail`, and `instance`. Applications may add extension fields, such as `code`.

Example body:

```json
{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required",
  "code": "AUTHENTICATION_REQUIRED"
}
```

Test:

```java
@Test
void authenticationFailureUsesProblemDetails() throws Exception {
    mockMvc.perform(get("/api/me")
                .accept(MediaType.APPLICATION_PROBLEM_JSON))
           .andExpect(status().isUnauthorized())
           .andExpect(content().contentTypeCompatibleWith(
                   MediaType.APPLICATION_PROBLEM_JSON))
           .andExpect(jsonPath("$.title").value("Unauthorized"))
           .andExpect(jsonPath("$.status").value(401))
           .andExpect(jsonPath("$.code").value("AUTHENTICATION_REQUIRED"));
}
```

This is a contract chosen by the application. Spring Security filters handle authentication failures outside normal controller flow; do not assume every `AuthenticationEntryPoint` or `AccessDeniedHandler` automatically generates `ProblemDetail`. Configure the handlers to write this body and content type before writing the corresponding assertions.

For 403, `title`/`status`/`code` must reflect access denied. Never return `status: 401` inside the body when the actual HTTP response is 403; both layers must be consistent.

## 8. `Location` Can Also Point to a Newly Created Resource

`Location` does not only appear in redirects. Per HTTP conventions, a `201 Created` response can use `Location` to point to the URI of the newly created resource.

Controller example:

```java
@PostMapping("/api/documents")
ResponseEntity<Void> createDocument() {
    URI location = URI.create("/api/documents/42");
    return ResponseEntity.created(location).build();
}
```

Test:

```java
@Test
void createdDocumentReturnsItsLocation() throws Exception {
    mockMvc.perform(post("/api/documents")
                .with(user("mai").roles("USER"))
                .with(csrf()))
           .andExpect(status().isCreated())
           .andExpect(header().string(
                   HttpHeaders.LOCATION, "/api/documents/42"));
}
```

This is a successful response, not a login redirect. Therefore, combine status 201 with `Location` rather than using `redirectedUrl(...)`. If the API returns an absolute URI or includes a context path, assert the exact URI format committed in the public contract.

## 9. Checking `Location` on OAuth2 Authorization Redirects

When an application enables OAuth2 Login, a request to `/oauth2/authorization/{registrationId}` is typically redirected to the identity provider's authorization endpoint. `Location` may contain query parameters such as `client_id`, `redirect_uri`, `response_type`, `scope`, `state`, and `code_challenge`.

Do not hardcode `state` or PKCE code challenge values because they are generated dynamically per request. You can assert the host/path and stable parameters:

```java
MvcResult result = mockMvc.perform(get("/oauth2/authorization/acme"))
        .andExpect(status().is3xxRedirection())
        .andReturn();

String location = result.getResponse().getHeader(HttpHeaders.LOCATION);
URI authorizationUri = URI.create(location);

assertThat(authorizationUri.getHost()).isEqualTo("idp.example.test");
assertThat(authorizationUri.getPath()).isEqualTo("/authorize");

MultiValueMap<String, String> query =
        UriComponentsBuilder.fromUri(authorizationUri)
                .build()
                .getQueryParams();

assertThat(query.getFirst("client_id")).isEqualTo("web-client");
assertThat(query.getFirst("response_type")).isEqualTo("code");
assertThat(query.getFirst("state")).isNotBlank();
```

This example assumes the `acme` registration is configured with authorization endpoint `https://idp.example.test/authorize` and client ID `web-client`. Replace these values with your actual test configuration. If the provider adds parameters or encodes queries differently, assert the contract fields rather than comparing the entire URL string.

This test verifies **the start of the authorization redirect**. It does not prove that the callback, state/nonce validation, authorization code exchange, or ID Token verification succeeded; those steps require separate test cases.

## 10. Combining Headers, Body, and Authentication State

A denied response test can be structured across multiple layers:

```java
@Test
void forbiddenResponseMatchesApiContract() throws Exception {
    mockMvc.perform(get("/api/admin/report")
                .with(user("mai").roles("USER"))
                .accept(MediaType.APPLICATION_JSON))
           .andExpect(status().isForbidden())
           .andExpect(authenticated().withUsername("mai"))
           .andExpect(content().contentTypeCompatibleWith(
                   MediaType.APPLICATION_JSON))
           .andExpect(jsonPath("$.code").value("ACCESS_DENIED"));
}
```

Meaning:

1. `status().isForbidden()` asserts the HTTP result is 403.
2. `authenticated().withUsername("mai")` confirms the request's identity.
3. `contentTypeCompatibleWith(...)` confirms the client receives JSON format.
4. `jsonPath(...)` confirms the error code the client relies on.

For an anonymous request using Basic, a corresponding test might be:

```java
mockMvc.perform(get("/api/me")
            .accept(MediaType.APPLICATION_JSON))
       .andExpect(status().isUnauthorized())
       .andExpect(unauthenticated())
       .andExpect(header().string(
               HttpHeaders.WWW_AUTHENTICATE, startsWith("Basic")))
       .andExpect(content().contentTypeCompatibleWith(
               MediaType.APPLICATION_JSON))
       .andExpect(jsonPath("$.code").value("AUTHENTICATION_REQUIRED"));
```

The second snippet assumes a custom entry point that both writes JSON and preserves the Basic challenge. If the current handler only returns the challenge without a body, omit the JSON assertions or configure the response contract first.

## 11. `WebTestClient` in Reactive Applications

`MockMvcResultMatchers` are not used directly on `WebTestClient`. In WebFlux, check headers and body through the `WebTestClient` API:

```java
webTestClient.get()
        .uri("/api/me")
        .exchange()
        .expectStatus().isUnauthorized()
        .expectHeader().valueMatches(
                HttpHeaders.WWW_AUTHENTICATE, "^Bearer.*")
        .expectBody()
        .jsonPath("$.code").isEqualTo("AUTHENTICATION_REQUIRED");
```

This example assumes a Reactive application configured with Bearer authentication, a custom JSON error body, and a response challenge. Header matcher methods may use `valueEquals`, `valueMatches`, or `value` depending on the check; select the API matching your Spring Test version.

For redirects, you can use `expectStatus().is3xxRedirection()` and `expectHeader().valueEquals(HttpHeaders.LOCATION, "/signin")`. For JSON errors, `expectBody().jsonPath(...)` verifies the corresponding fields. If you need to inspect a specific Reactive principal, combine with reactive security-context testing; do not port Servlet matchers to WebFlux.

## 12. Common Mistakes and How to Fix Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Status 401 is right, but `WWW-Authenticate` is missing | Custom entry point omits the challenge or uses another scheme | Review authentication scheme and handler; clarify whether challenge is in the contract |
| `Basic` header tested with `Bearer` | Endpoint uses resource server rather than HTTP Basic | Assert the scheme matching the `SecurityFilterChain` |
| Redirect status is right, but `Location` is wrong | Login page, context path, request cache, or success handler differs from expectation | Check login configuration and saved requests |
| Redirect URL with dynamic query parameters makes test fail | `state`, `nonce`, `code_challenge`, or continue parameter changes | Parse the URI and assert stable parameters |
| JSON path not found | Handler returned an empty body, HTML, or another media type | Inspect actual response and error handler configuration |
| Test expects `ProblemDetail` by default | Spring Security entry points/handlers do not auto-generate this body in all configs | Configure custom handlers before asserting Problem Details |
| Header has multiple challenges, but test reads only one value | Response has multiple values for the same header name | Use `stringValues` or inspect each value |
| Mock JWT has error body, yet decoder is untested | Request post-processor bypasses real token validation | Write Bearer token tests passing through the decoder/filter chain |

Header/body issues rarely reside in the controller. For security responses, identify which filter or handler produced the response before modifying application code.

## 13. Hands-On Exercise

Using a Spring Security application with Basic API, form login, and resource server, complete the following:

1. Write an anonymous test calling the Basic API: verify 401, `unauthenticated()`, and `WWW-Authenticate` starting with `Basic`.
2. Configure login page `/signin`; write a test verifying an HTML request redirects to this URL and assert `Location`.
3. Write a Bearer API test missing a token: verify 401 and a `Bearer` challenge. Then create a mocked JWT missing a scope and verify 403.
4. Create a custom authentication entry point returning JSON with `code` and `message`; write a test verifying status, content type, and both JSON fields.
5. If using Problem Details, verify `application/problem+json`, `title`, `status`, and the `code` extension field.
6. Create a document-creation endpoint returning 201 and `Location`; distinguish this assertion from a 302 redirect.
7. If OAuth2 Login is enabled, check the authorization redirect by parsing the URI and verifying `client_id`, `response_type`, and `state` without hardcoding `state`.

**Completion criteria:** The learner chooses the right matchers for `Location`, `WWW-Authenticate`, and response bodies; explains why values can vary depending on handlers; and writes tests that accurately reflect the HTTP contract clients rely on.

## Official References

- [Spring Security — MockMvc Result Matchers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/result-matchers.html)
- [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security — HTTP Basic](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/basic.html)
- [Spring Security — Form Login](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/form.html)
- [Spring Security — OAuth2 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html)
- [Spring Security — OAuth2 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
