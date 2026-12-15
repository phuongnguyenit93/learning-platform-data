# SMS recovery channel

SMS is a channel that delivers a recovery code to a phone number linked to an account. The requester reads the code in the text message and enters it back into the recovery flow. This channel is convenient because many people already have a phone and do not need to install an authenticator app, but receiving an SMS only provides limited evidence: the person entering the code currently has access to messages sent to that number.

In the **SMS Voice Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this lesson focuses on SMS. The goal is to design how SMS is used when users lose their password, MFA, passkey, or authentication device, while controlling the risk of account takeover. Voice calls are only mentioned to clarify the boundaries of a fallback option targeting the same phone number.

## 1. What does SMS prove?

A valid SMS code can prove access to the receiving channel at the time of verification, provided the code has not been leaked or forwarded. It does not by itself prove that the person entering the code is the legal subscriber, the previous owner of the account, or the person holding the exact registered device.

Three questions must be distinguished:

| Question | Evidence to examine |
| --- | --- |
| Is the phone number syntactically valid? | Format parsing, country code, and SMS capability information when available |
| Did the requester receive the code at that number? | An SMS challenge verified correctly, within expiry, and in the right context |
| Which recovery action is this evidence sufficient for? | Account policy, purpose, number binding history, and independent evidence |

A valid number format does not prove the number is active. A provider reporting a message as delivered also does not prove the account owner received or entered the code. Verifying a number at registration time does not guarantee it still belongs to the same person months later.

SMS and a voice call to the **same number** are not two independent pieces of evidence. If control over receiving messages and calls at that number has been compromised, both channels can be affected together. Similarly, check whether a backup email can be recovered through that same phone number before treating the two pieces of evidence as independent.

NIST classifies using the public switched telephone network for out-of-band verification as restricted and recommends evaluating signals of SIM swap, number porting, or device change. This does not mean SMS is banned in every product; adoption should align with the standard's scope and risk assessment. [NIST SP 800-63B, authentication over the telephone network](https://pages.nist.gov/800-63-4/sp800-63b.html#pstn).

## 2. Choose the role of SMS before building endpoints

The team must decide whether SMS is primary evidence, supplementary evidence, or merely a notification channel for each recovery type. A single "SMS succeeded" outcome should not unlock all permissions on an account.

The following table is an **illustrative policy**, not a rule applicable to every system:

| Scenario | Role of SMS in the example | Subsequent condition |
| --- | --- | --- |
| Forgotten password, standard account, stable bound number | May be sufficient for proving code receipt under approved policy | Allow password reset only; existing MFA remains intact |
| Lost MFA app but another strong registered method remains | Supplementary evidence if needed | Prefer using the remaining method; do not disable MFA solely because SMS succeeded |
| Lost passkey on one device | May support a recovery step | Check another passkey, synced keys, or a new key enrollment flow per policy |
| Lost all methods, account with administrative privileges or sensitive data | SMS is insufficient to complete on its own | Requires a pre-designed stronger verification workflow |
| Phone number recently changed, SIM swap signal present, or loss of number access | Do not rely solely on SMS sent to that number | Switch to independent evidence or controlled support |

Passkey recovery is not recovering a private key via text message. When the old key is unreachable, an approved flow may allow registering a new key; SMS only contributes evidence as defined by that flow's policy.

For high-value applications or sensitive data, prioritize stronger methods and avoid letting SMS become a path to downgrade protection. OWASP highlights the risks of SMS and requires that MFA recovery flows do not create an MFA bypass. [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa).

## 3. Bind the phone number before recovery is needed

A number should only be used as a recovery destination after going through an appropriate binding flow. An illustrative flow includes:

1. The user acts within a session authenticated strongly enough to add a recovery method.
2. The server parses the number with country context, normalizes it to a consistent international format such as E.164, and retains necessary display metadata.
3. The server sends a purpose-specific challenge to verify receipt capability at the new number.
4. After correct entry, the system records the verification timestamp, binding source, and number version.
5. Policy determines when the new number becomes eligible for sensitive recovery; change notifications are sent via appropriate registered channels.

Verifying the code in step 3 only proves access to the new number. Authorization to attach that number to the account comes from the session or verification flow in step 1. These are two distinct conditions.

Do not allow someone locked out of an account to submit a new number, receive an OTP at that number, and use the result as proof of owning the old account. An attacker can receive a code at their own number in the exact same way.

A minimal data model might include:

| Field | Meaning |
| --- | --- |
| `phoneRef` | Internal identifier to reference the number, avoiding exposing the full number across APIs |
| `accountId` | Linked account |
| `normalizedNumber` | Normalized number, protected as personal data |
| `version` | Incremented when the phone binding changes |
| `verifiedAt` | Timestamp when message receipt capability was verified |
| `recoveryEligibleAt` | Timestamp when policy allows use for recovery |
| `status` | For example `PENDING`, `ACTIVE`, `SUSPENDED`, `REMOVED` |

The challenge must be bound to `phoneRef` and the binding version. If the user changes or removes the number while a challenge is pending, the old code must no longer authorize recovery based on the superseded binding.

Numbers shared within a family or organization also need a clear policy. Do not assume a phone number is a unique, immutable identifier of a single person. If the product allows multiple accounts to share a number, account for the fact that an incident on that number affects multiple accounts and shared sending quotas can impact multiple users.

## 4. Threat model of the SMS channel

Risks are not limited to guessing a short code. The entire path from number binding to recovery authorization must be examined.

| Threat | What can happen | Design implication |
| --- | --- | --- |
| SIM or eSIM swap | Someone else receives SMS meant for the registered number | SIM change signals may force independent evidence requirements |
| Unauthorized number porting to another carrier | Control of receiving messages/calls is transferred away | Do not treat number history on the account as a guarantee of current control |
| Recycled and reassigned number | The new owner receives messages meant for the previous subscriber | Manage number lifecycle, prompt for updates, and restrict overly stale bindings in sensitive scenarios |
| Real-time relay phishing | User gives the code to a spoofed site or impersonator | Short-lived codes can still be used immediately; SMS does not replace phishing-resistant mechanisms |
| Lost, unlocked phone, or malware reading messages | Code is seen or intercepted by someone else | Do not treat SMS as independent from the security of the receiving device |
| Interception along routing path or intermediary service | Content is leaked or rerouted | Limit post-verification permissions, secure integrations, and avoid putting sensitive data in messages |
| Bulk sending or SMS pumping | Victim is harassed, system incurs costs | Multi-dimensional rate limiting and monitoring of sending routes and budgets |
| Data leakage from APIs, logs, or callbacks | Exposure of numbers, codes, or account state | Mask data, enforce access control, verify callback sources, and avoid logging secrets |

A notice saying "do not share this code" helps users, but it does not create a cryptographic binding to the legitimate website. An attacker can still relay the code if the user enters it into a fake interface.

A waiting period before changing factors provides an opportunity for detection and objection, but it does not by itself resolve the fact that the number already belongs to an attacker. If the waiting period expires and the system only re-checks the same compromised number, the evidence remains as weak as before.

## 5. Risk-based decision making and data states

Before sending SMS, the server can evaluate the age of the phone binding, when the number was changed on the account, SIM swap or porting events when supported by data sources, the accessing device, recovery history, and the sensitivity of the action. Re-evaluate before granting continuation or completion if significant changes occur.

Risk signals help select evidence requirements. A familiar IP address, approximate location, or device cookie does not by itself become an authentication factor replacing lost evidence.

For carrier or provider data, at least three states are needed:

| State | Interpretation |
| --- | --- |
| `DETECTED` | A risk event matching defined conditions occurred |
| `NOT_DETECTED` | The data source was checked, is fresh, and reported no events within supported coverage |
| `UNKNOWN` | Route unsupported, service error, missing data, or stale result |

`UNKNOWN` is not equivalent to `NOT_DETECTED`. Even `NOT_DETECTED` only describes the result within the observable data scope and does not guarantee the number has not been compromised.

For example, Twilio's SIM Swap documentation notes that coverage depends on the carrier and cases exist where no data is returned. Therefore, the design must distinguish missing signals from negative results; do not assume every number in every country is fully covered. [Twilio Lookup SIM Swap](https://www.twilio.com/docs/lookup/v2-api/sim-swap#coverage).

An illustrative decision table:

| Context | Internal decision |
| --- | --- |
| Eligible number, standard action, no suspicious signals per policy | May send SMS and record remaining evidence requirements |
| Recent SIM swap or number recently changed on the account | Require independent evidence; may suspend SMS's recovery role |
| No carrier data available, standard action | Apply policy for undetermined data, using other available evidence |
| No carrier data available, administrative privilege recovery | Do not auto-approve because the check service failed; route to a stronger flow |
| User lost access to the receiving number | Use another registered method or an appropriate controlled support flow |

What counts as "recent" must be defined in product policy. A SIM change can be a legitimate subscriber action, so this event is grounds for requiring additional evidence rather than proof of fraud on its own.

## 6. End-to-end SMS recovery flow

A secure flow must separate request intake, message delivery, code verification, and recovery decision:

1. Accept the account identifier and recovery purpose; apply automation controls before incurring significant cost.
2. Look up an eligible phone binding on the server side. Public responses must not reveal whether the account exists.
3. Evaluate whether SMS is permitted and what supplementary evidence is needed.
4. If permitted, issue a challenge bound to the account, flow, purpose, and phone binding version.
5. Record quotas and durable delivery work within an appropriate coordination mechanism.
6. The delivery worker re-checks eligibility conditions, then dispatches the code via the provider.
7. The user enters the code into the active matching flow.
8. The server checks expiration, attempt counts, context, and phone binding; accepts a valid code via an atomic consumption operation.
9. Record completed SMS evidence. If other conditions remain, continue collecting them.
10. Only when policy allows, grant narrowly scoped continuation authority and perform the approved recovery step.

```mermaid
sequenceDiagram
    participant U as User
    participant R as Recovery Service
    participant P as Policy & Data
    participant S as SMS Provider
    U->>R: Recovery request
    R->>P: Check phone binding, risk, quotas
    P-->>R: Decision and required evidence
    R-->>U: Appropriate public response
    opt SMS permitted by policy
        R->>P: Store challenge and delivery job
        R->>S: Dispatch code via delivery worker
        S-->>U: Message containing code
        S-->>R: Delivery status
        U->>R: Enter code in the right flow
        R->>P: Verify and consume code once
        P-->>R: SMS evidence completed
        R-->>U: Next step per policy
    end
```

Delivery callbacks are not on the authorization path. Even when the provider reports `DELIVERED`, the flow must still wait for the requester to prove code receipt by entering the correct code. A late-arriving callback cannot reactivate a used or expired code.

## 7. Contract of the SMS challenge

The challenge must contain or reference sufficient data for the server to identify the exact evidence being verified:

| Data | Purpose |
| --- | --- |
| `challengeId`, `flowId` | Bind the verification attempt to a specific flow |
| `accountId`, `purpose` | Prevent using the code for another account or operation |
| `phoneRef`, `phoneVersion` | Bind to the approved phone binding |
| `expiresAt`, `status` | Determine whether the code is still usable |
| `failedAttempts`, `sendCount` | Control code guessing and message dispatch |
| Secret verification value | Verify the code without writing plaintext codes to unnecessary places |
| Policy version or evidence requirements | Support continuation authorization and decision explainability |

An example configuration used in this lesson might use a six-digit code, a five-minute TTL, a maximum of five failed attempts, three sends (initial send plus two resends), and a minimum resend cooldown of 30 seconds. These are illustrative design parameters; security is not guaranteed merely by matching these numbers.

Mandatory design properties matter more than specific parameter values:

- Codes are generated using a cryptographically secure random number generator and preserve leading `0` digits.
- Codes are accepted only for the matching challenge, purpose, and flow context.
- When `now >= expiresAt`, the code is rejected even if the record still exists in the database.
- Successful verification consumes the code once only, even under concurrent requests.
- Resending does not grant additional guessing attempts or extend expiration indefinitely.
- Starting a new challenge does not clear aggregate limits per account and destination.
- Changing or removing the phone binding invalidates authorization for challenges tied to the old version.

If the application manages short codes itself, storing only a fast unkeyed hash like `SHA-256(otp)` leaves it vulnerable to offline brute-forcing due to the small code space. A keyed verification mechanism with separately managed keys can be used, such as an HMAC over a structured representation of the challenge, purpose, and code. If the code must be retained for resends, the delivery payload must be encrypted with restricted access and retention. This design is specific to short-lived OTPs, not for storing user passwords.

If the provider manages both code generation and verification, the application must still bind the provider's verification identifier to the internal account, purpose, and flow state. Do not accept an arbitrary success result from the client and trust that it belongs to the account under recovery.

## 8. Abuse prevention and privacy protection

Quotas need multiple scopes because each scope protects a different resource:

| Scope | What needs protection |
| --- | --- |
| Challenge or flow | Prevent repeated sending and unlimited code guessing in one attempt |
| Account | Prevent bypassing limits by opening multiple flows or switching channels |
| Normalized destination number | Reduce harassment to the same number across multiple accounts or purposes |
| IP, request source, and device signals | Reduce automated traffic; account for shared IPs |
| Country, carrier route, and total budget | Control cost abuse and sending spikes |

Do not increment counters only when a message is reported as delivered. Reserve quota when accepting a send request so multiple pending requests cannot collectively exceed the budget. Duplicate requests caused by network errors must use idempotency: the same logical operation neither triggers an extra send nor double-charges internal quotas.

Send quotas do not replace verification attempt quotas. Someone receiving a single message could still submit vast numbers of guesses if the verification endpoint is unrestricted.

The recovery initiation endpoint should return a generic message, such as:

> If the information matches, the system will process the request via your registered recovery method.

Do not return internal reasons like "number recently had a SIM swap", "account has no phone number", or the full stored number to someone who only knows an account identifier. HTTP status codes, response timings, masked addresses, and rate-limit messages must also be designed not to become account enumeration signals. A flow just created from an account name does not prove authorization to view another person's contact details.

Once the user is in a sufficiently trusted context, a masked number may be displayed according to privacy policy. Never put full numbers, OTPs, cookies, or continuation tokens into logs, traces, URLs, or UI analytics systems.

Repeated SMS requests by an outsider must not automatically lock normal login or revoke valid sessions. The abused recovery flow can be throttled while keeping recovery paths via other strong evidence intact. Acknowledge that per-number rate limits can still be used to exhaust a victim's quota; support design must handle this via appropriate verification rather than dropping controls on request.

## 9. Message content and provider integration

Messages should be concise, clearly stating the service name, purpose, code, and a warning not to share it. The example below uses a fictional service name:

```text
HocLap: Ma khoi phuc tai khoan cua ban la <OTP>.
Ma het han sau 5 phut ke tu khi cap. Khong chia se ma nay.
```

This is an illustrative template, not a real production payload. In a real system, phrasing around expiration must match the server-enforced expiration timestamp, especially when queues or carriers delay delivery.

Do not include passwords, full account identifiers, sensitive personal data, or broadly scoped tokens in SMS. Avoid login links in this example to keep the experience unambiguous: the user enters the code into the flow they intentionally opened.

Deliverability depends on routes, carriers, coverage, roaming, and recipient settings. Having a phone does not guarantee SMS receipt. Before launching in a market, test actual deliverability and provider operational procedures on that route. Message length and character encoding also affect multi-part segmentation and cost, so test actual localized templates.

Separate at least two status groups:

| Group | Examples |
| --- | --- |
| Verification challenge | `ACTIVE`, `VERIFIED`, `EXPIRED`, `BLOCKED`, `CANCELLED` |
| Delivery attempt | `QUEUED`, `SUBMITTED`, `DELIVERED`, `FAILED`, `UNKNOWN` |

If a provider API times out, the appropriate status may be `UNKNOWN`: it is unclear whether the request was accepted. Do not immediately refund quota and repeatedly send new codes. Use a stable request identifier, reconciliation lookup, or idempotency if the provider supports it; limit retries when outcome is uncertain.

Callbacks must be authenticated using the provider's mechanism, matched against known delivery attempts, and handled idempotently for duplicates. Never accept a client-sent `delivered=true` parameter as evidence of OTP verification.

When a queue is delayed, jobs must be skipped if the challenge has ended or is no longer eligible to send. Do not extend code expiration to compensate for carrier delays. The system should guide the user to wait appropriately, restart under policy, or use another eligible method.

## 10. APIs should reference server-side phone bindings

An illustrative contract can separate request intake from code verification:

```http
POST /account-recovery/requests
Content-Type: application/json

{
  "accountIdentifier": "<user-supplied-identifier>",
  "purpose": "RESET_PASSWORD"
}
```

```http
POST /account-recovery/flows/{flowId}/sms/verify
Content-Type: application/json

{
  "challengeId": "<challenge-reference>",
  "code": "<user-entered-code>"
}
```

The server selects the destination from eligible bindings rather than reading an arbitrary `destinationPhone` field from the recovery request. Example references must use unpredictable identifiers bound to actual context. `flowId` is not proof of account ownership.

If context is maintained via cookies, protect cookies and apply appropriate anti-CSRF controls for state-changing operations. TLS protects browser-to-server transport and TLS-enabled integrations, but it does not turn the entire SMS path into an end-to-end encrypted channel.

Internal outcomes should express specific events such as `SMS_EVIDENCE_VERIFIED` rather than collapsing into `ACCOUNT_RECOVERED`. Continuation authority is granted only when the policy evaluator confirms sufficient evidence, bound to account, purpose, and flow, short-lived, and consumed when completing the allowed action.

## 11. Completing recovery and options when the number is lost

Once recovery conditions are satisfied, the completion step must update only the approved credentials. For example, password reset authority must not simultaneously permit removing MFA, changing email, and adding a new passkey.

Session policy must consider the incident type. The system may revoke related sessions or refresh tokens upon credential changes, particularly when compromise is suspected. Merely sending or entering a code is not by itself a reason to automatically revoke all sessions. Upon completion, the user goes through login with remaining active factors per policy.

Security notifications should be sent via appropriate registered channels so the account owner knows a recovery or method change occurred. If the phone number itself is suspected compromised, notifying only that number provides no detection capability to the owner.

When users lose SMS access, pre-arranged alternatives are needed, such as another passkey, saved recovery codes, a valid independent method, or an appropriate supported verification process. Do not promise that every account can be recovered if the product lacks sufficient alternative evidence.

Switching to a voice call on the same number can improve reachability in some delivery scenarios, but it does not solve a compromised or reassigned number. Channel switching must also share aggregate limits and relevant risk policies, avoiding turning fallback into unlimited sending.

## 12. Practical examples and properties to verify

Minh forgot the password for a learning account. A recovery number was linked earlier, has not changed on the account, and policy allows SMS to satisfy the password reset proof step. Minh enters the correct code in the active flow, receives authority solely to set a new password, and logs in again. If the account still has MFA, the MFA requirement continues to apply; the SMS code does not remove that factor.

In another scenario, an administrative account requests an MFA change from an unfamiliar device right after a SIM swap event reported by a data source. Even if the requester enters the correct OTP, the illustrative design only records SMS channel access and requires independent evidence under administrative procedures. A valid code does not make the risk signal disappear.

If Minh's number was recycled and reassigned to someone else, the new owner could receive codes sent to the old binding. This case shows that past number verification alone cannot guarantee long-term security. Sensitive actions must weigh history, risk level, and other evidence while helping users update or remove numbers they no longer control.

During implementation, verify the following properties across application, data, and provider boundaries:

| Scenario | Expected property |
| --- | --- |
| Requester supplies a new number during recovery | Does not redirect destination away from the approved binding |
| Valid code meant for a different purpose | Does not grant authority for the current action |
| Challenge tied to a removed phone binding version | Rejected at verification or prior to authorization |
| SIM swap event arrives while waiting for code entry | Re-evaluates recovery eligibility |
| Risk service returns missing data | Keeps undetermined state; does not assume safe |
| Provider reports delivered without a valid code entered | Does not grant continuation authority |
| Two concurrent requests submit the valid code | Consumes the challenge and grants business outcome once only |
| Expired or already-used code | Does not become valid again due to resends or late callbacks |
| Switching from SMS to voice on the same number | Not counted as two independent factors or exempt from quotas |
| Attacker exhausts sending quota | Does not automatically lock normal login or revoke valid sessions |
| Delayed delivery or duplicate send due to network error | Does not extend code validity or mint extra verification grants |
| Existing vs non-existent account | No reliable public difference allowing account enumeration |

Tracking acceptance, delivery, verification success, expiration, step-up evidence rates, and per-route costs helps detect both operational faults and abuse. Observability data should use internal references or masked values, with appropriate access controls and retention. A useful SMS channel must be judged by its ability to help legitimate account owners complete intended actions within acceptable risk while maintaining verification boundaries throughout the flow.
