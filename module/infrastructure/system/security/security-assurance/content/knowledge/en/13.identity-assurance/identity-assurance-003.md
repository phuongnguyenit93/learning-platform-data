# Authentication assurance: Evidence-based assessment of authentication assurance

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain what **authentication assurance** is and distinguish it from *identity proofing*, *authorization*, federated identity binding assurance, session safety, and transaction approval decisions.
2. Interpret how **risk levels, assets, user populations, and actions** determine requirements for authentication methods, trustworthiness, and evidence.
3. Understand the roles of **IAL, AAL, and FAL** in NIST digital identity guidelines, while avoiding treating them as an interchangeable rating scale.
4. Analyze common mechanisms: passwords, OTPs, multi-factor authentication (MFA), WebAuthn/FIDO2/passkeys, certificates, and cryptographic key-based authentication.
5. Build controls across the full lifecycle: **enrollment → authenticator binding → login → session → step-up → recovery → revocation → monitoring**.
6. Distinguish interactive human authentication from **service/workload authentication**, and define security requirements for OIDC, OAuth 2.0, tokens, mTLS, or equivalent mechanisms where applicable.
7. Design positive/negative/failure test scenarios, gather evidence tied to builds, configurations, and environments, and describe the boundaries of assurance conclusions.
8. Address step-up authentication scenarios for sensitive payment operations in Java/Spring Boot, construct risk–control–evidence tables, and make decisions within delegated authority.

This lesson belongs to the **Identity assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module establishes a methodology for **evidence-based assessment that a system meets security objectives** from risk analysis, requirements, and security controls to testing, auditing, remediation, and continuous monitoring in development/operations. Thus, **authentication assurance** does not stop at "login/MFA is enabled" but answers: **what evidence proves the system authenticates the right subject with the required confidence, in the right context, and at the right time?**

## 2. What is authentication assurance?

**Authentication** is the process of verifying that a subject requesting access has the right to use one or more **authenticators** bound to the corresponding account or identity. Authenticators can be a known secret, a possessed device/key, or a mechanism involving biometric characteristics, depending on the design.

**Authentication assurance** is the grounded level of confidence that **authentication workflows, methods, and results** meet the requirements established for a session or action under assessment conditions. It involves more questions than whether the login endpoint returns HTTP 200:

- Is there basis to trust that **the authenticator was bound to the right account** during registration or when adding a new method?
- To what degree does the method resist critical threats such as phishing, password theft, replay, or recovery channel hijacking?
- Does the verifier validate responses/credentials in accordance with the protocol and trust boundaries?
- Does the system distinguish fresh authentication, active sessions, elevated sessions, or account recovery states?
- Do parties receiving assertions/tokens check **issuer, audience, expiration, signature, and trust context**?
- When tokens, sessions, authenticators, or identities are revoked, does the system enforce policy accurately?
- Is there evidence from tests, reviews, and operations supporting these claims?

**Assurance is not an absolute probability that the person logging in is the "real" person**, nor does it prove that every post-login operation is legitimate.

### 2.1. A brief example

User A logs into a money transfer account using a password and an OTP code. The API accepts a request to transfer funds from Account B because the endpoint only checks that the user is logged in.

Here, **authentication may have occurred properly**, yet **account-level authorization failed**. Conversely, an API with solid permission checks but an easily hijacked account recovery flow still undermines confidence that the subject operating the account is authorized.

**Authentication assurance** must be considered alongside the identity lifecycle, authorization, and business controls, without merging those conclusions into a single "security passed" label.

## 3. Distinguishing identity proofing, authentication, federation, and authorization

| Activity | Question | Example |
| --- | --- | --- |
| **Identity proofing / enrollment** | Has the declared identity been established or corroborated reliably enough to issue an account? | Record verification process before creating a financial account |
| **Authenticator binding** | Is the device/key/credential genuinely bound to the authorized account? | Registering a new passkey after an eligible session and additional checks |
| **Authentication** | Does the current subject prove control over the bound authenticator? | WebAuthn challenge verified, login succeeds |
| **Federation** | Under what federation relationship can the relying party trust assertions/results from an identity provider? | Application uses OIDC to receive identity assertions |
| **Authorization** | What is the subject allowed to do with specific assets/actions? | Only the account owner may edit their transfer schedule |
| **Transaction authorization** | Are critical actions/transactions confirmed against transaction details and policy? | Confirming amount, recipient account, or requiring step-up |
| **Session management** | How is continuity of the authenticated context managed? | Session timeout, refresh rotation, logout, reauthentication |
| **Account recovery** | When an authenticator is lost, who may recover it and is the evidence sufficient? | Workflow to re-issue login methods with identity verification |

A system might have **rigorous identity proofing** alongside weak password login; or possess strong phishing-resistant passkeys for a self-declared account without document verification. The two scenarios differ in assurance.

## 4. IAL, AAL, and FAL: three axes not to be collapsed into one

The **NIST SP 800-63** digital identity guidelines use concepts that help organizations describe assurance levels across distinct activities. In practice, one must inspect the **effective edition and component documents**; this is a conceptual explanation and does not impose requirements from any specific edition.

| Term | Full name | Focus | Does not mean |
| --- | --- | --- | --- |
| **IAL** | Identity Assurance Level | Assurance level of the identity establishment/verification process (*identity proofing*) | Does not prove each login session is strong |
| **AAL** | Authenticator Assurance Level | Assurance level of the user authentication mechanism | Does not prove account names/documents were verified |
| **FAL** | Federation Assurance Level | Assurance level of assertion/federation mechanisms between parties | Does not replace authorization and data protection in the receiving app |

Levels are commonly cited as **IAL1/2/3, AAL1/2/3, and FAL1/2/3**, yet **each axis has its own criteria**. Do not say "AAL2 was achieved so IAL2 or FAL2 is automatically achieved."

### 4.1. What does AAL mean?

At a high level:

- **AAL1:** baseline authentication level per corresponding criteria; not identical to "merely having a password passes" if other conditions are unmet.
- **AAL2:** requires multi-factor authentication capability following rules/authenticator types meeting applicable requirements; must consider lifecycle, verifiers, channel security, and other conditions.
- **AAL3:** higher assurance goal with stricter requirements on authenticators, key protection, and phishing/impersonation resistance per the applicable edition.

These descriptions are **educational summaries**, not certification checklists. Specifics such as authenticator requirements, sessions, authenticator binding, syncable authenticators, and recovery must be verified against the **exact edition of the standard document**.

### 4.2. Examples of independent axes

An account verified through rigorous proofing yet logged into with only a password can have **higher proofing assurance than authentication assurance**.

A user creating an account with just an email and subsequently logging in with a phishing-resistant passkey can have **better session authentication confidence than legal identity confidence**.

An application accepting OIDC tokens from a trusted provider **without checking the audience** has a receiving-side assertion/token verification flaw, regardless of how strong the provider's login method is.

## 5. Defining risk-based authentication assurance requirements

Before choosing MFA or passkeys, identify **assets, subjects, actions, and consequences**.

Workflow:

1. **Identify subjects:** customers, employees, administrators, partners, workloads.
2. **Identify actions:** viewing low-sensitivity data, changing contact info, transferring funds, changing authenticators, granting privileges, exporting data.
3. **Identify consequences:** data exposure, unauthorized transactions, privilege alteration, account takeover, production disruption.
4. **Describe attack paths:** phishing, credential stuffing, malware, session theft, SIM swap, account recovery abuse, token substitution.
5. **Assess existing controls:** verifiers, MFA, risk signals, session lifecycle, transaction step-up, and recovery support.
6. **Select assurance level criteria:** based on risk appetite, policies, obligations, and organization-accepted evaluation methods.
7. **Set acceptance criteria:** testable factors, timing, tokens/sessions, and failure scenarios.
8. **Plan evidence:** tests, code/config reviews, IAM/IdP policies, logs, and items not directly verifiable.

### 5.1. Illustrative requirement matrix

| Context | Impact if session compromised | Design direction to consider | Evidence |
| --- | --- | --- | --- |
| Reading public information | Low | Login may not be required | Classification and boundary review |
| Viewing personal profile | Potentially high | Appropriate authentication, session controls, authorization | Login/session tests, account permissions |
| Adding a payee account | High | Reauthentication/step-up, risk checks, action confirmation | Step-up negative tests, audit trail |
| High-value money transfer | High or very high | Strong authentication per risk policy, transaction approval controls | Evidence of authentication and confirmed transaction details |
| Registering a new authenticator | Very sensitive | Protected binding, protected recovery | Enrollment/credential replacement tests |
| Production admin operations | Large blast radius | Appropriate phishing-resistant MFA, least privilege, short sessions, policy approvals | IdP/SSO settings, tests, access reviews |
| Machine-to-machine | Depends on workload permission scope | Workload authentication, key lifecycle, mTLS/signed assertions where appropriate | Trust config, certificate/token validation, IAM tests |

This matrix does not hardcode which AAL is mandatory for each action. Selection must follow **specific policies/standards and interpret the correct edition** rather than treating a "high risk" label as a certification basis.

## 6. Authentication factors and authenticators

Three fundamental factor categories:

| Category | Meaning | Examples | Risks to consider |
| --- | --- | --- | --- |
| **Something you know** | Secret information the user knows | Passwords, PINs by design | Phishing, guessing, reuse, exposure, replay |
| **Something you have** | Device/key or authenticator owned/controlled by the subject | Security keys, devices holding auth keys, OTP authenticators | Device loss, phishing on certain OTP types, sync/recovery |
| **Something you are** | Biometric characteristics | Fingerprints, facial features in suitable mechanisms | Spoofing, false accept/reject, privacy, template protection |

**Two passwords do not make MFA** because both belong to the knowledge factor. Similarly, password + security questions should not be assumed to constitute two independent factors.

### 6.1. Biometrics are not always an independent server-verified factor

For example, **unlocking a passkey with a fingerprint on a device** is typically a **local authenticator activation step**, while the server-side verifier checks the cryptographic response from the registered key. The server does not necessarily receive or compare the fingerprint.

Therefore, describe this accurately: "The cryptographic key on the device was activated following user presence/verification checks per the authenticator mechanism," rather than "the server verified the user's biometrics" unless corresponding evidence exists.

### 6.2. Independence between factors

MFA reduces certain account takeover paths when factors are hard to compromise simultaneously. However, if password, OTP, recovery, and sessions can all be controlled through **a single compromised email account**, the design may share a single point of failure.

Consider:

- Possibility of compromising the device, sync account, SIM, or email.
- Conditions for resetting authenticators.
- Whether the second factor can be approved through the same weak session.
- Possibility of tricking users into entering OTPs on a fake page.
- Evidence that the verifier actually enforces policy factors, not just displaying an extra UI step.

## 7. Passwords: a baseline control requiring full-lifecycle assurance

Passwords still exist across many systems. Assurance is not merely requiring "passwords must be long," but includes:

- **Enrollment:** passwords are set over protected channels, for the right account, and absent from logs/URLs.
- **Verifier storage:** secrets are stored using appropriate password hashing algorithms, properly configured, with policy update governance.
- **Rate limiting and anti-abuse:** reducing password guessing, credential stuffing, and resource abuse.
- **Handling breached/common passwords:** applying checks and guidance per chosen policy/standard.
- **Reset/recovery:** reset workflows must not be easier than compromising the account.
- **Session/reauthentication:** password changes have appropriate effects on active sessions, tokens, and alerts.
- **Notification and investigation:** detecting suspicious access without leaking details to account enumerators.

Never store passwords using **reversible encryption** for direct comparison, nor use general-purpose fast hashes not designed for user authentication passwords.

### 7.1. Credential stuffing vs. brute force

- **Brute force/guessing:** trying guesses of possible password values.
- **Credential stuffing:** using username/password pairs leaked from other sources.
- **Password spraying:** trying a few common passwords across many accounts to evade per-account thresholds.

Controls may require combining multi-dimensional rate limiting, breached-credential checks per policy, anomaly detection, MFA, and response processes. **Overly rigid lockouts** can be abused to cause DoS on legitimate accounts.

### 7.2. Password verification evidence

- Review secret storage mechanisms and related configurations.
- Negative tests with wrong passwords, replayed/reset tokens, password change requests.
- Controlled rate-limit test scenarios in authorized environments.
- Verify logs do not contain passwords/one-time codes.
- Assess bypass paths such as legacy APIs, admin resets, and recovery.

A "password strength: strong" UI indicator does not prove the verifier is secure or recovery is robust.

## 8. OTP, SMS, email codes, and limits of non-phishing-resistant MFA

**OTPs** can be delivered via authenticator apps, dedicated devices, or out-of-band channels depending on type. These mechanisms reduce exposed-password risks yet have notable limitations:

- Users can be tricked into entering OTP codes on fake sites; attackers relay codes in real time.
- SMS/telephony paths face risks such as SIM swap, carrier account takeover, call/message forwarding, or content exposure.
- Email codes depend on mailbox security; if email is also used for recovery, factors may lack independence.
- Codes can be replayed if the verifier fails to enforce expiration and single-use properly.
- Systems may have "skip MFA" paths via APIs/legacy logins or customer support tools.

**Do not label OTP "phishing-resistant" by default.** Phishing resistance is typically tied to cryptographic mechanisms designed to bind authentication to the verifier/origin without supplying easily relayable secrets.

### 8.1. Example of an accurate assurance claim

Do not write:

> SMS OTP is enabled, so the system is phishing-resistant.

Write instead:

> Logging in with a password plus SMS OTP helps mitigate certain cases where an attacker only knows the password. The mechanism still carries risks of phishing/code relaying and telephony hijacking; evaluate whether it meets the assurance level required for the assets and applicable standard edition.

### 8.2. When an organization switches methods

If a service migrates from SMS OTP to an authenticator app or passkeys, do not simply change a label in a checklist. Inspect **enrollment, migration, fallbacks, lost-device recovery, session validity, and evidence** to determine whether overall assurance genuinely improved.

## 9. WebAuthn, FIDO2, and passkeys in assurance

**WebAuthn** and the **FIDO2/passkey** ecosystem enable public-key cryptography authentication, typically capable of **binding keys to the relying party's domain/origin**, resisting common phishing scenarios better than re-entering passwords/OTPs.

Overview:

1. The user registers a credential with the relying party during an appropriately authenticated/authorized process.
2. The authenticator generates or uses a key pair; the private key is not transmitted to the server like a password.
3. The server stores the public key and required metadata.
4. At login, the server issues a challenge; the authenticator signs/proves using the private key.
5. The verifier validates the **challenge, relying party identifier, origin, signature, credential status, and user presence/user verification flags per policy**.
6. The outcome is bound to the account and creates a session with grounded assurance.

### 9.1. Where does phishing resistance come from?

The key factor is not whether the user touches a fingerprint sensor. Phishing resistance comes from **cryptographic binding to the relying party/origin and proper server-side verification**, preventing a fake site from simply harvesting codes to replay at the legitimate site.

However, verify:

- Was the credential registered to the right account or added by an attacker after account compromise?
- Are weaker password/SMS fallbacks still enabled and easy to substitute?
- Are appropriate policies enforced on origin/RP ID and domains/embedding?
- Are keys device-bound, synced, or exportable/recoverable in specific ways?
- Is the user notified when passkeys are added/removed or suspicious activity occurs?
- Does the server check all required assertion fields per library/standard criteria?

### 9.2. Syncable passkeys vs. device-bound credentials

**Syncable passkeys** allow users to authenticate across multiple devices, improving UX and recoverability, while introducing dependencies on the **security of the sync account and its recovery process**.

**Device-bound credentials** have different key-management properties and may suit contexts where organizations need added assurance regarding physical/hardware properties of the authenticator.

Do not conclude "every passkey automatically equals the highest assurance level." Choices must rest on authenticator type, phishing resistance, user verification, key protection, sync/recovery policies, and the **applicable assurance criteria edition**.

### 9.3. Claims that must be proven

| Claim | Suitable evidence |
| --- | --- |
| Only account-registered credentials are accepted | Registration/authentication negative tests |
| Challenges cannot be illicitly reused | Replay and expiration tests |
| Verifier checks origin/RP ID accurately | Protocol/config review, wrong-origin negative tests |
| Step-up genuinely uses policy-compliant authenticators | Auth events/contexts and runtime tests |
| Adding/removing authenticators is governed | Binding/recovery workflow tests and event records |
| Fallbacks do not cause unintended downgrades | Tests across login/recovery/legacy/API paths |
| Key management matches assurance level | Authenticator metadata, policy, and corresponding assessment |

## 10. Binding: linking authenticators to the right account

This is one of the most overlooked areas. A strong authentication factor can still yield **low assurance** if an attacker can bind their own key to a victim's account via a weak flow.

Attack example:

1. Attacker hijacks Alice's active session.
2. The portal permits adding a new passkey solely because the session is logged in, without risk checks or policy-mandated reauthentication.
3. Attacker adds their own credential.
4. Once the session is revoked, the attacker can still log in using the attached passkey.

Controls to examine:

- Does adding an authenticator require **proving current authority** commensurate with risk?
- Is the user notified via a trusted channel with a way to respond if the action is unrecognized?
- Are registration counts/rates limited and anomaly checks applied?
- Are device changes, recovery, and credential management checked per policy?
- Is it auditable **who, when, and under what session/conditions** attached or detached a credential?
- When account compromise is detected, can suspicious credentials and associated sessions be invalidated?

### 10.1. Changing authenticators is not an ordinary profile edit

Changing a display name and adding a login method carry different security impacts. Step-up, notifications, auditing, and support operator privileges must be designed around the **consequences of spoofing the action**.

## 11. How enrollment and proofing affect authentication interpretation

User registration or account provisioning must define **what is being authenticated**:

- Does the account merely represent a user-chosen self-declared identity?
- Are real-world identity assertions required by law/contract/risk?
- Are source data or verification workflows needed before issuing authentication credentials?
- Are critical attributes like phone numbers/emails properly linked and confirmed?
- Are there controls to prevent creating two accounts with access to the same asset?
- When identity attributes change, does that affect authenticators/sessions/authorization?

**Proving email control** does not automatically prove someone is the legal owner of a bank account. Separate identity proofing and authentication conclusions from transaction privilege checks.

## 12. Recovery is a second login path needing protection

**Account recovery** can become the easiest path to account takeover if its requirements are significantly weaker than regular login.

Scenarios:

- Losing a phone holding passkeys or an OTP app.
- Losing access to an old phone number/email.
- Forgetting a password while on an unfamiliar device.
- Account attacked and contact info changed by the attacker.
- User needs to replace an authenticator after an incident or hardware failure.

### 12.1. Control questions

1. What evidence permits account recovery? Is it proportional to consequences?
2. Who can initiate recovery, and are enumeration/abuse prevented?
3. Does recovery invalidate or affect old credentials/sessions per policy?
4. Are replay protections, validity windows, and attempt limits enforced?
5. Can support staff bypass MFA with overly broad privileges?
6. Do high-risk suspected cases have additional verification or legitimate delay workflows?
7. Are notifications, audits, and post-event investigation capabilities in place?
8. Does recovery affect the assurance level of the initial session and step-up rights?

### 12.2. Weak recovery breaks strong login factors

Suppose daily login uses phishing-resistant passkeys, yet "lost device" allows swapping authenticators solely with **easily guessable security questions**. An attacker can then go through recovery to hijack the account, bypassing passkey benefits.

The assurance report should state clearly that **the recovery path does not meet requirements**, rather than merely noting "FIDO enabled."

## 13. Session assurance: sessions can still be hijacked post-authentication

After the verifier succeeds, the application typically issues a session cookie or token. That opens a new assurance lifecycle phase.

Aspects to design:

- Session IDs/tokens are generated and protected against guessing/reuse/fixation.
- Cookies carry `Secure`, `HttpOnly`, and `SameSite` flags fitting browser flows alongside CSRF protection where applicable.
- Session duration, inactivity timeout, and absolute lifetime align with risk and organizational guidance.
- Reauthentication/step-up when changing authenticators, sensitive attributes, or executing high-impact transactions.
- Logout, revocation, token expiration, and session handling when credentials/roles change.
- Refresh token management and rotation/replay detection when using OAuth.
- Protecting sessions from leakage via logs, URLs, referrers, improper storage, or compromised pages.
- Distinguishing **previously authenticated** from **recently authenticated with a sufficiently strong method**.

### 13.1. "MFA at login" does not mean every current operation is strongly authenticated

A user completes MFA in the morning and leaves the session open all day. When requesting to change payout methods in the evening, the system may require **step-up or reauthentication** per policy.

Check:

- Is the timestamp of the most recent strong authentication reliably recorded?
- Can real MFA be distinguished from password-only login?
- Is authentication context proof accurately propagated across IdP, gateway, and application?
- If the session exceeds limits, does the system deny and require fresh authentication?
- Can an attacker bypass step-up via another API or request replay?

### 13.2. Cookies vs. bearer tokens

- **Session cookies:** require proper protection flags and CSRF/leakage defenses.
- **Bearer tokens:** whoever holds the token can use it within scope and lifetime; therefore storage, transport, logs, and recipients must be protected.
- **Proof-of-possession/token binding**, when properly designed, reduces certain risks of reusing stolen tokens, though it also requires verification and key lifecycle management.

Do not assume "using JWT is safer than session cookies" or vice versa. Both involve trade-offs and require distinct controls.

## 14. Step-up authentication and sensitive actions

**Step-up authentication** requires additional or stronger authentication proof when an action's risk exceeds what the current session supports.

Triggers to consider:

- Adding or changing a beneficiary account.
- Changing authenticators, recovery email/phone number.
- Transfers exceeding policy thresholds.
- Exporting bulk personal data.
- Granting special privileges or deploying to production.
- Aged sessions, changed device/risk context.

### 14.1. Step-up decision framework

```mermaid
flowchart TD
    R["Sensitive operation request"] --> S["Validate session and subject identity"]
    S --> A["Check authorization on resource/operation"]
    A --> B{"Session has sufficient and fresh auth context?"}
    B -- "No" --> C["Step-up per approved policy"]
    C --> D{"Verifier validates appropriate authenticator?"}
    D -- "No" --> X["Deny; no side effects"]
    D -- "Yes" --> E["Re-check policy, amount, payee, and state"]
    B -- "Yes" --> E
    E --> F{"Valid transaction authorization?"}
    F -- "No" --> X
    F -- "Yes" --> G["Execute under transaction integrity controls"]
    G --> H["Audit and assess residual risk"]
```

Step-up **does not replace authorization**: even strongly authenticated subjects must not edit another person's account. Furthermore, if transaction details change after step-up, evaluate **transaction binding/reconfirmation** rather than merely checking that an MFA code was used in the session.

### 14.2. Authentication ≠ transaction approval

An authentication challenge proves authority to use an authenticator; it does not inherently confirm the user **read and approved** the amount or payee account. For critical actions, designs may require explicit confirmation bound to transaction details, preventing post-approval modification.

Evidence must cover both **the authenticated subject** and **the operation ultimately executed by the system**.

## 15. Federation, OIDC, and OAuth: external authentication

In SSO architectures, applications may not check passwords or passkeys directly. The IdP handles part of authentication while the application receives assertions or tokens.

A common flow:

```mermaid
flowchart LR
    U["User"] --> RP["Application / Relying Party"]
    RP --> IDP["Identity Provider"]
    U --> IDP
    IDP -->|"OIDC assertion / token"| RP
    RP --> V["Token/assertion validation"]
    V --> AC["Authorization and action policy"]
    AC --> S["Business resource"]
```

Distinguish:

- **OIDC** provides a standardized identity and login layer built on OAuth 2.0.
- **OAuth 2.0** is an authorization framework; not every access token proves the user completed an authentication session at a specific confidence level.
- **ID tokens** generally help the relying party verify login info under OIDC, whereas **access tokens** access resources per corresponding scopes/protocols.
- Tokens are trustworthy only when the recipient **validates the right type, issuer, audience, signature/lifetime, and protocol conditions**.

### 15.1. What the verifier/application must check

- Trust configuration with issuer/IdP and keys retrieved from trusted sources.
- **Issuer**, **audience**, accepted signatures/algorithms, `exp`, `nbf` where present, token type, and appropriate constraints.
- OIDC/OAuth flow conditions such as state/nonce/PKCE or corresponding protections when required.
- Policies for handling `acr`, `amr`, `auth_time` if used to infer authentication context; must understand the **semantics of each value emitted by the IdP**.
- Account/subject mapping and handling when the IdP changes users, keys, names, or roles.
- Never assume every validly signed token grants access to resources.
- Never accept tokens from another service or wrong purpose merely because they share the same issuer.

### 15.2. ACR/AMR claims are not self-certifying

- `acr` may indicate authentication context class/level per inter-party contract.
- `amr` may describe methods/factor groups used.
- `auth_time` helps evaluate the actual authentication timestamp.

**Do not automatically infer `acr="high"` means AAL3** without a defined assurance mapping, contract, configuration, and IdP evidence. Likewise, an `amr` listing "mfa" does not prove phishing resistance or latest enrollment/recovery requirements.

## 16. JWT validation and Spring Security: right token type, right audience

Below is **illustrative pseudocode** for a Spring Boot API resource using bearer JWTs. It illustrates verification requirements, not a complete implementation, and does not guarantee compatibility across all Spring Security versions.

```java
public AuthenticationResult authenticateApiRequest(String rawBearerToken) {
    VerifiedJwt token = trustedJwtVerifier.verify(
        rawBearerToken,
        ValidationPolicy.builder()
            .trustedIssuer("https://id.example.invalid/realms/customers")
            .expectedAudience("transfer-api")
            .requireSignature(true)
            .enforceExpiryAndNotBefore(true)
            .restrictAllowedAlgorithmsToPolicy()
            .build()
    );

    // Do not use role, tenant, or authentication context
    // without verifying the provenance and meaning of claims.
    AuthenticatedPrincipal principal =
        principalMapper.fromVerifiedToken(token);

    return AuthenticationResult.authenticated(
        principal,
        token.authTime(),
        token.authenticationContext()
    );
}
```

These classes are **conceptual**, not built-in Spring Security APIs. In real implementations, use **maintained token-verification libraries** and appropriate resource-server/OIDC configurations rather than writing manual JWT parsers.

### 16.1. Checks beyond verifier logic

A validly signed JWT may still be unauthorized for use:

- Token expired or not yet valid.
- Audience belongs to a different resource server.
- Issuer is outside trust configuration.
- Token is not intended for this API type.
- Scopes/roles are insufficient for the action.
- Token stems from a session lacking required step-up authentication.
- Token fails to reflect revocation/context changes per policy.

Therefore, **authentication assurance ends with a trustworthy context**, after which authorization/transaction policies must decide based on that context.

## 17. Machine identity and workload authentication

In microservices, schedulers, brokers, workers, gateways, and deployment pipelines need mutual authentication. **Assurance principles still apply**, though human subscriber AAL levels should not be mechanically applied to workload identities.

Issues to inspect:

| Component | Risk | Potentially suitable control | Evidence |
| --- | --- | --- | --- |
| API → Broker | Fake producer emits events | Workload identity, publish ACLs, and channel protection | IAM/config review, negative publish tests |
| Broker → Worker | Unauthorized consumer reads messages | Consumer ACLs, key/cert management | Broker permission tests |
| Worker → Provider | Credential compromised or misused out of scope | Scoped credentials, mTLS/signed requests if contracted | Integration protocol tests, secret/IAM review |
| CI/CD → Production | Fake pipeline deploys artifacts | Strong workload identity, scoped deploy permissions | Pipeline identity/deploy audit |
| Service → Secrets | Workload reads secrets outside its function | Least-privilege IAM and scoped secret issuance | Runtime access tests |
| Service → Service | Internal caller spoofing | mTLS or token signed assertions per trust model | Mutual identity checks, cert/token lifecycle |

### 17.1. Do not trust "inside the private network"

A compromised service account can access internal resources if reliance rests solely on IPs or network connectivity. Workload identities must be authenticated at trust boundaries, privileges restricted, and credentials protected.

### 17.2. Managing key/certificate lifecycles

Machine-to-machine authentication can fail due to:

- Keys/certificates copied into images or repositories.
- Expired certificates causing outages or bypasses enabled upon errors.
- API keys shared across multiple workloads, preventing source traceability.
- Unclear rotation/revocation authority or old keys left unrevoked.
- Verifier failing to check peer name/identity/issuer accurately.
- Emergency flows allowing mTLS bypass without approval.

These scenarios must be entered into the **risk register, control design, failure tests, and evidence**.

## 18. Authentication failure, lockout, and resilience

A verifier designed to prevent abuse must still **withstand errors and overload attacks**.

Options:

- Rate limits and risk-based responses, not merely indefinite account lockouts.
- Error messages avoiding explicit disclosure of account existence when required by policy.
- Logging and monitoring for brute force, credential stuffing, and recovery abuse.
- Protecting authentication channels and IdP dependencies against network failures.
- IdP timeout handling policy: never auto-issue "authenticated" when verification cannot occur.
- Defining how the app surfaces login outages without opening bypasses for critical operations.
- Evaluating UX and accessibility for legitimate users; providing valid recovery paths.
- Separating user-input errors from infrastructure errors for investigation and operations.

### 18.1. Context-appropriate fail-closed behavior

When the **IdP fails to respond** and the system lacks valid authentication evidence, do not treat the request as logged in. However, if a prior session remains valid, permitting certain actions under session policy differs from **auto-permitting new logins**.

The design must define scenarios clearly to avoid two extremes: **insecure fail-open** or uncontrolled hard lockouts causing major outages with no recovery plan.

## 19. Threat modeling for authentication assurance

Illustrative scenarios:

| Threat ID | Scenario | Common weakness | Controls/evidence needed |
| --- | --- | --- | --- |
| AUTH-01 | Password hits credential stuffing | Uncontrolled reuse or abuse | Rate limits, risk detection, MFA tests |
| AUTH-02 | User tricked into entering OTP | OTP lacks phishing resistance | Phishing-resistant option, policy review, negative tests |
| AUTH-03 | Attacker registers new authenticator | Binding requires insufficient verification | Reauthentication, alerts, binding tests |
| AUTH-04 | Attacker hijacks via recovery | Reset weaker than primary login | Recovery flow review, abuse tests |
| AUTH-05 | API accepts JWT with wrong audience | Verifier checks signature but skips audience | Wrong-audience negative test |
| AUTH-06 | Session reused after logout/revocation | Incomplete session lifecycle | Revoke/expiry tests, token policy evidence |
| AUTH-07 | Step-up bypassed via alternate endpoint | Enforcement lacks complete mediation | Cross-path authorization and step-up tests |
| AUTH-08 | Workload impersonates payment worker | Shared secrets/overly broad IAM | Workload identity/mTLS/IAM reviews |
| AUTH-09 | Former personnel's role remains active | Stale token/cached policy and flawed deprovisioning | Change-of-role and access-revocation tests |
| AUTH-10 | App accepts token from unknown IdP | Faulty trust config/issuer validation | Wrong-issuer test |
| AUTH-11 | Authenticated session bound to another account | Flawed account mapping/binding | Subject mapping and negative tests |
| AUTH-12 | Monetary action occurs after details altered | Approval not bound to transaction | Transaction authorization integrity tests |

Some scenarios involve **authenticator theft**, while others involve **errors in verifying results or using post-auth context**. Do not lump them under a generic "MFA not strong enough" finding because their fixes differ.

## 20. Linking risk → control objective → evidence

Example control objective:

> **CO-AUTH-01:** All subjects accessing sensitive payment functions must be authenticated using methods meeting approved risk-based assurance levels, with properly bound authenticators, secure verifiers, and session/step-up/recovery flows that do not open unintended downgrade paths; status is supported by verifiable evidence within the defined scope.

Matrix:

| Risk | Requirements | Controls | Required evidence |
| --- | --- | --- | --- |
| AUTH-01: password guessing/stuffing | Prevent guessing and abuse per policy | Rate limiting, MFA, detection | Login abuse tests and policy/config |
| AUTH-02: phishing | Operations needing phishing resistance per policy | WebAuthn/FIDO2 or suitable method | Protocol review, login/fallback tests |
| AUTH-03: authenticator binding | Only sufficiently verified account owners may add/remove credentials | Reauthentication, alerts, audits, approvals when needed | Add/remove binding tests |
| AUTH-04: recovery | Recovery does not create an easy takeover path | Identity verification, one-time grants, secure support workflow | Recovery and helpdesk tests |
| AUTH-05: token substitution | Verifier only accepts tokens with right issuer/audience/type | Trusted JWT/OIDC validation | Wrong-issuer/audience/expired tests |
| AUTH-06: session theft/reuse | Sessions do not outlive acceptable conditions | Secure cookies, timeouts, revocation, rotation | Session lifecycle tests |
| AUTH-07: step-up bypass | All sensitive actions require sufficiently strong/fresh context | Centralized enforcement, reauthentication, action policies | Cross-path negative tests |
| AUTH-08: workload spoofing | Workloads have right identities and restricted privileges | mTLS/signed identity, scoped IAM | Service identity/credential tests |
| AUTH-12: transaction change | Approval matches executed operation | Transaction binding, integrity/idempotency | Changed-amount/payee tests |

**Do not tally "Pass" cells to declare assurance for the whole journey** if recovery or federation retains a bypass path with material impact.

## 21. Designing tests that can prove or refute claims

Testing only "login success" is not enough. Design tests tracking **every branch and trust boundary**.

### 21.1. Positive tests

- Subject with valid credentials logs in per method and policy.
- MFA/passkey registered in an authorized workflow succeeds at login.
- Session issued with proper context and time constraints.
- Authorized user performs standard operations within session limits.
- For sensitive actions, valid step-up leads to permitted action **after resource privilege and transaction detail checks**.
- Valid workload calls permitted services using the right identity.

### 21.2. Negative tests

| Test ID | Condition | Expected outcome |
| --- | --- | --- |
| T-AUTH-01 | Wrong password or unbound authenticator | Not authenticated |
| T-AUTH-02 | Expired, wrong, or reused OTP | Rejected, no new session issued |
| T-AUTH-03 | Replayed WebAuthn challenge | Response rejected |
| T-AUTH-04 | WebAuthn response with wrong origin/RP ID | Rejected per policy/protocol |
| T-AUTH-05 | Untrusted JWT issuer | API rejects |
| T-AUTH-06 | JWT audience intended for another service | API rejects |
| T-AUTH-07 | Expired/invalid JWT | API rejects |
| T-AUTH-08 | Valid session with insufficient auth level | Step-up required or action denied |
| T-AUTH-09 | Step-up succeeded yet caller lacks account access | No transaction created |
| T-AUTH-10 | Session logged out/revoked per policy | Cannot be reused illegitimately |
| T-AUTH-11 | Adding new passkey without meeting binding conditions | Credential not added |
| T-AUTH-12 | Already-used recovery token | Cannot recover again |
| T-AUTH-13 | Worker uses unauthorized identity | Cannot call provider or read secrets |
| T-AUTH-14 | User alters payee/amount post-approval | Unapproved details not executed |

### 21.3. Failure tests

- Slow/unavailable IdP.
- Failing recovery channel or delayed codes.
- Account loses primary authenticator.
- Tokens/cookies issued before user role or status changed.
- Concurrent requests to bind authenticators or validate the same challenge.
- System clock skew beyond policy tolerance.
- Support staff requesting bypass via helpdesk.
- IdP key rotation altering JWKS/verification trust.

Critical failure scenarios must have **approved risk levels and test environment scopes**; never run unapproved destructive tests in production.

## 22. Authentication context in a transaction: Gherkin example

```gherkin
Feature: Strong authentication for sensitive transfer actions

  Scenario: Authenticated customer views own transfer history
    Given Alice has a valid session accepted for viewing history
    And Alice is authorized for account A
    When Alice views the history of account A
    Then the permitted records are returned

  Scenario: A sensitive payee change requires approved step-up
    Given Alice has a valid session without recent required step-up
    And Alice is authorized to manage account A
    When Alice requests a sensitive payee change
    Then the action is not executed yet
    And an approved reauthentication or step-up is required

  Scenario: Step-up does not bypass object authorization
    Given Bob has completed strong authentication
    And account A belongs to Alice
    And Bob is not authorized for A
    When Bob attempts a transfer from A
    Then the transfer is rejected
    And no protected transaction side effect occurs

  Scenario: A stolen session cannot enroll a new authenticator alone
    Given an authenticated session is not sufficient for credential binding
    When a new authenticator is requested without required verification
    Then the authenticator is not linked to the account

  Scenario: A token intended for another API is rejected
    Given an otherwise valid token is issued for an unrelated audience
    When the token is presented to the transfer API
    Then the API rejects authentication
```

These are **acceptance scenarios describing desired behavior**, not evidence of executed runs. Test artifacts must be preserved and assumptions regarding accounts, sessions, authentication levels, and resource ownership verified.

## 23. What should authentication assurance evidence include?

A minimal evidence dossier:

| Metadata | Example |
| --- | --- |
| **Claim/control ID** | CO-AUTH-01 / CTRL-PASSKEY-01 |
| **Scenario/test ID** | AUTH-03 / T-AUTH-11 |
| **Version** | Release candidate, commit, image digest, IdP policy revision |
| **Environment** | Staging, production configuration snapshot, issuer/realm |
| **Authentication method** | Passkey, OTP, or actual method used |
| **Authentication context** | Event, timestamp, `acr`/`amr` if semantically contracted |
| **Verifier details** | Trust config, issuer/audience, policies, and accepted algorithms |
| **Result** | Pass, fail, partial, not tested; data-minimized logs |
| **Actor/condition** | Role, test device, authenticator type, session lifetime |
| **Evidence provenance** | Person/tool, timestamp, access-controlled path, integrity |
| **Limitations** | Untested fallbacks, out-of-scope recovery, production IdP differences |
| **Owner/decision** | Remediator and party authorized to review residual risk |

### 23.1. Evidence quality

A passkey login test on staging only supports conclusions for **the tested flow, build, and configuration**. It does not prove:

- All production users exclusively use passkeys.
- Legacy logins or recovery cannot bypass controls.
- Clients and authenticators satisfy requirements for all assurance levels.
- Token-receiving applications properly verify audience/issuer.
- Sessions are revoked under all compromise conditions.

**Evidence must have coverage commensurate with the claim.** Reports must disclose untested areas.

## 24. Evaluating design effectiveness and operating effectiveness

### 24.1. Design effectiveness

Question: if implemented properly, does the **authentication design** achieve target assurance against the considered threat scenarios?

Inputs:

- Risk assessment covering account takeover, phishing, recovery, and system privileges.
- User journeys, IdP/RP architecture, token/session flows.
- MFA, passkey, enrollment, recovery, and step-up policies.
- Federation trust, verifier, audience, and auth context design.
- Mechanisms preventing downgrade, bypass, fallback, legacy paths, and account mis-mapping.
- Security requirements for service identities and rotation/revocation.
- Test plan proving or refuting critical assumptions.

For example, a design with passkeys where recovery uses only easily guessable security questions may be **insufficient by design** for protecting financial accounts.

### 24.2. Operating effectiveness

Question: are controls **actively enforced and functioning** in the target system/assessment period as designed?

Evidence sources:

- IdP policies, login method configuration, and runtime enforcement.
- Negative/positive/failure integration tests on the corresponding build.
- Purpose-clear logs for enrollment/binding/recovery and step-up.
- Reviews of assertion-receiving apps and verifier settings.
- Periodic sampling of privilege grants and exceptions.
- Access/session revocation tests, incident response rehearsals.
- Token/credential lifecycle and IAM/config drift checks.
- Retest results after findings and decision history.

### 24.3. Reporting statuses to keep separate

| Status | Meaning |
| --- | --- |
| **Planned** | Control defined, not yet implemented |
| **Designed/reviewed** | Design reviewed, operation not yet proven |
| **Implemented** | Code and configuration deployed |
| **Verified in scope** | Evidence passes within the assessed scope |
| **Partially verified** | Some paths/methods pass, significant limitations remain |
| **Failed** | Results show control does not meet criteria |
| **Insufficient evidence** | Insufficient data to verify a claim |
| **Accepted exception** | Residual risk conditionally accepted by authorized party; not a passing control |

Avoid dashboards showing a green "MFA enabled" box while recovery and legacy logins remain unverified.

## 25. Case study: Authentication assurance for a Spring Boot transfer app

### 25.1. Context

Hypothetical system:

- Customers use a mobile/web app.
- An Identity Provider supplies login via password+OTP or passkeys for eligible accounts/devices.
- **Transfer API** written in Java/Spring Boot receives access tokens via a gateway.
- A database stores accounts and transaction histories.
- A scheduler, broker, and payment worker process recurring transfers.
- Payment providers and internal services are identified via workload credentials.
- Support team handles recovery workflows when customers lose devices.

Actions carry varying risk: viewing balances, adding payees, changing recovery phone numbers, and executing high-value transfers.

### 25.2. Illustrative assurance objectives

**CO-AUTH-CUSTOMER:** sensitive operations must require approved risk-based authentication levels, secure authenticator binding, no recovery/legacy downgrades, and propagation as a trustworthy context to the Transfer API.

**CO-AUTH-WORKLOAD:** API, broker, worker, and provider integrations authenticate accurate service identities and reject spoofed callers or out-of-scope credentials.

**CO-AUTH-SESSION:** sessions and step-up maintain accurate session age, state-change conditions, and revocation capability.

### 25.3. Hypothetical attack scenarios

A technical support group discovers:

- **F-01:** the main app requires step-up to add a payee, yet an old direct-called endpoint allows it without checking auth context.
- **F-02:** the resource server verifies JWT signatures yet omits audience restrictions, risking acceptance of tokens issued for other apps.
- **F-03:** helpdesk can bind a new recovery factor after verification unaligned with risk levels.
- **F-04:** worker service credentials are shared with an unrelated job.

These are **hypothetical findings for analytical practice**, not actual findings on any specific system.

### 25.4. Scenario-based evaluation

| Risk | Attack path | Affected claim | Action/verification |
| --- | --- | --- | --- |
| R-01 | Step-up bypass via legacy API | All sensitive ops require suitable context | Centralized enforcement, cross-endpoint tests |
| R-02 | Token substitution/wrong audience | API only trusts tokens with right purpose/issuer | JWT validation config, wrong-audience tests |
| R-03 | Helpdesk recovery enables takeover | Recovery does not weaken assurance | Recovery policy redesign, supervised tests |
| R-04 | Worker key used outside service | Accurate workload authentication and scope | Separate identities, rotate, IAM/mTLS tests |
| R-05 | Stale strongly authenticated session runs sensitive transactions | Context must be fresh per policy | Reauthentication timing tests |
| R-06 | Strongly authenticated user manipulates another's account | Authentication does not replace AuthZ | Negative object-level authorization tests |

### 25.5. Pre-release remediation workflow

1. Verify findings and scope with tests/configs on the exact release candidate.
2. Assess each scenario's risk level by impact and exposure.
3. Assign engineering, IdP team, AppSec, platform, and risk owner.
4. Fix paths missing step-up, verifier configurations, and recovery workflows.
5. Separate workload identities and issue/revoke credentials per policy.
6. Run positive/negative/failure tests on fixes, including legacy, direct APIs, and cross-account cases.
7. Update evidence, threat model, control matrix, and residual risk.
8. Submit to the authorized party for release or exception decisions per policy.

**Do not declare AAL or "phishing-resistant authentication fully achieved" based solely on one passing passkey test** while recovery/legacy paths remain unassessed.

### 25.6. When the IdP authenticates strongly yet the backend skips authorization

Bob uses a strong authenticator, logs in legitimately, and then invokes a transfer from Alice's account.

- **Authentication:** may satisfy session conditions.
- **Authorization:** fails if Bob is permitted to transfer Alice's money.
- **Assurance conclusion:** must not report "transaction secure" solely from passing authentication.
- **Remediation:** enforce object-level authorization and transaction integrity at domain boundaries.
- **Evidence:** Bob with a valid session is denied without altering DB/event/provider state; Alice can execute legitimate transactions.

This illustrates why independent yet connected assurance arguments are necessary.

## 26. Assurance YAML dossier template

The template below is solely for **expressing governance data and exercises**, not a mandatory module configuration file or certification of a running system.

```yaml
authentication_assurance:
  id: AUTH-ASSURANCE-TRANSFER-DEMO
  service: "scheduled-transfer-platform"
  release: "<build-id>"
  environment: "<target-environment>"
  purpose: "Risk-based assessment of login, step-up, and recovery"
  scope:
    included:
      - "Customer login and authenticator enrollment"
      - "Step-up for sensitive transfer actions"
      - "Account recovery and authenticator replacement"
      - "OIDC/JWT validation by transfer API"
      - "Session lifecycle and workload identity boundaries"
    exclusions:
      - "<out-of-scope-IdP-internal-operation>"
    assumptions:
      - "<IdP-contract-or-attribute-mapping-to-verify>"

  standards:
    reference: "NIST SP 800-63 family, edition to be confirmed"
    claimed_ial: "<not-assessed-or-assessed-level>"
    target_aal: "<policy-defined-level>"
    federation_assurance: "<assessed-separately>"
    applicability_notes:
      - "Do not infer IAL/FAL from AAL"

  risks:
    - id: AUTH-03
      scenario: "Authenticator illicitly bound after session hijack"
      objective_id: CO-AUTH-CUSTOMER
      current_risk: "<rating-and-rationale>"
      controls:
        - "AUTH-BINDING-01"
        - "AUTH-REAUTH-01"
      owner: "<authorized-risk-owner>"
      evidence:
        - id: EV-BIND-NEGATIVE
          method: "Authenticator binding negative tests"
          build: "<build-id>"
          artifact: "<protected-link>"
          result: pending
          limitations: ["<not-tested-recovery-paths>"]
      remediation:
        owner: "<engineering-and-identity-team>"
        due_at: "<approved-date>"
        retest_criteria: "Unauthorized binding denied; no credential added"
      residual_risk: not_assessed

  controls:
    - id: AUTH-TOKEN-01
      objective: "Only valid tokens with right issuer and audience are accepted"
      design_status: reviewed
      deployment_status: "<planned-or-implemented>"
      operating_effectiveness: not_assessed
      verification:
        - "Wrong issuer negative test"
        - "Wrong audience negative test"
        - "Expired/replayed token test where applicable"

    - id: AUTH-STEPUP-01
      objective: "Sensitive actions require approved recent auth context"
      design_status: reviewed
      operating_effectiveness: not_assessed
      verification:
        - "Sensitive action without step-up denied"
        - "Legacy API and direct invocation cannot bypass"
        - "Operation details remain authorized after step-up"

  decision:
    assessor: "<reviewer-role>"
    risk_owner: "<authorized-role>"
    release_status: pending
    rationale: "<link-to-evidence-and-limitations>"
    reassessment_triggers:
      - "Change to login, IdP, token, MFA or recovery policies"
      - "New legacy endpoint or sensitive operation"
      - "Credential compromise or suspicious binding event"
      - "Workload identity/certificate rotation or IAM drift"
```

Note: `claimed_ial`, `target_aal`, and `federation_assurance` should not declare specific numeric levels until **properly assessed against criteria of the referenced edition**. `residual_risk: not_assessed` differs from low risk.

## 27. Assurance governance: who owns decisions?

| Role | Responsibility |
| --- | --- |
| **Business/Service Owner** | States account takeover impacts, UX needs, and business continuity |
| **Risk Owner** | Determines risk treatment/acceptance within authority |
| **Identity/IAM Team** | Governs IdP, authenticator policy, token/session, and credential lifecycles |
| **Security Architect** | Designs trust models, assurance objectives, federation, and step-up boundaries |
| **Engineering** | Properly integrates verifiers/token validation, session/transaction enforcement |
| **Platform/SRE** | Manages workload identities, secrets, certificates, configs, and monitoring |
| **AppSec/QA/Assessor** | Proposes tests, verifies design/operating effectiveness, stores evidence |
| **Customer Support** | Executes recovery per procedure without bypassing security policies |
| **SecOps/Incident Response** | Monitors account takeover, credential compromise, and handles incidents |
| **Audit/Compliance** | Evaluates evidence and applicable obligations within assigned scope |

A small organization may combine roles, yet **implementers of MFA should not automatically hold authority to accept all residual risks**, especially for high-impact accounts or operations.

### 27.1. Approving exceptions

If operational needs require keeping a weak recovery method temporarily:

- State the **risk scenario, assets, subjects, scale, and duration** of applicability.
- Describe why remediation is incomplete and alternatives considered.
- Evaluate downgrade/fallback risks, compensating controls, and monitoring.
- Identify an owner, authorized approver, expiration date, and reopening triggers.
- Never mark the control as passing solely because an exception was approved.
- Remediation plans must include tests and retest milestones before closure.

## 28. Maintaining continuous authentication assurance

Authentication assurance shifts as systems, IdPs, and threat environments evolve. A maintenance loop:

```mermaid
flowchart TD
    T["Trigger: feature, IdP, incident, vulnerability"] --> R["Risk/assurance impact review"]
    R --> M["Update methods, flows, policies, controls"]
    M --> Q["Verification plan: login, binding, recovery, session"]
    Q --> E["Tests and config/runtime evidence"]
    E --> V{"Evidence supports objectives?"}
    V -- "Not yet" --> F["Finding, remediation, retest or risk decision"]
    F --> Q
    V -- "Sufficient in scope" --> D["Conclusion + residual risk + decision"]
    D --> O["Monitor, audit and periodic reassessment"]
    O --> T
```

Triggers requiring particular attention:

- Adding or removing a login method, MFA, passkey, or fallback.
- Changing email/phone recovery, helpdesk workflows, enrollment, or authenticator-binding policies.
- Changing Identity Provider, issuer, audience, signing keys/JWKS, redirect URIs, or OIDC client config.
- Changing access/refresh token lifetimes, session inactivity timeouts, or cookie configurations.
- Adding sensitive endpoints/roles/transactions requiring step-up.
- IdP or application discovering mismatched `acr`/`amr`/`auth_time` mappings.
- Credential leaks, account compromises, MFA fatigue alerts, or phishing incidents.
- Adding workload identities, service credentials, mTLS, or changing rotation mechanisms.
- Prior evidence becoming invalid due to changes in release, environment, roles, or policies.

### 28.1. Metrics to monitor

| Metric | Purpose | Limitations |
| --- | --- | --- |
| % sensitive actions with verified step-up enforcement | Coverage of high-risk operations | May miss legacy/API paths |
| % users enrolled in policy-compliant methods | Track adoption | Adoption does not equal compliance/assurance |
| Count of anomalous recovery/binding events | Detect takeover paths | Needs context; avoid assuming every event is an attack |
| Time to revoke compromised credentials | Measure response | Tokens/sessions/backup authenticators may vary |
| Token validation failures by type | Identify issuer/audience errors and abuse | Error spikes may reflect config rollouts |
| Evidence freshness on login/recovery flows | Do conclusions apply to current release? | Fresh results can still miss scenarios |
| Overdue MFA/recovery exceptions | Track unaddressed risk governance | Must not be hidden from dashboards |
| Incidents bypassing authentication via fallback paths | Spot systemic control gaps | Low numbers may mean lacking detection |
| Negative test rate per trust boundary | Coverage of critical tests | Cannot merely count test quantities |

A KPI like "99% MFA enabled" does not reveal whether **the remaining 1% includes privileged accounts**, or whether a recovery path bypasses the whole control. Metrics must be read alongside risk distributions and evidence.

## 29. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating authentication = authorization | Validly logged-in account accesses others' data | Check permissions separately by resource/business logic |
| Treating identity proofing = authentication | Identity strictly checked yet login sessions weak | Separate IAL/AAL/FAL and workflows |
| Recording "MFA enabled" as full assurance | Fallbacks/recovery/legacy paths can bypass | Assess the full lifecycle |
| Treating SMS OTP as phishing-resistant | Attackers can relay codes/hijack numbers | Select risk-based methods; assess phishing resistance |
| Assuming fingerprints are always server-verified | Misunderstanding user verification and key-based auth | Describe authenticator/server protocols accurately |
| Assuming passkeys always hit the highest level | Overlooks binding, sync, recovery, and verifiers | Verify standard/edition criteria and evidence |
| Skipping `issuer`/`audience` validation | Wrong-target tokens accepted | Verifier trust validation and negative tests |
| Trusting `acr="high"` as a specific AAL | Wrong mapping and assurance claims | Establish explicit semantic contracts and inspect IdP |
| Using access tokens arbitrarily as ID tokens | Wrong token/flow type, trust flaws | Distinguish OIDC/OAuth and token audience/type |
| Ignoring authenticator binding | Compromised session attaches new credentials | Reauthentication/approvals, alerts, and audits |
| Recovery relying solely on guessable questions | Attackers bypass primary MFA | Protect recovery commensurately with risk |
| Strong login session usable indefinitely | Step-up freshness uncontrolled | Time/context policies, reauthentication |
| Checking step-up only in UI | Direct APIs/legacy paths bypass | Complete mediation and cross-path tests |
| Using one workload secret across all services | Untraceable source, huge blast radius | Workload identities, scoped creds, and rotation |
| "SSO used, so resource server is safe" | Receiving apps fail to verify tokens properly | App-side token/assertion tests |
| Testing only login success | Misses replay, wrong audience, recovery abuse | Positive/negative/failure test matrix |
| Closing findings upon code merge | Production may not run new controls yet | Retest on target build/config |
| Confusing valid session with authorized transaction | Unauthorized or altered transactions | Object AuthZ and transaction binding/approval |
| Accepting unbounded exceptions | Unmanaged residual risk | Risk owner, expiry, compensating controls |
| Logging OTPs or bearer tokens | Credential exposure via observability | Redaction, access control, and log testing |

## 30. Checklist before concluding authentication assurance

- [ ] Described subjects, assets, actions, and account takeover scenarios?
- [ ] Selected **requirement levels per applicable risk policy/standard edition**?
- [ ] Separated **identity proofing, authentication, federation, and authorization**?
- [ ] Avoided inferring IAL/AAL/FAL interchangeably?
- [ ] Inventoried login methods and fallback/legacy paths?
- [ ] Enrolled and bound authenticators per policy?
- [ ] Evaluated MFA phishing resistance aligned with risk level?
- [ ] Verifier validates challenges/credentials/tokens with trusted sources and prevents replay?
- [ ] Checked tokens/assertions for issuer, audience, lifetime, type, and context?
- [ ] Established semantic contracts for `acr`/`amr`/`auth_time` if used for step-up?
- [ ] Designed/tested sessions/refresh/revocation and reauthentication?
- [ ] Enforced step-up for sensitive actions across **all entry points**?
- [ ] Independently verified transaction authorization and object-level authorization?
- [ ] Ensured recovery does not create an easier, uncontrolled takeover path?
- [ ] Adding/removing authenticators enforces permission checks, alerts, and audits?
- [ ] Workload/service identities carry appropriate permissions/credentials?
- [ ] Executed positive, negative, failure, cross-path, and credential lifecycle tests?
- [ ] Evidence records build, IdP/config revision, method, timestamp, environment, and limitations?
- [ ] Separately evaluated design effectiveness and operating effectiveness?
- [ ] Findings have owners, fix plans, deadlines, retests, and residual risks?
- [ ] Exceptions approved with authority, expiration, and triggers?
- [ ] Re-reviews triggered when IdP, user flows, credentials, or threat environments change?

A checklist helps ensure **weakening paths are not missed**; it does not replace assessments against formal standards or testing on specific systems.

## 31. Applied exercises

**Exercise 1 — Separating IAL/AAL/FAL.** A person opens an account using a self-declared email, logs in with a passkey, and an application receives an ID token via OIDC. Specify which conclusions belong to proofing, authentication, and federation; identify what information is still missing to declare assurance levels under a standard edition.

**Exercise 2 — Non-phishing-resistant MFA.** A team claims "password+SMS OTP prevents all phishing." Rewrite an accurate assurance claim, list attack paths, and propose upgrade options with evidence.

**Exercise 3 — Authenticator binding.** A logged-in account can add a new passkey without any other check. Design binding requirements, step-up conditions, audits, and negative tests for a compromised session.

**Exercise 4 — Recovery.** A user loses both their password and OTP device. Build a risk-based recovery workflow, helpdesk privilege limits, old-session revocation rules, and evidence.

**Exercise 5 — Token substitution.** Two resource servers trust the same issuer. One API accepts an access token issued for the other API because it skips audience checks. Describe the finding, root cause, tests, and fix using a proper token verification library.

**Exercise 6 — ACR/AMR.** The IdP returns `amr=["pwd","otp"]` and `acr="strong"`. The API infers the highest level was met. Explain why this is insufficient and what additional contracts/evidence are needed.

**Exercise 7 — Session and step-up.** A user completed MFA hours ago and wants to add a new beneficiary. Design a risk-based reauthentication policy, timestamp checks, anti-bypass controls, and error-session cases.

**Exercise 8 — Authentication vs. authorization.** Bob logs in with WebAuthn and holds a valid session, yet tries to transfer money from Alice's account. Design tests proving both controls independently.

**Exercise 9 — Machine identity.** A payment worker shares an API key with a reporting service. Analyze spoofing and blast radius; design credential/mTLS/IAM controls, rotation, and negative tests.

**Exercise 10 — Evidence quality.** An audit report merely says "MFA enabled." Draft an evidence plan covering login, fallbacks, recovery, verifiers, tokens, sessions, step-up, workloads, and configuration versions.

**Exercise 11 — Release decision.** Fifty login tests pass, yet recovery lets attackers add a new authenticator via a code sent to a compromised email. Write an executive summary for the risk owner detailing unmet claims, limitations, treatment, and retests.

**Exercise 12 — Continuous program.** The organization switches Identity Providers and launches passkeys in production. List triggers, prior evidence likely invalidated, responsibilities, and assurance tasks to repeat.

## 32. Conclusion

**Authentication assurance** is the **grounded** confidence level in the process of authenticating a subject using their account and authenticators within a defined scope, time, and context. It cannot be reduced to "has MFA," "uses passkeys," or "valid JWT." Assurance depends on **enrollment, authenticator binding and protection, verifier attack resistance, recovery, sessions, step-up, federation, and how the system consumes authentication outcomes**.

In **SECURITY_SECURITY_ASSURANCE**, the goal is maintaining a traceability chain: **assets/risks → requirement levels → authentication requirements → controls → positive/negative/failure tests → build/config-specific evidence → assurance conclusions → residual risk and actions**. Every conclusion must state clearly what was proven, which paths remain untested, and what changes force reassessment. **Only when both primary login paths and alternative paths plus related lifecycles are controlled does an organization have a sound basis to trust its declared authentication assurance.**
