# OidcIdToken, OidcUserInfo, and Where Each Claim Comes From

## 1. The Same Claim Can Come From Two Sources

An application uses OpenID Connect (OIDC) to log users in and displays their email on a profile page. After a successful login, Spring Security provides `OidcUser`. However, the user's `email` claim might be inside the **ID Token**, inside the **UserInfo response**, in both, or absent altogether.

Example responses from an Identity Provider (OpenID Provider - OP):

**ID Token (illustrative payload):**

```json
{
  "iss": "https://login.example.test",
  "sub": "subject-123",
  "aud": "web-client",
  "iat": 1796000000,
  "exp": 1796003600,
  "email": "old@example.test",
  "email_verified": false
}
```

**UserInfo response:**

```json
{
  "sub": "subject-123",
  "email": "new@example.test",
  "email_verified": true,
  "given_name": "An",
  "family_name": "Nguyễn"
}
```

For the same user, the two sources contain different emails. If you only call `oidcUser.getEmail()`, the application cannot accurately explain **which source that email came from**. That is why you need to distinguish `OidcIdToken`, `OidcUserInfo`, and the merged claims map of `OidcUser`.

This lesson belongs to the **OAuth2 and OIDC Login** chapter in the **SPRING_SECURITY_TESTING** module, aimed at verifying authentication, authorization, and HTTP behavior with `spring-security-test`. The material covers `MockMvc` for Servlet, `WebTestClient` for Reactive, and distinguishes mock OIDC authentication via `oidcLogin()`/`mockOidcLogin()` from testing the real protocol and real tokens.

After this lesson, learners will be able to:

- Read claims accurately from the ID Token or UserInfo without confusing them with the merged map.
- Identify where claims typically appear, when UserInfo is absent, and why the same key can have different values.
- Design a source-selection policy for email, name, and profile information.
- Use mock OIDC tests to catch wrong-source reads, `null` errors, type-mismatch errors, and authorization bugs.
- Clearly state the boundaries of `@WithMockUser`, `SecurityContext`, `oidcLogin()`, and real OIDC integration tests.

## 2. The OIDC Flow and Three Objects Not to Confuse

In a typical Authorization Code Flow, the browser is redirected to the OP to log in; the application exchanges the authorization code for tokens, verifies the ID Token, and then—depending on configuration—uses the access token to call the UserInfo Endpoint.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant A as Spring Security OIDC Client
    participant P as OpenID Provider
    B->>A: GET /me
    A-->>B: 302 to Authorization Endpoint
    B->>P: Log in and grant consent
    P-->>B: Redirect with code and state
    B->>A: Callback (code, state)
    A->>P: Exchange code at Token Endpoint
    P-->>A: ID Token and Access Token
    A->>A: Verify ID Token
    opt Configured and eligible to call UserInfo
        A->>P: GET UserInfo with Access Token
        P-->>A: UserInfo JSON containing sub
        A->>A: Match subject and build OidcUser
    end
    A-->>B: Valid login session
```

| Object | What Is It Used For? | Notes |
|---|---|---|
| **ID Token** | Asserts the authentication event and user identity **to the OIDC client** | Usually a signed JWT with `iss`, `sub`, `aud`, `iat`, `exp`; may also carry profile claims |
| **UserInfo response** | Returns user information when the client queries the UserInfo Endpoint | JSON containing `sub`, potentially with `email`, `name`, `picture`, etc. depending on scope, consent, and OP |
| **Access Token** | Authorizes the client to access resources, including the UserInfo Endpoint | Not automatically an ID Token; can be a JWT or an opaque token |

**An ID Token is not an access token.** The `aud` of an ID Token is typically tied to the OIDC client's `client_id`; you must not use it as a bearer credential to call a resource server API simply because the ID Token contains `email`. Rules for verifying API JWT access tokens and rules for verifying ID Tokens in OIDC login have separate boundaries.

In some applications, the UserInfo Endpoint is not called because the provider does not declare the endpoint, scope/consent is unsuitable, or the UserInfo retrieval service is customized. **`OidcUser.getUserInfo()` can be `null`**, even when the user logged in validly with OIDC.

## 3. Spring Security APIs: Direct Sources vs. Merged Source

Commonly used APIs:

| API | Source | Meaning |
|---|---|---|
| `OidcUser.getIdToken()` | `OidcIdToken` | Directly reads the ID Token attached to the principal |
| `OidcUser.getUserInfo()` | `OidcUserInfo` | Reads UserInfo if present; may be `null` |
| `OidcUser.getClaims()` | Merged map | Convenient for UIs, but does not reveal the provenance of each key |
| `OidcUser.getEmail()`, `getFullName()` | Principal accessors | Do not indicate whether email/name came from the ID Token or UserInfo |
| `OidcIdToken.getClaims()` | Claims specific to the ID Token | Suitable for checking ID Token provenance |
| `OidcUserInfo.getClaims()` | Claims specific to UserInfo | Suitable for checking UserInfo provenance |

Example:

```java
OidcIdToken idToken = oidcUser.getIdToken();
OidcUserInfo userInfo = oidcUser.getUserInfo();

Object fromIdToken = idToken.getClaims().get("email");
Object fromUserInfo = userInfo == null
    ? null
    : userInfo.getClaims().get("email");
Object fromMergedPrincipal =
    oidcUser.getClaims().get("email");
```

These three reads are not equivalent. `DefaultOidcUser` builds merged claims from the ID Token and UserInfo; when the same key is present in both sources, the value visible via `getClaims()` depends on the merging rules of the implementation and version. If a business requirement is **"read email from UserInfo"**, read `getUserInfo().getClaims()` directly and write a test confirming the source. Do not use the merged value to infer where it came from.

### 3.1. Common Sources of Each Claim

| Claim | Where It May Appear | How to Understand It Correctly |
|---|---|---|
| `iss` | ID Token | Issuer; must match the trusted source in the protocol |
| `sub` | ID Token **and** UserInfo | Subject identifier; when UserInfo is used, both sources **must match** |
| `aud` | ID Token | Audience of the ID Token; can be a string or a collection per spec |
| `iat`, `exp` | ID Token | Issued-at and expiration timestamps |
| `nonce` | ID Token when used by the flow | Binds the ID Token to the authentication request |
| `auth_time`, `acr`, `amr` | Typically ID Token, if issued by OP | Authentication time and context |
| `name`, `given_name`, `family_name` | ID Token or UserInfo | Depends on the OP and `profile` scope |
| `preferred_username` | ID Token or UserInfo | Display name; mutable, does not replace `sub` |
| `email`, `email_verified` | ID Token or UserInfo | Check email and verification status from the same source |
| `picture`, `locale`, `zoneinfo` | ID Token or UserInfo | Profile claims depending on scope/consent |
| `phone_number`, `address` | ID Token or UserInfo | Private data; should not be logged indiscriminately |

Profile claims are not guaranteed to appear in every token or response. The `openid` scope identifies an OIDC request; `profile`, `email`, `address`, and `phone` relate to requested info groups, **without guaranteeing that the OP will return all of them**.

### 3.2. Two Levels of "Claim Source"

You must distinguish:

1. **Protocol source:** Is the claim in the ID Token returned by the Token Endpoint, or in the JSON from the UserInfo Endpoint?
2. **Java source:** Does the application read `OidcIdToken`, `OidcUserInfo`, or the merged `OidcUser`?

A log line that only prints `OidcUser.getEmail()` does not prove the protocol source. To know for certain, observe each source and how the OIDC principal/service is implemented.

## 4. Practical Example: API Exposing Claim Sources

To test easily, we create an endpoint `GET /me/claim-sources` that returns only a few fields for learning purposes, without exposing the raw ID Token or full profile.

```java
@RestController
class OidcClaimController {

    @GetMapping("/me/claim-sources")
    ClaimSources claims(@AuthenticationPrincipal OidcUser user) {
        if (user == null) {
            throw new ResponseStatusException(
                HttpStatus.UNAUTHORIZED);
        }

        OidcIdToken idToken = user.getIdToken();
        OidcUserInfo userInfo = user.getUserInfo();
        Map<String, Object> tokenClaims = idToken.getClaims();
        Map<String, Object> infoClaims = userInfo == null
            ? Map.of()
            : userInfo.getClaims();

        return new ClaimSources(
            idToken.getSubject(),
            textClaim(tokenClaims, "email"),
            textClaim(infoClaims, "email"),
            textClaim(infoClaims, "given_name"),
            userInfo != null
        );
    }

    private static String textClaim(
            Map<String, Object> claims, String name) {
        Object value = claims.get(name);
        return value instanceof String text ? text : null;
    }

    record ClaimSources(
        String subject,
        String idTokenEmail,
        String userInfoEmail,
        String userInfoGivenName,
        boolean userInfoAvailable
    ) {}
}
```

The example uses Java 17+, Spring MVC, and basic imports: `@RestController`, `@GetMapping`, `@AuthenticationPrincipal`, `OidcUser`, `OidcIdToken`, `OidcUserInfo`, `Map`, `HttpStatus`, `ResponseStatusException`. In an application, the endpoint should be protected by the `authenticated()` security rule; an unexpected principal case should never turn into a response containing another user's data.

Explanation of the self-defined contract:

- `subject` is read from the ID Token.
- `idTokenEmail` is read exclusively from `OidcIdToken`.
- `userInfoEmail` and `userInfoGivenName` are read exclusively from `OidcUserInfo`.
- `userInfoAvailable` indicates whether a UserInfo object is present.
- If a claim is missing or not a string, `textClaim` returns `null` instead of performing an unsafe cast.

This is an illustrative API for testing, not a mandatory JSON format from Spring Security. In production, return only information permitted for display and follow privacy rules.

## 5. Verifying Servlet Behavior with MockMvc and oidcLogin()

You need Spring Security test dependencies matching the application's version:

```kotlin
// build.gradle.kts
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-client")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

`SecurityMockMvcRequestPostProcessors.oidcLogin()` creates a mock OIDC authentication. With `idToken(...)` and `userInfoToken(...)`, tests can place each claim in the exact source without needing an OP, token endpoint, or network connection.

```java
@SpringBootTest
@AutoConfigureMockMvc
class OidcClaimMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void keepsClaimSourcesSeparate() throws Exception {
        mvc.perform(get("/me/claim-sources").with(
                oidcLogin()
                    .idToken(token -> token
                        .claim("sub", "subject-123")
                        .claim("email", "id@example.test")
                        .claim("email_verified", false))
                    .userInfoToken(info -> info
                        .claim("sub", "subject-123")
                        .claim("email", "info@example.test")
                        .claim("email_verified", true)
                        .claim("given_name", "An"))
            ))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject")
                .value("subject-123"))
            .andExpect(jsonPath("$.idTokenEmail")
                .value("id@example.test"))
            .andExpect(jsonPath("$.userInfoEmail")
                .value("info@example.test"))
            .andExpect(jsonPath("$.userInfoGivenName")
                .value("An"))
            .andExpect(jsonPath("$.userInfoAvailable")
                .value(true));
    }

    @Test
    void userInfoWithoutEmailDoesNotInheritIdTokenEmail()
            throws Exception {
        mvc.perform(get("/me/claim-sources").with(
                oidcLogin()
                    .idToken(token -> token
                        .claim("sub", "subject-123")
                        .claim("email", "id-only@example.test"))
                    .userInfoToken(info -> info
                        .claim("sub", "subject-123")
                        .claim("given_name", "An"))
            ))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.idTokenEmail")
                .value("id-only@example.test"))
            .andExpect(jsonPath("$.userInfoAvailable")
                .value(true));
    }
}
```

Basic static imports: `MockMvcRequestBuilders.get`, `MockMvcResultMatchers.status/jsonPath`, `SecurityMockMvcRequestPostProcessors.oidcLogin`. Also required are `@Test`, `@SpringBootTest`, `@AutoConfigureMockMvc`, `@Autowired`, and `MockMvc`. The test assumes `OidcClaimController` and the required security chain are loaded in the application; with `@WebMvcTest`, you must explicitly import the needed configurations.

**Why intentionally set different emails?** If the controller reads `user.getEmail()` for both `idTokenEmail` and `userInfoEmail`, the two values will wrongly match and at least one assertion will fail. If a test uses the same email in both sources, a wrong-source read bug is very hard to spot.

The second test demonstrates another situation: **UserInfo exists without an email**, while the ID Token has an email. Because the code chooses the source explicitly, it does not silently pull the email from the ID Token into the `userInfoEmail` field.

For JSON responses with `null` fields, serialization depends on Jackson configuration (for example, whether null fields are omitted). When testing a null `userInfoEmail`, choose `jsonPath(...).value(nullValue())` or `doesNotExist()` according to your real JSON contract; do not mistake that for an OIDC difference.

### 5.1. When UserInfo Is Completely Absent

`OidcUser.getUserInfo()` can return `null`. To test this branch reliably, you can construct a `DefaultOidcUser` from **only an ID Token** and pass it to `oidcLogin().oidcUser(...)`:

```java
@Test
void supportsPrincipalWithoutUserInfo() throws Exception {
    Instant now = Instant.now();
    OidcIdToken idToken = new OidcIdToken(
        "fake-test-id-token",
        now.minusSeconds(10),
        now.plusSeconds(300),
        Map.of(
            "iss", "https://login.example.test",
            "sub", "subject-123",
            "aud", List.of("web-client"),
            "email", "only-id@example.test"
        )
    );

    OidcUser principal = new DefaultOidcUser(
        List.of(new SimpleGrantedAuthority("OIDC_USER")),
        idToken
    );

    mvc.perform(get("/me/claim-sources")
            .with(oidcLogin().oidcUser(principal)))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.idTokenEmail")
            .value("only-id@example.test"))
        .andExpect(jsonPath("$.userInfoAvailable")
            .value(false));
}
```

Additional imports: `Instant`, `List`, `Map`, `DefaultOidcUser`, and `SimpleGrantedAuthority`. The string `fake-test-id-token` is neither signed nor decoded; the test only constructs the principal in memory. **Do not call this a real ID Token signature test.**

### 5.2. Claims Are Not Authorities

`OidcUser` has claims and authorities. Having a `groups` or `roles` claim in the token **does not automatically grant the corresponding authority** if the application has no mapping configured. When an endpoint is protected with `hasAuthority("ROLE_MEMBER")`, you can verify:

```java
mvc.perform(get("/me/claim-sources").with(
        oidcLogin().authorities(
            new SimpleGrantedAuthority("ROLE_MEMBER"))))
    .andExpect(status().isOk());

mvc.perform(get("/me/claim-sources").with(
        oidcLogin().authorities(
            new SimpleGrantedAuthority("ROLE_GUEST"))))
    .andExpect(status().isForbidden());
```

The two assertions above are only valid if the endpoint actually has the `ROLE_MEMBER` rule. If the application only requires `authenticated()`, you cannot expect 403 for an authenticated user lacking a role. Check the matcher, method security, and the rules that convert claims into `GrantedAuthority`.

## 6. Verifying Reactive Behavior with WebTestClient and mockOidcLogin()

In WebFlux, apply a similar claim-setup approach using `WebTestClient` and `SecurityMockServerConfigurers.mockOidcLogin()`:

```java
@SpringBootTest
@AutoConfigureWebTestClient
class OidcClaimWebFluxTest {

    @Autowired
    WebTestClient client;

    @Test
    void keepsClaimsSeparateInReactiveEndpoint() {
        client.mutateWith(mockOidcLogin()
                .idToken(token -> token
                    .claim("sub", "reactive-456")
                    .claim("email", "id@reactive.example.test"))
                .userInfoToken(info -> info
                    .claim("sub", "reactive-456")
                    .claim("email", "info@reactive.example.test")
                    .claim("given_name", "Bình")))
            .get()
            .uri("/me/claim-sources")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.subject").isEqualTo("reactive-456")
            .jsonPath("$.idTokenEmail")
                .isEqualTo("id@reactive.example.test")
            .jsonPath("$.userInfoEmail")
                .isEqualTo("info@reactive.example.test")
            .jsonPath("$.userInfoGivenName").isEqualTo("Bình");
    }
}
```

This snippet assumes a WebFlux application already has a `SecurityWebFilterChain`, a handler or controller for `/me/claim-sources`, and a test context loading the relevant beans. The static import is `SecurityMockServerConfigurers.mockOidcLogin`. When building `WebTestClient` manually from an application context, apply the Spring Security test configurer:

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .build();
```

`mockOidcLogin()` operates on a **mock exchange bound to the application context**. If you use `@SpringBootTest(webEnvironment = RANDOM_PORT)` to send HTTP requests over a real port, it does not automatically inject the mock authentication into the server. To test real HTTP, you must perform login or supply credentials according to the server's authentication mechanism.

`OidcUser` data sources do not change between Servlet and Reactive: `getIdToken()` and `getUserInfo()` remain two separate sources. The difference lies in the security filter chain and the mechanism that attaches the principal to the request.

## 7. Missing Claims, Wrong Types, and Defining Policy

Do not cast without checking:

```java
// Wrong: prone to ClassCastException if the claim is not a String.
String email = (String) user.getClaims().get("email");
```

It is better to check types, missing keys, and blank data:

```java
static Optional<String> nonBlankString(
        Map<String, Object> claims, String key) {
    Object value = claims.get(key);
    if (value instanceof String text && !text.isBlank()) {
        return Optional.of(text);
    }
    return Optional.empty();
}
```

| Claim State | `containsKey` | `get` | How to Handle |
|---|---|---|---|
| Key absent | false | null | Treat as missing |
| Key present with JSON null | true | null | Define explicit policy |
| Number type instead of string | true | `Number` | Do not blindly convert to string |
| Empty string | true | `""` | Check `isBlank()` if needed |
| Email string | true | `String` | Not enough to prove the email is verified |

An `email_verified` claim is a Boolean (per the OIDC specification), so if a test sets the string `"true"`, do not accidentally treat it as boolean true. With data from a real OP, validation/conversion should follow the standard and issuer policy.

### 7.1. Choosing a Verified Email While Preserving Source

The application should clearly define **when** an email is used and **which source** takes priority. For example, consider this policy:

- Prefer the email in UserInfo **if** UserInfo itself has `email_verified=true` (boolean).
- If not met, evaluate the `email` / `email_verified` pair in the ID Token.
- If neither source qualifies, return a missing status; never treat an unverified email as trustworthy.

```java
record ChosenEmail(String value, String source) {}

static Optional<String> verifiedEmail(
        Map<String, Object> claims) {
    Object email = claims.get("email");
    Object verified = claims.get("email_verified");

    if (email instanceof String text
            && !text.isBlank()
            && Boolean.TRUE.equals(verified)) {
        return Optional.of(text);
    }
    return Optional.empty();
}

static Optional<ChosenEmail> chooseEmail(OidcUser user) {
    OidcUserInfo info = user.getUserInfo();

    if (info != null) {
        Optional<String> fromInfo = verifiedEmail(info.getClaims());
        if (fromInfo.isPresent()) {
            return Optional.of(
                new ChosenEmail(fromInfo.get(), "user_info"));
        }
    }

    return verifiedEmail(user.getIdToken().getClaims())
        .map(email -> new ChosenEmail(email, "id_token"));
}
```

This is an **illustrative application policy**, not a mandatory rule of OIDC or `DefaultOidcUser`. An application can forbid fallback altogether, require additional verification, or use only UserInfo. What matters is that the policy is explicit in code/tests and `email_verified` is read **from the same source as the email**.

Recommended test matrix:

| ID Token | UserInfo | Result per Illustrative Policy |
|---|---|---|
| Email A, verified=false | Email B, verified=true | B, `user_info` |
| Email A, verified=true | Email B, verified=false | A, `id_token` |
| Email A, verified=false | No UserInfo | No email selected |
| Email A, verified=true | UserInfo missing email | A, `id_token` |
| Email A, verified=true | Email B, verified is string `"true"` | A, `id_token` |

To verify the claim source accurately, use different emails in the two sources in tests. Matching values easily hide wrong-source bugs.

## 8. UserInfo Must Share the Same Subject as the ID Token

`sub` is the subject identifier in OIDC. When the client fetches UserInfo, **`sub` in the UserInfo response must match the ID Token's `sub` exactly**. Otherwise, the UserInfo data may belong to another user; do not use it to update a profile.

Illustrative check in a custom UserInfo handler:

```java
OidcIdToken idToken = user.getIdToken();
OidcUserInfo userInfo = user.getUserInfo();

if (userInfo != null
        && !Objects.equals(
            idToken.getSubject(),
            userInfo.getSubject())) {
    throw new IllegalStateException(
        "Mismatched subject in OIDC UserInfo");
}
```

`IllegalStateException` here only illustrates the **data constraint**. In real OIDC login, a mismatch must be handled as a **safe authentication failure** when receiving UserInfo, rather than letting an arbitrary exception leak details or cause an uncontrolled 500. When writing a custom `OidcUserService` or reactive service, preserve Spring Security's subject checks and protocol rules.

**Do not use email as an immutable identifier.** Email, name, and `preferred_username` can change. Internal accounts are typically linked by the **`(iss, sub)` pair**. Providers may use pairwise subjects, so do not assume `sub` stays the same across all clients/sectors.

An `oidcLogin()` test only attaches claims created by the test; it **does not prove that a real UserInfo endpoint was checked against `sub`**. To prove that, you need an integration test of the OIDC login flow against a mock OP.

## 9. Choosing the Right Principal Type: @WithMockUser, oauth2Login, and oidcLogin

| Tool | What It Can Test | What It Does Not Prove |
|---|---|---|
| `@WithMockUser` | Authorization with username/roles in `SecurityContext` | That principal is `OidcUser` or has ID Token/UserInfo sources |
| `with(user(...))` | Standard mock Servlet user | ID Token and UserInfo claims |
| `with(oauth2Login())` | Mock `OAuth2User` login | Presence of OIDC `OidcIdToken` and `OidcUserInfo` |
| `with(oidcLogin())` | Using a mock OIDC principal in MockMvc | ID Token signature, callback, and UserInfo network call |
| `mutateWith(mockOidcLogin())` | OIDC authentication in a mock WebFlux exchange | OIDC flow over a real HTTP server |
| `with(authentication(...))` or `securityContext(...)` | Manually supplying an authentication for tests | Token parser/validator does not run automatically |
| JWT `with(jwt())`, `mockJwt()` | Resource server authorization with a mock JWT | OIDC ID Token login, UserInfo, real signature verification |

`@WithMockUser` usually creates a `UsernamePasswordAuthenticationToken` with a non-`OidcUser` principal. If a controller requires `@AuthenticationPrincipal OidcUser`, the test must use `oidcLogin()` or build an `Authentication` holding an OIDC principal of the right type.

Both OAuth2 Client and Resource Server can use JWTs, yet their purposes differ. **`oidcLogin()`** mocks a logged-in OIDC user; **`jwt()`** mocks a resource server JWT authentication. Do not substitute one for the other when you need to test the `email` claim in UserInfo.

## 10. Why Mock OIDC Login Tests Are Not Enough for the Real Protocol

Example:

```java
mvc.perform(get("/me/claim-sources").with(
    oidcLogin()
        .idToken(token -> token.claim("sub", "subject-123"))
));
```

This snippet helps test logic after a principal already exists. It does **not** test:

- Redirecting to the Authorization Endpoint with the right `client_id`, `redirect_uri`, `state`, and `scope`.
- The authorization code callback and corresponding protocol constraints.
- The ID Token's signature, issuer, audience, lifetime, or nonce.
- Using the access token when calling the UserInfo Endpoint.
- Whether UserInfo JSON is read/validated properly, and whether `sub` matches the ID Token.
- Authority mapping from real OP claims, if the mock test manually set authorities.

To test thoroughly, set up a mock OpenID Provider with authorization, token, JWKS, and UserInfo endpoints; run the callback in a test client that preserves session/cookies. You can use WireMock or an equivalent mock server to control responses, verify that the application actually calls UserInfo, and confirm it rejects a mismatched `sub`.

Your test suite should be layered:

1. **Controller/service tests with `oidcLogin()`:** claim sources, priority policies, nulls, wrong types, and authorization.
2. **OIDC client integration tests:** issuer/JWKS and ID Tokens signed with test keys; authorization-code callback, UserInfo call, subject consistency.
3. **HTTP allow/deny tests:** unauthenticated receives redirect or 401 per entry point; authenticated lacking permission receives 403; sufficient permission receives 200 if the controller succeeds.
4. **Separate Resource Server JWT bearer tests:** when verifying real access tokens, send the `Authorization: Bearer` header through `JwtDecoder`/`ReactiveJwtDecoder` instead of using `oidcLogin()`.

## 11. Common Pitfalls and How to Verify

| Symptom | Common Cause | Verification / Fix |
|---|---|---|
| `getUserInfo() == null` | Client did not fetch UserInfo, OP provides no endpoint, or scope/config does not trigger it | Test both with and without UserInfo; avoid null dereference |
| Email in UI differs from ID Token payload | Overlapping claim across both sources, merged by principal | Read `getIdToken()` and `getUserInfo()` separately |
| Email missing despite `email` scope | OP does not return it, different consent/policy, UserInfo not called | Check provider config and integration test |
| `ClassCastException` when reading claim | Missing or wrong-typed claim | Check `instanceof` and contract |
| Email displayed even when `email_verified=false` | Application has not enforced policy | Read email + verified from the same source |
| `@WithMockUser` test does not populate OIDC data | Mock user is not an OIDC principal | Use `oidcLogin()`/`mockOidcLogin()` |
| Has `roles` claim but gets 403 | Claim not mapped to authority or missing rule | Check `GrantedAuthority` and security matcher |
| Mock test passes but real login fails | Mock bypasses the OAuth2/OIDC protocol | Write integration test with mock OP, ID Token verification, and UserInfo |
| `sub` differs across the two sources | Inconsistent UserInfo response | Reject in the authentication flow; do not use the data |
| Resource Server test fails even though OIDC login passes | ID Token differs from access token and its verification | Separate tests by token type and security chain |

When debugging, you may log **claim names, source, and presence/absence of UserInfo** in the test environment. Do not log full ID Tokens, access tokens, emails, phone numbers, addresses, or personal identity data from an OP. When comparing payloads, use mock accounts and fake data in fixtures.

## 12. Comprehensive Practice Exercise

Create the `GET /me/claim-sources` API and an email-selection function with an explicit source policy. Write the following test cases:

1. **Both ID Token and UserInfo have email, with different values:** each field reflects its exact source.
2. **ID Token has email, UserInfo has no email:** do not fall back automatically for the UserInfo-only field.
3. **UserInfo has name but lacks email:** the API still returns the name.
4. **No UserInfo object:** `userInfoAvailable=false`, no `NullPointerException` thrown.
5. **UserInfo `email_verified=true`, ID Token false:** if policy prioritizes verified email, select UserInfo.
6. **`email_verified` is the string `"true"`:** do not treat as boolean true.
7. **OIDC principal with/without authority:** verify 200/403 against real rules.
8. **Unauthenticated:** verify redirect or 401 per the application's entry point.
9. **UserInfo `sub` differs from ID Token:** integration test must reject inconsistent data.
10. **Reactive:** repeat at least the different-source email case with `WebTestClient` + `mockOidcLogin()`.

**Completion criteria:** Explain and prove which claims are read directly from `OidcIdToken`, which from `OidcUserInfo`, when UserInfo can be absent, how to test colliding/missing/typed claims, and why `OidcUser.getClaims()` is not sufficient proof of provenance. Also clearly distinguish **business logic tests with a mock OIDC principal** from **tests verifying the real OIDC/ID Token/UserInfo protocol**.
