# Login endpoint

A login endpoint is the entry point that receives authentication requests so a user or system can establish identity before accessing an application. It can be a password login form, an authentication API for a mobile application, a Single Sign-On (SSO) initiation point, or a callback endpoint that receives results from an identity provider. Because it is usually publicly exposed and processes authentication credentials, the login endpoint is a high-criticality part of the identity attack surface.

A flaw in the login flow can allow an attacker to take over accounts, enumerate users, brute-force passwords at scale, bypass multi-factor authentication, or establish insecure sessions. Conversely, overly rigid controls such as indefinite account lockout can be abused to disrupt access for legitimate users. Therefore, the design must balance abuse resistance, availability, user experience, and investigability.

This lesson guides you through identifying login endpoints in the attack surface inventory, modeling the authentication flow, protecting passwords and login credentials, applying MFA, managing sessions, integrating SSO/OIDC, controlling traffic, logging, and testing within an approved scope.

## Learning objectives

After this lesson, you can:

- Identify the endpoints and components that make up an application's login surface.
- Describe the authentication flow from the client through the identity provider to a session or token.
- Recognize risks of enumeration, brute force, credential stuffing, password spraying, and MFA fatigue.
- Design secure login responses, rate limiting, and password verification.
- Apply MFA, passkeys, and appropriate account recovery workflows.
- Manage cookies, sessions, access tokens, and refresh tokens after login.
- Review OAuth/OIDC and SSO configurations at both initiation and callback points.
- Define logs, metrics, and test scenarios to detect or prevent login endpoint abuse.

## 1. Login endpoint in the identity attack surface

A login endpoint is the technical interface a client uses to initiate or complete an authentication flow. It typically sits in front of business functions and may be called from the Internet, mobile applications, SPAs, devices, or integrated systems.

A system may have multiple login entry points:

| Endpoint type | Example | Role |
|---|---|---|
| Password login | POST /login or POST /api/auth/session | Verify username and password |
| SSO initiation | /auth/oidc/start or /sso/login | Redirect user to the Identity Provider |
| OIDC callback | /auth/oidc/callback | Receive authorization code and complete login |
| SAML Assertion Consumer Service | /saml/acs | Receive SAML response from the Identity Provider |
| MFA challenge | /auth/mfa/verify | Verify additional factor |
| Passkey/WebAuthn | /auth/webauthn/assertion | Verify public-key credentials |
| Account recovery | /password/forgot and /password/reset | Initiate or complete the password reset workflow |
| Identity switch or re-verification | /auth/reauth or /auth/verify | Re-authenticate before sensitive operations |

Not all of the endpoints above directly accept passwords, but they belong to the same authentication surface and must be inventoried together. Recording only the `/login` page while omitting MFA, callbacks, password reset, or session issuance endpoints can cause an organization to miss paths that allow identity establishment.

### 1.1. Components and trust boundaries

| Component | Responsibility | Security questions |
|---|---|---|
| Browser/mobile client | Collect credentials and submit requests | Are credentials transmitted over HTTPS and protected from insecure storage? |
| Edge/WAF/API gateway | Forward, filter, and throttle traffic | Are rate limiting and abuse-source detection in place? |
| Login service | Orchestrate authentication and login policy | Are all conditions verified server-side? |
| User directory | Store identities and account state | Is data protected and account existence disclosure avoided? |
| Password verifier | Match password against password hash | Is an appropriate password hashing algorithm used? |
| MFA service | Verify additional factors | Is replay prevented and is the challenge bound to the right session? |
| Identity Provider | Authenticate users in SSO | Are issuer, audience, signature, and nonce verified? |
| Session/token service | Create and manage sessions | Are rotation, expiration, and revocation handled properly? |
| Audit/SIEM | Record and detect anomalous behavior | Is sufficient context logged without storing credentials? |

The critical boundary lies between client-controlled data and data verified by the server or Identity Provider. Username, tenant, role, redirect URL, and authentication state sent from the client must all be validated. Never treat a field in a request as proof of identity merely because it has a valid format.

## 2. Inventorying login endpoints

A useful inventory must describe the endpoint, protocol, environment, accepted identities, and dependencies. Review API gateways, application routes, SSO configurations, API documentation, repositories, mobile apps, and access logs.

Fields to record:

| Field | Content |
|---|---|
| Endpoint ID | Stable identifier |
| URL/route | Hostname, path, and API version |
| Method | GET, POST, or designed method |
| Authentication mode | Password, SSO, passkey, certificate, or service identity |
| Client type | Browser, SPA, mobile, desktop, or service |
| Identity provider | Identity management system and issuer |
| Environment | Production, staging, development, or sandbox |
| Exposure | Public, partner, internal, or restricted |
| MFA policy | Required, conditional, or not applicable |
| Session/token type | Cookie session, access token, refresh token |
| Rate-limit policy | Limits by account, IP, device, or tenant |
| Recovery flow | Reset endpoints, recovery codes, and support |
| Owner | Asset Owner, Identity Owner, and operations team |
| Dependencies | Directory, MFA provider, email/SMS, WAF, SIEM |
| Review date | Most recent review date |

### 2.1. Discovering missed endpoints

Inventory sources may include:

- API gateway, ingress, reverse proxy, and WAF routes.
- Source code, route definitions, and OpenAPI documents.
- OAuth/OIDC, SAML, and Identity Provider configurations.
- Mobile app configurations, deep links, and universal links.
- DNS, certificate inventory, and access logs.
- IAM systems, user directories, MFA, and session stores.
- Account recovery and re-authentication endpoints.

When discovering a new endpoint, verify its owner, environment, and purpose before active testing. An endpoint may only serve callbacks or health checks; do not guess functionality from the route name.

## 3. Reference login flow

A password login flow typically consists of the following steps:

1. The client opens the login page over HTTPS.
2. The user enters an identifier and password.
3. The client sends credentials in the request body over an encrypted channel.
4. The login service validates format, traffic limits, and request state.
5. The server looks up the account using the identifier normalized according to policy.
6. The password verifier compares the password against the stored hash.
7. The server checks account status, login policy, and MFA requirements.
8. If required, the server verifies the MFA challenge.
9. The server creates a new session or token, rotates the session ID, and returns the result.
10. The audit service records the login decision along with necessary metadata.

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as Browser/App
    participant E as Edge/WAF
    participant L as Login Service
    participant D as User Directory
    participant V as Password Verifier
    participant M as MFA Service
    participant S as Session Service
    U->>C: Enter identifier and password
    C->>E: POST login over HTTPS
    E->>E: Check traffic and limits
    E->>L: Forward valid request
    L->>D: Look up account
    D-->>L: Account metadata and password hash
    L->>V: Verify password
    V-->>L: Verification result
    alt MFA required
        L-->>C: Request MFA challenge
        C->>M: Submit code or assertion
        M-->>L: MFA result
    end
    alt Authentication succeeded
        L->>S: Create new session
        S-->>L: Session ID
        L-->>C: Set-Cookie or token
    else Authentication failed
        L-->>C: Generic error response
    end
~~~

SSO adds a redirect step to the Identity Provider and a callback. In both cases, create the application session only after fully verifying identity, account status, and applicable policies.

## 4. Common threats

Login endpoints are frequently targeted by automated attacks because they are remotely reachable and respond directly regarding authentication state.

| Threat | How it occurs | Risk |
|---|---|---|
| Account enumeration | Differentiating responses when an account exists vs. does not exist | Building a list of valid accounts |
| Brute force | Trying many passwords against one account | Guessing weak passwords |
| Credential stuffing | Trying username/password pairs leaked from other services | Account takeover due to password reuse |
| Password spraying | Trying a few common passwords across many accounts | Evading per-user account lockout |
| MFA fatigue | Sending many MFA prompts so the user accidentally approves | Bypassing the additional factor |
| Session fixation | Forcing a victim to use a session ID known to the attacker | Session hijacking after login |
| Login CSRF | Tricking a browser into logging into an attacker-controlled account | Binding the wrong session or data to an account |
| OAuth/OIDC flow abuse | Incorrect validation of state, nonce, redirect URI, or issuer | Wrong identity binding or session takeover |
| Authentication bypass | Bypassed validation branch or trusting client-supplied data | Unauthenticated access |
| Resource exhaustion | Generating heavy password or MFA verification requests | Exhausting CPU, directory, and service capacity |
| Credential leakage | Passwords or tokens appearing in logs, URLs, or telemetry | Exposure of login credentials |

The threat model must consider both Internet-based attacks and insider risks. Even a low-privilege account can serve as an initial stepping stone to expand access if sessions or tokens are overly scoped.

## 5. Preventing account enumeration

Account enumeration occurs when system responses help a sender determine whether an identifier exists. For example, a "user not found" message differing from "wrong password" can disclose an account list.

Controls:

- Use a generic message such as "Invalid login credentials" for authentication failures.
- Keep status codes and response structures consistent where appropriate.
- Avoid noticeable processing time differences between existing and non-existing accounts.
- For non-existing accounts, perform a dummy hash verification with equivalent cost to reduce timing differences.
- Do not disclose locked, disabled, or unactivated status in public flows.
- Log the detailed reason in internal audit logs with access control.

Generic messages do not mean omitting guidance for users. Safe recovery instructions can be provided without confirming account existence. For example, a forgot-password flow can state that if the address matches an account, instructions will be sent to that address.

## 6. Preventing brute force, credential stuffing, and password spraying

These attack patterns have different traffic characteristics, so multiple signals must be combined rather than only counting requests from a single IP.

### 6.1. Multi-dimensional rate limiting

Limits can be applied by:

- Account or normalized identifier.
- Source IP address and network range.
- Pre-authentication device or session if reliable signals exist.
- Tenant, client application, and endpoint.
- Number of failures within a time window.
- Frequency of MFA or password reset requests.

Do not rate limit solely by IP, because many legitimate users may share NAT, proxies, or corporate networks. Do not rate limit solely by account, because password spraying distributes attempts across many accounts.

### 6.2. Progressive delay and step-up

When repeated failed attempts are detected, the system can increase wait times, require an appropriate CAPTCHA, additional verification, or risk-based MFA. Avoid indefinite account lockout triggered solely by failed attempts, as an attacker can intentionally lock out other users' accounts.

A policy may include:

- Initial rate limits at the edge.
- Progressive delays after consecutive failures.
- Additional challenges when risk signals increase.
- Temporary throttling of sources exhibiting clear automated behavior.
- User notifications when suspicious logins are detected.
- Identity-verified unlock and support workflows.

CAPTCHA is only an anti-automation layer. It does not replace password verification, MFA, rate limiting, or anomaly detection.

### 6.3. Detecting credential stuffing

Signals may include:

- Many different accounts tested from a single source in a short period.
- One account tested from multiple unusual sources or locations.
- Many failed credential pairs followed by a single success.
- Sudden spikes in failure rates after public data breaches emerge.
- Automation indicators in headers, devices, or timing patterns.
- Successful login immediately followed by password change, MFA change, or unusual data downloads.

IP or geolocation signals alone are insufficient to conclude account compromise. Combine them with device, usage history, MFA, and post-login activity.

## 7. Passwords and credential storage

If the application manages passwords itself, password hashes must be stored using a dedicated password hashing algorithm. Never store plaintext passwords, do not use reversible encryption as the primary storage method, and do not use standalone fast general-purpose hashes like SHA-256.

### 7.1. Password hashing

Common choices include:

- Argon2id: suitable for new systems when supported by libraries and environments.
- scrypt: memory-hard key derivation function.
- bcrypt: widely used option in many existing systems.
- PBKDF2: suitable when compatibility or platform compliance requires it.

Select cost parameters based on server capacity, login load, and current security recommendations. Benchmark on real infrastructure to avoid configurations that are too weak or leave the login service vulnerable to resource exhaustion.

Each password needs a unique random salt. If using a pepper, store it in an appropriate secret manager or HSM with a rotation procedure. Never store the pepper in the same database containing password hashes.

### 7.2. Password policy

Policies should encourage long, unique, and unpredictable passwords. New passwords can be checked against lists of common or breached passwords in a privacy-preserving manner. Do not enforce arbitrary character composition rules, unconditional periodic rotation, or silent password truncation.

Define reasonable and consistent length limits across the UI, API, and hashing algorithm. Support Unicode deterministically without silently trimming or altering passwords outside published policy.

### 7.3. Protecting credentials in transit and handling

- Only transmit credentials over HTTPS with properly configured TLS.
- Never send passwords in URLs, query strings, or fragments.
- Never write passwords, OTPs, recovery codes, cookies, or tokens to logs.
- Exclude credentials from analytics, crash reports, or telemetry.
- Restrict read access to password hashes and audit all administrative access.
- Clear credentials from memory or buffers when the framework supports and warrants it.

## 8. MFA, passkeys, and additional verification

MFA reduces the risk of account takeover when passwords are compromised. Protection depends on factor type, enrollment method, recovery workflow, and phishing resistance.

| Method | Characteristics | Considerations |
|---|---|---|
| TOTP authenticator | Time-based one-time code | Prevent replay and limit time window |
| Push notification | Approve login on device | Mitigate MFA fatigue using number matching and context info |
| WebAuthn/passkey | Public key bound to origin and device | Strong phishing resistance when implemented properly |
| Security key | Hardware authentication device | Suitable for privileged and high-risk accounts |
| SMS OTP | Code sent over telecom network | Vulnerable to SIM swap and forwarding; should not be the strongest option |

### 8.1. Protecting the MFA challenge

Challenges must bind to the exact login session, principal, purpose, and expiration window. Verification codes must expire, have attempt limits, and be single-use. Never accept an OTP from one account for another account's challenge.

For TOTP, prevent code reuse within the same valid time window when policy requires it. For push notifications, display appropriate device or location context and use number matching so users confirm the exact request.

### 8.2. Enrollment and recovery

Adding, replacing, or removing an MFA factor is a sensitive operation. Require re-authentication, notify through a registered channel, and log an audit event. Recovery codes must have sufficient entropy, be displayed only upon creation, be stored hashed, and be invalidated after use.

Support workflows must not bypass MFA based solely on easily known details such as name, email, or date of birth. Changing phone numbers, recovery emails, or MFA devices requires identity verification commensurate with risk.

## 9. Post-login sessions and tokens

Authentication is only secure when sessions are properly created and managed. After successful login, the session or token becomes a credential granting access to resources.

### 9.1. Session IDs

- Generate a new session ID after successful authentication and after privilege elevation.
- Never accept a client-chosen session ID as an authenticated session.
- Use high-entropy random values.
- Expire sessions based on idle timeout and absolute lifetime.
- Revoke sessions upon logout, password change, MFA change, or risk detection per policy.
- Provide the ability to terminate other sessions when requested by the user or during an incident.

### 9.2. Session protection cookies

For browser sessions, cookies typically need these attributes:

- Secure: transmit only over HTTPS.
- HttpOnly: prevent client-side JavaScript from reading the cookie.
- SameSite: choose Lax, Strict, or None depending on navigation flows and cross-site requirements.
- Path and Domain: scope the cookie as narrowly as needed.
- Lifetime: align with session idle timeout and absolute lifetime.

SameSite does not completely replace CSRF protection. State-changing operations require anti-CSRF tokens or equivalent architectural mechanisms.

### 9.3. Access tokens and refresh tokens

If using tokens:

- Restrict audience, scope, and lifetime.
- Never put tokens in URLs.
- Store tokens client-side using a model that minimizes XSS and unauthorized access risks.
- Use refresh token rotation and reuse detection where supported by the platform.
- Provide mechanisms to revoke or shorten lifetimes upon account compromise.
- Do not confuse an ID token used for login with an access token used to call APIs.

For SPAs, consider a backend-for-frontend (BFF) or cookie session pattern to reduce storing long-lived tokens in JavaScript. The choice depends on architecture, but XSS, CSRF, and revocation capabilities must be evaluated.

## 10. Login CSRF and browser protection

Login CSRF occurs when an attacker forces a victim's browser to log into an attacker-controlled account. The victim may unknowingly upload or save data into that account, causing data exposure or identity confusion.

Appropriate mitigations may include:

- Using CSRF tokens or anti-forgery mechanisms for cookie-based login flows.
- Validating Origin or Referer headers per policy when available.
- Using appropriate SameSite cookie attributes.
- Disallowing arbitrary cross-origin credentialed requests to login endpoints.
- Requiring explicit account confirmation when switching between sessions or tenants.
- Clearing or replacing old sessions when starting a new login flow.

CORS is not an authentication mechanism and does not replace CSRF protection. Only allow necessary origins while validating credentials and methods per design.

## 11. OAuth, OpenID Connect, and SSO

For SSO, the login endpoint typically initiates an authorization request and receives a callback from the Identity Provider. Misconfiguration can allow wrong account binding, acceptance of tokens from wrong issuers, or forwarding authorization codes to untrusted redirect URIs.

### 11.1. Initiating the authorization request

- Use Authorization Code Flow with PKCE for public clients.
- Generate random state bound to the browser session and validate it on callback.
- Use nonce when applying OIDC and verify the nonce inside the ID token.
- Use exact registered redirect URIs; avoid wildcards or loose string matching.
- Request only necessary scopes.
- Never put credentials or sensitive data inside state.
- Protect the flow against open redirects and Identity Provider mix-up.

### 11.2. Validating the callback and token

When receiving the callback:

1. Verify state and bind it to the initiated login request.
2. Exchange the authorization code via the token endpoint of the exact issuer.
3. Verify the ID token signature using the appropriate key.
4. Check issuer, audience, expiration, nonce, and required claims.
5. Map identity using a stable subject together with the issuer, not by email alone.
6. Enforce the application's account, tenant, and MFA policies.
7. Create a new session only after all verification steps succeed.

Never trust claims simply because a token arrived at the callback. Never accept tokens from unconfigured issuers or tokens whose audience is not intended for the application.

### 11.3. SAML and identity binding

For SAML, verify signature, issuer, audience, recipient, destination, validity window, and replay prevention conditions. Map NameID or attributes according to verified configuration. Never accept unsigned assertions or assertions not properly bound to the service provider per policy.

If the application supports multiple Identity Providers, determine allowed issuers per tenant and prevent clients from arbitrarily choosing an issuer.

## 12. Account recovery and password reset

Password reset can usually re-establish login capability, so it must be protected on par with the login endpoint.

A secure flow should:

- Return a generic response so account existence is not disclosed.
- Generate a strong random token bound to the account and reset purpose.
- Make the token single-use, short-lived, and securely stored.
- Send the link via a registered channel; exclude the token from logs or analytics.
- Validate the token server-side before allowing a new password to be set.
- Revoke the reset token after use or when a new token is generated per policy.
- Revoke or re-evaluate existing sessions and refresh tokens after password change.
- Notify the user about the completed change.

Do not automatically log the user into a high-privilege session immediately after a reset without explicit design and controls. Recovery workflows for privileged accounts require stronger verification and may require independent approval.

## 13. Logging, monitoring, and anomaly detection

The login service must record enough authentication decision context for investigation without logging credentials.

An audit event may include:

- Timestamp and request ID.
- Normalized account identifier or privacy-preserving reference ID.
- Outcome: success, failure, MFA required, throttled, or blocked.
- Categorized internal reason, such as invalid credential, disabled account, or risk policy.
- Source IP, user agent, and device signals as necessary.
- Identity Provider, issuer, and client ID when using SSO.
- MFA method and result, without logging OTPs or recovery codes.
- Session ID fingerprint or reference ID, without logging cookies/tokens.
- Tenant, application, and relevant endpoint.

### 13.1. Indicators to monitor

- Rapid spike in login failure rates.
- Multiple accounts attempted from a single source.
- Single account attempted from multiple diverse sources.
- Successful login following an unusual series of failures.
- Repeated MFA push rejections or repeated requests.
- Changes to email, phone number, or MFA factors immediately after a new login.
- Logins from new devices combined with sensitive actions.
- Refresh token reuse or session activity after revocation.
- OIDC/SAML callbacks with invalid state, issuer, or audience.

Establish baselines by user type and environment. A shared office IP address may produce many legitimate logins; do not automatically classify it as an attack based solely on account count.

## 14. Testing login endpoints within an approved scope

Testing must use approved test accounts, synthetic passwords, tenants, and environments. Never test real leaked credentials, never perform password spraying against real users, and never generate load exceeding approved thresholds.

### 14.1. Authentication and responses

- Attempt login with a valid test account and an incorrect password.
- Attempt a non-existent identifier and compare response contents.
- Test disabled or unactivated accounts according to prepared scenarios.
- Verify no stack traces, password hashes, or directory information are disclosed.
- Verify passwords do not appear in URLs, logs, or telemetry.

### 14.2. Rate limiting and anti-automation

- Verify per-account and per-source limits in the test environment.
- Verify progressive delay or step-up is applied per policy.
- Verify a single source cannot test accounts in bulk without detection.
- Verify legitimate users cannot be indefinitely locked out by someone else.
- Verify CAPTCHA or additional challenges cannot be bypassed by calling the API directly.

### 14.3. MFA and recovery

- Test expired, incorrect, and already-used MFA codes.
- Verify challenges bind to the correct account and session.
- Verify attempt limits are enforced.
- Verify recovery codes are single-use.
- Verify MFA changes require re-authentication and generate audit events.

### 14.4. Sessions and SSO

- Verify session ID rotates after login.
- Verify cookies have appropriate Secure, HttpOnly, and SameSite flags.
- Verify logout and session revocation take effect.
- Test invalid state or nonce in an approved environment.
- Verify redirect URIs do not allow redirection to hosts outside the allowlist.
- Verify token issuer, audience, signature, and expiration.
- Verify tokens are not written to logs or URLs.

### 14.5. Stop conditions

Halt testing if real accounts outside the test dataset are encountered, system errors or latency exceed thresholds, MFA notifications are sent to non-participating users, requests hit out-of-scope Identity Providers, or signs of unauthorized access appear. Record the timestamp, state, and notify contacts per the Rules of Engagement.

## 15. Example: login endpoint for a multi-tenant application

A document management application serves multiple enterprises. Users log in with email and password; some tenants use SSO. After authentication, the application creates a session cookie and requires MFA for administrative accounts.

Points to define:

| Component | Reference design |
|---|---|
| Password login | POST over HTTPS, credentials in request body |
| Tenant selection | Determined by domain or registered configuration, verified server-side |
| Password verifier | Argon2id or policy-compliant algorithm |
| Enumeration | Generic public response for invalid credentials |
| Rate limit | Combined principal, IP, tenant, and device signals |
| MFA | Mandatory for admins; risk-based step-up for other accounts |
| SSO | OIDC Authorization Code + PKCE, state, and nonce |
| Session | New ID after login, Secure/HttpOnly/SameSite cookie |
| Recovery | Single-use short-lived token, audited, and session revocation per policy |
| Logging | Principal reference, outcome, request ID; no passwords or tokens stored |

If a user enters an email belonging to tenant A but tries to tamper with the tenant ID in the request to tenant B, the backend must verify domain, issuer, and membership against tenant configuration. Never accept a client-chosen tenant unless the identity is validly bound.

## 16. Login endpoint control profile template

The following YAML template illustrates how to describe a login endpoint. Values should be adapted to the actual architecture, policy, and identity provider.

~~~yaml
login_endpoint:
  id: customer-portal-login
  route:
    method: POST
    path: /api/auth/login
    environment: production
    exposure: public
  clients:
    - browser
    - mobile
  authentication:
    primary: password
    password_hashing: argon2id
    mfa:
      required_for:
        - privileged_roles
      risk_based_step_up: enabled
  identity:
    directory: customer_identity_provider
    tenant_resolution: server_verified
    account_enumeration_protection: enabled
  transport:
    https_required: true
    credentials_in_url: false
  abuse_controls:
    rate_limit_by:
      - account
      - source_ip
      - tenant
    progressive_delay: enabled
    permanent_lockout_from_failed_attempts: disabled
    suspicious_login_detection: enabled
  session:
    type: server_side_cookie
    rotate_after_login: true
    cookie:
      secure: true
      http_only: true
      same_site: Lax
    idle_timeout_minutes: 30
    absolute_lifetime_hours: 12
  recovery:
    reset_token_single_use: true
    reset_token_expiry_minutes: 20
    revoke_sessions_after_reset: true
  audit:
    log_result: true
    log_principal_reference: true
    log_password: false
    log_otp: false
    log_session_cookie: false
  ownership:
    asset_owner: customer_portal_team
    identity_owner: identity_platform_team
    review_date: "2026-11-28"
~~~

Timeout and reset expiry values in the example are only to illustrate structure. Choose them according to risk level, business requirements, session policy, and platform capabilities. Do not copy example configurations as defaults across all applications.

## 17. Operational and control quality metrics

The following metrics can be tracked:

| Metric | Meaning |
|---|---|
| Login success/failure rate | Ratio of successful and failed logins per endpoint |
| Failed attempts per account | Number of failed attempts per account within a time window |
| Distinct accounts per source | Number of accounts attempted from a single source |
| Credential stuffing signal rate | Number of behavioral clusters indicating leaked credential usage |
| MFA challenge completion | Ratio of completed vs. rejected challenges |
| MFA fatigue indicators | Number of repeated or rejected push sequences |
| Account recovery volume | Number of reset requests and recovery factor changes |
| Session revocation latency | Time from revocation decision until session invalidation |
| Enumeration consistency | Consistency of responses across authentication failure cases |
| Audit coverage | Ratio of login decisions with complete and safe logging |

Clearly define denominators, time windows, and grouping criteria. A high failure rate may stem from forgotten passwords, device changes, or Identity Provider outages; correlate multiple signals before concluding an attack.

## 18. Common mistakes

**Protecting only the login page.** Login APIs, SSO callbacks, MFA, and password reset can also establish or recover identity. Inventory the entire flow.

**Differentiating account existence in error messages.** Varying responses help attackers build user lists. Use consistent public responses and log internal reasons.

**Rate limiting solely by IP.** NAT and proxies aggregate many legitimate users; password spraying distributes sources. Combine multiple signals.

**Indefinite account lockout after a few wrong attempts.** Attackers can disrupt others' accounts. Use progressive delays, step-up, and verified unlock workflows.

**Storing passwords with fast hashes.** Standalone SHA-256 is unsuitable for storing passwords. Use salted password hashing with appropriate cost parameters.

**Treating MFA as only a UI step.** If challenge APIs do not bind session, account, and expiration, the additional factor can be replayed or mismatched.

**Failing to rotate sessions after login.** Old session IDs can be exploited in session fixation. Issue a new session after authentication and privilege elevation.

**Trusting email as a unique identifier in SSO.** Emails can change or collide across issuers. Use stable issuer and subject pairs per configuration.

**Accepting overly broad redirect URIs.** Wildcards or loose matching can create open redirects and leak authorization codes. Register exact URIs.

**Logging credentials.** Passwords, OTPs, cookies, tokens, or callback URLs can become account takeover material. Filter and redact sensitive data at every layer.

**Neglecting the recovery flow.** Attackers can bypass MFA if password reset or recovery factor changes are weaker than primary login. Protect recovery commensurately with risk.

## 19. Login endpoint review process

A review cycle can follow this sequence:

1. Collect login routes, APIs, SSO initiation/callbacks, MFA, re-authentication, and recovery endpoints.
2. Identify clients, hostnames, environments, Identity Providers, tenants, and Asset Owners.
3. Diagram the flow from client through edge, login service, directory, MFA, and session/token service.
4. Verify TLS, credential transport, password hashing, and directory access controls.
5. Check account enumeration, rate limiting, brute force, credential stuffing, and password spraying defenses.
6. Review MFA enrollment, challenges, recovery codes, and recovery workflows.
7. Check session rotation, cookie flags, timeouts, logout, and token revocation.
8. Verify OAuth/OIDC state, nonce, issuer, audience, redirect URI, and PKCE.
9. Check logs, alerts, sensitive data handling, and investigability.
10. Execute tests using approved accounts and data.
11. Record findings, evidence, Owners, priorities, and remediation deadlines.
12. Retest after fixes and update the attack surface inventory.

Each login endpoint should have an identifier, owner, environment, client type, authentication method, MFA policy, session mechanism, traffic limits, Identity Provider dependencies, and review evidence. Maintaining this information alongside the inventory enables security teams to track identity entry points and detect changes that increase account takeover risk.

## Conclusion

The login endpoint is the gateway for establishing identity and routinely faces automated abuse. Endpoint protection starts with a complete inventory of password, SSO, MFA, and recovery flows, followed by secure password verification, anti-enumeration responses, multi-dimensional rate limiting, phishing-resistant MFA, session rotation, and strict OAuth/OIDC validation. Logs must be sufficient for detection and investigation without containing credentials. Controlling the entire flow from login request to session or token reduces account takeover risk while preserving legitimate access.
