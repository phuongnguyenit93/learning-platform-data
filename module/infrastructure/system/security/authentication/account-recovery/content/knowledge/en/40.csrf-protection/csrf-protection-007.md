# CSRF test coverage: CSRF test coverage in account recovery flows

A test case sending a POST without a CSRF token and receiving 403 is not enough to prove the recovery flow is protected. The request may have been rejected because the session was invalid, the recovery token expired, or the payload was malformed. Another MFA-replacement endpoint might still omit the check.

CSRF coverage must prove two things: legitimate requests from supported journeys still succeed; forged requests do not cause sensitive state changes. Evaluation must cover both server-side handling layers and real browser behavior.

This lesson explains how to design CSRF test scope for password, MFA, passkey, and authentication-device recovery. Paths, fixture names, and data below are examples illustrating test design.

## 1. Define what must be proven before writing tests

CSRF exploits the browser automatically sending credentials—typically cookies—in a request the user did not intentionally authorize in business terms.

In recovery flows, the relevant cookie may be a pre-login session or a limited-privilege recovery session. Do not test only cases where the user already holds a full login session.

A test suite should demonstrate the following properties:

| Property | Condition to observe |
| --- | --- |
| Legitimate requests are accepted | With sufficient recovery proof and valid CSRF, authorized operations succeed |
| Unprotected requests are blocked | When all other conditions are valid, missing or wrong CSRF causes no sensitive changes |
| Tokens are bound to the right context | Tokens from another session or transaction cannot be used outside designed bindings |
| All entry points are protected consistently | Legacy endpoints, HTML forms, APIs, and aliases create no bypass paths |
| Account state remains intact | Blocked requests do not alter passwords, MFA, passkeys, or recovery permissions |
| Browser mechanisms are evaluated accurately | SameSite, CORS, and Fetch Metadata are observed in appropriate contexts |

CSRF tokens and recovery tokens have different purposes. Having a valid CSRF token does not prove the user is authorized to recover the account. Conversely, do not assume every recovery credential acts as a CSRF defense without analyzing how that credential is transmitted.

OWASP describes mechanisms such as synchronizer tokens, signed double-submit cookies, source checks, and Fetch Metadata. Test scope must track the mechanisms the system actually implements. See [OWASP: CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

## 2. Inventory sensitive actions

The inventory should be organized by business impact, not solely by visible screens.

| Action | Example entry point | State of concern |
| --- | --- | --- |
| Initiate recovery request | POST /recovery/requests | Transaction creation, notifications, and abuse controls |
| Exchange evidence for recovery session | POST /recovery/exchange | Account bound to session and privilege scope |
| Set new password | POST /recovery/password | Password, single-use token, transaction, and related sessions |
| Replace or remove MFA | POST /recovery/mfa/replace | Factor list and granted permissions |
| Begin passkey registration | POST /recovery/passkeys/options | Bound challenge and transaction |
| Finish passkey registration | POST /recovery/passkeys/finish | New credential bound to the right account |
| Change recovery channel | POST /recovery/contacts | Verified address or phone number |
| Cancel recovery process | POST /recovery/cancel | Recovery authority terminated with proper scope |

Not every endpoint has the same cookie requirements or CSRF controls. For public steps like initiating a recovery email, assess the impact of forced requests and design appropriate defenses; CSRF tokens do not replace anti-spam or account-enumeration protections either.

GET, HEAD, and OPTIONS must be covered to verify they perform no account changes or unintended sensitive privilege grants. Opening an email link must never automatically change a password, remove MFA, or complete passkey registration.

Endpoints with bearer tokens placed explicitly by the client in `Authorization` follow a different model from auto-sent cookies. Verify that the endpoint does not silently accept cookies as a fallback authentication path, which would alter CSRF assumptions.

## 3. Prepare fixtures so failures are meaningful

A good fixture establishes a known initial state:

- Independent accounts A and B, with illustrative data.
- Recovery session A is already eligible for a specific action.
- Recovery session B has its own cookie and CSRF token.
- Recovery credentials are valid and unused.
- Payloads satisfy business policies, such as a valid new password.
- Origin and other headers match the case under test.

Then change only the exact factor being tested. To prove missing CSRF is blocked, do not simultaneously send invalid recovery credentials, an invalid password, and an unpermitted Origin.

### Create fresh data for each case

Recovery actions often use single-use permissions. If a passing case already consumed the credential, reusing it in a missing-CSRF case might only prove the credential was already spent.

Each case requires a fresh fixture or a state-reset mechanism designed specifically for the test environment. Never share a single transaction across sequential tests or rely on a previous test to prepare data.

### Snapshot sensitive state before the request

Depending on the action, comparison data may include:

~~~text
passwordVersion
authenticatorIds
recoveryContactIds
recoveryTransactionState
recoveryCredentialConsumedAt
activeSessionVersions
pendingAuthenticatorBinding
~~~

These are illustrative property names. Passwords, tokens, or backup codes do not need to appear in state-comparison reports.

Blocked requests may still increment abuse counters or generate audit events. Therefore, "no sensitive changes" does not mean every operational record must remain immutable. Assertions must distinguish permitted side effects from changes to account permissions or secrets.

## 4. Server-side test matrix

The matrix below illustrates an endpoint using a cookie-backed recovery session and session-bound CSRF tokens. Origin and Fetch Metadata policies are examined in a later section.

| Case | Other conditions | Expectation |
| --- | --- | --- |
| Valid CSRF for the right session | Valid recovery permission and payload | Operation succeeds exactly once |
| Missing CSRF token | Remaining conditions valid | Blocked, no sensitive changes |
| Empty or whitespace-only token | Remaining conditions valid | Not accepted as a valid token |
| Wrong random token value | Remaining conditions valid | Blocked |
| Token from session B sent with session A | Two independent fixtures | Blocked per session binding |
| Old token after rotation or revocation | Rotation occurred per policy | Cannot continue being used outside policy |
| Valid CSRF but wrong recovery permission | Valid payload | Rejected by authorization controls |
| Valid CSRF but transaction already completed | Fixture in completed state | Does not modify account a second time |
| Header and form field both present with conflicting values | Contract may accept both | Deterministic behavior, creating no bypass via precedence |
| Multiple token values in the same parameter or header | Request compatible with infrastructure parsing | Rejected or handled under published consistent rules |
| Changed content type or HTTP method | Same account-change intent | Does not enter an unprotected handler path |
| Calling legacy endpoint or alias | Same business permissions and payload | No entry path bypassing CSRF |

Do not assume CSRF tokens must be single-use. A synchronizer token may be reused across multiple requests in the same session by design. Test the actual lifecycle rules in effect rather than demanding token rotation on every POST.

If using signed double-submit cookies, add cases tampering with signatures, pairing tokens across sessions, and manipulating cookies per the threat model. Merely proving a cookie and field contain the same string is insufficient to prove secure binding.

### Do not observe 403 status alone

When an endpoint returns 403, confirm the request traversed the security chain under test and was blocked by the intended layer. Non-sensitive internal error codes, security events, or verification that the account-changing service was never invoked can be used.

At the same time, re-read business state. A severe bug occurs when a system writes the new password or consumes the token before returning the CSRF error.

Conversely, a passing case must observe the properly scoped state change. Receiving 200 without verifying the password actually updated can mask a non-functional handler.

## 5. MockMvc examples for Spring Security applications

Spring Security provides helpers to inject valid or invalid CSRF tokens into MockMvc requests. Common forms are `csrf()`, `csrf().asHeader()`, and `csrf().useInvalidToken()`. See [Spring Security: Testing with CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html).

The examples below assume MockMvc is wired with the application's real security filter chain. `RecoveryFixture`, `fixtures.authorizedRecovery()`, `snapshot()`, and `assertNoSensitiveChanges()` are illustrative test suite helpers, not built-in Spring APIs.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@Test
void rejectsMissingCsrfWithoutChangingRecoveryState() throws Exception {
    RecoveryFixture fixture = fixtures.authorizedRecovery();
    var before = fixtures.snapshot(fixture);

    mockMvc.perform(post("/recovery/password")
            .session(fixture.session())
            .header("Origin", "https://accounts.example.test")
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .param("newPassword", fixture.validNewPassword()))
        .andExpect(status().isForbidden());

    fixtures.assertNoSensitiveChanges(before);
}

@Test
void rejectsInvalidCsrfWithoutChangingRecoveryState() throws Exception {
    RecoveryFixture fixture = fixtures.authorizedRecovery();
    var before = fixtures.snapshot(fixture);

    mockMvc.perform(post("/recovery/password")
            .session(fixture.session())
            .header("Origin", "https://accounts.example.test")
            .with(csrf().useInvalidToken())
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .param("newPassword", fixture.validNewPassword()))
        .andExpect(status().isForbidden());

    fixtures.assertNoSensitiveChanges(before);
}

@Test
void acceptsValidCsrfAndCompletesOnlyTheAuthorizedAction() throws Exception {
    RecoveryFixture fixture = fixtures.authorizedRecovery();

    mockMvc.perform(post("/recovery/password")
            .session(fixture.session())
            .header("Origin", "https://accounts.example.test")
            .with(csrf())
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .param("newPassword", fixture.validNewPassword()))
        .andExpect(status().isNoContent());

    fixtures.assertPasswordRecoveryCompletedExactlyOnce(fixture);
}
~~~

The 204 status in the passing case is the illustrative endpoint's choice; production applications may use another code per contract. If a Fetch Metadata layer requires additional headers, fixtures should supply them according to the scenario.

Points to preserve in these examples:

- Never disable security filters to make requests reach controllers.
- Never turn a recovery fixture into a full login session if the real flow uses only a restricted session.
- Each test method creates a fresh fixture.
- Both negative and positive cases use valid business payloads.
- Assertions verify account impact, not just HTTP status codes.

The `csrf()` helper is convenient for testing filter integration, but it does not prove real pages emit tokens properly or real JavaScript sends them properly. Nor does it prove on its own that token A is bound to session A.

To test binding, obtain tokens issued by the real system for two sessions, preserve their respective cookies or sessions, and actively swap them. When the application uses a custom token repository or request handler, add tests exercising that exact issuance and verification path.

## 6. Testing Origin and Fetch Metadata per policy

Request sources must be evaluated by scheme, host, and port. Never test by checking for a substring resembling a trusted domain.

Suppose the application runs at:

~~~text
https://accounts.example.test
~~~

Contexts to distinguish:

| Sending source | Relationship to app | What must be proven |
| --- | --- | --- |
| https://accounts.example.test | Same-origin | Legitimate journey works when all conditions are met |
| https://untrusted.example.test | Same-site but cross-origin | Untrusted subdomain is not trusted by default |
| https://accounts.example.test:8443 | Same site but different port and origin | Origin checker does not overlook port |
| https://attacker.other.test | Cross-site | State-changing requests are handled under anti-forgery policy |
| Origin: null | Opaque origin or special context | String `null` is never treated as a trusted source |
| Missing Origin | Missing signal | Designed fallback applies; checks are not skipped wholesale |

These are hostnames dedicated to isolated test environments; they do not point to a real recovery service.

`Sec-Fetch-Site` describes `same-origin`, `same-site`, `cross-site`, or `none` relationships. This header is a contextual signal, not recovery proof. See [MDN: Sec-Fetch-Site](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Sec-Fetch-Site).

If policy requires rejecting cross-site calls on sensitive endpoints, include a case with valid CSRF but a rejected source to prove that rule takes effect. If a cross-origin frontend is allowed, include separate cases for the allowed origin and a lookalike origin outside the list.

For missing Fetch Metadata, document the fallback mechanism: e.g., CSRF tokens and source validation where supported, or rejection on particularly sensitive endpoints. Never treat header absence as a sign the request is safe.

An HTTP test client can set headers arbitrarily that browser JavaScript cannot freely set. Therefore, server-side header tests evaluate server decision branches; they do not replace observing the headers browsers actually emit.

## 7. Real browser testing is essential

MockMvc does not fully simulate browser cookie rules, navigations, CORS, and Fetch Metadata.

A browser test suite can include:

1. Open a legitimate recovery journey on the application's origin.
2. Confirm cookies and recovery state are established as designed.
3. Open a page simulating an untrusted source within the same user browser context.
4. Submit a form or request per the scenario under evaluation.
5. Observe the actual request, server response, and post-request account state.
6. Repeat with fresh fixtures across different origins and submission methods.

Users A and B need independent browser contexts to avoid accidentally sharing cookies. However, the page simulating a forged source must be opened within the context holding the evaluated user's session; using a completely empty context might only prove there is no session.

### Cross-site forms do not need to read responses

A page from an untrusted origin might contain an illustrative form:

~~~html
<form action="https://accounts.example.test/recovery/password" method="post">
  <input type="hidden" name="newPassword" value="IllustrativeTestValue">
  <button type="submit">Submit test scenario</button>
</form>
~~~

This is data for an isolated test environment. The form lacks a valid CSRF token; the expectation is no sensitive state change.

If the browser withholds the cookie due to SameSite, that scenario proves one browser defense layer works in the chosen context. It does not yet prove the server rejects CSRF when another request still carries the cookie.

Therefore, add same-site cases from untrusted subdomains and independent server-side tests to evaluate token validation. Never relax production cookie policies merely to force a test scenario to execute and treat that as evidence for the deployed configuration.

### CORS blocking reads does not mean the operation was blocked

Some requests can be sent even when the calling page cannot read the response. Hence, a CORS error in the console is not sufficient to conclude the account remained unchanged. Inspect server-side requests and business state.

For JSON or custom headers, browsers may send a preflight. Cover both paths blocked at preflight and paths where the actual request reaches the application. See [MDN: CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).

### SameSite must be observed accurately

Verify the cookie attributes actually issued and the contexts requiring support. Do not assume every cross-site POST omits cookies.

MDN notes that some browsers apply a more lenient default Lax behavior for newly set cookies, including a short window for POSTs. This differs from explicitly configuring `SameSite=Lax`. See [MDN: Set-Cookie and SameSite](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie#samesitesamesite-value).

Do not rely on browser-dependent default behaviors to protect sensitive operations. The test suite should record the actual browser and configuration evaluated.

## 8. Covering the full journey and session lifecycle

Testing only the password-setting endpoint is insufficient. A forged request at an earlier step can bind the session to a different transaction or prepare an unintended factor change.

Scenarios to include in scope:

| Scenario | Business expectation |
| --- | --- |
| Browser not logged in but holds pre-session | Pre-login defenses remain in effect |
| Exchanging evidence for recovery session | Cannot be forcibly bound to an unintended transaction |
| Logged in as session A while recovering B | Does not silently pick the wrong target account |
| Two tabs holding tokens from different points in time | Behavior follows lifecycle policy; CSRF is not disabled to mask errors |
| Canceling or expiring the recovery session | Remaining CSRF tokens do not resurrect lost authority |
| Navigating Back after completion | Resubmitting the form does not change the account a second time |
| Registering replacement passkey | Both challenge retrieval and completion match authorized rights and context |
| Switching to another recovery option | No fallback endpoint bypasses protection |
| Calling legacy endpoints or schemas | Security constraints still apply |

Distinguish CSRF errors from replay protection. A valid CSRF token may still be rejected because recovery authorization was already consumed; that is a separate control. The test suite should hold distinct evidence for each property.

At the same time, CSRF does not replace XSS controls. If malicious script runs within the same origin, it can interact with pages and tokens in ways outside the assumptions of cross-origin attacks.

## 9. Measuring coverage by scenario, not just code line percentage

A report showing high line coverage can still miss an entire MFA-replacement endpoint or fail to test a cookie-bearing request from an untrusted subdomain.

A useful synthesis maps:

~~~text
business action
    -> entry point and method
    -> session or credential type
    -> applied CSRF mechanism
    -> valid and forged scenarios
    -> account state to observe
~~~

Each result should include the fixture, request conditions, expectation, actual response, and final state comparison. Sensitive details should be masked or excluded from report data.

Signs of missing coverage include: all tests using valid `csrf()`; all negative cases also lacking recovery authorization; all tests running from a single origin; having no passing cases; or checking only the browser console without re-reading account state.

CSRF coverage is meaningful when it shows legitimate paths remain functional and all account-changing paths have been examined across relevant forgery contexts. Conclusions must be tied to the observed mechanisms, journeys, and environments, rather than treating a single 403 status or coverage number as a guarantee for the whole system.
