# Token leak: detecting, containing, and recovering after token exposure

Tokens are authentication credentials or authorization artifacts used by an application to identify a session, user, client, or access privilege. In web applications, tokens can appear in cookies, browser memory, HTTP headers, callback URLs, logs, telemetry, source code, build artifacts, or cross-window messages. When a token falls into unauthorized hands, they can use it within the lifetime and privilege scope granted by the token.

Responding to a token leak requires pursuing two goals simultaneously: preventing continued use of the token and determining the scope of impact. Removing the token string from a visible location does not revoke granted privileges. Changing a user's password does not necessarily invalidate already-issued access tokens, refresh tokens, session cookies, or API keys. It is essential to identify the exact credential type, authentication mechanism, and server-side revocation capability.

This lesson establishes an incident response workflow for token leaks in web systems: identifying indicators, classifying tokens, preserving evidence, containment, revocation/rotation, investigating usage behavior, recovering service, and preventing recurrence. The content focuses on browser, origin, cookie, and web application boundaries.

## Learning objectives

After this lesson, you will be able to:

- Distinguish between session cookies, access tokens, refresh tokens, API keys, and authorization codes.
- Identify locations where tokens can be exposed within a browser application.
- Assess severity based on privileges, scope, lifetime, and usage evidence.
- Determine the containment sequence to prevent token abuse.
- Revoke sessions, refresh tokens, access tokens, and API keys through their corresponding mechanisms.
- Handle JWTs and stateless tokens when no direct revocation mechanism exists.
- Investigate access logs, audit logs, telemetry, and indicators of anomalous usage.
- Preserve evidence without continuing to spread secret values.
- Remediate leak sources across frontend, backend, CI/CD, logs, and third-party services.
- Audit cookies, storage, URLs, Referrer Policy, CSP, and postMessage.
- Build runbooks, checklists, and token leak response drills.

## 1. What is a token leak?

A token leak is a situation where a credential or bearer token is disclosed to an unauthorized person, system, or component. Anyone holding the token can use it as the authorized principal, depending on token type, audience, scope, lifetime, binding, and additional checks.

Examples:

- An access token is written to the browser console or frontend logs.
- A refresh token is stored in localStorage and extracted via XSS.
- A session cookie is sent to an unintended domain.
- An API key is committed to a public repository.
- A token appears in a URL and gets saved in browser history, proxy logs, or Referer headers.
- An authorization code is exposed in a callback URL or logs.
- A token is transmitted via postMessage to the wrong origin.
- Configuration files or source maps containing credentials are bundled into public resources.
- Screenshots, tickets, or customer support records contain unredacted tokens.

### 1.1 How a token leak differs from a password leak

Passwords are typically used to authenticate and obtain new tokens. An active token can grant direct access without knowing the password.

Therefore:

- Changing a password may not revoke current sessions.
- Revoking a session cookie does not necessarily revoke an independent refresh token.
- Revoking an access token does not necessarily revoke an API key.
- Deleting a token from a repository does not remove copies in forks, caches, logs, or Git history.
- An expired token can still be important evidence of how the leak occurred.

When responding, identify the actual credential exposed and any other credentials that could be created or accessed through it.

### 1.2 Exposure, compromise, and abuse

Distinguish between three states:

- **Exposure:** the token appeared in a location accessible to unauthorized parties.
- **Compromise:** credible evidence or basis exists indicating an unauthorized party gained control of the token.
- **Abuse:** the token was used to access resources or perform unauthorized actions.

All three states require evaluation. Seeing no suspicious requests does not prove the token went unused; logs may be incomplete or retention periods insufficient.

## 2. Classify tokens before taking action

Do not apply a single revocation procedure to every token type. Identify the issuer, subject, audience, scope, lifetime, and storage mechanism before choosing actions.

| Credential type | Purpose | Common revocation mechanism |
|---|---|---|
| Session cookie | Represents browser login session | Invalidate session on server, rotate session ID |
| Access token | Accesses APIs within a defined lifetime and scope | Revocation, denylist, introspection, or waiting for expiry if irrevocable |
| Refresh token | Requests new access tokens | Revoke token or entire token family/session |
| API key | Authenticates an application or integration | Disable key, generate new key, update consumers |
| OAuth authorization code | Exchanged for tokens in an OAuth flow | Typically single-use, short-lived; handle state and client |
| CSRF token | Prevents forged requests within a session or flow | Rotate session/token binding per design |
| Password reset token | Allows password reset | Invalidate token, complete or cancel reset flow |
| Signed URL | Grants time-limited access to a resource | Revoke object/policy if supported, rotate signing key, or wait for expiry |

### 2.1 Session cookies

Session cookies typically contain a session identifier. The server looks up the identifier to determine the session and login state.

If the cookie is exposed, the corresponding session must be invalidated on the server. Merely deleting the cookie in the user's browser does not stop a stolen copy from continuing to be sent from another device.

If the system uses self-contained session tickets, understand the validation and expiry mechanisms before declaring revocation complete.

### 2.2 Access tokens and refresh tokens

Access tokens typically have a scope, audience, and lifetime. A bearer token means any party holding the token can use it; never assume the request sender is the original logged-in user.

Refresh tokens can mint new access tokens over an extended period. When a refresh token is leaked, revoking only the current access token is insufficient if an attacker can still exchange the refresh token for new tokens.

If refresh token rotation is used:

- Revoke the exposed token.
- Inspect the related token family and session.
- Detect reuse of older refresh tokens.
- Revoke the family upon detecting reuse according to policy.
- Require the user to re-authenticate.
- Inspect access tokens issued from that refresh token.

### 2.3 API keys and service credentials

API keys may represent service accounts or integrations with broad privileges. Determine which consumers use the key, where it is stored, and how a replacement key can be issued.

For keys actively serving production, a controlled transition may be needed: create a new key, update consumers, verify operation, then disable the old key. If the key is actively exploited or highly privileged, prioritize immediate disabling and accept disruption proportionate to incident severity.

### 2.4 JWTs do not provide built-in revocation

JWT is a token format that can be signed and verified offline. The `exp` claim only indicates the expiration timestamp; it does not automatically provide a revocation mechanism.

Check:

- Issuer and audience.
- Expiration `exp` and issued-at `iat`.
- Subject and scope/role.
- Signing key and `kid`.
- Denylist or token version mechanisms.
- Whether verifiers check session state or only the signature.

Do not submit production JWTs to public decoder websites. JWT payloads are typically only Base64URL-encoded, not encrypted; they may contain sensitive information.

## 3. Paths through which tokens can be exposed in the browser

Web applications have many data handoff points. During investigation, reconstruct the path from where the token is generated to where it is stored, used, logged, or transmitted.

### 3.1 URLs, query strings, and fragments

Avoid placing bearer tokens or session identifiers in URLs whenever possible.

URLs can be stored in:

- Browser history.
- Web server, reverse proxy, and CDN access logs.
- Analytics and telemetry.
- Screenshots, clipboards, or support tickets.
- Referer headers sent to other resources or pages, depending on Referrer Policy and browser behavior.
- Error observability systems and session replay tools.

Risky pattern examples:

~~~text
https://app.example.test/callback?access_token=REDACTED
https://app.example.test/reset?token=REDACTED
~~~

If a token is found in a URL, audit logs and all systems receiving URLs. Stripping the query from the address bar after page load does not erase records created earlier.

OAuth authorization codes may appear in callback URLs per designed response modes. Codes must be single-use, short-lived, and bound to the client and PKCE where applicable; they must not be treated like long-lived access tokens.

### 3.2 localStorage and sessionStorage

Web Storage can be read by JavaScript running in the same origin. If XSS exists, malicious scripts can extract tokens from localStorage or sessionStorage.

Do not store refresh tokens or long-lived credentials in Web Storage if the architecture supports safer alternatives. Data in sessionStorage can still be read by same-origin JavaScript; the word "session" is not a security control against XSS.

### 3.3 Cookies

Cookies without `HttpOnly` can be read by JavaScript via `document.cookie`. Cookies with `HttpOnly` cannot be read by ordinary JavaScript, yet browsers still attach cookies according to cookie rules on matching requests.

HttpOnly reduces cookie extraction via XSS, but does not prevent XSS from performing actions on behalf of the user within an active session.

Sensitive cookie attributes to review:

- `Secure`: sent only over HTTPS.
- `HttpOnly`: prevents JavaScript from reading the cookie.
- `SameSite`: controls certain cross-site cookie sending contexts.
- `Path` and `Domain`: restricts transmission scope.
- Lifetime and rotation mechanisms.
- Server-side session invalidation.

### 3.4 Authorization headers and API clients

Access tokens are typically sent in headers:

~~~http
Authorization: Bearer REDACTED
~~~

Headers can be captured in frontend/backend debug logs, reverse proxies, API gateways, APM traces, HTTP client interceptors, error reports, HAR files, or network captures.

By default, Authorization headers and credential-bearing headers must be redacted from logs, traces, and shared artifacts.

### 3.5 postMessage and iframes

If a host sends a token using `postMessage` with a wildcard target origin, the data may reach a document no longer at the expected origin after window navigation.

When passing messages:

- Use an exact `targetOrigin`.
- Have the receiver verify `event.origin`.
- Have the receiver verify `event.source`.
- Send only minimal data.
- Do not send refresh tokens or long-lived secrets to widgets unnecessarily.
- Validate the message schema and handshake state.

Origin validation protects the messaging channel, but does not replace server-side authorization.

### 3.6 Source maps and frontend bundles

Source maps can expose source code and hardcoded values. Bundles can also contain tokens or API keys if the build pipeline injects secrets into frontend variables.

Any value sent down to the browser can be downloaded and analyzed by users. Never put server-side secrets in the frontend, even if variables are prefixed with "private" or used only on a rarely visited route.

If a token is bundled into a public artifact, treat the token as leaked and revoke/rotate it according to credential type. Removing map files or bundles from a CDN does not replace revoking the token.

### 3.7 Service workers, caches, and offline storage

Service workers can intercept requests and cache responses. Cache API, IndexedDB, or offline mechanisms can retain data containing tokens or sensitive responses.

Investigate:

- Which service workers are active.
- Which caches contain sensitive requests/responses.
- Whether IndexedDB and local databases hold credentials.
- Whether logic caches Authorization headers or URLs containing tokens.
- Whether responses carry appropriate `Cache-Control` headers.
- How long offline devices may retain copies.

Do not clear a user's cache and conclude the token is revoked. The server must still invalidate the credential.

### 3.8 Third-party scripts and extensions

Third-party scripts running in the document can access much of the data the page allows. Extensions with appropriate permissions can also observe or modify page content.

If a token appears in the DOM, global variables, or Web Storage, evaluate all same-origin and third-party scripts embedded on the page. Check dependency changes, tag managers, and extensions in the relevant environments.

## 4. Detection and incident confirmation

Do not wait for proof of unauthorized use before starting containment. However, verify sufficiently to avoid revoking the wrong credentials and causing widespread disruption.

### 4.1 Detection sources

Incidents may be detected via:

- Secret scanning in Git or CI.
- Alerts from cloud providers or API providers.
- Tokens appearing in logs or tickets.
- Users reporting unfamiliar logins.
- Audit logs showing unexpected actions.
- Multiple IPs or locations using the same session.
- Refresh token reuse.
- Anomalous requests to sensitive APIs.
- Reports from bug bounty programs or security researchers.
- Leak notifications from third-party services.

### 4.2 Verifying tokens without spreading them

Do not copy full tokens into chats, issues, emails, screenshots, or reports. When correlation is required:

- Keep evidence copies in an access-controlled vault.
- Redact most of the value.
- Use an appropriate fingerprint to correlate events.
- Record token type, issuer, subject, or key identifier if safely obtainable.
- Record detection timestamp and where it appeared.
- Restrict who can access raw evidence.

For high-entropy tokens, HMAC-SHA-256 with an internal investigation-only key can be used to generate a fingerprint. Do not use the fingerprint as a credential and never log the HMAC key.

### 4.3 Scoping the incident

Answer:

- Which user, service account, or application owns the token?
- Which issuer minted the token?
- What are the token's audience and scope?
- Is the token still valid?
- Can the token mint other tokens?
- Which systems hold copies?
- Who can access the exposed location?
- Is there evidence the token has been used?
- Do any related credentials also need rotation?

If the token type or scope cannot be determined, operate under conservative assumptions and escalate to the authentication system owner.

## 5. Severity assessment

Severity depends on token privileges and exposure level, not just string length or where it was found.

| Severity | Example | Response direction |
|---|---|---|
| Critical | Admin token or broad-privilege signing key publicly exposed; evidence of data access or system modification | Emergency containment, immediate revocation/rotation, broad investigation |
| High | Refresh token, sensitive account session, or production API key exposed outside controlled boundaries | Rapid revocation/rotation, audit behavior and related credentials |
| Medium | Scoped, short-lived access token exposed in a location with restricted access | Assess exposure, revoke if still valid, monitor usage |
| Low | Expired test token used only in lab with no access to real systems | Confirm scope, remove leak source, and document |

Do not downgrade severity just because a token has expired if it reveals a signing secret, issuance workflow, or internal structure. Likewise, do not inflate severity solely because a token is a JWT; evaluate actual privileges and usability.

### 5.1 Escalating factors

- Token is still valid and has a long lifetime.
- Token holds admin, write, billing, or sensitive data permissions.
- Token can mint other tokens.
- Token lacks a restricted audience.
- Token is public on the internet or in a public repository.
- Evidence of use from unusual IPs, devices, or user-agents.
- Token is shared across multiple services.
- No rapid revocation mechanism exists.
- Multiple copies exist in logs, caches, or artifacts.

### 5.2 Mitigating factors

- Token is expired and verifiers strictly reject expired tokens.
- Token is valid only in an isolated environment.
- Token has narrow scope and restricted audience.
- Credential was revoked before being accessed.
- Evidence shows the exposed location had strictly limited internal access.

These factors assist evaluation but do not replace verification.

## 6. Incident response workflow

The workflow should include an incident commander, identity/token owner, application owner, infrastructure operations, and communications lead. In a real incident, use approved communication channels; never transmit tokens over messaging channels.

~~~mermaid
flowchart TD
    A["Detect potentially leaked token"] --> B["Verify token type and scope"]
    B --> C["Preserve redacted evidence"]
    C --> D["Assess privileges and usability"]
    D --> E["Containment: revoke or disable"]
    E --> F["Rotate credentials and fix leak source"]
    F --> G["Investigate logs and usage behavior"]
    G --> H["Recover and verify"]
    H --> I["Post-incident monitoring"]
    I --> J["Post-incident review"]
~~~

### 6.1 Logging and opening the incident

Record detection time, reporter or alerting system, exposure location, suspected token type, application, environment, owner, and issuance/expiry timestamps if known.

Use the incident ID to link tickets, logs, and evidence. Never put intact tokens in ticket titles or descriptions.

### 6.2 Verification and evidence preservation

Before deleting artifacts or rewriting history, save necessary evidence in a restricted-access vault. Evidence should include source, timestamp, commit/release, metadata, and redacted values or fingerprints.

Do not delay revoking a high-privilege token just to finish collecting full evidence. Quickly capture essential metadata, then execute containment commensurate with risk.

### 6.3 Containment

Select actions that block token usage immediately:

- Disable the exposed API key or credential.
- Revoke the session or refresh token.
- Invalidate the token family or all related sessions.
- Add a denylist entry for the specific token if supported by the architecture.
- Pause the compromised integration.
- Block access to public artifacts containing secrets.
- Narrow scopes or temporarily disable affected functionality.
- Revoke service account permissions if needed.

Containment must account for user and service impact. For admin tokens or tokens with evidence of exploitation, prioritize stopping unauthorized access over maintaining integration continuity.

### 6.4 Rotating credentials

After revoking or disabling old credentials:

- Generate new credentials from the issuer or secret manager.
- Update consumers and deployments.
- Verify consumers are using the new credentials.
- Disable old credentials across all issuance points.
- Verify no old copies are still accepted.
- Monitor authentication errors and failed requests.

Never put new credentials into tickets, source code, or command history. Use a secret manager or approved secret distribution mechanism.

### 6.5 Investigating usage

Search for activity from when the token could have been exposed until revocation took effect:

- Successful requests to sensitive APIs.
- Unusual logins or refreshes.
- Changes to permissions, email, MFA, or account info.
- Creation of new API keys or service credentials.
- Data exports or reads.
- Changes to configuration, webhooks, or callback URLs.
- Unexpected downloads of artifacts, files, or data.
- Actions originating from related sessions or tokens.

Use logs from the issuer, API gateway, application, and target systems. Synchronize timestamps across sources to build a timeline.

### 6.6 Eradication and fixing the leak source

Identify the root cause and eliminate the leakage path:

- Remove secrets from frontend and build configurations.
- Fix log redaction.
- Remove tokens from URLs or telemetry.
- Update postMessage targetOrigin and validation.
- Move credentials to a secret manager.
- Fix repository and artifact storage permissions.
- Remove unnecessary third-party scripts.
- Fix XSS or vulnerabilities enabling token reading.
- Clear caches and public artifacts after preserving evidence.
- Update secret scanning rules.

If a token appeared in Git history, handle repository history and forks/mirrors per policy. Rewriting history does not revoke credentials; revocation/rotation remains mandatory.

### 6.7 Recovery and verification

After rotation:

- Test login and refresh flows.
- Verify API clients use the new credentials.
- Verify old tokens are rejected.
- Verify old sessions no longer work.
- Verify service-to-service integrations.
- Verify logs no longer record secrets.
- Check CDNs, caches, buckets, and public artifacts.
- Monitor alerts and dashboards post-deployment.

Do not close the incident simply because the new token works. Prove that the old token is no longer accepted and the leak source has been resolved.

## 7. Revocation by token type

### 7.1 Session cookies and server-side sessions

With a server-side session store, locate the session by a safely matched identifier, then mark it revoked or delete it. If lookup by raw token is unsupported, use a pre-designed lookup/fingerprint.

Consider:

- Invalidating the exposed session.
- Revoking all sessions for the account if the specific session cannot be isolated.
- Rotating session IDs after login or privilege changes.
- Requiring re-authentication.
- Checking remember-me cookies and persistent login tokens.
- Revoking sessions on other devices if required by policy.

If using cookies containing self-validating signed/encrypted tickets, determine how the server verifies tickets and how revocation works by key, version, or session epoch.

### 7.2 Refresh token rotation

A solid rotation design issues a new refresh token on each use and marks the old token as used. If an old token is reused, the system can detect theft and revoke the token family.

When handling a leak:

1. Identify the token family and related subject.
2. Revoke the leaked refresh token.
3. Revoke descendant tokens if any exist.
4. Revoke related access tokens if a mechanism exists.
5. Inspect reuse events and issuance timestamps.
6. Require re-authentication.
7. Check associated devices and sessions.

Do not merely delete the refresh token from browser storage. Copies held by an attacker remain usable unless revoked by the issuer.

### 7.3 Opaque access tokens

If the access token is an opaque reference token, resource servers can call an introspection endpoint or query state at the issuer.

Revoke the token at the issuer and verify resource servers actually check the updated state. Introspection caching can keep tokens accepted for a window; know the TTL and invalidation mechanism.

### 7.4 JWT access tokens

Offline-verified JWTs are difficult to revoke individually. Options include:

- Shortening access token lifetimes to limit the usage window.
- Using a denylist by `jti` or fingerprint until `exp`.
- Checking session/token version on the server.
- Using introspection instead of signature-only verification when rapid revocation is needed.
- Rotating the signing key if compromised, while removing the old key from all verifiers.
- Revoking refresh tokens to prevent minting new access tokens.

Signing key rotation can affect all tokens signed by that key. Perform it only after assessing scope, key rotation procedures, and verifier transition time. If verifiers still accept the old key, rotation has not achieved revocation.

### 7.5 API keys

When an API key is leaked:

1. Identify the owner, consumers, and scope.
2. Check logs by key identifier or fingerprint.
3. Create a new key if service continuity is required.
4. Distribute the new key via secret manager.
5. Verify all consumers have switched.
6. Disable the old key.
7. Verify requests using the old key are rejected.
8. Check whether the key was used to create other credentials.

For admin keys or keys with exploitation evidence, immediate disabling may be required even if it disrupts service.

### 7.6 OAuth authorization codes

Authorization codes are typically short-lived and single-use. If a code is leaked:

- Identify the client, redirect URI, and transaction.
- Check whether the code has already been redeemed.
- Cancel the transaction or authorization grant if supported by the issuer.
- Verify state and PKCE binding.
- Revoke tokens issued from the code if needed.
- Check callback URLs and logs that stored the code.

Do not treat a single-use code as harmless if it was redeemed before expiring.

### 7.7 CSRF and password reset tokens

CSRF tokens are usually tied to a session or request flow. If leaked, assess whether an attacker can combine them with cookies/sessions or page content to submit requests. Rotate the session or CSRF token per design.

Password reset tokens can allow account takeover. Invalidate the leaked token, verify whether it was used, and review password/MFA changes after the exposure timestamp.

## 8. Investigating logs and indicators of unauthorized use

Investigations must focus on behavior and metadata without collecting additional secrets.

### 8.1 Timeline

Construct a timeline containing these milestones:

- Token issued.
- Token first appeared in exposed location.
- Exposed location became public or accessible.
- First use of token after exposure.
- First sensitive action.
- Time of detection.
- Time revocation was requested.
- Time revocation took effect across all verifiers.
- Time rotation completed.
- Time leak source was remediated.

Distinguish between UTC and local timezones. Document log sources and any clock skew.

### 8.2 Anomalous indicators

Depending on the system, check for:

- New IPs or ASNs.
- Different User-Agents or client fingerprints.
- Geographic locations inconsistent with normal behavior.
- Multiple devices using the same session.
- Sudden spikes in request volume.
- Access to previously unused endpoints.
- Profile, MFA, or permission changes.
- Refresh token reuse.
- API key used from unfamiliar environments.
- Token used after user logout.
- Requests continuing to succeed after expected revocation time.

IPs and User-Agents can legitimately change due to VPNs, NAT, mobile networks, or browser updates. Never conclude compromise based on a single signal alone.

### 8.3 Logs must support investigation without storing tokens

Record useful fields:

- Protected credential identifier or fingerprint.
- Issuer, subject, client, and audience where appropriate.
- Scope or permission group.
- Issuance, expiration, and revocation timestamps.
- Request ID, route, action, and outcome.
- IP/ASN or browser family per policy.
- Release, environment, and service owner.

Redact:

- Authorization headers.
- Cookie headers.
- Refresh tokens.
- Password reset tokens.
- OAuth codes.
- Secrets in query strings.
- Full API keys.
- Request/response bodies containing credentials.

Never log raw tokens "for easier debugging." When correlation is needed, use non-secret identifiers or keyed fingerprints.

### 8.4 Identifying actions taken after token use

If unauthorized requests occurred, determine which data or resources were accessed or modified:

- Data read or exported.
- Accounts modified.
- Permissions elevated.
- New keys or tokens created.
- Webhooks or callbacks modified.
- Transactions or payments created.
- Files uploaded or downloaded.
- Other services accessed using the leaked credential.

Assess lateral movement as well: a token might access other services or mint new credentials.

## 9. Remediating leak sources in web applications

### 9.1 Avoid storing long-lived tokens in Web Storage

If the architecture requires the browser to hold session state, consider `HttpOnly`, `Secure`, and appropriate `SameSite` cookies. Cookies are sent automatically with requests, so properly designed CSRF protection is required.

If holding access tokens in memory, still assess XSS and refresh flows. No client-side storage completely eliminates XSS risk.

### 9.2 Secure cookie configuration

Example response:

~~~http
Set-Cookie: __Host-session=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Attributes to understand:

- `Secure`: sent only over HTTPS.
- `HttpOnly`: JavaScript cannot read the cookie.
- `SameSite=Lax`: restricts certain cross-site requests, though it does not replace CSRF protection.
- `__Host-` prefix: requires Secure, Path=/, and no Domain attribute in browsers supporting this rule.

Select SameSite based on application flows. OAuth callbacks or cross-site integrations may require specific designs; never weaken cookie attributes arbitrarily just to make a flow work.

### 9.3 Do not put tokens in URLs

Use Authorization headers or cookies/sessions depending on architecture. For OAuth, use the authorization code flow with PKCE where applicable. Configure an appropriate Referrer Policy to reduce the chance of URLs containing data being forwarded, but do not treat Referrer Policy as a substitute for keeping tokens out of URLs.

### 9.4 Redact logs and telemetry

Configure redaction across multiple layers:

- Frontend loggers.
- Backend loggers.
- Reverse proxies.
- API gateways.
- APM and distributed tracing.
- Error monitoring.
- Analytics.
- CI/CD output.
- Support tooling.

Redaction must apply to headers, query parameters, cookies, and bodies. Test with mock fixtures to confirm secrets are masked before data leaves the process.

### 9.5 Fix XSS and control scripts

If tokens were stolen via XSS:

- Identify sources and sinks.
- Fix output encoding or DOM APIs.
- Remove unnecessary innerHTML usage.
- Use an appropriate sanitizer when rendering rich HTML is required.
- Deploy CSP with nonces/hashes and strict script sources.
- Consider Trusted Types.
- Review third-party scripts and tag managers.
- Revoke tokens/sessions that could have been read while the vulnerability existed.

HttpOnly reduces cookie reading by JavaScript, but XSS can still send requests on behalf of the user. Thus, fix both the XSS and revoke credentials that may have been abused.

### 9.6 Control postMessage

If tokens leaked via cross-window communication:

- Identify which message types carry tokens.
- Check targetOrigin on the sender.
- Check event.origin and event.source on the receiver.
- Never use wildcards for secrets.
- Minimize payloads to essential data.
- Validate schema and handshake state.
- Consider MessageChannel with restricted capabilities.
- Revoke tokens sent erroneously.

Do not assume that changing the origin allowlist revokes tokens already sent to the wrong origin.

### 9.7 Audit source maps and artifacts

Audit public bundles, public source maps, build artifacts, release archives, static hosting, CDNs, object storage, container images, package registries, backups, and caches.

Remove credentials from source code, build variables, and artifacts. Use a secret manager for server-side secrets; frontend builds must receive only values safe for public distribution.

### 9.8 Caches and sensitive responses

Responses containing tokens or authentication data require appropriate cache policies. For sensitive responses, consider `Cache-Control: no-store` per endpoint semantics.

Check browser caches, service workers, CDNs, and reverse proxies. `no-store` does not delete copies saved before the header was applied.

## 10. Planning rotation without unintended disruption

Not every credential can be swapped immediately without affecting the system. Distinguish when overlap is viable versus when immediate disabling is mandatory.

### 10.1 Rotation with overlap

For service keys or signing keys, a period where two keys are valid simultaneously may be needed:

1. Generate the new key.
2. Distribute the new key to consumers.
3. Confirm traffic uses the new key.
4. Monitor errors and unmigrated consumers.
5. Disable the old key.
6. Confirm the old key is rejected.

Use overlap only when there is no evidence of active exploitation and the overlap window is strictly bounded. If a high-privilege credential is public, prolonged overlap gives attackers extra time.

### 10.2 Emergency rotation

When there is evidence of unauthorized use or very high-privilege tokens:

- Disable/revoke immediately.
- Accept necessary disruption.
- Generate new credentials after determining scope.
- Distribute through approved secret channels.
- Restore consumers one by one and verify.
- Monitor behavior of the old credential after revocation.

Do not keep an old token active just because one service has not yet updated without an explicit risk decision.

### 10.3 Verify all verifiers

A system may have multiple API gateways, regions, caches, or resource servers. Revocation at the issuer may not take effect immediately everywhere.

Check:

- Token introspection caches.
- JWT verifiers and key caches.
- Session store replication.
- CDN or gateway caches.
- Workers/background services.
- Mobile/backend consumers.
- Fail-open behavior when the issuer is unreachable.

Record when revocation actually takes effect globally, not just when the revoke API returns success.

## 11. Communication and incident management

Token leak incidents often span multiple teams. Information should be shared on a need-to-know basis.

### 11.1 Incident record contents

A record should include:

- Incident ID.
- Severity and status.
- Token type and owner.
- System, environment, and scope.
- Exposure location.
- Detection time and exposure window.
- Redacted evidence.
- Revocation/rotation actions and actors.
- Scope of suspicious activity.
- Leak source and remediation measures.
- Post-containment verification status.
- Risk decisions and rationale.

Never put raw tokens into incident records. Use a secret store or controlled evidence vault if originals must be kept for investigation.

### 11.2 Notifying users or partners

When an incident affects customer accounts or data, coordinate with responsible teams to determine message content and timing.

Communications should state the affected credential or session type at an appropriate level, protective actions taken, steps users must take, how to obtain support via official channels, and what has been verified.

Do not claim there was no unauthorized access when logs are insufficient to conclude that. Never send tokens or ask users to send tokens via email/chat.

## 12. Token leak testing and drills

Perform drills in a lab or approved environment. Use mock tokens, never production credentials.

### 12.1 Token-in-logs drill

Create a fixture with a mock Authorization header. Run it through logger and APM tests. Confirm output contains only redacted values and no intact token.

### 12.2 Token-in-URL drill

Create a lab callback with a mock query parameter. Inspect web server, reverse proxy, analytics, and error monitoring. Confirm tokens do not appear in logs or unintended Referer headers.

### 12.3 Token-in-Web-Storage drill

Place a mock token in localStorage. Simulate a same-origin script reading the data to demonstrate XSS impact. Then test an alternative architecture and confirm tokens are no longer in Web Storage. Never run payloads against production apps.

### 12.4 Session revocation drill

Issue a test session, copy the mock cookie into a second browser profile in the lab, then revoke the session on the server. Confirm neither profile can continue using the session.

### 12.5 Refresh token reuse drill

Use a test refresh token, perform rotation, then retry the old token. Confirm the server detects reuse and handles the token family per policy.

### 12.6 API key rotation drill

Create two test keys. Migrate consumers to the new key, disable the old key, and confirm requests using the old key are rejected across all environments.

### 12.7 JWT revocation drill

Use a test JWT with `jti` and `exp`. Test a denylist or session version. Confirm verifiers reject the token before expiration. If rotating signing keys, verify every verifier stops accepting the old key.

### 12.8 postMessage leak drill

Create a host and iframe on two local origins. Intentionally send a mock token using a wildcard in the lab, navigate the iframe, and observe the risk. Then fix targetOrigin and receiver validation, confirming the token is sent only to the intended context.

### 12.9 XSS containment drill

Use a lab app with a simulated XSS and valueless token. Verify the workflow: identify sink, revoke token, fix code, deploy, re-test, and monitor. Never use real tokens to demonstrate exfiltration.

## 13. Token leak response checklist

### On detection

- [ ] Open incident and record detection timestamp.
- [ ] Identify token type, issuer, owner, and environment.
- [ ] Identify scope, audience, lifetime, and ability to mint other credentials.
- [ ] Record exposure location and who could access it.
- [ ] Preserve redacted metadata/evidence.
- [ ] Do not put raw tokens in tickets, chats, emails, or logs.
- [ ] Assess severity based on privileges and usability.

### Containment

- [ ] Revoke or disable the exposed credential.
- [ ] Revoke related sessions/token families if needed.
- [ ] Prevent refresh tokens from minting new tokens.
- [ ] Disable compromised API keys or service credentials.
- [ ] Check caches and time for revocation to take effect.
- [ ] Evaluate related credentials and privileges that may have been escalated.
- [ ] Monitor errors and user/service impact.

### Investigation

- [ ] Build timeline from issuance to revocation.
- [ ] Inspect issuer, gateway, application, and resource server logs.
- [ ] Search for anomalous requests and sensitive actions.
- [ ] Check changes to permissions, MFA, API keys, and webhooks.
- [ ] Determine what data was read, modified, or exported.
- [ ] Check if the token was used to mint other credentials.
- [ ] Document log limitations and periods with missing data.

### Remediation and recovery

- [ ] Rotate credentials via secret manager.
- [ ] Update consumers and verify new credentials.
- [ ] Confirm old credentials are rejected across all verifiers.
- [ ] Fix leak source in frontend, backend, CI/CD, or third parties.
- [ ] Redact logs, telemetry, traces, and support tooling.
- [ ] Inspect URLs, storage, cookies, service workers, and caches.
- [ ] Inspect bundles, source maps, artifacts, and repositories.
- [ ] Check XSS, postMessage, and points injecting tokens into the DOM.
- [ ] Verify login/refresh flows after recovery.
- [ ] Monitor for anomalous activity post-incident.

### Post-incident

- [ ] Finalize timeline and impact scope.
- [ ] Document root causes and contributing factors.
- [ ] Update secret scanning and log redaction.
- [ ] Add revoke/rotate tests to pipeline.
- [ ] Update runbooks and owners.
- [ ] Define action items, owners, and deadlines.
- [ ] Share lessons learned on a need-to-know basis.

## 14. Mistakes to avoid

### 14.1 Only deleting the token from the exposed location

Removing the string from Git, logs, or a web page does not invalidate copies. Revocation/rotation must happen at the issuer or token-verifying system.

### 14.2 Only changing the password

Session cookies, refresh tokens, and API keys may remain active after a password change. Check revocation policies by account and per credential type.

### 14.3 Only revoking the access token

Refresh tokens can mint new access tokens. Revoke the token family or related session according to the issuer's mechanism.

### 14.4 Assuming JWT expiration is enough

Tokens may have long lifetimes and verifiers may not check denylists. Determine actual expiration time, revocation capabilities, and token privileges.

### 14.5 Sending tokens to online analysis tools

Do not paste production JWTs, cookies, or API keys into public decoder websites, paste services, or unapproved tools. Data may be stored or shared.

### 14.6 Putting tokens in incident tickets for easy correlation

Tickets often have broad access and long retention. Use fingerprints or non-secret identifiers.

### 14.7 Deleting logs before investigating

Logs can provide evidence of when and how the token was used. Preserve necessary records under access control, then handle sensitive data per policy.

### 14.8 Rotating keys while still accepting old keys

If verifiers still trust old keys or caches are stale, rotation is incomplete. Check every region and consumer.

### 14.9 Relying on HttpOnly to conclude XSS cannot abuse sessions

HttpOnly stops JavaScript from reading cookies, yet XSS can send requests from a browser holding the cookie. XSS must still be fixed and unauthorized actions investigated.

### 14.10 Relying on CORS to protect tokens

CORS is not a revocation or secret-management mechanism. Tokens exposed via logs, URLs, bundles, or storage still require handling by credential type.

### 14.11 Failing to check related credentials

A leaked token may create other refresh tokens, API keys, or sessions. Trace credential issuance paths and revoke unauthorized derived credentials.

### 14.12 Closing the incident as soon as login works

Successful login does not prove old tokens are revoked, logs are clean, or attackers lack access. Verify every recovery criterion.

## 15. Self-check questions

**1. What is a token leak?**

It is the disclosure of a credential or bearer token to an unauthorized person or system, potentially enabling the use of privileges granted to that token.

**2. Why does changing a password not always resolve a token leak?**

Session cookies, access tokens, refresh tokens, and API keys can have lifecycles and revocation mechanisms independent of the password.

**3. Why are refresh token leaks often severe?**

Refresh tokens can mint new access tokens, extending access after the current access token expires.

**4. Do JWTs natively support revocation?**

No. JWTs can be verified offline; a denylist, token version, introspection, or appropriate key rotation is needed to revoke before `exp`.

**5. Does HttpOnly prevent all XSS impacts?**

No. It prevents JavaScript from reading cookies, yet XSS can still execute requests within an active browser session.

**6. Why should tokens not be placed in URLs?**

URLs can be recorded in browser history, logs, telemetry, Referer headers, or screenshots and copied across multiple systems.

**7. Why is deleting a token from Git insufficient?**

Copies in clones, forks, caches, and logs may still exist; an exposed token must be revoked or rotated.

**8. What should be investigated after revocation?**

Timeline, requests using the token, sensitive actions, permission changes, accessed data, and any other credentials that could have been minted from that token.

**9. Why must all verifiers be checked after rotation?**

Gateways, regions, services, and caches may keep accepting old credentials if revocation state or new keys have not propagated.

**10. When can an incident be closed?**

When old credentials are no longer accepted, the leak source is fixed, impact scope has been assessed, systems are verified, and follow-up actions have clear owners.

## Key takeaways

A token leak is an access-control incident, not merely exposure of a string of characters. Determine the token type, issuer, scope, audience, lifetime, and ability to mint other credentials before selecting actions. Prioritize containment via server-side revocation or disabling at the authentication layer; then rotate credentials, investigate usage behavior, and fix the leak source. Changing a password or deleting a visible token does not revoke active copies. In browser applications, check URLs, cookies, Web Storage, logs, postMessage, source maps, service workers, and XSS. Only close the incident once old tokens are rejected across all relevant verifiers and the leak source is remediated.

## References

- [OWASP: Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [OWASP: Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP: JSON Web Token Cheat Sheet for Java](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html)
- [OWASP: OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
- [OWASP: Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html)
- [OWASP: Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [RFC 6750: OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009: OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 9700: Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [MDN: Set-Cookie header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [MDN: Referrer-Policy header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy)
