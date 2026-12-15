# Data minimization

## 1. Data minimization must become a design decision

**Data minimization** is the selection and limitation of data processed to fulfill a defined purpose. This decision covers data fields, granularity, subject scope, collection frequency, retention duration, and data destinations. In security requirements design, the statement “collect only necessary data” must be translated into a contract that implementers and acceptance testers interpret identically.

The W3C sets the principle of limiting exchanged data to user needs and encourages designing APIs to reduce data requested. The scope of this principle includes data not yet considered identifying or sensitive. [W3C Privacy Principles — Data Minimization](https://www.w3.org/TR/privacy-principles/#data-minimization)

A still-vague requirement:

> The workshop registration service must protect personal information and store only necessary information.

An implementable requirement:

> For the purpose of counting registrations by workshop and day, events sent to the statistics system may contain only `eventId`, `workshopId`, `registrationDay`, and counter delta type. Events must not contain email, display name, account ID, or the full registration profile. Deduplication mechanisms must have separate scope and expiration and must not automatically add user identifiers into the statistics store.

The second requirement identifies the purpose, system boundary, dataset, and a scenario prone to unintended data expansion. This links risks to design, event contracts, and test criteria.

After this lesson, learners should be able to:

- Explain why each data field needs to exist for each purpose.
- Choose ways to reduce data from collection through copy creation and end of retention.
- Write measurable requirements for APIs, events, logs, support tools, and data recovery.
- Identify evidence to collect for acceptance, along with the limits of that evidence.

## 2. “Minimal” always goes with “adequate for the purpose”

The dataset with the fewest columns is not necessarily the right dataset. A system that drops event timestamps and authentication outcomes from logs may lose the ability to investigate account takeovers. A system that keeps full request payloads for years “for investigation” may create a redundant data store larger than the operational database.

ICO guidance on data minimisation emphasizes three elements: data must be adequate to fulfill the purpose, relevant to the purpose, and limited to what is necessary. This is a useful framing when writing technical specifications; determining specific legal obligations requires considering the applicable context. [ICO — Principle (c): Data minimisation](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-protection-principles/a-guide-to-the-data-protection-principles/data-minimisation/)

For each proposed data collection, answer:

1. Which decision or feature genuinely needs this data?
2. If the field is removed, in what way does the feature fail?
3. Can a derived result, lower granularity, or a just-in-time query be used instead?
4. In which components must the data appear, and until what event does it exist?
5. What evidence shows that data reduction still satisfies functionality and controls risk?

For example, if a feature only needs to select a UI language, a user-selected language code is usually more appropriate than collecting a home address and inferring language from the address. If the feature needs to ship goods to a location, a language code cannot replace a shipping address. The same field can be justified in one flow and redundant in another.

“Might be useful later,” “already exists in the entity,” and “the provider lets us send more” are not purpose specifications. A justified contingency need, such as investigating specific abuse behavior, must still state the data, scope, duration, and accountable owner.

## 3. Dimensions to constrain

Counting fields is only one perspective. A system can also collect too frequently, retain too long, or distribute a small record to too many places.

| Dimension to consider | Design question | Decision example |
|---|---|---|
| Field scope | Which attributes does the feature need? | A mail-delivery support page needs delivery status, not date of birth |
| Granularity | How precise does the value need to be? | Daily reports do not by default need the timestamp of every click |
| Subject scope | Whose data is needed? | Certificate issuance asks only for the certificate name from the requester |
| Frequency | How often is observation needed? | Record state changes instead of snapshotting the entire profile every minute |
| Duration | After what event is the data no longer needed? | Temporary exports have an expiration counted from creation |
| Copies | Where is data replicated? | Events contain only required reference IDs, not copied profiles |
| Recipients | Who needs which fields for what purpose? | Statistics unit receives counts; mailing unit receives delivery addresses |
| Linkability | Can information be correlated across contexts? | Avoid using one shared tracking identifier across all recipients |

Reducing granularity does not guarantee eliminating all risk. A broad geographic region combined with dense timestamps and other data can still expose behavior. The W3C notes that sensitivity depends on context and that repeated queries can defeat reductions in location precision. [W3C Privacy Principles — Sensitive Information](https://www.w3.org/TR/privacy-principles/#sensitive-information)

When evaluating an option, examine both directly observed data and inferable information. A label like “frequently attends rehabilitation classes,” even when generated from event codes, can be more sensitive than many individual input fields.

## 4. Running scenario: online workshop registration

Suppose a platform lets signed-in users register for workshops. Registrants can view participation info in their account; they can also opt in to receive reminder emails. Organizers need registration counts by day. Support teams need to know why a reminder delivery failed. Issuing participation certificates is an optional feature with its own flow.

Design assumptions in the example:

- The account service already manages login credentials and verified email addresses under its own policy.
- The registration service uses an account reference ID to identify the registrant; this ID is still governed as data linkable to an individual.
- Reminder emails are a separate opt-in choice; registering for a workshop does not require enabling this option.
- There is no approved business need for date of birth, government ID number, home address, or GPS location.
- All duration numbers in the examples below are hypothetical to illustrate specification, not standard durations for other systems.

### 4.1. Separate purposes before selecting fields

| Purpose code | Outcome to achieve | Data likely needed | Data not included merely for convenience |
|---|---|---|---|
| P-REG | Manage registrations and workshop access | Registration ID, workshop, account reference, status, required timestamps | Full account profile |
| P-REMIND | Send reminder emails when opted in | Registration reference, opt-in choice, mail template; address resolved at send time | Date of birth, home address, full learning history |
| P-COUNT | Count registrations by workshop and day | Workshop, day, counter delta; bounded deduplication info if needed | Email, name, account reference |
| P-SUPPORT | Troubleshoot reminder delivery issues | Registration or task ID, categorized error code, send time and status | Full email body, access tokens, profile copy |
| P-CERT | Issue certificates upon request | Name printed on certificate and separately specified attendance verification data | Auto-collecting legal names from everyone at registration |

One piece of data may serve multiple purposes, but each purpose must be justified separately. The existence of email in the account service does not mean every service is allowed to read or copy that email.

### 4.2. Record decisions for each field

A minimal decision record should contain:

```yaml
field: accountRef
purpose: P-REG
reason: Identify which account owns a registration to enforce participation permissions
source: Server-authenticated identity
precision: Internal platform-scoped reference ID
collection_event: Registration creation
storage: registration_store
recipients:
  - registration_service
retention_rule: Per approved registration record retention period
excluded_destinations:
  - workshop_count_warehouse
  - generic_application_log
owner: registration_service_owner
evidence: Storage contract, event contract, and flow verification results
```

This is an illustrative structure for design documentation. In a finalized specification, `retention_rule` must point to a concrete rule with an anchor event, completion deadline, and copy scope; a generic phrase must not stand in for an undecided policy.

If no purpose can be found for a field, the default choice is not to add the field to the collection contract. The requester must clarify the need before creating another place that stores data.

## 5. Map data flows all the way to every destination

A field that has disappeared from the UI can still sit in gateway logs, queues, traces, search stores, or support exports. Therefore, data flows must be described across every boundary, including error paths.

```mermaid
flowchart LR
    U[Registrant] --> A[Registration API]
    A --> R[Registration store]
    A --> E[Minimal registration event]
    E --> C[Counter by workshop and day]
    A --> Q[Reference-based reminder task]
    Q --> W[Mail worker]
    W --> I[Account service]
    W --> M[Mail provider]
    W --> L[Field-selected outcome event]
    L --> S[Permissioned support screen]
```

This diagram shows only the main flow. Actual design must also document caches, retries, error queues, backup schedules, and copies at the provider. The account service returns contact data to the worker only for a valid send request for the right subject and purpose.

For each arrow, specify:

- Permitted fields transferred and their semantics.
- Producer, consumer, and conditions allowing transfer.
- Which data is persisted at the recipient vs. kept only in transient processing.
- Retry policy, task expiration, and error-copy retention.
- Observation points to prove the contract is enforced.

For example, the reminder queue may need only `taskId`, `registrationId`, `templateId`, `scheduledAt`, and `expiresAt`. The worker resolves the recipient address at send time. This reduces email copies and avoids sending to an outdated address after a change, while still requiring handling for cases where the account is no longer valid, the user opted out, or the workshop has already ended.

Limiting data in the queue does not remove data from the email provider. The provider still needs the address and message content to deliver the mail. The integration contract must state data sent, mail retention mode, callback data, who can view it, and retention duration on that side. Do not embed unnecessary private information into email headers, metadata, or campaign tags.

## 6. Enforce at API inputs and outputs

### 6.1. Block excess collection at the input contract

Registration input does not need to accept the full account profile again. An illustrative contract might be:

```json
{
  "workshopId": "wk_82",
  "emailReminder": false
}
```

The server obtains identity from the verified authentication context. It does not trust an `accountRef` added by the client. Attributes like email, full name, date of birth, or `isOrganizer` are not part of this contract.

A suitable policy for the example is to reject out-of-contract properties with a fixed-code error; do not place arbitrary field names or raw values into logged messages. For APIs needing forward compatibility, unknown properties may be ignored, provided the specification states how to ensure they are never bound into entities, stored, or logged. Policy choice must be consistent with the API versioning contract.

Validating the schema after receiving the body only prevents data from going deeper; the system has already ingested those bytes. Thus, request size limits, gateway configuration, and disabling full-body capture in observability layers are also required. A validation annotation on a DTO does not control reverse-proxy logs or monitoring agents that run earlier.

Free-text inputs and file attachments are also collection channels. A prompt saying “do not enter sensitive information” helps but does not guarantee users comply. Designs should replace description boxes with error categories when that meets the need, limit length and file types, restrict read permissions, and define procedures for unexpected content. Do not use regex as proof that all sensitive data has been stripped.

### 6.2. Select output fields on the server

The mail-delivery support screen in the example needs only status and processing timestamps. It does not need the registrant's full email or name. Do not serialize the entire entity and let the UI hide unused fields.

OWASP recommends explicitly selecting returned properties, enforcing property-level authorization, and keeping response structures aligned with endpoint business needs. [OWASP API3:2023 — Broken Object Property Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/)

Java type example for an output projection:

```java
import java.time.Instant;
import java.util.UUID;

final class SupportProjectionExample {
    enum DeliveryStatus {
        NOT_REQUESTED, PENDING, SENT, FAILED
    }

    record SupportRow(
            UUID registrationId,
            DeliveryStatus deliveryStatus,
            Instant lastAttemptAt) {
    }

    record SupportView(
            UUID registrationId,
            DeliveryStatus deliveryStatus,
            Instant lastAttemptAt) {
    }

    static SupportView toView(SupportRow row) {
        return new SupportView(
                row.registrationId(),
                row.deliveryStatus(),
                row.lastAttemptAt());
    }
}
```

This example illustrates only the field set; it does not implement authentication, authorization, or data querying. The service layer must verify registration access permissions, organization scope, and support purpose before providing `SupportRow`. Queries should fetch only the needed columns rather than loading the entire profile containing email into memory just to discard it when returning the response.

UUIDs can still correlate to a registrant and are not proof of access permission. Response minimization and object-level authorization must coexist.

Other data export paths also need equivalent contracts: GraphQL must allow selecting only permitted fields, support CSVs have their own column sets, webhooks match recipient purpose, and admin pages use task-scoped projections. Do not treat internal endpoints as places permitted by default to return all fields.

## 7. Logs and telemetry must have their own field sets

Logs often turn tightly protected business data into data searchable by many teams. Statements logging full requests, responses, entities, exception contexts, or provider callbacks can create extra copies the original design never accounted for.

OWASP lists access tokens, passwords, encryption keys, and many types of sensitive personal data among information that should not be written directly to logs. At the same time, logs need enough events and context to serve monitoring goals. [OWASP Logging Cheat Sheet — Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude)

For a failed reminder delivery, a dedicated event can be designed:

```json
{
  "eventType": "REMINDER_DELIVERY_FAILED",
  "taskId": "task_f20",
  "occurredAt": "2026-11-20T09:15:00Z",
  "providerCode": "RECIPIENT_TEMPORARILY_UNAVAILABLE",
  "attempt": 2
}
```

The values above are illustrative data. `providerCode` is mapped to a system catalog; do not copy free-form error messages that might include the recipient address. `taskId` is a governed reference with expiration and access controls; do not treat it as anonymous data by default.

Requirements for this flow must cover layers outside the application too:

- Gateways and HTTP clients do not log bodies or headers containing credentials for the mail flow.
- Traces use stable operation names, avoiding emails or tokens in span names, baggage, and arbitrary attributes.
- Metrics use labels with bounded value sets such as outcome categories; do not use emails or per-person IDs as labels.
- Retries and error queues do not attach entity snapshots for debugging convenience.
- Enhanced diagnostic mode has scope, duration, approver, and separate field configuration.

Do not replace this requirement with “mask data when viewing logs.” If the original payload has already been sent and stored in the logging platform, masking in the UI only restricts one viewing path. Field-reduction decisions should be enforced before transfer to destinations that do not need that data.

For security events, retain the minimal information sufficient for the defined threat model: action type, timestamp, outcome, resource scope, and references needed for investigation. Decisions to retain IP addresses, actor identifiers, or correlation data must have specific purposes and durations; do not strip all security evidence just to shrink logs.

## 8. Constrain duration across the entire lifecycle

### 8.1. Specify durations with anchors and completion deadlines

“Retain for 30 days” is not clear enough without knowing whether 30 days runs from creation, workshop end, or last update. Distinguish:

- **Anchor event:** the business event that starts the clock.
- **End-of-need time:** after this time, the data no longer serves its recorded purpose.
- **Execution deadline:** maximum lag for systems to process deletion or transformation.
- **Completion scope:** which primary stores, caches, indexes, exports, queues, and recipients have been processed.
- **Exceptions:** which data is retained, under what decision, until when, and who has access.

The table below is a hypothetical policy for the example and must be decided by business and data owners before use:

| Data group | End-of-need anchor in the example | Illustrative execution deadline | Scope and notes |
|---|---|---|---|
| Unexecuted reminder tasks | Workshop start time | Stop executing immediately once past due; purge task records within 24 hours | Workers check expiration on retries and replays as well |
| Delivery results for support | 14 days after workshop ends | Delete from results store and index within the next 24 hours | Separate security events follow a separate policy |
| Temporary support exports | 24 hours after creation | Block downloads upon expiration; delete object within the next 24 hours | Includes object versions and system-created copies |
| Registration records for post-event management and adjustments | 30 days after workshop ends | Process online store and cache within the next 24 hours | Adjustment needs must be explicitly recorded in P-REG |
| Deduplication store for counting events | End of supported replay window | Per approved purge deadline for that window | Contains only required event IDs, no user profiles |

At product specification time, the replay window and purge deadline must have concrete values. “Per supported window” cannot be treated as a final acceptance criterion if operations has not established that window.

Physical deletion deadlines and user-download cutoffs are two distinct conditions. An expired URL does not prove the object was deleted. Conversely, batch deletion jobs do not allow endpoints to keep serving data whose access period has expired.

### 8.2. Account for error paths and recovery copies

A deletion decision must address the following cases:

1. Primary store deleted, yet cache or index still returns the old record.
2. Error queue still holds payloads containing data past its end-of-need time.
3. Temporarily paused consumer restarts and writes old data back.
4. Export was created but never downloaded, or was already shared elsewhere.
5. Backups still contain old records and may be restored later.

For immutable backups, the design must state backup expiration, access permissions during retention, and handling upon restore. It may be necessary to maintain a minimal deletion-marker set to reapply before opening the system for use. That marker set also has its own purpose, data fields, access permissions, and expiration; it must not silently become a permanent user history.

Do not report “all copies deleted immediately” if the architecture actually only deletes online stores and waits for backups to expire. Processing status should clearly separate scopes completed, pending, and retained under exception. `deleted = true` in a business table is just a status flag if the source data remains readable.

An exception to retain data for investigation or applicable obligations must identify the exact records and fields to keep. It does not automatically expand into permission to keep the entire store or continue using the data for product analytics. It requires an owner, decision basis, review deadline, and dedicated access restrictions.

## 9. Distinguish from related measures

| Measure | What it does | What else to check for minimization |
|---|---|---|
| Encryption | Restricts reading data without the right key | Does the field need to exist, where is it decrypted, and how long is it kept? |
| UI masking | Reduces information shown on one screen | Do the API, browser memory, and backend stores still hold the full copy? |
| Pseudonymization | Replaces an identifier with another value | Who can re-link it, and is the same identifier shared across purposes? |
| Aggregation | Turns detailed records into group results | Are groups too small, or can values be inferred via repeated queries? |
| Authorization | Limits subjects permitted to access data | Do authorized users receive more fields than the task requires? |
| Retention limits | Limits how long data exists | Did redundant data need to be collected in the first place? |

### 9.1. Hashing emails does not automatically make data anonymous

A deterministic hash of an email can still link events belonging to the same person. Anyone with a set of candidate addresses can also compute hashes to compare. Removing the name column from a table is therefore insufficient to prove identifiability is gone.

If a substitute identifier is needed for correlation within a specific scope, a random code with a protected mapping table or a keyed transformation under cryptographic policy can be designed. The choice depends on purpose and threat model. Both still require controlling linkability, authorized accessors, mapping or key management, and usage duration. Do not label data “anonymous” just because email is not displayed.

The W3C describes de-identified data as providing high confidence that an individual cannot be identified directly or indirectly, even when combined with other available information. This requirement goes far beyond replacing an identifier column. [W3C Privacy Principles — De-identified Data](https://www.w3.org/TR/privacy-principles/#de-identified-data)

### 9.2. Aggregation must consider query capabilities

A store counting by workshop and day may not need account references. However, a report on a workshop with very few people, combined with a public attendee list, can still leak information. A report recipient could compare two similar filters to deduce one person's contribution.

Depending on risk, the reporting contract may require reducing filter dimensions, widening time intervals, limiting queries, or publishing only sufficiently large groups. A single group-size threshold does not guarantee anonymity for every dataset. Any claim about protection level must align with auxiliary data sources and actual query permissions.

For P-COUNT, the business meaning of the count must also be preserved. The specification must decide whether to count registration creations or currently active registrations, and which day a cancellation affects. Deduplication can use `eventId` in a dedicated store bounded by the replay window; email is not needed for deduplication. If infinite replay capability is kept, do not assume a short-lived deduplication cache still guarantees accurate counts.

## 10. Translate risks into a traceable requirement set

A useful requirement template contains these elements:

```text
ID and purpose
Risk to reduce
Data and component scope
Mandatory or prohibited behavior
Timing/applicability conditions
Acceptance criteria
Evidence to collect
Owner and exception rules
```

The requirements below are proposals for the workshop scenario. They illustrate how to specify requirements, not executed test results.

### DM-01 — Constrain registration input

**Purpose:** P-REG and P-REMIND opt-in. **Risk:** collecting extra profile fields or letting clients assign registration ownership.

The create-registration API accepts only `workshopId` and `emailReminder` in the body; identity comes from the verified authentication context. Out-of-contract properties are rejected with a defined error. Error handling does not reflect out-of-contract values into responses or logs. The API field allowlist must be enforced at runtime, not just documented.

**Acceptance:** valid requests create registrations for the authenticated user. Requests adding email, date of birth, `accountRef`, or administrative properties create no records and modify no other accounts. Gateway, application, and observability layers do not store rejected bodies. Request size limits are verified separately to cover stages prior to validation.

**Evidence:** API contract, parser/binding configuration, and observation of accepted and rejected paths using synthetic data. **Owner:** registration service team.

### DM-02 — Resolve recipient address only for valid delivery tasks

**Purpose:** P-REMIND. **Risk:** copying emails into multiple stores or sending mail after preferences change.

The queue stores only approved task fields, containing no emails or profile content. Before each send, the worker verifies the task has not expired, the registration remains valid, and the user still opts in to reminders; it then asks the account service to resolve the recipient address within the permitted task scope. The worker must not arbitrarily query addresses of other accounts.

**Acceptance:** opting out before worker processing prevents a new send. Retries after workshop start time send no mail. Normal and error queue payloads contain no emails. If the provider already accepted the task before the user changed preferences, status must reflect actual cancellation limits and follow the integration contract; do not promise recalling already-sent mail.

**Evidence:** message contracts, account-service call permissions, task processing traces, and integration payloads. **Owner:** notifications team with account team.

### DM-03 — Limit data for statistics

**Purpose:** P-COUNT. **Risk:** creating a user-linkable behavioral history store for a need that requires only counts.

Statistics events contain only `eventId`, `workshopId`, `registrationDay`, and counter delta type. `eventId` supports deduplication within the specified replay window. The aggregation store holds no registrant profiles; the deduplication store isolates access permissions and expiration. Event schemas disallow arbitrary fields.

**Acceptance:** adding email or account reference fields is blocked before emitting events into the statistics stream. Replayed events within the supported window do not corrupt results. Verify retries, cancellations, and event ordering per finalized counter semantics. Report readers cannot access the deduplication store or profile sources just because they can view counts.

**Evidence:** event contracts, consumer permission configs, synthetic data samples, and replay scenarios. **Owner:** statistics team and event-producing team.

### DM-04 — Limit support responses

**Purpose:** P-SUPPORT. **Risk:** support agents viewing data unnecessary for troubleshooting mail delivery.

The delivery-status endpoint returns `registrationId`, `deliveryStatus`, and `lastAttemptAt` for a registration the caller is authorized to support. Queries select the corresponding columns; do not serialize full entities. Any request for extra fields must be evaluated against a specific task.

**Acceptance:** responses contain no email, full name, token, or out-of-contract profile data, even when new fields are added to the source entity. Requests for registrations outside authorized scope return no data. Support export flows adhere to a separately approved field set.

**Evidence:** response contracts, query projections, object-level authorization checks, and export inspection. **Owner:** support tools team.

### DM-05 — Limit telemetry while keeping sufficient evidence

**Purpose:** P-SUPPORT and separately specified security monitoring purposes. **Risk:** private data and secrets spreading into the observability platform.

Registration and reminder flows do not write request/response bodies, email addresses, or credentials to standard telemetry. Provider error codes must be mapped to an allowlisted value set before logging. Required security events are logged under a dedicated schema, access permissions, and retention period.

**Acceptance:** synthetic marker emails and tokens do not appear in gateway logs, application logs, traces, crash reports, or error queues within verification scope. Timeouts, validation errors, invalid callbacks, and provider errors still produce required categorized events without carrying out-of-contract raw values.

**Evidence:** collection configurations, event schemas, and inspection of the listed destinations. **Owner:** service teams and observability platform team.

### DM-06 — Enforce deadlines and prevent data resurrection

**Purpose:** limit lifetime per data group. **Risk:** expired copies remaining or replays/restores recreating deleted data.

Data groups apply approved anchors and completion deadlines. Cleanup tasks must be safely re-runnable, record minimal results, report errors, and resume unfinished portions. Data past its access expiration must not be served merely because physical cleanup has not finished. Backup restores and replays must apply deletion or expiration decisions before reopening data.

**Acceptance:** records on either side of time boundaries behave correctly; cache cleanup errors are never reported as full completion; retries do not recreate expired data. Recovery scenarios provide evidence of reapplying deletion decisions. Unexpired backups are documented per policy with restricted access, not reported as physically deleted.

**Evidence:** expiration configs, scoped cleanup job reports, replay and recovery drills. **Owner:** service teams in coordination with storage and operations teams.

## 11. Designing acceptance evidence

A data field contract can look right on paper yet fail at runtime. Conversely, one search finding no email in logs is not enough to prove every processing path is safe. Multiple kinds of evidence must be combined.

| Evidence type | What it helps answer | Limits to record |
|---|---|---|
| Input/output/event contracts | Which field sets were agreed upon? | Does not prove runtime enforcement |
| Queries and binding configs | Do components select the right fields? | May miss middleware and error paths |
| Observation with synthetic data | Which destinations does data actually reach in scenarios? | Depends on scenario, sampling, and collection window |
| Inspection of stored data and exports | Which stores still hold out-of-contract values? | Scanners cannot recognize every data format |
| Expiration, replay, and restore tests | Are lifecycle rules enforced? | Does not cover un-scoped destinations or backups |
| Deployment configuration audit | Does the running environment match the design? | Configs can drift after the snapshot point |

### 11.1. Use recognizable synthetic data

Illustrative addresses like `min-check-482@example.invalid`, a marker string in a forbidden field, and fake tokens with no real permissions can be used. The goal is to check whether those values leak into disallowed locations, not to inject real personal data into a test system.

Observation destinations should be listed beforehand: registration store, statistics store, cache, normal queues, error queues, gateway logs, traces, error reports, and exports. For external integrations, use appropriate test environments or mocks; do not send test data outside authorized procedures.

If traces are sampled or logs arrive incompletely, conclusions must explicitly note those limits. “Not seen in collected records” differs from proof that the path never logs data. Strict schemas and controls at emission points complement observation.

### 11.2. Scenarios needed in the test plan

- Successful registration flows with and without reminder opt-in.
- Client sending extra fields or trying to assign another registration owner.
- Provider returning errors containing the recipient address in free-form text.
- Worker failing and retrying; task moving to the error queue.
- User changing opt-in choice or address before the next send.
- Registration or task expiring right as the consumer processes it.
- Primary store succeeding at deletion while a secondary destination is temporarily down.
- Restoring from a backup containing data prior to a deletion decision.
- Entity gaining a sensitive field while the support API preserves the old contract.

Every scenario must include both data-reduction evidence and functional-correctness evidence. For instance, not sending email when a user has not opted in is correct behavior; failing to send any email due to missing required data is a functional defect.

## 12. Track using metrics with clear denominators

Do not rely solely on a “number of columns removed” metric. One team might drop a database column while leaving the data in logs; another might reduce granularity and destination count without changing column count.

Useful metrics include:

| Metric | How to interpret |
|---|---|
| Percentage of fields with purpose decisions | Fields with complete purpose, owner, and lifecycle rules / fields in inventory scope |
| Percentage of destinations with field contracts | Destinations with schemas and retention policies / total identified destinations |
| Overdue online records | Records without valid exceptions still existing past completion deadline |
| Deletion execution latency by destination | Time elapsed from request anchor to completion at each destination |
| Exceptions overdue for review | Technically active exceptions past their review date |
| Out-of-contract data detections | Detection count, affected destinations, and remediation time |

Denominators must be versioned and timestamped. “100% of destinations have policies” applies only to known destinations; it does not prove the entire system has been discovered. Metrics themselves must not use user identifiers as labels. When investigating a specific record, use an authorized query channel rather than turning the metrics store into a new profile store.

## 13. Managing changes and existing data

Minimization must cover both future schemas and existing data. A design change typically follows this sequence:

1. Finalize the new purpose and field set; identify all affected producers, consumers, and copies.
2. Update recipients to use the minimal contract; verify error paths and required functions.
3. Stop emitting or collecting excess fields at the source; prevent old versions from re-populating that data.
4. Process historical data per approved scope, deadlines, and exceptions.
5. Monitor pending destinations, recovery copies, and rollback paths that might resume collecting the field.

Do not assume deploying a new DTO finishes handling old data. Nor should you arbitrarily delete data still needed for identified functions or obligations. Decisions must specify records, fields, timing, impact, and completion evidence.

When a new feature needs more data, the requirement change must explain why a lower-data option is insufficient. For example, a certificate feature can ask for the certificate name when the user requests issuance. That does not authorize making legal name mandatory for all prior registrations.

A technical exception—such as temporarily increasing diagnostics during an incident—must specify at minimum:

- The incident and question to answer.
- Exact added fields, sources, and destinations.
- Subject scope, start time, and automatic end time.
- Access permissions, copy cleanup responsibility, and completion evidence.
- Authorized decision maker within the organization.

Ending an exception requires closing the collection channel, not just closing a ticket. If extra data remains in debug configs, snapshots, or support stores, data-handling obligations are not finished.

## 14. Practices that create a false sense of completion

| Practice | Why it falls short | Corrective direction |
|---|---|---|
| Sending entire entities and hiding columns in UI | Client already received unneeded data | Project fields and enforce permissions on the server |
| Only encrypting all fields | Still collects and retains excess data | Decide necessity first, then protect needed data |
| Hashing emails and calling them anonymous | Can still be linked or matched against candidate sets | Model identifiability and restrict correlation |
| Deleting primary store while keeping DLQ forever | Copies with old data persist | Specify lifecycle for retries, DLQs, and replays |
| Enabling body logging when debugging | Opens an out-of-contract collection stream | Select diagnostic fields, constrain scope and duration |
| Collecting extra fields because they are optional | Optionality does not justify purpose | Add to forms only with a clear need |
| Using “no PII found” as sole evidence | Scanners can miss derived or encrypted data | Combine contracts, data flows, and runtime observation |
| Removing all identifiers from security logs | May lose required investigative context | Specify an adequate evidence set with permissions and retention |

## 15. Practice exercise

A team wants to improve P-SUPPORT by adding email, full name, IP address, request body, and full provider callbacks to every reminder task. Their rationale is that support agents will have everything on one screen.

Develop an alternative proposal containing:

1. Support questions that need answering, such as whether mail was not scheduled, the task expired, or the provider temporarily rejected it.
2. The minimal field set answering each question and where to look up extra data only when truly needed.
3. Separate contracts for delivery tasks, outcome events, support responses, and security logs.
4. End-of-need anchors, execution deadlines, and copy scopes for each group.
5. Two failure scenarios that could leak data outside the contract and evidence to detect them.

A well-grounded option might use task ID, status, timestamp, and categorized error codes on the regular screen; permission to query additional contact data appears only for tasks with an identified need. The proposal must demonstrate that support agents can still resolve incidents, not merely that fields were removed.

The standard of a good minimization requirement is explaining **which data, for which purpose, where, until when, who is accountable, and how it is proven**. Those answers must follow data through happy paths, error paths, copies, and recovery.
