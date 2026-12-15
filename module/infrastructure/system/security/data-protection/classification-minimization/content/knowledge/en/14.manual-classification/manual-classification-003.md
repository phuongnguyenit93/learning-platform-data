# User guidance

## 1. Opening scenario: users need guidance before labeling

An instructor on a learning platform uploads three files:

1. `CourseOverview.pdf`: a syllabus approved for publication by the content team.
2. `TermScores.xlsx`: a gradebook containing student IDs, emails, test results, and comments.
3. `CertificateVerification.zip`: scanned identity documents used for a specific certificate verification workflow.

The interface shows only one required field: **"Classification: Public / Internal / Confidential / Restricted."** There is no explanation and no examples. The instructor selects `INTERNAL` for all three files because they all serve internal work. A week later, they send the folder link to an external accreditation collaborator.

The problem is not merely that the user picked the wrong label. **The system shifted the burden of interpreting complex policy into a contextless menu**, then treated that selection as a sign that the user understood the sharing scope. One-time slide training is also unlikely to help an instructor realize a ZIP file containing ID documents must be handled differently from a public syllabus.

**User guidance** in manual classification is the set of content, questions, examples, signals, and workflows that help data creators or custodians **understand what they are classifying, pick the right label, know what to do next, and know when to consult an authorized person**. Good guidance appears right when the user makes a decision, not solely inside a long policy document.

The goal is not to turn users into security experts, but to help them make the right decisions within their scope of responsibility; sensitive decisions must have **additional checkpoints and verification**.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, this lesson belongs to the **Manual classification** chapter. Guidance must connect the entire lifecycle: **inventory, sensitivity labeling, defining purpose and sharing scope, masking, collection limits, retention, deletion, and protecting logs, copies, and test data**.

### Learning objectives

After this lesson, learners can:

1. Explain the role of user guidance in human-executed data classification workflows.
2. Design guidance that helps distinguish **classification level**, **data category**, **processing purpose**, **sharing permissions**, and **retention period**.
3. Translate taxonomy and policy into questions, examples, brief messages, and actionable steps in the UI.
4. Help users choose labels for mixed documents, copies, exports, logs, archives, test data, and derived data.
5. Design paths for when users do not know the label, encounter conflicts, wish to downgrade a label, or need external sharing.
6. Combine automated suggestions with manual verification without treating a confidence score as the final decision.
7. Build help documentation, message templates, training processes, and classification error feedback.
8. Measure guidance quality by actual classification outcomes rather than merely form completion rates.

## 2. User guidance is not just label definitions

### 2.1. Four components that must work together

| Component | Role | Example |
| --- | --- | --- |
| **Policy** | Defines requirements and responsibilities | "Do not publish identity documents via public links" |
| **Taxonomy** | Provides classification tiers, tags, and criteria | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` |
| **User guidance** | Helps users recognize, decide, and know the next action | "File contains individual student grades? Select at least the protection level for personal data per policy" |
| **Technical enforcement** | Checks and enforces permissions, scope, approvals, retention | API blocks public links for files not verified as publishable |

No single part fully replaces the other three. A pretty tooltip while the system still allows creating a public link to a sensitive file is **insufficient guidance**. Conversely, blocking every action without explaining why can drive users to send files over personal email or store them in poorly controlled places.

### 2.2. Direct action rather than just warning

A "Sensitive data detected" message has little value if users do not understand:

- Which data or data category makes the file sensitive?
- Which choices are permitted?
- Can a version stripped of unnecessary info be created?
- Who may receive it, and until when is view or download access granted?
- What should be done if the detector is wrong or the file is a special case?

Good guidance presents **reason + action + consequence + path when uncertain** in the user's own work language.

### 2.3. Guidance must account for multiple roles

| Role | Common decisions | Information needing guidance |
| --- | --- | --- |
| Creator/uploader | Pick initial label, purpose, recipients | Data examples, how to spot sensitive content |
| Data owner | Verify label, review purpose changes | Criteria, impact, derived data, permission scope |
| Sharer | Choose partner, permissions, and link type | Effective access, minimal file, sharing expiration |
| Approver | Consider downgrades or exceptions | Evidence, risk, lower-data alternatives |
| Support staff | Answer questions on ambiguous labels | Diagnostic questions, escalation channels; never ask to send secrets in tickets |
| Ops/IT | Implement configs, check copies | ACLs, logs, cache, previews, retention, and recovery |
| External recipient | Use data within scope | Permitted purpose, no onward sharing, handling when task ends |

There is no need to put full technical details of ABAC, object storage permissions, or law onto an instructor's upload screen. Guidance should be **layered**: a short sentence right at the action, examples upon expanding, and full documentation when needed.

## 3. A taxonomy clear enough for users to pick labels

Suppose an organization approves four illustrative tiers:

| Label | User-friendly explanation | Example | What users must remember |
| --- | --- | --- | --- |
| `PUBLIC` | **Approved for publication** to everyone via official channels | Published syllabus, public course schedule | "Contains no internal content, hidden comments, or personal data outside publication scope" |
| `INTERNAL` | **For internal operations only** by personnel with assigned duties | Curriculum drafts, internal teaching plans | "'Internal' does not mean every employee may read it" |
| `CONFIDENTIAL` | **Needs restricted viewers** because it holds personal data or protected business info | Gradebooks, student emails, support tickets | Share with specific people/groups; do not issue public links |
| `RESTRICTED` | **Severe consequences if exposed or altered**; only via approved flows | Verification IDs, auth secrets, sensitive investigation data | Do not self-export, download, or send externally merely because you have access |

These are **training examples**, not a mandatory classification scale for all organizations. Label names, conditions, and measures must match the unit's approved taxonomy.

### 3.1. Choosing a label is not based solely on filename

Guide users to inspect **actual content and context**:

- `CourseOverview.pdf` can be public **after publication approval** and metadata checks.
- `CourseOverview-Draft.docx` remains a draft even though its name resembles the published version.
- `scores.xlsx` may have multiple sheets, one of which is hidden or has comments containing personal info.
- `error-log.txt` may contain tokens, emails, or submission content despite being called a "technical log."
- `verification.zip` may hold sensitive inner files even though the archive name does not say so.

**UI Tip:** "Open the file and check all pages, hidden sheets, comments, attachments, metadata, and the final export before confirming the label. If you cannot check everything, select 'Needs Review.'"

### 3.2. Distinguish level from category tag

The label `CONFIDENTIAL` states the **general protection level**. Tags `personal_data`, `assessment_result`, `authentication_data`, and `payment_record` state the **data category**.

A file can simultaneously have:

```yaml
classification:
  level: CONFIDENTIAL
  categories:
    - personal_data
    - assessment_result
  integrity_impact: HIGH
```

Users should not pick `PUBLIC` merely because the `personal_data` tag is already present, or vice versa. Each component supplies different information to policy.

### 3.3. Labels do not replace purpose and retention

Two gradebooks both marked `CONFIDENTIAL` can have different purposes, recipients, and retention periods: one official copy for issuing certificates, one temporary export for a reconciliation session. A label does not itself define:

- Why the file must exist.
- Who should receive which copy.
- How long to keep it and which event ends the purpose.
- Whether copies exist in email, logs, backups, or test.

Guidance should ask for **purpose** and **retention** alongside or after classification, without turning everything into a single label-only menu.

## 4. Question framework for users to self-classify

Instead of expecting users to memorize long definitions, provide an **ordered set of questions**.

### 4.1. Six practical questions

**Question 1 — Which object am I classifying?**

Is it an original file, folder, export, multi-part document, data in logs, or a derived dataset? Have you inspected the exact content of the **version to be shared**?

**Question 2 — What is in the content?**

Are there personal identities, grades, financial records, ID documents, tokens, passwords, third-party data, unpublished internal info, or contractual confidentiality terms? Can multiple fields be linked to identify an individual?

**Question 3 — If the data is exposed or altered, what happens?**

Is the consequence mere inconvenience, or could it lead to account takeover, erroneous certificate issuance, financial loss, loss of rights, privacy invasion, or breach of obligations?

**Question 4 — Who is this data for and why?**

Has it been approved for public release? Only the assigned team, the class instructor, the learner who owns the record, or a partner with a specific duty? Can the shareable portion be separated from the original file?

**Question 5 — Have I checked everything?**

Does the file contain archives, hidden sheets, comments, images, audio, weak OCR, metadata, old versions, or unreadable content? If not, **"saw no sensitive data" must not be interpreted as "contains no sensitive data."**

**Question 6 — When is review by an authorized person required?**

When wanting to publish publicly, downgrade a label, share sensitive data externally, bypass retention requirements, or when the source/application auto-suggests conflicting signals.

### 4.2. Decision flow diagram for users

```mermaid
flowchart TD
    A["Create / receive / prepare to share data"] --> B{"Inspected content and purpose?"}
    B -->|"Not yet / unreadable"| U["Select NEEDS REVIEW<br/>keep restricted access"]
    B -->|"Yes"| C{"Contains access secrets, IDs, or especially sensitive data?"}
    C -->|"Yes"| R["Propose RESTRICTED<br/>via appropriate workflow"]
    C -->|"No"| D{"Contains personal data, grades, or protected content?"}
    D -->|"Yes"| F["Propose CONFIDENTIAL<br/>and specific recipients"]
    D -->|"No"| E{"Approved by owner for public release of this exact version?"}
    E -->|"Yes"| P["May propose PUBLIC<br/>check metadata and permissions"]
    E -->|"Not yet"| I["Propose INTERNAL<br/>or level per policy"]
    R --> H["Check permissions, purpose, retention, and copies"]
    F --> H
    P --> H
    I --> H
    U --> H
    H --> K["Policy enforcement / owner review when needed"]
```

This is a **memory-aid diagram for assessment**, not a rulebook to apply automatically to every organization. A document with personal data may still have valid publication cases with specific scope and conditions; a record in a particularly sensitive category may require special rules. Users must rely on the organization's effective taxonomy and workflows.

### 4.3. Classifying under uncertainty

Do not force users to guess a label just to get past an upload step. Allow selecting:

- `NEEDS_REVIEW`: insufficient basis; needs owner/steward assessment.
- `UNKNOWN_CONTENT`: system could not read the entire file.
- `CONFLICT`: owner and detector or two policies reached different conclusions.

These are **workflow states**, not classification tiers replacing `PUBLIC`/`CONFIDENTIAL`. While awaiting review, the system must apply **temporary permissions commensurate with risk**, preventing accidental publication.

## 5. Guidance at critical moments of action

### 5.1. Upon creation or upload

An effective interface should provide:

1. Upload purpose (e.g., "Submit assignment," "Publish syllabus," "Verification evidence").
2. Suggested label based on source and data category, while **never trusting client-asserted values**.
3. Brief explanation for each label and relevant examples.
4. An "I'm not sure / need help" option.
5. Clear notice of how the label affects access and sharing permissions.
6. Automated or owner review step if risk is high.

Do not ask a user uploading homework "Do you want this file to be PUBLIC or INTERNAL?" if the business logic already dictates submissions must be restricted to the student and instructor. **Use available context to reduce unnecessary decisions.**

### 5.2. Upon changing labels

Changing `CONFIDENTIAL → PUBLIC` has different consequences from `INTERNAL → CONFIDENTIAL`.

Guidance for a downgrade operation should ask:

- What content was deleted, redacted, or approved for publication?
- Have the final file, version, metadata, hidden sheets, and embedded objects been checked?
- Who confirmed the initial label?
- Is there data subject to contractual obligations or special sharing restrictions?
- Who has approval authority and can the system revoke old links?

For upgrades when sensitive data is detected, the system may need to **restrict permissions immediately** before review finishes depending on policy. Never tell users to pick a lower label just to "make the file openable."

### 5.3. Upon external sharing

Users often think "having read permission means I can forward it." Guidance must clarify that **receiving permissions and onward sharing permissions are two separate decisions**.

Before creating a link or sending a file:

| Displayed question | Reason |
| --- | --- |
| "Who are the specific recipients?" | Avoid identity-unbound links |
| "What task do they need the data for?" | Identify purpose and scope |
| "Do they only need to view, or download/edit?" | Minimize granted actions |
| "Can a version stripped of unnecessary info be sent?" | Enforce minimization |
| "Until when does the link need to remain valid?" | Avoid permissions lingering past the project |
| "Does the data have external sharing conditions?" | Trigger appropriate approval |
| "Have you verified the file's version and metadata?" | Prevent releasing drafts or hidden data |

This guidance does not mean every expiring link is safe: an `anyone_with_link` URL expiring after one day can still be forwarded and used during that day.

### 5.4. Upon exporting or creating derived copies

The UI should suggest: **"Export only the rows/columns/pages needed for the current purpose."**

A course completion rate report may need only `course_id`, reporting period, and counts. There is no need to export emails, addresses, or verification photos merely because the source table holds those fields.

After creating a new copy, users must assess the **actual content of the derived copy**, rather than carrying over a low label automatically. If a PDF merely hides text behind black rectangles while the text remains copyable, it has not been safely redacted.

### 5.5. Upon end of purpose or deletion request

Messages should help users understand:

- Label and retention period are two distinct attributes.
- Data retained for function/obligation is evaluated differently from temporary exports.
- End of purpose may require handling files, versions, trash, search indexes, caches, and copies.
- Some backups or copies sent to partners require separate processes; do not promise immediate deletion everywhere without verification.
- If a hold or retention obligation exists, it must be evaluated by an authorized person rather than simply clicking "keep forever."

## 6. Writing concise in-interface guidance

### 6.1. Microcopy formula

A helpful message typically comprises four parts:

**What is happening → Why it matters → What can be done → How to get help.**

Example:

> "The file may contain individual academic results. To prevent accidental sharing, we have blocked public links. Please specify the assigned instructor or create an aggregated report stripped of personal data. If this document is approved for publication, submit a label review request."

Avoid terms like `ABAC`, `DLP`, or `confidence 0.823` if users do not need them to decide. Provide technical details in a detail panel for reviewers or operations.

### 6.2. Examples of helpful vs. unhelpful messages

| Scenario | Unhelpful message | Actionable guidance |
| --- | --- | --- |
| Choosing label on upload | "Select label." | "Does the file have emails, grades, or individual student records? Pick the protection level for personal data; see examples." |
| Creating public link | "Policy violation." | "This file is not approved for public release. Choose specific recipients or request an owner review." |
| Scanner cannot read ZIP | "Scan failed." | "We could not inspect the archive's contents. The file is held in a restricted area; please submit a classification request." |
| Downgrading label | "Are you sure?" | "Downgrading may broaden viewers. Have you removed sensitive content from the final file and received owner approval?" |
| Exporting gradebook | "Export complete." | "The export has 6 fields; 3 contain personal data. Would you like to export only course code, status, and count?" |
| Sharing expiration | "Access expired." | "The link has expired. If collaboration still needs to continue, request re-issuance for the specific purpose and recipients." |
| Deletion request | "Deleted." | "The primary file has been processed; version history and backups are tracked under the applicable retention workflow." |

Deletion status must reflect **system truth**: never display "processed all copies" if unverified.

### 6.3. Avoid misleading messages

Avoid phrases such as:

- "100% safe to share" because a model reported a high score.
- "No PII detected" when the scanner failed to read pages or archives.
- "Encrypted, therefore unrestricted."
- "Internal means everyone in the company."
- "Anonymized" when names were merely swapped for mappable codes.
- "Delete complete everywhere" when the file was only removed from the UI.

Replace with qualified descriptions: **"Not detected in scanned portion," "Needs final version verification," "Pending review,"** or **"Link restricted; downloaded copies require separate handling."**

### 6.4. Logical information order

In tight UI spaces, prioritize:

1. Current label and brief meaning.
2. Permitted or blocked next actions.
3. Specific reason, without disclosing sensitive data to unauthorized users.
4. Option to change selection or request review.
5. "Why?" link to full guidance if needed.

Do not force users to scroll through dozens of clauses before a routine action. Conversely, high-consequence actions like sending ID documents externally warrant an extra confirmation or proportional approval step.

## 7. Guidance for different data situations

### 7.1. Common workplace examples table

| Asset/situation | What to inspect | Directional choice | What to do next |
| --- | --- | --- | --- |
| Published syllabus | Approved version, metadata, and edit history | May propose `PUBLIC` | Verify final file and release channel |
| Exam draft | Unpublished; impact if leaked before exam | `INTERNAL` or higher protection per policy | Authoring team only; review upon release |
| Student gradebook | Grades, emails, student IDs, comments | `CONFIDENTIAL` with relevant tags | Class/assignee permissions; protect integrity |
| Verification ID image | Sensitive identity data | Consider `RESTRICTED` | Approved verification flow only and separate retention |
| Login logs | May contain IPs, IDs, tokens, or errors | Cannot classify solely from name "log" | Remove secrets, minimize info, and restrict viewers |
| Unreadable ZIP | May contain multiple files or unknown data | `NEEDS_REVIEW` with restricted permissions | Do not self-publish or downgrade |
| Completion rate report | Data can be aggregated by group | Reassess exported copy after aggregation | Check small groups, inference, and accuracy |
| Export for reconciliation | Temporary copy from source system | Label per actual content | Keep only needed fields, TTL, and deletion path |
| Dev/test data | Might be a production copy | Do not auto-downgrade for test environment | Prefer synthetic; handle real copies per policy |
| Partner contract file | Confidentiality clauses and sharing terms | Per applicable taxonomy and contract | Specify recipients, purpose, duration |
| Support screenshot | May expose emails, tokens, personal screens | Classify after viewing image and metadata | Mask/redact unneeded parts before sharing |
| File copied from another folder | Retains source content and obligations | Do not auto-reduce label by new location | Check ACL/links and label of new copy |

Labels in this table are **starting guidance**, not substitutes for inspecting content, contracts, and applicable rules.

### 7.2. Mixed documents and "highest label"

If a file has both public sections and one page containing student phone numbers, users must not choose `PUBLIC` just because **most of the content** is non-sensitive. When separate per-section permissions cannot be enforced, the original file must be protected commensurately with the part needing protection.

To share the public portion:

1. Create a **new copy** containing only needed content.
2. Actually redact or remove sensitive parts.
3. Check comments, hidden sheets, attachments, metadata, and text layers.
4. Label the **new copy** by its content and purpose.
5. Keep the original and its original label in an appropriate area.

Do not automatically downgrade the entire source after producing a trimmed copy.

### 7.3. Pseudonymized or masked data

A table replacing emails with `learner_id` can still be linked to learners. Masking several digits only limits **what the viewer sees**, not necessarily making the data completely anonymous.

Guidance should state: "If another person or system can still link this code to a real person, continue evaluating it as identifiable data and share strictly per purpose." Do not treat "hashed," "masked," or "tokenized" as guarantees for public release.

### 7.4. Documents containing authentication secrets

Tokens, passwords, recovery codes, private keys, or bearer credentials in files/logs require special controls. **Never ask users to paste secret values into classification forms or support tickets.**

If secrets are found stored or shared in the wrong place:

- Limit further dissemination.
- Notify responsible teams per incident response workflow.
- Assess credential revocation/rotation if exposure risk exists.
- Handle related logs, copies, history, and destinations.

Applying `RESTRICTED` does not by itself remediate an already exposed credential.

## 8. Interaction between automated suggestions and manual classification

### 8.1. Model suggests, user confirms, and policy enforces

A system may suggest:

```json
{
  "objectId": "OBJ-741",
  "suggestedLabel": "CONFIDENTIAL",
  "reasonCategories": ["personal_data", "assessment_result"],
  "modelVersion": "classification-model-v3",
  "scoreType": "raw_model_score",
  "score": 0.87,
  "scanStatus": "PARTIAL",
  "reviewState": "NEEDS_REVIEW"
}
```

Because `scanStatus=PARTIAL`, the UI must report that the system could not read everything. **`score=0.87` must not be described as "87% sure the file is safe,"** especially when `scoreType` is an uncalibrated model score.

### 8.2. Do not display false confidence

Phrases to avoid:

- "AI is sure this is PUBLIC."
- "No personal data found" while OCR failed.
- "Click confirm to bypass protection" when the user lacks downgrade authority.

Appropriate explanation:

> "The system found indicators of personal data in the inspected portion. Some pages could not be read. We recommend keeping restricted permissions and requesting the owner to confirm the label."

Information displayed to users **without permission to view content** should stay high-level, avoiding using the alert itself to leak password strings, ID numbers, or other people's names.

### 8.3. Handling disagreements between user and detector

Do not force users to accept every model prediction. Allow structured feedback:

| Situation | Action |
| --- | --- |
| Detector assigns high tier to approved aggregated data | User submits review request citing transformations and supporting evidence |
| User selects PUBLIC yet detector finds PII signals | Temporarily restrict per policy; route to owner/steward verification |
| User selects CONFIDENTIAL due to high sensitivity yet detector misses it | Do not auto-downgrade; record evidence and improve detection |
| Detector cannot read ZIP | Keep unverified state; use safe assessment flow |
| Owner and policy conflict | Resolve via authorized party; never let client decide the winner |

Feedback for model improvement should store only minimal data with a separate purpose and retention. Never treat one person's feedback as proof the model is always wrong/right.

## 9. UX design that helps users reduce errors

### 9.1. Progressive disclosure

For routine actions, present **short sentences and business-relevant examples** first. Expand detailed definitions, exception examples, and legal policies only when requested by the user or when the system identifies a high-risk situation.

For example, a course material upload workflow may default to handling as internal/authorized educational data; only require the instructor to decide on public release when they explicitly select "Publish material."

### 9.2. Defaults must not mislead

A default value can reduce clicks, yet must rest on **well-founded context**:

- Student submissions: never default to `PUBLIC`.
- Syllabus drafts: never default to published.
- Files in verification zones: default to restricted permissions until reviewed.
- New documents from unknown sources: unverified status and appropriate policy.

Do not let users click "Continue" past an overly low default without understanding consequences. High-risk actions should have independent enforcement checks.

### 9.3. Clear language and counter-examples

Definitions of "confidential data" should include **positive examples** and **negative counter-examples** tailored to work:

| Question | Potentially relevant | Insufficient on its own |
| --- | --- | --- |
| "Is there personal data?" | Learner emails, individual grades, ID photos | Merely having `@` in a dummy string |
| "Is the document approved for release?" | Final version and approval decision exist | Merely sitting in a folder named `Public` |
| "Is the file test data?" | Synthetic data created and verified by QA | Merely being in a folder named `test` |
| "Is the data anonymous?" | Proper identifiability and linkage assessment exists | Merely replacing email with an ID |

Counter-examples curb users inferring classification from filenames, folder locations, or padlock icons.

### 9.4. Accessibility and localization

Guidance needs:

- Never rely on color alone: `RESTRICTED` cannot be indicated solely by a red background.
- Descriptive text for screen readers, logical focus order, and clear error messages.
- Consistent Vietnamese terminology and, where needed, explanations of English label names.
- Avoid content appearing only on hover on touch devices.
- Avoid default buttons causing accidental acceptance via keyboard.
- Short versions for mobile and links to full guidance.
- Validate translations with domain practitioners; avoid machine-translating labels into misleading phrasing.

Usability matters to label integrity: a hard-to-read menu or color-only alert can cause mislabeling.

### 9.5. Avoid "alert fatigue"

If every time a user opens a document they must click "I understand," they may dismiss alerts even in genuinely dangerous situations.

Prioritize **event-driven alerts on risky actions** such as first-time external sharing of personal data, downgrading a label, or opening a public link. Limit repeating notices that do not alter decisions, while keeping controls where necessary.

## 10. Review workflows and accountability when help is needed

### 10.1. Flow for handling ambiguous situations

```mermaid
flowchart TD
    A["User unsure of label / detector conflict"] --> B["Save asset with appropriate temporary permissions"]
    B --> C["Submit request with object ID, purpose, recipients"]
    C --> D["Owner/steward inspects content and source"]
    D --> E{"Sufficient basis to confirm?"}
    E -->|"No"| F["Request additions / specialist assessment"]
    F --> D
    E -->|"Yes"| G{"Request involves sharing, downgrade, or exception?"}
    G -->|"Yes"| H["Approve per authority and rules"]
    G -->|"No"| I["Confirm label and update catalog"]
    H --> I
    I --> J["Check effective permissions and retention"]
    J --> K["Notify outcome, store evidence, close review"]
```

The review flow does not stop when the owner picks a label. **Effective permissions, links, recipients, and copy states** must match the decision.

### 10.2. Roles and permissions

| Role | Can do | Must not do by default |
| --- | --- | --- |
| File creator | Propose label, declare purpose and data category | Self-authorize public release of personal data or downgrade regardless of policy |
| Data owner | Verify content, need, and recipient groups | Override all contractual/legal obligations |
| Data steward | Support taxonomy, resolve conflicts, and ensure label quality | Self-grant access beyond responsibilities |
| Security/privacy/legal per scope | Assess high-risk cases or relevant grounds | Replace all of the owner's business decisions |
| Platform administrator | Technical configuration per permitted decisions | Assign low label just to fix a permission error |
| Independent reviewer | Reconcile decisions against policy/evidence | Use data copies for unrelated purposes |

A small organization may combine certain roles under charter, yet must maintain approvals and independent checks **proportional to risk**.

### 10.3. Exceptions must be justified

Sometimes users want to share a `CONFIDENTIAL` file with a verified partner. This is not inherently wrong if purpose and conditions fit, but it must undergo **assessment of specific scope and recipients**. Guidance requires:

1. Stating which data and what work must be done.
2. Specifying recipients, required actions (view/download/edit), and expiration.
3. Explaining why aggregated or redacted versions cannot be used.
4. Identifying owner and risk reviewer when appropriate.
5. Recording decision, enforcement mechanism, and revocation milestone.
6. Verifying exports, links, permissions, and closure status once finished.

An "exception approved" ticket **does not replace processing grounds and applicable obligations**. Do not downgrade the source label merely to permit one special case; a scoped copy may be created and separately authorized per workflow.

### 10.4. Review timelines

Priority levels should be published based on **impact and urgency**—for instance, risk of accidentally making identity data public is handled faster than debating label wording on a low-risk draft. Avoid arbitrary hour-count SLAs in guidance if the organization has not finalized the workflow.

Status notices should state who is responsible and what the user can do **safely while waiting**, avoiding nudging them to move files to unapproved channels to get work done.

## 11. Guidance must not create additional sensitive data

### 11.1. Justification forms must not ask users to paste raw data

A review form should require:

- Object ID, version, repository.
- Processing purpose, data categories, proposed label.
- Recipient group/party and needed operations.
- Reason for uncertainty or downgrade request.
- References to evidence within authorized areas.

Never require pasting **passwords, tokens, full ID numbers, all student emails, or raw record contents** into ticket descriptions. Ticket attachments must also be classified, protected, and subject to retention.

### 11.2. Guidance logs and telemetry

To improve UX, systems may count label selections, alerts triggered, guidance opens, or review submissions. Do not by default record every interaction, file content, or full user inputs.

Minimal metadata example:

```json
{
  "event": "classification_guidance_used",
  "guidanceVersion": "manual-label-guide-v2",
  "workflow": "external_share",
  "objectRef": "OBJ-741",
  "oldLabel": "INTERNAL",
  "requestedLabel": "PUBLIC",
  "outcome": "REVIEW_REQUIRED",
  "reviewRef": "REV-2026-18"
}
```

Although free of payloads, `objectRef`, review IDs, or sharing actions can still link to individuals. Logs must have access control, retention limits, and decision integrity protection.

### 11.3. Training materials and screenshots

Guidance examples should use **synthetic** names, addresses, and gradebooks, not production screenshots holding real people's data. When updating help articles, check screenshots for session tokens, student names, or sensitive access URLs.

Teaching classification must itself obey **data minimization**; do not copy real user records into wiki repositories as examples.

## 12. Guidance on copies, versions, and derived data

### 12.1. "Source labeled" does not mean copies are safe

When a file is:

- Copied to another folder.
- Downloaded and emailed.
- Exported as CSV, PDF, or image.
- Used to generate previews, search indexes, OCR text, or embeddings.
- Synced to personal devices.
- Included in backups or tests.

Users need to know **copies or new objects may require separate classification and controls**. An export may hold less data, more data (from joining sources), or stripped tags compared to the original.

### 12.2. Guidance before creating a copy

Short UI prompt:

> "You are about to create a copy. Please confirm the purpose, recipients, and required fields. The source label does not replace checking content and permissions at the new location."

For `RESTRICTED` files, approved workflows may be required or unsuitable copy types/recipients blocked. Users cannot personally verify every cache/index copy; systems and operations teams need supplementary controls.

### 12.3. Version control

An approved `PUBLIC` syllabus might have a new revision inserting student results in an appendix. **Prior-version approval must never be used to auto-publish a new version** without inspecting its content.

Guidance must state clearly: "Whenever content or purpose changes affect the label, request reclassification." In versioned systems, decisions should bind to object/version rather than filename alone.

### 12.4. Reminding users about invisible data

At export time:

| Format | Places to check |
| --- | --- |
| Word | Comments, track changes, author, hidden content |
| Excel | Hidden sheets, formulas, pivot caches, named ranges, external links |
| PDF | Text layer, attachments, form data, metadata |
| Slide | Speaker notes, embedded objects, off-slide items |
| Image/video | EXIF, coordinates, thumbnails, subtitles, background audio |
| ZIP | Inner files, paths, multiple versions, and unreadable data |
| Log/export | Tokens, pre-signed URLs, personal IDs, error payloads |

Manual inspection of every large file is impractical; hence the need to combine **user guidance, scanning tools, and enforcement gates**.

## 13. Guidance on retention and purpose-bound deletion

### 13.1. Distinguish "sensitive file" from "long-retention file"

`RESTRICTED` does not mean keep indefinitely, nor does it mean delete immediately. Duration depends on:

- Current business purpose.
- Trigger event starting the clock: closing ticket, ending term, completing transaction, etc.
- Related obligations or contracts.
- Scoped approved exceptions.
- Processes for handling backups, copies, and derived data.

**User guidance:** "If you do not know the retention period, choose the approved policy for the data type or ask the owner to confirm. Do not arbitrarily set 'keep forever just in case.'"

### 13.2. Temporary export deletion scenario

An academic affairs team creates `scores-for-review.csv` for reconciliation during a term:

1. Select label matching content and restrict recipients.
2. Declare purpose `assessment_reconciliation` and the event ending the reconciliation batch.
3. Export only necessary columns.
4. Once complete, revoke links and process the file under retention policy.
5. Check places copies may remain: email, synced folders, downloads, trash, versions, search indexes, and backups.
6. Record actual state; if backups follow separate retention limits, state that accurately.

Attaching `CONFIDENTIAL` does not automatically delete a file when purpose ends unless lifecycle policies and workflows are executed.

### 13.3. When valid deletion or hold requests arrive

Users must not interpret legal obligations themselves via "Delete all now" or "Legal hold forever" choices. A process is needed to identify specific data, basis, approver, deadline/review milestone, and copy handling.

In the UI, a message could read:

> "The deletion request is being checked against data category and retention policy. Eligible files will be processed; data that must be kept under obligations is managed separately with a review milestone."

Do not claim a request is fully fulfilled everywhere while files or versions remain in unchecked areas outside scope.

## 14. Multi-tiered guidance documentation suite

### 14.1. Tier 1 — In-product tips

Placed beside label choices or sharing actions. Content:

- One-sentence definition.
- One task-specific example.
- Permitted actions or those requiring approval.
- "I'm not sure" link.

This tier serves **immediate decisions**.

### 14.2. Tier 2 — Quick reference

A short guide page featuring identification tables and question flowcharts. Suitable for instructors, support staff, content operations, or frequent data exporters.

Suggested layout:

| I am handling… | Quick check | Next step |
| --- | --- | --- |
| Published material | Correct version, no hidden data left? | Follow `PUBLIC` release workflow |
| Student records | Individual-level info present? | Keep restricted permissions, share per task |
| Verification evidence | ID documents or especially sensitive data? | Route to high-protection flow and owner review |
| Statistical reports | Small groups or linkable keys present? | Assess inference and accuracy |
| Logs/test/exports | Unremoved PII or secrets present? | Reduce content, check recipients and retention |
| Unreadable/uncheckable | Encrypted content, scan error? | `NEEDS_REVIEW`; do not release broadly |

### 14.3. Tier 3 — Playbook for data owners/reviewers

Deeper documentation including:

1. Taxonomy, formal definitions, and exception examples.
2. Label–permission–context–recipient matrix.
3. Guide for classifying mixed documents, privacy, and integrity impact.
4. Release/downgrade approval workflows.
5. Retention, deletion, holds, and reading lineage.
6. Audit, evidence sources, resolving conflicts, and incidents.
7. Review schedule and how to update guidance documentation.

### 14.4. Tier 4 — Support and training

Support staff need short diagnostic questions, e.g.:

- "Are you creating a new version or re-sending an already approved copy?"
- "Does the file have individual-level data or only aggregate figures?"
- "Do recipients need to view, edit, or download?"
- "Are there unchecked versions, comments, or hidden sheets?"
- "Can you send a file reference instead of the raw file through the ticket?"

When uncertain, support must **route to an authorized person** and never advise "pick a lower label to proceed."

## 15. Structured guidance templates for products

### 15.1. Guidance configuration file

```yaml
manual_classification_guidance:
  version: manual-label-guide-v2
  language: vi
  taxonomy_ref: data-classification-policy-v3
  owner: data-governance
  labels:
    PUBLIC:
      short_description: Approved for publication
      example_key: published_course_material
      requires_publication_approval: true
    INTERNAL:
      short_description: For internal use within assigned scope only
      example_key: curriculum_draft
      external_share: review_required
    CONFIDENTIAL:
      short_description: Personal or business data requiring restriction
      example_key: learner_assessment_records
      public_link: denied
    RESTRICTED:
      short_description: Data with severe impact if exposed or altered
      example_key: identity_verification_document
      public_link: denied
      external_share: special_review
  unknown_content:
    action: needs_review_with_restricted_access
  triggers:
    - upload_new_object
    - content_version_changed
    - classification_downgrade_requested
    - external_share_requested
    - purpose_changed
    - retention_due
  review_route: approved_data_steward_workflow
```

This configuration is **illustrative of desired content and behavior**, not a self-executing system schema. Strings like `public_link: denied` must map to real policies on APIs, storage, and link sharing. Do not place secrets, personal emails, or file contents in configuration files.

### 15.2. Data contract between UI and backend

A label proposal request:

```json
{
  "objectId": "OBJ-741",
  "objectVersion": "v3",
  "proposedLabel": "CONFIDENTIAL",
  "categoryTags": ["personal_data", "assessment_result"],
  "purposeId": "course_assessment",
  "reviewRequested": false
}
```

The backend **must not trust the entire request as an approved decision**. Caller identity, label-editing authority, taxonomy source, content state, version changes, and policies must be verified on the trusted side.

Response may take the form:

```json
{
  "objectId": "OBJ-741",
  "state": "REVIEW_REQUIRED",
  "effectiveProtection": "RESTRICTED_PENDING_REVIEW",
  "reasonCode": "LABEL_CONFLICT_WITH_CONTENT",
  "guidanceKey": "request-owner-review",
  "reviewReference": "REV-2026-18",
  "permittedActions": ["VIEW_WITH_AUTHORIZATION"]
}
```

Identifiers are illustrative only. The UI should use `guidanceKey` to display content in the appropriate language. `permittedActions` reflects checked policy decisions—**do not let the client add permissions**.

### 15.3. Pseudocode for guidance flow

```text
function guideClassification(actor, object, request):
    assertAuthenticated(actor)
    if not canProposeLabel(actor, object):
        return DENY

    if object.version != request.objectVersion:
        return RECLASSIFICATION_REQUIRED

    evidence = loadAuthorizedEvidenceSummary(object)
    policy = loadCurrentClassificationPolicy()

    if evidence.scanCoverageIncomplete:
        return GUIDANCE(
            state="NEEDS_REVIEW",
            protection="RESTRICT",
            messageKey="unverified-content"
        )

    if conflictsWithVerifiedSensitiveData(request.proposedLabel, evidence):
        return GUIDANCE(
            state="NEEDS_REVIEW",
            protection="RESTRICT",
            messageKey="label-conflict"
        )

    if isDowngrade(request.proposedLabel, object.verifiedLabel):
        return REQUIRE_APPROVAL(
            messageKey="downgrade-requires-evidence"
        )

    decision = policy.evaluate(
        actor=actor,
        object=object,
        proposedLabel=request.proposedLabel,
        purpose=request.purposeId
    )
    return decision.withGuidanceKeys()
```

Pseudocode illustrates **backend label and action checks**. Real implementations must handle concurrent changes, recipient groups, policy versions, error states, separate sharing permissions, and auditing. There must never be a branch "if unable to read policy then allow public."

## 16. Measuring guidance effectiveness

### 16.1. Do not count only form completions

A system can show a 100% label-selection completion rate merely because picking a value is mandatory, yet many users pick wrong defaults. **Outcome quality** must be measured:

| Metric | How to use | Misinterpretation risk |
| --- | --- | --- |
| Percentage of labels confirmed by reviewers | Measures alignment with authoritative assessment | Reviewers can also err |
| Percentage of rejected downgrades | Detects misunderstanding of protection-downgrade criteria | Stricter reviews can raise the rate |
| Number of sensitive objects with public links | Measures high-consequence errors | Absence of logs does not prove absence of links |
| Number of `NEEDS_REVIEW` cases | Measures uncertainty and users knowing to ask | An increase can be good if users previously guessed |
| Time to complete valid classification | Measures usability | Faster is not always better if wrong |
| Number of exports reduced before sharing | Measures minimization practice | Reducing columns alone does not prove right context |
| Percentage of users understanding hard cases | Tests guidance quality | Requires role-based tests |
| Percentage of permissions/links fixed post-review | Measures enforcement impact | Closing a ticket alone does not prove permissions changed |
| Count of "unclear why blocked" feedback | Improves messages and support paths | May be influenced by feedback volume |
| Rate of guidance updates when taxonomy changes | Controls stale content | Updating version does not guarantee content accuracy |

### 16.2. Sample low labels too during audits

If one inspects only files labeled `RESTRICTED`, many **false negatives** will be missed: sensitive files labeled `PUBLIC` or `INTERNAL`.

Sample by:

- Selected label, especially low labels.
- Upload source, user, role, unit.
- Format: text PDF, scan, Excel with hidden sheets, ZIP.
- Purpose: publication, reporting, support, partners.
- Operations changing permissions or sharing externally.
- Cases where detector and user disagreed.

Sampling must be conducted within authorized scope without creating a shadow store of full sensitive records just for inspection.

### 16.3. Usability studies

Have users in the actual roles perform simulated tasks:

1. Classify a gradebook.
2. Publish a syllabus that has hidden comments.
3. Share a document with an external accreditor.
4. Handle an unreadable ZIP file.
5. Create an aggregate report from individual-level data.
6. Downgrade a label after redaction.

Observe **how users explain their decisions**, whether they know when to choose "Needs Review," and whether they complete tasks following the workflow. Avoid only asking "Did you like this screen?"

### 16.4. Feedback loop to refine guidance

```mermaid
flowchart LR
    A["Real scenarios / test tasks"] --> B["User choices"]
    B --> C["Permission and review outcomes"]
    C --> D["Analyze confusion and severe errors"]
    D --> E["Revise examples, microcopy, decision tree"]
    E --> F["Verify with users and policy owners"]
    F --> G["Release versioned guidance"]
    G --> A
```

When an error recurs, do not conclude only "users need more training." **Workflow redesign** may be needed, such as auto-classifying submissions by context and blocking APIs from creating public links without approval.

## 17. Case study: guiding instructors, support, and accreditors

### 17.1. Context

An academy operates:

- A lecture and exam repository.
- A submissions, gradebooks, and certificate results repository.
- An upload-error support repository.
- A report export tool.
- External collaborator accounts provisioned per project.

Groups commonly encounter issues:

| User group | Risky habit |
| --- | --- |
| Instructors | Pick `INTERNAL` for gradebooks thinking "only used at the school" |
| Support | Send entire log files through tickets to diagnose bugs |
| Content team | Flip a draft to `PUBLIC` without removing comments |
| Analysts | Export all student data to chart completion rates |
| Partner managers | Send a link to an entire folder to accreditors instead of a minimal package |

This cannot be solved merely with a poster saying "Don't share sensitive data." Guidance must change right at **decision points**.

### 17.2. Designing the gradebook upload experience

When an instructor uploads `Scores_2026.xlsx`:

1. Form asks document type: `Gradebook`, `Syllabus`, `Other`.
2. If gradebook is selected, the system suggests the `assessment_result` tag, appropriate protection tier, and class scope.
3. Display: "Individual gradebooks are generally personal data. Only assigned instructors and authorized personnel may view them."
4. If the scanner finds emails or hidden sheets, report the detection type and require checking **without showing other people's data to unauthorized users**.
5. Backend verifies course assignment and policy; never trusts client-sent `classification` as an authorization command.
6. When wishing to share externally, the system suggests creating an **aggregated summary** instead of granting access to the entire spreadsheet.

This combines **guidance + context-appropriate defaults + technical limits**.

### 17.3. Designing the error-support experience

Support staff download failed logs from the system to investigate causes. UI warns:

> "Logs may contain paths, user identifiers, or credentials. Do not paste tokens, passwords, or record contents into tickets. Use filtered logs and send only request ID, error code, timestamp, and service."

If raw data is needed for investigation, move to an investigation environment with permissions, accountable owner, and policy-based retention. Using a high label does not solve **over-collection into logs**.

### 17.4. Designing the syllabus publication experience

The content team wants to publish `IntroductionToSpringAI.pdf`:

- Initial status `INTERNAL/DRAFT`.
- UI asks whether the owner approved publication and whether the file is the final version.
- System checks comments, metadata, attachments, and supported content layers.
- If unreadable regions are detected, route to review instead of auto-publishing.
- Upon approval, create a `PUBLIC` copy from the **verified version**, keeping edit permissions restricted to the publishing team.
- If the PDF is edited afterward, re-verification per workflow is required.

Publishing material may require broad read access, yet **edit permissions must remain restricted** to protect content integrity.

### 17.5. Designing the external accreditor experience

An accreditor needs a quarterly course completion rate report, not individual-level data.

The manager starts from the "Share accreditation data" button:

1. Select purpose `external_course_completion_review`.
2. System suggests minimal data: `course_id`, period, completion count.
3. Detects small groups that could cause inference; prompts review of aggregation method.
4. Choose specific recipients, need-based view/download permissions, and collaboration expiration.
5. Record decision, created link, owner, and revocation trigger.
6. When the project ends, review links, external guests, exports, emails, logs, and traceable copies.

Never grant `anyone_with_link` to a folder holding all gradebooks merely because a user picked `INTERNAL`.

### 17.6. After detecting improper sharing

Suppose a broad link was created for a gradebook. Guidance must direct users to **report the incident**, not delete evidence or quietly change the label:

1. Stop further sharing and revoke/restrict the link per workflow.
2. Notify responsible parties with object ID, time, and scope; do not send the full gradebook into improper channels.
3. Check who could have accessed it and observed events.
4. Handle downloads, exports, emails, previews, caches, and recipients where possible.
5. Assess notification needs, remediate consequences, and preserve evidence.
6. Improve UI or policy to prevent recurrence.

**Having an access path does not prove data was downloaded; having no access log does not prove no one viewed it.** Verification scope must be reported honestly.

## 18. Frequently asked questions for users

**Q1. I already labeled it `CONFIDENTIAL`, why must I still choose recipients?**

Because the label describes protection requirements, whereas **view/share permissions** must be checked by duty, resource, and purpose. Two people in the instructor group may be assigned to different classes.

**Q2. A file has no people's names; can it be treated as `PUBLIC`?**

Not necessarily. Student IDs, combinable information, business data, or technical secrets can still be sensitive. Linkability, context, and publication authority must be assessed.

**Q3. If the system auto-suggests a label, do I still need to check?**

Depends on risk, scan status, and rules. Automated suggestions can be wrong or incomplete; labels affecting release or protection downgrades often require specific conditions or separate approval.

**Q4. May I choose a lower label to send a file to a partner?**

Never downgrade just to bypass controls. Evaluate purpose, recipients, a trimmed/masked version, or request appropriate sharing approval.

**Q5. Can a file in the `test` folder be set to `INTERNAL`?**

Environment name does not determine sensitivity. If the file contains real production data, protection obligations persist. Prefer synthetic data.

**Q6. I covered information with rectangles; can I release the PDF?**

Insufficient. Genuine redaction is required, plus checking text layers, comments, embedded files, and metadata of the **final copy**.

**Q7. What if a document has at least one sensitive part while the rest is public?**

If separate control per section is impossible, protect the original file at the level appropriate for the sensitive part. Create a separate export with that part removed and reassess the export.

**Q8. I deleted the file from the folder—am I done?**

Not necessarily. Version history, trash, links, indexes, caches, downloads, and backups may still remain. Execute the lifecycle workflow and record verified status.

**Q9. I don't know which label is right—can I just pick the highest tier?**

In unclear situations, applying cautious temporary protection can be appropriate, yet **a permanent high label does not replace review**. Pick the needs-review state, describe the purpose, and let an authorized person verify.

**Q10. Can I feed a file into an AI assistant to ask which label to apply?**

Only if that tool and workflow are authorized by the organization for that data type. Never submit sensitive documents, credentials, or personal IDs to out-of-scope services; classification itself is a data processing activity that must be governed.

## 19. Hands-on exercise and assessment criteria

A training team has the following files:

1. Published syllabus PDF that still has hidden comments.
2. Grade spreadsheet containing individual student emails.
3. Completion-count statistics file by class, with one class having only one student.
4. ZIP containing certificate verification files that the scanner cannot open.
5. Upload error log containing request ID and a still-valid bearer token.
6. Exported student list in the test environment copied from production.
7. Unpublished contract with an external training provider.
8. Screenshot of a UI bug exposing part of a student's email.

**Requirements:**

1. For each file, identify data category, purpose, reasonable recipients, and **proposed** label per the illustrative taxonomy.
2. Indicate when `NEEDS_REVIEW` must be chosen or self-release must be blocked.
3. Write a brief UI message for the case where the grade spreadsheet is about to be shared via a public link.
4. Write another UI message for the case where the scanner cannot open the ZIP.
5. Explain why a PDF with hidden comments cannot be auto-published even though visible content is approved.
6. Propose a minimal export for the completion rate report, including small-group checks.
7. Identify security actions to evaluate upon detecting a bearer token in logs.
8. Explain why test data copied from production cannot be auto-downgraded.
9. Create a review/downgrade scenario with owner, evidence, and version verification.
10. List copies to inspect when a document was once shared too broadly.
11. Design a usability test for newcomers, including criteria confirming they know when to ask.
12. Choose three metrics measuring guidance effectiveness beyond the "Complete" click rate.

### Reference guide

| Case | Points needed in answer |
| --- | --- |
| PDF with hidden comments | Current copy cannot be treated as sanitized; inspect/redact and release a new copy |
| Gradebook | Contains personal data and integrity impact; task-scoped permissions, no public links |
| One-person class report | Aggregates still pose inference risk; consider publication thresholds and coarsening granularity |
| Unreadable ZIP | No safety evidence; authorized review and keep restricted |
| Log containing token | Revoke/rotate as needed, handle emitted log copies, and fix log emitter |
| Production copy in test | Still subject to source classification and obligations; use synthetic where feasible |
| Contract | Review clauses and recipients; do not auto-public merely as a "collaboration doc" |
| Screenshot | Contains PII despite not being a data table; redact before sharing |

There is no single label answer for every environment; what matters is **rationale, scope, and control actions** aligned with applicable taxonomy and policy.

### Checklist for labelers

- [ ] I know which **object/version** is being classified.
- [ ] I inspected content, metadata, and important hidden parts.
- [ ] I know the **specific purpose** this data serves.
- [ ] I identified personal data, authentication secrets, and special business info.
- [ ] I considered consequences if content is exposed or altered improperly.
- [ ] I understand the difference between **level**, **category tag**, **access permissions**, and **retention**.
- [ ] I do not rely solely on file/folder names or AI confidence scores.
- [ ] I do not automatically treat unreadable files as safe files.
- [ ] I know to select **Needs Review** when information is insufficient.
- [ ] I identified recipients, actions, and expiration if sharing.
- [ ] I considered trimming, masking, redaction, or aggregation prior to export.
- [ ] I do not downgrade labels merely to bypass permission errors.
- [ ] I know content/version changes may require reclassification.
- [ ] I know copies, links, caches, versions, and backups can persist.
- [ ] I know the incident reporting channel if mis-shared.

### Checklist for guidance designers

- [ ] Taxonomy and label language align with approved policy.
- [ ] Examples exist by role, file format, and business scenario.
- [ ] Guidance appears **right at** upload, label change, share, export, and deletion.
- [ ] UI does not force users to guess labels when content is uninspected.
- [ ] Review status, owner, approvers, and escalation paths exist.
- [ ] Public access is not granted by default when labels are missing or scans fail.
- [ ] Downgrades/releases have independent checks when needed.
- [ ] Guidance does not leak PII/secrets in tooltips, tickets, logs, or screenshots.
- [ ] Decision gates execute in backend/storage/API, not solely in the UI.
- [ ] Guidance supports accessibility, localization, and novice users.
- [ ] Usability is evaluated with realistic tasks, not just page views.
- [ ] Sample audits cover **low labels too**, reviewing false negatives and severe errors.
- [ ] Versioning, ownership, and update triggers exist when taxonomy/policy changes.
- [ ] Process exists to contact data owner and security/privacy on exceptions.
- [ ] Derived data, retention, deletion, backups, logs, and tests are addressed.

## 20. Takeaway

**User guidance is the bridge between classification policy and users' daily decisions.** Good guidance does not merely describe labels; it helps users know **what object they are handling, what data needs protection, which purposes and recipients fit, when data can be reduced, and when verification must be requested**.

Within `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, combine **brief action-time guidance + contextual examples + review option when uncertain + independent enforcement authorization + inventory/lineage workflows + masking, retention, deletion, and copy management**. Measure effectiveness by sound decision-making and reduction in high-consequence errors, not solely by how many people picked a label in a form.

**Directional references:** NIST Privacy Framework on managing personal data risk; NIST SP 800-53 on access control, information protection, and audit; usable security, human-centered design, and progressive disclosure principles for guidance design; official storage/sharing platform documentation for verifying actual permissions; OWASP Logging Cheat Sheet on limiting sensitive data in logs. Examples, labels, and config templates here serve educational purposes and must be adapted to the organization's policies and applicable obligations.
