# Session Identifier

A **session identifier**, commonly written as **session ID**, is a value that helps an application associate a request with an established session. In a server-stored session model, the browser holds the session ID while the server holds the corresponding record: the subject, authentication state, timestamps, and conditions for using the session.

In a typical bearer mechanism, anyone possessing a valid session ID can send it to use the session. Therefore, despite being called an "identifier," this value must be protected like an access secret, unlike a user ID that can be displayed publicly.

In IAM, a session ID helps maintain user recognition after login, but does not by itself prove that every request is permitted. The server still needs to check account status, authentication level, tenant, and resource permissions. This lesson focuses on opaque session IDs looked up by the server; structured token types are distinguished to avoid conceptual misuse.

## 1. How Does a Session ID Differ from Other Identifiers?

| Value | What Does It Identify? | Can It Be Used Alone to Access a Session? |
|---|---|---|
| User ID | A user or subject within the system scope | Should not; it is not an authentication secret |
| Bearer-style session ID | A session managed by the server | Yes, if the session is still valid and policy accepts it |
| Request ID | A request for correlating logs or traces | No |
| Session reference code in management UI | A session record to select for viewing or revocation | No, if designed separately from the access secret |
| Access token | Access evidence per a token issuance mechanism | Depends on token type and policy, not inherently a session ID |

A single user can have multiple sessions: a laptop browser, a phone browser, and a separate administrative session. Do not use `userId` as a session ID, because doing so is both predictable and unable to separate the lifecycle of each session.

The cookie name is also not the session value. In `session=abc...`, `session` is the name while `abc...` is the value that needs protection. Renaming the cookie does not compensate for a predictable value or one that gets logged.

A JWT may contain a token identifier such as `jti`; RFC 7519 defines this as the JWT's identifier, not as an application session or session revocation mechanism by itself. A token must also be fully verified rather than merely extracting an ID field from its payload. [RFC 7519, Section 4.1.7](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.7)

## 2. How a Session ID Connects HTTP Requests

HTTP does not inherently know that two requests belong to the same login. Cookies are a state exchange mechanism between server and browser: the server sends `Set-Cookie`, and the browser stores and sends back the cookie in requests matching its scope. [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html)

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as IAM Application
    participant S as Session Store
    B->>A: Complete authentication per policy
    A->>A: Generate new session ID
    A->>S: Save session record and lookup data
    A-->>B: Set-Cookie containing session ID
    B->>A: Subsequent request with Cookie
    A->>S: Look up and validate session
    S-->>A: Subject and session state
    A->>A: Check permissions on resource
    A-->>B: Return authorized result
```

In this model, the session ID is an opaque reference key to the client. The browser does not need to read roles, MFA level, or account information from the ID string itself.

Example server-side record:

```text
sessionLookupKey
publicSessionReference
subjectId
tenantContext
authenticationState
authenticatedAt
mfaVerifiedAt if applicable
createdAt
lastActivityAt
absoluteExpiresAt
revokedAt if applicable
securityEpoch if used by design
```

These fields are an illustrative model. When using a framework, it is necessary to understand which data is managed by the framework and which belongs to application policy. Do not build a parallel mechanism merely because an example has different field names.

## 3. Unpredictability Matters More Than Looking Complex

A good session ID needs to be generated from a cryptographic random source, have a sufficiently large space, and not leak information useful for guessing. OWASP recommends preferring the framework's mechanism; if generating IDs yourself, use a CSPRNG with at least 128 bits and ensure IDs are not reused. [OWASP — Session ID Properties](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#session-id-properties)

The following values are unsuitable as session secrets:

```text
user-10025
username + timestamp
incrementing counter
Base64(email + login time)
hash of a predictable input
```

Base64 only changes the representation. Hashing an incrementing number with SHA-256 produces a long string but adds no entropy to the input. Someone who knows the pattern can still compute the corresponding candidates.

**Entropy** here reflects the unpredictability of the random portion. If the string has a fixed prefix or server routing portion, that portion does not count as independent secret bits. The visible length of a string and the actual amount of randomness are two different things.

A simple estimation model: if IDs are uniformly distributed in a space of `2^b`, there are `N` valid sessions, and an attacker makes `q` independent guesses, the probability of hitting at least one session when still very small is approximately:

```text
P(hit) ≈ q × N / 2^b
```

This formula only helps understand the relationship between bit count, session count, and trial count. It does not describe cookie theft: once the exact value is known, the attacker does not need to guess across that space.

The possibility of ID collision when generating many sessions is a separate issue from guessing correctly. The store should have constraints or creation operations that do not overwrite existing records. If a collision occurs, generate another value; do not replace the subject of the old session with the newly logged-in user.

## 4. Java Example: Generating an Opaque Random Value

The snippet below illustrates taking 32 random bytes and encoding them in URL-safe Base64 without padding. This is an example of input data for a session design, not a complete session management system:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class SessionIdExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int RANDOM_BYTES = 32;

    private SessionIdExample() {
    }

    public static String newSessionId() {
        byte[] value = new byte[RANDOM_BYTES];
        RANDOM.nextBytes(value);
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(value);
    }
}
```

With a suitable random source, 32 bytes provide 256 bits of random data; this encoding has 43 characters. Fixed bits resulting from the encoding format add no extra entropy. Do not truncate the string to an arbitrary short length after generation.

`SecureRandom` is the Java API providing a cryptographically strong random number generator. Use the implementation's seeding mechanism; do not manually seed it with the current time or a constant to make results "easy to test." [Java SE 21 — SecureRandom](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html)

The snippet does not print the ID to the screen. A real value in use should not appear in logs, error messages, or technical support data. When the application already has a container or framework session manager, prefer configuring and using that mechanism rather than replacing its ID with this illustrative function.

## 5. Cookies Carrying Session IDs Need Clear Scope

Example for an HTTPS application using host-bound cookies:

```http
Set-Cookie: __Host-session={opaque-session-id}; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

`{opaque-session-id}` is a placeholder, not a value allowed to be shared among users.

| Attribute | Primary Effect |
|---|---|
| `Secure` | Restricts sending the cookie over secure connections per browser rules |
| `HttpOnly` | Prevents JavaScript from reading the cookie via standard cookie APIs |
| `SameSite` | Controls sending the cookie in same-site or cross-site contexts |
| `Path=/` | Defines the path scope for sending the cookie |
| No `Domain` | Keeps the cookie bound to the host that set it |

On supporting browsers, the `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain`. `HttpOnly` is added separately in the example. Attribute and prefix support still needs to be evaluated for the client environment. [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)

`SameSite=Lax` is an illustrative choice, not the right configuration for every flow. Federated login, cross-site frontends, or callbacks using different methods may require dedicated designs. Do not switch all cookies to `SameSite=None` just to fix a login error without understanding the scope; when using `None`, `Secure` is required under current browser rules.

`HttpOnly` does not render XSS harmless: code running in the page can still send requests using the current session even without reading the cookie value. Automatically sent cookies also mean state-changing operations need appropriate CSRF protections. Cookie attributes add defense but do not replace application controls.

`Path` is not an authorization boundary for resources. The server must still check permissions at the endpoint, not treat the fact that a cookie was sent to a path as proof that the user is allowed to perform every operation there.

## 6. Only Accept the Designed ID Transmission Mechanism

Do not place the session ID in URLs such as:

```text
/profile?sessionId={secret}
/account;jsessionid={secret}
```

IDs in URLs can enter browser history, shared links, bookmarks, or logging systems. URL rewriting can also create an extra way to accept IDs outside cookies that the development team overlooks.

If the application chooses cookies as its session management mechanism, it is necessary to inspect all paths the framework might accept to avoid accidentally accepting IDs from query strings or URL paths. Do not only look at the mechanism the UI is using.

Storing a bearer session ID in `localStorage` makes it readable by same-origin JavaScript. Unless there is a genuine requirement for JavaScript to handle that secret, a properly configured `HttpOnly` cookie generally has advantages in limiting direct readability. Regardless of the chosen model, XSS protection and server-side lifecycle management are still needed.

A session ID should not be sent to analytics services, session replay tools, support platforms, or third parties that do not need to use it. Reverse proxies, CDNs, APMs, and error tracking layers must also mask cookies or headers containing secrets.

## 7. What Must the Server Verify on Every Request?

Having a cookie with the right name does not mean having a valid session. A conceptual verification flow:

```text
rawId = read cookie from the chosen mechanism only
if missing: treat as no session
if malformed or too long: reject per policy

session = look up from rawId via session manager mechanism
if not found: do not accept as an authenticated session
if revoked or expired: reject
if account/security context is invalidated: handle per policy
if authentication level is insufficient for resource: require additional step

restore subject from trusted data
check tenant, permissions, and business conditions
update valid activity per policy
```

The session ID is still untrusted input. Size and syntax must be bounded, and the data must be handled via safe APIs. Do not concatenate it directly into SQL queries, filenames, or system commands.

For case-sensitive IDs, do not automatically lowercase or arbitrarily normalize them. If Base64 is used, encoding and decoding rules must be consistent. Truncating strings or accepting multiple undesigned forms can cause erroneous mappings.

An unrecognized ID must not automatically create an authenticated session. An application may create a new anonymous session for public features, but must use a server-generated ID and maintain anonymous state. Do not bind an account's privileges to an ID chosen by the client.

Do not take `subjectId`, roles, or MFA level from accompanying client-sent data simply because the ID was successfully looked up. Those values must come from the session record and trusted policy mechanisms.

If the session store is unreachable, that is an infrastructure failure rather than necessarily an expired session. The system needs to handle it as designed without granting access when verification cannot be performed. Do not use arbitrary data in cookies as a fallback to allow access.

## 8. Storing Session IDs and Limiting Server-Side Data Exposure

The session store must be protected because data in it can allow impersonation. Some systems store the raw ID in a tightly controlled store; another design stores a verifier or digest to reduce token reuse capability if only read access is exposed.

Conceptual example for a high-entropy random token:

```text
Browser holds: rawSessionToken
Server looks up via: SHA-256(rawSessionToken)
Server stores: session data and digest, without storing rawSessionToken alongside digest
```

This is an architectural choice, not a directive to replace the internal storage of every framework. OWASP describes storing a one-way verifier when mitigating the impact of a read-only store leak, and notes that a fast hash can be suitable for high-entropy random secrets. This differs from user-chosen passwords. [OWASP — Server-Side Session Token Storage](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#server-side-session-token-storage)

The direction of use must be preserved: the client sends the raw token, and only the server computes the lookup data. If the server also accepts the digest itself as a bearer token, leaking the digest becomes sufficient to use the session and the design benefit is lost.

One-way storage does not protect against an already stolen cookie, write access to the store, or execution compromise of the application. Additionally, a log entry that accidentally records the raw token can negate the benefit of this storage approach.

For device-listing UIs or support functions, use a separate reference code without authentication capability. An endpoint revoking a session by reference code must still verify that the acting subject has permission on that record.

## 9. Rotating IDs to Prevent Session Fixation

**Session fixation** occurs when an attacker knows or imposes an identifier beforehand, and then the application keeps that same identifier when the victim authenticates. If the old ID becomes evidence for the logged-in session, the party knowing the ID can use it.

One boundary that must be protected is transitioning from an anonymous or pre-authenticated session to a full session:

```text
Before authentication:
    ID_old -> anonymous session or only allowed to continue MFA

After meeting conditions:
    ID_new -> session permitted per authentication result
    ID_old -> no longer usable as an authenticated session
```

ID rotation must be performed by the session mechanism together with the security state transition. Merely setting a new cookie while still letting the old ID access the same full session does not solve the issue of someone else knowing the old ID.

After a privilege level change or sensitive authentication result, an appropriate ID rotation and old-state invalidation policy must be applied. Do not use a global MFA flag that elevates all of a user's sessions after a challenge in one browser.

In Jakarta Servlet, `HttpServletRequest.changeSessionId()` changes the ID of the existing session and returns the new ID. Calling it when there is no session throws an error per the API contract. This is an ID rotation operation; it does not replace account verification or login policy. [Jakarta Servlet 6.1 — HttpServletRequest](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpServletRequest.html#changeSessionId())

Example of a standalone API operation:

```java
// Use only at a state transition point permitted by the authentication flow.
// request must already have a valid HttpSession.
request.changeSessionId();
```

When using Spring Security, fixation protection and authentication state persistence must follow the corresponding session strategy and configuration. A controller manually creating a session or setting `subjectId` does not inherently complete the framework's login mechanism. [Spring Security — Authentication Persistence and Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)

In an environment with many concurrent requests, ID rotation also needs to handle in-flight requests using the old ID. Do not maintain an indefinite mapping from the old ID to the privilege-elevated session just to avoid UI errors. If a transition grace window exists, the ability to access via the old ID and the policy-permitted scope must be clearly evaluated.

## 10. Expiration and Revocation Are Server-Side Properties

A cookie may still sit in the browser after the session record is no longer valid. Conversely, a cookie disappearing from one browser does not mean copies of the session ID elsewhere have been revoked.

Timestamps or durations that usually need to be distinguished:

| Timestamp or Duration | Meaning |
|---|---|
| `createdAt` | When the original session was established |
| `idIssuedAt` if needed | When the current identifier was generated or rotated |
| Idle timeout | Limit of inactivity not recognized by policy |
| Absolute timeout | Limit on total time the session exists |
| `authenticatedAt` or additional verification time | Freshness of authentication evidence |
| `revokedAt` | Session was actively revoked |

Rotating the session ID should not automatically reset the start timestamp of the absolute limit unless policy allows it. If every ID rotation indefinitely extends session lifetime, the absolute limit loses its meaning.

Check the idle timeout before updating the activity timestamp. If upon receiving a request the system always sets `lastActivityAt = now` and checks afterward, a session may never be considered expired due to inactivity. It is also necessary to define whether background polling counts as session-maintaining activity.

NIST views session continuity as relying on a session secret and requires managing session limits and reauthentication per the corresponding assurance level. Do not infer that a client still holding a cookie is sufficient to continue a session whose conditions have expired. [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b.html#session)

A cookie without `Expires` or `Max-Age` may be called a session cookie in terms of browser behavior, but closing the browser should not be used as the sole security expiration mechanism. Browser session restore and other client behaviors must be accounted for; the server must still enforce expiration itself.

### Logout

A logout flow needs to invalidate the server-side session and delete the cookie with the matching scope. Example Servlet operation:

```java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
```

`invalidate()` invalidates the `HttpSession` per the API contract. The example does not represent a framework's entire logout or token revocation in other systems. [Jakarta Servlet 6.1 — HttpSession](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpSession.html#invalidate())

The illustrative cookie is deleted using the same name and chosen scope:

```http
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

Logging out of one session is different from logging out of all sessions of an account. Similarly, invalidating subsequent requests does not automatically undo a business transaction that was already accepted prior to revocation.

## 11. Multiple Servers, Multiple Applications, and SSO

When an application runs across multiple nodes, a valid session ID must be interpreted consistently within the deployment scope. Options may include a shared session store, state replication, or routing mechanisms per design.

Sticky sessions only help a client typically reach the same node; they do not automatically solve backup, cluster-wide revocation, or what happens when that node goes down. If nodes keep caches, one must know the window during which a revoked state might still be accepted.

IP and User-Agent information can help detect anomalies but are not strong proof of session ownership. IP addresses can change when switching networks, and some attributes can be spoofed. Hard binding to IP without considering context easily breaks valid sessions.

In SSO, the session at the IdP and the session at each application are usually separate states. It is not necessary to share the same bearer session ID or open cookies to the entire parent domain to provide a unified login experience. Identity federation flows should use the appropriate protocols and mechanisms.

Logging out of application A does not by itself prove that the session at the IdP, application B, or API access tokens have all been revoked. The logout scope and notification mechanism between components must be defined, and the results communicated accurately according to actual capability.

## 12. Auditing and Mistakes to Recognize

Session creation, rotation, expiration, and revocation events help track the access lifecycle. A separate correlation code can be used for auditing:

```text
eventType: SESSION_REVOKED
sessionReference: reference code not used as bearer credential
subjectId: session subject
actorId: subject performing revocation
reason: defined reason
occurredAt: processing timestamp
```

Do not log full session IDs, cookies, or authentication headers. Support staff who need to view history do not inherently need permission to obtain session secrets. Logs in proxies and observability tools must also be checked, not just logging calls in application code.

The following scenarios help verify the design:

1. An ID chosen by the client is not elevated into an authenticated session.
2. After login or a transition requiring ID rotation, the old value cannot be used as a full session.
3. Deleting a cookie in one browser is not the sole evidence of server-side revocation.
4. A cookie still exists, yet an expired session is still rejected.
5. Two sessions of the same account can be distinguished and revoked according to policy scope.
6. A valid ID does not allow bypassing permission checks or crossing tenants.
7. Logs, traces, URLs, and support data do not contain real, active bearer session IDs.
8. A session store failure does not cause the server to accept a client-claimed identity.
9. Revocation or ID rotation behaves clearly across all nodes and for concurrent in-flight requests.
10. SSO sessions, application sessions, and API tokens are managed within their designed boundaries.

A session identifier has security value when its generation, transmission, and acceptance together uphold these conditions: hard to guess, undisclosed, and representing only a session still permitted for use within policy scope.
