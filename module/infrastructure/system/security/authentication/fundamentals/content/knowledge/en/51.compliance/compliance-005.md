# Strong authentication requirement — Defining and meeting strong authentication requirements

A banking system lets users view balances using a password, yet requires additional authentication before transferring funds to a new beneficiary. An administrative portal mandates a passkey or security key for privileged accounts, whereas an internal application relies solely on passwords and SMS codes for every operation. All three systems have login flows, yet the assurance levels they must achieve differ. If an organization writes only vague requirements such as "MFA must be enabled" without defining the threat model, authenticator types, enforcement scope, recovery, and verification methods, the implementation may remain vulnerable to phishing, replay, or session hijacking.

**Strong authentication requirements** are the set of technical and operational requirements specifying the level of confidence needed when a user or workload proves its identity. These requirements must clarify which principals require authentication, before which actions, using which factors or authenticators, against which attack classes, when re-authentication is required, and what evidence proves the system meets them. Strong authentication is not merely increasing password complexity or toggling an MFA setting; it is an assurance decision grounded in asset value, compromise impact, trust boundaries, and recoverability.

This lesson belongs to the **Compliance** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** course. Its content connects strong authentication requirements with credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery. Learners will understand how to model trust boundaries, prevent phishing, replay, and login abuse; and how to translate policy or regulatory requirements into architectures, controls, and verifiable audit evidence.

## 1. Learning outcomes

After this lesson, learners can:

- Explain strong authentication and distinguish it from password policies or an MFA checkbox.
- Translate legal requirements, standards, and internal policies into implementable and testable controls.
- Determine appropriate assurance levels by account type, asset, action, and threat model.
- Distinguish authentication factors, authenticators, credentials, and authentication evidence.
- Evaluate phishing resistance, replay resistance, credential theft resistance, and MFA fatigue resistance of each method.
- Select passkeys, security keys, certificates, TOTP, or fallback methods based on risk.
- Design step-up authentication for sensitive actions and sessions with changing trust levels.
- Cover enrollment, replacement, recovery, revocation, and the authenticator lifecycle.
- Define requirements for privileged accounts, workload identities, and service-to-service authentication.
- Design audit evidence, monitoring, and test cases demonstrating compliance.
- Identify exceptions, fallbacks, and limitations that must be approved, tracked, and expired.

## 2. What does strong authentication mean?

Authentication answers the question: "Has the interacting principal proven control over the credential bound to that identity?" Strong authentication requires evidence trustworthy enough for the transaction's risk level. A strong mechanism must consider:

- **Authenticator strength:** how hard the credential is to guess, copy, or forge.
- **Factor count and independence:** whether factors are genuinely distinct or depend on the same device/secret.
- **Phishing resistance:** whether an attacker can relay challenge/response to a spoofed service.
- **Replay resistance:** whether a previously used proof can be replayed.
- **Binding:** whether the credential is bound to the exact origin, audience, transaction, device, or workload.
- **Lifecycle:** whether enrollment, recovery, reset, rotation, and revocation preserve the assurance level.
- **Session assurance:** after login, whether sessions/tokens maintain appropriate trust and time bounds.
- **Operational capability:** whether the system monitors, handles exceptions, and verifies enforcement.

A long, unique password can reduce guessing or credential stuffing risks, yet a password typed into a spoofed website can still be stolen. OTP-based MFA adds a second factor, yet OTP codes can still be phished or relayed within their validity window. Passkeys/WebAuthn provide origin binding and public-key proofs, thereby resisting phishing more effectively in properly implemented flows.

### 2.1. Strong authentication does not mean frequent authentication

Forcing users to enter a password on every page does not automatically increase assurance. It can degrade user experience, drive users toward weak passwords, or make them more susceptible to phishing. Define when authentication happens, authentication freshness, actions requiring step-up, and how subsequent sessions are protected.

### 2.2. Authentication differs from authorization

A user may be strongly authenticated yet still lack permission to view another tenant's data or perform administrative operations. Authentication verifies the principal; authorization decides what the principal may do on which resources. Compliance must inspect both when regulations require access control.

### 2.3. Strong authentication is an end-to-end flow property

A strong passkey cannot rescue a system if an attacker can invoke weak email recovery, enroll a new authenticator via a stale session, or change a phone number without step-up. Evaluate from enrollment through credential revocation, not just the login screen.

## 3. From compliance requirements to verifiable controls

Organizations typically receive requirements from multiple sources:

- Laws, industry regulations, or contractual obligations.
- Security standards and frameworks.
- Internal IAM, access control, and privileged access policies.
- Customer, partner, or vendor requirements.
- Threat models, risk assessments, and audit findings.

Do not turn a policy sentence verbatim into a configuration checkbox. Decompose the requirement into answerable questions:

1. Which principals are in scope: end users, employees, administrators, partners, or workloads?
2. Which actions require this authentication level: login, data access, payments, credential changes, or administration?
3. What assurance level must be achieved and based on which risks?
4. Which methods are allowed, prohibited, or restricted to fallback only?
5. Are phishing resistance, replay resistance, device verification, or transaction binding required?
6. When is re-authentication or step-up required?
7. Do recovery, support overrides, and exceptions meet the same assurance level?
8. What evidence proves the control is enabled, operating, and monitored?

### 3.1. Traceability matrix

A traceability matrix links requirement sources to design, implementation, and evidence:

| Requirement source | Interpreted requirement | Implemented control | Verification evidence |
| --- | --- | --- | --- |
| Internal policy | Admins must use phishing-resistant authentication | Mandatory passkey or security key for admins | Policy export, enrollment inventory, login events, negative tests |
| Transaction regulation | High-risk transactions require appropriate authentication | Step-up and transaction confirmation | Flow specification, transaction logs, test evidence |
| Assurance standard | Credentials and sessions must meet a defined assurance level | Authenticator policy, session lifetime, recovery controls | Assessment, configuration, test report |
| Partner contract | Service-to-service must mutually authenticate | mTLS and workload identity | Certificate inventory, trust policy, connection tests |
| Audit finding | Revocation must propagate to all resource servers within SLA | Revocation events, cache invalidation, validator checks | Propagation metrics, revocation tests, audit records |

Every requirement needs an owner, scope, effective date, measurement method, and exception-handling workflow. If a requirement lacks tests or evidence, do not mark it complete merely because a configuration setting was created.

### 3.2. Do not self-infer legal obligations

A technical standard does not automatically apply to every organization or transaction. Jurisdiction, service type, organizational role, data scope, contracts, and standard versions must be determined. Legal/compliance teams confirm obligations; security and engineering teams translate obligations into controls. This lesson provides design methodology and does not replace legal assessment for a specific industry or market.

## 4. Authentication assurance levels and selection

Assurance levels should scale with the impact of credential compromise:

| Usage tier | Example | Typically suitable control direction |
| --- | --- | --- |
| Low risk | Public content, non-sensitive preferences | Bounded session, baseline password/passkey policy |
| Medium risk | Personal data, order history | Appropriate MFA, session timeouts, device/risk signals |
| High risk | Changing email/phone, adding authenticators, payments | Phishing-resistant MFA or strong step-up, transaction binding, notifications |
| Very high risk | System administration, trust root changes, signing critical transactions | Hardware-backed authenticators, privileged access controls, dual control when needed, strict auditing |

This is an illustrative classification model. Organizations must define concrete assurance levels rather than assigning a "high" label without measurable criteria.

### 4.1. Referencing assurance models

NIST Digital Identity Guidelines use Authentication Assurance Levels (AAL) to describe the assurance level of the authentication process. When applying them, select the exact guideline version and profile appropriate for the system:

- AAL 1 represents basic assurance; a single factor may suffice depending on requirements.
- AAL 2 requires multi-factor authentication under the standard's conditions and includes requirements on selecting phishing-resistant methods.
- AAL 3 targets higher assurance, with phishing-resistant cryptographic authenticators and stricter key/device bindings.

Do not treat AAL as a marketing label for a method. Map against the applicable NIST version, authenticator types, verifier requirements, lifecycle, recovery, and session controls. Other industries or compliance programs may use their own assurance models.

### 4.2. Identity proofing assurance differs from authentication

Identity proofing verifies who a person is when creating or recovering an identity. Authentication verifies the current accessor controls an authenticator bound to the identity. A thoroughly proofed account can still be compromised if its authenticator is weak; conversely, a strong passkey does not prove initial identity attributes were properly proofed.

## 5. Authentication factors and authenticators

Three common factor categories:

- **Knowledge:** something the user knows, such as a password or PIN.
- **Possession:** something the user has, such as a security key, a device holding a private key, or an authenticator app.
- **Inherence:** biometric characteristics, such as a fingerprint or face.

A biometric factor typically unlocks a private key locally inside the authenticator; the server should not receive raw biometric templates. Biometrics can improve convenience and protect local operations, but are not secrets that can be rotated like passwords.

### 5.1. MFA requires two independent factors

Two steps do not necessarily constitute two factors. A password and security questions are both knowledge. A password and an OTP app can be two factors if the OTP is generated on an independent possession authenticator under an appropriate model. A password and a PIN unlocking the same device do not automatically form two independent factors.

Evaluating independence requires examining storage location, transmission channel, an attacker's ability to compromise both, and how the verifier validates them. If the same malware can steal the password and control the authenticator, practical independence may be lower than the paper design.

### 5.2. Authenticators and credentials

An authenticator is the device/software performing authentication; a credential is the data or key bound to an account. Examples:

| Authenticator | Credential/proof | Risks to consider |
| --- | --- | --- |
| Password manager/browser | Password | Phishing, reuse, malware, autofill origin |
| TOTP app | Shared secret and time-based code | Phishing/relay, seed backup, clock skew |
| Push app | Device registration and approval proof | MFA fatigue, push interception, device compromise |
| FIDO2 security key | Private key and signed challenge | Device loss, enrollment/recovery, key protection |
| Synced passkey | Private key synced across an ecosystem | Cloud account/device recovery and sync security |
| Client certificate | Private key and certificate chain | Key export, CA compromise, revocation |
| Workload identity agent | Short-lived SVID/token/certificate | Runtime compromise, attestation trust, token theft |

## 6. Comparing methods by attack resistance

| Method | MFA? | Phishing resistance | Replay resistance | Notes |
| --- | --- | --- | --- | --- |
| Password | No | Low | Low if password is exposed | Requires KDF, blocklists, rate limits, and reuse prevention |
| SMS OTP | May be a possession factor per profile | Low | Time-limited code, yet relayable | SIM swap, SS7, and phishing |
| Email OTP | Depends on trust model | Low | Replayable within window if not consumed | Email account can become a recovery single point |
| TOTP | Can serve as MFA | Low to medium | One-time window and consumption policy must be clear | Vulnerable to real-time phishing/relay |
| Push approval | Can serve as MFA | Low to medium depending on design | Challenge binding and number matching reduce replay | MFA fatigue |
| FIDO2/passkey | Can satisfy MFA depending on authenticator/UV | High with proper origin binding | Challenge-response, one-time challenge | Depends on RP ID, origin, user verification, and lifecycle |
| Client certificate/mTLS | Cryptographic client/workload auth | High with proper private keys and trust | TLS handshake/protocol nonce prevents replay by design | Requires PKI, key protection, and revocation |

No single ranking applies to every system. Assurance depends on implementation, devices, key storage, enrollment, recovery, sessions, and threat model. For example, a passkey enrolled through weak recovery can be added by an attacker; a certificate issued by a compromised CA may no longer be trustworthy.

## 7. Phishing-resistant authentication

Phishing-resistant authentication binds the proof to the intended verifier/origin or authentication channel, making it difficult for an attacker to relay proofs from a spoofed site to the legitimate site.

### 7.1. Passkeys and WebAuthn

In WebAuthn:

1. The relying party generates a random challenge.
2. The browser invokes the authenticator with the RP ID/origin context.
3. The authenticator requires user presence/verification per policy.
4. The authenticator signs data containing the challenge and context using the private key.
5. The server verifies the signature, challenge, origin, RP ID hash, credential, and user verification.

Origin binding prevents a phishing page on a different domain from simply asking the authenticator to produce a valid assertion for the real domain. Still, verify exact RP ID/origin matching, challenge freshness, credential binding, and recovery flows.

### 7.2. Security keys and synced passkeys

Hardware security keys typically keep private keys inside dedicated hardware; synced passkeys may sync across a device ecosystem. Both can provide phishing resistance when implemented properly, yet their key protection models, recovery paths, and loss characteristics differ. Policies for admins or high-privilege accounts may require hardware-backed authenticators or non-exportable keys.

### 7.3. Do not call OTP phishing-resistant

OTP can stop certain password-only compromises, yet an attacker can set up an intermediary proxy to capture both the password and OTP and relay them immediately to the real service. If compliance requires phishing resistance, select a method meeting the definition in the applicable profile/standard, rather than inferring it from having two factors.

## 8. Defining requirements by account type and action

A good policy does not merely state "MFA required." It must specify principal, action, authenticator, assurance, freshness, recovery, and exceptions.

### 8.1. Illustrative policy matrix

| Principal/action | Suggested authentication requirement | Additional controls |
| --- | --- | --- |
| Regular user login | Password + MFA or passkey per risk tier | Rate limits, session lifetime, breached credential checks |
| User viewing sensitive data | Sufficiently fresh authentication and factor per policy | Tenant/resource authorization |
| Changing recovery email/phone | Step-up using a registered strong authenticator | Notifications to old and new channels, hold if risky |
| Adding/removing passkey or MFA | Sufficiently strong re-authentication | Auditing, confirmation, and revoking risky sessions |
| Payment/new beneficiary | Step-up and transaction confirmation | Amount/recipient binding, risk checks |
| Employee accessing internal systems | MFA; phishing-resistant for sensitive groups | Device posture, conditional access |
| Privileged administrator | Phishing-resistant MFA, hardware-backed when needed | PAM, just-in-time access, approval, session recording |
| Service-to-service | Workload identity and mTLS or token federation | Narrow audience/scope, short-lived credentials, rotation |
| CI/CD production deploy | Federated workload identity | Subject/branch/environment constraints, approval |

This is a starting template, not a universal legal obligation table. Organizations must tailor it according to risk assessments, data types, regulations, and technical capabilities.

### 8.2. Step-up authentication

Step-up demands stronger evidence when risk or sensitivity increases. Examples:

- New login from an unknown device.
- Changing email, phone, password, or authenticators.
- Creating API keys, certificates, or OAuth clients.
- Large data exports.
- Transferring funds or adding beneficiaries.
- Changing roles, policies, signing keys, or trust relationships.

Step-up must bind to a specific action and freshness window. A recently completed MFA challenge should not automatically authorize every subsequent operation indefinitely.

## 9. Authentication freshness and session assurance

Post-login sessions typically outlive the initial proof. If a sensitive action checks only a session cookie, the system may rely on a stale authentication event.

### Requirements to define

- Time of most recent authentication.
- Authenticator/factors used.
- Whether phishing-resistant proof was provided.
- Whether user verification/step-up was completed.
- Session idle timeout and absolute lifetime.
- Whether re-authentication is required after credential changes or risk events.
- How downstream tokens/sessions are invalidated upon logout/revocation.

In OIDC, claims such as `auth_time` and `acr` can represent authentication time/level per profile. Do not trust `acr` merely because a token contains an arbitrary string; issuers and semantics must be configured. Resource servers must map assurance levels to internal policy.

### 9.1. Session rotation and fixation

After login or step-up, session identifiers must be rotated architecturally to prevent session fixation. Pre-auth sessions may only complete authentication; they must not access resources requiring a full session. Cookies need appropriate `Secure`, `HttpOnly`, and `SameSite` attributes; CSRF protection remains necessary for cookie-authenticated requests.

### 9.2. Token lifetime and revocation

Short-lived access tokens shrink the abuse window, but do not replace revocation. Self-contained JWTs can remain valid until expiry if resource servers do not check revocation state. Define introspection, denylists, session epochs, or TTLs and document SLAs for each resource server.

## 10. Enrollment, replacement, and recovery must preserve assurance

A system might require a passkey at login yet allow adding a new passkey using only an email link. In that case, an attacker compromising email can enroll their own authenticator and maintain access. Enrollment and recovery are part of authentication assurance.

### 10.1. Enrollment

- Verify the current user at an appropriate level before adding an authenticator.
- Bind the credential to the right principal and origin/RP ID.
- Verify the new authenticator before marking it active.
- Notify via verified contact channels when a credential is added.
- Audit actor, device/reference, timestamp, and policy decision.
- Never display enrollment secrets after completion.

### 10.2. Replacement and lost devices

- Collect independent evidence commensurate with account value.
- Revoke the lost authenticator/credential.
- Evaluate sessions and tokens on the lost device.
- Issue the new authenticator and verify proof-of-control.
- Send notifications and apply holds/step-up for risky actions if needed.

### 10.3. Recovery

Recovery should not be weaker than the assurance it restores. Multiple independent proofs, identity proofing, pre-issued recovery codes, support review, or notification delays may be used depending on risk. Do not allow support agents to bypass policy without dual control, approval, and auditing.

### 10.4. Fallback

Fallbacks such as SMS, email OTP, or security questions can lower overall assurance. If retained for accessibility or compatibility:

- Specify permitted user groups and cases.
- Restrict actions allowed after fallback.
- Add risk checks and notifications.
- Monitor usage rates and abuse.
- Maintain a deprecation roadmap if no longer suitable.
- Do not advertise a flow with weak fallbacks as phishing-resistant end-to-end.

## 11. Privileged accounts and workload authentication

### 11.1. Privileged users

Admin accounts have a large blast radius and require dedicated controls:

- Phishing-resistant MFA.
- Hardware-backed authenticators when required by the threat model.
- Admin accounts separated from daily email/web accounts.
- Just-in-time elevation and short privilege durations.
- Approval/dual control for changes to trust roots, signing keys, or critical policies.
- Re-authentication before privileged operations.
- Session monitoring, immutable auditing, and controlled emergency access.

### 11.2. Workload identity

Workloads do not have humans typing OTPs each time. Strong service-to-service authentication typically relies on:

- Workload identities issued by a trusted authority.
- Runtime attestation or managed identity/federation.
- Certificates/mTLS or short-lived tokens with narrow audiences.
- Protected private keys and automated rotation.
- Least-privilege scopes/roles separated by service and environment.
- Revocation and checking stale credentials at every validator.

Do not use employee passwords or shared API keys as long-term service identities. A strongly authenticated workload still requires separate authorization per resource/action.

## 12. Compliance mapping: from requirements to evidence

Compliance requires more than a control existing; the organization must prove it is properly deployed, continuously operated, and exceptions are managed.

### 12.1. Design evidence

- Risk assessment and threat model.
- Authentication policies by principal/action.
- Lists of accepted and prohibited authenticators.
- Session, token, recovery, and revocation requirements.
- Trust boundaries and data flows.
- Mappings from standard/policy clauses to controls.

### 12.2. Implementation evidence

- IdP, MFA policy, and conditional access configurations.
- Passkey/security key enrollment coverage.
- Certificate inventory, issuer/CA trust, and rotation configs.
- Workload identity/federation trust policies.
- Session/token lifetimes and revocation settings.
- API authorization policies and audience/scope mappings.

### 12.3. Operational evidence

- Login/MFA/step-up audit events.
- Alert and incident records.
- Revocation propagation measurements.
- Access reviews and exception registers.
- Test reports, CI release gates, and regression evidence.
- Training/support procedures and recovery drills.

### 12.4. Evidence must have provenance

A configuration screenshot does not prove runtime actually rejects weak credentials. Combine configuration with live tests, audit events, sample verification, and owner attestation. Evidence needs timestamps, environment, version, source, integrity, and appropriate access controls.

## 13. Managing exceptions and compensating controls

Some legacy systems or users with accessibility needs cannot immediately adopt the strongest method. Exceptions must be managed as time-bound risks:

- Specific business justification and scope.
- Exempted principals, applications, tenants, and actions.
- Risk assessment and authorized approver.
- Start/end dates and review date.
- Compensating controls such as network restrictions, transaction caps, dual approval, or enhanced monitoring.
- Accountable owner and remediation plan.
- Exception usage evidence and policy violation events.

Do not create permanent allowlists for privileged accounts merely because an authenticator is incompatible. Do not let fallbacks automatically apply to all users during a provider outage.

### 13.1. Break-glass accounts

Emergency accounts may be needed to recover systems if an IdP or MFA provider fails. They must be restricted, independently credential-protected, governed in usage, immediately alerted when used, rotated after every use, and periodically tested. Break-glass is not a daily login path.

## 14. Threat model and common implementation mistakes

| Mistake/threat | Why it weakens authentication | Control |
| --- | --- | --- |
| MFA checkbox with weak factors | Fails to assess independence or phishing resistance | Define authenticator profiles and threat models |
| Unrestricted SMS/email fallback | Attacker bypasses strong methods | Restrict fallbacks, add risk checks and action scoping |
| Recovery weaker than login | Attacker resets or adds new factors | Proofing, step-up, notifications, and delays |
| Overly long sessions | Compromised credentials have a large abuse window | Idle/absolute timeouts, re-auth, and revocation |
| Unchecked audience | Valid token used on the wrong resource | Audience validation at every API |
| OTP phishing | Attacker relays codes within validity window | Passkeys/security keys, origin binding |
| MFA fatigue | Users pressured into approving | Number matching, challenge limits, phishing-resistant MFA |
| Challenge replay | Old proof reused | Nonce, one-time consumption, and replay cache |
| Support override | Social engineering support to bypass factors | Dual control, verification, and auditing |
| Admins using regular accounts | Regular session/phishing compromises high privileges | Separate admin identities, PAM, and step-up |
| Shared workload secrets | Secrets copied across multiple services | Workload identity, mTLS/federation, short-lived credentials |
| Revocation not propagated | Old credentials remain accepted | Validator inventory, SLAs, and verification tests |
| Unverified enrollment | Attacker binds their own authenticator | Re-authentication and proof-of-control |
| Biometrics treated as rotatable secrets | Biometrics cannot be reset like passwords | Protect local templates/keys; maintain secure recovery credentials |

## 15. Reference architecture for strong authentication

~~~mermaid
flowchart TD
    U[User or workload] --> P[Policy decision]
    P --> R[Risk and assurance requirement]
    R --> A[Approved authenticator]
    A --> V[Verifier / identity provider]
    V --> C[Credential and session issuance]
    C --> Z[Authorization policy]
    Z --> X[Protected resource]
    V --> L[(Audit and security events)]
    C --> L
    Z --> L
    L --> M[Monitoring and compliance evidence]
    P --> E[Enrollment / recovery policy]
    E --> A
    M --> Q[Review, incident and exception management]
~~~

### Decision points

1. Policy defines principal, action, risk tier, and assurance requirement.
2. Risk engine may require step-up or deny based on context.
3. Authenticators can only be selected from the policy-approved list.
4. Verifier checks proof, origin, challenge, issuer, audience, and lifecycle state.
5. Sessions/tokens are issued with appropriate lifetimes and assurance context.
6. Authorization checks action/resource/tenant independently of authentication.
7. Auditing/monitoring records decisions, methods, and references without secrets.
8. Enrollment/recovery must follow the same trust model with reviews/exceptions.

## 16. Pseudocode: evaluating authentication requirements before an action

Conceptual example for policy evaluation. This is not a standard API:

~~~ts
async function evaluateStrongAuthentication(context, action) {
  const requirement = policy.forAction({
    principalType: context.principalType,
    role: context.role,
    resource: action.resource,
    operation: action.name,
    tenant: context.tenant
  });

  if (!context.authenticated) {
    return { decision: "DENY", reason: "AUTHENTICATION_REQUIRED" };
  }

  if (!requirement.allowedAuthenticators.includes(context.authenticatorType)) {
    return { decision: "STEP_UP", reason: "AUTHENTICATOR_NOT_ALLOWED" };
  }

  if (context.authenticationAgeSeconds > requirement.maxAuthAgeSeconds) {
    return { decision: "STEP_UP", reason: "AUTHENTICATION_TOO_OLD" };
  }

  if (requirement.phishingResistant && !context.phishingResistant) {
    return { decision: "STEP_UP", reason: "PHISHING_RESISTANCE_REQUIRED" };
  }

  if (requirement.userVerification && !context.userVerified) {
    return { decision: "STEP_UP", reason: "USER_VERIFICATION_REQUIRED" };
  }

  if (context.credentialRevoked || context.sessionRevoked) {
    return { decision: "DENY", reason: "CREDENTIAL_REVOKED" };
  }

  return { decision: "ALLOW", assuranceProfile: requirement.profileId };
}
~~~

In real implementations:

- Context must come from a trusted verifier/session store, never client-asserted authenticator types or assurance levels.
- Policies must be versioned and enforced consistently at resource servers.
- Validate issuer/audience/signature/expiry and revocation before trusting claims.
- Authentication `ALLOW` does not replace resource/action authorization.
- `STEP_UP` must generate a fresh challenge bound to the action/session and consume it once.
- Auditing records policy version, decision, and reason category, never credential secrets.

## 17. Acceptance criteria and testing

| Scenario | Expected result |
| --- | --- |
| User in mandatory MFA group has only password | Do not issue full session; require enrollment/step-up per policy |
| Admin uses non-phishing-resistant method | Deny or require an approved authenticator |
| OTP phished/relayed in threat model | Control assessed as failing phishing-resistant requirement |
| Wrong passkey origin/RP ID | Assertion rejected |
| Used or expired challenge | Replay/expired proof rejected |
| Revoked authenticator | No new session/token issued |
| Recovery via weak channel | Do not elevate to full assurance outside policy |
| Adding passkey without re-authentication | Reject or require step-up |
| Step-up older than freshness window | Require re-authentication |
| Token with valid signature but wrong audience | Resource server rejects |
| Revoked JWT still cached active | Propagation test detects and brings validator to deny state within SLA |
| Admin modifies trust root | Require phishing-resistant authentication and approval per policy |
| Workload calls internal API | Verify workload identity/mTLS and narrow scope |
| Identity provider outage | Do not fail-open; apply fail-closed or controlled break-glass |
| Break-glass account used | Alert, audit, review, and rotate after use |
| Expired exception | Policy stops exempting or requires approved renewal |
| New credential enrolled | Proof-of-control, audit, and notification |
| Old credential revoked | Related validators reject old credential within SLA |
| Evidence export | Includes policy version, timestamp, source, integrity, and owner |
| Public error on failed login | Does not reveal account existence or authenticator inventory |

### Operational and compliance metrics

Track the share of principals meeting authenticator profiles, share of admins using phishing-resistant MFA, active fallbacks/exceptions, step-up success/failure rates, recovery method changes, revocation propagation lag, credential inventory coverage, regression test counts, credential-related incidents, and exception ages. Slice by tenant, role, and environment while avoiding PII or secrets in metric labels.

## 18. Real-world scenario: raising authentication assurance for payment operations

An application lets users view orders with a regular session. When adding a beneficiary or transferring funds above a threshold, the organization wants stronger authentication.

### Design

1. Identify high-risk actions and in-scope principals.
2. Select an appropriate phishing-resistant authenticator, such as a passkey/security key per accepted profile.
3. Require recent re-authentication close to the transaction and bind the proof to transaction context.
4. Clearly display beneficiary, amount, and confirmation details.
5. Resource server checks session freshness, assurance context, audience, and authorization.
6. If calling downstream delegated services, downstream tokens have narrow scopes and explicit actor/subject.
7. Record audit events with policy version, authenticator class, transaction reference, and outcome.
8. If the user loses an authenticator, recovery requires commensurate proofing; never silently downgrade to unrestricted email OTP.
9. Afterward, sessions continue under timeout/revocation policies.

### Testing

- Password-only sessions cannot perform high-risk actions.
- Relayed OTP is not accepted as phishing-resistant proof.
- Expired or replayed step-up challenges are rejected.
- Changing transaction amount/beneficiary after signing/confirmation must require a new proof.
- Users lacking permission on an account/tenant are still denied by authorization despite strong authentication.
- Weak recovery cannot automatically re-grant full payment capabilities.

## 19. Self-check exercise

An organization has a customer web app, an employee portal, an admin console, and several internal services. Currently all use passwords and SMS OTP. The organization wants to meet strong authentication requirements for financial transactions, personal data, and administrative operations.

Tasks:

1. Classify principals and actions by risk level.
2. Write concrete requirements for login, step-up, session freshness, enrollment, and recovery.
3. Choose suitable methods for customers, employees, admins, and workloads.
4. Explain why SMS/TOTP do not inherently satisfy phishing-resistant requirements.
5. Design policies for adding passkeys, changing recovery channels, and new-beneficiary transactions.
6. Define controls for service-to-service and CI/CD workloads.
7. Build a traceability matrix from policy to configuration, tests, and audit evidence.
8. Design an exception register and break-glass procedure.
9. Write test cases proving weak credentials/fallbacks cannot bypass policy.

**Evaluation hints:** A strong solution must specify scope, assurance, authenticator profiles, phishing/replay resistance, session/recovery lifecycles, independent authorization, time-bound exceptions, and verifiable evidence. Do not merely write "enable MFA" without acceptance criteria and measurement.

---

**Key takeaway:** strong authentication requirements must clearly describe **who**, **performing which action**, **needing what assurance**, **using which authenticator**, **resisting which threats**, **when to re-authenticate**, and **what evidence proves compliance**. Evaluate the entire lifecycle from enrollment through recovery/revocation; prioritize phishing-resistant methods for high risk; keep authentication separate from authorization; control sessions, tokens, and workloads; and govern fallbacks/exceptions with time bounds. A single MFA checkbox or standalone login setting does not prove end-to-end flow compliance.
