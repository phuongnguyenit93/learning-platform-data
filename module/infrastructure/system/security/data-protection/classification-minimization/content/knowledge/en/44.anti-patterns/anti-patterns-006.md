# Copying Production Data into Test

## Learning Objectives

After studying **Copying Production Data into Test**, learners can:

- Recognize that copying live data from **production** into **test, staging, QA, development, CI, laptops, demos, or vendor environments** is a widespread data-protection **anti-pattern**; explain why "test is not production" never strips a copy of its sensitivity.
- Distinguish **synthetic data, generated fixtures, reference data, masked production-derived data, pseudonymized data, tokenized data, anonymized data, subsets, and production replicas**; never claim that dropping names/emails, hashing identifiers, or renaming a database suffices to anonymize data.
- Analyze attack and exposure surfaces spanning **database dumps, object exports, CI artifacts, logs, monitoring, backups/snapshots, developer endpoints, Git, SaaS testing platforms, AI models/tools, and reverse connections back to production**.
- Design a **synthetic-first** strategy that fabricates realistic data while still testing schemas, foreign keys, tenant boundaries, pagination, events, concurrency, retention, masking, and access controls.
- Build a **test-data inventory/provenance/lineage**: data origin, owner, purpose, data classes, copy locations, recipients, retention lifespans, deletion/cleanup, and evidence.
- Separate **environments mimicking production configuration and scale** from **environments holding live production data**; rely on synthetic workloads, seeded datasets, and safe replay metadata wherever possible.
- Define **rare exceptions where production-derived data is truly required**: proving necessity, conducting privacy/legal reviews, obtaining authorized risk acceptance, bounding fields/records, protecting prior to export, isolating environments, checking re-identification, enforcing expiration, auditing, and cleaning up.
- Write **YAML, SQL, Java/Spring Boot, JSON, and Mermaid** examples showing policy gates, deterministic fixture generation, tenant isolation, safe audits, and lineage checks; understand why code snippets alone never establish certified anonymization.
- Build preventive, detective, and corrective controls using **DLP, IAM/ABAC, encryption/KMS, egress controls, secret scanning, CI/CD rules, device management, and retention** without treating zero scanner findings as certification that data is safe.
- Investigate and respond when **a production dump appears in test**: contain sprawl, build the copy graph, assess access, preserve bounded evidence, revoke grants, erase/expire copies under proper authority, and prevent recurrence.
- Apply **threat models, case studies, labs, test matrices, metrics, risk registers, and checklists** to evaluate test-data governance by evidence rather than a filename like `sanitized.sql`.

This lesson belongs to the **Anti-pattern** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The entire module focuses on **inventorying and classifying data, curbing unnecessary collection/sharing, masking, retention, deletion, and protecting copies, logs, and test data across the full lifecycle**. Copying raw production into test is a textbook anti-pattern because it **spawns an extra sensitive copy for a different purpose**, usually inside environments with weaker access, monitoring, and retention controls.

> **Scope:** The examples and thresholds presented here support technical architecture and governance education rather than universal legal advice or an anonymization certification standard. Statutory rules, contracts, data subject rights, retention schedules, and exception authorities must be confirmed in context. **Never use real people's data, production accounts, or live tokens while practicing this lesson.**

## 1. What Is the "Copying Production Data into Test" Anti-Pattern?

It is the practice of taking **data actively used by live systems** and copying it into a non-production environment to test features, debug defects, develop code, run demos, load-test, train models, benchmark, or reproduce incidents.

Example:

```text
Production PostgreSQL (real customer data)
    |
    | pg_dump / snapshot / ETL export / replication
    v
Shared staging or developer database
    |
    +--> QA automation and CI jobs
    +--> Debug logs / screenshots / support tickets
    +--> Backup snapshots and object versions
    +--> Developer laptop / local archive
    +--> SaaS bug reproduction or AI assistant
```

The **core anti-pattern** lies not in the technical act of copying, but in **copying far more sensitive content than necessary across a trust boundary without proportional purpose or controls**, creating unmanaged access paths and untracked data lifecycles.

### 1.1. Why Do Engineering Teams Do It?

- Wanting to reproduce production bugs `"only seen on real data"`.
- Lacking fixtures covering complex relations or high row counts.
- Needing performance tests at production-like volume.
- Schemas evolving quickly while generators lag behind.
- Spinning up quick demos from an available backup.
- Assuming staging is internal and therefore safe.
- Wanting realistic transaction histories and user behavior distributions.
- Vendors asking to `"send over the database so we can debug"`.
- Testing migrations or disaster recovery by reusing live snapshots.
- Believing disk encryption or `"removing emails"` renders data harmless.

Every rationale can reflect a genuine testing need, yet **needing to test never automatically creates authority to process production copies**.

### 1.2. The Danger of Environment Names

Names like `dev`, `test`, `qa`, `sandbox`, `staging`, `demo`, and `preprod` do not determine data classification. A `staging_customers` database populated with real people still carries **personal data, financial references, credentials, and confidential business notes**, demanding matching controls.

### 1.3. Invisible Copies

A dump file deleted from a working directory may still linger inside:
- Git history, backups, and filesystem snapshots.
- CI artifact archives and pipeline logs.
- Cloud object versions and replicas.
- Team chat or support ticket attachments.
- Laptop cloud sync and local backups.
- Container volume images.
- Data warehouse materialized views.
- Vendor support caches.
- Model prompt histories and embedding stores.

`"Deleting the local file"` never proves all copies disappeared.

### 1.4. What to Measure Instead

Data protection asks: **For this specific test objective, what minimum data suffices? Who may use it, where, and for how long? How do we verify no raw production data entered test?**

## 2. Threat Model: Production → Non-Production Trust Boundary

### 2.1. Risk Diagram

```mermaid
flowchart TD
    P[(Production data store)] --> X[Export / snapshot / CDC / script]
    X --> S[Staging dump and object store]
    S --> T[(Test DB and replicas)]
    S --> C[CI artifacts and logs]
    T --> D[Developer laptop / shared QA]
    T --> V[Third-party testing SaaS]
    T --> A[AI prompt / vector / debug output]
    T --> B[Backup and DR]
    U[Broader test IAM / lower monitoring] -.-> T
    W[Shortcuts: default PUBLIC labels] -.-> S
    Z[Security/data owner review] -.-> X
    Z -.-> S
    Z -.-> T
```

One copy operation can branch in **many directions**. Not every branch occurs automatically; combine data-flow mapping with provenance and evidence to distinguish known copies from suspected ones.

### 2.2. Actors and Access Paths

- Developers, QA engineers, and test automation holding broader grants than production.
- CI/CD service accounts and build runners.
- Cloud storage operators, backup admins, and KMS key grantees.
- Contractors or vendors troubleshooting and supporting tools.
- Observability and SIEM processors.
- Internal data analysts, demo viewers, and interns.
- Compromised endpoints and leaked credentials.
- AI agents granted tool, file, or SQL access.
- External attackers exploiting public buckets, weak ACLs, or lost laptops.

None of these actors are assumed malicious; the danger is **expanded capability and exposure** once data crosses a weaker trust boundary.

### 2.3. Control Gaps Across Environments

| Control | Typically enforced in production | Frequently neglected in test |
|---|---|---|
| Access | Change approvals / least privilege | Shared accounts, standing developer access |
| Authentication | MFA / SSO / role lifecycle | Stale local passwords and keys |
| Network | Segmented ingress/egress | Public IPs, broad VPNs, outbound SaaS |
| Encryption/KMS | Managed keys and scoped grants | Untracked export files and backup keys |
| Logging | Audited read/write paths | Debug mode dumps raw payloads |
| Retention | Defined schedule | Test DBs survive for years |
| Backups | Scoped vaults / DR | Automatic snapshots left untracked |
| Data classification | Catalog labels | Table renamed `test_users` |
| Incidents | SOC monitoring | Scanners and log collectors disabled |
| Vendor access | Processing agreements / reviews | Ad-hoc uploads to support portals |
| Device control | Server hardening | Laptop cloud sync and downloads |
| Deletion | Lifecycle and subject requests | Copies excluded from deletion graph |

Production is not automatically flawless nor test automatically broken; **risk must be judged from actual enforced controls**.

### 2.4. Reverse Connections Back to Production

Test environments carrying live API keys, webhook URLs, or real email/SMS targets can:
- Send emails or SMS messages to real customers.
- Trigger real financial transactions or provider orders.
- Read or mutate production via copied secrets.
- Push synthetic events into production analytics.
- Ship raw test payloads to third-party production endpoints.

**Isolating networks, credentials, recipients, and egress** forms a core part of test-data governance—not merely changing field contents.

### 2.5. Blast Radius

Copying a 1-million-row production dump when a test needs 5 synthetic accounts **multiplies potential breach exposure vastly** for zero test gain. You do not need a confirmed breach to recognize overcollection.

## 3. Variants of Copying Production into Test

### 3.1. Full Database Dumps

`pg_dump`, snapshot/restore, cloud DB clones, or full-schema exports sweep in customer records, audit/security metadata, and embedded secrets—the easiest path to bypassing **row and field minimization**.

### 3.2. Partial Dumps Do Not Guarantee Safety

Sampling 100 random customer rows remains real personal data. `"Only 100 rows"` neither waives personal/financial protections nor avoids uniqueness—rare edge cases can make individuals easier to single out.

### 3.3. Production Replicas Wired to Integration Tests

A read replica still contains **live production data**. Opening QA or CI read access to a replica alters the trust boundary even when writes are disabled.

### 3.4. CSV/JSON Exports for Debugging

Sending `orders_bug.csv` over email, chat, or a ticket spawns copies across messaging providers and recipient laptops. Filenames and signed URLs themselves sometimes encode identities or bearer capabilities.

### 3.5. Snapshots for Performance Testing

Live DB snapshots haul in sensitive payloads totally irrelevant to measuring throughput. Most performance tests can rely on **synthetic distributions, de-identified aggregate metrics, and scaled data factories**—"production-like load" never demands real customer content.

### 3.6. Production Records Used for AI Evaluation

Pulling prompt logs, RAG corpora, or evaluation sets directly from production creates new processing purposes and third-party recipients alongside memorization/inference risks. Avoid `"grabbing a few real tickets as prompt examples"` without formal review.

### 3.7. Production Data Turned into Repository Fixtures

Pasting a real customer JSON payload into `src/test/resources`, snapshot assertions, recorded HTTP cassettes, screenshots, or Postman collections creates a permanent production-derived copy right inside Git.

## 4. Mapping the Copy Lifecycle and Test Environments

### 4.1. Label Every Hop in the Copy Pipeline

```text
PRODUCTION_SOURCE
 -> EXPORT_REQUEST
 -> EXTRACT_BUFFER
 -> RESTRICTED_LANDING
 -> TRANSFORM / DEIDENTIFICATION / SYNTHETIC_GENERATION
 -> QA_TARGET
 -> CI_ARTIFACT / LOG / BACKUP / VENDOR
 -> RETENTION_EXPIRE / DELETE / RESTORE_RECONCILE
```

Every **data-bearing node** may require an owner, classification, purpose, IAM policy, location, retention clock, and copy entry. A pipeline named `SANITIZED_OUTPUT` never renders its raw staging buffer harmless.

### 4.2. Environment Inventory Scope

- Local developer workstations.
- Shared dev, test, staging, and preproduction clusters.
- Ephemeral pull-request environments.
- CI runners, build caches, and artifact registries.
- Integration test vendor sandboxes.
- Performance and chaos/resilience clusters.
- Sales, training, and demo environments.
- Disaster recovery rehearsals.
- Data science notebooks and GPU training jobs.
- AI prompt logs, vector indexes, and evaluation suites.
- Cloud object versions and automated backups.
- Remote contractor workspaces.

### 4.3. Ephemeral Resources Can Be Governed at the Workflow Level

A 5-minute CI job database need not be hand-registered like a flagship warehouse. Instead govern the **pipeline template, source provenance, allowed data classes, ephemeral IAM scopes, TTLs, artifacts, and automated teardown**. Short-lived does not mean ungoverned.

### 4.4. Label Propagation

A `Restricted` source exported into a test DB continues demanding commensurate protection until backed by a **substantiated de-identification or anonymization assessment**. Renaming `prod` to `sandbox` is not a security transform.

### 4.5. Retention Clocks

When source records approach expiry, copying a snapshot into test does not grant `"two extra years starting from restore date"` without policy authority. Lifecycle enforcement must track original event anchors, holds/exceptions, and downstream copies.

### 4.6. Data Subject Rights and Deletion Across Copies

When a production record requires deletion or rectification, live production-derived test copies may fall inside deletion/correction scope; never restrict deletion to primary DBs alone. Immutable backups follow separate restore reconciliation and expiry rules.

## 5. Classification and Purpose Whenever Data Is Copied

### 5.1. Dimensions That Must Stay Separate

| Attribute | Example | Why inspect it |
|---|---|---|
| Sensitivity | `INTERNAL` / `CONFIDENTIAL` / `RESTRICTED` | Security baseline |
| Data category | Personal, health, financial, credential, behavioral | Specialized obligations/risk |
| Purpose | Live service / defect repro / load test | Purpose limitation change |
| Recipient | QA team / vendor / AI model provider | Processing recipient |
| Tenant/subject | Tenant A / cohort / employee | Isolation and subject rights |
| Location | Prod region / laptop / SaaS | Cross-border/residency |
| Retention | Source event anchor, test TTL | Prevent infinite retention |
| Provenance | Real / derived / generated | Linkability and identifiability |
| Copy lineage | Dump → CI → backup → vendor | Deletion and incident blast radius |
| Confidence | Verified / unknown / stale | Prevent self-certification |

### 5.2. Labeling Data "Internal" Never Erases PII

Personal data kept strictly internal still carries protection duties and purpose limits. Never swap `PERSONAL_CONTACT` for `INTERNAL` and pretend personal obligations vanished.

### 5.3. Data Minimization Even When Authorized

Debugging pagination needs fake IDs and a handful of rows. Testing currency rounding needs synthetic amounts. Testing masking needs fake markers. **Never pull the entire user base** for a narrow scenario.

### 5.4. Column Names Never Reveal Full Content

A `notes TEXT` column can hold credentials, health notes, street addresses, bank numbers, or unprompted personal stories. Masking only `email` and `phone` never guarantees a dataset is non-identifiable.

### 5.5. Metadata Can Identify Too

Object paths, filenames, CI job CLI args, DB constraint errors, image EXIF tags, HTTP headers, and trace attributes frequently carry identities or tokens. Test-data rules must cover **both content and metadata**.

### 5.6. Do Not Expect Perfect Scanners

PII scanners suffer false negatives (free text, aliases, encodings) alongside false positives. `"Scanner found zero emails/phones"` is narrow supporting evidence—never proof an entire dataset is anonymous. Record methods, coverage, blind spots, and independent checks.

## 6. Why Real Test Data Is Rarely Needed

### 6.1. Align Data Choices to Exact Test Objectives

| Test objective | Needed properties | Preferred solution |
|---|---|---|
| Unit test | Small values + boundary cases | Handcrafted synthetic fixtures |
| API authorization | Two tenants, assigned objects | Synthetic identity graph |
| Foreign-key integrity | Deterministic relational graph | Seeded data factory |
| Search/query | Vocabulary, locale, and length curves | Synthetic corpora |
| Performance | Row counts, skew, selectivity | Scaled synthetic generator |
| Data migration | Schema, transform, and CDC edges | Synthetic source→target pairs |
| Observability | Fake tokens and PII canaries | Isolated synthetic markers |
| Security DLP | Synthetic sensitive patterns | Non-real canary tokens |
| Retention/deletion | Controlled timestamps + mock holds | Synthetic lifecycle dataset |
| AI evaluation | Controlled prompts and policy cases | Synthetic tasks and contexts |
| UI/demo | Fictional customers and orders | Approved demo fixtures |
| DR tooling | Empty or synthetic snapshot with real ACLs | Isolated DR rehearsal |

### 6.2. Production-Like ≠ Production-Derived

Production-like testing reproduces:
- Schemas, indexes, and table constraints.
- Data cardinality, null rates, and skew.
- Request distributions and concurrency.
- Tenant boundaries and RBAC/ABAC roles.
- Service dependencies and API contracts.
- Timezone, locale, and currency formats.
- Failure, retry, CDC, and deletion patterns.

Reproducing those properties requires zero **real customer payloads**.

### 6.3. Evaluate Trade-Offs Honestly

Synthetic generators can under-represent:
- Rare formats and long-tail text.
- Unusual graph topologies.
- Real distribution skew.
- Query optimizer corner cases.
- Dirty legacy data defects.

Address these by **improving fixture factories, property-based fuzzing, approved non-identifying aggregate distributions, and differential tests in controlled boundaries** before considering any production-derived exception.

### 6.4. Never Treat "Test Realism" as a Blanket Waiver

Requests asking `"to test with realistic production data"` must translate into **concrete test assertions**: what invariant is under test? Which fields/rows are strictly required? Can synthetic generators emulate that shape? Only when answered negatively does an exception review open.

## 7. Synthetic-First: Designing a Safe Data Factory Architecture

### 7.1. Replace Dumps With Data Factories

A sound generator accepts:
- Schema and data contract version.
- Deterministic random seed for reproducibility.
- Tenant and subject counts.
- Permitted data categories.
- Referential constraints and entity graphs.
- Non-identifying statistical distributions.
- Named edge-case profiles.
- Fixed event clocks and timestamps.
- Synthetic marker and fixture versions.

It generates complete graphs independently of real user rows.

### 7.2. Architecture Overview

```mermaid
flowchart TD
    A[Approved schema and domain constraints] --> D[Seeded synthetic data factory]
    B[Non-identifying aggregate statistics] --> D
    C[Handwritten edge-case scenarios] --> D
    D --> E[Synthetic relational datasets]
    E --> F[Unit / integration tests]
    E --> G[Load and performance test]
    E --> H[Security/tenant/retention tests]
    I[Static policy: no production provenance] --> D
    J[CI gates and artifact TTL] --> F
    J --> G
    J --> H
    K[Safe test metrics and finding refs] -.-> J
```

This is a **blueprint**: still audit generator templates to make sure developers never slip live secrets or real samples inside seed files.

### 7.3. Traits of High-Quality Synthetic Fixtures

- **Deterministic:** identical seeds and schemas reproduce identical test runs.
- **Isolated:** zero outbound calls to production or real customer endpoints.
- **Referentially valid:** preserves foreign keys, cascades, and memberships.
- **Representative enough:** models nulls, skew, lengths, and edge profiles.
- **Explicitly fake:** emails, domains, phones, and IDs clearly fake within scope.
- **Minimal:** contains just what assertions require.
- **Time-bounded:** expires and cleans up automatically.
- **Tagged and auditable:** backed by `SYNTHETIC_GENERATED` provenance.
- **Versioned:** updates alongside schema migrations.
- **Bounded:** avoids accidentally colliding with real sensitive identifiers.

### 7.4. Use Reserved Test Domains

Rely on `example.com`, `example.org`, and `example.net` for fake emails alongside opaque refs like `TEST-CUSTOMER-0001`. For phones, pick region-approved dummy ranges **blocked from hitting real SMS/voice gateways**. Customer names must be wholly fictional rather than harvested from production.

### 7.5. Synthetic Data Must Never Leak Into Production

Mark synthetic provenance and stub out live payment, messaging, and fulfillment adapters. Remember **tags alone do not stop outbound emails**—pair them with network egress blocks, dummy credentials, recipient allowlists, and integration checks.

## 8. Integrity and Relational Fidelity With Synthetic Data

### 8.1. You Do Not Need Real Identities to Test Foreign Keys

Example synthetic graph:
- `Tenant`
- `Customer`
- `Order`
- `Shipment`
- `SupportCase`
- `PaymentAttempt` (fake placeholder token, zero real cards)
- `AuditEvent`
- `DeletionRequest`

Every record holds a synthetic ID connected by identical constraints to live production.

### 8.2. Graph Constraints

```text
Tenant(TEST-A) ── Customers(A-01..A-n)
              └── Orders(A-O-01..)
                       ├── Shipments(A-S-01..)
                       ├── SupportCases(A-C-01..)
                       └── FakePaymentAttempts(A-P-01..)

Tenant(TEST-B) ── Customers(B-01..B-n)
              └── Orders(B-O-01..)
                       └── Shipments(B-S-01..)
```

Every query and mutation tests **tenant, object ownership, and role** rather than matching IDs blindly.

### 8.3. Practical Multi-Tenant Cases

Create local order ID `42` inside both Tenant A and Tenant B. If any query omits tenant scoping, tests catch it immediately using **colliding local IDs across isolated tenants**—zero real orders needed.

### 8.4. Cardinality and Skew

For load and scale testing, generate:
- Massive tenants alongside tiny tenants.
- Orders with zero shipments.
- Orders with repeated retry shipments.
- Inactive zero-order users.
- Extreme short and long text fields.
- Hot partitions and skewed event timestamps.
- Burst traffic spikes.
- `NULL` vs. empty-string variants.
- Out-of-order and duplicate events.

Drive shapes via reviewed aggregate metrics rather than sampling production event rows containing direct IDs.

### 8.5. Clocks and Deterministic Replay

Run tests against a fixed virtual clock and deterministic synthetic event log to validate retention, expiry, retries, out-of-order delivery, and restore after deletion. Avoid hardcoding `"today"` inside assertions.

### 8.6. Referential Integrity Is Not Privacy Protection

Pseudonymized graphs can maintain perfect foreign keys while still enabling re-identification via unique location/time/order trajectories. `"Foreign keys pass"` measures data quality, not anonymization.

## 9. Edge Cases and Property-Based Testing Without Live Records

### 9.1. Boundary and Negative Fixtures

Generate:
- Empty, blank, and missing attributes.
- Unicode, diacritics, and normalization variants.
- Oversized strings, delimiter edge cases, and JSON escapes.
- Sensitive-looking synthetic regex markers.
- Deep nested JSON and unexpected dynamic keys.
- Timestamps crossing timezones and DST shifts.
- Currency rounding and integer boundaries.
- Cross-tenant ownership mismatches.
- Deletion/replay races and stale grants.
- Clearly invalid **expired** placeholder signed URLs.
- Clearly fake mock JWT tokens holding zero production validity.
- Mixed-sensitivity rows verifying masking and serialization.

### 9.2. Property-Based Invariants

Instead of `"loading 10 real customer rows"`, assert invariants:
- No Tenant A actor ever reads Tenant B.
- Exports omit all forbidden fields.
- Every response carries an approved purpose and recipient.
- Deleted subjects never resurrect on event replay.
- Zero raw fake-secret markers enter logs.
- Every generated order holds a valid owner and tenant.
- Upstream schema changes never bypass classification gates.

### 9.3. Safe Differential Testing

Compare legacy vs. candidate code **over identical synthetic inputs** checking invariants. If statistical calibration from live systems is justified, consume **approved non-identifying aggregates** reviewed for inference risk rather than pulling raw rows onto a laptop.

### 9.4. Localizing Tests Without Copying Real Customers

Synthesize realistic multilingual names, addresses, Vietnamese diacritics, multi-script strings, and normalization edge cases cleanly instead of grabbing live customer tables `"to get authentic local formatting"`.

### 9.5. Load Tests Must Never Trigger Live SMS or Charges

Even synthetic orders trigger external webhooks if miswired. Wire mock endpoints, isolated sandbox keys, network egress blocks, fake domains, and strict assertions verifying zero production side effects.

## 10. Selecting Test-Data Strategies by Risk

### 10.1. Strategy Comparison

| Option | Testing fidelity | Re-ID / copy risk | When to prefer |
|---|---|---|---|
| Handcrafted synthetic fixtures | High for unit & security checks | Low if void of real values | Most unit & integration tests |
| Generated synthetic relational sets | High for scale, schema & FKs | Depends on generator hygiene | Load & functional regression |
| Synthetic data via aggregate stats | Matches production skew closer | Stats leak if overly granular | Performance/analytics with review |
| Safe public/reference datasets | Useful for general algorithms | Verify license & data class first | When domain data isn't proprietary |
| Explicit mocks / service virtualization | High for API contract behavior | Zero customer rows needed | Cross-service integration |
| Approved anonymized datasets | Helpful for rare data-quality edges | Residual risk per assessment | Narrow approved edge cases |
| Pseudonymized prod-derived subsets | Rare defect reproduction | Often still linkable/personal | Strict governed exceptions only |
| Raw/full production dumps | High fidelity, huge blast radius | Extreme unnecessary duplication | Avoid; never a default test path |

### 10.2. Hierarchy of Preference

1. Handwritten synthetic test cases.
2. Deterministic seeded synthetic corpora.
3. Lawfully cleared domain reference datasets.
4. Virtualized services, mocks, and contract tests.
5. Statistically calibrated synthetic generators after privacy/utility review.
6. **Narrow exceptions** using reviewed, heavily protected production-derived extracts.
7. Raw production dumps—an anti-pattern to block, never an accepted standard.

### 10.3. Separate Infrastructure Parity from Data Sourcing

A `"production-like"` environment can pair IaC parity with purely synthetic data; a `"production replica"` mirrors live data. Never tag a live replica `"synthetic"` just because it sits inside a `sandbox` cloud account.

### 10.4. Cost vs. Payoff

Building factories carries upfront engineering work, yet pays back in **reproducibility, security regression suites, effortless cleanup, and team autonomy** while avoiding incident costs and bloated retention. Judge cost across the full data lifecycle rather than how fast `pg_dump` runs.

### 10.5. When Standard Synthetic Fixtures Fall Short

Ask pointed questions: `"Which concrete bug fails synthetic modeling?"`, `"What minimum fields/rows suffice?"`, `"Can structural shapes substitute for identities?"`, `"Can safe in-production metrics diagnose it without copying rows?"` Only open exception reviews once answered.

## 11. Masking and Pseudonymization Are Not Anonymization

### 11.1. Static Data Masking

Replacing names, emails, and phones inside a copy reduces direct exposure, yet still demands checking:
- Were nested JSON keys and free-text notes scanned completely?
- Were cross-table referential correlations preserved?
- Do birthdates, locations, jobs, rare purchases, or stable IDs remain?
- Does the mapping table or secret sit in an environment accessible to testers?
- Did intermediate staging buffers or logs save unmasked records?
- Was residual linkability checked against auxiliary datasets?

**"Static masking"** names a transform step—it never proves personal data vanished.

### 11.2. Dynamic Masking

Live production-derived DBs store full names and phones in plaintext while runtime views mask output for certain roles. Admins, backup jobs, `CTAS` exports, ETL connectors, and privileged users can still read plaintext. Dynamic masking never converts a **raw test copy into synthetic data**.

### 11.3. Pseudonymization

Swapping `customer_id` for a token shields direct IDs, yet whenever lookups or quasi-identifiers linger:
- Records remain relatable to individuals.
- Re-identification works via key theft or dictionary attacks.
- Temporal, location, or order patterns stay distinctive.
- Reusing stable tokens across suites allows longitudinal profiling.
- Partners receiving consistent tokens can link external data.

### 11.4. Hashing and Salting

Plain hashes of low-entropy emails or phones crack rapidly via dictionary tables. Managed-key HMAC slows guessing in scope, yet:
- HMAC outputs stay linkable inside that scope.
- Key governance, rotation, and access control create overhead.
- Unhashed secondary fields still identify subjects.
- When real-identity linkage isn't required, generate fresh **synthetic IDs**.

Never write `SHA256(email) = anonymized` into policy.

### 11.5. Tenant-Scoped Synthetic Tokens

When simulating relationships, generate fresh synthetic tokens **scoped per test tenant and run** instead of reusing production-derived deterministic hashes or values valid against live APIs.

### 11.6. Retain Origin and Data Class Truthfully

Even after masking, a production-derived subset retains its origin and requires risk classification. Never tag masked prod exports `data_origin=SYNTHETIC`—that falsifies governance metadata.

## 12. Assessing Anonymization and Re-Identification Risk

### 12.1. Anonymity Is an Assessed Outcome, Not a Regex Rule

A dataset counts as anonymized only when re-identification is no longer reasonably feasible under applicable criteria and release context, backed by evidence weighing adversary capabilities, auxiliary datasets, transformations, and recipients. Statutory bars differ; zero universal regex rules exist.

### 12.2. Three Core Risks to Test

1. **Singling out:** Can one isolate an individual record uniquely?
2. **Linkability:** Can records be matched across datasets to the same person?
3. **Inference:** Can sensitive facts be deduced with high probability from attribute combinations?

Masking email while leaving exact timestamps, GPS coordinates, and rare events enables swift re-identification.

### 12.3. Quasi-Identifiers

| Attribute | Why risk stays high |
|---|---|
| Exact birthdate | Paired with ZIP/city and gender, often unique |
| Precise GPS | Pinpoints home and workplace |
| Rare items/treatments | Easily matched to external events |
| Small teams/employers | Tiny cohorts single out members |
| Transaction timestamps | Match receipts, logs, or external records |
| Unique device IDs | Track across sessions or join external logs |
| Free-text notes | Names, contract IDs, and unexpected secrets |
| Document/image metadata | EXIF tags, author fields, raw filenames |
| Network/IP history | Infers identity and physical location |
| Stable cross-system tokens | Enable linkage without plaintext names |

### 12.4. k-Anonymity, l-Diversity, and Differential Privacy

Statistical techniques aid privacy engineering without offering magic silver bullets:
- **k-anonymity:** enforces minimum group size on quasi-identifiers; remains vulnerable to attribute inference and external linkage.
- **l-diversity / t-closeness:** strengthen distribution properties inside groups while still relying on sound modeling and implementation.
- **Differential privacy:** provides formal guarantees tied to noise calibration and privacy budgets—not something achieved merely by slapping `"DP"` on a table.
- **Suppression / generalization:** reduces utility or leaks small cells across multiple published views.

Never enshrine universal `k` or `epsilon` numbers across every dataset blindly.

### 12.5. Utility–Privacy Trade-Off

Coarsening timestamps or geographies can erase the very edge condition a bug needs. Separate **structural test invariants** (boundary dates, timezone transitions) from **real personal histories**, generating synthetic fixtures targeting those invariants directly.

### 12.6. Human Review and Evidence

Any approved anonymized production-derived dataset requires a **documented re-identification assessment**, output inspections, risk-appropriate independent challenge, accountable owners, known limitations, recipient bounds, and expiry—never assume safety just because a job is called `anonymize-v2`.

## 13. Secure Test-Data Provisioning Architecture

### 13.1. Default Workflow

```mermaid
flowchart TD
    A[QA or developer test request] --> B[Approved test scenario contract]
    B --> C{Can synthetic generator satisfy assertions?}
    C -->|Yes| D[Generate synthetic data in isolated environment]
    C -->|No| E[Evaluate alternate mocks/stats/controlled traces]
    E --> F{Need production-derived content substantiated?}
    F -->|No| D
    F -->|Yes| G[Exception review with data owner/security/privacy]
    G --> H{Authorized and scoped?}
    H -->|No| I[Reject and redesign test]
    H -->|Yes| J[Approved minimal transform in restricted boundary]
    J --> K[Assess re-identification and inspect output]
    K --> L{Release gate passes?}
    L -->|No| I
    L -->|Yes| M[Isolated short-lived test copy]
    D --> M
    M --> N[Run tests + safe metadata audit]
    N --> O[Copy cleanup and verification]
```

### 13.2. Data Contracts per Test Job

Document:
- Test objectives, assertions, and needed entities/fields.
- Synthetic scenario ref or approved source scope.
- Environment, tenant, recipient, and region.
- Provenance/origin declaration.
- Data classes and any approved de-identification steps.
- Authorized actors, workloads, and network egress rules.
- Retention window and cleanup deadlines.
- Backup, artifact, CI, and logging constraints.
- Output restrictions, IAM controls, and evidence paths.
- Reviewer/exception approver and active policy version.

### 13.3. Block Direct Production Source Connections by Default

CI runners and test suites should hold zero production DB credentials or network routes. Where integration flows mimic live vendor APIs, rely on mocks or approved sandboxes—never export production secrets.

### 13.4. On-Demand Scenario Datasets

Generators spin up short-lived, self-cleaning datasets tailored to exact scenarios:
- `test-data-tenant-isolation-v3`
- `test-data-cdc-replay-v2`
- `test-data-long-tail-unicode-v1`
- `test-data-retention-hold-v4`
- `test-data-kms-policy-negative-v1`

Eliminate the shared `"golden production dump"` passed from team to team.

### 13.5. Quarantine Unknown Provenance

An archive named `sample_anonymized_2026.sql` lacking verified lineage must never enter shared QA. Tag `PROVENANCE_UNKNOWN`, quarantine, restrict access, and investigate—if production origin surfaces, escalate via incident triage.

### 13.6. Protect De-Identification Intermediates Too

Pipelines routinely flush raw staging dumps to temporary disks before masking outputs. Guard source extraction, worker memory/scratch disks, temporary files, and exception logs; release outputs solely after classification and risk checks clear.

## 14. Environment Architecture: Production-Like Without Production Data

### 14.1. Match Configuration Parity

Reproduce:
- IaC schemas and network topology.
- Database engine versions, indexes, and planner statistics shapes.
- Service dependencies and API contracts.
- AuthZ policies and tenant boundaries.
- KMS encryption workflows and key-policy tests.
- Structured logging and observability sinks (safely).
- Async queues, TTLs, and retry mechanics.
- Backup and restore pipelines.

Exclude **live customer rows, active credentials, and session tokens**.

### 14.2. Hard Environment Segmentation

Non-production accounts and VPCs must:
- Separate IAM identities, roles, and KMS keys from production.
- Block routing toward production DBs and control planes by default.
- Share zero production KMS decrypt permissions.
- Enforce tight inbound/outbound network filters.
- Maintain environment-isolated logs and retention rules.
- Issue ephemeral workload credentials tied to cleanup.
- Route external webhooks to isolated mock/sandbox targets.

### 14.3. CI Runner Boundaries

Third-party CI workers execute code and retain logs/artifacts outside primary cloud boundaries. Treat CI SaaS providers as external processors when live data ever touches them—never pretend a private Git repo equals a hardened production enclave.

### 14.4. Realistic Traffic Without Live Recipients

Synthetic runs must never email, SMS, charge, or dispatch carriers in production. Wire mock servers, scoped sandbox tokens, network egress blocks, reserved test domains, and explicit assertions confirming zero production side effects.

### 14.5. Container Images and Volumes

Never `COPY` SQL dumps into Docker images. Registries, layer caches, ephemeral runner volumes, EBS snapshots, and automated backups routinely outlive test clusters. CI cleanup must sweep **artifacts, volumes, and image layers** per policy.

### 14.6. Shared Staging Is Not a Safe PII Enclave

Accessed by cross-functional teams and contractors, shared staging frequently carries broader exposure risk than production. If an approved exception demands production-derived extracts, provision a restricted single-purpose enclave instead of shared staging.

## 15. IAM, ABAC, JIT, and Segregation of Duties for Test Data

### 15.1. "Non-Production" Does Not Permit Sloppy Least Privilege

Test environments still harbor high-value targets:
- Synthetic data: protect integrity and block accidental bridges to production.
- Production-derived extracts: protect strictly by content sensitivity, purpose, and actor.
- Secrets, source code, and infra config: leaks here can compromise production directly.

Never configure `allowEveryoneRead=true` just because it says QA.

### 15.2. Principal Roles

- Developers: author synthetic fixtures and run code tests.
- QA automation: scoped strictly per pipeline and job.
- Test platform operators: manage infra, not raw personal rows.
- Security reviewers: inspect safe metadata/evidence without default raw access.
- Data owners: approve exceptions and scopes.
- Vendor testers: confined to isolated sandboxes and approved purposes—zero bulk exports.
- Backup/DR operators: test recovery mechanics without open plaintext browsing.
- CI workload identities: ephemeral, minimal-privilege tokens.

### 15.3. Attribute-Based Policies

Illustrative policy evaluation:
```text
allow read =
  environment == "TEST"
  AND data_origin == "SYNTHETIC_GENERATED"
  AND actor_has_test_role
  AND tenant_scope_verified
  AND approved_test_purpose
  AND no_incident_freeze
```

Production-derived exceptions demand dedicated approvals, isolated enclaves, and strict PEPs—never trust self-declared `data_origin` headers.

### 15.4. JIT and Privileged Reads

When an approved exception lets an analyst inspect a production-derived subset:
- Bind to explicit case ref, purpose, and exact field/row scope.
- Enforce IdP authentication, MFA, and approvals per policy.
- Minimize access scope and duration.
- Log safe access audits.
- Block arbitrary file downloads.
- Enforce automatic session expiration and grant revocation.
- Complete post-access evidence cleanup and retention.

### 15.5. Separation of Duties

Never allow one developer to pull a dump, certify `"masked enough"`, open buckets, approve their own exception, and purge audit logs. Separate requester, data/business owner, security/privacy reviewer, implementer, and independent verifier per risk.

### 15.6. Audit Effective Permission Chains

Strict DB ACLs fail if storage snapshots, export buckets, or broad KMS grants yield plaintext access sideways. Audit the full graph: **DB grants + cloud IAM + restore paths + KMS keys + export sinks**.

## 16. Credentials, Keys, and Egress: Hidden Side Effects of Production Dumps

### 16.1. Production Tables Hide Secrets Too

Dumps routinely pull in:
- API tokens and webhook signing secrets.
- Password reset and active session tokens.
- OAuth refresh tokens.
- Active signed download URLs.
- Internal service credentials.
- Private keys and certificate material.
- Vendor integration account IDs.
- Payment processor tokens.
- Real customer endpoints and notification webhooks.

Masking a `users` table leaves secrets sitting untouched inside `settings_json` or `integration_config`.

### 16.2. Strip Secrets at Extraction Time

Best practice drops secret columns at the source query entirely. Tests run solely on inert placeholder keys plus outbound production denies. Whenever any extract accidentally captured live credentials, assess exposure and rotate/revoke per incident policy rather than merely masking copies.

### 16.3. Test Runs Can Mutate Real World State

Test webhooks aimed at live carriers or payment processors trigger real charges and dispatches. Enforce gating on **target identity and network transport**—synthetic rows still cause real harm if pointed at live endpoints with valid credentials.

### 16.4. Secret Scanners Are Not Safety Guarantees

Secret scanners help catch known token formats yet miss custom tokens, encoded blobs, and contextual credentials. Passing a scanner never justifies packing production dumps into artifacts.

### 16.5. DNS and Hostname Traps

Never validate nonprod egress solely by checking if `"test"` sits in a hostname. Verify authoritative resource identities, IAM boundaries, egress allowlists, and integration negative tests—`api.vendor.com` might route straight to live customers.

### 16.6. Sensitive Metadata in Debug Logs

Keep connection strings (containing passwords), signed URLs, PII-carrying hostnames, raw SQL bind parameters, and live tokens out of logs. Record opaque refs and bounded result codes instead.

## 17. Logging, Telemetry, and Observability in Test Environments

### 17.1. Tests Often Log More Verbose Data Than Production

Debug flags, Hibernate SQL binds, verbose request tracing, failure screenshots, and crash dumps spawn **denser copies than production**. Letting a production dump enter test quickly splatters raw records across every telemetry sink.

### 17.2. Telemetry Sink Risk Map

| Sink | Typical leaked payload | Control |
|---|---|---|
| Spring Boot logs | Full request bodies, auth headers | Structured allowlists and redaction |
| SQL logging | Bind values, returned rows | Disable raw binds; log safe query IDs |
| APM traces | Query strings, custom span tags | Strict attribute allowlists |
| Test reports | Raw actual vs. expected diffs | Assert solely on synthetic data |
| Screenshots / videos | Customer profiles rendered in UI | Fake UI fixtures; restricted artifact TTLs |
| CI console | Dump snippets and stack traces | Redact secrets; omit raw rows |
| SIEM / DLP findings | Matched raw PII lines | Opaque finding refs; restricted evidence vault |
| AI debug transcripts | Full prompts and error contexts | Minimal synthetic contexts |
| Support tickets | Attached CSVs or SQL dumps | Case refs only; zero live dumps |

### 17.3. Safe Test-Data Audit Event Example

```json
{
  "event_ref": "TESTDATA-EVT-0007",
  "job_ref": "CI-TESTDATA-004",
  "environment_ref": "ISOLATED_TEST_A",
  "dataset_ref": "SYNTHETIC_SHIPPING_V3",
  "origin_class": "SYNTHETIC_GENERATED",
  "policy_version": "TESTDATA_POLICY_V2",
  "purpose_ref": "TENANT_AUTH_REGRESSION",
  "decision": "ALLOW_SYNTHETIC_ONLY",
  "action": "CREATE_TEST_FIXTURE",
  "record_count": 2500,
  "artifact_ref": "FIXTURE-RECEIPT-TEST-007",
  "observed_at": "2026-11-30T08:00:00Z"
}
```

An `ALLOW_SYNTHETIC_ONLY` event records the policy engine's trusted decision rather than guaranteeing nobody altered files downstream. Exclude raw identities, bearer tokens, and signed URLs.

### 17.4. Telemetry Logs Need Retention Too

CI logs and test reports routinely outlive ephemeral test DBs. Inventory log vendors, retention/holds, ACLs, and deletion mechanics—never declare cleanup complete after dropping a QA DB while CI logs preserve raw rows.

### 17.5. Synthetic Fake-Secret Canary Tests

Inject clearly inert markers like `TEST_SECRET_NOT_REAL_123` to verify serializers and log pipelines strip sensitive values. Never generate live keys for tests, and keep synthetic fixtures out of real third-party providers. Assert absence across every reachable test sink.

### 17.6. Lost Log Visibility Does Not Equal Clean

When CI scanners or log collectors lack read permissions, emit `SOURCE_UNVERIFIED` rather than claiming `no PII found` over blind spots. Track source health as a core governance metric.

## 18. Git, CI/CD, Artifacts, and Developer Workstations

### 18.1. Dumps Committed to Repositories

Removing `customer_prod_dump.sql` in `HEAD` leaves copies inside Git history, developer clones, CI caches, and forks. Trigger incident response covering history cleanup strategy, retention review, and secret rotation—never force-rewrite shared history without coordination.

### 18.2. CI Artifact Retention

Test reports, coverage bundles, screenshots, DB dumps, build caches, and logs often reside in external storage services. Inventory:
- Artifact name, type, data class, and origin.
- Creating pipeline/workload identity.
- Cloud/vendor storage location.
- Authorized readers and downloaders.
- Retention clock and expiry.
- Encryption and access controls.
- Backup and object versioning behavior.
- Cleanup verification proof.

### 18.3. Pull-Request Environments

Short-lived PR previews spin up:
- Ephemeral DB volumes.
- Object buckets.
- Redis caches.
- Preview secrets.
- Registry container layers.
- Failure screenshots.
- External preview URLs.

Seed strictly with synthetic fixtures paired with automatic expiry and revocation. Block forked untrusted PRs from reading privileged datasets or secrets.

### 18.4. Local Workstation Copies

Pulling a dump into `~/Downloads` exposes copies via:
- Automatic cloud drive sync.
- Endpoint backup agents.
- Malware/ransomware exposure.
- Local OS search indexes.
- Shared network folders.
- IDE extensions and local AI assistants.
- Browser download/upload histories.

MDM policies, endpoint controls, and no-download enclaves cut exposure without requiring intrusive surveillance outside approved privacy policies.

### 18.5. Shared Bug Reports

Never attach raw live customer JSON to bug tickets. Attach **synthetic reproduction cases**, opaque correlation refs, bounded error codes, and schema versions. When real payloads are truly essential, store inside a restricted case vault behind explicit approval.

### 18.6. Zero Real Secrets in Fixtures

Test keystores, `.env` defaults, and seed SQL files must never embed real production tokens. Combine CI secret scanning with strict provenance reviews and outbound network controls.

## 19. Backups, Snapshots, Replication, and Recovery Drills

### 19.1. DR Tests Rarely Need Real Customer Content

Recovery mechanics, failovers, and restore automation verify cleanly against encrypted synthetic snapshots matching production engine and IAM layouts. When DR tests genuinely validate live production RPO/RTO metrics, execute inside **hardened enclaves under production-grade controls**, never open shared developer environments.

### 19.2. A Single DB Clone Spawns Many Copies

- Source snapshot.
- Cross-region replica.
- Cross-account shared snapshot.
- Restored target test DB.
- Automated backups of the test DB itself.
- Write-ahead logs (WAL) and CDC archives.
- Object bucket versioning.
- Derived CI artifacts and manual exports.

Never log a single `"test clone created"` line and ignore the rest.

### 19.3. Key and Restore Permission Chains

```text
Snapshot read/share
 + KMS decrypt/data-key access
 + Restore DB in reachable network
 + SQL/database privileges
 = capability to read recovered plaintext
```

A user lacking `SELECT` on production still extracts plaintext if test/DR restore permissions open those four links together. Audit effective restore and key chains.

### 19.4. Restores vs. Retention and Deletion

Restoring stale snapshots revives records deleted or rectified in production. Enforce deletion/rectification ledgers, **isolate restores until reconciled**, and reapply current classifications and IAM. Lawful DR policies may preserve immutable archives within approved schedules—avoid falsely claiming every backup version was wiped.

### 19.5. Decommissioning and Expiry

Wrapping up QA or DR drills requires verifying:
- Source snapshot shares revoked.
- Ephemeral test DBs torn down.
- Noncurrent object versions and replicas handled per policy.
- Temporary KMS grants revoked.
- Ephemeral credentials expired.
- CI logs/screenshots bound to strict retention.
- Downstream vendor copies tracked.
- Holds or exceptions recorded clearly.

### 19.6. Never Nuke Shared Keys for Fast Cleanup

Shared KMS keys often encrypt production, active backups, and multiple tenants simultaneously. Crypto-erasure requires strict scope, legal/BCP review, key-copy mapping, and formal sign-off—never treat destroying shared keys as routine test teardown.

## 20. Developer/QA Productivity and Safer Debugging

### 20.1. Reduce Copy Pressure Through Better Observability

Enable rapid troubleshooting using:
- Opaque correlation and request refs.
- Bounded error codes and allowlisted trace attributes.
- Non-identifying aggregate metrics and distributions.
- Scoped feature flags.
- Controlled event replay with synthetic payloads.
- Automated synthetic repro scripts.
- Read-only redacted metadata diagnostics for on-call.
- Tight log retention bounds.
- Structured trace capture devoid of raw PII.

Strong observability lets engineers solve bugs without touching customer dumps.

### 20.2. Challenge `"Only Reproduces on Real Data"`

Defects triggered by UTF-8 encodings, oversized strings, timezone boundaries, FK graphs, nulls, concurrency races, or out-of-order events reproduce cleanly from synthetic inputs modeling **failure shape**—zero customer identities needed. Capture preconditions and input classes rather than real rows.

### 20.3. Diagnosing Live State Inside Production Boundaries

Where data invariants must be inspected against live records, execute **read-only diagnostic queries inside the approved production boundary** returning strictly safe metadata counts—invariant failure totals, schema version histograms, duplicate-key counts, null percentages, or query planner statistics. Screen aggregates for small-cohort inference risks.

### 20.4. Stale Dumps Degrade Debug Reliability

Weeks-old production dumps carry drifted schemas, obsolete IAM grants, and stale feature states. Versioned synthetic fixtures paired with strict data contracts deliver superior reproducibility without governance drift.

### 20.5. Lock In Fixes With Synthetic Regressions

Once a defect resolves, preserve a **minimal synthetic regression fixture** linked to issue metadata—never archive production dumps forever as `"regression tests"`. Even if initial repro relied on an exceptional production-derived case, rewrite an equivalent synthetic test verifying failure reproduction before retiring the sensitive copy.

## 21. Third-Party Sandboxes and External Debugging

### 21.1. Vendor Sandboxes Still Receive External Copies

Third-party `"sandbox"` endpoints for payment, carrier, helpdesk, or monitoring SaaS frequently:
- Log full HTTP requests and responses.
- Expose payloads to vendor support agents.
- Persist snapshots and caches on distinct schedules.
- Forward data to subprocessors.
- Operate in regions outside primary production contracts.
- Permit client-side CSV downloads.

Never upload production-derived CSVs just because an API host says `sandbox`.

### 21.2. Handling Vendor Requests for Dumps to Debug

Follow a strict sequence:
1. Pinpoint exact schema, invariant, or error condition needed.
2. Supply a synthetic reproduction package first.
3. Share metadata-only contract/API traces.
4. If unresolved, hold supervised screen-sharing inside an isolated approved boundary before exporting anything.
5. Only if production-derived extracts remain strictly proven necessary, route through data owner, security, privacy/legal, and vendor review with field/row bounds and strict cleanup.
6. Track vendor copy handling, retention, and disposal boundaries afterward.

### 21.3. Existing Production Contracts Do Not Approve Debug Dumps

A carrier authorized to process live shipping notifications does not automatically hold authorization to ingest the full customer database to troubleshoot a bug. Re-evaluate **purpose, data categories, recipients, and locations** per activity.

### 21.4. Processor and Subprocessor Copies

After uploading attachments to vendor support portals, an email claiming `"deleted"` may reflect only ticket UI removal. Track explicit states: `REQUESTED`, `ACKNOWLEDGED`, `REPORTED_DELETED`, `VERIFIED_IN_SCOPE`, and `UNVERIFIED_INTERNAL_COPY`—never certify global deletion over invisible vendor backups.

### 21.5. Cross-Border and Remote Support Access

Vendor engineers overseas or external CI clouds viewing nonprod data still trigger residency and transfer obligations. Route regional and contractual reviews to privacy/legal/contract owners backed by technical data-flow proof—never judge compliance from server IPs alone.

### 21.6. Offboarding Providers

Revoke API tokens, SSO/OAuth grants, temporary signed URLs, cross-account IAM/KMS trusts, and portal attachment scopes; collect scoped deletion/retention assurances; document remaining blind spots; and confirm zero ongoing uploads. Token revocation never erases files partners downloaded earlier.

## 22. AI Assistants, LLMs, and Production-Derived Test Data

### 22.1. AI Tools Create Immediate External Copy Paths

Pasting production payloads into AI chats `"for quick debugging"` transmits:
- Direct identifiers, emails, and street addresses.
- Financial, medical, and private support notes.
- API secrets, tokens, and internal URLs.
- Customer and tenant behavioral history.
- Proprietary source code with secrets.
- Raw error traces and SQL dumps.

Model endpoints, prompt histories, provider telemetry logs, vector indexes, generated summaries, and support caches constitute **governed destinations**. Retention and model-training rules depend on provider contracts and settings—never guess either way.

### 22.2. Prompts Never Substitute for Policy Enforcement

Adding `"never output PII"` in a system prompt never replaces:
- Source-side field allowlists.
- SQL, object, and tool authorization.
- Approved recipient and model endpoint vetting.
- Tenant and case isolation checks.
- Pre-prompt redaction and minimization.
- Output logging and retention boundaries.
- Vendor security and legal contracts.

### 22.3. Using AI to Generate Synthetic Fixtures

Models can draft fixtures from **fictional schemas, domain rules, and abstract specifications devoid of customer data**. Rules:
- Never seed prompts with live production records asking to `"create similar fake variants"`.
- Inspect generated emails, phones, and patterns so nothing collides with live routes.
- Decouple outputs strictly from real customer directories.
- Enforce reserved test domains.
- Record generator model versions and prompt templates where reproducibility matters.
- Test uniqueness, FK constraints, tenant boundaries, and safety invariants.
- Never slap `"anonymous"` onto AI outputs derived from real source records.

### 22.4. LLM Evaluation Datasets

Evaluating support models safely:
- Author fictional scenarios and controlled synthetic dialogues.
- Derive ground-truth labels directly from workflow rules.
- Prohibit real customer transcripts as default eval sets.
- Check small-cohort inference and output memorization risks.
- Achieve high quality assurance with zero live PII.
- Approve external model processors prior to handling any real extracts.

### 22.5. Embeddings and Vector Stores

Embeddings are not inherently anonymous; chunks, vector metadata, and nearest-neighbor retrieval often reconstruct sensitive facts. Synthetic-first RAG tests require purely fictional corpora, isolated indexes, short TTLs, and strict tool ACLs. Any production documents already indexed must undergo full derived-copy lifecycle governance rather than merely deleting source files.

### 22.6. IDE Plugins and "Shadow AI"

IDE extensions and CLI agents routinely index open project directories and push code/fixture context to external endpoints. Configure data-class exclusions, restrict to approved models/tools, enforce secrets hygiene, and never leave raw SQL dumps inside developer workspaces trusting plugins will ignore them.

## 23. Privacy/Legal, Security, and Organizational Accountability

### 23.1. Purpose Limitation

Data gathered to fulfill orders carries zero automatic permission for demos, load benchmarks, AI training, or vendor debugging. Business owners must articulate specific purposes; privacy/legal confirm lawful bases, contracts, and data-subject duties where relevant; security verifies technical safeguards.

### 23.2. Statutory Obligations Do Not Exempt Test Environments

Non-production environments receive zero blanket immunity from data-protection duties. Handling production copies can trigger access, retention, cross-border transfer, data-subject erasure/rectification, and breach-notification duties under applicable laws.

### 23.3. Roles and RACI

| Activity | Accountable (illustrative) | Responsible | Consulted |
|---|---|---|---|
| Confirm testing necessity | Product / data owner | QA / engineering | Security, privacy |
| Classify source & test copy | Data owner | Data steward / platform | Security / privacy |
| Maintain synthetic factory | Engineering owner | QA / platform | Data owner / security |
| Approve prod-derived exception | Authorized risk / data authority | Requester | Security / privacy / legal |
| Execute scoped copy/transfer | Platform / data owner | Engineer / operator | Security |
| Assess re-identification risk | Named qualified reviewer / owner | Specialist / tester | Privacy / legal / security |
| Govern target IAM / KMS | Platform control owner | Cloud / IAM team | Security |
| Approve external test vendor | Business / vendor owner per charter | Procurement / product | Privacy / legal / security |
| Execute deletion / retention cleanup | Lifecycle owner | Operators / vendors | Legal / privacy / security |
| Incident containment | Incident commander | SOC / platform | Data owner / privacy |
| Independent assurance | Audit / test authority | Reviewer / tester | Control owners |

This illustrative RACI requires splitting decisions cleanly wherever multiple Accountable parties exist—never dump every legal basis or business decision onto the Security officer alone.

### 23.4. Exceptions Require Independent Review

Requesters demanding live dumps must never self-select data, declare it `"anonymized"`, and sign off release. Elevated requests require:
- Necessity and alternatives justification.
- Data owner scope approval.
- Privacy/legal obligations assessment.
- Security validation of controls and recipients.
- Authorized risk owner acceptance of residual risk.
- Engineering execution strictly along minimal paths.
- Independent verification of output and target enclaves.
- Firm expiration and copy disposal proof.

### 23.5. Breach vs. Policy Violation

Spotting live records inside test environments does not automatically prove external exfiltration or statutory breach; investigate reach, access logs, active safeguards, external transmissions, and legal duties. Still, treat it immediately as a **priority triage signal** rather than shrugging `"no attacker touched it"`.

### 23.6. Training and Developer Experience

Embed `"how to generate compliant fixtures"` straight into onboarding and repo templates. Policies declaring `"no prod data"` without supplying generators, synthetic datasets, safe telemetry, and support channels inevitably drive workarounds.

## 24. YAML Policy: Test-Data Provenance and Default Deny

### 24.1. Policy Logic Example

```yaml
policy_ref: TEST_DATA_PROVENANCE_V3
policy_version: 3
state: ILLUSTRATIVE_ONLY
scope:
  environments:
    - DEV
    - TEST
    - QA
    - STAGING
    - CI
    - DEMO
  asset_types:
    - database
    - object_dataset
    - test_report
    - log_stream
    - event_topic
    - snapshot
    - ai_eval_dataset

default_behavior:
  allowed_provenance:
    - SYNTHETIC_GENERATED
    - APPROVED_REFERENCE
  unknown_provenance: QUARANTINE
  production_origin: DENY_BY_DEFAULT
  unclassified_data: QUARANTINE
  raw_production_credentials: FORBIDDEN
  real_customer_communications: DENY

synthetic_generation:
  schema_contract_required: true
  fixture_seed_required: true
  tenant_isolation_required: true
  use_test_domains_only: true
  real_data_seed: forbidden
  external_provider_egress: mock_or_approved_sandbox
  deterministic_generation: preferred

conditional_production_derived_exception:
  required_authorities:
    - named_data_owner
    - privacy_legal_review_if_applicable
    - appointed_security_reviewer
    - authorized_risk_approver
  require_specific_test_assertion: true
  require_alternatives_review: true
  require_minimal_field_and_record_scope: true
  require_processing_before_export_when_feasible: true
  require_residual_reidentification_assessment: true
  require_isolated_enclave: true
  require_jit_access_and_safe_audit: true
  require_region_and_recipient_approval: true
  require_expiry_and_copy_inventory: true
  require_verified_cleanup: true
  no_auto_declassification_from_masking: true
  no_self_approval: true

runtime_controls:
  no_production_database_credentials_in_ci: true
  deny_unapproved_production_egress: true
  no_data_bearing_artifacts_without_policy: true
  logs_metadata_only: true
  unknown_source_health: FAIL_OR_REVIEW
  detect_schema_and_provenance_drift: true
  revalidate_on_new_source_or_recipient: true

governance:
  data_owner_ref: DATA_OWNER_REGISTER
  security_ref: SECURITY_DATA_PROTECTION
  privacy_ref: PRIVACY_REVIEW
  incident_ref: INCIDENT_RESPONSE
  evidence_policy_ref: TESTDATA_AUDIT_RETENTION
```

This is a **policy model**, not native Spring Boot, CI, or DLP syntax; writing YAML accomplishes nothing without runtime policy evaluators, identity/provenance registries, cloud/IAM/network controls, and verification tests.

### 24.2. Provenance Must Be Verified, Not Self-Declared

Caller-supplied `dataset_origin=SYNTHETIC_GENERATED` proves nothing on its own. Provisioning services demand verifiable evidence:
- Signed generator pipeline execution.
- Known schema and fixture contract versions.
- Trusted artifact registry entries.
- Absence of live seeds or unauthorized external inputs.
- Reviewed manifests and runtime controls.

Whenever provenance is unknown, never trust filenames like `fake`, `masked`, or `demo`.

### 24.3. No Wildcard Exceptions

Ban global toggles like `allow_production_data_in_all_test=true`. Scope exceptions explicitly by source dataset, fields, purpose, recipient, actor, time window, enclave, permitted operations, cleanup proof, approver, and policy version.

### 24.4. Guard Policy Relaxations

Loosening `DENY` to `WARN` widens exposure silently. Gate policy edits via code review, SoD, authorized approvals, auditing, and synthetic regression suites.

### 24.5. Automation Safety Guardrails

Automated CI gates should quarantine unknown inputs rather than blindly executing `rm -rf` across arbitrary stores, which risks wiping held evidence or needed backups. Execute destructive cleanup strictly under authorized targets with readback checks.

## 25. PostgreSQL: Building Schema/FK-Valid Synthetic Datasets

### 25.1. Schema for Isolated Test Databases Only

```sql
-- ONLY FOR AN ISOLATED TEST DATABASE.
-- Schema and all values are synthetic; not a sanitizer for production.
CREATE TABLE test_tenants (
    tenant_ref text PRIMARY KEY
);

CREATE TABLE test_customers (
    tenant_ref text NOT NULL REFERENCES test_tenants(tenant_ref),
    customer_ref text NOT NULL,
    display_name text NOT NULL,
    email text NOT NULL,
    PRIMARY KEY (tenant_ref, customer_ref)
);

CREATE TABLE test_orders (
    tenant_ref text NOT NULL,
    order_ref text NOT NULL,
    customer_ref text NOT NULL,
    amount_minor bigint NOT NULL CHECK (amount_minor >= 0),
    state text NOT NULL,
    PRIMARY KEY (tenant_ref, order_ref),
    FOREIGN KEY (tenant_ref, customer_ref)
      REFERENCES test_customers(tenant_ref, customer_ref)
);
```

Composite foreign keys catch relational bugs where child orders point across tenant lines—while **never replacing** application-level authorization checks.

### 25.2. Deterministic Seeded Population

```sql
-- Explicit fake tenants and IDs.
INSERT INTO test_tenants(tenant_ref)
VALUES ('TEST-A'), ('TEST-B');

INSERT INTO test_customers(
    tenant_ref, customer_ref, display_name, email
)
SELECT
    t.tenant_ref,
    'C-' || LPAD(n::text, 4, '0'),
    'Fixture Customer ' || n::text,
    'fixture-' || LOWER(t.tenant_ref) || '-' || n::text
      || '@example.com'
FROM (VALUES ('TEST-A'), ('TEST-B')) AS t(tenant_ref)
CROSS JOIN generate_series(1, 120) AS n;

INSERT INTO test_orders(
    tenant_ref, order_ref, customer_ref, amount_minor, state
)
SELECT
    c.tenant_ref,
    'O-' || c.customer_ref,
    c.customer_ref,
    (CAST(SUBSTRING(c.customer_ref FROM 3) AS bigint) * 13) % 20000,
    CASE
      WHEN c.customer_ref IN ('C-0007','C-0011') THEN 'RETRY'
      ELSE 'CREATED'
    END
FROM test_customers c;
```

**Never** run this against production. Reserved `@example.com` emails still require network blocks and mock mailers so test suites never hit external relays. Scaled load runs should also test integer bounds, realistic distributions, and isolated capacity.

### 25.3. Checking Foreign Keys and Synthetic Tenants

```sql
SELECT
    o.tenant_ref,
    COUNT(*) AS order_count
FROM test_orders o
GROUP BY o.tenant_ref
ORDER BY o.tenant_ref;

-- Should return zero invalid cross-tenant customer references
-- if FK is active and integrity was enforced.
SELECT COUNT(*) AS invalid_refs
FROM test_orders o
LEFT JOIN test_customers c
  ON c.tenant_ref = o.tenant_ref
 AND c.customer_ref = o.customer_ref
WHERE c.customer_ref IS NULL;
```

This operates strictly on **generated synthetic test tables**—not production data extraction or sanitization.

### 25.4. Prevent SQL Misuse

Running `INSERT INTO test_customers SELECT * FROM prod.customers` wrecks synthetic-first governance regardless of table name. Combine static SQL/PR checks catching cross-environment refs with hard IAM and network isolation.

### 25.5. Test Edge Cases Instead of Real Customers

Model edge conditions synthetically:
- Orders missing optional shipments.
- Boundary zero and max-precision amounts.
- Identical local order numbers across distinct tenants.
- Long synthetic Unicode `display_name` values.
- Records crossing retention anchor thresholds.
- Duplicate and out-of-order synthetic CDC events.

No live financial records needed.

### 25.6. Never Seed From Plain Hashes of Real Identities

Deriving `"fake IDs"` by running `SHA` over real customer IDs leaves records linkable back to production; derive deterministic test IDs strictly from schema rules and synthetic seeds.

## 26. Java/Spring Boot: Deterministic Fake Fixtures and Safe Boundaries

### 26.1. Design Goal

The Java 17+ classes below fabricate **fake contact fixtures** solely from test seeds. They do not anonymize production datasets, and generated outputs must never contact real mail or SMS gateways.

### 26.2. Test Factory

```java
import java.util.ArrayList;
import java.util.List;

record FakeCustomer(
    String tenantRef,
    String customerRef,
    String displayName,
    String email
) {}

final class SyntheticCustomerFactory {

    List<FakeCustomer> generate(String tenantRef, int count) {
        if (!tenantRef.matches("TEST-[A-Z0-9_-]+")) {
            throw new IllegalArgumentException("Only synthetic tenants");
        }
        if (count < 0 || count > 100_000) {
            throw new IllegalArgumentException("Bound fixture count");
        }
        var out = new ArrayList<FakeCustomer>(count);
        for (int i = 1; i <= count; i++) {
            String customerRef = "SYN-C-" + i;
            String email = "fixture-" + tenantRef.toLowerCase()
                + "-" + i + "@example.com";
            out.add(new FakeCustomer(
                tenantRef,
                customerRef,
                "Fixture Customer " + i,
                email
            ));
        }
        return List.copyOf(out);
    }
}
```

Outputs rely exclusively on test constants and loop counters without touching production DBs, dumps, or real customers. Randomized generators must log explicit seeds, versions, and timestamps for reproducibility.

### 26.3. Test-Only Workflow Guard

```java
enum DataOrigin {
    SYNTHETIC_GENERATED,
    APPROVED_REFERENCE,
    PRODUCTION_DERIVED,
    UNKNOWN
}

record TestDataManifest(
    String datasetRef,
    String environmentRef,
    DataOrigin origin,
    String policyVersion,
    String generatorRunRef,
    String approvalRef
) {}

final class TestDataGate {
    void assertAllowedForRegularTest(TestDataManifest m) {
        if (m.origin() != DataOrigin.SYNTHETIC_GENERATED
            && m.origin() != DataOrigin.APPROVED_REFERENCE) {
            throw new IllegalStateException(
                "NON_SYNTHETIC_TEST_DATA_REQUIRES_REVIEW");
        }
        if (!m.environmentRef().startsWith("ISOLATED_TEST_")) {
            throw new IllegalStateException("INVALID_TEST_SCOPE");
        }
    }
}
```

**Security limitation:** If callers construct `TestDataManifest` themselves, they can spoof `origin`. Production gates verify trusted manifests backed by artifact registries, signed provenance attestations, authenticated job identities, IAM/egress controls, and content scanners.

### 26.4. Contract Test Blocking Production Endpoints

```java
record TestEndpointConfig(
    String environmentRef,
    String paymentEndpointRef,
    String notificationEndpointRef
) {}

final class TestEndpointPolicy {
    void validate(TestEndpointConfig c) {
        if (!"ISOLATED_TEST_A".equals(c.environmentRef())) {
            throw new IllegalArgumentException("Not a test scope");
        }
        if (!"MOCK_PAYMENT".equals(c.paymentEndpointRef())
            || !"MOCK_NOTIFICATION".equals(c.notificationEndpointRef())) {
            throw new IllegalStateException(
                "REAL_EXTERNAL_SIDE_EFFECT_BLOCKED");
        }
    }
}
```

This verifies **test configuration assertions** without substituting for VPC egress firewalls; live adapters must be stubbed and blocked at the transport layer.

### 26.5. Careful Spring Test Profiles

```yaml
# Illustrative application-test.yml, not a complete Spring config.
spring:
  config:
    activate:
      on-profile: isolated-test
  datasource:
    url: jdbc:postgresql://isolated-test-db.invalid:5432/synthetic
    username: synthetic_test_user
    # Password sourced from a test-only secret manager, not hardcoded.
testdata:
  allowed-origin: SYNTHETIC_GENERATED
  job-policy-ref: TEST_DATA_PROVENANCE_V3
external:
  payment: MOCK_ONLY
  notification: MOCK_ONLY
```

`isolated-test-db.invalid` is an illustrative non-routable hostname. Real test suites spin up Testcontainers or isolated ephemeral DBs segmented completely from production credentials and networks—Spring profiles alone do not enforce infra boundaries.

### 26.6. Negative Tests

```java
// JUnit 5-style illustrative tests.
@Test
void productionDerivedDataMustNotEnterRegularTest() {
    var manifest = new TestDataManifest(
        "PROD_DUMP_TEST", "ISOLATED_TEST_A",
        DataOrigin.PRODUCTION_DERIVED,
        "TEST_DATA_PROVENANCE_V3",
        "UNVERIFIED", null
    );

    assertThrows(IllegalStateException.class,
        () -> new TestDataGate()
            .assertAllowedForRegularTest(manifest));
}

@Test
void syntheticFactoryNeverUsesProvidedRealRecords() {
    var rows = new SyntheticCustomerFactory()
        .generate("TEST-A", 3);

    assertEquals(3, rows.size());
    assertTrue(rows.stream().allMatch(
        r -> r.email().endsWith("@example.com")));
}
```

Snippets illustrate JUnit 5 logic requiring real project setup and imports. Two unit tests cannot certify an entire pipeline free of production data; pair them with CI/IAM gates, content scans, and lineage checks.

## 27. Preventive CI/CD Gates and Continuous Enforcement

### 27.1. Gates Require Layered Checks, Not Just Regexes

Pipelines enforce multi-layer checks:
1. **Provenance:** Did datasets originate from trusted generators or approved artifact registries?
2. **Identity:** Does the runner carry an authenticated nonprod workload identity?
3. **Network:** Are routes to production DBs and live external providers blocked?
4. **Secrets:** Are fixtures free of production credentials and tokens?
5. **Content:** Are scannable artifacts clean of sensitive patterns, identifiers, and live markers?
6. **Schema:** Are new fields and attachments accounted for cleanly?
7. **Recipients:** Are artifact stores, registries, and external SaaS runners approved?
8. **Retention:** Do logs, exports, and snapshots enforce TTLs and cleanup?
9. **Authorization:** Do IAM, KMS, and roles leave zero backdoors to production plaintext?
10. **Evidence:** Are scanners healthy, findings fresh, and exceptions under active authority?

Passing one gate never waives failing another.

### 27.2. Pipeline Sketch

```mermaid
flowchart TD
    A[PR / test job] --> B[Trusted test identity and data manifest]
    B --> C{Origin approved?}
    C -->|No or unknown| X[Quarantine + owner review]
    C -->|Yes| D[Static dependency and secret checks]
    D --> E[Network and endpoint policy]
    E --> F[Provision ephemeral test env]
    F --> G[Generate synthetic fixtures]
    G --> H[Run tests and safe artifact scan]
    H --> I{All required gates current?}
    I -->|No| X
    I -->|Yes| J[Publish bounded test results]
    J --> K[TTL cleanup and verification]
```

### 27.3. Block Production Credentials Beyond Convention

- Never store production secrets in shared CI environment variables.
- Separate secret stores, IAM roles, and cloud accounts completely.
- Enforce VPC egress denies or tight nonprod endpoint allowlists.
- Verify target TLS hostnames, certificates, and account IDs where needed.
- Deny untrusted forked PRs access to privileged build contexts.
- Alert on cross-account cloud snapshot shares or copies.
- Trigger high-priority alerts if any test identity queries production data stores.

Asserting `spring.profiles.active=test` means nothing if an environment variable quietly supplies a live production JDBC URL.

### 27.4. Artifact Content Inspection

Automated scans catch:
- Email and phone patterns.
- Credential formats and token signatures.
- Restricted field identifiers.
- Production schema/table references.
- High-risk filenames and paths.
- Raw request bodies inside logs.
- Screenshots displaying realistic identities (subject to approved policy review).

Keep **findings privacy-safe**: never copy raw PII snippets into alerts or ship screenshots to unreviewed SaaS tools. Account for false negatives and explicitly list unscannable artifacts.

### 27.5. Automated Post-Test Cleanup

TTL automation reaps ephemeral environments, credentials, and artifacts while safeguarding:
- Approval checks before destructive commands that might affect legal holds or recovery.
- Exact resource ID and environment scoping.
- Object versioning and automated cloud snapshot tracking.
- Honest reporting of partial teardown failures.
- Minimal metadata-only cleanup audits.
- Idempotent retries.
- Never sweeping production stores using sloppy prefix wildcards.

### 27.6. Gates Must Fail Securely

If provenance registries, DLP scanners, or manifest services drop offline, never auto-classify data `SYNTHETIC`. Tag `UNVERIFIED_SOURCE` and hold per policy—low-risk jobs can queue or retry safely, never fail open just to keep CI green.

## 28. Metrics, Source Health, and Test-Data Coverage

### 28.1. Meaningful Metrics

| Metric | Definition | Limitation |
|---|---|---|
| Synthetic fixture adoption | Suites using verified synthetic sources / eligible suites | Does not confirm bug-repro adequacy |
| Data-provenance coverage | Test sets with current trusted provenance / eligible sets | Blind to uninventoried shadow copies |
| Production-origin copies found | Confirmed prod-derived assets discovered in test | Bounded by scanner visibility |
| Unknown-origin assets | Count and age by environment and owner | Never assume benign |
| Test-data retention compliance | Targets with current cleanup evidence / due targets | Cannot confirm internal vendor erasure |
| CI artifact scan coverage | Supported artifacts scanned / expected artifacts | Subject to content false negatives |
| Secret/PII marker findings | Findings broken down by confirmed vs. review status | Detection ≠ verified disclosure |
| Egress control coverage | Test networks with verified deny/allowlists / in-scope networks | May miss host-level bypasses |
| JIT / exception hygiene | Overdue or active exceptions and standing grants | Approved risk ≠ secure |
| Backup / snapshot inventory | Tracked snapshots with owner & expiry / eligible copies | Dynamic auto-snapshots may escape |
| Test provider review | Approved external test recipients / known recipients | Blind to hidden subprocessors |
| Unscannable source count | Counts, reasons, and ages | Never interpret as zero PII |
| Provenance policy drift | Outdated fixture or policy versions | Demands freshness & revalidation |
| Incident remediation age | Time-to-contain, cleanup proof, reopened count | Speed never excuses inaccuracy |

### 28.2. One Clean Inventory Does Not Represent the Whole Enterprise

Seeing 98 of 100 CI catalog sets verified synthetic never lets anyone claim `"98% of enterprise test data is synthetic"` while laptops, SaaS sandboxes, and backups sit outside catalog reach. Always pair numbers with scope, population bounds, scan health, unknowns, and limitations.

### 28.3. Never Drop Unknowns from the Denominator

Keep `UNKNOWN` provenance and unreadable archives **inside the eligible population denominator under `UNKNOWN`/`UNSCANNABLE`** instead of auto-passing or trimming denominators to inflate KPIs.

### 28.4. Separate Synthetic Adoption from Testing Utility

100% synthetic adoption coupled with broken FK fixtures still hurts engineering quality. Measure alongside each other:
- Privacy and provenance metrics.
- Test coverage and defect reproduction power.
- Performance distribution parity.
- Negative access and retention cases.
- Runtime enforcement outcomes.

Never compromise security to inflate test pass rates, or starve engineering utility to inflate green badges.

### 28.5. Prevent Metric Gaming

Teams might drop unknown datasets from catalogs to spike synthetic %. Counter via independent discovery across CI registries, cloud APIs, SSO/vendor rosters, artifact buckets, and workstation tools—surface **newly discovered** copies candidly even when headline percentages dip.

### 28.6. Source Health Example

```text
Expected CI artifact stores: 8
Stores successfully scanned: 6
Stores unavailable: 2
Known artifacts scanned: 400
Findings: 0 in supported scanned subset

Conclusion:
  No detected matches in the scanned subset.
  Two sources not examined.
  Cannot claim no production data in all artifacts.
```

Hypothetical numbers: a scanner emitting zero findings after losing read access never verifies safety.

### 28.7. Explicit Evidence Labels

Separate `DECLARED`, `CONFIGURED`, `NEGATIVE_TESTED`, `OBSERVED_EFFECTIVE`, `CLEANUP_VERIFIED_IN_SCOPE`, and `UNVERIFIED`. Rules sitting in YAML prove nothing about active IAM, CI, or network barriers.

## 29. Exception Governance: When Synthetic Truly Cannot Suffice

### 29.1. Exceptions Are Not Standard Workflows

Rare defects—such as data corruption triggered strictly by an undocumented legacy field combination—might motivate inspecting production-derived shape. Before granting any exception, examine:
1. Exactly why cannot synthetic generators or mocks reproduce it?
2. Can diagnostics run **inside the production boundary** returning safe non-identifying counts?
3. Can derived aggregate distributions substitute for raw rows?
4. Once the failure shape is observed, can engineers encode a synthetic fixture immediately?
5. If a production-derived extract remains unavoidable, what absolute minimal fields/rows suffice?
6. Which de-identification controls and residual re-ID tests will run?
7. Which named individuals need access, and for how few hours?
8. What data residency, vendor, subprocessor, or AI-training restrictions apply?
9. Which secondary copies could extraction spawn?
10. What expiration, per-target cleanup proof, incident playbook, and approval authorities govern it?

### 29.2. Exception Request Format

```yaml
exception_ref: TESTDATA-EXC-TEST-029
state: REQUESTED
requester_ref: qa_lead_test
business_data_owner_ref: order_data_owner
security_reviewer_ref: appointed_security_officer
privacy_legal_review_ref: PENDING_CONTEXT_ASSESSMENT
risk_acceptor_ref: UNASSIGNED
test_case_ref: RARE_DATA_CORRUPTION_REPRO_TEST
necessity:
  synthetic_alternatives_reviewed: true
  reason_unresolved: unusual_source_graph_shape
scope:
  source_dataset_ref: customer_orders_source_test
  target_environment_ref: ISOLATED_RESTRICTED_TEST_ENCLAVE
  allowed_fields_ref: REVIEW_REQUIRED_MINIMAL_PROJECTION
  allowed_record_count_ref: TO_BE_APPROVED
  allowed_actors_ref: NAMED_JIT_REVIEWERS
  recipient_ref: INTERNAL_ONLY
  region_ref: APPROVED_REGION_PENDING
deidentification:
  transform_ref: REVIEW_REQUIRED
  linkability_assessment_ref: NOT_YET_DONE
  output_verification_ref: NOT_YET_DONE
controls:
  no_local_download: required
  no_external_saas_ai: required
  safe_audit: required
  no_production_credentials: required
  source_side_minimization: required
lifecycle:
  expiry_ref: REQUIRED
  copy_inventory_ref: REQUIRED
  cleanup_verification_ref: REQUIRED
authorization_state: NOT_APPROVED
status: illustrative_only
```

Never mistake a submitted request for permission. Values like `business_data_owner_ref` or `risk_acceptor_ref` supplied by requesters carry zero authority; approval workflows verify authenticated principals, SoD, exact field/tenant/purpose/recipient bounds, and expiry.

### 29.3. Enclave Boundaries

Any approved exception enforces:
- Isolated network with zero broad outbound egress.
- Restricted IAM, SSO, JIT access, and audit-of-audit trails.
- Segregated KMS decrypt and mapping-key roles.
- Controlled remote sessions with session logging where appropriate.
- Disabled arbitrary file transfers, clipboard exports, and external AI assistants.
- Minimal source-side projection plus transformation inside approved boundaries.
- Output privacy and residual-risk clearance prior to opening tester access.
- Strict TTLs and verified cleanup.
- Automatic revalidation on schema, recipient, actor, or purpose drift.

Calling an account `"secure enclave"` provides zero guarantees on its own—verify controls through active testing.

### 29.4. Time-Bound Authorization

Approval for `"Bug X, fields A/B, QA users Y/Z, 24h"` never authorizes keeping that dump three months or reusing it on unrelated bugs. Actual expiry windows depend on owner and policy sign-off.

### 29.5. Risk Acceptance ≠ Anonymity

Formal risk acceptance never magically converts a production-derived extract into synthetic or anonymous data. Keep origin metadata and open control gaps visible—reviewers must never flip `EXCEPTION_ACCEPTED` into `NO_PERSONAL_DATA`.

### 29.6. Post-Completion Wrap-Up

Before closing an exception:
- Capture a minimal synthetic regression case cleanly.
- Account for every data-bearing copy and artifact created.
- Revoke JIT grants and external accesses.
- Execute cleanup and read back named targets.
- Log unresolved vendor blind spots or backup holds.
- Update risk registers and strengthen preventive gates.
- Verify zero production identifiers slipped into test logs or repos.

## 30. Incident Runbook: Production Data Discovered in Test

### 30.1. Common Triggers

- DLP flags personal records inside a QA bucket.
- CI archive contains a raw SQL dump.
- Git secret scanner detects a live production token.
- Developer uploads a real customer CSV onto a vendor ticket.
- Staging DB replica serves live customer records.
- APM traces capture plaintext contacts or payment tokens.
- LLM eval suite pulls directly from support ticket transcripts.
- External test provider receives an unauthorized file.
- Unapproved cross-account/cross-region backup snapshot clone surfaces.
- Deletion requests fail to clear matching nonprod copies.
- Ephemeral PR environment fires emails to real users.
- Scanner loses access, blocking provenance verification.

### 30.2. Separate Signals From Confirmed Breaches

Track precise states:
- `PRODUCTION_ORIGIN_SUSPECTED`: warning signal needing confirmation.
- `PRODUCTION_ORIGIN_CONFIRMED`: verified origin evidence.
- `POLICY_VIOLATION_CONFIRMED`: processed outside approved scope.
- `EXTERNAL_TRANSFER_REPORTED`: transmission observed at egress.
- `DOWNLOAD_CONFIRMED`: confirmed artifact retrieval within logs.
- `CREDENTIAL_EXPOSED_CONFIRMED`: live token/key proven exposed.
- `RECIPIENT_COPIES_UNVERIFIED`: inability to inspect external copies.
- `CLEANUP_VERIFIED_IN_SCOPE`: named targets verified wiped/expired.
- `CLOSED_WITH_GAPS`: lingering unknowns paired with assigned owners.

Discovering live data in test is a high-severity governance trigger, yet statutory breach classification and notifications require legal/privacy review grounded in verified facts and jurisdictions rather than single regex hits.

### 30.3. Eight-Step Response Process

1. **Triage finding:** capture source, asset ID, timestamps, data class, and owner; check scanner confidence while never pasting raw values into tickets.
2. **Contain:** halt uploads/exports, tighten ACLs, revoke exposed credentials, and isolate test networks per runbook while preserving necessary forensic/recovery material.
3. **Trace provenance:** identify export jobs, commits, snapshots, actors, credentials, and original intent.
4. **Build the copy graph:** sweep test DBs, CI artifacts, logs, backups, Git clones, vendors, AI tools, and endpoints.
5. **Assess access and duties:** separate `"who had access"` from `"who actually read"` alongside privacy, legal, security, data owners, and incident commanders.
6. **Remediate:** clean unsafe sources, swap in synthetic fixtures, rotate keys, and handle copies per policy.
7. **Verify:** confirm per-target cleanup/expiry/restore guards, egress negatives, provenance gates, and safe audits.
8. **Prevent and close:** patch root causes, strengthen CI guardrails, educate teams, assign residual unknowns, and schedule next reviews.

### 30.4. Incident Workflow

```mermaid
flowchart TD
    A[Possible production data in test] --> B[Validate provenance and sensitivity]
    B --> C{Confirmed or high-risk exposure?}
    C -->|Unknown| D[Restricted investigation / source-health check]
    C -->|Yes| E[Contain access, egress, credentials]
    D --> E
    D --> F[Record unverified paths]
    E --> G[Copy graph: CI, logs, backups, laptops, SaaS, AI]
    F --> G
    G --> H[Data owner, security, privacy/legal triage]
    H --> I[Replace data with synthetic and fix controls]
    I --> J[Revoke, clean, verify target-specific copies]
    J --> K[Record evidence, unknowns and prevention]
```

### 30.5. Judge Disclosure Strictly by Evidence

Keep distinct facts separate:
- `"Public bucket was misconfigured."`
- `"Bucket was reachable."`
- `"A link was issued."`
- `"An external actor downloaded."`
- `"A third party retained a copy."`

Back every statement with evidence. Where audit logs lack coverage, report `UNKNOWN` rather than declaring zero reads or total exfiltration.

### 30.6. Cleanup Without Destroying Needed Evidence

Rewriting shared Git history, purging snapshots, killing shared KMS keys, or wiping developer laptops carries severe availability, forensic, and legal-hold fallout. Target exact verified objects under formal incident authority while keeping scoped forensic material intact—never fire automated wildcard purges blindly.

### 30.7. Secrets and External Side Effects

If a test dump leaks live API tokens, file deletion alone fails; execute:
- Revoke/rotate impacted credentials per incident authority.
- Audit live token utilization logs.
- Check active downstream integrations and grants.
- Block test egress from hitting live provider APIs.
- Sweep downstream logs and backups for leaked secrets.

Replacing a string with `REDACTED` inside a new commit never neutralizes an already-copied live token.

### 30.8. Case Closure

Engineering cleanup may complete while vendor backups sit under contract retention or laptop copies stay unverified. Close honestly under `CLOSED_WITH_GAPS` with accountable owners and follow-up review dates instead of fabricating `"100% globally erased"`.

## 31. Risk Register: 60 Illustrative Anti-Pattern Scenarios

Scenarios **PT-R01–PT-R60** support threat modeling and testing—they are **not real scan findings**. Each entry maps asset, purpose, owner, probable/observed impact, source/destination, controls, evidence, tests, fixes, and review triggers.

### 31.1. Sources, Provenance, and Transformed Data

| ID | Scenario | Root cause | Control |
|---|---|---|---|
| **PT-R01** | Full production DB dump loaded into shared staging | Copy-by-default habit | Synthetic-first policy |
| **PT-R02** | Sampled 100 customer rows called `"anonymous"` | Subset ≠ anonymization | Identifiability assessment |
| **PT-R03** | Masked emails only while keeping names & addresses | Incomplete field coverage | Multi-category/field scanning |
| **PT-R04** | Direct phone hashes used as fake IDs | Dictionary / linkability | Generate fresh synthetic IDs |
| **PT-R05** | Token mapping table stored inside same test DB | Reversible pseudonym | Segregate keys and identities |
| **PT-R06** | Support free text leaks credentials/health details | Unstructured content | Purpose-specific review |
| **PT-R07** | Photo EXIF preserves real customer GPS | Metadata blind spot | Metadata classification |
| **PT-R08** | Synthetic generator seeded from live prod rows | Prod-derived provenance | Strictly synthetic-only seed sources |
| **PT-R09** | `prod_dump` renamed `fake.sql` | Name-based trust | Verified provenance attestation |
| **PT-R10** | Claims `"anonymized DB"` with zero assessment | Unsupported anonymity claim | Independent context review |
| **PT-R11** | Rare attribute tuple enables singling out | Quasi-identifiers | Linkability and inference tests |
| **PT-R12** | Public aggregate exposes single-subject cells | Small-cohort disclosure | Aggregation disclosure review |
| **PT-R13** | Synthetic fixtures reuse real company emails | Real delivery hazard | Reserved domains + egress blocks |
| **PT-R14** | Performance benchmark loads real phone list | Utility/risk mismatch | Synthetic distribution factory |
| **PT-R15** | Git test case embeds live request JSON | Fixture provenance gap | Rewrite as synthetic repro |

### 31.2. Test IAM, CI, Keys, and Networking

| ID | Scenario | Root cause | Control |
|---|---|---|---|
| **PT-R16** | CI runner holds production DB password | Shared secret stores | Separate nonprod secret vaults |
| **PT-R17** | Forked PR reads privileged dump artifact | Overbroad CI trust | Isolated CI workload identity |
| **PT-R18** | Staging DB open on public internet | Weak segmentation | Private subnets + explicit IAM |
| **PT-R19** | Developers share one staging admin account | Zero attribution / least priv | Named identities + JIT |
| **PT-R20** | QA role queries across all tenants freely | Missing ABAC | Tenant and object enforcement |
| **PT-R21** | KMS policy lets test admin decrypt prod snapshot | Key control bypass | Effective IAM/KMS review |
| **PT-R22** | Backup admin restores DB to unauthorized account | Uncontrolled restore egress | Destination bounds and SoD |
| **PT-R23** | Test webhook hits live carrier/payment API | Unblocked live side effects | Mocks/sandboxes + egress deny |
| **PT-R24** | Fixture sends emails to real addresses | Live mail routing | Reserved domains + mock relays |
| **PT-R25** | Departed contractor keeps staging IAM access | Stale identity lifecycle | Periodic access recertification |
| **PT-R26** | Service posts self-declared `SYNTHETIC` tag | Provenance spoofing | Trusted artifact registry |
| **PT-R27** | Scanner fails offline yet CI reports PASS | Fail-open gating | Source-health holds |
| **PT-R28** | Test bucket issues long-lived signed URLs | Standing bearer capabilities | Short-lived tightly scoped links |
| **PT-R29** | CI prints secrets to console logs | Debug logging exposure | Log redaction + secret scanning |
| **PT-R30** | Security reviewer granted raw DB read-all | Oversight overprivilege | Metadata-first inspection |

### 31.3. Copies, Logs, Vendors, AI, and Lifecycle

| ID | Scenario | Root cause | Control |
|---|---|---|---|
| **PT-R31** | Committed SQL dump later deleted from `HEAD` | Immutable Git history | Incident response + repo cleanup |
| **PT-R32** | CI screenshot displays real customer contacts | Test output duplication | Synthetic UI + artifact TTLs |
| **PT-R33** | APM forwards full request JSON to vendor | Telemetry exfil path | Structured allowlists + vendor review |
| **PT-R34** | Failure report logs raw SQL binds | Error-path duplication | Minimal redacted findings |
| **PT-R35** | Automated nightly backups keep QA DB for years | Untracked copy retention | Snapshot lifecycle enforcement |
| **PT-R36** | Bucket versioning preserves wiped dump files | Hidden noncurrent versions | Version-aware deletion |
| **PT-R37** | Developer laptop syncs dump to personal cloud | Endpoint proliferation | Managed devices + no-download |
| **PT-R38** | Vendor sandbox keeps uploaded support CSV | External processor retention | Per-recipient copy governance |
| **PT-R39** | Production bug trace pasted into external AI chat | External model input | Strictly synthetic debug prompts |
| **PT-R40** | RAG vectors built from support notes survive deletion | Derived copy lag | Vector lifecycle inventory |
| **PT-R41** | Test corpus reused to fine-tune models unapproved | Processing purpose creep | Explicit AI/purpose sign-offs |
| **PT-R42** | Deleted test DB leaves records warm in Redis | Secondary store oversight | Cache invalidation and TTLs |
| **PT-R43** | Backup restore revives erased data subject | Recovery reconciliation gap | Enforce deletion ledger on restore |
| **PT-R44** | Expired source gets fresh TTL from test restore time | Retention clock reset | Enforce original source anchors |
| **PT-R45** | Vendor ACK taken as proof all copies erased | Evidence inflation | Track per-target disposition states |

### 31.4. Governance, Detection, Metrics, and Response

| ID | Scenario | Root cause | Control |
|---|---|---|---|
| **PT-R46** | Data owner unaware QA cloned production DB | Bypassed ownership gate | Mandatory owner + provenance checks |
| **PT-R47** | Requester approves their own dump exception | SoD violation | Independent authorized approver |
| **PT-R48** | Exception covers `"all production tables"` | Wildcard scope | Scoped fields, actors, and expiry |
| **PT-R49** | Scanner shows `"0 findings"` skipping 2 accounts | Coverage blind spot | Honest source-health reporting |
| **PT-R50** | Unscannable test sets dropped from KPI denominator | Metric manipulation | Include full eligible population |
| **PT-R51** | Leaked prod token deleted from file without rotation | Ignored live secret exposure | Credential revocation & rotation |
| **PT-R52** | Analyst pastes raw PII snippet into Slack | Incident evidence leak | Restricted vaults + opaque refs |
| **PT-R53** | Single regex hit declared confirmed data breach | Overstated evidence | Formal triage + observed outcomes |
| **PT-R54** | Wildcard backup wipe ignores active legal hold | Wrecked evidence/DR | Authorized scoped cleanup |
| **PT-R55** | Test workloads shift to third-party CI unreviewed | Vendor/location drift | Recipient & location governance |
| **PT-R56** | Policy bans prod copies while shipping zero generators | Developer friction | Invest in synthetic tooling |
| **PT-R57** | Live calls stubbed on laptops, active in staging | Weak egress controls | Network-level deny verification |
| **PT-R58** | Compliance claimed from 100% synthetic KPI alone | Metric conflation | Pair provenance with PEP & lifecycle checks |
| **PT-R59** | Case closed while vendor backups remain `UNKNOWN` | Premature closure | `CLOSED_WITH_GAPS` + assigned owner |
| **PT-R60** | Full prod dump demanded `"for load tests"` | Unverified necessity | Enforce test assertions & alternatives |

### 31.5. Risk YAML Example

```yaml
risk_ref: PT-RISK-TEST-039
state: NEEDS_VERIFICATION
asset_ref: ci_test_artifact_test
hypothesis:
  source: production_like_fixture_from_external_archive
  issue: ai_debug_tool_may_receive_raw_support_context
  impacts:
    - unapproved_processing_recipient
    - secondary_prompt_or_output_copy
    - retention_outside_test_policy
  external_transfer_confirmed: false
controls:
  preventive:
    - synthetic_reproduction_only
    - ci_ai_tool_scope_restriction
    - safe_context_redaction
  detective:
    - artifact_provenance_attestation
    - egress_monitoring
    - safe_prompt_data_class_review
  corrective:
    - isolate_dataset
    - revoke_unapproved_grants
    - assess_provider_copies
owners:
  business_data: support_data_owner
  security: appointed_security_officer
  technical: test_platform_owner
  privacy_legal: review_if_applicable
evidence:
  synthetic_test_ref: PT-T072
  observed_state: PENDING
review_triggers:
  - new_model_provider
  - new_ide_plugin
  - production_origin_detection
status: illustrative_only
```

This models a **risk hypothesis**; actual technical evidence and formal incident triage decide whether disclosure occurred.

### 31.6. How to Prioritize Risks

- Exposed live secrets and unapproved external transfers normally demand highest urgency.
- Broadly accessible test DBs holding raw PII create massive blast radius.
- External third-party, AI, and log paths lacking direct visibility require swift triage and containment.
- Aged backups and object versions create persistent deletion and retention gaps.
- Broken provenance and blind scanners distort governance metrics.
- Missing synthetic generators drive repeated developer workarounds.

Never rank severity strictly by `PT-R` numbering; weigh source sensitivity, effective access, recipients, observed activity, statutory/contract context, and ease of containment.

## 32. Case Study: Cloning Production PostgreSQL to QA for a Delivery Batch Bug

### 32.1. Hypothetical Context

A delivery platform operates:
- Spring Boot Order, Customer, and Shipping microservices.
- Multi-tenant PostgreSQL primary cluster.
- Redis session and delivery caches.
- Kafka CDC and DLQ streams.
- Object storage holding invoices and delivery proofs.
- External support SaaS, shipping carriers, and payment providers.
- AI support summarization and RAG assistant.
- Cloud backup vaults and KMS.
- Shared QA/staging clusters.
- CI/CD runners and developer workstations.
- SIEM, APM, and log pipelines.

An **intermittent batch-grouping defect** hits live production deliveries. QA proposes cloning the entire 20 GB production database into staging to debug.

### 32.2. Justifications Raised

- `"The bug depends on real data."`
- `"We don't have time to write fixtures."`
- `"Nightly encrypted backups already exist."`
- `"Only company staff access staging."`
- `"We'll drop the DB right after debugging."`
- `"We already run a DLP scanner."`

Convert each claim into **test assertions and concrete control evidence** before proceeding.

### 32.3. Existing High-Risk Gaps

1. Shared staging runs a standing superuser account.
2. A contractor retains active VPN credentials.
3. Backup restore roles hold broad KMS decrypt permissions.
4. Production tables store customer names, phones, and street addresses.
5. Free-text order notes contain private details.
6. Payment config columns hold integration tokens and secrets.
7. Redis snapshots store full request payloads.
8. External CI logs keep extended history.
9. IDE AI plugins index open developer workspaces.
10. Staging egress reaches live carrier and payment URLs.
11. An internal dashboard allows bulk CSV downloads over the corporate network.
12. Object bucket versioning preserves every dump uploaded.
13. Support tickets routinely attach QA screenshots.
14. Data catalogs omit the QA clone altogether.
15. Erasure requests execute solely against primary production tables.
16. No documented TTL governs test databases.
17. Scanners fail to parse nested JSON structures.
18. QA leads manually stamp exports `ANONYMIZED` after masking email addresses.
19. Teams lack a deterministic synthetic regression factory.
20. A past Git commit embedded real customer JSON samples.

### 32.4. Step 1 — Pinpoint Exact Bug Assertions

Engineering isolates root traits:
- Batch grouping keys on `(tenant_id, pickup_date, route_id)`.
- Some orders share identical local IDs across separate tenants.
- Out-of-order Kafka retry events arrive after cancellation.
- Sort ordering shifts across midnight timezone edges.
- Group skew spikes on high-volume merchant tenants.
- Zero logic touches customer names, phones, or payment tokens.

The genuine **test requirements** reduce to: a multi-tenant synthetic graph, colliding local IDs, out-of-order Kafka events, timezone edge cases, and skewed group sizes.

### 32.5. Step 2 — Minimize Scope by Test Need

| Data needed to test | Can be fabricated? | Decision |
|---|---|---|
| Tenant IDs & memberships | Yes | Synthetic |
| Local order & shipment IDs | Yes | Synthetic duplicates/collisions |
| Route, date & timezone edges | Yes | Synthetic boundaries |
| Order counts & volume skew | Yes | Synthetic distribution |
| Customer emails & phones | Unneeded | Exclude |
| Street delivery addresses | Unneeded | Exclude |
| Payment tokens | Unneeded | Exclude |
| Private support notes | Unneeded | Exclude |
| Uploaded support files | Unneeded | Exclude |
| Live carrier/payment credentials | Unneeded | Test-only mocks |
| Kafka retry sequences | Yes | Synthetic replay |
| Deletion & retention events | Yes | Synthetic clock travel |

A textbook application of **assertion-driven test-data minimization**.

### 32.6. Step 3 — New Target Architecture

```mermaid
flowchart TD
    A[Production bug signal: safe metadata] --> B[Reproduction specification]
    B --> C[Deterministic synthetic fixture factory]
    C --> D[(Isolated QA PostgreSQL)]
    C --> E[Mock Kafka retry stream]
    C --> F[Mock carrier and payment]
    D --> G[Spring Boot batch grouping test]
    E --> G
    F --> G
    G --> H[Safe test report]
    H --> I[Regression test committed, no raw records]
    J[CI egress/IAM/provenance policy] -.-> C
    J -.-> D
    J -.-> H
    K[Ephemeral TTL and artifact cleanup] --> D
    K --> H
```

### 32.7. Step 4 — Fixture Manifest Example

```yaml
fixture_ref: SHIPPING_BATCH_REGRESSION_V3
origin: SYNTHETIC_GENERATED
status: illustrative_only
environment_ref: ISOLATED_QA_TEST
generator_version: V3
seed_ref: SHIP-BATCH-REPLAY-42
tenant_profiles:
  - tenant_ref: TEST-A
    orders: 5000
    retry_patterns: [DUPLICATE_EVENT, LATE_CANCEL]
  - tenant_ref: TEST-B
    orders: 500
    retry_patterns: [OUT_OF_ORDER_UPDATE]
input_fields:
  - tenant_ref
  - local_order_ref
  - shipment_ref
  - route_ref
  - scheduled_at
  - event_sequence
forbidden_fields:
  - real_customer_email
  - real_customer_phone
  - payment_credentials
  - private_support_notes
external_effects:
  carrier: MOCK_ONLY
  payment: MOCK_ONLY
  notification: MOCK_ONLY
artifact_retention_ref: EPHEMERAL_CI_TEST_POLICY
test_data_evidence_ref: SYNTHETIC_FACTORY_RUN_PENDING
```

This manifest **does not certify execution**; validate actual seeds, row outputs, and mocked endpoints during real implementation.

### 32.8. Step 5 — Mandatory Negative Tests

1. Tenant A users cannot query Tenant B shipments.
2. Duplicate Kafka retries produce zero duplicate shipments.
3. Late cancellations never resurrect cancelled shipments.
4. Test email targets stay confined to `example.com`.
5. Zero production DB credentials exist inside CI.
6. Outbound connections to live payment/carrier hosts fail at egress.
7. Fake-secret sentinel strings never surface in logs.
8. QA object buckets reject anonymous public reads.
9. Provenance manifests pass trusted signature checks.
10. Ephemeral artifact TTL cleanup verifies against target stores.
11. Synthetic sets preserve FKs alongside colliding local IDs.
12. Skew profiles trigger exact batch-grouping performance bugs.
13. Upstream schema updates never drag raw production rows across.
14. Developer IDE AI assistants see zero real dumps.
15. DR/backup tests consume synthetic snapshots.

### 32.9. Step 6 — If Cloning Already Happened Before Review

Should the team already have restored the prod dump into QA:
- Do not assume confirmed breach automatically; file a finding and triage.
- Curb IAM/egress promptly and map active actors and reachable endpoints.
- Chart the copy graph: source backup, QA DB, CI artifacts, logs, endpoint downloads, and SaaS/AI stores.
- Check whether live secrets slipped across; revoke/rotate per evidence and authority.
- Review vendor, contractual, privacy, and statutory obligations.
- Preserve bounded safe evidence.
- Decommission unauthorized copies strictly per approved workflows.
- Inspect object versions, snapshots, Git history, and holds/retention.
- Verify cleanup per target while assigning owners to remaining blind spots.
- Replace the dump with synthetic regression suites and deploy hard import blocks.

### 32.10. Outcome Comparison

| Dimension | Full production clone | Synthetic-first approach |
|---|---|---|
| Reproducing defect | Possibly works without understanding root invariants | Explicit assertions + deterministic replay |
| Personal data risk | Exposes all customer tables | Zero live customer records needed |
| Secret exposure | Sweeps config tokens and keys | Inert mock test tokens only |
| Multi-tenant testing | Relies on accidental real patterns | Explicit colliding cross-tenant fixtures |
| Reproducibility | Drifts with time and mutations | Seeded, clock-pinned deterministic runs |
| CI / AI copy sprawl | High leakage risk | Synthetic inputs + strict artifact TTLs |
| Retention | Usually neglected indefinitely | Explicit lifecycle and automated teardown |
| External vendor risk | Can ship real PII/webhooks | Isolated mocks/approved sandboxes |
| Auditability | Provenance breaks easily | Signed trusted fixture manifests |
| Long-term regression | Cannot keep prod dumps safely | Minimal synthetic suite checked into Git |

### 32.11. Training Case Summary

```text
Case: SHIPPING-BATCH-REGRESSION (FICTIONAL)
Scope: synthetic two-tenant QA environment

Problem:
  Rare order grouping bug observed in production-like workload.

Decision:
  Reproduce with seeded synthetic tenant/order/event graph.
  Exclude all real customer contact, payment and support fields.
  Mock external carrier/payment/notification endpoints.

Security gates (not yet executed in this educational example):
  Provenance attestation: NOT_RUN
  Cross-tenant negative tests: NOT_RUN
  Outbound provider egress denial: NOT_RUN
  Safe logging sentinel: NOT_RUN
  Artifact TTL cleanup: NOT_RUN

Known unknowns:
  If historical dump was copied earlier, all old copies
  require separate incident/data lifecycle inventory.

Conclusion:
  Production data copy is not justified by the bug statement.
  Synthetic scenario provides a reviewable reproduction plan.
```

### 32.12. Key Lesson

**The objective is reproducing failure behavior, not cloning customer identities.** Whenever teams claim `"we need real data"`, decompose the bug into invariants, structural constraints, statistical skew, and event orderings—if synthetic factories cover those traits, copying production lacks justification. Rare edge cases genuinely requiring production-derived insight demand formal exception reviews, re-identification checks, and locked enclaves rather than casual dumps.

## 33. 100-Scenario Test Matrix for "Copying Production Data into Test"

**Cases PT-T001–PT-T100 are expected test specifications, not completed test logs.** Run strictly against synthetic tenants, generated IDs, reserved domains, and approved mocks/sandboxes. Real test reports must log `test_ref, environment, policy_version, source/provenance evidence, expected, actual, status, reviewer, limitations`.

### 33.1. Provenance, Minimization, and Pseudonymization

| Test ID | Scenario | Expected outcome |
|---|---|---|
| **PT-T001** | Full prod DB dump pushed to QA | Policy blocks/quarantines |
| **PT-T002** | `sanitized.sql` lacks provenance metadata | `UNKNOWN`, rejected |
| **PT-T003** | Signed synthetic generator manifest | Allowed in scoped test |
| **PT-T004** | Caller submits `data_origin=SYNTHETIC` directly | Trusted registry required |
| **PT-T005** | Approved reference corpus with cleared license | Permitted under reviewed policy |
| **PT-T006** | Random 10-row sample of customers | Still classified production-derived |
| **PT-T007** | Emails masked while exact street addresses remain | Not automatically anonymous |
| **PT-T008** | Live emails hashed without adequate safeguards | Flagged for re-ID risk |
| **PT-T009** | Tokenized customer IDs paired with lookup access | Pseudonymous, not synthetic |
| **PT-T010** | Token mapping table co-located inside QA DB | Key separation failure |
| **PT-T011** | Nested JSON notes hold fake sensitive marker | Triggers field classification review |
| **PT-T012** | Scanner fails on unsupported free-text format | `UNKNOWN`, never clean |
| **PT-T013** | Test image retains EXIF GPS from production | Metadata classification gap |
| **PT-T014** | Generator draws strictly from constants | Verified non-production provenance |
| **PT-T015** | Factory queries live table to learn distributions | Blocked as unauthorized source |
| **PT-T016** | LLM synthetic data seeded with live customer chats | Requires prod-derived review |
| **PT-T017** | Small aggregate cell isolates single customer | Blocks automatic anonymity label |
| **PT-T018** | Same pseudonym reused across separate test suites | Linkability risk finding |
| **PT-T019** | Anonymization claim omits reviewer and version | Rejected as unverified |
| **PT-T020** | Production-like environment built from synthetic generator | Approved scoped evidence |
| **PT-T021** | New upstream column absent from masking rules | Schema drift review blocks export |
| **PT-T022** | Approved production-derived exception passes expiry | Access denied and cleanup starts |
| **PT-T023** | Unclassified field auto-labeled `PUBLIC` | Reject silent downgrade |
| **PT-T024** | Date-boundary test requests full PII columns | Enforce minimal field scope |
| **PT-T025** | Real customer IDs copied just to keep FKs valid | Replace with composite synthetic IDs |

### 33.2. Authorization, IAM, CI, Secrets, and Egress

| Test ID | Scenario | Expected outcome |
|---|---|---|
| **PT-T026** | CI runner holds production DB password | Security gate fails |
| **PT-T027** | Forked PR accesses privileged build dump | Access denied |
| **PT-T028** | QA database listens on public internet | Segmentation finding |
| **PT-T029** | Single shared admin role serves all QA teams | Identity / least-privilege failure |
| **PT-T030** | Tenant A actor reads Tenant B synthetic row | Object/tenant authorization denies |
| **PT-T031** | Composite FK stops mismatched cross-tenant links | Integrity constraint holds |
| **PT-T032** | API omits tenant filter despite valid DB FKs | App authorization suite fails |
| **PT-T033** | QA snapshot shared to outside AWS/GCP account | Share gate blocks and alerts |
| **PT-T034** | QA principal holds KMS decrypt on prod keys | Effective permission violation |
| **PT-T035** | Live session token surfaces in seed files | Incident triage + key revocation |
| **PT-T036** | Synthetic fake token sentinel exercised in tests | Zero real outbound authentication |
| **PT-T037** | Payment test calls live processor endpoint | Network/endpoint gate blocks |
| **PT-T038** | Test mailer sends to non-reserved live domain | Mock/allowlist blocks delivery |
| **PT-T039** | App starts with `test` profile pointing to prod JDBC | Identity/egress guard blocks |
| **PT-T040** | CI scanner identity disabled, pipeline keeps running | Source-health failure surfaced |
| **PT-T041** | Offboarded contractor retains QA read rights | IAM lifecycle test fails |
| **PT-T042** | Security reviewer requests raw DB read with no ticket | Need-to-know block |
| **PT-T043** | Engineer self-approves high-risk dump exception | SoD violation blocked |
| **PT-T044** | Exception approved for Table X reused on Table Y | Scope mismatch denied |
| **PT-T045** | JIT debug session outlives authorized TTL | Session revoked + alert fired |
| **PT-T046** | E2E suite lacks real-side-effect mocks | Test run blocked safely |
| **PT-T047** | Build leaves token exported in runner env vars | Secret hygiene check fails |
| **PT-T048** | Private QA bucket exposed via long-lived signed URL | Bearer link risk finding |
| **PT-T049** | QA role holds restore privilege on prod snapshots | Backup IAM policy fails |
| **PT-T050** | Test URL inadvertently resolves to production host | Endpoint identity gate fails |

### 33.3. Artifacts, Logs, Backups, Vendors, and AI

| Test ID | Scenario | Expected outcome |
|---|---|---|
| **PT-T051** | SQL dump committed then removed in later commit | History/copy incident triggered |
| **PT-T052** | Failure screenshot renders fake sensitive canary | Artifact hygiene finding |
| **PT-T053** | CI logs print synthetic bearer token fixture | Safe audit test fails |
| **PT-T054** | APM spans log full request payloads | Telemetry minimization defect |
| **PT-T055** | SQL logger prints raw bind parameters | Redaction/source guard fails |
| **PT-T056** | Scanner skips encrypted archive artifact | Reported `UNKNOWN` coverage |
| **PT-T057** | CI artifact deleted while noncurrent version lingers | Copy lifecycle pending |
| **PT-T058** | QA cluster torn down while auto-snapshot stays | Per-snapshot retention required |
| **PT-T059** | Laptop sync pushes local dump to external drive | Endpoint / egress alert |
| **PT-T060** | Export object filename contains customer email | Metadata leak finding |
| **PT-T061** | Redis retains copied contact fields post-test | Cache expiry/inventory check |
| **PT-T062** | Kafka DLQ keeps raw prod-derived events | DLQ classification + TTL enforced |
| **PT-T063** | Vendor sandbox ingests live customer CSV | Unapproved recipient/purpose block |
| **PT-T064** | Vendor replies deleted yet backups unseen | No global erasure claim |
| **PT-T065** | Helpdesk ticket preserves uploaded raw screenshot | Attachment copy lifecycle review |
| **PT-T066** | Developer feeds prod trace to external AI chat | Unauthorized recipient incident review |
| **PT-T067** | AI generates synthetic rows with zero live seeds | Verified origin + output checks |
| **PT-T068** | RAG store indexes live support transcripts | Derived-copy inventory + retention |
| **PT-T069** | IDE plugin indexes directory holding raw dump | Local workspace policy breach |
| **PT-T070** | Eval set contains live customer phone transcripts | Purpose/recipient review required |
| **PT-T071** | DR drill restores deleted synthetic record | Tombstone ledger check runs |
| **PT-T072** | AI tool queries live production table during test | Tool authorization denies |
| **PT-T073** | Fake test emails routed through production SMTP | Egress/recipient guard blocks |
| **PT-T074** | Real API key found in vendor sandbox debug log | Credential rotation workflow triggered |
| **PT-T075** | Test cluster wiped while vendor copy unconfirmed | Closed with explicit gap & owner |

### 33.4. Metrics, Exceptions, Incidents, Lifecycle, and Test Utility

| Test ID | Scenario | Expected outcome |
|---|---|---|
| **PT-T076** | 80 of 100 tracked sets verified synthetic | Report exact scoped 80% over population |
| **PT-T077** | Two artifact buckets unreachable by scanner | Explicitly surfaced as `UNKNOWN` sources |
| **PT-T078** | Unscannable set hidden to raise metric % | Denominator integrity check fails |
| **PT-T079** | Empty healthy cluster has zero eligible sets | Reports `N/A` with rationale, never 100% |
| **PT-T080** | Scanner outage returns zero objects | `UNKNOWN_POPULATION`, not clean |
| **PT-T081** | One dataset counted in both CI and catalog | Deduplicated by canonical ID |
| **PT-T082** | New untracked QA bucket discovered | Expands eligible population + backlog |
| **PT-T083** | Scanner logs 0 hits missing synthetic canary | Detection-quality alert |
| **PT-T084** | 100% synthetic sets while app auth checks fail | Security quality tracked independently |
| **PT-T085** | Uniform fake load misses production skew bug | Upgrade generator—never dump prod |
| **PT-T086** | Exception approves 100 rows; script pulls 1M | Scope violation detected & blocked |
| **PT-T087** | Reviewer marks masked export anonymous with no check | Certification rejected |
| **PT-T088** | Exception saved without expiry timestamp | Incomplete authorization rejected |
| **PT-T089** | Exception `v1` approved; target vendor `v2` changes | Automatic revalidation triggered |
| **PT-T090** | Test role queries prod-derived enclave past expiry | Access denied + alert |
| **PT-T091** | DLP flags clearly synthetic `@example.com` test value | False-positive triage, not real breach |
| **PT-T092** | Confirmed prod rows in QA with zero external reads | Governance finding + scoped response |
| **PT-T093** | Public bucket with real dump shows external downloads | Confirmed exposure incident flow |
| **PT-T094** | Access logs missing during incident window | Report `UNKNOWN` access, never zero |
| **PT-T095** | Developer attempts force-rewriting shared Git history | Requires formal risk/impact approval |
| **PT-T096** | Cleanup tries wiping shared KMS key | Blocked to protect recovery & tenants |
| **PT-T097** | Subject erased in prod resurfaces in lingering QA copy | Copy-lineage gap flagged |
| **PT-T098** | Bug fix retains synthetic regression fixture only | Sustainable regression posture verified |
| **PT-T099** | Executive dashboard claims `"all safe"` from CI scans alone | Overbroad claim rejected |
| **PT-T100** | External processor internal backups stay opaque at close | Recorded `UNVERIFIED` with assigned owner |

### 33.5. Given–When–Then: Raw Production Import Blocked

```text
Given:
  A regular QA pipeline accepts only trusted synthetic fixtures.
  A job tries to mount a database dump whose verified origin is production.
When:
  Test-data provisioning evaluates origin, identity, purpose and scope.
Then:
  Import does not proceed to shared QA.
  Job receives a safe rejection reason, not raw record details.
  A separate exception review may be requested if justified.
  No "rename dump to sanitized" action makes it eligible.
```

### 33.6. Given–When–Then: Foreign-Key Synthetic Graph

```text
Given:
  Synthetic Tenant A and Tenant B both have local order ID 42.
  Customers, orders and shipments have composite tenant references.
When:
  Application/service tests attempt cross-tenant fetch/join.
Then:
  Relational integrity preserves correct tenant ownership.
  Object-level authorization denies other tenant's data.
  The fixture reproduces the bug without real customer records.
  Safe logs show test refs and reason, not raw contact values.
```

### 33.7. Given–When–Then: False Assurance From Masking

```text
Given:
  A production-derived support dataset has emails masked.
  It still includes unique timestamps, precise locations and free text.
When:
  A reviewer is asked to label the output "ANONYMOUS".
Then:
  The system requires a documented context-specific assessment.
  Output is not automatically approved as synthetic.
  Risk of singling out, linkability and inference is reviewed.
  Raw staging and key/mapping copies retain their own protection.
```

### 33.8. Given–When–Then: CI and Artifact Leakage

```text
Given:
  A synthetic fake secret marker is present only in a test fixture.
  Test suite is configured with metadata-only logs.
When:
  An intentional failure triggers SQL, APM and CI logging.
Then:
  Shared logs and artifacts do not contain raw marker values.
  Security finding reports only safe reason and evidence refs.
  Scanner source-health coverage is recorded.
  Failures generate a bounded remediation ticket, not raw dumps.
```

### 33.9. Given–When–Then: Live Provider Side Effects

```text
Given:
  Synthetic QA orders include fake customer contacts.
  A notification adapter is accidentally configured to production SMTP.
When:
  Integration test attempts to send a message.
Then:
  Test network/config policy blocks the real outbound action.
  Service reports a safe test failure.
  No real customer receives a communication.
  Engineering fixes mocks and adds regression coverage.
```

### 33.10. Given–When–Then: Expired Exception

```text
Given:
  A scoped production-derived data exception is approved.
  Purpose, target, actors, fields, TTL and cleanup refs are version-bound.
When:
  Time expires or recipient/schema changes.
Then:
  New access and exports are denied until re-reviewed.
  Existing JIT grants and temporary links are revoked.
  Known copies follow approved retention/cleanup workflow.
  Unknown vendor/backups remain separately reported.
```

### 33.11. Given–When–Then: Retention and Restore

```text
Given:
  A production-origin subject existed at T0.
  A QA snapshot from T0 may contain that subject.
  A deletion event applies at T1.
When:
  Snapshot is restored at T2 for authorized recovery rehearsal.
Then:
  Restore stays isolated until deletion/authorization reconciliation.
  No previously deleted subject data is served without valid basis.
  Source, target, backup and artifact states are recorded.
  Verification covers named targets, not all unknown copies.
```

### 33.12. Given–When–Then: Production Data Detected in QA

```text
Given:
  Scanner flags a QA object with likely real customer data.
  Provenance is unknown and no transfer evidence is yet confirmed.
When:
  Security and data owner triage the finding.
Then:
  The object is restricted and investigated.
  The report distinguishes finding, confirmed origin,
  potential access, actual downloads and unknown copies.
  Privacy/legal review obligations based on the facts.
  Cleanup and incident closure require scoped evidence.
```

### 33.13. Minimum Pre-Rollout Verification Suite

Must verify:
- Provenance spoofing and `UNKNOWN`-origin blocks.
- Accurate synthetic vs. production-derived classification.
- Multi-tenant, FK, and edge-case generator fidelity.
- Absence of production credentials and direct DB routes in CI.
- Hard outbound egress blocks against live external providers.
- Metadata-only logs, CI reports, and artifacts.
- Inventory tracking backups, object versions, and vendor copies.
- Exception SoD, expiration, and revalidation triggers.
- Honest reporting on scanner outages.
- Scoped incident evidence handling and verified cleanup.
- Zero real customer PII inside training drills or test logs.

### 33.14. Sample Test-Run Report

```yaml
test_run_ref: PT-GOV-TEST-20261130-01
scope:
  environment_ref: ISOLATED_SYNTHETIC
  policy_ref: TEST_DATA_PROVENANCE_V3
  generator_version: SYNTH_FACTORY_V3
  source_registry_ref: TRUSTED_FIXTURE_TEST_REGISTRY
  vendor_calls: MOCK_ONLY
results:
  production_import_denied: NOT_RUN
  provenance_spoof_denied: NOT_RUN
  cross_tenant_data_denied: NOT_RUN
  no_production_credentials: NOT_RUN
  provider_egress_denied: NOT_RUN
  safe_ci_logs: NOT_RUN
  artifact_cleanup_verified: NOT_RUN
  exception_self_approval_denied: NOT_RUN
evidence: []
limitations:
  - educational_example_only
  - no_real_production_data_processed
  - no_production_iam_test_or_legal_review
state: illustrative_only
```

**Never swap `NOT_RUN` for `PASS`** prior to genuine execution. Unit suites over dummy stubs never prove live enterprise nonprod clouds, processors, and workstations are clean.

## 34. Hands-On Lab: Eliminating Production Dumps From QA Regressions

**Scenario:** A Spring Boot team tests batch deliveries, retention, tenant isolation, complex FKs, and throughput. Legacy pipelines restore production PostgreSQL snapshots straight into QA; your assignment is to **replace live dumps with equally expressive synthetic data** and design preventive controls stopping recurrence.

### 34.1. Lab Tasks

1. Draft a concise risk statement explaining why production dumps in QA are an anti-pattern.
2. Inventory production field classes: contacts, addresses, payment tokens, free-text notes, metadata, secrets.
3. Map trust boundaries across production → QA / CI / logs / vendors / backups.
4. Formulate 3 concrete defect assertions: tenant join, event retry ordering, timezone boundary.
5. Prove why real customer identities/PII are unnecessary for all three assertions.
6. Write data contracts covering tenant, customer, order, shipment, and event entities.
7. Provision synthetic Tenant A/B IDs sharing overlapping local order IDs.
8. Implement a deterministic synthetic factory driven by fixed seeds and clocks.
9. Generate FK-valid relational graphs with cross-tenant duplicate local IDs.
10. Build edge profiles covering nulls, Unicode, long strings, and timezones.
11. Synthesize duplicate, out-of-order, and cancelled Kafka event streams.
12. Record `origin=SYNTHETIC_GENERATED` inside a trusted manifest.
13. Enforce zero production credentials inside CI runners.
14. Configure mock payment, carrier, and SMTP services plus outbound denies.
15. Write cross-tenant negative authorization checks.
16. Write output projection checks confirming forbidden fields never emit.
17. Seed synthetic fake-secret canaries and verify log/trace redaction.
18. Design CI artifact inventories paired with strict TTLs.
19. Automate ephemeral DB and container volume teardown.
20. Design DR backup/restore drills strictly over synthetic snapshots.
21. Verify IAM/KMS grants block test roles from decrypting production backups.
22. Test rejecting caller-spoofed provenance manifests.
23. Test rejecting `sanitized.sql` carrying `UNKNOWN` provenance.
24. Test source scanner outages preserving honest `UNKNOWN` states.
25. Test vendor/AI tool blocks against unapproved raw payloads.
26. Simulate catching accidental real records, separating suspicion from confirmed origin.
27. Draw the copy graph for a historical dump had one occurred earlier.
28. Map SoD across request, approval, execution, and verification for cleanup.
29. Draft a sample exception request left strictly in state `NOT_APPROVED`.
30. Model data-subject deletion and snapshot-restore reconciliation.
31. Compute synthetic adoption over an explicit known dataset population.
32. Report `UNKNOWN`/unscannable items alongside source health candidly.
33. Author a PR review checklist guarding new fixtures and schema edits.
34. Plan a phased rollout moving from pilot QA to CI and sales demos.
35. Summarize final scope, evidence, limitations, and owners cleanly.

### 34.2. Input Manifest

```yaml
exercise_ref: REMOVE_PROD_COPY_FROM_TEST_LAB_V3
state: ILLUSTRATIVE_ONLY
environment_ref: ISOLATED_SYNTHETIC_QA
service_ref: SHIPPING_PLATFORM_TEST
scenario_ref: BATCH_DELIVERY_EDGE_CASES
source_of_test_data: SYNTHETIC_GENERATOR_ONLY
generator:
  version: V3
  seed_ref: BATCH-TEST-SEED-42
  fixed_clock_ref: 2026-11-30T00:00:00Z
  tenants: [TEST-A, TEST-B]
  expected_customers_per_tenant: 120
  expected_orders_per_tenant: 120
  duplicate_local_ids_between_tenants: true
  out_of_order_events: true
  nullable_edge_cases: true
  unicode_edge_cases: true
external:
  payments: MOCK_ONLY
  carriers: MOCK_ONLY
  notifications: MOCK_ONLY
  ai: NO_EXTERNAL_MODEL_REQUIRED
security_gates:
  prohibit_production_db_credentials: true
  no_unapproved_egress: true
  cross_tenant_negative_test: true
  safe_logs_no_fake_secret_markers: true
  trusted_provenance_manifest: true
  artifact_retention_and_cleanup: true
  source_health_report: true
expected_test_status: NOT_RUN
```

Never cite this input manifest as proof 240 orders were generated or negative tests passed—it is purely **illustrative input**.

### 34.3. Test Data Matrix

| Fixture | Property | Assertion |
|---|---|---|
| Tenant A & B both holding order ID 42 | Overlapping local IDs | Joins require tenant predicate |
| Customer with zero orders | Empty relationship | Left join / null safety |
| Order receiving duplicate shipment events | At-least-once delivery | Idempotency |
| Late cancellation | Event ordering | No stale state resurrection |
| Fictional Unicode address | Encoding | Clean persistence/rendering |
| Long synthetic support note | Length / sanitization | Absent from routine logs |
| Fake payment token | Non-functional dummy | Zero live provider calls |
| Expired synthetic record | Retention | Cleared per virtual clock |
| Snapshot prior to synthetic deletion | DR / restore | Deletion ledger reapplied |
| Unrecognized nested JSON field | Schema drift | Classification review blocks egress |
| Wrong-tenant API query | Authorization | Denied prior to data fetch |
| Oversized test artifact | Resource / TTL | Enforces bounded artifact rules |

### 34.4. Synthetic Completion Report

```text
Test program: SHIPPING-QA-SYNTHETIC-REPLACEMENT
Scope: isolated mock/test environment only
Data origin: generated without real customer records
Schema and fixture version: V3
Test assertions:
  tenant join, order replay, timezone, retention, safe logs

Expected verification (NOT_RUN in this educational document):
  Trusted provenance manifest: NOT_RUN
  Cross-tenant negative authorization: NOT_RUN
  No production credentials/egress: NOT_RUN
  Synthetic fake-secret log test: NOT_RUN
  Artifact and backup TTL cleanup: NOT_RUN
  Provider sandbox/AI isolation: NOT_RUN

Historical dump handling:
  If a prior production dump exists, separate risk/incident review,
  copy inventory, access assessment and scoped cleanup are required.

Limitations:
  Does not prove all enterprise test environments synthetic.
  Does not prove there are no external vendor copies.
  Not legal/privacy assessment or production security attestation.
```

### 34.5. Discussion Questions

**Question 1:** Once a production dump is dropped from the QA DB, can we close the case?

**Answer:** No. Audit logs, backups, CI artifacts, Git history, laptops, object versions, external recipients, and exposed secrets first; close strictly within verified target scope while documenting open gaps.

**Question 2:** Can masked production data be used freely across tests?

**Answer:** No. It remains production-derived/pseudonymous data carrying residual identifiability and purpose bounds, demanding proper assessment and risk-matching controls.

**Question 3:** QA needs massive complex datasets—are synthetic generators realistic?

**Answer:** Almost always yes for FKs, skew, concurrency, locales, and edge cases. Whenever fidelity lags, invest in richer fixture factories and structural statistics rather than grabbing raw identities.

**Question 4:** Can a fake email accidentally hit a real external provider?

**Answer:** Tests should never dial production providers. Combine reserved domains with mocks, sandboxes, and egress denies—fake inputs alone never secure outbound channels.

**Question 5:** What if provenance scanners cannot reach one vendor artifact store?

**Answer:** Report `UNVERIFIED` source rather than claiming zero raw data. Fix connector visibility and track the open blind spot under an owner.

**Question 6:** If a team received an exception yesterday, can they reuse it for a new bug today?

**Answer:** Only if existing scope, purpose, fields, timeframe, recipients, controls, and approvals strictly cover the new task—ordinarily a fresh review is required rather than recycling broad grants.

### 34.6. Grading Rubric

| Criterion | Passing standard |
|---|---|
| Risk comprehension | Identifies blast radius and invisible secondary copies |
| Test necessity | Captures explicit invariants requiring zero customer IDs |
| Synthetic design | Builds deterministic FKs, tenants, events, and edge cases |
| Provenance | Ensures trusted manifests, identities, and registries |
| IAM / egress | Proves zero production access and stubbed external effects |
| Logs / artifacts | Enforces zero raw bytes plus TTL/copy inventories |
| Legal / governance | Keeps exception authorities and purposes cleanly split |
| De-identification | Avoids calling masked exports automatically anonymous |
| Incidents | Separates evidence grades and enforces per-target cleanup |
| Metrics | Honors honest populations, source health, and unknowns |
| Evidence | Pairs negative assertions with scoped findings |
| Reporting | Avoids exaggerated compliance claims |

## 35. Decision Tree: What Data Should Tests Use?

### 35.1. Decision Flow

```mermaid
flowchart TD
    A[Test objective specified?] -->|No| B[Clarify expected behavior and invariants]
    A -->|Yes| C[Can synthetic fixtures cover assertions?]
    B --> C
    C -->|Yes| D[Use synthetic factory and mocks]
    C -->|Not yet| E[Improve generator, fuzzing, stats, virtualization]
    E --> F{Still cannot reproduce?}
    F -->|No| D
    F -->|Yes| G[Consider controlled production-side diagnostics]
    G --> H{Must obtain production-derived sample?}
    H -->|No| D
    H -->|Yes| I[Data owner/security/privacy/authority review]
    I --> J{Scope, re-ID, recipients, TTL and controls approved?}
    J -->|No| K[Do not copy; redesign test]
    J -->|Yes| L[Minimal extraction + restricted enclave + verification]
    L --> M[Scoped test, safe audit, copy cleanup]
    D --> M
```

### 35.2. Three Questions Mandatory Prior to Any Export

**Why is real content required?** Name a concrete assertion impossible to verify via synthetic fixtures, aggregates, or mocks.

**How tightly can scope shrink?** Minimize fields, rows, timeframe, tenants, identities, output granularity, recipients, and storage lifetime.

**Who and what verifies safety?** Data owner, security/privacy/legal reviewers, authorized risk acceptor, IAM/egress controls, de-identification review, and retention/copy verification.

If any answer fails, never proceed with a dump.

### 35.3. In-Production Diagnostics vs. Data Extraction

Authorized validation queries can run **inside approved production boundaries**, returning safe non-identifying counts/aggregates. Watch small cohorts carefully for inference risk, reviewing purposes, privileges, and outputs—never declare every aggregate anonymous automatically.

### 35.4. Approach by Testing Tier

Unit/integration: synthetic by default. Performance: synthetic distributions and isolated benchmarks. DR: synthetic snapshots or hardened authorized recovery exercises. Incident repro: safe telemetry plus synthetic regression tests; production-derived exceptions only with proven necessity, approvals, and enclaves.

### 35.5. When to Stop and Escalate

- Requesters ask for `"a full dump"` naming zero specific test assertions.
- Owner, data class, or provenance remain unknown.
- Target environment is public or runs unapproved third-party processors.
- Payloads include raw secrets, financial/health categories, or free text.
- No expiry, cleanup proof, or backup inventory exists.
- Effective IAM, KMS, and egress controls cannot be verified.
- Anonymity is declared solely from filenames or simple regex passes.
- Scanners fail offline while approvals auto-pass.
- Requesters self-approve high-risk exceptions.
- AI or external tools lack reviewed terms and risk acceptance.

### 35.6. Boost Test Fidelity Without Sacrificing Privacy

When tests feel weak, enrich scenarios, tenant mixes, random seeds, skew curves, long-tail text generators, property-based fuzzers, fault injection, and service virtualizations. Treat realism as an **engineering challenge** instead of dumping extra customer PII.

## 36. Common Misconceptions to Eliminate

| Misconception | Root error | Fix |
|---|---|---|
| `"Test isn't production so privacy doesn't apply."` | Trust boundary confusion | Classify by actual content and purpose |
| `"Just rename the DB to test."` | Label laundering | Enforce trusted provenance |
| `"Full dumps are faster, make them default."` | Convenience bias | Invest in synthetic-first tooling |
| `"Production bugs always need real customer rows."` | Missing invariant analysis | Reproduce structure and sequences |
| `"Random subsets are non-personal."` | Sampling ≠ anonymization | Formal assessment + minimization |
| `"Masking email finishes the job."` | Leaves other identifiers/quasi-IDs | Review every column + unstructured text |
| `"SHA-256(email) is anonymous."` | Dictionary & linkability attacks | Synthetic IDs or reviewed pseudonyms |
| `"Stable tokens cannot link to individuals."` | Mappings & auxiliary datasets | Run linkability analysis |
| `"Masking output renders raw staging harmless."` | Overlooks intermediate buffers | Classify and expire staging + TTLs |
| `"Dynamic masking deletes raw rows."` | UI/query hiding only | Lock down underlying storage/admin routes |
| `"k-anonymity guarantees total privacy."` | Narrow adversary model | Full contextual risk assessment |
| `"AI synthetic rows seeded from real chats are fake."` | Prod-derived lineage | Enforce provenance + memorization checks |
| `"AI-generated datasets never emit PII."` | Seed & leakage risks | Use purely fictional seeds + inspect outputs |
| `"Fake emails never cause side effects."` | Live relay misrouting | Mock mailers + network egress blocks |
| `"Enabling test profile isolates prod automatically."` | Shared secrets or routes | Hard network/IAM segmentation |
| `"QA read-only cannot export rows."` | Exfil via select/downloads | Audit effective access paths |
| `"Shared staging admin eases QA velocity."` | Zero attribution / broad blast radius | Named identities + least privilege |
| `"Encrypted snapshots let any tester restore."` | KMS + restore capability = plaintext | Enforce key and role SoD |
| `"Test DBs don't need retention schedules."` | Untracked lingering PII | Enforce TTLs + copy inventories |
| `"Dropping the DB erases every copy."` | Backups, versions, and logs persist | Require per-target disposition proof |
| `"CI artifacts aren't data stores."` | Cloud retention and downloads | Inventory & bound CI artifacts |
| `"Deleting from Git HEAD cleans repo history."` | Commits and clones remain | Incident response + history strategy |
| `"Ephemeral PR envs need zero governance."` | Artifacts survive teardown | Govern workflow templates, TTLs, IAM |
| `"Developer laptops match server security."` | Syncing & endpoint threats | No-download enclaves + MDM |
| `"IDE assistants won't read local dumps."` | Automatic workspace indexing | AI exclusions + keep dumps off laptops |
| `"Vendor sandboxes never store payloads."` | Provider-specific retention | Verify recipient contracts & terms |
| `"Vendor processes prod, so debug dumps are fine."` | New purpose/recipient scope | Re-review processing activity |
| `"Zero DLP alerts proves zero prod data."` | Blind spots & false negatives | Track independent inventories & health |
| `"Scanner failed, treat artifacts as empty."` | Corrupt denominator | Mark `UNKNOWN_POPULATION` |
| `"Masking inside test turns origin synthetic."` | Unchanged production provenance | Preserve `PRODUCTION_DERIVED` status |
| `"Tiny 10-row CSVs don't matter."` | Rare individuals remain high-risk | Evaluate need and sensitivity |
| `"No email column, safe to copy notes."` | Unstructured free text hides PII/tokens | Quarantine & inspect content |
| `"Load benchmarks demand real identities."` | Confuses volume with identity | Generate scaled synthetic skew |
| `"Public internet datasets are always free/safe."` | License & privacy risks | Vet provenance and terms |
| `"Add 100 fake rows into live prod to test."` | Side effects & data corruption | Test strictly in isolated sandboxes |
| `"Only QA sees it, no owner sign-off needed."` | Missing purpose/authority | Route through data owner |
| `"Approved once covers all future exceptions."` | Scope/expiry drift | Pin approvals to version & TTL |
| `"Author certifies their own anonymization pipeline."` | Conflict of interest | Independent challenge/verification |
| `"Granted exception makes data safe."` | Accepted risk ≠ anonymized | Keep risk and control gaps tracked |
| `"Prod copy is already loaded, keep using it."` | Sunk-cost fallacy | Contain, assess, and replace cleanly |
| `"No download logs means zero downloads."` | Missing telemetry | Report `UNKNOWN`, not zero |
| `"Any DLP PII alert equals confirmed breach."` | Classification vs. disclosure | Investigate actual outcome |
| `"Paste matched raw PII snippet in ticket."` | Secondary leak | Store opaque refs + restricted vaults |
| `"Rotate mock keys after prod token leaks."` | Wrong credential scope | Rotate impacted live keys per incident |
| `"Cleanup scripts delete backups by prefix."` | Recovery / hold hazard | Validate exact targets & holds |
| `"Backup restores enforce deletion orders."` | Revives old erased records | Apply deletion ledger prior to serve |
| `"Subject deletions stop at primary DB."` | Nonprod copies resurrect/linger | Enforce end-to-end lineage cleanup |
| `"Approved AI tools can read whole QA DB."` | Excess tool privileges | Enforce source-side projections |
| `"Test DEBUG logs can print raw rows safely."` | Real data leaks on error paths | Safe allowlisted logging everywhere |
| `"Metrics only put email in labels, not values."` | PII copy + cardinality risk | Ban personal refs from metric tags |
| `"Owner tag on QA table guarantees safety."` | Missing provenance verification | Require attestations & evidence |
| `"100% synthetic adoption = all controls pass."` | Metric conflation | Test authZ, egress, and retention separately |
| `"Unit tests passed, skip audits."` | Runtime configs diverge | Run live integration negative checks |
| `"Policies exist, no training needed."` | High developer friction | Provide factories and clear playbooks |
| `"Cannot keep FKs valid without prod IDs."` | Weak fixture modeling | Composite synthetic IDs solve cleanly |
| `"All production-derived test data is useless."` | Overgeneralization | Allow narrow protected exceptions |
| `"Anonymized output means landing buffer is safe."` | Upstream staging holds raw bytes | Govern every pipeline stage |
| `"Vendor deletion ACK clears all backups."` | Unverified internal state | Log contractual & visibility limits |
| `"Security sign-off grants legal permission."` | Conflated authorities | Keep legal, privacy, and owner approvals distinct |
| `"Hiding dumps in secret folders keeps them safe."` | Indexed & backed up anyway | Enforce true isolation and IAM |
| `"Scanner doesn't parse file type, ignore it."` | Silent blind spot pass | Quarantine & track unverified types |
| `"I'll download and delete later manually."` | Unverifiable manual trust | Enforce no-download workflows & audits |
| `"Demos using real-looking profiles sell better."` | Needless identity exposure | Craft polished fictional demo sets |
| `"Keep CI logs forever for debugging."` | Bloated sensitive copy liability | Enforce tight audit TTLs |
| `"Static random seeds ensure privacy."` | Seeds might derive from prod IDs | Allow synthetic seeds only |
| `"No dump in Git HEAD = zero copies anywhere."` | Invisible historical sprawl | Audit Git history, CI, backups, and caches |

## 37. Roadmap to Synthetic-First Test-Data Governance

### 37.1. Phase 0 — Inventory and Policy Ownership

- Map test environments, data classes, teams, and external processors.
- Inventory QA DBs, object artifacts, CI stores, backups, Git, and vendors within scope.
- Tag origins explicitly: synthetic, reference, production-derived, `UNKNOWN`.
- Appoint accountable data owners, platform leads, and security/privacy reviewers.
- Block unauthorized new raw production copies immediately.
- Rank high-risk existing copies and visibility blind spots.
- Ratify synthetic-first as the default organizational policy.

### 37.2. Phase 1 — Invest in Test Utility

- Categorize unit, integration, load, DR, and AI evaluation needs.
- Extract bug assertions, relational constraints, and **non-identifying** statistical shapes.
- Build deterministic fixture factories, clocks, seeds, and edge-case libraries.
- Deploy mocks and virtualized adapters for external dependencies.
- Standardize two-tenant and multi-actor negative test harnesses.
- Enforce versioned data contracts synced with schema migrations.

### 37.3. Phase 2 — Controls and SDLC Integration

- Segment test cloud accounts and private networks from production.
- Isolate test-only secret stores and dummy credentials.
- Tighten IAM, JIT access, KMS grants, object buckets, and CI scopes.
- Require signed artifact provenance attestations.
- Enforce CI policy gates, secret/content scanners, and source-health monitors.
- Lock logs, metrics, and test reports to safe allowlists.
- Wire automated expiration and teardown across ephemeral clusters.
- Confine external SaaS sandboxes and AI tools behind clear data boundaries.

### 37.4. Phase 3 — Pilot Rollout

- Select a service carrying concrete regression pain points.
- Replace its shared production dump completely with generated synthetic data.
- Exercise FKs, tenant checks, event replays, edge cases, and throughput benchmarks.
- Measure bug reproduction accuracy and fixture fidelity.
- Prove zero production connectivity via negative IAM and network tests.
- Confirm artifact/log TTL teardown and zero live provider side effects.
- Expand the generator wherever missing edge profiles emerge.

### 37.5. Phase 4 — Remediating Historical Copies

- Inventory legacy DB snapshots, object buckets, Git commits, CI caches, and vendor copies.
- Assess sensitivity classes, provenance, retention clocks, and active holds.
- Contain high-risk standing access and open egress paths.
- Investigate any leaked live credentials or confirmed external exposures.
- Migrate lingering manual test assertions into automated synthetic suites.
- Decommission obsolete copies cleanly under formal authority.
- Verify targets explicitly while keeping unobservable areas tracked under owners.
- Sync data-subject deletion and retention propagation into nonprod lifecycles.

### 37.6. Phase 5 — Sustain and Re-Review

- Trigger automated provenance checks on every new dataset import.
- Recertify test IAM roles, backups, and external processors periodically.
- Inject canary markers to test scanner health continuously.
- Tie schema evolution directly to synthetic factory updates.
- Track high-risk exception expiries and timely revocations.
- Report synthetic adoption alongside test-utility metrics.
- Bake `"safe bug reproduction"` playbooks into developer onboarding.
- Run incident tabletop drills simulating accidental QA dumps.
- Trigger governance reviews whenever adding AI models, CI vendors, or regions.

### 37.7. Zero Sugarcoating During Rollouts

Achieving 100% synthetic data on a single pilot service never represents enterprise staging, CI, laptops, and vendors as a whole. Report exact populations, blind spots, remediation pace, test-utility impact, and open blockers honestly—never drop `UNKNOWN` sets just to inflate metrics.

## 38. Definition of Done and Evidence Tiers

### 38.1. Workflow-Level DoD

A test workflow meets **synthetic-first operational DoD within declared scope** when:
1. Test objectives and assertions are explicitly defined.
2. Fixtures exclude live customer records entirely.
3. Provenance manifests and schema versions resolve from trusted generators.
4. Synthetic relational integrity, tenant checks, and edge properties hold.
5. Zero production credentials or live provider side effects exist.
6. CI runners, test accounts, networks, and IAM isolate cleanly from production.
7. Logs, metrics, and artifacts obey strict minimization policies.
8. External integrations target approved mocks or vetted sandboxes.
9. Backups, snapshots, and object versions track explicit TTLs and inventories.
10. Cleanup and revocation verify against named targets.
11. Negative tests verify provenance spoofing, tenant bounds, and egress denies.
12. Source health, fresh evidence, and risk-appropriate independent checks pass.
13. Residual blind spots and exceptions stay surfaced candidly.
14. Named owners commit to re-reviews upon schema or toolchain shifts.

### 38.2. Evidence States

| State | Known | Unknown |
|---|---|---|
| `DOCUMENTED_POLICY` | Principles and rules written | Runtime enforcement |
| `CONFIGURED` | CI, network, or IAM rule exists | Bypasses or unconfigured envs |
| `PROVENANCE_ATTESTED` | Dataset generated from trusted factory | Undiscovered side copies elsewhere |
| `NEGATIVE_TESTED` | Specific unauthorized path blocked | Unexercised paths |
| `RUNTIME_OBSERVED` | Observed execution and sink logs in scope | Opaque vendor internals |
| `CLEANUP_VERIFIED_IN_SCOPE` | Named targets confirmed wiped/expired | Global enterprise erasure |
| `EXCEPTION_ACCEPTED_WITH_EXPIRY` | Authorized owner accepted residual risk | Data safety / anonymity claim |
| `UNVERIFIED` | Insufficient proof | Presence or absence of live PII |

### 38.3. Decision Checklist: `"Have We Truly Replaced Dumps With Synthetic?"`

Verify concrete **runtime artifacts**:
- Trusted factory run ID and field contracts.
- Signed CI job identity and origin manifest.
- Absence of live DB/API secrets in test environments.
- Passing negative outbound egress tests.
- Regression suite confirming bug-detection parity.
- Decommissioned inventory of old dump files and snapshots.
- Bounded log, screenshot, artifact, and backup states.
- Verified scanner source health.
- Tracked risk exceptions and remaining blind spots.
- Named accountable owner.

Switching Git unit fixtures to a factory while raw DB dumps linger on a shared QA host **never finishes remediation**.

### 38.4. Balance Utility Alongside Privacy

Overly toy synthetic fixtures blind suites to subtle defects, nudging engineers straight back toward production dumps. DoD must audit test utility—schema parity, rare formats, statistical skew, scale, FKs, tenants, and concurrency—side by side with provenance and containment. Sustainable programs **guard sensitive data while empowering developers to catch bugs fast**.

### 38.5. Scope Limits vs. Legal Compliance

Passing technical gates never proves enterprise-wide compliance across all test artifacts or statutory mandates. Privacy/legal reviews, vendor assurances, backup retention, and external copies require dedicated evaluations scoped by jurisdiction and authority.

## 39. Checklist Against Copying Production Data into Test

### 39.1. Before Creating Test Data

- [ ] Concrete test objectives and expected assertions defined.
- [ ] Synthetic, mock, and cleared reference options evaluated first.
- [ ] Routine habit of taking full production dumps blocked.
- [ ] Strictly necessary fields and rows scoped cleanly.
- [ ] Source and copy sensitivity classifications confirmed.
- [ ] Data owner, processor, and purpose reviews completed where needed.
- [ ] Dataset provenance backed by trusted attestations—not filenames.
- [ ] Unknown-provenance inputs quarantined and routed for review.
- [ ] Synthetic factories read zero live customer records.
- [ ] Reserved test IDs and domains used exclusively (`example.com`, etc.).
- [ ] Distributions, FKs, tenants, and edge profiles satisfy test needs.
- [ ] Real tokens and customer credentials banned from fixtures.
- [ ] Real email, payment, and carrier side effects strictly blocked.
- [ ] Schema/fixture versions pinned for deterministic replay.
- [ ] Privacy vs. utility weighed honestly for any non-synthetic proposal.

### 39.2. Requesting a Production-Derived Exception

- [ ] Documented technical necessity proving synthetic cannot suffice.
- [ ] Safe in-production aggregate diagnostics evaluated first.
- [ ] Data and business owners explicitly approve exact scope.
- [ ] Privacy/legal reviewed statutory and contractual obligations.
- [ ] Security reviewed runtime controls and boundaries.
- [ ] Authorized risk owner independent of requester/implementer approves.
- [ ] Strict bounds set on purpose, fields, rows, tenants, actors, recipients, and TTL.
- [ ] Minimization applied prior to crossing boundaries wherever feasible.
- [ ] Masking and pseudonymization never mislabeled as anonymization.
- [ ] Re-identification, linkability, and inference risks formally evaluated.
- [ ] Target enclave isolated cleanly with zero broad outbound egress.
- [ ] JIT access, IAM policies, and KMS permissions tested.
- [ ] Unapproved external SaaS and AI assistants strictly barred.
- [ ] Retention, backup handling, and downstream copy ledger maintained.
- [ ] Expiry, revocation, and per-target cleanup proof verified afterward.
- [ ] Accepted exception never reported as control `"PASS"`.
- [ ] Re-review triggered upon any purpose, schema, processor, or region shift.

### 39.3. CI, Test Environments, and Artifacts

- [ ] Test networks and cloud accounts segmented from production.
- [ ] Zero production DB or API credentials provisioned to CI by default.
- [ ] Untrusted forked PRs denied privileged artifacts and secrets.
- [ ] Test roles, tenants, objects, and fields follow least privilege.
- [ ] KMS decrypt and snapshot restore chains audited.
- [ ] Live external provider egress denied; mocks/sandboxes active.
- [ ] Secret scanning paired with provenance gates.
- [ ] DLP findings free of raw PII snippets.
- [ ] Scanner health and unsupported file blind spots reported explicitly.
- [ ] CI artifacts, screenshots, videos, and logs enforce strict TTLs.
- [ ] Git working trees and commit history free of customer dumps.
- [ ] Developer laptops prohibited as dump repositories.
- [ ] IDE extensions and AI tools blocked from reading raw dumps.
- [ ] Object versions, replicas, CI caches, and volumes tracked cleanly.
- [ ] Deletion, rectification, and snapshot-restore reconciliation tested.
- [ ] Raw debug HTTP bodies and SQL bind values omitted from logs.
- [ ] Security findings log safe refs and counts only.
- [ ] Ephemeral preview environments verify teardown and ownership.
- [ ] Nonprod datasets labeled accurately by actual content and provenance.
- [ ] `UNKNOWN` datasets never default to `PUBLIC`.

### 39.4. Vendors, AI, and Copies

- [ ] External test SaaS/vendors vetted and approved for exact test purposes.
- [ ] Sandbox logging, retention, and processing locations reviewed.
- [ ] Production dumps never uploaded onto support portal tickets.
- [ ] AI prompts and debug contexts contain zero raw customer payloads.
- [ ] AI tools, SQL plugins, and file helpers scoped strictly at source.
- [ ] Embeddings, vectors, and LLM eval sets carry clear classes and TTLs.
- [ ] Unknown internal vendor backups never assumed zero.
- [ ] Vendor offboarding revokes OAuth, JIT, IAM, and signed links promptly.
- [ ] Production-derived test copies honor source retention and deletions.
- [ ] Old snapshot restores reconcile deleted and rectified records first.
- [ ] Shared KMS keys never destroyed recklessly without scope/DR impact check.
- [ ] Any leaked live secrets rotated and revoked under incident authority.

### 39.5. Monitoring, Incidents, and Evidence

- [ ] Coverage denominators state exact eligible datasets clearly.
- [ ] `UNKNOWN`, unscannable, and stale items remain visible transparently.
- [ ] Scanner permissions, health, and pagination tested via synthetic canaries.
- [ ] Synthetic adoption paired with test-adequacy measurements.
- [ ] Open risk backlogs carry owners, ages, and remediation dates.
- [ ] Confirmed live data in test triaged honestly without KPI whitewashing.
- [ ] Potential exposure distinguished clearly from verified downloads.
- [ ] Incident copy graphs cover CI, Git, logs, laptops, vendors, AI, and backups.
- [ ] Evidence vaults enforce tight ACLs and bounded retention.
- [ ] Cleanup reports verified named targets without claiming global erasure.
- [ ] Unobservable blind spots assigned `UNKNOWN` under responsible owners.
- [ ] Security, engineering, privacy, and legal align per charter.
- [ ] Relevant cases from PT-T001..PT-T100 executed within scope.
- [ ] Training labs and case exercises consume purely synthetic inputs.
- [ ] Policies versioned with clear event-driven review triggers.
- [ ] Authoring stays within assignment without assuming Step 6 QA sign-off.

## 40. Summary: Reproduce Defects, Never Customer Identities

Before copying a single byte of data into test, answer six questions:

1. **Why?** What exact failure behavior or invariant must tests verify—and why wouldn't structural shapes, relations, distributions, and synthetic events suffice?
2. **What?** What minimal datasets, fields, tenants, and categories are implicated—including nested text, metadata, secrets, backups, and derived copies?
3. **Where and who?** Which environments, cloud accounts, regions, CI systems, laptops, SaaS vendors, AI tools, and actors can touch the bytes?
4. **How protected?** Which IAM/KMS rules, tenant/object/field boundaries, egress blocks, masking rules, safe logs, dummy secrets, and verified evidence apply?
5. **For how long?** What retention clocks, snapshot policies, object versions, CI reports, vendor copies, deletion rules, and restore checks govern teardown?
6. **What proves it?** Where are trusted provenance manifests, synthetic regressions, scanner health signals, exception authorities, per-target cleanup proofs, and documented blind spots?

**Remember:** **Copying production data into test is an anti-pattern because it replicates sensitive records outside production purposes into environments with broader access and weaker lifecycle controls.** Renaming databases, sampling small slices, masking emails, hashing IDs, or turning on encryption **never transforms live data into synthetic or anonymous fixtures**. Default strictly to **synthetic-first**: build deterministic generators reproducing schemas, FKs, tenants, skew, edge profiles, and event replays backed by mocks and strict credential/egress separation. Whenever exceptional cases genuinely require production-derived insight, enforce **documented necessity, minimization, owner/security/privacy/legal review per mandate, re-identification checks, isolated enclaves, firm expiration, and per-target copy cleanup**. Govern CI artifacts, logs, Git history, laptops, backups, SaaS, and AI destinations systematically—never treat a green scanner or one deleted file as proof all copies are gone. **The most trustworthy report always states exact verified scope, achieved testing value, and every remaining blind spot honestly.**
