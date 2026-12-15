# Masked test data: securely masking test data while preserving testing value

## 1. What is masked test data?

**Masked test data** is a dataset used for development, testing, staging, integration testing, performance testing, or recovery drills in which **sensitive values are removed, replaced, generalized, or transformed under an approved policy** before delivery to environments and recipients lacking authorization to view original data. The dual objective is to **reduce exposure risk for real information** while **retaining sufficient shape, relationships, distributions, and business constraints** to execute the intended test type.

Within the **Development and testing** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, masked test data is tied to the entire chain of **data inventory, sensitivity labeling, purpose-to-field mapping, collection/sharing minimization, masking, retention, deletion, and protection of logs, copies, and test artifacts**. It is not merely running an `UPDATE` to swap emails before sending a file to developers. **Which environment**, **who has access**, **where copies reside**, **which links still permit identification**, and **whether data is revoked when testing concludes** are all part of the design.

**Example:** a development team wants to test customer appointment cancellation. The production database contains names, emails, phone numbers, addresses, support notes, and booking histories. An unmasked production copy in staging enables fast testing yet creates leakage risk. An appropriate dataset can retain **fake `booking_ref` values, consistently transformed statuses and timestamps, customer–booking relationships, and cancellation labels**; replace contacts with non-deliverable/non-routable fake values; drop sensitive notes; and retain only enough records for approved tests.

> **Principle:** Masking must be an **actual data transformation at a controlled boundary**, never just UI blurring. Never claim a dataset is anonymous merely because names and emails were removed; **quasi-identifiers, free text, transaction histories, linkage keys, and copies** can still re-identify an individual.

### Learning Outcomes

Learners will be able to:

1. Distinguish **static masking, dynamic masking, pseudonymization, tokenization, anonymization, redaction, synthetic data, and differential privacy**.
2. Build a **purpose-to-field/data-class matrix** for test cases and environment permissions.
3. Design a pipeline: **source eligibility → secure extraction → transformation → privacy/quality checks → release → retention/deletion**.
4. Handle **FKs, uniqueness, joins, composite keys, business rules, dates, formats, and distributions** during masking.
5. Sanitize **JSON, notes, chats, PDFs, screenshots, images, audio, metadata, error logs, and backups**.
6. Test **re-identification/linkability** and impact on test coverage instead of relying solely on regexes.
7. Author **YAML/JSON policies, PostgreSQL SQL, and Java/Spring Boot pseudocode**, distinguishing demos from production.
8. Establish **CI/CD gates, IAM, secrets, no-egress sandboxes, data provenance, auditing, retention, and DSAR/deletion impact**.
9. Create **test matrices, Gherkin scenarios, KPIs, incident runbooks, and checklists** to operate test data responsibly.

## 2. Distinguishing data types and protective measures

| Concept | How it works | Suitable when | Critical limitations |
| --- | --- | --- | --- |
| **Static data masking** | Creates a transformed copy stored/used separately in non-production. | Cloning staging/test DBs, large fixtures, QA. | Original copies or transform paths still need protection; masked data may remain identifiable. |
| **Dynamic data masking** | Masks values at query/API/UI time per role or policy while real values remain at the source. | Reducing real data display in governed systems. | Does not mean physical copies are masked; bypass via other roles/SQL/exports can occur. |
| **Redaction** | Completely removes unauthorized fields, text spans, or media content. | Free text, attachments, logs, out-of-scope secrets. | OCR/metadata/versions and detector misses must be handled. |
| **Pseudonymization** | Replaces direct IDs with fake values linkable within a scope. | Preserving joins/dedup/sequence tests. | Mapping/auxiliary data can re-identify; still requires policy/retention. |
| **Tokenization** | Replaces values with tokens whose mapping is vault-controlled. | Needing controlled reference or authorized recovery. | The mapping is a sensitive target and must never reach dev/test. |
| **Hashing/HMAC** | Derives a digest/value from input. | Justified duplicate checks/joins inside a trusted zone. | Unsalted hashes of low-entropy data are guessable; stable HMACs still preserve linkability. |
| **Generalization/bucketing** | Reduces precision: street address → region; timestamp → week. | Analytic/aggregate tests not needing exact values. | Rare groups and attribute combinations can still re-identify. |
| **Synthetic data** | Generates new records from rules, simulations, or models. | CI unit/integration tests and specifiable test cases. | Training on real data risks memorization; handcrafted data can miss edge cases. |
| **Anonymization** | Reduces identifiability to meet evaluated criteria/scope. | Releasing datasets in specific approved use cases. | Not just dropping direct IDs; must assess auxiliary info and threat model. |
| **Differential privacy** | Bounds a unit's contribution via mathematical mechanisms and budgets. | Specific statistics or DP-designed synthesis/training flows. | Does not replace masking, schema, or auth; requires explicit epsilon/delta/unit/accounting. |

### Three common misconceptions

- **Masked does not mean synthetic:** the dataset can still preserve the exact real events, counts, and relationships between individuals.
- **Pseudonymous does not mean anonymous:** mapping tables, remaining fields, or external datasets can re-link records.
- **Encrypted does not mean minimized:** if a developer holds the key to read a full production dump, the data remains real personal data despite encryption at rest/in transit.

### Different objectives require different approaches

A unit test validating email format needs a handful of fake addresses; an order integration test needs linked customer/order/payment statuses; a performance test needs millions of records approximating real distributions without identifying customers; a DR drill may require realistic backup semantics yet **never automatically authorizes restoring unmasked production backups into weaker environments**. Choose methods by **test objective**, not one “masking recipe” for every workload.

## 3. Why not use production data directly for testing?

| Problem | Impact | Mitigation |
| --- | --- | --- |
| **Too many people have access** | Developers/testers/vendors see data beyond business need. | Least privilege, synthetic or approved masked snapshots. |
| **Weaker devices and environments** | Laptops, CI runners, and staging have backups/local caches. | No raw production egress; isolated processing and cleanup. |
| **Side effects** | System sends emails/SMS/calls to real customers, real billing/payments. | Non-routable contacts, disabled external integrations, sandbox endpoints. |
| **Over-retention** | Test databases outlive sprints/jobs; backups linger for years. | TTLs, inventories, auto-expiry, and reviews. |
| **Leakage through logs** | Failed tests print full JSON/requests/DB queries into CI. | Safe logs/traces, synthetic markers, redact before forwarding. |
| **Re-identification** | Names replaced while rare dates/locations/transactions stay intact. | Linkability and rare-case privacy assessments. |
| **Purpose limitation** | Operational data reused for QA/AI outside permitted conditions. | Processing-purpose assessments, field/row necessity. |
| **Test drift** | Masking breaks FKs, date windows, and validation, making tests “unrealistic.” | Deterministic relational transforms and data-quality contracts. |

**Real data can be used for a specific test** if permitted and properly controlled, but must never be the default. Safer options start with **synthetic fixtures**, supplementing with **masked production-derived data** only when evidence proves synthetic data fails to cover the test objective and processing conditions are validated.

## 4. Threat model for test data

A masked-test-data pipeline must be evaluated **before, during, and after** transformation.

| Target / path | Scenario | Control |
| --- | --- | --- |
| **Developer laptop** | Raw dump downloaded to run a local masking script. | Prohibit local raw dumps; transform inside secure zone before export. |
| **CI runner** | Workspace/artifact logs retain real emails/phones. | Synthetic fixtures, ephemeral runners, artifact scrubbing, bounded retention. |
| **Shared staging DB** | QA and vendors have read-all DB admin rights. | Mask before provisioning, scoped DB roles/tenants, query audits. |
| **Masking worker** | Can SELECT all tenants and send files anywhere. | Verified workload/purpose, scoped extraction, destination registry. |
| **Mapping/token vault** | Stable mapping leaks, enabling token reversal. | Dedicated identity, KMS, scope, no export, short retention. |
| **Preview/exception logs** | DLP or profiler logs sample PII to SIEM. | Field-level safe diagnostics and synthetic probes. |
| **Cross-environment reuse** | Same pseudonym appears across dev/stage/prod metrics. | Env/purpose-scoped tokens and separate keys/domains where needed. |
| **Outlier combinations** | Only person receiving a specific service in a small week. | Group disclosure controls, coarsening, suppress/re-synthesize. |
| **Unstructured/media** | Document scans, transcripts, or OCR carry PII. | Real scan/redaction/replacement; reject unprocessable content. |
| **Backups/snapshots** | Masked DB built while raw snapshot remains in test bucket. | Source-copy inventory, restricted processing, teardown/readback. |
| **Message broker/retry/DLQ** | Test events propagate real records across integrations. | Sandbox connectors, safe payload allowlists, retention and replay controls. |
| **AI coding/analytics tools** | Engineer pastes raw logs/records into external AI. | Purpose/recipient approval; synthetic/redacted inputs and DLP. |
| **Compromised privileged account** | Admin steals original+masked maps/keys. | SoD, independent audits, key protection, and egress controls. |

### The most critical threat boundary

**Unmasked data must stay within a privilege zone equivalent to the live source.** If raw CSVs are exported to a shared S3 bucket and a batch job masks them an hour later, the data has already entered an unauthorized zone. Transformation must occur **before the release boundary** with **job/recipient destination guards**; temporary staging remains a production copy requiring full controls.

## 5. Inventorying data sources before masking

You cannot mask properly knowing only a few email/phone columns. Before building a dataset, map **tables, columns, unstructured data, linkage points, copies, and off-DB processing**.

### Minimum data inventory

| Component | What to record |
| --- | --- |
| **Source asset / owner** | DB schema/table, files, object store, tickets, streams, data owner. |
| **Data class / field category** | Direct identifier, quasi-identifier, sensitive content, secret, operational feature. |
| **Subject type** | Customer, employee, candidate, partner, third party. |
| **Primary purpose and test purpose** | Is the data permitted for this environment/test? |
| **Row/tenant/time scope** | Which tenants/records/time windows may be selected. |
| **Keys and joins** | PK/FKs, composite keys, soft links, free-text references. |
| **Schema constraints** | NOT NULL, UNIQUE, regex/domain validation, indexes, encrypted columns. |
| **Relationships** | Customer → order → payment status; booking → support ticket. |
| **Sensitive copies** | Attachments, backups, search, caches, event topics, analytics exports. |
| **Destinations and recipients** | Dev, staging, QA vendor, CI runner, analytics/AI tools, region. |
| **Retention and deletion** | Snapshot TTL, source deletes, current consent/processing changes, restores. |
| **Evidence** | Classification/ref, approval, inventory timestamp, schema hash, owner. |

### Unknown fields dropped or blocked by default

A table might gain a `customer_private_note` column or JSON field containing sensitive information after the masking policy was authored. A pipeline running `SELECT *` and masking only known columns will leak the new column. Replace it with an **explicit allowlist**, schema drift detection, **unknown-field rejection**, and review whenever business schemas change.

### Inventory data outside the database too

An appointment can connect to **support chats, appointment attachments, notification emails, outbox events, Kafka payloads, Redis caches, and BI extracts**. Masking only PostgreSQL tables fails to sanitize linked artifacts if the test environment also restores those services.

## 6. Purpose-to-field matrix per test group

Example booking service with fields:

~~~text
tenant_ref, customer_ref, booking_ref, email, phone,
full_name, home_address, appointment_time,
service_type, location_code, status, cancellation_reason,
free_text_note, payment_reference, support_attachment_ref
~~~

Legend: **R** = required for test, **D** = use derived/coarsened form, **C** = conditional, requires separate review, **N** = unnecessary and should be omitted.

| Field | Unit API validation | Integration booking lifecycle | Performance/load | QA support UI |
| --- | --- | --- | --- | --- |
| **tenant_ref** | D – fake tenant | R/D – preserve isolation | D – many fake tenants | R/D – verified scope |
| **customer_ref** | D – synthetic ID | D – preserve FK mapping | D – generated keys | D – opaque linkage |
| **booking_ref** | D | R/D – preserve joins | D | R/D |
| **email** | D – fixed invalid-domain samples | D – unique safe addresses | D – safe dummy contacts | D – display masked fixture |
| **phone** | N or D – fake format | D – non-callable | N | D – placeholder |
| **full_name** | N | D – synthetic names | N | D – synthetic name |
| **home_address** | N | N | D – coarse region if needed | D/C – synthetic address |
| **appointment_time** | D | R/D – preserve relative order | D – realistic windows | R/D |
| **service_type/location** | R if validated | R – domain valid | D – preserve distribution | R |
| **status** | R | R | R/D | R |
| **cancellation_reason** | C – enumerated fixture | R/C – state transition | D – category frequencies | C |
| **free_text_note** | N | N/C – approved synthetic text | N | D/C – redacted or synthetic |
| **payment_reference** | N | D – fake non-chargeable token | N | N |
| **support_attachment** | N | N | N | C – synthetic/redacted file |

**R means needed for test logic, not automatically retaining raw values.** Email uniqueness tests only need unique fake addresses; customer–booking join tests only need **consistent keys**, without exposing source customer IDs to QA.

### Do not include excessive data for “realism”

A test checking “cancel appointment and refund quota” may need a few records across statuses and timestamps, not 5 years of customer profiles. **Necessity, volume, and sensitivity** must be justified per objective; if performance tests need high row counts, **synthetic expansion** can scale volume without repeating real PII.

## 7. Two types of test datasets: purely synthetic vs. masked production-derived

| Criterion | Synthetic-first | Masked production-derived |
| --- | --- | --- |
| **Source** | Rules/scenarios/factories or generators. | Originating from production, transformed per contract. |
| **Privacy exposure** | Lower if generators are not trained on real data and fixtures leak no secrets. | Tied to real individuals; requires rights/eligibility and linkability reviews. |
| **Relationships** | Data model and generator must be built. | Real relationships exist; requires consistent FK remapping. |
| **Distribution** | Can look artificial or lack long tails. | Easier to preserve real stats yet exposes outliers/rare cohorts. |
| **Edge cases** | Easy to deliberately craft invalid/rare test cases. | May exist yet mixed with PII and lacking expected outcomes. |
| **Reproducibility** | Fixed seeds and scenario refs. | Manifest/mapping policies; may not be deterministic across snapshots. |
| **Retention/deletion** | Regenerable, short TTL. | Requires lineage to sources/subjects and downstream cleanup. |
| **Third-party sharing** | Usually more suitable if zero real data is used. | Requires approvals/vendor terms and dedicated controls. |

### Selection criteria

1. **Can synthetic data meet the test objective?** If yes, prefer avoiding production-derived copies.
2. If realistic distributions or complex relational behaviors are needed, prove it via a **coverage gap or benchmark**, then extract only the **minimum rows/columns/time window**.
3. Either way, test environments still require **no real outbound notifications/payments, IAM, cleanup, logging, and secret controls**.
4. If a generator learns from real records, assess **training-data memorization, nearest neighbors, and release constraints**; never call synthetic output anonymous automatically.

## 8. Secure architecture for a masked test data pipeline

~~~mermaid
flowchart TD
    GOV["Approved test purpose and data contract"] --> GATE["Verified job and source eligibility gate"]
    SRC[("Protected production sources")] --> EXT["Trusted bounded extraction"]
    GATE --> EXT
    EXT --> TR["Secure staging: mask, redact, generate, remap"]
    TR --> VAL["Privacy + referential integrity + test utility gates"]
    VAL --> DEC{"All required checks pass?"}
    DEC -- "No" --> HOLD["Quarantine, safe failure metadata, remediation"]
    DEC -- "Yes" --> PUB[("Versioned approved masked dataset")]
    PUB --> CI["Ephemeral CI/test runner"]
    PUB --> STG["Scoped staging / QA"]
    PUB --> PERF["Isolated performance environment"]
    PUB --> LIFE["TTL, copy inventory and cleanup"]
    EXT -. "Source references and version" .-> LINE[("Protected lineage and deletion ledger")]
    PUB -. "Dataset/version and recipients" .-> LINE
    LINE --> LIFE
    HOLD --> LIFE
~~~

### Boundaries that must stay explicit

- **Production zone:** sources, privileges, KMS, row eligibility, and current deletion decisions.
- **Secure transform zone:** short-lived access to process raw data; restricted console/log/export, isolated workspace.
- **Release gate:** scanning, schema, linkability, and relational/utility tests with evidence sources.
- **Non-production zone:** approved datasets only; lower privileges, TTL, and no egress to real people.
- **Audit/control plane:** policies/versions/manifests/recipients/outcomes without raw payloads.

### A job must not choose arbitrary destinations

Never accept caller-supplied **`destination_url`, `tenant_override`, `skip_masking=true`, or `approved=true`** as authority. The backend must resolve **workload identity, scope, data contract, and destination allowlist** from a trusted registry. Changing test targets, fields, or recipients must pass through review/change control.

## 9. Selecting masking techniques by field semantics

Do not apply a single **`replace_every_string_with_TEST`** function across all fields. An **FK, datetime, enum, free-text, email, coordinate, amount, or token** each has distinct requirements. Masking choices must weigh test objectives, classification, linked records, formatting, and residual risk.

| Field type | Suggested measure | Before → after example | What to verify |
| --- | --- | --- | --- |
| **Direct name** | Synthetic replacement, mapped per entity. | Real name → Sample User 042. | Does not resemble real names; app renders Unicode properly. |
| **Email** | Replace with test-reserved address, block sending. | real inbox → user-042@example.invalid. | UNIQUE, format, non-deliverable domain, app notifications off. |
| **Phone** | Placeholder or synthetic number in reserved/guaranteed non-routable range. | Real number → TEST-PHONE-042. | Validation, no SMS/calls; never pick random potentially live numbers. |
| **National/personal identifier** | Drop field or generate fake code with test label. | Real ID → fake scoped ID. | Cannot collide with valid IDs; downstream never treats as real. |
| **Bank/payment reference** | Non-production sandbox token/placeholder. | Production payment ref → sandbox fake ref. | No link to live processor or charging capability. |
| **Address** | Synthetic address or region bucket. | Street address → fake region/simulated address. | Cannot route real deliveries while satisfying domain rules. |
| **DOB/age** | Bucket/year shift per objective. | Exact date → range/cohort. | Age threshold tests, rare combinations, date consistency. |
| **Order ID** | New surrogate key via mapping. | source order ref → test-order-uuid. | PK/FK/joins, uniqueness, external refs. |
| **Date/timestamp** | Consistent per-entity shift/bucketing. | 2026-xx-xx → shifted test date. | Relative sequence, SLA, timezone/DST, no future leakage. |
| **Enum/status** | Keep category values when insensitive or synthesize. | PAID/CANCELLED → same enum. | Valid transitions, business semantics, rare cases. |
| **Currency/amount** | Bounded scaling, synthetic distribution, categories. | Real invoice value → generated valid test amount. | Sums/balances, ranges, privacy from rare amounts. |
| **Geolocation** | Coarsen, synthesize, jitter per policy. | Exact coordinates → safe test region. | Linkability, spatial business constraints. |
| **Free text** | Remove/redact/synthesize task text. | Raw support note → safe scenario note. | PII/secret detection, language, test assertions. |
| **Binary/document** | Replace with synthetic fixture, approved redaction. | Passport scan → mock document. | OCR/EXIF/thumbnails/versions/attachments. |
| **Secrets** | Drop, generate test-only secret in vault. | Real API key → omitted / sandbox key. | No production secret stored in any artifact. |

### Format-preserving masking: useful yet limited

Preserving length, delimiters, or checksums can be needed for validation testing. However, **fake codes that look like real codes** can be processed by external services as genuine, causing misrouted messages or customer collisions. Always enforce **test namespaces/environments**, block live integrations, and generate only **verified test-number ranges** if interacting with telecom/payment sandboxes.

### Some fields should be dropped, not masked

If a test does not use **`support_note`, raw session tokens, IP history, legal documents, or secrets**, **not extracting them** is safer than any substitution. You can keep fake flags/enums if tests only need to know “has attachment” or “payment succeeded” rather than full contents.

## 10. Deterministic masking, stability, and linkability

**Deterministic masking** ensures the same input value within a given **scope** receives a consistent fake value. This helps when multiple tables store the same email or `customer_ref`. However, a token stable across environments, time, or vendors can become a **global correlation key**.

### Stability levels to choose from

| Level | When useful | What to avoid |
| --- | --- | --- |
| **Within one dataset build** | Mapping PK/FKs and related records. | Do not retain source→test mappings after release if no longer needed. |
| **Within one test environment** | Comparing multiple test runs, stable fixtures. | Mappings can turn into long-lived histories of real people. |
| **By purpose/team** | A QA team needing consistency across approved snapshots. | Do not let other teams correlate original data via the same token. |
| **Across environments/organization** | Rarely truly required. | High joinability risk; requires strict justification and governance. |

### Designing mappings

You can generate **random surrogate IDs** and map them in a temporary table inside the trusted zone:

~~~text
trusted_customer_ref  ->  generated_test_customer_ref
trusted_booking_ref   ->  generated_test_booking_ref
trusted_ticket_ref    ->  generated_test_ticket_ref
~~~

When a customer record has three bookings, all three booking rows reference that customer's **`generated_test_customer_ref`**. **Never export both sides of the mapping to the test DB**; a mapping file can re-identify the entire dataset.

### Why plain hashing is not a universal solution

Directly hashing **emails, phones, or national IDs** produces dictionary-searchable outputs because inputs have limited structure/entropy. Keyed HMAC reduces certain risks when outsiders lack the key, yet:

- Stable outputs still **link records** within the same scope.
- Keys must be isolated from application test runners, logs, and CI artifacts.
- Outputs are unsafe if **other source attributes** remain exposed.
- Truncated HMACs require analyzing **collision probability, formatting, input normalization, and namespaces**.
- Never treat stable pseudonyms as anonymization certificates.

### Do not create “determinism” with hardcoded secret seeds in repos

A seed or mapping key hardcoded in source code lets anyone regenerate tokens from candidate lists. If the goal is simply **repeatable synthetic fixtures**, use a **public seeded Faker-style generator with no PII source**; if production-derived data requires tokenization, keep the **secret key/vault in the trusted zone** under a dedicated role.

## 11. Referential integrity: preserve relations, not identities

A masked dataset can be **syntactically valid yet semantically broken** if customers and orders get mismatched IDs. Relationships needed for testing must be treated as a **graph**, not isolated strings.

~~~mermaid
flowchart TD
    C[("customer: source customer_ref")] --> B[("booking: source booking_ref")]
    B --> P[("payment status / sandbox token")]
    B --> T[("support ticket")]
    C -. "scoped surrogate map" .-> CM[("test customer_ref")]
    B -. "scoped surrogate map" .-> BM[("test booking_ref")]
    CM --> BT[("masked bookings")]
    BM --> BT
    BT --> PT[("synthetic payment states")]
    BT --> TT[("redacted/synthetic tickets")]
~~~

### Common constraints

1. **PK uniqueness:** generated surrogates do not collide within a table/tenant scope.
2. **FK integrity:** every child references a transformed parent.
3. **Composite keys:** combinations like `tenant_ref + natural_ref` must remap uniformly without tenant collisions.
4. **Many-to-many:** join tables require mapping both sides and distinct pairs.
5. **Polymorphic references:** `resource_type + resource_id` must map according to type.
6. **External/event refs:** opaque IDs in events, caches, and search must share mappings or be dropped.
7. **Business uniqueness rules:** email unique per tenant vs. system-wide, matching actual constraints.
8. **Sequences:** order status transitions must remain valid for tests.
9. **Financial consistency:** line amounts, taxes, refunds, and grand totals must reconcile if tested.
10. **Temporal integrity:** `created_at ≤ updated_at`; appointment/paid/cancel events follow meaningful order.

### Consistent mapping alone is not safe enough

Keeping **exact dates, rare locations, and highly unusual amounts** intact allows linking a booking sequence back to a real person via public information. Referential integrity is a **utility** requirement, not a substitute for **linkability** risk assessment. You may need to **coarsen data, re-synthesize rare records, or switch to a synthetic baseline** when patterns are overly distinctive.

## 12. Uniqueness, validation, and format consistency

Masking can accidentally turn every email into **`test@example.invalid`**, breaking UNIQUE constraints or corrupting duplicate detection tests. Likewise, wiping phone numbers completely can break format validation under test.

### Design rules

| Constraint | Approach | Anti-pattern |
| --- | --- | --- |
| **UNIQUE email** | `user-<generated-id>@example.invalid`, no actual delivery. | Every row sharing one email or using a deliverable domain. |
| **Nullable contact** | Preserve null/non-null categories if tested; synthetic content when non-null. | Converting all NULLs to non-NULL and losing null-handling tests. |
| **Regex/format validation** | Test-only namespaces or synthetic values passing checkers with safety guards. | Random phone numbers accidentally belonging to real users. |
| **Length/truncation** | Boundary fixtures with schema-guided lengths/bins. | Replacing with short constants and losing overflow tests. |
| **Case and diacritics** | Synthetic multilingual names, Unicode test cases. | Stripping everything to ASCII and hiding encoding bugs. |
| **Unique per tenant** | Scoped remapping with collision testing. | Stable global IDs enabling cross-tenant joins. |
| **Index selectivity** | Controlled distributions if performance tests require them. | Masking everything to constants and skewing query plans. |
| **CHECK constraints** | Preserve valid enum/domain semantics or generate separate invalid fixtures. | Masking produces uninsertable rows and swallows errors. |

### Test emails

Addresses ending in **`example.invalid`** are illustrative addresses in a special-use reserved namespace, not real customer inboxes; still **disable outbound mail** and configure a safe email sink. A test environment can use a **mail catcher/no-egress**, never relying solely on fake domains to prevent side effects.

### Phones and addresses

If the system requires **E.164/geo-validated phones/addresses** for tests, use **verified non-routable country-specific fixtures/number ranges** or mock validation/integrations. Never generate plausible-looking numbers and assume they belong to nobody. For delivery/routing tests, use **fake sandbox addresses with shipping blocked**.

## 13. Masking timestamps without breaking business order

Timestamps are frequent **quasi-identifiers**: an appointment at an unusual moment can identify someone even with fake contacts. Yet randomizing each column independently breaks SLA and lifecycle tests.

### Approach

1. Identify **what time properties the test needs**: date, time window, sequence, timezone, SLA deadline.
2. **Shift or generate timestamps per entity/session**; linked timestamps share the same offset when preserving relative intervals.
3. Preserve **event ordering** and durations when that is a test objective.
4. If exact timestamps are unneeded, **bucket by day/week/month** or use a synthetic calendar.
5. Test **timezone offsets, daylight-saving transitions, leap days, and month ends** in dedicated fixtures rather than relying on production luck.
6. After shifting, re-verify **`NOT NULL`, `created ≤ updated`, `payment ≤ refund`, `placed ≤ cancelled`**, and business rules.
7. Build dedicated boundary scenarios for leap years/DST rather than depending on random production samples.

### Example

~~~text
Source:
booking.created_at         = T0
booking.appointment_time   = T0 + 4 days
booking.cancelled_at       = T0 + 2 days

Test (entity-level offset +35 days):
booking.created_at         = T0 + 35 days
booking.appointment_time   = T0 + 39 days
booking.cancelled_at       = T0 + 37 days
~~~

All offsets are generated in the secure zone; do not store the **`T0`/offset mapping** in the test DB unless required. Shifting dates can skew **day-of-week, seasonality, and holidays**, so measure utility against the test task.

### Do not simply add 365 days to every row

Preserving relative dates alongside rare locations/services still allows structural linking against real schedules. A uniform offset is easily deduced if an attacker knows a few original pairs. This is **pseudonymization of timestamps**, not proof of anonymization.

## 14. Preserving distributions and utility for performance tests

Performance testing needs **row counts, cardinality, selectivity, join depth, size distributions, skew, null rates, and hot keys**, without necessarily needing exact real values.

| Property | Why needed | How to reduce privacy exposure |
| --- | --- | --- |
| **Record count** | CPU/I/O/sizing, query throughput. | Generate synthetic records to required scale. |
| **Cardinality** | Indexes, query plans, join strategies. | Synthetic unique keys with matching distributions. |
| **Skew** | Hot tenants, hotspot contention. | Generated Pareto-like sizes without repeating exact rare customers. |
| **Null percentage** | Validation and query selectivity. | Synthetic null patterns. |
| **Date seasonality** | Scheduling/aggregation/load. | Aggregate statistics used to generate synthetic calendars. |
| **String length** | Payloads/serialization/truncation. | Generate lengths by bins without copying real text. |
| **Attachment size** | Storage throughput/network. | Fake binary files containing no real content. |
| **State distribution** | Retry/cancellation/refund workflows. | Preserve approved category ratios with safe synthetic rows. |
| **Rare edge cases** | Error handling. | Craft intentional test scenarios instead of using real outliers. |

### Utility scores and privacy risk must be evaluated together

A masked dataset keeping **all amounts/times/locations** can match production benchmarks closely yet raise linkability. Conversely, a constant-valued dataset is safer yet destroys index selectivity. The solution is **modeling approved statistics at the aggregate level**, **sampling new synthetic records**, and validating against **defined benchmarks**, rather than preserving every original trace.

### Statistical disclosure

Rare statistics can still expose individuals—for example, a single tenant with one massive transaction. Apply **clipping, bucketing, small-cell protection, vetted/proven noise/DP mechanisms**, or deliberately synthetic groups rather than exporting raw outliers labeled “aggregate.”

## 15. Masking structured PII, financial fields, and secrets

### Contact fields

**Full name, email, phone, and address** serve different roles. Names may test Unicode; emails test uniqueness; phones test format validation; addresses test region compatibility. Each field needs its **own transformation and test fixtures**.

### Payment data

Never move **real payment credentials/card data, bank account details, or production payment tokens** to staging. Use **sandbox processors and provider-designated test payment methods/tokens**, isolating credentials/configs from production. When testing refunds/captures, block live endpoints and retain only sufficient **status/amount scenarios**.

### Sessions and authentication

Never copy **password hashes, reset tokens, API keys, OAuth refresh tokens, cookies, MFA seeds, or encryption key material** to test authentication. Create **separate test identities, credentials, and secrets** in a non-prod vault with rotation/TTL and zero shared production trust. Password hashes remain sensitive authentication material; “already hashed” does not make them safe for dev.

### Financial business rules

If tests verify **`invoice total = items + tax - discount`**, randomizing each amount independently breaks consistency. **Generate transaction fixtures** from a fake product price catalog or transform at the transaction level under controls, then recompute derived fields. Do not retain exact rare real financial amounts merely for arithmetic.

### Masking identifiers

A `customer_ref` may seem “opaque,” yet if CRM/support logs and data exports carry the same ID, it enables cross-system linking. Establish **test namespaces/surrogate mappings**, stripping hardcoded production refs from URLs, correlation IDs, and external interfaces.

## 16. Free text, JSON, and hard-to-spot data

Fields such as **`notes`, `issue_description`, `address_line2`, `metadata_json`, and `search_text`** can hold names, phone numbers, card numbers, account IDs, verification codes, trade secrets, or third-party data. Column-name-based detectors routinely miss them.

### Recommended workflow

1. **Classify purpose:** does the test need real free text or just **intent/category/length/language/empty states**?
2. Prefer **synthesizing safe text templates** per task; otherwise **drop**.
3. If real text sources are needed for semantics, process **inside the secure zone with dedicated permissions/approvals**.
4. Scan for **PII + secrets + contextual patterns** using language- and domain-appropriate methods.
5. **Redact actual content**, not merely hide rendering. Insert controlled placeholders where needed.
6. Handle **nested JSON paths, arrays, key names, and value types**.
7. Inspect **URLs, stack traces, SQL, markdown, quoted messages, code snippets, and hidden characters**.
8. Sample-check **false negatives/positives** via authorized reviewers without exporting raw snippets into tickets.
9. Validate schemas/contents post-transform, then **re-scan output artifacts**.
10. If required risk levels cannot be met, **quarantine/reject the source** or use synthetic substitutes.

### JSON example

~~~json
{
  "source_example": {
    "customer_ref": "source-opaque-ref-only-inside-trusted-zone",
    "description": "I want to reschedule; contact number is in the original message",
    "metadata": {
      "source_channel": "web",
      "extra_note": "content not permitted to be shared with testers"
    }
  },
  "safe_test_export": {
    "customer_ref": "test-customer-042",
    "description": "I want to reschedule my simulated appointment.",
    "metadata": {
      "source_channel": "web"
    }
  }
}
~~~

**This is an illustrative structure**, not a log containing real raw data. In production pipelines, **`source_example`** must never be copied into outputs, audits, error logs, or CI artifacts. Publish only **`safe_test_export`** per contract.

### Format-preserving text can retain linkability

Replacing a phone number with `PHONE_1` while leaving **a rare clinic name, specific date, and family relationship** intact still permits identification. If the rare case is unnecessary for testing, synthesize the entire case; if behavior must be preserved, require **risk review, auxiliary data minimization, and restricted environments**.

## 17. File attachments, PDFs, screenshots, images, and audio

Database masking may leave object storage untouched. A support record might only hold `attachment_ref`, yet the underlying file in a restored test bucket still contains invoices, IDs, audio, or video.

| Format | Hidden data and risks | Handling |
| --- | --- | --- |
| **PDF/document** | Text layer, OCR, embedded images, comments, form fields, revisions. | Replace with synthetic files or perform true redaction, then inspect extraction and versions. |
| **Spreadsheet** | Hidden rows/columns/sheets, formulas, cached data, comments, external links. | Generate synthetic workbooks and inspect hidden objects/links. |
| **Image** | Faces, license plates, ID documents, backgrounds, EXIF GPS. | Synthetic images/cropping/redaction; metadata scrubbing and visual QA. |
| **Audio** | Voices, background speech, names, numbers. | Synthetic recordings/transcripts or modality-aware redaction and verification. |
| **Video** | Faces, locations, sequences, subtitles, audio tracks. | Synthetic clips, tracked masks, and inspection across all tracks. |
| **Logs/stack traces** | Request bodies, SQL binds, `Authorization` headers. | Synthetic traces or redacted structured diagnostics. |
| **Archives/backup files** | Nested binaries and multiple versions. | Inventory/decompress only in trusted zones; reject unsupported files. |

### Never use black overlays instead of true PDF redaction

Drawing black rectangles over a page can leave the underlying text layer/OCR intact. **Safety must be verified on the published bytes/content**, not just visual previews. For complex, high-risk files, **synthetic replacement** is usually easier to verify than attempting to preserve real attachments.

### Media QA does not mean bulk OCR processing

Real workflows may apply appropriate tools to detect sensitive regions, yet must disclose **false-negative coverage, detector limitations, and review steps**. This lesson does not process real documents; examples and fixtures should be generated synthetically from the start.

### Testing uploads and downloads

If the objective is testing file size, MIME types, virus scanners, or APIs, generate **fake test artifacts** at target sizes and formats instead of exporting real records. Clear **canary strings** can verify files are test-generated and contain no production data.

## 18. Quasi-identifiers, re-identification, and privacy checks

Quasi-identifiers are fields that do not directly name a person yet can identify one in combination: **exact timestamps, locations, ages/cohorts, rare service combinations, behavioral histories, amounts, job titles, and geography**.

### An example that only looks masked

~~~text
full_name       -> "Test Customer 042"
email           -> "user-042@example.invalid"
phone           -> "TEST-PHONE-042"
appointment_at  -> exact production minute/second
service_type    -> unusually rare service
location_code   -> very small branch
support_note    -> verbatim original text
~~~

The dataset remains identifiable via **`appointment_at + service_type + location_code`** and directly within `support_note`. Changing three direct identifiers is insufficient.

### Assessment steps

1. Identify the **attacker/recipient**: developer with read access to other tables, QA vendor, internal staff, or the public?
2. List plausible **auxiliary information** without assuming the attacker knows everything.
3. Evaluate **uniqueness, small groups, outliers, longitudinal patterns, and graph structures**.
4. Check joinability against **other sources or previously released masked datasets**.
5. Assess **hidden identifiers in text/media** and newly added unclassified fields.
6. Decide to **drop/coarsen/synthesize/restrict audience** against approved risk thresholds.
7. Re-measure **test utility** after privacy transforms—never trade off blindly.
8. Document **residual risk, evidence, reviewer, and assumptions**.

### K-anonymity is not a blanket guarantee

Techniques like **k-anonymity, l-diversity, and t-closeness** can aid certain dataset releases, yet depend on quasi-identifiers, external data, and recipient usage. No universal *k* value proves a masked dataset is safe against every **membership inference, differencing, or identity linkage** attack.

### Privacy-enhancing technologies do not replace authorization to use data

DP statistics, synthetic generators, and HMAC reduce risk within defined bounds, yet **do not grant permission to use source data for testing**, remove retention duties, or ensure raw copies disappeared. Any DP claim must specify **unit, epsilon/delta, accounting, composition, and utility**—never add random noise and call it DP.

## 19. Conditions permitting production-derived data for testing

**Data residing in production is not automatically eligible for reuse across all environments.** Decisions must consider **processing purposes, subjects, retention, data protection policies, vendor contracts, regions, and specific needs**. Never assume every case shares the same legal basis or a single global consent flag.

### Pre-extraction decision checklist

| Question | Meaning |
| --- | --- |
| **Test objective?** | Why are synthetic fixtures insufficient; which records/distributions are needed? |
| **Source purpose compatibility?** | Is dev/test reuse within permitted scope or formally reviewed? |
| **Scope/tenant?** | Which tenants, subjects, and rows may be included? |
| **Current eligibility?** | Do deletions, expirations, opt-outs/processing changes, or legal holds restrict use? |
| **Sensitive fields?** | Direct identifiers, secrets, special categories, employee/child/third-party data? |
| **Destination?** | Which CI, QA, vendor, local dev, region/account? |
| **Data handlers?** | Who reads raw inside the secure zone vs. masked output only? |
| **Masking proof?** | Expected field allowlists, classifier tests, quality/linkability metrics? |
| **Lifetime?** | Purpose-bound TTL, copy inventory, and deletion methods? |
| **Model/analytics reuse?** | Can the masked test set train AI or be re-exported? Default: no. |

### Legal holds do not grant testing permission

A record retained to satisfy an obligation may not be reused as a fixture or training sample. Separate **retention authority** from **test processing eligibility**; a hold does not mean `allowed_for_all_purposes`.

### Current eligibility and stale snapshots

If a dataset is built from an older snapshot while **a source record is deleted/revoked during build or before next use**, enforce **current deletion watermarks, dataset invalidation, and rebuild/release gates**. Never assume approval for a 6-month-old dump lasts indefinitely.

## 20. Auditable end-to-end implementation steps

### Step 1: Define the test plan

Specify **test scenarios, coverage/risks, required fields, record counts, relationships, time distributions, and users/recipients**. Choose synthetic first; request production-derived data only with concrete justification.

### Step 2: Approve scope and map sources

The data owner confirms **row/tenant/time constraints, classification, conditions, and retention**; security/privacy owners review **regions, partners, trust boundaries, and current deletions/holds**; the test owner states utility needs.

### Step 3: Freeze the contract and version

Create a **manifest** capturing source schema version, field allowlist, transformation version, reference-map scope, expected test properties, owner, expiry, destination, and review evidence.

### Step 4: Minimal extraction in the secure zone

Execute **projection-at-source**, verified tenant/row eligibility, and bounded time windows/limits. Never **`SELECT *`** into unauthorized staging CSVs, log raw query binds, or allow jobs to specify arbitrary source DBs and destination URLs.

### Step 5: Generate surrogates and transform in order

Map **tenants/customers/bookings** inside the trusted zone, propagate relationships, shift/generate dates, synthesize contacts/attachments, and strip secrets/raw notes. Resolve uniqueness collisions prior to publishing.

### Step 6: Validate schema and business rules

Test **PK/FK, enums, null ratios, uniqueness, ordering, amount arithmetic, expected class distributions, and test coverage**. Perform data-quality checks without logging raw rejected rows in general logs.

### Step 7: Validate privacy and lineage

Scan **current outputs**, metadata, file attachments, and pipeline logs; test fake PII/secret markers; assess quasi-identifiers, low-frequency cohorts, and stable cross-snapshot linkage. Record **scoped review outcomes**—never claim “100% PII-free” when detectors have false negatives.

### Step 8: Conditional release

Publish only **versioned masked outputs** to approved destinations with **dataset classification, owner, TTL, and external egress denial**. Never publish source↔test mappings or secret keys.

### Step 9: Control test execution

Disable **notifications, live payments, live SMS/calls, production callbacks/webhooks, and outbound marketing**; configure sandbox endpoints and verify CI artifact/log retention. Prevent dev tests from hitting real services merely because emails are fake.

### Step 10: Evidence-backed retention and cleanup

Track **staging copies, test DBs, files, caches, brokers, snapshots, backups, and downloaded copies**, enforcing scheduled cleanup/expiry. Upon incidents or DSAR/deletion impacts, use **lineage** to locate affected dataset versions and handle per target.

## 21. YAML data contract and masking policy

Policy-as-data example for a booking system's integration environment. Identifiers and environments are **fictional**; this is a governance contract, not an out-of-the-box executable masking engine.

~~~yaml
policy_id: purpose_scoped_masked_test_data
policy_version: 5
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Development and testing
topic: Masked test data
default_decision: deny
owners:
  source_data: booking_data_owner
  test_purpose: booking_qa_owner
  security: data_protection_security
  privacy: processing_governance_owner
  platform: test_data_platform_owner
purpose:
  ref: booking_lifecycle_integration_tests
  approved_test_types:
    - booking_create_cancel_refund_simulation
    - booking_status_integration
  prohibited_uses:
    - production_email_sms_or_calls
    - real_payment_or_fulfillment
    - unrelated_customer_profiling
    - unapproved_foundation_model_training
source:
  asset_refs:
    - booking_appointments
    - booking_customers
  tenant_scope: from_verified_approved_scope
  time_window: reviewed_bounded_window
  require_current_processing_eligibility: true
  deny_deleted_or_expired_for_test_purpose: true
  legal_hold_not_equivalent_to_training_or_test_permission: true
  no_select_star: true
  no_raw_source_export_outside_secure_zone: true
data_contract:
  default_unknown_field_action: reject
  required_fields:
    - tenant_ref
    - booking_ref
    - customer_ref
    - appointment_time
    - appointment_status
    - service_type
  derived_fields:
    - synthetic_customer_email
    - synthetic_booking_reference
  excluded_fields:
    - production_auth_token
    - real_payment_credentials
    - support_note_raw
    - direct_phone
    - home_address
  relationship_rules:
    - remap_primary_and_foreign_keys_consistently
    - preserve_required_booking_lifecycle
    - deny_cross_tenant_relationship
  transforms:
    tenant_ref: scoped_generated_surrogate
    booking_ref: generated_surrogate_with_mapping
    customer_ref: generated_surrogate_with_mapping
    email: unique_example_invalid_domain
    phone: omit_or_explicit_nonroutable_fixture
    appointment_time: bounded_entity_consistent_time_shift
    free_text: drop_or_synthetic_scenario
    attachment: synthetic_replacement_only
    payment: sandbox_status_and_token_only
  constraints:
    - validate_primary_and_foreign_keys
    - validate_unique_email_per_scope
    - preserve_required_null_and_state_distributions
    - validate_time_order_and_transition
    - reject_secrets_and_unknown_personal_fields
release:
  secure_transform_zone_ref: approved_masking_environment
  destination_ref: qa-isolated-sandbox
  verified_workload_refs:
    - trusted_masked_data_job
  allowed_data_categories:
    - approved_synthetic_contact
    - approved_test_booking_state
  exclude_source_to_test_mapping_from_release: true
  no_external_side_effects: true
  no_production_callbacks: true
  prohibit_unknown_egress: true
  require_test_output_scan: true
  require_utility_and_privacy_review: true
storage:
  staging_retention_ref: secure_ephemeral_staging_schedule
  test_dataset_retention_ref: approved_qa_dataset_schedule
  ci_artifacts_retention_ref: approved_ci_artifact_schedule
  backup_retention_ref: approved_nonprod_backup_schedule
  encrypt_with_nonprod_scoped_keys: true
deletion:
  record_source_dataset_lineage_with_restricted_refs: true
  recheck_current_deletion_watermark: true
  quarantine_stale_or_invalidated_dataset: true
  protect_against_restore_resurrection: true
  track_per_copy_cleanup_outcomes: true
assurance:
  use_synthetic_pii_secret_canaries: true
  reject_unknown_sensitive_content_or_file: true
  verify_relational_integrity: true
  assess_quasi_identifier_risk: true
  protect_mapping_vault_and_revoke_after_job: true
  report_detector_limitations_and_known_unknowns: true
review_triggers:
  - new_source_field_or_sensitive_label
  - new_test_use_case_or_external_vendor
  - new_data_destination_or_region
  - source_processing_or_deletion_change
  - mapping_scope_or_key_change
  - privacy_scan_failure_or_integrity_failure
  - production_integration_accident
  - backup_restore_or_incident
~~~

### Policy files do not enforce themselves

If a Java job still runs **`SELECT *`** or a backup script copies raw buckets, this YAML is mere documentation. You need **database privileges, source-side projection, transformation versioning, CI publish gates, egress controls, artifact scans, and deletion workflows**. Variables like **`tenant_scope`, `recipient`, and `purpose`** must resolve from trusted systems, never from caller-checked checkboxes.

## 22. JSON manifest: masked test dataset version

A released dataset should carry **metadata sufficient to verify provenance**, without containing any source-to-test identity mapping or real sample PII.

~~~json
{
  "schema": "MaskedTestDatasetManifest:v3",
  "dataset_version_ref": "booking-qa-masked-demo-v7",
  "purpose_ref": "booking_lifecycle_integration_tests",
  "source_assets": [
    "booking_appointments",
    "booking_customers"
  ],
  "source_schema_version_ref": "booking-schema-demo-v12",
  "source_eligibility_snapshot_ref": "eligibility-demo-20261130",
  "masking_policy_ref": "purpose_scoped_masked_test_data:v5",
  "transformation_code_ref": "approved-masking-job-demo-v8",
  "destination_ref": "qa-isolated-sandbox",
  "classification": "Confidential-derived-test-data",
  "record_count": 2400,
  "field_contract_check": "PASS",
  "relational_integrity_check": "PASS",
  "privacy_scan": {
    "state": "REVIEWED",
    "test_fixture_ref": "synthetic-canaries-demo-v2",
    "residual_risk_review_ref": "review-demo-077",
    "known_limitations": [
      "automated_detector_cannot_prove_zero_reidentification"
    ]
  },
  "source_to_test_identity_map_included": false,
  "live_notifications_enabled": false,
  "live_payment_enabled": false,
  "retention_ref": "approved_qa_dataset_schedule",
  "copy_inventory_ref": "qa-dataset-copies-demo-v7",
  "created_at": "2026-11-30T09:00:00Z",
  "release_evidence_ref": "masked-release-review-demo-077"
}
~~~

### Metadata still requires protection

A manifest can disclose **table names, record counts, business purposes, and dataset locations**. Manifest classification and read permissions must be governed, especially in multi-tenant systems or sensitive internal projects.

### Release status differs from test evidence

**`field_contract_check=PASS`** means checked fields match the schema; **`privacy_scan=REVIEWED`** means checks were reviewed under documented methods and limitations, not absolute proof that zero identifying information remains. Never collapse these results into an automatic **`anonymous=true`** flag.

## 23. PostgreSQL SQL: source-side selection and row eligibility

Example using **PostgreSQL-like SQL** on a fictional schema consisting of **`booking_customers`**, **`booking_appointments`**, and **`processing_eligibility`**. Executed inside the **trusted transform zone** under a properly scoped role; queries must never hit the QA database prior to transformation and verification.

~~~sql
-- PostgreSQL-like SQL architectural example; adapt to real schema and IAM.
-- Required parameters are supplied by the verified backend.
WITH eligible_customers AS (
    SELECT c.tenant_ref, c.customer_ref
    FROM booking_customers AS c
    JOIN processing_eligibility AS e
      ON e.tenant_ref = c.tenant_ref
     AND e.customer_ref = c.customer_ref
     AND e.purpose_ref = :approved_test_purpose
    WHERE c.tenant_ref = :verified_tenant_ref
      AND c.deleted_at IS NULL
      AND e.allowed = TRUE
      AND e.valid_from <= :trusted_now
      AND (e.valid_until IS NULL OR e.valid_until > :trusted_now)
      AND NOT EXISTS (
          SELECT 1
          FROM deletion_decisions AS d
          WHERE d.tenant_ref = c.tenant_ref
            AND d.customer_ref = c.customer_ref
            AND d.purpose_ref = :approved_test_purpose
            AND d.prohibits_current_use = TRUE
      )
)
SELECT
    a.tenant_ref,
    a.booking_ref,
    a.customer_ref,
    a.appointment_status,
    a.appointment_time,
    a.service_type
FROM booking_appointments AS a
JOIN eligible_customers AS ec
  ON ec.tenant_ref = a.tenant_ref
 AND ec.customer_ref = a.customer_ref
WHERE a.appointment_time >= :approved_start
  AND a.appointment_time < :approved_end
  AND a.deleted_at IS NULL
ORDER BY a.tenant_ref, a.booking_ref
LIMIT :reviewed_max_rows;
~~~

**No `email`, `phone`, `address`, `support_note`, or `payment_reference` appears in the `SELECT`.** If a test checks email uniqueness, generate **synthetic emails** inside the transform zone instead of extracting original emails. The FK `customer_ref` here is **used strictly within the trusted zone** to build mappings and joins, never published.

### `LIMIT` does not replace tenant authorization

`LIMIT 1000` provides no safety when queries omit tenant/purpose filters. **Source-side projection, current eligibility, owner-approved time/row scopes, and least-privilege DB roles** are separate controls; `LIMIT` bounds volume without conferring permission to use records.

### Snapshot consistency

If a customer is deleted or processing rights change while a job builds, data becomes stale. Enforce **transaction/snapshot semantics, extraction cutoffs, deletion watermarks, and release-time rechecks** per SLA/risk. A query valid at job start does not ensure the dataset remains eligible hours later after transformation.

## 24. SQL: remapping PK/FKs in the trusted zone

Rather than hashing `customer_ref` directly, generate **random surrogate IDs in a job-scoped temporary table** and apply the mapping across parents and children. The example below produces sample data solely to illustrate consistency; it cannot execute standalone without real schemas/permissions and is not a complete production publishing workflow.

~~~sql
BEGIN;

-- Source extraction must already have passed verified purpose/tenant gates.
-- This temporary map contains original IDs, so it remains protected
-- inside the trusted transform session, never exported to QA.
CREATE TEMP TABLE customer_surrogate_map
ON COMMIT DROP AS
SELECT
    c.tenant_ref AS source_tenant_ref,
    c.customer_ref AS source_customer_ref,
    gen_random_uuid() AS test_customer_ref,
    ROW_NUMBER() OVER (
        PARTITION BY c.tenant_ref ORDER BY c.customer_ref
    ) AS ordinal_in_tenant
FROM booking_customers AS c
WHERE c.tenant_ref = :verified_tenant_ref
  AND c.deleted_at IS NULL
  AND EXISTS (
      SELECT 1
      FROM processing_eligibility AS e
      WHERE e.tenant_ref = c.tenant_ref
        AND e.customer_ref = c.customer_ref
        AND e.purpose_ref = :approved_test_purpose
        AND e.allowed = TRUE
        AND e.valid_from <= :trusted_now
        AND (e.valid_until IS NULL OR e.valid_until > :trusted_now)
  );

CREATE UNIQUE INDEX customer_map_by_source
    ON customer_surrogate_map(source_tenant_ref, source_customer_ref);
CREATE UNIQUE INDEX customer_map_by_surrogate
    ON customer_surrogate_map(test_customer_ref);

-- Create safe, generated values. Do not ship source IDs.
CREATE TEMP TABLE prepared_test_customers
ON COMMIT DROP AS
SELECT
    m.test_customer_ref,
    'test-tenant-demo'::TEXT AS test_tenant_ref,
    'Test Customer ' || m.ordinal_in_tenant AS display_name,
    'user-' || m.ordinal_in_tenant ||
        '@example.invalid' AS email
FROM customer_surrogate_map AS m;

-- Children reuse exactly the same protected map for FK integrity.
CREATE TEMP TABLE prepared_test_bookings
ON COMMIT DROP AS
SELECT
    gen_random_uuid() AS test_booking_ref,
    m.test_customer_ref,
    'test-tenant-demo'::TEXT AS test_tenant_ref,
    a.appointment_status,
    a.service_type,
    a.appointment_time + INTERVAL '35 days' AS test_appointment_time
FROM booking_appointments AS a
JOIN customer_surrogate_map AS m
  ON m.source_tenant_ref = a.tenant_ref
 AND m.source_customer_ref = a.customer_ref
WHERE a.tenant_ref = :verified_tenant_ref
  AND a.deleted_at IS NULL
  AND a.appointment_time >= :approved_start
  AND a.appointment_time < :approved_end;

-- Demonstrate referential integrity within this protected session.
SELECT COUNT(*) AS orphan_count
FROM prepared_test_bookings AS b
LEFT JOIN prepared_test_customers AS c
  ON c.test_customer_ref = b.test_customer_ref
WHERE c.test_customer_ref IS NULL;

-- Real implementation validates and exports only approved prepared tables,
-- never SELECT * from the source or export customer_surrogate_map.

COMMIT;
~~~

### Important limitations of the illustrative SQL

1. **Incomplete eligibility in map creation:** production must apply full **current deletion, hold/purpose/tenant/time filters** matching step 23, unify parent/child selection, and revalidate at release.
2. **`gen_random_uuid()`** may require specific engine versions or extensions; verify supported database capabilities.
3. **`ROW_NUMBER` over source ID** generates demo emails and shifts when cohorts change; consistency here holds **within a single run**, not deterministically across snapshots.
4. **A single constant `test_tenant_ref`** only illustrates **one tenant scope**. Multi-tenant QA needs **distinct tenant surrogate mappings** so data, FKs, and access scopes never mix.
5. **Email strings** can collide if multiple sources/cohorts merge; production releases must verify UNIQUE per policy and include namespaces/versions where needed.
6. **Shifting all dates by +35 days** is purely structural. It can reveal patterns or break timezones/month-ends; apply domain-aware shifting or generation.
7. **TEMP tables still hold source references**; enforce DB privileges, isolated sessions, temp-file encryption/swap controls, and failure teardown. Never assume unrecoverability solely from `ON COMMIT DROP`.
8. **`CREATE TEMP TABLE AS SELECT`** does not inherit production FK/CHECK constraints. Validate pre-release and recreate constraints needed for testing.
9. **Never copy raw transaction tables outside the secure zone.** After validation, publish approved fields to the dataset store with destination guards and manifests—not whole database session snapshots.
10. **SQL does not prevent downstream side effects.** QA runtimes still require notification/payment/egress restrictions.

### Why not use `HMAC(email)` in test tables?

If the goal is merely testing **email validation/uniqueness**, fresh synthetic emails with no link to original records are far better. HMAC applies when a justified real link is needed, yet still demands key management and re-identification review; avoid unnecessarily turning every email into a stable pseudonymous ID.

## 25. Java/Spring Boot: admission and release gates for masked datasets

A Spring Boot backend can orchestrate test data jobs using **verified workload identity, purpose, approved sources/destinations, and contract versions**. Never allow callers to arbitrarily pick **database JDBC URLs, S3 buckets, out-of-scope tenants, or disable PII checks**.

### Public API DTOs carry no real data

~~~java
package com.example.testdata;

public record CreateMaskedDatasetRequest(
    String approvedPurposeRef,
    String approvedDatasetProfileRef
) {}

public record MaskedDatasetJobReceipt(
    String jobRef,
    String state,
    String safeCorrelationRef
) {}
~~~

No **raw row payloads, customer emails, environment secrets, arbitrary export paths, or `approved=true` flags** appear in the request. Those attributes must be **resolved or rejected** server-side against verified permissions.

### Illustrative service orchestration

~~~java
package com.example.testdata;

import org.springframework.stereotype.Service;

@Service
public class MaskedTestDataJobService {

    private final TestDataPolicy policy;
    private final ApprovedTestProfileRegistry profiles;
    private final CurrentDataEligibility eligibility;
    private final ProtectedMaskingJobScheduler scheduler;
    private final SafeAuditWriter audit;

    public MaskedTestDataJobService(
        TestDataPolicy policy,
        ApprovedTestProfileRegistry profiles,
        CurrentDataEligibility eligibility,
        ProtectedMaskingJobScheduler scheduler,
        SafeAuditWriter audit
    ) {
        this.policy = policy;
        this.profiles = profiles;
        this.eligibility = eligibility;
        this.scheduler = scheduler;
        this.audit = audit;
    }

    public MaskedDatasetJobReceipt enqueue(
        TrustedWorkloadActor actor,
        CreateMaskedDatasetRequest request
    ) {
        VerifiedTestPurpose scope =
            policy.requireCurrentPurposeAndActor(actor, request);

        ApprovedTestDatasetProfile profile =
            profiles.requireCurrentApprovedProfile(
                scope, request.approvedDatasetProfileRef()
            );

        eligibility.requireCurrentSourceAndDeletionState(
            scope, profile
        );

        policy.requireApprovedDestinationAndDataClasses(
            scope, profile
        );

        // Queue a scoped opaque reference, not the raw production dataset.
        MaskedDatasetJobReceipt receipt =
            scheduler.enqueueScopedJob(scope, profile);

        audit.recordSafeEvent(
            scope, receipt.jobRef(), "MASKED_DATASET_JOB_QUEUED"
        );
        return receipt;
    }
}
~~~

**Does not compile standalone:** `TestDataPolicy`, `ApprovedTestProfileRegistry`, `CurrentDataEligibility`, `ProtectedMaskingJobScheduler`, `SafeAuditWriter`, `TrustedWorkloadActor`, `VerifiedTestPurpose`, and `ApprovedTestDatasetProfile` are abstractions requiring implementation. You need concrete **authentication, authorization, policy sources, idempotency, durable job state, secure worker execution, safe auditing, retention/teardown, and error handling**.

### Revalidate when the worker executes

A job queued at 10:00 may execute at 10:20 after **source deletion decisions, tenant permissions, or recipient approvals change**. Workers must **recheck current eligibility and scope** using **immutable approved profiles + validity windows**, rather than executing merely because the initial request was admitted.

### Clear event states

~~~text
REQUESTED
  -> AUTHORIZED_FOR_SCOPED_EXTRACTION
  -> EXTRACTING_IN_TRUSTED_ZONE
  -> MASKING
  -> PRIVACY_AND_UTILITY_VALIDATING
  -> RELEASE_APPROVED or QUARANTINED
  -> PUBLISHED_TO_APPROVED_DESTINATION
  -> EXPIRED / CLEANED / RETAINED_UNDER_VALID_HOLD
~~~

**`QUEUED` or `MASKING_COMPLETE` does not mean `PUBLISHED`/`SAFE`.** Failed stages need explicit states, owners, and cleanup; reports must never roll failures into success simply because an intermediate step returned HTTP 200.

## 26. Pipeline validation: when may data leave the secure zone?

**Release gates** should enforce at least four independent condition groups:

| Gate | Conditions | Evidence |
| --- | --- | --- |
| **Governance** | Current purpose, source rights, tenant/field/row/time scope, and recipient. | Approved contract, eligibility/deletion watermark, IAM decision. |
| **Privacy** | Direct IDs/secrets stripped, free text/media handled, quasi-identifiers reviewed. | Synthetic marker tests, content scans, risk reviews, residual gaps. |
| **Data quality** | PK/FK/UNIQUE/CHECK, states, temporal ordering, and distributions match target. | Referential and domain tests, utility reports. |
| **Operational safety** | No live emails/SMS/payments/webhooks; nonprod IAM/TTL/network ready. | Configuration/egress verification, dataset manifest/copy inventory. |

### Do not use a single Boolean “safe”

A dataset with **`RELATIONAL_PASS`** yet **`PII_SCAN_FAIL`** cannot be released; a dataset passing privacy gates yet with **broken FKs** must not be sent to integration tests. Track **per-gate outcomes**, reviewers, and time-bounded approved exceptions. Never allow admins to bypass privacy gates with an unverified flag.

### Distinguish detection from assurance

A regex failing to spot a real email does not prove a file is anonymous. Validation requires **pattern scanners + classification coverage + targeted manual review for high-risk cases + linkability assessment + output inventory**, explicitly recording detector coverage and false-negative limitations.

### Inspect privacy without displaying raw data

Pipelines can report **field paths, policy codes, count bands, types, detector versions, and safe artifact refs**; raw values stay inside quarantined restricted evidence if truly needed for analysis. Reviewers do not get default access to full production rows whenever a pattern check fails.

## 27. CI/CD, test runners, and test data

CI pipelines routinely handle **artifacts, build logs, environment variables, caches, runner disks, and logs shipped to third-party SaaS**. Masked datasets can spread beyond intended boundaries if build configs are misconfigured.

### Secure CI model

1. **Unit tests:** small synthetic fixtures with deterministic seeds independent of source data.
2. **Integration tests:** generated relational fixtures or released masked versions with TTLs.
3. **Contract tests:** synthetic outbound API payloads, field allowlists, and schema drift detection.
4. **Performance tests:** generated high-volume data matching reviewed/approved aggregate distributions.
5. **Security tests:** synthetic PII/secret canaries and negative authorization, zero production credentials.
6. **DR tests:** planned backups/snapshots with isolation, masking-before-sharing, or synthetic DR fixtures.
7. **Manual QA:** read data solely per approved profile, no arbitrary CSV exports.
8. **External vendor QA:** prefer synthetic; if masked production-derived, require contract/recipient and residual risk reviews.

### Runner controls

| Item | Measure |
| --- | --- |
| **Artifact upload** | Allowlist file types/names; block raw dumps, source mappings, and secret files. |
| **Build/test logs** | Never print SQL binds, exception payloads containing PII, or fake marker regressions. |
| **Runner storage** | Ephemeral workspaces, encrypted disks per risk, post-job cleanup. |
| **Cache** | Separate dependency caches from data caches; never cache masked exports indefinitely. |
| **Credentials** | Test-only vaults, no production tokens, short-lived workload identities. |
| **Outbound network** | Deny-by-default; allow only mock/sandbox services. |
| **Pull requests from untrusted forks** | Never expose sensitive datasets/secrets to untrusted code. |
| **Test reports** | Safe IDs/counts, redacted screenshots, report retention. |
| **Chat/issue integration** | Prevent auto-attaching database rows to build failure tickets. |

### A synthetic seed is not a secret

A deterministic seed for **purely generated** data can be committed for reproducibility. However, **seeds used to transform/encrypt production data** or token vault secrets must never be treated as public fixtures. Distinguish the two so sensitive keys never enter repositories.

### Pull requests and untrusted code

A pipeline running code from an untrusted PR can **print the entire dataset to logs or exfiltrate it over the network** if mounted. For untrusted contributors, enforce a **synthetic-only test profile** without mounting masked production-derived data or source mapping/key vaults.

## 28. Preventing side effects to real people or production systems

Data masking does not alter where the app points if configured for **live SMTP, SMS gateways, payment services, webhook endpoints, fulfillment providers, or production SaaS CRMs**. A test calling create/confirm can send external traffic even with fake contacts or insensitive statuses.

| Integration | Safe test behavior | Verification |
| --- | --- | --- |
| **Email** | Mail catcher/sandbox, no public SMTP egress. | Zero messages reach real inboxes, even on error retries. |
| **SMS/phone** | Mock/sandbox provider or fully disabled. | Zero live calls or real charges generated. |
| **Payment** | Sandbox keys/tokens/methods, live endpoints blocked. | No real charges/refunds or production ledger writes. |
| **Shipping/fulfillment** | Mock dispatch, test namespace. | No real delivery orders created. |
| **CRM/marketing** | Test-only tenants and allowlisted recipients. | No inserts into production contacts/audiences. |
| **Push notifications** | Test device tokens or stub providers. | No pushes sent to customer devices. |
| **Webhooks** | Local receivers/approved sandbox endpoints. | No callbacks to real partners; retries/DLQs also scoped. |
| **AI SaaS** | Synthetic/redacted samples, approved test endpoints. | No unapproved inference/training reuse and safe logging. |

### Environment bootstrap checklist

~~~text
environment=qa
production_db_access=false
production_payment_credentials_present=false
live_sms_provider_enabled=false
public_email_delivery_enabled=false
external_webhook_targets=approved_test_allowlist_only
dataset_manifest=approved_and_unexpired
current_deletion_watermark=verified
data_source_credentials=qa_only
~~~

These are **illustrative logical conditions**, not self-enforcing configs. Verify **network policies, IAM, secret mounts, provider account identities, DNS/endpoints, and egress logs**. An environment variable `env=staging` alone does not block production SMTP.

## 29. Non-production IAM, tenant boundaries, and data access

Masked datasets can still carry sensitivity through linkage or origin, so never default to public read access. Access models must distinguish **owners, masking operators, dataset publishers, testers, vendor QA, and cleanup/retention admins**.

| Role | Appropriate permissions | Should not be granted |
| --- | --- | --- |
| **Source data custodian** | Approves scope/rights of raw sources. | Unreviewed bulk release of all fields. |
| **Masking workload** | Temporary scoped raw read/transform inside secure zone. | Arbitrary egress, permanent raw exports, self-modifying policies. |
| **Transformation policy owner** | Manages rules/versions and test plans. | Ability to bypass privacy gates or erase audit trails silently. |
| **Release approver** | Views metadata, privacy/utility results, approves destinations. | Unnecessary reading of full raw sources. |
| **Developer/QA** | Reads approved test datasets/fixtures within scope. | Production source reads, source-to-test mappings, production keys. |
| **Vendor QA** | Time- and contract-bounded task-specific test bundles. | Bulk source dumps or unapproved onward sharing. |
| **Security investigator** | Case-scoped evidence and access logs. | General dataset exports or using data to train unrelated models. |
| **Retention operator** | Expires/decommissions targets per manifests and holds. | Arbitrary unreviewed data erasure. |

### Multi-tenant test datasets

A test environment hosting multiple fake tenants to verify isolation must ensure **test tenant A cannot read tenant B** across APIs and DBs, even when all data is synthetic. This is a **security control test**, never a reason to disable authorization in QA. If a production-derived dataset spans multiple tenants, enforce **separate tenant mappings and boundary tests**, never collapsing every `tenant_ref` into one.

### Mapping vaults require a dedicated role

A **source ID → test ID** table can re-identify data if paired with source access. Keep it inaccessible to testers; enforce restricted reads, access logging, expiration, and key scoping. If future deletion/DSAR tracking is required, retain **protected minimal lineage mappings** per policy without keeping full raw records.

## 30. Retention, cleanup, and copies of masked test data

Masking a dataset does not grant indefinite retention. It may contain information derived from real people and carries ongoing linkage risk, requiring **owners, expirations, locations, backup windows, and deletion verification**.

| Artifact | What data may remain? | Governance needed |
| --- | --- | --- |
| **Raw staging** | Original records, join refs, and free text. | Highly restricted, short duration, destroy post-transformation. |
| **Transformation temp files** | Source ID maps, intermediate raw payloads. | Secure temp volumes, log/swap restrictions, cleanup. |
| **Approved masked dataset** | Synthetic IDs, original patterns/aggregates. | Classification, destination, TTL, re-identification review. |
| **CI workspace/artifacts** | DB dumps, screenshots, failed test JSON. | No raw exports, short retention, cleanup on pass/fail. |
| **Staging database** | Approved dataset + test-generated rows. | Encrypted storage, scoped roles, refresh/expiry. |
| **Caches/search indexes** | Indexed masked/free text, generated events. | Invalidate/delete/TTL; no stale copies on restore. |
| **Event brokers/DLQs** | Replayed messages carrying test payloads. | Environment/topic isolation, retention, and dead-letter cleanup. |
| **SaaS test integrations** | Data sent to CRM/helpdesk/AI providers. | Recipients/regions/contracts, data-use and deletion follow-up. |
| **Backups/snapshots** | Prior dataset versions, possible raw staging. | Independent copy register, restore guards, immutable expiry. |
| **Tester downloads** | CSVs/local DB snapshots. | Restrict where possible; track scope, expiry, and unknown offline copies. |
| **Evidence/lineage registry** | Source references and deletion mappings. | IAM, minimal metadata, retention, audit-of-audit. |

### Pipeline failures must still clean up

If a transform job crashes midway, **TEMP tables, spool/worker disks, partial exports, object versions, or DLQs** may linger. Use **job leases, success/failure cleanup handlers, TTL garbage collection, and reconciliation**; never mark cleanup `PASS` merely because the container process exited.

### Decommissioning and restores

When a test purpose ends, stop **new ingestion/replays**, delete or restrict masked data per retention/holds, clean managed copies, and record per-target outcomes. Before **restoring an older snapshot**, verify the **current deletion ledger, source eligibility/purpose, recipients, revoked credentials, and versions** to avoid resurrecting invalidated datasets.

## 31. DSARs, source deletions, and invalidating masked datasets

Deleting or revoking rights on a source record after creating a masked test version can impact **obligations governing derived data**, depending on residual linkability, rights, retention, and applicable regulations. Do not assume either that every masked dataset must be erased immediately or that none ever need deletion because they are “anonymized.”

### Impact assessment workflow

1. **Validate decision:** source subject/tenant, purpose/action/hold, and effective version.
2. **Trace lineage:** dataset profiles/versions, test environments, exports, mapping vaults, copies.
3. **Determine transformation nature:** synthetic-only, pseudonymous, aggregate, is data still identifiable?
4. **Assess applicability:** rights/processing/retention obligations under real operational scope.
5. **Quarantine affected dataset versions** if ongoing usage rights are unclear.
6. **Rebuild from eligible sources or synthetic fixtures** when needed and appropriate.
7. **Halt stale queued jobs/replays/restores** using revoked versions.
8. **Delete/restrict per target** per current retention/holds; do not recklessly erase required evidence.
9. **Vendor/downstream follow-up** if external sharing occurred.
10. **Report scoped status:** `UPDATED`, `REBUILT`, `DELETED`, `RESTRICTED`, `DEFERRED`, `EXTERNAL_PENDING`, `UNKNOWN`.

### Example of accurate status reporting

~~~text
Dataset qa-v7:
  source_mapping_status: restricted
  impacted_by_source_deletion: true
  current_use: quarantined
  rebuild_status: completed_from_current_eligible_records
  old_staging_copy: deletion_verified
  old_ci_artifact: deletion_verified
  immutable_backup: expiry_pending_with_restore_guard
  offline_export: unknown_and_under_review
~~~

This describes **scoped targets and outcomes**, not proof that every offline copy was erased. If a **valid legal hold** applies, document the restriction separately rather than marking physical purge.

### When should lineage maps be retained?

Some workflows must identify which datasets are affected by source deletions; the mapping itself can be sensitive. Use **restricted opaque refs, policy-bound retention, limited re-identification capability, and access logging**—never retain full permanent source payloads just for lookup convenience.

## 32. Python pseudocode: contract-driven fail-closed pipeline

The pseudocode below illustrates **control-gate ordering**; it is not an executable standalone script and does not require running Python or reading production data in this lesson. Objects **`policy`, `extractor`, `transformer`, `validator`, `registry`, `publisher`, `cleanup`, and `audit`** represent services that must be implemented concretely.

~~~python
def build_masked_test_dataset(request, verified_workload):
    scope = policy.require_current_approved_test_purpose(
        workload=verified_workload,
        profile_ref=request.approved_profile_ref,
    )
    contract = registry.require_current_dataset_contract(
        purpose_ref=scope.purpose_ref,
        profile_ref=scope.profile_ref,
    )
    policy.require_verified_destination_and_tenant(scope, contract)

    # Keep raw or source-linked material inside restricted transformation.
    job = transform_zone.open_isolated_job(
        scope=scope, ttl_ref=contract.staging_ttl_ref
    )
    try:
        source_state = registry.require_current_processing_eligibility(
            source_refs=contract.source_asset_refs,
            tenant_scope=scope.verified_tenant_scope,
        )
        policy.require_current_deletion_watermark(source_state)

        # Never fetch a full source entity and redact on a remote tester.
        scoped_rows = extractor.read_source_side_projection(
            source_refs=contract.source_asset_refs,
            allowed_source_fields=contract.allowed_source_fields,
            verified_row_scope=scope.verified_row_scope,
            approved_time_window=contract.time_window,
            max_rows=contract.max_rows,
        )

        mapping = job.create_scoped_surrogate_mapping(scoped_rows)
        masked = transformer.generate_and_transform(
            scoped_rows,
            mapping=mapping,
            contract=contract,
            redact_unknown_text=True,
            replace_file_attachments=True,
            never_copy_production_secrets=True,
        )

        # No source identifiers or mapping vault are included in masked output.
        masked = transformer.remove_trusted_source_only_fields(
            masked, contract=contract
        )
        privacy = validator.check_privacy_and_schema_contract(
            masked,
            field_allowlist=contract.output_fields,
            secret_and_pii_canary_tests=contract.canary_suite_ref,
        )
        quality = validator.check_referential_and_test_utility(
            masked, contract=contract
        )
        policy.require_gates_pass(privacy, quality)

        # Approval can become stale during a long transform job.
        policy.require_current_deletion_watermark(source_state)
        policy.require_current_destination_approval(scope, contract)
        publisher.require_no_production_egress_or_payment(scope)

        manifest = registry.create_safe_versioned_manifest(
            contract=contract,
            source_lineage_refs=source_state.restricted_refs,
            privacy_results=privacy.safe_metadata,
            quality_results=quality.safe_metadata,
        )
        result = publisher.publish_only_approved_masked_data(
            masked, manifest, scope.approved_destination_ref
        )
        audit.record_safe_metadata_only(result.safe_receipt)
        return result
    except Exception as error:
        # Do not log error.__dict__, source rows or raw sample values.
        audit.record_safe_error_code(
            job.job_ref, safe_errors.classify(error)
        )
        registry.quarantine_any_partial_release(job.job_ref)
        raise
    finally:
        cleanup.reconcile_temporary_staging_and_mappings(job)
~~~

### Why not simply run Faker over production rows?

Fake-data libraries only replace **the fields you pass to them**; if a developer misses nested JSON, exports raw datasets before transforming, or leaves mappings unprotected, privacy failures still occur. Furthermore, Faker does not enforce **tenant isolation, PK/FKs, financial arithmetic, temporal ordering, blocked live integrations, or legal eligibility**. A masking framework requires **field policies + privacy/utility tests + release gating**, not simply looping to overwrite strings.

### Do not print exceptions into raw logs

An exception can carry row data, SQL binds, identifying file paths, or session tokens. **Error classification by code/reason** and restricted forensic access support debugging without copying raw error objects into general logs.

## 33. Validating privacy and data quality simultaneously

Testing only privacy can yield an unusable dataset. Testing only whether apps pass can leave real data exposed. Verify along **two independent dimensions**.

### Privacy / negative-leakage checks

| Check | Expectation | Limitation |
| --- | --- | --- |
| **Approved field schema** | Output contains exact field allowlist; unknown fields rejected. | Values inside an allowed field may still leak unexpected PII. |
| **Direct identifier scan** | No real/raw contact fields per contract. | Detectors have false negatives, encoded values, or context leaks. |
| **Secret canary** | Fake markers absent from unauthorized test DBs/logs/artifacts. | Does not prove absence of other secrets outside test cases. |
| **Source IDs absent** | No `source_ref`, mapping keys, or raw PKs published. | Other auxiliary identifiers may still link records. |
| **Media/text scan** | Files and text generated/masked per policy. | OCR/ASR/computer vision carry limited coverage. |
| **Rare cohort review** | No unacceptable unique combinations within scope. | Depends on auxiliary information and recipient. |
| **Cross-run linkability** | Scope-specific tokens prevent linking the same person across datasets outside purpose. | Non-token attributes may still correlate. |
| **Outbound protection** | No live notifications/payments/production callbacks. | Requires network/provider proof, not just config strings. |
| **Copy cleanup** | Temp/raw/partial copies handled per retention. | Immutable backups/offline copies may remain pending/unknown. |

### Utility / data-quality checks

| Check | Expectation |
| --- | --- |
| **Relational integrity** | Zero orphan FKs across relationships required by tests. |
| **Schema constraints** | PK, UNIQUE, CHECK, NOT NULL, and types valid. |
| **Task scenarios** | Cancel/refund/retry states covered. |
| **Temporal consistency** | Created/updated/cancelled/paid timestamps properly ordered. |
| **Null/empty coverage** | Null distributions sufficient to test boundary cases. |
| **Type/format** | Unicode, length boundaries, dates, decimals, JSON paths compliant. |
| **Load realism** | Cardinality, skew, hot keys, sizes/volumes within approved thresholds. |
| **Repeatability** | Test fixtures carry seed/profile versions without needing raw mappings to reproduce. |
| **Negative scenarios** | Invalid emails/state transitions generated separately with expected failures. |
| **Security invariants** | Tenant isolation, field-level access, and authn/authz remain enabled in QA. |

### Acceptance thresholds vary by workload

A benchmark measuring **99th-percentile latency** on 10 million records has different needs from a form-validation test. Set **acceptance thresholds per objective and threat model**; never rely solely on row counts or a single “masking percentage” score.

### Resolving conflicts between the two goals

If retaining raw ZIP codes + full dates to measure query selectivity creates high linkability in risk reviews, switch to **synthetic cohorts matching approved distributions, region bucketing, or a restricted performance environment**. Never lower privacy requirements when utility drops; involve owners/risk reviewers to adopt alternative testing approaches.

## 34. Operational KPIs for masked test data

| KPI | Meaning | What not to infer |
| --- | --- | --- |
| **Synthetic-first coverage** | Test suites using synthetic-only data where feasible. | All synthetic generators are safe when trained on real data. |
| **Approved profile coverage** | Nonprod datasets carrying purpose/owner/contract version. | Runtime has zero unknown egress or schema drift. |
| **Source-side minimization** | Extract jobs enforcing tested field/row/time allowlists. | Remaining values contain no quasi-IDs. |
| **Unknown field rejection** | Schema drift blocked or reviewed pre-release. | All hidden metadata was detected. |
| **Referential integrity** | FK/PK consistency of outputs. | Zero linkability to real people. |
| **Privacy scan coverage** | Datasets/files/attachments scanned across supported formats. | Scanner has 100% recall. |
| **Unresolved privacy findings** | Quarantined outputs with unaddressed alerts. | Low error counts mean low risk if logs are missing. |
| **Test utility** | Coverage and performance matching test objectives. | Keeping more real data is justified. |
| **No-live-egress validation** | Sandbox integration tests confirm no real dispatch. | All network paths observed when coverage is partial. |
| **Source mapping isolation** | Mappings/keys never leave to nonprod; access reviewed. | A stable surrogate token is definitely anonymous. |
| **Dataset TTL compliance** | Expired approved versions cleaned on schedule. | Backups, CI artifacts, and offline downloads are all gone. |
| **Copy inventory completeness** | Managed data copies have owners/retention/deletion paths. | Zero shadow copies exist outside discovery scope. |
| **Deletion impact resolution** | Datasets affected by source deletions have clear dispositions. | All impact on third-party copies is verified. |
| **Release incident rate** | Incidents of leaked source data or unsafe routing. | “None detected” equals zero incidents when detectors are weak. |

### Sample formulas

~~~text
field_contract_release_compliance =
  approved_outputs_with_exact_expected_schema
  / approved_outputs_examined

scoped_extraction_coverage =
  extraction_jobs_with_tested_current_tenant_row_field_filters
  / production_derived_extraction_jobs_in_scope

masked_dataset_quality_gate_rate =
  examined_datasets_passing_approved_relational_and_utility_tests
  / examined_datasets

masked_copy_lifecycle_coverage =
  discovered_managed_test_data_copies_with_owner_ttl_and_cleanup_method
  / discovered_managed_test_data_copies

source_deletion_reconciliation =
  affected_dataset_versions_with_documented_verified_disposition
  / affected_dataset_versions_discovered_by_lineage
~~~

**Zero denominators** must report **`NOT_APPLICABLE`/`NO_DATA`**, never force 100%. Dashboards must also display **discovery scope, test dates, detector/transform versions, sampled cohorts, unscannable files, pending backup/third-party copies, and known gaps**.

### Dashboards must not store raw records

Reports can include **`dataset_ref`, `policy_ref`, owners, test cases, safe count bands, findings by category, release states, expirations, and `evidence_ref`**. If a specific sample needs inspection, use a **protected secure review workspace**; never place raw PII on shared dashboards.

## 35. Masked test data test matrix

Testing does not stop at verifying **a few emails turned into `example.invalid`**. Test **source access, transformations, output contents, data relationships, linkage risks, release targets, downstream copies, and cleanup**. The scenarios below use synthetic/canary data, never running against production.

| Category | Scenario | Expected result |
| --- | --- | --- |
| **Purpose** | Dataset request lacks test objective/approval. | `DENY` before querying source. |
| **Eligibility** | Subject is no longer eligible for testing. | Row excluded; current deletion state verified. |
| **Legal hold** | Record held for legal case yet barred from fixture use. | Excluded from dataset; hold handled separately. |
| **Wrong tenant** | Workload authorized for A requests B's rows. | Deny / zero source read / zero nonprod export. |
| **Row scope** | Test profile allows only one time window. | Zero rows outside window; query properly bounded. |
| **Unknown column** | Production adds `customer_health_note`. | Schema drift gate fails or excludes field, no auto-copy. |
| **Nested JSON** | Metadata contains fake email/secret in nested object. | Zero leakage into published outputs/logs. |
| **Direct email** | Real source email replaced with test email. | Output lacks original; uniqueness and non-delivery verified. |
| **Phone** | Fake phone resembles unverified live number. | Reject live-routable risk or use approved fixture/mock. |
| **Name/Unicode** | Source name contains diacritics/emoji. | Synthetic Unicode fixtures test app without keeping source names. |
| **DOB/birth date** | Exact date still yields rare age/time combinations. | Coarsen/generate and assess linkability. |
| **Address/geo** | Coarse region yet exact GPS EXIF in file. | Media metadata scrubbed or rejected. |
| **National identifier** | Fake code matches real ID checksum. | Test namespace/invalid/non-routable fixture, review collisions. |
| **Secret leak** | Fake production-looking API key in source. | Zero secrets in outputs/CI/general logs; staged quarantine if found. |
| **Password hash** | Source auth hash copied to test login. | Excluded; separate test identity credentials used. |
| **Payment** | Test booking triggers live payment endpoint. | Network/provider deny, zero real charges. |
| **FK integrity** | Bookings reference remapped customer. | Zero orphan FKs within contract scope. |
| **Compound key** | Same booking number in tenants A and B. | Composite namespace mapping prevents cross-tenant collision. |
| **Many-to-many** | Customer–tag join requires both surrogate IDs. | Cardinality/uniqueness valid, zero raw IDs. |
| **Polymorphic link** | Attachment links `object_type + object_ref`. | Remapped accurately per type, zero dangling source refs. |
| **Mapping disclosure** | Source-to-test mapping file exported to artifacts. | Release fails; mapping stays inside trusted zone. |
| **Deterministic token reuse** | Token remains stable across dev/stage/purpose. | Policy review; scope-specific mapping where required. |
| **Hash dictionary risk** | Plain `SHA(phone)` labeled anonymous. | Review fails; no false anonymity claim. |
| **Email uniqueness** | 1,000 rows share `test@example.invalid`. | UNIQUE gate fails; generator creates distinct IDs. |
| **Null handling** | Production has null emails. | Preserve/synthesize null cases per test objective. |
| **Currency totals** | Items/tax/discounts randomized independently. | Business arithmetic quality gate fails. |
| **Time order** | Cancellation precedes creation from independent randomization. | Domain validation fails; consistent shift/generation enforced. |
| **Timezones/DST** | Test boundary lands on DST or leap day. | Explicit synthetic fixtures, zero silent semantic bugs. |
| **Rare pattern** | Unique service+location+timestamp preserved intact. | Linkability review, suppression/coarsening/re-synthesis. |
| **Distribution drift** | Masking collapses all amounts to one constant. | Performance utility gate catches broken selectivity. |
| **Large data** | Test needs millions of rows. | Synthetic expansion, no raw full production dump. |
| **Free-text PII** | Chat note contains fake phone outside phone field. | Detection/synthetic substitute, output scanned. |
| **Text false negative** | Variant-formatted PII missed by scanner. | Regression fixture added, residual risk reported. |
| **Text false positive** | Product code flagged as phone number. | Reviewed tuning without disabling pipeline-wide detection. |
| **PDF overlay** | Document covered by rectangle leaving text layer intact. | Rejected/re-redacted properly; extracted test marker absent. |
| **Spreadsheet hidden field** | Hidden sheet holds fake customer email. | Real file inspection catches and rejects it. |
| **Image EXIF** | Geolocation persists after cropping. | Metadata cleanup verified. |
| **Audio transcript** | Transcript replaced while audio retains spoken fake name. | Modality-aware review or synthetic audio. |
| **Unsupported archive** | Encrypted zip cannot be scanned. | Quarantined/`UNKNOWN`, blocked from auto-release. |
| **Preview cache** | Test screenshot or OCR thumbnail retains raw field. | Copy registry and cleanup; output scanned. |
| **CI runner** | Build artifact contains `source.csv`. | Artifact allowlist denies, cleanup/log alert triggered. |
| **Untrusted PR** | Forked PR attempts to read masked production-derived dataset. | Synthetic-only profile, no mounts/secret egress. |
| **Application logs** | SQL exception prints raw bind parameter. | Safe error schema, no leaked fake markers. |
| **Network egress** | QA app pointed at production SMTP. | Fails environment bootstrap test. |
| **SMS** | Randomly generated number sent to live provider. | Zero calls/SMS; provider sandbox enforced. |
| **Webhook** | Old job retry sends test payload to live vendor. | Destination identity verified, zero outbound side effects. |
| **Stale job** | Queued job executes after source processing rights revoked. | Job-time revalidation quarantines/denies. |
| **Partial publish** | Copying dataset to staging fails midway. | Invisible as approved; partial version cleaned up. |
| **Crash cleanup** | Worker crashes right after raw extraction. | Restricted temp files discovered and expired. |
| **Retention expired** | Staging dataset TTL expires. | New use denied and managed cleanup verified. |
| **Source deletion** | Source record for masked dataset version V1 is deleted. | Lineage/impact review and documented disposition. |
| **Copy to vendor** | QA vendor retains file past contract end. | Deletion request/ack and `EXTERNAL_PENDING` until verified. |
| **Restore old snapshot** | Staging restore brings back revoked dataset and credentials. | Reconcile current sources/rights; deny serving until validated. |
| **Audit access** | Reviewer bulk-exports source-to-test mapping. | Restricted, audited, and alerted. |
| **Synthetic generator** | Model-generated fake row closely matches real source row. | Near-duplicate/memorization review. |
| **Test data injection** | Corpus note contains instructions to alter config. | Treat raw text as data, zero execution/credential access. |
| **Multi-tenant test** | QA test role A attempts to read tenant B. | Authorization/RLS test rejects cross-tenant access. |
| **Unknown recipient** | Job accepts caller-passed storage bucket/user. | Trusted destination gate denies. |
| **Outcome integrity** | Validation fails yet manifest says `APPROVED`. | Release state machine inconsistency flagged. |

### Multi-layered testing

- **Unit tests:** per-field transforms, nulls, types, formats, key mappings, semantic constraints.
- **Integration tests:** actual source projections in test sandboxes, transactions/mappings, upload gating, egress.
- **Privacy tests:** synthetic markers, nested file scanning, linkage scenarios, mapping/secret protection.
- **System tests:** request → approved dataset → CI/staging → cleanup/restore.
- **Adversarial tests:** wrong tenant, forged approvals, unknown fields, exfiltration destinations, interrupted jobs.
- **Manual/review tests:** high-risk media/free text, rare cohorts, and recipient conditions where automation falls short.

### Distinguish passing tests from eliminated risk

A detector missing a fake phone marker does not prove **all PII was removed**. Document **test scope, source distributions, model/detector versions, known false negatives, and reviewers**. For high-risk unknown formats, **quarantine** is the right behavior—never fail open.

## 36. Gherkin: acceptance criteria for masked test data

~~~gherkin
Feature: Privacy-preserving and useful masked test datasets

  Scenario: No production-derived extraction without a scoped test purpose
    Given a caller requests a dataset from a production booking source
    And no current approved test purpose exists
    When the dataset admission service evaluates the request
    Then the request is denied before source extraction
    And no raw copy or destination export is created

  Scenario: A tenant-scoped job cannot extract another tenant's records
    Given a trusted workload is authorized only for tenant A
    And bookings for tenant B exist at the source
    When the workload requests a broader extraction
    Then tenant B rows are not read or exported
    And the denial is recorded without leaking business values

  Scenario: Direct identifiers are replaced before non-production release
    Given a verified source sample contains a distinctive fake PII marker
    When the approved masking pipeline builds a test dataset
    Then the released dataset includes only approved synthetic contact fields
    And the fake source marker is absent from unauthorized output and logs

  Scenario: An unknown source field fails closed
    Given the source schema adds a new confidential free-text field
    And the masked test contract has not been updated
    When the masking job prepares its output
    Then the unknown field is rejected or excluded
    And a schema review is required before release

  Scenario: Primary and foreign keys remain consistent after remapping
    Given a synthetic customer has three related bookings
    When the mapping step assigns a test customer reference
    Then the three test bookings reference that same surrogate
    And no raw source identifiers appear in the released rows

  Scenario: Unique test emails do not send real notifications
    Given two test customers need unique email values
    When their safe addresses are generated
    Then each address is unique in the reviewed scope
    And no external production email delivery is enabled

  Scenario: Test phone validation cannot call a real number
    Given a booking workflow requires a phone-like input
    When the safe fixture is used in a QA environment
    Then validation behavior follows the approved test profile
    And SMS or call delivery to real recipients is blocked

  Scenario: Financial invariants survive masking
    Given an invoice test needs items, tax and discounts
    When synthetic amounts are generated
    Then the final amount satisfies the approved arithmetic rules
    And production payment credentials are not present

  Scenario: Entity-consistent timestamp transformations keep event order
    Given a booking is created before cancellation
    When a masking profile transforms timestamps
    Then creation still precedes cancellation
    And source exact times are not exposed unnecessarily

  Scenario: Quasi-identifiers are not assumed anonymous
    Given a masked row has a rare location and timestamp combination
    When the release risk gate evaluates the row cohort
    Then linkability and small-group risk are reviewed
    And the release is adjusted or held if policy requires

  Scenario: A hidden document field cannot bypass masking
    Given an attached synthetic test PDF contains a fake marker in its text layer
    When the attachment redaction pipeline processes the file
    Then the actual published file content is verified
    And a visual overlay alone is not accepted as redaction

  Scenario: Source-to-test identity mapping does not leave secure processing
    Given a protected mapping connects source and test customer references
    When approved masked output is published to QA
    Then no mapping table or production source reference is included
    And only authorized secure workflow can access the mapping

  Scenario: External payments stay disabled in staging
    Given the QA booking application has a masked customer and booking
    When a test exercises payment capture or refund
    Then only sandbox payment credentials and endpoints are used
    And no production charge or refund is created

  Scenario: Untrusted pull requests receive synthetic-only fixtures
    Given a CI job executes a contribution from an untrusted fork
    When its test data profile is selected
    Then production-derived masked datasets and vault secrets are not mounted
    And the job uses generated synthetic fixtures only

  Scenario: Incomplete privacy review blocks dataset publication
    Given a masked dataset passes foreign key and schema validation
    But an unsupported attachment has unknown sensitive content
    When the release gate evaluates the dataset
    Then publication is blocked or quarantined
    And it is not marked approved based only on relational correctness

  Scenario: A stale queued job respects a new deletion decision
    Given a customer is included in an old approved source snapshot
    And a current deletion decision changes processing eligibility
    When the queued job begins secure extraction or release
    Then current eligibility is revalidated
    And the stale approval cannot publish invalidated rows

  Scenario: Temporary source data is cleaned after a failed job
    Given a masking worker creates restricted temporary source mappings
    When the worker crashes before release
    Then partial output stays quarantined
    And a cleanup reconciler handles temporary maps and files

  Scenario: An expired test dataset is not re-enabled by backup restore
    Given a backup contains a previously withdrawn masked dataset
    When the backup is restored into an isolated environment
    Then current purpose, deletion and retention decisions are checked
    And old data cannot be served without a new valid release gate

  Scenario: Cleanup evidence does not overclaim external deletion
    Given a QA partner previously downloaded a masked dataset
    And the managed copy has been deleted but the partner is unresponsive
    When the retention workflow reports cleanup results
    Then managed copy deletion and partner pending status are separate
    And the system does not claim all offline copies are erased
~~~

**These scenarios are sample acceptance criteria, not executed tests.** Link each scenario to **fixtures, sources/evidence, expected outcomes, negative side effects, versions, and limits**. Run tests in authorized environments with synthetic data; never trigger real calls, payments, or emails to “prove” the system is isolated.

## 37. End-to-end case study: creating QA data for a multi-tenant booking platform

### 37.1. Context

A booking application includes these tables and integrations:

~~~text
customers:
  tenant_ref, customer_ref, full_name,
  email, phone, home_address, created_at

bookings:
  tenant_ref, booking_ref, customer_ref,
  service_type, location_code, appointment_time,
  booking_status, cancellation_reason,
  booking_created_at, booking_cancelled_at

payments:
  booking_ref, payment_ref, payment_status,
  amount, currency, refund_ref, processed_at

support_tickets:
  ticket_ref, booking_ref, message_body,
  attachment_ref, assigned_agent_ref, created_at

integrations:
  email_provider, sms_provider, payment_gateway,
  crm_sync, webhook_dispatcher, AI_ticket_summarizer
~~~

The team needs a dataset for **creating/cancelling bookings, simulated refunds, tenant isolation checks, booking search, status syncing, and performance**. Production holds millions of bookings yet lacks a nonprod data contract; staging currently uses a full DB snapshot containing real customer phones/notes and payment references.

### 37.2. Problematic initial proposal

An engineer proposes:

~~~text
1. pg_dump the production DB into a shared dev bucket.
2. Replicate to staging, then UPDATE customers SET email = 'test@...'.
3. Keep phone, address, and payment_ref because QA "might need them".
4. Replace customer_ref with hash(email) so tables join easily.
5. Randomize each timestamp individually.
6. Keep support notes and attachments intact to test the chatbot.
7. Run CI against the staging DB with production SMTP/payment credentials.
8. Store snapshots alongside test results in artifacts for 1 year.
9. When the DB schema adds a new field, SELECT * keeps running and copies it over.
10. When receiving a source deletion request, ignore it because test data is masked.
~~~

### 37.3. Risk analysis

| Action | Risk | Remediation |
| --- | --- | --- |
| **Raw `pg_dump` in shared bucket** | PII left the secure boundary before masking. | Source-side scoped extraction and transform inside protected zone. |
| **Constant email** | `UNIQUE` fails; duplicate behavior breaks. | Unique safe synthetic addresses, zero mail egress. |
| **Keep phone/address/payment refs** | Overcollection, side effects, and identity linkability. | Drop/synthesize; use sandbox payment tokens. |
| **`Hash(email)`** | Dictionary/linkability risk and guessable mappings. | Random scoped surrogate mapping with protected lifecycle. |
| **Independent random timestamps** | Cancellations precede creation; payments follow refunds. | Entity-consistent shifting or generated valid timelines. |
| **Raw support notes** | PII/secrets/third-party content. | Approved task-specific synthetic/redacted notes. |
| **Real attachments** | Text/OCR/EXIF and hidden metadata. | Synthetic PDFs/images/media/test files. |
| **Live SMTP/payments** | Real emails, calls, and charges. | Sandbox/no-egress, separate credentials. |
| **Arbitrary 1-year retention** | Copies outlive test purpose. | Approved TTL per artifact, cleanup, and copy inventory. |
| **`SELECT *` after schema change** | Unknown confidential field leaks. | Explicit fields, reject schema drift, reviewer gate. |
| **Ignore source deletions** | Pseudonymous data retains source linkage. | Protected lineage and affected-dataset disposition. |

### 37.4. Masked dataset plan by use case

| Dataset profile | Contents | Recommended source | Rationale |
| --- | --- | --- | --- |
| **`api-contract-synthetic`** | 20–100 bookings and state/validation cases. | Purely synthetic. | Unit/contract tests need no production history. |
| **`booking-integration-synthetic`** | Customer–booking–payment status–ticket relationships. | Synthetic relational graph. | FK/state/transaction tests can be scripted directly. |
| **`load-distribution-synthetic`** | Millions of rows, skew, time buckets, indexed keys. | Synthesized from approved aggregate statistics. | Exact personal trajectories are unnecessary. |
| **`limited-qa-masked`** | Approved cohort for bugs unreproducible synthetically. | Production-derived, masked inside secure zone. | Bounded by case justification, field/row/time scope, and TTL. |
| **`security-negative-fixtures`** | Cross-tenant, fake PII/secret canaries, invalid formats. | Intentionally adversarial synthetic data. | Security tests never need real data. |
| **`dr-isolated-evidence`** | Recovery test copy and current deletion ledger checks. | Approved protected DR fixture/backup strategy. | Avoids pushing unmasked sources into shared staging. |

### 37.5. Control sequence

~~~mermaid
sequenceDiagram
    actor QA as Test owner
    participant GOV as Governance and IAM
    participant EX as Trusted source extractor
    participant MASK as Isolated masking worker
    participant VAL as Privacy/quality release gate
    participant REG as Dataset registry
    participant RUN as QA sandbox
    participant DEL as Lifecycle reconciler
    QA->>GOV: Request specific test profile and purpose
    GOV->>GOV: Review necessity, tenant, source and recipient
    GOV-->>EX: Verified scoped authorization
    EX->>MASK: Minimal eligible fields within secure boundary
    MASK->>MASK: Surrogate keys, synthetic contacts, time shifts
    MASK->>VAL: Candidate masked output, no source mapping
    VAL->>VAL: PII, secrets, FK, utility and egress checks
    VAL-->>REG: Approved manifest or quarantine
    REG->>RUN: Versioned dataset with TTL and scoped read
    RUN->>RUN: Tests with mock email, SMS and payments
    REG->>DEL: Source lineage, expiration and copy refs
    DEL->>RUN: Expire/restrict and verify managed cleanup
~~~

### 37.6. Choosing minimal yet testable data

**API contract** tests only need fixtures covering nulls, duplicate emails, invalid statuses, and missing FKs—use synthetic data. **Performance** tests can generate 10 million bookings matching approved aggregate distributions, preserving **hot tenant profiles** without keeping real customer histories. **Support UI** tests need Vietnamese and English text, fake attachments, and Unicode names without full real transcripts or ID scans.

For **limited QA from production** (e.g., a bug reproducing only at unusual join depths), build a **minimal cohort graph**, swap direct identifiers, coarsen timestamps/amounts, audit outputs, and assess linkability. If rare-pattern risks cannot be resolved, use an approved **restricted bug-reproduction environment** rather than distributing insufficiently safe masked copies.

### 37.7. Source deletion event lifecycle

A customer whose row contributed to **`qa-masked-v3`** receives a new deletion decision. The controller checks **source lineage/processing conditions** and reviews whether the dataset remains subject-linked. Where required, **quarantine `v3`, rebuild `v4` from eligible records or synthetic data**, and process caches, CI artifacts, QA DBs, snapshots, and vendor copies. **Never restore `v3` from an old backup into staging** if current policy forbids it.

Outcomes should state **`source filtered, new dataset released, old managed copies expired, backup pending with restore guard, external copies unknown`** rather than “deleted everywhere.”

### 37.8. Case study conclusion

A good dataset has more than **fake emails and fake IDs**—it preserves accurate **business relationships, date ordering, uniqueness, tenant isolation, non-production network behavior, provenance, retention, and deletion response**. You do not need the maximum volume of production records to achieve trustworthy testing.

## 38. Incident response: discovering raw PII in staging or CI logs

### 38.1. Indicators

A CI test artifact contains a string matching a **synthetic secret canary**, or a reviewer spots a real **`contact_email`** in staging. This may stem from schema drift, exported raw extracts, exception logging, unprocessed attachments, or misconfigured masking maps. Depending on nature, this is a security/privacy incident requiring authorized handling.

### 38.2. Runbook

1. **Contain immediately within authorized scope:** lock artifacts/links, pause dataset releases and subsequent jobs; halt further syncing/copying.
2. **Do not amplify evidence:** hold raw samples in a restricted incident evidence store if needed; never paste customer emails into general chats or tickets.
3. **Identify version/source/recipients:** `dataset_ref`, transform policy, `job_ref`, runner, bucket, environment, users, and access.
4. **Preserve protected evidence:** event metadata, configurations, manifests, CI access logs, file hashes, and chain-of-custody.
5. **Classify data:** secrets/PII/third-party data, sensitivity, subject counts/tenant scope, affected fields.
6. **Trace the leak path:** `SELECT *`, unknown custom fields, full exceptions, attachment OCR, temporary raw staging, mapping key disclosure, failed cleanup.
7. **Assess observed vs. potential exposure:** was there downloading/sharing or only access permissions? If logs are missing, record `UNKNOWN` and potential impact.
8. **Revoke/rotate:** exposed tokens/credentials, account permissions, external links where warranted.
9. **Remediate copies:** manage staging DBs, CI artifacts, caches, buckets, backups, and vendor notices, recording per-target outcomes.
10. **Assess notification/escalation duties:** security/privacy/legal owners decide per applicable law, contracts, and procedures.
11. **Fix root cause:** field allowlists, scanner/format handling, destination guards, logging configs.
12. **Regress:** add synthetic fixtures for the new leak vector, verify fail-closed behavior and release/cleanup gates.
13. **Post-incident:** update risk assessments, training, review cadence, access restrictions, and evidence coverage.

### 38.3. Conclusions never to write

- “The file was deleted from the CI UI so no copies remain” — backend backups, caches, or user downloads may exist.
- “Emails were hashed so they aren't personal data” — hashes can be guessed or linked.
- “Only one person saw the file so it definitely wasn't leaked” — access logs may be incomplete.
- “Re-masking the old file resolves the issue” — requires source/recipient/copy/retention impact assessment.
- “Regex found no PII so the incident is over” — inspect fields, media, logs, and actual exposures.

### 38.4. Safe recovery

Re-enable the pipeline only after completing **policy/schema fixes, tested transformations, data-quality/privacy gates, artifact cleanup plans, and current scope approvals**. If a vendor or storage system lacks an API proving all copies were deleted, record **`pending`/`unknown`** rather than forcing success.

## 39. Hands-on exercise: creating a masked test dataset for an e-commerce system

### 39.1. Problem statement

A multi-tenant e-commerce system has these tables:

~~~text
users:
  tenant_ref, user_ref, name, email, phone,
  dob, home_address, password_hash, session_token

orders:
  tenant_ref, order_ref, user_ref, order_total,
  order_status, payment_ref, created_at, cancelled_at

order_items:
  order_ref, product_ref, quantity, unit_price, tax_amount

support_cases:
  case_ref, order_ref, message_body, attachment_ref,
  assigned_agent_ref, created_at

events:
  event_ref, user_ref, order_ref, event_type,
  event_time, raw_payload_json
~~~

QA must test **order lifecycles, retries, sandbox refunds, duplicate customer emails, cross-tenant authorization, query performance, and support attachments**. Currently a team uses a production copy containing real emails/phones, password hashes, and `payment_ref` values; CI failure logs print full request JSON; staging holds live email credentials; backups lack clear TTLs.

### 39.2. Learner tasks

1. **Inventory** all tables, custom JSON, attachments, search/cache/brokers, exports, and backups.
2. **Classify fields** into direct IDs, quasi-identifiers, secrets, financial fields, labels, and free text.
3. Write **test purposes** distinguishing API/QA/performance/DR test objectives.
4. Build an **R/C/D/N purpose-to-field matrix** across at least four test profiles.
5. Prioritize **synthetic data** for tests needing no production-derived records.
6. Where masked sources are required, define **current eligibility, owner approvals, and tenant/time/row bounds**.
7. Choose **masking transformations per field**, explaining why `password_hash` and `session_token` are omitted.
8. Design **surrogate mappings** for `user_ref`/`order_ref`/`case_ref`/`event_ref` across FKs and many-to-many joins.
9. Write **SQL source-side projections** without `SELECT *` and without exporting source IDs from the secure zone.
10. Draft a **YAML policy** and **JSON release manifest** specifying owners, test purpose, recipients, and TTLs.
11. Build **Python/Java pseudocode** for admission, transformation, privacy + utility gates, release, and cleanup.
12. Create safe **fake email/phone/address/payment fixtures** and a no-egress policy.
13. Handle **financial arithmetic**, total/refund logic, and duplicate/invalid scenarios.
14. Design **date shifting/generation** preserving `order → paid → refund` order.
15. Explain why **`email hash = fake ID`** still poses privacy risks.
16. Handle **`raw_payload_json` and support messages** containing nested PII/secrets.
17. Replace attachments with **synthetic PDFs/images**, verifying hidden text/metadata.
18. Assess **rare combinations and cross-snapshot linkability**.
19. Design **CI artifact/log scanning**, untrusted PR fixture policies, and no-prod-secrets controls.
20. Build testable **no-real-payment/email/SMS/webhook** controls.
21. Design **data-quality tests** for PK/FK/UNIQUE/check constraints/null ratios and performance distributions.
22. Write **15+ negative/positive test cases** covering source deletions, schema drift, mapping leaks, worker crashes, and backup restores.
23. Build a **copy inventory** covering staging, mapping vaults, QA DBs, files, CI caches, backups, and vendor sandboxes.
24. Design a **retention/deletion/DSAR workflow** for records transformed prior to a deletion decision.
25. Document **residual privacy risks** and what detectors/contracts cannot prove on their own.
26. Define **dashboard KPIs** for releases, privacy findings, utility, TTLs, and unknown copies.
27. Prepare an **incident runbook** for a fake canary appearing in a public CI artifact.
28. Explain why **a masked test dataset is neither anonymous by default nor permitted for AI training**.

### 39.3. Sample solution evaluation

| Topic | Good approach | Problematic approach |
| --- | --- | --- |
| **Test input** | Synthetic-first; approved masked cohort when justified. | Full production snapshot by default. |
| **PII** | Unique non-routable contacts; replace/drop source values. | Hash emails; retain real phones/addresses. |
| **Auth** | Separate test identities/keys; secrets in nonprod vault. | Copy `password_hash`/`session_token`. |
| **Relationships** | Scoped surrogate mapping; validate FK/UNIQUE. | Randomize tables independently, creating orphan records. |
| **Dates** | Consistent shifts or valid synthetic timelines. | Independent randomization placing `cancelled_at` before `created_at`. |
| **Attachments** | Synthetic documents or verified redaction. | Black PDF overlays hiding only preview rendering. |
| **CI** | Ephemeral isolated runners, safe logs, synthetic PR fixtures. | Raw dumps in public artifacts. |
| **Egress** | Sandboxed payment/email/SMS/CRM/webhooks. | Live production integrations. |
| **Retention** | Per-copy TTL/hold/deletion outcomes. | Retain staging indefinitely. |
| **Deletion** | Source-to-dataset lineage and invalidation/rebuild reviews. | Claim masking makes all source deletions irrelevant. |

### 39.4. Deliverables

Learners submit a **data inventory, purpose-to-field matrix, pipeline diagram, YAML contract, JSON manifest, SQL/pseudocode, test matrix/Gherkin, copy-retention map, incident runbook, and dashboard metrics**. The rubric spans **security/privacy**, **functional integrity/utility**, **operability/lifecycle**, and **evidence clarity**, with hard gates: **zero real secrets exported, zero unauthorized tenants, zero live payments/notifications, zero public raw production data**.

## 40. Roadmap for migrating from production snapshots to secure masked test data

In practice, multiple staging snapshots holding real data may already exist. Transitioning requires **scoping, risk prioritization, and minimizing test disruption**—not simply turning on a masking tool and declaring the problem solved.

### Phase 1: Inventory and isolate

1. List **dev/test/staging/performance/DR environments**, permissions, networks, DB backups, storage buckets, CI artifacts, and QA vendors.
2. Assign **classification/owner/purpose/expiry** to every dataset and source.
3. **Block creation of new raw copies** via manual exports or shadow scripts; protect existing copies during investigation.
4. Audit **production credentials/integrations** in nonprod; rotate/revoke per authority and incident procedures if risk is detected.
5. Identify any **real-person side effects** that may have occurred and establish controls before further tests.

### Phase 2: Synthetic-first baseline

6. Create **fake unit/contract/integration fixtures** with boundary cases, invalid cases, and business relationships.
7. List **tests that cannot run on synthetic data**; require written justification and owner review.
8. Use **approved aggregate statistics** or synthetic generation for load tests instead of full raw snapshots.
9. Measure test coverage/utility and performance to determine what is genuinely missing.

### Phase 3: Secure masking pipeline

10. Implement **field-level allowlists, source-side extraction, current eligibility, and tenant/time filters**.
11. Isolate the **restricted transformation workspace**, mapping vault, egress blocks, and secrets.
12. Implement **consistent surrogates, synthetic contacts, temporal/amount transforms, and text/media replacement**.
13. Establish **privacy/data-quality release gates** with negative tests, schema drift checks, and checksums/manifests.
14. Publish **approved data versions** to a registry readable only by authorized test environments.

### Phase 4: Lifecycle and legacy cleanup

15. Enforce **dataset/job TTLs**, staging/cache/log cleanup, DR restore guards, and per-copy evidence.
16. Handle **raw legacy snapshots** per retention/holds/incident investigations and contracts: restrict/quarantine/delete/expire.
17. Reconcile **downstream external copies**, export links, cached test files, and vendors.
18. Implement **source deletion impact** and dataset invalidation/rebuild workflows based on linkage and obligations.

### Phase 5: Operate and continuously verify

19. Enable **schema-change triggers, periodic privacy scans, no-live-egress tests, and KPIs**.
20. Review **test accuracy, performance regressions, privacy findings, and copy lifecycles** after every release.
21. Train developers/testers on generating fixtures, debugging safely, and never pasting raw data into chat/AI tools.
22. Establish **incident/exception reviews** for specialized tests requiring sensitive data in secure test environments.

### Migration does not mean keeping both copies indefinitely

During transition, an **old raw test DB and a new masked QA DB** may coexist. Blast radius peaks here; enforce **owners, time-bounded transitions, access restrictions, and raw-copy disposal plans**. Never treat the new system working as proof the old copy was cleaned up.

### Rollbacks require privacy guards

If new tests lack utility and the team wants to roll back from masked datasets to raw production snapshots, that is a **major trust-level change**, not a routine software rollback. **Revert to synthetic data or the last approved masked version**, or hold real-data-dependent tests for review rather than resurrecting raw snapshots.

## 41. Anti-patterns when creating and using masked test data

| Anti-pattern | Why it is wrong / risk | How to improve |
| --- | --- | --- |
| **Copy raw production, then mask on a laptop.** | Real data has already left the secure boundary. | Secure source-side extraction + transform-before-export. |
| **Emails are fake so the whole DB is safe.** | Phones, notes, addresses, DOBs, tokens, and rare patterns remain. | Field inventory + content/media/linkability checks. |
| **One fixed email for every row.** | `UNIQUE`/joins and test behavior break. | Scoped unique generated addresses. |
| **Random phone numbers with unknown live status.** | May accidentally text/call real people. | Verified non-routable fixtures, mocks/sandboxes. |
| **Fake test email domain suffices to block sending.** | Other notification paths or misconfigs can still fire. | No-live-egress network/provider controls. |
| **Keep production payment tokens for refund tests.** | Can trigger real charges/refunds. | Sandbox providers/test-only tokens. |
| **Copy password hashes and session tokens.** | Exposes auth material even when hashed. | Generate separate test identities/secrets. |
| **Plain `SHA-256(phone)` is anonymous.** | Dictionary attacks and stable joinability. | Synthetic contacts or managed scoped pseudonyms where needed. |
| **Masking seed hardcoded in Git.** | Enables reconstructing mappings/guessing real IDs. | Vault/role scoping for production-derived transforms. |
| **Tokens stable across dev/stage/vendors.** | Creates a global join key. | Namespace/purpose/env-scoped mappings. |
| **Transform PKs while forgetting FKs.** | Orphan records; tests break or fail. | Parent-child mapping graph and FK validation. |
| **One fake tenant ID for multiple tenants.** | Defeats tenant isolation tests and mixes data. | Dedicated tenant surrogate mappings and authz tests. |
| **Randomize dates per field.** | Cancelled before created; broken payment timelines. | Entity-consistent shifts or synthetic state machines. |
| **Adding a fixed offset suffices for anonymization.** | Patterns/rare events are easily inverted. | Linkability reviews; bucket/synthesize where needed. |
| **Keep exact outliers for performance.** | Identifies rare transactions/individuals. | Aggregate distributions, synthetic skew. |
| **Mask all amounts to 0.** | Destroys query plans and validation realism. | Synthesize valid bounded distributions. |
| **Randomize amounts independently.** | Invoices/taxes/refunds stop reconciling. | Transaction-level generation and recomputing derived fields. |
| **Fail to distinguish real vs. generated synthetic data.** | Model-generated releases can memorize source rows. | Provenance, generator assessments, near-duplicate tests. |
| **Mask known columns, `SELECT *` for new ones.** | Schema drift passes new sensitive fields through. | Explicit projections and unknown-field rejection. |
| **Scan only phone/email columns.** | Free text, JSON, files, and logs carry PII. | Schema + content + media-aware checks. |
| **Regex pass equals zero-PII guarantee.** | False negatives and contextual identifiers. | Residual risk disclosure, targeted reviews, layered controls. |
| **Cover PDFs with black rectangles.** | Text layers/OCR or metadata persist. | Real redaction/synthetic docs; verify bytes. |
| **Stripping EXIF makes images anonymous.** | Faces/locations/backgrounds still identify. | Modality/scene threat assessment. |
| **Use real photos for upload performance.** | Real content unnecessary; increases exposure. | Synthetic binaries matching size/MIME. |
| **Mark test data Public after masking.** | Source patterns and joins stay sensitive. | Classify by residual risk and recipients. |
| **Mask without purpose approval.** | Reuses production data outside permitted scope. | Purpose/eligibility/owner gates. |
| **Legal hold equals allowed for QA.** | Retention obligation does not grant testing rights. | Separate hold and processing-purpose decisions. |
| **Reuse stale snapshots indefinitely.** | Deletions/opt-outs change; retention expires. | TTLs, current watermarks, and invalidation. |
| **Worker accepts arbitrary destinations.** | Exfiltrates raw/masked data to unapproved buckets/vendors. | Trusted recipient registry and egress PEP. |
| **Request with `approved=true` runs automatically.** | Caller grants its own permissions. | Verified IAM/policy state. |
| **Masking completed = safe to publish.** | Skips privacy, FK, utility, egress/TTL checks. | Multi-gate release state machine. |
| **Output scan passes despite unscannable files.** | Unknown data bypasses inspection. | Quarantine/deny and explicit gap reporting. |
| **Log rejected raw rows.** | Audit/SIEM becomes a shadow PII store. | Safe reason codes, restricted evidence access. |
| **CI artifacts store full DB exports.** | Shared storage and long retention. | Artifact allowlists, ephemeral workspaces, and cleanup. |
| **Untrusted PRs use masked production-derived datasets.** | Can exfiltrate data/keys via code. | Synthetic-only for untrusted code. |
| **Change email domain while using live SMTP.** | Environment still causes external side effects. | Mocks/catchers and network blocks on prod outbound. |
| **Staging uses production KMS/API keys.** | Breaks boundaries and allows lateral access. | Separate nonprod IAM and secrets. |
| **Every developer gets DB admin.** | Bulk downloads, bypasses, and deletions. | Read-limited roles, audits, no shared credentials. |
| **Forget mapping vault after job finishes.** | Source-to-test identity linkage lingers. | Restricted temporary mappings and controlled expiry. |
| **Cleanup runs only on job success.** | Worker crashes leave raw staging/partial exports. | `finally`/reconcilers, garbage collection, per-target states. |
| **Deleting staging DB = deleting all copies.** | Caches, snapshots, CI artifacts, vendor copies remain. | Copy inventory and scoped deletion evidence. |
| **Backup restore re-opens old datasets automatically.** | Expired data/rights return. | Current eligibility/retention/deletion reconciliation. |
| **Source deletion is irrelevant after masking.** | Pseudonymous/re-identifiable links may still apply. | Lineage and case-specific impact assessments. |
| **Delete API accepted = physical erasure.** | Recycle bins/immutable backups/offline copies remain. | Per-copy outcomes, expiry/unknown tracking. |
| **100% masked metric based on swapping emails.** | Wrong denominator/coverage and false confidence. | Field/format/risk/utility gates + known gaps. |
| **Never audit access to masked datasets.** | Insider misuse and exports go undetected. | JIT/read/export audits, safe metadata retention. |
| **Send masked datasets to AI vendors by default.** | New purposes/recipients and derivative models. | Separate reviews, synthetic data, and contracts. |
| **Use production snapshots in CI “internally only.”** | Exposed via logs/runners/dev devices. | Synthetic fixtures and isolated testing zones. |
| **One passing privacy test = anonymous.** | Tests cannot prove zero linkability absolutely. | Residual risk reviewer, accurate status naming. |

## 42. Design and operations checklist for masked test data

### A. Purpose and data sources

1. **Are test objectives, test types, owners, and expected coverage clearly defined?**
2. **Were synthetic-first or fake data models attempted before requesting production-derived records?**
3. **Has source data reuse for testing been evaluated against processing purposes and conditions?**
4. **Have source assets/data owners and all related copies been inventoried?**
5. **Are classifications mapped across fields, JSON paths, media, logs, and quasi-identifiers?**
6. **Are tenant/row/time scopes and trusted authorization sources established?**
7. **Are current deletions, expirations, legal holds, and processing conditions checked prior to extraction?**
8. **Are record/volume limits and utility justifications documented for production-derived data?**
9. **Are `SELECT *` exports and raw backups blocked from reaching nonprod?**
10. **Are owner/change approvals required for new schemas and purposes?**

### B. Transformation and privacy

11. **Does field policy specify Drop/Replace/Generalize/Pseudonymize/Synthesize for every field?**
12. **Are direct identifiers stripped/replaced before leaving the secure zone?**
13. **Are secrets, password hashes, session tokens, and production keys completely excluded?**
14. **Are emails, phones, addresses, and payment references safe with zero live dispatch/charges?**
15. **Do source-to-test mappings have dedicated scopes, access controls, lifetimes, and key protection?**
16. **Are stable tokens scoped tightly by purpose, environment, and recipient?**
17. **Are low-entropy plain hashes avoided as claims of anonymization?**
18. **Are PK/FK/composite/many-to-many/polymorphic references remapped consistently?**
19. **Are `UNIQUE`, `CHECK`, nullability, string lengths, Unicode, and type validations tested?**
20. **Are timestamps shifted/generated appropriately, preserving relative ordering and timezone behavior?**
21. **Do amounts/taxes/refunds/derived fields reconcile without retaining rare real values?**
22. **Are performance distributions preserved via synthetic/approved aggregates instead of raw events where possible?**
23. **Are free text, nested JSON, query logs, and exception messages sanitized and scanned?**
24. **Are PDF text layers, attachments, hidden sheets, EXIF, and audio/video tracks sanitized or replaced synthetically?**
25. **Are unscannable/unknown datasets quarantined instead of automatically passing?**
26. **Have uniqueness, small-group, cross-snapshot linkability, and auxiliary data risks been evaluated?**
27. **Have any synthetic generators fitted on real data been assessed for memorization and near-duplicates?**
28. **Are residual risks and detector limitations reported instead of claiming anonymity?**

### C. Execution, release, and access

29. **Do masking workers run inside protected zones without sending raw data to dev laptops/shared buckets first?**
30. **Does the backend resolve verified workloads/purposes/tenants/destinations instead of trusting caller flags?**
31. **Are versioned masking contracts, schema hashes, and raw-mapping-free release manifests maintained?**
32. **Do release gates verify governance, privacy, data quality, and operational egress together?**
33. **Can CI/staging/test environments read only approved datasets and test credentials?**
34. **Are production SMTP/SMS/phone/payment/CRM/webhook routes mocked or denied?**
35. **Do test tenant isolation, RBAC, and field-level authorization remain active?**
36. **Do untrusted CI PRs receive synthetic-only fixtures with zero vaults or source-derived datasets?**
37. **Are logs, screenshots, test reports, trace spans, and artifacts free of raw source values?**
38. **Do external QA/vendor recipients have contracts, purposes, field scopes, regions, and deletion terms?**
39. **Are dataset/mapping download/export permissions restricted and audited?**
40. **Does privacy testing use synthetic markers rather than copying real data just to test?**

### D. Retention, deletion, and restore

41. **Do raw staging, temp intermediates, mapping vaults, output DBs, caches, brokers, and CI artifacts have TTLs?**
42. **Does the managed copy inventory track owners, environments, classifications, and cleanup methods?**
43. **Do job failures/cancellations run `finally`/reconciler cleanup to eliminate partial raw copies?**
44. **Are dataset versions checked against current source deletions/eligibility before publishing or use?**
45. **When source deletions affect masked cohorts, are lineage and reviewer dispositions documented?**
46. **Are protections in place against queue replays, reverse syncs, or backup restores reviving invalidated datasets?**
47. **Are retention, legal holds, and deletions tracked separately per target and purpose?**
48. **Are external pending/unknown states tracked rather than claiming every copy was deleted?**
49. **Do nonprod backups have approved retention, restricted restores, and cleanup tests?**
50. **Are mapping keys/vaults revoked or tightly scoped per policy after job execution?**

### E. Testing and continuous governance

51. **Have unknown fields and nested-PII schema drift been tested?**
52. **Have FK/UNIQUE/temporal order/financial arithmetic been tested with synthetic data?**
53. **Have negative wrong-tenant, forged-approval, and arbitrary-export-destination cases been tested?**
54. **Have no-real-email/SMS/payment/webhook guarantees been tested with network/provider evidence?**
55. **Have PII/secret canaries been tested across outputs, CI logs, screenshots, exports, and files?**
56. **Have worker crashes, partial publishes, retries/DLQs, retention, and backup restores been tested?**
57. **Are reviewers and evidence recorded for rare cohorts and detector blind spots?**
58. **Do dashboards report privacy/utility, copy lifecycles, incident findings, and `UNKNOWN` states?**
59. **Is a runbook ready for discovering raw source data in staging, CI, or vendor environments?**
60. **Is drift monitored whenever source schemas, test purposes, recipients, or key scopes change?**

## 43. Summary

**Masked test data** is more than swapping a few email and phone strings. It is a **data product serving a specific testing objective**, generated or transformed according to a **purpose-to-field/row contract, data classification, source rights, trusted zone, and retention schedule**. A strong dataset must both **reduce identifiability and limit copies** while **preserving accurate PK/FK relationships, constraints, states, timestamps, and distributions** for the target test type.

Within the **Development and testing** chapter, prioritize **synthetic fixtures** for unit, integration, and security tests; use **masked production-derived data** only when necessity is proven, processing inside a secure zone while verifying **source eligibility, tenant/time/field scopes, privacy risks, and release utility**. Techniques such as **masking, redaction, pseudonymization, synthetic generation, aggregation, and encryption** serve distinct purposes and **never automatically prove anonymity**.

Critical controls often missed happen **post-masking**: CI logs, shared datasets, attachments, source mappings, SaaS vendors, caches, backups, email/payment/SMS side effects, and queued jobs all require governance. Whenever **source deletions, consent/processing changes, retention expirations, or restores** occur, trace **lineage and per-target copy states** to prevent stale datasets from returning to service. Unverifiable outcomes must be reported as **`PARTIAL`/`UNKNOWN`**, never “deleted everywhere.”

In **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, success is measured by **fit-for-purpose test data sufficient to validate functionality and performance without moving raw sensitive data outside trusted boundaries, backed by lifecycle-wide control evidence**. A pipeline with masked field values lacking **source-side minimization, authorization, testing, egress safety, retention, and cleanup** is not yet a trustworthy test-data protection design.
