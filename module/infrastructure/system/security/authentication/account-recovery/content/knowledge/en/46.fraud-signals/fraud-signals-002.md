# New device signal

## 1. What does "new device" mean in account recovery?

**New device signal** is a signal indicating that the environment submitting a request has not been recognized in the trusted history of an account. It may reflect a new phone, or it may simply be a different browser, a new browser profile, or cleared recognition data on the very same old device.

For example, a user loses the phone holding their MFA app and starts the recovery flow on a borrowed computer. The system sees a new environment, yet this is precisely the situation recovery exists to serve. Someone who has gained access to the victim's email can also open the same flow from their own computer. The "new" indicator alone cannot distinguish these two cases.

The right question is:

> Given the confidence of the available data, how different is this environment from the verified history, and how does that change affect the requested recovery operation?

OWASP recommends using fingerprints, IP addresses, and device-recognition cookies as risk signals; they do not replace authentication. This is a critical boundary when designing recovery. [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#adaptive-or-risk-based-authentication)

## 2. Distinguishing device, browser, session, and authenticator

The following four concepts are often collapsed into a single variable like `trustedDevice`, making policy hard to understand:

| Concept | Example | What can be concluded |
| --- | --- | --- |
| Physical device | Phone or laptop | The hardware the user is operating; web apps generally cannot reliably identify individual physical machines |
| Browser environment | A Chrome profile on a laptop | Can hold separate cookies, settings, and interaction history |
| Authenticated session | Server-issued session after sign-in | Has authentication state, scope, and expiry that must be checked |
| Authenticator | Passkey, security key, OTP app | Can provide authentication evidence when verified under the proper protocol |

One laptop can contain multiple browser profiles. One profile can lose cookies. A valid session can exist on a stolen device.

Nor should "the exact old physical machine" be inferred merely because a registered passkey authenticated successfully: credential storage and syncability depend on the authenticator type. Record the exact evidence verified by the protocol rather than inferring device identity from labels.

In the data model, attributes with specific meanings should be used:

```text
browserContinuity = UNKNOWN
sessionStatus = NO_AUTHENTICATED_SESSION
authenticatorEvidence = NOT_PRESENTED
deviceNovelty = FIRST_SEEN
```

This structure is easier to interpret than `trustedDevice=false`, which can mask many distinct causes.

## 3. Commonly used data sources

### 3.1. Server-issued recognition cookies

The server can issue a random value, containing no readable account information, to recognize the continuity of a browser environment. That value is checked against a server-side record or a structure with appropriate integrity protection.

Design points to clarify:

- Under what circumstances was the cookie issued?
- Does it only mark an observed environment, or an environment that underwent authentication?
- Is the record bound to the exact account undergoing recovery?
- Has it expired, been revoked, or been replaced?
- If copied, could someone else make the system think the environment is familiar?

Recognition cookies should carry protections suited to their use, such as `Secure`, `HttpOnly` when JavaScript access is unnecessary, and a `SameSite` policy fitting the flow. These attributes reduce certain exposure or misuse paths; they do not turn a cookie into proof that the person holding the device is the account owner.

If a cookie is defined solely for risk evaluation, its presence must not be used to grant access to private data, change passwords, or remove MFA.

### 3.2. Browser and operating system characteristics

Characteristics such as browser family, operating system, language, or device type help describe the environment. However, they can change during software updates, profile switches, or privacy-protection features. Some client-sent values can also be spoofed.

An identical User-Agent should not be treated as proof that two requests came from the same device. Nor should a changed User-Agent be treated as proof that someone else is accessing the account.

### 3.3. Composite fingerprints

Fingerprints combine multiple characteristics to estimate the likelihood that an environment matches historical records. They can still:

- Split the same environment into multiple identifiers when configuration changes.
- Merge different environments when characteristics overlap.
- Be mimicked or degraded by anti-tracking protections.
- Create privacy risks if too many attributes are collected.

Accordingly, an appropriate output is usually a similarity level and confidence score rather than an absolute assertion about a physical device.

### 3.4. Keys bound to an environment or application

If a system has a mechanism to register a key and verify key possession, it can provide stronger information than matching browser attributes. Even so, it is still necessary to know what verification preceded key registration, whether the key can be copied or synced, and what privileges that evidence is allowed to support.

Do not automatically treat every "device key" as a qualifying authenticator for recovery. That must be determined by the system's own protocol and registration, usage, and revocation policies.

## 4. Using explainable states instead of a binary flag

An illustrative model can classify environment familiarity as follows:

| State | Meaning | Limitation |
| --- | --- | --- |
| `KNOWN_RECENT` | Signs of continuity with a recently verified environment | Cookies can be leaked or the device compromised |
| `KNOWN_STALE` | Matching record exists, but verification is old | Should not receive the same leniency as a fresh record |
| `FIRST_SEEN` | No trusted association with this account yet | May be a real user switching devices |
| `UNKNOWN` | Insufficient data to compare | Not equivalent to a confirmed new device |
| `CONFLICTING` | Sources give contradictory signals needing handling | Does not automatically mean an attack |
| `REVOKED` | Recognition association or key has been revoked | Do not use that record to relax checks |

The state names above are design proposals in this article, not a protocol standard.

For example, if no cookie is present while the history store is also failing, record `UNKNOWN` with a missing-data reason. Recording `FIRST_SEEN` in that case makes the system turn an observation failure into a conclusion about the user.

Similarly, a revoked record does not become trusted again merely because the corresponding cookie is still sent.

## 5. Building history from verified events

A signal is only meaningful if the comparison baseline is trustworthy. If every recovery request automatically adds the environment to a "known" list, an attacker can send requests ahead of time, wait a while, and return as if it were a familiar device.

Distinguish the following fields:

```text
firstObservedAt       : first time the environment was observed
lastObservedAt        : most recent interaction
lastVerifiedAt        : most recent completion of appropriate verification
verificationMethod    : method used during verification
verificationContext   : sign-in, recovery, or authenticator registration
revokedAt             : revocation timestamp, if any
```

An old observation timestamp is not equivalent to a good verification history. Repeated failed attempts do not make an environment trustworthy either.

Example design rules:

1. Record observed environments for abuse detection.
2. Keep an unverified status when a requester only opens a page or requests a code.
3. Update verified history only after an event that satisfies policy.
4. Record the event source, timestamp, and usage scope.
5. Keep granting additional device trust as a separate decision when needed.

A newly completed recovery may create a "verified via recovery" record. It should not automatically turn that record into "a device trusted enough to bypass all checks," especially when the next operation is changing a recovery channel or removing MFA.

## 6. New device must be evaluated with recovery context

Environment novelty must be combined with the request type and the evidence the user still holds.

| Situation | Meaning of the new device signal | Policy handling direction |
| --- | --- | --- |
| Lost phone, still holds previously issued recovery code | An expected situation | Verify evidence as required by the account |
| Forgot password, still holds registered authenticator | New environment does not invalidate verifiable evidence | Use the flow suited to the retained authenticator |
| Requests MFA removal right after changing recovery email | Part of a sequence requiring closer inspection | Evaluate change history and require appropriate evidence |
| Has familiar cookie but no valid recovery evidence left | Cookie does not resolve missing evidence | Do not waive minimum recovery requirements |
| Many new environments trying many accounts | May reflect automation | Combine rate controls and abuse analysis |
| Only missing cookie after clearing browser data | May be lost recognition state | Switch to a branch that does not depend on old cookies |

Do not let multiple correlated indicators create the illusion of multiple independent pieces of evidence. "No cookie," "unfamiliar fingerprint," and "new browser" can all come from creating one new browser profile.

For MFA replacement, OWASP recommends checking risks such as a new device or location rather than relying solely on an active session, and notifying when factors change. When a user has lost old factors, switch to an appropriate recovery flow instead of endlessly demanding factors they no longer hold. [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors)

## 7. From signal to action

A policy can use the new device signal to:

- Request additional independent evidence that the user is still able to provide.
- Switch from a method whose channel is suspect to another permitted recovery method.
- Temporarily hold a sensitive operation while review completes.
- Limit privileges of the recovery state before verification finishes.
- Send notifications through established channels per policy.
- Increase abuse monitoring for the transaction, request source, or behavior cluster.

These actions must have clear reasons and scope. Do not lock the entire account just because an outsider sends requests from a new environment; doing so can create a denial-of-service vector.

Waiting periods are not identity evidence either. Waiting long enough does not turn an unknown-origin cookie into valid evidence. If a waiting period is used, the system still needs verification conditions and a way to handle users reporting that the request was not theirs.

**New device is an input for selecting the level of scrutiny; recovery evidence is what must be verified before restoring access.**

## 8. An implementable evaluation flow

```mermaid
flowchart TD
    A[Receive recovery request] --> B[Collect environment indicators]
    B --> C[Compare against account verified history]
    C --> D[Classify novelty and confidence]
    D --> E[Combine operation, security history, and abuse]
    E --> F[Select permitted recovery methods]
    F --> G[Verify evidence]
    G --> H[Re-evaluate before completion]
    H --> I{Eligible?}
    I -->|Yes| J[Complete and update appropriate state]
    I -->|Not yet| K[Add evidence or switch branch]
```

The flow has two critical evaluation points:

**At the start:** determine the methods and limits appropriate for currently available information.

**Before completion:** confirm that evidence is still valid, account state has not changed in a way that invalidates the prior decision, and no new significant events occurred.

Binding a recovery transaction to the initiating environment can help detect anomalous handoffs. However, a user may legitimately open an email on a different machine. If cross-device handoff is supported, design an explicit handoff step with appropriate evidence checks; neither rely on exact fingerprint matching nor automatically drop all bindings.

Tokens must still be validated for the right account, purpose, expiry, and usage state. Concurrent use of a token by two requests must be guarded at the state-update step; device signal scoring cannot replace that mechanism.

## 9. Pseudocode for classifying an environment

The following pseudocode illustrates keeping different kinds of conclusions separate. It is not complete code for granting recovery authority:

```text
function assessEnvironment(request, accountReference):
    observation = collectBoundedEnvironmentData(request)

    if observation.collectionFailed:
        return Assessment(
            state = UNKNOWN,
            reason = OBSERVATION_UNAVAILABLE
        )

    marker = validateRecognitionMarker(observation.marker)

    if marker.present and not marker.valid:
        return Assessment(
            state = CONFLICTING,
            reason = INVALID_MARKER
        )

    history = loadVerifiedEnvironmentHistory(accountReference)

    if not history.available:
        return Assessment(
            state = UNKNOWN,
            reason = HISTORY_UNAVAILABLE
        )

    match = matchEnvironment(marker, observation, history)

    if match.revoked:
        return Assessment(
            state = REVOKED,
            reason = RECOGNITION_REVOKED
        )

    if not match.hasVerifiedAssociation:
        return Assessment(
            state = FIRST_SEEN,
            reason = NO_VERIFIED_ACCOUNT_ASSOCIATION
        )

    if match.verificationTooOld:
        return Assessment(
            state = KNOWN_STALE,
            reason = VERIFICATION_AGED
        )

    return Assessment(
        state = KNOWN_RECENT,
        reason = VERIFIED_ASSOCIATION_FOUND,
        assuranceContext = match.verificationContext
    )
```

A `KNOWN_RECENT` result still only describes recognition history. Another step must verify the session or recovery evidence and decide what authority to grant.

`accountReference` must be resolved and checked by the server. Do not allow the client to send an arbitrary `deviceId` and use it to look up another account's security data.

If the system only has probabilistic data, the matcher should also return confidence and source; weak similarity should not be converted into a verified association.

## 10. Three easily confused examples

### 10.1. Real user who just lost their phone

Lan loses the phone holding her MFA. She uses a new laptop and provides a previously issued recovery code.

The system records `FIRST_SEEN` but does not reject solely on this state. It verifies the code, corresponding evidence requirements, and relevant security history. If eligible, the flow can proceed per recovery policy.

The point to preserve is: a new laptop does not invalidate the code; a valid code does not automatically permit operations outside the verified scope.

### 10.2. Attacker holding a familiar cookie

An attacker copies a recognition cookie from the victim's browser and uses it when requesting MFA removal.

If that cookie is only for risk evaluation, a match does not permit skipping verification. Even when a session exists, sensitive operations must still meet their own requirements and account for possible session hijacking.

This is why "not a new device" does not equal "no fraud".

### 10.3. Attacker polluting history

An unfamiliar environment sends recovery requests every day without completing verification. After a week, the system sees `firstObservedAt` is old.

If policy relies on observation age to grant a familiar state, the attacker has lowered suspicion without proving account ownership. History must keep observations separate from verifications; these requests still belong to an environment with no verified association.

## 11. Logging and privacy

An internal assessment record might look like this:

```json
{
  "environmentState": "FIRST_SEEN",
  "reasonCodes": [
    "NO_VERIFIED_ACCOUNT_ASSOCIATION"
  ],
  "observationQuality": "LIMITED",
  "knownSessionPresent": false,
  "requestedOperation": "REPLACE_MFA",
  "policyVersion": "new-device-example-v1",
  "nextAction": "REQUIRE_RECOVERY_EVIDENCE"
}
```

It is unnecessary to log every fingerprint attribute to explain every decision. Store the needed feature group, reason codes, data quality, and policy version.

Do not write recovery tokens, session secrets, or raw cookies into logs. If events need to be correlated via a derived identifier, choose a mechanism suited to the data type and threat model; hashing a low-entropy value does not by itself prevent guessing or tracking.

NIST treats device, browser, and network characteristics as data usable in session monitoring, while requiring evaluation of privacy impacts from collecting and storing history. [NIST SP 800-63B-4, section 5.3](https://pages.nist.gov/800-63-4/sp800-63b.html#session-monitoring)

For the design in this article, limit data to account-protection purposes with clear retention periods and access controls. Do not use recovery environment recognition as an excuse to expand user tracking into unrelated contexts.

## 12. Interfaces for users and support staff

Before verification, public notices should not disclose:

- How many known devices the account has.
- What kind of device was used most recently.
- Whether any session is currently active.
- Which recovery method was recently changed.
- Which specific signal helped a request pass checks.

A message might say: "To continue, complete the provided recovery method." Specific instructions should appear only at the appropriate stage and avoid leaking account details to unverified parties.

Support staff may need internal reason codes, but must not bypass procedures just because a caller accurately describes a computer name, phone model, or browser. That information can be known without owning the account.

After verification, the system can let users view and revoke recorded environments or sessions within supported scope. The UI should distinguish "recognized browsers" from "registered authentication methods" so users understand what revoking an item will affect.

## 13. Common design mistakes

| Mistake | Resulting risk | Better approach |
| --- | --- | --- |
| Blocking recovery when no cookie is present | Users who lost their device cannot recover | Provide a recovery branch independent of old devices |
| Auto-removing MFA when cookie matches | Exposed cookie becomes a takeover path | Keep evidence requirements for sensitive operations |
| Accepting `isTrustedDevice=true` from client | Client decides its own trust level | Classify server-side from inspected sources |
| Every request adds device to trusted list | History can be poisoned | Separate observation from verification |
| Requiring exact fingerprint match | Software updates or privacy tools cause errors | Allow missing-data states and fallback branches |
| Treating same IP as same device | Confuses users on shared networks | Keep IP as a separate network signal |
| Defaulting to familiar device when history store fails | Data loss lowers scrutiny | Use `UNKNOWN` and explicit degradation policy |
| Revoked device still reduces risk | Revocation has no practical effect | Check revocation before applying favorable signals |
| Completing recovery lifts all device restrictions | New privileges exceed what was verified | Decide privilege grants and authenticator enrollment separately |

## 14. Design principles

A good new device signal must express what the system knows and does not know about the requesting environment. Novelty is always relative to an account, a verified history, and a meaningful time span.

In recovery, expect that legitimate users may be in a completely new environment. Use the signal to select the appropriate level of scrutiny, protect history from poisoning, and keep restoring access dependent on verified evidence.
