# Relationship Among MFA, IAM, SSO, and the Account Lifecycle

## 1. The Big Picture: Four Concepts Answering Four Different Questions

An organization may deploy **Multi-Factor Authentication (MFA)** on its login portal, **Single Sign-On (SSO)** across dozens of apps, and centralized **Identity and Access Management (IAM)**, yet still face exposures: a departed employee still opens an old app session; an employee switching departments keeps unneeded admin privileges; or an impostor calls support to register a new MFA device.

The root cause is not necessarily broken MFA or SSO. More often, **the control layers are not connected across the account lifecycle**.

Distinguish four questions:

| Concept | Core Question | Example Controls |
|---|---|---|
| **IAM** – Identity and Access Management | *Who is allowed to have an account, access which resources, under what conditions?* | Account creation, groups, roles, permission policies, access reviews and revocation |
| **MFA** – Multi-Factor Authentication | *Has the party requesting sign-in proved control over multiple independent authentication factors?* | Passkey with user verification, security key, password paired with TOTP |
| **SSO** – Single Sign-On | *How does a user sign in once to an identity system and access multiple trusted apps?* | Federated flows via an identity provider, OIDC, or SAML |
| **Account lifecycle** | *When must identities, permissions, and auth methods be provisioned, modified, suspended, revoked, or deleted?* | Joiner – Mover – Leaver workflows, temporary account handling, and recovery |

**IAM is the broad governance scope**; MFA is an authentication mechanism; SSO is a federated login experience and architecture; account lifecycle is the end-to-end process deciding when those mechanisms apply or must terminate. This lesson belongs to the **Multi-Factor Authentication Fundamentals** chapter in module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, aiming to **understand the nature of multi-factor authentication and related factors**. It is framed in **general system security**, independent of any specific programming language, product, or platform.

> **Core theme:** MFA raises confidence that the signer controls authentication factors; SSO conveys login outcomes across parties; IAM decides access permissions; and lifecycle management ensures those rights and factors exist only during valid periods. No layer completely replaces another.

## 2. Learning Objectives

After this lesson, you can:

1. Accurately define MFA, IAM, SSO, IdP, relying apps, and account lifecycle.
2. Distinguish **identification, identity proofing, authentication, authorization, session creation, and audit logging**.
3. Describe the flow of a user signing in via an MFA-enabled IdP into an SSO-connected app.
4. Explain why **SSO does not mean MFA**, and successful MFA does not grant access permissions on its own.
5. Distinguish managing **user accounts**, **app permissions**, **enrolled MFA factors**, and **active sessions/tokens**.
6. Analyze the three major events of the **Joiner – Mover – Leaver (JML)** lifecycle.
7. Design policy-level steps for onboarding, role changes, offboarding, lost devices, and MFA recovery.
8. Spot gaps in side login paths, guest accounts, legacy systems, SSO sessions, and support workflows.
9. Build an MFA policy matrix by risk level, role, and sensitive actions.
10. Propose monitoring metrics, tests, and ways to improve overall design.

## 3. Six Activities Commonly Lumped Together as "Sign-In"

In practice, separate these steps:

| Activity | Meaning | Question to Answer |
|---|---|---|
| **Identification** | User declares an identifier, such as an account name | "Who am I claiming to be?" |
| **Identity proofing** | Verifying a real individual truly binds to an identifier, proportional to risk | "Who should receive this account?" |
| **Authentication** | Checking the signer controls factors bound to the account | "Is this someone controlling the authenticator?" |
| **Authorization** | Determining allowed actions/resources after authentication | "What is this person allowed to do?" |
| **Session management** | Maintaining authenticated state for a period | "Is authentication still fresh enough and session valid?" |
| **Audit/governance** | Logging events, reviewing, and adjusting permission grants | "Who decided, when, and under what conditions?" |

Someone can **authenticate very strongly** yet still be barred from viewing payroll if lacking corresponding authorization. Conversely, an admin account with weak sign-in methods becomes a high risk. MFA and authorization must work together without being conflated.

### Three Related Assurance Levels

NIST digital identity guidelines distinguish:

- **IAL (Identity Assurance Level):** assurance of the identity proofing process, binding an account accurately to a real person.
- **AAL (Authentication Assurance Level):** assurance when the user proves authenticator control during an authentication event.
- **FAL (Federation Assurance Level):** assurance of conveying identity/authentication outcomes across federated parties.

These three axes address **three different problems**. An SSO session protected by a sound federation protocol does not guarantee high AAL if login used only a password; strong MFA does not compensate for issuing an account to the wrong person initially. When apps demand high assurance, inspect the **full pipeline**, not just the OTP screen.

## 4. Which Step Does MFA Protect?

MFA requires evidence from **at least two different authentication factor categories**, or a multi-factor authenticator meeting corresponding rules:

| Factor Category | Examples | Typical Risks |
|---|---|---|
| **Something you know** | Password, PIN | Password guessing, leaks, reuse, phishing |
| **Something you have** | Security key, device holding cryptographic keys, OTP generator app | Device loss, secret theft or cloning, session spoofing |
| **Something you are** | Fingerprint, face used to unlock authenticator | Sensor errors, biometric spoofing, weak device recovery |

Signals like **geolocation, IP address, access time, and device trust** help evaluate risk, yet **do not automatically become independent authentication factors** just because they are checked in the same session.

### Cases Mistakenly Called MFA

- **Password + security question:** usually still two forms of user knowledge, not two independent categories.
- **Password + PIN:** both belong to knowledge; does not form MFA by itself.
- **Two different passwords:** still one factor category.
- **Password + corporate IP:** IP is a context/access-rule signal, not a second authenticator.
- **OTP via email:** independence depends on email account protection and risk of shared device/session compromise; do not assume it is a strong second layer by default.
- **A passkey with user verification:** when executed via a cryptographic authenticator combined with an activation factor like PIN or biometrics under suitable design, can provide multi-factor authentication in a single user-visible step. **Do not treat all passkey usages as automatically equivalent to the same AAL**; inspect the method and verifier policy.

### Relative Strength of Methods

| Method | Characteristics | Evaluation Guidance |
|---|---|---|
| **FIDO2/WebAuthn security key** | Cryptographic key bound to service origin; can require user verification | Prioritize for privileged users and high-risk resources |
| **Passkey with suitable user verification** | Cryptographic key login; users typically verify via device PIN/biometrics | Good for curbing phishing; assess key syncing, recovery, and target assurance level |
| **TOTP from authenticator app** | Time-rotating codes; can be phished into fake pages | Better than password alone, yet **not real-time phishing-resistant** |
| **Push approval** | User approves on device; can add number matching | Must curb prompt spam and prevent accidental approvals |
| **SMS/voice OTP** | Relies on phone number and carrier | Vulnerable to SIM swap, number theft, phishing; phase toward phishing-resistant options |
| **Single-use recovery codes** | Recovery channel when device is unavailable | Must be issued, stored, used once, and revoked securely |

No single method is optimal for **all people and all circumstances**. Policies must balance assurance, accessibility, recoverability, operational cost, and legitimate-user lockout risk. For high-risk apps, prioritize **phishing-resistant methods** when feasible.

## 5. What Does IAM Cover Beyond Login?

**Identity and Access Management (IAM)** is the set of policies, workflows, and systems managing **digital identities** and **resource access rights**. In organizations, IAM typically spans:

1. **Identity sources:** HR records, contractors, partners, or customers; identity owners.
2. **Account creation and synchronization:** central accounts and per-application accounts.
3. **Identity correlation/linking:** ensuring the same person is accurately identified across systems.
4. **Authentication:** passwords, MFA, passkeys, login sessions, and risk policies.
5. **Authorization:** roles, groups, attributes, least-privilege access policies.
6. **Provisioning and deprovisioning:** adding/removing rights on onboarding, role change, offboarding.
7. **Governance and auditing:** approvals, periodic reviews, detecting unneeded permissions.
8. **Incident response:** locking accounts, revoking sessions, tokens, authenticators, and restoring access.

Related terms:

- **IdP (Identity Provider):** performs authentication and issues user claims to relying apps. An IdP is usually one component inside IAM architecture, not all of IAM.
- **IGA (Identity Governance and Administration):** focuses on identity lifecycles, access requests/approvals, reviews, and compliance evidence.
- **PAM (Privileged Access Management):** governs privileged access, admin accounts, and sensitive sessions.
- **Directory:** store and lookup source for accounts, groups, or attributes; may sync with IdP/IGA.
- **Policy engine:** evaluates access conditions, such as roles, device posture, risk level, and authentication assurance.

An organization with sound IAM does not just answer "can they log in?", but also **why they have access**, **who approved it**, and **when that access must expire**.

## 6. What Is SSO? It Solves Experience and Federated Trust

**Single Sign-On (SSO)** lets users authenticate in one central place and then use multiple apps within a trusted ecosystem without re-entering separate credentials at every app. This usually relies on **federation**:

- **IdP:** identity provider authenticating the user.
- **Relying Party (RP) / Service Provider (SP):** application relying on IdP-supplied results.
- **Federation assertion/token:** verifiable message communicating authentication outcomes and required attributes.
- **Trust configuration:** signing keys, metadata, issuer, audience, redirect endpoints, time bounds, and federation policies.

Common standards are **OpenID Connect (OIDC)** and **SAML 2.0**. OAuth 2.0 is primarily an **access delegation/authorization** framework; OAuth 2.0 itself should not be called an authentication standard or have access tokens defaulted to identity proof at apps.

### SSO Login Flow Combined with MFA

~~~mermaid
sequenceDiagram
    participant U as User
    participant RP as App A (RP)
    participant IDP as IdP / Auth System
    participant P as IAM/MFA Policy

    U->>RP: Request app access
    RP-->>U: Redirect to IdP per SSO flow
    U->>IDP: Declare account / begin login
    IDP->>P: Check account status, policy, risk
    alt MFA or step-up required
        IDP->>U: Prompt for suitable auth factor
        U->>IDP: Complete auth challenge
        IDP->>P: Verify completion conditions
    else Existing IdP session still compliant
        IDP->>P: Confirm assurance/session satisfies policy
    end
    IDP-->>U: Return protocol federation result
    U->>RP: Deliver result to application
    RP->>RP: Verify assertion/token and local permissions
    RP-->>U: Establish app session if permitted
~~~

This is a **conceptual** diagram, not a step-by-step trace of every protocol. OIDC or SAML involves redirects, code exchanges, or back-channel calls depending on configuration.

**Key takeaway:** MFA is usually enforced at the IdP during SSO login; the RP must **verify the federation result** and can enforce its own policy demanding an appropriate authentication level. Not every app automatically knows all factors used; assurance data must be supplied and interpreted under a **trust agreement**.

## 7. SSO Does Not Automatically Create MFA

An SSO system can be configured with passwords alone. Users then enter multiple apps after **one single-factor authentication**. SSO reduces password prompts, yet if the IdP account is compromised, the blast radius widens.

| Configuration | Has SSO? | Has MFA? | Assessment |
|---|---|---|---|
| Multiple apps share an IdP; users enter only a password | Yes | No | Convenient login yet lacks supplemental factors |
| IdP requires password + TOTP; apps use federated sessions | Yes | Yes | MFA at IdP, though TOTP lacks real-time phishing resistance |
| Standalone app requires password + security key | Not necessarily | Yes | MFA without needing SSO |
| App allows direct local accounts bypassing the IdP | Possibly SSO on other paths | Not assured | Exists a policy **bypass path** |
| IdP uses policy-compliant passkey; RP checks assurance & permissions | Possibly | Depends on verification mechanism | Must check policy and assurance signals |

### Why Enabling MFA on the IdP Is Not Enough

Ask about **every access path**:

1. Do apps still retain **local passwords** or "sign in with email" alongside SSO?
2. Are there **API tokens**, app passwords, legacy protocols, or access keys bypassing MFA policy?
3. Are there **emergency admin accounts**, partner/guest accounts, bot accounts, or service accounts?
4. Can users **reset passwords or change MFA factors** via a flow weaker than standard login?
5. When an account is locked, do application sessions remain alive?
6. Does the RP properly validate issuer/audience/signature and assertion conditions?
7. Do some apps require SSO only on web UI, while mobile apps or CLI tools still log in locally?

MFA coverage must be measured across **all meaningful access paths**, not just the primary SSO screen.

## 8. How Do IAM, IdP, and Applications Divide Responsibilities?

In a common model, identity governance systems and HR sources decide **who should have accounts**, the IdP manages sessions and authentication methods, and each application enforces its own **business permissions**.

~~~mermaid
flowchart LR
    H["HR / Contract Source<br/>Joiner–Mover–Leaver events"] --> G["IAM/IGA<br/>lifecycle, approvals, roles"]
    G --> IDP["IdP<br/>login + MFA + sessions"]
    G --> PR["Provisioning/SCIM<br/>create/update/disable accounts"]
    PR --> A["App A"]
    PR --> B["App B"]
    IDP -->|"SSO assertions"| A
    IDP -->|"SSO assertions"| B
    A --> AUTH["Local authorization and app sessions"]
    B --> AUTH
~~~

There is no rule forcing all organizations to match the diagram identically: sometimes the IdP handles broad IAM duties, sometimes apps manage permissions internally, sometimes SCIM is absent. What matters is **assigning who is the source of truth for each data type** and verifying synchronization.

| Data / Decision | Possible Owner | Consequence If Unclear |
|---|---|---|
| Is the person still with the organization? | HR / contracting system | Departed individuals remain treated as active |
| Central account and identifier | IAM / IdP | Duplicate accounts, wrong person linked, email change breaks linkage |
| Which MFA methods has the user enrolled? | IdP / authenticator service | Old authenticators go unrevoked |
| Roles inside applications | IAM + app owner | Account retains privileges after department transfer |
| Active application sessions | RP / application | Locking IdP fails to immediately cut off access |
| API keys / personal tokens | RP or issuing platform | Old tokens keep working outside SSO sessions |
| Who approves privileged rights? | Resource owner / IGA / PAM | Elevated rights persist forever or go unaudited |

## 9. Provisioning Is Not the Same as SSO

One of the commonest misconceptions is **"we have SSO, so we don't need to create/delete accounts in apps."**

In reality, there are typically two separate tracks:

- **Authentication/federation:** user authenticates with IdP; RP verifies assertion and sets up a session.
- **Provisioning/deprovisioning:** creating, updating, disabling, or deleting user profiles/accounts at the RP per lifecycle policy.

An app can auto-create an account on first SSO login, commonly called **Just-In-Time (JIT) provisioning**. Yet auto-creation at first login **does not mean automatic revocation when the user leaves**.

### Where Does SCIM Fit?

**System for Cross-domain Identity Management (SCIM)** is a standard for exchanging and managing identity resources like Users/Groups across systems. In many deployments, provisioning tools use SCIM to create accounts, update attributes/groups, and mark accounts inactive.

Scenario examples:

| Situation | What SSO Solves | What Provisioning/SCIM Must Solve |
|---|---|---|
| Employee signs into app for the first time | Authenticates and creates federated session | Should account be created, and with the right permissions? |
| Employee changes departments | Can still use existing IdP | Remove old groups/rights, grant approved new rights |
| Employee leaves the company | IdP blocks new logins | Disable RP account, revoke keys/tokens/sessions where supported |
| Partner contract ends | No new SSO sessions issued | Revoke guest account and existing shared access |
| User changes email address | SSO must correlate to the same identity | Avoid creating duplicate accounts or hijacking someone else's |

**Do not treat SCIM success as proof all sessions/tokens ended.** Actual impact depends on how the app implements deprovisioning and session management. Verify real state directly on the app.

### Stable Identifiers Matter More Than Email

Emails can be renamed, change domains, or be recycled. When correlating accounts between IdP and RP, rely on **stable identifiers not easily recycled** within the trust scope: e.g., an IdP-issued subject identifier or contract-managed object ID. Attributes like email can support display/communication without always serving as the sole unique key.

Specifically evaluate cases of **email changes, account merges, identity provider migrations, and rehires** to avoid attributing one person's data to another.

## 10. Account Lifecycle: Joiner – Mover – Leaver (JML)

The account lifecycle should reflect the **lifecycle of authorized access**, not just creating and deleting users. The JML model is a common structure:

~~~mermaid
flowchart TD
    A["Not yet provisioned identity"] --> B["Joiner<br/>Create account, proof identity<br/>bind MFA and grant initial rights"]
    B --> C["Active<br/>Evaluate sessions, permissions, and factors"]
    C --> D["Mover<br/>Change roles, revoke old rights<br/>grant approved new rights"]
    D --> C
    C --> E["Suspended<br/>Temporarily lock on incident/extended leave"]
    E --> C
    C --> F["Leaver<br/>Lock login, revoke sessions/tokens<br/>deprovision, retain/delete per policy"]
    E --> F
    F --> G["Terminated<br/>Verify remaining permissions and data"]
~~~

Organizations may add states like **pre-hire, probation, contractor, inactive, compromised, alumni** or regulatory data-retention workflows. What matters is each state has an **owner, trigger condition, and security actions**.

### Four Objects to Examine in Every JML Event

1. **Accounts:** still existing/enabled at the IdP and all RPs?
2. **Permissions:** are groups, roles, resources, and elevated privileges accurate?
3. **Authenticators:** which passwords, passkeys, security keys, OTP apps, devices, and backups remain bound to the user?
4. **Sessions/tokens:** are SSO sessions, RP sessions, refresh tokens, personal access tokens, API keys, and remembered devices still valid?

Changing only one of the four can leave unintended access open.

## 11. Joiner: Establishing Identity and Introducing MFA at the Right Time

**Joiner** is when someone first needs organizational access, such as a new hire, contractor, or partner user. The goal is not merely "creating a username," but **issuing the right identity, initial role, and an authentication method not hijacked at first login**.

### Recommended Workflow

1. **Identify source of truth:** approved hiring/contract event, effective date, manager, user type.
2. **Proof identity matched to risk:** verify details and confirmed contact channels, especially before granting sensitive access.
3. **Create stable identifier:** avoid duplicate usernames or auto-linking on unverified emails.
4. **Grant least privilege:** per job title/duties and effective date; elevated rights need separate approval.
5. **Set activation channel:** send time-limited invites or onboarding tokens over secure channels; never send shared passwords via mass email.
6. **Enroll initial authenticator:** prioritize phishing-resistant options per risk; verify the right person receives the device/key.
7. **Enroll backup method:** where allowed by policy, provide an independent option and protected recovery workflow.
8. **Enforce access policy:** only allow access to sensitive apps after MFA enrollment requirements are satisfied.
9. **Verify at RP:** confirm account and app permissions were properly created, not just seeing IdP login succeed.
10. **Record evidence:** who approved, grant timestamp, authenticator type, completion status, and anomalies; never log recovery secrets.

### Why Is Bootstrapping Sensitive?

At first setup, the user **has no previously verified authenticator**. If an attacker intercepts an invite email or calls support posing as a new hire, they can enroll their own device and effectively become the account owner.

Hence initial MFA enrollment needs suitable **identity verification and delivery channels**. For privileged accounts, physical handoff of security keys or tightly managed provisioning may be needed. Never mistake an emailed registration link for strong identity proof.

### Example

Employee A starts in customer support. The source system requests an account for A, IAM assigns the support group, and the IdP requires enrolling a suitable authenticator. When A enters the ticketing system via SSO, the app checks whether the user has support permissions.

If A passes MFA yet **has not been assigned to the support group**, the app must deny ticket-handling access. That is **correct security behavior**, not an MFA bug.

## 12. Mover: Permissions Must Change with Roles, Not Only Accumulate

**Mover** happens when staff switch departments, get promoted, change projects, or move from full-time employee to contractor.

A common risk is **permission accumulation**: systems grant new permissions while forgetting to revoke old ones. MFA keeps working fine, SSO succeeds, yet access permissions exceed actual needs.

### Required Steps

- Identify source role, target role, and effective change date.
- Confirm who approves new permissions, especially admin groups or sensitive resources.
- **Revoke unneeded permissions** before or alongside granting new ones per policy.
- Update groups/attributes at the IdP and profiles across each application.
- Re-evaluate MFA requirements: a new role viewing sensitive data may require stronger methods or step-up.
- Evaluate open sessions/tokens under old permissions: if apps cache permissions in sessions, refresh or revoke sessions appropriately.
- Verify successful sync at each RP, not merely seeing a "group changed" event centrally.
- Schedule post-transfer reviews to catch lingering permissions.

### Example of Privilege Accumulation

Employee B transfers from accounting to systems operations.

| State | Accounting Rights | Operations Rights | MFA Requirement |
|---|---|---|---|
| Before transfer | Yes, per accounting duties | No | MFA per accounting policy |
| Right after transfer, handled poorly | **Still present** | Yes | MFA still cannot fix excess permissions |
| After proper workflow completion | Revoked barring approved exceptions | Proper role granted | Method strong enough for ops rights, step-up as needed |

**MFA is not an automatic permission filter.** Someone holding a valid password and security key can still misuse or accidentally access unneeded data if IAM grants overly broad rights.

## 13. Leaver: Disabling Login Does Not Guarantee All Access Is Revoked

**Leaver** occurs when an employee departs, a contract ends, a partner terminates, or an identity ceases to be eligible.

Dangerous mistake: only **disabling at the IdP**, confirming they cannot start new SSO logins, and concluding every app is safe. Some RPs retain independent sessions, refresh tokens, API keys, local passwords, or offline caches; these assets can continue functioning until expiration or explicit revocation where supported.

### Risk-Ordered Handling Sequence

1. Receive termination event from authoritative source; confirm **effective cutoff time**.
2. Lock/disable the central identity, blocking new authentications.
3. Revoke active IdP sessions and tokens per platform capability.
4. Trigger deprovisioning across RPs (SCIM, admin APIs, or verified manual steps).
5. Revoke RP sessions, refresh tokens, personal access tokens, API keys, app passwords, and local accounts where present.
6. Revoke group rights, guest access, temporary privileges, device bindings, and registered authenticators.
7. Handle assets and data: transfer ownership, retain records per policy, avoid deleting legally required records merely to "clean up accounts."
8. Confirm actual state on critical apps; document exceptions and owners.
9. Monitor anomalies post-lockout; verify logins/tokens fail using authorized test methods.

### SSO Logout Is Not a "Delete All Sessions" Button

Multiple sessions can coexist simultaneously:

- **IdP session:** lets the IdP recognize the user on subsequent visits.
- **RP session:** issued by an app after validating an SSO result.
- **Access token:** used to call resources/APIs within its scope and lifetime.
- **Refresh token:** can obtain new access tokens if unrevoked and conditions permit.
- **Offline apps/devices:** may retain cached data or offline access.

"Global logout" capability varies by protocol and RP support. Mechanisms like front-channel/back-channel logout, token revocation, session management, and continuous access evaluation can cut latency, yet **not every app implements them fully by default**.

**Completion criteria for Leaver must be that access is actually blocked per policy across relevant systems**, not merely a "User disabled" status in the IdP console.

## 14. Lifecycle of the MFA Factor Itself

Accounts follow the JML lifecycle; **each authenticator bound to an account also has its own lifecycle**:

~~~mermaid
flowchart LR
    A["Verify registrant"] --> B["Enroll / Bind<br/>Attach authenticator"]
    B --> C["Active<br/>Used in authentication"]
    C --> D["Replace / Rotate<br/>Swap phone, key, passkey"]
    D --> C
    C --> E["Suspend / Revoke<br/>Lost, suspected leak, offboarding"]
    E --> F["Retired<br/>No longer accepted"]
    C --> G["Recovery<br/>Approved workflow"]
    G --> B
~~~

Events requiring protection:

| Event | Primary Risk | Controls to Consider |
|---|---|---|
| First factor enrollment | Impostor poses as rightful account recipient | Identity proofing, trusted bootstrap channel |
| Adding new factor | Session hijacker adds their own device | Re-authentication/step-up, independent alert, audit log |
| Changing phone number | SIM swap or number takeover | Do not treat phone number as sole identity proof |
| Losing key/phone | Legitimate user locked out; attacker fakes support request | Multi-step recovery, restricted support privileges |
| Changing device | Old factor stays active and usable | Revoke old per policy; verify new device |
| Offboarding | Tokens/keys/passkeys remain bound to account | Revoke authenticators and account access |
| Suspected account compromise | Attacker may have added a new factor | Inventory factors, revoke, reset sessions, investigate |

### Why Is Recovery the "Second Login Path"?

If a user needs a phishing-resistant security key to sign in, yet support can **disable MFA after one phone call and a few easily found facts**, attackers will attack support rather than the security key.

A sound recovery workflow usually considers:

- Verifying the requester **without relying solely on easily known data** like date of birth, employee ID, or email.
- Using pre-registered backup factors, single-use recovery codes, or verification with appropriate approvers.
- Logging requester, handler, verification method, and timestamp.
- Alerting via **pre-verified contact channels**, especially when adding/replacing authenticators.
- Bounding lifetime/privileges of temporary access; never permanently downgrading accounts to password-only.
- For high privileges, requiring **dual approval** and stronger verification.
- Revoking old factors when lost or suspected compromised and reviewing all active sessions.

Recoverability is a real operational need, not something to eliminate in the name of security. Good design lets rightful users regain access with **controls proportional to risk**, rather than opening a weaker default bypass.

## 15. Step-Up MFA and Risks of Existing SSO Sessions

Not every action needs the exact same authentication level. For example, an employee signs into a general portal via SSO, then opens a screen to **change payout bank details** or **grant admin rights**. The app should consider **re-authenticating close to the sensitive action**.

That is the idea behind **step-up authentication**:

1. RP detects a high-risk action.
2. RP demands sufficiently strong or fresh authentication proof per policy.
3. IdP performs re-authentication/MFA if supported by capabilities and federation agreements.
4. RP verifies outcome, timestamp, and context before permitting the action.
5. RP logs the decision without writing OTPs, biometrics, or authenticator secrets to logs.

### Signals Used in Federated Systems

In OpenID Connect, relevant concepts include:

- **`auth_time`:** timestamp when the user authenticated at the identity provider.
- **`acr`:** *authentication context class* info when supported by the IdP and agreed between parties.
- **`amr`:** authentication methods used, when provided.
- **`max_age`:** parameter capable of limiting the age of the authentication event.
- **`prompt`:** parameter affecting interactive behavior, where `login` requests re-authentication in standard context.

These signals **are not sufficient proof** if read without verifying **issuer, audience, signature, expiration, protocol context, and value conventions**. For instance, seeing an `amr` claim saying `"mfa"` does not prove the session satisfies the application's phishing-resistance mandate; explicit policy and trust rules are required.

### Re-Authentication Differs from Merely Showing a Password Prompt

An app simply re-prompting for a password before deleting a resource can help, yet does not inherently satisfy fresh MFA rules. Conversely, an RP might rely on evidence of a sufficiently recent strong auth session at the IdP without another prompt, if policy and protocol allow.

**Decisions must rely on risk and verified assurance**, not the number of popups shown to the user.

## 16. Three Session/Token Layers That Must Be Managed Across the Lifecycle

Imagine a user holds:

- An IdP session lasting per policy.
- Sessions in Apps A and B with separate lifetimes.
- A personal API token created inside App B.

If the account is locked at the IdP, new SSO access attempts may be denied. Yet **Apps A/B or APIs may continue accepting current sessions/tokens** absent corresponding revocation mechanisms.

| State Type | Where Managed | Questions on Role Change / Offboarding |
|---|---|---|
| IdP session | Identity Provider | Is it terminated or forced to re-authenticate? |
| RP/application session | Each application | Is it invalidated or does it linger until timeout? |
| Access token | Authorization server / resource server | How long is it valid; is it revoked/re-evaluated? |
| Refresh token | Token issuer / application | Are revocation, rotation, and replay detection active? |
| Personal/API token | Issuing app or platform | Are they revoked when user is disabled or role changes? |
| Device trust / remembered MFA | IdP and/or app | Is "trusted device" cleared on incidents/leavers? |
| Offline/local data | Apps and devices | Can already-downloaded data still be used? |

Disabling an account **cannot retroactively erase data the user already lawfully copied**. Thus access lifecycle also ties into DLP, device management, encryption, and data classification—not just MFA/SSO.

## 17. Designing Policies by Risk Level

A sensible rollout policy evaluates **who**, **which resource**, **which action**, **session context**, and **available MFA methods**.

| Group / Activity | Suggested Auth Policy | IAM and Lifecycle Controls |
|---|---|---|
| General users accessing work apps | Org-policy MFA; prefer phishing-resistant where possible | Least privilege and role-based reviews |
| Staff handling sensitive data | Stronger MFA and risk-context checks | Approved permission groups, access audits |
| Administrators / PAM | Phishing-resistant MFA; re-auth/step-up for high-risk actions | Time-bound elevated rights, approvals, session monitoring |
| Guest/partner accounts | MFA matching federated trust and verification capability | Sponsor, expiration date, review, and deprovisioning |
| Support staff resetting MFA | Strong MFA for support staff and requester verification | Separation of duties, audit logs, restricted reset rights |
| Emergency (break-glass) accounts | Tightly governed backup tested periodically | Clear ownership, alerts on every use, time-limited exceptions |
| Service/workload accounts | Do not force interactive human-style MFA if unsuitable | Workload identity, short-lived certs/keys, least privilege, rotation |

This is an **illustrative matrix**; each organization must define its own risk levels, legal mandates, and deployment capabilities. There is no universal rule that every app and every person needs the same timeout minutes.

### Machine and API Accounts Should Not Be "Forgotten" Just Because They Lack an MFA Popup

An automated job cannot tap push prompts or touch a security key like a human. For **non-human identities**, the equivalent goal is authenticating workloads and limiting privileges via suitable mechanisms: runtime-bound identities, protected keys/certificates, mTLS where appropriate, short-lived tokens, least privilege, rotation, and usage monitoring.

**Never** create an "MFA-exempt forever" human user account and share it across services because automation cannot handle interactive prompts. That kind of exception easily becomes a bypass path.

## 18. Bypass Paths That Can Break an MFA + SSO Design

A control model should start from real-world access paths:

| Access Path | Potential Failure | Priority Mitigation |
|---|---|---|
| Primary web SSO | IdP requires password only | Risk-based MFA policy; prioritize phishing resistance |
| App local login | Bypasses IdP and central MFA policy | Disable if unneeded, or protect at equivalent level |
| Legacy protocols | Lack modern MFA support | Deprecate/block or place behind approved control gates |
| Password reset | Self-reset via compromised email | Proper recovery channels, alerts, abuse controls |
| MFA reset / factor change | Helpdesk social-engineered by impostor | Strong requester verification, audits, separation of duties |
| Guest accounts | MFA policy differs from internal users | Check partner trust and owner/expiry |
| API keys/tokens | Continue working after user departs | Inventory, scope/lifetime limits, revocation |
| Hijacked IdP session | User not re-prompted for factors | Session protection, step-up, anomaly detection |
| Long-lived RP session | IdP disabled yet RP still active | Session revocation, timeouts, leaver testing |
| Break-glass accounts | Uncontrolled MFA exceptions | Strictly limited use, independent custody, alerts, and drills |

**The weakest path determines overall defense.** Attackers rarely break FIDO2 keys if an easier recovery or local-login bypass exists.

## 19. Compromised Access Does Not Always Mean Broken Authentication Factors

Distinguish three incident classes:

1. **Credential compromise:** password or authenticator stolen/hijacked.
2. **Session compromise:** attacker holds a valid cookie/token without repeating MFA.
3. **Authorization/lifecycle error:** identity holds overly broad rights or retains access after contract end.

MFA is especially effective in the first group, yet **does not eliminate** the latter two.

### A Typical Scenario

An employee completes MFA at the IdP. Later, browser malware steals an application's session cookie. Even without the password or security key, the attacker can try reusing the cookie if the app accepts it.

The response is not "turn off MFA because it's useless," but adding:

- Endpoint protection, scoping and monitoring session tokens.
- Setting appropriate session lifetimes / re-authentication.
- Step-up for sensitive actions.
- Session/token revocation on incident detection.
- Least privilege and audit logs to bound/assess impact.

With phishing-resistant MFA, credential relay risk drops sharply; yet **post-authentication session state still demands defense**.

## 20. Practice Case 1 — New Hire Can Log In Yet Cannot Enter Application

**Context:** Employee C receives a corporate account and enrolls an authenticator. When accessing the document system via SSO, the IdP reports login success, yet the app says "Access Denied."

### Layered Diagnosis

| Question | If "Yes" | Next Step |
|---|---|---|
| Is the IdP account active? | Central identity exists | Check SSO flow |
| Did MFA succeed? | Authentication passed | Do not reset factors needlessly |
| Is assertion/response valid for RP? | Auth federation works | Check account mapping |
| Does the app have a user record for the right subject? | Provisioned/linked | Check business permissions |
| Does the user hold needed groups/roles? | Rights granted | Inspect app policies |
| Have permissions updated at the RP? | Sync complete | Inspect remaining rules/constraints |

**Conclusion:** IdP login success only proves **authentication** was accepted. It does not mean HR/IGA approved permissions, SCIM provisioned successfully, or the app must allow every action.

### Remediation

- Correlate identity by stable identifier, never loosely by email.
- Check permission grants from the IAM source and sync status.
- Grant only approved groups/roles; never slap on admin rights as a "quick fix."
- Re-verify permissions at the RP and record an audit trail.

## 21. Practice Case 2 — Departed Employee Can Still Open Application

**Context:** Employee D's IdP account is disabled at 17:00. At 17:10, an already-open browser tab continues loading app content.

### Possible Causes

- The app has an unexpired **local session cookie**.
- The RP does not support logout/revocation when the IdP disables accounts.
- Permissions remain valid in caches or inside an access token.
- The RP account was not deprovisioned; sync is delayed or failed.
- Local accounts or API tokens independent of SSO exist.

### Assessment and Handling

1. Confirm D's revocation request and effective time.
2. Verify the IdP blocks new authentications.
3. Inspect provisioning/SCIM status at the RP.
4. Check revocation support for **RP sessions and tokens**; if unsupported, document risk and shorten session lifetimes.
5. Inventory related API keys, app passwords, guest shares, and local rights.
6. Use an authorized test account/method to confirm both **new logins and old sessions** are handled per policy.
7. Record latencies and exceptions to refine design.

Never rely solely on a screenshot showing "Disabled" in the IdP as proof for the entire Leaver process.

## 22. Practice Case 3 — Lost MFA Phone and Account Takeover Risk

**Context:** User E loses the phone containing their OTP app. E calls support asking to remove the old factor and enroll a new phone.

Two outcomes must be assured **simultaneously**:

- The real E has a workable way to regain access.
- An impostor posing as E cannot use support to swap in their own device.

### Handling Design

1. Log the request through a controlled support channel.
2. Verify identity per risk-matched workflow; never rely solely on a few easily known facts.
3. Check pre-issued backup factors or recovery codes if present.
4. Restrict who can approve resets and record audits.
5. Revoke the lost or suspected-compromised authenticator per procedure.
6. Allow enrolling a new authenticator via a protected flow, not an open-ended link.
7. Revoke/review active sessions if compromise is suspected.
8. Send an independent alert on the factor change event.
9. For privileged accounts, elevate verification conditions or require dual approval.

**Takeaway:** MFA security lies not just in tapping "Approve" or entering an OTP, but in **how factors are bound, replaced, and revoked**.

## 23. Practice Case 4 — Role Change: SSO and MFA Are Green, Yet Permissions Are Wrong

**Context:** User F transfers from finance to an engineering project. The IdP still requires a security key, and logins succeed. Yet F can still access old finance reports.

### Analysis

- **MFA:** no failure; user controls a valid authenticator.
- **SSO:** works properly; app recognizes F.
- **IAM:** Mover lifecycle permission-governance failure.
- **RP:** may cache permissions in sessions or retain unrevoked local groups.

### Required Action

Revoke unneeded finance rights, update groups and roles across all apps, inspect affected sessions/tokens, record evidence, and run an access review. As F gains new engineering rights, evaluate **stronger MFA/step-up** if that scope is sensitive.

The crux is that **right person with wrong permissions is still a security incident**.

## 24. Guest Accounts, Partners, and External Users

For guests/partners, organizations may trust external IdPs rather than enrolling every authenticator directly. When doing so, answer:

- Who is the guest's **sponsor/owner** and who attests continued access is needed?
- Does the external IdP enforce MFA comparable to internal policy?
- Does the app distinguish user types, issuers, and trust sources?
- Will the partner notify when that individual departs?
- Do shared rights and guest accounts have **expiration dates**, reviews, or revocation mechanisms?
- If the partner changes IdPs, signing keys, or subject identifiers, how does account linking respond?
- Is there an emergency way to revoke guest rights without waiting on the external system?

Never assume an "authenticated" assertion from a partner means they used the same MFA method or identity proofing rigor. Trust expectations must be **defined in federation agreements/policies** and verified accordingly.

## 25. Managing Exceptions and Emergency Accounts

Centralized SSO/MFA can become a **major single point of dependency**. If the IdP goes down, organizations need a way to recover administrative control without creating a broad bypass for everyone.

Controls to consider:

- Only a very small number of emergency accounts with **clear purpose and owners**.
- Authentication methods and credentials independently protected per threat model.
- Usage restricted to emergencies; every login monitored and alerted.
- Never allow emergency accounts to become everyday work accounts.
- Run controlled drills to confirm recovery actually works.
- Review/rotate credentials and inspect usage events after each drill or incident.
- Exceptions to MFA or access conditions must carry **justification, approval, expiration, and reporting**.

There is no rigid rule that **every** emergency account must omit MFA; decisions depend on architecture, key custody, and availability when the IdP or primary auth fails. What matters is **avoiding circular dependencies** and preventing uncontrolled shortcuts.

## 26. Metrics to Verify Whether MFA, IAM, SSO, and JML Actually Work

Useful metrics measure **residual risk**, not just how many times users clicked MFA prompts.

| Metric | Interpretation | Risk of Looking at Numbers Alone |
|---|---|---|
| **Share of users with valid MFA** | Eligible accounts with policy-compliant factors / total eligible accounts | Misses exempted accounts, local logins, or weak factors |
| **Share of protected access paths** | Protected critical login paths / all inventoried paths | Denominator is wrong if APIs/legacy logins go uninventoried |
| **Share of phishing-resistant methods** | In-scope accounts using required method / total in-scope | Does not prove every login actually used that method |
| **MFA enrollment completion** | New hires finishing safe bootstrap within target SLA | Does not prove the registrant was the right person |
| **MFA reset rate & suspicious resets** | Replacement/recovery requests, denial rates, and anomalies | Do not assume high resets always equal fraud |
| **Leaver deprovision latency** | Time from effective event to access blocked across systems | IdP disable timestamp does not measure RP sessions |
| **Mover excess entitlement** | Unneeded permissions lingering post-transfer | Hard to measure without clear owners and role baselines |
| **Orphaned accounts** | App accounts lacking an active owning identity | Avoid miscounting legitimate service accounts |
| **Privileged session assurance** | High-privilege accesses meeting method and freshness policy | Enrollment alone is insufficient |
| **Recovery exception aging** | Duration of temporary/bypass grants | Prolonged bypasses undermine controls |

### Designing Meaningful Dashboards

- Separate **internal staff, guests/partners, privileged accounts, and non-human identities**.
- Document denominators for each metric and scope shifts over time.
- Include **apps not yet integrated with SSO/SCIM**; never omit them just because they are hard to measure.
- Track session/token termination latency upon account revocation.
- Distinguish **MFA enrolled** from **MFA actually enforced** on events.
- Protect audit logs: record only needed fields—timestamp, event code, subject, app, outcome, and reason; **never log OTPs, private keys, recovery codes, or raw biometrics**.

Dashboard SLA thresholds must be set by the organization per risk tolerance. Do not treat a single universal number as the benchmark for every industry.

## 27. How to Evaluate an IAM + SSO + MFA Design Before Rollout

### Decision Flowchart

~~~mermaid
flowchart TD
    A["User wants to access a resource"] --> B{"Is account still eligible?"}
    B -- No --> X["Deny + audit"]
    B -- Yes --> C{"Has permission for resource/action?"}
    C -- No --> X
    C -- Yes --> D{"Does access path pass through unified policy?"}
    D -- No --> E["Block or enforce equivalent bypass protection"]
    D -- Yes --> F{"Are MFA assurance and session freshness sufficient?"}
    F -- No --> G["Require MFA/step-up per policy"]
    G --> H{"Succeeded?"}
    H -- No --> X
    H -- Yes --> I["Establish/continue valid RP session"]
    F -- Yes --> I
    I --> J["Monitor permissions, sessions, JML events"]
    J --> K{"Permission/status change or incident?"}
    K -- Yes --> L["Revoke/re-decide rights, factors, sessions/tokens"]
    K -- No --> M["Continue within allowed lifetime/conditions"]
~~~

The diagram is a **policy model**, not a mandatory technical execution order for every system. Some permission checks occur after the RP validates an assertion; some conditions are enforced directly at the IdP, gateway, or authorization server. What matters is each decision has a **data source, accountable component, and validity check**.

### Pre-Approval Checklist

| Verification Question | Desired Evidence |
|---|---|
| Is there an inventory of all identity types and apps? | Identity/application inventory with assigned owners |
| Is there a source of truth for JML events? | HR/contract feeds, effective timestamps, and accountability |
| Do all human access paths enforce MFA per policy? | Login path docs; tests of local/legacy/guest paths |
| Are phishing-resistant methods enforced for high-risk groups? | Policy, enforcement logs, and tracked exceptions |
| Do IdP and RP properly verify trust? | Protocol and checks for issuer, audience, signature, session |
| Do app permissions have owners and reviews? | Group/role approval records, access reviews |
| Does provisioning/deprovisioning work? | Tested create, update, and disable flows on RPs |
| Are sessions/tokens handled on leaver/compromise? | Tested revocation of stale sessions and API tokens where supported |
| Are MFA enrollment/replacement/resets protected? | Runbooks, logs, alerts, and helpdesk permissions |
| Are break-glass accounts controlled and drilled? | Owners, usage conditions, alerts, test evidence |
| Is log data protected? | No OTPs/secrets/biometrics stored; retention and RBAC |
| Is there an IdP outage plan? | Dependency analysis, recovery, and minimum operations plan |

## 28. Phased Rollout Roadmap

In organizations with many legacy apps, migrating everything to centralized IAM–SSO–MFA in one day is rare. A typical roadmap:

### Phase 1 — Inventory and Classification

Inventory identities, apps, owners, login methods, account types (human/guest/machine), elevated rights, and sensitive data. Flag **MFA/SSO bypass paths**, standalone sessions/tokens, and account revocation methods.

### Phase 2 — Identity and Role Design

Establish authoritative data sources for Joiner/Mover/Leaver, stable-identifier principles, least-privilege policies, and approvers. Do not deploy technology before knowing who authorizes access.

### Phase 3 — Standardize Authentication and Recovery

Select MFA methods per group, prioritizing phishing resistance for high privileges; design enrollment, recovery, factor replacement, and exceptions. Test support workflows with safe social-engineering tabletop/drill scenarios.

### Phase 4 — Integrate SSO and Provisioning

Connect apps via suitable protocols; validate tokens/assertions, account linking, role mapping, SCIM, or deprovisioning flows. Test **new logins, role changes, and offboarding**.

### Phase 5 — Cover Sessions and Side Paths

Evaluate local logins, API keys, legacy protocols, guest invites, remembered devices, logout, and session revocation. Shut down non-compliant paths or add time-bound compensating controls.

### Phase 6 — Monitor and Improve

Track MFA enforcement rates, phishing-resistant adoption, deprovisioning latency, orphaned accounts, suspicious recovery events, and post-transfer privilege accumulation. Every review cycle should drive concrete fixes, not just metric reports.

## 29. Practice Scenarios

### Exercise 1 — SSO Exists, MFA Does Not

A company has 12 apps sharing an IdP. Employees use passwords only, logging in once to open all 12 apps.

**Prompt:** Identify what is SSO, what is IAM, whether MFA exists, and what risks arise if the IdP account is compromised. Propose improvements without abandoning SSO.

### Exercise 2 — Valid MFA, Wrong Permissions

An employee signs in with a security key and gets an SSO app session. However, they lack approval for the expense-approval role.

**Prompt:** Must the app permit the expense-approval action? Why does completing MFA not replace authorization?

### Exercise 3 — Departure with Active Session

Someone leaves the company, yet an app tab open from the morning keeps working for some time after the IdP account is locked.

**Prompt:** List at least four object types to inspect beyond IdP status; propose how to measure access-revocation latency and prove revocation took effect.

### Exercise 4 — Replacing MFA Phone

Someone asks support to remove an old authenticator and enroll a new phone, no longer holding the old device.

**Prompt:** Design identity verification, approval, notification, temporary access duration, and audit logging. Why are simple security questions insufficient?

### Exercise 5 — Department Transfer

An employee transfers from HR to engineering, gains engineering groups, yet retains read access to HR records.

**Prompt:** Pinpoint which layer failed; write a Mover checklist to revoke old permissions, update sessions, and review effectiveness.

### Exercise 6 — Partner Accounts

A partner logs in through the partner's own IdP with MFA, yet their contract with your company is ending soon.

**Prompt:** Who is responsible for determining ongoing eligibility? Why can you not rely solely on the partner disabling the account? How should expiration dates and audits be enforced?

### Exercise 7 — Step-Up Policy

A user signs in via SSO in the morning. Late afternoon, they request changing the bank account receiving payouts.

**Prompt:** Design the decision on whether re-authentication is required. Distinguish an active session from fresh/sufficiently strong MFA proof for a sensitive action.

### Exercise 8 — Legacy Bypass Path

All users have MFA enrolled at the IdP, yet one app still lets users sign in via local password accounts.

**Prompt:** Does "100% of users have MFA" prove security? Propose how to inventory, prioritize blocking, and measure enforcement coverage.

### Exercise 9 — Non-Human Identity

An automated job needs to call an API multiple times daily without human interaction.

**Prompt:** Why is "exempting MFA and sharing an admin account with a long-lived password" a poor choice? Propose controls for workload identity, permissions, and credential lifecycles.

### Exercise 10 — IdP Outage Incident

The IdP is briefly unavailable, yet the organization must retain incident-response access on critical infrastructure.

**Prompt:** Design controlled emergency account/access concepts, ownership, alerts, usage limits, and drills. Explain why an "MFA bypass for all staff" is unacceptable.

## 30. Self-Check Questions

1. Which three questions do MFA, SSO, and IAM answer respectively?
2. Is a user logging into SSO with a password alone protected by MFA?
3. Are password + PIN considered two independent factors?
4. Why does geographic location not automatically become an authentication factor?
5. What is the difference between authentication and authorization?
6. How does an IdP differ from an RP/SP?
7. How do SSO and SCIM solve two different flows?
8. Why does JIT provisioning not guarantee accounts are revoked at leaver time?
9. Besides accounts, which objects does the Joiner – Mover – Leaver lifecycle affect?
10. Why is email not always a good identifier key for correlating users?
11. How do MFA enrollment and MFA recovery relate to identity proofing?
12. Why can an application session remain active after the IdP locks an account?
13. When someone switches roles, do enrolled MFA factors automatically revoke old permissions?
14. What is the purpose of step-up authentication on high-risk transactions?
15. Why must `auth_time` and `acr` not be interpreted without checking trust configuration?
16. Does a passkey always carry the same MFA assurance level by default?
17. Why must a departed employee's API keys be inspected in the Leaver workflow?
18. How do MFA enrollment rates differ from actual MFA enforcement rates?
19. Which type of authentication method should privileged admin groups prioritize?
20. Which controls should emergency accounts have?
21. Does MFA completely stop stolen session cookie scenarios?
22. Why is testing local login paths important even when SSO exists?

**Guided answers:** (1) authentication assurance, federated login, identity/permission governance; (2) no; (3) no; (4) it is a context signal; (5) verifying the user vs. deciding what they may do; (6) IdP authenticates and issues federation info, RP consumes it and builds sessions; (7) auth federation vs. account provisioning/deprovisioning; (8) creating on login does not mean deleting on departure; (9) permissions, authenticators, sessions/tokens; (10) can change/be recycled; (11) prevents binding factors to an impostor; (12) RP holds its own session; (13) no; (14) elevates auth strength/freshness before sensitive actions; (15) claims must be verified and have agreed semantics; (16) no; (17) can bypass SSO sessions; (18) enrollment does not prove enforcement everywhere; (19) suitable phishing-resistant methods; (20) minimal accounts, owners, monitoring, drills; (21) no; (22) prevent bypasses.

## 31. Misconceptions to Remember Not to Repeat

| Claim | True or False? | Brief Explanation |
|---|---|---|
| "Having SSO means all apps have MFA." | **False** | SSO may use single-factor auth or have side paths bypassing the IdP |
| "Good MFA means users can do anything after signing in." | **False** | Authorization is a separate decision based on permissions and context |
| "Everyone enrolled in MFA means every access flow enforces MFA." | **False** | Must check each login path and session |
| "Password and PIN are two factors." | **False** | Same knowledge category |
| "Locking a user in the IdP instantly kills all tokens and app sessions." | **False in many setups** | RP sessions/tokens can operate independently |
| "SCIM is an SSO login standard." | **False** | SCIM focuses on managing identity resources |
| "Re-binding a factor after losing a phone is just harmless support." | **False** | That flow can be abused for account takeover |
| "When a user switches roles, just add the new groups." | **False** | Unneeded old permissions must be revoked |
| "Phishing-resistant methods also stop all session hijacking." | **False** | Protecting auth does not automatically protect all session tokens |
| "Account lifecycle is just creating users and deleting users." | **False** | Includes permissions, factors, sessions, tokens, data, and audits |
| "IdP is all of IAM." | **Not necessarily** | IAM also spans governance, provisioning, authorization, and lifecycle |
| "Protect machine accounts like human accounts with push MFA." | **Generally unsuitable** | Workloads need non-interactive identities, credentials, and lifecycles |

## 32. Conclusion

MFA, IAM, SSO, and the account lifecycle have a **complementary** relationship, not four names for the same function:

- **IAM** manages identities, permissions, and accountability for access decisions.
- **MFA** strengthens authentication proof, lowering the risk of takeover from a single compromised piece of info.
- **SSO** lets applications rely on IdP authentication results to deliver federated sign-in experiences.
- **Account lifecycle** ensures identities, permissions, MFA factors, and sessions/tokens are created, adjusted, and revoked at the right times.

A secure system does not merely reach a "login succeeded" state. It must prove that the **right person**, **authenticated strongly enough**, received the **right permissions**, for the **right duration**, and that **access is revoked promptly when conditions change**.

In general security practice, design around the **complete journey of an identity**: from initial proofing and permission grants, through every login and role transfer, until authenticators, permissions, tokens, and sessions are revoked. That is how MFA achieves its full effect when properly positioned within IAM, SSO, and lifecycle governance.

## Official References

- [NIST SP 800-63-4 — Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63.html): overall digital identity assurance, distinguishing IAL, AAL, FAL, and risk-based selection.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authentication factors, assurance levels, authenticator binding/revocation, phishing resistance, and session management.
- [NIST SP 800-63C-4 — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): IdP–RP relationships, assertion-based sessions, federation assurance, and responsibility boundaries.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): method selection, MFA risks, factor replacement/reset, recovery, and bypasses.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): re-authentication, monitoring, error messages, and login workflow protection.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): building federated login sessions; `auth_time`, `acr`, `amr`, `max_age`, and verification rules.
- [IETF RFC 7643 — SCIM Core Schema](https://www.rfc-editor.org/rfc/rfc7643): Users/Groups resource models and attributes for provisioning.
- [IETF RFC 7644 — SCIM Protocol](https://www.rfc-editor.org/rfc/rfc7644): protocol-level exchange, updates, and deactivation of identity resources.
- [Microsoft Learn — What are lifecycle workflows?](https://learn.microsoft.com/en-us/entra/id-governance/what-are-lifecycle-workflows): illustrating the Joiner–Mover–Leaver model in identity governance.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): overview of passkeys and phishing-resistant cryptographic authentication.
