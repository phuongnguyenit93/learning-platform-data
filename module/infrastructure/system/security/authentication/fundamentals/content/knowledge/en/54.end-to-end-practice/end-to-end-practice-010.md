# Completing the Authentication Dossier

> **Chapter:** End-to-End Practice  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Practice:** Designing, testing, and preparing approval for a complete authentication system—from identity and credentials to sessions, federation, recovery, and incident operations.

## 1. Practice Objectives

In this lesson, learners take the role of the engineering and security team for an e-commerce platform with a customer portal, employee portal, and internal APIs. The task is to complete an **authentication dossier** clear enough for development teams to implement, operations teams to monitor, and reviewers to evaluate.

The dossier does not merely describe login screens. It must answer:

- Who is accessing: customers, employees, administrators, or workloads?
- Which credentials prove identity and which authorities issue them?
- Across which trust boundaries does the system verify credentials?
- When is MFA or step-up required? Which factors are phishing-resistant?
- What are token and session audiences, scopes, lifetimes, rotation, and revocation?
- What attributes govern federation and identity linking?
- When devices are lost or accounts compromised, is recovery safe?
- How are brute force, credential stuffing, replay, and MFA fatigue detected?
- When an IdP, signing key, or credential is compromised, can responders contain it?
- What evidence is required prior to sign-off?

### Learning Outcomes

Upon completion, learners can:

1. Translate product requirements into testable authentication requirements.
2. Inventory principals, credentials, factors, and dependencies.
3. Draw trust boundaries and authentication flows for both humans and workloads.
4. Design passwords, MFA, passkeys, certificates, tokens, sessions, and federation.
5. Build controlled identity linking and account recovery.
6. Author threat models, policy matrices, and test matrices.
7. Define telemetry, privacy, incident response, and rollout.
8. Assemble evidence and make accountable go/no-go decisions.

## 2. Scenario and Assumptions

The ShopSphere platform provides:

- A customer portal for registration, login, order viewing, and payments.
- An employee portal for order processing, refunds, and customer support.
- An admin portal for configuration and permission management.
- Internal services such as Order, Inventory, Payment, and Notification.
- Federated sign-in for employees via an enterprise Identity Provider (IdP).
- APIs for workloads and partner integrations.

The system has five principal groups:

| Group | Example | Risk Exposure |
|---|---|---|
| Customer | Purchasing customers | Accounts, personal info, orders, and payments |
| Workforce | Support/operations staff | Customer data and business operations |
| Privileged workforce | Admins, security operators | Trust configs, permissions, credentials, and broad data |
| Workload | Order Service, Payment Service | Service-to-service calls and business data |
| Partner client | API-calling partners | Contractually granted API scopes |

Initial assumptions:

- Customers use passwords or passkeys; MFA is required per risk and sensitive actions.
- Workforce signs in via OIDC with the enterprise IdP; privileged workforce requires phishing-resistant MFA.
- Workloads use dedicated identities, short-lived tokens, and TLS/mTLS per architecture.
- Browser applications use server-side sessions.
- APIs use access tokens with explicit audiences and scopes.
- Recovery provides support paths for lost devices without becoming an MFA bypass.

These are exercise assumptions. When applying to real systems, substitute owner-confirmed data; never treat illustrative values as production configurations.

## 3. Scope and Responsibility Boundaries

Before designing, explicitly distinguish system-owned components from dependencies.

### In Scope

- Registration and identity verification commensurate with account type.
- Login, logout, MFA, and step-up.
- Password and passkey lifecycles.
- OIDC federation for workforce.
- Identity linking between internal accounts and external identities.
- Token issuance/validation, session management, and revocation.
- API/workload authentication.
- Account recovery and factor replacement.
- Authorization handoff, auditing, monitoring, and incident containment.

### Dependencies Requiring Owners

| Dependency | Responsibility | Questions to Verify |
|---|---|---|
| Customer identity store | Credentials and account state | Who manages, backs up, and revokes? |
| Workforce IdP | Employee and privileged authentication | Issuer, MFA policy, key rotation, and incident contacts? |
| Email/SMS provider | Notifications and some recovery channels | Delivery, abuse controls, and data handling? |
| KMS/HSM | Signing keys and secret operations | Key custody, access audits, and emergency rotation? |
| Session store | Server-side sessions | Consistency, TTL, backups, and revocation propagation? |
| API gateway | Routing and token enforcement | Trusted proxy, header handling, and policy ownership? |
| Monitoring/SIEM | Detection and auditing | Retention, access controls, and alert owners? |

A dependency may sit outside direct team ownership yet remain inside the trust model. Document assumptions, service levels, owners, and outage responses.

## 4. Functional Requirements and Security Invariants

Write requirements as testable conditions. Avoid vague statements like “authentication must be secure.”

### Functional Requirements

- Customers can register, verify contact channels, and sign in with supported methods.
- Customers can enroll, use, and revoke passkeys.
- Workforce uses configured IdPs; portals must not accept arbitrary issuers.
- Privileged actions require appropriate assurance, potentially including step-up.
- Workloads receive tokens scoped to the right resources and scopes.
- Users can log out, revoke sessions, and recover accounts per policy.
- Users receive clear status messages with guidance on next steps.

### Security Invariants

1. No full session exists before all mandatory authentication steps complete.
2. Principals are identified strictly from verified credentials or assertions.
3. Client inputs cannot assert trusted user IDs, roles, tenants, or authentication contexts.
4. Tokens are accepted only with valid issuer, signature, audience, lifetime, and policy.
5. Old sessions are invalidated following events requiring rotation/revocation.
6. Challenges, authorization codes, nonces, and recovery tokens carry protocol-compliant scope, lifetime, and single-use semantics.
7. Recovery is never weak enough for attackers to bypass primary controls.
8. Successful authentication does not automatically grant business permissions.
9. Dependency outages never turn into successful authentication.
10. Secrets and credentials never appear in logs, traces, or error responses.

### Traceability

Each requirement needs an ID, owner, test case, and evidence. Example:

| Requirement | Condition | Test/Evidence |
|---|---|---|
| AUTH-01 | Pending MFA creates no full session | State transition test |
| AUTH-02 | OIDC callback validates `state` and `nonce` | Integration test |
| AUTH-03 | API rejects wrong audience | Negative token test |
| AUTH-04 | Logout revokes server-side session | Multi-node test |
| AUTH-05 | Recovery token is single-use | Recovery test |
| AUTH-06 | Workload lacking scope cannot call API | Resource server policy test |

## 5. Identity Inventory

Create a list of principals and authoritative sources. Identifiers must remain stable within issuer scope rather than relying on mutable emails.

| Principal | Suggested Identifier | Authoritative Source |
|---|---|---|
| Customer | Internal customer ID | Customer identity service |
| Workforce | Issuer + subject from IdP | Workforce IdP |
| Privileged workforce | Issuer + subject + privileged role assignment | IdP and access governance |
| Order workload | Dedicated workload principal | Runtime identity provider |
| Payment workload | Dedicated workload principal | Runtime identity provider |
| Partner client | Client ID in partner registry | Authorization server/partner onboarding |

### Identifier Rules

- For federated identities, use protocol-stable issuer and subject pairs.
- Never auto-merge two accounts solely because emails match.
- Email and phone number are contact attributes; they can change or be recycled.
- Internal customer IDs must never be taken from browser inputs and trusted directly.
- Workload principals must bind to attested workloads/runtimes.
- All identity linking, unlinking, and merges require auditing and recovery workflows.

### Exercise

Determine:

1. Which principals can sign in interactively?
2. Which principals are strictly for API use?
3. Which identifiers are immutable and who is authorized to alter them?
4. If the IdP changes an employee's email, does the internal account remain properly linked?
5. If one partner client is revoked, are other clients affected?

## 6. Credential and Factor Inventory

A complete dossier tracks where each credential is issued, stored, used, and how it is revoked.

| Credential/Factor | Principal | Where Held or Verified | Primary Lifecycle |
|---|---|---|---|
| Password | Customer | Verifier inside identity service | Set, verify, reset, revoke |
| Passkey | Customer/workforce | Private key in authenticator; public key server-side | Register, assert, revoke |
| TOTP secret | MFA-enrolled principal | Authenticator and verifier | Enroll, verify, rotate/revoke |
| Push factor | Workforce principal | Authenticator/provider | Enroll, approve/deny, revoke |
| Recovery code | Customer/workforce | User; verifier stored protected | Issue, use once, rotate |
| Client certificate | Workload | Key store/KMS/HSM and verifier | Issue, renew, revoke |
| Access token | User/workload/client | Client and resource server | Issue, validate, expire, revoke |
| Refresh token | Client/user session | Client and authorization server | Rotate, reuse detection, revoke |
| Session cookie | Browser user | Browser and session store | Issue, rotate, expire, revoke |
| API key | Partner client if permitted | Secret manager and API gateway | Issue, scope, rotate, revoke |

For each credential, document owner, audience/use, storage, expiry, rotation, revocation, backup/recovery, and log restrictions.

## 7. Selecting Authentication Methods by Assurance

Not every principal and action needs the same method. Choose by risk, supportability, and operational needs.

| Use Case | Suggested Method | Rationale and Limits |
|---|---|---|
| Regular customer login | Passkey or password with risk controls | Passkeys resist phishing better; passwords need stuffing defenses |
| Customer payment or recovery change | Step-up via suitable passkey/MFA | Raises assurance before sensitive actions |
| Workforce login | OIDC with enterprise IdP | Centralizes lifecycle and policy |
| Privileged workforce | Passkey/security key or phishing-resistant method | Mitigates phishing and MFA fatigue |
| Service-to-service | Workload identity, short-lived tokens, mTLS where fit | Distinct identities and least privilege |
| Partner API | OAuth client authentication or certificate per contract | Provides client identity, scope, and revocation |
| Break-glass | Dedicated credentials, strict controls, and audit | Preserves emergency access during IdP outages |

Never claim all MFA is phishing-resistant. TOTP and push improve over password-only yet retain phishing or fatigue risks. Passkey/WebAuthn binds to origin/RP ID yet still needs device protection, recovery controls, and account lifecycle management.

## 8. Password Policy and Flow

### Recommended Policy

- Use dedicated password hashing with unique salts and appropriate parameters.
- Never store plaintext passwords or log passwords.
- Support password managers, paste, and autofill.
- Allow long passwords and Unicode under a consistent contract.
- Block common or leaked passwords per policy.
- Rate limit login attempts and detect credential stuffing.
- Public responses must not disclose account existence.
- Password reset tokens must be random, narrowly scoped, single-use, and expiring.

### Login Flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant W as Web App
    participant A as Authentication Service
    participant S as Session Store
    U->>W: Submit identifier and password
    W->>A: Login request over TLS
    A->>A: Apply rate limit and verify password
    A->>A: Check account state and MFA policy
    A-->>W: Challenge required or generic rejection
    W-->>U: Continue MFA or show safe error
    Note over U,S: Full session is created only after required factors pass
~~~

### Verification Checks

- Non-existent accounts and wrong passwords yield no account enumeration.
- Valid password with pending MFA grants no full session.
- Suspended accounts cannot sign in.
- Rate limits cannot permanently lock accounts solely from attacker-induced failures.
- Password resets handle sessions and refresh tokens per policy.

## 9. MFA and Step-Up Policy

MFA policies must specify when extra factors are required, which factors are accepted, and how lost factors are handled.

| Action | Suggested Policy |
|---|---|
| Customer views orders | Login per risk policy |
| Customer changes email/password | Reauthentication or step-up |
| Customer changes recovery method | Step-up and notification |
| Customer makes payment | Step-up per risk/transaction policy |
| Workforce opens portal | IdP policy and MFA |
| Privileged user alters access policy | Phishing-resistant MFA and approval |
| Admin accesses signing keys/KMS | Strong authentication, least privilege, and audit |

### MFA Controls

- Challenges bind to principal, session, and action.
- Challenges have expiry, retry caps, and single-use behavior.
- Push prompts display context; users can deny and report unexpected prompts.
- TOTP windows are narrow with rate limits and replay controls.
- Adding/removing factors requires appropriate verification.
- Recovery codes are single-use, never logged, and rotatable.
- Factor enrollment/removal emits audit events.

### Step-Up

Step-up must bind to a specific action. A challenge completed to view a profile must not automatically authorize approving a refund or rotating a signing key.

## 10. Passkeys and WebAuthn

Passkeys are public/private key credentials; the private key resides in the authenticator or supported sync ecosystem while the server retains the public key and credential metadata.

### Registration

1. Verified user initiates enrollment.
2. Server generates a fresh challenge bound to principal/session.
3. Browser runs the WebAuthn ceremony with the exact RP ID and origin.
4. Server checks challenge, origin, RP ID hash, credential ID, public key, and user verification per policy.
5. Server stores public key and required metadata.
6. Audit logs credential addition without logging private keys or raw assertions.

### Authentication

- Server generates a fresh challenge.
- Authenticator produces an assertion.
- Server verifies signature via registered public key.
- Server verifies challenge, origin, RP ID, and user verification.
- Server resolves principal from the credential record, not a client-sent user ID.

### Lifecycle and UX

- Users can view and revoke passkeys.
- Lost devices have a recovery workflow.
- Adding new passkeys requires appropriate proof/step-up.
- Synced passkeys and security keys are evaluated against assurance and policy.
- Error messages help users try another device/method without disclosing credential inventories to unauthenticated callers.

## 11. Certificates and Workload Identity

Workloads must not use human accounts or shared API keys. Every workload needs its own principal and trusted credential issuer.

### Design

- Runtime/identity provider attests the workload.
- Workload receives a short-lived certificate or credential.
- Private keys are protected by KMS/HSM or runtime keystores.
- Resource servers verify certificate chain, SAN/URI identity, validity, and policy.
- mTLS protects the channel and authenticates peers when configured.
- Authorization still checks scope, audience, and action.

### Lifecycle

- Issuance has an owner and trust domain.
- Renewal occurs before expiry.
- Rotation uses controlled overlap.
- Revocation applies across every verifier.
- Offboarding a workload revokes its identity and secrets.

A valid certificate proves identity under trust configuration; it does not automatically grant arbitrary business permissions.

## 12. Federation and OIDC

The workforce portal uses OIDC with the enterprise IdP. The application must verify the entire protocol context.

### Mandatory Flow Controls

- Authorization Code Flow with PKCE per client profile.
- `state` binds request and callback.
- `nonce` binds ID token to the authentication request.
- Redirect URIs match registered config exactly.
- Authorization codes are single-use and expiring.
- ID tokens verify signature, issuer, audience, timestamps, and required claims.
- JWKS/discovery fetched only from allowlisted issuers.
- Account linking relies on stable issuer + subject.

### Identity Linking

Never merge two accounts solely because emails match. A linking flow must:

1. Require the user to be signed into the existing account.
2. Verify control over the external identity.
3. Check issuer and subject.
4. Check whether the identity is already linked to another account.
5. Display results and require confirmation when appropriate.
6. Emit audit events and notifications.
7. Provide step-up-protected unlink/recovery workflows.

### Logout

Local logout ends the relying party's session. It does not automatically revoke all refresh tokens or sessions in other apps. The dossier must document local logout, IdP logout, and token/grant revocation separately.

## 13. Token Policy

Token contracts must specify token type, issuer, audience, scope, lifetime, storage, refresh, revocation, and validation.

### Access Token Example

~~~json
{
  "iss": "https://identity.shopsphere.example",
  "sub": "customer-482",
  "aud": "orders-api",
  "iat": 1795341600,
  "nbf": 1795341600,
  "exp": 1795341900,
  "jti": "token-ref-7f31",
  "scope": "orders.read orders.cancel"
}
~~~

This is illustrative data, not a production token. Real tokens must follow issuer profiles and omit unnecessary personal info.

### Resource Server Validation

- Trusted issuer.
- Allowlisted signature and algorithm.
- Audience matches the current API.
- Valid `exp`, `nbf`, and mandatory claims.
- Scope/permissions suffice for the action.
- Policies cover key rotation and caching.
- Revoked/denylisted tokens handled if architecture supports.

Access tokens and ID tokens serve different purposes. Never use an ID token instead of an access token to call APIs. Never trust a JWT merely because its payload decodes.

### Refresh Tokens

- Stored and transmitted over protected channels.
- Rotation/reuse detection per policy.
- Revoke token family upon signs of compromise.
- Never place refresh tokens in browser storage/logs.
- Verify logout/recovery handles refresh tokens.

### Bearer vs. Sender Constraint

Bearer tokens can be used by whoever holds them. For high risk, consider sender-constrained tokens like mTLS-bound or DPoP per architecture and supported profiles. Never claim timestamps or `jti` automatically stop replay without server enforcement mechanisms.

## 14. Session Policy

Browser sessions are credentials with their own lifecycle.

| Attribute | Decision to Record |
|---|---|
| Session ID | Randomly generated, no predictable info |
| Rotation | Rotate after login and step-up |
| Cookie | `Secure`, `HttpOnly`, `SameSite`, and proper scope |
| Idle timeout | Expires after inactivity window |
| Absolute timeout | Caps total session duration |
| Reauthentication | Demanded again for sensitive actions |
| Logout | Invalidate server-side session |
| Revocation | Handled on password reset, compromise, account disable |
| Propagation | Synchronized across nodes, regions, and downstream |

### Session Tests

- Pre-login session ID becomes invalid after authentication.
- Cookies never appear in URLs, logs, or analytics.
- Logout on one node causes old sessions to fail within the propagation contract.
- Expired sessions are never extended by out-of-policy background requests.
- Account recovery handles old sessions and related refresh tokens.

## 15. Account Recovery

Recovery must balance account regainability against the risk of attackers using recovery to bypass MFA.

### Proposed Flow

1. User initiates recovery from the official domain/app.
2. Public response reveals no account existence.
3. System sends challenge to registered channel when applicable.
4. User proves control per assurance policy.
5. Password or factor changes execute within a constrained scope.
6. Recovery tokens are single-use and expiring.
7. Suspect sessions, refresh tokens, and factors are revoked per policy.
8. Notifications are sent to verified channels.
9. Audits record actor, method, outcome, and timestamp.

### Helpdesk Recovery

- Support staff never ask for passwords, OTPs, recovery codes, or private keys.
- Proofing never relies solely on guessable personal data.
- MFA resets require approval and risk-based auditing.
- Break-glass uses individual identities, scope, expiry, and reviews.
- Compromised recovery channels must be remediated prior to resetting factors.

### Recovery Tests

- Wrong, expired, or consumed tokens rejected.
- No account enumeration occurs.
- Recovery never mints full sessions outside policy.
- Factor changes require appropriate proof.
- Old sessions are revoked per policy.

## 16. Authorization Boundary

Authentication verifies the principal; authorization decides what the principal may do. Both steps require separate policies and tests.

### Rules

- Roles must never come from browser inputs or arbitrary headers.
- Gateways strip client-supplied identity headers before injecting trusted context.
- Backends trust context from the gateway only over authenticated channels.
- Role mapping uses stable issuer, subject, and group identifiers.
- Tenant and resource ownership are verified server-side.
- Default deny for ungranted permissions.
- Privileged actions require step-up and appropriate approval.
- Workload principals can never impersonate user principals directly.

### Illustrative Matrix

| Principal | Resource | Action | Outcome |
|---|---|---|---|
| Customer A | Customer A's order | `orders.read` | Allow |
| Customer A | Customer B's order | `orders.read` | Deny |
| Workforce support | Support profile per policy | `customer.support.read` | Allow |
| Workforce support | Signing key | `kms.key.admin` | Deny |
| Privileged admin | Identity policy | `identity.policy.update` | Step-up + approval |
| Order workload | Inventory reservation | `inventory.hold` | Allow |
| Order workload | Payment refund | `payment.refund` | Deny |

## 17. Consolidated Threat Model

Identify attackers, targets, capabilities, and corresponding controls.

| Threat | Attack Path | Required Controls |
|---|---|---|
| Phishing | Fake page steals password/OTP | Passkeys, origin binding, domain hygiene, user education |
| Credential stuffing | Reusing leaked passwords | Rate limits, breached-password checks, MFA/risk |
| Password spraying | One password across many accounts | Detection by source and account distribution |
| MFA fatigue | Spamming pushes until approved | Context, number matching, deny/report, rate limits |
| TOTP replay | Reusing an accepted code | Single-use step policy, rate limits |
| Session theft | Stealing cookies | `HttpOnly`/`Secure`, XSS/CSRF controls, rotation, revocation |
| Token replay | Using leaked bearer tokens | Short lifetime, audience, sender constraints where fit |
| OIDC mix-up | Wrong issuer/state/redirect | `state`, `nonce`, PKCE, issuer allowlist |
| Identity linking abuse | Merging accounts by matching email | Prove both identities, issuer+subject, audit |
| Recovery abuse | Compromising email/helpdesk | Proofing, single-use tokens, approvals, notifications |
| Workload impersonation | Spoofing internal services | Workload identity, mTLS, audience/scope |
| Privilege escalation | Forging role or group claims | Verified claims, server-side mapping, default deny |
| Key compromise | Forging tokens or spoofing peers | KMS/HSM, rotation, revocation, verifier updates |
| Enumeration | Probing accounts via responses | Generic responses, timing/status consistency |
| Dependency outage | Skipping checks on IdP failures | Fail closed, bounded caches, runbooks |

### Risk Register

For each threat, record:

- Affected assets/principals.
- Likelihood and impact.
- Existing controls.
- Evidence/tests.
- Residual risk.
- Owner and due date.

Do not list “MFA enabled” as a complete control without stating factor types, coverage, recovery paths, and test verification.

## 18. End-to-End Authentication Flows

### Customer Login via Passkey or Password + MFA

~~~mermaid
flowchart TD
    A["Open official login page"] --> B{"Choose method"}
    B -->|Passkey| C["WebAuthn challenge"]
    B -->|Password| D["Verify password"]
    D --> E{"MFA required?"}
    E -->|Yes| F["MFA challenge"]
    E -->|No| G["Apply risk and account policy"]
    C --> H["Verify assertion, origin, RP ID"]
    F --> I["Verify challenge and expiry"]
    H --> G
    I --> G
    G --> J{"All required checks pass?"}
    J -->|No| K["Safe error and audit"]
    J -->|Yes| L["Rotate session and issue session"]
~~~

### Workforce OIDC

1. Portal generates `state`, `nonce`, and PKCE verifier/challenge.
2. Browser redirects to an allowlisted issuer.
3. IdP authenticates workforce and enforces MFA policy.
4. Callback verifies `state`, code, and PKCE.
5. Backend exchanges code, verifies ID token and required claims.
6. Principal is resolved via issuer + subject.
7. Roles map from verified sources.
8. New session is created and audit event emitted.

### Workload API

1. Runtime attestation establishes workload principal.
2. Workload proves client identity to authorization server.
3. Authorization server issues token with specific audience/scope.
4. Resource server verifies token and transport identity.
5. Service checks authorization and business invariants.
6. Requests carry appropriate idempotency/replay controls.

## 19. Consolidated Decision Matrix

Complete this table with owner-approved decisions. The example column serves only as an exercise baseline.

| Topic | Illustrative Baseline | Team Decision | Evidence |
|---|---|---|---|
| Customer primary auth | Passkey or password | Fill in | Registration/login tests |
| Customer step-up | By action/risk | Fill in | Step-up tests |
| Workforce auth | OIDC with enterprise IdP | Fill in | OIDC integration tests |
| Privileged MFA | Phishing-resistant | Fill in | MFA policy/tests |
| Password storage | Dedicated password hash | Fill in | Config review |
| Session | Server-side, rotated, bounded timeouts | Fill in | Session lifecycle tests |
| Access token | Short-lived, audience/scope-bound | Fill in | Token validation tests |
| Refresh token | Rotation/reuse detection | Fill in | Refresh tests |
| Workload auth | Unique identity + token, mTLS where needed | Fill in | Service integration tests |
| Identity linking | Issuer + subject, proof on both sides | Fill in | Negative linking tests |
| Recovery | Single-use proof, limited scope, notifications | Fill in | Recovery tests |
| Logging | No raw secrets, controlled auditing | Fill in | Secret scan/privacy review |
| Revocation | Verified propagation | Fill in | Multi-node tests |

Never leave the decision column blank when submitting for sign-off. If a topic is out of scope, document rationale, dependencies, and who accepts the residual risk.

## 20. End-to-End Test Plan

Tests must cover valid behavior, failures, time boundaries, replay, concurrency, and dependencies.

| ID | Scenario | Expected Result |
|---|---|---|
| E2E-01 | Customer logs in with valid passkey | Right principal, fresh session |
| E2E-02 | Valid password, MFA pending | No full session |
| E2E-03 | Wrong password/non-existent account | Non-enumerating public response |
| E2E-04 | Wrong/expired/replayed TOTP | Challenge rejected per policy |
| E2E-05 | Push MFA denied | Login does not finish |
| E2E-06 | Wrong WebAuthn origin/RP ID | Assertion rejected |
| E2E-07 | Wrong OIDC state/nonce/PKCE | Callback creates no session |
| E2E-08 | ID token wrong issuer/audience/signature | Token rejected |
| E2E-09 | Expired or pre-`nbf` token | Resource server rejects |
| E2E-10 | Token for another API audience | Resource server rejects |
| E2E-11 | Session logout/revocation | Old session rejected across all nodes |
| E2E-12 | Consumed recovery token | Request rejected |
| E2E-13 | Identity linking via matching email only | Linking denied |
| E2E-14 | Customer accesses another tenant's order | Authorization denied |
| E2E-15 | Workload calls API out of scope | Authorization denied |
| E2E-16 | Revoked API key/certificate | Old credential rejected |
| E2E-17 | IdP or KMS unavailable | Fail-safe, no auth bypass |
| E2E-18 | Clock skew exceeds tolerance | Token/certificate handled per policy |
| E2E-19 | Multiple requests share nonce | Single-use enforced atomically |
| E2E-20 | Credential appears in logs/traces | Secret scan detects and fails test |

### Test Pyramid

- Unit: policies, claim validation helpers, state transitions.
- Component: authentication service with test dependencies.
- Contract: APIs, OIDC profiles, token responses, and error schemas.
- Integration: IdP, session store, directory, KMS, and MFA adapters.
- End-to-end: browser, APIs, federation, recovery, and logout.
- Security tests: enumeration, replay, spoofing, abuse, and boundary bypasses.

Mocks suit simulating dependency faults, yet never replace integration tests for signatures, WebAuthn, OIDC callbacks, mTLS, or revocation propagation.

## 21. Test Data and Environments

- Use dedicated test tenants, test IdPs, and test principals.
- Never copy production passwords, TOTP seeds, private keys, or tokens.
- Use fake clocks/test harnesses for expiry and clock skew.
- Isolate test identities so parallel tests do not overwrite each other's state.
- Inject test secrets from secret managers/CI protected variables.
- Never print `Authorization` headers, cookies, or sensitive request bodies to consoles.
- Clean up sessions, tokens, recovery challenges, and credentials post-test.
- Keep test artifacts free of unnecessary PII/secrets.
- Record build, config version, environment, and test data version in reports.

## 22. Monitoring and Privacy

Metrics must clearly define attempts, challenges, and terminal outcomes. Do not count every HTTP retry as a new login if it represents the same operation.

### Required Metrics

- Login attempts, completions, successes/failures, and abandonments.
- Failure reason groups: credential, challenge, policy, rate limit, dependency.
- Login processing latency and MFA challenge duration.
- Token issuance/validation failures by reason group.
- Session creations/revocations/expirations.
- OIDC callback and JWKS refresh failures.
- Workload principal/audience/scope denials.
- Recovery requests and factor replacements.
- Rate-limit, credential stuffing, and MFA fatigue signals.

### Privacy

- Never log passwords, OTPs, recovery codes, raw tokens, cookies, or private keys.
- Metric labels use bounded sets like method, outcome, region, and dependency.
- Never use email, username, full IP, token ID, or request ID as labels.
- Audits use pseudonymous principal references where needed.
- Log access is restricted, audited, and subject to retention.
- Never place authentication secrets in analytics/trace baggage.

## 23. Incident Response and Containment

The dossier must specify actions when credentials or trust infrastructure are compromised.

### Account Takeover

- Restrict/suspend principal per incident policy.
- Revoke all related sessions and refresh tokens.
- Inspect newly added passkeys/factors/recovery methods.
- Revoke OAuth grants and downstream sessions if needed.
- Secure recovery email/phone.
- Verify old credentials are rejected on every node.

### Workload Credential Compromise

- Isolate workload.
- Revoke identity, certificate, token, or key.
- Inspect downstream requests and exercised permissions.
- Issue new credentials via verified trust paths.
- Redeploy workload from clean images/configs.

### IdP/Signing Key Compromise

- Secure admin planes and break-glass channels.
- Stop using compromised signing keys.
- Update verifiers, gateways, JWKS caches, and federation partners.
- Evaluate tokens issued during the compromise window.
- Revoke sessions/grants and verify propagation.

### Evidence

Preserve authentication audits, factor changes, needed token metadata, IdP admin events, KMS/HSM audits, gateway/workload logs, and timelines. Never put raw credentials inside incident tickets.

## 24. Rollout and Migration

Authentication changes require phased rollouts to cut outage risk and avoid leaving uncontrolled legacy paths.

1. Inventory flows, clients, credentials, dependencies, and owners.
2. Finalize policies and threat models.
3. Deploy in test/staging with dedicated identities.
4. Run contract, integration, negative, and end-to-end tests.
5. Shadow/observe where suitable to catch incompatible clients.
6. Enforce by user/service/region cohorts.
7. Monitor login success, dependencies, denials, latency, and abuse.
8. Maintain rollback plans that never weaken trust boundaries.
9. Revoke old credentials after all consumers finish migrating.
10. Update runbooks, support content, and evidence.

Never maintain shared secrets or legacy flows indefinitely just to avoid client updates. Every exception needs an owner, scope, compensating controls, and expiry.

## 25. Evidence Package and Sign-Off

The final dossier must contain:

- Scope, owners, builds, and environments.
- Identity/credential inventory.
- Architecture and trust boundary diagrams.
- Authentication flow diagrams.
- Policy matrices for principals, factors, tokens, sessions, and recovery.
- Threat model and risk register.
- Test plans, test reports, and evidence references.
- Monitoring dashboards, alert owners, and runbooks.
- Privacy/logging/retention decisions.
- Incident containment and recovery plans.
- Findings, residual risks, and exceptions.
- Decision: approve, conditional approval, or no-go.

### Decisions

| Status | Conditions |
|---|---|
| Approve | Mandatory controls pass, sufficient evidence, residual risk within threshold |
| Conditional approval | Specific conditions, owner, deadline, compensating controls, and release gate |
| No-go | Unacceptable findings or missing critical evidence |
| Deferred | Insufficient information to decide |

Do not treat sign-off as a guarantee of zero vulnerabilities. Decisions apply only to the recorded scope, build, configuration, and point in time.

## 26. Sample Authentication Dossier

Illustrative YAML showing dossier structure. Replace values with actual decisions and store within organizational governance systems.

~~~yaml
profile:
  name: shopsphere-authentication
  version: 1.0
  environment: production
  owner: identity-platform
principals:
  - type: customer
    identifier: internal-customer-id
    methods: [passkey, password]
  - type: workforce
    identifier: issuer-and-subject
    methods: [oidc, phishing-resistant-mfa]
  - type: workload
    identifier: attested-workload-principal
    methods: [workload-identity, short-lived-token, mtls]
session:
  browser: server-side
  rotate_after_login: true
  idle_timeout: defined-by-risk-policy
  absolute_timeout: defined-by-risk-policy
token:
  issuer: approved-identity-provider
  audience: explicit-per-resource
  lifetime: short-lived
  refresh_rotation: enabled
recovery:
  one_time_token: true
  public_response: generic
  revoke_related_sessions: true
controls:
  phishing_resistant_for_privileged: required
  default_deny: true
  secrets_in_logs: prohibited
  revocation_propagation_test: required
approval:
  status: pending
  risk_owner: assigned-approver
  evidence_reference: review-package-id
~~~

Values like timeouts, lifetimes, and methods must be derived from threat models, protocol profiles, and operational capability; never use placeholders in production.

## 27. Dossier Completion Exercise

Execute step by step and record each decision in your team's dossier:

### Step 1 — Inventory

- List principals, identifiers, credentials, factors, and dependencies.
- Record owners, sources of truth, expiries, rotations, and revocations.
- Identify which accounts hold privileged access.

### Step 2 — Architecture

- Draw browsers, gateways, applications, IdPs, session stores, token issuers, and resource servers.
- Mark trust boundaries and credential paths.
- Represent workload identity and federation separately.

### Step 3 — Flows

- Draw customer login, workforce OIDC, passkey enrollment, step-up, workload tokens, and recovery.
- Record state transition conditions and session/token creation points.
- Explicitly mark failure paths and retries.

### Step 4 — Policy

- Select authentication methods per principal/action.
- Specify MFA/step-up, token audience/scope, session timeouts, and recovery proof.
- Document authorization boundaries and default deny.

### Step 5 — Threat Model

- Pick at least ten relevant threats.
- Document attack paths, impact, controls, tests, and residual risk.
- Identify which threats require phishing-resistant authentication.

### Step 6 — Testing

- Write at least two positive and two negative tests per primary flow.
- Add boundary tests for expiry, replay, rotation, and revocation.
- Test multi-node, dependency outages, and privacy.

### Step 7 — Operations

- Build dashboards and alerts.
- Write runbooks for account takeover, workload compromise, and IdP/key compromise.
- Define owners, escalation, and break-glass.

### Step 8 — Sign-Off

- Gather evidence.
- Classify findings.
- Record residual risks and approvers.
- Issue approve, conditional approval, or no-go.

## 28. Evaluation Rubric

| Criterion | Max Points | High-Score Conditions |
|---|---:|---|
| Identity/credential inventory | 10 | Clear principals and lifecycles, owners defined |
| Trust boundaries/architecture | 10 | Unambiguous flows and trust assumptions |
| Authentication methods/policy | 10 | Aligned with assurance, phishing, and risk |
| Token/session/federation | 15 | Accurate audience, scope, expiry, `state`, `nonce`, and revocation |
| Linking/recovery | 10 | Not email-only, recovery does not bypass |
| Authorization boundary | 10 | Least privilege, tenant/resource checks, default deny |
| Threat model | 10 | Concrete attack paths, controls, and residual risks |
| Test evidence | 10 | Sufficient positive/negative/boundary/integration coverage |
| Monitoring/incident/privacy | 10 | Metrics, runbooks, containment, and data controls present |
| Sign-off/traceability | 5 | Clear owners, evidence, findings, and decisions |
| **Total** | **100** | |

Minimum bar: fails automatically if any issuer/signature verification bypass exists, sessions cannot be revoked, recovery allows uncontrolled takeover, or production secrets appear in tests/evidence.

## 29. Final Checklist

- [ ] Scope, owners, environments, and dependencies documented.
- [ ] Stable principals and identifiers; human and workload identities separated.
- [ ] Credential inventory includes issuance, storage, expiry, rotation, and revocation.
- [ ] Password verifiers, rate limits, and enumeration controls verified.
- [ ] MFA/step-up bound to principal, session, and action.
- [ ] Passkeys/WebAuthn verify challenge, origin, RP ID, and signature.
- [ ] Certificates/mTLS have trust chains, identity mapping, and revocation.
- [ ] OIDC checks `state`, `nonce`, PKCE, issuer, audience, and redirect URI.
- [ ] Identity linking relies on issuer + subject and proper proof.
- [ ] Tokens enforce audience, scope, lifetime, and full validation.
- [ ] Sessions rotate, time out, log out, and revoke properly.
- [ ] Recovery tokens are single-use, expiring, with proper notifications.
- [ ] Authorization checks tenants, resources, and business invariants.
- [ ] Replay, clock skew, concurrency, and retries tested.
- [ ] Logs, metrics, traces, and error messages leak no secrets.
- [ ] Dashboards, alerts, incident containment, and recovery have owners.
- [ ] Test data isolated, test secrets managed and cleaned up.
- [ ] Evidence maps to exact builds/configurations.
- [ ] Findings, residual risks, and exceptions have owners/deadlines.
- [ ] Sign-off carries authority, scope, and re-review triggers.

## Key Takeaways

A complete authentication dossier connects identity, credentials, factors, tokens, sessions, federation, identity linking, recovery, authorization, and operations. Every flow must establish principals, trust sources, state, audience/scope, lifetimes, failure paths, and revocation mechanisms.

Use threat models to select controls, tests to prove behavior, monitoring to detect drift, and incident response to bound damage. Sign off only when evidence matches the exact version, residual risks have owners, and every critical access path has a clear means to verify, revoke, and recover.
