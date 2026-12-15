# Authenticator assurance

## 1. What Is Authenticator Assurance?

**Authenticator assurance** is the level of confidence a system can place in an **authentication method and the evidence it produces** when concluding that the current principal controls the authenticator bound to an account. This assessment involves how the device or secret is provisioned, protected, used, verified, and revoked. A password, TOTP code, passkey, or certificate have different properties against phishing, replay, secret theft, and device spoofing.

In standards such as **NIST SP 800-63B**, the directly related concept is **Authentication Assurance Level (AAL)**: *the assurance level of the entire authentication process*. AAL is not merely a label attached to individual products or protocols. To achieve a given AAL, a system must examine **the combination of authenticators, enrollment and account-binding procedures, verification protocols, lifecycle management, sessions, and operational requirements** according to the applicable standard version and policy.

Within the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this topic connects credentials, passwords, MFA, passkeys, and certificates with tokens, sessions, identity federation, and account recovery. Understanding authenticator assurance helps design secure authentication flows, model trust boundaries, and defend against phishing, replay, and login abuse.

After this lesson, learners will be able to:

- Distinguish the strength of **a single authenticator** from the AAL of **a complete authentication event**.
- Recognize the practical meaning of AAL1, AAL2, and AAL3.
- Explain why "two steps" is not necessarily strong MFA, and why not all passkeys are equivalent.
- Establish step-up, reauthentication, session, and recovery policies based on risk and actually verified properties.
- Evaluate trust boundaries among the browser, authenticator, identity provider, application, and API.

> Principle: **assurance levels must be derived from a verified process**, not inferred from technology names, an "MFA enabled" label, or a client-asserted claim.

## 2. Four Questions Before Assigning Trust

Consider any login request. The system must be able to answer:

1. **What does the principal control?** A secret in memory, a personal device, a private key, a multi-factor authenticator, or merely a channel such as email?
2. **How was that proved?** Password matching, a one-time code, a cryptographic challenge, a verified signature, or an assertion from an IdP?
3. **Can an attacker intercept or relay the evidence?** Is the evidence bound to the origin, relying party, challenge, session, key, and intended recipient?
4. **Is the conclusion still valid at the time of use?** Is the authenticator still bound to the right principal, is the session still valid, did the user reauthenticate recently, and have any changes or recovery events occurred?

For example: the system receives a valid **password + TOTP code** and creates a session. This may be valid MFA under a policy, yet both values can be tricked into a phishing page and relayed almost immediately. If the system receives a valid **WebAuthn assertion**, verifying the signature, challenge, origin, and RP ID establishes different bindings that resist phishing and replay better. However, the exact AAL still depends on authenticator configuration and the **entire flow**.

## 3. Do Not Confuse AAL with IAL, FAL, or Access Permissions

Similar-sounding acronyms answer different questions:

| Concept | Central Question | Examples of What It Describes |
| --- | --- | --- |
| **IAL — Identity Assurance Level** | What confidence exists in the principal's real identity and attributes? | Identity proofing, documents, attribute verification |
| **AAL — Authentication Assurance Level** | How trustworthy was the recent authentication session in proving control of the authenticator? | Password, MFA, WebAuthn, hardware keys, and related protocols |
| **FAL — Federation Assurance Level** | How securely are identity assertions conveyed between the IdP and relying party? | Assurance related to binding and transmitting authentication information in federation |
| **Authorization** | What actions is the authenticated principal permitted to perform? | Allowed to read own profile but not granted administrative privileges |

An account may have a thoroughly verified identity profile yet use only a password to log in. Conversely, an anonymous account may use a strong phishing-resistant hardware key without ever providing a legal name. The two cases do not contradict each other: **IAL and AAL are two different dimensions**.

A user authenticated at a strong level does not automatically have permission to access every API. Authorization must still check the principal, resource, action, and policy at the resource server.

In identity federation, the consuming party must verify issuer, audience, signature, expiration, and assertion/token conditions; a valid ID token must not be treated as proof that all AAL or IAL requirements of the application have been satisfied.

## 4. AAL1, AAL2, and AAL3: Understanding the Right Scope

NIST SP 800-63B uses levels **AAL1, AAL2, and AAL3** to describe authentication assurance. Mandatory details regarding authenticator types, factors, channel protection, reauthentication timeouts, and lifecycle management **depend on the applicable standard version**. The following table provides conceptual orientation for learning and does not replace the normative requirement tables of the version an organization complies with.

| Level | Assurance Orientation | Appropriate Verification Types in Principle | Misconceptions to Avoid |
| --- | --- | --- | --- |
| **AAL1** | Basis to confirm the principal controls a linked authenticator | May use a single factor with standard controls, such as a properly handled password | AAL1 does not mean "absolute security" or phishing resistance |
| **AAL2** | Increases certainty through **multiple factors** under appropriate rules; includes additional protective requirements | Two factors from different categories or a multi-factor authenticator meeting requirements | Two codes sent to the same mailbox do not automatically form true MFA; AAL2 does not ensure every method is phishing-resistant |
| **AAL3** | Highest assurance level in the AAL model with strong requirements on cryptography, phishing resistance, and hardware-protected keys, among other requirements | Hardware cryptographic authenticator meeting criteria, using multiple factors and an appropriate ceremony | Not every passkey, biometric-enabled device, or certificate automatically achieves AAL3 |

**At AAL2**, authentication must satisfy appropriate multi-factor requirements; permitted authenticator types and phishing-resistance requirements must be checked against the actual standard version in use. Modern guidance promotes phishing-resistant options because OTP codes can be relayed by phishing proxies.

**At AAL3**, merely using "password + OTP," adding an email confirmation step, or combining two weakly protected mechanisms is insufficient to infer the highest level. Requirements for a key-protecting cryptographic authenticator, phishing resistance, and multiple factors are central; there are also detailed requirements on verification, devices, session establishment, and lifecycle.

### 4.1. Why AAL Cannot Be Inferred Solely from a Method Name

For example, the word "passkey" does not tell us:

- Whether the key resides in hardware and can be exported/synced elsewhere.
- Whether the authenticator was used with appropriate user verification this time.
- Whether the relying party properly verified the challenge, RP ID, origin, and signature.
- Whether the credential was enrolled/bound to the right account via a trusted flow.
- Whether the device, recovery, and additional factors meet the target level's policy.

**Syncable passkeys** and **device-bound passkeys** have different key management properties. Both can support phishing resistance via WebAuthn when properly implemented; however, a design requiring non-exportable/non-syncable private keys and strict hardware protection must verify that requirement specifically rather than assuming every passkey qualifies.

Similarly, the word "certificate" does not indicate whether the private key is held in hardware, whether the certificate has the right subject/scope, or whether the user performed any additional factor.

## 5. Technical Properties That Create Assurance

### 5.1. Factor Types and Independence

Three common authentication factor categories:

- **Something you know** — knowledge held by the user, such as a password/PIN.
- **Something you have** — something the user controls or possesses, such as a device holding a private key or a cryptographic token.
- **Something you are** — biometric characteristics in an appropriate verification workflow, such as a fingerprint/face used to unlock an authenticator.

**Two steps are not necessarily two factors.** For instance, entering a password and answering a secret question still primarily relies on information the user knows; sending two OTPs to the same channel does not provide expected independence. A **multi-factor authenticator** can combine device possession with on-device user verification and return cryptographic proof to the relying party.

Biometrics have error-rate limits, spoofing possibilities, and cannot be replaced once exposed. In many models, biometrics should only serve to **activate a protected authenticator**, rather than treating a face photo sent from a browser as sufficient proof to create a session.

### 5.2. Secret or Key Protection Capability

| Storage/Control Method | Potential Benefits | Risks and Considerations |
| --- | --- | --- |
| Password in memory, hashed server-side | Easy broad deployment; can be protected with good password checks | Phishing, reuse, credential stuffing, offline cracking if hashes leak |
| TOTP seed in authenticator | Codes change over time | Seed can be copied; OTP can still be relayed |
| Private key protected by OS or device keystore | Restricts key extraction in many configurations | Depends on key export, backup, device protection, and environment policies |
| Hardware key with non-exportable private key mechanism | Reduces secret extraction risk; supports proof of possession | Must check credential, attestation when applicable, lifecycle, and lost-device handling |
| Keys synced across devices | Improves usability and recovery | Assurance depends on sync account protection and corresponding requirements |

**"Encrypted key" does not mean "non-exportable key."** To evaluate assurance, one must know whether the key can be copied/synced, who controls the sync channel, and how the hardware/application protects it.

### 5.3. Phishing Resistance

A phishing-resistant authenticator must have a mechanism making authentication evidence intended for a **legitimate recipient** difficult to capture and immediately use against an impostor recipient. WebAuthn/FIDO2 uses public keys bound to the relying party and verification of **RP ID, origin, challenge, and signature**. A user led to a page with a different origin cannot produce a valid assertion for the real site's RP ID simply by typing a code.

OTP codes via SMS or TOTP apps lack the same origin binding; a fake site can trick the user into entering the code and relay it to the real site. Contextless push approvals can also be exploited via **MFA fatigue**. Number matching and clear action notifications help reduce accidental approvals, yet do not automatically turn push/OTP into a phishing-resistant mechanism equivalent to WebAuthn.

### 5.4. Replay Resistance

**Replay resistance** is the ability to prevent an adversary from reusing observed evidence to authenticate another time. Mechanisms may include:

- Random, unpredictable, time-bounded, transaction-bound challenge/nonce.
- Signature verification over data containing the current challenge.
- Codes/OTPs handled with proper time windows and anti-reuse rules.
- Binding tokens/credentials to a client or possession key when supported by the protocol.
- Attempt limits, resend limits, anomaly detection, and session revocation.

**An OTP changing every 30 seconds does not automatically guarantee replay resistance** if the server accepts the same value multiple times within that window. The system must enforce a one-time-use policy or equivalent control. Challenges must also be consumed/scoped per protocol rather than merely generated once.

### 5.5. Verifying the Right Recipient and Right Protocol

Properly verified evidence must have context: who issued it, for which relying party, for what purpose, and for how long it remains valid. With WebAuthn, verifying the signature while omitting origin or RP ID leaves a missing trust boundary. With OIDC, being able to decode a JWT payload does not mean the issuer, audience, signature, nonce, and expiration were verified per the flow.

The final output must be a **substantiated authentication result**, not just a string that appears well-formed.

## 6. Comparison Table of Common Authenticators

The table below serves to **compare technical properties**, not to automatically assign an AAL to a product. AAL also depends on method combinations, enrollment, configuration, policy, and standard version.

| Mechanism | Evidence Received by Verifier | Phishing-Resistant by Default Mechanism? | Key Risks / Verification Conditions |
| --- | --- | --- | --- |
| **Password** | Secret matching verifier | No | Guessing/credential stuffing, phishing, reuse; needs strong hashing, rate limits, and weak/breached password checks |
| **HOTP/TOTP** | Code generated from shared secret and counter/time | No | Phishing proxy, seed leak, relay and intra-window replay; brute-force defense |
| **SMS/voice OTP** | Code sent over telephony channel | No | SIM swap, porting, SS7/channel interception, relay; may be restricted by standards/policy |
| **Push approval** | Approval response on registered device | Not inherently | MFA fatigue, mis-approval, compromised device; action context and spam defense |
| **WebAuthn/passkey** | Signature over challenge and RP-bound data | Yes, when WebAuthn is properly implemented | Must verify origin, RP ID, challenge, UV/UP as required; key exportability affects certain assurance properties |
| **Hardware security key** | Cryptographic proof from device key | Yes if protocol and configuration support RP binding | Check key protection, attestation if required, user verification, enrollment, and recovery |
| **Client certificate / mTLS** | Proof of possession of private key in TLS, bound to certificate | Can resist relay with properly designed mechanism | PKI, chain, SAN/subject, revocation, EKU, key exportability, user presence/factor |
| **Device biometrics** | Local verification result used to unlock authenticator | No when standing alone | Needs anti-spoofing and binding to cryptographic evidence; photo/voice sent to server does not equal private key proof |

### 6.1. Where Do Password + TOTP and Passkey Differ?

Suppose a website requires a password and TOTP. An attacker controlling a fake site can relay both secrets to the real website within a short window. MFA still increases difficulty for the adversary compared to password alone, yet **it does not eliminate phishing relay**.

In WebAuthn, the authenticator generates a signature for a challenge corresponding to the real relying party and verified origin. A phishing page at a different origin cannot make the assertion serve as valid evidence for the real relying party under the standard protocol, even if the user visits the wrong page. That is why **phishing resistance** must be treated as a separate technical property alongside "how many factors."

### 6.2. Can a Single Passkey Be MFA?

Yes, depending on the ceremony and requirements. When a device holds a private key (possession/control factor) and requires **user verification** such as a PIN or local biometrics, the authenticator can satisfy a multi-factor model under policy. The server must check the WebAuthn flags and assurances; it must not infer this merely from the browser showing a fingerprint prompt.

If a method only checks **user presence** — a touch/tap gesture without verifying the specific user — it cannot automatically be treated as equivalent evidence to **user verification**. Those two concepts serve different purposes.

## 7. From Credential Enrollment to Authentication Event

An authentication event has good assurance only when the credential is **bound to the right principal**. If an attacker registers their own key onto a victim's account through weak recovery, valid WebAuthn signatures in subsequent logins can still lead to account takeover.

~~~mermaid
flowchart TD
    A[Establish identity/account] --> B[Enrollment: bind authenticator to principal]
    B --> C[Credential protection and lifecycle controls]
    C --> D[Authentication ceremony]
    D --> E{Valid evidence bound to right recipient?}
    E -- No --> R[Deny or re-challenge]
    E -- Yes --> F[Check factors, method properties, and policy]
    F --> G{Sufficient assurance for current request?}
    G -- Not yet --> H[Step-up or use stronger method]
    H --> D
    G -- Sufficient --> I[Create server-side authentication context]
    I --> J[Session or assertion/token for valid recipient]
    J --> K[Authorization for each operation]
~~~

### 7.1. Enrollment Must Be Trustworthy

When registering a password, new key, or additional authenticator, it is necessary to:

1. Identify the target account/principal from an authenticated, trusted context.
2. Require appropriate reauthentication before sensitive changes.
3. Verify the registration protocol properly (e.g., challenge, RP ID, origin, credential public key in WebAuthn).
4. Prevent unauthorized credential addition via a stolen session; consider old-channel notifications and waiting periods for especially dangerous changes.
5. Audit-log events and support inspecting/revoking authenticators no longer under control.

A flaw in the enrollment step can lower the system's practical assurance below what is advertised.

### 7.2. Recovery Also Falls Under Assurance

**Account recovery** is a common attack point. If an account requires a hardware device yet allows resetting all authenticators via a single weak email, an adversary can bypass the strong authentication mechanism through recovery.

Design must:

- Classify allowed recovery methods by risk/account tier.
- Verify control of recovery channels and prior session state.
- Limit attempts, prevent replay of recovery codes/links, and prevent enumeration.
- Require multiple checks or manual review when risk is high.
- Notify of changes, manage waiting periods, and revoke/rotate tokens and sessions when appropriate.
- Re-evaluate session assurance **after** recovery, rather than inheriting the high AAL of a lost credential.

The recovery path can be a separate security workflow. One must never assume "just passed email reset" equals "just performed hardware phishing-resistant authentication."

## 8. Session Assurance Does Not Last Forever

Once a user passes an authenticator, the server typically creates an **authentication context** and a way to maintain the session: a session cookie or an assertion/token for the client. Subsequent requests do not repeat the entire ceremony; they rely on the created state, lifetime, and trust conditions.

A useful authentication context may contain:

| Property | Meaning | Why It Matters |
| --- | --- | --- |
| Principal / subject | Authenticated account | Do not use email or display name as a security key |
| Authentication time | When the trusted authentication occurred | Supports reauthentication based on *freshness* |
| Verified methods | Methods **actually completed** | Do not trust a methods array self-sent by the client |
| Assurance context/profile | Which assurance policy was actually satisfied | Helps the policy engine decide whether step-up is needed |
| Phishing-resistant flag / property | Whether the ceremony met phishing-resistance requirements | Requires protocol and policy evidence, not arbitrary assignment |
| Session ID / token lifetime | Scope within which the session remains valid | Supports expiration, revocation, rotation |
| Issuer / audience in federation | Who attested, who is allowed to consume | Prevents trusting the wrong token or wrong tenant/issuer |

**Assurance is not a permanent label on an account.** A user might have two authenticators: one session logged in with a password and another with a passkey. The two sessions have different authentication contexts. Operations modifying sensitive data may require a sufficiently strong and recent authentication, even if the session is still logged in.

### 8.1. Reauthentication and Step-Up

- **Reauthentication:** requiring the user to authenticate again when elapsed time or risk exceeds allowed thresholds.
- **Step-up:** requiring an authentication mechanism meeting a higher assurance level before a specific operation.
- **Session renewal/rotation:** replacing the session identifier or re-bounding lifetimes per policy after significant events.
- **Session revocation:** revoking login state upon risk detection, credential change, logout, or account recovery.

Thresholds should be chosen based on the standard version and system risk. One should not write a fixed "standard" TTL for every AAL without examining specific standard and product requirements.

Illustrative requirement matrix example:

| Activity | Authentication Conditions That May Be Required | Additional Policy |
| --- | --- | --- |
| Reading public news | No authentication required | Rate limit if preventing abuse |
| Viewing personal profile | Valid session at baseline level | Check principal, resource ownership |
| Changing recovery email | Recent authentication and sufficiently strong method | Notify old channel, prevent takeover |
| Adding passkey or hardware key | Appropriate reauthentication | Audit-log, verify registered credential |
| Transferring money/changing payout info | Sufficiently high step-up per business policy | Verify transaction binding, limits, fraud checks |
| Accessing privileged systems | Authenticator and session meeting high requirements | Least privilege, time limits, monitoring |

These are **policy examples**, not a universal rules table stating that a given action always mandates a specific AAL.

## 9. Trust Boundary: Who Is Allowed to Assign AAL?

A common mistake is letting the frontend decide that the user has authenticated strongly enough. The browser can be tampered with, cookies can be stolen, and claims can be forged if unverified.

~~~mermaid
flowchart LR
    A[Browser/Client] -->|Credential or assertion| B[Auth Server / IdP]
    B -->|Verify protocol and policy| C[Trusted authentication context]
    C -->|Session or token/ID assertion| D[Application / RP]
    D -->|Appropriate access token| E[Resource Server / API]
    E --> F[Authorization decision per resource]
~~~

Important boundaries:

1. **Client → Auth server:** the server checks credentials and flow state. Client-sent fields like "MFA passed," "AAL3," or "hardware key used" are not evidence.
2. **Authenticator → verifier:** the verifier checks signatures/challenges or codes per protocol; protects against replay, phishing, abuse risks, and binds the authenticator to the account.
3. **IdP → relying party:** OIDC/SAML assertions must be verified for issuer, audience, signature, expiry, nonce, or equivalent flow constraints. The RP must trust the **IdP's assurance policy**, not merely a validly signed token.
4. **Client → API:** the API verifies that the access token matches the intended audience, lifetime, signature/introspection, and permissions. **An ID token is not an access token for APIs.**
5. **Session → operation:** the server decides whether the session is still valid and the authentication context is sufficient for the current operation; UI state is not the source of truth.

### 9.1. OIDC: `amr`, `acr`, and `auth_time`

OIDC claims help express part of the context:

- **amr** (*Authentication Methods References*): indicates methods reported as used by the IdP, per the IdP/protocol value set and interpretation.
- **acr** (*Authentication Context Class Reference*): references an authentication assurance class/context performed by the IdP.
- **auth_time**: actual authentication time, useful when the application requires recent user authentication.
- **iss, sub, aud, exp, iat, nonce** (when applicable): help verify the issuer, subject, audience, lifetime, and transaction binding.

Illustrative example of a **decoded payload**, not yet a token with a verified signature:

~~~json
{
  "iss": "https://login.example.test",
  "sub": "user_7c14",
  "aud": "backoffice-client",
  "iat": 1795320000,
  "exp": 1795320300,
  "auth_time": 1795319900,
  "amr": ["hwk", "pin"],
  "acr": "urn:example:authn:strong-phishing-resistant",
  "nonce": "random-request-bound-value"
}
~~~

The **acr** value in the example is a system-assumed class name, **not** a globally standardized AAL label. An RP can only interpret `acr` according to an **agreement established with the IdP**. Having `amr` contain `"hwk"` or `"pin"` does not by itself prove AAL3; the RP still needs to know how the IdP protects keys, verifies users, and manages sessions/recovery.

Assurance conclusions must not be drawn from **decoding JSON** or looking at claim names. The token must be verified with the right issuer/keys/algorithms/audience, while also bound to the transaction and agreed policy.

## 10. Engineering Model: Bringing Assurance into Policy Decisions

A testable approach is separating **verified events** from **action policy requirements**. The TypeScript types below are merely a design-thinking example, not a standard implementation library:

~~~ts
type AssuranceProfileId = "baseline" | "mfa-approved" | "phishing-resistant";

type VerifiedAuthenticationContext = {
  principalId: string;
  sessionId: string;
  authenticatedAt: string;     // ISO 8601, server-controlled
  verifiedMethods: string[];   // From trusted verifier/IdP, not client
  assuranceProfile: AssuranceProfileId;
  phishingResistant: boolean;  // Result from verified policy engine
  enrollmentPolicyVersion: string;
};

type ActionRequirement = {
  minProfile: AssuranceProfileId;
  requirePhishingResistance: boolean;
  maxAuthenticationAgeSeconds?: number;
};

type Decision =
  | { kind: "allow"; authorizationStillRequired: true }
  | { kind: "step_up"; reason: "assurance" | "freshness" | "phishing-resistance" }
  | { kind: "deny"; reason: "invalid-session" | "risk-policy" };
~~~

Profiles **baseline**, **mfa-approved**, and **phishing-resistant** are internal names for the example; they do not automatically correspond to AAL1/AAL2/AAL3. When claiming AAL compliance, an organization must have a **method matrix, policies, verification, and evidence documentation** matching the applicable NIST version. In real code, never compare assurance rank by alphabetical sorting of profile name strings.

Server-side pseudocode:

~~~text
function decideSensitiveAction(request, actionPolicy):
    session = verifySessionCookieOrToken(request)
    if session.invalidOrRevoked:
        return DENY_INVALID_SESSION

    authContext = loadServerVerifiedAuthContext(session)
    if authContext.missing:
        return STEP_UP_ASSURANCE

    if not policyEngine.meetsRequiredProfile(authContext, actionPolicy):
        return STEP_UP_ASSURANCE

    if actionPolicy.requirePhishingResistance
       and not authContext.phishingResistant:
        return STEP_UP_PHISHING_RESISTANCE

    if not policyEngine.isAuthenticationFresh(authContext, actionPolicy):
        return STEP_UP_FRESHNESS

    if riskEngine.requiresAdditionalControls(request, session):
        return RESTRICT_OR_STEP_UP

    return authorizePrincipalForAction(authContext.principalId, request.resource)
~~~

Do **not** let the browser assign `assuranceProfile`; the backend must derive it from a **verified ceremony** or an assertion from a trusted IdP. Once step-up completes, update the server-side authentication context and manage session rotation/scope per policy.

### 10.1. Notes on Protecting Tokens and Sessions

An access token is an **access-bearing artifact** to APIs; being a signed JWT does not guarantee it is phishing-resistant or proof-of-possession. With a **bearer token**, whoever possesses the token can use it within its valid scope and lifetime. Risk can be reduced via short TTLs, restricted scopes/audiences, storage protection, revocation, and sender-constrained mechanisms like DPoP/mTLS where appropriate.

Session cookies should have appropriate **Secure**, **HttpOnly**, and **SameSite** flags, combined with CSRF, XSS, session fixation, and session hijacking defenses; rotate session identifiers upon elevating authentication levels if required by design. Assurance of the authentication event **does not replace** session management controls.

## 11. Example: Designing a Flow with Per-Operation Assurance

Suppose an account management application lets users view basic data but requires strong authentication when changing recovery methods.

**Flow A — password login:**

1. User enters username and password.
2. Server checks the secret properly and evaluates rate limiting/credential stuffing.
3. Application grants only the level appropriate for single-factor operations; does not self-mark as "MFA completed."
4. When the user wants to change the recovery email, the backend returns a step-up requirement.
5. User completes an approved additional authenticator; the server verifies it before processing the request.

**Flow B — passkey login:**

1. Server generates a random challenge and maintains flow state bound to the relying party.
2. Browser/authenticator executes the WebAuthn ceremony.
3. Server verifies the registered credential public key, challenge, origin, RP ID, signature, required UP/UV flags, and other signals per policy.
4. Policy engine evaluates authenticator characteristics, user verification, and verified bindings; does not rely simply on the word "passkey."
5. If the session satisfies the operation's assurance and freshness requirements, the backend proceeds to check **authorization**.

**Flow C — recovery after losing a device:**

1. User proves control over prescribed recovery methods.
2. System evaluates risk, prevents abuse, and requires additional evidence/review when needed.
3. New credential is bound to the right principal through a secure flow; suspected compromised credentials or sessions are handled.
4. The new session carries only the **actual assurance level** of the authentication and recovery just completed, without unconditionally inheriting prior assurance.

| Scenario | Accurate Conclusion | Response |
| --- | --- | --- |
| Correct password, missing required MFA | Insufficient assurance for target login | Challenge next, do not issue full session |
| Valid OTP but relayed by phishing proxy | Can bypass a non-phishing-resistant MFA layer | Prefer migrating to phishing-resistant mechanisms and evaluate anomalies |
| Valid WebAuthn assertion without checking origin | Insufficient protocol verification | Do not trust event; fix verifier |
| Syncable passkey working properly | Has WebAuthn assurance per configuration | Evaluate key/UV/backup policy before assigning level |
| Verified hardware key but stale session | Assurance at auth time may be strong, freshness insufficient | Reauthentication or step-up |
| Valid ID token without RP contract on `acr` | Insufficient basis to infer AAL | Require trusted interpretation or use dedicated flow |
| Successful login but lacking resource permission | Authenticated does not equal authorized | Return authorization error or handle per API policy |

## 12. Threat Model: Ways Assurance Gets Inflated

| Error/Attack Type | Progression | Appropriate Control |
| --- | --- | --- |
| **Phishing and credential relay** | Attacker captures password/OTP and relays login session | Phishing-resistant methods like WebAuthn, origin/RP binding, abuse detection |
| **Replay** | An OTP or signed response is re-submitted | Unique challenge, lifetime, one-time acceptance when needed, signature verification |
| **MFA fatigue** | Repeatedly sending push prompts until victim taps approve | Request throttling, number matching/context, alerts, temporary lock, and user support |
| **Credential stuffing** | Reusing passwords leaked elsewhere | Multi-signal rate limiting, strong passwords, breached password detection, appropriate MFA |
| **Enrollment takeover** | Adversary uses stolen session to add their own authenticator | Reauthentication, step-up, notifications, and credential enrollment audit |
| **Recovery bypass** | Weak reset replaces strong authentication method | Commensurate recovery policy, anti-enumeration, and review of risky cases |
| **Key extraction/copy** | Private key is copied or synced to a compromised account | Hardware/non-exportable protection when required; device and sync controls |
| **Session hijacking** | Cookie/access token stolen after strong authentication | Secure session, TTL, rotation, revoke, risk-based reauthentication |
| **Token confusion** | API accepts ID token or wrong-audience token | Verify issuer/audience/scope/type, reject wrong-purpose tokens |
| **AAL claim spoofing** | Frontend sends `"aal=3"`, RP trusts unverified `amr`/`acr` | Rely only on trusted verifier or IdP; `acr` contract and audit evidence |
| **Downgrade/fallback** | Flow automatically falls back to password/email when strong authenticator fails | Clear fallback policy, limit scope/permissions, commensurate recovery |

Assurance controls must be tested on **error branches and fallback paths**, not only on the happy-path login flow. Real-world security is often determined by the path an attacker finds easiest.

## 13. Testing and Operational Evidence

Development teams should test **what the verifier and policy engine actually enforce** rather than relying on declared configuration.

### 13.1. Minimum Test Cases

1. **Wrong challenge:** a WebAuthn response generated for a different or expired challenge must be rejected.
2. **Wrong RP/origin:** an assertion with an invalid origin must not be accepted even if the signature looks valid.
3. **Missing user verification:** if policy requires UV, a response lacking appropriate UV proof must be rejected or re-challenged.
4. **Reused OTP:** an already accepted OTP must not be reused in violation of protocol rules.
5. **Multiple attempts:** password, OTP, and recovery brute-forcing must hit appropriate limits and monitoring.
6. **Wrong audience token:** the API must not accept a token issued for another client/resource.
7. **Expired session freshness:** an email change request when authentication is too old must trigger reauthentication.
8. **Enrollment from old/stolen session:** adding an authenticator must enforce step-up requirements.
9. **Recovery without sufficient evidence:** lost high assurance must not be re-granted by default.
10. **Client forging high AAL claim:** any client-supplied value must be ignored when the policy engine computes the level.
11. **IdP compromise or issuer switch:** relying party must reject assertions with wrong issuer/keys or outside trust configuration.
12. **Logout/revoke event:** revoked sessions/tokens must no longer be accepted according to the designed revocation mechanism and timing.

### 13.2. Proper Logging and Auditing

Structured events should be logged, such as: internal principal, verified methods, flow result/branch, timestamp, assurance profile, policy version, correlation ID, step-up requests, credential changes, and risk alerts. Do not log passwords, OTPs, private keys, raw tokens, recovery codes, or unnecessary biometric records.

Operational metrics to observe: MFA/step-up success rate, fallback/recovery counts, false lockout rate, phishing/credential stuffing, share of phishing-resistant authenticators, support resolution time, and cases where sessions were not properly revoked.

## 14. Authenticator Assurance Review Checklist

| Review Question | Trustworthy Design Criteria |
| --- | --- |
| Which operation requires what assurance level? | Policy exists by resource, risk, and business requirement |
| Which standard is the AAL target based on? | Standard name and version, detailed requirements, and evaluation method are specified |
| What evidence does the authenticator produce? | Protocol proves control of the appropriate secret/key |
| Is it genuinely multi-factor? | Verifies proper factor categories, not screen/OTP counts |
| Does it resist phishing and replay? | Origin/RP/challenge and freshness are verified at an authoritative point |
| Can the key be exported/synced? | Key protection is documented and configured to fit the target level |
| Is user presence distinguished from user verification? | Verifier checks flags/evidence per policy, not guessing from UI |
| Can enrollment be hijacked via an old session? | Step-up and controls exist for binding new authenticators |
| Does recovery downgrade assurance? | Post-recovery level is re-evaluated with appropriate controls |
| Who issued the `amr`/`acr` labels? | Trusted IdP/verifier, assertion verified and interpreted per contract |
| Does a session retain assurance too long? | Freshness, TTL, rotation, revocation, and step-up exist |
| Does the API verify the right token? | Checks issuer, audience, expiry, signature, and authorization |
| How does fallback behave when an authenticator fails? | Safe, accessible alternative path that does not auto-elevate level |
| Are there test and audit evidences? | Tests cover phishing/replay/recovery branches and operational metrics |

### Self-Check Questions

**1. A user enters a valid password and TOTP. Can we conclude this is a phishing-resistant method?** No. Two factors may satisfy MFA requirements in an appropriate configuration, yet TOTP codes can still be relayed by a fake page.

**2. A website verifies the WebAuthn signature properly but skips checking RP ID and origin. Should the session be marked phishing-resistant?** No. Relying party binding is an essential part of the assurance provided by the protocol.

**3. Can a cloud-synced passkey and a non-exportable hardware security key automatically claim the same AAL3?** No. Key protection, user verification, enrollment, and applicable standard requirements must be evaluated; do not assign AAL from technology names alone.

**4. A user had a strong session but just changed credentials via high-risk recovery. Should the old assurance remain?** Not by default. Recovery and binding can alter trust state, requiring session re-evaluation and revocation rules.

**5. An API receives a valid access token. Is it allowed to skip authorization?** No. Authentication/assurance and authorization are distinct decisions.

## 15. Key Takeaways

**Authenticator assurance** describes the trustworthiness of the authentication method and evidence; **AAL** describes the assurance level of **the entire authentication event** against a defined set of requirements. AAL1, AAL2, and AAL3 increase assurance requirements through different mechanisms and verification conditions, yet a specific level cannot be inferred solely from having a password, MFA, passkey, or certificate.

To design flows with appropriate trust, verify **the right principal, right authenticator, right relying party, right challenge, right factor requirements, right time, and right credential lifecycle**. Then protect sessions/tokens, check permissions at APIs, require step-up when needed, and keep recovery/fallback paths commensurate. Resistance to phishing, replay, and session hijacking must be enforced through testable protocols and policies, not merely assurance labels.
