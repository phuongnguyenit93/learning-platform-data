# Session creation: creating and issuing browser sessions securely

## 1. What is a browser session?

A **browser session** is persistent state that allows an application to recognize that subsequent requests belong to the same user or the same authenticated interaction. HTTP is fundamentally stateless between requests; therefore, applications commonly use a **session identifier (session ID)** to link requests to a server-managed session record.

For example, after a user logs in successfully, the server generates a random session ID and sends it in a cookie:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

On the next request, the browser automatically sends the matching cookie:

~~~http
GET /account HTTP/1.1
Host: app.example.test
Cookie: __Host-session=RANDOM_OPAQUE_VALUE
~~~

The server looks up the session ID in the session store, verifies that the session is still valid, retrieves the corresponding identity and permissions, and processes the request. The cookie typically carries only a **secret identifier** and should not directly carry passwords or full user profiles.

This lesson belongs to the **Browser Sessions** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. It focuses on when sessions are created, generating session IDs, storing server-side state, issuing cookies to the browser, rotating sessions after authentication, and managing the session lifecycle. These steps form the foundation for cookie protection, session fixation prevention, CSRF defense, session hijacking prevention, and web application access control.

### Learning objectives

After this lesson, learners will be able to:

1. Describe the browser session creation lifecycle from an anonymous request to successful login.
2. Explain the role of a random, unpredictable session ID containing no identifying information.
3. Distinguish a browser session cookie from a server-stored session record.
4. Design session ID creation and rotation steps to prevent session fixation.
5. Select appropriate cookie attributes such as `Secure`, `HttpOnly`, `SameSite`, and the `__Host-` prefix.
6. Define idle lifetimes, absolute lifetimes, revocation, and server-side logout.
7. Relate session creation to CSRF, XSS, CORS, HTTPS, and authorization.
8. Verify behavior through DevTools, Network, and server logs in a test environment.

## 2. When is a session created?

An application does not necessarily have to create an authenticated session as soon as a browser opens a page. When a session is created depends on functionality and architecture.

Common scenarios:

| Scenario | Create a session? | Purpose |
| --- | --- | --- |
| User only reads public pages | Not necessarily | No per-visitor state is needed. |
| User starts a shopping cart or multi-step flow | An anonymous session may be created | Stores temporary state without an authenticated identity. |
| User logs in successfully | **Must create or rotate to an authenticated session** | Binds the session to a verified identity. |
| User completes MFA or step-up authentication | Typically rotate or upgrade the session in a controlled way | Records the new authentication level and authentication timestamp. |
| User changes password, role, or sensitive permissions | May rotate and/or revoke other sessions | Reduces the risk of old sessions retaining overly broad privileges. |
| User logs out | Revoke the session on the server and delete the cookie in the browser | Ends the current session. |

An anonymous session can be useful for a pre-login shopping cart or CSRF token. However, when transitioning to an authenticated state, you should not simply keep the anonymous ID if an attacker could already know it. The server should generate a new session ID and carry over only validated state that needs to be preserved into the new session.

### 2.1. Overall flow

~~~mermaid
flowchart TD
    A["Browser sends request"] --> B{"Valid session exists?"}
    B -->| "No" | C["Create anonymous state if needed"]
    B -->| "Yes" | D["Look up and validate session"]
    C --> E["Display page / login"]
    E --> F["User submits credentials"]
    F --> G["Server verifies password / MFA / policy"]
    G -->| "Failure" | H["Reject, rate-limit retries, log event"]
    G -->| "Success" | I["Generate new session ID"]
    I --> J["Store server-side session record"]
    J --> K["Set-Cookie with secure attributes"]
    K --> L["Browser sends cookie on next request"]
    L --> D
~~~

Decision point: **the server verifies identity before issuing an authenticated session**. Having a cookie in the browser or a client-supplied value does not by itself prove the user is logged in.

## 3. Two components: session ID and session record

A common design separates a session into two parts.

### 3.1. Session ID in the browser

A session ID is a **bearer secret**: anyone holding a valid value can be treated by the server as holding the session, unless additional bindings or checks are enforced. Therefore, it must:

- Be generated by a cryptographically secure pseudorandom number generator (CSPRNG).
- Have high enough entropy to be practically unguessable.
- Contain no readable username, email, role, user ID, or sensitive data.
- Never be reused across logins or after privilege elevation.
- Never appear in URLs, logs, analytics, or error messages.
- Be transmitted over HTTPS and stored in a cookie with appropriate attributes.

A common implementation generates 32 random bytes (256 bits) and encodes them with `base64url`:

~~~js
import { randomBytes } from "node:crypto";

const sessionId = randomBytes(32).toString("base64url");
~~~

This is a Node.js example. Use the platform's CSPRNG; do not use `Math.random()`, timestamps, counters, homegrown UUIDs, or hashes of username/password as session IDs.

### 3.2. Session record on the server

The server stores a record associated with the session ID, for example:

~~~json
{
  "userId": "user-482",
  "createdAt": "2026-11-22T05:00:00Z",
  "lastSeenAt": "2026-11-22T05:10:00Z",
  "expiresAt": "2026-11-22T13:00:00Z",
  "authLevel": "password+mfa",
  "csrfToken": "server-generated-random-value",
  "revoked": false
}
~~~

This is illustrative data, not a mandatory schema. Depending on the system, the record can be stored in Redis, a database, a session service, or controlled server memory.

The server can store only a **hash of the session ID** instead of the raw value, similar to how bearer secrets are protected in data stores. When receiving a cookie, the server hashes the received ID and looks up the matching record. This reduces impact if the session store is read without authorization; however, the session ID must still be protected in transit, logs, and runtime.

Do not store raw passwords, unnecessary access tokens, or sensitive data unrelated to session validation inside the record.

### 3.3. Why not put the entire session inside the cookie?

If a cookie directly holds data such as:

~~~text
user=alice&role=admin&expires=...
~~~

a user can tamper with the value unless the data is protected with proper cryptographic mechanisms. Even when a cookie is signed or encrypted, the application still needs key management, expiry, revocation, rotation, and replay controls.

With an **opaque server-side session**, the browser holds only a random ID; permissions and state are looked up by the server. This makes immediate revocation and permission updates straightforward, at the cost of requiring an available session store and synchronization across instances.

Some systems use self-contained tokens (e.g., JWTs) instead of server-looked-up session IDs. That is a different model with its own trade-offs around revocation, rotation, and state control; not every token should be labeled a server-side browser session.

## 4. Generating secure session IDs

### 4.1. Entropy and predictability

A session ID must be random enough that guessing attempts are infeasible. A practical choice is at least 128 bits of entropy from a CSPRNG; 256 bits is typically simple and offers a wide safety margin.

If an ID consists of 32 random bytes, it has 256 bits of entropy before encoding. `base64url` only changes the representation; it adds no entropy.

Do not invent formats such as:

~~~text
session-<userId>-<timestamp>-<counter>
~~~

The components are predictable, can leak identity, or create a small guessing space. Hashing a predictable string does not make it random either.

### 4.2. Every session must have a unique ID

Never reuse a session ID:

- Between two users.
- Across separate logins of the same user.
- Between anonymous and authenticated sessions.
- Before and after completing MFA.
- Before and after significant privilege changes.

When rotating, generate a fresh ID from a CSPRNG. Do not derive the new ID from the old ID by appending a timestamp or incrementing a counter.

### 4.3. Do not place session IDs in URLs

Avoid:

~~~text
https://app.example.test/account?session=SECRET
https://app.example.test/#session=SECRET
~~~

Session IDs in URLs can be saved in browser history, bookmarks, logs, analytics, screenshots, or shared links. Although fragments are not sent in the initial HTTP request-target, JavaScript on the page can still read and forward them.

Use cookies with appropriate attributes for browser sessions. Do not use query parameters or fragments as a cookie substitute for session secrets.

## 5. Creating a session after successful authentication

A server-side login workflow typically includes:

1. Receive credentials over HTTPS.
2. Validate input structure and apply appropriate rate limiting/lockout.
3. Verify the password against the stored password hash; if MFA is enabled, verify additional factors per policy.
4. Check account status, re-authentication requirements, and relevant policies.
5. **Destroy or invalidate any pre-login session ID**, if one exists.
6. Generate a new session ID using a CSPRNG.
7. Create a session record bound to the user ID, auth level, creation/expiration timestamps, and revocation state.
8. Send the session cookie via `Set-Cookie` with secure attributes.
9. Return a response that does not cache sensitive data and transition the user to the appropriate page.

Response example:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Pragma: no-cache
Content-Type: application/json
~~~

Do not return the session ID in a JSON body alongside the cookie unless the frontend has an explicit requirement and the threat model has been evaluated. Having multiple copies of a bearer secret increases the leak surface.

### 5.1. Pseudocode pattern

~~~js
async function login(request, response) {
  const credentials = validateLoginInput(request.body);

  const user = await users.findByEmail(credentials.email);
  const passwordValid = user
    ? await verifyPassword(credentials.password, user.passwordHash)
    : false;

  if (!user || !passwordValid || user.disabled) {
    await recordFailedLogin(credentials.email);
    throw unauthorized();
  }

  if (user.requiresMfa) {
    return beginMfaChallenge(user);
  }

  // Invalidate anonymous/pre-auth session if present.
  await revokeSessionFromRequest(request);

  const sessionId = randomBytes(32).toString("base64url");
  const now = new Date();

  await sessionStore.create({
    idHash: hashSessionId(sessionId),
    userId: user.id,
    createdAt: now,
    lastSeenAt: now,
    expiresAt: addHours(now, 8),
    authLevel: "password",
    revoked: false
  });

  response.setHeader(
    "Set-Cookie",
    "__Host-session=" + sessionId +
      "; Path=/; Secure; HttpOnly; SameSite=Lax"
  );
  response.setHeader("Cache-Control", "no-store");
  response.status(200).json({ authenticated: true });
}
~~~

This is illustrative pseudocode; production code requires error handling, atomic transactions, MFA, CSRF protection, proper library cookie serialization, and lifecycle management. `hashSessionId` should be a hash suitable for lookup design; never use it in place of a CSPRNG when generating IDs.

### 5.2. MFA and session creation

If the application requires MFA, **do not grant a full-privilege session** after only a correct password. A short-lived pre-authentication state with restricted permissions limited strictly to the MFA step can be created instead. Once MFA succeeds:

- Rotate to a new session ID.
- Record the auth level and MFA timestamp.
- Destroy the pre-auth session.
- Grant only verified permissions.
- Enforce a short timeout and attempt limit on the challenge.

If the application allows a temporary session during MFA, every endpoint must distinguish `pre-auth` state from `authenticated` state; never rely merely on cookie existence.

## 6. Session fixation and why IDs must rotate

**Session fixation** occurs when an attacker causes a victim to use a session ID that the attacker already knows or controls before the victim logs in. If the application keeps that same ID after login, the attacker can reuse it to access the authenticated session.

Flawed flow:

~~~mermaid
sequenceDiagram
    participant A as Attacker
    participant V as Victim
    participant S as Server

    A->>S: Create anonymous session, obtain ID = X
    A->>V: Make victim use URL/cookie with ID X
    V->>S: Log in with session ID X
    S-->>V: Keep ID X and bind user to session
    A->>S: Resend ID X
    S-->>A: Can access authenticated session
~~~

Defense:

~~~mermaid
sequenceDiagram
    participant V as Victim
    participant S as Server

    V->>S: Log in with old session ID X
    S->>S: Verify credentials / MFA
    S->>S: Revoke X, generate new session ID Y
    S-->>V: Set-Cookie session=Y
    V->>S: Next request with Y
    S-->>V: Identify valid new session
~~~

Key principles:

- Rotate the session ID after successful login.
- Rotate upon privilege elevation or completing step-up authentication.
- Invalidate the old ID so it can no longer access the session.
- Never allow the client to choose its own session ID.
- Do not rotate only the browser cookie while leaving the old session record active on the server.

## 7. Issuing session cookies with the right scope

Session IDs are commonly sent in cookies. For an HTTPS application requiring sessions on a single host, an appropriate pattern is typically:

~~~http
Set-Cookie: __Host-session=OPAQUE_RANDOM_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

| Attribute | Meaning for sessions |
| --- | --- |
| `__Host-` | Browsers supporting the prefix enforce `Secure`, `Path=/`, and no `Domain`; helps bind the cookie to the host. |
| `Secure` | Sends the cookie only over secure connections per browser rules. |
| `HttpOnly` | Prevents JavaScript from reading the cookie via `document.cookie`. |
| `Path=/` | Cookie matches request paths on the host. |
| No `Domain` | Host-only cookie; does not automatically expand to subdomains. |
| `SameSite=Lax` | Reduces cookie transmission in many cross-site contexts while still supporting some top-level navigations. |

### 7.1. Secure

`Secure` instructs the browser to send the cookie only over secure connections per cookie rules. Never use sensitive session cookies over plain HTTP in production. Configure TLS and HSTS appropriately; `Secure` does not encrypt data in server storage and does not stop XSS.

### 7.2. HttpOnly

`HttpOnly` prevents JavaScript from accessing the session cookie through APIs like `document.cookie`. It reduces the risk of scripts directly stealing the cookie, though XSS can still call APIs in the user's session because the browser automatically attaches matching cookies.

### 7.3. SameSite

- `Strict`: restricts cookies more tightly in same-site contexts, which can affect links from external sites and SSO.
- `Lax`: typically a balanced choice for standard web session cookies; certain top-level cross-site navigations using safe methods still send the cookie.
- `None`: permits cookies in cross-site contexts if browser policies allow, and must be paired with `Secure` in modern browsers.

Same-site is not the same as same-origin. Two subdomains can be cross-origin yet same-site. Therefore, `SameSite` helps reduce CSRF but does not replace tokens or backend checks across all architectures.

### 7.4. Domain and Path

For session cookies, avoid `Domain=example.test` unless cross-subdomain sharing is truly required. Host-only cookies narrow the scope of hosts receiving the cookie. `Path=/` is usually needed for the session to work across the entire application; `Path` does not establish a JavaScript or authorization boundary.

Cookies are not isolated by port. Two applications on the same host on different ports can touch the same cookie if other cookie conditions match, even though they are distinct origins under SOP.

## 8. Session lifetime: idle timeout and absolute timeout

Sessions should not live indefinitely. The server typically enforces at least two limits:

- **Idle timeout:** maximum duration without valid activity before the session expires.
- **Absolute lifetime:** maximum duration since the session was created or authenticated, regardless of continuous activity.

Example:

~~~text
createdAt       = 09:00
lastSeenAt      = 10:15
idleTimeout     = 30 minutes
absoluteExpiry  = 17:00

If there is no valid activity after 10:15,
the session expires due to idle timeout around 10:45.
With steady activity, the session still expires no later than 17:00.
~~~

Durations must reflect application sensitivity, organizational policy, and user experience. Banking portals or administrative dashboards may require shorter lifetimes than ordinary content apps.

### 8.1. Browser cookie expiry is not server session expiry

A cookie may be a session cookie (no `Expires`/`Max-Age`) or a persistent cookie. However, closing the browser window does not guarantee the server destroyed the session; browsers can restore sessions or retain cookies depending on settings.

Conversely, a cookie can remain in the browser after the server session has expired or been revoked. When a request arrives, the server must inspect the record and reject any session that is no longer valid.

Thus there are two independent clocks:

1. Whether the cookie is still stored and sent by the browser.
2. Whether the server still accepts that session ID.

Server-side expiry and revocation are the authoritative basis for deciding whether a session is valid.

### 8.2. Controlled idle timeout extension

Every request does not need to update `lastSeenAt` with overly frequent database writes. Updates can be throttled by a threshold, while avoiding race conditions that extend an already expired session or bypass absolute expiry.

For sensitive actions, check recent authentication time (re-authentication age) rather than relying solely on an active session. For example, changing an email, changing a password, creating an API key, or deleting an account may require re-entering a password or MFA.

## 9. Session rotation and privilege changes

Rotating the session ID is not only needed after login. Consider rotating when:

- The user completes MFA or step-up authentication.
- The user transitions from a standard role to a privileged role.
- The account changes its password or critical authentication credentials.
- The server detects signs of session exposure or elevated risk.
- The user performs a security action requiring a fresh session.

When rotating:

1. Generate a new ID with a CSPRNG.
2. Create or update the new session record in a safe transaction.
3. Carry over valid state to the new record if needed.
4. Invalidate the old ID per policy.
5. Send `Set-Cookie` with the new ID.
6. Ensure concurrent requests cannot reactivate the old session.

### 9.1. Handling concurrent requests

A browser can send multiple requests simultaneously while a session is rotating. If an older in-flight request arrives late, the server must not accidentally recreate or extend the revoked session.

You can use a session version/generation, revoked status, transactions, or a clearly designed short-lived transition window. Never keep old sessions active indefinitely just to avoid UI errors.

In multi-instance applications, rotation and revocation must be consistent across a shared session store or via a reliable synchronization mechanism.

## 10. Logout and session revocation

Logout is more than deleting a cookie in the browser. The server must invalidate the session record:

~~~text
1. Receive a valid logout request.
2. Identify the current session.
3. Mark the session revoked or delete the record.
4. Send Set-Cookie with matching name/scope and Max-Age=0.
5. Return a non-cacheable response.
~~~

Example:

~~~http
HTTP/1.1 204 No Content
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

If only the cookie is deleted, a stolen copy of the session ID can still be used until the server expires it. Server-side revocation makes the session ID unacceptable.

To delete the cookie properly, the name and `Path`/`Domain` scope must match the original cookie. The `__Host-` prefix requires no `Domain` and `Path=/`.

### 10.1. Logging out of all devices

A security management page can let users view and revoke other sessions. The server can store sessions by user ID, device, or login time, then:

- Revoke a specific session.
- Revoke all sessions except the current one.
- Revoke all sessions upon password change or compromise detection.
- Revoke associated refresh tokens if the architecture uses separate tokens.

Do not treat device names or User-Agent strings as authentication evidence; they are metadata to assist display and investigation.

## 11. CSRF and session creation

Session cookies are typically sent automatically by the browser per cookie policy. This creates CSRF risk if the server relies on cookies without verifying request intent/origin appropriately.

Some sensitive endpoints:

- Login (login CSRF).
- Changing email or password.
- Changing a shipping address.
- Creating transactions or placing orders.
- Linking accounts or enabling/disabling MFA.

### 11.1. Login CSRF

CSRF does not only occur after a user is logged in. An external site can try to force the browser to log into an attacker-controlled account, causing the victim to unknowingly use that account and enter personal data in the wrong place.

Defenses for login flows can include:

- CSRF tokens or an appropriate anti-login-CSRF mechanism.
- Policy-based `Origin`/`Referer` and Fetch Metadata checks where appropriate.
- Never automatically accepting credentials or state controlled by an external site.
- Rotating the session after successful login.
- Clear account-confirmation design, especially when linking identities.

### 11.2. A session ID is not a CSRF token

A session ID proves the browser is presenting a bearer secret for the server to look up the session. A CSRF token is a separate mechanism proving the request originated from an intended application flow within an appropriate threat model.

Do not use the session ID itself as a DOM-readable CSRF token. CSRF tokens should be bound to the session or implemented using a proven pattern; the server must verify them before executing state-changing actions.

`SameSite` is a risk-reduction layer, not a complete replacement for CSRF defense, especially when same-site subdomains, legacy integrations, or complex flows exist.

## 12. XSS and session hijacking risk

If a session cookie lacks `HttpOnly`, XSS can directly read the cookie via `document.cookie` under matching conditions. If `HttpOnly` is set, malicious scripts can still issue requests in the user's session, read data accessible to the page, and manipulate the UI.

Measures:

- Use `HttpOnly` for session cookies when JavaScript does not need to read them.
- Render data with safe DOM APIs; avoid untrusted HTML sinks.
- Apply CSP with nonces/hashes and minimal script sources.
- Consider Trusted Types for DOM injection sinks in supporting browsers.
- Restrict third-party scripts and use sandboxed iframes for less-trusted widgets.
- Keep session scope narrow, expiry appropriate, and revocation available.
- Enforce backend authorization for every operation; never trust the frontend.

`HttpOnly` mitigates one cookie-theft vector; **it does not stop XSS from acting on the user's behalf**. Reduce XSS surface and limit session privileges.

## 13. CORS and browser sessions

If the frontend and API have different origins, the browser may need to send cross-origin cookies using:

~~~js
const response = await fetch("https://api.example.test/profile", {
  credentials: "include"
});
~~~

For JavaScript to read a credentialed response, the API must configure a specific origin and allow credentials:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Never use wildcard `Access-Control-Allow-Origin: *` on credentialed responses. Cookies remain subject to `Domain`/host, `Path`, `Secure`, `SameSite`, and browser third-party cookie policies.

CORS only controls JavaScript's permission to read cross-origin responses. It does not authenticate users, replace authorization, or automatically prevent CSRF.

## 14. Session stores in multi-instance systems

Production applications often run across multiple server instances:

~~~mermaid
flowchart LR
    B["Browser<br/>session cookie"] --> LB["Load balancer"]
    LB --> A["App instance A"]
    LB --> C["App instance B"]
    A --> R["Shared session store"]
    C --> R
    R --> DB["Session records"]
~~~

If sessions are stored only in instance A's memory, the next request routed to instance B will not find the session. Options include:

| Design | Advantages | Risks / trade-offs |
| --- | --- | --- |
| Single-instance in-memory session | Simple for local/dev | Sessions lost on restart; not shared across instances. |
| Sticky sessions | Reduces immediate need for sharing | Depends on load balancer; failover and scaling are complex. |
| Shared store such as Redis/database | Instances can look up the same session | Requires protection, availability, low latency, and consistency handling. |
| Stateless token | Avoids traditional per-request record lookup | Hard to revoke immediately; requires expiry, key rotation, replay, and claims management. |

For server-side sessions, a shared store typically makes revocation and rotation consistent. The session store contains sensitive data: restrict network access, credentials, read/write permissions, encryption at rest where appropriate, backups, and audits. Never log raw session IDs.

### 14.1. Atomicity during creation and rotation

Session creation may involve multiple steps: creating a record, revoking an old ID, updating user state, and sending `Set-Cookie`. Define ordering and transaction/idempotency mechanisms to avoid:

- A new cookie being sent while the record was not saved.
- A new record existing while the browser never received the cookie.
- The old ID remaining valid after rotation.
- Two concurrent requests creating two unintended sessions.
- Login retries creating extra sessions outside policy.

Exact design depends on the store and framework. Favor atomic operations or clearly recoverable workflows; never let network errors revive old sessions.

## 15. Protecting session metadata and logging

Logs should aid investigation without becoming a store of bearer secrets.

Do not log:

- Raw session cookie values or raw session IDs.
- Passwords, OTPs, recovery codes, CSRF tokens, or bearer tokens.
- Full `Cookie` request headers.
- URLs containing secrets in queries/fragments if the application accidentally uses them.

Safe to log:

- A separate correlation identifier that is not a session secret.
- Internal user ID after authentication, per data-protection policy.
- Creation, rotation, and revocation timestamps and reasons.
- Auth level (password, MFA, step-up) without logging OTPs.
- Login success/failure outcomes and relevant security signals.
- Device/UA metadata as needed, without treating them as authentication factors.

If events must be linked to a session without exposing the ID, use a keyed one-way fingerprint/hash strictly for audit and rotation tracking. Never reuse that hash as a credential.

## 16. Lab A — Observing session creation in DevTools

Perform this in a local/staging application you control, using test accounts and never recording real credentials.

1. Open DevTools → **Network** and enable **Preserve log**.
2. Visit the login page.
3. Log in successfully using a test account.
4. Select the login endpoint response and inspect **Response Headers**.
5. Find `Set-Cookie` and note its attributes: `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, or prefixes.
6. Open **Application/Storage → Cookies** to verify the browser stored the cookie.
7. Load the account page or call an authenticated endpoint; inspect the request's `Cookie` header.
8. In the Network tab, verify that the session ID does not appear in URLs or query strings.

**Conclusion to demonstrate:** The server issues the cookie after authentication; the browser stores and sends it per scope; the server still has to look up the session record.

## 17. Lab B — Verifying session rotation after login

In a test environment, observe cookies before and after login:

1. Visit the site before logging in; if the app creates an anonymous session, note the existence of the demo ID in DevTools (do not copy real secrets into reports).
2. Log in successfully.
3. Observe the new `Set-Cookie` response.
4. Compare the values locally in a safe way without putting them into logs.
5. Attempt to use the old session ID in a test environment after the server revoked it; the request must be rejected or require re-authentication.

**Conclusion to demonstrate:** A pre-authentication session ID does not remain a valid credential after login. If the application does not create a new session, evaluate the session fixation risk.

## 18. Lab C — Testing HttpOnly, Secure, and SameSite

With a test cookie:

~~~http
Set-Cookie: __Host-session=demo-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Verify:

- `document.cookie` does not display the `HttpOnly` cookie.
- Matching requests still carry the cookie in Network.
- `Secure` cookies are sent only under the browser's secure-transport rules; `localhost` may have development exceptions.
- Try navigating from another test site and observe `SameSite`, without sending requests that modify real data.
- Check whether the cookie has a `Domain`; the `__Host-` prefix requires no `Domain`, `Path=/`, and `Secure` in supporting browsers.

Record the browser, version, scheme, and top-level site because cookie policies can differ by environment.

## 19. Lab D — Logout and server-side revocation

In a test application:

1. Log in and confirm the account endpoint works.
2. Perform logout.
3. Check the cookie-deletion response with the matching `Path`/`Domain` and `Max-Age=0` or a past `Expires`.
4. Replay the old test cookie in an environment you control.
5. Verify the backend rejects the old session because the record is revoked or expired, even when the client manually resends the cookie.

**Conclusion to demonstrate:** Deleting the cookie on the browser is insufficient; server-side revocation is what invalidates the session ID.

## 20. Session creation review checklist

- [ ] Create an authenticated session only after the server verifies credentials and required MFA/policy steps.
- [ ] Use a CSPRNG to generate high-entropy session IDs; never use timestamps, counters, or user data.
- [ ] Session ID is an opaque bearer secret, contains no role/user profile, and never appears in URLs.
- [ ] Server stores a session record with user, `createdAt`, `lastSeenAt`, expiry, auth level, and revocation status.
- [ ] Consider storing a hash of the session ID in the session store to reduce impact if the store is read without authorization.
- [ ] Rotate the ID after login, MFA, step-up, or major privilege changes.
- [ ] Revoke the old ID; prevent session fixation and replay.
- [ ] Use the narrowest required cookie scope; consider `__Host-`, `Secure`, `HttpOnly`, `SameSite`, and `Path=/`.
- [ ] Do not assume cookies are isolated by port or that `Path` acts as a sandbox.
- [ ] Enforce idle timeout and absolute timeout based on sensitivity.
- [ ] Check server-side expiry/revocation independently of whether the cookie remains in the browser.
- [ ] Logout must revoke server-side and delete the cookie with matching scope.
- [ ] Provide a mechanism to revoke other sessions on password change or compromise detection if required by the business.
- [ ] Use CSRF tokens / request-origin checks for state-changing operations.
- [ ] Defend against XSS; `HttpOnly` does not stop malicious scripts from acting within the session.
- [ ] Credentialed CORS only for specific trusted origins; backend still enforces authentication and authorization.
- [ ] Session store has access control, availability, consistency, and secure logging.
- [ ] Never log session IDs, cookies, OTPs, or secret tokens.

## 21. Common misconceptions

| Claim | Assessment | Explanation |
| --- | --- | --- |
| "The browser creates a secure session automatically via cookies." | **False** | The server must generate IDs, store records, and verify them. |
| "A session ID can be a user ID plus timestamp." | **False** | Predictable and leaks information. |
| "Just swap the cookie after login without revoking the old ID." | **False** | The old ID may still remain valid on the server. |
| "When the cookie expires, the server session expires automatically." | **False** | Cookie expiry and server session expiry are independent. |
| "Closing the browser always destroys the session." | **False** | Browsers can restore sessions; the server must still manage expiry. |
| "`HttpOnly` stops all XSS impact." | **False** | XSS can still call APIs within the session. |
| "`SameSite` replaces CSRF tokens in all cases." | **False** | Must consider site context, subdomains, and endpoints. |
| "Session cookies should be placed in URLs to avoid CORS." | **False** | URLs leak easily via history, logs, referrer, and analytics. |
| "CORS success proves the user is authorized." | **False** | CORS is a response-reading policy; authorization belongs to the server. |
| "Local in-memory session storage works for multiple instances." | **False** | Other instances will not find the record; shared storage or another design is needed. |
| "Logout only needs to clear the cookie." | **False** | The session must be revoked server-side so the old ID can no longer be used. |
| "Session rotation is only needed at login." | **Insufficient** | Must also evaluate MFA, step-up, and privilege changes. |

## 22. Summary

Session creation is the process by which the server generates an unpredictable session identifier, binds it to verified state, and issues it to the browser through an appropriate storage mechanism. A secure design does not stop at sending `Set-Cookie`: it must manage the **ID, session record, rotation, expiry, revocation, cookie scope, and per-request authorization**.

Three core principles:

1. **Generate fresh, random IDs:** use a CSPRNG, high entropy, and opaque values; rotate after login and privilege elevation, and revoke old IDs to prevent session fixation.
2. **Issue cookies with the right scope:** prefer host-only when appropriate, `Secure`, `HttpOnly`, `SameSite`, and the `__Host-` prefix; never put session secrets in URLs.
3. **Manage sessions on the server:** verify expiry, auth level, revocation, CSRF, and authorization for every sensitive action; a surviving cookie does not mean a session is still valid.

When reviewing a login flow, ask: **where is the session ID generated, when is it issued, how is the record stored and revoked, is the old ID still valid, in what contexts is the cookie sent, and what does the backend verify before each action?** Answering these questions clearly yields browser sessions with a controlled lifecycle instead of issuing a cookie and hoping the browser protects the application.
