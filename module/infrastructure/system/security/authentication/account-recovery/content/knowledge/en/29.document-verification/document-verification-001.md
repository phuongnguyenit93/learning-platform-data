# Identity document capture

In account recovery, **identity document capture** is the step that guides the requester to provide document images and ingests those images into a controlled case. The output of this step is an evidence set with provenance, sufficient quality for downstream processing, and lifecycle protection. A successful image upload does not confirm that the document is authentic, that the submitter is the document holder, or that they have the right to recover the account.

For example, a user loses the phone containing their MFA app and can no longer use the passkey on the old device. If the service's policy allows re-verifying a previously established identity, the system may require document capture. The design must prevent two outcomes simultaneously: an attacker using leaked document images to take over an account, and a legitimate user's identity images being exposed through the recovery infrastructure.

## 1. Define what capture proves

Four questions must be separated:

| Stage | Question to answer | What cannot yet be concluded |
| --- | --- | --- |
| Image capture | Have the required sides been received, bound to the right case, and are they processable? | Whether the document is genuine |
| Document checks | Does the evidence show signs of forgery, tampering, or inconsistent data? | Whether the requester is the document holder |
| Requester verification | Is there sufficient evidence linking the participant to the presented identity? | Whether this identity has a valid relationship with the target account |
| Recovery decision | Do the identity and other evidence satisfy the account recovery policy? | That all sensitive post-recovery actions are immediately permitted |

NIST distinguishes validating evidence from verifying the person presenting the evidence. Therefore, a clear image and readable OCR do not mean a person has been verified. [NIST SP 800-63A-4](https://pages.nist.gov/800-63-4/sp800-63a.html#expected-outcomes-of-identity-proofing)

An account registered only with an alias and email may never have been linked to a real-world identity. Asking the submitter to present a document bearing an arbitrary name does not automatically create a historical link to that account. In guidance on recovery via identity re-verification, NIST requires matching against a previously established identity. [NIST SP 800-63B-4, Section 4.2](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery)

In this article, the data models, APIs, and technical thresholds are an **illustrative design for a recovery service**. They are not a self-certification checklist for achieving an identity assurance level.

## 2. Decide whether document capture is needed

Document upload should not become the default entry point for every password-reset request. Before opening the capture step, the recovery service needs a policy that answers:

- Which group does the account belong to, what type of identity binding exists, and through what process was that binding established?
- Does the requester still have recovery codes, a trusted device, or another registered method?
- Is the incident a lost password, a lost MFA factor, a loss of all devices, or a suspected account takeover?
- Which document types and capture methods are accepted for this scenario?
- If the user lacks a suitable document or cannot use a camera, what pre-designed alternative flow exists?

Having a new contact email or stating the correct display name is not enough to choose which account to recover. On the server side, the recovery case must reference the target account determined by the service's workflow; the client must not alter that reference when submitting images.

For example, a service whose accounts have pre-verified identities may allow document recapture according to policy. A forum using pseudonyms may need a different recovery mechanism. Two services should not share the rule "valid document image resets MFA."

## 3. Design the experience before opening the camera

### 3.1. Explain requirements in plain user language

Right before the capture step, the interface needs to present:

- Why this case requires a document and which step the images will serve.
- Which document types, issuing countries or regions, and document sides are supported.
- Which data must be clearly visible, whether any fields may be masked, and how masking is accepted.
- Who or which entity will process the images, the retention period under the service's policy, and how to get support.
- How to cancel the capture step and what alternatives exist if it cannot be completed.

Do not ask users to send documents via email, chat apps, or regular support tickets to "speed things up." If live support is offered, agents guide the user back to the controlled capture channel.

Consent notices in the UI also do not replace the organization defining processing purposes, access permissions, and data retention policies. When the flow also collects biometric data, explain that separately rather than bundling it into a document upload button.

### 3.2. Request only what is necessary

Example of an input policy:

| Supported evidence type | Image set per capture template | Guidance |
| --- | --- | --- |
| Two-sided ID card | Front and back when policy requires both | Capture each side separately; do not stitch into one image |
| Passport | Information page per supported passport type | Keep the full readable page area |
| Alternative document | According to a service-approved template | Do not let support staff arbitrarily ask for extras |

This is an example classification, not an assertion that every card or passport is accepted. The set of sides must be selected from a server-side policy template. Do not let the client submit a free-form list and self-declare that the evidence is complete.

Do not ask for all passport pages when a single information page suffices for the workflow. Likewise, do not instruct users to arbitrarily mask fields if a subsequent check needs them. If data masking is supported, rules must be explicit and consistent with actual processing capabilities.

### 3.3. Capture guidance to reduce fixable errors

The interface can remind users to:

1. Place the document on a contrasting surface with sufficient lighting.
2. Keep the entire document within the frame, avoiding cropped corners or fingers covering information.
3. Avoid glare reflecting onto text or photo regions.
4. Hold the device steady, wait for focus, then capture.
5. Review the image before submitting and retake if blurry.

Do not automatically apply beautifying filters, synthesize missing details, or sharpen with tools that could alter evidence content. Preview images may be rotated for readability; any transformation used in processing must have a clear purpose and provenance.

Low quality is usually an operational or device issue. A blurry image is not sufficient grounds to conclude fraud.

## 4. Live capture and existing file upload carry different trust levels

**Live capture** means capturing in the current session through a mechanism designed by the system. **Uploading an existing image** means ingesting a file the requester already possesses. These two modes must be recorded separately because they provide different information about image provenance.

An HTML attribute like `capture`, a client timestamp, or a claim of "just taken" is not reliable evidence of document presence. A nonce attached to an upload request can bind the submission to the case, but does not prove the image was created after the nonce.

If the workflow requires proving the document is physically present, corresponding checks and injection-attack defenses are required. NIST describes live capture, document presence checks, and injection controls; a button that opens the camera does not automatically satisfy those requirements. [NIST SP 800-63A-4, Sections 3.13–3.14](https://pages.nist.gov/800-63-4/sp800-63a.html#requirements-for-the-validation-of-physical-evidence)

In the illustrative design, the server stores `captureMode` along with its source of attestation:

| Value | Meaning |
| --- | --- |
| `FILE_UPLOAD` | Existing file ingested |
| `CAMERA_UNATTESTED` | UI used a camera, but the server lacks reliable evidence of the capture source |
| `PROVIDER_CAPTURE` | Captured via a provider session; results and actual assurance properties still need verification |

Do not let the client submit `captureMode=VERIFIED_LIVE` and use that value to bypass checks. If the user cannot perform live capture, transition to a policy-permitted alternative; do not silently retain the trust level of the original option.

## 5. Bind every image to a specific recovery case

A sufficiently explicit data model might include:

| Entity | Key attributes |
| --- | --- |
| `RecoveryCase` | Random ID, account and tenant reference, state, expiration, policy version, current recovery generation |
| `CaptureSession` | Parent case, capture mode, expiration, narrow permissions, state, attempt count |
| `UploadSlot` | Parent session, side, revision, upload deadline, server-issued object key, usage state |
| `EvidenceObject` | Parent slot, immutable object version, actual size, digest, storage location, quarantine and processing state |
| `CaptureSubmission` | Exact list of image versions submitted together, input template version, and capture status |

Constraints must reside on the server side:

- A slot belongs to only one session and one policy-allowed side.
- A session references a fixed case; the account or tenant cannot be changed via an upload request.
- A submission references the exact image set of that submission attempt.
- Retaking an image creates a new revision; it does not silently replace data under review.
- Asynchronous inspection results always specify the exact image version processed.

Hard-to-guess IDs reduce enumeration risk, but do not replace authorization checks. Knowing a `captureSessionId` must not be treated as authorization to view or submit evidence.

### Capture permissions must be narrower than account access

Someone who has lost all authentication factors may not be able to log in yet. The service can still issue a capability dedicated to the recovery case after opening the case per policy.

This capability only permits actions such as creating slots, uploading images, or viewing capture progress. It must not be allowed to read account data, change email, disable MFA, register a new passkey, or obtain a login access token.

A well-designed capability needs:

- A sufficiently unpredictable server-generated value; if it is a random secret, only its hash may be stored for lookup.
- Binding to purpose, case, session, expiration, and active state.
- A revocation mechanism when the case is cancelled or the recovery generation changes.
- Controls to reduce exposure via URLs, logs, referrers, and browser memory.

If cookies are used for the capture session, configure cookie attributes appropriately and protect state-changing operations against CSRF. If bearer tokens are used, control where they are stored and avoid passing secrets in query strings. Both approaches require authorization checks on every request.

## 6. Capture flow and output states

```mermaid
flowchart TD
    A[Case permitted for document capture] --> B[Create time-limited capture session]
    B --> C[Issue slot for each image side]
    C --> D[Upload to quarantine area]
    D --> E[Pin exact object version]
    E --> F[Run safety and quality checks]
    F --> G{Complete image set meets capture requirements?}
    G -->|Incomplete or needs retake| H[Return feedback and create appropriate revision]
    H --> C
    G -->|Complete| I[CAPTURE_ACCEPTED]
    I --> J[Hand evidence set over for verification]
    B --> K[Cancelled or expired]
    K --> L[Revoke permissions and schedule data deletion]
```

`CAPTURE_ACCEPTED` only means the image set meets the service's intake requirements. The recovery decision state should be stored in a separate field or entity to avoid confusion.

Example capture states:

| State | Interpretation | Next action |
| --- | --- | --- |
| `OPEN` | Session is active, awaiting images | Allow submitting missing sides |
| `PROCESSING` | Processing recorded image versions | Wait for result; do not treat as passed |
| `RECAPTURE_REQUIRED` | Fixable error recoverable by retaking | Guide on quality error and issue a new revision |
| `CAPTURE_ACCEPTED` | Complete image set accepted | Move to the verification stage |
| `CANCELLED` | Cancelled by user or system | Block new submissions and revoke capability |
| `EXPIRED` | Past deadline | Prevent late results from reviving the session |

A processing revision must not overwrite the state of a newer revision. Once a session expires, the fact that a background job started earlier does not allow it to continue granting permissions.

## 7. Illustrative API for the capture workflow

### 7.1. Create a session per server policy

```http
POST /recovery/capture-sessions
Authorization: Bearer <recovery-capability>
Content-Type: application/json

{
  "documentType": "SUPPORTED_ID_CARD",
  "issuingRegion": "VN"
}
```

The server checks whether the document type is accepted for this case and returns the input template:

```json
{
  "captureSessionId": "cs_example_opaque",
  "status": "OPEN",
  "requiredSides": ["FRONT", "BACK"],
  "expiresAt": "2026-11-23T11:30:00Z",
  "limits": {
    "maxBytesPerImage": 8388608,
    "maxPixelsPerImage": 20000000,
    "acceptedMediaTypes": ["image/jpeg", "image/png"]
  }
}
```

Two sides, 8 MiB, and 20 megapixels are only illustrative configurations. Actual limits must fit the document template, supported devices, and processing capacity. Do not treat these numbers as recognition standards.

The expiration timestamp is decided by the server. The UI may display a countdown, but must not extend the session on its own.

### 7.2. Issue an upload slot

```http
POST /recovery/capture-sessions/cs_example_opaque/upload-slots
Authorization: Bearer <capture-capability>
Content-Type: application/json

{
  "side": "FRONT"
}
```

The server generates the object key and revision itself. The request does not contain a storage path, target account name, or external URL for the server to fetch an image from.

Uploads can go through the service's API or use a pre-signed URL to private storage. With pre-signed URLs, understand that **time-limited does not mean single-use**. Depending on the storage mechanism, the same URL may be reused or used to overwrite an object while still valid.

The illustrative design handles this by:

1. Giving each slot its own key and disallowing client bucket listing.
2. Using storage mechanisms that prevent overwrites or provide specific object versions.
3. Pinning the exact received version upon completion confirmation, rather than reading the "latest version."
4. Referencing only pinned versions in the submission.
5. Disallowing consumed slots from creating new submissions; valid duplicate requests return the previous result.

If storage does not provide reliable version pinning, route uploads through a controlled gateway or copy to an immutable area while ensuring the exact inspected object is copied. Do not assume a stable object key implies immutable content.

### 7.3. Confirm completion and submit the image set

After uploading, the client calls the completion endpoint. The server looks up its slot, inspects the actual object, and sends that exact version to processing. Do not trust client-asserted fields such as `scanPassed`, `qualityPassed`, or `ownerVerified`.

When all images are ready, the submission operation creates a snapshot of the exact evidence revisions. If the client retries with the same idempotency key and same content, return the same result. If the key is reused for a different image set, reject the conflict.

The UI should display "Images received, processing" during the asynchronous phase. Avoid showing "Verification succeeded" before the verification workflow has actually completed.

## 8. Treat uploaded files as untrusted data

A file named `front.jpg` is not necessarily a JPEG image. The `Content-Type` header is also controlled by the sender. OWASP recommends defense-in-depth checks: an allowlist of formats, true file-type verification, size limits, system-generated filenames, isolated storage, and access controls. [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)

Applied to the illustrative pipeline:

1. **Bounded intake:** the gateway counts actual bytes in the incoming stream rather than trusting `Content-Length` alone. Apply timeouts, concurrency limits, and per-case storage budgets.
2. **Quarantine:** new objects are not placed into areas accessible to support staff views or user browsers.
3. **Resource-bounded analysis:** image processing runs with memory, CPU time, and decoded-dimension limits, and has no access to other evidence stores.
4. **Pin results:** every result references the evidence ID, object version, and pipeline version.
5. **Conditional acceptance:** only successfully processed images may enter the accepted evidence set.

If the service only supports JPEG and PNG, reject PDFs, SVGs, animated images, or archives per input policy. Error messages must clearly state supported formats so users can fix them.

A small compressed file size does not guarantee low decoding cost. For example, the pipeline checks pixel limits before allocating large bitmaps; decoders must also run in a bounded environment because parsing metadata itself can fail.

### Keep originals and derivatives for different purposes

Original images may be needed for tampering forensics, while the UI only needs a safe preview. Thus, the design can store:

- Originals in a restricted area, accessible only to stages with a legitimate access reason.
- Derivatives for preview or OCR, linked to the source evidence and applied transformations.
- Minimal operational metadata for processing tracking.

Do not delete or re-encode originals before determining which data downstream verification stages still need. Conversely, do not keep all metadata indefinitely just because "it might be useful." Unnecessary data, such as capture geolocation in display derivatives, must be handled per data minimization policies.

When a scanning or decoding component fails, the appropriate state is pending, processing error, or retry requested. A pipeline failure must never turn into a passing result.

## 9. Image quality is an intake condition

The quality pipeline can check:

| Check group | Example defect | User feedback |
| --- | --- | --- |
| Framing | Missing corners, cropped readable region | "Place the entire document inside the frame and retake." |
| Sharpness | Motion blur or out of focus | "Hold the device steady and wait for focus before capturing." |
| Lighting | Glare over information regions | "Adjust the lighting angle to reduce reflections." |
| Orientation | Wrong rotation or wrong side presented | "Capture the requested side." |
| Completeness | Back side missing per template | "Back side is required to continue." |

OCR can help detect unreadable regions, but successful OCR does not prove a document is genuine. Likewise, failed OCR does not automatically prove fraud.

Do not create a single combined score named `identityScore` by adding brightness, sharpness, and OCR results. In this model, record `captureQuality`, file processing status, and downstream verification outcomes separately. Separation helps operators understand what the system actually concluded.

Quality errors can be explained specifically. For suspected fraud signals, public responses should not disclose threshold details or how to evade checks. Route to the appropriate review workflow while still informing the user of status and how to get help.

A service supporting users with older devices needs a pre-evaluated fallback path. Allowing submissions to a staff member's personal inbox is not an equivalent alternative.

## 10. Prevent image swapping, replay, and stale results

Three frequently overlooked scenarios:

### 10.1. Replacing an image after inspection

If the scanner inspects `objectKey=K`, and the submitter overwrites `K` before an agent opens it, the two stages are looking at different content.

Reference `K + objectVersion` or an equivalent immutable copy. Digests help detect modification when computed from actual bytes, but a digest alone does not prevent overwrites or replace access control.

### 10.2. Mixing two different document sets

The front side from revision 1 may have passed, while the back side in revision 2 comes from another submission attempt. Do not combine "latest passing front" with "latest passing back" without checking the exact image set under review.

A submission must list specific evidence items. Subsequent verification must also check consistency across sides rather than assuming the same session guarantees the same document.

### 10.3. Accepting results for a cancelled case

Late callbacks can arrive after the user cancels or an agent closes the case. The callback handler must authenticate the source per integration mechanism, prevent replay, and map the job using server-stored data.

Before applying a result, re-check expiration, state, recovery generation, and revision. Do not let a callback carry an `accountId` and update that account directly.

The following pseudocode only illustrates state transition conditions; it is not complete implementation code:

```text
onImageProcessingResult(trustedResult):
    job = findJobFromServerMapping(trustedResult.jobId)
    require trustedResult refers to job.expectedEvidenceVersion

    begin transaction
        case = lockRecoveryCase(job.caseId)
        session = lockCaptureSession(job.sessionId)
        evidence = lockEvidence(job.evidenceId)

        require case is still eligible for capture
        require case.recoveryGeneration == session.recoveryGeneration
        require session is not cancelled
        require serverNow < session.expiresAt
        require evidence.objectVersion == job.expectedEvidenceVersion
        require evidence.revision is still eligible for this submission

        if job.resultAlreadyApplied:
            return previouslyStoredResult

        record processing result for this evidence version
        mark job result applied

        if the exact submitted set has all required images accepted:
            mark capture CAPTURE_ACCEPTED
            append VerificationRequested to transactional outbox
    commit
```

Time-consuming image processing happens outside the transaction. The transaction only applies the outcome and emits the handoff event. The outbox consumer must also be idempotent and re-check case validity before starting verification.

No password reset, MFA removal, or login session issuance occurs in this image capture handler.

## 11. Controlled desktop-to-mobile handoff

A user opens a case on a desktop computer but needs a phone camera. If cross-device handoff is supported, the link or QR code must carry narrow permissions for that exact capture session, containing neither document data nor full login privileges.

An illustrative approach:

1. The server generates a short-lived, random, single-use handoff code to exchange for the capture session on the new device.
2. The user opens the QR code on their phone and confirms continuing the case.
3. The server checks code validity, atomically consumes the code, and issues a dedicated capture capability.
4. The desktop only receives progress updates; it is not automatically granted permission to view original images over the update channel.
5. When the case closes, both the phone's capability and any remaining handoff codes are revoked at the application layer.

Do not require the phone and desktop to share the same IP address: cellular networks and Wi-Fi routinely differ. Conversely, sharing an IP does not prove the same person.

A handoff code is a bearer secret while valid. Therefore, avoid placing it in logs, analytics, or pages with unnecessary third-party resources. If the code is photographed or forwarded, someone else could use that narrow permission; the workflow must still enforce post-capture verification steps.

## 12. Protect evidence in storage and operations

### 12.1. View permissions and separation of duties

In the illustrative design, support staff only view assigned cases and only open images when a task requires it. General account support personnel should not by default be able to download all documents.

Image storage uses private permissions; paths are not public and are not derived from email addresses or document numbers. If short-lived viewing URLs are issued, issue them only after authorization checks, scope them to the exact object, and prevent public caching. Previews may use appropriate watermarking without damaging original evidence.

Encryption in transit and at rest must accompany access control and key management. Storage encryption does not stop an overly privileged employee from exporting images.

### 12.2. Logging for traceability without creating a second document store

OWASP recommends avoiding writing tokens, secrets, and sensitive personal data directly into logs, while controlling log access. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude)

An event for the illustrative pipeline might look like:

```json
{
  "event": "capture.image_received",
  "caseRef": "rc_example_opaque",
  "captureRef": "cs_example_opaque",
  "evidenceRef": "ev_example_opaque",
  "side": "FRONT",
  "revision": 2,
  "result": "QUARANTINED"
}
```

Do not attach base64 images, full OCR output, document numbers, capabilities, or pre-signed URLs to events. Logs with internal IDs can still be linked to personal data, so they also require retention limits and read access controls.

For viewing or exporting images, audit logs can record the accessing actor, timestamp, case, business purpose, and outcome. Do not include image content in audit logs to prove it was viewed.

### 12.3. Cost-based abuse prevention

Every upload can incur storage, decoding, OCR, or vendor costs. The design needs budgets per case, session, device, and relevant infrastructure signals—not rate limiting by IP alone.

Separate quality-retry counts from attack signals to avoid locking out legitimate users too quickly. At the same time, creating a new case must not automatically reset all prior limits.

Metrics can track retake rates, processing errors, quarantine volume, queue latency, and per-attempt cost. These metrics help detect incidents without pulling document contents into analytics systems.

### 12.4. Retention and deletion

Policies must distinguish unsubmitted images, superseded images, cancelled cases, closed cases, and evidence retained for a defined purpose.

An "image deletion" operation must account for related copies: originals, previews, OCR outputs, vendor copies, temporary storage, object versions, and backups according to their respective lifecycles. Do not promise instant deletion of all backups if the actual system only purges them upon backup expiration.

When a user cancels, the application layer must immediately stop accepting evidence. For pre-signed upload URLs where storage does not support instant revocation, block slot consumption at the application layer and clean up late-arriving objects via a cleanup process. Do not describe closing a case as physically invalidating every still-valid URL.

## 13. End-to-end example: lost phone containing MFA

Suppose Mai has an account previously linked to an identity by the service. Mai loses her phone and has no login method that satisfies policy. After opening a case, the service determines this scenario is eligible for document recapture.

1. Mai receives a capture capability for the current case. This permission only allows uploading images and viewing progress.
2. The server selects a supported document template and issues a front-side slot.
3. The first image has glare. The system returns a recapture request without concluding Mai is committing fraud.
4. Mai submits a new revision and the back side. Both images are stored in quarantine, bound to immutable versions.
5. The specific image set is submitted; the pipeline completes intake checks.
6. The case transitions to `CAPTURE_ACCEPTED`, then hands off to document verification, requester verification, and account identity matching.

If someone submits leaked images of Mai's document, the pipeline might still read them clearly. This is why image quality must never decide recovery.

If Mai cancels the case at step 4 and a processing result arrives afterward, the handler checks state and does not hand it off further. Already received objects still follow the appropriate deletion schedule.

Only if the entire recovery workflow is later approved does the system execute the plan to replace authentication factors, send notifications, and handle sessions per policy. Those actions are outside the capture step's authority.

## 14. Design decisions to remember

- Accepted images are input evidence; recovery authorization requires a separate decision.
- An image set must bind to the exact account, case, session, side, revision, and object version.
- Upload permissions are narrowly scoped; short-lived pre-signed URLs are not necessarily single-use.
- Client-side checks improve usability; the server remains the authority on intake conditions.
- Quality errors need a path to fix, pipeline errors need explicit states, and fraud signals need controlled handling.
- Evidence must be protected from the moment the camera opens until the end of the retention purpose, including derivatives and third-party processors.

A well-designed capture step delivers a traceable evidence set to verification while keeping account access strictly behind the recovery decision boundary.