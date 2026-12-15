# Abusing Fake Approval Requests to Gain Access While the Victim Is Online

A person is working at their computer when the phone beside them unexpectedly pops up **"Login request received—please approve."** They did not initiate a login. Assuming it is an account-sync prompt, security alert, or support check, they tap **Approve**. Seconds later, a login session started by someone else may be finalized.

This is a form of abuse in **Multi-Factor Authentication (MFA)**: attackers exploit the fact that the victim **is online and able to respond immediately**, tricking them into confirming a request they never initiated. One common variant is called **MFA push fatigue**, **push bombing**, or **MFA prompt bombing**; others include **spoofed UI prompts**, **impersonating support staff to pressure approval**, and **tricking app-permission or transaction approvals**.

This lesson belongs to the **Threat Modeling** chapter of the `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` module, aiming to understand the nature of multi-factor authentication and its related factors. This is **general security** knowledge, independent of any programming language, framework, or specific identity provider.

**Learning objectives:** after this lesson, you can identify uninitiated approval requests, build threat models around assets–actors–trust boundaries, evaluate controls like number matching, phishing-resistant MFA, and context binding, and design detection, incident response, and testing for online-user scenarios.

## 1. What Does an MFA Approval Mean, and What Must Not Be Inferred?

An **approval request** asks the user whether they consent to complete a given process. In authenticator-app logins, this typically happens on an enrolled phone; in enterprises, approvals also cover permission grants, account edits, or transactions.

Separate three questions clearly:

1. **Who initiated the request?** Is the legitimate owner actually trying to sign in or perform the action?
2. **What is the user approving?** A login, adding an authenticator, an app access grant, or a transaction?
3. **What does the system verify when the user taps Approve?** Authenticator possession, user presence, or merely an "agree" click in a business flow?

One tap on **Approve** does not automatically prove the user initiated the action. If an attacker already knows the password and submits an MFA trigger to the victim's device, the system can deliver a **genuine service notification** within a **fraudulent login context**.

### Two Meanings of "Fake"

| Request Type | Who Emits the Prompt? | Why Is It Dangerous? |
| --- | --- | --- |
| **Genuine request not initiated by victim** | Legitimate authentication service | Attacker started the login; victim may approve by mistake |
| **Spoofed prompt / interface** | Attacker or fake site/software | Tricks user into typing codes, opening links, or approving another action |
| **Misrepresented permission or transaction request** | Possibly a real system, yet content/intent is manipulated | User consents to unwanted app rights or actions |

Therefore, **checking the logo and app name is not enough**. Determine **whether you initiated the request**, **which action it binds to**, and **what you are confirming**.

## 2. Legitimate Login Approval Flow

A properly designed push MFA flow normally follows these steps:

1. User deliberately opens the genuine service and starts signing in.
2. Service checks the initial factor or determines extra verification is needed.
3. System generates a fresh **challenge** bound to the exact account, session, expiry, and request.
4. Request is sent to the enrolled authenticator.
5. User checks context, performs any needed verification step, and approves.
6. System verifies the response matches the challenge, is unexpired, unused, and satisfies policy.
7. Only after criteria pass does the service issue a session or allow the action.

~~~mermaid
sequenceDiagram
    participant U as User
    participant W as Genuine service
    participant A as Enrolled authenticator
    U->>W: Deliberately initiates login
    W->>W: Creates session-bound challenge
    W->>A: Sends contextual prompt
    A-->>U: Displays login request
    U->>U: Confirms self-initiation
    U->>A: Approves and verifies if needed
    A-->>W: Challenge-bound response
    W->>W: Validates response and policy
    W-->>U: Issues appropriate session
~~~

**Critical human step:** the user must know **they just initiated that exact request**. Check timestamp, app name, method, device, and other displayed context. Although location/IP fields help, they remain **contextual indicators**, never absolute proof.

### A Semantic Gap

The protocol can cleanly verify that **the enrolled device responded**, yet if the user approves someone else's attempt, that tap does not equal **informed consent**. This is the gap between **technical validity of a response** and **validity of user intent**.

## 3. Threat Modeling Before Picking Controls

A threat model answers: which assets need protecting, what capabilities attackers hold, where paths can break, and which controls reduce risk.

### Assets to Protect

- **Accounts and identities:** email, work tools, admin systems, financial services.
- **Enrolled authenticators:** push-receiving apps, security keys, devices storing passkeys.
- **Sessions and tokens:** session cookies, refresh tokens, access tokens, admin sessions.
- **Data and privileges:** internal documents, customer data, payment orders, admin rights.
- **Account settings:** MFA factors, phone numbers, recovery addresses, authorized third-party apps.
- **Audit trails:** request history, approvals/denials, access origins, timestamps, and admin interventions.

### Actors and Assumed Capabilities

| Actor | What They May Know or Control | What Not to Assume |
| --- | --- | --- |
| Holder of leaked password | Can attempt login and trigger genuine MFA prompts | Does not by default possess victim's device |
| Direct social-engineering caller | Can call, message, and impersonate support | Does not by default hold genuine service admin rights |
| Controller of spoofed site | Can show UI tricking users into entering/confirming info | Cannot by default forge WebAuthn signatures for the real origin |
| Session hijacker | Can use a stolen session under system rules | Cannot by default bypass every reauthentication check |
| Malicious insider | Can abuse approval/provisioning flows within granted scope | Does not by default have rights to skip all controls |

**Models must state assumptions clearly.** For instance, a push fatigue attack usually assumes the attacker **already holds the password or ability to initiate login attempts**. Missing that precondition leads teams to tweak notifications while ignoring exposed primary credentials.

### Trust Boundaries

~~~mermaid
flowchart LR
    T[Attacker / untrusted source] -->|Login request| S[Identity service]
    S -->|Push challenge| A[Victim's authenticator]
    A -->|User response| S
    S -->|If conditions pass| R[Session and resources]
    T -.->|Impersonate, lure, spam| U[Online user]
    U -->|Evaluates prompt| A
~~~

Key boundaries:

1. **Login request → identity service:** who can initiate prompts and at what frequency?
2. **Service → device:** is the prompt bound to the right account, action, and challenge?
3. **Notification → human decision:** is there enough context to spot uninitiated prompts?
4. **Response → session issuance:** can an approval be reused or misbound to another session?
5. **Session → resources:** do sensitive actions demand fresh reauthentication or transaction approval?

The core threat is **tricking the user into confirming an action they did not initiate**, leading the system to believe authentication or authorization conditions were satisfied.

## 4. Core Scenario: Genuine MFA Prompt with a Fraudulent Origin

Suppose an attacker obtains an account's password, yet cannot finish login because the service requires app approval. The attacker lacks the authenticator and tries to make the **online account owner** accept a prompt they did not trigger.

~~~mermaid
sequenceDiagram
    participant T as Attacker
    participant S as Identity service
    participant U as Online victim
    participant A as Victim's authenticator
    T->>S: Attempts login with stolen credentials
    S->>A: Requests login approval
    A-->>U: Displays unexpected prompt
    Note over U: No self-initiated login exists
    T-->>U: May apply pressure or fake context
    alt User denies / reports
        U->>A: Deny
        A-->>S: No approval
        S-->>T: No session issued
    else User approves by mistake
        U->>A: Approve
        A-->>S: Valid response to T's challenge
        S-->>T: Risk of issuing session for T's login
    end
~~~

Key takeaway: **the push notification itself can be 100% genuine**. The fraud lies in **the attacker-initiated login**, not necessarily in the rendered UI.

### Conditions Making This Scenario Worse

- Users are busy and habitually tap approve without reading.
- The app displays only **Approve/Deny** without app, session, or action context.
- Repeated rapid prompts wear down the user.
- Attackers simultaneously impersonate support staff to explain away the prompt.
- The organization lacks a **"This wasn't me"** button and response flow for strange prompts.
- The system places no cap on pending MFA challenges.
- Post-login, sessions carry broad privileges or can enroll new authenticators without strong checks.

**Never conclude that because a victim tapped approve, they intended to let the attacker in.** Tricked or distracted user decisions are part of the threat model and must be mitigated through system design.

## 5. Why Does Being Online Create Opportunity?

Being **online** raises the odds that the victim receives and answers prompts in time:

- Phones stay connected and receive pushes almost instantly.
- Users sign into multiple services simultaneously, easily mistaking a prompt for their own activity.
- Attackers can synchronize a genuine auth prompt with a **spoofed support call or chat** during the same window.
- Short-lived codes or challenges remain usable if the victim replies immediately.
- Users may be actively transferring funds, joining meetings, or opening work tools, making an unexpected prompt seem plausible.

**Being online is a timing condition, not an MFA factor.** Systems cannot treat user presence on a machine or "online" status as proof they initiated a request.

### Difference from Credential-Harvesting Phishing

A phishing email might sit unread for hours. With real-time approvals, the opportunity relies on **tight synchronization between the attacker's trigger and the victim's response**. That makes anti-spam throttling, clear action context, and session binding especially valuable.

## 6. Attack Variants to Distinguish

| Variant | What the User Sees | Main Risk | Key Controls |
| --- | --- | --- | --- |
| **MFA push fatigue** | Repeated unrequested login prompts | Tapping approve to stop interruptions | Cap pending pushes, block repeats, fraud reporting |
| **Support impersonation** | Call/message claiming "verification needed" | Obeying a bogus instruction | Policy forbidding staff from requesting login approvals, independent verification channels |
| **Spoofed prompt or approval page** | UI resembling real app/service | Entering OTPs, opening links, approving wrong actions | Verify app/origin, phishing resistance, contextual training |
| **Real-time challenge relay** | Code/number matching aligned with incoming prompt | Approving attacker's exact challenge | Origin/session binding, clear context, FIDO/WebAuthn |
| **Third-party app consent** | Dialog asking to grant app data access | Fraudulent OAuth consent, persistent tokens/rights | App vetting, scope limits, admin consent policies |
| **Fake transaction approval** | Prompt to confirm amount, recipient, or privilege change | Approving wrong operation | Transaction binding and verified payload confirmation |
| **New authenticator request** | Prompt to bind a device/key or change phone | Attacker gains persistent access | Strong step-up, alerts, factor revocation |
| **Abused admin approval** | Internal workflow request for special privileges | Improper privilege escalation | Separation of duties, verified request origin, auditing |

Every variant leverages **an approval UI or decision** to steer the user, yet **not all are strictly MFA attacks in the narrow sense**. For example, OAuth app consent is primarily **access delegation (authorization)**, not an authentication factor. Match defenses to each action type.

## 7. MFA Fatigue and "Approving Just to Stop the Noise"

**Push fatigue** occurs when repeated unwanted prompts wear down a user until they respond incorrectly out of exhaustion, confusion, or assuming a system glitch.

Design flaws that heighten risk:

- An **Approve** button far easier to tap than Deny.
- Missing explanations of **who initiated the request** or **which target device is logging in**.
- Every bad password guess or retry firing an unchecked push.
- No grouping, throttling, or suppression of consecutive attempts.
- Users unsure whether denying will lock out their own account.
- Support lacking an early-reporting channel.

### Rate-Limiting Prompts Without Creating Self-Inflicted Denial of Service

A defensive policy can:

1. Cap pending challenges per account and per authenticator.
2. Apply cooldowns or stepped-up checks after repeated denials.
3. Show **a single contextual prompt** instead of endless identical pushes.
4. Give users a **"Not me"** option to report strange requests.
5. Route suspect requests into risk checks/monitoring without constantly interrupting the user.
6. Guard against abusive lockouts: prevent attackers from permanently disabling accounts simply by spamming prompts.

Specific thresholds must be **measured and tested**, as no universal number fits every service. Tech-support flows for locked users must also preserve MFA strength, avoiding an "IT turns MFA off on request" bypass.

## 8. Support Impersonation and Context Manipulation

A scammer may call or message right as a victim receives a push, posing as IT or customer support. They claim the prompt is a security check, account sync, system update, or required step to keep working.

**Risk indicators** are behavioral patterns rather than one fixed phrase:

- The contact **triggers an approval the user never initiated**.
- The contact creates time pressure or threatens account suspension.
- The contact asks for OTPs, number-matching digits, recovery codes, or PIN entry on an unverified site.
- The contact discourages verifying via official support channels.
- Prompts appear while the user **is not logging in, switching devices, or changing security settings**.

### Safe Rule for Users

**Never approve a login prompt you did not deliberately initiate.** If someone claiming to be support asks for approval, end the conversation and **open a known official support channel yourself**. Never use phone numbers or links supplied by the suspect contact to verify them.

Legitimate support staff also need training: they must never ask users to **approve a login on their behalf**, read out OTPs, or share recovery codes. Risky account-recovery steps must follow **verified, logged, role-scoped procedures**.

## 9. What Does Number Matching Solve, and What Does It Not?

**Number matching** changes the interaction from "tap Approve" to "compare/select the number shown on your active login screen." It prevents blind taps when no legitimate login screen sits in front of the user.

Legitimate flow example:

1. User **deliberately starts** signing in on a verified service page.
2. The page displays a short challenge number for **that user's session**.
3. The authenticator asks the user to match or select the corresponding value.
4. User proceeds only while **looking directly at the login session they started**.

### Benefits

- Cuts accidental taps on unexpected push prompts.
- Forces the user to cross-check their active task.
- Helps disambiguate overlapping requests in normal use.
- Pairs well with app names, device info, and context.

### Limitations

Number matching **does not prove the website's origin is genuine**. If a victim is interacting with a spoofed site or talking directly with a scammer, they can be coached into entering or selecting **the exact number from the attacker-initiated session**. Thus number matching is a **push-fatigue mitigation**, not automatically **protocol-level phishing resistance**.

**Rule:** ask "did I just start signing into the real service?" **before** even matching numbers. Never share displayed numbers with outside callers.

## 10. Authentication, App Consent, and Transaction Approval Are Distinct

One major design error is using a generic **Approve** button without clarifying what it authorizes.

### A. Login Authentication Approval

Completes **an authentication event** and may issue a session. Systems must bind responses to account, challenge, session, expiry, and authenticator.

### B. App Permission Consent

A dialog may ask the user to let a third-party app read mail, files, or profiles. This is an **authorization decision**. Attackers can use fake apps or misleading descriptions to obtain **user-consented access**, even if initial login used strong MFA.

Display and verify: **app name/publisher, exact permissions (scopes), accessed data, grant duration, revocation options, and request origin**. For sensitive scopes, enforce allowlists or independent admin approval.

### C. Sensitive Transaction or Action Approval

Examples: confirming money transfers, adding payees, transferring resource ownership, or granting admin roles. Approvals must bind to **exact transaction details**, not a generic login prompt.

| Approval Type | What Must Bind to Response | Additional Controls |
| --- | --- | --- |
| **Login** | Challenge, account, session, service | Valid authenticator, timeout, anti-replay, phishing resistance |
| **App consent** | App, scopes, granter, purpose | App review, consent policies, token limits, grant revocation |
| **Transaction** | Action type, destination, amount, or modified data | Transaction binding, fraud controls, limits, separation of duties |
| **Security factor change** | Change type, old/new authenticators, identity | Step-up, alerts, recovery controls, session revocation |

**Strong authentication does not mean the user consented to a specific transaction.** Even after strong login, users can still be tricked into approving bad transfers or dangerous app grants.

## 11. Phishing Resistance: Why FIDO/WebAuthn Differs from Push and OTP

OTPs and push approvals can be abused in real-time social engineering because users can read out codes or answer prompts initiated by someone else.

In **FIDO2/WebAuthn**, the authenticator uses **public-key cryptography**; login responses cryptographically bind to the **challenge, service identifier (RP ID), and origin** per protocol. A spoofed site on a different origin cannot simply capture a generic code and relay it to log in like standard OTPs.

### What This Method Improves

- No private key is typed into login forms.
- Cryptographic proof binds to the genuine service/origin.
- Users never read out an OTP a phisher can intercept.
- Supports local **user verification** via PIN/biometrics on the authenticator.
- Blocks a widespread class of password-and-OTP relay phishing.

### What It Does Not Solve Alone

- Users can still be tricked into **granting third-party app consent** after a valid sign-in.
- Malware on the endpoint can tamper with data or actions **post-authentication**.
- Stolen sessions or access tokens require dedicated **session governance**.
- Users can still be misled into **approving a real yet unintended transaction** if transaction payloads lack verification/binding.
- Weak **authenticator enrollment or account recovery flows** can act as bypass paths.

Hence, **phishing-resistant MFA** should be prioritized for high-privilege accounts, paired with **authorization controls, transaction binding, and session security**.

## 12. Designing Approval Prompts to Reduce Confusion

A safe approval screen should concisely answer:

1. **Action type:** login, add device, authorize app, transfer funds, or change privileges.
2. **Requesting service/app:** verified name, not an unvalidated client-supplied string.
3. **Time and related session:** did the user just trigger this request?
4. **Meaningful target details:** e.g., payee account, app scopes, or admin environment.
5. **Safe exits:** deny, report "this wasn't me," and reach official support.

### UI Design Principles

- **Never pre-select accept** on unreviewed requests.
- **Never show vague prompts** with just "Yes/No" and no action details.
- **Avoid threatening phrasing** pressuring consent to prevent lockout.
- **Never render initiator-supplied text as if the service verified it.**
- **Keep sensitive details out of push previews**, especially lock-screen text.
- **Allow rapid reporting of unfamiliar prompts** without entering codes or interacting further with the suspicious page.
- **Throttle repeated prompt bursts**, tuned per account, authenticator, and context.

When showing **IP or location**, label them *approximate* or *network info* where fitting; never treat them as absolute physical proof. VPNs and corporate gateways skew geolocation.

### Overlapping Prompts Problem

When multiple prompts arrive, interfaces must prevent confusion over **which prompt matches which session**. Manage challenge IDs/sequences and cap concurrent pending prompts so stale prompts cannot be accepted after the user moves on.

## 13. Server-Side Controls: Do Not Push All Responsibility onto Users

Telling users "just don't click by mistake" is inadequate. Designers must curb how fraudulent requests form and limit their impact.

| Control Layer | Measures | Threats Mitigated |
| --- | --- | --- |
| **Primary auth** | Password security, retry limits, credential-stuffing detection | Attacker with password easily firing MFA prompts |
| **Challenge issuance** | Request caps, cooldowns, timeouts, nonces, anti-replay | Push bombing, duplicate/replayed challenges |
| **Session binding** | Tie challenge to exact login attempt and outcome | Applying an approval to another session |
| **Authenticator** | Number matching, user verification, FIDO/WebAuthn where fit | Accidental approval, phishing/relay |
| **Action approval** | Show details and bind transactions/permissions | Accidental app consent or transaction approval |
| **Risk evaluation** | Track device/network/session, step up on anomalies | Repeated suspicious attempts |
| **Session governance** | Token lifetimes, scope limits, session/refresh revocation | Post-session-hijack impact |
| **Factor management** | Step-up for MFA edits, alerts, auditing | Persistent access via rogue enrollment |
| **Recovery** | Strong recovery flows, no unconditional support overrides | MFA bypasses |
| **Monitoring** | Detect prompt bursts, denials, "not me" reports | Unnoticed ongoing incidents |

### Binding Outcomes to Exact Challenges

Authentication systems must ensure **approval responses apply strictly to the issued challenge, within its lifetime, for the exact account/session/action**. Otherwise, a valid approval can be misapplied or replayed elsewhere.

Users cannot fix missing server-side binding by squinting at their screen. That responsibility rests with the service and authenticator implementation.

### Anti-Spam Without Self-Inflicted Denial of Service

Throttling pushes can be abused by attackers to cause **denial of service** against valid users. Combine:

- Multi-dimensional rate limiting, not strictly by IP.
- Pattern detection routing suspect challenges into enhanced verification rather than permanently blocking users.
- Access-recovery flows **that do not weaken MFA**.
- Security alerts on high denials or user fraud reports.
- Testing impact on users who legitimately sign in frequently.

The goal is **curbing attacks** without turning defenses into a mass account-lockout tool.

## 14. Detection Signals in Logs and Monitoring

For effective alerting, capture **who initiated, when, why, which device received it, and the result**, without necessarily storing full notification text or sensitive personal data.

| Signal | Investigative Meaning | Limitation |
| --- | --- | --- |
| Many MFA challenges on one account quickly | Push bombing or user technical error | Does not prove attack alone |
| Repeated **Deny / Not me** | User seeing unwanted requests | Inspect source and context |
| Approval following denials or expirations | Possible approval fatigue | Could be recovering from a legitimate slip |
| Requests from unseen networks/devices | Anomalous login origin | IPs/locations change legitimately |
| Approval without matching user login session | Suspect unintended prompt | Requires proper session correlation; users own multiple devices |
| Authenticator-add approval after odd login | Risk of persistent unauthorized access | Must audit privileges and enrollment flow |
| Consent granted to unfamiliar app | Consent-phishing risk | Not every new app is malicious |
| Immediate factor/recovery change post-login | Indicator of persistent takeover | Can be legitimate activity |
| User report immediately after push | Early-detection signal | Needs reliable intake and triage |

### Recommended Event Fields

A minimal log record can include:

- **event_id/request_id** revealing no secrets.
- **Timestamps** issued/completed, and outcome (approved/denied/expired).
- **Request type**: login, step-up, add authenticator, app/permission, transaction.
- **Account** under policy-compliant protected identifier.
- **Authenticator** used (logical ID/method type), never storing secret keys.
- **Login source** and sanitized context with bounded accuracy notes.
- **Session/challenge correlation ID** matching results to exact prompts.
- **Risk indicators** and approved reason codes without exposing excessive PII.
- **Follow-up action**: session issued, denied, revoked, temporarily held, alerted.

**Never log OTPs, PINs, passwords, TOTP seeds, recovery codes, or private keys.** IP/location histories can also qualify as personal data needing retention and access controls.

## 15. Response Workflow When Users Receive Unexpected Approvals

An approval request the user **did not initiate** should be treated as actionable even before they tap Approve.

### What Should Users Do?

1. **Do not approve** unfamiliar prompts; tap **Deny / Not me** in the official authenticator if available.
2. **Never read out OTPs, number-matching digits, or recovery codes** to any caller or texter.
3. **Never open links** inside suspicious alerts; launch known apps or bookmarks directly.
4. Amid repeated pushes, **report immediately via official security/support channels**; never approve just to silence alerts.
5. From a trusted device/channel, **inspect login activity and enrolled devices**.
6. If password exposure is suspected, **change passwords** and check other accounts reusing them.
7. If approved by mistake, **treat as potential compromise** and trigger response procedures rather than merely dismissing the notification.

Accidental approval **does not guarantee** attackers gained access in every architecture, yet always warrants inspecting sessions and subsequent actions.

### What Should Security Teams Do?

- Identify **request_id, challenge type, outcome, timestamps, and login attempt source**.
- Check whether **new sessions, refresh tokens, or permissions** were minted after the response.
- If takeover is suspected, **revoke related sessions and tokens**, and consider temporary locks or credential resets per policy.
- Inspect **new authenticators, recovery numbers, alternate sign-in methods, OAuth grants**, and recent privilege edits.
- Audit post-login actions: data reads/exports, sent mail, minted tokens, payee edits, forwarding rules, policy changes.
- Block ongoing attempts and check if peer accounts face the same campaign.
- Preserve investigation evidence **without pasting secrets into tickets or chats**.
- Once scoped, restore access using sufficiently strong verification.

**Changing passwords alone may be insufficient** if attackers already hold session tokens, refresh tokens, or newly enrolled authenticators. Audit the full post-login lifecycle.

## 16. Recovery and Support: Do Not Open New Bypass Paths

Attackers may keep impersonating support as victims report incidents: "To cancel that request, approve one more prompt" or "I'll turn MFA off for you." Poorly controlled support can turn an initial probe into full takeover.

### Support Desk Principles

- **Never ask users to approve a login prompt they did not initiate.**
- **Never ask for passwords, OTPs, PINs, or recovery codes** over phone/chat.
- **Never disable MFA merely because a caller knows easy personal details.**
- Verify identity using **organizationally approved recovery workflows** matched to risk.
- Separate **change requesters** from **approvers** for high privileges where needed.
- Send notifications on authenticator additions/removals or recovery-channel changes.
- Log edits with actor identity, timestamp, scope, and reason.
- Revoke or restrict suspect sessions **before** restoring access when risk warrants.

### Backup Authenticators

Enrolled backup security keys or alternate methods help users when a phone is lost. **Single-use recovery codes** can also help, provided they are stored safely and marked consumed/revoked properly.

**Recovery is not itself MFA.** It is a privileged access-restoration flow that becomes the system's weakest point if identity proofing there falls far below normal login standards.

## 17. Accessibility and Safe User Experience

Effective defense never blames users by default when they are bombarded or manipulated.

Key UX questions:

- Are prompts **clear enough to spot uninitiated requests**?
- Can users with visual, motor, or assistive-tech needs **safely deny** prompts?
- Are repetitive prompts or noisy steps training users to click habitually?
- Upon denying, do users know **what happens next** and where to seek help?
- Are safe alternatives available for users without smartphones or unable to use specific biometrics?
- Do approval alerts avoid leaking **sensitive personal info on lock screens**?
- During outages, do safe support paths avoid relaxing authentication?
- Are prompts across different services visually distinct enough to avoid confusion?

**Usability and security are not mutually exclusive.** Fewer, well-timed prompts with clear action text and easy "report unfamiliar prompt" controls reduce both errors and support costs.

## 18. Practice Scenarios for Threat Modeling

### Scenario A — User in an Online Meeting

An employee is not signing into anything yet receives an approval prompt on their phone. While screen-sharing, they assume it is background sign-in sync.

**Analysis:** this can be a genuine service prompt triggered by a fraudulent login attempt. The user should deny and report. Security teams must check for leaked passwords, push bursts, and whether any session issued.

### Scenario B — Repeated Consecutive Prompts

An account receives a barrage of prompts in minutes; after repeated denials, the user taps approve to silence the phone.

**Analysis:** **push fatigue** pattern. Deploy rate limits/cooldowns, "Not me" reporting, alerting on approvals following denials, inspect new sessions, and rotate leaked credentials.

### Scenario C — Impersonating Support Staff

An online user receives a call claiming to be IT support just as an MFA approval prompt pops up.

**Analysis:** social pretext creating false context. Enforce independent support verification channels, forbid staff from requesting proxy approvals, inspect challenge origins, and audit the account if approved.

### Scenario D — Number Matching Still Tricked

A user sits on a fake login site and gets coached to select the matching number inside their authenticator.

**Analysis:** number matching stops blind taps yet **cannot verify page origin**. Origin-bound FIDO/WebAuthn defeats this common relay class; pair with spoofed-site awareness and recovery protection.

### Scenario E — App Consent Dialog

An employee signs in with genuine MFA, then hits a dialog asking to let an unapproved app read mail and docs.

**Analysis:** primarily **consent phishing**, not MFA push bombing. Govern OAuth consent, scopes, and tokens/grants; strong initial login MFA **does not prevent harmful consent decisions**.

### Scenario F — Approving a Payee Change

A phone alert says only "Confirm transaction" without showing recipient or amount. The user assumes it is a login check.

**Analysis:** missing **transaction binding** and meaningful payload display. Transaction approvals must show target, value, and action type so users reject unintended edits.

### Scenario G — Approving a New Device

Following an unusual sign-in, security history shows a new authenticator added to the account.

**Analysis:** persistent-access risk. Audit enrollment checks, revoke rogue authenticators, kill sessions/refresh tokens, review recovery options, and inspect post-login activity.

### Scenario H — User Proactively Denies Repeatedly

An employee spots three unrequested prompts and denies all three; monitoring alerts on high failure rate.

**Analysis:** this represents **correct defensive action** by the user. Never penalize or permanently lock them merely for denying rogue prompts. Support account hardening, trace the login source, and prevent lockout-DoS abuse.

## 19. Testing Controls Before Deployment

Test scenarios should use **simulated environments, test accounts, and non-sensitive data**—never run live phishing or push campaigns against real users without an approved program.

| Test | Expected Outcome |
| --- | --- |
| Challenge appears without user login | User can deny/report; no session issued |
| Consecutive MFA prompts | Reasonable caps/cooldowns; alerts fire, no infinite spam |
| Expired challenge approved late | No access granted |
| Challenge response replayed | Cannot be reused to mint sessions |
| Approval for session A challenge | Cannot authorize session B |
| Denied request | Never transitions to success state |
| Number matching mismatch | Approval fails |
| Number matching matches yet uninitiated | Guidance to deny; origin/phishing controls evaluated separately |
| Unfamiliar app consent dialog | Displays full app/scopes; follows approval policy |
| Transaction approval request | Binds exact transaction details to response |
| Adding new authenticator | Enforces strong verification, alerts, and auditing |
| Repeated "Not me" reports | Investigates/mitigates risk without punishing user |
| User approved by mistake | Workflow exists to revoke sessions/tokens and audit new factors |
| Risk engine unavailable | Mandatory MFA is not silently skipped |
| Lost device or accessibility need | Safe recovery/alternative exists |
| FIDO/WebAuthn sign-in | Challenge and origin/RP ID validated properly |
| Request tracking logs | Contains correlation IDs; stores zero OTPs/PINs/secrets |

### Effectiveness Metrics

- **Accidental approval rate** in approved safe simulations.
- **Prompt frequency** and "Not me" report rate.
- **Anomalies caught before session issuance**.
- **False-positive rate** affecting legitimate users.
- **Time to revoke** rogue sessions and authenticators post-incident.
- **Evidence reproducibility:** `request_id`, outcome, policy, and token state.
- **Success rate** of safe legitimate fallback/recovery paths.

Never measure success solely by **how often users tap Deny**: if the system floods users with prompts, rising denials may actually indicate poor defense and UX.

## 20. Threat Model and Acceptance Checklist

- [ ] Distinguished **genuine attacker-triggered prompts** from **spoofed UIs**.
- [ ] Separated **login**, **app consent**, **transaction approval**, and **authenticator enrollment**.
- [ ] Each challenge validates **scope, expiry, state, and session/account binding**.
- [ ] Expired, denied, or consumed responses never grant access.
- [ ] Infinite push storms blocked; anti-spam and anti-DoS balanced.
- [ ] Users see clear context plus **Deny / Not me** options.
- [ ] Number matching used accurately without claiming full phishing immunity.
- [ ] High-risk accounts prioritize **phishing-resistant MFA** where fitting.
- [ ] Permission or transaction approvals display **exact granted/confirmed details**.
- [ ] Factor changes, recovery, and high privileges enforce **step-up** per policy.
- [ ] Support staff never ask users to read OTPs or approve logins on their behalf.
- [ ] Monitoring tracks prompt bursts/denials/anomalous approvals without relying solely on IP/location.
- [ ] Teams can **revoke sessions, refresh tokens, app grants, and rogue authenticators**.
- [ ] Logs retain investigative metadata without storing passwords, OTPs, or private keys.
- [ ] Denials, lost devices, accessibility, and recovery do not open weaker bypasses.
- [ ] Tested **success, denial, expiry, replay, wrong-session, system-error, and incident-response** cases.
- [ ] Security decisions do not rest solely on human memory and attention.

## 21. Self-Assessment Exercises

**Exercise 1 — Real or fake request?** A user sees a push inside their official authenticator app without logging in. Can the request be technically real? Why must it still be denied?

**Exercise 2 — Push fatigue prerequisites.** An attacker wants to flood an account with MFA prompts. Identify typical prerequisites and primary-auth defenses to reduce that ability.

**Exercise 3 — Trust boundaries.** Diagram user, identity service, authenticator, login session, and attacker. Mark where a response gets mistaken for genuine owner consent.

**Exercise 4 — Number matching.** Why does selecting matching digits reduce blind tapping? In a scenario where the victim interacts with a spoofed site, what limit remains?

**Exercise 5 — Phishing resistance.** Compare TOTP, push number matching, and FIDO/WebAuthn on real-time relay vulnerability. Explain **origin binding**.

**Exercise 6 — Consent phishing.** Someone logs in with strong MFA yet clicks allow for a strange app to read mail. Is this an MFA factor failure? Which rights/tokens require review?

**Exercise 7 — Transaction binding.** A dialog asks only "Agree?" before changing a bank payout account. Propose minimum displayed info and approval-binding conditions.

**Exercise 8 — Monitoring.** Logs show 12 pushes in minutes—11 denied, the last approved. List three investigation steps before concluding account compromise.

**Exercise 9 — Recovery.** A user accidentally approved a strange prompt and then changed their password. Which other factors or sessions still require inspection and revocation?

**Exercise 10 — Support policy.** Someone claiming to be IT tells an employee to tap Accept to "clear an MFA error." Write three rules helping staff verify and report via independent channels.

**Exercise 11 — Anti-DoS.** If repeated denials immediately lock accounts, what can attackers exploit? Design a balanced response protecting both security and availability.

**Exercise 12 — Testing.** Propose a test matrix covering **pending, approved, denied, expired**, plus cross-session responses. Which access decision should each state produce?

### Quick Self-Check Hints

- **Genuine app pushes can still stem from fraudulent triggers.** If uninitiated, never approve.
- **Number matching** improves UX and cuts fatigue without replacing **phishing-resistant origin binding**.
- **App consent or transaction approvals** can be tricked even after strong login MFA.
- **Post-mistake response** must inspect sessions, tokens, authenticators, and grants—not stop at password rotation.
- **Clear prompts, throttling, monitoring, and reporting channels** are system design duties, not solely user burdens.

## 22. Summary

Abusing **fake approval requests while the victim is online** exploits the gap between a **technically valid response** and **genuine owner intent**. Prompts can come from the real service for a fraudulent login, or from spoofed interfaces tricking consent or dangerous actions.

To mitigate risk, combine:

- **Phishing-resistant MFA** matched to account sensitivity, especially for admin privileges.
- **Prompt throttling** and challenge/session binding to defeat spam, replay, and session confusion.
- **Action-explicit interfaces** with deny/report controls and zero coercion.
- **Binding transaction payloads and app scopes** rather than vague approval buttons.
- **Protected enrollment, recovery, sessions, and tokens** to contain accidental approvals.
- **Evidence-based monitoring and response**, not guesswork or IP/location alone.

A secure system asks not merely **"Did the user tap Approve?"**, but proves **"Is this request valid, bound to the exact identity–session–action, and backed by enough context to trust the approval?"** That is the core of modeling and defending real-time approval abuse.

### Further Reading

- **NIST Digital Identity Guidelines (SP 800-63B):** authenticators, authentication assurance, phishing resistance, and session management.
- **OWASP Multifactor Authentication Cheat Sheet:** authentication factors, push notifications, bypass/recovery, and risk controls.
- **FIDO Alliance / W3C WebAuthn:** public-key authentication, service binding, user presence, and user verification.
- **OWASP Authentication Cheat Sheet:** reauthentication, anomalous logins, and authentication lifecycle.
- **Organizational incident response and access governance guides:** session/token revocation, app-permission audits, and identity recovery.

When applying to real products, consult **current versions** of standards and docs, test on authorized data and environments, and never treat a single control as sufficient to eliminate every approval-abuse path.
