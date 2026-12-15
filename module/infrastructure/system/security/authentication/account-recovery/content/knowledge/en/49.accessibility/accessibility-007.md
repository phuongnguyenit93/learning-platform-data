# Accessible document capture

## 1. Objectives and scope

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, account recovery is the process that helps users regain access when they lose their password, MFA, passkey, or authentication device. Some cases require identity verification via documents. When that occurs, the document capture UI must allow users to complete it via keyboard, screen reader, touch interaction, or an appropriate assisted method.

**Accessible document capture** covers designing the entire process—preparation, taking a photo or choosing a file, quality checking, submitting, and receiving feedback—so people with diverse accessibility needs can use it. Simply adding an "Upload document" button does not solve problems for users who cannot see the camera frame, cannot hold a device steady, or cannot finish before a countdown expires.

After this lesson, learners will be able to:

- Determine when documents are useful for account recovery and when collecting documents lacks sufficient basis.
- Design alternative paths for users who cannot use a camera or a specific verification gesture.
- Separate capture errors, quality errors, verification results, and recovery decisions.
- Combine accessibility with scoped upload permissions, data protection, and session controls.

This lesson focuses on documents used for account recovery. Selfies, face matching, or liveness checks, if present, are separate verification steps requiring independent evaluation; they do not automatically become accessible just because document upload works well.

## 2. Before requesting a document: what must be proven?

Suppose someone reports losing the phone containing their MFA app. They still have a passkey on a registered computer or unused recovery codes. A sound design should evaluate those options before asking for an ID photo.

Documents are sensitive data and also introduce device and skill requirements. Therefore, the system needs to answer three questions:

1. Is there any basis linking the identity on the document to the account requesting recovery?
2. What does this evidence contribute to the decision alongside communication channel control and risk signals?
3. What option reaching the required assurance level exists for someone who cannot use the default capture method?

For example, if an account was created under a pseudonym and never verified a real name, a photo of a valid document is insufficient to prove ownership of that account. A name matching public profile info does not solve this issue either.

Distinguish between:

| Result | What can be concluded | What cannot yet be concluded |
|---|---|---|
| File uploaded successfully | The server received a file for a permitted case | The document is genuine or the sender is the account owner |
| Quality meets requirements | The image is usable for the next processing step | The content is accurate or unaltered |
| Document passed checks | The evidence met the applied checks | This evidence alone suffices to bypass MFA |
| Case approved | Recovery policy permits the next step | All old sessions and old devices remain trustworthy |

The design principle of this lesson is: changing how users supply evidence must go hand in hand with assessing the assurance level of the new method. A need for assistance is not a sign of fraud, and assistance is not permission to skip identity checks.

## 3. Barriers to identify

Accessibility should not be equated with "text is readable." Document capture combines reading instructions, operating a device, physical manipulation, and handling notifications.

| Usage scenario | Common barrier | Recommended design approach |
|---|---|---|
| Screen reader user | Alignment frame shown only visually | Text instructions and announceable status |
| Low-vision user | Small text, low-contrast buttons, instructions lost when zoomed | Responsive layout, adequate contrast, clearly visible focus |
| User with hand tremors or motor limitations | Must hold device steady in exact position and tap a small button | Allow scanned images, device stands, and easy-to-activate shutter buttons |
| Keyboard or switch control user | Cropping or rotating images only via drag-and-drop | Provide rotate buttons and file replacement options; never require drag-and-drop |
| User with cognitive difficulties | Multiple simultaneous demands, vague errors | Break into steps, concrete language, keep instructions beside controls |
| User who cannot hear audio cues | Using only a beep to signal photo capture | Provide equivalent text status |
| User with older device or poor network | Live camera only, must re-upload everything from scratch | Allow file upload and resume interaction per policy |
| User on a public computer | Photos saved locally or case reopens automatically upon return | Minimize local traces and enforce appropriate access controls |

This table serves path design, not as a list of attributes for inferring disability. Users should not have to disclose a medical diagnosis to select "Upload existing file."

## 4. A usable capture journey

### 4.1. Explain before opening the camera

Before requesting camera permission or file selection, the screen should explain:

- Why this case requires a document and at which step it will be used.
- Which document types, sides, or pages are accepted.
- Formats and size limits the system actually supports.
- How to choose another method or request assistance.
- Information on processors, retention periods, and how to cancel the case per applicable policy.

Do not demand the back side "just to be complete" if the workflow only needs the front side. If redacting unnecessary details is permitted, state clearly which parts may be covered and which must remain visible; do not leave users guessing and then reject after submission.

Privacy information can be presented in layers: a short explanation next to the control and a link to full details. A link must not be the only way to find out what data the system is requesting.

### 4.2. Provide choices before the user fails

You can provide "Take photo with camera," "Choose photo or scan," and "I need another verification method." Each option should appear only when the backend and business workflow support it.

Allowing existing images is an evidence decision, not just a UI improvement. If policy requires live capture to meet specific anti-replay goals, an old scan is not automatically equivalent. In that case, an evaluated alternative path is needed, such as a controlled assisted session or another policy-accepted form of evidence.

Users should not have to fail capture multiple times before seeing assistance options. Repeated alignment failures may indicate an unsuitable interaction method rather than malicious intent from the user.

### 4.3. Break steps around user decisions

An example journey:

1. Select a recovery option and receive a case with limited permissions.
2. Read document requirements; choose capture method.
3. Provide the required side or page.
4. Review, replace image, or request assistance.
5. Explicitly confirm submission.
6. Receive submission acknowledgment and tracking instructions.
7. Wait for verification decision; then execute permitted recovery step.

A status like "Step 2 of 4: Provide front side" helps orientation, though you should not promise a fixed step count if the case may need additional review. You can clarify: "An extra review step may be needed depending on results."

## 5. Capture instructions and quality feedback

Instructions should describe actionable steps:

> Place the document on a flat surface. Keep all four corners inside the image. Avoid glare covering the text. You can choose an existing image if holding the camera steady is difficult.

If using illustrations, provide text equivalents for key requirements. Do not place a long paragraph of instructions inside an image with short alt text like "Capture guide."

Feedback should distinguish severity and next steps:

| Hard-to-use feedback | Recommended feedback |
|---|---|
| "Invalid image" | "Bottom edge of the document is cut off. Retake with the entire document visible or choose another image." |
| "Quality score: 0.31" | "Text is not clear enough to process. Try resting the device on a support." |
| Red border, no text | "Glare detected in the center of the image. Try changing the lighting angle." |
| "OCR failed" | "The system could not read the image. You can replace the image or choose an assistance step." |
| "Error" after upload | "Could not confirm the server received the file. Check status before resubmitting." |

These are capture errors the user can fix. Other anti-fraud conclusions require policy-aligned responses to avoid exposing check criteria or account information.

Key implementation points:

- Provide an explicit capture button; auto-capture, if offered, must avoid leaving users unaware that a photo was taken.
- Allow reviewing and replacing the image before submitting. If an SDK uploads images for evaluation immediately upon capture, explain that before the action.
- For continuous camera guidance, announce meaningful changes rather than speaking dozens of times per second.
- Supplement color, sound, or vibration cues with text. Users may need sound muted in public places.
- If rotating or cropping is offered, provide equivalent button or keyboard controls; do not force users to draw an exact frame with a mouse.
- Do not automatically beautify or sharpen images in ways that alter features requiring inspection. Image processing steps must be evaluated alongside the verification pipeline.

OCR only produces extracted data and can misread Vietnamese diacritics, look-alike characters, or blurry documents. If users need to check extracted fields, let them read and edit them per workflow. Editing extracted input must not make the system treat the edited content as already-verified evidence.

## 6. Example HTML interface with clear semantics

The example below illustrates the **file selection and submit confirmation** step for a case already permitted to use this method. The 8 MiB limit is an illustrative configuration that must stay synchronized with the server.

```html
<section aria-labelledby="capture-title">
  <h1 id="capture-title">Provide front side of document</h1>

  <p id="capture-purpose">
    The file is used to review your recovery request.
    Submitting a file does not mean the request has been approved.
  </p>

  <form action="/recovery/document-capture"
        method="post"
        enctype="multipart/form-data">
    <!-- Server inserts CSRF protection value bound to the current session. -->

    <fieldset>
      <legend>Select front-side file</legend>

      <p id="file-help">
        Accepts JPEG, PNG, or PDF, up to 8 MiB.
        The full document must be visible and text must be readable.
      </p>

      <label for="document-file">Front-side photo or scan</label>
      <input id="document-file"
             name="document"
             type="file"
             accept="image/jpeg,image/png,application/pdf"
             aria-describedby="file-help document-error"
             required>

      <p id="document-error" hidden></p>
    </fieldset>

    <p id="upload-status" role="status" aria-atomic="true"></p>

    <button type="submit">Submit file for case review</button>

    <p>
      <a href="/recovery/alternative">
        I need another way to provide evidence
      </a>
    </p>
  </form>
</section>
```

The file input has a directly associated label. Instructions appear before the control; the submit button expresses the actual business meaning. `accept` assists file selection in the UI and is not a security check. Whether the file picker can open a camera depends on the device and browser; this example does not guarantee live capture mode.

The URLs are illustrative paths. The server must obtain the case and operation permissions from an authenticated context or limited recovery session, validate CSRF when appropriate, and handle errors. This HTML snippet does not implement those parts, nor does it implement asynchronous upload announcements.

When adding JavaScript or server responses, maintain a clear contract:

- File errors are written to `document-error`, `hidden` is removed, and `aria-invalid="true"` is set on the input.
- When the error is resolved, clear the invalid state and update announcements accordingly.
- Success or step transitions must have text content; do not change icons alone.
- When uploading asynchronously, update the status region at milestones such as upload started and received. Announcing every single percentage point is unnecessary.
- For multiple errors after submission, you can build a summary linking to fields; announcement choices and focus management must be tested with assistive technologies.

W3C WAI guides announcing results, describing errors and fixes, and linking errors to related fields. Notification techniques should be chosen to fit how the page updates, rather than applying every alert style simultaneously. See [User Notifications](https://www.w3.org/WAI/tutorials/forms/notifications/).

Verify in practice that product styling does not obscure focus, clip labels, or cause content overflow when zoomed. Well-structured semantic HTML can still be broken by CSS or wrapper components.

## 7. Completion time and short-lived access grants

Users may need time to fetch a document, get help positioning a camera, or read instructions with a screen reader. If upload authorization expires too early, repeated capture attempts increase pressure and may drive them to send photos over inappropriate channels.

Designs should separate three concepts:

| Time type | Purpose | Recommended handling |
|---|---|---|
| On-screen interaction time | Let users read, select, and review | Avoid restarting from scratch simply due to slow interaction |
| Upload grant lifetime | Limit usability of upload credentials | Re-issue after context and policy checks |
| Case lifetime | Limit lifecycle of the recovery request | Provide notices and safe continuation or re-initialization paths |

Do not assume every timeout "for security" is exempt from accessibility requirements. WCAG 2.2 SC 2.2.1 outlines options to turn off, adjust, or extend time limits and specific exceptions; the extension option has quantitative requirements for warnings and repetitions. Evaluate the criterion itself rather than treating an "Add time" button as sufficient to claim compliance. See [Timing Adjustable](https://www.w3.org/WAI/WCAG22/Understanding/timing-adjustable.html).

One application design approach:

1. Allow preparing and reviewing the image before issuing a short-lived upload grant.
2. When the user confirms submission, the server evaluates the recovery session and grants permission for that specific operation.
3. If the grant expires, preserve UI state within safe bounds and guide re-issuance; do not silently switch to non-expiring credentials.
4. Re-issuance complies with case limits, abuse limits, and active checks.
5. When the session is no longer valid, explain the next required step and avoid redisplaying documents to unauthorized parties.

If keeping the image in browser memory so users can retry, state that behavior clearly and release it upon cancellation or leaving the flow per design. Do not store document images in `localStorage`, local databases, or application caches by default to work around timeouts.

## 8. State model: upload success is not recovery success

The following diagram is an illustrative model for the service. Every state transition must be validated by the backend; the UI only reflects outcomes.

```mermaid
stateDiagram-v2
    [*] --> Preparing
    Preparing --> Received: Valid upload grant and complete file received
    Received --> Processing: File passed gate checks
    Received --> NeedsReplacement: File unusable
    Processing --> NeedsReplacement: Different image needed
    NeedsReplacement --> Received: User resubmits under valid grant
    Processing --> UnderReview: Sufficient inputs for evaluation
    UnderReview --> Approved: Meets recovery policy
    UnderReview --> Declined: Does not meet policy
    Approved --> RecoveryAuthorized: Grant permission for specific recovery step
    RecoveryAuthorized --> Completed: Permitted step completed
    Preparing --> Cancelled: Case cancelled
    UnderReview --> Cancelled: Case cancelled
```

An implementation model must also handle expiration, revocation, and background processing errors in the appropriate states. A late callback must not move a cancelled or expired case back to `Approved`.

Separate two types of feedback:

- **Intake:** "File received, case is being processed."
- **Decision:** "You can continue the recovery step" or a policy-aligned rejection notice.

Users need to know whether further action is required from them, without seeing anti-fraud scores or all internal criteria. Tracking screens disclose only information corresponding to the active session's permissions.

When a user clicks resend due to network loss, the system should have a mechanism to avoid creating multiple evidence records or multiple decisions for the same operation. An idempotency key bound to the case and submission attempt can be used. This key prevents duplicate execution and does not replace authentication or upload authorization.

## 9. Security boundaries of the capture step

### 9.1. File upload permission grants only file upload

A recovery session is a restricted context. Upload grants should be bound to the case, purpose, evidence type, and permitted state; they cannot be used to view the full account, change email, or disable MFA.

If using single-use tokens, the server must check expiration, scope, and unconsumed state, then consume atomically. Lost responses should not lead the system to accept an already-used token as a new one; the previous operation's result can be returned when the context and idempotency mechanism are valid.

When using presigned URLs, examine the storage platform's actual capabilities. An expiring URL is not inherently a single-use URL; single-use requirements must be enforced at the appropriate design layer.

### 9.2. Files remain untrusted input

The server must restrict formats and sizes, verify actual content types, use system-generated storage names, store in isolated areas, and control read permissions. Components processing images or PDFs require resource limits and proper isolation. Malware scanning, where applied, supplements rather than replaces other control layers. These protections are described in the [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).

For recovery cases, also pay attention to the relationship between files and cases:

- Do not allow replacing an approved file while keeping the old approval result.
- Each evidence version needs an internal identifier so decisions reference the exact version.
- Only accept provider callbacks after authenticating the source and verifying the case, version, and state.
- Do not trust `qualityPassed` or `identityVerified` flags sent by the browser.
- Do not make document images public resources for convenient preview display.

### 9.3. Protecting content and traces

Original images, previews, OCR data, and evaluation results may exist in multiple places. Lifecycle design must specify where each copy lives, who can read it, and when it is deleted.

On document capture pages, exclude sensitive content from session replay, analytics, and unnecessary diagnostic tools. Business logs can record internal case IDs, event types, and error codes; do not log full documents, tokens, or OCR text.

If image normalization or metadata stripping is needed, determine which version is used for decisions and whether the original is needed during review. Do not arbitrarily alter evidence and discard the copy needed for inspection. Likewise, retaining originals "just in case" must have a specific rationale and retention limit.

Deletion policies must cover thumbnails, temporary files, extracted data, and copies at providers within control. Expiring upload credentials does not mean the image has been deleted from storage.

## 10. Assistance paths with appropriate assurance

"I need help" should open a clear workflow: what the user will do, which channel provides support, and what evidence can be accepted. Some cases can use text channels, scheduled support sessions, or approved alternative evidence.

Voice calls should not be treated as a universal option for everyone. Users who are deaf, have speech difficulties, or are in non-private environments may need other formats. Likewise, live video does not solve all camera and physical manipulation barriers.

Trusted companions may help position a document or adjust a device, provided boundaries are maintained:

- Companions do not need to know the account owner's password, recovery codes, or verification codes.
- Physical assistance must not be treated as account management delegation.
- Staff process cases according to case records and granted authority, without skipping steps out of sympathy for user difficulties.
- Any change in evidence method must have a policy basis and decision audit trail.

If an automated method is unusable, the team needs an alternative review mechanism. "Manual review" is only meaningful when reviewers have criteria, accessible tools, and controlled ways to record outcomes—not an unbounded inbox receiving photos.

W3C explains that SC 3.3.8 includes using alternative information for account recovery and requires paths that do not depend on cognitive function tests under the criterion's conditions. This neither makes documents mandatory nor certifies that every document capture flow is accessible. See [Accessible Authentication (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html).

## 11. Real-world scenario

A user lost their phone containing MFA and has no recovery codes left. Their account was previously linked to a verified identity. After initial evaluation, the system permits opening an additional verification case.

The user has motor impairments and cannot hold a camera steady while aligning the document simultaneously. A design offering only an auto-capture frame repeating "Move to center" leaves them stuck. After several tries, the user may think they should email the photo to support, taking the document outside controlled channels.

A redesigned approach:

1. From the outset, the screen states the capture methods permitted by policy.
2. The user chooses a scan from their computer instead of live capture; this method is already approved for this case type.
3. The system reports a specific error when the file is too large and keeps the user on the right step.
4. After submission, the screen confirms receipt, indicates the case is awaiting review, and explains how to track it.
5. Reviewers inspect the evidence under the same policy, adding review steps when needed.
6. Upon approval, the service issues a separate grant for the step to re-register authentication factors.

Choosing a scan is not scored as a risk factor simply because it is an accessibility choice. However, the service can still evaluate evidence properties and case context under a validated model.

After approval, the system must still apply notification policies, revoke lost sessions or factors, register new methods, and consume the recovery grant. Completing document capture does not automatically perform those actions.

If the account in the example had never been linked to a verified identity, step 2 cannot solve the missing link basis on its own. The team needs another appropriate evidence option or must conclude the account is ineligible for recovery, rather than requesting more document photos.

## 12. Choices prone to design defects

| Choice | Consequence | Corrective direction |
|---|---|---|
| Live camera only | Excludes users unable to operate a camera | Design alternative methods meeting the evidence goal |
| Mandatory drag-and-drop to crop | Cannot be completed with some assistive technologies | Provide equivalent controls or image replacement |
| Conflating OCR errors with suspected forgery | Users do not know what to fix; hard to measure system quality | Separate internal classification and appropriate feedback |
| Restarting everything when upload credentials expire | Increases burden on slower interactions | Separate preparation time and submission grants |
| Caching photos "so they aren't lost" | May leave documents on shared devices | Design controlled case resumption |
| Auto-removing MFA right after upload | Accepted file becomes an account takeover vector | Grant permissions only after a separate policy decision |
| Sending photos to arbitrary support inboxes | Hard to control read access and retention limits | Use a support channel integrated with the case |
| Collecting extra documents on interaction errors | Increases data collection without increasing basis | Fix the capture path and re-evaluate evidence needs |

## 13. Acceptance criteria for a real-world flow

These are product test scenarios used to evaluate a specific implementation:

| Category | Scenario | Observable outcome required |
|---|---|---|
| Keyboard | Complete selecting, reviewing, replacing, and submitting a file | No traps; actions and focus remain trackable |
| Screen reader | Select an unsupported file format then fix it | Knows which field erred, how to fix it, and the new result |
| Layout | Zoom in or use a narrow viewport | Instructions, buttons, and messages remain readable and operable |
| Camera | Permission denied or no camera available | Clear continuation path per policy |
| Motor | Unable to drag-and-drop or hold device steady | Equivalent interaction or approved alternative workflow exists |
| Timing | Upload grant expires during preparation | Knows how to continue; server still checks new grant |
| Network | Response lost after submission | Determines status, avoids duplicate results |
| Authorization | Use case A's credentials for case B | Server rejects |
| Integrity | Replace evidence after a result exists | Old result does not approve the new version |
| Lifecycle | Callback arrives after case is cancelled | Case is not restored outside policy |
| Privacy | Inspect telemetry, previews, and temporary copies | No unintended copies or public read access |
| Recovery | Only upload finished, no decision yet | Cannot change authentication factors or receive full login session |

Automated testing tools can catch some label or structure defects, yet cannot prove users can photograph documents, understand feedback, or get past a third-party SDK. Real paths must be tested with assistive technologies and appropriate users.

When monitoring operations, separate technical error rates, image quality error rates, abandonment, and review outcomes. You can compare by capture method or device type if appropriate collection bases exist. Do not infer disability status from choosing assistance, and do not feed that inference into risk scores.

## 14. Applied exercise

Design a document capture screen for someone who lost all MFA devices. Assume the service already has an identity link to the account and policy permits both camera capture and scans.

Describe:

1. Pre-action instructions and how the user selects a method.
2. Messages for three cases: cropped image, unsupported file, unconfirmed submission result.
3. How upload grants expire without automatically losing all progress.
4. Recovery session permissions before and after the review decision.
5. A path for someone who cannot use either available capture method.
6. How to ensure the approved image is the exact image referenced by the recovery decision.

A well-founded solution must show that users can continue via an appropriate method, the server remains in control of evidence, and permission to change authentication factors is never granted solely because a file upload succeeded.
