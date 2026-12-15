# Authentication threat review — Threat assessment for authentication systems

> **Chapter:** Security review  
> **Topic:** Authentication threat review  
> **Scope:** Security Authentication Fundamentals — a systematic methodology for assessing threats to credentials, passwords, MFA, passkeys, certificates, tokens, sessions, federation, account recovery, and service identities; identifying trust boundaries, abuse cases, risks, controls, and test evidence.

## Learning Objectives

After this lesson, you can:

1. Define the scope, assets, principals, entry points, and trust boundaries of an authentication system.
2. Model login, token issuance, session, federation, and recovery flows.
3. Analyze threats using STRIDE, abuse cases, and attacker goals without mechanically relying on a single framework.
4. Assess risk based on likelihood, impact, exposure, privilege, and confidence.
5. Identify risks across passwords, MFA, passkeys, certificates, API keys, tokens, and sessions.
6. Evaluate trust relationships between browsers, mobile apps, identity providers, resource servers, and workloads.
7. Select preventive, detective, and recovery controls suited to each threat scenario.
8. Translate threats into security requirements, test cases, and verifiable evidence.
9. Record residual risk, exceptions, owners, and risk acceptance conditions.
10. Conduct threat reviews before release and after significant changes to authentication architecture.

## 1. What is an authentication threat review?

An **authentication threat review** is a structured analysis to identify how an attacker, insider, or compromised component can subvert identity verification, steal credentials, impersonate a principal, hijack a session, or abuse a trust relationship.

A review does not merely ask “is MFA enabled?” or “are tokens signed?”. It must determine:

- Which assets is the system protecting?
- Who can interact with each component?
- Which data or decisions cross a trust boundary?
- What can an attacker spoof, tamper with, replay, steal, or disrupt?
- Which controls prevent, detect, or limit each scenario?
- What evidence shows that the controls work?
- Is the remaining risk accepted by an authorized owner?

### Review Objectives

- Detect weak designs before implementation;
- Evaluate architectural changes or identity provider integrations;
- Identify authentication and recovery bypass paths;
- Verify credential lifecycle and session lifecycle;
- Assess the blast radius when a key, token, or IdP is compromised;
- Produce a prioritized remediation backlog;
- Provide evidence for security approval and release decisions.

A threat review does not replace penetration testing, code review, privacy review, compliance assessment, or operational readiness. It guides those activities by pinpointing the assets, trust boundaries, and attack paths that must be verified.

## 2. When should a threat review be performed?

Reviews should be conducted during new design, when changes affect trust, or when new threats or evidence emerge.

### Before Building

- Creating a new login or registration flow;
- Adding passwordless authentication, passkeys, or MFA;
- Integrating OIDC, SAML, or an external identity provider;
- Designing a token format, signing key, or session architecture;
- Adding service-to-service authentication;
- Building account recovery or account linking.

### Before Production Changes

- Changing issuer, audience, redirect URI, or signing algorithm;
- Changing token lifetime, refresh rotation, or session policy;
- Adding claims, scopes, roles, or tenant mappings;
- Migrating from JWTs to opaque tokens or vice versa;
- Changing KMS/HSM, certificate authority, or secret manager;
- Changing an MFA provider, passkey enrollment, or recovery channel;
- Adding browser/mobile deep links or embedded login;
- Changing fail-open/degraded modes or cache policies.

### After Incidents or Events

- Credential compromise or account takeover;
- Authentication bypass or authorization confusion;
- Token/session replay;
- Federation misconfiguration;
- Identity provider outage affecting trust decisions;
- Changes in the threat landscape or emergence of new attack techniques.

The depth of the review can vary with the scale of the change. Updating text on a login page may require a narrow check; changing signing keys or federation trust requires a deep review and verification across all verifiers.

## 3. Defining Scope and Context

A review must have clear boundaries to avoid missing components or expanding unnecessarily.

### Scope Information

- Applications, services, and environments;
- User population, tenants, and client types;
- Supported authentication methods;
- Identity providers and external federation;
- Token/session model;
- Credential enrollment, rotation, revocation, and recovery;
- Resource servers and protected actions;
- Browser, mobile, API, and workload entry points;
- Regions, cloud accounts, and dependencies;
- Logging, monitoring, and incident response systems.

### In-Scope and Out-of-Scope

Explicitly document:

- Components reviewed directly;
- Dependencies treated as external trust;
- Components evaluated only through their interfaces;
- Threats excluded from scope and the rationale;
- Assumptions requiring owner confirmation;
- The architecture version or deployment being evaluated.

Do not assume a dependency is secure just because it is out of scope. If an identity provider, email service, or KMS is outside your control, you must still evaluate trust assumptions, failure modes, and the dependency's contract.

### Module Context

An authentication system must protect identity from the initial credential through sessions and account recovery. Therefore, scope does not stop at the login screen: enrollment, MFA reset, token refresh, federation, service identity, and recovery can all be takeover paths.

## 4. Inventory of Assets to Protect

Assets are what an attacker wants to steal, modify, spoof, or disrupt. Without an inventory, a threat review easily focuses on components while overlooking valuable data or privileges.

| Asset Group | Examples | Impact of Compromise |
| --- | --- | --- |
| Identity record | Subject ID, tenant membership, verified attributes | Impersonation or incorrect identity linking |
| Password credential | Password verifier/hash, reset state | Account takeover, offline cracking |
| MFA factor | TOTP seed, push binding, recovery code | Bypass of additional factor |
| Passkey credential | Public key, credential ID, authenticator binding | Spoofed login or loss of verification capability |
| Private key | Signing key, mTLS key, client key | Token/certificate forgery |
| API/client secret | API key, OAuth client secret | Unauthorized service access |
| Token | Authorization code, access/refresh/ID token | Delegated access, replay |
| Session | Session identifier, server-side session state | User session hijacking |
| Trust metadata | Issuer, JWKS, redirect URI, federation metadata | Accepting a wrong identity provider or token |
| Policy | MFA requirement, scope mapping, recovery policy | Control bypass or incorrect privilege assignment |
| Audit evidence | Login event, admin event, revoke record | Loss of detection/investigation capability |
| Availability | IdP, token endpoint, session store, KMS | Users/services unable to authenticate |

### Asset Classification

For each asset, record:

- Owner and authoritative source;
- Confidentiality, integrity, and availability requirements;
- Sensitivity/classification;
- Retention and backup;
- Principals/services authorized to access it;
- How to revoke, rotate, or restore it;
- Impact if lost, exposed, or modified.

### Protecting More Than Just Secrets

Authentication depends heavily on integrity and availability. A public key does not need to remain secret, but if an attacker replaces the JWKS or trust metadata, verifiers may accept forged tokens. A session store does not hold private keys, but if it loses availability, users may be unable to log out or revoke sessions.

## 5. Actors and Attacker Capabilities

Not every attacker has the same privileges or capabilities.

### Actors

- Legitimate user;
- Low-privilege internal user;
- Tenant administrator;
- Identity platform operator;
- Application/service owner;
- Unauthenticated external attacker;
- Attacker who already holds a valid credential;
- Attacker who controls a device or browser;
- Attacker who controls a workload/service;
- External identity provider or vendor;
- Malware, malicious browser extension, or compromised dependency.

### Attacker Capabilities

Determine whether an attacker can:

- Send arbitrary requests to public endpoints;
- Register accounts or clients;
- Control the victim's email/phone or device;
- Possess passwords leaked from another breach;
- Read logs, browser history, or mobile backups;
- Register a custom URL scheme or fake app;
- Hold privileges in one tenant without system-wide privileges;
- Read secrets from CI/CD or workloads;
- Access an internal service;
- Compromise an admin account or KMS permission;
- Cause a network partition, outage, or retry storm.

### Distinguishing Assumptions from Evidence

Do not write “an attacker cannot access the internal network” unless network controls prove it. Do not assume a mobile app keeps a client secret safe merely because the binary is obfuscated. Every assumption needs an owner, supporting evidence, or an acknowledged risk if the assumption fails.

## 6. Trust Boundaries and Data-Flow Diagrams

A trust boundary is a boundary where data or decisions cross between domains with different trust levels, control, or ownership.

### Common Boundaries

- Browser/mobile app ↔ backend;
- Internet ↔ API gateway;
- Application ↔ identity provider;
- Identity provider ↔ external federation;
- Authorization server ↔ resource server;
- Service ↔ service;
- Workload ↔ KMS/secret manager;
- User ↔ recovery channel;
- Application ↔ logging/analytics provider;
- Region ↔ region or tenant ↔ tenant.

### Conceptual Diagram

`````````mermaid
flowchart LR
    U["User / attacker"] --> B["Browser or mobile app"]
    B -->|HTTPS, credential, callback| G["API gateway"]
    G --> I["Identity provider"]
    I -->|Token / assertion| R["Resource server"]
    R --> D["Protected data"]
    I --> K["KMS / HSM"]
    I --> S["Session and credential store"]
    I --> M["MFA / passkey provider"]
    I --> A["Audit and detection pipeline"]
    F["External IdP"] -->|Federation assertion| I
`````````

This diagram must be replaced with the actual architecture in a formal review. For each data flow, document:

- Sender and receiver;
- Protocol and endpoint;
- Data/credential in transit;
- Channel authentication;
- Integrity/confidentiality protection;
- Validation at the receiver;
- Replay/expiry semantics;
- Logging/cache behavior;
- Failure modes and fallbacks.

### Trust Boundaries Are Not Just Network Boundaries

Two services in the same VPC can still have different owners, privileges, and data. A browser on the same origin as the app can still be affected by XSS or third-party scripts. A token issued by a trusted IdP is still invalid for every API if the audience does not match.

## 7. Threat Identification Methods

No single framework covers every issue. Combine threat categories, abuse cases, and attacker journeys to reduce blind spots.

### STRIDE

| Category | Question | Authentication Example |
| --- | --- | --- |
| Spoofing | Who or what component does the attacker impersonate? | Spoofing an IdP, user, workload, or certificate |
| Tampering | Which data or decision can be modified? | Modifying claims, redirect URI, or MFA policy |
| Repudiation | Can an action be denied? | Audit logs missing actor, timestamp, or integrity |
| Information disclosure | Which secrets or data can be leaked? | Tokens, passwords, TOTP seeds, PII |
| Denial of service | Which component can be disrupted? | Login endpoint, MFA provider, KMS |
| Elevation of privilege | How can privileges be escalated? | Bypassing MFA, scope confusion, session fixation |

### Abuse Cases

Write threats in this form:

> Under [condition/entry point], an attacker can [action], causing [asset or security property] to be affected, because of [weakness/assumption]. Current control is [control], with evidence [evidence].

Example:

> When a mobile app receives an OAuth callback via a custom scheme, a malicious app can register the same scheme and intercept the authorization code, putting the transaction at risk of hijacking if the client does not use PKCE or validate state.

### Attacker Journey

Examine the entire chain:

1. Initial access: phishing, password breach, malware, or secret exposure;
2. Credential acquisition: obtaining a password, token, session, or key;
3. Authentication: bypassing login/MFA/recovery;
4. Persistence: adding a factor, OAuth grant, API key, or session;
5. Privilege: escalating scopes/roles or switching tenants;
6. Action: reading data, modifying the account, or calling services;
7. Evasion: deleting logs, using distributed IPs, or abusing degraded mode.

A control may protect one step while the attacker pivots to recovery or a service credential. The review must look for alternative paths.

## 8. Threat Matrix for the Authentication Lifecycle

| Stage | Typical Threats | Affected Security Property |
| --- | --- | --- |
| Registration/enrollment | Account pre-hijacking, factor enrollment fraud | Identity binding |
| Password login | Brute force, spraying, stuffing, phishing | Authentication assurance |
| MFA | Push fatigue, OTP relay, SIM swap | Factor independence/phishing resistance |
| Passkey | Challenge replay, origin/RP ID confusion, fallback bypass | Origin binding, proof of possession |
| Certificate | Private key theft, weak issuance, revocation gap | Key possession, issuer trust |
| Federation | Issuer confusion, redirect manipulation, assertion replay | Trust, audience, transaction binding |
| Token issuance | Client impersonation, grant theft, overbroad scope | Client identity, least privilege |
| Token validation | Algorithm confusion, wrong issuer/audience, key confusion | Integrity and recipient binding |
| Session | Fixation, theft, replay, weak logout | Session integrity and revocation |
| Recovery | Email takeover, recovery token replay, support fraud | Account ownership |
| Service auth | Secret reuse, workload spoofing, certificate abuse | Workload identity |
| Administration | MFA disable, policy downgrade, key replacement | Control-plane integrity |

For each row, document specific threat scenarios tailored to the architecture. Do not use this table as a yes/no checklist without evidence.

## 9. Password and Credential Threat Review

### Threats to Consider

- Password guessing and brute force;
- Password spraying;
- Credential stuffing;
- Phishing and adversary-in-the-middle;
- Password reset abuse;
- Offline cracking after database exfiltration;
- Password reuse in internal environments;
- Credentials exposed via logs, URLs, crash reports, or support;
- Account enumeration;
- Improper password change/session invalidation.

### Review Questions

- Are passwords transmitted over TLS?
- Are passwords hashed using an appropriate password hashing function with unique salts and benchmarked cost parameters?
- Are requests rate-limited by account/source/client with distributed protection?
- Do error responses disclose account existence?
- Do password reset tokens have sufficient entropy, expiry, purpose binding, and single-use semantics?
- Does password change verify appropriate reauthentication?
- Are existing sessions/tokens handled according to policy after reset?
- Are common/breached passwords checked during enrollment?
- Do logs/APM scrub request bodies and password fields?

### Evidence

- Password hashing configuration and benchmark tests;
- Rate-limit rules and test fixtures;
- Recovery flow diagram;
- Log redaction tests;
- Account enumeration tests;
- Session revocation tests after password reset.

## 10. MFA and Factor Threat Review

MFA increases assurance when factors are independent and properly verified. Merely displaying an OTP screen does not prove MFA is securely implemented.

### Threats

- OTP phishing or relay;
- SIM swap/number porting;
- Push bombing/MFA fatigue;
- TOTP seed theft;
- Recovery code leakage;
- Factor replacement after account takeover;
- MFA enrollment without requiring reauthentication;
- Step-up enforced only in the UI;
- Backup factor weaker than the primary factor.

### Review Questions

- Is the factor bound to the correct subject and transaction?
- Do challenges have expiry, attempt limits, and replay protection?
- Does push approval include context/number matching when needed?
- Do enrollment/recovery factors require appropriate assurance?
- Does factor removal trigger notifications and audit events?
- Are resend limits and anti-abuse controls enforced?
- Is step-up enforced at the server/resource?
- Does recovery avoid creating an MFA bypass path?

### Evidence

- MFA enrollment/removal sequence;
- Challenge lifecycle and replay tests;
- Step-up authorization tests;
- Recovery factor policy;
- Push fatigue detection rules;
- Audit events for factor changes.

## 11. Passkey and WebAuthn Threat Review

Passkeys/WebAuthn provide strong phishing resistance through origin/RP ID binding and public-key signatures, but faulty implementation still introduces risk.

### Threats

- Challenge reuse or challenges not bound to a transaction;
- Weak origin/RP ID validation;
- Credential ID not bound to the correct account;
- User verification requirement bypassed;
- Attestation overly trusted or mishandled;
- Registration ceremony not requiring reauthentication;
- Account recovery/fallback weaker than passkeys;
- Credentials deleted or modified without audit logging.

### Review Questions

- Is the challenge random, short-lived, and consumed once?
- Does the server verify origin, RP ID hash, signature, credential, and user presence/verification per policy?
- Is the credential bound to the subject via an authenticated transaction?
- Is user verification required for sensitive operations?
- Is attestation actually needed, and is the policy appropriate?
- Are assertion failures and registrations rate-limited?
- Is there a way to revoke credentials and recover upon device loss?
- Do fallbacks avoid weakening phishing resistance?

### Evidence

- WebAuthn registration/authentication flow;
- Invalid origin/RP ID/challenge tests;
- Replay tests;
- Credential enrollment audit;
- Recovery and fallback review.

## 12. Certificates, API Keys, and Workload Credentials

Service identity may use mTLS, certificates, API keys, OAuth client secrets, or workload identities. Each type has its own lifecycle and failure modes.

### Threats

- Private key exported or leaked in an image/repository;
- API keys shared across environments;
- Certificate issuance without verifying the workload;
- Revocation not checked by verifiers;
- Old credentials continuing to work after rotation;
- Service accounts holding overly broad scopes;
- Workload identity tokens replayed from another node;
- Overly permissive secret manager permissions.

### Review Questions

- Does the credential have an owner, inventory record, expiry, and rotation policy?
- Are private keys generated/stored in an HSM/Keystore where appropriate?
- Does mTLS verify chain, SAN, EKU, validity, and revocation per policy?
- Do API keys have scopes, rate limits, monitoring, and revocation?
- Is workload identity bound to namespace/service account/audience?
- Are credentials separated by environment and consumer?
- Does rotation include overlap, cutover, rollback, and revocation?
- Is secret manager access audited?

## 13. Federation and OIDC/SAML Threat Review

Federation delegates part of the identity decision to another issuer. Trust must be explicitly defined by issuer, key, audience, recipient, client, and protocol.

### Threats

- Issuer confusion or mix-up attacks;
- Redirect URI open redirects;
- Missing or unverified state/nonce;
- Authorization code interception/replay;
- PKCE omitted or verifier leaked;
- ID token used as an access token;
- SAML signature wrapping or assertion replay;
- Unchecked audience/recipient/destination;
- Unauthorized modification of federation metadata/keys;
- Account linking based on untrusted email addresses.

### Review Questions

- Do native apps use an external user-agent and Authorization Code + PKCE?
- Are redirect URIs exact-matched?
- Are state and nonce bound to the transaction and consumed once?
- Are issuer, audience, signature, exp/nbf, and algorithm verified?
- Does the SAML parser protect against XXE and signature wrapping?
- Is assertion ID replay prevented?
- Does federation key rotation include an overlap and revocation plan?
- Does account linking require mutual identity verification?

## 14. Token and Authorization Threat Review

Tokens are proofs or access grants passed between components. Content, issuer, recipient, lifetime, storage, and replay must all be evaluated.

### Threats

- Token theft via browser storage, mobile backups, or logs;
- Wrong issuer/audience;
- Algorithm confusion or `none` acceptance;
- Unknown `kid` and arbitrary key lookup;
- Scope/claim over-provisioning;
- Token replay;
- Refresh token reuse;
- ID/access token confusion;
- Overly long token lifetimes;
- Revocation not propagating;
- DPoP/mTLS sender constraints ignored.

### Review Questions

- Does the verifier maintain an allowlist of algorithms and issuers?
- Are signature, audience, expiry, not-before, and token type checked?
- Is the JWKS fetched from a trusted issuer rather than an arbitrary URL in the token?
- Are scopes/audiences scoped per resource with least privilege?
- Are access/refresh tokens stored and transmitted in appropriate locations?
- Does refresh rotation include reuse detection?
- Do tokens have risk-appropriate lifetimes and revocation policies?
- Are sensitive claims minimized?
- Do errors/logs avoid echoing tokens?

## 15. Session and Browser/Mobile Threat Review

A session is typically a longer-lived credential than an individual request. If a session is hijacked, an attacker can bypass login and MFA until the session expires or is revoked.

### Threats

- Session fixation;
- Cookie theft/XSS;
- CSRF and login CSRF;
- Weak cookie attributes;
- Session ID in URL;
- Session not rotated after login/step-up;
- Logout only clearing the client cookie without revoking server state;
- Inappropriate idle/absolute timeouts;
- Lack of visibility/revocation for cross-device sessions;
- Mobile tokens stored in plaintext storage;
- Deep link callbacks hijacked by another app;
- Notifications or clipboard leaking tokens.

### Review Questions

- Does the session ID have high entropy and rotate after authentication/privilege changes?
- Do cookies have appropriate `Secure`, `HttpOnly`, and `SameSite` flags?
- Is CSRF protection applied to state-changing actions?
- Are XSS and third-party scripts controlled?
- Do logout/password reset/recovery revoke sessions per policy?
- Do sessions enforce idle/absolute timeouts and provide device visibility?
- Are mobile tokens stored in platform-protected storage?
- Do deep links/OAuth callbacks enforce PKCE/state and exact URIs?

## 16. Account Recovery and Account Linking Threat Review

Recovery is typically the fallback path when users lose credentials. If recovery is weaker than login, attackers will target recovery.

### Threats

- Email mailbox compromise;
- SIM swap or phone number recycling;
- Recovery code theft/replay;
- Helpdesk social engineering;
- Support agent privilege abuse;
- Account enumeration;
- Recovery token leakage via logs/referrer;
- Factor reset without assurance;
- Account linking to the wrong subject/tenant;
- Recovery after compromise failing to revoke old sessions.

### Review Questions

- Is recovery proof independent of the credential suspected of compromise?
- Do tokens have sufficient entropy, purpose binding, TTL, and single-use semantics?
- Do GET/prefetch requests avoid triggering sensitive side effects?
- Do support workflows enforce dual control and audit logging?
- Do users receive notifications via a trusted channel?
- Does recovery enforce delays/step-up for high-risk changes?
- Are attacker sessions/tokens/factors revoked?
- Does account linking verify issuer/subject rather than email alone?

## 17. Threat Review for the Administrative and Control Plane

The control plane can alter how the entire system trusts identities.

### Critical Components

- Identity provider admin console;
- OAuth client registration;
- Redirect URI allowlist;
- Issuer and federation metadata;
- Signing key/JWKS configuration;
- MFA policies and recovery policies;
- Role/group mappings;
- KMS/HSM access policies;
- Secret manager permissions;
- Audit, detection, and suppression rules.

### Threats

- Admin account takeover;
- Unauthorized client registration;
- Attacker host added to redirect URIs;
- Signing key replaced or exported;
- MFA policy downgraded;
- Logging/alerts disabled;
- Break-glass account abused;
- Tenant boundaries altered.

### Controls

- Phishing-resistant MFA for admins;
- Privileged access management and just-in-time access;
- Dual approval for changes to trust roots/keys;
- Immutable/audited change logs;
- Separation of duties;
- Break-glass credentials protected, monitored, and rotated after use;
- Alerts for changes outside change windows;
- Rollback plans and testing before broad rollout.

## 18. Risk Assessment and Remediation Prioritization

Not every threat has the same probability or impact. Risk assessment must make ranking criteria transparent and avoid creating a false sense of precision with a single number.

### Factors

- **Likelihood:** probability that an attacker can execute the attack;
- **Impact:** consequences to confidentiality, integrity, availability, safety, and business;
- **Exposure:** whether the endpoint is public, internal, partner-only, or privileged;
- **Privilege:** privileges of the affected principal/credential;
- **Exploitability:** required skill, cost, and preconditions;
- **Detectability:** ability to detect before damage occurs;
- **Blast radius:** number of accounts, tenants, APIs, or services potentially affected;
- **Confidence:** quality of evidence and assumptions.

### Reference Matrix

| Likelihood / Impact | Low | Medium | High | Critical |
| --- | --- | --- | --- | --- |
| Rare | Low | Low | Medium | High |
| Unlikely | Low | Medium | High | High |
| Possible | Medium | Medium | High | Critical |
| Likely | Medium | High | Critical | Critical |
| Almost certain | High | High | Critical | Critical |

This is a guiding matrix. Organizations must define specific criteria, risk appetite, and how to handle uncertainty.

### Remediation Prioritization

- Fix trust-root compromises and authentication bypasses first;
- Prioritize privileged/service identities with a large blast radius;
- Address weak recovery paths that can bypass MFA;
- Reduce token/session lifetimes or scopes where appropriate;
- Increase detection for threats that cannot be eliminated immediately;
- Document compensating controls and expiry dates for exceptions.

### Do Not Rely Solely on Scores

A low-likelihood threat that allows an attacker to sign forged tokens for every API may still require high priority. A medium-scoring issue with active exploitation evidence must be escalated.

## 19. Control Mapping: Prevent, Detect, Respond

Each threat scenario should have multiple layers of controls.

| Threat | Prevent | Detect | Respond |
| --- | --- | --- | --- |
| Password stuffing | Rate limit, breached password screening, MFA/passkey | Failure campaign, success after failures | Revoke session, reset credential, notify |
| MFA fatigue | Number matching/context, prompt limit | Deny/timeout burst | Revoke sessions, verify factor, re-enroll |
| Passkey callback abuse | Origin/RP ID, challenge binding | Assertion failure/replay alert | Revoke credential, investigate device |
| Token replay | Short lifetime, sender constraint, one-time semantics | `jti`/nonce reuse | Revoke token family/session |
| Session theft | Secure cookie, XSS/CSRF controls, rotation | Concurrent/context anomaly | Revoke session and reauthenticate |
| Signing key compromise | HSM, least privilege, key isolation | KMS audit and signing anomaly | Stop signing, rotate, block old key |
| Federation confusion | Exact issuer/audience/redirect checks | State/nonce/assertion mismatch | Disable trust/client, rotate metadata/key |
| Recovery abuse | Independent proof, single-use token, delay | Recovery anomaly and factor change | Freeze risky change, verify owner, revoke |
| Service secret leak | Secret manager, workload identity, rotation | Secret access and source anomaly | Revoke/rotate, contain workload |
| IdP outage | HA, cache, DR, and dependency isolation | SLI/SLO and dependency alert | Degraded mode under explicit policy |

Do not treat having a control on paper as evidence. Tests or artifacts must prove the control is enforced at the proper boundary.

## 20. Security Requirements and Verification Evidence

A threat review delivers value when findings are converted into verifiable requirements.

### Writing Good Requirements

Requirements should describe:

- Mandatory behavior;
- Responsible component;
- Applicable conditions;
- Failure behavior;
- Evidence or tests for verification.

Example:

`````````text
REQ-AUTH-014:
Resource server MUST reject an access token when its audience
does not identify that resource server.

Verification:
Submit a correctly signed token with a different audience.
Expected: request is rejected and no protected action occurs.
`````````

### Suggested Evidence

- Data-flow/trust-boundary diagrams;
- Protocol configurations and issuer/client registrations;
- Threat scenario/risk register;
- Unit/integration/security tests;
- Penetration test findings;
- Log redaction proofs;
- Key lifecycle/rotation evidence;
- Recovery tabletop exercise results;
- Access reviews and approval records;
- Monitoring alerts and incident runbooks;
- Deployment/change records.

### Requirement Traceability

Each threat should link:

Threat ID → Risk → Security requirement → Control → Test → Evidence → Owner

If a threat has no control, record the explicit treatment decision. If a control exists without tests/evidence, its status is unverified.

## 21. Review Execution Process

A review can follow these steps:

1. **Kickoff:** define owners, objectives, scope, environments, and deadlines;
2. **Collect:** gather architecture, protocol flows, asset inventory, and dependencies;
3. **Model:** diagram data flows, trust boundaries, and principals;
4. **Identify:** write threat/abuse cases across the lifecycle and attacker journey;
5. **Assess:** evaluate likelihood, impact, exposure, confidence, and blast radius;
6. **Map:** link preventive, detective, and response controls;
7. **Verify:** inspect tests/evidence and record gaps and assumptions;
8. **Decide:** choose remediation, compensating controls, or risk acceptance;
9. **Track:** assign owner, priority, due date, and verification;
10. **Revisit:** re-review after changes or when new threat intelligence/incidents emerge.

### Participants

- Security architect or reviewer;
- Identity/IAM engineer;
- Application/resource owner;
- Platform/SRE;
- Privacy/data owner when sensitive claims are involved;
- Operations/incident response;
- Product/business risk owner.

A review should not be self-assessed solely by the system designer. An independent reviewer is needed to challenge assumptions and verify evidence.

## 22. Risk Acceptance and Exceptions

Not every risk can be eliminated immediately. However, exceptions must be transparent, have an accountable owner, and be time-bound.

### Exception Contents

- Threat ID and description;
- Risk rating and rationale;
- Affected assets/tenants/flows;
- Reason remediation has not been completed;
- Compensating controls;
- Residual risk;
- Authorized owner;
- Acceptance date and expiry;
- Conditions for closing the exception;
- Triggers for early review upon incidents or changes.

### Reject Vague Risk Acceptance

Notes like “temporarily accepted”, “will fix later”, or “unlikely to be exploited” are insufficient. You must specify the approver, scope, expiry, and supporting evidence.

### Expiration and Review Triggers

An exception must be re-reviewed when:

- It reaches expiry;
- A tenant/client/resource is added;
- Token lifetime or privileges change;
- A new exploit/incident emerges;
- Compensating controls stop functioning;
- The owner or business purpose changes.

## 23. Review Scenario: Adding Passkeys and Federation to an Enterprise Application

A web/mobile application adds passkeys and login via enterprise OIDC. The system retains password fallback, supports magic link recovery, and issues JWT access tokens for multiple APIs.

### Architecture to Clarify

- Browser/mobile external user-agent;
- Passkey registration/authentication endpoints;
- OIDC authorization server;
- Redirect URIs and app links;
- Password fallback;
- Recovery service/email provider;
- Token issuer/JWKS/KMS;
- Resource servers and API gateway;
- Session store and mobile secure storage;
- Audit/monitoring pipeline.

### Threat Scenarios

1. Attacker uses a leaked password to traverse a weak fallback;
2. Magic link is consumed by an email scanner or leaked via logs;
3. OAuth callback is hijacked via a custom scheme;
4. State/nonce is not bound to the login transaction;
5. Passkey challenge is not consumed once;
6. App accepts an assertion with the wrong origin/RP ID;
7. Broad JWT audience allows the token to be used on other APIs;
8. A new recovery factor is added after account takeover;
9. A refresh token is replayed after rotation;
10. An admin modifies redirect URIs or signing keys without approval.

### Controls and Evidence

| Threat | Control | Required Evidence |
| --- | --- | --- |
| Password fallback abuse | Rate limit, breached password screening, MFA/step-up | Attack simulation and rate-limit tests |
| Magic link replay | Opaque single-use token, atomic consume, no GET side effect | Parallel replay test and email scanner test |
| Callback hijack | Verified HTTPS link, PKCE S256, state | Wrong scheme/state/verifier tests |
| Passkey replay | Challenge TTL, origin/RP ID validation, consume once | Replayed assertion test |
| Token audience confusion | Audience-specific tokens and strict validation | Wrong audience integration test |
| Recovery takeover | Independent proof, factor-change notifications | Recovery tabletop and audit |
| Refresh reuse | Rotation family and reuse detection | Reuse test and revocation evidence |
| Admin trust change | Dual approval, privileged MFA, immutable audit | Change audit and alert test |

### Review Outcome

The review concludes when each threat has a risk rating, control owner, test/evidence, and treatment decision. Unresolved issues are recorded as exceptions with expiry dates and compensating controls; do not mark a review as passed merely because the happy-path flow works.

## 24. Acceptance Test Suite for Authentication Threat Review

| Case | How to Test | Expected Result |
| --- | --- | --- |
| Scope completeness | Cross-check users/clients/services/flows | Enrollment, recovery, and admin flows are not missed |
| Asset inventory | Check credential/token/key/session inventory | Owners, classification, and lifecycle are defined |
| Trust boundary | Review data-flow diagrams | Every cross-boundary flow has sender, receiver, and validation |
| Attacker capability | Challenge assumptions about public/internal access | Assumptions have evidence or documented risk |
| Password attack | Simulate brute force/spraying/stuffing | Detection/prevention verified |
| Password storage | Inspect verifier configuration | Passwords are not plaintext or single fast hashes |
| Account enumeration | Compare responses/timing | Account state is not unnecessarily exposed |
| MFA enrollment | Attempt to add a factor on a weak session | Appropriate assurance is required |
| MFA replay | Reuse challenge/OTP per protocol | Rejected |
| MFA fatigue | Generate multiple push challenges | Rate limit/detection triggers |
| Passkey origin | Submit assertion from wrong origin | Server rejects |
| Passkey RP ID | Submit wrong RP ID hash | Server rejects |
| Passkey challenge | Reuse challenge | Server rejects |
| Passkey fallback | Bypass passkey via password/recovery | Fallback enforces assurance policy |
| Certificate trust | Use cert with wrong SAN/EKU/issuer | Service identity is rejected |
| API key rotation | Use old key after revocation | Provider rejects |
| OAuth redirect | Use unregistered redirect URI | Authorization server rejects |
| OIDC state | Mismatched callback state | Client rejects |
| OIDC nonce | Wrong ID token nonce | Client rejects |
| PKCE | Mismatched verifier | Token endpoint rejects |
| SAML replay | Submit already-used assertion ID | SP rejects |
| SAML signature | Modify attribute after signing | Signature validation fails |
| JWT signature | Modify payload or use non-allowlisted algorithm | Resource server rejects |
| JWT audience | Use token for another resource | Resource server rejects |
| JWT issuer | Use token from untrusted issuer | Resource server rejects |
| JWKS lookup | Token points to untrusted key URL | Verifier does not fetch arbitrary URL |
| Token replay | Reuse proof/token per replay policy | Detected or blocked |
| Refresh reuse | Use rotated refresh token | Token family handled per policy |
| Session fixation | Retain pre-login session ID | Session ID is rotated |
| Logout/revoke | Reuse session after logout | Server rejects |
| Recovery abuse | Use old/consumed recovery token | Rejected |
| Account linking | Link different subject/issuer without proof | Not automatically linked |
| Tenant isolation | Modify tenant claim/reference | Cross-tenant access rejected |
| Admin control plane | Modify redirect URI/signing key | Approval/audit/alert triggers |
| Logging | Send marker secret in request | Marker does not appear in logs/traces |
| Risk register | Inspect threat records | Owner, rating, control, and treatment exist |
| Exception expiry | Reach exception expiration date | Review/escalation triggers |
| Evidence traceability | Pick a threat and trace to test | Link exists: threat → control → test → evidence |

Testing must be based on architecture-specific threat scenarios. An “HTTP 401” or “unit test pass” result is insufficient unless it proves the request creates no unintended sessions, tokens, side effects, or privileges.

## 25. Authentication Threat Review Checklist

- **Scope:** Have applications, users, tenants, clients, environments, and dependencies been defined?
- **Assets:** Do credentials, factors, keys, tokens, sessions, policies, trust metadata, and audit evidence have owners?
- **Actors:** Have attacker capabilities, insiders, compromised devices/workloads, and external IdPs been modeled?
- **Trust boundary:** Have browser, mobile, gateway, IdP, resource server, KMS, recovery, and logging flows been diagrammed?
- **Lifecycle:** Have registration, login, MFA, token, session, recovery, service identity, and admin paths all been reviewed?
- **Threat identification:** Are STRIDE, abuse cases, and attacker journeys included?
- **Risk:** Are likelihood, impact, exposure, privilege, confidence, and blast radius recorded?
- **Controls:** Are preventive, detective, and response controls mapped for each threat?
- **Protocol:** Are issuer, audience, redirect, state, nonce, PKCE, signature, expiry, and replay checked?
- **Credential:** Do enrollment, storage, rotation, revocation, and recovery have policies?
- **Session:** Have fixation, theft, CSRF, timeouts, logout, and revocation been evaluated?
- **Privacy:** Are sensitive claims, tokens, logs, caches, and retention minimized?
- **Availability:** Do dependency outages and degraded modes avoid bypassing authentication?
- **Evidence:** Does each control have a verifying test, config, or artifact?
- **Ownership:** Do threats, controls, and remediations have owners and due dates?
- **Exception:** Do residual risks have an approver, rationale, compensating controls, and expiry?
- **Re-review:** Are triggers defined for architecture, threat, or incident changes?

### Self-Check Questions

1. Why must an authentication threat review include recovery and enrollment?
2. How does a trust boundary differ from a network boundary?
3. Which threat categories does STRIDE help uncover in an identity system?
4. Why must you model an attacker who already possesses a valid credential?
5. How do you distinguish a control on paper from a verified control?
6. Why does a signing-key compromise have a larger blast radius than a single leaked password?
7. Why must passkey fallbacks and recovery be reviewed alongside the primary flow?
8. Under what circumstances can a low risk score be overridden?
9. What evidence proves a resource server validates the audience?
10. Which fields are required for risk acceptance, and when must it expire?

## Conclusion

**An authentication threat review is the systematic examination of how an attacker can spoof identities, compromise credentials, abuse tokens/sessions, or alter trust.** Reviews start with scope, assets, actors, and trust boundaries; continue with threat scenarios across the entire lifecycle; and then assess likelihood, impact, exposure, privilege, and blast radius. Each threat must be linked to preventive, detective, and response controls, along with security requirements and test evidence. Passwords, MFA, passkeys, certificates, federation, tokens, sessions, recovery, and the administrative control plane must all be examined as potential paths to grant or maintain access. Review results only deliver value when risk owners, remediations, exceptions, and expiries are clearly documented, and critical controls are verified through actual tests or evidence.
