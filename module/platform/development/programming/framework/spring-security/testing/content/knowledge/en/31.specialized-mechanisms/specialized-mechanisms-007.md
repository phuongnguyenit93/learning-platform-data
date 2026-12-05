# Multi-Factor Authentication When Supported by Version and Configuration

## 1. Context and Objectives

An administrative application lets users log in with a password, yet requires **an additional authentication factor** before downloading sensitive reports or modifying payout accounts. A test using only `@WithMockUser(roles = "ADMIN")` can return `200 OK` because the principal is pre-populated. That **does not prove the user passed the MFA challenge**.

In the `SPRING_SECURITY_TESTING` module, learners verify real-world authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive stacks: `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and allowed or denied cases. This topic belongs to the **Specialized Mechanisms** chapter and emphasizes testing multi-factor authentication (MFA) **only when your Spring Security version, configuration, and login mechanisms genuinely provide that capability**.

After this lesson, you will be able to:

1. Distinguish two independent factors from two checks of the same factor.
2. Verify whether a project has built-in MFA or must implement a custom-designed step-up mechanism.
3. Distinguish the initial login `authentication` from verified second-factor proof.
4. Write tests for the sequence **login → additional factor required → verification → allowed → expiration/revocation**.
5. Use `MockMvc` or `WebTestClient` to send requests carrying real credentials, rather than merely granting mocked authorities.
6. Design test cases for replay protection, expiration, session switching, identity mismatch, and attempt limits.
7. Properly evaluate the limits of OTP, WebAuthn/passkeys, JWT/OIDC `amr`/`acr`, and framework versions.

> **Important scope:** There is no single default MFA API across every Spring Security version. Annotation names, factor configuration, authentication success handling, and Servlet/Reactive support depend on the **exact version** and installed authentication mechanisms. The code snippets describing application rules below use stable Servlet APIs to illustrate testing strategies; they **do not** assume your project automatically includes a specific MFA annotation.

## 2. What Is MFA Really?

Typically, authentication factors fall into these categories:

| Category | Examples | What must be verified |
| --- | --- | --- |
| **Something you know** | Password, PIN | Password/PIN is checked by a trusted provider |
| **Something you have** | FIDO2 security key, authenticator app, device holding a private key | Suitable proof of possession was verified |
| **Something you are** | Biometrics verified by the authenticator device | Verification mechanism meets requirements; the server never infers it solely from a client-sent flag |

Entering a password twice **does not** magically create two factors. A password plus a security question also generally belongs to the same "something you know" category. Email OTP or SMS OTP can serve as an additional verification step, though assurance depends on the delivery channel and hijack resistance; SMS is typically weaker than phishing-resistant mechanisms like WebAuthn.

MFA does not mean **every single action always requires re-authentication**. Many systems apply *step-up authentication*: after the user logs in, only sensitive operations require a still-valid additional factor.

### 2.1. Four States That Must Be Distinguished

| State | Meaning | Sensitive operation allowed? |
| --- | --- | --- |
| Unauthenticated | No trusted principal | No |
| Passed first factor | Password or initial mechanism was verified | Only operations permitted at this assurance level |
| Pending MFA | An active challenge exists without valid proof yet | No |
| Passed MFA | Server verified the second factor, and proof bound to the principal/session is still valid | Yes, provided **business permissions are also sufficient** |

Passing MFA **does not grant administrative roles** by default. A `ROLE_USER` account that verified two factors still does not become `ROLE_ADMIN` when business policy requires that role.

## 3. Why Check Version and Configuration First?

In some newer Spring Security lines, the framework may provide MFA/step-up capabilities or related login mechanisms, such as one-time token authentication and WebAuthn. Yet **a capability existing in a release does not mean your project has enabled and configured it**. A Spring Boot application may also manage Spring Security versions through dependency management; never infer capabilities solely from the Java version or the presence of `spring-security-test`.

Before writing MFA tests, the development team should establish:

1. **Actual versions:** Spring Boot, Spring Security, and the active authentication/client/resource-server/WebAuthn/OTT modules.
2. **Supported surface:** Is the mechanism supported on Servlet, Reactive, or both? Does it require an optional dependency?
3. **Active configuration:** Which security chain registers the first factor, second factor, and MFA requirement rules?
4. **How completed factors are represented:** Framework-managed authorities, authentication properties, session-bound proof, authentication details, or another trusted abstraction?
5. **Lifetime and invalidation:** How long does the second factor remain valid, and how is it cleared on logout, account switch, or password change?
6. **Rejection behavior:** Does it return `401`, `403`, a `302` redirect to a verification page, or a structured business error?
7. **Testing tools:** Does your `spring-security-test` version provide matching helpers, or must tests send real requests through the configured mechanism?

In particular, **do not assume** names like `MFA_VERIFIED`, `FACTOR_PASSWORD`, or `FACTOR_OTP` are authorities generated automatically by every Spring Security version. Names used in illustrative snippets may be **application conventions**, not default APIs. If your project uses built-in MFA, follow the exact contract and constants/APIs **provided by that version**.

### 3.1. Choosing a Strategy

| Project situation | Approach |
| --- | --- |
| Version supports built-in MFA matching required mechanisms | Use official configuration, verify how factors are granted and how authorization rules enforce them |
| One-time-token/WebAuthn is available without full desired MFA orchestration | Integrate the supported mechanism into a controlled step-up policy |
| Older version without built-in MFA | Design a server-stateful additional verification flow with explicit providers/verifiers and test all boundaries |
| Application is an OAuth2 Resource Server accepting bearer tokens | Enforce assurance level from issuer-signed/verified tokens rather than inventing an OTP screen for every API |
| Application uses OIDC Login | Inspect `acr`/`amr` per the IdP contract and request protocol-compliant step-up |
| Feature only supports Servlet, yet app is WebFlux | Never copy Servlet classes/filters verbatim; choose Reactive mechanisms or purpose-built integration |

**Principle:** prefer standard mechanisms supported by the framework or Identity Provider when they satisfy security requirements. Never write TOTP, the WebAuthn protocol, or token validation from scratch just because it is easy for tests to invent a `123456` code.

## 4. Distinguishing Mocked Authentication Tests from Real MFA

The following test **runs zero authentication factors**:

~~~java
@Test
@WithMockUser(username = "operator", roles = "ADMIN")
void mockAdminCanCallBusinessCode() {
    // Mocked principal only; neither password login nor second factor ran.
}
~~~

On Servlet, `SecurityMockMvcRequestPostProcessors.user()` and `@WithMockUser` create test authentication. On Reactive, `WebTestClient.mutateWith(mockUser(...))` plays the same role. They are appropriate for isolating and testing authorization, not as evidence that passwords, OTPs, WebAuthn challenges, or IdP assertions were executed.

Even a test injecting a custom authority directly:

~~~java
mockMvc.perform(get("/api/sensitive/export")
        .with(user("operator")
                .authorities(
                    new SimpleGrantedAuthority("ROLE_ADMIN"),
                    new SimpleGrantedAuthority("MFA_COMPLETE"))))
    .andExpect(status().isOk());
~~~

only verifies that **the application processes a mocked authentication carrying those authorities**. If the app's policy trusts `MFA_COMPLETE`, the test can still pass even if real-world OTP verification was completely bypassed.

| How identity is created | Tests policy? | Tests first factor? | Tests second factor? |
| --- | --- | --- | --- |
| `@WithMockUser` / `with(user(...))` | Possibly | No | No |
| `mockJwt()` / `jwt()` | Possibly | Skips decoder | Does not verify real MFA |
| `mockOidcLogin()` / `oidcLogin()` | Possibly | Skips OIDC flow | Does not verify `acr`/`amr` from a real ID token |
| Real HTTP password login | Yes | Yes | Not necessarily |
| Real HTTP password login + second-factor verification | Yes | Yes | Yes, if the real verifier/flow runs |
| Genuinely signed Bearer JWT + decoder + assurance check | Yes | Verifies token via issuer/validators | Depends on claims and IdP trust |

**Core question during test review:** "**Who created** the signal indicating the second factor passed? Did the test inject it, did the client self-assert it, or did a trusted server/IdP verifier confirm it?"

## 5. Standard Step-Up Flow to Observe

A session-based MFA flow can be modeled as follows:

~~~mermaid
flowchart TD
    A["Unauthenticated"] --> B["POST /login: username + password"]
    B --> C{"Password valid?"}
    C -- "No" --> D["Login failed"]
    C -- "Yes" --> E["Session authenticated with first factor"]
    E --> F["GET /api/sensitive/export"]
    F --> G{"Valid second-factor proof matching session?"}
    G -- "No" --> H["403 or redirect to MFA step"]
    H --> I["Server creates challenge bound to user + session + expiry"]
    I --> J["POST /mfa/verify: proof from authenticator"]
    J --> K{"Verifier accepts and consumes challenge?"}
    K -- "No" --> L["Reject, count failures / temporary lock"]
    K -- "Yes" --> M["Server stores valid verification proof"]
    M --> F
    G -- "Yes" --> N["Check business roles/permissions"]
    N -- "Sufficient" --> O["200 OK"]
    N -- "Insufficient" --> P["403 Forbidden"]
    M --> Q["Expire / logout / identity switch"]
    Q --> H
~~~

This flow requires the following properties:

- **Server-generated challenges** that are unpredictable, time-limited, and bound to the right principal/session/device.
- **Independent verification:** OTP/TOTP/WebAuthn is validated by a trusted verifier, never a client-supplied `mfa=true` flag.
- **Proof issued after verification**, stored server-side/in-session or inside a properly signed and validated token.
- **Replay resistance:** used codes or challenges are rejected when single-use policy applies.
- **Bounded validity:** step-up expires after a limited window; high-risk actions may demand recent verification.
- **Bound to identity:** user A's verification cannot be used by user B, another session, or a new login.
- **Authorization still applies:** MFA never automatically promotes `ROLE_USER` to `ROLE_ADMIN`.

### 5.1. Incomplete Authentication vs. Completed Authentication

Depending on the mechanism, an account after password login may be represented as:

1. An authentication that passed the first step, while endpoint policy requires an additional second factor.
2. An authentication awaiting completion before reaching sufficient assurance to access other routes.

Both models appear across versions and applications. **Never assume `isAuthenticated() == true` means MFA is complete.** Conversely, never call `setAuthenticated(true)` after a client submits an arbitrary code.

## 6. Structuring a Step-Up Servlet Example

To cleanly separate policy rules from verification mechanics, the example below models an application with **real form login**, a `SecondFactorVerifier` service, and a sensitive resource area:

| Endpoint | Purpose | Condition |
| --- | --- | --- |
| `GET /api/profile` | Standard data | Passed first-factor login |
| `GET /api/sensitive/export` | Sensitive data | Logged in, holds `ROLE_REPORTER`, and valid MFA proof |
| `POST /mfa/verify` | Verify second factor | Logged in, valid CSRF, valid challenge |
| `POST /logout` | End session | Clears principal/session and proof |

This is an **illustrative testing model**, not a production TOTP/WebAuthn implementation. Production requires additional safeguards for secret storage, replay protection, throttling, recovery, and challenge management.

### 6.1. Defining Server-Side MFA Proof

The example stores short-lived proof in the Servlet session **only after the verifier succeeds**:

~~~java
import java.time.Instant;

record MfaProof(String subject, Instant verifiedAt) { }
~~~

`subject` in this example is `Authentication.getName()`. Real systems should use a **stable account identifier**, binding the proof to both the authenticated session and the corresponding challenge. Session proof must never be constructed from a self-asserted plaintext cookie like `MFA_COMPLETE=true`.

For sessions stored in Redis or a distributed store, the proof representation must match that store's serialization and TTL mechanisms; do not treat the illustrative Java record above as a complete persistence design.

### 6.2. An `AuthorizationManager` Checking the Proof

The example below uses the Servlet `AuthorizationManager<RequestAuthorizationContext>` API to check **both identity and proof expiration**:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.function.Supplier;

import jakarta.servlet.http.HttpSession;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.authorization.AuthorizationDecision;
import org.springframework.security.authorization.AuthorizationManager;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.access.intercept
        .RequestAuthorizationContext;

final class MfaProofAuthorizationManager
        implements AuthorizationManager<RequestAuthorizationContext> {

    static final String PROOF_ATTRIBUTE = "MFA_PROOF";
    private final Clock clock;

    MfaProofAuthorizationManager(Clock clock) {
        this.clock = clock;
    }

    @Override
    public AuthorizationDecision check(
            Supplier<Authentication> authentication,
            RequestAuthorizationContext context) {

        Authentication current = authentication.get();
        if (current == null
                || !current.isAuthenticated()
                || current instanceof AnonymousAuthenticationToken) {
            return new AuthorizationDecision(false);
        }

        HttpSession session = context.getRequest().getSession(false);
        if (session == null) {
            return new AuthorizationDecision(false);
        }

        Object stored = session.getAttribute(PROOF_ATTRIBUTE);
        if (!(stored instanceof MfaProof proof)) {
            return new AuthorizationDecision(false);
        }

        Instant now = clock.instant();
        boolean valid = current.getName().equals(proof.subject())
                && !proof.verifiedAt().isAfter(now)
                && now.isBefore(
                    proof.verifiedAt().plus(Duration.ofMinutes(5)));

        return new AuthorizationDecision(valid);
    }
}
~~~

This snippet is a **guard illustrating a session-bound step-up policy**, not complete production security. It does not verify the second factor itself; `MfaProof` is trustworthy only if **exclusively server-side code after a real verifier** can write it into the session. Ensure sessions are invalidated/rotated properly on login, logout, and account changes.

Some Spring Security versions may recommend `authorize(...)` instead of `check(...)` or offer higher-level MFA APIs. Choose the signature and configuration supported by your **application's actual Spring Security version** rather than forcing an example across version changes.

### 6.3. Wiring into the Security Chain Without Bypassing Business Permissions

Register the guard with an application-managed `Clock` (the methods below belong in a `@Configuration` class):

~~~java
@Bean
Clock mfaClock() {
    return Clock.systemUTC();
}

@Bean
MfaProofAuthorizationManager mfaGuard(Clock mfaClock) {
    return new MfaProofAuthorizationManager(mfaClock);
}
~~~

In expiration tests, `Clock` can be swapped for a fixed clock in the test context. In Spring Security versions offering `AuthorizationManagers.allOf(...)`, combine **both mandatory conditions**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.authorization.AuthorityAuthorizationManager;
import org.springframework.security.authorization.AuthorizationManagers;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain applicationSecurity(
        HttpSecurity http,
        MfaProofAuthorizationManager mfaGuard) throws Exception {

    return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login").permitAll()
                .requestMatchers("/mfa/**").authenticated()
                .requestMatchers("/api/sensitive/**")
                    .access(AuthorizationManagers.allOf(
                        AuthorityAuthorizationManager
                            .hasRole("REPORTER"),
                        mfaGuard))
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .build();
}
~~~

`AuthorityAuthorizationManager.hasRole("REPORTER")` requires `ROLE_REPORTER`, while `mfaGuard` requires valid MFA proof. Both must allow access. If your project's version lacks `allOf(...)`, write a dedicated `AuthorizationManager<RequestAuthorizationContext>` combining **both conditions** instead of dropping either one.

This remains an **authorization guard**, not the MFA verifier. Writing `MfaProof` into the session must occur only after a trusted second-factor verification mechanism accepts the proof. A test that manually puts proof into the session does not prove that verifier ran.

### 6.4. Additional-Factor Verification Endpoint

Extract the verifier behind an interface so tests can observe and verify interactions:

~~~java
interface SecondFactorVerifier {

    // Returns true only when proof is valid, the challenge belongs to the right subject
    // AND the active session, and is then consumed against replay.
    boolean verifyAndConsume(
            String subject, String sessionId, String challengeResponse);
}
~~~

An illustrative endpoint:

~~~java
import java.time.Clock;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
class MfaVerificationController {

    private final SecondFactorVerifier verifier;
    private final Clock clock;

    MfaVerificationController(
            SecondFactorVerifier verifier, Clock clock) {
        this.verifier = verifier;
        this.clock = clock;
    }

    @PostMapping("/mfa/verify")
    String verify(@RequestParam String code,
                  Authentication authentication,
                  HttpServletRequest request) {

        if (authentication == null
                || !authentication.isAuthenticated()
                || authentication instanceof AnonymousAuthenticationToken) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }

        HttpSession session = request.getSession(false);
        if (session == null) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }

        if (!verifier.verifyAndConsume(
                authentication.getName(), session.getId(), code)) {
            throw new ResponseStatusException(
                    HttpStatus.UNAUTHORIZED, "Second factor rejected");
        }

        session.setAttribute(
                MfaProofAuthorizationManager.PROOF_ATTRIBUTE,
                new MfaProof(authentication.getName(), clock.instant()));

        return "verified";
    }
}
~~~

**Never copy `verifyAndConsume(subject, code)` into a naive production verifier that simply compares static code strings.** The example intentionally omits OTP/WebAuthn algorithms. In production, the verifier must check challenge IDs, stable principals, sessions, TTLs, attempt counts, devices/credentials, single-use consumption, and revocation. **Creating challenges** and delivering them to authenticators also require dedicated endpoints/services per the chosen protocol.

In an application with built-in MFA, use the framework-provided verifier, filters, and factor state instead of inventing a parallel proof system. Section 6 illustrates how to express the **testable contract** when built-in support is absent.

## 7. Distinguishing Policy Testing from MFA Workflow Testing

There are distinct testing layers:

| Test type | Setup | What it proves |
| --- | --- | --- |
| Guard unit test | Construct test `Authentication` and `MfaProof` | Subject, expiry, session, and permission matching rules work |
| MockMvc with `@WithMockUser` | Pre-populate user/authorities | Policy handles mocked principal properly; **does not** prove password/OTP |
| Login + challenge + verify integration test | Submit password/form, CSRF, real proof to verifier, retain session | Authentication, session, challenge, and policy steps connect properly |
| HTTP over `RANDOM_PORT` | Send real requests over sockets, cookies, and proof | Additionally verifies embedded server, HTTP transport, and session cookie behavior |
| Browser/E2E with WebAuthn/IdP | Suitable test authenticator/IdP | Browser protocol, origin/challenge, and redirect/callback in a controlled environment |

If you only insert `MfaProof` manually into a test session and observe `200`, you have only proved **the guard accepts valid proof**. That test does not prove `SecondFactorVerifier` validated an OTP, blocked replay, or recorded proof upon success.

### 7.1. Mandatory State Matrix

| Scenario | Expected outcome | Meaning |
| --- | --- | --- |
| Guest accesses sensitive area | `401` or `302` redirect per entry point | First factor not completed |
| Wrong password | Login fails | First-factor authentication rejected |
| Correct password, no MFA yet | `403` or redirect/challenge per policy | Cannot enter sensitive area |
| Correct password, wrong OTP/challenge | Verification rejected, no proof | Cannot self-elevate assurance level |
| Correct password, valid OTP, unexpired proof, has role | `200` | Granted access to sensitive area |
| Valid OTP, user lacks role | `403` | MFA does not replace business roles |
| Proof expired | Rejected / step-up required again | Expiration enforced |
| Reusing consumed code/challenge | Rejected | Replay prevented |
| User A's proof applied to user B | Rejected | Identity crossover prevented |
| Logout, then replay old session | Rejected / login required | Authentication and proof cleared |
| New login session on another device | Does not inherit unauthorized proof | Proof bound to session |

Exact HTTP codes must follow your **actual entry point, success/failure handlers, and security chain**. With form login, guests normally receive a `302` redirect; with APIs issuing Bearer challenges, `401` is typical. Never hardcode a single HTTP status across every version/mechanism and treat every mismatch as a bug.

## 8. MockMvc: Testing Routing and Session State After Real Login

Suppose the application already provides:

- Form login at `POST /login` with fixture account `operator` and password `correct-test-password`.
- A second factor whose code/challenge is issued in tests by a **real verifier or controlled contract verifier**.
- `GET /api/sensitive/export` requiring `ROLE_REPORTER` **and** unexpired MFA proof.
- `POST /mfa/verify` as illustrated, requiring CSRF.

A Servlet integration test can verify behavior step by step:

~~~java
import jakarta.servlet.http.HttpSession;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletMfaFlowTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    void sensitiveActionRequiresVerifiedSecondFactor()
            throws Exception {

        MvcResult login = mockMvc.perform(
                post("/login")
                    .with(csrf())
                    .param("username", "operator")
                    .param("password", "correct-test-password"))
            .andExpect(status().is3xxRedirection())
            .andReturn();

        MockHttpSession session =
            (MockHttpSession) login.getRequest().getSession(false);

        // Assumes the sample policy returns 403 for a user who passed password
        // but lacks MFA; if the app redirects to step-up, adjust the matcher.
        mockMvc.perform(get("/api/sensitive/export").session(session))
            .andExpect(status().isForbidden());

        mockMvc.perform(post("/mfa/verify")
                .session(session)
                .with(csrf())
                .param("code", "incorrect-code"))
            .andExpect(status().isUnauthorized());

        mockMvc.perform(get("/api/sensitive/export").session(session))
            .andExpect(status().isForbidden());

        // This code is purely a fixture issued by the test factor-provider;
        // the test must know exactly which challenge is valid.
        mockMvc.perform(post("/mfa/verify")
                .session(session)
                .with(csrf())
                .param("code", "fixture-valid-code"))
            .andExpect(status().isOk());

        mockMvc.perform(get("/api/sensitive/export").session(session))
            .andExpect(status().isOk());
    }
}
~~~

**How to read this example:** This is an **integration test skeleton** for an application with a complete verifier, challenge issuance, security chain, and session implementation. Specifically, `"fixture-valid-code"` is an illustrative placeholder and **cannot succeed unless the test has issued a challenge and the test verifier recognizes that value**. For TOTP, compute real codes from a test secret and controlled clock; for WebAuthn, use a test authenticator producing valid signatures instead of hardcoding dummy strings.

In production, the challenge must be issued and bound to the subject/session prior to verification. Tests should walk through challenge issuance too rather than calling only `POST /mfa/verify` when verifying the entire workflow.

To test policy in isolation, `@WithMockUser` works for role presence/absence rules—yet **you must still keep integration tests without `@WithMockUser` to verify real MFA**.

### 8.1. Separating CSRF Failures

`POST /login` and `POST /mfa/verify` in the example use `with(csrf())` because the security chain enforces CSRF on state-changing requests. Without CSRF, a request can receive `403` **before password or second-factor code checks even run**.

Include at least two distinct cases:

~~~java
// Valid authenticated session; missing CSRF:
mockMvc.perform(post("/mfa/verify")
        .session(session)
        .param("code", "some-code"))
    .andExpect(status().isForbidden());

// With CSRF, invalid code:
mockMvc.perform(post("/mfa/verify")
        .session(session)
        .with(csrf())
        .param("code", "incorrect-code"))
    .andExpect(status().isUnauthorized());
~~~

The first test checks CSRF, while the second exercises the verifier-rejection path. Here `session` is the authenticated session created in the section 8 test.

### 8.2. What Happens If Permissions Are Granted Only via `@WithMockUser`?

A simulated test:

~~~java
@Test
@WithMockUser(username = "operator", roles = "REPORTER")
void mockUserDoesNotProvideSecondFactorProof() throws Exception {
    mockMvc.perform(get("/api/sensitive/export"))
           .andExpect(status().isForbidden());
}
~~~

When policy relies on server-side `MfaProof` instead of trusting a client-supplied flag, a mocked `REPORTER` principal lacking proof is blocked. This is a valuable **policy** test, though it still proves nothing about second-factor verification.

Conversely, if a policy checks a test-injected `MFA_COMPLETE` authority, the request may return `200`. Conclude only that **the rule recognizes that authority**; to prove real proof, test the verifier path that mints that authority or state.

## 9. Unit Testing Expiration, Identity, and Session Binding

Time constraints easily become flaky if tests rely on `Instant.now()` and `Thread.sleep()`. Inject a `Clock` to simulate timestamps:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock firstTime = Clock.fixed(
    Instant.parse("2026-01-01T10:00:00Z"), ZoneOffset.UTC);
Clock afterExpiry = Clock.fixed(
    Instant.parse("2026-01-01T10:06:00Z"), ZoneOffset.UTC);
~~~

With a 5-minute TTL in `MfaProofAuthorizationManager`, tests can create proof at `10:00`:

- With `Clock` at `10:04`, same principal/session → guard permits.
- With `Clock` at `10:06` → guard denies.
- Same timestamp, different principal → denied.
- No session → denied.
- Session present without proof → denied.
- Anomalously future-dated proof → denied.

**Never sleep for six minutes to test TTL**: it is slow, CI-fragile, and fails to pin exact expiration boundaries.

For challenge or OTP lifetimes, apply the same controlled-clock approach plus boundary cases and allowed clock skew per protocol.

### 9.1. Dedicated Replay-Protection Tests

If the application uses **one-time tokens** or single-use challenges, tests should:

1. Issue a real challenge for the user/session.
2. Submit a valid response the first time → accepted, challenge consumed.
3. Resubmit **that exact response and challenge ID** → rejected.
4. Attempt to use user A's challenge for user B → rejected.
5. Submit a response after TTL → rejected.

**TOTP note:** TOTP codes may not carry a challenge ID like WebAuthn. Replay protection may need to record the last-used timestamp/time-step per credential, block reuse within the same time window, and handle concurrent request races. Never just call `verifyTotp(code)` twice with the same code assuming the library blocks replay automatically.

## 10. Real HTTP: Session Cookies, CSRF, and Step-Up

`MockMvc` suffices for testing Servlet filters and authentication providers in mock requests. When testing cookies, redirects, server ports, and HTTP boundaries, use:

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class RealHttpMfaTests {
    @LocalServerPort
    int port;

    @Test
    void anonymousCannotReadSensitiveResource() {
        WebTestClient http = WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .build();

        http.get()
            .uri("/api/sensitive/export")
            .exchange()
            .expectStatus().is3xxRedirection();
    }
}
~~~

The snippet assumes the app uses **form login** and redirects guests; if the app uses HTTP Basic or Bearer challenges, assert `401` instead. Complete HTTP tests must capture `Set-Cookie` and CSRF tokens from prior responses, send them back across login and verify steps, and confirm **a new session** never inherits old proof.

Never use `@WithMockUser` or `mockUser()` to send a test principal across a socket: the test's security context **does not travel over HTTP requests**. In real HTTP tests, credentials and second-factor proofs must be sent using the protocol the app actually supports.

### 10.1. Session Fixation and Logout

A system should verify at least:

- Session IDs are handled per anti-fixation settings upon authentication or step-up elevation.
- Second-factor proof never outlives its TTL even if the session remains active.
- Logout destroys both authentication and proof; old cookies cannot access sensitive resources.
- Switching accounts in the same browser never reuses the previous account's proof.
- Changing passwords, disabling MFA credentials, or revoking sessions invalidates proof per policy.

Do not assume every app uses cookies: with purely stateless bearer tokens, MFA proof may live inside a short-lived token signed by a trusted issuer. Risks and tests then differ from session-based MFA.

## 11. WebFlux: Same Goal, Different Context Mechanism

Spring WebFlux uses `SecurityWebFilterChain`, `ReactiveAuthenticationManager`, `ReactiveSecurityContextHolder`, and optionally `WebSession`. You cannot port an `HttpSession`-based Servlet guard straight into Reactive:

| Component | Servlet | Reactive |
| --- | --- | --- |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| HTTP request/session | `HttpServletRequest` / `HttpSession` | `ServerWebExchange` / `WebSession` |
| Authentication | `AuthenticationManager`/provider | `ReactiveAuthenticationManager` |
| Security context | `SecurityContextHolder` | `ReactiveSecurityContextHolder` in Reactor Context |
| Mock HTTP test | `MockMvc` | `WebTestClient.bindToApplicationContext(...)` |
| Real socket test | `RANDOM_PORT` + HTTP client | `RANDOM_PORT` + `WebTestClient.bindToServer()` |
| Mock principal | `user()` / `@WithMockUser` | `mockUser()` / `@WithMockUser` with Reactive test integration |

A Reactive policy-only test might look like:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

client.mutateWith(mockUser("operator").roles("REPORTER"))
      .get()
      .uri("/api/sensitive/export")
      .exchange()
      .expectStatus().isForbidden();
~~~

This example assumes `client` is bound to the WebFlux application context with `springSecurity()` applied, and the **real policy** checks session-bound MFA proof and returns `403` for a logged-in user lacking MFA.

To test real MFA on WebFlux, you must send:

1. First-factor credentials to WebFlux's authentication mechanism.
2. Challenge-creation requests and second-factor verification proof to the appropriate endpoints.
3. Server-verified session cookies or tokens across genuine HTTP requests.
4. Requests to the sensitive endpoint, then retries with expired proof, revoked proof, and another identity.

If a Reactive verifier talks to DB/Redis/IdP, use non-blocking APIs in the pipeline; never call `block()` or manually `subscribe()` inside a `WebFilter`/`ReactiveAuthenticationManager` to read MFA state. Tests should verify **Reactor Context does not leak between requests**, especially under concurrency.

## 12. MFA from OIDC/JWT: Trust Only Verified Results

When an app uses OIDC or tokens from an Identity Provider, authentication assurance may be expressed via claims such as:

- `amr` (*Authentication Methods References*): authentication methods used during authentication.
- `acr` (*Authentication Context Class Reference*): authentication context/assurance level per IdP policy.
- `auth_time`: timestamp when the user authenticated, if supported by the provider and request.

**Never interpret these claims with a rigid universal meaning.** `amr`/`acr` values and assurance levels must be agreed upon with the IdP; a claim value alone does not independently prove two strong factors unless the IdP enforces that contract.

An invalid test for concluding OIDC performed MFA:

~~~java
mockMvc.perform(get("/api/sensitive/export")
        .with(oidcLogin().idToken(token -> token
            .claim("acr", "high")
            .claim("amr", java.util.List.of("pwd", "otp")))))
    .andExpect(status().isOk());
~~~

`oidcLogin()` builds a mocked principal and test-specified claims; it **does not** verify ID token signatures, issuer, audience, or the authenticity of `acr`/`amr`.

To test token-based MFA requirements:

1. Use a test OIDC provider/authorization server with an active MFA policy, or mint a **genuinely signed JWS** using a test key accepted by the decoder.
2. Verify issuer, audience, signature, `exp`, `nbf`, and `auth_time` policies when required.
3. Only after validation, map assurance claims into authorization decisions.
4. Test a validly signed token **lacking** the MFA requirement → denied at the sensitive endpoint.
5. Test a token with a bad signature/expired → authentication rejected.
6. Test a token meeting MFA yet lacking business permissions → still denied.

With OIDC step-up, a client may request a higher authentication context (e.g., via `acr_values` where the IdP supports it). Yet **sending `acr_values` does not prove the IdP executed MFA**; verify what the IdP actually returned in a valid token/flow.

## 13. Preventing MFA Bypass via Alternate Paths

A system might guard `/ui/export` while overlooking `/api/export`, a job endpoint, or a service method called directly. Tests should cover:

| Access path | Question |
| --- | --- |
| Admin web UI | Is step-up enforced before displaying sensitive data? |
| Equivalent REST API | Is the same policy enforced, or only on the UI route? |
| GraphQL or RPC | Does policy check the same assurance level? |
| Reused service/method | Can it be invoked outside HTTP filters without MFA checks? |
| Post-login access token | Does the token carry the required assurance and remain unexpired? |
| Second session / another device | Can it reuse MFA proof from the first session? |
| User downgraded | If MFA proof is valid yet business roles changed, is access denied? |
| Account-switch or impersonation endpoint | Does it clear old proof and require re-verification for the target user? |

If MFA policy lives only in controllers, a service invoked by an internal worker could bypass it. For highly sensitive actions, enforce checks at the business boundary or via a shared authorization manager, combining HTTP tests and service-level tests.

## 14. Protecting the MFA Workflow Itself

### 14.1. Wrong Codes and Attempt Limits

Add tests verifying:

- Wrong codes never alter MFA state.
- After consecutive failures, the system rate-limits or locks the challenge per policy, blocking brute force.
- Once temporarily locked, even a valid code does not bypass the lock if policy requires waiting.
- A fresh challenge can be created after an old challenge is revoked/expired per policy.
- Responses never reveal which secrets or authenticators a user has enrolled.

### 14.2. Recovery and Factor Management

MFA encompasses more than login and verify. Recovery codes, adding/removing authenticators, changing phone numbers, or replacing security keys are paths that **alter account assurance**. Tests must prevent a user with only a single password from removing a second factor when policy requires additional verification.

### 14.3. WebAuthn and Passkeys

For WebAuthn, the verifier must check critical protocol invariants such as:

- Server-issued challenge, unexpired and unused.
- Origin and RP ID match configuration.
- Signature verified against the registered credential's public key.
- Credential bound to the right user, with user presence / user verification checked per policy.
- Sign counter and clone-detection signals handled appropriately for the authenticator type.

**A passkey does not automatically mean "password plus second factor."** Depending on policy and authenticator type, a passkey may serve as a strong single-step mechanism or as one independent factor. Define the required assurance level before writing "MFA complete" tests.

To test the real WebAuthn protocol, use a virtual authenticator capable of producing valid assertions or a suitable browser/device environment. A `@WithMockUser` carrying `MFA_COMPLETE` proves none of the signature/origin/challenge invariants above.

## 15. Common Testing Mistakes

| Symptom | Misconception or bug | Proper verification |
| --- | --- | --- |
| `@WithMockUser(roles = "ADMIN")` returns `200` | Assuming MFA passed | Separate policy tests from real login/verify tests |
| Injecting `MFA_COMPLETE` into `SecurityContext` | Treating a test flag as verifier proof | Test server-side code issuing the state/authority |
| Testing only invalid OTP | A verifier that rejects everything also passes | Include valid OTP acceptance cases |
| Testing only valid OTP | A verifier that accepts everything also passes | Include invalid, expired, and replay cases |
| Wrong OTP POST missing CSRF | Failure may be CSRF before verifier | Supply valid CSRF to test OTP handling |
| Simulating login form with `@WithMockUser` | Password manager never ran | Submit real form password over the request |
| User A's unexpired proof works for user B | Proof not bound to subject/session | Verify binding and session lifecycle |
| Mock OIDC token has `acr=high` | Assuming IdP ran MFA | Test signed ID tokens/JWS and the IdP contract |
| JWT has client-written `mfa=true` claim | Reading unverified claims | Use real decoder/issuer/audience validators |
| Using `Thread.sleep` to test expiry | Slow, flaky tests | Inject `Clock` |
| Having admin role grants resource access | Step-up condition bypassed | Test both role and MFA proof |
| Copying MFA APIs from another version | Won't compile or policy behaves differently | Check exact version docs and integration tests |
| Logout clears session while proof stays in cache | Broken cleanup lifecycle | Test requests after logout and state revocation |
| WebFlux mock tests use Servlet `HttpSession` | Different HTTP/session model | Use `WebSession` and Reactor Context |

## 16. Practice Exercises

### Exercise 1: Incomplete MFA Must Not Export Data

Write two MockMvc tests for `GET /api/sensitive/export`: `ROLE_REPORTER` without proof must be rejected, and the same role with proof created by a **test verifier** must succeed. Explain which test checks policy only and which genuinely exercises the verifier.

### Exercise 2: Verifying Challenge Lifecycle

Create a single-use challenge for `operator`, send a wrong response, then the right response, and then replay the right response again. Expect the wrong one rejected, the right one accepted once, and the replay rejected. Confirm the verifier binds the challenge to the right principal and session.

### Exercise 3: Testing Role and MFA Independently

Test all four combinations: right role/right MFA; right role/missing MFA; wrong role/right MFA; wrong role/missing MFA. Only the first combination may enter the sensitive endpoint. Also test entry point behavior for unauthenticated users.

### Exercise 4: Time Bounds

Inject `Clock.fixed(...)` for server-side proof. Four minutes after verification, access remains valid; after six minutes, step-up must be required again. Do not use `Thread.sleep()` to simulate elapsed time.

### Exercise 5: OIDC Assurance Levels

An endpoint requires MFA via the IdP. Write mocked-principal tests to check `acr`/`amr` policy mapping, then design integration tests with **signed** ID tokens: valid issuer/audience with low assurance is rejected; matching high assurance is accepted; invalid signature/expired token is blocked by the decoder.

### Exercise 6: Servlet vs. Reactive

Describe how to implement the same matrix with `MockMvc` and `WebTestClient`. Point out where `HttpSession`/`SecurityFilterChain` vs. `WebSession`/`SecurityWebFilterChain` apply, along with the limits of `@WithMockUser` against a real HTTP server.

### Exercise 7: Version Verification

In an isolated test environment, review the documentation for the exact Spring Security version your project uses. Identify built-in MFA or factor mechanisms, Servlet/Reactive support, proof representation, and test APIs. Produce a decision table—"built-in / IdP / custom step-up"—without inferring from dependency names alone.

## 17. Completion Checklist

- [ ] Verified **real MFA version and feature availability**, configured accurately for the active stack.
- [ ] Clearly defined the first factor, second factor, and target assurance level.
- [ ] Covered guest, wrong password, and right password without MFA.
- [ ] Covered wrong/right MFA, expired challenges, and replay protection.
- [ ] Proof is minted by a trusted verifier, not merely `@WithMockUser` or client-supplied flags.
- [ ] Proof is bound to principal, session, or token per design.
- [ ] Enforced TTL/step-up freshness and tested with a controlled clock.
- [ ] Handled logout, identity switch, credential revocation, recovery, and separate devices.
- [ ] MFA never implicitly grants extra business roles/permissions.
- [ ] Tested sensitive routes/methods as well as equivalent alternate paths.
- [ ] Tested CSRF, cookies, and HTTP redirects under real mechanics.
- [ ] For OAuth2/OIDC/JWT, trust claims **only after** token/IdP verification.
- [ ] Classified mock-principal tests as **policy tests**, never mislabeling them as E2E MFA.
- [ ] Did not declare production MFA secure based solely on mock server/IdP `200` results.

## 18. Conclusion

MFA is a **chain of authentication backed by trustworthy proof**, not a role or attribute injected by a test. `@WithMockUser`, `mockJwt()`, and `oidcLogin()` help verify authorization once a principal exists, yet they do not prove that a password, OTP, WebAuthn device, or Identity Provider genuinely verified an additional factor.

To verify multi-factor security, confirm **what your version and configuration actually support**, wire the appropriate integrated components, and test both accepted and rejected requests: unauthenticated, first factor only, invalid/expired/replayed challenge, valid verification, missing role, logout, and separate sessions. Above all, tests must prove **proof is issued by a trusted verifier** and remains valid only within the exact authorized context.

## 19. References

- [Spring Security Reference — Authentication (Servlet)](https://docs.spring.io/spring-security/reference/servlet/authentication/index.html): login mechanisms and version-specific options.
- [Spring Security Reference — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): `AuthorizationManager` and authorization decisions.
- [Spring Security Reference — Testing MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): helpers for authentication, CSRF, and HTTP assertions.
- [Spring Security Reference — Reactive Authentication](https://docs.spring.io/spring-security/reference/reactive/authentication/index.html): Reactive mechanisms and context selection.
- [Spring Security Reference — Reactive Web Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html): `WebTestClient`, mocked authentication, and CSRF.
- [Spring Security Reference — OAuth2 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html): OIDC/OAuth2 login and authentication components.
- [Spring Boot Reference — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@SpringBootTest`, mock web, and `RANDOM_PORT`.
- [W3C — Web Authentication](https://www.w3.org/TR/webauthn-3/): challenges, authenticator assertions, and user verification.
- [RFC 6238 — Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238): TOTP and time-step windows.
