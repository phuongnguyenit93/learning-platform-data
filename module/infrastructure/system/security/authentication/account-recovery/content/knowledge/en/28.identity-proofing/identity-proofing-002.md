# Identity proofing evidence in account recovery

## 1. Which questions must evidence answer?

In the **Identity Proofing** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this lesson explains how to select, verify, and use **identity proofing evidence** when a user loses their password, MFA, passkey, or authentication device.

Someone submitting a photo of a genuine document is not necessarily the document holder. Someone who is the document holder is also not necessarily the owner of the account needing recovery. Therefore, a recovery decision must clarify the following relationships:

1. Does the claimed identity exist and is it sufficiently distinguishable within the service scope?
2. Are the provided evidence and attributes trustworthy?
3. Does the requester have a verifiable link to that identity?
4. Did that identity already have a trustworthy link to the account needing recovery before the incident?

Running example: **Mai loses the phone holding her MFA and no longer has recovery codes**. The service previously proofed Mai's identity when creating the account. Mai has a reissued document and requests identity verification. The backend must verify the new document, verify the presenter, and match the result against the pre-incident identity record. It cannot simply compare display names and allow resetting all authentication factors.

After this lesson, you will be able to classify types of evidence, identify dependencies among them, design verification results with provenance and scoped boundaries, and protect sensitive data during recovery.

The tables, field names, statuses, and pseudocode in this lesson are illustrative design models. They do not by themselves constitute a compliant process or a statement of legal compliance.

## 2. Distinguishing resolution, validation, verification, and account linkage

NIST describes identity proofing through three parts: **resolution** to distinguish an identity, **validation** to check evidence and attributes, and **verification** to bind the presenter to the validated identity. See [NIST SP 800-63A-4, Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/).

| Work item | Question | Example outcome |
| --- | --- | --- |
| Identity resolution | Is there enough data to distinguish an identity within the served population? | Identify a specific identity, handle name collisions |
| Evidence and attribute validation | Are the source and content authentic, accurate, and acceptable? | Results of document checks, digital signatures, or authorized source lookups |
| Identity verification | Is the participating person the individual bound to the validated evidence? | Proof of evidence possession or appropriate comparison result |
| Linkage to existing account | Is this identity the one bound to the account before the incident? | Match with the originally verified record, with provenance and version |

Account linkage is a requirement of the recovery problem. It cannot be replaced by the requester stating “this is my account”.

```mermaid
flowchart TD
    A[Requester and claimed identity] --> B[Collect required evidence]
    B --> C[Check source, integrity, and attributes]
    C --> D[Verify link between requester and identity]
    D --> E[Match against pre-existing account link]
    E --> F[Evaluate current policy and risk]
    F --> G[Allow scoped recovery step]
    F --> H[Request supplement, review, or reject]
```

No step in the diagram implicitly creates a full-privilege session. The identity proofing result is an input to the recovery decision; binding a new credential, revoking old rights, and re-authentication are subsequent decisions.

## 3. Types of evidence commonly conflated

In casual communication, anything a user submits might be called “evidence”. In security design, it is necessary to specify what that information actually proves.

| Type of information | What it can support | Important limitations |
| --- | --- | --- |
| Accepted physical identity document | Identity attributes and issuing source | A photo alone does not prove the document is genuine or the sender is the owner |
| Cryptographically protected digital identity evidence | Source, integrity, and issuer-asserted attributes | Requires evaluating issuer, validity, presentation method, and holder binding |
| Pre-incident identity proofing record | Reference point linking identity to the account | Must know how the record was verified and whether it was altered without authorization |
| Usable passkey or authentication factor | Control over a credential already bound to the account | Does not implicitly prove real-world identity if the account never had that linkage |
| Established recovery code | Right to participate in a recovery branch per policy | It is a recovery secret, not an identity document; must be consumed properly |
| Control over email or phone number | Ability to receive responses on a specific channel | Channel may be hijacked, recycled, or recently changed |
| Transaction history, invoices, order IDs | Association with account activity when matched against internal sources | Screenshots and leaked info can be used by others |
| IP, cookies, or device fingerprints | Context and risk signals | Can be shared, copied, or altered; insufficient to verify identity alone |
| Name, date of birth, address, public info | Assists record lookup or conflict resolution | Knowing an attribute does not prove being the person with that attribute |
| Statements to support personnel | Explaining circumstances and routing support | A convincing story does not replace defined checks |

A document photo and a selfie typically serve two different parts of the same verification scheme. Do not count them as two independent evidence sources simply because there are two files.

Similarly, authenticating with a strong passkey may suffice for a credential management branch without asking for documents. Collecting extra identity data when unnecessary increases burden and the impact if data is exposed.

## 4. Evaluating strength by verifiability

Image resolution, number of document pages, or the official appearance of a document are not complete metrics. An evidence policy must evaluate at least the following dimensions:

- **Issuing source:** who makes the assertion, and is the issuance process trustworthy for this purpose?
- **Authenticity:** can forged or altered documents be detected by an appropriate method?
- **Accuracy:** can critical attributes be verified against an authorized source?
- **Presenter verification capability:** what mechanism links the participating person to the subject on the evidence?
- **Temporal suitability:** are the evidence, verification keys, and related information still accepted by policy?
- **Historical linkage:** how does the evidence help connect to the pre-incident account?
- **Compromise scope:** does it depend on a device, email, or provider suspected of being compromised?

NIST classifies evidence into `FAIR`, `STRONG`, and `SUPERIOR` under specific conditions; strength depends on both the issuance process and verification capability. Do not assign a level based solely on the document type name. See [NIST, Evidence Strength Requirements](https://pages.nist.gov/800-63-4/sp800-63a/proofing/#evidence-strength-requirements).

A chipped passport whose signature is verified through a proper trust chain differs from a photo of a passport page. Having the same document type name does not give both approaches the same forgery-detection capability.

**IAL** describes identity assurance; **AAL** describes authentication assurance. Submitting a document does not create an MFA authentication event, and MFA authentication does not prove real-world identity. If a product claims conformance to a specific level, all requirements of the corresponding process must be checked rather than relying on illustrative tables in this lesson.

## 5. Validating evidence and attributes

### 5.1. Separate data extraction from verification

OCR returning a name and document number only shows that the system read characters. It does not prove the document was issued by the right authority, is unaltered, or belongs to the sender.

Similarly, a readable QR code only indicates data exists in a certain format. If the content requires a digital signature or source lookup, those checks must be performed. Do not trust a URL or “verified” label embedded inside a user-uploaded image.

### 5.2. Choose methods suited to the evidence carrier

For physical documents, checking security features through appropriate technology or trained personnel may be needed. An overly blurry photo does not allow concluding a document is fake, nor is it sufficient for acceptance if mandatory features are missing.

For digital evidence, content protection mechanisms, keys or trust chains, issuing source, expiration, and status must be checked where required by the mechanism. A valid signature made with a key provided by the requester themselves creates no trust in the issuer.

If cross-checking attributes through another service, the source must be pre-identified, accessed over a protected channel, and authorized for the stated purpose. Do not assume a public search result is an authoritative verification source.

### 5.3. Record limitations of the result

Results should distinguish:

- Data read but not yet verified.
- Structure or certain document features checked.
- Source and integrity checked via a specific mechanism.
- Mandatory attributes cross-checked.
- Inconclusive due to insufficient quality, source error, or unsupported format.

A boolean `documentValid = true` easily misleads downstream services into assuming all of the above were completed.

### 5.4. Expired or reissued documents

Do not conflate “administratively expired” with “holding no informational value in any situation”. Policy must specify which documents are accepted, how older documents are handled, identifier number changes, and required verification sources.

If policy requires a current document and the user only has an old one, the outcome may require an alternative method or review. Staff must not arbitrarily relax rules because a photo looks familiar; nor should they delete historical linkage solely because a new document number differs from the old one.

## 6. Verifying the presenter and digital evidence

### 6.1. Genuine documents can be used by someone else

An attacker may possess a genuine scan from a data breach. Therefore, document validation and presenter verification must be recorded as separate outcomes.

In a facial image scheme, the system must identify where the reference photo comes from, whether quality is adequate, how the current sample is captured, and what spoofing-mitigation mechanisms exist. A match score is only the result of a comparison under a specific threshold and conditions.

Liveness or presentation attack detection can reduce certain types of spoofing, but provides no absolute guarantee against deepfakes, pipeline injection, or controlled devices. A “real person present” signal also does not prove that person is the account owner.

Do not build a naive image comparison and call the result complete identity verification. Select an evaluated method, define failure modes, and provide suitable support paths when users cannot complete it.

### 6.2. Digital signatures verify source, not every claim automatically

W3C notes that verifying a verifiable credential is not synonymous with determining all claims in it are true. A verifier must also apply trust rules to the issuer, subject, and content. See [W3C Verifiable Credentials Data Model v2.0](https://www.w3.org/TR/vc-data-model-2.0/#terminology).

For example, an issuer might be trusted to assert student status but not trusted to assert a legal national ID number. A validly signed credential from an issuer outside the accepted set does not meet policy merely because its technical format is valid.

The holder of a credential is not always the subject it describes. The presentation flow must verify holder binding or proper presentation authority, session freshness, and anti-replay measures per the protocol used. Do not infer these properties solely from a user possessing a file.

### 6.3. Do not funnel all users into one verification method

Devices lacking suitable cameras, lighting conditions, appearance changes, or documents unsupported by automation can yield inconclusive results. Evaluated alternative methods maintaining corresponding assurance are needed, not a bypass button.

A manual review step must have criteria, authorized personnel, and a decision trail. Routing to manual review does not turn missing checks into passes.

## 7. Linking to the pre-incident account

This is the most critical boundary when applying identity evidence to recovery.

### 7.1. Accounts with prior identity proofing

The system needs a previously established link, such as an internal identifier of the identity record or a stable subject from an accepted proofing service. The new result must be matched against that link under rules for handling legitimate changes.

In Mai's example, the new document photo and presenter verification result only provide inputs. The backend also needs to confirm the newly verified identity matches the record attached to the account before MFA loss.

NIST permits repeating identity proofing based on a previously proofed identity; accounts that have never been identity-proofed do not have a baseline to use reproofing as a recovery branch under this model. See [NIST SP 800-63B-4, Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-recovery).

### 7.2. Pseudonymous accounts or accounts without prior identity linkage

Suppose the account `mayxanh` only has an email and display name. Someone submitting a valid document bearing the name Nguyen Van An does not prove the account belongs to An, even if the current display name matches.

The process must rely on established recovery options or account-association evidence aligned with policy. Do not create a new identity link from claims made during recovery and then use that newly created link to conclude a match with the old account owner.

### 7.3. Organizational accounts

For enterprise accounts, HR sources or organizational identity governance may be part of a pre-established process. Correct organizational unit, employment status, approver, and delegation scope must be checked.

Public employee information or an email with a company logo is insufficient. The identity of a helpdesk caller and their authority to recover the account must be checked through a defined independent channel.

### 7.4. Handling name and document changes

Diacritics, name order, transliteration, or legal name changes can cause legitimate differences. Do not use a single string comparison to decide; nor should you strip diacritics, merge all similar records, and assume they are the same person.

Linkage should rely on managed identifiers along with necessary attributes. Remaining conflicts require a resolution process with evidence and history, without allowing the requester to directly edit the baseline record to force a match.

## 8. Combining evidence without blind score addition

Three screenshots taken from the same compromised mailbox do not become three independent sources. An invoice and an order confirmation email may stem from the same transaction and be accessed through the same stolen session.

Dependency relationships should be evaluated using these questions:

- Could the same attacker obtain all this evidence via a single source?
- Do the assertions originate from different entities yet rely on the same underlying source data?
- Is there evidence established before the incident that does not depend on the channel suspected of compromise?
- Does the new evidence merely repeat information self-asserted by the requester?
- Are there significant unresolved conflicts?

| Information set | Appropriate interpretation |
| --- | --- |
| Two scans of the same document | Two representations of one source, not two independent pieces of evidence |
| Document scan and selfie | Inputs for document validation and presenter verification; evaluate the overall scheme |
| Email and SMS received on the same lost phone | May share the same incident impact; do not treat as two separate security domains |
| New proofing result and pre-incident baseline record | Can support identity linkage if both source and matching mechanism are trustworthy |
| User-submitted invoice and server transaction data | Can verify content, though knowing a transaction may not suffice to replace MFA |
| Name, date of birth, and address | Attributes supporting resolution; should not be summed into account ownership |

An aggregate risk score can assist routing, but must not compensate for a missing mandatory condition. For instance, a familiar IP and long usage history do not make an invalid issuer signature valid.

Separate verification gates should be enforced: accepted source, sufficient validation, verified presenter, pre-existing account link, current context, and policy permission. Scores only assist inside a well-defined decision.

## 9. Evidence collection and evaluation workflow

### Step 1: Select the recovery branch before asking for data

Determine whether the account has a basis for reproofing, what permissions need recovery, and what other secure methods remain. If a backup passkey suffices for the current branch, do not force the user to submit documents by default.

### Step 2: Communicate minimum requirements

Explain accepted evidence types, required data, purpose, alternative options, and how to submit via official channels. Do not request passwords, recovery codes, or document photos in a support chat box not designed to handle them.

### Step 3: Create a case and request version

Bind collection to `recoveryCaseId`, requester session, purpose, expiration, and policy. Each change of evidence set requires a version so results from an old set are not misapplied to a new one.

### Step 4: Intake through a controlled channel

Verify upload permissions, file type and size, actual format, malicious content, and storage location. Unchecked documents must not be opened directly as trusted content on the main application origin.

### Step 5: Validation and verification

Invoke appropriate verification components, storing result references, method, timestamps, and limitations. Provider errors or unreadable photos are inconclusive outcomes, not automatic passes or automatic fraud.

### Step 6: Match against pre-existing linkage

Load the baseline record in its state prior to suspicious changes, verify provenance, and handle conflicts. Do not let data just added by the requester become the sole matching reference.

### Step 7: Finalize decision based on current state

Before approving, verify the case is not canceled, the evidence set and policy remain valid, results are not stale, and no account event has invalidated the decision. Late callbacks must not revive a closed case.

### Step 8: Grant the right next permission

If requirements are met, grant scoped permission for the approved credential rebinding step. Continue enforcing single-use tokens, session controls, notifications, and re-authentication per the recovery flow. Do not issue a full-privilege session based solely on an `identity_verified` label.

## 10. Recording result provenance

A decision-supporting result must clearly express what was checked. The example below contains no real photos, document numbers, or secrets:

```json
{
  "proofingResultId": "pr-204",
  "recoveryCaseId": "rc-81",
  "caseVersion": 4,
  "evidenceSetVersion": 2,
  "subjectReference": "identity-ref-26",
  "accountLinkReference": "established-link-18",
  "checks": {
    "sourceAccepted": "PASS",
    "evidenceValidation": "PASS",
    "requiredAttributes": "PASS",
    "applicantVerification": "PASS",
    "preExistingAccountLink": "PASS"
  },
  "providerReference": "provider-event-672",
  "methodProfile": "approved-reproofing-profile-v3",
  "policyVersion": "recovery-policy-v7",
  "verifiedAt": "2026-11-23T03:00:00Z",
  "decision": "ELIGIBLE_FOR_RESTRICTED_RECOVERY"
}
```

This is a backend-generated record after verifying trusted outcomes. The client must not send similar JSON to self-declare that checks passed.

A `providerReference` aids traceability but carries no authority on its own. The system must verify the result originated from the right provider via their protection mechanism, is bound to the right transaction, is not replayed, and did not have its subject swapped during mapping.

HMAC or digests can support integrity and correlation checks, but do not prove a document is genuine or the sender is the account owner. Hashing a fake photo only creates a stable identifier for that fake photo.

### Java pseudocode for mandatory conditions

```java
RecoveryDecision evaluate(
        TrustedProofingResult result,
        RecoveryCase currentCase,
        EstablishedIdentityLink originalLink,
        RecoveryPolicy policy,
        Instant now) {

    if (!currentCase.isOpenAt(now)
            || !result.matchesCaseAndEvidenceVersion(currentCase)) {
        return RecoveryDecision.restartRequired("STALE_CONTEXT");
    }

    if (!result.isFromAcceptedSource(policy)
            || !result.isFreshEnough(policy, now)) {
        return RecoveryDecision.moreEvidenceRequired("UNUSABLE_RESULT");
    }

    if (result.hasConfirmedIntegrityFailure()) {
        return RecoveryDecision.reject("EVIDENCE_INTEGRITY_FAILURE");
    }

    if (!result.requiredValidationPassed(policy)
            || !result.applicantVerificationPassed(policy)) {
        return RecoveryDecision.reviewRequired("PROOFING_INCOMPLETE");
    }

    if (!originalLink.wasEstablishedBeforeIncident(currentCase)
            || !result.matchesEstablishedIdentity(originalLink, policy)) {
        return RecoveryDecision.reviewRequired("ACCOUNT_LINK_UNRESOLVED");
    }

    return policy.decideRestrictedRecovery(currentCase, result, now);
}
```

This is Java-syntax pseudocode. `TrustedProofingResult` must be constructed by an adapter verifying provider outcomes or an authorized inspection component, not a DTO accepted directly from a request. The evaluation function does not perform OCR, signature checking, or biometric comparison itself.

When applying the decision, the backend must read the current state and record state transitions using transactions or appropriate versioning. A pre-computed `ELIGIBLE` result must not bypass a recovery cancellation occurring afterward.

## 11. Handling conflicts and inconclusive outcomes

| Situation | Initial interpretation | Handling direction |
| --- | --- | --- |
| Blurry, cropped, or unreadable photo | Insufficient quality to check | Guide resubmission of needed parts or use an alternative method |
| Provider returns no result | Error or unknown outcome | Wait/poll via server channel, keep permission restrictions intact |
| Name differs due to transliteration or valid change | Conflict requiring resolution | Match per policy and history; do not auto-merge accounts |
| Document number changed after reissuance | Potentially legitimate change | Check identity linkage and appropriate verification source |
| Confirmed content tampering detected | Integrity issue | Reject evidence and handle under anti-fraud workflow |
| Valid new identity cannot link to account | Ownership of old account unproven | Do not transfer rights; require appropriate recovery branch |
| Callback belongs to old evidence set | Context has changed | Do not apply to the new evidence set |
| User lacks accepted documents | Gap in current method | Switch to alternative method or controlled exception handling |

Do not turn every `INCONCLUSIVE` outcome into `REJECTED_FOR_FRAUD`. Misclassification both burdens legitimate users and distorts operational data.

Support staff need enough reason details to act, but should not be able to view or download all documents of every case. For high-risk decisions, separation of duties or additional approval may apply per policy. A note saying “verified by phone” does not replace mandatory checks.

## 12. Protecting evidence and personal data

Documents, facial photos, videos, and identity attributes can cause lasting harm if exposed. Collecting more does not always make recovery safer.

NIST requires privacy risk assessment, limiting data to what is necessary, and notice of collection purpose. Third-party retention and processing also fall within scope. See [NIST, General Privacy Requirements](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/#general-privacy-requirements).

### 12.1. Purposeful collection

Request only attributes the scheme needs for verification and account linkage. Clearly state which parts must be visible and which can be masked if allowed by policy and validation method. Do not instruct arbitrary masking of security features that the process must inspect.

Do not use recovery as a pretext to collect extra data for advertising or behavioral analytics outside the defined purpose. Consent to upload a photo does not automatically resolve all data-processing issues.

### 12.2. Storage and access

Separate document storage from logs and regular session data; encrypt in transit and at rest, and restrict access by role and case. View/download URLs, if issued, must be scoped and time-limited; do not send access URLs to analytics or public channels.

Previews, temporary files, OCR outputs, copies at providers, and backups also require policies. Deleting a reference row in the database does not mean data has disappeared everywhere.

Prefer keeping minimal results and necessary references when there is no reason to keep raw files. Retention periods must be defined by purpose, applicable requirements, and dispute-resolution needs; do not treat an illustrative number as a universal legal rule.

### 12.3. Logs and correlation identifiers

Audit logs should record check type, timestamp, reason code, policy version, and internal reference IDs. Do not log photos, videos, full document numbers, biometric templates, OTPs, recovery tokens, or session secrets.

Hashing an identifier number does not automatically make it anonymous, especially when the value space is guessable or linkable across sources. A pseudonymous reference still must be managed as data potentially linkable to an individual.

## 13. Anti-abuse and anti-fraud in the evidence channel

Threats to include in the threat model cover use of stolen documents, attribute tampering, proofing result replay, fake photo/video injection, helpdesk social engineering, and insider privilege abuse.

Controls must be placed at each point:

- **At intake:** rate, size, and frequency limits; malicious content scanning; preventing users from accessing another case's evidence.
- **At provider:** result authentication, transaction and subject binding, duplicate or late callback handling, never trusting a client `verified` field.
- **At decision:** checking evidence set, case version, account link, and current policy; never summing scores to bypass mandatory conditions.
- **At authorization:** short-lived grants scoped to the specific case and action; preventing one result from unlocking multiple unauthorized accounts.
- **At support:** access control, separation of duties where needed, and auditing of views, downloads, or decision overrides.

IP-only rate limiting can miss distributed attacks and impact users sharing networks. Appropriate limits are needed per case, account, source, and provider; do not lock an entire account based solely on an unverified public request.

Do not return details such as matching document numbers, original addresses, or existence of an identity record in public responses. The recovery flow must not become a personal-data lookup tool.

A suspicious request may justify keeping investigative trails within permitted limits, but is not a reason to retain all documents permanently by default or automatically broadcast full contents to multiple parties.

## 14. Three applied scenarios

### Scenario A: Mai has a pre-existing identity record

Mai loses all regular factors and enters the product's designed reproofing branch. The backend:

1. Identifies the case and pre-incident identity linkage.
2. Selects an appropriate evidence set, explaining how to submit and what data is needed.
3. Validates source, content, and presenter per the accepted scheme.
4. Matches the verified identity against the original account link.
5. Evaluates takeover indicators, conflicts, and current recovery state.
6. If passed, grants scoped permission to rebind a credential, then proceeds to session controls and re-authentication.

If the current email was recently changed by an attacker, Mai receiving a code at that email must not be treated as an independent basis to validate the entire case.

### Scenario B: An submits a document for a pseudonymous account

The account `mayxanh` was never linked to a real-world identity. An's document is verified as genuine and An is the person on the document, but the system still does not know whether An owns the `mayxanh` account.

The right outcome is to record the proven scope, maintain restrictions, and transition to an account-relationship verification method accepted by policy. Do not insert An's legal name into the profile and declare recovery successful.

### Scenario C: Valid document, wrong result source

A request sends a `providerReference` along with a “verified” status, but the callback is unauthenticated or mismatches any backend-created transaction. The system must not use that result to grant permissions, even if the data resembles a real provider response.

Results must be retrieved via a trusted channel or verified by the integrated mechanism. Only when source, content, and context are all valid should policy evaluation proceed.

## 15. Behavioral acceptance criteria

The following criteria are for future implementation and verification; they are not claims that any specific system has been tested:

1. An OCR-readable scan is not automatically treated as fully validated evidence.
2. A genuine document without presenter verification cannot complete recovery alone.
3. A person with a valid identity that cannot be linked to the old account is not granted account permissions.
4. Identity data newly added during recovery does not become the sole matching point for that same recovery.
5. Two document copies from the same source are not counted as two independent evidence domains.
6. Callbacks for another case, another subject, or an old evidence set are not applied.
7. Timeouts or inconclusive outcomes are not treated as success or confirmed fraud.
8. Replacing a document after checking invalidates applying the old result to the new content.
9. Staff unauthorized for a case cannot view documents by swapping IDs or reusing old URLs.
10. Successful identity proofing only grants the properly scoped recovery step; it does not issue a full-privilege session.
11. Case cancellation or mandatory policy changes before authorization are re-checked on the backend.
12. Logs and observability systems contain no recovery secrets or raw evidence data outside the designed scope.

A useful evidence record must allow explaining **which claim was checked, by what source and method, bound to which person and account, what conditions remain missing, and which next step the decision permits**. This clarity allows identity proofing to play its proper role in recovery without creating another account-takeover path or an unnecessary repository of personal data.
