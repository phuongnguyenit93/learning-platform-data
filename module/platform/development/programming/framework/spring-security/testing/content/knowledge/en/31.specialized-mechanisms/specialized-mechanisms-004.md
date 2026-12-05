# Verifying the SAML2 Flow, Signatures, and Assertion Conditions with Real Components When Needed

In a Spring Security application acting as a **SAML 2.0 Service Provider (SP)**, a test that returns HTTP 200 with a pre-attached principal proves that the controller allows an authenticated user to access it. However, that test **does not prove** that the system verified the XML signature of the SAML Response, the Identity Provider's (IdP) certificate, assertion validity timestamps, audience, recipient, or correlation with the AuthnRequest.

This lesson belongs to the **Specialized Mechanisms** chapter of the **SPRING_SECURITY_TESTING** module. The overall goal of the module is to verify authentication, authorization, and HTTP protection using **spring-security-test** on Servlet and Reactive stacks, via MockMvc, WebTestClient, SecurityContext, and specialized login/delegation mechanisms. For **SAML2 Login**, we must distinguish two layers:

- **Testing post-login behavior:** supply a mocked `Saml2Authentication` to test controllers and authorization rules; fast and IdP-independent.
- **Testing the real flow and validation:** let Spring Security process the AuthnRequest, ACS callback, and a SAML Response signed with a **real test key**, using trusted SP/IdP configuration; test both successful responses and each invalid condition individually.

Core principle: **never disable signature checks or assertion condition checks just to make tests "green"**. Instead, build a valid SAML fixture and intentional invalid variants.

## 1. Locating SAML2 in Spring Security Architecture

SAML2 Web Browser SSO is a different protocol from OAuth2/OIDC:

| Aspect | SAML2 Login | OAuth2/OIDC Login |
| --- | --- | --- |
| Core objects | XML `AuthnRequest`, `Response`, `Assertion` | Authorization code, token response, JWT ID token (OIDC) |
| Authentication payload from IdP | SAML Response/assertion and XML signature | Tokens/ID token and validation mechanisms |
| Trust key | IdP signature verification certificate in relying-party registration | JWKS/issuer configuration of the OIDC provider, depending on flow |
| Receiving endpoint | Assertion Consumer Service (ACS), typically accepting `SAMLResponse` | Redirect URI callback typically accepting `code`, `state` |
| Request/response correlation | `InResponseTo`, request repository, `RelayState`, and related SAML constraints | `state`, nonce (OIDC), PKCE when applicable |
| Post-authentication principal | Typically `Saml2AuthenticatedPrincipal` inside `Saml2Authentication` | `OAuth2User` or `OidcUser` |
| Test helper | `saml2Login()` for MockMvc (if supported by the version) | `oauth2Login()`, `oidcLogin()` |

Never use `jwt()` or `oidcLogin()` and conclude that SAML2 has been verified. They simulate different Authentication types; a `SecurityContext` constructed in a test **does not prove** the login protocol executed.

In modern Spring Security, **SAML2 Service Provider login is a Servlet stack feature**. Do not assume identical APIs exist on WebFlux merely because `WebTestClient` exists; Reactive is contrasted at the end of this lesson.

### Roles That Are Easily Confused

- **IdP:** authenticates the user and issues the SAML Response/assertion.
- **SP / Relying Party:** the Spring Security application that receives the assertion, validates it, and creates the application's session/Authentication.
- **`RelyingPartyRegistration`:** configures the trust relationship between SP and IdP, including registration ID, SP entity ID, ACS, and the IdP's signature verification credentials.
- **`Saml2Authentication`:** the Authentication produced after Spring Security successfully processes a SAML Response.
- **`Saml2AuthenticatedPrincipal`:** a principal holding NameID and SAML attributes, though those attributes are trustworthy **only after** validation according to the SP's policy.

A Base64-encoded `SAMLResponse` does not automatically constitute proof of identity. Base64 encoding merely transports XML; **it provides neither integrity nor authentication**.

## 2. The SP-Initiated Login Flow to Test

In the common default Servlet configuration:

1. The browser visits a protected route; the application may redirect to a login page.
2. The browser initiates SAML2 login at `/saml2/authenticate/{registrationId}`, such as `corporate`.
3. Spring Security generates an **AuthnRequest**, stores request-correlation data, and sends a redirect or form to the IdP per the configured SAML binding.
4. The IdP authenticates the user, builds a **SAML Response containing an assertion**, and signs it with the appropriate private key.
5. The browser submits the callback to the **ACS**, typically `POST /login/saml2/sso/{registrationId}` by default, with `SAMLResponse` and optionally `RelayState`.
6. The SP decodes it, verifies the signature/trust relationship, checks assertion status/conditions and request correlation, and creates `Saml2Authentication`.
7. Spring Security saves the SecurityContext per configuration; subsequent requests using the session are allowed on protected routes.

```mermaid
sequenceDiagram
    participant B as Browser
    participant SP as Spring Security SP
    participant IdP as Test IdP
    B->>SP: GET /saml2/authenticate/corporate
    SP->>SP: Create and store AuthnRequest
    SP-->>B: Redirect with SAMLRequest and RelayState
    B->>IdP: Deliver AuthnRequest to IdP
    IdP->>IdP: Authenticate, create, and sign Assertion
    IdP-->>B: POST form containing SAMLResponse
    B->>SP: POST /login/saml2/sso/corporate
    SP->>SP: Verify signature, issuer, time, audience, recipient, InResponseTo
    alt Valid
        SP-->>B: Establish session / success redirect
        B->>SP: GET /saml/me with session cookie
        SP-->>B: 200 + identity from Saml2Authentication
    else Invalid
        SP-->>B: Handle authentication error, create no trusted session
    end
```

This is the **SP-initiated** model. With IdP-initiated/unsolicited SSO, the SP may not have a pending AuthnRequest; the policy permitting or forbidding this response type must be explicitly defined and tested separately. Do not infer that an SP-initiated test covers unsolicited login.

### RelayState Does Not Replace a Signature

`RelayState` can help preserve request context and round-trip correlation. It is not an identity-proving token and does not replace XML signature verification. `InResponseTo` on the Response or SubjectConfirmationData must be evaluated per SP policy and stored AuthnRequest state. Never trust a client-supplied `RelayState` to select a user or bypass request correlation.

## 3. Critical Conditions in a SAML Response/Assertion

A valuable test suite should first build a **valid** assertion and then alter exactly **one** condition per negative case. Important properties to examine:

| Field / structure | Security significance | Negative case to test |
| --- | --- | --- |
| Response/Assertion `Issuer` | Identifies the issuing IdP | Issuer differs from trusted IdP |
| XML `Signature` and IdP certificate | Proves signed content and trusted signing key | Tampered signature, untrusted key |
| `StatusCode` | Outcome of IdP processing, e.g. `Success` | Error status, login denied |
| `AudienceRestriction/Audience` | Which SP entity ID the assertion is intended for | Audience points to another app |
| `Conditions.NotBefore` | Earliest instant the assertion is valid | Assertion not yet valid |
| `Conditions.NotOnOrAfter` | Expiration instant, exclusive upper bound | Assertion expired |
| `SubjectConfirmationData.Recipient` | ACS permitted to receive the bearer assertion | Recipient differs from ACS endpoint |
| `SubjectConfirmationData.NotOnOrAfter` | Expiration of bearer subject confirmation | Subject confirmation expired |
| `SubjectConfirmationData.InResponseTo` | Binds assertion to the matching AuthnRequest | ID of a different AuthnRequest |
| `Response.Destination` | Target URL of the response per binding/policy | Destination differs from ACS |
| `NameID` and attributes | Principal identity and attributes issued by IdP | Missing required NameID or attributes failing policy |

`NotBefore` and `NotOnOrAfter` values must account for configured **clock skew** and stable test clocks. If you set an assertion to expire one second before `now`, a validator allowing clock skew may still accept it; choose timestamps comfortably outside the skew window or control the clock.

**Never mutate XML after signing to test a wrong audience or expiration.** Doing so usually invalidates the signature first, causing the test to fail **due to the signature** rather than the condition you intended to verify. Construct the assertion with the wrong audience/timestamps **before signing**, then re-sign it with the test IdP key trusted by the SP.

Conversely, the **tampered signature** test should start with valid signed content and intentionally alter a byte inside the signed scope to verify that the SP rejects broken integrity.

## 4. Signature Rules: What Is Signed, Which Key Is Trusted?

SAML allows different structures and signing schemes depending on the IdP and configuration: the **Response**, the **Assertion**, or both may be signed. Which form the SP accepts must align with the real IdP contract.

A fixture with syntactically valid XML signing using a certificate **absent from the trust configuration** must still be rejected. Likewise, the mere presence of a `Signature` element in a Response does not prove the SP verified it.

Security checklist for the verification layer:

1. Confirm the XML signature references the exact element used for authentication; reject XML Signature Wrapping.
2. Use the IdP trust credentials configured in `RelyingPartyRegistration` or an appropriately authenticated metadata source.
3. Never disable validation steps or accept "any certificate" in integration tests.
4. Test Response/assertion signing requirements per the deployment contract, including cases where one element is signed and the other is not.
5. Use signing algorithms and trust settings permitted by current policy; never downgrade standards just to support an old fixture.
6. Never treat Base64-decoded XML strings or custom DOM parsing results as a principal without full validation.

In Spring Security 6.x and across versions, **the concrete OpenSAML provider class can change** (for example across OpenSAML generations). Tests should integrate through Spring Security's `saml2Login()` and `RelyingPartyRegistrationRepository` rather than coupling unnecessarily to internal provider class names.

**Distinguish certificates:**

- **IdP verification** certificate: public key used by the SP to verify signatures from the IdP.
- **SP signing** certificate and private key (if configured): used by the SP to sign AuthnRequests or outbound messages as required by the IdP.
- A **test IdP** key pair is used to sign response fixtures; the public certificate of that same pair must be configured as the IdP verification credential on the test SP.

Never use production private keys in tests, and never print private keys or SAML assertions containing PII into public logs or fixtures.

## 5. Spring Boot Servlet Configuration: Protecting Real Endpoints

An example Spring Boot 3.x, Spring Security 6.x, Java 17+ application uses these core dependencies:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.security:spring-security-saml2-service-provider")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

`spring-security-saml2-service-provider` may depend on the appropriate OpenSAML artifact repository depending on version/build; follow the dependency management guidance for your Spring Security version. Never swap a production dependency for a fake provider just to make tests pass.

Illustrative relying party configuration:

```yaml
spring:
  security:
    saml2:
      relyingparty:
        registration:
          corporate:
            entity-id: "{baseUrl}/saml2/service-provider-metadata/{registrationId}"
            assertion-consumer-service:
              location: "{baseUrl}/login/saml2/sso/{registrationId}"
            assertingparty:
              metadata-uri: https://idp.example.test/saml/metadata
```

`corporate` is the **internal registration ID**. `entity-id` is the SP entity ID; ACS is the Response receiver address; `assertingparty.metadata-uri` describes the IdP and trust keys. The metadata URL here is illustrative only, not a real server for tests to connect to.

In integration tests, override the metadata URI to point to **test IdP metadata** or provide a `RelyingPartyRegistrationRepository` configured with test credentials. Metadata and certificates must match the fixture signing the assertions. Never pull metadata from production unnecessarily; never fetch an uncontrolled certificate and blindly treat it as trusted.

A `SecurityFilterChain` for the application:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SamlSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health").permitAll()
                .requestMatchers("/saml2/authenticate/**",
                    "/login/saml2/sso/**").permitAll()
                .requestMatchers("/saml/reports")
                    .hasAuthority("ROLE_ANALYST")
                .requestMatchers("/saml/**").authenticated()
                .anyRequest().denyAll())
            .saml2Login(Customizer.withDefaults())
            // POSTs from the IdP to the ACS do not carry an SPA CSRF token.
            // Exempt only the SAML ACS endpoint, never disable CSRF globally.
            .csrf(csrf -> csrf.ignoringRequestMatchers(
                "/login/saml2/sso/**"))
            .build();
    }
}
```

When using the SAML POST binding, the IdP lacks a CSRF token issued by the SP; therefore the ACS callback must follow protocol-specific CSRF policy. **Never disable CSRF for all POST requests** or mistake CSRF exemption for bypassing SAML signatures. If the framework already configures an equivalent matcher, avoid duplicating or overly broadening it.

Controller:

```java
import java.security.Principal;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SamlController {

    @GetMapping("/health")
    String health() {
        return "ok";
    }

    @GetMapping("/saml/me")
    String currentUser(Principal principal) {
        // Return only the illustrative name, never raw SAMLResponse/assertion.
        return principal.getName();
    }

    @GetMapping("/saml/reports")
    String reports() {
        return "reports-ready";
    }
}
```

To use `ROLE_ANALYST`, the system must map verified SAML attributes/groups to authorities via explicit business rules; **never treat arbitrary attributes as trusted roles**. This example assumes suitable mapping is configured when testing the reports rule.

## 6. Level 1: MockMvc Simulating Logged-In State with saml2Login()

`spring-security-test` provides `SecurityMockMvcRequestPostProcessors.saml2Login()` in versions supporting SAML2 Login testing. The helper injects a mocked `Saml2Authentication` into the mock request.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.saml2Login;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class SamlControllerAuthorizationTests {

    @Autowired
    MockMvc mvc;

    @Test
    void authenticatedSamlPrincipalCanReadProfile() throws Exception {
        mvc.perform(get("/saml/me").with(saml2Login()))
            .andExpect(status().isOk());
    }

    @Test
    void anonymousRequestDoesNotReadProfile() throws Exception {
        mvc.perform(get("/saml/me"))
            .andExpect(status().is3xxRedirection());
    }
}
```

With a SecurityFilterChain using SAML2 Login and no authentication, a browser request to `/saml/me` is typically redirected to initiate login. If the application customizes `AuthenticationEntryPoint` to return 401 or another policy, adjust the assertion to match the real contract rather than changing production just to match the test.

You can use helpers to test authorities and attributes matching your version's API, for example designing cases like:

| Simulated request | What to assert | Conclusion |
| --- | --- | --- |
| No Authentication | Redirect/401 per entry point | Endpoint is not public |
| `saml2Login()` on `/saml/me` | 200 | Controller accepts an authenticated principal |
| Mocked `Saml2Authentication` lacking `ROLE_ANALYST` on `/saml/reports` | 403 | Authorization rule blocks insufficient privileges |
| Mocked `Saml2Authentication` with `ROLE_ANALYST` | 200 | Authorization rule allows matching authority |

**Mandatory limit to remember:** the helper **does not create an AuthnRequest**, **does not send a `SAMLResponse`**, **does not verify signatures**, and **does not check `AudienceRestriction` or `SubjectConfirmationData`**. Authorization tests at this level are valid, but never label them "SAML signature verification tests."

`@WithMockUser` likewise only supplies a mocked Authentication and does not accurately reproduce `Saml2Authentication`. If the controller relies on SAML attributes/NameID, prefer the SAML helper or a specialized Authentication fixture rather than using a username/password principal and claiming equivalent SAML behavior.

## 7. Level 2: Real SAML Response Integration Using a Test IdP

To test signatures and assertion conditions, **let Spring Security process signed XML itself**, without mocking `Saml2AuthenticationProvider` or injecting `SecurityContext` directly.

Suggested test structure:

```text
src/main/java/
  .../SamlSecurityConfig.java              (keep real configuration)
  .../SamlController.java                  (keep real controller)

src/test/resources/
  saml/idp-test-metadata.xml               (test IdP metadata)
  saml/test-idp-public-cert.pem            (public certificate for SP)
  # Fixture private key used only inside a protected test environment.

src/test/java/
  .../Saml2SignedResponseFlowTests.java
  .../SignedSamlResponseFixture.java       (issues Response with TEST key)
```

The listed files are only a **suggested layout diagram**, not files this lesson creates in this step. The test IdP/fixture can run as a local server or an XML generator using OpenSAML. Running a standalone test IdP also lets you test metadata, login/consent, and browser bindings.

Requirements the fixture **must satisfy**:

1. A `RelyingPartyRegistration("corporate")` whose SP entity ID/ACS matches the URLs the test submits to.
2. The test IdP's public certificate declared as a **trusted verification credential**.
3. The corresponding private key exists only on the test IdP fixture side, never in production SP configuration.
4. The SAML Response includes `Issuer`, `Status=Success`, `Destination`, and assertion/subject confirmation matching the SP.
5. The AuthnRequest is generated by Spring Security; the Response replies with the matching `InResponseTo`.
6. Timestamps are valid within allowed clock skew; Audience equals the SP entity ID and Recipient equals the ACS.
7. The signature is generated **over the exact elements** required by the IdP profile and SP verification policy.

When using the SAML HTTP-POST binding at the ACS, `SAMLResponse` is **Base64-encoded XML**. Never blindly apply the DEFLATE compression used for AuthnRequest HTTP-Redirect binding to HTTP-POST SAMLResponses.

### Capturing AuthnRequest and Session Correctly

In an SP-initiated test:

```java
MvcResult started = mvc.perform(
        get("/saml2/authenticate/corporate"))
    .andExpect(status().is3xxRedirection())
    .andReturn();

String redirectUrl = started.getResponse().getRedirectedUrl();
MockHttpSession session =
    (MockHttpSession) started.getRequest().getSession(false);
```

With the Redirect binding, `redirectUrl` typically carries `SAMLRequest` and `RelayState`. The test fixture must decode the request **per the binding**, extract the request ID, issuer, and ACS requested by the SP, and build the matching Response. That `session` must be passed to the callback so the SP's request repository can correlate the login state.

**Never hardcode `InResponseTo` to a stale ID**, never reuse a session from a different request, and never let the fixture generate an already-expired Response. If the AuthnRequest binding is POST, update the request-reading step for that binding instead of assuming every IdP uses redirect.

## 8. Integration Test Skeleton: Real Signed Callback and Accepted Login

The following is an **intentional integration skeleton**, not a runnable test class until `SignedSamlResponseFixture` and test IdP registration metadata are supplied. The fixture must **genuinely sign the XML** with a test private key so the SP validates it with the test public certificate. Never replace `SignedSamlResponseFixture` with a function that merely Base64-encodes unsigned XML.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.web.util.UriComponentsBuilder;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class Saml2SignedResponseFlowTests {

    @Autowired MockMvc mvc;

    // Test-only component: must be implemented with a real test IdP/OpenSAML.
    @Autowired SignedSamlResponseFixture signedFixture;

    @Test
    void validSignedResponseCreatesAuthenticatedSession()
            throws Exception {

        MvcResult start = mvc.perform(
                get("/saml2/authenticate/corporate"))
            .andExpect(status().is3xxRedirection())
            .andReturn();

        MockHttpSession session =
            (MockHttpSession) start.getRequest().getSession(false);
        assertThat(session).isNotNull();

        String redirectUrl = start.getResponse().getRedirectedUrl();
        assertThat(redirectUrl).isNotBlank();

        // Fixture: decode SAMLRequest from redirect, extract ID,
        // build assertion with valid Audience/Recipient/InResponseTo/time,
        // then sign with the TEST IdP's private key.
        SignedResponse reply = signedFixture.successFor(
            redirectUrl, "alice@example.test");

        MvcResult callback = mvc.perform(
                post("/login/saml2/sso/corporate")
                    .session(session)
                    .param("SAMLResponse", reply.responseBase64())
                    .param("RelayState", reply.relayState()))
            .andExpect(status().is3xxRedirection())
            .andReturn();

        MockHttpSession authenticatedSession =
            (MockHttpSession) callback.getRequest().getSession(false);
        assertThat(authenticatedSession).isNotNull();

        mvc.perform(get("/saml/me").session(authenticatedSession))
            .andExpect(status().isOk());
    }
}

record SignedResponse(String responseBase64, String relayState) {}

// Contract for test fixture (no implementation included in this example):
interface SignedSamlResponseFixture {
    SignedResponse successFor(
        String authorizationRedirectUrl, String nameId);

    SignedResponse withAudienceFor(
        String authorizationRedirectUrl,
        String nameId,
        String audience);
}
```

**Technical note:** upon successful login, the session ID may change due to session fixation protection; retrieve the session returned by the callback instead of assuming the old session ID stayed unchanged. The `RelayState` returned by the fixture should reflect the valid correlation value from the initiation step. If your project uses an authentication success handler returning 200 or a custom redirect URL, adjust expectations to match that handler.

The test above does not use `.with(saml2Login())`: authentication is created **after the filter processes a real SAMLResponse**. It does not exercise a real browser or IdP UI, but it verifies that the SP receives and evaluates signed assertions. To test the full browser, cookie/SameSite, HTTPS proxy, and IdP login, add E2E tests against a test IdP environment.

## 9. Testing Negative Cases for the Exact Failure Reason

One reliable way to craft negative fixtures is to construct a valid Response first, and then **intentionally mutate exactly one attribute and re-sign**, except for tests targeting the signature itself.

| Test case | How to build fixture | Why SP must reject |
| --- | --- | --- |
| Tampered signature | Sign valid response, then alter data inside the signed scope | Signature integrity is broken |
| Signed with unknown key | Sign validly with a key **not** in SP's verification credentials | Signing party is untrusted |
| Missing required signature | Omit signature on assertion/response where required | Origin authenticity requirements not met |
| Invalid `Issuer` | Set wrong issuer and re-sign with test key | Issuing IdP does not match trusted registration |
| `Audience` is another SP | Set wrong AudienceRestriction **before signing** | Assertion is not intended for this app |
| `Conditions.NotBefore` in the future | Set timestamp beyond clock skew, re-sign | Assertion is not yet valid |
| `Conditions.NotOnOrAfter` in the past | Set expired far enough in the past, re-sign | Assertion has expired |
| Expired SubjectConfirmation | Set `SubjectConfirmationData.NotOnOrAfter` in the past, re-sign | Bearer confirmation is no longer valid |
| Wrong `Recipient` | Set recipient other than ACS, re-sign | Assertion delivered to wrong recipient |
| Wrong `Destination` | Set wrong destination URL, re-sign | Response not intended for current endpoint |
| Wrong `InResponseTo` | Set ID differing from pending AuthnRequest, re-sign | Does not correlate with login request |
| Unsuccessful `StatusCode` | Build Response reporting IdP error | No successful authentication to accept |
| Reused Response | Resubmit after initial login or request correlation was consumed | Requires verifying SP anti-replay policy |

**Important note on replay:** do not assume Spring Security provides **a global replay ID store** out of the box in every version/configuration. A replayed Response may fail because the AuthnRequest/session was already consumed, yet that does not mean all unsolicited response types are automatically protected against replay. If security requirements specify a replay cache keyed by `Response ID`/`Assertion ID`, explicitly configure and test that mechanism.

### Illustrative Example of Testing Wrong Audience

The test skeleton can look like this:

```java
@Test
void wrongAudienceIsRejectedEvenWithTrustedSignature() throws Exception {
    MvcResult start = mvc.perform(
            get("/saml2/authenticate/corporate"))
        .andExpect(status().is3xxRedirection())
        .andReturn();

    MockHttpSession session =
        (MockHttpSession) start.getRequest().getSession(false);

    // Test IdP re-signs the Response with the trusted private key,
    // but AudienceRestriction points to a different SP.
    SignedResponse wrongAudience = signedFixture.withAudienceFor(
        start.getResponse().getRedirectedUrl(),
        "alice@example.test",
        "https://other-sp.example.test/metadata");

    mvc.perform(post("/login/saml2/sso/corporate")
            .session(session)
            .param("SAMLResponse", wrongAudience.responseBase64())
            .param("RelayState", wrongAudience.relayState()))
        .andExpect(status().is3xxRedirection());

    // With default SAML login configuration, the failure handler usually
    // redirects to login?error. Most importantly: there must be no
    // authenticated session able to access protected endpoints.
    mvc.perform(get("/saml/me").session(session))
        .andExpect(status().is3xxRedirection());
}
```

Place this test method inside the same `Saml2SignedResponseFlowTests` class. `withAudienceFor(...)` was declared in the fixture interface in section 8, yet it **still requires an implementation that genuinely signs XML** and runs only when the corresponding policy, registration, and failure handler are set up. Do not conclude the audience validator ran from an error status alone. Verify that **the signature remains valid** and only the audience is wrong, then observe the authentication failure type safely (without logging assertions containing personal data).

### Controlling the Clock When Testing Expiration

An expired-assertion test should set `NotOnOrAfter` far enough in the past relative to skew, e.g., subtracting several minutes, instead of setting `Instant.now().minusMillis(1)`. A not-yet-valid assertion test should likewise set `NotBefore` well past skew. When millisecond-exact boundary testing is needed, inject a controllable clock into the validator/fixture where APIs permit rather than relying on CI execution speed.

`NotOnOrAfter` is an **exclusive upper bound**: at that exact instant, the assertion is already invalid per condition; actual outcomes still account for clock skew policy.

## 10. Configuration and Validation Points Often Missed

### SP Entity ID and Audience Are a Contract, Not an Arbitrary Hostname

`AudienceRestriction` normally must contain the SP entity ID declared in `RelyingPartyRegistration`. If a reverse proxy, HTTPS termination, or host header alters `{baseUrl}`, requests can be rejected despite a valid signature. Test entity ID and ACS under realistic deployment settings rather than modifying the validator to accept any audience.

### Destination, Recipient, and ACS Must Be Consistent

`Response.Destination` and `SubjectConfirmationData.Recipient` identify the target receiver. Tests should verify these match the actual ACS registered by the application with the IdP, including `https` scheme, host, port, and path when required by protocol/policy. Never inject an unexpected URL into configuration just to pass a test, especially a caller-controlled URL.

### InResponseTo and Session Correlation

When the SP issues an AuthnRequest, state must be retained to match the response. Tests must keep the same session from request initiation through posting the response; issuing a callback without a session can break request matching. When IdP-initiated login is permitted, apply an explicit policy rather than treating missing `InResponseTo` as inherently safe.

### IdP Metadata and Certificate Rollover

IdP certificates can rotate. Integration tests should use consistent test metadata/credentials and can add a test trusting two active certificates during a rollover window; never assume every certificate with the same name or from any arbitrary metadata is trusted. Metadata trust policies must be configured outside the request path, never inferred from user-submitted SAML strings.

### XML Parsing and Signature Wrapping

Avoid parsing XML manually and extracting `NameID` via XPath before signature verification. The XML parser/validator must safely handle external entities, canonicalization, reference IDs, and signature-wrapping variants. Use Spring Security's integrated OpenSAML pipeline, add tests for suspicious structural variants per your threat model, and never write a custom "verify" function that merely checks whether a `<Signature>` element exists.

### Authorization by Attributes

A valid assertion can contain groups/attributes, yet mapping `department=Finance` to `ROLE_ANALYST` is an **application rule**. Test authority mapping separately; never assume a role exists solely because the IdP issued an attribute string.

## 11. Goal-Oriented Testing Matrix

| Goal | Appropriate technique | Evidence obtained |
| --- | --- | --- |
| Endpoint requires logged-in user | MockMvc `.with(saml2Login())`, anonymous request | 200 for mocked principal and redirect/401 for anonymous |
| `ROLE_ANALYST` rule | Mocked Authentication with/without authority | Authorization works, **does not** prove assertion |
| SP generates AuthnRequest | MockMvc `GET /saml2/authenticate/corporate` | AuthnRequest, redirect/POST binding, and session correlation |
| SP accepts signed Response | MockMvc ACS POST with genuinely signed test IdP fixture | SAML filter and validation run |
| SP rejects forged signature | Properly signed fixture mutated afterward | Integrity verification works |
| SP rejects untrusted signing key | Fixture signed with unknown key | Trust configuration works |
| Audience, time, recipient, destination, InResponseTo | Negative fixture **validly re-signed** with one bad condition | Corresponding condition validation works |
| No login after failed callback | Failed ACS POST followed by accessing `/saml/me` | No valid authenticated session exists |
| IdP-initiated and replay | Fixture plus tested server-side replay policy | Unsolicited/replay protection meets requirements |
| Cookies, SameSite, proxy, real IdP page | Browser E2E with test IdP | Real front-channel SAML compatibility |
| Mapping SAML attributes to authorities | Integration or dedicated converter/mapper tests | Authorization rules rely on verified claims |

**A status code alone cannot pinpoint the root cause.** For instance, a callback redirecting to `/login?error` could stem from a missing session, bad signature, bad audience, or unparseable XML. Only claim "the audience validator rejected it" when the fixture carries a valid signature, all other conditions are valid, and test data isolates the exact cause.

## 12. Boundaries Between MockMvc, WebTestClient, and SAML2

In **SPRING_SECURITY_TESTING**, not every helper prefixed with `mock` tests protocol mechanics:

- `@WithMockUser`: places a user into the test's SecurityContext; generates no SAML Response.
- `saml2Login()`: supplies a mocked `Saml2Authentication` for **MockMvc Servlet**, suited for post-login tests.
- `jwt()`/`opaqueToken()`: mocks authentication for a Resource Server accepting bearer tokens; does not validate SAML XML.
- `oauth2Login()`/`oidcLogin()`: mocks OAuth2/OIDC principals; does not test SAML2 SSO.
- `WebTestClient.bindToServer()`: sends HTTP to a real server; cannot pass Authentication objects directly across two processes.

If a **WebFlux** API protected by OAuth2/JWT sits behind a SAML gateway, test the **SAML flow at the gateway/Servlet SP** separately, then test the WebFlux API with the protocol tokens/cookies produced by the gateway or real system. Do not assume Spring Security WebFlux has an identical `mockSaml2Login()` with the same semantics as MockMvc.

When a real SAML SP listens on an HTTP port, the test client/browser must follow redirects to the IdP, complete login, and submit the SAMLResponse per the binding. Calling `with(saml2Login())` in the test JVM cannot authenticate against an external live server; that helper works only with Spring Security Test mock requests.

## 13. Practice Exercises

1. Use `saml2Login()` to call `/saml/me`, then call it anonymously. Explain why this test measures authorization rather than signature verification.
2. Configure a `corporate` relying-party registration using test IdP metadata and public certificate; build a fixture that signs Responses with the matching private key.
3. Run the SP-initiated flow: `GET /saml2/authenticate/corporate`, retain `session`, `RelayState`, and AuthnRequest ID, then POST a validly signed `SAMLResponse` to the ACS. Verify the authenticated session.
4. Build a valid signed Response fixture, then alter one byte inside the XML signature scope **after signing**. Verify login fails.
5. Build a Response whose Audience points to another SP, **re-signed with the trusted test key**. Verify rejection and explain why this case measures audience rather than signature.
6. Repeat with `NotBefore` in the future, `NotOnOrAfter` in the past, wrong `Recipient`, and mismatched `InResponseTo`. Each fixture must violate only one condition.
7. Log in with an assertion carrying `department=Analytics` without the required role. Verify mapping so `/saml/reports` returns 403 for callers lacking `ROLE_ANALYST`.
8. Attempt to POST an old SAMLResponse after the initial request completed. Determine the real replay protection policy and limitations when IdP-initiated flows are enabled.
9. Run a browser E2E test against a test IdP verifying HTTPS redirects, cookies/sessions, SameSite, metadata, and public ACS URL; compare the evidence with MockMvc.
10. Document failure cases **without logging raw NameIDs, attributes, or SAMLResponses**. Log failure categories and safe correlation metadata for investigation.

## 14. Key Takeaways

- **`saml2Login()` only simulates an authenticated user** in MockMvc; it does not sign messages or run real SAML validation.
- **To test SAML signatures and assertion conditions, let Spring Security's SAML2 pipeline process genuinely signed XML.** Use a test IdP/fixture with a dedicated key pair, registration, and consistent trust credentials.
- **A valid signature is not enough.** You must verify issuer, audience, recipient, destination, timestamps, subject confirmation, `InResponseTo`, response status, and SP policy.
- **Negative fixtures must isolate the cause:** wrong audience/time must be validly re-signed; invalid-signature tests intentionally break the signature after signing.
- **Authenticated state must be verified after the callback.** Never allow a failed callback to leave behind an authenticated session on subsequent requests.
- **RelayState, AuthnRequest, and sessions must be handled in context.** Never hardcode values or enable unsolicited SSO without an explicit policy.
- **Never relax validation to fix a test.** If generating valid SAML in tests is hard, fix the test IdP fixture, metadata, certificates, or clock rather than disabling checks.
- **Servlet SAML2 and Reactive/OAuth2/JWT are not the same stack.** Choose helpers aligned with your test goal and verify the protocol where it actually runs.

In **SPRING_SECURITY_TESTING**, a trustworthy SAML2 test suite must answer: **who signed the assertion, does the SP trust that certificate, is the assertion valid and truly meant for this SP/request, and is the user authorized properly after authentication?** Those answers hold firm only when fast mocked authorization tests are paired with integration tests exercising real SAML verification components.
