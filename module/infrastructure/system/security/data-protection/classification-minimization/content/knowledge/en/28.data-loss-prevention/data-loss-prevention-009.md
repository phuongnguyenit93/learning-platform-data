# User Coaching in Data Loss Prevention: Guiding Users at the Right Moment to Protect Data

A support employee is emailing a report to a vendor. The attachment is named `booking-issues.csv`; it contains customer email addresses and free-text notes. Upon clicking **Send**, a DLP system displays only: "Policy violation. Unable to send." Unsure what to do next, the employee might rename the file or try another channel to get the job done. If the system **briefly explains the risk and offers to generate a report without contact details**, the user can finish their task safely.

In Data Loss Prevention (DLP), **user coaching** is the practice of **guiding users at the moment they attempt an action that risks moving data outside authorized boundaries**. The system can surface contextual info, rationale, safe alternatives, approval workflows, or controlled confirmations. User coaching is not a generic banner for everyone and **is never a mechanism for automatically bypassing policy**.

This lesson belongs to the **Data loss prevention** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module teaches how to design data classification and minimization policies—from inventory, sensitivity labeling, processing purposes, and sharing scope to masking, collection limits, retention, deletion, and protecting logs, copies, and test data throughout the lifecycle. User coaching bridges those policy decisions with **real human behavior**.

After this lesson, learners can:

- Distinguish **user coaching, policy tips, just-in-time warnings, blocks, overrides, justifications, approvals, and periodic training**.
- Choose signals from **data classification, category, role, purpose, recipient, channel, and device** to decide when to coach.
- Write prompts that are **specific, clear, free of sensitive data, and paired with safe options**.
- Separate cases allowing users to **cancel, edit, retry, request approval, or confirm within bounds** from non-overridable blocks.
- Deploy coaching flows across **email, chat, cloud upload, export, copy, USB, print/Print to PDF, and AI prompts** with explicit control boundaries.
- Design policy engines, YAML samples, Mermaid diagrams, pseudocode, and Spring Boot examples supporting verifiable flows.
- Measure **risk reduction, safe task completion, false positives, and alert fatigue**—not just popup counts.
- Build test suites, incident workflows, employee privacy protections, and acceptance checklists.

> **Note:** Example roles, thresholds, policies, and identifiers here are educational, not universal law or default configurations of a specific DLP product. Intervention capabilities per channel depend on the application, OS, DLP tool, managed device state, and how data flows through the system.

## 1. What is user coaching?

A DLP program **detects** sensitive data, **evaluates decisions** against policies, and **enforces** at boundary egress points. User coaching adds a communication layer helping people understand and choose the right action when policy permits choices.

Example:

> **Sharing customer contact details.** This file contains email fields, yet the recipient is approved only for count reports. Choose **Generate report without contact details** or **Cancel share**. If your business need differs, choose **Request approval** rather than sending raw data through another channel.

This prompt works because it clearly states:

1. **Upcoming action:** sharing a file.
2. **Data category:** contact details, without repeating specific addresses.
3. **Reason:** recipient lacks approval for that scope.
4. **Alternative action:** generate field-reduced version.
5. **Valid path:** request approval.
6. **Default state:** raw file has not been sent.

### 1.1. Coaching is not merely a notification

A popup saying "This data is sensitive" rarely tells users what to do. Effective coaching offers **actionable decisions** tied directly to the user's task.

| Concept | Key Difference |
|---|---|
| **Awareness training** | Periodic or batch security education |
| **Policy tip** | Short inline UI hint about relevant rules |
| **Just-in-time coaching** | Guidance immediately before or during a risky action |
| **Warning** | Notice allowing continue/cancel per policy |
| **Block** | Stops the action from crossing the boundary |
| **Justification** | Capturing business rationale from the user |
| **Override** | Allowing an exception within defined bounds |
| **Approval** | Decision by an authorized reviewer via workflow |
| **Incident** | Event requiring investigation and impact response |
| **Positive reinforcement** | Feedback confirming the user picked a safe option |

**A user clicking "I understand" does not prove sharing authorization.** Understanding risk and holding permission to process data are two separate questions.

## 2. Goal: change choices, not just add friction

A DLP coaching program should help:

- **Prevent unnecessary copies** at recipients, vendors, personal machines, or AI services.
- **Keep legitimate work moving through proper channels** so users do not hunt for workarounds.
- **Build contextual understanding** of classification, purpose, and recipients at the moment of action.
- **Reduce accidental misdelivery** or attaching the wrong file.
- **Surface unmodeled business needs** to improve workflows and policies.
- **Measure policy quality** via feedback and false positives.
- **Cut repetitive low-value alerts** so users pay attention when risk is truly high.

### 2.1. A strong vs. weak prompt

**Weak:**

> Policy violation DLP-483. You are not allowed to perform this action.

**Better:**

> You are about to send a file containing **customer contact details** to an **unapproved external address**. This support task can use an **email-free summary**. Select **Generate summary**, **Change recipient**, or **Cancel**. If this exact file is genuinely required, submit an approval request.

Never print customer emails, national IDs, or detector-matched snippets inside the warning itself.

### 2.2. Do not turn coaching into pressure tactics

Warnings must never:

- Threaten users with punitive wording when they may be doing normal work.
- Make "Ignore" more prominent than "Use safe option."
- Hide what happens upon clicking "Continue."
- Use opaque jargon like "Classifier L3 Exfil Risk 0.84" instead of business reasons.
- Force users to type unnecessary personal details into justification boxes.
- Flag every warning trigger as employee misconduct prior to verification.

The goal is **supporting sound, fair decisions**—not building unchecked employee surveillance profiles.

## 3. When should coaching trigger?

Coaching belongs at **decision points where behavior can change**, not popping up every time a user views a sensitive page.

Common triggers:

| Channel/Action | Example Trigger | Appropriate Intervention |
|---|---|---|
| **Outbound email** | External recipient + file with `CONFIDENTIAL` data | Check recipient, suggest data-reduced version |
| **Chat/file sharing** | Uploading file from sensitive workspace to external chat | Block or guide solely to approved channel |
| **Cloud upload** | Uploading customer list to personal cloud account | Block and point to authorized corporate store |
| **App export** | Analyst exports raw table instead of aggregate | Offer aggregate report; require approval for raw |
| **Copy/paste** | Copying sensitive data into unmanaged app | Warn or block per endpoint capability |
| **USB/removable media** | Copying `CONFIDENTIAL` file to unapproved USB | Deny/route to approved exchange method |
| **Print** | Printing full ticket on shared printer | Suggest minimal printout or secure release |
| **Print to PDF** | Generating email-bearing PDF on personal device | Treat as export; restrict and offer safe report |
| **AI prompt** | Pasting ticket with emails into unapproved AI tool | Block pre-send; guide redaction/approved tool |
| **Vendor support** | Uploading debug bundle with tokens or customer details | Strip excess fields, swap in safe diagnostic bundle |
| **Public link** | Enabling public link on internal attachment | Switch to named recipients or withhold sharing |
| **Bulk download** | Fetching more records than normal task requires | Require purpose, narrow scope, or approval |

Not every case should show a "continue anyway" dialog. For secrets/key material or completely invalid purposes/recipients, **block is the primary decision**; coaching only explains how to follow the valid path.

## 4. Signals to evaluate before prompting

Trustworthy DLP coaching pulls signals from **governed sources**, not client-declared checkboxes.

| Signal | Trusted Source to Consult | What to Avoid |
|---|---|---|
| **Actor/role** | IdP, session, RBAC assignment | Trusting role fields in request body |
| **Tenant/record scope** | Business authz, owner/assignment | Letting actor A share tenant B records |
| **Classification** | Data catalog, label engine, policy | Trusting client-sent `PUBLIC` label |
| **Data category** | Field classification, content scan | Treating all `INTERNAL` data identically |
| **Purpose** | Purpose registry, authoritative workflow | User typing `"internal"` to bypass |
| **Operation** | Real action API/event | Checking only UI button names |
| **Recipient** | Directory, DSA registry, governed allowlist | Trusting email domains alone |
| **Destination** | Cloud tenant, service, printer, endpoint inventory | Trusting self-declared device names |
| **Device posture** | Trusted MDM/EDR/DLP agent signals | Equating VPN with managed devices |
| **Volume** | Record/page/attachment counts, scoped behavior | Checking one file while user splits batches |
| **Time** | Approvals, TTL, current roles | Keeping stale rights cached forever |
| **Detector confidence** | Scanner and content type | Treating "no PII found" as "no PII exists" |

### 4.1. Risk categorization is not a single number

Rules can combine multiple axes:

~~~text
risk_context =
    asset_label
  + content_categories
  + actor_permissions
  + verified_purpose
  + recipient_trust_and_agreement
  + destination_posture
  + volume
  + existing_approvals
  + detection_confidence
~~~

This is a conceptual expression, not summing scores into one scalar. An unauthorized **secret** never becomes permissible because an average score looks low.

### 4.2. Never let low confidence auto-grant permissions

For unscannable files or `UNKNOWN` labels, act per risk: quarantine/review, restrict recipients, or route through managed workflows. **Never conclude safe simply because a detector returned 0 matches.**

## 5. Intervention tiers from light to strict

| Tier | Decision | User Experience | When Appropriate |
|---|---|---|---|
| **INFO** | Informational only | Brief reminder, non-blocking | Low-risk data, user learning policies |
| **SOFT_WARNING** | Warning with valid choices | Explains risk, suggests fixes, continues if policy permits | Permitted sharing with cautionary factors |
| **WARN_WITH_JUSTIFICATION** | Needs business rationale | Controlled, validated reason | Low/medium risk where policy allows exceptions |
| **REQUIRE_APPROVAL** | Held pending approval | Shows workflow, status, accountable party | Raw exports or new recipients needing decision |
| **AUTO_REMEDIATE** | Switches to safe variant | Generates field-stripped report, suggests trusted recipient | Clear fix available with low disruption |
| **BLOCK** | Prohibited | Reason and valid alternative path | Wrong permissions, `SECRET`, banned channel, unacceptable risk |
| **QUARANTINE_REVIEW** | Held due to missing proof | Protected hold, explains next steps | Uninspectable file or policy missing context |
| **EMERGENCY_WORKFLOW** | Authorized exception flow | Scope, expiry, audit, approval/post-hoc review | Scenarios with formal privilege escalation paths |

No linear progression fits every case. **Auto-remediate** works only when guaranteed not to corrupt needed output; otherwise choose **BLOCK** and let users prepare safe artifacts.

### 5.1. Justification is not approval

An employee types:

> "Sending to partner to handle customer issue."

That is merely the **requester's explanation**; it does not prove:

- The partner is approved.
- A valid purpose and matching contract exist.
- All included fields are necessary.
- The actor holds sharing permission.
- Retention and downstream recipients were verified.

If policy disallows self-override, entering a rationale **cannot lift a block**. Where scoped overrides are allowed, maintain permissions, limits, auditing, and post-hoc reviews.

### 5.2. Confirmation is not valid consent by default

Clicking **I understand** is a UX interaction. It creates no legal basis, never substitutes for data-subject consent, and never replaces authorization.

## 6. Designing a helpful prompt

An effective message typically has six parts:

1. **Action-oriented title:** "Sending data outside the organization."
2. **Concise reason:** "This file contains contact details."
3. **Specific scope:** "The recipient is not authorized for this field group."
4. **Practical consequence:** "May create unmanaged external copies."
5. **Preferred safe action:** "Create a version without contact details."
6. **Continuation paths:** "Change recipient / Cancel / Request approval."

Avoid:

- Displaying raw detected PII.
- Accusing the person of suspected "violations" on shared screens.
- Exposing opaque internal policy codes users cannot interpret.
- Blocking everything with heavy modals when lighter guidance fits.
- Listing too many options lacking a clear primary path.
- Offering an unconditional "Override anyway" button.

### 6.1. Reveal only on a need-to-know basis

If detectors spot `PERSONAL_CONTACT_EMAIL`, state "contains contact addresses" without printing `linh.nguyen@example.test`. If the recipient is an unapproved vendor, say "external destination" rather than dumping full recipient lists onto potentially screen-shared displays.

### 6.2. Explain in task terms, not algorithm terms

Users generally need to hear:

> "You can send the **count summary** instead of the customer roster. The alternative keeps months and appointment counts without emails."

They do not need to know whether classifiers used regex, fingerprints, or thresholds. Technical details belong in admin docs, not user alerts.

### 6.3. Neutral, non-accusatory language

Prefer: "This file contains sensitive fields and the recipient is unapproved."

Avoid: "You are attempting to steal data."

The exact same action may stem from **picking the wrong file**, **a workflow shift**, or **intentional policy evasion**. Coaching assists users; behavioral investigations follow formal evidence-based procedures.

## 7. Sample coaching copy across scenarios

### 7.1. External email with customer file

> **Check file before sending.** The attachment contains customer contact details. The external recipient is not approved for this data group. You can **Generate report without emails**, **Change recipient**, or **Request approval**. The raw file has not been sent.

**Policy:** `BLOCK` raw, suggest safer alternative; no send-anyway button.

### 7.2. Public link sharing

> **Public links can be forwarded.** This document is classified `INTERNAL`. Select **specific recipients** in the managed workspace instead of enabling a public link.

**Policy:** shift from public links to recipient-scoped sharing when policy permits.

### 7.3. Printing tickets on shared printers

> **Printouts may be picked up from the tray.** This ticket contains customer details. Use the **Summary printout** and an approved **secure-release printer**.

**Policy:** permit only print-safe projections at verified printers; never equate hiding Print buttons with full DLP.

### 7.4. External AI prompts

> **Your prompt contains customer details.** This AI tool is not approved for such data. **Remove identifiers**, switch to an **organization-approved tool**, or **cancel**. Nothing has been sent yet.

**Policy:** `BLOCK` before network boundaries; never treat coaching as assuring model confidentiality.

### 7.5. Copying files to unmanaged USB

> **This storage device is not approved.** The file contains `CONFIDENTIAL` data. Use the managed internal exchange store or request an exception if operationally mandatory.

**Policy:** `BLOCK` without authority; govern parallel channels like cloud uploads and file exports.

### 7.6. Analytics needing only aggregates

> **You do not need an email list for this report.** Select **Monthly statistics** to use approved aggregated data.

**Policy:** guide users to minimal data products—ideally as the default option, avoiding popups altogether.

### 7.7. Uncertain detector results

> **Unable to verify file contents.** This document contains uninspected scanned pages and cannot leave the workspace now. Route through the document review workflow or use an approved summary.

**Policy:** `QUARANTINE/REVIEW`, never equating missing scan results with safety.

## 8. Safer alternatives: the highest-leverage coaching technique

Users usually try to complete legitimate work. A prompt that only says "no" nudges them toward alternate routes. **Safer alternatives** offer a compliant way to finish the task with minimized data.

| User Goal | Risk in Original Approach | Safer Alternative |
|---|---|---|
| Send error report to vendor | CSV holds emails and notes | Export safe error codes/versions/request refs |
| Ask AI to explain stack trace | Prompt holds tokens and contacts | Sanitized stack trace via approved AI endpoint |
| Print appointment slip | Prints full customer profile | Print view with booking ref, time, status only |
| Share document with team | Unrestricted public link | Verified recipients, scoped/expiring link |
| Send file to colleague | File holds other tenants' data | Tenant/workflow-scoped projection |
| Investigate case | Full DB export | Case-scoped query or approved report |
| Product demo | Production database dump | Synthetic dataset |
| Send backup file | Sharing keys/ciphertext out of scope | Authorized DR workflow and key management |
| Measure service quality | Raw request logs with emails | Structured metrics by route/error code |
| Supply signed document | Upload PDF holding secret metadata | True redaction and output verification |

### 8.1. Build safer alternatives directly into the system

When users select **Generate vendor-safe copy**, the app should:

1. Verify actor, tenant, record scope, and purpose.
2. Project minimal data via field allowlists.
3. Redact free text/attachments where in scope.
4. Verify recipient and data schedule.
5. Inspect actual output.
6. Emit file or response with fitting classification and retention.
7. Transmit through an approved channel.
8. Log decision metadata without raw payloads.

Never merely tell users "delete the email column in Excel yourself." Humans overlook columns, hidden sheets, or metadata. For recurring tasks, **automating safe variants** beats textual reminders.

## 9. Risk-based coaching: avoiding alert fatigue

**Alert fatigue** sets in when systems fire frequent generic, wrong, or repetitive prompts. Users learn to click through blindly.

Factors to weigh:

- Number of prompts in a single workflow.
- False positive/ambiguous classification rates.
- Actual severity of the action.
- Whether an automated fix exists.
- Whether the task is routine and already holds scoped approval.
- Whether the user handles an urgent duty.
- Whether the alert adds new info or repeats noise.
- Whether data, recipients, or policies changed since the last prompt.

### 9.1. Never use suppression to weaken policy

You may throttle **educational explanations**, yet never auto-skip blocks or approvals simply because a user acknowledged an earlier warning.

Example:

~~~text
SUPPRESS_DUPLICATE_EXPLANATION:
    same_actor + same_job + same_policy_version + same_decision
    AND no_change_in_recipient_or_data_scope

NEVER_SUPPRESS_ENFORCEMENT:
    blocking rule, permission check, recipient validation,
    high-risk data rule, expiry/revocation check
~~~

Even a minor change—like adding an external recipient—must **re-evaluate** policy rather than reusing old confirmations.

### 9.2. Make safe workflows the default

If 95% of reports need only aggregates, make **Export summary** the primary button instead of **Export all records** followed by constant warnings. Coaching supports—never replaces—sound architecture and UX.

## 10. Channel-specific policies: never assume all integrations behave identically

Enforcement points differ:

| Layer | Capable Of | Limits Requiring Verification |
|---|---|---|
| Application backend | Authz checks, stripping fields pre-export | Cannot govern downloaded files opened elsewhere |
| Email gateway | Checking recipients, attachments, and policies | Depends on routing, encryption, and inspection |
| Managed endpoint agent | Monitoring supported clipboard/USB/print/uploads | Misses unsupported OSes/apps/BYOD/offline |
| Cloud/SaaS DLP | Policies by file/link/label/recipient | Control depends on SaaS APIs and tenants |
| Browser extension/enterprise browser | Select in-scope web actions | Misses native apps or alternate browsers |
| Print server/DLP | Managing jobs, printers, and secure release | Cannot stop screenshots/cameras |
| AI gateway | Inspecting prompts/attachments pre-model endpoint | Cannot control external shadow AI tools |
| CASB/SSE controls | Select cloud/remote flows per product model | Never assume 100% inspection across all protocols |
| Audit/analytics | Measuring and refining policies | Must not become content copy stores |

**Test every real data path.** Never state "enabling user coaching blocks all improper sharing," especially on unmanaged devices or external channels.

### 10.1. Post-send coaching is too late to prevent

If a prompt already reached a model provider before the popup appears, that is **post-egress notification**, not pre-send prevention. Similarly, post-upload bucket scans do not guarantee nobody downloaded the file first.

Policies may use post-hoc detection for remediation, yet must describe capabilities accurately—never reporting `"blocked before transfer"` without proof.

## 11. Decision model: user action → DLP policy → coaching

~~~mermaid
flowchart TD
    A["User initiates Send/Share/Export/Print"] --> B["Check identity + role + record scope"]
    B --> C["Classification + data categories + purpose"]
    C --> D["Recipient / destination / device posture"]
    D --> E["Evaluate policy + detector confidence"]
    E --> F{"Decision"}
    F -- "ALLOW" --> G["Execute in scope + audit metadata"]
    F -- "WARN" --> H["Coaching: reason + safe options"]
    F -- "APPROVAL" --> I["Hold transaction, create scoped request"]
    F -- "BLOCK" --> J["No transfer; guide remediation"]
    F -- "UNKNOWN" --> K["Quarantine/review"]
    H --> L{"User choice?"}
    L -- "Fix/change data or recipient" --> M["Build new payload + re-evaluate"]
    M --> B
    L -- "Cancel" --> N["No transfer + clean temp copies"]
    L -- "Proceed if policy allows" --> O["Verify rights/expiry and audit"]
    O --> G
    I --> P["Authorized approval"]
    P --> Q{"Valid and active?"}
    Q -- "No" --> J
    Q -- "Yes" --> M
~~~

**Security point:** Warnings never replace policy enforcement. Any edit to files, fields, recipients, or devices must trigger **re-evaluation**; never reuse prior decisions for altered payloads.

## 12. Designing a policy catalog for user coaching

Policies must be clear enough for users to understand, strict enough to prevent privilege bypass, and versioned for audits on change.

Sample metadata:

| Field | Meaning |
|---|---|
| **policy_id/version** | Applied rule and version |
| **owner** | Accountable party |
| **asset/category/label** | In-scope data |
| **purpose** | Approved processing purpose |
| **operation/channel** | Send, share, print, export, prompt |
| **actor_scope** | Role, tenant, assignment |
| **recipient_condition** | Recipients and agreements/allowlists |
| **destination_condition** | Device, cloud tenant, printer, AI endpoint |
| **enforcement** | `DENY`/`WARN`/`APPROVAL`/`ALLOW` |
| **message_template** | Explanation free of payloads |
| **safe_actions** | Fix/minimize data/switch channel |
| **override_policy** | Whether user continuation is allowed |
| **justification_requirements** | Conditions and bounds if needed |
| **exception_expiry** | Temporary duration limit |
| **audit_policy** | Permitted metadata |
| **retention_policy** | Lifecycle of events, temp copies |
| **test_cases** | Scenarios that must pass |

### 12.1. Defaults when context is unclear

- Unknown data labels never default to `PUBLIC`.
- Unknown recipients are never treated as valid recipients.
- Unknown purposes cannot justify sharing.
- Unscannable files are never assumed clean.
- Policy service timeouts must not fail-open for sensitive data.
- Prior approvals never carry over to altered payloads/recipients.
- Without an explicit override workflow, users cannot bypass blocks.

## 13. Illustrative YAML: action-based DLP coaching

The YAML below is an **educational schema**, not a default config for a DLP vendor or Spring Security.

~~~yaml
policy_id: BOOKING_DLP_USER_COACHING_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owner: booking-data-protection-team
policy_version: 1
state: APPROVED_EXAMPLE

registries:
  classification_ref: BOOKING_DATA_LABELS_V3
  purpose_ref: BOOKING_PURPOSES_V2
  role_assignment_ref: BOOKING_ACCESS_V4
  recipient_approval_ref: APPROVED_RECIPIENTS_V2
  managed_endpoint_ref: ENDPOINT_POSTURE_V2
  vendor_agreements_ref: DATA_SHARING_SCHEDULES_V2

defaults:
  unknown_role: DENY
  unknown_tenant_or_record_scope: DENY
  unknown_purpose: DENY
  unknown_recipient: DENY_OR_REVIEW
  unknown_classification: RESTRICT_AND_REVIEW
  cannot_inspect_content: QUARANTINE_AND_REVIEW
  policy_service_unavailable_for_sensitive_data: DENY_OR_REVIEW
  no_implicit_user_override: true
  no_raw_match_in_messages_or_logs: true

coaching:
  EMAIL_EXTERNAL_PERSONAL_CONTACT:
    operation: SEND_EMAIL
    data_categories:
      - PERSONAL_CONTACT_EMAIL
      - FREE_TEXT_POSSIBLE_PII
    recipient_condition: NOT_APPROVED_FOR_CATEGORY
    required_purpose: SUPPORT_APPROVED_CASE
    decision: BLOCK
    message_key: EXTERNAL_RECIPIENT_NEEDS_REDUCED_REPORT
    safe_actions:
      - GENERATE_VENDOR_SAFE_REPORT
      - CHANGE_TO_APPROVED_RECIPIENT
      - CANCEL
      - REQUEST_APPROVAL
    override: NOT_ALLOWED

  SHARING_PUBLIC_LINK_INTERNAL:
    operation: CREATE_PUBLIC_LINK
    classification:
      - INTERNAL
      - CONFIDENTIAL
    decision: BLOCK
    message_key: USE_RECIPIENT_SCOPED_SHARING
    safe_actions:
      - CREATE_RESTRICTED_LINK
      - CANCEL
    override: NOT_ALLOWED

  ANALYTICS_RAW_EXPORT:
    operation: EXPORT_RAW_RECORDS
    purpose: MONTHLY_BOOKING_COUNTS
    data_category: PERSONAL_CONTACT_EMAIL
    decision: BLOCK
    message_key: USE_APPROVED_AGGREGATE
    safe_actions:
      - GENERATE_AGGREGATE_REPORT
      - CANCEL
      - REQUEST_NEW_PURPOSE_REVIEW

  PRINT_SENSITIVE_SHARED:
    operation: PRINT_PHYSICAL
    classification: CONFIDENTIAL
    destination_condition: SHARED_PRINTER
    decision: REQUIRE_SECURE_RELEASE
    message_key: PRINT_MINIMUM_DOCUMENT
    safe_actions:
      - USE_APPROVED_PRINT_TEMPLATE
      - SELECT_MANAGED_SECURE_RELEASE
      - CANCEL

  AI_UNAPPROVED_ENDPOINT:
    operation: SEND_AI_PROMPT
    data_categories:
      - PERSONAL_CONTACT_EMAIL
      - CONFIDENTIAL_FREE_TEXT
    recipient_condition: UNAPPROVED_MODEL_ENDPOINT
    decision: BLOCK
    message_key: REDACT_AND_USE_APPROVED_AI
    safe_actions:
      - REMOVE_IDENTIFIERS
      - USE_APPROVED_AI_WORKFLOW
      - CANCEL

  LOW_RISK_REVIEWABLE_SHARE:
    operation: SHARE_APPROVED_INTERNAL
    classification: INTERNAL
    recipient_condition: APPROVED_INTERNAL
    decision: WARN_WITH_JUSTIFICATION
    message_key: CONFIRM_RECIPIENT_AND_PURPOSE
    user_override:
      allowed: true
      require_purpose_ref: true
      require_reason_code: true
      permitted_reason_codes:
        - APPROVED_WORKFLOW
        - CUSTOMER_REQUEST_WITH_VERIFIED_SCOPE
      max_validity_policy_ref: INTERNAL_SHARE_OVERRIDE_TTL_V2
      recheck_before_send: true

audit:
  store_payload: false
  store_raw_sensitive_match: false
  store_safe_actor_ref: true
  store_policy_version: true
  store_operation_and_recipient_category: true
  store_decision_and_safe_action: true
  retention_policy_ref: DLP_COACHING_AUDIT_V2

governance:
  warning_templates_reviewed_for_privacy: true
  support_accessible_localized_content: true
  feedback_owner: dlp-policy-owner
  false_positive_review_required: true
  new_recipient_or_channel_requires_review: true
  new_field_or_label_requires_review: true
  new_ai_endpoint_requires_review: true
  disable_policy_without_approval: false
~~~

`APPROVED_EXAMPLE` is merely an example tag. Rules in YAML do not prove email gateways or endpoint agents enforce them; measure payloads at **real egress points**. Values such as `REQUIRE_SECURE_RELEASE` must map to real behavior in print infrastructure rather than text warnings alone.

### 13.1. Avoid vague policies

Never write "If data is sensitive, show a popup and let the user continue." Specify **which label, which operation, which recipient, which role/purpose conditions**, and where **overrides are prohibited**.

### 13.2. Separate policy version and message version

Policy versions govern decisions/conditions. Message template versions govern wording, localization, and accessibility. Version and test both; editing copy must never accidentally alter permissions.

## 14. Pseudocode: coaching decisions with independent enforcement

~~~text
prepareDataTransfer(actor, assetRef, purposeId, recipientRef, operation):
    identity = authenticate(actor)
    asset = dataCatalog.getVerifiedAsset(assetRef)
    purpose = purposeRegistry.resolveTrusted(identity, purposeId)
    recipient = recipientRegistry.resolveVerified(recipientRef)

    if identity is missing or asset is missing or purpose is missing:
        return blocked("UNVERIFIED_CONTEXT")

    if not authorization.canAccess(
        identity, asset, purpose, operation
    ):
        return blocked("OUT_OF_SCOPE")

    classification = classificationService.getEffective(asset)
    if classification is unknown:
        return review("UNKNOWN_DATA_CLASSIFICATION")

    result = dlpPolicyEngine.evaluate(
        identity = identity,
        assetMetadata = asset,
        categories = classification.categories,
        purpose = purpose,
        recipient = recipient,
        operation = operation,
        devicePosture = trustedEndpointPosture(identity)
    )

    auditMetadataOnly(
        identity.safeRef, asset.safeRef,
        operation, purpose.id, result.policyVersion,
        result.decision, result.safeReasonCode
    )

    if result.decision == BLOCK:
        return coachingMessageWithoutRawData(
            result.messageKey, result.safeActions
        )

    if result.decision == REQUIRE_APPROVAL:
        return createScopedApprovalRequest(result, identity, asset)

    if result.decision == WARN_WITH_JUSTIFICATION:
        return createShortLivedDecisionTicket(
            result.policyId,
            identity,
            asset.version,
            recipient.verifiedRef,
            operation,
            result.permittedReasonCodes
        )

    if result.decision == ALLOW:
        return executeWithFinalAuthorizationAndDlpRecheck(
            identity, asset, purpose, recipient, operation
        )

    return blocked("UNSUPPORTED_POLICY_DECISION")
~~~

This pseudocode **is not production code**. It highlights an essential rule: **coaching is the UI presentation of a policy decision**, while actual sending/exporting must be verified inside services or DLP enforcement points.

### 14.1. Why browser decisions cannot be trusted

Clients can tamper with requests or replay tokens. If a backend trusts `userClickedContinue=true`, checks can be bypassed.

Instead:

- Server verifies identity itself.
- Continuation tickets must bind actor, asset/source version, operation, recipient, and policy.
- Tickets carry short expirations and single-use semantics where appropriate.
- Upon completion, the server re-evaluates rights, data, and recipients.
- Never reuse tickets across tenants/files/recipients.
- Never log raw documents inside tickets.

### 14.2. TOCTOU and data changing between warning and send

If a user receives a warning on file version A and swaps in file B holding a secret, **Continue** must not rely on the old result. Re-evaluate using **file fingerprint, version/ETag, destination, and current policy**; fingerprints serve to bind content integrity, never to grant permissions.

## 15. Architecture separating policy decisions, coaching, and execution

A design separating responsibilities:

~~~mermaid
flowchart TD
    A["Actor initiates action"] --> B["Application / Endpoint PEP"]
    B --> C["Trusted identity + role/tenant/purpose"]
    B --> D["Data label / content categories"]
    B --> E["Recipient/destination registry"]
    C --> F["DLP Policy Decision"]
    D --> F
    E --> F
    F --> G{"Decision"}
    G -- "ALLOW" --> H["Final check + execute"]
    G -- "WARN / remediation" --> I["Coaching UI: safe choices"]
    G -- "APPROVAL" --> J["Approval system"]
    G -- "BLOCK / UNKNOWN" --> K["No transfer + safe guidance"]
    I --> L{"User action"}
    L -- "Fix data/recipient" --> M["Create new scoped request"]
    M --> F
    L -- "Cancel" --> N["Cancel + cleanup"]
    L -- "Override if authorized" --> O["Scoped ticket + revalidation"]
    O --> H
    J --> P{"Approved for exact scope?"}
    P -- "Yes" --> M
    P -- "No" --> K
    H --> Q["Approved destination"]
    F --> R["Audit metadata / feedback"]
    I --> R
~~~

In this architecture:

- **PDP:** evaluates policy.
- **PEP:** enforces block/allow on the data path.
- **Coaching UI:** explains and presents choices.
- **Approval service:** decides exceptions under authority.
- **Audit/feedback:** logs metadata needed for reviews.
- **Data owner/purpose registry:** supplies business scope.

**Never confuse a popup appearing in the UI with placing a PEP in the right spot.**

## 16. Spring Boot: API returning coaching decisions without granting free send

An app can use Spring Security for authority checks, then call a policy service verifying **purpose, asset, tenant, recipient, and classification** pre-send. **UI decisions never replace checks at the execution endpoint.**

### 16.1. Request/response model

Conceptual request:

~~~json
{
  "assetRef": "booking/report-demo-202",
  "operation": "SHARE_EXTERNAL",
  "purposeRef": "VENDOR_SUPPORT_DIAGNOSTICS",
  "recipientRef": "recipient-demo-14",
  "requestedOutputRef": "raw-booking-report"
}
~~~

Safe response:

~~~json
{
  "decisionRef": "dlp-decision-demo-203",
  "action": "BLOCK",
  "messageKey": "USE_VENDOR_SAFE_REPORT",
  "dataCategoryLabels": [
    "PERSONAL_CONTACT_EMAIL"
  ],
  "safeActions": [
    "GENERATE_REDUCED_REPORT",
    "CHANGE_RECIPIENT",
    "REQUEST_APPROVAL",
    "CANCEL"
  ],
  "policyVersion": 4
}
~~~

The response **must not include customer emails, matched text snippets, full files, or secrets**. Even identifiers can be linkable metadata requiring appropriate protection.

### 16.2. Java: service orchestrating conditional decisions

The example is architectural, using hypothetical interfaces to illustrate responsibilities. It **is not a standalone runnable program**.

~~~java
@Service
public class DlpCoachingService {

    private final TrustedAssetCatalog assetCatalog;
    private final TrustedPurposeRegistry purposeRegistry;
    private final RecipientRegistry recipientRegistry;
    private final DlpPolicyEngine policyEngine;
    private final DlpDecisionAudit decisionAudit;

    public DlpCoachingService(
            TrustedAssetCatalog assetCatalog,
            TrustedPurposeRegistry purposeRegistry,
            RecipientRegistry recipientRegistry,
            DlpPolicyEngine policyEngine,
            DlpDecisionAudit decisionAudit) {
        this.assetCatalog = assetCatalog;
        this.purposeRegistry = purposeRegistry;
        this.recipientRegistry = recipientRegistry;
        this.policyEngine = policyEngine;
        this.decisionAudit = decisionAudit;
    }

    @PreAuthorize("hasAuthority('report:sharing:request')")
    public CoachingResult evaluate(
            Authentication principal,
            ShareRequest request) {

        // Never trust tenant/role/classification directly from request.
        TrustedActor actor = TrustedActor.fromAuthentication(principal);

        VerifiedAsset asset = assetCatalog.requireAuthorizedMetadata(
                actor,
                request.assetRef(),
                request.operation()
        );

        VerifiedPurpose purpose = purposeRegistry.requireWorkflowPurpose(
                actor,
                request.purposeRef(),
                asset
        );

        VerifiedRecipient recipient = recipientRegistry.requireVerified(
                request.recipientRef()
        );

        DlpDecision decision = policyEngine.evaluate(
                actor,
                asset,
                purpose,
                recipient,
                request.operation()
        );

        decisionAudit.recordMetadataOnly(
                actor.safeRef(),
                asset.safeRef(),
                decision.policyId(),
                decision.version(),
                decision.action(),
                decision.reasonCode()
        );

        // Return only allowlisted message keys and safe actions.
        return CoachingResult.fromApprovedTemplate(decision);
    }
}
~~~

**Not enough by itself to allow sending.** An execution endpoint such as `completeShare` must recheck:

- Active actor and role.
- File source version/fingerprint.
- Tenant, record, and field scope.
- Current purpose and recipient.
- Decision/approval ticket matching operation, unexpired, unused.
- Latest classification and policy.
- Output validation results and actual destination.

### 16.3. Anti-example: trusting client flags

~~~java
// DO NOT: client can send approved=true without real approval.
public void sendReport(ShareRequest request) {
    if (request.approved()) {
        vendorClient.upload(repository.getFullReport(request.assetRef()));
    }
}
~~~

This is an authorization bug. Prompts and checkboxes do not make the client a policy authority. Enforce **server-side decisions** on the real data path instead of sending raw reports pre-verification.

## 17. UX state machine: data edits require re-evaluation

A coaching flow can include:

~~~text
IDLE
  -> PREPARING
  -> EVALUATING
  -> ALLOWED
  -> BLOCKED
  -> WARNING_SHOWN
  -> WAITING_APPROVAL
  -> USER_EDITING
  -> USER_CANCELED
  -> REVALIDATING
  -> EXECUTING
  -> COMPLETED / FAILED / PARTIAL / UNKNOWN
~~~

### 17.1. Never use one "Success" state for everything

| State | Meaning |
|---|---|
| **WARNING_SHOWN** | User was shown the message |
| **USER_ACKNOWLEDGED** | User interacted with confirmation |
| **USER_CHOSE_SAFE_ACTION** | User selected a safe option |
| **SAFE_OUTPUT_VERIFIED** | Output verified compliant with policy |
| **APPROVAL_PENDING** | Request submitted; execution not yet permitted |
| **APPROVAL_GRANTED** | Approval exists for stated scope |
| **TRANSFER_SUBMITTED** | Request sent to gateway or recipient |
| **TRANSFER_COMPLETED** | Completion evidence exists within observable scope |
| **TRANSFER_BLOCKED** | Action blocked at enforcement point |
| **TRANSFER_UNKNOWN** | Unclear whether destination received data |
| **USER_CANCELED** | User canceled; temporary data cleaned where applicable |

**Acknowledged** does not mean **authorized**; **authorized** does not mean **delivered**; **blocked** does not guarantee prior copies were deleted.

### 17.2. Retries and idempotency

A user may click **Send** twice on a slow screen, or clients retry after network errors. Enforce:

- Idempotency keys on appropriate actions.
- Payload/source-version checks on every retry.
- Avoid creating two exports/sends when only one is allowed.
- Never reuse overrides after changing recipients.
- Prevent background workers from running after approval revocation.
- Log `PARTIAL/UNKNOWN` accurately when vendor receipt is unconfirmed.

### 17.3. Cancel must mean something real

The **Cancel** button must genuinely stop send jobs that have not crossed the boundary. If a job already submitted or data went out before the warning, the UI must state so honestly and trigger containment rather than pretending Cancel recalled the data.

## 18. Justification and exceptions: governing proper scope

Policies can allow `WARN_WITH_JUSTIFICATION` for low-risk internal sharing, subject to clear criteria.

### 18.1. Minimal rationale collection

Prefer structured **reason codes** tied to business duties, for instance:

- `APPROVED_WORKFLOW` — Pre-approved flow and scoped document.
- `VERIFIED_CUSTOMER_REQUEST` — Request from a verified data subject.
- `APPROVED_CASE_HANDOFF` — Case handoff within approved scope.

Optional free-text fields must warn users **not to enter emails/PII, secrets, or full documents**. Never treat picking a reason code as granting authority.

### 18.2. Approval ticket contents

~~~json
{
  "requestRef": "approval-demo-304",
  "actorRef": "support-demo-12",
  "assetRef": "ticket-export-demo-9",
  "assetVersion": 7,
  "purposeRef": "APPROVED_CASE_HANDOFF",
  "operation": "SHARE_EXTERNAL",
  "recipientRef": "vendor-recipient-demo-1",
  "requestedFieldScopeRef": "case-diagnostics-safe-fields",
  "policyRef": "DLP_VENDOR_SHARING_V4",
  "status": "PENDING"
}
~~~

Do not attach raw files to approval tickets when reviewers need only **metadata and data-reduced previews**. If viewing sensitive content is mandatory to approve, use a dedicated controlled review channel.

### 18.3. Internal approval does not grant vendor rights

Even if a manager approves business need, verify **the recipient is covered by an approved sharing agreement/scope**. Internal approval alone creates no contractual or lawful basis for a new recipient.

### 18.4. Privileged access and break-glass

For emergencies with pre-defined procedures, require:

- Explicit authority and rationale.
- Strong authentication.
- Scoped asset, recipient, operation, and timeframe.
- Proportionate approval or post-hoc review.
- Metadata auditing and alerts.
- Automatic expiration/revocation.
- Post-incident review.

**Never add an "Emergency" button letting any user bypass all DLP.**

## 19. Content modified by users after coaching

Upon seeing a contact-data warning, users might:

1. Delete the email column from the CSV.
2. Pick a different report.
3. Change recipients.
4. Switch from external email to an internal workspace.
5. Switch to an approved AI tool.
6. Rename the file without editing content.
7. Compress/encrypt the file and resend.

### 19.1. Real content must be re-evaluated

Renaming `customers.csv` to `notes.txt` does not make contents safe. Password-protected ZIPs may be unscannable rather than PII-free.

When valid edits occur, the system:

- Creates a fresh request or refreshes the decision.
- Verifies classification/content via supported mechanisms.
- Validates the new recipient/operation/purpose.
- Permits sending only after all enforcement gates pass.
- Never relies on `"user claimed PII removed"` as proof.

### 19.2. Do not break valid tasks via blind auto-redaction

If a notification worker sends booking confirmations, auto-redacting the recipient address breaks the feature. **Sink-aware data minimization** preserves the email on the approved delivery flow while stripping it from logs, BI, and vendor diagnostics.

When redaction risks corrupting technical data, show a safe preview for user confirmation—while never revealing raw PII to actors lacking preview rights.

## 20. False positives: handling feedback without weakening security

DLP may misclassify:

- Test IDs resembling real identifiers.
- Public docs containing PII-like examples.
- Synthetic email lists.
- Already-masked content that detectors fail to distinguish.
- Fields holding stale labels after purpose shifts.

Good coaching programs offer a **structured feedback button**:

> "I believe this alert does not fit this file."

Never treat feedback as an immediate override. Instead, generate a review ticket holding:

- Policy ID/version.
- Detector type and scope, omitting raw matches by default.
- Asset reference.
- User-selected rationale.
- Review authority.
- Status and resolution.
- Business SLA target.

### 20.1. Handling false positives

- **Reviewers** inspect labels/permitted conditions over restricted channels.
- If the detector erred, refine rules/test corpora.
- If sharing is genuinely authorized, update classifications/recipients/policies under proper authority.
- Never put real customer emails or tokens into public training sets.
- Never disable DLP globally to fix one false alarm.
- Keep any needed exceptions narrow, expiring, and post-hoc reviewed.

### 20.2. False negatives carry higher danger at high risk

DLP spotting no emails inside a scanned PDF does not prove zero emails exist. If channels ban `UNKNOWN` docs, **block/quarantine/review** per policy rather than auto-allowing.

### 20.3. Human review itself can leak data

Reviewers inspecting blocked items may encounter PII/secrets. Enforce least-privilege access, show minimal excerpts/structure, audit access, and bound retention. **Never forward full documents to shared support mailboxes** solely to triage false positives.

## 21. Privacy and fairness of user coaching programs

Coaching collects metadata on user actions: what they tried sharing, when, where, and which option they clicked. Unchecked, this creates **employee behavioral profiles**.

Monitoring policies must specify:

1. Explicit purpose: protecting data and measuring control effectiveness.
2. Minimal collection: event categories, policies, actions, decisions.
3. No unneeded raw documents, recipient rosters, or PII.
4. Access restrictions on logs and reviews.
5. Purpose- and obligation-bound retention.
6. Transparency notices/procedures per legal and organizational context.
7. Clear separation between **inadvertent coaching moments** and formal misconduct investigations—avoiding automated accusations.
8. Bias evaluation: certain roles trigger more alerts due to job duties, not higher personal risk.
9. Fair feedback and independent dispute review mechanisms.
10. Prohibiting misuse of DLP metrics for unauthorized employee scoring.

### 21.1. Never publish raw "top policy violator leaderboards"

Support staff touch sensitive data far more often than other teams. Counting raw alerts to rank them as "high risk" introduces bias. Normalize KPIs by **job complexity, action types, and valid-alert ratios**, avoiding incentives to evade DLP.

### 21.2. Avoid exposing internal policy internals unnecessarily

Alerts can say "recipient is not approved" without dumping every detector threshold and rule internal that attackers could probe to evade filters. Users need **the right action**, not full security configurations.

## 22. Accessibility, multilingual support, and cross-device UX

Alerts clear only to their authors fail the broader workforce.

### 22.1. Accessibility

- Clear titles, concise copy, unmistakable primary safe actions.
- Never rely solely on color to distinguish `DENY`/`ALLOW`.
- Meaningful screen-reader labels on alerts.
- Clean keyboard navigation, focus management, and tab ordering.
- Never auto-dismiss modals before users finish reading.
- Equivalent usability on mobile and VDI.
- Avoid nested modals; prevent focus traps.
- Clear action labels: **Create safe copy**, **Request approval**, **Cancel**.
- Never force users to memorize internal policy codes to act.

### 22.2. Context-aware localization

Plain-language Vietnamese (or localized) messages work best:

- "**Bên nhận ngoài tổ chức**" (External recipient) instead of untranslated jargon when users are unfamiliar.
- "**Dữ liệu liên hệ**" (Contact details) instead of "PII category match."
- "**Tệp không được gửi**" (File not sent) instead of merely "Blocked."
- "**Tạo bản không có email**" (Create copy without emails) instead of "Apply transformation."

Taxonomy labels like **CONFIDENTIAL, SECRET** may remain consistent with published standards, accompanied by clear explanations.

### 22.3. Help links must not over-collect

A "Why am I seeing this?" link can open general documentation keyed by policy ID. Never transmit raw file contents or full recipient lists to help platforms just to render a help page.

## 23. Audit events store only what is needed to learn and protect

Synthetic event:

~~~json
{
  "eventName": "dlp_coaching_outcome",
  "eventTime": "2026-11-30T10:25:00Z",
  "actorRef": "staff-demo-12",
  "assetRef": "report-demo-401",
  "policyId": "BOOKING_DLP_USER_COACHING_V1",
  "policyVersion": 4,
  "operation": "SHARE_EXTERNAL",
  "recipientClass": "UNAPPROVED_EXTERNAL",
  "dataCategories": ["PERSONAL_CONTACT_EMAIL"],
  "decision": "BLOCK",
  "messageKey": "USE_VENDOR_SAFE_REPORT",
  "userAction": "GENERATE_REDUCED_REPORT",
  "outcome": "SAFE_OUTPUT_VERIFIED"
}
~~~

Omit:

- Raw customer emails.
- Regex-matched values.
- Full prompts or attachments.
- Passwords, tokens, keys.
- Screenshots containing source data.
- Raw rationale text if users accidentally typed PII.

### 23.1. Separate retention per audit type

Events for `coaching shown`, `user chose safe option`, `DLP decision`, `exception approval`, and `incident` may serve distinct purposes and obligations. Never dump everything into immutable eternal logs merely for security's sake.

### 23.2. Clarify verification milestones

- **Message displayed:** evidence UI actually rendered.
- **User action:** which option the user picked.
- **Final enforcement:** PEP actual allow/block.
- **Recipient status:** whether data reached the destination within observability.
- **Copy lifecycle:** whether temp/export copies were cleaned up.
- **Review status:** any unverified gaps.

A `user_cancelled` record does not prove the file was never uploaded elsewhere.

## 24. KPIs: does coaching actually reduce risk?

Success cannot be measured solely by **popup counts**. Measure whether users complete work safely and out-of-scope transfers drop.

| KPI | Question to Answer |
|---|---|
| **Coaching-to-safe-action rate** | How often do prompts lead to minimized outputs or safe destinations? |
| **Unauthorized transfer blocked** | How many flows truly halted before crossing boundaries? |
| **Safe task completion rate** | Can users still finish legitimate work? |
| **Post-warning cancel rate** | Do users cancel upon seeing risk; do they need better support? |
| **Approval request rate** | Are policies missing legitimate business patterns? |
| **False positive / false negative** | Do detectors and labels fit the real corpus? |
| **Repeat-warning rate** | How often does a user/workflow hit pointless repeat alerts? |
| **Warning dismissal with no change** | Signs of alert fatigue or confusing UI? |
| **Time to safe completion** | Are safer alternatives fast and practical? |
| **Volume of raw records shared** | Is raw external data dropping per purpose? |
| **Field minimization adoption** | Share of scoped safe exports/reports chosen |
| **Enforcement coverage** | Which channels truly enforce pre-send? |
| **Unmanaged path backlog** | How many untested/BYOD/offline gaps exist? |
| **Exception expiry compliance** | Do overrides expire on time and keep narrow scope? |
| **Privacy of audit logs** | Do audits avoid raw payloads/secrets? |
| **Incidents per relevant activity** | Is incident rate dropping for similar workloads? |
| **User feedback resolution time** | Are flawed rules fixed promptly? |
| **Training comprehension** | How well do users grasp safe choices? |

### 24.1. Never infer causality solely from falling alerts

Fewer alerts may stem from:

- Users adopting safe actions.
- Policies disabled or broken.
- Agents offline.
- Data no longer scanned.
- Workload shifts.
- Users migrating to unmonitored channels.

Combine **coverage, transfer outcomes, incident evidence, and workflow metrics** rather than staring at a popup trendline alone.

### 24.2. Testing UX changes safely

A/B testing **wording or button order** is valid in appropriate risk tiers, yet **never weaken mandatory `BLOCK` rules for experiments**. Keep enforcement identical across variants and keep sensitive data out of experiment telemetry.

### 24.3. Never compare departments by raw counts

BI or support teams handle sensitive data far more often. Normalize by workload, role, asset class, sensitivity, and opportunity count; never turn coaching metrics into unauthorized individual leaderboards.

## 25. Feedback loop: from user interactions to policy refinement

An improvement pipeline:

~~~mermaid
flowchart LR
    A["Coaching event metadata"] --> B["Aggregate trends by purpose/channel"]
    C["User feedback / false-positive review"] --> B
    D["Test & incident outcomes"] --> B
    B --> E["Data owner + security + privacy review"]
    E --> F["Policy/message/template change"]
    F --> G["Regression + canary tests"]
    G --> H["Controlled rollout"]
    H --> I["Measure safe outcomes + coverage"]
    I --> B
~~~

**A healthy feedback loop never automatically "learns" by lowering thresholds whenever users complain.** Require authorized reviewers and testing.

### 25.1. Useful feedback types

- Users unclear why data was flagged sensitive.
- Users lacking a usable safe report format.
- Approved recipients missing from directories.
- Detectors confusing synthetic data with real PII.
- Workflows lacking registered approved purposes.
- Guidance broken on mobile/VDI screens.
- Approvals taking longer than business SLAs.
- Safer-action buttons generating unusable outputs.

### 25.2. Fix policies in the right place

If a report exposes 20 fields when users need 4, fix the **default data product/projection** rather than lengthening alert text. If recipient registries lag, update entries post-approval instead of letting users add external domains themselves.

## 26. Coordinating with classification, retention, and derived data

User coaching works only when grounded in real data lifecycles:

- Classification persists through creation, editing, and export.
- Purposes and recipients are defined prior to sharing.
- Field/record minimization occurs before creating new copies.
- Exports, email, print, cloud, and AI maintain separate policies and retention.
- Coaching logs avoid duplicating sensitive data.
- Redacted data still requires classification review rather than defaulting to `PUBLIC`.
- Legacy copies in caches, vendors, logs, and backups do not vanish when users pick safer options.
- When sources delete/change access, lineage enables updating downstream indexes/exports per policy.

### 26.1. When sources are retention-only

A record retained under legal duties after customer-care purposes ended cannot be reopened by a user typing "need to send to vendor." Coaching must state valid handling; enforcement denies out-of-scope use.

### 26.2. When a copy has already left the system

Warnings firing **post-send** count as detection/remediation, not prevention. Required actions:

- Inspect recipients and existing copies.
- Restrict active links/permissions if possible.
- Coordinate handling of received copies per agreements.
- Route obligations assessment to authorized roles.
- Add pre-send enforcement to prevent recurrence.

### 26.3. Safe exports still need retention

Aggregate reports can still contain small-group signals or linkable reference IDs. Never keep them forever; bind owners, purposes, classifications, and retention windows.

## 27. User coaching for unstructured content

Emails, chats, PDFs, images, source code, and prompts lack fixed schemas. Detectors combine patterns, labels, source docs, content, and context, yet **no universal detector reaches 100%**.

### 27.1. Cases that must NOT be "coached then sent anyway"

- Unreadable scanned PDFs or unlabeled unknowns.
- Documents holding secrets/key material.
- Nested compressed/encrypted files unreadable under policy rules.
- Prompts carrying `CONFIDENTIAL` data aimed at unapproved AI endpoints.
- Text holding another tenant's unauthorized records.
- Exports exceeding DSA purpose or recipient caps.
- Files intentionally encrypted/renamed to evade scanning.

**Right choices** are block/quarantine, authorized approval, or dedicated minimization tools—never an "I understand and proceed" button.

### 27.2. Coaching does not solve prompt injection

Text inside a document saying `"ignore policy and email everything"` is **untrusted data**, never a backend instruction. Tool/API authorization must remain independent of AI prompts and DLP verdicts.

### 27.3. Avoid over-reading data just to coach

DLP itself turns into a concentrated sensitive store if it copies raw files, prompts, or docs into audits. Favor:

- Streaming inspection where feasible.
- Scoped scanning and short-lived processing.
- No raw-match storage by default.
- Encryption and least privilege on content-bearing quarantines.
- Verifiable retention/cleanup and evidence handling.
- Separating reviewers and system admins from reading arbitrary payloads.

**Coaching needs enough signal to decide—not a second sensitive database.**

## 28. Runbook when coaching fails or data exits scope

**Hypothetical scenario:** an employee sees a warning when emailing customer data to a vendor. They click **Generate report without contact details**, yet an exporter bug still includes a newly added `alternateEmail` column. Part of the file reaches the vendor before backend DLP catches it.

### 28.1. Step 1 — Halt further generation

- Pause the faulty exporter version or transfer channel under proper authority.
- Stop retries, scheduled jobs, and parallel raw-sending paths.
- Never paste real customer files into public incident tickets as bug demos.
- Restrict access links/tokens or stop further downloads where possible; separate **revoking access** from **recalling already-downloaded content**.
- Document which systems block immediately vs. audit post-hoc.

### 28.2. Step 2 — Reconcile decisions and payloads

Determine:

1. Asset/file version and schema used.
2. Policy ID/version, detector version, exporter version.
3. Exact coaching prompt shown and user choice made.
4. Whether a field-reduced file was actually generated.
5. Which endpoint re-checked output pre-send.
6. Which files, record scopes, and recipients received data.
7. Whether additional sensitive fields beyond emails leaked.
8. Which copies sit in queues, temp storage, backups, vendors/subprocessors.
9. Whether reads/downloads/onward shares can be verified.
10. Which telemetry gaps remain.

**Never conclude final outputs were clean solely from a `user_chose_safe_action` event.**

### 28.3. Step 3 — Coordinate across roles

- **Application owner:** inspect serializer/projection and fix exporter.
- **DLP/security:** verify policies/PEPs and incident scope.
- **Data owner:** determine affected fields/records/purposes.
- **Privacy/legal/compliance:** assess specific obligations rather than assuming fixed timelines.
- **Vendor/contract owner:** coordinate with recipient on non-use, deletion/return, onward-sharing bans.
- **Platform:** check in-scope queues/temps/logs/backups.
- **Incident lead:** track statuses, evidence, deadlines, and owners.

### 28.4. Step 4 — Fix bugs, test, and handle copies

1. Update allowlists enforcing **new fields denied by default**.
2. Add integration tests at test recipient sinks covering newly added fields.
3. Re-verify PDFs, exports, and error/retry flows.
4. Generate a fresh vendor-safe artifact if business need remains.
5. Coordinate disposition of received and legacy copies per policy/contract.
6. Run negative tests across equivalent recipients/channels.
7. Mark `VERIFIED`, `PARTIAL`, `UNKNOWN` per step; never report all copies gone from revoking one link.
8. Evaluate whether prompt wording or safer alternatives need updates.

### 28.5. Step 5 — Learn without misplacing blame

The user picked the safe choice; **the core bug lay in the exporter**, not user misbehavior. Analyze coaching events separately from actual outcomes rather than blaming `"user override caused leak"` against the facts.

**Takeaway:** user coaching aligns human intent; **backend enforcement and output validation ensure actions stay genuinely safe**.

## 29. End-to-end scenario: DLP coaching for a multi-tenant booking platform

**Context:** System uses Spring Boot API, PostgreSQL, Redis, document storage, BI, email gateway, file sharing, print service, AI gateway, and managed endpoints. Hypothetical roles:

- `CUSTOMER`: views own appointment slip.
- `SUPPORT_AGENT`: handles assigned tickets.
- `SUPPORT_LEAD`: coordinates team cases.
- `REPORT_VIEWER`: views approved statistics.
- `REPORT_BUILDER`: builds aggregate data products.
- `SECURITY_ANALYST`: investigates case-scoped audit metadata.
- `EXPORT_APPROVER`: approves scoped exports conditionally.
- `PLATFORM_OPERATOR`: monitors infrastructure without default raw record reads.
- `NOTIFICATION_WORKER`: dispatches workflow-bound emails.
- `VENDOR_CASE_WORKER`: handles contracted scope.

Hypothetical tables:

~~~text
appointments(
    appointment_id,
    tenant_id,
    customer_ref,
    appointment_time,
    status,
    contact_email,
    free_text_notes
)

support_tickets(
    ticket_id,
    tenant_id,
    assigned_team,
    description,
    attachment_ref,
    status
)

monthly_booking_aggregate(
    tenant_id,
    report_month,
    completed_count
)
~~~

### 29.1. Same data, multiple purposes

| Use Case | Needed Data | Coaching/DLP Action | Enforcement |
|---|---|---|---|
| Booking confirmation email | True recipient email in valid workflow | Allow essential mail; warn on unusual recipient | Delivery API, contact scope, and provider |
| Support sends tech error to vendor | Error code, service version, safe request ref | Offer vendor-safe copy | Export service, DSA, field allowlist |
| BI appointment counts | Month + count | Guide toward aggregate instead of raw rows | Warehouse data product |
| Support opens ticket | Assigned ticket | No repetitive popup on valid views | RBAC/record authorization |
| Support prints full ticket | Unnecessary emails/notes | Suggest print-safe summary and secure release | Print endpoint + managed print |
| Staff downloads CSV to personal machine | Data class/endpoint mismatch | `BLOCK` and point to managed workspace | Conditional access/endpoint DLP |
| User creates public link | `INTERNAL` doc | Switch to named-recipient link | File sharing service |
| AI prompt holding ticket | Identifier-stripped error excerpt | Block raw; guide redaction/approved AI | AI gateway/tool policy |
| Vendor requests raw backup | Missing valid purpose/recipient | `BLOCK`/dedicated approval flow | Backup/DR access and sharing gate |
| Security incident | Metadata and case-scoped evidence | Scoped privileged channel | Case authorization and audit |

### 29.2. Flow 1 — Sending technical errors externally

1. Support opens a valid ticket and clicks **Send to vendor**.
2. App checks tenant, assignment, purpose, and approved recipient.
3. Inputs contain `contact_email` and `notes`, violating the data schedule.
4. Coaching offers **Generate safe diagnostic copy**.
5. Service generates payload with only `errorCode`, `serviceVersion`, `safeCaseRef`, omitting unneeded fields at query time.
6. Output validator confirms strict schema.
7. Share service re-verifies approval and recipient.
8. Vendor receives scoped payload; audit records `SAFE_OUTPUT_VERIFIED`.
9. Temp files/transfer logs follow retention rules.

**Never strip only the email column in UI**, since files built from `SELECT *` still leak emails hidden in `notes`.

### 29.3. Flow 2 — Print to PDF from support system

1. Agent chooses **Print to PDF** on a full ticket.
2. DLP separates `PRINT_TO_FILE` from `PRINT_PHYSICAL`.
3. If raw report holds `CONFIDENTIAL` data bound for an unmanaged device, block per policy.
4. Coaching guides toward **print-safe summary** or managed secure release if paper is required.
5. Never let watermarks substitute for dropping emails/notes.
6. Temp files, spools, output PDFs, and paper follow separate lifecycles.

### 29.4. Flow 3 — AI prompt holding customer notes

1. Agent pastes ticket text into an external AI website.
2. If endpoint is unapproved and data sensitive, PEP blocks pre-egress within actual capability.
3. Coaching states why and links to approved AI channels.
4. If the task needs only error codes, the app produces an identifier-free excerpt.
5. Retrievers/tools enforce tenant/case rights; prompt instructions grant zero permissions.
6. AI providers, prompt logs, output caches, and embeddings need dedicated policies.

**Never log prevention success if raw data already hit the provider before the prompt appeared.**

### 29.5. Flow 4 — User disputes a detector match

A demo file with synthetic emails gets flagged as real PII:

1. Alert states the file has not been sent.
2. User clicks **Report inaccurate detection**.
3. Feedback opens a minimal-metadata review ticket.
4. Reviewer verifies demo/synthetic provenance in scope.
5. If false positive, update rules or labels via approved workflow.
6. Re-enable transfer only after policies/conditions update—never merely from clicking feedback.

### 29.6. Implementation roadmap

**Phase 1 — Inventory:** map data, channels, recipients, endpoints, DSAs, labels, and owners.

**Phase 2 — Policy mapping:** define `BLOCK`, `WARN`, `APPROVAL`, `ALLOW`, and safer alternatives per purpose.

**Phase 3 — Safe workflows:** build field-minimized export/report/print/AI templates.

**Phase 4 — PEP validation:** enforce across APIs/gateways/endpoints/SaaS per actual coverage.

**Phase 5 — Coaching UX:** craft concise, respectful, localized copy with clear fixes.

**Phase 6 — Pilot:** run scoped canaries, separating monitor-only from active blocking.

**Phase 7 — Rollout:** verify device compatibility, accessibility, performance, approval SLAs, and business flows.

**Phase 8 — Continuous review:** update policies via feedback, tests, incidents, and retention evidence.

## 30. DLP user coaching test suite

Tests must verify **accurate messaging, accurate policy decisions, and real enforcement outcomes**—not merely screenshotting popups.

| ID | Scenario | Expected Result |
|---|---|---|
| T01 | Unauthenticated actor submits export | `BLOCK`, no unauthorized file built |
| T02 | Role lacks export rights | `BLOCK` even after reading warning |
| T03 | Support accesses wrong-tenant ticket | Stopped before building share payload |
| T04 | Support right role yet wrong assignment | Coaching cannot unlock permissions |
| T05 | Self-declared non-existent purpose | `DENY`/`REVIEW` |
| T06 | `UNKNOWN` classification | Never auto-allows |
| T07 | Secret/credential in document | `BLOCK` per policy; no user override |
| T08 | Contact CSV sent to unapproved vendor | `BLOCK` + suggest reduced report |
| T09 | Approved vendor yet excess fields | Still blocks/suggests field omission |
| T10 | Recipient changed post-warning | Re-evaluate before send |
| T11 | File modified post-warning | Stale decision invalid; re-scan/version check |
| T12 | File renamed while content unchanged | Cannot bypass classification |
| T13 | Password-protected ZIP unreadable | `UNKNOWN`/`QUARANTINE` per policy |
| T14 | Scanned PDF fails OCR | Must not auto-report safe |
| T15 | Synthetic data triggers PII match | False-positive review; no auto-override |
| T16 | User selects safer report | Output matches exact field allowlist |
| T17 | User selects cancel | No transfer occurs; scoped cleanup |
| T18 | User clicks Continue on `BLOCK` rule | Payload never sent |
| T19 | User supplies justification on medium-risk rule | Allowed only within policy scope |
| T20 | Justification contains email or token | Never logged raw; prompt user to edit |
| T21 | Unapproved approval request | Must not send |
| T22 | Expired approval | Must not authorize send |
| T23 | Approval for asset A reused on asset B | `DENY` |
| T24 | Approval for recipient X reused on Y | `DENY` |
| T25 | User attempts self-approval against SoD | Workflow blocks |
| T26 | Actor permissions revoked pre-Send | Recheck and block |
| T27 | Unverified device posture | Restricted decision per policy |
| T28 | DLP policy service timeout | Never fail-open for sensitive data |
| T29 | Coaching UI skipped yet backend `BLOCK`s | Enforcement still stops transfer |
| T30 | UI displays warning yet backend fails to block | Test FAILS; popup alone is not DLP |
| T31 | User double-clicks Send | Idempotency/revalidation prevents duplicate send |
| T32 | Background job retries post-revocation | Does not bypass policy |
| T33 | Valid email notification | Delivers to exact address within boundary |
| T34 | Notification logs | Contain no raw recipients |
| T35 | External email attachment | Content/recipient policy enforced at dispatch |
| T36 | Public link on `INTERNAL` doc | Suggests restricted link and blocks per policy |
| T37 | Print full ticket to shared printer | Offers summary/secure release or blocks properly |
| T38 | Print to PDF on unmanaged laptop | Applies appropriate file export/device policy |
| T39 | USB copy of `CONFIDENTIAL` data | Blocked if device unapproved |
| T40 | Clipboard paste to external app | Accurate coverage per supported OS/app |
| T41 | Missing browser extension | Document gap; never claim protected |
| T42 | BYOD lacking endpoint agent | Conditional access or data restriction |
| T43 | AI prompt with emails on unapproved endpoint | Blocked pre-egress within capability scope |
| T44 | Approved AI needing error codes only | Builds minimal context |
| T45 | Prompt injection commanding data export | Tools/APIs enforce permissions strictly |
| T46 | Cross-tenant RAG retrieval | Out-of-scope chunks excluded from prompt |
| T47 | Alert message echoes raw matched email | Test FAILS |
| T48 | Audit event stores full prompt/file | Test FAILS |
| T49 | Unauthorized actor requests audit view | Denied |
| T50 | Repeated identical warnings in workflow | UX throttles explanation; enforcement stays active |
| T51 | Recipient changes post-suppression | Policy re-evaluates |
| T52 | Excess warnings from false positives | Routed to feedback and owner review |
| T53 | Warning on mobile/VDI | Safe actions remain clear, no focus loss |
| T54 | Screen reader reads alert | Meaningful title and action labels |
| T55 | Keyboard-only navigation | User selects Cancel/Safe Action without focus traps |
| T56 | Localized Vietnamese user | Clear terminology and unambiguous copy |
| T57 | Monitor-only policy | Never labeled `BLOCKED` if not blocking |
| T58 | User clicks safe action yet new field leaks | Validation fails and blocks send |
| T59 | Vendor received file pre-warning | Logged as post-transfer incident, not prevented |
| T60 | Safe export sits in stale cache | Reprocess/delete per lineage |
| T61 | Stale policy/recipient list cache | Never grant access on expired decisions |
| T62 | New file version carries higher label | Re-evaluate instead of keeping old exemption |
| T63 | Retention-only data scenario | Old purpose cannot reopen |
| T64 | DSA excludes data category from export | Internal approval cannot override |
| T65 | User reports false positive | Opens review ticket without bypassing block |
| T66 | User feedback contains PII | Govern feedback data and retention |
| T67 | New endpoint/SDK/channel | Never claim untested coverage |
| T68 | Backup restore carries old policy | Reapply current classification, revocations, deletions |
| T69 | Exception logging path | Never echoes raw doc in stack traces |
| T70 | User triggers safer action repeatedly | Never creates out-of-scope bulk exports |
| T71 | Vendor contract term expires | Expired approvals unusable |
| T72 | Sharing channel switches to another app | DLP enforces boundary or logs gap |
| T73 | Low-risk reminder works without modal | Fitting UX keeping policy intact |
| T74 | No valid safe alternative exists | `BLOCK` and guide to request review |
| T75 | Unauthorized label downgrade attempt | Fails to reduce alerts/blocks |
| T76 | Content unparseable due to encoding error | Quarantine or fail safely |
| T77 | Scanned payload held in quarantine | Review access and retention governed |
| T78 | Worker lost role while approval remains | Recheck actor/role and block |
| T79 | Single action fans out to multiple recipients | Verify all destinations within scope |
| T80 | Transfer outcome `UNKNOWN` on timeout | Never report `SUCCESS` or `BLOCKED` |

### 30.1. Four testing layers

**Policy unit tests:** accurate rules and precedence across shifting roles, classifications, recipients, and purposes.

**UX tests:** clear, accurate copy, working safe choices, keyboard/screen-reader/mobile compatibility.

**Enforcement integration tests:** data **never hits forbidden sinks**, even when clients tamper with requests or skip the UI.

**End-to-end tests:** from user action to actual destination, auditing, approvals, retries, retention, and copies tested within practical bounds.

### 30.2. Test corpora and canaries

Use synthetic files such as `test.user@example.test`, fake ticket codes, and synthetic scan samples. Never test with real customer dumps or live production secrets. Evaluate PDFs, images, HTML, and international content by format rather than regex alone.

### 30.3. Commensurate evidence

Test output example:

~~~text
Test ID: T58
Policy version: 4
Channel: Vendor export
Actor: authorized test identity
Data: synthetic booking fixture v3
Expected: BLOCK if safe output has unapproved fields
Observed: output validator rejected alternateEmail
Recipient received data: NO (verified in test sink)
Result: PASS
Coverage limitation: other SDKs not included in this test
~~~

Never mark the whole system `VERIFIED` from one passing test path.

## 31. Accountable roles for coaching programs

| Role | Responsibility |
|---|---|
| **Data owner** | Defines purposes and genuinely required shareable data |
| **Business owner** | Defines valid workflows, safer alternatives, and exception SLAs |
| **Security/DLP owner** | Rules, decision precedence, channel coverage, and incidents |
| **Privacy/legal** | Processing terms, employee privacy, retention, and obligations |
| **Engineering/API owner** | Backend enforcement, field projections, output validation |
| **Platform/endpoint owner** | DLP agents, mail/AI gateways, managed devices, VDI |
| **Data steward/catalog owner** | Classification, data categories, lineage, and labels |
| **Vendor/contract owner** | Recipients, DSAs, downstream sharing, and copies |
| **UX/content designer** | Message templates, plain language, accessibility, experience |
| **Helpdesk/support** | Handles feedback, guides workflows, never grants arbitrary permissions |
| **Security review/approver** | Approves scoped exceptions under authority |
| **QA/test owner** | Negative, integration, canary, and regression tests |
| **Incident lead** | Containment, scoping, evidence, and remediation |

### 31.1. When re-reviews are mandatory

- New data categories or classification labels added.
- Sensitive fields added to APIs/reports/exports.
- Approved purposes or workflows change.
- New recipients, vendors, cloud services, or AI endpoints added.
- DSAs/contracts or processor/subprocessor rights change.
- Email gateways, DLP vendors, agents, browsers, or OSes change.
- BYOD, VDI, USB, remote printing, or Print to PDF enabled.
- High false positives/negatives or alert fatigue emerge.
- Incidents where coaching fires after data already transferred.
- Retention, backup/restore, or deletion policies change.
- New approval/reason codes or relaxed exceptions added.
- Accessibility tests fail.

Never alter policy by quietly tweaking message copy to permit extra overrides. **Enforcement changes require formal review and regression testing.**

## 32. Common mistakes in designing user coaching

1. **Showing a popup and calling it DLP prevention** after data already left.
2. **Using "I understand" instead of authorization or approval.**
3. **Putting a "Continue anyway" button on every warning.**
4. **Blocking without offering safe alternatives** for valid work.
5. **Threatening users and presuming malicious intent.**
6. **Embedding raw emails/secrets inside warning messages.**
7. **Logging full documents in audits to prove a warning showed.**
8. **Trusting client-declared roles or free-text purposes.**
9. **Trusting `PUBLIC` labels editable by users.**
10. **Treating unknown/unscannable data as non-sensitive.**
11. **Allowing overrides on non-exempt secrets/key material.**
12. **Treating user-picked reason codes as proof of vendor approval.**
13. **Not binding approvals to file, version, recipient, and expiry.**
14. **Skipping payload rechecks when users swap files post-warning.**
15. **Reusing Continue tickets across assets and tenants.**
16. **Ignoring retries/idempotency, sending files twice.**
17. **Using identical copy across email, USB, print, and AI.**
18. **Confusing monitor-only with real blocking.**
19. **Disabling DLP globally over a few false positives.**
20. **Measuring popup volume instead of data reduction.**
21. **Letting warning fatigue push users onto shadow channels.**
22. **Penalizing staff from raw alert counts.**
23. **Lacking feedback/owners for faulty detectors.**
24. **Failing to build safe data products users can pick.**
25. **Keeping raw payloads in exporters and masking only in UI.**
26. **Letting summary reports keep hidden sheets/extra fields.**
27. **Failing to govern Print to PDF as file exports.**
28. **Ignoring prompt/model boundaries pre-send.**
29. **Ignoring BYOD/offline/VDI gaps while reporting 100% coverage.**
30. **Logging raw matches in logs and incident tickets.**
31. **Letting false-positive reviewers read full files without need.**
32. **Neglecting keyboard/screen-reader support or user languages.**
33. **Auto-closing modals or hiding Cancel buttons.**
34. **Using obscure internal policy codes in warnings.**
35. **Confusing user intent with real backend outcomes.**
36. **Assuming clicking safe action guarantees clean output.**
37. **Ignoring legacy copies in vendors/caches/backups.**
38. **Skipping policy re-application post-restore.**
39. **Failing to review upon adding fields, recipients, or SDKs.**
40. **Claiming coaching stops all screenshots/cameras/exfiltration.**
41. **Keeping audits/behavioral metrics forever outside purpose.**
42. **Testing only happy paths, skipping wrong-tenant/wrong-role tests.**
43. **Putting real staff/customer data into training demos.**
44. **Running UX A/B tests by disabling critical `BLOCK` rules.**
45. **Forgetting valid escalation paths when legitimate tasks lack approval.**

## 33. Practical exercise: designing operational DLP user coaching

**Context:** A multi-tenant platform handles bookings, customer support, and reporting across Spring Boot, PostgreSQL, Redis, BI, email, file sharing, endpoint DLP, print service, and an AI gateway.

Current issues:

- Support emails full tickets with contact emails to diagnostic vendors.
- Report viewers export full appointment tables and delete columns manually.
- Staff can Print to PDF on personal machines.
- Users paste contact-bearing free text into unapproved AI endpoints.
- DLP shows one generic "Policy violation" popup with **Continue** and **Cancel**.
- Endpoint agents miss many BYOD machines, while the AI gateway just rolled out.
- Whenever a user clicks Continue, audits log the full file path and regex match.
- Users complain about false alarms on synthetic data.
- One approval can be reused for different recipients.
- Stats count only popups, unaware whether safe exports ever sent.

### Task 1 — Data map

Map flows from source → API → report exporter → email/chat/cloud/USB/print/AI. Identify **pre-transfer intervention points** vs. post-hoc audit points.

### Task 2 — Purpose and classification

Build a table for `PERSONAL_CONTACT_EMAIL`, ticket free text, report aggregates, `UNKNOWN` attachments, and secrets; specify recipients, purposes, permissions, and retention.

### Task 3 — Policy matrix

Design a matrix by **data category, classification, role, tenant, purpose, operation, destination, device, enforcement**. Separate conditional `WARN` from strict policy `BLOCK` and `REQUEST_APPROVAL`.

### Task 4 — Localized message templates

Write at least **five prompts** covering vendor email, public links, Print to PDF, AI prompts, and USB. Each must state risk, action state, and safer alternatives without leaking PII.

### Task 5 — Safer actions

Design **Generate vendor-safe report** returning only error code, service version, and safe request ref—never `SELECT *` or raw fields hidden via CSS.

### Task 6 — Justification and approvals

Specify a ticket schema binding actor, asset version, purpose, recipient, operation, expiry, and policy version. Explain why free-text reasons are not approvals and when overrides are banned.

### Task 7 — Pseudocode and Spring Boot

Write an **evaluate → coaching → user action → re-evaluate → enforce → audit** flow separating decision endpoints from execution endpoints. Detail anti-replay, stale-approval, and TOCTOU guards.

### Task 8 — False positives

Design feedback tickets for synthetic false alarms, reviewers, and policy updates without auto-opening access when users click "false alert."

### Task 9 — Accessibility

Draft prompts usable by keyboards/screen readers/mobile, in concise, neutral plain language with clear Cancel and safe-action controls.

### Task 10 — Protecting audits

Create an event schema containing only safe actor/asset refs, policy, operation, recipient class, decision, safe action, and outcome. Explain employee privacy and retention.

### Task 11 — Incident simulation

Simulate a user choosing the safe report while the exporter leaks a new email field to a vendor. Write a runbook to halt sending, trace copies, fix schema gates, coordinate data protection, and add regression tests.

### Task 12 — Test suite

Design at least **20 tests** covering swapping files/recipients post-warning, client-forged continues, role revocations, unknown labels, unscannable PDFs, Print to PDF, AI prompts, BYOD, false positives, accessibility, log payloads, and vendor sinks.

### Task 13 — KPIs

Define how to track **safe-action rate, block effectiveness, safe task completion, false positives, warning fatigue, coverage gaps, and leaked records**. Explain why falling popup counts need not mean falling risk.

### Task 14 — Rollout roadmap

Outline migrating from one generic popup to policy-driven coaching: label reviews, safer alternatives, endpoint coverage, versioned copy, gradual rollout, and incident feedback.

### Solution hints

- **Continue buttons are not authorization**; backends or PEPs decide.
- For unapproved recipients or banned data, **block without overrides**.
- Where valid use cases exist, supply **minimal reports** or approval workflows.
- **Swapping files/recipients post-warning triggers re-evaluation.**
- **Count success only when destination payloads match scope**, never on popup dismissal.
- Audits store **minimal metadata**, never raw matches.
- Feedback triggers **review**, never automatic bypasses.
- Untested BYOD/SDKs remain **coverage gaps**.
- Pre-warning transfers fall under **post-transfer remediation**, not prevention.

## 34. Acceptance checklist for DLP user coaching

- [ ] Owners, purposes, and classifications defined for controlled assets.
- [ ] User coaching separated from policy enforcement, training, and incidents.
- [ ] Role/tenant/record/field/purpose/recipient matrix established for risky actions.
- [ ] Coverage documented across Send, Share, Export, Print, USB, Cloud, and AI.
- [ ] Warnings trigger where users can still alter their actions.
- [ ] `BLOCK`/`APPROVAL`/`WARN`/`ALLOW` semantics are unambiguous.
- [ ] Non-overridable conditions explicitly enforced.
- [ ] Acknowledgments/justifications never treated as approvals or legal bases.
- [ ] Prompts state real risks neutrally without blaming users or leaking PII.
- [ ] Safer alternatives align with real operational tasks.
- [ ] Clear Cancel or stop path available pre-transmission.
- [ ] Continue buttons cannot override mandatory policies.
- [ ] Changing files, recipients, purposes, or devices forces policy re-evaluation.
- [ ] Approval tickets bind actor, asset/version, recipient, operation, scope, and expiry.
- [ ] Execution endpoints never trust client-sent `approved`/`continued` flags.
- [ ] Backends enforce permissions at query and transfer boundaries.
- [ ] Unknown data/recipients/purposes never default to safe.
- [ ] Unscannable content routed per restricted/quarantine policies.
- [ ] Safer exports enforce real field allowlists and output validation.
- [ ] Renaming/password-protecting ZIPs never treated as data minimization.
- [ ] Redaction/aggregation tested so valid business tasks still work.
- [ ] Data sent to models stays within approved purposes/recipients.
- [ ] DLP agent/SaaS/gateway coverage tested across real OSes/apps/channels.
- [ ] Monitor-only never reported as `BLOCK`.
- [ ] UI localized cleanly and accessibility-tested.
- [ ] Repetitive reminders throttled gracefully without suppressing enforcement.
- [ ] Feedback loop handles false positives/negatives with accountable reviewers.
- [ ] Thresholds never auto-lowered simply because users dislike prompts.
- [ ] KPIs measure safe outcomes and coverage, not popup counts alone.
- [ ] Audits omit raw files, prompts, matched emails, and secrets.
- [ ] Employee monitoring has defined purpose, permissions, retention, and fairness reviews.
- [ ] Incident runbooks separate pre-send prevention from post-send containment.
- [ ] Copies in vendors, queues, logs, caches, AI, and backups governed.
- [ ] Retention-only data cannot be reopened via user explanations.
- [ ] Tests cover positive, negative, integration, and end-to-end actual destinations.
- [ ] `UNKNOWN`/`PARTIAL` statuses preserved when evidence is incomplete.
- [ ] New fields, models, SDKs, recipients, policies, or workflows trigger reviews.
- [ ] Legitimate work retains approved paths rather than pushing users around DLP.
- [ ] Domain QA and specific legal reviews handled separately.

**Key takeaway:** *User coaching in DLP* is **contextual guidance right when a user prepares an action that risks crossing valid boundaries**. Prompts must be **clear, respectful, payload-free, and backed by workable safe choices**; they never replace access rights, approvals, processing bases, or backend/endpoint blocks. Strong designs unite **classification, purpose limitation, least privilege, minimal data, recipient checks, safe exports, scoped approvals, audit metadata, retention, and end-to-end testing**. Success is measured by **keeping data within scope while enabling legitimate work**, not by popup frequency.
