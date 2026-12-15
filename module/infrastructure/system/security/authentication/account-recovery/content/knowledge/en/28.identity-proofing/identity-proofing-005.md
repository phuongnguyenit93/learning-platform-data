# Identity proofing confidence

## 1. Objectives and context

In the **Identity Proofing** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this lesson explains how to evaluate **the confidence of an identity proofing outcome** before using it in account recovery.

The module addresses losing a password, MFA, passkey, or authentication device, combining risk assessment, single-use tokens, identity verification, anti-abuse, and session control. When a user no longer has normal authentication methods, the system may have to examine other evidence. The central question is: **which conclusions does this evidence support, what is still missing, and which next step does it permit?**

Running example: Lan loses her phone and security key and wants to recover an account that previously underwent identity proofing. Lan submits a document and performs remote verification. A service returns a high face-matching result. The backend still needs to determine whether the document is trustworthy, whether the participant is bound to the document, whether that identity matches the one bound to the old account, and whether the process shows signs of tampering.

After this lesson, the reader will be able to:

- Separate conclusions about identity from conclusions about account ownership and action authorization.
- Evaluate quality, provenance, independence, freshness, and limitations of evidence.
- Avoid interpreting provider scores as the probability of the right person.
- Design decisions with mandatory conditions, insufficient-evidence branches, and review mechanisms.
- Record results that are explainable, auditable, and scoped in usage.

The schemas, statuses, and pseudocode in this lesson are illustrative design models, not a certification of standard compliance or a description of a tested system.

## 2. Confidence must be bound to a specific claim

“High confidence” lacks full meaning without the subject of the conclusion. In account recovery, at least the following claims must be distinguished:

| Claim | Evidence that can support it | Conclusion not yet permitted to infer |
| --- | --- | --- |
| Claimed identity exists within the required resolution scope | Attributes and evidence checked against appropriate sources | The person sending the request is that individual |
| Identity evidence is authentic and valid for verification purposes | Signatures, security features, data from the issuing party | The submitter is authorized to use the evidence |
| Participant is bound to the validated identity | Appropriate verification method | That identity owns the target account |
| This identity was previously bound to the account | Linkage record established pre-incident with trusted provenance | All account changes are permitted |
| Current process has not been substituted or tampered with as known | Capture session binding, integrity checks, trusted verification outcomes | Zero fraud risk remains |
| Evidence suffices for the requested recovery step | Policy evaluating all conditions and context | Automatically granted a full session or right to remove all MFA |

A genuine document can be stolen. A real person can submit their own genuine document to request someone else's account. A matching face can be captured in an unrelated context and replayed.

Therefore, the result should be phrased like:

> Available evidence satisfies the defined conditions to proceed with rebinding an authentication method for account A in recovery case R, until time T, provided the security context has not changed.

This phrasing states the claim, scope, and limits. It is not synonymous with “this is definitely the account owner in all circumstances”.

## 3. Distinguishing identity proofing, IAL, AAL, and risk

### 3.1. Distinct tasks in proofing

NIST describes identity resolution, validation, and verification: distinguishing an identity within a user population; checking evidence and attributes; and establishing that the participant is bound to that identity. [Source: NIST SP 800-63A-4 — Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/).

Applied to Lan's example:

- Full name and date of birth assist record lookup, yet may be insufficient to distinguish people sharing details.
- Readable data on a document does not prove the document is genuine.
- An authentic document does not prove the submitter is the person to whom it was issued.
- Successful verification still requires linking to the right historical account.

These steps may use various technologies or personnel. A result from one step does not replace a missing result from another.

### 3.2. Assurance level is not a percentage score

**Identity Assurance Level — IAL** describes the assurance level of the identity proofing process. **Authentication Assurance Level — AAL** relates to the authentication process using authenticators. The two axes answer different questions.

An account using strong authentication methods is not necessarily linked to a real-world identity. Conversely, a proofed individual does not necessarily hold an authentication session meeting the requirements of a sensitive action.

In SP 800-63A-4, “no identity proofing” is separated from IAL1. IAL1 carries identity-checking requirements; IAL2 raises evidence and verification requirements; IAL3 adds stricter conditions, including attended proofing at a controlled location and biometrics. Do not carry over the Revision 3 understanding of IAL1 into Revision 4. [Source: NIST — Introduction, Identity Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63a/introduction/).

An internal label such as `HIGH_CONFIDENCE` does not automatically equal IAL2. Claiming an IAL requires checking all relevant requirements, not just a face score or document count.

### 3.3. Confidence and fraud risk are not the same variable

An assessment may have sufficient identity evidence while still carrying risks of coercion or handing access to someone else. A request from a familiar network may appear less anomalous yet still lack identity evidence.

Keep them separate:

```text
proofingFindings     Which claims does the evidence support?
accountLinkFindings  How does the identity relate to the target account?
fraudFindings        Are there attack or anomaly indicators?
recoveryDecision     Which step is permitted under current policy?
```

Do not use a low risk score to compensate for missing mandatory evidence. Do not use strong proofing as a reason to ignore confirmed takeover indicators.

## 4. Identity linkage to the account is a separate condition

This is the easiest point to confuse in account recovery. Proving someone is Nguyen Thi Lan does not prove they own an account with the display name “Lan”.

Account linkage must rely on a relationship established through a prior trusted process, such as an initial identity proofing record bound to the subscriber account, an internal identifier, or protected change-management trails.

Do not use the following factors alone as decisive linkage:

- Self-entered full name or profile picture.
- An email just declared by the requester.
- A phone number recently changed during the suspected account compromise window.
- Public profile information or answers searchable online.
- A new document matching only the account's display name.

Within NIST SP 800-63B-4, repeated identity proofing applies when the account has already been identity-proofed, requiring confirmation that the identity is consistent with the established account. For accounts without prior proofing, there is no basis to use reproofing as if that link already existed. [Source: NIST — Account Recovery and Repeated Identity Proofing](https://pages.nist.gov/800-63-4/sp800-63b/events/).

This is especially important for pseudonymous accounts. Forcing someone to submit a national ID card for the first time may collect more sensitive data without proving the card relates to the account.

For such accounts, the system needs appropriately designed recovery methods, such as recovery codes or pre-established recovery relationships, per applicable policy. Real-world evidence is only useful when the system has a trustworthy way to connect it to the account.

If historical data conflicts, do not overwrite the old record with new data to force a match. Determine whether the conflict stems from a legitimate update, data error, or compromise event, and resolve it per workflow.

## 5. Evaluating each piece of evidence instead of keeping only a total score

An evidence assessment should describe at least:

| Attribute | Evaluation question |
| --- | --- |
| Supported claim | Is the evidence proving identity, contact channel, or account linkage? |
| Source and provenance | Who issued, who collected, who checked, and where did the result originate? |
| Authenticity and integrity | Was tampering, forgery, or data swapping detected? |
| Verification method | OCR, signature verification, source cross-check, or human review? |
| Result scope | What did the provider actually check, and was anything skipped? |
| Freshness | When was it collected, when was it checked, and when does it expire? |
| Independence | Do the results share the same source or same point of control? |
| Input quality | Blurry photo, missing document side, capture error, or unsupported format? |
| Operating conditions | Model version, threshold configuration, dataset, and collection channel? |
| Request binding | Does the result belong to the right recovery case, subject, and capture attempt? |

Some practical distinctions:

- **OCR succeeded** means characters were read; it is not synonymous with document authentication.
- **Barcode matches printed text** is a consistency check; a counterfeit can match both.
- **Valid digital signature** supports data authenticity under a trust chain; issuer, scope, expiration, and relevant status still need checking.
- **Code received via email** supports channel access at that time; it does not prove the user is the real-world subject.
- **Familiar device history** holds contextual value; that device or session may have been stolen.

Results should have clear statuses:

```text
PASS            Check executed and met specific requirements
FAIL            Check executed and failed those requirements
INCONCLUSIVE    Checked, yet insufficient to conclude
UNAVAILABLE     Could not obtain result because source or service is unavailable
NOT_ASSESSED    Check not yet executed
NOT_APPLICABLE  Policy specifies this check does not apply
```

`UNAVAILABLE` is not `PASS`; `INCONCLUSIVE` does not equate to user fraud. Only server policy may determine `NOT_APPLICABLE`; callers must not self-mark it to skip conditions.

Do not turn a blurry photo into “fake identity”. Recapture or switching to another appropriate method can be requested. Conversely, when validation shows evidence tampering, the system must address that finding rather than merely subtracting a small negative score.

## 6. Independence: multiple results do not guarantee multiple pieces of evidence

Suppose someone submits a document photo. The system runs OCR, reads the barcode, and matches the name across two forms both filled out by that same person. Four matching results may still revolve around one underlying piece of data controlled by the same person.

| Signal set | Dependency to recognize |
| --- | --- |
| OCR, barcode, and printed text from the same photo | Same input document; not three independent issuing sources |
| Two providers querying the same database | May share errors, latency, or underlying data |
| SMS and voice call to the same SIM | Shared control channel and SIM-swap risk |
| Email and document copy retrieved from that exact mailbox | Anyone controlling the mailbox can have both |
| Selfie and video submitted through the same data-injected pipeline | Format diversity does not create collection independence |
| Immutable old record and fresh check with issuing source | Can complement each other, yet source and linkage still need checking |

One modeling approach is recording `dependencyGroup`, `sourceSystem`, and `controlDomain`. These labels help reviewers spot signals sharing a single point of failure; they are not mathematical proof that two sources are independent.

Do not compute:

```text
P(fraud after three pieces of evidence) = p1 × p2 × p3
```

That multiplication requires conditional probability assumptions and an appropriate dependency model. Scores returned by three APIs do not automatically satisfy those assumptions.

A useful design rule is requiring supplementary evidence that **closes the specific gap**. If account linkage is missing, adding another selfie may not help. If the document is unvalidated, taking a clearer selfie does not resolve that issue either.

## 7. Match score is not the probability of the right person

A service returning `faceSimilarity=0.97` may be supplying a similarity score on a proprietary scale. That value does not automatically mean “97% probability this is the account owner”.

You need to know:

- What does the score mean and in which direction does it scale?
- Which model version, threshold, and preprocessing produced the result?
- On which dataset and under what conditions was the result evaluated?
- Is this a 1:1 comparison or a 1:N search?
- Is there calibration supporting probabilistic interpretation?
- Is the predicted target whether faces match or whether a recovery request is legitimate?

Even a calibrated probability only has meaning for the evaluated target variable and data distribution. Do not translate the probability of “two photos are the same person” into the probability of “this request is authorized to replace MFA”.

### 7.1. Numerical example of acceptance rates

Suppose an illustrative workflow receives 10,000 requests, comprising 9,000 legitimate requests and 1,000 fraudulent requests. The workflow accepts 99% of legitimate requests while also accepting 1% of fraudulent requests.

| Hypothetical group | Total requests | Accepted | Not accepted |
| --- | ---: | ---: | ---: |
| Legitimate | 9,000 | 8,910 | 90 |
| Fraudulent | 1,000 | 10 | 990 |
| Total | 10,000 | 8,920 | 1,080 |

The proportion of fraudulent requests within the accepted group is:

```text
10 / 8,920 ≈ 0.112%
```

These numbers are purely hypothetical to illustrate the calculation, not product performance or recommended thresholds. The result shows the need to look at fraudulent request rate, false acceptance rate, and false rejection rate together.

Do not use “99% of legitimate requests pass” to conclude “any passing request has a 99% probability of being legitimate”. Those are two different conditional probabilities.

### 7.2. Calibration and evaluation limits

If a system actually predicts the probability of a legitimate request, calibration can test whether the group predicted near 0.9 has an observed legitimate rate near 90% on reliably labeled data separate from training data.

However:

- A “recovery succeeded” label does not prove it was the account owner; fraud may be discovered late.
- Data consisting only of approved cases creates selection bias.
- Active attackers choose targets and adapt methods, not necessarily matching random test samples.
- A new model version or new capture channel requires re-evaluation.
- Observing zero incidents does not mean risk is zero.

Scores can help triage or spot anomalies. Mandatory security conditions must still be expressed and verified separately.

## 8. Biometrics: evaluate layer by layer instead of a single “liveness passed” result

In 1:1 facial comparison, **false match rate — FMR** describes the rate at which pairs of images from different people exceed a threshold; **false non-match rate — FNMR** describes the rate at which pairs from the same person fail to exceed a threshold. Rates depend on thresholds and evaluation conditions; a pair's score is not automatically the probability of the right person. NIST FRTE also shows that image quality and differences across image groups affect performance. [Source: NIST — FRTE 1:1 Verification](https://pages.nist.gov/frvt/html/frvt11.html).

Do not equate an algorithm's FMR with the account takeover rate across the entire recovery flow. Real flows also involve forged documents, subject swapping, result replay, staff manipulation, and many integration points.

Separate these questions:

| Check layer | Question |
| --- | --- |
| Image quality | Is the data sufficient to perform the comparison? |
| Matching | Do the two samples satisfy the threshold of the chosen matcher? |
| Presentation attack detection — PAD | Are there signs of presenting a fake artifact or media before the sensor? |
| Injection resistance | Was data injected or substituted along the capture path? |
| Session binding | Do the sample and result belong to the right person, case, and capture attempt? |
| Account linkage | Does the verified identity match a trusted historical relationship? |

A real person appearing before a camera can still be someone attempting to take over another person's account. A passing PAD result does not prove the account belongs to that person.

NIST distinguishes threats such as stolen documents, synthetic identities, social engineering, and video or photo injection. Controls must coordinate by attack point rather than relying on a single detection layer. [Source: NIST — Threats and Security Considerations](https://pages.nist.gov/800-63-4/sp800-63a/security/).

In this lesson's model, the backend binds each capture to a recovery case and capture session; verifies results over a trusted integration channel; and rejects results swapped to another subject or case. Clients must never send `livenessPassed=true` to substitute for verifier output.

Do not treat prompts like “turn your head” or “blink” as a universal guarantee against all generative content. The entire capture pipeline, attack types, test data, and mechanism limits must be evaluated.

## 9. Deciding via mandatory conditions before using scores

A simple additive scoring rule can lead to wrong conclusions:

```text
+40 points document
+30 points selfie
+20 points familiar device
+10 points email received
Total 80+: allow recovery
```

If the document has not been authenticated yet the remaining signals score high, the system might still let it pass. Likewise, missing linkage to the old account could be masked by a high face score.

Instead, define an **evidence profile** for each recovery method and action. The profile describes:

- Mandatory claims that must be proven.
- Accepted evidence combinations to prove each claim.
- Corresponding sources, methods, collection conditions, and expiration.
- Cases requiring more evidence, deferral, or review.
- Permitted scope of the next step if all conditions pass.

Not every profile uses biometrics. Make PAD mandatory only when it belongs to the active method; do not force another valid recovery branch to collect unrelated data.

An illustrative decision matrix:

| Outcome | Decision | Handling direction |
| --- | --- | --- |
| All mandatory conditions met, account link met, risks handled | `QUALIFIED_FOR_NEXT_STEP` | Proceed to the defined step, subject to final state re-check |
| Missing a supplementable condition | `REQUIRE_ADDITIONAL_EVIDENCE` | Specify step group to complete at a safe level |
| Mandatory verification source failing | `DEFERRED` | Keep request unapproved, support retry or policy-permitted path |
| Conflict requiring adjudication | `REVIEW_REQUIRED` | Route to authorized reviewer |
| Confirmed forged evidence or unacceptable violation | `REJECT_EVIDENCE_OR_ATTEMPT` | Reject with proper scope, log reason and next steps |
| Recovery case expired or canceled | `INVALID_CONTEXT` | Do not use assessment to grant permissions |

Rejecting a piece of evidence does not always mean locking the account or concluding submitter fraud. Response scope depends on the nature of the finding and policy.

Scores can assist triage after checking non-compensable conditions. They must never turn a mandatory `FAIL` or `NOT_ASSESSED` into `PASS`.

## 10. Confidence evaluation pseudocode

The snippet below illustrates a server-side decision component. It is not a weighting scheme or algorithm for claiming an IAL.

```java
AssessmentDecision evaluate(
        RecoveryContext context,
        EvidenceProfile profile,
        EvidenceSnapshot evidence,
        RiskSnapshot risk,
        Instant now) {

    if (!context.isCurrentAndPermitted(now)) {
        return AssessmentDecision.invalidContext();
    }

    if (!evidence.isBoundTo(context)
            || !evidence.hasTrustedProvenance()) {
        return AssessmentDecision.reviewRequired("UNTRUSTED_OR_MISBOUND");
    }

    if (evidence.hasConfirmedTampering()) {
        return AssessmentDecision.rejectEvidence("CONFIRMED_TAMPERING");
    }

    if (profile.hasRequiredCheckUnavailable(evidence)) {
        return AssessmentDecision.deferred("REQUIRED_SOURCE_UNAVAILABLE");
    }

    if (profile.hasFailedMandatoryCheck(evidence)) {
        return AssessmentDecision.reviewRequired("MANDATORY_CHECK_FAILED");
    }

    if (!profile.allRequiredClaimsSatisfied(evidence, now)) {
        return AssessmentDecision.additionalEvidence("UNSATISFIED_CLAIM");
    }

    if (!evidence.historicalAccountLinkPassed()) {
        return AssessmentDecision.additionalEvidence("ACCOUNT_LINK_MISSING");
    }

    if (!risk.isAcceptableFor(context.requestedAction())) {
        return AssessmentDecision.reviewRequired("UNRESOLVED_RISK");
    }

    return AssessmentDecision.qualifiedForNextStep(
            context.caseId(),
            context.requestedAction(),
            context.securityVersion(),
            profile.version(),
            evidence.snapshotId()
    );
}
```

Function contracts matter more than function names:

- `allRequiredClaimsSatisfied` accepts only evidence combinations permitted by the profile, still valid, and not improperly double-counted.
- `hasTrustedProvenance` includes verifying result source and content binding, not merely checking whether the request arrived over HTTPS.
- `historicalAccountLinkPassed` verifies an established account relationship, not merely matching name strings.
- `isAcceptableFor` evaluates current risk findings for the specific action, never treating missing data as low risk.
- `qualifiedForNextStep` only returns the assessment decision; it does not change MFA, issue sessions, or create tokens inside the evaluation function.

The review path must not flip a `PASS` flag for convenience without basis. Reviewers can supplement or confirm alternative evidence under an approved combination, record clear reasons, and create a new assessment. Exception workflows must also define equivalent conditions or permitted scope rather than an unconditional override button.

## 11. Storing structured and explainable results

Example of an assessment where identity verification passed, yet linkage to the old account remains unproven:

```json
{
  "assessmentId": "assessment-internal-reference",
  "recoveryCaseId": "case-internal-reference",
  "accountId": "account-internal-reference",
  "requestedAction": "REBIND_AUTHENTICATOR",
  "caseVersion": 7,
  "accountSecurityVersion": 18,
  "evidenceSnapshotId": "snapshot-internal-reference",
  "checks": {
    "identityResolution": "PASS",
    "evidenceValidation": "PASS",
    "applicantVerification": "PASS",
    "historicalAccountLink": "INCONCLUSIVE",
    "collectionIntegrity": "PASS"
  },
  "assuranceClaim": "NOT_ASSERTED",
  "decision": "REQUIRE_ADDITIONAL_EVIDENCE",
  "reasonCodes": ["ACCOUNT_LINK_NOT_ESTABLISHED"],
  "policyVersion": "recovery-policy-v8",
  "profileVersion": "reproofing-profile-v3",
  "evaluatedAt": "2026-11-23T03:00:00Z",
  "validUntil": "2026-11-23T03:10:00Z"
}
```

Identifiers, versions, and the ten-minute validity are examples only. `validUntil` indicates how long the assessment remains eligible for consideration under policy, not that it has already granted permissions or can be used despite revocation events.

If storing labels `LOW`, `MEDIUM`, `HIGH`, an internal definition of claims, profile, and how labels are derived must exist. Avoid a standalone `confidence=HIGH` field without accompanying findings.

Detailed information can reside in separate evidence records:

```text
evidenceRef
claimSupported
sourceRef
sourceEventId
collectionSessionRef
validationMethod
providerModelVersion
decisionThresholdVersion
dependencyGroup
capturedAt
checkedAt
expiresAt
outcome
limitations
```

There is no need to duplicate document photos or biometric data into every assessment record. References must point to storage with appropriate access controls and retention limits.

Provider results must be verified by the backend per the integration mechanism: sender source, integrity, request identifier, subject, expiration, and protection against cross-context reuse. A valid signature is insufficient if the payload has a mismatched audience or subject.

Never let the client send `decision=QUALIFIED_FOR_NEXT_STEP`, modify reason codes, or pick a favorable policy version. Decisions must derive from authoritative snapshots and state.

## 12. Confidence is time-bound and subject to change

Evidence does not maintain equal value forever. Distinguish:

- When the evidence was issued.
- When it was collected for this case.
- When the source was cross-checked.
- When the assessment was computed.
- How long the result is permitted for use.
- Events rendering the result no longer applicable.

For example, an old proofing record may still help link an identity to an account, yet does not prove the requester currently controls a channel that was changed. A fresh check may reveal revoked evidence or changed attributes.

Do not apply a “lose one point per day” formula across all evidence without an evaluation basis. Some changes invalidate immediately; some attributes change slowly; some expirations are defined by method or policy.

Events requiring re-evaluation can include:

- Recovery case canceled, superseded, or expired.
- Account owner reports not initiating the request.
- Recovery channel or factor recently revoked due to suspected compromise.
- Discovery that a provider result was bound to the wrong subject.
- Model parameter changes invalidating prior evaluation assumptions.
- Requested action shifting from a narrow scope to a higher-impact scope.

Confidence does not necessarily increase when adding data. New evidence may contradict old evidence. Do not accumulate endlessly based on submission count.

In the illustrative model, before using an assessment to allow an authenticator rebinding step, the server re-checks case version, account state, action, and applicable policy. Stale results require re-evaluation rather than automatically turning into a grant.

## 13. Human review, support, and accessibility

Humans can resolve situations where data does not fully reflect reality, such as legal name changes, document formats not yet supported by automation, or unsuitable capture conditions. However, a staff member's personal trust does not become evidence on its own.

A review flow must specify:

- Which data types reviewers can view and which conclusions they can make.
- Which claims are missing or conflicting and require resolution.
- Which alternative methods are accepted and their basis.
- When a second independent reviewer is needed.
- How findings, reasons, and decision versions are recorded.
- How users request reconsideration when disagreeing with outcomes.

NIST requires documented proofing processes, including exception handling, technology limits, and support for individuals lacking standard evidence. Alternative paths must be evaluated according to the assurance they provide. [Source: NIST — Identity Proofing Requirements](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/).

Do not let user-written text like “approved by manager”, job titles, or urgency become a basis to drop conditions. Such information can assist support triage, yet decision authority must rest on established evidence and authority.

Systems must distinguish inability to complete a method from lacking a valid identity. Users may face constraints with cameras, devices, motor abilities, language, or document quality.

Alternative methods or attended processes may be offered if policy permits. Those alternatives must satisfy the missing claims; do not simply rename a weaker step to “manual verification”.

Do not claim zero bias merely because average pass rates are high. Examine different usage condition groups, recapture rates, and access to review channels.

## 14. Using confidence outcomes in a secure recovery flow

A design progression:

```mermaid
flowchart TD
    A[Receive recovery request] --> B[Establish case and scope]
    B --> C[Collect evidence per profile]
    C --> D[Evaluate claims, sources, linkage, and risk]
    D --> E{Mandatory conditions met?}
    E -->|Missing or unclear| F[Supplement, defer, or review]
    E -->|Failed or invalid context| G[Reject within scope]
    E -->|Met| H[Assessment for next step]
    H --> I[Re-check current state]
    I --> J[Permit scoped recovery step]
    J --> K[Bind factor and control sessions per policy]
```

At the step permitting continuation, a short-lived, single-use recovery capability or token can be created, bound to:

```text
recoveryCaseId
accountId
allowedNextAction
assessmentId
caseVersion
accountSecurityVersion
expiresAt
consumedAt
```

The token is valid only while usage conditions remain true. Confidence evaluation does not replace secure token generation, authorization checks, rate limiting, and atomic consumption.

A proofing outcome should not unlock a full high-privilege session automatically. It might only allow enrolling a new authenticator per workflow. Confirming the new factor works, disabling lost factors, revoking related sessions or refresh tokens, and sending notifications belong to subsequent security steps.

Waiting periods and notifications help detect or limit impact, yet waiting long enough does not turn missing evidence into sufficient evidence. Likewise, nobody objecting to a notification is not decisive evidence of identity.

NIST requires account recovery to notify the subscriber or designated party, and specifies varying method requirements across assurance levels. All recovery conditions cannot be inferred solely from a confidence label. [Source: NIST — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

When a user still holds a qualifying authenticator, the system may offer an appropriate factor-replacement path without requiring document submission. Choosing the right branch reduces collected data and avoids turning every device mishap into a real-world proofing workflow.

## 15. Three illustrative scenarios

| Scenario | Findings | Decision fitting the model |
| --- | --- | --- |
| Document checked, participant bound to document, historical account link trustworthy, no unresolved risk findings | Satisfies conditions of the applied profile | Permit scoped recovery step, subject to state re-check |
| High face score, yet prior account data is only a self-entered name | Evidence about submitter exists, lacks trusted account link | Insufficient for account reproofing; requires another appropriate recovery method |
| Mandatory document check source failing, new email received code | Validation lacks result; new channel does not fill the gap | Defer or use a policy-accepted alternative method |

In the first scenario, “no unresolved risk findings” does not mean attack probability is zero. It is a decision condition given current data and controls.

If Lan is genuinely the account owner but her new document reflects a name change, a simple string comparison may fall short. The review flow needs valid evidence of the relationship between prior and current details, rather than editing the old name to force a match.

If an attacker knows the exact answers a reviewer expects, repeating the same information creates no extra independent evidence. Policy should require appropriate sources or verification methods, never raising confidence based on how persuasive a conversation sounds.

## 16. Privacy, operational observability, and limits of conclusions

### 16.1. Minimum collection and data protection

Do not collect extra documents or videos solely to make evidence count look more convincing. Every piece of data must map to a specific verification purpose, usage scope, authorized viewers, and retention limit.

NIST emphasizes data minimization, notice of collection purpose, controls on biometric use, and mechanisms to address proofing issues when proofing fails. [Source: NIST — Privacy Considerations](https://pages.nist.gov/800-63-4/sp800-63a/privacy/).

In the illustrative design:

- Raw evidence resides in separate, encrypted, access-controlled storage.
- Assessments store conclusions and references, minimizing duplication of sensitive data.
- Audit logs record actor, timestamp, policy, result source, and reason codes; never photos, OTPs, cookies, or recovery tokens.
- Retention periods are defined by purpose and applicable requirements; never retained indefinitely by default.
- Interfaces tell users the next step without leaking internal attributes usable for account probing.

A message saying “additional evidence needed” can be more helpful than exposing exactly which fields matched or mismatched the record. Details should be handled via controlled support workflows.

### 16.2. Measure false acceptance, false rejection, and user experience together

Metrics to review together:

| Metric group | Meaning and limitations |
| --- | --- |
| Confirmed fraudulent requests approved | Measures harm, yet often has label lag and misses undetected cases |
| Legitimate requests rejected or routed to review | Measures experience loss; requires reliable labels |
| Rates of `INCONCLUSIVE`, `UNAVAILABLE` | Separates input quality from service errors |
| Completion, drop-off, resubmissions | Detects hard-to-use flows; does not prove security on its own |
| Performance by method, device, conditions, and relevant groups | Detects disparities; requires data protection and adequate sample sizes |
| Decision changes after review or appeal | Evaluates mistakes and decision quality |
| Incidents following model, policy, or provider changes | Detects drift and behavioral shifts |

Do not pick thresholds solely to maximize recovery completion rate. Nor pick thresholds solely to drive observed fraud to zero by rejecting nearly all users.

Evaluation must cover the entire pipeline, low-quality cases, targeted attacks, and account relationships. A strong benchmark report for a facial model does not replace evaluating the recovery system.

### 16.3. Confidence is not an absolute guarantee

A decision may be right given current evidence and later require revocation upon new findings. Good design preserves rationale and usage scope to investigate, correct decisions, and limit impact.

Limitations must be stated explicitly:

- Insufficient data to assert exact probabilities.
- An attack type or operating condition was not tested.
- Account linkage could not be established.
- A source temporarily errored or evidence remains unevaluated.
- Result applies only to the recorded policy, snapshot, and timestamp.

These limitations are decision-supporting data. They must not be hidden behind a “verified” label.

## 17. Mistakes to avoid

| Mistake | Consequence | Appropriate design |
| --- | --- | --- |
| Using face score as probability of right account owner | Conclusions exceed model scope | Define score semantics and evaluate each claim |
| Equating IAL with AAL | Assigns wrong authentication assurance | Manage two axes and separate action requirements |
| Summing scores to offset missing mandatory conditions | Passes flows lacking sufficient evidence | Use gates and evidence profiles |
| Counting the same data source multiple times | Confidence is artificially inflated | Record provenance and dependency relationships |
| Genuine document grants any account sharing the name | Takeover via wrong linkage | Verify historical account link |
| Failing source treated as passed | Outage becomes a check-bypass path | Keep inconclusive or deferred status |
| Labeling every blurry photo as fraud | Wrongful rejections and user friction | Separate quality from tampering detection |
| Reviewer approves without rationale or limits | Social engineering and poor auditability | Restrict access, log basis, control exceptions |
| Raising confidence with submission count | Encourages repeated probing and source manipulation | Accept only meaningful supplementary evidence |
| Keeping stale results after case cancellation | Stale assessment used to grant permissions | Bind versions and re-check before use |
| Passing proofing grants full session | Privileges exceed recovery scope | Allow only the policy-permitted next step |
| Collecting maximum data to “be safer” | Increases privacy and breach risks | Collect strictly per claims requiring proof |

Identity proofing confidence must be expressed through claims with clear evidence, limits, and provenance. In account recovery, the value of a result lies in supporting the right decision for the right account and step, while preserving what the system cannot yet conclude.

## 18. References

- [NIST SP 800-63A-4 — Introduction](https://pages.nist.gov/800-63-4/sp800-63a/introduction/): identity assurance levels and IAL interpretation in Revision 4.
- [NIST SP 800-63A-4 — Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/): resolution, validation, and verification.
- [NIST SP 800-63A-4 — Identity Proofing Requirements](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/): workflows, technologies, sources, and exception handling.
- [NIST SP 800-63A-4 — Threats and Security Considerations](https://pages.nist.gov/800-63-4/sp800-63a/security/): spoofing, social engineering, and injection.
- [NIST SP 800-63A-4 — Privacy Considerations](https://pages.nist.gov/800-63-4/sp800-63a/privacy/): data minimization and issue-resolution mechanisms.
- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): account recovery, repeated identity proofing, and notifications.
- [NIST — FRTE 1:1 Verification](https://pages.nist.gov/frvt/html/frvt11.html): interpreting FMR, FNMR, and facial comparison evaluation conditions.

Decisions, evidence profiles, data fields, and example numbers in this lesson are illustrative proposals. Claiming an assurance level or deploying in production requires full verification against relevant standards and deployment conditions.
