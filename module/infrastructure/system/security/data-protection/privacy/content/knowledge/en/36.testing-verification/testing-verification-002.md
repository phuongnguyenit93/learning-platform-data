# Data minimization testing

An application might publish a policy stating "we only collect necessary data," yet in practice send precise location in every request, log entire forms, pass email addresses to analytics tools, or retain copies after the purpose has ended. **Data minimization testing** aims to uncover gaps between promises, design, and actual system behavior.

This lesson belongs to the **Testing and Verification** chapter in the **SECURITY_DATA_PROTECTION_PRIVACY** module. The focus is turning **Privacy by Design**, purpose specification, collection reduction, transparency notices, sharing controls, data retention and deletion, protection of data subject rights, and privacy impact assessments into **testable acceptance criteria** within the software development lifecycle.

After this lesson, learners will be able to:

- Explain what **purpose-bound minimal data** means, rather than treating a fixed list of fields as minimal in every situation.
- Build a **traceability matrix of purpose → data fields → recipients → retention → tests**.
- Write positive and negative test cases for forms, APIs, databases, events, logs, SDKs, analytics, exports, and retention.
- Use synthetic data and **canaries** to observe whether the system over-collects, over-transmits, over-logs, or over-shares.
- Distinguish test evidence from assumptions: "not found at the inspected points" does not mean "zero risk everywhere."
- Organize regression testing and document findings by privacy impact severity.

## 1. "Minimal" must be defined before testing

**Data minimization** is the principle of processing only data that is **adequate, relevant, and limited to what is necessary** for the defined purpose. This does not apply solely at form entry; it continues to matter when data is used, forwarded, aggregated, stored, backed up, or deleted.

For example, a consultation booking system may need a contact channel and an appointment time. But if a user chooses email confirmation, forcing them to also provide a phone number, home address, GPS location, and date of birth just to finish booking should be challenged.

**Key point:** minimal data does not mean "as few bytes as possible," but **enough to validly perform the legitimate function, and no more than necessary**. A workflow with specific safety or compliance obligations may genuinely need additional details. Test requirements must document that reason, purpose, and scope rather than assuming all sensitive fields are prohibited in every circumstance.

### Distinguishing three questions

| Question | Meaning | Corresponding test |
| --- | --- | --- |
| **Is processing permitted?** | Are the purpose, legal basis, notice, and applicable conditions appropriate? | Check business requirements, privacy workflow, choice configuration, and trigger points |
| **Is this data truly needed?** | Can the function achieve its purpose with fewer fields or lower granularity? | Try omitting fields, using substitute data, or verifying behavior when fields are absent |
| **Is more processed than designed?** | Does the system send, store, share, or retain data outside the contract? | Inspect requests/responses, storage, telemetry, messages, exported files, and retention |

A valid processing basis or an affirmative consent choice does not automatically prove collection is minimal. Nor should the label "anonymous" be applied to data that merely drops full names while remaining linkable to an individual via a stable ID.

## 2. Seven dimensions of minimization to test

Checking only the number of columns in a table is too narrow. A system collecting the exact right field names but with excessive precision, frequency, or duration still over-processes data.

| Dimension | Question | Example test |
| --- | --- | --- |
| **Field types** | Are fields collected that do not serve the function? | Create an appointment without entering date of birth or address when unnecessary |
| **Granularity** | Is an exact value needed, or only a bucket/category? | Send administrative region instead of GPS coordinates when sufficient to select a facility |
| **Frequency** | Is it collected more often than needed? | Do not send periodic location updates when the user only needs to find a facility once |
| **Subject/record scope** | Are all users loaded instead of the role-relevant subset? | Staff fetch only assigned appointments, not the entire customer table |
| **Recipients** | Do services, roles, or vendors receive unneeded data? | Analytics does not receive phone numbers, private notes, or tokens |
| **Retention duration** | Does data persist past the defined purpose and period? | Intermediate files/queues/caches are processed and expired on schedule |
| **Secondary purposes & inference** | Is data reused for profiling, ads, or sensitive conclusions? | Do not automatically feed support contact history into a profiling system |

These dimensions must be evaluated together. For instance, sending **rounded** location **every second for months** can still reveal movement history; replacing email with a stable ID and forwarding the entire history to multiple partners still creates linkability risk.

## 3. Turning principles into a testable contract

You cannot test a vague requirement like "the app collects as little data as possible." Create a **data contract** specifying which fields are used in which function, under what state, and for which recipient.

### 3.1. Sample traceability matrix

Suppose a consultation booking app lets users confirm via **email or SMS**:

| ID | Purpose | Minimal fields | Condition | Allowed recipient | Retention to define |
| --- | --- | --- | --- | --- | --- |
| P-01 | Create appointment | service_code, slot_id | User confirms booking | Booking service | Per appointment lifecycle and related obligations |
| P-02 | Send email confirmation | contact_email | Only when email selected | Approved email notification service | Per delivery window and delivery handling needs |
| P-03 | Send SMS confirmation | contact_phone | Only when SMS selected | Approved SMS service | Per delivery window and delivery handling needs |
| P-04 | Count bookings | appointment_count by day and service type | Operational reporting | Authorized analytics store | Per reporting policy |
| P-05 | Diagnose API errors | request_id, error type, timestamp | On technical failure | Role-restricted monitoring system | Per incident handling retention |

In this example, **full date of birth, ID document numbers, continuous GPS location, and the entire contact list** are outside the basic booking contract. If the product proposes adding these fields, a new purpose and re-assessment must be justified rather than slipping them into the request.

### 3.2. Writing verifiable acceptance criteria

Example:

> **Given** the user chooses email confirmation and does not enter a phone number.  
> **When** the user completes the booking.  
> **Then** the request contains only mandatory booking fields and email; the server neither requires nor stores phone; email is not sent to the SMS or analytics system.

And a negative test case:

> **Given** the client sends extra fields date_of_birth and precise_location outside the contract.  
> **When** the server processes the request.  
> **Then** the server rejects or ignores them per defined policy, without storing or propagating excess fields; the returned error does not echo sensitive values.

Every API need not return the same error code. **Expected outcomes must align with the contract**: rejecting out-of-list fields is usually easier to verify, whereas if ignoring extra fields is allowed, you must confirm the server does not silently store or log them.

## 4. Mapping data paths to identify observation points

Data can be over-collected before it ever reaches the primary database. When designing tests, mark every point data traverses:

~~~mermaid
flowchart LR
    A[Form / device] --> B[API request]
    B --> C[Schema and purpose check]
    C --> D[(Business data)]
    C --> E[Event / queue]
    C --> F[Log / tracing]
    D --> G[Export / report]
    E --> H[Consumer / partner]
    D --> I[Backup / cache]
    G --> J[Analytics]
    H --> K[Recipient data store]
~~~

**Every arrow is a potential test point.** A field dropped from the business database yet present in the request body and gateway logs has already triggered data processing. An API returning a masked value in the UI while including the full phone number in JSON still exposes the data to the browser.

Record four details for each point:

1. **What inputs** can reach this point?
2. **Which fields only** are permitted across that boundary?
3. **Who** is authorized to receive/read them and for what purpose?
4. **How long** are they retained and by what mechanism are they deleted/revoked?

Do not stop at in-house code: plugins, analytics SDKs, crash reporters, error-logging libraries, tag managers, and external services can introduce extra data flows.

## 5. Preparing safe test data

Looking for leaks **must not create a real leak**. Use completely synthetic accounts, profiles, and identifiers in authorized environments; avoid copying real customer profiles onto developer machines or into test logging tools.

### 5.1. Illustrative fixture set

~~~json
{
  "test_case_id": "MIN-BOOKING-042",
  "service_code": "CONSULT-01",
  "slot_id": "SLOT-DEMO-01",
  "contact_channel": "email",
  "contact_email": "minimization-canary-042@example.invalid",
  "extra_fields_not_needed": {
    "contact_phone": "000-555-0142",
    "date_of_birth": "DOB_CANARY_NOT_REQUIRED",
    "precise_location": "GPS_CANARY_NOT_REQUIRED",
    "private_note": "PRIVATE_NOTE_CANARY_042"
  }
}
~~~

In the example, the email uses the `.invalid` domain and canary strings belong to no real person. When generating test fields shaped like ID documents or phone numbers, avoid values that could collide with real information.

### 5.2. Role of canaries

A **canary** is an easily recognizable test string used to detect data "that should not be here" in requests, events, exports, logs, traces, or shared data. Create distinct canaries per source so propagation paths can be traced.

For example: a fake sensitive note field holds `PRIVATE_NOTE_CANARY_042`. If an analytics event or error message contains that string, that is empirical proof of an unintended data flow.

However, **not finding a canary string** does not prove safety: data may be transformed, encoded, truncated, stored in binary formats, or appear only in an unexecuted branch. Combine field contract checks, code review, output inspection, and vendor configuration checks.

### 5.3. Test execution rules

- Use **synthetic accounts and data**; do not trigger unnecessary collection on real users.
- Test only on systems/devices the test team is authorized to manage; do not attempt to access others' data.
- Do not disable production protections to "see payloads clearly"; use authorized telemetry and suitable test environments.
- Defect tickets should describe **field category, propagation path, role, and evidence ID** rather than pasting raw PII.
- After testing, clean up fixtures and temporary copies per process; do not let reporting systems hold test markers indefinitely.

## 6. Testing at the form and client application layer

The goal here is detecting **unnecessary collection prompts** and **covertly transmitted data**.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| UI-01 | User leaves an optional field blank | Functions not depending on that field still complete |
| UI-02 | User selects email as contact channel | Phone number is not required and phone is omitted from payload |
| UI-03 | User denies location/camera permission | Unrelated features still work; that source is not collected covertly |
| UI-04 | User cancels mid-flow | Draft input is retained/cleared per predefined purpose and duration |
| UI-05 | Page displays masked information | API response and browser data do not carry full values if the role is unauthorized |
| UI-06 | SDK runs on initial page load | Sends only fields and events matching active purpose/choice mechanisms |
| UI-07 | App backgrounds, goes offline, then reconnects | Does not sync extra data or flush queued events beyond purpose |

UI tests should inspect **network requests, local storage, IndexedDB, cookies, caches, app logs, and temporary files** within appropriate scope. A field absent from the visible form can still be computed from the device or libraries and transmitted.

### Checking for "designs forcing excessive user input"

Walk through the business flow using only the defined minimal data. If the system forces the user to supply a date of birth or address not required by the contract, the test must fail even if the API stores data securely. **Strong security does not make excess collection necessary.**

## 7. Testing APIs and server logic: blocking extra fields at the boundary

The server must enforce allowed fields by **function, user, access permissions, and purpose**, rather than trusting the UI to hide unneeded inputs.

Required cases:

- **Over-posting/mass assignment:** client sends disallowed fields such as `is_admin`, `personal_id`, `health_note`, `marketing_profile`.
- **Nested fields and arrays:** PII hidden inside `metadata`, `attachments`, `custom_fields`, or child lists.
- **Allowed field, wrong-purpose value:** email stuffed into `slot_id` or `correlation_id`.
- **Legacy endpoints or variants:** API v1, CSV imports, batch updates, search, pagination, and GraphQL queries if present.
- **Authentication/authorization errors:** errors do not echo the raw request body or another subject's personal data.
- **Role differences:** support staff, analysts, and partners do not receive fields meant only for the account owner.
- **Header-derived collection:** Authorization tokens, IP, user-agent, and device data may be misused outside valid operational purposes.

### 7.1. Python example: contact-channel allowlist

The snippet below merely teaches the mindset of **building payloads from an allowlist**. In a real product, add format validation, length checks, authentication, rate limiting, authorization, abuse checks, and business validation.

~~~python
ALLOWED_CHANNELS = {"email", "sms"}


def build_booking_payload(form: dict) -> dict:
    """Build a purpose-scoped payload; do not copy the entire form."""
    channel = form["contact_channel"]
    if channel not in ALLOWED_CHANNELS:
        raise ValueError("Unsupported contact channel")

    result = {
        "service_code": form["service_code"],
        "slot_id": form["slot_id"],
        "contact_channel": channel,
    }

    if channel == "email":
        result["contact_email"] = form["contact_email"]
    else:
        result["contact_phone"] = form["contact_phone"]
    return result


def test_email_booking_excludes_unneeded_fields():
    form = {
        "service_code": "CONSULT-01",
        "slot_id": "SLOT-DEMO-01",
        "contact_channel": "email",
        "contact_email": "minimization-canary-042@example.invalid",
        "contact_phone": "000-555-0142",
        "date_of_birth": "DOB_CANARY_NOT_REQUIRED",
        "precise_location": "GPS_CANARY_NOT_REQUIRED",
        "private_note": "PRIVATE_NOTE_CANARY_042",
    }
    payload = build_booking_payload(form)

    assert set(payload) == {
        "service_code", "slot_id", "contact_channel", "contact_email"
    }
    assert "contact_phone" not in payload
    assert "date_of_birth" not in payload
    assert "precise_location" not in payload
    assert "private_note" not in payload


def test_sms_booking_does_not_send_email():
    form = {
        "service_code": "CONSULT-01",
        "slot_id": "SLOT-DEMO-02",
        "contact_channel": "sms",
        "contact_phone": "000-555-0142",
        "contact_email": "unused@example.invalid",
    }
    payload = build_booking_payload(form)

    assert set(payload) == {
        "service_code", "slot_id", "contact_channel", "contact_phone"
    }
    assert "contact_email" not in payload
~~~

**Important limitation:** this snippet proves only that the payload builder does not copy extra fields. If the client still transmits the full form before the function runs, or the server logs the raw request before filtering, collection has already occurred. Test from **network ingress through storage and sharing**.

### 7.2. Server-side integration test example

Suppose the API contract specifies rejecting out-of-list fields with HTTP 422. Using project-provided `api_client` and `test_db` fixtures:

~~~python
def test_server_rejects_extra_personal_fields(api_client, test_db):
    payload = {
        "service_code": "CONSULT-01",
        "slot_id": "SLOT-DEMO-01",
        "contact_channel": "email",
        "contact_email": "minimization-canary-042@example.invalid",
        "date_of_birth": "DOB_CANARY_NOT_REQUIRED",
        "private_note": "PRIVATE_NOTE_CANARY_042",
    }

    response = api_client.post("/appointments", json=payload)

    assert response.status_code == 422
    assert "PRIVATE_NOTE_CANARY_042" not in response.text
    assert not test_db.find_appointment_by_email(
        "minimization-canary-042@example.invalid"
    )
~~~

This is an **illustrative test pattern**, not immediately runnable code: fixtures, URLs, database helpers, and error policies must be implemented in the actual system. Also verify gateway logs, queues, telemetry, and any data stored while the server handles errors. Returning 422 from the API does not prove earlier layers wrote no data.

## 8. Storage testing: records, copies, and derived data

Even when APIs return only appropriate fields, excess data can reach other stores via imports, background jobs, or analytics pipelines.

### Points to reconcile

| Storage location | Out-of-purpose processing pattern | Verification check |
| --- | --- | --- |
| Business database | Storing both phone and email even though user chose one channel | Reconcile created records against state-specific contract |
| Staging/outbox tables | Storing raw request bodies for reprocessing | Inspect schema, sample records, and retention |
| Cache | Retaining full profiles or data after permission revocation | Inspect keys, TTL, invalidation, and readers |
| Event/message queue | Fanning out personal data to consumers that do not need it | Inspect payloads, headers, topic ACLs, and DLQs |
| Data warehouse | Dumping whole user tables into every dataset | Inspect target tables, granularity, permissions, and sync frequency |
| Logs/tracing | Recording raw requests, tokens, URLs containing private data | Send canaries in tests and trace in authorized sinks |
| Backups/snapshots | Keeping copies longer than defined purpose | Check policy, restore behavior, and expiration schedules |
| Exports/reports | Containing hidden columns, extra sheets, metadata, or linking IDs | Open actual generated files in tests and review all emitted data |

**Storage minimization** is more than dropping a column from the main table. You must inventory every place data can appear, including technical copies and derived data.

### Verifying absence at target stores

If the design specifies not storing `date_of_birth` in the booking table, tests must verify both the schema and created records. A field hidden from API responses may still be persisted by the server. For large data stores, use **synthetic data and test-scoped queries**; avoid scanning or exporting full production tables to inspect a sample.

## 9. Testing analytics, SDKs, AI, and third parties

Analytics is often where "needed for the feature" diverges from "useful to the business." An analytics tool may capture IP, device ID, account identity, URLs, event names, and automatic properties that the product team did not declare in design.

### 9.1. Ask which data actually serves the metric

| Goal | Excessive collection approach | Lower-data approach |
| --- | --- | --- |
| Count bookings by service type | Send email, phone, address, and notes per booking | Daily counts per service at an appropriate group level |
| Measure app errors | Send raw request body and credentials in crash reports | Error code, PII-free request ID, app version, timestamp |
| Evaluate user journeys | Session replay recording screen, forms, and cursor per user | Minimal events or purpose-scoped aggregate metrics |
| Optimize advertising | Share booking user lists with ad platforms | Consider not sharing personal data; process only under permitted purpose and conditions |
| Model training | Send support records with private info to external AI services | Reduce fields, use synthetic/evaluated transformed data, govern purpose and vendor |

When using aggregate data, assess **small groups**, overlapping slices, inference, and linkability with other sources. A nameless report can still reveal an individual's result if only one person falls into a group.

### 9.2. Testing actual SDK behavior

1. Start the app from a clean state with a test account.
2. Observe requests to vendor domains and endpoints within authorized scope.
3. Compare payloads against the approved catalog of purposes, fields, and trigger conditions.
4. Test consent/denial states or relevant choices where required; confirm no out-of-purpose events are sent when declined.
5. Check error states, retries, and offline event queues for delayed transmissions.
6. Review **server-side tracking**: seeing no browser pixel does not mean the server is not sending events to partners.

Having an SDK installed or a vendor claiming to be "privacy-friendly" is not proof that the actual deployment collects minimally. Verify by version and deployment environment.

## 10. Testing retention and deletion: minimization over time

Data that was once necessary can become **no longer necessary** once the task completes. Testing must prove storage limits exist beyond documentation.

### 10.1. Classifying lifecycle timestamps

- **Data creation:** when booking, submitting a form, or emitting an event.
- **Purpose completion:** when confirmation is sent, booking is canceled, or the task ends.
- **Start of subsequent retention period:** if a permitted obligation requires retention, state the basis and scope.
- **Eligible for deletion/transformation:** once the purpose ends and no basis for retention remains.
- **Completion across copies:** data in caches, queues, logs, exports, and backups handled per published policy and technical capabilities.

Do not state a universal duration like "30 days for all data." Each system must establish durations based on specific purposes and obligations; values in examples only illustrate testing methods.

### 10.2. Example SQL check for overdue records

Suppose a test environment has an illustrative policy **deleting temporary requests 7 days after `completed` status is recorded**, excluding valid retention holds. Query deletion candidates:

~~~sql
-- SYNTHETIC DATA IN TEST ENVIRONMENT.
-- This query finds inspection candidates; it does not delete data itself.
SELECT request_id, completed_at
FROM temporary_appointment_requests
WHERE state = 'completed'
  AND retention_hold = FALSE
  AND completed_at < CURRENT_TIMESTAMP - INTERVAL '7 days';
~~~

If policy states the job has run and all eligible records must be removed, any remaining rows must be investigated. However, **zero returned rows** does not prove every copy is gone: data may linger in caches, DLQs, snapshots, logs, exports, or elsewhere. Table/column names and the 7-day policy here are fictional.

### 10.3. Testing time boundaries and exceptions

- Just before expiration, necessary data remains retained if policy allows.
- After expiration and job execution, eligible records no longer remain in active stores.
- Data under **legal hold/retention obligation** is scoped properly; do not use a "hold" flag to keep data indefinitely without an owner.
- When caches/backups are restored, deletion rules and current permission states must apply appropriately to avoid "resurrecting" unpermitted data.
- For valid data subject deletion requests, track recipients and downstream states, not merely deleting one source row.

**Note:** immutable backups may have separate lifecycles; obligations and solutions depend on regulations and architecture. Do not claim instant deletion across all copies unless verified in practice.

## 11. Negative testing and edge-case techniques

Excess collection bugs often appear in rarely executed branches or during system changes.

| Edge case | Risk | Test |
| --- | --- | --- |
| User switches contact channel from SMS to email | Phone remains in payload or record unnecessarily | Toggle repeatedly; inspect final request, storage, and send channel |
| User abandons form mid-way | Cache retains draft inputs long-term or syncs to analytics | Close page, drop network, log out; inspect temporary data |
| New field added to model | Serializer automatically propagates field to API/events | Allowlist contract tests rejecting out-of-schema fields |
| API auth or validation failure | Logs echo raw request containing PII | Send canaries; inspect response and logs in test |
| Retries/background jobs | Messages duplicated, multiple copies stored, or unneeded fields kept | Trigger controlled retries; verify idempotency and retention |
| Staff role change | Old permissions still allow fetching too many records | Revoke/change roles; verify cache, API, and exports |
| Search feature | Result list returns excessive details | Check pagination, scope, and fields by role |
| Third-party embed or SDK update | Defaults add new telemetry fields | Check release diffs and actual requests |
| User withdraws choice | Analytics stream keeps sending buffered events | Test stopping and reloading app; reconcile requests |
| Small-group data | Individual outcomes inferred from aggregate reports | Test slices, successive queries, and auxiliary data |

### "Not visible in the UI" is not evidence

A field may be hidden via CSS or omitted from HTML while still present in the API JSON. Likewise, encryption in transit does not prove transmitted content is minimal; it protects only the transport layer. Tests must distinguish **protecting against eavesdropping** from **not processing excess data in the first place**.

## 12. Organizing automation and pre-release gates

An effective test suite spans multiple layers:

| Test layer | What to automate | Limitations |
| --- | --- | --- |
| **Unit tests** | Allowlist functions, conditional logic, granularity calculations, redaction | Do not prove requests/SDKs outside the function avoid extra collection |
| **Contract/schema tests** | Allowed fields per API/event/consumer and role | Do not detect PII stuffed into valid fields |
| **Integration tests** | Data flow from request to database, queue, logs, exports | Requires configuring all services, fake providers, and error paths |
| **End-to-end tests** | User state, device permissions, network requests, SDKs | Platform/version dependent; can be slow |
| **Data pipeline tests** | Fields, granularity, joins, consumers, retention, and copies | Need behavioral checks beyond schema |
| **Recurring operational checks** | Canary detection in authorized telemetry, SDK inventory, deletion jobs, access rights | Do not replace investigation or review of new requirements |

### When should a release be blocked?

Define clear blocking criteria, for example:

- Current flow forces collection of a sensitive field **without an approved purpose/basis**.
- API sends full profiles or unneeded fields to consumers, SDKs, or partners outside contract.
- Sensitive canaries detected in logs/tracing where the recipient is unauthorized to process them.
- Schema changes expand data without reviewing recipients, permissions, and retention.
- Retention/deletion jobs fail defined requirements without compensating controls.

Prioritization should weigh **sensitivity, subject scope, recipients, identifiability, exposure duration, and potential harm**; do not decide solely by counting excess fields.

## 13. Reporting findings without creating new risk

Minimization bug tickets must help engineering **reproduce and fix the root cause** without themselves becoming PII repositories.

| Ticket field | Synthetic example |
| --- | --- |
| Finding ID | MIN-API-017 |
| Purpose | Create appointment, confirm via email |
| Out-of-contract output | `contact_phone` and `date_of_birth` in analytics event |
| Observation point | Test event sink, version 1.4.0 |
| Reproduction steps | Switch contact channel from SMS to email then confirm |
| Expected result | Send only service type, slot, and appropriate analytics metrics |
| Actual result | Analytics consumer received canary values for the two unneeded fields |
| Impact severity | Assess against real data/subjects/recipients before prioritizing |
| Evidence | Test event ID and path to access-restricted evidence store |
| Fix and verification | Fix serializer, contract tests, and re-check request/event/log |

Do not attach full requests/responses containing real data to tickets. If examples are needed, use **synthetic data** and point to access-restricted evidence. Review ticket viewer permissions and bug report retention too.

### How to phrase conclusions

- **Substantiated:** "In test run T-042, the analytics event contained the out-of-contract `private_note` field."
- **Unsubstantiated:** "The entire system leaked all profiles."
- **Clearly scoped:** "No canaries detected in inspected APIs, events, and logs; backups and providers outside the test environment were not covered."

Every test has **coverage scope**, false-positive rates, and blind spots. A PASS result is evidence within a defined scope, not a certificate of absolute privacy compliance.

## 14. Capstone exercise: testing a booking flow

**Context:** An online booking app supports two confirmation channels. The user chooses email, yet the UI still loads a location SDK and the request sends both phone and `date_of_birth`; the server saves the raw request to a staging table; analytics receives email and location; staging records are kept indefinitely.

### Exercise tasks

1. Identify **minimization dimensions** being violated or needing investigation.
2. Build a matrix of observation points: browser, request, server, staging, analytics, logs, and backups.
3. Propose at least **six test cases** with Given/When/Then, including one missing unneeded info, one sending extra fields, and one testing retention.
4. Propose API contract and flow changes so only email is used when the user selects email.
5. Specify evidence to collect and how to avoid copying real data into tickets.

### Suggested solution

| Finding | Proposed test case | Where to fix? |
| --- | --- | --- |
| UI still fetches location | Deny location permission; email booking succeeds without sending location | Device/SDK permissions and frontend logic |
| Sends phone on email channel | Submit email booking; observe payload omits phone | Channel-based payload builder |
| Sends unneeded date of birth | Submit payload with `date_of_birth`; API rejects/ignores per contract | Schema validation and controller |
| Staging keeps raw request | Book with canary fixture; verify staging table omits out-of-contract fields | Background tasks, outbox/staging serializer |
| Analytics gets email/location | Run email flow; inspect analytics event contains only proper metrics | Tracking plan, SDK, or server-side events |
| No retention | Create synthetic expired-eligible records; run test job and verify active rows deleted | Retention policy, scheduler, and restore tests |
| Server errors log raw request | Trigger controlled validation error; verify logs/traces do not echo canaries | Logging and error handler |

**Note:** Do not "fix" this merely by removing fields from the final report screen, because requests, staging, logs, and consumers may already have received copies. Prioritize removing data at the **earliest collection and propagation points** fitting the architecture.

## 15. Pre-acceptance checklist for a data flow

- [ ] Each field, event, and data source has a **specific purpose**, recipients, and an owner.
- [ ] Evidence explains why the purpose cannot be achieved with fewer fields or lower granularity.
- [ ] Forms do not force unnecessary data entry; camera/location/contacts permissions are requested only for their specific functions.
- [ ] Different user states do not implicitly trigger additional data collection.
- [ ] API requests and role-based responses contain no out-of-contract fields; server prevents over-posting/mass assignment.
- [ ] Events, queues, DLQs, caches, outboxes, and analytics stores are verified against consumer purposes.
- [ ] Logs, tracing, crash reports, and telemetry contain no secrets or PII beyond necessary scope.
- [ ] SDKs, AI, and third parties are tested for actual behavior, including server-side flows.
- [ ] Analytics and aggregate data are assessed for granularity, small groups, and inference/re-identification risk.
- [ ] Retention periods, deletion/transformation workflows, and copy/backup/restore handling exist per policy.
- [ ] Choice withdrawal or valid data rights execution is tested across involved systems.
- [ ] Test suites use synthetic fixtures/canaries; bug reports and evidence create no new exposure points.
- [ ] Model/schema, SDK, purpose, or partner changes trigger regression testing and privacy review.
- [ ] Critical out-of-contract violations are resolved before release; exceptions have approvers and risk mitigations.
- [ ] Test conclusions clearly state scope, uncovered areas, and follow-up owners.

**Takeaway:** A system truly achieves **data minimization** only when it can prove **the right data, right granularity, right subjects, right recipients, and right duration** for each purpose. Good testing follows data across the entire processing chain, including places users cannot see. The goal is not merely spotting excess data, but feeding test results back into Privacy by Design to eliminate unnecessary collection and propagation from the start.
