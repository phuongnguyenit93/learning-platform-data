# File classification — Classifying Files to Enforce Business Rules

## 1. What Does File Classification Determine?

In the **File Business Rules** chapter, file classification is the process of determining what type a file is, what business purpose it serves, and which policy governs its handling. Classification results must drive system behavior: who can read the file, who can attach it to a record, which approval steps it can participate in, and when external sharing is permitted.

This lesson belongs to the **Business Logic Security** module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`). The focus is protecting business rules against document-type spoofing, relabeling to escalate access, replacing content after approval, or using inappropriate files to bypass mandatory workflow steps.

After this lesson, you will be able to:

- Separate technical format, business document type, sensitivity level, and processing state.
- Distinguish which classification data is user-proposed and which is server-confirmed.
- Design object-level permissions and transition conditions for classification changes, especially when lowering protection.
- Bind classification to the exact content version, policy, and inspection evidence.
- Maintain policy consistency across downloads, previews, derived conversions, background jobs, and retries.

**Core invariant:** users must never expand permissions on a file merely by renaming it, changing its extension, editing a label, or selecting a different document type.

## 2. Running Scenario: Turning a Procurement Record into a Public Asset

A procurement platform has two user groups:

- Buyers upload purchase proposals and approval documents.
- Catalog managers publish product images and brochures approved for public release.

A user authorized to upload purchase proposals sends a request:

```json
{
  "fileName": "product-guide.pdf",
  "declaredContentType": "application/pdf",
  "businessPurpose": "PUBLIC_CATALOG_ASSET",
  "sensitivity": "PUBLIC",
  "approved": true
}
```

The actual content contains negotiated pricing, budget caps, and approver names. The sender wants the system to treat the document as a marketing asset, bypass procurement record read permissions, and generate a public link.

There are three distinct verification layers:

1. Is the file actually an allowed format that can be processed safely under technical policy?
2. Is the sender permitted to request using the file as a catalog asset in this context?
3. Do the content and classification decision permit making this exact version public?

If the application only checks the `.pdf` extension and allows the client to set `sensitivity=PUBLIC`, it has turned editable metadata into an authorization grant mechanism.

In this lesson's design, client-submitted fields can only act as **proposals** when permitted by the API. The server creates a private file record, checks permissions, gathers evidence, and runs a confirmation workflow. A client-sent `approved` field carries no approval authority.

## 3. Four Classification Dimensions to Keep Separate

### 3.1. Technical Format

Technical format describes byte structure and processing compatibility: PDF, JPEG, CSV, DOCX, or ZIP.

Distinguish among:

- Filename and extension submitted by the user.
- `Content-Type` declared by the client.
- Format detected by a content recognizer.
- Whether the parser can read the content under permitted configuration.
- Results of malware or active-content inspection per policy.

OWASP recommends not trusting user-supplied `Content-Type` and not relying on format detection as the sole control. Restrict file types, sizes, and upload permissions, and protect storage locations. See [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).

A structurally valid PDF does not prove it is a contract, has been approved, or contains no confidential information.

### 3.2. Business Document Type

Document type represents the file's role in the application, for example:

- `PURCHASE_PROPOSAL`: purchase proposal.
- `APPROVAL_EVIDENCE`: supporting document for an approval record.
- `SUPPLIER_CONTRACT`: supplier contract.
- `PUBLIC_CATALOG_ASSET`: content intended for a public catalog.

These types may all use PDF. Format detection cannot determine business type.

Changing the type can alter read permissions, attachment rules, eligible approvers, internal retention periods, or publication workflows. Therefore, changing type is a business action requiring authorization.

### 3.3. Sensitivity Level

The illustrative application uses this scale:

```text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
```

This is a convention for the example, not a mandatory label set for every organization.

| Illustrative Level | Meaning in the Application |
|---|---|
| PUBLIC | Content whose sensitivity qualifies it for consideration for public release |
| INTERNAL | Restricted to internal users within authorized scope |
| CONFIDENTIAL | Restricted to specific business groups or defined object relationships |
| RESTRICTED | Restricted to an explicitly authorized set of subjects with additional controls |

`PUBLIC` does not automatically mean "currently published." The application still requires a publication decision, publisher authorization, and verification of the exact content version.

Similarly, `INTERNAL` does not mean every employee may read it. Tenant, department, record relationship, and business purpose remain separate conditions.

### 3.4. Processing State and Evidence Trustworthiness

States such as "uploaded," "scanned clean," "classification confirmed," and "published" answer different questions.

| Attribute | Example Values | Must Not Be Inferred Directly |
|---|---|---|
| Ingestion | QUARANTINED, ACCEPTED, REJECTED | ACCEPTED does not mean public |
| Malware scan | PENDING, CLEAN, DETECTED, ERROR | CLEAN does not mean free of secrets |
| Classification | UNCLASSIFIED, PROPOSED, CONFIRMED | CONFIRMED does not prove a contract is signed |
| Publication | PRIVATE, PUBLISHED, REVOKED | PUBLISHED does not bypass subsequent access revocation |
| Document authenticity | Unverified, verified via dedicated workflow | Correct type does not prove an authorized person approved it |

Do not collapse all these dimensions into a single `safe` or `trusted` flag.

## 4. Designing Context-Aware Classification Policies

### 4.1. Policies Are Not Just Extension Mapping Tables

An illustrative tenant configuration might look like:

| Document Type | Accepted Formats | Minimum Protection | Publishable? | Notable Business Conditions |
|---|---|---|---|---|
| PURCHASE_PROPOSAL | PDF, CSV matching allowed schema | CONFIDENTIAL | Not via normal flow | Bound to the exact procurement record |
| APPROVAL_EVIDENCE | PDF matching inspection profile | CONFIDENTIAL | No | Bound to exact decision and exact document version |
| SUPPLIER_CONTRACT | PDF matching inspection profile | RESTRICTED | Not via normal flow | Must not overwrite version already used as evidence |
| PUBLIC_CATALOG_ASSET | JPEG, PNG, PDF matching inspection profile | PUBLIC | Conditionally | Requires content check and separate publication decision |

The levels in the table are choices for the learning scenario. Another organization may have different policies.

A "PUBLIC minimum level" for catalog assets does not require every file of that type to be marked PUBLIC. If a document contains sensitive data, the application must retain a higher level, reject the intended type, or require creating a properly sanitized public version.

### 4.2. Context Affects the Outcome

The same document template may require different protection depending on:

- Tenant and managing department.
- Business record to which the file is attached.
- Draft, signed, or published status.
- Personal data, commercial terms, or internal information present in the content.
- File origin and completeness of classification evidence.
- Current policy along with approved exceptions.

A file with multiple links should not inherit the most permissive policy among related records. Determine an effective combined policy: in the example's linear sensitivity scale, the effective level is no lower than the highest level required by any context.

If a wider-shared version is needed, create a derivative document and review it separately. Do not downgrade the original's label just to satisfy one sharing purpose.

### 4.3. Business Types Have No Single Global Ordering

Sensitivity levels can be compared along the application's scale. Business types cannot be assumed to all rank simply as "high" and "low."

Changing from `APPROVAL_EVIDENCE` to `PUBLIC_CATALOG_ASSET` can simultaneously:

- Expand the audience allowed to view it.
- Remove the requirement to bind to an approval decision.
- Alter evidence retention rules.
- Enable publication or conversion capabilities.

Evaluating a change must compare actual permissions and obligations. Comparing only a `sensitivityLevel` integer misses the impact of business type.

## 5. Who Has Authority to Declare a File's Classification?

### 5.1. Three Information Sources

The system may combine three data groups:

1. **User-proposed:** intended purpose, related record, and expected document type.
2. **System-observed:** format, byte version, parser results, malware scan, and content detection.
3. **Policy or authorized confirmer:** effective type and protection level, sharing scope, exceptions with justification.

Do not turn the first group's input into the third group's decision by renaming a field.

For example, an API accepting `requestedPurpose` is clearer than one letting the client directly update `effectivePurpose`. Distinguishing field names aids design; the server must still enforce permissions and workflows.

### 5.2. Automated Detectors Are Limited Evidence

A detector can spot identification numbers, contact details, or commercial keywords. Those findings help propose protection or route to manual review.

However:

- No detection does not mean no sensitive information exists.
- OCR can miss text inside images or hard-to-read content.
- Encrypted files may prevent full analysis.
- Metadata, hidden pages, or embedded objects may fall outside a detector's scope.
- Document text stating "this is a public document" carries no authorization authority.
- Results must bind to the exact file version and analyzer version that ran.

When evidence is insufficient for a permission-expanding operation, the system should keep the file restricted or queue it for review. Do not use an analysis service error as a reason to assign a low sensitivity level automatically.

### 5.3. Authoritative Metadata Must Be Server-Managed

A record may store:

```json
{
  "fileId": "file-204",
  "tenantId": "tenant-a",
  "businessObjectId": "purchase-request-51",
  "contentVersion": 3,
  "contentDigest": "<original-bytes-digest>",
  "declaredContentType": "application/pdf",
  "detectedFormat": "PDF",
  "requestedPurpose": "PUBLIC_CATALOG_ASSET",
  "effectivePurpose": "PURCHASE_PROPOSAL",
  "effectiveSensitivity": "CONFIDENTIAL",
  "classificationStatus": "CHANGE_PENDING",
  "classificationRevision": 8,
  "classificationPolicyVersion": 14,
  "publicationState": "PRIVATE",
  "accessEpoch": 6
}
```

In this example, the type-change request is pending approval; the effective policy remains `PURCHASE_PROPOSAL / CONFIDENTIAL`.

Tenant, version identifier, confirmation status, and approver must never be taken directly from client-sent fields. Object names, directory paths, or storage metadata labels should likewise not become an independent source of authority outside the policy system.

## 6. Business Invariants to Write Down

For the illustrative application, the following conditions must always hold:

1. Every classification decision binds to a specific file, tenant, and content version.
2. Unclassified files cannot be published externally.
3. Upload permission does not grant permission to downgrade protection or confirm classification.
4. Passing a malware scan does not automatically grant read or public access.
5. Replacing content invalidates evidence that no longer matches the version.
6. Changing type must not allow a business record to bypass a mandatory approval step.
7. Lowering protection or expanding viewers requires an explicitly authorized decision.
8. Previews, OCR outputs, thumbnails, and downloads must obey the effective policy.
9. Repeated requests must not create duplicate decisions or unintended publications.
10. Users lacking object permission must not obtain data merely by knowing a file ID.

The publication condition can be expressed as:

```text
mayPublish =
    actorMayPublishThisFile
    AND currentContentVersionIsAccepted
    AND requiredTechnicalChecksPassed
    AND classificationIsConfirmedForCurrentVersion
    AND effectiveSensitivityAllowsPublicUse
    AND businessPurposeAllowsPublication
    AND releaseApprovalMatchesCurrentContentAndClassification
    AND noActiveRestrictionBlocksPublication
```

This is the example's condition set. Another system must define its own policies rather than assuming every file follows the same workflow.

## 7. Classification Workflow From File Ingestion

### 7.1. Keep Files Private Until Decided

A sound flow includes:

1. Authenticate the sender and verify permission to create a file in the selected record.
2. Store content in a private or quarantined location under a stable version.
3. Create server-managed metadata without granting publication rights.
4. Validate format, processing limits, and required technical checks.
5. Gather business context and content-detection evidence.
6. Evaluate policy, auto-confirm within permitted bounds, or require an approver.
7. Record a versioned classification decision.
8. Only afterward consider actions like attaching, publishing, or exporting.

Do not store a file in a public location while waiting for a background job to relabel it. The "not yet classified" window is also a system state that must be protected.

### 7.2. Classification Decision State Machine

```mermaid
stateDiagram-v2
    [*] --> UNCLASSIFIED
    UNCLASSIFIED --> PROPOSED: Gather proposal and context
    PROPOSED --> REVIEW_REQUIRED: Policy requires review
    PROPOSED --> CONFIRMED: Policy allows auto-confirmation
    REVIEW_REQUIRED --> CONFIRMED: Authorized user confirms
    REVIEW_REQUIRED --> REJECTED: Ineligible
    CONFIRMED --> CHANGE_PENDING: Change requested
    CHANGE_PENDING --> CONFIRMED: Approve change or keep prior decision
    CONFIRMED --> UNCLASSIFIED: New content version arrives
    REJECTED --> [*]
```

The diagram describes the workflow; scan and publication states are managed separately. The auto-confirm branch may only be taken when server-side policy permits it, never by client selection.

For a new version, the system can create a new classification record for that version instead of erasing the old version's history. Storage must preserve the link between each decision and its corresponding content.

OWASP recommends storing workflow state on the server and validating step transitions at endpoints. In this lesson, that means both the classification-change endpoint and the publication endpoint validate current state, even if the UI does not show the action button. See [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

## 8. Changing Classification and Downgrading Protection

### 8.1. Distinguish Proposals From Effective State

When a user requests downgrading `CONFIDENTIAL` to `PUBLIC`, while awaiting approval:

```text
effectiveSensitivity = CONFIDENTIAL
requestedSensitivity = PUBLIC
changeStatus = PENDING
publicationState = PRIVATE
```

Do not update the effective label to PUBLIC first and hope a subsequent job validates it.

When indicators requiring higher protection are detected, the application can apply immediate restrictive measures, such as pausing sharing and routing to review. Distinguish "temporary restrictive measure" from "confirmed classification decision."

### 8.2. Approval Conditions for Changes

In the example, a change that expands view access requires:

- The requester has permission to propose changes on the file.
- The approver has authority to review changes within the correct tenant and context.
- The requester and approver are two distinct subjects.
- Content, metadata revision, and policy match the reviewed request.
- Required evidence is present and still applicable.
- Minimum protection levels or related record conditions are not violated.
- A reason and decision trail are recorded.

A two-person requirement is a policy of the illustrative application, not a default for every classification feature.

Changing type or downgrading a label does not automatically publish the file. After the change takes effect, the publication step must still check permissions and a separate publication decision.

### 8.3. Relabeling Does Not Remove Sensitive Data

If a document contains internal pricing, changing its label to PUBLIC does not make internal pricing disappear. Sharing may involve creating a redacted version with protected data removed and confirming that version separately.

The public version must be inspected on the actual published content, including related components such as metadata, embedded objects, or hidden text. A black rectangle covering text in a preview does not prove the underlying data was removed from the file.

The original retains its protection policy and history. The derivative retains provenance links while receiving its own decision when policy permits downgrading protection.

## 9. Classification Must Pair With Object-Level Authorization

### 9.1. Do Not Check Broad Roles Alone

A user with the `DOCUMENT_REVIEWER` role might only be permitted to view documents for one department or contract group. Authorization must consider all of:

```text
subject + tenant + action + file + businessContext
        + effectiveClassification + currentState
```

Files belonging to `tenant-a` must not be readable by users of `tenant-b`, even when both users hold the reviewer role.

OWASP requires checking permissions for every involved resource. Knowing or guessing an ID is insufficient to gain access to that resource. See [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 9.2. Attaching a File to a Record Is a Separate Operation

Suppose a user has permission to read a file and edit a procurement record. They are not necessarily authorized to attach that file as approval evidence for that record.

The attach operation must verify:

- Permission to use the file for the intended purpose.
- Permission to edit the target record.
- Appropriate tenant, organizational unit, and object relationships.
- Document type accepted by that attachment field.
- Content version and required confirmation state.
- Constraints preventing reuse of supporting documents if required by business rules.

Do not allow clients to change `businessPurpose` to satisfy a mandatory condition and immediately change it back after the record is approved.

### 9.3. Right Type Does Not Mean Valid Evidence

A file classified as `APPROVAL_EVIDENCE` only indicates the intended or confirmed role of the document. It does not by itself prove:

- The approver had authority.
- An approval decision exists.
- The approver agreed to the exact current content.
- The decision has not been revoked.
- The document satisfies all business authenticity checks.

The system must link to an approval record or a separate evidence-verification workflow. Do not set an order's state to `APPROVED` merely because a file carries an "approval minutes" label.

## 10. Java Service Design Illustration

### 10.1. API Accepts Proposals, Not Effective Decisions

The DTO can restrict input:

```java
public record RequestClassificationChange(
        UUID fileId,
        long expectedMetadataRevision,
        BusinessPurpose requestedPurpose,
        Sensitivity requestedSensitivity,
        String reason,
        String idempotencyKey
) {}
```

Users do not pass `tenantId`, `approvedBy`, `classificationStatus`, or `publicationState` for the server to trust and save directly.

The server extracts identity from the authentication context, checks permissions on the file, validates the proposal, and creates a change-request record. That record captures content version, metadata revision, policy, and requested fields.

Do not write:

```java
// Illustrates incorrect implementation.
file.setPurpose(request.requestedPurpose());
file.setSensitivity(request.requestedSensitivity());
file.setApproved(true);
repository.save(file);
```

This code is wrong because it lets a proposal become a decision automatically.

### 10.2. Confirming Changes in a Transaction

The following snippet illustrates the approval step for **an original file and its application-managed derivative group**. The repositories and domain types are contracts to implement, not a standalone runnable program.

`AuthenticatedActor` is constructed from the server-side authentication layer. Storage content uses immutable versions; scan and detection results have been saved against that version identifier.

```java
@Transactional
public ClassificationResult approveChange(
        UUID changeId,
        AuthenticatedActor actor
) {
    ClassificationChange change = changes.lockByTenantAndId(
            actor.tenantId(), changeId)
            .orElseThrow(ChangeNotAccessibleException::new);

    FileRecord file = files.lockByTenantAndId(
            actor.tenantId(), change.fileId())
            .orElseThrow(FileNotAccessibleException::new);

    access.requireReviewClassification(actor, file, change);
    change.requireReviewerDifferentFromRequester(actor.id());

    // Retries may only return results after authorization checks.
    if (change.isApplied()) {
        return results.load(change.resultId());
    }

    change.requirePending();
    file.requireContentIdentity(
            change.contentVersion(), change.contentDigest());
    file.requireMetadataRevision(change.baseMetadataRevision());

    ClassificationPolicy policy = policies.lockCurrent(
            file.tenantId(), file.businessContext());

    change.requirePolicyVersion(policy.version());

    ScanEvidence scan = scans.requireForContent(
            file.id(), file.contentVersion(), file.contentDigest());

    DetectionEvidence detection = detections.requireForContent(
            file.id(), file.contentVersion(), file.contentDigest());

    ClassificationDecision decision = policy.evaluate(
            file, change.requestedClassification(), scan, detection);

    decision.requireAllowed();

    if (decision.expandsAccessOrRemovesProtection()) {
        access.requireDeclassificationAuthority(actor, file, decision);
        change.requireAdditionalReviewEvidence(decision);
    }

    file.applyClassification(decision.classification());
    file.incrementMetadataRevision();
    file.incrementAccessEpoch();
    file.setPublicationState(PublicationState.PRIVATE);

    // Revokes only grants managed by the application gateway.
    gatewayGrants.revokeForLineage(file.lineageId());

    ClassificationResult result = results.create(
            change.id(), file.id(), decision, actor.id());

    change.markApplied(result.id());
    audit.appendClassificationChanged(file, change, actor, decision);
    outbox.appendClassificationChanged(
            file.id(), file.contentVersion(), file.accessEpoch());

    return result;
}
```

Key conditions in the example:

- Queries include tenant and lock objects until transaction completion.
- Operations replacing content or editing metadata also use compatible locking or version checks.
- `evaluate` verifies allowed format set, minimum protection level, scan status, evidence completeness, business context, and active restrictions.
- Scan outcomes `ERROR`, `PENDING`, or version-mismatched evidence must never be interpreted as `CLEAN`.
- `expandsAccessOrRemovesProtection` compares both audience scope and business-type constraints, not merely the order of sensitivity labels.
- Changing classification resets the file to PRIVATE in this model; reopening publication requires a new decision.
- Metadata revision, request status, result, gateway grants, database audit, and outbox all commit or roll back together.

Two different change requests may be proposed against revision 8. Once one request commits revision 9, the other must be rejected due to revision mismatch rather than overwriting the new decision.

In Spring, ensure calls actually pass through transaction management with proper rollback configuration. The annotation in the example does not replace deployment configuration. Return success only after a successful commit.

Revoking grants in the database does not automatically revoke direct download URLs already issued by storage, nor delete already-downloaded copies. Gateway guarantees and those limits are analyzed in the next section.

## 11. Enforcing Classification Across Every File Read Path

### 11.1. One Decision Must Govern All Access Points

The same file may appear via:

- Original download API.
- Previews and thumbnails.
- Search pages or document listings.
- OCR or text extraction APIs.
- Multi-document ZIP exports.
- Emails, webhooks, or outbound data connectors.
- Share links and CDNs.

If downloads check labels while previews serve publicly, the policy is still bypassed.

Access points should rely on authoritative policy, the exact content version, and effective state. Avoid maintaining multiple independent flags such as `isPublic` on the file table, object metadata, and search index without clear synchronization rules.

### 11.2. Classification Does Not Replace Read Permissions

Internal read conditions can be:

```text
mayRead =
    subjectMayAccessTenant
    AND subjectMayReadBusinessObject
    AND classificationPermitsSubjectAndPurpose
    AND contentVersionIsAvailableForThisAction
    AND noActiveHoldBlocksThisAccess
```

A record labeled PUBLIC that has not yet been published still prohibits anonymous access in the example. A CONFIDENTIAL record likewise does not default to allowing all users with an "employee" role.

### 11.3. Signed URLs and Revocation Timing

Signed URLs typically act as time-bound access capabilities: anyone holding the URL can use it under the storage service's rules. Changing a label in the application database does not guarantee immediate invalidation of that URL.

If business requirements demand current-permission checks on every read, use a gateway to:

1. Authenticate the subject or share grant.
2. Read the effective policy.
3. Verify version and `accessEpoch`.
4. Serve only permitted content.

If the gateway checks permissions and then redirects to a time-bound direct download URL, that URL's validity window still exists. Evaluate actual guarantees rather than calling that immediate revocation.

Even with a gateway, the system must define how in-flight downloads are handled when access is revoked. Data previously saved by a recipient cannot be erased merely by changing a label.

### 11.4. Caches Must Reflect Authorization Decisions

Permission caches keyed solely by `fileId` may continue permitting reads after classification changes. Cache keys should incorporate relevant components such as tenant, subject or share scope, content version, policy revision, and access epoch.

If public caches or CDNs have cached content, implement serving cutoffs and cache invalidation workflows. For documents requiring strict revocation, do not place originals in a public cache incapable of checking current policy.

## 12. Derivatives and Extracted Data Also Require Classification

### 12.1. Inheriting Protection Is the Starting Point

The following outputs can expose the same information as the original:

- Contract thumbnails.
- OCR text.
- PDFs converted from office documents.
- Page images.
- Aggregated archive files.
- Search result snippets.

In this lesson's model, derivatives inherit protection no lower than the source and remain subject to related access conditions. Lowering protection requires a dedicated workflow for the derivative itself.

Converting a PDF to images does not make the information public. Removing the uploader's name also does not guarantee sensitive content was removed.

### 12.2. Aggregating Multiple Files

Under the chosen linear scale, the sensitivity of an aggregated export file is no lower than the highest level among its inputs, unless a dedicated decision applies to an individually sanitized and verified output.

However, taking the maximum level is insufficient to decide who can read it. If a person may read only one of two source documents, they are not automatically permitted to read a package containing both. The recipient scope must satisfy permissions for every included input or have a distinct policy-approved authorization basis.

### 12.3. Background Jobs Must Preserve Version Links

A preview-generation job should bind to:

```text
fileId
contentVersion
contentDigest
related classificationRevision or accessEpoch
transformerVersion
outputIdentity
```

Before publishing output, the worker verifies the job still matches the currently servable version. If the file was restricted or had its content replaced, stale jobs must not overwrite current previews or reopen a recently revoked grant.

When sharing to another system, determine recipient-side policy and realistic revocation capabilities. Labeling in the source system does not force the receiving system to enforce the same rules.

## 13. Idempotency, Concurrency, and Policy Changes

### 13.1. Retrying Classification Change Requests

Idempotency keys may be scoped as:

```text
(tenantId, authenticatedRequesterId, operation, idempotencyKey)
```

The original request must bind to file, version, base revision, proposed type, proposed level, and meaningful parameters.

- Same key and same request: return the already-created change record.
- Same key but different file or different labels: report conflict.
- Two concurrent requests with the same key: use a unique constraint and transaction to create only one record.
- Caller lacking current permission: must not receive data merely by holding the idempotency key.

Approving an already-completed request also needs defined behavior. In the example code, an authorized retry returns the existing result; it does not create a new relabeling operation.

### 13.2. Races With Content Version Replacement

Typical scenario:

```text
A: Reviewer views file version 3.
B: Uploader creates version 4 containing additional confidential content.
A: Submits request confirming PUBLIC classification.
```

The system must detect that the approval request binds to version 3. Do not apply it to version 4 merely because the file ID matches.

If an older version remains independently publishable, the decision must specify that exact older version; a "latest" path must not silently substitute the new content.

### 13.3. Races With Policy Updates

A new policy may raise the minimum protection level for contract documents. A pending old request should not commit under an expired policy without explicit transition rules.

The example chooses to require a matching policy version; if mismatched, re-evaluate and re-approve. When policy requires immediate restriction, block access via effective policy or interim measures rather than waiting for a background job to relabel every file.

Late-arriving events must also never roll back revisions. Consumers should check version or epoch and deduplicate by event ID, rather than applying messages blindly in arrival order.

## 14. Auditing and Testing Criteria

### 14.1. Audit Decisions, Not Just Uploads

A classification-change audit record should capture:

- Involved file, tenant, content version, and digest.
- Before and after type and protection level.
- Requester, approver, and server-recorded timestamp.
- Reason, evidence, or record references.
- Policy version and metadata revision.
- Revocation decisions or publication-right changes.
- Outcome: success, denial, or version conflict.

Do not log full sensitive content just to explain why a file received a high classification. Access to audits, previews, processing errors, and filenames must also be controlled.

Signals to monitor may include repeated downgrade requests, toggling back and forth between business types, self-approval attempts, or repeated selection of another tenant's files.

### 14.2. Abuse Case Matrix

The following table describes expected implementation outcomes. It does not claim the illustrative code has been executed as tests.

| Scenario | Expected Outcome |
|---|---|
| Client sends `approved=true` | Does not create an approval decision |
| Renaming a contract to `catalog.pdf` | Does not change effective type or permissions |
| Sending valid MIME type whose content fails policy | Cannot be used for the selected workflow |
| File scans CLEAN but contains internal pricing | Not automatically assigned PUBLIC or published |
| Detector times out or cannot read content | Remains restricted or routed to review; never auto-downgraded |
| Uploader requests label downgrade | Creates proposal only if allowed; does not alter effective permissions |
| Requester self-approves change under two-person rule | Rejected |
| Reviewer from another tenant uses valid change ID | Cannot read or approve the request |
| User switches type to catalog asset to bypass procurement record permissions | Context policy blocks unauthorized access expansion |
| Attaching file of right type belonging to unauthorized record | Rejected at attach operation |
| File labeled `APPROVAL_EVIDENCE` exists without valid approval decision | Record does not automatically transition to APPROVED |
| Reviewer inspects version 3 while version 4 replaces it | Old decision not applied to new version |
| Two changes both target revision 8 | At most one commits; the other handles conflict |
| Same idempotency key but altered proposed labels | Reports parameter conflict |
| Retry of already-committed request | Does not create another decision or reopen publication |
| Classification confirmed PUBLIC but publication not approved | Anonymous access remains blocked |
| Access revoked on original file while calling preview URL | Preview enforces corresponding restrictions |
| Stale preview job completes after accessEpoch increments | Output not published under stale permissions |
| ZIP archive mixes documents with different permission scopes | Permissions verified across all included inputs |
| Stale event arrives after newer classification change | Does not roll back revision or reopen grants |
| Label changes while direct download URL remains valid | Behavior matches architecture's documented revocation limits |

Tests must inspect metadata, effective grants, actual served content, and domain state. Asserting only that an API returns an error is insufficient if the file or preview was already exposed earlier.

Concurrency tests must create actual overlap between operations. Two sequential calls do not prove that locking or revision checks handle conflicts properly.

## 15. Decisions to Finalize Before Implementation

The engineering team should clarify:

- What do the business type catalog and sensitivity scale mean in the product?
- Which fields are proposals, and which are server-side decisions?
- Who is authorized to confirm, change types, downgrade protection, and publish each document group?
- When automated evidence is incomplete, in what state is the file held?
- Which decisions become invalid when content, metadata, or policies change?
- Which read paths must verify current permissions, and are time-limited direct URLs acceptable?
- How do derivatives inherit rights, and who may approve a sanitized public version?
- How does attaching documents affect record workflows?
- Which keys and versions identify retries, stale events, and concurrent operations?
- Is auditing sufficient to explain why a specific version was once shared with a specific group?

In the procurement scenario, a document does not become public content because of the name `product-guide.pdf`, a CLEAN scan result, or a sender-chosen label. It may only be used under the type and scope confirmed by policy for that exact content; every permission-expanding action continues to be governed by corresponding business rules.
