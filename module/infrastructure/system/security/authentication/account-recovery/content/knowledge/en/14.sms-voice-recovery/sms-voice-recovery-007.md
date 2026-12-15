# Telephony fallback restrictions

When users do not receive an SMS or can no longer use their primary authentication method, a system may offer a fallback option over telephony. This action directly impacts account protection boundaries: a delivery failure must never turn into permission to use a weaker method or skip missing evidence.

In the **SMS Voice Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this lesson covers restricting fallback across SMS and voice calls. The goal is to assist users who lost their password, MFA, passkey, or authentication device via a controlled flow while reducing risks of account takeover, code-sending abuse, and session limit bypasses.

## 1. Distinguish three types of fallback transitions

The term *telephony fallback* is often used indiscriminately for changes with very different impacts:

| Transition type | Example | Decision required |
| --- | --- | --- |
| Delivery route failover | Switch SMS providers because one route errors | Is the new route permitted to process the same data and uphold the challenge contract? |
| Channel switch within telephony | From SMS to voice call to the bound number | Is voice permitted in this context under the same verification constraints? |
| Evidence method fallback | Cannot use passkey, so requesting SMS recovery | Is telephony evidence sufficient for this purpose, or is a stronger process required? |

Switching routes or channels changes how one piece of evidence is delivered. Switching from a passkey to SMS can alter the security properties of the evidence itself. These three cases should not be handled with a single generic flag like `fallback=true`.

Also separate **not receiving messages** from **no longer controlling the phone number**. A voice call can help when SMS is delayed while the user still answers calls at the registered number. Calling that same number does not solve a SIM swap, transferred control, or number reassignment.

## 2. Prevent fallback from becoming a verification downgrade path

Attackers can intentionally report a lost device, skip the passkey step, submit multiple failed requests, or claim they never received SMS. Those actions do not prove identity and do not automatically grant access to fallback methods.

A dangerous design is:

```text
If primary method fails three times:
    allow SMS recovery for every account type;
    if SMS continues failing, call the number entered by the requester.
```

With this design, an attacker simply generates enough failures to reach the weaker path. Failure counts become a condition that unlocks authority rather than a signal requiring control.

Designs must preserve these constraints:

- The recovery purpose remains unchanged across fallback transitions.
- Evidence requirements are dictated by account policy, not by delivery failure counts.
- Fallback methods must be approved for the specific account tier and operation.
- Missing evidence must never be auto-marked complete when enabling fallback.
- Web endpoints, mobile apps, legacy APIs, and support tools must enforce identical business boundaries.

OWASP identifies weak fallbacks and under-protected legacy endpoints as sources of MFA downgrade attacks. OWASP guidance requires governing switches from phishing-resistant methods to lower-assurance methods via explicitly documented policy. [OWASP: MFA Downgrade Attacks](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#mfa-downgrade-attacks).

SMS and voice calls to the same number share many risks. Completing both does not automatically form two independent factors. Similarly, switching delivery providers does not turn a manually entered OTP into phishing-resistant evidence like a passkey.

NIST treats out-of-band authentication over the public switched telephone network as restricted. Within the standard's scope of application, accepting this method requires risk assessment, providing appropriate unrestricted options, and having a migration plan. Do not interpret a telephony fallback mechanism as automatically fulfilling all NIST recovery requirements. [NIST SP 800-63B, Restricted Authenticators](https://pages.nist.gov/800-63-4/sp800-63b.html#restricted-authenticators).

## 3. Clearly define allowed and denied scenarios

The table below is an illustrative policy for one product, not a universal prohibition list for all systems:

| Context | Can telephony fallback be offered? | Conditions or handling direction |
| --- | --- | --- |
| SMS delayed, registered number valid, standard action | Possible | User explicitly requests, cooldown met, budget remains, risk permits |
| Switching providers for same number and purpose | Possible | Approved route, preserving quotas and challenge state |
| User lost access to registered number | Not solved by calling same number | Route to independent evidence or another recovery process |
| Request to call a new number entered by locked-out user | No | Requires prior number-binding flow or independent verification |
| SIM swap signal, suspicious port, or reported lost number | Do not auto-switch SMS to voice | Assess risk of the entire method group relying on that number |
| Admin account recovery, MFA removal, or critical factor replacement | Not auto-permitted just because primary channel failed | Requires stronger policy and evidence suited to the exact action |
| Code attempts or send budget exhausted | Never switch channels to unlock extra attempts | Preserve counters, cooldowns, and appropriate recovery paths |
| Risk evaluation system returns no result | Depends on undetermined-data policy | Never allow by default due to missing data |

Never apply a rigid chain like "if SMS fails, always call" across all accounts. Standard accounts, accounts holding sensitive data, and privileged administrative accounts can carry distinct recovery requirements.

Also avoid automatically firing multiple texts or calls just to qualify users to see a fallback button. Cooldowns and channel-switching conditions must serve clear purposes; attempt counts are not security evidence.

## 4. Bind receiving numbers and line types

The server must pick destinations from approved recovery bindings rather than trusting a `phoneNumber` field inside the fallback request. A binding needs an internal ID, state, verification timestamp, and version to detect changes.

Critical checks include:

1. The receiving number still belongs to a permitted recovery binding for the account.
2. The binding was not removed, suspended, or replaced while the flow ran.
3. The challenge references the exact binding version.
4. Voice or SMS is allowed for the active line type and route.
5. Destination country, number range, and cost tier fall within approved operational scope.

Verifying a new number only proves the requester has access to that new number. It does not prove authority to attach the new number to the old account. Changing numbers requires authorization from a sufficiently strong session or a separate approved recovery process.

VoIP numbers, landlines, shared PBXs, extension lines, and disposable numbers carry distinct properties. Products may restrict certain line types per risk models, though they should avoid claiming every VoIP number is fraudulent or every mobile number is safe. Line-type data can also be missing or change.

The destination number's country code controls sending routes; the browser's IP location is a separate signal. Checking which country the caller connects from cannot replace checking the call destination.

## 5. Controls specific to voice calls

Fallback voice calls require controls beyond generic OTP constraints:

| Scenario | Required restriction |
| --- | --- |
| Call hits voicemail | Prevent automated code playback and storage without recipient interaction |
| Number has call forwarding | Do not assume whoever answers holds the registered device |
| PBX or shared phone | Do not assume the listener is the account owner solely because the call connected |
| Recipient holds call too long or requests repeated replays | Cap duration, replay count, and call count per policy |
| Caller to support displays a familiar number | Never use Caller ID as proof of account ownership |
| Provider reports `ANSWERED` or `COMPLETED` | Record delivery status only; do not mark verification successful |

Requiring the recipient to press a chosen key before the system reads the code can reduce the risk of leaving codes in automated voicemails. Twilio Verify documentation describes prompting for a random digit press before speaking the token. However, keypad interaction only shows someone responded to the call; it is not account owner identity verification. [Twilio: Voice verification channel](https://www.twilio.com/docs/verify/authentication-channels#voice).

In this lesson's illustrative flow, the recipient must still enter the OTP into the matching recovery context in the application. Pressing a key to hear the code must never replace this code-entry step. If a product builds an entirely in-call verification protocol, that protocol must be designed and evaluated separately rather than inheriting authority solely from call-completion callbacks.

Never record calls containing codes by default. If the service stores audio, recordings, or transcripts, evaluate secret exposure risks, access controls, and retention; keep OTPs out of conversation analytics or support logs.

Accessibility must also be considered. Deaf or hard-of-hearing users, people unable to answer voice calls, or users on devices lacking keypad interaction need suitable alternatives. Alternative paths must still satisfy the operation's evidence requirements rather than dropping verification steps to reduce friction.

## 6. Evaluate risk before and after switching channels

A fallback decision has an expiration window. It must never act as a permanent license when the phone number, policy, or account state has changed.

Evaluate at least these information groups:

- Account sensitivity and purpose: password reset, MFA replacement, new passkey registration, or admin privilege recovery.
- Age and state of the phone binding, account number changes, loss events, or suspected receipt hijacking.
- Carrier signals when available: SIM swap, porting, forwarding, or line-type classification within provided data coverage.
- Request origin, opening multiple flows, rapid channel switching, and anomalous failure histories.
- Route health, remaining budgets, and system limit enforcement capability.

Every signal needs provenance, observation timestamp, and data-quality status. Having no SIM-swap check result does not mean a check ran and found no swap.

Risk outcomes can be represented using three states:

| State | Meaning for fallback |
| --- | --- |
| Eligible per policy | May proceed through remaining rate-limit gates |
| Unacceptable indicators present | Deny telephony option or require independent evidence |
| Undetermined | Apply missing-data rules; never flip to "safe" automatically |

For sensitive operations requiring specific signals, when the risk service fails, telephony fallback can be suspended while opening another pre-designed verification path. Avoid locking all account activity or blocking strong methods that remain usable.

If the number is removed after requesting a call but before dispatch, the worker must detect the binding is no longer valid. If risk escalates after hearing the code but before granting recovery authority, policy must be re-evaluated at the authorization point. A valid code does not erase newly arrived risk signals.

## 7. Share quotas and expirations across channels

Switching from SMS to voice must never create an independent counter allowing requesters to exceed total budgets. Distinguish:

| Limit type | Enforcement scope |
| --- | --- |
| Code deliveries | Cumulative across SMS and voice within the same flow or logical challenge |
| Voice calls | Additional cap dedicated to the voice channel |
| Channel switches | Prevent SMS → voice → SMS loops evading policy |
| Failed code entries | Preserved across the proof step, with aggregate account-level limits |
| Challenge and flow TTL | Never restarted solely because routes or channels changed |
| Account, destination, and cost budgets | Cumulative across multiple flows and providers |

An illustrative configuration might permit at most three code deliveries, including no more than one voice call, and only one SMS-to-voice switch. The challenge lives five minutes from initial issuance; at most five total failed entries for the active step; voice calls are considered only after at least 60 seconds and still pass risk policy. These values are educational assumptions, not mandatory standard thresholds.

Under that configuration, after two SMS sends, the user has at most one delivery left. Enabling voice does not mint three extra sends. If all five entry attempts are spent, switching channels does not restore guesses. Opening a new flow remains subject to aggregate account and destination limits.

Two ways exist to manage codes when switching channels, but one must be chosen explicitly:

| Approach | Constraints to maintain |
| --- | --- |
| Keep the same code within one logical challenge | Same TTL and remaining attempts; one success invalidates all copies |
| Issue a new code generation | Atomically invalidate old generation; preserve aggregate counters and hard flow deadline |

Never allow provider switching to accidentally create multiple concurrently accepted code sets. Where providers manage codes, the application must know exactly which verification ID remains valid and reject results outside the accepted generation. If this contract cannot be enforced, do not expose that fallback route.

Duplicate requests from lost network responses must reuse the same idempotency key. One logical action reserves budget and queues a call job once only. A genuinely new user action must still clear cooldowns and all active limits.

## 8. Enforce decisions server-side

Hiding a "Call me" button is insufficient to protect the endpoint. Clients can invoke APIs directly, so the server must determine permitted channels for every context.

An illustrative request states only the desired channel without allowing destination overrides:

```http
POST /account-recovery/flows/{flowId}/telephony-fallback
Content-Type: application/json
Idempotency-Key: <key-for-one-user-action>

{
  "challengeId": "<challenge-reference>",
  "targetChannel": "VOICE"
}
```

`VOICE` here is a value in an illustrative application contract, not a parameter name for a specific provider. The server selects the number, route, and sending options from approved records.

Request acceptance must follow a controlled sequence:

1. Validate request shape and binding to the exact flow context; apply anti-CSRF protection for cookie-authenticated requests.
2. Load account, challenge, purpose, phone binding, and current states.
3. Match the idempotency key against a fingerprint containing flow, challenge, internal destination, binding version, and channel.
4. Check whether policy permits this option and which evidence remains required.
5. Verify risk, cooldown, expiration, and aggregate limits.
6. Reserve budget, record state transition, and queue the delivery job in an atomic coordinated operation.
7. Only after persisting state successfully does the worker call the provider outside the business transaction.

Checks and updates must be protected against concurrent requests across multiple instances. Never use "read one remaining attempt, call provider, then decrement": two requests can both read one remaining attempt and both place calls.

A database transaction or equivalent coordinator can manage the challenge, quotas, and delivery job. A policy check result based on a stale snapshot is insufficient to guarantee send permission; re-verify mutable conditions inside the reservation operation.

## 9. Provider failures must not break constraints

Telecom networks and delivery services can return delayed, duplicate, or unknown statuses. Handle errors according to business state rather than inferring that every failure grants another send.

| Event | Appropriate handling |
| --- | --- |
| SMS lacks delivery report | May consider fallback based on elapsed wait and policy; never treat silence as proof SMS failed to arrive |
| Send API times out | Keep unknown status and reserved quota; reconcile or retry with same ID when supported |
| Call recorded but worker restarts | Detect duplicate job; avoid spawning an uncontrolled new call operation |
| Call callback reports completion | Update delivery status only; grant no recovery authority |
| Stale SMS callback arrives after channel switch | Grant no extra attempts; never revive revoked code generations |
| Challenge expires while job waits | Drop pending delivery; never auto-extend codes |
| Rate-limit store unavailable | Pause creating new sends if limits cannot be enforced; preserve other eligible verification paths |

Fallback may be permitted while SMS delivery remains uncertain, provided policy accounts for both deliveries arriving. In that case, the SMS send budget stays consumed and the code contract handles both copies. There is no need to pretend the first route definitely cancelled before letting the user proceed.

Durable delivery jobs prevent losing track between business data and delivery requests, yet they do not guarantee the provider executes exactly once. Leverage idempotency or reconciliation where available, bound retries, and tolerate duplicate deliveries within controlled limits if the provider offers no stronger guarantee.

Prior to placing the call, the worker checks the challenge is active, the number version matches, the channel is enabled, and the job is uncancelled. Once a provider initiates a call, avoid promising to prevent every code playback after the user verifies on another channel. The decisive gate remains the verification endpoint: used or expired codes must be rejected.

Cost limits must be enforced in both application logic and provider settings: enable only active channels, open only needed destination regions, and cap call counts, duration, and frequency per policy. Twilio cites toll fraud as exploiting systems to place calls to high-rate numbers, recommending disabling unused channels and restricting destinations. [Twilio: Preventing Fraud in Verify](https://www.twilio.com/docs/verify/preventing-toll-fraud).

Authenticate callback sources per provider schemes, reconcile delivery IDs, and process duplicates safely. Client inputs like `smsFailed=true` or `callCompleted=true` are untrusted data and must never bypass policy or count as verification success.

## 10. Scope authority after fallback verification

Permitting a call only authorizes delivering a challenge. Answering a call, hearing a code, and entering the right code do not automatically fulfill all recovery prerequisites.

A model should separate these outcomes:

```text
FALLBACK_DELIVERY_ALLOWED  -> Permitted to deliver code via approved channel
TELEPHONY_EVIDENCE_PASSED  -> Telephony evidence step completed
RECOVERY_POLICY_SATISFIED -> All conditions for the recovery purpose met
RECOVERY_ACTION_COMPLETED -> Exact permitted action executed
```

Never jump straight from a connected call status to account recovery. Nor combine SMS and voice evidence on the same number to count as two factors.

When eligible, continuation authority must be short-lived and bound to the account, flow, and one specific purpose. Password reset authority must not simultaneously permit removing MFA, changing email, or adding a passkey. Recovering from lost authentication keys may lead to enrolling a new key via a separate process, not reconstructing private keys from telephony codes.

At completion, re-check the phone binding and necessary risk conditions. If a mandatory waiting period applies before sensitive changes, switching to voice or changing routes must not bypass that delay. Completing a waiting period also does not replace missing independent evidence.

Handling sessions and refresh tokens must tie to actual completion events or specific threat evidence. Never revoke all sessions simply because someone requested fallback calls repeatedly; outsiders can intentionally trigger that behavior. Post-recovery, enforce login policies and remaining active factors aligned with the approved change.

Security alerts should go out via appropriate registered channels. If the phone number is suspected compromised, alerting only that number fails to notify the account owner through an independent channel.

## 11. Operational exceptions and user experience

During widespread SMS route outages, sound operational response uses approved backup routes or methods while preserving verification requirements. An incident flag must never automatically let all accounts skip MFA or call newly supplied numbers.

If exceptions are needed, document account scope, purpose, expiration, substitute evidence, accountable owner, and revocation triggers. Exceptions must never stem merely from "the customer urgently needs access" or a support agent seeing a familiar Caller ID.

Support tools must enforce the exact same policy as self-service flows. Support UIs can propose alternative routes or steer users into defined verification processes; never provide a button that bypasses all quotas, swaps numbers, and finishes recovery in one unverified action.

For users, the interface should clearly explain:

- When a call can be requested and which registered channel it targets, within disclosure policies.
- Whether switching channels retains the existing code or invalidates the previous one.
- Current code expiration and how many steps remain.
- How to proceed if they no longer control the number or cannot answer calls.

Avoid exposing internal risk reasons such as SIM swap events, route blocklists, or account existence to unverified callers. Provide generic messages and suitable next steps. HTTP status codes, cooldown timings, and returned method lists must also avoid creating account enumeration signals.

If telephony fallback is disallowed, offer other registered strong methods, saved recovery codes, or controlled support paths when supported by the product. Never promise accounts are always recoverable when reliable evidence is gone, yet avoid letting a telephony-only denial lock out all other valid methods.

## 12. Walkthrough example and properties to verify

Assume a learning account has a stably linked recovery number. Illustrative policy permits up to three code deliveries, at most one voice call, and one SMS-to-voice switch. A challenge is issued at `09:00:00`, expires at `09:05:00`, with five total failed attempts. In this example, SMS and voice deliver the same code for one logical challenge.

| Timestamp | Event | Expected outcome |
| --- | --- | --- |
| `09:00:00` | Initial SMS recorded | One code delivery used; expiration is `09:05:00` |
| `09:00:30` | User requests call before 60s cooldown | Not called yet; no voice job created |
| `09:01:00` | User explicitly requests call, budget and rules met | One call recorded; total code deliveries is two |
| `09:01:01` | Client retries same action due to lost response | Returns recorded outcome; no extra call placed |
| `09:01:20` | Call answered, recipient presses key to hear code | OTP verification evidence not yet recorded |
| `09:01:40` | User enters wrong code once | Four failed attempts left; channel switch did not reset counter |
| `09:02:00` | User enters valid code in flow | Challenge consumed once; remaining recovery conditions evaluated |
| `09:02:10` | Delayed SMS arrives | Duplicate carries already-used code; grants no extra verification |

If the same request belonged to an admin account recovering MFA with a SIM swap signal present, the timeline above would not make the voice call permissible. Policy must route the requester to evidence matching the risk scenario. Likewise, if the user can no longer receive messages/calls at the bound number, replacing the call destination with a new number is not how this flow completes.

Verify the following scenarios during implementation:

| Scenario | Property to preserve |
| --- | --- |
| Bypass UI and call voice endpoint directly | Server still enforces all fallback conditions |
| Trigger enough passkey failures or report lost device | Does not automatically unlock telephony recovery |
| Two instances concurrently receive channel switch requests | Reserves only permitted send and channel-switch counts |
| Idempotency key reused with different internal destination or channel | Rejected due to fingerprint mismatch |
| Exhausted SMS code attempts then choosing voice | Grants no additional guessing attempts |
| Switching across multiple providers | Never creates independent code sets both unlocking recovery |
| Destination number changed or removed while job pending | Never delivers codes or grants authority from old binding |
| Callback reports delivered or answered | Never treated as successful OTP verification |
| Risk service or quota store fails | Never drops controls by default to keep calling |
| Spawning new flows or switching devices | Aggregate account, destination, and cost limits remain enforced |
| Both SMS and voice evidence on same number | Never counted as two independent factors |
| Route disabled due to outage or abuse detection | Unsent jobs re-check eligibility; other strong methods remain usable per policy |

Monitoring fallback request counts, internal decision reasons, call counts, code verification success rates, latencies, costs, and post-recovery method changes helps surface operational faults or abuse. Use internal references, mask destination numbers, and keep OTPs or tokens out of observability data. Policies should be reviewed whenever provider configs, operational routes, or account sensitivity levels change so fallback options continue preserving verification boundaries.
