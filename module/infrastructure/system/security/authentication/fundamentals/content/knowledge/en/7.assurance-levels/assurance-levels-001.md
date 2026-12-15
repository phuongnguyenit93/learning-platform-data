# Authentication assurance

> **Chapter:** Assurance Levels  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery; models trust boundaries and prevents phishing, replay, and login abuse.
>
> **Core question:** After a principal successfully logs in, **how much basis does the system have to trust that the accessor actually controls the registered authenticators**, and is that level of assurance sufficient for the action about to be performed?

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **authentication assurance** and **Authenticator Assurance Level (AAL)**, as well as the limits of a successful authentication result.
2. Distinguish **AAL** from **Identity Assurance Level (IAL)**, **Federation Assurance Level (FAL)**, and **authorization**.
3. Recognize the practical meaning of AAL1, AAL2, and AAL3; explain why formal AAL cannot be inferred solely from the method name or the number of login screens.
4. Analyze the impact of phishing, replay, token/session theft, compromised devices, and weak recovery flows on the assurance level.
5. Design **step-up authentication** decisions based on risk, authentication freshness, and permissions on the resource.
6. Describe how an application receives, verifies, and uses **authentication context** from a server or Identity Provider without trusting client-asserted data.

## 1. Why Do We Need to Evaluate Authentication Assurance?

Suppose a system provides three operations:

- Reading public announcements.
- Viewing a personal profile and payment history.
- Changing a recovery method, adding a new login key, or transferring a large sum of money.

Using a single answer — **"logged in"** — for all three operations ignores the difference in consequences if the account is impersonated. A session established only with a password may be suitable for some tasks but does not meet the policy for sensitive operations. Conversely, requiring heavy additional challenges on every operation increases friction and can drive users toward less secure habits.

**Authentication assurance** describes the degree of confidence achieved from the **authentication process**, within the scope of defined threats and security requirements. In other words, the system examines whether authenticator verification is strong enough to trust that the requesting principal controls the authenticators bound to the claimed identity.

Assurance is not an absolute probability such as **"99.9% sure this is Minh."** Nor does it prove that:

- The account holder is the person with a real-world legal identity if they have not gone through an appropriate identity proofing process.
- The user has permission to read or modify every resource merely because login succeeded.
- The device, browser, network, and all software are uncompromised.
- The person currently controlling the session is still the same person who authenticated earlier.
- An unexpired token has definitely not been stolen.

Authentication assurance is **one component in a trust decision**, alongside identity proofing, authorization, account status, session integrity, and transaction risk evaluation.

## 2. Concepts to Distinguish

| Concept | Main Question | Example |
| --- | --- | --- |
| **Identification** | Which account does the principal claim or get referenced as? | Internal user ID, issuer–subject pair. |
| **Identity proofing** | What basis links the digital record to a real-world person/organization? | Evidence verification process when opening an account subject to identification requirements. |
| **Authentication** | Does the principal present valid proof of a registered credential? | Verifying a password or a WebAuthn signature over a fresh challenge. |
| **Authentication assurance / AAL** | What level of assurance does the authentication process achieve against a specific set of requirements? | A flow meeting the policy corresponding to AAL2 after satisfying all conditions. |
| **Federation assurance / FAL** | To what extent are authentication evidence and results conveyed between the IdP and the relying application? | Mechanisms protecting assertions/tokens in identity federation. |
| **Authorization** | What is the authenticated principal allowed to do with this resource? | Only the instructor of a class may modify grades for that class. |
| **Session assurance** | Is there sufficient basis to continue trusting and using the current session? | Checking expiration, session integrity, anomalous activity, and requiring reauthentication. |

A person can authenticate using a strong method into **a pseudonymous account** without ever providing personal identity documents. In that case, authentication assurance may be high while real-world identity proofing remains low or not applicable. An employee whose identity has been thoroughly verified can also log in with a leaked password: initial identity proofing does not compensate for a weak authentication event.

**Principle:** do not use AAL in place of IAL, do not use MFA in place of authorization, and do not use an old authentication result as proof that every subsequent action is safe.

## 3. IAL, AAL, and FAL: Three Different Dimensions

In the NIST SP 800-63 digital identity guidelines family, three groups of concepts are commonly referenced:

- **IAL — Identity Assurance Level:** the assurance level of the **identity proofing process** and the binding of a real subject to an identity record. This is the question of *who gets enrolled*.
- **AAL — Authentication Assurance Level:** the assurance level of the **process of proving control over an authenticator** at login or reauthentication. This is the question of *who is using the registered credential*.
- **FAL — Federation Assurance Level:** the assurance level in **transmitting and consuming identity assertions** between an Identity Provider (IdP) and a Relying Party (RP). This is the question of *how reliably the authentication result is conveyed*.

This can be visualized as follows:

~~~mermaid
flowchart LR
    P["Person / Subject"] -->|"Enrolls and verifies when needed"| I["Identity record"]
    I -->|"IAL: trustworthiness of identity binding"| R["Account and authenticator"]
    P -->|"Presents registered evidence"| V["Authentication verifier"]
    R --> V
    V -->|"AAL: assurance of the authentication event"| D["IdP or authentication service"]
    D -->|"FAL: conveys identity assertion"| A["Relying application"]
    A -->|"Checks access permissions"| T["Resource / Operation"]
~~~

This is a conceptual diagram about **distinct assurance questions**. An application may perform its own authentication without using identity federation, so FAL does not necessarily appear in that architecture. Formal classification under a standard must consider the exact version, applicable profile, and all corresponding requirements; the diagram does not automatically grant a compliance level to a system.

### Example of Independence Among the Three Dimensions

A company creates an employee account after checking HR records, then allows login with a single password into an internal application. HR information may be well verified, but **the assurance of the login event** is still limited by password authentication and its accompanying controls.

Conversely, a forum allows using a pseudonym and logging in with a passkey. That method can provide strong authentication evidence, yet it does not prove that the pseudonym corresponds to any person with a legal name.

When the forum uses an external IdP, the application must also verify that the federated result comes from the right source and is intended for the right recipient. **Strength in IAL or AAL does not automatically guarantee strength in FAL**.

## 4. Common AAL Levels

In NIST SP 800-63 terminology, AAL is commonly divided into **AAL1, AAL2, and AAL3**. The following table is intended to build intuition; **it does not replace the normative requirements of the applicable standard version**.

| Level | General Meaning | Key Distinctions to Understand | Illustrative Example |
| --- | --- | --- | --- |
| **AAL1** | Provides baseline assurance of control over an authenticator. | May use a single factor if the conditions of this level are met. | A password login flow with appropriate verification, management, and protections. |
| **AAL2** | Higher assurance level, requiring multi-factor authentication that meets relevant requirements. | Two factors must be properly enforced, together with controls on authenticators, verifiers, connections, lifecycle, and sessions. | Password + TOTP or a multi-factor authenticator meeting corresponding conditions, after verifying all requirements. |
| **AAL3** | High assurance level with stricter requirements on authenticators, cryptographic proof, verifier impersonation resistance, and key protection. | Includes multi-factor assurance and hardware-based cryptographic mechanisms meeting high-level requirements; phishing resistance is central. | A flow using an appropriate hardware authenticator that fully satisfies the requirements of the AAL3 profile. |

**Be cautious with conclusions based on product names:** "has passkey," "has security key," "has biometrics," or "has two steps" is **not enough** to claim AAL2/AAL3. It is necessary to check the authenticator type, key exportability/syncability, user verification method, binding and recovery procedures, verifier protection, session handling, and all conditions of the applicable standard/profile.

For example, a passkey may use very strong public-key cryptography and resist phishing, but whether the key is synced across devices, platform protections, and user verification policy affect the assurance evaluation. One should not automatically assign **"every passkey is AAL3."**

### 4.1 AAL Is a Requirements-Based Assurance Level, Not an Arbitrary Point Scale

AAL should not be turned into an ad-hoc point scale, such as "password = 20 points, OTP = 40 points, Face ID = 50 points, totaling 90 so AAL3." Two pieces of evidence might depend on the same compromised device or the same weak recovery channel. Internal scoring used for risk analysis **is not equivalent** to formal AAL classification.

To use standard AAL labels, an organization must choose the **standard version, system scope, policy, and deployment profile**, and then evaluate all requirements. Before such evaluation, it is better to describe **"product-defined assurance levels"** such as *basic, enhanced, privileged* rather than borrowing certification labels.

### 4.2 AAL Is Not Privilege

AAL3 does not grant administrative privileges. A user may authenticate at a very high level yet still only have permission to read their own profile. Conversely, a broadly privileged administrator account with a weak login can become a major risk point. The system must verify **both the authentication level and specific permissions**.

## 5. What Determines the Assurance Level?

A system does not look solely at the number of login steps. Influencing components include:

1. **Authenticator type and quality:** password, OTP, cryptographic device, multi-factor authenticator, hardware key storage.
2. **Independence of factors:** two secrets that both belong to *something you know* do not form true MFA; two factors relying on the same recovery secret can fail together.
3. **Method and cryptographic binding:** fresh challenge, valid signature/MAC, binding to origin/RP ID and intended context, key verification, and replay resistance.
4. **Enrollment/binding process:** who is allowed to bind a credential to an account, conditions for changing authenticators, logging, and notifications.
5. **Verifier protection:** passwords hashed with a dedicated salted algorithm, protected secrets, rate limiting, secure connections, and server-side evidence validation.
6. **Continued session assurance:** protected tokens/cookies, appropriate lifetimes, revocation mechanisms, reauthentication for sensitive operations.
7. **Account recovery:** credential replacement procedures must not accidentally create a weaker bypass than the login flow.
8. **Risk context:** the action to be protected, device environment, realistic attacker capabilities, and anomalous signals.

For instance, password + TOTP generally spans two factor categories, yet both can be captured by a real-time phishing site. A phishing-resistant WebAuthn authenticator can reduce that risk, though it does not by itself block session token theft or malware taking over the device.

### Distinguishing Defense Mechanisms

| Protective Property | Risk Reduced | What Is **Not** Automatically Solved |
| --- | --- | --- |
| **MFA** | Harder for an attacker who steals only one factor to log in. | Real-time phishing, recovery abuse, session hijacking. |
| **Phishing resistance** | Hard for a fake site to obtain evidence usable against the real service. | XSS, compromised device, post-login token exposure. |
| **Replay resistance** | Old evidence is unlikely to be accepted again. | Evidence captured and used immediately within a valid session if no additional binding exists. |
| **Session/token protection** | Reduces risk of unauthorized reuse of granted access. | Does not replace initial authentication or authorization. |
| **Step-up** | Increases verification level at high-risk moments. | Does not fix authorization bugs or incorrect account linking. |
| **Identity proofing** | Strengthens binding of an account to the right subject. | Does not replace strong authenticators at each login. |

## 6. Does MFA Always Provide High Assurance?

MFA requires **at least two authentication factor types that are independent by design**, commonly:

- **Something you know:** a secret password or PIN.
- **Something you have:** a security key, a device holding a credential, a registered one-time code application.
- **Something you are:** biometrics verified via an appropriate mechanism.

For example: password + TOTP code can be MFA; password + another PIN sent to the server is usually still **two secrets in the same category**. A single authenticator can provide multiple factors in one interaction, such as a private key protected by local user verification; one must examine how the authenticator and verifier enforce specific conditions.

The table below highlights the relationship between methods and assurance:

| Method | Main Characteristics | Questions to Check Before Evaluating |
| --- | --- | --- |
| Single password | Based on knowledge; easy to guess, leak, and phish. | How are storage, brute-force controls, password policy, and transport protection handled? |
| Password + SMS OTP | Two evidence sources often used for MFA; risks of SIM swap, number recycling, and phishing. | Is it suitable for the risk level, and how trustworthy is the SMS channel considered? |
| Password + TOTP | Typically MFA; codes can still be relayed during phishing. | How are the TOTP secret, time window, rate limiting, and code reuse managed? |
| Push approval | Can prove possession of a registered app/device. | Is there MFA fatigue defense, number matching, and accurate context display? |
| Passkey/WebAuthn | Public-key cryptography, RP/origin binding; generally strong phishing resistance. | What are the authenticator type, user verification, key exportability, and lifecycle management? |
| Hardware security key | Can protect private keys better in certain scenarios. | Does it meet hardware, multi-factor, and all target assurance profile requirements? |
| Machine certificate/mTLS | Can prove a service or device controls a private key. | Is the authenticated identity a **service/device** or an **end user**? |

An mTLS certificate between two services does not by itself prove that a human operating at the endpoint achieved MFA. Identify **which subject** the verification targets before evaluating the assurance level.

## 7. How Do Phishing Resistance and Replay Resistance Change Trust?

### 7.1 Real-Time Phishing

An attacker sets up a fake login page, collects the password and OTP, and immediately relays them to the real service. Even though the user completed two steps, the attacker can still hijack a valid session. This is why OTP-based MFA usually **does not equate** to a phishing-resistant method.

With WebAuthn/FIDO2, the authenticator signs the challenge bound to the **Relying Party ID** and origin context per the protocol. A fake website at a different origin cannot arbitrarily obtain an assertion usable for the real RP. Nevertheless, risks of device compromise, application exploits, session hijacking, and weak recovery still exist.

**Lesson:** choose methods based on what the attacker is capable of doing, not just the number of factors.

### 7.2 Replay

**Replay** occurs when a valid message or piece of evidence is recorded and replayed at another time. For challenge–response, the verifier must issue a **fresh random challenge** and verify the signature/response bound to that challenge, the account, the RP, and appropriate bindings.

With TOTP, codes are valid only for a short window but can be used immediately. The verifier must enforce rate limiting and ensure **a code already used successfully is not accepted again within the applicable window**. Freshness of a challenge does not automatically protect a subsequent token if the token is exposed.

### 7.3 Session-Based Attacks

After login, systems typically issue a **session cookie or token**. A valid bearer token can grant access to whoever holds it, regardless of whether that person possesses the original authenticator.

It is necessary to verify the signature/MAC if applicable, issuer, audience, expiration, status, and acceptance conditions, while protecting web cookies with appropriate attributes such as **Secure**, **HttpOnly**, and **SameSite** along with CSRF/XSS defenses. An HttpOnly cookie does not make XSS harmless; nor can MFA save a session stolen by someone else.

Therefore, authentication assurance must be tied to **how sessions are maintained and terminated**, not stopped at the login screen.

## 8. Authentication "Freshness" and Step-Up Authentication

The assurance level of a login and the **time of login** are two distinct aspects.

Suppose a user authenticates with a strong method at 8:00 AM, leaves their computer unlocked, and at 4:00 PM the application receives a request to change a recovery key. One high-assurance authentication **does not automatically prove** that the person controlling the browser eight hours later is the same person who performed it.

**Step-up authentication** is requiring the principal to re-prove or provide additional evidence meeting a higher policy before a sensitive operation. **Reauthentication** emphasizes authenticating again to increase the freshness of evidence; step-up may include reauthenticating with a stronger method.

Examples:

| Operation | Illustrative Product Policy | Reason |
| --- | --- | --- |
| View public information page | No user session required. | No personal assets need identity binding. |
| View personal information | Authenticated session, correct principal and permissions. | Need to protect private data. |
| Download sensitive data | Appropriate authentication context, fresh session, and risk evaluation if needed. | Higher data exposure risk. |
| Change recovery email / add passkey | Sufficiently strong reauthentication, account management permissions check, and change notification. | Action can transfer account control. |
| Approve large payment | Appropriate phishing-resistant method, transaction details confirmation when needed, and business authorization. | Reduces account takeover and tricking users into mis-approvals. |
| Grant system administrative privileges | High assurance policy, short session, role check, and risk signals. | Severe consequences if privileges are abused. |

**The policies in the table are examples for learning design, not mandatory AAL rules for every industry.** Choosing practical thresholds must be based on risk analysis, regulations, and user experience for the specific product.

### Do Not Allow Downgrades via a Bypass Path

If an application requires a phishing-resistant passkey to change MFA but allows a single email code to **remove all MFA**, an attacker will choose the email path. One must examine:

- Which recovery mechanisms exist, what their lifetimes, retry limits, and notifications are?
- Who is allowed to add, replace, and remove authenticators?
- Are there waiting periods, additional checks, or controlled support workflows for very high-risk cases?
- When credentials change, are old sessions and tokens still accepted?

**Practical usable assurance is affected by the weakest access and recovery path an attacker can exploit.**

## 9. Modeling Authentication Policy at Trust Boundaries

An API request traverses components with different levels of trust:

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Browser / Mobile client
    participant I as Authenticator / IdP
    participant A as API / Application
    participant P as Policy and Authorization
    U->>C: Requests sensitive action
    C->>A: Sends request with session/token
    A->>A: Verifies session/token and maps subject
    A->>P: Queries permissions + assurance + freshness + risk
    alt Meets conditions
        P-->>A: Allowed by policy
        A->>A: Executes business checks
        A-->>C: Result
    else Needs stronger authentication
        P-->>A: Step-up required
        A-->>C: Redirects to appropriate auth flow
        C->>I: Performs challenge with authenticator
        I-->>C: Result via trusted protocol
        C->>A: Resends request with new context
        A->>A: Verifies result, assurance level, and permissions
    else Not authorized
        P-->>A: Deny
        A-->>C: Access denied
    end
~~~

The diagram is simplified; in real architectures, tokens/authorization codes and callbacks must be handled according to the appropriate protocol. What matters is that **the API or trusted component**, not the UI, determines:

- **Authenticated principal:** obtained from a verified session or token, not trusting a client-sent `userId`.
- **Substantiated assurance level:** based on execution results at the authenticator and trusted policy, not on a client-set flag like **mfaPassed=true**.
- **Freshness:** timestamp of the last qualifying authentication; distinct from when a token was just refreshed or a request just arrived.
- **Access permissions:** roles and permissions on the specific action/resource.
- **Risk context:** action, account status, session alerts, and appropriately used signals.

### Pseudocode for Checking Before a Sensitive Operation

~~~text
function authorizeSensitiveAction(request, resource):
    principal = verifySessionOrTokenOnServer(request)
    if principal is absent:
        return DENY_UNAUTHENTICATED

    if not isAccountActive(principal.subjectId):
        return DENY

    if not hasPermission(principal.subjectId, resource, "modify"):
        return DENY_FORBIDDEN

    assurance = loadTrustedAuthenticationContext(principal.sessionId)

    if assurance is absent or not meetsRequiredAssurance(
            assurance, policyFor(resource, "modify")):
        return STEP_UP_REQUIRED

    if not isRecentEnough(
            assurance.lastQualifyingAuthenticationAt,
            policyFor(resource, "modify").maxAuthenticationAge):
        return REAUTHENTICATION_REQUIRED

    if indicatesHighRisk(request, principal, resource):
        return APPLY_ADDITIONAL_VERIFICATION_OR_DENY

    return ALLOW
~~~

This is **pseudocode**, not a real implementation API or library. The policy must clearly define what **meetsRequiredAssurance** means, rather than arbitrarily summing scores across authentication steps. Authorization checks are still performed separately. After step-up, the server must verify the new context and bind it to the principal/session as well as the protected action.

## 10. When Using SSO/OIDC, How Does the Application Know the AAL?

An application relying on an Identity Provider (IdP) can receive information about an authentication event through identity assertions or tokens via a federation protocol.

In **OpenID Connect (OIDC)**, common claims include:

| Claim/Concept | Common Meaning | What the Application Must Note |
| --- | --- | --- |
| **iss** | Issuer. | Verify it matches the configured IdP. |
| **sub** | Subject identifier within the issuer scope. | Use together with issuer to map the correct account; email is not a default substitute key. |
| **aud** | Intended token audience. | Accept only tokens intended for the corresponding application/API. |
| **exp**, **iat** | Expiration time and issued-at time. | A newly issued token does not mean the user just reauthenticated. |
| **auth_time** | Time when the user authenticated per protocol semantics. | Useful for checking freshness if provided and properly trusted. |
| **acr** | Authentication Context Class Reference. | Requires a clear agreement on the values and the assurance level they represent. |
| **amr** | Authentication Methods References. | Do not infer AAL compliance solely from method names or array length. |
| **nonce / state** | Components protecting protocol session context in applicable flows. | Verify and match the right flow; do not swap roles between parameters. |

The application must verify the signature, allowed algorithms, issuer, audience, expiration, nonce/state, and other conditions depending on the OIDC flow. For authorization code flow, callback protection, state, and PKCE must be used when applicable. An **OAuth 2.0 access token** is used to grant access to resources; it does not by default replace an **OIDC ID token** as proof of login.

### Example of Claims and Their Limited Meaning

Suppose the IdP issues an ID token already verified by the application containing conceptual information:

~~~json
{
  "iss": "https://id.example.test",
  "sub": "opaque-user-42",
  "aud": "learning-app",
  "auth_time": 1700000000,
  "acr": "urn:example:auth:high",
  "amr": ["hwk", "pin"]
}
~~~

This is **illustrative data**, not a validly signed token, current timestamp, or standard AAL label.

The application may only interpret **urn:example:auth:high** according to a **policy contract agreed upon with the IdP**, after the token and protocol context have been verified. A string containing the word "high" does not by itself prove AAL3. The **amr** list only hints at methods used; evaluating AAL requires referencing profile requirements and actual enforcement.

**Freshness trap:** The IdP may issue a new token from an old SSO session without requiring the user to reauthenticate. Treating **iat** as the fresh login time can cause the application to bypass reauthentication requirements. When freshness is needed, a mechanism and claim with trusted authentication semantics (such as `auth_time`) and a protocol-level reauthentication policy are required.

## 11. Authenticator Lifecycle Management Determines Practical Assurance

Assurance at login time can be undermined by how accounts are enrolled, credentials are replaced, and recovery works:

| Stage | What Must Be Controlled | Consequence if Done Wrong |
| --- | --- | --- |
| **Initial enrollment** | Correct account, authenticator binding procedure, preventing unauthorized self-provisioning. | Attacker registers a factor to the victim's account. |
| **Routine authentication** | Verify evidence, resist brute-force/phishing/replay, update state and context. | Accepting wrong password/OTP or unregistered factor. |
| **Adding device or passkey** | Require account management permission and sufficiently fresh, strong authentication. | Attacker holding a stolen session attaches another key to maintain access. |
| **Changing password / factor** | Perform reauthentication and send appropriate change notifications. | Silent transfer of account control. |
| **Lost authenticator** | Recovery process with appropriate evidence and abuse controls. | Bypassing strong factors via forgot-password flow. |
| **Locking or closing account** | Revoke credentials, handle sessions/tokens and permissions per policy. | Invalid accounts can still access the system. |
| **Periodic review** | Review logs, device status, legacy methods, and failure causes. | Outdated access paths remain undetected. |

### Scenario Where Recovery Negates MFA

An administrator has a strong security key, yet can replace all credentials via an inadequately protected recovery email. An attacker compromises the email, requests a reset, registers their own key, and logs in.

The strength of the initial key **does not solve** a weakness in the **authenticator replacement** process. To build end-to-end assurance, one must clearly define who may replace credentials, the verification basis, change notifications, delays or extra checks when needed, and policies for invalidating old sessions.

## 12. Assurance Levels and Risk-Based Policy

Not every application needs a fixed AAL for every action. A system can define a **minimum level** for each group of actions and require additional authentication when risk signals change.

Practical design process:

1. **Identify assets and consequences:** public data, personal information, money, administrative privileges, service keys.
2. **Enumerate principals:** users, administrators, partners, automated services, devices.
3. **Outline threats:** phishing, password guessing, credential stuffing, session hijacking, replay, IdP impersonation, recovery path takeover.
4. **Select appropriate assurance level and profile:** if using formal AAL, choose the standard version and evaluate all relevant requirements; if using internal levels, define conditions verifiably.
5. **Design enrollment and recovery flows:** authenticator replacement paths must have commensurate protection.
6. **Specify freshness and session rules:** maximum session lifetime, when reauthentication is needed, handling exposed tokens or locked accounts.
7. **Place enforcement points at the server/IdP:** verify session, authentication context, permissions, and risk at the authoritative component.
8. **Monitor effectiveness:** measure legitimate completion rates, authentication errors, attack signals, and false lockouts; tune policy based on evidence.

### Illustrative Decision Matrix

| Operation Risk | Example | Policy Design Principle |
| --- | --- | --- |
| Low | Reading public documentation | May not require login. |
| Medium | Viewing personal profile | Requires valid session and authorization; choose method matching data sensitivity. |
| High | Changing email, adding authenticator | Reauthentication, protected enrollment flow, and notifications. |
| Very high | Granting privileges, major financial transactions | Prefer phishing-resistant methods, strong assurance, freshness, and additional business controls. |

**This matrix illustrates risk-assessment thinking**; it does not prove that any operation inherently requires a specific standardized AAL. Many systems have sector-specific or regulatory requirements.

### Assurance and Adaptive Signals

IP, location, device, access time, behavior, and risk posture can assist adaptive authentication decisions. However:

- IP or location does not by itself prove a person's identity.
- A familiar machine does not replace a credential; an unfamiliar machine is not automatically an attacker.
- An anomaly detection algorithm must not create a bypass around mandatory checks.
- Error rates, privacy, accessibility, and recovery for legitimate users must be considered.

A system may use risk signals to **increase authentication requirements or block an operation**, but must distinguish environmental signals from **verified authentication factors**.

## 13. Design Example: Learning Platform with Instructors and Administrators

Suppose a learning platform has learners, instructors, and system administrators. A user can log in with password + TOTP, with a passkey, or via university SSO.

### 13.1 Illustrative Per-Operation Policy

| Action | Authorization Check | Additional Assurance Requirement |
| --- | --- | --- |
| View enrolled course | Account has permission to view the course. | Authenticated session is still valid. |
| Instructor enters grades | Account is the instructor for the corresponding class. | Authentication with sufficient assurance per academic policy. |
| Modify locked gradebook | Special permission and valid reason for change. | Sufficiently fresh reauthentication, auditing, and business approval when needed. |
| Administrator adds high-privilege account | Account management permission. | Phishing-resistant method and step-up authentication per policy. |
| Change passkey/MFA device | Permission on own account or properly authorized support workflow. | Reauthentication and protected credential-binding process. |

No step inherently allows an **instructor of class A** to modify grades for **class B**, even if the instructor used a strong authenticator. Login assurance and object-level permissions must be checked separately.

### 13.2 Trust Boundaries

When the browser sends **POST /grades/{gradeId}/approve**, the server must not trust a payload such as:

~~~json
{
  "gradeId": "grade-100",
  "actingUserId": "principal-admin",
  "mfaPassed": true,
  "assurance": "AAL3"
}
~~~

These fields are **client-sent values that can be forged**. The server must:

1. Verify the session or token and map to a trusted subject.
2. Obtain authentication context from the authenticator or a verified IdP assertion.
3. Check freshness and required assurance for the action.
4. Check whether the principal has permission to approve **grade-100**, including the relevant class/course section.
5. Enforce business constraints, prevent duplicate requests if required by the operation, and log security events.
6. When assurance is insufficient, require step-up through a trusted flow and verify the result before allowing execution.

### 13.3 When SSO Does Not Provide Assurance Information

If a university only provides **subject** and verified email but **does not provide or commit to authentication context semantics**, the application should not assert on its own that the user achieved strong authentication policy.

Options may include agreeing/configuring the IdP to return trusted context, establishing a step-up flow that the application can verify itself, or restricting operations until sufficient evidence is present. Do not equate **"logged in via SSO"** with **"authenticated at a high level."**

## 14. Common Misconceptions

**Misconception 1 — "Password + OTP is definitely AAL3."**  
No. Two factors do not mean meeting all AAL3 requirements; OTP can still be phished, and formal AAL depends on the mechanism, hardware, and related processes.

**Misconception 2 — "Every passkey achieves the same AAL."**  
No. Authenticators, key protection, sync/export capability, user verification, and profile conditions differ.

**Misconception 3 — "AAL3 means legal identity is definitely verified."**  
No. AAL concerns authentication; identity proofing and IAL concern binding to a real-world identity.

**Misconception 4 — "Once authenticated by an IdP, the application can trust every claim."**  
No. The application must verify the token/assertion's source, audience, expiration, context, trust configuration, and subject mapping.

**Misconception 5 — "A newly issued access token means the user just logged in again."**  
No. A new token can be issued from an old SSO session or refresh token; **authentication time** must be checked via a trusted mechanism.

**Misconception 6 — "Strong MFA is enough; no need to worry about session cookies."**  
No. A stolen bearer token can be used without presenting the authenticator again.

**Misconception 7 — "Step-up just means asking for another OTP code."**  
No. Step-up must meet the required assurance and risk level. A phishable OTP may be unsuitable in phishing-resistant scenarios.

**Misconception 8 — "Storing an `mfaPassed` flag in `localStorage` is enough."**  
No. The client can modify the value; evidence of authentication context must come from a trusted, verified server or IdP.

**Misconception 9 — "A high-assurance session needs no further checks all day."**  
No. Authentication freshness, session age, credential changes, and risk signals may require reauthentication or revocation.

## 15. Self-Check Questions

**Question 1.** A person registers with a pseudonym and then uses a strong security key to log in. Can it be claimed that their legal identity has been verified?

**Answer:** No. Authentication assurance and identity proofing are two separate scopes. A strong authenticator does not by itself prove the real name of the account user.

**Question 2.** Why can AAL3 not be inferred just because a system has two screens asking for password and OTP?

**Answer:** AAL3 has stronger requirements than having two steps; evaluation must examine the authenticator, cryptography/hardware, phishing resistance, verifier, lifecycle, and full profile conditions. OTP can be phished.

**Question 3.** An IdP returns the claim **amr = ["pwd", "otp"]**. Can the application treat this on its own as AAL2 certification?

**Answer:** It should not. The application needs to know the claim semantics per agreement and how the IdP enforces policy. Two method labels alone do not prove all AAL2 conditions are met.

**Question 4.** Why is **iat** of a new ID token insufficient to prove the user just reauthenticated?

**Answer:** **iat** reflects when the token was issued. A new token can be issued from an old SSO session; freshness requirements must rely on a trusted authentication timestamp, such as **auth_time** in an appropriate protocol context.

**Question 5.** After a user logs in with a passkey, an attacker steals the session cookie. Does the passkey's phishing resistance prevent use of the cookie?

**Answer:** No. Phishing resistance protects the authentication flow; the session cookie is an object that can be abused separately. Session protection and management, abuse detection, revocation, and reauthentication when appropriate are required.

**Question 6.** An administrator used a strong authentication method but lacks permission to modify data in another department. Should the API allow the operation merely because the assurance level is high?

**Answer:** No. Authentication assurance and authorization are independent checks. The API must verify permissions on the specific resource.

**Question 7.** To change a registered authenticator, the system allows a reset link via email alone. What is the main risk?

**Answer:** An attacker who compromises the email can bypass the strong authentication flow via the weak recovery path and attach their own authenticator. Reset and enrollment processes must have commensurate assurance.

**Question 8.** Why must the assurance level be re-evaluated when performing a sensitive action even if the current session has not expired?

**Answer:** Because time has passed, control of the device or session may have changed, and the action has higher consequences. The system may need freshness, step-up, permission checks, and transaction risk checks.

**Question 9.** State the difference between an "unfamiliar IP" signal and an authentication factor.

**Answer:** An unfamiliar IP is a contextual signal that can assist risk evaluation; it is not registered evidence proving the right to use an identity like a password, key, or authenticator.

**Question 10.** If the application does not receive trusted authentication context from the IdP, how should privileged operations be handled?

**Answer:** Do not assign a high assurance level on its own. Establish a verifiable context-sharing mechanism, perform trusted step-up, or deny/restrict the operation until policy is met.

## Key Takeaways

**Authentication assurance** answers the question: **how much basis is there to trust that an authentication event properly proved control of the authenticator for the claimed identity, against a defined set of requirements and threats?** AAL1, AAL2, and AAL3 are levels commonly used in the NIST framework; assigning a standard level requires satisfying **all relevant requirements**, not just adding a factor or choosing a technology name.

In practical design, distinguish **IAL – AAL – FAL – authorization**, prioritize phishing-resistant methods based on risk, account for replay and session hijacking, control credential binding/revocation/recovery, verify IdP results at trust boundaries, and require **reauthentication or step-up** when session freshness or assurance is insufficient for sensitive actions.
