# Cookie compromise: responding when session cookies are exposed or hijacked

> **Chapter:** Incident Response  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origin, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms; practicing defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real behavior.

**Cookie compromise** is an incident in which a cookie containing a session identifier or credential may be usable by an unauthorized party. If the cookie remains valid and the server accepts it, an attacker can send requests under the user's identity without knowing the password. This is a form of session hijacking.

Response must begin by preventing continued use of the exposed session. Deleting cookies in the browser only clears a local client-side copy; if the server still accepts the old session identifier, anyone who copied it can still replay it. Therefore, **server-side session revocation is the most critical containment action**. Afterward, clear browser-side cookies, require re-authentication, investigate the root cause, and restore service.

The scope of handling depends on the type of secret exposed. A single stolen session cookie typically requires revoking that session or all sessions for the account. If a signing key, refresh-token family, or session store is compromised, the scope may expand to multiple accounts and require key rotation or mass credential invalidation. Do not mechanically rotate every key when evidence shows only a single isolated cookie was copied; base actions on the verified exposure scope.

This lesson presents a runbook covering detection, classification, evidence preservation, containment, eradication, recovery, and post-incident review. The content focuses on authentication cookies, session IDs, refresh tokens, session fixation, XSS, CSRF, cookie scope, browser storage, and audit signals.

## Learning objectives

After this lesson, learners will be able to:

1. Recognize indicators of cookie or session replay.
2. Distinguish between cookie theft, session fixation, CSRF, XSS, and credential compromise.
3. Identify potentially affected sessions, accounts, devices, and resources.
4. Preserve evidence without writing raw cookies or tokens into logs.
5. Revoke a single session, all sessions of an account, or all system sessions according to incident scope.
6. Properly handle opaque sessions, JWT access tokens, and refresh-token rotation.
7. Decide when to rotate signing keys, encryption keys, or other secrets.
8. Clear browser-side cookies with matching name, Path, and Domain scope after server-side revocation.
9. Handle session fixation, logout, password changes, and privilege changes.
10. Investigate root causes such as XSS, missing TLS, log leakage, overly broad cookie scope, or malware-infected devices.
11. Recover safely, re-authenticate users, and monitor for replay indicators after containment.
12. Design hardening, monitoring, and incident response drills for cookies/sessions.

## 1. What is a cookie compromise incident?

### 1.1 Authentication cookies can act as bearer credentials

A session cookie typically contains an unpredictable value used by the server to look up the corresponding session:

~~~http
Cookie: __Host-session=RANDOM_SESSION_IDENTIFIER
~~~

If the server accepts this value as proof of a valid session, anyone possessing that value who can send matching requests can use the session. Cookies generally do not require the sender to prove they are the original browser.

Therefore, when a session cookie is copied, an attacker can replay it from another browser or machine. They may not need a password, MFA code, or fresh login action until the session is revoked or expires.

### 1.2 Distinguishing related incident types

| Scenario | What happened | Primary focus action |
|---|---|---|
| Cookie/session theft | Attacker copies a valid session cookie | Revoke session, investigate leakage channel |
| Session replay | Exposed cookie is reused from a different client | Find requests with the same session, revoke, and audit actions |
| Session fixation | Attacker causes victim to log in using a session ID known to the attacker | Regenerate session ID after authentication, revoke old ID |
| XSS | Untrusted script runs within the application origin | Block XSS, assess session abuse even if cookie is HttpOnly |
| CSRF | Browser automatically sends valid cookie when victim visits attacker page | CSRF defenses, inspect requests; do not assume cookie was stolen |
| Credential compromise | Password, MFA, or recovery credential is leaked | Reset/revoke credentials, audit logins and sessions |
| Signing key compromise | Token signing key is leaked | Rotate key, reject tokens signed with leaked key, assess system-wide scope |

These scenarios can occur simultaneously. For example, XSS can allow an attacker to perform actions using the victim's session without reading an HttpOnly cookie. That constitutes session abuse even without evidence that the cookie value was exfiltrated.

### 1.3 HttpOnly does not prevent all actions under XSS

HttpOnly stops JavaScript from reading cookies via document.cookie. It closes one cookie theft path, yet XSS can still send same-origin requests using cookies automatically attached by the browser.

Therefore:

- HttpOnly reduces the ability to steal session IDs via script.
- HttpOnly does not stop malicious scripts from acting within an active session.
- CSP, output encoding, safe DOM sinks, and Trusted Types remain essential.
- When XSS occurs in an authenticated origin, audit all actions performed in sessions during the affected time window.

### 1.4 SameSite is not a replay prevention mechanism

SameSite controls when browsers send cookies in certain cross-site contexts. It helps mitigate CSRF, but does not stop someone already holding a cookie value from sending requests directly from another client.

Do not treat SameSite=Lax or Strict as a way to revoke stolen cookies. Server-side revocation remains mandatory.

## 2. Cookie and session models to understand before responding

### 2.1 Cookies are browser-side data; sessions usually live on the server

For opaque sessions:

~~~text
Browser
  |
  | Cookie: session_id
  v
Application server
  |
  | Lookup session_id
  v
Session store
  |
  +--> user_id
  +--> created_at
  +--> expires_at
  +--> auth_level
  +--> revoked_at
  +--> session metadata
~~~

The cookie carries only an identifier. The server decides whether that identifier remains valid. Once the session store marks it revoked, all subsequent requests using the same identifier must be rejected, even if an attacker copied the cookie earlier.

### 2.2 Cookie scope includes Domain, Path, Secure, and SameSite

| Attribute | Effect | Security notes |
|---|---|---|
| Domain | Specifies hosts/domains receiving the cookie | Omit Domain to create a host-only cookie; avoid sharing sessions with unnecessary subdomains |
| Path | Restricts request paths receiving the cookie | Not a strong security boundary between apps on the same host |
| Secure | Sends cookie only over secure transport per browser rules | Production requires HTTPS everywhere |
| HttpOnly | Does not expose cookie to JavaScript via document.cookie | Does not stop XSS from sending authenticated requests |
| SameSite | Restricts cookie sending in cross-site contexts | Mitigates CSRF; does not stop replay of stolen cookies |
| Max-Age/Expires | Browser-side cookie lifetime | Does not replace server-side session expiry and revocation |

### 2.3 Prefer host-only cookies for sessions

Authentication cookies should have narrow scope. If sharing across subdomains is unnecessary, omit the Domain attribute.

Production example:

~~~http
Set-Cookie: __Host-session=RANDOM_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The __Host- prefix requires Secure, Path=/, and no Domain attribute in browsers supporting this prefix. It prevents subdomains from setting a cookie with the same name and a broader Domain scope. Check target browser compatibility and always maintain required attributes accurately.

__Secure- requires the cookie to be set with Secure, but does not mandate Path=/ or forbid Domain like __Host- does.

### 2.4 Choose SameSite based on login flows

- Strict restricts cookies in cross-site navigations; may affect links from external websites or external redirect flows.
- Lax is typically a balanced default for web application session cookies.
- None allows sending in cross-site contexts and requires Secure; when needed, it requires strong CSRF defenses and evaluation of third-party cookie restrictions.

SameSite=None must be paired with Secure. If the browser rejects the cookie for lacking Secure, sessions may fail to persist as expected.

Choose policies based on actual flows and test login redirects, SSO, and payment returns. Never downgrade SameSite solely to make a flow work without understanding CSRF implications.

### 2.5 Session IDs must be unpredictable and rotated

Session identifiers must be generated using a CSPRNG with sufficient entropy. Node.js example:

~~~js
import { randomBytes } from "node:crypto";

const sessionId = randomBytes(32).toString("base64url");
~~~

Never use Math.random(), timestamps, user IDs, or predictable values.

Generate a new session ID after:

- Successful login.
- Completing MFA or elevating authentication assurance.
- Privilege changes or switching to a sensitive role.
- Changing critical authentication credentials.
- Account recovery after an incident.

The old session ID must be revoked to prevent session fixation and reduce the risk of continued use of a previously known identifier.

## 3. Indicators of cookie compromise

### 3.1 Signals from authentication and session logs

Signals requiring investigation:

- The same session fingerprint appears simultaneously from different networks within an anomalous timeframe.
- A session continues to be used after logout or after the server recorded revocation.
- A session exhibits new behavior right after a user opens a link, downloads a file, or visits a page showing XSS indicators.
- A session executes sensitive actions the user does not recognize.
- A refresh token is reused after the token family has already rotated.
- A session operates beyond idle or absolute expiry limits per policy.
- Multiple new sessions are created following a phishing campaign or malware alert.
- An account has email, MFA, recovery method, or privilege changes not performed by the account owner.

### 3.2 Impossible travel is a signal, not proof

IP geolocation is not completely accurate. VPNs, mobile carriers, corporate proxies, NAT, and roaming can cause IP addresses to change rapidly. A different IP or country alone is insufficient to conclude a cookie was stolen.

Combine multiple factors: timing, session reuse, actions, devices, auth events, user reports, and threat intelligence. Do not lock accounts solely due to a single IP change without supporting policy and context.

### 3.3 Analyzing session reuse

Safe metadata to store:

- Session ID fingerprint via HMAC.
- Internal Account ID.
- Creation, refresh, revocation, and expiration timestamps.
- Truncated or privacy-policy-compliant IP.
- Normalized User-Agent.
- Authentication method and assurance level.
- Sensitive actions.
- Request ID/correlation ID.

Never store raw Cookie headers, raw session IDs, or refresh tokens in application logs, analytics, traces, or tickets. Anyone with log read access should never be able to replay a session from those logs.

### 3.4 Infrastructure signals

Investigate these sources:

- CDN, reverse proxy, and WAF access logs.
- Authentication service and session store audits.
- Application logs and admin audit trails.
- Error monitoring around the suspected timeframe.
- CSP violation reports if XSS indicators exist.
- Endpoint security/EDR when user devices are suspected of malware infection.
- Secret manager audits if signing key or database credential access is suspected.

Synchronize timestamps across systems to build an accurate timeline. Note timezones and any clock skew.

## 4. Severity classification and impact scoping

### 4.1 Initial triage questions

Within the first hour, determine:

1. Is there evidence a cookie/session value was exposed, or only suspicious behavior?
2. Does the incident affect one account or multiple accounts?
3. Is the cookie an opaque session, access token, refresh token, or privilege-carrying token?
4. Is the session still valid?
5. Were unauthorized actions performed, or data viewed or modified?
6. Is there exposure of XSS, signing keys, databases, logs, or endpoints?
7. Can the attacker still access the origin, endpoint, or session store?
8. Is it necessary to temporarily pause a feature to block ongoing exploitation?

### 4.2 Suggested severity classification

| Level | Example | Recommended response |
|---|---|---|
| Critical | Signing key or session store exposed; widespread replay; privileged account hijacked | Activate incident command, broad revocation/rotation, isolate leak source |
| High | Confirmed session theft; unauthorized data access or actions observed | Revoke affected sessions/accounts, investigate data access, require re-auth |
| Medium | Single suspicious session, unconfirmed replay or data access | Revoke suspicious session, increase monitoring, and verify with user |
| Low / Informational | Misconfigured cookie or alert without signs of exploitation | Remediate via change process, monitor, and re-verify |

These are classification suggestions and do not replace an organization's incident severity matrix. Impact to data, customers, legal obligations, and special privileges can raise severity.

### 4.3 Determining the blast radius

Compile a list of:

- Affected accounts and session ID fingerprints.
- Earliest possible time of exposure.
- Related cookie names, Domains, Paths, and origins.
- Access/refresh token families if applicable.
- Potentially involved signing keys or encryption keys.
- Downstream systems accepting those credentials.
- Data or actions potentially accessible.
- Application and browser versions with weak configurations.

Do not collect excessive personal data beyond what is needed. Retain investigative data strictly per retention policy.

## 5. Incident response runbook

### 5.1 Phase 0 — Activation and assignment

Upon alert or user report:

- Create an incident ID and record detection time.
- Assign an incident lead, identity/session handler, and leak-source investigator.
- Clearly state initial hypotheses and existing evidence.
- Select an approved internal communication channel.
- Maintain a shared timeline with timezones.
- Identify who holds authority to mass-revoke sessions or rotate keys.

Never send cookie values, tokens, or DevTools screenshots containing credentials over chat, email, or regular tickets.

### 5.2 Phase 1 — Containment: blocking abused credentials

Prioritize by scope:

**Single session suspected exposed**

1. Locate the session by account and fingerprint.
2. Mark the session revoked in the session store.
3. Reject new requests using that session.
4. Send logout/reauth signals to the client if push mechanisms exist, without relying solely on them.
5. Require the user to re-authenticate on a new session.

**Single account affected**

1. Revoke all active sessions of the account.
2. Revoke associated refresh token families.
3. Strengthen authentication requirements for the next login.
4. Audit changes to password, email, MFA, and recovery methods.
5. Consider temporarily locking the account if the attacker may still hold control.

**Multiple accounts or shared key exposed**

1. Trigger broad incident response procedures.
2. Invalidate all affected credentials.
3. If a signing key is exposed, reject tokens signed by that key and deploy a new key.
4. If the session store/database is compromised, evaluate all sessions and related data.
5. Pause exploited endpoints or flows if needed to prevent new session issuance.
6. Monitor login errors and system load during widespread revocation.

Do not merely send Set-Cookie to delete the cookie in the browser and consider the incident contained. Copied cookies can still be replayed unless revoked on the server.

### 5.3 Phase 2 — Evidence preservation

Before purging logs or resetting systems:

- Export auth/session audit logs for the relevant timeframe.
- Preserve CDN/WAF/reverse proxy logs.
- Record session fingerprints, request IDs, accounts, and timestamps.
- Save account, MFA, password, and role changes.
- Preserve alerts from EDR, SIEM, and error monitoring.
- Record collector, source, timestamp, and artifact checksums per evidence handling procedures.
- Restrict access to evidence and maintain an audit trail.

Do not collect raw cookies from a victim's browser without an approved forensic procedure. Never place credentials into tickets or logs to "prove" they were leaked.

### 5.4 Phase 3 — Root cause investigation

Check common exposure vectors:

- XSS or DOM injection in an origin holding sessions.
- Compromised third-party scripts, extensions, or dependencies.
- Cookies missing Secure or applications retaining active HTTP endpoints.
- Overly broad cookie Domain combined with subdomain takeover.
- Sessions/tokens appearing in URLs, Referer, analytics, or logs.
- Reverse proxies logging full Cookie headers.
- Backups, crash dumps, browser profiles, or endpoint malware.
- Session fixation due to missing ID rotation after login.
- Unrotated refresh tokens or missing reuse detection.
- Unauthorized access to signing keys or session store credentials.
- CSRF leading to unauthorized actions without the attacker needing to read the cookie.

Evaluate whether the cookie value was actually exfiltrated or if the attacker simply used the victim's browser to send requests. Both scenarios can produce similar actions while requiring different remediations.

### 5.5 Phase 4 — Eradication: eliminating the leak source

Examples:

- Patch XSS using contextual output encoding, safe DOM APIs, sanitizers, and CSP/Trusted Types.
- Remove or update compromised scripts/dependencies.
- Narrow cookie Domain and eliminate HTTP endpoints.
- Strip cookies/tokens from log pipelines and new backups.
- Reconfigure reverse proxies/WAFs not to log Cookie or Authorization headers.
- Fix session fixation by regenerating session IDs.
- Enable refresh token rotation and reuse detection.
- Rotate signing keys if genuinely exposed.
- Handle endpoint malware/extension compromise per IT/security procedures.

Do not merely erase traces while leaving the root cause intact. If XSS persists, newly issued sessions can be abused again.

### 5.6 Phase 5 — Recovery

Recover only after containment and eradication meet criteria:

1. Confirm old sessions are no longer accepted.
2. Confirm old keys/tokens are invalidated per scope.
3. Issue new sessions after appropriate authentication.
4. Require MFA/step-up authentication if risk is high.
5. Audit account permissions and recovery methods.
6. Verify data, transactions, and account changes.
7. Monitor for replay, login anomalies, and refresh-token reuse.
8. Monitor login, logout, and API error rates post-deployment.

Do not automatically force password resets in every case if only a single session cookie leaked with no evidence of password compromise. However, if credentials or MFA/recovery channels could be exposed, handle them according to incident scope.

### 5.7 Phase 6 — Closure and post-incident review

- Document timeline from detection to containment.
- Document count of affected accounts/sessions.
- Document confirmed unauthorized data/actions as well as unknowns.
- Document rotated or revoked keys/tokens.
- Document root causes and failed controls.
- Assess customer/regulator notification obligations per legal and organizational policy.
- Create action items with owners and deadlines.
- Update detection rules, runbooks, and drills.

Do not close the incident solely because alerts stopped. Verify no old credentials remain accepted and the leak source is resolved.

## 6. Revoking sessions on the server

### 6.1 Opaque sessions: revoking by session ID

In a session store, a record might look like:

~~~json
{
  "sessionFingerprint": "hmac-fingerprint",
  "userId": "user-123",
  "createdAt": "2026-11-22T08:00:00Z",
  "lastSeenAt": "2026-11-22T09:00:00Z",
  "expiresAt": "2026-11-22T17:00:00Z",
  "revokedAt": null,
  "authLevel": "mfa"
}
~~~

The server verifies the session exists, is not revoked, and has not expired on every authenticated request. Short-lived caching may be used, provided an invalidation mechanism fast enough for incident response exists.

### 6.2 Revoking a single session

~~~js
async function revokeSession(sessionId) {
  const fingerprint = fingerprintSessionId(sessionId);

  await sessionStore.update(
    { sessionFingerprint: fingerprint },
    {
      revokedAt: new Date(),
      revokeReason: "suspected-cookie-compromise"
    }
  );
}
~~~

Never log raw sessionId values. The fingerprint should use HMAC with a separate audit key rather than a plain hash if session IDs have lower entropy or offline guessing resistance is needed.

In real deployments, the HMAC key used for fingerprinting must persist reliably across restarts via a secret manager/KMS and have a rotation procedure. Never generate a fresh random key on every startup while sessions remain in the store, or the server will be unable to look up older fingerprints. Lookup keys and audit correlation keys can be separated.

### 6.3 Revoking all sessions for an account

~~~js
async function revokeAllUserSessions(userId, reason) {
  await sessionStore.updateMany(
    { userId, revokedAt: null },
    {
      revokedAt: new Date(),
      revokeReason: reason
    }
  );
}
~~~

If the application uses a session version or account auth epoch, incrementing the version invalidates all older sessions. Ensure every service checks the updated version and caches do not retain stale decisions too long.

### 6.4 Checking revocation on every request

Conceptual logic:

~~~js
async function authenticateRequest(request) {
  const sessionId = readSessionCookie(request);

  if (!sessionId) {
    return { authenticated: false };
  }

  const fingerprint = fingerprintSessionId(sessionId);
  const session = await sessionStore.findByFingerprint(fingerprint);

  if (
    !session ||
    session.revokedAt ||
    new Date(session.expiresAt).getTime() <= Date.now()
  ) {
    return { authenticated: false };
  }

  return {
    authenticated: true,
    userId: session.userId,
    sessionFingerprint: fingerprint
  };
}
~~~

This example illustrates the flow only. In this model, the session store indexes by HMAC fingerprint; raw session IDs are not stored in audit records. Production systems must validate session format, enforce time bounds, verify auth level, and handle race conditions between revocation and in-flight requests. If the design stores hashes/fingerprints rather than raw IDs, every lookup and revocation path must apply the exact same transformation.

### 6.5 In-flight requests at revocation time

Revocation blocks new requests, yet a request authenticated before revocation may still be executing. For sensitive operations:

- Re-check session/version right before commit if supported by the architecture.
- Use transactions and idempotency for financial operations.
- Cancel background jobs tied to the session when possible.
- Audit events occurring around and after revocation time.
- Define a clear maximum SLA from revocation trigger to propagation across all nodes.

## 7. Handling JWTs and refresh tokens

### 7.1 JWT access tokens are not revoked merely by deleting cookies

If the server validates only the JWT signature and expiry without querying session state, already-issued tokens remain valid until `exp`. Deleting the cookie from the browser does not invalidate copied tokens.

Options:

- Short access token lifetimes.
- `jti` denylist or token revocation store.
- Account/session version checked during authentication.
- Introspection endpoint for opaque tokens.
- Signing key rotation when the key is compromised, paired with invalidating older tokens per policy.

Each option carries trade-offs in latency, availability, and revocation immediacy.

### 7.2 Rotate signing keys only when justified

If a session cookie containing a JWT is stolen while the signing key remains secure, revoke the token/session via `jti`, session version, or denylist if supported. Rotating the signing key has broad impact and can log out all users.

If the signing key is compromised:

1. Identify the key ID (`kid`) and tokens signed by that key.
2. Issue a new key through the secret/key management process.
3. Stop trusting the compromised key; never keep it in the accepted key set merely to avoid logouts if attackers could forge new tokens.
4. Invalidate tokens signed by the old key.
5. Update all verifiers/services and caches.
6. Check token refresh, service-to-service, and downstream systems.
7. Audit secret manager access and the key exposure vector.

With asymmetric signing, a leaked private signing key is critical; while the public key is not secret, trust configurations must still be updated to reject the old key ID.

### 7.3 Refresh token rotation and reuse detection

Each time a refresh token is used, the server issues a new token and invalidates the old one. If the old token is reused, it may indicate the token family was copied.

Typical responses include:

- Marking the refresh-token family as compromised.
- Revoking the token family and associated session.
- Requiring fresh login.
- Recording an audit event with the token fingerprint, never the raw token.
- Checking the timestamp and client that reused the old token.
- Requiring re-authentication/MFA.

Do not continue accepting old tokens for an extended grace window after rotation if the goal is replay detection.

### 7.4 Cookies may hold refresh tokens

If a refresh token resides in an HttpOnly cookie, the server must revoke the corresponding token family or grant. Clearing the cookie on the client only stops that browser from sending it; an attacker with a copied token can still use it while the server accepts it.

## 8. Clearing browser-side cookies after revocation

### 8.1 Revoke on server first, expire cookie second

A response can instruct the browser to delete a cookie:

~~~http
Set-Cookie: __Host-session=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

For standard cookies, the name, Domain, and Path must match the scope of the cookie being cleared. Host-only cookies and Domain-scoped cookies can exist separately even with the same name.

For `__Host-session`, omit Domain and preserve `Path=/`. Verify cookie prefix constraints in target browsers.

### 8.2 Path is not a security boundary

Path helps browsers select which cookies to send by URL path, but Path must not be used to isolate untrusted apps on the same host. Same-origin apps can still interact through numerous other browser mechanisms. Use separate origins/sites when stronger isolation is required.

### 8.3 document.cookie cannot delete HttpOnly cookies

JavaScript cannot read or delete HttpOnly cookies via `document.cookie`. The server must send `Set-Cookie` with an appropriate expiry. Never ask users to run commands in the JavaScript console to clear sessions.

### 8.4 Clear-Site-Data has broad scope

A response may use:

~~~http
Clear-Site-Data: "cookies"
~~~

This header clears cookies within the domain scope applied by the browser, including potential impact across subdomains depending on implementation. It is a heavy hammer and can log users out of multiple applications on the same site.

Use only after assessing blast radius, browser support, and recovery requirements. It does not replace server-side revocation because copied cookies elsewhere can still be replayed.

### 8.5 Logout must invalidate the session on the server

A logout endpoint should:

1. Authenticate the current session.
2. Revoke the session in the server store.
3. Revoke the refresh token family if owned by the session.
4. Return `Set-Cookie` expiring the exact scope.
5. Never expose session identifiers in responses/logs.
6. Return a safe success state even if the session was already expired or revoked.

## 9. Investigating common root causes

### 9.1 XSS in an origin holding authentication cookies

Check:

- Stored, reflected, and DOM-based XSS.
- `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and `document.write`.
- Templates escaping for the wrong context.
- URL/script sinks and event handler strings.
- Dependencies or third-party scripts.
- CSP violations and reports.
- Trusted Types enforcement if enabled.

If XSS exists, determine what actions an attacker could execute despite HttpOnly cookies. Revoke related sessions, patch XSS, and assess accessed or modified data.

### 9.2 Overly broad cookie Domain

A `Domain=.example.com` cookie can be sent to many matching subdomains. If an old subdomain, CNAME, or tenant is taken over, the impact scope can be much larger than intended.

Remediation:

- Prefer host-only cookies.
- Use the `__Host-` prefix for sessions when compatible.
- Isolate user-generated content and sensitive apps onto separate sites.
- Audit DNS, CNAMEs, and subdomain inventory.
- Revoke sessions if cookies could have been sent to a compromised host.

### 9.3 Missing Secure attribute or active HTTP endpoints

Secure cookies are normally not sent by browsers over HTTP. However, if the application still allows HTTP, attackers may exploit downgrade attacks, mixed content, or insecure redirects depending on configuration.

Remediation:

- Move the entire application to HTTPS.
- Enable HSTS after verifying subdomains and rollout.
- Redirect HTTP to HTTPS at the edge.
- Never serve forms/login/session endpoints over HTTP.
- Verify the cookie `Secure` flag on actual responses, not just config code.

### 9.4 Cookies or tokens leaking into URLs

Do not place session IDs or refresh tokens in query strings, paths, or fragments for authentication. URLs can appear in browser history, Referer headers, analytics, reverse proxy logs, and screenshots.

If tokens are found in URLs:

1. Revoke all exposed tokens.
2. Identify which logs, analytics, and third parties received the URL.
3. Purge or restrict log access per retention policy.
4. Fix the flow to use appropriate cookies/headers.
5. Add an appropriate `Referrer-Policy` for sensitive data, without treating it as a substitute for removing tokens from URLs.

### 9.5 Logs, traces, and support tooling

Check whether logging middleware records entire request headers. Redact `Cookie`, `Set-Cookie`, `Authorization`, and token fields prior to logging. APM/tracing can also capture headers or bodies.

For incidents that have already occurred, determine who has log read access and whether credentials were copied to other systems. Delete records only per evidence/legal hold procedures; avoid destroying investigative evidence.

### 9.6 Endpoints infected with malware or malicious extensions

If a user's device is compromised, cookies can be extracted from the browser profile or used directly inside the browser. Coordinate with endpoint security to isolate/clean the device, revoke sessions, and audit new logins once the device is clean.

Never ask users to email their browser profile, cookie database, or raw cookies. Collect forensic artifacts via approved endpoint response workflows.

## 10. Hardening cookies and sessions post-incident

### 10.1 Minimum cookie configuration

Example for a session cookie on an HTTPS application:

~~~http
Set-Cookie: __Host-session=RANDOM_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Additional evaluations:

- Short Max-Age/Expires proportionate to risk.
- Server-side idle timeout and absolute timeout.
- No Domain attribute unless subdomain sharing is required.
- Cookie value contains no PII or business privileges.
- No session IDs in URLs.
- No cookies written to logs.

### 10.2 Idle timeout and absolute timeout

Idle timeout ends a session after an appropriate period of inactivity. Absolute timeout caps total session age even under continuous activity.

Timeouts should match sensitivity, risk, and UX. For sensitive actions, require re-authentication or step-up MFA rather than relying solely on an active session.

### 10.3 Rotate session IDs after authentication and privilege changes

After login, MFA, password change, or role elevation:

- Generate a new ID via CSPRNG.
- Bind the new ID to the user/session context.
- Revoke the old ID.
- Update the cookie.
- Audit the rotation event.
- Reject client-chosen session IDs.

### 10.4 Defense-in-depth CSRF protection

Because browsers automatically send cookies, session-based apps require proper CSRF defenses:

- `SameSite=Lax`/`Strict` tailored to flows.
- Session-bound CSRF tokens or properly designed double-submit mechanisms.
- `Origin`/`Referer` checks for unsafe methods where appropriate.
- Fetch Metadata such as `Sec-Fetch-Site` to supplement policy.
- Re-auth/step-up for sensitive actions.
- Never use GET to mutate state.

SameSite provides defense-in-depth. Same-origin XSS can bypass many client-side CSRF defenses; servers must still enforce authorization and input validation.

### 10.5 Do not hard-bind sessions to IP or User-Agent

IP and User-Agent are useful for detection, yet can change legitimately or be spoofed. Hard binding can lock out mobile users and fails to stop attackers sharing the same network/proxy.

Use these signals to elevate risk scores, trigger re-auth, or alert; never treat IP/UA as cryptographic proof of a device.

### 10.6 Session inventory and user controls

Provide a session management page displaying:

- Devices/sessions at a safe descriptive level.
- Creation and last-active timestamps.
- A button to revoke a single session.
- A button to log out all sessions.
- Alerts for new logins and MFA changes.
- Never display session IDs or raw cookies.

## 11. Lab: simulating server-side session revocation

The Node.js lab below creates an in-memory simulated session, issues a demo cookie, authenticates requests, and revokes the session on logout. The goal is to prove that copied cookies are rejected once the server marks the session revoked.

The lab has no real authentication, uses no real user accounts, and reads no browser cookies outside localhost. The lab cookie omits `Secure` so it can run over HTTP localhost; production must enable `Secure` and HTTPS.

### 11.1 Directory structure

~~~text
cookie-compromise-lab/
  server.mjs
~~~

### 11.2 Creating server.mjs

~~~js
import { createServer } from "node:http";
import { randomBytes, createHmac } from "node:crypto";

const sessions = new Map();
const auditKey = randomBytes(32);
const cookieName = "lab_session";
const maxAgeSeconds = 1800;

function fingerprint(sessionId) {
  return createHmac("sha256", auditKey)
    .update(sessionId)
    .digest("hex")
    .slice(0, 20);
}

function readCookie(req, name) {
  const raw = req.headers.cookie || "";
  const matches = raw.split(";").map(part => part.trim())
    .filter(part => part.startsWith(name + "="));

  // Reject duplicate cookie names to avoid parsing ambiguity in the lab.
  if (matches.length !== 1) return null;

  return matches[0].slice(name.length + 1);
}

function sendJson(res, status, body, headers = {}) {
  res.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    ...headers
  });
  res.end(JSON.stringify(body));
}

function authenticate(req) {
  const sessionId = readCookie(req, cookieName);
  if (!sessionId) return null;

  const sessionFingerprint = fingerprint(sessionId);
  const session = sessions.get(sessionFingerprint);
  if (!session) return null;
  if (session.revokedAt) return null;
  if (session.expiresAt <= Date.now()) return null;

  return { sessionFingerprint, session };
}

const server = createServer((req, res) => {
  const url = new URL(req.url || "/", "http://localhost:3000");

  if (req.method === "POST" && url.pathname === "/lab/login") {
    const sessionId = randomBytes(32).toString("base64url");

    const session = {
      userId: "demo-user",
      createdAt: Date.now(),
      expiresAt: Date.now() + maxAgeSeconds * 1000,
      revokedAt: null
    };

    sessions.set(fingerprint(sessionId), session);

    console.log("[session-created]", {
      fingerprint: fingerprint(sessionId),
      userId: session.userId
    });

    return sendJson(res, 201, {
      authenticated: true,
      note: "Demo session created; raw cookie is not logged."
    }, {
      "Set-Cookie":
        cookieName + "=" + sessionId +
        "; Path=/; HttpOnly; SameSite=Lax; Max-Age=" + maxAgeSeconds
    });
  }

  if (req.method === "GET" && url.pathname === "/lab/me") {
    const auth = authenticate(req);

    if (!auth) {
      return sendJson(res, 401, { authenticated: false });
    }

    return sendJson(res, 200, {
      authenticated: true,
      userId: auth.session.userId,
      expiresAt: new Date(auth.session.expiresAt).toISOString()
    });
  }

  if (req.method === "POST" && url.pathname === "/lab/logout") {
    const auth = authenticate(req);

    if (auth) {
      auth.session.revokedAt = Date.now();

      console.log("[session-revoked]", {
        fingerprint: auth.sessionFingerprint,
        reason: "logout"
      });
    }

    return sendJson(res, 200, {
      authenticated: false,
      revoked: Boolean(auth)
    }, {
      "Set-Cookie":
        cookieName + "=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0"
    });
  }

  if (req.method === "POST" && url.pathname === "/lab/revoke-all") {
    let count = 0;

    for (const session of sessions.values()) {
      if (session.userId === "demo-user" && !session.revokedAt) {
        session.revokedAt = Date.now();
        count += 1;
      }
    }

    return sendJson(res, 200, {
      revokedSessions: count
    });
  }

  if (req.method === "GET" && url.pathname === "/lab/admin") {
    const auth = authenticate(req);

    if (!auth) {
      return sendJson(res, 401, { error: "Session is invalid or revoked" });
    }

    return sendJson(res, 200, {
      result: "Authorized demo operation",
      userId: auth.session.userId
    });
  }

  return sendJson(res, 404, { error: "Not found" });
});

server.listen(3000, "localhost", () => {
  console.log("Cookie compromise lab: http://localhost:3000");
});
~~~

### 11.3 Running the lab

From the `cookie-compromise-lab` directory:

~~~bash
node server.mjs
~~~

Open another terminal. Use a dedicated cookie jar for the lab:

~~~bash
curl -i -c cookie-before-revoke.txt -X POST http://localhost:3000/lab/login
~~~

Check the session:

~~~bash
curl -i -b cookie-before-revoke.txt http://localhost:3000/lab/me
~~~

The endpoint returns `authenticated=true`. Simulate cookie theft by retaining the pre-revocation cookie jar in the lab environment. Never perform this with real cookies.

### 11.4 Revoking the session and testing replay

Send logout with the cookie jar:

~~~bash
curl -i -b cookie-before-revoke.txt -c cookie-after-logout.txt -X POST http://localhost:3000/lab/logout
~~~

Use the old cookie jar to simulate an attacker still holding a copied cookie:

~~~bash
curl -i -b cookie-before-revoke.txt http://localhost:3000/lab/me
~~~

The expected result is HTTP 401. The server rejects the session because the record has `revokedAt` set, even though the cookie value remains in the old cookie jar.

This is the core principle of containment: server-side revocation invalidates copied credentials.

### 11.5 Testing revoke-all

Create a new demo session, then call:

~~~bash
curl -i -X POST http://localhost:3000/lab/revoke-all
~~~

All previous demo cookies for user `demo-user` are rejected at `/lab/me`. The `revoke-all` endpoint has no authentication because the lab runs locally; never deploy a similar public endpoint without authorization and auditing.

### 11.6 Cleaning up the lab

- Stop the server with `Ctrl+C`.
- Delete the two demo cookie jars if no longer needed.
- Never use cookie jars from real applications in exercises.
- Never expose the lab server to a LAN or the Internet.

## 12. Time-based containment checklist

### 12.1 First 15 minutes

- [ ] Open incident record and note detection timestamp.
- [ ] Identify suspected compromised sessions/accounts.
- [ ] Revoke suspicious sessions on the server.
- [ ] If multiple sessions show indicators, revoke all sessions for the account.
- [ ] If keys/stores are exposed, activate broad incident procedures.
- [ ] Preserve auth/session audit logs.
- [ ] Never copy raw cookies/tokens into tickets or chats.
- [ ] Inspect sensitive actions around the exposure time.

### 12.2 Within the first hour

- [ ] Identify possible leak sources.
- [ ] Check XSS, Domain scope, TLS, logs, endpoint malware, and refresh-token reuse.
- [ ] Identify affected session/token families and downstream services.
- [ ] Revoke refresh tokens or keys if justified.
- [ ] Require re-authentication based on risk.
- [ ] Pause exploitable features if necessary.
- [ ] Assign owners for evidence, containment, and communication.

### 12.3 Within the first day

- [ ] Patch root cause and run regression tests.
- [ ] Verify all nodes/services reject old credentials.
- [ ] Verify new sessions are issued securely.
- [ ] Assess data viewed/modified/exported.
- [ ] Determine notification and retention obligations.
- [ ] Monitor for replay and refresh-token reuse.
- [ ] Prepare recovery support for users.

### 12.4 Post-incident

- [ ] Complete timeline and evidence index.
- [ ] Measure detection, containment, and recovery times.
- [ ] Verify cookie attributes on actual responses.
- [ ] Verify session rotation, expiry, and revocation.
- [ ] Audit log redaction across proxies/APM/SIEM.
- [ ] Update alerts and playbooks.
- [ ] Re-run cookie replay drills.
- [ ] Track action items to closure.

## 13. Troubleshooting and common mistakes

| Symptom | Possible cause | How to resolve |
|---|---|---|
| User logged out yet attacker retains access | Only cleared cookie client-side; session unrevoked | Invalidate session on server |
| Set-Cookie expired yet old session still works | Attacker copied the cookie | Revoke server-side; clearing cookies is insufficient |
| Only one subdomain compromised yet multiple apps affected | Cookie Domain too broad | Narrow scope, use host-only cookies, audit subdomains |
| HttpOnly enabled yet unauthorized actions occur | XSS sends same-origin requests with automatic cookies | Patch XSS, revoke sessions, and audit action logs |
| SameSite=Lax enabled yet session replayed from another machine | SameSite does not block bearer-token replay | Revoke token/session |
| JWT remains valid after logout | Verifier does not check revocation/version | Use jti denylist, session version, introspection, or short expiry |
| Signing key rotation logs everyone out | Key rotation has global scope | Assess blast radius and prepare rollout/re-auth |
| Session revoked yet some nodes still accept it | Cache or replication delay | Implement invalidation, version checks, and measure revoke propagation |
| Cookie deletion fails | Mismatched Domain/Path or HttpOnly | Send Set-Cookie with matching scope from server |
| Session IDs appear in logs | Proxy/APM logs raw Cookie header | Redact pipeline, assess who accessed logs |
| Frequent IP changes trigger false positives | VPN, NAT, mobile network, or roaming | Combine multiple signals; never rely solely on IP |
| Old refresh token still works | Rotation fails to revoke old token or lacks reuse detection | Revoke token family and test replay |
| Session fixation after login | ID not rotated after authentication | Generate new ID and revoke pre-login ID |
| Clear-Site-Data logs out multiple apps | Cookie scope broader than expected | Use carefully; prefer clearing exact cookie scope |

## 14. Post-remediation test matrix

| ID | Scenario | Expected outcome |
|---|---|---|
| C01 | Valid session accesses protected endpoint | HTTP 200 |
| C02 | Revoked session replayed | HTTP 401/unauthenticated |
| C03 | Expired session replayed | HTTP 401/unauthenticated |
| C04 | Logout then resend old cookie | Server rejects |
| C05 | Revoke all account sessions | All old sessions for account rejected |
| C06 | New login after revocation | Server issues new session ID |
| C07 | Pre-login session ID reused | Rejected after rotation |
| C08 | Cookie missing Secure on production HTTPS | Config test fails |
| C09 | Session cookie has HttpOnly | document.cookie cannot read cookie |
| C10 | Session cookie has chosen SameSite policy | Cross-site behavior matches design |
| C11 | Host-only cookie | Not sent to other subdomains |
| C12 | __Host- cookie | Secure, Path=/, and no Domain |
| C13 | Duplicate cookie names across Paths | Server handles ambiguity safely |
| C14 | Raw Cookie header passes through proxy log | Log is redacted |
| C15 | JWT jti revoked | Verifier rejects token |
| C16 | Signing key rotated | Tokens signed by compromised key rejected |
| C17 | Old refresh token replayed | Token family revoked per policy |
| C18 | Session version incremented | Older token/session versions rejected |
| C19 | XSS attempts to read HttpOnly cookie | Script cannot read cookie value |
| C20 | XSS sends same-origin request | Detection/mitigation active; HttpOnly not treated as sufficient |
| C21 | Cross-site CSRF request | Request blocked by designed defenses |
| C22 | In-flight request during logout | Sensitive actions verify state before commit if required |
| C23 | Session store replication delay | Revoke propagation stays within SLA |
| C24 | Cookie cleared with wrong Path/Domain | Test detects old cookie persists |
| C25 | User logs out/logs into different account | Retains no session or data from previous account |
| C26 | Incident evidence export | No raw cookies/tokens in artifacts |

## 15. Self-check questions

**Question 1.** Why is clearing cookies in the browser insufficient for handling a cookie compromise?

**Answer:** An attacker may have already copied the cookie. If the server still accepts the session ID, the attacker can still replay it. The session must be revoked on the server.

**Question 2.** Does HttpOnly prevent XSS from making authenticated requests?

**Answer:** No. HttpOnly stops JavaScript from reading cookies via `document.cookie`, yet browsers still attach cookies automatically to matching requests.

**Question 3.** Does SameSite prevent a cookie from being replayed from another machine?

**Answer:** No. SameSite primarily controls cookie transmission in cross-site contexts; it does not invalidate copied bearer credentials.

**Question 4.** When must all sessions for an account be revoked?

**Answer:** When there is evidence of account compromise, unknown session scope, an exposed refresh-token family, or a risk policy requirement. If only one isolated session is confirmed affected with certainty, that session can be revoked alongside increased monitoring.

**Question 5.** When should a signing key be rotated?

**Answer:** When the signing key is leaked or there is basis to believe an attacker can forge tokens. Exposure of a single JWT/session cookie does not automatically prove the signing key is compromised.

**Question 6.** How is session fixation prevented?

**Answer:** Generate a new session ID after authentication or privilege changes while revoking the old ID and rejecting client-chosen IDs.

**Question 7.** Why should raw session IDs never be logged?

**Answer:** Logs may be accessible to many people/systems. Raw session IDs in logs become replayable credentials; use HMAC fingerprints for correlation.

**Question 8.** What does refresh token reuse indicate?

**Answer:** It may indicate the old token was copied or a client retried incorrectly. Rotation systems must detect reuse and revoke the family per policy.

**Question 9.** Does Clear-Site-Data replace server-side revocation?

**Answer:** No. The header only instructs the browser to clear data within its applicable scope; copied cookies can still be used by an attacker.

**Question 10.** Why should IP/UA not be used as hard session bindings?

**Answer:** They can change legitimately and be spoofed. Use them as risk signals, not cryptographic proof of a client.

## 16. Hardening and readiness checklist

### Cookies and browser

- [ ] Session cookies have Secure in production.
- [ ] Session cookies have HttpOnly.
- [ ] SameSite selected per flow and CSRF threat model.
- [ ] Host-only cookies preferred; Domain omitted when unnecessary.
- [ ] `__Host-` prefix used where compatible.
- [ ] Path never treated as a security isolation boundary.
- [ ] No sessions/tokens placed in URLs.
- [ ] `document.cookie` not used to manage HttpOnly sessions.

### Session server

- [ ] Session IDs generated via CSPRNG with sufficient entropy.
- [ ] IDs rotated after login/MFA/privilege changes.
- [ ] Old IDs revoked upon rotation.
- [ ] Idle timeout and absolute timeout enforced.
- [ ] Single-session and all-account-session revocation supported.
- [ ] Session version or revocation store implemented properly.
- [ ] Propagation latency measured across nodes.
- [ ] Logout invalidates server-side sessions.

### Tokens and secrets

- [ ] Appropriate access token lifetime.
- [ ] `jti`/session version/introspection available if revocation is needed.
- [ ] Refresh token rotation and reuse detection active.
- [ ] Signing keys managed in secret manager/KMS.
- [ ] Emergency key rotation procedure exists.
- [ ] Key compromise leads to rejecting tokens signed by the leaked key.
- [ ] Unrelated secrets not rotated without justification.

### Detection and incident response

- [ ] Auth/session audit logs include correlation IDs.
- [ ] Raw Cookie, Set-Cookie, or Authorization headers not logged.
- [ ] Session fingerprints use HMAC with a dedicated key.
- [ ] Alerts configured for replay, impossible travel combined with other signals, and refresh-token reuse.
- [ ] Runbooks exist for single-session and global revocation.
- [ ] Evidence preserved before cleanup per legal/evidence policy.
- [ ] Procedures exist for assessing data access and notifying users.
- [ ] Post-incident action owners and deadlines tracked.

**Key takeaway:** Cookie compromise is a credential/session incident. Server-side revocation invalidates copied cookies; clearing browser cookies only cleans client-side storage. Identify exactly which sessions, token families, and keys are affected, preserve evidence without raw credentials, eliminate the leak source, and verify old replays no longer succeed.

## References

- [RFC 6265bis — Cookies: HTTP State Management Mechanism](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/)
- [MDN — HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies)
- [MDN — Set-Cookie header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — Session Hijacking Attack](https://owasp.org/www-community/attacks/Session_hijacking_attack)
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
- [OWASP — Cross Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP — JSON Web Token Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html)
- [MDN — Clear-Site-Data header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Clear-Site-Data)
- [MDN — Cookie prefixes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies#cookie_prefixes)
