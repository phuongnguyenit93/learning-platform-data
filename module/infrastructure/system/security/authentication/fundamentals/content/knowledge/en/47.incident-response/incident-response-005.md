# Token compromise: Detecting and responding when tokens are exposed or hijacked

Token compromise occurs when an unauthorized actor obtains, uses, or forges a token representing an identity, login session, or access privilege. Tokens can be stolen from browsers, applications, logs, source code repositories, or deployment systems; they can also be replayed, abused after user authentication, or forged when an issuer's signing key is exposed.

In authentication systems, tokens typically sit between identity verification and resource access. Consequently, changing a password does not always end the incident: an exposed access token, refresh token, session cookie, or API key can continue functioning independently of the original password. Proper response must identify **which token is affected, who issued it, what the token allows, which resources accept it, and which revocation mechanisms actually take effect**.

This lesson focuses on detecting, scoping, revoking, and recovering after a token is compromised; it does not replace an organization's overarching incident response process.

## Learning Objectives

After this lesson, learners can:

- Distinguish access tokens, refresh tokens, ID tokens, session cookies, API keys, authorization codes, and recovery tokens.
- Explain why bearer tokens can be reused by anyone possessing them.
- Formulate hypotheses about leak paths and assess blast radius based on issuer, audience, subject, scope, lifetime, and effective permissions.
- Choose appropriate containment: revoking tokens, terminating sessions, revoking grants, rotating API keys, or replacing signing keys.
- Preserve evidence without exposing additional authentication secrets.
- Safely restore access and add controls to reduce recurrence risk.

## 1. What Is a Token and Why Is Exposure Dangerous?

A token is a system-issued or system-generated value representing a privilege, a session, a verified identity, or an ongoing authentication transaction. Depending on design, a token may be an opaque random string, a signed JWT, a session cookie, an API key, or a time-limited assertion.

The most important point when responding is: **not all tokens have the same semantics or privilege scope**.

| Token / Artifact Type | Common Purpose | Consequence if Compromised |
|---|---|---|
| Access token | Call APIs within a given audience and scope | Attacker can invoke authorized APIs until the token expires or is revoked |
| Refresh token | Obtain new access tokens without re-authenticating | Can maintain long-lived access; high risk without rotation and reuse detection |
| Session cookie | Represent a logged-in session in a browser | Attacker can hijack the session without knowing the password |
| ID token | Convey user authentication info to an OIDC client | Can cause identity confusion or wrongful login if validated improperly; not meant as an API access token by default |
| API key / service token | Authenticate applications, integrations, or workloads | Can open system or data access under the service account's privileges |
| Authorization code | Complete an OAuth/OIDC flow | Can be exchanged for tokens if still valid and bindings like PKCE are not properly enforced |
| Password-reset / enrollment token | Allow password reset or authentication factor registration | Can take over an account or alter authentication methods |
| Signed assertion | Convey a signed statement between systems | Can be replayed or forged if signature, audience, expiry, and replay protection are not checked |

### 1.1. Bearer Tokens vs. Sender-Constrained Tokens

With a **bearer token**, usage rights belong to whoever possesses the token value. Servers typically cannot tell whether the sender is the original device or user. If copied, an attacker can replay the token from another device.

With sender-constrained tokens, using the token additionally requires proof of possession of a corresponding key or certificate. Examples:

- mTLS-bound access tokens bound to a client certificate.
- DPoP requiring the client to generate a proof bound to a key and request.

This binding reduces the value of a standalone stolen token, though it does not eliminate all risk: devices or private keys can still be compromised; proofs must still be properly validated with replay protection.

### 1.2. Opaque Tokens and JWTs

- **Opaque tokens** do not carry directly readable claims; resource servers typically must introspect the token or query state at the issuing system.
- **Signed JWTs (JWS)** usually have readable payloads. The signature verifies integrity and issuer, not payload confidentiality.
- **Encrypted JWTs (JWE)** provide encryption per configuration, yet still require verifying issuer, audience, lifetime, and usage policy.

Never conclude a JWT is safe merely because it is signed. A stolen JWT can still be replayed if it is a bearer token and still valid. The `jti` claim only identifies the token; it does not automatically provide revocation unless resource servers check a denylist or corresponding state.

### 1.3. Access Tokens Are Not ID Tokens

In OpenID Connect:

- An ID token is intended for the client to confirm authentication results and user identity. The client must verify signature, issuer, audience, lifetime, nonce when applicable, and relevant OIDC rules.
- An access token is intended for resource servers/APIs. APIs must validate the token against their own contract, especially issuer, audience, scopes/permissions, and lifetime.

Never use an ID token as an access token merely because both are JWTs. Accepting the wrong audience can turn a misconfiguration into an unauthorized access path.

## 2. Trust Boundary Model and Token Lifecycle

To investigate token compromise, model the token's path across trust boundaries:

1. **Identity provider / authorization server** verifies the user or client, then issues the token.
2. **Client** receives and stores the token, such as a web app, mobile app, CLI, or workload.
3. **Resource server** receives the token and decides whether to allow access.
4. **Storage and operational systems** may inadvertently record tokens in logs, telemetry, crash dumps, backups, or support systems.
5. **Revocation and session management systems** manage session state, refresh tokens, grants, API keys, or signing keys.

A token is only as secure as the weakest component in the chain enforcing the contract. For example, an authorization server may issue short-lived, tightly scoped access tokens, yet a resource server fails to check audience; or a client stores tokens securely, yet a reverse proxy logs the full `Authorization` header in access logs.

### 2.1. Properties to Inspect

When a token is suspected exposed, determine at minimum:

- **iss (issuer):** which system issued it?
- **sub (subject):** which user or workload does the token represent?
- **aud (audience):** which resource or client is authorized to receive the token?
- **scope / roles / permissions:** which actions does the token permit?
- **iat, nbf, exp:** when was it issued, when does it become valid, and when does it expire?
- **jti** or internal identifier: which events can the token be correlated with?
- **kid:** which key was used to sign the JWT?
- Client ID, grant, device/session ID, and associated authentication method.

Do not trust claims merely because the payload decodes. Use claims only after verifying signatures or performing introspection against trusted configuration. JWT headers and `kid` are also untrusted inputs until handled via a safe key-selection mechanism.

### 2.2. Lifetime and Revocation Capability

Short-lived access tokens limit the abuse window, but do not solve an incident while the token remains valid. Systems may use:

- Introspection or token state lookup at the resource server.
- Denylists by `jti` or token fingerprint.
- Session termination in a centralized session store.
- Revoking refresh tokens or the entire token family.
- Revoking authorization grants / consents.
- Disabling API keys or client credentials.
- Rotating signing keys when the signing key itself is exposed.

Check caches at API gateways, resource servers, and deployment regions. Revoking at the authorization server may not take immediate effect if resource servers accept self-validated JWTs without state checks until expiration.

## 3. Common Paths Leading to Token Compromise

| Path | Example | Investigation Questions |
|---|---|---|
| Phishing / adversary-in-the-middle | User enters credentials on a fake site; malicious proxy captures post-login cookies or tokens | Is there a new session, unfamiliar device, or token used right after an unusual login? |
| Malware or compromised device | Malware reads browser profiles, process memory, or configuration files | Which device held the token? Are there signs of malware or unusual file access? |
| XSS / malicious script | Script in a valid origin executes actions via user session or reads tokens stored in JS-accessible storage | Are there XSS flaws, third-party scripts, or suspicious page content modifications? |
| Logs / telemetry / crash dumps | `Authorization` header, cookie, or URL containing token is logged | Do proxies, APMs, tracing, error reports, and support systems store sensitive values? |
| URLs and referrers | Token or auth code appears in query string; URL saved in history, analytics, or referrer | Are tokens in URLs, redirects, screenshots, or browser history? |
| Source repositories / CI-CD | API key exposed in commits, build logs, artifacts, or environment variables | Which repositories, forks, packages, caches, or pipeline logs contain the secret? |
| Refresh token leakage | App stores refresh tokens insecurely or omits rotation | Is there refresh token reuse, multiple devices sharing a token family, or anomalous refresh chains? |
| Validation misconfiguration | API accepts wrong issuer/audience, algorithm, or signature | Can tokens be forged or tokens issued for another service be accepted? |
| Signing key exposure | Unauthorized access to private signing key | Are validly signed forged tokens, unusual `kid`s, or unauthorized keystore accesses present? |

Never assume a different IP address or geolocation proves a token was stolen. Users may use VPNs, mobile networks, or roaming. Combine multiple signals, timing, devices, behavior, and exercised privileges.

## 4. Detection Signals and Severity Assessment

### 4.1. Signals Potentially Indicating Token Abuse

- The same session or token fingerprint appears concurrently from devices, ASNs, or regions inconsistent with normal behavior.
- A rotated refresh token reappears in subsequent use (reuse detection).
- A session executes sensitive operations without policy-required step-up authentication.
- An API receives a token with an audience or scope inappropriate for the client, route, or operation type.
- An account has a new session, new device, MFA method change, or recovery change immediately before/after suspicious behavior.
- A service account or API key accesses unusual resources, times, or volumes.
- New authorization grants/consents appear for unfamiliar applications.
- A JWT is accepted after its signing key was revoked, or a token appears with an untrusted `kid`.
- A token is used after the user reported logging out or after the session was supposedly terminated.

A single indicator is insufficient to conclude. For example, “impossible travel” can be a false positive from a VPN or NAT; however, combined with refresh token reuse, a new device, and sensitive data access, confidence rises significantly.

### 4.2. Data to Collect During Triage

Record metadata without copying authentication secrets:

- Token type, issuer, audience, subject, or service account.
- Scopes/roles and accessible resources.
- Issuance time, expiration, detection time, and suspicious usage times.
- Client ID, session/device ID, grant ID, `jti`, or safely generated fingerprint.
- IP, ASN, user-agent, request ID, route/API, and action outcomes.
- Login, MFA, password change, account recovery, consent, and device change events.
- Where the token may have leaked: repository, logs, endpoints, devices, or third-party systems.
- Revocation status and synchronization latency to resource servers.

**Never record raw tokens, cookies, authorization headers, refresh tokens, password-reset links, or private keys in tickets, chat, emails, or investigation logs.** When correlating events is necessary, use a controlled fingerprint, such as an HMAC-SHA-256 of the token computed with a logging-only key. Never use a fingerprint to replace signature verification or token state checks.

### 4.3. Estimating Severity

| Level | Reference Indicators | Handling Direction |
|---|---|---|
| Low / investigating | Single weak alert; no unauthorized usage seen; narrow-scope and short-lived token | Verify alert source, check logs, and prepare revocation |
| Medium | Evidence of token exposure, yet limited permissions or no sensitive data access observed | Revoke specific token/session, inspect activity, and evaluate device/client |
| High | Valid token with broad privileges, exposed refresh token, unauthorized actions, or critical data access | Immediate containment; expand review to related accounts, grants, clients, and resources |
| Critical | Signing key, wide-reaching credential, or privileged token of critical systems exposed; signs of forgery or lateral movement | Trigger critical incident process, coordinate system owners, perform controlled wide revocation, and assess entire trust domain |

Final severity depends on effective permissions, affected data, exposure duration, replayability, and the breadth of systems accepting the token—not merely the token type name.

## 5. Token Compromise Response Process

### Step 1 — Preparation

Before an incident occurs, the organization needs to know:

- Who owns the authorization server, resource servers, API gateways, session store, clients, and key stores.
- How to revoke each token type and propagation latency to nodes.
- How to terminate a session, a token family, a grant, an API key, and a signing key.
- Which logs capture metadata, retention periods, and how evidence is protected.
- Secure communication channels with account owners, operations teams, and third parties.
- Procedures to rotate workload secrets without exposing new secrets.

Drill scenarios for exposed tokens in repositories, stolen session cookies, and refresh token reuse. A revocation process that exists only on paper and has never been tested may prove too slow during an actual incident.

### Step 2 — Confirmation and Classification

1. Confirm the signal comes from a trustworthy source; record timestamps and request/event IDs.
2. Classify the artifact: access token, refresh token, session cookie, API key, reset token, authorization code, or signing key.
3. Identify issuer, subject, audience, scope, lifetime, and client.
4. Determine where the token was exposed, who could access that location, and the exposure window.
5. Check whether the token was already used without authorization or only potentially exposed.
6. Assess whether the token can be revoked individually or requires revoking a broader session, family, grant, or credential.

If token type or privilege scope cannot be determined, assume unknown scope and prioritize controlled containment; do not infer harmlessness merely from a token's name or format.

### Step 3 — Containment: Stopping Continued Use

Choose actions matching the affected artifact type:

| Affected Artifact | Containment Action | Key Notes |
|---|---|---|
| Session cookie | Invalidate the corresponding session in the server-side store; rotate session IDs on new sessions; if exact session is unknown, consider terminating all account sessions | Clearing cookies in the user's browser does not invalidate copied cookies server-side |
| Opaque access token | Call revoke/introspection mechanism or mark revoked by internal identifier | Verify whether resource servers check fresh state or rely on caches |
| JWT access token | Denylist by `jti`/fingerprint if supported; disable grant or subject if needed; wait for expiry only if risk is acceptable and mitigations exist | Self-validated JWTs do not automatically learn of revocation; account for caches and all resource servers |
| Refresh token | Revoke the token and related token family; revoke grants when needed; force reauthentication; investigate reuse signals | Revoking only an access token while leaving the refresh token alive lets the attacker mint new access tokens |
| OAuth grant / consent | Revoke suspicious grants or consents, related tokens, and inspect authorized apps/clients | Removing an app from a user UI does not guarantee the grant was revoked at the authorization server |
| API key / service credential | Revoke exposed key; generate new key via secret manager; deploy new key and verify before retiring remaining old key | Do not merely remove key from a new commit; copies, forks, logs, and old artifacts may still persist |
| Password-reset / enrollment token | Invalidate pending tokens; reissue via verified channel; check recent password/factor changes | Never send new tokens via the same suspected compromised channel |
| Signing key | Distrust affected `kid`, rotate key, update JWKS and verification policy at all consumers; invalidate tokens signed with exposed key | Broad-scope incident: anyone holding the private key can mint valid forged tokens until all consumers stop trusting it |

Do not rotate a signing key merely because a single access token leaked. Signing-key rotation is for compromised signing keys or trust chains, or when analysis demonstrates necessity. Conversely, if a private signing key truly leaked, revoking a single detected token is insufficient.

If individual tokens cannot yet be revoked, temporarily locking the subject/client, blocking routes, or requiring step-up for sensitive actions may be necessary. Broad measures must be coordinated with service owners to minimize disruption without delaying containment when risk is active.

### Step 4 — Determining Blast Radius

After halting further use, answer:

- Which APIs, tenants, projects, data, or environments does the token grant access to?
- Does it allow reading, writing, deleting, administering, or creating new credentials?
- What actions did the attacker take? Were new users, keys, grants, webhooks, or sessions created?
- Was the token used to obtain other tokens, access other systems, or move laterally?
- Are copies of the token present in caches, logs, backups, artifacts, repositories, devices, or third parties?
- Must other tokens issued within the same session, grant, or trust chain be revoked?

Search by subject, client, session ID, `jti`, token family, fingerprint, and time range. Never search by pasting raw tokens into search/logging tools if doing so creates additional copies of the secret.

### Step 5 — Eradication: Removing Root Causes

- Remove or disable leak sources: secrets in repositories, logs, artifacts, environment variables, config files, or compromised devices.
- Patch XSS, SSRF, open redirect, or token validation flaws that enabled leakage or abuse.
- Remove malicious apps, untrusted extensions, or compromised workloads per endpoint/security procedures.
- Fix misconfigured issuers, audiences, algorithms, scopes, redirect URIs, PKCE, or signature verification.
- Rotate related credentials in a safe sequence; update secret managers, workloads, and consuming services.
- Check for persistence: new sessions, new refresh tokens, new API keys, new OAuth grants, unfamiliar MFA factors, secondary accounts, or modified recovery info.

Do not remove secret traces only from visible locations. If a secret entered Git history, forks, or artifacts, treat that value as compromised and revoke it.

### Step 6 — Recovery and Verification

- Verify all resource servers and gateways apply the new revocation state or key trust.
- Reissue tokens/credentials via trusted authentication flows; use least-privilege scopes and appropriate lifetimes.
- For user accounts, verify identity via a trusted channel; consider password change if passwords could also be exposed.
- Terminate remaining suspicious sessions and refresh tokens; inspect MFA methods, passkeys, recovery email/phone, and OAuth consents.
- Do not automatically delete passkeys or certificates solely because an access token leaked; revoke authenticators only with evidence that the device/private key or enrollment flow was compromised.
- Monitor logins, refreshes, consents, and sensitive actions post-recovery to detect re-compromise.

Changing a password does not automatically terminate all sessions. Verify the system's session invalidation policy; otherwise, old sessions or old refresh tokens may continue operating.

### Step 7 — Closure and Lessons Learned

Document timeline, root cause, affected systems, revoked tokens/credentials, data scope, and containment decisions. Evaluate:

- How long did detection take from exposure to alert?
- How long did revocation take to become effective across all resource servers?
- Did any logs contain authentication secrets?
- Did tokens live too long or hold overly broad scopes?
- Were refresh rotation, reuse detection, token binding, or audience checks missing?
- Can revocation and owner notification be automated further?

Close the incident only when evidence shows the compromised access path is blocked, persistence has been checked, and the system operates under the new trusted state.

## 6. Sample Response Scenarios

### Scenario A — User Session Cookie Stolen

**Indicators:** One session ID appears from two distinct environments; the session performs sensitive operations after an ordinary login.

**Handling:**

1. Correlate session ID/fingerprint, timestamps, devices, IPs/ASNs, and actions.
2. Invalidate the session server-side; do not merely instruct the user to clear cookies.
3. Terminate related sessions if the exact exposed session cannot be isolated.
4. Inspect session activity: data reads/exports, email changes, MFA additions, API key creation, or OAuth consents.
5. Inspect devices, XSS, extensions, malware, logs, and phishing channels that may have leaked the cookie.
6. Have the user sign in again via the official origin; verify recovery factors and MFA before restoring sensitive privileges.

**Lesson:** `HttpOnly` cookies prevent JavaScript from reading cookies directly, but do not stop XSS scripts from issuing requests under the user's session. XSS prevention, CSRF defenses, session management, and anomaly detection remain essential.

### Scenario B — Refresh Token Reused

**Indicators:** Client exchanged an old refresh token for a new one, yet the old token reappears in a later refresh attempt.

**Handling:**

1. Identify the related token family, client, subject, and device.
2. Check whether this was a legitimate retry, multi-process sync race, or client rotation bug.
3. If unauthorized reuse, revoke the token family and related grants; require reauthentication.
4. Audit access tokens issued from that family and actions executed during the suspicious window.
5. Inspect refresh token storage, backups, logs, devices, and potential malware/phishing.
6. Post-recovery, verify the client performs rotation correctly and the server detects reuse consistently.

**Lesson:** Rotation is valuable when the server tracks relationships between old and new tokens, detects reuse, and enforces family revocation. Issuing new tokens without tracking the family misses critical signals.

### Scenario C — API Key Exposed in a Public Repository

**Indicators:** Secret scanning detects an API-key-shaped string in a commit or pull request.

**Handling:**

1. Identify which service account, project, environment, and permissions the key owns.
2. Revoke the exposed key; if service continuity is needed, issue a replacement via the secret manager, deploy, and verify before retiring remaining old key use.
3. Inspect audit logs from the earliest possible public exposure time; search for anomalous access.
4. Check forks, clones, packages, build logs, artifacts, caches, and copies.
5. Purge the secret from storage per procedure, without treating Git history rewriting as a substitute for revoking the key.
6. Narrow scope, restrict caller sources if suitable, and add secret scanning/pre-commit/CI checks.

**Lesson:** Deleting a commit does not make a secret safe again. Treat publicly exposed keys as compromised.

### Scenario D — Issuer Private Signing Key Exposed

**Indicators:** Evidence of unauthorized access to the key store, or forged tokens signed with a valid `kid`.

**Handling:**

1. Trigger an issuer/trust-domain-scope incident process; identify the key, algorithm, issuer, and all consumers trusting that key.
2. Generate a new key in a trusted environment; protect the private key and verify public key distribution.
3. Remove the compromised `kid` from the accepted key set; update JWKS/caches and verifier configs across all resource servers.
4. Invalidate tokens signed with the exposed key or enforce rejection policies by `kid`/issuance time; decide how to handle currently valid tokens.
5. Audit forged tokens, unusual subjects/scopes, API accesses, and credentials created during the exposure window.
6. Inspect backups, replicas, HSM/KMS policies, admin permissions, and audit logs to find the initial entry path.

**Lesson:** When a private signing key is exposed, attackers can forge tokens with valid signatures for that key. Every consumer still trusting the old key is in blast radius, even if no forged tokens have yet been found.

## 7. Preventive Controls and Anti-Recurrence Design

### 7.1. Reducing the Value of Stolen Tokens

- Use short-lived access tokens aligned with risk level and revocation latency.
- Restrict audience, scope, roles, tenants, and permissions under least privilege.
- Use refresh token rotation, token families, and reuse detection.
- Consider DPoP or mTLS-bound tokens for suitable clients and environments.
- Use session timeouts, idle timeouts, and step-up authentication for sensitive actions.
- Separate user tokens from workload credentials; never share one key across multiple apps/environments.

### 7.2. Secure Token Storage and Transmission

- Transmit tokens only over TLS; never place access tokens, refresh tokens, or reset tokens in query strings.
- For session cookies, use `Secure`, `HttpOnly`, and appropriate `SameSite`; include CSRF defenses suited to the architecture.
- Avoid storing long-lived tokens where arbitrary origin JavaScript can read them, such as `localStorage`, if safer options exist.
- Restrict access to config files, keychains, keystores, and secret managers; never hard-code secrets in source code.
- Never log tokens in application logs, reverse-proxy logs, tracing, analytics, crash reports, or support tickets.
- Mask/redact `Authorization`, `Cookie`, `Set-Cookie`, reset codes, and similar secrets at every logging layer.

`HttpOnly` is not a complete XSS defense; `SameSite` does not replace all CSRF defenses. Defense in depth is required: output encoding, proper CSP, third-party dependency/script governance, origin checks, and context-aware request authorization.

### 7.3. Proper Token Validation at Resource Servers

For JWTs, verifiers need a clear, consistent policy:

- Accept only configured algorithms for the issuer; never infer trusted algorithms from client-supplied tokens.
- Verify signatures using trusted keys and handle `kid` safely.
- Validate issuer, audience, lifetimes, and required claims.
- Validate scopes/roles per endpoint and per action.
- Reject expired tokens, not-yet-valid tokens, or tokens meant for a different audience.
- Implement revocation/denylist/introspection mechanisms when business requirements demand rapid revocation.
- Synchronize system clocks and enforce a small, controlled clock skew.

For opaque tokens, resource servers need authenticated introspection or state lookup, channel protection, and policy-governed caching.

### 7.4. Secure OAuth/OIDC Design

- Prefer Authorization Code Flow with PKCE for public clients.
- Enforce exact redirect URI matching; avoid broad wildcards.
- Validate `state`, `nonce`, and transaction bindings per flow.
- Limit audience and scope; do not issue access tokens broader than needed.
- Protect refresh tokens, rotation, and reuse detection.
- Never substitute an ID token for an API access token.
- Establish token, grant, and consent revocation processes; emit audit events upon granting or revoking access.
- For authorization codes, enforce single-use, short lifetime, and proper PKCE binding.

### 7.5. Observability Without Exposing Secrets

Logs should record token type, issuer, audience, internal subject, client, scope, session/device ID, `jti` or safe fingerprint, timestamp, and request ID. Logs must not contain token values or private keys.

Alert on:

- Refresh token reuse.
- A session/token fingerprint operating from multiple inconsistent environments.
- New consents or grants with broad permissions.
- API key/service account usage outside baseline.
- Tokens with wrong audience, issuer, `kid`, or signature.
- Sensitive actions following login or a new device.

Alerts require context to reduce false positives; verification procedures and corresponding actions are needed, not just notifications.

## 8. Response Flow Diagram

~~~mermaid
flowchart TD
    A[Token suspected exposed] --> B[Classify token and verify signal]
    B --> C[Identify issuer, subject, audience, scope and lifetime]
    C --> D{Evidence or risk of unauthorized use?}
    D -->|Yes| E[Containment: revoke token, session, family, grant or key]
    D -->|Unclear| F[Preserve evidence, limit risk and continue triage]
    F --> E
    E --> G[Check resource servers, caches and access scope]
    G --> H[Eradicate root cause and persistence]
    H --> I[Recover credentials/sessions via trusted flow]
    I --> J[Verify revocation, monitor and lessons learned]
~~~

A sample response flow can be represented as:

~~~text
Detection
  -> Classify token and trust boundary
  -> Preserve metadata and timeline
  -> Revoke the smallest effective scope
  -> Verify propagation to every consumer
  -> Investigate use and persistence
  -> Remove root cause
  -> Re-authenticate / re-issue safely
  -> Monitor and close with evidence
~~~

## 9. Responder Operational Checklist

### Before Containment

- [ ] Token type identified or explicitly noted as uncertain.
- [ ] Issuer, subject, audience, scope/permissions, and lifetime identified.
- [ ] Timestamps, request IDs, session/client IDs, and required metadata saved.
- [ ] No raw tokens copied into tickets, chat, emails, or logs.
- [ ] Assessed whether the token can mint other tokens or access other systems.

### During Containment

- [ ] Correct revocation mechanism chosen for the affected token type.
- [ ] Refresh token family/grants revoked when needed, not just the current access token.
- [ ] Session store, gateways, caches, and all resource servers checked.
- [ ] API key or signing key rotated when that credential/key itself is exposed.
- [ ] Service impact weighed and system owners notified.

### Before Closing the Incident

- [ ] Unauthorized actions and affected data/resource scope determined.
- [ ] Leak path or root vulnerability eliminated.
- [ ] Suspicious new sessions, grants, MFA, recovery info, and credentials checked.
- [ ] Revocation state verified effective across all relevant consumers.
- [ ] Access restored via trusted channels and monitored post-recovery.
- [ ] Timeline, decisions, evidence, and preventive actions documented.

## 10. Knowledge Self-Check

**Question 1.** A user changes their password after reporting phishing. Why must sessions and refresh tokens still be terminated?

**Hint:** Already-issued tokens/sessions can operate independently of the password. Without revocation, the attacker can keep using session cookies or obtain new access tokens via the refresh token.

**Question 2.** An API receives a JWT with a valid signature, yet the audience is not for that API. How should the API handle it?

**Hint:** Reject the token. A valid signature only confirms it was signed by a trusted key; the audience must still match the resource server.

**Question 3.** A secret scanner detects an API key in a public commit. Why is deleting the commit insufficient?

**Hint:** The secret may already be copied into forks, clones, caches, logs, and artifacts. Revoke the exposed key, inspect audit logs, and safely issue a new key.

**Question 4.** When must a signing key be rotated instead of revoking only a single access token?

**Hint:** When a private signing key or trust chain is compromised, or there is evidence an attacker can forge tokens trusted by consumers. If only a single bearer token leaked, revoke the token/session/grant at the appropriate scope.

**Question 5.** Why does `jti` not automatically make a JWT revocable?

**Hint:** `jti` is only an identifier. Resource servers must query a denylist or corresponding state; if they validate only signature and lifetime, the token remains accepted until expiry.

## 11. Principles to Remember

1. An exposed token is an access control incident, not merely a password issue.
2. Classify the token and trust boundaries before choosing revocation actions.
3. Copied bearer tokens can be replayed; JWT signatures do not prevent replay.
4. Revocation must take effect where tokens are accepted, including caches and resource servers.
5. Refresh tokens, sessions, grants, API keys, and signing keys require distinct containment strategies.
6. Never store or share raw tokens during investigation.
7. Recovery is complete only when root causes and persistence are resolved, not merely when the user logs back in.

A token compromise is handled well when responders can prove three things: compromised access has been blocked, blast radius has been established with evidence, and authentication flows have been restored without recreating the old leak path.
