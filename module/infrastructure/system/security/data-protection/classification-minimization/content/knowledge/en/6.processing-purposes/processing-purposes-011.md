# Do not collect "just in case"

## 1. Opening scenario: a form containing the entire future

A learning platform is preparing to launch account registration and free courses. The product team anticipates potentially adding a bookstore, identity-verified certificates, and career recommendations in coming years. Consequently, the registration form proposes collecting email, legal full name, date of birth, phone number, home address, occupation, income, and ID document photos.

The argument "collect now so we don't have to ask later" sounds convenient, yet leaves unanswered questions: which active feature uses that data, who needs access, until when is it kept, what happens if planned features never launch, and why must users wanting only free lessons provide unrelated information?

This is **"just in case" data collection**—collecting up front because *it might be needed*, without a concrete purpose and verified necessity. In data protection design, a vague future possibility does not by itself justify collecting personal data today.

**Core principle:** collect only data that is adequate, relevant, and limited to what is necessary for a defined purpose; collect when needed for use, share within scope, and retain for a justified period. This **does not mean stripping away data essential** for functionality, security, or valid obligations.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, this lesson belongs to the **Processing Purposes** chapter and connects purpose design to **data inventorying, sensitivity labeling, sharing scope, masking, collection limitation, retention, deletion, and protecting logs, copies, and test data** across the entire lifecycle.

### Learning objectives

After this lesson, learners will be able to:

1. Spot explanations like "might need it later," "save it for AI/analytics," or "keep it just to be safe" and pinpoint their flaws.
2. Write **processing purpose** descriptions concrete enough to verify whether a data field is genuinely necessary.
3. Distinguish current needs, planned future needs, scoped experiments, and real retention obligations.
4. Evaluate ways to collect less while still meeting functional, security, and applicable requirements.
5. Design workflows for purpose changes and new feature launches without turning legacy data stores into an unrestricted source.
6. Apply collection limits across APIs, forms, events, telemetry, logs, data warehouses, backups, and test data.
7. Use purpose–field tables, retention rules, and metrics to verify implementation.

## 2. What is "just in case" and why is it insufficient?

### 2.1. Collection and processing are linked decisions

**Data collection** is a processing activity. The processing lifecycle also spans recording, organizing, storing, querying, transforming, sharing, reusing, analyzing, restricting, deleting, and other operations depending on context. A collected field can be duplicated across many places even when the initial feature never uses it.

Example: date of birth is collected on the signup form, saved to the database, emitted via the `UserRegistered` event, exported to the warehouse, and written into logs on validation errors. By the time engineering decides date of birth is unneeded, deleting the form input fails to remove all copies already created.

Hence, **purpose limitation** and **data minimization** must be evaluated together:

| Principle | Guiding question | Example |
| --- | --- | --- |
| Purpose specification | What concrete outcome are we processing data to produce? | Send account verification link |
| Purpose limitation | May data be used for another purpose and what review is needed? | Signup email does not automatically become a marketing list |
| Data minimization | Are the volume and granularity of this data genuinely needed? | Email verification does not need ID photos |
| Storage limitation | How long must it be kept and what triggers deletion? | Expired verification tokens may no longer be used |
| Classification and protection | How sensitive is remaining data, who may access it? | Personal emails require appropriate access controls |

A purpose can be valid while the proposed dataset remains oversized. Conversely, keeping only one field does not guarantee its usage purpose is appropriate.

### 2.2. Common vague justifications

| Proposed argument | Why insufficient as collection basis | How to convert into an assessable requirement |
| --- | --- | --- |
| "Save it for future features" | Unclear if or when the feature launches or which fields it needs | Separate future plans; collect when the feature has real need |
| "AI might need as much data as possible" | Goals, outputs, data quality, and risks are unclear | Define model problem, needed attributes, and bounded trials |
| "Keep it for debugging" | Unclear which errors need raw data or for how long | Define technical signals, retention, and diagnostic access paths |
| "In case of disputes" | Does not justify keeping every field and record indefinitely | Define evidence types, basis, and concrete retention periods |
| "Might need to re-analyze history" | Hypothetical benefit may be outweighed by cost and risk | Check whether aggregated metrics or minimal snapshots suffice |
| "Already in the form, put it in the DB" | Technical capability does not determine necessity | Review field contracts against purpose before building schemas |
| "Collecting optional fields is harmless" | Users still provide them; systems must still process and protect them | Define purposes even for optional fields and drop if unneeded |

Not all forecasts of future needs are worthless. They help **design extensible systems** and prepare collection plans for the right moment. Still, separate technical extensibility from the decision to **stockpile data about people**.

### 2.3. Why "keep more just in case" creates risk

Risk compounds along several axes:

- **Exposure:** the more sensitive values stored, the greater the potential harm upon unauthorized access.
- **Off-purpose use:** data "lying around" easily becomes input for an activity never designed initially.
- **Linkability:** combining attributes can enable identification or sensitive inference even when individual fields seem low-risk.
- **Operational overhead:** you must classify, encrypt, authorize, back up, support updates/deletion, audit, and manage vendors for every collected field.
- **Accuracy:** data collected prematurely may be stale when actually needed; a shipping address saved two years prior may no longer be valid.
- **Trust and UX:** demanding unrelated info can drive signup drop-offs or make users feel surveilled.

**Encryption, RBAC, or consent do not prove a field needs to be collected.** Those controls address separate questions and must be designed alongside minimization.

## 3. What makes a processing purpose sufficiently specific?

A purpose must let product and engineering verify **required inputs, desired outputs, users, and timeframes**. Generic phrases like "enhance experience," "improve service," or "for analytics" rarely suffice to decide which fields are genuinely needed.

### 3.1. Writing a verifiable purpose statement

A helpful template:

> **[Actor or system]** needs **[data/attributes]** to **[specific activity]**, producing **[observable outcome]**, within **[user/transaction scope]**, at **[required timing and duration]**.

Examples:

- **Specific:** "Use the learner's email to send a verification link during account creation, then use email as an account-related contact channel per user preferences and active policy."
- **Vague:** "Collect email and phone for marketing, care, and developing features we might need."
- **Specific:** "Use the shipping address of a physical order to pass to the designated carrier during delivery fulfillment and related obligations."
- **Vague:** "Collect home addresses of everyone registering because we might sell products in the future."

Even a specific statement must be assessed for appropriateness, processing basis, and necessary data volume. Clear phrasing does not grant collection rights on its own.

### 3.2. Breaking purpose into decisions

For each purpose, document:

1. **Mandatory outcome:** which feature fails or what risk arises if data is missing?
2. **Subjects and scope:** whose data, which transactions, which phase?
3. **Truly needed fields:** raw value, partial value, or only a conditional check result?
4. **Usage mode:** read, send notifications, verify, reconcile, aggregate, or report?
5. **Recipients:** which internal services, staff groups, or third parties need the info?
6. **Collection timing:** at signup, at transaction time, when a special feature is requested?
7. **Retention:** start trigger for retention clock, purpose end point, valid exceptions.
8. **Accountable owner and evidence:** who approves, how is necessity verified?

### 3.3. Purpose differs from processing basis

**Purpose** answers "what for"; **processing basis** answers "on what legal ground under applicable rules is this activity performed." Do not equate "the user consented" with "every field is necessary." Depending on regulations and context, processing may rely on different bases carrying different rights and obligations.

For instance, a shipping address may be necessary to fulfill a book delivery, yet that does not grant default permission for local ads or long-term location tracking. When a new purpose arises, re-evaluate under applicable policies and laws.

## 4. Checking necessity before adding fields

A pragmatic approach treats every data field as an **evidenced decision** rather than keeping it by default.

### 4.1. Six-step test

**Step 1 — What is the current purpose?** There must be an active feature, security control, or concrete obligation. If merely a future hypothesis, log it in a discovery backlog.

**Step 2 — What happens if we skip this field?** Identify measurable impact: unable to ship goods, unable to verify eligibility, unable to complete a workflow, or merely losing an unrequested analytical capability.

**Step 3 — Is there a lower-data alternative?** Consider boolean flags, value ranges, reference codes, aggregated data, de-identified data, or verification via a dedicated service.

**Step 4 — Can we collect later?** Ask when the user engages the feature rather than demanding it at account creation.

**Step 5 — Do we need to store the raw value?** A computed output or verification status may suffice for a purpose; raw input can be handled ephemerally where appropriate.

**Step 6 — Who receives it and for how long?** A field needed by business process A does not mean every service, log, or consumer needs a copy.

### 4.2. Decision flowchart

```mermaid
flowchart TD
    A["Proposal to collect a new field"] --> B{"Current purpose or concrete obligation?"}
    B -->|"Not yet"| FUTURE["Log requirement in backlog; design ability to ask later"]
    B -->|"Yes"| C{"Does omitting field significantly impair purpose?"}
    C -->|"No"| DROP["Do not collect; or exclude from scope"]
    C -->|"Yes"| D{"Is a less sensitive / less granular input available?"}
    D -->|"Yes"| LESS["Pick lower-data option meeting functionality"]
    D -->|"No"| NEED["Collect required field"]
    LESS --> WHEN{"Needed right now?"}
    NEED --> WHEN
    WHEN -->|"Not yet"| LATER["Collect only when business event occurs"]
    WHEN -->|"Yes"| POLICY["Attach purpose, owner, labels, recipients, retention"]
    LATER --> POLICY
    POLICY --> TEST["Verify functionality, security, and risk"]
```

The "significantly impair" branch requires reasoned analysis. For example, a payment verification system must keep data genuinely needed for anti-fraud or record-keeping obligations, even if that data is not displayed directly to users.

### 4.3. Field-by-field assessment matrix

Suppose an online learning platform offers only free courses and discussion forums:

| Proposed field | Current need | Illustrative decision | When to re-evaluate? |
|---|---|---|---|
| Email | Create account and send verification per design | Collect at signup, protect, restrict sharing | When changing authentication or contact methods |
| Display name | Display in forums | Collect suitable alias; do not require legal name by default | When launching verified certificates |
| Password | Needed only if password auth is chosen | Pick suitable auth method; if passwords used, never store plaintext | When changing auth architecture |
| Full date of birth | No age-restricted features yet | Do not collect by default | When launching courses requiring age verification |
| Home address | No physical book sales/shipping yet | Do not collect | When placing a physical delivery order |
| Occupation | No clear purpose yet | Do not collect | When a specific survey or evaluated service launches |
| ID document photo | No mandatory verification workflow yet | Do not collect | When concrete verification feature/obligation arises |
| Exact GPS | Unneeded for reading lessons | Do not collect | Assess only if valid need and alternatives exist |
| Learning progress | Needed to mark completed lessons | Keep only IDs and statuses needed for account | When changing progress/certificate logic |

This table is illustrative. If a product carries special duties regarding children, identity verification, accounting, or safety, required datasets may differ. Evaluate against real context rather than treating an illustrative table as a legal rule.

## 5. Designing for the future without collecting future data

Designs can support unlaunched features **without stockpiling personal data upfront**.

### 5.1. Just-in-time collection

**Progressive collection** asks for data only when the user performs the action requiring it:

- Free course signup: collect essential account details.
- Ordering a printed book: collect shipping address only at checkout.
- Requesting a verified certificate: run identity verification only when requesting an eligible certificate.
- Enrolling in an age-gated course: collect only appropriate eligibility check evidence or status.

If a user never uses shipping, the application never needs to know their home address. This also avoids relying on outdated data that has gone stale.

### 5.2. Schemas and UIs can be built extensible upfront

Engineering can:

- Split signup, shipping, and verification into separate forms/DTOs.
- Prepare address-handling modules without creating address rows for users who have not placed orders.
- Use versioned APIs/schemas to introduce attributes when features are approved.
- Design labeling and retention flows from the start for data types likely to appear.
- Write tests using synthetic data to exercise future scenarios.

A nullable column in a schema can support extensibility, yet **must not be auto-populated from current forms** lacking a purpose. Even preparing empty stores warrants security and access review when activated later.

### 5.3. Researching future needs without hoarding raw data

If a team is considering a career recommendation feature, start from user research, properly founded aggregated data, scoped opt-in interviews, or synthetic datasets to test algorithms. If trials require personal data, define research goals, subjects, required fields, duration, safeguards, and an appropriate processing basis.

Never use "we might train AI later" to turn on full interaction recording or sensitive data capture by default. Training, model evaluation, and operational monitoring may require different datasets and must be assessed separately.

### 5.4. When historical data has genuine value

Sometimes trend analysis over time or fraud detection genuinely requires historical data. There is no need to deny real needs; instead document:

1. The question historical data must answer and why aggregated figures cannot answer it.
2. Time span and granularity required.
3. Which sensitive fields can be dropped or transformed immediately.
4. Access rights, purpose, storage region, and retention per policy.
5. Periodic re-evaluation to prevent indefinite storage once need ends.

"Study three-month purchase trends to forecast inventory" is a testable hypothesis. "Keep every raw transaction forever in case we do something later" is insufficiently clear.

## 6. Purpose registry: embedding purpose into data governance

A **purpose registry** catalogs processing purposes alongside assets, data fields, owners, recipients, and retention. No universal format is mandated; traceability and review upon system change are what matter.

### 6.1. Example purpose record

```yaml
purpose:
  id: verify-learner-email
  description: Verify ownership of email address during account creation
  owner: identity-team
  trigger: learner_registration
  subjects: [learner]
  required_data:
    - email
    - verification_token_reference
  excluded_data:
    - date_of_birth
    - national_identity_document
    - home_address
  source: registration-form
  recipients:
    - verification-service
    - email-delivery-provider
  classification:
    email: CONFIDENTIAL
    verification_token_reference: RESTRICTED
  retention:
    reference: email-verification-policy
    event: token_expires_or_is_used
  review_trigger:
    - purpose_change
    - new_recipient
    - schema_change
    - new_data_category
  status: approved_for_defined_scope
```

This is **illustrative metadata**, not automated Spring Boot policy syntax or a legal standard. Values `CONFIDENTIAL` and `RESTRICTED` carry meaning only under a specific taxonomy. Verification references must also be protected proportionally to risk; never store raw tokens, secrets, real identifiers, or mapping keys inside the registry.

Each purpose should hold a many-to-many relationship with fields: a field like email can serve distinct purposes, yet **each purpose requires its own scope, usage conditions, and retention**. Never treat one purpose permitting email processing as default authorization for other consumers.

### 6.2. Purpose–field decision table

| Purpose ID | Fields | Why needed | Granularity | Recipients | Timing | Retention |
| --- | --- | --- | --- | --- | --- | --- |
| `account-registration` | Email | Identify signup and verification channel | Full email for verification flow | Identity service, mail provider | At signup | Per account lifecycle and verification rules |
| `course-progress` | `learner_id`, `lesson_id`, status | Record completed lessons | Only needed IDs and status | Progress service | Upon completion | Per progress/learning policy |
| `ship-printed-book` | Shipping address | Fulfill book delivery | Address sufficient for shipping | Fulfillment, designated carrier | When ordering book | Per order obligations |
| `monthly-completion-report` | Course, month, counts | Measure completion levels | Aggregated by course/month | Internal reporting | During reporting | Per reporting policy |
| `issue-diagnostics` | Error code, request ID, timestamp | Diagnose root causes | Filtered technical metadata | Operations/SRE | On error | Short, justified log retention |

Durations in the table reference policies rather than arbitrary day counts. Different teams may need distinct retentions because purposes or obligations differ. If no policy exists, flag it as an approval gap rather than assuming "keep forever."

### 6.3. Linking purpose registry to inventory and data lineage

```mermaid
flowchart LR
    REQ["Feature need or obligation"] --> PURPOSE["Purpose registry<br/>defined purposes"]
    PURPOSE --> FIELD["Field contract<br/>required, excluded, granularity"]
    FIELD --> COLLECT["Forms / APIs / ingestion jobs"]
    COLLECT --> STORE[("Labeled data stores")]
    STORE --> FLOW["Data flow & lineage<br/>copies and derived sinks"]
    FLOW --> POLICY["Permissions, sharing, retention, and deletion"]
    POLICY --> REVIEW["Review when purpose/consumer changes"]
    REVIEW --> PURPOSE
```

The diagram shows a governance feedback loop. A change at the end may prompt teams to drop a field from the initial form, shift collection timing, or delete copies whose purpose has ended.

## 7. Bringing the principle into APIs and events

### 7.1. Splitting requests by purpose

Avoid a single `UserProfileRequest` containing every future field across all endpoints. For free-course registration, use an explicit DTO:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record RegisterLearnerRequest(
    @NotBlank @Email String email,
    @NotBlank @Size(max = 80) String displayName
) {}
```

For another workflow—such as ordering a printed book—define a separate request with relevant fields:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record PlacePrintedBookOrderRequest(
    @NotBlank String bookId,
    @NotNull @Valid DeliveryAddress deliveryAddress
) {}

public record DeliveryAddress(
    @NotBlank String recipientName,
    @NotBlank String street,
    @NotBlank String locality,
    @NotBlank String countryCode
) {}
```

This is a design example; a real order may require postal code, contact number, or region-appropriate address attributes. The goal is **never forcing users who only register an account to supply a shipping address**. DTOs, Bean Validation, and schemas constrain inputs, though they do not solve authentication, authorization, anti-abuse, or processing bases by themselves.

On the backend, enforce field allowlists and avoid binding arbitrary requests directly onto entities containing sensitive data. For properties outside the schema, reject per policy or handle safely under control; never silently persist unapproved attributes.

### 7.2. Using projections when returning and sharing data

A course listing page may only need:

```sql
SELECT
    course_id,
    course_title,
    completion_percent
FROM learner_course_progress
WHERE learner_id = :authorized_learner_id;
```

`authorized_learner_id` must come from backend-verified identity and scope, never trusting user-supplied values. Projecting only needed columns is **minimization**; checking record access rights is **authorization**. Both are essential.

Never send an entire account object to the frontend and merely hide fields like date of birth or phone number in the UI. Once payloads reach the browser, they can be inspected via dev tools, cached, or forwarded.

### 7.3. Business events are not full entity dumps

A "save for every consumer" design:

```json
{
  "event": "learner_registered",
  "learner": {
    "id": "L-28",
    "email": "learner@example.test",
    "phone": "example-phone",
    "address": "example-address",
    "dateOfBirth": "1999-03-12",
    "preferences": {"marketing": false}
  }
}
```

If a consumer only needs daily registration counts, aggregate at source and emit:

```json
{
  "metric": "daily_registrations",
  "date": "2026-11-30",
  "count": 52
}
```

An account-verification consumer may need email and a dedicated reference code; customer support may need a different field set. **Design data contracts per consumer purpose** rather than broadcasting "whole profile" events to all subscribers.

When trimming payloads, verify what consumers actually use, support versioning/migrations, and account for older events lingering in brokers, retries, or dead-letter queues. Changing new events does not erase data already transmitted.

## 8. "Just in case" collection points beyond forms

### 8.1. Logging and telemetry

Middleware may log full requests or responses "for later debugging." This turns logs into a secondary personal-data store, often with broader access than the operational database.

Example to avoid:

```java
// Request may contain email, tokens, and sensitive data.
log.info("incoming request: {}", request);
```

Replace with purpose-driven, field-bounded logging:

```java
log.info(
    "registration_result requestId={} outcome={} errorCode={}",
    requestId,
    outcome,
    safeErrorCode
);
```

Request IDs and technical values still require classification appropriate to linkability and context. Inspect exceptions, APMs, distributed tracing, session replay, crash reporting, and analytics SDKs: writing no explicit log lines yourself does not prove integrated tools are not capturing data.

Where a security purpose genuinely requires signals like IP address, device, or request frequency, define minimal signals, precision, access controls, and separate retention. Never strip out valid security requirements merely to minimize field counts.

### 8.2. Analytics and research purposes

A course completion dashboard may need only `course_id`, month, start count, and completion count. Do not dump emails, phone numbers, exact locations, and assignment submissions into the data warehouse just because "analysts might want to drill down later."

If unique-learner counts are needed, the operational system can process `learner_id` inside a controlled zone to deduplicate and emit only aggregated totals. Still, small-group aggregates can pose inference risks; evaluate filtering, publishing, and cross-report combinations carefully.

### 8.3. Backups, caches, and test data

Minimization must cover places where data **incidentally persists**:

| Location | "Just in case" symptom | Appropriate handling |
| --- | --- | --- |
| Cache | Keeping full profiles for weeks when feature needs only status | Cache needed fields, set TTLs and invalidation |
| Queues / DLQ | Payloads carry full PII; retries kept indefinitely | Trim payloads, restrict access, set error-path retention |
| Backups | Keeping all snapshots forever as insurance | Rotation policies, retention limits, restore rights, expire old copies |
| Data lake | Copying raw tables before knowing analytical questions | Ingest only datasets with purpose/contracts; prefer projections/aggregates |
| Dev / test | Copying production because "testing feels more real" | Prefer synthetic data; if real data needed, assess and protect separately |
| File exports | Users download full CSVs for later use | Export scoped records/fields with expiry and appropriate rights |

Backups may have distinct technical requirements around deletion timing. Never claim "complete erasure" while data persists in recoverable backups; manage backup lifecycles and prevent restores from bringing expired data back into out-of-policy use.

## 9. When a new purpose genuinely emerges

Minimization does not block product growth. It requires a **fresh evaluation workflow** prior to collecting more or reusing data.

### 9.1. Purpose change workflow

1. **Describe the new feature/need:** outputs, subjects, scope, launch timing, why current data is insufficient.
2. **List fields and sources:** existing data, newly requested data, derivable values, or aggregates-only.
3. **Verify necessity:** can a lower-data or less sensitive option achieve the outcome?
4. **Assess reuse suitability:** does the new purpose fit original processing and applicable bases; are notices, consent, or other measures required?
5. **Classify and control:** labels, authorization, receiving partners, encryption, masking, retention, and deletion capability.
6. **Update inventory / data flow / lineage:** identify new paths, copies, and derived data.
7. **Scoped testing:** use synthetic/fake data before real personal data; check business logic and privacy risk.
8. **Approve, deploy, review:** assign owner, evidence, and re-evaluation triggers.

Suitability of data reuse depends on law and circumstances. There is no universal rule that every new purpose always mandates fresh consent, nor that updating a notice always suffices. Privacy/legal teams must determine requirements where relevant.

### 9.2. Should historical data be used when adding a feature?

Suppose the platform launches career recommendations. The system holds learning history and exercise scores from learning operations. The question is not merely "is the data already there?" but also:

- Were learners informed about career recommendation purposes and processing scope?
- Does output require every answer, or only aggregated skills/topic groups?
- Do inferences yield sensitive info or significantly impact individuals?
- Can users opt in and use a limited dataset?
- Which teams or model vendors receive data, how long do they keep it, and do they reuse it for training?

Evaluate these questions before opening new data paths. Never treat "already in the DB" as permission to reuse.

### 9.3. Exceptions and genuine retention needs

Scenarios like accounting, security, anti-fraud, incident investigation, or litigation holds may carry valid bases to retain data within defined bounds. This differs from "save just to be safe" when the organization:

- Identifies the specific basis or risk.
- Defines which data is necessary, rather than sweeping in every field.
- Maintains time-bounded/conditional retention and exception policies.
- Restricts routine usage of data kept solely for special obligations.
- Reviews and executes expiration, including copies and receiving systems.

Never use one valid retention need to justify keeping everyone's complete information indefinitely.

## 10. Practical scenario: two phases of a learning platform

### 10.1. Phase A: product has only online courses

Active requirements:

- Account registration and verification.
- View lessons, save progress, participate in discussions.
- Report monthly course completions.
- Operate securely and handle basic errors.

Initial proposal:

| Data | Proposed rationale | Issues to clarify |
| --- | --- | --- |
| Email | Registration, verification | Are other auth methods available? Which notices use email? |
| Display name | Discussions | Is a legal full name needed? |
| Date of birth | "Later launching courses for children" | Feature does not exist yet; is age check needed when that course launches? |
| Home address | "Later shipping books" | No physical orders yet |
| ID document photo | "Later verified certificates" | No verification requirement in current release |
| GPS | "Later build a learner map" | Unclear purpose; does regional stats need exact GPS? |
| Second-by-second click history | "For AI analysis" | No defined problem, data level, or retention |
| Learning progress | Mark completed lessons | Needed within account and learning features |

The decision can be **collecting only email, display name, and necessary progress data**, plus auth/security info fitting the architecture. Fields serving future features are not collected yet. Analytics uses aggregated metrics if sufficient for reporting.

### 10.2. Phase B: launching book sales and certificates

Six months later, the company actually ships both features:

1. **Printed books:** users order a book, enter shipping address at checkout, and receive disclosure of purpose and sharing scope with the carrier.
2. **Verified certificates:** only users requesting certificate types requiring verification go through an appropriate identity workflow; data/evidence is governed under separate scope, labels, and retention.

Now is the right time to design and collect supplemental data. Users who neither order books nor request verified certificates still do not have to provide those fields.

### 10.3. Comparing the two models

| Criterion | Collect upfront "just in case" | Collect as purpose arises |
| --- | --- | --- |
| Data of free-course-only users | May include address and ID docs | Only data serving online learning |
| Accuracy when shipping books | Address may be outdated | Asks address close to delivery time |
| Sensitive copies to protect | Grows immediately from day one | Occurs only in relevant feature flows |
| Data lifespan | May linger long before use | Starts when real need exists |
| Purpose explainability | Vague, forecast-based | Backed by concrete workflow and data contract |
| Future integration cost | Fewer form edits, high data burden | Needs collection UI at launch, clear scope |

Not every product can wait until the last second to collect data. Where a valid process requires advance preparation, document the actual lead time needed, appropriate granularity, and retention limit; it remains a decision grounded in a specific purpose.

### 10.4. A change in analytics

Product wants to know which courses have high dropout rates to adjust content. Someone proposes logging email, phone, location, and full clickstreams to the warehouse.

Start by measuring starts and completions per course, timestamps at sufficient granularity, and drop-off lesson steps. If deduplication is needed, resolve identifiers at source and export counts. Only if a specific goal proves individual-level data is necessary should you design a flow with separate permissions, durations, and protection levels.

Small-group inference risks must be evaluated. Dropping fields does not mean every statistical table is anonymous or exempt from controls.

## 11. Evaluation and measurement

Do not count only deleted fields. Good design achieves both **minimization** and **business sufficiency**.

| Metric | How to assess | Accompanying question |
| --- | --- | --- |
| % of fields with purpose ID and owner | Audit schema and registry | Is purpose concrete or merely "analytics"? |
| Count of "future use" fields collected | Inventory forms, APIs, databases | Why does a field serving no live feature exist? |
| PII attributes in events and exports | Check consumer contracts | Which consumer genuinely needs that value? |
| Fields unqueried for long periods | Check usage appropriately | Unused means removable or held for an obligation? |
| % of assets with retention and delete triggers | Check tables, queues, caches, logs, backups | Is expired data sitting unhandled? |
| Sensitive payloads found in logs/tests | Check limits and permissions | Are tools capturing data outside design? |
| Business completion rate, missing-field errors | Track before/after changes | Did data reduction hurt quality/safety? |
| New purposes reviewed prior to launch | Review product and data-contract changes | Is unapproved data reuse occurring? |

An infrequently queried field is not automatically surplus: it may serve rare incidents or specific obligations. However, a field lacking an owner, purpose, and clear usage history is a signal to investigate.

### 11.1. Periodic review workflow

1. Pick a feature or wide multi-field dataset.
2. List each field alongside its purpose, owner, and recipients.
3. Verify real usage evidence and security/obligation requirements.
4. Spot fields existing solely due to future hypotheses.
5. Propose dropping, reducing granularity, deferring collection, or limiting retention/sharing.
6. Trace impact across data flows and lineage, including consumers and copies.
7. Test changes with appropriate data; evaluate functionality and risks.
8. Clean up/reduce lingering copies per policy; update registry and docs.

Never delete data serving a valid purpose/obligation simply because it had no queries over a short window. Decisions require an accountable owner and dependency checks.

## 12. Common misconceptions to avoid

| Misconception | Issue | Correct understanding |
| --- | --- | --- |
| "Not collecting just in case means not preparing for the future." | Confuses extensible design with hoarding personal data | Prepare architecture, APIs, and tests; collect when real purpose exists |
| "Users consented, so we can collect everything." | Fails to address necessity and purpose limitation | Assess basis, purpose, and minimum data separately |
| "Optional fields don't need a reason." | Data still enters stores, logs, and recipients | Every field needs a clear purpose and fitting lifecycle |
| "Encrypted means zero risk." | Data can be decrypted, misused, or over-retained | Pair encryption with minimization, authorization, and retention |
| "Removing the field from UI stopped collection." | SDKs, servers, events, and logs may still record data | Inventory and fix all ingestion/duplication paths |
| "We already have it, so use it for the new purpose." | May exceed original scope and expectations | Assess new processing activity, basis, and safeguards |
| "Historical data is never needed." | Some security purposes and obligations need history | Keep within justified scope, duration, and controls |
| "Aggregation equals complete anonymity." | Small groups or cross-report correlation can expose people | Assess re-identification and inference risks |
| "Deleted from primary DB means it's gone." | Backups, caches, exports, queues, logs, tests still hold data | Use data map/lineage and copy-handling workflows |

## 13. Self-assessment exercise

An online consultation booking app demands email, display name, phone number, home address, date of birth, employment status, free-text notes, and ID document photos right at signup. Currently, the app only supports booking video calls and receiving alerts. The roadmap lists three ideas: shipping printed material packs, career-aptitude analysis, and issuing identity-verified certificates.

**Practical tasks:**

1. Write two active processing purposes (booking and notifications), separated from planned purposes.
2. Create a `purpose_id / field / why_needed / collection_time / recipient / retention` table for at least six fields.
3. Flag which fields are collected solely "just in case"; explain why.
4. Propose when to collect shipping address, identity verification data, and employment data if each feature actually launches.
5. Draft a minimal JSON request for booking an appointment, noting required auth/permission controls.
6. Point out which data should be stripped from the email provider, analytics tools, error logs, and test environments.
7. If six months later the team wants to use free-text notes to train a demand-classification model, what must be re-evaluated?
8. Define how to measure whether the data-reduced version maintains booking success rates and notification quality.

**Reference hints:** data needed to book may include timestamp, contact channel, and display name per design; legal info, address, occupation, and ID photos must be justified by separate features if present. Free-text notes can carry sensitive info, requiring entry guidance and purpose limits; reusing them for AI is a new purpose needing separate assessment. Check specific consultation context since some domains carry special obligations or verification conditions.

### Pre-approval checklist for a data field

- [ ] Concrete purpose ID, business outcome, and accountable owner exist.
- [ ] Justified why the field is needed for functionality, security, or obligations.
- [ ] Considered avoiding collection, deferring collection, reducing precision, or storing only results.
- [ ] Collected within the scope of users and operations needing it.
- [ ] Classification label exists and sensitive categories/obligations are identified.
- [ ] Exact APIs, services, providers, and personnel receiving the data are known.
- [ ] Events, logs, tracing, analytics, backups, tests, and exports avoid creating out-of-scope copies.
- [ ] Retention period, purpose completion event, and suitable deletion/anonymization method exist.
- [ ] Re-evaluation workflow triggers when purpose, consumers, or sources change.
- [ ] Verified functionality still meets requirements after removing surplus fields.

## 14. Key takeaways

"Just in case" collection turns undefined future wishes into immediate risk and protection burdens today. **The possibility of a future feature is a reason to prepare your design, not automatic grounds to stockpile data about people ahead of time.** When a clear need emerges, purpose-driven collection can be added after checking data adequacy, processing basis, labels, and lifecycle fit.

For `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, the practical rule is: **clear purpose → needed fields only → collect just in time → share with right parties → protect by classification → justified retention → delete and control copies**. Apply that chain not only to UI forms, but across APIs, events, logs, analytics, backups, and test data.

**Reference reading:** OECD Privacy Guidelines on collection limitation and purpose specification; NIST Privacy Framework on privacy risk governance; purpose limitation and data minimization principles in GDPR Art. 5(1)(b), 5(1)(c) where applicable; OWASP Logging Cheat Sheet on restricting sensitive data in logs. Examples and policy templates in this lesson are educational and must be tailored to real legal context and requirements.
