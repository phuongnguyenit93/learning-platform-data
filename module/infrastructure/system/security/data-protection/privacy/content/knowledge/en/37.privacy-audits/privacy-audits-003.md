# Reconciling Data Inventory with Source Code

A **data inventory** might state that an application only collects an email address to confirm an appointment and retains it for 30 days. Meanwhile, the source code may automatically send phone numbers, IP addresses, and free-text notes to an analytics platform, log full request bodies, or copy records into a backup table with no deletion schedule. Conversely, the inventory might list a field removed from the product long ago without ever being updated. Both situations cause the organization to misjudge the scope of personal data it processes.

**Reconciling data inventory with source code** is a systematic audit activity verifying whether declared details about **data, purposes, processing locations, recipients, access controls, and retention limits** match actual design and implementation behavior. It is part of the **Assessment and Audits** chapter within the **SECURITY_DATA_PROTECTION_PRIVACY** module. This activity operationalizes **Privacy by Design**, collection minimization, transparency, sharing governance, retention/deletion, data subject rights support, and detection of when a privacy impact assessment is needed.

After this lesson, learners will be able to:

- Understand differences among a **data inventory**, data flow diagrams, storage schemas, code declarations, and operational evidence.
- Map from **processing purpose → data category → technical field → source → storage → consumer → retention → owner**.
- Perform **bidirectional reconciliation**: starting from inventory to find system proof, and starting from code to uncover undeclared processing.
- Classify discrepancies such as **uninventoried data**, **fields exceeding purpose**, **omitted sharing paths**, or **paper-only retention**.
- Build synthetic-data tests, code-level contract assertions, and CI/CD change-review gates.
- Write audit conclusions with evidence, scope limitations, and verifiable remediation plans.

## 1. What is a data inventory, and what is it not?

A **data inventory** is a structured catalog describing datasets or processing activities managed by an organization. It typically answers: **what data** the organization processes, **whose**, **why**, **from where**, **where**, **for whom**, **for how long**, and **who is accountable**.

In practice, an inventory may operate at the **processing activity** level (e.g., "appointment confirmation"), **dataset** level ("appointments"), **field** level ("contact_email"), and **data flow** level ("to email delivery provider"). An overly generic inventory like "customer info stored in system" is hard to verify against source code.

| Document / source | Questions it answers well | Limitations |
| --- | --- | --- |
| **Data inventory / record of processing** | Data types, purposes, subjects, recipients, retention, owners | Can be stale or overly broad |
| **Data flow diagram** | Where info moves from and to, across which boundaries | Often omits individual fields or error-path behavior |
| **Database / ORM schema** | Which columns a system is capable of storing | Unused columns exist; data in caches, logs, and files lacks schemas |
| **API / event contract** | Which data is designed to flow across interfaces | Consumers may process extra fields; live payloads may diverge from contracts |
| **Source code and configuration** | Components creating/reading/forwarding data; flags and routes | Dynamic branches or external libraries may evade static search |
| **Runtime observation / audit logs** | Which data actually traversed test paths under given configs | Does not prove all branches, releases, or users behave identically |
| **Contracts, policies, and DPIA** | Responsibilities, sharing terms, and assessed risks | Do not self-prove enforcement in code |

A quality audit conclusion connects **declarations with technical evidence and live behavior**. "Not found in code" does not prove a data type isn't processed; data might reside in SaaS tools, separate pipelines, or deployment configs. Similarly, "column exists in schema" does not prove real personal records are stored there.

### Four states to distinguish

1. **Declaration and reality match:** inventory says email confirms bookings; contracts, controlled logs, and tests align with the description.
2. **Present in reality, missing in inventory:** SDK sends device ID or logs record raw bodies, while inventory lacks the corresponding purpose and recipient.
3. **Present in inventory, not found in reality:** a retired flow, no longer deployed, or outside test coverage.
4. **Declared but details diverge:** catalog lists province-level region while code sends GPS coordinates, or lists 30-day retention while the deletion job never runs.

Never classify state (3) as "does not exist" without checking versions, environments, and all processing paths.

## 2. An inventory record good enough for reconciliation

To match against code, the inventory needs traceable keys and descriptions. Depending on the organization, an entry may represent a field under a purpose or a group of fields handled identically.

| Inventory attribute | Synthetic example | What to reconcile against |
| --- | --- | --- |
| Processing purpose ID | BOOKING_CONFIRMATION | Requirements docs, endpoints, jobs, and consumers |
| Business data name | Confirmation email | Field name contact_email, aliases, mappings |
| Data subject | Booking user | Access controls and account models |
| Collection source | Booking form | Forms, API requests, SDKs, imports |
| Classification level | Personal data | Metadata and field control rules |
| Granularity / frequency | One email per confirmed booking | Payloads, send schedules, telemetry |
| Processing / storage locations | Booking DB, notification queue | ORMs, migrations, brokers, storage, configs |
| Recipients and roles | Approved email provider | API clients, webhooks, contracts/target addresses |
| Secondary purpose / analytics | Do not forward email to analytics | Tracking plans, event serializers, runtime |
| Retention / deletion conditions | 30 days in learning example | TTLs, scheduled jobs, backup policies, test results |
| Basis and transparency info | Per active assessment record | Privacy workflows and user-facing notices |
| Owner and version | Booking team, inventory v3 | CODEOWNERS, change approvers, update history |

**YAML example of a synthetic inventory entry:**

~~~yaml
inventory_id: INV-BOOKING-EMAIL-001
purpose_id: BOOKING_CONFIRMATION
data_subject: booking_user
business_field: confirmation_email
technical_fields:
  - booking.contact_email
  - notification.recipient_email
source: booking_form
processing:
  - booking_api
  - email_notification_worker
storage:
  - booking_database
  - notification_queue
recipients:
  - approved_email_provider
prohibited_for:
  - product_analytics
retention:
  example_policy: 30_days
  actual_policy_must_be_verified: true
owner: booking_team
classification: personal_data
~~~

This is an **illustrative template**, not a live operational configuration, and **30 days is not a universal statutory limit**. Placeholders like "approved_email_provider" must be replaced with actual vendor identifiers and conditions in internal records. If the same email serves customer support or anti-fraud under separate purposes, do not merge them into one purpose without clearly separating scope.

## 3. Do not match column names only: inspect the entire code surface

One field can carry multiple names across layers. "Phone number" might be `phone` in UI, `contactNumber` in API, `customer_msisdn` in the database, and `receiver` in an SMS event. Conversely, fields named `metadata` or `properties` can hold almost anything.

| Surface to examine | Project trace examples | Risk if overlooked |
| --- | --- | --- |
| **UI / forms / mobile** | Inputs, auto-fill, camera/location permissions, local storage | Collected before form submission or captured outside feature scope |
| **API request / response** | Route handlers, DTOs, serializers, validation, GraphQL resolvers | Over-posting, returning more fields than authorized |
| **Domain model / ORM** | Fields, relations, mappers, computed properties | Data hidden in generic fields or copied via mappings |
| **Database / migrations** | CREATE/ALTER TABLE, triggers, stored procedures | Legacy copies or uncataloged columns |
| **Events and messages** | Producers, schema registries, topics, queues, DLQs, webhooks | PII fan-out to consumers lacking purpose |
| **Batch / data pipelines** | ETL, ELT, data warehouses, notebooks, scheduled jobs | Pulling raw datasets into analytics or unbounded duplication |
| **Logging / observability** | Loggers, tracing attributes, crash reports, metric labels | Recording payloads, tokens, IPs, or private notes |
| **SDKs / third parties** | Analytics, ads, chat, email, push, AI services | Auto-collecting extra fields or sending to unregistered recipients |
| **Caches / files / exports** | Redis, blob storage, CSV, PDF, downloads | Copies living outside the database or exceeding access scope |
| **Infrastructure / config** | IaC, secrets/configs, broker ACLs, object storage, TTLs | Actual sharing permissions or retention diverging from design |
| **Backups / recovery** | Snapshots, retention configs, restore playbooks | Deleted data reappearing after restore |
| **Test fixtures and debug data** | Data seeds, sample payloads, test logs | Real data accidentally copied to lower-security environments |

**Audit scope does not end at the current repository.** Outsourced services, console configurations, legacy systems, personal notebooks, and server-side routes outside app code can all process data. Findings must distinguish examined sources from **unverified dependencies**.

## 4. Mapping data flows to trace fields to recipients

Before searching for field names, map primary flows and copy-generating branches:

~~~mermaid
flowchart LR
    A[Booking Form] --> B[Booking API]
    B --> C[(Booking DB)]
    B --> D[Notification event]
    D --> E[Email worker]
    E --> F[Email Provider]
    B --> G[Logs / tracing]
    B --> H[Analytics event]
    C --> I[Backup / export]
    H --> J[Analytics Store]
~~~

Ask the same question at every arrow: **which data passes through, for what purpose, who is authorized to receive it, and how long is it kept?**

A trace table might look like:

| Flow ID | Source → Destination | Permitted fields / output | Expected evidence |
| --- | --- | --- | --- |
| FLOW-01 | Form → Booking API | contact_email when email selected | Frontend mapping, API schema, network test |
| FLOW-02 | Booking API → Booking DB | Booking details needed for fulfillment | ORM, migrations, test records |
| FLOW-03 | Booking API → Email worker | Email and minimal template ID | Producer, message schema, DLQ |
| FLOW-04 | Email worker → Provider | Recipient email and required content | Client config, contract, synthetic request |
| FLOW-05 | Booking API → Analytics | Approved purpose metrics, no email | Tracking plan, event schema, runtime |
| FLOW-06 | Booking DB → Backup | Data per approved retention policy | Backup config, restore test, expiry schedule |

FLOW-05 is included **specifically to catch deviations**, even though the inventory states "do not forward email to analytics." Audits verify not only where data is declared to exist, but also **where a field must never appear**.

## 5. Audit preparation: scope, versions, and evidence

A conclusion like "inventory matches source code" means little without stating **which code version, deployed where, and at what time**.

Document scope beforehand:

1. **Services and features:** e.g., booking, notifications, reporting; never implicitly claim whole-company coverage.
2. **Versions:** commits/releases, branches, schema versions, feature flag states.
3. **Environments:** staging, test environment, or authorized read-only production; config differences across environments must be noted.
4. **Snapshot timing:** inventory pull date, code review date, migration/deployment states.
5. **Partners and infrastructure:** components under direct control vs. items needing third-party docs/confirmations.
6. **Access boundaries:** who can view code, diagrams, logs, or metadata; location of restricted evidence stores.
7. **Test data:** use synthetic/canary fixtures whenever possible; never copy real profiles into tickets or notebooks.
8. **Acceptance criteria:** what constitutes sufficient reconciliation and what triggers follow-up verification.

**Safety rule:** data inventory audits are normally **read-only and controlled verification activities**. Never run bulk queries, export real data, or modify production permissions just to check if a field exists. When live behavior verification is required, use approved permissions and test scenarios with minimal data and evidence.

## 6. Bidirectional reconciliation process

Starting only from inventory risks **missing undeclared processing flows**. Starting only from code yields contextless field lists. Therefore, inspect **in both directions and merge results**.

### Direction A: from inventory to source code

1. Select a purpose or dataset from the inventory.
2. Identify business field names, aliases, name variants, and expected components.
3. Locate creation points: forms, devices, APIs, imports, jobs, or third parties.
4. Trace transformations, serializers, mappings, and boundaries across network/queues/storage.
5. Verify storage locations, recipients, and deletion policies per inventory.
6. Find test or runtime evidence proving behavior in the relevant environment.
7. Record **Matched / Mismatch / Not observed / Not verified**; never speculate when lacking access or scope.

### Direction B: from source code to inventory

1. Enumerate **collection and data generation points**: endpoints, forms, permissions, logs, events, SDKs, exports, ETLs.
2. List fields, identifiable values, and persistent IDs, including contents inside metadata or free text.
3. Identify where data is transmitted, stored, copied, inferred, and which principals have access.
4. For each processing behavior, locate the inventory entry describing **purpose, source, recipient, retention**.
5. If an entry is missing or under-described, log a finding and assign an owner to verify.
6. If legacy code no longer executes, require proof via feature flags, call paths, deployment artifacts, or migration history rather than deleting inventory entries unilaterally.

~~~mermaid
flowchart TD
    A[Snapshot inventory and system versions] --> B[Backward trace: inventory to code]
    A --> C[Forward trace: code to inventory]
    B --> D[Flow and evidence matrix]
    C --> D
    D --> E{Do purpose, fields, recipients, retention match?}
    E -- With evidence --> F[Matched within inspected scope]
    E -- Discrepancy --> G[Log finding, assess risk]
    E -- Missing evidence --> H[Not verified / request confirmation]
    G --> I[Fix code or update inventory to authorized reality]
    H --> J[Supply additional evidence sources]
    I --> K[Retest and record approval trail]
    J --> D
~~~

**Never "prettify" the inventory by simply adding every field found in code.** A field collected outside its purpose may be a defect that must be **removed from the flow**, not an activity legitimized merely by updating a catalog.

## 7. Matching fields across layers without confusion

Matching on **identical names** is a starting point, not a conclusion. For example:

~~~text
UI:               notificationEmail
API request:      contact.email
Domain model:     bookingContact
Database:         appointments.contact_email
Event:            recipient
Provider payload: to_address
~~~

Five names may refer to the same personal datum. Conversely, an `email` field in an internal service might be an employee email rather than a customer email; verify **source and data subject**.

To match accurately, add:

- **Transformation paths:** mapping functions, DTOs/serializers, SQL SELECT/INSERT, ETL jobs, or event consumers.
- **Semantics:** does the field serve communication, authentication, fraud prevention, or marketing?
- **Origin:** user-supplied, guardian-entered, device-generated, external processor, or inferred.
- **Linkable identifiers:** `user_id`, `session_id`, phone hash, IP, or `device_id` may be personal data depending on context.
- **Granularity:** `date_of_birth` differs from `age_band`; precise GPS differs from user-selected region.
- **Persistence and access:** the same field may sit in a transient queue, a long-term table, or a public export.

Fields like **raw_payload**, **json_blob**, **extra**, **attributes**, **context**, **metadata**, and **notes** require careful inspection because the field name reveals nothing about internal contents. You may need to check nested schemas, JSON builders, or controlled canary samples.

## 8. Practical scenario: inventory says less than code processes

Suppose a booking app has these inventory entries:

| Purpose | Declared data | Recipients | Retention |
| --- | --- | --- | --- |
| Email booking confirmation | email, booking ID | Email worker and approved provider | Example policy: 30 days |
| Operational reporting | Daily booking count per service | Internal reporting system | Per statistical policy |

During the audit, the team finds a hypothetical event-builder function:

~~~python
def booking_created_event(booking: dict) -> dict:
    # Illustrative example of excess data placed into an event.
    return {
        "event_type": "BookingCreated",
        "booking_id": booking["id"],
        "email": booking["contact_email"],
        "phone": booking.get("contact_phone"),
        "birth_date": booking.get("date_of_birth"),
        "precise_location": booking.get("device_location"),
        "user_note": booking.get("private_note"),
    }
~~~

If this event enters a shared topic subscribed to by both analytics and the email worker, **the analytics path receives extra data unnecessary for counting bookings**, and the inventory omits multiple fields, recipients, purposes, and risks. Encrypting data in transit does not answer **why analytics receives and uses those fields**.

### Analyzing each discrepancy

| Finding | Technical evidence to collect | Remediation direction |
| --- | --- | --- |
| Event contains phone, birth_date, and precise_location | Producer mapping, schema, test event | Question purpose and drop unnecessary fields; do not default to adding to inventory |
| Analytics subscribes to shared topic | Consumer ACLs, handler code, test events | Split topics, restrict permissions, emit minimal metrics |
| Free-text notes copied | Origin of private_note and downstream queue/log mappings | Strip at producer or enforce purpose-bound contracts |
| 30-day retention is declaration-only | TTL/deletion jobs, backups, policy test results | Implement retention enforcement, reconcile copies, document valid exceptions |
| Email provider may log requests | Client config, processing terms, provider confirmation | Control sent fields, permissions, and recipient retention |

**What not to do:** announce "user data leaked" merely from seeing those fields in code. Verify whether the call path is deployed/active, what consumers actually receive, and whether real personal data traversed it. Even so, the code signal remains a **finding requiring investigation**.

## 9. Static search: useful for suspect lists, insufficient for confirmation

An auditor may search keywords inside an authorized repository, such as sensitive field names, publish calls, API clients, SDKs, loggers, and retention jobs.

### 9.1. Reference search commands

~~~bash
# Run inside an authorized repository; locates code sites only.
# Field names are illustrative; do not infer complete data flows from matches alone.
rg -n "email|phone|date_of_birth|device_id|gps|location" src
rg -n "publish|send_event|track|analytics|webhook|logger" src
rg -n "delete|expire|ttl|retention|purge|cleanup" src
rg -n "export|csv|backup|snapshot|upload" src
~~~

Locating **code processing sites** does not require reading or printing real data. Matches can come from comments, documentation, tests, unrelated terms, or dead code.

### 9.2. What grep typically misses

- Fields renamed via mappings, aliases, and code generation.
- Data passed as whole objects, dynamic JSON, or binary payloads.
- ORMs auto-serializing attributes or services receiving library-generated fields.
- SDK settings configured via web consoles or remote configuration.
- Dynamic SQL, stored procedures, triggers, and scripts outside the repo.
- Events crossing queues to consumers in separate repositories.
- Model-generated data, such as behavioral labels or linkable embeddings.
- Flows gated by feature flags, region/role conditions, or error branches.

Static search results should therefore serve as **inputs to tracing**, combined with schema inspection, deployment configs, permissions, and controlled testing.

## 10. Checking contracts in code: allowed and prohibited fields

For flows with explicit contracts, inventory rules can become **test assertions**. For example, reporting events may contain only service type, status, and appropriately aggregated dates—no emails or individual locations.

~~~python
ALLOWED_REPORT_FIELDS = {
    "service_code",
    "booking_day",
    "completed_count",
}


def build_daily_booking_report(service_code: str, day: str, count: int) -> dict:
    if count < 0:
        raise ValueError("count must not be negative")
    return {
        "service_code": service_code,
        "booking_day": day,
        "completed_count": count,
    }


def test_report_contract_excludes_contact_and_location():
    result = build_daily_booking_report("CONSULT-DEMO", "2026-11-30", 18)
    assert set(result) == ALLOWED_REPORT_FIELDS
    assert not any(
        field in result
        for field in ("email", "phone", "birth_date", "precise_location")
    )


def test_report_contract_rejects_invalid_aggregate():
    try:
        build_daily_booking_report("CONSULT-DEMO", "2026-11-30", -1)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid count must be rejected")
~~~

This is **illustrative Python code** for a field contract, not production evidence. Further verification must confirm:

1. Data pipelines actually invoke the report builder rather than emitting raw bookings beforehand.
2. Aggregated datasets maintain sufficient group sizes to prevent singling out individuals in small cohorts.
3. Services, logs, caches, queues, and providers do not receive raw records outside purpose.
4. Valid fields are not abused to smuggle personal info, such as putting an email inside `service_code`.

### 10.1. Diffing inventory against published schemas

If a team maintains a machine-readable registry of **permitted published fields**, CI can verify:

~~~python
def find_contract_differences(
    declared_fields: set[str],
    published_fields: set[str],
) -> dict[str, set[str]]:
    return {
        "unlisted_in_inventory": published_fields - declared_fields,
        "declared_not_published": declared_fields - published_fields,
    }


def test_no_unlisted_fields_in_public_event():
    declared = {"event_id", "service_code", "booking_day"}
    published = {"event_id", "service_code", "booking_day", "phone"}
    differences = find_contract_differences(declared, published)
    assert differences["unlisted_in_inventory"] == set()
~~~

The final test **intentionally fails** because `published` includes undeclared `phone`. This demonstrates a reproducible check gate, not a bug in the lesson. In real projects, tests must compare against **schemas built/published by the live pipeline** rather than hand-typed sets, alongside semantic review before admitting new fields.

### 10.2. Avoid confusing schema checks with compliance

Identical field lists prove only that **field names** align at one boundary. They do not prove every processing activity has a legal basis, every purpose is disclosed, data is deleted on schedule, or consumers stay within scope. Those require **additional evidence**.

## 11. Runtime verification using synthetic data and canaries

Source code shows which paths **can run**; runtime verification reveals what **actually happens in a controlled scenario**.

For instance, use a test account with synthetic strings:

~~~json
{
  "booking_id": "BOOK-DEMO-042",
  "contact_email": "privacy-audit-042@example.invalid",
  "contact_phone": "PHONE_CANARY_NOT_NEEDED",
  "private_note": "PRIVATE_NOTE_CANARY_042",
  "device_location": "GPS_CANARY_NOT_NEEDED"
}
~~~

Then execute a booking flow **requiring email confirmation only** and inspect:

| Observation point | What should appear | What must not appear |
| --- | --- | --- |
| Client request | Fields per booking contract | Precise location or unrequested fields |
| Operational database | Record needed for booking handling | Excess fields not serving declared purposes |
| Email worker / provider | Recipient email and minimal message content | private_note, phone, GPS unrelated to notification |
| Analytics event | Approved metrics at proper granularity | Email, phone, private_note, unnecessary personal IDs |
| Logs / tracing | Request ID, event type, appropriate status | Raw request body, tokens, sensitive canaries |
| Queue / DLQ | Schema-compliant messages, permissions, TTLs | Out-of-contract fields or indefinite copies |
| Exports / reports | Columns and cohorts matching recipient permissions | Hidden columns, extra sheets, metadata leaking PII |

**Not seeing a canary in one log does not prove the data exists nowhere else.** The canary may be transformed, encoded, tokenized, batch-sent later, or emitted only on error paths. Record exact scope, version, account, and endpoints observed.

### Test edge and rare states too

- User abandons form or declines optional fields.
- User switches from SMS to email; is `phone` still transmitted?
- API returns validation/authentication errors; is raw input written to exceptions?
- Network failure sends a message to retry queues or DLQs.
- A new consumer subscribes to an existing topic; is data broadcast more broadly?
- User withdraws consent/changes permissions; do stored data and third-party flows update?
- After deletion or backup restore, does expired data return?

Testing these states is vital because many excessive data flows live in **error branches and background systems** outside the happy path normally tested.

## 12. Reconciling retention, backups, and data subject rights

Inventory may state a retention duration while source code or operational configs lack enforcement. Audits must reconcile **rules**, **jobs**, **exception conditions**, **completion proof**, and **downstream copies**.

### 12.1. Inspecting deletion paths

| Where data may reside | Evidence to check | Key questions |
| --- | --- | --- |
| Primary tables | Deletion/anonymization jobs, queries, record states | Do expiry conditions actually execute? |
| Temp tables / outbox | TTLs, cleanup jobs, backlog counts | Are requests retained after processing finishes? |
| Caches | TTLs, invalidation, access permissions | Can data still be used after permissions are revoked? |
| Event logs and DLQs | Retention, compaction, replay policies | Can deleted data resurface during replay? |
| Logs / telemetry | Redaction and rotation policies | Is excessive PII stored for observability? |
| Export files and data lakes | Lifecycles, recipients, copy lists | Who can delete/restrict exported files? |
| Backups / snapshots | Expiration periods and restore procedures | Does restoration reapply deletions? |
| Third parties | Processing terms, cooperation evidence | How long is data retained and who verifies requests? |

**Example SQL checking overdue candidate records (fictional environment):**

~~~sql
-- Query only in authorized environments.
-- 30 days is an illustrative period, not a universal rule.
SELECT appointment_id, closed_at
FROM demo_appointments
WHERE state = 'closed'
  AND retention_hold = FALSE
  AND closed_at < CURRENT_TIMESTAMP - INTERVAL '30 days';
~~~

This identifies **candidates for investigation**, not a deletion command and not proof that all copies disappeared. If policy requires longer retention for valid obligations or legal holds, those conditions and authorities must be governed. Never alter policy merely to match an illustrative query.

### 12.2. Reconciling data rights

For valid data subject access, rectification, or deletion requests, inventory must help locate **origins, consumers, and copies**. Source code must implement or connect to workflows that:

1. Verify request legitimacy and processing scope under applicable rules.
2. Identify linked IDs across databases, events, caches, and vendors.
3. Dispatch processing requests to all accountable services, not just the source DB.
4. Track confirmations, handle errors, and manage copy/backup schedules.
5. Keep minimal completion audit trails without copying the deleted data into tickets.

A function named `deleteUser` does not prove deletion rights are fulfilled; inspect **what the function deletes**, what remains, lawful exceptions, and involved recipients.

## 13. Classifying findings instead of labeling every discrepancy a violation

Record two dimensions: **evidence certainty** and **privacy risk to individuals**. A string in a comment carries low confidence; a canary reaching an unauthorized ad endpoint provides much stronger proof.

| Discrepancy type | Example | Priority action |
| --- | --- | --- |
| **Uninventoried collection** | Form/SDK sends device ID missing from inventory | Verify runtime path; evaluate purpose and removal options |
| **Purpose mismatch** | Booking email fed into profiling | Stop/restrict out-of-purpose use, investigate recipients |
| **Excessive granularity** | Precise GPS when only region is needed | Reduce granularity at the source |
| **Unauthorized / undocumented recipient** | Analytics consumer reads PII-bearing events | Review ACLs, contracts, split topics, or strip fields |
| **Retention mismatch** | Inventory states 30 days but deletion job is missing or broken | Assess backlog, fix schedule, and retest |
| **Access / rights gap** | Deletes primary copy only, ignores downstream copies | Complete workflow and verify outcomes |
| **Stale inventory** | Catalog retains field from a verified retired feature | Update inventory, maintain change history |
| **Insufficient evidence** | Cannot inspect SaaS config or dynamically generated code | Flag as not verified; request documentation or inspection rights |

### Proposed assessment criteria

A single rigid numeric score is unnecessary for every organization. For each finding, state these factors:

- **Sensitivity:** health, financial, children's data, precise location, auth secrets, or harmful data.
- **Scale:** number of subjects/records, receiving systems, duration of existence, spread potential.
- **Accessibility and re-identifiability:** external exposure, linkable IDs, joinability with other sources?
- **Persistence:** is data still actively collected/shared or purely historical?
- **Existing safeguards:** permissions, encryption, retention, kill switches, verifiability.
- **Evidence quality:** invoked code path, deployed schema, runtime test, authorized logs, or mere suspicion.

Never judge severity purely by the count of mismatched fields: a single precise location field sent externally may pose higher risk than many internal non-identifying fields.

## 14. Audit evidence records: traceable without creating new leaks

Data inventory reconciliation can require inspecting sensitive system information. Audit outputs should help owners fix issues **without copying personal data into a new broad-access repository**.

### Finding template

~~~yaml
finding_id: AUD-PRIV-017
title: Analytics event contains phone field outside inventory
scope:
  application: booking_demo
  release: demo-release-1
  environment: isolated_test
inventory_reference: INV-BOOKING-EMAIL-001
evidence:
  code_path: booking/event_producer.py
  runtime_event_id: event-demo-042
  data: synthetic_canary_only
observation:
  expected: analytics does not receive contact_phone
  actual: event contains phone field in simulation
status: confirmed_in_test_scope
privacy_risk: needs_owner_assessment
owner: booking_team
next_actions:
  - review producer mapping
  - update contract tests
  - assess generated copies per procedure
~~~

In real reports, point to **access-controlled evidence paths**, commit hashes, endpoints, and redacted test outputs; never paste real emails, personal documents, or `private_note` contents into tickets.

### Suggested conclusion labels

- **Matched:** inventory aligns with evidence within defined scope.
- **Mismatch confirmed:** clear evidence of divergence; impact assessment and remediation needed.
- **Suspected discrepancy:** indicators exist without sufficient runtime proof yet.
- **Not verified:** could not inspect relevant systems, environments, branches, or vendors.
- **Out of scope:** system components outside this audit's scope; limitations must be stated clearly.

**Matched does not equal compliance with all legal obligations**; it only proves alignment between declarations and inspected processing points. Determining legal basis, notice duties, subject rights, or DPIA needs requires separate assessment by competent parties.

## 15. Embedding inventory reconciliation into change management and CI/CD

Periodic audits quickly go stale if every release can add fields, consumers, SDKs, or partners without updating the catalog. Place a **data change gate** in reviews and builds.

### When a change requires privacy review

| Change type | What to verify |
| --- | --- |
| Adding fields to forms, APIs, DBs, or events | Purpose, necessity, subjects, storage, consumers, notices |
| Adding SDKs / vendors | Auto-collected data, recipients, processing and transfer terms |
| Adding consumers / queues / data marts | Subscription permissions, copied data, retention, purpose controls |
| Telemetry / logging changes | Which payloads enter logs, traces, metrics, crash reports |
| Opening export features | Which users/roles can download, granularity, external copies |
| Retention or backup changes | Rationale, configs, backlog data, deletion verification |
| Introducing AI/ML features | Training/inference data, provider role, linkage or memorization risks |
| Changing user permissions | Who can see data, are caches and exports updated? |

### Automatable control gates

1. **Schema diff:** compare public API/event field lists against approved contracts; new fields require review.
2. **Allowlist tests:** ensure payloads exclude sensitive out-of-purpose fields using synthetic canaries.
3. **Dependency / SaaS review:** when adding SDKs or changing tracking configs, require owner confirmation of recipients.
4. **Retention tests:** test jobs, TTLs, schedules, and exception rules with synthetic clock-controlled data where appropriate.
5. **Code review templates:** every PR altering a data boundary must cite purpose, inventory ID, and recipient impact.
6. **Reconciliation reports:** periodically compare live fields against the managed inventory and backlog any drift.

Never use automated scanners to declare "violations" or auto-update catalogs without human review. Static scans produce false positives and false negatives; sensitive data can hide inside generic fields or external configs. CI gates need **documented exceptions with rationale, approvers, and review expiration dates**.

## 16. Shared accountability and remediation priority

Reconciliation outputs must reflect both **business context** and **technical evidence**:

| Role | Responsibility during audit |
| --- | --- |
| **Data owner / Product owner** | Explain purposes, features, and necessity of each data category |
| **Engineering owner** | Trace code, schemas, runtime, configs, and execute fixes |
| **Data / analytics owner** | Inspect pipelines, granularity, reports, derived data, and consumers |
| **Security** | Verify authorization, access controls, logs, configs, and sharing risks |
| **Privacy / DPO or equivalent** | Assess purpose boundaries, subject rights, risks, DPIAs, and control requirements |
| **Legal / compliance** | Evaluate statutory/contractual duties by jurisdiction and processing role |
| **Vendor / operations owner** | Confirm third-party configs and handling, TTLs, backups, support remediation |
| **Internal audit / QA** | Ensure evidence, scope, appropriate independence, and verified finding closure |

When mismatches arise, distinguish three remediation paths:

1. **Fix processing behavior:** remove fields, reduce frequency, split events, narrow permissions, fix logs, or enforce retention when current processing is unnecessary or unauthorized.
2. **Fix inventory:** update descriptions when code aligns with approved purposes and changes, but documentation lagged.
3. **Address both:** modify architecture and update docs, notices, contracts, rights workflows, or DPIAs accordingly.

Prioritize **blocking or restricting ongoing high-risk data flows**, then investigate existing received copies and retest. A finding closes only with **remediation evidence**, not merely because a spreadsheet row was edited.

## 17. End-to-end audit walkthrough

**Hypothetical scenario:** A customer care app offers a callback request feature. Inventory states: "phone number is collected for callbacks, support staff see only assigned requests, data deleted per policy after completion." Engineering recently added behavioral analytics to the mobile app.

### Step A — Define scope

Audit app v2 and corresponding backend, covering the "request callback" flow, analytics, and reporting store. Synthetic test data includes a phone canary, request ID, fake request note, and synthetic device ID.

### Step B — Trace inventory → code

Locate the phone form, request creation API, database, assignment job, agent API, and deletion mechanism. Check role-based access and retention limits. Outcome: main callback workflow aligns; deletion job cleans the primary table, but cache behavior is unclear.

### Step C — Trace code → inventory

Inspect the new SDK and `callback_requested` event. The producer emits phone, `device_id`, and note text into analytics. Inventory lists no analytics purpose or recipient for this data.

### Step D — Verify at runtime

In an approved test environment, submit a callback request with the phone canary. Observe analytics events: the canary appears in the payload. Check retry queues and SDK logs within authorized scope. This is an **evidenced mismatch in test**, not yet proof that all production data was shared identically.

### Step E — Risk assessment and decisions

User phones and notes are personal data capable of exposing private support topics. Privacy and owners assess purpose, recipients, re-identification risk, duration, and generated copies. Engineering prioritizes fixing the event to send only measurement metrics, isolating support data from analytics, and checking cache permissions.

### Step F — Fix and retest

- Update serializer/event contract to allow only approved analytics data.
- Add unit/contract tests and end-to-end canaries blocking phone/notes/device IDs outside purpose.
- Review previously sent recipient data per procedure; do not assume new code fixes automatically purge old copies.
- Fix and verify cache retention, or document a justified exception if needed.
- Update inventory to match the **approved post-remediation state**, recording owner and verification date.

### Audit conclusion

The audit uncovered **one data distribution path omitted from inventory** and **one area lacking cache retention evidence**. Post-fix, assessors write only "reconciled and verified across inspected flows, versions, and environments"; never claim absolute safety or total compliance without separate evaluations.

## 18. Practical exercises

**Exercise 1 — Build an inventory matrix.** An event-registration product collects email for confirmations, age bracket for content selection, ticket code, and marketing preference. Build a table with at least six columns: purpose, field, source, storage, recipient, retention. Identify which fields require separate scrutiny if used for marketing.

*Hint:* Do not merge confirmation emails and promotional uses into one general permission. The same email field can carry distinct restrictions and retention limits per purpose; applicable conditions must be verified.

**Exercise 2 — Explain a mismatch.** Inventory states analytics counts only daily clicks; code executes `track("button_clicked", {"user_id": account_id, "email": email})`. Draft the finding with certainty level, evidence to collect, purpose/partner questions, and remediation direction.

*Hint:* Code indicates risk without proving live invocation in all cases. Check feature flags, live events, vendor, copies, and processing conditions; consider dropping email and reducing linkability.

**Exercise 3 — Complete inventory but unproven retention.** Catalog states records are deleted after 30 days and the app has a `cleanup` job, yet error queues and backups follow separate rules. Can you mark "Matched"?

*Hint:* Not enough. Must verify job execution, age conditions, DLQs, copies, restores, and allowed exceptions. A function named `cleanup` does not prove data deletion.

**Exercise 4 — Legacy code discrepancy.** Found an export endpoint exposing national ID numbers, unclear whether still invoked or disabled. Determine finding classification and evidence needed without wiping inventory or declaring a breach immediately.

*Hint:* Mark suspected/not verified depending on proof; trace call paths, deploy configs, permissions, authorized logs, and version history. Only conclude processing ceased with adequate scope evidence.

## 19. Checklist for reconciling data inventory with source code

### Scope and preparation

- [ ] Inventory, code, schema, environment, timestamp, and owner versions clearly recorded.
- [ ] Off-repo stores and partners requiring verification identified; out-of-scope does not imply "non-existent."
- [ ] Safe handling of evidence and synthetic test data established; no copying real profiles for checks.

### Data discovery and tracing

- [ ] Inspected bidirectionally: inventory → code and code → inventory.
- [ ] Each purpose lists fields, sources, subjects, granularity, consumers, and specific retention.
- [ ] Reviewed UI/mobile, APIs, ORMs, DB migrations, jobs, events, queues, DLQs, logs, analytics, SDKs, exports, caches, and backups.
- [ ] Field aliases, nested payloads, free-form JSON, linkable IDs, and inferred data examined.
- [ ] Third-party flows and recipient permissions reconciled with docs and technical evidence.
- [ ] Places **prohibited from holding personal data** also have tests or control evidence.

### Behavior, retention, and data rights

- [ ] Contracts/APIs/events tested with allowlists and canary fixtures across errors, retries, and differing permissions.
- [ ] Retention and deletion verified per purpose, policy, jobs, caches, DLQs, exports, and backup/restore flows.
- [ ] Handling of valid data subject requests traced across copies and consumers.
- [ ] Re-identification / small-cohort risks evaluated when using pseudonymized or aggregate figures.

### Conclusions and improvement

- [ ] Every finding records evidence strength, risk level, owner, action, and retest date.
- [ ] Never update inventory to legitimize out-of-purpose processing; evaluate removing code or stopping flows first.
- [ ] Changes to schemas, SDKs, partners, logs, or retention trigger reviews and regression tests.
- [ ] Report clearly states unverified areas, restricted-access evidence sources, and closure criteria.
- [ ] Upon discovering high-risk changes, routed properly to impact assessment and reviews of transparency, sharing, and subject rights.

**Key takeaway:** a **trustworthy data inventory** must reflect **what data systems actually collect, generate, transmit, store, share, and delete**, not merely columns declared at inception. Bidirectional reconciliation with source code, configs, and test evidence exposes **omitted data, out-of-purpose processing, and unmet lifecycles**. An audit's value lies in turning substantiated gaps into verifiable engineering and governance changes, strengthening Privacy by Design and protecting privacy in practice.
