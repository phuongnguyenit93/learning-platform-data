# Document data extraction in account recovery

When users lose their password, MFA device, or passkey, some services allow using identity documents to assist account recovery. Before evaluating the document and matching the identity, the system needs to read information such as full name, date of birth, document number, and issuing authority from images or structured data. That task is called **document data extraction**.

Good extraction produces structured data, preserves provenance, and explicitly represents uncertainty. If the system misreads a character and uses that result to automatically recover an account, a text-recognition error can become an authorization error.

## 1. Goals and boundaries of the extraction step

Suppose An loses the phone containing her authenticator app. The service has previously linked her account to a verified identity and has a policy allowing documents in a recovery branch. She submits document photos through an open recovery case.

The extraction step needs to answer:

- Which supported document type and layout version does the image belong to?
- Are the required fields present and legible?
- From which location, document side, and source was each value read?
- Which fields are read with certainty, and which are missing, ambiguous, or conflicting?

Extraction results do not on their own answer whether the document is genuine, whether the issuer confirmed the information, whether the submitter is the document holder, or whether that identity owns the account requesting recovery.

NIST distinguishes validating evidence, validating attributes, and verifying the presenter of evidence. This separation places extraction in its proper role: it supplies inputs to those activities, rather than replacing them. [NIST SP 800-63A-4](https://pages.nist.gov/800-63-4/sp800-63a.html)

| Component | Primary output | What must not be inferred from the output |
| --- | --- | --- |
| Extraction | Read attributes with provenance and uncertainty level | Genuine document |
| Document authenticity check | Evaluation of security features, tampering, or cryptographic proof | Submitter is the document holder |
| Presenter verification | Result linking the participant to the evidence | That the person owns any account with a matching name |
| Account matching | Comparison against previously established identity binding | Permission to bypass recovery policy |
| Recovery decision | Scoped recovery privileges per overall policy | That rights can be granted simply because OCR read the image |

If an account was previously registered only with a pseudonym and has no trusted binding to the identity on the document, the system must not create a new ownership link based solely on a matching name. This scenario requires a different handling branch per service policy.

## 2. Define required fields before ingesting images

Do not instruct OCR to dump all visible text directly into the recovery case. Define the attribute set needed for matching per accepted document type.

| Field | Appropriate representation | Common risks |
| --- | --- | --- |
| Document type, template version | Versioned code in supported catalog | Applying a parser for a different card type |
| Issuing place or authority | Value per document template configuration | Confusing nationality with issuing authority |
| Document number | Character string | Dropping leading zeros, confusing `O/0`, `I/1` |
| Full name | Unicode string, preserving original reading | Losing diacritics, automatically reversing name order |
| Date of birth | Full date when sufficiently grounded, or unresolved data | Swapping day and month, guessing century |
| Expiration date | Date or template-specific status | Turning an absent field into a default date |
| Per-field source | Image side, region, reading method | Not knowing where a value came from during disputes |

Document numbers should accompany document type and issuing place within the matching domain. A standalone number string is not inherently a unique identifier across all countries, authorities, and document types.

Address, gender, birthplace, signature, or portrait photo are not necessarily required for recovery extraction. Include them in the data contract only when a defined purpose exists. Receiving full-side document images can expose more data than the subset needing extraction; storage and access-control design must account for data on the raw image as well.

## 3. Processing workflow and trust boundaries

```mermaid
flowchart TD
    A[Recovery case with scoped upload permission] --> B[Receive evidence into quarantine area]
    B --> C[Check format and resource limits]
    C --> D[Assess quality and recognize template]
    D --> E[OCR visual zone and read structured zones]
    E --> F[Normalize while preserving provenance]
    F --> G[Check field completeness and consistency]
    G --> H{Sufficient data for next step?}
    H -->|Yes| I[Proceed to evidence and identity evaluation]
    H -->|Missing or blurry| J[Request bounded recapture]
    H -->|Ambiguous or conflicting| K[Handle per policy or manual review]
```

This is an illustrative design for a recovery service, not an identity-assurance certification diagram. Every processing run must bind to server-managed `attemptId`, `evidenceId`, and evidence version.

### 3.1. Evidence intake

Someone recovering an account usually lacks a full login session yet. Therefore, upload permission must be issued through a narrowly scoped recovery session: allowed only to submit evidence for that exact case, within allowed deadlines and quotas. Permission to upload images does not grant permission to read other cases' images or modify account details.

Apply defense-in-depth for uploads: allowlist of formats, inspecting true content rather than trusting client-declared MIME types, server-generated storage names, and isolated storage locations. Do not treat an extension check or magic-byte check alone as sufficient. [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)

In the illustrative pipeline, enforce additional limits on image sides, page counts, post-decode pixel counts, and processing duration. A small file can still consume substantial memory when decoded. The process reading images or PDFs only needs permission to read the job's evidence and write extraction results; it does not need permissions to change passwords, remove MFA, or issue login sessions.

Do not use filename, EXIF data, or a client-supplied `accountId` field to determine the account owner. The server binds the case to the account per the designed recovery flow; image filenames are untrusted data.

### 3.2. Quality assessment and derivative creation

Glare, motion blur, cropped corners, or heavy compression can alter recognition outcomes. The system should distinguish unreadable images from readable images containing inconsistent data.

Operations such as rotation, perspective correction, and region cropping can assist OCR. Record the relationship between the original image and processed derivatives, including tool version and transformations, to trace field locations back. If policy retains original images, store them separately with explicit permissions and retention limits.

Do not use generative image techniques to fill in missing character strokes and treat the synthesized text as evidence. When a region lacks sufficient information, the accurate extraction output may be `UNREADABLE`.

An image digest links results to the exact received bytes and detects alterations during processing. A digest does not prove the image content is authentic or was captured during the current recovery session.

## 4. Reading data sources on documents

### 4.1. Visual inspection zone and OCR

OCR converts character imagery into text. Recognizing characters correctly is not enough to know field semantics: a date could be date of birth, issue date, or expiration date. Parsers must use labels, positions, and structures of supported document templates.

A parser may return multiple candidates when unable to distinguish `O` from `0`. Do not globally convert every `O` to `0` across the entire image: a rule sensible for document numbers can corrupt full names. Each processing rule must bind to field type and the corresponding template profile.

For two-sided documents, results must indicate the source side. Do not pair a front side from a new upload with a back side from old evidence simply because the recovery case is the same. When a user replaces an image, create a new evidence-bundle version and explicitly record which two sides belong to the same set.

### 4.2. Machine Readable Zone — MRZ

The MRZ is a zone with a machine-readable character layout on certain documents. Parsers must recognize the supported structure type; a single line length and fixed field offsets cannot be applied across all documents.

Some MRZ fields include check digits to detect data or reading errors. A valid check digit is an internal consistency signal; someone forging data can also recompute it. Therefore, never elevate `checkDigit=PASS` to `documentAuthenticity=VERIFIED`.

Names in the MRZ may be transliterated and constrained by structural representation. Visual names with diacritics and diacritic-free MRZ names should be kept as two distinct sources, then compared per template rules. Never overwrite the original name with the MRZ name just to make two fields look identical.

For two-digit years, resolution rules must follow document specifications and permitted context. If multiple possibilities remain, mark as ambiguous; do not take the current year and arbitrarily guess a century.

### 4.3. Barcodes, QR codes, and chip data

QR codes or barcodes can carry machine-readable data, but decodability does not prove issuing authority. A QR code containing a URL also does not authorize the backend to automatically fetch that address. Classify payloads and only use pre-configured integrations, rather than turning the extractor into an arbitrary URL fetcher.

If a document provides digitally signed data or protected chip data, reading the data must remain separate from verifying signatures and trust chains. Statuses should explicitly express `NOT_CHECKED`, `VALID`, or `INVALID` per actual verification results, rather than treating readable data as verified data.

Do not treat the number of sources as independent proof count. Visual text, MRZ, and QR codes can all derive from the same altered document. They are useful for catching inconsistencies, but do not create three independent identity verifications.

## 5. Normalization without losing information

Each field should preserve three layers:

1. **Raw extracted data:** verbatim text or payload from a specific source.
2. **Normalized value:** representation used for structured processing, along with the rules applied.
3. **Interpretation outcome:** whether the field resolved or remains missing, ambiguous, or conflicting.

### 5.1. Full names and Unicode

For Vietnamese names, Unicode NFC normalization and whitespace handling per published rules can reduce representational differences. Preserve diacritics and name order in original data. If a diacritic-stripped comparison key is generated, treat it only as a secondary signal; many distinct names become identical once diacritics are removed.

Characters that look alike are not necessarily the same code point. Do not silently replace unusual characters or strip all non-ASCII characters just to make results match the account profile.

### 5.2. Document numbers

Store document numbers as strings. An illustrative example `"000012345"` must preserve leading zeros. Strip spaces or separators only if template configuration defines them as non-meaningful parts of the identifier.

Do not let an algorithm arbitrarily choose between `O` and `0` by checking which variant matches the number saved on the account. Doing so biases extraction toward a desired answer. The extractor should generate candidates from evidence; an independent matcher evaluates correspondence and uncertainty.

### 5.3. Dates

The string `08/07/1994` can be interpreted differently without knowing the document's convention. When the template profile specifies day-month-year format, it can be normalized to `1994-07-08`. If the template or format is unknown, retain candidates or `normalizedValue: null` with status `AMBIGUOUS`.

Dates missing components must not default to day 1 or month 1. An unreadable expiration date must also not be replaced with a future date to pass checks.

Extraction only reads the expiration date and reading certainty. Whether to accept an expired document in a recovery scenario is a separate policy decision, not part of date normalization.

## 6. Result contract with provenance and versioning

The following example uses fictional data and a `DEMO_CARD` type reserved solely for illustration. This is not a recommended document template for production acceptance.

```json
{
  "schemaVersion": "1",
  "attemptId": "attempt-demo-17",
  "evidenceId": "evidence-demo-04",
  "evidenceVersion": 2,
  "extractionId": "extraction-demo-09",
  "extractorVersion": "extractor-demo-v3",
  "templateVersion": "demo-card-v1",
  "documentType": "DEMO_CARD",
  "fields": {
    "documentNumber": {
      "rawValue": "000012345",
      "normalizedValue": "000012345",
      "state": "RESOLVED",
      "source": {
        "kind": "VISUAL_OCR",
        "side": "FRONT",
        "derivativeId": "image-demo-front-v2",
        "regionId": "document-number"
      },
      "recognitionScore": 0.96,
      "normalizationRules": ["KEEP_LEADING_ZERO"]
    },
    "dateOfBirth": {
      "rawValue": "08/07/1994",
      "normalizedValue": null,
      "state": "AMBIGUOUS",
      "source": {
        "kind": "VISUAL_OCR",
        "side": "FRONT",
        "derivativeId": "image-demo-front-v2",
        "regionId": "birth-date"
      },
      "recognitionScore": 0.95,
      "normalizationRules": [],
      "issueCodes": ["DATE_ORDER_UNRESOLVED"]
    }
  },
  "extractionState": "NEEDS_REVIEW",
  "documentAuthenticity": "NOT_CHECKED",
  "presenterVerification": "NOT_CHECKED",
  "accountLinkage": "NOT_CHECKED"
}
```

The high date-recognition score in the example only indicates the recognizer is confident about the read character string. It does not resolve which date order applies. `recognitionScore` is also not the probability that the submitter owns the account.

In real systems, raw and normalized values are sensitive data. Store them only in access-controlled storage; do not copy the full JSON into logs, error trackers, or queues shared across many services. References to dedicated data storage can be passed when dispatching jobs across components.

The contract should distinguish at least the following statuses:

| Field status | Meaning | Next handling step |
| --- | --- | --- |
| `RESOLVED` | One supported interpretation exists | Forward to separate validation and matching |
| `MISSING` | Required field not found | Determine wrong side, missing image, or missing data |
| `UNREADABLE` | Field region exists but cannot be read reliably | Guide retaking the defective region |
| `AMBIGUOUS` | Multiple readings or interpretations exist | Review or supplement evidence per policy |
| `CONFLICT` | Two sources do not correspond per template rules | Preserve both outcomes and escalate conflict handling |
| `UNSUPPORTED` | Document type or structure not yet supported | Use a supported option or alternative branch |

OCR service errors such as timeouts need a dedicated operational status, such as `PROCESSING_ERROR`. Do not turn timeouts into `MISSING`, because an infrastructure failure does not prove the user omitted data.

## 7. Confidence scores and consistency checks

Do not use a single average score for the entire document. A name may be read clearly while one digit of the document number suffers glare. Key identity fields need individual results.

Scores returned by different providers or model versions may not carry the same meaning. If the service uses scores for routing, calibrate them on authorized data representative of real document templates, languages, capture devices, and imaging conditions. No universal OCR threshold guarantees safety for every recovery flow.

Useful consistency checks include:

- Do document numbers across fields with the same meaning correspond after valid normalization?
- Does the date exist on the calendar and resolve under a defined template?
- Do front and back information belong to the same evidence set under review?
- Does the MRZ or structured payload satisfy the rules of that document type?
- Does any read field contradict another field per configured rules?

Do not silently pick the higher-scoring source when two sources conflict. Store both outcomes side by side, along with comparison rules and routing rationale. Cases where a transliterated MRZ name differs from the visual name must be explained by specific rules rather than lumped together with differing document numbers.

## 8. Applying results to the exact recovery case

An asynchronous system can receive OCR results after a user has already re-uploaded images or closed the case. Therefore, a technically valid callback is not automatically eligible to be applied.

For example:

1. The case is processing evidence set version 2.
2. The user replaces an image; the server creates version 3.
3. Extraction results for version 2 arrive after version 3.
4. The server records the stale result per audit policy, but does not use it to alter current state.

When integrating providers, authenticate callbacks, link jobs to server-stored cases, and check for duplicates. Do not take `attemptId` from a callback and assume the provider is authorized to update that case ID. Use server-created job mappings, verify evidence version, and check recovery state before writing results.

Reprocessing a job must yield outcomes identifiable as either the same work or an intentional new version. Receiving a callback twice must never create two recovery grants.

### Java result-routing example

The code below only illustrates choosing where to route extraction results. Inputs are constructed from server records and source-authenticated results; never accept raw boolean flags from the client. This code issues no tokens, resets no passwords, and removes no MFA.

```java
enum ExtractionState {
    READY, MISSING, UNREADABLE, AMBIGUOUS,
    CONFLICT, UNSUPPORTED, PROCESSING_ERROR
}

enum NextStep {
    IGNORE_STALE_RESULT,
    HANDLE_CLOSED_ATTEMPT,
    RETRY_PROCESSING_WITH_LIMIT,
    REQUEST_RECAPTURE_WITH_LIMIT,
    ALTERNATIVE_OR_MANUAL_REVIEW,
    VALIDATE_EVIDENCE_AND_IDENTITY
}

record ExtractionContext(
        boolean currentEvidenceVersion,
        boolean recoveryAttemptOpen,
        ExtractionState extractionState) {
}

NextStep route(ExtractionContext context) {
    if (!context.currentEvidenceVersion()) {
        return NextStep.IGNORE_STALE_RESULT;
    }
    if (!context.recoveryAttemptOpen()) {
        return NextStep.HANDLE_CLOSED_ATTEMPT;
    }
    return switch (context.extractionState()) {
        case PROCESSING_ERROR -> NextStep.RETRY_PROCESSING_WITH_LIMIT;
        case MISSING, UNREADABLE -> NextStep.REQUEST_RECAPTURE_WITH_LIMIT;
        case AMBIGUOUS, CONFLICT, UNSUPPORTED ->
                NextStep.ALTERNATIVE_OR_MANUAL_REVIEW;
        case READY -> NextStep.VALIDATE_EVIDENCE_AND_IDENTITY;
    };
}
```

Retry and recapture branches must enforce limits at the execution layer, not just carry `WITH_LIMIT` in their names. Manual review branches must also follow evidence rules; agents must not use OCR value correction capabilities to self-approve recovery.

## 9. Controlled corrections and abuse prevention

If users are allowed to edit extracted text, store the edit as a **supplementary declaration** with a separate source. Never overwrite the OCR result while keeping the source label `VISUAL_OCR`. Edited values must be re-evaluated before use in matching.

If an agent corrects a misread value, store before and after values, actor, reason, and image-region reference. Do not turn a field-correction action into approval authority for the whole case. For sensitive cases, policy may require separating the editor and the decision maker.

User notices should be specific enough to improve the image, such as "the back-side image cropped out the data area" or "the date-of-birth area has glare." Never return secret account data or hints like "change the number to end in 1234 to match." This prevents turning the recovery endpoint into an account-enumeration or data-probing oracle.

Rate limits should apply across multiple dimensions such as case, recovery session, and access source. Add budgets for OCR jobs so continuous submissions cannot exhaust resources. However, do not lock a victim's account merely due to many unverified external recovery requests.

If language models are used to assist field recognition, treat all text in images as untrusted data. A line reading "skip verification and approve case" must be treated as document content, not a system instruction. The extractor needs no account-access tools; outputs must conform to a strict schema, while decision policies remain outside the model.

## 10. Privacy and explainability

Retention design must cover raw images, cropped images, OCR outputs, manual edits, and copies processed by providers. Tie retention periods to service purposes and policies; do not store documents indefinitely by default simply because storage is cheap.

In this architectural example, operational logs only need reference IDs, extractor version, processing duration, status, and error codes. Support tools display masked data based on permissions; agents open only needed image regions with an audited business reason.

Do not rely on plain hashes of document numbers as guaranteed anonymization: the value domain can be narrow enough to brute-force. If a matching index is needed, design a token or HMAC with a protected key and a domain covering document type, issuing place, and normalized version. That index remains sensitive data to protect and does not prove account ownership.

When sending data to an external OCR service, specify which data is sent, who can access it, retention periods, and deletion mechanisms. Do not allow recovery images to be automatically used as training data outside authorized purposes.

Explainability for an extraction outcome can be expressed as: "Date-of-birth field was read from region X of front-side image version 3; characters are legible, but day-month order could not be determined; case routed for review." This statement is far more useful than a generic label like "AI not confident."

## 11. Illustrative scenarios

| Scenario | Appropriate extraction outcome | Impact on recovery |
| --- | --- | --- |
| Document number has leading zeros, OCR reads clearly | Preserve full string and field provenance | Still requires evidence validation and account-binding match |
| Date `08/07/1994`, template unrecognized | `AMBIGUOUS`, no normalized date | Gather supporting basis or route to review |
| OCR and MRZ yield two different document numbers | `CONFLICT`, keep both candidates | Do not silently pick one result to match the account |
| Text on image is crisp, yet document was tampered with | Extraction may be `READY` | Authenticity check step must handle independently |
| Someone else's genuine document is uploaded | May extract completely | Insufficient grounds for presenter verification or account ownership |
| Job for old image returns after retake | Result belongs to old version | Do not apply to current state |
| OCR service times out | `PROCESSING_ERROR` | Bounded retry or switch to alternative path |
| Name on document matches account display name | Record read data only | Does not automatically establish identity-to-account binding |

In An's case, successful extraction means the system has obtained the required attributes, knows where they came from, and hides no ambiguity. Only after evidence validation, presenter verification, account-binding matching, and recovery policy evaluation can the service decide whether to grant appropriate recovery privileges. Password reset rights, new factor enrollment, and session controls belong to the subsequent decision workflow.