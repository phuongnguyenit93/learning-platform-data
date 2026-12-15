# Selecting Truly Necessary Data Fields

> **Chapter:** Data Minimization  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the personal data lifecycle: purpose specification, reduced collection, transparency, data subject rights, Privacy by Design, sharing, retention, deletion, and privacy impact assessments.  
> **Audience:** Product Managers, Business Analysts, UX, Backend/Frontend/Data Engineers, Security, QA, and Legal/Privacy.  
> **Practical Deliverables:** Per-field decision matrix, minimal form/API design, and a test suite verifying that the system collects only what is needed for the specified purpose.

## 1. The Problem: What Does One Excess Data Field Drag Along?

A workshop registration app requires an email to send tickets, yet also mandates entering date of birth, home address, phone number, job title, and company. The product team's rationale is: "Having more information makes analytics and marketing easier later."

Every added field creates a chain of work and risk: UI design; explaining the purpose; storage and access control; transmitting over APIs or to vendors; locating it when an individual exercises rights; setting retention periods; and deleting it from primary stores, logs, secondary systems, and copies. Information that serves no current purpose forces users to disclose more, while the organization must protect more and faces greater potential for out-of-scope processing.

**Data minimization** is the principle of limiting processed personal data to what is **adequate, relevant, and necessary for a specific purpose**. This principle does not mean "never process personal data" or "always pick the fewest bytes"; the goal is to process enough data to fulfill a defined purpose and meet applicable requirements while eliminating excess or overly granular parts.

To select data fields, the core question is not **"Is this field useful?"**, but rather:

> **"If we do not collect this field, what specific purpose cannot be achieved, or what valid requirement cannot be met? Is there a less-data approach to achieve the same purpose?"**

For example: sending a ticket via email requires a suitable email address. Requiring a phone number merely to "have another contact channel" is insufficient to prove necessity if the current workflow does not send SMS, make calls, or have another defined need. However, if the attendee **actively chooses** to receive the ticket via SMS, the phone number may be needed for that separate purpose; the team must still verify processing conditions and corresponding notices.

### What Will You Be Able to Do After This Lesson?

1. Translate a business purpose into a list of data fields genuinely needed for each operation.
2. Distinguish **required for purpose**, **conditionally required**, **optional for a separate purpose**, and **not justified**.
3. Substantiate decisions using alternatives, necessary granularity, affected subjects, risks, and tests.
4. Detect fields collected "silently" via APIs, SDKs, logs, attachments, and vendors.
5. Embed minimization into form designs, schemas, pipelines, sharing, retention, and deletion.
6. Author a field–purpose matrix for joint review by Product, Engineering, Security, and Legal/Privacy.

## 2. Distinguishing "Necessary," "Useful," and "Collectible"

Not all data yielding business value is necessary for a specific purpose. Information useful for future analytics may be irrelevant to the current feature; to use it, the team must define **another purpose**, separately assess necessity, and meet applicable processing conditions.

| Scenario | Right Mindset When Selecting Fields |
|---|---|
| Cannot send ticket by email without email | Email may be necessary for sending tickets, but cannot be used for other purposes on that basis alone. |
| User can enter a display name so check-in staff can call them easily | Verify whether a name is truly needed or if a ticket code suffices; do not automatically make this field required. |
| Phone number "just in case we need to contact them" | Purpose is not clear enough; do not collect by default solely for potential future use. |
| Home address "to analyze where attendees come from" | Check whether low-granularity region or non-identifying statistics suffice. |
| Full date of birth to verify being above an age threshold | Consider verifying only the age condition or recording eligibility status; cases requiring strict proof must be assessed separately. |
| Device identifier for anti-abuse | Must prove risk scenario, identifiability level, retention, and less-data options; does not imply permission to track all behavior. |
| Logging full payload for debugging | May contain emails, tokens, addresses, and sensitive data; prefer request IDs, error codes, technical metrics, or masked data. |
| Field already exists in legacy system | Existence of a field does not prove current necessity; review and reduce collection in new changes. |

### Four Data Field Decision Categories

| Label | Definition Used in Design | Recommended Implementation |
|---|---|---|
| **Required for purpose** | Without this field, the specific feature or valid requirement cannot be met with an appropriate less-data alternative. | Required only in flows with the matching purpose; provide clear explanation and bounds. |
| **Conditionally required** | Needed only when a business condition or user choice occurs. | Ask for the field at the right time, only when that feature branch is chosen. |
| **Optional for separate purpose** | Not needed for the primary feature; may serve a separately assessed secondary purpose. | Do not force entry to use the primary feature; design UX/conditions per applicable law. |
| **Not justified** | No specific purpose yet, or a suitable less-data alternative exists. | Exclude from forms, APIs, events, schemas, or integrations. |

This is a **technical classification for discussion**, not a label determining legal basis. A field marked "required" for a purpose may still be rejected from implementation if the purpose or processing conditions fail to meet applicable regulations.

## 3. How Does Minimization Relate to Other Principles?

**Purpose limitation:** First you must know **what the data is used for**. If the purpose is vague, you cannot accurately determine which fields are needed.

**Transparency:** Once fields are chosen, you must explain which purposes the data is processed for, under applicable regulations. A minimal form that silently collects extra info via SDKs still fails transparency requirements.

**Privacy by Design / Privacy by Default:** Decisions to collect less data must appear in UIs, API contracts, SDK configurations, internal flows, and operational environments. By default, collect only the data necessary for the action the user is choosing.

**Storage limitation:** Collecting the right fields yet retaining them indefinitely still creates risk. Data minimization focuses on **the data and granularity to process**; storage limitation/retention focuses on **how long to keep it**. Both complement one another.

**Security:** Encryption, authentication, and access control help protect data authorized for processing. They do not turn an unnecessary field into a necessary one. Information never collected in the first place cannot be leaked from the organization's stores due to having collected that field.

**Data subject rights:** Less data can reduce the scope to search, provide, rectify, or erase; however, processes supporting applicable rights must still be designed, including where copies or processors exist.

**Privacy impact assessment:** When considering data types, granularity, or linkability, weigh consequences for people. Some fields are particularly sensitive, or combinations of fields create high inference power even if each field appears ordinary on its own.

## 4. Seven Tests to Decide If a Field Is Truly Necessary

Put **each proposed field** through the following tests, per purpose. Do not rely on a simple total score to automatically conclude "approved to collect"; record the rationale and approver.

### Test 1 — Is the Purpose Defined Specifically Enough?

Write the purpose as a verifiable action and outcome. "Increase engagement" is insufficient to select fields; "send schedule changes to the contact channel the user selected" is clearer. If the purpose is unclear, **halt adding the field** and clarify the requirement.

### Test 2 — Without the Field, Which Outcome Fails?

Propose a concrete test operation. "Without email, we cannot send the ticket via email" is a testable hypothesis. "Having a phone number provides better customer care" is a generic benefit; real scenarios and likelihood of need must be determined.

### Test 3 — Is There a Less-Data Alternative?

Try dropping the field, using aggregated data, boolean flags, value ranges, one-time codes, on-device processing, or requesting at the moment of need. Compare across **functionality, reliability, implementation cost, risk, and feasibility**, rather than blindly picking the lowest-data option regardless of purpose.

### Test 4 — What Precision and Granularity Are Required?

When only needing to know whether a user falls within an eligible age group, full day/month/year of birth may exceed the need. When only needing attendance statistics by province, detailed home addresses may be unneeded. Evaluate significant digits, time/location precision, sampling frequency, and historical span.

### Test 5 — Can Collection Be Deferred Until the Right Moment?

No need to ask for a shipping address while the user browses a product catalog if the address is only needed when placing a delivery order. No need to collect referral nominee details before the user selects the referral feature. **Just-in-time collection** avoids accumulating data that serves no transaction.

### Test 6 — Who Does This Field Affect and What Can It Link To?

Examine whose data it is: account creator, someone registered on behalf of another, people in photos, unauthenticated guests, children, or employees. A session ID combined with location and time can form an indirect identifying profile; removing names from events is not enough to claim anonymity.

### Test 7 — If Collected, What Are the Usage Limits and Lifecycle?

Identify sources, recipients, access control, purpose, retention limit, and deletion method; verify whether SDKs, backends, or logs silently collect extra data. Legal/Privacy must verify legal bases and processing conditions under applicable rules. If key details remain unclear, mark **unverified** with an assigned owner and completion criteria.

### Evidence-Backed Decision Matrix

| Field | Specific Purpose | What Happens Without It? | Less-Data Alternative | Decision | Evidence / Open Items |
|---|---|---|---|---|---|
| Ticket recipient email | Send ticket via email | Cannot send to recipient address | Ticket link in account if another flow chosen | Required in email flow | Feature flow, API schema; review email sender |
| Phone number | Send ticket via email | No impact | Do not collect; ask only if SMS selected | Not justified in email flow | No calling scenario defined |
| Full date of birth | Verify user is in eligible age group | Other verification methods may exist | Age-threshold check, eligibility flag | Pending choice | Verify age requirement and evidence to retain |
| Session ID for stats | Count form completions | May miss certain session-level metrics | Aggregate counter, short-lived session | Conditionally required if justified | Test measuring with less identifying metrics |

Do not mark fields "required" out of engineering habit. Decisions must reflect **a specific purpose and tested scenario**, not apply by default to every user or every flow.

## 5. Eight-Step Process for Field Selection Before Implementation

### Step 1 — Lock Feature Scope and Purposes

Product/Business Analyst writes the user outcome to achieve, separating primary and secondary purposes. For instance, "register to receive a ticket" and "receive newsletters for other events" are two activities that may require different conditions and data. Each purpose gets an ID and an owner.

**Output:** purpose statement and list of testable outcomes.

### Step 2 — Map User Journey and Minimal Data

Walk through each step: start, data entry, submission, receiving result, support, account closure / end of need. At each step ask: "What information is needed to move to the next step?". Do not copy an old form verbatim as the default blueprint.

**Output:** UX flow and initial field set with collection timing.

### Step 3 — Classify Fields Using the Four Labels

For each purpose, mark required, conditionally required, optional for separate purpose, or not justified. A single field can carry different labels across flows: phone may be unneeded for email ticket delivery yet needed if the user picks SMS ticket delivery.

**Output:** field–purpose matrix and dependency notes.

### Step 4 — Test Less-Data Alternatives

Product, UX, and Engineering test removing fields, lowering granularity, using threshold checks, aggregation, local processing, or just-in-time entry. Measure impact on feature completion and reliability. If a less-data alternative fails verified requirements, record the evidence instead of dropping it unconditionally.

**Output:** selected option, rejected options, and rationale.

### Step 5 — Review Subjects, Legal Conditions, and Risks

Legal/Privacy verifies legal bases/processing conditions, notices, rights, special requirements, and PIA/DPIA needs where appropriate. Security assesses exposure, re-identification, unauthorized access, inference, and vendors. Do not use "it's encrypted" to replace a necessity decision.

**Output:** conclusions or open conditions with assigned owners.

### Step 6 — Turn Decisions into Data Contracts

Engineering restricts forms, APIs, schemas, events, logs, pipelines, recipients, and access permissions. Fields not belonging to the current purpose must be absent wherever they might arise. For conditional fields, the backend must verify the business condition rather than relying solely on the frontend showing/hiding inputs.

**Output:** field contract, permitted data across each boundary, and processing configurations.

### Step 7 — Negative Testing: Prove Excess Fields Are **Not** Collected

QA must not only test "registration succeeds." Capture network requests, inspect logs, analytics events, queues, third-party APIs, secondary store data, and behavior when toggling secondary features. Try sending excess fields directly to the API; the backend must reject or ignore them per the decided contract, not silently save them because the client sent them.

**Output:** test cases, results, and redacted evidence.

### Step 8 — Record Decisions and Control Changes

Store the matrix, owner, review date, and triggers: new features, new purposes, added fields, SDKs, inference models, vendors, or retention requirements. When a team wants to "collect a bit extra for convenience later," reopen tests 1–7 before implementing.

**Output:** decision record referenced in feature briefs, data inventory, and release checklists.

~~~mermaid
flowchart TD
    A["Specific purpose and users"] --> B["Journey, proposed data"]
    B --> C["Per-field / purpose matrix"]
    C --> D["Test dropping fields, lowering detail,<br/>just-in-time collection, aggregation"]
    D --> E["Legal / Privacy + Security<br/>review conditions and risks"]
    E --> F{"Is field truly necessary<br/>and compliant?"}
    F -->|"No / unclear"| G["Drop field, substitute approach,<br/>or clarify open items"]
    G --> C
    F -->|"Yes"| H["Design form, API, events,<br/>permissions, and retention"]
    H --> I["QA tests disallowed fields too"]
    I --> J["Release and review on change"]
~~~

## 6. End-to-End Example: Designing a Workshop Registration Form

**Requirement:** Users register to attend, receive tickets via email, and staff scan ticket codes at the gate. Organizers want to know registration counts per session and plan to promote future events.

### 6.1. Split Purposes Before Selecting Fields

| Purpose ID | Activity | Outcome Needed | Data Reduction Question |
|---|---|---|---|
| P-TICKET | Generate and send ticket | Registrant receives a valid ticket code | Is full name needed or just ticket code + delivery channel? |
| P-CHECKIN | Confirm gate entry | Ticket is validated and not used beyond scope | Can a random token be used instead of direct identifiers? |
| P-METRIC | Registration statistics | Know total completions per step | Are per-person logs needed or aggregated event counts? |
| P-NEWS | Future event info | Send updates to eligible recipients | How must this purpose and its conditions be separated? |
| P-SECURITY | Abuse prevention | Detect automated signups and anomalous access | What info collected/kept is proportionate to the risk? |

### 6.2. Per-Field Decisions

| Candidate Field | P-TICKET / P-CHECKIN | Secondary Purpose | Minimization Option | Decision in Example |
|---|---|---|---|---|
| **Email** | Used to send ticket via email | May relate to P-NEWS but do not merge automatically | Provide only to ticket delivery system; do not send to analytics | Required for email ticket delivery flow |
| **Random ticket code** | Used for check-in | Not needed for marketing | Expiring random token; do not embed email in URL | Required by ticket-scanning design |
| **Full name** | Not necessarily needed if checking in by code | May serve other personalized experiences | Do not collect, or allow display name when genuinely needed | Needs verification; not required by default |
| **Phone number** | Not needed in email delivery flow | May be needed if SMS chosen | Ask only when user selects SMS channel | Not collected in default flow |
| **Date of birth** | Not needed for non-age-restricted workshop | No specified purpose | Exclude from forms or events | Do not collect |
| **Home address** | No physical ticket shipping step | May be proposed for marketing | If only regional stats needed, consider low-granularity region selection | Do not collect full address |
| **Company / job title** | Not needed for tickets as described | May serve business networking if separate feature exists | Ask only in opt-in feature; verify need | Not collected by default |
| **Registration timestamp** | May be needed for deduplication/transaction checks | Can be used for statistics | Retain only appropriate precision and duration | Conditional; evaluate actual need |
| **IP / device** | Not needed strictly for sending tickets | May relate to P-SECURITY | Do not log raw payloads; limit detail, access, and retention | Assess separately for system protection purpose |
| **Newsletter preference** | Not needed to send tickets | May manage a separate purpose | Do not pre-check; record only status needed to evidence choice where applicable | Separate from P-TICKET, verify applicable rules |

**Note:** This table is an **illustrative design**, not a conclusion on legal bases, retention periods, or mandatory fields for every workshop. Workshops with age verification, special meals, or material shipping may have different purposes and fields; each new field must be evaluated separately. In particular, collecting info about accommodation needs or health may require additional consideration of sensitivity and how to arrange support with minimal data.

### 6.3. Illustrating the Minimized Data Flow

~~~mermaid
flowchart LR
    U["Registrant"] --> F["Form: email + genuinely<br/>needed choices"]
    F --> API["Field-restricted API"]
    API --> DB[("Registration + ticket code")]
    API --> Q["Ticket delivery queue<br/>delivery fields only"]
    Q --> M["Email provider"]
    API --> C["Stats counter<br/>low identifiability"]
    DB --> CK["Ticket scanning"]
    API --> L["Technical logs<br/>reduced payload"]
~~~

The diagram reminds us that **not collecting on the form** is insufficient: an SDK might send IP addresses, device IDs, and detailed events; a log might capture full requests; or an email provider might retain data beyond the intended lifecycle. You must inspect the **actual data set passing through each branch**.

### 6.4. Registering on Behalf of Someone Else

A registrant may enter a colleague's email so they receive a ticket. In that case, the ticket recipient is another data subject, even without interacting with the form. You must consider transparency notice, handling requests, and appropriately scoped access under applicable rules. Do not solve this by demanding the recipient's date of birth or national ID unless necessity is proven.

## 7. Data Reduction Techniques Across System Layers

### 7.1. Frontend and UX

**Ask only when needed**, following the user's chosen action. If shipping happens only after ordering, ask for the address when selecting shipping; if a feature needs a phone number for SMS, show the field after selecting SMS. Briefly explain why the field is needed, distinguish required/optional clearly; avoid dark patterns that pressure users into providing info for secondary purposes.

Do not treat **hiding fields on a form** as sufficient. Autocomplete, analytics, SDKs, file uploads, and automatic requests can still collect data. Minimal forms must be paired with minimal APIs and collection configurations.

### 7.2. API and Backend

Design schemas per feature, enforce input field **allowlists**; validate lengths and formats; reject out-of-contract data or ignore it consistently with test coverage. Do not store entire JSON objects from clients "just in case" if they contain unverified fields. When using auto-mapping libraries, ensure disallowed client fields cannot flow into storage models.

**Illustrative TypeScript example** limiting payload for the email ticket flow:

~~~typescript
type TicketRegistrationInput = {
  email: string;
  eventId: string;
};

function parseTicketRegistration(body: unknown): TicketRegistrationInput {
  if (typeof body !== "object" || body === null || Array.isArray(body)) {
    throw new Error("Invalid request");
  }

  const input = body as Record<string, unknown>;
  const permitted = new Set(["email", "eventId"]);
  for (const field of Object.keys(input)) {
    if (!permitted.has(field)) {
      throw new Error("Unexpected field");
    }
  }

  if (typeof input.email !== "string" || typeof input.eventId !== "string") {
    throw new Error("Invalid input");
  }

  // Illustrative allowlist; production also needs value/length validation,
  // authorization, anti-abuse, and safe error handling.
  return { email: input.email, eventId: input.eventId };
}
~~~

This snippet demonstrates only one minimization idea **for the registration purpose**. It is incomplete for direct production use and cannot prove legal basis. For instance, storing the email, passing it to the mail sender, and log data must still be reviewed independently.

### 7.3. Databases and Data Models

Do not create personal data columns for potential convenience. For multi-purpose data, understand the mapping between datasets and the **purpose register**; restrict permissions by function and organize derived data appropriately. Do not build a centralized identified profile of all users just for reporting if some functions can run on aggregated data or short-lived IDs.

### 7.4. Analytics, SDKs, and Telemetry

Control the **catalog of allowed events**, attributes, precision, frequency, and retention. Check attributes automatically added by SDKs, not just fields manually populated by developers. If only completion rates are needed, evaluate per-step counting instead of storing every account's full behavioral stream.

Instead of:

~~~json
{
  "event": "registration_step_completed",
  "email": "alice@example.test",
  "full_name": "Test User",
  "phone": "+0000000000",
  "address": "Example address",
  "step": 2
}
~~~

consider an event with lower-data attributes:

~~~json
{
  "event": "registration_step_completed",
  "step": 2,
  "event_version": 1
}
~~~

**Do not automatically conclude the second event is anonymous**: SDKs, timestamps, IPs, cookies, or other join tables can still identify individuals. You must inspect the entire live flow, configuration, and linkability.

### 7.5. Logs, Monitoring, and Operational Support

Prefer error codes, request IDs, and technical metrics over logging full bodies, tokens, ID photos, or profile data. Establish redaction policies, log viewing permissions, and appropriate retention periods. In support tickets, staff should not copy full customer data into notes or attachments by default; create permission-scoped links to information where appropriate.

### 7.6. Data Pipelines, BI, Reporting, and AI

Provide data jobs with **only the right fields and granularity**. If needing registration counts by region, consider regional buckets instead of exact addresses; if needing to train models, separately define the purpose, data sources, scope, rights, retention, and risks of inference or memorization of personal data. Reducing identifiability, filtering datasets, and computing aggregates lower risk but **do not automatically guarantee anonymity or lawfulness**.

### 7.7. Third-Party Sharing

Verify outbound fields per purpose and per vendor. Transactional email services typically need the recipient address, message content, and ticket code—not date of birth, home address, or purchase history by default. Restrict API payloads and access rights, check subprocessors, how the vendor uses, retains/deletes data, and transfer conditions where relevant.

## 8. Reducing Granularity: Not Just Deleting Columns

Some problems truly need a **category of information**, yet do not need its full value. Choose the minimum granularity sufficient for the feature.

| Actual Need | Overly Granular Data | Lower-Data Option to Evaluate |
|---|---|---|
| Check user is above age threshold | Full day/month/year of birth | Eligibility flag or age band; check verification rules under applicable law |
| Display local weather | Continuous, high-precision GPS | City/region or on-demand location lookup |
| Measure attendance by area | Home address down to apartment number | District/province or sufficiently large area bucket |
| Track errors by device | Persistent device ID and long history | Device family / short-lived session, aggregate metrics |
| Track form completion rate | Full clickstream tied to account | Step counts or group completion rate |
| Validate ticket | Email embedded in QR code | Random ticket code, limited validity and usage rights |
| Categorize support needs | Full personal history | Issue category or data relevant to the active ticket |
| Program performance report | Detailed list of every individual | Sufficiently large group figures, with re-identification checks |

### Frequently Useful Techniques

- **Drop fields:** Do not collect data without a proven purpose.
- **Situational collection:** Ask only in the feature branch that uses the data.
- **Limit precision:** Age bands, broad regions, rounded timestamps when sufficient for the purpose.
- **Limit frequency:** Do not record location or events continuously if capturing at the moment of action suffices.
- **Aggregation:** Use counts and percentages instead of individual-level records whenever possible.
- **Local processing:** Perform calculations on-device rather than sending raw data to servers, if aligned with architecture and purpose.
- **Surrogate codes / pseudonyms:** Reduce exposure of direct identifiers while managing mapping keys and re-linking risk.
- **Recipient minimization:** Pass only fields needed for the recipient's operation, not the whole business record.

**Important limitation:** Pseudonyms and aggregation do not guarantee anonymity. In some situations, overly coarse data can render a feature insufficiently accurate, fail obligations, or cause erroneous decisions. Good decisions require **evaluating actual needs and consequences**, not merely aiming to reduce field counts.

## 9. Edge Cases Requiring Careful Assessment

### 9.1. Proof of Age or Eligibility

If a service only needs to know whether an individual belongs to an eligible group, do not store ID photos or full dates of birth by default. However, some services may need strict verification and proof retention under applicable rules. In those cases, document the justification, alternatives, and limits on permissions, recipients, and retention.

### 9.2. Anti-Fraud and Security

Account protection purposes may require login signals, IPs, or device data in some scenarios. However, the phrase "for security" is not a license to collect every field or track individuals endlessly. Evaluate specific risks, lower-data detection alternatives, access controls, and separate retention.

### 9.3. Children and Sensitive Data

Data about health, biometrics, precise location, children's learning records, or other sensitive categories can create high impact. Reducing collection is not just dropping unused fields, but also examining **precision, inferred content, who can access it, linkability, and affected individuals' rights**. Legal/Privacy must verify additional obligations under applicable frameworks.

### 9.4. One Field Serving Multiple Purposes

An email may simultaneously relate to login, sending invoices, transactional notices, and opt-in newsletters. The same field name does not mean all activities share the same conditions, retention, recipients, or rights enforcement mechanisms. Record field–purpose links and separate secondary processing when needed.

### 9.5. Collecting Data About Others

In orders placed for someone else, the recipient's name/address may be needed for delivery, yet not necessarily for analytics or advertising features. The person entering the info does not automatically override the rights and interests of the person the data reflects. Identify indirect sources, appropriate transparency channels, and limit info returned to the buyer.

### 9.6. "We Already Collect Very Little, So We Can Keep It Forever"

No. Keeping only necessary fields at collection time **does not replace** defining retention periods, deletion, anonymization where appropriate, and limiting ongoing use. The same dataset may exist in backups, logs, caches, and vendors; field reduction and retention controls must operate together.

### 9.7. Mandatory Retention Rules for Certain Information

Some information is needed for specific obligations or valid disputes; do not delete or omit it if missing data causes the organization to fail a verified obligation. However, clearly document **which obligation, data type, scope, duration, and authorized decision-maker**, rather than using "the law requires it" as a blanket excuse for every field.

## 10. Field Minimization Decision Template

The template below is a technical document for team coordination. It does not replace reviewing legal bases, notices, retention, or PIA/DPIA when required by applicable law.

~~~yaml
feature: "Workshop registration and email ticket delivery"
feature_owner: "Event Product"
purpose_id: "P-TICKET"
purpose: "Generate ticket code and send confirmation to recipient email address"
subject_groups:
  - "Ticket recipient"
  - "Proxy registrant if related data exists"
fields:
  - name: "email"
    decision: "required_for_purpose"
    reason: "Send ticket via chosen email channel"
    alternative_considered: "Ticket link in account for another flow"
    collect_at: "Ticket registration"
    recipients: ["Transactional email provider"]
  - name: "ticket_token"
    decision: "required_for_purpose"
    reason: "Validate ticket upon attendance"
    alternative_considered: "No equivalent alternative found in ticket-scanning flow"
    collect_at: "Generated after registration"
    recipients: ["Check-in service"]
  - name: "phone"
    decision: "not_justified"
    reason: "Current flow does not send SMS or make phone calls"
    collect_at: "never_for_this_purpose"
  - name: "date_of_birth"
    decision: "not_justified"
    reason: "Sample event has no age requirement"
    collect_at: "never_for_this_purpose"
  - name: "display_name"
    decision: "pending"
    reason: "Need to verify check-in requirement by name"
    alternative_considered: "Use ticket code only"
legal_privacy_review:
  status: "pending"
  owner: "Legal/Privacy"
security_review:
  concerns: ["API payload", "Log", "Permissions", "Recipients"]
retention:
  policy: "pending_approval"
  verify_copies: ["primary", "queue", "log", "backup", "vendor"]
tests:
  - "API rejects phone and date_of_birth fields in email flow"
  - "Ticket delivery service receives only permitted fields"
  - "Analytics does not automatically receive email or form contents"
  - "Inspect data in logs, copies, and vendors"
review_triggers:
  - "new_feature"
  - "new_purpose"
  - "new_field"
  - "new_sdk_or_vendor"
  - "retention_change"
~~~

For the document to have value, link it to **purposes, API schemas, flow diagrams, data inventory, notices, retention policies, and test cases**. "Pending" items need owners and completion milestones before corresponding deployment decisions. The document should not contain real personal data values, secrets, or tokens.

## 11. Testing Field Selection in Real Systems

### 11.1. Business-Flow Tests

Have a user register for a ticket using only the selected fields; verify the feature completes and does not demand fields "as backup." Test branches such as SMS delivery, proxy registration, and age-restricted events; conditional fields are collected only when the condition actually occurs.

### 11.2. Out-of-Scope Field Tests

Send payloads directly to the API containing unapproved extra fields. Verify the backend rejects or refuses to silently store them outside the design. Inspect schemas, databases, queues, analytics events, and secondary records to detect stray data.

### 11.3. Auto-Generated Data Tests

Inspect live requests with SDKs enabled/disabled; examine headers, cookies, query strings, event properties, and logs. Check for device identifiers, IPs, URLs containing tokens, phone numbers, emails, and fields auto-attached by tools. If a tool does not allow stripping excess fields, evaluate alternative integration options or adjust purpose/conditions per assessment.

### 11.4. Recipient and Access Permission Tests

Verify vendors receive only permitted fields; internal accounts access only what is needed for their tasks; export and dashboard flows do not recreate excessive personal info. A vendor holding security certifications does not replace verifying actual field payloads.

### 11.5. Lifecycle Tests

When data's purpose ends and expiration conditions are met, check primary stores, indexes, caches, exported files, analytics tools, vendors, and backup policies. Retention is a related obligation requiring separate testing even when forms have been minimized.

| Test Case | Simulated Input Data | Observed Outcome Needed |
|---|---|---|
| Standard email registration | email + eventId | Ticket completes; only contracted fields are written/sent |
| Attempt injecting extra phone | email + eventId + phone | API rejects or handles per strict contract; phone not stored |
| Secondary purpose disabled | Register without opting into newsletter | Email not automatically sent to marketing channel |
| Analytics SDK enabled | Walk through form steps with test account | Payload lacks disallowed fields; check SDK auto-collected metadata too |
| Low-privilege staff role | Try opening data outside assigned task | Restricted per designed policy |
| Valid rectification/erasure request | Simulated account and registration | Locate exact data, protect others, process relevant places per conditions |
| API version change | Client attempts sending new field | Detect drift, update assessment before adding data |

Test cases should use synthetic/simulated data. Test logs and request captures themselves can contain information requiring protection; store only minimal controlled evidence.

## 12. Role Coordination and Decision Management

| Role | What to Provide or Verify? |
|---|---|
| **Product/Business Analyst** | Specific purpose and need, which fields cause failure if missing, benefits/alternatives |
| **UX/Design** | Just-in-time experience, clear required/optional distinction, clear field explanations |
| **Engineering/Data** | Forms/APIs/schemas/events contain only approved fields, data flows and copies, aggregation/detail reduction capabilities |
| **Security** | Identification risks, log/SDK info, access permissions, recipient protections, and control evidence |
| **Legal/Privacy** | Legal bases/processing conditions, transparency, subject rights, special data, and impact assessment needs |
| **QA/Operations** | Testing blocked excess fields, monitoring unexpected data, retention, and request handling |

**Typical disagreement:** Product wants to add phone numbers to improve reachability, yet the team lacks an SMS channel or specific support scenario. Instead of approving on speculation, Product documents the scenario, Engineering checks alternatives, Security/Privacy assesses impact, and the team agrees to **drop it from the current release or design a conditional secondary purpose/flow**. Record the decision so the next team does not re-debate from scratch.

## 13. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Collecting fields "for possible future use" | Data accumulates beyond purpose, increasing risk and management cost | Collect only for currently defined and assessed purposes |
| Thinking "optional" means "necessary" | Still collects info lacking clear processing need | Write separate purpose for optional fields; re-evaluate necessity |
| Removing fields only on frontend | Backend, SDK, or logs still collect data | Inspect APIs, event schemas, pipelines, and configs |
| Treating pseudonyms as absolute anonymity | Ignores mapping keys, re-linking capability | Evaluate combined data and identification context |
| Using consent to justify every field | Does not prove purpose or proportionality on its own | Separate legal basis assessment from per-field necessity |
| Logging full requests for debugging | Logs become an uncontrolled personal data store | Log minimal technical metadata; mask sensitive data |
| Collecting full ID documents for age regardless of service | Excessive relative to need in many contexts | Consider threshold/eligibility verification and actual proof requirements |
| Using one schema for every vendor | Shares unnecessary fields with a specific recipient | Create per-purpose/per-recipient field contracts |
| Ignoring inferred data | Can build detailed profiles from a small initial field set | Evaluate model outputs and linkability |
| Minimal form means no retention needed | Necessary data at collection is kept too long | Tie field decisions to lifecycle and deletion mechanisms |

## 14. Scenario Exercises

### Exercise A — Online Learning Account Registration

An app asks for email, full name, full date of birth, phone number, current school, grade, portrait photo, and home address. Stated purposes are creating an account, saving learning progress, and sending schedule notices. The project plans to add group participation and parent progress tracking.

**Requirements:**

1. Separate purposes for account creation, progress saving, notifications, group participation, and parent access.
2. For each field, classify required/conditional/optional/not justified within **each purpose**.
3. Propose a lower-data form for regular learners and a branch needing extra info when genuinely required.
4. State four items to verify when learners are children or represented individuals.
5. Write at least three test cases proving the app and SDKs do not collect out of scope.

**Guidance:** Account and progress can use an internal learner ID plus genuinely needed contact details per design. Full date of birth, photo, and home address are not needed by default to save progress. Parental rights, representation, children's groups, processing conditions, and transparency must be assessed separately; do not assume certain fields are needed for all learners.

### Exercise B — Weather App Wanting to Track Location

An app provides weather forecasts for a user-selected place. Product proposes collecting GPS location every minute and keeping three years of history for more accurate forecasts. Another team wants to use that history for location-based ads.

**Requirements:** Write separate purposes for forecasting and advertising; compare manually selected place, approximate location, and continuous precise location; propose precision, collection timing, and retention per purpose; identify risks when combining location data with device IDs.

**Guidance:** Location forecasting may need only a selected area or on-demand location query. Continuous tracking and long history retention require further justification; advertising is a separate purpose needing independent condition review, rather than assuming collected data can be reused.

### Exercise C — Payment API and Logging

An order API accepts buyer name, email, shipping address, phone number, payment data, and logs full requests/responses. The system also sends orders to the shipping carrier and sales analytics warehouse.

**Requirements:**

1. Identify which fields are genuinely needed at **each recipient** and activity.
2. Distinguish data needed for the shipping carrier from data needed only for the transaction or payment settlement.
3. Point out fields that should never appear in uncontrolled logs.
4. Propose minimal API/event schemas and payload test cases.
5. List questions regarding retention, subject rights, and data remaining at vendors.

**Guidance:** Do not pass the entire order or payment details to every service merely because they participate in handling the transaction. Select fields by purpose and recipient, restrict sensitive payment data, use tokens or references when aligned with verified architecture, never log secrets/credentials, and control data lifecycle across branches.

### Exercise D — "Reserve Candidates" in Recruitment

An application form demands a CV, portrait photo, national ID number, home address, and referee details, then automatically stores profiles to consider for future hiring rounds.

**Requirements:** Separate the purposes of hiring for the current role and keeping profiles for future opportunities; list fields needed per actual workflow; propose data not yet to be collected at the application stage; identify referees as separate data subjects; ask questions regarding retention, notice, and rights.

**Guidance:** Do not assume photos and full national IDs are needed immediately at application submission. If a later verification step exists, consider collecting at the appropriate time per need and applicable law. Retaining data to contact for future hiring may be a purpose requiring separate assessment.

## 15. Checklist for Reviewing Pull Requests or Feature Specs

- [ ] Specific **purpose** of each processing activity and its owner are described.
- [ ] Each field was reviewed via "without it, which feature fails to run?".
- [ ] Evidence shows consideration of non-collection, just-in-time collection, reduced granularity, or aggregation.
- [ ] Required fields are mandatory only within the **flow with the matching purpose**.
- [ ] Supplementary purposes and optional data are not bundled into primary functionality.
- [ ] Subject groups are identified, including proxy entries, mentioned individuals, and non-account holders.
- [ ] Legal conditions, transparency, and subject rights are verified or have open items with clear owners.
- [ ] Frontend does not ask for excess fields, backend restricts payloads, and schemas do not silently store out-of-contract fields.
- [ ] Analytics/SDKs, telemetry, and logs do not collect extra data beyond evaluated purposes.
- [ ] Third parties receive only data needed for their assigned scope; live requests verified.
- [ ] Purpose-based retention, deletion, and copy-handling policies exist, including secondary environments.
- [ ] QA has **negative tests** to detect excess fields being sent/stored/read against design.
- [ ] Decision log and field–purpose matrix include owner, evidence, review date, and change triggers.

### Self-Assessment for the Exercise

Score the criteria below on a scale of **0 = cannot do yet, 1 = needs guidance, 2 = can do independently and explain**:

| Competency | Evidence for Level 2 |
|---|---|
| Purpose and necessity | Can write a specific purpose and argue why each field is truly needed |
| Data reduction options | Can compare dropping fields, reducing detail, just-in-time collection, aggregation |
| Field decisions | Has a required/conditional/optional/not justified matrix per purpose |
| Technical design | Can describe API allowlists, event contracts, logs, and bounded recipients |
| Testing | Has evidence detecting disallowed fields in payloads/SDKs/secondary systems |
| Lifecycle and governance | Connects purposes, fields, owners, processing conditions, retention, and review triggers |

A self-study target can be **10/12 points** and at least one runnable negative test on simulated data. This is not a certification or legal compliance determination.

## 16. End-of-Lesson Self-Check Questions

1. Why is a field being "useful for future analytics" insufficient justification to collect it in today's form?
2. How do you distinguish a field required for a purpose from a field optional for a separate purpose?
3. If you only need to know a user meets an age requirement, is it strictly necessary to store full date of birth?
4. Why is removing a field on the UI while backend and SDKs still collect it not minimized?
5. Does a device ID replacing an email automatically become anonymous data?
6. Which techniques reduce granularity without completely eliminating the ability to perform a function?
7. Does the reason "for security" allow unlimited collection of location, history, or payloads?
8. How do you verify an email provider receives only the data needed to send a ticket?
9. When wanting to use old data for a new predictive model, what must be checked before copying data?
10. Why are data minimization and storage limitation related yet distinct requirements?

**Answer guidance:** Start from a clear purpose, prove necessity, test less-data solutions, and classify fields per flow. Do not use consent or encryption as substitutes for necessity. Control frontend, APIs, SDKs, logs, recipients, and derived data; review new purposes and related rights; verify separate retention and deletion methods for data permitted to be stored.

## 17. Takeaways and Application

**Selecting truly necessary data fields is an evidence-backed design decision.** Before creating a form input or a new database column, define the purpose, test dropping the field, consider granularity reduction / just-in-time options, assess affected individuals, and restrict usage flows. When a field is kept, it still needs appropriate processing conditions, notice, access control, bounded sharing, retention limits, and the capability to fulfill subject rights.

In your next feature, pick **ten proposed fields** and fill out a matrix of **purpose → necessity → less-data option → decision → test evidence**. Inspect from UI through backend, analytics, logs, and vendors. If a field lacks a clear enough justification, move it to a clarification-needed state before putting it into collection. That is how *data minimization* and *Privacy by Design* become observable, testable, and maintainable product development habits.
