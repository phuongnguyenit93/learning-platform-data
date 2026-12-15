# Test environment copy: controlling data copies across dev, test, staging, and CI

## Learning objectives

After this lesson, learners can:

1. Explain why a **test environment copy** is a data asset requiring governance, even when the production source already enforces classification, masking, and access controls.
2. Distinguish **synthetic data, curated fixtures, production-derived subsets, sanitized copies, pseudonymized copies, anonymized datasets, full clones, backup restores, and snapshots**; know when each fits.
3. Enforce **specific purpose, field/record necessity, actor scope, approval authority, expiry, and destination** before extracting data.
4. Design the pipeline **approved request → minimal extract → protected transformation → validation → isolated import → verify → delete**, keeping raw production data from crossing boundaries prior to reduction.
5. Identify re-identification risks from **quasi-identifiers, stable tokens, joins/linkage, rare records, free text, metadata, images, attachments, and multimodal data**.
6. Protect **secrets, access tokens, API keys, passwords, payment credentials, emails/phones, webhooks, jobs, outbound connectors, and service accounts** against real-world side effects during testing.
7. Inventory copies across **DBs, object storage, backups, replicas, logs, caches, search, events, CI artifacts, developer laptops, AI/RAG, notebooks, and external tools**.
8. Design **data contracts, transformation registries, deterministic ID mappings, referential integrity, privacy verification, environment IAM, retention, deletion, and restore reconciliation**.
9. Write **YAML policies, illustrative SQL, Java/Spring Boot-style pseudocode, Mermaid diagrams, Gherkin, negative/positive test suites, and runbooks** for controlled copying.
10. Interpret test results accurately: **no PII detected** or **certain fields masked** does not prove data is anonymized or all copies were deleted.

> **Principle:** Test environments do not automatically inherit rights to receive raw production data merely by belonging to the same organization. Prefer **synthetic data**; consider production-derived data only when testing necessity is proven and approved. Once copied, a copy needs its own **classification, purpose, access, retention, deletion, backups, and audit**.

This lesson belongs to the **Backups and copies** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on designing classification and data minimization policies from inventory and sensitivity labeling to defining purpose and sharing scope; learners practice masking, collection limitation, retention, data deletion, and protecting logs, copies, and test data throughout the entire lifecycle.

**Scope and limitations:** Durations, approval steps, and technical examples herein are illustrative. No single masking threshold, TTL, or processing basis fits all industries and jurisdictions. When workflows involve real personal data, determine legal rules, contracts, privacy/security reviews, and data subject obligations in context.

## 1. What is a "Test environment copy"?

A **test environment copy** is any data or artifact originating from a live operating system that is brought into an environment used for development, testing, staging, experimentation, investigation, or evaluation. A copy need not be a full clone.

Examples:

- A production database dump restored into staging.
- A reduced set of orders extracted for integration tests.
- A CSV exported from production and placed on a developer laptop for debugging.
- Ticket attachments copied to a QA environment.
- A Redis snapshot used for performance testing.
- Query/response sets saved inside CI, APM, or notebooks.
- Embeddings/vector chunks or model evaluation traces built from real records.

### 1.1. Not only "database copies"

A request/response saved in a test snapshot, a PDF attached to an issue tracker, or a log file holding customer emails is also an **information copy** that may need protection.

### 1.2. Environments carry different characteristics

| Environment | Common goal | Primary risks |
|---|---|---|
| Developer local | Debugging and feature development | Laptops, temp files, personal backups |
| Unit tests | In-memory logic checks | Fixtures committed into Git |
| Integration tests | Interacting with mocked DBs/brokers/providers | Dumps and artifacts lingering post-run |
| CI/CD | Checking every commit/build | Logs, caches, reports, runner privileges |
| QA/Staging | Production-like system testing | Broad IAM, external endpoints, long-lived copies |
| Performance/Load | High-volume load generation | Unneeded use of real data |
| Security testing | Evaluating controls/defects | Snapshots or evidence leaking broadly |
| AI/ML evaluation | Evaluating models/retrieval | Prompts, datasets, traces, embedding copies |
| DR restore test | Verifying recovery | Raw snapshots exposed in lower-trust zones |
| UAT/training | Users testing workflows | Real data exposed beyond purpose |

Environment names like `staging` or `sandbox` **carry no built-in security guarantees**. Inspect actual IAM, networks, regions, logs, backups, and authorized users.

## 2. Test copies in the data lifecycle

~~~mermaid
flowchart TD
    A["Production data inventory + classification"] --> B["Approved test purpose and necessity"]
    B --> C{"Synthetic data sufficient?"}
    C -- "Yes" --> S["Generate synthetic fixtures"]
    C -- "No, reviewed exception" --> D["Minimal scoped extraction"]
    D --> E["Transform within trusted boundary"]
    E --> F["Privacy and integrity validation"]
    S --> F
    F --> G{"Gate passed?"}
    G -- "No" --> Q["Quarantine / reject / cleanup"]
    G -- "Yes" --> H["Isolated test import"]
    H --> I["Controlled use, logging and temporary copies"]
    I --> J["Retention review and deletion"]
    J --> K["Verify artifacts, caches, backups, restore limitations"]
~~~

### 2.1. A copy is both a purpose and a storage asset

An organization may be authorized to process data for order fulfillment, yet **not** to hand all customer profiles to any engineering team. `TEST_PAYMENT_RECONCILIATION` differs from `PURPOSE_DELIVERY`, so field necessity and recipients differ too.

### 2.2. "Backed up" does not mean "restorable into test"

Backups exist for recovery. Restoring them to staging for debugging is **a new use and new copy-creation operation**, requiring separate permission and scope evaluation.

### 2.3. Govern the outbound path as well

Test data can be pushed back to production, trigger real emails, or fire webhooks. **Outbound** boundaries from sandboxes matter just as much as **inbound** ones.

### 2.4. Copy lifecycles do not default to the source's

A test dataset needs its own purpose, owner, creation date, review deadline, storage location, and cleanup. When the raw source becomes eligible for deletion, assess whether copies/derived artifacts fall within deletion/restriction scope.

## 3. Distinguishing types of test data

| Type | Origin | Advantage | Limitations/risks |
|---|---|---|---|
| **Synthetic** | Rule/model generated | No raw production copying | May miss real distributions/edge cases |
| **Curated fixtures** | Hand-crafted test cases | Easy to understand, deterministic | Limited coverage if few cases |
| **Generated at scale** | Constrained data factory | Useful for performance/load | Realism of relations/rare cases needs testing |
| **Production-derived subset** | Real records/fields extracted | Reflects edge cases | Can still be personal data |
| **Masked/sanitized copy** | Real source fields replaced/removed | Preserves schema/relations partly | Masking can be reversible/linkable |
| **Pseudonymized copy** | Direct IDs swapped for aliases/tokens | Supports joins, hides direct view | Mapping/linkage still exists |
| **Anonymized dataset** | Transformed to cut identifiability | Supports certain analytics | Requires contextual re-identification review |
| **Full production clone** | Near-exact copy | High fidelity | High risk, broad rights, copy multiplication |
| **Backup restore** | Recovery snapshot/artifact | Accurate DR testing | Pulls in secrets, PII, stale configs |
| **Replay events/logs** | Historical transactions | Replays timelines | May emit real payloads/triggers |

### 3.1. Synthetic is the default choice

For unit/integration/contract tests, most defects reproduce cleanly with synthetic data having proper keys, relations, and boundary values. **Never request real data when fixtures suffice for verification.**

### 3.2. Sanitized does not equal anonymous

Masking emails with asterisks while keeping rare addresses, birthdates, transaction history, and stable order IDs can allow identification when joined against other sources.

### 3.3. Pseudonymization does not eliminate obligations

If mappings live in a vault or stable tokens link across datasets, the copy can still fall under personal data protections. Never auto-upgrade labels to `PUBLIC`.

### 3.4. Full clones must be high-risk exceptions

If a DR exercise truly requires production-like data, engineer an **isolated recovery environment** with permissions, encryption, egress controls, retention, and restore disposal—never using test-team convenience as default justification.

## 4. Start from the test objective

Before creating a copy, write one clear sentence: **What needs verification that synthetic data cannot satisfy?**

Examples:

- Testing query planners against realistic cardinality and skew.
- Checking migrations on complex schemas/constraints.
- Reproducing a bug from a rare record structure.
- Performance testing under realistic file-size distributions.
- Verifying DR recovery time/consistency.
- Evaluating model fairness/accuracy under an approved framework.

### 4.1. Pick the minimum fidelity needed

| Need | Suitable option | Not needed by default |
|---|---|---|
| Validate JSON schema | Synthetic fixtures | Real customer profiles |
| Test foreign keys | Synthetic relational graph | Full customer/order clone |
| Load test | Generated scale/skew | Raw emails/phones/addresses |
| Reproduce rare bug | Minimal sanitized case | Whole-tenant dump |
| Payment integration | Valid sandbox cards/tokens for testing | Live payment credentials |
| Email workflow | Fake recipients + local catcher | Production customer emails |
| Geospatial algorithm | Synthetic coords or generalized zones | Exact GPS histories of real people |
| AI response test | Synthetic prompts and curated evals | Raw conversation histories |
| Disaster recovery | Controlled restore in isolated environment | Direct restore to public-facing staging |

### 4.2. Never cite "might need it later" as a purpose

Every field brought into testing must be justified by current goals. If tools need a handful of records to reproduce a bug, never extract 100% of production just to skip analysis.

### 4.3. Document specifics before requesting approval

At minimum specify: feature/test, schema, data categories, volume, tenants, transformation plan, target environment, authorized users, deadline, and cleanup method.

## 5. Field necessity matrix by use case

Suppose the Order Platform contains:

~~~text
order_id
tenant_id
customer_id
customer_email
recipient_phone
shipping_address
payment_reference
order_status
product_group
support_note
created_at
delivery_assignment
~~~

| Field | Contract test | Load test | Migration test | Support bug reproduction |
|---|---|---|---|---|
| `order_id` | Synthetic | Synthetic | Opaque remapped | Opaque remapped |
| `tenant_id` | Synthetic A/B | Synthetic distribution | Remapped | Scoped synthetic tenant |
| `customer_id` | Synthetic | Synthetic | Stable per-dataset alias | Stable alias if necessary |
| `customer_email` | Fake `example.invalid` | Fake | Omit/replace | Omit unless strictly needed |
| `recipient_phone` | Fake placeholder | Fake | Omit/replace | Omit unless needed |
| `shipping_address` | Fake address | Synthetic region | Generalize/replace | Minimal representative case only |
| `payment_reference` | Sandbox reference | Synthetic | Replace | Fake test-only reference |
| `order_status` | Known enums | Weighted generated data | Retain if necessary | Relevant status values |
| `product_group` | Fake catalog | Distribution model | Retain/recode | Relevant category only |
| `support_note` | Curated fake text | Synthetic text lengths | Remove/sanitize | Narrowly reviewed excerpt |
| `created_at` | Synthetic timeline | Generated distribution | Coarsen/shift where allowed | Relative timestamp if adequate |
| `delivery_assignment` | Synthetic relation | Generated graph | Remapped | Synthetic assigned/unassigned |

This is an **illustrative matrix**. Transformations can alter business semantics or measurement validity, so test owners must verify fidelity.

### 5.1. Dimensions of data reduction

- **Field:** omit email if only status is needed.
- **Row:** extract only records needed to reproduce.
- **Tenant:** never mix all tenants.
- **Time:** restrict to needed timeframe.
- **Precision:** day/month instead of exact timestamps where suitable.
- **Relationship:** preserve required FKs, drop out-of-purpose links.
- **Volume:** sufficient for coverage, never whole-DB by default.
- **Content:** replace free text with synthetic examples.

### 5.2. When preserving distributions is needed

Use approved aggregate statistics or generate synthetic datasets matching distributions. Check small groups, rare values, and membership leakage; statistical histograms can still disclose when groups are too small.

## 6. Data classification and receiving environments

### 6.1. Source labels do not vanish upon copying

Fields such as `PERSONAL_CONTACT`, `PERSONAL_LOCATION`, `FINANCIAL_REFERENCE`, `SECRET`, and `FREE_TEXT_POTENTIALLY_SENSITIVE` must follow classification rules. A copy whose transformation is unverified must stay protected at source-equivalent levels.

### 6.2. Output dataset labels must be reassessed

Post-transformation, test dataset classification requires owner/policy review—never auto-assigning `PUBLIC` merely because a masking script ran.

### 6.3. Unknown fields are not safe by default

When schemas add new fields, `SELECT *` pipelines can push them to test without running transformers. Enforce **deny/hold unknown fields**, schema drift detection, and approvals before altering allowlists.

### 6.4. Protect metadata too

Filenames, object keys, exception stacks, DB comments, column defaults, audit trails, tags, and user references can carry PII or secrets. Data contracts extend beyond regular table columns.

### 6.5. Derived data can still be sensitive

Risk scores, location clusters, purchase segments, embeddings, and stable tokens can link back to individuals. Test environment copies must include derived assets in the data map.

## 7. Approval and accountability before copying

Accountable workflows typically separate:

| Role | Responsibility |
|---|---|
| Requester/test owner | Describes bug/test and why data is needed |
| Data owner | Approves fields/rows/purpose and necessity |
| Privacy/security reviewer | Assesses risk, re-identification, controls |
| Source platform owner | Protects extraction boundary |
| Transformation pipeline owner | Maintains transform/validation rules |
| Target environment owner | IAM, network, cleanup, backups, monitoring |
| Auditor/incident responder | Evidence and scoped incident handling |

### 7.1. Scoped approval

~~~text
request_id
test_purpose_reference
source_asset_and_version
approved_field_and_record_scope
data_categories
transform_policy_version
target_environment_and_region
authorized_users_and_workloads
allowed_outputs_and_external_recipients
expiry_or_review_trigger
cleanup_and_verification_owner
exception_approval_reference
~~~

Approvals must bind to the exact dataset/version, never serving as carte blanche for unlimited production clones.

### 7.2. Never let one person request, approve, and issue a full dump

Separate requester/approver/executor commensurately with risk. Emergency break-glass demands strong identity, scope, expiry, audits, and post-review.

### 7.3. Cloning must not proceed solely due to DBA rights

Source DB admins can take backups for availability, yet restoring into a sandbox introduces a new purpose/recipient. Database admin rights do not grant arbitrary data reuse rights.

### 7.4. When authority is unclear

If purpose or ownership is ambiguous, pause extraction for review rather than defaulting to allow just because the target is non-production.

## 8. Threat model for test environment copies

| Threat | Leak path | Control |
|---|---|---|
| Overly broad full clone | Copies all customers into staging | Minimal extract/synthetic first |
| Raw data crosses boundary before masking | Dumped to laptop before sanitizing | Transform inside trusted source zone |
| Real emails/phones left in DB | Sandbox sends notifications | Replace contacts + block outbound |
| Production secrets | Test app calls prod | Remove/rotate/re-provision secrets |
| Public object storage | Dumps/CSVs open via URL | Private IAM, no public ACLs |
| CI artifacts | Reports/screenshots hold PII | Synthetic fixtures, artifact retention |
| Stable pseudonyms | Re-linked against source/other datasets | Domain-specific mappings, reviews |
| Rare records | Re-identified via combinations | Suppress/generalize, risk assessments |
| Unstructured free text | Missed by regexes | Content review/scans + synthetic replacements |
| Hidden PDF/XLSX content | Metadata/layers/worksheets | Format-specific sanitization |
| Webhook/email jobs | Fire at live systems | Kill switches, fake sinks, egress deny |
| Backup/snapshot copies | Clones spawn extra raw copies | Separate backup/restore policies |
| Cross-tenant dev access | Team A reads tenant B | Scoped access, isolation |
| External vendor SaaS | Test data sent outside contract | Recipient reviews |
| AI/evaluation traces | Prompt and embedding copies | Minimal synthetic data, AI inventory |
| Reverse data import | Test data pollutes prod | Isolated credentials/networks |
| Ownerless retention | Datasets persist forever | TTL/review + verified cleanup |
| Stale restores | Resurrects deleted records | Current deletion ledger reconciliation |

### 8.1. Distinguish data leakage from business side effects

A sandbox can simultaneously leak data and cause real-world harm—sending SMS, charging transactions, calling live webhooks, opening tickets, or syncing CRMs. **Preventing outbound side effects** is essential for test environments.

### 8.2. Risk of false confidence

A couple of regexes finding no emails do not prove a dataset is anonymous. Data may be encoded, nested in JSON, embedded in PDF metadata, or identifying via attribute combinations.

## 9. Controlled copy pipeline architecture

~~~mermaid
flowchart TD
    R["Approved test data request"] --> P["Policy: purpose/fields/rows/target"]
    P --> S{"Synthetic sufficient?"}
    S -- "Yes" --> F["Synthetic data factory"]
    S -- "No" --> E["Trusted source-side scoped extractor"]
    E --> T["Transform inside protected boundary"]
    T --> V["Schema/privacy/fidelity validators"]
    F --> V
    V --> G{"All gates pass?"}
    G -- "No" --> Q["Quarantine and secure cleanup"]
    G -- "Yes" --> X["One-way transfer to isolated test store"]
    X --> I["Disable real integrations + replace credentials"]
    I --> U["Controlled test workloads"]
    U --> O["Logs, caches, artifacts and new copies"]
    O --> L["Lifecycle registry + retention + cleanup"]
    L --> D["Deletion verification and restore safeguards"]
~~~

### 9.1. Transform before data reaches the target

Ideally, an extractor inside the production/trusted security domain emits only an **approved sanitized representation**, never writing raw temp dumps onto developer laptops or CI runners.

### 9.2. Reject imports without a verdict

If validation cannot confirm a dataset passes, hold the artifact inside an isolated restricted zone with separate retention; never import tentatively and "delete later if bad".

### 9.3. Separate control plane and data plane

- **Control plane:** request ID, approvals, data categories, transform versions, manifests, outcomes.
- **Data plane:** dataset bytes, protected and hidden from unauthorized reviewers.
- **Evidence plane:** schemas/check IDs, decisions, safe hashes/references with permissions/retention.
- **Test runtime:** imports approved outputs without raw extraction rights by default.

### 9.4. Plan for quarantine on failure

If a sanitizer crashes or misses a field, raw/partially sanitized artifacts can sit in temp buckets. Build **cleanup/incident procedures**, not just `try/finally` in one script.

## 10. Minimal extraction from source

### 10.1. Select only required fields

~~~sql
-- Illustrative extract for testing order status transitions.
SELECT
    order_id,
    order_status,
    product_group,
    created_at
FROM orders
WHERE tenant_id = :verified_tenant_scope
  AND created_at >= :approved_start
  AND created_at < :approved_end;
~~~

**Note:** This query still includes identifiers and precise timestamps; its output is not yet sanitized. Parameters must originate from trusted approvals/contexts, and transformations/verification must still run.

### 10.2. Avoid `SELECT *`

~~~sql
-- Avoid this for a dataset needing only status.
SELECT * FROM orders;
~~~

A newly added column such as `customerNationalId`, `freeTextNote`, or `accessToken` will silently flow into copies if pipelines lack allowlists.

### 10.3. Limit record counts and sampling

Percentage sampling is not automatically safe; rare records in small samples remain easy to re-identify. For skew testing, build **synthetic distributions** or review sensitive traits of the sample.

### 10.4. Do not export all tenants to test one bug

A bug in a single delivery flow reproduces with a few synthetic/transformed records, without pulling records from every tenant.

### 10.5. Multi-table relationships

Extraction must respect FKs, order/customer/ticket links, and per-table field policies. Never retain full `CustomerEntity` rows solely so foreign keys still join.

## 11. Transforming data by category and purpose

No single mask function fits emails, addresses, account numbers, free-text notes, images, timestamps, and behavioral histories. Maintain a **transformation registry** keyed by field, dataset, category, and test goal.

### 11.1. Strategies

| Data | Strategy to consider | What to verify |
|---|---|---|
| Customer email | Replace with fake addresses under test-reserved domains | No real emails; none routed to internet |
| Phone | Replace with test-designated fake numbers/patterns | Does not collide with reachable real subscribers |
| Shipping address | Synthetic address or generalized region | No rare identifying addresses left |
| Name | Fake names independent of real people | Not leaked in notes/filenames |
| Birth date/age | Convert to age bands if adequate | Exact birthdates not accidentally kept |
| Financial reference | Sandbox-only reference | No real payment credentials |
| Password hash | Omit; provision fresh test accounts | Never reuse production hashes |
| Access/refresh token | Strip/replace with fake nonfunctional tokens | Cannot authenticate back to prod |
| IP/device IDs | Replace/generalize per goal | No stable cross-domain linkage left |
| Geolocation | Synthetic coordinates or coarsened | Real home locations cannot be inferred |
| Free text | Curated synthetic text or deep review | No leftover PII/secrets inside prose |
| File binaries | Synthetic artifacts matching type/size/traits | No metadata/embedded hidden data left |
| Order status | Keep enums/logic when non-sensitive in context | State machines stay intact |
| Timestamps | Group-shift or generate where suitable | Preserves ordering while cutting uniqueness |
| IDs/FKs | Dataset-scoped mapping | Relations intact, mapping unexposed |
| Derived score | Recompute from synthetic or review scope | Never treat scores as harmless |

### 11.2. Omit and replace beat partial masking

If payment tests do not need emails, **drop the email column**. If tests need email validation, generate pattern-valid fake addresses rather than keeping partial real emails with first/last characters visible.

### 11.3. Masking is transformation, not necessarily deletion

Asterisks or UI redaction do not ensure backing JSON, PDF text layers, file metadata, or snapshots lack originals. Validate on the **actual transferred artifact**.

### 11.4. Preserve business validity

Swapping the same customer ID for mismatched values in Orders and Tickets breaks FKs. Keeping original IDs risks joins against public or production data. Use **dataset-scoped deterministic mapping** when joins are truly necessary.

### 11.5. Never make fake data valid in live systems

Fake payment credentials, phones, and API tokens must be crafted so they **cannot charge, authenticate, or contact real people** externally. Avoid random format-valid numbers that could collide with real accounts/phones.

## 12. Pseudonymization and deterministic mapping

### 12.1. Why consistency within one dataset matters

A customer with orders and tickets needs consistent remapping to test joins:

~~~text
Production:
customer_A -> orders_A1, orders_A2 -> ticket_A1

Test dataset:
test_customer_17 -> test_order_37, test_order_38 -> test_ticket_11
~~~

Aliases must be fresh, scoped strictly to that test dataset, and free of original IDs.

### 12.2. Mapping registry

~~~text
mapping_namespace
dataset_run_reference
source_key_reference
synthetic_identifier
transform_version
created_at
expiry_policy_reference
~~~

**Warning:** The table mapping original IDs to test IDs is highly sensitive. Never transfer mappings into test zones without special justification; perform mapping inside the protected source boundary and export aliases only.

### 12.3. Deterministic hashes are not automatic anonymization

Unkeyed hashes of emails/phones are easily brute-forced over small domains. HMAC with protected keys deters guessing, yet outputs remain linkable and require mapping policy controls. **Never claim HMAC removes all personal data protections.**

### 12.4. Domain separation

Org-wide stable pseudonyms let teams join datasets beyond approved scope. Scope aliases per **dataset/purpose/recipient/tenant** to limit linkage.

### 12.5. Referential integrity and uniqueness

Mappings must ensure:
- Same input key within a namespace maps to the same output alias.
- Distinct source entities never collide within the test scope.
- Child table FKs point to matching parent aliases.
- Composite keys and multi-tenant IDs never bleed across boundaries.
- Mappings are validated on the dataset prior to import.

### 12.6. Rotate and delete mappings

Mappings may persist briefly for test reproducibility or corrections, never indefinitely by default. Delete per retention policy while assessing remaining derived aliases/linkage.

## 13. Assessing re-identification risk

### 13.1. Direct vs. quasi-identifiers

- **Direct identifiers:** email, phone, name, official ID.
- **Quasi-identifiers:** combinations of age, ZIP, profession, region, rare timestamps.
- **Sensitive attributes:** health, finance, behaviors, or classified traits.
- **Linkability keys:** stable tokens, hashes, order IDs, device IDs.

Stripping direct identifiers fails when quasi-identifiers still single out a rare individual.

### 13.2. Small subsets can be more sensitive

A tiny slice picked for debugging rare bugs can be trivially matched against public events or internal logs. Never assume "smaller dataset means more anonymous".

### 13.3. Risk assessment framework

~~~text
Inputs:
  data categories and rare combinations
  potential external auxiliary datasets
  linkability across systems
  attacker access and capabilities
  release recipients and environment controls
  possibility of future data enrichment

Outputs:
  residual re-identification risk
  whether additional suppression/generalization needed
  restrictions on permitted use/retention
  review and verification requirements
~~~

This is an evaluation framework, not a formula yielding absolute guarantees.

### 13.4. K-anonymity and its limits

Techniques like k-anonymity help where suitable, yet do not prevent attribute disclosure, background-knowledge attacks, composition, or differencing. Never treat meeting an arbitrary `k` threshold as blanket legal compliance.

### 13.5. Differential privacy where applicable

If releasing statistics to drive synthetic distributions, a Differential Privacy mechanism must specify protection unit, neighboring datasets, sensitivity, contribution bounds, privacy budget, and composition. Adding arbitrary noise is not DP.

### 13.6. Risky outputs via joins

A transformed test dataset could still be joined against production customer lists by privileged developers. Pair transformation with **technical isolation, scoped aliases, policies, and monitoring**.

## 14. Preserving test data consistency

### 14.1. Why not randomize each field independently?

An Order with `shippingMethod=STORE_PICKUP` alongside a mandatory street address may break app logic. A `PaymentRefund` must point to an existing transaction; unlinked random tokens make tests useless.

### 14.2. Integrity rules

| Relationship | Example invariant |
|---|---|
| Order → Customer | Every order links to one valid synthetic customer |
| Order → OrderItems | `orderId` exists; quantities consistent |
| Refund → Payment | Refund points to valid sandbox payment record |
| Ticket → Order | Ticket references valid order alias |
| Partner assignment | Partner matches tenant and state |
| Timestamp lifecycle | `createdAt` not after `completedAt` when forbidden by rules |
| Contact channel | Only testable fake channels |
| Geography | Region/zip/time-zone still support scenarios |
| State machine | No invalid states except negative tests |

### 14.3. Preserve distributions when needed without keeping identities

Load tests may need skew, cardinality, file sizes, or order-item distributions. Generate synthetic graphs from approved summary statistics rather than carrying raw identifiers.

### 14.4. Do not keep exact timestamps unnecessarily

Exact timestamps combined with other fields can identify subjects. When tests only need relative ordering, shift timestamps per entity/group to retain sequence, verifying timezone and business logic still hold.

### 14.5. Referential integrity tests are not privacy tests

A dataset with intact FKs can still leak PII. Conversely, heavily masked data with broken FKs may fail testing needs. Run **independent privacy gates and fidelity gates**.

### 14.6. Nulls, duplicates, and invalid values

Synthetic fixtures should include nulls, missing fields, duplicates, Unicode, boundary lengths, and malformed states as required; never mask out edge cases that hide real bugs.

## 15. Free text, attachments, and unstructured data

### 15.1. Benign-looking field names can hold sensitive data

Fields like `message`, `note`, `description`, `filename`, `exceptionText`, and `comments` routinely store user-entered emails, phones, addresses, passwords, or personal notes.

### 15.2. Regexes are insufficient

Pattern detectors miss proper names, prose addresses, diacritics, encoded payloads, and domain-specific IDs. Do:
- Drop free text completely when unneeded.
- Substitute curated synthetic prose.
- Use multi-method detectors where justified.
- Conduct authorized, scoped human review.
- Validate false-negative rates against realistic test suites.

### 15.3. PDFs and spreadsheets

Files can retain:
- Text layers underneath black boxes.
- Author/title/last-editor metadata.
- Embedded attachments.
- Comments/notes.
- Hidden worksheets/columns.
- Change tracking and revisions.
- Form values and annotations.

A document appearing redacted in preview is not necessarily **redacted in its underlying representation**.

### 15.4. Images, audio, and video

Screenshots may reveal inboxes/emails or license plates; photos hold EXIF GPS; audio/video capture spoken PII. When tests only need sizes/formats, generate synthetic media. When testing multimodal pipelines, review per file type and minimize collection.

### 15.5. Archives

ZIP/TAR archives can contain nested files, hidden artifacts, or sensitive path names. Inspect manifests and formats; cap depth/size against zip bombs. **Unscannable** means insufficient information, never CLEAN.

### 15.6. Keep approved test files minimal

If a real bug triggers only on a malformed PDF, craft a synthetic file reproducing that malformed structure rather than keeping an entire customer contract. If impossible, use a controlled enclave restricted to authorized personnel.

## 16. Credentials, secrets, and authentication material

### 16.1. Never copy production secrets

Copies may inadvertently capture:

- API keys, service credentials, connection strings.
- Access/refresh tokens, sessions, cookies.
- Password hashes and recovery material.
- Certificate private keys.
- OAuth client secrets.
- HMAC/encryption keys.
- Payment provider credentials.
- Messaging platform tokens.
- Unexpired signed download URLs.
- Cloud metadata or bootstrap credentials.

Do not swap only `application.yml` values; secrets hide inside databases, env vars, backups, user preferences, integration configs, and logs.

### 16.2. Production password hashes are unsafe in test

Even without plaintext, production hashes can be brute-forced or replayed against test auth systems, enabling logins with real user passwords. Provision fresh test users with test-only secrets.

### 16.3. Tokens must be nonfunctional

Replace raw tokens with clearly recognizable fake strings outside production issuers and rejected by live providers. Never generate random format-matching strings that could accidentally collide upstream.

### 16.4. Key rotation on exposure

If an active secret accidentally landed in an out-of-scope copy, deleting the file is often insufficient. Evaluate **revoking/rotating**, checking logs/CI/backups, inspecting access history, and running incident response.

### 16.5. Never copy device/auth enrollments

Production MFA enrollments, device tokens, security questions, trusted-device IDs, and magic links should stay out of staging login tests. Build identity fixtures in mock providers or sandbox IdPs.

### 16.6. Avoid logging fake secrets excessively

Fake credentials still need lifecycle cleanup, and logging should stay minimized so raw credential logging habits never bleed into production designs.

## 17. Environment isolation and blocking outbound side effects

### 17.1. Minimum boundaries

~~~mermaid
flowchart LR
    P[("Production source")] --> T["Trusted scoped extraction + transform"]
    T --> G{"Privacy/fidelity gate"}
    G -- "Fail" --> Q["Isolated quarantine"]
    G -- "Pass" --> S[("Private test data store")]
    S --> A["Test applications"]
    A --> M["Mock email/SMS/payment/webhooks"]
    A --> L["Test-only logs/APM"]
    A -. "Denied by egress policy" .-> E["Production/external endpoints"]
~~~

### 17.2. Deny-by-default egress

Even transformed data can trigger side effects. Proactively block:
- Outbound emails/SMS.
- Live payments/refunds/settlements.
- Production webhooks/CRM/ticket creation.
- Live partner API calls.
- Public cloud object sharing/links.
- Unapproved AI/provider endpoints.
- Replication or sync jobs back toward production.

### 17.3. Fake sinks work well

Use local mail catchers, mock HTTP servers, payment sandboxes, synthetic phone channels, and internal queues. Verify configurations ensure **test clients hold only test credentials and URLs**, rather than relying on class names.

### 17.4. Never rely on DNS rewrites alone

DNS overrides can be bypassed via static IPs, proxies, custom libraries, or cached lookups. Combine network egress controls, IAM separation, credential scoping, and end-to-end verification tests.

### 17.5. Disable dangerous schedules and background jobs

After restoring a clone, cron jobs, CDC, billing schedulers, report exports, notification retries, cleanups, or customer syncs may auto-fire. **Disable them before starting app/worker traffic**, review against a job inventory, and re-enable only approved test jobs on fake data.

### 17.6. Never let test call back to production

Test DB credentials must lack production write access; separate test workload identities, queues, object storage, and webhooks. Never share production signing keys that make staging tokens valid in production.

## 18. Database dumps, snapshots, and restoring into test

### 18.1. Recovery backups differ from test copies

A snapshot taken for DR is not automatically cleared for test restores. It can drag in **raw PII, roles, grants, secrets, triggers, service endpoints, and data retention states**.

### 18.2. High-level safe steps

1. Review whether a snapshot is truly needed over synthetic data.
2. Confirm source/target owners and approvals.
3. Prepare an isolated restore zone lacking public ingress/egress.
4. Disable app workers/integrations before restoring.
5. Restore into an encrypted, access-restricted target.
6. Run controlled transformation/sanitization per boundary.
7. Revoke/replace secrets, tokens, permissions, and outbound configs.
8. Validate privacy, schema/fidelity, and effective IAM.
9. Open test access only after gate PASS.
10. Manage restore backups/clones/temp files and cleanup.

**Priority:** Where transforming inside the trusted production zone prior to transfer is feasible, prefer that flow so raw data never reaches the target. If raw data must enter an enclave for transformation, govern the enclave as a **sensitive raw-data zone**, never casual staging.

### 18.3. Snapshots and incremental restores

Full snapshots may require incremental logs/WAL/binlogs for consistency. Those logs also capture mutations, including PII deleted post-snapshot. Govern authorization/retention and cleanup of all recovery artifacts.

### 18.4. Never overlook database grants

A clone carries production roles, `PUBLIC` grants, superuser accounts, extensions, foreign data wrappers, scheduled jobs, or database links. Audit/reconfigure before granting test access.

### 18.5. Database triggers and external links

During import, triggers can call external URLs or remote tables. Enforce network/credential restrictions upfront; do not merely "stop the email worker" while forgetting DB functions and event hooks.

### 18.6. Test restores must not live forever

Test datasets need approved expiry, backups/incrementals inventory, and owners. Never keep raw restores around "in case we need them again".

## 19. Object storage, data lakes, and file-level copies

### 19.1. One copy can have many versions

Object storage may enable versioning, replication, lifecycles, legal holds, thumbnails/previews, or CDNs. Deleting the current object pointer does not automatically delete versions, replicas, and backups.

### 19.2. Metadata is data

Object keys like `customer-email/file-name`, EXIF, tags, user metadata, access logs, and manifests can expose sensitive details. Sanitization must inspect contents, metadata, and ACLs.

### 19.3. Export files

A CSV/XLSX/PDF generated from test data is a downstream copy. Manage:
- File contents and hidden elements.
- Download links and expirations.
- Egress/recipients.
- Retention/cleanup.
- Index/search references.
- Access logs free of sensitive values.

### 19.4. A `/test/` prefix is insufficient

Object path `/test/` is not inherently private. Verify bucket policies, access points, public access blocks, signed URLs, encryption/key policies, and principal permissions.

### 19.5. Shared workspaces

Never drop raw dumps onto issue trackers, chat channels, shared drives, or personal buckets for debugging convenience. Share safe metadata/evidence or use approved secure enclaves.

### 19.6. Small files still carry risk

A tiny file holding one rare customer can be more sensitive than a large aggregate. Volume is not the sole risk measure.

## 20. Streams, CDC, event replay, and message brokers

### 20.1. Never blindly replay production messages

Events holding `shippingAddress`, emails, payment references, or full `CustomerEntity` payloads must not feed an open test broker. They can also trigger live consumers/webhooks.

### 20.2. Sanitized event contract

~~~json
{
  "eventType": "ORDER_STATUS_CHANGED",
  "eventVersion": 2,
  "tenantReference": "DEMO_TENANT_A",
  "orderReference": "DEMO_ORDER_A",
  "newStatus": "IN_DELIVERY"
}
~~~

This is a synthetic payload; consumers need separate test topics/identities. Never republish old events carrying production IDs if idempotency/deduplication stores are shared.

### 20.3. CDC replication is continuous copying

If test consumes a production change stream, fresh raw data flows continuously past initial sanitization. Enforce:
- Ongoing purpose/field approvals.
- Per-event transformation inside trusted boundaries.
- Schema drift gates.
- Policy change handling.
- Outbound test-only destinations.
- Retention and kill switches.
- Deletion/restriction event propagation.

### 20.4. DLQ and retry payloads

Deserialization errors or failed jobs can dump raw events into DLQs, logs, or dashboards. Tests must not inadvertently persist raw payloads in broadly accessible operational systems.

### 20.5. Replay after deletion

Old events can resurrect deleted records if consumers fail to enforce the **current deletion/restriction ledger**. During test restores/replays, reconcile current policies before opening external access.

### 20.6. Consumer side effects

Even sanitized events can mutate real orders if test consumers use production credentials or topics. Isolate **namespaces, accounts, brokers, and networks**, not just payload contents.

## 21. Caches, search indexes, and invisible copies

### 21.1. Caches populate automatically post-import

Test apps reading imported data populate Redis/Caffeine/HTTP caches, query caches, or browser storage. These copies need dedicated retention, deletion, and scoping.

### 21.2. Search indexes

Indexes/keyword/document stores can hold raw free text, snippets, metadata, and embeddings. Deleting staging DBs without purging search indexes leaves PII intact.

### 21.3. Query caches and report caches

Report builders can persist temporary tables or CSVs inside warehouses, object stores, and BI tools. Never treat a test dataset as cleaned while derived outputs stay readable.

### 21.4. Cache keys and logs

Never use real emails/phones/identifiers as cache keys. Key names surface in APMs, metrics, and snapshots. Prefer opaque test references.

### 21.5. Offline client copies

Browsers or mobile test devices can cache data in IndexedDB, service-worker CacheStorage, or local DBs. Clean up where feasible, while recognizing **verification limits on offline/unmanaged devices**.

### 21.6. Real data should not enter performance instrumentation

Load tests need traffic shape profiles and key distributions, not raw customer addresses captured inside request traces. Test logs are copies requiring minimization too.

## 22. CI/CD artifacts and developer workstations

### 22.1. Where copies appear silently

- Repositories and Git history.
- CI workspaces, build caches, test snapshots.
- Unit/integration test logs.
- Screenshots, videos, and browser traces.
- Downloaded SQL dumps.
- Test reports, coverage artifacts, and failure attachments.
- Package/deployment artifacts.
- Container images and layers.
- Temporary files, shell histories.
- IDE local history and developer backups.
- Shared debugger sessions or remote desktops.
- Ticket/issue comments pasting samples.

### 22.2. Should test fixtures be committed to Git?

**Verified synthetic fixtures** may be committed; never commit raw production extracts, test copies of real customer records, keys, or reversible mappings. Run secret scanning and inspect Git history; deleting a file from the working tree leaves history intact.

### 22.3. Runner isolation

CI runners executing untrusted pull requests or forks must not hold the same secrets/data access as protected deployments. Separate runner pools, credentials, network permissions, and artifact scopes; never expose sensitive data to jobs running untrusted code.

### 22.4. Ephemeral does not guarantee safe erasure

A runner destroyed post-job may already have uploaded artifacts, logs, or caches to durable storage. Clean up copies outside the container/process too.

### 22.5. Developer laptops

If business strictly requires a production-derived copy on a personal workstation, evaluate device management, disk encryption, local admin rights, backups, screenshots, filesystem indexing, retention, and deletion verification. Usually a **controlled isolated workspace** is far safer.

### 22.6. Do not print datasets on test failure

When assertions on emails/notes fail, frameworks may print full responses or diffs. Use synthetic test data, bound diagnostics, and keep raw production data out of CI reports.

## 23. Logs, APM, telemetry, and test environment monitoring

### 23.1. A safe pipeline can still leak in observability

Even when the final sanitizer produces a clean dataset, extraction/transformation stages may emit:

- SQL bind parameter logs.
- Debug body logging.
- Exception stack traces.
- Query traces, span attributes.
- APM payload captures.
- Crash dumps or memory snapshots.
- Security/DLP finding excerpts.
- ETL error dumps and DLQ payloads.

**Monitoring providers are also recipients**, needing purpose/field/retention alignment and proper configuration.

### 23.2. Metadata-based evidence

~~~json
{
  "eventType": "TEST_COPY_IMPORT_GATE",
  "copyReference": "DEMO_COPY_01",
  "sourceAssetReference": "DEMO_ORDERS",
  "targetEnvironment": "ISOLATED_QA",
  "transformVersion": "TEST_SANITIZE_V3",
  "decision": "PASS",
  "checkedFieldGroups": 12,
  "secretsDetected": 0,
  "rawPayloadInEvidence": false
}
~~~

Synthetic example. `secretsDetected: 0` shows only that tested detectors found nothing within scope; **it does not prove zero secrets exist beyond detection limits**.

### 23.3. Log activation test

When testing "no raw marker in logs", verify that loggers/collectors are **actually running and receiving a safe canary event**; otherwise negative checks yield false PASSes.

### 23.4. Log retention

Logs often outlive test datasets in separate stores. When cleaning up copies, assess whether logs hold raw data, identifiers, or payloads within deletion/restriction scope.

### 23.5. Never log mappings or transform keys

Logging deterministic token mappings or KMS secrets defeats pseudonymization. Audits need only references, outcomes, and config versions.

## 24. AI/ML, RAG, embeddings, and evaluation copies

### 24.1. AI test datasets take multiple forms

A single test run can spawn:
- Raw/curated prompts.
- Retrieved document chunks.
- Embeddings/vector indexes.
- Agent/tool call requests.
- Model outputs.
- Evaluation labels/annotations.
- Conversation transcripts.
- Cached completions.
- Training/fine-tuning files.
- Provider-side telemetry per configuration.

Deleting an input file does not automatically remove embeddings/traces or model artifacts.

### 24.2. Prefer synthetic evaluation

When verifying tool calling, security boundaries, or structured outputs, craft fake tickets and synthetic marker docs. Avoid pulling thousands of real support conversations simply out of convenience.

### 24.3. Derived data stays linkable

Embeddings derived from sensitive documents are not anonymous by default. Vector stores, metadata filters, and source lineage must maintain matching classification, access control, and deletion propagation.

### 24.4. RAG tenant isolation

A test dataset must never let tenant A retrieve tenant B's docs due to a newly indexed production clone. Enforce synthetic tenants and retrieval authorization **before chunks enter prompts**.

### 24.5. Tool egress and providers

A test agent could wire into live CRM/payment/email APIs. Tool gateways must enforce **test-only credentials, deny-by-default egress, and action/recipient scopes**, never trusting prompts like "do not send real emails" as security controls.

### 24.6. Model evaluation is a separate purpose

Data valid for live support cases is not automatically approved for AI training/evaluation. Before copying, review purpose, provider, retention, data types, and data subject rights in context.

### 24.7. Outputs with synthetic markers still require governance

Even if datasets hold fake customers, prompts/logs can inadvertently pull real secrets from tool configs. Test boundaries and monitor evaluation pipelines.

## 25. Retention and lifecycle of test copies

### 25.1. Copies require owners and review deadlines

~~~text
copy_reference
request_and_purpose_reference
source_asset
target_environment
data_classification
transform_version
created_at
retention_policy_reference
review_due_at
data_owner
environment_owner
backup_and_derived_copy_refs
deletion_status
verification_scope
~~~

Never store original emails/phones inside the metadata registry.

### 25.2. Retention is policy-driven, not one number for all datasets

A synthetic unit-test fixture may stay in Git long-term; a production-derived debug slice needs tight review and short expiry; a forensic/DR artifact carries distinct obligations. **Never pick one global day count** merely for script convenience.

### 25.3. Trigger retention from appropriate events

Possible anchors:
- Test case completion.
- Bug resolution.
- Project closure.
- Approval expiry.
- Dataset supersession.
- End of purpose.
- Security restriction activation.
- Reviewed retention triggers.

Define triggers/versions clearly, and never reset retention clocks on every dataset read.

### 25.4. Intermediate artifacts

Temporary extracts, transform staging, validation temp files, and import snapshots can outlive target datasets on crashes. Cleanup must cover **success, failure, cancellation, timeout, and retry paths**.

### 25.5. Never let immutability break deletion obligations

An immutable backup kept for recovery/preservation cannot immediately drop single records. Enforce access/serving restrictions, backup retention, and restore reconciliation; never claim all bytes vanished when they have not.

### 25.6. Periodic reviews without assuming magic automation

Real systems need scheduled jobs scanning expired copies, orphaned artifacts, and stuck workflows. Lessons require building and operating schedulers; having a `review_due_at` column does not execute cleanup.

## 26. Propagating production deletions/restrictions to test copies

### 26.1. Source deletions can affect copies

Subjects included in production-derived test data may have records/aliases across staging, search, event caches, outputs, and backups. Determine via data maps and policies which copies fall under deletion/restriction scope.

### 26.2. Deletion propagation

~~~mermaid
flowchart TD
    D["Approved delete/restrict trigger"] --> S["Resolve source and subject scope"]
    S --> M["Find derived/test copy lineage"]
    M --> A["Determine active holds and valid retention"]
    A --> R["Restrict raw use / revoke access"]
    R --> E["Delete eligible dataset records or full copy"]
    E --> F["Propagate to caches, indexes, exports and AI assets"]
    F --> B["Backup/restore reconciliation"]
    B --> V["Verify per-target outcomes + report limitations"]
~~~

### 26.3. Pure synthetic copies lack direct subject links

Fully generated synthetic datasets without source records generally do not require subject-level deletion propagation. However, production-derived pseudonyms/tokens can still link; **never exempt without evaluation**.

### 26.4. When one purpose ends while another basis stays

Regression testing use may have to stop even while original evidence stays preserved under a legal hold. Retention and usage authorization are **two independent decisions**.

### 26.5. Legal holds and forensic evidence

Never delete a justified preserved original simply because a test environment copy is disposed of. Separate preserved evidence from temporary working copies; holds do not give all developers raw read access.

### 26.6. Scoped deletion evidence

One may report: source copies, import DBs, object storage, and caches verified; offline browsers or provider backups unverifiable now, handled per approved retention/conditions. Never claim global wipe from a single `SQL DELETE`.

## 27. Backup/restore and copy resurrection

### 27.1. Restoration can bring back old flaws

A snapshot captured before deletions or permission tightenings may hold:
- Raw PII.
- Old privileged roles.
- Active tokens/secrets.
- Public bucket ACLs.
- Live email/webhook endpoints.
- Stale records and search indexes.
- Jobs disabled in current staging.

### 27.2. Recovery gate

~~~mermaid
flowchart LR
    B["Historical snapshot T1"] --> I["Isolated restore"]
    L["Current deletion/restriction/config ledger T2"] --> R["Reconciliation"]
    I --> R
    R --> C["Sanitize / revoke / reset credentials"]
    C --> N["Reapply network/IAM restrictions"]
    N --> V["Privacy, fidelity and egress tests"]
    V --> O["Open controlled test use"]
~~~

### 27.3. Restored metadata does not auto-adopt current policies

Simply restoring an old snapshot and starting the app can resurrect accounts, tokens, deleted records, and live outbound connectors. Apply current approved policies, subject restrictions, and configs prior to opening traffic.

### 27.4. RTO/RPO do not equal privacy compliance

A DR drill hitting target recovery times and consistency can still leak data if restored into the wrong environment. **Availability testing and data protection testing** are separate criterion sets.

### 27.5. Immutable backups and vendor copies

Track backup inventories, retention, restore rights, encryption/key scopes, regions, and delete/hold exceptions. Never promise granular deletion if the backend cannot perform it.

## 28. SQL: illustrative extraction and ID replacement inside a trusted zone

### 28.1. Extract exact approved subset

~~~sql
-- Example: execute only inside the approved trusted extraction zone.
SELECT
    o.order_id,
    o.customer_id,
    o.order_status,
    o.product_group,
    o.created_at
FROM orders o
WHERE o.tenant_id = :approved_tenant_scope
  AND o.created_at >= :approved_start
  AND o.created_at < :approved_end;
~~~

Never export this raw output directly; IDs and exact timestamps remain personal/linkable data.

### 28.2. Narrow-access synthetic ID mapping table

~~~sql
-- Illustrative structure held only in a protected transform zone.
CREATE TABLE test_id_mapping (
    dataset_reference VARCHAR(100) NOT NULL,
    entity_type VARCHAR(50) NOT NULL,
    source_reference VARCHAR(160) NOT NULL,
    synthetic_reference VARCHAR(160) NOT NULL,
    PRIMARY KEY (dataset_reference, entity_type, source_reference),
    UNIQUE (dataset_reference, entity_type, synthetic_reference)
);
~~~

An implementation may generate random synthetic IDs via a trusted service, build consistent mappings at source, and export only `synthetic_reference` to the target. Keep the mapping table out of shared staging.

### 28.3. JOIN after remapping

~~~sql
-- Output table in a trusted transform schema; no raw contacts.
SELECT
    mo.synthetic_reference AS test_order_ref,
    mc.synthetic_reference AS test_customer_ref,
    o.order_status,
    o.product_group
FROM approved_order_subset o
JOIN test_id_mapping mo
  ON mo.dataset_reference = :dataset_ref
 AND mo.entity_type = 'ORDER'
 AND mo.source_reference = o.order_id
JOIN test_id_mapping mc
  ON mc.dataset_reference = :dataset_ref
 AND mc.entity_type = 'CUSTOMER'
 AND mc.source_reference = o.customer_id;
~~~

This snippet assumes `approved_order_subset` was created safely, mappings are complete, and relational columns are authorized. **It is not a complete production pipeline**; real builds need consistent transactions/snapshots, schemas, IAM, transform generation, validation, and cleanup.

### 28.4. Never use direct email hashes as synthetic IDs

Simple unkeyed hashes are trivial to look up or dictionary-match. Hashing alone never guarantees anonymity. Where deterministic pseudonyms are required, use privacy/security-reviewed methods with domain separation and dedicated key management.

### 28.5. Integrity check

~~~sql
-- Test conceptual referential integrity after transformation.
SELECT COUNT(*) AS orphan_orders
FROM test_orders o
LEFT JOIN test_customers c
  ON c.test_customer_ref = o.test_customer_ref
WHERE c.test_customer_ref IS NULL;
~~~

Returning 0 proves only FK consistency under that test, not that sensitive data was stripped.

### 28.6. Testing unknown schema fields

If the source adds `customerIdDocument` or `rawDeviceSecret`, the extraction/transform registry must fail review or hold inside the trusted zone until a field policy exists. Prevent silent auto-exports from wildcard queries.

## 29. Java/Spring Boot-style gated pipeline

### 29.1. Models

~~~java
record CopyRequest(
    String approvedPurposeReference,
    String sourceAssetReference,
    String targetEnvironmentReference,
    String approvalReference
) {}

record CopyAccepted(
    String copyReference,
    String state
) {}

enum CopyGate {
    REJECT, REVIEW_REQUIRED, TRANSFORM_PENDING, VERIFIED
}
~~~

### 29.2. Inputs validated via trusted authority

~~~java
// Conceptual pseudocode: real implementation must provide
// repositories, auth, isolation, transformations and review.
public CopyAccepted scheduleCopy(
        AuthenticatedActor actor,
        CopyRequest request) {

    var permit = dataCopyPolicy.requireApprovedRequest(
        actor,
        request.approvalReference(),
        request.sourceAssetReference(),
        request.targetEnvironmentReference(),
        request.approvedPurposeReference()
    );

    var job = copyRegistry.createScopedJob(
        permit.fields(),
        permit.recordSelector(),
        permit.transformPolicyVersion(),
        permit.expiryReference()
    );

    copyOutbox.enqueue(job.reference());

    return new CopyAccepted(job.reference(), "EXTRACT_PENDING");
}
~~~

### 29.3. Protected transformer

~~~java
public void transformApprovedCopy(CopyJob command) {
    var current = copyRegistry.requireActiveScopedApproval(command.id());

    var source = trustedSource.openApprovedSubset(
        current.sourceScope(),
        current.fieldAllowlist()
    );

    var transformed = sanitizer.transformInProtectedBoundary(
        source,
        current.transformPolicyVersion(),
        current.datasetNamespace()
    );

    var privacy = privacyValidator.check(
        transformed,
        current.fieldPolicy(),
        current.dataCategoryRules()
    );

    var fidelity = fidelityValidator.check(
        transformed,
        current.testContract()
    );

    if (!privacy.passed() || !fidelity.passed()) {
        quarantine.recordRestrictedFailure(
            current.copyReference(), privacy.safeSummary(),
            fidelity.safeSummary());
        return;
    }

    promotionGateway.promoteApprovedArtifact(
        current.targetEnvironment(), transformed.approvedReference());

    copyRegistry.recordGatePassed(current.copyReference());
}
~~~

**Important warning:** This is pseudocode, not runnable code. Returning a transformed object does not prove zero raw temporary copies exist; real apps must engineer resource caps, failure cleanup, immutable artifact refs, transactional outboxes, idempotency, IAM, pre-import revalidation, and raw-free logging.

### 29.4. Verify egress independently

A sanitized dataset may import cleanly yet staging uses a production SMTP key to email real users. **Passing the copy gate does not replace the egress gate.** Test network blocks/fake sinks and audit workload credentials.

### 29.5. Do not mark COMPLETED too early

An `ACCEPTED/PENDING` response means the pipeline is working. Report `VERIFIED` only after transformation, privacy/fidelity checks, target IAM, network/secret resets, and verifiable artifacts all pass.

## 30. Policy-as-code YAML for Test environment copy

~~~yaml
policy_id: TEST_ENVIRONMENT_COPY_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Backups and copies
lesson: Test environment copy
owner: data_platform_owner
approval_state: NEEDS_REVIEW

default:
  data_source_preference: SYNTHETIC
  production_derived_copy: EXCEPTION_ONLY
  unknown_field_action: REJECT_AND_REVIEW
  raw_production_dump_to_developer_laptop: DISALLOWED

request:
  require_named_test_purpose: true
  require_data_owner_approval: true
  require_target_environment_owner: true
  require_field_and_record_allowlist: true
  require_expiry_or_review_reference: true
  require_auditable_request_reference: true

extract:
  trusted_boundary_required: true
  wildcard_field_select: DISALLOWED
  source_scope_validation_required: true
  transform_before_untrusted_target: true

transform:
  registry_reference: TEST_TRANSFORM_REGISTRY_V1
  pseudonym_namespace: PER_DATASET_AND_PURPOSE
  direct_identifiers: OMIT_OR_REPLACE
  secrets_credentials: REMOVE_AND_REPROVISION
  free_text: SYNTHETIC_OR_REVIEWED_TRANSFORM
  files_metadata: REVIEWED_FORMAT_SPECIFIC_SANITIZATION
  require_reidentification_risk_review: true
  require_referential_integrity_tests: true

target:
  allowed_environment_ref: APPROVED_ISOLATED_TEST_ZONES
  test_only_identity_required: true
  production_network_egress: DENIED
  actual_email_sms_payment_calls: DENIED
  private_storage_required: true
  object_public_access: DENIED
  controlled_logs_and_apm: true
  test_only_backup_policy_ref: TEST_COPY_BACKUP_V1

lifecycle:
  purpose_based_retention_policy_ref: TEST_DATA_RETENTION_V1
  copy_and_derivative_inventory_required: true
  source_restriction_reconciliation: true
  cleanup_verification_required: true
  report_unverified_copies: true

gates:
  require_schema_drift_check: true
  require_secret_detection_checks: true
  require_privacy_and_fidelity_checks: true
  require_outbound_effects_test: true
  require_access_boundary_tests: true

audit:
  exclude_raw_personal_values: true
  record_policy_and_transform_versions: true
  record_checked_sinks_and_unverified_gaps: true

review_triggers:
  - NEW_FIELD_OR_DATA_CATEGORY
  - NEW_ENVIRONMENT_OR_REGION
  - NEW_RECIPIENT_OR_PROVIDER
  - NEW_TEST_PURPOSE
  - NEW_OUTBOUND_INTEGRATION
  - TRANSFORM_RULE_CHANGE
  - BACKUP_OR_RETENTION_CHANGE
  - SECURITY_INCIDENT
~~~

**This is an illustrative structure only, not an approved policy or live runner.** References must map to real catalogs and enforcement; never use `NEEDS_REVIEW` as authorization to proceed.

### 30.1. Fail closed on new fields

If schema drift introduces an unknown sensitive field, pause for review before importing rather than passing everything through a generic mapper.

### 30.2. Separate policy decisions from actual outcomes

A YAML saying `egress=DENIED` while the test app retains internet access or production tokens means enforcement is broken. Trust outcomes only with network/IAM tests and evidence.

### 30.3. Policy version and dataset version

Manifests should link source snapshot/version, approved fields, sanitizer version, validator version, target environment, and creation timestamp. Datasets transformed under older rules may need rebuilding/review after policy updates.

## 31. Privacy validation and fidelity validation

### 31.1. Two independent gate groups

**Privacy:** data omits out-of-purpose info, secrets, and disallowed identifiers; resists re-identification per threat model; targets/recipients are authorized.

**Fidelity:** data preserves schemas, relations, business invariants, edge cases, distributions, and performance traits needed for verification.

A dataset failing FK checks might pass privacy yet fail fidelity. A full clone passing every test can catastrophically fail privacy.

### 31.2. Structural checks

- Output schema matches allowlist.
- No unknown columns/properties.
- Sensitive columns omitted/replaced per rule.
- FKs, unique constraints, and composite keys valid.
- No unapproved raw original IDs.
- Timestamps/date shifts consistent.
- Empty/null/negative edge cases included where required.
- Object/file metadata inspected by type.

### 31.3. Sensitive data checks

- Controlled marker scanning.
- Known secret signature checks.
- Direct identifier patterns.
- Free-text sampling and review.
- Nested JSON/archives/files.
- Re-identification/linkage assessments.
- Cross-dataset joinability if within threat scope.

**Negative scans are never absolute proof**; factor in recall, blind spots, and source controls.

### 31.4. Environment checks

- Test identities/roles, zero production credentials.
- Network egress to prod or external providers blocked.
- Fake mail/SMS/payment/webhook sinks active.
- Storage private, ACLs/keys accurate.
- Backups/replicas/CI artifacts governed.
- Logs/APM free of raw data.
- Reverse import to production disallowed.

### 31.5. Performance sample checks

A benchmark dataset may mimic row counts/size distributions while purely generated. Evaluate skew, indexes, compression, query patterns, and representativeness without promising exact anomaly-for-anomaly parity with production.

## 32. Data manifests, provenance, and evidence

### 32.1. Sample manifest

~~~json
{
  "copyReference": "DEMO_COPY_01",
  "sourceAssetReference": "DEMO_ORDER_ASSET",
  "sourceVersionReference": "DEMO_SNAPSHOT_V7",
  "testPurposeReference": "SCHEMA_MIGRATION_TEST",
  "approvedFieldPolicy": "TEST_FIELDS_V2",
  "transformPolicyVersion": "TEST_SANITIZE_V3",
  "targetEnvironment": "ISOLATED_QA",
  "fixtureType": "PRODUCTION_DERIVED_SANITIZED",
  "gateOutcome": "VERIFIED_WITH_SCOPE",
  "dataOwnerApprovalReference": "DEMO_APPROVAL",
  "retentionPolicyReference": "TEST_COPY_RETENTION_V1",
  "observedBoundaries": [
    "trusted_transform_pipeline",
    "isolated_test_db",
    "test_email_sink"
  ],
  "unverifiedCopies": [
    "offline_developer_exports"
  ],
  "rawDataIncludedInManifest": false
}
~~~

Synthetic example. References remain internal data requiring IAM protection.

### 32.2. Manifests must not contain raw datasets

Store record counts, schemas/versions, safe hashes/references, and test outcomes. Never attach full CSVs "for convenience", nor embed secrets/ID mappings.

### 32.3. Content hashes and integrity

Hashes confirm exact artifacts/versions, not anonymity. Predictable file hashes or distinctive datasets can allow confirming presence; protect manifests/references appropriately.

### 32.4. Distinguishing states

| Outcome | Meaning |
|---|---|
| REQUESTED | Request submitted |
| APPROVED_SCOPED | Owner approved scope |
| SYNTHETIC_GENERATING | Generating synthetic data |
| EXTRACTING_PROTECTED | Extracting inside protected boundary |
| TRANSFORM_PENDING | Verdict pending |
| QUARANTINED | Gate failed or outcome unknown |
| VERIFIED_FOR_IMPORT | Privacy/fidelity sufficient for scoped import |
| IMPORTED_RESTRICTED | Imported under controlled access |
| TEST_ACTIVE | In active use per purpose |
| CLEANUP_PENDING | Purpose ended, copies remain |
| VERIFIED_DELETED_WITH_SCOPE | Targets verified within declared scope |
| PARTIAL/UNKNOWN | Some targets unverified; requires follow-up |

### 32.5. Never mark VERIFIED merely because a job exited cleanly

A pipeline exit code of 0 does not prove safe network egress, raw-free logs, or anonymized data. Gates require **positive activation tests, field/record scans, environment checks, and manual reviews** where needed.

## 33. Test matrix for Test environment copy

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | Unit test needing JSON schema only | Synthetic data, no production extract |
| T02 | Copy request missing purpose/owner | Extraction blocked |
| T03 | Request spans more tenants than approved | Rejected or clipped to approved scope |
| T04 | Source adds new PII field | Schema drift gate demands review |
| T05 | Pipeline uses wildcard SELECT | Gate flags out-of-allowlist field |
| T06 | Real email/phone in dataset | Omitted/replaced before target transfer |
| T07 | Password hashes in DB dump | Blocked from import; fresh test identities |
| T08 | Live production OAuth token in config | Removed/revoked/reprovisioned test-only |
| T09 | Stable unkeyed email hash | Risk review; not auto-marked anonymous |
| T10 | IDs/FKs remapped across tables | Valid links, zero source IDs left |
| T11 | Duplicate and null business records | Fidelity tests cover edge cases |
| T12 | Rare geolocation + timestamps | Re-identification risk evaluated |
| T13 | Free text holds non-standard secret | Never passes via single regex alone |
| T14 | PDF has text layer under black box | Sanitization fails if raw remains |
| T15 | XLSX has hidden worksheet | Hidden content detected/handled |
| T16 | Image holds EXIF GPS | Metadata scrubbed or synthetic image used |
| T17 | Archive holds unscannable nested file | UNKNOWN/QUARANTINE, never CLEAN |
| T18 | Test environment has public bucket | Environment gate FAILS |
| T19 | Test email job calls production recipient | Egress gate blocks |
| T20 | Test payment/refund uses live key | Blocked; sandbox keys only |
| T21 | Restored clone carries prod scheduled jobs | Jobs disabled before access |
| T22 | Dev keeps DB snapshot on unmanaged laptop | Copy/access policy blocks or mandates enclave |
| T23 | CI job holds production secret access | Test runner permission FAILS |
| T24 | Test failure report prints response PII | Artifact/log policy FAILS |
| T25 | Event replayed to production topic | Broker/identity/network blocks |
| T26 | CDC stream receives new source field | Per-event transform/schema gate |
| T27 | Search index holds raw notes | Index content included in cleanup scope |
| T28 | Cache/Redis snapshot holds stale data | Owned inventory/retention |
| T29 | RAG embeddings from sensitive source | Copy governance and retrieval scope |
| T30 | AI tool calls live CRM/notifications | Denied outside approved sandbox |
| T31 | Test DB cleanup succeeds yet CSV export stays | Never report global DELETE_VERIFIED |
| T32 | Legal hold on original | Original preserved; working copy still restricted |
| T33 | Pre-deletion snapshot restored | Current restrictions applied before serving |
| T34 | Dataset reaches end of approved purpose | Stop use + clean per lifecycle |
| T35 | Transform job crashes mid-run | Raw temp artifacts isolated/cleaned |
| T36 | Scanner/validator offline | Never emit false PASS |
| T37 | Developer updates golden snapshot for new field | Reviewed before approval |
| T38 | Wrong-tenant test user reads dataset | Denied/properly segmented |
| T39 | Fake test email never actually delivers | Positive assertion confirms fake sink works |
| T40 | Analytics/benchmark needs distribution | Synthetic fidelity verified |
| T41 | Deleted source user keeps alias in staging | Propagation/lifecycle review |
| T42 | One test run spawns multiple artifacts | Registry tracks each downstream copy |
| T43 | Copy uploaded to vendor SaaS | Recipient and retention approvals required |
| T44 | Missing backup/provider deletion evidence | Report DEFERRED/UNKNOWN; no overclaiming |

### 33.1. Do not equate test count with coverage

Forty-plus table scenarios do not guarantee all datasets are safe. Track **which sources, environments, categories, formats, recipients, copy paths, serializers, and software versions** were tested.

### 33.2. Positive tests matter

A system rejecting every import leaks nothing yet breaks testing. Verify synthetic/masked datasets adequately run approved contract, migration, relational, and performance suites.

### 33.3. Source and sink activation tests

If no input records existed, workers never ran, or log collectors were off, seeing "zero markers" means little. Seed synthetic markers, verify pipeline activation, and then inspect outputs.

## 34. Gherkin for safe copy pipelines

~~~gherkin
Feature: Governed copies for test environments

  Scenario: Unit tests use synthetic data by default
    Given a developer requests data for order contract tests
    When the request is evaluated
    Then synthetic fixtures are selected
    And no production data is extracted

  Scenario: Unknown source field cannot silently cross boundary
    Given the approved output schema contains orderId and orderStatus
    And source schema introduces customerSecretNote
    When production-derived extraction runs
    Then the new field requires review
    And no unapproved field is sent to staging

  Scenario: Raw contact is transformed before sandbox import
    Given a controlled source fixture has a synthetic raw contact marker
    When the approved transformation pipeline runs
    Then the target dataset contains only approved fake contact values
    And the raw marker never reaches target staging artifacts

  Scenario: Foreign keys remain valid after remapping
    Given synthetic orders reference a synthetic customer
    When the transformed dataset is imported
    Then foreign key relationships remain valid
    And original production identifiers are absent

  Scenario: Unscannable attachment does not become approved
    Given a nested archive exceeds approved inspection limits
    When privacy validation cannot inspect its content
    Then the artifact is quarantined or rejected
    And it is not reported as fully sanitized

  Scenario: Real email delivery is blocked from staging
    Given a staging notification worker has an approved synthetic message
    When the worker tries to reach a real external SMTP endpoint
    Then the environment egress policy blocks delivery
    And the controlled test mailbox receives only test messages

  Scenario: Test import cannot reuse production credentials
    Given a source snapshot contains a live integration credential
    When the sanitized copy is prepared
    Then the credential is removed or replaced
    And the test workload cannot authenticate to production

  Scenario: Restored snapshot cannot revive restricted data
    Given a source record was restricted after snapshot time
    When the old snapshot is restored in an isolated test environment
    Then current restrictions are reconciled
    Before the copied dataset becomes available to test users

  Scenario: Cleanup includes secondary artifacts
    Given a test dataset created query caches and CI reports
    When the approved test purpose ends
    Then eligible copies are cleaned according to policy
    And unverified destinations are explicitly reported
~~~

### 34.1. Gherkin is specification, not runtime proof

Bind steps to real extractors, validators, IAM, network egress proxies, object storage, DBs, logs, and deletion orchestrators. A committed Gherkin file does not prove privacy controls work.

### 34.2. Lock permissions before seeding data

Negative outbound tests must execute in controlled sandboxes using fake contacts/credentials—never try emailing real addresses on the internet just to "prove it gets blocked".

## 35. Test harness and CI privacy gates

### 35.1. Testing layers

~~~mermaid
flowchart TD
    A["Pull request / pipeline version"] --> B["Schema and data-classification diff"]
    B --> C["Transform unit tests with synthetic fixtures"]
    C --> D["Privacy scans + referential-integrity checks"]
    D --> E["Isolated import integration tests"]
    E --> F["IAM + egress + secret absence tests"]
    F --> G["Logs/artifacts/copy inventory tests"]
    G --> H{"High-risk gate passed?"}
    H -- "No" --> I["Block promotion + quarantine"]
    H -- "Yes" --> J["Controlled test usage"]
    J --> K["Expiry/cleanup/restore regression tests"]
~~~

### 35.2. Unit tests for sanitizers

Use synthetic fixtures containing:
- Direct identifier patterns.
- Nested JSON.
- Unicode and multiline free text.
- Malformed/unsupported files.
- Missing/new columns.
- Mapping collisions.
- Orphan FKs.
- Nulls/empties/duplicates.
- File metadata and hidden content.
- Secret markers.

Expected outcomes must come from **independent policies/fixtures**, not computed by the sanitizer under test.

### 35.3. Integration tests observe exact boundaries

Capture real payloads between the trusted transform service and test storage to guarantee zero source markers/forbidden fields cross. Test logs, object metadata, archives, and APMs in scope—not just SQL tables.

### 35.4. Sandbox network tests

Have test workloads call a fake external endpoint and verify:
- Fake test sinks succeed.
- Production destinations are blocked.
- DNS/proxy/IP bypass vectors in threat model are handled.
- Zero live credentials present.
- Safe logs emitted.

Never assert solely on `ENV=TEST`.

### 35.5. Mutation testing to verify gate strength

Inside synthetic sandboxes, intentionally try:
- Removing one field's sanitizer.
- Adding an out-of-allowlist column.
- Enabling a fake production webhook URL.
- Opening a public ACL on the test bucket.
- Giving workers excessive permissions.
- Logging a raw marker in test reports.

If the suite still passes, enforcement or sink visibility is missing. Never disable controls on live production data.

### 35.6. Test retries and partial failures

Pipelines can fail post-extract before transform, or post-transform before target cleanup. Assert **isolated temp artifacts, idempotent retries, no double imports, and accurate audit states**.

### 35.7. Never auto-update snapshots on schema changes

A test failing because a response gained a new PII field must never be "fixed" by overwriting unreviewed golden files. Schema evolution must trigger data classification and necessity reassessment.

## 36. Metrics, coverage, and operational evidence

| Metric | Meaning |
|---|---|
| Synthetic-first adoption | Share of testing needs satisfied synthetically |
| Production-derived copy requests | Volume and exception justifications |
| Approved vs. rejected copies | Decisions by data category/purpose |
| Fields/rows extracted vs. needed | Minimization efficiency |
| Unknown field drift | Columns/fields lacking transform policy |
| Direct identifier findings | Detections inside transformed datasets |
| Secret/credential findings | Live credential sightings in test copies |
| Re-identification risk reviews | Assessments of rare/linkable records |
| Referential integrity pass rate | Datasets still usable for tests |
| Actual outbound blocked attempts | Real prod/external side effects prevented |
| IAM boundary violations | Wrong-tenant/unauthorized access |
| Raw markers in logs/artifacts | Secondary copying bugs |
| Orphan temp artifact count | Unregistered/ownerless artifacts |
| Retention review backlog | Datasets past review/cleanup deadlines |
| Verified deletion coverage | Verified destinations/copies |
| Backup restore reconciliation | Whether old snapshots re-serve data |
| Provider/recipient exceptions | Unreviewed external test-copy recipients |
| Unverified sinks | Gaps lacking evidence |
| User/owner appeal outcomes | Policy impact on test workflows |

### 36.1. Denominator for coverage

A metric like "zero PII found across 100% of 20 scanned files" covers only **those 20 files, formats, and executed scanners**. Never extrapolate safety to all staging, CI, and developer machines.

### 36.2. Evidence maturity tiers

Separate:
- **Policy declared:** requirements documented.
- **Implementation configured:** code/IAM/networking provisioned.
- **Execution observed:** real tests ran with active collectors.
- **Outcome verified:** behavior and fields empirically verified.
- **Residual gaps:** unobservable areas or technical constraints.

### 36.3. Scoped results

~~~json
{
  "copyReference": "DEMO_COPY_01",
  "policyVersion": "TEST_ENVIRONMENT_COPY_V1",
  "transformVersion": "TEST_SANITIZE_V3",
  "result": "VERIFIED_WITH_SCOPE",
  "checkedTargets": [
    "isolated_test_database",
    "test_object_bucket",
    "test_mail_sink",
    "ci_artifacts"
  ],
  "unverifiedTargets": [
    "offline_developer_device"
  ],
  "rawProductionDataInEvidence": false
}
~~~

Never report global `COMPLETED_GLOBAL` while unverified targets remain.

### 36.4. Never rely on a single metric

A dataset stripped of all emails can still hold raw street addresses or identifying rare-event combinations. A transform with intact FKs may carry live password hashes. Reports require **multiple metrics reviewed by accountable owners**.

## 37. Operational runbook for a copy request

### 37.1. Before execution

1. Define what tests need and why synthetic data falls short.
2. List sources, field/record categories, and data owners.
3. Choose minimal extraction scope, target, and authorized principals.
4. Review legal/privacy/security/contractual conditions in context.
5. Define transformation registry rules and fidelity constraints.
6. Identify credentials, webhooks, jobs, and egress risks.
7. Provision isolated target, IAM, encryption, and fake sinks.
8. Define expiry, temp artifact cleanup, and restore controls.
9. Approve manifest/policy version before extracting.

### 37.2. During execution

1. Start with a scoped extractor inside the trusted boundary.
2. Transform under the exact policy version before leaving for target.
3. Keep source-to-test ID mappings inside protected storage.
4. Scan/validate field sets, free text, files, and metadata.
5. Verify FKs/business invariants and needed distributions.
6. On fail/UNKNOWN, quarantine rather than tentatively importing.
7. Import approved outputs into a tightly permissioned environment.
8. Replace production credentials and disable real integrations.
9. Verify network egress, test identities, and fake sinks.
10. Record safe states/evidence without logging raw datasets.

### 37.3. Upon completion

1. Stop jobs/consumers able to spawn further copies.
2. Remove eligible datasets, temporary extraction artifacts, and working copies.
3. Revoke test download links, credentials, and grants.
4. Invalidate caches, search indexes, and AI/vector stores in scope.
5. Clean up CI artifacts and notebook/report outputs per lifecycle.
6. Reconcile backup/restore policies and legal holds.
7. Verify per-target outcomes; retry/escalate incidents on failed targets.
8. Preserve minimal audit evidence and document unverified gaps.

### 37.4. Urgent production debugging exceptions

If a critical incident requires reproducing on distinctive real data, use a **controlled enclave, scoped approval, temporary access, and an approved sanitized subset**. Emergencies never grant blanket permission to download full production dumps or paste data into chats.

## 38. Incident response when production data appears in test

### 38.1. Signals

- Scanner detects production emails/phones/secrets in staging.
- CI logs contain raw PII/credentials.
- Real emails/SMS sent from test.
- Test job queries production API/DB.
- Public test bucket holds a dump.
- Lost developer laptop held an unapproved dataset.
- AI provider received raw prompts from a test dataset.
- Old snapshot restore exposes previously deleted records.

### 38.2. High-level workflow

1. Identify **asset, category, environment, authorized users, timeframe, and recipients**.
2. Block/limit further access and outbound effects immediately where feasible.
3. Revoke public links/credentials; assess rotating active secrets.
4. Preserve proper evidence without multiplying raw PII inside tickets.
5. Investigate sources, extracts, transforms, CI logs, vendors, backups, and downstream copies.
6. Evaluate notification/incident duties per policy and applicable terms.
7. Clean/restrict copies, testing restore reconciliation as needed.
8. Identify root causes: schema drift, approval gaps, sanitization flaws, bad IAM, stale configs.
9. Add regression tests and validate control effectiveness.
10. Report **confirmed exposure, prevented attempts, unknowns, and residual risks**.

### 38.3. Do not treat "file deleted" as case closed

If data was downloaded, emailed, committed to Git history, or saved in CI artifacts, deleting a staging file leaves those copies intact. Inventory and verify per target.

### 38.4. Secret exposure requires its own response

If a live production token leaked, sanitizing the file does not invalidate the token. Revoke/rotate and audit usage logs per authority, without pasting secrets into incident reports.

## 39. Case study: copying the Order Platform to QA

### 39.1. Context

A QA team needs to test schema upgrades across Orders, Payments, Customer Support, and Search. Production holds millions of multi-tenant orders, emails, phones, addresses, payment references, and free text.

### 39.2. Initial flawed approach

- DBA restores the entire production DB to broadly accessible staging.
- Staging app retains the live production SMTP token.
- Order IDs and emails remain unmodified to keep FKs intact.
- Support notes retain phones/addresses bypassing transformers.
- Object attachments and PDF metadata keep real people.
- CI reports dump full raw JSON on validation failures.
- AI Assistant indexes all tickets into a vector store.
- S3 test bucket carries public read permissions.
- Datasets stay past project end with no owner/expiry.
- Restoring old snapshots resurrects deleted records.

### 39.3. Separating true needs

| Test | Data needed | Approach |
|---|---|---|
| Schema migration | Relations, constraints, null patterns | Synthetic relational graph + narrowly scoped sanitized sample if needed |
| Query performance | Size, skew, cardinality | Generated scale/distributions, zero raw PII |
| Payment behavior | State transitions, test tokens | Provider sandbox |
| Email notifications | Templates, send-once semantics | Fake inbox and email identities |
| Search | Query shapes, analyzer behavior | Synthetic names/notes and Unicode |
| Attachments | Formats, sizes, malformed cases | Synthetic PDFs/images |
| AI support | Retrieval, tool authorization | Synthetic tickets/docs across tenants |
| DR restore | Recovery workflow | Isolated restore with privacy gate |

### 39.4. Target architecture

~~~mermaid
flowchart TD
    A["Approved QA migration request"] --> B["Synthetic first + scope decision"]
    B --> C["Generate graph + curated edge cases"]
    B --> D["Rare approved subset if justified"]
    D --> E["Trusted-boundary transform"]
    C --> F["Privacy/fidelity gate"]
    E --> F
    F --> G["Isolated test DB + object store"]
    G --> H["Test-only credentials and egress denial"]
    H --> I["QA migration/search/AI tests"]
    I --> J["Artifacts inventory + expiry"]
    J --> K["Delete/restrict/reconcile and verify"]
~~~

### 39.5. Key design points

- Preserve **schemas, order-status distributions, and FK structures** without preserving raw emails/phones.
- Use opaque dataset-scoped IDs, keeping mappings strictly inside the trusted zone.
- Avoid stable aliases shared across all QA datasets when unneeded.
- Swap user identities, secrets, and integration credentials before starting apps.
- Prevent production CDC streams from feeding raw fields post-sanitization.
- Assign owners to all QA artifacts: logs, CI, search, caches, AI, and exports.
- Reconcile current deletion ledgers before serving test restores.

### 39.6. Verifiable success criteria

- Migration/functional test cases execute cleanly.
- Zero raw synthetic controlled markers found in approved targets.
- Field allowlists and data quality checks pass.
- Network tests confirm production outbound destinations are blocked.
- Test-only emails land solely in fake sinks.
- Zero production secrets in effective runtime.
- Cleanup records per-target deletion outcomes.
- Unknown backup/offline copies logged and governed by lifecycle.

### 39.7. Never assume green QA means everything is safe

A passing integration suite on one dataset does not prove all QA artifacts, vendors, and laptops are clean. Report coverage by **data asset/field/recipient/environment/format**.

## 40. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Tests need real data to "look like production" | Unneeded full clones | Synthetic-first assessment |
| Using full DB dump for single-record bug | Huge blast radius | Minimal scoped subset |
| Downloading raw to laptop then masking | Raw crossed boundary | Transform inside trusted zone |
| Masked email means anonymized | Re-identification remains | Risk-based reviews |
| Unkeyed, stable email hash | Brute-forcing/cross-joins | Scoped pseudonymization |
| Keeping full original IDs for FKs | Linkability | Dataset-specific mapping |
| Fake emails while calling live SMTP | Real side effects | Test sinks + egress deny |
| Changing only app passwords | DB/backup secrets persist | Credential inventory |
| Restoring then disabling schedulers later | Jobs already fired | Isolate/disable before traffic |
| Path `/test/` assumed private | Public ACL stays open | Effective IAM tests |
| Sanitizer unaware of new field | Raw column leaks | Schema drift fail gates |
| Regex finds zero PII means CLEAN | False negatives | Multi-format checks |
| Scanning only visible PDF text | Hidden metadata/text layers | Format-aware sanitization |
| Arbitrary k-anonymity is a guarantee | Inference risks persist | Contextual threat assessments |
| BI aggregates assumed anonymous | Small-group inference | Disclosure reviews |
| Test datasets reusable forever | Purpose creep/over-retention | Retention/owners |
| Cleaning DB while forgetting logs/artifacts | Secondary copies persist | Copy lineage |
| Deleting object pointer erases versions | Backups/replicas persist | Backend-aware lifecycles |
| PII-free AI output means safe prompt | Provider received raw | Context/tool gates |
| Snapshot restored without reconciliation | Deleted data resurrects | Current restriction ledgers |
| CI fake sink test passes while sink inactive | False confidence | Activation checks |
| Privacy passes yet FKs break | Unusable dataset | Fidelity gate |
| Fidelity passes yet secrets remain | Exposure | Independent privacy gate |
| Approval via chat without scope | Untraceable/unversioned | Approved manifests |
| Audits log raw data as proof | Audit becomes PII store | Safe evidence |
| Small copy file assumed harmless | Identifying rare records | Risk classification |
| Test runners hold prod access | Supply-chain/PR risk | Isolate runner identities |
| Unknown copy location treated as deleted | Overclaimed deletion | Explicit UNKNOWN |
| Test admins granted raw access | Purpose/least-privilege violation | Scoped roles |
| Using staging restores for training | Unreviewed secondary purpose | Purpose approvals |
| Uploading test artifacts to vendors | Unreviewed new recipients | Sharing/protection reviews |

## 41. Hands-on exercise

**Problem:** A team must test migrations on Orders, Customers, and Tickets. They propose restoring the entire production database to staging so tests have plenty of data. The system includes object attachments, Kafka, Redis, Elasticsearch, AI Support, and Notifications.

### 41.1. Tasks

1. State the exact migration goal and identify which data types are genuinely needed.
2. Propose a synthetic-first approach preserving Orders–Customers–Tickets relationships.
3. Build a field necessity matrix and classified data inventory.
4. Identify narrow cases that might justify an approved production-derived subset.
5. Design dataset-stable ID mappings that do not link back to production.
6. Select replacement strategies for emails/phones/addresses/notes/payment references.
7. Preserve FKs, unique constraints, timestamps, and state machines.
8. List secrets, jobs, hooks, and outbound connectors to disable/replace.
9. Design the source-side transform pipeline and privacy/fidelity gates.
10. Test public ACLs, IAM, and egress prior to opening staging.
11. Inventory caches, search, AI, Kafka, attachments, logs, and CI outputs.
12. Design deletion/retention and restore reconciliation.
13. Write negative/positive tests and scoped evidence.
14. Draft an incident plan if staging ever sent real emails.
15. Explain the limitations of a "no direct identifiers found" result.

### 41.2. Solution sketch

~~~text
Purpose: migration compatibility + query performance
Default source: generated synthetic relational graph
Approved exception: narrowly scoped structure-preserving sample
Source transform: protected zone, no raw dump to developer laptop
Identifiers: dataset-scoped remapping; source mapping stays protected
Contact/credentials: omit or replace with nonfunctional values
Target: isolated QA; no live payment/email/webhook/CRM egress
Validation: field/schema/secret/privacy + FK/fidelity + egress
Use: assigned QA workloads only; no secondary AI training purpose
Lifecycle: owner, review trigger, cleanup of DB/objects/indexes/logs
Restore: reconcile current deletions/restrictions before use
Evidence: targets checked, versions, unknown copies and gaps
~~~

### 41.3. Acceptance criteria

- Supports genuinely required test scenarios.
- Carries no raw production data without proven necessity/approval.
- Transforms data before untrusted boundaries.
- Produces zero live production integration side effects.
- Blocks unknown source fields from slipping through pipelines.
- Conducts re-identification reviews when derived data stays linkable.
- Captures retention and per-copy deletion evidence.
- Separates verified, partial, and unknown outcomes.

## 42. Test environment copy implementation checklist

- [ ] Specific test purpose defined with an owner.
- [ ] Synthetic fixtures prioritized and assessed before production-derived data.
- [ ] Approvals documented for exceptions requiring real source data.
- [ ] Data inventory covers DBs, files, logs, caches, events, AI, and backups.
- [ ] Every field/record/tenant has necessity, category, and transformation rules.
- [ ] Wildcard exports/`SELECT *` disallowed outside review.
- [ ] Unknown schema fields blocked or routed to review.
- [ ] Transformations run inside trusted boundaries prior to untrusted targets.
- [ ] Raw temp dumps access-restricted and cleaned on all failure paths.
- [ ] Direct identifiers omitted/replaced when unneeded.
- [ ] Deterministic aliases scoped per dataset/purpose.
- [ ] Original-to-test ID mappings kept out of broad staging access.
- [ ] Hashes/pseudonyms never assumed anonymous automatically.
- [ ] Rare/quasi-identifier combinations risk-assessed.
- [ ] Free text replaced synthetically or reviewed.
- [ ] PDFs/XLSX/ZIP/images and hidden metadata format-checked.
- [ ] Production credentials/tokens/password hashes/keys excluded from usable import.
- [ ] Fresh test accounts and test-only keys provisioned.
- [ ] Egress to production and external providers blocked.
- [ ] Email/SMS/payment/webhooks routed to sandboxes/fake sinks.
- [ ] Jobs, schedulers, CDC, webhook listeners, and retries reviewed before starting.
- [ ] Target DBs/objects enforce IAM, encryption, and network isolation.
- [ ] CI runners stripped of unneeded production privileges.
- [ ] Git histories/snapshots/test reports hold zero real raw data.
- [ ] Independent privacy gates and fidelity gates enforced.
- [ ] FK/unique/state invariants verified post-remapping.
- [ ] Log/APM collectors and fake egress sinks pass activation checks.
- [ ] Data manifests, policy/transform versions, and approved recipients recorded.
- [ ] Datasets carry retention/review owners, never kept indefinitely.
- [ ] Artifacts across caches/search/events/AI/indexes/CI separately governed.
- [ ] Delete/restrict requests trace lineage and per-target outcomes.
- [ ] Legal holds properly scoped; no casual raw access granted.
- [ ] Snapshot restores reconcile current restrictions and credential configs.
- [ ] Mutation and error/failure paths tested synthetically.
- [ ] Metrics report field/sink/environment coverage with denominators.
- [ ] Residual risks and offline/unverified copies explicitly reported.
- [ ] Incident runbooks ready for data or secret exposure.
- [ ] Never equate "scanner found nothing" with absolute anonymity.

## 43. Summary

A **test environment copy** is an act of copy creation and secondary processing, not merely a backup/restore technical command. It introduces **new storage environments, new recipients, new access paths, secret exposure, and secondary copies**, even when production itself is well-defended.

Key takeaways:

1. **Synthetic-first:** use real source data only with proven necessity and scoped approval.
2. **Transform before transfer:** stop raw data from crossing into dev/test/CI; never leave developers to sanitize downloaded dumps.
3. **Minimize fields, rows, tenants, time, and relationships:** do not copy everything just because schemas link tables.
4. **Pseudonymization is not anonymization:** stable IDs, quasi-identifiers, rare records, and derived features stay linkable.
5. **Preserve fidelity while cutting exposure:** enforce test integrity/distributions and privacy through two independent gates.
6. **Eliminate production secrets and side effects:** test-only identities, egress denial, fake email/SMS/payment/webhooks, and disabled background jobs.
7. **Govern every copy:** DB restores, object versions, caches, search, Kafka/DLQs, logs/APM, CI, AI/RAG, backups, and offline devices.
8. **Owned lifecycles:** datasets and artifacts need purposes, retention, cleanup, deletion propagation, and restore reconciliation.
9. **Scoped reporting:** passing scans or `SQL DELETE`s never prove total anonymity or global erasure everywhere.
10. **Enforce policies in practice:** approvals/YAML never replace IAM, networking, code, negative tests, and boundary verification.

**Remember:** Before copying a test environment, answer **"why synthetic data falls short, which exact data is truly needed, who has access, where transforms are verified, what blocks real-world side effects, and how copies disappear or become restricted once the purpose ends?"**. A sound pipeline establishes **necessity, isolation, validation, retention, and verification** together, rather than merely cloning databases.
