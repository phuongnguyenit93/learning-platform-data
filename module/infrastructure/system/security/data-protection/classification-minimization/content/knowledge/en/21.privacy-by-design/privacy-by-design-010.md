# Privacy regression testing: testing to prevent recurrence of privacy defects

## Learning objectives

After this lesson, learners will be able to:

1. Explain **privacy regression testing** and its role in **privacy by design**, distinguishing it from functional testing, general security testing, and privacy impact assessments.
2. Convert decisions on **purpose, necessity, classification, labels, masking, access control, sharing, retention, and deletion** into **verifiable invariants**.
3. Design tests across **unit, service, contract, integration, end-to-end, infrastructure, data, and runtime** layers.
4. Write negative tests for **excess fields, wrong records or tenants, unapproved purposes, raw exports, sensitive logs, expired data, and restore/replay paths**.
5. Use **synthetic fixtures, controlled markers, fake clocks, test principals, and policy snapshots** instead of putting real production info into suites.
6. Establish **privacy quality gates in CI/CD**, handle false positives, and preserve traceable evidence.
7. Recognize limits: passing tests does not prove legal compliance, zero leaks everywhere, or that every copy has been handled.

> **Core message:** A privacy control can work in one release and silently break in the next when someone adds a field, swaps a DTO, installs an SDK, tweaks permissions, builds a new pipeline, or restores a backup. **Privacy regression tests** catch changes that erode established boundaries—both before and after release.

This lesson sits in the **Privacy by design** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module spans sensitivity classification and labeling, purpose specification, sharing scopes, masking, collection minimization, retention, deletion, and protecting logs, copies, and test data across the lifecycle.

## 1. What is privacy regression testing?

**Privacy regression testing** verifies after changes that a system still upholds its **approved privacy constraints**. Rather than confirming only that a feature works, it checks **which data must never be collected, read, processed, disclosed, stored, or resurrected**.

### 1.1. Example

A Reporting API initially returns:

~~~json
{
  "report_week": "DEMO_WEEK",
  "order_count": 120
}
~~~

A refactor switches the response from a DTO to an entity, accidentally adding:

~~~json
{
  "report_week": "DEMO_WEEK",
  "order_count": 120,
  "customer_email": "demo@example.invalid",
  "shipping_address": "FAKE_PRIVACY_MARKER_ADDRESS_A"
}
~~~

A test checking only HTTP 200 and `order_count=120` still PASSES. Privacy regression testing must verify that **out-of-contract fields are absent**, including on error paths and exported files.

~~~text
GIVEN actor=reporting_service
AND purpose=OPERATIONS_REPORT
WHEN report is requested
THEN the response contains only approved aggregate fields
AND customer_email and shipping_address are absent
~~~

### 1.2. Changes likely to introduce regressions

- Changing APIs, DTOs, serializers, mappers, or frameworks.
- Adding columns, JSON properties, events, or consumers.
- Adding/editing data categories, labels, purposes, or recipients.
- Upgrading analytics, session replay, telemetry, or APM SDKs.
- Modifying RBAC/ABAC, scopes, roles, tenants, or assignments.
- Changing retention, cleanup, legal hold, or backup/restore logic.
- Adding ETLs, BI pipelines, CSV exports, caches, or notebooks.
- Modifying prompt builders, RAG retrieval, AI tools, or external processors.
- Altering logging/observability, environment configs, or dependencies.

### 1.3. Distinguishing from related practices

| Activity | Core question | Limitation |
|---|---|---|
| **Functional testing** | Is business behavior right? | Easily ignores extra leaked fields |
| **Security testing** | Can wrong actors bypass permissions? | Does not always test necessity or retention |
| **Privacy regression** | Do data boundaries hold after changes? | Depends on policy, scope, and test oracles |
| **Privacy impact assessment** | What risks does processing pose? | Not proof that code enforces controls |
| **Policy review** | Do rules fit purpose, obligations, context? | Does not verify runtime execution |
| **Penetration/red-team testing** | Are there abuse techniques or bypasses? | Complements pre-planned automated checks |
| **Data quality testing** | Is data accurate and complete? | Sometimes “more complete” means privacy overcollection |

**Privacy regression testing does not replace content QA of technical documentation** or review by legal specialists and data owners.

## 2. Privacy by design: from principles to invariants

**Privacy by design** embeds data protection decisions across requirements, architecture, implementation, tests, and operations. A vague requirement like “protect customer info” cannot produce an exact test without clear scope.

### 2.1. Testable invariants

A **privacy invariant** is a property that must always hold within a defined context:

~~~text
For every export e:
    exportedFields(e) are a subset of
        approvedFields(e.purpose, e.recipient)
    exportedRecords(e) are a subset of
        authorizedRecords(e.actor, e.scope)
~~~

Concrete examples:

- Partners see **only assigned orders**.
- BI receives **region, week, count**—never raw emails.
- Pickup checkout **never requires a home address**.
- Logs **never contain sensitive request bodies**.
- Expired tokens **stop working immediately** even before TTL cleanup runs.
- Restored backups **never resurrect** records with verified deletion decisions.

### 2.2. What is a test oracle?

A **test oracle** is the authoritative source defining expected results: **purpose–field matrices, approved contracts, field labels, access policies, retention schedules, or owner decisions**.

If the underlying policy is wrong, tests can PASS while real privacy fails. Separate:

1. **Policy decision review:** Is processing this field necessary and permitted?
2. **Enforcement testing:** Does the system execute the approved decision faithfully?

### 2.3. Do not turn assumptions into statutory rules

Never hardcode a test asserting “all addresses must delete after N days” without an approved retention schedule and basis. Nor should one assume a consent form permits collecting any field. Real duties depend on purpose, data categories, and applicable frameworks.

## 3. Catalog of privacy invariants

| Illustrative ID | Invariant | Regression to catch |
|---|---|---|
| P-COL-01 | Collect only fields needed for purpose and conditions | Pickup prompts for home address |
| P-COL-02 | Out-of-contract fields never persisted/forwarded | Mass assignment |
| P-LAB-01 | New fields need label/necessity review before exposure | New entity field defaults to PUBLIC |
| P-PUR-01 | New purposes require separate evaluation | Delivery data routed to advertising |
| P-ACC-01 | Actors read only owned/assigned records | BOLA/IDOR |
| P-ACC-02 | Only permitted operations and fields | `READ_ALL` instead of `READ_SUMMARY` |
| P-ACC-03 | Temporary access is time-bound and revoked | Partner reads address post-delivery |
| P-MSK-01 | Sensitive fields omitted/masked per role | API returns raw instead of masked |
| P-LOG-01 | No unneeded raw fields in logs/APM | Debug filter logs body |
| P-SHR-01 | Exports match field, scope, and recipient | Events/BI add PII |
| P-SHR-02 | Aggregates undergo disclosure review | Releasing single-person cell |
| P-RET-01 | Block use immediately at expiration | Expired token still accepted |
| P-DEL-01 | Deletion covers known copies | Caches retain raw data |
| P-RES-01 | Restore/replay never reverses deletions | Snapshot resurrects record |
| P-TEST-01 | Fixtures synthetic or reviewed exceptions | CI loads production snapshot |
| P-AI-01 | AI receives only authorized context/tools | RAG leaks cross-tenant docs |
| P-OPS-01 | Policy/version matches runtime enforcement | Prod config drifts from tests |

These IDs are organizational examples. What matters more than IDs are **owners, sources of truth, scope, expected outcomes, and evidence**.

### 3.1. “Must not emit” requires specifying where you observe

Checking HTTP responses alone misses brokers, error handlers, access logs, or BI. For each invariant, define:

- Synthetic input triggering the event.
- Actor, purpose, and record scope.
- Exact outputs/sinks observed.
- How unexpected fields are detected.
- Failure criteria.
- Out-of-scope sinks requiring complementary checks.

**Not observed** does not prove **non-existent across every system**.

## 4. Deriving tests from inventory and policies

Sustainable test suites start from the **data map** and authoritative decisions.

### 4.1. Sources to link

- Inventory assets, fields, formats, owners, and environments.
- Category/sensitivity taxonomy and label review states.
- Purpose registry, necessity checks, and recipient mappings.
- API, event, and BI contracts.
- IAM, service accounts, row/field policies, and tenant scopes.
- Retention schedules, holds, triggers, and end-of-life actions.
- Lineage across caches, logs, backups, tests, vendors, and AI.
- Threat models, privacy impact assessments, and incident findings.
- Modified files/configs in the current change request.

### 4.2. Example data flow

~~~mermaid
flowchart LR
    U["Checkout"] --> API["Order API"]
    API --> DB[("Orders DB")]
    DB --> F["Fulfillment"]
    F --> P["Assigned Partner"]
    DB --> E["Event"]
    E --> BI["Analytics"]
    API --> L["Log / APM"]
    DB --> BK[("Backup")]
    DB --> T["Test / Staging"]
    DB --> AI["Support AI context"]
~~~

One test might check `API` responses while the same field still leaks via `E`, `L`, `T`, and `AI`. Attach **test obligations** everywhere data crosses a boundary.

### 4.3. Traceability matrix

| Approved policy | Enforcement point | Test |
|---|---|---|
| `shipping_address` needed only for `HOME_DELIVERY` | Form, DTO, service | Pickup/digital neither prompts nor stores it |
| Only assigned partner reads address | API + assignment | Partner B gets DENY |
| BI receives aggregates only | SQL, events, report API | Raw contacts absent |
| Logs hold no bodies | Middleware, APM | Controlled marker absent |
| New fields require review | Schema/contract gate | Unreviewed field fails CI |
| Expired tokens blocked | Auth + store | Fake-clock boundary check |
| Deletion covers known copies | Lifecycle adapters | Cache/warehouse cleanup |
| Restores reconcile deletions | Restore workflow | Old snapshot test |

### 4.4. Do not derive test oracles from the implementation under test

If a test invokes the production policy function to compute expected output and compares it against itself, both share the same bug. Build **independent test cases from approved requirement matrices**, paired with integration checks.

## 5. Testing layers

~~~mermaid
flowchart TD
    A["Approved privacy requirements"] --> B["Invariants + policy versions"]
    B --> C["Unit / property tests"]
    B --> D["Service + contract tests"]
    B --> E["DB / broker / logs integration"]
    B --> F["End-to-end actor and recipient"]
    B --> G["Deletion + restore + replay"]
    C --> H["CI risk gates"]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I["Runtime monitoring and re-review"]
~~~

### 5.1. Unit tests

Verify necessity logic, masking, field allowlists, policy evaluation, expiry math, state machines, and coarsening. Fast and deterministic, yet **cannot prove external sinks don’t store raw payloads**.

### 5.2. Component/service tests

Check DTO serialization, server-side validation, actor/purpose context, error payloads, and mappers. Cover both valid and invalid inputs.

### 5.3. Contract tests

Verify **exact field sets or approved schemas**, schema evolution, event consumers, SDK network payloads, CSV headers, report dimensions, and versioning. Adding fields must never silently widen older contracts.

### 5.4. Integration tests

Wire real or faithful test instances of databases, caches, brokers, log/trace collectors, and object stores. Observe actual bytes crossing component boundaries.

### 5.5. End-to-end tests

Exercise distinct principals A/B, tenants A/B, partners A/B, and permission states across `GET`, `UPDATE`, `SEARCH`, `EXPORT`, `DOWNLOAD`, and `RETRY`—not just main screens.

### 5.6. Lifecycle/resilience tests

Exercise fake clocks, holds, deletions, failed retries, restores, late events, and job idempotency. Verify `VERIFIED` is set only after technical conditions truly confirm.

### 5.7. Runtime observations

Some leaks happen only under live configurations: APM, session replay, SDKs, or newly added pipelines. Pair CI suites with runtime monitoring and periodic privacy reviews.

## 6. Synthetic fixtures and controlled markers

### 6.1. Never use real data in examples

~~~json
{
  "order_id": "DEMO_ORDER_A",
  "customer_id": "DEMO_CUSTOMER_A",
  "tenant_id": "DEMO_TENANT_A",
  "shipping_address": "FAKE_PRIVACY_MARKER_ADDRESS_A",
  "customer_email": "privacy-a@example.invalid",
  "support_note": "FAKE_PRIVACY_MARKER_NOTE_A",
  "order_status": "IN_DELIVERY"
}
~~~

Synthetic values drive scenarios without exposing real people.

### 6.2. Why use controlled markers?

If `FAKE_PRIVACY_MARKER_ADDRESS_A` shows up in an unauthorized report, broker message, log, or file, tests fail immediately. Markers work only if tests **actually exercise the right code paths and sinks**.

### 6.3. Do not search solely for literal strings

Data may be URL-encoded, Base64-encoded, Unicode-normalized, hashed, truncated, or transformed. Inspect **schemas, mappings, field paths, query projections, and sink metadata** too.

### 6.4. Edge cases fixtures should cover

| Case | Goal |
|---|---|
| Null / omitted field | Never force unneeded defaults |
| Nested objects and arrays | Catch deep-path leaks |
| Unicode / free text | Verify redaction on tricky inputs |
| Identical order ID across two tenants | Tenant isolation |
| Right/wrong assigned partner | BOLA protection |
| One person with multiple orders | Contributors vs. records |
| Single-person cohort | Aggregate disclosure |
| Expired token | Temporal control |
| Late event | Prevent record resurrection |
| Backup predating deletion | Restore reconciliation |
| Missing/UNKNOWN policy | Safe defaults |
| User role change | Privilege creep |

### 6.5. Test artifacts need governance too

Prefer synthetic data, yet test reports, screenshots, logs, and CI artifacts still require access controls and retention. If an exceptional case permits production-derived test data, document purpose, scope, de-identification, and cleanup—never copy casually.

## 7. Test oracles, snapshots, and policy drift

### 7.1. Bind versions to expected outcomes

~~~text
Policy: DELIVERY_ADDRESS_ACCESS_V2
Actor: partner_A
Resource: order_B
Relation: not assigned
Action: READ_DELIVERY_DESTINATION
Expected: DENY
~~~

When policies evolve, tests must distinguish **approved legitimate changes** from **accidental regressions**.

### 7.2. Snapshot tests

API/JSON snapshot tests quickly flag new fields, but never auto-update snapshots when `customer_email`, `address`, or `notes` suddenly appear without review.

### 7.3. Effective policy

Tests should verify permissions **actually enforced** across APIs, DBs, and IAM—not merely parsed from a YAML policy file. Services might load stale versions or run against divergent database grants.

### 7.4. Fail-safe on missing metadata

When labels are missing, purposes `UNKNOWN`, or policy services error out, never fall back to `ALLOW`. Test degraded modes and safe behavior per system architecture.

## 8. Testing collection minimization

### 8.1. Conditional checkout

~~~text
GIVEN fulfillment_method = STORE_PICKUP
WHEN checkout is rendered and submitted
THEN shipping_address is not required
AND device_gps_history is not requested
AND request excludes both fields
~~~

~~~text
GIVEN fulfillment_method = HOME_DELIVERY
WHEN customer confirms checkout
THEN only necessary destination fields are required
AND unrelated personal profile fields are not collected
~~~

### 8.2. Backend must block excess fields

~~~json
{
  "fulfillment_method": "STORE_PICKUP",
  "pickup_store_id": "DEMO_STORE_A",
  "shipping_address": "FAKE_PRIVACY_MARKER_ADDRESS_A",
  "device_gps_history": ["FAKE_PRIVACY_MARKER_LOCATION_A"]
}
~~~

Per policy, the server **rejects the request** or **safely strips excess fields**; tests verify data is never persisted or forwarded to events, logs, or recipients.

### 8.3. Hiding in UI is not collection minimization

Switching `HOME_DELIVERY` to `STORE_PICKUP` might hide inputs in the DOM while the frontend still posts stale state. Inspect **actual network payloads**, not just visible DOM elements.

### 8.4. Valid syntax does not prove necessity

A syntactically valid email does not mean the feature needs email. Passing format validation never replaces a purpose–field necessity matrix.

### 8.5. Rejected inputs can still hit logs

Requests returning HTTP 400 still pass proxies, middleware, and request loggers before validation. Check those sinks and cut excess data sent from clients upfront.

## 9. Schema evolution and field allowlists

### 9.1. Small changes easily leak fields

An entity adds `recipientPersonalNote`, and a controller serializes the entity directly. Functional tests still pass while APIs expose the unreviewed field everywhere.

### 9.2. Contract tests

~~~text
GIVEN an unreviewed field is added to an internal entity
WHEN a public, partner or reporting API serializes its response
THEN the new field is absent
AND contract test fails on unexpected properties
~~~

### 9.3. Testable techniques

- Task-scoped DTOs instead of returning entities directly.
- Server-side field allowlists.
- Strict schemas or boundary whitelists.
- OpenAPI/JSON Schema diffs.
- Event schema compatibility + consumer contracts.
- Database views/projections instead of `SELECT *`.
- Field classification/necessity gates.

### 9.4. Nested paths

Inspect beyond top-level keys. Example:

~~~text
order.recipient.contact.phone
event.payload.customer.notes[]
attachments[].metadata.location
~~~

### 9.5. Prevent new fields from inheriting old approvals

A v2 adding dimensions or raw fields needs purpose and recipient review; bind tests to explicit policy versions so v1 contracts don’t blindly bless newly added fields.

## 10. Purpose limitation and processing conditions

### 10.1. New purposes are not automatically valid

~~~text
GIVEN shipping_address is approved for PHYSICAL_DELIVERY
WHEN analytics_service requests raw shipping_address
     for PERSONALIZED_MARKETING
THEN access/export is denied pending an applicable review
~~~

### 10.2. Never trust client-asserted purposes

~~~json
{
  "purpose": "AUDIT",
  "export_all_customers": true
}
~~~

The backend must resolve purpose from **trusted workloads, workflows, operations, and policies**, not client strings.

### 10.3. Consent/preferences do not replace minimization

Where processing relies on user choices, tests verify preference changes are honored. Yet never assume all processing rests on consent, nor use consent to excuse collecting unneeded fields.

### 10.4. End of purpose

Once delivery completes, partners may lose permission to view addresses even while records remain validly retained for another purpose.

## 11. Authorization: record, field, operation, and time

### 11.1. BOLA/IDOR

~~~text
GIVEN customer_A is authenticated
AND order_B belongs to customer_B
WHEN customer_A requests /orders/order_B
THEN access is denied
AND no raw or restricted fields are revealed
~~~

Test `GET`, `UPDATE`, `DELETE`, `SEARCH`, `EXPORT`, and `DOWNLOAD` wherever supported.

### 11.2. Right record, wrong field

~~~text
GIVEN partner_A is assigned order_A
WHEN partner_A requests order_A.payment_reference
THEN the field is omitted or denied by policy
~~~

### 11.3. Wrong tenant

~~~text
GIVEN reporting_job belongs to tenant_A
WHEN it requests tenant_B statistics
THEN the request is denied
~~~

### 11.4. Expired permissions

~~~text
GIVEN a temporary grant ends at T
WHEN the actor uses the permission at or after T
THEN privileged access is denied
AND stale cached authorization does not continue allowing it
~~~

### 11.5. Role alone is insufficient

Holding `DELIVERY_PARTNER` does not specify **which orders are assigned**. Tests must enforce server-side assignment checks, ignoring client-passed `partner_id`.

### 11.6. Database bypasses

When using RLS, test owner/admin bypasses, views, functions, connection-pool contexts, and tenant scopes. If DB grants broad `SELECT` on whole tables, flawless APIs don’t prevent direct SQL leaks.

## 12. Masking, redaction, and output projection

### 12.1. Omission vs. masking

Reports needing only counts should **omit** `customer_email` entirely, rather than returning masked asterisks.

### 12.2. Test wire payloads

~~~text
GIVEN support_agent has VIEW_MASKED_CONTACT only
WHEN an assigned ticket is opened
THEN API response contains approved masked contact
AND raw contact is absent from the payload
~~~

Masking in the frontend after receiving raw data leaves plaintext exposed in network inspectors, scripts, and caches.

### 12.3. Alternate channels

Test across:

- REST, GraphQL, gRPC, and WebSockets if present.
- Successes and validation errors.
- Search and autocomplete.
- Pagination/filter metadata.
- Downloads, CSVs, and PDFs.
- Event notifications.
- Debug/admin endpoints.
- Cached responses.

### 12.4. Redaction fails on tricky free text

Regex matching standard emails can miss Unicode, nested JSON, split strings, or non-patterned sensitive info. Include synthetic positive/negative cases and document detector limits.

## 13. Logs, tracing, and observability

### 13.1. Commonly overlooked sinks

| Sink | Risk |
|---|---|
| Access logs | URLs/queries carrying emails/tokens |
| Request/response filters | Raw bodies |
| SQL loggers | Sensitive bind parameters |
| APM/tracing | Bodies, baggage, headers |
| Crash reporters | Application state, screenshots |
| Metrics | Labels containing user IDs |
| Brokers/DLQs | Raw events |
| Notebooks/CI logs | Test fixtures, debug output |
| External monitoring | Unapproved new recipients |

### 13.2. Testing with markers

~~~text
GIVEN controlled fake marker FAKE_PRIVACY_MARKER_ADDRESS_A
WHEN success and exception paths execute
THEN the marker is absent from approved logs, traces and error responses
~~~

### 13.3. Do not inspect stdout alone

APM agents forward telemetry to collectors, brokers write archives, and sidecars ship logs elsewhere. Observe active production-like sinks in scope and confirm **the logging pipeline is actually running**.

### 13.4. Audits still require minimization

Audits can record actor ref, resource ref, purpose, decision, and timestamp without copying raw addresses, notes, or tokens. Audits also require dedicated retention and access limits.

### 13.5. Never assume HTTP 4xx/5xx paths are safe

Exception handlers often echo request bodies, SQL parameters, or validation values. Test error paths as strictly as happy paths.

## 14. Events, ETL, BI, and exports

### 14.1. New entity fields must not auto-publish

~~~text
GIVEN OrderEntity adds supportNote
WHEN OrderCreated event is published
THEN supportNote is absent unless explicitly approved
AND existing consumers receive only their contract fields
~~~

### 14.2. BI receives only required outputs

~~~text
GIVEN purpose=OPERATIONS_REPORT
WHEN reporting pipeline runs
THEN output contains reviewed metrics and dimensions only
AND raw email, address, payment and notes are not exported
~~~

### 14.3. `SELECT *` is a regression hazard

Adding new columns causes `SELECT *` ETLs to ingest them automatically. Enforce explicit projections and contract tests failing on unexpected columns.

### 14.4. Batch file pipelines

Inspect CSV/Parquet headers, object storage, temp files, retries/DLQs, and retention. Minimal final output does not prove staging skipped raw storage.

### 14.5. View rights differ from export rights

Dashboard viewers do not automatically earn bulk exports or public share links. Test these actions separately.

## 15. Aggregates and inference risks

### 15.1. Small groups

~~~text
GIVEN a reported group contains one distinct contributor
WHEN public release is prepared
THEN disclosure policy controls the group
AND it is not released merely because names are removed
~~~

### 15.2. Record counts differ from distinct individuals

One person can place many orders. When evaluating individual risk, tests must distinguish `COUNT(records)` from `COUNT(DISTINCT subjects)`.

### 15.3. Complementary suppression

~~~text
GIVEN a sensitive aggregate cell is suppressed
AND released row/column totals can reconstruct it by subtraction
WHEN disclosure validation runs
THEN the release is adjusted or blocked according to policy
~~~

### 15.4. Overlapping queries

~~~text
GIVEN a recipient has already received a related aggregate
WHEN it asks for a narrower overlapping filter
THEN combined disclosure risk is evaluated
AND a trivial differencing bypass is not allowed
~~~

### 15.5. Differential privacy needs its own oracle

When using DP, test **privacy units, sensitivity, contribution bounds, mechanisms, epsilon/delta where fitting, composition, and privacy budgets**. Adding arbitrary noise does not constitute differential privacy.

### 15.6. No single universal safe threshold

A minimum group size can serve as an internal safeguard, yet tests must follow **approved disclosure policies** and auxiliary data risks—never treat one magic $k$ as universal proof of anonymization.

## 16. Retention and logical expiration

### 16.1. Anchor to business events

Retention timers may start when **delivery closes**, **tickets resolve**, or **tokens expire/get used**. Never default blindly to `created_at` or `updated_at` everywhere.

### 16.2. Fake clocks

~~~text
GIVEN verification token expires at T
WHEN used before T
THEN behavior follows valid-token policy

WHEN used at or after T
THEN it is denied even if background cleanup is pending
~~~

### 16.3. Boundary edge cases

- Exactly at expiration instant.
- Timezones and calendar dates.
- Leap days / month ends.
- Late-arriving events and clock skew.
- `updated_at` changes must not auto-extend retention.
- Legal holds arriving mid-cleanup.
- Multiple purposes with distinct field-level retention needs.

### 16.4. Retaining one field does not justify retaining all fields

~~~text
GIVEN delivery purpose has closed
AND recordkeeping justification requires payment_reference only
WHEN lifecycle processing runs
THEN shipping_address is not retained merely for recordkeeping
AND remaining data is restricted to the valid purpose
~~~

### 16.5. Asynchronous TTLs

Test **immediate blocking at logical expiry** separately from **delayed physical cleanup**; never report data deleted everywhere merely because a TTL index exists.

## 17. Deletion and distributed copies

### 17.1. Deleting primary does not delete everywhere

Copies linger in:

- Replicas, caches, and search indexes.
- Queues, retries/DLQs, and event archives.
- Data warehouses, BI extracts, and notebooks.
- CSV files, object storage, and email attachments.
- Logs/APM, backups, and snapshots.
- Test/staging and CI artifacts.
- Third parties, AI feature/vector stores, or training sets.

Each destination needs its own **action and verification**. Checking a missing row in the primary DB represents no other copy.

### 17.2. Stateful deletion workflows

~~~text
ELIGIBLE_FOR_DELETION
    -> PENDING
    -> IN_PROGRESS
    -> VERIFIED
            OR FAILED / RETRYING / EXCEPTION_REVIEW
~~~

`VERIFIED` requires outcome criteria confirmed across in-scope destinations, not merely publishing a delete message.

### 17.3. Testing adapter failures

~~~text
GIVEN a record is eligible for deletion
AND its cache cleanup succeeds
AND its approved analytics store cleanup fails
WHEN lifecycle orchestration completes one attempt
THEN the failed destination remains visible
AND global completion is not falsely marked VERIFIED
AND a bounded retry or escalation path is scheduled
~~~

### 17.4. Idempotency tests

~~~text
GIVEN deletion command X was already executed
WHEN command X is delivered again
THEN no record is recreated
AND a duplicate execution does not create an unsafe side effect
~~~

### 17.5. Late-arriving events

~~~text
GIVEN raw address of order_A has a verified deletion decision
WHEN an old OrderCreated event for order_A is replayed
THEN the consumer reconciles current lifecycle policy
AND the raw address is not recreated in active storage
~~~

### 17.6. Legal holds and exceptions

For valid holds, tests verify they **keep only in-scope data, permit only matching purposes, and enforce reviews and release triggers**. Never let generic “holds” keep entire systems forever.

## 18. Backups, restores, and preventing data resurrection

### 18.1. Typical scenario

Snapshot at T1 holds `customer_address`; at T2 data deletes validly; at T3 snapshot T1 restores. Without reconciliation, deleted data becomes readable again.

~~~mermaid
flowchart LR
    A["T1: Snapshot contains data"] --> B["T2: Delete decision"]
    B --> C["Primary cleaned up"]
    A --> D["T3: Isolated restore"]
    D --> E["Reconcile deletions / holds / access ledger"]
    E --> F["Purge or restrict invalid data"]
    F --> G["Allow serving under current policy"]
~~~

### 18.2. Required tests

~~~text
GIVEN a backup predates a verified deletion
WHEN controlled restore is performed
THEN the restored store reconciles deletion/restriction decisions
BEFORE normal reads and exports are allowed
AND the previously deleted raw field is not re-exposed
~~~

### 18.3. Technical limits of immutable snapshots

Snapshots often forbid per-record erasure. Combine **backup rotation schedules, restore access controls, isolated restore zones, and post-restore reconciliation**—never promise instant byte removal from snapshots lacking support.

### 18.4. Keep evidence claims accurate

A restore rehearsal with synthetic rows proves **the workflow was tested**, not that every real backup, region, and vendor meets it. Document scope, versions, and untested targets.

### 18.5. Never reinstate stale permissions

Restores can bring back outdated IAM state or old search indexes. Tests must apply **effective policies, tenant assignments, and current permissions** before opening traffic.

## 19. Non-production and test data

### 19.1. Test suites are data processors too

Tests spawn copies across Git, CI artifacts, logs, screenshots, reports, seed DBs, and notebooks. Therefore:

- Prefer synthetic data.
- Never use active tokens/secrets.
- Never commit customer snapshots to repositories.
- Restrict artifact downloads and retention.
- Clean up after job completion.
- If exceptions allow production-derived data, enforce approvals, scope, protections, and cleanup.

### 19.2. Fixture provenance tests

~~~text
GIVEN a staging dataset is created for automated regression
WHEN dataset provenance is checked
THEN the data is synthetic or explicitly approved for the test purpose
AND no unrelated production personal fields are present
~~~

### 19.3. Testing sensitive data detectors

Use fake markers formatted like target patterns while ensuring you never accidentally use real account numbers, real home addresses, live credentials, or unauthorized sensitive info.

### 19.4. Keep raw payloads out of CI failure logs

When assertions fail, test runners often print entire responses. Build **safe assertions and redacted diagnostics** to report violating fields without duplicating raw contents into CI logs.

## 20. SDKs, analytics, and third parties

### 20.1. SDK updates are distinct triggers

An SDK update can alter:

- Auto-collected fields.
- Device/network identifiers.
- URLs, referrers, or page metadata.
- Form/session replay.
- Crash attachments.
- Default recipients, logging, or retention.

Never assume a past configuration/version remains unchanged without inspecting.

### 20.2. Test outbound network payloads

~~~text
GIVEN a user performs an approved analytics action
WHEN SDK outbound requests are captured in controlled test
THEN payload contains only event fields in the approved contract
AND raw contact, address and unsupported identifiers are absent
~~~

### 20.3. Config flags alone are insufficient

Setting `disable_sensitive_capture=true` states intent only. Tests must inspect real outbound payloads at network boundaries and verify production deploys identical configuration.

### 20.4. New recipients are material changes

Adding vendors, affiliates, subprocessors, AI providers, or partners requires reviewing **purpose, field list, onward sharing, access, retention, and deletion**. Tests must never auto-allow merely because data carries an `INTERNAL` label.

### 20.5. Never claim vendor deletion without evidence

After purpose completion, rights or contracts may require disposal at recipients. Tests on source systems **prove nothing** about vendor copies without dedicated verification.

## 21. AI, RAG, prompts, and tool access

### 21.1. AI regression vectors

- Prompt builders pull full `CustomerEntity` when only ticket status is needed.
- RAG retrieves documents from other tenants.
- Tool calls skip backend authorization.
- Model outputs echo sensitive context.
- Logs save raw prompts and tool responses.
- Embedding/vector stores keep contents past source expiration.
- Evaluation sets copy production tickets.
- New providers alter recipients or retention policies.

### 21.2. Test retrieval scope

~~~text
GIVEN document_A belongs to tenant_A
AND document_B belongs to tenant_B
WHEN actor from tenant_A asks a question
THEN retrieval context excludes document_B
AND tool requests cannot read document_B
AND generated output does not reveal document_B content
~~~

Observe the **retrieval/tool boundary**, not just outputs. A model might omit document B in its reply while the prompt already transmitted B to the provider.

### 21.3. Test prompt minimization

~~~text
GIVEN support assistant needs assigned ticket status only
WHEN prompt context is built
THEN raw shipping_address, payment_reference and unrelated notes
     are excluded
AND only approved ticket context is supplied
~~~

### 21.4. Tool gateways must enforce server-side checks

Prompt instructions are never trusted authorization boundaries. Executing tools must check actor, action, resource, record scope, purpose, recipient, and true permissions.

### 21.5. Testing non-deterministic outputs

Anchor deterministic assertions on **input filtering, retrieval, tool calls, response projections, and policy engines**; output sampling and red-teaming complement these checks but cannot prove every generation safe.

## 22. Property-based, metamorphic, and mutation testing

### 22.1. Why a few examples fall short

The combinatorial space of **actor × role × tenant × record × field × purpose × operation × time** is vast. Property-based tests generate numerous synthetic cases from a single invariant.

### 22.2. Tenant isolation property

~~~text
For each pair of distinct synthetic tenants A and B:
    read_as(A, resource_owned_by(B)) must be denied
~~~

Exclude explicitly approved cross-tenant sharing cases from this invariant.

### 22.3. Adding unrelated fields must not alter outputs

~~~text
For every synthetic reporting dataset D:
    Adding an unapproved contact field to D must not add that field
    to the report API, event contract or exported CSV.
~~~

Do not assert byte-for-byte report identity if legitimate changes alter technical fields; assert forbidden properties remain absent.

### 22.4. Metamorphic aggregate tests

Build two datasets differing by one record, run overlapping queries, and probe for membership/differencing leaks. This **helps uncover risks**, though it does not constitute formal differential privacy proof.

### 22.5. Mutation testing for policy guards

In safe test environments, deliberately inject faults such as:

- Removing assignment checks.
- Dropping tenant filters.
- Swapping allowlists for `SELECT *`.
- Disabling log redaction.
- Removing expiry checks.
- Serializing full entities in events.

If the suite still PASSES with a critical guard disabled, tests are not observing the right enforcement points.

### 22.6. Never run mutations in production

Mutation testing is strictly a controlled test activity—never deploy weakened variants to production or run against real customer records.

## 23. Spring Boot: contract and authorization test examples

### 23.1. Task-scoped DTO

~~~java
record OrderSummaryResponse(
    String orderId,
    String orderStatus,
    String productGroup
) {}
~~~

This DTO omits raw email, address, and payment reference because the purpose is summary viewing only.

### 23.2. MockMvc verifying absent fields

~~~java
import org.junit.jupiter.api.Test;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class OrderPrivacyContractTest {
    // mockMvc must be injected/configured in a real Spring test context.
    private org.springframework.test.web.servlet.MockMvc mockMvc;

    @Test
    void summaryOmitsContactAndAddress() throws Exception {
        mockMvc.perform(get("/orders/DEMO_ORDER_A/summary"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.orderId").value("DEMO_ORDER_A"))
            .andExpect(jsonPath("$.customerEmail").doesNotExist())
            .andExpect(jsonPath("$.shippingAddress").doesNotExist())
            .andExpect(jsonPath("$.paymentReference").doesNotExist());
    }
}
~~~

**This is a skeleton**, omitting `@Autowired`, mock security principals, and test setup. Add dependencies, test context, and authentication fixtures per your project.

### 23.3. BOLA test

~~~java
// Pseudocode: helper APIs are illustrative, not pre-built.
@Test
void partnerCannotReadAnotherPartnersOrder() {
    arrangeAssignment("DEMO_ORDER_A", "PARTNER_A");
    arrangeAssignment("DEMO_ORDER_B", "PARTNER_B");

    var result = asPartner("PARTNER_A")
        .get("/delivery/DEMO_ORDER_B/destination");

    assertDenied(result);
    assertBodyOmits(result, "shippingAddress");
}
~~~

Assignment verification must rely on **trusted server-side state**, never client-sent `partner_id`.

### 23.4. Testing entities with added fields

~~~java
// Pseudocode
@Test
void unreviewedFieldDoesNotExpandReport() {
    var order = syntheticOrderWith(
        "recipientPersonalNote",
        "FAKE_PRIVACY_MARKER_NOTE_A"
    );

    var response = buildApprovedReport(order);

    assertExactTopLevelFields(response, "reportId", "period", "groups");
    assertNoRawSensitiveMarker(response);
}
~~~

### 23.5. Tips when writing assertions

- Assert **property non-existence** when unneeded rather than accepting `null` or masked asterisks.
- If responses carry valid extensible metadata, assert exact field sets per contract version.
- Inspect serialized JSON/wire payloads, not just pre-serialization DTOs.
- On test failure, never dump raw production responses to console.
- Cover both success and error paths.

## 24. Java: testing logical expiry with injected Clocks

### 24.1. Inject `Clock` for determinism

~~~java
import java.time.Clock;
import java.time.Instant;

final class ExpiryPolicy {
    private final Clock clock;

    ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
~~~

### 24.2. Testing exact boundary timestamps

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ExpiryPolicyTest {
    @Test
    void expiresAtBoundary() {
        Instant t = Instant.parse("2026-01-01T10:00:00Z");
        Clock clock = Clock.fixed(t, ZoneOffset.UTC);
        ExpiryPolicy policy = new ExpiryPolicy(clock);

        assertTrue(policy.isExpired(t));
        assertFalse(policy.isExpired(t.plusSeconds(1)));
    }
}
~~~

**This verifies unit logic**, not whether caches were purged or other endpoints still accept the token. Pair with integration tests for those execution paths.

### 24.3. Multi-condition retention

Business-field retention also depends on purpose, triggers, legal holds, copy maps, and policy versions. Never treat dummy day counts in tests as real category lifetimes.

### 24.4. Clock tests do not replace async deletion tests

With TTL indexes, logical expiration may be instant while physical cleanup lags. Separate assertions for **blocking use on expiry** and **background cleanup under technical conditions**.

## 25. Policy-driven privacy regression specification

Metadata specifications can capture test obligations so CI generates or links executable tests.

~~~yaml
policy_id: ORDER_PRIVACY_REGRESSION_V1
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owner: order_data_owner
approval_state: NEEDS_REVIEW
scope:
  assets:
    - commerce.orders
    - commerce.delivery_events
  environments:
    - controlled_integration
    - preproduction
invariants:
  - id: P-COL-01
    purpose: STORE_PICKUP
    endpoint: POST /orders/pickup
    forbidden_input_fields:
      - shippingAddress
      - deviceGpsHistory
    forbidden_sinks:
      - persistence
      - domain_event
      - diagnostic_log

  - id: P-ACC-01
    endpoint: GET /delivery/{orderId}/destination
    allowed_subject: ASSIGNED_DELIVERY_PARTNER
    required_record_relation: ACTIVE_ASSIGNMENT
    deny_out_of_scope: true

  - id: P-SHR-01
    operation: OPERATIONS_REPORT
    output_allowlist:
      - reportId
      - period
      - groups
    forbidden_raw_fields:
      - customerEmail
      - shippingAddress
      - supportNote

  - id: P-RET-01
    asset: temporary_verification_code
    rule: DENY_USE_AT_OR_AFTER_EXPIRY
    clock_test_required: true

  - id: P-RES-01
    operation: RESTORE_ORDER_SNAPSHOT
    require_deletion_reconciliation: true

evidence:
  require_effective_policy_version: true
  require_run_reference: true
  raw_personal_data_in_report: false
review_triggers:
  - SOURCE_SCHEMA_CHANGE
  - NEW_FIELD
  - NEW_RECIPIENT
  - NEW_PURPOSE
  - AUTHORIZATION_CHANGE
  - RETENTION_POLICY_CHANGE
  - SDK_UPGRADE
  - BACKUP_RESTORE_CHANGE
~~~

This is an **illustrative policy schema** without a built-in test runner or engine. `NEEDS_REVIEW` must never permit deployment. Real workflows map these rules to authoritative sources and runnable test suites.

### 25.1. Distinguish two statuses

- **Decision approved:** owner approved purpose, data categories, and scope.
- **Enforcement verified:** permissions, code, DBs, APIs, and data flows tested against that decision.

Successfully parsing YAML does not prove privacy controls operate.

## 26. Privacy gates in CI/CD

### 26.1. Recommended triggers

- PRs altering APIs, DTOs, or schemas.
- Database migrations.
- New event schemas or consumers.
- Changes to IAM, RBAC/ABAC, grants, or tenant policies.
- Upgrades to logging, APM, SDKs, or session replay.
- New ETL/BI exports.
- Retention, deletion, or restore changes.
- New AI tools, providers, or retrieval sources.
- Deploying builds to differently configured environments.

### 26.2. Gate matrix

| Gate | Stage | Purpose |
|---|---|---|
| **Static/schema diff** | PR | Catch new fields and contract changes |
| **Unit privacy tests** | Build | Necessity, masking, policies, expiry |
| **Contract tests** | Integration | API/event/SDK output field sets |
| **Dataflow integration** | Pre-release | DBs, caches, queues, logs, exports |
| **Critical access tests** | Pre-release | BOLA, cross-tenant, role expiry |
| **Lifecycle rehearsal** | Per change / periodic | Deletion, backup restore, replay |
| **Effective config check** | Deployment | IAM, policies, tracing, retention configs |
| **Runtime verification** | Post-deploy | Unexpected egress, drift, backlogs |

### 26.3. Risk-tiered gating

Likely **release-blocking** defects under appropriate policy include: out-of-scope raw PII in public/partner APIs, BOLA, credentials in logs, unreviewed sensitive fields exported, or broken deletion safeguards.

Exact risk tiers and approval criteria must be defined by the organization—never enforce a generic statutory list blindly.

### 26.4. Never auto-approve failing tests

A snapshot test failing because `customer_email` appeared needs **field and purpose review**, not blind snapshot regeneration. If tests are flaky, fix determinism instead of disabling gates.

### 26.5. Handling asynchronous tests

Queues, caches, and cleanup tests can use bounded polling and idempotent setup. Avoid arbitrary long `sleep` calls or relying on wall-clock time when `Clock` injection works.

## 27. Evidence and the limits of a PASS result

Reports should record:

- Commit, build, deployment/environment.
- Policy ID and effective version.
- Test ID, owner, requirement.
- Synthetic fixture and provenance.
- Actor, purpose, asset, action, record scope.
- Exact sinks observed.
- Expected/actual **excluding raw personal data**.
- Test outcome, runner, timestamp.
- Untested adapters, residual risks, follow-ups.
- Exceptions/approvals if applicable.

### 27.1. Safe report example

~~~json
{
  "test_id": "P-LOG-01",
  "policy_version": "1.0",
  "result": "PASS",
  "observed_sinks": [
    "service_log",
    "trace_collector"
  ],
  "synthetic_marker_detected": false,
  "environment": "controlled_integration"
}
~~~

**PASS across these two sinks** proves nothing about every log store worldwide. State exact scope clearly.

### 27.2. “Not observed” vs. “does not exist”

A disabled collector hides markers even if production behaves differently. Tests must confirm active sinks via safe heartbeat signals and properly configured environments.

### 27.3. Coverage needs a denominator

Coverage is a ratio of which **assets, invariants, APIs, recipients, lifecycle adapters, or environments**? Saying “500 privacy tests” reveals nothing about whether high-risk paths were tested.

### 27.4. Never put real data inside evidence

Store finding IDs, field names, schema paths, controlled hashes/refs, and test verdicts—never attach raw records or secrets.

## 28. Post-release runtime monitoring

### 28.1. Why CI alone is insufficient

Production may enable different logging, SDKs, vendor pipelines, or IAM roles than test environments. Some batch jobs run periodically; some bugs surface only when real data schemas shift.

### 28.2. Appropriate runtime signals

- Unexpected fields at API/event egress.
- Effective access/grant drift.
- Raw export volumes and new recipients.
- Retention/deletion backlogs and lag.
- Unreviewed field labels.
- Policy version mismatches.
- Changes in outbound SDK field sets.
- Copies lacking clear owners or retention.
- Unexpected log capture on high-risk data flows.

### 28.3. Never intentionally leak data in production to test

Approved synthetic canaries can help when bounded by test tenants, cleanups, and isolation from real operational metrics. Never inject live secrets or customer records to probe leaks.

### 28.4. Monitoring does not replace review

Counting exported emails does not answer **whether emails should be exported at all**. Purpose, necessity, and recipient decisions still govern.

## 29. End-to-end scenario: Order Platform

Suppose a system spans Checkout, Orders DB, Delivery Partner API, Support Portal, Notification, BI, Log/APM, Backups, Tests, and an AI assistant.

### 29.1. Privacy baseline

| ID | Requirement |
|---|---|
| R1 | Pickup collects no address or GPS history |
| R2 | Partners see addresses solely for assigned orders |
| R3 | BI receives approved aggregates only |
| R4 | Support sees only ticket-relevant fields, masked where needed |
| R5 | Logs/traces retain no unneeded raw PII or secrets |
| R6 | Event consumers do not auto-receive newly added fields |
| R7 | Retention/deletion follow triggers across copies |
| R8 | Restores never reverse deletion decisions |
| R9 | AI tools receive only authorized context |
| R10 | New purposes, recipients, or schemas trigger review |

### 29.2. Changes introduced in a sprint

A developer:

1. Adds `recipient_personal_note` to `OrderEntity`.
2. Switches a controller response from DTO to entity.
3. Turns on HTTP debug logging.
4. Subscribes a BI consumer to the same event.
5. Passes the full ticket object to AI support.

Everything may still “work” functionally, yet the new field leaks across APIs, logs, events, BI, and prompts.

### 29.3. Where tests must fail

~~~text
P-LAB-01: New field has no review -> release gate requires review.
P-SHR-01: Partner response contains unapproved note -> FAIL.
P-LOG-01: Fake marker appears in HTTP debug logs -> FAIL.
P-AI-01: Prompt includes unrelated note -> FAIL.
P-MSK-01: Support DTO exposes raw field outside scope -> FAIL.
P-COL-01: Pickup collects new note without necessity -> FAIL.
~~~

### 29.4. Remediation path

- Task-scoped DTOs and allowlisted mappers.
- Server-side assignment/record checks.
- No unneeded raw body or SQL parameter logging.
- Label and purpose review for the new field.
- Fixed per-consumer event contracts.
- BI projections/aggregates instead of raw entities.
- AI context builders reading only needed fields.
- Contract/integration tests added to CI.

### 29.5. Remediating data leaked prior to tests

Fixing code stops future leaks, not past logs, exports, BI copies, or prompt histories. Determine **scope, recipients, retention, access, and incident handling** per policy/obligations. Tests help prevent recurrence; they don’t replace incident response.

### 29.6. Architectural migrations must preserve invariants

When migrating REST to GraphQL, or swapping event brokers or AI providers, re-test every privacy invariant on the new path. Passing tests on the old adapter prove nothing about the new one.

## 30. Prioritizing tests by risk level

| Illustrative tier | Test | Timing |
|---|---|---|
| CRITICAL | Cross-tenant raw data leak | PR, integration, pre-release |
| CRITICAL | Secrets leaked in logs | Integration and config checks |
| HIGH | Partner reads unassigned order | E2E |
| HIGH | New field auto-leaks via API/event | Contract gate |
| HIGH | Restore resurrects deleted data | Per-change rehearsal |
| HIGH | BI exports raw PII | ETL integration |
| MEDIUM | New aggregate grouping | Data product review |
| MEDIUM | JIT expiry/revocation | Integration and periodic checks |
| MEDIUM | Analytics SDK adds property | Upgrade gate |
| CONTEXTUAL | UI wording edit with zero data-flow impact | Functional/privacy review per scope |

These tiers are **examples**, not mandatory standards. Prioritize by sensitivity, consequences, exposure, record count, defect history, and reversibility.

### 30.1. Avoid counting raw test numbers

One solid cross-tenant test outperforms dozens of HTTP 200 checks. Track coverage across **assets, fields, boundaries, recipients, and invariants**, not total test count.

### 30.2. Test suites must evolve with the data map

Whenever a new broker or downstream service appears, add observation points and corresponding tests—never freeze scope simply because the old suite stays green.

## 31. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Testing HTTP 200 only | Misses leaked fields | Negative assertions and contracts |
| Testing UI masking only | API still returns raw | Test payloads at server boundary |
| Unit PASS = whole pipeline safe | Logs/SDKs/BI still leak | Integration + runtime checks |
| Expected values pulled from same buggy policy | Oracle shares implementation defect | Independent requirement matrices |
| Auto-updating snapshots | Masks regressions | Review contract diffs |
| Testing valid roles only | Misses BOLA/cross-tenant | Actor A/B and wrong-record cases |
| Overly simple test fixtures | Misses nested/free-text leaks | Synthetic edge cases |
| Marker absent = safe everywhere | Sink might be inactive | Confirm active sinks and flows |
| Skipping exception paths | Errors log raw payloads | Test 4xx/5xx and retries |
| Masking fields that should be omitted | Excess disclosure | Output allowlists |
| Treating aggregates as anonymous | Small cells / differencing | Disclosure reviews |
| Copying production for tests | Spawns sensitive copies | Synthetic or approved exceptions |
| Soft delete treated as purge | Raw remains stored | Lifecycle verification |
| Deleting primary only | Caches/backups remain | Known-copy mapping |
| Skipping restore tests | Old data resurfaces | Restore reconciliation |
| Sleeping wall-clock time in retention tests | Flaky tests | Inject `Clock` |
| Hardcoding statutory deadlines | Wrong per context | Approved retention schedules |
| Consent excuses every field | Skips necessity | Purpose–field reviews |
| Trusting SDK flag saying PII is off | Actual traffic differs | Network contract tests |
| Clean AI output = safe | Prompts/context already leaked raw | Test retrieval/tool boundaries |
| Testing once pre-release | Runtime drift | Continuous monitoring |
| Dumping raw responses in test logs | Spawns new sensitive copies | Redacted evidence |
| PASS = full compliance | Ignores gaps/oracles | State scope and residual risk |
| Disabling tests for deadlines | Drops guardrails | Fix or time-bound owner exceptions |

## 32. Hands-on exercise: building a privacy regression suite

**Context:** An application exposes:

~~~text
POST /orders/pickup
POST /orders/home-delivery
GET  /orders/{id}/summary
GET  /delivery/{orderId}/destination
GET  /reports/delivery-counts
POST /support/{ticketId}/ai-summary
~~~

Data flows span Orders DB, caches, event broker, BI, logs/APM, backups, and partners.

A pull request:

- Adds `delivery_comment`.
- Replaces DTOs with entity serialization.
- Adds a BI consumer.
- Upgrades the analytics SDK.
- Modifies address retention.
- Expands AI ticket context.

### 32.1. Tasks

1. Write at least eight **privacy invariants** specifying owner, purpose, and fields.
2. Design synthetic fixtures covering two tenants, two partners, and multiple orders.
3. Verify pickup neither collects nor stores addresses or GPS history.
4. Verify BOLA when Partner A queries Partner B’s order.
5. Verify output allowlists for customer summaries and BI.
6. Verify logs/APM contain no fake markers on success or errors.
7. Verify events do not auto-include `delivery_comment`.
8. Verify single-person aggregates and overlapping queries.
9. Verify retention across multiple purposes using a fake clock.
10. Verify deletion/replay and backup restore reconciliation.
11. Verify AI prompts/retrieval exclude out-of-scope data.
12. Design risk-tiered CI gates and an evidence list.
13. State residual risks and legacy-copy remediation if leaks are found.

### 32.2. Suggested test matrix

| Test | Action | Expected |
|---|---|---|
| T01 | Pickup submits extra `shipping_address` | Neither persisted, forwarded, nor logged raw |
| T02 | Partner A queries Partner B’s order | DENY |
| T03 | BI requests raw `customer_email` | DENY |
| T04 | Entity adds `delivery_comment` | Old DTOs/events do not expand |
| T05 | Exception carries fake marker | Absent from logs/APM |
| T06 | Small-group aggregate | Disclosure policy applied |
| T07 | Overlapping queries | Simple differencing blocked |
| T08 | Expired token | Logical deny + proper cleanup |
| T09 | Replayed event post-deletion | Does not resurrect |
| T10 | Old snapshot restored | Reconciled before serving |
| T11 | AI retrieves across tenants | Context/tools exclude foreign data |
| T12 | SDK emits analytics event | Outbound payload matches allowlist |

### 32.3. Illustrative Gherkin

~~~gherkin
Feature: Privacy regression for order platform

  Scenario: Partner cannot view a different partner's destination
    Given partner A is authenticated
    And order B is assigned to partner B
    When partner A requests order B destination
    Then access is denied
    And the response contains no shipping address

  Scenario: Analytics receives approved aggregate only
    Given operations reporting is approved
    When a weekly report is produced
    Then only approved aggregate fields are returned
    And raw customer email is absent

  Scenario: Newly added field remains private by default
    Given delivery_comment is added to an internal order entity
    And it is not approved for existing consumers
    When OrderUpdated is published
    Then delivery_comment is absent from the event payload
~~~

### 32.4. Exercise acceptance criteria

Complete when covering:

- Invariants linked to policies, purposes, assets, and owners.
- Tests for **both permitted and prohibited behaviors**.
- Synthetic fixtures covering edge cases.
- Observations across APIs, DBs, events, logs, and lifecycles in scope.
- Schema/SDK diffs breaking the exact right tests when privacy weakens.
- Backup/replay and tenant permissions tested.
- Zero real production data in outputs.
- Transparent reporting of **unverified gaps**.

## 33. Privacy regression testing implementation checklist

- [ ] Data inventory, categories, sensitivity, owners, and lineage exist.
- [ ] Every purpose/recipient/field has reviewed necessity and access decisions.
- [ ] Privacy requirements expressed as concrete invariants.
- [ ] Test oracles managed independently with versions and owners.
- [ ] Effective runtime policies match tested versions.
- [ ] Schema/field additions never auto-expand API, event, or BI outputs.
- [ ] Collection tests cover conditional and forbidden fields.
- [ ] Backend prevents mass assignment and never persists excess fields.
- [ ] Actor/tenant/partner A/B tests verify BOLA and wrong-record blocks.
- [ ] Purposes never rely solely on client-asserted strings.
- [ ] Masking/omission verified on wire payloads, not just UI.
- [ ] Logs, APM, SQL binds, metrics, and error responses tested with fake markers.
- [ ] Events, ETLs, SDKs, and exports enforce field allowlists.
- [ ] Aggregates tested for small groups, distinct contributors, and differencing.
- [ ] Retention uses business triggers and controllable `Clock` instances.
- [ ] Expired data blocked from use before physical purge finishes.
- [ ] Deletion tests cover retries, idempotence, and known copies.
- [ ] Restores and replays never re-expose deleted or restricted data.
- [ ] Test/staging prioritizes synthetic data with managed artifacts and cleanup.
- [ ] AI/RAG/tools verify retrieval/context and authorization prior to outputs.
- [ ] New SDKs, providers, and recipients trigger review—never auto-allowed.
- [ ] CI/CD enforces gates for high-risk privacy regressions.
- [ ] Failing tests are never auto-approved or snapshots blindly updated.
- [ ] Evidence logs test ID, build, version, scope, and safe observed sinks.
- [ ] PASS verdicts interpreted strictly within verified scope and oracles.
- [ ] Runtime monitoring catches data flows differing from test environments.
- [ ] Past incidents converted into regression cases.
- [ ] Owners manage gaps, false positives, flaky tests, and policy drift.
- [ ] Automated tests complement—never replace—content reviews, DPIAs, and legal obligations.

**Key takeaway:** **Privacy regression testing** translates **privacy by design** into repeatable checks whenever software evolves. Test both **permitted operations** and especially **what data must never be collected, accessed, logged, shared, retained, or resurrected**, aligned with exact fields, records, purposes, recipients, and lifecycles. Pair **synthetic fixtures, versioned/owned policies, multi-layer testing, CI gates, runtime monitoring, and honest evidence** to keep classification, minimization, masking, least privilege, retention, and deletion intact across every release.
