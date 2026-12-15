# Password Reuse: Risks of Reusing Passwords in IAM

## 1. What Is Password Reuse?

**Password reuse** is the practice of using **the same password or an easily predictable variant** to authenticate across multiple accounts, applications, environments, or timeframes. For example, an employee uses the same secret to sign in to corporate email, a source code repository, and an external service account. If one service suffers a credential leak, the other accounts can be attacked even though those systems themselves were never breached.

In **Identity and Access Management (IAM)**, password reuse is an **authentication-factor lifecycle** issue, not just advice to pick a strong password. Risks can begin on **Joiner** day when the first account is created, accumulate as a **Mover** receives additional apps/permissions, and persist after **Leaver** if local passwords, accounts, or service credentials remain unrevoked.

Three behaviors should be distinguished:

- **Reusing the exact same secret:** identical password across two unrelated accounts.
- **Using patterned variants:** appending an app name, incrementing digits, or changing a few characters; once an attacker knows one password, they can predict the rest.
- **Sharing a password among multiple people:** several employees know the password for the same account. This is a *shared credentials* issue; not identical to personal cross-service reuse, yet it likewise destroys individual accountability and per-person revocation.

**Lesson objectives:** identify risk propagation paths caused by reuse, distinguish attack techniques, mitigate via unique passwords, password managers, MFA/phishing-resistant methods, IdP/SSO, SCIM sync, and detect residual access via account reconciliation.

## 2. Why Does One Exposed Password Impact Multiple Accounts?

A password is a **shared secret** between the user and the verifying mechanism. If an attacker obtains a leaked credential pair from source A, they can try signing in at source B using the same credential or close variants. Breaking into system B is unnecessary to exploit this reuse.

~~~mermaid
flowchart TD
    A["User uses same password<br/>for external service and work account"] --> B["One service leaks credentials"]
    B --> C["Attacker holds identifier / password pair"]
    C --> D["Attempts login at IdP or other app"]
    D --> E{"Auth path still accepts it?"}
    E -->|"No"| F["Block, log, and investigate per risk"]
    E -->|"Yes"| G["May hijack session or account"]
    G --> H["Access data per account permissions"]
    H --> I["Blast radius grows if permissions are overly broad"]
~~~

The outcome depends on several factors: whether emails/usernames match, whether the account has MFA or passkeys, whether the IdP monitors anomalous logins, what authorization the resource server enforces, and whether the credential is still active.

**A strong password that is reused still carries risk.** Length and unpredictability reduce the chance of guessing a password from scratch; they do not stop a password leaked elsewhere from being replayed verbatim.

### Example Across Three Systems

| System | Account | Status | Impact When Password Is Reused |
| --- | --- | --- | --- |
| External public forum | Personal account | Credential database leaked | Can become the source of the exposed secret |
| Corporate IdP | Employee account | Grants SSO into many apps | Login attack can affect multiple applications |
| Source repository | Local account | Lacks full IdP/MFA linkage | Can serve as an alternate entry path even if IdP is protected |

Risk grows when permissions are broad or many accounts sit outside IAM governance. Therefore, **secret protection** must be paired with **entitlement governance, account status, and target-system access controls**.

## 3. Distinguishing Password-Related Attack Techniques

| Technique | Conceptual Mechanism | Relation to Password Reuse | Core Controls |
| --- | --- | --- | --- |
| **Credential stuffing** | Replaying many leaked identifier/password pairs across other services | **Directly exploits reuse** across accounts | Unique passwords, phishing-resistant MFA, automation detection |
| **Password spraying** | Trying one or a few common passwords across many accounts | Does not require knowing a specific user's leaked password | Block common passwords, rate limit, detect anomalous logins |
| **Brute-force guessing** | Guessing many secret values against a target account/group | Can exploit weak variants | Attempt limits, long passwords, risk controls |
| **Phishing** | Tricking subjects into entering secrets or authenticating at fake endpoints | Captured password can be tried across many places | Passkeys/WebAuthn, training, login protection |
| **Password database compromise** | Attacker obtains stored password verifiers from a system | Can expose reused passwords if secrets are recovered | Proper password hashing, salts, data controls |
| **Shared-account misuse** | Multiple people use the same account/secret | Not cross-service reuse, yet breaks individual attribution | Individual accounts, authorization, privileged governance |

Do not lump every failed sign-in into "credential stuffing." Attack campaigns and user typos exhibit different signals; **accurate classification guides control selection and avoids mistakenly locking out hordes of legitimate employees**.

## 4. Sources Leading to Password Reuse in Enterprises

1. **Too many local accounts:** a single employee must remember many passwords in apps not yet using SSO.
2. **Manual onboarding workflows:** new accounts receive identical default passwords, or employees reset them to familiar secrets.
3. **Legacy applications:** maintain local logins alongside the IdP despite enterprise SSO deployment.
4. **Privileged accounts:** admin passwords reused across multiple servers, environments, or systems.
5. **Secrets shared in docs/tickets:** secrets copied and used by multiple people.
6. **Periodic rotation habits:** users change a suffix or digit while keeping the base pattern because of frequent forced changes.
7. **Service accounts:** a single password or secret configured across multiple workloads, environments, and services.
8. **Rehire:** old credentials accidentally reactivated, risking inheritance of prior sessions or permissions.

Each root cause needs a tailored fix. For human users, prioritize password managers and passkeys. For workloads, use **dedicated machine identities, secret managers, short-lived credentials, or federation** instead of having bots use employee passwords.

## 5. How Does Password Reuse Differ from a Weak Password?

Both risks may coexist yet must be evaluated separately:

| Scenario | Reuse? | Likely Guessable? | Notes |
| --- | --- | --- | --- |
| One long, random password used on two services | Yes | Not necessarily | If leaked at one place, the other is at risk |
| Common password used on just one service | No | Yes | Vulnerable to guessing or spraying |
| Passwords differing by one char/suffix | Patterned reuse | Possibly | One exposed secret helps predict the others |
| Independent random passwords generated by a manager | No by design | Very hard to guess if long enough | Minimizes cross-service risk spread |
| Passkey unique per RP/origin | Does not use traditional shared secrets | Not applicable in the same sense | Asymmetric key pair bound to origin |

Good design does not force users to invent multiple password "transformation rules." **Every account needs a long, unpredictable, independent secret** if the app still requires passwords; generation and storage can be delegated to a password manager.

## 6. Prevention Principles for Users

### 6.1. One Unique Password per Account

Never use a personal email password for work accounts; never use an IdP password for apps with separate local logins; never use an employee password for admin accounts, CI/CD systems, or external services.

Independence matters far more than memorizing a formula. For example, a pattern like "system name + base password" can still be predicted after one leak, whereas randomly generated passwords unique to each service share no exploitable relationship.

### 6.2. Using a Password Manager

A trustworthy password manager can generate and autofill independent random passwords for each site or account, reducing memorization burden. Required measures:

- Vault protection: strong, unique master password and MFA/appropriate methods where supported.
- Governance for device control, account recovery, and credential sharing per organizational policy.
- Domain-bound autofill matching the **exact domain**, alerting on spoofed websites.
- Policies separating personal and work accounts, defining what data may sync or be shared.
- Plans to revoke vault access when an employee leaves or changes teams.

Password managers **reduce** reuse without guaranteeing absolute immunity: phishing, compromised devices, weak recovery, or improper vault sharing can still cause incidents.

### 6.3. Prioritize Phishing-Resistant Authentication When Supported

**Passkeys/WebAuthn** use public-key cryptography bound to a relying party (RP)/origin, avoiding entering the same shared secret across websites. When properly designed and verified, they provide **phishing-resistant** authentication. Each application must validate appropriate conditions such as RP ID, origin, challenge, signature, and user verification when policy requires.

Where passwords remain mandatory, **MFA** adds an extra layer of protection. However, password plus TOTP or SMS OTP is not inherently phishing-resistant; OTP codes can be proxied in real time. For sensitive or privileged accounts, consider phishing-resistant authenticators per policy.

## 7. How Does Password Policy Help Reduce Reuse?

A sound policy must reduce incentives to rely on predictable patterns while protecting actual sign-ins.

| Design Rule | Purpose | Implementation Note |
| --- | --- | --- |
| **Prioritize length and passphrase support** | Increase unpredictability | Support long strings properly; avoid forcing users into complex transformations |
| **Avoid unnecessary mechanical composition rules** | Prevent predictable templates | Policies must match organizational mandates and applicable standards |
| **Allow paste and password managers** | Encourage unique random passwords | Do not unreasonably block autofill or paste |
| **Block common or compromised passwords** | Reduce use of secrets already in attack sets | Use privacy-preserving checks; never casually send plaintext |
| **Avoid unmotivated periodic rotation without risk triggers** | Stop users from merely incrementing trailing digits | Change immediately upon compromise signals or real security requirements |
| **Throttle password guessing** | Curb brute-force and spraying | Rate limits, bot detection, and account-lockout abuse protection |
| **Support MFA/phishing-resistant methods** | Limit impact when passwords leak | Does not replace revoking accounts, tokens, and permissions |
| **Secure account recovery** | Prevent attackers from changing passwords via weak flows | Require identity proofing and auditing as needed |

**You cannot definitively confirm whether two passwords at two different providers match simply by inspecting hashes.** Each service may use different salts, algorithms, parameters, and storage models. IAM must never collect plaintext from multiple systems just to "check for reuse"; the safer path is reducing password usage and checking known-compromised secrets via privacy-preserving workflows.

## 8. Storing and Verifying Passwords in Target Systems

If an application must use local passwords, storage security remains a vital defense layer. Every password must be verified through **dedicated password hashing** such as Argon2id (where suitable), scrypt, bcrypt, or PBKDF2 with parameters selected and updated per environment standards/policies.

Core points:

- **Unique, random salt** per record per the algorithm used; curbs precomputed lookup tables and identical hashes.
- **Appropriate computational cost**, with performance testing and parameter upgrade plans over time.
- **Never store plaintext**, and do not treat reversible encryption as a substitute for dedicated hashing without special design requirements.
- **Never log passwords in logs, URLs, analytics, tickets, or traces**.
- Evaluate a **pepper** managed separately from the hash store where fitting the security design, without treating pepper as a replacement for unique salts and proper hashing.
- Authenticate over encrypted transport with anti-brute-force controls and anomalous access monitoring.

Strong salts and hashes **do not prevent password reuse across systems**, yet they reduce the chance that a verifier database breach turns into plaintext passwords usable elsewhere. If plaintext was already exposed via phishing, malware, or logs, system hashing cannot undo that leak.

## 9. Checking Breached Passwords and Privacy Boundaries

When users create or change passwords, the system can check whether the value appears in a **known-breached or very common password set**. The goal is rejecting secrets likely already known to attackers.

Operational principles:

1. Check via **organization-approved mechanisms**; never send plaintext to untrusted external services.
2. Use local datasets, privacy-preserving lookup protocols, or suitable exposure-minimizing approaches.
3. Never log plaintext or results capable of reconstructing user passwords.
4. "Not found in breach set" **does not prove** the password was never used on another system.
5. When a password is found in a breach set, require choosing a **new, independent password**, and evaluate protecting the account and existing sessions per risk.

Breach datasets can be incomplete, lag behind leaks, and cannot observe every password across the Internet. Thus, this is **one defensive signal**, not an absolute detector of reuse.

## 10. IdP and SSO: Fewer Passwords, Not Zero Risk

An **IdP (Identity Provider)** centralizes authentication; **Single Sign-On (SSO)** lets multiple apps trust authentication outcomes provided by the IdP via protocols like OIDC or SAML when properly deployed. When users do not set local passwords per app, reuse opportunities and secret sprawl decline.

However:

- **The IdP password becomes a critical credential** because it unlocks many applications. If exposed, the blast radius can be wide.
- Applications may still retain independent **local/fallback logins**; those paths must be inventoried and secured.
- SSO **does not automatically eliminate** PATs, API keys, SSH keys, or application-specific sessions.
- Even a strong IdP password requires controls against session hijacking, MFA bypass, phishing, and weak recovery.
- Applications must accept assertions/tokens only from trusted issuers, verifying signatures, audience, expiration, and context per protocol.

### Role of SCIM

**SCIM (System for Cross-domain Identity Management)** synchronizes users and groups to supported apps, reducing manual local account creation. However, **SCIM does not automatically manage all local passwords, tokens, or sessions**. During deprovisioning, verify target app accounts and separate authentication paths, not merely a successful SCIM response.

~~~mermaid
flowchart LR
    HR["HRIS / Authoritative Source"] --> IAM["IAM: Lifecycle, Policy & Approvals"]
    IAM --> IDP["IdP: Authentication, MFA / Passkeys"]
    IDP -->|"SSO"| A["Application A"]
    IDP -->|"SSO"| B["Application B"]
    IDP -->|"SCIM / API where supported"| P["Account / Group Provisioning"]
    P --> A
    P --> B
    IAM --> C["Application C with local accounts"]
    C --> R["Reconcile local passwords / PATs / permissions"]
    A --> R
    B --> R
~~~

## 11. RBAC/ABAC and Post-Compromise Impact

Password reuse pertains directly to **authentication**, yet damage severity depends heavily on **authorization**. If a compromised account holds admin roles or broad data access, an incident can be far more severe than for an account reading low-sensitivity info.

**RBAC (Role-Based Access Control)** grants permissions by role; **ABAC (Attribute-Based Access Control)** uses subject, resource, and context attributes. Both must be enforced on backend/APIs to constrain actions after sign-in.

For instance, an employee in organization A does not inherently have permission to read all documents in A. Even if an attacker authenticates with a valid password, the API must still check roles, resource scope, data classification, and policy conditions. **Successful login does not equal permission to access all resources.**

Defense-in-depth principles:

- Apply **least privilege** for initial role/entitlement grants.
- Separate standard accounts from privileged accounts where policy requires.
- For sensitive actions, require **step-up** or phishing-resistant authentication.
- Minimize uncontrolled direct grants/ACLs and review inherited permissions.
- Context/risk checks can help, though location or device signals should never be the sole decision basis.
- If credential compromise is confirmed, do not merely change the password: inspect sessions/tokens and actions already taken.

## 12. Password Reuse in the Joiner Lifecycle

When a new user joins, the **Joiner** workflow typically covers identity proofing, account creation, and initial permissions. This is the right moment to **prevent reuse from the start**.

Sample workflow:

1. HRIS or authoritative source confirms the person, employment type, organization, start date, and end date.
2. IAM links person/worker/identity via a trusted ID, avoiding duplicates or mis-correlated accounts.
3. Create the IdP account per policy; prioritize passkeys/phishing-resistant methods where suitable.
4. If a password is needed, require an **independent secret** of proper length; never distribute shared passwords across multiple hires.
5. Set up password manager, MFA, and secure recovery channels before granting sensitive permissions.
6. Use SSO/SCIM to minimize local accounts, while checking apps that lack support.
7. Reconcile effective permissions per RBAC/ABAC and verify no unmanaged side accounts or default passwords exist.

### Initial Password Issues

Never send the same bootstrap password to cohorts of employees or store temporary passwords in shared tickets. A proper bootstrap flow can use a single-use, short-lived activation link over a protected channel with suitable identity verification. Afterward, ongoing login must bind to the subject's own credential.

When someone returns as a **rehire**, never reactivate old passwords/sessions without verifying identity and valid current permissions.

## 13. Password Reuse in the Mover Lifecycle

**Mover** is the stage of changing roles, departments, projects, organizations, or responsibility scopes. Users may receive additional applications and special privileges; if every new account reuses the same secret, the risk propagation surface grows.

For example, an engineer moves from app development to production operations:

| Change | Reuse Risk | Required Control |
| --- | --- | --- |
| Granting privileged account | Reusing standard password for admin | Separate account/credential and phishing-resistant MFA per policy |
| Adding legacy system | User sets a familiar password | Password manager, independent password rules, account reconciliation |
| Switching organization/tenant | Old credential still opens old resources | Revoke old permissions, check accounts/sessions and local logins |
| Transferring bot responsibility | Using personal secrets to run bots | Ownership transfer, workload identity, and managed secrets |

**Granting new permissions without revoking old ones** causes *privilege accumulation*. Changing a password—even to a distinct value—does not replace revoking obsolete roles, groups, entitlements, and ACLs.

## 14. Password Reuse in the Leaver Lifecycle

When an employee or contractor leaves the organization, IAM must revoke **all access paths tied to the terminated relationship**, not merely lock one password at the IdP.

Items to verify:

1. **IdP account** and new sign-in capability.
2. **Local accounts** in SaaS/on-premise apps not synced with the IdP.
3. **Shared passwords** the departing user knew: rotate them or eliminate shared usage.
4. **Sessions, refresh tokens, access tokens, and PATs** that can remain active after password changes.
5. **Secret managers, API keys, SSH keys, and workload credentials** the person could read or copy.
6. **Entitlements, groups, roles, and ACLs** granted across multiple paths, including old project access.
7. **Permissions of other relationships** if the person still holds a valid contract with another organization.

**Changing a password does not automatically end issued sessions/tokens.** Depending on the app, revoke grants, terminate sessions, check resource servers, and read back permission states. **SCIM inactive** likewise does not prove an app's independent PAT was invalidated.

If a password was shared among multiple employees, a Leaver event is a critical trigger to **retire the shared account or rotate the secret**; changing only the departing user's personal account password does not erase their knowledge of the shared secret.

## 15. Service Accounts, Workloads, and Shared Passwords

In automation, password reuse can occur when multiple servers, applications, or pipelines share one secret. This creates risk because compromising one workload can expose credentials to many other resources.

| Pattern | Risk | Improvement |
| --- | --- | --- |
| Same password for multiple service accounts | One leak impacts many services | Unique secrets per workload and environment |
| Shared admin password across servers | Easy privilege lateral spread | Separate admin identities/credentials, privileged governance |
| Personal PAT stored in pipeline | Bot depends on employee account | Workload identity, least privilege, expiry, and clear owner |
| Secrets hardcoded in source code | Easily copied or leaked into artifacts/logs | Secret manager and secure provisioning |
| Long-lived credentials not rotated on owner change | Former owner may retain copies | Transfer owner, assess leak risk, rotate/revoke |
| Retired workload with active secret | Residual access | Revoke unused identities and credentials |

Whenever possible, prefer **workload federation, short-lived tokens, or managed keys** over long-lived passwords. If passwords remain unavoidable, issue them uniquely, protect them in a secret vault, scope permissions narrowly, manage expiration, and audit usage.

**Never automatically shut down a valid production bot merely because its human owner left.** The right process is assigning a new owner, assessing the workload, and rotating potentially exposed credentials; if the workload is no longer needed, decommission it under its own lifecycle.

## 16. Detecting, Monitoring, and Responding to Reuse Risks

IAM cannot read plaintext passwords in every application to see whether they match. Signals that can be leveraged **without collecting plaintext** include:

| Signal | What Might It Suggest? | Limitations |
| --- | --- | --- |
| New password appears in leaked dataset | Secret already exists in attacker data sources | Does not prove password was used on another account |
| Multiple failed logins in bot patterns | Potential stuffing, spraying, or guessing | Must distinguish from user errors and misconfigured integrations |
| Account signs in from anomalous risk context | Possible credential compromise | Does not itself confirm reuse as root cause |
| Legacy account using local login without MFA | Path vulnerable to credential replay | Does not prove the user is reusing passwords |
| Shared account used by multiple people | Loss of accountability and secret control | Shared credentials, not necessarily cross-service reuse |
| Credential appears in unmanaged secret store | Improper secret storage/propagation | Requires investigating actual blast radius |
| Access post-Leaver timestamp | Residual tokens, local accounts, or entitlements | Can stem from multiple causes beyond reuse |

### Response Workflow When Password Compromise Is Suspected

1. **Validate the signal** and identify affected accounts/applications by stable ID; never merge users solely on matching email.
2. **Restrict access by risk:** apply appropriate protections to impacted accounts and privileged access.
3. **Require replacing the exposed secret with a new, independent value**; avoid reusing a variant.
4. **Revoke sessions/tokens/grants** per system capability, especially if unauthorized use is possible.
5. **Inspect entitlements and activity** for anomalous access or changes; never conclude everything is safe after a password reset alone.
6. **Reconcile local apps**, PATs, privileged accounts, and related workload credentials.
7. **Record evidence and outcomes**, assign owners, track unverified systems, and notify the user via an appropriate channel.

For active incidents, steps may run in parallel. Do not wait for full reconciliation before applying necessary containment blocks under authorized incident procedures.

## 17. Auditing, Metrics, and Privacy

The goal of auditing is proving the organization **reduced reuse potential and remediated affected access paths**, not collecting passwords to compare across systems.

Information to record:

- Identity ID, account ID, or target reference **containing no secrets**.
- Authoritative source, policy/version, and Joiner–Mover–Leaver event type.
- Password manager adoption and MFA/phishing-resistant status at permissible metadata granularity.
- Compromised-password check results as **policy signals**, never storing plaintext.
- Credential creation/change/revocation events, approval history, timestamps, and target systems.
- Readback results for accounts, sessions, tokens, and effective permissions after remediation.
- Exceptions, owners, and remediation deadlines for systems that cannot be verified.

Metrics to track:

| Metric | Purpose |
| --- | --- |
| Percentage of mandatory apps integrated with SSO | Reduces local passwords requiring management |
| Number of apps retaining out-of-policy local logins | Surfaces ungoverned reuse paths |
| New passwords blocked by breached-list checks | Measures blocklist effectiveness (do not equate to reuse rate) |
| Percentage of high-risk accounts using phishing-resistant methods | Measures protection if secrets leak |
| Number of unowned shared accounts or secrets | Finds residual, unaccountable credentials |
| Time to block sessions/tokens after an incident | Measures real-world revocation latency |
| Number of local accounts still active post-Leaver | Detects deprovisioning gaps |
| Count of unverified remediation items | Tracks control gaps |

Authentication logs may hold IP addresses, device IDs, and personal data; enforce access controls, bounded retention, and avoid logging raw tokens, passwords, OTP seeds, or secrets. No universal KPI threshold fits every organization: classify by resource sensitivity and identity type.

## 18. Practice Scenario: One Secret, Many Accounts

**Context:** Huy is a data analyst. Huy has a corporate IdP account, a local account on a legacy reporting tool, and a personal account on an external service. Huy uses the same password for all three. The external service announces a credential breach; the corporate IdP uses OTP-based MFA, while the legacy reporting tool has no MFA.

### Question 1: Which Path Carries High Risk?

**Analysis:** Both the IdP and the reporting tool can be tried with the leaked credential. OTP at the IdP adds protection yet is not fully phishing-resistant; the MFA-less local tool is especially vulnerable to takeover if password and identifier match.

### Question 2: Is Changing Only the IdP Password Enough?

**Analysis:** No. Huy must change all reused passwords to **distinct values**, prioritizing migrating the legacy app to SSO/MFA if supported. If unauthorized access is suspected, inspect sessions/tokens and effective permissions on both accounts rather than only changing the IdP secret.

### Question 3: Role of IdP/SSO/SCIM?

**Analysis:** SSO reduces the need for local passwords; SCIM can help update/disable users/groups. Yet the legacy reporting tool retaining local login must be managed separately. Reconcile accounts and entitlements at target apps.

### Question 4: What If Huy Transfers Departments?

**Analysis:** Mover must evaluate and revoke old permissions and grant new ones per RBAC/ABAC. Unique passwords reduce risk spread, yet do not replace project permission controls or direct ACLs.

### Question 5: What If Huy Leaves the Company?

**Analysis:** Leaver must block the IdP account, deprovision related apps, revoke sessions/tokens/PATs where possible, transfer secrets/workloads managed by Huy, and reconcile effective access. Never skip local accounts just because the IdP is disabled.

### Question 6: Can Reuse Be Checked by Pulling Password Hashes from Every App into a Central Store?

**Analysis:** This should not be done. Hashes are usually salted and processed differently; centralizing hashes increases risk and is an unreliable way to determine cross-system reuse. Reduce local passwords, adopt password managers/passkeys, check breached passwords via privacy-preserving methods, and monitor access.

## 19. Checklist for Anti-Password-Reuse Design

| Question | Required Evidence |
| --- | --- |
| Are users forced to remember many local passwords? | App inventory, SSO roadmap, or per-account protection |
| Does every password-based account have an independent secret? | Policy, password-manager guidance; no plaintext collection to inspect |
| Are new passwords checked against common/breached values? | Privacy-preserving blocklist mechanism |
| Does policy trigger periodic patterned variants? | Avoid unjustified forced changes and predictable rules |
| Do logins resist automated guessing? | Rate limits, bot defenses, monitoring, and false-lockout handling |
| Do sensitive accounts have phishing-resistant MFA per policy? | Appropriate authenticators, binding, and actual verification |
| Do SSO apps retain local login/fallback paths? | Inventoried and protected or disabled where feasible |
| Did SCIM apps actually update accounts and permissions? | App state readback and effective access check |
| Do Joiners receive shared bootstrap passwords? | Individual bootstrap, short TTL, no secret leaks |
| Do Movers receive new apps and privileged access? | Separate credentials and old permission revocation |
| Do Leavers still have open local accounts, PATs, or sessions? | Deprovisioning and per-target verification |
| Do workloads use shared passwords or personal PATs? | Workload identity, unique secrets, owners, and lifecycles |
| When credentials leak, are all access paths addressed? | Appropriate reset, session/token revocation, and auditing |

## 20. Summary

**Password reuse** turns a secret exposed in **one** place into a takeover risk across **many** places. It differs from short or predictable passwords, though the two risks often amplify each other. Effective reuse reduction combines **long, independent passwords per account**, password managers, breached-value checks, prioritizing passkeys/WebAuthn and risk-appropriate authentication, alongside automated login controls.

Across the **Joiner–Mover–Leaver** lifecycle, IAM must govern passwords from account creation, re-evaluate credentials when new roles are granted, and revoke accounts, sessions, tokens, and lingering permissions when employment ends. **IdP/SSO** reduces local passwords; **SCIM** supports user/group lifecycles; **RBAC/ABAC** constrains resource permissions; and **service accounts** require separate identities and secrets. Finally, target-system reconciliation and audit evidence prove that **residual access** has been reduced.
