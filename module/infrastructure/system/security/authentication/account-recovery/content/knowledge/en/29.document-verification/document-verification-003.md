# Document liveness checks

## 1. Why does a recovery flow need to check that a document is present?

When losing a password, MFA, passkey, or authentication device, a user may be routed to a recovery flow involving document verification. However, a clearly readable document image is not enough to prove the requester is holding that document. The image could come from a data breach, an old support case, or a copy the legitimate owner previously sent elsewhere.

**Document liveness checks**, also called **document presence checks**, are a group of checks aimed at increasing confidence that a physical document is being presented during the current capture event. "Liveness" here refers to the presence and integrity of the presentation process; a document is not a biological object.

For example, a service with an existing user identity record handles an MFA replacement request. The requester enters the matching full name and submits an ID card photo matching the record. If the system only runs OCR and allows enrolling a new MFA factor, anyone holding that image could take over the account. Presence checks add evidence that the document was presented in this session, yet other verification steps remain necessary before allowing authentication factor changes.

Within the scope of validating physical documents via optical capture and inspection, NIST SP 800-63A-4 requires live capture combined with active or passive presence checks. This requirement does not mean a camera photo alone proves a document is genuine. [Source: NIST, Requirements for the Validation of Physical Evidence](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#requirements-for-the-validation-of-physical-evidence).

This lesson focuses on how to use this evidence layer in account recovery. The policy choices and illustrative data structures below are design recommendations, not a mandatory NIST protocol or threshold.

## 2. Four questions requiring separate answers

Do not collapse all outcomes into a single flag like `verified = true`. Each evidence layer answers a different question.

| Check layer | Primary question | What cannot be concluded from this layer alone |
| --- | --- | --- |
| Document presence | Is there evidence a physical document was presented in this capture session? | Whether the document was issued by a valid authority or whether the holder owns it |
| Authenticity and validity | Do the features, data, and status of the document satisfy the chosen validation method? | Whether the requester is the person named on the document |
| Person-to-document binding | Is the participant the holder of the identity shown on the document? | Whether that identity has recovery rights to the specific account |
| Identity-to-account binding | Does the current evidence connect to a trusted record already bound to the account? | Whether all conditions for replacing MFA or passkeys are satisfied |

A genuine stolen document can pass presence and authenticity checks. That does not make the person holding it the account owner.

Similarly, if an account originally had only an email address and never established a trusted link to a legal identity, presenting a document for the first time does not create account ownership. Matching names, similar email addresses, or claims in a support ticket do not bridge this binding gap.

Selfie liveness and document liveness must also be distinguished. Selfie liveness evaluates evidence about the person appearing before the sensor; document liveness evaluates the presented document. One layer does not implicitly substitute for the other.

## 3. Threats that presence checks must counter

Design thinking should start from what an adversary can inject into the capture path.

| Scenario | Observable evidence that can mislead | Risk mitigation direction |
| --- | --- | --- |
| Displaying a document image on another screen and filming it | Valid rectangle and OCR information | Analyze screen artifacts, frame sequences, and appropriate optical characteristics |
| Printing a document image on paper | Real physical object in front of the camera | Inspect material features, security effects, and document-specific authenticity |
| Replaying video from a prior session | Natural-looking document tilt motion | Fresh challenges, short timeouts, and binding evidence to the current session |
| Injecting images or video into the capture stream | Data reaches the right endpoint without coming from the expected camera process | Protect the capture channel, verify server-side results, and control media injection risk |
| Holding someone else's genuine document | Document is present and may be genuine | Verify person against document and bind to the account |
| Using a passing result from case A for case B | Provider outcome is genuine | Enforce binding checks across case, attempt, transaction, and purpose |

Cues such as light reflection or motion are not absolute proof. A printout can move too; a screen also changes perspective when tilted. Continuous video can still be replayed or generated synthetically.

NIST also distinguishes media injection controls from live capture and presentation attack detection: these mechanisms complement each other, yet do not handle every case of media substitution. [Source: NIST, Injection Protection and Modified Media](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#injection-protection-and-modified-media).

## 4. Passive checks and active checks

### 4.1. Passive checks

In passive checks, the system analyzes captured data without necessarily requiring the user to complete a dedicated sequence of movements. Signals may relate to image structure, screen-recapture artifacts, photocopy indicators, geometry, or observable security properties.

Regula's documentation lists check categories such as electronic device screens, black-and-white copies, holograms, optically variable ink, and geometry. These are examples of a product's capabilities; actual capability depends on document type, input, configuration, and deployed technology. [Source: Regula, Liveness Checks](https://docs.regulaforensics.com/develop/doc-reader-sdk/web-service/development/usage/authenticity/#liveness-checks).

The advantage of a passive approach is less user friction. Its limitation is that under-lit, overly blurry input or input failing to reveal observable features may not yield enough evidence. "No forgery signals detected" does not mean "sufficient presence evidence obtained."

### 4.2. Active checks

In active checks, the system asks for an action suited to the document type and capture method, such as tilting the document in a prompted direction to observe optical changes.

An illustrative challenge might ask to:

1. Place the front side inside the guide frame.
2. Keep it clear enough to recognize the document type.
3. Tilt according to the prompt generated for the current attempt.
4. Complete capture within the allotted time window.

Do not apply the same movement to every document. A document lacking corresponding optical security features cannot be failed simply for missing an effect present on another type. Warped cards, scratched lamination, and low-quality cameras can also impair observation.

Randomness and expiration of challenges reduce the replayability of old recordings. However, a challenge only has meaning when the evaluator verifies the data actually satisfied that attempt's challenge. Sending a nonce alongside a video file does not prove the video content was recorded after the nonce.

### 4.3. Choosing a combined approach

Low-friction capture can be used where appropriate, escalating to additional requirements when evidence is insufficient. Escalation must follow clear policy.

Do not allow unlimited retries until a detector happens to pass. Nor should camera failures be resolved by automatically dropping presence checks. A support path or alternative method with commensurate evidence strength is needed.

## 5. Binding evidence to the exact recovery session

Even a system with good image capture can fail if it accepts a valid result for the wrong session. The server side should maintain explicit relationships:

```text
recovery_case_id
    └── document_attempt_id
          ├── capture_session_id
          ├── provider_transaction_id
          ├── challenge_id
          ├── issued_at / expires_at
          ├── capture_binding_reference
          └── purpose = ACCOUNT_RECOVERY_DOCUMENT_PRESENCE
```

These field names are merely an illustrative model. A provider may manage challenges and capture via its own mechanisms. What matters is that the server has reliable evidence of the relationships among identifiers, rather than receiving those entire relationships back from the browser.

Bindings must be established when creating the capture attempt:

- **Right case:** the capture attempt belongs to a server-determined case and target principal.
- **Right attempt:** the outcome belongs to the currently active attempt; a superseded attempt must not be revived.
- **Right capture event:** the evaluation outcome points to the corresponding session's data and challenge via a trusted integration mechanism.
- **Right validity window:** the session has a server-managed expiration; expired data must not be accepted as fresh evidence.
- **Right purpose:** a result from onboarding or another support ticket does not automatically convert into recovery evidence.
- **Right usage count:** results may be redelivered due to technical retries, but applying them to transition state must be idempotent and never grant duplicate permissions.

Do not use an IP address as the sole binding key. Users can switch networks mid-flow; multiple people can also share one IP. IP is a secondary risk signal, not a reliable identifier of a person or session.

If desktop-to-mobile handoff is needed, the server can issue a short-lived handoff capability bound to the exact case and capture scope. Do not place document data, account secrets, or full login permissions inside QR codes. The handoff flow must prevent a user from inadvertently completing a request initiated by someone else.

## 6. Reference processing flow

```mermaid
sequenceDiagram
    participant U as Requester
    participant R as Recovery Server
    participant V as Capture & Evaluation Service
    participant P as Recovery Decision Engine

    U->>R: Request document verification for case
    R->>R: Check eligibility, rate limits, and case state
    R->>V: Create transaction bound to attempt
    V-->>R: Capture session reference
    R-->>U: Scoped capture capability and instructions
    U->>V: Present document in session
    V-->>R: Result notification
    R->>R: Authenticate source, verify binding, prevent replay
    R->>V: Fetch authoritative result if required by protocol
    V-->>R: Evaluation result
    R->>R: Record result for exact attempt
    R->>P: Presence evidence accepted
    P-->>R: Next step per overall policy
    R-->>U: Continue, recapture, or route to support
```

The browser only presents the capture experience and user-facing status. A message such as `documentLivenessPassed: true` sent by JavaScript is not a trusted outcome.

Depending on the provider's protocol, the server may verify webhook signatures, authenticate notifications via supported mechanisms, or treat notifications as triggers to actively fetch results over an authenticated server-to-server channel. Do not assume every provider uses the same signature format.

A valid webhook must still be checked against the created transaction. A signature proves origin and integrity under the protocol, not that the outcome belongs to the case the caller is trying to update.

A late notification arriving after a case is cancelled or superseded must not continue unlocking recovery. The server must read current state when applying the result, not merely trust state from session creation time.

## 7. Representing results without losing uncertainty

An operable model should keep presence outcome, input quality, and technical status separate.

| Presence status | Meaning in illustrative model | Applicable action |
| --- | --- | --- |
| `PASS` | Met presence criteria of the active method | Forward evidence to decision engine; do not grant login yet |
| `FAIL` | Failed criteria, potentially with tampering signals | Block automatic continuation from this attempt and handle per risk level |
| `INCONCLUSIVE` | Data processed, but insufficient to conclude | Allow bounded recapture or switch to another method |
| `NOT_SUPPORTED` | Method cannot evaluate this input | Route to an approved alternative method |
| `TECHNICAL_ERROR` | No usable outcome due to technical failure | Recover service or route to support; never treat as pass |

These are application-normalized statuses, not a claim that provider APIs use the same names. Mapping rules are required per integration version; unknown values must be handled safely.

A minimal result record might look like:

```json
{
  "caseId": "rc_example",
  "attemptId": "da_example",
  "providerTransactionId": "pt_example",
  "presence": "INCONCLUSIVE",
  "quality": "INSUFFICIENT_LIGHT",
  "captureBinding": "VERIFIED",
  "policyVersion": "document-presence-policy-v3",
  "nextAction": "RECAPTURE"
}
```

`captureBinding: VERIFIED` means the technical binding of the attempt was verified per the integration mechanism. It does not turn an `INCONCLUSIVE` outcome into `PASS`.

There is no "universal score threshold for all systems." If a product returns a numeric score, understand the scale direction, individual check meanings, handling of unexecuted checks, and applicability conditions. Do not compare two products' scores directly as if they were identical probabilities.

## 8. Server-side decision example

The Java snippet below is **pseudocode using Java syntax** to illustrate check ordering. It does not implement a document detector and does not depict a real provider API.

The `result` input must be produced by a trusted integration layer after server-side result verification. Never deserialize browser-supplied data directly into a "verified" object.

```java
enum Presence {
    PASS, FAIL, INCONCLUSIVE, NOT_SUPPORTED, TECHNICAL_ERROR
}

enum NextAction {
    CONTINUE_IDENTITY_VERIFICATION,
    RECAPTURE,
    ALTERNATIVE_REVIEW,
    HOLD_FOR_RISK_REVIEW,
    RETRY_SERVICE,
    IGNORE_STALE_RESULT,
    REJECT_UNBOUND_RESULT
}

// Pseudocode: repository and policy are application-specific.
NextAction acceptDocumentResult(
        String caseId,
        TrustedDocumentResult result,
        Instant now) {

    // Transaction + row lock, or equivalent compare-and-set.
    return repository.inTransactionWithCaseLock(caseId, recoveryCase -> {
        var attempt = repository.currentDocumentAttempt(caseId);

        if (attempt == null
                || !attempt.id().equals(result.attemptId())
                || !attempt.providerTransactionId()
                    .equals(result.providerTransactionId())
                || !result.captureBindingVerified()
                || !result.matchesExpectedPurpose()) {
            return NextAction.REJECT_UNBOUND_RESULT;
        }

        // Retry of an already applied result returns the stored outcome.
        if (attempt.hasAppliedResult()) {
            if (!attempt.sameAuthenticatedResult(result)) {
                return NextAction.HOLD_FOR_RISK_REVIEW;
            }
            return attempt.storedNextAction();
        }

        if (!recoveryCase.awaitingDocumentEvidence()
                || attempt.superseded()
                || !now.isBefore(attempt.expiresAt())) {
            return NextAction.IGNORE_STALE_RESULT;
        }

        NextAction next = switch (result.presence()) {
            case PASS ->
                NextAction.CONTINUE_IDENTITY_VERIFICATION;
            case FAIL ->
                NextAction.HOLD_FOR_RISK_REVIEW;
            case INCONCLUSIVE ->
                policy.mayRecapture(recoveryCase)
                    ? NextAction.RECAPTURE
                    : NextAction.ALTERNATIVE_REVIEW;
            case NOT_SUPPORTED ->
                NextAction.ALTERNATIVE_REVIEW;
            case TECHNICAL_ERROR ->
                NextAction.RETRY_SERVICE;
        };

        repository.storeResultAndNextAction(attempt, result, next);
        repository.recordBoundedAuditEvent(caseId, attempt.id(), next);
        return next;
    });
}
```

Three details from the example must be preserved when translating into a concrete implementation:

1. **Results are authenticated before entering the decision function.** Naming a type `TrustedDocumentResult` does not create trust on its own; the integration layer must enforce it.
2. **State transitions are protected against races.** Row locking or conditional updates prevent two concurrent callbacks from applying the same evidence twice.
3. **A passing result only allows advancing to the next verification step.** The function does not issue access tokens, remove MFA, or enroll new passkeys.

In a multi-service architecture, decision records and stage-transition events require reliable publication, such as a transactional outbox. Event consumers must also check case state and prevent duplicate processing. Writing to a database and publishing events separately can leave a state updated without downstream steps receiving notice.

If recapture is required, create a new attempt and mark the old attempt closed or superseded. Do not silently mutate an old attempt's binding to hold a different video.

## 9. From document presence to recovery authorization

The recovery decision engine must combine presence evidence with independent conditions. One design-level expression is:

```text
Eligible for next recovery step
    = appropriate presence evidence
    + document authentication per selected method
    + person-to-identity verification
    + trusted binding to the account
    + satisfied risk and policy conditions
```

The plus sign indicates conditions that must be evaluated together, not additive scoring where a strong signal arbitrarily compensates for a missing mandatory condition.

Once all conditions are met, the system should still distinguish **recovery completion** permissions from **normal account usage** permissions. A recovery grant may only allow a specific operation such as resetting authentication factors within a short window, bound to the case and consumed once.

Decisions such as cooling-off periods, notifications via established channels, handling active sessions, and restricting sensitive actions belong to the overall recovery policy. Document liveness does not decide those on its own. For example, a session suspected of takeover should not retain full privileges simply because the requester just completed document capture.

If the server has no way to bind the verified identity to the account, that gap must be handled through an appropriate workflow. Requesting more videos of the same document will not fix a missing account binding.

## 10. Rate limits, support, and data protection

### 10.1. Prevent continuous probing while letting users fix errors

Limits can be applied per case, target account, device, and request source; each dimension plays a distinct role. IP limiting alone is insufficient, whereas locking the account after multiple attempts can be abused to disrupt legitimate users.

Distinguish failed attempts with actual results from technical network retries. A retried webhook must not count as the user presenting another document. Service errors should not automatically be recorded as tampering attempts.

User guidance can say "fit the entire document inside the frame" or "move to a well-lit area." Avoid exposing internal thresholds and fraud-detection details that could be used to optimize adversarial inputs.

### 10.2. Provide paths for inconclusive cases

Someone may lack a supported document, lack an adequate camera, or struggle with prompted movements. An `INCONCLUSIVE` outcome reflects evidence quality, not a conclusion of fraud.

Support paths may use another approved form of evidence, an agent-assisted session, or an in-person process depending on the service. Each alternative path must clearly define required evidence and decision authority. Support agents should not waive all verification requirements simply because a caller supplies a name, date of birth, and document photo.

### 10.3. Minimal collection and restricted access

Document videos can contain more data than needed for the decision. Design should define processing purposes, user notices, data viewing permissions, and service-appropriate retention periods before enabling capture.

Store outcomes, policy versions, and cross-reference identifiers needed for investigations. Retain raw images or videos only when a defined need exists; assign separate retention limits for raw media rather than keeping them for the lifetime of the account by default.

Implementation measures can include:

- Encrypting data at rest and in transit per service architecture.
- Separating routine support case access from sensitive evidence viewing rights.
- Logging evidence access and protecting download links.
- Excluding full OCR data, document images, and capture tokens from application logs, URLs, analytics, and error messages.
- Managing lifecycles of copies held by providers, object stores, and backup/recovery systems.

If facial photos or biometric data are also used, govern them under corresponding policies. Do not treat user consent to submit a document as blanket permission to use data for unrelated purposes.

## 11. Interpreting real-world scenarios

**Screen-captured photo with very high OCR accuracy:** clear text only indicates legibility. If presence checks fail or are inconclusive, that attempt is ineligible to proceed down an automated branch requiring presence evidence.

**Genuine document, but presenter does not match:** presence checks may pass. The workflow must still handle failure at the person-to-document verification step; never use a high presence score to overlook a mismatch.

**Passing result arrives after a new attempt is created:** the server identifies it as belonging to a superseded attempt and does not apply it to the current attempt. The user gains no additional privileges from an invalidated attempt.

**Temporary provider outage:** the case stays in an incomplete-evidence state or routes to an appropriate support path. Never issue MFA-replacement rights just to make the flow appear successful.

**Document present, valid person, account lacks identity relationship:** the system lacks evidence connecting the identity to the account. The issue lies in account recovery eligibility, not in filming the document again.

The value of document liveness lies in adding a clearly scoped piece of evidence that is properly captured and bound. Account recovery privileges are granted only when the entire chain of required evidence and policies is satisfied.