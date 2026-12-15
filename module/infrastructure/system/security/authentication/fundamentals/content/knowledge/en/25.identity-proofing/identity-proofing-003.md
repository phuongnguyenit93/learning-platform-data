# Document Verification — Verifying Identity Documents in Identity Proofing

**Document verification** is the process of evaluating whether an identity document is valid, current, and free from signs of alteration or forgery, and then determining whether the document is suitable as evidence in an **identity proofing** workflow. The document may be a national ID card, passport, driver's license, residence permit, or other document accepted by law and service policy.

Document verification is only one part of identity proofing. A genuine-looking document photo does not by itself prove the submitter is the person named on the document; OCR accurately reading a full name does not prove the document is real; and a valid chip digital signature does not by itself prove the document has not been reported lost or that the presenter is its lawful holder. A sound process must separately evaluate **document authenticity**, **data validity**, **the link between the presenter and the document photo/subject**, and **the trust level required for the service**.

In the SECURITY_AUTHENTICATION_FUNDAMENTALS module, learners need to understand identity evidence, trust boundaries, and how to reduce fraud in registration, account recovery, or access-granting flows. This lesson focuses on document verification in a way that is testable, protects personal data, and avoids equating a single automated check result with a definitive identity conclusion.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the role and limitations of identity documents in identity proofing.
2. Distinguish document authenticity checks, data checks, validity checks, and presenter matching.
3. Design workflows for image/chip capture, quality checks, OCR, tampering checks, and issuing-source verification.
4. Understand the roles of MRZ, barcodes, NFC chips, digital signatures, portrait photos, and security features.
5. Distinguish face matching from face liveness/presentation attack detection (PAD).
6. Build pass/review/fail decisions based on evidence, risk, and validated thresholds.
7. Protect document images, OCR data, biometric data, and audit trails under minimization principles.
8. Recognize attacks such as forged documents, screen captures, photo substitution, replay, deepfakes, document tampering, and social engineering.
9. Write acceptance criteria for automated flows, manual review, exceptions, and appeals.

## 2. What Does a Document Prove?

An identity document is evidence issued by an organization, typically a government agency or authorized body. A document may contain full name, date of birth, photo, ID number, nationality, issue date, expiration date, and security features.

During verification, separate at least four questions:

| Question | What Needs to Be Verified | Example Evidence |
| --- | --- | --- |
| **Is the document genuine?** | Was it issued by an accepted source and free of signs of forgery/tampering? | Security features, chip data with valid signature, check with issuing source. |
| **Is the data consistent?** | Do information fields match each other and conform to format? | OCR vs. MRZ/barcode, dates, document number, checksums. |
| **Is the document still valid?** | Is the document unexpired and not canceled/revoked per an authoritative source? | Expiration date, status from issuer or trusted verification service. |
| **Is the presenter linked to the document?** | Is the person performing the workflow the person in the photo or recorded subject? | Face comparison, presence/liveness check, in-person check, or supplemental evidence. |

Not every document can supply every type of evidence. For example, a document without an NFC chip may still be valid if other verification methods exist. Policy must clearly state which document types are accepted and which evidence is required for each risk level.

### 2.1. Document Verification Differs from Comprehensive Identity Proofing

A document verification result may conclude that an image/document appears valid under the checks performed. Identity proofing may additionally require verifying the presenter, matching attributes against an authoritative source, checking uniqueness, or verifying organizational/account linkage.

For example: an attacker uses a genuine stolen passport. Chip and signature checks may pass because the document itself is real. However, the person holding the passport may not be the lawful subject. Therefore, document checks and presenter checks are two separate layers.

## 3. Document Classification and Acceptance Policy

Do not apply one universal rule to every document type. Each type differs in structure, issuing authority, security features, reading methods, and verifiability.

| Document Type | Typical Data | Applicable Checks | Notes |
| --- | --- | --- | --- |
| National ID / identity card | Name, DOB, ID number, photo, issue/expiry dates | Layout/security feature checks, OCR, 2D codes, verification source if available | Templates vary by country and version. |
| Passport | Data page, photo, MRZ; some types include an electronic chip | MRZ, photo zone, chip data, and digital signature if present | Electronic chips are not present on all passports or generations. |
| Driver's license | Personal info, photo, license class/conditions, expiry | OCR, barcode, security template, and licensing source if permitted | Not always accepted as evidence for every service. |
| Residence permit / visa | Identity info and residency/entry status | Format, validity, codes/chip, and authoritative source checks | Residency rights and identity are distinct attributes. |
| Employee / student card | Name, photo, org ID, unit | Match against organizational system or issuing administrator | Only proves organizational affiliation if source is trusted. |
| Digitally signed electronic document | Identity attributes, digital signature/certificate | Verify signature, trust chain, certificate status, and issuer | A valid signature does not prove content accuracy outside issuer attestation scope. |

### 3.1. Acceptance Policy Must Be Published

Before collection, the service needs to define:
- Which document types and issuing countries are accepted.
- Minimum document version or relevant issue date.
- Whether expired documents are accepted under special exceptions.
- Whether chip/NFC, photo comparison, or independent source verification is required.
- Whether temporary, digital, or certified copy documents are accepted.
- When manual review or alternative evidence is needed.
- How to handle damaged documents, diacritic-less names, differing name order, or local formatting mismatches.

Do not infer legal policy from document appearance. Legal requirements differ by country, industry, purpose, and transaction type; confirm with legal/compliance teams and relevant authorities before deployment.

## 4. End-to-End Document Verification Workflow

A workflow typically spans multiple steps. Never reach a conclusion solely from OCR or a single vendor score.

~~~mermaid
flowchart TD
    A["Disclose purpose and collect minimally"] --> B["Select accepted document type"]
    B --> C["Capture images or read chip"]
    C --> D["Check quality and completeness"]
    D --> E{"Sufficient image quality?"}
    E -->|No| F["Request recapture / alternative method"]
    F --> C
    E -->|Yes| G["OCR and extract attributes"]
    G --> H["Check structure, MRZ/barcode/chip"]
    H --> I["Check tampering signs and validity"]
    I --> J["Match presenter photo if policy requires"]
    J --> K["Evaluate risk and evidence sources"]
    K --> L{"Result"}
    L -->|Sufficient evidence| M["Accept per assurance policy"]
    L -->|Unclear| N["Manual review / request supplemental evidence"]
    L -->|Fraud indicators| O["Reject or route to fraud workflow"]
    M --> P["Store minimal result and audit"]
    N --> P
    O --> P
~~~

### 4.1. Step 1 — Notice and Purposeful Collection

Before asking users to photograph a document, explain:
- Why document verification is required and what the service will use the result for.
- Which document types are accepted.
- Which data fields will be read.
- Whether external processing vendors or biometric checks are used.
- Which data is retained, retention period, and how to request support/deletion per policy.
- Which alternative methods are available if the user cannot use a camera, NFC, or biometrics.

Do not collect an entire document if only one attribute needs verification. Do not require photographing the back side if the document type and policy do not need it. If only age or country of residence needs confirmation, consider solutions returning only the needed attribute result instead of storing full images.

### 4.2. Step 2 — Capturing Images or Chip Data

When taking photos:
- Instruct placing the document on a suitable background, well-lit, avoiding glare, and without covering corners.
- Capture all four edges without cropping MRZ, barcodes, or security elements.
- Avoid blur, shake, perspective distortion, and excessive compression.
- Check whether the image is live from the required capture flow or an impermissible file.
- If uploads are accepted, clearly define file types, size, metadata, and handling of edited images.

A capture SDK can help enforce quality and detect certain anomalies, but it is not standalone proof that an image comes from a genuine physical document. A high-quality image can still be a photo of a screen or a finely printed forgery.

When reading an NFC chip:
- Guide the user to position the device properly and hold steady.
- Read data according to the document's appropriate protocol and standard.
- Verify the chip data's signature/certificate against an accepted trust anchor and issuer list.
- Check that chip data matches the printed page and presenter photo.
- Handle chip errors, unsupported devices, or unverifiable certificates in a separate branch; do not assume every chip read failure is fraud.

## 5. Image Quality and OCR

**OCR (Optical Character Recognition)** converts text images into structured data, such as full name, document number, and date of birth. OCR reduces manual typing but can misread characters, especially with blurry images, small text, special fonts, Vietnamese diacritics, or multilingual documents.

Commonly confused characters: O/0, I/1, B/8, S/5. High OCR confidence only means the system is confident in reading characters; it does not prove the document is genuine or the user is the subject.

### 5.1. Pre-OCR Quality Checks

Signals that can be evaluated:
- Resolution and document region dimensions.
- Sharpness, contrast, lighting, and glare.
- Tilt angle, perspective, and geometric distortion.
- Whether all four document edges are fully visible.
- Whether portrait, text, MRZ, and barcode regions are obscured or cropped.
- Signs of splicing, unnatural edges, or uneven compression.

Poor quality should prompt a recapture request or alternative method, rather than automatically concluding the user is fraudulent. Cap retry attempts reasonably to avoid trapping users with low-end devices/cameras in an endless loop.

### 5.2. Cross-Checking Multiple Data Regions

If a document represents the same attributes across multiple zones, compare them:
- Printed name/DOB vs. OCR.
- MRZ data vs. printed fields.
- Barcode/QR vs. printed attributes, if the format is understood and verifiable.
- NFC chip data vs. printed data page and portrait photo.
- Issue/expiration dates and document number vs. valid format rules for that document type.

Do not silently auto-correct OCR data to force a match. When discrepancies exist, log which field mismatches, confidence level, and review workflow. Rules for normalizing names, diacritics, whitespace, and name order must be defined per country/document.

## 6. MRZ, Barcodes, and Electronic Chips

### 6.1. MRZ (Machine Readable Zone)

The MRZ is a machine-readable character area on some passports and travel documents. It has standardized formatting, placement, and fields. Certain fields carry **check digits** to detect input/read errors.

Check digits help verify data consistency according to formatting algorithms. They are **not cryptographic signatures** and do not prove a document is real. An attacker can fabricate fake data with valid check digits. Thus, MRZ must be used as a data source for comparison, not as standalone proof of authenticity.

### 6.2. Barcodes and QR Codes

Barcodes/QR codes can hold data printed on the document or a reference ID to a verification source. You must:
- Decode according to the document type's standard, without guessing formats.
- Verify checksums/signatures if supported by the format.
- Match decoded data against printed fields.
- If the code is a URL or lookup ID, only query verified issuer endpoints; never open arbitrary URLs from QR codes.
- Never treat readability of a code as proof of document authenticity.

2D codes can be copied from a real document onto a forged one. Authenticity depends on signature mechanisms, source status, and how the code is bound to the specific document.

### 6.3. NFC Chips and Digital Signatures

Some electronic passports/ID cards store data in a contactless chip. Verification workflows can include:
- Reading chip data via the appropriate protocol.
- Verifying digital signatures over data groups using the issuing certificate and appropriate trust anchors.
- Checking that chip data is consistent with the printed data page.
- Checking anti-cloning/chip proof mechanisms if supported by the document and standard.

**Passive Authentication** verifies signatures over chip data and helps detect post-issuance modification. It does not by itself prove the chip being read is the original chip in all cases, does not prove the passport holder is the subject, and does not automatically check whether the document was reported lost/revoked. Mechanisms like Active Authentication or Chip Authentication can provide additional chip-possession evidence depending on document type.

Not all chipped documents implement the same mechanisms. Only accept results matching approved standards, trust stores, and workflows for the specific document type.

## 7. Authenticity Checks and Forgery Detection

Document checks can combine physical features, digital data, and verification sources.

### 7.1. Physical Features

Depending on the document type, features may include:
- Watermarks, security backgrounds, and microprinting.
- Optically variable images, holograms, or OVDs.
- Color-shifting ink, reflective elements, or UV features.
- Material, thickness, layering structure, and printing techniques.
- Characteristic placement, fonts, spacing, and layout.
- Seals, signatures, or template issuance characteristics.

Photo-based inspection often cannot adequately evaluate physical features requiring special lighting or viewing angles. Where policy demands, in-person inspection, specialized hardware, or independent verification sources may be needed. Do not conclude a document is fake merely because a camera failed to capture a physical optical effect.

### 7.2. Digital Tampering Signals

Systems may look for:
- Photo or text regions with abnormal sharpness/noise differences.
- Inconsistent fonts, baselines, spacing, or background colors.
- Splicing borders, mismatched shadows, and perspective inconsistencies.
- Signs of cut-and-paste, face swapping, or text insertion.
- Unusual image metadata or signs of repeated re-encoding.
- Mismatches across printed page, MRZ, barcode, and chip.

These signals can trigger false positives due to cameras, image-compression apps, scanners, or original document wear. Never rely on a single heuristic for the final decision. The system must record reasons and confidence levels for review.

### 7.3. Verification with Issuing Sources

If an authoritative source or trusted verification service exists:
- Verify the endpoint/partner is recognized by the issuer or competent authority.
- Verify access permissions, processing purpose, and legal basis.
- Send only the minimum attributes required for lookup.
- Check validity/revocation status as supported by the source.
- Record timestamp, source, and result; handle external service unavailability.
- Never send document data to arbitrary websites/partners simply because they advertise OCR or verification capabilities.

Issuing sources may not offer public APIs or real-time status data. When status cannot be checked, record that limitation clearly; never infer "not revoked" from the absence of data.

## 8. Photo Comparison and Presenter Checks

After evaluating the document, the workflow may need to determine whether the participant matches the portrait photo on the document. Two common techniques are **face matching** and **liveness/PAD**.

### 8.1. Face Matching

Face matching compares two face images, typically:
- The portrait photo on the document (reference image).
- A selfie/video captured in the current session.

The system returns a similarity score. The score is not a certainty probability that the person is the subject; decision thresholds depend on the model, image quality, capture conditions, validation datasets, and risk level. Do not set one universal threshold across all user groups and document types.

Face matching is a **one-to-one (1:1)** comparison between the presenter and the document photo. It differs from 1:N face identification, which searches a person across a gallery. Do not switch to 1:N search when the purpose is solely document matching, as privacy risks and impacts on other users are much greater.

### 8.2. Liveness and Presentation Attack Detection (PAD)

Liveness/PAD assesses whether the facial input is a presentation attack such as a printed photo, video screen playback, mask, or replay. Methods may include motion checks, challenge responses, image/video analysis, or specialized sensors.

Liveness does not prove identity. A live person can pass liveness while holding someone else's document. Conversely, a deepfake video may attempt to deceive the system. Therefore, evaluate separately:
- Is the document real and valid?
- Does the face match the document photo?
- Does the input show presentation attack indicators?
- Are the transaction context and device valid?

### 8.3. Thresholds and Error Evaluation

A biometric system must be evaluated across varied conditions and user groups. Metrics may include:
- False Match Rate (FMR): rate at which two different people are judged by the system as a match.
- False Non-Match Rate (FNMR): rate at which the same person is judged as a non-match.
- PAD error rates: rates at which presentation attacks are accepted or real people are rejected, under corresponding evaluation methods.
- Manual review rate and user completion rate.
- Performance variance across devices, lighting, age, skin tone, disabilities, and usage conditions.

Do not optimize only a single average metric. Thresholds must be grounded in risk assessment, appropriate independent testing, post-deployment monitoring, and appeals/alternative workflows. Users unable to perform selfies or NFC need alternative paths with commensurate assurance.

## 9. Decisions: Pass, Review, or Fail

Avoid forcing every case into a binary decision when evidence may be inconclusive. Design at least three states:

| State | When to Use | Action |
| --- | --- | --- |
| **PASS** | Document is of an accepted type, mandatory checks pass, data is consistent, and confidence satisfies policy | Proceed to the next proofing step or finalize per assurance policy. |
| **REVIEW** | Insufficient quality, external source temporarily down, uncertain OCR, explainable discrepancies, or uncertain risk score | Route to trained reviewer or request alternative evidence/method. |
| **FAIL** | Clear evidence document is invalid, revoked, bad signature, unsupported type, or confirmed fraud indicators | Reject per policy, notify appropriately, and keep minimal audit trail. |

### 9.1. Do Not Turn Missing Data into Fraud

For example:
- Camera out of focus: quality error, not automatically a fake document.
- NFC unreadable: could be phone/antenna or damaged chip; needs an alternative branch.
- OCR misreads diacritic names: check raw data and language rules.
- Issuer service timeout: status is unverifiable, not automatically valid or fraudulent.
- Face match below threshold in poor lighting: may prompt recapture or review, depending on attempt count and risk.

### 9.2. Decision Reasons Must Be Explainable

Store structured reason codes, for example:
- `DOCUMENT_TYPE_UNSUPPORTED`
- `IMAGE_QUALITY_LOW`
- `OCR_FIELD_MISMATCH`
- `MRZ_CHECK_FAILED`
- `CHIP_SIGNATURE_INVALID`
- `DOCUMENT_EXPIRED`
- `ISSUER_STATUS_UNAVAILABLE`
- `FACE_MATCH_REVIEW`
- `PAD_SUSPECTED`
- `MANUAL_REVIEW_REQUIRED`

Do not necessarily expose every anti-fraud signal to the user, as that can help attackers tune forged documents. However, notices must be clear enough for users to fix quality errors or appeal decisions.

## 10. Manual Review and Exception Management

Manual review is helpful for rare documents, new templates, unusual OCR errors, or discrepancies needing expert judgment. However, human reviewers can also be deceived or exhibit bias.

A review process needs:
- Reviewers trained on document types and tool limitations.
- Display of evidence sources, automated check results, uncertain regions, and the reason routed to review.
- Document-type checklists rather than relying on a gut feeling that it "looks real."
- Separation of processor and approver for high-risk accounts/actions.
- Auditing of who viewed data, changed results, and why.
- An appeals and second-level review process.
- Prohibiting staff from asking users for passwords, OTPs, private keys, or recovery codes.
- Restricting downloading images to personal machines or sharing over unmanaged channels.

If a reviewer lacks sufficient evidence, the result must be pending/review or require another method—never force an arbitrary pass/fail conclusion.

## 11. Common Attacks and Defenses

| Attack | How It Occurs | Controls |
| --- | --- | --- |
| **Completely forged document** | Fabricating layout and fake data | Template/security feature checks, chip/signature or issuer source when available; risk review. |
| **Document tampering** | Altering name, DOB, photo, or ID number on a genuine document | Cross-zone checks, chip data, physical features, and issuing source. |
| **Screen/printed recapture** | Presenting a photo or copy on a screen | Capture guidance, glare/border checks, face PAD, chip/NFC when available. |
| **Replay capture** | Replaying photos/videos used in another session | Session challenges, nonce/timestamp, transaction binding, duplicate detection, and PAD. |
| **Stolen genuine document** | Using someone else's real document | Face matching, liveness/PAD, supplemental checks, and risk-based review. |
| **Deepfake/face swap** | Replacing face in selfie/video | Tested PAD, capture integrity, device checks, and alternative methods for high risk. |
| **MRZ/barcode copying** | Copying code zones from a genuine document | Never treat checksums/readable codes as sole proof; verify signatures/chip/issuer. |
| **OCR manipulation** | Exploiting character misreads or altering inputs | Multi-source matching, manual checks on inconsistencies, no silent auto-correction. |
| **Synthetic identity** | Combining real/fake attributes into a hard-to-detect profile | Independent source checks, consistency checks, and policy-based uniqueness. |
| **Insider abuse** | Staff viewing, downloading, or altering results without authorization | Least privilege, auditing, separation of duties, access monitoring, export limits. |
| **Vendor/API substitution** | Routing images to a fake service or unapproved endpoint | Pin vendors/endpoints, authenticate connections, review contracts and data handling. |

### 11.1. Binding Capture to Transactions

If the process requires live capture, the server should generate a random, short-lived transaction ID/challenge and bind the capture result to the correct account/session. Never trust client-asserted timestamps or account IDs. When receiving photos/videos, verify the transaction is still active and unused.

Anti-replay challenges do not by themselves prove the image source is a genuine physical camera. Attackers can control the device or capture software. Combine device controls, PAD, data checks, and trusted sources according to risk level.

## 12. Protecting Document and Biometric Data

Document photos and selfies typically contain sensitive personal data. Collection and storage must be designed from the outset, not postponed until production.

Principles:
- **Purpose limitation:** use data only for disclosed and permitted purposes.
- **Data minimization:** collect only required fields and photos; do not retain full copies if results/attributes suffice.
- **Access control:** restrict humans and services permitted to read raw images; segregate permissions for review.
- **Encryption:** encrypt in transit and at rest, with independent key management.
- **Retention:** define retention periods for raw images, crops, OCR, biometrics, logs, and backups; delete on schedule and verify deletion.
- **Audit:** log who accessed, exported, or modified state and why; keep sensitive data out of general logs.
- **Vendor governance:** assess processing locations, subprocessors, cross-border storage, deletion timelines, and rights to use data for training.
- **User rights:** provide channels to request access, correction, appeal, or deletion under applicable law/policy.

Do not treat encryption as a substitute for access control. Anyone with decryption rights can still abuse data. Separate system-operations privileges from privileges to view document images and biometrics.

### 12.1. Storing Results Instead of Copies Where Possible

If the goal is merely verifying an attribute, the system can store:
- Proofing status and timestamp.
- Document type and issuer as needed.
- Minimum verified attributes.
- Method/source and policy version.
- Reason code, reviewer ID, and audit reference.
- A hash or protected reference to evidence if needed for investigation and allowed by policy.

An image hash does not replace the original when visual inspection is needed, but it can help verify the integrity of a separately stored artifact. Avoid storing hashes/metadata capable of linking users without a clear purpose.

### 12.2. Biometric Data Carries Specific Risks

A face is an attribute hard to change if exposed. If face matching or PAD is used, evaluate lawful basis, necessity, proportionality, accuracy, alternatives, and impact on user groups. Do not store biometric templates longer than necessary. Do not repurpose images collected for identity proofing into advertising, tracking, or 1:N recognition without a separate basis and process.

## 13. Integrating Document Verification Vendors

Many products use external services for OCR, forgery analysis, face matching, or chip reading. Vendors reduce implementation effort but introduce additional trust boundaries.

Before integrating, evaluate:
- Supported data sources/document templates and template library freshness.
- Whether returned results are explainable or merely an opaque aggregate score.
- Accuracy by country, document type, device, and user group.
- Template update workflows when documents change design.
- Protections for images, API tokens, webhooks, and returned payloads.
- Processing/storage locations, subprocessors, retention, deletion, and data usage.
- Handling of timeouts, outages, inconclusive results, and retries.
- Auditability, evidence export, and appeals support.
- Independent audit rights and notification requirements for model changes.

Never treat a vendor's `PASS` label as the final decision. The application must apply its own policy, store source/version, combine signals, and maintain review mechanisms. Webhooks must verify signatures or appropriate authentication, resist replay, and bind to created transactions.

## 14. Lab Exercise: Designing Document Verification for StudyHub

**Context:** StudyHub needs proofing for instructor accounts with grade-editing privileges. Users may use an ID card or passport. The system supports document photography, OCR, and selfie; some passports have NFC chips. A PASS result allows continuing the identity verification workflow and assigning roles per organizational policy.

### 14.1. Workflow Design

Define:
1. Which document types/countries are accepted and why.
2. Minimum data fields to collect, purpose, and retention period.
3. Image quality rules and recapture retry limits.
4. Which attributes are read via OCR, MRZ, barcode, or chip.
5. How chip signatures/certificates and issuing sources are verified.
6. Whether face matching, PAD, or manual checks are needed, and why.
7. How PASS/REVIEW/FAIL thresholds are validated and monitored.
8. Who has permission to view images, change results, and approve exceptions.
9. How to handle vendor timeouts, unsupported NFC, expired documents, and user appeals.
10. Which actions are allowed post-proofing and whether grade modification requires step-up.

### 14.2. Acceptance Test Suite

| Scenario | Expected Outcome |
| --- | --- |
| Supported document, clear image, consistent data | Proceed through mandatory checks; only PASS when entire policy is met. |
| Blurry image or cropped document corner | Prompt recapture or alternative method; do not auto-conclude fraud. |
| OCR misreads one character | Cross-check other zones/sources or review; do not silently auto-correct. |
| MRZ check digit error | Record discrepancy and route to review/fail per policy; do not rely on a single signal. |
| Readable barcode mismatched with printed zone | Do not auto-PASS; review or fail based on evidence. |
| Chip with invalid signature | Reject chip-verification branch; evaluate per policy and document type. |
| Chip unreadable due to unsupported device | Allow alternative method if policy permits; do not assume fake document. |
| Expired document | Reject or handle via approved exception per purpose/law. |
| Genuine document reported lost/revoked per trusted source | Do not accept; route to fraud/support workflow. |
| Document image is a screen capture | Capture/PAD/risk controls detect or route to review; do not rely only on OCR. |
| Selfie matches but PAD suspected | Do not PASS; require another method or review. |
| Face match below threshold in poor lighting | Prompt recapture or review per policy; do not auto-conclude forgery. |
| Issuer verification timeout | Unverified state; bounded retry or review, never auto-PASS. |
| Expired or already-used capture transaction | Reject replayed response. |
| Vendor webhook with bad signature or mismatched transaction | Reject result, log audit, and alert. |
| Reviewer modifies result | Require proper permission, reason, audit, and extra approval if policy requires. |
| User requests photo deletion after completion | Handle per retention/legal hold; delete in-scope copies and keep minimal permitted metadata. |
| User cannot use camera/biometrics | Provide accessible alternative method with appropriate assurance. |

### 14.3. Self-Assessment Questions

1. Why can a stolen genuine document still be used in an identity impersonation attempt?
2. How do OCR and document authenticity differ?
3. What does an MRZ check digit prove and what does it not prove?
4. What does Passive Authentication of a passport chip verify?
5. Why does a valid chip signature not prove the holder is the subject?
6. How does face matching differ from liveness/PAD?
7. Why is a REVIEW state needed instead of only PASS/FAIL?
8. When should you verify against an issuing source?
9. How do you prevent reviewers from relying on gut feelings when evaluating documents?
10. How must document and biometric data be minimized, encrypted, audited, and deleted?

**Completion criteria:** Learners can clearly describe each evidence type, distinguish document authenticity from presenter verification, design a PASS/REVIEW/FAIL flow, state limits of OCR/MRZ/chip/face matching, and write tests for replay, forgery, source failures, and privacy.

## 15. Operations, Monitoring, and Improvement

Metrics to monitor:
- Proofing completion rate by document type, country, and device.
- Capture failure rate due to quality, recapture counts, and drop-off rate.
- OCR mismatch rate and MRZ/barcode/chip validation failure rates.
- PASS/REVIEW/FAIL rates and reasons by policy version.
- False rejection/appeal rate and re-review outcomes.
- Face matching/PAD performance across permitted evaluation groups and conditions.
- Manual review turnaround time and reviewer override rate.
- Vendor availability, latency, webhook failures, and missing data.
- Image retention duration, access/export counts, and deletion results.

Monitor for drift when document templates change, cameras/browsers change, or vendors update models. Every change to thresholds, models, issuer trust lists, or policies must be tested, approved, and versioned. Never silently tweak thresholds when fraud rises; evaluate false positives and impact on legitimate users.

When an incident is detected, identify the document, transaction, policy version, verification source, and decision-making person/system. Restrict access to raw images; investigate via metadata/audit first if sufficient. If data was exposed, activate incident response and evaluate notification obligations under applicable law.

## 16. Further Reading

- **NIST SP 800-63A — Identity Proofing and Enrollment**: proofing models, evidence, and identity verification requirements; check the current edition.
- **ICAO Doc 9303 — Machine Readable Travel Documents**: passport/travel document structure, MRZ, and chip data.
- **W3C Verifiable Credentials Data Model**: verifiable credential model in digital identity ecosystems.
- **NIST Face Recognition Vendor Test (FRVT)** and related PAD evaluation materials: understanding biometric performance measurement and metric limits.
- **ISO/IEC 30107**: evaluation framework for biometric presentation attack detection.
- **OWASP Application Security Verification Standard (ASVS)** and privacy/security guides: translating data, API, and authentication controls into verification criteria.
- **Documentation from relevant national document issuers**: document templates, security features, chips, and official verification mechanisms.

In practical implementation, define the document types, proofing purpose, required assurance level, trusted sources, accessibility, and data-protection obligations. **Document verification is evaluating bounded evidence; an identity conclusion is only trustworthy when verification layers are properly combined, limitations are stated, and every decision is auditable.**
