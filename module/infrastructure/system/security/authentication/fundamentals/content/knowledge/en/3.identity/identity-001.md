# Digital identity

> **Chapter:** Identity  
> **Scope:** SECURITY_AUTHENTICATION_FUNDAMENTALS — principles of identity and authentication, from credentials, passwords, MFA, passkeys, and certificates to sessions, tokens, identity federation, and account recovery.  
> **Central question:** **Who or what entity** is the system referring to, based on what information, within what trust scope, and how does a subject prove the right to represent that identity?

## Learning objectives

After this lesson, learners can:

1. Define **digital identity** and distinguish it from a real-world person, identifier, account, credential, login session, and access permissions.
2. Describe the components of a digital identity: subject, identifier, attributes, binding evidence, credentials, and trust relationships.
3. Explain why email addresses, phone numbers, display names, and IP addresses should not be treated as immutable identifiers or authentication evidence.
4. Model the identity lifecycle: registration, attribute verification, credential binding, usage, updating, linking, recovery, suspension, and termination.
5. Identify risks of impersonation, account takeover, identity confusion, improper account merging, and personal data exposure across system boundaries.
6. Apply the digital identity model to user authentication, federated login, and service authentication flows.

## 1. What is a digital identity?

**Digital identity** is the set of information and relationships that a system uses to **recognize, distinguish, and process a subject within a digital context**. A subject can be a person, organization, device, software, or service.

A digital identity typically includes:

- **Identifier:** a marker to reference a subject, such as a system-issued internal ID.
- **Attributes:** information describing the subject, such as display name, verified email, job role, or account status.
- **Relationships and information sources:** which organization issued the identity, which systems accept the information, and which attributes were verified by whom.
- **Method of proving authority to use the identity:** a registered credential or authenticator, such as a password, passkey, or private key bound to a certificate.
- **Lifecycle state:** whether the identity is active, locked, revoked, or closed.

Digital identity is **not synonymous** with a verified legal identity. A forum may use a pseudonymous identity; an internal application may use an employee account; a server may have a service identity. The required level of verification depends on the business purpose and risk.

### One person can have multiple digital identities

Suppose Lan has three independent contexts:

| Context | Identity used | What does the system need to trust? |
| --- | --- | --- |
| Programming forum | Alias and forum-issued member ID | This is the same previously registered account, not necessarily Lan's legal identity. |
| HR system | Employee ID and attributes from the HR department | The subject is tied to a valid employee record with an appropriate employment status. |
| Banking service | Customer profile that has passed the required level of verification | The subject has access to a specific account and meets conditions for sensitive transactions. |

Three identities may belong to the same person, yet they are **not automatically merged**. Nor should a system infer that two profiles belong to the same person simply because they share a name or email address. Linking identities requires a clear purpose, appropriate evidence, and corresponding data-processing authority.

Similarly, **a service identity** can represent an automated process such as the "invoicing service" in production, rather than an employee directly operating the server.

## 2. Separating commonly conflated concepts

The concepts below are closely related, yet they answer different questions:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Subject** | The entity that the identity describes. | An employee, application, or device. |
| **Identifier** | A value used to distinguish or reference a subject within a scope. | Internal ID `73a…`, an issuer and subject ID pair. |
| **Digital identity** | The representation of a subject within a context, comprising identifiers, attributes, links, and state. | An enterprise-managed digital employee profile. |
| **Account** | The record and capabilities that a service provides to a user/subject. | An account on a project management application. |
| **Credential** | Information/evidence used to prove authority to use an identity. | Password, passkey private key, private key corresponding to a certificate. |
| **Authenticator** | A means or mechanism using an authentication factor to generate evidence. | Hardware security key, TOTP app, device holding a passkey. |
| **Authentication** | Checking the evidence presented by a subject to establish identity according to policy. | A server verifying a passkey challenge response. |
| **Authorization** | Deciding which actions are permitted on a specific resource. | Allowed to edit only projects belonging to one's assigned team. |
| **Session / token** | A mechanism carrying or referencing the login result and usage context after authentication. | Session cookie or access token used with an API. |

**A display name is not a trustworthy identifier; an identifier is not a credential; a credential is not a permission; successful authentication is not a license to access every resource.**

For example, a user changes their display name from "lan.dev" to "lan.tech". The system still needs to recognize this as the same account record thanks to a stable identifier. Renaming should not create a new identity or cause loss of owned data.

## 3. Component model and boundaries of digital identity

A simple model:

~~~mermaid
flowchart LR
    S["Subject\nPerson / service / device"]
    D["Digital identity profile\nInternal ID, attributes, state"]
    C["Credential / authenticator\nPassword, passkey, private key"]
    I["Issuer / IdP\nEstablishes and manages identity"]
    A["Application / API\nRelies on evidence to serve"]
    S -->|"Represented in context"| D
    D -->|"Binds authentication method"| C
    I -->|"Issues / verifies attributes or identity"| D
    C -->|"Proves control"| A
    I -->|"Asserts identity via trusted protocol"| A
    A -->|"Checks permissions and state"| D
~~~

The diagram is conceptual: in one system, the application may both manage identities and authenticate directly; in a system using SSO, an Identity Provider (IdP) authenticates and the application relies on a verified identity assertion.

The key point is **who makes a statement** and **who has the authority to verify that information**. For example:

- A browser sending `"role: admin"` on its own is **client-self-asserted** data.
- An HR system providing a department attribute for an employee is information from an **authoritative source**.
- An IdP issuing a valid token to an application is information **verified according to a trust relationship and protocol**.
- The application itself must still check whether the user has permission to modify the **specific target object**.

Trust boundaries lie between client and server, between application and IdP, between internal services, as well as between an attribute source and the decision point. No piece of data becomes trustworthy merely because it is placed in JSON, an HTTP header, or a plausible-looking variable name.

## 4. Identifiers: stable, unique, and scoped

### 4.1 An identifier only has meaning within its scope

Two companies can both use employee ID `"1001"` without referring to the same person. An identifier usually needs to be paired with an **issuing scope** or an **issuer**.

For example, in OpenID Connect (OIDC) login, the pair:

~~~text
issuer  = https://id.company-a.example
subject = opaque-subject-88
~~~

represents a subject within that issuer's identifier namespace. The same subject string issued by a different issuer is **not by default** the same identity.

### 4.2 Do not use mutable information as the unique key for an identity

| Value | Can it change or be reused? | Reasonable usage |
| --- | --- | --- |
| Randomly generated, stably managed internal ID | Designed not to be reassigned within system scope | Internal reference key for subject/account. |
| Email | Can change, lose control, or be reassigned | Contact channel, optional login name; must track verification status. |
| Phone number | Can be reassigned or transferred | Contact channel or risk-based secondary factor; not an immutable identifier. |
| Display name | Easily changed, can collide | Displayed in UI, should not be used for authorization decisions. |
| IP address | Changes, can be shared via NAT/proxy | Contextual signal and anomaly detection; does not prove a specific human. |
| IdP-issued subject | Meaningful within the issuer's scope and IdP rules | Maps from federated identity to internal account using a source-scoped identifier. |

Even a verified email only confirms **a form of email control at the time and under the verification process used**; it does not prove all legal information and does not guarantee control will persist forever.

**Design principle:** use a durable internal ID for data relationships; keep email/phone/name as mutable attributes; for federated identities, map using a key with an **explicit issuing source**, such as an `issuer + subject` pair.

### 4.3 Public identifiers and internal identifiers

An API may expose public reference IDs, but **hard-to-guess IDs do not replace permission checks**. If a user swaps an ID in a URL to view someone else's profile and the API does not check ownership, that is an object-level access control vulnerability (IDOR/BOLA), even when the ID is randomly generated.

We can distinguish:

- **Internal ID:** data linkage key, optimized for integrity and governance.
- **Public ID:** value used in URLs/APIs, which can be decoupled from storage keys.
- **Federated ID:** identifier issued by another IdP, meaningful only together with source information.

Authorization rules must evaluate **authenticated subject + resource + action + context**, not just the data type or shape of an ID.

## 5. Identity attributes and trust levels

An identity profile may contain name, department, organization, email, groups, employment status, and more. These attributes vary in provenance and trustworthiness.

For example:

| Attribute | Possible source | What the system should record |
| --- | --- | --- |
| Display name | User self-edit | Used for UI presentation, insufficient to establish legal identity. |
| Contact email | User-submitted and verified via link/code | Verification timestamp and whether it remains usable. |
| Department | HR system | Issuing source, sync timestamp, updates upon role change. |
| Employment status | HR management process | Must update on offboarding; may affect permissions. |
| Application role | Application authorization policy | Never taken directly from a client-submitted field. |
| Identity verification level | Registration/proofing process suited to the business | Evidence type, verifier, and timestamp, within necessary bounds. |

Sensitive information must be collected and stored purposefully; do not retain ID document photos, biometrics, or identifying data merely because it "might be useful later."

### Self-assertion, channel verification, and identity proofing are three different things

1. **Self-assertion:** the user types "My name is Lan." The system only knows a claim was made.
2. **Channel verification:** the user clicks a link sent to an email. The system knows the user can access that email under the mechanism in use.
3. **Identity proofing:** a dedicated process linking a profile to a real-world subject using evidence and checks commensurate with risk.

Not every application needs the third step. For a pseudonymous forum, proving authority to use the same account may be enough. For business workflows subject to customer-identity regulations, the system may need stronger proofing. Never call `"email verified"` a `"verified human identity"`.

## 6. How are credentials bound to an identity?

The system must determine **which evidence is permitted to represent which identity**. That relationship is called binding a credential/authenticator to an account or subject.

A passkey registration flow may proceed as follows:

1. The user is in a registration context or a session with sufficient assurance to add an authentication method.
2. The server generates a fresh challenge and initiates credential registration for the target account.
3. The device creates a key pair via WebAuthn/FIDO2, protects the private key, and sends the required registration data, including the public key.
4. The server verifies the challenge, origin/RP ID, and registration conditions per policy, then stores the binding between **credential ID, public key, and internal account ID**.
5. At login, the server issues a fresh challenge; the authenticator proves possession of the private key; the server verifies the response and identifies the corresponding account.

For passwords, the system stores a **salted password hash** using an appropriate dedicated algorithm such as Argon2id; it never stores plaintext passwords and never treats passwords as identifiers. For service digital certificates, the system must verify possession of the private key, the trust chain/issuance constraints, and map the certificate to the right service identity.

An account may have multiple authenticators to maintain access when changing devices. Conversely, a credential must not be bound to another account merely because a client sends a new ID: adding, removing, or replacing authenticators must be protected according to risk level.

**MFA** is the combination of authentication factors that are independent by design, such as something the user knows and a device they possess. Two screens asking two secrets from the "something you know" category do not automatically create MFA. Passkeys often use local unlocking via PIN or biometrics; the server verifies cryptographic proof without needing to receive fingerprint data.

## 7. Digital identity lifecycle

A digital identity is not a record created once and kept unchanged forever. Every change can affect the validity of credentials, sessions, and permissions.

~~~mermaid
flowchart TD
    A["Create profile / register"] --> B["Risk-appropriate verification"]
    B --> C["Bind credential / authenticator"]
    C --> D["Active: authenticate, update, authorize"]
    D --> E["Update info, add device,\nlink or recover"]
    E --> D
    D --> F["Lock / suspend"]
    F --> G{"Valid grounds for recovery?"}
    G -->|"Yes"| E
    G -->|"No / terminated"| H["Revoke access, close or delete\nper policy"]
    D --> H
~~~

| Stage | What the system must control | Consequences if mishandled |
| --- | --- | --- |
| **Enrollment** | Prevent unauthorized duplicates, verify contact channel, establish appropriate subject | Assigning profile to the wrong person or creating fake identities. |
| **Identity establishment/proofing** | Choose appropriate proofing level, know provenance and evidence limits | Mistaking self-asserted info for verified identity. |
| **Credential binding** | Allow binding only to the right account, verify account management authority | Attacker adds their own passkey or MFA device. |
| **Active use** | Verify evidence, protect sessions/tokens, authorize every operation | Session hijacking or privilege abuse. |
| **Attribute updates** | Control who can edit, re-verify required attributes, keep proper audit trail | Changing email to redirect recovery control. |
| **Identity linking** | Verify evidence from both sides, consistency, and proper consent | Merging two different people's accounts into one. |
| **Recovery** | Treat credential loss as a sensitive action; defend against social engineering | Bypassing MFA via a weak forgot-password flow. |
| **Suspension / revocation / closure** | Invalidate credentials and permissions, handle existing sessions/tokens, manage data per policy | Departed users can still log in; old tokens remain valid. |

Do not simply set an `"inactive"` flag in the database and assume all issued access tokens become invalid immediately. Depending on architecture, an API might accept an unexpired token until it expires; revocation mechanisms, short TTLs, status checks, or designs aligned with invalidation requirements are needed.

## 8. Federated identity and SSO: when an application trusts an IdP

An organization may use an Identity Provider (IdP) to authenticate employees across multiple applications. The receiving application (Relying Party, RP) must establish a **trust relationship** with the IdP and verify results using the corresponding protocol.

~~~mermaid
sequenceDiagram
    participant U as User
    participant R as Application (RP)
    participant I as Identity Provider
    participant A as API
    U->>R: Open feature requiring login
    R->>I: Redirect to configured authentication flow
    U->>I: Present credential / complete MFA
    I-->>R: Federated protocol response
    R->>R: Verify source, token, context, and map subject
    R-->>U: Establish application session
    U->>R: Request resource
    R->>A: Authenticated / appropriately authorized query
    A-->>R: Result after permission check
~~~

In OIDC, systems typically rely on a verified **ID token** to recognize the authentication event and subject for the appropriate client. The application must verify conditions appropriate to the flow, including issuer, audience, signature, expiration, and nonce if required by the flow; while also protecting state, exchanging the authorization code securely, and handling the callback in the proper context.

**OAuth 2.0 is an authorization framework**, not by default a user identity authentication protocol. An **access token** used to access resources may be scoped to a specific API and audience; neither an arbitrary token nor an `"email"` claim should be treated as valid proof of application login.

### Mapping an identity from an IdP to an internal account

Illustrative data model:

~~~text
LocalAccount
  internalId: "acct_b72f"        # Stable application-issued ID
  displayName: "Lan"
  status: "active"

FederatedIdentityLink
  accountId: "acct_b72f"
  issuer: "https://id.company-a.example"
  subject: "subject-opaque-88"  # Issuer-scoped identifier

ContactPoint
  accountId: "acct_b72f"
  email: "lan@example.test"
  emailVerified: true
~~~

The values above are illustrative dummy data, not real configuration or tokens.

If Lan changes her email but the IdP still issues the same issuer/subject pair, the application can recognize the same federated identity, provided the trust relationship and governance rules remain valid. If someone else owns the old email, **do not automatically transfer the old account to that person**.

If the application connects to two IdPs, two issuer/subject pairs may map to one internal account, **only after a protected linking process**.

### Account linking is a sensitive action

A common mistake is automatically merging two accounts when they share the same email. This can be exploited if an email is reassigned, unverified, or if providers apply different rules to email attributes.

A safe process should:

1. Identify the internal account the user **currently controls** and require re-authentication if risk is high.
2. Complete the flow proving control of the **external identity** to be linked, via a trusted IdP.
3. Check for conflicts: is the issuer/subject pair already linked to another account? Does the system permit relinking?
4. Record the decision, send appropriate notifications, manage unlinking capability, and avoid locking the user out of their sole account.
5. After linking, base authorization on the **effective internal subject**, accepted attributes, and policy—not on "same email."

## 9. User identity, device identity, and service identity

Authentication does not apply only to humans.

**Users:** the system needs to know the account is being used by someone authorized to present the credential. A session created after login does not guarantee the person holding the device at every moment is still the original user; sensitive operations may require re-authentication.

**Devices:** a device may be issued its own key/certificate and carry a trust state. An authenticated device does not prove who the current human user on the device is. Conversely, an authenticated user does not prove the machine they are using is secure.

**Services:** an automated process can prove its identity via mTLS or service credentials. The API must authenticate the calling service, verify the right audience and least privilege; a service name in a self-asserted header is insufficient.

**Privileged accounts and shared accounts:** pose traceability and privilege risks. Prefer individual identities or explicit task identities, separate administrative privileges from everyday accounts, restrict scope, and maintain proper audit logs.

For example, if an employee logs into a dashboard and the dashboard calls an order-processing API, the API must distinguish:

- **Which application is calling the API?** The intermediate service's identity.
- **On behalf of which user is the operation performed?** A granted and verifiable delegation context.
- **Does that user have permission on this order?** Authorization on the target resource.

Those three questions are not answered by a client-supplied `"userId"` string.

## 10. Threats when designing digital identity

| Threat | Example | Core countermeasure |
| --- | --- | --- |
| **Impersonation via self-asserted identifiers** | Request supplies `"userId"` or `"serviceName"`. | Authenticate on the server and bind the request to a subject derived from valid evidence. |
| **Account enumeration** | API reveals "this email exists" through distinct login/recovery responses. | Minimize account-state disclosure, rate-limit requests, and monitor abuse. |
| **Credential stuffing / password spraying** | Trying leaked passwords across many accounts. | Strong passwords, MFA/phishing-resistant methods, risk-based lockout/rate limits, anomaly detection. |
| **Phishing** | Fake page requesting password or OTP. | Prefer passkeys/FIDO2 where appropriate, protect login flows and user communications. |
| **Replay** | Replaying an old message/evidence to pass a check. | Fresh challenges, nonces, expiration, audience and context binding. |
| **Session / token theft** | Valid token stolen via malware, logs, or XSS. | Protect storage, cookies/tokens, expiration, revocation, and step-up authentication when needed. |
| **Mis-merging identities** | Auto-linking two IdPs on matching email. | Rely on issuer/subject, prove control of both sides, handle conflicts. |
| **Recovery abuse** | Attacker swaps email/MFA device via a weak channel. | Protect reset and enrollment as sensitive actions; rate limits, notifications, additional checks. |
| **IDOR/BOLA** | Changing a profile ID in URL to view another user's data. | Per-object and per-action authorization on the API side. |
| **Unrevoked identity** | Departed employee's permissions and tokens stay active. | Sync state, disable credentials/permissions, manage token/session lifecycles. |
| **Unnecessary correlation** | Using the same public ID across services makes user activity easy to track. | Minimize collected data, consider contextual/pairwise identifiers, limit sharing. |

**Common thread:** flaws do not happen only at password entry. They can arise during identity creation, ID selection, attribute updates, session establishment, token exchange, IdP linking, and recovery.

## 11. Digital identity and privacy

Digital identities often contain personal data. A secure design must ensure **the right data, for the right purpose, by the right authorized party**.

Some practical principles:

- **Data minimization:** if the application only needs to confirm a user meets an age policy, do not require storing full identity documents by default.
- **Purpose limitation:** information collected for authentication and recovery is not automatically permitted to be shared for unrelated purposes.
- **Context-scoped identifiers when needed:** per-application or per-sector identifiers help limit cross-service activity correlation. However, **pseudonymity does not mean absolute anonymity**.
- **Protect sensitive attributes:** control read access, encrypt where appropriate, and avoid putting credentials, tokens, or unnecessary personal data into logs.
- **Data lifecycle management:** maintain policies for updating, retaining, deleting, and handling verification evidence in line with business and legal requirements.
- **Transparency with users:** explain what is collected, verified, and shared, and support updating info and correcting discrepancies.

An internal numeric ID may look meaningless in isolation, yet still remain **linkable to an individual** if the system maintains a mapping table. Therefore, replacing names with IDs does not automatically eliminate all privacy risks.

## 12. Design example: a learning service

Suppose a learning platform supports email registration, passkey login, student linking of school accounts via SSO, and instructor class-management permissions.

### 12.1 Choosing the identity structure

~~~text
Subject (internal account)
  id                    # Durable internal ID, never reused
  status                # Active / suspended / closed
  createdAt

Contact
  subjectId
  email
  verifiedAt            # May be unverified or require re-verification

Authenticator
  subjectId
  type                  # Passkey, password, ...
  credentialReference   # Does not contain private key or plaintext password
  status

ExternalIdentityLink
  subjectId
  issuer
  externalSubject       # Pair (issuer, externalSubject) must be uniquely managed

Membership
  subjectId
  classId
  role                  # Example: learner, instructor
  status
~~~

This is an illustrative model; actual storage depends on the product. **Membership** represents permissions within a class, whereas **Authenticator** represents how authority to use an account is proven. The two data types serve different purposes.

### 12.2 Login and class access flow

~~~text
1. User completes a valid login challenge.
2. Server maps the credential or (issuer, subject) to an internal subjectId.
3. Server establishes a session/token for the authorized subject and context.
4. On GET /classes/{classId}/students:
   a. API verifies the session/token for the right audience and validity;
   b. API takes subjectId from the verification result, never trusting subjectId in the body;
   c. API checks Membership/role for the requested classId;
   d. API returns data if permitted, otherwise denies.
~~~

If a student changes their email, **`subjectId` does not change** and learning progress is not lost. If the student links school SSO, the system attaches a federated link only after proving control of both the current account and the school account. If a user leaves the school, the system must clearly decide which source revokes class permissions; losing SSO should not automatically equate to deleting all learning progress unless business rules require it.

### 12.3 Three design mistakes to avoid

**Mistake 1 — Granting permissions by email:** the server allows anyone with an email ending in a school domain to be an instructor. An email domain does not by itself prove an instructor role. Permissions must be granted by a trusted source and checked per class.

**Mistake 2 — Auto-merging accounts:** a user logs in via SSO and the IdP-returned email matches a student account, so the system merges them automatically without proving control of the original account. If the email info is wrong or reassigned, account takeover can occur.

**Mistake 3 — Trusting client-supplied `subjectId`:** a client sends an instructor's `subjectId` in a grade-update request. If the API uses that ID as the acting subject without checking session/token proof and class role, a student can impersonate an instructor.

## 13. Pre-implementation design questions

When designing any flow involving digital identity, ask yourself:

1. **Who is the subject?** Human, device, or service? What scope does the identity belong to?
2. **Who issues the identifier?** Is the ID durable and clearly scoped? Is there any risk of reassignment or collision?
3. **Where do attributes come from?** Self-asserted, email-verified, or an authoritative source? Can attributes go stale?
4. **By what process are credentials bound to an account?** Who can add, replace, or remove them? Is re-authentication required?
5. **Who authenticates and who consumes the result?** Which trust boundaries do the client, server, IdP, and API cross?
6. **When using SSO, how does the app map the subject?** Are issuer/audience, protocol context, and linking conflicts verified?
7. **Where do specific permissions live?** Does the server check subject, object, and action?
8. **What happens on credential loss, offboarding, or account lockout?** How are sessions, tokens, permissions, and recovery flows handled?
9. **What data truly needs to be retained?** Is real-world identity proofing needed, or is a secure pseudonymous account sufficient?

## 14. Self-check

**Question 1.** Do two accounts with the same display name and email necessarily belong to a single digital identity?

**Answer:** No. Emails and names can change, be reassigned, or appear across multiple systems. Each identifier must be interpreted within its issuing scope and source; account linking requires its own verification workflow.

**Question 2.** An application receives two identical `sub = "A123"` values from IdPs with different `iss` values. Should they be merged automatically?

**Answer:** No. `sub` must be interpreted within the scope of its respective issuer; the `iss + sub` pair identifies a federated identity under configured relationships. Merging should occur only through an authorized workflow.

**Question 3.** Is a person who has verified their email automatically considered to have verified their legal identity?

**Answer:** No. Email verification primarily proves control of a channel at the time of checking. Identity proofing requires a separate evidence workflow suited to the business.

**Question 4.** If unpredictable random IDs are used in URLs, can the API skip permission checks on resources?

**Answer:** No. Unpredictable IDs only reduce ID guessing; permissions must be checked based on the authenticated subject, target object, and action.

**Question 5.** Why must employment termination status connect to issued credentials and sessions?

**Answer:** Because merely updating an HR record does not ensure credentials, tokens, sessions, or app permissions are invalidated. Identity termination workflows must handle all active access paths.

**Question 6.** Does a device with a valid certificate already prove the identity of the person currently using that device?

**Answer:** No. A certificate can authenticate the device or service holding the private key; authenticating the human user requires appropriate evidence and policy.

**Question 7.** A user lost their passkey and wants to add a new passkey. Is this merely a profile configuration edit?

**Answer:** No. This operation can transfer control of the identity to another subject, so it must be protected by secure recovery and authenticator-binding procedures.

## Key takeaways

**Digital identity is how a system represents a subject within a trust context.** Identifiers indicate which profile is referenced; attributes describe that profile and have distinct trust sources; credentials prove authority to use an identity; sessions and tokens carry authentication results within bounds; authorization determines permitted actions.

Secure design requires scoped and stable identifiers, source-appropriate verification, controlled credential binding and recovery, identity linking that does not rely solely on email, full lifecycle state management, and privacy protection. This forms the foundation for defending against phishing, replay, and login abuse while building trustworthy authentication flows.
