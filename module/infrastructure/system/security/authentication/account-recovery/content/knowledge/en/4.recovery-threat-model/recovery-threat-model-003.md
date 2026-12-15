# SIM swap attacker: An adversary who hijacks a phone number in the recovery flow

An account with a strong password and a passkey can still be taken over if the recovery path allows anyone receiving SMS to replace all authentication methods. In that scenario, the adversary does not need to extract the passkey; they target the trust relationship between the account, the phone number, and the recovery process.

This lesson builds a threat model for the **SIM swap attacker**: an adversary who takes over delivery of communications to the victim's phone number and exploits that capability to recover the account on behalf of the legitimate user. The focus is on identifying the adversary's capabilities, the path from SMS to account authority, and the controls needed when recovering passwords, MFA, passkeys, or authentication devices.

## 1. What is a SIM swap in a threat model?

Within the scope of this lesson, an **unauthorized SIM swap** is a situation where service for a phone number is transferred to a SIM or eSIM controlled by the adversary through a re-issuance or change process at the telecommunications provider.

A closely related scenario is **unauthorized number porting to another carrier**. The operational mechanism differs, but for the account service the common threat is the same: messages sent to the registered number may reach someone who is not the legitimate account owner.

The adversary does not need to hold the old phone. During the window they control message delivery, they can receive SMS messages or calls routed to that number, depending on service state. The recovery system may not directly observe this change.

| Scenario | Relationship to SIM swap | Implication for recovery |
| --- | --- | --- |
| Unauthorized SIM re-issuance for the same number | Primary case of this lesson | Adversary can receive codes sent to the registered number |
| Unauthorized porting to another carrier | Related mechanism, not strictly identical | Can also change the recipient of messages to the number |
| Legitimate SIM replacement or eSIM transfer by user | Legitimate change | Can produce similar signals; must not be assumed fraudulent by default |
| Stolen phone | Different threat, may occur together | May also expose sessions, apps, or data on the device |
| Old number reassigned to a new subscriber | Not necessarily a SIM swap | Number still stored on the account may no longer belong to the user |
| Attacker knows the phone number | No SMS reception capability yet | Knowing an identifier does not mean controlling the channel |

An eSIM does not eliminate this threat on its own. What is at issue is the decision to transfer service for the number and the account system's trust in that number, rather than merely the physical form factor of a SIM card.

### 1.1. Similarly named controls do not protect the same thing

A PIN protecting the use of a physical SIM on a device and controls against unauthorized SIM re-issuance or number porting at the carrier are different layers. One must not conclude "SIM PIN is enabled, so SIM swap is impossible."

Telecom account controls can reduce the likelihood of unauthorized transfer, but the account service must still protect its own recovery path. It should not rely entirely on the assumption that telecom providers always accurately identify the number's owner.

## 2. What does the adversary actually have and not have?

A useful model states capabilities explicitly instead of applying a blanket "took over the phone" label to every scenario.

### 2.1. Assumed capabilities

In the primary scenario, the adversary:

- Knows or discovers the identifier of the target account and its associated phone number.
- Controls delivery of communications to that number for a period of time.
- Can submit recovery requests like any external user.
- Can read codes or open links sent to the number over the channel they control.
- May combine this with previously exposed data, such as a stolen password or easily obtained personal details.

Control over the number may stem from a carrier process wrongly accepting a change request. The lesson does not need to assume the adversary compromised the account service's servers.

### 2.2. Capabilities that do not arise automatically

| Asset or capability | Obtained automatically from SIM swap alone? |
| --- | --- |
| Application account password | No; may be obtained via another path or reset if recovery permits |
| Passkey private key | No; receiving SMS does not export the key |
| TOTP app secret | No; TOTP is not derived from phone number ownership |
| SMS history on the old phone | Not automatically copied to the new SIM |
| Session cookies on the victim's computer | Not automatically obtained; may appear in a combined incident |
| Backup codes stored independently | Not automatically obtained |
| Email read access | Not automatically obtained; can be gained if the email itself is recovered via phone number |
| Access to unlock all data on the old device | Not automatically obtained |

This distinction guides choosing the right controls. If an adversary compromises an email account because email has an SMS fallback, and then uses email to recover the app, that is a **cross-system dependency chain**, not the new SIM directly containing all user data.

## 3. Assets and trust boundaries to map out

Assets to protect go beyond the OTP code. The adversary's ultimate objective is usually one or more of the following privileges:

- Setting a password of the adversary's choice.
- Removing or replacing MFA factors blocking login.
- Enrolling a new passkey or factor controlled by the adversary.
- Changing email, phone number, or backup codes to retain access.
- Obtaining a login session and performing sensitive actions.
- Preventing the legitimate user from continuing account recovery.

A system needs to separate the following boundaries:

```mermaid
flowchart TD
    A["Recovery requester"] --> B["Account service"]
    B --> C["SMS or call delivery service"]
    C --> D["Telecom infrastructure and registered number"]
    D --> E["Current recipient of messages"]
    E --> F["Presents code or token"]
    F --> G["Evidence check and recovery policy"]
    G --> H["Authority to change credentials or open session"]
    X["Adversary controls number after SIM swap"] -.-> E
```

The dangerous boundary lies in jumping from "this person has the code sent to the phone number" to "this person may replace all authentication credentials of the account." That is a decision of the account service, not an automatic conclusion of the telecom network.

### 3.1. One phone number may hold multiple roles

| Role | What to understand |
| --- | --- |
| Login identifier | Entering the number selects the account; it does not prove ownership |
| SMS MFA factor | Receiving a code is part of the evidence on that login path |
| Recovery channel | Receiving a code may be used to grant a recovery permission per policy |
| Notification channel | Receiving alerts is not necessarily a verification step |
| Support contact channel | Calling from that number does not by itself prove sufficient authority to change factors |

If a single number holds all these roles, a single incident weakens multiple layers simultaneously. Verification SMS and a phone call to the same number must not be counted as two independent pieces of evidence.

## 4. Typical attack path through recovery

A conceptual threat chain can unfold as follows:

1. The adversary has taken control of communication delivery to the victim's phone number.
2. They request a password reset or report lost MFA, passkey, or device.
3. The system sends a challenge to the number stored on the account.
4. The adversary provides the valid code or valid token received via that number.
5. The backend grants broader authority than the evidence warrants, such as removing MFA and opening a full session.
6. The adversary adds their own factors, changes recovery channels, or keeps the session to maintain access.

The failure at step 5 is the core of this model: the system accepts telecom channel control as sufficient grounds to replace factors the adversary does not have.

### 4.1. Valid tokens can still lead to takeover

Suppose the SMS token is cryptographically random, short-lived, bound to the right account, and single-use. These properties are essential, yet the adversary in this model receives the token over the exact channel the system uses.

Therefore:

- Increasing token length defends against guessing, not against distinguishing the owner from someone who hijacked the receiving channel.
- Shortening lifetime narrows the usage window, without excluding an unauthorized recipient active during that window.
- Single-use prevents replay, without guaranteeing the first user is the legitimate owner.
- Transport encryption between components does not fix the fact that the message is delivered to the party controlling the number.

Both token security and receiving-channel suitability must be protected. The two problems do not replace each other.

### 4.2. One SMS code may not suffice to attack every account

If after a password reset the system still requires an independent factor the adversary lacks, the attack chain may be blocked at login or before sensitive operations.

However, every access path must be checked. Keeping a passkey configured does not block an adversary if the same account still has a password-only login path using the reset password, or if support allows removing the passkey with that same SMS.

## 5. Analyzing each configuration rather than just asking "is SMS used?"

| Configuration | Impact of number takeover | Questions to answer |
| --- | --- | --- |
| Number used only as identifier, never receives secrets or grants authority | Does not directly open an SMS recovery path | Do support flows silently use the number as evidence? |
| SMS OTP-only login | Adversary can satisfy that login factor | Should the authentication mechanism change for the account's risk level? |
| Password combined with SMS MFA | Number takeover removes the SMS component's protection in this scenario | Does the adversary have, or can they reset, the password via another path? |
| Password reset via SMS while still requiring an independent factor | Adversary can change the password but may not be able to log in | Can cause disruption; can the independent factor be removed via another fallback? |
| Lost MFA handled solely via SMS | Adversary can request replacing a factor they never held | What other evidence or authority blocks unauthorized replacement? |
| Passkey login, full recovery via SMS | Adversary targets the fallback instead of the private key | Can SMS grant permission to add a passkey or open a full session? |
| SMS combined with voice call to the same number | Both may depend on the hijacked number | Are multiple steps being mistaken for independent evidence? |
| Email combined with SMS where email is also recoverable by that number | Can form a chain to take over email then the app | How independent are the two evidence paths against this adversary? |

Impact assessment must include loss of access. Even when the adversary cannot bypass MFA, an unauthorized password reset can still disrupt the user or serve as preparation for a follow-on attack.

## 6. Writing clear conditional threat statements

Instead of writing "SMS is insecure," document the preconditions, the actions allowed by the current design, and the consequences.

| Threat statement | Precondition | Consequence without other controls |
| --- | --- | --- |
| Hijack number to set a new password | SMS has sufficient authority to reset the password | Adversary replaces the secret the owner uses to log in |
| Hijack number to remove MFA | Lost-MFA flow accepts SMS as sole evidence | Independent factor is disabled via fallback |
| Hijack number to enroll a new passkey | SMS recovery authority allows adding factors | Adversary gains their own persistent login method |
| Hijack number then take over mailbox | Mailbox has recovery based on that number | Adversary gains another channel used to recover other apps |
| Hijack number to manipulate support | Staff treat SMS code or call as sufficient authority to change factors | Manual path bypasses automated flow policy |
| Retain access after owner recovers phone service | Sessions, factors, and unauthorized changes remain unhandled | Restoring SMS reception does not end the account takeover |

The following template can be used in design documents:

```text
Adversary: party currently controlling the registered phone number
Asset: authority to replace the account's MFA factor
Precondition: SMS is used as the sole basis for the lost-MFA flow
Boundary crossed: ability to receive a code -> authority to change authentication methods
Impact: enrollment of a new factor controlled by the adversary
Controls to evaluate: independent evidence, permission scope, and post-change handling
Residual risk: safety cannot be ensured merely by making tokens harder to guess
```

This template forces the design team to specify exact conditions. An account that never uses SMS to grant any authority does not share the same threat path as an account allowing SMS to replace all factors.

## 7. Controls before and inside the recovery flow

### 7.1. Protecting attachment or modification of the phone number

A number verified as able to receive a code is not automatically entitled to become an account recovery channel.

Adding, changing, or removing channels must be authorized within an appropriate context. For sensitive changes, the system may require reauthentication using a still-trusted factor, apply risk-based controls, and notify via previously registered channels.

If a weak session can change the number and then use the new number to satisfy recovery, the system creates an evidence loop: the adversary attaches their own channel and uses it to prove ownership.

Impact on open transactions must also be defined. When a number or security state changes, recovery permissions grounded in the old configuration must be rechecked, revoked, or retained by explicit decision.

### 7.2. Choosing evidence aligned with the adversary in scope

A remaining valid factor capable of proving possession of a registered key, or backup codes stored independently, can help block an adversary who only controls the phone number.

Evidence must not be called independent merely because it has a different name:

- Backup codes saved inside a mailbox just taken over via the phone number may no longer be independent.
- A passkey may not be exposed by a SIM swap alone, yet its sync account recovery must be evaluated if the system depends on it.
- Questions based on easily known personal data do not create a strong secret merely by being asked after SMS.
- A phone call to the same hijacked number does not restore lost independence.

Recovery strength must be evaluated across the full dependency graph and granted permissions, not just the number of UI steps.

### 7.3. Scoping permissions when SMS must still be supported

If the product accepts SMS for part of recovery, the exact scope must be specified. For example, the evidence might suffice to initiate a restricted case, yet remain insufficient to remove MFA, change email, or unlock sensitive transactions.

The recovery context should bind to the account, purpose, expiration, verified evidence, and allowed set of operations. Do not turn a single code entry into an `authenticated = true` flag accepted by every API.

Nor should a session be recorded as authenticated via passkey or independent MFA when the actual basis was only SMS. Assurance level and authentication recency must reflect what actually occurred.

Restricting certain post-recovery actions can mitigate impact, though it cannot undo all harm. If the adversary already read confidential data in a full session, blocking money transfers does not retrieve leaked data.

### 7.4. Delays and notifications are supplementary controls

A waiting period for sensitive changes can create time for detection or response. However, elapsed time does not by itself prove the account owner consented.

Notifications should be delivered through appropriate still-trusted channels rather than sending SMS solely to the suspected number. An active valid app session or registered email may aid detection, though the possibility of their compromise must also be weighed.

Receiving no objection does not mean the request is legitimate. The user may be offline, without their device, or have not read the notification.

### 7.5. Support channels must preserve the same permission boundaries

If the automated flow requires independent evidence while support staff can remove MFA solely because a caller receives SMS, the adversary will choose the support path.

Manual processes need defined evidence, approval authority, operation scope, and audit trails. Do not let a sense of urgency or the caller knowing personal details override policy.

## 8. Detection signals and their limits

Some systems can obtain carrier data regarding SIM changes, number porting, or related attributes. Availability, latency, coverage, and semantics of such data depend on the specific integration; systems should not be designed as though signals are always present and accurate.

| Signal | Potential value | Limitations |
| --- | --- | --- |
| Recent SIM change or port, if reliable data exists | Suggests extra verification before sensitive recovery | Legitimate changes occur; data may be missing or delayed |
| Recovery immediately after in-app number change | Suggests a change sequence worth inspecting | Does not prove fraud by itself; must check context that authorized the number change |
| New device or session | Indicates request differs from observed history | Legitimate users may also have just lost a device |
| Abnormal request volume or code attempts | Helps detect abuse and automation | Adversaries may try sparingly, while real users may retry |
| User-reported loss of mobile service | May relate to number transfer | Many network or device failures cause similar symptoms |
| Sequential factor change and recovery channel change | Suggests persistence-establishing behavior | Must also evaluate legitimate post-device-loss actions |

Absence of a SIM swap signal does not mean no SIM swap occurred. Nor should everyone who recently replaced a SIM be denied without a viable resolution path.

Risk signals can lead to additional verification, keeping authority narrowly scoped, delaying changes, or routing for review per policy. They should not become a way to skip required evidence merely because a risk score is low.

A familiar IP or location near usage history does not restore trust in SMS when an adversary controls the number. Those details only add context.

## 9. Logs must enable reconstructing the change chain

During an investigation, the question is not only "was the OTP valid?" but "what evidence granted what authority, and what did that authority change?"

Useful event types include:

- Recovery initiation, purpose, and transaction identifier.
- Channel type used, channel reference, and relevant configuration version.
- Evidence check outcomes, policy conditions, and transition reasons.
- Number or SIM change signals if available, with source and observation timestamp.
- Granted recovery authority, scope, expiration, and termination.
- Which factors were added, replaced, or revoked.
- Which recovery channels were modified and which sessions were handled.
- Notifications scheduled, sent, or failed at each stage.

There is no need to log OTPs, raw tokens, passwords, or backup code secrets to maintain this trail. Phone numbers and correlation data also require appropriate access controls and retention limits.

Events directly verified by the system must be distinguished from claims. For example, "user reported lost SIM" does not carry the same meaning as "carrier returned a SIM change event at time X," and carrier information does not by itself prove a request is fraudulent.

## 10. Example: Strong passkey bypassed via weak fallback

Suppose Minh's account logs in with a passkey. The product includes an "I lost all devices" path where an SMS to the registered number suffices to add a new passkey and open a full session.

### 10.1. Progression of the vulnerable design

| Time | What happens | Security assessment |
| --- | --- | --- |
| T0 | Minh has a passkey and a registered phone number | Pre-incident configuration |
| T1 | Adversary receives communications to the number after an unauthorized change | Does not prove adversary holds the passkey key |
| T2 | Adversary initiates the lost-device flow | Merely a request submitted by an external party |
| T3 | Adversary enters the valid SMS code | System verified a secret sent via the number; has not established all other rights |
| T4 | Backend allows adding a passkey and opens a full session | Fallback turns number control into account control |
| T5 | Adversary changes recovery channel or maintains session | Account takeover can persist after Minh recovers the number |

The adversary did not break the passkey's cryptography. They took a product-permitted path to replace the factor they lacked.

### 10.2. A policy approach that blocks this adversary

Suppose the product specifies that SMS is only one input to the lost-device flow. To add a new passkey, the user needs an accepted remaining factor independent of the number in this scenario, or a pre-defined review process with defined assurance.

At T3, the adversary only has an SMS code and therefore is not granted authority to enroll a passkey. The system may require the appropriate next step or reject if evidence is insufficient. It does not automatically fall back to weaker verification to complete the request.

If Minh truly lost every factor, recoverability may be restricted. That trade-off should be explained by the product when users enroll backup methods, rather than promising every account can be recovered using a single phone number.

### 10.3. Do not turn defense into user lockout

An unverified SMS request should not automatically delete Minh's passkey or lock all of Minh's sessions. Doing so would allow anyone who knows the phone number to cause disruption.

Defenses must block granting authority without sufficient basis while avoiding destructive side effects from untrusted public requests.

## 11. When a user reports both their number and account were compromised

Incident response must separate recovering telecom service from recovering application account control.

### 11.1. Do not continue trusting only the suspected channel

If the number is compromised, sending more codes to that same number may keep giving the adversary an advantage. Switch to a policy-permitted path with another suitable basis, such as a still-safe authentication factor or an authorized organizational process.

The user may need to work with their carrier to restore service for the number. However, regaining SMS reception does not prove previous account changes were legitimate or that all adversary sessions have expired.

### 11.2. Review what the adversary changed

Remediation scope may include:

- Passwords reset and new factors added without authorization.
- Passkeys, MFA, or recovery channels modified.
- Recovery tokens, backup codes, and temporary grants still usable.
- Sessions, refresh tokens, and trusted devices the adversary may hold.
- Sensitive actions that occurred during the compromise window.

Changing the password alone may be insufficient. A passkey added by the adversary or a still-valid session can continue granting access independently of the new password.

Not all still-safe factors must necessarily be deleted. Distinguish the user's factors from those compromised or added without authorization, and apply incident handling policy accordingly.

### 11.3. Revocation must take effect where access is enforced

A "revoked" flag in the account service does not guarantee every API stops accepting old tokens. Sessions, refresh tokens, access tokens, and caching layers must be checked against the actual architecture.

If only refresh tokens are revoked, already-issued access tokens may remain accepted until expiration or until blocked by another mechanism. Completion milestones must reflect the guarantees the system actually enforces.

At the same time, the recovery outcome should indicate what is completed and what remains pending. Do not mark an incident fully resolved merely because the user just received an SMS code again.

## 12. Scenarios to include in the protection specification

| Scenario | Behavior to specify |
| --- | --- |
| Adversary holds the number but lacks an independent factor | Do not automatically grant authority to replace all factors based solely on a valid SMS |
| Account still has a valid passkey | Provide a path to use the still-safe factor per policy rather than forcing a weaker fallback |
| SMS and voice call go to the same number | Do not count as two independent grounds against a number-hijacking adversary |
| Email can be recovered via the same number | Examine the dependency chain instead of assuming email is a separate layer |
| SIM change signal appears for a legitimate user change | Provide additional verification or suitable handling; avoid unconditional rejection |
| No SIM change data from the carrier | Do not treat absence of signal as proof of safety |
| Adversary sends many recovery requests | Rate-limit abuse and notify; do not auto-destroy all legitimate access paths |
| Number recovered while adversary still holds sessions | Continue handling unauthorized permissions and changes inside the application |
| Support staff receives request to remove MFA via SMS | Preserve evidence boundaries, authority, and logging just like automated paths |
| Strong SMS token delivered to the adversary | Recognize this as an evidence or scope flaw, not solved merely by changing token format |

A good threat model must answer: **if an adversary receives every SMS and call sent to the registered number over a period of time, which factors can they replace, which sessions can they open, and what authority can they retain afterwards?**

The answer pinpoints the exact areas to protect: the relationship between phone number and account, the scope of authority recovery grants, the independence of evidence, and post-incident access termination. A valid SMS is only one check result; account control must be decided by the full policy aligned with this threat.
