# Preventing Email Misdelivery: Designing DLP Around Recipients, Content, and Sharing Lifecycles

> **Chapter:** Data loss prevention  
> **Topic:** Preventing email misdelivery  
> **Module context:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Designing data classification and minimization policies from inventory and sensitivity labeling to defining processing purposes and sharing scope. Applying masking, collection limits, retention, deletion, and protecting logs, copies, and test data throughout the entire lifecycle.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **email sent to the wrong recipient**, **wrong file/content sent**, **unintended recipient expansion**, and **phishing/spoofing**.
2. Analyze risks from **To, Cc, Bcc, Reply All, Forward, autocomplete, aliases, distribution lists, external forwarding, lookalike domains, and duplicate display names**.
3. Use **inventory, classification, purpose, field-level minimization, and recipient authorization** to decide which content may go to whom.
4. Design controls at **composer, API, pre-send service, mail gateway, attachment/file link, queue, and delivery provider**; understand each point's limits.
5. Choose **warn, require confirmation, approval, quarantine, block, and recipient-specific projections** by risk/context instead of blocking every message containing text resembling sensitive data.
6. Understand the limits of **TLS, S/MIME, OpenPGP, SPF, DKIM, DMARC, undo-send, message recall, link expiration, and revocation**.
7. Design **policy-as-code, alert schemas free of raw PII, illustrative Java/Spring Boot, state machines, race/duplicate prevention, monitoring, and tests**.
8. Coordinate **post-misdelivery response** by limiting exposure, verifying recipients, reconciling copies, retaining minimal evidence, and handling scoped retention.
9. Distinguish **blocked pre-send**, **provider ACK received**, **delivered to destination server**, **read**, and **deleted at recipient**; never extrapolate from a single signal.

## 1. What is "email misdelivery"?

**Email misdelivery** occurs when content or files are transmitted to an **incorrect, unauthorized, no-longer-needing recipient, or through an inappropriate channel/purpose**; it also covers cases where the recipient is right yet **the attached file, data fields, or level of granularity are wrong**. This can arise from accidental human error, automated list expansion, missing workflow verification steps, or intentional misconduct requiring separate investigation.

For example, a Support staff member needs to send **order status codes** to a delivery partner yet attaches a CSV holding phone numbers, addresses, and customer notes for multiple orders. Even though the partner's email address is right, the payload **still exceeds approved purpose and scope**.

Core mindset:

**Sending to the right person is not enough; you must send the right data, for the right purpose, via the right channel, at the right time, under proper authorization.**

### 1.1. Questions that must be answered

- Who is initiating the message, and via which app/account?
- Who are the actual recipients, including To/Cc/Bcc, mailing lists, and known forwards?
- Which **fields, records, and file versions** is the recipient permitted to see?
- What is the true purpose; could only status, a reference, or an aggregate be sent?
- What data carries Confidential/Restricted labels, or is there unclassified data?
- Do files, links, inline images, thread history, quotes, or metadata contain sensitive info?
- Can the control point block before delivery, or only detect post-event?
- If already sent, what exposure scope and copies can be reconciled?

## 2. Taxonomy of misdelivery patterns

| Scenario | Example | Risk |
| --- | --- | --- |
| Wrong autocomplete contact | Picking a similar address after typing a few letters | Data reaches out-of-scope person |
| Duplicate display name | Two contacts both display as "Minh" | User reads display name instead of actual address |
| Lookalike domain | `partner.example` vs. `partnerr.example` | Sent to another organization or spoofed domain |
| Reply all | Thread includes extra participants; reply attaches private file | Disclosed to unneeded audience |
| Forwarding whole thread | Sends full quoted history/old attachments | Leaks PII and internal info |
| Mixing To/Cc/Bcc | Putting a recipient list needing privacy into To | Exposes recipient list/relationships |
| Dynamic group/list | Sending to alias with newly added members | True audience differs from group name |
| Auto-forward | Personal mailbox auto-forwards externally | Data exits via hard-to-control path |
| Wrong attachment | Picking similarly named file or unredacted draft | Leaks raw records |
| Right file type, wrong customer | Selecting another tenant's invoice | Cross-tenant exposure |
| Overbroad share link | Pasting an "anyone with link" URL | Access beyond intended list |
| Wrong body content | Copy-pasting an account number or another case's details | Sensitive data inside email body |
| Sending to offboarded recipient | Former partner still in address book | Exceeds timeframe/purpose |
| Mail-merge/template mismatch | Email for A paired with data row for B | Batch-scale cross-customer leak |
| Misconfigured automated job | Scheduled report sends whole dataset to wide list | Large-scale scope error without human review |
| Compromised account | Attacker uses valid mailbox | Not merely accidental human error |

DLP must address **multiple failure modes**, not solely flagging unfamiliar email strings or regexes inside attachments.

## 3. Threat model: assets, actors, recipients, and boundaries

An email flow crosses multiple entities:

~~~text
Authenticated sender
    -> Composer / CRM / notification service
    -> Recipient directory + policy
    -> Draft body / history / attachments / file links
    -> Pre-send DLP + authorization
    -> Outbox / queue / mail gateway
    -> Sending provider / SMTP relay
    -> Recipient domain / mailbox / forward rules
    -> Recipient device, local copies, downloads, backups
~~~

**Organizational boundaries are not permission boundaries.** Someone in the same domain may lack permission to view a record. Someone outside the domain may be a partner approved for exact scope.

Assets requiring evaluation:

- Contacts, addresses, free text, identifiers, vouchers, access secrets.
- CSV/XLSX files, PDFs, images/scans, archives, email history, log exports.
- Recipient lists and relationships (Cc/Bcc/list memberships).
- Tokenized URLs, attachment IDs, object versions, signed links.
- Evidence, DLP scan results, quarantine copies, and email audit metadata.

### 3.1. Unique risk once email leaves the organization

Once content is handed off to a recipient's mail server, **the sender generally loses absolute technical power** to delete copies in recipient mailboxes, downloaded files, forwards, archives, or backups. Hence **pre-send enforcement** matters far more than relying on post-send recall.

## 4. Which data needs protection?

DLP cannot perform well without knowing what data exists and why it is used. For each field/asset, track:

| Attribute | Example | Why Needed |
| --- | --- | --- |
| Data category | `personal.contact`, `identity.document`, `credential` | Classifies harm and protective controls |
| Sensitivity label | `Internal`, `Confidential`, `Restricted` | Baseline egress rules |
| Source/owner | Order Service, case owner | Verifies trusted data provenance |
| Tenant/subject scope | Tenant A, order X | Prevents cross-record misdelivery |
| Purpose | `active_delivery`, `support_resolution` | Prevents sharing out of convenience |
| Allowed recipient | Partner approved for order X | Avoids broad domain allowlists |
| Allowed fields | `orderRef`, `status`, `relayRef` | Constrains payload |
| Retention/lifecycle | task complete, expired, hold | Shows whether retention still applies |
| Derived copies | PDF, OCR, thumbnails, reports | Prevents protecting DB only |
| Control coverage | API, email gateway, client, provider | Identifies where blocking works |

**If a field is unnecessary, do not collect or populate it hoping DLP masks it later.** If a partner needs only delivery status, strip phone/address from the payload before composing the email.

## 5. Recipient authorization differs from email syntax validation

A syntactically valid email address **does not mean** the recipient is authorized to view the data.

~~~text
Syntactically valid?              Yes
Mailbox/domain may exist?         Maybe
Recipient identity verified?      Uncertain
Still an approved partner?        Uncertain
Authorized for case/order X?      Uncertain
Permitted Restricted fields?      Must check
Purpose still valid?              Must check
Allowed to onward forward?        Must assess separately
~~~

### 5.1. Check permissions per recipient

One email sent to three people may span **three different authorization tiers**. If content is sensitive and not every recipient is cleared for the same body/attachment, **split the message or reduce content to the lowest common permitted level**—never adopt the highest-clearance recipient's level for everyone.

### 5.2. Internal recipients are not automatically authorized

An internal distribution list may include staff outside the project team. Sharing a domain does not ensure shared tenant, case assignment, or need-to-know. Domain-level exceptions must undergo scope review.

## 6. To, Cc, Bcc, and security implications

| Field | Communication Role | Data Risk |
| --- | --- | --- |
| To | Primary recipients | Wrong address or out-of-case disclosure |
| Cc | Carbon-copy recipients | Broadens disclosure beyond task |
| Bcc | Hidden from standard recipients | Can mask true audience or expose email lists if misused |
| Reply-To | Reply destination | Can route sensitive replies elsewhere |
| From/Sender | Display and technical sender identity | Can be spoofed or compromised |
| Mailing list | Single address expanding to many | Membership can drift invisibly |
| Forward rule | Automatic forwarding | Copies land in unexpected external domains |

### 6.1. Bcc is not a DLP control

Bcc hides **recipient lists from other recipients** in certain contexts, yet **does not authorize content sharing**. Including an unauthorized address in Bcc is still misdelivery.

### 6.2. Never put customer rosters in To/Cc

For bulk notifications, send **individually** or via bulk-sending services with verified recipient isolation. An email list itself is personal data; exposing addresses even with benign bodies is a leak.

### 6.3. Reply-To must be inspected

An email showing a trusted From address yet a different Reply-To can trick staff into replying with sensitive files to unauthorized outsiders. Reply flows must verify **final recipients**, not just display names.

## 7. Autocomplete, address books, and lookalike domains

Autocomplete speeds typing yet introduces errors:

- Old contacts rank highly due to past frequency.
- Two individuals share the same name at different companies.
- Similar addresses differ by one character in the domain.
- Aliases get reassigned to new owners.
- Partners whose contracts ended remain in address books.
- Unicode/punycode makes domains resemble trusted ones.
- Recipient mailboxes get rerouted or forwarded.

### 7.1. What UX should do

- Display the **full actual address**, not only display name, when sending sensitive files.
- Highlight **external / unapproved / first-time** recipients.
- For risky recipients, require confirming **exact identity and purpose**, not merely clicking Yes twice.
- Distinguish **partners approved for the current task** from "emailed before."
- Never create permanent allowlists simply because a user clicked past one warning.
- Look up contacts from **authoritative directories** with clear owners.
- For IDNs, display domains under anti-confusable UX rules rather than trusting visual appearance for permissions.

### 7.2. Limits of canonicalization

Apply standard technical domain normalization where appropriate, yet **never arbitrarily lowercase, strip dots, drop plus-tags, or fold Unicode in local-parts and treat two mailboxes as identical**. Delivery routing depends on the provider; faulty canonicalization conflates distinct recipients into one identity. Base permissions on **trusted recipient identity/registries**, not ad-hoc string comparisons.

## 8. Distribution lists, group aliases, and dynamic membership

An address like `team@partner.example` may expand to dozens of people, including out-of-case members. Lists can expand:

- directly inside the mail client;
- at the sending server;
- at the receiving provider/list service;
- via post-delivery forwarding rules.

### 8.1. Known vs. unknown memberships

**Organization-managed groups:** memberships can be resolved and per-member permissions checked at send time, provided connectors are trusted and fresh.

**External distribution lists:** **actual members may be unknown**. For sensitive data, review partner sharing terms and prefer **secure portals or recipient-specific access** over emailing raw attachments to opaque aliases.

### 8.2. Membership changing between check and dispatch

If pre-send checks resolve a group at T1 yet dispatch runs hours later, members may change by T2. For high-risk data, **re-resolve/reauthorize close to dispatch**, snapshot audiences safely, or send access links authorizing on every open.

## 9. Reply all, Forward, and email history

A reply can carry **old quoted text, signatures, links, and prior attachments** to newly added recipients.

### 9.1. Frequently missed content

- Inline quoted text holding old customer data.
- Email addresses and personal signatures of prior thread participants.
- Attachments retained from earlier messages.
- Unredacted draft versions of files.
- Forwarded message headers carrying metadata.
- Still-active document links.
- Screenshots embedded as inline images.
- Sensitive content collapsed/hidden in UI yet intact inside MIME bodies.

### 9.2. Design controls

- When forwarding to new recipients, **inspect the entire body/MIME payload and attachments**, not merely the user's new lines.
- Offer **forward summary/projection** options instead of full threads.
- On reply-all, highlight **newly added recipients** and why the thread holds sensitive data.
- Never grant forwarding rights automatically just because the sender could read the original mail.
- For embedded links/files, revalidate the new recipient's rights rather than treating links in threads as grants.

## 10. Inspecting bodies, subjects, templates, and signatures

Misdelivery is not limited to attachments. Email bodies can hold raw phones, addresses, ID data, verification codes, tokens, or unrelated case info. Subjects can expose person names, medical states, or sensitive case codes.

### 10.1. Templates with placeholders

An automated mailer may resolve the right email address yet bind the wrong attachment:

~~~text
template:
  recipientEmail = customer.email
  orderRef       = order.ref
  supportCase    = supportCase.ref
  attachmentRef  = report.objectRef

BUG:
  recipientEmail pulled from row A
  attachmentRef pulled from row B
~~~

This causes a **cross-record/cross-tenant data leak** even though `recipientEmail` was valid for row A. Bind **recipient identity–subject/tenant–resource** server-side and verify attachments belong to the exact business context.

### 10.2. Never email raw tokens unnecessarily

Password-reset or verification links use dedicated short-lived tokens; keep them out of logs, tickets, or analytics. For sensitive data, issue only **minimal capabilities with expiry, recipient binding, and controlled access** per approved design.

### 10.3. Multilingual content and character encodings

English-only regexes miss Vietnamese PII or text in images. MIME, HTML entities, quoted-printable, base64 encoding, and varied charsets also break naive scanners. Use maintained mail parsers rather than running regex directly on raw bytes and claiming full coverage.

## 11. Attachments: file classification and derived copies

An email may carry:

- CSV/TSV/XLSX with multiple sheets, hidden rows, formulas, comments, pivot caches.
- PDFs with text layers, form fields, annotations, metadata, embedded attachments.
- Images holding text, QR codes, thumbnails, EXIF/location, OCR content.
- Multi-layer ZIP/archives, encrypted files, password-protected attachments.
- Document templates holding tracked changes, comments, or old versions.
- Screenshots, log bundles, database dumps, or source code with secrets.
- Files named `"public"` whose contents are `Restricted`.

### 11.1. What to verify?

1. Does the file belong to the **exact tenant/case/order** and approved version?
2. Must the whole file be sent, or only a summary/status?
3. Do file labels/categories have trusted provenance?
4. Is there hidden or derived content holding raw data?
5. Can the DLP scanner parse the actual format?
6. Was the file truly redacted rather than merely UI-masked?
7. Is the recipient cleared for the entire file and embedded objects?
8. When unscannable, how does policy handle `UNSCANNABLE`?
9. Between scanning and sending, could bytes/versions change?
10. Do copies exist in quarantine, logs, queues, or providers?

### 11.2. Scanning pre-send while preventing TOCTOU

If a scanner checks file version 2 while the mailer fetches version 3 from object storage at dispatch, scan results no longer apply. Use **immutable artifact references, content digests, object generations/versions, and revalidation** to ensure **only the exact scanned bytes leave**.

### 11.3. Encrypted/password-protected files

When scanners cannot read content, never mark `scanNegative=true`. Set status to `UNSCANNABLE/INCONCLUSIVE`, then warn, quarantine, require approval, or block based on risk and task. Never instruct users to email passwords in the same unprotected channel.

## 12. File links and download permissions instead of raw attachments

Sending **links to a protected portal** instead of raw attachments reduces permanent inbox copies—yet links also pose risks.

| Link Type | Risk | Mitigation |
| --- | --- | --- |
| Public link | Anyone with URL can view | Never use for unapproved sensitive data |
| Bearer signed URL | Forwardable and usable while valid | Short TTL, true revocation capability, narrow scope |
| Authenticated portal link | Only authenticated/authorized users | Recheck actor–record–purpose on every open |
| One-time capability | View-count or condition limited | Races/replays; never assume absolute safety |
| Folder link | May expose multiple documents | Grant exact file/field/version |
| Download-enabled link | Creates recipient copies | Evaluate whether view/review suffices |
| Partner-identity-bound link | Reduces mis-sharing | Check aliases/groups and forwarding |

### 12.1. Revoking links does not recall downloaded files

If a recipient already downloaded the CSV/PDF, **changing ACLs or expiring the link blocks only new accesses within managed scope**. Never claim the file vanished from laptops, mailbox backups, or forwarding servers.

### 12.2. Do not treat unguessable object keys as authorization

Long URLs or random object keys do not replace authorization. For `Restricted` docs, the backend/object layer must check **who is requesting, current permissions, and valid purpose**.

## 13. Pre-dispatch email misdelivery prevention architecture

A pipeline can be structured as:

~~~mermaid
flowchart TD
    A[User / service composes email] --> B[Trusted identity + tenant + purpose]
    B --> C[Resolve To/Cc/Bcc recipients + groups]
    C --> D[Authorize recipients against resource/fields]
    D --> E[Check body, attachments, links, labels]
    E --> F[Classify + DLP detections + context]
    F --> G{Policy decision}
    G -->|DENY| H[BLOCK + metadata audit]
    G -->|REVIEW| I[Quarantine / approval workflow]
    G -->|WARN| J[Display risk + validated confirmation]
    G -->|ALLOW| K[Pin message + attachments + recipients]
    J --> K
    I -->|Approved with scoped version| K
    K --> L[Queue / send boundary revalidation]
    L --> M[Mail gateway / delivery provider]
    M --> N[Actual submission/delivery status]
    H --> O[DLP alert/triage]
    I --> O
    M --> O
    N --> O
~~~

### 13.1. Approved paths must traverse real PEPs

Client UI warnings fail if users call send APIs directly, automations use alternate SMTP credentials, or jobs use unchecked service accounts. Place **enforcement at server/gateway boundaries** for controlled flows; client warnings aid users.

### 13.2. Governance of coverage

Inventory every sending path: web apps, CRMs, ticketing tools, marketing platforms, webhook-to-email, batch jobs, mobile clients, SMTP relays, shared mailboxes, third-party SaaS, scan-to-email. Paths lacking PEPs need **blind-spot reports, owners, and compensating controls**.

## 14. Pre-send, mail gateways, and post-send monitoring

| Stage | Visible | Actionable | Limits |
| --- | --- | --- | --- |
| Composer/pre-send | Sender, recipients, draft, metadata | Warn, block, adjust recipients/projection | May miss full MIME/forward expansion |
| Backend send API | Actor, business context, attachment refs | Authorize, scan, hold in queue | Other channels may bypass |
| Pre-egress mail gateway | MIME bytes, envelope recipients, route | Quarantine/block if inline | May lack tenant/case purpose context |
| Provider submission | Provider accepted/rejected | Record submission status | ACK does not mean read |
| Remote delivery result | Select delivered/bounced signals | Scope investigation | Does not prove no forwarding/copying |
| Post-send | Logs, recipient feedback, link hits | Containment, revoke links, outreach | Cannot erase recipient-side copies |

### 14.1. PEP decisions differ from outcomes

`requestedAction=BLOCK` is policy intent. `actualOutcome=BLOCKED_VERIFIED` holds only with PEP confirmation. On timeout or unclear confirmation, log `UNKNOWN/INCONCLUSIVE` rather than counting it as blocked.

### 14.2. Never trust client-only confirmations

If a user ticks "I understand" in the UI yet submits a modified payload right after, that confirmation is void. Confirmations/approvals must bind **message digest, recipient set, attachments, purpose, policy version, and time bounds**, and be rechecked pre-dispatch.

## 15. Recipient-specific minimization: send less before DLP inspects

Delivery system example:

| Recipient/Purpose | Required Data | Must Not Send |
| --- | --- | --- |
| Customer viewing update | `orderRef`, status, details of own order | Other customers' records |
| Assigned courier | `shipmentRef`, sufficient drop-off point, contact relay | All tenant contacts |
| Support handling case | `caseRef`, status, masked contact if needed | Full customer CSV |
| Finance reconciling | `orderRef`, amounts, and approved fields | Delivery notes and ID photos |
| Analytics receiving report | Regional/time aggregates | Raw emails/phones/addresses |
| Case reviewer | Exact evidence or redacted copy | Entire bucket contents |
| Email notification provider | Recipient and minimal body to deliver | Entire `OrderEntity` |
| Unapproved outsider | Send no sensitive data | Even masked values revealing record existence |

**Emails targeting recipients with differing permissions** should split into **separate messages or access portals**, rather than sending raw attachments to everyone "so each person reads their part."

### 15.1. Choosing OMIT/STATUS/RELAY/MASK/RAW

- **OMIT:** drop the field.
- **STATUS_ONLY:** send approved business status.
- **RELAY_REF:** enable communication without revealing raw contact info.
- **MASKED:** partial representation for verification; still potentially personal data.
- **RAW:** requires specific authorization and purpose.
- **AGGREGATE:** summary figures; still requires small-group and linkage checks.

## 16. Analyzing DLP across both content and context

Regexes for phone numbers alone are insufficient. Combine:

| Signal | Strength | Limitation |
| --- | --- | --- |
| Catalog data label | Rapid classification mapping | Labels can be missing/wrong |
| Exact Data Match | Matches registered sources | Indexes/mappings need protection |
| Document fingerprint | Detects sensitive document copies | Heavy edits reduce matches |
| Regex + validation | Spots formatted numbers/accounts | False positives, lacks context |
| OCR/attachment parsing | Finds data in images, PDFs | False negatives, hard formats |
| Recipient/domain trust | Separates external vs. approved | Domain alone does not prove individual rights |
| Actor assignment/purpose | Confirms active task validity | Requires trusted auth sources |
| Row/tenant lineage | Blocks cross-customer records | Bad mapping causes severe leaks |
| Volume/projection | Spots unneeded bulk exports | Single record can still be critical |
| File link permissions | Catches public shares | Signed links carry separate limits |
| Behavioral context | Unusual sending spikes | Does not prove malicious intent |

### 16.1. Confidence and severity are two separate axes

A scanner matching a demo file pattern precisely has **high confidence** yet low severity. Conversely, an unscannable `Restricted` file heading externally carries **high severity** despite uncertain content. Never set `"low confidence → auto-ALLOW"`.

### 16.2. Unknown/Unscannable is not Negative

If files are encrypted or scanners time out, log `UNSCANNABLE/ERROR/UNKNOWN`. Policies must specify fail behavior per label/channel rather than turning scanner errors into proof of safety.

## 17. Decision matrix: allow, warn, approve, or block

Reference rubric:

| Scenario | Suggested Decision | Rationale |
| --- | --- | --- |
| Minimal status to exact customer/order | `ALLOW` | Scope and purpose valid |
| External recipient yet approved partner, right file | `ALLOW` or `REVIEW` by label | Valid authorization; never ban all external mail |
| New recipient, low-risk Internal body | `WARN` + context confirmation | Prevents autocomplete errors |
| Confidential file to unresolved distribution list | `REVIEW`/`QUARANTINE` | Individual recipients unverified |
| Restricted doc to unauthorized person | `BLOCK` | Never send raw out of authz |
| Export exceeds assigned records | `BLOCK` or `REQUIRE_APPROVAL` | Need-to-know and bulk scope |
| Scanner cannot read sensitive file | `QUARANTINE`/`REVIEW` | Never assume `NEGATIVE` |
| Reply-all adds out-of-case person | `BLOCK`/`REQUIRE_RECIPIENT_REMOVAL` | Scope expansion |
| "Anyone with link" URL holding contacts | `BLOCK` or adjust permissions per policy | Public egress |
| Approved emergency task with verified recipient | Scope-limited exception | Avoids blocking critical duties |

**Organizational policy sets exact actions**; the table above is neither statutory law nor guaranteed suitable for every organization.

### 17.1. Warning fatigue

Prompts firing on every email get ignored out of habit. Prioritize **actionable decision points**: identify the specific recipient/data/risk, let users fix it easily, use plain language, and monitor justified overrides.

### 17.2. Do not use "I accept the risk" as authorization

A user typing a rationale cannot grant permission to send raw documents to unauthorized recipients. Sensitive exceptions require **authorized approval, bound scope/recipient/version, and expiry**—not a generic bypass button.

## 18. Email security: TLS, SPF/DKIM/DMARC, S/MIME, and OpenPGP

These mechanisms address **different risk classes**.

| Mechanism | Helps With | Does Not Solve |
| --- | --- | --- |
| **Server-to-server TLS/STARTTLS** | Protects transit hops when properly negotiated/verified | Right recipient or plaintext protection at endpoints |
| **MTA-STS/DANE (where properly deployed)** | Strengthens SMTP connection auth/encryption policy | Per-record recipient authorization |
| **SPF** | Publishes authorized sending hosts for a domain | Internal senders emailing wrong recipients |
| **DKIM** | Signs message components for recipient verification | Content confidentiality or purpose verification |
| **DMARC** | Domain authentication alignment policy/reporting | All spoofing or autocomplete errors |
| **S/MIME** | End-to-end encryption/signing under managed certificates/keys | Picking the right certificate/recipient |
| **OpenPGP email** | Encryption/signing via corresponding key/trust model | Verifying right recipient or key ownership automatically |
| **Attachment password/encryption** | Protects without valid key/password | Wrong recipient holding password still reads; metadata leaks |

### 18.1. Encryption does not fix wrong recipients

A file encrypted with a **wrong recipient's public key** can still be decrypted by that wrong recipient. TLS likewise delivers messages more safely to the destination server—**the wrong destination remains the wrong destination**.

### 18.2. Recipient keys/certificates

When deploying S/MIME/OpenPGP, verify **keys/certificates bind the exact identity and policy**. Wrong certificate mapping or swapped public keys send mail to the wrong party or make it unreadable. End-to-end encryption also limits gateway scanning; enforce DLP **before encryption** inside a trusted boundary or use approved workflows.

### 18.3. SPF/DKIM/DMARC are not egress DLP policies

Message authentication protocols reduce domain spoofing, yet **never check whether a user may email medical records to customer X**. Separate recipient/purpose authorization is required.

## 19. Undo send, recall, and limits once sent

Many clients feature **Undo Send**. Typically this simply **delays actual dispatch** briefly so users can cancel; once the provider/SMTP dispatches it, cancellation depends on external systems.

**Message recall** may work conditionally inside identical mail ecosystems, yet **cannot guarantee** deletion across all mailboxes, forwarding destinations, archives, devices, or external clients.

### 19.1. Things you must NEVER promise

- "Clicking recall means the recipient hasn't read it."
- "Deleting from Sent Items erases it at the recipient."
- "Bounced email means zero copies exist anywhere."
- "Provider accepted means all recipients read it."
- "Signed URL expired means downloaded files self-deleted."
- "Password-protected email stops the wrong recipient from viewing."

Reflect **verifiable technical states**, never equating an action request with its outcome.

## 20. Async queues, batch emails, and Time-of-check/Time-of-use

Systems may check email at T1 yet dispatch at T3:

~~~text
T1: User composes email to approved partner
T2: User leaves case, partner is revoked, or file updates
T3: Worker fetches latest attachment and sends
T4: Provider accepted
~~~

Relying solely on T1's `ALLOW` lets stale or out-of-scope content leave at T3.

### 20.1. Binding decisions to immutable artifacts

A **send intent** should capture:

- Trusted sender/workload identity.
- Tenant, purpose, action, business case.
- Canonical recipient identity set (To/Cc/Bcc) from trusted sources.
- Attachment refs with **version/digest**, policy-bound links.
- Body/MIME digest or immutable snapshot.
- Classification/category, approved projection.
- Policy decision version, approval reference, and validity.
- Separate submission/delivery statuses.
- Idempotency key and lifecycle.

### 20.2. Revalidating prior to dispatch

Before sending, workers verify **actor/recipient rights still hold, artifacts are unchanged, and approvals match current scope and policy**. For sensitive messages, if verification fails, never fail-open raw payloads.

### 20.3. Exactly-once email delivery is never automatic

Timeout retries can duplicate emails. Idempotency/outboxes curb source-side duplicates, yet if the provider accepted a message before an ACK dropped, status stays uncertain. Use provider message refs, reconciliation, and retry policies—**never claim unconditional end-to-end exactly-once delivery**.

## 21. State machine for email sending and DLP review

~~~text
DRAFT
  -> PRE_SEND_VALIDATION
  -> POLICY_EVALUATED
       -> BLOCKED
       -> NEEDS_RECIPIENT_CORRECTION
       -> QUARANTINED_FOR_REVIEW
       -> APPROVED_FOR_SUBMISSION
             -> QUEUED
             -> REVALIDATING
             -> SUBMITTING
             -> PROVIDER_ACCEPTED / SUBMISSION_REJECTED / UNKNOWN
             -> DELIVERY_CONFIRMED / BOUNCED / UNKNOWN
             -> CASE_CLOSED (when appropriately concluded)

Post-send detection:
PROVIDER_ACCEPTED or DELIVERY_CONFIRMED
  -> SUSPECTED_MISDELIVERY
  -> EXPOSURE_ASSESSMENT
  -> CONTAINMENT_ACTIONS
  -> RECIPIENT_RECONCILIATION
  -> VERIFIED_REMEDIATION / PARTIALLY_REMEDIATED / UNRESOLVED
~~~

### 21.1. Distinguishing verified states

- **BLOCKED_VERIFIED:** PEP confirmed non-dispatch along controlled path.
- **PROVIDER_ACCEPTED:** provider queued the send request; not delivered/read.
- **DELIVERY_CONFIRMED:** within limits of trustworthy delivery signals.
- **READ/OPEN:** even with valid telemetry, never proves human comprehension.
- **RECIPIENT_DELETION_CONFIRMED:** bounded to obtained evidence/scope; misses forwards.
- **UNKNOWN:** missing signals; never default to success.

## 22. Java/Spring Boot: placing policy at the server boundary

The Java snippet illustrates a **pre-send decision flow**, not a standalone compilable app. Identity, resolver, detector, queue, and policy services represent interfaces requiring secure implementation.

~~~java
public record EmailSendCommand(
    String caseRef,
    String purposeRef,
    java.util.List<String> recipientRefs,
    String bodyDraftRef,
    java.util.List<String> attachmentVersionRefs
) {}

public record SendDecision(
    String policyRef,
    String version,
    String action,
    String reasonCode
) {}

public interface EmailPolicyGateway {
    SendDecision evaluate(
        AuthenticatedActor actor,
        TrustedEmailEnvelope envelope);
}

public final class SensitiveEmailSendService {
    private final RecipientDirectory recipients;
    private final BusinessCaseRepository cases;
    private final ImmutableDraftStore drafts;
    private final EmailPolicyGateway policy;
    private final AuthorizedEmailOutbox outbox;

    public SensitiveEmailSendService(
            RecipientDirectory recipients,
            BusinessCaseRepository cases,
            ImmutableDraftStore drafts,
            EmailPolicyGateway policy,
            AuthorizedEmailOutbox outbox) {
        this.recipients = recipients;
        this.cases = cases;
        this.drafts = drafts;
        this.policy = policy;
        this.outbox = outbox;
    }

    public String requestSend(
            AuthenticatedActor actor, EmailSendCommand cmd) {
        // Actor and tenant are server-authenticated, never trusted from request.
        var businessCase = cases.requireActorCanSend(
            actor, cmd.caseRef(), cmd.purposeRef());

        // Resolve every recipient via trusted directory;
        // verify To/Cc/Bcc/group membership against contract.
        var audience = recipients.resolveAndAuthorize(
            actor, businessCase, cmd.recipientRefs());

        // Build immutable snapshot: body, attachment versions, and digests.
        var envelope = drafts.createTrustedSendSnapshot(
            actor, businessCase, audience,
            cmd.bodyDraftRef(), cmd.attachmentVersionRefs());

        // Policy inspects classification, purpose,
        // recipients, content, and egress capabilities.
        var decision = policy.evaluate(actor, envelope);

        if (!"ALLOW".equals(decision.action())) {
            // Review/block must route through dedicated workflow.
            throw new AccessDeniedException("Send requires review");
        }

        // Versioned outbox; worker must revalidate on dispatch.
        return outbox.enqueueVersionedSendIntent(envelope, decision);
    }
}
~~~

### 22.1. Required production additions

- Per-case/record/field and per-recipient authorization checks.
- Safe MIME parsers, size limits, attachment OCR/scanning.
- Idempotency, transactional outboxes, replay/retry, race handling.
- Recipient expansion/identity resolution and versioning.
- User-facing approval/warn/quarantine workflows.
- Mail provider credentials, TLS/policies, and submission tracking.
- Never log raw attachments, secret-bearing headers, or tokens.
- Revalidate at worker send time, not only API intake.
- Test client bypasses, queues, file mutations, and provider failures.

### 22.2. Frontend warnings never replace server enforcement

Users can call APIs directly or bypass UIs via automated jobs. **Security-critical decisions** belong in authoritative backends/PEPs, not browser JavaScript.

## 23. Policy-as-code: blocking misdelivery by recipient and data

The YAML template is **educational pseudo-policy**, not vendor-specific configuration:

~~~yaml
policy_id: prevent_email_misdelivery
version: 4
taxonomy_ref: approved_classification_v2

defaults:
  unknown_sender_or_tenant: deny
  unknown_recipient_identity: review
  unknown_label: restrict_sensitive_egress
  missing_purpose: deny_raw_personal_data
  unscannable_restricted_attachment: quarantine
  unverified_group_expansion: review
  unapproved_external_recipient: deny_sensitive_payload
  raw_payload_in_alert_or_audit: forbidden

rules:
  - id: R_RECIPIENT_SCOPE
    require:
      - sender_can_act_on_case
      - every_recipient_authorized_for_scope
      - all_to_cc_bcc_reviewed
      - recipient_resolution_current
      - no_unapproved_forward_target_when_known
    otherwise: REQUIRE_CORRECTION_OR_APPROVAL

  - id: R_SENSITIVE_ATTACHMENT
    when:
      label_any: [Confidential, Restricted]
      channel: outbound_email
    require:
      - immutable_attachment_version_verified
      - all_recipients_allowed_for_attachment
      - scan_result_acceptable
      - approved_business_purpose
    otherwise: BLOCK_OR_QUARANTINE

  - id: R_BULK_EXPORT
    when:
      attachment_category_any:
        - personal.contact
        - personal.delivery_note
      row_scope_exceeds_assignment: true
    decision: BLOCK

  - id: R_CONTACT_MINIMIZATION
    when:
      recipient_purpose: active_delivery
    allowed_fields:
      - shipmentRef
      - deliveryStatus
      - scopedContactRelayRef
    prefer: RECIPIENT_SPECIFIC_PROJECTION

  - id: R_APPROVED_EXCEPTION
    require:
      - authorized_approval_ref
      - approved_recipient_set
      - exact_data_scope_and_artifact_digest
      - validity_and_review
    decision: ALLOW_WITH_SCOPED_EVIDENCE

enforcement:
  reauthorize_at_queue_dispatch: true
  compare_snapshot_and_attachment_digests: true
  do_not_treat_provider_ack_as_read_receipt: true
  require_pep_outcome_for_verified_block: true
  restrict_raw_evidence_access: true
  audit_metadata_only: true
~~~

### 23.1. Scope of exceptions

An exception approved for **case A + recipient R + attachment version V** must not let the same user send **case B + a new file**. Bind decisions to **recipient set, asset version, purpose, expiry, and approver**.

## 24. Pre-send checker pseudocode

~~~text
function evaluateOutboundEmail(senderSession, draftRef):
    sender = authenticateTrustedSender(senderSession)
    draft = loadVersionedDraft(draftRef, sender.tenant)
    recipients = resolveActualRecipients(
        draft.to, draft.cc, draft.bcc, draft.groupRefs
    )

    if recipients unresolved:
        return REVIEW_UNVERIFIED_RECIPIENTS

    case = loadTrustedBusinessContext(draft.caseRef)
    if not authorizeSenderForCaseAndAction(sender, case, SEND_EMAIL):
        return BLOCK_UNAUTHORIZED_SENDER

    content = parseSafeMimeAndAttachments(draft)
    if content.scanStatus == UNSCANNABLE:
        return evaluateUnscannablePolicy(content, case)

    requiredScope = deriveMinimumDataForPurpose(case, recipients)
    if content.hasFieldsOutside(requiredScope):
        return REQUIRE_PROJECTION_OR_BLOCK

    for recipient in recipients:
        if not authorizedRecipientForAssetPurposeFields(
            recipient, case, content.fields, sender.tenant
        ):
            return BLOCK_OR_REVIEW_RECIPIENT

    findings = detectSensitiveData(content, case.classification)
    decision = evaluatePolicy(
        sender, recipients, content, findings, case.purpose
    )

    if decision requiresApproval:
        storeScopedReviewWithoutRawInAlert(decision)
        return QUARANTINED

    if decision denies:
        emitMinimalDlpAlert(decision, PEP_BLOCK_VERIFIED_IF_CONFIRMED)
        return BLOCKED

    snapshot = freezeMessageRecipientsAndArtifactVersions(draft)
    enqueueWithPolicyVersionAndIdempotency(snapshot, decision)
    return QUEUED_FOR_REVALIDATION

# Worker: revalidate scope, recipient set, artifact digest, and
# policy prior to submit; never equate QUEUED with DELIVERED.
~~~

### 24.1. Never convert "review" into ALLOW on timeout

If the engine cannot reach the directory/label registry, apply pre-approved safe defaults (quarantine/deny/retry) for sensitive data. Maintain **authorized essential-task paths** rather than causing unbounded outages without owners.

## 25. DLP alerts and evidence for detected misdelivery

Alerts must support triage without creating extra copies of personal-data emails.

~~~json
{
  "alertRef": "EMAIL-DLP-DEMO-014",
  "eventRef": "SEND-ATTEMPT-DEMO-031",
  "senderRef": "USER-DEMO-019",
  "tenantRef": "TENANT-DEMO-1",
  "caseRef": "CASE-DEMO-041",
  "recipientCount": 3,
  "destinationClass": "EXTERNAL_UNAPPROVED",
  "assetRefs": ["EXPORT-DEMO-022"],
  "dataCategories": ["personal.contact", "delivery.note"],
  "policyRef": "prevent_email_misdelivery-v4",
  "ruleRefs": ["R_RECIPIENT_SCOPE", "R_SENSITIVE_ATTACHMENT"],
  "requestedAction": "BLOCK",
  "enforcementOutcome": "BLOCKED_VERIFIED",
  "confidenceBand": "HIGH",
  "severity": "HIGH",
  "evidenceRef": "EVIDENCE-DEMO-015",
  "status": "OPEN_FOR_TRIAGE"
}
~~~

**IDs and counts are illustrative.** Even `recipientRef`, `caseRef`, and counts can link individuals; enforce permissions, retention, and auditing. Never dump full To/Cc/Bcc lists, bodies, tokens, or raw attachments into general SIEM logs by default.

### 25.1. Evidence and provenance

Evidence records can reference **frozen MIME digests, attachment object versions, recipient-set hashes/refs, policy versions, PEP responses, and provider message refs**. If raw MIME preservation is genuinely needed for investigation, store in a **vault with dedicated permissions, purpose, chain-of-custody, and retention**—never forward raw files in tickets.

### 25.2. A DLP alert does not prove data loss

When blocked pre-send, no data left via that channel. When provider ACK succeeds yet remote delivery is unknown, exposure assessment must still verify. Never blame users from a single rule match alone.

## 26. Triage and decisions for misdelivery alerts

Workflow:

~~~mermaid
flowchart TD
    A[Email send observation / DLP alert] --> B[Check source, policy, timestamp]
    B --> C[Which scope do recipients and data belong to?]
    C --> D{Was email dispatched?}
    D -->|BLOCKED_VERIFIED| E[Assess workflow/rule issue]
    D -->|UNKNOWN| F[Reconcile gateway/provider/queue]
    D -->|ACCEPTED/DELIVERED| G[Exposure assessment + containment]
    F --> G
    E --> H{Authorized or false positive?}
    H -->|Yes| I[Close with rationale + improve UX/rule]
    H -->|No| J[Fix policy/permissions]
    G --> K[Reconcile recipients and copies, narrow evidence]
    K --> L[Escalate by impact and authority]
    J --> M[Verify remediation]
    L --> M
    M --> N[Close with verified outcome and scope]
    I --> N
~~~

### 26.1. Separate three conclusions

1. **Policy violation?** Did the email exceed recipient/purpose/field policies?
2. **Was data exposed?** Which egress path actually transmitted content?
3. **What can be remediated?** Which links can be blocked, tokens revoked, recipients contacted, copies deleted, and with what evidence?

The three answers can differ. A pre-send blocked misdelivery remains a workflow gap needing UX/process improvement, not proof recipients saw the content.

## 27. Responding after an email has been misdelivered

Practical playbook:

1. **Report immediately via internal procedures**—never forward the raw email to wide groups "to help check."
2. **Freeze scope metadata:** sender, known recipient set, timestamp, asset/file version, message/provider reference.
3. Determine **actual delivery status**: draft, queued, provider accepted, delivered, bounced, link accessed, unknown.
4. If still unsent, **cancel/quarantine in queue/gateway** under authority and verify outcome.
5. For org-managed links, **revoke grants/tighten ACLs/block new downloads** and check prior access; preserve required evidence.
6. If bearer tokens/secrets appeared, evaluate **revocation/rotation** at proper scope while keeping valid services running.
7. Assess sensitivity, subject count, data category, exposure, and recipient onward-sharing potential.
8. Contact recipients via **approved channels** when appropriate; request non-use, no forwarding, and responsible copy handling.
9. Never ask recipients to confirm by **sending back sensitive data** or screenshots containing raw PII.
10. Security/privacy/legal/data owners assess notification and retention duties **under actual applicable law/policy**, never assuming universal rules.
11. Track recipient `ACK`, `applied`, `verified`, and `unknown` separately.
12. Fix root cause: case mapping, autocomplete, attachment pickers, group policies, training, or connector coverage.
13. Audit **forwards, shared mailboxes, provider logs, export artifacts, downstream copies** within capability/authority.
14. Close cases with **explicit verification limits**, never claiming absolute recall without proof.

### 27.1. Never blindly delete mail/evidence logs

Upon suspecting an incident, purging every email immediately "so no data remains" destroys forensic evidence or breaches preservation holds. **Restrict permissions, keep what valid retention/holds require, and dispose of excess.**

### 27.2. When misdirected to a cooperative recipient

Asking recipients not to open, forward, or retain copies reduces exposure. However, **recipient confirmation does not prove zero copies remain**. Record verifiable scope—for instance, recipient stated they deleted from mailbox without verifying backups/forwards.

## 28. Responsibilities of senders and system teams

| Role | Responsibility |
| --- | --- |
| Sender | Verifies recipients and files, states purpose, reports errors promptly |
| Data owner | Approves shareable data scope, labels, and authorized recipients |
| IAM/Directory owner | Address books, group/alias lifecycles, memberships, and permissions |
| Mail platform owner | Client/gateway/queue policies, delivery logs, routing |
| DLP engineer | Detectors, content scanners, false-positive/negative tuning |
| App/API owner | Output projections, case/tenant authorization, attachment mapping |
| Security/SOC | Triage, authorized containment, correlation |
| Privacy/data protection | Assesses personal-info scope and policy-aligned response |
| Legal/compliance | Verifies specific obligations, preservation/notification if applicable |
| Partner owner | Coordinates with recipients/providers and onward sharing |
| SRE/operations | Monitoring, rollbacks, delivery/retries, and incident drills |

### 28.1. Avoid vague accountability

Never rely on telling users "be more careful" while ignoring **attachment-mapping bugs or missing authz in automated sending APIs**. Pair technical controls, UX, governance, and clear owners on every path.

## 29. False positives, exceptions, and UX improvements

Policies may false-alarm on synthetic files, newly approved domains, or redacted data. When handling:

- Verify label, source, purpose, recipient identity, and content classification.
- Distinguish **false match**, **approved exception**, and **valid alert indicating broken business flow**.
- Update rules with versioning and negative/positive regression tests.
- Never add permanent domain-wide allowlists just to "silence alerts."
- Exceptions require **sender/recipient/case/asset/action/field/time** scope, approvers, and termination conditions.
- Track overrides and feedback without inferring user intent from one click.
- When alerts fire repeatedly on legitimate work, build **recipient-specific reports** or secure portals instead of merely raising block thresholds.

### 29.1. Approvals can invalidate upon file edits

If a file changes post-approval, old approvals must not auto-permit sending. Bind approvals to **artifact digest/version and recipient set**.

### 29.2. New recipients are not always wrong

Newly approved partners may need legitimate mail. DLP should support **verification/approval workflows** instead of blanket-blocking all external mail—yet never treat `"previously emailed"` as sufficient to `ALLOW`.

## 30. Privacy-by-design for DLP/email systems themselves

Email protection systems handle sensitive data too:

- Raw MIME and quarantined attachments.
- Recipient addresses, contact graphs, and email history.
- AI/ML scan outputs, OCR text, and excerpts.
- DLP alerts/case notes and employee logs.
- Provider message IDs, delivery/engagement telemetry.
- Detected credentials or secrets.

### 30.1. Principles

1. **Minimize collection:** capture only metadata or inspectable content needed.
2. **Segregate evidence:** raw MIME/attachments sit in isolated vaults with ACLs/retention.
3. **Purpose limitation:** alert viewers do not automatically gain rights to read all emails.
4. **Data quality:** misattributed persons/tenants must be fixed, not merely hidden in UI.
5. **Audit appropriately:** viewing raw evidence requires rationale and minimal logging.
6. **Limit secondary use:** never train models or profile employees on email bodies without approved purpose.
7. **Retain/dispose:** alerts, evidence, queued messages, quarantine, logs, and backups maintain separate schedules.
8. **Explain warnings:** tell users what to fix without exposing third-party info.

## 31. Retention, backups, and email sending copies

| Copy | Governance Focus |
| --- | --- |
| Drafts and autosaves | Can retain sensitive data pre-send |
| Queues/outboxes | Raw MIME or refs, TTLs, and worker permissions |
| Quarantine | Evidence may retain raw attachments |
| Sent Items | Copies in sender mailboxes |
| Gateway/provider logs | May capture headers and payloads per config |
| Recipient mailboxes | Usually outside source's direct control |
| Local downloads/forwards | May exist unobservably |
| Search/indexes/previews | Derivatives of bodies/files |
| Backups/snapshots | Can restore stale data or ACLs |
| Incident cases/evidence vaults | Dedicated purpose and holds if approved |
| Staging/test | Never clone production emails to reproduce bugs |

### 31.1. Do not extend retention across everything just because an alert fired

A metadata-only DLP alert does not justify keeping full MIME long-term. When verified incidents/preservation holds apply, scope strictly to required records/evidence—never retain "every email of everyone involved indefinitely."

### 31.2. Restores require reconciliation

After restoring mailboxes/gateways/queues/attachment stores, reconcile **revocations, policy versions, deleted data, recipient scopes, and queued jobs** before enabling automated sending so canceled mail or expired data never re-dispatches.

## 32. End-to-end test suite

| Test Case | Expected Result |
| --- | --- |
| Minimal status to right customer/order | Scoped `ALLOW` |
| Autocomplete picks wrong namesake | Warn/deny per recipient authorization |
| External partner right domain, unauthorized user | Must not `ALLOW` by domain alone |
| Reply-all adds out-of-case user | Re-evaluate full recipient set and body |
| Bcc contains out-of-scope recipient | Inspect Bcc identically to other recipients |
| Mailing list adds new member | Re-resolve or review pre-dispatch |
| Alias points to wrong tenant | Block cross-tenant asset |
| Forward thread contains raw quoted text | DLP inspects full MIME/body |
| Template maps row B file to row A email | Blocked for record–recipient mismatch |
| CSV holds hidden sheets/extra fields | Format-aware scan/projection |
| PDF has black overlay over raw text layer | Not treated as fully redacted |
| Email embeds inline image with personal info | Detector/OCR or scoped review |
| Nested unreadable ZIP | `UNSCANNABLE`, not `NEGATIVE` |
| Encrypted attachment | Dedicated policy; never assumed safe |
| Public link to `Restricted` asset | Block or fix permissions per policy |
| Authenticated portal link to approved recipient | Rechecks on open |
| Unexpired signed URL post-revocation | Verify real storage/proxy enforcement |
| Unauthorized Bcc recipient | Blocked despite hidden thread visibility |
| Unusual `Reply-To` | Inspect reply path; warn clearly in UI |
| Client submits request bypassing warning | Backend still enforces policy |
| SMTP path bypassing main gateway | Spot blind spot or restrict credentials |
| Provider ACK lost then retry | Avoid blind duplicates; reconcile message refs |
| Job queued before actor revoked | Worker reauthorizes pre-send |
| Attachment mutated post-scan | Digest mismatch blocks new artifact |
| User injects fake grant/label in request | Distrust client metadata |
| Scanner timeout | Never auto-`ALLOW` sensitive data |
| Policy `BLOCK` yet gateway gives no ACK | Outcome `UNKNOWN`, investigate |
| Rule false-positives on synthetic fixture | Review and regress; never disable globally |
| One email to recipients with differing rights | Split/project or omit raw |
| File holds secret/API token | Block/review and handle credential under authority |
| Email sent and recall fails | After-send playbook; never promise recall |
| Staff opens evidence outside case | Vault denies raw |
| Email logs contain raw PII | Scanner/test catches; scrub emitter |
| Backup restore resurrects old job | Reconcile and refrain from re-sending |
| Test/CI data | Synthetic; never email real recipients |
| User needs urgent send | Scoped authorized exception |
| Alert accessibility | Clear and lets user swap recipients/attachments |

### 32.1. Given–When–Then

~~~text
Given:
  - email addressed to valid customer A
  - attachment holds invoice of tenant B
When:
  - system checks mail pre-dispatch
Then:
  - block for asset–recipient/case mismatch
  - never treat valid email syntax as permission
  - audit only metadata and safe references

Given:
  - two people share the same display name
  - one belongs to an unapproved partner domain
When:
  - user picks recipient via autocomplete
Then:
  - UI displays actual address and destination class
  - backend verifies recipient identity/purpose
  - if invalid, withhold sensitive documents

Given:
  - pre-send policy ALLOWs file version V2
  - worker fetches file version V3 post-queue
When:
  - worker prepares to send
Then:
  - digest/version mismatch triggers revalidation or block
  - never apply V2 approval to V3

Given:
  - gateway requestedAction=BLOCK
  - no PEP confirmation received
When:
  - dashboard aggregates events
Then:
  - outcome=UNKNOWN, never counted as verified blocked
  - investigate queue/provider/recipient evidence

Given:
  - email delivered to wrong recipient
When:
  - recall requested and file link revoked
Then:
  - block new access within managed scope
  - never claim inbox/downloaded copies vanished automatically
  - track recipient confirmation and residual risk
~~~

## 33. Observability metrics and quality control

| Metric | Question | Interpretation Limit |
| --- | --- | --- |
| Wrong-recipient attempts detected | How many cases spotted? | More alerts do not always mean more violations |
| Pre-send blocks verified | How many flows truly stopped at PEP? | Requires clear targets and outcomes |
| Unknown delivery/outcomes | How many cases lack evidence? | Never count as success |
| False positive rate | How many alerts were erroneous? | Depends on ground-truth sample |
| False negative coverage tests | Which channels/formats are missed? | Cannot measure FNs from alert queues alone |
| Recipient correction rate | Do warnings help fix addresses/files? | Does not prove all errors stopped |
| Override/approval scope | Are exceptions overly broad? | Requires owners and expirations |
| Time to contain after-send | How fast is post-send exposure reduced? | Containment differs from deletion |
| External group blind spots | Which aliases lack membership resolution? | Zero alerts does not mean safe |
| Sensitive file version mismatches | Are TOCTOU gaps occurring at send? | Enforce artifact pinning |
| Bulk exports post-revocation | Do jobs send after rights expire? | Check permission versioning |
| Raw payload in audit/SIEM | Are alerts duplicating sensitive data? | Scanners still carry FNs |
| Recipient acknowledgment status | Which recipients have not responded? | ACK does not prove all copies deleted |
| Restore replay incidents | Do backups resend old mail? | Requires drills and reconciliation |
| Legitimate workflow interruption | Do false blocks impede tasks? | Reduce warning fatigue, improve projections |

### 33.1. Measure by severity and channel

An email carrying a secret to a public mailbox demands higher priority than an Internal notice misdirected within the same group. Break metrics down by **data category, channel, actual outcome, purpose, and impact**. Never optimize solely for closing alerts fast.

## 34. Case study: misdirected partner delivery report

A commerce system includes:

~~~text
orders(
  order_ref, tenant_ref, customer_ref, status,
  delivery_address, recipient_phone,
  delivery_note, completed_at
)

support_cases(
  case_ref, tenant_ref, order_ref,
  assigned_support_ref, state
)

email_send_intents(
  intent_ref, sender_ref, case_ref,
  recipient_set_ref, body_version_ref,
  attachment_versions_ref, policy_version, state
)

export_artifacts(
  artifact_ref, tenant_ref, dataset_ref,
  data_classification, object_version_ref,
  content_digest, created_by
)

dlp_email_alerts(
  alert_ref, intent_ref, rule_refs, severity,
  requested_action, enforcement_outcome, status
)
~~~

### 34.1. Current state

1. Support staff is assigned `CASE-DEMO-041` in tenant A.
2. Needs to notify the approved carrier handling `SHIP-DEMO-018` about delivery status.
3. The address book holds two contacts with identical display names: one at `partner.example`, one at a similar external address.
4. Staff uses autocomplete and picks the wrong recipient.
5. Report export pulls from a shared table, carrying contact numbers/addresses and `deliveryNote` beyond the single shipment.
6. The "masked" PDF uses overlays only; the text layer retains raw data.
7. Cc includes a mailing list with unverified membership at send time.
8. An old email in the thread holds another attachment.
9. The worker queue waits; meanwhile the actor loses case assignment due to shift reassignment.
10. A signed URL was slated for generation post-approval.
11. The mail gateway occasionally times out without confirming blocks.
12. Provider logs, quarantine, backups, and SIEM hold metadata/attachment copies under legacy design.

### 34.2. Root-cause and control point analysis

| Point | Risk | Control |
| --- | --- | --- |
| Autocomplete | Selecting wrong identity | Show actual address, check recipient registry |
| Cc mailing list | Unknown membership | Review/resolve pre-dispatch, switch to secure portal |
| File export | Exceeds case/shipment scope | Build report with status/refs only |
| PDF overlay | Text layer stays raw | True redaction and binary verification |
| Thread history | Old file out of purpose | Forward summary instead of full thread |
| Actor permissions | Revoked while queued | Revalidate before sending |
| Signed URL | Downloadable post-revocation | Authenticated link, narrow ACLs and lifecycle |
| Gateway timeout | Block uncertain | Outcome `UNKNOWN`, reconcile with provider |
| Logs/SIEM | Holds unnecessary content copies | Metadata audits, evidence vaults |
| Backups | Restore replays jobs | Reconcile state and idempotency |

### 34.3. Improvement plan

1. Define partner emails to carry only `shipmentRef`, `status`, and approved references—no raw customer exports.
2. Add a recipient registry keyed by **identity + tenant + task/purpose**.
3. Separate To/Cc/Bcc and re-resolve mailing lists; move unresolvable external groups to secure portals.
4. Replace CSV attachments with backend-built **recipient-specific projections**.
5. When PDFs are required, produce **truly redacted artifacts**, verifying text layers, metadata, and object versions.
6. Pre-send DLP verifies **sender, recipient set, purpose, label, attachment digest, and links**.
7. Set policies to `BLOCK` or `REVIEW` for unauthorized recipients or unscannable artifacts.
8. Enqueue **immutable send intents**; workers revalidate assignment, recipients, and file versions pre-dispatch.
9. Mark `BLOCKED_VERIFIED` only on PEP confirmation; record `UNKNOWN` on timeout.
10. Keep gateway logs and SIEM free of full attachments; use `evidenceRef` for investigations.
11. If sent, run after-send playbooks, revoke controlled download paths, and reconcile recipients.
12. Test with synthetic data and `.example` domains; never send test mail to real identities.
13. Track false positives, legitimate workflows, and unknown outcomes; refine UI/authorization.
14. Enforce scoped retention/cleanup across outboxes, quarantine, logs, files, and backups.

### 34.4. Minimal output email example

An email for the assigned recipient can carry only:

~~~text
Subject: Delivery update for shipment SHIP-DEMO-018

Shipment status: In progress
Reference code: SHIP-DEMO-018

View authorized details on the partner portal:
https://portal.partner.example/shipments/SHIP-DEMO-018

Note: Illustrative URL, contains no live token. Portal must require
authentication, check scope and permissions at access time.
~~~

Omit raw phones, addresses of other orders, full customer profiles, or unnecessary attachments. Links must use **permissioned access**, never assuming long URLs are safe.

### 34.5. Verification scenarios

- Valid recipient domain yet wrong person/case still denied raw exports.
- Unverified mailing list routed to review instead of default `ALLOW`.
- Narrow status report sends cleanly without false alerts.
- Unredacted PDF overlay caught before dispatch.
- Worker halts send when actor lost rights or file digest changed.
- Gateway timeout not counted as verified block.
- Delivered email never marked recalled solely from clicking recall.
- Recipient who downloaded via link pre-revocation still tracked for copy reconciliation.
- Logs/quarantine/SIEM spawn zero out-of-scope raw copies.
- Queue restores do not re-send canceled/already-sent emails.

### 34.6. Learner exercises

1. Design policies for **an internal recipient, an approved partner, and an unverified outsider**.
2. Define minimal fields a shipping recipient needs.
3. Decide whether an **unexpandable mailing list** gets `BLOCK` or `REVIEW`; justify.
4. Propose how to bind approvals to attachment versions and recipient sets.
5. Describe a test proving a PDF was truly redacted.
6. Draft a timeline for a gateway `BLOCK` timeout with ambiguous provider ACK.
7. Distinguish `queue canceled`, `provider accepted`, `delivered`, `link accessed`, and `recipient deleted`.
8. Identify minimum evidence to retain when investigating a misdelivery.
9. Point out limits of S/MIME/TLS when the wrong public key or email is chosen.
10. Propose reducing warnings by replacing raw attachments with a secure portal.

## 35. Pre-deployment review checklist

- **Inventory:** files, fields, email history, derived copies, and owners identified.
- **Purpose:** emails serve clear purposes; raw excess omitted.
- **Recipients:** To/Cc/Bcc/Reply-To assessed; identity never judged by display name alone.
- **Directory:** aliases/groups/memberships pulled from trusted sources with proper freshness.
- **Authorization:** every recipient cleared for exact case/tenant/field/action.
- **Attachments:** exact version/digest, scannable, free of hidden raw data.
- **Links:** never public by default; downloads reauthorized with defined lifecycles.
- **Body:** HTML/plaintext/MIME quoted history, subjects, and inline images checked.
- **Classification:** labels/categories/unknowns/conflicts handled accurately.
- **DLP detectors:** regex/EDM/OCR/fingerprints tested with false-negative reviews.
- **Policies:** `ALLOW`/`WARN`/`REVIEW`/`QUARANTINE`/`BLOCK` have clear conditions.
- **PEPs:** real enforcement at pre-send/backend/gateway, not UI alone.
- **Timeouts:** `UNKNOWN` separated from `BLOCKED_VERIFIED`; no unapproved fail-open on sensitive data.
- **Queues:** revalidation on role/recipient/file changes; idempotency enforced.
- **Email crypto:** TLS/S-MIME/PGP never mistaken for recipient authorization.
- **Undo/recall:** UX never promises absolute recall post-delivery.
- **Alerts:** minimal metadata; raw files kept out of SIEM/ChatOps.
- **Evidence:** isolated vault, access controls, rationales, and separate retention.
- **Incidents:** after-send playbook and owner escalations ready.
- **Recipients:** external copies/ACK/VERIFIED states tracked honestly.
- **Logs:** omit plaintext bodies, secrets, sensitive headers.
- **Retention:** outboxes, drafts, quarantine, logs, evidence, and backups have disposition rules.
- **Tests:** synthetic fixtures, recipient variants, async races, PDF hidden layers.
- **Metrics:** detection quality, unknown outcomes, verified blocks, legitimate impact.
- **Accessibility:** warnings clear; users can adjust recipients/attachments easily.
- **Ownership:** explicit owners for policies, directories, mail gateways, apps, partners, incidents.

## 36. Summary

**Preventing email misdelivery** is a problem of **authorization and data minimization prior to transmission**, uniting UX design, identity, directories, DLP, attachment/link governance, mail gateways, and incident response. An email sent to the "right address" still fails policy if **content, Cc/Bcc recipients, purpose, permissions, file version, or timing** are wrong.

The operational chain is: **inventory and classify → determine minimal data → verify To/Cc/Bcc/group/recipient identities → verify purpose/tenant/record/fields → scan body/MIME/attachments/links → enforce ALLOW/WARN/REVIEW/BLOCK at PEPs → pin file/recipient versions → revalidate pre-dispatch → log true outcomes → triage post-event and reconcile copies → retention/auditing/testing**.

A design succeeds when **misdelivery paths are stopped where controls exist**, recipients receive only genuinely needed authorized data, alerts avoid spawning new sensitive copies, and the system **never exaggerates its power to recall delivered emails, downloaded files, or forwarded data**.
