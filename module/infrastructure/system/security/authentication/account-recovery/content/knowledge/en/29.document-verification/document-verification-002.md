# Document authenticity checks

## 1. Goal in the account recovery flow

When a user loses their password, MFA device, or passkey, some services may allow presenting an identity document as supplementary identity evidence. The first question of this step is: **does the presented document show signs of having been issued by a valid issuing authority, and has the data under inspection been altered?**

That is the goal of document authenticity checks. A clearly readable ID card image is not enough to answer this question. An attacker may hold a stolen image of a genuine document, an image with a swapped portrait, or a forged document crafted so that OCR still extracts text successfully.

In this lesson, "document" includes photographed physical documents and documents with electronic components appropriate to that document type. Mechanisms such as MRZ, signed QR codes, or NFC chips are only used when the specific document type, version, and issuing ecosystem support them.

After this lesson, learners can:

- Select layered checks instead of treating a single signal as proof that a document is genuine.
- Distinguish a failed check from an unverified or indeterminate state.
- Design verification outputs so the account recovery service can consume them safely.
- Explain why a genuine document alone is still not enough to re-grant access.

## 2. Four questions to keep separate

| Question | Example to clarify | What the outcome does not prove on its own |
| --- | --- | --- |
| Authenticity and integrity | Was the document forged, photo-swapped, or altered? | That the submitter is the document holder |
| Policy validity | Is the document expired, or reported lost or revoked by the issuer? | That an expired document is necessarily fake |
| Presenter | Is the person making the request the person to whom the document was issued? | That they own the target account |
| Account binding | Does the verified identity have a pre-existing trusted relationship with the account? | That the person is allowed to perform every sensitive change |

NIST distinguishes evidence validation from presenter verification. The first step evaluates the evidence; the next confirms the presenter is the person to whom the evidence was issued. This separation prevents using a document check outcome in place of the entire identity proofing process. [NIST SP 800-63A-4 — Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/)

For example, an account was registered only with an email address and has never had a verified identity binding. A requester presenting a genuine document whose name matches the display name does not establish a strong enough account link. Display names are usually user-chosen, and many people share the same name.

Therefore, a sound output of this step is "document evidence satisfies the selected validation method," accompanied by its limitations and relevant data. It is not yet a command to reset a password, remove MFA, or add a new passkey.

## 3. Threat scenarios

| Scenario | What could mislead the system | Control direction |
| --- | --- | --- |
| Full document forgery | Layout and content look plausible | Recognize exact template; check security features and issuer source where available |
| Altering one region of a genuine document | Most of the document remains intact | Evaluate tampering signals and cross-check regions sharing the same attribute |
| Using leaked images of a genuine document | The document may pass authenticity checks | Verify the presenter and account binding in separate steps |
| Submitting a screen photo or reprint | Image is sharp but does not prove possession of the original | Capture appropriately for the method and evaluate presentation-attack risk |
| Reading electronic data while ignoring signatures | Data has all fields, looking as if returned by a chip | Verify cryptography and trust chain per the exact protocol |
| Reusing a result from another request | Old result was previously accepted by a provider | Bind result to the specific request, capture attempt, and purpose |
| Submitting multiple variants to probe | Each failure leaks more rules | Rate-limit attempts, provide controlled feedback, and monitor abuse |

These scenarios explain why an OCR success rate or a single "document score" cannot adequately represent trust level.

## 4. Preparing evaluable evidence

### 4.1. Define supported document scope

Before asking users to take photos, the service needs a catalog of accepted documents: issuing authority or country, document type, template version, required sides, and corresponding inspection capabilities.

A document outside the catalog does not mean it is fake. It may belong to a new template, an unintegrated document type, or an issuer not yet supported by the provider. Such cases require an "unsupported" outcome or a pre-designed alternative method.

In particular, do not apply a passport template to an ID card, do not require every document to have an MRZ, and do not assume every QR code carries a digital signature.

### 4.2. Check quality before concluding fraud

Images must show all required areas: document edges, portrait photo, and fields relevant to the verification method. Blur, glare, cropped data, or extreme skew reduce the ability to evaluate.

A pipeline should separate two types of findings:

- **Insufficient quality:** unable to read or observe required features; the handling path is retake guidance.
- **Inconsistency signals:** data or structure does not match once a sufficiently clear image is available; the handling path is additional checks or manual review.

Do not turn a weak camera into an accusation of document forgery. At the same time, do not let insufficient-quality images proceed merely because the user has retried multiple times.

### 4.3. Protect intake processing

Uploaded files are untrusted input. Verify actual file type, enforce size and decoding resource limits, generate storage filenames server-side, process in isolated components, and store outside public paths. These defenses align with OWASP file upload guidance. [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)

For documents used in fraud assessment, preserve clear provenance between the captured original and derivatives used for viewing or OCR. If the pipeline crops, rotates, or compresses images, record the transformations; do not let a transformed copy become the "original" without an audit trail. A secure viewer for staff can use derivatives while originals are preserved under separate access and retention policies.

A hash helps detect whether a file changed inside the system, but does not prove the image depicts a genuine document. A forged image also has a valid hash.

## 5. Layers of authenticity checks

### 5.1. Structural and document template layer

After identifying the correct document family and version, the system can compare:

- Presence and relative placement of required information fields.
- Format of document number, issuer code, or date fields per the supported template.
- Logical relationships among issue date, expiration date, and other attributes per that document type's rules.
- Consistency across front side, back side, and multiple captures within the same evidence set.

These checks catch documents that deviate from known templates, but do not produce cryptographic proof of the issuer. Correct formatting is supporting evidence, not a final verdict.

Do not apply heuristic rules like "all cards must use the same font" without accounting for template versions. Old versions, new versions, and reissued documents can legitimately differ.

### 5.2. Data and consistency layer

OCR converts images into machine-readable data. The system then cross-checks attributes appearing in multiple places, such as the document number in the visual zone versus the machine-readable zone, if the document type supports both.

The MRZ is a machine-readable zone commonly found on travel documents. Check digits in the MRZ help detect certain data entry or reading errors. They are not digital signatures: being able to recompute a check digit does not prove an authority issued the document.

When discrepancies occur, retain both extracted values, their sources, and appropriate confidence levels in the assessment record. For example, misreading `O` vs `0` may stem from image quality. Never silently edit data until all zones "match," and then treat the manufactured match as authenticity evidence.

Normalizing names, Vietnamese diacritics, or date representations also requires clear rules. Normalization serves comparison, while original values must still be preserved within allowed retention scope.

### 5.3. Physical features and tampering signal layer

Depending on the document and capture method, security printing features, background patterns, portrait region, data fields, and signs of editing can be assessed. Signals like abnormal edges or uneven detail must be interpreted in the context of capture, compression, and image processing.

Standard RGB photos have limits. They do not inherently reveal features visible only under UV, infrared, or tactile inspection. A single static photo is also not always enough to assess optically variable features that change with viewing angle. If a method cannot observe a feature, the output must reflect that limitation.

NIST describes evidence validation methods including visual or physical inspection by trained personnel, suitable automated technologies, and cryptographic verification for digital evidence. Methods with different observability capabilities should not be treated as equivalent in all cases. [NIST SP 800-63A-4 — Evidence Validation](https://pages.nist.gov/800-63-4/sp800-63a.html#evidence-validation)

If machine learning models are used, their scores must be interpreted under evaluated conditions: document type, device, image quality, and target use case. A high score does not mean the probability of a genuine document equals that exact number unless calibration supports that interpretation.

### 5.4. QR code or signed data layer

Successfully reading a QR code only proves the decoder could read its payload. Distinguish:

| QR content | What can be done | What cannot yet be concluded |
| --- | --- | --- |
| Plain text or attributes | Extract and compare data | That the content was created by the issuer |
| URL | Handle per allowlisted source policy | That the website in the code is a trusted verification source |
| Signed data object per supported protocol | Verify signature, signer, signed scope, and trust chain | That the submitter is the holder or holds the original physical document |

For signed data, the verifier must validate the exact signed structure and a trusted issuer key. A signature that verifies against a public key attached by the submitter does not establish trust in the issuer.

Only attributes covered by a valid signature benefit from that protection. If a QR code signs the document number and date of birth but not the portrait photo, one cannot generalize that the signature validated the photo displayed outside the code.

Do not automatically open or fetch arbitrary URLs extracted from QR codes on the server side. Issuer lookup channels must be trusted and pre-configured; input documents must not dictate where the server sends sensitive data.

### 5.5. NFC chip and cryptographic verification layer

For electronic passports in the ICAO ecosystem, reading the chip must be distinguished from verifying chip data. Passive Authentication checks signatures and data integrity; additional mechanisms such as Active Authentication or Chip Authentication, when supported and properly verified, further address chip substitution or cloning risks. ICAO also requires interpreting results in relation to the physical document presented. [ICAO — ePassport Validation Roadmap: System Requirements](https://www.icao.int/icao-pkd/epassport-validation-roadmap-tool-system-requirements)

At the integration design level, the verifier must clearly surface:

1. Which data groups were read and which are protected by the signed object.
2. Whether the data hashes match the signed information.
3. Whether the signature is valid and a trust path to the issuing authority is established.
4. Which additional chip checks are supported, performed, and passed.
5. Whether the electronic data is consistent with the physical document under evaluation.

Certificate details, key lifecycles, and algorithms must be handled by a protocol-compliant implementation. Do not apply generic TLS certificate validation rules to every type of electronic document certificate.

Failure to read NFC may result from a chipless document, a damaged chip, an unsupported device, or a communication error. That state differs from having read all data and confirmed an invalid signature. Both situations should not be collapsed into a single `nfcFailed` flag.

### 5.6. Issuer source and document status lookup layer

If an authorized integration channel exists, the service may verify attributes or document status via a trusted issuer source. That source's response must be interpreted accurately.

"Such a document number exists in the database" does not prove the submitted image is an unaltered document. "Matching data" also does not prove the submitter is authorized to use that data. Conversely, failing to look up due to infrastructure error does not mean the document number does not exist.

Do not assume every country or issuing authority provides an application API. When lookup capability is unavailable, the output must explicitly state which check was not performed; never fabricate a passing result.

An expired document can still be genuine. Whether it is accepted as evidence depends on the published policy for the use case. A document reported lost or revoked raises a different question and may render the evidence unsuitable for the current flow.

## 6. Representing outcomes without losing meaning

Each check should have an explicit status rather than just `true/false`:

| Status | Meaning | Pitfall to avoid |
| --- | --- | --- |
| `PASS` | Check ran and met its criteria | Concluding the entire case passes |
| `FAIL` | Check was runnable and determined failure | Using high scores elsewhere to mask a mandatory failure |
| `INDETERMINATE` | Insufficient data or conditions to conclude | Turning timeouts into `PASS` |
| `NOT_SUPPORTED` | Method or document type is unsupported | Treating as a fraud `FAIL` or auto-passing |
| `NOT_PERFORMED` | Check was not run | Mistaking for "no issues found" |

Check applicability should live in a dedicated policy. A valid chipless document may follow an approved route without NFC. However, a route requiring a chip signature cannot pass simply because the reader skipped that step.

The aggregated output should preserve per-layer outcomes, reason codes, method, and policy version. A single `authenticityScore = 0.98` cannot express that a signature failed, a check was skipped, or the document type was out of scope.

### Example internal result

This is an illustrative structure, not a mandatory schema from any vendor:

```json
{
  "recoveryRequestId": "rr_example",
  "captureId": "cap_example",
  "artifactRef": "private_artifact_example",
  "artifactVersion": 1,
  "providerTransactionId": "txn_example",
  "policyVersion": "doc-policy-example-v1",
  "documentProfile": "supported-electronic-passport",
  "checks": {
    "captureQuality": "PASS",
    "templateConsistency": "PASS",
    "dataConsistency": "PASS",
    "signedDataIntegrity": "PASS",
    "issuerTrust": "PASS",
    "chipAntiCloning": "NOT_SUPPORTED",
    "issuerStatusLookup": "NOT_PERFORMED"
  },
  "documentDecision": "CONTINUE_WITH_LIMITATIONS",
  "reasonCodes": ["CHIP_ANTI_CLONING_UNAVAILABLE"],
  "nextStage": "HOLDER_AND_ACCOUNT_BINDING"
}
```

This outcome is valid only if the selected route permits the recorded limitations. For a route requiring chip anti-cloning, the same input must lead to rerouting or ineligibility rather than `CONTINUE_WITH_LIMITATIONS`.

This information belongs to an internal access-controlled record. It is not a token that the client can resend to prove verification succeeded.

## 7. Integrating document checks into the recovery decision

A reference flow can be organized as follows:

```mermaid
flowchart TD
    A[Open recovery request] --> B[Capture evidence set bound to request]
    B --> C{Sufficient quality and within supported scope?}
    C -- Insufficient quality --> D[Guide retake within limits]
    C -- Unsupported --> E[Approved alternative route]
    C -- Yes --> F[Run route-specific authenticity checks]
    F --> G{Mandatory check outcomes}
    G -- Fail --> H[Reject evidence or escalate to specialist]
    G -- Indeterminate --> I[Hold for processing or manual review]
    G -- Pass --> J[Verify presenter and account binding]
    J --> K[Evaluate recovery risk and granted permissions]
```

This is a design suggestion for a recovery system, not a claim that a standard mandates these exact diagram states.

### 7.1. Binding evidence to the exact request

The server creates the recovery request, capture attempt, and verification transaction. Provider results must bind server-side to those identifiers, along with input document version and allowed validity window.

When receiving a callback or polling results, the system needs to:

- Authenticate the result source per the provider's protocol.
- Match transaction, request, evidence set, and intended purpose.
- Verify the request is still open and has not been superseded, cancelled, or consumed.
- Handle duplicate events idempotently; stale results must not overwrite newer decisions.
- Never accept `documentPassed=true` from the browser as evidence.

Binding `captureId` helps manage the capture attempt, but does not prove an image was newly taken. Replay resistance and capture-channel injection protection must be assessed separately per method.

### 7.2. Illustrative decision rules

The following pseudocode only describes advancing to the next stage, without granting recovery privileges:

```text
evaluateDocumentStage(request, evidence, result, route):
    require authenticatedServerSideResult(result)
    require result.matches(request, evidence, route.policyVersion)
    require request.isOpenAndResultIsFresh()

    if result.captureQuality != PASS:
        return RESUBMIT_OR_REVIEW_WITHIN_LIMITS

    if not route.supports(result.documentProfile):
        return APPROVED_ALTERNATIVE_ROUTE

    for check in route.mandatoryChecks:
        status = result.checks.getOrDefault(check, NOT_PERFORMED)

        if status == FAIL:
            return REJECT_EVIDENCE_OR_SPECIALIST_REVIEW

        if status != PASS:
            return PENDING_OR_APPROVED_ALTERNATIVE_ROUTE

    if result.hasUnresolvedSuspiciousSignals():
        return SPECIALIST_REVIEW

    return CONTINUE_TO_HOLDER_AND_ACCOUNT_BINDING
```

The freshness check here must rely on server-managed transaction data and policy deadlines. It must never trust client-reported timestamps alone.

A failed mandatory condition must not be turned into a pass by averaging with high OCR or image quality scores. Likewise, provider timeouts must remain indeterminate; do not add a branch that auto-skips conditions to boost completion rates.

### 7.3. Grant permissions only after the full recovery decision

Only after completing all remaining steps does the system decide whether to allow resetting a password, enrolling a new factor, or revoking old factors. Stage-progression permissions and account-modification permissions must remain distinct.

If a temporary recovery grant is issued, it should be scoped to action, account, expiration, and single use; consumption must be atomically controlled. OWASP also recommends time-limited, single-use password reset tokens. When extending this model to document-verified flows, additionally bind the grant to the server-approved recovery decision. [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

Upon successful recovery, policies for handling sessions, refresh tokens, and lost or suspected-compromised factors must be enforced at completion. A `PASS` document outcome alone must never automatically open a full login session.

## 8. Manual review and abuse prevention

Manual review is appropriate when a document is hard to evaluate, has discrepancies needing explanation, or is unsupported by automated routes. It requires trained personnel, accurate reference material per document type, and recorded decision rationales.

Agents should not have an "override all errors" button lacking authorization checks and audit trails. Confirmed cryptographic check failures must be distinguished from missing trust anchors, read errors, or implementation bugs. If proceeding is necessary, resolve the root cause or use an approved alternative evidence route; never alter check history to `PASS`.

To reduce probing and overload:

- Limit capture attempts and verification requests across appropriate dimensions such as recovery request, access source, and device signals.
- Control repeated attempts without making it easy for a stranger to lock a victim's account simply by submitting bad documents.
- Tell users how to fix quality issues, without disclosing exact thresholds or fraud-detection features.
- Provide a support route for users unable to use automated methods, with an independently assessed assurance level.

Failure of the current evidence set does not automatically justify permanently locking the account. The goal is to block unauthorized access grants while avoiding turning the recovery endpoint into a denial-of-service vector.

## 9. Sensitive data and explainability

Documents often contain data that can be abused for impersonation. Check design must clearly define who may view original images, who only needs conclusions, how long data is retained, and whether deletion includes derivatives and copies at providers.

Operational logs should prefer opaque case identifiers, statuses, reason codes, and check-suite versions. Do not log full images, ID numbers, OCR contents, or payloads containing personal data in standard logs. Hashes or pseudonyms of data can still enable linkage and must be protected accordingly.

For decisions, the system must be able to answer: which route ran, which mandatory checks passed, which checks did not run, who reviewed exceptions, and which recovery request used the result. Explainability does not require copying all sensitive data into every observability system.

## 10. Applied scenarios

### Scenario A — Accurate OCR, portrait replaced

An attacker submits a card whose document number and date of birth remain intact, while the portrait area has been swapped. OCR and structural checks may pass. Relying solely on those two layers misses the portrait integrity question.

The response is to evaluate tampering signals and cross-check against authenticated issuer sources or electronic components if available. Even if no tampering is detected, presenter verification must still run in a separate step.

### Scenario B — Readable QR, unverified signature

The application reads the name and document number from a QR code and sees they match the printed text. Both areas can originate from the same forged content, so matching only proves internal consistency.

The response is to preserve the proper conclusion level. If the route requires signed data, verify the signature per the supported protocol. If the QR contains only plain text, do not assign it the trust of a digital signature.

### Scenario C — Authentic chip data, victim's document image

A data set with a verified issuer still does not prove the requester has rights to the account. Without presenter verification or account binding evidence, the recovery decision remains ineligible.

The response is to feed the document result into the overall case and keep missing steps enforced. Never grant an MFA bypass from a successful document validation alone.

### Scenario D — Provider fails to return a result

The user submitted sufficiently clear images, but the verification service is experiencing an outage. Receiving a timeout provides neither evidence of a fake document nor evidence of a valid one.

The response is to hold in pending state, perform controlled retries, or route to an approved fallback. Never issue temporary recovery privileges just to close requests quickly.

### Scenario E — Genuine expired document

A document may be unaltered yet fail to satisfy the recovery route's validity-period policy. This is the difference between authenticity and acceptance criteria.

The response is to record the accurate reason, request qualifying evidence, or use a permitted exception route. Never label expiration as "forged document."

## 11. Principles to remember

- OCR, checksums, and template similarity provide useful signals, but do not replace issuer-source and integrity verification.
- Successfully reading a QR code or chip differs from verifying data signed by a trusted issuer.
- Conclusions must reflect executed checks, supported scope, and remaining limitations.
- Results must bind to the exact evidence and recovery request; infrastructure errors must never turn into passing outcomes.
- A genuine document is only one piece of evidence. Presenter verification, account binding, and authorization decisions must all complete before changing passwords, MFA, passkeys, or sessions.