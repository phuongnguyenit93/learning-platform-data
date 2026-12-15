# ASVS Session Management

## 1. Using ASVS to Turn Session Management into Verifiable Requirements

The OWASP Application Security Verification Standard (ASVS) provides requirements for designing and testing application security controls. For session management, the goal is maintaining a reliable link between requests and an authenticated user while terminating that link at the right time.

An application does not meet this goal simply because login works. If old tokens keep working after logout, sessions renew indefinitely, or disabled employees can still call APIs, the session lifecycle is flawed.

This lesson uses **ASVS 5.0.0** as its baseline. Session management resides in **V7 — Session Management**; cookies relate to V3, while self-contained tokens relate to V9. Always include the version when citing requirement IDs to avoid confusion with ASVS 4.x numbering. The authoritative source is [ASVS 5.0.0 — V7 Session Management](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x16-V7-Session-Management.md).

ASVS verification levels L1/L2/L3 are not NIST's AAL1/AAL2/AAL3. Passing a session management test suite also does not prove an application meets all of ASVS at a given level.

## 2. Identify Exactly Which "Session" Is Being Managed

In an IAM system, a user can simultaneously hold several artifacts:

- A cookie referencing a web session at the application.
- A login session at the enterprise IdP.
- An access token for calling APIs.
- A refresh token used to obtain new access tokens.
- Sessions on another browser or device.

They may be related, yet they are not the same object. Logging out of a web session does not automatically delete the IdP session; revoking a refresh token does not automatically invalidate already-issued access tokens.

For example, a contract portal uses a cookie for its web UI and an access token for a document service. When the user clicks logout, if the backend only clears the cookie, a previously copied token can still be used at the document service.

Before choosing a solution, inventory where each session or token type is created, stored, verified, and terminated. With SSO, include both the RP and IdP. This scope establishes what current-session logout, all-devices logout, and ecosystem-wide logout actually mean.

## 3. Selected ASVS Requirements to Reference

The table below highlights key focus areas; brief summaries do not replace full requirements in the standard:

| ASVS 5.0.0 | Focus |
| --- | --- |
| V7.1.1–V7.1.3 | Documentation of timeouts, concurrent sessions, and SSO coordination |
| V7.2.1–V7.2.2 | Trusted backend verifies tokens; session tokens generated dynamically |
| V7.2.3 | Reference tokens use CSPRNG with at least 128 bits of entropy |
| V7.2.4 | New token upon authentication or re-authentication; existing token terminated |
| V7.3.1–V7.3.2 | Enforcing inactivity timeout and absolute lifetime |
| V7.4.1–V7.4.2 | Effective session termination; disabling accounts terminates all sessions |
| V7.4.3–V7.4.5 | Managing sessions after auth factor changes, logout, and admin revocation |
| V7.5.1–V7.5.3 | Re-authentication for sensitive changes and session management |
| V7.6.1–V7.6.2 | Re-authentication in federation and deliberate session creation actions |

Requirements carry different applicability levels. For instance, V7.5.1 at L2 requires full re-authentication before modifying attributes affecting authentication. Never substitute merely holding a valid cookie for this requirement.

## 4. Generating Session Tokens and Preventing Session Fixation

With reference tokens, the browser holds an unpredictable value; the backend uses it to look up the session record. Token values must not be user IDs, timestamps, emails, or sequential strings.

The Java example below generates a 256-bit random value, exceeding the minimum entropy threshold in V7.2.3:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class SessionTokenGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    private SessionTokenGenerator() {
    }

    public static String generate() {
        byte[] value = new byte[32];
        RANDOM.nextBytes(value);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(value);
    }
}
```

This snippet illustrates reference-token generation only, not a complete session management system. You must still handle storage, account binding, timeouts, cookies, revocation, and authorization checks.

Session fixation happens when an attacker makes a victim use a token the attacker already knows, and that token remains usable after login. Therefore, never upgrade a pre-login session into an authenticated session merely by attaching `userId` while keeping the same token.

A proper flow generates a new token after authentication, terminates the old token, and carries forward only permitted pre-login data. Re-authentication must also handle token lifecycles appropriately. When rotating tokens, ensure concurrent requests do not accidentally keep the old token active.

## 5. Cookies Protect Transport, Not Backend Controls

An illustrative session cookie:

```http
Set-Cookie: __Host-session=<opaque-session-token>; Path=/; Secure; HttpOnly; SameSite=Lax
```

In this configuration:

- `Secure` restricts sending the cookie over secure connections.
- `HttpOnly` prevents JavaScript from reading the cookie directly via standard APIs.
- `SameSite` restricts certain cookie transmissions in cross-site contexts.
- The `__Host-` prefix accompanies `Secure`, `Path=/`, and no `Domain` attribute.

`SameSite` values must fit real flows, especially SSO callbacks. Do not apply a single value universally without testing identity-federation flows. Specific cookie requirements reside in [ASVS 5.0.0 — V3.3 Cookie Setup](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x12-V3-Web-Frontend-Security.md#v33-cookie-setup).

`HttpOnly` does not make an app immune to XSS: malicious script can still perform actions using the victim's session. `SameSite` also does not replace full CSRF defenses. State-changing requests must be protected per architecture—such as anti-CSRF tokens and appropriate origin checks. See [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

Never pass session tokens in URLs, logs, error messages, or analytics data. If a value grants session usage, treat it as a secret even if it contains no personal data.

## 6. Distinguish Inactivity Timeout and Absolute Lifetime

**Inactivity timeout** bounds the acceptable period without activity. **Absolute lifetime** bounds a session's total duration even when the user remains continuously active.

Example hypothetical policy for the contract portal:

```yaml
sessionPolicy:
  idleTimeoutMinutes: 15
  absoluteLifetimeHours: 8
  maxConcurrentSessions: 3
  onConcurrentLimitReached: REJECT_NEW_SESSION
```

These numbers are illustrative, not mandatory ASVS limits for every app. Organizations must choose based on risk, business needs, and applicable standards.

If a user logs in at 08:00, performs a final action at 09:00, and then stops, the session expires via idle timeout. If they work continuously, the session must still hit the configured absolute limit. Rotating cookies or refreshing access tokens must not unintentionally reset this limit without a policy-valid re-authentication event.

The backend must decide expiration, not JavaScript timers or client-side redirects. Every protected request must be checked against trusted server-side session state.

Also define which activities update `lastActivityAt`. If a tab auto-polls every minute and resets the idle timer, a user who walked away might never be deemed inactive. Background activity and user activity can be separated in policy, while never trusting client-supplied timestamps.

## 7. Logout and Revocation Must Invalidate Old Credentials

Effective logout typically has two parts: ending session usability on the backend and deleting the corresponding credential on the client. Simply redirecting to a login screen does not accomplish this.

With stateful sessions, the backend can delete or mark the session record revoked. Subsequent requests using the old token must be rejected, even if the sender restores the cookie manually.

With self-contained tokens, a service checking only signature and `exp` will not know the user just logged out. A mechanism making termination effective is needed—such as session-state lookup, token/session denylists, or comparing an account's revocation version.

An internal design might use `sessionEpoch`:

```text
Account:
    id
    state
    currentSessionEpoch

Session:
    accountId
    sessionEpoch
    createdAt
    lastActivityAt
    revokedAt
```

When all sessions must end, the backend increments `currentSessionEpoch`; sessions carrying an old epoch become invalid. This only works if every place accepting credentials checks the current value or an equivalent revocation mechanism.

If an API still verifies JWTs standalone and ignores revocation state, incrementing the epoch elsewhere does not protect that API. Caches, event propagation lag, and intermediary services must be accounted for in the same design.

Short token lifetimes shrink the exposure window yet do not satisfy immediate termination once a termination event triggers. Signature, algorithm, timestamp, and audience checks for self-contained tokens are also covered separately in [ASVS 5.0.0 — V9 Self-contained Tokens](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x18-V9-Self-contained-Tokens.md).

## 8. Managing Multiple Sessions and Factor Changes

One user may use a laptop, phone, and another browser. Policy must define allowed session counts and behavior at the limit: rejecting new sessions, asking the user which session to end, or handling per published rules.

Do not merely display a list of devices. The backend needs distinct session identifiers to target revocations accurately. If every device shares one token, terminating a single session reliably becomes difficult.

Under V7.4.3, applications must offer an option to terminate other sessions after successfully changing or removing an authentication factor. Organizations may enforce stricter policies for high-risk events, while distinguishing standard requirements from internal choices.

V7.5.2 requires users to be able to view and, after re-authenticating with at least one factor, terminate active sessions. This feature must verify the user is revoking only their own sessions, avoiding turning the session-management screen into a cross-account access bug.

When an account is disabled or deleted, all active sessions must be terminated. "Blocking new logins" while allowing existing sessions to keep calling APIs leaves offboarding incomplete.

## 9. Sensitive Changes Require Appropriate Re-Authentication

A stolen session token can still pass signature and expiration checks. If that token alone suffices to change recovery email, phone number, or MFA, an attacker can turn temporary session hijacking into long-term account takeover.

Therefore, distinguish:

- Having an active session.
- Having re-authentication evidence recent and strong enough for the current action.
- Having permission to perform that action on the exact resource.

For example, a contractor reading contracts should not be able to change recovery details merely because the same session can reach the profile page. The change flow must re-verify per applicable requirements before saving changes.

Never treat issuing a new token as proof the user just re-authenticated. A new token's `iat` may simply reflect refresh time; it is not necessarily when the user authenticated.

Re-authentication also does not replace authorization. Someone who just completed MFA still lacks permission to administer another person's account unless policy permits it.

## 10. Coordinating Application Sessions and SSO Sessions

In SSO, the RP and IdP may maintain independent sessions. Clearly specify their relationship:

- When the RP expires, under what conditions may the IdP reuse an old session?
- When the user logs out at the RP, does the IdP session end too?
- When the IdP disables an account, how does the RP detect it and terminate sessions?
- When business logic demands re-authentication, how does the RP verify event recency?

For example, the RP reaches its eight-hour absolute lifetime, immediately redirects to the IdP, and receives a response based on the old session without needed re-authentication evidence. If policy requires the user to actually re-authenticate, this redirect cycle fails the goal.

With OIDC, RPs can use mechanisms like requesting max authentication age and checking `auth_time` and context returned by the IdP. Requests and checks must follow the spec rather than inferring from a "login succeeded" page. See [OIDC Core — Authentication Request and ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

An explicit user action or consent is also required to create a new session under V7.6.2. After logout, do not silently recreate an application session just because the browser still holds an SSO session.

## 11. Example Backend Session Check

The pseudocode below illustrates reference tokens and revocation epochs. It does not replace a security framework or complete storage design:

```text
authenticateRequest(request, now):
    rawToken = readSessionCookie(request)
    require rawToken exists

    session = sessionStore.lookupByTokenDigest(hash(rawToken))
    require session exists
    require session.revokedAt is absent

    account = accountStore.lookup(session.accountId)
    require account.state == ACTIVE
    require session.sessionEpoch == account.currentSessionEpoch

    require now < session.createdAt + policy.absoluteLifetime
    require now < session.lastActivityAt + policy.idleTimeout

    if qualifiesAsUserActivity(request):
        sessionStore.touchIfStillValid(session.id, now)

    return AuthenticatedContext(
        account.id,
        session.id,
        session.lastAuthenticatedAt
    )
```

The backend continues checking permissions on every operation. Never place `ALLOW_ALL` into the context simply because the session is valid.

`touchIfStillValid` emphasizes that activity updates must never revive a recently revoked or expired session. Under concurrent requests, use appropriate storage operations so timestamp updates never overwrite termination state.

Storing a digest of the reference token is a design choice to reduce exposure of usable values if the session store is read without authorization. It does not substitute for sufficient entropy, datastore protection, or access controls.

If the state store is unreachable, the system needs a designed failure mode. Never fall back to trusting the cookie unconditionally to preserve availability.

## 12. Turning Requirements into Acceptance Scenarios

The following scenarios illustrate building test criteria, not results from an executed assessment:

| Scenario | Observation Method | Expected Result |
| --- | --- | --- |
| Login from pre-auth session | Capture before/after tokens, test old token | New token issued; old token cannot access |
| Logout | Retain token copy and call protected endpoint | Backend rejects terminated token |
| Idle timeout elapsed | No valid activity long enough, then send request | Session cannot continue as before |
| Absolute lifetime reached | Sustain activity past limit | Require re-authentication per policy |
| Account disabled | Use open sessions across multiple devices | No session remains usable |
| Factor changed | Test option to end other sessions and retry them | Selected sessions are effectively revoked |
| Cross-instance calls | Terminate on instance A, send token to B | Cannot bypass control by switching instances |
| Edit recovery email | Attempt action with old session only | Flow requires appropriate re-authentication |
| RP expired while IdP session live | Inspect actual authentication event at IdP | Do not treat redirect or refresh as re-authentication |

Evidence should include the requirement and standard version, endpoint scope, relevant configurations, redacted requests/responses, and expected results. Testing only HTML pages while skipping APIs, document downloads, or WebSockets leaves test scope incomplete.

Additional practical guidance is in the [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html). Standards state what must be verified; engineering teams must define mechanisms and evidence suited to their applications.

## 13. Session Logging and Operations

Track session creation, token rotation, re-authentication, expiration, logout, and admin revocation events. Each event needs enough context to investigate subject, session, and cause, without storing verbatim tokens.

A session reference ID used in logs must differ from the bearer value the client uses. Limit device and location data to what is necessary; do not collect extra personal data just because a session-management UI could display it.

For long-lived connections like WebSockets, specify how termination affects open connections. Checking cookies only at handshake while ignoring account state changes can let channels outlive the intended session lifecycle.

Also consider tasks started prior to revocation. Sensitive actions may need re-checks at execution or commit time to prevent an old request's decision from becoming indefinite permission.

## 14. Self-Check Scenario

An application has `Secure` and `HttpOnly` cookies, JWTs expiring after one hour, a logout button clearing cookies, and UI redirecting to the login page. A security engineer keeps the JWT from before logout and continues calling the contract-download API.

Browser controls are partially working, yet session termination is ineffective where JWTs are accepted. All session credentials must be inventoried, revocation enforcement must be designed at the API, and old tokens must be re-tested after termination.

In another scenario, the backend revokes the session properly, yet an employee removed from a project can still read contracts using another active session. The issue here also involves permission lifecycles and resource checks. Session management must coordinate with RBAC, ABAC, tenants, and account status so effective access always reflects current policy.
