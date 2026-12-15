# Short code and sender policy — Sender identity and routing policy in account recovery

## 1. Why is the sending identity part of recovery design?

When users lose their password, MFA, passkey, or authentication device, the system may send a recovery code via SMS or read it via an automated voice call. Users often inspect the sender name or incoming caller ID to decide whether to read and follow instructions. Thus, choosing the sending identity simultaneously affects code deliverability, brand recognition, and spoofing risk.

A **Sender policy** is the set of rules defining which sending identity the system may use, with which provider, to which market, and for what purpose. The policy also governs how senders are rotated, how traffic fails over on errors, and when sending stops if no eligible route remains.

A complete policy must answer concrete questions: is the sender authorized, does it support the destination country, is it permitted to carry recovery content, and do backup routes preserve those same conditions?

This lesson focuses on short codes, sender IDs, and voice caller IDs in recovery flows. After this lesson, learners can design a sender inventory, select sending routes server-side, and explain why a familiar brand name is insufficient to prove either the user or the sender is trustworthy.

## 2. A short code is not an OTP code

A **Short code** is a short number used as an address to send or receive messages within an allocated scope. An **OTP** is a one-time secret inside the message body or spoken during a call.

The example below illustrates display only; the number and code do not represent real sending resources:

```text
Sender: 12345
Body: HocTaiKhoan: Ma khoi phuc cua ban la 482193.
```

Here, `12345` is the short code, while `482193` is the OTP. The user enters the OTP into the recovery flow, not the sending short code, to verify identity.

Short codes typically serve application messaging traffic. Lengths and capabilities depend on the market; do not build a global validator assuming every short code has the exact same length. Provider definitions must also be read within their specific product scope. [Twilio: What is an SMS Short Code?](https://www.twilio.com/docs/glossary/what-is-a-short-code).

For Twilio-provisioned short codes, provider documentation states provisioning is country-specific. Do not assume a short code used in market A can send to market B. [Twilio: Can Short Codes Be Used Internationally?](https://help.twilio.com/articles/223182328).

A short code is also not a standard international phone number. The system must store sender type and market scope alongside the sender value rather than prepending a `+` and treating it like an international destination number.

## 3. Distinguish sender identity types

| Identity type | What users may see | Policy checks required |
|---|---|---|
| Short code | A short numeric code | Provisioned market, usage authorization, content type, send/receive capability |
| Long code | A standard phone number | Number authorization, A2P messaging capability, and registration requirements in destination market |
| Toll-free sender | A number from a market's toll-free range | SMS capability, required verification, and supported scope |
| Alphanumeric sender ID | Text or alphanumeric name, e.g., brand name | Supported countries, pre-approved name, inability to receive replies |
| Voice caller ID | Number or name displayed on incoming calls | Outbound calling authorization, caller ID display capability, and voice route requirements |

Not every sender type is available in every market. Some are one-way only, while others accept replies; capabilities also depend on the provider and specific configuration. Never set `supportsReply=true` merely because a sender looks like a phone number.

Alphanumeric sender IDs in Twilio's SMS service are one-way channels: recipients cannot reply directly. Some countries require pre-registration before use. Therefore, a flow requiring inbound replies cannot silently substitute an alphanumeric name for a two-way number. [Twilio: Alphanumeric Sender IDs](https://www.twilio.com/docs/numbers-and-senders/alphanumeric-senders).

A phone number may support both SMS and voice, yet the system must check each capability and authorization separately. Never take a short code or alphanumeric name from SMS config and pass it directly into a voice call's caller ID field.

## 4. Trust boundary: recognition does not replace verification

Consistent branding helps users recognize messages. However, the identity shown on screen can be altered by network routing, device contacts, filtering, or spoofing. An incoming number and a familiar voice are also insufficient to prove a call actually came from support.

Three kinds of evidence must be separated:

| Evidence | What can it support? | What is it insufficient to conclude? |
|---|---|---|
| Sender displays expected familiar name | Helps user recognize the message | Content is definitely legitimate or caller is trustworthy |
| Provider reports sent or delivered | Observing transmission status | Account owner read or verified the code |
| Requester enters valid active OTP in right flow | Evidence of channel control at that time, per policy assumptions | Person automatically gets MFA removed, passkey changed, or full account access |

Dedicated short codes and registered alphanumeric IDs improve sender governance. They do not make SMS cryptographically phishing-resistant or eliminate code theft via social engineering.

NIST classifies out-of-band verification over PSTN, including SMS and voice, as restricted within its authentication guidance. The document also recommends evaluating SIM change, device change, and number porting signals. This provides a basis for channel risk assessment rather than concluding all phone recovery flows are banned. [NIST SP 800-63B-4, section 3.1.3.3](https://pages.nist.gov/800-63-4/sp800-63b.html#authentication-using-the-public-switched-telephone-network).

If a user receives SMS and voice calls on the same number, both delivery methods still largely depend on the same phone channel. Do not count them as two independent pieces of evidence simply because one is text and the other is audio.

## 5. Build an owned sender inventory

Instead of scattering `from` strings across source code, the system should maintain a server-managed sender inventory. Each entry represents a sending resource and its permitted usage scope.

| Attribute | Role |
|---|---|
| `senderRef` | Stable internal identifier, not a secret |
| `senderType` | Distinguishes short code, long code, alphanumeric ID, and voice caller ID |
| `providerRef`, `providerAccountRef` | The actual authorized provider and account |
| `senderValueRef` | Reference to the sender value in operational configuration |
| `destinationMarkets` | Permitted destination markets |
| `capabilities` | Send SMS, receive SMS, voice call, or other confirmed capabilities |
| `approvedPurposes` | Approved purposes, such as account recovery |
| `approvalState`, `approvalEvidenceRef` | Status and evidence of usage rights or required registration |
| `effectiveFrom`, `effectiveUntil` | Validity window of internal policy or time-bound rights |
| `templateRefs` | Message templates permitted through this sender |
| `owner`, `policyVersion` | Responsible team and change version |
| `operationalState` | Whether active, suspended, or retired |

Not every sender has a registration certificate with a fixed expiration date. `approvalState` represents the internal determination that applicable conditions are satisfied; the basis for that determination must be recorded. A "no pre-registration required" status must also be confirmed against current documentation and contract scope rather than assuming all senders are valid by default.

Lifecycle states can be modeled as follows:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_REVIEW: Gather usage rights and scope
    PENDING_REVIEW --> ACTIVE: Eligible and verified
    ACTIVE --> SUSPENDED: Incident or condition change
    SUSPENDED --> ACTIVE: Re-confirm conditions
    ACTIVE --> RETIRED: Decommission resource
    SUSPENDED --> RETIRED: Revoked or terminated
```

Before each send, select only entries that are `ACTIVE` and within approved scope. Never send through a sender pending confirmation just to test whether carriers accept it.

For dedicated short codes, clearly designate which organization and program owns them. For shared resources, understand provider limits around brand recognition, reply routing, and tenant isolation. Availability or permission for shared usage must be confirmed in the specific market; never assume this model is universally supported.

## 6. Server-side sender selection

Users may pick an allowed recovery channel, but they must never specify `from`, caller ID, provider account, or sending route. Destination account, receiving number, and channel status must come from the server-established recovery record.

Receiving numbers can be stored in normalized international format, typically E.164. Number parsing determines the numbering plan and destination market; UI language, IP country, or roaming location do not change the destination number's home country. For shared country codes or ambiguous ranges, use proper parsing data rather than naive string prefix checks.

A route selection sequence might look like:

```text
selectSender(recoveryFlow, requestedChannel):
    verify caller is authorized for this recoveryFlow
    load bound destination number from server record
    verify channel remains eligible for recovery purpose
    determine destination market using appropriate phone number data

    fetch approved routes from policy
    keep only routes that:
        are ACTIVE and currently effective
        support the destination market
        support requestedChannel
        are authorized to use the sender on the exact providerAccount
        are permitted for ACCOUNT_RECOVERY content
        support the selected template and locale
        do not violate quotas or cost limits

    if list is empty:
        return no eligible route status
        guide toward alternative recovery method per policy

    rank by availability, deliverability, and operational priority
    return dispatch plan containing senderRef and policyVersion
```

Eligibility filtering must execute before cost or delivery-rate optimization. A cheap but unauthorized route does not become valid just because the primary route is failing.

Providers may auto-select senders from a pool. For example, Twilio Messaging Services have rules to auto-pick an alphanumeric sender or short code matching a country. Therefore, control both the resource list in the pool and automatic selection behavior rather than checking only the sender string the application intends to use. [Twilio: Alphanumeric Sender IDs in Messaging Services](https://www.twilio.com/docs/messaging/services/alphanumeric-sender-ids-in-messaging-services).

If a pool cannot be constrained to recovery policy, use a separate sending configuration or service so all automatic choices remain within the approved set. Logical separation does not require buying a separate short code for every purpose; the core requirement is controlling actual usage scope.

## 7. Auditable policy configuration example

The following example is a hypothetical internal model. `MARKET_A` is an illustrative market label, not a real country code. Reference values must be replaced with verified resources prior to deployment.

```yaml
policyId: recovery-sender-policy
version: 7
purpose: ACCOUNT_RECOVERY

routes:
  - routeId: market-a-sms-primary
    destinationMarket: MARKET_A
    channel: SMS
    senderType: SHORT_CODE
    senderRef: recovery-shortcode-market-a
    providerRef: provider-a
    providerAccountRef: recovery-account-a
    approvalState: APPROVED
    operationalState: ACTIVE
    approvalEvidenceRef: approval-record-a
    templateRef: recovery-otp-vi-v2
    allowedFallbackRouteIds:
      - market-a-sms-secondary

  - routeId: market-a-sms-secondary
    destinationMarket: MARKET_A
    channel: SMS
    senderType: ALPHANUMERIC
    senderRef: recovery-brand-market-a
    providerRef: provider-b
    providerAccountRef: recovery-account-b
    approvalState: APPROVED
    operationalState: ACTIVE
    approvalEvidenceRef: approval-record-b
    templateRef: recovery-otp-vi-v2
    allowedFallbackRouteIds: []

constraints:
  allowClientSelectedSender: false
  allowUnlistedFallback: false
  requireEligibilityRecheckBeforeDispatch: true
  allowAutomaticVoiceEscalation: false
```

The line `approvalState: APPROVED` is configuration data only; it does not grant sender permissions at the provider. Operational processes must reconcile `approvalEvidenceRef` against actual resources and scope. Both example routes are valid only if the hypothetical market genuinely supports them and each provider granted corresponding authorization.

Policies must be validated on change and on load: do fallback routes exist, share the same purpose, avoid loops, and do all pool senders stay within allowed scope? Configuration updates must record a version and accountable owner.

If a queued job waits long enough for policy or approval state to change, re-check immediately before dispatch. Never proceed solely because the job was accepted while the sender was still active. Log both the planned policy version and the dispatch-time check result to explain decisions later.

## 8. Rules specific to voice recovery

A call reading an OTP requires an outbound number or caller ID meeting provider and market conditions. For instance, Twilio's Calls API requires the `From` caller ID to be a Twilio number or a verified outgoing caller ID on that account. That is a requirement of that product, not a rule allowing any SMS alphanumeric ID to serve as a voice identity. [Twilio Call Resource, From parameter](https://www.twilio.com/docs/voice/api/call-resource).

Voice policy should clearly define:

- Permitted outbound numbers and verified display capabilities.
- Language, voice profile, speaking rate, and maximum replay count.
- Limits on duration, call attempts, and cost budget.
- Handling for no answer, voicemail, call forwarding, and shared numbers.
- Rules for recording, transcription, and storing data containing codes.

Illustrative script:

> This is an automated call from HocTaiKhoan regarding your recent recovery request. Your code is 4, 8, 2, 1, 9, 3. Enter the code only in the official app or recovery page currently open. Do not read this code to anyone else.

Do not include passwords, full email addresses, or sensitive account info in the greeting. If the call routes to voicemail, the code can become persisted data in another system. Policy must decide whether that risk is acceptable; answering machine detection is not 100% accurate.

If a keypress step precedes reading the code, that action only shows call interaction occurred. It does not prove the account owner's identity. Also never transfer recovery authority based on a call connecting or completing.

Voice can assist users who do not receive SMS, but systems should not automatically place repeated calls after every send failure. Users must be informed and actively opt into switching channels per policy while remaining subject to flow-wide quotas.

## 9. Content policy must align with the sender

Content should identify the application, state the recovery purpose, provide the code, and warn against sharing. Never mix promotional messages into templates approved for security purposes.

Illustrative example of an unaccented SMS:

```text
HocTaiKhoan: Ma khoi phuc la 482193, hieu luc toi da 5 phut.
Chi nhap ma tren ung dung/trang khoi phuc chinh thuc. Khong chia se ma.
```

Real codes are generated per challenge; the value above is purely illustrative. If the system uses an absolute deadline or substantial queue wait times, messaging must reflect how expiration is calculated. The phrase "valid up to five minutes" does not mean late messages gain an extra five minutes.

Display names and templates must match approved profiles. Never alter brand names using requester-supplied input. In multi-tenant systems, branding must also come from the established tenant's configuration, avoiding sending one organization's message using another's sender.

Prefer instructing users to enter the code on the official page or app they already have open. If links are included, use only system-controlled domains covered by approved policy; never construct URLs from arbitrary parameters or use obscure URL shorteners.

Vietnamese diacritics can alter character encoding and SMS segment counts depending on content and provider. Test actual rendered templates after interpolation, because extra segments affect cost, latency, and whether users see complete instructions. Switching to unaccented text is a product choice weighing readability, not a mandatory rule for all markets.

For one-way senders, never instruct users to reply directly for support or opt-out. For example, Twilio documentation requires a different opt-out mechanism for alphanumeric senders because recipients cannot text `STOP` to an alphanumeric name. Policy must implement mechanisms fitting the channel and applicable requirements. [Twilio: Alphanumeric Sender IDs](https://www.twilio.com/docs/numbers-and-senders/alphanumeric-senders).

## 10. Bind send requests to the exact recovery flow

An API might accept a request like this once a flow is established:

```json
{
  "recoveryFlowId": "rf_example",
  "channel": "SMS",
  "idempotencyKey": "send-example-001"
}
```

This is an application message pattern, not a direct SMS-sending API. The server must also verify the flow-binding credential, such as a protected cookie or secret token. A public `recoveryFlowId` alone does not grant permission to send.

The server pulls destination number, tenant, purpose, and template from trusted records. Never accept a new phone number and treat successful delivery to that number as recovery proof for an old account. Changing recovery channels requires separate verification and approval scaled to risk.

A dispatch plan should bind:

```text
dispatchId
recoveryFlowId + challengeId
accountRef + tenantRef
purpose + destinationBindingVersion
routeId + senderRef + policyVersion
providerRef + providerAccountRef
templateRef + locale
expiresAt + idempotencyKey
```

There is no need to send all of this data to the browser. This binding prevents a job from one flow from using another flow's sender or destination, and enables reconciling callbacks against the exact provider account.

Before calling the provider, re-verify the challenge is active, unconsumed, and not superseded, and that the destination channel still meets policy. On retries of the same send request, do not spawn unlimited new challenges or reset code expiration. Idempotency keys must be bound to the flow and request payload; reusing the same key while changing channel or payload must never silently execute a different send.

## 11. Separate delivery status from recovery status

Sending states may include:

```text
PLANNED → SUBMITTED → ACCEPTED → DELIVERED
                       └────→ FAILED
            └───────────────→ UNKNOWN
```

Exact names and semantics depend on the provider. Applications should retain raw status codes and map them to an internal model rather than assuming every provider shares one event sequence.

`ACCEPTED` usually only indicates a party took the job. `DELIVERED` is a delivery signal within the route's capability. Neither state transitions the OTP to `VERIFIED`, issues a session, or permits changing a password. Likewise, a `COMPLETED` call does not prove the listener is the account owner.

Provider callbacks are external inbound data. Authenticate them via the provider's official mechanism before use. For instance, Twilio provides request signatures and recommends using their helper libraries for validation rather than re-implementing the algorithm manually. [Twilio Security: Validating Requests](https://www.twilio.com/docs/usage/security).

Beyond signature validation, the handler must reconcile provider account, message or call ID, and stored `dispatchId`. Handle duplicate events idempotently, manage out-of-order events, and prevent callbacks from reviving expired challenges. Never assume every signature mechanism includes built-in replay timestamps; verify freshness and deduplicate within event capabilities.

Behind a proxy, callback authentication config must use the exact URL and data required by the signature scheme. Never blindly trust externally supplied forwarding headers without a trusted proxy configuration.

Distinguish the intended sender from the actual sender reported back by the provider when the API surfaces it. If network routes or pools alter the displayed identity outside acceptable bounds, investigate or pause the route. API acceptance of `from` does not guarantee every device renders the same name.

## 12. Backup routes must preserve safety conditions

A common failure mode occurs when a primary sender is blocked or unapproved and the application tries any remaining sender that can still send. That approach defeats the sender policy.

A backup route may be used only if it independently satisfies market, authorization, purpose, content, and receiving-channel conditions. If an error indicates an unregistered or restricted sender, never rotate to a random sender to bypass that restriction.

| Incident | Policy-compliant handling |
|---|---|
| Provider explicitly rejects for lacking sender authorization | Pause route and inspect records; select only another approved route |
| Sender send quota exhausted | Queue within remaining validity or use an authorized route; do not rotate numbers continuously to evade limits |
| Request times out, receipt unclear | Record unknown status, reconcile status, or retry via supported idempotency |
| SMS fails while voice is eligible | Re-evaluate channel eligibility and let user opt to switch when appropriate |
| No eligible route available | Inform user sending failed and offer alternative recovery methods per policy |

Timeouts need special care: the provider may have sent the message even though the app received no response. Immediately switching providers and generating a new code can leave users receiving multiple out-of-sync codes. When a provider lacks deduplication or full reconciliation, designs must acknowledge and manage that uncertainty rather than claiming every request produces exactly one real SMS.

If the user explicitly requests a new code or switches channels, define clearly whether the old code stays valid. One option issues a new challenge and revokes the prior one within the same flow. This must be atomic with code verification, preserve guessing budgets, and avoid extending the flow indefinitely.

When rotating senders or providers while keeping the same challenge to retry delivery, the OTP expiration stays unchanged. Switching delivery infrastructure does not mint extra validity time for the secret.

## 13. Abuse prevention and operational data protection

SMS recovery can be abused to generate costly message volume, while voice recovery can be exploited for repeated calls or high-cost destinations. Sender policies should integrate pre-dispatch abuse controls instead of relying on post-incident billing surprises.

Limits need appropriate scopes: per flow, account, recipient number, request source, and market or cost route. Multiple valid accounts may share one number, so recipient limits must avoid false lockouts while still catching bulk account creation abuse.

An atomic send budget prevents two concurrent requests from simultaneously consuming the last remaining attempt. Backup routes and voice channels must share appropriate budgets; if each route had completely isolated counters, attackers could switch routes to multiply send counts.

Operational safeguards may include allowlisted markets, windowed cost caps, anomaly thresholds, and route circuit breakers. When tightening checks, keep public responses from revealing account existence and avoid auto-locking account login merely because a stranger requested codes.

Logs should record `dispatchId`, `senderRef`, `routeId`, policy version, provider status, latency, and normalized error codes. Never log OTPs, recovery flow tokens, or full payloads containing secrets. Recipient numbers should be masked or replaced with controlled identifiers; an unkeyed hash of a phone number does not ensure anonymity since the value space can be enumerated.

Provider credentials must be managed as secrets with least privilege and separation between test and production environments. If call recording or transcription is enabled for calls carrying codes, govern that data as sensitive; never let observability features accidentally become an OTP archive.

## 14. Design scenarios and verification criteria

### Scenario 1: One short code used for every country

An operations team has an active short code in market A. The application launches registration in market B and continues using that short code because the configuration value stayed static.

The issue is lacking market-based eligibility checks. A user selecting Vietnamese or using an IP in market A does not make their destination number belong to market A.

The fix is resolving the market from the destination number, checking the provisioned resource inventory, and planning dispatch only when a fitting route exists. When no route exists, keep the channel unavailable rather than prepending `+` to the short code or trying an unmanaged number.

### Scenario 2: Correctly branded message asks to read back the code

A user receives a text or call bearing a familiar identity asking them to read the OTP to "support staff". If training says merely to check the sender name, they may hand the code to an attacker.

Content policy must stay consistent: codes are entered solely in the official recovery flow, and staff never ask users to read codes aloud. The backend still validates flow, purpose, expiration, and attempt budgets. A memorable sender only aids recognition; it never replaces those checks.

### Scenario 3: Sender is suspended while a job sits in the queue

A job is planned at 10:00 using an `ACTIVE` sender. At 10:01, the sender is suspended due to a detected misconfiguration. A worker picks up the job at 10:02.

If checked only at planning time, the job proceeds using the suspended sender. The design must re-check sending authorization at dispatch time. If failing over to an approved backup route, record the new route and applicable policy version; if no route fits, halt the job while preserving flow limits.

### Behavior criteria to verify

| Scenario | Expected outcome |
|---|---|
| Request supplies `from` or provider account directly | Rejected by schema or ignored for route selection |
| Sender authorized on provider A but sent via account B | Not selected unless account B holds corresponding authorization |
| Short code valid in one market used for another market | Not selected outside confirmed scope |
| Flow requires inbound SMS replies but sender is one-way | Excluded from two-way interaction |
| Alphanumeric ID in pool causes provider to pick unapproved sender | Pool configuration rejected for recovery flows |
| Sender suspended while job awaits queue processing | Dispatch aborted on that sender |
| Spoofed webhook reports message delivered | No state transition from unauthenticated event |
| Valid webhook reports `DELIVERED` | Updates delivery state only; grants no recovery authority |
| Duplicate callbacks arrive | No duplicated business side effects |
| Timeout leaves delivery status unclear | Does not spawn unlimited new codes or messages |
| Switching from SMS to voice on same number | Not treated as adding an independent factor |
| All eligible routes unavailable | Fall back to permitted alternative method; never pick an unlisted sender |
| OTP verified successfully via valid route | Grants continuation authority strictly per defined purpose and risk |

After recovery completes, the system still must handle sessions and authenticators according to risk, invalidate leftover challenges or recovery grants per policy, and send appropriate security alerts. A well-governed sender delivers evidence to the right channel; authority to restore account control still belongs to the verification policy of the entire flow.
