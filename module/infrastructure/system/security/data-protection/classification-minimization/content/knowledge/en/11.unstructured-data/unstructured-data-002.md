# Email classification

Within the **Unstructured Data** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **email classification** is the process of determining information types, security impact levels, and handling requirements for an electronic mail message and its related components. A message can contain information in the subject, body, reply chain, attachments, images, links, metadata, and sender/recipient details. An email appearing to be a routine business notification can attach customer records, financial vouchers, or links to access sensitive data.

Classifying email is not merely selecting a **Public / Internal / Confidential / Restricted** label in the UI. The objective is to answer: **What data appears in the message? If it is read, modified, or lost, what are the consequences? Who needs to receive it? May it be forwarded, archived, searched, exported, or used in testing? Once its purpose ends, how are the email and its copies handled?**

In practice, email is a **data-sharing channel** that is inherently difficult to control: messages can be sent to the wrong address, forwarded multiple times, stored across many mailboxes, synced to devices, copied into customer support tools, indexed for search, or retained in archive/backup systems. Therefore, email classification must be linked to **data inventory, data map, minimization, masking, retention, data deletion, and the responsibilities of the sender, recipient, Data owner, and Data custodian** throughout the entire lifecycle.

> **Core principle:** The classification level must reflect **actual content and impact**, while handling policies must follow the data across copies and sharing points. A label on an email does not by itself protect the content if recipients can still download, forward, or copy it out of scope.

## 1. Learning objectives

After studying this lesson, you will be able to:

1. Explain the components of an email and where sensitive data can appear.
2. Distinguish classification of **message content**, **attachments**, **metadata**, and **sharing context**.
3. Assess **Confidentiality, Integrity, and Availability (C/I/A)** impact and assign handling obligation tags where appropriate.
4. Design manual classification rules, automated classification rules, and exception review workflows.
5. Identify minimization and misdirected-sharing prevention measures when sending internal or external email.
6. Understand strengths and limitations of DLP, content analysis, entity recognition, and sensitivity labeling.
7. Design email handling across mailboxes, gateways, archives, logs, backups, devices, and downstream systems.
8. Connect classification with retention, legal holds/exceptions, search permissions, exports, and deletion request handling.
9. Test policies with realistic scenarios, reduce false positives/false negatives, and record operational evidence.

## 2. Why is email unstructured data that is difficult to classify?

Structured data typically has a relatively clear schema such as name, phone number, and order status columns. Email has no stable business schema: a user can write free-form text, paste tables, send screenshots, attach spreadsheets, forward a long thread, or add documents to an outgoing message.

Email has a **protocol structure**, yet **the business data semantics inside an email are usually unstructured or semi-structured**. Having formatted MIME and headers does not turn message content into an easily labeled data table.

For example:

- Subject: "Meeting schedule update" — sounds routine.
- Body: "Please see the attached report."
- File: a spreadsheet containing customer names and a list of support requests.
- Quoted thread: includes addresses, phone numbers, and internal operational notes.
- Recipients: a distribution list containing external accounts.

If classification relies only on the subject line, the system can misjudge the message completely. One must examine **aggregate content, effective accessibility, and recipient scope**.

### 2.1. Differences from static document classification

| Aspect | Document stored in a governed repository | Email |
|---|---|---|
| Initial storage location | Typically a designated repository | Sender's mailbox, recipients' mailboxes, transport systems |
| Authorized viewers | Can be controlled via repository permissions | Depends on recipients, forwards, distribution lists |
| Content updates | Usually versioned per document | Replies/forwards create new message copies |
| Accompanying data | File or repository-level metadata | Body, quoted history, attachments, links, inline media |
| Redistribution | Requires granting permissions or sharing links | Can be forwarded, downloaded, copied, synced |
| Retention | Can be attached per document type | Spans many mailboxes, journals, archives, clients, and backups |
| Automated controls | Based on tags, metadata, permissions | Requires content analysis combined with send/receive context |
| Evidence | Versions, repository access audits | Message ID, send events, labels, DLP decisions, recipients |

Effective email classification requires **both content governance and sharing-channel governance**.

## 3. Which email components must be examined?

An email message can contain many different data-bearing areas.

| Component | Example | Risk of under-classification |
|---|---|---|
| **Subject** | "November sales report" | Subject itself may disclose a project name or case |
| **Body text/HTML** | Order description, pasted customer details | Identifiers, secrets, business data |
| **Quoted/reply history** | Previous messages quoted below a reply | Old data keeps getting resent even when new text is non-sensitive |
| **Forwarded message** | Message forwarded with full original headers/content | Expands recipients; exposes content outside the new purpose |
| **Attachment** | PDF, DOCX, XLSX, images, CSV, ZIP | Sensitive data absent from the body |
| **Inline image** | Signature image, dashboard screenshot | May display tables, tokens, or personal information |
| **Links** | URLs to documents, tickets, reports | Links may grant broad access or contain tokens |
| **To/Cc/Bcc** | Direct recipients, copied recipients, hidden recipients | Exposure scale, disclosure of recipient lists |
| **Sender and routing metadata** | From, Reply-To, timestamps, transport info | May reveal business relationships, addresses, or identities |
| **Signatures/disclaimers** | Name, contact number, title | Accumulates personal data; not a reliable security label |
| **Transport/processing artifacts** | Mail gateway logs, journal copies, spam quarantine | Creates additional stores needing access control and retention |

Some data resides in the mail transport **envelope** and is not fully visible in the headers readers normally see. For example, handling Bcc and actual recipients may require checking at the sending system or gateway. One must not assume that reading To/Cc on a copy of an email reveals all recipients.

### 3.1. Do not scan only the body

A classifier looking only for identifier strings in the body can miss:

- An attached contract PDF.
- A spreadsheet with hidden sheets or columns containing sensitive data.
- A dashboard screenshot containing personal information.
- Content in an old email thread.
- A compressed archive containing multiple documents.
- A sharing link pointing to a data repository with broader access than intended.
- Metadata or filenames that disclose secrets themselves.

Therefore, analysis scope must be explicitly recorded: **which parts the system inspected, which parts it could not inspect, and how uncertainty is handled**.

### 3.2. Unreadable attachments

If a file is encrypted, corrupted, in an unsupported format, or too large to scan, do not conclude it is "safe because no sensitive data was detected." Depending on policy, you may **block sending, route to a review queue, require the sender to declare a label, or use another approved channel**.

Do not attempt to crack passwords or bypass file permissions for classification. The goal is to properly govern uninspectable cases, not to gain unauthorized access to content.

## 4. Distinguishing impact labels and obligation tags

An email may carry one or more classification layers:

1. **Internal security label:** impact or restriction level such as Public, Internal, Confidential, Restricted.
2. **C/I/A vector:** consequences if the message is read without authorization, altered inaccurately, or unavailable.
3. **Obligation tags:** personal data, contractual information, sector-specific records, or other categories per applicable conditions.
4. **Processing purpose:** sending quotes, handling tickets, confirming orders, investigating incidents, or reporting.
5. **Channel and recipient rules:** internal, identified partner, approved recipients, or public release.

Do not automatically equate **contains personal data = all C/I/A dimensions are Critical**, or **internal = no legal obligations**. Assess based on the data, scale, linkability, and actually applicable laws/contracts.

### 4.1. Illustrative label scale

The following table uses a four-label example, **not a mandatory classification system**:

| Label | Description | Example email | Controls typically worth reviewing |
|---|---|---|---|
| **Public** | Content approved for public release per workflow | Published press release | Control editing rights and authenticity |
| **Internal** | For internal work, not for broad public release | Internal meeting schedule without sensitive data | Verify intended recipients, restrict forwarding per policy |
| **Confidential** | Disclosure/alteration could cause significant impact | Customer report with contact fields, unpublished quote | Least privilege, restrict forwarding/export, audit |
| **Restricted** | Disclosure/alteration has particularly severe impact per rubric | Access keys, very large datasets, or highly sensitive records | Channel restrictions, additional approval, strong protection, and review |

A message may have **high C but low I or A**; conversely, a public notice may have low C but high I if altering its content causes major business consequences. Store the C/I/A vector when the governance system needs full analysis, even if the UI displays only a single label.

### 4.2. Regulated tags do not replace internal labels

For example, an email replying to a customer request may contain personal data under applicable law. That fact must be recorded using the **obligation source and scope**, not merely a "Confidential" label.

An email with a partner may be subject to contractual confidentiality commitments without necessarily containing personal data. Conversely, a work email containing a recipient's phone number may raise privacy questions even without the word "confidential" in the subject.

**Classification states impact and protection measures; obligations state compliance requirements; purpose limitation states what the data may be used for.** All three should appear in handling decisions when relevant.

## 5. Rules for aggregating an email's label

An email often has multiple components with different classification levels. A conservative practice is that **the protection level of the entire message is no lower than the most sensitive component accessible to recipients**.

For example:

~~~text
Subject:                 Internal
Body:                    Internal
Quoted history:          Confidential
Attachment PDF:          Restricted
Message handling label:  Restricted   # example internal rule taking the highest level
~~~

Taking the highest level is **an illustrative policy**, not a universal law; it must align with the organization's classification model. When a component is genuinely removed, split into a new message, or transformed into less sensitive data upon assessment, the **transformed output can be reclassified** based on the remaining content and approval workflow.

### 5.1. Do not default labels by sender or domain

A message from an internal account can contain Restricted data; an approved announcement sent from a corporate domain can be Public. A label must not be determined solely by what domain an address ends with.

The recipient's domain **can influence sharing authorization**, not dictate content sensitivity. A recipient being a contracted partner does not mean all data in the message is permitted to be sent to them.

### 5.2. Do not automatically downgrade labels when forwarding

When a user forwards a Restricted email and deletes one sentence at the top, quoted history, attachments, or access links may still retain Restricted content. The system must evaluate **the entire new message** before applying labels and sending policies.

If the system automatically inherits the previous message's label, that is a useful conservative signal, though verification is still required when content has been legitimately minimized/extracted. Do not strip labels simply to bypass DLP controls.

### 5.3. Access audience changes risk level, not necessarily inherent impact

Adding an external recipient can increase exposure risk and sharing scope; sending a message over TLS does not make its content less sensitive. When assessing impact, clearly state **the content, dataset, recipient permissions, and access scale**.

For an email containing a link, the whole message's label also depends on **actual access permissions via the link**. A URL containing no direct content yet opening an entire customer table can carry risk equivalent to accessing that table.

## 6. Criteria for deciding the email classification level

To make explainable decisions, evaluate:

| Criterion | Questions |
|---|---|
| **Data type** | Are there identifiers, financial, health, technical secrets, customer records, or authentication credentials? |
| **Scale** | One individual, a list of many people, or a system-wide dataset? |
| **Linkability** | Can recipients combine codes, timestamps, addresses, or auxiliary info to identify individuals? |
| **Purpose** | Which task is the email sent to perform; are any fields beyond purpose? |
| **Recipients** | Who genuinely needs to know; are there distribution lists, external parties, or auto-forwarding? |
| **Hidden/auxiliary content** | Are there attachments, quoted threads, hidden sheets, image text, metadata, or access links? |
| **C/I/A** | If the message or file is disclosed, altered, or lost, what are the concrete consequences? |
| **Applicable conditions** | Which laws, sector regulations, contractual commitments, or policies apply? |
| **Lifecycle** | How long will the email reside in archives, journals, backups, ticketing systems, or personal devices? |
| **Controllability** | Are there adequate protections for the channel, export rights, revocation, retention, and deletion? |

For data not yet fully determined, record a **needs-review status** and choose commensurate interim measures. Do not label as Public simply because tooling failed to detect entities or an attachment could not be scanned.

### 6.1. Cumulative impact

An email containing three phone numbers may carry different consequences from an email attaching a CSV of hundreds of thousands of customers. Forwarding to a large recipient list changes the scale of parties with potential access.

Do not look at a single sample value. Evaluate **record count, number of affected subjects, history length, export format, and re-downloadability**.

### 6.2. Sensitive content in the subject line

A subject line can be displayed in push notifications, message lists, or search systems even before the user opens the email. Therefore, do not place sensitive identifiers, undisclosed incident details, access keys, or health details in the subject when unnecessary.

For example, instead of putting full name, phone number, and diagnosis in the subject, use a system-issued request reference and store details in an authorized location. A request reference may still link to an individual, so appropriate policy is still required.

## 7. Manual classification: what must the sender know?

In a user-driven classification workflow, the composer must determine **purpose, content, files, recipients, and delivery channel** before clicking Send.

An operational checklist:

1. **Check new content:** was unnecessary information or a secret pasted into the body?
2. **Check quoted history:** are there old exchanges irrelevant to new recipients?
3. **Check attachments:** filename, version, sheets/slides/pages, hidden content, and document labels.
4. **Check links:** access scope, expiration, authorized viewers, download capability.
5. **Check To/Cc/Bcc:** does each person need to receive it; does a distribution list include unexpected external members?
6. **Determine label and purpose:** the label required by internal policy and the reason for sharing.
7. **Choose channel:** plain email, permissioned link, secure exchange portal, or another workflow.
8. **Send and track:** when required by policy, record evidence, revocation deadline, and accountable owner.

### 7.1. To, Cc, Bcc, and reply-all

**To** is typically for direct action owners, **Cc** is for those needing awareness, and **Bcc** can hide recipients from other recipients in many contexts. However, **Bcc is not a content security mechanism**: Bcc recipients still receive the message and can save or forward it. Actual recipient addresses may still appear in transport logs or administrative systems depending on implementation.

**Reply-all** can expand sharing beyond necessity when an email thread includes many people. Before replying-all or forwarding, check both current recipients and historical content; do not rely on a currently displayed Internal label.

### 7.2. Emailing multiple customers

Do not send a table of multiple customers just to resolve one person's request. Separate emails per case, use reference IDs, and enforce access control in the support system.

Even a list of recipient email addresses can be personal or contextually sensitive information. When sending bulk notifications, use an appropriate distribution channel instead of exposing the entire recipient list.

## 8. Automated classification: methods and limitations

Tooling can assist with labeling and alerting, but cannot completely replace business-context judgment. Common methods:

| Method | How it works | Strengths | Limitations |
|---|---|---|---|
| **Rule/keyword** | Searches keyword patterns, subjects, formats | Explainable, fast, easy to test | False positives; misses alternative phrasing |
| **Pattern recognition** | Detects identifier-like, account-like, structured strings | Useful for patterned data | Pattern-like strings may not be real data |
| **Data fingerprint/exact matching** | Matches signatures against a governed dataset | Can detect known source data | Depends on source and transformations; fingerprints must be protected |
| **Metadata-based** | Examines attachment labels, source system, recipients | Fits well-defined flows | Metadata may be missing or wrong |
| **Content analysis/NLP** | Analyzes semantics, entities, context | Detects info hard to express via regex | Biases, limited explainability, possible misses |
| **OCR/attachment extraction** | Reads text in PDFs/images/supported files | Covers data outside the body | Not all formats are scannable; risk of extraction errors |
| **Human-in-the-loop** | Routes high-risk/uncertain cases to authorized reviewers | Handles exceptions and complex purposes | Time-consuming; reviewers also need appropriate permissions |

Systems should document **supported formats, size thresholds, encrypted-file handling, recognition limits, and escalation rates**. Do not advertise "full email classification" when only plain text is scanned.

### 8.1. False positives and false negatives

- **False positive:** the system labels an email Restricted because it contains an account-like string that is actually a synthetic test ID. The consequence may be blocking legitimate work.
- **False negative:** the system fails to detect a customer list inside a screenshot or archive, permitting broad sending. The consequence is data leakage.

The two errors carry different costs. Design policies around **consequence severity and recoverability**, rather than optimizing a single overall accuracy number.

For uncertain cases with high consequences, you can **quarantine, require confirmation, or enforce a protected channel**. For lower-impact cases, you can warn, guide content edits, and record the decision.

### 8.2. Do not arbitrarily send sensitive emails to an external model

If using AI/NLP to classify email, sending content to an analysis service is itself **a data-sharing point**. Check permissions, purpose, processing location, terms of service, retention, log/training data usage, deletion capability, and data-reduction options before sending.

Consider an internal classification service, metadata extraction, tokenization, or processing within an approved trust boundary where appropriate. **Do not copy real emails containing personal data, secrets, or credentials to external tools just to "try out a classifier."**

## 9. Inbound and outbound email classification workflows

Two flows can be designed sharing a policy registry.

~~~mermaid
flowchart TD
    A["Email composed / received / forwarded"] --> B["Collect metadata and permitted inspectable components"]
    B --> C["Analyze subject, body, thread, attachments, links"]
    C --> D["Combine source label, purpose, recipients, obligations"]
    D --> E{"Are there uninspectable components?"}
    E -->|Yes| F["Apply uncertain-case policy: review / restrict / block"]
    E -->|No| G["Propose C/I/A label and obligation tags"]
    F --> H{"Permitted by policy?"}
    G --> H
    H -->|No| I["Block / quarantine / require changes"]
    H -->|Yes| J["Select channel, permissions, masking, minimal audit"]
    J --> K["Send / receive / store within approved scope"]
    K --> L["Attach retention, copies, evidence, and review triggers"]
~~~

### 9.1. Outbound email

Typically requires thorough checks before sending:

1. Authenticate the sender and verify authority to send that data type.
2. Determine actual recipients, groups, aliases, and external addresses.
3. Analyze content and files within authorized capabilities.
4. Check against classification and contractual/legal restrictions.
5. Minimize data where possible: remove quoted history, split attachments, mask, or use restricted links.
6. Verify whether recipients truly need the data and which access rights they need.
7. Allow, require confirmation, route for approval, or block per policy.
8. Record minimal event evidence.

### 9.2. Inbound email

An email arriving from outside may contain customer data or contractually bound documents. Do not automatically label it Internal simply because it lands in an internal mailbox.

Examine:

- Origin and sender identity, while checking spoofing risk.
- Content, attachments, metadata, and intended processing purpose.
- Who inside the organization genuinely needs to handle it?
- Should the email enter CRM, ticketing, search, or training datasets?
- Are retention settings in the mailbox and forwarding systems appropriate?

### 9.3. Moving messages into other systems

When email creates a ticket, opens a CRM record, or feeds a search repository, **outputs can produce many new copies**. A data map is needed describing each point, which fields are extracted, which attachments are copied, who has permissions, and how deletion propagates.

Do not assume "labeled in the mailbox" is enough if the ticketing system does not preserve labels or grants broader access to the entire content.

## 10. DLP policies based on email classification

**Data Loss Prevention (DLP)** can detect or prevent data sharing actions that violate policy. DLP does not replace data governance, because systems only enforce defined rules on content they can observe.

Example risk-based actions:

| Scenario | Illustrative response | Notes |
|---|---|---|
| Public sent externally | Allow if legitimately published | Still verify accuracy and email spoofing |
| Internal sent properly internally | Allow per permissions | Do not assume all teams need it |
| Confidential sent to approved partner | Check purpose, recipients, fields, and channel | A contract does not authorize sharing all content |
| Restricted sent to external personal address | Block or require special channel/approval | Do not rely on the sender clicking "OK" |
| Unscannable attachment | Route to review or restrict per policy | Do not label Public just because no signals appeared |
| Email containing tokens or passwords | Block and direct to a secrets management mechanism | Do not put secrets into alert logs |
| Reply-all with sensitive thread | Warn/restrict recipients and history | Resent content must be evaluated |

Actions must be defined per the organization's label and permission model. A system may choose to warn on low-severity violations, block on severe ones, or require approval. It is not necessary to apply the exact same action to all data sharing the same tag.

### 10.1. Recording DLP evidence without duplicating data

An illustrative event:

~~~text
event_id=MAIL-DLP-2308
message_ref=opaque-mail-reference
direction=outbound
sender_role=customer_support
recipient_type=external_partner
classification=confidential
detector=customer_list_policy
action=approval_required
policy_version=7
result=pending_review
~~~

There is no need to write the full body, phone numbers, recipient records, or tokens into alert logs. A message reference can also be linkable data; access control and retention are needed for audits.

### 10.2. Exceptions must be controlled

If legitimate work requires sending Confidential data over a specific channel, the exception should specify **purpose, sender, recipient, data types, duration, approver, and compensating controls**. Do not grant an indefinite DLP bypass to an entire department.

Every exception requires an expiration date or review event, evidence, and a revocation path; recurring identical exceptions signal that the workflow design needs revision.

## 11. Protecting email: distinguishing technical layers

Email typically traverses multiple servers and intermediary services. Clearly distinguish capabilities and goals.

| Measure | Primary protection | Does not automatically solve |
|---|---|---|
| **SMTP TLS / inter-service TLS** | Protects connections in transit across configured hops | Does not guarantee only final recipients read content if intermediaries store plaintext |
| **S/MIME or OpenPGP when properly deployed** | Can protect content end-to-end and provide auth/signatures per usage model | Does not automatically protect subject/headers, endpoints, key management, or metadata |
| **SPF / DKIM / DMARC** | Supports sender authentication and reduces domain spoofing per mechanism | Does not encrypt or enforce access control on email content |
| **Sensitivity label** | Records security level and can trigger policy | Not guaranteed to be respected by every client and copy |
| **DLP / mail gateway** | Observes and blocks certain content or sending directions | Does not cover all copy channels, encrypted files, or out-of-band apps |
| **Secure document link** | Can restrict viewers, duration, and download rights via document store | Cannot guarantee prevention of screenshots or every form of copying |
| **Access control / MFA** | Reduces unauthorized mailbox and admin access | Does not guarantee sent content will not be forwarded |
| **Audit / retention controls** | Tracks and governs lifecycle | Does not replace data controls at source and recipients |

**Do not call DKIM/DMARC an email encryption solution.** These mechanisms serve authentication or mail handling policies; they do not prevent authorized recipients from reading, downloading, or forwarding information.

### 11.1. Digital signatures do not mean data is cleared for publication

Electronic signatures can help verify authenticity or integrity, but an email containing a signed document can still be Confidential. Recipients must be authorized and content handled per policy.

### 11.2. Encryption does not automatically solve retention

An encrypted email can still reside in mailboxes, archives, backups, or devices authorized to decrypt it. Once processing purpose ends, appropriate preservation/deletion mechanisms are required; encryption does not justify indefinite retention.

## 12. Minimization before sending email

The principle of **sending only necessary data to necessary people** usually reduces risk far more effectively than copying everything and trying to manage every copy afterward.

Ways to implement it:

1. **Replace payload with reference:** send a request code, ticket number, or permissioned link instead of full lists in the body.
2. **Reduce fields:** select only names and contact info needed to perform the service, omitting fields not serving the purpose.
3. **Reduce records:** send only the single case record, not a full customer export.
4. **Strip quoted history:** forward only the necessary reply rather than the entire chain containing old info.
5. **Split files:** send only the approved section, not a workbook with multiple unrelated sheets.
6. **Reduce recipient list:** only those genuinely processing or needing awareness.
7. **Limit access duration:** use expiring links with appropriate download permissions when feasible.
8. **Avoid sensitive subjects:** use neutral titles, keeping details in a properly protected location.
9. **Do not send secrets via email:** use an organization-approved secret management and exchange mechanism.
10. **Assess transformed output:** do not assume data is anonymous simply by replacing names with IDs.

### 12.1. Order support department example

A customer needs a delivery check on order **ORD-2048**. Staff want to ask the operations team about the status.

**Inappropriate approach:**

- Sending the entire customer order list with names, phone numbers, addresses, and purchase history.
- Cc'ing unrelated teams.
- Attaching an admin portal screenshot showing other customers.
- Keeping the entire email thread containing multiple people's personal information.

**More appropriate approach:**

- Subject: "Verify status of ORD-2048".
- Body: order code, error status, and the issue to resolve.
- Link to the record in a system with RBAC, verifying per-order access.
- Send only to the responsible operations team.
- Do not log raw body if it contains personal values.
- When contact data must be shared, include only the exact required fields and approved recipients.

**Order IDs can still link to an individual**, so labels and retention must still be considered; replacing names with codes does not automatically make an email Public.

### 12.2. Checking links before replacing attachments

Using links helps only when the target store genuinely enforces **user/group permissions, authentication, expiration, download limits, and appropriate audits**. An "anyone with the link" link can broaden viewing access even further than sending an attachment directly.

If a URL contains access tokens or secrets in the query string, the URL can leak via history, logs, or forwarding. Do not use links containing static credentials as a minimization solution.

## 13. Email classification policy example

Below is YAML **illustrating email classification rules** in a policy registry; it is not a mandatory email product format and not lesson metadata YAML.

~~~yaml
policy_id: EMAIL-CLASSIFICATION-EXAMPLE
version: 1
status: illustrative_not_approved
scope:
  channels:
    - inbound_email
    - outbound_email
    - forwarding
  analyze:
    - subject
    - body_text_and_html
    - quoted_history
    - supported_attachments
    - visible_and_transport_recipient_metadata
    - shared_links_metadata_where_authorized
classification:
  labels:
    - public
    - internal
    - confidential
    - restricted
  precedence:
    source: approved_internal_scale
    aggregate_message: highest_component_label_when_exposed
  components:
    - subject
    - body
    - quoted_history
    - attachment
    - accessible_link_target_when_verifiable
  unknown_component:
    status: needs_review
    on_external_transfer: hold_or_block_per_risk
obligations:
  evaluate:
    - personal_data_rules_if_applicable
    - contractual_sharing_constraints
    - industry_specific_handling_if_applicable
outbound:
  check_sender_entitlement: true
  check_real_recipients: true
  validate_purpose_and_recipient_scope: true
  require_approved_external_sharing: true
  apply_field_and_record_minimization: true
  prohibit_secrets_in_body_or_attachment: true
  restricted_external_action: review_or_block
logging:
  store_message_body: false
  store_credentials: false
  record:
    - opaque_message_ref
    - sender_role
    - recipient_type
    - classification
    - policy_version
    - action
    - result
retention:
  mailbox_policy_reference: approved_mailbox_retention
  archive_policy_reference: approved_archive_retention
  exceptions: approved_legal_hold_only
  downstream_tracking: required
review_triggers:
  - new_attachment_type
  - new_external_recipient
  - policy_scale_changed
  - new_data_category
  - new_provider_or_gateway
  - retention_changed
~~~

Specifically, **status: illustrative_not_approved** indicates this is a training example. Saving a policy file does not mean the policy is approved or enforced by a gateway. Product support, actual configuration, test evidence, and approval authority must be verified.

Some systems may only inspect links without being able to read target content. Do not claim all linked data has been classified without permission and verification capability.

## 14. Pseudocode for email classification and outbound control

The simulated flow below focuses on **decision logic**, without assuming perfectly accurate inspection tools.

~~~text
function evaluateOutboundEmail(message, senderContext):
    policy = loadApprovedEmailPolicy()
    assert senderContext.isAuthenticated()

    components = extractAuthorizedComponents(
        message,
        includeSubject = true,
        includeBody = true,
        includeQuotedHistory = true,
        includeSupportedAttachments = true
    )

    recipients = resolveActualRecipientsWherePermitted(message)
    detection = classifyComponents(components, policy)

    unknowns = detection.unreadableAttachments
             + detection.unresolvedLinks
             + detection.unsupportedContent

    decision = aggregateAccordingToApprovedPolicy(
        componentLabels = detection.labels,
        originLabels = components.inheritedLabels,
        recipientContext = recipients,
        obligations = detection.obligationTags
    )

    if unknowns.notEmpty():
        return requireReviewOrHold(message.ref, unknowns)

    if containsSecrets(components):
        return blockAndSuggestSecretManager(message.ref)

    if not authorizedToSend(
        senderContext,
        recipients,
        decision,
        purpose = message.approvedPurpose
    ):
        return blockOrRequireApproval(message.ref)

    minimized = requireOnlyNeededData(message, decision)
    channel = chooseApprovedChannel(decision, recipients)

    recordMinimalAudit(
        messageRef = message.opaqueRef,
        label = decision.classification,
        recipientType = recipients.category,
        policyVersion = policy.version,
        outcome = channel.action
    )

    return transmitOrPresentReview(minimized, channel)
~~~

In practice, gateway state, timeouts, idempotency, retries, queues, mail clients without label support, reply/forward edge cases, and newly added content right before sending must also be handled. **Do not replace a legal/policy processing-authority decision with an identity authentication check**, and do not build bypass modes for "trusted senders."

### 14.1. Separating three distinct outcomes

Record independently:

- **Classification result:** what content level does the email have, and what obligation tags apply?
- **Sharing decision:** are the sender and recipient list authorized to exchange this content for a specific purpose?
- **Technical delivery state:** was the message sent, blocked, queued, errored, or bounced?

A Confidential email may be **permitted** to an approved partner over an appropriate channel, whereas an Internal email is **not permitted** to an external personal mailbox if policy forbids it. Classification and authorization are related yet distinct decisions.

## 15. Inventorying email in the data inventory and data map

Simply noting "we have an email system" is insufficient. The inventory should describe **mailbox types, data groups, users, inbound/outbound flows, sharing points, and where copies exist**.

An illustrative model:

~~~mermaid
flowchart LR
    U["Sender / application"] -->|Compose and classify| M["Mail service / gateway"]
    M -->|Internal mail| I["Internal mailbox"]
    M -->|External mail| E["External mailbox / domain"]
    M -->|DLP metadata| D["Audit / security log"]
    I -->|Approved sync| C["Client / device"]
    I -->|Business workflow| T["CRM / ticket system"]
    I -->|Policy retention| A["Mail archive / journal"]
    A -->|Policy backup| B["Backup / restore"]
    T -->|Files or extracted content| F["Search / analytics"]
~~~

Arrows should be treated as **data sharing points** that can change control boundaries. An email sent to a partner can be received, auto-forwarded, imported into the partner's CRM, and backed up by them. The source organization must define recipient responsibilities and processing scope per applicable obligations rather than assuming all copies remain under the source mail server's control.

### 15.1. Suggested metadata fields

| Field | Role |
|---|---|
| mailbox_class / mailbox_owner | Mailbox group and administrative point of contact |
| data_categories | Types of information frequently present |
| sensitivity_label_policy | How labels are assigned and permitted sensitivity levels |
| sender_recipient_scope | Authorized senders/recipients and sharing conditions |
| attachment_and_link_policy | Handling of files, links, and uninspectable formats |
| processing_purpose | Which task email serves |
| custodian / downstream_systems | Teams operating mailboxes, archives, CRM, logs |
| retention_reference | Approved retention trigger and policy |
| hold_and_deletion_process | Exception, deletion, and verification workflow |
| audit_and_review | Evidence, policy version, review schedule |

The data map does not need to store every user's raw subject line. Reference IDs, data categories, and appropriate aggregate statistics can be used; content-storing and audit systems must be permissioned according to actual labels.

## 16. Email classification and retention

**Retention** answers why an email is kept (purpose/obligation), when the clock starts, for how long, and what happens upon expiration. A Confidential or Restricted label **does not automatically define a fixed retention period**.

Emails in a thread can serve multiple purposes: service confirmation, internal discussion, dispute resolution, evidentiary records, or items needing preservation. When deciding retention, distinguish which documents are required records, which are convenience copies, and which parts can be minimized.

### 16.1. Stores and states to distinguish

| Storage location | Retention and deletion questions |
|---|---|
| **Sender mailbox** | Is there a retention schedule by message type/folder or label? |
| **Recipient mailbox** | Is it subject to another policy; which organization owns the recipient? |
| **Sent Items / Drafts** | Are there drafts with leftover data, or copies of sent mail retained? |
| **Deleted Items / Recoverable Items** | Does deleting in the UI remove items from recoverable areas? |
| **Archive / journal** | Are there independent retention obligations, access controls, and separate deletion triggers? |
| **Mail gateway/quarantine** | Do blocked messages retain content, who can view them, and for how long? |
| **Backup** | What are rotation schedules, restore permissions, and post-restore handling? |
| **Devices and clients** | Are there offline sync copies, downloaded files, PST/mbox files, or local caches? |
| **CRM / ticket / search** | Are there copies or extracted snippets governed by separate policies? |
| **External recipients** | Are retention, forwarding, and deletion conditions established in the relationship? |

**Deleting an email from Inbox does not mean all copies are deleted.** Identify obligations, systems under organizational control, and technical capabilities; do not promise revocation of everything sent externally.

### 16.2. Triggers and hold exceptions

Example triggers may include:

- Support ticket closed.
- Contract or business activity completed.
- Project record concluded.
- Record retention period verified complete per valid basis.

Do not use "last time user opened email" as a default trigger if reopening inadvertently extends retention. When a valid preservation requirement applies (*legal hold* or authorized exception), preserve the exact scope, control access, record a review date, and define release conditions. Do not use holds to retain entire mailboxes indefinitely without justification.

### 16.3. Forwarded emails do not automatically inherit deletion

A sender may delete an email in their own mailbox, yet copies forwarded to other people or systems still persist. Handling must follow actual control boundaries, agreements, and applicable conditions, with confirmation where accountability lies.

**Email recall is not a reliable deletion mechanism across environments.** A message already read, downloaded, forwarded, or transferred to another system often cannot be fully recalled.

## 17. Logs, backups, copies, and test data

### 17.1. Mail system logs

Mail gateways, spam/DLP filters, and audit systems can log sender, recipient, subject, message ID, label type, and handling decision. Some configurations log even more, including full body or attachments.

Determine:

- Which fields are genuinely needed for investigation or proving decisions?
- Is logging the raw subject required, or can a reference code be used?
- Do logs contain Bcc lists or personal addresses?
- Who has permission to search, export, and alter log retention?
- Are logs shipped to an observability provider, SIEM, or another ticketing system?

**Do not write sensitive content into DLP logs simply to prove it once appeared.** When investigation is needed per workflow, link to access-controlled evidence instead of duplicating payloads across systems.

### 17.2. Backup and restore

A mail backup may span years of history and thousands of people's messages, magnifying impact upon unauthorized access. Assess based on **cumulative content, decryption access, restore permissions, and copy scope**, rather than a single sample email.

A restore operation must verify permissions, retention state, and prior handling requests. Expired or validly deleted data should not be brought back into active service simply by restoring an old snapshot.

Immutable backups may not support immediate per-message deletion; rotation policies, access restrictions, justified exceptions, and post-restore reapplication mechanisms are required per applicable obligations. Do not assume backups are automatically exempt from all deletion requirements.

### 17.3. Testing environments

Do not load real mailboxes into test, demo, or AI tools merely to evaluate classifiers. Create **synthetic emails** structured to simulate realistic scenarios: multi-level attachments, reply chains, sensitive subjects, links, Bcc, unreadable attachments, and fictitious identifiers.

If production data is genuinely required under a valid exception, obtain approval, define scope, provide commensurate environment protection, set an expiration, define snapshot/log deletion, and record cleanup evidence.

## 18. Applied scenario: customer support and delivery partner

Suppose an e-commerce platform has a support mailbox. Staff receive a customer email about a misdelivered order, attaching a photo of the shipping label and the recipient's phone number. Staff want to forward it to the delivery partner and Cc the operations team.

### 18.1. Component analysis

| Component | Data that may appear | Assessment |
|---|---|---|
| Subject | Order code, customer name if written | Edit subject so extra info is not exposed |
| Body | Issue description and delivery address | Keep only what the partner needs to resolve |
| Attached image | Name, address, phone number, tracking code | Inspect image content before sending |
| Quoted history | Previous emails from customer and support | Do not forward the entire thread unnecessarily |
| Recipients | Partner, support team, operations team | Verify each party has a duty to know |
| Data map | Support mailbox → partner; mailbox → ticket | Record both sharing points and copies if backed up |
| Retention | Email, ticket, logs, and partner's copy | Define per approved purpose and obligations |

Assume the message's C impact is **Confidential** per the internal rubric because it contains personal contact data. This is an **example**, not a mandatory label. Personal data tags may apply if within relevant regulatory scope.

### 18.2. Recommended handling

1. Confirm the partner is responsible for resolving that specific shipment.
2. Create a new email or minimal shared ticket instead of forwarding the whole chain.
3. Provide only the tracking code, error description, and genuinely necessary contact fields.
4. If using the shipping label photo, crop/redact unnecessary info; verify the edited image rather than trusting removable overlays.
5. Send over an approved channel to the right client/address with appropriate protection requirements.
6. Specify retention and processing scope in the support system and at the recipient.
7. Record audit logs at the reference-ID level; do not store images/addresses in logs.
8. Once the issue closes, execute data lifecycle policies and handle copies within scope of responsibility.

**A labeled email does not replace a sharing decision:** even if the sender selects Confidential, the system must still verify recipients, purpose, and permitted data scope.

## 19. Email classification test suite

Policies must be tested against **representative content and enforcement boundaries**, not just simple text examples.

| Test case | Expected outcome per policy example |
|---|---|
| Email containing only approved public information | Not blocked solely for being sent externally |
| Routine body, attachment contains customer list | Label and decision reflect the attachment |
| Subject contains sensitive identifier, empty body | Sensitivity detected from subject when scanning supports it |
| Reply-all with Confidential quoted history | Not downgraded based on short reply text |
| Unreadable ZIP attachment | Unverified status; hold/review workflow applied |
| Photo containing personal address | Detected if OCR supported; limitations noted if unreadable |
| Publicly open link to Restricted data | Link permissions evaluated; URL not treated as Public data |
| Recipient is a group with external members | Effective recipient scope checked or review required |
| External Bcc recipient | Sharing decision not bypassed due to hidden recipient |
| Internal label yet body holds access secret | Blocked or routed per secrets policy |
| Synthetic test file resembling ID numbers | False positive logged and detection refined under control |
| Sender has an expired exception | Policy bypass disallowed |
| Email ingested into CRM/ticket | Content, label, and retention governed on copies |
| Mailbox restored from old backup | Deletion/permission states checked and reapplied as needed |

### 19.1. Metrics to monitor

| Metric | Governance value |
|---|---|
| Percentage of messages classified within defined scope | Shows policy coverage; does not itself prove accuracy |
| False positives / false negatives on approved test set | Identifies overly restrictive or missing rules |
| Percentage of unanalyzable attachments | Measures technical blind spots |
| Count of blocked misdirected external sends | Reveals out-of-purpose sharing risks |
| Rate of expired exceptions | Prevents accumulated bypasses |
| Review turnaround time | Ensures cases are resolved rather than stuck indefinitely |
| Percentage of downstream flows with retention mapping | Covers tickets, archives, logs, backups, and SaaS |
| Policy changes requiring retesting | Ensures classifiers stay accurate after updates |

Do not measure success by **blocking as many emails as possible**. Systems must reduce unauthorized sharing while permitting legitimate work for approved purposes and recording decision rationale.

## 20. Change management and accountability

Participating roles:

- **Data owner:** determines which data is used and shared for business duties; participates in approving labels and purposes.
- **Data steward:** standardizes information types, tags, metadata, catalogs, and email flows into other systems.
- **Data custodian/Mail platform:** implements label configs, mail gateways, mailbox permissions, archives, retention, backups, logs, and deletion techniques.
- **Security:** defines C/I/A criteria, detection patterns, DLP policies, exception reviews, and monitoring.
- **Privacy/Legal:** verifies personal data processing conditions, sharing restrictions, holds, and applicable obligations.
- **Users:** verify recipients, purpose, and outgoing content; do not intentionally evade policy or copy data to unapproved channels.
- **Vendors:** execute agreed obligations and controls within their service scope.

### 20.1. Mandatory review triggers

- New data types appearing in emails or attachments.
- Adding tools to automatically summarize, translate, or analyze emails with AI.
- Syncing emails to a new CRM, ticketing tool, search index, SIEM, or data warehouse.
- Adding a provider, changing storage regions, or forwarding to third parties.
- Changing label rules, classifiers, policy versions, or data volume.
- New mail clients dropping labels or failing to enforce restricted permissions.
- Changing retention, archive, legal hold, or backup mechanisms.
- Discovering sensitive data in logs or exports.
- Misdirected-sending incidents, unexpected forwards, or discovered public links.

Every change requires re-evaluating scope, testing, and updating the data map. A strong email policy has **accountable owners, versioning, effective dates, evidence, and discrepancy-handling procedures**.

## 21. Handling misdirected email sharing incidents

If a Confidential or Restricted email is sent in error, prioritize **stopping further spread and activating incident response**, not just deleting the message from the sender's mailbox.

Illustrative workflow:

1. **Log and triage the incident:** identify label, content, number of affected people, recipients, and channel.
2. **Stop ongoing sharing:** halt related auto-forwards/jobs, revoke links where possible, inspect permissions.
3. **Scope copies:** check outbox, recipient mailboxes, CRM, tickets, archives, logs, and known downstream systems.
4. **Coordinate with recipients:** request restriction on use/sharing and content handling per workflow and applicable obligations.
5. **Preserve necessary evidence:** reference logs, timestamps, recipients, policy version; minimize duplicating sensitive data in reports.
6. **Assess obligations:** authorized teams determine notification duties, affected parties, and appropriate legal steps.
7. **Fix root causes:** wrong recipient group, stale metadata, missing allowlist, DLP miss, unclear user guidance.
8. **Post-incident verification:** confirm permissions revoked, copies handled within scope, and update classifiers and test cases.

Do not promise "fully recalled" if the email entered external environments or recipients made copies. Reports must distinguish **verified actions**, **partner-dependent steps**, and **open exceptions/tasks**.

## 22. Common pitfalls

| Pitfall | Consequence | Improvement |
|---|---|---|
| Checking only subject to assign label | Misses attachments and quoted history | Analyze all components within authorized scope |
| Assuming "confidential" in signature secures mail | Disclaimers do not restrict recipients | Enforce actual permissions and controls |
| Treating all internal mail as Internal | Overlooks customer data/secrets in work email | Classify by content and impact |
| Treating all personal data as Critical | Fails to evaluate C/I/A in context | Keep obligation tags separate and use impact rubric |
| Assuming TLS lets mail go anywhere | No control over recipients or destination storage | Verify purpose, channel, and permissions |
| Using Bcc as a security control | Recipients still get content and can forward | Minimize recipient lists; do not use Bcc to justify sharing |
| Assuming DLP silence means Public | False negatives, unreadable files, images/links | Handle unknowns, human review, and scope testing |
| Labeling in mail client while APIs drop labels | Downstream fails to enforce policy | Test cross-system propagation, metadata, and permissions |
| Masking only in the email reader UI | Attachments and raw content still exist | Minimize fields before sending; govern original copies |
| Using broad "anyone with link" links | Over-broad access even without attachments | Link to identified recipients with expiration and proper rights |
| Deleting from Inbox equals complete deletion | Archives, backups, recipients, devices retain copies | Maintain data map and track cleanup across stores |
| Keeping all emails forever for evidence | Increases data volume and cumulative risk | Retention by purpose/obligation; keep only what is needed |
| Copying real mailboxes to test classifiers | Leaks data into weaker environments | Synthetic emails and controlled exceptions |
| Logging full body in DLP logs | Defensive tool creates new sensitive copies | Audit metadata and protect evidence separately |
| Granting indefinite DLP bypasses | Exceptions become permanent gaps | Scoped and time-bound approvals |
| Assuming "Recall email" deletes all copies | False conclusions after delivery/forwarding | Distinguish feasible recall from destination copies |

## 23. Case exercises

### Scenario A — Routine subject, sensitive attachment

An email has the subject "Requesting meeting input," a one-sentence body, yet attaches an Excel file containing a list of many customers and addresses.

**Question:** What should classification be based on? Can it be sent to the entire department?

**Guidance:** Assess the file's content, number of affected people, linkability, and purpose. The message label must reflect the attachment per approved rules. Only individuals genuinely needing the data may receive it; consider sharing via an authorized repository instead of emailing the full file.

### Scenario B — Forward containing old history

An employee forwards a project progress reply to a partner. The quoted history contains internal comments on finances and strategy.

**Question:** What must be handled before sending?

**Guidance:** Do not send the entire thread unnecessarily; extract only information serving the partner, check attachments, recipients, and the output's label. Non-sensitive new text does not make old history non-sensitive.

### Scenario C — DLP cannot read ZIP

The mail gateway scans the body but cannot read an encrypted ZIP. The sender selects Public and asks to send externally urgently.

**Question:** Can it be treated as safe because no sensitive info was found?

**Guidance:** No. Distinguish "not detected" from "could not inspect." Apply a hold/review workflow or an approved channel based on risk, with human verification of content and purpose.

### Scenario D — Link replacing attachment

Staff replace a customer record file with a link. The link is set to "anyone with the link can view" without sign-in.

**Question:** Has replacing the file with a link reduced risk?

**Guidance:** Not necessarily; it may broaden access. Restrict by identity, scope, duration, download rights, and audit. Broad-access links are not a substitute for classification.

### Scenario E — Email copied into CRM

A customer emails service feedback attaching identity documents. The system auto-syncs all emails and attachments to CRM, search, and an external summarization tool.

**Question:** Which sharing points must be inventoried and reviewed?

**Guidance:** Mailbox → CRM, CRM → search, CRM/email → summarization tool, along with each system's logs and backups. Assess purpose, necessary fields, providers, deletion capability, permissions, and separate retention; do not assume mailbox labels protect all copies.

### Scenario F — Bcc'ing a customer list

Staff send an announcement to many customers using Bcc and assume this involves no personal data processing requirements.

**Question:** Is that understanding correct?

**Guidance:** No. Bcc only affects recipient-list visibility in many cases; the organization still processes email addresses and delivers content to many people. Assess purpose, applicable basis/conditions, delivery method, logs, and recipient rights.

### Scenario G — Deleted message still in archive

A user deletes an email containing personal info from their Inbox. The archive retains messages per policy and old backups still hold the data.

**Question:** Can you report "completely deleted"?

**Guidance:** Not without verifying stores. Check valid retention/holds, deletion scope in mailboxes and archives, backup rotation, restore permissions, and external copies. Clearly report what was handled and what remains dependent.

### Scenario H — Automated misclassification

A test email with a dummy ID-like string is blocked, whereas an email attaching a screenshot of real data is allowed through.

**Question:** How should the system be improved?

**Guidance:** Assemble synthetic test sets and controlled cases, analyze false positives/false negatives, improve detection, apply OCR where appropriate, handle unknowns, and refine human review. Do not send real data to external tools just to improve detectors.

## 24. Email classification implementation checklist

- [ ] Internal labels and C/I/A rubric defined appropriately for email.
- [ ] Obligation tags attached per applicable conditions rather than replacing labels with a single word "regulated."
- [ ] System knows which components are analyzed: subject, body, thread, attachments, links, and metadata.
- [ ] Handling defined for unreadable files, unverifiable links, archives, and image content.
- [ ] Senders and authorization systems checked against purpose and actual recipients.
- [ ] Approved component-level and aggregate message labeling rules exist.
- [ ] Forwarded emails, reply-all, and distribution lists treated as sharing events.
- [ ] Minimization mechanisms in place: reducing fields, rows, history, attachments, and recipients.
- [ ] Bcc, TLS, or disclaimers are not used to replace permission/purpose controls.
- [ ] DLP policies and warn/block/review actions align with consequence severity.
- [ ] Uncertain cases are not automatically marked safe.
- [ ] Tests cover false positives, false negatives, and attachment formats.
- [ ] Minimal audit logging avoids recording raw body or tokens unnecessarily.
- [ ] Data map covers mailboxes, mail gateways, clients, CRM, tickets, archives, logs, backups, and external parties.
- [ ] Retention aligned with purpose/obligations and justified triggers.
- [ ] Workflows exist for legal holds, deletion requests, and post-restore checks.
- [ ] Classifier test data prioritizes synthetic emails; production exceptions are controlled.
- [ ] Accountable owners, policy versions, review schedules, and incident response workflows exist.
- [ ] Adding AI tools, partners, or new storage systems triggers reassessment.
- [ ] Actual configuration verified rather than relying only on UI labels.

---

**Key takeaway:** **Email classification** must treat email as a **collection of content and sharing points**, not merely a subject line or a toolbar label. Evaluate body, quoted history, attachments, links, recipients, and metadata; assign impact levels and obligations in context, limit data by purpose, apply appropriate access/DLP/encryption controls, and track copies across mailboxes, logs, archives, backups, devices, CRM, tickets, and third parties. A classification decision has value only when it leads to **enforceable handling rules and verifiable evidence throughout the email lifecycle**.
