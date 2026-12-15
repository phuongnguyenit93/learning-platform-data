# Account takeover scenarios

> **Chapter:** Threat model  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — understanding identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. Learners learn to model trust boundaries, prevent phishing, replay, and login abuse, and design secure authentication flows.
>
> **Lesson objective:** Model an **Account Takeover (ATO)** scenario from a defensive perspective: identifying assets, actors, entry points, trust boundaries, attack chains, mitigations, detection signals, and response procedures.

## Learning objectives

After this lesson, learners can:

1. Explain what account takeover is and distinguish it from merely failed login attempts or unauthorized access to a single resource.
2. Identify assets to protect, actors, attack surfaces, and trust boundaries of an authentication system.
3. Describe a typical attack chain from credential exposure to bypassing or abusing MFA, hijacking sessions, maintaining persistence, and abusing privileges.
4. Analyze paths such as credential stuffing, phishing, MFA fatigue, SIM swap, cookie/token theft, recovery abuse, and identity linking abuse.
5. Translate scenarios into testable security requirements across registration, login, session management, recovery, and authorization.
6. Build detection signals and response workflows that limit damage while minimizing false lockouts for legitimate users.

## 1. What is account takeover?

**Account Takeover (ATO)** occurs when an unauthorized person or system gains the ability to use a legitimate subject's account, typically by obtaining credentials, bypassing authentication flows, hijacking a logged-in session, or exploiting recovery/identity-linking workflows.

Once an account is taken over, an attacker can:

- Read personal information, profiles, transaction histories, or private data.
- Send messages, alter profile info, or defraud others using the victim's identity.
- Change recovery email/phone, add new authenticators, or change passwords to lock out the account owner.
- Use existing privileges to access resources, execute transactions, or create additional accounts/credentials.
- Use the compromised session as a pivot to attack other accounts or linked systems.

ATO is an **outcome regarding account control**, not the name of a single technique. Many paths lead to the same result: reused passwords, phishing, SIM swaps, MFA abuse, session-stealing malware, weak recovery, or social-engineered customer support.

Distinguish three situations:

| Situation | What happened | Is it ATO yet? |
| --- | --- | --- |
| Bots try many passwords, all rejected | Guessing or login abuse activity occurred. | No evidence yet that the account was taken over. |
| Attacker views a resource via an authorization bug without controlling the account | Potentially unauthorized access / IDOR / BOLA. | Not necessarily ATO; classify the incident by the actual privileges compromised. |
| Attacker logs in with leaked credentials, uses the session, and alters recovery methods | Gained control over using the account. | This is ATO. |

In practice, an incident can be both ATO and involve data exposure or fraud. Threat models must document **which accounts, privileges, data, and consequences** are impacted.

## 2. Defining scope and assets to protect

Consider a learning platform with learners, instructors, and administrators. Users log in with passwords, TOTP, or passkeys; some schools use SSO; the app issues session cookies and offers account recovery.

### 2.1 Assets

| Asset | Value to users/system | Consequences if hijacked or exposed |
| --- | --- | --- |
| **Account identity and profile** | Links user to records and activities. | Impersonation, data modification, loss of control. |
| **Passwords and auth secrets** | Proves right to use the account. | Unauthorized login, credential stuffing, multi-service compromise if reused. |
| **Authenticators and keys** | Produces auth proofs like TOTP/passkeys/certificates. | Persistent login, bypassing MFA policy, or service impersonation. |
| **Session cookies and tokens** | Maintains access post-login. | Bearer token holder can exercise privileges while valid. |
| **Recovery email/phone** | Assists resetting credentials and receiving alerts. | Bypass around MFA, changing credentials, or locking out the owner. |
| **IdP/SSO links** | Connects external identities to internal accounts. | Wrong account merging, logging into the wrong subject, or trust abuse. |
| **Data and business operations** | Profiles, grades, payments, private info. | Data leak, fraud, tampering/deletion, or disruption. |
| **Special roles and privileges** | Instructor, admin, customer support privileges. | Privilege escalation and expanded blast radius. |
| **Logs and forensic evidence** | Detecting, triaging, and tracing incidents. | Undetected incidents, inability to scope or reconcile events. |

Passwords are not the only sensitive assets. **Session cookies, refresh tokens, recovery codes, private keys, and authenticator-modification privileges** all grant access. When modeling, include data attackers can use to maintain access after the initial login.

### 2.2 Actors and roles

- **Account owner:** legitimate learner, instructor, or administrator.
- **Attacker:** individual or group seeking to take over account usage.
- **Client:** browser/mobile app, which may be modified, emulated, or malware-infected.
- **Authentication service/IdP:** verifies credentials and issues authentication results.
- **Application/API:** consumes authentication results and enforces authorization.
- **Third parties:** email, SMS, SSO, device, or support providers.
- **Support/operations staff:** assist account recovery yet are also targets of social engineering.

### 2.3 Scope and assumptions

Models must state assumptions explicitly rather than assuming systems are always right. For example:

- TLS is configured for login endpoints and APIs.
- Passwords are stored using a dedicated salted hashing algorithm.
- Credentials bind to internal account IDs.
- TOTP/passkeys are only enrolled after a sufficiently trustworthy flow.
- APIs enforce object-level authorization checks.
- Login logs are retained without containing authentication secrets.
- Email/SMS and IdPs are external dependencies with their own trust levels, availability, and revocation mechanisms.

If any assumption fails, it becomes an audit item or a risk inside the model.

## 3. Attack surface and trust boundaries

The **attack surface** is the set of points where data, credentials, requests, or privileges can enter the system. In ATO, notable points include:

- Account registration and email/phone verification.
- Password, TOTP, passkey, and SSO login.
- APIs for resending codes, push approvals, and account lock/unlock.
- Adding/removing authenticators, changing passwords, and updating contact info.
- Forgot password, account recovery, and manual support.
- Cookies, access tokens, refresh tokens, redirects/callbacks, and integrated apps.
- APIs managing profiles, permissions, payments, or sensitive data.
- Endpoints, browsers, extensions, logs, analytics systems, and support staff.

### 3.1 High-level data flow diagram

~~~mermaid
flowchart LR
    U["User"] --> C["Browser / Mobile"]
    C -->|"Login / credential changes"| AUTH["Authentication service"]
    C -->|"Cookie / token"| APP["Application and APIs"]
    AUTH <--> DB[("Accounts, credentials,\nMFA state")]
    AUTH <--> IDP["IdP / SSO"]
    AUTH <--> REC["Email / SMS / recovery"]
    APP <--> SESS[("Sessions, tokens,\nauth context")]
    APP <--> DATA[("Data and business logic")]
    SUP["Customer support"] --> REC
    SUP --> AUTH
    LOG["Monitoring and audit"] <-- AUTH
    LOG <-- APP
~~~

The diagram is a conceptual model. In real implementations, map exact protocols, transmission directions, secret storage locations, and which components have authority to mutate account state.

### 3.2 Trust boundaries

| Boundary | Data crossing | Questions to ask |
| --- | --- | --- |
| Device ↔ auth service | Password, assertion, OTP, challenge | Can the client be phished or tampered with? How does the server verify origin and context? |
| Auth service ↔ credential store | Hashes, public keys, TOTP secrets, state | How are secrets protected, access-controlled, and rotated/revoked? |
| Application ↔ IdP | Authorization code, ID token, assertion | Are issuer, audience, signature, state, nonce, redirect URI, and PKCE verified per flow? |
| Browser ↔ app/API | Cookies, bearer tokens, requests | Can tokens be stolen, replayed, or used for the wrong audience? |
| App ↔ recovery system | Email, SMS, reset codes, support requests | Is the recovery channel weaker than the login flow? |
| Support staff ↔ accounts | Identity info, unlock/change requests | Are verification workflows, authorization, approvals, and audits in place? |
| App ↔ resources | Subject, role, object ID, action | Do APIs check permissions on the specific target resource? |

**Trust boundaries are where re-verification must happen.** Never treat client-sent userId, role, MFA status, or service name as truth. Never trust a token merely because it is JWT-structured or came from a familiar-looking URL.

## 4. Threat actors and goals

Attackers vary in capability; not every ATO starts with sophisticated techniques.

| Actor | Typical capabilities | Typical goals |
| --- | --- | --- |
| Automated bots | Trying leaked credentials, guessing passwords, high request volume. | Mass takeover of weakly protected accounts. |
| Phishers | Tricking users into entering passwords/OTPs or approving prompts. | Compromising select high-value accounts. |
| Session thieves | Extracting cookies/tokens from devices, browsers, logs, or malware. | Using authenticated session privileges without re-logging in. |
| Social engineers | Impersonating account owners to support staff or providers. | Changing emails, resetting passwords, or stripping MFA. |
| Malicious/abusing insiders | Legitimate access used improperly. | Accessing or modifying accounts outside authorized scope. |
| High-resource groups | Combining phishing, malware, device exploits, and linked accounts. | Long-term persistence or pivoting to other systems. |

### Attacker objectives

A general objective can be expressed as:

~~~text
Account Takeover =
    gaining ability to use the victim's identity
    AND able to perform at least one unauthorized action
    OR maintaining access after the owner regains control
~~~

Sub-goals may include exfiltrating data, changing credentials, hijacking recovery channels, enrolling new authenticators, abusing special privileges, or stealing tokens for persistence. When modeling, prioritize **privileges and impact** rather than merely listing attack tools.

## 5. General ATO scenario: from leaked credential to controlled account

Consider a hypothetical scenario: a learner reuses the same password across services. Another service suffers a credential breach. The learning platform supports password + TOTP login, yet its email recovery workflow is weak and the device-management API lacks strong re-authentication.

### 5.1 Event sequence

1. **External credential leak:** the learner's password appears in a breach from an unrelated service.
2. **Automated login attempts:** the attacker uses leaked pairs to probe the learning platform. Some accounts may be tried slowly to evade weak thresholds.
3. **Hitting MFA:** if TOTP is properly configured and the attacker only has the password, login stops at the MFA step.
4. **Seeking alternative paths:** the attacker may phish the user, attempt to compromise the recovery email, or abuse customer support.
5. **Weak recovery exploited:** the attacker compromises the email channel or convinces support to change the email/reset the password without strong proof.
6. **Swapping authenticators:** once inside, the attacker adds an authenticator they control or removes the old factor.
7. **Maintaining sessions:** the attacker retains sessions/tokens, even if the owner changes the password, if old sessions are not revoked.
8. **Account abuse:** reading data, sending messages, altering profiles, or executing privileged actions.
9. **Late detection:** if the system fails to notify on credential changes or monitor anomalous logins, the owner may remain unaware of the takeover.

### 5.2 Attack chain diagram

~~~mermaid
flowchart TD
    A["Credential leaked at another service"] --> B["Automated login attempts"]
    B --> C{"Password accepted?"}
    C -->|"No"| X["Deny and monitor"]
    C -->|"Yes"| D{"MFA completed?"}
    D -->|"No"| E["Seek phishing / recovery / support path"]
    E --> F{"Channel or reset flow compromised?"}
    F -->|"No"| Y["Account not yet taken over"]
    F -->|"Yes"| G["Reset or swap credentials"]
    D -->|"Yes / MFA bypassed"| H["Establish session"]
    G --> H
    H --> I["Maintain access / add authenticator"]
    I --> J["Read data or abuse privileges"]
    J --> K["Detect, revoke, and respond"]
~~~

This is a defensive scenario, not an attack guide. The steps show why login-screen MFA alone can fail if **recovery, authenticator changes, and session revocation** are weaker.

### 5.3 Impact

- **Confidentiality:** exposure of profiles, grades, contact details, transaction histories.
- **Integrity:** tampering with data, altering recovery info, sending spoofed content.
- **Availability:** changing passwords/credentials locks out the legitimate owner.
- **Trust and reputation:** users are impersonated and deceptive info is sent to others.
- **Financial/business:** payment fraud, promo abuse, unauthorized service usage, or recovery support costs.

## 6. Common pathways leading to ATO

### 6.1 Credential stuffing and password spraying

**Credential stuffing** tests username/password pairs leaked elsewhere. **Password spraying** tries a few common passwords across many accounts rather than many passwords on one account.

Risk rises when users reuse passwords, login endpoints lack attempt limits, and systems fail to recognize distributed patterns.

**Defenses:**

- Encourage unique passwords and support password managers.
- Check new passwords against common/breached lists where appropriate without leaking check details.
- Limit attempts across multiple dimensions: account, source, device, time, and behavior; avoid hard IP-only blocks.
- Enforce MFA, prioritizing phishing-resistant methods by risk level.
- Minimize account enumeration via response messages, timing, or status differences.
- Monitor failure rates and anomalous login patterns; never log passwords.

### 6.2 Password and OTP phishing

Attackers spoof login pages, emails, or support staff to obtain secrets from users. TOTP/SMS codes can be relayed while still valid.

**Defenses:**

- Prefer passkeys/WebAuthn for high-risk accounts and actions; origin/RP ID binding resists fake sites.
- Use clear domains and login flows; avoid uncontrolled redirects.
- Notify users when credentials, recovery emails, or authenticators change.
- Train users never to approve logins they did not initiate; support workflows must never ask for OTPs or passwords.
- Watch for unusual changes right after login and require step-up when needed.

### 6.3 MFA fatigue and push bombing

Attackers send repeated push prompts until fatigued users accidentally tap approve.

**Defenses:**

- Number matching or clear display of context, device, and timestamp.
- Rate-limit pushes, enforce cooldowns, and reject rapid bursts.
- Alert on approvals not initiated by the user.
- Prefer phishing-resistant methods for critical accounts.
- Treat users rejecting consecutive prompts as a signal worth evaluating.

### 6.4 SIM swap and SMS channel compromise

Attackers hijack phone numbers or abuse SIM reissue/porting workflows to intercept OTPs or recovery links.

**Defenses:**

- Do not rely solely on SMS for high-risk accounts.
- Offer passkeys, security keys, or suitable alternatives.
- Treat phone number changes as sensitive actions: re-authenticate, notify via old channels when possible, and enforce risk-based waiting periods.
- Detect number changes followed immediately by sensitive logins/transactions.

### 6.5 Cookie, access token, or refresh token theft

Attackers can steal sessions from malware, XSS, malicious extensions, logs, insecure storage, or shared devices. If a token is a valid bearer token, the holder exercises its granted scope.

**Defenses:**

- Web session cookies use Secure, HttpOnly, SameSite, and tight scoping; combine with CSRF and XSS defenses.
- Avoid storing long-lived tokens where JavaScript can read them when safer architectures like BFF exist.
- Limit TTLs, audiences, and scopes; protect, rotate, or bind refresh tokens and revoke as designed.
- Support session revocation on risk events, password changes, authenticator changes, or account locks.
- Keep intact cookies/tokens out of logs, analytics, URLs, or error messages.

### 6.6 Account recovery abuse

If forgot-password flows are easier than login, they become an MFA bypass. Attackers exploit compromised emails, public personal info, or social engineering against support.

**Defenses:**

- Random, single-use, short-lived reset tokens bound to the exact account/transaction.
- Do not reveal account existence via noticeably distinct responses.
- Add appropriate checks when changing email, phone, or authenticators.
- Notify changes via previously registered channels if still trustworthy.
- Revoke or re-evaluate old sessions/refresh tokens after resets per policy.
- Manual support needs verification workflows, authorization, approvals, and audits; never treat easily researched online trivia as strong proof.

### 6.7 Identity linking and SSO abuse

Auto-merging accounts solely because two systems return the same email can bind the wrong identity. If an IdP is misconfigured or an app skips issuer/audience/nonce/state checks, attackers can exploit out-of-context auth results.

**Defenses:**

- Map federated identities by **issuer + subject** under trusted configuration.
- Verify signature, issuer, audience, expiration, nonce/state, and redirect URI per protocol.
- Never use email as the sole unique identifier across IdPs.
- Account linking must prove control over both the existing account and the added external identity.
- Provide unlinking, audits, and clear conflict handling.

### 6.8 Customer support and insider abuse

Attackers impersonate users to request resets, email changes, or MFA removal. Over-privileged support staff can also be abused or make mistakes.

**Defenses:**

- Requester verification workflows using multiple independent proofs, never asking for passwords/OTPs.
- Separate support intake, approval, and execution roles for special changes.
- Audit who requested, who approved, who executed, what changed, and when.
- Notify the account owner and provide rapid undo/emergency lock capabilities.
- Restrict support permissions via least privilege; sensitive data access must have justification and time bounds.

## 7. Attack tree: pathways to take over an account

An **attack tree** starts from the final goal and decomposes into required conditions or branches. It helps engineering teams see that patching only the login screen can miss recovery or session hijacking paths.

~~~mermaid
flowchart TD
    G["Goal: Take over account usage"]
    G --> O1["Obtain or bypass credentials"]
    G --> O2["Hijack session/token"]
    G --> O3["Abuse recovery / support"]
    G --> O4["Abuse identity linking"]
    O1 --> A1["Credential stuffing / spraying"]
    O1 --> A2["Phishing / malware"]
    O1 --> A3["MFA fatigue / SIM swap"]
    O2 --> B1["Cookie/token exposure"]
    O2 --> B2["Compromised device or browser"]
    O3 --> C1["Recovery email/phone compromised"]
    O3 --> C2["Support social engineering"]
    O4 --> D1["Improper account merging"]
    O4 --> D2["Flawed assertion/token verification"]
~~~

Branches may be independent or combined. For example, an attacker gets a password via credential stuffing, fails MFA, then pivots to compromising the recovery email. Good models examine **AND/OR** relationships among conditions, required capabilities, cost, and detection points.

### Prioritizing by risk path

A practical ranking approach:

1. Which paths are easiest to execute and automate at scale?
2. Which paths bypass MFA altogether?
3. Which paths preserve access even after the user changes their password?
4. Which paths can compromise privileged accounts or sensitive data?
5. Which paths are hardest to detect due to missing logs or external dependencies?

Prioritize fixing paths with **high exploitability and impact**, especially bypasses through recovery, authenticator changes, and sessions.

## 8. STRIDE analysis for ATO scenarios

STRIDE categorizes threats into six groups. Use it to check whether any risk class was missed; do not force every issue into a single bucket.

| Category | Questions in ATO | Examples | Representative controls |
| --- | --- | --- | --- |
| **Spoofing** | Can someone impersonate an owner or service? | Using leaked passwords, spoofed callbacks/IdPs, impersonating support. | Proper MFA, passkeys, issuer/subject verification, secure support flows. |
| **Tampering** | Can credentials, emails, roles, sessions, or data be altered? | Changing recovery email, adding attacker passkey, tampering requests. | Re-authentication, access control, integrity checks, and auditing. |
| **Repudiation** | Can actions be denied due to missing evidence? | Unknown who removed MFA or changed email. | Tamper-resistant logs linking actor/transaction, time, and approvals. |
| **Information Disclosure** | Can personal data or auth secrets be extracted? | Cookies/tokens in logs, learner records accessed. | Data minimization, secret encryption/protection, authorization, log controls. |
| **Denial of Service** | Can users be locked out or systems made unavailable? | Lockout abuse, push bombing, continuous reset floods. | Rate limits, lockout controls, queue protection, and recovery. |
| **Elevation of Privilege** | Can normal accounts become privileged? | Abusing role APIs, support accounts, or wrong IdP linking. | Server-side authorization, role separation, least privilege, approvals. |

STRIDE aids classification; to prioritize, layer in **assets, impact, exploitability, user scope, detectability, and remediation cost**.

## 9. Defenses across the account lifecycle

ATO must be defended end-to-end, not only at the login endpoint.

### 9.1 Registration and authenticator enrollment

- Determine who the account is created for and apply appropriate initial proofing.
- Verify contact channels with clear semantics: a verified email proves channel access under that workflow, not legal identity.
- When adding passkeys/TOTP/security keys, require a sufficiently trusted session or dedicated enrollment flow.
- Bind credentials to internal account IDs and status; never let clients attach credentials to arbitrary subjects.
- Notify when new authenticators, recovery channel changes, or major security changes occur.

### 9.2 Login

- Hash passwords with dedicated algorithms like Argon2id and unique salts; never store plaintext or log them.
- Multi-dimensional attempt limits; detect credential stuffing and password spraying.
- Prefer phishing-resistant passkeys/WebAuthn where suitable; understand limitations of TOTP/SMS.
- Only issue a full session after all required factors succeed; pending-MFA state holds minimal privileges.
- Avoid error messages revealing account existence, partially correct credentials, or internal details.

### 9.3 Sessions and tokens

- Rotate session IDs after login and sensitive milestones to mitigate session fixation.
- Web cookies use Secure, HttpOnly, SameSite, and tight scopes; address CSRF/XSS.
- Restrict TTL, scope, and audience; protect and lifecycle-manage refresh tokens.
- Support session revocation upon resets, authenticator changes, takeover alerts, or user requests.
- Consider re-authentication when changing emails, MFA, payment info, or executing high-risk transactions.

### 9.4 Recovery and support

- Recovery must not be significantly weaker than login and enrollment.
- Reset codes are single-use, short-lived, and bound to the right account and transaction.
- Alert changes via previously registered channels if still trustworthy.
- Separate support staff roles; log and approve privileged actions.
- Maintain emergency workflows to lock sessions, revoke credentials, and restore control.

### 9.5 Authorization and data

- APIs derive subjects from verified sessions/tokens, never trusting client-sent IDs or roles.
- Enforce permissions by **subject + resource + action + context**.
- Apply least privilege for users, services, support staff, and admins.
- Restrict access to sensitive data; monitor exports, downloads, and bulk operations.
- Separate read, write, approval, and admin permissions; require independent approval for high-impact actions.

## 10. Detecting ATO: which signals should be observed?

No single signal suffices to declare ATO. A new IP login may be travel; consecutive failures may be typos; an email change may be legitimate. Combine **signals, context, risk level, and follow-on behavior**.

### 10.1 Signal groups

| Stage | Observable signals | What to evaluate |
| --- | --- | --- |
| Pre-login | Many accounts tried from one or many sources; unusual user-agent patterns. | Credential stuffing, spraying, or bots. |
| Login | Bursts of failures followed by an unusual success; login from new device/location. | Possible credential compromise; cross-check history and other signals. |
| MFA | Rapid pushes, repeated bad OTPs, approval following a string of denials. | MFA fatigue or factor probing. |
| Post-login | New session created from a different environment; immediate password/email/MFA change. | Attacker potentially consolidating control. |
| Session maintenance | Two locations/devices using the same session implausibly; out-of-pattern token use. | Shared or stolen cookie/token. |
| Actions | Bulk data downloads, mass messaging, payment detail changes. | Post-takeover account abuse. |
| Recovery | Repeated reset requests, changing contact channels then fresh login. | Recovery exploitation or social engineering. |
| Support | Spikes in MFA removal, email changes, or unlocks sharing common indicators. | Support workflow or insider abuse. |

### 10.2 Correlating signals in sequence

For example, the sequence below warrants higher attention than any isolated event:

1. Login from a new device after multiple failed attempts.
2. MFA completed in an unusual manner.
3. Immediately changing the recovery email.
4. Enrolling a new authenticator.
5. Downloading data or sending messages at high frequency.

A risk policy can require step-up, pause sensitive actions, notify the user, or escalate to verification workflows. **Never lock accounts automatically based solely on a single weak signal**; weigh false positives and legitimate user impact.

### 10.3 Useful log data and forbidden log data

Log structured events such as:

- Internal account ID or protected identifier.
- Audit transaction/session IDs unusable as credentials.
- Timestamp, event type, outcome, method, and reason code.
- Network/device signals at necessary granularity per privacy policy.
- Sensitive actions: adding/removing authenticators, resets, email changes, session revocations, support approvals.
- Executing actor and approver if applicable.

Never log passwords, OTPs, TOTP secrets, private keys, raw cookies/session IDs, access/refresh tokens, or usable recovery codes. To correlate events, use audit IDs or safe derived values, never secrets granting access.

## 11. Responding when account takeover is suspected

Response aims to **stop unauthorized access, preserve evidence, restore control, and prevent recurrence**. Define authorized responders, action scopes, and how to contact account owners.

### 11.1 Reference workflow

1. **Intake and triage:** identify affected accounts, timeframe, anomalous actions, sensitivity level, and initial evidence.
2. **Contain damage:** depending on confidence, pause risky operations, lock sessions, or block suspect credentials; avoid deleting logs or destroying evidence.
3. **Revoke access paths:** invalidate suspect sessions/tokens/refresh tokens, credentials, or authenticators; inspect IdP links and recovery channels.
4. **Verify account owner:** use safe support workflows without asking for passwords/OTPs; do not rely on guessable public data.
5. **Recover:** reset credentials, enroll new authenticators via trustworthy flows, check contact info and devices.
6. **Audit activity:** review profile changes, read/exported data, transactions, messages, and related accounts.
7. **Notify appropriately:** notify affected individuals and stakeholders per organizational policies/applicable regulations.
8. **Close and improve:** pinpoint initial attack vector, missing controls, blast radius, and preventive actions.

### 11.2 Beyond changing the password

If an attacker added their passkey or holds a refresh token, **changing the password may not suffice**. Containment must inspect:

- Active sessions and issued tokens.
- Registered authenticators, including passkeys/TOTP/security keys.
- Recovery emails/phones and IdP links.
- Authorized OAuth apps or third-party credentials.
- Special privileges or role changes.
- Endpoint devices if malware/session theft is indicated.

Revocation must account for architectural limits: self-contained JWTs may remain accepted until expiry unless resource servers check state/denylists or similar revocation mechanisms. Design TTL, audience, introspection, or status checks matching risk levels.

### 11.3 Recovery and notifications

Notifications should tell the account owner what happened, when, and how to reach official channels. Keep reset tokens or sensitive data out of forwardable messages. Provide an emergency reporting path and guidance on securing email/devices if those were the entry points.

## 12. Turning threat models into security requirements

Each risk must translate into a **verifiable requirement**, tied to an owning component and test evidence.

| ID | Security requirement | Enforcing component | Verification evidence |
| --- | --- | --- | --- |
| TM-01 | Do not issue full sessions when required MFA is incomplete. | Authentication service | Test stopping after factor 1; API rejects pending transactions. |
| TM-02 | Challenges must be fresh, time-limited, and bound to exact transaction. | Verifier | Test expired, mismatched-transaction, and replayed challenges. |
| TM-03 | Adding/removing authenticators must require suitable auth assurance. | Account security service | Test stale/downgraded sessions cannot alter MFA. |
| TM-04 | Credential resets must not leak account existence and reset tokens are single-use. | Recovery service | Test responses, expiry, token reuse, and rate limits. |
| TM-05 | Changing recovery email/phone must notify and enforce risk controls. | Account service | Test channel changes, alerts, and waiting periods if configured. |
| TM-06 | Session IDs must rotate on login or auth state elevation. | Session service | Test session fixation pre/post-login. |
| TM-07 | APIs never trust client-sent subject, role, or mfaPassed. | API/resource server | Test tampered payloads/URLs; privileges resolved server-side. |
| TM-08 | Tokens must be verified for issuer, audience, lifetime, signature, and scope. | API/gateway | Test wrong audience, issuer, signature, and expired tokens. |
| TM-09 | Sessions can be revoked or restricted when takeover is reported. | Session/token service | Test incident action invalidates sessions within SLA. |
| TM-10 | Logs omit secret credentials/tokens while preserving event correlation. | Logging pipeline | Inspect logs after login, reset, MFA change, and revocation. |
| TM-11 | IdP linking must rely on issuer+subject and proof-of-control flows. | Federation/account linking | Test matching email with differing subject/issuer does not auto-merge. |
| TM-12 | Customer support cannot arbitrarily strip MFA without proper approval and audit. | Support tooling | Test permissions, approvals, and actor audit trails. |

Good requirements can be verified via automated tests, integration tests, configuration reviews, or operational drills. Avoid vague statements like "the system must be very secure"; specify **conditions, expected behavior, and evidence**.

## 13. Test scenarios and exercises

The table below helps plan defensive testing. Simulations should run in authorized environments with test accounts and data.

| Scenario | Test action | Expected result |
| --- | --- | --- |
| Credential stuffing | Send controlled burst of failed logins on test accounts. | Rate limiting/risk evaluation triggers, events logged, no account leakage in responses. |
| Right password, missing MFA | Complete factor 1 and stop before MFA. | No full session; private data endpoints reject. |
| TOTP replay | Resubmit an already-accepted code within the active window. | Server rejects reuse per policy and logs event. |
| WebAuthn wrong origin/challenge | Submit assertion mismatched to test transaction. | Verifier rejects; no session created. |
| Push fatigue | Trigger multiple test push requests within allowed limits. | Limits, number matching/context display, and alerts operate properly. |
| Session fixation | Hold pre-login ID and try using it post-login. | Session ID rotates; old ID does not become an authenticated session. |
| Token wrong audience | Send token minted for a different API. | Resource server rejects. |
| Reset token reuse | Reuse an already-succeeded reset token. | Rejected; credential not changed again. |
| Adding authenticator via stale session | Use an overly old or low-assurance session to add a passkey. | Re-auth/step-up required; credential not attached. |
| Improper account linking | Two IdPs return same email but different issuer/subject. | No auto-merge; protected linking flow required. |
| Post-takeover revocation | Lock account/revoke sessions per workflow. | Sessions/tokens/credentials handled per policy; full audit logged. |
| Spoofed client role | Tamper payload sending role=admin or another userId. | API ignores self-declared fields and enforces server-side authorization. |

### Tabletop exercises

A team can rehearse by role:

- **SOC/monitoring team:** detects anomalous login sequences and MFA changes.
- **Authentication team:** identifies affected sessions, credentials, refresh tokens, and IdPs.
- **Customer support:** verifies the reporter of a lost account using safe workflows.
- **Product/API team:** determines data and actions the account accessed.
- **Incident commander:** decides locks/revocations, notifications, and account reopening.

After the drill, record time to detect, time to contain, affected account count, potentially accessed data, log blind spots, and priority remediations.

## 14. Balancing security, usability, and privacy

Anti-ATO controls can cause side effects if designed carelessly:

- **Overly eager lockouts:** attackers intentionally lock victims out via failed logins. Use risk-based controls and safe recovery rather than brittle hard lockouts.
- **Over-collecting device/location data:** creates privacy risks while still not proving identity. Collect only necessary signals, limiting retention and access.
- **MFA friction:** users may circumvent workflows or pick weaker factors. Support passkeys and multiple secure authenticators with clear recovery guidance.
- **Alert fatigue:** constant warnings cause users to ignore them. Prioritize sensitive events and make required actions clear.
- **Blocking legitimate devices:** users replace phones, travel, or use shared networks. Combine signals instead of treating IP/device as sole proof.
- **Over-powered support workflows:** convenient for recovery yet prime social engineering targets. Enforce least privilege, approvals, and audits.

A good policy protects the account owner while still letting legitimate users regain control. **Secure recovery is part of authentication design**, not an afterthought tacked on after login.

## 15. Checklist for ATO threat modeling

When starting a product or reviewing an existing flow, use this checklist:

- [ ] Identified accounts, data, credentials, sessions/tokens, and special privileges to protect.
- [ ] Listed actors, attackers, external dependencies, and system assumptions.
- [ ] Mapped data flows across registration, login, MFA, sessions, APIs, and recovery.
- [ ] Marked trust boundaries and where proof verification occurs.
- [ ] Assessed credential stuffing, phishing, MFA fatigue, SIM swap, session theft, recovery abuse, and federation/linking abuse.
- [ ] Reviewed adding/removing authenticators and changing recovery channels.
- [ ] Verified full sessions are issued only when all policies pass.
- [ ] Verified APIs never trust client-supplied userId/role/MFA flags.
- [ ] Defined TTLs, scopes, audiences, and session/token revocation mechanisms.
- [ ] Defined detection signals, safe logs, and incident response owners.
- [ ] Translated risks into requirements and tests with expected outcomes.
- [ ] Considered false positives, accessibility, and privacy.

## 16. Self-check

**Question 1.** A system observes 10,000 failed logins with zero successes. Can we conclude ATO occurred?

**Answer:** Not yet. This indicates probing or login abuse; ATO requires evidence that an attacker gained ability to use an account or session. Investigation and mitigation are still needed.

**Question 2.** Why does enabling TOTP while keeping a weak email password-reset flow still leave ATO risk?

**Answer:** Attackers can bypass the login flow by compromising the email or abusing the reset flow, swapping credentials or MFA. Recovery must have commensurate protection.

**Question 3.** A user logged in with a passkey. Why must session cookies still be protected?

**Answer:** Passkeys protect login proof, while session cookies sustain access afterward. If stolen, whoever holds the cookie can use the session without re-presenting the passkey.

**Question 4.** Two accounts at two IdPs share the same email. Can they be linked automatically?

**Answer:** No. Verify issuer and subject, confirm control over the accounts, and resolve conflicts via a secure linking workflow.

**Question 5.** A client sends an admin's userId and mfaPassed=true. How should the API handle this?

**Answer:** Never trust those two self-declared fields. The API verifies the session/token server-side, extracts the trusted subject and auth context, then checks permissions on the action/resource.

**Question 6.** Why might changing the password fail to end an ATO?

**Answer:** Attackers may still hold cookies, refresh tokens, added passkeys, authorized OAuth apps, or recovery channels. Response must review and revoke all related access paths.

**Question 7.** Is a new IP enough to lock an account immediately?

**Answer:** No. IP is a risk signal that can change or be shared. Combine it with behavior, device state, credential changes, and subsequent actions to avoid false lockouts.

**Question 8.** In an attack tree, why examine recovery and sessions even when MFA is present?

**Answer:** Because attackers can bypass via recovery or steal sessions/tokens. Login-time MFA does not automatically protect those paths.

**Question 9.** An instructor's account is taken over and the attacker downloads student rosters. Which three CIA impact categories could be affected?

**Answer:** Confidentiality is impacted by data exposure; integrity can be impacted if data is altered; availability can be impacted if the attacker changes credentials or locks out the owner.

**Question 10.** What should a strong security requirement to prevent ATO via unauthorized passkey enrollment specify?

**Answer:** Specify re-authentication/step-up conditions before enrollment, which subject credentials bind to, state and transaction checks, change notifications/audits, and tests proving stale or low-assurance sessions cannot add authenticators.

## Takeaway

**Account takeover scenarios go far beyond attackers knowing a password.** ATO can start from credential stuffing, phishing, MFA fatigue, SIM swaps, session-stealing malware, weak recovery, social-engineered support, or improper identity linking. Once inside, attackers can add authenticators, retain tokens, alter recovery channels, and abuse account privileges.

A strong threat model identifies **assets, actors, attack surfaces, trust boundaries, attack chains, and consequences**; then translates each risk into verifiable controls and tests. Defenses must span the full lifecycle: enrollment, authentication, phishing-resistant MFA, sessions/tokens, recovery, identity linking, authorization, monitoring, and response. The ultimate goal is detecting and blocking the transition from an anomalous signal to **unauthorized account control**, while letting legitimate owners recover safely.
