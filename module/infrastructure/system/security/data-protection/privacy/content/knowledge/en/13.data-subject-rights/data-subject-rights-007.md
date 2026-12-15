# Right to Receive Structured Data

> **Chapter:** Data Subject Rights  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Focus:** Understanding the right to receive personal data in a structured, commonly used, and machine-readable format; scoping data that must or can be provided; designing secure, reusable exports and transfers that respect the rights of others involved.

Imagine someone who tracked workouts on an app for years. Now they want to switch to another app. The old system lets them view hundreds of activity history screens and download a PDF snapshot summary, yet offers no way to import records into the new app. The user can **see the data** yet cannot **effectively reuse or transfer it**.

In an e-commerce system, customers might likewise want to download their order list, transaction dates, and fields they provided. If the organization sends only screenshots, the package is hard to process programmatically. If it exports every internal record, including confidential data of others and proprietary predictive scores, the package may exceed rights scope or cause harm.

**The right to receive structured data** relates directly to an individual's ability to **receive and, where eligible, transmit their personal data in a manner suitable for automated processing**. In much privacy literature, this corresponds to the **right to data portability**. Proper execution simultaneously requires understanding legal conditions, data origins, file structures, third-party rights, identity verification, export security, and transfer validity.

This lesson in **SECURITY_DATA_PROTECTION_PRIVACY** situates this right within the full data lifecycle: purpose specification, collection and export minimization, transparent notice, choice, Privacy by Design, sharing governance, retention and deletion, supporting data subject rights, and privacy impact assessment.

> **Legal note:** The right to data portability carries specific conditions in each legal system; not every law defines it identically to **GDPR Article 20**. Under GDPR, this right covers personal data provided by the individual to a controller when processing is based on consent or contract under specified provisions and carried out by automated means, subject to limits and exceptions. This lesson uses GDPR as an example to explain concepts, **without automatically applying those criteria to Vietnam or every activity**. Deployment teams must cross-check effective laws, scope of rights, specific obligations, and guidance from Legal/Privacy leads before making formal commitments.

## 1. Learning Objectives

After completing this lesson, learners can:

1. Explain what **structured**, **commonly used**, and **machine-readable** data mean and the value of portability between services.
2. Distinguish data portability from the **right of access**, right to view a copy, rectification, erasure, and voluntary product export features.
3. Analyze applicability conditions under a specific legal framework rather than assuming all account data falls within transfer scope.
4. Distinguish data **actively provided by users**, data **observed from activity**, and data **inferred or generated via analytics**.
5. Choose CSV, JSON, XML, or other formats so data carries sufficient semantics and reusability.
6. Design workflows for intake, identity verification, data collection, checking others' rights, packaging, transport protection, and temporary file cleanup.
7. Evaluate **direct transmission to another controller where technically feasible**, along with risks on the receiving side.
8. Build data contracts, testing checklists, and request handling records aligned with Privacy by Design.

## 2. What Is Structured Data?

### 2.1. Structured

**Structured data** is organized into identifiable fields, objects, records, or relationships. For example, each transaction has:

- Order reference code.
- Order timestamp.
- List of items.
- Quantity, amount, and currency unit.
- Order status and relevant milestones.

A computer can locate each record and tell which field is timestamp, amount, or reference ID. The structure may be **tabular** (CSV), **hierarchical objects** (JSON), or **defined elements** (XML), depending on the case.

A folder of screenshots does not become structured data merely because filenames follow dates. A PDF table may be human-readable yet is usually inconvenient for other software to ingest thousands of records.

### 2.2. Commonly Used

A commonly used format is one that mainstream software and existing libraries can read or parse. CSV, JSON, and XML are practical choices thanks to broad ecosystem support.

This **does not mean one format is universally mandatory**. Selection should reflect data characteristics, interoperability, technical specifications, and applicable legal requirements. A proprietary format readable only by the original app creates barriers when users try to port data.

### 2.3. Machine-Readable

Machine-readable means content can be processed by software following a formal structure and technical rules rather than only read visually. Example:

~~~json
{
  "schemaVersion": "1.0",
  "orders": [
    {
      "orderReference": "DEMO-001",
      "orderedAt": "2026-02-04T10:00:00Z",
      "currency": "VND",
      "items": [
        {"sku": "BOOK-A", "quantity": 2}
      ]
    }
  ]
}
~~~

This example uses purely synthetic data. A JSON parser can extract order dates and quantities. **Machine-readable does not automatically guarantee seamless import into any system**: parties must also align semantics, encoding, data types, and field mappings.

### 2.4. Three Characteristics Must Go Together

| Characteristic | Question | Signs of failure |
| --- | --- | --- |
| **Structured** | Can fields, records, and relations be identified? | Data dumped into unformatted prose paragraphs |
| **Commonly used** | Can common tools read it without proprietary software? | Only legacy app can decode it |
| **Machine-readable** | Can software process it without manual re-entry? | Only images or scanned copies |
| **Reusable semantics** | Can recipients understand timestamps, units, status codes, and links? | Vague field names, missing docs, mismatched types |

The last row is an **additional quality practice**: even in a valid format, if a recipient does not know what `"status=3"` means, portability remains unhelpful.

## 3. Distinguishing Data Portability from Related Rights

An individual may want to know what data an organization holds, view a copy, move data to another service, or request deletion. These are distinct needs.

| Individual's need | Right / workflow to examine | Appropriate potential outcome |
| --- | --- | --- |
| "I want to know what data the company processes about me." | **Right to information / access** under applicable law | Info on purposes, data, recipients, and copy within right scope |
| "I want my records to import into another app." | **Right to data portability** if eligible; or voluntary export feature | Structured, commonly used, machine-readable file |
| "My birth date is wrong." | **Right to rectification** under applicable conditions | Info corrected and reflected across relevant systems |
| "I don't want the company keeping unneeded data." | **Right to erasure / restriction** if eligible | Deletion or restriction applied, considering exceptions/retention duties |
| "I want data sent directly to a new provider." | **Direct transfer**, where right and technical feasibility apply | Controlled transfer flow to verified recipient |
| "I want all inferences, algorithms, and trade secrets." | Requires **analyzing each right's scope** and relevant limits | Do not conclude included in portability merely because it sits in a record |

### 3.1. Right of Access Does Not Equal Data Portability

The right of access may cover broader data types or processing information in some legal systems. Meanwhile, access delivery **does not always carry the same machine-readable format mandate**.

For example, a PDF report may help a user read and inspect info yet fail the goal of porting thousands of records to another app. Upon receiving a request, the organization must **identify which right the user is exercising** and avoid substituting a screenshot for a proper format.

### 3.2. Data Portability Does Not Auto-Trigger Deletion of Source Data

When a user receives a data package, original data at the old organization **is not automatically deleted**. If the individual simultaneously requests erasure, evaluate erasure rights and retention obligations under applicable conditions. Never keep all data forever just because the user exported it, nor delete mandatory records before honoring retention duties.

### 3.3. "Download My Data" Features May Be Broader Than Statutory Rights

A product may voluntarily let users export full learning histories, invoices, or settings to improve UX, even when parts fall outside statutory portability under a given law. That can be a helpful design choice, yet distinguish:

- **Data required under statutory right** where conditions apply.
- **Data the product chooses to offer additionally** with appropriate purposes, access controls, and safeguards.

Do not claim "your statutory rights only cover what we built into our export tool" or conversely "everything the system can export is legally mandated to be portable".

## 4. Scope of the Right Using GDPR Article 20 as an Example

GDPR is a helpful example because it clearly articulates the right to receive personal data provided to a controller in a **structured, commonly used, and machine-readable** format, and the right to transmit that data to another controller **without hindrance** under applicable conditions.

### 4.1. Conditions to Evaluate

In GDPR Article 20's wording, core conditions include:

1. Personal data **concerning the requester**.
2. Data **the requester has provided to a controller**, interpreted in practice with nuances around actively provided and observed data.
3. Processing is based on **consent or a contract** pursuant to specified GDPR provisions.
4. Processing is carried out by **automated means**.
5. Limits and the rights and freedoms of others must also be respected.

Article 20 also mentions direct transmission between controllers where **technically feasible**, without adversely affecting the rights and freedoms of others; and does not apply similarly to processing necessary for tasks carried out in the public interest or official authority under statutory conditions.

This **is not a universal checklist for every law**. Nor should final legal determinations be delegated solely to a set of technical flags.

### 4.2. Not All Data About an Individual Falls in Scope

Suppose a learning platform holds:

- Account name, email, and details directly entered by the learner.
- History of lessons opened and completion timestamps.
- Course completion likelihood scores generated by an internal model.
- Staff evaluation notes containing private info about others.
- Anti-fraud records or internal docs serving other purposes.

One cannot conclude **all five groups must automatically be exported under portability**, even though all relate to the learner. Classify origin, processing activity, legal basis, right scope, and impact on others.

### 4.3. Requested Scope vs. Voluntary Scope

A user might want only one year of workout logs or all eligible records. Organizations should accommodate **reasonable requested scope**, rather than narrowing the right through an export UI capped at the 20 latest records.

Conversely, users do not necessarily want every sensitive field or all account activities. **Scoping cleanly to what was requested** also reduces export exposure risk.

## 5. User-Provided, Observed, and Inferred Data

This is one of the trickiest distinctions in implementing data portability.

### 5.1. Actively Provided Data

Information directly entered or submitted by the user to the controller:

- Display name, email, or contact details.
- User-chosen account configuration settings.
- Workout logs manually typed in.
- Orders, support requests, or form submissions provided by them.

Yet the mere fact an individual typed a field **does not settle every legal condition**: still verify whether the processing meets corresponding legal basis, automated-means, and limit criteria.

### 5.2. Observed Data from Activity

Data generated while the user interacts with the service:

- Workout timestamps recorded by a device during activity.
- History of opened and completed lessons.
- Executed transactions or service usage history.
- Device telemetry gathered through activity under corresponding conditions.

In GDPR data portability guidance, data **observed from an individual's activity** may be viewed as falling within "provided" data, yet must be distinguished from information **inferred or derived through separate analysis**.

One cannot conclude an observed field always qualifies solely from its column name. Know **the source, generation mechanism, purpose, and legal basis** of the activity.

### 5.3. Inferred or Derived Data

Examples:

- Predicted topic interest score.
- Model-generated fraud risk rating.
- System-computed customer segment.
- Predicted course completion score.

These may constitute personal data under applicable law and relate to **other rights**, yet **do not automatically fall within portability scope** under prevailing interpretations of "user-provided data" in GDPR Article 20. Analyze separately before concluding.

### 5.4. Reference Classification Table

| Record | Origin | Portability analysis direction |
| --- | --- | --- |
| User-entered email | Actively provided | Clear candidate if other conditions met |
| Height entered by user in app | Actively provided | Check purpose, basis, processing method, and scope |
| Lesson completion event | Observed from behavior | May qualify as observed data; verify under law |
| Step counts from sensor during use | Observed | Check source, activity, and related rights |
| Algorithmic health prediction score | Inferred / derived | Not automatically portable as provided data; other rights may apply |
| Internal investigation note with others' data | Internal / mixed | Assess scope and third-party rights |
| Aggregated order counts across all customers | Multi-user aggregate | Not individual-specific personal data of requester |
| Access logs with identifiers & security data | Observed data, differing purpose | Check separate conditions, scope of right, and others' data |

**Key point:** A system may classify the same field differently depending on how it is created and used. Data lineage documentation explains origins and transformations better than guessing from database table placement.

## 6. "User's Data" vs. Others' Data

A conversation, order, or group photo may involve **multiple people**. When an individual requests data portability, the organization must assess impact on the rights and freedoms of others under applicable law.

### 6.1. Mixed-Data Scenarios

- Chat histories containing content and identifiers of two or more people.
- An order with different buyer and delivery recipient.
- Work logs containing details of colleagues or other customers.
- Photo albums featuring other people.
- Staff-written support notes holding private third-party info.

Avoid two extremes: **"someone else is present so deny all data"** or **"it's my account so export everyone's info"**.

### 6.2. Impact-Mitigation Measures

Depending on purpose, data type, and applicable law, consider:

1. Separating records directly relating to the requester from out-of-scope info.
2. Restricting fields identifying others when unnecessary for the corresponding right.
3. Masking or pseudonymizing certain identifiers where legally permitted, weighing semantic loss.
4. Handling mixed content like chats, photos, or multi-party transactions safely.
5. Considering usage restrictions by recipients in direct transfers.
6. Logging reasons for excluded fields while ensuring the requester's right is fulfilled within valid scope.

**Anonymization is not simple hashing.** A stable identifier or distinctive content can still identify an individual. Field masking must also weigh whether the export remains reusable.

### 6.3. Trade Secrets and Internal Information

Systems may hold rules, models, internal records, or proprietary commercial info. Distinguish **personal data within right scope** from **algorithmic structures or internal evaluations**. Do not invoke trade secrets to blindly deny the entire request; nor hand over all internal content if doing so exceeds statutory scope or harms others' rights.

## 7. Choosing Formats: CSV, JSON, XML, and Interoperability Issues

No single file type is optimal for all data. Accountable teams must select formats suited to record types, interoperability, and applicable legal conditions.

| Format | Best suited for | Strengths | Challenges |
| --- | --- | --- | --- |
| **CSV** | Tabular records: orders, transactions, simple events | Ubiquitous, easy import into spreadsheets and data tools | Nested relations, data types, delimiters, encoding bugs, formula injection |
| **JSON** | Profiles with nested objects, multiple groups and relations | Common for APIs, supports hierarchical structures | Needs schema and consistent null/missing conventions |
| **XML** | Certain exchange systems with XML schemas | Mature tooling and validation standards | Verbose, complex, requires safe parser configuration |
| **Open domain formats** | Healthcare, finance, or specialized records | Preserves semantics and boosts interop when standards exist | Requires mastering specs, versions, and compatibility |
| **PDF / images** | Human-readable presentations, documents | Easy visual inspection | Usually cannot substitute for structured packages in portability |

An export package may contain **multiple files**: JSON for profiles, CSV for large event logs, README/dictionary for fields, and separate files for attachments where appropriate. Including an explanatory PDF does no harm, yet **a standalone PDF should not be treated as sufficient** when the exercised right demands structured, commonly used, machine-readable formats.

### 7.1. Character Encoding

Use explicit character encoding such as **UTF-8**, ensuring Vietnamese names and multilingual content are not corrupted. Export packages need format declarations and standard decompression tools if archived.

### 7.2. Dates, Times, and Timezones

Timestamps need consistent formats, such as ISO 8601 with timezone offsets or UTC conventions. Exporting `"06/07/2026"` leaves receiving systems ambiguous about day vs. month depending on locale.

### 7.3. Units and Currencies

A numeric field `"distance=10"` is inadequate without knowing **km or m**. `"amount=125000"` needs **currency**, tax inclusion, or metric nature. Structured data remains hard to re-import without semantics.

### 7.4. Missing Values and Nulls

Distinguish:

- Field **does not exist** in record.
- Field exists with value **`null`**.
- Empty string intentionally left blank by user.
- Data deleted or no longer stored.
- Field omitted from package because **out of scope** or to protect others.

Do not convert everything into empty strings, leaving recipients unable to tell uncollected data from excluded data.

### 7.5. Reference Codes and Relationships

In multi-table data, preserve relationships via suitable reference keys (order – line items – status). Exported keys must never expose secret keys or grant access to others' resources. Never export session tokens, API keys, passwords, or recovery codes under the label "account data".

### 7.6. CSV and Spreadsheet Formula Risks

If user-entered values start with characters interpreted by spreadsheet software as formulas, opening CSVs unsafely can cause **CSV/formula injection**. When designing packages:

- Apply escaping and protection rules for spreadsheet consumers where needed.
- Clearly state data types, encoding, and advise importing **as data**, not executing.
- Avoid corrupting reusability via uncontrolled alterations to original content.
- Test with values starting with special characters, delimiters, or newlines.

Specific mitigations depend on target software and format; no single escape prefix solves every tool.

## 8. Structured Data Package Templates

Suppose a learning app offers an export of **learner-provided profiles and observed learning activity**, under appropriate rights/bases. Examples below use synthetic data.

### 8.1. Illustrative JSON

~~~json
{
  "formatVersion": "1.0",
  "exportedAt": "2026-03-01T08:30:00Z",
  "timeZonePolicy": "timestamps-in-UTC",
  "dataSubject": {
    "displayName": "Nguoi Hoc Mau",
    "contactEmail": "learner@example.invalid"
  },
  "courses": [
    {
      "courseReference": "COURSE-101",
      "enrolledAt": "2026-01-05T09:00:00Z",
      "completedAt": null
    }
  ],
  "learningEvents": [
    {
      "eventReference": "EVT-001",
      "courseReference": "COURSE-101",
      "eventType": "lesson_completed",
      "occurredAt": "2026-02-01T14:10:00Z"
    }
  ]
}
~~~

**Do not blindly dump an entire profile into `dataSubject`** and export everything. Real package fields must be determined by scope of right, data categories, legal basis, and others' rights. Timestamps in the sample illustrate formatting only, not real personal data.

### 8.2. Illustrative CSV

~~~csv
eventReference,courseReference,eventType,occurredAt
EVT-001,COURSE-101,lesson_completed,2026-02-01T14:10:00Z
EVT-002,COURSE-101,lesson_started,2026-02-02T08:20:00Z
~~~

CSV files must escape commas, double quotes, and newlines properly. If reference codes have leading zeros, keep them **as strings**, never coercing to numbers that corrupt identifiers.

### 8.3. Accompanying Data Dictionary

| Field | Type | Meaning | Origin |
| --- | --- | --- | --- |
| formatVersion | String | Package structure version | Export system |
| exportedAt | ISO 8601 Timestamp | Package creation time in UTC | Export system |
| displayName | String | Learner-declared display name | Actively provided |
| contactEmail | String | Learner-declared email | Actively provided |
| courseReference | String | Course ref code, contains no secret keys | Business system |
| enrolledAt | Timestamp or null | Enrollment timestamp | Learner-initiated transaction |
| eventType | Enum | Event type; defined in code catalog | Observed activity |
| occurredAt | Timestamp | Event occurrence timestamp | Observed activity |

A dictionary prevents recipients from guessing field meanings. Enum tables, rounding rules, excluded states, and schema references can be added.

### 8.4. Keep Secrets Out of Descriptive Files

READMEs or manifests must not contain access tokens, passwords, private keys, permanent links to data, or third-party info. Exports need **clear purpose, sufficient structure, and minimal personal exposure**.

## 9. End-to-End Request Handling Workflow

Data export does not start at a "Download" button. It starts with **the request and determining the applicable right**.

### Step 1 — Intake Request

Accept requests via published or other valid channels. Record whether the individual wants **a copy, data transfer, or both**, data scope, preferred format if applicable, and whether direct transfer is requested.

Do not force users to know exact legal article names or system IDs to be served. If a request is ambiguous, guide scope clarification without using follow-up questions to cause unreasonable delay.

### Step 2 — Proportionate Identity Verification

Verify the requester holds rights to the data and account. Verification must be **secure enough to prevent leaking export packages to impersonators**, without collecting excessive sensitive documents when less intrusive authentication suffices.

For sensitive data or large packages, higher identity assurance may be needed. Never treat a recently changed email link or unverified phone number as definitive proof in every case.

### Step 3 — Determine Applicable Right and Legal Basis

Accountable owners analyze:

- Concerned individual and services.
- Which right is exercised, conditions, and exceptions.
- Qualifying data categories by origin and processing method.
- Activities involving others' data.
- Deadlines and response requirements under applicable law.

If part of a request falls outside portability yet fits access or another export feature, classify and respond accurately. **Do not let a technical field list replace legal scope decisions.**

### Step 4 — Discover Sources and Copies

List relevant data sources: databases, account records, event stores, mobile apps, analytics warehouses, instructed vendors, queues, and relevant copies. Distinguish **primary data sources**, **observed data**, **inferred data**, and **copies**.

Avoid missing eligible data merely because it resides in another service; avoid exporting duplicate copies that add no value. Data lineage is a crucial input.

### Step 5 — Filter, Check Others' Rights, and Minimize Package

Filter to the exact person, data, and determined scope. Check mixed records for others' info or out-of-scope details. Strip authentication secrets, system keys, and unpermitted/unnecessary content.

**Minimization here does not mean arbitrarily cutting data within right scope.** It means avoiding packing out-of-scope or unneeded data into the export.

### Step 6 — Transform into Usable Structure

Export under controlled schemas using commonly used, machine-readable formats. Check UTF-8, timestamps, reference codes, units, and inter-record links. Generate a data dictionary when needed.

### Step 7 — Verify Quality and Security

Reconcile record counts, time ranges, data sources, consistency, third-party leakage risks, and openability in standard tools. Ensure files contain no tokens, passwords, or out-of-scope internal details.

### Step 8 — Deliver Package or Transfer Directly

Deliver via protected channels solely to the verified requester or properly verified target controller where conditions allow. For direct transfers, verify technical feasibility and requested scope before establishing connections.

### Step 9 — Complete, Respond, and Clean Up Temporary Files

Log how the request was handled, omitted portions, and appropriate reasons if law requires. Delete or bound retention of temporary exports, queue/cache copies, and download tokens. **Never auto-delete source data** without a corresponding erasure request and valid ground.

### Step 10 — Improve

Log missing sources, confusing fields, duplicates, or export bugs, updating the data catalog, schemas, and tests for future requests. Operational records must be protected under a dedicated retention schedule.

## 10. Journey Diagram and Checkpoints

~~~mermaid
flowchart TD
    A[Receive request to receive or transfer data] --> B[Verify requester proportionately]
    B --> C[Identify right, conditions, and scope]
    C --> D{Which data qualifies for the request?}
    D -- Unclear --> E[Legal review or clarify scope]
    E --> C
    D -- Qualifying parts exist --> F[Query sources and data lineage]
    F --> G[Filter in-scope data, check others' rights]
    G --> H[Build structured package and data dictionary]
    H --> I[Verify integrity, security, and readability]
    I --> J{Receive package or direct transfer?}
    J -- Receive --> K[Deliver package securely to requester]
    J -- Direct transfer --> L[Verify target controller and feasibility]
    L --> M[Transfer securely within exact scope]
    K --> N[Respond, log evidence, and delete temp copies]
    M --> N
~~~

The diagram is a **workflow template**, not a conclusion on rights conditions or deadlines in every country. At each unverified decision point, workflows must route to an accountable reviewer rather than auto-approving or denying everything.

## 11. Identity Verification and Preventing Wrong Exports

The right to structured data can create a **centralized data package** consolidating details normally spread across systems. A verification or download-link mistake can expose an entire personal history.

### 11.1. Specific Risks

1. An attacker hijacks a user session and triggers an export.
2. An API bypasses tenant isolation and pulls another customer's records.
3. Support staff sends the package to an unverified email address.
4. Download links are guessable, logged in plaintext, or never expire.
5. Temporary files sit in a publicly readable storage bucket.
6. User A's job ID is accessed by User B due to incomplete ID authorization checks.
7. Sensitive export packages sent directly in unprotected emails.

### 11.2. Measures to Consider

- Enforce **authentication and subject-scoped authorization** at intake, package creation, and download.
- Apply risk-based step-up verification where appropriate.
- Apply least privilege to export workers and temporary storage.
- Generate unguessable package IDs and short-lived, scope-limited download tokens; never log tokens.
- Protect transport and temporary storage proportionately, potentially including appropriate encryption.
- Limit access and download counts when needed; mitigate abuse and detect anomalies.
- Periodically purge temporary packages, queues, and metadata per retention schedule.
- Provide secure fallback delivery channels when requested methods are unavailable.

Choose measures **according to real threat models**, without adding excessive friction blocking valid rights.

### 11.3. Do Not Dump Full Data into Audit Logs

Audits should record facts such as request ID, status, action timestamps, executing components, package ID, and delivery outcomes at needed levels. **Never log entire export files, download tokens, verification codes, or sensitive contents** just for potential future debugging.

## 12. Direct Transfer to Another Controller

### 12.1. Meaning of Direct Transfer

In frameworks like GDPR Article 20, the data subject may request data be transmitted **directly from one controller to another**, where technically feasible. The goal is sparing users manual download-and-upload steps.

However, "feasible" does not mean **every service must maintain APIs compatible with every competitor**, nor should it serve as a default excuse to refuse when practical transfer mechanisms exist.

### 12.2. Pre-Transfer Questions

- Which **exact target organization** did the user request transfer to?
- Are valid authentication/authorization controls sufficient to prevent misrouting or impersonation?
- Does the target controller provide a verified receiving channel?
- Are transfer format and scope agreed without expanding data exposure?
- Is there others' info requiring protection?
- How are post-receipt responsibilities and relevant notices defined?
- Are error handling, resumption, cancellation, or retries handled without creating infinite copies?

An API connection may solve transport technically while still lacking purpose controls, permissions, third-party checks, or target verification. Address both **technical feasibility** and **legal conditions**.

### 12.3. Three Exchange Models

| Model | How it works | Strengths | What to watch |
| --- | --- | --- | --- |
| **User downloads then imports** | Provide CSV/JSON and import guide | Easy when no direct link exists | User handles sensitive file; risk of mis-sending |
| **Direct transfer via API** | Controller sends exact scope to verified endpoint | Eliminates manual steps | Target verification, authorization, data bounds, errors/retries |
| **Agreed interoperability exchange** | Both systems use open standards or agreed schemas | Preserves semantics and strong compatibility | Versioning, schema governance, liability, processing conditions |

### 12.4. Transfer Does Not Erase All Obligations of the Old Provider

Post-transfer, the old party may retain duties to store transaction records, assist with rights requests, or delete temp files; the new party is responsible for processing received data per its own role and purposes. **Never treat data transfer as blanket consent for whatever purposes the new party imagines.**

## 13. TypeScript Example: Designing Safe Exports

The snippet illustrates **isolating export data via an allowlist and account scope**. It is not a production endpoint, does not evaluate full legal conditions, and should not be used verbatim for sensitive data delivery.

~~~ts
type LearningRecord = {
  ownerAccountId: string;
  courseReference: string;
  occurredAt: string;
  eventType: "lesson_started" | "lesson_completed";
  internalRiskScore?: number;
  sessionToken?: string;
  staffNote?: string;
};

type PortableLearningEvent = {
  courseReference: string;
  occurredAt: string;
  eventType: "lesson_started" | "lesson_completed";
};

type ExportRequestContext = {
  authenticatedAccountId: string;
  requestedAccountId: string;
  purposeScopeApproved: boolean;
  rightsScopeReviewed: boolean;
};

function preparePortableEvents(
  context: ExportRequestContext,
  records: LearningRecord[]
): PortableLearningEvent[] | null {
  if (
    !context.purposeScopeApproved ||
    !context.rightsScopeReviewed ||
    context.authenticatedAccountId !== context.requestedAccountId
  ) {
    return null;
  }

  // Enforce subject isolation; filter at the query layer
  // in real systems to avoid loading others' data into RAM.
  const subjectRecords = records.filter(
    record => record.ownerAccountId === context.requestedAccountId
  );

  return subjectRecords.map(record => ({
    courseReference: record.courseReference,
    occurredAt: record.occurredAt,
    eventType: record.eventType
  }));
}

// Illustrative package EXCLUDES internalRiskScore, sessionToken, staffNote.
// Before real export, also evaluate:
// - Whether data falls within right scope.
// - Rights and freedoms of others.
// - Integrity, temp storage, download auth, and access expiry.
// - Package storage location, logs, and temp package deletion flow.
~~~

**Important limitations:** Two boolean flags in the example **are not legal proof**. Production systems need trusted approval workflows, requester authentication, activity- and right-specific assessment, cross-account protection, size limits, temp data protection, and auditing. Excluding `staffNote` in this example does not imply every staff note falls outside all rights.

### 13.1. Illustrative API Contract

~~~yaml
operation: "request_portable_export"
requester: "authenticated_data_subject"
export_scope:
  data_categories:
    - "profile_fields_provided_by_subject"
    - "eligible_observed_learning_events"
  selected_date_range: "Selectable per request scope"
format_options:
  - "application/json"
  - "text/csv"
approval:
  rights_scope: "reviewed_for_applicable_law"
  third_party_rights: "reviewed"
delivery:
  method: "authenticated_download"
  token: "short_lived_scope_limited"
  object_storage: "private"
  transport: "protected_channel"
verification:
  - "record_count_reconciled"
  - "schema_validated"
  - "no_other_subject_records"
  - "no_credentials_in_export"
  - "temporary_files_expire"
retention: "Per approved schedule for temp packages and audits"
~~~

This template expresses **governance and control design**, not a protocol spec or assertion that legal conditions are automatically met.

## 14. Verifying Integrity and Reusability

### 14.1. Valid Format Yet Missing Records

A system may output valid JSON containing only the first 1,000 records. If the requested scope holds 20,000 eligible records, the failure lies in **completeness**, not format.

For large datasets, design pagination, snapshot consistency, handling updates mid-export, error controls, and count reconciliation. Prevent duplicate or incomplete packages from job retries.

### 14.2. Relationships and Chronological Order

Event packages must keep timestamps and stable link IDs sufficient to reconstruct history. If orders and line items export into two files, reference keys must join cleanly. If multiple timezones are used, document conversion rules.

### 14.3. Automated Schema Testing

A test suite may include:

| Test | Failure to catch |
| --- | --- |
| Parse JSON/CSV | Syntax errors, wrong character encoding |
| Schema check | Missing mandatory fields, wrong data types |
| Datetime check | Timestamps lacking timezone, ambiguous formats |
| Relation check | Course/order IDs mismatching related records |
| Scope matching | Missing pages, wrong date window, leaked other tenants |
| Out-of-scope sensitive data | Tokens, passwords, others' details |
| Re-import check | Test system parses fields, code catalogs, and relations |
| Download auth check | Unauthorized users unable to download package |
| Package lifecycle check | Temp files, links, queues expire/delete per design |

Never use real personal data in unprotected test suites. Use synthetic data, Vietnamese Unicode strings, leading-zero IDs, special characters, and multi-page datasets.

### 14.4. No Guarantee of "Import into Every Competitor", Yet Remove Unneeded Barriers

The right to machine-readable data does not mean any app must import it instantly with zero mapping. Yet exporting an obscure, undocumented format unreadable by standard tools undermines portability's purpose.

Organizations should **prefer open, common, versioned formats with a data dictionary**, especially for multi-record datasets.

## 15. Coordinating Vendors and Distributed Data Sources

An application may store profiles in a primary database, events in a data warehouse, payments at an external processor, and customer support in another SaaS. Fulfilling rights must not rely solely on a SQL button on the `users` table.

### 15.1. Rights-Based System Map

| Source | Potentially relevant data | What to examine |
| --- | --- | --- |
| Account system | User-declared fields and settings | Field scope, data types, access permissions |
| Transaction system | Orders, payments, user-executed services | Qualifying data, others' info, document retention duties |
| Event store | Time-series observed data | Pagination, retention, legal basis |
| Analytics warehouse | Copies, derived/inferred data | Separate observed data from analytics outputs |
| SaaS vendors | Info processed on behalf or own purposes | Roles, contracts, rights assistance, return scope |
| File / attachment store | User-uploaded files | Original format, mixed content, file safety |
| Logs / backups | Operational/recovery copies | Right conditions, security, others' data, retrievability |

Do not treat **every copy** as a new dataset requiring duplicate export. Trace canonical sources, filter appropriately, and explain scopes legally permitted or excluded.

### 15.2. Processor Contracts

If a party processes data on the controller's behalf, inter-party agreements may need clauses supporting data subject rights under applicable law. When designing systems, clarify:

- Who receives requests and who decides scope?
- Can the vendor locate and return exact data in their systems?
- Are export structures and methods suitable?
- Are access controls, retention limits, and temp file deletions enforced?
- How to prevent overlaps or forwarding straight to unverified recipients?

Never outsource legal decisions to a vendor API simply because the vendor offers an "Export all" button.

### 15.3. Different Processing Purposes Lead to Different Scopes

Data like an email may serve login, transactional messaging, and advertising under different processing conditions. Determining portability scope must rest on **processing activities and legal conditions**, not just the `email` column name.

## 16. Retention, Deletion, and Rights After Data Transfer

### 16.1. Temporary Packages Are Personal Data Requiring Protection

Exporting creates a **new centralized copy**. Decide:

- Where is the package stored, and is encryption or proportionate protection applied?
- Who can download it and for how long?
- Do copies sit in CDNs, caches, queues, backups, or logs?
- Upon completion, how are packages and download tokens invalidated or deleted?
- How long is audit metadata kept and why?

Never retain export packages indefinitely just to avoid regenerating them if users download later. If retention is needed for valid duties or purposes, assess and restrict accordingly.

### 16.2. Source Data Is Not Auto-Deleted Post-Export

Receiving a portable package is **a separate operation** from requesting erasure. For original data, there may still be:

- Ongoing active services.
- Transactions and statutory document retention duties.
- Open requests or disputes.
- Choices/processing the individual wishes to end under statutory rights and conditions.

Do not use a single "Export & Delete" switch without separately explaining both consequences. Clarify erasure rights, exceptions, and scope of each request under applicable law.

### 16.3. After Transfer to a New Party

The new recipient may bear separate responsibilities and obligations for received data. Users must know which party receives their data, what types, and expected purposes within required disclosure scope.

Do not promise the old controller can automatically control how the new party uses data post-transfer; liability and processing conditions are governed by roles and relevant laws.

## 17. Connection to Privacy by Design and Full Lifecycle Privacy

Good design does not wait for the first request to think about exportability. When designing databases, APIs, or tracking features, consider:

1. **Data provenance:** know which data users entered, which was observed, inferred, or received from others.
2. **Purpose / legal basis:** tag processing activities with purposes and bases, as right scope may depend on them.
3. **Safe identifiers:** keys linking data to exact individuals without leaking tenant or others' info.
4. **Versioned schemas:** well-defined fields with types, units, timestamps, and code catalogs.
5. **Retrievable storage:** never trap eligible data solely inside unstructured logs or vendors unable to retrieve within deadlines.
6. **Minimization:** neither collect unneeded data nor export out-of-scope data.
7. **Others' rights:** track mixed data and proper review mechanisms.
8. **Security & authorization:** prevent turning rights tools into bulk exfiltration portals for attackers.
9. **Retirement & deletion:** workflows for temp data, expired-purpose data, and copies.
10. **Testing:** maintain tests for format, access rights, scope, and reusability across product changes.

### 17.1. Link to the Right to Be Informed

Privacy notices and help pages should inform users **what data types can be requested, contact channels, verification methods, supported formats, and limits/exceptions under applicable law**. Never misrepresent rights or advertise voluntary exports as universal legal mandates for all data.

### 17.2. Link to Data Minimization

Minimization is not only about limiting collection. Portable packages must also:

- Contain sufficient data matching requested scope.
- Exclude others' data outside valid scope.
- Carry no tokens, system keys, or unneeded details.
- Retain no temporary copies beyond operational need.

### 17.3. Link to Sharing and Recipient Controls

For direct transfers, verify the identity and receiving channel of the target controller. If users download to forward themselves, provide file protection guidance and risk awareness. In both cases, restrict internal parties able to view centralized packages.

### 17.4. Link to Privacy Impact Assessments

Large-scale automated export systems can pose high risks when handling health, financial, biometric, children's, or multi-person mixed data. **PIA/DPIA**, when required by law and context, assesses risks of impersonation, mis-sharing, re-identification, bulk extraction, authorization flaws, and temp package retention.

Mandatory triggers for impact assessments vary by law; never treat one self-chosen threshold as a universal legal rule.

## 18. Practice Scenarios

### Scenario A — Health App Offers Only Screenshots

A user logs activities and metrics for years and wants to switch apps. The system only offers image or PDF dashboard downloads without timestamped records.

**Analysis:** Visual display formats may not satisfy machine-readable goals. Determine which right the user exercised, eligible data types, user-entered vs. observed sources, and limits applying to health data.

**Approach:** Assess right and sources; design CSV/JSON or suitable standards with schemas, timezones, units, and reference IDs; secure files and delivery channels; test re-import using synthetic data.

**Lesson:** **Human-readable** and **machine-processable** are two distinct requirements.

### Scenario B — Downloading the Entire User Database

An engineer builds "Download my data" by querying every row tied to `user_id`. The package includes profile, lesson history, internal risk scores, session tokens, and chats holding others' data.

**Analysis:** Filtering by `user_id` alone does not define right scope. The dump mixes inferred data, auth secrets, and mixed info—severe privacy and security risks.

**Approach:** Build a data catalog by source, purpose, and scope; use allowlists; inspect mixed data; strip auth secrets; separate distinct rights; review before release.

**Lesson:** **Export all** does not equal properly executing the right to data portability.

### Scenario C — User Wants Learning History Moved to a New Platform

Someone has course data, completion timestamps, and self-selected preferences. The new platform supports CSV, yet the old platform exports a single-column file containing undocumented JSON strings, timezone-less timestamps, and numeric status codes.

**Analysis:** Data may be syntactically machine-readable yet practically unusable due to poor structural granularity and missing semantics.

**Approach:** Export normalized entity CSV tables or schema-backed JSON; document enums, timestamps, relations, and field types; test real imports; never pad out-of-scope fields just to "fill the schema".

**Lesson:** A **reusable** package requires consistent formatting and documentation, not just a file extension.

### Scenario D — New Provider Requests Direct API Transfer

A user asks Service A to transfer data to Service B. B supplies an endpoint, yet the URL arrived from an unverified email account with no proof the target controller genuinely controls that endpoint.

**Analysis:** Transfer is technically possible yet **target authenticity is unverified**. Sending a concentrated dossier to a spoofed endpoint risks severe harm.

**Approach:** Authenticate request and target, enforce scoped authorization, agree format, secure channel, test technical capability, and send only after conditions pass; provide safe user-download fallback when direct transfer is infeasible.

**Lesson:** **Technical feasibility** never replaces verifying **the right recipient and right scope**.

### Scenario E — A Conversation Contains Third-Party Data

A user requests porting their entire in-app messaging history. Some messages contain phone numbers, health info, or addresses sent by other people.

**Analysis:** Data involves multiple data subjects. Balance others' rights and freedoms against the scope of the exercised right under applicable law.

**Approach:** Review each mixed-data type, identify deliverable portions, suitable safeguards, and how to explain limits if any; neither wipe all chats blindly nor export everything unredacted.

**Lesson:** The right to structured data must be executed **without adversely affecting others inappropriately**.

### Scenario F — Data Download Link Appears in Logs

An app generates a JSON file and emails a download link. The link embeds a long-lived token in the URL; request logs and third-party analytics automatically capture full URLs.

**Analysis:** Even with right package content, **the download channel** leaks data if unauthorized parties capture tokens. Concentrated exports amplify breach impact.

**Approach:** Use authenticated, tightly scoped download mechanisms; short-lived tokens or equivalent safeguards; avoid logging secret-bearing URLs or sending tokens to analytics; monitor access, purge temp files, and test impersonation.

**Lesson:** **Delivery security** is part of rights execution, not merely an engineering afterthought.

### Scenario G — User Wants to Port Data and Then Delete Account

Someone asks to send eligible learning data to a new app while deleting their old account. Support replies that exporting requires immediately deleting all transactions and invoices.

**Analysis:** Data portability and erasure are two separate rights/workflows. Valid retention obligations or unneeded data may each require independent purpose handling.

**Approach:** Log both requests and scopes, execute safe export before altering account access if appropriate, assess erasure rights and statutory exceptions, handle copies/vendors, and respond transparently.

**Lesson:** Never merge separate rights into one technical action that loses user data or violates retention duties.

## 19. Checklist for Product, Engineering, and Operations

| Question | Required evidence |
| --- | --- |
| Is the user requesting **access, copy, transfer, or deletion**? | Request record and confirmed scope |
| Have **legal conditions** for portability been assessed? | Basis under applicable law, processing type, accountable owner |
| Can provided, observed, inferred, and others' data be separated? | Data catalog, lineage, and classification rules |
| Does eligible data reside in other systems or vendors? | System map and rights-support contacts |
| Checked mixed data and others' rights? | Scope analysis and grounded separation/limitation methods |
| Is format structured, commonly used, and machine-readable? | Valid JSON/CSV/XML and format documentation |
| Are schema, units, timezones, and code catalogs clear? | Data dictionary, versions, and sample imports |
| Complete records, right timeframe, no missing pages/duplicates? | Source reconciliation, counts, pagination tests |
| Free of tokens, system secrets, or out-of-scope fields? | Allowlists and sensitive-data tests |
| Requester verified proportionately to risk? | Policy-aligned auth/authorization records |
| Protected against cross-tenant access and ID guessing? | Authorization and download tests |
| Temp files and download tokens protected and expired on schedule? | Storage config, deletion, lifecycle tests |
| Clear explanation of excluded portions and valid reasons? | Response templates, request states, reviews |
| If direct transfer, is target controller properly verified? | Target auth workflow, channel, and scope |
| Minimized impact on others' rights during direct transfer? | Mixed-data checks and safeguards |
| Separated erasure requests from portability requests? | Two-right workflow with independent conditions |
| Audit logs sufficient without storing excessive personal data? | Audit template, permissions, retention |
| Tested Vietnamese Unicode, timestamps, nulls, commas, leading zeros? | Edge-case test suite and import trials |
| Re-verification mechanism after schema or vendor changes? | Change control, tests, and owners |
| Screened for PIA/DPIA or security risks when exporting sensitive data? | Assessment records where appropriate |

## 20. Common Misconceptions

**"The right to structured data means the company must send all account data."** False. Scope depends on the right, origin, processing basis/method, others' data, and applicable law.

**"PDF is machine-readable because computers can open it."** Opening on a computer differs from software reliably extracting and reusing structured records.

**"CSV or JSON automatically guarantees successful portability."** No. Schemas, data types, units, timestamps, relationships, completeness, and interoperability are still needed.

**"Inferred data counts the same as user-provided data."** Distinguish origin and right scope; under frameworks like GDPR, portability has specific conditions regarding provided data.

**"Once exported, source data must be deleted."** Portability and erasure are distinct workflows with separate conditions and exceptions.

**"Checking `user_id` in SQL alone is secure enough."** No. Verify requester identity, authorization, scope, delivery channel security, and cross-account isolation.

**"Any third-party name in a record requires denying everything."** Assess others' rights and freedoms under applicable law and apply proportionate balancing measures.

**"No recipient API means denying the right to receive a file."** Direct transfer conditions and file-receipt rights may differ; when direct transfer is infeasible, still assess file delivery duties within scope.

**"Sending a download link completes everything safely."** Leaked, unauthenticated, or non-expiring links expose packages to unauthorized access.

**"Encrypting data at a third party removes the need to govern the vendor."** Assess roles, actual access, export/retention/deletion capabilities, and rights-support terms.

**"All logs, tokens, keys, and internal notes can be exported since it's the user's account."** That creates security hazards and likely exceeds right scope.

**"Once transferred to a new app, the old app has zero obligations."** The old party still holds obligations over retained data, exports, and rights responses under applicable law.

**"Every country shares GDPR's portability criteria."** No. Cross-check effective legal frameworks and real conditions instead of applying one global template.

## 21. Self-Check Questions

1. A transaction app only offers PDF downloads of order lists. What must you check to evaluate whether it satisfies structured data portability?
2. Distinguish user-entered data, observed data, and model-generated predictive scores. Which group requires separate examination under GDPR-like portability rights?
3. Someone requests full chat history containing others' sensitive data. Which two extreme conclusions must the organization avoid?
4. Why can undocumented CSV columns and timezone-less timestamps hinder data reuse?
5. Why must an export package be treated as a new personal data object with retention limits and protections?
6. A user wants direct API transfer yet the receiving endpoint is unverified. What conditions must be checked before sending?
7. Why doesn't an internal export feature define statutory right scope?
8. An export misses 40% of events due to pagination limits. Is the bug in format, completeness, or both?
9. A user wants both to receive their data and delete their account. How do you separate the two workflows and possible exceptions?
10. After switching event store providers, which maps, data contracts, and tests must the team update to keep serving valid requests?

**Analysis framework:** Follow the chain **request → right & conditions → identity verification → data provenance/scope → others' rights → format & semantics → completeness/security checks → deliver or transfer to verified target → delete temp files → respond & log evidence**. If any step remains unclear, mark for review instead of guessing legal conclusions.

## Conclusion

**The right to receive structured data** aims at enabling individuals to receive and reuse their data in a **structured, commonly used, and machine-readable** format within the scope and conditions of applicable law. It differs from simply viewing profiles, differs from erasure, and does not automatically cover all inferred data or others' information.

To implement this right meaningfully, organizations must **understand data provenance and processing bases, classify scope, protect others' rights, choose reusable schemas, verify completeness and integrity, authenticate the right person and recipient, secure export packages, dispose of temporary copies, and keep appropriate evidence**. When those steps are built into architectures, data catalogs, APIs, and request workflows upfront, **Privacy by Design** empowers individuals to truly control and move their personal data without introducing new risks across the data lifecycle.
