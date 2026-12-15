# Document mismatch handling

## 1. Document mismatch is a classification problem

In account recovery flows, **document mismatch** is an inconsistency between information from a submitted document and the source used for comparison. That source may be a previously verified identity profile, issuer data, or the output of an independent check. Two differing character strings are not enough to conclude the submitter is committing fraud.

For example, a user loses the phone containing their MFA app and submits a document to recover access. The old record says `Nguyễn Thị An`, while OCR reads `NGUYEN THI AN`. That may be a representational difference. If the date of birth on the document also differs from the verified record, the system must handle an identity-meaningful conflict; it cannot use name similarity to overlook it.

This lesson focuses on how to ingest, classify, and handle such discrepancies when users lose passwords, MFA, passkeys, or authentication devices. The goal is to bring cases to justified decisions while strictly maintaining the boundary between checking documents and authorizing account recovery.

NIST distinguishes establishing a unique identity, validating evidence, and verifying the presenter of evidence. These steps answer different questions. [NIST SP 800-63A-4 — Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/)

Accordingly, when designing recovery, four questions must be answered separately:

1. Has the document been checked for authenticity and usability per policy?
2. Are the attributes on the document consistent with a trusted reference source?
3. Is the requester genuinely the person associated with that evidence?
4. Does the verified identity have a trusted binding to the **exact target account** requesting recovery?

Someone else's genuine document can still be used to take over an account. Even a genuine document belonging to the submitter does not prove they own an arbitrary account sharing the same name.

## 2. Select the right reference source before matching

### 2.1. Self-asserted profiles and verified profiles hold different value

Suppose an account only required an email and display name at signup. The user once entered `An Nguyen`, but never underwent a step binding a real-world identity to the account.

Later, a document bearing `Nguyễn An` does not automatically create that missing link. The system should not treat this match as the sole basis to change email, remove MFA, or register a new passkey. An established recovery mechanism or a workflow capable of proving account ownership is needed. Without sufficiently strong evidence, the request may not be eligible to proceed.

Conversely, a previously verified identity profile bound to the account can serve as an appropriate reference source. However, the system must know how it was verified, when, and whether it changed near the time of the incident.

| Data source | What it can support | Limitations to enforce |
| --- | --- | --- |
| User-entered display name | Explains what the user called themselves | Not evidence of account ownership |
| Pre-incident verified attributes | Compare against identity previously bound to account | Must inspect provenance, timestamp, and change history |
| Data from issuer or authoritative source | Supports document validation and attribute checks | Does not prove submitter is the account owner |
| OCR data | Extracts attributes for processing | May misread; not a genuine-document conclusion |
| Email or phone newly entered in request | Receive communications within permitted scope | Not an established channel previously bound to the account |

### 2.2. Never alter baseline data to make a profile "match"

A dangerous loop:

```text
Submitter declares a new date of birth
→ system updates account profile
→ document is compared against the just-updated profile
→ concludes a match
```

Here, the reference source was replaced by the very claim needing verification. The outcome loses all verification value.

A sounder design snapshots the profile version used for comparison when opening the request. New values are stored separately as attributes pending verification. Matching decisions must specify which profile version they relied upon.

If account information changes during processing, the system assesses impact and requires a fresh decision when needed. Never silently carry an old conclusion over to new data.

## 3. Classify mismatches by cause and severity

A single `DOCUMENT_MISMATCH` code is usually insufficient for orchestration. It mixes image errors, extraction errors, legitimate changes, and genuine conflicts.

| Category | Example | Handling direction |
| --- | --- | --- |
| Capture error | Glare on image, cropped date of birth, missing back side | Request retaking the exact needed part |
| Extraction error | OCR confuses `O` with `0`, drops Vietnamese diacritics | Re-read from original evidence or re-extract |
| Representational difference | Case, whitespace, Unicode equivalence | Normalize per field and re-evaluate |
| Potentially valid change | Name change, address change, reissued document | Request appropriate supporting evidence for the specific change |
| Identity conflict | Different date of birth after ruling out read errors | Route to controlled review or halt per policy |
| Failed authenticity | Signs of editing, untrusted inspection outcome | Stop automated path and route appropriately |
| Technical error | Provider timeout, invalid callback, missing payload | Hold or retry under control; do not conclude user fault |

The key is distinguishing three states: **match**, **mismatch**, and **insufficient data to know**. Missing fields must never become matches; non-responsive services must never become "no fraud detected."

OCR confidence also differs from decision confidence. OCR being confident it read a date of birth only carries narrow extraction meaning. It does not prove that date of birth belongs to the account owner.

### Fields requiring contextual interpretation

- **Full name:** name order, legal name, and preferred name may differ. Fuzzy matching should only yield a candidate for review.
- **Date of birth:** strings like `03/04/1994` can cause format ambiguity. Know the source's convention; do not flip day and month until they happen to match.
- **Document number:** must be compared within the same document type and issuer scope. Identical numbers across different issuing systems do not necessarily denote the same person.
- **Expiration date:** a policy condition for accepting evidence, not direct proof that the identity differs.
- **Address:** can change over time. A differing address usually calls for different interpretation than a date-of-birth conflict.
- **Portrait photo or face-match outcome:** quality errors and indeterminate results must be separated from clear evidence of different individuals.

## 4. Normalize to reduce noise, retain data for explainability

Normalization should maintain three data layers:

```text
Raw values from each source
        ↓
Normalized values + rule version
        ↓
Comparison outcome + rationale + unresolved parts
```

Never overwrite raw values with normalized ones. Reviewers must be able to see whether a match resulted from stripping whitespace or from a rule that alters meaning.

Several design principles:

1. Normalize Unicode to a chosen form and handle whitespace per field characteristics.
2. Apply case or delimiter rules only when appropriate for the data source.
3. For personal names, diacritic-stripped forms can find candidates; never treat all names that collide after stripping diacritics as the same identity.
4. Never automatically substitute `O ↔ 0` or `I ↔ 1` in ID numbers and accept the result. When OCR error is suspected, re-verify against original evidence.
5. Never strip leading `0`s, truncate prefixes, or match partial document numbers without explicit rules for that document type.
6. Never use an aggregate similarity score to hide a mandatory conflict that must be resolved.

Illustrative example:

```text
Verified name:          Nguyễn Thị An
OCR name:               NGUYEN THI AN
Verified date of birth: 1994-04-03
Document date of birth: 1994-04-08

Outcome:
- Name: similarity candidate, evaluate per rules.
- Date of birth: unresolved conflict.
- Case: ineligible to proceed to recovery decision.
```

If a system sums scores for name, photo, and address and auto-approves upon clearing a threshold, it may inadvertently bypass a conflicting date of birth. Blocking conditions must be evaluated separately from supporting signals.

## 5. Orchestrate cases with unambiguous states

The states below are examples for a recovery system, not state fields of the lesson material itself.

```mermaid
flowchart TD
    A[Ingest evidence for a submission] --> B{Usable data and inspection results?}
    B -->|Insufficient due to image or extraction| C[Request resubmission of needed part]
    B -->|Technical error| D[Hold for technical processing]
    B -->|Yes| E{Any conflict to resolve?}
    E -->|Explainable with supplementary evidence| F[Await supplement or manual review]
    E -->|Unresolvable under policy| G[Close or reject request]
    E -->|None remaining| H[Evidence reconciliation complete]
    F -->|Sufficient supplement| E
    H --> I[Evaluate recovery rights for exact account]
```

Internal states might include:

| Status | Meaning | Prohibited actions |
| --- | --- | --- |
| `NEEDS_RESUBMISSION` | Submission fails capture requirements | Issuing reset permissions |
| `TECHNICAL_HOLD` | Reliable technical result unavailable | Treating check errors as passes |
| `NEEDS_RECONCILIATION` | Attributes or relationships still need explanation | Altering baseline profile to force validity |
| `MANUAL_REVIEW` | Authorized person must review per workflow | Bypassing evidence via support notes alone |
| `EVIDENCE_RECONCILED` | Conflicts within check scope resolved | Automatically granting login sessions |
| `REJECTED` | Request fails policy at decision time | Automatically concluding submitter committed fraud |

State names must accurately reflect conclusions. `EVIDENCE_RECONCILED` does not mean the presenter is verified, account ownership is proven, or MFA changes are authorized.

If evidence of an attack exists, anti-fraud workflows can be triggered separately. Do not use a single mismatch to permanently flag or lock someone else's active account.

## 6. Bounded supplementation and manual review

### 6.1. Ask for exactly what is missing

Prompts requesting supplementary evidence must tie to a specific issue:

> The current image has glare over the information area to be checked. Please retake the front side with all four corners visible and even lighting.

Or:

> We could not yet confirm the information change in this case. You may provide an accepted form of change evidence through the secure upload channel.

Do not demand batches of documents "just to be safer" before knowing what needs proving. Two photos of the same document also do not constitute two independent sources.

Workflows must publish accepted evidence types, how users lacking standard documents are handled, and an appeal/review path. NIST addresses defining exception and error-handling procedures in identity proofing activities. [NIST SP 800-63A-4 — Identity Proofing Requirements](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/)

### 6.2. Reviewers must see provenance, not just scores

The review screen should surface the exact needed context:

- Conflicting attributes and provenance of each value.
- When the reference profile was verified, and issue or change timestamps if known.
- Authenticity check outcomes, image quality, and extraction errors.
- Relationship between new evidence, supplementary evidence, and the account.
- Submission history within the same request and prior decision rationales.
- Policy version and unmet conditions.

Reviewers must record structured reason codes and evidence references, such as `NAME_CHANGE_SUPPORTED` or `DATE_OF_BIRTH_CONFLICT_UNRESOLVED`. A note saying "customer gave a reasonable explanation" is no substitute for grounded evidence.

Review permissions also need role scoping. If policy requires two-person control for high-risk cases, one person must not fill both roles. Support staff should not have a button that turns evidence-deficient cases into login sessions.

### 6.3. Provide a review path without unlimited retries

Legitimate users may need to resubmit due to poor photos or outdated profiles. Allowing error correction must accompany retry budgets, case deadlines, and review mechanisms.

Budgets should track related submissions across the same account or request rather than resetting simply by opening a new ticket. However, throttling recovery must not automatically disable legitimate logins for the account owner; attackers could intentionally create multiple requests to cause denial of service.

Never lower evidence standards simply because a submitter retries repeatedly, applies urgency pressure, or contacts multiple support agents.

## 7. Bind results to the exact case and submission

In systems using external document verification services, mismatches can arise from misbinding data, not just users submitting differing information.

An inspection result must bind to:

```text
recoveryCaseId
internal accountRef
attemptId
evidenceVersion
baselineVersion
providerRequestId
policyVersion
processing timestamp and expiration timestamp
```

These identifiers are design examples. Which fields the provider returns and which the system maps itself must be explicitly defined. Never accept an arbitrary `accountRef` from the browser and trust the result belongs to that account.

Scenarios to handle:

- **Spoofed callbacks:** authenticate source and integrity per integration protocol; do not trust results merely because JSON contains `passed: true`.
- **Duplicate callbacks:** handle retries idempotently without issuing duplicate recovery privileges.
- **Late results:** never apply to a newer submission or a closed case.
- **Parallel submissions:** each has its own identifier; an earlier submission's result must never overwrite the currently selected one.
- **Changed baseline profile:** conclusions based on an old version must be re-evaluated before granting privileges.
- **Changed recovery target:** results for one account or purpose must not be reused for another account.

In particular, timeouts must lead to an indeterminate or technical-hold state. Fallbacks can be another pre-designed workflow channel, never assuming checks passed.

## 8. Pseudocode for reconciliation decisions

The following example illustrates condition ordering. This is pseudocode for the evidence decision layer; it does not perform image checks, authenticate callbacks, or issue tokens.

```text
function evaluateEvidence(case, attempt, result, baseline, policy):
    if case.isClosed or case.isCancelled:
        return IGNORE_RESULT

    if not result.isAuthenticated:
        return TECHNICAL_HOLD("UNTRUSTED_RESULT")

    if not result.belongsTo(case, attempt):
        return TECHNICAL_HOLD("RESULT_BINDING_INVALID")

    if result.isStale or baseline.version != case.baselineVersion:
        return NEEDS_RECONCILIATION("STALE_CONTEXT")

    if result.isUnavailable:
        return TECHNICAL_HOLD("PROVIDER_UNAVAILABLE")

    if not result.captureIsUsable:
        return NEEDS_RESUBMISSION("CAPTURE_UNUSABLE")

    if result.documentAuthenticity == UNKNOWN:
        return MANUAL_REVIEW("AUTHENTICITY_UNRESOLVED")

    if result.documentAuthenticity == FAILED:
        return REJECTED("EVIDENCE_NOT_ACCEPTED")

    if not policy.acceptsEvidence(result):
        return NEEDS_RECONCILIATION("EVIDENCE_POLICY_NOT_MET")

    comparisons = compareFields(
        result.originalAttributes,
        baseline.verifiedAttributes,
        policy.fieldRules
    )

    if comparisons.hasUnresolvedRequiredAttribute:
        return NEEDS_RECONCILIATION("REQUIRED_ATTRIBUTE_UNRESOLVED")

    if comparisons.hasUnresolvedMaterialConflict:
        return MANUAL_REVIEW("MATERIAL_CONFLICT")

    if comparisons.requiresSupportingEvidence:
        return NEEDS_RECONCILIATION("SUPPORTING_EVIDENCE_REQUIRED")

    return EVIDENCE_RECONCILED
```

Writing results must re-check case state and version inside a concurrency-controlled update, such as a version-conditional update. If the case changed after evaluation, stale outcomes must not be written as current decisions.

The recovery-authorization layer runs afterward with its own contract:

```text
Evidence reconciliation complete
+ presenter verification satisfied
+ sufficiently trusted binding to exact account
+ recovery purpose permitted by policy
+ risk checks and current conditions satisfied
→ only then may scoped recovery privileges be issued
```

Never let the UI layer call an "approve" endpoint directly by sending self-declared matching outcomes.

## 9. After resolving a mismatch, recovery still needs protection

### 9.1. Granted permissions must match the exact purpose

Permission to reset a password does not imply permission to remove MFA or register passkeys. For users who lost an authentication device, setting up a new factor requires a decision commensurate with that action's risk.

If a continuation token is used for recovery, bind it to one case, one account, and one purpose. Expired or spent tokens must not be reused. Token consumption and state transitions must prevent race conditions where two requests succeed simultaneously.

OWASP recommends reset tokens with secure randomness, appropriate expiration, and single use; completing a reset should not automatically log the user in. [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

In the illustrative design, the token may open only a restricted recovery session. This session does not yet allow reading account data, arbitrarily changing contact channels, or executing sensitive transactions.

### 9.2. Contact channels and sessions require dedicated policies

Do not switch recovery binding to a newly supplied email simply because a document matched. Changing contact channels is also an action requiring proof and control.

When possible, send security-change notifications through pre-established channels without leaking documents or conflicting attributes. Notifications serve as alerts to the account owner; they do not replace proof of ownership.

Once recovery actually completes, enforce policies for existing sessions, refresh tokens, lost authentication factors, and old recovery methods. If account takeover is suspected, changing the password alone may not remove lingering access.

Conversely, do not revoke all sessions simply because someone opened a request or submitted a mismatched document. Avoid creating an external vector to disrupt a victim's active login sessions.

### 9.3. Reduce account-data guessing

Responses to unverified requesters should not echo baseline values:

```text
Inappropriate:
"The correct date of birth on this account is 03/04/1994."

Better:
"We could not confirm some details for this request.
You can continue through the provided verification option."
```

For quality errors, give specific guidance on how to retake photos. For secret account data, never turn responses into an oracle to probe values and infer original records.

## 10. Three end-to-end scenarios

### Scenario A — OCR misreads a digit

A user loses the phone containing their MFA app. The document image has glare over the number; OCR reads a character as `O` instead of `0`.

**Handling:** mark the extraction unreliable, request a clearer image, or re-inspect via an authorized method. Retain both old and new results per submission. Do not auto-correct numbers to force a match.

**Outcome:** if data re-extracts accurately and other conditions pass, complete evidence reconciliation. The MFA replacement decision continues to be evaluated separately.

### Scenario B — Legal name change

A previously verified profile bears an old name. The new document bears a new name, while other attributes remain consistent.

**Handling:** identify the exact change needing proof; accept policy-permitted change evidence through a secure channel. Reviewers inspect provenance, authenticity, and the link between both names rather than treating a ticket explanation as sufficient.

**Outcome:** record conflict-resolution rationale and evidence versions. Updating the name on the official profile follows a separate update workflow; never silently mutate it so matching succeeds.

### Scenario C — Genuine document, failed account binding

The submitter presents a genuine document matching the account's display name. The account never bound a legal identity; the submitter also has no established recovery method.

**Handling:** record the limitation of the evidence. Do not use a matching name to conclude account ownership. Transition to a method capable of proving recovery rights if the service has designed one.

**Outcome:** without sufficiently strong grounds, hold or reject the request per policy and offer an appropriate review path. The system does not issue reset rights just to close a ticket successfully.

## 11. Sensitive data and decision trails

Identity evidence can cause severe harm if exposed. Mismatch workflows must collect just enough to resolve the issue and restrict usage to the intended purpose.

A decision record might contain:

```text
caseRef
attemptRef
evidenceVersion
baselineVersion
decision
reasonCodes
policyVersion
reviewerRef if applicable
decidedAt
```

Internal references still require access controls. Do not put raw document numbers, dates of birth, portrait photos, or recovery tokens into application logs, regular emails, or tickets with overly broad visibility.

Images and supplementary documents should live in separate storage with access controls and retention limits per applicable policy. Access links must be time- and actor-restricted. Do not replicate evidence across multiple systems merely for processing convenience.

The decision trail must suffice to explain: who decided, based on what evidence, under which rules, and what conflict was resolved. Retaining an audit trail does not mean keeping every document copy forever.

## 12. Design questions to answer

Before using comparison results in recovery, the engineering team needs clear answers to:

- Which source is a trusted reference profile, and which is merely an assertion?
- Which attributes are normalized, under which rules and versions?
- How are missing data, technical errors, and real conflicts distinguished?
- When is resubmission needed, when is supplementary evidence needed, and when must the flow stop?
- What authority do manual reviewers hold, and what grounds must they record?
- Can results be misapplied to another account, submission, or profile version?
- Which conditions still must pass after `EVIDENCE_RECONCILED` before granting recovery privileges?
- Do legitimate users have a path to fix errors or request review without lowering account-protection standards?

An effective mismatch-handling workflow explains discrepancies, preserves matching grounds, and only proceeds to recovery once the link among requester, identity, and account satisfies the service's conditions.