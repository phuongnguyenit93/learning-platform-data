# Phone number ownership signals in account recovery

In the **SMS Voice Recovery** chapter, a **Phone number ownership signal** is information helping the system evaluate whether the person attempting recovery still controls the phone number bound to the account. Within **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY**, this signal supports decisions when users lose their password, MFA, passkey, or authentication device.

The word "ownership" is easily misunderstood. Receiving an SMS or voice call primarily produces evidence of **ability to receive and present a secret at a point in time, within a specific context**. It does not by itself confirm that the presenter is the original account owner, the legal subscriber, or the sole person able to read notifications.

This lesson focuses on interpreting, collecting, and using this signal. The states, durations, and decision rules in examples are illustrative designs, not carrier contracts or configurations applicable to every product.

## 1. Distinguish valid format, active channel, control, and identity

Do not collapse every phone-related outcome into a single `phoneVerified` boolean:

| Observation | What scope can be concluded? | What must not be inferred alone |
|---|---|---|
| Number passes format check | Representation matches numbering rules known to the validator | Number is assigned, active, or belongs to a specific person |
| Provider accepts send request | Delivery job accepted under contract | Device received the code or user read it |
| Message/call delivery status present | A delivery status reported by the provider | Identity of recipient or exclusive control |
| Caller presents valid OTP | Presenter obtained the secret of an active challenge | Secret was definitely read directly by the account owner |
| Mobile-network number verification | Relationship confirmed by carrier within that mechanism's scope | Legal identity or continuity with the previous account owner |
| No SIM change seen in observation window | Data source reported no matching event within checked coverage | Number never changed hands or cannot be compromised |
| Number verified long ago | Account previously proved a relationship with the number | That relationship still holds today |

OTPs can be guessed, leaked, or forwarded. Hence, even "currently controlling the number" must be understood at the assurance level of how the evidence was gathered.

For example, Minh is assigned a number that Lan stopped using. Minh enters the correct OTP sent to that number. Code verification worked properly, yet it does not prove Minh is Lan. If the application automatically lets Minh replace Lan's passkey, the bug lies in inferring the relationship between the phone number and the account.

## 2. Why can signals change or mislead?

A phone number is a routing address with a lifecycle. The user, device, SIM, carrier, or call handling can change while the digit string remains identical.

| Situation | Impact on evidence | Appropriate interpretation |
|---|---|---|
| Legitimate SIM or eSIM replacement | Link between subscription and SIM changed | May warrant extra verification; insufficient alone to conclude fraud |
| Unauthorized SIM swap | Someone else can receive messages sent to the number | A valid OTP may still come from an attacker |
| Number porting | Digit string remains same; serving carrier changes | Must evaluate timing and context; do not assume all ports are malicious |
| Number reclaimed and recycled | A new holder may receive codes meant for an old account | Current code receipt does not prove historical relationship |
| Call forwarding, PBX, or voicemail | Secrets can reach other destinations or multiple people | Voice is not inherently an isolated control path |
| Shared phone or synced notifications | Multiple people or devices may see the code | Do not assume exclusive control |
| Phishing or support impersonation | Legitimate user may hand the code to someone else | Entering a valid OTP does not prove the presenter initiated recovery |
| Corporate number or family member's number | Recipient may not be the application account owner | Requires policy regarding channel eligibility |

NIST classifies out-of-band verification over the public switched telephone network as restricted within its guidance and recommends examining indicators such as device changes, SIM changes, and porting. This does not mean all phone OTPs are forbidden or that every SIM change is an attack. See [NIST SP 800-63B-4, Authentication Using the Public Switched Telephone Network](https://pages.nist.gov/800-63-4/sp800-63b.html#authentication-using-the-public-switched-telephone-network).

Incoming call Caller ID is also insufficient proof of number control. Never rely solely on the screen displaying the right phone number as grounds for recovery.

## 3. Account relationship must be established beforehand

A phone number eligible for recovery must have a binding record with the account, such as:

```text
PhoneBinding
  id
  tenant_id, account_id
  protected_phone_reference
  normalized_number
  version
  state
  enrolled_at
  last_control_verified_at
  recovery_eligibility
  enrollment_authorization_reference
```

This is an illustrative model. Full numbers must be protected per data design; an opaque reference does not by itself encrypt or protect the target value it points to.

Distinguish:

- **Enrolling a new number:** proving messages can be received at that number.
- **Authorizing binding to the account:** requires permission to modify methods on the account itself.
- **Using the number for recovery:** requires an eligible binding, current evidence, and policy suited to the action.

An OTP sent to a new number only resolves the first step. It does not grant a stranger permission to attach a new number to an account whose email they know.

If an already-registered authentication method remains available, changing the number may require re-authenticating with that method. If all methods are lost, an approved recovery process must be used. Never use verification of a new number as circular proof to let that new number recover the old account.

OWASP treats replacing MFA factors as a high-risk operation requiring appropriate authorization checks and notifications. See [Multifactor Authentication Cheat Sheet, Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors). When a phone number acts as a recovery path, changing the number should be evaluated with corresponding caution.

### 3.1. Binding versions prevent old evidence from applying to new numbers

Challenges must be bound to a specific `phone_binding_id` and `binding_version`:

```text
Request R -> account A -> PhoneBinding P, version 7
Challenge C -> Request R -> P, version 7 -> purpose RECOVER_MFA
```

If changing the number or security attributes increments the version to 8, evidence for version 7 must never carry over automatically to version 8. Rules are needed to revoke or re-evaluate open requests, challenges, and grants tied to the old version.

Do not store an OTP outcome as a permanent verified flag that persists across number changes. `last_control_verified_at` is the timestamp of a historical event, not an indefinite guarantee.

### 3.2. A phone number is not an immutable identity key

Use a stable internal account ID to identify users within the system. A phone number matching another profile must never automatically merge accounts, transfer data, or reassign ownership.

Products may allow or disallow shared phone numbers depending on business requirements. Either way, shared numbers never substitute for verifying authorization per account. Never assume one number always maps to one human throughout its lifecycle.

## 4. Number normalization aids matching, not proving control

Two input formats may point to the same destination; conversely, the same local digit string can mean different things across countries. Consistent normalization rules and clear region context are required.

Specialized libraries can aid parsing, formatting, and region validation. The [libphonenumber FAQ, What does it mean for a phone number to be valid?](https://github.com/google/libphonenumber/blob/master/FAQ.md#what-does-it-mean-for-a-phone-number-to-be-valid) explicitly states the library cannot determine whether a number is currently assigned to someone or reachable.

Within the recovery flow:

1. Parse and normalize according to the input contract.
2. Select the eligible phone binding from server-side records.
3. Send to the destination belonging to that binding; never take an arbitrary payload number as a replacement destination.
4. Bind evidence to the exact binding record and version.
5. Re-verify the binding prior to executing sensitive actions.

If asking users to re-enter their full number for confirmation, that input is only matching data. Knowing a phone number is not a reliable secret factor.

Do not infer the current carrier solely from a number prefix. Do not treat the number's country, IP address, or device type as a substitute for control evidence. Those details can inform risk assessment, but they do not conclusively identify a person.

## 5. Separate control evidence from risk signals

An evaluator should keep distinct data categories separate:

| Category | Examples | Role |
|---|---|---|
| Established relationship | Number bound to account via permitted process | Select eligible channels that may participate in recovery |
| Current control evidence | OTP verified and consumed in matching challenge | Record proof at a specific point in time |
| Network evidence | Number verification result under carrier contract | Prove a specific technical relationship |
| Change indicators | Recent SIM pairing change, port-out, number change | Adjust confidence level and supplementary requirements |
| Application context | New device, consecutive method changes, anomalous requests | Spot situations needing throttling or extra review |
| Data quality | Source, freshness, coverage, and query errors | Decide whether results are usable |

CAMARA NumberVerification describes verifying a number associated with a SIM on a device connected to mobile data. That is a specific network-mechanism scope, not legal identity verification or proof the user owns the application account. See [CAMARA NumberVerification](https://github.com/camaraproject/NumberVerification).

CAMARA SimSwap describes information about recent SIM pairing changes tied to a mobile account. Such an event should not be interpreted as fraud without evaluating context. See [CAMARA SimSwap](https://github.com/camaraproject/SimSwap).

In real integrations, read the contract and API version supported by the provider: carrier coverage, lookback windows, access requirements, status meanings, and rate limits can differ. Examples in this lesson are not schemas of those APIs.

### 5.1. Do not count SMS and voice as two independent factors

Sending one code via SMS and another via voice call to the same number does not create two independent factors. Both receiving paths can be affected simultaneously by number hijacking, forwarding, or device access.

A number verification result and an SMS OTP on the same subscription may also both depend on current subscription control. They can supplement technical information, but should not be summed like two wholly independent identity sources.

When supplementary evidence is needed, assess dependency levels. For instance, an email might itself be recoverable solely via the same suspected phone number. Having two verification screens does not guarantee two distinct roots of trust.

## 6. Freshness, provenance, and unknown states

An observation is not merely a `true/false` boolean. It carries a time window and provenance:

```yaml
signalType: SIM_CHANGE_OBSERVATION
phoneBindingRef: protected-binding-reference
bindingVersion: 7
source: approved-provider
result: NO_CHANGE_IN_WINDOW
observationWindow:
  from: 2026-11-20T09:00:00Z
  to: 2026-11-23T09:00:00Z
fetchedAt: 2026-11-23T09:00:03Z
validUntil: 2026-11-23T09:05:03Z
providerCorrelationRef: protected-provider-reference
```

This record is an internal example. Observation windows and TTLs were chosen for illustration and do not imply every carrier provides identical history or that data remains valid for exactly five minutes.

Preserve at least these distinctions:

| Result | Meaning to preserve |
|---|---|
| `CHANGE_OBSERVED` | An event of the type and scope confirmed by the source occurred |
| `NO_CHANGE_IN_WINDOW` | No event reported within known window and coverage |
| `UNKNOWN` | Insufficient data to determine |
| `UNSUPPORTED` | Number or network unsupported for this query |
| `UNAVAILABLE` | Result unobtainable due to error or outage |
| `STALE` | Result no longer fresh enough for the current decision |

Never write `hasRecentSimSwap != true` and treat all remaining cases as safe. `null`, timeouts, unsupported numbers, and "no change observed within checked scope" are distinct states.

A fresh fetch timestamp does not mean the underlying data is fresh. A newly returned response may reflect an observation window that ended earlier. Distinguish `fetchedAt` from event timestamps and observation windows.

Similarly, a number linked to the app three years ago only tells you the age of the binding record. It does not prove the same person continuously controlled the subscription over those three years.

When checking multiple times, never stitch disjoint results into a continuous claim beyond what the provider guarantees. A data gap between two observations remains a gap.

## 7. Translate signals into clearly scoped decisions

A composite score must never mask mandatory prerequisites. For example, many favorable location and device signals must never compensate for an OTP belonging to the wrong account or a number never eligible for recovery.

Decisions can be split into two layers:

```text
Layer 1: Is phone evidence eligible to participate?
    Binding matches account, tenant, and version?
    Channel permitted for this purpose?
    Challenge matches context and is unexpired?
    Control proof accepted by server?
    Supplementary data fresh enough and from a trusted source?

Layer 2: Is the overall recovery action eligible?
    Which credential type will be modified?
    Is independent evidence required?
    Are there signs of number or account takeover?
    Is an additional review flow required?
    How are post-recovery authority and sessions handled?
```

An illustrative policy table:

| Scenario | Appropriate decision within lesson scope |
|---|---|
| Number unlinked to account, even if OTP is received | Do not use as recovery evidence for that account |
| Valid binding and OTP, no known adverse signals | May record one piece of phone evidence; proceed to action policy check |
| Valid OTP but recent SIM swap detected | Require review or suitable alternative evidence; do not rely solely on OTP to change factors |
| Reliable info that number moved to another person | Do not use that historical binding for automatic recovery |
| Carrier data missing or unsupported | Keep unknown state; apply defined fallback branch |
| SMS failed but voice to same number succeeded | May record voice evidence per policy; creates no extra independent factor |
| Valid OTP but binding version changed | Do not apply old evidence to current binding |
| Sufficient phone evidence, but action replaces all passkeys | Decide under high-risk action policy; do not infer from a single verification flag |

Internal outcome labels should clearly state scope, such as:

```text
PHONE_EVIDENCE_RECORDED
ADDITIONAL_EVIDENCE_REQUIRED
PHONE_BINDING_NOT_ELIGIBLE
SIGNAL_DATA_INSUFFICIENT
RECOVERY_POLICY_APPROVED
```

`PHONE_EVIDENCE_RECORDED` and `RECOVERY_POLICY_APPROVED` are not the same state.

A waiting period after a SIM change can be a policy risk-reduction measure, but its expiration does not turn a number hijacker into the account owner. Never rely on elapsed time as sole identity evidence.

Accounts need not always be rejected outright when one signal is unfavorable. The system can stop using the phone channel for the current request and offer pre-issued recovery codes, an available authenticator, or an approved identity verification workflow. Offer only methods designed and operated by the product.

## 8. Secure signal collection and usage flow

A reference flow:

```mermaid
sequenceDiagram
    participant U as Requester
    participant R as Recovery Service
    participant P as Binding & Request Store
    participant T as Signal Provider
    participant D as SMS or Voice Delivery

    U->>R: Start recovery request
    R->>P: Read eligible phone binding and version
    R->>T: Fetch signal for exact phone binding
    T-->>R: Result, scope, and timestamps
    R->>R: Check data quality and policy
    R->>P: Re-check version, create challenge if permitted
    R->>D: Deliver secret to server-selected destination
    U->>R: Present code in exact recovery context
    R->>P: Verify, consume challenge, and record evidence atomically
    R->>R: Evaluate authorization for next action
    R-->>U: Next step permitted by policy
```

Not every product requires a network signal provider. If one is used, source quality and coverage must be reflected in decisions. Without one, never fabricate a "no SIM change" result.

Implementation principles:

1. **Select destination server-side.** Clients may pick a contract-permitted channel, but must never alter the destination number or request's account owner.
2. **Bind queries to specific bindings.** Results must apply to the exact number, binding version, and query scope; never misuse cached results from another number.
3. **Authenticate sources.** Accept results only from connections or callbacks meeting the provider's authentication scheme. Never trust a browser-sent JSON containing `providerVerified: true`.
4. **Enforce event ordering.** Late or duplicate callbacks must never overwrite fresher observations or revive revoked bindings.
5. **Re-check prior to granting authority.** Expiration, version, and request status can change after calling the provider.
6. **Record evidence scope.** Store evidence tied to request, challenge, purpose, phone binding, and expiration; never merely flip a global flag on the account.

Avoid holding database locks across slow network calls without an operational strategy. Fetch external data outside transactions, then re-verify binding snapshots, versions, freshness, and state inside the transaction before accepting.

An illustrative pseudocode block:

```text
binding_snapshot = resolve_eligible_phone_binding(request_context)
observation = fetch_or_resolve_signal(binding_snapshot)

validate observation source, target, coverage and freshness
decide whether this phone path may continue

issue and deliver a challenge bound to:
    request, account, tenant, purpose,
    binding_id, binding_version and generation

on proof submission:
    begin transaction
        lock request and binding state under a shared protocol
        require binding still matches challenge snapshot
        require request and challenge are active and unexpired
        require attempt budgets allow verification
        verify and atomically consume the challenge
        record scoped phone-control evidence
        persist the operation result
    commit

evaluate the full recovery policy
```

This snippet illustrates invariants only. OTP verification still requires secure code generation, protected verifiers, durable attempt budgets, and retry handling. A provider's successful delivery update never substitutes for the user presenting the code.

If number changes happen concurrently, both the update operation and verifier must use the same versioning or locking protocol. Accepted outcomes must correspond to a valid serialization order, never a mix of old and new numbers.

## 9. Do not turn provider errors into favorable signals

The following logic contains an inference bug:

```text
try:
    recent_change = provider.check(number)
catch timeout:
    recent_change = false

if not recent_change and otp_correct:
    approve_recovery()
```

It converts "unknown whether a change occurred" into "no change occurred", while conflating OTP verification with recovery authorization.

A clearer branching structure:

```text
if binding mismatch or binding not eligible:
    do not use this phone evidence

else if proof not accepted or proof expired:
    do not record phone-control evidence

else:
    record the accepted proof in its exact scope

    switch usable signal result:
        CHANGE_OBSERVED:
            apply the documented elevated-risk path
        NO_CHANGE_IN_WINDOW:
            continue policy evaluation within the observed coverage
        UNKNOWN, UNSUPPORTED, UNAVAILABLE, STALE:
            apply the documented insufficient-data path

    authorize the requested action only if its full policy passes
```

This illustrates preserving data semantics. Policy may decide not to rely on phone evidence in a specific branch; recording proof history does not imply that evidence suffices for authorization.

Insufficient-data branches must be designed ahead of time: for example, requiring alternative evidence or delaying processing. Never let the system silently fail over to voice, skip MFA, or fall back to guessable security questions just to finish the flow.

Also avoid treating provider errors as proof of user fraud. Distinguish undetermined risk, operational outages, and genuine adverse indicators. That distinction helps choose proper user support and avoid wrongful lockouts.

## 10. Typical scenarios

### 10.1. Valid OTP received after a SIM swap

Lan loses access to her phone; another party receives codes sent to her registered number. A fresh SIM swap observation exists, and the MFA change request originates from an unusual context.

The verifier may accept the matching code for the challenge, yet policy must not rely solely on that code to replace MFA. An appropriate method that does not depend entirely on controlling the suspected number is required.

Sending another voice OTP to the same number fails to address the root problem. It alters secret delivery rather than proving Lan regained subscription control.

### 10.2. Legitimate SIM change when upgrading phones

Hung moves to a new phone and switches eSIMs legitimately. The SIM change signal is real, yet Hung still possesses pre-issued recovery codes or another working authenticator.

The system should let him proceed down the branch suited to those pieces of evidence instead of permanently labeling him fraudulent. Once authorized, the phone binding and new methods can be updated per process.

Network events are inputs to decisions; they do not independently dictate user intent.

### 10.3. Another person is reassigned an old number

Lan abandons a number without updating her application profile. Minh is later assigned that number by the carrier and receives an OTP.

Even with no recent SIM change in the provider's observation window, that does not rule out prior number recycling. The new OTP proves Minh's ability to obtain the code, not a connection between Minh and Lan's account history.

This is why "stable number" status is never used as identity verification. For dormant accounts or high-risk actions, policies may require pre-arranged evidence or alternative recovery procedures.

### 10.4. SMS and voice reach different endpoints

A number may receive SMS on one device while calls forward to a PBX or voicemail. Depending on actual setup, who answers the call may differ from who reads the SMS.

Applications must understand the boundaries of channels they allow. Never assume calls are answered by the rightful human account owner; never treat call connection as proof the requester read a code.

If offering voice for accessibility or network conditions, still enforce challenge bindings, quotas, and evidence policies. Never elevate trust solely by changing delivery methods.

### 10.5. User no longer has the old number

A genuine user may lose both their phone number and authenticator device. Forcing them to enter a code sent only to the old number creates a dead end.

The system needs a designed alternative recovery path. Providing a new number or knowing profile info does not authorize binding the new number. Re-binding authority arises only after the corresponding recovery policy passes.

## 11. Lifecycle management, abuse prevention, and data privacy

### 11.1. Re-evaluate bindings on events and risk

A single past verification does not indefinitely safeguard future requests. Identify events altering number eligibility, such as profile number changes, recovery privilege revocation, detected account takeover, or data showing the binding is no longer reliable.

Not every user needs re-verification on the exact same cadence. If implementing re-check policies, weigh risk levels, accessibility, and real product metrics.

Repeatedly sending codes also does not solve recycled numbers: whoever holds the new number can still enter them correctly. Re-verification must stay within its valid scope of inference.

### 11.2. Curb both account enumeration and delivery costs

Initiating recovery must never expose full numbers or confirm which number ties to an email for unauthorized callers. Reveal partial destinations only in contexts permitted by policy.

Quotas must span requests, accounts, destination numbers, call sources, tenants, and appropriate total cost caps. Never rate-limit only OTP guesses while permitting unlimited SMS, voice calls, or carrier lookups.

Repeated requests can harass recipients and drive up bills. Resend policies, automation defenses, and pre-screening of ineligible destinations before calling external services are needed.

Anonymous recovery requests must never automatically delete channels, revoke all sessions, or permanently lock a victim's account. Such changes demand appropriate grounds and authorization.

### 11.3. Data minimization and reference protection

Collect only signals needed for the defined decision. Do not store unbounded detailed telecom histories when only a time-bound, scoped outcome is needed.

Phone numbers occupy a smaller, more enumerable space than long random secrets. Unkeyed hashing of numbers does not render them anonymous. If matching or rate-limiting requires a fingerprint, use a keyed mechanism with access management; still treat it as protected data.

Protect full numbers, provider details, and change histories with access control, appropriate encryption, and retention limits. Logs and traces must omit OTPs, recovery grants, or provider payloads carrying unnecessary sensitive fields.

Decision audits might record:

```text
request_reference
phone_binding_reference
binding_version
proof_type
proof_verified_at
signal_source
signal_result
observation_window
signal_freshness
policy_version
decision_reason
```

References can still link to an individual within the system, so access controls remain necessary. Never use full phone numbers as metric labels.

Track unsupported data rates, timeouts, stale signals, step-up requirements, and completions via alternative methods separately. Collapsing everything into "phone verification failed" makes it hard to separate integration faults from policy issues.

## 12. Behaviors to verify during implementation

The table below lists behavioral requirements to verify, not test results executed with this lesson.

| Scenario | Required behavior |
|---|---|
| Validly formatted number with no account binding | Does not become a recovery channel via format alone |
| Provider reports successful delivery | Does not establish evidence user presented the secret |
| Valid OTP for old binding version | Does not carry over to new number or version |
| New number successfully receives OTP | Not bound to account without modification authority |
| Valid OTP despite credible hijacking info | Does not auto-authorize sensitive credential changes |
| Legitimate SIM swap alongside eligible backup evidence | Handled via appropriate branch; not flagged fraudulent solely from the event |
| No changes in short observation window | Does not conclude the same person held the number throughout history |
| Carrier lookup times out or unsupported | Preserves insufficient-data state; never flips to favorable |
| Freshly fetched data with old observation window | Evaluates freshness from underlying data and policy |
| Old callback arrives after newer result | Does not overwrite newer state or revive revoked bindings |
| Two numbers or tenants with nearby cached results | Never misapplies cached results or mixes evidence |
| SMS and voice both succeed on one number | Never counted automatically as two independent factors |
| Reassigned number's new holder enters valid OTP | Never infers they are the historical account owner |
| Multiple users share a corporate number | Never merges or transfers account ownership automatically |
| Number changed concurrently with verification | Enforces deterministic ordering; rejects stale snapshots |
| Repeated resend requests | Quotas protecting recipients and costs remain active |
| User lost old number | Alternative recovery path exists per defined policy |
| Evidence suffices to advance one step | Never mints full-privilege session or strips all MFA |
| Credential modification step authorized | Checks current authority and processes sessions per policy |
| Operational logs, metrics, and error reporting | Never leaks secrets or exposes full numbers unnecessarily |

Even after recovery prerequisites pass, changing passwords, MFA, or passkeys still requires scoped, time-bound authority, re-checking current state, security alerts, and appropriate session/refresh token handling. Phone verification alone does not complete those tasks.

The question to keep during design is: **what did the data source just prove, for which number and binding, over what time window, and how far does policy permit relying on that conclusion?** Evidence of current code receipt holds value only within the exact scope the system genuinely verified.
