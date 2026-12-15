# What Is a Session?

You log in to a learning portal, open the course catalog, and view your progress. Each action generates one or more HTTP requests, yet the application does not ask you to re-enter your password on every request. Instead, the application uses an access context maintained over time: a **session**.

In IAM, an authenticated session allows an application to continue recognizing the authentication context of the accessing party within specific time limits and policies. Sessions help balance user experience with controlling who is using the system, whether the authentication evidence is still suitable, and what permissions are allowed to apply.

A session does not only appear after login. An unauthenticated guest's shopping cart can also be bound to a session. Therefore, it is necessary to distinguish the general concept of a session from an **authenticated session**, which is a session carrying an authentication context that has been accepted by the system.

After this lesson, learners can describe how a session operates across multiple requests, distinguish a session from a cookie and a token, explain the session lifecycle, and identify the role of sessions in MFA, SSO, and authorization.

## 1. Why Do Applications Need Sessions?

HTTP is a stateless protocol: the protocol semantics do not inherently maintain a login state between messages. Applications can add state mechanisms on top of HTTP. [Source: RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)

Consider three requests:

```http
POST /login

GET /courses

GET /my-progress
```

If the second request only contains the path `/courses`, that path does not indicate who is calling. The application needs a mechanism to link the request to the context it previously established.

A common solution is:

1. The user completes the authentication steps required by the application.
2. The server establishes a session context and issues a secret or session-binding artifact to the client.
3. The client presents that artifact in subsequent requests.
4. The server validates it before using the session context.

NIST describes the continuity of an authenticated session as relying on a session secret issued upon authentication, which is presented directly or whose possession is proven via cryptographic mechanisms. [Source: NIST SP 800-63B-4 — Session Bindings](https://pages.nist.gov/800-63-4/sp800-63b.html#session-bindings)

### A Connection Is Not a Login Session

Keeping a TCP/TLS connection open does not by itself prove that requests belong to the same account. Conversely, a user can switch network connections while the application session continues if the binding mechanism and policy allow it.

IP address, User-Agent, or device name can serve as signals for risk evaluation. They should not be treated as a trustworthy authentication secret on their own: multiple users can share an IP address, and a device can switch networks while in use.

## 2. Concepts Easily Grouped Together as "Session"

| Concept | Meaning | Example |
| --- | --- | --- |
| Session | An interaction context maintained by an application across multiple requests | A session using a learning portal |
| Session state | Data describing that context | Subject, authentication time, expiration |
| Session ID | An identifier or reference value pointing to a session in a specific design | An opaque string used to look up a server-side record |
| Session secret | A secret used to bind the sender to a session | A secret cookie value in a bearer model |
| Cookie | A browser mechanism to store and send a value within a defined scope | A cookie containing a session ID |
| Token | An artifact issued for a specific purpose and verification rules | An API access token or a session-serving token |
| User ID | An account identifier | A learner's internal ID |

A session ID value can simultaneously be a bearer secret if anyone who knows it can present it to use the session. In that case, calling it an "ID" does not make it any less sensitive.

A cookie is not the entire session. It may simply contain a value used to look up server-side context. A cookie can also serve purposes unrelated to login, such as storing UI preferences.

A token is also not synonymous with a session. An API access token has its own purpose, audience, and expiration; it does not by itself prove the user is still sitting in front of the browser.

### A User ID Cannot Replace a Session Secret

Suppose a request sends:

```http
GET /my-progress
X-User-Id: learner-42
```

If the server simply trusts that header, a caller can replace `learner-42` with another identifier. Knowing an account's name does not prove authorization to use the account.

In an opaque session model, the client sends a hard-to-guess secret; the server uses it to locate and validate context managed by the server itself. Subject binding is performed from a verified source, not from arbitrary client claims.

## 3. How Does a Server-Side State-Based Session Work?

This is a common illustrative model, not the only architecture:

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Application
    participant S as Session Store
    B->>A: Complete authentication per policy
    A->>S: Create authenticated session context
    A-->>B: Set-Cookie containing new session secret
    B->>A: GET /my-progress with Cookie
    A->>S: Look up and validate session
    S-->>A: Subject, expiration, authentication state
    A->>A: Check permissions on requested resource
    A-->>B: Return authorized data
```

### 3.1. Server Creates Context After Authentication

A session record can be envisioned as follows. This is descriptive data, not a mandatory schema:

```text
session_ref: internal-session-reference
subject_ref: internal-learner-reference
tenant_ref: internal-tenant-reference
state: AUTHENTICATED
authentication_time: server-recorded-time
authentication_methods: policy-verified-methods
created_at: server-recorded-time
last_activity_at: server-recorded-time
overall_expires_at: server-controlled-expiration
revoked_at: null
security_version: 7
```

Not every application stores all of the fields above. The key is retaining enough context to determine which session is accessing, what evidence has been accepted, and what conditions invalidate the session.

Session state does not need to store plaintext passwords or TOTP seeds. Keeping long-term credentials in every session record expands the locations where secrets are stored unnecessarily for continued interaction.

### 3.2. Client Holds the Session-Binding Value

Illustrative response over HTTPS:

```http
Set-Cookie: __Host-session=<opaque-secret>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Afterward, the browser sends the matching cookie with requests within its scope:

```http
GET /my-progress HTTP/1.1
Cookie: __Host-session=<opaque-secret>
```

In this model, the client does not need to receive the entire record of permissions and authentication history. It holds a value for the server to correlate with the established context.

The attributes in the example have distinct meanings: `Secure` restricts sending the cookie over secure connections; `HttpOnly` prevents JavaScript from reading the cookie via cookie APIs; `SameSite` affects sending in cross-site contexts. The `__Host-` prefix imposes constraints on host and `Path` in supporting browsers. [Source: MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)

This illustrates the mechanism, not a complete configuration for every SSO flow or multi-domain deployment. `HttpOnly` also does not prevent a malicious script from performing actions within an open page; and `SameSite` does not replace all CSRF protections.

### 3.3. Every Request Must Be Evaluated

For a request accessing a protected resource, the application needs to determine at least:

- Is the session artifact accepted and correlated with a valid context?
- Is the session still within its lifetime, unrevoked, and within state limits?
- Is the account still permitted to access within the requested scope?
- Does the authentication evidence satisfy the current action?
- Does the subject have permission for the exact resource being requested?

Not all five questions necessarily produce a separate database query. However, if an answer is cached or encoded in a token, the system must know its update conditions and staleness limits.

## 4. Sessions Link Authentication to Authorization, Not Replace Authorization

**Authentication** verifies identity evidence. **Session management** maintains and validates the interaction context over time. **Authorization** decides which actions a subject is permitted to perform on which resources.

For example, a valid session identifies the caller as learner A. Learner A can view their own progress, but that does not allow them to change the path to view learner B's progress.

```text
Valid session
    → identifies subject A
    → requests to view B's progress
    → checks permissions on B's resource
    → denies if A is not permitted
```

RBAC may identify A as a learner or instructor. ABAC may evaluate tenant, course, class relationship, and access conditions. Checking only "logged in" is insufficient if the endpoint requires those conditions.

Permissions can also change while a session exists. If a role is revoked but the session retains a snapshot of permissions from login forever, the user may continue using stale permissions. How this is handled belongs to policy and cache design and cannot be inferred merely from the session ID still being valid.

The principle of least privilege also applies to session scope. A recovery session may be allowed to reset credentials but not read administrative data. A bootstrap session may be allowed to enroll MFA but not yet use business functions that require MFA.

## 5. Having a Session Does Not Mean Login Is Complete

An application may maintain multiple types of contexts:

| Context | Example Granted Capability | What Cannot Yet Be Inferred |
| --- | --- | --- |
| Anonymous | Keep shopping cart or language preference | User identity is known |
| Passed first step, awaiting MFA | Present next challenge | Full login policy has been satisfied |
| Authenticated | Access features within current permissions and authentication level | All sensitive actions are permitted |
| Step-up/recent authentication | Perform an action requiring fresh or stronger evidence | All privileges in all other sessions are also elevated |
| Limited recovery or enrollment | Complete an allowed credential change | Full operational session exists |

The state names above are illustrative model examples. What matters is that the backend enforces the scope, rather than merely hiding buttons in the UI.

An account having `mfa_enabled=true` also does not prove a specific session performed MFA. An account attribute describes capability or configuration; the session context must reflect the evidence of the actual authentication transaction.

If an anonymous session existed before login, the transition to an authenticated session must be controlled. OWASP recommends changing the session ID after any privilege level change, especially upon login, to prevent session fixation. [Source: OWASP — Renew the Session ID After Any Privilege Level Change](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#renew-the-session-id-after-any-privilege-level-change)

The point is not to allow a value known to or imposed by an attacker before authentication to continue representing privileges after authentication. Retaining safe data like UI language is different from keeping the same session-binding secret.

## 6. Lifecycle: Creation, Use, Reauthentication, and Termination

A session has a beginning and termination conditions. If there is only an ID that never expires, the design does not adequately control the access lifecycle.

| Phase | What Happens |
| --- | --- |
| Creation | System establishes context and session-binding artifact |
| Use | Request presents artifact; server validates before using context |
| Update | Certain state is updated per policy, such as last activity |
| Reauthentication | User provides evidence again when policy requires |
| Expiration | A time limit causes the session to no longer be accepted |
| Revocation | System actively invalidates the session before expiration |
| Logout | User requests ending the session within the supported scope |

### Two Common Clocks

NIST distinguishes between an overall session time limit and an inactivity limit. A session is terminated when an applicable limit expires; specific values depend on the assurance level and context. [Source: NIST — Reauthentication](https://pages.nist.gov/800-63-4/sp800-63b.html#reauthentication)

For example, a product chooses a 20-minute idle timeout and an 8-hour overall timeout. These are illustrative parameters, not default recommendations for every system.

```text
Minute 0:   authenticate, start session.
Minute 10:  activity recognized by policy occurs.
Minute 31:  next request is sent.
            21 minutes of inactivity → idle timeout has expired.
```

The cookie may still exist in the browser at minute 31. Still being able to send the cookie does not obligate the server to continue accepting the session.

If the user is continuously active, the overall limit may still require reauthentication. Merely "having requests pass through" should not be treated as extending indefinitely regardless of policy.

The application also needs to define which activities count. Background requests, polling, or resource loading do not always reflect that the user is still present. This is a design decision that must be explicit, especially for pages left open on shared machines.

### Cookie Expiration and Session Expiration Are Different

Cookie expiration controls storage/transmission capability in the browser. Session expiration and state control acceptance at the server or verifier. Both must work together, but neither can replace the other.

One should not rely solely on a JavaScript timer to end access. Users can modify the client or call APIs directly; the denial decision must be enforced on the resource-serving path.

### Logout and Revocation Need Scope

Deleting a cookie in one browser stops that browser from presenting the value as before. If a copy of the secret was captured elsewhere and is still accepted by the server, deleting the local cookie does not invalidate that copy.

Logging out of the current session, logging out of all devices, and ending an SSO session are requests with different scopes. The UI needs to accurately describe what the system executes.

## 7. Server-Side State and Token-Based State

A session does not have to be stored as an in-memory object on a single server. There are multiple ways to represent and implement it:

| Model | What Does the Client Typically Hold? | Where Are Decisions/Context Checked? |
| --- | --- | --- |
| Server-side session | An opaque value referencing the session | Session store and application logic |
| Signed artifact carrying information | A token containing integrity-protected fields | Verifier checks cryptography and policy; may add other state |
| Hybrid model | Session cookie, API tokens, or multiple artifacts with distinct roles | Multiple components coordinated by design |

A server-side model makes changing state at the storage location straightforward, but still has to handle store sharing, caching, and availability. A multi-node application should not assume every request will return to the exact node holding the session in RAM.

A token model can reduce state lookups for some requests, but does not automatically solve logout, permission revocation, and immediate policy changes. If early termination is needed, the system must have an enforcement mechanism or clearly describe how long the artifact remains accepted.

JWT is a format that can participate in a design, not proof that the entire system is stateless. The format name also does not dictate which APIs a token may be used for or what evidence it represents; the verifier must check according to the artifact's intended purpose.

NIST notes that access tokens and refresh tokens may remain valid after an authentication session has ended. Do not use the presence of an access token as standalone evidence that the user is still present. [Source: NIST — Access Tokens](https://pages.nist.gov/800-63-4/sp800-63b.html#access-tokens)

Therefore, asking "does the application use cookies or tokens?" is not enough to know the session design. One must also ask where context is held, where verification occurs, what the expiration is, and what the revocation mechanism is.

## 8. Connection to Java and HttpSession

In Jakarta Servlet, `HttpSession` provides a way to persist data across multiple requests and may span multiple connections. It is a container session mechanism, not an assertion that the user is authenticated. [Source: Jakarta Servlet — HttpSession](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpSession.html)

The following two values answer two different questions. The snippet assumes execution within the processing of an `HttpServletRequest` named `request`:

```java
import jakarta.servlet.http.HttpSession;
import java.security.Principal;

HttpSession currentSession = request.getSession(false);
Principal currentUser = request.getUserPrincipal();
```

`getSession(false)` retrieves an existing valid session or returns `null`, without requesting creation of a new one. `getUserPrincipal()` reflects the principal according to the authentication mechanism provided by the container/integration. [Source: Jakarta Servlet — HttpServletRequest](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpServletRequest.html)

| Result | Potentially Appropriate Interpretation |
| --- | --- |
| Has session, no principal | Anonymous state or unauthenticated flow exists |
| Has session and principal | Both contexts exist; authorization checks are still required |
| No session, has principal | May be using an authentication method that does not need HttpSession |
| Neither exists | Neither context is present in the current request |

A framework may manage the security context via its own mechanism. The snippet only illustrates the conceptual difference, not a complete login filter for every Java application.

### Creating a Session Is Not Authenticating a User

Calling `request.getSession()` can create a new session. If a condition is written like "if a session is obtained, allow access," the application could automatically create an anonymous session and treat it as logged in.

Similarly, storing `loggedIn=true` from client data does not create evidence. The framework or authentication component must establish the context from a verified process, while the application enforces authorization based on that trusted context.

`HttpSession.invalidate()` ends the corresponding container session. It does not automatically destroy all sessions of the same user in other browsers, standalone API tokens, or IdP sessions. Full termination requires separate coordinated functionality.

## 9. One User Can Have Multiple Sessions

A single person may use a laptop, phone, and tablet simultaneously. Each client may have a different session and authentication level. Having the same User ID does not mean the session secret, login time, and current access permissions of every session are identical.

Within the same browser profile, multiple tabs typically share matching cookies. Therefore, opening a new tab does not necessarily create a new login session. This sharing model also explains why logging out in one tab can affect another tab.

Closing a tab does not automatically send a reliable signal that the user has ended their interaction. Access termination should rely on logout and server-enforced limits, rather than depending entirely on a browser event.

### SSO Involves Multiple Related Contexts

For example, a user has a session at the IdP and a local session at the learning portal. The learning portal may redirect to the IdP to receive an authentication result and then establish its own session.

The local session expiring while the IdP session remains valid may lead to the user returning to the portal without typing a password again. That does not prove the old local session never expired; a new authentication flow may have used the still-valid IdP session.

Conversely, logging out of the portal does not automatically guarantee the IdP session has ended. This is why scope must be defined when saying "log out of the application" or "log out of the SSO system."

Workload identities using client credentials or certificates have their own access lifecycle. Not every API call by a service is a human browser session, though all require artifact and permission controls.

## 10. Risks Stemming from Maintaining Access Context

Sessions reduce the need to repeatedly enter credentials, but create an artifact that can be reused if stolen or mishandled.

| Risk | Foundational Understanding |
| --- | --- |
| Session hijacking | Another party obtains the session usage artifact and attempts impersonation |
| Session fixation | A value known/imposed before authentication continues carrying privileges after login |
| Overly long-lived sessions | Stale evidence continues to be used beyond intended limits |
| Stale permissions in session | Cached permission copy does not reflect current revocations or changes |
| Client-only logout | Copies of the artifact elsewhere may still be accepted |
| Context confusion | Using a recovery session or MFA-pending session as a full session |
| Exposure via system observability | Session secret appears in URLs, logs, traces, or support tools |

A session secret in a bearer model must be protected as a capability-bearing secret. MFA used at login does not automatically prevent another party from using a cookie captured afterward; that is part of why session management remains necessary when a system has MFA.

Do not place passwords, seeds, or full session secrets in logs for request tracking. Internal references or correlation IDs that cannot be used for access may be used instead, along with access controls on operational data.

For state-changing requests via browsers, both CSRF and cookie protection must be considered. The server receiving the right cookie does not always prove the user intentionally wanted to perform that action.

## 11. Synthesis Scenario and How to Verify Understanding

A learner opens the portal in two tabs and a mobile app. The two tabs share cookies within the browser profile; the phone has its own access context.

After completing authentication, the browser receives a new session artifact. The server uses it to identify the learner, yet still checks whether the learner is allowed to view the exact progress and materials requested.

When that person switches to a class management function requiring fresh evidence, the system requires step-up authentication for the appropriate context. The session on the phone does not automatically receive the same authentication level just because it belongs to the same account.

If an administrator revokes class management permission, subsequent requests must be handled according to the system's permission update guarantees. A still-valid cookie is not a reason to retain revoked privileges.

When selecting browser logout, the server ends the session within the declared scope. If the feature only logs out the current session, the phone may still keep its own session. If "log out of all devices" is chosen, the system must enforce that exact scope rather than only deleting cookies in the two tabs.

The scenarios below help evaluate a sound understanding of sessions:

| Scenario | What to Observe |
| --- | --- |
| Only creating an HttpSession before login | Does not automatically grant authenticated user permissions |
| Sending an arbitrary session ID or user ID | Is not automatically bound to the claimed account |
| Keeping cookie after server expires the session | Protected requests are still denied |
| Authenticated session requests another person's resource | Resource authorization is still enforced |
| Same user with two clients | Lifecycles and authentication levels may differ |
| Rotating session ID after authentication | Previous artifact does not continue representing the same privileges contrary to design |
| Account or permission is revoked | Access context is updated/denied per declared mechanism |
| Logging out of one SSO application | Distinguish local session from IdP session and other applications |

A complete session description must be able to answer: which subject does the context belong to, how does the client prove continuity, until when does the server or verifier accept it, and what events render the context no longer usable. Details such as cookies, session stores, or tokens all serve those questions.

## References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b.html#session-management)
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [Jakarta Servlet 6.1 — HttpSession](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpSession.html)
- [Jakarta Servlet 6.1 — HttpServletRequest](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpServletRequest.html)
