# Preventing Unintended Capture of Sensitive Data

In the **Data Collection** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, a key principle of **Privacy by Design** is that systems must clearly define **which data is needed for an assessed purpose** and prevent unnecessary data—especially sensitive data—from entering unintended processing flows.

Many organizations focus on registration forms while overlooking other collection paths. A learner enters health info into a "Notes" box, attaches an image containing private info, clicks a link carrying an identifier in the URL, or asks an AI chatbot a question. Even though the original design only intended to collect "support content," data can automatically be copied into **event analytics, session replay, API logs, error monitoring tools, search indexes, queues, backups, or vendor systems**.

The problem is not limited to data **voluntarily typed by users**. A system may collect extra information the user did not actively choose to send: image metadata, device autofill fields, browser parameters, error payloads, location, behaviorally inferred data, tracking tags, and attached records of other people. "Accidentally receiving" it does not automatically make that data necessary, eligible for long retention, or freely usable for other purposes.

**This lesson guides prevention at the source, layered controls, testing unintended paths, and detecting and handling data that has already entered the system**, linking to purpose limitation, minimization, transparent notice, data subject rights, retention/deletion, sharing governance, and privacy impact assessments.

> **Core Principle:** Never ask "How do we protect all the data we accidentally collected?" before asking "How do we stop that data from **entering the system in the first place**?". Once unnecessary data has been received, determine actual scope, restrict processing, and manage lifecycle under applicable policy/law, rather than quietly keeping it "just in case."

**Legal Note:** The definition and categories of "sensitive data," processing conditions, notification duties, timelines, rights, and PIA/DPIA vary under applicable law. This lesson does not provide a single unified statutory list for all countries. Field examples are **inputs for assessment**, not automatic classifications of every field into the same category in every context.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain "**unintended capture of sensitive data**" and distinguish it from designed, purposeful, and assessed collection.
2. Identify sensitive or high-risk data across **forms, free text, files, images, URLs, events, SDKs, logs, telemetry, AI, and inferred data**.
3. Describe why information users type themselves or send to an endpoint **does not automatically permit the organization to reuse it for all purposes**.
4. Apply **data minimization, purpose limitation, and privacy by default** to curb collection at the source.
5. Design **schema allowlists, input content controls, redaction, masking, access control, and data contracts** at appropriate protection levels.
6. Distinguish **filtering before receipt**, **filtering before storage**, **filtering before forwarding**, and **remediating already-stored data**, along with each layer's limits.
7. Build engineering requirements for logs/tracing, analytics, session replay, uploads, chatbots/AI, and data recipients.
8. Write **acceptance criteria** and test error cases, retries, crashes, synthetic data, and vendor configurations.
9. Design workflows to **detect, contain, classify, erase/restrict, assess impact, and prevent recurrence** when unintended data has been recorded.
10. Record owners, decision records, and evidence sufficient to reconcile actual systems with privacy notices and applicable obligations.

## 2. What Does "Unintended" Mean?

In privacy governance, data can be called **unintendedly captured** when it appears in a processing activity where the organization **has no defined need or did not intend, approve, or configure the system to process it for the purpose under review**.

Some scenarios:

- A signup form needs only email, yet analytics logs **search box input** where users typed health conditions.
- A support app accepts certificate photos, keeping **EXIF** location or capture time when those fields are unneeded.
- Backend returns HTTP 400 and **logs the full request body**, containing free-text answers about private life.
- A session replay tool captures interactions on a support page, including **unmasked values of sensitive fields**.
- A bot receives user-supplied text and forwards full transcripts to multiple observability systems even though support doesn't need them.
- A report needs only per-course statistics, yet the pipeline uses **stable IDs linking learners across services**.
- Staff debug with production data and inadvertently put **real records into CI artifacts**.

An activity can constitute **unintended data collection even without an attacker**. Misconfigurations, side paths, and convenience features are common risk sources.

### 2.1. Four Easily Confused Situations

| Situation | Characteristics | Review Direction |
| --- | --- | --- |
| **Intentional, on-purpose collection** | Has evaluated need, conditions, limits, and controls. | Enforce strict scope and keep testing. |
| **Unintended collection from design/config** | System auto-adds fields, SDKs, or logs. | Block at source, handle received data, fix pipeline. |
| **User provides unrequested info** | Free text or files contain more than purpose requires. | Limit purpose, restrict storage/access, consider safe triage. |
| **Intentional extra collection awaiting approval** | Team proposes enabling tracking "for later research." | Halt new processing, clarify purpose, and assess conditions before launch. |

**Never use the label "accidental" to disclaim responsibility.** Upon noticing an improper flow, verify affected data, systems, and recipients, then remediate per policy and actual obligations.

### 2.2. Observation Scope Is Broader Than the Primary Database

In this lesson, "capture" includes many actions: **collecting, transmitting, receiving, storing, copying, indexing, displaying, analyzing, or generating inferred data**. An INSERT into the users table is not the only data processing act.

## 3. What Counts as Sensitive Data?

There is no single shared list across all legal frameworks. Depending on applicable law, categories such as **health, biometrics, intimate private life, children's data, financial info, opinions, or specially protected categories** may trigger special processing conditions. Inspect exact definitions, purposes, contexts, and subjects.

In design reviews, look at both **legal classification and real-world harm risk**.

### 3.1. Screening Table of Data Groups

| Data or Signal | Unexpected Entry Path | Questions to Review |
| --- | --- | --- |
| Health or special accommodation info | Advisor notes, free-text essays, support transcripts. | Truly needed in current feature? Who is permitted to see it? |
| Children's information | Homework, class photos, parent emails, school rosters. | Are there special processing/representative conditions? |
| Official identity info | ID photos, PDF attachments, support text. | Can verification use a lower-data method? |
| Financial data | Tuition forms, invoices, ticket contents. | Need full card details or just payment status? |
| Precise location | Photo EXIF, device APIs, IP logs, SDKs. | Is exact location needed for the purpose? |
| Biometrics/identifying traits | Face photos, voice, embeddings. | Does it create/process identifying traits and trigger extra conditions? |
| Private content in free text | Chat, search, assignment answers. | Can fields or content be constrained and warned beforehand? |
| Auth secrets | Passwords, OTP codes, session tokens, API keys. | Also a critical security issue; prevent storage and propagation. |
| Sensitive inferred profiles | Models predicting circumstances or personal traits. | Are basis, purpose, and usage limits appropriate? |
| Third-party data | Group photos, parent docs, class lists. | Does sender have authority to provide? Can excess parts be excluded? |

**Never collapse all examples above into one single legal category.** Information outside a statutory sensitive category may still warrant strict protection due to exposure, linkage, or misuse consequences.

### 3.2. Sensitivity Depends on Context

A course code may be ordinary data in a massive catalog, yet when a course has few participants and its title reveals a specific personal need, it creates inference risk. A timestamp combined with a public schedule can identify someone. An unnamed vector can still link back to a person.

Thus labeling a column "non-sensitive" solely from its **column name** is inadequate.

## 4. Where Does Unintended Data Commonly Enter?

### 4.1. Classification by Point of Origin

- **Direct collection:** forms, search boxes, chat, support, file uploads.
- **Automatic collection:** browsers, SDKs, cookies, session replay, crash reporters, network logs.
- **Indirect collection:** partners, schools, identity providers, CSV imports.
- **Generated data:** computed outputs, behavioral segments, AI predictions, embeddings.
- **Operational data:** logs, traces, identified metrics, error queues, debug snapshots.
- **Secondary data:** data marts, exports, caches, staging, backups, search results.

### 4.2. Unintended Capture Path Matrix

| Point | Data Likely to Leak | Why Teams Miss It | Controls to Examine |
| --- | --- | --- | --- |
| Forms with free-text fields | Health, personal situation, others' info. | Only form column schemas get reviewed. | Guiding UX, content limits, storage and access controls. |
| Uploads | EXIF, file author, hidden text, extra docs. | Teams check only filename and format. | Metadata handling, trim excess, permissions, lifecycle. |
| URL/query string | Email, access code, private search terms. | URLs get logged or sent to external tools by default. | Keep secrets out of URLs; minimize URL telemetry. |
| Analytics SDK | Text fields, device IDs, auto-captured events. | SDK auto-track and default configs. | Disable unneeded auto-capture; allowlist events. |
| Session replay | Form/chat contents, images, rendered DOM info. | Replay looks like UI video. | Disable on sensitive pages; mask and test in practice. |
| Crash reporting | Stack context, requests, local state. | Treated solely as bug fixing. | Scrub before sending, field-level policy, appropriate sampling. |
| Backend logging | Body, headers, session, tokens. | Logger serializes full objects. | Structured allowlists, redaction, and access control. |
| Queue/dead-letter | Full error payloads. | Treated as temporary tech storage. | Limit payloads, TTL, permissions, and remediation. |
| AI/LLM | Prompts, transcripts, inferred results. | "Only sent to generate an answer." | Minimize inputs, limit outputs, govern vendors and retention. |
| BI/export | Extra fields, small groups. | `SELECT *` queries or default exports. | Approved views, inspect columns and recipients. |
| CI/staging | Production data, screenshots, logs. | Used for testing and debugging. | Synthetic data, permissions, expiry, artifact hygiene. |

### 4.3. Do Not Stop at the First Collection Point

If an unneeded photo was uploaded, the question is not just "which bucket holds it?". Ask whether the photo, filename, metadata, and thumbnail reached **antivirus scanners, object stores, CDNs, search indexes, vision APIs, logs, backups, and support tools**.

## 5. Define Purpose Before Allowing Capture

A field or event should exist for a **specific, assessed purpose**, not because a library happens to support collecting it.

For example, a **view course progress** feature might need:

- Internal learner ID within appropriate scope.
- Course ID, lesson ID.
- Completion status.
- Timestamp at required precision if needed for reconciliation.

This feature normally **does not justify needing** exact GPS coordinates, every keystroke, health data, or ID photos.

### 5.1. Field-Level Question Set

1. Which business outcome genuinely needs this field?
2. Is there a non-personal-data alternative?
3. Can precision, recording frequency, or retention duration be reduced?
4. Which source is trustworthy; might third parties appear?
5. Could sensitive data sit inside values, filenames, or metadata?
6. Which systems/recipients will the field reach?
7. Have processing conditions/basis and user notices been assessed?
8. When users request rectification/deletion or withdraw choices, can the system handle it?
9. If fields change or an SDK auto-collects more, who detects it?
10. Where are the decision record and test evidence?

### 5.2. "Debugging" Is Not an Unlimited Purpose

In some cases, technical logs are needed to operate or secure systems. However, logging raw request bodies indefinitely "to make future debugging easier" requires serious scrutiny. Replace with **error codes, scoped correlation IDs, timestamps, endpoint names, and minimized statuses**, paired with approved escalation mechanisms when truly necessary.

## 6. Minimization Must Be Designed Across Multiple Dimensions

A system can collect few fields yet still over-collect if it records them **too often, too granularly, for too many people, or for too long**.

| Dimension | Question | Minimization Example |
| --- | --- | --- |
| **Data type** | Is this field needed? | Drop GPS when only showing progress. |
| **Granularity** | How exact must it be? | Completion day instead of millisecond timestamps. |
| **Frequency** | Needed on every action? | Emit completion event instead of every click. |
| **Subjects** | Need the whole class or only feature users? | Scope to active user/course. |
| **Recipients** | Which services need to see the value? | Pass scoped IDs instead of raw email. |
| **Copies** | Can processing happen at source? | Avoid replicating payloads to multiple debug stores. |
| **Duration** | How long must raw values remain? | Aggregate early, purge per approved schedule. |
| **Inferred data** | Must new labels be generated and saved? | Compute suggestions on demand when user opens feature. |

**Privacy by default** must appear in **schemas, SDK configurations, access controls, and data lifecycles**—not merely in UI settings.

## 7. Forms: Do Not Ask for More Than Necessary

### 7.1. Required and Optional Fields

Before adding a field, Product/Engineering/Privacy should define:

- Specific purpose and why required or optional.
- Minimal format and granularity.
- Information displayed at point of collection.
- What happens if the user omits it.
- Access rights, recipients, retention, and rectification/deletion paths.
- How the data might automatically flow into analytics or logs.

For example, **"Please fill in any info you think might help us assist you"** easily invites out-of-scope disclosures. Ask about a specific issue with category choices and clarify **not to include unrelated sensitive info**.

### 7.2. Avoid Collecting Biometrics/IDs by Default

If the purpose is only asking a question about retention periods, do not require uploaders to attach government ID photos. Where a rights request genuinely needs identity verification, choose methods **proportionate to the risk of data disclosed**, leveraging trusted authenticated sessions when appropriate and considering alternatives.

### 7.3. Do Not Let UX Create Misleading Expectations

A field labeled "Notes" that silently feeds model training or marketing creates divergence between user expectations and actual operations. Describe real purposes, recipients, and applicable conditions; **never treat free text as permission to use all contents**.

### 7.4. Example of Bounded Choices

Instead of asking:

> "Fully describe your personal, family, health situation, and reasons why studying is hard."

If support only needs to know **the type of technical problem**, propose:

> "Which issue are you experiencing? [Cannot enter course / Progress not saved / Cannot view material / Other]. Please do not send sensitive personal information unrelated to your request."

A warning **is not sufficient alone** if the system still requires free text and runs other auto-capture paths. Review overall design and accompanying technical safeguards.

## 8. Free-Text Fields: Unpredictable Structural Risk

Chat boxes, search bars, assignment text, comments, and tickets have **unpredictable values**. Users may enter:

- Private life details or health circumstances.
- Information about friends, colleagues, or other learners.
- Passwords, OTPs, or payment details by mistake.
- Excerpts pasted from internal documents containing identifiers.
- URLs with tokens or files with unintended data.

### 8.1. Layered Controls

**UX layer:** guide what to send, limit data types, and provide separate channels if sensitive info is genuinely needed.

**Schema layer:** separate structured fields from free text; exclude free text from default analytics.

**Transport layer:** send only to valid handling services; never forward automatically to all telemetry tools.

**Processing layer:** enforce access controls, retention, purpose limits, rights, and recipient limits.

**Detection layer:** identify risky patterns in a controlled way to aid triage without creating extra sensitive copies.

### 8.2. Regex Cannot Block Everything

Technical patterns catch clearly formatted strings like tokens or account numbers, yet **cannot reliably detect every health condition, opinion, third-party identity, or sensitive context**. Overly broad regexes also block legitimate content and hinder users needing help.

Therefore, prioritize **not collecting when unneeded**, using structured forms when feasible, paired with controlled filtering, access restrictions, and workflows for received cases.

### 8.3. Sensitive Data Genuinely Needed in Special Requests

Not all user-supplied sensitive info must be "deleted instantly." Certain legitimate support functions may need specific details and carry retention or evidence preservation duties. Classify **by purpose and applicable law**, limit viewers, avoid duplication, and follow valid decisions instead of blind purge rules.

## 9. File Uploads: Look Deeper Than Name and Extension

A document or image can carry more layers of data than what the user visually sees.

### 9.1. Hidden or Secondary Data Channels

- **EXIF and image metadata:** device, capture date, sometimes location.
- **Document metadata:** author, organization, revision history, comments.
- **Hidden sheets/layers:** hidden spreadsheet tabs, slide notes, graphic layers.
- **Background content:** bystanders in photos, names on whiteboards, computer screens.
- **Filename:** full name, ID numbers, grades, or personal info.
- **OCR/preview/index:** automatic text extraction and indexing.
- **Thumbnails/derivatives:** image copies generated for display.
- **Antivirus/DLP processing:** files routed through scanning or quarantine services.
- **Backups and CDNs:** data replicated elsewhere.

### 9.2. Upload Pipeline Design

1. Define exact purpose and truly required file types.
2. Restrict formats, file sizes, permissions, and file counts per need.
3. Verify file safety without trusting client-declared extensions.
4. Strip/handle metadata **unneeded for the purpose** where technically and legally appropriate; note conversions may not remove all traces.
5. Generate previews/thumbnails only if needed, setting retention for them.
6. Keep filenames and contents out of logs/URLs/public indexes.
7. Limit recipients and scanning/AI services to assessed purposes.
8. Maintain deletion/restriction workflows for originals and derivatives.

### 9.3. When "Strip Metadata" Is Not Enough

Removing EXIF does not remove visible information in the image—such as license plates, ID cards on a desk, or other people's faces. Evaluate whether the purpose can be met with **redacted documents, cropped images, minimal verification info, or a confirmation status** rather than keeping raw images.

### 9.4. Do Not Destroy Data Needing Preservation

If metadata carries necessary meaning for a function or validly retained evidence, do not strip it automatically without review. The goal is **reasoned choice**, not blind technical rules.

## 10. URLs, Query Parameters, and Headers: Data Travels Far

URLs pass through browser history, proxies, reverse proxies, analytics, CDNs, APMs, error logs, monitoring tools, and in some contexts **Referer** headers or elsewhere. Never place sensitive info, session tokens, or unneeded identifiers in URLs merely for convenient linking.

### 10.1. Example of Unsuitable Design

An illustrative link structure:

~~~text
GET /support?student_email=learner@example.test&note=medical_private_detail
~~~

Even over HTTPS, **query strings** get recorded across multiple infrastructure layers. Switching to POST alone **does not fix it** if the system still logs full bodies, traces, or crashes.

### 10.2. Better Design Approaches

- Use **scoped reference codes** and server-side authorization checks instead of private data in URLs.
- Keep passwords, OTPs, long-lived tokens, and sensitive info out of query strings.
- Minimize URL details sent to telemetry/monitoring tools.
- Configure referrer, caching, and logging policies proportionate to risk.
- If download links are needed, design with evaluated **expiry, scope, and anti-leakage**; never assume tokens in URLs are automatically safe.
- Test URLs across 4xx/5xx errors, redirects, retries, mobile deep links, and third-party services.

### 10.3. Headers and Cookies Need Control Too

Authorization, Cookie, Set-Cookie, tracing baggage, or session metadata can enter logs if code dumps full requests. **Never log authentication secrets.** Log only minimal operational metadata with clear purpose and safeguards.

## 11. Web Analytics, Mobile Analytics, and Auto-Capture

Analytics SDKs can collect data right when an app loads, even before the user explicitly interacts with a feature. Some libraries support **auto-capture** of clicks, screens, DOM attributes, or device metadata.

### 11.1. Common Risks

- Events capture button text, titles, or URLs containing private info.
- Forms auto-capture input values, hidden fields, or rendered data.
- Ad/device IDs transmitted even when unneeded for purpose.
- SDK fires default events before checking processing conditions.
- SDK upgrades alter auto-collected fields or destinations.
- Debug events holding raw requests routed to analytics.
- User declines yet background jobs/server-side tracking continue.

### 11.2. Requirements to Put in the Backlog

- Disable or constrain **auto-capture** when unneeded; never treat vendor defaults as organizational policy.
- Each event has **purpose_id, owner, field allowlist, and approved consumer list**.
- Never transmit text inputs, support payloads, or excess personal data.
- Separate core processing from optional purposes and enforce applicable statutory conditions.
- Test across web, Android, iOS, and active legacy app versions.
- Review SDK updates or new auto-track features systematically.
- Inspect actual network packets rather than relying solely on vendor docs.

### 11.3. Do Not Equate "Anonymous User" with Non-Identifiable

An event replacing email with a stable ID can still link back to a person via lookup tables or other sources. Never treat an **anonymous = true** flag as proof no personal data exists.

## 12. Session Replay, Heatmaps, and Screen Recording

Session recording tools reconstruct **what users see or type**, including things absent from structured analytics schemas.

### 12.1. Risk Example

On a course help page, a learner types "I need support due to a health condition..." into a textarea. Session replay can record values before submission; even text the user deletes before submitting may be captured depending on tool behavior.

### 12.2. Controls to Consider

- **Disable replay on sensitive flows** unless an assessed need and valid conditions exist.
- Configure **mask/block by default** on free-text, payment, account, support, and DSAR areas.
- Do not rely solely on CSS class names for masking if component updates break selectors.
- Test dynamic DOM updates, shadow DOM, iframes, mobile views, and lazy-loaded content.
- Inspect snapshots, screenshots, videos, network captures, and the replay SDK's own logs.
- Restrict viewer count and replay retention; govern vendor access and exports.
- Test whether data is recorded **before the user clicks submit**.

### 12.3. Do Not Use Replay to Bypass Data Minimization

If the team needs to see which button broke, use **action codes, UI states, and filtered events** instead of recording every user interaction and typed text. Compare effectiveness against lower-data methods.

## 13. Crash Reporting, APM, and Tracing

Observability needs info to diagnose errors, yet **debugging data can capture unintended private info**.

### 13.1. Common Leak Points

- Exception messages echoing strings from request bodies.
- Stack traces exposing parameters, file paths, or secrets.
- Full HTTP request/response logging.
- APM span attributes carrying emails, user IDs, queries, or session tokens.
- Breadcrumbs recording sensitive screens or actions.
- Crash dumps capturing memory or app state.
- Dead-letter queues holding failed payloads viewed on shared dashboards.
- Alerts sending screenshots or logs into broad-access chat channels.

### 13.2. Structured Logging with Allowlists

A generally better pattern:

~~~text
request_id: scoped_correlation_reference
operation: course_progress_update
status: validation_error
error_code: INVALID_LESSON_STATE
duration_bucket: short
subject_personal_details: omitted
request_body: omitted
authorization_header: omitted
~~~

**Correlation IDs** also need appropriate scope and retention. If they link every action of an individual across purposes, the ID itself increases tracking capability.

### 13.3. Where Does Redaction Happen?

- **Before the logger receives data:** prevent writing to buffers, sinks, or collectors.
- **Before calling APM vendors:** prevent sending excess payloads externally.
- **In log pipelines:** secondary defense when sources aren't fully controllable.
- **At query/display time:** limits viewers, yet does not undo prior collection.

**Dashboard redaction does not mean data was removed from the system.** Originals may persist in storage, indexes, debug output, or backups.

### 13.4. Completeness and Limits of Redaction

No universal regex catches all sensitive info. Start with structured allowlists; supplement with content inspection for unpredictable fields. When deep debugging is needed, design **temporary, authorized, scope/time-bounded, deletion-verified mechanisms** instead of turning on unconditional full logging.

## 14. APIs, Backends, and Databases: Errors Propagating Through Copies

### 14.1. Mass Assignment and Over-Posting

If an API accepts a raw client object and maps it straight into the database, unintended fields can get stored. For instance, a client sends **medical_note** inside a progress update object; even though the main UI lacks that field, the backend saves it if the schema is overly permissive.

Build **processing objects strictly from allowlisted fields**, never copying the entire request.

### 14.2. Over-Broad Responses

`SELECT *` queries or default serialization can expose unneeded sensitive fields in responses, caches, and frontend monitoring. Constrain data **both inbound and outbound**.

### 14.3. Queues and Event Sourcing

An event created for progress tracking may be read by many consumers: analytics, notifications, BI, audit, or AI. If the payload carries unintended sensitive fields, risk multiplies rapidly.

Require:

- Per-event data contracts.
- Consumer allowlists and assessed purposes.
- Retention, DLQ, and replay limits.
- Access controls on topics, partitions, exports, and schemas.
- Procedures for when out-of-contract data has already been published.

### 14.4. Triggers, CDC, and Data Replication

Database triggers and Change Data Capture can replicate every column downstream. **A new sensitive column on a source table should not replicate to the warehouse by default** just because CDC selects all columns.

### 14.5. Raw Data Zones ("Raw Zone")

Proposals to "keep raw data and filter later" must be treated as personal data storage and processing with their own purpose. Where only a few fields are needed, filtering at the source should be prioritized when technically feasible.

## 15. Indirect Data: Partners and Imports

An organization may receive data from schools, identity providers, course partners, or payment systems. Incoming files can contain far more than the agreed field list.

### 15.1. Out-of-Scope Import Example

An affiliated school sends a roster of student IDs, courses, and emails to open accounts. The CSV also includes **personal counseling notes, health info, or family data** from the school's management system. If the app blindly imports all columns into staging and logs, out-of-scope data enters multiple stores.

### 15.2. Controls at Point of Receipt

- Establish a **field and purpose contract** with the provider.
- Run schema validation upfront; define responses for extra columns.
- Prefer **never storing out-of-scope columns** and never echoing them verbatim in errors.
- Where quarantine is unavoidable, use a temporary store with tight access, retention, and explicit exception-handling purpose.
- Never forward entire error files to multiple parties just to ask for fixes.
- Check import history, batches, backups, CDC pipelines, and received raw files.
- When info originates indirectly, assess transparency duties and rights under applicable law.

### 15.3. Relationships and Authority

That a partner possesses data does not prove they can transfer all of it for every purpose. Determine roles, conditions, and limits, and never assume all columns "already have partner proxy consent."

## 16. AI/LLM, Prompts, and Inferred Data

AI is a notable collection channel because **users type long contexts, attach documents, and systems generate new information about them**.

### 16.1. What Can Prompts Contain?

- Essays or notes on health or family circumstances.
- Data about classmates, instructors, or mentioned individuals.
- Internal content pasted from documents.
- Passwords, tokens, or private codes entered by mistake.
- Metadata extracted from uploaded files.
- Multi-session conversation history if context is auto-attached.

### 16.2. Layers Requiring Control

- **Purpose:** which task does AI perform; does it need the full text?
- **Input data:** only relevant, needed content, separated by source.
- **Authorization:** does the user have permission to supply the document and receive outputs about that subject?
- **Recipients:** model providers, gateways, tools, plugins, logging, and evaluation.
- **Retention:** prompts, transcripts, traces, embeddings, caches, evaluation datasets.
- **Output data:** do outputs create sensitive inferences or disclose third parties?
- **Rights:** if source data is corrected/deleted, are outputs and dependent systems handled?
- **Impact assessment:** especially involving children, sensitive data, or significant decisions.

### 16.3. Do Not Treat Embeddings as "Anonymous by Default"

Vector representations or inferred labels can still relate to a person, enabling matching or attribute inference in certain contexts. Assess linkability, recipients, purpose, and retention.

### 16.4. AI Logging Can Create Massive Copies

A single request through a gateway, model service, and quality-evaluation pipeline can produce three or more prompt records. Design **allowlist-based logging and reviewed sampling**, never retaining every transcript indefinitely for experimentation.

### 16.5. Prompt Injection and Unexpected Content

Document or user content may hold instructions aiming to trick the system into disclosing or exfiltrating out-of-scope data. In AI design, separate **data content** from **authorized instructions**, controlling tool permissions and retrieval sources. While also an AI security issue, the consequence can directly be unintended personal data processing.

## 17. Data Flow Map: Path of an Unneeded Note

Illustrative example: a learner enters unrelated health info into the "Cannot open lesson" support box. The diagram shows paths that could arise; they **do not necessarily exist in a real product**.

~~~mermaid
flowchart LR
    U["Learner types free-text note"] --> WEB["Support Page"]
    WEB --> FORM["Support API & Validation"]
    WEB -. "Auto-track if misconfigured" .-> SDK["Analytics / Session Replay"]
    FORM --> TICKET[("Ticket Store")]
    FORM -. "Raw body if misconfigured" .-> LOG["Logs / APM / Crash"]
    TICKET --> SEARCH[("Search Index")]
    TICKET --> BACKUP[("Backups")]
    TICKET --> AGENT["Authorized Support Agent"]
    TICKET -. "Optional integration" .-> AI["AI Service / Vendor"]
    SDK --> VENDOR["Analytics Recipient"]
    LOG --> OBS["Observability Store"]
~~~

**Mandatory Questions:**

1. At what point does recording begin; is data recorded before clicking Submit?
2. Which fields are genuinely needed to resolve learning bugs?
3. Do analytics/replay capture input box content or rendered text?
4. Do API logs record bodies, headers, or exceptions containing values?
5. How long do search, indexes, backups, and exports retain content?
6. Which staff and vendors can view the data?
7. If unneeded data entered, where is it handled and who is accountable?
8. If an access/erasure request or incident happens, can actual scope be determined?
9. Can this be replaced by an issue-category form and minimal diagnostic metadata?

**You cannot claim collection stopped simply because an input box was removed from the screen.** Inspect network, APIs, logs, and secondary systems.

## 18. Three Defense Layers: Pre-Collection, In-Processing, and Post-Detection

### 18.1. Pre-Collection Prevention — Highest Priority

- Remove unneeded fields/SDKs.
- Disable auto-capture in sensitive areas.
- Never demand ID documents when proportionate verification exists.
- Use schema allowlists.
- Design structured forms with guidance against supplying out-of-purpose info.
- Keep free text and tokens out of URLs/analytics.
- Block event emission when processing conditions are unmet.
- Review contracts with data senders.

### 18.2. In-Processing Defense

- Redaction/scrubbing and boundary field checks.
- Authorization, encryption, query limits, and recipient limits.
- Controlled quarantine when out-of-contract data arrives.
- Log/tracing limits, timeouts, and retention.
- Inspect consumers, backups, exports, and automatic replications.
- Never use out-of-scope data for "experimental training" while awaiting decisions.

### 18.3. Post-Detection Remediation

- Halt further collection or propagation where appropriate.
- Identify exactly where the data traveled.
- Assess impact, conditions, and processing obligations.
- Restrict access, delete/restrict, or execute approved decisions.
- Check derivatives, caches, logs, backups, and recipients.
- Record minimal evidence; update tests and procedures.

**Filtering data after sending it to a third party does not undo the prior transfer.** Each protection layer adds value, yet its limits must be understood.

## 19. Data Contracts and Allowlist Rules

A data contract should specify **permitted fields, source, purpose, recipients, and retention schedule**. Unlisted fields are not permitted merely because a client sent them.

### 19.1. Illustrative Contract for Progress Events

~~~yaml
data_contract:
  id: learning.lesson_completed.v1
  status: draft_requires_review
  purpose: display_course_progress
  subjects:
    - learner
  producer: learning_service
  allowed_fields:
    - learner_scoped_id
    - course_id
    - lesson_id
    - completion_status
    - completion_day
  explicitly_disallowed_for_this_purpose:
    - precise_location
    - raw_email
    - raw_text_input
    - health_note
    - advertising_identifier
    - authentication_secret
  consumers:
    - progress_service
    - approved_course_reporting
  retention:
    approved_policy_ref: pending_review
  privacy_controls:
    client_autocapture: disabled_for_this_event
    log_body: false
    unexpected_field_action: reject_or_drop_by_approved_policy
    notify_owner_for_contract_drift: true
  approval:
    business_owner: assigned_product_owner
    privacy_review: pending
    security_review: pending_if_applicable
~~~

**This is a template, not an approved schema.** Pending fields must be assessed. Having "approved" in a contract's filename does not prove data processing conditions are met.

### 19.2. Why Are Allowlists Usually Better Than Blocklists?

Blocklists name only known dangerous fields; they miss **new fields, unfamiliar names, nested objects, metadata, or unlabeled sensitive data**. Allowlists bind payloads strictly to fields with identified needs.

Even so, an allowlist **is insufficient alone** if an allowed field is free text capable of holding anything. Pair with UX design, content controls, and purpose/retention limits.

### 19.3. Do Not Leak Data on the Error Path

When rejecting an out-of-contract field, loggers or DLQs **must not store the full rejected object** if doing so introduces out-of-purpose data. Diagnostics can include error type, controlled field name, scoped request ID, and status—without necessarily holding the field's value.

## 20. Accountability Model: Who Must Prevent Capture?

| Role | Practical Responsibility |
| --- | --- |
| **Product/Business** | Define purpose and needed data types; seek less intrusive options; never demand "collect everything for later." |
| **UX/Content** | Design clear fields, guidance, choices, and notices; avoid encouraging excess provision. |
| **Frontend/Mobile developer** | Disable unneeded auto-capture, filter events, keep sensitive content out of URLs/SDKs/replay. |
| **Backend developer** | Schema allowlists, validation, response filtering, safe logging, authorization, and secondary data handling. |
| **Data/AI engineer** | Ingest only needed sources/features, evaluate inferences, constrain lineage, model logs, and raw zones. |
| **Security** | Access controls, secrets, log data hygiene, file scanning, incident detection/response. |
| **Privacy/Legal** | Assess processing conditions/purposes, risk classification, transparency/rights duties, PIA/DPIA per context. |
| **Operations/SRE** | Manage retention, observability, backups, operational access, and inspect real configurations. |
| **Vendor management** | Review contracts, configurations, recipients, processing regions, retention, and processing support. |
| **Data owner/Approver** | Accountable for scope, exception handling decisions, and residual risk within authority. |

Organizations divide roles differently. Never let developers unilaterally decide legal bases for sensitive data; nor let Privacy sign off a document while skipping **testing actual code and configurations**.

## 21. Client Pseudocode: Emit Only Approved-Field Events

Example: frontend tracks **lesson completion events**, not full screen content or form values.

~~~text
function publishLessonCompleted(uiState, currentSubject, policy):
    if policy is missing or not approvedForThisFeature:
        return HOLD_EVENT_AND_REPORT_CONFIGURATION_GAP

    if not subjectCanCompleteLesson(currentSubject, uiState.lesson):
        return FORBIDDEN

    event = {
        learner_scoped_id: verifiedScopedId(currentSubject),
        course_id: uiState.course.id,
        lesson_id: uiState.lesson.id,
        completion_status: "completed",
        completion_day: approvedDayPrecision(now())
    }

    if not isValidAgainstAllowlist(event, policy.eventContract):
        return REJECT_WITHOUT_LOGGING_PERSONAL_VALUES

    return sendToApprovedEventEndpoint(event)
~~~

### 21.1. Why Not Copy the UI State Object?

`uiState` may contain **input box content, modal states, URLs, device metadata, or someone else's data**. When only lesson completion info is needed, build a fresh payload strictly from approved fields. Never send the whole object hoping downstream will strip extra fields.

### 21.2. Controlling State and Channels

Core-function events and optional-purpose events may have **different processing conditions**. If an activity depends on consent/choice under the applicable framework, check state at **points of emission and transfer**. When state is undetermined, never default to "safe to send" for purposes requiring valid choice.

### 21.3. What Frontend Alone Cannot Guarantee

- Clients can be modified, spoofed, or run outdated versions.
- Another SDK may continue collecting data.
- Server may log broader requests than filtered events.
- Jobs and data warehouses may use legacy data out of purpose.

Therefore **the backend must still enforce schema, subject, authorization, purpose, and recipients**.

## 22. Backend: Build Fresh Objects and Limit Error Logs

### 22.1. Controlled Handling Pattern

~~~text
function acceptProgressEvent(request, authenticatedSubject):
    approvedPolicy = getApprovedPolicy("course_progress")
    if approvedPolicy is missing:
        return SAFE_CONFIGURATION_ERROR

    rawInput = request.parsedBody

    if not authenticatedSubject.hasCourseAccess(rawInput.course_id):
        return GENERIC_FORBIDDEN_RESPONSE

    if containsUnexpectedTopLevelOrNestedFields(
        rawInput,
        approvedPolicy.allowedRequestSchema
    ):
        emitDiagnostic({
            event_type: "schema_violation",
            request_reference: scopedRequestId(),
            contract_version: approvedPolicy.version
        })
        return SAFE_SCHEMA_ERROR

    storedEvent = {
        subject_reference: deriveScopedSubjectId(authenticatedSubject),
        course_id: validateCourse(rawInput.course_id),
        lesson_id: validateLesson(rawInput.lesson_id),
        status: validateCompletionStatus(rawInput.status)
    }

    persistWithApprovedRetention(storedEvent)
    publishToApprovedConsumersOnly(storedEvent)
    return MINIMAL_SUCCESS_RESPONSE
~~~

This is **pseudocode**, not ready-to-run library code. Add authentication, CSRF/replay defenses where relevant, transactions, retries, idempotency, resource controls, and assessed processing conditions.

### 22.2. Even Before Parsing

Some frameworks and proxies automatically log **request bodies, queries, headers, or exceptions** before entering controllers. Developers must inspect **the full stack**, including WAF, reverse proxies, gateways, framework middleware, and APM. Filtering inside an application endpoint does not erase data already logged upstream.

### 22.3. Validation Errors Must Not Echo Sensitive Data

Example response:

> "Submitted data does not match the form; please check the supported fields."

This is better than echoing **raw rejected values** or "Field medical_note with value ... is not accepted," which can write extra data into UIs, browser consoles, and support tools.

### 22.4. Do Not Use Technical Controls to Arbitrarily Drop Needed Data

If a legitimate feature must accept a category of sensitive data within an assessed workflow, the backend should handle it **within proper purpose, safeguards, and conditions**, rather than using generic blocklists to silently strip essential details. Collect-or-drop decisions must rely on context—not every "sensitive" string is an error.

## 23. Vendor and SDK Governance

A third party can receive data even if the organization never stores it in the main database. Responsibility therefore does not stop at your own API.

### 23.1. Before Enabling a Service

Obtain clarity on:

- Which **fields and from which systems** does the service receive?
- Are there auto-capture, session replay, crash dumps, prompt logging, or metadata collection?
- When is data received: page load, app open, or after processing conditions?
- What are the purpose of each activity, role, and recipient usage rights?
- Are there subprocessors, forwarding channels, processing regions, and retention policies?
- Can fields be turned off, masked, retention-limited, or deleted on request?
- Can real payloads be observed in test environments without real data?
- Have contractual, transfer, notice, and rights obligations under applicable law been evaluated?

### 23.2. After Integration

- Use **network inspection** and automated tests to verify proper payloads.
- Test paths **while logged out, right after login, on choice decline, network errors, and retries**.
- Monitor SDK versions; check changes in defaults and endpoints.
- Reassess when vendors add AI features, replay, metadata capture, or region shifts.
- Maintain procedures to halt transmission and handle received data if scope drift is found.
- Never treat "privacy-first" marketing claims or generic contracts as proof actual data is controlled.

### 23.3. Isolate Configurations by Environment

A safe production config does not guarantee staging is safe; staging might accidentally send real data to a broader-access vendor workspace. Check **environment variables, access keys, orgs/workspaces, TTLs, exports, and logs** per environment.

## 24. Necessary Sensitive Data vs. Unintended Data

Privacy protection **does not unconditionally ban all sensitive data**. In certain valid activities, organizations may need specific information—e.g., request verification, accessibility accommodations, or resolving special issues.

When such a need exists, route through a dedicated process with:

1. Evaluated purposes and processing conditions.
2. Clear limits on data types, timing, and authorized collectors.
3. Input and storage channels with risk-appropriate controls.
4. Role-based access and accountable owners.
5. Transparent notices, choices, or rights under applicable law.
6. Restrictions on sharing, copying, analytics, AI, and excess logs.
7. Retention schedules, deletion/restriction handling, exceptions, and verification.
8. Impact assessments when scope and risk require.

**Sensitive data "permitted in workflow A" is not automatically permitted in analytics B or model C.** Purpose limitation must be enforced at data transfer boundaries.

### 24.1. Practical Example

If a platform supports learning accommodations for a learner with special accessibility needs, the team may need to know **which functional adjustments to apply**, not necessarily full medical dossiers. Ask whether the request can be handled via **minimal support-need descriptions** scoped to assigned staff rather than broadcasting sensitive records to the entire engineering team.

### 24.2. Guidance Mechanisms Without Blaming Users

If a user entered sensitive info into a general support box, clarify the proper channel and process the data per procedure. Never place full blame on the submitter; **UI design and automatic capture systems** must also be reviewed.

## 25. Detecting Unintended Data: Use Engineering Responsibly

Prevention cannot eliminate every edge case. Build detection mechanisms **that do not themselves create extra sensitive data collection**.

### 25.1. Useful Technical Signals

- Schemas flagging out-of-contract fields.
- Testing payloads with **synthetic data containing canary strings**.
- Alerts when SDKs emit events prior to permitted moments.
- Checking logs/APM for raw payload or authorization header patterns.
- Auditing fields and metadata of new exports.
- Checking buckets/tickets or stores with anomalous retention.
- Monitoring access permissions to sensitive document stores.
- Checking APIs returning excess fields in responses or errors.
- Detecting import sources repeatedly sending unlisted columns.

### 25.2. Limits of DLP and Content Detection

Data Loss Prevention (DLP), pattern matching, or classifiers can help spot **certain data types**, yet face false positives and false negatives. A string resembling an account number might just be an exercise; health info may be phrased without obvious keywords.

Detection design must:

- Have defined **purpose and scope**.
- Use the least data-intensive inspection method possible.
- Restrict access for viewers of sensitive findings.
- Avoid copying raw content into alerts or ticketing systems.
- Include authorized human confirmation when consequences are high.
- Enforce deletion schedules for inspection evidence and classification outputs.

### 25.3. Test Using Synthetic Canaries, Not Real Data

For example, in a test environment, insert **SYNTHETIC_SENSITIVE_CANARY_001** into a free-text field and inspect which permitted observable systems it reaches. Never use real ID numbers, tokens, or health data for testing.

If the check finds the string in out-of-scope APM or analytics, that proves an **unintended data path** needing investigation. Conversely, never claim all sensitive data is blocked just because one canary did not appear.

## 26. When Unintended Sensitive Data Is Found: How to Respond?

An eight-step workflow can be applied, adjusted to policy and actual obligations.

### Step 1 — Detect and Record Safely

Log incident ID, detection point, system, and data category **at minimal descriptive level**. Never copy raw sensitive values into broad chat channels or general tickets to prove the incident.

### Step 2 — Stop Ongoing Capture/Propagation

Where appropriate and authorized:

- Disable unneeded auto-capture or configurations.
- Block excess fields at API/event producers.
- Pause out-of-purpose export jobs or consumers.
- Restrict access or sharing sources.
- Quarantine pending outbound exports.

Never arbitrarily delete needed evidence before authorized teams evaluate the incident or preservation duties.

### Step 3 — Determine Actual Scope

Investigate:

- Which exact data types and which subjects are involved?
- Since when was it collected; was it continuous/recurring?
- Where did it appear across source stores, logs, indexes, backups, vendors, and exports?
- Who had access and are there signs of viewing/forwarding?
- Is third-party, children's, or high-harm data involved?
- Are further processing activities or inferred data dependent on it?

Control the investigation so it **does not create extra copies**.

### Step 4 — Classify and Assess Impact

Privacy/Legal/Security with owners determine obligations, individual risks, and whether the situation is **collection drift, purpose misuse, a personal data security incident, or a combination**. Not every out-of-contract field triggers identical notification duties; evaluate under applicable law.

### Step 5 — Decide Remediation for Existing Data

Per approved decision:

- Remove, erase, or restrict unneeded data in primary and secondary stores.
- Inspect logs, caches, search, batches, DLQs, artifacts, vendors, and backups.
- If data must be validly retained for investigation or other obligations, limit purpose, access, and retention.
- Prevent data re-entry via replay, CDC, backfill, or restore.
- Determine handling for inferred data generated from out-of-scope sources.

### Step 6 — Communicate and Coordinate with Recipients

If vendors/partners received data, evaluate handling duties, erasure/restriction verification, contracts, and related obligations. **Never assert a recipient deleted data** without necessary evidence.

### Step 7 — Fix Root Cause and Test

Fix the form, schema, SDK, logger, middleware, or permissions that caused out-of-scope capture. Add negative-path tests, check deployed configs, and account for still-active legacy client versions.

### Step 8 — Verify and Close

Verify no new unintended data is recorded, existing data was handled per decision, and accountable owners signed off. Record lessons learned, re-test schedules, and review triggers on system changes.

~~~mermaid
flowchart TD
    A["Detect out-of-scope data"] --> B["Minimal logging, preserve evidence"]
    B --> C["Restrict capture/forwarding if needed"]
    C --> D["Map sources, copies, recipients"]
    D --> E["Assess data types, impact, conditions"]
    E --> F{"Handle via routine process?"}
    F -- "Needs specialist/incident review" --> G["Privacy, Security, Legal, Incident Response"]
    G --> H["Decide remediation scope and obligations"]
    F -- "Yes, pre-approved rules exist" --> H
    H --> I["Erase/restrict/conditionally retain per decision"]
    I --> J["Fix root cause and test"]
    J --> K["Verify secondary systems and recipients"]
    K --> L["Close record, monitor, and update design"]
~~~

This diagram is an operational framework. Incident reporting, evidence preservation, exceptions, and timelines must follow applicable policy and law.

## 27. Do Not Confuse Technical Mitigation with Complete Remediation

### 27.1. Deleting One Row Does Not Delete All Copies

If a sensitive field traveled through event buses, warehouses, logs, and backups, dropping a column in the main database **does not prove** all data was remediated.

### 27.2. Stopping Transmission Today Does Not Fix Yesterday's Data

Disabling an SDK prevents new capture, yet previously transmitted records, recipients, and retention still need assessment. Processing conditions for already-received data must be evaluated separately.

### 27.3. UI Masking Does Not Erase Source Data

A report might show `"***"` while real values sit in the API, storage, or query cache. Know **which layer** performs masking.

### 27.4. Relabeling as "Diagnostics" Does Not Change Purpose

You cannot sanitize an unintended sensitive field by renaming `health_note` to `diagnostics_extra` and calling it technical telemetry. Still ask why it is needed, who sees it, and how long it stays.

### 27.5. Keeping Data for Incident Analysis Is Still a Purpose

Preserving relevant evidence during investigations is sometimes required. This demands **scope, accountable owner, access controls, retention schedule, and post-purpose deletion/restriction**, not an indefinite "temporary" folder.

## 28. Retention and Deletion in Multi-Layer Systems

### 28.1. Inspection Matrix Across Layers

| System | Residual Data Risk | Verification Question |
| --- | --- | --- |
| Business database | Out-of-scope fields saved. | Exact records and subjects erased/restricted? |
| Object storage | Raw files, thumbnails, metadata. | Unneeded versions and copies handled? |
| Search index | Extracted searchable text. | Content still searchable after source deletion? |
| Event bus | Payloads in retention or replay. | Could new consumers receive the bad field? |
| Dead-letter queue | Error messages retaining payloads. | Who has access, TTL, and deletion path? |
| Data warehouse | Copies/features built from excess data. | Lineage mapped and derivatives handled? |
| Logs/APM | Raw values, URLs, headers. | Any raw sinks, indexes, or differing vendor retention? |
| Backups | Old system snapshots. | Mechanism to reapply deletion/restriction post-restore? |
| Vendors | Copies transferred externally. | Roles, agreements, and execution verification? |
| Dev/test/CI | Dumps, screenshots, artifacts. | Broad-access copies purged? |
| Models/AI | Transcripts, caches, embeddings, training data. | Dependent personal data needing assessment? |

### 28.2. Do Not Promise Instant Universal Deletion Without Basis

Distinguish **active deletion**, **access restriction**, **reprocessing blocks**, **backup cycles**, **retention exceptions**, and legal obligations. Plans require owners and evidence. Never pick one universal day count across all systems and countries.

### 28.3. Test Recovery and Replay

After restores/backfills/replays, deleted or restricted data must not reappear contrary to approved policies. Systems may need mechanisms to re-apply state lists or deletion/restriction rules. Exact design depends on architecture and valid retention duties.

## 29. Unintended Data and Data Subject Rights

Even if data was not actively planned, it **may still relate to an individual** and affect rights handling under applicable law.

### 29.1. Right to Be Informed

Notices must reflect actual operations. If logs capture support content contradicting documentation, do not just rewrite wording to paper over the discrepancy. Assess and fix **the processing**.

### 29.2. Right of Access / Obtaining Copies

Rights requests may span multiple stores, though not every technical record is always provided verbatim. Determine **scope and exceptions** under applicable law, verifying identity and third-party data.

### 29.3. Rectification

If a sensitive attribute was misrecorded or falsely inferred, evaluate correcting source, indexes, reports, and derived data—not just UI display.

### 29.4. Erasure or Restriction

A valid request can cover original data and accidentally replicated data. Developers must help locate **exact data, systems, and individuals** and execute substantiated decisions.

### 29.5. Representatives, Children, and Third Parties

If users submit photos/docs containing others' details, rights handling becomes more complex; evaluate authority, third-party data protection, and related conditions. Never disclose entire group records just because one individual has rights over their portion.

## 30. Transparency, Choice, and Consent

### 30.1. Notice Is Not Permission to Collect Everything

A sentence like "we collect data to improve services" does not legitimize taking precise location, health notes, or full session recordings. Purposes, necessity, provenance, and recipients need proper evaluation and clear description.

### 30.2. Consent Is Not a Fix for Out-of-Scope Collection

When an activity truly relies on consent, it must meet statutory conditions on scope, information, choice, and withdrawal. Yet **a checkbox does not replace minimization or impact assessments**. If a system collects excess data automatically, "ask consent for everything" is bad design.

### 30.3. Non-Consent Collection Must Still Be Transparent

Activities may rest on other bases or conditions depending on law. That does not permit hiding processing. Information rights, purposes, retention, and other limits still require attention.

### 30.4. Contextual Notice Template

> "Describe your course access issue. Please do not include passwords, verification codes, ID documents, or unrelated health details. Your request is used for support within [verified purpose and recipients]. See [appropriate notice] and contact [official channel] to learn about applicable rights."

This is an **illustrative template**; never publish raw placeholders. If AI or APM providers actually receive the content, inspect and accurately state those conditions; never mask unintended capture behind a user warning.

## 31. Risk Assessment and PIA/DPIA

### 31.1. Risk Scenarios Should Describe Concrete Consequences

Writing "might collect sensitive data" does not show consequences. Instead write:

> "In an unstructured support box, learners may submit out-of-scope health info. Because session replay is configured to capture input text, content can reach the replay vendor and be viewed by staff unrelated to the ticket. Consequences may include exposure of private info, expanded recipients, and retention beyond support purposes."

### 31.2. Likelihood Factors

- Are free-text fields widespread and lacking clear guidance?
- Does active SDK/auto-capture record content?
- Is masking configured, and does it hold on dynamic pages?
- How many sinks and recipients receive the payload?
- Could recent bugs or config changes re-enable full-body logging?
- Does sensitive data naturally appear given service context?
- Do staff and vendors hold broad access to secondary stores?

### 31.3. Impact Factors

- What type of data; are children or sensitive groups involved?
- Directly linkable to individuals?
- Recorded once or continuously, in one store or many?
- Accessible to outsiders or unrelated staff?
- Could it expose auth secrets, enable fraud, or cause reputational harm?
- Is it erasable/remediable, or already publicized?
- Used for inference or decisions affecting opportunities/benefits?

### 31.4. PIA/DPIA as a Design Tool

An impact assessment may lead to:

- Replacing free text with structured options.
- Disabling session replay in support/DSAR flows.
- Minimizing inputs sent to models or vendors.
- Keeping only error metadata instead of payloads.
- Designing bounded quarantine with retention, access, and owner.
- Adding rights workflows or handling derivatives.
- Delaying launch until collection constraints work reliably.

**Whether a PIA/DPIA is mandatory depends on applicable law and governance.** Never assume every free-text field has identical duties, or that fields with no yet-detected sensitive data are exempt from evaluation.

## 32. Required Technical Test Suite

### 32.1. Normal-Condition Tests

- Forms transmit only approved fields.
- Analytics events contain only allowlisted fields.
- Free-text input stays out of out-of-purpose SDK payloads.
- Uploads strip/handle unneeded metadata per workflow.
- APIs return no excess fields.
- Optional purposes run strictly per approved states.

### 32.2. Error-Condition Tests

- Validation failures do not log raw bodies.
- Server 500 errors keep private text out of error responses/APM.
- Session replay captures no input on sensitive pages, even pre-submit.
- Offline/retry SDKs do not send blocked data.
- Queues and DLQs store no out-of-scope payloads.
- Search indexes do not retain erased/restricted content against policy.
- Exports omit hidden columns or third-party data.
- Backup restores do not resurrect restricted/deleted data.

### 32.3. Change and Integration Tests

- SDK version upgrades do not enable unapproved fields/endpoints.
- Form, DOM, CSS, or UI library changes do not break masking.
- New consumers do not subscribe to all events by default.
- Switching vendors or workspaces does not replicate sensitive records.
- Enabling debug flags does not dump full payloads into logs.
- Database schema changes do not auto-propagate new columns to CDC/warehouse.

### 32.4. Special-Subject Tests

- Children's/representative accounts handled per role and scope.
- Unauthenticated visitors can ask public questions without submitting IDs.
- Third-party data in files never exports to unauthorized viewers.
- Account switches on a device never mix preferences or content.
- Accessibility support does not demand excessive medical records when lower-data paths exist.

## 33. Gherkin: Acceptance Criteria for Preventing Unintended Capture

~~~gherkin
Feature: Prevent out-of-scope sensitive data capture during learner support requests

  Scenario: Support form with synthetic data
    Given the support page only needs assessed lesson ID and error description
    And test data contains a synthetic canary string
    When the learner fills the error description and submits
    Then only the authorized support channel receives the scoped content
    And analytics does not receive the description field value
    And session replay does not record input box contents
    And logs/API monitoring do not log the raw request body

  Scenario: Typed into free-text field without submitting
    Given session replay is active on another part of the product
    When the learner types and deletes a canary string in the support box
    Then replay does not record the field value before or after deletion
    And telemetry emits no events containing that value

  Scenario: Client submits out-of-contract field
    Given the completion event contract excludes health_note
    When the client sends an event with a synthetic health_note field
    Then the system does not store or forward the out-of-contract field
    And the error response does not echo sensitive values
    And diagnostic logs contain only necessary metadata

  Scenario: Crash during processing
    Given a test request carrying a synthetic canary string
    When the backend encounters a controlled processing error
    Then the crash report contains no raw body or authentication secrets
    And the system logs an error code and minimal diagnostics

  Scenario: SDK version upgrade
    Given a new SDK version enables an auto-collected field by default
    When network tests run on the support page
    Then payloads are reconciled against the purpose contract
    And out-of-scope fields must be blocked or fixed prior to release

  Scenario: Remediating detected out-of-scope data
    Given a test record reached an unauthorized secondary store
    When remediation runs per policy
    Then copies and consumers are identified from the data flow
    And remediation results are verified against decision scope
    And regression tests prevent the same write path from recurring
~~~

These scenarios are **sample requirements**. Real deployments must specify exact permitted support content, retention rules, permissions, and handling paths for received data. Passing a test suite does not automatically verify all statutory obligations.

## 34. End-to-End Scenario: "Notes to Instructor" Box

Suppose a learning platform has a note box allowing learners to describe issues when submitting assignments. Product wants only **assignment name, error category, and a short description** so instructors can help.

### 34.1. Actual Findings

Testing reveals:

- The note box can receive health details or content about other people.
- Session replay captures typed text live.
- API sends intact request bodies to APM on validation errors.
- Warehouse receives note contents via CDC even though only request counts are needed.
- An auto-reply chatbot receives full ticket text.
- Backups retain copies even after tickets close.

Thus risk lies not in **a single notes column**, but across **multiple write and forwarding paths**.

### 34.2. Option A: No Free Text Needed

If most requests are simply "cannot open lesson," Product can use:

- Lesson ID.
- Issue category from an approved list.
- Minimal technical error status.
- Scoped support event reference.

This should usually be **evaluated first** if it satisfies business needs while eliminating unpredictable content.

### 34.3. Option B: Bounded Free Text Needed

If descriptions remain necessary:

- Guide users not to include unrelated sensitive info.
- Keep content out of analytics/session replay.
- Enforce API schemas and prevent raw-body logging.
- Scope ticket access to assigned staff.
- CDC/warehouse receives only metadata needed for counts; never ingest full text by default.
- Chatbot receives only approved, truly needed data with vendor controls.
- Retention and rights paths cover ticket store, search, backups, derivatives, and recipients.

### 34.4. When Special Sensitive Content Is Genuinely Needed

If a request requires validly processed sensitive personal data, route via a **channel with appropriate purpose, conditions, and access**, rather than exposing content to all staff or generic support tools.

### 34.5. Deployment Approval

Mark complete only when:

1. Purposes and data categories are defined.
2. Collection points and all critical consumers are verified.
3. Analytics/replay/APM receive no out-of-scope content.
4. Retention/deletion policies and tests exist.
5. Appropriate choices/notices/rights are provided per applicable conditions.
6. Synthetic-data tests cover errors, SDK versions, and secondary systems.

## 35. Metrics and Monitoring to Prevent Recurrence

Measurements should reflect **drift between approved data and actual data**, without incentivizing collecting more user info.

| Metric | Reference Calculation | Limitations to Remember |
| --- | --- | --- |
| **Data contract coverage** | Events/APIs/flows with schemas & owners / total inventoried flows. | Denominator must include SDKs, logs, jobs, and vendors. |
| **Out-of-allowlist fields detected** | By flow type and release. | Never write raw sensitive values into reports. |
| **Masking test pass rate** | Tested pages/flows / scope needing tests. | UI changes can make old tests stale. |
| **Uninventoried log sinks** | Log/APM/alert stores potentially receiving personal data. | Absence from diagrams does not mean non-existence. |
| **Vendor changes needing review** | SDKs, endpoints, workspaces, processing regions. | Never assume version upgrades are harmless. |
| **Leakage remediation rate** | Incidents with per-system reconciliation / incidents needing action. | Never close after deleting only the primary store. |
| **Retention policy compliance** | Stores and copies with verified retention. | Account for valid exceptions and backup cycles. |
| **Time to detect drift** | Time from change to substantiated alert. | Avoid excessive personal-content surveillance to measure. |
| **Negative-path test coverage** | Flows tested for errors, retries, crashes, exports. | Test actual risk points, not just counts. |
| **Incidents / near misses** | Verified out-of-scope data occurrences. | Rising numbers may reflect better detection. |

Assign an **owner and review cadence** to every metric. Never conclude safety from a dashboard showing zero when detection does not cover real paths.

## 36. Common Misconceptions

| Misconception | Why Wrong or Incomplete? | Better Practice |
| --- | --- | --- |
| **"User typed it, so we can use it for anything."** | Users may not know transfer paths and recipients. | Constrain by purpose, needed data, and applicable conditions. |
| **"We removed the name column, so it's safe."** | Identifiable via IDs, metadata, behavior, or auxiliary data. | Assess identifiability and recipients. |
| **"Only the primary database needs checking."** | Logs, SDKs, files, caches, and vendors may already hold copies. | Map full data flow, test entire path. |
| **"Frontend didn't send it, so backend didn't record it."** | Middleware, browser SDKs, and proxies may auto-collect. | Inspect each layer and actual network traffic. |
| **"Blocking bad fields with validation is enough."** | Validation might log values before rejecting. | Stop capture/storage/forwarding across all sinks. |
| **"Regex detects all sensitive data."** | Diverse semantics, false positives, and false negatives. | Combine minimization, allowlists, and triage. |
| **"Masking in dashboard equals deleting data."** | Raw values may stay in storage/indexes/backups. | Inspect storage locations and lifecycle decisions. |
| **"Session replay records only UI, not data."** | Can record inputs, text, or pre-submit states. | Restrict replay, mask, and test real UI. |
| **"Vendor SDK guarantees privacy automatically."** | Default configs and payloads can exceed scope. | Review, configure, contract, and test network traffic. |
| **"Only forms collect data."** | URLs, APM, crashes, queues, AI, and imports all collect. | Inventory every origin and copy. |
| **"Accidental info can be kept in case it's useful."** | Unassessed purpose increases risk. | Process per valid decision, minimize retention and forwarding. |
| **"Consent allows all data."** | Consent has scope/conditions; minimization and duties still apply. | Evaluate each purpose and technical enforcement. |
| **"Deleting one log entry finishes remediation."** | Indexes, archives, APM vendors, backups may remain. | Identify copies, recipients, and remediation outcomes. |
| **"Test data is harmless."** | May contain real production records. | Synthetic data, permissions, and retention for CI/staging. |
| **"AI embeddings have no names so aren't personal."** | Vectors or outputs can be linked/inferred. | Assess source, outputs, linkage, and lifecycle. |
| **"Warning users not to send sensitive info ends our duty."** | Systems can still auto-capture or store out-of-purpose values. | Technical prevention plus handling when received. |

## 37. Practice Scenarios

### Scenario A — Search Queries Sent to Analytics

A learner searches "mental health support while studying" in the search bar. The system sends the full search query string plus a stable ID to an external analytics service.

**Question:** What must be assessed?

**Hint:** Purpose for using search text, need to keep verbatim strings, processing conditions, recipients, linkable IDs, retention, and notices. Consider query-category stats or aggregates if sufficient. Halt out-of-scope capture and inspect transferred data when needed.

### Scenario B — Certificate Photo with GPS EXIF

A learner sends a certificate photo; the backend generates a thumbnail yet retains the raw file and location metadata unneeded for verification.

**Question:** What requirements belong in the upload pipeline?

**Hint:** Purpose limits, stripping unneeded metadata, access permissions on raw/thumbnail files, scanner controls, retention, logs, and destinations. Never assume removing EXIF addresses bystanders visible in the photo.

### Scenario C — API Error Logs Full Body

An API needs only lesson ID and completion status; when the client sends `health_note`, validation rejects it yet APM logs the entire JSON.

**Question:** What remains uncontrolled?

**Hint:** Out-of-contract data entered observability. Inspect middleware/APM, log pipelines, permissions, vendors, retention, and remediation of already-logged data, plus error tests.

### Scenario D — Session Replay Before Submit

On a support page, a learner types private info and deletes it before submitting. Replay still recorded the text.

**Question:** Why can't you rely on "the user didn't submit"?

**Hint:** Replay captures before submission. Mask/block proper areas, disable replay where needed, test dynamic DOMs, and check data already sent to the vendor.

### Scenario E — Excess Import Fields

An affiliated school sends a learner enrollment CSV. Alongside class code and email, the file has family situation notes.

**Question:** Can the organization keep them simply because the source sent them?

**Hint:** Never assume so. Check school contract, purpose, obligations, and provenance; drop/quarantine excess data per policy, avoid logging values, and handle created copies.

### Scenario F — Chatbot Logs All Conversations

A study-support chatbot sends full transcripts and attachments to a model vendor while storing them long-term in an internal training store.

**Question:** Which conditions must be reviewed before designing?

**Hint:** Purpose per activity, input data and third parties, permissions, vendors, retention, training reuse, inferred data, transparency, minimization, and PIA/DPIA where appropriate.

### Scenario G — URL Contains Token

A data-export download link puts a long-lived token and user email in the query string. URLs land in CDN logs.

**Question:** How to remediate?

**Hint:** Keep emails/unneeded secrets out of URLs; control tokens, scope, expiry, permissions, logging, and destinations. If already logged, assess risk and handle recorded data.

### Scenario H — Auto-Analytics Before Choice

An app initializes an optional SDK before loading consent state in a context where that purpose requires valid consent.

**Question:** Is fixing only the UI enough?

**Hint:** No. Enforce pre-collection/transfer gating on both client and server, handle unknown states, retries/background jobs, and test across app versions.

### Scenario I — Free Text in Assignments

An instructor asks learners to detail personal experiences to evaluate writing skills. Some share private or family details.

**Question:** How can risk be reduced before collecting assignments?

**Hint:** Review pedagogical purpose, fictional-scenario prompts, limiting sensitive topics, learner notices, access/recipients, retention, and children's context under applicable law.

### Scenario J — Backup Resurrects Remediated Data

An out-of-scope sensitive record was deleted from the main store, yet after recovery the system re-syncs the old record to the warehouse.

**Question:** What remediation piece was missing?

**Hint:** Replay/restore guards, deletion/restriction state tracking, backup tests, lineage, and consumer checks. Never stop at confirming only the initial delete.

### Scenario K — APM Provider Enables Body Capture

After an APM upgrade, new config logs request bodies on some support endpoints. No business code changed.

**Question:** Should a privacy review be opened?

**Hint:** Yes—collection paths and recipients changed. Inspect config, payloads, generated records, recipients, and risk response; never assume "unchanged product code means unchanged data."

### Scenario L — User Emails ID Docs to General Support Mailbox

Someone asks about certificate eligibility and attaches full ID photos to the general support mailbox.

**Question:** How should Support handle this?

**Hint:** Do not forward images around "for advice" or reuse for other verifications; classify purpose, guide to proper channels, and handle received records/files per policy, retention, or applicable duties.

## 38. Self-Check Questions

**Q1.** Does removing name and email from an event prove no personal data remains?

*Hint:* No. Stable IDs, timestamps, behavior, metadata, or auxiliary sources can still identify/link.

**Q2.** Does a user voluntarily typing sensitive data into a support box let the organization freely train AI on it?

*Hint:* No. Purpose, conditions, notices, recipients, minimization, and rights must be separately assessed for that activity.

**Q3.** Why is filtering data in the warehouse not source prevention?

*Hint:* Data was already collected, transmitted, logged, and received by prior systems.

**Q4.** Is a session replay SDK masking only after form submit enough?

*Hint:* No. Replay can capture while typing, editing, or deleting prior to submission.

**Q5.** Why is an allowlist insufficient for a free-text field?

*Hint:* The field name is permitted, yet its value can hold unpredictable out-of-purpose info.

**Q6.** When API validation rejects an out-of-contract field yet logs the raw value, what happens?

*Hint:* Data is still processed and stored in logs. Inspect error paths and middleware.

**Q7.** Why can an EXIF-stripped image still be sensitive?

*Hint:* Visible content, bystanders, filenames, or thumbnails can still reveal info.

**Q8.** Must every piece of sensitive data provided by a user be deleted immediately?

*Hint:* No blanket conclusion. Valid needs/conditions or retention obligations may exist; classify, restrict, and decide under applicable law.

**Q9.** How must data already sent to a vendor be handled when scope drift is found?

*Hint:* Identify flow, scope, and accountability; verify obligations and remediation outcomes with the recipient; never assume local deletion suffices.

**Q10.** Why must restore and retry be tested?

*Hint:* Deleted/restricted data or previously mis-sent data can reappear upon replay/recovery.

**Q11.** If optional analytics requires consent, can an unloaded state default to consented?

*Hint:* Never infer consent from an unknown state. Enforce assessed and tested default rules.

**Q12.** A PIA states body logging will be turned off. Is that enough to mark the control passed?

*Hint:* No. Real configs, normal/error path tests, and post-deployment evidence are required.

## 39. Pre-Release Control Checklist

### 39.1. Input Design and Data Scope

- [ ] Purposes clearly described; every field, event, and source has a necessity rationale.
- [ ] Sensitive data evaluated **by context and applicable law**, not just column names.
- [ ] Alternatives to not collect, collect less, or compute at source compared.
- [ ] Forms do not encourage providing out-of-purpose private info.
- [ ] Free text, search, chat, and assignments have appropriate safeguards.
- [ ] Uploads address metadata, filenames, thumbnails, previews, indexes, and copies.
- [ ] Auth secrets or unneeded sensitive info excluded from URLs.
- [ ] Children, third-party data, and representatives reviewed where relevant.

### 39.2. Systems, SDKs, and Logs

- [ ] APIs, events, and schemas have allowlists plus owners/purpose scope.
- [ ] Out-of-contract fields never auto-saved, emitted as events, or echoed in errors.
- [ ] Browser/mobile analytics do not auto-capture out-of-purpose typed text.
- [ ] Session replay restricted or masked appropriately, including pre-submit.
- [ ] Crash reporters/APM/proxies do not log unneeded bodies, headers, or secrets.
- [ ] Queues, DLQs, CDC, warehouse, caches, indexes, and backups included in data flows.
- [ ] AI/LLMs receive only needed fields/docs, restricting prompt logging, outputs, and recipients.
- [ ] Vendors/SDKs verified for payloads, configs, processing regions, permissions, and retention.
- [ ] Dev/staging/CI receive no production data outside assessed conditions.
- [ ] Alerts trigger when schemas, SDKs, or consumers introduce new fields/paths.

### 39.3. Rights, Transparency, and Lifecycle

- [ ] Notices and contextual info match actual processing flows.
- [ ] Consent/choices, where applicable, enforced at relevant processing points.
- [ ] Out-of-scope data never kept "for later use."
- [ ] Retention and disposition cover source data, copies, logs, files, vendors, and inferred data.
- [ ] Ability to locate exact subject data for access, rectification, erasure, or restriction.
- [ ] Dedicated handling for evidence/retention exceptions per proper decisions.
- [ ] PIA/DPIA or risk screening performed when needed.
- [ ] Pending approvals clearly flagged—never treated as passed.

### 39.4. Testing and Operations

- [ ] **Synthetic** canary tests run—never real secrets or real personal data.
- [ ] Tested pre-submit, validation errors, 5xx, crashes, offline, retries, and backfills.
- [ ] Tested cross-user access, exports, caches, and inferred outputs.
- [ ] Tested SDK upgrades, DOM/component changes, and feature flag configs.
- [ ] Runbook exists to halt capture/mitigate impact if unintended data is detected.
- [ ] Runbook traces sources, copies, recipients, and assesses obligations.
- [ ] Sensitive values never copied into tickets/chat/alerts during investigations.
- [ ] Erasure/restriction and restore tests confirm out-of-scope data does not resurrect.
- [ ] Owners, test evidence, and post-release review schedules assigned.
- [ ] Closure based on **actual live systems**, not documentation checkboxes alone.

## 40. Summary

**Preventing unintended capture of sensitive data** is a design and operational discipline: **collect, receive, generate, transmit, and store only data genuinely needed for an assessed purpose**, while blocking hidden entry paths through free-text forms, URLs, uploads, SDKs, session replay, crash/APM tools, logs, queues, AI, third parties, and test environments.

When unneeded data enters the system, **determine scope, curb propagation, assess impact, execute approved remediation, and verify across every copy and recipient**. Filtering in a warehouse, masking in UI, or deleting from the primary database alone does not prove complete remediation.

In **SECURITY_DATA_PROTECTION_PRIVACY**, this directly operationalizes **Privacy by Design and data minimization** across the personal data lifecycle: **define purpose before collecting, reduce capture before securing, stay transparent to users, limit sharing/retention, support subject rights, and reassess risks when systems change**.

**Conclusion:** Trustworthiness does not come from claiming "we don't accidentally collect sensitive data," but from **explainable design, source-point controls, tested unexpected paths, and verified remediation when mistakes happen**.
