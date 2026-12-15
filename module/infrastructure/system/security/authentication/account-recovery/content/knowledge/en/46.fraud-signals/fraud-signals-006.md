# Phone takeover signal

## 1. What is a phone takeover signal?

Phone takeover signal is information indicating that the ability to receive SMS or calls at a phone number may have changed, been tampered with, or is no longer tied to the account owner as previously known by the system.

In account recovery, phone numbers are often used to receive password reset codes, verify MFA replacement requests, or contact support. When someone else controls this channel, they can receive the exact code the system just sent. The OTP remains technically valid, yet receiving the code is no longer sufficient to conclude the requester is the prior account owner.

Three things must be distinguished:

- **Change event:** a SIM reissue, eSIM transfer, number port, or related change occurred.
- **Risk indicator:** events and context requiring the system to add controls.
- **Confirmed takeover:** sufficient evidence exists under the incident-handling process.

Legitimate users also replace damaged SIMs, switch phones, or change carriers. Therefore, a SIM-change event does not by itself prove fraud; it indicates that trust in the phone channel needs to be re-evaluated.

NIST SP 800-63B-4 treats out-of-band verification over PSTN as a restricted authenticator and recommends checking indicators such as device swap, SIM swap, and number porting before using that channel to send authentication secrets. The guidance also requires offering an appropriate alternative authenticator within the applicable scope. [NIST SP 800-63B-4, section 3.1.3.3](https://pages.nist.gov/800-63-4/sp800-63b.html#pstn)

**Illustrative scope:** statuses, time intervals, data structures, and Java code in this article are educational designs. They are not mandatory thresholds from carriers, NIST, or OWASP.

## 2. Situations that can alter control

| Situation | What can change | Perspective in recovery |
| --- | --- | --- |
| SIM swap or SIM reissue | Binding between subscriber number and active SIM | Check recent events and context; do not conclude intent prematurely |
| eSIM transfer to another device | Device or SIM profile used for the subscription | Must know whether the data source observes this transfer type |
| Mobile number porting | Carrier serving the phone number | Can be legitimate or performed without authorization |
| Phone number recycled and reassigned | The person using the number changed per subscriber lifecycle | New OTP recipient may not be the old account owner |
| Phone lost or accessed without permission | Someone can read messages and notifications | May not produce any SIM swap event |
| Software reading or forwarding SMS | Code contents can reach another party | SIM swap APIs may not detect this |
| Call forwarding | Where voice calls are received | Do not infer SMS is also forwarded |
| Carrier account compromised | Ability to request config changes or port numbers | Needs corresponding handling flow, not just sending more codes |

SIM swap and number porting are different concepts. One data source may group them into a generic event; another supplies them separately. Integration adapters must preserve the provider's exact semantics rather than assuming every API observes the same type of change.

An identical phone number in the database does not guarantee the recipient is still the same person. The relationship to protect is:

~~~text
application account
    ↔ linked phone number
    ↔ binding and verification history
    ↔ right to use the number at recovery time
~~~

## 3. Takeover chain through the recovery path

A defensive scenario to recognize can unfold as follows:

1. The application account has a recovery phone number.
2. SMS reception at that number shifts to another person.
3. That person initiates a forgot-password or lost-MFA request.
4. The system sends an OTP to the stored number.
5. The new recipient enters the exact OTP.
6. If the flow only checks the OTP, they can change credentials and retain access.

The key point is at step 5: no cryptographic error or code-comparison failure occurs. The problem is that the system assigned overly broad meaning to the evidence "received a current SMS".

Do not use phone-based OTP as the sole evidence for every MFA or passkey replacement operation. Each operation's policy must specify the appropriate evidence set and assurance level.

A transferred SIM does not by itself disclose a passkey private key or TOTP seed. However, if the service allows SMS to reset those factors, the fallback path can weaken protection across the entire account.

OWASP describes the risk of taking over a number to receive OTPs and recommends monitoring number changes or SIM change events while preferring methods less reliant on SMS/voice. [OWASP Multifactor Authentication Cheat Sheet, SIM Swap and Phone Number Takeover](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#sim-swap-and-phone-number-takeover)

## 4. Where to collect signals from?

### 4.1. External sources

Carriers or signal providers may offer the timestamp of the last SIM change, results checking whether a change occurred within a lookback window, or other contractually defined data.

Not every number, carrier, or country is supported. Clarify:

- Event types observed, including limits for eSIM and multi-SIM.
- Coverage, historical retention window, and update latency.
- Semantics of negative results, null fields, and errors.
- Authentication mechanism, query authorization scope, and data usage constraints.
- Time units and end boundary of the checked interval.
- How the exact subscriber or number referred to in the result is identified.

The CAMARA SIM Swap specification includes operations to retrieve the SIM swap date and check changes over a past interval. In the cited release, a null date value has semantics tied to history retention limits; it must not be arbitrarily interpreted as "this number has never had a SIM swap". Adapters must account for both the monitoring window and the semantics of the exact integrated version. [CAMARA SIM Swap, specification r4.3](https://github.com/camaraproject/SimSwap/blob/r4.3/code/API_definitions/sim-swap.yaml)

A no-event result is only valid for the defined observation scope. It does not rule out a lost phone, SMS-reading software, or tampering outside the source's visibility.

### 4.2. Internal sources

The application can observe events such as:

| Signal | Supporting value | Limitation |
| --- | --- | --- |
| Recovery number recently changed | Shows binding change in the app | Does not tell whether carrier swapped the SIM |
| New device requesting MFA removal | Increases sensitivity of the request | Legitimate users who lost their phone also encounter this |
| Repeated OTP requests or wrong submissions | Helps detect abuse | Does not prove control of the number changed |
| User reports loss of signal and account access | Basis to open incident verification flow | Initial report still needs evaluation |
| Email changed then phone changed shortly after | Shows security-change sequence worth reviewing | May be a legitimate update |
| Number not re-verified for a long time | Shows historical binding may be stale | Does not mean number was reassigned |

Do not take phoneTakeover=false from a client request as evidence. Browsers and requesters are not trusted sources to confirm a channel is safe.

## 5. Modeling the signal along with data completeness

A simChanged boolean is insufficient to represent every situation. Separate **observation content** from **observation quality and scope**.

~~~text
eventState:
    CHANGE_OBSERVED
    NO_CHANGE_OBSERVED_IN_WINDOW
    UNKNOWN

coverage:
    SUPPORTED_FOR_REQUESTED_SCOPE
    PARTIAL
    UNSUPPORTED

quality:
    FRESH
    STALE
    UNAVAILABLE
    INVALID_RESPONSE
~~~

Cases to keep distinct:

| Outcome | Interpretation |
| --- | --- |
| Change within policy window of interest | Controls must be applied to the phone channel |
| No change within fully observed window | Reduces part of the uncertainty for that signal type |
| Only 24 hours observable while policy needs 72 hours | Insufficient data for the current requirement |
| Timeout or unauthorized query | Unknown, not a safe outcome |
| Expired response | Must refresh or use an alternative path |
| Data returned for another number or binding revision | Must not be used for this case |

Example normalized internal snapshot:

~~~json
{
  "signalId": "phone-signal-example",
  "caseRef": "recovery-case-example",
  "phoneBindingRevision": 12,
  "eventState": "CHANGE_OBSERVED",
  "eventAt": "2026-11-23T02:00:00Z",
  "checkedAt": "2026-11-23T03:00:00Z",
  "validUntil": "2026-11-23T03:05:00Z",
  "observationWindowHours": 72,
  "coverage": "SUPPORTED_FOR_REQUESTED_SCOPE",
  "quality": "FRESH",
  "sourceRef": "approved-source-ref",
  "policyVersion": "phone-recovery-policy-v4"
}
~~~

This is not a specific provider's API schema. The 72-hour window and five-minute lifetime illustrate two different concepts:

- Lookback window defines how far back past events must be inspected.
- Snapshot lifetime defines until when the result can be reused.

A freshly queried result can still describe slowly updated source data. Source lag must be evaluated as well, not just checkedAt.

### 5.1. Handling invalid timestamps

A change timestamp in the future may stem from unit mismatches, time zones, or bad data. Do not clamp negative event age to 0 and treat it as a valid event without logging an anomaly.

Use timezone-aware timestamp formats when exchanging data and normalize to a consistent reference clock. Policy must specify window boundaries: whether an event exactly on the boundary counts.

Do not use client clocks to compute result freshness or case expiration.

## 6. Turning signals into channel decisions

Phone takeover signal should primarily affect **whether the phone channel may be relied upon for this operation**.

| Situation | Illustrative action |
| --- | --- |
| Recent change, no fraud evidence yet | Require independent method; limit using phone as decision basis |
| Number takeover confirmed per process | Stop using that channel for recovery and escalate to incident handling |
| Mandatory source timed out or insufficient coverage | Retry with limits or use phone-independent recovery path |
| No change observed, suitable and unexpired data | Continue full recovery policy; do not auto-approve |
| User replaced SIM legitimately and holds another authenticator | Use that authenticator per policy to continue |
| User lost all authenticators | Route to approved alternative process if available |

"Do not use the phone channel as a decision basis" does not necessarily mean locking the entire account or blocking all existing sessions. Account-protection measures must match evidence strength and incident scope.

A reset request from an unverified party should not suffice to lock out the victim's legitimate logins. Attackers might intentionally send repeated requests or fake reports to cause denial of service.

### 6.1. Additional methods must be independent

Sending an SMS and then placing a voice call to the same number usually still depends on the same subscriber control. Sending two different SMS codes does not create an independent channel either.

A backup email is only as useful as its assurance level. If that email can be reset immediately using the very same suspected phone number, the recovery path still has a circular dependency.

Options that policy may consider include an available registered authenticator, previously issued recovery codes, or an assisted verification process. Do not assume all options are equivalent; conditions for password reset may differ from conditions for removing MFA.

### 6.2. Waiting periods do not prove identity

A waiting period can be applied to certain sensitive changes, yet letting a waiting period expire does not make a hijacked number safe again.

For instance, if a rule only checks "SIM swap in the last 24 hours," an unauthorized controller can simply continue holding the number past that mark. Incident history, handling status, and independent evidence must be evaluated rather than auto-allowing once the event leaves the window.

## 7. Java example: routing by signal condition

The example below checks snapshot usability and selects a handling branch. It does not call carrier APIs, send OTPs, verify identity, or change credentials. Records require Java 16 or newer.

~~~java
import java.time.Instant;
import java.util.Objects;

public final class PhoneRecoveryPolicy {
    public enum SignalState {
        RECENT_CHANGE,
        NO_CHANGE_IN_REQUIRED_WINDOW,
        UNKNOWN
    }

    public enum Route {
        INCIDENT_REVIEW,
        RECHECK_OR_NON_PHONE_RECOVERY,
        REQUIRE_INDEPENDENT_RECOVERY,
        CONTINUE_FULL_RECOVERY_POLICY
    }

    public record Observation(
            String phoneRef,
            long bindingRevision,
            SignalState state,
            Instant checkedAt,
            Instant validUntil) {
        public Observation {
            Objects.requireNonNull(phoneRef);
            Objects.requireNonNull(state);
            Objects.requireNonNull(checkedAt);
            Objects.requireNonNull(validUntil);
            if (bindingRevision < 0 || !validUntil.isAfter(checkedAt)) {
                throw new IllegalArgumentException("Invalid observation");
            }
        }
    }

    public static Route route(
            Observation observation,
            String expectedPhoneRef,
            long currentBindingRevision,
            boolean confirmedPhoneCompromise,
            Instant now) {
        Objects.requireNonNull(expectedPhoneRef);
        Objects.requireNonNull(now);

        // This flag must refer to the current account and phone binding.
        if (confirmedPhoneCompromise) {
            return Route.INCIDENT_REVIEW;
        }

        if (observation == null
                || !observation.phoneRef().equals(expectedPhoneRef)
                || observation.bindingRevision() != currentBindingRevision
                || observation.checkedAt().isAfter(now)
                || !now.isBefore(observation.validUntil())) {
            return Route.RECHECK_OR_NON_PHONE_RECOVERY;
        }

        return switch (observation.state()) {
            case RECENT_CHANGE -> Route.REQUIRE_INDEPENDENT_RECOVERY;
            case UNKNOWN -> Route.RECHECK_OR_NON_PHONE_RECOVERY;
            case NO_CHANGE_IN_REQUIRED_WINDOW ->
                    Route.CONTINUE_FULL_RECOVERY_POLICY;
        };
    }

    private PhoneRecoveryPolicy() {}
}
~~~

Adapters must only emit NO_CHANGE_IN_REQUIRED_WINDOW when the data source genuinely covers the policy requirement. Never map unsupported responses, ambiguous nulls, or API auth errors to this state.

confirmedPhoneCompromise must originate from an authorized process and be bound to the exact account, number, and current binding revision. Never accept that boolean directly from the requester.

CONTINUE_FULL_RECOVERY_POLICY only means continuing remaining checks. It does not grant permission to reset a password, remove MFA, or issue a session.

Policy versions and observation scopes must be enforced in real systems. This simplified example does not carry enough metadata to validate those conditions by itself.

## 8. When in the recovery flow should checks occur?

Do not check only when sending the first SMS. A SIM swap event can happen after case initiation and before the recipient submits the code.

~~~mermaid
sequenceDiagram
    participant U as Requester
    participant R as Recovery service
    participant S as Phone signal source
    participant P as Policy engine
    U->>R: Initiate recovery request
    R->>R: Anti-abuse and create case
    R->>S: Lookup for linked number
    S-->>R: Result with observation scope
    R->>P: Evaluate channel and request evidence
    P-->>R: Permitted handling path
    R-->>U: Guidance within view permissions
    U->>R: Submit evidence and request continuation
    R->>R: Check state and data freshness
    R->>P: Re-evaluate as needed
    P-->>R: Current decision
    R->>R: Perform operation if all conditions pass
~~~

Key checkpoints:

1. Before relying on SMS or voice to issue recovery evidence.
2. After changes to the phone number or relevant security information.
3. Before completing credential replacement, especially for long-lived cases.
4. When a verified incident event or report arrives.

If the number on the account changes while a case is open, never reuse a lookup result from the old number for the new number. Use revisions or concurrency controls to detect changes.

Tokens must still be bound to the right account, case, purpose, and appropriate binding revision. Being single-use does not fix sending a token to a channel that lost trust.

When changing credentials, update case state and consume single-use evidence consistently. Session or refresh-token invalidation policies must be enforced according to change type and incident level.

## 9. Integrating signal sources without creating new weaknesses

### 9.1. Server-side queries bound to the exact subject

The number queried must come from the server-side account binding or a controlled number-change flow. Do not let clients pass an arbitrary number and use that number's result to approve the case.

Normalize numbers by appropriate rules, including country codes and handling ambiguous inputs. Valid formatting does not prove ownership.

If a source requires verifying query authorization or user consent, enforce that mechanism properly. Do not turn a recovery endpoint into a lookup oracle for any phone number's subscriber history.

### 9.2. Timeouts, retries, and circuit breakers

Define timeouts, bounded retry counts, and handling when the service is unavailable. Retries should avoid creating query storms or unbounded costs.

When a circuit breaker opens, record the source-unavailable status. Never use a default like noSwap=true to keep the SMS flow running normally.

If the signal is a mandatory prerequisite for the phone path, that path must pause or switch to another permitted method. Independent recovery forms need not stop if they still satisfy policy.

### 9.3. Caches must preserve semantics

Cache keys and cache entries must distinguish number, source, query scope, and relevant normalization version. When applying a cached result to an account, recheck phone binding revision and policy.

Do not reuse a "no change in 24 hours" result as "no change in 72 hours". Do not extend validUntil merely because another request just read the cache.

For asynchronous event sources, handle duplicates, late arrivals, and out-of-order delivery. An older event arriving late must not overwrite a newer state without explicit rules.

Batch-updated or delayed data still leaves an unobservable gap. For sensitive operations, design independent evidence rather than assuming an API eliminated all risks.

## 10. Real-world scenarios and interpretation

### 10.1. User replaces a damaged SIM then forgets password

The source reports a SIM change one hour ago; the user still has a registered security key.

The system does not need to impute fraud. It can require using the security key per policy while keeping the phone channel under extra control. Authenticator verification is checked separately from the phone signal.

### 10.2. No SIM swap but phone was lost

The source reports no SIM swap in the required window. The owner reports a lost phone; whoever holds the device may see SMS on the lock screen or access apps.

The API result does not contradict this scenario. Handling must additionally rely on lost-device status and authoritative evidence rather than continuing to treat SMS as the sole trusted medium.

### 10.3. Source does not support the current carrier

The result is UNSUPPORTED, not NO_CHANGE_OBSERVED_IN_WINDOW. The system uses an alternative flow or requires additional checks per defined policy.

Users in regions with low signal coverage need genuinely usable recovery paths; they should not get stuck in retry loops against an unsupported lookup.

### 10.4. Number reassigned to a new person

A new person receives an SMS code meant for an old account. That does not prove they have rights to the old account.

Never auto-merge accounts or transfer rights just because the current number matches a historical number. Fixing number bindings requires a separate process while protecting both people's data.

### 10.5. SIM swap before code issuance with no other alerts

The system can simply restrict phone-based recovery paths and require independent evidence. There are insufficient grounds to lock all valid sessions or declare the account stolen.

Action scope must match incident confirmation level, not how alarming the signal name sounds.

## 11. Notifications, incident response, and session protection

Public notices at the email or phone entry step must not confirm account existence or disclose subscriber history.

In an appropriately verified recovery context, a notice may say:

> The phone method cannot currently be used to complete this request. Please choose another available verification method or use the recovery support process.

Do not promise "waiting 24 hours guarantees approval". Do not disclose exact thresholds or signal providers after every attempt.

When number takeover is confirmed:

- Restrict use of the affected phone channel for recovery per incident scope.
- Use another established and suitably evaluated notification channel.
- Review password, MFA, passkey, and session changes within the relevant interval.
- Revoke or restrict suspected affected sessions, refresh tokens, and credentials per procedure.
- Restore phone bindings and authentication methods using accepted evidence.
- Close the incident state only when remediation conditions are met, not simply because the SIM change event aged out.

Notifications sent to the hijacked number itself are not independent confirmation. Carrier resolution and in-app privilege restoration are two related processes that do not replace one another.

## 12. Operational data, privacy, and common mistakes

Records should enable tracing decisions without copying secrets:

~~~text
caseRef
accountRef
phoneBindingRevision
signalSourceRef
eventState
coverage
quality
checkedAt
validUntil
policyVersion
decision
reasonCodes
~~~

Do not log OTPs, password reset tokens, or raw responses containing personal data into general logs. Phone numbers and subscriber history require explicit access permissions, purpose limitations, and retention periods.

If using pseudonymous identifiers for numbers, a plain hash does not guarantee anonymity because the phone number space can be brute-forced. Choose keyed identifiers or controlled mapping stores where appropriate; still treat linkable data as sensitive.

Monitor source coverage, timeout rates, latency, rate of legitimate cases rerouted, and confirmed post-recovery incidents. Do not label every SIM swap event as fraud for training models.

| Mistake | Risk | Remedy |
| --- | --- | --- |
| Valid OTP equals rightful owner | New controller of the number can take over account | Evaluate channel and require operation-appropriate evidence |
| No SIM swap equals no takeover | Misses lost devices or SMS interception | Document limits of each signal |
| Timeout converted to no-change result | Infrastructure errors weaken protection | Keep UNKNOWN or UNAVAILABLE state |
| SIM swap always means fraud | Wrongly blocks legitimate users | Combine context and independent verification paths |
| SMS plus voice call to same number count as two independent channels | Both depend on the same subscriber control | Evaluate actual dependencies |
| Auto-allow once monitoring window expires | Number hijacker only needs to wait | Maintain incident state and require evidence |
| Old number signal applied to new number | Decision applied to wrong target | Bind association revision and check revision |
| Many suspicious requests lock entire account | Creates a denial-of-service tool | Restrict specific requests or channels based on evidence |
| Using same number to recover both app and backup email | Creates circular dependency | Design independent recovery paths |

Phone takeover signal helps assess a channel's trustworthiness at a point in time and within an observation scope. Account recovery authority still requires appropriate evidence sets, valid current state, and consistent controls when modifying credentials or sessions.
