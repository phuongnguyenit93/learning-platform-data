# Session Fixation

> **Chapter:** Session  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Learners learn to model trust boundaries, defend against phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Understanding how an attacker forces a victim to use a session ID already known to the attacker, then exploits the application retaining that same ID after login to hijack the authenticated session. Learners will know how to rotate and invalidate session IDs at authentication, privilege, and recovery boundaries.

## Learning Objectives

After this lesson, learners can:

1. Explain **session fixation** and distinguish it from session hijacking, session prediction, and CSRF.
2. Describe the attack chain from the attacker knowing or imposing a pre-login session ID to the victim authenticating and the attacker using the session.
3. Identify trust boundaries in the session lifecycle: anonymous, pending authentication, authenticated, elevated privilege, and logged out.
4. Design creation, rotation, and invalidation of session IDs after login, MFA, step-up, privilege changes, and sensitive operations.
5. Protect session cookies with HTTPS, Secure, HttpOnly, SameSite, host/domain scope, and appropriate configurations.
6. Use built-in session fixation protection in Java Servlet / Spring Security instead of ad-hoc session ID management.
7. Build tests proving old session IDs are no longer accepted after authentication state changes.

## 1. What Is Session Fixation?

**Session fixation** is an attack in which an attacker knows or tricks a victim into using a session identifier controlled or known beforehand by the attacker. The victim logs in successfully, yet the application continues using that same session ID rather than issuing a new one. The attacker then presents the known ID and can access the victim's session.

Session IDs are typically sent via cookies, for example:

~~~http
Cookie: JSESSIONID=opaque-session-value
~~~

This value is a secret reference to server-side session state. If an application retains the session ID from the anonymous state into the authenticated state, anyone who knew that ID before login gains the new privileges without knowing the victim's password, OTP, or passkey.

The core issue of session fixation is that **the session's identity and privileges change while the session identifier does not**. The primary countermeasure is issuing a new session ID and invalidating the old ID when crossing an authentication or privilege boundary.

### Intuitive Example

1. Attacker learns the unauthenticated session ID is **S-123**.
2. Attacker causes the victim's browser to send a cookie containing **S-123**.
3. Victim logs in successfully.
4. Application attaches the authenticated state to session **S-123** without changing the ID.
5. Attacker sends **S-123** to the application.
6. Server finds the logged-in session and accepts the attacker's request.

Values in this example are illustrative only, not real session IDs. In a secure system, an ID used before login must never become the ID of an authenticated session.

## 2. Distinguishing Session Fixation from Other Session Bugs

Different session vulnerabilities can lead to the same outcome of unauthorized access, yet their starting points differ.

| Issue | How It Happens | Distinguishing Sign |
| --- | --- | --- |
| **Session fixation** | Attacker knows/imposes ID before login; application keeps ID after victim authenticates. | A pre-known ID is elevated from anonymous to authenticated. |
| **Session hijacking** | Attacker obtains the ID of an already-authenticated session. | Session is stolen after already holding privileges. |
| **Session prediction** | Attacker guesses or deduces valid session IDs due to weak generation. | ID has predictable structure or insufficient entropy. |
| **CSRF** | Browser sends unintended requests automatically carrying cookies. | Victim is tricked into performing an action; attacker need not know the session ID. |
| **Session replay** | A session message or token is captured and re-presented. | Old evidence is reused. |

These flaws can combine. For instance, an attacker may fix an ID before login and then use that ID like a hijacked session once the victim logs in. However, anti-fixation controls do not replace defenses against XSS, CSRF, token theft, or session ID prediction.

## 3. Modeling Session Trust Boundaries

A session typically starts anonymous and transitions as the user authenticates. An application may have states:

- **Anonymous:** no authenticated identity; may hold a shopping cart or UI preferences.
- **Pending authentication:** passed part of the flow, e.g., password correct but MFA incomplete.
- **Authenticated:** all policy authentication requirements met.
- **Elevated:** stepped up or granted context strong enough for privileged operations.
- **Logged out/revoked:** session no longer accepted.

The session ID is the key referencing server-side state. If the same ID traverses states of rising privilege, someone knowing the ID from a weaker state gains the privileges of the stronger state.

~~~mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> PendingAuthentication: Begin login
    PendingAuthentication --> Authenticated: Sufficient credential and MFA verified
    Authenticated --> Elevated: Step-up / reauthentication
    Elevated --> Authenticated: Privilege elevation expires
    Authenticated --> LoggedOut: Sign out / revoke
    Elevated --> LoggedOut: Sign out / revoke
    LoggedOut --> [*]
~~~

The diagram illustrates logical states. **Every transition to a higher trust or privilege level warrants evaluating session ID rotation**, especially anonymous → authenticated and pending MFA → authenticated. On downgrade or logout, the server must update state and invalidate corresponding sessions/credentials.

### Trust Boundaries to Inspect

| Boundary | Data / State Transition | Control |
| --- | --- | --- |
| Anonymous → pending login | Client begins authentication transaction. | Anonymous session must have no access to private data. |
| Pending login → authenticated | Credential/MFA verified. | Rotate session ID; invalidate prior ID. |
| Authenticated → elevated | Step-up or reauthentication succeeds. | Rotate ID or update session binding per framework and policy. |
| Password/credential change | Account security state changes. | Evaluate and revoke old sessions; rotate current session if retained. |
| Logout/revoke | Session terminates. | Invalidate server state and delete client-side cookie. |

## 4. The Session Fixation Attack Chain

An attack typically has three phases: **attacker prepares the ID**, **victim logs in with that ID**, and **attacker reuses the ID**.

~~~mermaid
sequenceDiagram
    autonumber
    actor A as Attacker
    actor V as Victim
    participant B as Browser
    participant App as Application
    A->>App: Create or obtain anonymous session S
    App-->>A: Session ID S
    A->>V: Trick browser into using session ID S
    V->>B: Open login page
    B->>App: Request with cookie S
    App-->>B: Login page
    V->>B: Enter valid credentials
    B->>App: Login request with S
    App->>App: Verify credentials successfully
    App->>App: Keep S and attach authenticated state
    App-->>B: Login succeeds with S
    A->>App: New request with cookie S
    App-->>A: Return data under authenticated session
~~~

The diagram shows a vulnerable application. In a secure flow, after successful authentication, the server must create a **new session ID S2**, invalidate S, and send only S2 to the victim's browser. Requests using old S must be rejected or remain solely a separate unprivileged anonymous session if the system explicitly maintains one.

### How Can an Attacker Know or Impose a Session ID?

Possibilities depend on the application, domain, and configuration:

- Application accepts session IDs in URLs or request parameters, allowing the attacker to send a link containing a known ID.
- Cookie domain scope is insufficiently restricted; a controlled subdomain attempts to set cookies for the parent domain.
- Unprotected HTTP channels are not properly redirected/secured or can be intercepted on the network.
- Application accepts arbitrary client-supplied session identifiers without replacing the ID after authentication.
- XSS or a flaw in another component lets the attacker manipulate cookies/sessions.
- User uses an attacker-controlled login link or environment.

Not every application lets an attacker impose cookies. Yet whenever an ID can be known beforehand and is kept after login, fixation risk exists.

## 5. Conditions for the Attack to Succeed

A fixation scenario usually requires simultaneously:

1. Attacker knows or can force the victim to use a specific session ID.
2. Application accepts that ID prior to login.
3. Victim logs in or completes authentication within that session.
4. Application keeps the same ID when elevating authentication state.
5. Attacker can replay the ID to the server while the session remains valid.
6. No additional controls binding the session to a device/key or detecting anomalous use block it.

Merely generating random session IDs does not completely solve fixation. A CSPRNG prevents guessing new IDs, yet the attacker may already know a valid ID previously generated by the server itself. **Rotating the ID on trust-state transitions** is the direct control.

## 6. Core Defense: Rotate Session ID After Authentication

After a user authenticates successfully, the server must issue a new, unpredictable session identifier and invalidate the old ID.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant S as Session service
    U->>B: Open login page
    B->>S: Request with anonymous session S1
    S-->>B: Login page
    U->>B: Present credentials and complete MFA
    B->>S: Authentication result with S1
    S->>S: Verify credentials and policy
    S->>S: Generate new session ID S2
    S->>S: Invalidate S1 or separate anonymous state
    S-->>B: Set-Cookie with S2
    B->>S: Subsequent request with S2
    S-->>B: Accept authenticated session
    Note over S: Requests using S1 receive no authenticated privileges
~~~

### Technical Requirements

- The new session ID must be generated via the framework/runtime CSPRNG.
- The old ID must no longer map to the authenticated state after rotation.
- Never accept both old and new IDs concurrently as two equal-privilege sessions unless an explicitly designed transition mechanism exists that cannot be exploited by attackers.
- Never blindly copy sensitive data or elevated privileges from the old session.
- The new cookie must be sent over HTTPS with appropriate attributes.
- Rotation must occur at the server-side auth boundary, not via client-side JavaScript swapping a value in the browser.

### Rotating IDs vs. Merely Replacing Cookies

If the server sends a new cookie yet still accepts the old ID for the same authenticated state, the attacker can still use the known ID. **Server-side session state** must be updated so the old ID loses privileges.

Similarly, deleting the old cookie in the victim's browser does not affect cookies saved by the attacker. The server must invalidate the old ID or ensure it only points to an unprivileged anonymous session.

## 7. When Should Sessions Be Rotated?

Login is the most critical point, though not the only point where trust level or privileges can change.

| Event | Session Action to Consider | Rationale |
| --- | --- | --- |
| Successful login | Mandatory new session ID and invalidate old anonymous ID. | Blocks elevating an attacker-known ID into an authenticated session. |
| Completing MFA after pending state | Rotate ID upon transitioning to full session. | Password-only stage ID must not become the full-MFA session. |
| Step-up / reauthentication | Rotate or update session binding per framework mechanism. | Authentication context and session usage rights changed. |
| Switching to higher role/privilege | Rotate ID and re-check permissions. | Limits attackers holding a low-privilege ID from gaining elevated rights. |
| Changing password or authenticator | Evaluate active sessions; revoke others and rotate current if kept. | Old credentials may have been exposed. |
| Account recovery | Issue new session per recovery workflow; revoke prior IDs/tokens per policy. | Recovery is an especially sensitive trust boundary. |
| Sign out | Invalidate server-side session and delete cookie. | Terminate access rights. |

Rotation at each event must fit the framework and product UX. It is mandatory **never to keep a pre-login known ID as the authenticated session ID**. For other actions, clearly determine whether privileges or security context changed.

## 8. Secure Session Cookies

Session IDs are typically transmitted in cookies. Good cookie configuration reduces risks of reading, tampering, misdirected domains, or insecure transmission.

Example:

~~~http
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Attributes:

| Attribute | Effect | Limitations |
| --- | --- | --- |
| **Secure** | Sends cookie only over HTTPS connections. | Requires HTTPS end-to-end; does not itself protect against XSS. |
| **HttpOnly** | JavaScript cannot read cookie via standard APIs like `document.cookie`. | XSS can still send requests on the user's behalf in the browser. |
| **SameSite=Lax/Strict** | Reduces some cross-site requests automatically sending cookies. | Does not replace full CSRF protection and does not directly fix fixation. |
| **Path=/** | Restricts cookie path to root in this example. | Path is not a strong security boundary between apps on the same host. |
| **No Domain** | Creates a host-only cookie. | Check same-named cookies and subdomains per app configuration. |
| **`__Host-` Prefix** | Browser requires Secure, `Path=/`, and no Domain. | Helpful only when browsers support it and server configures properly. |

For session cookies, avoid broad `Domain` attributes like `.example.test` unless sharing cookies across subdomains is genuinely required. Broad-domain cookies increase the risk of cookie injection/tossing from weaker subdomains.

### Cookie Flags Do Not Replace Session Rotation

`Secure`, `HttpOnly`, and `SameSite` are important protective layers, yet they do not prevent every form of fixation. If an application retains the same session ID after login, an attacker can still use a known ID regardless of `HttpOnly` or `SameSite`.

## 9. Do Not Transmit Session IDs in URLs

Some legacy applications use URL rewriting, for example:

~~~text
https://app.example.test/account;jsessionid=ABC123
~~~

This exposes the session ID in:

- Browser history.
- Access logs, proxy logs, and monitoring.
- `Referer` headers when navigating to external websites.
- Copied links sent via email/chat or screenshots.
- Analytics and request observability systems.

If an attacker obtains the ID from a URL, they can try to reuse the session. URL rewriting also makes fixing a session ID easier if the application accepts client-supplied IDs.

**Recommendation:** use protected session cookies over HTTPS; disable URL-based session tracking unless strict compatibility requires it. Never place session IDs in query parameters, paths, fragments, or hidden form fields by default.

## 10. Generating Session IDs and Protecting Server State

Session IDs must be created via a CSPRNG with sufficient entropy and contain no predictable info such as user ID, timestamp, role, or sequence numbers.

Principles:

- Use the vetted session manager of your framework/container.
- Never self-generate IDs using `Random`, timestamps, or hashes of public data.
- Session IDs should be opaque values containing no readable PII or privileges.
- Server stores session state and checks active/revoked status.
- Bound idle and absolute timeouts based on risk.
- Protect session stores, caches, replicas, and backups.
- Never let the client select subject, role, or authenticated state via unverified cookie payloads.

High-entropy session IDs defend against session prediction. However, if an attacker already knows the ID before login, entropy does not stop fixation; the server still must rotate the ID.

## 11. Java Servlet: Using Built-In Session ID Rotation

In Java Servlet 3.1 and later, `HttpServletRequest.changeSessionId()` lets the container swap the current session ID while retaining the session and its attributes per container behavior.

The following illustration invokes ID change **only after authentication succeeds**:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;

public final class LoginSessionHandler {

    public void onAuthenticationSuccess(HttpServletRequest request) {
        HttpSession session = request.getSession(false);

        if (session == null) {
            session = request.getSession(true);
        }

        // Only call after server fully verifies credentials
        // and mandatory MFA factors.
        request.changeSessionId();

        // Write server-side auth context after rotating ID.
        session.setAttribute("authenticated", Boolean.TRUE);
        session.setAttribute("authenticationMethod", "passkey");
    }
}
~~~

This is a conceptual example. In production code:

- Set authenticated state only after the entire authentication policy passes.
- Never rely on client-sent session attributes for authorization decisions.
- Verify container, session store, and framework behavior.
- For legacy projects using `javax.servlet`, package names differ from `jakarta.servlet`; match your application version.
- Never call `changeSessionId()` prior to authentication and assume fixation is prevented.

### Alternative: Invalidate and Create a New Session

If the platform does not support changing IDs, invalidate the old session and create a new one, taking care with data to retain:

~~~java
HttpSession oldSession = request.getSession(false);

if (oldSession != null) {
    oldSession.invalidate();
}

HttpSession newSession = request.getSession(true);
newSession.setAttribute("authenticated", Boolean.TRUE);
~~~

Transfer only truly necessary non-sensitive anonymous data, such as language preferences or a validated shopping cart. Never blindly copy all attributes from the old session, as attacker-controlled data or state could carry over. Handle concurrent requests, old cookies, and server-side state so the old ID is no longer valid.

## 12. Spring Security and Session-Management Frameworks

In Spring Security applications, use the framework's built-in **session fixation protection**. Exact configuration and default behavior depend on the Spring Security version, Servlet container, and application type.

A DSL-style configuration expressing the intent:

~~~java
http
    .sessionManagement(session -> session
        .sessionFixation(fixation -> fixation.changeSessionId())
    );
~~~

This is a conceptual configuration example; verify the exact API for your project's Spring Security version. Some versions/containers support `changeSessionId`, while other strategies create a new session or migrate select attributes.

When reviewing frameworks:

- Confirm session fixation protection is actually enabled.
- Understand the active strategy: changing ID, creating a new session, or migrating sessions.
- Verify behavior across form login, custom authentication filters, OAuth2/OIDC login, and custom MFA.
- Never disable protection merely to preserve a session attribute without assessing risk.
- Test before- and after-login IDs via browser or integration tests.
- Inspect logout, concurrent sessions, and distributed session stores.

**Avoid writing a custom session manager to replace a feature the framework already supports.** Use standard mechanisms, check version behavior, and write tests at actual authentication boundaries.

## 13. Session Fixation in MFA and SSO Flows

### 13.1 Multi-Step MFA

Suppose a user enters a valid password and the server creates a pending-MFA state. If an attacker knows the session ID at this stage and the application keeps that ID after MFA completes, the attacker can receive the fully authenticated session.

Secure flow:

1. Create or use a pending transaction with minimal permissions.
2. Verify password and mark primary factor satisfied server-side.
3. Verify MFA within the same transaction, matching the subject and unexpired.
4. Once all factors pass, rotate the session ID.
5. Invalidate the pending ID or separate it from the authenticated session.
6. Only then grant regular access permissions.

Never allow a pending-MFA session to call private APIs, change credentials, or enroll authenticators.

### 13.2 SSO/OIDC

In SSO flows, the application may create a session before redirecting to the IdP. After a successful callback, the application must establish the authenticated session in a fixation-resistant manner.

Verify:

- `state` binds the callback to the RP-initiated transaction.
- `nonce` is verified if required by the OIDC flow.
- Authorization code is exchanged with matching client, redirect URI, and PKCE verifier.
- ID token signature, issuer, audience, expiry, and nonce are verified.
- Application session ID is rotated when the authentication result is accepted.
- Callback does not allow an attacker to attach an authentication result to a different session.

`state` and `nonce` protect distinct parts of the OIDC flow; they do not replace rotating the application's session ID.

## 14. Logout, Revocation, and Distributed Sessions

After logout, the server must mark the session invalid. Merely deleting the browser cookie is insufficient because an attacker may have copied the cookie earlier.

Typical steps required:

1. Identify the current session from the verified cookie.
2. Mark the session ID revoked/invalid in the session store.
3. Delete or expire the browser cookie using matching name, `Path`, and `Domain`.
4. Revoke refresh tokens or related tokens if used in the flow.
5. Reject the old ID on subsequent requests.
6. Log appropriate audit events without logging raw session IDs.

In multi-instance systems:

- All nodes must see session state and revocation status consistently per requirements.
- Caches must not retain old ID privileges longer than policy permits.
- On ID rotation, handle concurrent requests and replication.
- Sticky sessions do not replace shared state or secure invalidation.
- If a session ID is compromised, support revoking the specific session and related sessions per policy.

### Logout Does Not Automatically Wipe All Browser Traces

The server must invalidate the session first; then the cookie is cleared via an expired `Set-Cookie` with matching identifying attributes. Client-side caches and other tokens must be handled separately. Never rely on the user closing a tab or browser to end a session.

## 15. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Keeping the same session ID after login | Attacker's pre-known ID gets elevated to authenticated. | Rotate ID and invalidate old ID after auth. |
| Only swapping the cookie in browser | Server still accepts the old ID. | Update session store state and revoke old ID. |
| Enabling HttpOnly and assuming fixation is solved | HttpOnly does not stop IDs from being known beforehand or retained. | Combine rotation, cookie flags, and lifecycle controls. |
| Putting session IDs in URLs | IDs can leak via logs/history/referrer and be fixed. | Use protected cookies; disable URL rewriting if possible. |
| Allowing overly broad cookie Domain | Weak subdomains can affect parent domain cookies. | Use host-only cookies and consider `__Host-` prefix. |
| Not rotating after MFA | Pending ID can become full session. | Rotate upon MFA completion and invalidate pending state. |
| Migrating all session attributes | Attacker-controlled data can enter authenticated session. | Transfer only necessary, validated, non-sensitive data. |
| Self-generating IDs with timestamp/`Random` | Risk of session prediction. | Use platform session manager/CSPRNG. |
| Logout only deletes cookie | Copied IDs can still be accepted by server. | Server-side revocation and cookie expiration. |
| Testing only the UI | Fails to catch server still accepting old IDs. | Test session IDs and state on server/APIs. |

## 16. Testing Session Fixation

Tests must prove that **the session ID changes** and **the old ID no longer holds authenticated privileges**.

### 16.1 Key Test Scenarios

| Scenario | How to Test | Expected Result |
| --- | --- | --- |
| Anonymous → authenticated | Record cookie before login, complete login, compare cookie after login. | New ID differs from old ID. |
| Reusing old ID | Send API request using pre-login cookie. | Receives no authenticated data or privileges. |
| Pending MFA → authenticated | Record ID before MFA completes, compare after MFA. | ID rotates when full auth completes; pending ID lacks full rights. |
| Step-up | Record ID before and after step-up. | Rotation/binding policy enforced; old ID gets no elevated rights. |
| Cookie injection via subdomain | Test same-named cookies and domain scope in staging. | Sensitive session cookie cannot be overwritten by untrusted subdomain per config. |
| URL rewriting | Test session ID in URL/path/query if supported. | Session identifiers from URLs rejected in secure configuration. |
| Logout | Save cookie before logout and replay it. | Server rejects revoked ID. |
| Multi-node | Log in via node A, send old ID to node B. | Node B also rejects old ID per shared state. |
| SSO login | Compare session before redirect and after callback. | Authenticated session uses a new ID. |
| Password/credential change | Use old session after security event. | Session handled per policy; revoked sessions lose access. |

### 16.2 Integration Test Example

Test pseudocode:

~~~text
anonymousCookie = GET /login -> capture SESSION_ID_1

loginResponse = POST /login
    Cookie: SESSION_ID_1
    credentials: valid

authenticatedCookie = capture cookie from loginResponse

assert authenticatedCookie.id != SESSION_ID_1

oldSessionResponse = GET /api/me
    Cookie: SESSION_ID_1

assert oldSessionResponse is not authenticated

newSessionResponse = GET /api/me
    Cookie: authenticatedCookie.id

assert newSessionResponse identifies the expected subject
~~~

This is pseudocode; real tests must use test accounts, the deployed framework/container, and verify the session store as well. Checking that two cookies differ is insufficient: verify the old ID can no longer access authenticated data.

### 16.3 Test Evidence to Retain

- Pre-login and post-login session IDs in test-only or masked/hashed form.
- Verification results showing old ID is no longer authenticated.
- Verification results showing new ID maps to the expected subject.
- Status after MFA/step-up.
- Logout and revocation results across all relevant nodes.
- Confirmation that logs contain no plaintext session IDs in production.

Never place real cookies or session IDs in tickets, reports, or screenshots.

## 17. Self-Check

**Question 1.** How does session fixation differ from session hijacking?

**Answer:** Fixation begins when an attacker knows or imposes a session ID before the victim logs in and the application keeps that ID after login. Hijacking is when an attacker obtains an ID from an already-authenticated session. The two can combine, but differ in timing and root cause.

**Question 2.** Why can random session IDs still suffer from fixation?

**Answer:** The attacker does not necessarily have to guess an ID. They may learn a valid anonymous ID generated by the server and trick the victim into using it. If the server retains the ID after login, randomness does not stop the attack.

**Question 3.** What is the core countermeasure after successful login?

**Answer:** Issue a new session ID via a secure mechanism and invalidate the old ID on the server. The authenticated session must only bind to the new ID.

**Question 4.** Does HttpOnly prevent session fixation?

**Answer:** No. HttpOnly restricts JavaScript from reading cookies, but does not ensure a pre-known ID is rotated after login. Session rotation and appropriate cookie defenses are needed.

**Question 5.** Why shouldn't session IDs be transmitted in URLs?

**Answer:** URLs can appear in browser history, access logs, proxy logs, referrers, and shared links. Attackers can extract or fix IDs from these places.

**Question 6.** When the password is correct but MFA is incomplete, what permissions should the session have?

**Answer:** Only minimal permissions required to complete MFA. Once the full policy passes, the server rotates the ID and creates the full authenticated session.

**Question 7.** Why shouldn't all attributes of an anonymous session be migrated to an authenticated session?

**Answer:** Some attributes may be controlled by the attacker or client. Transfer only necessary, validated data carrying no privileges or sensitive state.

**Question 8.** If the server sends a new cookie while still accepting the old cookie, is fixation prevented?

**Answer:** No. The attacker can still use the old cookie. The server must invalidate the old ID or ensure it no longer maps to an authenticated state.

**Question 9.** Why test across multiple nodes when the session store is distributed?

**Answer:** One node may have updated the ID while another still caches stale state. Verify the old ID is consistently rejected per system requirements.

**Question 10.** On logout, is deleting the browser cookie sufficient?

**Answer:** No. The server must revoke the session; cookies copied by an attacker can still be replayed if the session store keeps accepting them.

## Key Takeaways

**Session fixation** occurs when an attacker knows or forces a victim to use a session ID prior to login, and the application retains that same ID after authentication succeeds. The attacker can replay the known ID to use the victim's session. This is an issue of **session lifecycle and state transitions**, distinct from stealing an already-authenticated session.

The core defense is **rotating the session ID at trust boundaries**—especially after login and upon MFA completion—while invalidating the old ID on the server. Use a vetted framework/session manager, appropriate Secure/HttpOnly/SameSite and host-only cookies, avoid passing IDs in URLs, protect the session store, and revoke sessions on logout or incidents. Tests must prove both that the new ID works and that the old ID no longer holds authenticated privileges.
