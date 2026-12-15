# Telephony delivery risks: Risks of delivering recovery codes via SMS and voice calls

## 1. Delivered code does not mean recovering the right person

SMS and automated voice calls help users continue account recovery when they no longer have a password or an authentication device. However, a phone number is a routing address managed by telecommunications systems. Control over receiving messages or calls at that number can change without the application knowing immediately.

A recovery flow must distinguish three outcomes:

- **Send request accepted:** the application or provider system received the job.
- **Message or call delivered:** infrastructure reported a delivery status according to the provider's definition.
- **Recovery evidence accepted:** the server verified the code, checked context, and determined the evidence suffices for a specific action.

Only the final outcome can lead to recovery authority. Even when the correct code is entered, the level of authority must still depend on risk policy, especially when the user requests changing MFA, registering a new passkey, or revoking old devices.

This lesson focuses on what can happen along the code delivery path and how to design systems so telecom failures do not become account takeover paths.

## 2. Identify the delivery chain and trust boundaries

An SMS request typically traverses multiple components. A voice call may pass through a voice provider, telephone networks, an enterprise PBX, or forwarding services.

~~~mermaid
flowchart LR
    A[Recovery flow] --> B[Risk policy and rate limits]
    B --> C[SMS or Voice provider]
    C --> D[Carriers and transit routes]
    D --> E[Registered phone number]
    E --> F[Device, PBX, or voicemail]
    F --> G[Actual recipient]
    C -. Delivery status .-> H[Callback handler]
    H --> I[Delivery record]
    G --> J[Enter code in recovery session]
    J --> K[Server verifies evidence]
    K --> L[Action permitted by policy]
~~~

The application typically controls challenge creation, destination selection, and code verification. The application does not inherently control who holds the SIM, forwarding configurations, or voicemail access.

Four risk groups must be tracked:

| Group | Design question | Example consequence |
| --- | --- | --- |
| Code confidentiality | Who can read or hear the code in transit? | Someone else uses the code before the account owner |
| Right recipient | Does the registered number still belong to the user? | Code reaches a recycled number's new owner |
| Availability and timing | Does the code arrive on time and in order? | User enters an old code or gets locked out of recovery |
| Resource abuse | Who can force the system to send messages or place calls? | Cost spikes, harassment, provider quota exhaustion |

HTTPS encryption between the application and provider API protects one segment of the chain. Do not infer from this that the entire SMS or call path is an end-to-end encrypted channel controlled by the application.

## 3. SIM swaps and number porting change the recipient

### Two mechanisms to distinguish

A **SIM swap** moves a phone number's service to another SIM or eSIM profile. A **port-out** transfers the number to another carrier. Both can be legitimate user actions; when performed without authorization, someone else can receive messages or calls sent to that number.

In a takeover scenario, an attacker might:

1. Know the victim's username or email.
2. Gain control over receiving communications at the registered number.
3. Initiate account recovery.
4. Receive the code sent to that number.
5. Use the code to attempt changing credentials.

If the system only checks "code is correct", the attacker can pass through the flow without ever holding the victim's old device.

NIST classifies out-of-band verification via PSTN as restricted, requires alternative methods, and recommends evaluating device change, SIM swap, and porting signals. Changing a registered phone number is treated as binding a new authenticator. Reference [NIST SP 800-63B-4, section 3.1.3.3](https://pages.nist.gov/800-63-4/sp800-63b.html#pstn).

### Use carrier signals appropriately

Signals regarding recent SIM changes can assist decisions if the data provider offers coverage in the relevant region. When integrating, store the query timestamp, data freshness, and missing-data states.

Do not equate the following outcomes:

| Signal outcome | Proper interpretation |
| --- | --- |
| Recent change detected | Needs further evaluation alongside the requested action |
| No change recorded within data scope | No signal observed yet; does not prove the account is safe |
| Query service error | Undetermined, not a low-risk result |
| Number or region unsupported | Signal missing; apply policy for unknown data |

A legitimate user changing phones is not necessarily an attacker. Therefore, risk signals should lead to independent verification or policy-driven handling rather than indefinitely locking the account automatically.

## 4. Recycled phone numbers break long-term ownership assumptions

Users may abandon an old number while forgetting to remove it from online accounts. Once the number is reassigned, the new holder may receive recovery messages still sent to the old address.

Example:

- In January, Minh registers an account using number A.
- In June, Minh stops using number A but keeps it linked to the account.
- Later, the carrier assigns number A to someone else.
- A recovery request sending a code to number A can reach the new person.

In this case, no unauthorized SIM swap is needed. The link record between the account and the number is simply stale.

Research by Kevin Lee and Arvind Narayanan at Princeton analyzes how recycled numbers lead to account takeovers via recovery. That study examined U.S. carriers; sample rates should not be treated as universal risk rates across all countries. See [Security and Privacy Risks of Number Recycling at Mobile Carriers in the United States](https://collaborate.princeton.edu/en/publications/security-and-privacy-risks-of-number-recycling-at-mobile-carriers/).

Design options addressing this risk include:

- Providing actions to update or remove numbers while users are still signed in.
- Prompting users to review recovery methods at appropriate times.
- Weighing phone binding age and usage history alongside other evidence.
- Applying stronger checks when a long-dormant account suddenly recovers using only a phone number.
- Preparing backup codes or independent methods before users lose access.

Verifying an SMS code today proves capability to receive a code at that moment. It does not by itself prove the recipient is the historical owner of the account.

## 5. Channel-specific risks of SMS, voice calls, and receiving devices

### SMS can be exposed after reaching the device

Even when the delivery route works properly, codes can still appear on lock screens, synced devices, or apps permitted to read related notifications. Shared phones also weaken the assumption that only one person can read the code.

Message design should minimize included data: do not send new passwords, full account details, or multiple secrets in the same message. Codes should be bound to a specific purpose so recipients have context to spot unusual requests.

A sender ID or branded thread can assist recognition, but should not be treated as proof enough for users to trust every request asking for a code.

### Voice calls can be forwarded or reach voicemail

A call to a registered number may:

- Be forwarded to another number.
- Route through a PBX accessible to multiple people.
- Be answered by an IVR.
- Fall into voicemail.
- Be recorded or played over speakerphone in a shared space.

Hence, "call connected" status does not identify who heard the code.

One option to reduce reading codes straight into voicemail is requiring interaction before speaking the code, such as pressing a key. However, this step is only an auxiliary control: attackers can interact too, and answering machine detection can misclassify calls. Do not raise identity assurance solely because a keypress occurred.

If policy prohibits leaving codes in voicemail, voice playback, replays, and handling when no human answers must be designed accordingly. Recording or transcription features must also be reviewed since they can create extra copies of the code.

### SMS and voice calls to the same number share risk

When routing control over a number has been shifted, both SMS and voice calls can reach the same unauthorized party. Switching from SMS to voice does not create an independent factor.

Distinguish:

- **Changing delivery mechanism:** trying a voice call because the text message did not arrive.
- **Changing evidence:** using another registered method that does not rely on the suspected number.

Only the second option can resolve compromised control over a phone number, depending on the actual independence of the alternative method.

## 6. Delays, losses, duplicates, and out-of-order events must be anticipated

### Codes arriving after expiration

Messages can sit in queues, devices can lose signal, users may be roaming, or networks can experience outages. Subsequent successful delivery does not alter the server-enforced expiration of the challenge.

In an illustrative design:

- The challenge expires shortly after issuance.
- Unsent jobs must check that the challenge is still active before calling the provider.
- If the provider supports queue TTLs, configure them to align with remaining validity.
- The server always checks expiration at verification, even if the message just arrived.
- A late delivery-success callback must not revive an expired challenge.

Specific durations must balance risk against delivery characteristics. Extending code lifetimes indefinitely to compensate for slow networks widens the window for using leaked codes.

### Old codes arriving after new codes

When users request a resend, the first message can arrive after the second. If each issuance creates a new code, users can easily pick the wrong one.

Policies must be defined clearly:

| Policy | What to manage |
| --- | --- |
| Resend the currently active code | Do not extend expiration or reset attempt budgets just for resending |
| Issue a new code and supersede the old one | Atomically invalidate the prior generation and guide the user to use the latest message |
| Allow multiple codes simultaneously | Assess the expanded attack surface and consumption logic; do not default to this option |

Avoid unintentionally mixing policies when failing over across providers or switching to voice.

### API timeouts are undetermined outcomes

An application request timing out does not mean the provider never received it. Calling again immediately can trigger two billable messages or calls.

Systems should maintain internal request IDs and reconciliation capability. Rely on API idempotency only where confirmed for the specific product and endpoint. When unsure whether the prior request was created, treat the state as unknown rather than assuming failure.

Retries must be bounded, appropriately backed off, and aware of challenge expiration. Never retry indefinitely across multiple providers.

### Filtering, line types, and content formatting

Some routes block certain content, lack support for a sender type, or cannot deliver to specific line types. Do not infer a wrong number or fraud from a single delivery failure.

Vietnamese diacritics and special characters can affect encoding, segmentation, and cost depending on the service. Test actual messages with providers rather than merely counting displayed characters. Phone number normalization helps avoid misrouting due to formatting, though it does not prove the recipient owns the account.

## 7. Do not use provider status as identity evidence

### Status meaning depends on the product

For example, Twilio's Messages documentation defines `delivered` based on confirmation from upstream carriers and, where available, the receiving device. That does not determine whether the reader is the account owner. See [Twilio Messages resource, Message status values](https://www.twilio.com/docs/messaging/api/message-resource#message-status-values).

For voice calls, Twilio explains that `completed` can occur when a human, IVR, or voicemail answers and audio data is transmitted. See [Twilio Call resource, Notice about completed calls](https://www.twilio.com/docs/voice/api/call-resource#notice-about-completed-calls).

These are examples from one provider. When using other services, read their corresponding definitions; never extrapolate from status names alone.

The following inferences are all insufficient:

~~~text
SMS reported delivered       -> account owner read the code
Call reported completed      -> right person heard the code
Valid callback received      -> user verified the OTP
~~~

A valid callback only proves a delivery notification was accepted from the corresponding source under the integration mechanism.

### Separate two lifecycles in the data model

One design approach maintains two independent state machines:

| Internal lifecycle | Example states | Authorized updaters |
| --- | --- | --- |
| Delivery | REQUESTED, ACCEPTED, REPORTED_DELIVERED, FAILED, UNKNOWN | Dispatcher and provider notification handler |
| Recovery | PENDING_PROOF, NEED_MORE_PROOF, GRANTED, CONSUMED, EXPIRED | Verification server and recovery policy |

The names above are an illustrative application model, not a provider API status list.

A failed send does not prove a code was wrong. A successful send must not transition directly from `PENDING_PROOF` to `GRANTED`.

A delivery record might contain:

~~~json
{
  "deliveryAttemptId": "delivery-internal-identifier",
  "challengeId": "recovery-challenge-identifier",
  "provider": "provider-a",
  "providerResourceId": "provider-message-or-call-identifier",
  "channel": "SMS",
  "destinationVersion": 4,
  "deliveryState": "REPORTED_DELIVERED",
  "reportedAt": "2026-11-23T07:30:20Z"
}
~~~

This is an illustrative internal record, not a public response. It contains no OTP, recovery grant, or full phone number.

`destinationVersion` links the delivery attempt to the contact info version used. If the phone number changes legitimately while a challenge is active, the system should apply a policy to cancel or re-evaluate the old challenge rather than quietly switching destinations on the next send.

## 8. Secure callbacks and handle late notifications

Callback endpoints must never trust JSON or form payloads merely because they include a provider resource ID. Anyone can send requests to a public endpoint.

Key responsibilities include:

1. Verify the source according to the authentication or signature scheme defined by the provider.
2. Confirm the resource belongs to the expected provider account, environment, and internal delivery attempt.
3. Validate permitted statuses and payload structure.
4. Handle duplicate and out-of-order notifications.
5. Persist delivery results without granting recovery authority.

Twilio recommends using their official signature verification libraries. What data must be verified depends on the webhook protocol, URL, and actual parameters; do not invent a generic algorithm across all products. Reference [Twilio Secure webhooks](https://www.twilio.com/docs/usage/webhooks/webhooks-security).

If the application sits behind a reverse proxy, reliably resolve the public URL for verification. Never blindly trust forwarding headers supplied by untrusted sources.

Pseudocode separating responsibilities:

~~~text
handleDeliveryCallback(httpRequest):
    event = providerAdapter.verifyAndParse(httpRequest)
    attempt = findAttemptByProviderResource(event.resourceId)

    requireExpectedProviderAccount(event, attempt)
    requireSupportedEvent(event)

    atomically:
        if eventAlreadyHandled(event, attempt):
            return ACK

        storeMinimalDeliveryEvent(event, attempt)
        updateDeliveryProjectionAccordingToProviderRules(event, attempt)

    return ACK
~~~

These functions describe responsibilities. Duplicate detection must rely on actual provider event data. Even without a stable event ID, ensure repeated updates produce no duplicate side effects.

A valid signature does not automatically prevent replay of a signed notification. If the protocol includes timestamps or replay defenses, validate them per documentation. Either way, idempotent processing and matching the exact attempt remain necessary.

A delivery-success notification arriving after a challenge is `EXPIRED` or `CONSUMED` may be saved for reconciliation. It must not:

- Extend the code's lifetime.
- Reset attempt limits.
- Create a new challenge.
- Issue a login session.
- Complete a password change or MFA removal.

## 9. Channel and provider switching must preserve risk policies

### Fallback to improve delivery

If an SMS provider has an outage, failing over to another provider can improve availability. If the user cannot read SMS but can still answer a call at that number, voice may be an allowed option.

However, a fallback mechanism must answer:

- Is this a routing failure or suspected loss of number control?
- Does the new option rely on the same suspected number?
- Which challenge and recovery session are being continued?
- Is the old code still active or has it been superseded?
- How many total sends and verification attempts remain?
- Do costs and harassment risks stay within bounds?

Never automatically switch to voice merely because an anti-abuse service blocked SMS. Changing channels can let an attacker bypass a control layer if policies are not enforced across both.

### Illustrative decision table

| Condition | Illustrative action |
| --- | --- |
| Temporary SMS delivery failure, no other risk signals | Allow bounded retries or another permitted channel |
| Signals of lost number control | Do not rely further on SMS or voice to the same number; require independent evidence |
| New number added within the recovery request itself | Do not treat that number as a trusted recovery method yet |
| Risk data provider unresponsive | Apply policy for undetermined state |
| Send budget exhausted or traffic pumping detected | Throttle sending across related channels; preserve suitable alternative recovery paths |
| All registered methods lost | Route to another approved verification workflow |

This table does not set universal time thresholds or risk levels for every service. Accounts with administrative rights, financial info, or sensitive data may require different evidence than low-privilege accounts.

If a valid passkey remains on another device or an unused backup code exists, the system can guide the user to that method per policy. Do not describe a voice call to the same number as an independent second factor simply because the UI adds another step.

## 10. Prevent traffic pumping, toll fraud, and harassment

An attacker does not need a successful recovery to cause harm. Merely forcing the system to send many SMS messages or place many calls can incur costs or harass recipients.

Twilio describes SMS pumping risks and voice verification abuse for generating billable traffic. See [Twilio Anti-Fraud Developer’s Guide](https://www.twilio.com/docs/usage/anti-fraud-developer-guide).

Recovery design requires multiple limit scopes:

| Scope | Goal |
| --- | --- |
| Per session or challenge | Curb repeated resends and automation within one flow |
| Per account or destination | Reduce harassment of one person and prevent spawning new challenges to bypass limits |
| IP, device, or signal cluster | Throttle anomalous request sources |
| Country, route, and line type | Restrict sending to unsupported areas or high-cost-risk routes |
| Service-wide | Control send rates, budgets, and provider quota exhaustion risks |
| Shared across SMS and Voice | Prevent switching channels to regain full send counts |

IP addresses are not user identities: many legitimate users may share networks, while attackers can distribute request sources. Therefore, do not rely solely on an IP counter.

For voice calls, limit call counts, duration, code replays, and calling permissions to supported regions. Call destinations must come from eligible registered methods; never expose a public API that arbitrarily calls numbers supplied by requesters.

CAPTCHAs or bot challenges can supplement traffic controls. They do not prove account ownership and require accessible alternatives.

Send rate limits must also avoid inadvertently locking all account activity for a victim. Blocking abuse on the recovery path and suspending login are two separate decisions requiring independent evaluation.

Thresholds must be enforced server-side and shared appropriately across dispatchers. A newly added provider must not automatically receive its own fresh budget for the same rate-limited request.

## 11. Handle incidents without lowering verification requirements

Suppose SMS failure rates spike suddenly on a mobile network. Remediation must restore availability while preserving policy.

An illustrative operational sequence:

1. Scope the issue using attempt records, routes, error codes, and timestamps; do not assume every failure is fraud.
2. Cap retries to avoid inflating queues and charges.
3. Inspect approved backup channels or providers.
4. Preserve send limits, challenge expirations, and evidence requirements.
5. Inform users and expose available alternative recovery paths.
6. Monitor impact after rerouting before full reopening.

Never adopt a "temporarily skip OTP due to carrier outage" measure. Likewise, support agents must not swap in a new phone number and use a code sent to that new number as sole proof.

A UI message might state:

> We couldn't complete sending the code right now. You can try again when permitted or choose another recovery method.

At public entry points, ensure wording, error codes, and response payloads do not leak whether an account exists or which number is registered. Detailed provider error codes can be reserved for operations.

A flow suspected of a SIM swap should also avoid sending alerts solely to the suspected number. If a pre-verified independent channel exists, use it to notify per policy.

## 12. Synthesis scenario: correct code but insufficient evidence

Ha lost the phone holding her MFA app and wants to recover her account. The account still has her old number attached. At the same time, the risk service records a recent SIM change.

If the system follows the sequence:

~~~text
Send SMS -> receive valid OTP -> remove MFA -> issue full session
~~~

then anyone who gained control of SMS receipt could take over the entire account.

A more cautious design will:

- Bind the request to the "recover or change MFA" action rather than treating it as a normal login.
- Evaluate the SIM change signal alongside relevant context.
- Avoid treating a voice call to the same number as independent supplementary evidence.
- Require a remaining valid independent method or route to a prepared recovery workflow.
- Grant scoped authority to perform the permitted action only when sufficient evidence is met.
- Post-change, apply policy to old methods, related sessions, and refresh tokens.
- Notify via appropriate channels to aid abuse detection.

If Ha still has a passkey on another device, clear guidance for using that method is needed. If all methods are lost, the system must take an alternative verification path; no "correct" SMS code alone solves the entire identity question.

If enrolling a new passkey is permitted after recovery, that operation generates a new key through its corresponding flow. SMS or voice calls do not recover the private key of a lost passkey.

## 13. Observe the right metrics and protect code confidentiality

Separate delivery metrics from recovery metrics:

| Metric | What can be observed | What must not be concluded alone |
| --- | --- | --- |
| Accepted send requests | Jobs entered the system or provider | User received the code |
| Reported delivery rate | Delivery rate per service definition | The right person read or heard it |
| Delivery callback latency | Elapsed time between recorded technical milestones | Exact moment the human learned the code |
| Code verification success rate | One proof step succeeded | Entire recovery is eligible |
| Recovery action completion rate | Effectiveness of the overall flow | All cases are legitimate account owners |
| Cost and volume by route | Signs of load spikes, misconfiguration, or abuse | High volume alone confirms fraud |

Provider-supplied timestamps may vary in delay or precision. When analyzing, clearly note whether measuring internal processing time, provider time, or callback response time.

Never log OTPs to investigate slow deliveries. Also audit request logs, APM tools, provider dashboards, audio recordings, and transcripts to prevent creating extra copies of secrets.

Phone numbers, provider resource IDs, and risk query data all require appropriate access controls and retention periods. Correlation IDs used for reconciliation must not become public lookup tools enabling account enumeration.

## 14. Principles to preserve in design

A telephone-based recovery design must simultaneously satisfy:

- **Destinations have history and trusted context:** newly entered numbers or numbers unchecked for too long do not carry the same value as well-managed methods.
- **Code lifecycle is independent of delivery:** delays, resends, rerouting, and callbacks must never auto-extend or revive invalidated codes.
- **Evidence is evaluated per action:** receiving a valid OTP does not imply permission to remove MFA, replace passkeys, and sign in with full access.
- **Fallbacks preserve limits:** changing channels or providers must continue anti-abuse policies and risk checks.
- **Paths exist when the phone is untrusted:** prepare independent methods prior to incidents and workflows for when users lose all methods.

Three questions determine flow quality: **where did the code go, who can likely receive it, and which actions does that evidence permit?** Telecom infrastructure mainly helps answer the first question; the recovery system must take responsibility for the remaining two.
