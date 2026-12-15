# Authentication Assurance in IAM Identity Lifecycle Management

**Authentication assurance** describes the level of confidence that can be placed in the result of a subject proving control over their authentication method in a specific session or transaction. In enterprise systems, the question is not merely **whether login succeeded or failed**, but also **by what method, at what time, under which policy, and whether that result is secure enough for the action about to be executed**.

This lesson belongs to the **Authentication** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module studies the **Joiner–Mover–Leaver (JML)** identity lifecycle: identity verification, account enrollment, access provisioning, review, and revocation when users change roles or leave the organization. Authentication assurance connects closely with **IdP**, **SSO**, **MFA/passkeys**, **SCIM**, **RBAC/ABAC** authorization, service accounts, auditing, and preventing **residual access**.

**Opening scenario:** An employee logged in with a password to read a work schedule. The system does not necessarily have to permit that same session to approve a high-value payment. Sensitive operations may require stronger, fresher, and phishing-resistant authentication. However, completing strong authentication still **does not automatically grant approval permission** if the user lacks the appropriate business role.

## 1. What is Authentication Assurance?

When a system authenticates a user, the verifier must evaluate multiple factors:

1. **Authenticated account identity:** which account and stable identifier is this session bound to?
2. **Trusted enrolled authenticator:** is the password, TOTP, security key, or passkey properly bound to the account?
3. **Authentication mechanism:** does the method resist replay, phishing, or credential theft?
4. **In-session evidence:** were the challenge, signature, one-time code, or user verification step properly validated?
5. **Recency of authentication:** when did the proof of authenticator control take place?
6. **Session and usage context:** has the session/token been hijacked, expired, revoked, or used in the wrong application?
7. **Policy and risk level:** does the achieved assurance meet what the action/resource requires?

Together, these components produce a **contextual conclusion**, not a permanent badge on a user. An employee who owns a strong security key yet whose current session only authenticated with a weak method **is not automatically** treated as recently authenticated at a high level. Similarly, a session that achieved a strong level in the morning may require **reauthentication** when executing a sensitive transaction later that day.

### Comparing four easily confused concepts

| Concept | Core Question | Example | What It Does Not Guarantee |
| --- | --- | --- | --- |
| **Identity proofing** | Is the declared person genuinely bound to that identity record? | Verifying new-hire records and HR source. | The accessing user still holds a valid authenticator today. |
| **Authentication assurance** | Is proving control of the authenticator trustworthy enough for this session/action? | Logging in with a passkey with user verification. | That person is allowed to view all data. |
| **Federation assurance** | To what extent can authentication results transmitted across parties be trusted? | App accepts assertion from IdP via OIDC/SAML. | Permissions in target apps are always immediately up to date. |
| **Authorization** | What is the subject allowed to do on which resources? | Role and ABAC allow approving transactions only within department. | Login currently meets the required assurance level. |

**Principle:** IAL, AAL, FAL, and authorization are related yet **independent decisions**. A system requires the right identity, sufficiently strong authentication, trusted federation, and application permission checks.

## 2. Authentication Assurance Level (AAL)

In digital identity assurance frameworks such as **NIST SP 800-63**, Authentication Assurance Level (**AAL**) is used to describe the assurance requirements of an authentication mechanism. When building real systems, select the applicable **standard edition** and cross-check every requirement of that edition; the summary below is a **conceptual overview for learning**, not a substitute for formal compliance assessment.

| Level | General Meaning | Conceptual Example | Points Requiring Special Attention |
| --- | --- | --- | --- |
| **AAL1** | Baseline assurance; may rely on an acceptable single factor per standard requirements. | Login with an acceptable single-factor authenticator. | Password-guessing defense, channel protection, retry throttling, session management. |
| **AAL2** | Higher assurance with multi-factor authentication or a combination of mechanisms meeting corresponding requirements. | Password combined with a second authenticator; or a compliant multi-factor authenticator. | Two independent factors, replay resistance, authenticator lifecycle, and phishing resistance per policy/standard edition requirements. |
| **AAL3** | Very high assurance, with stricter requirements on cryptographic mechanisms, hardware/key protection, and verifier impersonation resistance per applicable standard. | Hardware-based cryptographic authenticator used in a flow satisfying all AAL3 requirements. | Do not infer AAL3 simply from owning a hardware key; must evaluate the full authenticator, verifier, session, and enrollment/recovery processes. |

**Do not define AAL by formulas like "AAL2 = always SMS" or "AAL3 = just buy a FIDO2 key."** An assurance level depends on **all technical and operational requirements**: authenticator type, proof of possession, secret/key protection, protocol security, reauthentication, attack resistance, and lifecycle.

### User capability vs. session assurance level

Distinguish:

- **Enrolled eligibility:** the account has authenticators permitted for the target AAL.
- **Level achieved in session:** the session actually used the required methods and checks per policy.
- **Level required by action:** a specific transaction requires a given AAL, recency, phishing resistance, or other conditions.

For example, Mai has a password, TOTP, and a security key. When Mai uses password + TOTP, the session may satisfy an MFA policy yet **one cannot therefore claim the session used the security key**. If an app requires phishing-resistant authentication for admin privilege changes, the IdP must prompt the appropriate step rather than merely checking whether a security key exists in her profile.

## 3. Authentication Factors and Authenticator Security Properties

The three familiar factor groups:

- **Something you know:** password or PIN known by the subject.
- **Something you have:** security key, device holding a private key, or possession-factor authenticator.
- **Something you are:** biometric characteristic used in a suitably designed and protected mechanism.

Two different passwords **do not create MFA** because they belong to the same factor group. One authenticator can combine two factors, such as a private key protected on a device requiring a PIN/biometric to use; the resulting assurance depends on the verifier and specific design.

| Method | Positive Properties | Risks/Limits | Usage Guidance |
| --- | --- | --- | --- |
| **Password** | Ubiquitous, easy to integrate. | Phishing, reuse, credential stuffing, guessing. | Protect via attempt limits, weak/breached password checks, and suitable MFA. |
| **TOTP** | Time-limited one-time code, widely used. | Can be phished in real time; seed requires protection. | Common MFA solution where stronger authenticators cannot yet deploy. |
| **SMS/voice OTP** | Accessible to many users. | SIM swap, porting, interception, phishing; limited assurance. | Use only where policy accepts and with migration alternatives. |
| **Push approval** | Convenient experience. | MFA fatigue, accidental user approval, device risks. | Number matching/binding, request rate limits, and anomaly alerts. |
| **WebAuthn/FIDO2 passkey** | Public-key crypto, bound to RP/origin, phishing-resistant when deployed right. | Depends on enrollment/recovery, key protection, and user verification. | Prioritize for sensitive accounts and phishing-resistant UX. |
| **Hardware security key** | Reduces key cloning risk with suitable hardware and config. | Device loss, provisioning governance, device support, and recovery. | Suits many high-assurance needs, yet entire session must still be evaluated. |

### Replay resistance, phishing resistance, and verifier impersonation resistance

Three critical yet distinct properties:

1. **Replay resistance:** evidence from a prior authentication cannot be replayed as fresh valid evidence. Random challenges or single-use codes help mitigate this risk.
2. **Phishing resistance:** a mechanism resistant to spoofed sites or intermediaries impersonating the verifier to capture secrets/evidence relayable to the real site. OTPs can be relayed, so OTPs alone are not phishing-resistant.
3. **Verifier impersonation resistance:** the protocol includes mechanisms defending against another party impersonating the verifier to harvest evidence reusable at the real verifier.

WebAuthn/FIDO2 uses public-key mechanisms bound to a **Relying Party ID** and verifies **origin/challenge** to resist phishing by protocol design. This does not eliminate risks of **session theft, account recovery hijacking, endpoint compromise**, or authorization bugs.

### Passkeys and user verification

In WebAuthn, **user presence (UP)** and **user verification (UV)** are different conditions. A key tap may prove presence while a sensitive policy requires a local user verification step such as PIN or biometrics per authenticator capability. When UV is required, the verifier **must validate the UV flag/condition strictly per protocol**, not infer it from the method name.

Synced passkeys and device-bound credentials carry different governance traits. For hardware requirements or very high assurance, evaluate **key sync/exportability, authenticator origin, attestation where usable, recovery**, and applicable standard rules. A passkey should only be called "non-exportable/non-copyable" when genuine technical evidence supports that conclusion.

## 4. Identity Proofing and MFA Enrollment Are the Foundation of Assurance

**How an authenticator is enrolled determines whether we trust it belongs to the right subject.** If an attacker uses a username and public information to enroll their own key, subsequent logins may be cryptographically strong yet bound to the wrong person.

A trusted chain typically involves:

1. Authoritative HR/partner source confirms the subject is eligible.
2. Identity proofing establishes linkage to the identity record at the needed level.
3. IAM creates or links a **stable subject ID** and IdP account.
4. User performs a sufficiently trusted **bootstrap** to enroll the first authenticator.
5. IdP verifies **proof of possession** of the new method: test TOTP code, WebAuthn registration response, or suitable evidence.
6. Registry binds the authenticator to the right account, storing timestamp, type, policy, and needed metadata.
7. At usage time, the verifier authenticates and determines the assurance level **of the actual authentication/session**.

**Never treat "TOTP seed stored" as "enrollment complete"** before the user proves they configured the method per policy. Likewise, for WebAuthn, the server must verify the challenge, RP ID hash, origin, registration data, and required flags before storing the public key in an active state.

### Risks from recovery

If the helpdesk allows "lost MFA? just call in and read your employee ID to reset," attackers can bypass every phishing-resistant mechanism. Therefore, **account recovery is part of authentication assurance**, requiring:

- Published and controlled request channels.
- Alternative identity/session verification at an appropriate trust level.
- Independent approval for privileged accounts when policy requires.
- Revocation of lost/suspected compromised authenticators and related sessions, followed by enrolling a new method.
- Security change notifications to trusted contact channels and auditing.

Never send OTPs, private keys, recovery codes, or passwords to the helpdesk over chat/email to "confirm." Recovery codes require protection, attempt limits, and single-use enforcement; they must never become a weak backdoor for admin accounts.

## 5. Authentication Flow and Assurance Evaluation

~~~mermaid
sequenceDiagram
    participant User as User / Authenticator
    participant App as Application
    participant IdP as IdP / Verifier
    participant Policy as Policy / Risk Engine
    User->>App: Request login
    App->>IdP: Redirect / authentication request
    IdP->>Policy: Fetch policy, risk, account status
    Policy-->>IdP: Required authenticator and assurance level
    IdP->>User: Challenge / MFA prompt
    User-->>IdP: Evidence from authenticator
    IdP->>IdP: Verify, anti-replay, binding, status
    IdP-->>App: Protected SSO result / assertion
    App->>App: Validate token/assertion and session
    App->>Policy: Check assurance + permissions + resource
    Policy-->>App: Allow / deny / step-up
    App-->>User: Access result
~~~

For a sensitive request, there can be **two control gates**:

1. **Authentication assurance gate:** does the current session hold the required authentication level, recency, and mandatory attributes?
2. **Authorization gate:** does the subject hold the role, permission, tenant/resource scope, and business approval?

Someone can PASS the assurance gate yet FAIL authorization, or vice versa. Never use a rule like "passed MFA so allow" to skip permission checks.

## 6. Session Binding, Tokens, and Authentication Recency

Authentication assurance does not live solely in the moment the user enters a factor. After the IdP authenticates, applications typically maintain a **session** or receive tokens. If the session is stolen, an attacker can use it **without going through MFA again**.

Controls to consider:

| Control | Problem Addressed | Implementation Points |
| --- | --- | --- |
| **Secure session cookies** | Reduces cookie exposure over insecure channels or scripts. | HTTPS, Secure, HttpOnly, suitable SameSite, CSRF and XSS defenses. |
| **Session rotation/binding** | Reduces session fixation and session confusion after login/step-up. | Regenerate session ID when elevating auth state; verify binding. |
| **Idle timeout** | Limits window when user leaves device unattended. | Duration based on assurance level and practical policy. |
| **Absolute timeout** | Blocks indefinite continuous use of long-lived sessions. | Force reauthentication per standard and risk requirements. |
| **Recent authentication** | Requires fresh authentication for sensitive operations. | Check authentication time, not merely token issuance time. |
| **Revocation / logout** | Reduces residual sessions after Leaver, lost device, or suspected compromise. | Block sessions/tokens at enforcement points and verify effect. |
| **Access token validation** | Blocks tokens with wrong source, wrong audience, or expired validity. | Verify issuer, audience, signature/introspection, expiry, and policy. |

### Why is token issuance time not always MFA time?

An IdP may issue a **new access token** from a refresh token without prompting the user for MFA again. In that case, the new token's issuance timestamp **does not prove** fresh strong authentication occurred. To verify recency, rely on authentication timestamps such as **auth_time** or trusted session metadata provided by the protocol contract, rather than misusing **iat** as proof of fresh user authentication.

When an app needs fresher assurance, it can send a **step-up/reauthentication** request to the IdP per protocol capabilities and verify the returned result, rather than assuming an old SSO session qualifies.

### Session hijacking is not solved by MFA alone

MFA can stop attackers from logging in with stolen passwords, yet cannot by itself stop attackers from using a stolen session cookie. Therefore, endpoint protection, adversary-in-the-middle phishing resistance, cookie hardening, risk monitoring, and reauthentication for sensitive actions remain necessary.

## 7. Authentication Assurance with SSO and Federation

In SSO, the IdP performs authentication while applications rely on that result. An application cannot tell exact assurance merely from "SSO login succeeded"; it must inspect **trusted assertions or session data**.

### With OpenID Connect (OIDC)

An illustrative **ID token** might contain:

~~~json
{
  "iss": "https://idp.example.org",
  "sub": "person-4821",
  "aud": "finance-portal",
  "exp": 1795000000,
  "iat": 1794999700,
  "auth_time": 1794999600,
  "acr": "urn:example:assurance:phishing-resistant",
  "amr": ["hwk", "pin"]
}
~~~

This is a **hypothetical payload**, not a validly signed token; **acr/amr** values depend on the IdP and **there is no universal mapping** from arbitrary strings to AAL. A system must:

- Verify signature, issuer, audience, expiry, nonce, and related OIDC flow requirements.
- Check **auth_time**, **acr**, **amr**, or agreed assurance metadata if present.
- Understand the IdP's **accreditation/contract**: a claim is only meaningful if the issuer enforces corresponding assurance mechanisms and policies.
- Never use an ID token as an access token to call protected APIs.
- Never blindly trust frontend-supplied claims or unauthenticated headers.

**acr** typically expresses an authentication context class per IdP convention; **amr** expresses methods used. They should not be interpreted mechanically by field names; for instance, an **amr** array does not itself prove all requirements of AAL3 or a phishing-resistant policy were met.

### With SAML

SAML can convey **AuthnContext** and authentication timestamps. Applications must validate assertion/response signatures, issuer, audience, validity conditions, and recipient per the deployment profile. **AuthnContextClassRef** may indicate an authentication class, though its meaning depends on the trust agreement; never map an arbitrary value to an AAL without an approved mapping.

### Federation assurance differs from authentication assurance

Even when an IdP authenticates users well, an application can suffer **token confusion**, accept wrong-audience assertions, skip signatures, or trust the wrong issuer. Therefore, protect **the issuer, assertion transport, receiver, and post-receipt session**. Trusting assertion exchange does not substitute for the trustworthiness of the underlying authenticator.

## 8. Step-Up Authentication for High-Risk Actions

**Step-up authentication** requires users to perform an additional or repeated authentication step to achieve needed assurance before a sensitive action. It does not necessarily mean "prompt OTP every single time"; the method should match risk and policy.

Examples:

- Reading an employee portal: baseline assurance per policy.
- Bulk exporting customer records: requires stronger authentication and approved export permissions.
- Changing recovery phone number or adding an MFA authenticator: requires **recent authentication** or commensurate recovery workflow.
- Granting admin privileges, changing policies, or transferring large funds: prioritize phishing-resistant methods, check authentication time, and enforce separate business controls.

~~~mermaid
flowchart TD
    R["Request to resource"] --> A["Verify session / token"]
    A --> P["Read action assurance policy"]
    P --> C{"Session has enough assurance and recency?"}
    C -->|No| S["Step-up via IdP / reauthentication"]
    S --> V{"Step-up verified?"}
    V -->|No| D["Deny + audit"]
    V -->|Yes| Z["Update trusted trust context"]
    C -->|Yes| Z
    Z --> B["Check RBAC/ABAC and resource"]
    B --> O{"Permitted?"}
    O -->|Yes| Y["Allow"]
    O -->|No| D
~~~

**Never treat step-up as complete on the client** merely because the UI displays "Verified." The backend needs verifiable evidence from the IdP/session service bound to the right user, session, action, or request when needed.

### Risks of constant MFA prompts

Repeatedly forcing reauthentication with weak methods can trigger **MFA fatigue** and raise the likelihood of accidental approvals. Sound policies tier by risk, require phishing-resistant methods where appropriate, and protect sessions to avoid needless prompts.

## 9. RBAC/ABAC Policies Combined with Assurance Requirements

**RBAC** defines permissions by role; **ABAC** decides based on subject, resource, action, and context attributes. Authentication assurance can serve as **one trusted attribute** used in policy, not a business permission itself.

| Attribute | Example | Trusted Source |
| --- | --- | --- |
| Identity | subject ID and active status | IdP, identity registry, HR/IGA |
| Role | FINANCE_PAYMENT_APPROVER | IAM/IGA or approved role source |
| Session assurance | Method level, phishing resistance, auth_time | IdP/verifier or trusted session service |
| Device | Managed/compliant, posture timestamp | MDM/UEM or trusted device check source |
| Resource | tenant, classification, transaction status | Application/data system |
| Action | read, export, approve, change-password | Trusted backend/router |
| Risk | device anomaly, sign-in risk, network context | Risk engine and authorized signal sources |

Example logical configuration:

~~~yaml
policyId: payment-approval
subject:
  employmentStatus: ACTIVE
  role: FINANCE_PAYMENT_APPROVER
authentication:
  requiredProfile: PHISHING_RESISTANT
  recentAuthenticationRequired: true
  maxAuthenticationAgeMinutes: 10
resource:
  tenantMatchesSubject: true
  paymentStatus: PENDING_APPROVAL
action: APPROVE
separationOfDuties:
  requesterCannotApproveOwnPayment: true
fallback: DENY
~~~

This is an **illustrative pseudoconfiguration**, not executable config for a specific IdP or PDP; the 10-minute threshold is merely a business example. Only consume assurance profiles after trusted mapping from real authentication events. **The FINANCE_PAYMENT_APPROVER role** is a necessary condition independent of having used a passkey.

## 10. Example Checking Assurance and Permissions in a Java Backend

~~~java
// Pseudocode: security context verified by backend from IdP/session,
// never read AAL or role from client-supplied headers/body.
ApprovalResult approvePayment(
        TrustedSecurityContext context,
        String paymentId) {

    UserIdentity user = userDirectory.requireActive(context.subjectId());
    Payment payment = paymentRepository.findById(paymentId)
        .orElseThrow(ResourceNotFoundException::new);

    if (!context.authentication().isValidNow()) {
        throw new UnauthenticatedException("session_not_valid");
    }

    if (!assurancePolicy.meetsRequiredProfile(
            context.authentication(), "PAYMENT_APPROVAL")) {
        throw new StepUpRequiredException();
    }

    if (!context.authentication().isRecentEnoughFor("PAYMENT_APPROVAL")) {
        throw new StepUpRequiredException();
    }

    // Check role, resource, tenant, and SoD SEPARATELY from assurance.
    if (!accessPolicy.hasRole(user, "FINANCE_PAYMENT_APPROVER")
            || !accessPolicy.canAccessTenant(user, payment.tenantId())
            || !payment.isPendingApproval()
            || payment.requesterId().equals(user.id())) {
        throw new AccessDeniedException("not_authorized");
    }

    return paymentService.approveWithinTransaction(payment, user);
}
~~~

This snippet **illustrates conditional structure**. Production systems must also control concurrency, payment integrity, transaction replay, CSRF, and decision-time validation; particularly sensitive transactions may require **transaction binding** between authentication and approval details per policy.

**Do not do this:** frontend sends JSON containing **aal=3** and backend trusts it directly. If an app needs assurance, it must derive context from verified tokens/assertions and understand how the IdP confirms methods.

## 11. Threats That Degrade Authentication Assurance

| Threat | Mechanism | Risk Mitigation |
| --- | --- | --- |
| **Credential stuffing** | Reusing passwords leaked from other systems. | Block breached password reuse, rate limit, and MFA. |
| **Phishing / AiTM** | Tricking OTP entry or hijacking sessions via spoofed proxies. | Phishing-resistant methods, session hardening, and anomaly detection. |
| **MFA fatigue** | Flooding push prompts until user taps approve. | Number matching, request limits, reporting suspicious prompts. |
| **SIM swap** | Hijacking a phone number to receive SMS OTP. | Restrict SMS in sensitive contexts, govern number changes. |
| **Enrollment hijack** | Self-enrolling an authenticator via stolen session/personal info. | Strong bootstrap, step-up, notifications, and binding controls. |
| **Recovery bypass** | Helpdesk resets MFA based only on guessable details. | Recovery matching target assurance, audit, and independent approval. |
| **Session theft** | Stealing cookies or tokens after strong authentication. | Session hardening, lifetime limits, revocation, check sensitive ops. |
| **Stale assurance** | Strong session from hours ago used for actions needing fresh auth. | auth_time and policy-based step-up. |
| **Claim spoofing** | App trusts client-sent claims or wrong-audience ID token. | Full token/assertion validation and trust agreements. |
| **Overclaiming AAL** | Labeling all passkeys/hardware keys AAL3 without evaluation. | Approved assurance mapping, checking every requirement. |
| **Downgrade path** | Admin account uses hardware key yet allows uncontrolled SMS recovery. | Protect login, enrollment, recovery, and fallbacks equally. |
| **Residual access** | Departed employee's old sessions/app tokens still work. | Deprovisioning with readback, session/token revocation, and testing. |

**High assurance does not mean unattackable.** It raises confidence in authentication evidence; endpoint, session, data, authorization, and operational defenses remain vital.

## 12. Authentication Assurance in Joiner–Mover–Leaver

### Joiner: establishing assurance from day one

A new hire must undergo **identity proofing** per policy, receive an IdP account, enroll MFA via a trusted bootstrap flow, and receive least-privilege access on the effective start date. If the user lacks an authenticator compliant with a sensitive role, the system may prepare the account yet **keep sensitive privileges inactive**.

Suggested flow:

1. HRIS emits a valid Joiner event with subject ID and effective date.
2. IAM/IGA verifies account creation eligibility and privilege approvals.
3. IdP permits enrolling the first authenticator via a secure enrollment workflow.
4. System confirms the method satisfies policy for the account/role.
5. SCIM/connectors provision permitted accounts and entitlements.
6. Applications validate session, assurance, and permissions when the user actually accesses.

### Mover: assurance requirements can change

When an employee moves from read-only roles to transaction approval or infrastructure administration, roles and authentication conditions must be **re-evaluated**:

- Revoke old unneeded privileges to prevent privilege creep.
- Grant new privileges after approval and **Separation of Duties (SoD)** checks.
- If the new role requires a phishing-resistant authenticator or session freshness, block sensitive operations until satisfied.
- Never assume previously enrolled methods or old-role sessions satisfy new role requirements.
- Review vault, service account, repository, and CI/CD admin rights from the old team.

Example: Lan transfers from Sales to Finance. Lan retains her valid SSO account and passkey, yet Finance access is granted only with approval; Sales access must be revoked in the IdP, CRM app, and related ACLs. **No need to re-enroll every authenticator** if existing methods remain trusted and satisfy the new policy.

### Leaver: assurance does not replace deprovisioning

A departed employee may hold a strong authenticated session created prior to their exit date. That **does not mean they remain authorized to access**. The organization must:

- Disable the account or login rights at the effective timestamp.
- Revoke sessions/refresh tokens and inspect unexpired access tokens per design.
- Deprovision groups/roles, local accounts, SaaS sessions, and target app permissions.
- Revoke device management rights, service accounts, vaults, or related local credentials.
- Read back and test effective access at critical systems; do not rely solely on an "IdP disabled" message.

A **high AAL in an old session** cannot override **employment status=INACTIVE** or revoked roles. Applications must enforce policies checking current status and permissions.

## 13. Service Accounts and Workload Identities: Do Not Mechanically Apply Human MFA

Service accounts, CI/CD jobs, microservices, or automated workloads typically **lack a human to type OTPs or approve push prompts** on every API call. For non-human identities, authentication assurance is designed with suitable mechanisms:

- Managed identities or workload identity federation with short-lived tokens.
- OAuth 2.0 client authentication (e.g., private_key_jwt or mTLS per platform capability).
- Workload/device-specific certificates, protected keys, and certificate lifecycle management.
- Restricting issuer, audience, subject, namespace, repository, environment, and trust policy.
- Rotating/revoking credentials, avoiding widely shared static secrets.

**Do not assign human authentication AAL labels** to workloads as if a job typed two factors. Assurance frameworks for human authenticators must be interpreted within proper scope. MFA should protect **humans administering** service identities, secrets managers, or trust policies; meanwhile automated workloads must prove machine/workload identity and undergo separate authorization.

When a service account owner goes through Mover/Leaver, the service may need to keep running, yet **the former owner's management rights must be removed**. If that person had access to long-lived private keys/client secrets, evaluate rotation/revocation by risk.

## 14. Designing Risk-Based Assurance Policies

Do not force every user and every operation through the costliest mechanism without assessing impact. IAM governance can:

1. **Classify resources:** public/internal/sensitive data; view, edit, export, admin privileges.
2. **Assess session-compromise impact:** data exposure, financial loss, configuration tampering, service destruction.
3. **Select authentication profiles:** factors, phishing resistance, recency, device posture, or AAL where policy applies standards.
4. **Define session lifetimes:** idle, absolute, and reauthentication per standards/risk.
5. **Design enrollment/recovery:** avoid creating downgrade paths breaking target assurance.
6. **Define IdP/SSO trust:** claims, assurance mapping, issuer, audience, refresh/step-up handling.
7. **Separate authorization:** roles, SoD, tenant, resource, and HR status must be checked separately.
8. **Test and review:** simulate stale tokens, lost MFA, Mover/Leaver, and policy changes.

### Illustrative requirement matrix

| Action | Expected Assurance | Additional Controls |
| --- | --- | --- |
| View work schedule | Baseline per policy. | Valid session, active account. |
| View internal reports | Risk-based MFA. | Report role/tenant. |
| Export customer list | Strong auth or step-up per policy. | Export permission, data scope, audit trail. |
| Approve large payment | Phishing-resistant method and recent auth. | Approver role, SoD, amount limits. |
| Change MFA authenticator | Recent auth or sufficiently assured recovery. | Notifications, audit, anti-enrollment-hijack. |
| Grant global admin | High assurance matching org policy. | Independent approval, PAM/PIM, time limits, monitoring. |

This is a **tiered example**, not a mandatory standard assertion for every industry or system.

## 15. Testing Authentication Assurance Quality

| Test Case | Expected Result |
| --- | --- |
| User logged in with password only; action requires MFA. | Prompt for additional auth step or deny. |
| Valid TOTP; action requires phishing-resistant method. | Do not automatically mark as meeting phishing-resistant requirement. |
| WebAuthn response has invalid challenge/origin/RP ID. | Deny; do not elevate authentication state. |
| WebAuthn lacks UV yet policy mandates UV. | Deny or require compliant method. |
| User has an enrolled security key yet current session didn't use it. | Do not rate session at the unused key's assurance level. |
| New access token issued via refresh token yet auth_time is too old. | Do not treat iat as fresh reauthentication; require step-up. |
| Frontend sends fake assurance claim or self-set header. | Backend ignores unless confirmed by trusted source. |
| ID token has wrong audience/issuer or invalid signature. | App rejects assertion/token. |
| Session stolen post-MFA. | Session and risk controls limit blast radius; sensitive ops re-require assurance as needed. |
| Reset MFA using only public info via helpdesk. | Disallowed; trigger approved recovery flow. |
| Employee role removed post-Mover yet old token retains role claim. | API checks current permissions or enforces revocation per SLA. |
| Leaver retains SaaS cookie from before exit date. | Session and API must reject operations past required revocation time. |
| User has high assurance yet lacks Finance role. | Authorization denies action. |
| Automated job has no human to enter MFA. | Use suitable workload auth; never disable security or use personal accounts. |
| System lacks assurance claims over federation. | Do not guess AAL; require IdP/app trust contract or alternative step-up. |

## 16. Auditing and Measuring Authentication Assurance

An assurance decision needs **explainable evidence** without exposing secrets:

| Event Type | Fields to Log (per data policy) | Audit Question |
| --- | --- | --- |
| Enrollment | Subject ID, authenticator reference, type, bootstrap method, timestamp, outcome. | Who enrolled the authenticator, via which check? |
| Authentication | Subject, method, verified assurance profile/claim, auth_time, IdP, outcome. | Why did the session pass or fail assurance? |
| Federation | Issuer, audience, protocol, token/assertion validation result, correlation ID. | Did the app trust results from the right source? |
| Step-up | Requested action, policy version, prompt/completion timestamps, outcome. | Did sensitive ops reauthenticate recently enough? |
| Recovery | Request, verification source, approval, revoked/added authenticators. | Is there a recovery path weaker than policy? |
| JML | Subject status, before/after permissions, account/session revocations, target systems. | Do transferred/departed users retain access paths? |
| Policy exception | Approver, reason, scope, expiry, compensating controls. | Are exceptions lingering or abused? |

**Never log passwords, OTPs, TOTP seeds, private keys, recovery codes, session cookies, or live tokens.** Where correlation is needed, use reference IDs and permitted metadata with appropriate log access controls and retention.

Useful metrics:

- **Phishing-resistant adoption:** share of in-policy accounts possessing phishing-resistant authenticators and actually using them on required transactions.
- **Assurance policy compliance:** share of sensitive requests processed with compliant assurance.
- **Step-up success/failure:** split user errors, device support issues, policy blocks, and attack signals.
- **Recovery bypass incidents:** cases of authenticator recovery/replacement violating policy.
- **Stale authentication attempts:** requests with old auth_time requiring step-up yet attempted anyway.
- **Session/token residual exposure:** duration old sessions remain effective post-Leaver, compromise, or revocation.
- **Federation claim coverage:** share of apps able to verify required assurance profiles instead of guessing.
- **Authenticator lifecycle drift:** stale, lost, unowned, or role-mismatched methods.

Do not measure only "MFA enabled" rates: accounts with OTPs and weak recovery may still miss phishing-resistance goals; conversely, an unused strong method in a user's profile does not prove the current request achieved assurance.

## 17. Practice Scenario: Elevating Assurance on Mover to Finance

### Context

Huy is a sales representative who normally logs into SSO using password and TOTP. Huy transfers to Finance to approve bounded payments. Under the new policy, this duty requires a **phishing-resistant method, recent authentication**, and an approved approver role.

### Step 1 – Assess existing permissions and methods

IAM receives the Mover event from HRIS. Huy's account already completed identity proofing previously, yet unneeded Sales permissions must be removed. The IdP shows Huy enrolled TOTP, yet lacks an authenticator meeting Finance's phishing-resistant profile.

**Do not enable approval rights merely because Huy successfully logged in with TOTP.** At the same time, there is no need to delete his IdP account or redo proofing from scratch without an identity-related reason.

### Step 2 – Enroll and verify new authenticator

Huy is prompted to enroll a passkey/security key through an adequately assured enrollment session. The IdP validates the WebAuthn flow, RP ID, origin, challenge, and user verification per policy. The method is bound to the right subject ID and audited. If a higher policy mandates hardware guarantees, the organization must inspect **authenticator type and key protection**, not merely the passkey label.

### Step 3 – Grant new permissions and revoke old permissions

IGA checks approvals, SoD, and removes invalid Sales roles/ACLs. Finance groups and the approver role are granted only within allowed scope. The Finance app checks roles on **every transaction**, not merely relying on Huy having logged in.

### Step 4 – Step-up for sensitive transactions

When Huy requests payment approval, the app inspects session context. If the session only holds TOTP or auth_time exceeds the limit, the app prompts step-up via the IdP. Even after the IdP returns verified assurance context, the backend still checks amount, tenant, status, and rules forbidding self-approval.

### Step 5 – Auditing and subsequent Leaver

Logs record methods used, auth_time, policy version, permissions, and approval decisions. Should Huy later leave, Finance permissions, sessions/refresh tokens, and app accounts must be revoked; **never let a previously high-assurance session keep working** past the termination timestamp.

## 18. Self-Check Questions

**Question 1.** An account has an enrolled passkey, yet the current session logged in via password + TOTP. Can we assert the session used a phishing-resistant method?

**Answer:** No. Assurance must be based on the method actually used and verified in the session, not merely the list of enrolled authenticators.

**Question 2.** Does MFA equal AAL3?

**Answer:** No. AAL3 imposes stricter requirements per applicable standards; an arbitrary MFA combination does not automatically reach AAL3.

**Question 3.** Why doesn't a valid OTP necessarily resist phishing?

**Answer:** Attackers can trick users into entering OTPs on spoofed sites and relay unexpired codes to the real verifier. WebAuthn binds to RP/origin to mitigate that attack class.

**Question 4.** Why use auth_time instead of iat when checking MFA recency?

**Answer:** Tokens can be re-issued without requiring fresh user authentication. auth_time, when provided and properly verified by the IdP, reflects the authentication event time; iat only reflects token issuance time.

**Question 5.** May an employee authenticated with a security key view Finance data outside their tenant?

**Answer:** No. Assurance checks authentication trustworthiness, while authorization must verify role, action, tenant, and resource per policy.

**Question 6.** Why is MFA reset via helpdesk a point needing special protection?

**Answer:** If an impersonator can register a new factor using easily guessed info, they can bypass strong authenticators. Recovery needs appropriate assurance, approval, and auditing.

**Question 7.** Does locking the IdP at Leaver guarantee all applications lose access immediately?

**Answer:** No. Some SaaS apps use local sessions, self-contained access tokens, or local permissions. Deprovisioning must be executed and verified at each enforcement point.

**Question 8.** Why shouldn't automated jobs be forced to type OTPs to call APIs?

**Answer:** Non-human workload authentication needs machine-to-machine mechanisms like managed identities, federation, or mTLS. Human MFA should protect workload operators, not replace job credential and permission governance.

---

**Remember:** Authentication assurance is **the trustworthiness of authentication evidence in a session or action**, not a permanent badge on an account. IAM systems must combine **the right identity, securely enrolled authenticators, attack resistance, valid sessions, reauthentication/step-up where needed**, and **independent authorization**. Within the **Joiner–Mover–Leaver** lifecycle, assurance must be re-evaluated as privileges and risks change, and must never become an excuse to preserve access after an identity has been revoked.
