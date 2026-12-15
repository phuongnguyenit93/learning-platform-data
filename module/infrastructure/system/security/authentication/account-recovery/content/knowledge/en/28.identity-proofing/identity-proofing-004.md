# Identity proofing provider

## 1. What does a provider help verify in a recovery flow?

In the **Identity Proofing** chapter of the account recovery module, an identity proofing provider is an entity or service that performs part or all of an identity proofing process. Systems may use this service when users lose their password, MFA, passkey, or authentication device and require a recovery branch based on a previously established identity.

A provider may check documents, cross-reference attributes against data sources, compare faces, or assist human reviewers. However, a provider returning “verified” does not automatically answer the most important question:

> Is the person just verified the owner of the account requesting recovery?

For example, Lan previously opened an account with a verified identity profile. When Lan loses all devices, a repeated proofing check can provide evidence to match against the old record. Conversely, if an account was created only with an alias and lacks trustworthy linkage to a real-world identity, someone presenting their own genuine document does not prove they own that account.

The goal of integration is producing **evidence with clear provenance, scope, and usage conditions**, so the application's recovery policy decides subsequent permissions. A provider must not become a button that unlocks arbitrary accounts.

After this lesson, readers can define provider scope, establish selection criteria, design asynchronous integrations, protect sensitive data, and use verification results to grant scoped recovery permissions.

## 2. Understanding the exact scope of a proofing service

NIST SP 800-63A-4 describes three steps: resolution to distinguish an identity within a relevant population; validation to verify authenticity, accuracy, and validity of evidence; and verification to confirm the presenter is the person bound to that evidence. See [NIST: Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/).

A service performing only one step is not necessarily a complete proofing process.

| Capability | What it can provide | What it does not prove on its own |
| --- | --- | --- |
| Document OCR | Extract text, dates, identification numbers | Document is genuine or presenter is document holder |
| Document checks | Signals on template, security features, or issuing source | Ownership of the application account |
| Attribute matching | Degree of match against a reference source | Requester controls the old authenticator |
| Face matching | Similarity level between photos and reference photo | Identity is linked to the target account |
| Liveness or anti-spoofing | Signals against certain fake photo, video, or injected inputs | Immunity to all deepfakes, injection, or coercion |
| Human reviewer | Decision per assigned case and procedure | Authority to bypass the application's recovery policy |
| Evaluated proofing workflow | Outcome of combined checks under a specific configuration | Automatic satisfaction of authentication, session, and authorization requirements |

When evaluating a provider, know exactly which steps are performed, which evidence is accepted, which reference sources are used, and which cases route to review. An “AI verification” label or a generic score does not sufficiently describe those details.

### 2.1. An identity proofing provider differs from a login IdP

An identity provider used for SSO typically issues authentication assertions about a user over a federation protocol. An identity proofing provider checks identity per an agreed workflow. One vendor may offer both functions, yet the two roles are not identical.

Similarly, IAL describes identity proofing assurance, while AAL belongs to authentication assurance. Do not assign AAL2 or AAL3 to a session solely because the user just completed a document capture flow.

To claim a specific assurance level, the entire workflow, configuration, and relevant evaluation scope must be examined. Do not infer an assurance level from a product tier name.

## 3. Prerequisite: linkage to historical identity

In recovery based on repeated proofing, a trustworthy pre-established anchor is required:

~~~text
Application account
    → established identity record
    → provenance and initial verification method
    → reproofing result
    → match decision between current identity and historical record
~~~

Under NIST SP 800-63B-4, repeated identity proofing for recovery requires confirming the identity is consistent with the established account. For accounts never previously identity-proofed, the reproofing branch is not available as a recovery option. See [NIST: Repeated Identity Proofing](https://pages.nist.gov/800-63-4/sp800-63b/events/#repeated-identity-proofing).

Applications may build their own options based on risk analysis, yet must not treat a new document as proof of account ownership solely because the name on the document resembles a display name.

### 3.1. Weak linkages often mistaken as sufficient

| Matching method | Risk |
| --- | --- |
| Matching display name | Names can be common, self-asserted, or recently edited |
| Matching email just entered during recovery | New channel may be controlled by an attacker |
| Provider accepting accountId from client | Could bind one person's result to another account |
| Matching a document number read aloud by caller | Knowing an attribute does not prove identity or account ownership |
| Selfie resembling avatar | Avatars may be public, outdated, or not photos of the account owner |
| Matching recently changed profile data | Changes made by a session hijacker can corrupt the baseline |

Historical anchors need provenance and traceability. The system should record profile version, establishment timestamp, method used, and related changes.

A changed document number or name change does not mean the user became someone else. The matching workflow needs a way to handle legitimate changes using appropriate evidence. One should neither use fuzzy name matching to auto-grant permissions nor strictly reject every document change.

### 3.2. Matching outcomes need separate status

In this lesson's model, separate two outcomes:

- **Proofing outcome:** what did the provider verify about the person currently executing the flow?
- **Historical identity match:** does that result align with the trusted identity profile of the account needing recovery?

Historical identity match can be MATCH, MISMATCH, or INCONCLUSIVE. Missing data must not default to MATCH. A matching name and date of birth alone should also not become a unique account-joining key.

If sensitive attributes must be used for matching, perform it within a restricted-access service. Record references or properly protected matching values can be stored instead of copying document data across every service. Do not treat a hash of a document number with a small guessable space as anonymized data.

## 4. Selecting a provider with verifiable proofing requirements

Do not start with the question “which provider has the highest accuracy score”. First, define the user population, evidence to collect, and recovery decisions the system wants to support.

| Criteria group | Questions to clarify |
| --- | --- |
| Document and geographic coverage | Which document types, languages, and issuing sources are supported? Are there version or image-quality limits? |
| Verification methods | OCR only, document photo inspection, chip reading, source cross-check, or which combination? |
| Anti-fraud | Is there evaluation evidence against forged docs, replay, fake videos, and injected inputs? |
| Process assurance | Which workflow and configuration were evaluated, under which version and scope? |
| Explainability | Are per-check results, reason codes, and configuration versions provided? |
| Review | When is human review required, who sees data, and what is expected turnaround time? |
| Accessibility and UX | Can users complete it on common devices, weak networks, or with varying accessibility needs? |
| Integration | Are there server APIs, authenticated webhooks, status polling, and idempotency support? |
| Data | What is collected, where is it processed, how long is it retained, who is it shared with, and how is it deleted? |
| Operations | Are there rate limits, incident notices, API changelogs, and adequate support processes? |
| Cost | Charged per session, attempt, result, or review? How are retries after technical errors billed? |
| Portability | Is enough provenance preserved to switch services without breaking historical identity linkage? |

This is an application evaluation framework, not a certification list. An organizational security certificate does not prove that a proofing configuration in use satisfies the product's recovery requirements.

NIST requires operational documentation describing processes, evidence types, technologies, exception handling, service changes, and data management. These points form a useful basis for requiring provider accountability. See [NIST: Identity Service Documentation and Records](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#identity-service-documentation-and-records).

### 4.1. Reading performance figures in context

The rate at which a face comparison falsely matches two different people differs from the rate at which the entire workflow accepts a fraudulent case. The false rejection rate also differs from the user drop-off rate caused by cameras, unsupported documents, or network errors.

When comparing numbers, know the evaluation dataset, decision threshold, device types, attack methods, timeframe, and test scope. Do not compare two percentages while ignoring those conditions.

In operations, observe false acceptance, false rejection, completion rate, and review outcomes across relevant user groups. Collecting data for evaluation also requires defined purpose, scope, and controlled access.

Thresholds tuned by a provider to optimize conversion may not suit recovery of privileged accounts. Conversely, tightening thresholds without an exception pathway can cause legitimate users to lose access long-term.

## 5. Dividing responsibilities before writing APIs

Outsourcing proofing does not transfer all account recovery responsibility to the provider.

| Component | Responsibility in illustrative model |
| --- | --- |
| Recovery service | Defines transaction, recovery options, scoped permissions, and limits |
| Provider adapter | Calls APIs correctly, authenticates webhooks, normalizes results per contract |
| Identity matching service | Matches against protected historical identity records |
| Recovery policy | Evaluates results, evidence combinations, risk, and granted permissions |
| Authenticator service | Binds new factors when valid permission exists |
| Session service | Revokes and issues sessions per security decisions |
| Support and review team | Handles exceptions per authority and records decision rationale |

A provider must not directly send a “disable MFA” command to the authenticator service. Provider results flow through the application's adapter and policy.

~~~mermaid
flowchart TD
    U["User in scoped recovery session"] --> R["Recovery service"]
    R --> E{"Suitable proofing path available?"}
    E -->|"No"| O["Other recovery path or exception handling"]
    E -->|"Yes"| A["Create attempt and select config on backend"]
    A --> P["Provider collects and verifies"]
    P --> W["Authenticated webhook or status query"]
    W --> N["Normalize result and verify scope"]
    N --> M["Match historical identity"]
    M --> D["Recovery policy"]
    D -->|"Insufficient"| X["Supplement, review, or deny"]
    D -->|"Sufficient"| G["Scoped grant for approved action"]
    G --> B["Bind replacement authenticator"]
    B --> S["Handle sessions and require appropriate auth"]
~~~

The browser redirect back from the provider only helps return the user to the application. Security decisions rely on server-verified data, not a `success=true` parameter in the URL.

## 6. Data model: store results and provenance separately

In this lesson, a **proofing attempt** is a single proofing execution belonging to a recovery transaction. It differs from a photo recapture and differs from the browser recovery session.

Example backend attempt record:

~~~json
{
  "attemptId": "proof-72",
  "tenantId": "tenant-a",
  "accountId": "account-42",
  "recoveryCaseId": "rec-18",
  "generation": 1,
  "purpose": "ACCOUNT_RECOVERY_REPROOFING",
  "providerId": "provider-a",
  "providerAccountScope": "project-prod-1",
  "environment": "PRODUCTION",
  "providerSessionId": "external-session-91",
  "expectedIdentityRecordRef": "identity-record-12",
  "expectedIdentityRecordVersion": 3,
  "requiredProfile": "recovery-document-check-v2",
  "configurationFingerprint": "config-ref-204",
  "accountSecurityVersion": 17,
  "state": "AWAITING_RESULT",
  "createdAt": "2026-11-23T02:00:00Z",
  "expiresAt": "2026-11-23T02:30:00Z"
}
~~~

Field names and values are a hypothetical model, not a specific provider's API. If documents are collected directly by the provider, the attempt record does not need to store document photos or videos.

`providerSessionId` alone is insufficient to define trust scope. Provider, provider-side account or project, and test vs. production environment must be known. An ID may not be unique across all external systems.

`requiredProfile` describes checks required by the application. `configurationFingerprint` references the actual configuration used. Configuration must be chosen by the backend; the client must not disable necessary checks and still request recovery rights.

### 6.1. Normalized results must not lose critical information

~~~json
{
  "attemptId": "proof-72",
  "providerSessionId": "external-session-91",
  "providerReportId": "report-305",
  "providerStatus": "provider-specific-completed",
  "normalizedOutcome": "PASSED",
  "checks": {
    "documentValidation": "PASSED",
    "holderVerification": "PASSED",
    "requiredFraudControls": "PASSED"
  },
  "observedAt": "2026-11-23T02:08:00Z",
  "providerCompletedAt": "2026-11-23T02:07:45Z",
  "historicalIdentityMatch": "NOT_EVALUATED",
  "recoveryDecision": "NOT_EVALUATED"
}
~~~

This is an example under a selected profile; other proofing branches may require different check combinations. Do not assume all users must use the same document type or biometrics.

Each check should distinguish PASSED, FAILED, NOT_RUN, and INCONCLUSIVE when the provider supplies that granularity. A missing result for a mandatory check must not automatically become PASSED.

The following states should not be collapsed into a single `verified` boolean:

- Processing.
- User needs to re-provide input.
- Review required.
- Failed a check.
- Technical error.
- Canceled or expired.
- Completed configured checks.

A practical example of the difference between session and report appears in [Stripe: Verification Sessions API](https://docs.stripe.com/identity/verification-sessions). The documentation describes a `verified` state when checks complete successfully and `requires_input` when input handling is needed after a failed check. These states still need interpretation by the adapter according to the application's configuration.

Do not treat a score of 0.9 from provider A as equivalent to 0.9 from provider B. The adapter must preserve result semantics, API version, and active mapping version.

## 7. Creating provider sessions safely and recovering from failures

A sound session-creation flow can proceed as follows:

1. The recovery service verifies scoped transaction access, allowed proofing options, and issuance quotas.
2. The backend selects the provider, environment, profile, and reference identity record.
3. The backend persists the attempt in `CREATING` state with a stable idempotency key for this creation.
4. A dispatcher calls the provider API outside any database transaction holding locks.
5. Upon receiving the response, the backend saves `providerSessionId` and required references to the exact attempt.
6. Only the caller authorized to access the attempt receives the short-lived URL or client token to begin collection.
7. Upon returning to the application, the client queries status from the backend.

Idempotency keys should bind to the attempt or transaction and generation, avoiding document numbers or personal data. Retries after network errors reuse the key of the same creation operation. If a new attempt is needed per policy, that is a separate decision with a new generation.

### 7.1. Provider created the session but the application timed out

An HTTP timeout does not prove the provider failed to create the object. Immediately creating again with a new key can spawn multiple sessions, lose attempt history, and increase costs.

Use provider-supported idempotency or lookup mechanisms to reconcile. Attempts with unknown creation outcomes should hold a state reflecting uncertainty rather than being recorded as “failed identity”.

If a webhook arrives before the `providerSessionId` mapping finishes persisting, accept it into an authenticated inbox and perform bounded reconciliation. Do not permanently drop it just because the mapping was not found initially; nor should you use client-supplied metadata to attach it to an arbitrary account.

### 7.2. URLs and client tokens are sensitive data

A proofing start URL or client token can grant access to a session containing personal data. Deliver them only to the right recovery session, over a protected channel, and within needed scope.

Never place provider API secrets in the frontend. Do not put client tokens into logs, behavioral analytics tools, or support notices. Processing pages should avoid unnecessary third-party scripts that could capture URLs or sensitive contents.

Return URLs must be configured or checked against an allowlist. They must not become an open redirect or a token leak vector when returning the user to the application.

## 8. Webhooks need authentication, deduplication, and state reconciliation

Webhooks are inputs from an external system. Both the **sender** and the **meaning and scope of the result** must be verified.

### 8.1. Authenticating messages

Specific steps depend on the provider's protocol:

1. Limit request size and select the known endpoint configuration.
2. Verify signature or authentication mechanism per SDK, documentation, and environment-specific keys.
3. If the protocol signs raw body bytes, verify against the exact received bytes before the framework alters representation.
4. Check timestamps or replay protection per protocol-supported mechanisms.
5. Only after authentication should `eventId`, provider object references, and business fields be trusted.
6. Durably store in an inbox with a deduplication key before acknowledging receipt.

A valid signature does not prevent the same event from being processed multiple times. OWASP distinguishes source authentication from replay protection and idempotent handling. See [OWASP: Webhook Security](https://cheatsheetseries.owasp.org/cheatsheets/Webhook_Security_Cheat_Sheet.html).

If the inbox fails to persist, do not return success and drop the event. Error reporting and retry behavior must align with the provider's contract.

### 8.2. Deduplicate at the right scope

A deduplication key can include:

~~~text
(providerId, providerAccountScope, environment, eventId)
~~~

Beyond event deduplication, recording evidence must be idempotent per attempt and report or related result. Two different `eventId` values reflecting the same report must not create two independent grants.

Recording a “processed” entry must accompany updating internal state in the same transaction or within a safely retryable inbox design. Marking processed first and failing during evidence persistence can lose results.

### 8.3. Do not infer current state from delivery order

A PROCESSING event can arrive after a completion event. A retry of an old report can arrive after a new attempt. Do not update using a “last received event always wins” rule.

Depending on provider capabilities, the adapter can use object version, report version, or re-fetch the canonical object via a configured API. If no reliable version exists, serialize reconciliation per attempt so two out-of-order fetches cannot overwrite each other.

The [Stripe: Webhooks](https://docs.stripe.com/webhooks) documentation highlights using raw bodies for signature checks, potential out-of-order event delivery, and handling duplicate events. This is an example for one specific protocol; other providers may have different mechanisms and guarantees.

When re-fetching, use the provider reference stored in the backend's mapping. Never call arbitrary URLs inside a webhook or client request. Endpoints, projects, and credentials must come from controlled configuration.

### 8.4. Results arriving after the transaction closed

A provider may complete after the user cancels recovery, the transaction expires, or a new attempt replaces an old one. Results can be saved for reconciliation and data management, but must not create recovery permissions from that outcome.

Similarly, a validly signed webhook from a test environment must not affect production accounts. Source authenticity does not override environment, project, and account bindings.

## 9. Converting proofing outcomes into recovery conditions

This lesson uses the following decision model:

~~~text
Eligible to use proofing outcome =
    source and environment accepted
    AND right attempt, account, tenant, and transaction
    AND right profile and mandatory checks
    AND result still permitted for use
    AND identity matches trusted historical record
    AND policy and risk state permit
~~~

Provider verification succeeding is just one component. If the profile requires holder verification but the result only has successful OCR, the condition is not yet met.

The Java pseudocode below illustrates keeping conditions distinct. Data types and methods represent a hypothetical application contract, not a complete integration suite.

~~~java
public RecoveryEvaluation evaluate(
        RecoveryCase recovery,
        ProofingAttempt attempt,
        TrustedProviderObservation observation,
        HistoricalIdentityMatch identityMatch,
        Instant now) {

    if (!attempt.belongsTo(recovery)
            || !attempt.matchesProviderScope(observation)
            || !attempt.isCurrentFor(recovery)) {
        return RecoveryEvaluation.rejectResult("INVALID_BINDING");
    }

    if (!recovery.isOpenAt(now)
            || !attempt.acceptsResultAt(now)) {
        return RecoveryEvaluation.rejectResult("CLOSED_OR_EXPIRED");
    }

    if (!providerPolicy.accepts(
            attempt.providerId(),
            attempt.requiredProfile(),
            observation.configuration())) {
        return RecoveryEvaluation.review("PROFILE_NOT_ACCEPTED");
    }

    if (observation.outcome() == ProofingOutcome.PROCESSING) {
        return RecoveryEvaluation.pending();
    }

    if (observation.outcome() == ProofingOutcome.TECHNICAL_ERROR) {
        return RecoveryEvaluation.retryAccordingToPolicy();
    }

    if (observation.outcome() != ProofingOutcome.PASSED
            || !requiredChecks.allPassed(attempt, observation)) {
        return RecoveryEvaluation.review("PROOFING_NOT_SUFFICIENT");
    }

    if (!identityMatch.isMatchFor(
            attempt.id(),
            attempt.expectedIdentityRecordRef(),
            attempt.expectedIdentityRecordVersion())) {
        return RecoveryEvaluation.review("HISTORICAL_MATCH_NOT_ESTABLISHED");
    }

    if (!securityState.compatibleWith(recovery, attempt)
            || riskPolicy.requiresReview(recovery, observation)) {
        return RecoveryEvaluation.review("SECURITY_REVIEW_REQUIRED");
    }

    return RecoveryEvaluation.eligibleFor(
            Action.BIND_REPLACEMENT_AUTHENTICATOR,
            observation.evidenceReference());
}
~~~

`TrustedProviderObservation` must only be built after the adapter authenticates the source and validates data per contract. `HistoricalIdentityMatch` must also be the output of a trusted service, bound to the same attempt and record version; never accept a `match=true` field from the client.

`rejectResult` means rejecting use of that result, not locking the account or concluding user fraud. `REVIEW` is also not an approval. It requires a process with basis and authority before any new permission exists.

### 9.1. ELIGIBLE is not yet a usable grant

The function's output only records eligibility based on evaluated data. When the user proceeds, the backend must still verify recovery session access and check fresh state before issuing a grant.

Issuing the grant must be recorded within a consistency boundary alongside the transaction, evidence, and security state. Do not run the function on a stale snapshot and issue a token despite the account having just been reported compromised.

A grant must bind to the account, transaction, recovery session, action, and approved change content; it must be time-limited and single-use. One proofing outcome must not be used to request multiple grants violating policy for that recovery event.

### 9.2. After binding a replacement factor

When replacing MFA or a passkey, the system must handle old authenticators, sessions and tokens within revocation scope, and send notifications through established channels.

The user should authenticate with the newly bound factor to obtain an appropriate operational session. Sensitive tasks such as changing recovery email, creating API keys, or exporting data may still require separate conditions.

A new passkey with a valid signature does not retroactively legitimize a recovery bound to the wrong identity. The provenance chain from proofing and historical match to binding authorization must be preserved.

## 10. Privacy is part of integration architecture

Document photos, videos, and biometric data magnify consequences if exposed. Decisions must cover which data is truly needed for recovery and which components are allowed to process it.

NIST requires privacy risk assessments for proofing processes, including third-party data processing and retention schedules. See [NIST: General Privacy Requirements](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#general-privacy-requirements).

In the illustrative design:

| Data | Appropriate restriction method |
| --- | --- |
| Document photos, videos | Prefer bypassing application backend if direct collection architecture meets requirements |
| Client tokens and session URLs | Issue only to the right recovery session; avoid logs and analytics tools |
| Verified attributes | Retrieve only fields needed for matching and decisions |
| Check results | Store statuses, provenance, and necessary reasons instead of entire raw dossiers |
| Provider references | Restrict querying sensitive data via references |
| Review cases | Role-based access per task, access logging, and restricted exports |
| Operational logs | Use internal reference IDs; redact tokens, documents, and sensitive payloads |
| Backups | Have corresponding expiration and data-handling plans, not just deleting rows in primary tables |

Direct collection at the provider reduces data passing through the application, yet the provider is still processing data for the product's flow. Understand usage purposes, subprocessors, staff access scope, and data-sharing terms.

Users must be informed of collection purpose, processing entity, required data, and alternatives when unable to complete. Do not assume acceptance of general product terms equals consent to every biometric data use.

### 10.1. Retention and deletion must be verifiable

Set periods by data type and purpose rather than keeping everything indefinitely “in case of disputes”. Deletion decisions must cover provider-side data, internal copies, downloads, and subsystems within control.

An API accepting a deletion request does not guarantee all data is immediately purged. Track completion status per contract, error handling, and data required to remain per defined policy.

Retaining minimal decision trails after raw data deletion may be necessary, such as timestamp, provider, profile, report reference, and granted permission. That record can still relate to an individual and thus requires appropriate protection and retention limits.

Do not retain document photos long-term merely to create a future recovery option without corresponding necessity and risk analysis.

## 11. Manual review and user support

A proofing flow may fail due to blurry images, unsupported documents, name changes, unsuitable devices, or a fraud signal. Do not lump all cases into “fraudulent user”.

Exception procedures must specify:

- Who can view the case and what types of data.
- What basis permits requesting supplementary evidence.
- Which results require evaluation by another authorized person.
- How conflicts with historical records are handled.
- Processing timelines and how the user tracks status.
- Conditions for rejection, appeal, or initiating another path.

Support staff should not receive document photos in personal inboxes and click “remove MFA”. Support tools must route cases through the same evidence, policy, and audit system.

If two-person approval is used for high-impact accounts, independence across accounts, roles, and decisions per policy is required. Clicking confirm twice adds no extra evidence if both merely repeat an unverified conclusion.

If an account lacks historical identity linkage, routing to a human reviewer does not solve that gap. Another grounded recovery method is needed; in some cases, existing data does not allow safe recovery.

## 12. Provider errors, delays, or suspected compromise

An external service will occasionally time out, return errors, or take longer than expected for review. Technical states must be kept separate from identity proofing outcomes.

| Incident | Appropriate handling |
| --- | --- |
| Timeout during session creation | Reconcile via idempotency or known reference before recreating |
| Lost webhook | Re-query pending attempts within rate and time limits |
| API returns unknown fields | Do not treat missing fields as success; use versioned mapping and alert |
| Provider outage | Keep scoped recovery session, guide user to wait or use other qualifying path |
| Result arrives after cancellation | Record for reconciliation and data governance; do not grant rights |
| Provider changes check config | Evaluate new profile before using for new decisions |
| Leaked API or webhook keys | Revoke, rotate keys, and assess affected results |
| Suspected forged results from provider | Stop using affected source for new grants and review related decisions |

Circuit breakers and retries with backoff protect the system from cascading failures. They must never turn an absent result into PASSED.

If a provider does not support canceling while processing, the application can still close the attempt on its side and block future use of its result. Continued processing or storage at the provider must be tracked separately per contract.

### 12.1. Multiple providers do not automatically add trustworthiness

Switching from provider A to B can help availability, provided profile B meets equivalent evaluated requirements. Do not use a weaker check scheme solely because the primary service is down.

If users are allowed unlimited attempts across multiple providers until one accepts, cumulative false acceptance risk increases. Limits must look across the account, transaction, and attempt history, not just per provider.

Two providers querying the same database or sharing the same core technology do not automatically become two independent evidence sources. A rule like “recover if two of three providers agree” does not replace analyzing methods and dependency points.

## 13. End-to-end example: recovering an account with an identity record

Suppose a document storage application proofed Lan's identity at account opening and saved a record reference with verification provenance. Lan loses her phone and has no backup passkey left.

Illustrative flow:

1. Lan starts a recovery transaction and receives a scoped session, unable to view stored documents yet.
2. Policy determines the account has a suitable reproofing path; the backend selects an approved profile.
3. The backend creates an attempt bound to the account, historical identity record, and provider's production project.
4. Lan submits evidence through the provider session issued for that attempt.
5. The backend receives the authenticated event, deduplicates it, and fetches the report via the stored mapping if needed.
6. The adapter checks mandatory checks; the matching service confirms the identity matches the historical record.
7. Policy evaluates risk and remaining conditions. If review is needed, Lan waits within the scoped session.
8. Once eligible, a valid request in the recovery session receives a single-use grant to bind a specific replacement authenticator.
9. The backend executes the change atomically per the grant, handles old factors, related sessions, and notifications.
10. Lan authenticates with the newly bound factor to receive an operational session.

If at step 4 someone else presents their own genuine document and the provider verifies it, step 6 still prevents binding that identity to Lan's account.

If the webhook at step 5 is re-sent, the system only reads or updates the same known outcome without issuing extra grants. If the transaction is canceled before step 8, provider outcomes must not reopen it.

This example does not assume taking document photos is always best. If Lan still has a suitable authenticator or a registered recovery combination meeting policy, that branch can be used instead of collecting more identity data.

## 14. Mistakes to avoid

| Mistake | Consequence | Better design |
| --- | --- | --- |
| Browser redirect succeeds so skip MFA | Client can tamper or replay URL | Use server-verified results and recovery policy |
| Provider PASSED means account belongs to sender | Links real identity to wrong account | Match against trusted historical identity |
| Single boolean verified across all configs | Skipped checks look complete | Preserve profile, config, and per-check results |
| Knowing only providerSessionId | Wrong environment or project used | Fully bind provider scope |
| Trusting client-supplied metadata | Transfers result to victim account | Backend-created and controlled mapping |
| Webhook signature alone is enough | Replay creates multiple grants | Event deduplication and idempotency on evidence and grants |
| Later event always reflects latest state | Out-of-order delivery causes wrong overwrites | Use versioning or proper reconciliation |
| Technical timeout equals failed identity | Causes lockouts and needless retries | Separate technical errors from proofing outcomes |
| Provider errors so skip checks | Creates weak recovery path during outages | Wait or use approved equivalent option |
| Support has unlock button storing no rationale | Social engineering bypasses whole flow | Review through evidence, policy, and authority |
| Storing all photos and videos in logs | Expands data-breach blast radius | Minimize, restrict access, controlled retention and deletion |
| Creating new passkey ends all restrictions | Recovery hijacker gets full access | Maintain grant chain and post-recovery session handling |

The value of an identity proofing provider lies in the evidence its workflow produces and the application's ability to verify, bind, and use that evidence for the right purpose. To reduce account takeovers, the system must keep recovery decision authority in its own policy, with historical identity linkage and explainable grant scopes.
