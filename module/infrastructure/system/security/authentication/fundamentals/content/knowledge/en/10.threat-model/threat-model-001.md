# Credential theft — Modeling and preventing credential theft

An attacker does not necessarily need to break cryptography or exploit a server vulnerability to take over an account. Simply obtaining a password, recovery code, private key, session cookie, or valid token allows them to act as a legitimate user within the scope that credential permits. Therefore, protecting authentication must begin with the question: **what is the proof demonstrating account control, what trust boundaries does it cross, and what happens if that proof is copied or used without authorization?**

This lesson belongs to the **Threat model** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The content applies threat modeling to credentials ranging from passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. Learners will identify assets, actors, attack paths, control points, and ways to verify the effectiveness of phishing, replay, and login abuse defenses.

## 1. Learning outcomes

After this lesson, learners can:

- Identify which credentials need protection, their value to an attacker, and the impact if stolen.
- Draw data flows and trust boundaries for registration, login, token issuance, session maintenance, and account recovery.
- Analyze attack paths such as phishing, adversary-in-the-middle, credential stuffing, malware/infostealers, session hijacking, OAuth abuse, and key theft.
- Use a structured modeling method to find weaknesses in people, devices, applications, IdPs, APIs, and support workflows.
- Select prevention, detection, response, and recovery measures appropriate to the credential type and risk level.
- Write test scenarios and metrics to verify that the system does not continue trusting exposed or revoked credentials.

## 2. What is credential theft?

**Credential theft** is the unauthorized collection, copying, hijacking, or exploitation of a subject's authentication proof. A credential can be a secret the user knows, an item/device the user possesses, a biometric characteristic verified by the system, a cryptographic key, or an access-bearing artifact issued after authentication.

Not every credential takes the form of a password:

| Authentication asset | Examples | Consequences when exposed or hijacked |
| --- | --- | --- |
| Secret the user knows | Password, PIN, recovery code | Unauthorized login, changing credentials, or recovering the account |
| One-time code | TOTP, SMS code, recovery code | Completing an MFA challenge or recovery while valid/conditions hold |
| Public-key credential | Passkey, FIDO security key, certificate private key | An attacker can forge signatures if they control the private key or signing device |
| Client/workload secret | API key, client secret, service private key | Calling APIs or impersonating a workload within the granted permissions |
| Token | Access token, refresh token, reset token, magic-link token | Accessing resources, refreshing permissions, or performing sensitive actions |
| Session identifier | Session cookie, session ID, login cookie | Taking over a session without repeating the credential entry step |
| Recovery data | Recovery email/phone, security questions, backup codes | Hijacking the password reset flow or adding a new login method |
| Credential management material | TOTP seed, key backup, secret store, passkey sync data | Creating or recovering credentials that can be used to access the account |

An exposed credential does not necessarily lead immediately to account takeover. The outcome also depends on lifetime, permission scope, device/key binding, MFA requirements, revocation capability, and detection mechanisms. However, modeling must treat credentials as **assets that can be abused**, not merely data strings to be encrypted.

### Distinguishing data exposure from usage hijacking

- **Plaintext password exposure:** the attacker knows the secret and can try logging into that service or other services if the user reuses passwords.
- **Password hash exposure:** does not immediately mean they can log in, but weak hashes or common passwords can be cracked offline. Unique salts and slow password hashing functions increase the cost of attack.
- **Bearer access token exposure:** whoever obtains the token can use it until expiration/revocation, even without knowing the original password.
- **Public key exposure:** usually not enough to impersonate the subject; public keys are designed to be shared. The serious risk is exposing the **private key** or hijacking the device holding the key.
- **Session cookie exposure:** can allow taking over an authenticated session; changing the password does not necessarily invalidate all old sessions automatically if the system lacks a revocation mechanism.

## 3. Modeling scope and assets to protect

Before listing threats, define which systems are in scope. A credential theft model typically includes:

1. Web applications, mobile applications, and APIs.
2. Registration, login, MFA, passkey, and device management services.
3. Identity Provider/Authorization Server (IdP/AS), SSO systems, and account linking.
4. Password stores, session stores, token stores, secret managers, and key/certificate management systems.
5. Email/SMS/push channels, helpdesk, recovery workflows, and security notifications.
6. Deployment infrastructure, CI/CD, logs, analytics, administrative devices, and service accounts.

Do not limit the model to the login page. An attack path can start with a phishing email, go through the browser, grab a cookie, and then call an API with a token; or start from a secret in a pipeline, impersonating a workload to read data.

### Asset catalog and protection objectives

| Asset | Protection objective | Modeling questions |
| --- | --- | --- |
| Passwords and password hashes | Confidentiality, offline cracking resistance, reuse prevention | Which algorithm and parameters does the hash use? Who has read access to the hash store and backups? |
| Passkeys/private keys | Confidentiality and integrity of signing operations | Where is the key stored, is it synced, and who can ask the device to sign? |
| MFA seeds and recovery codes | Confidentiality, single-use/purpose-bound | Where can they be exported or copied? Can they be revoked and reissued? |
| Access/refresh tokens | Confidentiality, proper audience/scope, lifetime, and revocability | Which logs, browser storage, proxies, or devices does the token pass through? |
| Session cookies | Confidentiality, integrity, session binding | Can cookies be exposed via XSS, shared devices, or support channels? |
| Certificates and private keys | Confidentiality, workload identity, key lifecycle | Who issues, stores, rotates, and revokes certificates? |
| Identity and linking data | Integrity, correct subject/tenant | Can accounts be wrongly linked by email or can the issuer be altered? |
| Recovery flows | Only the legitimate account owner can recover | Can the helpdesk bypass MFA? Is the recovery channel independent of the lost credential? |
| Logs and alerts | Integrity, investigability, minimizing data exposure | Do logs contain tokens, recovery codes, biometric data, or secrets? |

Assets should be ranked by impact if compromised: admin accounts, accounts with billing privileges, sensitive data, support staff accounts, workload identities, and regular user accounts can carry very different consequences.

## 4. Trust boundaries and data flows

Modeling must show where data/credentials travel from and to, who has permission to read or use them, and where authentication decisions are made.

```mermaid
flowchart LR
    U[User] -->|Credential / action| D[Device and browser]
    D -->|HTTPS: login request| A[Application / BFF]
    A -->|Authentication request| I[IdP / Authentication Service]
    I -->|Verify password, MFA, passkey| I
    I -->|Code / token / result| A
    A -->|Session / token| S[Session and token store]
    A -->|Token / principal| R[Resource API]
    R -->|Authorization check| DB[(Business data)]
    H[Email / SMS / Helpdesk] -->|Recovery / notification| I
    K[Secret manager / KMS] -->|Service keys and secrets| I
    K -->|Service keys and secrets| A
```

This diagram is only a conceptual map. When building a threat model for a specific system, clearly draw bidirectional flows, protocols, credential types, storage components, out-of-band channels, and trust boundaries. For example:

- User devices are not implicitly trustworthy: they may have malware, malicious extensions, XSS, or be used by someone else.
- Browsers and client apps are not the final authority on identity or permissions.
- The IdP may be trusted for authentication results as configured, but the application must still verify the issuer, audience, nonce/state, and mapped internal account.
- Resource APIs must check tokens and permissions at each resource; never trust `user_id`, `role`, or `tenant_id` sent directly by the client.
- Email/SMS/helpdesk are channels with their own workflows and assurance levels; never assume they are as strong as passkeys.
- Logs, backups, pipelines, and secret stores are often overlooked but can concentrate many high-value credentials.

### A specific flow to document

For each flow, document at a minimum:

| Field | Example |
| --- | --- |
| Source and destination | Browser → BFF → IdP → BFF → API |
| Sensitive data | Password, authorization code, PKCE verifier, access token, session cookie |
| Protocol/channel | HTTPS, OIDC Authorization Code + PKCE, session cookie |
| Access privileges | User, workload, helpdesk, service account, admin |
| Existing controls | TLS, state, nonce, MFA, token audience, HttpOnly cookie |
| Failure states | Invalid credential, bad callback, expired token, IdP outage |
| Revocation and response | Disable credential, revoke token, terminate session, reset key |

## 5. Identifying threat actors and motives

Not every attacker has the same capabilities. Grouping them helps identify feasible attack paths and appropriate countermeasures:

| Actor | Typical capabilities | Potential objectives |
| --- | --- | --- |
| Automated bots | Password guessing, testing leaked credentials, generating high traffic | Mass account takeover, fraud, causing overload |
| Targeted phisher | Setting up fake pages, sending deceptive messages, manipulating login flows | Stealing passwords, OTPs, recovery codes, or tricking approval |
| Adversary-in-the-middle groups | Staging a proxy/intermediary site to relay the login session | Obtaining credentials or post-authentication tokens/sessions |
| Infostealer/malware operators | Reading browser data, cookies, clipboard, files, or saved login info | Hijacking already-logged-in sessions and accounts |
| Insider or compromised support account | Accessing admin tools, support data, reset workflows | Bypassing MFA, changing recovery channels, extracting secrets |
| Infrastructure intruder | Accessing logs, databases, CI/CD, backups, secret managers | Stealing hashes, tokens, API keys, private keys |
| Supply chain attacker | Exploiting packages, dependencies, extensions, or pipelines | Harvesting secrets across multiple environments |

Identify **motives and impacts**: taking over accounts for financial gain, data exfiltration, impersonating staff, accessing another tenant, spreading spam, maintaining persistence, or disrupting services. The same credential theft technique can have different priority levels depending on the privileges of the affected account.

## 6. Common credential theft attack paths

### 6.1. Phishing and real-time phishing

Attackers spoof login pages, support messages, or verification requests so users voluntarily enter credentials. With code-entry MFA methods, attackers can relay the password and OTP to the real service while the code is still valid. This is why **MFA does not automatically equal phishing resistance**.

Commonly exploited weaknesses:

- Users do not recognize the true origin/domain of the login page.
- Applications allow arbitrary redirect URIs or return URLs.
- OTP/SMS/push is treated as sufficient proof for every action.
- Users are pressured into repeatedly approving push prompts or entering codes on fake requests.
- Support workflows ask users to send codes, passwords, or recovery codes over chat/email.

Priority controls: origin-bound passkeys/WebAuthn or security keys, approval flows that display context, redirect/callback protection, user guidance, and phishing reporting channels. Fallback policies must be designed for users who cannot use phishing-resistant methods, avoiding uncontrolled weaker bypasses.

### 6.2. Adversary-in-the-middle (AiTM) and session theft

An intermediary site can relay interactions between the user and the real service, then capture the issued cookie or token if the authentication flow and environment allow it. In that case, the password may no longer be the primary target; the **authenticated session** is the valuable asset.

Controls:

- Prefer origin-bound phishing-resistant methods; protect devices and browsers.
- Session cookies with appropriate `Secure`, `HttpOnly`, and `SameSite`; mitigate XSS and protect against CSRF.
- Rotate session IDs after login and privilege level changes.
- Access tokens with narrow audience/scope and appropriate lifetimes; use sender-constrained tokens if the environment supports them.
- Maintain session/token revocation mechanisms and anomalous session detection.

### 6.3. Credential stuffing and password spraying

**Credential stuffing** uses leaked username/password pairs from elsewhere to test against the target service. **Password spraying** tries a few common passwords across many accounts to evade per-account limits.

Controls should combine:

- Blocking common passwords or those appearing in breached datasets when setting/changing passwords.
- Using dedicated password hashing with unique salts and appropriate parameters; protecting databases and backups.
- Multi-dimensional rate limiting (account, IP, device, ASN/risk signals), automation detection, and adaptive step-up mechanisms.
- MFA/passkeys, unusual login alerts, and workflows for handling potentially compromised accounts.
- Avoiding hard account lockouts after a low number of failed attempts, as this can be abused to cause denial of service.

### 6.4. Infostealers and device malware

Malware can extract cookies, tokens, browser-saved passwords, clipboard data, or configuration files. Malware running under the user's privileges can act as the user on the device; some variants also search for data from chat apps, developer tools, or secret files.

Controls include keeping OS/browsers updated, endpoint protection, reducing local admin privileges, separating development and personal environments, protecting secret stores, limiting long-lived tokens, detecting risky devices, and revoking sessions after incidents. Passkeys do not automatically protect every action if the device is compromised and an attacker can trigger the user/device to sign.

### 6.5. Theft of tokens, API keys, and workload secrets

Tokens/API keys can leak via source code, config files, logs, crash reports, CI output, container images, support tickets, or misconfigured storage. Workload credentials often carry broad permissions and receive less monitoring than user accounts.

Controls:

- Use a secret manager/KMS, least privilege, and separate secrets by environment and workload.
- Never hardcode secrets in source code, images, or config variables that can be dumped.
- Use workload identity or short-lived credentials instead of static keys whenever feasible.
- Rotate and revoke keys/tokens; audit secret access history.
- Restrict audience, scope, lifetime, and sender constraints; verify tokens at the API.
- Scan repos/pipelines for secrets and maintain an immediate response workflow upon leak detection.

### 6.6. Compromising MFA and recovery workflows

Attack paths can target phone numbers (SIM swap), recovery emails, recovery codes, MFA devices, helpdesk, or factor-change workflows. If recovery is weaker than login, attackers can bypass all investments in MFA.

Controls:

- Strong random recovery codes, shown once, stored securely, single-use, and revocable/reissuable.
- Changing recovery factors requires sufficiently fresh authentication, notifications, and potentially a risk-based waiting period.
- Helpdesk must not reset MFA based solely on public info or guessable answers.
- Recovery workflows require evidence independent of the lost/compromised factor.
- Monitor phone/email changes, passkey additions, password changes, and new sessions.

### 6.7. Identity linking and OAuth consent abuse

Attackers can trick users into granting permissions to malicious OAuth apps, or exploit automatic account linking by email. The outcome can be an external app gaining data access, or the attacker's identity being attached to the victim's account.

Controls: verify issuer/client/audience, limit scopes, clearly display consent permissions, control app allowlists/lists, require authenticating the internal account before linking, do not auto-merge solely on matching email, and allow revoking grants/tokens.

## 7. Modeling with STRIDE and attack trees

STRIDE helps review threat categories across each component/flow. Do not use the table as a mechanical checklist; tie each item to actual assets, boundaries, and impacts.

| STRIDE category | Examples in credential theft | Questions/controls |
| --- | --- | --- |
| **Spoofing** | An attacker uses stolen passwords/tokens/keys to impersonate a user or workload | Where is proof verified? Is there protection against phishing, replay, and issuer spoofing? |
| **Tampering** | Modifying callbacks, claims, scopes, redirect URIs, or linking info | Do signatures, state, nonce, PKCE, DB constraints, and input validation protect integrity? |
| **Repudiation** | Unable to determine who added a credential, changed MFA, or used a recovery code | Are there immutable audit events with timestamps, actor, session, and proper correlation IDs? |
| **Information disclosure** | Tokens/passwords/OTPs/secrets appearing in logs, backups, or telemetry | Are secrets logged, shared, backed up, or accessed with excessive privilege? |
| **Denial of service** | Password spraying locks accounts; MFA attempts overload helpdesk | Do rate limits balance security and availability? |
| **Elevation of privilege** | Overly broad token scopes, wrong admin linking, bypassing MFA via recovery | Are permissions least-privilege and checked per action/resource? |

### Attack tree: taking over an account

```mermaid
flowchart TD
    A[Account takeover] --> B[Obtain credential]
    A --> C[Hijack session or token]
    A --> D[Bypass auth/recovery workflow]
    B --> B1[Phishing / AiTM]
    B --> B2[Credential stuffing]
    B --> B3[Malware / infostealer]
    B --> B4[Database / secret leak]
    C --> C1[Cookie theft]
    C --> C2[Access / refresh token exposure]
    C --> C3[Device or key compromise]
    D --> D1[SIM swap / MFA fatigue]
    D --> D2[Unauthorized helpdesk reset]
    D --> D3[Improper identity linking]
```

The attack tree above describes the goal and possible branches at a conceptual level. For each branch, the development team needs to add prerequisites, affected assets, detectability, existing controls, and mitigations. Branches can combine: for example, phishing steals a password, then recovery is abused to swap factors, followed by creating a long-lived session/token.

## 8. Risk assessment and remediation prioritization

Do not prioritize solely by threat count. Evaluate:

- **Impact:** financial, data, admin privileges, reputation, continuity, and contractual obligations.
- **Likelihood:** prevalence of technique, exposure level, exploitation difficulty, presence of bots or targeted campaigns.
- **Detectability:** whether logs/alerts are timely enough, and whether legitimate behavior can be distinguished from attacks.
- **Access persistence:** how long tokens/sessions live, how fast revocation works, and whether privileges can expand further.
- **Blast radius:** one account, many accounts, other tenants, or entire workloads.

Example matrix:

| Scenario | Potential impact | Modeling priority |
| --- | --- | --- |
| Regular account password leaked, with phishing-resistant MFA and anomaly detection | Medium, depends on data privileges | Check reuse, recovery, sessions, and post-login actions available |
| Broad-privilege bearer refresh token exposed | High, can maintain access and mint new tokens | Lifetime, rotation, reuse detection, family revocation, and store protection |
| Admin/helpdesk account compromised | Very high, can reset others' credentials | Phishing-resistant step-up, authorization, dual control, audit, and alerts |
| Production workload private key leaked | Very high, can impersonate the service | Issuance, HSM/KMS, scope, rotation, revocation, and environment isolation |
| User's recovery email compromised | High if email is the sole channel | Independent proof, channel changes, notifications, and handling active sessions |

Document assumptions and uncertainties explicitly. For instance, if it is unknown whether access tokens can be revoked immediately, do not assume they can; mark it for verification and testing.

## 9. Preventive controls across the credential lifecycle

Effective defense must span from credential issuance to revocation.

### 9.1. Registration and provisioning

- Verify the right person/organization based on risk level and business needs; avoid collecting unnecessary identity data.
- Prevent bot registrations, weak credentials, and reuse of common passwords.
- When enrolling passkeys/certificates/MFA, authenticate the target account freshly enough, record the device/credential, and notify of changes.
- Protect seeds, private keys, recovery codes, and workload secrets in appropriate storage.
- For certificates, control issuance workflows, subject/SAN identities, lifetimes, renewals, revocation, and key usage rights.

### 9.2. Storage

- Passwords must not be stored in plaintext or reversible encryption; store dedicated password hashes with a unique random salt per password. Choose algorithms and parameters per current recommendations, infrastructure capacity, and benchmarking. Argon2id is usually a suitable choice; if using bcrypt/scrypt/PBKDF2, configure properly and plan for upgrades.
- Do not use standalone SHA-256 or general-purpose fast hash functions for password storage.
- Private keys should reside in secure hardware, OS keystores, HSM/KMS, or a secret manager suited to the deployment model; restrict export and usage permissions.
- Random tokens can be stored as hashes/handles when needed for matching, revocation, or single-use; never write raw tokens to logs.
- Backups, staging, debug data, and analytics must be protected equivalently to the primary store if they contain credentials.

### 9.3. Authentication and session issuance

- Prefer passkeys/WebAuthn or phishing-resistant methods for high-risk accounts and actions.
- For passwords, defend against credential stuffing, password spraying, and automated guessing; do not let error messages leak account existence.
- Bind OIDC authorization requests/responses with registered redirect URIs, state, PKCE, and nonce where applicable; verify issuer/audience/signature/claims.
- Issue a new session ID after login and privilege changes; session cookies should have appropriate `Secure`, `HttpOnly`, and `SameSite`.
- Tokens should have narrow audience and scope, and reasonable lifetimes; consider sender-constrained tokens and revocation mechanisms.

### 9.4. Maintenance and changes

- Require re-authentication/step-up before changing credentials, recovery channels, identity links, or financial actions.
- Let users view active devices/sessions and revoke suspicious sessions.
- Notify via verified channels when a passkey is added, password changed, MFA modified, IdP linked, or account reset.
- Monitor unusual token refreshes, logins from new devices, tenant changes, permission changes, and anomalous API behavior.
- Rotate keys/secrets per lifecycle and risk events; avoid sharing credentials across dev/test/prod environments.

### 9.5. Recovery and revocation

- Recovery workflows must not be significantly weaker than normal login.
- When a credential is suspected compromised: disable the credential, revoke refresh tokens/sessions, review still-valid access tokens, related keys/certificates, and workload permissions.
- Changing a password does not automatically ensure all old tokens/cookies are invalidated; verify revocation mechanisms and session state.
- For certificates, revoke via PKI/OCSP/CRL or corresponding management mechanisms; verify that services actually honor revocation status.
- Reissue credentials after verifying the account owner and remediating compromised devices/channels.

## 10. Defenses by credential type

| Type | Prominent risks | Core controls |
| --- | --- | --- |
| Password | Phishing, reuse, stuffing, offline cracking from hash | Slow salted password hash, common/breached password checks, MFA/passkey, rate limit and detection |
| SMS OTP | SIM swap, code forwarding, real-time phishing | Use only when risk-appropriate, stronger alternatives, monitor SIM/channel changes |
| TOTP | Phishing active codes, seed exposure | Protect seed, per-transaction verification, attempt limits, secure seed revocation/reissuance |
| Push MFA | MFA fatigue, accidental approval | Number matching/context, push rate limits, alerts and canceling unusual requests |
| Passkey/WebAuthn | Device/sync account compromise, abuse on controlled device | Origin/RP ID validation, policy-based user verification, protect device and sync account, credential revocation |
| Certificate | Private key leak, mis-issuance, delayed revocation | HSM/KMS, issuance policy, key rotation, lifetime, revocation, and monitoring |
| Bearer access token | Token theft and replay | TTL, audience/scope, secure storage, no logging, revoke; sender constraint where appropriate |
| Refresh token | Access persistence, token reuse | Rotation, reuse detection, family revocation, client protection |
| Session cookie | XSS, malware, shared devices, session fixation | HttpOnly/Secure/SameSite, rotate session ID, CSP/XSS defense, timeout/revoke |
| API key/client secret | Leaks in source, CI/CD, logs, images | Secret manager, workload identity, narrow scope, rotation, secret scanning |
| Recovery code/reset token | Exposure, reuse, social engineering | Strong randomness, TTL, single-use, secure storage, notifications, and helpdesk controls |

### Do passkeys eliminate credential theft?

Passkeys defeat traditional phishing because authentication signing is bound to the registered origin/RP ID; a spoofed site cannot simply ask a passkey for a different origin and get a signature usable on the real site. However, the model still needs to consider:

- Can the cloud account or device syncing passkeys be compromised?
- Does the user's device have malware, or can someone else unlock it?
- Can the user be tricked into approving an action on an already logged-in device?
- Are recovery and adding a new passkey sufficiently strong?
- Can the session/token issued after passkey success be stolen?

Thus, passkeys significantly reduce a class of attack paths, but do not replace session management, endpoint security, secure recovery, and authorization.

## 11. Detecting credential theft

Prevention can fail. Systems need early detection of signs that credentials were stolen or used out of context.

### Observable signals

- Multiple failed logins on an account or group of accounts from multiple sources.
- One password/credential tried across many accounts; a successful login following an anomalous series of attempts.
- Successful login from a new device, unusual location/ASN, or after a recovery channel change.
- A session performing sensitive actions immediately after adding a credential, changing MFA, or linking an IdP.
- A refresh token reused after rotation; an access token appearing at an inappropriate client/audience.
- An account having multiple concurrent sessions with different behavior or accessing data inconsistent with history.
- Multiple push MFA requests denied followed by one accepted.
- Email/phone changes, passkey additions, password resets, and logins from unfamiliar devices occurring close together.
- API keys or secrets appearing in repos/logs/public artifacts; workloads calling APIs from unexpected environments.

Do not rely on a single signal like an IP address change to conclude account takeover. Users traveling, using VPNs, or on mobile networks can generate similar signals. Combine multiple signals, account sensitivity, and executed behavior to reduce false positives.

### What should security logs record?

Record the event, timestamp, internal actor/account ID, method, result, categorized denial reason, non-sensitive session/device ID, IP/device per privacy policy, IdP/issuer, audience/scope, credential change operations, and correlation ID. Protect logs from unauthorized modification/deletion and restrict access.

**Do not log** passwords, OTPs, MFA seeds, recovery codes, authorization codes, full access/refresh/ID tokens, session cookies, private keys, or raw biometric data. If specific token investigation is needed, use a safe identifier such as `jti` or a fingerprint designed not to allow secret recovery.

## 12. Responding when stolen credentials are detected

A practical playbook needs incident classification and a clear response order:

1. **Verify and scope:** identify potentially affected accounts, credentials, devices, tenants, APIs, and assets; distinguish credential exposure from already-used sessions.
2. **Block ongoing access:** lock or restrict accounts per policy, revoke sessions and refresh tokens, disable exposed API keys/certificates/keys; assess still-valid access tokens.
3. **Protect recovery channels:** check email/phone, MFA devices, helpdesk, and IdP links; do not send new codes to a potentially compromised channel.
4. **Verified credential reset:** verify the account owner via independent evidence; reissue passwords/passkeys/seeds/certificates; do not just force a password change if tokens/devices remain controlled.
5. **Investigate scope:** review logins, refreshes, APIs, data changes, added credentials, identity links, and workload activity.
6. **Recover and notify:** restore permissions in order, notify via trusted channels, support business impact remediation, and meet applicable compliance obligations.
7. **Eradicate root cause:** clean devices or pipelines, patch weaknesses, rotate related secrets, increase monitoring, and check similar attack paths.
8. **Post-incident review:** record time to detect, time to revoke, blast radius, root cause, and measures to prevent recurrence.

### Why changing the password alone is not enough

If an attacker already took a session cookie or refresh token, changing the password might not revoke them. If the recovery email is compromised, the attacker can reset the new password. If malware remains on the device, new credentials can continue to be stolen. Response must address **all related credentials, sessions, devices, and recovery channels**, not just the password.

## 13. Real-world scenario: admin account takeover

An operations staff member uses a password and TOTP to log into the admin console. The staff member receives a phishing email claiming their session is about to expire, opens a login page resembling the real service, and enters their password and TOTP code. The attacker relays those details to the real IdP, obtains a valid session, and accesses the console. Afterward, the attacker adds another login method and creates an API key to maintain access.

### Attack path model

| Stage | Event | Asset at risk |
| --- | --- | --- |
| 1 | Phishing email leads to intermediary page | Password |
| 2 | User enters TOTP; code is relayed within validity window | MFA factor |
| 3 | Attacker completes login with real IdP | Authenticated session |
| 4 | Session cookie/token is used from another environment | Session credential |
| 5 | Adding login method/API key | Persistence credential |
| 6 | Using admin privileges to access data and configuration | Business assets, tenants, system secrets |

### Controls that could prevent or reduce damage

- Use phishing-resistant passkeys/security keys for admin accounts.
- Separate admin privileges, require step-up for adding credentials and creating API keys; consider requiring dual approval for special actions.
- Instant alerts when adding login methods, changing MFA, or creating keys.
- Tokens/sessions with appropriate lifetimes and scopes; monitor new sessions and revoke rapidly.
- Restrict API keys by workload, audience, IP/network where appropriate, permissions, and lifetime; do not let keys inherit full admin privileges.
- Maintain audit logs for credential operations and alert when changes occur immediately after an unusual login.

### Response

Terminate sessions, revoke newly created tokens/API keys, verify and reset credentials, inspect the staff member's device, review admin actions, assess accessed data, and confirm no unauthorized login methods remain. If only the password is changed while sessions and API keys remain, the attacker can keep accessing the system.

## 14. Acceptance criteria and testing

A threat model only has value when translated into controls and verifiable tests. Examples:

| Threat / scenario | Test | Expected result |
| --- | --- | --- |
| Credential stuffing | Send controlled anomalous login sequences on test accounts | Rate limiting/detection activates without exposing accounts or locking out masses of innocent users |
| Phishing/redirect abuse | Try callback or return URL not in the trusted allowlist | Rejected; does not redirect to external domain |
| Login CSRF | Send callback with missing, wrong, expired, or already-used state | No session created; security event logged |
| OIDC mix-up | Use response from a different issuer/client than the transaction | RP rejects due to wrong issuer/audience/transaction |
| Replay OTP/recovery code | Reuse a consumed or expired code | Rejected and credential/session unchanged |
| Session theft | Use a revoked or expired session cookie | Backend rejects; related sessions handled per policy |
| Refresh token theft | Use an old refresh token after rotation | Reuse detected and related token family/sessions revoked as designed |
| Secret leak in CI/logs | Scan test artifacts and logs with secret scanning | No active secrets found; if found, revocation workflow is triggered |
| Recovery bypass | Helpdesk receives reset request without sufficient proof | Cannot bypass MFA/change recovery channel without authorization |
| Wrong account linking | IdP returns matching email but unlinked issuer/subject | Not automatically attached to the internal account |
| Key/certificate compromise | Revoke a test certificate/key and call service with old credential | Service rejects within the committed revocation window |
| Over-broad token permissions | Use a token with scope/audience inappropriate for the API | API rejects; cannot access other tenants/resources |

Tests must run in authorized environments using test accounts and test data; never use real user credentials or test against unauthorized external systems.

## 15. Metrics to evaluate defense effectiveness

| Category | Suggested metrics | Interpretation |
| --- | --- | --- |
| Login | Login success/failure rate by method, false rejection rate | Measures both security and experience; segment by device/user group |
| Attacks | Number of reported or confirmed credential stuffing, password spraying, phishing campaigns | Distinguish suspicious traffic from confirmed account takeover incidents |
| Session/token | Number of refresh reuses, revoked tokens, effective revocation time | Measures ability to block access post-incident |
| MFA/passkey | Phishing-resistant method adoption rate, step-up completion rate, MFA fatigue count | Evaluate both protection level and user completion ability |
| Recovery | Recovery tickets, handling time, manual reset rate, helpdesk bypass cases | Find workflow weaknesses and friction |
| Response | Mean time to detect (MTTD), mean time to revoke/contain, account/tenant blast radius | Evaluate detection speed and damage containment |
| Workload credentials | Number of static secrets, average lifetime, rotation count, secret scanning findings | Assess exposure level of machine-to-machine secrets |

Do not optimize a single metric in isolation. For example, tightening account lockouts may reduce successful bot logins but also block legitimate users and create DoS opportunities. Goals should align with incident reduction, revocation time, false positive rate, and support cost.

## 16. Self-check exercise

A SaaS platform has three account groups: regular users, tenant admins, and service accounts used for data sync. Users log in with password + TOTP; admins can use passkeys; service accounts use long-lived API keys. When staff forget passwords, helpdesk can send a recovery link via email.

Tasks:

1. List at least six different credential/session assets and rank them by impact if exposed.
2. Draw the flow from login to API, clearly indicating trust boundaries and where tokens/secrets are stored.
3. State three attack paths that could lead to admin account takeover, including one via recovery and one via session.
4. Choose prevention, detection, and response measures for each attack path.
5. Propose how to replace long-lived API keys with workload identity or short-lived credentials; describe the revocation mechanism.
6. Write at least five testable acceptance criteria, including replay, revoked tokens, and helpdesk resets.

**Evaluation hint:** a good answer does not merely list "enable MFA" or "use encryption." It must specify which credential, how the attacker obtains it, which component could be controlled, what privileges are gained upon takeover, which controls prevent/detect/limit damage, and how to prove the controls work.

---

**Takeaway:** credential theft is a problem spanning the entire authentication lifecycle. Protect **secrets and keys**, as well as **tokens, sessions, devices, linking workflows, and recovery**. A strong threat model clearly describes assets, actors, data flows, trust boundaries, attack paths, controls, detection signals, and testing methods—enabling engineering teams to reduce account takeover likelihood and limit damage when a credential is still exposed.
