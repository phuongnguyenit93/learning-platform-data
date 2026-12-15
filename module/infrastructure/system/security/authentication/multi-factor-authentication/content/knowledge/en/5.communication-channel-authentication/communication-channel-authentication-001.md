# OTP via SMS and Voice Calls: How It Works and Its Risks

> **Chapter:** Communication Channel Authentication  
> **Learning Scope:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — understanding the essence of multi-factor authentication (MFA) and related factors. This is **general information security** knowledge, not tied to any specific programming language, operating system, or service provider.

## 1. The problem: an OTP code exists, yet the account can still be taken over

A customer logs into a service and is asked to enter a six-digit code sent via SMS. One day, they stop receiving messages even though their phone still works over Wi-Fi. A few minutes later, an unfamiliar sign-in occurs on their account. Upon checking, the customer discovers their phone number was transferred to another SIM without their request.

In another situation, someone receives a call claiming to be support. An automated voice reads a genuine OTP code; the caller asks them to read the code back to "verify identity." The user thinks they are dealing with the service, while the code is actually being used to complete a sign-in session initiated by someone else.

Both situations show that **a single-use code does not mean the delivery channel cannot be compromised**. For SMS and voice calls, trustworthiness depends on **the registered phone number, the mobile carrier, the receiving device, the number-change workflow, the delivery system, and how the user verifies the sign-in request**.

This lesson explains the authentication mechanism over SMS/voice calls and evaluates the risks of the **communication channel** itself. It does not go deep into HOTP/TOTP algorithms because OTPs sent over telephone networks are typically **issued by the service**, rather than codes computed locally by an app from a secret key and a clock.

### After this lesson, you will be able to

- Describe the flow of generating, sending, receiving, and verifying an OTP via SMS or voice call.
- Distinguish between **phone number**, **SIM/device**, **the actual user**, and **the delivery channel**.
- State the difference between SMS/voice codes and TOTP codes generated offline in an app.
- Identify SIM swap, number porting, number recycling, call forwarding, voicemail takeover, message interception, and real-time OTP phishing.
- Understand why NIST SP 800-63B-4 classifies out-of-band authentication over PSTN as a **restricted authenticator**.
- Identify controls against code guessing, code reuse, bulk code sending, and downgrades via support workflows.
- Evaluate when SMS/voice is acceptable and when phishing-resistant methods should be prioritized.
- Create a checklist for implementation, testing, and incident response without exposing real OTP codes.

## 2. What type of authentication is SMS/voice OTP?

**SMS OTP** is a short-lived code sent by a service via text message to a phone number linked to the account. **Voice OTP** is a code read out by an automated call or a controlled voice workflow. In an out-of-band (**OOB**) authentication configuration, the user receives the code over a **secondary channel**, then transfers the code into the **primary authentication session**.

According to NIST SP 800-63B-4, an OOB device must be identified/authenticated using an allowed method; the public switched telephone network (**PSTN**) is permitted with **specific restrictions**. The device on the secondary channel must prove control over the linked channel/device, not merely prove that a string of digits was sent.

### 2.1. Two channels and three parties

~~~mermaid
flowchart LR
    U["User"] -->|"1. Password or sign-in request"| P["Primary channel: website / app"]
    P --> V["Verifier / authentication system"]
    V -->|"2. Generate code and call provider to send"| G["SMS gateway / voice provider"]
    G -->|"3. SMS or PSTN call"| D["Registered number/device"]
    D -->|"4. User views or hears code"| U
    U -->|"5. Enter code into primary session"| P
    V -->|"6. Verify code + state"| P
~~~

The entities have different responsibilities:

| Component | Role | What must not be inferred |
|---|---|---|
| **Verifier** | Generates the code, identifies the account/request, checks and consumes the code | Successful delivery means the right person received it |
| **SMS/voice provider** | Transports messages across telecom infrastructure | A `delivered` status means the account owner viewed it |
| **Carrier/phone number** | Routes to the current subscriber or endpoint | The number remains controlled by the same person over time |
| **Receiving device** | Displays SMS or receives calls | The device is free of malware and only the legitimate user has access |
| **User** | Transfers the code into the sign-in session | The code is entered into the right website, right session, and right transaction |

**A phone number is a contact address, not an immutable identity.** A SIM can be swapped, a number can be ported to another carrier, disconnected and reassigned, or calls can be forwarded.

### 2.2. How SMS/voice codes differ from in-app TOTP

| Criterion | SMS/voice OTP | TOTP from an authenticator app |
|---|---|---|
| Who generates the code? | Verifier/server, usually random per request | App and verifier compute from shared secret + time |
| Depends on delivery during sign-in? | **Yes**: needs to receive SMS/call | **No**: can be generated offline when the clock is accurate |
| Prominent risks | SIM swap, number porting, SMS/voice interception, carrier outages | Seed exposure, seed syncing, phishing relay |
| Uses a phone number? | Typically yes | Not required |
| Phishing-resistant if the user enters the code manually? | **No** | **No** |
| Is it MFA just because a code is present? | **Not automatically** | **Not automatically** |

A code sent via text message is not necessarily HOTP or TOTP. Conversely, an app capable of receiving network notifications does not mean it is using SMS OTP.

## 3. Step-by-step SMS authentication workflow

Assume the account has linked a phone number through a valid process and the user is completing sign-in.

1. The user submits a sign-in request to the **legitimate website/app** over a protected connection.
2. The verifier creates a **stateful authentication request** and a short-lived random code using a cryptographic random generator.
3. The system selects the **phone number registered** to the account; it must not take an arbitrary number just typed on the sign-in screen, avoiding turning code delivery into an authenticator-change step.
4. The service passes the message to the SMS provider; the carrier routes it to the device currently controlling the number.
5. The user receives the code, checks the context, and enters the code into the **original sign-in session**.
6. The verifier checks the matching account, request, code, expiration, unused state, and attempt limit.
7. If valid, the verifier **marks the code as consumed** and then completes authentication; otherwise, it rejects and applies corresponding controls.

~~~mermaid
sequenceDiagram
    participant U as User
    participant V as Verifier
    participant S as SMS gateway / PSTN
    participant D as Receiving phone
    U->>V: Valid sign-in request
    V->>V: Generate random code + time-limited request
    V->>S: Request SMS delivery to linked number
    S->>D: Deliver message
    D-->>U: Display OTP
    U->>V: Enter OTP in primary session
    V->>V: Check code + account + expiry + retry + single-use
    alt Valid and unused
       V->>V: Atomically consume code
       V-->>U: Authentication complete
    else Invalid / expired
       V-->>U: Secure rejection
    end
~~~

### 3.1. The SMS gateway is a transport party, not the verifier

An SMS provider may report that a message was **queued**, **handed off to the carrier**, **delivered to the device**, or **failed to deliver**. These statuses serve orchestration and diagnostics; **they do not replace the user proving control of the code**.

Conversely, the verifier marking a code as used **does not depend** on the message having a "read" confirmation. Many SMS mechanisms provide no reliable proof that the legitimate person actually read the content.

### 3.2. Purpose-clear message template

~~~text
[Example Service] Sign-in code: 482731.
Only enter this code in the official app/site when you are signing in yourself.
Do not share this code with anyone, even someone claiming to be support staff.
~~~

The code `482731` is a **dummy code for illustration**. Good content should be brief, state the **purpose**, avoid unfamiliar links, and avoid asking the user to reply with the code via another text or call. For sensitive transactions, the action type/amount can be stated in an appropriate form so the user notices unusual requests, but **putting a transaction description in an SMS does not create cryptographic binding** between the OTP and the transaction.

**Do not rely absolutely on the sender name.** Brand names/SMS sender IDs can be spoofed or misleading depending on carrier systems and routing paths. Message content cannot replace the user verifying they are on the right app or domain.

## 4. How does voice-call OTP work?

When using **voice OTP**, the verifier issues a short-lived code and instructs an automated voice system to call the registered number. The system reads the code using pre-recorded speech or text-to-speech. The user hears the code and enters it into the primary session.

### 4.1. Automated call flow

~~~text
1. User selects receiving the code via phone call.
2. Verifier generates the code and a time-limited authentication request.
3. Voice service calls the registered number over an allowed channel.
4. Recipient answers and hears: "Your sign-in code is ..."
5. Recipient enters the code into the initial interface.
6. Verifier checks single-use, expiration, and attempt limits.
~~~

**Voice OTP does not require a human agent to read the code.** If support staff can freely view/read a customer's code, the system increases the risk of secret exposure and privilege abuse. The design must separate support staff duties from authentication secrets.

### 4.2. Risks specific to voice

- **Call forwarding:** calls can be routed to another number configured by the user or an attacker.
- **Voicemail:** voicemail boxes can be accessed via weak PINs, remote access features, speech-to-text transcription services, or shared devices.
- **Caller ID spoofing:** displaying a caller name/number does not prove the caller is the real provider.
- **Vishing:** scammers can trick users into reading the code aloud, or automatically trigger an OTP request and call with a false explanation of its purpose.
- **Eavesdropping/information leakage:** codes read aloud can be overheard by bystanders or saved by call-recording systems.
- **Call blocking/incompatibility:** PBX systems, anti-spam tools, shared phones, corporate numbers, extension transfers, or poor reception prevent the code from reaching the right person.

**Do not consider voice calls safer than SMS just because the user has to pick up the phone.** They may offer better accessibility in some cases, but they still depend on PSTN and call-forwarding paths.

### 4.3. Receiving a genuine call is different from verifying support staff

A call may **genuinely be sent by the system** because an attacker started signing in using the victim's account name. If the caller then asks the victim to read the code back, the code is still serving the **attacker's** request.

A simple rule to remember: **authentication codes must never be read to support staff, unfamiliar callers, or chatbots**. Only enter a code in a process that the user actively initiated themselves, on a verified primary channel. If you did not initiate a sign-in, ignore the message and check your account through an official channel.

## 5. Common risks of SMS and voice calls

Risks can be grouped by **who controls the message**, **who takes over the phone number**, **who deceives the user**, and **flaws in the verifier**.

| Threat | Conceptual attack path | Impact | Priority controls |
|---|---|---|---|
| **SIM swap/SIM reissue** | Subscriber number is provisioned onto a SIM controlled by another party | Code goes to the wrong person | Scrutinize SIM/number changes; carrier signals; alternative authenticators |
| **Number porting** | Number is transferred to another carrier/subscriber unexpectedly | Reroutes SMS/voice | Monitor porting and delay sensitive actions when risk is high |
| **Number recycling** | Old number is abandoned and assigned to a new subscriber | New owner receives codes | Review number bindings; alternative methods and authenticator updates |
| **SMS interception** | Intermediaries/device systems read the SMS | Code is exposed | Do not treat PSTN as an end-to-end encrypted channel; upgrade methods |
| **SMS-reading malware** | Malicious software reads messages or notifications | Code is stolen | Device protection, limit app permissions, phishing-resistant methods |
| **Call forwarding/voicemail takeover** | Calls are forwarded or voicemail is compromised | Voice code is exposed | Control forwarding; do not deliver codes to untrusted voicemail |
| **Phishing/AiTM** | Fake site captures and relays the code in real time | Session hijacked on first use | FIDO2/WebAuthn or phishing-resistant methods |
| **Vishing/support impersonation** | Victim is persuaded to read the code | Attacker completes sign-in | Purpose-clear messages; never ask for codes; secure support workflows |
| **MFA fatigue/SMS flooding** | Repeatedly sending codes/requests to harass | User drops guard, costs, DoS | Send rate limits and anomaly detection |
| **OTP brute force** | Trying many short codes | Valid code guessed | Per-account throttling, expiry, bounded attempt counts |
| **Replay/race** | Reusing one code across multiple sessions/backend nodes | Code accepted multiple times | Atomic single-use, transaction state locking |
| **Recovery bypass** | Support lets users change numbers/disable MFA too easily | Neutralizes even a strong primary channel | Controlled binding/recovery with auditing |

### 5.1. SIM swap is not a code-generation flaw

In a SIM swap incident, the OTP itself may be generated **according to standard** and used only **once**. The problem is that the system sends the code to a number whose **subscriber control was transferred**. Therefore, increasing OTP length from six to eight digits does not solve the root cause.

### 5.2. Phishing relay is not a "reused code" flaw

In real-time phishing, an attacker can use the code **before the real user**. The verifier still enforces single-use properly: it accepts the **first use**, but that use belongs to the session initiated by the attacker. SMS and voice OOB are **not phishing-resistant under the NIST definition**.

### 5.3. A "verified phone number" can become stale

A number verified a year ago does not prove the same person still owns that number today. Accounts need support for updating information, detecting unusual changes, and ensuring **outsiders cannot change an authenticator through a workflow weaker than the authenticator being protected**.

## 6. How does NIST SP 800-63B-4 view SMS and voice?

**NIST SP 800-63B-4 (final publication, July 2025)** classifies out-of-band authentication over the public switched telephone network **PSTN** (SMS and voice calls) as a **restricted authenticator**. "Restricted" **does not mean strictly prohibited**; it requires risk assessment, risk acceptance, and risk management under normative conditions.

NIST is a **technical reference framework**; whether its `SHALL` requirements are legally mandatory for a given organization depends on the applicable scope. When designing systems, do not confuse "usable in some situations" with "preferred method for every risk level."

### 6.1. Core conditions for OOB authentication

| NIST condition | Meaning for SMS/voice |
|---|---|
| Secondary device/channel must be authenticated via an allowed method | Do not just send a code to a newly entered number without binding |
| Random code of **at least six decimal digits** or equivalent | Do not use predictable codes from time, sequences, or fixed patterns |
| Entire OOB authentication turn must complete within **at most 10 minutes** | 10 minutes is the **maximum limit**, not the default timeout to configure |
| Code must be accepted **only once** within its validity window | Replay/race of the same code must be blocked |
| Codes with **under 64 bits of entropy** must have per-account attempt limits | 6-digit OTPs require throttling |
| Issuing a new code **must not reset** failed attempt counts | Resend must not be a way to bypass rate limits |
| Changing a registered phone number is **binding a new authenticator** | Requires corresponding authentication and auditing |
| Verifiers **must offer alternative authenticator types** to PSTN users | Do not lock users into a restricted method |
| Should consider signals of SIM change, device swap, number porting, anomalies | Risk signals help decide whether to allow PSTN in that turn |

Source: NIST SP 800-63B-4, sections **3.1.3.1–3.1.3.3** and **3.2.9**. For restricted methods, there are also requirements to communicate risks, provide unrestricted options, and establish a suitable migration path.

### 6.2. Common misinterpretations

**"SMS is completely banned by NIST."** Incorrect. SMS/voice over PSTN is **restricted** and may be accepted after risk assessment and meeting relevant requirements. However, where risk is unacceptable, the organization must choose another method.

**"A six-digit SMS code satisfies NIST so it is already sufficient for AAL2."** Incorrect. Code length is only **one** condition. Confirming AAL2 also requires evaluating the full authenticator, verifier, channel, replay, throttling, session, binding, recovery, and availability of a phishing-resistant option.

**"AAL2 forces every sign-in to use SMS/voice."** False. NIST requires offering a **phishing-resistant option** at AAL2, whereas SMS/voice is not phishing-resistant and is a restricted method. Internal policy may mandate stronger requirements based on risk.

**"Email OTP is similar to SMS so it also counts as OOB."** Not under NIST SP 800-63B-4: **email must not be used for out-of-band authentication**; email verification codes or recovery codes serve different purposes and must be classified separately.

### 6.3. PSTN and Internet voice services are not identical

**Voice OTP over a PSTN number** falls within NIST's telephone channel evaluation. However, an app call over the Internet, a virtual voicemail box, or a forwarded VoIP number does not automatically satisfy the condition of authenticating **a specific OOB device**. You must evaluate the nature of the channel, how the authenticator is identified, and the options permitted by NIST, rather than assuming "hearing the code" is enough.

If the voice channel can be forwarded to multiple endpoints where the verifier cannot trust who is in control, device-possession risk must be re-evaluated.

## 7. Designing a secure verifier: technical controls

A good system must manage **number registration**, **code issuance**, **code verification**, and **session state**.

### 7.1. Lifecycle of an issued code

~~~text
Start authentication request:
  - Identify account and linked authenticator.
  - Check send count / failed attempt count, SIM/number change signals.
  - Generate cryptographic random code for an identified request.
  - Store code verification state in a protected store.
  - Send via SMS or call to the exact registered number.
  - Set expiration and attempt limit.

When user submits code:
  - Check account, request/session, expiration, and retry budget.
  - Check code is valid and has never been accepted.
  - Consume code atomically in the state store.
  - Only then create/upgrade the authenticated session.
  - Log audit event without logging the raw code.
~~~

This is an **architectural description**, not an automatic implementation recipe. Atomicity of the "unused → used" transition is especially important when the service has multiple servers or when the user clicks confirm multiple times.

### 7.2. Code reissuance (resend) needs a clear policy

Two common designs:

- **Invalidate old code when issuing a new one:** reduces simultaneously valid codes, but out-of-order message delivery can cause the user to enter the wrong one.
- **Allow a small number of codes to remain valid within a limited window:** easier to use when carriers are delayed, but increases candidates that could be guessed or used.

There is no single choice for every system; evaluate risk, design clear messages, and test. Regardless of the choice, **requesting a new code must not refresh the failed-attempt budget** per NIST.

### 7.3. Separate anti-send-spam from anti-brute-force verification

| Restriction | Where applied? | Example consequence if missing |
|---|---|---|
| **Send rate limit** | SMS/voice send requests per account, device, IP, or abuse signals | SMS bombing, voice flooding, costs, harassment |
| **Verify rate limit** | Failed **code guessing** attempts per account/authenticator | Six-digit brute force |
| **Expiry** | Request and code expiration | Late-arriving codes remain usable too long |
| **Single-use** | Consumed state, including across multiple backends | Same code signs into two sessions |
| **Context binding** | Original request/account/session | Account A's code tested against Account B or another request |
| **Risk-based controls** | Signals of SIM swap, porting, number change, and anomalies | Code sent to a newly hijacked number |

Rate limits should not be placed on IP alone: many real users share NAT, and attackers can rotate IPs. Systems must balance protection, avoid locking accounts due to others intentionally entering wrong codes, and provide resolution paths for legitimate users.

### 7.4. Do not let the messaging provider become an OTP leak source

Code delivery systems may have API request logs, debug logs, dashboards, status webhooks, analytics tables, and support staff. You must:

- Grant messaging tokens with **least privilege** and rotate them periodically.
- Avoid putting OTPs in URL queries, resource names, analytics metadata, or long-term logs.
- Restrict access to message content so operators cannot read active codes.
- Establish data retention, deletion, and phone-number protection per applicable law/policy.
- Confirm the delivery provider has an appropriate data processing agreement and access controls.
- Separate **delivery status** from **authentication success**.

Even when an OTP lives for only a few minutes, storing millions of phone numbers, sign-in timestamps, and messaging histories still creates sensitive personal behavioral data.

## 8. Registration, number change, and recovery: where real protection is decided

A sign-in flow may require password + SMS OTP, but if support staff are allowed to change the number after hearing a name and date of birth, a **weak recovery path** can neutralize primary MFA.

### 8.1. Initial number registration

Minimum workflow to consider:

1. Authenticate the user requesting registration at a level suited to the account and risk.
2. Collect the number through a controlled process, using international format and avoiding duplicates/typos.
3. Send a receipt-verification code to that number; **proving receipt of the code does not automatically verify the user's legal identity**.
4. Link the number only after a valid, unexpired, unused code is confirmed.
5. Notify the user of the authenticator registration and appropriate backup options.

If the number belongs to a shared subscription, internal PBX, or has call forwarding, evaluate the risk and service acceptance policy; do not assume it equals a personal device just because a code arrived.

### 8.2. Changing a number is changing an authenticator, not a routine profile update

~~~mermaid
flowchart TD
    A["Request to change OTP phone number"] --> B{"Sufficiently authenticated to change authenticator?"}
    B -->|No| C["Block or route to approved recovery"]
    B -->|Yes| D["Assess risk: device/SIM/number porting"]
    D --> E["Verify new number via appropriate channel"]
    E --> F["Log audit, notify, apply additional controls"]
    F --> G["Bind new number; revoke old number per policy"]
~~~

**Do not treat "received a code on the new number" as the sole proof that the requester has authority to change the account's authenticator.** That only proves someone controls the new receiving endpoint at the time of verification.

For high-privilege accounts, you may need re-authentication with another strong factor, change delays, additional verification, or policy-based approval. Provide a mechanism for users who genuinely lost their number without opening arbitrary bypasses for support staff.

### 8.3. Secure recovery paths

Scenarios that must be designed for in advance:

- Lost SIM, lost phone, or disconnected number.
- Traveling abroad without SMS/voice reception, roaming blocked.
- Unable to hear voice calls due to hearing impairment or unable to enter codes due to motor limitations.
- Number reassigned by the carrier to someone else.
- Device at risk of code exposure, while the user still has another authenticator.

Systems can support **independent backup authenticators**, phishing-resistant methods, properly issued and protected recovery codes, or a defined recovery workflow. These options must achieve an appropriate protection level, **not** simply "support clicks to remove MFA."

## 9. User experience and accessibility

A method that is secure at the protocol level but unusable in practice easily pushes users toward workarounds. Therefore, design for these situations:

| User difficulty | Appropriate handling |
|---|---|
| Phone has no signal or SMS arrives late | Clear status messages, rate-limited resend, alternative authenticators |
| Cannot hear code over the phone | Do not treat voice as the sole fallback; support other methods |
| Users with visual impairments | Content/interactions compatible with assistive tools, not just tiny code displays |
| Does not own a smartphone | Consider security keys or methods not requiring a smartphone |
| Shared device/family plan | Consider privacy and who else can read SMS/answer calls |
| Roaming, SIM change, or carrier switch | Provide alternative authentication methods to avoid account lockout |
| Multiple codes arrive out of order | Clearly indicate which code is valid without creating confusion |
| Bombarded with calls or texts | Block excessive sending, provide trustworthy alerts, and support abuse reporting |

Do not recommend users switch to weaker SMS/voice **simply because the current WebAuthn/passkey UI is hard to use**. Improve the accessibility of strong methods and provide evaluated, appropriate alternatives.

### 9.1. Clear warning messages

**Do:** "This code is only for the sign-in you just requested. If you are not signing in, do not use or share it."

**Do not:** "Support staff may ask for this code to verify," "Read this code to the incoming caller," or insert an unfamiliar link into the message.

Warnings are only a human support layer. They **do not replace** phishing-resistant authentication; victims can still be deceived when a fake website looks convincing.

## 10. Choosing methods based on risk level

SMS and voice can be an improvement over **password-only**, but should not be the default protection for every sensitive action.

| Context | SMS/voice OTP assessment | Design direction |
|---|---|---|
| Consumer accounts migrating from password-only | Can reduce password-only exposure risk while the channel remains user-controlled | Conditional acceptance; encourage enrolling non-restricted methods |
| Users needing fallback due to difficulty using authenticator apps | Voice/SMS may help some groups | Offer multiple genuinely usable options without unconditional downgrade |
| Sensitive personal data, email/phone number changes | Significant account takeover and recovery risk | Require appropriate authentication; monitor authenticator changes |
| Administrators or staff with permission to change others' MFA | PSTN creates a broad attack path | Prioritize phishing-resistant authentication and privileged access governance |
| High-value actions like changing payout bank accounts | SMS/voice can be relayed and lacks transaction binding | Consider phishing-resistant step-up, transaction controls, and approvals |
| Areas with weak signal or unstable subscriptions | Dependent on carrier infrastructure | Provide alternatives independent of the phone channel |
| Users who only verified a phone number for contact | Receiving OTP proves temporary message receipt | **Do not** automatically raise IAL/AAL just because a number was verified |

**There is no rule saying "SMS is always banned" or "SMS is enough for every product."** Decisions must start from the impact of impersonation, user base, standard requirements, and specific laws.

### 10.1. Options generally stronger against phishing

- **Passkeys/WebAuthn with user verification**, properly implemented with domain/RP ID, can provide phishing-resistant authentication and fit AAL2 when other conditions are met.
- **Hardware security keys** with appropriate locking/activation characteristics suit high requirements; claiming AAL3 also requires non-exportability evidence and additional normative requirements.
- **TOTP authenticator apps** avoid PSTN dependence but **remain non-phishing-resistant** when users manually type codes.
- **App-based OOB** can reduce some PSTN risks, but approval mechanisms not bound to the real request still carry MFA fatigue risk and are not automatically phishing-resistant.

Every method must have strong enough enrollment, revocation, recovery, and session policies. Simply changing the OTP UI cannot fix authorization flaws or session hijacking.

## 11. Acceptance testing and monitoring

A system that successfully sends a code cannot yet be considered a correct authentication system. Test **success, failure, concurrency, and recovery paths**.

### 11.1. Test matrix

| ID | Scenario in test environment | Expected result |
|---|---|---|
| T01 | Account with valid registered number requests SMS OTP and enters correct code | Completes only the valid request |
| T02 | Selects voice OTP on properly linked number | Code read on the right channel, verifier checks fully |
| T03 | Enters expired code | Rejected, not unconditionally extended |
| T04 | Re-enters an already accepted code | Rejected even if within the time window |
| T05 | Two concurrent requests with the same code across two backends | At most one request accepted |
| T06 | Enters multiple wrong codes | Throttled per policy, audited |
| T07 | Repeatedly requests resend | Send rate limited; **does not reset** verify-failure counter |
| T08 | Code from Account A tested on Account B | Rejected |
| T09 | SMS gateway returns `delivered` but wrong code entered | **Do not** authenticate based on delivery status |
| T10 | Message/voice arrives late or not at all | Clear message and safe alternative method |
| T11 | Number changed without sufficient authentication | Blocked and routed to recovery workflow |
| T12 | Recent SIM swap/number porting indicator | Triggers risk evaluation and appropriate restrictions |
| T13 | Number has uncontrolled call forwarding/voicemail | Evaluate receiving channel; do not assume only account owner hears |
| T14 | User enters code through fake page in safe simulation | Must not claim SMS/voice is phishing-resistant |
| T15 | User declines SMS/has no phone number | Alternative authenticator available per policy |
| T16 | Support agent attempts to view active OTP | Blocked by access control/logging |
| T17 | Privileged account recovered solely via call reciting personal info | Reject downgrade path |
| T18 | Action requires high AAL but session only used SMS OTP | Do not assign high AAL; require qualifying method |

All testing must use **authorized test accounts/numbers**. Do not trigger SMS flooding, automated calling, or code guessing against unrelated people's numbers or services.

### 11.2. Evidence to retain

- Definition of the OOB channel and device authentication method.
- Processes for binding, number change, revocation, lost device, and authenticator re-issuance.
- Code generation parameters, length, expiration, send/verify rate limits, and single-use behavior.
- How verifier nodes synchronize state and handle retries/races.
- Risk signals: SIM change, device change, number porting, unusual behavior.
- Policy for alternatives to restricted PSTN methods.
- Contracts with SMS/voice providers, content access permissions, and retention.
- Test results, risk approvals, and exception expiration dates.

**Operational logs only need events such as `OTP_SENT`, `OTP_DELIVERY_FAILED`, `OTP_VERIFIED`, `OTP_REJECTED`, `PHONE_CHANGE_REQUESTED`**, with minimal classified metadata. Do not log live codes, tokens, verbatim OTP voice scripts, or full phone numbers where unnecessary.

## 12. Responding when phone number takeover is suspected

Warning signs: the user suddenly loses cellular service, receives unrequested SIM-change/porting notices, or sees unfamiliar sign-in sessions.

An appropriate response workflow:

1. **Limit exposure immediately:** block or restrict high-value account actions; use official support mechanisms, never ask the user to read an OTP.
2. **Verify via an approved independent channel:** do not merely send more codes to the very number that may be compromised.
3. **Contact the carrier via official channels** to address SIM/porting, while coordinating with security teams when fraud is indicated.
4. **Revoke suspicious sessions/devices** and replace the compromised authenticator; evaluate changing the password if it is also at risk.
5. **Review audit trails:** timestamps of number/SIM changes, code send/check attempts, sign-in sessions, recovery method changes, permission changes, and transactions.
6. **Notify/recover securely** for the user and monitor ongoing risk, avoiding leaking further data.
7. **Fix root causes:** support workflows, PSTN risk acceptance, code-delivery system access, and recovery controls.
8. **Lessons learned:** add tests, training, and stronger method options.

If you only **cancel already-sent OTPs** while the number has truly been transferred to someone else, future OTPs can still go to the wrong person. You must address **control over the authenticator and sessions**, not just a short-lived code.

## 13. Self-assessment scenarios

### Scenario A — Valid code sent to a reassigned number

A mobile number once belonged to customer A but was disconnected; after a long period, the carrier assigned it to person B. The app still sends SMS OTPs to A's old number. B receives the code.

**Question:** Was the code algorithm wrong? What class of risk is this? What needs to change?

**Expected conclusion:** The code may have been generated completely correctly. The risk lies in a **stale phone-number binding to the user**. You need phone-number lifecycle management, number-change authentication, alternative methods, and never inferring "received OTP" means "is customer A."

### Scenario B — Call from "the bank" asking to read the code

A user receives a call whose caller ID matches the real support center. During the call, they receive an SMS OTP genuinely sent by the real bank, and the caller asks them to read it back.

**Question:** Does caller ID verify the caller's identity? Should the code be read when you did not initiate sign-in?

**Expected conclusion:** **No.** Caller ID can be spoofed or misleading; a genuine OTP can be triggered by a request initiated by someone else. Do not read the code; end the call and check via an official channel.

### Scenario C — Customer asks to change number due to lost SIM

Support staff only ask for name, address, and date of birth before changing the OTP phone number.

**Question:** Why can this reduce the protection level of the entire MFA setup?

**Expected conclusion:** Personal information can be leaked, bought, or guessed; it cannot substitute for an authenticator. Changing a number is **binding a new authenticator** and must go through recovery with approved protection levels and auditing.

### Scenario D — SMS arrives slowly so user requests resend five times

The service sends five new codes, but each time resets the failed-entry counter. The user receives the older messages in reverse order.

**Question:** What are the two main design flaws?

**Expected conclusion:** First, **resend resets failures**, violating NIST requirements; second, lack of a clear policy on which codes remain valid and how this is communicated to the user. Define valid codes, rate-limit sending, and handle delays in a controlled way.

### Scenario E — Voice OTP is recorded

The system leaves the OTP in voicemail, and the support system stores full call recordings long-term where unauthorized personnel can access them.

**Question:** Does "the code expires after a few minutes" solve all the risk?

**Expected conclusion:** No. While active, the voicemail/recording can be accessed; call content and history also contain personal data. Review voicemail handling, call recording, permissions, and retention; voice may be unsuitable for certain numbers.

## 14. Review questions and completion criteria

1. Why is an SMS code generated by a service not an offline TOTP generated by an app?
2. In OOB authentication, what are the responsibilities of the primary channel and secondary channel?
3. Why does an SMS provider's `delivered` status not prove the legitimate user authenticated?
4. What do SIM swap, number porting, and number recycling have in common in the threat model?
5. Does a call with caller ID matching a brand name guarantee a genuine caller?
6. Why are voicemail and call forwarding specific concerns for voice OTP?
7. Why must resending a code not reset the failed-attempt counter?
8. Why can a code relayed through a fake site still be accepted once?
9. What does it mean that NIST calls PSTN SMS/voice **restricted**? Is it completely banned?
10. Why must changing an OTP phone number be treated as **binding a new authenticator**?
11. Is an email code an OOB authenticator permitted by NIST for sign-in?
12. Why does a six-digit code need rate limiting and atomic single-use across multiple backends?
13. What should a system do when receiving SIM change/number porting signals?
14. For administrative accounts, why are WebAuthn/security keys usually a better choice than manually entered OTPs?
15. How should a good SMS/voice policy account for accessibility and lack of signal?

**Pass criteria:** the learner can describe SMS and voice mechanisms; understand that the PSTN channel is restricted under NIST; distinguish number verification from verifying the right person; identify SIM/porting/voicemail/phishing risks; and state verifier protections, number-change/recovery workflows, and risk-based alternatives.

## 15. Summary and references

**SMS OTP and voice OTP are not weak because the code is necessarily generated poorly.** The major limitation lies in **control over the phone number and delivery path**, alongside the risk of users being tricked into transferring codes into someone else's session. Random codes, short expiration, and single-use are necessary conditions, but cannot fix SIM swap, voicemail takeover, or phishing relay.

A sound workflow must protect **number registration, code sending, verification, number change, recovery, sessions, and monitoring**. Under NIST SP 800-63B-4, PSTN OOB is a **restricted** method requiring risk assessment, alternative options, consideration of SIM/porting signals, and an upgrade path. For sensitive access, prioritize **phishing-resistant authentication** rather than treating phone OTPs as the final solution.

**Official references for design review:**

- [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): sections 3.1.3, 3.1.3.3 (PSTN), 3.2.9 (restricted authenticators), attempt limits, expiration, and single-use.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1–AAL3 and the phishing-resistant option at AAL2.
- [NIST — SP 800-63B-4 Final Publication, July 2025](https://csrc.nist.gov/pubs/sp/800/63/B/4/final): official edition and scope of application.
- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): managing adding/changing authenticators and recovery workflows.
- [NIST SP 800-63B-4 — Threats and Security Considerations](https://pages.nist.gov/800-63-4/sp800-63b/security/): authentication threats and related protections.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): cryptographic method bound to RP/website that can provide phishing resistance when properly implemented.
