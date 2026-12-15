# Voice call recovery channel

The **Voice call recovery channel** topic belongs to the **SMS Voice Recovery** chapter.

The voice call recovery channel uses a phone call to a registered phone number to deliver a code or perform a confirmation step within a recovery flow. It can be helpful when a user cannot receive SMS messages but can still answer phone calls. Answering the call only provides evidence of access to the call-receiving path at that moment; it does not by itself prove legal identity or full ownership of the account.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, the use of voice calls must align with the goal of secure recovery when users lose their password, MFA, passkey, or authentication device. A complete design must combine risk evaluation, one-time codes, abuse controls, appropriate identity evidence, and post-recovery session handling.

## 1. What role do voice calls play in recovery?

A common pattern is for the server to place an automated call, read out an OTP, and require the user to enter the code on the open recovery page. Another pattern uses interactive voice response, or IVR, to capture keypad input. Both must be bound to a server-managed flow.

| Observed signal | What can be inferred | What cannot be inferred alone |
| --- | --- | --- |
| Provider accepts call request | Infrastructure accepted the job | The user answered the phone |
| Call has answered status | An endpoint or system answered | The true account owner is listening |
| Listener presses a key | Keypad interaction occurred on the call | The listener has authority to change MFA or passkeys |
| Valid OTP entered in the matching flow | The requester knows the active code for that challenge | The channel is unforwarded or the code was not phished |
| Voice sounds familiar | A perceptual or biometric signal depending on the system | Identity is conclusively verified |

This lesson focuses on **automated calls that deliver an OTP which is then verified on the application**. If IVR is used to collect codes or confirm actions, additional binding between the call session, flow, and action is required; do not mark verification successful solely because a keypress event occurred.

Voice calls are also not a voice-recognition mechanism for identifying callers. Voices can be recorded, replayed, or synthesized. A support agent hearing a voice that sounds like the user should not treat that as sufficient evidence to bypass the recovery procedure.

## 2. Why are voice calls not inherently stronger than SMS?

SMS and calls to the same number usually depend on the same subscriber relationship or telephone routing configuration. If control over the number has been compromised or forwarded, switching from SMS to voice may still deliver the secret to the same attacker.

| Risk | Impact on voice recovery | Control direction |
| --- | --- | --- |
| SIM swap or unauthorized number porting | Calls can route to whoever controls the new subscription | Evaluate subscriber change signals if available; require independent evidence for high risk |
| Call forwarding | The registered number still exists, but calls route to another endpoint | Do not treat call receipt as proof of possessing the original physical device |
| Voicemail | OTPs may end up in audio recordings or transcripts | Limit leaving secrets behind; do not treat human detection as an absolute guarantee |
| Shared numbers or enterprise PBX | Multiple people may answer or access recordings | Evaluate number suitability and actual access scope |
| Recycled and reassigned numbers | A new subscriber receives calls meant for the old account | Manage number lifecycle, re-verify based on risk, and offer alternative recovery paths |
| Compromised VoIP accounts | Calls may be answered across multiple devices | Evaluate how the number is controlled, not merely the line type |
| Real-time phishing | Users are tricked into reading or entering codes into an attacker's flow | Bind codes to purpose, provide clear instructions, and assess flow risk |
| Bulk calling or calls to high-cost destinations | Causes harassment, drains budget, degrades service | Limit call origination, validate destinations, and enforce provider budgets |

Receiving both an SMS and a voice call on the same number does not create two independent pieces of evidence. Adding a new phone number during the recovery process itself also does not make that number a trusted channel merely because the requester answered a call there.

## 3. Eligibility conditions for a phone number to receive calls

Before placing a call, the server must retrieve the destination number from stored account data rather than accepting an arbitrary number directly from the recovery request.

A channel record might contain:

```text
RecoveryPhone
  channelId
  accountId
  normalizedNumber
  verifiedAt
  changedAt
  version
  status
  recoveryEligible
```

`verifiedAt` indicates when access to the number was previously verified. It does not guarantee the number still belongs to the same person today. `recoveryEligible` is a policy decision; it should not merely reflect whether the number string is formatted validly.

Conditions typically evaluated include:

- The channel has been verified through an appropriate process and is active.
- The number is not pending verification, pending change, or flagged as untrusted.
- A recent number change cannot immediately bypass lost evidence if policy requires a waiting period or additional evidence.
- Destination type and region are supported by the product; block routing to premium-rate or unauthorized destinations.
- Active risk signals do not require routing the flow to an alternative method.

Normalizing numbers to a consistent representation prevents tracking separate budgets for different formatting variations of the same number. Number parsing must rely on appropriate country context and a reliable phone-number library; stripping spaces or concatenating country codes via string manipulation is insufficient. E.164 representation is a common normalization format, though a validly formatted number may still be unassigned, belong to someone else, or be incapable of receiving calls.

If the product supports extensions or PBX systems, a separate data model and evaluation are required. Do not append an arbitrary extension to the destination number and pass it straight to the provider.

Users who have lost access to their phone number entirely need an alternative recovery path: backup codes, an independent registered factor, or a controlled support workflow. Asking them to enter a new number and calling it only proves they have access to that new number.

## 4. Clearly bound interaction flow

An illustrative flow might proceed through these steps:

```text
User opens recovery page
    -> Server creates a time-bound flow
    -> Evaluates channel eligibility and risk
    -> User explicitly chooses to receive a voice call
    -> Reserves budget and creates challenge
    -> Dispatches call job through trusted infrastructure
    -> Listener receives OTP
    -> Enters OTP on the matching recovery page
    -> Verifies code and remaining conditions
    -> Grants authority to perform the specific recovery action
```

The flow must be bound to the account, purpose, and initiating browser. An unpredictable flow ID helps protect the record, but it does not replace full browser binding, request validation, and server-side authorization checks. If cookies hold sensitive state, protect cookies and enforce anti-CSRF controls appropriate for the application design.

The UI may display a masked destination, such as "Call number ending in 42", once the context is eligible for disclosure. Never return the full number to anyone who merely submits the account's email. Initial responses must also avoid leaking whether the account exists or has a voice channel registered.

The "Receive call" button must represent an explicit user action. Do not automatically place multiple calls simply because the user opened or reloaded the page, or because a callback reported failure. When the user indicates they did not request the call or cancels, the system should stop any remaining cancellable work and avoid placing extra calls outside policy.

### Voice script content

An illustrative script:

> This is the recovery code for the request you just initiated at An Tam app. Your six-digit code is: zero, four, two, seven, one, nine. Enter this code only on the official recovery page you opened. Support staff will never ask you to read this code. If you did not request this, please ignore this call.

The script should read all digits clearly, preserve leading zeros, use a clear cadence, and support the appropriate language. Limited replays within the same call may be allowed; replaying does not reset the TTL or verification attempt budget.

Do not read out passwords, access links, full account details, or unnecessary personal data. Never inject free-form requester-supplied text into the voice script. This reduces the risk of turning the service into a harassment calling tool or broadcasting spoofed messages.

Anti-phishing guidance helps users, but it does not make voice OTPs phishing-resistant. An attacker can still initiate their own legitimate flow and trick the victim into relaying the code in real time.

## 5. Voicemail, call forwarding, and keypad interaction

An answered call may reach a live person, voicemail, a voice assistant, a PBX system, or a recording device. Status APIs should not be assumed to distinguish all of these accurately.

The system may require the listener to press a key before reading the OTP to reduce the chance of immediately leaving the code on certain voicemails. However:

- Answering machine detection can be inaccurate.
- PBXs or automated systems can still interact via keypad tones.
- Someone controlling the number via forwarding or subscription hijacking can still press the key.
- Systems with recording or transcription can still capture the OTP after the interaction step.

Therefore, pressing a key is part of the UI or a passive-exposure mitigation, not independent identity evidence. For high-assurance actions, if the product cannot accept voice channel risks, require an alternative method rather than relying on a confirmation keypress.

Recording and retention policies must treat OTPs as time-bound secrets. Avoid enabling call recording for verification messages unless necessary; also control logs, transcripts, support tools, and provider-side access. OTP expiration reduces replay value, but it does not remove the need to protect stored data.

## 6. Separate call delivery state from verification state

A critical bug is setting `accountRecovered = true` when the provider reports the call as completed. Completing message delivery does not mean an authorized person has proven account ownership.

Data can be separated into two groups:

```text
VoiceDeliveryAttempt
  attemptId
  challengeId
  challengeGeneration
  providerAccountRef
  providerCallId
  providerRequestKey
  destinationChannelId
  destinationVersion
  deliveryStatus
  requestedAt
  lastEventAt

RecoveryChallenge
  challengeId
  flowId
  accountId
  purpose
  otpVerifier
  verifierKeyId
  generation
  challengeStatus
  attemptsUsed
  expiresAt
```

Call delivery states may include `QUEUED`, `REQUESTED`, `RINGING`, `ANSWERED`, `COMPLETED`, `BUSY`, `NO_ANSWER`, `FAILED`, or `UNKNOWN`, depending on the provider's model. Challenge states may include `ACTIVE`, `VERIFIED`, `EXHAUSTED`, `EXPIRED`, or `CANCELLED`.

There must be no automatic transition `ANSWERED -> VERIFIED` or `COMPLETED -> VERIFIED`. A challenge is only verified through the verification endpoint with proper bindings and budgets.

Snapshotting the destination number version helps detect if the phone number was changed between job creation and placing the call. If the channel changed or lost recovery eligibility, the stale job must be cancelled per policy. Never silently mutate an old job to call a new number.

## 7. Creating call jobs and handling retries

Calling a provider is a side effect external to a database transaction. If the challenge is committed but the process crashes before making the call, the job may be lost. If the call completes but the response is lost, uncontrolled retries can place extra calls.

One way to organize this is to persist the challenge together with a job in an outbox, after which a worker places the call. An outbox makes the job retryable; it does not by itself guarantee the external call happens exactly once.

The following pseudocode describes the architectural contract:

```text
requestVoiceRecovery(flowBinding, requestId):
    enforceIngressAbuseLimits()
    flow = resolveBoundFlow(flowBinding)
    phone = loadEligibleRegisteredPhone(flow.accountId)
    decision = evaluateRecoveryRisk(flow, phone)

    if decision does not allow voice:
        return policyAppropriateResponse()

    atomicForAccountAndDestination:
        recheckFlowPhoneVersionAndDecisionValidity()
        if sameRequestAlreadyProcessed(flow.id, requestId):
            return previousBoundReceipt()

        checkFlowAndDestinationCallBudgets()
        checkSharedRecoveryAttemptBudget()
        reserveOneCallIntent()
        createOrReplaceOtpGenerationWithoutResettingAttempts()
        saveEncryptedShortLivedDeliveryMaterial()
        appendVoiceOutboxJobWithStableProviderRequestKey()
        saveBoundRequestReceipt()
        commit()

    return callRequestAcceptedReceipt()
```

OTPs must be generated using a cryptographically appropriate random source. Verifiers can be stored using HMAC with a key protected separately from the OTP data; short codes must not merely be hashed and treated as resistant to offline brute-forcing if the database is leaked.

To speak the OTP, a trusted delivery component still needs temporary access to the code. Short-lived encrypted delivery material can be stored with restricted decryption permissions and deleted once no longer needed. Never store plaintext codes in the outbox, logs, callback URLs, or error messages. If using provider-managed code generation, clearly establish who holds verification authority and where limits are enforced.

Before dispatching, the worker must re-verify that the flow is active, the challenge generation is current, the destination number matches the version, and the job has not been cancelled. A late-arriving call must not extend code validity or revive a terminated challenge.

### Idempotency keys at two boundaries

1. **App-to-server:** the same `requestId` and payload for a call request return the same receipt without creating another job. The same key with different payload must be rejected.
2. **Dispatcher-to-provider:** use a stable key for the same call intent if supported by the API, with scope and lifetime matching the provider's contract.

On timeout, do not immediately swap keys and place another call. Query or reconcile status if possible; while uncertain, keep `UNKNOWN` status and prevent automatically spawning a chain of new calls. If a genuinely new call must be placed, it must count against the corresponding quotas.

You cannot assume all providers share identical idempotency behavior. Where duplicate calls are possible, the design must tolerate and bound duplicate calls while preserving single-use OTPs and shared verification budgets.

## 8. Callbacks are data from another trust boundary

Call status callbacks arrive externally. HTTPS is necessary for transport security, but it does not by itself prove the request came from the authorized provider.

Processing must rely on the provider's callback authentication mechanism, such as verifying signatures over exact data and canonicalization rules required by the API. If the signature depends on the raw body or URL, preserve the exact original data and configure trusted proxies and domains; never construct the signature verification URL from untrusted sender-supplied headers.

After authentication, the server must still:

- Match the provider account, `providerCallId`, and known call job.
- Bind to the exact tenant, challenge, and version stored on the server.
- Protect against duplicate events, replays, and malformed payloads within protocol capabilities.
- Handle late or out-of-order callbacks without regressing state erroneously.
- Restrict callback authority solely to delivery updates and reconciliation.

For example, a `RINGING` callback arriving after `COMPLETED` should not revert the UI back to ringing. Event reconciliation must follow the provider's event semantics and identifiers; on conflicts, authoritative status polling may be required. Do not arbitrarily impose a linear order across all states of every API.

Endpoints serving text-to-speech scripts or receiving IVR keypresses must also be protected. Do not secure status callbacks while leaving OTP scripts downloadable from a public URL containing the code in a query string.

Even with a valid signature, a callback must never be authorized to reset passwords, change MFA, or issue login sessions. An authenticated delivery event only proves the event source is trusted within that scope.

## 9. OTP validity and shared verification budgets

An illustrative policy for voice calls might include:

| Component | Example value |
| --- | --- |
| OTP | 6 random digits, preserving leading zeros |
| Code validity | 3 minutes from issuance, never exceeding flow expiration |
| Flow validity | 15 minutes, never extended due to slow calls |
| Verification budget | 5 verification checks per flow, cumulative across code generations |
| Call initiation limit | Maximum 2 call intents in 15 minutes per account and destination |
| Call-again cooldown | At least 90 seconds, subject to remaining quotas |

These are design-learning examples, not universal configuration settings. Choose values based on risk, UX, infrastructure behavior, and cost.

When the user actively requests a code reissue, a new OTP generation can be created and the previous generation invalidated in one consistent update. Retrying delivery at the infrastructure layer for the same job does not necessarily mean issuing a new code: if reusing the code, it keeps the original TTL and limits. Both concepts must be clearly separated in data and UI.

Verified codes must match the exact account, flow, purpose, and generation. Every comparison must atomically consume server-side verification budget. With a uniformly distributed 6-digit code, one accepted value, and 5 distinct guesses, the guessing probability is `5 / 1,000,000 = 0.0005%`. Risk increases as total attempts or simultaneously valid codes increase.

Limiting only per flow is insufficient: cumulative budgets per account and other anti-abuse scopes are required. Switching from SMS to voice must not automatically grant a fresh set of attempts for guessing toward the same recovery target.

Submitting the right code on the final allowed attempt may succeed. Once attempts or expiration are exhausted, do not compare first and accept simply because the code happened to match. Successful verification, challenge state transition, and grant issuance must be coordinated so two concurrent requests cannot produce two recovery grants.

## 10. Harassment and cost-drain prevention

Call initiation endpoints can be abused even if the attacker never guesses an OTP. Thus, call origination budgets and code verification budgets are two independent layers.

Scopes to consider include account, normalized destination number, flow, request source, tenant, routing region, and service-wide totals. A destination shared across multiple accounts still needs appropriate aggregate limits. Conversely, hard-blocking a shared IP address can impact many legitimate users.

Controls may include:

- Calling only eligible registered channels; never accepting arbitrary destination numbers or call-control URLs.
- Limiting rate, concurrent calls, and redial counts.
- Allowing only appropriate routes and destination types; preventing calls to premium or unusually costly destinations outside policy.
- Setting cost budgets, alerts, and the ability to pause call origination during anomalies.
- Capping retries, including when failing over across providers or routes.
- Monitoring no-answer rates, unusual call durations, and multiple accounts targeting the same destination.

Do not automatically refund quotas simply because the recipient did not answer: unanswered calls can still cause harassment or consume resources. For errors confirmed to occur before any external side effect, reservation adjustments may follow defined policy; never refund when call status is unknown.

Do not permanently lock an account or revoke sessions just because someone requested too many calls. Such actions can turn a recovery endpoint into a denial-of-service tool targeting victims. Responses should constrain the abused activity while preserving viable paths for legitimate users.

## 11. After code verification

A valid OTP only completes one piece of evidence in the flow. Depending on the action and risk level, the server may still require independent evidence, a waiting period, or a controlled support process before allowing credential changes.

Recovery authority granted once prerequisites are met must be:

- Bound to the exact account and action, such as password reset or replacing a lost factor.
- Short-lived, enforced server-side.
- Consumed once when performing the sensitive action.
- Protected from logs, leaked links, and reuse across other flows.

Do not turn a voice OTP into a full-privilege session and restrict it only in the UI. Authorization checks and change enforcement must occur at the action-executing endpoint.

Once recovery actually completes, apply appropriate session handling policy: old sessions or refresh tokens may be revoked, remaining challenges and recovery grants invalidated, and re-authentication with new credentials required. If revocation lives in another system, reliable execution and reconciliation mechanisms are needed.

Notifications via other registered channels help detect unauthorized changes. Do not notify only a newly added number. Notification content should instruct users what to do if they did not perform the action, while avoiding unauthenticated cancellation links that anyone could trigger.

## 12. Accessibility and fallback options

Voice calls can help users who do not receive SMS or use voice-only devices. However, they may be unsuitable for deaf or hard-of-hearing users, users in places where they cannot answer phone calls, or users who no longer have access to the number.

UX design should clearly communicate that a call is being requested, a reasonable wait time, and how to use alternatives. Never claim a call succeeded merely because the job entered a queue. When a code expires before the user finishes listening, guide them to restart within remaining quotas rather than extending the old code.

Alternatives can include independently registered factors, backup codes, or procedural support. Never solve accessibility issues by disabling identity controls entirely for a group of users. Provide an alternative verification path meeting the same assurance goals.

## 13. End-to-end design example

Linh lost the device holding her authenticator app, but can still answer calls at her previously registered number on another phone. Assume product policy allows voice as one piece of recovery evidence and current signals do not require blocking the channel.

1. Linh opens the official page, starts flow `F1`, and selects receiving a call at the masked number. The server retrieves the destination number from the channel profile, not from a new number field sent by the client.
2. The server checks risk, reserves quota, and creates challenge `C1`, generation `1`. The challenge and call job are persisted consistently.
3. The dispatcher re-checks expiration and channel version, then calls the provider using a stable request key. The API response times out, so the job is marked unknown instead of immediately placing another call with a new key.
4. A valid callback reports `ANSWERED`. The server updates delivery status; the challenge remains `ACTIVE`.
5. Linh hears the code and enters it in the browser bound to `F1`. The verification endpoint checks TTL, version, purpose, and budgets before comparison.
6. The valid OTP transitions the challenge to `VERIFIED`. The flow continues checking mandatory conditions for changing MFA before issuing a scoped, single-use grant.
7. After replacing the factor successfully, the system handles sessions per policy and sends a notification to appropriate registered channels.

If in step 1 the phone number had recently changed under suspicious conditions, the decision might be to hold or require different evidence. If Linh also lost subscription access, requesting a redial would not solve the issue. If voicemail answered in step 4, the `ANSWERED` status still would not create recovery authority.

## 14. Scenarios to verify during implementation

| Scenario | Required outcome |
| --- | --- |
| Client sends a new destination number outside eligible channels | No call placed to arbitrary number |
| Phone channel changes after job creation | Old job does not silently redirect to new number |
| Two requests for the same call action | No duplicate job created by retry handling |
| Provider times out after potentially accepting request | Does not trigger unbounded retry call chains |
| Forged callback or wrong provider account | Does not update call record |
| Duplicate or out-of-order callbacks | No duplicate side effects or erroneous state regression |
| Call answered without valid OTP submitted | Challenge remains unverified |
| Call arrives after flow expires | Does not extend flow or revive old code |
| Redialing or switching from SMS to voice | Preserves cumulative verification budget |
| Call origination quota exhausted | Cannot bypass limits by switching providers |
| Two concurrent requests submit the valid code | Only one valid verification outcome per design |
| Calls harassing a victim's account | Throttles voice channel without auto-revoking victim sessions |
| Provider enables recording or transcription | Secrets and access controlled per policy |
| User cannot answer voice calls | Alternative recovery path meeting assurance requirements exists |

The voice channel must be evaluated across the entire path from registered number, call origination decision, delivery infrastructure, and OTP verification through to credential modification authority. Call status is only one part of that path; recovery authority must derive from evidence and server-enforced policy.
