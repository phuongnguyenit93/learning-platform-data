# Flow review — Reviewing authentication flows

## Learning Objectives

A system can use strong passwords, MFA, passkeys, certificates, and modern tokens yet still have vulnerabilities if the steps are wired together incorrectly. For example, an application verifies an ID token signature without checking `nonce`; a gateway validates an access token but the backend does not enforce tenant isolation; logout deletes the browser cookie while the server-side session remains active; or recovery allows changing an email and immediately registering a new authenticator without re-verifying identity.

**Flow review** is the systematic inspection of an authentication journey and the trust transitions across users, clients, authenticators, identity providers, authorization servers, resource servers, and session stores. The review evaluates goals, data, state, security decisions, failure branches, granted privileges, and revocation capabilities across the entire lifecycle. A single valid step does not prove the entire flow is secure; steps must connect with the proper context and preserve security invariants end to end.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, learners study credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Flow review ties these topics together by treating them as a system with trust boundaries, state, and data paths. The goal is to catch design flaws before implementation or before modifying a live flow.

After this lesson, you can:

- Define the scope, actors, assets, trust boundaries, and components of an authentication flow.
- Model primary flows, error branches, retries, timeouts, cancellations, and recovery.
- Write security invariants that every path must preserve.
- Apply threat modeling and abuse-case analysis to login, MFA, federation, sessions, and recovery.
- Verify the semantics of password, WebAuthn/passkey, OAuth/OIDC, SAML, and certificate authentication.
- Evaluate token validation, audience, scopes, session lifecycles, and authorization boundaries.
- Review rate limiting, anti-enumeration, replay protection, auditing, and privacy.
- Design test cases covering state transitions, negative paths, concurrency, and failure injection.
- Classify findings by impact, likelihood, exploitability, and blast radius.
- Write a review report with evidence, concrete recommendations, and closure criteria.

## 1. What is a flow review?

An authentication flow is the set of steps and decisions a system executes to establish, elevate, maintain, or terminate an authenticated state. A flow can begin when a user enters a password, uses a passkey, redirects to an IdP, presents a certificate, or initiates account recovery. It typically concludes when the system issues a session/token, rejects the request, or demands another verification step.

Flow review is not limited to reading the login endpoint code. Reviewers must trace data and state across components:

- Client: browser, mobile app, desktop app, or workload.
- Authenticator: password, passkey, security key, TOTP, push, or certificate.
- Authentication service: verifies credentials, risk, challenges, and assurance.
- Identity Provider (IdP): external authentication and assertion issuance.
- Authorization Server: issues tokens, refresh tokens, scopes, and audiences.
- Session store: maintains login state and revocation capability.
- API gateway/resource server: verifies tokens and enforces authorization.
- Recovery service: verifies recovery requests and replaces credentials.
- Notification, audit, telemetry, and fraud/risk services.

### How Flow Review Differs from Standard Code Review

Standard code review typically focuses on changes within a set of files or a module. Flow review starts from behavior and security invariants, then traces across multiple components and configurations. It may require inspecting code, sequence diagrams, protocol configurations, identity provider settings, database states, cookie attributes, token claims, deployment topologies, logs, and tests.

An endpoint may be written correctly yet called from an unsafe flow. For instance, a passkey enrollment endpoint checks for a valid session, while a recovery flow just created a low-assurance session and immediately allows enrolling a new passkey. The vulnerability lies in the composition of the two flows and the assurance policy, not solely in the enrollment endpoint.

### Expected Outputs

A quality flow review should produce:

1. A model of the current flow and trust boundaries.
2. A list of assets, actors, and threat scenarios.
3. Security invariants and verification checkpoints.
4. Findings with evidence and priority levels.
5. Reproducible or verifiable test cases.
6. Proposed remediations and verification criteria for closure.
7. Assumptions or areas that could not be verified.

A review does not automatically prove a system is completely secure. Conclusions apply strictly to the scope of architecture, code, configuration, environment, and evidence inspected.

## 2. Defining Review Scope

Before starting, clearly write down the review questions to answer. A vague scope risks missing a related flow or causing the reviewer to inspect aimlessly without clear conclusions.

### Common Flow Types

| Flow | Starting Point | Ending Point to Verify |
| --- | --- | --- |
| Primary login | User chooses authentication method | Session/token issued or request rejected |
| MFA/step-up | Policy requires an additional factor | Assurance elevated or challenge failed |
| Passkey registration | User starts authenticator enrollment | Credential bound to the right account or rejected |
| Passkey authentication | RP generates a challenge | Assertion verified and session created |
| Federation/SSO | Client redirects to IdP | Assertion/token verified and local session established |
| Certificate authentication | Client presents certificate | Chain, identity, and proof-of-possession verified |
| Token refresh | Client sends refresh token | New token issued or family revoked |
| Session renewal | Session approaches expiration | Session renewed per policy or terminated |
| Logout | User or admin requests session termination | Session/token/grant invalidated within committed scope |
| Account recovery | User loses all access methods | Identity verified and new credential registered |
| Account linking | User links another IdP/account | Identity link created for the right subject after verification |
| Credential change | User changes password/MFA/passkey | New credential works and old credential handled properly |
| Admin-assisted recovery | Support/admin initiates assistance | Approvals, evidence, and audits are complete |

### Defining Boundaries

Explicitly state which components are in scope and which are treated as dependencies. For instance, when reviewing OIDC login for a mobile app, you may deeply review the app, redirect URIs, PKCE, state/nonce handling, token validation, and local sessions; the external IdP is treated as a dependency, yet trust configuration, issuer, and key discovery must still be checked.

Do not skip an external component just because the team does not own it. Document assumptions, available evidence, SLAs/contracts, and what cannot be verified.

### Scoping Questions

- Does the flow serve users, administrators, services, or workloads?
- How many clients and client versions exist?
- Which issuers/IdPs are trusted?
- To which audiences are tokens sent?
- Does the flow modify credentials, recovery channels, or privileges?
- Is there multi-tenancy or delegated access?
- Which actions are high-impact?
- Are offline mode, retries, multiple tabs, or multi-region supported?
- Does the review cover code, configuration, deployment, or design only?
- What are the review completion criteria?

## 3. Actors, Assets, and Trust Boundaries

A flow must be modeled around actors and assets before searching for vulnerabilities. Without knowing who is authorized to send which data, reviewers struggle to spot trust confusion.

### Actors

Common actors:

- End user.
- Administrator or support agent.
- Browser/mobile/desktop client.
- Authenticator or security device.
- Authentication service.
- Authorization server and IdP.
- Resource server/API.
- Device management or attestation service.
- Email/SMS/push provider.
- External attacker.
- Malware/extension with device privileges.
- Other services/workloads in the system.

Do not collapse users, clients, and services into a single principal. In delegated flows, distinguish the subject (represented user) from the actor/client/service making the request.

### Assets

- Password verifiers, passkey public keys, and credential metadata.
- Private keys, certificates, TOTP seeds, and recovery codes.
- Access tokens, refresh tokens, ID tokens, and session identifiers.
- Account identities, linked identities, and recovery channels.
- Session state, authentication context, and assurance level.
- Authorization grants, roles, scopes, permissions, and tenant memberships.
- Personal, financial, and business data.
- Audit logs, security events, signing keys, and trust configurations.

### Trust Boundaries

A trust boundary is where data, identity, or privilege crosses from one trust domain to another. Examples:

- Browser to backend.
- Mobile app to OS keystore.
- Client to authorization server.
- IdP to relying party.
- API gateway to resource server.
- User session to admin operation.
- Recovery service to credential enrollment.
- One tenant to another tenant.
- Workload identity to another service.

Every boundary crossing must specify which data is verified, by what mechanism, and which source has authority to assert that data.

### Data Flow and Boundary Diagram

```mermaid
flowchart LR
    U[User] --> C[Browser or Mobile Client]
    C -->|Credential or protocol request| A[Authentication Service]
    A --> V[Credential Verifier]
    A <-->|Challenge / assertion| M[MFA or Authenticator]
    C <-->|Redirect / response| I[External IdP]
    A --> T[Token and Session Service]
    T --> R[Resource Server]
    R --> D[(Protected Data)]
    A --> E[Audit and Security Events]
    I --> E
    R --> E
```

This diagram is only a skeleton. For each arrow, record protocol, transport protection, data classification, peer authentication, replay defense, and error behavior. In particular, never treat an HTTPS connection as proof that the identity inside the payload or the caller's permissions are valid.

## 4. Modeling the Flow Before Reading Code

Reviewers should construct the actual flow model from documentation, code, configurations, and observation. Do not start by guessing the intended flow and only looking for code that matches it.

### Sequence Diagrams

Document steps chronologically by actor. Each message should show:

- Who sends and who receives.
- Data or assertion transmitted.
- Protocol and endpoint.
- Preconditions before sending.
- Verification decision.
- State created or modified.
- Behavior upon failure.

Example password + MFA flow:

```mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant A as Auth Service
    participant P as Password Verifier
    participant M as MFA Provider
    participant S as Session Store
    U->>C: Submit credentials
    C->>A: Login request
    A->>P: Verify password
    P-->>A: Valid
    A->>M: Issue challenge
    M-->>C: Challenge prompt
    U->>M: Approve / enter factor
    M-->>A: Verified result
    A->>A: Check policy and assurance
    A->>S: Create new session
    S-->>A: Session active
    A-->>C: Session established
```

After diagramming, add branches for invalid password, rate limit, MFA denied, timeout, replay, provider unavailable, user cancellation, duplicate callback, session store failure, and suspended account. A flow showing only the happy path is insufficient for a review.

### State Machines

For every stateful object with a lifecycle, define states and transitions. Example authentication transaction:

| State | Meaning | Valid Transitions |
| --- | --- | --- |
| `CREATED` | Transaction just created | `PRIMARY_PENDING`, `CANCELLED`, `EXPIRED` |
| `PRIMARY_PENDING` | Verifying first factor | `PRIMARY_VERIFIED`, `FAILED`, `EXPIRED` |
| `PRIMARY_VERIFIED` | First factor valid | `MFA_PENDING`, `READY_TO_ISSUE`, `DENIED` |
| `MFA_PENDING` | Waiting for additional factor | `MFA_VERIFIED`, `MFA_DENIED`, `EXPIRED` |
| `MFA_VERIFIED` | MFA valid in this transaction | `READY_TO_ISSUE`, `DENIED` |
| `READY_TO_ISSUE` | Policy satisfied | `COMPLETED`, `FAILED` |
| `COMPLETED` | Session/token created successfully | Terminal |
| `FAILED` | Transaction failed | Terminal |
| `DENIED` | Policy denied | Terminal |
| `CANCELLED` | User cancelled | Terminal |
| `EXPIRED` | Timed out | Terminal |

Never allow transitions from `FAILED`, `DENIED`, `CANCELLED`, or `EXPIRED` back to `READY_TO_ISSUE` by replaying an old callback. To retry, create a new transaction with a fresh challenge and fresh context.

### Preconditions and Postconditions

Each transition should record:

- Preconditions: conditions required before execution.
- Operation: system action.
- Postconditions: state after success.
- Failure behavior: outcome when a dependency or check fails.
- Side effects: session, token, credential, notification, audit, and rate-limit state.

For example, transitioning to `MFA_VERIFIED` is valid only if the challenge belongs to the right transaction, subject, client, audience, and action, is unexpired, and has not been consumed. The postcondition records the factor for the current transaction; it does not create a session on its own if policy requirements are not yet satisfied.

## 5. Security Invariants to Verify

A security invariant is a condition that must always hold true, regardless of which branch the user takes or the order in which requests arrive. This is the core of flow review.

### Identity and Transaction Invariants

- Every authentication transaction has an unpredictable ID and clear scope.
- Assertions/responses must bind to the exact pending transaction.
- Subjects are resolved from verified sources, never taken directly from client input.
- A challenge or one-time proof is accepted under strict single-use semantics.
- Stale callbacks, wrong issuers, wrong audiences, or wrong clients are rejected.
- A new session is created only after all mandatory authentication conditions are satisfied.

### Credential Invariants

- Secrets never appear in logs, URLs, telemetry, or error messages.
- Private keys are used strictly for their intended purpose and never exported outside policy.
- New credentials are not activated before enrollment is verified.
- Revoked credentials cannot revert to `ACTIVE`.
- Authenticator changes require assurance commensurate with risk.
- Recovery must not bypass checks merely because the user lost credentials.

### Session and Token Invariants

- Session IDs rotate after login and privilege elevation.
- Tokens are verified for issuer, audience, signature/profile, and expiration.
- Scopes/permissions are checked independently from authentication.
- Logout/revocation takes effect within the committed propagation SLA.
- Refresh-token reuse is detected and handled per family policy.
- Revoked sessions cannot be resurrected by replaying old callbacks or tokens.

### Authorization and Tenant Invariants

- Every request is checked for audience and required permissions.
- Resource ownership within the tenant is verified.
- Clients cannot self-assert roles, subjects, assurance, or tenants to escalate privileges.
- Intermediary services do not use their own privileges to exceed the caller's authorization.
- Deny rules and account suspensions are enforced consistently.
- Missing context or policy dependency failures never default to allow.

### Audit and Privacy Invariants

- Sensitive actions include actor, target, outcome, timestamp, and reason.
- Audits never contain passwords, OTPs, bearer tokens, private keys, or raw assertions.
- Investigable steps are linked via non-sensitive correlation references.
- Credential and recovery method changes produce traceable events.
- Logs/metrics do not leak PII or create unbounded cardinality.

## 6. Threat Modeling for Authentication Flows

Threat modeling helps reviewers uncover how an attacker can subvert a flow's goals. You do not need a single rigid framework, but you need a consistent method and explicit assumptions.

### STRIDE Applied to Flows

| Category | Review Question | Example |
| --- | --- | --- |
| Spoofing | How can an attacker impersonate a user/client/IdP? | Forged token, spoofed callback, session theft |
| Tampering | Can requests, claims, state, or resource context be altered? | Changing tenant ID, modifying redirect parameters |
| Repudiation | Is evidence missing for who performed an action? | Admin resets MFA with no audit log |
| Information disclosure | Where can secrets or PII leak? | Tokens in logs, OTPs in telemetry |
| Denial of service | Can challenges be exhausted or accounts locked? | Login floods, MFA prompt floods |
| Elevation of privilege | Can assurance or privileges be escalated invalidly? | Recovery session enrolling an admin passkey |

### Abuse Cases

Structure scenarios by asking:

- What capabilities does the attacker have?
- Which asset or decision is targeted?
- From what state does the attacker start?
- What are the attack steps and success conditions?
- Which controls currently block each step?
- If controls fail, what is the impact and blast radius?
- What evidence enables detection?
- Which tests verify the controls?

Example: An attacker obtains an old OIDC callback. If the client checks only the ID token signature and expiry without validating `nonce`/state transaction binding, the token might be attached to a different login transaction. The abuse case must test callback replay, transaction binding, and single-use consumption.

### Attacker Capabilities

Do not consider only unprivileged Internet attackers. Flow reviews should consider:

- An attacker holding a leaked password.
- An attacker holding a session cookie or refresh token.
- An attacker controlling a browser extension or device process.
- An attacker with a regular account attempting to escalate to admin.
- An attacker with privileges in one tenant attempting to access another tenant.
- An insider or support agent with recovery privileges.
- A compromised internal service.
- A compromised IdP or signing key.
- An attacker sending concurrent requests, retries, or replays.

Explicitly document which threats are out of scope and why.

## 7. Reviewing the First Factor: Passwords and Credentials

### Password Verification

Check:

- Passwords are sent over TLS to the proper endpoint.
- Passwords or password hashes are never written to logs/traces.
- Server uses a dedicated password hashing function with unique salts and proper cost.
- Comparison/verification uses standard libraries, not custom crypto.
- Protections exist against password spraying and credential stuffing.
- Error responses do not disclose account existence.
- Password resets/changes require reauthentication or appropriate recovery proof.
- Password compromise can trigger session/token revocation per policy.
- Password reset tokens have sufficient entropy, expiry, single-use semantics, and binding to the right account/action.

### Credential Lifecycle

Review issuance, enrollment, storage, usage, rotation, revocation, and destruction. Credentials must have clear owners, purposes, scopes, and statuses. Credentials shared across services increase blast radius; credentials shipped in public mobile/browser clients must not be treated as long-term secrets.

### Credential Changes

For password changes, adding passkeys, or MFA resets, check:

- The requester is authenticated with sufficiently strong assurance.
- Session age or step-up is checked when needed.
- Notifications are sent to verified channels.
- Old credentials are revoked across the appropriate scope.
- Other sessions are retained or terminated per policy.
- Cooling-off periods or approvals apply to high-risk changes.
- Actor, method, reason, and outcome are audited.

## 8. Reviewing MFA and Step-Up

MFA flows must distinguish challenge issuance, delivery, user interaction, and verification. A sent push notification does not mean the user approved it; a valid OTP does not prove transaction approval if the code is not bound to the action.

### Factor-Specific Checks

| Factor | Items to Review |
| --- | --- |
| TOTP | Seed storage, enrollment proof, time window, reuse prevention, clock drift |
| HOTP | Atomic counter updates, resynchronization window, duplicate/replay handling |
| Push | Transaction binding, number matching/context, prompt rate, deny/timeout |
| SMS/voice | SIM swap risk, delivery provider, fallback policy, rate limits |
| Security key | Challenge, origin/RP ID, user presence/verification, signature |
| Passkey | WebAuthn challenge, origin, RP ID hash, credential ownership, UV policy |
| Certificate | Chain, EKU, SAN, validity, revocation, proof-of-possession |

### Step-Up

Step-up is required when an action demands higher assurance than the current session provides. Reviewers must verify:

- Policy defines which actions require step-up.
- Challenges bind to the right principal, session, action, resource, and transaction digest.
- Post-step-up assurance is recorded in a trusted context.
- Step-up cannot be reused for a different action.
- Authentication age/freshness is checked.
- Sessions or tokens are updated in a way that cannot cause privilege escalation.
- If the challenge expires or is cancelled, the action is not executed.

### MFA Fatigue

Verify prompt limits, cooldowns, risk-based suppression, user denials, notifications, and the ability to report unsolicited prompts. Do not treat a single approval as sufficient evidence when users are pressured by an attacker or when the challenge hides context.

## 9. Reviewing Passkeys and WebAuthn

Passkey flows consist of a registration ceremony and an authentication ceremony. Reviewers must check both client data and authenticator data per WebAuthn, not just signature verification.

### Registration Ceremony

- RP generates a random challenge with expiry and single-use semantics.
- Challenge is bound to the account/session and registration operation.
- Client checks expected origin.
- RP checks client data type, challenge, origin, and cross-origin policy.
- RP checks RP ID hash, attestation policy if used, and credential public key.
- User verification requirements are enforced properly.
- Credential ID cannot be attached to another account outside policy.
- Credentials are stored with metadata and revocation status.
- Users are notified when a new credential is registered.

### Authentication Ceremony

- A fresh challenge is generated for each ceremony.
- Challenge binds to the transaction and is consumed atomically.
- RP checks type, challenge, origin, RP ID hash, and signature.
- Check user presence/user verification per policy.
- Verify the credential belongs to the right account, or handle discoverable credentials safely.
- Check that the credential has not been revoked.
- Handle signature counters per standard semantics; do not assume all authenticators increment counters identically.
- Session is created only after all checks pass.

### Cross-Origin and Phishing Resistance

Passkeys resist phishing through origin/RP ID binding. This works only when the RP strictly validates origin, RP ID hash, and client data. Never waive origin mismatches for “compatibility.” Also review subdomains, app associations, and embedded webview policies.

## 10. Reviewing OAuth 2.0 and OpenID Connect

Federation and token flows involve many easily confused parameters. Reviews must verify parameter semantics and request/response binding.

### Authorization Request

- Authorization Code Flow is used per current profiles.
- Public clients use PKCE; the verifier has high entropy and stays secret during the transaction.
- Random `state` binds to the browser/app transaction and is consumed once.
- OIDC `nonce` binds to the authentication request and matches in the ID token.
- Redirect URIs are registered with exact matches, avoiding broad wildcards.
- Issuers are determined from trusted configuration; defend against authorization server mix-up.
- Clients do not put secrets or sensitive data in URLs.
- Requests use response modes/parameters matching supported profiles.

### Token Response and Validation

- Authorization code is exchanged once and matches redirect/client/PKCE context.
- ID token verifies signature, issuer, audience, expiry, and `nonce`.
- If `azp` or multiple audiences are present, enforce the corresponding profile rules.
- Access tokens are used only for the intended resource server/audience.
- Token types/profiles are not confused between ID tokens and access tokens.
- Scopes come from granted scopes in the token, not requested scopes from the UI.
- Opaque tokens are introspected against trusted configurations.
- JWKS/issuer metadata are fetched from trusted sources with proper key rotation handling.

### Refresh Tokens

- Refresh tokens are stored in secure storage.
- Rotation and reuse detection are implemented per provider semantics.
- Legitimate concurrent refreshes are handled intentionally.
- Reuse can trigger family revocation and security events.
- Token families bind to the right subject, client, and device/session.
- Logout/revocation does more than clear tokens on the client.

### Token Substitution and Audience Confusion

Verify whether a token can be replayed against another API. A validly signed token with the wrong audience must be rejected. Never accept an ID token as a bearer token for API calls merely because it is a JWT.

## 11. Reviewing SAML and Other Federations

If a flow uses SAML, reviewers must verify assertion and response checks:

- Signatures are verified with trust anchors/configured metadata.
- The exact signed node is selected; prevent signature wrapping and unsafe XML processing.
- Issuer and audience restrictions match.
- Recipient, destination, and ACS URL match.
- `InResponseTo` matches the pending request.
- `NotBefore`/`NotOnOrAfter` are validated with bounded clock skew.
- Assertion ID and response ID have replay protection.
- Subject confirmation method and recipient match the profile.
- `RelayState` is protected, constrained, and bound to the request.
- Assertions are used once per transaction semantics.
- Metadata/key rollovers follow a documented and audited process.

Never verify a signature on one XML element and trust unverified fields elsewhere in the document. Parsers, canonicalization, reference URIs, and signed elements must be handled by a vetted SAML library.

## 12. Reviewing Certificates and Mutual TLS

Certificate authentication relies on chain validation and proof-of-possession of the private key. A temporally valid certificate does not automatically mean the identity and purpose match.

### Certificate Validation

- Chain leads to a configured trust anchor.
- Certificate is within its validity period.
- Signature algorithm/key strength meet policy.
- SAN/subject matches the expected identity.
- EKU/key usage fit client/server authentication.
- Name constraints, policy constraints, and path length are enforced.
- Revocation status is checked per policy and OCSP/CRL capability.
- Certificate-to-account/workload mappings are unique and have owners.
- Renewals/rotations do not create windows of improper trust.

### Mutual TLS

- Client certificates are verified at the proper TLS termination point.
- Identity is forwarded to backends over trusted channels.
- Backends do not trust identity headers arriving from the Internet.
- Certificate subjects/SANs map via allowlists or registries.
- Certificate revocation propagates to all verifiers.
- Private keys are protected by hardware-backed storage where appropriate.
- Sessions/tokens derived from mTLS still require audience, scope, and authorization checks.

mTLS authenticates the transport peer. It does not by itself prove an end user is authorized to perform every action through that service.

## 13. Reviewing the Session Lifecycle

Session reviews must cover creation, rotation, renewal, idle expiry, absolute expiry, revocation, and logout.

### Session Creation

- Session IDs are sufficiently random and contain no identifying data.
- A fresh ID is issued after authentication; pre-auth session IDs are never retained.
- Sessions bind to principal, client, authentication method, assurance, and timestamp.
- Cookies have appropriate `Secure`, `HttpOnly`, `SameSite`, and `Domain`/`Path` flags.
- Sessions are never placed in URLs or logs.
- Session stores enforce TTLs and explicit states.

### Session Use

- Every request verifies that the session/token remains active per policy.
- Sensitive actions check assurance and authentication freshness.
- CSRF protection applies to cookie-based sessions.
- XSS prevention and CSP are appropriate.
- Authorization validates resource, tenant, owner, and scope.
- Sessions are not shared outside their intended trust boundaries.
- Concurrent sessions and device management follow policy.

### Renewal, Logout, and Revocation

- Session IDs rotate on privilege elevation or reauthentication.
- Idle timeouts and absolute timeouts have clear semantics.
- Local and server logout are distinguished.
- Global logout includes session epoch/security stamp mechanisms if needed.
- Revocation propagation across all regions/verifiers is measured.
- Refresh-token families are revoked per policy.
- Self-contained JWTs are handled via expiry, introspection, denylists, or session versions; do not assume revoking a refresh token makes active JWTs disappear.
- SSO logout handles local RP sessions and IdP sessions per scope.

## 14. Reviewing Account Recovery and Identity Linking

Recovery is a high-risk authentication flow because it restores access when primary credentials are unavailable. Reviews must treat recovery as an alternative login path with its own threat model.

### Recovery Flow

- Requests do not reveal whether an account exists.
- Evidence is collected commensurate with required assurance.
- Recovery channels are not trusted if the channel itself shows signs of compromise.
- Challenges have expiry, single-use semantics, and binding to account/action.
- Approvals separate requesters and reviewers when risk warrants.
- Recovery method changes trigger notifications and audit logs.
- Cooling-off periods or restrictions apply to sensitive actions post-recovery.
- Old credentials, sessions, and token families are revoked per incident scope.
- Completion occurs only after new credentials are verified.

### Identity Linking

- Account linking requires authenticating both the current account and the new identity.
- Do not link solely based on matching email addresses without verifying semantics and ownership.
- Issuer + subject is the critical federation identity pair; emails can change or be recycled.
- Linking/unlinking enforces step-up and audit logging.
- Unlinking must not remove the last access method outside policy.
- Check for account collisions, duplicate identities, and takeover paths.

### Admin-Assisted Recovery

- Support agents must never see passwords, OTPs, or private keys.
- Support permissions have scopes, approvals, and audit trails.
- Prevent support from self-approving requests they initiated when policy requires separation of duties.
- Every override records reason, actor, reviewer, and duration.
- Recovery must never become a permanent MFA bypass.

## 15. Reviewing Post-Authentication Authorization Boundaries

Authentication answers who proved their identity; authorization decides what the principal can do with resources. Flow reviews must continue past session/token issuance.

### Tokens and Permissions

- Issuer, audience, signature/profile, and expiry are verified.
- Granted scopes map accurately to internal permissions.
- Roles and permissions come from trusted sources.
- Tenant context is verified against membership and resources.
- Ownership/relationships are checked at the object level.
- Admin/service credentials do not exceed caller permissions in delegated flows.
- Unknown scopes/actions are denied.
- Suspended accounts and revoked credentials are enforced consistently.

### Confused Deputy

If a gateway or backend holds broad service-level credentials, reviewers must ask whether the service can perform actions exceeding the caller's authorization. Preserve subject, actor, client, audience, and delegation chains across hops. Backends must verify both the calling service's identity and the caller's delegated permissions.

### Action-Level Step-Up

An authenticated session is not automatically sufficient for all actions. Money transfers, changing recovery channels, adding passkeys, issuing API keys, or altering admin permissions may require higher assurance, recent authentication, and transaction binding. Reviews must verify policy enforcement right where the action occurs.

## 16. Error Handling, Retries, and Concurrency

Many vulnerabilities surface in error branches, retries, or concurrent requests. Reviewers must try to break the expected ordering of the flow.

### Failure Modes

- Auth service cannot reach the database.
- MFA provider times out after the user approves.
- IdP callback arrives after the transaction expired.
- Token endpoint issues a token, but the client misses the response.
- Session store write succeeds, but the response is lost.
- Client resends a request due to network retries.
- Two tabs refresh the same token simultaneously.
- Two nodes consume the same challenge concurrently.
- User cancels mid-flow.
- Account is locked while a transaction is pending.
- Credential is revoked while a request is in flight.

### Principles

- Retries must not create extra sessions/tokens or execute actions twice.
- One-time challenges must be consumed atomically.
- State machines must prevent terminal states from returning to active.
- Idempotency keys are used for business retries where appropriate.
- Timeouts must have explicit states and cleanup.
- Failures must never turn into allows.
- Dependency outages require fail-closed behavior or risk-assessed fallbacks.
- Duplicate callbacks must not complete a transaction a second time.
- Audit/event delivery uses retries/outboxes so sensitive decisions are not lost.

### Race Conditions to Test

For instance, two refresh requests concurrently use the same refresh token. One rotates successfully, and the second arrives right after. The system must distinguish legitimate concurrent requests from token theft per policy. Similarly, two nodes must never both consume the same WebAuthn challenge or password reset token.

## 17. Rate Limiting, Anti-Enumeration, and Abuse Controls

Flow reviews must check abuse resistance across multiple layers:

- Per account/subject.
- Per IP/network/risk bucket.
- Per device/client.
- Per client ID/API key.
- Per challenge or transaction.
- Per endpoint/action.
- Per provider dependency.

Do not rate-limit only by IP, since botnets can distribute traffic; nor lock accounts solely on failed attempts, since attackers can lock out victim accounts.

### Anti-Enumeration

- Login/recovery responses do not disclose account existence.
- Timing and response shapes avoid unnecessary distinguishable differences.
- Password reset and account lookup return neutral messages.
- Rate limits do not create an account-existence oracle.
- Internal logs still capture reason categories sufficient for operations.

### Abuse Scenarios

- Credential stuffing and password spraying.
- MFA fatigue/push bombing.
- Recovery flooding or support social engineering.
- Unauthorized passkey enrollment.
- OIDC redirect abuse and callback replay.
- SAML assertion replay.
- Session fixation and cookie theft.
- Refresh-token reuse.
- Challenge exhaustion.
- Account linking collisions.
- Certificate mapping abuse.
- Tenant switching and confused deputy.

## 18. Logging, Auditing, Privacy, and Observability

Flow reviews must define which events are recorded, where they go, and who can view them. Metrics, security events, application logs, traces, and audit records cannot substitute for one another.

### Critical Events

- Login started/completed/failed.
- MFA challenge issued/approved/denied/expired.
- Passkey enrolled/removed/used.
- Certificate enrolled/renewed/revoked.
- Token issued/refreshed/revoked/reuse detected.
- Session created/rotated/revoked/expired.
- Recovery requested/approved/completed/denied.
- Identity linked/unlinked.
- Role/scope/grant changed.
- Admin/support override.
- Security policy denied action.

### Data Fields

Record actor reference, subject reference, client, action, target, result, reason category, policy version, timestamp, and correlation reference. References must be protected so they do not become bearer credentials.

### Never Log Secrets

Never log passwords, password hashes, OTPs, TOTP seeds, recovery codes, access/refresh/ID tokens, session cookies, authorization codes, private keys, client secrets, raw assertions, or WebAuthn challenges/proofs. If investigation requires raw artifacts, use metadata or references to an access-controlled evidence store.

### Metrics and Cardinality

Metric labels should use bounded enums such as `method`, `factor`, `result`, `client_type`, and `provider_class`. Never use emails, user IDs, session IDs, raw IPs, URLs containing IDs, or exception messages as labels. Identifying investigation data belongs in an event store with separate retention, redaction, and access controls.

### Audit Integrity

Audit records require tamper resistance commensurate with risk, synchronized clocks, actor attribution, and governed access procedures. Credential changes, recovery actions, and revocations must be audited even when a request partially fails.

## 19. Test Strategy for Flow Reviews

Risks identified in a review must translate into repeatable tests. Combine multiple testing layers:

| Test Type | Purpose | Example |
| --- | --- | --- |
| Unit test | Verify small policy/transition rules | Terminal state cannot return to `ACTIVE` |
| Integration test | Verify multiple components together | OIDC callback, token exchange, session creation |
| Protocol conformance | Verify standard semantics | WebAuthn challenge/origin, SAML audience |
| Negative test | Prove invalid requests are rejected | Wrong issuer, nonce, audience, or tenant |
| Replay test | Block already-used messages | Callback/challenge/token reuse |
| Concurrency test | Detect race conditions | Two requests consuming the same challenge |
| Failure injection | Handle dependency outages | IdP timeout, session store unavailable |
| Security test | Verify abuse cases | Enumeration, fixation, CSRF, XSS |
| End-to-end test | Verify full user journey | Login → MFA → session → logout |
| Recovery test | Ensure safe fallback paths | Lost authenticator → proofing → re-enroll |
| Regression test | Keep fixed findings from returning | Scope escalation or cross-tenant access |

### Happy Path and Negative Path Testing

Each flow requires at minimum:

- One happy path per supported method.
- Wrong credentials and wrong factors.
- Expired, reused, or wrong-context challenges.
- Wrong issuer, audience, origin, redirect URI, or signature.
- Repeated requests and concurrent requests.
- Revoked sessions/tokens.
- Suspended accounts or risk-blocked requests.
- Provider/database/KMS outages.
- Logout and recovery.
- Cross-tenant access and privilege escalation.

### Property/Invariant Tests

Invariants can be expressed as:

- If a challenge is `CONSUMED`, all subsequent consume attempts must fail.
- If a session is `REVOKED`, all subsequent requests must be rejected after the propagation SLA.
- If the audience does not contain the resource server, the token cannot authorize the request.
- If the subject does not belong to the resource's tenant, the decision cannot be `ALLOW`.
- If a transaction is terminal, duplicate callbacks cannot create a new session.
- If recovery is incomplete, the new credential cannot yet issue a high-assurance session.

## 20. Rating Findings and Prioritizing Remediation

A finding must describe a verifiable issue, its impact, and the exploitation path. Never simply write “improve security” or quote a best practice without pinpointing where the system violates it.

### Severity

| Level | Characteristics | Examples |
| --- | --- | --- |
| Critical | Large-scale authentication/authorization bypass or privileged takeover | ID token accepted for any API, signing key compromise |
| High | Account/session takeover or tenant/privilege bypass with significant impact | Refresh token reuse undetected, recovery bypassing MFA |
| Medium | Exploitation requires extra preconditions or has limited scope | Session not rotated after step-up in one narrow flow |
| Low | Hardening or observability gap with minimal direct impact | Audit reason categories lack granularity |
| Informational | Documentation/consistency improvement without direct exploit | Missing flow diagram or owner metadata |

Actual severity depends on exposure, exploitability, privileges, data sensitivity, blast radius, compensating controls, and detectability. Never assign severity solely from the vulnerability name.

### Finding Template

A finding should include:

1. ID and short title.
2. Severity and confidence.
3. Affected flow/component/version.
4. Preconditions and attacker capability.
5. Steps to reproduce or evidence.
6. Violated security invariant.
7. Impact and blast radius.
8. Root cause.
9. Recommended remediation.
10. Regression test.
11. Owner and due date.
12. Residual risk or accepted risk, if any.

### Example Finding

**F-01 — OIDC callback does not consume transaction state once**

- Severity: High if assertions/callbacks can be attached to another session.
- Evidence: callback handler checks that state exists but does not atomically consume the record.
- Attack path: replay a processed callback to another node before the state cache updates.
- Impact: can create a session not bound to the proper authentication transaction.
- Remediation: bind state/nonce to client, browser transaction, and issuer; consume atomically; reject terminal transactions.
- Regression: send the same callback concurrently to two nodes; only one request is accepted.

This example must be confirmed against the specific system's code/config and tests before concluding it is a vulnerability.

## 21. Java: Modeling Flow Review Results

The example below illustrates storing findings and evaluating invariants at a review checklist level. This is a helper for reviewers, not a policy engine replacing protocol testing or penetration testing.

```java
import java.util.List;

enum Severity {
    CRITICAL,
    HIGH,
    MEDIUM,
    LOW,
    INFORMATIONAL
}

enum FlowStage {
    ENROLLMENT,
    PRIMARY_AUTH,
    MFA,
    FEDERATION,
    TOKEN_ISSUANCE,
    SESSION,
    AUTHORIZATION,
    LOGOUT,
    RECOVERY
}

record FlowFinding(
        String id,
        String title,
        Severity severity,
        FlowStage stage,
        String evidence,
        String impact,
        String remediation,
        String regressionTest
) {}

record FlowReviewEvidence(
        boolean tokenIssuerValidated,
        boolean audienceValidated,
        boolean challengeBoundToTransaction,
        boolean challengeConsumedAtomically,
        boolean sessionRotatedAfterAuthentication,
        boolean revokedSessionRejected,
        boolean recoveryRequiresAdequateProof,
        boolean auditAvoidsSecrets
) {}

final class AuthenticationFlowReviewer {

    List<FlowFinding> review(FlowReviewEvidence evidence) {
        if (evidence == null) {
            throw new IllegalArgumentException("Evidence is required");
        }

        java.util.ArrayList<FlowFinding> findings =
                new java.util.ArrayList<>();

        if (!evidence.tokenIssuerValidated()) {
            findings.add(new FlowFinding(
                    "AUTH-FLOW-001",
                    "Token issuer is not validated",
                    Severity.CRITICAL,
                    FlowStage.TOKEN_ISSUANCE,
                    "Resource server accepts token without trusted issuer validation",
                    "A token from an untrusted issuer may be accepted",
                    "Validate issuer against configured trust metadata and key set",
                    "Submit a token signed by an untrusted issuer and expect rejection"
            ));
        }

        if (!evidence.audienceValidated()) {
            findings.add(new FlowFinding(
                    "AUTH-FLOW-002",
                    "Token audience is not validated",
                    Severity.HIGH,
                    FlowStage.AUTHORIZATION,
                    "Resource server does not bind token to its audience",
                    "A token intended for another API may be substituted",
                    "Require the expected audience for every resource server",
                    "Send a valid token with a different audience and expect rejection"
            ));
        }

        if (!evidence.challengeBoundToTransaction()
                || !evidence.challengeConsumedAtomically()) {
            findings.add(new FlowFinding(
                    "AUTH-FLOW-003",
                    "Challenge is not safely bound and consumed",
                    Severity.HIGH,
                    FlowStage.MFA,
                    "Challenge context or single-use transition is missing",
                    "A proof may be replayed or used in another transaction",
                    "Bind challenge to subject/client/action and consume with atomic state change",
                    "Replay the same proof concurrently across two nodes"
            ));
        }

        if (!evidence.sessionRotatedAfterAuthentication()) {
            findings.add(new FlowFinding(
                    "AUTH-FLOW-004",
                    "Session identifier is not rotated after authentication",
                    Severity.HIGH,
                    FlowStage.SESSION,
                    "Pre-authentication identifier remains valid after login",
                    "Session fixation may preserve an attacker-known identifier",
                    "Issue a new unpredictable session identifier and revoke the old one",
                    "Reuse the pre-authentication identifier after successful login"
            ));
        }

        if (!evidence.revokedSessionRejected()) {
            findings.add(new FlowFinding(
                    "AUTH-FLOW-005",
                    "Revoked session remains accepted",
                    Severity.HIGH,
                    FlowStage.LOGOUT,
                    "A verifier accepts session state after revocation",
                    "A stolen session may remain usable",
                    "Propagate revocation to every verifier within a defined SLA",
                    "Revoke a session and call every region with the old identifier"
            ));
        }

        if (!evidence.recoveryRequiresAdequateProof()) {
            findings.add(new FlowFinding(
                    "AUTH-FLOW-006",
                    "Recovery proof is weaker than the account risk",
                    Severity.HIGH,
                    FlowStage.RECOVERY,
                    "Recovery can enroll a new credential without sufficient proof",
                    "An attacker may take over the account through recovery",
                    "Require risk-appropriate proofing, approval and notification",
                    "Attempt recovery using only an unverified channel"
            ));
        }

        if (!evidence.auditAvoidsSecrets()) {
            findings.add(new FlowFinding(
                    "AUTH-FLOW-007",
                    "Authentication telemetry may expose secrets",
                    Severity.MEDIUM,
                    FlowStage.PRIMARY_AUTH,
                    "Audit/logging schema has not demonstrated secret redaction",
                    "Tokens or authentication secrets may be exposed to operators or log readers",
                    "Use allowlisted metadata and redact credentials before collection",
                    "Inject test credentials and scan all emitted telemetry"
            ));
        }

        return List.copyOf(findings);
    }
}
```

This example evaluates reviewer-collected evidence; booleans do not replace real evidence. In production review tooling, each control should carry source references, test results, confidence, owner, and timestamps. Findings must be manually confirmed to avoid over-concluding from an unverified field.

## 22. Review Reporting and Remediation Tracking

Reports must give owners enough detail to reproduce issues and verify fixes. Clearly separate observations, assumptions, potential impacts, and unverified areas.

### Report Structure

- Executive summary and scope.
- System/context and reviewed versions.
- Flow diagrams and trust boundaries.
- Assets, actors, and attacker assumptions.
- Security invariants.
- Findings by severity.
- Positive controls and compensating controls.
- Test coverage and evidence.
- Out-of-scope items/dependencies/limitations.
- Remediation plan, owners, due dates, and retest statuses.
- Residual risks/accepted risks.

### Remediation Lifecycle

| Status | Meaning |
| --- | --- |
| `OPEN` | Finding recorded |
| `TRIAGED` | Owner and severity confirmed |
| `IN_PROGRESS` | Remediation underway |
| `FIXED` | Code/config changes applied |
| `RETEST_PENDING` | Awaiting reviewer re-verification |
| `VERIFIED` | Evidence proves remediation is effective |
| `ACCEPTED_RISK` | Risk time-bound accepted by an authorized approver |
| `REOPENED` | Regression or ineffective remediation |

Never close a finding solely because a PR was merged. Retest the exact attack path and check side effects on related flows.

### Retesting

- Reproduce the original attack path.
- Run regression tests.
- Check affected clients/versions and regions.
- Inspect telemetry/audit logs post-remediation.
- Verify backward compatibility and migrations.
- Confirm no new bypasses were introduced in recovery, SSO, or session renewal.
- Record results and residual risk.

## 23. Quick Verification Table by Flow

| Flow | Mandatory Checks | Negative Paths to Test |
| --- | --- | --- |
| Password login | Hashing, rate limits, enumeration, session creation | Wrong password, suspended account, spraying |
| MFA | Challenge binding, expiry, single-use, prompt policy | Denied, replay, timeout, provider outage |
| Passkey | Challenge, origin, RP ID, signature, UV | Wrong origin, stale challenge, revoked credential |
| OIDC | State, nonce, PKCE, issuer, audience, redirect | Callback replay, mix-up, wrong `aud` |
| SAML | Signature, issuer, audience, recipient, `InResponseTo` | Assertion replay, wrapping, expired assertion |
| Certificate | Chain, SAN, EKU, revocation, proof-of-possession | Wrong CA, wrong SAN, revoked certificate |
| Token refresh | Rotation, family, concurrency, client binding | Reuse, race condition, revoked family |
| Session | ID rotation, cookie flags, timeouts, revocation | Fixation, copied cookie, stale cache |
| Logout | Local/IdP/global scope, propagation | Offline logout, back-channel failure |
| Recovery | Proofing, approval, notification, credential cleanup | Enumeration, social engineering, replay |
| Account linking | Current account proof, new identity proof, unique link | Email collision, link takeover |
| Authorization | Audience, scope, role, tenant, ownership | Cross-tenant, confused deputy, IDOR |
| Admin flow | Step-up, separation of duties, audit | Self-approval, stolen admin session |

## 24. Flow Review Completion Checklist

### Scope and Modeling

1. Have flows, clients, actors, dependencies, and versions been defined?
2. Have sequence diagrams and trust boundaries been drawn?
3. Have assets, principals, attacker capabilities, and blast radius been enumerated?
4. Have state machines and terminal states been modeled?
5. Have assumptions and out-of-scope items been explicitly documented?

### Authentication and Protocols

6. Do passwords, MFA, passkeys, and certificates enforce proper semantics?
7. Do challenges/states/nonces have entropy, binding, expiry, and single-use semantics?
8. Does OIDC validate state, nonce, PKCE, issuer, audience, and redirect URIs?
9. Does SAML check signature, issuer, audience, recipient, and replay?
10. Are token profiles, issuers, audiences, scopes, and lifetimes verified?
11. Do errors/retries/concurrency avoid bypasses or duplicate side effects?

### Sessions, Authorization, and Recovery

12. Does the session ID rotate after login/step-up?
13. Are cookies, idle/absolute timeouts, refresh rotation, and revocation configured properly?
14. Does logout distinguish local, RP, and IdP/global sessions?
15. Does authorization check roles, scopes, tenants, ownership, and resources?
16. Does recovery enforce proofing, approvals, notifications, and credential cleanup?
17. Does account linking prevent collisions and takeovers?

### Operations and Evidence

18. Do rate limits and anti-enumeration cover abuse paths?
19. Do audits/metrics/traces provide sufficient correlation without logging secrets?
20. Are dashboards/alerts configured for replay, refresh reuse, and revocation propagation?
21. Do tests cover happy paths, negative paths, replay, concurrency, and dependency failures?
22. Do findings include evidence, severity, owner, remediation, and retest criteria?
23. Have all closed findings reached `VERIFIED` or authorized `ACCEPTED_RISK`?

## 25. Applied Exercise

An enterprise application supports three login methods: password + TOTP, passkeys, and OIDC SSO. After login, the backend creates a session cookie and issues access tokens for APIs. Recovery lets users use a registered email to start recovery; support agents can approve special cases. Users can add new passkeys on their security settings page. The gateway verifies JWT signatures and expiry, while each service interprets scopes independently; session status is cached for 15 minutes across three regions.

A review discovers:

- The OIDC callback verifies the ID token signature, but `nonce` validation is missing in a legacy branch.
- Passkey challenges are stored in each node's local memory.
- Recovery completion creates a session immediately when the email link is opened.
- Support agents can both initiate and approve overrides.
- Logout only clears the browser cookie.
- Several services use prefix matching for scopes.
- Audit logs contain correlation IDs but omit the actor of admin actions.

**Tasks:**

1. Diagram current flows for password/TOTP, passkey, OIDC, session, and recovery.
2. Identify trust boundaries, assets, and attacker capabilities for each finding.
3. Write security invariants for OIDC nonce, passkey challenges, recovery proofs, and session revocation.
4. Analyze the attack path and blast radius of each issue.
5. Classify severity, confidence, and remediation order.
6. Propose designs for OIDC transaction binding, a shared passkey challenge store, and atomic consumption.
7. Design recovery assurance, support dual control, and notifications/cooling-off periods.
8. Propose logout/revocation propagation across three regions and unexpired access tokens.
9. Standardize scope mapping using exact allowlists, issuer/audience context, and deny-by-default.
10. Design an audit schema containing actor, subject, reviewer, action, target, outcome, and incident reference.
11. Write negative/concurrency tests for callback replay, challenge races, recovery abuse, self-approval, and stale session caches.
12. Define retest criteria to transition findings from `FIXED` to `VERIFIED`.

**Self-Assessment Hint:** Do not stop the review at individual endpoints. Missing OIDC nonce, node-local challenge caches, weak recovery proofs, self-approval, client-only logout, and scope prefix matching are cross-boundary issues. Evaluate their interactions as well: an attacker could use recovery to create a session, enroll a passkey, and then leverage scope mapping or stale session caches to persist access.

---

**Key Takeaway:** Flow review evaluates **the entire journey and trust transitions**, not just a single endpoint or authentication method. Model actors, assets, boundaries, states, and invariants; test error branches, replays, retries, and concurrency; and document findings with evidence, impact, remediations, and regression tests. A flow is considered thoroughly reviewed within its defined scope only when primary paths, fallback paths, and credential/session lifecycles have all been examined.
