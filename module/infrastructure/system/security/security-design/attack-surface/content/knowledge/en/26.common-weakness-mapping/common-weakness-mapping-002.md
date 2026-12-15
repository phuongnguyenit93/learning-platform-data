# Authentication weakness

Authentication weakness is a flaw in how a system verifies a user, device, service, or workload requesting access. Weaknesses can lie in accepting insufficient credentials, failing to properly verify identity proofs, permitting unlimited password attempts, mishandling MFA, overly permissive account recovery, insecure session management, or trusting tokens from inappropriate issuers or audiences. When authentication fails, attackers can gain access using forged identities, take over legitimate accounts, or retain access after credentials have been revoked.

Authentication is part of the attack surface because every entry point that can establish or continue an access session depends on identity verification mechanisms. Those entry points include web logins, mobile apps, APIs, CLIs, VPNs, remote administration, identity providers, password resets, MFA enrollment, OAuth/OIDC callbacks, SAML assertion consumers, service-to-service endpoints, and administrative devices. A system with a strong login page can still be compromised via a weak recovery endpoint, a legacy API without authentication, or a service account using a long-lived secret.

Authentication must be distinguished from authorization. Authentication answers "who is the caller and is the proof valid"; authorization answers "which actions is that caller allowed to perform on which resources". Successful authentication does not mean the user is allowed to read all tenants, call every API, or perform all administrative operations. Both layers must be checked independently and bound properly to principal, session, token, and resource.

In common weakness mapping, authentication weaknesses should be mapped from technical symptoms to root causes, entry points, impacts, CWEs, or related control groups. For instance, accepting an identity without adequate verification may relate to CWE-287; lacking an authentication step on a sensitive function may relate to CWE-306; inadequate authentication attempt limits may relate to CWE-307; weak passwords may relate to CWE-521; hardcoded credentials may relate to CWE-798; sessions failing to expire properly may relate to CWE-613. A real-world flaw may span multiple categories, so CWE IDs aid classification and communication rather than replacing root cause analysis.

## Learning objectives

After this lesson, you can:

- Explain authentication weakness and distinguish authentication from authorization.
- Inventory authentication points for humans, devices, services, and workloads.
- Identify flaws in passwords, credential storage, MFA, recovery, and account lifecycles.
- Analyze credential stuffing, password spraying, brute force, phishing, and session theft.
- Evaluate session cookies, bearer tokens, refresh tokens, JWTs, and federation.
- Identify missing authentication, weak authentication, and authentication bypass.
- Map symptoms to appropriate CWEs and control groups.
- Design authentication policies by risk level and principal type.
- Protect APIs, machine identities, service accounts, and emergency access.
- Establish logging, monitoring, and detection for authentication activity.
- Test authentication using test identities and synthetic data within approved scope.
- Handle account takeover incidents, revoke sessions, and improve identity lifecycle processes.

## 1. Scope of authentication

### 1.1. What is authentication?

Authentication is the process of verifying a principal based on evidence accepted by the system. A principal may be:

- Human user: employee, customer, administrator, vendor.
- Device: laptop, mobile device, appliance, IoT.
- Service/workload: microservice, job runner, serverless function, container.
- Automation identity: CI/CD runner, scheduled job, deployment agent.
- External organization: partner or identity linked via federation.

Authentication evidence may belong to one or more categories:

- **Knowledge factor:** something the user knows, such as a password or PIN.
- **Possession factor:** something the user possesses, such as a security key, authenticator device, or certificate.
- **Inherence factor:** biometric characteristics such as fingerprint or face.
- **Workload/device identity:** certificate, hardware-backed key, attestation, or token issued to a workload.

Two pieces of evidence constitute MFA only if they belong to independent factors by design. Two passwords, or a password plus a security question, do not form two independent factors.

### 1.2. Authentication and authorization

| Aspect | Authentication | Authorization |
|---|---|---|
| Question | Who is calling? | What are they allowed to do? |
| Input | Credential, certificate, token, assertion | Principal, action, resource, context |
| Outcome | Verified principal/session or denial | Allow, deny, or require additional conditions |
| Example | Verifying password and security key | Allowing a user to read their own profile |
| Typical flaw | Forged credential accepted | Valid user accesses out-of-scope object |

An API must verify the token before using the principal, then check permissions and resource scope. Never rely on a client-sent `authenticated` flag as proof of authentication.

### 1.3. Authentication surface

The inventory must cover:

- Login, logout, and session renewal.
- Registration, invitation, and account activation.
- Password change, reset, and recovery.
- MFA enrollment, challenge, reset, and removal.
- SSO, OIDC, OAuth, and SAML endpoints.
- API keys, personal access tokens, and machine credentials.
- SSH, VPN, bastion, remote desktop, and admin consoles.
- Service accounts and workload identities.
- Device enrollment, certificate issuance, and attestation.
- Support impersonation and emergency access.
- Legacy APIs, mobile deep links, CLIs, and alternate hostnames.
- Login fallbacks when an identity provider or MFA provider fails.

A feature may lack a UI yet still be an authentication entry point. Inspect routes, protocols, APIs, and runtime behavior.

### 1.4. Trust boundaries

Authentication typically occurs at one or more trust boundaries:

- Internet to application.
- Browser/mobile to API.
- Application to identity provider.
- Gateway to backend.
- Workload to cloud control plane.
- Organization to partner identity.
- Human operator to management plane.
- Device to enrollment service.

Each boundary must define issuer, trust anchor, credential type, validation rules, audience, expiration, revocation, and fallback behavior.

## 2. Classification of authentication weaknesses

### 2.1. Common flaw categories

| Category | Symptom | Potential impact |
|---|---|---|
| Missing authentication | Sensitive function does not verify caller | Unauthorized access |
| Improper authentication | Incomplete or incorrect identity verification | Identity spoofing |
| Weak password policy | Guessable or reused passwords | Account takeover |
| Credential exposure | Secrets in source, logs, images, or URLs | Credential compromise |
| Brute-force weakness | No attempt limits or lack of detection | Credential guessing |
| MFA weakness | MFA vulnerable to phishing, bypass, or fatigue | Authentication layer bypass |
| Recovery weakness | Account reset relies on weak evidence | Account takeover |
| Session weakness | Session fixation, token theft, improper expiration | Session hijacking |
| Federation weakness | Wrong issuer, audience, signature, or redirect | Token/assertion spoofing |
| Machine identity weakness | Shared keys or long-lived tokens | Lateral movement |
| Lifecycle weakness | Old accounts remain active | Access from invalid principals |
| Fallback weakness | Provider failure bypasses authentication | Fail-open |

### 2.2. Reference CWE IDs

| CWE | Topic | Related example |
|---|---|---|
| CWE-287 | Improper Authentication | Incorrect identity verification |
| CWE-306 | Missing Authentication for Critical Function | Sensitive function requires no authentication |
| CWE-307 | Improper Restriction of Excessive Authentication Attempts | Allowing excessive authentication attempts |
| CWE-521 | Weak Password Requirements | Weak password requirements |
| CWE-522 | Insufficiently Protected Credentials | Credentials not adequately protected |
| CWE-256 | Plaintext Storage of a Password | Storing passwords in plaintext |
| CWE-798 | Use of Hard-coded Credentials | Credentials embedded in source/images |
| CWE-613 | Insufficient Session Expiration | Sessions remain valid too long |
| CWE-384 | Session Fixation | Session identifier not rotated at the proper time |
| CWE-640 | Weak Password Recovery Mechanism for Forgotten Password | Recovery easily abused |
| CWE-916 | Use of Password Hash With Insufficient Computational Effort | Password hash lacks sufficient cost |

CWE mapping depends on actual evidence and root cause. For example, an unauthenticated endpoint may be described by CWE-306; if the issue is flawed identity verification logic across multiple flows, CWE-287 may fit better. Do not assign IDs based solely on finding titles.

### 2.3. Mapping from symptom to root cause

| Symptom | Root cause to inspect | Evidence to collect |
|---|---|---|
| Login without credentials | Route missing auth middleware or misplaced trust | Route config, request traces |
| Password spraying succeeds | Weak rate controls and MFA | Auth logs, account policies |
| Password reset hijacks account | Weak recovery factor | Reset flow, token lifecycle |
| Token works on another API | Audience not checked | Token claims, verifier config |
| Logout leaves token usable | Inadequate revocation/expiration | Session store, token tests |
| Admin session skips MFA | Policy not enforced per action | Policy decisions, admin routes |
| Service uses shared secret | Weak identity provisioning | Secret inventory, deployment configs |
| Former employee account still active | Unsynchronized deprovisioning | HR/IdP/app lifecycle logs |

## 3. Credential and password weaknesses

### 3.1. Weak or guessable passwords

Weak passwords may be short, common, based on names/company names, keyboard patterns, or public information. Password reuse means a credential leak at another service can compromise internal accounts.

Controls:

- Allow long passwords and support password managers.
- Block common passwords and known breached passwords.
- Do not require arbitrary periodic password changes without signs of compromise or policy mandates; prioritize rotation upon evidence.
- Do not use personal or public information as password hints.
- Support paste and autofill so users can use password managers.
- Do not silently truncate passwords.
- Set reasonable maximum length limits and handle Unicode consistently.
- Enforce stricter policies for privileged and recovery accounts.

### 3.2. Password storage

Applications must never store plaintext passwords. Passwords must be processed using a dedicated password-hashing function with a unique salt per credential and cost parameters suited to system capacity.

Common choices include Argon2id, scrypt, or bcrypt with evaluated and maintained configurations. PBKDF2 may be used where compatibility or compliance standards require, using appropriate parameters. Do not use plain SHA-256 or general-purpose fast hashes for passwords.

If the system uses a pepper, store the pepper outside the database in a secret/key manager with rotation/recovery procedures. When a user logs in successfully with an older hash, rehash to updated parameters if policy permits.

### 3.3. Hardcoded credentials

Credentials may be embedded in:

- Source code and git history.
- Mobile application bundles.
- JavaScript/browser bundles.
- Container images and VM images.
- IaC, Helm values, and deployment manifests.
- CI/CD variables or build logs.
- Test fixtures and sample configs.
- Firmware or appliance images.

Removing a secret from the current file does not revoke a secret already committed or packaged. When detected, revoke/rotate it, locate where the credential was used, and rebuild affected artifacts.

### 3.4. Credential transmission

Never send passwords, API keys, or bearer tokens in query strings. URLs can appear in browser history, proxy logs, referrers, or analytics. Use HTTPS, appropriate request bodies/headers, and redaction at the logging layer. Never log raw Authorization headers, cookies, or reset tokens.

### 3.5. API keys and personal access tokens

- Every key has an owner, purpose, scope, and expiration.
- Separate keys by application and environment.
- Use short-lived tokens or workload identities where possible.
- Support revoking a key without disrupting unrelated integrations.
- Do not grant admin scope for read-only use cases.
- Monitor key creation, last use, and unusual sources.
- Do not treat static API keys as MFA.
- Never embed secrets in client-side applications.

## 4. Brute force, password spraying, and credential stuffing

### 4.1. Distinctions

- **Brute force:** trying many passwords against one account or a small set of accounts.
- **Password spraying:** trying a few common passwords across many accounts to evade per-account lockouts.
- **Credential stuffing:** using username/password pairs leaked from other services.
- **Enumeration:** discovering existing accounts via responses, timing, or reset behavior.
- **MFA fatigue:** sending repeated challenges so users approve out of exhaustion or confusion.

### 4.2. Limiting authentication attempts

Do not rely on a single static lockout threshold. Combine:

- Rate limits by account, source, device, and risk signals.
- Progressive delays or step-up challenges.
- Detection across multiple accounts and multiple IPs.
- Adaptive risk controls.
- Breached credential screening.
- Phishing-resistant MFA for sensitive accounts.
- Alerts on password-spraying patterns.
- Temporary restrictions with safe recovery paths.

IP-only rate limiting is easily bypassed via distributed proxies; account-only lockouts can be abused to cause denial of service. Use multiple signals and protect availability.

### 4.3. Account enumeration

Login and recovery should avoid revealing account existence via distinct messages. For example, generic responses can state that the request was received without confirming whether the email is registered. Timing and status codes must also be considered.

Do not sacrifice the ability to assist legitimate users; provide specific guidance after the user proves control over the mailbox or recovery channel.

### 4.4. Detection

Monitor:

- Multiple accounts attempted from the same source.
- One account attempted from multiple sources.
- Repeated patterned login failures.
- Successful login immediately following a burst of failures.
- Credential stuffing from threat-intelligence sources.
- New and unusual user-agents/devices.
- Anomalous logins followed by exports or MFA changes.

## 5. Multi-factor authentication

### 5.1. Purpose of MFA

MFA reduces risk when one factor is compromised. Protection strength depends on factor type, how challenges bind to sessions, and phishing resistance.

### 5.2. Comparing methods

| Method | Characteristics | Considerations |
|---|---|---|
| SMS OTP | Codes over mobile network | Risks of SIM swap, interception, and phishing |
| Email OTP | Codes via mailbox | Mailbox may share the same weakness as recovery |
| TOTP | Codes from authenticator | Vulnerable to real-time phishing |
| Push approval | Challenge on device | Needs number matching and fatigue resistance |
| Hardware security key | Physical key | Phishing-resistant when using WebAuthn/FIDO properly |
| Passkey | Public-key credential bound to origin | Phishing-resistant by protocol |
| Client certificate | Certificate bound to device/workload | Requires issuance and revocation management |

Do not treat all methods as offering equal phishing resistance. For privileged accounts, prefer phishing-resistant methods such as properly implemented FIDO2/WebAuthn or passkeys.

### 5.3. MFA enrollment

- Require users to authenticate with an existing factor before adding a new factor.
- Send notifications when factors are added or removed.
- Never allow weak recovery channels to automatically replace strong factors.
- Allow registering multiple backup methods per policy.
- Store recovery codes securely and display them only once.
- Maintain verification procedures when devices are lost.
- Audit actor, device, timestamp, and outcome.

### 5.4. MFA reset

MFA reset is sensitive because it can remove a protective factor. Require strong proof, risk-based approval, and notification via independent channels. Support agents should not reset MFA based solely on easily obtainable information like birthdates or security questions.

### 5.5. MFA fatigue and push abuse

- Use number matching or challenge context.
- Clearly display application, action, and location where possible.
- Rate-limit push challenges.
- Detect repeated denied challenges.
- Provide a button to report unwanted requests.
- Never auto-approve.
- Use phishing-resistant factors for admin and high-risk access.

## 6. Account registration, activation, and lifecycle

### 6.1. Registration

Verify email/phone verification, invitation tokens, duplicate identities, account linking, and default roles. Never allow clients to self-select roles or tenant privileges. Activation tokens require high entropy, one-time use, and expiration.

### 6.2. Account linking

When linking local accounts with SSO/social identities, verify both identities. Never auto-link merely because of an unverified email claim or because two providers return the same email string. Check issuer, subject, and `email_verified` claims per protocol.

### 6.3. Deprovisioning

When staff or partners leave the organization:

- Disable identities at the source of truth.
- Revoke active sessions and refresh tokens.
- Revoke API keys, certificates, and personal access tokens.
- Delete or transfer ownership of service accounts.
- Check local accounts and legacy applications.
- Revoke group memberships and federation assignments.
- Retain audits per retention policy.
- Verify propagation to downstream systems.

Disabling an account solely at the IdP may fail to terminate already-issued application sessions/tokens if applications lack proper expiration or revocation.

## 7. Password recovery and account recovery

### 7.1. Recovery is an authentication path

Password resets, MFA resets, account unlocks, and helpdesk verification are all authentication paths. Attackers often target recovery when primary login is well-defended.

### 7.2. Reset tokens

Reset tokens must:

- Be generated with a secure random generator.
- Bind to one account and one purpose.
- Have a short lifetime.
- Be single-use.
- Be stored hashed or equivalently protected.
- Never appear in logs or analytics.
- Be invalidated after use or when a newer reset is issued.
- Avoid embedding sensitive account identifiers where avoidable.

After reset, consider revoking sessions and refresh tokens, especially if compromise is suspected.

### 7.3. Recovery channels

Email, SMS, phone support, and recovery codes each carry distinct risks. Never use a single compromised mailbox as the sole factor to recover a critical account. For privileged accounts, require independent verification or dual control.

### 7.4. Helpdesk recovery

- Clear identity verification procedures.
- Do not rely on guessable security questions.
- Do not disclose account details to unverified callers.
- Record ticket, agent, approver, and evidence reference.
- Notify users through registered channels.
- Restrict lifetime and permissions of recovery sessions.
- Review agent behavior and anomalous resets.

### 7.5. Account enumeration in recovery

Responses for unregistered and registered emails should avoid disclosing differences. Never send reset links to caller-supplied addresses without a verified association. Rate limits and abuse monitoring must apply per account, source, and destination.

## 8. Session management

### 8.1. Sessions as ongoing proof of access

After authentication, applications typically issue a session cookie or token. If a session is stolen, attackers can access the system without knowing the password. Thus, session protection is a continuation of authentication.

### 8.2. Session identifiers

- Generate using a secure random generator.
- Never use user IDs or timestamps as session IDs.
- Rotate session IDs after login and privilege changes.
- Never accept session IDs from URLs.
- Never log session IDs.
- Invalidate sessions server-side on logout or revocation.
- Disallow old sessions after account recovery if policy requires revocation.

### 8.3. Cookie controls

For web session cookies, evaluate:

- `Secure` so they are sent only over HTTPS.
- `HttpOnly` to restrict JavaScript access to cookies.
- `SameSite` aligned with application flows.
- Narrow `Path` and `Domain`.
- Avoid overly broad cookie domains unless required.
- Expiration and server-side session lifetime.
- CSRF protection for state-changing requests.

Cookie flags mitigate certain risks but do not replace authorization, XSS prevention, or CSRF design.

### 8.4. Session timeouts

Distinguish:

- Idle timeout: expires after a period of inactivity.
- Absolute timeout: expires after a maximum total lifetime.
- Re-authentication: requires re-verifying identity before sensitive actions.
- Token expiry: time after which a token is no longer valid.
- Refresh token lifetime: window during which new access tokens can be requested.

Select lifetimes based on risk and usability. Admin sessions need tighter limits than routine content-reading sessions.

### 8.5. Session fixation and rotation

After login, session identifiers must be rotated so attackers cannot force users to use a session ID the attacker already knows. Rotate on privilege elevation or transitions from anonymous to authenticated state as well.

### 8.6. Concurrent sessions and device binding

Allow users to view and revoke sessions by device where appropriate. Device binding must account for lost devices, IP changes, and roaming. Never use IP address alone as a session identifier. For high-risk actions, require step-up authentication rather than relying solely on device continuity.

## 9. Tokens, JWTs, and API authentication

### 9.1. Bearer tokens

Bearer tokens grant access to whoever holds them. Therefore, protecting tokens is as critical as protecting credentials. Never place tokens in URLs, logs, screenshots, or inappropriate client storage.

### 9.2. JWT validation

Resource servers must verify:

- Signature using configured keys/algorithms.
- Exact issuer.
- Audience matching the service.
- Expiration and not-before timestamps.
- Subject/client identity.
- Scopes/roles per policy.
- Token type and intended use.
- Key rotation and trusted key sources.

Never accept the `none` algorithm, disallowed algorithms, or keys fetched from attacker-controlled sources. Never merely decode a JWT and trust its claims.

### 9.3. Access tokens and refresh tokens

Access tokens typically have shorter lifetimes. Refresh tokens can mint new access tokens and therefore require strong protection, rotation/reuse detection where supported by the platform, and revocation upon account compromise. Never issue refresh tokens to clients or flows that do not need them.

### 9.4. API keys

API keys fit certain integrations but typically do not prove user identity and do not carry MFA inherently. Bind keys to a principal/service, scope, environment, expiration, quota, and owner. Maintain rotate/revoke procedures and track last use.

### 9.5. Client authentication

For OAuth clients, use appropriate methods such as `private_key_jwt` or mTLS where supported for confidential clients. Avoid embedding client secrets in public clients like browsers or mobile apps because secrets can be extracted.

## 10. Federation and Single Sign-On

### 10.1. OpenID Connect

OIDC provides an identity layer on top of OAuth 2.0. Clients must verify ID tokens for issuer, audience, signature, nonce, and timestamps. With the Authorization Code Flow, use PKCE for public clients and exact redirect URI matching. Never trust an access token as an ID token or vice versa.

### 10.2. SAML

SAML assertions must verify signature, issuer, audience, recipient, destination, time conditions, subject confirmation, and replay protection. Reject assertions targeted at another recipient or service provider. Process XML signatures and canonicalization using standard, vetted libraries.

### 10.3. Federation trust

- Allowlist issuers and signing keys.
- Verify issuer/audience and tenant.
- Manage key rollover.
- Restrict redirect URIs/ACS endpoints.
- Protect `state` and `nonce`.
- Prevent replay.
- Synchronize account lifecycles.
- Review group/role mappings.
- Never automatically map arbitrary external groups to admin.

### 10.4. SSO does not solve everything

SSO reduces password sprawl yet still requires protecting the IdP, recovery, MFA, tokens, local fallbacks, and downstream sessions. If the IdP is compromised or an application accepts faulty assertions, multiple services can be impacted.

## 11. Authentication for services and workloads

### 11.1. Human identities and workload identities

Never use employee accounts to run services or share one service account across all workloads. Workload identities must bind to a specific service, owner, environment, audience, and permissions.

### 11.2. Workload authentication

Options include:

- mTLS with dedicated certificates.
- OIDC workload identity federation.
- Short-lived signed tokens.
- Cloud managed identities.
- Hardware-backed keys or attestation where appropriate.

### 11.3. Service credential lifecycle

- Never hardcode secrets in images.
- Never share keys across dev/staging/prod.
- Grant least privilege.
- Scope token audiences strictly to intended callees.
- Rotate and revoke when workloads change.
- Record owner and purpose.
- Monitor source workloads and behavior.
- Delete identities when workloads are decommissioned.

### 11.4. Authentication does not replace authorization

mTLS proves peer identity at the connection layer. The target service must still check action, resource, tenant, and delegation. A valid certificate should not unlock every API.

## 12. Device authentication and device trust

### 12.1. Device identity

Devices can authenticate via certificates, managed device identities, or hardware-backed keys. Never use serial numbers or MAC addresses as secrets. Enrollment must verify ownership and device state.

### 12.2. Device posture

Evaluate:

- OS and patch level.
- Disk encryption.
- EDR/endpoint protection.
- Secure boot or hardware attestation.
- Screen lock and device management.
- Jailbreak/root status per policy.

Device posture is contextual input supporting decisions, not an automatic replacement for user authentication.

### 12.3. Device lifecycle

When a device is lost, sold, or decommissioned:

- Revoke certificates and device tokens.
- Remove device registration.
- Revoke sessions.
- Remote wipe if authorized.
- Verify keys are no longer accepted.
- Record audits and owner.

## 13. Authentication fallbacks and fail-safe behavior

### 13.1. Identity provider outages

If an IdP becomes unavailable, applications may face pressure to open local logins or bypass MFA. This poses high risk. Fallbacks must be pre-designed and restricted by principal, action, duration, and auditing.

### 13.2. Fail-open and fail-closed

- For sensitive functions, indeterminate policy or identity verification typically requires fail-closed.
- For low-risk functions, assessed limited fallbacks may exist.
- Never allow MFA timeouts to turn into allow decisions.
- Never automatically switch to anonymous or default accounts.
- Break-glass must be a dedicated workflow with owners, expirations, and audits.

### 13.3. Fallback accounts

If local emergency accounts exist:

- Never use them for routine daily operations.
- Maintain separate, securely stored credentials.
- Enable only when defined conditions are met.
- Require dual control or appropriate approval.
- Alert upon usage.
- Rotate/revoke after use.
- Test periodically without widening permissions.

## 14. Logging, monitoring, and detection

### 14.1. Authentication events

Record events:

- Login success/failure.
- MFA challenge/approval/denial.
- Password reset/change.
- Recovery request/completion.
- Account activation/disable.
- Session creation/revocation.
- Token issuance/refresh/revocation.
- Federation assertion validation outcomes.
- API key/certificate create/rotate/revoke.
- Privilege step-up.
- Break-glass activation.

### 14.2. Log fields

- Synchronized timestamps.
- Normalized principal/account ID.
- Authentication method and assurance level.
- Source IP/network metadata.
- Device/workload identity.
- Application/client ID.
- Issuer/audience or key ID reference.
- Outcome and reason code.
- Session/request/correlation ID.
- Risk signals and policy decisions.
- MFA factor type, never logging OTPs/secrets.
- Recovery ticket/approval reference.

Never log passwords, OTPs, raw tokens, private keys, recovery codes, or session cookies.

### 14.3. Detection signals

| Signal | What to investigate |
|---|---|
| Multiple accounts failing from one source | Password spraying |
| One account failing from multiple sources | Distributed brute force |
| Login success after a burst of failures | Credential compromise |
| Unusual MFA pushes | MFA fatigue |
| MFA factor reset right before new login | Recovery abuse |
| Login from new device/workload | Identity misuse |
| Token audience mismatch | Token substitution/config error |
| Session used after logout/revocation | Revocation weakness |
| Inactive account logs in successfully | Lifecycle gap |
| Service identity from unfamiliar runtime | Workload credential compromise |
| Local fallback used abnormally | IdP outage abuse |

### 14.4. Correlation

An investigative chain might include a password reset, MFA reset, login from a new device, API key creation, and data export. Do not conclude compromise from one isolated event; combine context, user confirmation, and corroborating evidence.

## 15. Common weakness mapping and risk prioritization

### 15.1. Mapping workflow

For each finding:

1. Record observed symptom, endpoint, and principal.
2. Identify the authentication mechanism in use.
3. Define expected behavior from policy or design.
4. Reproduce with test identities in an approved environment.
5. Determine root cause: code, configuration, protocol, lifecycle, or operation.
6. Map to the appropriate CWE.
7. Record impact, preconditions, affected assets, and trust boundaries.
8. Define remediation and regression tests.
9. Assign owner, severity, due date, and evidence.

### 15.2. Mapping examples

| Finding | Reference CWE | Root cause | Primary remediation |
|---|---|---|---|
| Admin endpoint requires no login | CWE-306 | Missing authentication middleware | Enforce server-side authentication and authorization |
| Login accepts unverified identity | CWE-287 | Flawed validation logic | Verify credentials/assertions completely |
| No attempt limits | CWE-307 | Missing abuse controls | Rate controls and detection |
| Overly weak password policy | CWE-521 | Inadequate password requirements | Blocklist, length, MFA |
| Hardcoded secret in app | CWE-798 | Weak secret management | Revoke, rotate, runtime secrets |
| Passwords stored in plaintext | CWE-256 | Flawed storage design | Salted password hashing |
| Sessions never expire | CWE-613 | Missing lifecycle/expiration | Idle/absolute timeouts and revocation |
| Session ID not rotated after login | CWE-384 | Session fixation | Regenerate session identifiers |
| Recovery relies on guessable questions | CWE-640 | Weak recovery assurance | Strong recovery proof and auditing |

### 15.3. Severity

Assess based on:

- Sensitivity of accounts/data.
- Reachability from the Internet or broad networks.
- Presence of MFA.
- Principal privileges after authentication.
- Whether admin/service identities can be compromised.
- Whether tenant or trust boundaries can be crossed.
- Detection and revocation capabilities.
- Number of affected assets/tenants.

A login flaw on a low-privilege public page differs markedly from a recovery flaw on a platform administrator account. Severity must weigh real-world impact and exploitability.

## 16. Secure authentication design

### 16.1. Policy by principal type

| Principal | Typically required controls |
|---|---|
| Customer user | Password/passkey, risk-based MFA, secure recovery |
| Employee | SSO, MFA, device policy, session controls |
| Administrator | Phishing-resistant MFA, step-up, PAM/JIT |
| Support agent | SSO, MFA, ticket context, impersonation auditing |
| Service/workload | Workload identity, mTLS/short-lived tokens |
| CI/CD identity | Federation, protected environments, narrow scopes |
| Emergency identity | Dedicated credentials, dual control, expiration, alerts |
| Device | Certificate/enrollment, revocation, posture |

### 16.2. Sample authentication flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant I as Identity Provider
    participant P as Policy Engine
    U->>A: Request protected resource
    A->>I: Start authentication
    I-->>U: Credential and MFA challenge
    U->>I: Authentication proof
    I-->>A: Signed identity result
    A->>A: Validate issuer, audience, signature, expiry
    A->>P: Evaluate principal, action, resource, context
    P-->>A: Allow or deny
    A-->>U: Protected response or denial
    A->>A: Record security audit event
~~~

### 16.3. Login pseudocode

~~~text
function authenticate(request):
    validateRequestShape(request)

    account = lookupAccount(normalizeIdentifier(request.identifier))
    if account is missing:
        performComparablePasswordWork()
        recordAuthFailure(reason = "invalid_credentials")
        return genericFailure()

    if account.isDisabled or account.isLockedByPolicy:
        recordAuthFailure(reason = "account_unavailable")
        return genericFailure()

    if not verifyPassword(request.password, account.passwordHash):
        updateRiskAndAttemptCounters(account, request.context)
        recordAuthFailure(reason = "invalid_credentials")
        return genericFailure()

    if requiresMFA(account, request.context):
        result = verifyMFAChallenge(account, request.challenge)
        if not result.valid:
            recordAuthFailure(reason = "mfa_failed")
            return genericFailure()

    session = createFreshSession(account)
    recordAuthSuccess(account, session.idReference)
    return successWithoutExposingSecrets(session)
~~~

This is illustrative pseudocode. Implementations must handle concurrency, timing, lockout abuse, password hashing, CSRF, session storage, MFA replay, recovery, and error handling. Never return differing information that leaks account existence.

### 16.4. Example policy

~~~yaml
authentication_policy:
  principal_type: workforce_admin
  entry_points:
    - admin_web
    - admin_api
  identity:
    issuer: approved_workforce_idp
    audience: platform_admin
    mfa:
      required: true
      phishing_resistant: preferred
  session:
    idle_timeout_minutes: 15
    absolute_timeout_minutes: 60
    rotate_after_authentication: true
    revoke_on_password_reset: true
  recovery:
    require_independent_verification: true
    approval_for_mfa_reset: true
  abuse_protection:
    rate_limit: enabled
    account_enumeration_resistant: true
    risk_detection: enabled
  authorization:
    enforced_server_side: true
    default: deny
  audit:
    success_and_failure: true
    secret_redaction: required
~~~

These fields are illustrative metadata, not a standard schema for a specific identity provider. Map them onto real IdPs, application session managers, API gateways, policy engines, and SIEMs.

## 17. Safe authentication testing

Testing must use test accounts, test devices, synthetic data, and approved environments. Never attempt password spraying, credential stuffing, or MFA fatigue against real accounts.

### 17.1. Authentication coverage

- Every sensitive route requires authentication.
- Legacy APIs and alternate hosts do not bypass auth.
- Methods, path rewrites, and versions enforce policies.
- Direct backends do not accept forged identities.
- APIs and UIs exhibit consistent verification behavior.
- Anonymous and invalid credentials are denied.

### 17.2. Password and abuse tests

- Common/weak test passwords are blocked per policy.
- Password hashes are stored using proper mechanisms.
- Rate limits operate per account and source.
- Error responses do not disclose account existence.
- Login never succeeds with invalid credentials.
- Passwords or raw credentials are never logged.

### 17.3. MFA tests

- Actions requiring MFA cannot be bypassed via alternate routes.
- Revoked factors are no longer accepted.
- Expired or replayed challenges are rejected.
- Push challenges do not auto-approve.
- MFA resets require recovery assurance.
- Backup methods are never weaker outside policy.

### 17.4. Recovery tests

- Reset tokens enforce expiration and one-time use.
- Older tokens are invalidated.
- Recovery does not leak account enumeration.
- Recovery cannot alter email/phone prior to verification.
- Sessions and refresh tokens are revoked per policy.
- Helpdesk actions have audits and approvals.

### 17.5. Session and token tests

- Session IDs rotate after login.
- Logout revokes sessions as designed.
- Idle and absolute timeouts trigger.
- JWTs with invalid signatures, issuers, audiences, or expirations are rejected.
- Tokens cannot be used on APIs with different audiences.
- Refresh token reuse is handled per policy.
- Role changes and account disables take effect on schedule.

### 17.6. Federation tests

- Wrong issuers/audiences are rejected.
- Expired or replayed assertions are rejected.
- Redirect URIs/ACS endpoints are restricted.
- Key rollovers do not open trust to unfamiliar issuers.
- Group mappings do not grant out-of-policy roles.
- Account linking requires verifying both identities.

### 17.7. Stop conditions

Halt testing if:

- Tests touch out-of-scope accounts or systems.
- There is risk of locking out real users or disrupting the IdP.
- Real tokens/certificates are exposed.
- Tests create or modify production roles.
- Recovery flows impact real mailboxes/phones.
- Unexpected side effects arise.

Record test principal, endpoint, factor type, timestamp, correlation ID, and outcome. Never record passwords, OTPs, reset tokens, cookies, or private keys. Report to points of contact per Rules of Engagement.

## 18. Responding to authentication weaknesses

### 18.1. Triage

1. Identify affected principals, authentication endpoints, and assets.
2. Identify the credential/factor/token types involved.
3. Determine the potential exploitation timeframe and scope.
4. Inspect login, recovery, MFA, session, and token events.
5. Identify post-authentication actions taken.
6. Preserve audit, IdP, application, and endpoint evidence.
7. Check whether other accounts share compromised credentials or trust paths.

### 18.2. Containment

Based on evidence:

- Revoke sessions, refresh tokens, and API keys.
- Reset credentials through secure workflows.
- Disable compromised accounts or service identities.
- Force re-authentication or step-up.
- Revoke/re-enroll compromised MFA factors.
- Block weak endpoints or fallbacks.
- Revoke certificates and workload identities.
- Restrict login/recovery during investigation.
- Protect audit logs and notify the incident owner.

Never mass-reset accounts or disable the IdP without assessing blast radius and continuity plans. Select containment proportionate to scope.

### 18.3. Scope analysis

- Find anomalous successful logins.
- Identify issued sessions/tokens.
- Inspect MFA enrollments/resets and recoveries.
- Check password/API key reuse.
- Identify accessed resources and actions.
- Check role changes, key creations, and persistence.
- Determine affected tenants/customers.
- Verify whether credentials were used on other services.

### 18.4. Recovery

- Fix root causes in code/config/protocol.
- Rotate credentials and signing keys if needed.
- Revoke old sessions/tokens.
- Revalidate federation trust and audiences.
- Add detection and regression tests.
- Verify account lifecycles.
- Review support/recovery procedures.
- Update CWE mappings, risk owners, and evidence.

## 19. Common mistakes

**Protecting only the login page.** Recovery, APIs, CLIs, and legacy routes can bypass primary controls. Inventory the entire authentication surface.

**Assuming MFA is enough.** Weak recovery or stolen sessions can still compromise accounts. Protect the entire lifecycle.

**Using SMS OTP for all privileged accounts.** This method carries specific risks. Prefer phishing-resistant factors for admins.

**Not limiting login attempts.** Attackers can test passwords at scale. Apply adaptive abuse controls and detection.

**Simple IP-based account lockouts.** Can be abused to cause denial of service. Combine multiple signals.

**Storing passwords with fast hashes.** Fast hashes fail to slow offline guessing adequately. Use dedicated password hashing.

**Not rotating sessions after login.** Enables session fixation. Issue new session IDs after authentication.

**Merely decoding JWTs.** Decoding does not verify signatures. Check issuer, audience, algorithm, expiration, and keys.

**Not revoking refresh tokens.** Sessions can persist after resets or deprovisioning. Manage token lifecycles.

**Using unverified email claims to link accounts.** Can link the wrong identity. Verify issuer, subject, and verification state.

**Using security questions for recovery.** Details can be guessed or harvested. Use independent proof and approval.

**Running services with human credentials.** Hard to rotate and audit. Use workload identities.

**Failing open when the IdP fails.** Outages become bypass paths. Design dedicated break-glass flows.

**Logging raw tokens for debugging.** Logs become a new credential source. Redact before writing.

**Failing to revoke accounts on departure.** Local accounts and tokens can survive. Synchronize deprovisioning and verify downstream.

## 20. Authentication weakness review process

A review cycle can follow this order:

1. List human, device, service, CI/CD, and emergency principals.
2. Inventory login, registration, recovery, MFA, federation, API, and remote-access endpoints.
3. Record credential type, issuer, audience, factor, session, and owner.
4. Identify trust boundaries and fallback behaviors.
5. Review password policies, password storage, and credential exposure.
6. Check rate limits, account enumeration, and abuse detection.
7. Evaluate MFA enrollment/reset and phishing resistance.
8. Review session cookies, token expirations, refreshes, and revocation.
9. Inspect OIDC/SAML validation, redirects, and account linking.
10. Review service/workload identities and secret lifecycles.
11. Check deprovisioning, support recovery, and break-glass workflows.
12. Map findings to CWEs matching root causes.
13. Test with test identities and synthetic credentials.
14. Remediate, revoke credentials, and add regression tests.
15. Update inventories, evidence, owners, and risk status.

Every finding must record asset, endpoint, principal type, expected control, observed behavior, preconditions, impact, root cause, CWE mapping, remediation, owner, and evidence. Do not lump all authentication flaws into one generic finding if they have distinct causes or remediations.

## Conclusion

Authentication weakness arises when a system fails to verify identities accurately or fails to protect authentication proofs across their lifecycle. Weaknesses can reside in passwords, credential storage, brute-force protection, MFA, recovery, sessions, tokens, federation, devices, or workload identities. A strong login flow is insufficient if legacy APIs, support resets, refresh tokens, or fallbacks remain weak. Defense requires inventorying the entire authentication surface, applying appropriate factors, protecting passwords/tokens/sessions, verifying issuers and audiences, curbing abuse, managing lifecycles, logging audits, and testing alternative paths. CWEs help classify findings by cause; remediation must rest on evidence and real risk. When every principal and authentication path has an owner, policy, expiration, and revocation capability, organizations reduce the risk of identity spoofing and account takeover across the entire attack surface.
