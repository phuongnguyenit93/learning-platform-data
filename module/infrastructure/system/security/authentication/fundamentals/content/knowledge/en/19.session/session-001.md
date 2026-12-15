# What Is a Session?

## 1. The Concept of a Session in Authentication

A **session** is an interactive state that a system maintains for a principal over a period of time, typically beginning after a user or workload is authenticated. Thanks to a session, a client can send multiple consecutive requests without repeating the entire login flow on every request. The server uses session information to recognize the authentication context, account, authentication timestamp, method used, and related security conditions.

For example, Mai logs into a task management application using a passkey. After the verifier validates the WebAuthn assertion, the application creates a session and sends a cookie containing a random session identifier to the browser. Subsequent requests send that cookie; the server looks up the session, identifies Mai's account, and continues processing the request according to current permissions. If the cookie is stolen, another party can reuse the session while it remains valid.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, sessions connect authentication results from credentials, passwords, MFA, passkeys, and certificates to subsequent requests, tokens, federated identity, and account recovery. Secure session design requires defining trust boundaries, protecting cookies/tokens, preventing session fixation and hijacking, managing lifetimes, revoking sessions, and requiring reauthentication when risk increases.

### Learning Objectives

After this lesson, learners can:

- Explain what a session is and why state must be maintained after authentication.
- Distinguish authentication sessions, HTTP sessions, cookies, access tokens, and refresh tokens.
- Describe how a session ID is generated, transmitted, stored, rotated, and revoked.
- Design cookies and session lifetimes appropriate to the risk level.
- Identify session fixation, session hijacking, replay, CSRF, and token leakage.
- Manage multiple sessions across multiple devices and implement sessions in distributed systems.
- Design logout, revocation, reauthentication, and step-up authentication.

## 2. What Problem Does a Session Solve?

HTTP is a request/response protocol that does not automatically maintain login state between requests. A request arriving at the server does not inherently carry proof that it belongs to a previous login. Without a state-maintenance mechanism, the server would have to require the user to reauthenticate for every operation.

A session creates a context that can be referenced in subsequent requests:

1. The user submits a credential or authentication evidence.
2. The verifier checks the evidence and determines the account ID.
3. The application creates a session bound to the account and required metadata.
4. The server sends the session identifier to the client via an appropriate mechanism, typically a cookie.
5. The client sends the cookie back in subsequent requests.
6. The server checks that the session is still valid, loads the context, and continues processing.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Authentication service
    participant S as Session store
    participant API as Application API
    B->>A: Credential / passkey assertion
    A->>A: Verify identity and policy
    A->>S: Create session bound to account ID
    S-->>A: Session record
    A-->>B: Set-Cookie: session identifier
    B->>API: Request + session cookie
    API->>S: Look up and validate session
    S-->>API: Active session context
    API->>API: Check authorization
    API-->>B: Response
```

Sessions help to:

- Maintain login state across multiple requests.
- Bind a request to an authenticated account or workload.
- Store authentication timestamp, method, assurance level, and security state.
- Support logout, device management, time limits, and access revocation.
- Allow step-up requirements for sensitive operations without recreating the entire account context.

A session **does not prove that the person currently sending the request is definitely the person who originally logged in**. It proves that the request carries a session reference accepted by the server. If that reference is stolen, an attacker can impersonate the session.

## 3. Distinguishing Sessions from Related Concepts

| Concept | Role | Example |
|---|---|---|
| Authentication | Verifying evidence to confirm an identity claim | Checking a password, TOTP, WebAuthn assertion |
| Session | Maintaining access context after authentication | Mai's login session in the browser |
| Session ID | Reference value pointing to a session; usually a bearer secret | Random string in a cookie |
| Cookie | Browser mechanism for storing and sending data by domain/path/policy | Cookie named `__Host-session` |
| Access token | Credential/token accepted by an API within a scope and lifetime | OAuth access token |
| Refresh token | Credential used to request a new access token according to policy | OAuth refresh token |
| ID token | Assertion in OpenID Connect about an authentication event for the client | OIDC ID token |
| Authorization | Deciding what a principal is allowed to do on which resource | Allowing Mai to edit her team's task |

An application may implement server-side sessions, self-contained tokens, or a combination of both. Not every token should be equated with a session. An access token is typically a credential for calling an API; a session is an ongoing access context. A token may represent certain attributes of a session, but its lifecycle, scope, and revocation depend on the architecture.

### Authentication Session vs. HTTP Session

- **Authentication session:** the security context indicating how the user authenticated, when, at what assurance level, and whether reauthentication is required.
- **HTTP/application session:** application state stored for a client, which may contain UI data, a shopping cart, CSRF state, or a reference to the authentication context.

Both concepts can be implemented in the same session record, but not all application data is authentication evidence. For example, an unauthenticated guest's shopping cart may have an application session without an authenticated user.

### Session Cookie vs. Persistent Cookie

A session cookie usually has no Expires or Max-Age attribute, so the browser may delete it when the browser session ends. However, browser session restore behavior may retain the cookie; the server must still enforce separate session timeouts and revocation. A persistent cookie has an explicit storage lifetime, but a long-lived cookie does not mean the server must accept the session for that long.

**Client-side cookie lifetime and server-side session lifetime are two different conditions.** The server must independently check expiration time and revocation status.

## 4. Stateful and Stateless Sessions

### 4.1. Stateful Session

With a stateful session, the client typically holds a random session ID; session data is stored on the server or in a session store. Each request carries the ID, and the server looks up the corresponding record.

```text
Browser                         Application
  |                                  |
  | Cookie: session_id=random_value  |
  |--------------------------------->|
  |                                  | lookup session_id
  |                                  | load account, auth time,
  |                                  | status, expiry, metadata
  |<---------------------------------|
  |              response            |
```

Advantages:

- Sessions can be revoked immediately by deleting or changing the record status.
- Easy to manage the list of sessions by account and device.
- Can store authentication metadata, idle timeout, and risk state.
- Can restrict session scope or transition to a state requiring step-up.

In return, the server must manage the session store, availability, synchronization, and performance. If the application runs across multiple instances, the session store must be shared or use an appropriate distribution mechanism.

### 4.2. Stateless Token-Based Session

A system may issue self-contained tokens, such as JWTs, containing subject, issuer, audience, expiry, scope, or other claims. The API verifies the signature and claims without looking up a session record for every request.

Advantages:

- Can reduce session store queries on the request path.
- Suitable for distributed API systems and certain federation architectures.
- Tokens can carry information that limits access scope.

Limitations:

- A stolen bearer token can be replayed until it expires or is invalidated through an additional mechanism.
- Self-contained JWTs do not automatically disappear from every API when the user logs out or an admin locks the account.
- Role or account status changes may not be reflected immediately if the API only trusts old claims.
- Rapid revocation may require introspection, a denylist, token versioning, short lifetimes, or server-side state.

**Stateless does not mean there is no session in the business sense.** It only describes how the system stores or checks session state or information. A system can still have a login, logout, and reauthentication lifecycle even when using tokens.

### Comparison

| Criterion | Stateful session | Stateless token |
|---|---|---|
| Primary state | Stored on server/session store | Carries part of the information in the token |
| Request validation | Look up session or cache | Verify token and claims |
| Immediate revocation | Usually simpler via record | Requires additional mechanism or state lookup |
| Multi-instance scaling | Needs shared store or affinity | Easy to verify independently with shared trust configuration |
| Permission updates | Can update record centrally | Old claims may persist until token expires or state is checked |
| Primary risks | Stolen session ID, compromised store | Stolen bearer token, overly broad token, or difficult revocation |

Both approaches can be combined: short-lived access tokens for APIs, server-managed refresh tokens, and a session record to track devices and revocation.

## 5. Session ID: Secure Generation and Management

A session ID usually acts as a **bearer secret**: anyone holding a valid ID may be recognized by the server as the corresponding session. Therefore, the ID must be unpredictable, transmitted over a protected channel, and not leaked.

### Requirements for Session Identifiers

- Generated using a CSPRNG with sufficient entropy to resist brute force.
- Must not contain account ID, email, username, role, or derivable personal information.
- Must not be derived from timestamps, counters, weak UUIDs, or hashes of public data.
- Must not be transmitted in URLs, query strings, or fragments.
- Must not be written to logs, analytics, exception messages, or telemetry in plaintext.
- Can be rotated and revoked when a security event occurs.

There is no need to design a custom session ID generation algorithm if the security framework already provides an appropriate random generator. Configuration and how the framework stores or places the ID into cookies must be verified.

### Session Fixation

Session fixation occurs when an attacker causes a victim to use a session ID that the attacker already knows in advance. The victim logs in successfully, but if the application keeps the old ID, the attacker can use that ID to access the authenticated session.

Key countermeasures:

- Generate a new session ID after successful authentication.
- Rotate the ID after privilege elevation or completing step-up if policy requires.
- Invalidate the old ID after rotation.
- Do not accept session IDs from URLs or chosen by the client.
- Use the framework's built-in session fixation protection and test the actual configuration.

```mermaid
sequenceDiagram
    participant X as Attacker
    participant U as User
    participant S as Server
    X->>U: Send link / supply attacker-known session ID
    U->>S: Access site with that session ID
    U->>S: Log in
    Note over S: Bug: keeps the old session ID
    X->>S: Reuse known session ID
    S-->>X: May return authenticated session
```

A secure flow replaces the ID upon authentication, causing the old ID to no longer reference the logged-in session. Once the old session ID is invalidated, the attacker cannot rely on it to continue the session.

## 6. Secure Session Cookies

For web applications, cookies are typically the appropriate way for browsers to send session IDs automatically. Cookie configuration must consider domain, path, HTTPS, JavaScript, cross-site requests, and SSO flows.

### Key Attributes

| Attribute | Meaning | Notes |
|---|---|---|
| Secure | Send cookie only over HTTPS connections | Does not protect the cookie if the endpoint/device is compromised |
| HttpOnly | Client-side JavaScript cannot read the cookie directly | Reduces cookie theft via some XSS; does not prevent XSS from making requests on the user's behalf |
| SameSite | Controls sending cookies in certain cross-site contexts | Strict, Lax, and None behave differently; None requires Secure in modern browsers |
| Path | Restricts the path where the cookie is sent | Should not be treated as a strong security boundary between apps on the same host |
| Domain | Specifies hosts/subdomains receiving the cookie | Omit the Domain attribute to create a host-only cookie when appropriate |
| Max-Age / Expires | Client-side cookie storage lifetime | Does not replace server-side timeout and expiry checks |

For sensitive session cookies, consider the `__Host-` prefix when browser requirements are met: it must have Secure, Path=/, and no Domain. For example, cookie name `__Host-session`. This prefix helps reduce certain cookie-overwriting risks from subdomains, but does not replace server-side authentication or session protection.

### SameSite Does Not Replace CSRF Protection

Cookies sent automatically by the browser with requests can create **Cross-Site Request Forgery (CSRF)** risk. SameSite helps restrict some cross-site requests, but may not be sufficient for all flows, especially when the application uses SSO, subdomains, forms, or browser compatibility requirements.

For state-changing operations, use CSRF tokens or an appropriate anti-CSRF mechanism, validate Origin/Referer when feasible, and configure SameSite appropriately for the requirements. HttpOnly does not prevent CSRF because the browser still sends the cookie automatically.

### XSS and Cookies

HttpOnly makes it harder for JavaScript to read cookies, but if an attacker executes scripts within the application's origin, they can still send requests on behalf of the user or read data the page is allowed to access. XSS must be prevented through output encoding, appropriate CSP, dependency control, and avoiding unsafe HTML/JavaScript injection.

## 7. Session Lifecycle

A secure session has clear states and transitions:

```mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> Authenticated: Authentication succeeds
    Authenticated --> StepUpRequired: Operation requires higher assurance
    StepUpRequired --> Authenticated: Step-up succeeds
    StepUpRequired --> Revoked: Failure / cancellation / risk
    Authenticated --> Expired: Expired
    Authenticated --> Revoked: Logout / admin revoke / suspected compromise
    Expired --> [*]
    Revoked --> [*]
```

### Session Creation

After the verifier successfully authenticates the user, the server generates a new session ID and stores a record bound to the account ID. The record may contain:

- Session ID hash or internal lookup key.
- Account ID / subject.
- Creation time and most recent authentication time.
- Authentication method and assurance level determined by a trusted server/IdP.
- Most recent activity time.
- Absolute timeout and idle timeout.
- Active/revoked status.
- Device or client metadata to the extent necessary.
- Version/token version information or an indicator that step-up is needed.

Do not store passwords, private keys, OTP secrets, or full bearer tokens in the session record without a clear need and special protections. Avoid storing excessive unnecessary personal or device data.

### Session Usage

Each request must:

1. Read the session ID from an allowed location (e.g., cookie).
2. Look up the session or verify the token according to the architecture.
3. Check status, expiration, revocation, and constraints.
4. Identify the account/subject from server-verified data.
5. Evaluate assurance/freshness if required by the action.
6. Check authorization on the action and resource.
7. Execute the operation and record appropriate audit logs.

Do not trust account ID, role, or authentication state sent by the client in JSON/headers. If a request includes `userId` in the payload, the server must verify whether the current user is authorized to act on the target account/resource.

### Session Expiration

Two common limits:

- **Idle timeout:** the session expires after a period of inactivity.
- **Absolute timeout:** the session expires after a maximum total duration from creation/authentication, even with continuous activity.

A maximum duration since the most recent strong authentication can be added for sensitive operations. Sessions should not be extended indefinitely just because the browser sends background requests or heartbeats; policy must define which types of activity count as meaningful interaction.

### Logout and Revocation

Secure logout requires:

- Invalidating the session on the server/session store or updating revocation status.
- Deleting the cookie on the client with the matching name, path, and domain.
- Revoking refresh tokens or related tokens when supported by the architecture.
- Recording an audit log; do not log plaintext session IDs or tokens.
- Supporting logging out a single device or all sessions as needed.

Merely deleting the cookie in the browser without revoking the server-side session can allow a copied session ID to continue working on another device.

## 8. Session Timeouts and Reauthentication

There is no single timeout duration suitable for every system. Policy must be based on:

- Data sensitivity and consequences of account takeover.
- Client type and device protection capabilities.
- Initial authentication method and assurance level.
- Whether phishing-resistant MFA is present.
- Friction caused when the user has to log in again.
- Legal, contractual, or internal policy requirements.

| Application / Operation Type | Reference Design Direction |
|---|---|
| Low-sensitivity content apps | Idle timeout and absolute timeout balancing user experience |
| Enterprise applications | Bounded sessions, revoked when personnel status changes or device is lost |
| Admin consoles | Shorter timeouts, reauthentication for permission/configuration changes |
| Finance / transactions | Fresh authentication/step-up bound to the operation and transaction details |
| Privileged accounts | Phishing-resistant MFA, separate sessions, device management, and strict auditing |

### Reauthentication

Reauthentication requires the user to prove control of an authenticator again before an operation or when a session is too old. Examples:

- Changing password or recovery factors.
- Adding/removing a passkey or security key.
- Changing recovery email.
- Exporting sensitive data.
- Modifying administrative permissions.
- Approving payments or transactions.

When using OIDC, the application can request fresh authentication from the IdP via supported parameters/policies and check claims such as `auth_time`, `acr`, and `amr` after verifying the token. Do not infer assurance meaning solely from claim names; both parties must agree on the mapping and trusted issuer.

### Step-Up Authentication

Step-up requires stronger or fresher evidence than the current session provides. After step-up, the server updates the authentication context or creates a new session according to policy. The API must still perform separate authorization checks; a user who just authenticated with a passkey is not automatically granted admin privileges.

## 9. Session Hijacking and Common Threats

### 9.1. Session Hijacking

Session hijacking occurs when an attacker obtains a valid session ID, cookie, or token and uses it to impersonate the session. Leak sources may include:

- XSS or malware on the device.
- Unencrypted HTTP or misconfigured TLS.
- Logs, analytics, URLs, referrers, or crash reports containing tokens.
- Compromised browser extensions or profiles.
- Shared devices left without logging out.
- Unauthorized access to backups or session databases.
- Proxies/gateways logging `Cookie` or `Authorization` headers.

Countermeasures:

- TLS across the entire transport path.
- Appropriately configured Secure, HttpOnly, and SameSite cookies.
- Random, unpredictable session IDs that are never placed in URLs.
- XSS/CSRF protection.
- Appropriate TTL and revocation; per-device session management.
- Never log secrets; restrict read access to the session store.
- Step-up for high-risk operations.

### 9.2. Session Fixation

An attacker forces the victim to use a session ID known to the attacker, then the victim logs in and the session retains the same ID. Rotate the session ID after authentication and privilege elevation, and invalidate the old ID.

### 9.3. CSRF

The browser automatically sends session cookies to the target site. If a logged-in user visits a malicious page, that page may attempt to send data-modifying requests to the real application. Use CSRF tokens, appropriate SameSite settings, Origin validation, and require additional confirmation for sensitive operations.

### 9.4. Replay and Bearer Tokens

A stolen session ID or bearer token can be replayed. Short TTLs reduce the attack window but do not eliminate replay. For some systems, sender-constrained tokens or proof-of-possession can reduce the ability to use a token from another client; choose mechanisms compatible with the architecture.

### 9.5. Session Confusion and Cross-Site / Cross-Subdomain Issues

An overly broad cookie domain can cause multiple subdomains to receive the cookie. A weak or compromised subdomain can increase the risk of overwriting/stealing cookies or sending cookies in the wrong context. Use host-only cookies when appropriate, the `__Host-` prefix, origin separation, and deliberate SSO/callback configuration.

## 10. Managing Multiple Sessions and Devices

A user may log in on a phone, laptop, tablet, and multiple browser profiles. Each session should have its own server-side identifier so users and administrators can view and revoke the right session.

### Displayable Session Metadata

- Device name or client type at a cautious level of inference.
- Login time and most recent activity time.
- Authentication method used.
- Approximate location/IP as a detection aid, not as proof of identity.
- Current status.

Do not over-collect data or claim certainty about device names/locations from user-agent or IP. These values can be inaccurate, spoofed, or change over time.

### Session Management Features

- View list of current sessions.
- Log out the current session.
- Revoke a specific session.
- Log out all other sessions.
- Revoke sessions after password change, recovery, or risk detection.
- Send notifications on new logins/devices per policy.

### Session Concurrency

Some systems limit the number of concurrent sessions. When the limit is exceeded, the system may reject the new session or revoke an old session according to clear rules. Do not silently revoke an administrative session or a session performing a critical transaction without proper notification/controls.

## 11. Sessions in Distributed Systems

When an application runs across multiple instances, a subsequent request may reach a different server than the one that created the session. Several deployment approaches exist:

| Approach | Description | Trade-offs |
|---|---|---|
| Shared session store | Instances read/write the same Redis/database or dedicated store | Requires protection, HA, TTL, consistency, and access control |
| Sticky sessions | Load balancer attempts to route client to the same instance | Reduces some store queries, but complicates instance failover and scaling |
| Stateless token | Each instance verifies tokens independently | Difficult to revoke immediately and synchronize state changes |
| Hybrid | Short-lived access tokens + server-side refresh/session state | Flexible, but requires managing lifecycle and refresh flows |

### Shared Session Store

If using Redis or a database:

- Do not expose the store publicly; allow connections only from authorized workloads.
- Authenticate and encrypt connections where appropriate, and apply per-application permissions.
- Set TTL on records and implement cleanup mechanisms.
- Do not store plaintext session IDs in logs/metrics.
- Control backups, replication, and operational access permissions.
- Design for HA and handle store connection loss; do not fail open for sensitive requests when the session cannot be checked.

### Sticky Sessions Are Not a Security Guarantee

Sticky sessions are merely a routing decision. They do not prove who the client is and do not replace session validation. If an instance is compromised or local session state is exposed, an attacker can still hijack the session.

### Cache and Consistency

Session caching helps reduce load but can delay revocation enforcement if instances hold stale data. Define acceptable latency, invalidation, cache TTL, and behavior when a session is locked. For privileged accounts, stricter centralized status checks may be required.

## 12. Sessions and OAuth 2.0 / OpenID Connect

In OAuth/OIDC architectures, distinguish between:

- **IdP/Authorization Server session:** the user's login session at the identity provider.
- **Client application session:** the user's session at the relying party application.
- **Access token:** credential accepted by a resource server based on audience/scope.
- **Refresh token:** credential used to request new access tokens according to policy.
- **ID token:** OIDC assertion for the client about the authentication event.

A user logging out of an application has not necessarily logged out of the IdP. Conversely, logging out at the IdP does not automatically delete sessions across all applications without a coordination mechanism.

### Local Logout

The application terminates its local session, deletes cookies, and revokes related tokens according to its architecture. The SSO session at the IdP may still remain, so the next login may be automatically reauthenticated by the IdP.

### Global Logout / Federated Logout

Some systems support OIDC RP-Initiated Logout, Front-Channel Logout, or Back-Channel Logout depending on IdP/client capabilities. Configure `post_logout_redirect_uri`, `state`, and session association properly; do not assume every application receives logout events instantaneously.

### Refresh Token Rotation

With refresh token rotation, the server issues a new refresh token after the old one is used. If an old token is reused, the system can detect signs of token theft and revoke the token family according to policy. Refresh tokens must be protected as high-value credentials, stored securely, and bound to the client/session.

### Do Not Use ID Tokens as Access Tokens

An ID token confirms an authentication result intended for the client per OIDC. A resource server must receive an access token issued for the API and properly verify audience/scope/policy. Decoding a JWT is not verifying its signature or issuer.

## 13. Java Example for Session Management in Servlet

The following example illustrates several principles with Jakarta Servlet: after successful authentication, change the session ID to mitigate session fixation, store the account ID server-side, and configure the cookie. This is illustrative code assuming the authentication layer has already verified credentials and a trusted account ID:

```java
import jakarta.servlet.ServletContext;
import jakarta.servlet.SessionCookieConfig;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;

final class SessionConfiguration {
    static void configureCookie(ServletContext context) {
        SessionCookieConfig config = context.getSessionCookieConfig();
        config.setName("__Host-session");
        config.setHttpOnly(true);
        config.setSecure(true);
        config.setPath("/");
        // Omit Domain so the cookie belongs only to the current host.
        // Configure SameSite depending on the container/framework in use.
    }
}

final class LoginSessionHandler {

    void onAuthenticationSuccess(HttpServletRequest request,
                                 String verifiedAccountId) {

        // Create/obtain session after authentication succeeds.
        HttpSession session = request.getSession(true);
        // Rotate session ID; the old ID is no longer used for this session.
        request.changeSessionId();
        session = request.getSession(false);
        session.setAttribute("accountId", verifiedAccountId);
        session.setAttribute("authenticatedAt", System.currentTimeMillis());
        session.setMaxInactiveInterval(15 * 60);
    }
}
```

Implementation notes:

- Cookie configuration must be applied at application startup; the example uses `SessionCookieConfig` so the container issues the session cookie consistently without manually creating duplicate cookies holding the same session ID.
- `request.changeSessionId()` requires a container supporting the corresponding Servlet API and an existing session; with other frameworks, use the framework's session fixation protection mechanism.
- `setMaxInactiveInterval` only sets the idle timeout in the example; separate absolute timeout and reauthentication policies are still required.
- Do not use `System.currentTimeMillis()` as a general security time source in production code if testable/synchronized clocks are needed; use a `Clock` abstraction and appropriate server-side metadata.
- `verifiedAccountId` must come from a verified authentication result, not from the request body.
- `SameSite` does not have a standard setter in `SessionCookieConfig` across all Servlet versions; configure it via the container/framework for the actual environment. The example does not show CSRF tokens, logout/revocation, distributed session stores, or authorization; those parts must still be implemented.

### Logout Illustration

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

void logout(HttpServletRequest request, HttpServletResponse response) {
    HttpSession session = request.getSession(false);
    if (session != null) {
        session.invalidate(); // Revoke server/container-side state
    }

    var cookie = new jakarta.servlet.http.Cookie("__Host-session", "");
    cookie.setHttpOnly(true);
    cookie.setSecure(true);
    cookie.setPath("/");
    cookie.setMaxAge(0);
    response.addCookie(cookie);
}
```

In production systems, verify that the actual cookie has the matching name/path/domain and that the store has been invalidated. If refresh tokens or self-contained tokens are used, logout must also handle those tokens via the appropriate mechanism; merely invalidating the HTTP session does not automatically revoke all issued tokens.

## 14. Real-World Scenarios

### Scenario A — Session Fixation After Login

An application accepts a session ID from the URL and keeps the same ID after the user logs in. Since the attacker knew the ID beforehand, they can reuse the authenticated session.

**Lesson:** never accept session IDs from URLs, rotate the ID after authentication/privilege elevation, and invalidate the old ID.

### Scenario B — Cookie Exposed in Logs

A reverse proxy logs the entire `Cookie` header into access logs. An insider or compromised log system can read the session cookie and reuse it.

**Lesson:** redact `Cookie` and `Authorization` headers at proxies, applications, APM, and log pipelines; restrict log read access.

### Scenario C — Logout Only Deletes the Cookie

An application deletes the cookie in the browser without invalidating the session record. An attacker who copied the cookie earlier can still access the session.

**Lesson:** logout must invalidate the server-side session and handle related tokens.

### Scenario D — JWT Retains Stale Permissions

An employee's admin role is removed, but an old access token containing the claim `role=admin` remains valid for another hour. The API only verifies the signature and trusts the claim, continuing to allow operations.

**Lesson:** verifying the token is not enough; implement permission update/revocation policies, short-lived tokens, or centralized state checks according to risk level.

## 15. Testing Session Security

| Test Case | Expected Result |
|---|---|
| Successful login | A new session ID is generated and bound to the authenticated account |
| Login from an attacker-known session ID | The ID is rotated; the old ID can no longer access the authenticated session |
| Session exceeds idle timeout | Subsequent requests are rejected or require re-login |
| Session exceeds absolute timeout | Cannot be kept alive solely via heartbeats |
| Logout | Server-side session is invalidated; cookie is deleted |
| Cookie missing Secure on a sensitive HTTPS app | Configuration test fails |
| Cookie missing HttpOnly when JavaScript does not need to read it | Warning / policy failure |
| CSRF request from an untrusted origin | Blocked by token/origin/SameSite policy |
| Session ID in URL or logs | Must not be generated/stored |
| Token with wrong issuer/audience/signature/expiry | Rejected |
| JWT with stale role after permission revocation | No longer allowed if policy requires current permissions |
| Session revoked in shared store | Other instances recognize revocation within the revocation SLA |
| Successful MFA recovery | Handles old sessions and lost credentials according to policy |
| Session store connection loss | Does not fail open for sensitive operations |
| Multiple sessions across multiple devices | Can list and revoke the exact target session |

### Auditing and Monitoring

Record session created, rotated, renewed, revoked, expired; account ID; authentication method at metadata level; timestamp; device/client to the extent necessary; revocation reason; and outcome. Do not log plaintext session IDs, cookies, access tokens, refresh tokens, OTPs, passwords, or private keys.

Monitor signals such as abnormal session ID changes, a session appearing from incompatible environments, adding credentials immediately after suspicious logins, multiple failures, mass logouts, or session usage after recovery.

## 16. Session Design Checklist

- [ ] Sessions are created only after authentication meets requirements.
- [ ] Session IDs are generated via CSPRNG, unpredictable, and contain no personal information.
- [ ] Session IDs are rotated after authentication and privilege elevation.
- [ ] Cookies have appropriate Secure, HttpOnly, SameSite, Path, and Domain attributes.
- [ ] Session IDs are not transmitted via URLs and secrets are not written to logs.
- [ ] Idle timeout, absolute timeout, and reauthentication policies are in place.
- [ ] CSRF protection is implemented for state-changing requests.
- [ ] XSS defenses and client-side token/cookie protections are in place.
- [ ] Logout revokes server-side sessions and handles related tokens.
- [ ] Multi-session/device management and revocation capabilities exist.
- [ ] Session store is protected, with TTL, HA, and access controls.
- [ ] Tokens specify issuer, audience, expiry, scope, and are verified for the correct type.
- [ ] Authorization is checked independently on the server for each action/resource.
- [ ] Testing covers fixation, hijacking, replay, CSRF, timeouts, and revocation.
- [ ] Recovery and credential changes can revoke/evaluate related sessions.

## 17. Summary

A session is the interactive state that helps a system maintain authentication context after a user or workload has proven its identity. Sessions may be stored server-side with an opaque session ID, represented by tokens, or combine multiple mechanisms. Regardless of implementation, session identifiers/tokens are typically high-value because they can represent active access.

Secure session design requires protection from creation to revocation: unpredictable IDs, properly configured cookies, defense against fixation/hijacking/CSRF, timeouts, reauthentication, multi-device management, server-side logout, and token handling in distributed systems. **A valid session does not replace authorization**; every request must still be checked against the principal, action, resource, and current policy.
