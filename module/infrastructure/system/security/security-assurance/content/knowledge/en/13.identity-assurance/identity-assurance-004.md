# MFA in Identity Assurance: Multi-Factor Authentication and Identity Assurance Evidence

## Learning objectives

After this lesson, learners will be able to:

1. Explain **Multi-Factor Authentication (MFA)**, distinguish authentication factors from login steps, and distinguish authentication from **initial identity proofing, authorization, and session management**.
2. Evaluate methods such as **password + TOTP, SMS OTP, push notifications, security keys, FIDO2/WebAuthn, and passkeys**, especially regarding **phishing resistance**, code theft, recovery abuse, and device trust.
3. Establish MFA requirements based on **assets, identities, risk levels, environments, and sensitive actions**; design initial MFA, *reauthentication*, and **step-up authentication**.
4. Design the authenticator lifecycle: **registration, account binding, adding/replacing devices, revocation, recovery, emergency access, and offboarding**.
5. Identify control bypasses from **SSO/federation, legacy apps, APIs, mobile clients, service accounts, admin accounts, and helpdesk paths**.
6. Translate security objectives into **security requirements → controls → test cases → audit evidence**, distinguishing a control's presence from its operating effectiveness.
7. Manage **exceptions, residual risk, anomaly detection, account incidents, and continuous monitoring** with clear accountability.

In the **SECURITY_SECURITY_ASSURANCE** module, the question is not just "Is MFA turned on?" but **which accounts and actions does MFA protect, against which attack types, on which system build, with what lifecycle and recovery paths; and what evidence proves the requirements are functioning**. This is how risk assessment, security controls, testing, auditing, and remediation connect to organize a continuous security assurance program.

## 1. What is MFA and where does it fit in Identity Assurance?

**MFA (Multi-Factor Authentication)** is a method of authenticating a subject using evidence from **at least two independent factor categories according to the designed mechanism**. Its goal is to reduce an attacker's ability to log in merely by stealing or guessing one type of secret.

Three familiar factor categories:

| Category | Meaning | Examples | Notes |
|---|---|---|---|
| **Knowledge** – something you know | Secret the user knows | Password, contextually used PIN | Two passwords still belong to the same factor category |
| **Possession** – something you have/control | Evidence of controlling a device or key | Security key, device holding a private key, authenticator app | Must verify possession, not merely enter a device name |
| **Inherence** – biometric characteristic | User trait | Fingerprint, face through an appropriate authentication device | Sensor quality, anti-spoofing, and verification mechanisms are critical |

For example, **password + TOTP** can form MFA because it combines a memorized secret with proof of controlling the OTP device/seed. **Password + security questions** is not multi-factor if both are knowledge factors; prompting across two screens does not turn it into MFA either.

A **multi-factor authenticator** can combine two categories within **a single interaction**. For example, a passkey/WebAuthn credential holds a private key on the authenticator alongside **user verification** on the device (PIN or biometrics, when required and properly confirmed). Two separate popups are not inherently needed for MFA; conversely, **if only *user presence* is checked without requiring user verification**, do not assert that two-factor requirements were met.

### 1.1. MFA does not equal full "Identity assurance"

Identity assurance is broader than a login step:

| Concept | Question to answer | Example |
|---|---|---|
| **Identity proofing / enrollment** | When creating the identity, what does the organization know about the person bound to the account? | Matching personnel against approved records, verifying registrant |
| **Authentication** | Does the accessing subject control an authenticator bound to the account? | Passkey, password + OTP, security key |
| **Authentication assurance** | What is the assurance level of the authentication mechanism and process? | Requiring MFA and phishing resistance for sensitive actions |
| **Federation** | By what protocol does an application rely on identity assertions from an IdP? | OIDC/SAML, verified tokens/assertions |
| **Authorization** | Is the authenticated subject permitted to perform **this action on this resource**? | Only viewing invoices belonging to their own tenant |
| **Session management** | After login, how are sessions/tokens protected, refreshed, and revoked? | Session lifetimes, anti-hijacking, reauth |
| **Lifecycle** | Who provisions/revokes identities, devices, and privileges across the full lifecycle? | Departures, lost devices, staff changes, account recovery |

Many systems use the terms **IAL (Identity Assurance Level), AAL (Authenticator Assurance Level), and FAL (Federation Assurance Level)** from digital identity literature. They describe **three distinct aspects**: initial identity verification level, authentication level, and assurance of exchanging info via federation. Never infer that having MFA achieves a particular IAL/FAL level. When citing specific levels from external standards, the organization must identify the **standard edition, all conditions, and scope of applicability**.

### 1.2. Which scenarios does MFA address?

MFA is generally helpful against:

- **Credential stuffing/password reuse:** Passwords leaked from other services are insufficient to complete authentication.
- **Password guessing/brute force:** An attacker who guesses a password still needs evidence from another factor.
- **Certain account takeover attacks:** When attackers lack the appropriate authentication device or key.
- **Admin privilege abuse based on leaked passwords:** Raises barriers for new login sessions.

However, MFA **does not automatically prevent**:

- **Real-time reverse-proxy phishing** capturing OTP codes or victim session cookies.
- **Session/token hijacking after issuance**, especially when attackers do not need to re-authenticate.
- **Device compromise** capable of manipulating an authenticated session.
- **Weak account recovery:** Helpdesk removing MFA for an impersonator.
- **Broken authorization:** Legitimately authenticated users accessing another tenant's objects.
- **Wrongful business actions or collusion:** Two legitimately logged-in individuals colluding in an illicit transaction.

Therefore, MFA is a **critical security control**, not proof of "unhackable accounts" or a substitute for threat modeling, SoD, session protection, and auditing.

## 2. Classifying authentication methods and phishing resistance

Not all MFA implementations offer equal assurance. One must inspect **who holds secrets/keys, against what the evidence is verified, whether it can be reused on fake sites, and the recovery process**.

### 2.1. Comparing methods

| Method | Primary evidence | Strengths | Risks/limits to check |
|---|---|---|---|
| **Password + TOTP** | Password and time-based code from authenticator | Common, relatively easy to deploy; no SMS dependency | Codes can be phished/replayed within validity window; seeds can leak; requires brute-force limits |
| **Password + SMS OTP** | Password and ability to receive SMS at bound number | Supports common devices | SIM swap, number hijacking/porting, message forwarding, phishing, telecom dependency |
| **Password + email OTP** | Password and ability to read mailbox | Easy to deploy in some contexts | Mailbox may share password/session and recovery channel; not a strong independent factor by default |
| **Password + "Approve/Deny" push** | Password and response on registered device | User-friendly experience | Push fatigue, accidental approval, compromised device; push is not inherently phishing-resistant |
| **Push with number matching/context** | Binds login request to displayed number/context | Reduces certain accidental approvals | Still requires checking origin, device, session; not automatically equivalent to WebAuthn |
| **FIDO2/WebAuthn security key** | Signature using private key bound to relying party | Phishing-resistant when origin/RP ID verified accurately | Must verify user verification, enrollment/recovery, key management process, lost devices |
| **Passkey with user verification** | WebAuthn credential and user verification on authenticator | Convenient login, phishing-resistant by design | Distinguish synced vs. device-bound credentials, sync account recovery privileges, UV config |
| **Smart card/certificate-based authentication** | Private key/certificate and usage workflow | Can meet appropriate organizational needs | Depends on PKI design, PIN/hardware traits, certificate and revocation checks |

**Phishing-resistant MFA** is the ability to prevent attackers from tricking a user into supplying authentication evidence usable against **a spoofed endpoint**. WebAuthn/FIDO2 is designed to bind credentials to the **relying party/origin**, fundamentally differing from OTP entry that an attacker can relay. Nevertheless, flawed WebAuthn implementations, weak recovery, or stolen sessions can still lead to compromise.

### 2.2. Understanding passkeys accurately

A passkey is a public-key cryptographic credential used with WebAuthn/FIDO. The application stores/exchanges info to verify signatures without **needing to hold the user's private key**. During execution:

1. The server/relying party generates a **fresh challenge** and specifies authentication conditions.
2. The browser/app interacts with an authenticator holding a matching credential.
3. The authenticator signs data linked to the challenge and relying party context.
4. The server checks the signature, challenge, origin/RP ID, and appropriate verification flags.

**User presence (UP)**—confirming interaction (e.g., touching a key)—**differs from user verification (UV)**—the authenticator verifying the user via PIN/biometrics or compliant mechanisms. If the goal is MFA via a multi-factor authenticator, the relying party must require and verify appropriate **UV**, rather than merely seeing "logged in with security key."

Credentials can be **device-bound** or **synced via a provider mechanism**. The sync model impacts assessments of cross-device portability, recovery, and sync-account governance. Do not assume all passkeys are non-exportable hardware keys, nor assume syncing eliminates all phishing resistance.

### 2.3. Common misconceptions

- "**Two OTP codes**" do not necessarily equal two independent factors; sources and proof mechanisms must be checked.
- "**Has fingerprint**" does not automatically assure MFA if the fingerprint only unlocks the local app without the server verifying a corresponding multi-factor mechanism.
- "**SMS OTP is completely secure**" ignores SIM swaps, phishing, and lost-number scenarios.
- "**Push with confirmation is phishing-resistant**" is inaccurate if a user can still approve an attacker's session.
- "**Turning on WebAuthn is enough**" ignores UV requirements, origin/RP validation, recovery flows, and locking down new registrations.
- "**High AAL**" must not be claimed based solely on a method name; technical conditions and operational workflows of the applicable standard must be verified.

## 3. Threat modeling for MFA

MFA must be designed around **account takeover paths and sensitive actions**, not only the main login UI.

### 3.1. Sample risk scenarios

| Risk scenario | Threatened asset/property | Assurance question to ask |
|---|---|---|
| Employee password leaked | Account access, data confidentiality | Do all in-scope login paths mandate the second factor? |
| Fake site captures OTP and session cookie | Session and data authenticity | Is MFA phishing-resistant? Are sessions protected post-login? |
| Attacker sends repeated push prompts | Legitimate login decision | Are push fatigue protections, rate limits, and anomaly alerts in place? |
| Helpdesk resets MFA for impersonator | Authority to enroll new authenticators | Does recovery have matching assurance, independent checks, and audits? |
| Admin holds old API/tokens bypassing MFA | Production operation integrity | Does scope include legacy/CLI/API, accounts, and token paths? |
| Employee loses security key | Legitimate availability | Are backup authenticators and controlled recovery available? |
| Service account secret leaked | System-to-system privileges | Are dedicated workload identity controls used rather than misapplying human MFA? |
| SSO login uses MFA, yet session lives long | Authenticated session and sensitive actions | Are reauthentication/step-up and lifetime/revocation enforced? |
| Accounts locked out during IdP/MFA outage | Operational availability | Are safe continuity plans, emergency access, and monitoring ready? |

### 3.2. Attack chain defeating weak MFA

```mermaid
flowchart TD
    A["Attacker knows password<br/>or creates fake login site"] --> B{"MFA method<br/>and access flow?"}
    B -- "Relayable OTP" --> C["Trick user into entering code<br/>into attacker-controlled session"]
    B -- "Easily misapproved Push" --> D["MFA fatigue / context confusion"]
    B -- "Overly weak recovery" --> E["Social-engineer helpdesk to add<br/>or replace authenticator"]
    B -- "WebAuthn with proper origin/RP" --> F["Challenge for fake RP<br/>unusable at real RP"]
    C --> G["Valid session or token<br/>hijacked by attacker"]
    D --> G
    E --> G
    G --> H["Unauthorized actions if<br/>authorization/session weak"]
    F --> I["Attacker must seek other paths:<br/>endpoints, sessions, recovery, device"]
```

**Key takeaway:** Phishing resistance at login and post-login session protection are **two distinct layers**. An application can implement WebAuthn properly yet still lose data if malicious JavaScript, malware, or flawed session management lets attackers grab active tokens.

### 3.3. Identifying trust boundaries

- **User/device → identity provider (IdP):** Are the right origin, protocol, and registered authenticators used?
- **IdP → relying party/application:** Are assertions/tokens verified for signature, issuer, audience, lifetime, and auth context?
- **Application → session/token store:** What holds login proof, and can sessions be stolen or fail to revoke?
- **Helpdesk/recovery → IdP:** Who can reset factors or enroll new devices? What evidence verifies the requester?
- **CI/CD, CLI, automation → production:** Do machine permissions and non-interactive tokens bypass employee policies?
- **Vendors/partners → system:** Are vendor admins, federated users, or shared accounts included in scope?

An IdP dashboard reporting "MFA enforced" does not prove **all these boundaries** are controlled. Evidence must tie to **applications, flows, identities, actions, and environments**.

## 4. Scoping MFA requirements

The hard part in assurance is often **defining the right denominator**: which accounts, session types, and action capabilities truly require MFA?

### 4.1. Inventory of subjects and access channels

| Subject/path | Requirements to consider | Common blind spots |
|---|---|---|
| Employees logging via SSO | MFA at IdP with appropriate strength | Apps still accepting parallel local logins |
| Cloud/IAM/KMS administrators | Stronger requirements per impact; reauth for sensitive actions | API keys/CLI tokens existing outside interactive flows |
| Customer app users | MFA by risk, subject, or transaction, with usable options | Password resets automatically stripping the second factor |
| Support/helpdesk staff | MFA on access, assured process when resetting others' factors | Helpdesk serving as a takeover path for privileged accounts |
| Contractors/vendors | Appropriate federation, authorization, and access expiry | Shared accounts, unmanaged vendor lifecycles |
| Mobile/desktop channels | Proper auth flows, token storage, and reauth | Older apps bypassing web policies |
| VPN/bastion/admin consoles | Identity and MFA enforced at exact entry points | Direct admin paths bypassing bastion |
| API/service-to-service | **Workload authentication** via machine identity, mTLS, short-lived credentials, or equivalent | Long-lived shared secrets mistaken as MFA-protected due to one admin login |
| Break-glass | Temporary/emergency privileges, audits, post-reviews, clear limits | Accounts permanently exempt from MFA without monitoring |

**Human MFA** should not be mechanically imposed on **non-interactive service accounts**. Workloads need dedicated machine/service identity verification, key protection, credential lifecycles, authorization, and event checks. However, administrators **issuing/managing those credentials** may need strong MFA in management flows.

### 4.2. Categorizing by impact level

Items typically needing stronger authentication requirements:

- **Identity governance and privilege assignment** rights.
- Rights to **modify payment details, beneficiaries, limits, or approvals**.
- Rights to **decrypt sensitive data, alter KMS policies, or bulk export data**.
- Rights to **modify CI/CD, alter release gates, update secrets, or deploy to production**.
- Rights to **delete audit logs, alter retention policies, restore, or destroy data**.
- **Enrolling new authenticators, changing recovery factors, or resetting MFA**.

In multi-risk systems, the same method need not apply to every action. One can set **baseline MFA** for logins and **phishing-resistant methods/reauth** for high-impact actions, with decisions documented and risk-approved.

### 4.3. Distinguishing MFA, reauthentication, and step-up

- **MFA at login:** Verifies the subject before issuing an initial session.
- **Reauthentication:** Requires re-authenticating based on time, context change, or action—not merely re-asking a password if policy demands stronger assurance.
- **Step-up authentication:** Elevates authentication assurance right before a **sensitive action**, or when session risk increases.

For instance, a user logs in to view orders using a permitted method; when changing a payout account, the app demands verification via a **policy-prescribed authenticator** and proceeds only if the result is fresh and bound to the right session/subject.

Do not equate "completed MFA days ago" with "sufficiently authenticated for the current action." Likewise, if the app redirects users to an MFA page without **verifying the result server-side**, step-up can be bypassed.

## 5. MFA architecture with SSO and applications

### 5.1. Illustrative authentication flow

```mermaid
flowchart LR
    U["User<br/>+ authenticator"] -->|"Login/MFA"| I["IdP / authentication service"]
    I -->|"Signed assertion /<br/>token (OIDC/SAML)"| A["Relying party / application"]
    A --> P["Authorization +<br/>session policy"]
    P --> D[("Business data")]
    A --> L[("Audit log")]
    I --> L
    P -->|"Step-up when needed"| I
    H["Helpdesk/recovery"] -->|"Controlled factor reset"| I
```

The **IdP** may perform MFA, while the application must:

1. Accept assertions/tokens only **from trusted issuers**, matching audience/client, verified via suitable libraries.
2. Validate **signatures, expiration, request state, nonce/state, and session binding** per OIDC/SAML protocols.
3. Interpret **acr/amr/auth_time or other claims per contract with the IdP**; never assume any "mfa" string means the method is strong, phishing-resistant, or fresh.
4. Enforce **authorization** by resource, tenant, and action; MFA only confirms identity, not blanket permissions.
5. Manage **session expiry, logout, token rotation/revocation**, and demand step-up/reauth for high-risk actions.
6. Provide evidence that **fallback/local login/legacy paths** cannot bypass requirements.

### 5.2. Two federation pitfalls

**Pitfall A:** The application trusts an `amr=["mfa"]` claim sent by the client without verifying signature and issuer. Here, claim values can be forged; there is zero assurance.

**Pitfall B:** The application verifies a valid token yet **fails to check freshness and required method** for a bank-change transaction. A valid token for ordinary login does not automatically satisfy step-up requirements for sensitive operations.

A federation protocol can ensure delivery of **trusted assertions**, yet cannot prove **the IdP verified the right authenticator or that recovery wasn't bypassed**. Responsibilities must be divided between IdP and application teams.

### 5.3. Post-MFA access rights

A session that passed MFA remains subject to:

- Users accessing only **data allowed for their role/tenant**.
- Approval actions adhering to **separation of duties**; one person cannot self-approve their own orders merely by logging in strongly.
- Critical change events requiring an **audit trail and business invariant checks**.
- Legacy endpoints, workers, admin APIs, and direct DB access carrying corresponding controls.
- Detecting anomalous sessions, logins from unfamiliar devices, **new factor enrollments**, and sensitive privilege changes.

## 6. Designing the MFA lifecycle

**The gravest vulnerabilities sometimes lie not in routine MFA prompts, but in how authenticators are added, replaced, or removed.**

### 6.1. Enrollment — initial authenticator registration

An enrollment workflow should establish:

1. **Confirm existing identity and enrollment eligibility:** Who is allowed to add a factor? Is there sufficient proof this is the legitimate account owner?
2. **Select approved methods:** Per subject tier and impact level; hide out-of-policy weak methods.
3. **Binding:** Bind the authenticator/credential to the exact account via secure protocols and verify completion.
4. **Proof of control:** Verify the subject truly controls the authenticator per the chosen mechanism, not just entering a phone number or device label.
5. **Notification and auditing:** Log enrollment events, timestamps, methods, and appropriate device/credential IDs; notify the account owner via a trusted channel.
6. **Recoverability:** Guide appropriate backup factor enrollment and risk-based lost-device handling.

If a new account's ownership was never verified and an attacker attaches a factor first, enabling MFA afterward **does not fix the identity misbinding risk**.

### 6.2. Adding new methods after login

This is a **sensitive action**. Consider:

- **Reauthentication/step-up** using a previously trusted, sufficiently fresh factor.
- Checking suspicious context and limiting **factor enrollment rate**.
- Notifying via another channel so owners notice unauthorized changes.
- Recording actor, timestamp, old/new method, minimal address/device info, and outcome.
- Policies for **cool-down periods or restricting sensitive actions** after adding a factor, if required by risk scenarios.
- Mechanisms to revoke newly added methods when account compromise is suspected.

**Do not** allow any open session to attach a strong authenticator without verifying context, as an attacker holding a stolen session can convert temporary access into persistent control.

### 6.3. Recovery — lost device, changed number, or forgotten method

Recovery must achieve commensurate assurance because it can **bypass the entire MFA barrier**.

| Recovery path | Scenario to prevent | Applicable control requirements |
|---|---|---|
| **Backup codes** | Codes leaked or reused | Secure generation, minimal display/storage, single-use, rate-limiting, audit |
| **Backup authenticator** | Loss of primary device | Pre-bind backup device and verify right-account usage authority |
| **Helpdesk reset** | Impersonating account owner | Policy-compliant identity verification, split approvals, evidence retention |
| **Phone number change** | SIM swap and SMS channel hijack | Do not treat receiving SMS at a new number as sufficient to strip all other factors |
| **Email recovery** | Email compromised or sharing login session | Assess channel independence, risk-based extra verification |
| **Passkey sync account** | Attacker hijacks sync account/new device | Review sync service policies and assurance; control new device additions |
| **Break-glass** | IdP unreachable during emergency | Identity, rights, limits, approval/post-audit, logging, and expiration |

No **single security question** or "birthday check" is automatically reliable enough to reset privileged accounts. Verification steps must rely on an approved **risk model, regulations, and anti-spoofing methods**.

### 6.4. Revocation and lifecycle changes

When users leave, change roles, lose devices, or show signs of takeover:

- Revoke or disable associated authenticators/credentials.
- Inspect active **sessions, refresh tokens, recovery codes**, and active device links.
- Revoke access privileges by scope rather than merely deleting one MFA factor.
- Record decisions, timestamps, handlers, and verification results.
- Assess impacts on federated, offline, and legacy services that may lag in state synchronization.
- When TOTP secrets or keys are suspected exposed, scope impact, rotate credentials, and inspect anomalous usage.

## 7. Defining testable MFA requirements

Do not write "All accounts must enable strong MFA" without **scope, accepted methods, verification sources, and exceptions**.

### 7.1. Requirements matrix

| ID | Illustrative requirement and scope | Primary verification criteria |
|---|---|---|
| **MFA-01** | Human users accessing production admin consoles must complete approved baseline MFA | Login tests lacking sufficient factors denied; IdP/app config matches scope |
| **MFA-02** | High-impact admin rights use approved phishing-resistant methods | Tests reject OTP fallbacks if prohibited; WebAuthn origin/UV verified |
| **MFA-03** | Modifying payee accounts requires appropriate, fresh step-up | Stale/low-strength session tests fail to execute; fresh qualifying tokens/assertions accepted |
| **MFA-04** | Adding or resetting authenticators requires identity verification and audit | Unauthorized reset tests denied; helpdesk records and new enrollment alerts |
| **MFA-05** | Access recovery cannot bypass all protected mechanisms | Backup/recovery tests, retry limits, and risk-based approvals |
| **MFA-06** | Local, legacy, mobile, and federated paths in scope do not bypass MFA | Inventory and negative tests per route, client, or protocol |
| **MFA-07** | Non-interactive account/service credentials have dedicated identity controls without weak shared passwords | Workload identity, privileges, rotation, access evidence, and lifecycle |
| **MFA-08** | Factor removal, anomalous logins, and MFA resets are logged and detected per rules | Synthetic events, alert→triage, pipeline health tests |
| **MFA-09** | Exceptions have risk owners, authorized approvers, compensating controls, and expiry dates | Exception register, reviews, timely termination or renewal |
| **MFA-10** | IdP/app policy changes are reviewed and re-verified on running builds | Change records, policy versions, regression tests, production evidence |

**This is an educational requirement template**, not a mandatory standard for all organizations. Freshness thresholds, factor types, account categories, and recovery methods must be set according to **risk levels and applicable obligations**.

### 7.2. Structured policy design

The YAML below describes a **fictional policy** for threat modeling and security assurance, not a direct IdP configuration file:

```yaml
identityAssurancePolicy:
  id: POL-MFA-PAYMENTS-01
  title: MFA controls for the Payments Platform
  version: "1.0"
  status: illustrative
  systemOwnerRole: Payments Platform Owner
  policyOwnerRole: Identity Security Lead
  riskOwnerRole: Payments Risk Owner
  scope:
    environment: production
    humanAccess:
      - payment-admin-console
      - payment-operations-portal
      - privileged-cloud-console
    lifecycleFlows:
      - first-enrollment
      - add-authenticator
      - factor-reset
      - emergency-access
    excludedFromHumanMfa:
      - workload-identity-with-separate-controls

  accessRules:
    - id: MFA-ADMIN-01
      subjectGroup: privileged-human-users
      action: interactive-login
      requiredAuthentication: approved-phishing-resistant-mfa
      fallback: exception-only
    - id: MFA-STEPUP-02
      subjectGroup: authorized-payments-operators
      action: change-beneficiary-or-payment-limit
      requiredAuthentication: recent-approved-step-up
      freshnessReference: PAYMENTS-REAUTH-POLICY
      decisionOwnerRole: Payments Risk Owner

  recovery:
    mustIdentifyRequester: true
    resetRequiresRiskAppropriateChecks: true
    notifyAccountOwner: true
    auditFactorChanges: true
    privilegedResetApprovalRole: Authorized Identity Recovery Approver
    prohibitUncontrolledSelfReset: true

  detection:
    events:
      - factor-enrolled
      - factor-removed
      - recovery-reset
      - login-method-fallback
      - repeated-authentication-failures
    routing: identity-security-oncall

  assurance:
    requiredTests:
      - MFA-ADMIN-WITHOUT-SECOND-FACTOR-DENIED
      - MFA-INVALID-PHISHING-RESISTANT-CREDENTIAL-DENIED
      - MFA-STEPUP-EXPIRED-CONTEXT-DENIED
      - MFA-RECOVERY-UNAUTHORIZED-RESET-DENIED
      - MFA-LEGACY-BYPASS-DENIED
      - MFA-AUDIT-PIPELINE-HEALTH
    evidenceReferences:
      - TEST-MFA-PAYMENTS-2026-11
      - IDP-POLICY-REVIEW-04
    knownLimitations:
      - Old vendor support portal requires separate review
    reviewTriggers:
      - New login protocol or federation client
      - Change to recovery or MFA fallback
      - Privileged account incident
```

The term `approved-phishing-resistant-mfa` is meaningful only when **a baseline specifies accepted mechanisms and verification methods**. `evidenceReferences` is merely a **pointer**, not proof that tests ran or passed.

### 7.3. Distinguishing "sufficient factors" from "sufficient assurance"

A requirement may demand:

- **Factor count and categories** meeting MFA goals.
- **Methods** with adequate phishing resistance for the specific asset.
- **Freshness** of authentication before sensitive actions.
- **Context** of session, device, behavioral risk, and access conditions.
- **Lifecycle** enrollment, reset, recovery, and revocation without degrading assurance.
- **Evidence** of checks at the IdP, relying party, and fallback paths.

Concluding "user entered password + OTP" may prove a **specific MFA flow**, yet does not prove **phishing-resistant MFA** or **recent reauth** if policy mandates those conditions.

## 8. Enforcing step-up and verifying authentication levels in applications

Sensitive systems should avoid rolling custom cryptographic authentication protocols when standard IdPs and libraries fit. Still, applications must make **post-authentication authorization decisions**.

### 8.1. Pseudocode at the business logic point

Illustrative example for a beneficiary-change endpoint; `acr`, `amr`, and `auth_time` are meaningful only after **agreeing on semantics with the IdP and validating tokens/assertions per protocol**.

```text
function changeBeneficiary(request, authenticatedSession):
    principal = requireValidatedIdentitySession(authenticatedSession)
    payment = loadPaymentForUpdate(request.paymentId)

    if not authorize(principal, "CHANGE_BENEFICIARY", payment):
        denyAndAudit("NOT_AUTHORIZED")

    if payment.isAlreadyExecuted():
        denyAndAudit("INVALID_BUSINESS_STATE")

    # Assurance records only trust results verified from the IdP,
    # never accepting amr/acr strings self-declared by clients.
    authContext = validatedAuthenticationContext(principal.session)

    if not satisfiesApprovedStepUpPolicy(authContext,
                                         action="CHANGE_BENEFICIARY",
                                         payment=payment):
        requireStepUpAndReturnWithoutChangingPayment()

    if payment.version != request.expectedVersion:
        rejectStaleChangeAndAudit()

    updateBeneficiaryWithVersionCheck(payment, request.newBeneficiary)
    invalidateOldApprovalIfPaymentDetailsChanged(payment)
    auditActorAuthContextAndBusinessDecision(principal, payment)
```

This code focuses on **invariants and control points**. Real implementations must:

1. Use **OIDC/SAML libraries** that verify signatures, issuer, audience, token expiry, and standard states/challenges, avoiding manual claim parsing and blind trust.
2. Bind **step-up results** to the **right subject, session, and request flow**, preventing replay and session mix-ups.
3. Define **freshness and assurance levels** by policy, avoiding easily spoofed boolean flags.
4. Check **authorization and business state** post-authentication; MFA grants no extra privileges.
5. If redirecting away for step-up, re-verify **resource, amount, version, and session** upon return because data may have changed.
6. Audit sensitive events while **never writing tokens/OTPs, biometrics, or secrets to logs**.

### 8.2. Do not rely on frontend-only MFA steps

If a frontend displays an "MFA Verification" popup and sends `mfaCompleted: true` in the request, direct API callers can set that flag themselves. MFA outcomes must come from a **server-trusted, verifiable authentication context**, combined with active session and policy state.

Likewise, the UI may block an action while **v1 endpoints, mobile APIs, or batch/admin tools** still execute it. Assurance tests must cover **every point capable of causing effects**, not just the UI.

### 8.3. Session lifetimes and cookie theft

In session design:

- Consider protective cookie attributes such as **Secure, HttpOnly, SameSite** per architecture; enforce CSRF controls where needed.
- Protect **refresh tokens**, signing key lifecycles, audience, and scope limits.
- Evaluate session duration, reauth triggers, and risk signals like device/location/privilege changes.
- Plan **logout and session invalidation** upon device loss, factor reset, or suspected compromise.
- Never treat an existing cookie as proof the user just completed step-up for a sensitive action.
- Define detection workflows for **anomalous logins, token replay, and factor changes**.

Session policies must balance usability and availability without sacrificing assurance absent an explicit risk decision.

## 9. Testing MFA: from login to bypass paths

### 9.1. Test matrix

| Scenario | Outcome to prove | Evidence form |
|---|---|---|
| Correct password yet missing required factor | No session meeting required level is issued | Integration test, IdP policy, authentication events |
| Wrong, expired, or reused OTP | Rejected/rate-limited per mechanism; no unauthorized login | Negative tests, rate-limit policy, logs |
| TOTP entered on fake origin | Must not be claimed phishing-resistant | Threat assessment; if phishing resistance required, use suitable mechanism |
| Wrong WebAuthn challenge or invalid origin/RP | Assertion rejected | Protocol test, IdP/relying party config, test report |
| WebAuthn lacking UV when policy requires UV | Does not meet required auth level | Authenticator/IdP verification test |
| Stale session or weak auth modifies payee | Step-up forced; request not executed | Step-up test, business-state test |
| Login via legacy/local path | Cannot bypass in-scope MFA policy | Login method coverage tests, config inventory |
| Admin account via CLI/API token | Matching machine/privileged identity controls | Credential inventory, permissions, security review |
| Helpdesk resets factor without verification | Blocked or cannot complete | Recovery workflow test, approval record |
| Adding authenticator during suspected compromised session | Meets added verification and monitoring rules | Negative enrollment tests, notifications/audits |
| Lost device and legitimate recovery | Recovered per controls without invalidating evidence | Authorized recovery drill, retest, review |
| Missing factor enrollment/reset logs | Telemetry health alert triggered | Synthetic event, pipeline health test |
| MFA outage/IdP unreachable | Sensitive ops do not silently fail-open; controlled emergency path | Failure drill, break-glass runbook and audits |

### 9.2. Illustrative Gherkin

```gherkin
Feature: MFA assurance for privileged payments operations

  Scenario: Password-only login cannot access admin actions
    Given account U1 is in the privileged payments group
    And policy requires approved MFA for this group
    When U1 presents only a valid password
    Then no session satisfying the privileged policy is issued
    And the failed assurance requirement is auditable

  Scenario: Strong authentication requires matching relying party
    Given a WebAuthn credential is registered for the legitimate relying party
    When an assertion is supplied for an unexpected origin or RP ID
    Then authentication must be rejected
    And no privileged session may be established

  Scenario: Expired authentication context requires step-up
    Given U2 has an authenticated session
    And its authentication context is too old for beneficiary changes
    When U2 requests to change a payment beneficiary
    Then the change must not be committed
    And approved step-up must be completed before reconsidering it

  Scenario: Factor reset is denied without approved identity verification
    Given a caller asks helpdesk to remove U3's registered factor
    And the caller has not met the identity recovery requirements
    When a reset is attempted
    Then the factor must remain registered
    And the request must produce reviewable evidence

  Scenario: Legacy login path cannot bypass MFA
    Given admin U4 must satisfy MFA regardless of login channel
    When U4 attempts an older supported login path without required assurance
    Then the application must deny privileged access

  Scenario: Missing MFA telemetry produces a health alert
    Given MFA enrollment and reset events are expected from the IdP
    When the event stream stops beyond its approved health threshold
    Then monitoring must report degraded detection coverage
    And an alert must reach the designated control owner
```

**Scope-accurate testing:** Gherkin scenarios describe **expected behavior**. During execution, teams must save **actual results, release, IdP/app policy versions, environment, tested credential type, timestamp, tester, and limitations**. Synthetic tests do not prove every production route behaves identically.

### 9.3. Flaws hard to catch if only testing the happy path

- User enabled MFA, yet **a weak method remains selectable as fallback** on the admin portal.
- SSO login satisfies MFA, yet **the app accepts local logins** on another route.
- Application checks MFA claims on web, yet **mobile API skips verification**.
- User completed step-up for one action, yet the result remains **indefinitely reusable for other actions**.
- IdP enforces the right method, yet the app **fails to bind sessions** or verify auth context freshness.
- Helpdesk resets factors using **easily discoverable info** without extra verification.
- Emergency accounts are exempt from MFA without audits/expiration/owners.
- MFA event logging is enabled, yet **the collector disconnects**, blinding detection of unusual resets.
- Account privileges change post-login, yet **an overly stale session** still performs sensitive actions.

## 10. Assurance evidence: verifying design, implementation, and operations

### 10.1. Three assessment layers

| Layer | Question | Suitable evidence |
|---|---|---|
| **Design effectiveness** | Do the MFA methods and lifecycle address the right scenarios and risk levels? | Threat model, scope, methods, enrollment/recovery/step-up policies |
| **Implementation** | Is the policy genuinely applied across in-scope IdP, apps, clients, and access flows? | IdP config/version, federation client config, app authorization, deployment ID |
| **Operating effectiveness** | When logins, recoveries, step-ups, or incidents occur, does the system meet criteria and do responders act? | Negative tests, enrollment/reset records, events/alerts/tickets, recovery drills, audits, and retests |

A screenshot saying "MFA enabled" is typically only **point-in-time configuration evidence**. It does not prove every in-scope user is enrolled, every application enforces it, recovery flows are safe, or every session holds adequate assurance.

### 10.2. Traceability requirement → control → evidence

```mermaid
flowchart TD
    O["Objective: limit account takeover<br/>to protect data/payments"] --> R["Threat/risk scenarios:<br/>password leak, phishing, reset bypass"]
    R --> P["MFA policy / requirement ID<br/>and risk owner"]
    P --> C["IdP + app + recovery<br/>controls / control owner"]
    C --> T["Security tests:<br/>login, step-up, bypass, recovery"]
    T --> E["Configs, logs, test results,<br/>audit trail, deployment ID"]
    E --> D{"Sufficient scope and<br/>criteria met?"}
    D -- "No" --> F["Finding, remediation,<br/>risk decision, retest"]
    F --> C
    D -- "Yes" --> A["Assurance conclusion<br/>with clear limitations"]
    A --> M["Track changes<br/>and continuous checks"]
    M --> R
```

### 10.3. Evidence matrix

| Claim or control | What must be observed? | Evidence |
|---|---|---|
| All in-scope admin accounts enforce MFA | Population, policies, account statuses, and exceptions | IAM/IdP export, policy assignment, sample login tests |
| Phishing-resistant methods enforced where required | Allowed/disallowed config, UV/origin requirements | WebAuthn/IdP policy, negative protocol tests, fallback review |
| Step-up enforced for sensitive operations | Fresh auth context, server-side gating, and no side effects if absent | Application tests, logs, transaction state |
| Factor enrollment/reset holds proper assurance | Actor, reauth, identity verification, helpdesk privileges, notifications | Workflow config, recovery records, authorized spoofing tests |
| No remaining login bypass paths | All clients, local/legacy routes, vendor/admin paths in scope | Inventory, configurations, negative tests, risk/exception register |
| Sessions governed post-incident | Revoking credentials/sessions, anomalous events, and responses | Session revoke tests, incident records, monitoring alerts |
| IdP/telemetry failures detected | Availability monitoring, event completeness, rule health | Failure drills, synthetic events, alert→ack→triage |

### 10.4. Fields needed in an evidence dossier

1. **Requirement ID/control ID**, policy version, objective, and risk scenario.
2. **System, app/client, identity type, environment, tenant, release**, and scope.
3. **Method/authenticator type used**, authentication and session conditions per policy; store no secrets.
4. **Test procedure**, controlled inputs, expected/actual, outcome, and tester.
5. **IdP/app configuration, timestamps, change records**, and deployment info.
6. **Enrollment/recovery events, approvals, alerts, triage, incidents**, or access-review records where relevant.
7. **Population completeness:** denominators of users/sessions/clients/flows and exclusions.
8. **Exceptions, limitations, findings, remediation, and retests**.

Store evidence according to data classification; strictly avoid recording **passwords, OTPs, recovery codes, private keys, access tokens, or raw biometric data** in audit reports. Saving event IDs and references to an access-controlled repository is generally preferable.

## 11. Measuring MFA coverage and quality

### 11.1. Do not conflate denominators

The following metrics carry **different denominators**:

| Metric | Question | Interpretation caveat |
|---|---|---|
| **Enrollment coverage** | Among in-scope identities, how many enrolled an approved method? | Enrollment does not prove every login forces its use |
| **Enforcement coverage** | How many sensitive routes/logins actually mandate the right method? | Web portal compliance does not imply legacy API compliance |
| **Phishing-resistant coverage** | Among mandatory accounts/actions, how many cannot downgrade to phishable methods? | "MFA enabled" does not mean phishing-resistant |
| **Recovery assurance coverage** | How many factor reset/add paths comply with requirements? | One helpdesk bypass can break the entire login control |
| **Step-up compliance** | Do sensitive actions carry sufficiently strong and fresh auth context? | UI step-up does not mean server enforcement |
| **Factor reset/incident rate** | Are there anomalies in adds/removes/resets? | High resets may stem from onboarding, not automatically attacks |
| **Evidence freshness** | Does evidence match current production policy/version? | Old staging tests may mismatch new releases |
| **Exception exposure** | Which privileges/login paths fail criteria yet are managed by exception? | Do not lump exceptions into PASS |

### 11.2. Example of denominator accuracy

Suppose production has **120 human identities in MFA scope**: 108 enrolled an allowed factor, 12 have not. Enrollment report:

```text
Enrollment coverage = 108 / 120 = 90%
```

However, among those 108 enrolled users, some may **not yet have policy enforcement** or mobile/legacy paths may still allow password-only access. Thus:

- **90% enrollment** does not mean **90% of logins are protected**.
- Users meeting phishing-resistant criteria may be fewer than those enrolled in TOTP.
- If 20 service accounts belong to a separate identity scope, do not mix them into human MFA percentages without explaining machine identity policies.
- **One privileged admin** outside enforcement may outweigh many compliant regular accounts.

Reports must specify **scope, time period, list source, and completeness**. A 100% rate can be wrong if it pulls only active IdP users while omitting local administrators or vendor users.

### 11.3. Operational effectiveness metrics

- Count of **non-compliant login/session paths**, tested and still open.
- Count of **unjustified factor enrollments and resets**, and detection/handling times.
- Rate of **step-up requests** blocked server-side when auth levels are low or stale.
- Count of **fallback/legacy authentications** and trend toward retiring non-compliant paths.
- Time to **revoke factors/sessions** post-incident with verified outcomes.
- Count of **recovery tickets and break-glass activations** not reviewed on time.
- Count of **IdP outages, event pipeline failures, and alerts missing on-call**.
- Count of findings tied to **MFA bypass, token theft, session reuse**, remediation status, and retests.

Do not mechanically optimize for "fewer resets" or "fewer alerts." Low event counts can stem from **broken monitoring pipelines**, while excessive repeated login prompts cause MFA fatigue and degrade usability.

## 12. Detection monitoring and incident response

MFA is primarily a **preventive authentication control**, yet **detective controls** are needed to identify abuse, failures, and assurance erosion.

### 12.1. Key security events

| Event | What might need detection | Example response |
|---|---|---|
| Repeated failed logins across accounts | Credential stuffing or brute force | Rate limiting, review, and investigation |
| Repeated push prompts | MFA fatigue or misdirected login | Throttle requests, alert account owner |
| New authenticator enrolled | Attacker holds session/recovered account | Notify via trusted channel, risk review |
| Factor removed/recovery channel changed | Future protection weakened | Triage, demand reauth, verify reset authorization |
| Fallback login differing from policy | Assurance downgrade/bypass path | Alert, disable improper path, or justify exception |
| Admin action executed with weak auth context | Missing step-up or flawed app mapping | Block action, create finding |
| Break-glass account used | High-risk emergency path | Audit, correlate with incident, post-review |
| IdP logs lost, schema errors | Loss of visibility into authentication behavior | Telemetry health alert, mark coverage degraded |
| Valid factor login yet anomalous data behavior | Stolen session or insider abuse | Analyze session and business actions, respond per policy |

### 12.2. Triaging suspected account takeover

When signs of MFA bypass or unusual factor resets appear:

1. Verify alert source, IdP events, sessions, actor, and timestamp; **do not treat alerts as guilt conclusions**.
2. Review **enrollment/recovery history, factor changes, login methods, minimal IP/device info**, and associated privileges.
3. Assess impact: which apps/tenants were accessed, which sensitive actions occurred, were data exported or privileges altered?
4. Under delegated authority, **restrict sessions, revoke authenticators/tokens, reset credentials, or temporarily lock access** as needed.
5. Preserve evidence for investigation; never expose secrets in tickets/chats.
6. Log findings for **bypass paths, recovery gaps, or session weaknesses** if root causes are discovered.
7. Remediate and **retest** on the exact flow/environment, assess residual risk, and update controls.

If an incident involves a compromised endpoint device, merely enabling an extra OTP **is insufficient**; handle the device, sessions, and privileges per incident response procedures.

## 13. Operating MFA under failures and special cases

### 13.1. When IdP, MFA provider, or network fails

Systems must predefine:

- When required factors cannot be verified, **how must sensitive operations behave**? Never silently "fail open" outside an explicit decision.
- Which accounts/systems need **emergency access** to sustain operations?
- Who holds authority to activate it, under what conditions, and with what **duration and scope**?
- Are **independent logs, monitoring, and post-reviews** in place for emergency actions?
- Is there a legitimate login recovery plan for users who lose devices without lowering standards across the whole system?
- Do IdP-dependent applications measure **availability and failure modes**?

An MFA-exempt break-glass account may be considered in certain emergency models, yet requires **risk evaluation, protective controls, privilege restrictions, and evidence**—never a default login path bypassing all governance.

### 13.2. Accessibility and user experience

Effective MFA must work across **diverse user groups and situations**, including people without smartphones, users needing accessibility accommodations, constrained devices, frequent travelers, or poor signal areas.

Decisions to balance:

- Support **multiple appropriate authenticators** instead of relying solely on SMS or personal phones.
- Provide secure workflows to **enroll and use backup authenticators**.
- Keep error messages and recovery instructions **free of sensitive disclosures**.
- Avoid **MFA fatigue** from unnecessary prompts while keeping step-up on high-impact actions.
- Support help channels capable of identity verification and auditing without creating easy bypasses.
- Minimize device/location data collected for risk evaluation, aligning with privacy requirements.

An overly cumbersome policy can push users toward workarounds, account sharing, or frequent recovery use; this is an **operational risk** to evaluate in assurance.

### 13.3. Shared responsibility with IdPs and providers

| Component | What IdP/provider may handle | What application/organization still needs to verify |
|---|---|---|
| Authenticators and protocols | Managing WebAuthn/TOTP, user-group policies | Policy applies to right groups, meets required action levels |
| SSO/federation | Issuing assertions/tokens, login configuration | Validate issuer/audience/signature, sessions, acr/amr, authorization |
| Recovery | Self-service/helpdesk flows, identity protection | Reset permissions, dedicated rules for privileged accounts, notifications |
| Detection/audit | Authentication events, login alerts | Full event ingestion, app action correlation, alert handling |
| Availability | Auth infrastructure, service SLAs | Safe fallbacks, emergency procedures, and recovery testing |
| Workload identity | Machine credentials, key/service management | App permissions, rotation, no-secrets-in-code, and deploy paths |

An IdP certification/attestation does not automatically prove old apps do not bypass MFA or that internal helpdesks follow procedures.

## 14. Governance, RACI, and exceptions

### 14.1. Roles and responsibilities

| Role | Responsibility |
|---|---|
| **Identity governance/policy owner** | Sets MFA requirement levels, permitted methods, change authority |
| **IdP/MFA control owner** | Implements and monitors policies, enrollment/recovery, events, and configuration |
| **System owner** | Inventories all apps/clients/login paths, ensures enforcement and system evidence |
| **Application/engineering owner** | Validates federation, authorization, step-up, sessions, and regression tests |
| **Business/data owner** | Identifies high-impact assets and actions, business requirements |
| **Helpdesk/recovery owner** | Verifies requesters, executes resets per procedure, protects evidence |
| **Risk owner** | Assesses scenarios, treats residual risk, escalates decisions |
| **Security assurance/QA** | Designs or executes tests, evaluates evidence and limitations |
| **SOC/incident response** | Monitors factor changes, anomalous sessions, investigates and handles incidents |
| **Internal audit** | Performs independent assessments within assigned scope |
| **Authorized risk-acceptance party** | Approves exceptions within delegated authority and defined conditions |

A control owner is responsible for operating a control; a **risk owner** owns a specific risk. IdP administrators do not inherently hold authority to accept all risks of waiving MFA.

### 14.2. Illustrative RACI

RACI: **R** = Responsible, **A** = Accountable, **C** = Consulted, **I** = Informed.

| Activity | Identity owner | System owner | Engineering | Risk owner | Assurance |
|---|---|---|---|---|---|
| Define MFA method baseline | **A/R** | C | C | C | C |
| Review app and identity scope | R | **A/R** | C | C | C |
| Enforce federation, reauth, and step-up | C | **A** | **R** | I | C |
| Execute recovery and factor resets | **A/R** | C | I | C on gaps | I |
| Test/reconcile evidence | R | **A** for scope | R | I | **R** for assigned review |
| Assess risk when MFA is lacking | C | C | C | **A/R** | C |

This matrix is an example; actual exception approvers must follow the organization's **delegation of authority and risk appetite**, never self-assigned by job title.

### 14.3. Managing MFA exceptions

Exceptions may be proposed when legacy systems, vendor software, or constrained devices limit support; however, they require a **conditional record**, never changing technical ratings from FAIL to PASS:

1. Policy/requirement ID, affected accounts/apps, actions, environments, and access paths.
2. Reason for non-compliance; verification findings, not merely "unsupported."
3. Risk scenario, impact, likelihood, uncertainty, and residual risk.
4. Alternatives considered: swapping IdP/client, disabling local login, network restrictions, heightened monitoring, privilege reduction, JIT access, replacing vendor.
5. Selected compensating controls, **evidence, and owners**.
6. Approval authority, effective date, and **expiration date**.
7. Remediation plan, action owners, milestones, and retest criteria.
8. Reassessment triggers: incidents, privilege changes, added sensitive data, system changes, or compensating control failures.

**An exception is a risk governance decision**, not evidence that MFA satisfies requirements. If a legal or contractual obligation mandates compliance, internal waivers cannot override that obligation outside proper authority.

## 15. Comprehensive scenario: "100% MFA" yet admin account compromised

A company operates a payment system using SSO. The IdP dashboard reports **100% of admin accounts enrolled in MFA**. The security team announces: "Admin accounts are fully protected."

Later, an unauthorized change of payment beneficiary occurs. Investigation reveals:

1. Most staff use **password + TOTP**. Attackers set up a fake login page, relayed OTP codes in real time, and captured **session cookies**.
2. The payment app only checks for a **valid SSO session**, requiring no step-up when changing payees.
3. An admin who lost a device previously had **MFA reset by helpdesk** based on easily impersonated verification questions without independent review.
4. A legacy admin API still accepts **long-lived tokens** outside the SSO flow.
5. The dashboard counts **accounts with registered factors**, without checking phishing resistance, recovery flows, or per-app enforcement effectiveness.
6. The IdP logs factor additions/removals, yet the alert pipeline was never tested after changes and **had no on-call responder**.

### 15.1. Why the prior conclusion was unsupported

| Initial assertion | Reality to distinguish |
|---|---|
| "100% enrolled" | Enrollment coverage is neither enforcement nor phishing resistance |
| "Two factors means phishing-resistant" | TOTP can be relayed in real time via a fake site |
| "SSO has MFA" | Post-login sessions can be hijacked; apps must check auth context per action |
| "Helpdesk reset is secure" | Recovery can become the weakest bypass path |
| "All admins are MFA-protected" | Legacy API tokens sit outside SSO login flows |
| "Logs exist so we can detect it" | Logs do not reach an accountable responder or go untested |

### 15.2. Risk scenario requiring reassessment

**Asset:** Ability to modify payment beneficiaries and admin account settings.

**Risk scenario:** Attacker tricks an admin into entering password/OTP on a fake page or abuses recovery, then uses the session/token to alter payees while the application omits step-up checks.

**Consequence:** Payment orders may be redirected, sensitive data exported, or admin privileges expanded.

**Protection gaps:** Non-phishing-resistant methods for high-impact accounts, missing session/step-up conditions, weak recovery, unscoped legacy tokens, and detection without response.

### 15.3. Designing the remediation plan

**Risk-based short term:** Inspect affected sessions and tokens; revoke privileges/sessions where warranted; heighten monitoring of payee changes, halt or restrict risky legacy paths; preserve evidence.

**Method upgrade:** Evaluate deploying **phishing-resistant MFA** for admin groups per approved baseline; verify user verification config, enrollment, and device support.

**Application:** Bind step-up to payee changes, limits, and privilege changes; verify trusted IdP results and freshness alongside business invariants, SoD, and authorization.

**Recovery:** Fix helpdesk workflows, verify requesters per risk level, safeguard factor resets, audit, and notify via appropriate channels.

**APIs and machine credentials:** Inventory local/legacy logins, long-lived tokens, service identities; replace or restrict via controlled plans with evidence.

**Detection:** Monitor factor resets/enrollments, login fallbacks, anomalous sessions; run end-to-end alert→triage tests and handle telemetry loss.

**Assurance:** Execute negative tests, recovery drills, step-up regressions, scope population checks, and deployment-specific verification; retain findings, action owners, retests, and evidence limits.

### 15.4. Bounded conclusions before and after remediation

A valid conclusion **before remediation** might read:

> **Claim:** Admin accounts present in the IdP list at the time of capture had enrolled an MFA method recorded by the system.
>
> **Evidence:** Account/factor inventory, policy snapshot, and check timestamp.
>
> **Limitations:** Not yet proven that methods meet phishing-resistance requirements for sensitive privileges, that apps enforce step-up, that all legacy paths are covered, or that recovery and alert responses are effective.
>
> **Follow-up:** Record findings per gap, assess residual risk, assign control/action owners, and retest before expanding the claim.

**After verifying remediation**, the conclusion may expand **only to the evaluated systems, methods, users, environments, actions, and versions**. Never claim "accounts cannot be compromised": MFA must still coordinate with session security, authorization, device security, and fraud detection.

## 16. Common mistakes

| Mistake | Why insufficient | Improvement |
|---|---|---|
| Treating "two screens" as MFA | Two knowledge secrets do not form two factor categories | Verify substantive factors and authenticators |
| Treating OTP as phishing-resistant | OTP can be relayed in real time | Use phishing-resistant mechanisms when risk demands |
| Looking only at "MFA enabled" in IdP | Does not prove enrollment, enforcement, app scope, or recovery | Reconcile user/client inventories, negative tests, and evidence |
| Assuming WebAuthn is always two-factor | May omit required UV verification | Inspect mechanism, UV flags, and authenticator policies |
| Using MFA to replace object-level authorization | Strongly authenticated users can still read others' resources if app authz is flawed | Verify authz, tenant, and business rules separately |
| Overlooking recovery and enrollment paths | Attackers impersonate users to swap factors | Assure recovery, reauth, approvals, and audits |
| Treating an old MFA session as good for all actions | Session may be stolen or insufficiently fresh | Enforce step-up/reauth for sensitive actions |
| Reading MFA claims from clients | Claims can be forged or lack consistent semantics | Verify tokens/assertions and IdP contracts |
| Ignoring legacy apps/long-lived tokens | These paths can bypass SSO | Inventory and test all in-scope access paths |
| Applying human MFA to all service accounts | Machine authentication needs dedicated design | Workload identity, least privilege, credential lifecycles |
| Lacking valid backups/recovery | Users get locked out or seek weak workarounds | Design secure, usable recovery paths |
| Skipping checks during MFA outage | Creates fail-open for critical actions | Clear failure modes, controlled emergency access |
| Logging tokens/OTPs for audits | Creates authentication exposure risk | Store minimal metadata and protect evidence |
| Treating signed exceptions as PASS | Technical requirements remain unmet | Report exceptions and residual risks separately |
| Reporting 100% from incomplete account lists | Denominator misses vendors, local admins, and apps | Reconcile population and disclose scope |
| Testing staging and applying to production | Policies, releases, clients, and privileges may differ | Verify evidence on corresponding builds/environments |

## 17. Practical exercises

### Exercise 1 — Classifying factors and strength

A company uses: password + security questions, password + SMS OTP, password + TOTP, password + Approve push, WebAuthn security key without UV required, and passkey with device UV.

**Task:** Build a table identifying **factor categories, whether the stated config meets MFA goals, phishing resistance, remaining risks, and cases requiring actual config inspection**. Explain why two authentication screens do not suffice to classify MFA.

**Hint:** Distinguish UP and UV in WebAuthn, factor independence, and recovery/session roles.

### Exercise 2 — Writing a risk-based MFA policy

The **Payments Portal** has three user types: read-only transaction viewers, beneficiary editors, and privilege/KMS administrators. There is an SSO login path and a mobile client.

**Task:** Write at least **six requirements** with ID, scope, accepted methods, reauth/step-up timing, control owner, tests, and evidence. Specify how to verify mobile does not bypass controls.

**Hint:** Do not hardcode fixed session/reauth durations without business/risk approval; requirements may reference a baseline.

### Exercise 3 — Designing a recovery flow

An admin loses their phone and calls helpdesk requesting an MFA reset. The caller may know the victim's email, title, employee ID, and date of birth.

**Task:** Describe the **threat model**, approved verification level, account protections while awaiting recovery, audit events, notifications, and post-reviews; identify who executes, who approves, and the risk owner.

**Hint:** Easily discoverable personal info does not prove the caller owns the account. Recovery carries risk comparable to re-issuing login capability.

### Exercise 4 — Detecting bypasses and assurance claims

The IdP reports 400/400 employees enrolled in MFA. Yet two local admin accounts exist on a legacy app, six vendor accounts exist, and one service account holds a long-lived token. The app checks no step-up on data exports.

**Task:** Write a properly scoped **claim–argument–evidence–limitations**. Redefine the enforcement coverage denominator by appropriate identities/flows without arbitrarily mixing machine identities. Propose five additional tests.

**Hint:** The IdP enrollment list proves enrollment status for **400 users in IdP scope**, not all system access paths.

### Exercise 5 — Testing step-up and sessions

A user completed MFA days ago. After logging back in via a recovery session, they attempt to modify a payout account. The frontend shows an MFA popup, yet the API accepts an `mfaCompleted=true` flag.

**Task:** Identify the design flaw. Write two negative tests for **API paths bypassing the frontend** and **stale auth contexts**, one positive test for valid step-up, and verify business state after rejected actions.

**Hint:** Never trust MFA flags from clients. Step-up must be verified server-side via trusted IdP/session context and bound to the action.

### Exercise 6 — Continuous operational assessment

An enterprise changes policy from TOTP to WebAuthn for admin accounts, without yet confirming enrollment, user verification, backups, recovery, or legacy APIs.

**Task:** Build a **rollout and assurance plan** covering inventory, testing, migration, recovery drills, security tests, logging, exceptions, metrics, and release decisions. Specify what evidence suffices to conclude "phishing-resistant MFA is in place" within the selected scope.

## 18. Checklist before concluding MFA effectiveness

- **Risk:** Which assets, privileges, and sensitive actions need protection against account takeover scenarios?
- **Factors:** Do methods genuinely prove two appropriate factor categories or merely two steps in the same category?
- **Phishing resistance:** If required by policy, are origin/RP binding and proper user verification conditions in place?
- **Scope:** Are users, admins, vendors, clients, legacy/local logins, and emergency paths included?
- **Workloads:** Do service/machine credentials have separate policies with governed privileges and lifecycles?
- **Federation:** Are IdP assertions/tokens validated per protocol with clear assurance semantics at the app?
- **Step-up:** Do sensitive actions verify level, freshness, session, and permissions server-side?
- **Recovery:** Do adding/removing/resetting factors enforce identity verification, approvals, alerts, audits, and sufficient limits?
- **Sessions:** Are anti-hijacking, lifetimes, session/token revocation, and post-incident handling planned?
- **Experience:** Do users have backup options, accessibility, and support without creating weak bypass paths?
- **Failure modes:** When IdP/devices/telemetry fail, are responses defined without silent fail-open?
- **Testing:** Are there negative tests for password-only, fallbacks, step-up, recovery, origin/UV, and legacy bypasses?
- **Evidence:** Are scope, population, policy/IdP configs, release, expected/actual, audits, and retests documented?
- **Exceptions:** Are risk owners, authorized decisions, expirations, compensating controls, and closure tracking present?
- **Continuity:** Do changes in apps, factors, IdP, session policies, vendors, or incidents trigger reassessment?

**Key takeaway:** MFA is not a "two-factor enabled" checkbox. In **identity assurance**, effectiveness comes from **choosing risk-aligned methods, binding the right identity and session, enforcing across all paths needing protection, tightly governing enrollment/recovery, and verifying with evidence**. A security assurance conclusion is valid only when it explicitly states **subjects, actions, strength, limitations, test outcomes, and how controls are sustained in operations**.
