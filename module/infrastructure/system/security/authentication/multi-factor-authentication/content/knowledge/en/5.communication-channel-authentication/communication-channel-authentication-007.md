# Distinguishing Primary Channel, Out-of-Band Channel, and Binding Authentication Requests

## 1. Why do two communication channels not automatically create a secure authentication?

A user signs in on a computer, then receives a code on a phone. It looks like two independent channels, yet what happens if an attacker opens **another sign-in session** and tricks the user into entering the code into that session? Or the user is not signing in at all while their phone repeatedly pops up **"Approve?"**, until they accidentally tap agree?

Both cases highlight three problems that must be solved together:

1. **Distinguishing primary and out-of-band channels:** which party exchanges what data, with whom, and across which trust boundaries?
2. **Binding the authentication request:** the code or approval on the secondary channel must correspond to the **exact pending request** on the primary channel, not an arbitrary request.
3. **Controlling identity, presence, and context:** the user must actively participate; the authenticator must be enrolled and verified; the verifier must enforce expiration, single-use, and attempt limits.

This lesson belongs to the **Communication Channel Authentication** chapter of module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, aimed at **understanding the essence of multi-factor authentication and related factors**. It covers **general security** knowledge, independent of programming language, mobile platform, or specific identity provider.

> **Opening conclusion:** An out-of-band (**OOB**) channel is not simply "a message going to a phone." It is a **secondary authentication flow** holding a trust relationship with the verifier, bound to the exact request on the primary channel. Using OOB does not automatically confer phishing resistance.

## 2. Learning objectives

After this lesson, you will be able to:

- Identify **primary channel**, **secondary/OOB channel**, **claimant**, **verifier**, and **authenticator**.
- Distinguish **communication channels** from **devices**, **authentication factors**, **login sessions**, and **applications**.
- Diagram and analyze both OOB directions: **code moving secondary → primary** and **code moving primary → secondary**.
- Explain why **merely tapping Approve** or comparing numbers and tapping Yes does not meet NIST's current OOB model.
- Design bindings across **account – request – authenticator – purpose – expiration – single-use**.
- Identify threats including phishing relay, MFA fatigue, session mix-up, SIM swap, replay, and weak recovery paths.
- Distinguish SMS OOB, push, locally generated TOTP, email codes, and FIDO2/WebAuthn.
- Propose practical controls and test cases for an MFA system using multiple channels.

## 3. Terminology: primary channel, out-of-band channel, and participants

| Term | Meaning | Example |
|---|---|---|
| **Claimant** | Person or entity claiming the right to authenticate | Person opening the employee portal |
| **Verifier** | System verifying authentication evidence and deciding outcomes | Service's login system or IdP |
| **Primary channel** | Channel where the login session/authentication request takes place | Browser communicating with verifier over HTTPS |
| **Secondary/OOB channel** | Separate channel between verifier and registered authenticator to deliver or return a challenge | Authenticator app talking to verifier over a protected channel |
| **OOB authenticator** | Device/authentication method individually identifiable by verifier and reachable over secondary channel | Cryptographically key-bound push app, or restricted PSTN SMS/voice mechanism |
| **Challenge/OOB secret** | Short-lived value tying activity across the two channels | Random number shown in browser, entered on authenticator device |
| **Authentication request** | A specific request requiring proof of authenticator control | Sign-in to Account A in browser session X |
| **Session** | State established after successful authentication | App session cookie, IdP session |

Do not confuse "primary channel" with **password**, "secondary channel" with **phone**, or "two channels" with **two factors**. Channels are **communication paths**. Authentication factors are evidence categories such as something you know, something you have, or biometrics; devices are where authenticators can reside.

### Overall diagram

~~~mermaid
flowchart LR
    U["User"] -->|"Sign-in action"| B["Browser / Session A"]
    B <-->|"PRIMARY CHANNEL"| V["Verifier"]
    U -->|"Actively transfers challenge"| D["Registered Authenticator"]
    D <-->|"OUT-OF-BAND CHANNEL"| V
    V --> R{"Right account, request,<br/>authenticator, expiration?"}
    R -- No --> N["Reject"]
    R -- Yes --> C["Consume challenge<br/>and complete Session A"]
~~~

**Verification happens at the verifier:** having a phone display a code or a user tap a button is not enough. The verifier must know which **authenticator** sent the reply and which **login request** it belongs to.

## 4. Must the two channels reside on two different devices?

**No.** Under NIST SP 800-63B-4, the OOB channel must be **separate from the primary channel**, yet both channels may terminate on the **same physical device** provided the device does not automatically leak information between them **without user participation**.

Examples:

- **Two devices:** user signs in on a laptop; an authenticator app on a phone receives the challenge over a separate channel.
- **One device:** user signs in via a mobile browser and opens a separate authenticator app linked to the verifier to handle the challenge. Channel separation, authenticator authentication, and genuine user participation must still be verified.
- **Insufficient:** opening two tabs in the same browser sharing one cookie, then calling the second tab "out-of-band"; fails to show an independent authenticator or protected secondary channel.

**Channel separation does not mean separating all risks.** A device compromised at the OS level can affect both the browser and the authenticator app. For high-risk resources, consider device protection, app attestation, authenticator activation factors, and appropriate phishing-resistant methods.

## 5. Two models for transferring challenges between channels

### 5.1. Model A — From secondary channel to primary channel

The verifier generates a short-lived secret and sends it to the authenticator over the secondary channel; the user reads the code there and enters it into the open sign-in session on the primary channel.

~~~mermaid
sequenceDiagram
    participant U as User
    participant P as Browser (primary)
    participant V as Verifier
    participant O as Authenticator (out-of-band)
    U->>P: Sign-in request
    P->>V: Start request R1
    V->>V: Generate short-lived code for R1
    V->>O: Send code over secondary channel
    O-->>U: Display code
    U->>P: Enter code into request R1
    P->>V: Submit code with R1 context
    V->>V: Check exact match, unexpired, unused, and exact R1
    V-->>P: Success or rejection
~~~

Obvious example: **SMS code sent to a registered number and typed into a login page**. However, SMS/voice over telephone networks (PSTN) is a **restricted authenticator** due to SIM swap, number porting, and channel hijacking risks. It is also **not resistant to real-time phishing**: users can be tricked into entering the code on a fake site so attackers relay it to the real site.

### 5.2. Model B — From primary channel to secondary channel

The verifier creates a challenge and displays it on the active sign-in screen; the user **actively transfers that value** to the authenticator, and the authenticator returns it over the authenticated secondary channel.

~~~mermaid
sequenceDiagram
    participant U as User
    participant P as Browser (primary)
    participant V as Verifier
    participant O as Authenticator App (out-of-band)
    U->>P: Sign-in request
    P->>V: Start request R2
    V-->>P: Display short-lived challenge for R2
    P-->>U: Display number or QR code
    U->>O: Enter number or scan R2 challenge
    O->>V: Return challenge over separate authenticated channel
    V->>V: Verify authenticator and R2 binding
    V-->>P: Success or rejection
~~~

Example: browser shows **a random number**, and the user enters **that number into the phone authenticator app**. Another design uses a QR code containing only a short-lived challenge and verified routing info; the app reads it and replies to the verifier over a protected channel.

**QR codes do not create security by themselves.** Check the issuing source, challenge data, destination, single-use property, and linkage to the sign-in request. A malicious QR can direct users to a fake site; scanning a QR is not automatically proof of phishing resistance.

## 6. Why is "just tapping Approve" not enough?

A simple push design works like this:

1. Someone knows the account's password.
2. They request sign-in, triggering a push on the account owner's phone.
3. The phone shows **Approve/Deny** buttons without requiring the user to transfer a challenge from the active sign-in session.
4. The owner might mis-tap, or tap after being bombarded with annoying alerts (*MFA fatigue*).

**NIST SP 800-63B-4 no longer accepts** OOB methods that merely **compare a secret shown on both channels and tap Approve/Yes**, because users can approve without actually comparing. In the current model, when completion is an **approval on the secondary channel**, the authenticator must receive a **value transferred by the user from the primary channel** and return it over the secondary channel to bind to the exact request.

This requires clear distinction:

| Interface | Does user actively transfer challenge? | Assessment |
|---|---|---|
| Push with only `Approve` / `Deny` | No | Vulnerable to push fatigue; does not meet OOB requirement above |
| Both screens show same number, just tap `Yes` | Does not actually transfer code | No longer an accepted OOB approach under NIST |
| Phone shows list of three numbers, user picks matching one | Only picks from small list | Does not replace secret transfer under current requirement |
| Web shows random number, user **types number** into authenticator | Yes | Can bind request if verifier enforces all other conditions |
| Web shows QR, user actively scans with registered authenticator | Yes, depending on protocol/design | Must verify exact session, app, and response channel |

**Number matching** per CISA best practices helps cut push fatigue when users type a number from the login screen into the app. However, it is **not phishing-resistant authentication proof** like cryptographic mechanisms bound to service origin. Never claim every "number match" style achieves the same assurance level.

## 7. Three types of binding commonly confused

The word "binding" has multiple meanings. Name the right target:

| Binding type | Question | Example |
|---|---|---|
| **Authenticator binding** | Which phone/app/key is enrolled for Account A? | Enrolling a device with a distinct identifying key, verifying the enrollee |
| **Request/channel binding** | Is the device approval for **session R1**, not R2? | Transferring a short-lived challenge between primary and OOB channels |
| **Transaction binding** | **Which transaction**, amount, or recipient is the user confirming? | Challenge tied to changing a clearly displayed beneficiary |
| **Verifier-name/origin binding** | Does the authenticator respond to the **exact origin/verifier identity**? | FIDO2/WebAuthn, not merely re-typing an OTP |

**Do not equate request binding with verifier-name binding.** An OOB code can bind cleanly to session R1 on the real server yet still be relayed by an impersonator in real-time phishing. That is why NIST classifies **OOB authentication as not phishing-resistant**.

### Example to distinguish

A fake site opens session R2 on the real service, then shows the victim a prompt resembling legitimate login. If the victim transfers R2's exact code as instructed by the fake site, the real verifier may authenticate **attacker-controlled R2**. Challenge binding limits confusion and blind taps, yet **does not prove the user is interacting with the legitimate site**.

Phishing-resistant cryptographic methods need mechanisms like **verifier-name binding** or appropriate channel binding, not just making an OOB code single-use.

## 8. Minimum data contract for an OOB request

The verifier should maintain a consistent request record. This is a **conceptual model**, not a mandatory protocol format:

| Field | Role | Illustrative example |
|---|---|---|
| **request_id** | Distinguishes pending requests | `R-2026-001` (illustrative ID) |
| **account_id** | Binds to exact account | `employee-A` |
| **primary_session_id** | Ties to initiating browser session | Internal, never shown like an OTP |
| **authenticator_id** | Only registered device/method may reply | `phone-auth-02` |
| **challenge/secret** | Short-lived random challenge | Short-lived number or QR value |
| **purpose** | Separates login/recovery/action approval | `login`, `change-payee` |
| **context_digest** | Ties critical action data when needed | Protected summary of transaction |
| **created_at / expires_at** | Prevents confirmation after timeout | Defined short validity window |
| **attempt_count** | Caps failed attempts | Shared counter verifier-side |
| **status** | Only one valid outcome accepted | `pending`, `approved`, `denied`, `expired` |
| **consumed_at** | Anti-replay and auditing | Consumption timestamp or null |

Do not put `primary_session_id`, auth secrets, access tokens, or sensitive info into URLs/logs just for convenience. The sample IDs above **do not guarantee secrecy or unpredictability**.

### Acceptance decision must hold simultaneously

~~~text
An OOB authentication completes only when:
  - Account and authenticator remain valid;
  - Secondary channel authenticated the right authenticator;
  - Challenge matches the exact pending request/session;
  - Purpose, action, and context match;
  - Challenge is unexpired, not canceled/revoked, and unused;
  - Attempt count has not exceeded limit;
  - System atomically marks completion.
If any condition fails: reject and write a safe audit log.
~~~

If two requests submit or return a valid challenge at two servers concurrently, **only one** may transition to success. Never issue two sessions from one already-used OOB secret.

## 9. Lifecycle of an OOB authentication request

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Create R1
    Pending --> Dispatched: Send challenge over right channel
    Dispatched --> Approved: Valid authenticator and challenge match
    Dispatched --> Denied: User denied
    Dispatched --> Expired: Timed out
    Dispatched --> Cancelled: User cancelled / switched session
    Dispatched --> Blocked: Failed attempt limit exceeded
    Approved --> Consumed: Atomic completion with R1
    Consumed --> [*]
    Denied --> [*]
    Expired --> [*]
    Cancelled --> [*]
    Blocked --> [*]
~~~

The diagram illustrates logical states; **Approved → Consumed** should execute as an atomic decision in implementation, not two separate steps allowing multiple requests to be granted access.

### Control principles

- **Single-use:** a completed challenge must never be reused.
- **Expiration:** NIST requires OOB authentication to complete within **no more than 10 minutes**; systems may pick shorter limits suited to needs and risk.
- **Code strength:** NIST requires a random secret of at least **6 decimal digits or equivalent**, using an approved random generator.
- **Rate limiting:** for secrets under 64 bits, consecutive failed attempts must be capped; **issuing a new code must not reset failed attempt counts**.
- **Push limits:** avoid endless alerts when multiple requests fail or are denied.
- **Invalidate old requests:** when replacing a challenge or canceling a session, clarify which challenge stays valid and revoke stale ones.
- **Recovery path:** users losing a device need a protected mechanism, never a "quick fix" via a weaker auth path.

*Note:* The requirements above are summarized from [NIST SP 800-63B-4, Out-of-Band Devices/Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/). Do not treat 10 minutes as optimal for every system.

## 10. Distinguishing OOB from SMS, TOTP, email, and passkeys

**A method's name or device count is not enough to call it OOB.** Look at how verifier and authenticator communicate.

| Mechanism | Secondary OOB channel with verifier? | Meaning and limitations |
|---|---|---|
| **SMS OTP** to registered number | Can be OOB over telephone network | PSTN is a **restricted** method; SIM swap, porting, code phishing risks |
| **Voice call OTP** | Can be OOB over PSTN | Call routing/forwarding and social engineering risks |
| **Device-bound app push, protected channel, challenge transfer** | Can satisfy OOB if conditions met | Needs device auth, request binding, expiration, and fatigue limits |
| **Push asking only Approve/Deny** | Has secondary channel, lacks current NIST OOB requirement | Easy mis-approval; missing challenge transfer between channels |
| **Offline-generated TOTP in app** | **Not OOB** under this definition | Codes computed separately at authenticator and verifier; no secondary challenge channel during auth |
| **Email OTP** | **Not permitted by NIST as OOB authentication** | Email may verify addresses or assist certain recovery mechanisms; not compliant OOB MFA |
| **Passkey/FIDO2/WebAuthn** | Not OOB by default; cryptographic authentication | Can support phishing resistance via service-origin binding; device/UV rules depend on config |
| **Cross-device QR login** | **Protocol-dependent** | QR is merely a data transport; may be OOB or part of another cryptographic protocol |

Two common false claims:

- "The TOTP app lives on a phone so it's definitely an **out-of-band channel**." False: TOTP generates codes offline; it is not an OOB challenge flow sent by the verifier over a secondary channel.
- "Email and the website are two different apps so email OTP definitely counts as OOB." False under **NIST SP 800-63B-4**: email **must not be used for OOB authentication**. Email address verification and recovery codes serve different purposes with their own policies.

## 11. PSTN channel limitations: SMS and voice calls

Services can use SMS/voice for OOB, yet control over receiving messages at a phone number can change without the account owner knowing.

Risks:

- **Unauthorized SIM swap or eSIM reissue:** codes go to another device.
- **Fraudulent port-out/number transfer:** number control moves to another provider.
- **Call forwarding:** voice codes can route elsewhere.
- **Recycled numbers:** a new subscriber gets an old number still linked to a service for the previous owner.
- **Phishing relay:** user types SMS OTP into fake site; attacker uses it on real site.

Therefore:

1. Do not only check **matching codes**; also evaluate subscriber/device status where feasible and risk warrants.
2. **Changing a registered number** must be treated as **binding a new authenticator**, with proportional identity verification and change authority.
3. Offer alternative methods independent of PSTN, especially for users unable to receive SMS.
4. Do not let **SMS recovery** become the weakest link for an account using a phishing-resistant security key.
5. Consider carrier account protection, SIM/number-change notifications, and secure recovery workflows.

**This is not a blanket ban on SMS MFA in all contexts.** NIST classifies PSTN OOB as a **restricted authenticator**, meaning it has restrictions and assessment requirements; suitability also depends on organization and applicable standards.

## 12. OOB codes do not automatically protect against phishing and session hijacking

A foundational point: **OOB authentication is not considered phishing-resistant by NIST**. Users can still be tricked into interacting with a fake login page and transferring challenges into an attacker-initiated session on the real service.

Three distinct risk classes:

| Risk | What is exploited? | What controls are needed? |
|---|---|---|
| **Phishing relay** | Code/challenge transferred by user into wrong session/environment | Prioritize phishing-resistant cryptographic auth for sensitive resources; educate on site recognition, protect origin |
| **MFA fatigue** | Flood of pushes causes mindless approval taps | Transfer secret from primary to OOB, rate-limit pushes, report strange requests |
| **Session hijack** | Cookie/token stolen after MFA succeeds | Session protection, token revocation, timeouts, step-up on high-risk actions |

**Request binding** helps prevent "accidental approval" or "code from wrong session," yet **does not prove** an attacker cannot stage a valid login session on the real site and lure the user through a phishing relay. Properly configured FIDO2/WebAuthn methods reduce this risk via **cryptographic binding to verifier/origin**.

For high-impact actions like **changing a payout bank account**, consider **transaction binding**, verifying transaction contents, user permissions, and auth freshness/strength; an OOB code used properly at login still does not prove approval for **every** subsequent transaction.

## 13. Practical scenario A — Laptop login, code received on phone

**Context:** Employee A logs into a portal on a laptop. The service sends an OTP to their registered phone number. A receives the code and enters it on the page.

### Correct analysis

- **Primary channel:** A's active browser sign-in session.
- **Secondary channel:** code delivery path over telephone network.
- **Authenticator:** mechanism proving control of the linked number/device.
- **Binding:** code must belong to the exact account and pending request, be unexpired, and unused.
- **Residual risks:** SIM swap, OTP relay, lost number, delayed texts, and weak reset paths.

### Verification

If someone else enters A's valid OTP into **another login request** in the system, it must not automatically succeed. If A already used the code successfully and submits it again, the verifier must reject it.

**Limitation:** SMS codes can still be tricked into relaying for an attacker-controlled session if the user is phished. For sensitive accounts, migrate to phishing-resistant methods and eliminate weak fallbacks.

## 14. Practical scenario B — Two push requests appear simultaneously

**Context:** A is legitimately signing in on a laptop and sees challenge **R1**. Simultaneously, someone else initiates request **R2** for Account A. The phone authenticator app shows two notifications.

### Good design

- Clearly display **which request is pending**, accepting responses only from an account-bound authenticator.
- Require A to **transfer R1's code** from the login screen into the app, not just tap approve on a pop-up banner.
- When the phone returns R1's code over the secondary channel, the verifier completes only **R1**, never granting R2.
- R2 has its own challenge and state; it is not auto-approved by A completing R1.
- Enforce push rate limits and provide a way to report requests A did not initiate.

**Key question:** If A accidentally transfers R2's code, **do not treat that as approval of R1**. The system must bind outcomes to the exact session and handle anomalous requests per policy.

## 15. Practical scenario C — Scanning a QR code to approve

**Context:** A web app displays a QR code requesting authentication in a registered phone app.

A **trustworthy design** must answer:

1. Was the QR generated by a **legitimate verifier** for a context-verified request?
2. Does the QR carry a **short-lived challenge** or unexpected out-of-scope URLs/actions?
3. Are **account, session, purpose, and expiration** bound to the challenge?
4. Does the phone app prove its identity/authenticator key to the verifier over a **protected secondary channel**?
5. Does the user know whether they are authenticating **login** or a **sensitive transaction**?
6. Is the QR/code **consumed once** and invalidated after completion or cancellation?

A QR pasted over by an attacker or served on a fake site can redirect to untrusted sources. **Successful scanning** does not equal a valid request, and QR codes do not inherently guarantee phishing resistance.

## 16. Practical scenario D — Same phone for browser and authenticator app

**Context:** User B opens the web login on a smartphone, then switches to an authenticator app on **that same smartphone**.

This is **not automatically wrong**. Verify whether the flows are truly separated and do not auto-leak information:

| Question | Goal |
|---|---|
| Was the app previously bound to the account? | Only a valid authenticator can reply |
| Does the app talk to the verifier over a separate protected channel? | Never treat a tab/cookie as OOB |
| Does the user actively transfer the challenge? | Reduces blind taps, binds right request |
| Does the app require appropriate unlock/user verification? | Protects actions on the device |
| Does the device show compromise or unsafe sharing? | Assess same-device risk |
| Is there an alternative method if the app/device is lost? | Ensures recovery without opening a weak path |

**Conclusion:** the decisive factor is **channel independence and control mechanisms**, not merely seeing "one phone or two phones."

## 17. Transaction binding: when successful login is still not enough

Suppose a user just passed MFA to access banking. A minute later, there is a request to change the **beneficiary account number**. Having logged in via OOB should not imply consent to **any** arbitrary beneficiary.

For sensitive operations, clarify:

- **Action:** change beneficiary, transfer funds, grant admin role, change MFA...
- **Target:** which account/application is being modified?
- **Critical values:** beneficiary, amount, permission scope... where appropriate.
- **Requester:** account, privileges, and current session.
- **Authentication basis:** method and freshness of authentication; is step-up needed?
- **Integrity:** what the user confirms must match the actual action executed.

Conceptual design example:

~~~text
Request: Confirm beneficiary change
Displayed at confirmation point:
  - Service: Sample Bank
  - Action: Change beneficiary
  - New beneficiary: [verified by user]
  - Reference request: R3
Verifier:
  - Bind challenge R3 to locked contents;
  - Require sufficiently strong/fresh authentication;
  - Reject if transaction contents change;
  - Consume outcome exactly once.
~~~

This is a **policy illustration**. Simply displaying transaction info on a secondary device does not automatically turn the mechanism into a **cryptographically assured transaction signature**. High protection against transaction tampering requires evaluating standard-compliant transaction-bound auth/signatures, devices, and threat models.

## 18. Changing devices or phone numbers: that is changing an authenticator

When users lose a phone, swap a SIM, port a number, or install an authenticator app on a new phone, they can lose their old secondary channel. Recovery paths are frequent attack targets because they can **redirect where challenges go**.

Workflows should:

1. Verify the requester **trustworthily per risk level**, not solely via a suspected compromised email/number.
2. If another previously enrolled authenticator exists, require appropriate re-authentication/step-up.
3. When all authenticators are lost, use an approved recovery mechanism with auditing and restricted support permissions.
4. Bind the new authenticator only after conditions are met; never treat **receiving a code at the new number** as proof the changer is the old owner.
5. Notify over a pre-verified channel so users detect unexpected changes.
6. Revoke old authenticators if lost/untrusted and evaluate existing sessions/tokens.
7. Log events with enough detail for investigation while **never logging challenge secrets, backup codes, or private keys**.

NIST treats changing a registered phone number for PSTN OOB as **binding a new authenticator**. Therefore, never treat "updating contact number" as an administrative edit that bypasses authentication security.

## 19. Secure design checklist for OOB systems

| Question | Acceptance condition |
|---|---|
| Are primary and secondary channels clearly defined? | Diagram and trust boundaries exist |
| Is the authenticator bound to the exact account? | Enrollment records and valid device/channel auth exist |
| Is the secondary channel protected? | Appropriate protection mechanism, not just another tab |
| Is a challenge actively transferred between channels? | Not just tapping Approve or comparing numbers and tapping Yes |
| Does the returned result bind to the exact primary request? | R1 cannot consume R2's response |
| Is the challenge short-lived and unpredictable? | Uses suitable random generator and enforces expiry |
| Are codes and approvals prevented from reuse? | Each challenge succeeds at most once |
| Are failed attempts and push counts limited? | Limits span sessions/servers; not reset when sending new codes |
| Can results still be used after session cancellation? | No; canceled/expired challenges are rejected |
| Are SMS/voice assessed as restricted authenticators? | Alternatives exist and SIM change/porting considered |
| Are email codes mislabeled as NIST-compliant OOB? | No; separate email verification/recovery from OOB auth |
| Are phishing relay and MFA fatigue tested? | Negative tests exist; support reporting anomalous prompts |
| Are post-authentication sessions protected? | Token/session revocation, timeouts, and appropriate step-up |
| Are device/number-change workflows secure? | Authenticator binding/recovery verified and audited |
| Is the single-device case handled? | Both channels separated without automatic data transfer |
| Are sensitive transactions bound? | Accurate context; cannot confirm a different transaction |
| Do logs accidentally contain OTPs, push secrets, or tokens? | Retain only minimal metadata needed for audit |

## 20. Scenario exercises

### Exercise 1 — Identifying channels

A user opens web login on a laptop, receives an SMS OTP on a phone, and types the code into the website.

**Task:** Identify the primary channel, secondary channel, verifier, authenticator, and conditions needed to ensure the code cannot be used for another request.

### Exercise 2 — Are two devices inherently secure?

A webpage and a phone both display "1234," and the user simply taps `Yes` on the phone.

**Task:** Explain why **compare + approve** fails NIST's current OOB model; propose an alternative using **active challenge transfer**.

### Exercise 3 — Two concurrent sessions

An attacker and a legitimate user simultaneously create two login requests for one account. The user intends to approve their own request.

**Task:** Propose how the verifier ensures R1's response cannot complete R2. Which state fields must be managed?

### Exercise 4 — Same device

A user logs in inside a phone browser and uses an authenticator app installed on the same device.

**Task:** What conditions allow calling these two valid channels? Why is "same device" insufficient to conclude secure or insecure?

### Exercise 5 — SMS used for recovery

An admin account signs in with a FIDO2 key yet can reset the key using only an SMS code sent to a saved number.

**Task:** Identify the weakest link, SIM swap risk, and how the recovery workflow should change.

### Exercise 6 — Transaction approval

After an SSO/MFA sign-in, the system allows changing the payout account. The user gets a "Confirm transaction" push lacking details and request binding.

**Task:** Design transaction binding and re-authentication to prevent wrong actions. Distinguish challenge binding from cryptographic transaction signatures.

### Exercise 7 — Phishing relay

A fake page asks the user to transfer a code from the login screen to the authenticator app. Transfer completes and the real service issues a session to the requester.

**Task:** Why is OOB with request binding still not phishing-resistant? Which mechanisms should be prioritized for high privileges?

### Exercise 8 — Designing tests

You need to test a service with web + push MFA in an authorized lab environment.

**Task:** Build a test suite covering: valid request, wrong request, expired code, reused code, two concurrent responses, repeated pushes, canceled request, lost device, and phone number change.

## 21. Review questions

1. What is the primary channel? What is the out-of-band channel?
2. Must the two channels reside on two different physical devices?
3. Why do two browser tabs not automatically form an OOB authenticator?
4. What is the purpose of a short-lived secret/challenge transferred between channels?
5. What are the main directions of OOB challenge transfer?
6. Does merely tapping Approve in a push meet NIST's current OOB requirement?
7. Is picking a number from a list to approve equivalent to transferring a challenge?
8. How does request/channel binding differ from authenticator binding?
9. How does transaction binding differ from request binding?
10. Why is OOB not inherently phishing-resistant?
11. Is offline-generated TOTP considered OOB?
12. May email codes be used as OOB authentication under NIST SP 800-63B-4?
13. Are SMS/voice over PSTN completely banned?
14. Why is changing a phone number a major security event?
15. When two concurrent requests use one challenge, how many may succeed?
16. May a verifier accept a single OOB code twice within 10 minutes?
17. Does a successful SSO login protect every subsequent sensitive transaction?
18. How do passkeys/WebAuthn differ from manual OOB in phishing resistance?

**Suggested answers:** (1) active auth flow vs. separate communication path to authenticator; (2) no; (3) lacks channel separation and authenticator identification; (4) binds reply to exact request; (5) secondary → primary, primary → secondary; (6) no; (7) no; (8) binding a request vs. binding a device to an account; (9) binding action/contents; (10) codes can still be relayed; (11) no under this model; (12) no, aside from email verification/recovery for different purposes; (13) no, but restricted; (14) equivalent to binding a new authenticator; (15) at most one; (16) no; (17) no; (18) can cryptographically bind proof to verifier/origin, reducing phishing relay.

## 22. Summary

The **primary channel** carries the pending login request; the **out-of-band channel** connects the verifier to a verified authenticator over an independent path. The two channels **do not have to be on two machines**, but require separation and active user participation.

The decisive point is **binding to the exact request**: the secret or challenge must be transferred between channels, match the exact account, authenticator, session, and purpose, remain unexpired, and be consumed once. A push without challenge transfer or another session misusing a reply must be rejected.

Finally, **OOB does not equal phishing resistance**. For privileged accounts, central identities, and sensitive transactions, combine phishing-resistant cryptographic methods where appropriate, session/token protection, step-up, authenticator-change governance, and recovery workflows no weaker than login mechanisms.

## References

- [NIST SP 800-63B-4 – Authenticator and Verifier Requirements, Section 3.1.3](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): primary/OOB concepts, same device, challenge transfer requirements, timeouts, rate limiting, and SMS/email limits.
- [NIST SP 800-63B-4 – Phishing Resistance](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#phishing-resistance): distinguishing OOB/manual OTP from cryptographic methods bound to the verifier.
- [CISA – Implementing Number Matching in MFA Applications](https://www.cisa.gov/sites/default/files/publications/fact-sheet-implement-number-matching-in-mfa-applications-508c.pdf): reducing push fatigue by having users enter numbers from the login screen.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): authentication factors, MFA fatigue, changing factors, and recovery workflows.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): overview of cryptographic key authentication and phishing resistance.
