# Authentication Requirements in Security Assurance

## 1. Why must authentication start with requirements?

A SaaS invoicing application lets customer employees log in with email and password. The development team adds MFA and assumes "login security is done." However, support admin accounts still have a legacy login path without MFA; a session created before a user was disabled remains usable; and a background worker uses a static secret with access to multiple tenants. A metric stating "98% of users enrolled in MFA" does not reveal whether these paths are protected.

This is why **authentication requirements** must be written rather than merely listing products or toggled settings. A requirement specifies **who needs authentication, at which boundary, using what evidence type, when re-verification is needed, how failure scenarios must be handled, and what conditions count as passing**.

In the **SECURITY_SECURITY_ASSURANCE** module, the learning goal is to build an **evidence-based way to evaluate** whether a system meets security objectives. Accordingly, this lesson connects directly:

**Assets and risks → authentication objectives → verifiable requirements → control design → implementation → positive/negative tests → evidence → finding/remediation → residual risk.**

> "A user can log in" only proves a feature works. "Authentication requirements were met within the stated scope and period" is an assurance conclusion requiring broader evidence.

### Running scenario

Consider **Invoice SaaS**, where enterprise customers use SSO, some customers use local accounts, support staff hold conditional administrative privileges, services use service identities, and the system includes APIs, background workers, mobile apps, exports/downloads, and partner integrations. This lesson uses this hypothetical context to write requirements, analyze abuse paths, and design verification plans.

## 2. What is authentication? Distinguishing it from identification and authorization

**Authentication (AuthN)** is the process of verifying that an interacting entity can demonstrate control over an authentication factor/secret/mechanism bound to an identity or account per policy. The authenticated entity may be a user, application, workload, or device. Assurance depends on the method, authenticator registration/protection, protocol, session state, and resistance to attacks.

Related but non-identical concepts:

| Concept | Core question | Example |
| --- | --- | --- |
| **Identity proofing** | To what extent were the real identity or attributes verified at registration? | Verifying employee or customer attributes per business needs. |
| **Identification/account discovery** | Which account/subject is the system referring to? | Entering a username, selecting an organization or tenant. |
| **Authentication (AuthN)** | Does the entity prove control over a valid authenticator for the subject? | Passkey challenge, password plus second factor, workload key. |
| **Federation** | Should the system trust an assertion/token from an IdP with the right issuer and conditions? | OIDC login with a registered issuer. |
| **Authorization (AuthZ)** | Is the authenticated subject permitted to perform this action on this resource? | User A may read tenant A invoices but not tenant B invoices. |
| **Session management** | How is authentication state maintained, expired, refreshed, or revoked? | Session cookies, tokens, session revocation. |
| **Auditing/accountability** | Can actions and authentication states be traced? | Audit events for login, MFA, reset, privilege escalation. |

**A valid access token does not prove the user is authorized to read every resource.** OAuth scopes and resource authorization may require additional checks; an ID token used for login is also not inherently an appropriate access token for calling APIs.

### Identity assurance vs. authentication assurance

An account may be authenticated very strongly regarding **authenticator possession**, while the initially claimed identity did not undergo high-level identity proofing. Conversely, verifying documents at onboarding does not guarantee subsequent logins resist phishing. Requirements must specify which properties are actually needed and which assurance type is being evaluated.

## 3. Identifying security objectives and threat scenarios

Do not start with "enable MFA everywhere" without knowing which objectives are being addressed.

| Threat scenario | Actor or condition | Authentication objective | Controls and limits to examine |
| --- | --- | --- | --- |
| **Credential stuffing** | Attacker tries leaked username/password pairs. | Reduce password-based account takeover likelihood. | Appropriate MFA, breached password screening, throttling/risk signals; authz remains separate. |
| **Phishing/AiTM** | Attacker tricks user into entering secrets/OTP or proxies the session. | Reduce risk of others authenticating as the user. | Phishing-resistant authenticators, origin binding, session controls. |
| **Session theft** | Attacker obtains issued cookies/tokens. | Limit lifetime/abuse of session credentials. | Secure cookie/token handling, rotation, revocation, anomaly response. |
| **Account recovery takeover** | Attacker exploits weak reset/recovery flow. | Recovery path must not undermine login assurance. | Recovery verification, notifications, limits, audit. |
| **Admin path bypass** | Legacy login path or emergency account lacks policy. | All in-scope privileged paths are protected. | Inventory, enforced strong auth, JIT/PAM, and break-glass governance. |
| **Federation confusion** | Accepting tokens with wrong issuer/audience/tenant. | Only assertions from valid trust configurations. | Issuer, audience, signature, state/nonce/PKCE validation per flow. |
| **Token replay/misuse** | Using tokens in wrong context or post-revocation. | Accept authentication proof only for intended use/target/lifetime. | Nonce/challenge/replay defense, exp/nbf, token scope, and revocation. |
| **Service secret leak** | Workload credential ends up in repo/CI logs. | Workloads prove identity with managed credentials. | Short-lived workload identity, secret rotation, effective permissions. |
| **Tenant account linking error** | Two customers share the same email address. | Do not mislink subjects/tenants. | Stable issuer+subject, tenant trust mapping, negative linking tests. |
| **Authentication service failure** | IdP/KMS/risk service times out. | Protect sensitive access when verification is impossible. | Defined fail-secure behavior, availability/recovery trade-offs. |

### Risk-based requirement template

**RISK-AUTH-01:** If a user credential is phished, an attacker can log into the account and export Confidential invoices.

**SECURITY OBJECTIVE:** Reduce unauthorized authentication likelihood and limit continued usage when credentials/sessions are compromised.

**REQUIREMENT:** Login flows and high-risk actions must use approved authentication methods matching the corresponding assurance level; alternate paths, resets, token refreshes, and session reuse must be verified.

**EVIDENCE:** authentication policy + effective configuration + positive/negative/failure-mode tests + audit and revocation drills.

## 4. Structure of an acceptable authentication requirement

A good requirement must be specific enough for two independent reviewers to determine **PASS, FAIL, or insufficient evidence**.

| Component | Question to answer |
| --- | --- |
| **ID and objective** | Which security objective/risk does this requirement support? |
| **Subject population** | Customers, employees, admins, workload identities, API partners? |
| **Access path** | Browser, mobile, CLI, public API, internal API, batch, emergency? |
| **Authenticator/mechanism** | Which method types and protection conditions are approved? |
| **Assurance condition** | Which risk, sensitivity, privilege, and context require stronger assurance? |
| **Preconditions** | Are account enrollment, lifecycle, device/key/state checked? |
| **Expected outcome** | How to handle valid, invalid, expired, missing signals, or revoked states? |
| **Limits/thresholds** | Who approves session age, retries, token lifetime, time-to-revoke? |
| **Owner** | Who designs, implements, operates, verifies, and decides risk? |
| **Verification** | API/config/code inspection, conformance test, negative test, drill? |
| **Evidence** | Environment, version, population, expected/observed, timestamp? |
| **Exceptions** | Out-of-scope/legacy cases with risk approval, expiry, and compensating controls? |

### Tightly phrased sample

> **AUTH-LOGIN-01:** For all interactive login paths into production applications classified as High Impact, the system **must** enforce an authentication mechanism from the approved baseline before establishing an authenticated session; legacy login paths or fallbacks must not bypass policy; attempts using identities not meeting requirements **must be denied**, with appropriate audit events.

Compared to "the app needs MFA", this requirement specifies **population, scope, trigger, outcome, and verification**, without prematurely dictating one method for every context.

## 5. Classifying authentication by principal type and risk level

The same control cannot be measured and applied identically across all entities.

| Principal | Characteristics | Requirements to examine |
| --- | --- | --- |
| **Customer user** | Accesses organization business data/logs. | Credentials, threat-aligned phishing resistance, session, account recovery, federation. |
| **Employee/contractor** | Manages internal functions and accesses customer info. | Federated login, MFA, device posture when needed, offboarding. |
| **Privileged administrator** | Can alter IAM/policy, keys, data, or production config. | Strong auth, privileged session/JIT, secure recovery, break-glass, and audit. |
| **Service/workload** | Non-interactive, often runs frequently. | Workload identity, certificate/key/secret lifecycle, audience, mutual auth, and rotation. |
| **Partner/API client** | External systems calling APIs. | Client identity, key protection, token audience, scopes, trust contract, and revocation. |
| **Automation/CI/CD** | Accesses artifact registries, cloud control plane, or production deploys. | Ephemeral identities, least privilege, supply-chain provenance, secret hygiene. |
| **Device** | A contextual signal or binding factor. | Device identity/posture validity and decision handling when signals are missing. |

### Do not slap "mandatory MFA" onto service principals

MFA is primarily an interactive human user concept. For workloads, proper requirements typically address **mTLS, asymmetric client authentication, workload identity, short token lifetimes, audience binding, and key/secret custody**, rather than inventing a "virtual OTP" for a bot.

### Contextual authentication

Stronger authentication may be required for **sensitive actions** such as changing MFA methods, adding administrators, bulk exporting data, altering recovery settings, or transferring funds. Yet anyone passing step-up still requires **independent resource/action authorization**.

## 6. Determining assurance levels: do not confuse IAL, AAL, and FAL

Digital identity literature commonly distinguishes:

- **Identity Assurance Level (IAL):** confidence level in the identity verification/establishment process.
- **Authenticator Assurance Level (AAL):** confidence level in the authentication process and mechanism.
- **Federation Assurance Level (FAL):** assurance level of the protocol/trust chain conveying identity assertions between parties.

These terms appear in NIST SP 800-63 guidance. When specific compliance applies, use the **exact document version, definitions, conditions, and profile approved by the organization**; never infer "has MFA = AAL2/AAL3" solely from a feature name.

### Determining assurance levels from risk

1. Define resources/actions, data, and consequences of impersonation.
2. Describe attacker capabilities: phishing, malware, OTP interception, stolen tokens, insiders.
3. Classify user populations and choose architecture (local/federated/workload).
4. Determine assurance targets and mandatory in-scope constraints.
5. Select suitable authenticators/protocols/configurations.
6. Write requirements covering **recovery, enrollment, lifecycle, and fallback**, not just login.
7. Conclude profile conformance only after evidence covers all required conditions.

## 7. Authentication factors, MFA, and phishing resistance

Factor categories typically include **something you know** (memorized secret), **something you have** (device/authenticator), and **something you are** (biometric characteristics used within appropriate systems). Methods must be evaluated by implementation, not marketing labels.

| Mechanism | Common properties | Verification points |
| --- | --- | --- |
| **Password** | Memorized secret, susceptible to phishing/reuse. | Password storage/transport, blocklist, rate limit, reset, and reuse exposure. |
| **TOTP/OTP app** | Short time-varying code. | Enrollment, secret protection, replay window, phishing/AiTM risk. |
| **SMS OTP** | OTP over mobile channel. | SIM swap, interception, delivery, fallback, and method limitations. |
| **Push approval** | Response on app/device. | Push fatigue, contextual matching, number matching if required by design. |
| **WebAuthn/FIDO2 passkey/security key** | Public-key challenge-response bound to relying party/origin; can resist phishing when properly implemented. | Registration ceremony, RP ID/origin, challenge, user verification, authenticator lifecycle. |
| **Client certificate/mTLS** | Verifies client/workload identity per trust model. | Key protection, cert chain/name, rotation, revocation, effective authorization. |
| **Hardware-backed authenticator** | Certain hardware key-protection properties. | Attestation/profile and applicable requirements; do not infer high assurance solely from the label. |

### MFA does not equal phishing-resistant

OTPs can be captured by an attacker and used immediately in a proxied session. Certain cryptographic methods like WebAuthn bind authentication to RP/origin to mitigate that attack class, **provided server and client implement and verify properly**.

### Distinguishing biometric unlock

On-device biometrics may be used to **unlock a local authenticator**; that does not mean the application receives or stores faces/fingerprints. Requirements must define user verification, device trust, and privacy boundaries rather than assuming every biometric-capable device provides identical assurance.

## 8. Password requirements: verifiable policy

For systems still using passwords, requirements should emphasize **resistance to credential attacks and lifecycle quality** over complexity rules that drive password reuse.

### Requirement groups

| Group | Illustrative requirement | Verification method |
| --- | --- | --- |
| **Enrollment/change** | Enforce length rules, password allowlist/blocklist, and Unicode handling per approved baseline. | Positive/negative tests with long, common, Unicode, and whitespace inputs. |
| **Breached secrets** | Reject passwords on common or breached lists per policy without sending plaintext passwords to untrusted services. | Test password blocklist and secure checking integration. |
| **Storage** | Store password verifiers using dedicated password hashing with salt and appropriate work factor, never plaintext or fast plain hashes. | Security design/code/config inspection, migration tests. |
| **Transport** | Credential submission paths are protected and clients do not skip certificate validation. | TLS scan, invalid certificate tests, error-path checks. |
| **Online guessing** | Throttling/rate controls and risk responses by user/source/context. | Controlled credential stuffing simulation, metrics, false-deny tests. |
| **Change/reset** | Resets are securely verified with time-limited, single-use tokens per policy; no secrets leaked in logs. | Replay/expired token tests, audit, notification review. |
| **Rotation** | Change upon compromise indicators or valid request; do not mandate periodic rotation without justification. | Breach response, expiration policy, exception review. |
| **Enumeration** | Responses/timing/logs do not unnecessarily disclose account existence. | Known/unknown account tests and rate-aware comparison. |

### Password storage

Common choices include **Argon2id, scrypt, and bcrypt** with parameters suited to the platform and approved policy. Do not use plain SHA-256 to store password verifiers; consider salts, work factors, parameter management, migration, and resource exhaustion during login processing.

Do not copy arbitrary hash parameters or length rules and claim standards conformance. Specific lengths, parameters, and policies depend on the effective baseline, guidance version, and current threat model.

### Designing a security-compatible UX

Allow password managers and pasting where possible, avoiding mechanisms that force users to reuse a weak pattern. Overly painful UX increases **password reuse, writing passwords down, or frequent recovery usage**.

## 9. Authenticator enrollment and binding

Many systems focus on login while neglecting **initial enrollment or adding a new authenticator**. That can become a takeover path.

### Required controls

1. Only properly established accounts may add an authenticator.
2. Enrolling a new authenticator requires current proof or risk-appropriate step-up.
3. Devices, security keys, or secrets are bound to the **exact account and tenant**.
4. Challenges are fresh and time-bounded; verify exact context and reject replays.
5. Adding/removing/replacing authenticators generates audit events and notifications.
6. Recovery and re-enrollment must not offer an easier path for attackers.
7. Lost devices, device resets, locked accounts, or IdP changes have controlled runbooks.

### Case: attacker adds an authenticator

A user logs in with a leaked password. The "add passkey" endpoint allows direct registration without fresh verification. The attacker adds their own passkey and locks out the user. Even though subsequent logins use a strong passkey, **the account was taken over via weak enrollment**. Thus, test **new authenticator enrollment, recovery, deletion, and reassociation**.

## 10. WebAuthn/passkeys: design requirements and negative tests

Passkeys and WebAuthn use public-key cryptography; private keys are typically protected by the authenticator/provider, while the server stores the public-key credential and required metadata. **The server must still verify the entire ceremony**, not just accept a client success report.

| Stage | Requirement to verify |
| --- | --- |
| **Registration** | Challenge is unpredictable, fresh, and time-limited; response binds to the exact session/account and tenant. |
| **RP binding** | RP ID and origin match allowed origins/rpIds; prevents phishing/cross-origin misuse. |
| **Authenticator data** | Verify RP ID hash, user presence/user verification flags per policy, format, and signature/attestation when needed. |
| **Credential storage** | Public key, credential ID, account binding, status, and metadata are stored securely. |
| **Authentication** | Challenge matches, signature verifies against the exact credential's public key, subject binding is accurate. |
| **Replay/mismatch** | Wrong challenge, origin, credential, RP ID, account, or expired ceremony is rejected. |
| **Credential lifecycle** | Adding/removing/disabling passkeys is protected, audited, and backed by proper recovery. |
| **Synced passkeys** | Evaluate device binding, sync, and assurance rules by authenticator/trust type; do not rely solely on signature counters to prove non-cloning. |

### Do not roll your own WebAuthn parser/protocol

Applications should use maintained libraries and verify RP ID config, trusted origins, user verification, and application-level binding logic. For synced passkeys, signature counters may not increment like single hardware devices; designs must consider authenticator types and additional signals rather than treating every unchanged counter as a failure.

### Recovery is indispensable

If a user loses all passkeys, recovery requirements must balance security and availability, yet cannot rely on low-trust email-only resets in all contexts. Define risk tiers, verification steps, notifications, holds/restrictions if needed, and fraud review.

## 11. MFA requirements and step-up authentication

MFA may be required at login or when **performing sensitive actions**. Specify the exact scope rather than just an "MFA enabled" flag.

### Action-based mapping examples

| Action | Risk | Suggested requirement |
| --- | --- | --- |
| View ordinary data dashboard. | Depends on data sensitivity and tenant. | Approved authentication, valid session. |
| Export all invoices. | Large-scale data disclosure. | Specific authorization and recent auth/step-up if policy requires. |
| Add global admin. | Privilege escalation. | Strong authentication and dual control/JIT per governance. |
| Change MFA or recovery contacts. | Account takeover persistence. | Reauthentication/step-up and secure notification. |
| Download backups or invoke KMS Decrypt. | Sensitive data access. | Workload/admin identity assurance, privileged authorization, and audit. |
| Register new tenant IdP. | Federation trust takeover. | Privileged verification, domain/tenant ownership proof, and approval. |

### "Recently authenticated" must be defined

If a requirement cites "recent authentication", define **maximum age**, which actions require step-up, whether `auth_time`/LoA or equivalent protocol signals are used, whether refresh tokens count as reauthentication, and conditions forcing re-authentication.

**Stronger authentication is not broader authorization.** A user who passed MFA still may not export another tenant's invoices.

## 12. Login policy: retries, throttling, and account enumeration

Brute-force prevention requirements must avoid two extremes: **blocking nothing** or **indefinite lockouts allowing attackers to cause DoS**.

### Designing for attackers and legitimate users

- Rate-limit by account, source, device signals, and behavior where appropriate.
- Distinguish an IP-distributed attacker from a user mistyping a password.
- Consider progressive delays, risk-based challenges, notifications, or recovery assistance.
- Control resource exhaustion on password verifiers, email/SMS OTP, and recovery endpoints.
- Prevent attackers from locking out mass accounts via bogus requests.
- Provide legitimate customer support mechanisms without creating unaudited "admin bypasses".

### Sample acceptance criteria

**AUTH-RATE-01:** For in-scope login and recovery endpoints, the system must limit online guessing per policy and log blocked events with provenance, while valid attempts after blocking conditions end must work as required; failure modes must not disclose account existence through unnecessary response differences.

**Key point:** exact retry counts, delay levels, and thresholds must be determined by baseline and risk owner; do not copy one generic value for all public APIs without checking usability/DoS.

## 13. Account recovery, reset, and credential replacement

**Recovery paths** are often the practical avenue attackers exploit when primary authentication is strong.

### Flows to include in inventory

- Forgot password and email/token reset.
- Recovery when losing MFA/passkey or changing phones.
- Account unlock after lockout.
- Account linking/merging.
- Changing notification email or phone number.
- Migrating employees from one IdP to another.
- Break-glass recovery for tenant admins.
- Account handoff when employees leave the organization.

### Requirements to test

| Requirement | Suggested test |
| --- | --- |
| Reset tokens have proper entropy, expiry, and binding. | Guess/replay/expired/wrong-account tests. |
| Tokens are invalidated after use per policy. | Redeem twice or after password change. |
| Account recovery does not bypass required strong auth. | Attempt weak-path recovery on a privileged account. |
| Changing authenticators triggers security notifications. | Verify recipient/channel and no secret leakage. |
| Old sessions/tokens are handled after credential reset. | Verify revocation/rotation across in-scope access paths. |
| Do not disclose account existence unnecessarily. | Compare known/unknown reset flows. |
| Support recovery has approvals, audit, and separation of duties. | Test support cannot unilaterally take over accounts. |

### Do not trust "security questions" as sufficient proof

Answers like school name or birth date can be guessed, scraped from social media, or already leaked. Do not use them as sole proof for high-risk account recovery without appropriate compensating controls.

## 14. Session authentication and session lifecycle

After successful login, applications generally do not re-challenge users on every request; instead they use sessions/cookies/tokens. **Therefore, session management is part of authentication requirements, not an afterthought.**

### Session lifecycle

~~~mermaid
flowchart TD
    A["Unauthenticated request"] --> B["Credential / federation authentication"]
    B --> C{"Verification succeeds?"}
    C -- "No" --> D["Deny, limit attempts and audit"]
    C -- "Yes" --> E["Issue bound session with approved properties"]
    E --> F["Evaluate expiry, context and policy at access"]
    F --> G{"High risk or revoked?"}
    G -- "Step-up required" --> H["Reauthenticate / step-up"]
    H --> F
    G -- "Revoked or expired" --> I["Deny, invalidate and audit"]
    G -- "Allowed" --> J["Authorize specific action and resource"]
    J --> F
    E --> K["Logout / offboarding / incident"]
    K --> I
~~~

### Key requirements

- Generate sufficiently random session identifiers; never expose them in URLs/queries/logs.
- Do not reuse pre-login session IDs to prevent session fixation; rotate or reissue at the appropriate boundary.
- Session cookies must carry **Secure**, **HttpOnly**, and **SameSite** suited to the use case and domain/path scope; CSRF policies must be tested separately.
- Define idle timeout, absolute lifetime, and renewal/reauthentication per risk and profile.
- Handle logout, forced logout, password resets, role changes, MFA changes, and offboarding.
- Protect session stores, token signing keys, refresh tokens, and cache state.
- Separate session authentication from per-resource/action authorization.
- Audit lifecycle events without logging plaintext tokens/cookies.

### Cookie flags do not replace CSRF protection

**SameSite** mitigates certain CSRF scenarios yet does not automatically protect all flows, especially with cross-site requirements or browser differences. When using cookie-based authentication, assess CSRF protection, origin checks, content-type, and endpoint semantics per actual architecture.

## 15. Access tokens, refresh tokens, and token validation

In many OAuth/OIDC systems, an **access token** is a credential for accessing resource servers, whereas an **ID token** conveys authentication assertions to a relying party in OIDC. Never interchange the two arbitrarily.

| Component | Core requirement |
| --- | --- |
| **Token issuer** | Accept only issuers in the configured trust registry. |
| **Audience** | Token must be intended for the exact API/client/resource per flow. |
| **Signature/algorithm** | Verify signatures with keys matching the issuer and an approved algorithm allowlist; never trust `alg` from the token to select weak handling. |
| **Time claims** | Check expiration, not-before, and related time conditions within approved clock skew. |
| **Scope/claims** | Never assume a token with a scope grants access to all objects; claims need trusted sources, namespaces, and validation. |
| **Token substitution** | Never use ID tokens as API bearer tokens unless explicitly designed and allowed; reject wrong-purpose tokens. |
| **Refresh lifecycle** | Token rotation, replay detection where applicable, storage, revocation, and sessions. |
| **Revocation** | Measure time to effective denial at resources, including caches and downstream. |
| **Key rotation** | JWKS/certificate/key trust is controlled with appropriate rollback/migration. |
| **Replay/binding** | Use sender-constrained tokens or equivalent if threat requires; verify enforcement conditions. |

### A token with a valid signature can still be wrong for the purpose

For example, a token issued by the real IdP with **audience = account-management API** must not be accepted to call the invoice API unless policy permits. A token containing a `tenantId` claim should also not replace server-side tenant/resource authorization.

### Do not mechanically place tokens in local storage

Choosing cookies, memory, or other storage must follow architecture, threat model, and platform (browser/mobile/server). Evaluate XSS, CSRF, replay, persistence, cross-origin, logout, and recovery; no single rule like "all apps must use localStorage" or "all apps must use cookies" fits all cases.

## 16. OIDC/OAuth federation: trust chain requirements

A SaaS organization lets customers log in via an Identity Provider (IdP). Federation can reduce password management inside the app, yet introduces trust boundaries across **browser/client, relying party (RP), authorization server/IdP, token endpoint, and resource server**.

### Conceptual flow

~~~mermaid
sequenceDiagram
    participant U as Browser / user
    participant RP as Invoice SaaS client / RP
    participant IDP as Customer-approved IdP
    participant API as Invoice resource server
    U->>RP: Start authentication
    RP->>RP: Create state, nonce and PKCE verifier as applicable
    RP-->>U: Redirect to registered IdP
    U->>IDP: Authenticate with required method
    IDP-->>U: Authorization response
    U->>RP: Return response to registered redirect URI
    RP->>RP: Validate state and correct flow binding
    RP->>IDP: Exchange authorization code with PKCE/client authentication
    IDP-->>RP: Tokens issued for configured client
    RP->>RP: Verify ID token issuer, audience, nonce, signature, times
    RP-->>U: Establish authenticated session
    U->>API: Request invoice action with appropriate access credential
    API->>API: Validate token and authorize resource/action
    API-->>U: Authorized result only
~~~

This diagram illustrates one form of the OIDC Authorization Code flow; variants must be evaluated per applicable profile/protocol. Do not assume all tokens must be sent to the browser; server-side/BFF and mobile designs differ.

### Critical federation requirements

| ID | Suggested requirement | Negative scenario |
| --- | --- | --- |
| **AUTH-FED-01** | RP trusts only IdPs/issuers registered for the exact tenant and client. | Token from a valid IdP not authorized by that tenant. |
| **AUTH-FED-02** | Redirect/callback URIs must match trusted config; no open redirects leaking codes/tokens out of scope. | Cross-domain callback, nested redirect, or arbitrary URI. |
| **AUTH-FED-03** | Protect login transaction correlation using state, nonce, and PKCE per flow/profile. | Login CSRF, state mismatch, code substitution, wrong verifier. |
| **AUTH-FED-04** | Verify token signature, issuer, audience, times, and required claims per profile. | Wrong issuer/audience, expired token, untrusted key. |
| **AUTH-FED-05** | Bind accounts to stable subjects within issuer/tenant context. | Two IdPs share identical subject string/email yet represent different people. |
| **AUTH-FED-06** | Tenant IdP onboarding and federation config changes require authority validation, review, and audit. | Ordinary user adds an attacker-controlled IdP. |
| **AUTH-FED-07** | Failures of IdP/trust config must not allow weak logins bypassing policy. | IdP timeout, failed key rotation, corrupted federation metadata. |
| **AUTH-FED-08** | Role/group mapping from claims is controlled and does not auto-grant admin roles outside rules. | Self-asserted group claim must not grant PlatformAdmin rights. |

### Email-based account linking is risky

Emails can change or be reused; two tenants may sign in with the same email while being two distinct subjects. A safe linking key typically requires **issuer + subject + tenant trust context** alongside an approved account-linking workflow; never rely solely on email to decide data access permissions.

### Token trust spans multiple layers

An OIDC ID token answers whether the RP can establish identity per trust profile. When calling APIs, the resource server must verify an **access token with the right audience/issuer/scope plus business authorization**. Validating an ID token solely on the frontend does not prove the resource server checks permissions.

## 17. SAML/enterprise SSO: specific requirements

Some enterprise customers use SAML federation or legacy SSO systems. Requirements must match the specific protocol/profile rather than copying all OIDC checks verbatim.

- **Trusted IdP metadata:** entity ID, signing certificates, endpoints, and metadata lifecycle.
- **Signature validation:** assertion/response signatures per profile; protect against XML signature wrapping and canonicalization misuse.
- **Audience/recipient/destination:** assertions accepted only for the exact Service Provider and endpoint.
- **InResponseTo/transaction binding:** responses correspond to requests when the flow requires it, preventing out-of-policy unsolicited assertion misuse.
- **Time conditions:** NotBefore, NotOnOrAfter, and clock skew per approved configuration.
- **Subject/NameID mapping:** never confuse subjects across tenants, IdPs, or recycled accounts.
- **Replay prevention:** track assertion IDs and lifetimes.
- **Attribute/role mapping:** validate claims before granting permissions.
- **Certificate/metadata rotation:** rehearse key changes, overlap windows, and fail-secure handling.
- **Single logout:** understand each system's limitations and session revocation behavior.

**Do not roll your own SAML parser or XML signature validator.** Prefer maintained libraries and supported profiles; tests must cover cases where signatures are valid yet assertions carry wrong audiences or subjects, not just malformed XML.

## 18. Workload, machine-to-machine, and API client authentication

Not every interaction involves a browser. Invoice workers, CI runners, vendor integrations, and backup services all have identities requiring authentication at their own boundaries.

| Mechanism | Use case | Assurance requirements |
| --- | --- | --- |
| **mTLS client certificate** | Service-to-service or partner connections with identity certs. | Certificate chain, SAN/name mapping, key protection, rotation/revocation, and independent authorization. |
| **OAuth client credentials** | Backend services obtaining access tokens by client identity. | Confidential client authentication, scopes/audience, token lifetimes, secrets/keys, and revocation. |
| **Workload identity federation** | Pod/VM/CI workloads exchanging attested identity for short-lived credentials. | Issuer trust, audience, subject binding, token freshness, policy, and pipeline trust. |
| **Managed identity / instance identity** | Services obtaining credentials from platform identity. | Effective policy, metadata endpoint protection, workload/instance boundary. |
| **API key** | Certain partners or legacy APIs. | High entropy, secure distribution/storage, scoping, expiration/rotation, denylist, and audit; never treat bare API keys as user identity proof. |
| **Signed request protocol** | Requires per-message/action authentication. | Canonicalization, signature, key ID, timestamp/nonce, replay defense, and domain separation. |

### Non-negotiable requirements

1. Every workload principal has an **owner, purpose, trust source, and allowed audience**.
2. Credentials are never hardcoded into source repositories, container images, shared build artifacts, or logs.
3. Lifetimes and rotation match the threat model; emergency revocation exists.
4. Verification occurs at the **resource boundary**, not solely by relying on a private network.
5. Workload identity does not auto-grant all databases/queries/tenants; authorization/least privilege still applies.
6. Avoid wildcard privileges unless justified with approved compensating controls.
7. Control failures (IdP timeout, certificate expiry) do not open anonymous fallback paths.
8. Audit and monitoring for privileged machine access can be correlated to workload deployments/versions.

### Threat example

A CI runner uses a long-lived cloud access key to deploy and read KMS. If a build script dependency is compromised, the attacker can steal the key and access resources outside the runner. Requirements can favor **ephemeral workload identity bound to the exact pipeline/repository/environment**, least privilege, artifact verification, and denied-use tests.

## 19. Mutual authentication: peer identity differs from resource permission

**Mutual TLS (mTLS)** enables two parties to establish a channel where the client proves possession of the private key matching a trusted certificate. Yet one must distinguish:

- **Certificate trusted:** chain belongs to an approved CA/trust anchor.
- **Peer identity mapped:** SAN/SPIFFE ID or other identifier maps to a specific workload.
- **Peer authorization:** which operations/resources that identity may call per policy.
- **Business authorization:** whether the request may touch specific customer/tenant data.

A service holding a valid cert from a broad CA **must not automatically gain Decrypt, EXPORT, or ADMIN privileges**. Permissions are decided by separate policies at the proper boundaries.

### Negative tests

- Certificates from outside the trust store are rejected.
- Valid certificates whose SAN/identity mismatches resource/service policy are rejected.
- Expired or policy-revoked certificates cannot be used.
- Service A with valid mTLS still cannot invoke admin operations on B.
- During certificate rotation, valid clients continue operating per the transition plan without disabling verification.

## 20. Tenant identity binding and account linking

In multi-tenant SaaS, requirements ask not just "is the user authenticated", but also **which tenant the user belongs to and which permissions that identity legitimately holds**.

### Common failure modes

- RP trusts `tenantId` sent by the browser in query/header to choose policy.
- Duplicate email across two IdPs is treated as one global account.
- Customer admin alters tenant federation URL to an attacker IdP.
- A valid login flow delivers its callback into another tenant's session.
- A user is deprovisioned in tenant A yet retains an old link to tenant B.
- A service account uses the same client ID/secret across all tenants while audit lacks tenant context.

### Illustrative requirements

**AUTH-TEN-01:** When establishing an authenticated principal, the system must bind the subject to a **registered issuer, verified tenant association, and account lifecycle state**. Tenant association must not be inferred solely from email domain or client-provided tenant IDs; all account link changes require policy and audit.

**AUTH-TEN-02:** No identity trust mapping may automatically grant access to another tenant's objects; access tokens and sessions are evaluated within the correct tenant context.

### Testing

Create two synthetic tenants and two subjects sharing the same email across different issuers; vary issuers, tenant aliases, domains, redirects, and subject linking. Verify no session crossover, role bleed, or account takeover occurs; combine **AuthN tests and object-level AuthZ tests** for end-to-end verification.

## 21. Admin authentication, break-glass, and privileged sessions

Privileged access carries high risk because admins can alter configs, accounts, secrets, KMS, logs, or customer data.

### Paths that must be inventoried

- Cloud control plane, Kubernetes API, production databases, KMS/HSM administration.
- Support console, super-admin UI, tenant admin provisioning.
- CI/CD deployment controls, artifact signing key management.
- Emergency access, break-glass accounts, out-of-band recovery.
- CLI, API, VPN/ZTNA, bastions, remote support tools.

### Key requirements

| ID | Requirement | Evidence |
| --- | --- | --- |
| **AUTH-PRIV-01** | Privileged interactive paths use baseline strong auth with no legacy bypasses. | Full inventory, policy readback, invalid-auth tests. |
| **AUTH-PRIV-02** | Privileged elevation requires recency/step-up/JIT/approval per risk tier. | Session/elevation traces, short-lived grant tests. |
| **AUTH-PRIV-03** | Privileged sessions are bounded, monitored, and revoked upon completion/incident. | Effective revoke tests, privileged action audit. |
| **AUTH-PRIV-04** | Break-glass credentials are protected and used only per procedure, with alerts and post-review. | Restricted inventory, access drills, review records. |
| **AUTH-PRIV-05** | Support/admin cannot unilaterally link customer accounts or reset MFA outside authority. | Dual-control/support recovery tests. |

### Break-glass does not mean weakening the entire policy

Emergency access may need to function when the primary IdP fails. Design must support availability **while still limiting account counts, authenticator custody, access controls, audit, notifications, post-use rotation, and reviewability**. Never add "except admin" and drop all emergency paths from assurance.

## 22. Mobile, native app, and public client requirements

Mobile and desktop native clients usually cannot protect long-lived client secrets like confidential servers. These flows require tailored requirements:

- Use an authorization flow approved for public clients, such as authorization code flow with PKCE per suitable profile.
- Validate redirects/deep-links and callbacks to prevent code interception/misrouting.
- Never embed OAuth client secrets, production API keys, or private signing keys in application binaries.
- Protect tokens/keys in OS-provided secure storage where possible, accounting for compromised/rooted devices in the threat model.
- Verify session/token refresh, device loss, sign-out, and remote revocation.
- Prevent debug logging, analytics SDKs, or crash reports from capturing tokens or PII.
- Bind account switching/tenant switching to accurate sessions and authorization.
- Define clear policies for app updates, offline modes, and legacy devices.

A native app should not pick a flow just because the web frontend uses it; client types, secret-keeping ability, OS/browser trust boundaries, and redirect mechanisms differ. Requirements must specify platforms and test each client type.

## 23. API authentication and authorization boundaries

Not every API needs identical authentication, yet every **protected endpoint/action** needs clear requirements.

| Endpoint | Authentication requirement | Notes |
| --- | --- | --- |
| Public health/status with non-sensitive data | May be anonymous if approved. | Must not disclose internal secrets/metadata. |
| User profile | Authenticated session/token and proper audience. | Authorization scoped to exact subject. |
| Invoice read | AuthN + resource/tenant AuthZ. | Authentication is only a necessary condition. |
| Export job | AuthN and action-specific AuthZ; step-up if risk tier demands. | Job integrity and tenant binding. |
| Admin role modification | Privileged authentication/step-up + authorization. | Change approval, audit, SoD. |
| Partner webhook | Sender authentication/message verification per contract. | Replay, timestamp, signature, and endpoint secret lifecycle. |
| Worker callback | Workload identity and operation-level authorization. | Do not rely solely on private IPs. |

**AUTH-API-01:** All inventoried protected API routes must reject requests missing valid credentials, or presenting credentials with wrong issuer/audience, expired, or revoked per policy; each route has an owner and direct tests to detect middleware bypasses.

### GraphQL, gRPC, WebSockets

- GraphQL endpoints may share one HTTP route yet expose many **fields/mutations/subscriptions**: AuthN and AuthZ are needed at the exact operation.
- gRPC exposes multiple methods; interceptors and service handlers require consistent validation.
- WebSockets/SSE must define handshake authentication and permission controls across long-lived sessions when roles, tenants, or reconnects occur.

An endpoint scan looking solely at URLs cannot prove every operation is protected.

## 24. API keys and webhook authentication

API keys are sometimes useful for identifying client applications or enforcing quotas, yet do not themselves provide assurance equivalent to an authenticated interactive user and do not protect message payloads from replay.

### Requirements for API keys

- Generate keys with proper entropy, distribute via protected channels, display once if needed.
- Store/verify keys securely; never write full keys to logs or errors.
- Scope by client, resource/action, environment, and rate tier.
- Assign owner, expiry/review date, revocation/rotation, and incident response.
- Support overlap replacement keys per plan to avoid unnecessary outages.
- Keys must not act as master credentials across all tenants without justification and matching controls.
- Test wrong keys, revoked keys, cross-client/cross-tenant, quotas, and attribution.

### Webhook signing

When authenticating webhooks with HMAC/signatures, define the signed input (raw bytes/canonical representation), key ID/version, timestamp, replay window, nonce/message ID, duplicate handling, and fail-closed behavior. Never verify signatures over re-serialized parsed payloads that might differ from the original bytes.

### Distinguishing webhook authenticity from business integrity

A webhook with a valid signature can still carry a replayed event, target the wrong tenant, or trigger an invalid business state transition. After verifying sender/message, authorization and idempotency/business validation remain necessary.

## 25. Continuous authentication and timing policies

Authentication assurance does not end at login. Subsequent changes can affect trust:

- Account locked/disabled, employee offboarding, or tenant suspended.
- Authenticator lost, revoked, or reported compromised.
- Device posture changes or risk signals detect anomalies.
- Role revoked or JIT privilege expired.
- Session timeout, credential rotation, or token revocation.
- IdP metadata/signing key changed, trust relationship terminated.
- User changed email/recovery settings or added an authenticator.

### Breaking down revocation latency

To evaluate "revoke access within an approved window", measure:

**T0:** account/authenticator/role status changes at the authoritative source.

**T1:** change reaches the session/PDP/resource server systems.

**T2:** attempted access at the exact resource/action stops succeeding.

\[
\text{Effective revocation latency} = T2 - T0
\]

Report **p50/p95/p99 distributions, timed-out/unknown counts, and access paths lacking T2**. An API returning "revocation successful" does not mean all cached tokens, signed URLs, or service sessions have been invalidated.

### Assurance and availability must be balanced

If the IdP is unavailable, fail-secure requirements typically mean **no new sensitive sessions are issued when verification fails**. Yet existing sessions, critical control systems, and emergency operations may require explicit availability rules. Requirements must explain scenarios and security decisions clearly, avoiding blanket "fail closed always" slogans that yield unworkable designs.

## 26. Failure requirements, fallbacks, and exception scenarios

A control that works when every component is healthy can fail when one dependency breaks.

| Failure mode | Requirement to define | Negative/failure test |
| --- | --- | --- |
| IdP timeout/down | Deny new session issuance per policy; never auto-enable local password bypass. | Disconnect IdP in sandbox/canary and verify behavior. |
| MFA provider unreachable | Controlled retry/recovery without dropping required factors. | Simulate timeout and fallback abuse. |
| JWT signing key/JWKS stale | Key rotation has a procedure; untrusted-key tokens are not falsely accepted. | Unrecognized key, stale cache, and rollback tests. |
| Rate limiter unavailable | Handle missing throttle per risk policy with alerting. | Dependency outage + controlled guessing. |
| Session store lost | Clear availability/re-login decision; never create default privileged sessions. | Store outage and session corruption. |
| Risk engine unavailable | Missing-signal policy exists: deny/restrict/step-up per requirement. | Unknown/expired signal cases. |
| Device offline | Define offline access and maximum posture age. | Reconnect with stale attestation. |
| Audit collector down | Never equate "no events" with "no attacks"; include source health alerts. | Simulated ingestion loss. |
| Clock drift | Token/challenge time checks within justified tolerances. | Future/expired tokens and clock skew. |
| Federation config drift | Reject unapproved new issuers/redirects. | Unauthorized metadata modification. |

**Fallback is a security design**, not a way to let users in at all costs. Every fallback path must be tested like a primary path and appear in the inventory.

## 27. UX, accessibility, and availability as security requirements

Overly painful authentication or missing valid recovery paths drives users to share accounts, write passwords on paper, or ask admins for broad exceptions. Assurance should consider **usability**, without arbitrarily lowering security criteria.

1. Can users use password managers/passkeys where appropriate?
2. Are there equivalent paths for people without smartphones or unable to use biometrics?
3. Does recovery support legitimate users while resisting takeover?
4. Does login/MFA rate limiting create attacker-triggerable denial-of-service?
5. When an enterprise IdP fails, are runbooks and appropriate notices ready?
6. Do sensitive authentication steps clearly explain reasons without leaking excessive policy internals?
7. Have login, OTP, recovery, and step-up flows been tested for accessibility?
8. Are false-deny events measured and safely resolved without creating permanent bypasses?

**False permit** (allowing an attacker) and **false deny** (blocking legitimate users) are distinct errors. A system with a high denial rate is not necessarily secure; it may disrupt business and encourage insecure workarounds.

## 28. Logging, monitoring, and authentication evidence

For assurance, the system must observe **critical authentication events** and **the reliability of the evidence collection system itself**.

### Event classes to consider

- Login attempts, success/failure, method category, and trusted IdP.
- New authenticator enrollment, modification, removal.
- Password reset, account recovery, unlock, and credential replacement.
- MFA/step-up challenges and outcomes.
- Session issuance, rotation, expiry, revoke/logout.
- Privilege elevation, admin/break-glass authentication.
- Workload identity/token/certificate usage at an appropriate granularity.
- Federation trust, issuer/client/redirect/role mapping changes.
- Excessive attempts, unusual login risks, blocked requests.
- Auth service, IdP, telemetry source health, and security configuration changes.

### Suggested evidence fields

| Field | Role |
| --- | --- |
| **event_id, correlation_id** | Link request, IdP, session, and resource outcome. |
| **occurred_at, ingested_at** | Event timestamp and collection lag. |
| **principal_ref, principal_type** | Protected identity reference, not necessarily email. |
| **tenant_ref, environment** | Scope, organization, and environment. |
| **auth_method/profile** | Enforced method and policy version. |
| **decision/outcome/reason_code** | Success, reject, step-up, expired, unknown; no secret leakage. |
| **issuer/client/resource** | Trust source and relevant resource. |
| **signal_freshness** | Freshness of device/risk/identity status when required. |
| **collector/source/version** | Provenance and source health verification. |

### Do not log secrets

Never store passwords, OTPs, recovery tokens, full bearer tokens, session cookies, private keys, raw biometrics, or unnecessary payloads. Session IDs may be **pseudonymized/hashed by design** for correlation while avoiding turning the evidence store into a credential vault.

### Checking telemetry health

If the login audit collector goes silent, a drop in failed logins to zero is not evidence that the system is safer. Observability requirements need heartbeats, schema validation, ingestion lag, integrity, access reviews, and source-loss handling.

## 29. Authentication-related nonfunctional requirements

Authentication is both a security control and a factor in performance and availability. Nonfunctional requirements must be documented with justification.

| Quality attribute | Example verifiable requirement |
| --- | --- |
| **Latency** | Authentication/step-up p95/p99 meets business-approved thresholds under defined load. |
| **Availability** | Login provider dependencies and emergency procedures meet service targets. |
| **Consistency** | Credential revocation or role updates propagate effectively within permitted windows. |
| **Scalability** | Rate limiting and authenticator verification do not fail uncontrollably under legitimate bursts. |
| **Resilience** | Single provider/region failure creates neither bypasses nor loss of session control. |
| **Privacy** | Authentication telemetry is minimized and never misused. |
| **Accessibility** | Target user groups can complete authentication/recovery per design criteria. |
| **Interoperability** | OIDC/SAML/WebAuthn profiles are tested against approved clients/IdPs. |
| **Maintainability** | Key/cert/policy rotation supports controlled rollout, audit, and rollback. |
| **Auditability** | Critical authentication actions have logs covering the required period and evidence linkage. |

Do not write "login must be fast" or "IdP always available" without specifying **test workload, scope, time window, thresholds, and failure semantics**. Authentication availability must also be evaluated under credential stuffing/DoS attacks.

## 30. Authentication requirement catalog for a multi-tenant SaaS

The following codes are **internal examples**, not standard clauses or mandatory regulations. A real project must select requirements based on threat model, asset classification, client types, obligations, and approved baselines.

| ID | Testable requirement | Minimum acceptance/evidence |
| --- | --- | --- |
| **AUTH-001** | All interactive login paths to in-scope resources enforce appropriate authentication policy. | Path inventory, effective config, legacy/bypass login attempts. |
| **AUTH-002** | Critical/privileged access uses strong auth mechanisms matching approved assurance levels. | Factor/flow conformance, denied weak paths, exceptions. |
| **AUTH-003** | Local password verifiers are protected by dedicated password hashing and secure lifecycle. | Code/config review, safe migration tests. |
| **AUTH-004** | Login/recovery endpoints limit guessing, enumeration, and abuse. | Throttling, known/unknown account tests, false-deny metrics. |
| **AUTH-005** | Authenticator registration, removal, and replacement bind to the exact account. | Enrollment/replacement negative tests, audit. |
| **AUTH-006** | Account recovery does not create takeover paths bypassing approved assurance. | Recovery takeover tests, support-role review. |
| **AUTH-007** | OIDC login verifies issuer, audience, state, nonce/PKCE per flow and valid keys. | Invalid token/callback tests, RP configuration. |
| **AUTH-008** | SAML assertion validation aligns with trust profile and resists signature wrapping/replay. | Wrong audience/recipient, replay tests, library/config review. |
| **AUTH-009** | Account binding between IdP and SaaS preserves issuer, subject, and tenant trust. | Same-email/different-issuer tests, mapping review. |
| **AUTH-010** | APIs accept only credentials with valid issuer, audience, times, trust, and token type. | Wrong-audience/expired/bad-signature/API-bypass tests. |
| **AUTH-011** | Resource servers enforce authentication independently of client-side UI. | Direct requests with invalid/missing tokens. |
| **AUTH-012** | Session issuance prevents fixation and session tokens are protected per platform. | Pre/post-login session ID test, cookie/transport review. |
| **AUTH-013** | Session idle/absolute lifetime, logout, and renewal have clear policies. | Expired/logout/reuse tests, effective session records. |
| **AUTH-014** | Credential/account offboarding and revocation achieve effective denial within approved window. | T0/T1/T2 drills across browser/API/download. |
| **AUTH-015** | Sensitive actions require recent/step-up authentication when mandated. | Stale-auth-time/step-up bypass tests. |
| **AUTH-016** | Auth service failures do not auto-downgrade assurance or open uncontrolled bypasses. | IdP/MFA/JWKS outage/fallback tests. |
| **AUTH-017** | Workload identities authenticate with approved trust, scope, and credential lifecycle. | Effective IAM/client auth, wrong-principal tests. |
| **AUTH-018** | mTLS identities bind to exact workloads and do not auto-grant business permissions. | Cert SAN/trust tests, denied resource operations. |
| **AUTH-019** | Privileged/admin/break-glass paths have separate inventory, controls, and audit. | Emergency drill, privileged login matrix. |
| **AUTH-020** | API keys/webhook secrets have appropriate scope, expiry/rotation, and replay protection. | Wrong/revoked/replayed request tests. |
| **AUTH-021** | IdP/trust/role mapping changes have owners, change control, and verification. | Config diff, approval, post-change negative tests. |
| **AUTH-022** | Authentication security events enable correlation without containing raw secrets. | Canary logging tests, audit fields, and retention review. |
| **AUTH-023** | Critical authentication telemetry has health monitoring and evidence-gap handling. | Kill-source simulation, unknown status. |
| **AUTH-024** | Mobile/native public clients use approved authorized flows and secure token lifecycles. | PKCE/redirect/interception/loss tests. |
| **AUTH-025** | Requirements have owners, tests, evidence, versions, and retest triggers. | Traceability coverage and assurance report. |

### Do not lump requirements of differing criticality together

Requirements for a public anonymous landing page differ from production database administration; human user requirements differ from workloads. Applying an un-tiered checklist can both over-control and miss critical vulnerabilities.

### Definition of Done for a requirement

**Implemented:** code/config is deployed.

**Verified:** criteria are tested via defined methods with observed evidence.

**Assured:** scope, population, quality, and assessment period support the conclusion; findings/exceptions/residual risk are fully reflected.

**Accepted risk:** authorized person accepts unmet portion; not synonymous with verified PASS.

## 31. Traceability: from risk to tests and evidence

A table of 25 requirements without tests may be just an **intention register**. Security assurance demands bidirectional traceability.

~~~mermaid
flowchart LR
    R["Risk / asset / threat"] --> Q["Authentication requirement"]
    Q --> C["Control design and owner"]
    C --> I["Implementation: IdP, app, gateway, workload"]
    I --> T["Positive, negative, failure-mode tests"]
    T --> E["Versioned evidence and assessment"]
    E --> F{"Requirement met?"}
    F -- "No or unknown" --> G["Finding / corrective action / residual risk"]
    G --> T
    F -- "Yes within scope" --> A["Time-scoped assurance conclusion"]
    A --> H["Change triggers / continuous reassessment"]
    H --> R
~~~

| Risk ID | Requirement ID | Control/owner | Test ID | Evidence | Assessed outcome |
| --- | --- | --- | --- | --- | --- |
| R-ACCOUNT-TAKEOVER | AUTH-002 | MFA/passkey policy / IAM owner | AT-02, AT-03 | Policy export, authentication traces | Pending real observation |
| R-FEDERATION-CONFUSION | AUTH-007, AUTH-009 | Trust registry / identity owner | AT-08, AT-09 | Config diff, token validation tests | Pending |
| R-STALE-SESSION | AUTH-014 | Session revocation / app owner | AT-14, AT-15 | T0/T2 canary log, resource outcome | Pending |
| R-WORKLOAD-IMPERSONATION | AUTH-017 | Workload identity / platform owner | AT-20, AT-21 | IAM, mTLS, short-lived token tests | Pending |
| R-CROSS-TENANT-ACCESS | AUTH-009 + separate AuthZ control | Subject binding + object authz | AT-11, AT-25 | Test result, DB/query authorization evidence | Pending |

All IDs and outcomes here are **illustrative**, not real findings. Traceability must support reverse questions: "Which requirement does this test prove? Which deployment/release does this evidence belong to? When a requirement changes, which tests must be updated?"

## 32. Java/Spring Security: implementing part of a requirement in a resource server

The following code illustrates **boundary authentication** in a Spring Security resource server using JWTs. The goal is to highlight **issuer, audience, expiration, and route protection** requiring verification, rather than replacing full implementation docs. Applications must configure issuer/audience from trusted sources.

~~~java
// Illustrative Spring Security 6+ configuration.
// Imports, application-specific settings and error handlers omitted.
@Configuration
@EnableMethodSecurity
public class InvoiceApiSecurity {

    @Bean
    SecurityFilterChain invoiceApi(HttpSecurity http)
            throws Exception {
        http.securityMatcher("/api/**");

        // Appropriate only for a stateless bearer-token API
        // that does not authenticate with browser cookies.
        http.csrf(csrf -> csrf.disable());
        http.sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS));

        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/status")
                .permitAll()
            .anyRequest()
                .authenticated());

        http.oauth2ResourceServer(oauth2 -> oauth2
            .jwt(Customizer.withDefaults()));
        return http.build();
    }

    @Bean
    JwtDecoder jwtDecoder(SecuritySettings settings) {
        String issuer = settings.trustedIssuer();
        String audience = settings.invoiceApiAudience();

        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withIssuerLocation(issuer).build();

        OAuth2TokenValidator<Jwt> issuerAndTimes =
            JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> expectedAudience = jwt ->
            jwt.getAudience().contains(audience)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Unexpected token audience",
                        null));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                issuerAndTimes, expectedAudience));
        return decoder;
    }
}
~~~

### What this code **does not yet** prove

1. **Issuer discovery/JWKS trust:** is the issuer provisioned securely? Are certificates/TLS, key rotation, and misconfigurations protected?
2. **Algorithm policy:** does the resource server enforce requirements on token type, signing algorithms, audience, and profile? Dependencies/configs and tests must be reviewed.
3. **Cookies/sessions:** disabling CSRF in the example is appropriate only for **stateless bearer APIs not using ambient cookie authentication**. If the app uses session cookies or similar endpoints, design appropriate CSRF protection and security filter chains; never copy the disable flag blindly.
4. **Other API routes:** `securityMatcher` covers only `/api/**`. Endpoints outside the prefix, actuator/admin, or websockets require independent filter chains and authorization policies.
5. **Strong authentication at IdP:** seeing a valid token at the API does not prove MFA/passkeys at the IdP met requirements; if assurance/reauthentication is needed, validate claims/context and trust contracts properly.
6. **Resource authorization:** `authenticated()` verifies only that a principal exists; it does not decide which tenant an invoice ID belongs to.
7. **Account revocation:** stateless JWTs can remain valid until expiry without an appropriate resource/session revocation strategy.
8. **Failure handling:** error codes, logging, observability, and rate-limiting require separate verification.

### Object/tenant verification layer

~~~java
@Service
public class InvoiceQueryService {
    private final InvoiceRepository repository;

    public InvoiceQueryService(InvoiceRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public InvoiceDto read(
            UUID invoiceId,
            VerifiedPrincipal principal) {

        if (principal == null ||
                !principal.mayReadInvoices() ||
                principal.tenantId() == null) {
            throw new AccessDeniedException("Not authorized");
        }

        Invoice invoice = repository
            .findByIdAndTenantId(
                invoiceId, principal.tenantId())
            .orElseThrow(() ->
                new ResponseStatusException(
                    HttpStatus.NOT_FOUND));

        return InvoiceDto.fromAllowedFields(invoice);
    }
}
~~~

In a real project, **VerifiedPrincipal must come from verified identity binding**, never constructed directly from a client-sent `tenantId`. The example also assumes the repository properly returns tenant-scoped data and service calls are protected per security architecture. Security reviews must test internal callers, async workers, cache/search/export, and not inspect controllers alone.

### Applicable tests for the example

| Input/case | Expected |
| --- | --- |
| No bearer credential when calling protected route. | Returns 401 or contract-equivalent outcome, no data. |
| JWT with wrong issuer, audience, or expired. | Authentication fails. |
| Valid JWT lacking `invoice.read` permission. | Authorization fails at the business layer. |
| Valid JWT for tenant A user, invoice belonging to B. | No B data, appropriate audit. |
| Old token after account revoked. | Behavior matches revocation strategy and approved window. |
| An `/admin` route outside the `/api` prefix. | Protected by its own policy, never skips security filters. |
| Browser cookie added to the same resource server. | Redesign CSRF and session controls if ambient credentials exist. |

## 33. Claim–Argument–Evidence (CAE) for authentication

Security assurance does not merely inspect implementations. It requires a consistent argument linking **claim, rationale, and evidence**.

### Illustrative claim

> "For interactive access and workload calls to the Invoice SaaS production APIs listed in release R, the system establishes an authenticated principal only when credentials/IdP assertions are verified within the right trust context; privileged paths enforce approved authentication levels; negative authentication cases in the test suite are rejected; and account/session revocation is verified within the assessed scope and period."

### Argument

1. **Complete scope:** all relevant login, API, native, admin, service, and fallback paths are inventoried.
2. **Risk-driven requirements:** principal/action/data sensitivity is classified; expected auth profiles are clear.
3. **Control design:** IdP, authenticators, sessions, tokens, workload credentials, and recovery have owners/standards.
4. **Implementation evidence:** effective configs, code, route mappings, certificates, keys, and production deployments match design.
5. **Verification:** positive, negative, misuse, and failure-mode tests prove expected outcomes.
6. **Operational effectiveness:** audit/telemetry, policy change records, revocation drills, and access reviews support conclusions for the period.
7. **Residual risk:** exceptions, inconclusive tests, and evidence gaps are transparent with designated decision-makers.

### Evidence matrix

| Assertion | Design evidence | Operating evidence | Limitations |
| --- | --- | --- | --- |
| Critical logins require strong authentication. | Baseline, threat model, flow maps, IdP policy. | Runtime config, weak-method negative tests, session audit. | Legacy/backup login paths outside inventory. |
| Federation assertions are verified. | OIDC/SAML profile, trust registry. | Wrong issuer/audience/state/replay tests, config snapshots. | Newly added vendor IdP not yet tested. |
| Tenant subjects are not mislinked. | Identity mapping design, link policy. | Same-email cross-IdP tests, account lifecycle traces. | Legacy account migrations. |
| Workload credential scope is appropriate. | Trust model, IAM policy, key lifecycle. | Effective permissions, denied-use tests, rotation audit. | Undiscovered cached credentials and external integrations. |
| Revocation is effective. | Session/token revoke strategy and SLA/risk threshold. | T0/T2 drills across browser/API/worker/download. | Offline sessions or valid signed URLs still active. |
| Recovery does not bypass security. | Recovery design, approval/notification requirements. | Replay/expired/false recovery/support misuse tests. | Certain manual support paths not yet assessed. |
| Logs contain no secrets. | Event schema, redaction/retention policy. | Canary credential tests, log/source health checks. | Downstream collectors need separate review. |

### Evidence that can refute the claim

A customer can bypass MFA via an alternate login; a bearer token from another issuer is accepted; a recovery token can be reused; a workload principal with revoked permissions still calls KMS; or a deprovisioned account still exports data via a signed link. **Never cherry-pick green configuration screens and ignore contradictory evidence**.

## 34. Verifying Design Effectiveness and Operating Effectiveness

### Design effectiveness

Review requirements and design to ask:

- Do threat scenarios cover credential theft, phishing, session theft, reset abuse, federation confusion, and workload impersonation?
- Do authenticators fit user/risk contexts, and do enrollment and recovery carry matching assurance?
- Do login, admin, API, service, mobile, and legacy paths have clear trust boundaries and policies?
- Are token/session lifetimes, revocation/expiry/step-up defined and testable?
- Does failure behavior prevent bypasses while preserving recovery plans?
- How are secrets, signing keys, and credentials protected?
- Does each requirement have an owner, threat-driven tests, and an evidence plan?

### Operating effectiveness

Evaluate implementation/actual state:

- Have effective IdP configs/SSO applications enabled the right methods?
- Do routes, reverse proxies, and resource servers verify tokens properly?
- Were tests with invalid token/issuer/audience/state/tenant/replay run on the exact release?
- Are workload identities and IAM grants free of bypasses/excessive rights?
- Do recovery, reset, and unlock operations have audit and safe failure behavior?
- Do revocation drills across sessions/tokens/downloads meet the window?
- Do audit sources capture sufficient events and health, and is policy drift detected?
- Are findings fixed and retested rather than merely ticket-closed?

**Design PASS does not equal Operating PASS.** An MFA enrollment screenshot supports only a narrow claim; one successful login does not prove brute-force or reset paths are safe.

## 35. Grounded authentication test plan

Before testing, define **threat, identity, resource, expected result, environment, method, synthetic data, evidence source, and safety guardrails**. Login/credential stuffing tests must use test accounts at safe rates without impacting real customer accounts.

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| **AT-01** | Protected endpoint called without credentials. | Rejected and no data returned. |
| **AT-02** | Interactive user enters valid password but lacks required factor. | No authenticated session created for protected path. |
| **AT-03** | Fallback/legacy login lacks strong auth. | Blocked by policy or covered by approved, evidenced exception. |
| **AT-04** | User enters common/blocked password at enrollment. | Rejected per baseline without leaking rule details/secrets. |
| **AT-05** | Credential guessing within experimental limits. | Throttling/risk response activates; valid users are not excessively locked out. |
| **AT-06** | Reset token reused a second time or past expiry. | Rejected and audited. |
| **AT-07** | Attacker attempts to add authenticator without sufficient assurance. | Denied or stepped up per policy. |
| **AT-08** | OIDC response with wrong state/nonce/PKCE. | No session established, safe error returned. |
| **AT-09** | Token with wrong issuer/audience/signature/expiration. | Rejected at resource server/RP per profile. |
| **AT-10** | SAML assertion with wrong recipient/audience/replayed. | Rejected; no wrong account linking. |
| **AT-11** | Two tenants share the same email but use different issuers/subjects. | Independent session/account associations. |
| **AT-12** | ID token sent to an API requiring an access token. | Rejected for wrong token type/purpose. |
| **AT-13** | Session fixation: attacker knows ID pre-login. | Pre-auth ID/state is not reused across authentication boundary. |
| **AT-14** | Logout/password reset followed by reusing old session. | Behavior meets revocation policy within defined window. |
| **AT-15** | Deprovision employee then test web/API/CLI/download. | Effective denial within window; measure T0/T2. |
| **AT-16** | Refresh token replayed or used by wrong client. | Detected/rejected per refresh token policy. |
| **AT-17** | Admin sensitive action with stale authentication. | Step-up/recent auth enforced. |
| **AT-18** | Support role attempts to reset super-admin MFA outside authority. | Denied or requires approval/dual control. |
| **AT-19** | Break-glass usage during drill. | Allowed only for designated identities; audit/notification/post-use review. |
| **AT-20** | Worker service A uses identity B or wrong audience. | Rejected at trust boundary. |
| **AT-21** | Untrusted or wrong-SAN mTLS cert, even on private network. | Rejected; do not trust solely by IP. |
| **AT-22** | Webhook with bad signature/old timestamp/replay. | Rejected, no business action applied. |
| **AT-23** | IdP/MFA/JWKS/risk service timeout. | Does not downgrade authentication assurance against requirements. |
| **AT-24** | Audit source disconnected or schema corrupted. | Health alert and evidence gap, never false PASS. |
| **AT-25** | User authenticated in A reads invoice B. | AuthN may PASS, yet object AuthZ must DENY. |
| **AT-26** | Mobile public client invokes flow with altered redirect/code. | No token issued or policy-violating session created. |
| **AT-27** | Credential/signing cert rotation in sandbox. | New trust policy works; old removed per transition plan. |
| **AT-28** | Session cookie transmitted over plaintext or leaked in logs. | Cookie/transport/log protections meet requirements. |
| **AT-29** | Device/risk signal is stale when step-up is needed. | Rejected/restricted/stepped up per missing-signal policy. |
| **AT-30** | Alternate route bypasses authentication middleware. | Path discovered and blocked; not mistakenly exposed publicly. |

### Test results must be meaningful

A test status **PASS** requires matching expected and observed results. If logs are missing to verify, use **INCONCLUSIVE/NOT TESTED** instead of PASS. If business requirements change, expected behavior must also be reapproved. Never infer from "30 tests ran" that **all login/API paths are covered**.

### Testing strategy

- **Unit:** token validators, password policy functions, authenticator binding, session logic.
- **Integration:** IdP ↔ RP ↔ resource server; DB/account lifecycle; credential storage.
- **Contract:** tenant federation configuration, callback URIs, partner/webhook signing.
- **End-to-end:** login→step-up→resource action→logout/revoke; recovery/privileged workflows.
- **Negative/adversarial:** wrong issuer, audience, tenant, authenticator, stale session, direct route.
- **Failure injection:** IdP unavailable, key rotation, stale JWKS, telemetry loss, retry pressure.
- **Operational drill:** offboarding, break-glass, credential compromise, rotation/recovery.

## 36. Case study: multi-tenant SaaS with MFA yet broken federation

### Hypothetical architecture

Invoice SaaS has:

1. Tenant A and B use OIDC from two different IdPs.
2. One person may use the same email at both organizations with unrelated accounts.
3. Browser redirects to the configured IdP for the tenant.
4. API creates an application session and authorizes access after successful OIDC callback.
5. Background export worker receives jobs with tenant context.

### Findings

| Finding | Observation | Risk |
| --- | --- | --- |
| F-AUTH-01 | Account linking relies solely on normalized email. | Cross-tenant account confusion on duplicate emails. |
| F-AUTH-02 | Redirect/issuer config can be edited by a regular customer user. | Registering rogue IdP or hijacking trust. |
| F-AUTH-03 | API verifies only token signature, ignoring audience. | Token substitution across services/clients. |
| F-AUTH-04 | Passwords can be reset with multi-use tokens during their lifetime. | Replay if reset link leaks. |
| F-AUTH-05 | UI logout does not invalidate backend session. | Stolen session remains usable. |
| F-AUTH-06 | Background worker trusts `tenantId` from queue payload. | User AuthN fails to stop cross-tenant export when AuthZ/job integrity breaks. |

### Separating root causes by control

Issues F-AUTH-01 through F-AUTH-05 directly involve **identity trust, authentication, credential lifecycle, and session management**. F-AUTH-06 involves **job integrity/authorization** even when the user authenticated properly. Calling all of these an "MFA bug" causes the team to fix the wrong place.

### Setting corrective requirements

- **AUTH-FED-05:** stable subject mapping per issuer/tenant; never use email as a global key.
- **AUTH-FED-06:** changing IdP requires verification by an authorized tenant admin and audit, with negative tests.
- **AUTH-010:** resource server validates issuer/audience/expiry and exact token type.
- **AUTH-006:** reset tokens are single-use, time-limited, and bound per policy.
- **AUTH-014:** logout/revocation takes effect on server-side resource paths.
- **Separate authorization requirement:** worker processes only server-verified jobs bound to the exact resource/tenant scope.

### Post-fix verification

Create two synthetic tenants with same-email accounts; test tokens with valid/wrong issuer/audience; attempt unauthorized federation changes; replay reset tokens; log out then reuse old sessions; send forged queue jobs. Each test needs **expected, observed, timestamp, identity/tenant scope, policy version, release, and trace to the finding**.

### Properly scoped conclusion

If tests pass on the assessed release, conclude **that the federation and session scenarios in the suite are verified**. Do not infer "no account was ever compromised" merely from a config change; if prior exposure is suspected, investigate usage logs, observation period, and residual risk.

## 37. Evidence quality: what data sufficiently supports assurance?

Combine multiple evidence types:

| Evidence | What it proves | What it does not prove alone |
| --- | --- | --- |
| **Security requirement baseline** | Conditions to meet, scope, and owner. | Implementation is working. |
| **IdP/RP policy export** | Declared configuration at collection time. | Whether legacy/direct bypasses exist. |
| **App/resource server config** | Validation paths and boundary design. | All routes/runtime instances are synchronized. |
| **Authentication tests** | Expected vs. observed on selected scenarios. | All attack methods or out-of-suite populations. |
| **Federation metadata/key history** | Trusted issuers, key lifecycle, and changes. | Accounts map to the right tenant if app mapping errs. |
| **Credential/password review** | Password storage and lifecycle implementation. | Login rate-limit/recovery/incident outcomes. |
| **Session/revocation drill** | Effective denial on tested paths. | All clients/offline signed URLs are revoked. |
| **Access/IAM review** | Workload identities and permission policies. | Resources cannot leak via business logic. |
| **Logs/telemetry** | Observed actions and states during the period. | No vulnerabilities exist if sources are missing or logging is off. |

### Minimum evidence metadata

Evidence ID; requirement/control/test IDs; asset/app/tenant population; environment/region; build/policy version; collection method; source/collector version; time window; expected/observed outcome; reviewer; evidence location/integrity; known limitations; retest link.

### Protecting the evidence repository

Authentication evidence is highly sensitive: knowing authentication flows, issuers, policies, principal IDs, and admin paths helps attackers. Never keep raw credentials, OTPs, or tokens in evidence packs; apply access controls, redaction, versioning, and appropriate retention. Hashes/checksums detect tampering yet **do not prove the original event source was trustworthy**.

## 38. Continuous authentication assurance and triggers

Authentication controls easily drift when **adding clients, changing IdPs, updating redirect URIs, rotating signing keys, opening APIs, adding privileged roles, or upgrading SDKs/frameworks**.

### Cycle

~~~mermaid
flowchart TD
    A["Risk, asset and identity inventory"] --> B["Authentication requirements baseline"]
    B --> C["Design: IdP / authenticators / sessions / workload"]
    C --> D["CI: conformance and negative tests"]
    D --> E["Deploy and runtime configuration readback"]
    E --> F["Audit events, revocation drills, policy drift"]
    F --> G{"Requirement verified?"}
    G -- "No / unknown" --> H["Finding, risk and root-cause analysis"]
    H --> I["Remediation + controlled retest"]
    I --> D
    G -- "Yes within scope" --> J["Time-scoped assurance record"]
    J --> K["New tenant, IdP, token, app or threat change"]
    K --> A
~~~

### Reassessment triggers

- New identity provider, tenant SSO connection, or trust anchor.
- Changes to authenticator/phishing-resistance baseline or recovery mechanism.
- New app, API route, OAuth client, native app, or partner integration.
- Changes to token issuer/audience/session/cookie policy.
- Signing keys/certificates rotated, revoked, or compromised.
- Changes to workload identity/CI/CD credentials, cloud roles, or mTLS CA.
- New privileged role or expanded support access.
- Credential stuffing, phishing, session theft, or account takeover incident.
- Missing authentication logs, collector down, no audit coverage.
- Critical AuthN/AuthZ negative test fails, unexplained authentication bypass.

### Separating coverage from correctness

Automated policy-as-code can detect missing MFA flags, insecure redirects, wildcard roles, or unsigned artifacts, yet **end-to-end tests and business evaluations** are still needed to verify subject binding, recovery abuse, and effective session revocation.

## 39. KPIs, KRIs, and KCIs for Authentication requirements

A good scorecard should not publish only "100% MFA". It must measure **coverage, effectiveness, revocation, security outcomes, usability, and evidence quality** across different populations.

| Metric ID | Definition/method | What cannot be inferred |
| --- | --- | --- |
| **AUTH-M01 – Protected path coverage** | Protected login/API/admin paths with policy and verified enforcement / all eligible paths in reconciled inventory. | Does not automatically prove policies decide correctly. |
| **AUTH-M02 – Strong authentication enforcement** | Eligible interactive access paths enforcing approved profile / total paths requiring that profile. | Does not measure service accounts or phishing resistance if undefined by profile. |
| **AUTH-M03 – Phishing-resistant adoption** | Mandatory-group identities using approved method / identities in that group. | Enrollment differs from runtime enforcement; fallbacks may be weak. |
| **AUTH-M04 – Privileged access protection** | Privileged paths/actions with passing controls and tests / privileged population. | Does not measure wrong business permissions or overly broad privilege grants. |
| **AUTH-M05 – Unowned machine identities** | Machine principals lacking proper owner/lifecycle / effective machine identities inventory. | Incomplete inventory skews figures. |
| **AUTH-M06 – Wrong-token rejection** | Invalid issuer/audience/expired/bad-signature cases rejected / ground-truth tests. | Cannot infer every attack token was tested. |
| **AUTH-M07 – Recovery abuse negative tests** | Reset/linking/re-enrollment misuse cases blocked / cases in approved suite. | Only tested suite, does not prove all support paths. |
| **AUTH-M08 – Effective revocation latency** | Time percentiles T0→T2 across controlled scenarios by client/resource. | Never use API revoke response as T2. |
| **AUTH-M09 – Authentication failure handling** | IdP/MFA/JWKS outage scenarios meeting policy / attempted failure tests. | Availability level requires separate analysis. |
| **AUTH-M10 – Policy/config drift** | Policy/trust changes outside baseline or lacking approval in period; tiered by criticality. | Low change count does not prove policy correctness. |
| **AUTH-M11 – Credential compromise response** | Verified containment time and findings/retests. | Does not mean pre-incident data was unexposed. |
| **AUTH-M12 – Evidence health** | Critical auth telemetry sources meeting health/freshness / inventoried sources. | Collector heartbeat does not prove every event was logged. |
| **AUTH-M13 – Test traceability** | Requirements with accurate tests and fresh in-scope evidence / requirements to assess. | Having tests does not prove tests are right or population is complete. |
| **AUTH-M14 – False-deny friction** | Valid user journeys wrongly blocked per synthetic/real support signals; tiered. | Never optimize UX by arbitrarily lowering security controls. |
| **AUTH-M15 – Exception expiry** | Overdue/unowned auth-factor exceptions; by impact. | Signed exception does not equal control PASS. |

### Formulas and denominators must be clear

If there are 200 application endpoints yet the inventory knows only 160, reporting "160/160 protected = 100%" is dishonest when the target is all 200. Report:

\[
\text{Known-inventory control coverage}
=\frac{\text{Protected paths among known eligible paths}}
{\text{Known eligible paths}}\times100\%
\]

Also report **discovered/unmapped endpoints**, inventory confidence, and unassessed paths. If the denominator is 0 or uncertain, the appropriate status is **N/A/UNKNOWN with rationale**, not default PASS.

### Baselines and thresholds

Each metric needs an owner, risk-tier segmentation, methodology, expected threshold, and actions when unmet. Do not arbitrarily set "99.99%" for every case without defining population, feasibility, threats, and business requirements.

## 40. YAML template for authentication requirement and evidence plan

The following template belongs **within the lesson**, not as an actual IdP deployment config or module metadata. Paths and identifiers are illustrative only.

~~~yaml
requirement_id: AUTH-FED-009
title: "Verify tenant-bound federated identity"
status: illustrative_not_assessed
module: SECURITY_SECURITY_ASSURANCE
objective: >
  Prevent account takeover and cross-tenant session confusion
  caused by federated identity misbinding.
scope:
  system: invoice-saas
  environment: production
  clients:
    - browser-relying-party
  subject_populations:
    - enterprise-customer-users
  data_classification: Confidential
threats:
  - "Wrong issuer accepted"
  - "Subject from tenant A mapped into tenant B"
  - "Account linking based only on email"
requirement: >
  The relying party shall create a principal only after validating
  the configured issuer, audience, signature, transaction binding
  and appropriate expiry conditions, and shall bind the identity
  to an authorized tenant using approved account-linking rules.
acceptance_criteria:
  - "Registered IdP for the requested tenant is verified"
  - "Unknown issuer and wrong-audience tokens are rejected"
  - "Same email at unrelated IdPs does not merge accounts"
  - "Unauthorized federation config changes are denied and audited"
  - "No session is established after failed verification"
control_owners:
  identity: "Identity Platform Owner"
  application: "Invoice Application Owner"
  assurance: "Security Assurance Assessor"
verification:
  positive_tests:
    - "approved_issuer_valid_subject_login"
  negative_tests:
    - "wrong_issuer"
    - "wrong_audience"
    - "same_email_different_issuer"
    - "callback_state_mismatch"
    - "unauthorized_idp_registration"
  failure_tests:
    - "idp_unavailable_no_weak_fallback"
  evidence_requirements:
    - "versioned_trust_registry"
    - "policy_and_configuration_readback"
    - "timestamped_test_results"
    - "session_creation_and_deny_audit"
  outcome: "NOT_TESTED_IN_EXAMPLE"
  sample_scope: "To be documented at test execution"
known_limitations:
  - "Legacy tenant migrations require additional checks"
reassessment_triggers:
  - "new_tenant_idp"
  - "issuer_or_signing_key_rotation"
  - "account_linking_logic_change"
  - "federation_incident"
risk:
  current_residual: "NOT_ASSESSED"
  risk_owner: "Customer Identity Risk Owner"
  exception_expiry: null
~~~

### Usage in an assurance program

1. Link the requirement ID to the threat model and change request.
2. Lock in owners and approved profiles before implementing.
3. Build a test suite covering positive, negative, and failure cases.
4. Collect evidence **from actual production/releases or defined environments**, never treating the YAML example as evidence.
5. Report FAIL/UNKNOWN when conditions are unmet or collectors are missing.
6. Update conclusions only after mitigation/retest and authorized risk decisions.

## 41. Exceptions, remediation, and residual risk

Legacy login paths, support recovery, or partner APIs may not yet meet the authentication baseline. Manage them transparently instead of dropping them from the denominator to make dashboards look good.

### Specifying an exception

| Field | Content |
| --- | --- |
| **Affected population** | Account/client, application route, tenant, environment, and user/workload category. |
| **Requirement not met** | Which exact condition is unmet. |
| **Threat and impact** | Phishing, replay, account takeover, data disclosure, or availability. |
| **Existing controls** | What is currently active and supporting evidence. |
| **Compensating controls** | Permission restrictions, monitoring, network restrictions, JIT, or tested manual approvals. |
| **Owner and approver** | Implementer and risk owner with proper authority. |
| **Expiry and reassessment** | Expiration date, incident triggers, policy changes, or data class changes. |
| **Remediation plan** | IdP migration, adding MFA, replacing clients, rotating credentials, upgrading legacy flows. |
| **Retest criteria** | Which scenarios must PASS to retire the exception. |

### Current vs. target risk

**Current residual risk** describes risk given the controls actually deployed; **target residual risk** is expected risk after remediation and verification. Planning MFA does not suddenly protect password-only accounts with MFA today.

### Risk acceptance cannot replace mandatory obligations

An internal exception does not automatically waive mandatory contractual/legal/standard obligations. If a profile/partner requires specific authentication methods, the organization must verify exact conditions and actual exception approval authority; never use "business approved" wording in place of evidence.

### Closing findings

A finding "OIDC audience not validated" closes only when code/config changes, the release deploys, negative wrong-audience tests are rejected, and telemetry/effective scope are verified. Ticket status Done does not automatically prove successful remediation.

## 42. Misconceptions when writing authentication requirements

| Misconception | Accurate understanding |
| --- | --- |
| "SSO means authentication security is complete." | Must verify IdP trust, account linking, sessions, and resource servers. |
| "Having MFA means phishing is impossible." | Some MFA/OTPs remain vulnerable to phishing/AiTM; evaluate phishing resistance by implementation. |
| "100% users enrolled in MFA means all paths are protected." | Legacy, admin, recovery, native, and service paths may exist. |
| "Authentication and authorization are the same." | Authentication identifies the principal; per-resource/action permissions are a separate check. |
| "Valid JWT signature means the API may accept the token." | Need issuer, audience, times, token type, and AuthZ. |
| "Sending an ID token to an API is fine." | ID tokens are usually for RPs; resource servers need API-appropriate credentials. |
| "Email is a trustworthy global identifier." | Emails can change, be recycled, and collide across IdPs/tenants. |
| "Strong passkeys mean enrollment/recovery need no protection." | Attackers can take over by adding authenticators or via weak resets. |
| "Biometrics always mean the server holds biometric templates." | Designs exist using biometrics solely to unlock local authenticators. |
| "mTLS suffices for a service to read all data." | Certificate identity does not auto-grant business/tenant authorization. |
| "An API key proves the user passed MFA." | API keys usually prove possession of a shared secret/client credential. |
| "Logging out of the UI deletes all access tokens." | Tokens/sessions/signed URLs have their own lifecycles. |
| "IdP disable returning success means the user lost all access." | Must measure effective denial at resources across paths. |
| "Setting infinite rate limits is safer." | Can cause account lockout DoS and false denies. |
| "Mandating frequent password changes is always better." | Must follow guidance/baseline/risk; arbitrary rotation can increase password reuse. |
| "No failed logins means no attacks." | Logs may be missing, detectors silent, or attackers using stolen sessions. |
| "Backup logins do not need auditing." | Fallbacks and break-glass typically carry very high risk. |
| "The framework handles all routes by default." | Must verify filters, matchers, websockets, admin, and direct paths. |
| "One successful login test proves security." | Need negative, misuse, recovery, federation, failure, and revocation tests. |
| "Risk acceptance means the requirement PASSED." | Acceptance is a conditional decision, not a substitute for control effectiveness. |

## 43. Checklist for assessing Authentication requirements

1. **Scope:** are all user/admin/workload/client/partner/fallback paths inventoried?
2. **Risk:** are credential theft, phishing, account takeover, replay, federation confusion, and service impersonation evaluated?
3. **Definitions:** are identity proofing, AuthN, federation, AuthZ, and session management distinguished?
4. **Assurance:** do authenticators/profiles match resource sensitivity and applicable requirements?
5. **MFA/phishing:** are methods/fallbacks/recovery/enrollment tested, not just enrollment dashboards?
6. **Passwords:** are verifier storage, blocklists, guessing controls, and resets secure?
7. **Passkeys:** are RP ID/origin, challenges, signatures, account binding, and lifecycle verified?
8. **OIDC:** are issuer, audience, state, nonce, PKCE, redirects, key rotation, and token purpose right?
9. **SAML:** are metadata, signatures, recipient/audience, times, replay, and mapping right?
10. **Tenant:** is account linking by issuer/subject/tenant, not email alone?
11. **APIs:** do protected routes including GraphQL/gRPC/WebSockets enforce separate AuthN and AuthZ?
12. **Workloads:** do service principals have owners, key/secret lifecycles, mTLS trust, and effective scope?
13. **Privileged:** do admin/CI/CD/control-plane/break-glass paths have policies and audits?
14. **Sessions:** are fixation, cookies, expiry, logout, revocation, stale tokens, caches, and offline access covered?
15. **Recovery:** are resets, unlocks, re-enrollment, support access, and notifications covered?
16. **Failure:** do IdP/MFA/JWKS/session-store/risk-signal outages avoid creating bypasses?
17. **Usability:** are false denies, accessibility, and safe support/recovery considered?
18. **Traceability:** does each requirement have threat, owner, control, test, evidence, and version?
19. **Tests:** are positive, negative, failure-mode, runtime, and operational drills complete?
20. **Evidence:** are sources, populations, environments, times, expected/observed, and telemetry health clear?
21. **Risk:** do findings, exceptions, and current/target residual risks have owners/expiries?
22. **Change:** do adding IdPs, routes, issuers, SDKs, workloads, and privileged roles trigger reassessment?

## 44. Case exercises and suggested solutions

### Exercise A — Very high MFA adoption

A SaaS reports 99% employee MFA enrollment, yet a legacy admin app login path accepts password-only.

**Hint:** Requirements must cover **all privileged interactive paths**, not just enrolled headcount. Inventory legacy/admin/fallback paths, check effective policies, and attempt weak-method logins. If not yet upgraded, manage an exception with expiry, compensating controls, and a risk decision.

### Exercise B — OIDC token with valid signature yet wrong audience

An invoice API receives a valid token issued by the right IdP, yet this token's audience is intended for a different API.

**Hint:** This is token substitution. AUTH-010 requires validating issuer, audience, times, signature, token type, and scope; include negative wrong-audience tests and ensure the resource server does not misuse ID tokens.

### Exercise C — Two customers share the same email

Tenants A and B both use `helpdesk@example.invalid` across two separate IdPs. The SaaS links accounts by email, letting user A view B's profile.

**Hint:** The identity binding model must consider issuer + subject + tenant trust, not email alone. Add cross-IdP tests and approval-gated account linking changes; if data was exposed, investigate and assess impact separately.

### Exercise D — Strong passkey yet weak support reset

A customer admin uses a passkey, yet support can delete passkeys whenever a caller knows the birth date.

**Hint:** Recovery assurance is weaker than primary auth. Write requirements for support recovery, proof of account control, privileged approval, notifications, appropriate hold/cooldown, and audit; never rely on simple security questions as sole proof.

### Exercise E — Valid service certificate

Service A holds an mTLS certificate from an internal CA and can call DELETE endpoints on service B's resources despite having no business need.

**Hint:** Peer authentication may PASS while authorization FAILS. Requirements must distinguish workload identity from resource/action permissions; test least privilege, network/path IAM, and audit events.

### Exercise F — Offboarded employee still holds a session

HR deprovisions a user at 09:00, IdP disables the account at 09:02; a browser session continues downloading data until 14:00.

**Hint:** Measure T0→T2 at the resource, not just API disable time. Examine session stores, access token expiry, signed URLs, downstream services, and the approved risk window; update the revocation strategy.

### Exercise G — SDK upgrade drops issuer check

An application upgrades its JWT library and disables issuer validation to avoid login errors. All positive login tests still PASS.

**Hint:** Need negative wrong-issuer tests and policy conformance regression; change gates must not test only the happy path. Revert/fix per plan, assess production impact and risk during the exposure period.

### Exercise H — Signed webhook gets replayed

A partner sends a signed payment status event. An attacker replays the old message multiple times, and the service creates multiple transactions.

**Hint:** A valid signature verifies sender/message per design, yet timestamps/message IDs, replay caches, idempotency, and business state validation are needed; test replays and duplicate side effects.

### Exercise I — Rate limiter locks out accounts

An attacker sends failed logins to a key account, locking out the legitimate user continuously.

**Hint:** Balance credential attack mitigation with availability; use appropriate signals/throttling, build safe recovery flows, measure false denies, and tune per threat model rather than disabling rate limits altogether.

### Exercise J — A collector stops running

This month's dashboard reports 0 authentication failures, yet the IdP audit source stopped ingesting for three days.

**Hint:** This is an evidence gap. Include health metrics, timestamps/windows, and unknown handling; never conclude 0 attacks and review claims published for the period.

### Exercise K — Team has only one positive test

The test "user with valid password + OTP can log in" passes, yet does not test reset tokens, fallbacks, session fixation, or issuer mismatch.

**Hint:** This is evidence only of one flow's functionality. Supplement with threat-driven negative, recovery, token trust, revocation, and failure tests; coverage must be grounded in population/requirement IDs.

### Exercise L — Key rotation causes an outage

The IdP rotates its signing key, the API caches stale JWKS and rejects all new tokens; operations proposes disabling signature validation.

**Hint:** Never disable signature validation. Establish a key rotation transition plan, policy-compliant JWKS cache refresh, safe rollback/circuit handling, positive/negative tests, and pre/post-change monitoring.

## 45. Conclusion: an authentication requirement is a provable commitment

A valuable **authentication requirement** must specify **principal, trust boundary, resource, authentication conditions, method/assurance, lifecycle, failure behavior, and acceptance evidence**. Controls like password policies, MFA, passkeys, OIDC/SAML, mTLS, and workload identities are meaningful only when enforced in the right scope without unintended bypasses and verified via **positive/negative/failure-mode tests**.

In **SECURITY_SECURITY_ASSURANCE**, authentication requirements cannot be separated from **risks of identity spoofing, account takeover, credential compromise, session theft, recovery abuse, federation confusion, and non-human identities**. Yet authentication must also be distinguished from authorization: a properly authenticated user **is not necessarily authorized** to access a specific invoice, tenant, or action.

Security assurance links **risk → requirement → design → implementation → evidence → assessment → corrective action**, then reassesses when accounts, IdPs, tokens, policies, applications, or threat models change. **Conclude that authentication requirements are met only within the scope, version, and period backed by reliable evidence; never extrapolate a green MFA screen or a single successful login into system-wide assurance.**
