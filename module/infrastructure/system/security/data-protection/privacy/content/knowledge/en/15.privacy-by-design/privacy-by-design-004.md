# Data Minimization by Design

## 1. Why Must Minimization Start Before Writing Code?

**Data minimization by design** is the practice of building products so that systems **collect, generate, transmit, use, share, and retain only the personal data genuinely necessary** to fulfill a specified purpose. Rather than collecting every field that might prove useful and trying to delete it later, the product team must justify the need for each data element **before implementation**.

Suppose an online learning platform needs to save progress so learners can resume a lecture. The system can store the **lesson ID and completed checkpoint**, without needing to record every mouse movement, every second of video playback, GPS location, browsing history, or full interaction contents. Once unnecessary fields enter SDKs, queues, data lakes, copies, and reports, removing them later is complex and creates risk for as long as they persist.

This lesson belongs to the **Privacy by Design** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. It connects across the full personal data protection lifecycle: purpose specification, collection reduction, transparency, legal basis, data subject rights, vendor sharing governance, retention, deletion, and privacy impact assessment.

### Learning Outcomes

After this lesson, learners can:

1. Explain minimization across **purpose, volume, precision, frequency, duration, linkability, and lifecycle**.
2. Translate product requirements into an inventory of **genuinely needed data**, rather than copying entire user profiles.
3. Design forms, APIs, databases, events, SDKs, logs, pipelines, and AI models around **not collecting or generating excess data**.
4. Distinguish collection reduction from **pseudonymization, encryption, hiding, sampling, aggregation, and post-collection deletion**.
5. Define **privacy defaults, data contracts, allowlists, retention, and rights-fulfillment mechanisms** from the architecture phase.
6. Test data protection invariants in CI/CD and measure effectiveness post-release.
7. Make trade-off decisions when minimization conflicts with product accuracy, security investigations, or retention duties.
8. Document necessity/proportionality assessments and screen for **PIA/DPIA** needs.

> **Legal scope:** GDPR provides a structured example of data minimization and data protection by design/default. Depending on where processing occurs, Vietnamese law and other frameworks carry distinct definitions, legal bases, duties, retention periods, and exceptions. Never treat an illustrative rule or timeframe in this lesson as a default compliance standard across all countries. Real implementations must cross-check **applicable law, specific purpose, and party roles**.

## 2. Essence: "As Little as Necessary," Not "As Little as Possible"

Data minimization is not a contest to cut as many database columns as possible. The goal is data that is **adequate, relevant, and limited to what is necessary** for the specified processing purpose.

For example, an authentication service may need minimal login events to detect anomalous activity and satisfy applicable obligations. Disabling all security logs just to reduce record counts can endanger users themselves. Conversely, logging entire request bodies, passwords, or tokens under the excuse "needed for security" is usually an unbounded design.

### 2.1. Reference Grounds from GDPR

- **GDPR Article 5(1)(c)**: data must be **adequate, relevant and limited to what is necessary** in relation to the purposes for which it is processed.
- **GDPR Article 5(1)(b)**: purposes must be specified, explicit, and legitimate; further processing must be evaluated under the applicable regime.
- **GDPR Article 5(1)(e)**: do not keep data in a form permitting identification of data subjects longer than necessary for the purposes, subject to applicable conditions/exceptions.
- **GDPR Article 25(1)**: requires appropriate technical and organizational measures for **data protection by design**, taking into account state of the art, cost, nature/scope/context/purposes, and risks.
- **GDPR Article 25(2)**: the **data protection by default** principle covers limiting **the amount of personal data collected, extent of processing, period of storage, and accessibility** per purpose; by default, data is not made accessible to an indefinite number of people without the individual's intervention.

Article 25 does not mean merely encrypting the database; it requires **product and data defaults** that protect privacy from the moment the system runs.

### 2.2. How Minimization Differs from Related Principles

| Principle | Core question | Example |
| --- | --- | --- |
| **Purpose limitation** | Why collect and use the data? | Use learning progress only for specified/permitted purposes |
| **Data minimization** | Which data and how much is needed? | Store only lesson ID and checkpoint sufficient to resume |
| **Accuracy** | Is data accurate and appropriately up to date? | Do not treat stale predictive labels as confirmed truth |
| **Storage limitation** | How long does data persist? | Delete temporary buffers per policy once no longer needed |
| **Security** | How to prevent unauthorized access or loss? | Access control, encryption, monitoring |
| **Transparency** | Does the individual understand the processing? | Disclose purpose, data categories, recipients, and rights |
| **Lawful basis/conditions** | Is performing this activity permitted? | Assess legal basis per individual purpose |

**Having a valid legal basis does not mean unlimited data collection is allowed.** Likewise, collecting less data does not automatically make an activity lawful.

## 3. Seven Dimensions of a Minimal Design

Do not check only the column count in a database. Look across all seven dimensions:

| Dimension | Design question | Minimization example |
| --- | --- | --- |
| **Data category** | Is this field needed at all? | Do not ask for date of birth if only checking age eligibility |
| **Granularity** | How precise must it be? | Use region instead of exact coordinates when sufficient for suggestions |
| **Frequency** | Must every action be logged? | Log completion events instead of clicks every second |
| **Collection duration** | When does recording start/stop? | Use location only when the user requests finding the nearest center |
| **Subject count** | Must it be collected from all users? | Collect only from users actively using an optional feature |
| **Linkability** | Must data tie to an identity or link across sources? | Aggregate statistics without user IDs where appropriate |
| **Lifetime and recipients** | Who holds it, and for how long? | Short-lived buffers, limited vendors, and scheduled deletion |

A system logging GPS hourly rather than per minute can still build a **highly detailed movement history over months**. Statistics with few fields yet carrying user IDs and exact timestamps can still profile learner behavior.

### 3.1. An Illustrative Quantitative Model

~~~text
Approximate scheduled records =
  number of tracked subjects
  × collection frequency per subject
  × actual collection duration

Actual volume and risk also depend on:
  field count, sensitivity, linkability,
  copies, recipients, retention duration,
  and impact upon breach or misuse.
~~~

Never use record count as the sole compliance metric. A single accurate record of a health condition or sensitive location can cause major harm despite low volume.

## 4. Why "Collect First, Filter Later" Is an Architectural Trap

A data field can traverse many systems once it leaves a device.

~~~mermaid
flowchart LR
    A[Form / SDK] --> B[API gateway]
    B --> C[Event queue]
    C --> D[(Business store)]
    C --> E[(Data lake)]
    D --> F[Dashboard]
    E --> G[Model / analytics]
    C --> H[Vendor]
    B --> I[Logs / APM]
    D --> J[(Backup)]
~~~

Deleting a field only on a dashboard leaves it in **API logs, message brokers, data lakes, vendors, models, and backups**. New copies can even be regenerated from an old pipeline.

| Late approach | Limitation |
| --- | --- |
| Collect every field then hide in UI | Raw data still exists and remains accessible |
| Collect every event then sample at collector | SDK and network already transmitted initial data |
| Keep everything then delete after seven days | Excess data persists for seven days and may get copied |
| Hash email right after collection | May still link individuals; original passed through the system |
| Reduce upload frequency only | Does not reduce data creation at the source |
| Send data to a "secure" vendor | Does not prove data is necessary or purpose is valid |

**Priority order:** Do not generate unneeded data → reduce precision/frequency/scope → process locally or aggregate where appropriate → restrict transmission and sharing → protect and limit retention of remaining data.

## 5. Work Backward from Function to Data: Core Design Method

Instead of starting from "what fields exist in the profile?", start from **what action or decision the system must perform**.

### Step 1: State a Specific Purpose

Poor: "We need analytics to improve the experience."

Better: "We need per-lesson completion rates to spot content causing trouble and decide whether to revise that lesson."

### Step 2: Identify Minimal Outputs

For example, to compute per-lesson completion rates, **valid starts and completions** may suffice depending on metric definitions. You do not automatically need **every learner's full navigation path**.

### Step 3: Find Minimal Inputs

You can use `lesson_started` and `lesson_completed` events with lesson ID, aggregated within an appropriate scope. If deduplication is required, choose a strictly necessary mechanism; do not keep permanent identifiers by default.

### Step 4: Evaluate Lower-Data Alternatives

- Can processing stay on-device and send only the result?
- Can group statistics or aggregated data be used?
- Can a binary signal replace an exact value?
- Can events replace every-second polling?
- Can the user enter a region instead of collecting location?
- Can the field be dropped entirely while the feature still works?

### Step 5: Verify Quality Requirements

Define **acceptable accuracy, latency, and failure cases**. For instance, saving checkpoints only at completion might lose progress on crash; evaluate sparser periodic checkpoints before jumping to per-second capture.

### Step 6: Record the Decision and Owner

A decision to "keep a field" requires **purpose, legal conditions, alternatives considered, risks, approver, and review trigger**. Never treat "might be useful someday" as a sufficient retention rationale.

## 6. Field-by-Field Decision Table

A **field-level necessity review** keeps product teams from adding fields just because a sample schema includes them.

| Proposed field | Purpose | Can drop? | Lower-data alternative | Illustrative decision |
| --- | --- | --- | --- | --- |
| Email | Sign-in and account recovery | Depends on auth mechanism | Federated identity provider with limited attributes | Keep if genuinely needed |
| Full legal name | Personalize greeting UI | Display name works | Optional nickname | Not required |
| Exact date of birth | Age threshold check | Usually full value unneeded | Age-group declaration or compliant eligibility check | Reduce granularity |
| Gender | General lesson recommendations | No clear basis | User-selected topics | Drop |
| GPS | Find nearest center | Yes | User enters city/district | Do not collect by default |
| Every-second clicks | Save video progress | Replaceable | Meaningful checkpoints | Drop continuous capture |
| Completed lesson ID | Save progress | Required for feature | Minimal status event data | Keep for valid duration |
| Health data | General course delivery | Usually unneeded | Collect support needs only when requested by individual | Do not ask in general sign-up |
| User ID in latency histogram | Measure team performance | Usually unneeded | Histogram by service/route | Drop user ID label |
| Request body in debug logs | Troubleshoot errors | Raw body usually unneeded | Error code, normalized route, and request ID | Do not log full body |

These are **illustrative decisions**, not universal product rules. For example, date of birth may carry a specific legal or business purpose; in that case, define exact necessity and applicable conditions.

### 6.1. Classifying a Field

Each field can be tagged:

- **REQUIRED:** the specific purpose cannot be fulfilled without it after evaluating alternatives.
- **OPTIONAL:** adds supplemental benefit while core functionality still works; evaluate conditions and choices properly.
- **DERIVED:** computable from other data; examine whether storing the derived value is truly needed or can be computed on demand.
- **NOT_NEEDED:** necessity unproven; do not collect.
- **PROHIBITED/OUT_OF_SCOPE:** must not be processed under current purposes/conditions.

A `REQUIRED` tag **does not automatically mean** processing is lawful; legal basis and applicable conditions still apply.

## 7. "Data Need Card" Framework Before Feature Development

Every processing flow should have a concise, easy-to-review card:

| Item | Question to answer |
| --- | --- |
| Purpose ID | What is the specific purpose and its boundaries? |
| Affected people | Whose data is collected — children or vulnerable groups? |
| Required output | What must the system decide or return? |
| Data fields | Which fields are genuinely needed and why? |
| Source | User-entered, device, another system, or inferred? |
| Frequency/window | How often, from when until when? |
| Precision | How granular are timestamps, locations, or values? |
| Linkage | Need individual IDs or only statistics/aggregates? |
| Processing basis | Basis/conditions under applicable law |
| Recipients | Internal, processors, independent parties, processing regions |
| Retention/deletion | How long and deleted in which locations? |
| Rights/choices | Access, rectify, delete, withdraw consent, object… |
| Alternatives tested | Which lower-data options were tried? |
| Quality constraints | Error margin, latency, minimal coverage |
| Approval/review trigger | Who approves and when must it be revisited? |

**The output of this step is a testable decision**, not just descriptive prose. If a schema adds a field missing from the card, the review workflow should catch it prior to deployment.

## 8. Privacy by Default in Forms and User Experience

Registration forms easily over-collect because designers want "complete info upfront."

### 8.1. Minimalist Registration Form

**Poor design:** demanding legal name, full date of birth, gender, occupation, address, phone number, employer, avatar, and interests from anyone wanting to try one course.

**Better design:** ask only for information needed to create and run the account under the assessed model. Optional information is separated, explained by purpose, and requested only at the specific feature needing it.

Examples:

- Account registration: authentication and contact details needed for the service.
- Requesting a certificate with legal name: ask exact name when the user selects certificate issuance, if needed.
- Finding nearest facility: allow entering an area; ask location only when the user chooses location lookup.
- Accessibility adjustments: ask for specific accommodation needs, avoiding demands for full medical diagnoses.
- Lesson suggestions: let users select topics of interest rather than defaulting to deep inference across all behavior.

### 8.2. Progressive Disclosure / Collection

**Progressive collection** means requesting data only when the user actually uses a feature requiring it. This avoids storing data about users who never touch that feature.

~~~mermaid
flowchart TD
    A[Learner creates minimal account] --> B[Studies basic lessons]
    B --> C{Requests certificate?}
    C -->|No| D[Do not collect certificate info]
    C -->|Yes| E[Explain need and collect required fields]
    B --> F{Selects find center near me?}
    F -->|No| G[Do not collect GPS]
    F -->|Yes| H[Allow area input or use location under conditions]
~~~

**Note:** On-demand collection still requires an appropriate legal basis/conditions and contextual notice. Clicking a button does not automatically equal valid consent for every purpose.

### 8.3. Safe Defaults for Optional Fields

- Optional fields are not styled to look mandatory.
- Analytics/marketing features are not pre-enabled just to boost collected data.
- Additional purposes are not bundled as conditions to finish unrelated tasks.
- Abandoned form values are not retained longer than necessary.
- Form inputs do not automatically flow into analytics or logs.

## 9. Minimal APIs: Allowlists Instead of Accepting Whole Objects

A common cause of over-collection is the frontend sending **the entire user object** in every API request, even when the endpoint needs only a few fields.

### 9.1. Example to Avoid

~~~json
{
  "user": {
    "id": "learner-101",
    "email": "learner@example.invalid",
    "full_name": "Nguyen A",
    "date_of_birth": "2000-01-01",
    "health_note": "private-example",
    "marketing_segment": "segment-4",
    "phone": "masked-example"
  },
  "lesson_id": "lesson-08",
  "progress": 0.75
}
~~~

The progress-saving endpoint does not need most of those attributes. Excess data passes through API gateways, logs, traces, retries, and observability tools.

### 9.2. Purpose-Fit Request Design

~~~json
{
  "lesson_id": "lesson-08",
  "checkpoint": 0.75
}
~~~

User identity should be **resolved from an appropriate backend authentication context** when needed, never allowing clients to supply someone else's ID arbitrarily.

### 9.3. Schema Validation Pseudocode

~~~text
allowed = {"lesson_id", "checkpoint"}

function saveProgress(authenticatedContext, request):
    assert authenticatedContext.isValid
    assert request.keys is subset of allowed
    assert request.lesson_id is valid_for_subject
    assert request.checkpoint is within_allowed_range

    subject = authenticatedContext.subject
    write_only_necessary_progress(subject, request)
    do_not_log_full_request_body()
~~~

Real systems also need authorization, tenant checks, anti-abuse limits, and processing conditions. **An allowlist on one endpoint does not make the whole system minimal**; adapters and SDKs still require review.

### 9.4. Mass Assignment and Over-Posting

If an API automatically binds every body field onto a model, clients can send unrequested attributes. Enforce strict schemas and accept only designed fields. This simultaneously **reduces over-collection** and mitigates security risks where clients overwrite unauthorized attributes.

## 10. Minimal Database Schemas and Avoiding "Columns for the Future"

Questions to ask in database reviews:

1. Does this column have a purpose and an owner?
2. Can it be computed on demand instead of persisted permanently?
3. Does it need a foreign key to a user, or is group-level sufficient?
4. Can a binary status or category code replace free text?
5. Which purpose does the retention period match?
6. Which indexes, archives, replicas, or copies carry the value?
7. Which roles will access the field?
8. Upon account deletion or choice withdrawal, how does the system handle the column?

### 10.1. Data Model Example

~~~text
learning_progress
  account_id      -- links progress to the right account
  lesson_id       -- identifies the lesson
  checkpoint      -- resume point
  updated_at      -- sync and conflict resolution per design

Do not add automatically:
  exact_gps
  full_browser_history
  health_note
  arbitrary_device_fingerprint
  full_request_payload
  marketing_profile
~~~

**`updated_at`** is also temporal data capable of revealing study habits. Define precision and retention by purpose rather than assuming maximum timestamp precision is always better.

### 10.2. Free-Text Fields Easily Capture Unintended Data

A box labeled "Any extra notes about the learner" can end up holding medical records, family member info, subjective remarks, or third-party secrets. Whenever needs can be expressed with **support-need codes and bounded notes**, avoid uncontrolled free-text fields.

If notes are genuinely necessary, design must bound purpose, input/view permissions, guidance against out-of-scope entries, safeguards, and retention.

### 10.3. Separate Data by Lifecycle

Do not use the same permanent table for **active business state** and **raw temporary analytics events** when they require different retention schedules and access controls. Partitioning by purpose makes rights fulfillment, deletion, and protection effective.

## 11. Event Analytics: Design Specific Events, Not Capture Everything

Product teams often turn on auto-track and collect clicks, scrolls, URLs, device info, identifiers, text contents, or even session replays. That data can far exceed statistical needs.

### 11.1. Work Backward from Analytics Questions

| Question | Sufficient data | Not needed by default |
| --- | --- | --- |
| Which lessons frequently go unfinished? | Start/completion counts by lesson ID | Full clickstream |
| Which pages load slowly? | Latency histograms by normalized route | Email and user ID on every metric |
| Do users resume courses? | Business checkpoints | Continuous mouse tracking |
| Which button is hard to find? | Usability testing or targeted events when appropriate | Session replay for all users |
| Are errors spiking on one app version? | Error code, version, aggregate count | Full request body or tokens |

### 11.2. Event-Driven Capture Instead of Polling

If the goal is knowing when a lesson finishes, emit a **valid completion event**. Avoid polling every second to check if the learner is "still studying" unless a feature genuinely depends on that update cadence.

Periodic checkpoints may be needed for crash recovery. Pick the interval based on **acceptable progress loss**, not an arbitrary constant.

### 11.3. Field Limits in Event Contracts

~~~yaml
event: lesson_completed
purpose: learning_completion_metrics
fields:
  lesson_id:
    required: true
  completion_status:
    required: true
  account_id:
    required: false
    justification: include_only_if_required_for_valid_deduplication
excluded:
  - user_email
  - health_information
  - raw_page_text
  - full_url_with_query
  - exact_location
  - authentication_token
~~~

In live operations, event contracts should also specify **owner, version, processing basis, emission trigger, retention criteria, and recipient list**. Never treat an account ID as non-sensitive merely because it is not a name.

## 12. Logs, Metrics, and Traces Under Privacy by Design

Minimization must start at the **logging interface and telemetry instrumentation**, not merely inside the log store.

### 12.1. Data That Should Not Be Logged by Default

- Passwords, OTPs, login tokens, session cookies, or secrets.
- Full Authorization headers.
- Full request/response bodies, especially health or learner info.
- URLs containing emails, tokens, private searches, or personal query parameters.
- Unsubmitted form inputs or free-text entries.
- Personal attributes in metric labels creating per-individual time series.
- Trace baggage carrying unneeded cross-service identifiers.

### 12.2. Replace with Essential Technical Details

~~~json
{
  "service": "learning-api",
  "route_template": "/lessons/{id}/progress",
  "http_status": 500,
  "error_code": "PROGRESS_WRITE_FAILED",
  "trace_ref": "trace-example-123",
  "application_version": "v2"
}
~~~

This example still requires evaluating **whether `trace_ref` links to a user**, retention limits, and access permissions. Yet it avoids automatically logging emails, locations, study contents, or tokens.

### 12.3. Group-Level Metrics

Instead of emitting labels like:

~~~text
api_latency{email="learner@example.invalid"} = 230ms
~~~

Use:

~~~text
api_latency{service="learning-api", route="/lessons/:id"} = histogram
~~~

When sufficient for quality measurement, metrics **do not need per-individual series**. However, very small cohorts, rare labels, or combining multiple metrics can still enable identification inference; assess group sizes and linkage risks.

### 12.4. Do Not Mechanically Turn Off Security Logs

Certain authentication, access, and critical change events may be necessary for security or obligations. **Minimize fields, restrict access, separate log types, and set retention schedules**, rather than invoking minimization to strip essential security events and leave users unprotected.

## 13. SDKs and Vendors: Minimization Starts Before Transmission

An SDK can silently send IPs, user agents, advertising IDs, page URLs, app-open events, or form inputs even when your own code invokes just one small function.

### 13.1. Before Installing an SDK

Ask:

1. Which specific purpose requires the SDK? Can it be done with lower-data internal metrics?
2. Which fields are collected **automatically**?
3. Does it collect in the background, record session replays, or perform cross-device tracking?
4. When processing conditions are unmet or the user withdraws choice, does the SDK **truly stop**?
5. Is the recipient a controller, processor, or subprocessor?
6. Does the vendor process data to improve its own products or share further?
7. Where is data stored and accessed? Are there cross-border transfers?
8. Can field scope, frequency, duration, and retention be configured and bounded?
9. Can data be deleted or retrieved to fulfill rights?
10. How are SDK version changes monitored?

### 13.2. Inspect Actual Network Traffic

Vendor documentation does not replace testing. Using **synthetic accounts and dummy data**, observe browser/mobile requests before and after enabling features, inspecting fields and destinations; never leak real data into uncontrolled test environments.

### 13.3. Priority Order

If the purpose is unneeded or conditions are unmet, **do not load/initialize the SDK**. If needed, configure with allowlists and time limits. If the function can run on self-managed aggregate statistics, consider that over sending personal data to another party.

## 14. Reducing Precision and Linkability

A field may be meaningful conceptually without needing **full precision**.

### 14.1. Location Examples

- Finding centers near an area: user-entered city/district can suffice.
- Displaying turn-by-turn navigation: exact coordinates may be needed in-session, with clear stop triggers and bounds.
- Regional demand statistics: regional aggregates may suffice.

Do not assume district/city is always harmless; **distinctive areas combined with other data** can still create inference risk.

### 14.2. Age Examples

A system may only need to know whether an individual meets an age threshold for a feature. Consider eligibility confirmation, age bands, or appropriate verification services rather than retaining exact dates of birth, depending on legal requirements and needed assurance.

### 14.3. Time Examples

If reports only need the **day** a learner completed a lesson, millisecond timestamps may be unnecessary. Conversely, transaction handling or sync may require exact timestamps; document the rationale when needed.

### 14.4. Avoid Cross-Context Identifiers

A single shared ID spanning learning, marketing, health, and partners makes joining data trivial, creating unwanted **cross-purpose profiles**. Consider **purpose-scoped IDs**, controlled tokenization, and limits on joining across systems.

## 15. Pseudonymization, Hashing, and Anonymization Do Not Replace Non-Collection

### 15.1. Exact Distinctions

| Technique | Meaning | Key reminder |
| --- | --- | --- |
| **Non-collection** | Data is never created or received | Often the strongest measure when no necessary purpose exists |
| **Granularity reduction** | Using less precise information | Can still be personal data when combined |
| **Pseudonymization** | Replacing identifiers with codes while protecting linkage info separately | Often remains personal data |
| **Hashing** | Applying a hash function to data | Email hashes can still match or be guessed; not automatically anonymous |
| **Aggregation** | Summarizing into statistics | Small cohorts and repeated queries can still leak inferences |
| **Effective anonymization** | No longer reasonably identifiable in the assessed context | Requires assessing re-identification risk, not merely renaming fields |
| **Encryption** | Preserving confidentiality at rest/in transit | Data still exists, is processed, and requires legal basis |
| **Deletion** | Removing when basis/purpose ends | Deleting later does not legitimize prior over-collection |

### 15.2. Why Hashing Emails Is Insufficient

If the same email is hashed with the same algorithm/settings, the digest can link events across sources. Given predictable input spaces like emails, others can also mount dictionary/matching attacks. Never claim "all events are anonymous because emails are hashed."

### 15.3. Evaluate Needed Linkage Level

If the goal is merely knowing total learners who completed a course, design group statistics or time-bounded deduplication **without keeping learner identities in long-term analytics stores**. Where identification is needed for certificates, separate the **business certificate store** from the **aggregate metrics store**.

## 16. Aggregation and Local Processing

**Edge/on-device processing** can reduce data transmitted to and stored on servers.

For example, an app calculates lesson completion ratio in-session on the device and sends a completion event when criteria are met. The organization does not need every button tap or mouse move to compute that result.

However:

- Raw data may still be **collected and stored on the device**; if personal data, assess processing there.
- Offline buffers/queues can extend retention duration.
- Shared devices can expose local data if unprotected.
- Result reporting must avoid attaching unnecessary identifiers or metadata.
- Never use a "local processing" label to mask that another SDK still streams data to a vendor.

### 16.1. Aggregate Statistics Are Not an Absolute Shield

A report stating "one person in this group has a medical condition" can disclose information without naming anyone. When building aggregate tables, evaluate **group size, rare attributes, overlapping queries, and cross-time differencing**. Techniques such as publication thresholds or differential privacy can help in some scenarios, but must be designed and validated; never label anything "guaranteed anonymous" lightly.

## 17. AI/ML: Minimize from Training Sets to Outputs

A lesson recommender may require info about learner interests. There is no default justification for feeding full financial records, health status, location, or chat histories into training pipelines.

### 17.1. Purpose Before Features

| Model question | Data option | Fields to avoid unless justified |
| --- | --- | --- |
| Suggest next lesson | Completed lessons, self-selected topics | GPS location, medical records, contacts |
| Detect video playback errors | Error code, version, needed device type | Email, chat transcripts, request bodies |
| Predict learning support needs | Assessed business data, relevant criteria | Inferring health conditions from unreliable behavior |
| Find relevant Q&A content | Essential query text from the session | Entire personal history if unnecessary |

### 17.2. Minimize the Pipeline, Not Just the Input Table

Examine every stage:

~~~mermaid
flowchart LR
    A[Permitted data source] --> B[Minimal feature selection]
    B --> C[Bounded preprocessing]
    C --> D[Feature store]
    D --> E[Training/inference]
    E --> F[Outputs and logs]
    F --> G[Retention, rights, and deletion]
~~~

Key questions:

- Must the model **link to an individual** or only predict at a group level?
- Which training set items are personal data?
- Does it generate **embeddings, health labels, or sensitive inferences**?
- Does the provider have rights to use data for its own purposes?
- Does data appear in prompt logs, model evaluations, caches, and benchmarks?
- When an individual exercises rights or withdraws consent under conditions, can relevant data/flows be located?
- If AI outputs significantly affect individuals, do additional transparency/review duties apply?

### 17.3. Separate Functional Data from Training Data

A learner asking a chatbot study questions does not mean full conversations should automatically be kept long-term to train new models. **Answering the current query** and **improving general models** can be two distinct purposes requiring separate evaluation.

### 17.4. Do Not Promise Absolute Unlearning

Removing data from datasets, embeddings, and trained models are different engineering problems. Assess against technical reality and applicable obligations. Design **lineage, access controls, dataset versioning, and rights-support workflows** upfront rather than discovering upon a request that the model has no control mechanisms.

## 18. Limiting Recipients: Even Minimal Data Must Go Only to the Right Parties

A field may be needed for functionality yet **unnecessary for all recipients**.

For instance, email used for course notifications must not appear in operations latency metrics. Classroom accessibility needs might translate into **enable captions**, without sending medical diagnoses to every instructor.

### 18.1. Sharing Matrix by Purpose

| Recipient | Task | Potentially needed info | Not needed by default |
| --- | --- | --- | --- |
| Learning service | Save progress | Account ref, lesson, checkpoint | Health data, marketing segments |
| Email processor | Deliver transactional mail | Contact address and message content | Full study history and profiling |
| Support team | Resolve specific request | Ticket-relevant data per permission | All profiles of all learners |
| Analytics vendor | Assessed statistics | Minimal events/groupings | Tokens, emails, raw page text |
| Operations team | Fix technical bugs | Error codes, service state | Private personal profiles |
| Instructors | Teach and assess | Learning info needed for class | Medical history or ad data |

### 18.2. Privacy by Default Includes Accessibility

GDPR Article 25(2) emphasizes not only data volume, but also **extent of processing, storage period, and accessibility**. A database holding just three fields that grants read access to the whole company is still a poor default design.

### 18.3. Contracts Do Not Replace Configuration

A DPA or contract can restrict a processor's purposes, yet you must still inspect **payloads, APIs, logs, storage regions, subprocessors, and actual permissions**. You cannot rely solely on "the vendor guarantees compliance" to conclude there is no excess sharing.

## 19. Retention-by-Design: Decide Lifetimes Before Creating Tables

A data field must not persist indefinitely simply because engineers never scheduled deletion.

### 19.1. Design Upfront

For every dataset:

1. For **how long** does the purpose still require the data?
2. Are there statutory obligations or security requirements mandating separate retention?
3. When the user ends a session, withdraws a choice, or deletes their account, what changes?
4. In which **databases, queues, caches, logs, warehouses, exports, backups, and vendors** does the data live?
5. Which TTLs, lifecycles, purge jobs, or deletion operations enforce limits?
6. Are controls in place to prevent old records from returning after **restore/replay**?
7. What evidence shows the deletion schedule operates?

### 19.2. Distinguish Time Horizons

| Concept | Example |
| --- | --- |
| Collection duration | Record progress only while actively studying |
| Collection frequency | Checkpoints at necessary intervals |
| Sync window | Upload when online within reasonable temporary bounds |
| Business retention | Store progress per account policy |
| Log retention | Store technical events per operational policy |
| Backup retention | Expire snapshots per recovery cycle |

Increasing the sync interval does not automatically reduce collection frequency; deleting after seven days does not justify capturing every second; stopping collection does not delete previously stored records.

### 19.3. Do Not Apply One TTL to All Data

Invoices, security events, study progress, analytics, and temporary buffers have **different purposes, bases, and lifetimes**. Define schedules per purpose/dataset and valid exceptions, rather than "keep everything 5 years just to be safe."

## 20. Designing for Data Subject Rights from the Start

A system with less data that still cannot locate, explain, or delete required copies struggles to fulfill rights.

### 20.1. Potentially Relevant Rights

- Right to be informed / transparency.
- Right of access and to receive information or copies per law.
- Right to rectify inaccurate data.
- Right to erasure under applicable conditions.
- Right to restrict or object to processing where appropriate.
- Right to withdraw consent when processing relies on consent.
- Right to data portability and other rights if mandated by law.

### 20.2. How Data Minimization Supports Rights

| Minimal design | Benefit for fulfilling rights |
| --- | --- |
| Purpose ID per flow | Know which activities must stop when choices change |
| Data inventory with owners | Locate data needing access/erasure |
| Not collecting unneeded fields | Less data to govern and account for |
| Partitioned stores with dedicated retention | More accurate purpose-scoped deletion/restriction |
| Limited recipients | Fewer parties to coordinate requests across |
| Clear schemas and labels | Easier to return understandable data |
| No PII in raw logs | Fewer hard-to-find/delete copies |
| Scoped by subject/tenant | Lower risk of disclosing to the wrong person |

### 20.3. Avoid Two Extremes

**Avoid:** Stripping linking info to the point you can no longer identify a requester's records or meet valid obligations.

**Also avoid:** Storing one cross-system identifier everywhere solely to make DSARs convenient, regardless of purpose and linkage risks.

An appropriate architecture supports **finding data via protected identifiers**, with clear purpose boundaries, permissions, and lifetimes.

## 21. Consent and Choice: Optional Must Mean Truly Optional

If an activity relies on consent, Privacy by Design must ensure the system can **avoid collecting data before conditions are met**, and **stop future collection/processing** when an individual withdraws within legal scope.

### 21.1. Separate Purposes Directly in Architecture

~~~text
learning_core: separate basis and conditions per activity
optional_marketing: separate choice/basis
optional_analytics: separate choice/basis
optional_recommendations: separate choice/basis
security_logging: separate purpose/basis/limits
~~~

Never use a single `consent_all=true` flag to govern all flows. Track **purpose, state, timestamp, scope, notice version, and recipients**.

### 21.2. When Withdrawing a Purpose

- Stop collection and processing points dependent on the withdrawn consent.
- Coordinate relevant SDKs, queues, vendors, and background tasks.
- Do not indiscriminately delete core data backed by an independent legal basis.
- Assess what previously collected data must be deleted, restricted, or retained under law and exceptions.
- Never re-enable tracking on refresh or SDK update.
- Record minimal evidence and cease relying on stale state.

Withdrawing consent **differs from an erasure request**, and does not retroactively make prior lawful processing unlawful under GDPR Article 7(3). Still, it is no excuse to continue activities resting solely on the withdrawn consent.

## 22. Sensitive Data and Vulnerable Groups

Health data, biometrics, location in sensitive contexts, children's data, or inferences about private traits can create major consequences even from a single field.

### 22.1. Ask "Can We Avoid Collecting It?" Before "How Do We Encrypt It?"

For example, to support deaf learners, the system may need a setting to **enable captions/communication support**, without needing medical records confirming a diagnosis. If processing health data is genuinely necessary, define **exact purpose, recipients, permissions, and supplementary legal conditions**.

### 22.2. Children

Do not automatically collect detailed behavioral data from all children to build achievement or health prediction profiles. Assess age rules, legal representatives, voluntariness, accessible transparency, and heightened safeguards where appropriate. Core features should work with minimal data, avoiding coercive optional choices.

### 22.3. Prevent Sensitive Inferences from Seemingly Ordinary Data

Article browsing history, active hours, search keywords, or quiz results can be used to infer health, personal circumstances, or sensitive preferences. **Few input fields do not guarantee non-sensitive outputs.** Examine labels, scores, features, and decisions generated from data.

## 23. Integrating Data Minimization into the Development Lifecycle

Instead of a single privacy check right before release, embed **checkpoints at every SDLC stage**.

~~~mermaid
flowchart LR
    A[Idea / business goal] --> B[Purpose & necessity review]
    B --> C[Data Need Card]
    C --> D[Architecture & data flow]
    D --> E[Schema / API / event contracts]
    E --> F[Build & tests]
    F --> G[Privacy/security review]
    G --> H[Release]
    H --> I[Telemetry, retention & change monitoring]
    I --> B
~~~

### 23.1. Discovery and Product Definition

Minimal outputs:

- Specific purpose and affected groups.
- Questions/outputs the data serves.
- Approaches needing no personal data or less data.
- Minimum quality requirements.
- Notable risks and legal bases/conditions needing assessment.

### 23.2. Architecture Design

Outputs:

- Data diagram from **source → processing → storage → recipient → deletion**.
- Inventory of fields, precision, frequency, duration.
- Default permissions and choice checkpoints.
- Retention, backups, exports, recipients, and transfer conditions.

### 23.3. Implementation

Outputs:

- Strict schemas and allowlists.
- No default logging of request bodies or secrets.
- SDK configs restricting collection.
- Role- and purpose-based authorization.
- TTLs and lifecycles.
- APIs for rights handling and halting processing when needed.

### 23.4. Testing and Release

Outputs:

- Tests verifying data contracts, payloads, precision, duration, and recipients.
- Security checks and tests rejecting fields outside allowlists.
- Verification that transparency notices match the system.
- PIA/DPIA screening results.
- Reviewer/owner sign-offs.

### 23.5. Operations

Outputs:

- Monitoring new fields in events and SDK updates.
- Auditing copies in logs, queues, and exports.
- Retention purges and deletion verification.
- Periodic reviews of whether current fields **remain necessary**.

## 24. Data Contracts: Turning Privacy Decisions into Machine Constraints

A data contract is a technical agreement on **which fields may cross a boundary**. To support Privacy by Design, contracts should carry metadata on purpose and ownership.

~~~yaml
# Illustrative template: populate with real conclusions and configs before production.
contract_id: learning_progress_v1
owner: learning_product_team
purpose: resume_from_last_meaningful_checkpoint
data_subjects:
  - authenticated_learner
allowed_fields:
  lesson_id:
    type: string
    required: true
    reason: identify_the_lesson
  checkpoint:
    type: number
    required: true
    reason: resume_playback
  updated_at:
    type: timestamp
    required: true
    reason: resolve_sync_conflict
forbidden_fields:
  - email
  - exact_location
  - health_notes
  - raw_page_text
  - authentication_token
collection:
  trigger: meaningful_progress_event
  frequency: justified_by_resume_accuracy_tests
  stop_condition: lesson_completed_or_session_closed
identifiers:
  account_reference: resolved_from_authenticated_backend_context
recipients:
  - approved_progress_service
retention:
  schedule: approved_purpose_specific_policy
  deletion: verified_in_primary_and_relevant_copies
legal:
  basis_and_conditions: documented_before_release
  transparency: mapped_to_current_notice
  rights: integrated_with_rights_request_workflow
review:
  triggers:
    - purpose_change
    - new_field
    - new_vendor
    - changed_retention
    - changed_tracking_frequency
~~~

Placeholders like **documented_before_release** or **approved_purpose_specific_policy** are items to complete, **not** compliance confirmations if left as-is.

### 24.1. Contracts Must Live Alongside Code

If a pull request adds `full_name` to an event, CI or code review should flag that the contract forbids it. If a vendor silently adds fields inside an SDK, **runtime flow tests** are needed because static schemas cannot catch everything outside the backend.

## 25. Protection at the Source and Processing Layers

Good architecture layers defenses, with the earliest layer delivering the highest value.

| Layer | Control | Limitation |
| --- | --- | --- |
| **UI/client** | Request only needed fields; no excess auto-tracking | Clients can be tampered with; backend must validate |
| **API gateway** | Limit payloads, routes, and logs | May have already received excess data from client |
| **Backend** | Allowlists, purpose gates, least privilege | Does not control SDKs transmitting straight to vendors |
| **Collector** | Filter fields, check schemas, sample appropriately | Data already crossed network/buffers |
| **Data warehouse** | Partition by purpose, reduce linkage, TTLs | Raw data may linger in upstream sources |
| **Vendor** | Instructions, configs, rights, deletion | Depends on verifiability |
| **Backup/export** | Lifecycles, encryption, access limits | Does not replace excluding fields upfront |

**Defense in depth is not an excuse to over-collect.** Downstream filters are fallback safeguards against mistakes; core decisions belong before unneeded data is created or sent.

## 26. CI/CD and Automated Tests for Data Minimization

To ensure a principle is truly applied, turn it into **testable invariants**.

### 26.1. Illustrative Invariants

~~~text
For every optional_analytics_event:
    purpose_conditions_satisfied == true
    event.fields subset_of approved_contract.fields
    event.has_no_secrets == true
    event.recipient in approved_recipients

For every progress_save_request:
    request.fields subset_of {"lesson_id", "checkpoint"}
    subject resolved_from_auth_context
    no_raw_request_payload_in_logs

For every privacy_disabled_session:
    optional_sdk_event_count == 0
    no_pending_optional_events_sent_after_stop

For every dataset:
    owner_exists
    purpose_exists
    retention_policy_exists
    rights_handling_exists
~~~

These are descriptive rules. Assertions like "never leak any PII" are hard to prove exhaustively with regexes alone; combine **schema allowlists, static analysis, dynamic tests, reviews, and synthetic test data**.

### 26.2. Types of Tests

1. **Schema tests:** send unexpected fields to APIs; backend rejects or strips per approved design without storing/logging.
2. **Payload tests:** inspect actual JSON sent to collectors, vendors, and logs.
3. **Lifecycle tests:** app pause, offline, crash, logout, and choice withdrawal; system emits no out-of-scope data.
4. **Retention tests:** expired records cleaned per policy, including queues and controllable copies.
5. **Access tests:** only roles needing data can access it.
6. **Rights tests:** data can be accessed, rectified/deleted/restricted under conditions.
7. **Vendor regression tests:** SDK upgrades do not silently enable auto-track, add fields, or change destinations.
8. **AI tests:** prompts, features, and logs carry no out-of-purpose sensitive fields.
9. **Re-identification review:** for aggregated/pseudonymized data, evaluate contextual linkage risk.
10. **Quality tests:** data reduction does not break critical functionality or safety.

### 26.3. Testing with Synthetic Data

Never put real learner data into QA just to verify whether a filter catches emails or tokens. Use **structured synthetic values** and simulate prohibited fields across payloads, logs, and exports.

### 26.4. Do Not Over-Trust PII Scanners

Pattern scanners can catch emails or phone numbers, yet **miss many types of private data, inferred attributes, encrypted keys, or indirect linkage risks**. A "DLP scan PASS" proves only what that scanner checked, not that all processing is minimal.

## 27. When to Screen for PIA/DPIA

**Privacy Impact Assessment (PIA)** and, under applicable frameworks, **Data Protection Impact Assessment (DPIA)** analyze risks to individuals before deploying high-impact activities. Data minimization is an important safeguard, but **does not replace impact assessment** when law or policy requires one.

### 27.1. Signals Warranting Deep Assessment

- Collecting health, biometric, or special/sensitive data categories.
- Continuous behavioral tracking, precise location, or cross-device tracking.
- Processing data of children/vulnerable individuals at significant scale.
- Profiling, capability scoring, or automated decisions with major individual impact.
- Combining separate datasets into deep profiles.
- Using data in AI systems capable of sensitive inference.
- Sharing across many parties, cross-border transfers, or vendor independent use.
- Inability to stop collection or delete data due to legacy architecture.
- Features risking stigma, exclusion, or harm if disclosed.

### 27.2. Sample Risk Register

| Activity | Risk to individuals | Design-time reduction |
| --- | --- | --- |
| Full click history collection | Detailed behavioral tracking, habit inference | Log only meaningful events; aggregate where appropriate |
| Continuous GPS capture | Exposes routines, home, sensitive venues | Capture only on request; allow area entry |
| Sending transcripts to out-of-scope AI | Exposes private content, out-of-purpose reuse | Send only needed snippets, configure vendor, control logs |
| Single cross-source ID | Deep cross-purpose profile linkage | Purpose-scoped IDs and permissioned mappings |
| Leaving SDK auto-track on | Collects unapproved fields | Block initialization, allowlists, network tests |
| Collecting excess learner ID docs | Identity fraud risk | Verify only at needed level; keep no extra copies |
| Missing queue TTLs | Temporary data lingers unexpectedly | TTLs, purges, dead-letter monitoring |
| Indefinite AI feature retention | Long-term profiling, hard to fulfill rights | Feature retention and lineage |
| Health labels inferred from lessons | Inaccurate inference, stigma | Never generate labels without proven purpose/conditions |

Each risk requires reviewing **impact severity, likelihood, affected people, mitigations, residual risk, and decision authority**. Never assume a project having a PIA document makes every field valid.

## 28. Capstone Scenario: Redesigning the EduJourney Platform from Scratch

### 28.1. Product Requirements

**EduJourney** is a hypothetical e-learning platform offering:

1. Registration and sign-in.
2. Saving video progress.
3. Recording lesson completion and issuing certificates.
4. Suggesting the next lesson.
5. Measuring errors and performance.
6. Sending optional course newsletters.
7. Letting learners find the nearest practice center.

The engineering team initially plans to install a default analytics SDK, save every-second timestamps, keep GPS on whenever the app is open, pass the whole learner profile through every API, and keep raw events in a data lake long-term "for future research."

### 28.2. Separating Purposes

| Feature | Required output | Lower-data design |
| --- | --- | --- |
| Sign-in | Access to the right account | Only data needed for auth and recovery mechanisms |
| Save progress | Resume from last checkpoint | Lesson ID, checkpoint, needed sync timestamp |
| Completion/certificate | Verify completion and issue certificate | Completion status; legal name only if needed for certificate |
| Lesson suggestions | Recommend relevant content | Completed lessons or self-selected topics under assessed purpose |
| Performance | Spot slow errors, timeouts | Error code, normalized route, service histograms |
| Newsletter | Send mail to eligible users | Email and purpose-specific choice state |
| Location finder | Return list near area | Area input or location only upon user request |

### 28.3. Data Flow Diagram After Minimization

~~~mermaid
flowchart TD
    USER[Learner] --> APP[Web/mobile]
    APP --> ACC[(Account: necessary info)]
    APP --> PROG[Event-based checkpoints]
    PROG --> STORE[(Progress store)]
    APP -->|Valid choice| REC[Recommendations from limited data]
    APP -->|Find near me request| GEO[Short-lived session location or manual area]
    APP -->|On error| LOG[Bounded technical logs]
    APP -->|Newsletter per conditions| MAIL[Email processor]
    STORE --> RIGHTS[Rights workflow and retention schedule]
    ACC --> RIGHTS
    REC --> RIGHTS
    LOG --> RIGHTS
    MAIL --> RIGHTS
~~~

### 28.4. Stop Conditions and Sharing Limits

- GPS is captured only in appropriate contexts and stops once no longer needed.
- Optional analytics does not initialize before processing conditions are satisfied.
- Progress APIs do not pass health records, emails, or marketing tags.
- Error logs contain no tokens, sensitive full URLs, or raw bodies.
- Email provider receives only data needed to send messages.
- Recommendation pipelines do not automatically ingest full chat and interaction histories.
- Raw data unneeded for specified purposes is not dumped into the data lake "for the future."
- Every store and vendor has retention limits, permissions, deletion mechanisms, and rights workflows.

### 28.5. Before / After Comparison

| Dimension | Initial design | Redesigned |
| --- | --- | --- |
| Registration | Asks many fields for all features | Core fields only; collect more just in time |
| Progress | Logs every second and every action | Tested need-based checkpoints |
| Location | Continuous GPS | Area input or one-shot on request |
| Analytics | Auto-tracks every event | Assessed and conditioned events/groups only |
| Logging | Full request body | Error code, normalized route, request reference |
| AI recommendations | Entire personal profile | Minimal features, purpose-bounded |
| Retention | Kept long-term by default | Dedicated schedule per purpose/store |
| Sharing | Pushes raw payloads to many vendors | Recipient allowlists and task-scoped payloads |
| Rights | Hard to locate where data sits | Inventory, owners, and controlled discovery/erasure |

### 28.6. Tests to Ensure the Product Still Works

- After an app crash, progress still recovers within acceptable user loss bounds.
- Syncing across two devices does not overwrite checkpoints erroneously.
- No out-of-contract events appear in SDKs/APM.
- Location is never collected merely upon opening the home page.
- Disabling suggestions halts the corresponding pipeline per conditions.
- Vendors receive only approved fields.
- Logs remain sufficient to troubleshoot severe failures without recording secrets.
- Expired data is disposed across primary stores, queues, exports, and copies per policy.
- Access/deletion requests locate relevant data without exposing other users' profiles.

## 29. Trade-Offs Between Minimization and Functional Quality

### 29.1. Do Not Blindly Sacrifice Core Business Needs

Overly sparse checkpoints can cause learners to lose significant progress on network drops. The right approach is **defining maximum acceptable progress loss**, testing pause/crash/offline states, and picking the lowest-data event or interval meeting that requirement.

### 29.2. Do Not Equate "Useful Data" with "Necessary Data"

A field may yield statistical insight yet remain unnecessary for the core purpose. Determine whether that insight is a **separate purpose** with its own legal basis/conditions, less intrusive option, and recipient bounds.

### 29.3. Security and Statutory Retention Duties

Some information is essential for anti-fraud, intrusion investigation, or legal obligations. Handle this by **defining the essential event set and separate retention schedule**, rather than citing those duties to justify collecting all data across every feature.

### 29.4. Data Needed at One Moment Is Not Needed Forever

Coordinates may help a user find a center right now; once results display, the system usually has no automatic reason to keep location history for marketing. Design stop points and purge temporary data.

### 29.5. Architecture May Need to Change Instead of Dropping One Field

If an analytics pipeline needs learner IDs only because legacy tooling cannot aggregate properly, the fix may be **replacing the aggregation pipeline**, rather than continuing to collect IDs and calling it "technically mandatory." Necessity must evaluate reasonable implementation alternatives, not just limits of existing code.

## 30. Template for Documenting Keep-or-Drop Data Decisions

~~~yaml
# Learning template; update with real conclusions prior to operations.
decision_id: privacy-data-need-example
feature: resume_video
owner: learning_team
purpose: resume_last_checkpoint
proposed_data: exact_playback_position
question: is_exact_second_level_precision_required
alternatives:
  - chapter_checkpoint
  - periodic_checkpoint
  - checkpoint_on_pause_or_navigation
test_criteria:
  - acceptable_progress_loss_after_crash
  - accuracy_across_devices
  - offline_sync_reliability
decision: use_lowest_precision_meeting_validated_requirement
legal_basis_and_conditions: assessed_separately
collection_start: active_playback
collection_stop: lesson_completed_or_session_ended
recipients:
  - approved_progress_service
retention_policy: purpose_specific_reviewed_schedule
rights_and_deletion: integrated_in_data_inventory
residual_risk: documented_after_tests
approved_by: assigned_product_privacy_owner
revisit_when:
  - feature_or_purpose_changes
  - new_vendor_is_added
  - user_group_or_risk_changes
  - precision_or_frequency_increases
~~~

**Important:** A value like `assessed_separately` is not approval evidence. Production records must point to conclusions, assessment docs, and approved conditions.

## 31. Metrics for Measuring Minimization Effectiveness

Metrics should demonstrate data reduction **and** preserved product quality.

| Metric | What to understand | Caveat |
| --- | --- | --- |
| Personal fields per payload | Which fields actually traverse the system | Do not treat all fields as equally sensitive |
| % of out-of-contract events | Detects undesigned collection | Alert and remediate at the source |
| Events per active session | Evaluates frequency | Normalize by session length/task |
| Sensor/SDK collection duration | Evaluates background capture | Do not infer solely from config |
| % of events with personal IDs | Evaluates linkability | Indirect IDs count too |
| Recipients per purpose | Sharing scope | Check both direct-to-vendor and subprocessors |
| Overdue temporary data | Retention enforcement | Measure queues and dead-letters too |
| Rights fulfillment success rate | Access/erasure/restriction capability | Do not let data reduction break rights |
| Progress loss after crash | Functional quality | Overly sparse capture causes bugs |
| Security error detection rate | Essential observability | Do not disable necessary logging |
| Unreviewed SDK changes | Data creep risk | Enforce version-control reviews |
| % of approved fields with rationale | Decision record quality | Polished docs don't prove clean payloads |

Use aggregate figures and synthetic data where possible; avoid building an **excessive new behavioral tracking pipeline just to measure privacy**.

## 32. Pre-Release Review Checklist

### A. Purpose and Necessity

- [ ] Every processing activity has a specific purpose and owner.
- [ ] Genuinely needed product output/decision identified.
- [ ] **Non-collection** or lower-data options evaluated.
- [ ] Rationale documented for every field and precision level.
- [ ] Frequency, duration, subject scope, and linkability reviewed.
- [ ] Legal basis/conditions under applicable law assessed separately.
- [ ] Marketing/AI/analytics purposes not bundled indiscriminately into core services.

### B. Design and Implementation

- [ ] Forms ask for data only when needed; optional fields clearly marked.
- [ ] APIs enforce strict schemas/allowlists and never accept whole user objects.
- [ ] Databases have no unnecessary columns or uncontrolled free-text notes.
- [ ] Events/telemetry avoid logging tokens, bodies, or user IDs in metrics unnecessarily.
- [ ] SDKs, session replay, auto-track, and vendor payloads controlled.
- [ ] Data flows cover caches, queues, logs, warehouses, backups, and vendors.
- [ ] Default access limited to appropriate roles and purposes.
- [ ] Derived data, AI features, and outputs also assessed.
- [ ] Buffers, background tasks, and sensors have stop conditions.
- [ ] Retention/deletion schedules designed upfront per dataset.

### C. Rights and Transparency

- [ ] Notices accurately describe actual collected categories, purposes, recipients, and retention.
- [ ] Mechanisms exist to enforce consent/non-consent and withdrawal where applicable.
- [ ] Mechanisms exist to locate data by subject and tenant to fulfill rights.
- [ ] No cross-source IDs created beyond necessary purposes.
- [ ] Deletion/restriction mechanisms and valid exception governance exist.
- [ ] Vendors carry obligations and capabilities to support rights fulfillment.

### D. Testing and Governance

- [ ] Data contracts exist with field owners and rationales.
- [ ] CI catches schemas or events outside allowlists.
- [ ] Live network payloads tested, not just reading SDK docs/configs.
- [ ] Tests cover offline, background, crash, choice withdrawal, and retention.
- [ ] Feature quality tested after reducing data.
- [ ] Screened for PIA/DPIA and residual risks addressed.
- [ ] Decision records, owners, and re-review triggers documented.
- [ ] Verified no uncontrolled copies linger in logs/exports/backups.

## 33. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Collecting upfront in case we need it later is reasonable." | Requires specific purpose and necessity at the time of processing. |
| "Minimization is just reducing column count." | Also covers granularity, frequency, duration, subject scope, linkage, recipients, and retention. |
| "Encrypting everything equals minimization." | Encryption protects existing data; it does not make excess data necessary. |
| "Hashing emails makes them anonymous." | Hashes can still match/link and remain personal data. |
| "Uploading once an hour means collecting once an hour." | Devices can generate and store every record before batch uploading. |
| "Having consent allows collecting any field." | Consent does not waive necessity, purpose limitation, or other requirements. |
| "Collecting data for security needs no limits." | Define essential events, fields, access controls, and retention. |
| "Vendor signed a DPA so no need to inspect payloads." | Must check actual collection, sharing, and use. |
| "Turning off SDK in UI stops data flows." | SDKs/queues/background tasks can persist; verify via testing. |
| "Raw data deletes after a week so collecting everything is fine." | Collection itself still needs purpose, basis, and bounds upfront. |
| "Derived AI data needs no privacy checks." | Scores/labels/embeddings can be personal data or reveal sensitive info. |
| "Without a user ID, identification is impossible." | IP, device fingerprints, timestamps, or combined fields can re-link. |
| "Aggregate stats are always safe." | Small groups or overlapping queries can disclose information. |
| "Minimization means deleting auth logs too." | Never mechanically impair essential security or statutory duties. |
| "Privacy by Design happens only at project start." | Re-review when adding fields, SDKs, vendors, AI, purposes, or changing retention. |
| "Fields not sent by frontend are never seen by backend." | SDKs, logs, headers, and other requests can generate data. |
| "A filled decision table means compliance." | Must test real data flows and hold execution evidence. |
| "Setting a TTL makes data vanish everywhere." | Queues, exports, backups, vendors, and retry jobs need separate management. |

## 34. Self-Check Questions

**Q1.** A service only needs to know whether a user is at least 18, yet the form asks for exact day, month, and year of birth and stores it indefinitely. What should be reviewed?

**Hint:** Check whether an age-threshold result, age band, or limited verification can replace exact birth date, while assessing basis, verification quality, and retention under applicable law.

**Q2.** Engineering hashes emails before sending to analytics. Is the data definitively anonymous?

**Hint:** No. Hashes can be matched or linked; ask if an ID is needed at all, whether aggregation works instead, and assess re-identification risk.

**Q3.** An app captures location every second and uploads once every ten minutes. Has collection frequency been reduced?

**Hint:** No. Only transmission frequency dropped; data is still generated and held on-device.

**Q4.** When saving video progress, do we need to log every mouse movement?

**Hint:** Not by default. Consider event-based checkpoints, tested intervals, and session stop conditions.

**Q5.** An API accepts an extra `health_note` field even though business logic ignores it. Why is that still risky?

**Hint:** Data can still traverse gateways, logs, buffers, and storage; enforce strict schemas/allowlists and stop collection at the source.

**Q6.** An API latency metric attaches each user's email for easier debugging. Is there a lower-data option?

**Hint:** Histograms by service/route, errors by controlled request ID, and minimal logs; retain identifiers only when genuinely needed for a distinct purpose.

**Q7.** Why are retention and data minimization distinct?

**Hint:** Minimization asks which and how much data is needed at collection; retention asks how long created data persists. Both are required.

**Q8.** A study recommendation model wants to include learners' medical checkup history. What must be checked before adding the feature?

**Hint:** Prove purpose and necessity, sensitive data conditions, lower-data options, inference consequences, rights, and PIA/DPIA where applicable; never use data just because it is available.

**Q9.** An SDK upgrades and auto-enables session replay. Why is a backend data contract not enough?

**Hint:** SDKs can send directly from client to vendor; payload testing and vendor change controls are necessary.

**Q10.** If user ID is stripped from an event, yet the event retains location, exact timestamp, and device ID, is minimization sufficient?

**Hint:** Cannot conclude so. Other fields can still identify/link; assess overall risk and necessity.

**Q11.** Why can too little data also be a problem?

**Hint:** Lacking critical events to protect accounts or losing progress on crashes makes features faulty/unsafe. Keep the minimal amount that satisfies valid purposes, rather than cutting blindly.

**Q12.** A design collects little data, yet every employee can read it. Does it satisfy data protection by default?

**Hint:** Not yet. Defaults also govern processing extent, storage duration, and data accessibility.

## 35. Case Study Exercise: Designing a Feature from Minimal Data

**Context:** The **LearnFlow** product team is building "Personalized Learning Path and Nearest Practice Center." The initial proposal includes:

- Asking legal name, date of birth, residential address, occupation, and health details during account creation.
- Enabling periodic GPS whenever the app is open.
- Logging every click, scroll, video playback position, and question content into an analytics SDK.
- Sending the entire learner profile to an AI recommender.
- Storing raw events in the warehouse with no clear deletion schedule.
- Sending all data to an AI provider and an email marketing service.
- Providing only an "I agree to all" button with no separate choices.
- No plan for handling access, deletion, or consent-withdrawal requests.

### Tasks

1. **Separate purposes**: account creation, progress saving, learning recommendations, center finder, marketing, security, and operations.
2. **Minimal outputs**: write what each feature genuinely needs to know to function.
3. **Field review**: tag fields `REQUIRED`/`OPTIONAL`/`DERIVED`/`NOT_NEEDED` and justify every decision.
4. **Alternatives**: find at least three ways to avoid or reduce collection (e.g., area input, self-selected topics, completion events instead of clickstreams).
5. **Data flow**: diagram from web/mobile through APIs, SDKs, AI, email, logs, warehouse, backups, and vendors.
6. **Temporal minimization**: define frequency, duration, and start/stop triggers for GPS and analytics.
7. **Access and sharing**: build a recipient matrix by purpose and genuinely needed fields.
8. **Data contract**: write an illustrative schema for the progress-save API and lesson-completion event, forbidding unrelated fields.
9. **AI**: select minimal features and evaluate whether account-level profiling is needed or self-selected topics suffice.
10. **Rights and choices**: describe what halts when learners turn off suggestions/marketing and how historical data is evaluated.
11. **Retention/deletion**: specify schedules/criteria per store, queue, log, export, and vendor.
12. **Risk assessment**: list at least five risks to learners and mitigations; screen for PIA/DPIA.
13. **Validation**: propose at least ten tests and three before/after metrics covering progress quality and out-of-contract data.
14. **Governance**: define owners, reviewers, and re-review triggers when adding fields or vendors.

### Passing Criteria

The design goes beyond trimming a couple of form fields. It must show that **every piece of personal data has a purpose, necessity rationale, precision/frequency/duration bounds, defined recipients, retention schedule, rights path, and verification method**. Unjustified fields must be removed or replaced with lower-data alternatives. Fields needed for functionality and security must be kept at a **sufficient minimum**, not arbitrarily deleted to break the service.

## 36. Takeaways

**Data minimization by design** turns the question "is this data truly needed for the specified purpose?" into a **mandatory step of building products**. The principle must shape forms, APIs, databases, events, telemetry, SDKs, AI, sharing, access control, and retention — not just privacy notices.

Effective practice starts with **clear purpose → required outputs → minimal fields → least-intrusive options → data contracts and privacy defaults → live flow testing → lifecycle and rights governance**. Minimization does not replace legal basis, security, or transparency; it makes all of them easier to enforce. **The safest unnecessary data is data never collected or created in the first place.**
