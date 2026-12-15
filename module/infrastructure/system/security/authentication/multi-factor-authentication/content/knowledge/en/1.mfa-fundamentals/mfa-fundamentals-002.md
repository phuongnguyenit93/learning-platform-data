# Distinguishing Identification, Authentication, and Authorization

When accessing a service, three questions are often lumped into one:

1. **Who do you claim to be?**
2. **Does the system have enough evidence to trust that claim?**
3. **Once it knows who you are, what are you allowed to do?**

These three questions correspond to **identification**, **authentication**, and **authorization**. They are closely related yet do not substitute for one another. Someone can supply a valid account name without proving they own the account; someone else can sign in successfully yet lack permission to view confidential documents; and enabling Multi-Factor Authentication (MFA) does not automatically grant administrative privileges.

This lesson belongs to the **Multi-Factor Authentication Fundamentals** chapter. It explains general security principles applicable to online services, enterprise accounts, banking, document storage systems, mobile apps, devices, and information systems in general; **independent of any specific programming language or technology platform**.

The goal is to build an accurate mental model: from recognizing a subject, verifying identity with appropriate factors, to making access decisions **for each resource and action**.

## 1. The Short Answer: Three Concepts, Three Responsibilities

| Concept | Core Question | Typical Data or Activity | Conclusion That Can Be Drawn |
| --- | --- | --- | --- |
| **Identification** | "Who is the subject claiming to be?" | Username, customer ID, employee number, account identifier | The system has a **claimed or resolved identity** for further processing |
| **Authentication** | "Is there valid evidence that the subject controls this identity?" | Password, security key, passkey, OTP code, biometrics in a properly designed mechanism | The system has a **certain level of confidence** in the signing-in identity |
| **Authorization** | "What is this subject allowed to do with this resource, under what conditions?" | Roles, permissions, policies, resource attributes, ownership relationships | An **allow/deny** decision for a specific action |

Example at an online library:

- The user enters reader ID `reader-42`: they have **provided identification information**.
- The user proves control of the account via a valid sign-in mechanism: the system has **authenticated** them.
- The user requests to download a staff-only document. The system checks policy and denies it: this is **authorization**. A successful sign-in does not alter that decision.

One must distinguish that **a username is an identifier**, whereas **a password/key is authentication evidence**. A user ID does not become a secret merely because it is a long numeric string, and knowing a user ID does not automatically make someone the account owner.

## 2. An End-to-End Example: An Organizational Account

Suppose an organization has employee Lan, account `lan.n`, document `budget-2027.pdf`, and a document management application. Lan wants to read the file inside the finance department folder.

```mermaid
flowchart TD
    A["User requests access"] --> B["Identification: account lan.n"]
    B --> C["Authentication: prove control of the account"]
    C --> D{"Valid evidence?"}
    D -- "No" --> X["Deny sign-in session"]
    D -- "Yes" --> E["Establish session with authentication assurance level"]
    E --> F["Request: read budget-2027.pdf"]
    F --> G["Authorization: subject, action, resource, conditions"]
    G --> H{"Policy allows?"}
    H -- "No" --> Y["Deny read operation"]
    H -- "Yes" --> I["Grant properly scoped access"]
    I --> J["Record audit event per policy"]
```

A common workflow begins by stating an identity, then verifying it, then evaluating permissions. However, **this is a conceptual model, not an immutable order for every system**: passkeys can support sign-in without typing a username; public resources may allow anonymous access; and authorization policies can be re-evaluated mid-session.

### Three Possible Different Outcomes

| Situation | Identification | Authentication | Read Document Authorization |
| --- | --- | --- | --- |
| Lan enters the right username, wrong password | Yes | Unsuccessful | Not granted access as Lan |
| Lan signs in successfully but does not belong to finance | Yes | Successful | Denied if policy restricts to finance department |
| Lan signs in successfully, has required permissions and access conditions | Yes | Successful | Allowed to read |
| Someone else knows Lan's username | Has information to claim the identity | Has not proved control | Not granted Lan's permissions |
| Lan is already signed in, but read permission was just revoked | Yes | May still hold a login session | New requests must be re-evaluated against updated policy |

The last point is crucial: **authentication can remain valid while access rights have changed**. If a system only checks permissions at sign-in and trusts that result forever, role revocation may not take effect promptly.

## 3. What Does "Identification" Mean Precisely?

In identity management systems, an **identity** is the set of information an organization uses to represent a person, device, service, or other subject. An **identifier** is a value that helps the system reference that identity—for instance, employee ID, internal account, username, or object identifier.

**Identification** in a sign-in flow typically means the subject **claims the identity they wish to use** or the system resolves the corresponding profile. It is not proof that the claimant is the owner of that identity.

Example:

```text
Subject claims: username = "lan.n"
System resolves: account_id = "employee-0042"
Result: identified the account to be verified
Not yet concluded: the person acting is Lan
```

Points to remember:

- **Usernames** can be public and widely known.
- **Email addresses** can change or be reassigned to someone else; do not treat email as a permanent primary identifier key.
- **Personal names** easily collide; full names are insufficient to distinguish all individuals.
- **Internal account IDs** can be more stable than display names, yet must be lifecycle-managed to avoid confusing reuse.
- **An identifier is not a credential**. Never treat a user identifier as a password merely because others find it hard to guess.

### 3.1. Claimed Identification vs. Search Identification

In biometrics, the terms are sometimes used in specialized senses:

- **1:1 verification:** "I am person A"—the system compares a sample against A's profile.
- **1:N identification/search:** the system searches which profile matches a sample across many records.

Both relate to recognizing an identity, yet **neither automatically replaces a complete secure authentication flow**. Sensor quality, anti-spoofing, matching error rates, privacy, and template enrollment controls remain vital. For online sign-in, clearly distinguish local on-device biometric verification from the server receiving cryptographic proof of a login session.

### 3.2. Subjects Are Not Necessarily Human

The concept of identification also applies to:

| Subject | Identifier Example | Appropriate Proof Mechanism |
| --- | --- | --- |
| User | Account ID, username | Password and MFA, passkey, or federated identity mechanism |
| Device | Device ID, certificate subject | Keys/certificates and device authentication mechanisms |
| Service | Service account, workload identity | Signatures, audience-scoped and time-bounded tokens, mTLS |
| Organization | Enterprise/tenant ID | Legal vetting/registration workflows, certificates, or appropriate federation |

**MFA in this lesson primarily considers human accounts.** One should not transplant phone-based OTP workflows directly into machine-to-machine authentication. For machines, systems typically need workload identities, cryptographic keys, certificates, short-lived tokens, and scoped API permissions.

## 4. A Separate Step: Proving Identity at Registration

Someone typing "Lan" when creating an account does not mean the organization has verified that the **real-world person** is actually Lan. Therefore, distinguish:

- **Identification / claiming an identity:** choosing or providing a name, ID, or profile.
- **Initial identity proofing:** collecting and checking evidence to bind a real person to a profile, when the service requires that level of assurance.
- **Authentication on each use:** verifying whether the current subject controls the account or registered authenticator.

For instance, a bank may need to verify identity documents or run KYC checks when opening an account. After registration, signing in with a passkey/MFA serves to authenticate **the person using the account**, rather than repeating full legal identity proofing every time.

Conversely, a forum might allow creating a pseudonymous account without legal identity verification. The system can still protect the account with MFA. **Having MFA does not mean initial legal identity was proved.**

### Identity Lifecycle

```mermaid
flowchart LR
    A["Sign up / create account"] --> B["Identity proofing if needed"]
    B --> C["Bind authenticators and recovery channels"]
    C --> D["Identification + authentication on access"]
    D --> E["Evaluate permissions per policy"]
    E --> F["Role change / recovery / revocation"]
    F --> D
    F --> G["Deactivate or end lifecycle"]
```

If someone hijacks the **authenticator enrollment** or **account recovery** step, they can bypass future logins without defeating the original MFA method. Consequently, workflows for adding new factors, changing phones, and recovery are also part of the authentication architecture.

## 5. What Question Does Authentication Answer?

Authentication is the process of checking **evidence** for an identity claim or the presence of a registered subject. Evidence typically comes from an **authenticator**: a password, cryptographic key, device, code-generating software, or biometric factor combined in a suitable protocol.

Common components:

| Component | Role |
| --- | --- |
| **Claimant** | The subject requesting to be authenticated |
| **Identifier/account** | The identity or account the claimant wants to use |
| **Authenticator** | The means generating evidence, e.g., security key, OTP app |
| **Verifier** | The party checking the evidence according to the protocol |
| **Identity Provider (IdP)** | Service managing/asserting authentication events for other relying services, when federation is used |
| **Relying Party (RP)** | Service relying on the authentication result to serve the user |

In a simple application, several roles may reside within the same system. In federated login, the IdP may handle authentication while the application receives signed/verified evidence.

### Authentication Outcomes Are Not Just "True/False"

Beyond success or failure, a system may need to know:

- Which method was used (password, OTP, cryptographic key, etc.).
- When authentication occurred.
- Whether additional checks happened for sensitive actions.
- The assurance level of the method under organizational policy.
- Which session is bound to that authentication event.

For example, a password-based login session from hours ago may suffice for reading a general feed, yet **be insufficient** for changing a password, adding a new MFA device, or initiating a large transfer. In such cases, **step-up authentication** can be required.

## 6. Three Authentication Factor Categories of MFA

**MFA (Multi-Factor Authentication)** uses evidence from **at least two different factor categories** to raise confidence that the requester genuinely controls the account.

| Category | English Name | Examples | Points to Watch |
| --- | --- | --- | --- |
| **Something you know** | Something you know | Password, PIN | Can be leaked, guessed, reused, or phished |
| **Something you possess/control** | Something you have | Hardware security key, device holding cryptographic keys, OTP app on registered device | Device can be lost, compromised, or tricked into confirming |
| **Your biological traits** | Something you are | Fingerprint, face via an appropriate biometric verification system | Error rates, spoofing risks, privacy, and fallback requirements |

Two steps **are not necessarily** two different factors.

Examples:

- **Password + PIN**: both belong to "knowledge"; normally **not** two independent factors.
- **Password + security question**: still mostly two "knowledge" items; not considered trustworthy MFA.
- **Password + TOTP from a registered code-generator app**: combines "knowledge" and "control of the OTP-generating device/secret"—a common MFA example.
- **Password + hardware security key**: combines "knowledge" and "possession/control of the key".
- **Two OTP codes provided by the same mechanism/device**: two codes do not automatically become two different factor categories.

**Factor independence and reliability** matter more than the number of screens or clicks. If both factors can be compromised together via a single breached device, real security benefits may fall short of expectations.

### 6.1. Understanding Biometrics Correctly

A fingerprint or face sensor can help **unlock an authenticator on a device** so the device uses its private key to sign a challenge. The server then typically verifies a cryptographic result, **not receiving raw fingerprint/face images directly**. This distinction heavily impacts security and privacy.

An action of "unlocking a phone with a fingerprint" **does not by itself prove** that a remote service used MFA. One must inspect what the login protocol entails: how the device was enrolled, whether user presence or user verification was checked, which key was used, and what evidence the server received.

### 6.2. Are Passkeys and Security Keys MFA?

Mechanisms like **FIDO2/WebAuthn** use cryptographic key pairs and can resist domain-spoofing phishing via binding to the origin/service. When the authenticator requires **user verification** via PIN or appropriate biometrics, a single interaction can combine authenticator control with user verification, even if the user sees only one UI step.

However:

- **User presence** (e.g., touching a button) does not imply **user verification** in all cases.
- An authenticator proving key control without user verification does not automatically deliver the same assurance as a multi-factor authenticator.
- **Synced passkeys** across devices and **device-bound keys** have different lifecycle/recovery characteristics; security posture also depends on the sync account, device registration, and recovery method.
- One should not assert that every "passkey login" offers the same assurance solely from the name.

The takeaway is to **evaluate the actual method, protocol, and protective properties**, rather than counting dialog boxes.

## 7. What Multi-Factor Authentication Protects Against and Where It Falls Short

MFA typically reduces risks from **leaked or guessed passwords**, because a password alone is no longer enough to complete authentication under policy.

However, MFA is not an "absolute shield":

| Attack Type or Incident | How MFA Helps | Limitations |
| --- | --- | --- |
| Password exposed from a breach | Attackers need extra evidence if MFA is properly enforced | Ineffective if a login path exists without MFA |
| Password phishing | OTP/MFA can block knowledge of password alone | OTPs can be relayed through a phishing site in real time |
| Phishing spoofing a login site | Origin-bound cryptographic methods like FIDO2 can sharply reduce risk | Users can still encounter other forms of social engineering |
| MFA fatigue / push bombing | Request limits and number/context matching reduce risk | Users may tap approve accidentally or be tricked |
| Post-login session hijacking | Can be limited via session controls and re-authentication | Login-time MFA does not inherently protect stolen cookies/tokens |
| Misconfigured access permissions | Rarely resolves this | Authenticated users can still view mispermissioned data |
| Takeover via account recovery | Tight recovery workflows reduce risk | If recovery is weak, attackers can enroll a new authenticator |
| Malware-infected device | Certain protection depending on authenticator and design | Malware can interfere with sessions, user actions, or recovery channels |

Therefore, "enabling MFA" is an important authentication control, **not proof that a system has proper authorization, strong session protection, or immunity against all attacks**.

## 8. Authorization: Once We Know Who You Are, What Can You Do?

**Authorization** is the process of making permission decisions **for a resource, action, and context**. It can happen after the sign-in step, yet in principle policies must be enforced **at every request needing control**, not only at the initial screen.

Example of a decision:

```yaml
# Illustrative policy model, not syntax of a specific product
subject:
  id: employee-0042
  department: finance
  role: analyst
action: read
resource:
  type: document
  id: budget-2027
  department: finance
context:
  device_trust: managed
decision: allow
```

This is **logic-illustration data**, not a standard policy format to deploy verbatim. In a real system, permissions must be issued and verified by a trusted source, never taken directly from values a user can self-submit.

### 8.1. Permissions Need at Least Four Components

1. **Subject:** the user/service requesting access.
2. **Action:** view, create, edit, delete, approve, export data, etc.
3. **Resource:** a specific record, document, transaction, device, API, or object.
4. **Context:** time, environment, device posture, authentication assurance level, session risk, and policy conditions.

Asking "does this person have permission?" usually lacks detail. One must ask specifically **what permission, on what object, when, and under which policy**.

### 8.2. Common Authorization Models

| Model | Idea | Example | Common Limitations |
| --- | --- | --- | --- |
| **RBAC — Role-Based Access Control** | Permissions attached to roles | Support agent reads tickets; admin configures system | Overly broad roles or role explosion |
| **ABAC — Attribute-Based Access Control** | Permissions based on subject/resource/action/context attributes | Only finance staff read documents of their department from compliant devices | Complex policies; requires trustworthy attribute data |
| **ReBAC — Relationship-Based Access Control** | Permissions based on relationships between entities | Project owner can edit records of that project | Requires relationship modeling and propagation control |
| **ACL — Access Control List** | Permissions listed per object or group | File A allows accounting group to read | Hard to maintain at high object counts and distributed configs |

Many systems combine models. **Choosing a suitable model does not replace testing actual policies and permission data.**

### 8.3. Principle of Least Privilege

**Least privilege** requires granting only sufficient permissions for the required task, within the necessary scope and duration.

Examples:

- An analyst can **read** their department's reports, without default permission to **delete** reports.
- A project lead can edit project A, not automatically edit project B.
- Administrators use privileged accounts/roles only when needed, rather than carrying high privileges for everyday work.
- Service accounts can only call designated APIs and resources, rather than inheriting all permissions of their creator.

**MFA does not grant extra roles.** After a user passes strong authentication, if they lack the `delete` permission, the system must still deny `delete`.

## 9. Comparing the Questions with Real-World Examples

### 9.1. Online Banking

A customer opens a banking app:

- **Identification:** entering a customer ID or selecting a saved profile.
- **Authentication:** proving control of the account with registered factors, potentially including MFA.
- **Authorization:** viewing only accounts and transactions the customer is permitted to view; transfers must stay within the user's authority/limits.
- **Step-up or transaction approval:** for sensitive transactions, the service may require extra authentication, transaction-content confirmation, or policy-driven approvals.

Someone knowing a customer's account number **is not permitted to transfer money**. Even a validly signed-in user cannot transfer funds from an account outside their authority.

### 9.2. Enterprise Document Repository

A user signs in with a passkey:

- The passkey provides **authentication** evidence.
- The `employee` role may allow access to general documents.
- Finance department membership grants permission to view `budget-2027.pdf`.
- If the document requires a managed device, the system must also check device attributes.
- When the employee transfers departments, new requests must be evaluated against updated permissions.

An authorization bug exposing documents to all employees **cannot be cured simply by forcing everyone to use MFA**.

### 9.3. Personal Device Management

A service displays a list of devices:

- The signed-in subject is already authenticated.
- Each device has an `owner_id` or trusted sharing policy.
- Requests to read device data must check whether the subject is authorized for **that specific device ID**.
- Changing `device_id` in the URL must not expose another person's device data.

This is a class of object-level access control flaws, commonly called **broken object-level authorization** or related to IDOR bugs. MFA does not automatically fix missing per-object authorization checks.

## 10. To What Extent Does MFA Participate in Authorization Decisions?

Authentication and authorization are two separate layers, yet **authentication results can serve as an input to authorization policy**.

For instance, a public document might require standard login, whereas adding a bank transfer beneficiary could require recent authentication via an accepted method.

```mermaid
flowchart TD
    A["Request to perform action"] --> B{"Does subject have business permission?"}
    B -- "No" --> X["Deny: insufficient permission"]
    B -- "Yes" --> C{"Authentication assurance and freshness sufficient?"}
    C -- "Yes" --> D["Allow if all other conditions are met"]
    C -- "No" --> E["Require step-up authentication"]
    E --> F{"Step-up succeeds?"}
    F -- "No" --> Y["Deny / do not complete action"]
    F -- "Yes" --> G["Re-evaluate policy and execute under control"]
```

In this model, **step-up is not a way to "buy permissions."** If a user is not the owner or lacks granted permissions, completing extra MFA still does not turn them into an authorized user. Step-up only satisfies an **authentication trust condition** for an action already permitted by business authorization.

### Permissions Differ from Authentication Assurance

| Question | Responsible Mechanism |
| --- | --- |
| "Is the rightful account owner signing in?" | Authentication |
| "Did the login session use a sufficiently strong method?" | Authentication assurance / risk policy |
| "Does the account owner have permission to approve this transaction?" | Authorization |
| "Does the transaction exceed the allowed limit?" | Authorization / business rule |
| "Should MFA be re-prompted before changing the password?" | Step-up authentication policy |
| "Who executed the transaction and when?" | Audit / accountability |

A secure system must **combine** these mechanisms without collapsing them into a single "signed in means allowed to do everything" switch.

## 11. Authentication Creates a Session; Authorization Continues Within the Session

After successful authentication, systems usually create a **session** or issue tokens so users do not re-enter evidence on every request.

```text
Authenticated sign-in
        |
        v
Session / token issued
        |
        v
Read, edit, delete requests ...
        |
        v
Verify session + object/action authorization
```

**A login session is not unlimited authority.**

Risks to distinguish:

- **Session cookie/token theft:** attackers can use an already-authenticated session without knowing the password or passing MFA at the login screen.
- **Overly long sessions:** permissions or authentication freshness can become stale.
- **Overly broad token scopes:** a token might permit far more operations than needed.
- **Missing per-request authorization checks:** users access unowned resources by swapping IDs.
- **Delayed role-change enforcement:** the system still trusts old permission data, needing appropriate refresh/revocation mechanisms.

To mitigate risk, systems need session/token protection, proper lifetimes and refresh controls, risk detection, sign-out/revocation, and permission re-evaluation on critical changes.

Strong MFA at sign-in **does not replace** these measures.

## 12. Federated Login: What Do the IdP and Application Trust Each Other For?

In enterprise environments, someone may sign in to multiple services via an **Identity Provider (IdP)**. Applications do not necessarily check passwords or keys themselves; they rely on authentication results provided by the IdP via an appropriate protocol.

### Simplified Diagram

```mermaid
sequenceDiagram
    participant U as User
    participant A as Application (RP)
    participant I as Identity Provider
    U->>A: Request access
    A->>I: Request login
    I->>U: Perform authentication/MFA per policy
    U->>I: Provide evidence
    I-->>A: Protected authentication result
    A->>A: Verify result and establish session
    U->>A: Request specific resource
    A->>A: Check authorization
    A-->>U: Allow or deny
```

In protocols like **OpenID Connect (OIDC)**, the application must verify relevant security properties of tokens/responses (such as signature, issuer, audience, expiration, and flow bindings like nonce where applicable) per exact configuration. **Never trust a `role`, `email`, or `sub` value simply because it appears inside unverified JSON.**

### OIDC and OAuth 2.0 Differ in Focus

| Concept | Fundamental Goal |
| --- | --- |
| **OpenID Connect** | Identity/user authentication layer built on OAuth 2.0; tells an application that a user has been authenticated |
| **OAuth 2.0** | Authorization framework granting scoped access to a client, not a standalone user authentication protocol |
| **ID token** | Claims/assertions about the authentication event and subject in OIDC |
| **Access token** | Evidence that a client was granted access to a resource server under an accepted mechanism |
| **Scope/claims** | Describe scopes and attributes, interpreted by policy; do not automatically prove rights over every specific object |

**Common mistake:** "Having received an access token, we definitely know who the user is." An access token is meant for calling APIs; to authenticate a user for an application, use an OIDC flow and validate evidence properly. Conversely, **an ID token is not a substitute for an access token to call APIs**.

Even when the IdP has performed MFA, the application must still check **its own business permissions** for the documents, transactions, or records it manages. Strong IdP authentication does not decide who can delete every document.

## 13. Common Confusions and Their Consequences

| Confusion | Why It Is Wrong | Correct Understanding |
| --- | --- | --- |
| "Knowing a username means knowing the user" | Usernames can be public | Authentication evidence is required |
| "An email receiving OTP proves legal identity" | Controlling an email does not prove the real-world person | Identity proofing is a separate step if needed |
| "Valid login means permission to view all documents" | Permissions vary by resource and role | Evaluate authorization on each operation |
| "With MFA, you can't be phished" | OTPs can be tricked and relayed | Origin-bound methods like FIDO2 resist phishing better |
| "Two passwords = two factors" | Both belong to knowledge | MFA requires appropriate factor categories |
| "Tapping approve on push is always safe" | Push fatigue / deceptive approval can occur | Number matching, context, and risk controls |
| "Scanning a fingerprint on a phone means the server receives the fingerprint" | Many designs only use biometrics to unlock locally on the device | Distinguish local checks from cryptographic proof sent to server |
| "MFA protects sessions automatically" | Post-login cookies/tokens can still be stolen | Protect sessions, tokens, and assess risk |
| "Admin role is an authentication factor" | Roles describe granted permissions | Roles are authorization data |
| "Adding MFA fixes accessing another user's resources" | Root cause is missing object-level access control | Check permissions per object/action |
| "OIDC and OAuth are the same thing" | They serve different purposes | OIDC focuses on authentication; OAuth delegates access |
| "With MFA, you don't need a recovery process" | Users can lose devices | Controlled recovery avoiding paths weaker than login |
| "Disabling the account is enough" | Old sessions/tokens may remain valid | Revoke/limit associated sessions and permissions |
| "More MFA steps always mean stronger security" | Steps may share the same factor and weakness | Evaluate independence, phishing resistance, and lifecycle |

## 14. Principles for Building an Identification–Authentication–Authorization Flow

Good design begins by defining **protection objectives**:

1. **What assets need protection?** Health records, internal documents, financial data, or machines?
2. **Who are the subjects?** Humans, organizations, devices, services, or anonymous guests?
3. **To what degree must identity be known?** Pseudonym, internal account, or verified real-world identity?
4. **Which threats must be mitigated?** Leaked passwords, phishing, device theft, session spoofing, unauthorized access?
5. **How strong must authentication be?** When is MFA required, which methods, and which users need support?
6. **How are permissions granted?** Roles, resource ownership, relationships, limits, environmental conditions?
7. **Where is authorization evaluated?** The API/resource server must enforce policy, not merely hide UI buttons.
8. **What happens when conditions change?** Role revocation, lost device, account lock, risk detection, or session termination?
9. **How do users recover?** Adding/replacing authenticators through a takeover-resistant process.
10. **Can audits answer what happened?** Log timestamp, event type, subject, resource, and decision, while avoiding storing secrets.

### Default-Deny Policy

For protected operations, the standard principle is **deny by default**: if no policy basis allows the request, reject it. Being authenticated does not create a basis to read an object outside granted scope.

Logical policy example:

```text
Request: user U wants to DELETE record R

If session is invalid         -> DENY
If U lacks DELETE permission  -> DENY
If R is outside U's scope     -> DENY
If action needs step-up
  and extra auth is not met   -> REQUIRE STEP-UP / DENY
If all conditions are met     -> ALLOW
```

This is a **mental model**, not an implementation specification. In practice, one must consider race conditions, revoked permissions, transactions, data consistency, and logging. Yet the rule is easy to recall: **authenticate who is asking; authorize what they can do**.

## 15. Choosing MFA Based on Risk and Usability

Choosing MFA is more than picking "where to send a code." It requires weighing risk, privacy, accessibility, and backup needs.

| Method | Advantages | Considerations |
| --- | --- | --- |
| **TOTP in authenticator app** | Widespread, works without SMS, generates codes on device | Codes can be phished; shared secrets can be copied |
| **SMS/voice** | Accessible to many users | SIM swap, number forwarding, telecom network risks, and phishing |
| **Push approval** | Convenient interaction | Push fatigue and deceptive approvals; needs appropriate number matching/context |
| **FIDO2 security key** | Cryptographic authentication, phishing-resistant via origin binding | Requires device/browser support, enrollment policy, and backup keys |
| **Passkey** | Convenient UX, can reduce password reliance and resist phishing by protocol | Must distinguish synced/device-bound, user verification, new devices, and recovery |
| **Biometrics used with authenticator** | Convenient on-device user verification | Anti-spoofing, fallbacks, privacy, and accessibility |

An organization might choose **phishing-resistant methods** for administrative roles or sensitive transactions while supporting other methods for users without compatible hardware. However, **overall system security can be dragged down by the weakest backup or recovery method**.

### Lost Device Scenario

Suppose a user loses a phone with an OTP app. If support merely asks for a date of birth and disables MFA, an attacker knowing personal info can take over the account without knowing the OTP secret.

A sound recovery process needs:

- Risk-appropriate proof of account ownership.
- Independent verification mechanisms and handling of anomalous requests.
- Notifications when a new authenticator is added or an old factor is removed.
- Delay/approval controls for sensitive actions when needed.
- Safe backup options, such as pre-registered backup keys or protected recovery codes, without treating recovery codes themselves as "two factors" in all situations.
- Auditing and the ability to revoke lost sessions/devices.

The authentication lifecycle spans **enrollment, usage, replacement, recovery, and revocation**, not just the login screen.

## 16. Testing the Three Layers with Contrast Scenarios

A security team can design a test matrix without reading source code:

| Test Case | Input / Condition | Expectation |
| --- | --- | --- |
| T1 — wrong identifier | Nonexistent username | Grant no access; error messages avoid leaking unnecessary data |
| T2 — valid name, wrong proof | Real username, wrong password | Authentication fails; no login session created as account owner |
| T3 — missing second factor | Correct password, MFA required but incomplete | Do not issue a session at the required assurance level |
| T4 — valid MFA, missing permission | Successful sign-in, role does not allow deletion | Delete request is denied |
| T5 — swapped object ID | User A queries an object belonging only to User B | Denied at the request-handling backend |
| T6 — revoked role | Role revoked while session remains active | New requests cannot use revoked permissions beyond policy |
| T7 — sensitive action | User has permission but auth session is too old | Require re-authentication/step-up per policy |
| T8 — lost device | User needs to enroll a new authenticator | Goes through protected and audited recovery |
| T9 — expired token/session | Session is no longer valid | Deny access through the old session |
| T10 — public resource | Unauthenticated user | Allow or deny per public resource policy, without "automatically" forcing an account |

Note: **hiding a UI button is not authorization**. For cases T4/T5, send requests directly to the corresponding API or resource in an authorized test environment; enforcement must reside on the **backend/resource server**.

Similarly, "MFA marked complete" on the client is not proof: the authentication system must verify valid evidence and the application must inspect the result from a trusted source.

## 17. Case Study Exercise: Enterprise Funds Transfer

Suppose a payment system has three roles:

| Role | View Transactions | Create Transfer | Approve Transfer |
| --- | --- | --- | --- |
| `viewer` | Yes | No | No |
| `maker` | Yes | Yes | No |
| `approver` | Yes | No under illustrative policy | Yes |

Additional policies:

- All roles sign in using an organization-approved authentication mechanism.
- High-value transfer approvers require recent **step-up authentication** near approval time.
- One person cannot both create and self-approve the same transaction when **separation of duties** applies.
- All approval decisions must be properly audited.

Consider four cases:

**Case A:** someone enters a valid `approver` username but fails authentication. The system must stop at **authentication**, never granting access based on the claimed account's role.

**Case B:** a `maker` signs in with strong MFA and submits an approval request. **Authorization** still denies it because the role lacks the `approve` action; extra step-up does not turn the role into `approver`.

**Case C:** an `approver` signs in properly and holds approval rights, yet the session is too old. The system can require **step-up** before approval, then re-evaluate remaining conditions.

**Case D:** an `approver` has permissions and strong authentication, yet is the creator of the transaction under review. If separation of duties applies, the system still **denies** due to the business constraint.

This exercise shows that authentication and authorization can both appear in a single decision yet **are not synonymous**: authentication proves the subject; authorization together with business constraints decides whether the action is permitted.

## 18. Practice Exercises and Discussion

**Exercise 1 — Labeling three activities.** For a photo storage service, classify: user enters email, confirms with passkey, views own photos, attempts to delete someone else's photo, and changes assigned role.

**Exercise 2 — Identifying two genuine factors.** Examine pairs: password + PIN, password + TOTP, password + security question, password + FIDO2 key. Explain why "two inputs" is insufficient to conclude MFA.

**Exercise 3 — Identity proofing.** A booking app lets users sign up with a chosen name. A bank requires identity verification before opening an account. Distinguish identity proofing requirements across both settings and explain why both can still use MFA.

**Exercise 4 — Object-level authorization.** Given signed-in users A and B. B owns document 200; A owns document 100. Write the minimum subject, action, resource, and context fields for A requesting to read document 200. What is the expected decision?

**Exercise 5 — Targeted step-up.** Someone is authorized to change the password of **their own** account, yet their login session is hours old. Describe when the system requires extra authentication and why re-authenticating does not grant permission to change someone else's password.

**Exercise 6 — Federated login.** Draw a diagram with user, IdP, application, and resource server. Indicate where authentication happens, where tokens are verified, and where document read permissions are decided.

**Exercise 7 — Account recovery.** A user loses their MFA device. Design at least three controls so the genuine owner can recover without making it easy for an impostor to add their own device.

**Exercise 8 — Risk review.** A system has OTP enabled yet still leaked data because an API failed to check owner ID. Identify which layer the flaw belongs to and state the needed fix beyond saying "enable stronger MFA."

**Exercise 9 — Revoked permissions.** An employee switches departments while still signed in. Describe what must happen on the next data-view request, and potential issues with cached permissions/issued tokens.

**Exercise 10 — Designing test cases.** Build at least six test cases covering bad login, missing MFA, valid MFA with wrong permissions, unauthorized object access, step-up, and authenticator recovery. For each case, record inputs, expected decision, and non-secret evidence to collect.

### Self-Assessment Questions

1. How does identification differ from authentication?
2. Are usernames or customer IDs sufficient secrets for authentication?
3. How does identity proofing at account creation differ from authentication at login?
4. Does having MFA imply the system has verified real-world legal identity?
5. Why is password + PIN usually not MFA?
6. Why does having two OTP codes not automatically create two independent factors?
7. Why does biometric device unlock not mean the server receives or stores biometric images?
8. Which protocol feature of FIDO2/WebAuthn supports phishing resistance?
9. What decision will a user who signed in successfully yet lacks read permission receive?
10. In what decision criteria do RBAC, ABAC, and ReBAC differ?
11. Does additional MFA on a sensitive transaction automatically grant approval authority to an unauthorized user?
12. Why should an access token not be treated as an ID token?
13. When an employee's permissions are revoked, how should active sessions be handled?
14. Why can a system with MFA still suffer from broken object-level authorization?
15. Why can an account recovery workflow undermine all benefits of MFA?
16. Which data should never be written to audit logs, even when login traceability is needed?

## 19. Brief Glossary

| Term | Practical Meaning |
| --- | --- |
| **Identity** | Identity profile of a subject managed by a system/organization |
| **Identifier** | Value referencing an identity, such as an account ID |
| **Identification** | Claiming or resolving the identity used in an interaction |
| **Identity proofing** | Checking evidence to bind a real individual to an identity when needed |
| **Authentication** | Verifying evidence of control over an identity/authenticator |
| **Authenticator** | Means generating authentication evidence |
| **MFA** | Combining at least two appropriate authentication factor categories |
| **Authorization** | Deciding whether a subject may perform an action on a resource |
| **Least privilege** | Granting minimal permissions needed for a task, scope, and duration |
| **Step-up authentication** | Requiring extra authentication when strength or freshness is insufficient for an action |
| **Session** | State maintaining a user's authenticated status over a period |
| **IdP / RP** | Identity Provider / service relying on authentication evidence |
| **RBAC / ABAC / ReBAC** | Authorization by role / attribute / relationship |
| **Audit** | Recording events for inspection, investigation, and accountability per policy |

## 20. Takeaways

- **Identification** answers "who do you claim to be?", **authentication** answers "is there valid evidence?", and **authorization** answers "what can you do on which resource?".
- **Identity proofing** is the work of binding an account to a real person/identity when required; it is not identical to entering a username or daily login authentication.
- **MFA** raises authentication confidence through appropriate factors, yet **does not grant roles, fix authorization bugs, or protect all hijacked sessions**.
- **Two steps are not necessarily two factors**. Evaluate MFA based on factor categories, method, independence, phishing resistance, and how authenticators are protected/recovered.
- **Authorization must check the permissions of the right subject for the right action, right resource, and conditions**, even after the user has successfully signed in.
- **Step-up authentication only increases assurance**, not replacing business permissions. Unauthorized users remain denied even after completing extra MFA.
- **Protect the entire lifecycle**—including enrollment, authentication, session establishment, permission revocation, device enrollment, account recovery, and auditing—for MFA to truly be effective.
