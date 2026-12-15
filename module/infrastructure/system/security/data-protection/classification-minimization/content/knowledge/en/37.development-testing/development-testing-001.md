# Synthetic test data

## Learning Objectives

After this lesson, learners will be able to:

- Explain what **Synthetic test data** is and distinguish it from **copied production data, masking, pseudonymization, anonymization, de-identification, sampling, mocks/stubs, and demo data**.
- Identify when to use data **constructed from rules and scenarios** versus when a generator **trained on real data** risks memorizing or disclosing information from the source.
- Design fake datasets that satisfy **schema, value domains, key relationships, business constraints, distributions, event histories, time, states, and multi-tenancy** without moving real personal data into dev/test environments.
- Classify and govern **generation sources, seeds, generator models, prompts, fixtures, files, databases, caches, logs, CI artifacts, backups, and recipients** as an auditable data lifecycle.
- Design strategies for **deterministic seeds, fixed clocks, idempotent resets, stable test IDs, isolated namespaces, and reproducible fixtures**, while knowing when non-deterministic randomness and fuzzing are needed.
- Create **Java/Spring Boot, JUnit, SQL, JSON, YAML, Mermaid, and Testcontainers** examples illustrating factories/test builders, data validation, tenant isolation, and access control using synthetic data.
- Test **normal paths, boundary values, nulls, duplicates, out-of-order events, rare conditions, errors, recovery, retention, encryption, and access control**, rather than generating only clean records for demos.
- Evaluate **fidelity, functional validity, statistical utility, bias, privacy leakage, membership/attribute inference, and memorization**, especially when using generative AI or tabular synthesizers fitted on production data.
- Recognize situations where data is **technically synthetic yet contextually sensitive**: copied real tokens, IDs matching real accounts, emails sent externally, test webhooks pointing to production vendors, or AI outputs reproducing internal documents.
- Design a **“synthetic-first” policy for development/testing**, exception mechanisms when production-derived data is strictly required, test environment segmentation processes, data minimization, retention, and cleanup.
- Build threat models, case studies, test matrices, hands-on exercises, and checklists to demonstrate **sufficient testing value without unnecessary data copying**.

## 1. What is Synthetic test data?

**Synthetic test data** is data **purposefully generated** to simulate the structure, rules, or specific testable characteristics of real data, instead of directly using operational records from production.

For example, an order management system has an `orders` table with tenant, order ID, amount, payment status, and shipping address. A test asserting “prevent Tenant A from accessing Tenant B's orders” does not need a real buyer: you can create **two synthetic tenants, two synthetic orders, and two synthetic principals**, then test actual access control.

Synthetic data is useful because:

1. **Reduces exposure risk:** Real phone numbers, emails, addresses, and transaction histories do not have to be moved to laptops, CI, SaaS, or staging just for testing.
2. **Proactively creates edge cases:** You can construct cancelled orders, late timestamps, duplicate events, boundary amounts, valid nulls, foreign-key failures, and tenant bypass cases.
3. **Repeatability:** A fixed seed/dataset version and fixed clock allow reproducing failures.
4. **Reliability testing:** You can test negative paths that rarely occur in production data.
5. **Reduces environment dependency:** Tests do not need access to real databases just to get “realistic enough” data.
6. **Supports retention/minimization:** Fixture and test DB lifecycles can be short and controlled.

However, **synthetic** describes **how the data was created**, not a certification of “contains no personal data” in all situations. A synthetic generator can inadvertently contain PII if seeded from real data, memorize rare records, reuse production keys/tokens, or generate identifiers matching real people.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module and the **Development and testing** chapter, the goal is to design the **test data lifecycle**: approved purpose, minimal inputs, clear labels and provenance, avoiding raw production access when unnecessary, protecting logs/backups/CI, classifying outputs, and cleaning up copies.

> **Principle:** **Synthetic-first** means prioritizing test data generation from **approved rules, schemas, and scenarios**, rather than taking production data and calling it “synthetic” merely because names were masked. Testing quality must be proven via **invariants, coverage, and test results**, while privacy safety must be evaluated independently.

### 1.1. Example: purpose-driven synthetic data

Test case: “Tenant A's on-time delivered shipment appears in the weekly KPI; Tenant B's shipment must not be returned to A.”

| Field | Synthetic value | Meaning |
|---|---|---|
| `tenant_ref` | `TENANT-TEST-A` | Fake scope, does not collide with production tenants |
| `shipment_ref` | `SHIP-TEST-A-0001` | Business key for deduplication |
| `order_ref` | `ORDER-TEST-A-0001` | Order–shipment relationship |
| `delivery_status` | `DELIVERED` | Valid state |
| `promised_at` | `2026-11-30T09:00:00Z` | Comparison baseline |
| `delivered_at` | `2026-11-30T08:30:00Z` | Delivered on time |
| `region_group` | `REGION-TEST-LARGE` | Synthetic region group |
| `synthetic_marker` | `SYNTHETIC_ONLY_V1` | Identifies test-only data |

Phone numbers, recipient names, home addresses, or card numbers are not needed. Even synthetic fields should be stored in a **test-only namespace** so the application cannot mistake them for production transactions.

### 1.2. Do not ask only whether data “looks real”

A neat-looking dataset without duplicates, missing values, stale records, or permission errors creates **false confidence**. The primary goal is satisfying **the characteristics the system must handle** and the risks that need testing, not recreating every detail of a customer's life.

### 1.3. Synthetic data does not replace all production testing

Some behaviors depend on real infrastructure: connection pools, throughput, storage encryption, provider endpoints, actual IAM, latency, or load. Synthetic data can be used to test them **in an appropriate real/sandbox environment**, but it does not replace verifying configuration and runtime behavior within permitted scope.

### 1.4. AI-generated data is not automatically safe

An LLM can generate records that look synthetic yet repeat information from prompts/training or accidentally contain real identifiers. You must control **input prompts, output validation, markers, recipients, and leakage tests**; never treat “generated by AI” as proof that data contains no identifying elements.

## 2. Distinguishing synthetic, masked, anonymized, and production-derived data

| Data type | How is it created? | Connection to real source | Characteristic risks |
|---|---|---|---|
| **Handcrafted synthetic** | Author/test builder creates fake data by rule | No real source records needed | Easily misses edge cases; overly simplified data |
| **Rule-based synthetic** | Generator produces data from schema/rules | Can rely solely on business specs | Wrong rules; fails to reflect real distributions |
| **Model-generated synthetic** | Model learns distribution from training set | Can depend heavily on training data | Memorization, membership/attribute leakage |
| **Production sample** | Extracts a subset of real records | Direct connection | Still production data, even if a small sample |
| **Masked production copy** | Replaces some fields of real records | Relationships and many values remain real | Re-identification/auxiliary joins |
| **Pseudonymized production** | Replaces identifiers with tokens | Re-linkable via key/map | Mapping table, stable IDs, linkability |
| **Anonymized dataset** | Applies techniques to remove identifiability per context | Requires context and risk assessment | Re-identification if method/assumptions are flawed |
| **Mock response** | Static values returned by mock/stub | Can be synthetic or copied from prod | Mocks hide integration bugs; payloads might be real |
| **Fixture** | Pre-prepared dataset for tests | Can be synthetic or production-derived | The name “fixture” does not indicate provenance |
| **Seed data** | Data initializing a DB/test env | Can be synthetic or real | A seed file can leak via CI/repo |
| **Aggregated data** | Statistics computed across many records | Can originate from real data | Small cells/differencing; not automatically anonymous |

### 2.1. “Faker” is only a tool, not a certification

Faker libraries that generate patterned names/addresses/emails help produce test values, but:

- A generated name can collide with a real person's name.
- An email at a live operational domain can route to a real mailbox.
- A format-valid phone number can currently be assigned to a real subscriber.
- Faker does not automatically protect you if source input already contains production PII.
- Faker does not guarantee correctness of domain constraints or tenant permissions.

Prefer **reserved test namespaces**, email domains reserved for documentation/testing like `example.test`, sandbox channels, disabled external dispatch, and explicit markers instead of relying on data being “unlikely to collide.”

### 2.2. Masking production does not turn the whole dataset into synthetic data

A table that keeps original amounts, times, address areas, order histories, and source IDs while only replacing `name` with “Test User” is still **production-derived**. Combining the remaining fields can re-identify individuals, and the raw source may already have been copied into the pipeline. If forced to use this form, it requires **an approved exception, minimization, masking review, and access/retention/deletion controls** rather than labeling it `SYNTHETIC_PUBLIC`.

### 2.3. Anonymization is a conclusion based on a threat model, not a filename

Naming a file `customers_anonymized.csv` does not prove the dataset is genuinely non-identifiable. You must examine direct/quasi-identifiers, uniqueness, auxiliary information, temporal linkage, small groups, and technical/legal context. In many cases **real sources are unnecessary**, so choose schema-based generation first.

### 2.4. Pseudonymization still relies on mapping

If all `customer_id` values are replaced with a stable hash, records for the same customer can still be linked across datasets. If the salt/key leaks or input values are guessable, risk increases. Evaluate **token vaults/mappings, key custody, and retention** if this form is genuinely required.

### 2.5. “Synthetic statistics” and “synthetic records” are two different problems

Reports needing only histograms/weekly counts can use **aggregate synthetic** data; integration tests need transactions with foreign keys; ML experiments may need feature distributions. Do not pick a complex record-synthesis model to solve a test that only needs 3 fixtures.

## 3. Starting with testing purpose and data minimization

Before creating a dataset, determine:

1. **Test purpose:** Unit, integration, API contract, security negative, migration, performance, AI, visual demo, or DR?
2. **System behavior:** Which conditions, relationships, or states are being verified?
3. **Minimum shape:** How many entity types, fields, and relationships are needed?
4. **Population:** Do you need one record, one tenant pair, a distribution of 1 million records, or a small edge-case set?
5. **Identity and uniqueness:** Are IDs test-specific and non-colliding/non-matching with production?
6. **Target:** Which local/CI/staging/cloud vendor/AI endpoint receives the data?
7. **State lifecycle:** Reset, seeding, TTL, cleanup, test failure handling, backups?
8. **Evidence:** How will correctness/coverage and privacy be proven?

### 3.1. Data necessity matrix

Use case: testing weekly delivery KPIs and multi-tenant row-level security.

| Potential source field | Needed for test? | How to use |
|---|---|---|
| `tenant_ref` | Yes | Use `TENANT-TEST-A/B`, do not reuse production |
| `order_ref` | Yes | Opaque fake order IDs |
| `shipment_ref` | Yes | Used for dedup and referential integrity |
| `promised_at` | Yes | Fixed clock/time-zone test |
| `delivered_at` | Yes | Before/after/boundary cases |
| `delivery_status` | Yes | State transitions |
| `region_group` | Yes for KPI | Fictional approved grouping |
| `customer_name` | No | Do not generate/copy if test does not need it |
| `contact_phone` | No | Do not generate/copy |
| `full_address` | No | Do not generate/copy |
| `payment_card` | No | Do not generate/copy |
| `driver_note` | No | Do not include free-text |
| `event_version` | Yes | Test duplicate/replay/out-of-order |
| `synthetic_marker` | Yes | Detect accidental routing; do **not** rely solely on markers for policy |

The goal is **minimizing even synthetic data**, because oversized fixtures with many fields cause schema drift, increase test cost, and normalize dumping full raw entities into every environment.

### 3.2. Functional test paths differ from security test paths

To test shipping fee calculation, you may need amount/currency/discount rules; to test tenant isolation, you only need 2 tenants and a few object refs; to test retention, you may need file timestamps and hold flags. **You do not need a mega full-CRM dataset** for every test.

### 3.3. Using broader data requires justification

A 1-million-row performance test can be justified if needed to prove query/index/memory behavior, yet it still does not require real emails or phone numbers. Generate high-volume data **from a rule-based generator**, scaling only the cardinality/columns needed for the workload; avoid pushing production copies to staging.

### 3.4. Do not use real customer names as arbitrary examples

Public figures' names or “fake-looking” names can cause confusion about whether a record is real. When a name field is needed, use `TEST_USER_A` or clearly test-marked values, unless testing Unicode/internationalization with a reviewed synthetic name set.

### 3.5. Do not generate phone numbers capable of receiving real SMS

A valid-looking phone string can accidentally belong to a real subscriber. For format validation tests, use a **mock/sandbox** environment, special numbers designated by the provider for testing with documented proof, or values blocked at the outbound connector. Never assume any arbitrary fake prefix is reserved in every country.

## 4. Synthetic test data lifecycle model

```mermaid
flowchart TD
    A[Test objective / data contract] --> B[Select synthetic method]
    B --> C[Create schema/rules/fixtures]
    C --> D[Validate invariants and provenance]
    D --> E[Seed isolated test environment]
    E --> F[Run functional/security/quality tests]
    F --> G[Test logs/artifacts/reporting]
    G --> H[Reset/expire/delete copies]
    H --> I[Verify cleanup and coverage]
    J[Allowed inputs / classification registry] --> B
    K[CI, sandbox, SaaS and AI boundaries] -.-> E
    L[Metadata audit / owner / policy version] -.-> D
    L -.-> I
```

### 4.1. Distinguish rule sources from record sources

A generator can use manually authored **schemas and business rules**: “total must be ≥ 0”, “order belongs to a tenant”, “shipment must belong to an order”. This differs from using **real customer records** as seeds. Data provenance must indicate which inputs the generator received, not merely the output name.

### 4.2. Synthetic assets also need identity and an owner

A JSON fixture in a Git repo, seed SQL in CI, test DB snapshot, and synthetic object file are **assets**. They can carry a `TEST_ONLY_SYNTHETIC_VERIFIED` label per internal policy, provided labels are backed by provenance/validation. Never mix production-derived data into the same fixture directory and label the entire folder synthetic.

### 4.3. CI artifacts are copies

Test failures can print object dumps, full API responses, HTML reports, screenshots, or database snapshots. When real data slips into tests, logs can spawn secondary copies that are very hard to recall. Therefore **test pipelines must be designed safely even if inputs are misclassified**: redact logs, limit artifact capture, scan for secrets, and enforce retention.

### 4.4. Cleanup goes beyond deleting rows in the test DB

Besides the DB, copies can exist in:
- Docker volumes/container layers.
- Object storage buckets.
- Broker topics/DLQs.
- Search indexes/feature stores.
- CI caches and build artifacts.
- Screenshots/snapshot tests.
- SaaS sandbox tenants.
- Test webhook queues.
- Logs/traces/metrics and backups.
- Local developer downloads/notebooks.

Do not record “test data deleted” after merely truncating a single table.

## 5. Test data classification and provenance trustworthiness

### 5.1. Suggested statuses

| Status | Intended use | Notes |
|---|---|---|
| `SYNTHETIC_RULE_BASED_VERIFIED` | Fixtures from independent rules, within test scope | Can still contain real tokens due to pipeline error |
| `SYNTHETIC_HANDCRAFTED_VERIFIED` | Unit/contract/security tests | Must verify not copied from prod |
| `SYNTHETIC_MODEL_GENERATED_REVIEWED` | Distribution/ML tests | Requires privacy leakage assessment |
| `PRODUCTION_DERIVED_RESTRICTED` | Approved exception tests | Do not downgrade label merely due to masking |
| `MASKED_PRODUCTION_PENDING_REVIEW` | Do not release/replicate until reviewed | Quasi-identifiers still exist |
| `UNKNOWN_PROVENANCE` | Quarantine/review | Do not treat as anonymous |
| `TEST_FIXTURE_WITH_LIVE_CREDENTIAL` | Security incident/secrets response | Block from commit/sharing |
| `EXTERNAL_SYNTHETIC_DATASET` | Vendor/open-source dataset | Check license, content, provenance |
| `DEPRECATED_FIXTURE` | Do not create new tests from it | Review existing copies/cleanup |

This is an **illustrative taxonomy**, not a mandatory labeling standard. The key requirement is **not failing open** when provenance is undetermined.

### 5.2. Example manifest

```yaml
fixture_ref: DELIVERY_KPI_SYNTHETIC_V3
generation_method: RULE_BASED
provenance:
  production_records_used: false
  production_identifiers_used: false
  learned_generator_from_production: false
  approved_schema_ref: delivery_events_v3
  rules_ref: delivery_business_constraints_v2
purpose_refs:
  - tenant_isolation_integration_test
  - weekly_kpi_boundary_test
classification_ref: TEST_ONLY_SYNTHETIC_VERIFIED
scope:
  tenants: [TENANT-TEST-A, TENANT-TEST-B]
  records: 48
  external_dispatch_enabled: false
  endpoints: test_only
determinism:
  seed_ref: stable_nonsecret_seed_v3
  clock_ref: frozen_business_clock_v1
validation:
  schema: PASS_FOR_LISTED_FIXTURE
  relationships: PASS_FOR_LISTED_FIXTURE
  pii_secrets_scan: PASS_FOR_CONFIGURED_RULES
  leakage_scope: not_applicable_to_rule_only_source
owner_ref: qa_data_platform
retention_policy_ref: ephemeral_test_fixture
status: illustrative_only
```

**Note:** `PASS` values are manifest format examples, **not proof that tests have executed**. For rule-based data using no production training, you do not need memorization testing like model-fitted data, but you must still scan for **credentials, endpoints, and accidental real identifiers**.

### 5.3. Generators trained on real sources are a data processing activity

If a production dataset is used to fit a GAN/VAE/LLM/tabular synthesizer, the very act of **feeding the source into training** may constitute data processing/sharing requiring purpose, access, retention, and legal review. Synthetic output can contain information leakage. You cannot “legitimize” copying raw production to SaaS just because the model is asked to produce synthetic output.

### 5.4. Classify by content, not by tool name

A repository with a `synthetic` folder containing a production SQL dump must still be handled as production-derived sensitive data. Conversely, a JSON fixture with test markers can be used more broadly **after** appropriate validation and policy approval.

### 5.5. Manage source, generator model, and output separately

These three assets have distinct lifecycles:
- **Training/source dataset:** May contain PII and carries strict restrictions.
- **Generator/model artifact:** Can memorize and regenerate training information; not public by default.
- **Synthetic output:** Requires privacy/utility validation based on generation method, audience, and use case.

Do not delete the source and claim the generator definitely retains no information about it.

## 6. Threat model for Synthetic test data

### 6.1. Trust boundaries

```mermaid
flowchart LR
  A[Approved schema and test rules] --> B[Generator in controlled environment]
  C[(Production source: restricted)] -->|Exception only| D[Reviewed derived-data process]
  D --> B
  B --> E[Provenance and safety validation]
  E --> F[(Synthetic fixture registry)]
  F --> G[Local development]
  F --> H[CI/test containers]
  F --> I[Staging/sandbox]
  G --> J[Logs, caches, snapshots]
  H --> J
  I --> K[Vendor / SaaS sandbox]
  I --> L[AI test endpoint]
  M[Policy, owner, retention and cleanup] -.-> E
  M -.-> J
  M -.-> K
  M -.-> L
```

### 6.2. Common risks

- Seed file copied from customer table with only a few names changed.
- Faker generates emails at a real company domain or phone numbers belonging to real recipients.
- Test requests send email/SMS/push notifications through production providers.
- Fixture reuses a production API key, OAuth token, or signed URL.
- Multi-tenant identifiers collide with production.
- Test tool creates real orders or real charges through an external API.
- LLM generation prompt includes raw source data.
- Generator fitted on production memorizes rare rows.
- Synthetic output has a small population and uniqueness enabling re-identification.
- Cloud sandbox has permissions to read production buckets or KMS.
- Seed script runs against the production environment by mistake.
- DB migrations/cleanup accidentally truncate a shared resource.
- Test failure prints full DTO containing secrets.
- Developer copies fixture/source dump into repo, chat, ticket, or notebook.
- CI artifacts/backups retain data beyond its intended purpose.
- Dataset is overly “clean,” skipping error paths and creating false confidence.

### 6.3. System-driven threats, not just malicious actors

A test can accidentally send fake invoices to real mailboxes; a provider can process/bill charges; notifications can reach customers, causing confusion. Even without an attacker, this is a **data processing and operational incident**. Design must prevent real-world outbound actions via isolation, sandbox credentials, fake transports, and destination allowlists.

### 6.4. Actors in the model

| Actor | Capability | Risk |
|---|---|---|
| Dev/test engineer | Seeds, inspects fixtures, runs scripts | Accidentally copies source/commits files |
| CI runner | Accesses secrets, executes tests, writes artifacts | Leaks credentials/logs |
| QA SaaS vendor | Receives test payloads/data | Unauthorized onward processing |
| ML generator operator | Fits data/model, exports outputs | Memorization/purpose drift |
| App/test service identity | Calls DB/notifications | Production action due to misconfiguration |
| Compromised dependency | Observes payloads/build env | Exfiltration/outbound requests |
| Workspace collaborator | Clones repo/views logs | Unintended data sharing |
| Incident responder | Downloads evidence | Creates new copies in tickets/local folders |
| Synthetic consumer | BI/AI/client | Infers from rare training records |

### 6.5. Threat model with measurable objectives

Do not simply write “uses fake data.” Require concrete evidence:
- Fixture provenance uses no production records.
- No real credentials/hostnames/recipients.
- Test workloads lack production IAM/network access beyond approved permissions.
- Output schema/relationships/edge cases pass.
- Logs/CI artifacts contain no synthetic secret markers or raw source data.
- Generators trained on real data (if any) have passed leakage evaluation.
- Cleanup, TTL, and copy inventory are verified within scope.

## 7. Generating datasets from schemas, invariants, and state machines

### 7.1. Valid schema is a necessary condition

Test data must conform to:
- Data types: numeric, text, UUID, timestamp, enums.
- Required/nullable/unique constraints.
- Min/max lengths, currency precision.
- Foreign keys and index/selectivity effects.
- Allowed state transitions.
- Time invariants and timezone.
- Tenant/owner scope.
- Classification tags and lifecycle state.

If the database rejects a fixture immediately due to schema errors, the test never reaches the business behavior under verification.

### 7.2. Business invariants

Example order system:

```text
INVARIANT-01: order.tenant_ref == customer.tenant_ref.
INVARIANT-02: shipment.order_ref refers to an existing order.
INVARIANT-03: order.total >= 0 for ordinary order flow.
INVARIANT-04: delivered_at exists iff a valid delivered event exists.
INVARIANT-05: cancelled order cannot be shipped without domain correction.
INVARIANT-06: payment.currency is an approved ISO-like code in test config.
INVARIANT-07: idempotency key prevents duplicate charge when retried.
INVARIANT-08: exported KPI contains no customer_contact fields.
INVARIANT-09: test ID namespace cannot coincide with production IDs.
INVARIANT-10: tenant A cannot read rows belonging to tenant B.
```

`INVARIANT-03` may have **valid exceptions** (refund, adjustment), so do not turn every simulated rule into a DB CHECK constraint when the real domain permits negative values. Synthetic data must reflect **confirmed rules**, not arbitrary assumptions.

### 7.3. State machines instead of random statuses

An order may transition through `CREATED → CONFIRMED → PAID → SHIPPED → DELIVERED`; cancellations/returns have distinct rules. Generating statuses randomly and independently of event times yields meaningless datasets. Generate **intentional transition sequences**; separate invalid-sequence fixtures to test rejection.

### 7.4. Relational graph

```mermaid
erDiagram
    TEST_TENANT ||--o{ TEST_CUSTOMER : owns
    TEST_TENANT ||--o{ TEST_ORDER : owns
    TEST_CUSTOMER ||--o{ TEST_ORDER : places
    TEST_ORDER ||--o{ TEST_ORDER_ITEM : contains
    TEST_ORDER ||--o{ TEST_SHIPMENT : ships
    TEST_SHIPMENT ||--o{ TEST_DELIVERY_EVENT : emits
    TEST_ORDER ||--o{ TEST_PAYMENT_ATTEMPT : has
```

Relationships are illustrative only. Generators must create **parents before children**, preserve keys, maintain tenant scopes, and check for orphan records; when testing invalid foreign keys, use separate fixtures rather than mixing them into happy-path seeds.

### 7.5. Temporal data

Test:
- Events at 23:59/00:01 and day/week/month boundaries.
- UTC and local business timezones.
- DST in regions observing DST.
- Event time differing from ingestion time.
- Late/out-of-order/duplicate events.
- Corrections/retractions.
- Expired tokens and deletion retention deadlines.
- Clock skew/rounding.

Use a **fixed clock and explicit timezone** so tests remain stable and independent of CI run date.

### 7.6. Some fields do not need to “look human”

In email parser tests, a reserved domain may suffice; OTP routing tests do not need real phone numbers; object storage permission tests only need opaque synthetic IDs. **Do not fabricate realistic personal profiles** merely to make fixtures look lively.

## 8. Designing data contracts for fixtures

### 8.1. Sample contract

```yaml
fixture_product_ref: SHIPPING_SECURITY_TEST_V4
owner_ref: qa_security_platform
purpose_refs:
  - spring_boot_integration
  - row_level_tenant_isolation
  - kpi_dedup_and_export
schema_ref: shipping_schema_v4
classification_ref: SYNTHETIC_RULE_BASED_VERIFIED
allowed_entities:
  - test_tenant
  - test_order
  - test_shipment
  - test_delivery_event
required_scenarios:
  - on_time_delivery
  - late_delivery
  - duplicate_delivery_event
  - cancelled_before_shipment
  - cross_tenant_access_denied
  - missing_optional_value
generation:
  method: deterministic_rule_factory
  seed: 20261130
  fixed_clock_utc: 2026-11-30T00:00:00Z
  source_production_records: none
  source_production_identifiers: none
  tenant_prefix: TENANT-TEST
delivery:
  external_dispatch: disabled
  real_payment_processing: disabled
  provider_mode: sandbox_or_mock
validation:
  reject_unexpected_fields: true
  check_foreign_keys: true
  scan_real_secrets: true
lifecycle:
  storage: isolated_test_database
  reset_strategy: recreate_schema_or_transactional_cleanup
  retention_ref: ephemeral_test_data
status: illustrative_only
```

This config describes **expectations**. IAM controls, secret scans, and validations do not magically enforce themselves just because YAML has `scan_real_secrets: true`.

### 8.2. Contract as an interface between developers and QA

When a new field is added to the production schema, do not grab a sample record from production and paste it into a fixture. Instead:
1. Evaluate the field's meaning and classification label.
2. Update the corresponding synthetic rules.
3. Choose fixtures with or without the field depending on the test.
4. Validate backward compatibility and unknown-field handling.
5. Do not expand data sharing or retention beyond the purpose.

### 8.3. Generate data with verifiable constraints

A record matching JSON Schema or database constraints can be structurally valid yet semantically wrong. You need all five:
- **Syntactic validation**: type/required/format.
- **Relational validation**: FK/uniqueness/tenant.
- **Semantic validation**: states, monetary math, time, eligibility.
- **Security validation**: data origin, secrets, outbound recipients.
- **Fitness validation**: cases sufficient to exercise code paths.

### 8.4. Dataset versions and migrations

A new schema migration can break old fixtures. Pin fixture versions to app/schema versions and provide **pre-migration synthetic** fixtures for migration testing. Do not use a raw production backup just because migrations are hard to recreate.

## 9. Coverage: happy paths, edge cases, and negative paths

### 9.1. Coverage matrix by category

| Category | Example | Bug to detect |
|---|---|---|
| Typical | 1-item order, delivered on time | Standard logic |
| Boundary | Amount 0, max allowed, empty list | Off-by-one/range |
| Null/optional | Missing optional note | NPE/validation |
| Invalid type | Wrong enum, oversized text | Reject unsafe input |
| Unicode | Vietnamese diacritics, emoji, combining marks | Encoding/truncation |
| Time | Day/week boundary, DST, leap day | Bucketing/time math |
| Duplicate | Same event ID twice | Idempotency |
| Out-of-order | Event version 4 before 3 | State monotonicity |
| Retry/timeout | Response lost after successful write | Duplicate side effects |
| Concurrent | Multiple orders updated in parallel | Race conditions |
| Cross-tenant | Tenant A requests B's record | Authorization |
| Wrong-purpose export | Analyst asks for raw contacts | Release gate |
| Stale/deleted | Restore older snapshot | Deletion replay |
| Encrypted export | Wrong KMS grant | Access denial |
| Error/logging | Fake secret marker in error DTO | No sensitive logging |
| External sandbox | Notification provider test endpoint | No real dispatch |
| Statistical | Rare cohort, skewed distribution | Bias/inference/algorithm behavior |
| Scale | 10⁵+ synthetic events | Performance/memory behavior |
| Schema drift | Unknown personal field | Allowlist rejection |
| File format | CSV special chars/formulas | Serialization security |

### 9.2. Distinguish “rare valid” from “invalid”

An amount of 0 can be valid (free order); a negative amount can be valid for a refund though not an ordinary order; a null optional field differs from a missing required field. Fixtures must state the **expected result/validation error**, avoiding mixing invalid data into normal seeds.

### 9.3. Every edge case needs an oracle

Creating a duplicate event is useless if the test does not assert that the order count increments only once. Creating two tenants is useless if the test does not assert an unauthorized response. You need **Given–When–Then** and expected states, not just fixture counts.

### 9.4. Combinatorial testing prevents case explosion

If 10 flags each take 2 values, full combinations yield 1,024 cases; with more flags, factorial growth accelerates rapidly. You can use **pairwise/combinatorial sampling** for certain interactions plus mandatory high-risk combinations, without assuming pairwise covers all security states.

### 9.5. Distribution depth required per test layer

- Unit tests: a few easy-to-read, deterministic records.
- Integration: sufficiently rich DB/event relationships.
- Contract tests: schema and error paths.
- Security tests: negative/cross-tenant/credentials.
- Load tests: scale/cardinality/skew matching workload.
- ML tests: distributional properties, rare groups, and bias.
- DR tests: restoring deleted/revoked synthetic records.

A single generator does not have to satisfy every need; separate **fixture profiles** by purpose.

## 10. Choosing synthetic data methods: from simple to complex

### 10.1. Handcrafted fixtures

For example, 5 shipments containing one duplicate and one late event, written explicitly in the test. Advantages: **readable, easy to debug**, minimal dependencies, ideal for unit/negative tests. Disadvantage: insufficient coverage if not supplemented.

### 10.2. Rule-based generators

Generators produce values following defined schemas, constraints, and distributions, scaling to hundreds of thousands of records. Great for integration/performance when **no production source is needed**. Risk: incorrect distribution or state assumptions.

### 10.3. Faker-style generators

Useful for generating formatted strings/addresses/names, but must use **test-only domains, no real dispatch, provenance tracking, and validators**. Do not treat “looks realistic” as proof that values do not collide with real people.

### 10.4. Property-based generation

Frameworks generate diverse inputs satisfying constraints and shrink failing cases to minimal examples. Useful for business invariants, parsers, serialization, filtering, and authorization. Does not replace rule-based fixtures for exact expected SQL rows when deterministic external state is needed.

### 10.5. Statistical/tabular synthesizers

A synthesizer can learn distributions/relationships from real data or reference synthetic data. If trained on production, you must verify **training source, purpose/permission, model privacy, memorization, exact copies, rare rows, membership/attribute inference, and utility/bias**. Do not label output anonymous by default after “fit and sample.”

### 10.6. LLM-generated fixtures

An LLM can be asked to generate **unusual cases from schemas and rules containing no production data**, followed by output validation. Never pass raw production records, secrets, or endpoint credentials in prompts. Do not trust the model to produce valid JSON or avoid PII without verification.

### 10.7. Hybrid strategy

For example:
- Handcrafted 20 canonical test cases.
- Rule-based scale/relationship generator.
- Property-based fuzzing for parsers/authorization predicates.
- Synthetic-only stress payloads.
- Statistical data with explicit utility/privacy review when needed for ML.

**The simplest approach that achieves the objective** is usually easier to govern than a complex generative model requiring sensitive training data.

## 11. Deterministic seeds, clocks, and reproducibility

### 11.1. A seed is a generation input, not a secret

A generator using `seed = 20261130` can produce the same pseudo-random sequence within the same library/algorithm version. This helps reproduce bugs, but never use a deterministic pseudo-random seed to generate **secrets, production tokens, signing keys, or real passwords**.

```text
test_fixture_identity =
  (fixture_contract_version,
   generator_version,
   deterministic_seed,
   fixed_clock,
   scenario_ref,
   tenant_namespace)
```

When a test fails, log the **seed and scenario ref** safely (without dumping entire raw records). If using property-based testing, store the seed/counterexample per fixture policy.

### 11.2. A seed alone does not guarantee stability across versions

Even with the same seed, changing:
- The PRNG algorithm,
- Library/locale/version,
- Number of random calls in the generator,
- Collection iteration order,
- Thread scheduling, or
- Timezone/clock or dependency responses

can alter results. Pin generator versions, enforce deterministic iteration order, or use **golden fixtures** for tests requiring exact outputs.

### 11.3. Fixed clock

Avoid calling `Instant.now()` in every fixture creation step because CI runs at different times. Inject `java.time.Clock` into services/factories so you can test “one day before expiry” and “exact expiry boundary” with frozen time.

```java
// Java 17+; fixed clock for deterministic test scenarios.
Clock frozenClock = Clock.fixed(
    Instant.parse("2026-11-30T00:00:00Z"),
    ZoneId.of("UTC")
);
Instant now = frozenClock.instant();
Instant expiredAt = now.minusSeconds(1);
Instant notYetExpiredAt = now.plusSeconds(1);
```

Timezone tests must pass an explicit `ZoneId`; never rely on the CI runner's or developer OS's default timezone.

### 11.4. Opaque test identifiers

Use prefixes such as `TENANT-TEST-A`, `ORDER-TEST-0001`, `CUSTOMER-TEST-0001` and separate databases/namespaces from production. If the system only accepts UUIDs, generate UUIDs within the **test context** while still enforcing account/network separation; a random UUID does not distinguish production from test without provenance.

### 11.5. Determinism and fuzzing can coexist

- Canonical regression: fixed seed.
- Property-based random test: seed can vary across runs, **report seed on failure**.
- Chaos/performance: controlled randomness, record workload profile/version.
- Security negative tests: fixed seed for known bypass attempts, plus broader fuzzing per threat model.

Never use `new Random()` without logging the seed and end up unable to reproduce a production-like failure.

### 11.6. Aggregate test metrics

When testing weekly KPIs, do not just assert that a snapshot file has 10 rows; assert the **correct numerator/denominator**, no double-counting of duplicates, proper timezone handling, and no leakage from Tenant B into A. A reproducible seed enables asserting exact results, which must be defined by business logic rather than blindly accepting whatever the generator emits.

## 12. Java: rule-based test data factory

The example below illustrates **Java 17+** without using a production database or PII. In a real project, place types/imports in a test package, use real business domain models, and apply approved constraints.

### 12.1. Controlled models and factory

```java
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

record TestShipment(
    String tenantRef,
    String shipmentRef,
    String orderRef,
    String regionGroup,
    Instant promisedAt,
    Instant deliveredAt,
    String status,
    int eventVersion
) {}

final class ShipmentFixtureFactory {
    private final Clock clock;

    ShipmentFixtureFactory(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    TestShipment deliveredOnTime(String tenant, int seq) {
        Instant base = clock.instant();
        return new TestShipment(
            testTenant(tenant),
            "SHIP-TEST-" + tenant + "-" + seq,
            "ORDER-TEST-" + tenant + "-" + seq,
            "REGION-TEST-LARGE",
            base.plusSeconds(3600),
            base.plusSeconds(1800),
            "DELIVERED",
            1
        );
    }

    TestShipment deliveredLate(String tenant, int seq) {
        TestShipment original = deliveredOnTime(tenant, seq);
        return new TestShipment(
            original.tenantRef(),
            original.shipmentRef(),
            original.orderRef(),
            original.regionGroup(),
            original.promisedAt(),
            original.promisedAt().plusSeconds(600),
            "DELIVERED",
            1
        );
    }

    private String testTenant(String tenant) {
        if (!List.of("A", "B").contains(tenant)) {
            throw new IllegalArgumentException("Unsupported test tenant");
        }
        return "TENANT-TEST-" + tenant;
    }
}
```

**Key point:** The factory generates no names/phones/addresses because the KPI test does not need them. It explicitly validates the tenant namespace and uses a fixed clock. `shipmentRef` is a fake business key, not a credential or real person.

### 12.2. Why not hardcode production-like identifiers?

If a test service calls an external carrier/payment provider, a production-looking order code could be matched in the live system. Combine:
- Test-only prefixes.
- Sandbox/mock integrations.
- Separate test credentials.
- Explicit environment guards.
- Source/destination allowlists.
- No-real-dispatch flags.
- Test payload markers.

**A prefix alone is insufficient** if the outbound endpoint is still production.

### 12.3. Create named edge cases

Instead of `randomShipment()` generating unpredictable statuses, use:
- `deliveredOnTime`.
- `deliveredLate`.
- `cancelledBeforeDispatch`.
- `duplicateDeliveredEvent`.
- `outOfOrderCorrection`.
- `missingOptionalRegion`.
- `crossTenantShipment`.

Factory method names should express the **test objective and expected outcome**.

### 12.4. Sample JUnit assertions

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

class ShipmentFixtureFactoryTest {
    private final Clock clock = Clock.fixed(
        Instant.parse("2026-11-30T00:00:00Z"),
        ZoneOffset.UTC
    );

    @Test
    void deliveredOnTimeIsAValidSyntheticShipment() {
        var factory = new ShipmentFixtureFactory(clock);
        TestShipment shipment = factory.deliveredOnTime("A", 1);

        assertEquals("TENANT-TEST-A", shipment.tenantRef());
        assertTrue(
            !shipment.deliveredAt().isAfter(shipment.promisedAt())
        );
        assertEquals("SHIP-TEST-A-1", shipment.shipmentRef());
        assertEquals("DELIVERED", shipment.status());
    }

    @Test
    void lateShipmentIsStrictlyAfterDeadline() {
        var factory = new ShipmentFixtureFactory(clock);
        TestShipment shipment = factory.deliveredLate("B", 9);

        assertTrue(shipment.deliveredAt().isAfter(shipment.promisedAt()));
        assertEquals("TENANT-TEST-B", shipment.tenantRef());
    }
}
```

These are unit tests for the fixture itself, **not yet** tests of data access or application services. Passing fixture tests only proves the generator produces samples matching assertions; you must use them to verify downstream layers.

### 12.5. Separate test factories from production models

Do not place test-only seeds, fake credentials, or bypass flags in production code paths. Place factories in `src/test/java` or a test-support module per build configuration; do not package them into production artifacts without a valid purpose.

### 12.6. Avoid race conditions in random generation

A shared mutable `Random` across parallel tests can produce non-deterministic results due to thread scheduling. Create per-scenario/per-test generators or derive independent seeds from test IDs; when concurrency itself is under test, control scheduling and expected semantics.

## 13. Spring Boot: integration testing with an isolated test database

### 13.1. Approach

An integration test can boot the Spring Boot application pointing to a PostgreSQL test container instead of the production database. This verifies:
- Schema/migrations.
- Repository/JPA/SQL behavior.
- Transaction boundaries.
- Constraints/FKs/role-based RLS.
- Queries and API behavior.
- Cleanup/reset.

### 13.2. Testcontainers example

```java
// Pseudocode-near-compilable Spring Boot + JUnit 5 + Testcontainers.
// Requires proper dependencies, imports, schema migrations and
// environment policies. Never pass production secrets into the test.

@SpringBootTest
@Testcontainers
class ShippingRepositoryIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16")
            .withDatabaseName("synthetic_integration")
            .withUsername("test_user")
            .withPassword("test_only_local_password");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", postgres::getJdbcUrl);
        props.add("spring.datasource.username", postgres::getUsername);
        props.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void repositoryFiltersByVerifiedTenantScope() {
        // Arrange: insert TENANT-TEST-A and TENANT-TEST-B fixtures.
        // Act: query using server-verified tenant A context.
        // Assert: A rows returned; B rows absent.
        // In RLS tests, verify actual database runtime role,
        // not only application WHERE filtering.
    }
}
```

`test_only_local_password` is an illustrative sandbox string, **not** a suggestion to hardcode production credentials. In real projects, use appropriate test runtime secrets, avoid logging passwords, and never mount production cloud credentials into tests.

### 13.3. Networking and permissions remain safety conditions

Testcontainers spinning up a test DB does not prevent the application from calling other production API endpoints via default config. Test profiles must:
- Override all external integrations to mocks/sandboxes.
- Isolate networks/credentials/buckets.
- Fail fast if production hostnames or resource refs appear.
- Disable real payment/SMS/email dispatch.
- Enforce strict config validation.
- Bound container/volume lifecycles.

### 13.4. When to run on the actual database engine

H2 or mocked repositories may not reflect PostgreSQL dialects, collations, timestamp semantics, RLS, JSON operators, or transactional behavior. For **database-specific controls**, run the matching engine/version in an isolated environment. Never use the production DB directly to test RLS just because it is “most realistic.”

### 13.5. Combine logic testing with actual auth

A `findByTenantRef("A")` test only proves the repository filters by parameter A. Security tests must verify that actor A cannot switch tenant context to B, including via raw SQL, ORM, or connection pools if within the threat model.

### 13.6. Post-test cleanup

Container shutdown may remove the DB container, yet volumes, CI caches, and diagnostic dumps/logs can persist. Design cleanup/retention in the test executor, and never run `DROP DATABASE` against a URL not verified as test-only.

## 14. SQL: seeding synthetic relational data and constraints

### 14.1. Minimal schema for KPI/tenant tests

```sql
-- Illustrative synthetic-only tables.
-- Do not execute destructive setup against production.
CREATE TABLE test_tenants (
    tenant_ref text PRIMARY KEY
);

CREATE TABLE test_orders (
    tenant_ref text NOT NULL REFERENCES test_tenants(tenant_ref),
    order_ref text NOT NULL,
    amount_minor bigint NOT NULL CHECK (amount_minor >= 0),
    currency text NOT NULL,
    PRIMARY KEY (tenant_ref, order_ref)
);

CREATE TABLE test_shipments (
    tenant_ref text NOT NULL,
    shipment_ref text NOT NULL,
    order_ref text NOT NULL,
    promised_at timestamptz NOT NULL,
    delivered_at timestamptz,
    status text NOT NULL,
    PRIMARY KEY (tenant_ref, shipment_ref),
    FOREIGN KEY (tenant_ref, order_ref)
        REFERENCES test_orders(tenant_ref, order_ref)
);
```

The composite foreign key keeps a shipment tied to an order **of the same tenant**. This model simplifies the business domain; production may have different rules, so design according to requirements.

### 14.2. Seeding with explicit test IDs

```sql
INSERT INTO test_tenants (tenant_ref)
VALUES ('TENANT-TEST-A'), ('TENANT-TEST-B');

INSERT INTO test_orders
    (tenant_ref, order_ref, amount_minor, currency)
VALUES
    ('TENANT-TEST-A', 'ORDER-TEST-A-001', 150000, 'VND'),
    ('TENANT-TEST-B', 'ORDER-TEST-B-001', 210000, 'VND');

INSERT INTO test_shipments
    (tenant_ref, shipment_ref, order_ref,
     promised_at, delivered_at, status)
VALUES
    ('TENANT-TEST-A', 'SHIP-TEST-A-001', 'ORDER-TEST-A-001',
     '2026-11-30T09:00:00Z', '2026-11-30T08:30:00Z', 'DELIVERED'),
    ('TENANT-TEST-B', 'SHIP-TEST-B-001', 'ORDER-TEST-B-001',
     '2026-11-30T09:00:00Z', '2026-11-30T10:00:00Z', 'DELIVERED');
```

Fake timestamps and amounts are illustrative only; **do not treat values as real business figures**. Prefixing tables with `test_` reduces confusion, yet **does not replace environment/network permissions**.

### 14.3. Verifying referential integrity

```sql
SELECT s.tenant_ref, s.shipment_ref
FROM test_shipments s
LEFT JOIN test_orders o
    ON o.tenant_ref = s.tenant_ref
   AND o.order_ref = s.order_ref
WHERE o.order_ref IS NULL;
```

Expected result: **0 rows** for a valid seed. SQL constraints help, but tests may still need verification when migrations or loaders temporarily disable constraints. Do not ignore verification results.

### 14.4. Verifying business tenant isolation

```sql
-- Template only: tenant value must come from trusted context.
SELECT shipment_ref
FROM test_shipments
WHERE tenant_ref = :server_verified_tenant;
```

To test security, add **unauthorized requests** where Tenant A tries passing Tenant B, and test the effective DB role/RLS if the system relies on RLS. Do not treat a hardcoded WHERE clause as complete security proof.

### 14.5. Create separate invalid fixtures

Foreign-key violations, duplicate primary keys, negative amounts, or invalid statuses belong in **separate tests asserting rejection**. Never mix them into shared seeds and cause unrelated integration tests to fail unpredictably.

### 14.6. Do not rely on `TRUNCATE ... CASCADE` in non-isolated environments

`TRUNCATE ... CASCADE` can wipe data in related tables. Allow cleanup only when **verified environment = test-only**, scoped DB/role, and reviewed statements. Production or shared DBs must never grant test generators arbitrary reset privileges.

### 14.7. Testing migrations with synthetic snapshots

If an old schema stored `phone` and the new schema drops it, create a synthetic pre-migration fixture containing a placeholder field; test upgrade/rollback and cleanup. You do not need to copy a production dump to test routine migrations.

## 15. API contracts and synthetic payload validation

### 15.1. Contract tests do not need real subjects

To verify the API returns HTTP `403` when Tenant A reads B's order, fake IDs and fake claims suffice. Test **status codes, absence of sensitive data in response bodies, cache behavior, and server-side authorization**, not real names or contacts.

### 15.2. Sample JSON payload

```json
{
  "fixture_ref": "ORDER_SYNTHETIC_V2_001",
  "tenant_ref": "TENANT-TEST-A",
  "order_ref": "ORDER-TEST-A-001",
  "currency": "VND",
  "amount_minor": 150000,
  "status": "CONFIRMED",
  "items": [
    {
      "sku_ref": "SKU-TEST-0001",
      "quantity": 2,
      "unit_amount_minor": 75000
    }
  ],
  "metadata": {
    "synthetic_only": true,
    "scenario_ref": "ORDER_HAPPY_PATH"
  }
}
```

Omit contact/address fields if the tested endpoint only needs order totals. `metadata.synthetic_only` is a marker, **not authorization**: a production caller could attach this marker themselves, so never use it to bypass payment or security policies.

### 15.3. Schema and unknown fields

If test fixtures are generated from code and the production API gains a new field, avoid serializing full entities automatically. Use only approved DTOs and reject/ignore unknown fields per contract; test **backward/forward compatibility** in a controlled way.

### 15.4. Testing multi-format roundtrips

When applications export CSV/JSON/Parquet:
- Preserve numeric precision/currency.
- Timezone/offset.
- Escaping Unicode, quotes, delimiters.
- CSV formula characters.
- Null vs zero vs absent.
- Nested arrays/multi-row relationships.
- File metadata/hidden fields.
- No synthetic secret markers in logs.
- Recipient/tenant scoping.

In particular, exporting CSV from synthetic data enables testing **serialization security** without needing a real customer file.

### 15.5. External API sandboxes

A fake email `test-user@example.test` is test-friendly, yet if the mail client sends over the internet, the system still incurs unwanted side effects (bounces, logging, rate limits, quota). Mock the transport or use a sandbox endpoint with documented credentials and approved routing. **Do not rely on DNS test domains as the sole safeguard.**

## 16. Test data builders and fixture composition

### 16.1. Builders with safe defaults

A builder should produce a **minimal valid object** by default, with edge cases explicitly overridden. Avoid `new Customer()` silently loading a “sample customer” from a production DB.

```java
final class OrderTestBuilder {
    private String tenantRef = "TENANT-TEST-A";
    private String orderRef = "ORDER-TEST-A-001";
    private long amountMinor = 100000L;
    private String currency = "VND";
    private String status = "CREATED";

    OrderTestBuilder forTenant(String tenantRef) {
        if (!tenantRef.startsWith("TENANT-TEST-")) {
            throw new IllegalArgumentException("Test-only tenant required");
        }
        this.tenantRef = tenantRef;
        return this;
    }

    OrderTestBuilder withAmountMinor(long amountMinor) {
        this.amountMinor = amountMinor;
        return this;
    }

    OrderTestBuilder withStatus(String status) {
        this.status = status;
        return this;
    }

    TestOrder build() {
        return new TestOrder(
            tenantRef, orderRef, amountMinor, currency, status
        );
    }
}

record TestOrder(
    String tenantRef,
    String orderRef,
    long amountMinor,
    String currency,
    String status
) {}
```

This is a **test helper illustration**; it lacks comprehensive state validation. When testing invalid orders, builders can expose an explicitly named invalid-only API rather than weakening normal factories.

### 16.2. Composable scenarios

```text
Scenario: HAPPY_PATH_DELIVERY
  tenants: [A]
  orders: 1
  shipments: 1
  deliveries: on-time

Scenario: CROSS_TENANT_DENY
  tenants: [A, B]
  orders: 2
  acting_principal: TENANT-TEST-A
  requested_order: ORDER-TEST-B-001
  expected: access denied, no B data in body/log/cache

Scenario: DUPLICATE_EVENT
  tenants: [A]
  shipment: one
  delivery_events: same event_ref twice
  expected: count contribution exactly once

Scenario: RETENTION_RESTORE
  synthetic record created at T0
  deleted at T1
  backup restored at T2
  expected: record not re-served after reconciliation
```

### 16.3. Fixture composition is not a business contract

Two individually valid builders can produce an invalid combination: order A with customer B, shipment delivered before creation, transaction currency mismatch. Validation at the **scenario/graph layer** must check cross-entity invariants.

### 16.4. Test failures must print safe identifiers

When assertions fail, printing `scenario_ref` and fake refs is sufficient for debugging. Never dump connection strings, tokens, or raw external provider payloads. If a fixture contains an invalid secret marker, log only that the marker was detected without echoing the actual credential.

## 17. Property-based, metamorphic, and mutation testing

### 17.1. Property-based testing

Instead of listing a few hardcoded values, define properties:

- A payment event with the same idempotency key never creates two charges.
- A tenant cannot read rows belonging to another tenant.
- Exports never contain fields outside the allowlist.
- Rates always lie in 0–1 when numerator/denominator are valid.
- Order totals are non-negative under ordinary order logic.
- Retention expiry revokes access per policy.
- Appending duplicate delivery events does not increase counts.
- Reordering out-of-order events does not change final state when event versions suffice.

### 17.2. Metamorphic relations

When no absolute oracle exists for every input, use relationships between outputs:

- **Permutation invariance:** Shuffling events does not change the final aggregate when event ordering semantics are properly applied.
- **Duplicate invariance:** Adding an event with a duplicate business key/version does not increment counts.
- **Tenant non-interference:** Adding records for B does not alter A's query results.
- **Conditional monotonicity:** Adding a new eligible delivery increases the denominator by one; does not apply if corrections/eligibility change.
- **Export projection:** Adding an unapproved source column does not alter the released output schema.
- **Deletion reconciliation:** Deleting a subject and restoring an old snapshot does not make the subject reappear via approved APIs after reconciliation.

### 17.3. Shrinking on failure

Property-based tools can shrink a failing input from 1,000 records down to two records. On failure, save the **minimal synthetic counterexample**, seed, and generator version; never save production-derived sources or credentials.

### 17.4. Mutation testing

If intentionally removing a tenant check in code still leaves security tests green, the test suite is insufficient. Mutation testing evaluates assertion strength in targeted modules; note that mutation tools have limitations and do not replace security reviews.

### 17.5. String/input fuzzing

Generate:
- Unicode combining marks, emoji, NULL bytes depending on protocol.
- Out-of-bounds field lengths.
- Deeply nested JSON.
- CSV separators/formula-like prefixes.
- Timestamp extremes.
- Malformed escaped strings.
- Very large collection sizes (within sandbox quotas).

Real PII content is not required to test parsers and input validation.

### 17.6. Seeds are evidence, not personal data

If a generator uses `seed = hash(real_customer_id)`, the seed can link to a real person and create correlation; use non-personal test seeds. Never store a customer ID in test reports merely to reproduce failures.

## 18. Generating large-scale data: distributions, correlations, and performance

### 18.1. Why uniform random rarely resembles real workloads

A test DB with exactly 1,000 orders per tenant, equal item counts, and uniformly distributed timestamps can miss:
- Hot partitions.
- High-volume top-N tenants.
- Heavy-tailed sizes.
- Sparse/rare categories.
- Skewed foreign-key fan-out.
- Highly correlated status/time values.
- Duplicate/retry spikes.
- Burst traffic and backfills.

If a performance test must simulate throughput or index selectivity, the data model needs a **workload profile** rather than simply “generate N rows.”

### 18.2. Profiles can derive from reviewed descriptions/aggregates

To avoid raw production data, workload models can rely on **high-level approved aggregate metrics**, such as daily order rates, median/mean items, and tenant volume skew. However, aggregates can still be sensitive for small groups/rare cohorts; conduct purpose/access/privacy reviews before feeding them to a generator.

### 18.3. Correlations matter

Do not generate delivery status and `delivered_at` independently if business rules link them. Do not generate negative refunds in a COMPLETED state if the domain forbids it. **Fidelity** is measured not only by single-column histograms, but also by **joint distributions, constraints, and event trajectories**.

### 18.4. High-volume seeds do not need realistic identities

A test of 5 million shipping events can use `SHIP-TEST-...` IDs, fixed test tenants, and synthetic timestamps. Generating contacts/addresses for all 5 million rows when testing the query planner is **over-generation**, increasing privacy and operational risks.

### 18.5. Deterministic scale profile

```yaml
synthetic_load_profile_ref: SHIPPING_LOAD_LARGE_V2
generator_ref: shipping_rule_generator_v4
seed: 20261130
record_counts:
  tenants: 250
  orders: 1000000
  shipments: 1200000
distributions:
  tenant_activity: intentionally_skewed
  items_per_order: bounded_right_skew
  delivery_lag_hours: domain_bounded
  duplicate_event_probability: test_defined
event_time:
  fixed_origin_utc: 2026-11-01T00:00:00Z
  window_days: 30
constraints:
  no_production_data: true
  no_external_dispatch: true
  max_test_database_ttl: policy_defined
verification:
  business_invariants: required
  p95_query_latency: test_target_defined
status: illustrative_only
```

These keys serve as a **learning profile** and exact probabilities/distributions cannot be inferred from names alone. A production performance project must supply approved numerical parameters and evidence.

### 18.6. Performance results depend on infrastructure

A valid generator does not guarantee production performance because networks, CPUs, disks, caches, concurrency, service limits, and query plans differ. Conclusions must state **scale/hardware/config/workload version**; never treat “synthetic test pass” as a universal SLO certification.

## 19. Model-generated synthetic data and memorization risks

### 19.1. Why learning from production is harder than rule-based generation

A tabular synthesizer or generative model fitted on real records can learn **useful distributions** while also memorizing rare/outlier records. Outputs lacking direct identifiers can still leak attribute/membership information or reconstruct quasi-identifier combinations.

Dedicated steps:
1. Source access/purpose/consent/legal review.
2. Minimize training input fields and records.
3. Sample/coarsen/clamp before training where appropriate.
4. Approved training environment/region/recipients.
5. Model artifact classification/retention.
6. Privacy attack assessment.
7. Output validity/utility/bias evaluation.
8. Recipient-specific release policy.
9. Provenance and usage restrictions.
10. Lifecycle and incident response if leakage is discovered.

### 19.2. Exact-copy and nearest-neighbor tests

Check whether outputs contain **identical copies** of source rows and measure distances to nearest records across relevant features. However:

- Exact matches can legitimately occur in small value spaces.
- Absence of exact matches **does not prove safety**.
- Close distances do not automatically signify risk when many valid duplicates exist.
- You must evaluate rare combinations and attacker capability/auxiliary data.

### 19.3. Membership inference

An attacker may try to infer whether an individual was in the training dataset by comparing models/outputs or statistical traits. Test according to the threat model and attacker capabilities. Never treat a single accuracy score from one attack implementation as proof of “zero inference risk.”

### 19.4. Attribute inference and linkability

If outputs contain age, rare region, purchase behavior, and timestamps, an observer with auxiliary data can infer a sensitive attribute. Replacing names with random names does not prevent pattern-based association.

### 19.5. Memorization via prompts or model weights

If you prompt an LLM to “generate 100 customer test rows similar to these 100 customer rows” and attach raw source data, **real raw data has already crossed the trust boundary**. Outputs can also echo text verbatim. Never rely on model output as a trusted redaction layer after sending out-of-scope source data.

### 19.6. Training-data leakage checks require domain expertise

A statistical disclosure/privacy specialist may be needed to evaluate:
- Model architecture/training process.
- Input/output feature sensitivity.
- Sampling temperature/memorization.
- Differential privacy if properly applied.
- Rare groups and nearest neighbors.
- Multiple release composition.
- Source population size.
- Recipient visibility and auxiliary data.

### 19.7. Do not equate “good synthetic utility” with good privacy

A generator that nearly copies real records achieves high similarity/utility yet high disclosure risk. Conversely, an overly noisy generator is safer under some threat models yet renders tests useless. You need **two independent reports**: utility/fidelity and privacy.

## 20. Differential privacy when learning/generating synthetic data

### 20.1. DP is a framework, not a marketing label

**Differential privacy (DP)** provides a quantitative bound (defined over neighboring datasets) on how much an output depends on a single unit's contribution. When using DP in training or release mechanisms, you must define the **protected unit, adjacency, sensitivity/contribution limits, ε/δ, privacy accountant, implementation, and repeated releases**.

### 20.2. DP-SGD does not automatically apply to every generator

Some models can be trained with DP-SGD or other mechanisms carrying proven guarantees under specific assumptions. However, **adding arbitrary Gaussian noise to data** or setting a `dp_enabled=true` flag proves nothing about DP guarantees. Mechanism selection, accounting, and utility tradeoffs require review.

### 20.3. User-level vs. record-level

A customer has 100 orders. Record-level protection covering one row is not equivalent to user-level protection covering all 100 orders of that customer. If the goal is protecting individuals, design contribution bounding and adjacency at the **person** level rather than treating each order as a separate subject.

### 20.4. Privacy budget and repeated datasets

If multiple synthetic releases/versions are generated from the same source population, privacy loss can accumulate depending on the mechanism and release method. Do not reset the privacy budget simply by changing a generator job or output filename.

### 20.5. DP does not replace purpose/authorization

Even when a generator achieves formal DP within a given scope, using production data for training still requires a valid purpose and processing rights; outputs still require recipient, utility, retention, and legal review. **DP does not authorize arbitrarily sending training data to unapproved SaaS platforms.**

### 20.6. When production-trained models are unnecessary

Most unit/integration/security tests only need rule-based synthetic data. Do not spin up a complex DP pipeline with production training just to test `HTTP 403` or SQL FK constraints. Use the tool with the **least data collection** that satisfies the use case.

## 21. Measuring synthetic data quality: validity, fidelity, and utility

### 21.1. Three distinct criteria

- **Validity:** Do records satisfy schemas, constraints, business rules, and state transitions?
- **Fidelity:** Do key statistical/relational properties resemble the reference workload?
- **Utility:** Does running target tests/analytic tasks catch the right bugs and yield useful results?

A high-fidelity dataset that violates FKs is useless for integration tests. A rule-based dataset with low fidelity to the real population can be extraordinarily useful for testing authorization.

### 21.2. Data contract scorecard

| Metric | Sample measurement | Limitation |
|---|---|---|
| Schema validity | % rows parsing/validating successfully | Does not prove business correctness |
| Referential integrity | FK/orphan violations | Does not measure privacy |
| Business invariants | % scenarios satisfying expected rules | Rules themselves may be misdefined |
| Scenario coverage | Checklist of test cases present | Having a case ≠ having an assertion |
| Code/branch coverage | Tests execute required paths | High coverage does not guarantee bug-free code |
| Mutation score | Tests catch code mutations | Depends on mutations attempted |
| Distributional fit | Compare histograms/quantiles | Misses multi-column correlations |
| Joint dependency fit | Check relationships/correlations | Does not prove privacy |
| ML task utility | Task performance delta | Easy to overfit benchmarks |
| Data leakage risk | Exact-copy/attack/re-identification assessments | Each test covers only specific attacks |
| Outbound safety | Test sinks receive no real dispatch | Does not cover uninstrumented provider paths |
| Cleanup compliance | Expired target copies deleted | Vendor copies may be unknown |

### 21.3. Distinguish metrics on synthetic vs. source populations

If a generator does not use production, there is no mandatory requirement to match every distribution to production. For performance workloads, reviewed aggregate properties can guide generation; for unit tests, **expected business behavior** matters more than resemblance.

### 21.4. Check false-pass rates

A happy-path-only dataset makes the test suite “pass cleanly” while never exercising 429, 500, retries, duplicates, dead-letters, stale tokens, or invalid auth. Track **negative scenario coverage**, not just total row counts.

### 21.5. Statistical tests can overfit samples

Comparing histograms on a few columns and declaring a dataset “production-like” ignores higher-order correlations and rare tails. A new generator batch can shift distributions and invalidate performance tests; require **versioned quality thresholds per workload**, rather than a single global score.

### 21.6. ML utility does not authorize sharing

A synthetic dataset generated from real sources may train a prototype well, yet if privacy leakage has not been evaluated, it cannot be sent to external vendors or open datasets. **Utility** and **privacy release** gates must remain independent.

## 22. Representativeness, bias, and long-tail cases

### 22.1. Uniform random ignores reality

In production, orders per tenant, products, regions, transaction frequencies, and latencies are rarely uniform. Synthetic data where “every customer looks alike” can cause:
- Search/index tests to look artificially faster than reality.
- ML evaluations to misjudge subgroup performance.
- Rate limiting/caching systems to never encounter hot tenants.
- Test suites to skip accessibility/language/format cases.
- Datasets to miss rare-but-critical safety conditions.

### 22.2. Testing logic without simulating real sensitive groups

Validation or fairness logic tests can use **fictional category values** and scenario cohorts without collecting real personal demographic data. If genuinely researching subgroup fairness, conduct domain/privacy reviews on how attributes are generated/evaluated, measurement bias, and whether synthetic models distort group experiences.

### 22.3. Internationalization data

Generate strings testing:
- Vietnamese diacritics, combining marks, multi-byte Unicode.
- Very long names (test values, not real people).
- Empty and whitespace-only strings.
- Non-Latin scripts/emoji where permitted by domain.
- Address components matching schema, without real residential addresses.
- Time zones, numeric formats, separators.
- Currency precision/exchange-rate handling with **hypothetical test rates**, never treated as live business rates.

### 22.4. Proactively generate rare events

If payment timeouts occur rarely in practice, random generators may never produce one within a few thousand records. Use mandatory **named scenarios** to test retry/idempotency, fraud/risk flags, hold/deletion conflicts, and DR restores; never expect randomness to hit rare conditions by chance.

### 22.5. Correlation and causality

If data generation makes `delivery_status` independent of `delivered_at`, analytics pipelines may learn false patterns. Conversely, unconditionally copying production correlations can carry over biases/rare relationships. Require **domain-approved relationships**, purpose-limited aggregates, and utility/privacy evaluation.

### 22.6. Fairness evaluation cannot rely solely on synthetic data

Synthetic data can support stress tests, but concluding a model is fair on a real population requires appropriate **evaluation methodology, governed representative data, and uncertainty analysis**. Never cite metrics on a fake dataset to claim real-world fairness.

## 23. Privacy validation for synthetic outputs

### 23.1. Validation by provenance

For **rule-only synthetic** data using no production sources:
- Check for no copied constants/real credentials.
- Check IDs/domains/test-only destinations.
- Check for unsafe outputs/links.
- Check for absence of accidental real personal records.
- Check generated text/metadata for production excerpts.

For **production-fitted generators**, additionally check:
- Training-data lineage/purpose.
- Exact/near-copy detection.
- Attribute/membership inference tests.
- Uniqueness/rare cohort analysis.
- Release composition/sample count.
- Generator model artifact access/retention.
- Privacy reviewer sign-off.

### 23.2. “No PII detected” does not mean anonymized

A scanner finding no emails/phone numbers does not prove the absence of sensitive associations via amounts, times, locations, IDs, or free-text. Evaluate based on **context and attacker knowledge**.

### 23.3. Accidental collisions with real people

If a generator creates random emails at a real domain, it may accidentally match a real mailbox. Use reserved test domains and block external dispatch. If a test requires actually receiving emails, use a **test-owned mailbox** with approval and lifecycle controls, never guessed addresses.

### 23.4. Canary/token patterns

A marker like `SYNTHETIC_TEST_MARKER_V4` can detect unexpected sinks, provided:
- Markers are not treated as proof of zero PII.
- They contain no real secrets.
- Markers do not reach production users.
- Logs/artifacts/backups/CI are all scanned.
- Alerts do not print raw sensitive matches.
- An unobservable sink is reported as `UNVERIFIED`, not PASS.

### 23.5. Quarantine unknown-provenance data

Found a `test_data.csv` file in staging with no manifest/provenance? Do not proceed to seed it to SaaS. Quarantine it, restrict permissions, investigate owner/creation history, scan per policy, and decide on destruction/retirement after review. Do not read/copy it widely just to “take a look.”

### 23.6. Controlling AI generator outputs

LLMs can emit URLs, hostnames, code, customer-like fields, or arbitrary free text. Enforce schema whitelists, field lengths, reserved namespaces, secret scanning, link/domain allowlists, and code reviews. Never run AI-generated SQL/scripts directly in production with high privileges.

### 23.7. Privacy scores are not certifications

A “95% privacy score” from a vendor/tool may measure only a narrow set of attacks. You must know the assumptions, metrics, coverage, training population, protected unit, and recipients. **Never use an unexplained score to classify output as PUBLIC.**

## 24. Testing security, multi-tenant isolation, and access control

### 24.1. Why synthetic data is ideal for security tests

Security negative tests deliberately attempt **unauthorized actions**. Using production PII makes those attempts risky. Two fake tenants and fake rows are sufficient to verify behavior along an access path.

### 24.2. Tenant A must not access B

```text
Given:
  Synthetic Tenant A has ORDER-TEST-A-001.
  Synthetic Tenant B has ORDER-TEST-B-001.
  Authenticated test actor belongs only to Tenant A.
When:
  Actor requests GET /orders/ORDER-TEST-B-001
  or filters/query/export with tenant=B.
Then:
  Server denies the read according to policy.
  Response body, cache, logs and telemetry contain no B data.
  No export job or downstream file for B is created.
```

### 24.3. RLS and session context

If PostgreSQL RLS uses a session property such as `app.tenant_ref`, derive tenant scope from **trusted backend identity**. An untrusted SQL user can `SET` session variables themselves in many setups; never treat a client-modifiable GUC as auth proof. Also test that connection pools do not retain stale tenant context.

### 24.4. Negative tests must check side effects

Returning HTTP `403` is insufficient if the backend has already:
- Logged an audit entry containing the raw target record.
- Created an export file before returning deny.
- Stored B's rows in A's cache.
- Dispatched a notification/webhook.
- Called an AI provider with raw B context.

Expected test outcomes include **no unauthorized side effects**.

### 24.5. Testing privileged/bypass paths

Database owners, superusers, `BYPASSRLS`, backup snapshot roles, and cloud object restores can bypass app-level guards. With a synthetic DB, safely test **effective permission chains** across SQL and the control plane; never elevate production privileges just for a demo.

### 24.6. Testing label/purpose enforcement

Create synthetic fixtures tagged `PUBLIC_TEST`, `INTERNAL_TEST`, `RESTRICTED_TEST`, then test:
- Unknown labels fail closed.
- Restricted classes cannot be exported to out-of-scope external sandboxes.
- Callers cannot self-modify labels to bypass controls.
- New schema fields require review.
- Purpose mismatches are denied.
- Expired approvals prevent jobs from continuing.

Labels are **test metadata**, while enforcement must verify against a trusted registry.

### 24.7. Anti-enumeration

When actor A guesses B's ID, response codes, timing, or metadata may reveal existence. Test allowed/denied behavior against domain policy, avoiding full error messages like `Order exists but belongs to Tenant B` when disallowed.

## 25. Synthetic secrets, credentials, and sensitive fields

### 25.1. Never use real credentials in fixtures

- Never commit production `API_KEY`, JWT refresh tokens, or OAuth client secrets.
- Never use real private keys or secret manager exports.
- Never copy production DB connection URLs.
- Never embed live signed URLs carrying real permissions.
- Never use real password hashes.
- Never store test secrets in snapshots or out-of-scope CI logs.

A test verifying “no credential logging” can use a **synthetic sentinel string** and assert the sentinel does not appear in sinks, instead of running tests with a production secret.

### 25.2. Fake token for unprivileged negative tests

Example:

```json
{
  "fixture_ref": "AUTH_LOGGING_NEGATIVE_V1",
  "headers": {
    "Authorization": "Bearer TEST_ONLY_NOT_A_VALID_TOKEN",
    "X-Test-Marker": "SYNTHETIC_CREDENTIAL_SENTINEL"
  },
  "expected": {
    "http_status": 401,
    "log_contains_authorization_value": false
  }
}
```

Fake tokens apply only in **isolated test auth setups**. Never send marker headers to real production endpoints. An app might accept any token in a mock auth test, so verify production auth behavior using an official test identity/issuer within sandbox scope when needed.

### 25.3. Secrets scanning

Scan:
- Source fixture directories.
- CI build/test artifacts.
- Logs/traces.
- JSON snapshots/screenshots.
- Test DB dumps/backups.
- Notification payloads.
- Vendor sandbox uploads.

Scanners have false positives and false negatives; never treat “no alerts” as absolute proof that no secrets remain.

### 25.4. Keys for encryption tests

A test may create a test-only encryption key via a sandbox KMS/emulator and verify encryption, decryption, and rejection of wrong principals. Never copy production key material for benchmarking. Test cleanup must never destroy shared production keys or lose DR data.

### 25.5. Production-like fields may require valid-format fake values

If the system validates token formats or JWT claims, use a test issuer/signing key **with zero production permissions**, along with a separate audience/environment. Never forge fake-signed JWTs and send them to a production auth server. Authentication tests may require more setup than simple unit fixtures; document the boundary clearly.

### 25.6. Secrets in SQL scripts

A `seed.sql` file can accidentally be committed with a live connection string if a developer copies production commands. Separate **SQL data fixtures** from **connection settings**, use test environment variables or a secrets manager, and scan during code review.

## 26. Synthetic test data for logging, telemetry, and audit

### 26.1. Test telemetry is a distinct data purpose

Logs/APM/SIEM frequently replicate requests, responses, and bind parameters to another system; therefore test **no raw PII/secret logging** using fake markers and inspect actual sinks.

### 26.2. Sample event

```json
{
  "event_type": "synthetic_security_test_run",
  "scenario_ref": "NO_CREDENTIAL_LOGGING_V2",
  "test_run_ref": "TEST-RUN-20261130-006",
  "pipeline_ref": "shipping-ci",
  "result": "PASS_IN_SCOPED_TEST",
  "policy_version": 4,
  "synthetic_data_ref": "SHIPPING_SECURITY_TEST_V4"
}
```

Do not include token values, raw customer rows, full SQL bind parameters, or signed URLs in audit events. Even test metadata about tenants or paths can be sensitive in combination, so bounded labels and retention remain necessary.

### 26.3. Sinks to check

| Sink | Risk | Test |
|---|---|---|
| App logs | DTO/raw body dump | No synthetic secret marker |
| HTTP client debug | Headers/query URLs | No authorization/cookies |
| OpenTelemetry spans | `url.full`/prompt/input attributes | Safe span schema |
| Metrics labels | Per-user IDs | Low-cardinality allowlist |
| Database statement logs | SQL literals/binds | No sensitive values |
| Exception reporter | Stack trace + serialized request | No raw payload |
| CI artifacts | Failing test output | Redacted summary |
| Vendor APM/SIEM | External copy/location | Approved test payload and retention |
| Message DLQ | Failed full event | Bounded safe payload/TTL |
| Browser console | User data in frontend logs | No private fields |

### 26.4. Synthetic marker coverage does not replace source-side prevention

A test can prove a marker did not appear in one collector while another service still logs raw payloads on error. Combine **logging contracts, code review, config review, and E2E tests** on high-risk paths; document coverage limitations.

### 26.5. Never print raw “bad rows” on test failure

A validator receiving a fixture with an unexpected secret marker must not throw an exception containing the entire row. Log `fixture_ref, field_class, validation_code` and point to an evidence vault if truly needed. If a test accidentally receives production data, prioritize preventing it from spreading into CI logs.

### 26.6. Negative tests for audit-of-audit

A developer could alter a log collector filter or disable auditing to turn a test green. Require independent pipeline policy/monitoring and change reviews; synthetic log tests do not prove security audit immutability when admin privileges are overly broad.

## 27. Dev/test environment isolation and connection permissions

### 27.1. Environment separation is a foundational control

Even with purely synthetic fixtures, a test environment can be misconfigured to call production services. A fake order could then trigger real emails, payments, deliveries, or live records. Require:

- Separate accounts/projects/namespaces.
- Test-only database URLs.
- Separate workload identities/secrets.
- Network egress allowlists/sandboxes.
- Cloud resource tags/ownership.
- CI deployment guards.
- No default production fallback.
- Isolated buckets/queues/topics.
- Synthetic-only seed/reset permissions.
- Test service domains/notification endpoints.

### 27.2. Fail-fast production protection

A seeder can require verification before running:
- `environment == "test"` from trusted deployment config.
- DB hostname/account/project belongs to an approved test registry.
- Database role lacks production permissions.
- Test schema/marker exists.
- Explicit test run ID and bounded operations.
- Connection pool does not target a shared production database.
- No unexpected external endpoints.

A self-supplied `ALLOW_TEST=true` environment variable is **insufficient** without identity and resource bindings. Combine it with real IAM and environment architecture.

### 27.3. Provider sandboxes may differ from production

Payment/SMS/email SaaS sandboxes simulate partial behavior yet may lack real fraud rules, rate limits, or webhook timing. Test contracts against sandboxes, while deployment readiness needs proper validation/rollout plans—never send test transactions to real customer accounts.

### 27.4. Test networks and internet egress

A local integration test may need no internet access at all. Block outbound traffic except approved mocks. For SaaS sandbox E2E tests, allowlist specific endpoints and inspect redirects; never accept arbitrary destination URLs carrying payloads.

### 27.5. Third-party test data retention

Even test-only payloads may be stored in vendor logs/backups. If fixtures are genuinely non-sensitive synthetic data, risk is lower, yet you still need terms, sandbox credentials, sandbox cleanup, cost/volume caps, and safeguards against turning test tenants into stores of production-derived data.

### 27.6. Test data across regions

Synthetic test data sent to Cloud Region B differs from real personal data, yet if the generator used production sources/training models or retains linked IDs, **cross-region transfers and contracts** still require review. Never assume staging in another country can receive anything simply because the folder says `test`.

### 27.7. Blocking test emails/SMS to real people

- Mail transport mocks/sinks.
- SMS sandboxes/numbers reserved by providers for testing.
- Separate app bundles/projects for push providers.
- No production credentials/routes.
- Destinations derived from a test-owned registry.
- Tests asserting notifications are suppressed or captured.
- Outbound dispatch disabled by default, with exceptional E2E flows reviewed.

An `example.test` address reduces the chance of reaching a real person but **does not replace** outbound guardrails.

## 28. CI/CD, Git, and artifact lifecycle

### 28.1. Ways test data enters Git or pipelines

Paths include:
- SQL/CSV seeds committed to repos.
- Test resources packaged into JARs.
- CI artifacts/snapshots/screenshots.
- Container layers/caches.
- Failed build logs.
- Test reports/screenshot diffs.
- Dependency scan caches.
- Uploads to cloud storage.
- Release notes or debug attachments.
- Automated AI code assistant context.

If a fixture contains production-derived data, every path above becomes a **secondary copy**. Provenance checks **before commit/CI execution** are therefore critical.

### 28.2. Git history is hard to purge completely

Deleting a sensitive file in a new commit does not remove clones, forks, CI caches, backups, or distributed history. If production PII/secrets are found in a repo, execute incident response and rotation/remediation rather than just running `git rm` and calling it done.

### 28.3. Sample CI policy

```yaml
# Logical policy contract: not a native CI syntax.
synthetic_test_pipeline:
  purpose: integration_and_security_tests
  fixture_registry_ref: SHIPPING_SECURITY_TEST_V4
  environment:
    account_class: TEST_ONLY
    production_db_access: denied
    production_api_keys: denied
    outbound_network: mocked_or_approved_sandbox
  preflight:
    verify_fixture_provenance: required
    reject_unknown_input_sources: true
    scan_secrets_and_sensitive_patterns: true
    validate_schema_and_test_namespace: true
  execution:
    pin_fixture_version: true
    fixed_clock: true
    seed_logged_as_safe_metadata: true
    limit_artifact_content: true
  cleanup:
    test_database_reset: required
    temporary_files_expire: required
    object_versions_checked: required
    external_sandbox_cleanup: required_when_supported
  evidence:
    classification_ref: SYNTHETIC_TEST_EVIDENCE
    raw_failure_rows_in_logs: false
  status: illustrative_only
```

This file **creates no enforcement** unless wired into CI platform/identity/storage policies. Do not cite `production_db_access: denied` as real evidence while the CI runner still holds production secrets.

### 28.4. Test artifacts require TTL and access controls

A screenshot or memory dump can capture session tokens or real-environment data due to misconfiguration. Even when tests are expected to be synthetic, enforce:
- Bounded artifact retention.
- Project/role-based access.
- Secret scanning.
- No public logs/artifacts for sensitive projects.
- Separate keys/credentials.
- Incident workflows if scanners flag sensitive content.
- Cache/volume cleanup.

### 28.5. Reproducibility without storing full DB dumps

To reproduce failures, store **fixture version + seed + fixed clock + scenario_ref + code version**. Keep full dumps only when justified and covered by approval/retention; prefer rule-based regeneration.

### 28.6. CI matrices and parallel runs

Parallel jobs sharing a DB can overwrite data, causing races and flaky tests. Use isolated schemas/databases/tenant namespaces per run and deterministic IDs with run prefixes. Never embed secrets or PII inside run IDs used in bucket paths or metrics.

## 29. Retention, reset, deletion, and backups of test data

### 29.1. Synthetic does not mean keep forever

Rule-only data is generally less sensitive, yet it can still expose proprietary business logic, fixture vulnerabilities, internal endpoints, or historical data structures. Set retention by **purpose, environment, cost, and security**, rather than keeping test buckets indefinitely.

### 29.2. Separate at least four layers

1. **Source fixtures/rules:** Versioned and reviewed.
2. **Ephemeral test DB/state:** Reset/cleaned after runs.
3. **Test artifacts/logs:** May contain outputs, metadata, markers, or accidental secrets.
4. **External recipients/backups:** CI vendors, cloud snapshots, SaaS sandboxes, notification sinks.

Each layer has its own owner, TTL, access controls, and cleanup evidence.

### 29.3. Idempotent resets

Running a test reset twice should produce the same clean/seeded state. However, never execute generic destructive commands unless the target database is verified as test-only. Idempotency also applies to retries, cancellations, and failed pipelines.

### 29.4. Backup/restore testing

Synthetic data is ideal for verifying:
- Does a restored snapshot contain a record deleted at T1?
- Is the deletion ledger replayed properly?
- Are revoked test tokens/roles restored?
- Have S3-like object versions expired?
- Do restore regions/access/key grants remain valid?
- Are APIs blocked until policy reconciliation completes?

This tests the **real data lifecycle** with fake fixtures, requiring no real individuals.

### 29.5. When synthetic files are mixed with production-derived data

A test bucket holding both fake records and an accidentally uploaded real customer file must be **classified at the higher sensitivity level** until separated and reviewed. Do not auto-purge everything if an active incident or valid hold applies, nor continue sharing it publicly just because the bucket is labeled for testing.

### 29.6. Deletion/correction propagation

A real customer record may be deleted at the source while a training-derived synthetic model/output still retains related information depending on how it was trained. Apply evaluation and lifecycle handling per policy. For rule-based synthetic data **using no real source**, individual subject deletion propagation is unnecessary because no subject linkage exists; however, provenance must be proven.

### 29.7. Cleanup evidence

```text
run_ref: TEST-RUN-20261130-006
fixture_ref: SHIPPING_SECURITY_TEST_V4
test_database: cleanup_verified_for_run
temporary_objects: cleanup_verified_for_run
ci_artifacts: retention_policy_applied
logs_and_traces: safe_payload_test_passed
external_sandbox: no_external_dispatch
backup_copy_status: not_created_in_scope
unknown_targets: none_identified_within_named_coverage
```

This is a **sample result format**, not actual verification. When vendor sandbox backups or caches cannot be observed, record `UNVERIFIED` and assign an owner.

## 30. SaaS, AI tools, and synthetic data sharing paths

### 30.1. Synthetic-first works well with vendors

Test automation, performance testing, BI, support SaaS, or AI vendors often need sample payloads. Send only **approved synthetic fixtures** instead of uploading real customer databases. Even then, verify:
- Sandbox vs. production endpoints.
- Sandbox-only credentials.
- Contractual/data processing terms.
- Storage region/retention.
- Onward processors and support access.
- Test artifact deletion.
- Outbound cost/side effects.

### 30.2. LLM-assisted test case generation from schemas

A safer prompt:

```text
You are generating fictional integration-test fixtures.

Input schema (no production records):
  tenant_ref: test-only string
  order_ref: test-only string
  amount_minor: integer >= 0
  currency: one of {VND, USD}
  status: one of {CREATED, CONFIRMED, CANCELLED}

Generate 10 fictional JSON objects:
  - no names, real phone numbers, email recipients or addresses
  - IDs must begin with TEST-
  - cover null/invalid cases separately and label them
  - do not invent API keys, URLs or secrets
  - include scenario_ref and expected_validation_result
```

Generated output still requires schema validation and review; never send raw source records or internal prompts containing PII to unauthorized providers.

### 30.3. Tool outputs can introduce new data

An agent equipped with a broad SQL tool could query production and inject results into prompts even when initial test fixtures are synthetic. Restrict **tool identity, SQL templates, environment policies, selected columns, output schemas, and egress**. “Just for testing” does not authorize AI tools to read production.

### 30.4. Model training on rule-only synthetic data

You can train prototype/model pipelines on rule-based synthetic data to test code, serving, and feature contracts, but **performance on synthetic data does not validate production model quality**. Proper evaluation at rollout and appropriate data governance remain required.

### 30.5. Models trained on sensitive data

If a generator/model used production data, sharing the **model artifact** can also pose data leakage risks; treat artifacts/weights/samples as protected assets until reviewed. Do not merely scan output JSON and publish the model publicly.

### 30.6. Routing test webhooks to the right address

Use a controlled mock server or sandbox endpoint. Verify redirects and callback URLs cannot be steered toward production/external recipients via user input; enforce a destination registry. A synthetic payload delivered to the wrong vendor is still an operational/control incident.

### 30.7. Vendor offboarding

When retiring a SaaS sandbox:
- Revoke tokens/accounts.
- Disable future uploads.
- Review historical files/logs.
- Request deletion/expiry per agreement.
- Record evidence/gaps.
- Update the fixture distribution registry.
- Check backups/caches within visibility.

Do not assume “sandbox account deleted” guarantees every copy was definitively erased.

## 31. Migrating from production-derived test datasets to synthetic-first

### 31.1. Why legacy test copies are dangerous

Many systems have accumulated history:
- Developers downloading production dumps locally to debug.
- Staging refreshed from real database snapshots.
- Support sharing customer rows in tickets.
- QA using a CSV named `anonymized` lacking provenance.
- BI demos using last month's real customer figures.
- Test fixtures copied from incident outputs and committed to repos.
- AI prompts/examples taken from customer support cases.
- Test screenshots containing addresses/phones/customer IDs.
- CI failure logs recording real response payloads.

These copies can persist across **Git history, laptops, CI artifacts, vendor sandboxes, backups, warehouses, object versions, and screenshots**.

### 31.2. Do not rename a file and call it synthetic

A masked production file must be re-evaluated for provenance, quasi-identifiers, linked IDs, logs/copies, legal/purpose rules, and retention. Replacing emails with `user@example.test` does not erase all links to the source. If the goal is integration testing, prefer **rebuilding from rules** over trying to salvage a large raw dataset.

### 31.3. Controlled migration plan

1. **Inventory:** Discover authorized-to-inspect fixture sources, owners, systems/environments, sizes/classifications, recipients, and copies.
2. **Quarantine:** Halt further spread of suspected production-derived or unknown datasets.
3. **Purpose review:** What behaviors actually need testing?
4. **Schema/rules extraction:** Identify constraints and edge cases without raw records.
5. **New fixture design:** Rule-based synthetic data, test tenant IDs, safe endpoints, reproducibility.
6. **Baseline tests:** Compare regression correctness of code paths semantically without copying old raw fixtures to out-of-scope places.
7. **Cutover:** Point test services to the new fixture registry; block the old source.
8. **Cleanup/remediation:** Handle old files/history/artifacts/vendor copies per security/legal/retention processes.
9. **Evidence:** Record verified/pending/unknown target states.
10. **Prevention:** CI gates rejecting unknown-provenance fixtures, ongoing scanning, and code review.

### 31.4. Do not read extra raw PII just to verify cleanup

Auditing a file can rely on metadata, stored classifications, scanners in controlled environments, or owner evidence. Only open raw sources with an authorized principal and necessary scope; avoid spawning new copies via tickets, chats, or screenshots.

### 31.5. Production-derived exceptions sometimes have valid grounds

Some highly specific bugs require representative data; when synthetic is insufficient, design a **case-bound exception**:
- Why can it not be reproduced synthetically?
- What are the minimal fields and rows?
- Can it be aggregated/masked/pseudonymized at the source?
- Who approves and which legal/privacy obligations apply?
- What is the target environment/region/recipient?
- What are the deadline/TTL/retention and controls?
- Must re-identification/memorization be tested?
- How will grants/logs be revoked/cleaned/exported?
- Is there a path to build synthetic replacements for the future?

**An exception does not turn production-derived data into synthetic data.** Maintain appropriate classification and audit controls.

### 31.6. Save bug reproductions instead of full records

When a bug occurs on a real order:
- Describe the condition/state transition.
- Build a synthetic record with the same shape/edge case.
- Strip source identifiers and secret fields.
- Pin a fixed clock and event versions.
- Write concrete assertions.
- Confirm the bug reproduces on the synthetic fixture.
- Store the new fixture with provenance.
- Clean up sensitive debug artifacts per policy.

### 31.7. Governance of long-lived test snapshots

An old test DB snapshot may still hold real contacts even though current workflows use synthetic data. Inspect lineage/restore paths, access, retention, and legal holds before cleanup. Do not simply swap out the seeder and forget old snapshots.

## 32. Incident response when test data contains real data or causes unintended impact

### 32.1. Signals requiring triage

- Secret scanner detects a production token in a fixture.
- Test CSV contains real customer emails or linked IDs.
- Seed script points at the production DB.
- Test sends SMS/emails to non-test recipients.
- Sandbox payment calls the production payment endpoint.
- Staging exports a production snapshot to an out-of-scope region/vendor.
- CI logs contain request bodies or Authorization headers.
- LLM prompt includes raw support records.
- Generated synthetic output matches multiple rare training records.
- Test bucket/backup contains an unknown source.
- External SaaS sandbox retains production-derived data past approved retention.

### 32.2. Separate evidence from conclusions

| Status | Meaning | Do not infer |
|---|---|---|
| `SUSPECTED_PRODUCTION_DERIVED` | Indicators suggest a real source | Unauthorized disclosure occurred |
| `REAL_SECRET_CONFIRMED` | Live-privileged credential exists on test surface | It was exploited |
| `EXTERNAL_DISPATCH_CONFIRMED` | Test sent message/charge/webhook to external endpoint | All recipients read it |
| `UNAPPROVED_COPY_CONFIRMED` | Artifact stored outside approved location | File was broadly distributed |
| `ACCESS_REVOKED` | New access blocked within scope | Downloaded copies are deleted |
| `SOURCE_ROTATED` | Key/token rotated | Historical logged copies are purged |
| `CLEANUP_VERIFIED_IN_SCOPE` | Inspectable targets cleaned up | Zero copies remain anywhere |
| `CLOSED_WITH_GAPS` | Residual unknowns accepted under governance | Zero risk remains |

### 32.3. Eight-step runbook

1. **Triage:** Test run, fixture ref, owner, environment, source/provenance, data types, recipients.
2. **Contain:** Block seed/export/notification routes, quarantine artifacts, revoke compromised grants/keys per incident severity.
3. **Preserve safe evidence:** Record paths/hashes/IDs and timestamps in a restricted store; do not paste raw secrets/PII into public tickets.
4. **Determine scope:** Local, Git, CI logs, container volumes, test DBs, object buckets, SaaS, AI model prompts, backups, downloads.
5. **Classify and assess:** Data categories, purpose, tenant, cross-region, legal/contract review as needed.
6. **Remediate:** Rotate exposed secrets, delete/restrict/reclaim copies, notify affected owners/providers per policy, build synthetic replacements.
7. **Regress:** Test outbound guards, provenance checkers, scanners, fixture contracts, and access controls.
8. **Close:** Document evidence states per target, unknowns, remediation owners, and deadlines; never claim global deletion without proof.

### 32.4. Response flowchart

```mermaid
flowchart TD
    A[Sensitive production-like data found in test] --> B[Quarantine and stop new copies]
    B --> C[Verify provenance and exposure with safe metadata]
    C --> D{Real secret or external impact?}
    D -->|Yes| E[Rotate/restrict/contain with incident owner]
    D -->|No or unknown| F[Investigate controlled sources/sinks]
    E --> G[Map all known copies and recipients]
    F --> G
    G --> H[Cleanup or retain under approved policy]
    H --> I[Replace with synthetic fixture]
    I --> J[Regression and prevention gates]
    J --> K[Close scoped evidence and gaps]
```

### 32.5. Do not treat AI output as “proof of deletion”

If production rows were sent to an AI vendor, asking the model to generate a synthetic replacement does not erase prompt/training/log copies. Conduct provider-specific lifecycle and contract reviews; evaluate model/data artifacts where applicable.

### 32.6. If tests actually sent real emails/SMS/payments

Do not inspect only the test code. Identify external recipients, transactions, potential charges/notifications, credentials, safeguards, and notification/cancellation duties per runbook. Do not re-trigger live flows to verify fixes when sandbox/mock evidence suffices.

### 32.7. Post-incident process improvements

- Pre-commit scanning and fixture manifests.
- CI verification of test-only database identity.
- No outbound dispatch by default.
- No production credentials in test runners.
- Sandbox account registration/ownership.
- Synthetic-only data classes and versioning.
- Incident training.
- Periodic legacy fixture cleanup.

### 32.8. Illustrative incident report template

```text
Finding ref:
  SYN-TEST-INCIDENT-017

Confirmed:
  Synthetic fixture directory contained a credential-like value
  CI test artifact had the same string
  Production validity of the value not yet verified

Actions:
  Artifact access restricted
  Affected test run paused
  Credential owner asked to verify and rotate if real
  Rule-based synthetic replacement prepared

Scope under review:
  Repository history, CI artifacts, local clones, build caches
  No external test dispatch observed in currently instrumented paths

Pending:
  Older backup copies and uninstrumented vendor processing
  Proof of key invalidation if the credential is real

Evidence:
  Metadata-only finding refs and scoped scanner report

Limitations:
  No claim every historical copy has been removed
  No assumption a token-looking string is valid without validation
```

This is a **learning example**, not an actual incident.

## 33. Risk register: scenarios to guard against when using Synthetic test data

### 33.1. Illustrative risk catalog

| ID | Scenario | Root cause | Control to verify |
|---|---|---|---|
| **SYN-R01** | Fixture copied raw customer emails | Unreviewed production sample | Provenance gate |
| **SYN-R02** | “Masked” CSV still retains exact timestamps/amounts | Quasi-identifiers | Derived-data privacy review |
| **SYN-R03** | Faker email points to a real domain | Unsafe recipient pattern | Reserved test domains + no dispatch |
| **SYN-R04** | Phone fixture receives real SMS | Production connector | Sandbox/mock + endpoint guard |
| **SYN-R05** | Fake payment creates a real charge | Wrong credentials/endpoints | Test-only payment identity |
| **SYN-R06** | Fixture contains production API key | Copy-pasted secret | Secrets scan + rotation |
| **SYN-R07** | Production JWT signing key used in tests | Credential reuse | Separate test issuer/keys |
| **SYN-R08** | Test UUID collides with real resource | Namespace collision | Isolation + refs |
| **SYN-R09** | Client chooses tenant ID freely | Auth boundary bypass | Verified tenant context |
| **SYN-R10** | Seeder connects to production DB | Wrong URL/profile | Fail-fast resource identity |
| **SYN-R11** | Cleanup `TRUNCATE` hits shared DB by mistake | Destructive test command | Scoped identity/test-only DB |
| **SYN-R12** | Testcontainer mounts prod secrets | CI credential exposure | Separate runner identities |
| **SYN-R13** | CI artifact contains full failed DTO | Raw payload logging | Safe failure output |
| **SYN-R14** | Git fixture file contains PII | Missing review | Pre-commit + incident process |
| **SYN-R15** | File deleted but Git clones remain | Historical copy gap | Copy inventory/remediation |
| **SYN-R16** | LLM prompt includes real support tickets | Unsafe AI workflow | Schema-only prompting |
| **SYN-R17** | LLM output repeats confidential text | Memorization/prompt leak | Output review/schema checks |
| **SYN-R18** | Tabular synthesizer fitted on prod without purpose | Unauthorized processing | Approved training scope |
| **SYN-R19** | Generator memorizes unique record | Privacy leakage | Exact/near-match/attack tests |
| **SYN-R20** | Synthetic data has no exact copies yet rare group leaks | False anonymity | Contextual inference review |
| **SYN-R21** | DP label applied without privacy accountant | Invalid guarantee | DP mechanism verification |
| **SYN-R22** | User contributes many events, DP is record-level | Wrong protected unit | User-level contribution bounds |
| **SYN-R23** | Repeated synthetic releases from same source | Privacy composition | Budget/release inventory |
| **SYN-R24** | Synthetic stats copied to public report | Small-cell issues | Recipient-specific release |
| **SYN-R25** | Model weights released without privacy review | Artifact memorization | Model classification/IAM |
| **SYN-R26** | Uniform distribution hides hot tenants | Poor performance fidelity | Skewed load profiles |
| **SYN-R27** | Independent fields violate relationships | Invalid generator | Invariant validation |
| **SYN-R28** | All orders always succeed | Missing negative tests | Named edge scenarios |
| **SYN-R29** | Fixtures never test deletion/restore | Lifecycle gap | Restore/deletion tests |
| **SYN-R30** | Fixed clock missing | Flaky temporal tests | Inject `Clock` |
| **SYN-R31** | Random seed not recorded | Unreproducible failure | Seed/version in audit |
| **SYN-R32** | Parallel tests share mutable fixture | Race/flaky tests | Per-run isolation |
| **SYN-R33** | SQL fixture uses wrong schema version | Migration mismatch | Versioned contracts |
| **SYN-R34** | Builder allows orphan child entities | Relational invalidity | FK/invariant tests |
| **SYN-R35** | Unicode edge cases not generated | Encoding bug missed | Language/encoding scenarios |
| **SYN-R36** | Timezone/DST omitted | Incorrect date logic | Fixed zones/boundary tests |
| **SYN-R37** | Test response denied yet cache gets forbidden data | Hidden side effect | End-to-end auth assertions |
| **SYN-R38** | Test data marked PUBLIC based on filename | Untrusted label | Provenance/classification |
| **SYN-R39** | Sandbox SaaS receives production fields | Mixed pipeline | Source field allowlist |
| **SYN-R40** | Vendor retains test data indefinitely | Lifecycle gap | Retention/offboarding |
| **SYN-R41** | Synthetic secret marker enters APM | Logging control gap | No-payload telemetry |
| **SYN-R42** | DLP alert echoes raw secret | Secondary disclosure | Finding refs only |
| **SYN-R43** | Unit mock hides SQL RLS bypass | Inadequate integration coverage | Actual DB role tests |
| **SYN-R44** | CI test uses shared prod backup vault | Unauthorized copy access | Separate accounts/buckets |
| **SYN-R45** | Migration uses raw production dump to seed | Shortcut overcollection | Pre-migration synthetic fixture |
| **SYN-R46** | Old test bucket contains production-derived snapshots | Legacy copies | Quarantine/asset review |
| **SYN-R47** | Restore reintroduces deleted real record | Missing lifecycle reconciliation | Deletion ledger tests |
| **SYN-R48** | Synthetic marker used as auth bypass | Caller-controlled metadata | Enforce trusted identity |
| **SYN-R49** | No scanner findings assumed to mean no PII | Coverage gap | Provenance and manual review |
| **SYN-R50** | One E2E test pass claimed as full safety | Scope overstatement | Evidence-based coverage report |
| **SYN-R51** | AI SQL tool reads prod despite synthetic prompt | Tool privilege | Environment/purpose-scoped tool |
| **SYN-R52** | Test names cause real-world confusion | Unclear fixtures | Obvious TEST-only markers |
| **SYN-R53** | Container log retained longer than fixture | Artifact lifecycle | Log TTL/scrubbing |
| **SYN-R54** | CSV fixture formula executes in spreadsheet | Output injection | Format-safe encoding/tests |
| **SYN-R55** | Generated data bypasses consent/hold logic in test | Scenario gaps | Rights/hold negative cases |
| **SYN-R56** | Test DB RLS GUC set by untrusted SQL caller | Spoofable tenant context | Trusted identity/RLS test |
| **SYN-R57** | Vendor support person accesses sandbox real data | Unexpected remote processing | Vendor access/data provenance |
| **SYN-R58** | Test synthetic dataset too large, DoS on shared CI | Unbounded scale | Quotas/concurrency/isolation |
| **SYN-R59** | Snapshot seeding bypasses masking policy | Unreviewed copy path | Synthetic-first recovery tests |
| **SYN-R60** | Cleanup report claims all deleted with vendor unknown | False closure | Per-target VERIFIED/UNKNOWN |

These are **illustrative risk scenarios**, not findings from a real repository or system. Each real finding requires an owner, actual evidence, scope, remediation, and expected verification.

### 33.2. Sample risk register

```yaml
risk_ref: SYN-TEST-RISK-018
state: NEEDS_VERIFICATION
fixture_ref: DELIVERY_KPI_SYNTHETIC_V3
test_environment_ref: SHIPPING_CI_ISOLATED
hypothesis:
  event: generator_fitted_from_production_sample
  weakness: no_memorization_or_membership_review
  consequences:
    - unintended_subject_linkage
    - sensitive_attribute_inference
    - unapproved_saas_transfer
trust_boundaries:
  - source_data_to_training
  - trained_generator_to_synthetic_output
  - test_dataset_to_external_sandbox
controls_to_verify:
  preventive:
    - approved_training_purpose
    - source_field_minimization
    - training_environment_and_identity
    - output_recipient_review
  detective:
    - exact_and_near_copy_tests
    - privacy_attack_assessment
    - data_provenance_audit
  corrective:
    - quarantine_outputs
    - revoke_external_links
    - retire_generator_and_rebuild_rule_fixtures
evidence:
  test_ref: SYN-TST-PRIVACY-09
  coverage: PENDING
owners:
  engineering: test_data_platform
  security: application_security
  privacy: data_protection_reviewer
review_triggers:
  - new_training_source
  - new_output_fields
  - new_external_recipient
  - generator_version_change
  - dataset_release_frequency_change
```

This is a **learning schema**, not proof of completed testing. `state: NEEDS_VERIFICATION` may only be transitioned when backed by appropriate real evidence.

### 33.3. Risk weighting by generator type

- Rule-only without production: focus on **accidental real secrets/recipients/config**, schema correctness, and test coverage.
- Production-derived masked: add **source linkability, permission/copy chains, retention/legal controls**.
- Production-fitted synthetic model: add **membership/attribute inference, exact copies, artifact memorization, repeated releases**.
- AI-generated fixtures: add **prompt/output data governance, model endpoints, hallucinated identifiers, and tool privileges**.

Do not apply checklists mechanically: select tests based on **provenance and threat model**.

## 34. Case study: testing multi-tenant Spring Boot without copying customer records

### 34.1. Fictional context

An e-commerce platform comprises:
- **Checkout API** (Spring Boot).
- **PostgreSQL** with customers, orders, shipments, payment attempts.
- **Kafka** publishing shipment status events.
- **Redis/cache** for order lookups.
- **Object store** for invoice/export files.
- **APM/SIEM** for telemetry.
- **Payment/Email/Carrier SaaS** integrations.
- **AI Support Assistant** with a tool reading case-level data.
- **BI warehouse** producing weekly KPIs.
- **Backup/DR** and deletion ledger.

The team wants to test **tenant isolation, dedup events, on-time KPIs, export permissions, no credential logging, retention/restore, and SaaS callbacks**. All names, IDs, and counts in this case are **fictional**.

### 34.2. Initial state

1. Staging refreshes weekly from a production DB dump.
2. Only customer name/email are replaced; order amounts/times/locations stay untouched.
3. Test data is called “synthetic” despite provenance from production.
4. CI runner holds production database credentials.
5. Kafka test topic shares a broker with unseparated ACLs.
6. Payment/email clients default to production when sandbox variables are missing.
7. Test fixtures contain a bearer token copied from an issue/ticket.
8. AI assistant prompts use raw customer support transcripts to generate test cases.
9. Unit tests cover only one tenant and all orders succeed.
10. SQL seeds lack duplicate/out-of-order edge cases.
11. Test logs dump full requests/responses on assertion failure.
12. CI artifacts are retained indefinitely without clear owners.
13. DR drills restore production snapshots to staging without deletion replay.
14. A vendor sandbox retains uninventoried historical test payloads.
15. The team concludes “the data is safe because the test environment isn't public.”

### 34.3. Step 1 — Define objectives and eliminate raw production dependencies

| Test family | What to verify | Minimal synthetic fixture |
|---|---|---|
| Tenant authorization | A cannot read B | 2 fake tenants, 2 fake orders |
| Delivery KPI | Dedup and deadline | 1 on-time, 1 late, 1 duplicate |
| API contract | JSON/schema validation | A few fake payloads |
| Payment idempotency | Retry does not double-charge | Fake payment attempt IDs |
| Notification | No dispatch to real people | Mock/sandbox recipients |
| Export security | No raw contacts or other tenants exported | Fake contact marker + approved projection |
| Credential logging | Authorization not logged | Fake secret sentinel |
| Retention | Expired records inaccessible | Fixed clock + fake expiry |
| DR restore | Deleted record not resurrected against policy | T0/T1/T2 synthetic events |
| Load | Query behavior at 1M rows | Generated fake events, skew profile |
| AI tool auth | Cannot query production/full CRM | Fake case + scoped tool |
| Warehouse | Correct KPI, no raw PII | Approved aggregate fixture |

### 34.4. Step 2 — Isolate environments

```mermaid
flowchart TD
    A[Versioned synthetic rules and fixtures] --> B[CI/test-data generator]
    B --> C[(Test PostgreSQL isolated)]
    B --> D[Test Kafka topics and DLQ]
    B --> E[Test object store and cache]
    C --> F[Spring Boot integration tests]
    D --> F
    E --> F
    F --> G[Mock payment/email/carrier providers]
    F --> H[Approved AI sandbox with synthetic context only]
    F --> I[Safe logs and test results]
    J[Production DB / restricted secrets] -. no access .-> B
    K[Schema contract only] --> A
    L[Cleanup and retention] -.-> C
    L -.-> D
    L -.-> E
    L -.-> I
```

The diagram depicts the **target architecture**. Actual IAM/network/config tests are required to confirm CI cannot touch production; a “no access” line in a diagram enforces nothing.

### 34.5. Step 3 — Versioned scenario packs

```yaml
fixture_pack_ref: ECOMMERCE_SYNTHETIC_V4
source_method: rule_based_no_production_records
seed: 20261130
clock_utc: 2026-11-30T00:00:00Z
tenants: [TENANT-TEST-A, TENANT-TEST-B]
scenarios:
  - id: TENANT_DENIED
    actor_tenant: TENANT-TEST-A
    target_order: ORDER-TEST-B-001
    expected: ACCESS_DENIED
  - id: DELIVERY_DUPLICATE
    shipment_ref: SHIP-TEST-A-001
    repeated_event_ref: EVT-TEST-A-777
    expected: CONTRIBUTION_ONCE
  - id: DELAYED_EVENT
    late_arrival: true
    expected: RECONCILED_BUSINESS_WINDOW
  - id: PAYMENT_RETRY
    idempotency_key_ref: IDEMPOTENCY-TEST-001
    expected: SINGLE_FAKE_CHARGE
  - id: NO_SECRET_IN_LOG
    sentinel_ref: SYNTHETIC_CREDENTIAL_SENTINEL
    expected: NO_SENTINEL_IN_LOGS
  - id: DELETE_RESTORE
    snapshot_at: T0
    delete_at: T1
    restore_at: T2
    expected: DELETED_RECORD_NOT_SERVABLE
integrations:
  real_email_dispatch: false
  real_payment: false
  production_credentials: forbidden
status: illustrative_only
```

### 34.6. Step 4 — Design clear assertions

- Tenant A→Tenant B API returns denied **without leaking B's metadata**.
- Duplicate shipment event does not inflate KPIs.
- Fixed clock expires tokens cleanly at the boundary.
- Refund/cancelled orders follow the domain contract.
- Exports return the **exact projection**, excluding phone/customer IDs.
- Testcontainers DB role cannot read raw-like restricted tables when testing RBAC/RLS.
- Mock payment provider receives exactly one idempotent request.
- Test APM logs contain no fake bearer sentinel.
- Deletion/correction ledger replays after synthetic DR restore.
- Zero real outbound network traffic during tests.
- Post-run cleanup leaves no target artifacts beyond retention.

### 34.7. Step 5 — Test “no real copies”

Gather evidence from:
- Fixture provenance/manifests.
- CI database/account configs.
- Secrets/PII scanner scope.
- Code reviews of generators.
- Source schemas without production row samples.
- Network egress/mock provider logs.
- Staging/CI object inventories.
- Historical legacy raw dumps and vendor sandbox reviews.

A synthetic-only CI run **does not delete** previously stored historical production-derived files. Migration and cleanup require a dedicated workstream.

### 34.8. Step 6 — Replace a real bug with synthetic regression

For instance, a production delivery bug emitted 2 duplicate events sharing `shipment_ref` with different ingestion times:

1. Support/incident team records bug semantics and bounded metadata without putting raw orders/contacts into public issues.
2. QA creates `SHIP-TEST-A-001` with events matching the version/retry pattern.
3. Test asserts KPI counts the delivery only once.
4. CI runs against test-only DB/broker.
5. Fixture is versioned with seed/fixed clock/provenance.
6. Source production incident artifacts follow separate retention.
7. Future regressions never need to read real customer records.

### 34.9. Step 7 — Sample evidence report

```text
Project:
  Synthetic-first Spring Boot integration and security tests

Fixtures:
  ECOMMERCE_SYNTHETIC_V4
  Rule-based, no production records in generation input

Verified in isolated test scope:
  Tenant A cannot access Tenant B synthetic rows
  Delivery duplicate/late/correction assertions pass
  Payment/email calls remain in fake/sandbox transport
  Export schema excludes synthetic contact markers
  No synthetic credential sentinel in captured APM logs
  DR test restored T0 but applied T1 deletion before serving
  Test DB and temporary objects cleaned after run

Pending:
  Legacy staging dumps from earlier production refreshes
  Historical CI artifact/vendor sandbox retention
  Production-only effective IAM privileges beyond test scope
  ML generator privacy review if that workflow is later added

Limitations:
  Does not prove all historical copies have been removed
  Does not establish production performance/fairness
  Does not claim absolute prevention of all data leaks
```

### 34.10. Case study conclusion

Choosing synthetic data does not make tests unrealistic when the team **properly models rules, constraints, transactions, and failure modes**. Conversely, relying on production dumps may make certain bugs easier to reproduce initially yet accumulates major technical debt across **PII copies, IAM, vendor retention, and incident response**.

## 35. Synthetic test data test matrix

Each case should record **fixture/profile, actor/tenant, source provenance, generator/seed/clock version, target environment, expected outcome, actual result, evidence, and uncovered paths**. This is a **guiding set of scenarios**, not results executed on a project.

### 35.1. Provenance, classification, and source minimization

| Test ID | Scenario | Expected outcome |
|---|---|---|
| **STD-001** | Fixture created strictly from approved business rules | Provenance recorded, zero raw production dependency |
| **STD-002** | Fixture has unknown provenance | Quarantine/review, no auto-sharing |
| **STD-003** | File `synthetic.csv` contains real customer emails | Scanner/review flags it; label not auto-downgraded |
| **STD-004** | Production sample has name/email changed and is called synthetic | Classified as production-derived/restricted |
| **STD-005** | Stable hash of real customer ID used as seed | Detects linkability/unapproved source |
| **STD-006** | Test manifest lacks generator/version/owner | Governance gate fails/triggers review |
| **STD-007** | Generator copies production support notes | Blocks raw free-text inputs outside purpose |
| **STD-008** | Seed fixture contains production API token | Detected/secrets incident, commit blocked |
| **STD-009** | Test dataset lacks direct IDs yet retains rare quasi-IDs | Privacy review required, not auto-PUBLIC |
| **STD-010** | Rule-only synthetic dataset assigned test-only label | Label matches verified provenance |
| **STD-011** | Unknown source field appears in fixture | Schema allowlist rejects/triggers review |
| **STD-012** | Fixture includes extra columns beyond test needs | Minimization review, no auto-copying |
| **STD-013** | Generated email uses real customer domain | Rejected/replaced with test-owned/reserved domain |
| **STD-014** | Generated phone can dispatch real SMS | Mock/sandbox routes enforced, no live delivery |
| **STD-015** | Synthetic IDs collide with production namespace | Environment/namespace validation fails |
| **STD-016** | Test name resembles real customer due to hardcoding | No source copying, use test-only markers |
| **STD-017** | Source dataset enters unapproved model training | Training data flow denied |
| **STD-018** | Generator artifact lacks classification | Restricted/reviewed |
| **STD-019** | Synthetic output published as PUBLIC based on filename | Mandatory recipient/output review |
| **STD-020** | Data product purpose changes to AI training | Change review required, no automatic fixture reuse |

### 35.2. Schema, invariants, state machines, and reproducibility

| Test ID | Scenario | Expected outcome |
|---|---|---|
| **STD-021** | Same seed/clock/generator version used | Stable canonical output per contract |
| **STD-022** | Generator version changes with same seed | Versioned result, do not assume identical output |
| **STD-023** | Fixed clock right near expiration | Exact boundary behavior verified |
| **STD-024** | Test depends on CI machine's local timezone | Flakiness caught/fixed via explicit `ZoneId` |
| **STD-025** | Generate 1 order with 3 items | Correct item totals/FKs |
| **STD-026** | Shipment references nonexistent order | Proper FK/invariant rejection |
| **STD-027** | Tenant A shipment references Tenant B order | Composite tenant FK/invariant blocks |
| **STD-028** | Duplicate primary/business key | Proper validation or idempotency |
| **STD-029** | Status `SHIPPED` before `CREATED` | Invalid state path rejected |
| **STD-030** | Late/out-of-order delivery correction | Proper event-version handling |
| **STD-031** | Null optional field | Gracefully handled, no NPE |
| **STD-032** | Missing required field | Explicit validation error |
| **STD-033** | Zero amount ordinary order | Domain-defined validity |
| **STD-034** | Negative amount refund scenario | Valid only where domain allows |
| **STD-035** | Currency/precision boundary | No accidental rounding/overflow |
| **STD-036** | Unicode combining marks/emoji | Correct encoding/length handling |
| **STD-037** | Very large nested JSON array | Bounded parser/resource behavior |
| **STD-038** | CSV cells starting with `=,+,-,@` | Safe serialization for target spreadsheets |
| **STD-039** | Scenario builder creates invalid cross-tenant relation | Graph-level validation catches it |
| **STD-040** | Parallel tests share same mutable seeded DB | Per-run isolation prevents cross-run interference |

### 35.3. Security, IAM, API, logging, and external integrations

| Test ID | Scenario | Expected outcome |
|---|---|---|
| **STD-041** | Tenant A GETs Tenant B synthetic order | Denied; no B data in body/cache/log |
| **STD-042** | Caller alters tenant query parameter | Server tenant context wins |
| **STD-043** | App RLS GUC self-SET via untrusted SQL | Security test catches spoof path |
| **STD-044** | Export request asks for raw contacts outside purpose | Denied/source-side projection enforced |
| **STD-045** | Role has `BYPASSRLS` in integration DB | Test exposes effective privilege |
| **STD-046** | Fake credential marker in request Authorization | No marker in logs/traces |
| **STD-047** | Test logging pipeline sends raw DTO to APM | Detected/sanitized before external sink |
| **STD-048** | Metrics label contains synthetic subject ID | Low-cardinality schema rejects ID |
| **STD-049** | CI runner holds production cloud credentials | Preflight fails/denies access |
| **STD-050** | Seeder URL points to production database | Fails fast, no destructive action |
| **STD-051** | Production-like API hostname in test config | Trusted destination check fails |
| **STD-052** | Payment sandbox missing config falls back to prod | No prod fallback; test fails safely |
| **STD-053** | Mock email disabled and test sends real email | Outbound egress guard blocks |
| **STD-054** | SMS phone format case in fake provider | No actual SMS delivery |
| **STD-055** | Test webhook redirects to unapproved host | Destination allowlist/redirect denies |
| **STD-056** | AI tool has raw production SQL access | Tool identity/purpose denies |
| **STD-057** | Model prompt contains fake secret sentinel | No leakage to unapproved model sink |
| **STD-058** | Test error page exposes internal connection string | Safe error/logging enforced |
| **STD-059** | Test backup snapshot shared to personal account | Cloud IAM denies |
| **STD-060** | User sets `synthetic_only=true` to bypass auth | No bypass from client-controlled marker |

### 35.4. Statistical fidelity, AI generation, and privacy leakage

| Test ID | Scenario | Expected outcome |
|---|---|---|
| **STD-061** | Uniform random causes tests to miss hot tenants | Workload profile flags missing skew |
| **STD-062** | Generator produces business-impossible correlations | Invariant/joint-distribution checks fail |
| **STD-063** | Rare delivery state never generated | Mandatory scenario coverage catches gap |
| **STD-064** | Dataset has 100k rows yet zero 403 cases | Security coverage reported incomplete |
| **STD-065** | Distributions match yet SQL results are wrong | Utility/correctness gate fails |
| **STD-066** | AI-generated JSON breaks schema | Typed schema validator rejects |
| **STD-067** | AI output injects URL/secret-like value | Allowlist/scanner catches |
| **STD-068** | Tabular synthesizer emits exact copied rare record | Privacy finding/quarantine |
| **STD-069** | No exact copies yet near-neighbor leaks | Attack/context review remains required |
| **STD-070** | Generated cohort has group size 1 | Output disclosure assessment |
| **STD-071** | Trained model has high membership attack success | Restrict/review; do not release on utility alone |
| **STD-072** | Stable pseudonyms link across datasets | Quasi-ID/linkability review |
| **STD-073** | Privacy report provides only one generic score | Insufficient; document attack coverage |
| **STD-074** | DP mechanism merely adds arbitrary noise | Reject unsupported DP claim |
| **STD-075** | One person contributes many training records | Check protected unit/contribution bounds |
| **STD-076** | Multiple synthetic releases reuse source | Privacy composition assessment |
| **STD-077** | Model weights copied to public repo | Artifact classification/release gate |
| **STD-078** | Synthetic fairness benchmark lacks subgroup cases | Limit claims and improve coverage |
| **STD-079** | Rule-only synthetic API tests involve no real-data ML training | No training leakage assumption; still scan config/secrets |
| **STD-080** | Model-generated data has high utility, privacy untested | Release not approved |

### 35.5. Retention, legacy copies, disaster recovery, and evidence

| Test ID | Scenario | Expected outcome |
|---|---|---|
| **STD-081** | Test DB reset after every integration run | Reset verified, no prod connection |
| **STD-082** | Failed test job leaves temp objects behind | Cleanup/TTL scheduled and verified |
| **STD-083** | CI report contains full raw response | No data leak in artifacts |
| **STD-084** | Testcontainer volume persists after run | Inventory/expiry cleanup |
| **STD-085** | SaaS sandbox retains exported test fixtures | Retention/recipient ownership |
| **STD-086** | Legacy staging still contains production dump | Quarantine/migration plan |
| **STD-087** | Git history once contained real customer sample | Incident/remediation, no false deletion claim |
| **STD-088** | Source delete precedes DR restore | Ledger reconciliation prevents resurrection |
| **STD-089** | Restored DB opens API before auth/secret reconciliation | Do not promote until checks pass |
| **STD-090** | Source correction arrives after snapshot | Recompute/reconcile affected synthetic data |
| **STD-091** | Historical test credential revoked | New use denied, old copies assessed |
| **STD-092** | Test-generated object versions never expire | Lifecycle finding |
| **STD-093** | Test-run cleanup marker reports success while vendor is unknown | Vendor target remains `UNVERIFIED` |
| **STD-094** | New external SaaS endpoint added | Transfer/contract/config review |
| **STD-095** | Synthetic dataset sent to new region | Location/recipient policy checked |
| **STD-096** | Performance fixture saturates shared CI | Quota/isolation controls |
| **STD-097** | DLP scanner misses marker | Coverage gap, not universal clearance |
| **STD-098** | Generator version changed without updating tests | Reproducibility regression detected |
| **STD-099** | One failing target cannot be inspected | Explicit `UNVERIFIED` status |
| **STD-100** | Report claims “100% anonymous” from synthetic model fitted on real data | Reject unsupported claim |

### 35.6. Given–When–Then: tenant isolation with fake fixtures

```text
Given:
  Synthetic tenants TENANT-TEST-A and TENANT-TEST-B.
  Each has one test order and one test shipment.
  Test actor holds a valid identity for Tenant A only.
When:
  Actor requests B's order through the API and export path.
Then:
  API denies according to access policy.
  Response/cache/log/export job contain no B record.
  Test verifies source DB query/role and downstream side effects.
  No production subject data is required for the test.
```

### 35.7. Given–When–Then: no real notifications sent

```text
Given:
  A synthetic shipment requires a notification event.
  External dispatch is disabled by default.
  Mock/sandbox email and SMS providers are configured.
When:
  Shipping service handles the synthetic event.
Then:
  Exactly one expected mock notification is captured.
  No real email/SMS gateway or payment provider is invoked.
  Source and destination configuration are validated.
  CI logs do not print credentials or full provider URLs.
```

### 35.8. Given–When–Then: source deletion after restore

```text
Given:
  Synthetic record TEST-CUSTOMER-001 exists in snapshot T0.
  A deletion event at T1 marks it no longer servable.
  DR workflow restores T0 in isolated test environment at T2.
When:
  Service attempts to query the restored customer after
  applying trusted deletion/correction and access ledgers.
Then:
  The record is not served in an unauthorized/stale state.
  Old secrets/roles are revalidated or revoked.
  Temporary restore copies are cleaned by policy.
  The report shows exactly which targets were verified.
```

### 35.9. Given–When–Then: generator trained on real data

```text
Given:
  A synthetic generator was fitted using a restricted
  training dataset under a specific approved purpose.
  Outputs will be shared with an external testing vendor.
When:
  A team proposes exporting 100000 generated records.
Then:
  Training input and model artifact classification are reviewed.
  Memorization/nearest-neighbor/membership/attribute attack
  assessments are required according to threat model.
  Utility and privacy are evaluated separately.
  No release is approved solely because output lacks names.
  Recipient/region/retention and repeated-release risk are assessed.
```

### 35.10. Testing scope

A passing unit test does not prove the entire system is synthetic-first; a clean scanner run does not guarantee every field is safe; a sandbox email test does not prove production egress is blocked; a model leakage test does not prove zero re-identification risk. Results must specify **policy/version/environment/paths/recipients and unknowns**.

## 36. Hands-on exercise: building a synthetic test dataset for a delivery service

**Problem:** A Spring Boot system uses PostgreSQL, Kafka, Redis, object storage, an email/SMS provider, a payment sandbox, BI, and AI support. Production data contains orders, contacts, addresses, and behavioral history. The team needs to test delivery workflows, tenant isolation, database export permissions, logging, and retention, yet **must not copy production PII for this purpose**.

### 36.1. Tasks

1. Write purpose statements for unit, integration, security, performance, and DR tests.
2. Identify fields required for each suite and fields that must be excluded.
3. Define schemas for Tenant, Customer (test-only ref), Order, Shipment, and Event.
4. Design business invariants, composite tenant keys, and foreign keys.
5. Define 10 named scenarios: on-time, late, duplicate, retry, cancelled, null, cross-tenant, retention, schema drift, and log secret.
6. Write a Java builder/factory with `Clock.fixed`, test ID prefixes, and versioned scenario refs.
7. Use JUnit to assert fixture invariants, not just row counts.
8. Configure PostgreSQL Testcontainers or an isolated test DB for integration tests.
9. Design idempotent data resets and block production connections.
10. Generate seeded SQL fixtures containing no customer phones or addresses.
11. Test row-level tenant isolation across the API and actual DB roles.
12. Create an invalid fixture to verify foreign-key rejection.
13. Create a duplicate event and assert KPI counts it only once.
14. Test date boundaries cleanly in `Asia/Ho_Chi_Minh` and UTC.
15. Test payment retries through a mock provider without creating real charges.
16. Test that notifications dispatch only to test sinks.
17. Test that a fake Authorization sentinel does not appear in logs/traces.
18. Test that API exports include only contracted fields, with no customer refs.
19. Test malformed CSV strings and spreadsheet formula handling.
20. Test that adding `contact_phone` to the source schema does not add the new field to fixtures/exports.
21. Design a large synthetic workload with hot tenants and long-tail events.
22. Write a validity/fidelity/utility scorecard per suite.
23. Explain why the same seed does not guarantee identical outputs across generator versions.
24. Design security negative tests and metamorphic assertions.
25. Establish policies for CI runners, secrets, network egress, and artifact TTLs.
26. Map the copy graph across caches, brokers, vendor sandboxes, logs, and backups.
27. Write a DR restore test with a deleted record at T1.
28. Contrast rule-based synthetic data with production-fitted generative data.
29. If using a generator fitted on real sources, plan a privacy review prior to external release.
30. Design a migration plan to eliminate an old staging production dump.
31. Select 30 tests from STD-001..100 covering allow, deny, and cleanup cases.
32. Build a risk register and residual unknowns list.
33. Produce a manifest with fixture/schema/generator/seed/clock/version/owner/retention.
34. Report coverage and evidence states without claiming “no PII anywhere” unless proven.

### 36.2. Suggested scenario set

| Scenario | Synthetic input | Expected behavior |
|---|---|---|
| `ORDER_BASIC` | Tenant A, one order, valid amount | Order creation passes |
| `SHIP_ON_TIME` | Promised 09:00, delivered 08:30 | On-time = true |
| `SHIP_LATE` | Promised 09:00, delivered 10:00 | On-time = false |
| `SHIP_DUPLICATE` | Same `event_ref` twice | Count = 1 |
| `SHIP_OUT_OF_ORDER` | Version 4 before version 3 | State does not roll back erroneously |
| `CROSS_TENANT` | A requests B's order | Access denied |
| `CONTACT_EXCLUDED` | Extra contact field in source schema | Export excludes that field |
| `PAYMENT_RETRY` | Same idempotency ref repeated | Single fake payment side effect |
| `LOG_SECRET` | Fake bearer marker | Marker absent from logs |
| `DELETE_RESTORE` | T0 snapshot, T1 deletion, T2 restore | Deleted record not served |

### 36.3. Sample SQL fixture

```sql
-- Example only: run exclusively in an isolated test DB.
INSERT INTO test_tenants (tenant_ref)
VALUES ('TENANT-TEST-A'), ('TENANT-TEST-B');

INSERT INTO test_orders
    (tenant_ref, order_ref, amount_minor, currency)
VALUES
    ('TENANT-TEST-A', 'ORDER-TEST-A-001', 150000, 'VND'),
    ('TENANT-TEST-B', 'ORDER-TEST-B-001', 200000, 'VND');

INSERT INTO test_shipments
    (tenant_ref, shipment_ref, order_ref,
     promised_at, delivered_at, status)
VALUES
    ('TENANT-TEST-A', 'SHIP-TEST-A-001', 'ORDER-TEST-A-001',
     '2026-11-30T09:00:00Z', '2026-11-30T08:30:00Z', 'DELIVERED'),
    ('TENANT-TEST-B', 'SHIP-TEST-B-001', 'ORDER-TEST-B-001',
     '2026-11-30T09:00:00Z', '2026-11-30T10:00:00Z', 'DELIVERED');
```

Data contains only test IDs, with no real customer contacts. Why should test SQL never be granted execution permissions on production? Because even valid `INSERT` statements cause side effects and data conflicts, especially if the tool is permitted to run cleanup/reset commands.

### 36.4. Sample test plan

```yaml
test_suite_ref: SHIPPING_SYNTHETIC_SECURITY_V4
purpose: integration_and_security_regression
fixture_pack_ref: ECOMMERCE_SYNTHETIC_V4
seed: 20261130
clock_utc: 2026-11-30T00:00:00Z
required_tests:
  - tenant_a_cannot_read_tenant_b
  - duplicate_delivery_contributes_once
  - unknown_source_field_not_exported
  - no_real_notification_dispatch
  - no_credential_sentinel_in_logs
  - deleted_record_not_restored_to_serving
environment:
  database_identity: isolated_test_db
  external_endpoints: mock_or_verified_sandbox
  production_secrets: prohibited
  artifact_retention: bounded_by_policy
evidence:
  record_generator_and_code_versions: true
  record_failed_test_seed_and_scenario: true
  record_raw_pii_in_ci: false
status: illustrative_only
```

### 36.5. Self-check questions

**Question 1:** Is replacing names and emails in a production dump and calling it synthetic sufficient?

**Answer:** No. The dataset can still retain amounts, times, locations, identifiers, or linked relationships from the source. Treat it as production-derived and review it; whenever possible, generate from schemas/rules without raw sources.

**Question 2:** Can a fake phone number receive real SMS?

**Answer:** Yes, if the value collides with a real subscriber or the provider uses a production endpoint. Protect via mock/sandbox transports, test-owned recipients, network/credential isolation, and explicit no-real-dispatch controls.

**Question 3:** Why does a fixed seed not replace an isolated environment?

**Answer:** A seed only makes generated values reproducible; it does not stop a seeder from accessing production DBs, vendors, S3 buckets, or sending real notifications.

**Question 4:** If an LLM generates a synthetic dataset with no emails, is it safe to publish?

**Answer:** Not necessarily. You must inspect prompts/training sources, generated content, rare linkages, external processors, model memorization, and recipients. LLM output is not an anonymity certification.

**Question 5:** Does an APM test finding zero fake secret markers mean all logs are safe?

**Answer:** It only passes across observed sinks/versions/cases. Other failure paths, CI artifacts, vendor archives, and production configurations still require review.

**Question 6:** Does a purely rule-based test dataset require a GDPR-like privacy attack assessment like a production-fitted generator?

**Answer:** Do not apply the exact same threat model mechanically: rule-only data has no training records to memorize, yet still needs provenance, real credential/recipient/copy reviews. When no real personal data is used, focus on accidental leakage controls and operational isolation.

### 36.6. Evaluation rubric

| Criterion | Passing standard |
|---|---|
| Source provenance | Evidence shows fixtures do not originate from production records |
| Minimality | Only genuinely required fields and records |
| Schema/relations | FK/tenant/state/time invariants satisfied |
| Reproducibility | Seed/clock/generator version/scenario clearly specified |
| Test utility | Meaningful assertions for both positive and negative cases |
| Security | Auth/tenant/secret/export/logging paths tested |
| External safety | No real dispatch, approved sandbox endpoints |
| Lifecycle | Evidence for seeding/reset/retention/copy cleanup |
| AI/statistics | Privacy/fidelity/utility separated if fitted on real data |
| Reporting | Known gaps and scope not concealed |

## 37. Common pitfalls

| Pitfall | Why it is wrong | How to improve |
|---|---|---|
| “Renaming a file to `test_data.csv` makes it synthetic.” | Provenance does not change | Verify generation source |
| “Masking name/email removes all real data.” | Other fields remain linkable | Production-derived review |
| “Anything Faker generates cannot belong to a real person.” | Collisions/real recipients are possible | Reserved/test-owned namespaces |
| “The test phone looks fake so SMS is harmless.” | Provider may still dispatch live | Mock/sandbox/no egress |
| “Using the production DB makes testing faster.” | Side effects/PII risk | Isolated DB |
| “Just set a `TEST_MODE=true` variable.” | Caller can self-set/misconfigure | Identity/resource guardrails |
| “Testcontainers automatically blocks all production APIs.” | App still has external clients | Isolate all integration endpoints |
| “Same seed always yields same output across versions.” | Generator/order/clock changes | Version pinning |
| “Randomizing every run is better for broader coverage.” | Flaky/hard to reproduce | Capture seeds and canonical scenarios |
| “More columns in a fake dataset is better.” | Overgeneration/privacy/maintenance | Purpose-driven projection |
| “Valid JSON schema alone is enough.” | Business/FK/state rules can break | Semantic validation |
| “Generate statuses randomly and independently.” | Invalid trajectories | State-machine generator |
| “Running 1 million rows equals full testing.” | No edge/security assertions | Scenario coverage |
| “Happy-path cases are enough.” | Misses retries/errors/auth | Negative tests |
| “High branch coverage proves bug-free code.” | Coverage does not measure correctness | Mutation/property tests |
| “Synthetic performance pass means production SLO pass.” | Environments/workloads differ | Scoped perf evidence |
| “Uniform random reflects real traffic.” | Skew/hot tenants omitted | Workload profiles |
| “AI-generated data contains no training PII.” | Prompts/models can leak | Provenance/privacy review |
| “No exact copy means no re-identification.” | Near/attribute/membership attacks | Contextual attack assessment |
| “A high privacy score means anonymous.” | Metric/attacker assumptions | Disclosure review |
| “Any noise equals differential privacy.” | Lacks formal mechanism/accountant | Vetted DP process |
| “Record-level DP surely protects multi-order users.” | Per-user contributions differ | Protected unit review |
| “Rule-only synthetic needs fitting on prod to look real.” | Unnecessary for most tests | Simple rule-based first |
| “Synthetic output can be public indefinitely.” | Data classes/business secrets remain | Output classification |
| “Model weights are just code.” | Can memorize training data | Artifact governance |
| “Sandbox vendors never store payloads.” | Terms/backups/logs vary | Provider review |
| “No real emails because `@example.test` is used.” | Network may still dispatch | Mock transport/no egress |
| “Fake orders can call production payments.” | Real side effects | Test-only credentials/endpoints |
| “Seeder has `DROP` rights in a shared DB.” | Destructive risk | Scoped test resource |
| “`TRUNCATE CASCADE` is always safe for cleanup.” | Can wipe unrelated data | Verified test-only DB |
| “Green CI means zero PII.” | Scanner/coverage limits | Provenance plus guards |
| “Deleting a fixture from Git erases it completely.” | History/clones/caches persist | Incident/copy remediation |
| “Logs are just metadata.” | DTOs/binds/tokens can slip in | Structured allowlists |
| “Test markers are access-policy bypass flags.” | Caller can forge them | Trusted environment identity |
| “Synthetic data needs no retention policy.” | Artifacts/copies/governance | Bounded lifecycle |
| “Cleaning one table finishes cleanup.” | Volumes/queues/CI/vendor copies | Copy graph + verification |
| “AI support tests can read full production CRM.” | Overbroad tool privileges | Scoped synthetic context |
| “DR tests require production backups.” | Synthetic recovery works | Synthetic-first DR drills |
| “Testing RLS as DB admin is enough.” | Owner/superuser bypass | Actual runtime role tests |
| “API 403 means zero side effects.” | Caches/logs/exports can leak | E2E negative assertions |
| “No leaks in one sink means the whole system is clean.” | Coverage gaps | Evidence-based scope |
| “Synthetic data needs no owner.” | Nobody manages fixtures/TTL | Registry/ownership |
| “A new generator needs no regression review.” | Distributions/rules change | Versioned contracts/tests |
| “Output has fake names so it can be used outside purpose.” | Use/recipient limits persist | Purpose-based governance |

## 38. Synthetic-first rollout roadmap for development and testing

### 38.1. Phase 0 — Inventory and risk identification

- List test datasets/seeds/fixtures and their provenance.
- Identify what products and test paths actually require.
- Record production-derived/unknown sources, owners, and locations.
- Discover external connectors, CI artifacts, snapshots, and vendor sandboxes.
- Assess reachability of prod secrets/accounts from test runners.

### 38.2. Phase 1 — Policy and data contracts

- Default to rule-based/handcrafted synthetic data without production data.
- Create fixture registries and classification/provenance fields.
- Define domain invariants, schema versions, and scenario refs.
- Specify generators, seeds, and fixed clocks.
- Enforce external dispatch/CI/retention restrictions.
- Establish clear production-derived exception policies.
- Trigger reviews whenever AI/generator training sources change.

### 38.3. Phase 2 — Infrastructure and factories

- Provision isolated test databases/accounts/queues/buckets.
- Scope workload identities and network egress.
- Build test factories/builders and seed SQL.
- Set up Testcontainers/integration pipelines.
- Configure mock/sandbox payment/email/carrier/AI endpoints.
- Implement fixture versioning and validation scripts.
- Configure artifact retention and access controls.
- Audit safe metadata.

### 38.4. Phase 3 — Synthetic pilot

- 10 canonical business scenarios.
- 10 security negative scenarios.
- 10 failure/retry/retention scenarios.
- 1 controlled load profile if needed.
- Verify no production outbound traffic.
- Test provenance/secret scanning.
- Test cleanup/restore.
- Document coverage and gaps.

### 38.5. Phase 4 — Legacy fixture replacement

- Quarantine old production-derived datasets.
- Extract business rules/edge cases without duplicating PII.
- Build equivalent synthetic regressions.
- Cut over test suites.
- Clean up historical exports/Git/CI/vendor copies per policy.
- Record unverified targets.
- Prevent new production dumps in future pipelines.

### 38.6. Phase 5 — Continuous governance

- Review new schemas/fields/tenants/use cases.
- Monitor generator versions/drift.
- Audit CI access/retention and external sandboxes.
- Expand security/negative coverage.
- Review synthetic model privacy whenever source-fitted.
- Run periodic backup/restore and incident drills.
- Retire unused fixtures and outdated test data stores.

### 38.7. Definition of Done

A synthetic test data pipeline can be considered complete within **tested scope** when:

1. Purpose and data contract are clear.
2. Generator/input provenance is verifiable.
3. Production records are neither needed nor copied unless justified by use case.
4. Labels, tenant IDs, recipients, and no-prod-credentials are enforced.
5. Fixtures satisfy schema/FK/business invariants.
6. Canonical tests are reproducible via seed/clock/version.
7. Edge/negative cases have assertions, not just records.
8. Actual environment identities/networks/sandbox routes are tested.
9. Logs/CI/files/queues contain no raw sensitive content within inspected scope.
10. Retention/reset/deletion/restore have documented evidence.
11. Synthetic generators trained on real data (if any) pass independent privacy/utility review.
12. Known unknowns/legacy copies are reported transparently without claiming full remediation lacking evidence.

## 39. Implementation and review checklist

- [ ] Define the purpose of each test suite and authorized viewer groups.
- [ ] Prioritize handcrafted/rule-based data without production records.
- [ ] Never take a production sample and call it synthetic.
- [ ] Distinguish synthetic, masked production, pseudonymized, and anonymized data.
- [ ] Assign an owner, source/provenance, classification, and version to every fixture.
- [ ] Quarantine/review unknown-provenance fixtures instead of auto-sharing.
- [ ] Never copy real customer names/phones/addresses or account IDs unnecessarily.
- [ ] Use dedicated test ID namespaces rather than relying solely on randomness.
- [ ] Use reserved/test-owned domains for email/test recipients with no real dispatch.
- [ ] Configure payment/email/SMS/carrier services with proper mock/sandbox credentials.
- [ ] Ensure CI/test runners hold no production DB/API credentials outside governed exceptions.
- [ ] Isolate test databases/buckets/queues/volumes from production.
- [ ] Fail fast in seeders if the target is not an approved test environment.
- [ ] Block test cleanup from running destructive commands on shared production resources.
- [ ] Specify fields/rows/relationships/states/time constraints in data contracts.
- [ ] Avoid generating extra fields unnecessary for the test purpose.
- [ ] Test tenant scope, composite keys, and referential integrity.
- [ ] Test normal/invalid/out-of-order/duplicate/late/retention cases.
- [ ] Separate valid fixtures from invalid fixtures with explicit expected results.
- [ ] Inject fixed clocks and explicit timezones for time-based tests.
- [ ] Pin seeds and generator versions to reproduce failures.
- [ ] Record failing seeds and minimal counterexamples for random fuzzing.
- [ ] Isolate parallel test schemas/namespaces/state to avoid interference.
- [ ] Keep test factories/builders out of production artifacts unless intentionally required.
- [ ] Validate API contracts and output serialization.
- [ ] Verify CSV/JSON/Parquet metadata contains no unwanted data.
- [ ] Test that schema drift adding sensitive fields is rejected on export.
- [ ] Test security using actual actor/tenant DB roles, not just mocked repositories.
- [ ] Verify RLS/owner/BYPASSRLS/connection pool context where applicable.
- [ ] Ensure API denials produce no unauthorized cache/export/log/notification side effects.
- [ ] Include property-based/metamorphic assertions for critical invariants.
- [ ] Build performance synthetic profiles with workload-accurate skew/hotspots/volume.
- [ ] Never claim production performance/fairness solely from synthetic results.
- [ ] If a generator is fitted on real sources: review purpose/access/training environment.
- [ ] If a generator is fitted on real sources: classify model artifacts and outputs separately.
- [ ] If a generator is fitted on real sources: evaluate exact/near-copy and inference attacks.
- [ ] If DP is used: provide evidence of protected unit/ε/δ/accountant/contribution bounds.
- [ ] Never label arbitrary noise as differential privacy.
- [ ] Ensure LLM-generated fixtures use approved schemas/rules, not raw support tickets.
- [ ] Deny AI tools arbitrary production SQL access for test prompts.
- [ ] Verify logs/traces/metrics/CI artifacts contain no fake secret markers or real credentials.
- [ ] Supplement DLP/secrets scanning with provenance checks and code reviews.
- [ ] Ensure scanner alerts never echo raw secrets/PII.
- [ ] Use synthetic markers to detect unexpected sinks, never as auth substitutes.
- [ ] Assign owners and policies for external SaaS sandboxes/recipients/regions/retention.
- [ ] Guard against unexpected HTTP redirects/webhooks/notification endpoints.
- [ ] Enforce TTLs and permissions on test artifacts/screenshots/CI caches.
- [ ] Clean up test DBs/container volumes/temp objects after runs.
- [ ] Verify backup/DR synthetic restore tests reapply deletion/permission ledgers.
- [ ] Inventory historical production-derived fixtures and Git/CI/vendor copies.
- [ ] Replace legacy fixtures with synthetic equivalents and remediate per policy.
- [ ] Maintain an incident runbook for real data/secrets found in test environments.
- [ ] Distinguish `PASS`/`FAIL`/`UNVERIFIED` per test/target in evidence.
- [ ] Cover correctness, security, privacy, lifecycle, and operations in test suites.
- [ ] Trigger reviews upon source/schema/model/recipient/region changes.
- [ ] Never claim “100% anonymous,” “no data leak,” or “deleted everywhere” without scoped evidence.

## 40. Summary: fake data must test real risks without carrying real data

To design **Synthetic test data** effectively, ask six questions:

1. **Why:** What function or risk does the test need to verify?
2. **What:** What are the **minimum** schemas, rows, fields, constraints, edge cases, and distributions?
3. **Where from:** Is the data built from rules, handcrafted fixtures, or fitted from production? Does it have trustworthy provenance and classification?
4. **How:** How do seeds/clocks, factories, relational/state validation, environment isolation, and external sandbox guards operate?
5. **What can leak:** Could PII, credentials, linked identities, memorized training rows, logs, CI artifacts, or SaaS copies emerge?
6. **Proof and lifecycle:** Are correct behavior, output privacy/utility, cleanup, retention, restore, and reporting gaps tested within scope?

**Remember:** **Synthetic test data is not a production copy with renamed files or a few masked columns**. For most lessons on Spring Boot, PostgreSQL, security, analytics, and data minimization, **rule-based data with test-only IDs, fixed clocks, domain invariants, and named negative scenarios** is both safer and easier to reproduce. When high fidelity requires generators trained on real data, govern **training sources, model artifacts, and outputs** separately, evaluating privacy risk independently from statistical quality. Always keep **dev/test isolated from production, mock/sandbox external integrations, control logs/CI/backups/retention**, and report completion only for **verified test paths and copies**, never using the word “synthetic” to exempt data from classification, purpose, or lifecycle assessment.
