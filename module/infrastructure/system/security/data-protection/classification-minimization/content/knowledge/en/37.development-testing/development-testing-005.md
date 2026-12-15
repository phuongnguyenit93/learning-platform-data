# Test fixture classification – Classifying test data by provenance, content, and risk

**Test fixture classification** is the process of determining what **data category, sensitivity level, real-data origin, linkability/re-identifiability, permitted environments and purposes, authorized recipients, retention duration, and disposal requirements** apply to data used to prepare, execute, and verify a test. A fixture may be a few values in a unit test, sample JSON for REST/gRPC, image/PDF files, SQL seed records, Kafka messages, database snapshots, or datasets used to evaluate AI.

**A fixture does not become safe merely by residing inside a test directory.** A production copy named `customers-test.csv` can still contain emails, addresses, identity records, and secrets. A file whose names were replaced with fake values while retaining birth dates, postal codes, transaction histories, and stable identifiers can still allow linkage for re-identification. Conversely, a fixture generated purely via synthetic rules and verified not to collide with real data can be used more broadly within approved scope.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **Development and testing** chapter, this lesson connects **data inventory, classification/labeling, purpose/recipient minimization, masking, collection limitation, retention, deletion, logs, backups, and test data across the entire lifecycle**. The goal is building an end-to-end workflow from **fixture request → data source → transformation/generation → classification and approval → scoped use → revocation/deletion and verification**, rather than merely naming a file or writing a single comment line.

> **Core principle:** **Classify by content and lineage, not by environment or file extension.** "Synthetic", "masked", and "anonymous" are distinct claims; never auto-downgrade a label because a data generation algorithm, hash, or encryption was used. Whenever source provenance or transformation cannot be verified, retain **conservative protection and `REVIEW_REQUIRED` status**, never defaulting to `PUBLIC` just to keep CI running smoothly.

## 1. What is a test fixture and where does it appear?

A **test fixture** is a set of conditions or data prepared so a test can run and compare expected outcomes. It encompasses **inputs, expected outputs, prerequisite state, and intermediate artifacts**.

| Fixture form | Example | Derived data paths |
| --- | --- | --- |
| **Unit-test literal** | Fake `CustomerRef`, status enum, synthetic email | Source code, Git history, CI logs. |
| **JSON/REST fixture** | Request/response snapshot in `test/resources` | Repository, test reports, snapshots. |
| **SQL seed** | `INSERT` multiple records into test DB | Migration/seed scripts, DB containers, dumps. |
| **WireMock/HTTP recording** | Body/headers from upstream calls | Fixture files, mock servers, debug logs. |
| **Kafka/message fixture** | Events before/after serialization and DLQ samples | Broker, schema registry, artifacts. |
| **UI screenshot/video** | Account page snapshot for visual regression | Image store, CI attachments, bug trackers. |
| **Document/PDF/image** | Fake contract/ID document to test OCR | Object storage, thumbnails, OCR results. |
| **Database snapshot/restore** | QA clone from production/replica | Storage volumes, backup chains, temp exports. |
| **ML/AI evaluation set** | Prompts, expected summaries, retrieved chunks | Model providers, vector stores, traces, benchmarks. |
| **Performance/load data** | Millions of synthetic transactions | Batch generators, load test logs, metrics. |
| **Security test canary** | Inert fake token values | Logs, alerts, test reports, and collectors. |

### Fixtures are data assets, not just source files

A test can generate data in **RAM, local databases, Docker volumes, CI artifacts, cloud buckets, or SaaS sandboxes**. Classification must account for copies persisting after test execution, not only original files in Git.

### Initial questions to ask

What behavior does the fixture **verify**, can it be replaced with synthetic data, is it derived from real data, how many records/fields does it have, does it contain secrets or linkable identifiers, and after the test runs which consumers/copies still hold it?

## 2. Why does test data need separate classification?

Development/test environments often involve **many developers, package dependencies, cloud runners, CI logs, screenshots, shared artifacts, demo links, and third-party testing tools**. Their permissions/retention typically differ from production.

| Misconception | Consequence |
| --- | --- |
| "QA is not production so it is less sensitive" | Raw production copies get shared with far too many people. |
| "Name changed to Test User so it is anonymous" | Quasi-identifiers and stable IDs still retain traces of real people. |
| "Email is hashed so it is safe" | Emails have a small search space; hashes can be matched/dictionary-probed. |
| "The test only runs for one minute" | Data can remain in container volumes, object versions, logs, and artifacts much longer. |
| "Sample responses are fake data" | Real recordings from HAR/WireMock can contain tokens/PII. |
| "The fixture is small so risk is low" | Even a single secret or ID document warrants protection. |
| "Data is in a private repo" | It still gets cloned, cached, forked, exported, or pasted into public issues. |
| "Test backup is encrypted" | Anyone holding the key/restore permissions still accesses plaintext. |

**Proper classification helps both security and test quality:** test authors understand which data structures require realism, which data can be synthesized fresh, which attributes require transformation, and why tests should not demand an entire production database.

## 3. Distinguishing synthetic, fake, masked, pseudonymized, and anonymized

These terms are often used interchangeably, yet carry distinct meanings.

| Type | Practical definition | Classification note |
| --- | --- | --- |
| **Handcrafted synthetic** | Author-created records/values not taken from real people | Can be low-risk if no secrets/real info are accidentally embedded. |
| **Rule-generated fake** | Generator using schemas/rules to create names/phones/addresses | Must check collisions with live channels and accidental sensitive values. |
| **Statistically synthetic** | Data generated matching distributions/correlations of a source set | Requires assessing memorization, membership, and re-identification risks. |
| **Masked copy** | Certain fields of source data replaced/obscured | Unmasked fields, joins, history, and free text may remain sensitive. |
| **Pseudonymized copy** | Identifiers swapped for tokens/refs, re-linkable via mapping or auxiliary data | Typically still requires protection as personally linkable data. |
| **Anonymized output** | Evaluated as non-identifiable given context and reasonable risk | Requires rigorous evaluation; never claim merely for deleting names. |
| **Production-derived subset** | Selected rows/columns from production | Remains real source data until fully transformed/evaluated. |
| **Recorded traffic** | HAR, request/response, mock recordings from live flows | May contain tokens, headers, device IDs, and raw payloads. |
| **Canary** | Fake value designed to detect leaks | Must be guaranteed inert in real systems. |

### Synthetic does not equal anonymous in all cases

If a generative model memorized or nearly verbatim copied rare records from a real source, outputs carry risk. A generator creating emails with real domains can accidentally collide with an existing person's address; sending test emails/SMS to such addresses causes impact.

### Masking does not automatically remove a label

A production-derived dataset with `contactEmail` replaced while preserving **postcode, date of birth, appointment time, rare orders, and stable `customerRef`** may remain identifiable. Check **direct identifiers, quasi-identifiers, free text, media metadata, cross-table joins, and external linkage**, not just one column.

## 4. Two classification dimensions: content and provenance assurance

To make fixture decisions, avoid relying on a single `isSynthetic` flag. Separate **content sensitivity** from **data-creation provenance/assurance**.

### Dimension A – Content classification

For example, an internal taxonomy might have **PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED**, supplemented by data categories **CONTACT, IDENTITY, LOCATION, PAYMENT, AUTH_SECRET, FREE_TEXT, LINKABLE_IDENTIFIER** and purpose/tenant/region/record-class constraints. These levels are **illustrative only**, not replacements for real policy.

### Dimension B – Source and transformation assurance

| Provenance state | Meaning | Usage condition |
| --- | --- | --- |
| **VERIFIED_SYNTHETIC** | No production lineage; generator/inputs reviewed | Usable per policy matching test/recipient. |
| **SYNTHETIC_UNVERIFIED** | Claimed synthetic but lacks source/verification | Restrict sharing until reviewed. |
| **CONTROLLED_PRODUCTION_DERIVED** | Real source, clear transformation/evidence/owner | Only approved environments/permissions/purposes. |
| **RAW_PRODUCTION** | Contains unprocessed plaintext/fields from real sources | Not for default dev/CI; protect at source level. |
| **RECORDED_UNREVIEWED** | Recorded traffic/fixture not yet scrubbed/scanned | Quarantine; do not commit/publish. |
| **PROVENANCE_UNKNOWN** | Unknown creator or origin | Retain conservative protection, `REVIEW_REQUIRED`. |

**Do not infer `VERIFIED_SYNTHETIC` means `PUBLIC`.** A synthetic fixture containing test secrets for a sandbox, internal API paths, or security scenarios may still need access limits if values are usable or reveal system structure. Conversely, a completely fake syntax sample may be suitable for publication after review.

## 5. Proposed fixture classification matrix

Within this lesson's scope, **handling tiers** illustrate decisions for use in development/testing. This is not a universal standard or replacement for source classification.

| Illustrative tier | Data | Suggested allowed use | Conditions |
| --- | --- | --- | --- |
| **T0 – Safe synthetic** | Handcrafted values, no real channels/info | Unit tests, source control, CI, demo docs | No active credentials, real PII, colliding real IDs, or production copies. |
| **T1 – Controlled synthetic** | Fake yet realistic linkability/security scenarios | Approved tests, restricted test suites | Clear generator/rules, no real email/SMS/payment calls, quota/copy controls. |
| **T2 – Derived restricted** | Masked/tokenized production subset still carrying risk | Isolated integration/QA under approval | Source lineage, masking evidence, access/purpose/region/TTL, and deletion. |
| **T3 – Raw sensitive** | Production rows, raw traffic, unmasked attachments/secrets | Approved exceptional tasks only, no general dev/CI | Strong isolation, case-scoped authorization, owner approval, logging/output controls. |
| **TX – Unknown/quarantine** | Unknown provenance, unparseable, insufficient scan | Never publish or use in shared CI | Review/scan/provenance reconciliation before opening. |

### Coexistence of two levels

A T0 fixture containing a **synthetic `customerName`** alongside a pasted **real active API key** is **no longer eligible for T0**. Decisions must follow **the most sensitive field and associated obligations**, never the average across fields.

### Handling tiers do not grant permissions by themselves

Someone permitted to read T0 documentation does not automatically gain rights to run destructive load tests against production; a QA engineer accessing a T2 dataset does not automatically gain rights to export it to a laptop. **Principal, purpose, action, recipient, region, and retention** still require separate evaluation.

## 6. Classifying by data granularity: field, row, file, dataset, and snapshot

A fixture can hold multiple sensitivity levels and copy types. Classification should be granular enough to **minimize data before generation or copying**.

| Scope | Example | Governance approach |
| --- | --- | --- |
| **Field** | `contactEmail`, `birthDate`, `apiToken` | Category, label, transform rule, and necessity. |
| **Nested path** | `profile.contacts[*].phone`, `metadata.identity` | JSON path schema and unknown-key handling. |
| **Row/record** | A support ticket with a special attachment | Record-level label/context and scope. |
| **File/object** | `dataset.json`, `fake-id.png`, `response.har` | Hash/version, owner, source, content scan, and copy refs. |
| **Dataset/relation** | 10,000 synthetic orders with join keys | Protection floor, linkage/uniqueness/inference. |
| **Archive/snapshot** | `test-results` tarball or DB snapshot | Includes all recoverable child artifacts/versions. |
| **Runtime copy** | Container volume, broker topic, in-memory replay | Access/TTL/cleanup and logs. |

### Protection floor of a mixed bundle

If a bundle combines T0 fake orders with one T3 raw customer record, the bundle does not become T0 because the majority is fake. Either **separate or remove the raw record**; otherwise, the bundle's protection level must cover the most sensitive data accessible to readers.

### Look beyond file extensions

A `.json` file can hold secrets; a `.png` image can show names/addresses; a `.db` or `.sqlite` file holds thousands of records; a `.log` file can carry tokens; a visually redacted PDF can retain a text layer or metadata. **Inspection must match content types and report coverage**.

## 7. Data inventory and lineage for fixtures

A fixture needs a stable identity to know **who created it, where it came from, which tests it serves, where it traveled, and whether all copies were handled**.

| Attribute | Question |
| --- | --- |
| `fixtureRef`/`assetRef` | Which fixture set, which version/hash? |
| `sourceType`/`sourceRef` | Handcrafted, generated, recorded, masked copy, or raw? |
| `sourceSchemaRef` | Which schema/data contract describes field paths? |
| `dataCategoryRefs`/labels | Does it have CONTACT/IDENTITY/SECRET/FREE_TEXT or other categories? |
| `ownerRef`/`approvedPurposeRef` | Who is responsible and what is the approved test goal? |
| `transformationRef`/version | Which generator/masking ran, and which inputs were permitted? |
| `assurance`/`evidenceRef` | At what level were synthetic status/coverage/risk verified? |
| `environment`/`recipientScope` | Local, CI, QA, SaaS vendor, shared demo, public repo? |
| `retentionPolicyRef`/`expiresAt` | Must it be kept or can it be regenerated? When is it deleted? |
| `copyLineageRef` | Repo, artifacts, volumes, caches, buckets, reports, backups? |
| `hold`/`exceptionRefs` | Are there obligations or case-scoped exceptions? |

### Data flow diagram

~~~mermaid
flowchart TD
    REQ["Test case and purpose"] --> SELECT["Choose safe source"]
    SELECT --> SYN["Approved synthetic generator"]
    SELECT --> DER["Approved source subset + transformation"]
    DER --> SCAN["Privacy/content risk verification"]
    SYN --> SCAN
    SCAN --> DEC{"Fixture label + evidence sufficient?"}
    DEC -->|No| Q["Quarantine / owner review"]
    DEC -->|Yes| REG["Fixture registry + versioned manifest"]
    REG --> DEV["Local/CI/QA allowed environments"]
    DEV --> RUN["Execution: DB, API, broker, UI, AI tests"]
    RUN --> COPY["Logs, screenshots, reports, archives, caches"]
    REG --> POLICY["Access, region, purpose, retention controls"]
    POLICY --> DEV
    POLICY --> COPY
    COPY --> DISPOSE["Expiry, cleanup, per-copy evidence"]
    RUN --> DISPOSE
~~~

**A fixture file can be regenerated after deletion** if pipelines are not blocked, reappearing in artifacts. Therefore, lifecycle management must cover **generator sources, CI configs, source lineage, old commits/versions, and cleanup/replay behavior**, not just the final output folder.

## 8. Data minimization principles when creating fixtures

Test objectives must be decomposed into **actually needed attributes and relationships**, rather than cloning an entire dataset and trying to scrub sensitive parts afterward.

### Example: testing delivery status

| Attribute | Needed? | Minimal choice |
| --- | --- | --- |
| `orderRef` | Yes | Stable synthetic opaque ID. |
| `orderStatus` | Yes | Enum/status transitions. |
| `updatedAt` | Yes if testing sorting/time | Controlled synthetic timestamp. |
| `deliveryRegion` | Yes if testing regional routing | Fake region bucket, not full address. |
| `customerEmail` | No | Omit. |
| `contactPhone` | No | Omit. |
| `identityDocument` | No | Do not create/copy. |
| `paymentToken` | No | Do not create/copy. |
| `internalSupportNote` | No | Do not create/copy. |

**Do not collect unneeded parts just to delete them later** if you can avoid generating them upfront. Copying raw data into staging creates a sensitive asset, even if masking succeeds afterward.

### More thorough testing does not require real data

To test phone formats, generate **pattern-conforming synthetic values** using sandbox channels that block live sending. To test OCR documents, generate fake documents with diverse layouts. If production distributions are genuinely needed, require appropriate **purpose, approval, privacy-preserving synthesis, statistical utility, and disclosure risk reviews**.

## 9. Fixture contract: describing inputs, outputs, and limits

A fixture should carry a **contract** independent of its filename, stating version, allowed categories, source, and transformations—especially when used in reusable test libraries or shared across teams.

~~~yaml
fixtureContract:
  fixtureRef: ORDER_STATUS_CASES
  version: "2.0"
  ownerRef: order-platform-test-owner
  purposeRefs: [ORDER_STATUS_TRANSITION_TEST]
  sourceMode: HANDCRAFTED_SYNTHETIC
  provenanceState: VERIFIED_SYNTHETIC
  handlingTier: T0_SAFE_SYNTHETIC
  schemaRef: ORDER_STATUS_FIXTURE_SCHEMA@2
  allowedFields:
    - orderRef
    - status
    - updatedAt
    - regionBucket
  forbiddenFields:
    - customerEmail
    - contactPhone
    - deliveryAddress
    - identityDocument
    - paymentToken
    - activeCredential
  consumers:
    - LOCAL_UNIT_TESTS
    - APPROVED_CI_PIPELINES
  generatorRef: ORDER_STATUS_FIXTURE_FACTORY@2
  testDataUniquenessScope: TEST_RUN
  outboundNotificationsAllowed: false
  retentionPolicyRef: EPHEMERAL_TEST_OUTPUT
  approvalRef: fixture-contract-approval-opaque-1
~~~

**This is an illustrative contract**, not YAML automatically enforced by JUnit/Spring. It must be translated into schema validation, factory constraints, policy gates, CI checks, and runtime isolation. If the actual generator adds a reachable real email, the declared tier is no longer trustworthy.

## 10. How realistic is realistic enough?

A test usually needs **structural validity and boundary conditions**, not records identical to real people.

| Need | How to achieve realism | Risks to avoid |
| --- | --- | --- |
| **Validation** | Valid/invalid samples, Unicode, lengths, nulls, nested JSON | Using real addresses/IDs in examples. |
| **Referential integrity** | Consistent synthetic foreign keys across tables | Retaining production customer IDs/tokens. |
| **Performance** | Rule-generated synthetic distributions and skew | Unnecessarily copying raw production logs/rows. |
| **Search** | Fake corpus with terms, typos, multilingual text | Testing search against real support notes. |
| **Fraud/business rules** | State transitions, edge cases, synthetic scores | Keeping rare real behavior records to simulate. |
| **Data migration** | Versioned schema fixtures, nullability, referential constraints | Using production dumps by default. |
| **AI/RAG quality** | Synthetic knowledge articles and expected answers | Using prompts/tickets containing real PII. |
| **Security controls** | Invalid token strings, authorization matrix | Real credentials or production accounts. |

### Testing rare data

Outliers (very old age, rare behavior, sparsely populated regions) can make derived data **easily identifiable** if copied from real sources. It is better to **generate rare scenarios from fake rules** unlinked to any real person, then verify test utility.

## 11. Designing a Synthetic Test Data Factory

A dedicated fixture factory provides **stable schemas, safe defaults, and boundary-scenario builders**, curbed from every developer inventing random names, emails, or keys. Factories should generate data by **purpose**, not by "full `CustomerEntity`".

### Java record containing only fields needed by the test

~~~java
package com.example.testing.fixtures;

import java.time.Instant;

public record OrderStatusFixture(
    String orderRef,
    String status,
    Instant updatedAt,
    String regionBucket
) {}
~~~

### Deterministic factory for unit tests

~~~java
package com.example.testing.fixtures;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.UUID;

public final class OrderStatusFixtures {
    private OrderStatusFixtures() {}

    public static OrderStatusFixture forCase(String caseId, String status) {
        if (caseId == null || !caseId.matches("[a-zA-Z0-9_-]{1,48}")) {
            throw new IllegalArgumentException("Invalid synthetic case ID");
        }
        if (!java.util.Set.of("CREATED", "PAID", "SHIPPED", "DELIVERED")
                .contains(status)) {
            throw new IllegalArgumentException("Unsupported fixture status");
        }

        String stableId = UUID.nameUUIDFromBytes(
            ("test-fixture:order-status:" + caseId)
                .getBytes(StandardCharsets.UTF_8)
        ).toString();

        return new OrderStatusFixture(
            "order-test-" + stableId,
            status,
            Instant.parse("2026-01-01T00:00:00Z"),
            "SYNTHETIC_REGION_A"
        );
    }
}
~~~

**Deterministic IDs exist for test reproducibility, not as credentials or unpredictability guarantees.** Never use predictable IDs in real security contexts as access tokens or ownership proofs. Factories must run inside a **test namespace**; parallel tests sharing a DB must isolate by `runId`/test tenant or clean up to prevent collisions.

### Why omit email?

Order-status tests do not need email. If an email-validation test exists, create a separate fixture using **domains reserved for examples/testing** such as `example.invalid` or `example.test` and ensure the mock email provider sends no real mail. A fake-looking email using a third-party domain can still deliver to real people if misintegrated.

### Case-based factories

A factory can expose cases like **missing status, invalid transition, duplicate event, delayed update, unknown region, high retry count**. Do not add a full customer profile just to reuse one class; each case should carry only the fields needed to trigger expected behavior.

## 12. Test fixture builders must prevent unintended field expansion

If a builder defaults every attribute of `CustomerEntity` while a test reads only `status`, excess data is still generated and may get persisted/logged. **Builder APIs should omit sensitive fields if the scenario does not need them**.

### A safe builder at the design level

~~~text
OrderStatusCaseBuilder
  .caseId("delayed-carrier-event")
  .status("SHIPPED")
  .updatedAt(fixedSyntheticInstant)
  .regionBucket("SYNTHETIC_REGION_A")
  .build()

ShipmentContactCaseBuilder
  .caseId("contact-relay-validation")
  .relayToken(inertSyntheticReference)
  .testRecipient(internalNonDeliverableMailbox)
  .build()

IdentityDocumentOcrCaseBuilder
  .template("synthetic-document-template")
  .renderWithWatermark("TEST DATA - NOT A REAL DOCUMENT")
  .build()
~~~

Splitting builders by **data categories and purpose** makes review easier. If a test checks phone parsing, omit `paymentToken`; if testing token validation, never use an active token.

### Immutability and defaults

Defaults should be **synthetic, non-deliverable, non-privileged, and bounded**. Never default API base URLs to production, never pull credentials from production environments during factory initialization, and never attach real user IDs to fixture logs.

### Avoiding fake data that bypasses safety checks

Some tests must emit "sensitive-looking data" to verify regex/DLP detectors. Use **deterministically structured inert canaries**, clearly separating T1 security-test fixtures from T0 public-example data; never use real identity documents or live tokens in fixtures.

## 13. Determinism of fixtures and seed risks

**Deterministic fixtures** reduce flaky tests, yet sharing one static seed across environments can create **ID collisions, cleanup difficulties, or confusion with real data**.

| Design | Advantages | Risks and mitigations |
| --- | --- | --- |
| Fixed seed per test case | Reproduces bugs | Separate namespaces and never turn IDs into credentials. |
| Random seed per test run | Avoids cross-run collisions | Log seed metadata-only for reproduction, never log sensitive values. |
| Generator version pinning | Stable CI output | Review new fixtures/format changes when upgrading generators. |
| Time virtualization | Tests timeouts/retention without wall clocks | Do not copy customer event timestamps. |
| Fixture schema versioning | Catches breaking changes | Never auto-accept new fields from persistence entities. |
| Locale-specific fake data | Tests multi-region validation | Domains/phones/addresses must never route to live networks. |

### Recording seeds without recording raw records

A test report may store **`fixtureRef`, `generatorVersion`, `seedRef`, `scenarioRef`, `schemaVersion`, and `testRunRef`** to reconstruct T0 fixtures. For T2/T3 cases, assess whether **seed/transform artifacts could reconstruct real data**; do not publish them broadly. Seeds are not unconditionally safe to log if they also serve as secrets or enable accessing restricted data.

## 14. When may production-derived fixtures be used?

Prefer **synthetic or safe masked subsets** by default. Production-derived data should only be considered when a critical test **cannot be adequately reproduced with suitable fake data**, has authorized approval, and has copy protections in place.

### Questions before approval

1. **Test objective:** what is the failure mode, and why is synthetic insufficient?
2. **Minimum data:** which tables/columns/records/time window are strictly required?
3. **Source level:** are there identity, contact, payment, secret, free-text, document, and inference risks?
4. **Legal/purpose governance:** is repurposing data for testing permitted under applicable circumstances?
5. **Processing controls:** projection, sampling, static masking, tokenization, unused-field deletion, schema-compatible synthesis?
6. **Assurance:** evaluate linkability, uniqueness, and reconstruction, not merely regex checks.
7. **Environment:** region, tenant, CI runner, developer access, vendor tools, and secrets?
8. **Lifecycle:** object versions, volumes, temporary dumps, logs, backups, exports, and expiration?
9. **Test outcome:** can bug reproduction be preserved without keeping identifying details?
10. **Review/expiry:** who approves, when is re-review mandatory, and how are exceptions revoked?

### Scope-reduction example

A bug occurs when an **order state receives out-of-order events**. Instead of copying 5,000 production orders with customer profiles and addresses, extract the **state-machine pattern/ordering metadata**, then generate synthetic events with matching temporal relationships. That preserves what testing needs without bringing real PII into QA.

### Never treat "signed an NDA" as sufficient

An NDA or internal membership does not authorize storing/processing personal records across arbitrary environments or purposes. Require **actual data authorization, minimization, access control, lifecycle management, and evidence**.

## 15. Production → test pipelines must prevent raw copies from spreading

If a production source is genuinely needed, design an **approved extraction path, early projection, transformation isolation, and promotion gates**.

~~~mermaid
flowchart TD
    P["Approved production source"] --> A["Purpose, owner and source scope authorization"]
    A --> S["Minimal field/row selection"]
    S --> ISO["Isolated restricted staging"]
    ISO --> T["Transform / mask / synthesize"]
    T --> V["Content + linkability + referential integrity tests"]
    V --> D{"Approved for intended test tier?"}
    D -->|No| R["Quarantine and remediate; no shared export"]
    D -->|Yes| M["Versioned fixture manifest + evidence"]
    M --> E["Restricted test environment deployment"]
    E --> O["Logs, snapshots, screenshots and downstream copies"]
    O --> L["Scoped retention, deletion and evidence"]
    R --> L
    ISO --> L
~~~

**Raw staging must never be omitted from inventory**, even if short-lived. It requires permissions, encryption, region rules, logs, TTL, and failure handling if transformation fails. Never export a raw database dump onto a developer laptop to run a masking script "afterward".

### Order of transformations matters

Projecting away unneeded fields **before** passing data through further processes is superior to masking after copying; if staging is unavoidable, place it inside an **approved boundary**. Data not needed for testing should be excluded from all outputs, not merely hidden in the UI.

### A single output channel is not enough

A transformation pipeline can emit **temporary files, error logs, quarantine samples, intermediate tables, backups, and debug traces**. Verify these secondary outputs retain no raw PII/secrets outside policy, even when the primary output is masked.

## 16. Pseudonymization and referential integrity in fixtures

A common mistake when masking relational data: replacing `customerRef` in `customers` while failing to replace it in `orders`, `tickets`, or `logs`, breaking tests; or keeping the real `customerRef` for easy joins, leaving the fixture linkable back to production.

### Requirements for pseudonymous references

| Factor | Handling approach |
| --- | --- |
| **Stable mapping within fixture** | Same source entity maps to the same synthetic ref within approved scope. |
| **Separation across datasets/runs** | Do not reuse the same token to enable out-of-purpose cross-system joins. |
| **Mapping vault** | If keeping a source→token map, protect it as a sensitive asset and limit retention. |
| **Key rotation/compromise** | Have a plan for tokenization keys/secrets. |
| **Free text and filenames** | Replace hidden source IDs inside notes, paths, metadata, and attachments. |
| **Foreign keys/unique constraints** | Verify consistency after masking; never keep real identifiers "for easier debugging". |
| **Logs/export history** | Do not overlook before/after images or stream/replays. |

### Safe linking pseudocode

~~~text
for each selectedSyntheticEntityGroup:
    sourceRefs = approvedMinimalSubset(scope)
    protectedMapping = scopedTokenizationService.createMapping(sourceRefs)
    for each relation in selectedTables:
        replaceSourceReferences(relation, protectedMapping)
    validateForeignKeysAndScenarioInvariants()
    removeUnnecessarySourceFields()

publishOnlyAfterIndependentPrivacyAndUtilityChecks()
deleteOrRestrictTemporaryMappingByApprovedLifecycle()
~~~

**Never put mappings/secrets into Git or test outputs.** When a fixture must be shared broadly, generate **fresh source-independent IDs** instead of reversible pseudonymization. Even with stable HMAC/hashing, data remains linkable per use case and cannot be declared anonymous automatically.

## 17. Checking re-identification risk when evaluating label downgrades

Re-identification risk can arise from **direct identifiers, quasi-identifiers, unique records, rare events, joins, auxiliary data, or model memorization**.

### Thought experiment

A dataset masks emails and full names yet keeps **exact birth dates, granular location codes, transaction timestamps, rare behaviors, and stable `customerRef`**. A partner holding its own order history can match records and identify an individual. The dataset does not become T0 merely because the `email` column is gone.

### Assessment layers

1. **Identifier scan:** names, emails, phones, account/identity numbers, secrets.
2. **Quasi-identifier risk:** combinations of age, region, date/time, occupation group, rare behavior.
3. **Cross-table linkage:** stable IDs, devices/addresses, merchant references, event ordering.
4. **External linkage:** data recipients already hold or public sources usable for matching.
5. **Inference attacks:** membership, differencing, small-group statistics, vector retrieval.
6. **Temporal/context leakage:** rare sequences or overly exact timestamps.
7. **Model memorization/near duplicates:** if generating data from a model trained on production.
8. **Document media metadata:** EXIF, PDF text layers, hidden attachments, OCR artifacts.

### Do not treat one metric as an absolute guarantee

Measures like k-anonymity-like, l-diversity-like, differential privacy, or uniqueness tests **have explicit scopes and assumptions**. Never apply a single universal threshold and declare all outputs anonymous. Label downgrades require evaluating **threat models, recipients, utility/privacy tradeoffs, and evidence**.

## 18. Free text, emails, phones, and addresses in fixtures

Free text easily carries PII or secrets copied from tickets, chats, or logs. Regexes catch only certain patterns; personal names and sensitive prose may not follow standard formats.

| Type | Good fixture | Avoid |
| --- | --- | --- |
| **Email validation** | `synthetic-user@example.invalid` or `example.test` | Real personal emails/external company domains. |
| **Phone input** | Non-routable fake strings inside sandbox, validation cases | Sending SMS to random numbers that might belong to real people. |
| **Address** | `Synthetic Street` / `Demo Region` / fictional postal fields | Real customer addresses or specific personal locations. |
| **Support message** | Self-authored template about a delivery error | Copying a production ticket and masking names. |
| **Credit-card validation** | Sandbox-provider test values that do not charge | Real cards or customer payment data. |
| **Identity document** | Sample template watermarked `TEST`, fake data | Photographing/reusing real identity documents. |
| **Auth headers** | Inert placeholders and test authorization stubs | Active bearer tokens/API keys. |

### Fake addresses/phones can still cause impact

A generator outputting syntactically valid random phone numbers does not guarantee those numbers **do not belong to real people**. Combine **outbound network denies**, mock SMS/email/webhook/payment providers, and sandbox credential checks to prevent unintended notifications or transactions.

### Content from bug reports

When a bug report contains a real screenshot or HTTP payload, do not copy it verbatim into the fixture repo. Perform **sanitization, redaction verified across metadata and hidden text**, permission review, and safe storage; if it cannot be cleaned, use restricted evidence/case access instead of a shared fixture.

## 19. Multimedia, PDF, and OCR fixture files

An image or PDF fixture can store information in **pixels, EXIF/GPS, title/author/comments, embedded fonts/images, invisible text, annotations, thumbnails, or attachments**.

### Common failure modes

| Type | Risk | Action |
| --- | --- | --- |
| **OCR image** | Photo of a real document despite a fake filename | Generate watermarked synthetic images/documents. |
| **PDF redaction** | Black box drawn over text while text layer remains copyable | True redaction plus inspection of underlying content. |
| **UI screenshot** | Names, emails, tokens visible on screen | Use seeded synthetic accounts; review entire image. |
| **HAR/HTTP recording** | Cookies, bearer tokens, URL params, response bodies | Allowlist fields, strip auth headers, review. |
| **Video recording** | Multiple frames/audio capturing real data | Synthetic environments and appropriate content scanning. |
| **ZIP/tar of fixtures** | Hidden files, backups, old versions | Enumerate all entries, check extensions/content. |
| **Audio transcription test** | Real voices, contact numbers in transcripts | Synthetic speech/transcripts and consent/recipient review. |

### Content scanning must state its limits

If a scanner reads only filenames and extractable text without inspecting pixels/audio, record **`PARTIAL_COVERAGE`**. If an encrypted archive cannot be decrypted, record **`DECRYPT_UNAVAILABLE`** and protect conservatively; never declare "clean scan".

### Do not retain raw recordings in vendor test tools

A UI testing SaaS may automatically capture **videos, screenshots, network traces, or DOM snapshots**. Feeding T2/T3 fixtures into such environments can transmit data to a new provider. Verify **data categories, regions, retention, access, subprocessors, and deletion capabilities** beforehand.

## 20. HTTP recordings, mocks, and contract tests

**Recorded mocks** help reproduce integration bugs, yet can be full copies of real requests/responses including **cookies, authorization, query parameters, personal data, internal headers, and diagnostic IDs**.

### Unsafe recording example

~~~json
{
  "request": {
    "method": "POST",
    "url": "/api/shipments?customerEmail=real-value-redacted-in-example",
    "headers": {
      "Authorization": "Bearer REAL_TOKEN_SHOULD_NEVER_BE_CAPTURED"
    },
    "body": {
      "customerProfile": "production-payload"
    }
  },
  "response": {
    "status": 500,
    "body": {
      "upstreamResponse": "raw-production-diagnostic"
    }
  }
}
~~~

**This illustrates an anti-pattern using placeholders, containing no real tokens or data.** A real recording can enter Git history even if removed in a later commit.

### Safer contract mock

~~~json
{
  "scenarioRef": "carrier-timeout-synthetic-01",
  "request": {
    "method": "POST",
    "routeTemplate": "/api/shipments",
    "body": {
      "shipmentRef": "shipment-test-001",
      "regionBucket": "DEMO_REGION_A"
    }
  },
  "response": {
    "status": 504,
    "body": {
      "errorCode": "CARRIER_TIMEOUT",
      "retryable": true
    }
  }
}
~~~

### Record-and-sanitize process

Prefer **building mocks from schemas/handcrafted cases**. If recording is necessary, record only within an approved boundary; strip secrets/unneeded payloads **before saving** or quarantine raw captures, then apply an allowlist transform and independent verification. Never push raw recordings into shared fixture repositories prior to review.

### Golden files/snapshot tests

When testing response snapshots, assert **exact allowed field paths** using synthetic values. Do not auto-update golden snapshots when an API adds unclassified new fields. Old snapshots remain copies requiring deletion/retention review if they ever held real PII.

## 21. SQL seed fixtures: realistic schema with minimal data

A good SQL seed tests **constraints, foreign keys, indexes, row-level policies, and business transitions** without importing raw production rows.

### Synthetic seed example

~~~sql
-- Run only inside a verified test database, never on production.
INSERT INTO customer_profile (
    tenant_ref, customer_ref, account_state
) VALUES
    ('tenant-test-a', 'customer-test-001', 'ACTIVE'),
    ('tenant-test-b', 'customer-test-002', 'SUSPENDED');

INSERT INTO orders (
    tenant_ref, order_ref, customer_ref, status, sku_code
) VALUES
    ('tenant-test-a', 'order-test-a-001', 'customer-test-001', 'SHIPPED', 'SKU-DEMO'),
    ('tenant-test-b', 'order-test-b-001', 'customer-test-002', 'CREATED', 'SKU-DEMO');
~~~

**Assumption:** the real schema defines the fields/constraints shown above and allows omitted columns to default/be `NULL`. This is strictly illustrative and must match actual migrations. This T0 scenario **does not need `contactEmail`, `address`, `identityDocument`, or `paymentToken`**; do not add them just for "data completeness".

### Multi-tenant test data

For RLS or object authorization, seed at least enough tenant/owner scenarios to prove **principal A cannot read B**. Pair T0 fixtures with trusted authenticated test identities rather than relying on self-declared `tenantRef` values in requests. Using raw production snapshots to test RLS creates unnecessary risk in the testing activity itself.

### SQL fixtures must not contain secrets

Keep **real DB credentials, OAuth refresh tokens, API keys, and payment secrets** out of `INSERT`, DDL, migrations, and dumps. Even bad-data seeds for DLP/secret detection should use **inert canaries**, distinctly labeled with outbound connections blocked.

## 22. Spring Boot integration tests and Testcontainers

Testcontainers spins up **dedicated test databases/containers**, fitting synthetic fixtures well. However, a fresh container does not make data safe automatically: restoring a raw production dump into a container is still a raw production copy.

### Integration test model

~~~text
@SpringBootTest
  -> Start test-only PostgreSQL container
  -> Apply versioned migrations
  -> Insert minimal synthetic fixtures using test factory
  -> Execute API/repository with test principals
  -> Assert allowed and denied paths
  -> Inspect output/log artifacts for forbidden fields
  -> Cleanup database/volumes/artifacts
~~~

### Java skeleton with version warning

~~~java
package com.example.testing.integration;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
class OrderRepositoryIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("testdb")
            .withUsername("fixture_test_user")
            .withPassword("inert-test-only-password");

    @DynamicPropertySource
    static void dataSource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void usesSyntheticSeedAndNarrowQueries() {
        // Test migrations/fixtures and assertions per real schema.
        // Never connect to or restore from production.
    }
}
~~~

**Note:** this snippet is an architectural skeleton, not a complete test suite; dependency/Testcontainers/Spring Boot versions must fit the project and undergo security review. An inert test-only password is only acceptable when **the container is never exposed externally**; never use such credentials in real environments.

### Execution environment controls

- Test databases must use **test-only service identities and network scopes**.
- Block CI access to **production DBs, email/SMS/payment endpoints, and unapproved SaaS** wherever feasible.
- Do not let test loaders accept arbitrary backup files via uncontrolled paths or URIs.
- Test artifact/volume cleanup per CI runner behavior; **`container stopped` does not mean host volumes/snapshots were deleted**.
- Never print DB passwords or credential-bearing connection URIs into CI logs.
- Review image registries, versions, and external dependencies; **synthetic fixtures do not eliminate supply-chain risk**.

## 23. Test fixtures for REST, GraphQL, gRPC, and messaging

Each interface needs **contract-appropriate fixtures**, rather than reusing one full `CustomerEntity` for everything.

| Interface | Needed fixture | What not to carry along |
| --- | --- | --- |
| **REST** | Minimal request/response DTOs, success/error variants | Full entities, tokens, unused contact fields. |
| **GraphQL** | Allowed selection sets, nested/alias deny cases | Production profiles or data loader dumps. |
| **gRPC/Protobuf** | Versioned messages with approved fields | Legacy unknown raw fields in replays. |
| **Kafka/message broker** | `EventId`, `eventType`, status, synthetic `entityRef` | Entire source entities, raw before/after images. |
| **Webhook** | Approved recipient schema and inert delivery target | Real merchant/customer webhook URLs. |
| **SSE/WebSocket** | Synthetic state transitions and revocation cases | Long-lived raw session histories. |
| **AI tool response** | Order status/ETA and synthetic retrieval docs | Raw full customer profiles, confidential tickets. |

### Fixtures must prove negative scenarios

A GraphQL test can request a **forbidden field** while keeping the underlying record fixture T0. The test verifies policy safely denies/omits it; there is no need to place a real identity document in the fixture just to prove reading `identityDocumentRef` is blocked.

### Message replay

An event fixture on schema v1 may hold fields removed in v2. When testing migration/replay, use **synthetic v1 payloads**; never pull historical production broker events. Verify consumers do not silently widen privileges upon encountering unknown fields.

## 24. Test fixture classification in CI/CD

CI creates many **copies**: Git checkouts, dependency caches, build artifacts, reports, screenshots, test databases, logs, container volumes, and artifact uploads. Even when input test data is masked, these artifacts must be inventoried and governed by policy.

### Gate points

| CI point | Minimum policy |
| --- | --- |
| **Pull request** | Check fixture source, manifest, secrets/PII patterns, and newly added fields. |
| **Repository scanning** | Source/data classification scans with scoped canary exemptions; never bypass all. |
| **Build/test execution** | Scoped job credentials, network egress, and test identities. |
| **Artifact upload** | Approved reports/screenshots only, field-level sanitization, and TTL. |
| **Test failure** | Never dump entire fixtures/database rows into stack traces. |
| **Retry** | Do not accumulate extra raw retry payloads/recordings. |
| **Cache reuse** | Never share sensitive fixture caches across repos/tenants/roles. |
| **Fork/untrusted PR** | Never expose production secrets or T2/T3 datasets. |
| **Runner cleanup** | Delete temp files/volumes and verify platform data retention behavior. |
| **Deploy preview** | Never populate with raw production customer records. |

### External pull requests

A workflow for untrusted PRs can execute arbitrary code from a contributor's branch. Never expose **secrets or restricted fixture datasets** to that runner merely because a test suite wants them. Run T0 synthetic fixtures on public/untrusted builds, while privileged integration tests run on **trusted branches/isolated approval gates**.

### Generated artifacts are copies

JUnit XML, HTML reports, Allure attachments, screenshots, videos, and Docker logs can outlive the job. A T2 fixture printed into a screenshot does not become T0 just because the file is `.png`; enforce pre-upload artifact checks and TTL/download ACLs.

## 25. Secret scanning, PII scanning, and false positives

Security fixtures intentionally contain token-like, email-like, or account-ID-like strings. Scanners can raise findings—yet can also miss real secrets. Apply **scoped evaluation**, never an unconditional "ignore `tests/` directory" rule.

### Finding types

| Finding | Appropriate action |
| --- | --- |
| **Verified real secret** | Block publish, triage/rotate/revoke via owner if usability persists. |
| **Known inert canary** | Permit via allowlist with explicit ID, pattern, and scope; still record evidence. |
| **Unknown token-like value** | Review; never self-judge as fake by filename. |
| **PII pattern in recorded fixture** | Check lineage/coverage; quarantine if unapproved. |
| **Undecodable encrypted blob** | `DECRYPT_UNAVAILABLE`, never declare `CLEAN`. |
| **Scanner unavailable** | Fail safely for external publishes/shared CI, review per policy. |
| **Public examples with real email domains** | Replace with reserved example/test domains and block outbound. |

### Scanners are also data recipients

A SaaS secret/PII scanner reads repo contents, uploads, or artifacts. For T2/T3 data, assess **recipient, purpose, region, retention, logs, and contract** before sending. Use local/approved scanners where appropriate; never send raw production-derived fixtures to an unreviewed service just to classify them.

### Time-bounded suppressions

If a test needs a secret-looking canary, suppressions must specify **`fixtureRef`, `ruleRef`, scope, owner, reason, review trigger, and must not extend to other files**. Never add global ignore-all rules for tests. If a canary is copied elsewhere, the original repo's suppression does not automatically authorize that copy.

## 26. Test fixtures and shared development environments

Developer laptops, shared QA clusters, and ephemeral previews have **different threat models**. Classification must drive **per-environment allowed tiers and access policies**.

| Environment | Preferred data | Risk points |
| --- | --- | --- |
| **Local dev** | T0 synthetic, T1 controlled synthetic | IDE plugins, local backups, screen sharing, logs. |
| **Unit CI** | T0/T1 per test | Untrusted PRs, shared runners, artifact uploads. |
| **Integration CI** | Synthetic + isolated test DB/broker | Container volumes, network egress, credentials. |
| **Shared QA** | Synthetic/conditional approved T2 subset | Multiple teams, SaaS tools, snapshots, access creep. |
| **Staging/preproduction** | Synthetic or approved production-derived | Production-like architecture yet different controls. |
| **Performance lab** | Generated distribution/rate scenarios | Outbound emails/payments, volume and DoS. |
| **Security test lab** | Inert attack strings/canaries | Never use exploit-bearing credentials/real secrets. |
| **Demo/sales sandbox** | Public-safe synthetic | Customers/partners may download/copy screenshots, exports. |
| **Forensic isolated reproduction** | Case-scoped exception only if needed | T3/raw access, legal/incident evidence, restricted lifecycle. |

### `Environment=staging` does not downgrade classification

If staging contains raw production records, enforce raw-record protection levels regardless of whether staging is called "test". Never use a production backup as a default seed simply because staging mirrors production architecture.

### Demo data

Demos may be broadcast via webinars, screenshots, public links, or video recordings; therefore they require **reviewed T0 content**. A demo sandbox using T2 production-like data is an easily overlooked disclosure path.

## 27. Local developer workflows and AI coding assistants

Fixtures may be read by **IDE indexers, local code search, cloud coding assistants, issue attachments, chat prompts, and automated debugging tools**. If a developer uses T2/T3 locally, copies can cross approved permissions/regions.

### Practical rules

- Use **T0/T1 fixtures** when sharing snippets with AI/coding tools.
- Never paste raw tickets, HARs, screenshots, dumps, or identity documents into prompts or issues.
- For external tools, evaluate **data recipient, storage/training settings, retention, and permissions** before passing restricted data.
- Never trust "email was hashed" as enough to publish if outputs remain linkable.
- When reproducing bugs, share **minimal synthetic reproductions** with scenario metadata instead of raw sources.
- Ensure sample configs use **inert placeholders** instead of production secrets, URLs, or customer identifiers.

### Leakage via terminal output

A failing test can print full JSON requests/responses while debugging, and that output gets fed into analysis or AI tools. Constrain **assertion messages, test runner verbosity, ORM SQL binds, and HTTP wire logging**. Never let classification protect only fixture files while ignoring test outputs.

## 28. Fixture data in logs, traces, and crash reports

T0/T1 synthetic data may be acceptable to log partially in tests, yet **loggers do not know every fixture is fake**. A shared pipeline could receive T2/T3 in the future, so safe defaults are essential.

### Leakage channels

| Write path | Risk | Control |
| --- | --- | --- |
| **JUnit assertion failure** | Expected/actual prints full object | Assert reason/path/count instead of raw records. |
| **Mock HTTP tracing** | Authorization/Cookie/body dumped | Field allowlist and inert test headers. |
| **Database SQL logging** | Bind params contain raw source | SQL template/status/time; never print sensitive values. |
| **CI console** | Data appears in shared build logs | Logger policies, artifact scanning, and access TTL. |
| **Screenshot/report** | DOM/PII captured and shared | Synthetic accounts, restricted attachments. |
| **APM/error tracker** | Test request bodies collected by vendor | Disable raw capture or minimize pre-ingest. |
| **Crash/core dump** | Memory dump retains raw fixtures | Restrict creation/reading/retention by tier. |
| **Broker DLQ** | Messages retried and stored long-term | Minimal event contracts and queue TTL/ACL. |

### "Safe at source" differs from "safe at sink"

A T0 synthetic fixture must not be used to **justify enabling response-body logging by default** across an entire test cluster. If the same config is reused in environments holding real data, controls must remain safe as input classification rises.

### Structured test telemetry

Prefer **`fixtureRef`, `scenarioRef`, `caseRef`, `outcome`, `schemaVersion`, `errorCode`, `duration`, and opaque `correlationRef`**. Never automatically log entire customer DTOs, query results, or raw request bodies on every failure.

## 29. Fixture bundles, package registries, and cross-team sharing

A fixture set may be packaged into **test-fixtures JARs, npm fixture packages, Docker images, object archives, or sample projects**. Before publishing, all child files and metadata must be reviewed together.

### Pre-publish checklist

1. Is there a **manifest with fixture refs, generator versions, categories, owners, and intended recipients**?
2. Free of production credentials, recorded tokens, raw PII, hidden PDFs/media metadata?
3. Clear source/derived provenance; all nested/archived files inspected within scope?
4. Package contains **T0/T1 only per policy**, without accidentally bundling T2/T3?
5. Changelog lists **new fields/datasets** and fixture contract compatibility?
6. Artifact has appropriate read/download permissions, region, and retention?
7. Is there an **SBOM/supply-chain review** if the package executes code or pulls dependencies?
8. If a leak is found, are **package versions, mirrors, caches, and consumers** known for remediation?

### Immutable versions

Publishing an artifact containing PII and deleting the file at `HEAD` does not erase **versions/caches/forks**. Maintain version-level inventories, revocation/replacement strategies, and incident response; never claim cleanup is complete while registries still serve old versions.

## 30. Lifecycle retention and deletion of fixtures

No single retention period fits every fixture. **T0 source fixtures** may follow the project's lifecycle if genuinely needed; **T2/T3 runtime copies** require separate retention/purpose/hold rules and are typically far more restricted.

| Asset | Retention to define | Notes |
| --- | --- | --- |
| **Synthetic source file** | Tied to test contract/project lifecycle | Remove unused versions if containing unsuitable data. |
| **Generated dataset output** | Keep until run ends or scoped reproduction needs expire | Avoid indefinite storage since it is easily regenerated. |
| **Masked production-derived fixture** | Per approved test purpose/expiry | Never extend merely because CI wants caching. |
| **Raw staging/extract** | Very short TTL per policy and dependencies | Isolate permissions, record copy lineage, verify disposal. |
| **CI logs/reports/screenshots** | Artifact TTL and access policy | May hold T2/T3 content when tests fail. |
| **Database/container volumes** | Post-run cleanup, verified per runner/provider | Container stopped ≠ volume erased. |
| **Kafka/DLQ/replay history** | Event retention and consumer purpose | Retries may retain different bodies/headers than primary events. |
| **Cloud test bucket** | Object versions, snapshots, and lifecycle rules | Delete marker ≠ all versions handled. |
| **Vendor testing SaaS** | Contractual retention/deletion/attestation | Customers may lack visibility into internal backups. |
| **Incident evidence** | Scoped holds/forensic needs if applicable | Never use to retain all raw fixtures indefinitely. |

### Triggers and handling when purpose ends

A T2 fixture approved solely for **case reproduction** may require revocation once the bug is fixed and evidence review finishes. Never auto-reset expiry simply because a file was re-downloaded or someone re-ran a test; require **new approval when expanding purpose/scope**.

### Deleting across multiple surfaces

Disposal may span **repo artifacts, object versions, test DBs/volumes, caches, screenshots, CI archives, vendor copies, and local developer downloads**. Never report "all deleted" if only the workspace folder was removed. Record **`EXECUTED`/`VERIFIED`/`PROVIDER_ATTESTED`/`PENDING`/`EXCEPTION`** based on provability.

## 31. Fixture manifest JSON: classification requires evidence and versioning

A manifest is **metadata bound to a specific fixture version**, not a blanket certificate that every identically named file is safe. Bind **artifact identity/hash, schema, source, classification, transformation, owner, purpose, allowed recipients, scan/verification evidence, and lifecycle**.

~~~json
{
  "fixtureRef": "ORDER_STATUS_CASES",
  "fixtureVersion": "2.0.1",
  "artifactRef": "artifact-opaque-0042",
  "artifactSha256Ref": "sha256-of-reviewed-artifact-stored-in-registry",
  "sourceMode": "HANDCRAFTED_SYNTHETIC",
  "sourceRef": "approved-order-status-fixture-factory",
  "sourceSchemaRef": "ORDER_STATUS_FIXTURE_SCHEMA@2",
  "generatorVersion": "2.0",
  "provenanceAssurance": "VERIFIED_SYNTHETIC",
  "contentClassification": {
    "labelVocabularyRef": "DATA_LABELS@2",
    "sensitivityFloor": "INTERNAL",
    "categoryRefs": [
      "LINKABLE_SYNTHETIC_REFERENCE",
      "OPERATIONAL_STATE",
      "SYNTHETIC_TIMESTAMP"
    ],
    "unknownFieldCount": 0
  },
  "fixtureHandlingTier": "T0_SAFE_SYNTHETIC",
  "approval": {
    "ownerRef": "order-test-owner",
    "purposeRef": "ORDER_STATUS_TRANSITION_TEST",
    "decisionRef": "fixture-approval-opaque-28",
    "policyRef": "TEST_FIXTURE_CLASSIFICATION@3",
    "approvedEnvironments": ["LOCAL_UNIT", "TRUSTED_CI"],
    "approvedRecipients": ["ORDER_PLATFORM_ENGINEERING"]
  },
  "verification": {
    "sourceLineageReviewRef": "source-review-opaque-21",
    "schemaValidationRef": "schema-test-opaque-10",
    "contentScanRef": "scan-opaque-20",
    "coverageState": "COMPLETE_WITHIN_DECLARED_SCOPE",
    "syntheticCollisionCheckRef": "collision-check-opaque-7",
    "verifiedAt": "2026-11-30T08:00:00Z"
  },
  "lifecycle": {
    "retentionPolicyRef": "EPHEMERAL_TEST_OUTPUT",
    "copyLineageRef": "fixture-copy-graph-opaque-12",
    "currentState": "ACTIVE"
  }
}
~~~

### Do not misrepresent the meaning of hashes

**`artifactSha256Ref`** references a digest binding evidence to reviewed bytes; it **does not anonymize content** and does not prove a fixture lacks PII. On small/predictable datasets, hashes can even allow matching. Never store raw hashes of personal data as a way to bypass classification.

### Label and assurance are two axes

A fixture can have **`provenance=VERIFIED_SYNTHETIC`** while its content still falls under test credentials governed by separate protection contracts. A **transformed production-derived fixture** must still retain source classification and transformation evidence until an appropriate output decision is made. Never collapse both into `isSafe=true`.

### Changing even a single field

If a generator adds a nested JSON path, `fixtureVersion`/artifact hash must change and **classification/field necessity review** must re-run per policy. An old manifest is no longer evidence for the new output.

## 32. Policy-as-data: conditions for using fixtures by tier, environment, and purpose

The YAML below is an **illustrative policy model**, not executable syntax for GitHub Actions, GitLab, Jenkins, JUnit, or Spring Boot. It must be implemented via **catalogs, CI rules, IAM, scan/approval services, and runtime data boundaries**.

~~~yaml
testFixtureClassificationPolicy:
  policyId: TEST_FIXTURE_CLASSIFICATION
  version: "3.0"
  approvalState: APPROVED
  dataGovernanceRole: privacy_data_governance
  securityReviewerRole: appsec
  fixtureOwnerRole: test_data_owner
  sourceDataOwnerRole: source_data_owner
  taxonomyRef: DATA_LABELS@2
  allowedPurposeRegistryRef: APPROVED_TEST_PURPOSES
  trustedFixtureRegistryRef: FIXTURE_PROVENANCE_CATALOG

  classification:
    requireSourceAndOutputProvenance: true
    requireContentAndCategoryLabels: true
    separateSensitivityFromHandlingTier: true
    bindLabelToExactArtifactVersion: true
    prohibitClientClaimedClassificationDowngrade: true
    unknownSourceAction: RESTRICT_AND_REVIEW
    unknownContentAction: RESTRICT_AND_REVIEW
    prohibitAnonymousClaimFromMaskingAlone: true

  defaultSource:
    preferHandcraftedOrRuleGeneratedSynthetic: true
    requireMinimalFieldsAndRecordCount: true
    requireNonDeliverableContactValues: true
    prohibitRealActiveCredentials: true
    requireOutboundSideEffectIsolation: true
    requireDeterministicContractAndVersionWhenUseful: true

  sourceDerivedException:
    requireApprovedBusinessNecessity: true
    requireSourceOwnerAndSecurityReview: true
    requireScopedSourceRowsAndFields: true
    requireRestrictedStagingAndCopyLineage: true
    requireMaskingTransformManifest: true
    requireRiskOfReidentificationAssessment: true
    requireTestUtilityAndIntegrityVerification: true
    requireExplicitExpiryAndRenewal: true
    prohibitRawCopyToDeveloperLaptopByDefault: true

  environmentRules:
    localDeveloper:
      allowedTiers: [T0_SAFE_SYNTHETIC, T1_CONTROLLED_SYNTHETIC]
    untrustedPullRequestCi:
      allowedTiers: [T0_SAFE_SYNTHETIC]
      exposeProductionSecrets: false
    trustedIntegrationCi:
      allowedTiers: [T0_SAFE_SYNTHETIC, T1_CONTROLLED_SYNTHETIC]
      requireNetworkEgressPolicy: true
    sharedQa:
      allowedTiers: [T0_SAFE_SYNTHETIC, T1_CONTROLLED_SYNTHETIC]
      productionDerivedRequiresException: true
    isolatedSensitiveReproduction:
      allowedTiers: [T0_SAFE_SYNTHETIC, T1_CONTROLLED_SYNTHETIC, T2_DERIVED_RESTRICTED]
      rawT3RequiresCaseScopedApproval: true
      requireRestrictedPrincipalAndRegion: true
      requireRuntimeAccessAudit: true
    publicDemo:
      allowedTiers: [T0_SAFE_SYNTHETIC]
      requirePrePublishReview: true

  distribution:
    requireApprovedRecipientAndPurpose: true
    requireArtifactScanBeforePublish: true
    prohibitUnknownOrRawSensitiveFixturesInSharedPackages: true
    requireCopyLineageForExportsAndSaasTools: true
    requireNetworkAndApiDestinationAllowlist: true
    prohibitUnreviewedAiToolingUpload: true

  runtime:
    prohibitProductionDatabaseConnectionsFromTestJobs: true
    prohibitRealEmailSmsAndPaymentSideEffects: true
    requireTestOnlyCredentialsAndTenantScopes: true
    requireSafeLoggingAndErrorOutputs: true
    requireEphemeralVolumeAndArtifactReview: true
    requireCleanupAndExpiryVerification: true

  lifecycle:
    requireRetentionPolicyPerFixtureAndCopy: true
    requireSourceCorrectionAndDeletionImpactReview: true
    requireValidHoldScopeBeforeDisposal: true
    requireRestoreTimeCurrentPolicyReconciliation: true
    prohibitInfiniteRetentionFromFixtureNameOrTier: true

  reviewTriggers:
    - new_fixture_source_or_recording
    - new_sensitive_field_or_nested_path
    - new_external_ci_runner_or_vendor
    - test_generator_or_masking_rule_changed
    - source_data_classification_upgraded
    - raw_sensitive_content_found_in_test_artifacts
    - new_region_tenant_or_copy_destination
    - approved_test_purpose_completed
    - retention_hold_or_deletion_decision_changed
~~~

### Checking semantics before applying

**`T2_DERIVED_RESTRICTED` and `T3_RAW_SENSITIVE` are not automatically permitted in every isolated lab.** Actions in the policy require separate authority, data source, purpose, access, region, retention, and evidence; `allowedTiers` is only a **necessary condition**, not a permission grant.

### No environment is safe for arbitrary content

A "private CI" can still use vendor runners and external artifact storage. When switching CI providers, enabling AI debugging, or adding video recording, **the recipient/copy set has changed**. Re-evaluate policy rather than inferring from the environment name.

## 33. SQL catalog: fixture metadata, decisions, and copies

The PostgreSQL example below represents a **governance catalog**, not source data, and does not enforce IAM by itself. Catalog permissions must be protected because knowing where sensitive fixtures reside can itself be non-public information.

~~~sql
CREATE SCHEMA IF NOT EXISTS test_data_governance;

CREATE TABLE test_data_governance.fixture_asset (
    fixture_ref             text NOT NULL,
    version_ref             text NOT NULL,
    source_mode             text NOT NULL,
    source_ref              text NOT NULL,
    source_schema_ref       text NOT NULL,
    owner_ref               text NOT NULL,
    purpose_ref             text NOT NULL,
    data_label_ref          text NOT NULL,
    provenance_state        text NOT NULL,
    handling_tier           text NOT NULL,
    current_decision_ref    text NOT NULL,
    artifact_digest_ref     text NOT NULL,
    retention_policy_ref    text NOT NULL,
    reviewed_at             timestamptz,
    PRIMARY KEY (fixture_ref, version_ref)
);

CREATE TABLE test_data_governance.fixture_field (
    fixture_ref             text NOT NULL,
    version_ref             text NOT NULL,
    field_path_ref          text NOT NULL,
    category_ref            text NOT NULL,
    sensitivity_ref         text NOT NULL,
    transform_rule_ref      text,
    review_state            text NOT NULL,
    PRIMARY KEY (fixture_ref, version_ref, field_path_ref, category_ref),
    FOREIGN KEY (fixture_ref, version_ref)
      REFERENCES test_data_governance.fixture_asset (fixture_ref, version_ref)
);

CREATE TABLE test_data_governance.fixture_decision_history (
    decision_ref            text PRIMARY KEY,
    fixture_ref             text NOT NULL,
    version_ref             text NOT NULL,
    action_ref              text NOT NULL,
    policy_ref              text NOT NULL,
    state                   text NOT NULL,
    reviewer_ref            text,
    evidence_ref            text,
    reason_code             text,
    decided_at              timestamptz NOT NULL,
    FOREIGN KEY (fixture_ref, version_ref)
      REFERENCES test_data_governance.fixture_asset (fixture_ref, version_ref)
);

CREATE TABLE test_data_governance.fixture_copy (
    copy_ref                text PRIMARY KEY,
    fixture_ref             text NOT NULL,
    version_ref             text NOT NULL,
    destination_ref         text NOT NULL,
    recipient_ref           text NOT NULL,
    environment_ref         text NOT NULL,
    region_ref              text NOT NULL,
    effective_label_ref     text NOT NULL,
    retention_policy_ref    text NOT NULL,
    disposition_state       text NOT NULL,
    verified_at             timestamptz,
    FOREIGN KEY (fixture_ref, version_ref)
      REFERENCES test_data_governance.fixture_asset (fixture_ref, version_ref)
);
~~~

### Why does the key include `fixtureRef` + `version`?

A fixture version 1 containing only order status, while version 2 adds `contactEmail`, cannot share **the same approval** as an immutable asset. Stable identity and versioning bind policies/copies/disposition accurately to **specific artifacts**, even when filenames match.

### The catalog does not prove a file was sanitized

If `fixture_asset` records `VERIFIED_SYNTHETIC` while file contents hold a raw token, governance state is wrong. Require **scans, structured validation, transform evidence, and runtime artifact checks**; never let a YAML manifest self-certify its own safety.

## 34. SQL queries finding risky fixtures and stale approvals

~~~sql
-- Fixtures lacking acceptable assurance for sharing.
SELECT
    fixture_ref, version_ref, source_mode,
    provenance_state, handling_tier, reviewed_at
FROM test_data_governance.fixture_asset
WHERE provenance_state IN (
    'PROVENANCE_UNKNOWN',
    'SYNTHETIC_UNVERIFIED',
    'RECORDED_UNREVIEWED'
)
   OR reviewed_at IS NULL;

-- Unapproved fields/paths or sensitive categories.
SELECT
    fixture_ref, version_ref, field_path_ref,
    category_ref, sensitivity_ref, review_state
FROM test_data_governance.fixture_field
WHERE review_state <> 'APPROVED'
   OR category_ref IN (
       'AUTH_SECRET',
       'IDENTITY',
       'CONTACT',
       'PAYMENT'
   );

-- Copies existing in shared environments without verification.
SELECT
    copy_ref, fixture_ref, version_ref,
    destination_ref, environment_ref, disposition_state
FROM test_data_governance.fixture_copy
WHERE environment_ref IN ('PUBLIC_DEMO', 'UNTRUSTED_CI', 'SHARED_QA')
  AND (
      verified_at IS NULL
      OR disposition_state IN ('UNKNOWN', 'REVIEW_REQUIRED', 'PARTIAL')
  );

-- A fixture having multiple copies with differing effective labels.
SELECT
    fixture_ref, version_ref,
    COUNT(DISTINCT effective_label_ref) AS label_variants,
    COUNT(*) AS known_copies
FROM test_data_governance.fixture_copy
GROUP BY fixture_ref, version_ref
HAVING COUNT(DISTINCT effective_label_ref) > 1;
~~~

### Queries are signals, not conclusions

Two copies with different labels may reflect **one T3 raw copy and one reviewed synthetic output**, or a propagation bug. Inspect **transform lineage, bytes, categories, decisions, and destination access**. Likewise, finding no copy in the catalog does not prove none exists in Git forks, runner caches, or vendors.

### Approval staleness

A decision that looks valid on paper must be revalidated if the **generator, source schema, masking logic, or retention policy** changed. The catalog must compare **observed revisions** from trusted registries, never assuming old approvals apply to new artifacts.

## 35. Pseudocode: classifying fixtures before commit, publish, or use

~~~text
function classifyFixture(fixtureRef, exactArtifactVersion, actor, destination):
    assertAuthenticated(actor)
    assertAuthorized(actor, "REQUEST_FIXTURE_CLASSIFICATION", fixtureRef)

    artifact = trustedArtifactRegistry.resolveExactVersion(
        fixtureRef, exactArtifactVersion
    )
    if artifact is null:
        return RESTRICT("ARTIFACT_IDENTITY_UNKNOWN")

    source = trustedProvenanceRegistry.resolve(artifact)
    purpose = trustedTestPurposeRegistry.resolveApproved(artifact.purposeRef)
    if source is null or purpose is null:
        return RESTRICT_AND_REVIEW("SOURCE_OR_PURPOSE_UNKNOWN")

    schema = trustedFixtureContractRegistry.getApprovedSchema(
        artifact.schemaRef
    )
    if schema is null or artifact.hasUnreviewedFieldPaths(schema):
        return RESTRICT_AND_REVIEW("SCHEMA_OR_FIELD_DRIFT")

    contentFinding = trustedScopedScanner.inspect(
        artifact.bytes, artifact.format, source.context
    )
    if contentFinding.coverageIncomplete:
        handlingFloor = trustedClassificationPolicy.fallbackForUnknown(source)
    else:
        handlingFloor = trustedClassificationPolicy.compose(
            source.sensitivity,
            contentFinding.categories,
            source.linkabilityAndRecordClassRestrictions
        )

    if source.originatedFromProduction:
        transform = trustedTransformRegistry.getEvidenceForExactArtifact(artifact)
        if transform is null or not trustedReview.approvedPrivacyAndUtility(transform):
            return RESTRICT_AND_REVIEW("DERIVATION_NOT_VERIFIED")

    tier = trustedFixtureTierPolicy.decide(
        handlingFloor, source.provenanceAssurance,
        contentFinding, purpose
    )
    if not trustedDestinationPolicy.allowed(
        tier, purpose, actor, destination
    ):
        return DENY("DESTINATION_NOT_APPROVED")

    decision = trustedFixtureGovernance.recordVersionedDecision(
        artifact, source, contentFinding, tier, destination
    )
    if not decision.persistedAndAudited:
        return RESTRICT("DECISION_REGISTRATION_FAILED")

    return APPROVED_WITH_SCOPE_AND_EXPIRY(decision.ref)
~~~

### Do not rely on unverified self-attestation

Someone setting `sourceMode=SYNTHETIC` or naming a file `fake_customers.json` **cannot downgrade a label by themselves**. Require generator provenance, content evidence, and owner decisions. If a content scanner cannot inspect nested archives, **never mark `CLEAN`**.

### Boundary when CI cannot read an artifact

A test with an encrypted fixture that the scanner cannot decrypt must report **`DECRYPT_UNAVAILABLE/REVIEW_REQUIRED`**. Never grant the scanner blanket access to all production keys; use **approved local inspection**, restricted staging, or replace with T0 synthetic data to avoid widening access.

## 36. CI gate: deciding before a fixture leaves the boundary

CI should inspect **file provenance, manifests, categories, actual content, and output artifacts**. Do not check only directory names or a single token regex.

### Suggested pipeline flow

~~~mermaid
flowchart TD
    PR["PR / fixture generation / recorded sample"] --> LIST["Enumerate exact files and versions"]
    LIST --> PROV["Check provenance, contract and approvals"]
    PROV --> SCAN["Scoped secret/PII/media scan"]
    SCAN --> DIFF["Schema + field classification diff"]
    DIFF --> POLICY{"Policy allows intended CI/recipient?"}
    POLICY -->|No| DENY["Block publish; safe diagnostics"]
    POLICY -->|Yes| TEST["Run tests in isolated environment"]
    TEST --> OUT["Scan logs, screenshots, reports, artifacts"]
    OUT --> ODEC{"All output copies compliant?"}
    ODEC -->|No| Q["Quarantine and incident/review"]
    ODEC -->|Yes| SHARE["Publish approved minimal artifacts"]
    SHARE --> TTL["Register retention/expiry and copy evidence"]
    DENY --> REVIEW["Owner review and remediation"]
    Q --> REVIEW
~~~

### Release gate pseudocode

~~~text
function permitTestJob(jobRef, fixtureRefs, actor):
    job = trustedCiRegistry.resolveJob(jobRef)
    environment = trustedEnvironmentRegistry.resolve(job.runnerAndNetwork)
    if job.isUntrustedPullRequest:
        assertNoSensitiveSecretsExposed(job)

    for ref in fixtureRefs:
        artifact = trustedFixtureRegistry.getExactVersionAndDigest(ref)
        classification = trustedDecisionRegistry.currentFor(artifact)
        if classification is null or classification.stale:
            return BLOCK("FIXTURE_DECISION_MISSING_OR_STALE")
        if not trustedPolicy.allows(
            classification,
            job.approvedTestPurpose,
            environment,
            job.outputRecipients
        ):
            return BLOCK("FIXTURE_TIER_OR_RECIPIENT_NOT_ALLOWED")

    result = executeIsolatedTestWithMinimalFixtureAccess(job, fixtureRefs)
    outputs = collectArtifactMetadataAndRunApprovedScans(result)

    if outputs.hasUnexpectedSensitiveContentOrUnknownCopies:
        quarantineOutputsAndNotifyOwner(outputs)
        return BLOCK_ARTIFACT_PUBLICATION("OUTPUT_CLASSIFICATION_FAILED")

    publishOnlyApprovedReports(outputs)
    registerOutputCopyLineageAndExpiry(outputs)
    return COMPLETE_WITH_VERIFIED_SCOPE(result)
~~~

### Failure behavior

**Fail-safe** does not necessarily mean halting every build across an entire repository: T0 unit tests can run on untrusted branches while skipping jobs needing restricted data. However, **never unlock T2/T3 or raw secrets for untrusted runners** just to "run the whole test suite".

### Inspecting outputs after execution

Some leaks only appear when tests run and generate **test reports, screenshots, failed assertions, HTTP recordings, or crash dumps**. Pipelines must scan **artifacts before publishing**; passing input classification does not guarantee output copies pass.

## 37. Java/JUnit: verifying fixture contracts and field allowlists

In unit tests, verify that a fixture factory produces only **approved fields**, containing no contacts/secrets even if the production entity adds columns.

~~~java
package com.example.testing.fixtures;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderStatusFixturesTest {
    @Test
    void factoryEmitsOnlyApprovedSyntheticFields() throws Exception {
        OrderStatusFixture fixture =
            OrderStatusFixtures.forCase("shipment-delayed", "SHIPPED");

        ObjectMapper mapper = new ObjectMapper()
            .registerModule(new JavaTimeModule());
        JsonNode json = mapper.valueToTree(fixture);
        Set<String> fields = new HashSet<>();
        json.fieldNames().forEachRemaining(fields::add);

        assertEquals(
            Set.of("orderRef", "status", "updatedAt", "regionBucket"),
            fields
        );
        assertTrue(fixture.orderRef().startsWith("order-test-"));
        assertFalse(json.has("customerEmail"));
        assertFalse(json.has("contactPhone"));
        assertFalse(json.has("deliveryAddress"));
        assertFalse(json.has("paymentToken"));
        assertFalse(json.has("identityDocument"));
    }
}
~~~

**This is example code, unexecuted in the project.** It assumes compatible versions of JUnit 5, Jackson Databind, and `jackson-datatype-jsr310`. A root-level fieldset test verifies only **the shape of this T0 fixture**; it does not prove other mocks, Testcontainers seeds, snapshot files, or test reports contain no sensitive data.

### Negative tests to add

- Generator adds a field outside the contract → **FAIL**.
- Fixture contains a real-looking contact value → **REVIEW/BLOCK** per approved detector.
- Unknown JSON path appears from a new schema → **RESTRICT**.
- T2 fixture loaded into untrusted PR CI → **DENY**.
- T0 fixture attempts to send a webhook to a production endpoint → **network policy DENY**.
- Error handler prints raw fixtures into artifacts → **artifact scan FAIL**.
- Parallel worker test runs generate colliding IDs → isolation/uniqueness test FAIL or add namespacing.
- T2 transform retains a stable source ID → privacy review FAIL, do not auto-downgrade.

## 38. Contract tests for HTTP, event, GraphQL, and AI fixtures

Valid fixture provenance is insufficient if **expected outputs or recorded responses** include unauthorized fields.

| Contract | Checks |
| --- | --- |
| **REST JSON** | Exact field allowlist, nested fields, error bodies, and URI/header metadata. |
| **GraphQL** | Resolver field/nested authorization, aliases/fragments, query complexity, and selection sets. |
| **gRPC/Proto** | Message versions, `FieldMask` restricted to allowed fields, unknown-field handling. |
| **Kafka/AsyncAPI** | Schema versions, minimal event payloads, subscriber purpose, replay/DLQ. |
| **Webhook** | Recipient-specific fields, no real destinations, inert signatures in sandboxes. |
| **RAG/AI** | Tool responses carry only needed synthetic fields, no raw tickets/retrieved sources. |
| **UI snapshot** | Data generated from synthetic accounts; review pixels/DOM/metadata. |
| **Security negative tests** | Inert canaries, expected denials, no raw credential logging. |

### Tests explicitly reflect labels of expected outputs

If a test expects an API to return `phone` when the use case needs only `status`, **the test fixture can reinforce an over-exposing design**. Review the **necessity of expected fields**, never treating "test passed" as proof that the response contract is minimal.

### Mocking does not eliminate downstream policy

When testing a service using a mock carrier API, ensure production integration still enforces a **field-scoped recipient contract**. A mock may return minimal fields in unit tests while the actual SDK differs; run integration tests with synthetic payloads to detect response drift.

## 39. Privacy regression tests for production-derived fixtures

A transformation pipeline seeking to lower a fixture's label must prove **disallowed data identified for exclusion is gone**, while outputs remain useful for testing.

### Dividing tests

| Layer | Checks | What it does not prove yet |
| --- | --- | --- |
| **Schema/projection** | No forbidden or out-of-contract fields | Free text/LOBs still free of PII. |
| **Identifier detection** | Known email/phone/ID/token patterns absent | No variant/unstructured values remain. |
| **Referential integrity** | Foreign keys, uniqueness, and state transitions valid | Zero linkability to external data. |
| **Collision checks** | Synthetic identifiers do not map to source IDs per rules | Zero real-world collisions anywhere. |
| **Rare combinations** | Uniqueness/outliers evaluated | Output is automatically anonymous. |
| **Text/media inspection** | Named entities, OCR, metadata reviewed | All file formats or semantic inference resolved. |
| **Distribution/utility** | Tests still reproduce target bugs/logic | Privacy guarantees. |
| **Lineage/copies** | Raw staging and outputs have owners/TTLs | Zero unknown shadow copies. |

### Transform testing must not rely on a single output count

Even if a script reports `maskedFields=100%`, **rare `customerRef`, free text, or timestamps** may remain. Review each field's suitability, detector coverage, and re-identification potential. The outcome may be **T2 approved with restrictions**, not necessarily T0.

### Never infinitely chain outputs as inputs for subsequent masking

When deriving copies repeatedly, preserve **source lineage, transform versions, and policy revisions**. If provenance is lost, never rely on a filename like `masked_masked_customers.csv` to declare data "anonymized".

## 40. Restores, backups, and test environments: preventing resurrection of real data

A restore from production can reintroduce data corrected or deleted after the backup timestamp. Even after masking, a **test DB dump** may retain stale state, and QA might promote it to a broader environment.

### Restore gate

~~~text
Approve restore purpose and exact backup/source version
  -> Resolve classification and record classes at capture
  -> Check current source restrictions, deletion/correction/holds
  -> Restore to private isolated environment
  -> Apply approved projection/masking and current decisions
  -> Validate access, tenant scope, secrets, outbound egress
  -> Register new fixture copy/version/owner/expiry
  -> Only then allow scoped testing
  -> Reconcile disposal across volumes, snapshots and outputs
~~~

### Limitations of snapshot data

**A snapshot is not a publicly shareable fixture pack.** A full DB snapshot can contain multiple tenants, historical records, audit tables, WAL/PITR logs, and secrets; do not hand it to QA merely because a test needs one case. If an incident must be reproduced, create an **isolated, case-scoped reproduction** under approval rather than turning it into a shared sprint-wide seed.

### Deletion/correction ledger

When subject data has been deleted or corrected under an authorized decision, restoring from an older backup requires **replaying/reconciling current decisions before opening reads/exports**, within system capabilities. Do not claim all physical copies are erased just because a QA cleanup job finished; vendor backups/versions can follow separate lifecycles.

## 41. Runbook when real data or secrets are found in fixtures

A **classification incident** in fixtures can occur from accidentally committing a HAR, copying production data into a test case, logging HTTP tokens, or capturing real-account screenshots. Address **the source, history, and all copies**.

### Response procedure

1. **Triage:** identify `fixtureRef`/version, data categories, source, discovery time, recipients, and confidence. Never paste raw values into tickets.
2. **Contain:** block publishes/artifact downloads, tighten repo/CI access if needed, disconnect integrations/vendored copies receiving raw data.
3. **Validate secret impact:** if credentials remain usable, coordinate with owners to **revoke/rotate** per system and risk; deleting the file alone is insufficient.
4. **Inventory copies:** Git history/forks/clones, artifact registries, CI caches/logs/screenshots, containers, buckets/versions, issues/chat, SaaS vendors, and local downloads.
5. **Assess exposure:** who could read and who actually read/downloaded per evidence; distinguish **potential access** from **confirmed access**.
6. **Reclassify:** assign accurate labels/source provenance to the artifact and copies; halt shared T0 usage if actually T2/T3.
7. **Remediate:** replace raw fixtures with synthetic reproductions, scrub logs, restrict permissions/demand disposal per policy and valid holds.
8. **Re-check code paths:** why did the fixture recorder/factory/generator/CI gate miss it? Test retry/error paths too.
9. **Verify scoped outcomes:** source fixed, artifact publication blocked, access restricted, vendor responses/evidence, and outstanding copies.
10. **Prevent recurrence:** CI policy-as-code, secret canaries, test accounts, source/owner reviews, and periodic drift checks.

### Git history does not clean itself when a file is deleted at HEAD

Committing a deletion on the current branch **does not remove older commits, forks, clones, and caches**. Organization-appropriate history rewriting/purging may be required alongside **rotating secrets** and assessing prior downloads. Never mark `ALL_COPIES_VERIFIED_DELETED` while unverified backups/vendor copies remain.

### Evidence must not create new leaks

Incident reports should log **artifact hashes/refs, data categories, source/recipient scope, timestamps, policy decisions, and review outcomes**, without attaching raw production samples to emails or general chat. If forensic evidence is needed, store it in a **restricted evidence store** with separate purpose/retention/holds.

## 42. Metrics and monitoring for Test fixture classification

A test-data program should not measure only "how many files end in `-fake`". Measure **synthetic adoption rate, provenance completeness, scan/field-review results, environment permissions, copy persistence, and cleanup reliability**.

| Metric | Meaning | Signal to investigate |
| --- | --- | --- |
| **Fixture inventory coverage** | Share of files/datasets/packages with `fixtureRef`, owner, and source | Unowned fixtures and shadow archives. |
| **Verified synthetic share** | Share of tests using verified T0/T1 | Tests overly dependent on production copies. |
| **Production-derived exception count** | Active T2/T3 fixtures by purpose | Uncontrolled long-lived exceptions. |
| **Unknown provenance count** | Fixtures lacking known source/transform | Unreviewed copies from HARs/issues. |
| **Classification/version coverage** | Artifacts labeled against exact digest/version | Stale manifests or reused filenames. |
| **Field/schema drift** | New JSON/SQL paths lacking categories/labels | Generators/DTOs silently adding fields. |
| **Secret/PII scan coverage** | Bytes/paths/formats inspected | Scanning only text while PDFs/images exist. |
| **Scanner failure/unsupported count** | Files unreadable/undecryptable | False-clean reporting or bypasses. |
| **Masking residual risk** | Findings/rare combinations left post-transform | Label downgrades lacking evidence. |
| **Referential integrity pass rate** | Synthetic IDs/FKs preserving business invariants | Test flakiness or keeping raw IDs. |
| **Fixture test utility** | Needed bugs/scenarios still reproducible | Masking breaking tests, driving raw-data requests. |
| **T2/T3 in untrusted CI** | Environment/recipient policy violations | Runner policy or plugin misconfiguration. |
| **Outbound side-effect violations** | Tests sending real emails/SMS/payments/webhooks | Fake contacts colliding with real ones, unblocked egress. |
| **Unexpected CI artifact findings** | Logs/screenshots/reports with out-of-contract fields | Raw output leaks on test failures. |
| **Copy lineage completeness** | Repo/CI/QA/SaaS/backups with owners and TTLs | Data lingering outside source registries. |
| **Expired copies awaiting disposition** | Expired artifacts unhandled or lacking evidence | Cleanup job/retention/hold ambiguity. |
| **Restore reactivation failures** | Raw data resurrected during test restores | Deletion/correction ledger not applied. |
| **Vendor evidence backlog** | Missing scoped confirmation of SaaS copies | Contract/capability gaps. |
| **Fixture incident containment delay** | Time to block publication/credential impact | Ineffective runbooks or IAM rollback. |
| **Unauthorized fixture download attempts** | Out-of-scope actors trying to fetch artifacts | Shared links, permissions, account compromise. |

### Measure without leaking new data

Metric labels should use **`fixtureRef`, tier, `categoryRef`, `environmentRef`, `policyVersion`, `reasonCode`, and aggregate counts**. Never embed **real emails, phones, `customerRef`, or raw tokens** into dashboards and alerts. For record-level incident investigations, use **case-scoped `evidenceRef`** and separate authorization.

### Avoid misleading KPIs

A team can hit "100% synthetic fixtures" by writing `sourceMode=SYNTHETIC` in YAML while still containing copied production addresses. Base KPIs on **verified provenance/scan coverage and runtime copy controls**. "0 scanner findings" is equally insufficient if the detector cannot inspect PDFs, images, or packed archives.

## 43. End-to-end test matrix for Fixture classification

| Scenario | Required outcome |
| --- | --- |
| Handcrafted T0 order-status fixture | Contains only allowed fields, no real PII/secrets. |
| Fixture factory adds email though test does not need it | Exact fieldset/contract test FAILS. |
| Developer uses an email domain capable of real delivery | Contact validation/egress policy requires fix or blocks. |
| Test tries sending SMTP/SMS to a real endpoint | Network/send-stub gate DENIES. |
| Fixture contains a real active API key | Secret scan blocks publish; incident assessment. |
| Inert secret canary in a negative test | Valid scoped exception/evidence, never repository-wide ignore. |
| Recorded HAR contains an `Authorization` header | Quarantine; strip raw values before promotion. |
| Mock response recorded from production CRM | Source provenance must not self-claim synthetic. |
| Faker generator collides with real linkable user ID | Collision/linkability review, never auto-downgrade. |
| Stable deterministic seed reused across tenants | Test isolation catches conflict/cross-tenant join. |
| SQL seed missing foreign key mapping post-masking | Referential integrity test fails; never keep raw ID to fix. |
| JSON fixture adds `$.customer.identityNumber` | Unknown path blocks/reviews and increments schema version. |
| Free-text ticket contains format-valid fake ID number | Detector flags per coverage; owner reviews synthetic validity. |
| Free-text ticket contains real name/PII not matching regex | Semantic/content reviewer may catch; scan limits documented. |
| PDF has black rectangle over hidden PII text | Underlying-content test fails. |
| Sample image contains real EXIF GPS | Metadata scan/cleanroom generator review fails. |
| ZIP contains nested SQL dump outside manifest | Archive enumeration detects unknown child file. |
| Encrypted fixture unreadable by scanner | `DECRYPT_UNAVAILABLE`, not `CLEAN`. |
| Scanner scans only a 10% subset | Coverage state reflects sampling, not 100%. |
| Production-derived data deletes email yet keeps quasi-IDs | Re-identification assessment blocks auto-downgrade. |
| Production subset keeps real `customerRef` | T2/restricted handling or generate fresh synthetic ref. |
| Source schema changes while fixture manifest keeps old digest | Artifact/version binding rejects stale approval. |
| T2 fixture enters local dev workspace | Policy blocks or requires scoped exception. |
| T2 used in untrusted PR CI | Never expose file or sensitive credentials. |
| CI job runs mock payment yet production endpoint is configured | Network policy blocks side effects and alerts. |
| Testcontainers stopped yet persistent volume remains | Cleanup verification detects orphaned copy. |
| CI test fails and prints full entity into JUnit XML | Output artifact scan fails/quarantines before publish. |
| Screenshot from real account lands in Allure | Artifact classification detects PII and blocks upload. |
| Error tracker auto-attaches request bodies | Telemetry path detected and restricted. |
| AI coding assistant fed T2 fixture | Recipient policy denies unless approved. |
| New UI testing SaaS captures videos/screenshots | Vendor/region/retention review prior to supplying data. |
| Private fixture repo forked externally | Inventory/incident handles copies per evidence; cannot auto-delete. |
| Git HEAD deleted raw file while old commit remains | Do not report verified history deletion. |
| T2 fixture expires, scheduled job still regenerates it | Expiry/purpose gate blocks new generator/runs. |
| QA restores old snapshot containing deleted contact | Restore-time current decision reconciliation before serving. |
| Full backup and incremental backup have different labels | Restore-point handling covers all recoverable data. |
| Vendor API lacks physical erasure proof | Honestly record provider-attested/unknown scope. |
| Test role lacking read permission downloads T3 fixture | DENY, metadata-only audit. |
| T0 dataset mixed with raw T3 inside a ZIP | Bundle cannot retain T0 label; block/separate. |
| Masked output fails to preserve enough business invariants | Utility test fails; improve synthetic rules rather than dropping masking. |
| Tokenization mapping vault included in report | Scanner/copy access policy detects and prevents. |
| Synthetic fixture uses reserved domain yet system sends live | Sandbox egress controls still block outbound. |
| Demo artifact uses image with real customer data | Pre-publish review fails; replace with synthetic. |
| Classification decision lacks owner/purpose | `RESTRICT_AND_REVIEW`, no public/shared export. |

### Layered test split

**Unit:** fixture factories, schema/field allowlists, deterministic IDs, ref integrity, and classification rules. **Integration:** SQL seeds, Testcontainers, network isolation, auth roles, secret scanners, artifact publishers, and copy registries. **End-to-end:** synthetic/tier-appropriate data flowing through **repo → CI → database/API/broker/UI/AI → logs/reports/SaaS → cleanup** with negative access and disposition tests.

### "No leak" testing must state its scope

It is impossible to prove zero hidden copies anywhere using a single regex or one runner test. Explicitly state **scanner coverage, allowed file formats, inspected sinks, timestamp, and observability**; where providers cannot be queried internally, state the limitation and matching evidence type.

## 44. Case study: delivery platform test fixture suite

A Spring Boot team manages orders, customer profiles, support tickets, and carrier/CRM SaaS integrations. They want to improve integration tests, yet currently hold a mix of datasets.

### Current state

~~~text
application:
  services: order-service, customer-service, shipping-service, support-service
  storage: managed PostgreSQL + object storage + Kafka
  environments: developer laptops, shared CI, QA, staging, vendor demo

fixture A: orders-basic.json
  hand-written orderRef, state, timestamps
  no contact/email/phone fields
  stable seed per test suite

fixture B: customers-masked.csv
  source: exported production customers table
  email replaced with hash(customerEmail)
  name changed to "Test User"
  birthDate, postcode, customerRef, orderHistory still real
  masked in a developer laptop script

fixture C: carrier-error.har
  recorded from production HTTP client
  contains Authorization header and query with customer phone
  stored under src/test/resources

fixture D: identity-verification.pdf
  actual customer document with black rectangle covering visible ID
  original text layer and PDF metadata not inspected

fixture E: kafka-order-events.jsonl
  exported from production broker
  includes before/after images, customerRef and contact fields
  kept in CI DLQ for replay tests

fixture F: synthetic-shipment-scenarios.json
  generated from schemas and hand-crafted state patterns
  uses fake non-deliverable email domain
  one test mistakenly hits real SMS vendor endpoint

fixture G: ai-support-evaluation.json
  prompts copied from recent customer tickets
  expected answers include snippets of real messages
  sent to third-party AI evaluation SaaS

shared infrastructure:
  CI runner stores JUnit reports and UI screenshots for a long default period
  one QA job restores a full production DB snapshot for each release
  test database occasionally reused across tenants
  test logs have raw HTTP body capture enabled
  developer assistant may read files in the workspace

events:
  new column identityDocumentRef added to OrderEntity
  privacy team approved contact-data deletion for one subject
  carrier credentials recently rotated after a leak
  vendor demo is scheduled for external participants

team proposal:
  mark entire src/test/resources as SYNTHETIC
  allow all fixtures in CI because only tests read them
  consider hashing/masking enough to call data anonymous
  delete fixture files from main branch after demo
  keep original production snapshot in case a bug returns
~~~

### Tasks

1. Classify A–G by **source/provenance, content categories, tier, and action**; flag `UNKNOWN`.
2. Identify **unnecessary data fields per test**, proposing projections/synthetic reproductions.
3. Evaluate whether **hashing email and keeping stable `customerRef`** suffices to reduce linkability.
4. Check **PDF hidden text/metadata, HAR auth headers, and Kafka before/after records**.
5. Design **CI gates** for untrusted PRs, trusted CI, and shared QA.
6. Choose how to **replace the QA production snapshot** with synthetic/approved subsets.
7. Evaluate **network egress, SMS/email/payment side effects**, and secret handling.
8. Describe how to handle the **AI evaluation SaaS** when prompts contain real tickets.
9. Identify copies across Git history, caches, logs, screenshots, brokers, DB volumes, and vendors.
10. Design **fixture manifests, owners, purposes, digests, classifications, approvals, expirations, and copy graphs**.
11. Handle the **deletion/correction ledger** when restoring older snapshots.
12. Write **negative tests** ensuring T2/T3 never enter PR CI or demos.
13. Establish **incident response** for carrier credentials/PII already inside fixtures.
14. Propose metrics and "safe within scope" evidence instead of "clean scanner".

## 45. Reference solution guide for the scenario

### Step 1 – Classify each fixture accurately

| Fixture | Assessment | Action |
| --- | --- | --- |
| **A: orders-basic.json** | T0 candidate – handcrafted synthetic, PII-free if verified | Review schema/seed/collisions; use in unit/CI. |
| **B: customers-masked.csv** | T2/possibly higher handling – production-derived, keeps quasi-IDs/stable keys | Quarantine from shared use; review source/transform/linkability; never call anonymous. |
| **C: carrier-error.har** | T3/unknown-sensitive – raw production traffic with `Authorization` | Block commit/publish, assess credential impact, build fresh synthetic mock. |
| **D: identity-verification.pdf** | T3 raw identity data until verified otherwise | Do not share; enforce strict policy; create completely synthetic document for tests. |
| **E: kafka-order-events.jsonl** | T3 raw production-derived event history | Restrict, replace with minimal synthetic versioned events, clean DLQ/copies. |
| **F: synthetic-shipment-scenarios.json** | T1 candidate – fake content yet flow has real side effect | Block outbound SMS, enforce test-only credentials and environment policy before approved use. |
| **G: ai-support-evaluation.json** | T3/production-derived tickets despite prompt framing | Halt vendor transfer if unapproved, inventory copies, build synthetic evaluation set. |

**Do not downgrade the entire directory** just because fixture A is clean. B–G carry distinct risks by source/content/recipient; tiers must bind to **exact artifact versions**, not a single blanket label across all test resources.

### Step 2 – Replace real data with genuinely needed test signals

For B, if the test targets **sorting, pagination, or state transitions**, only **synthetic keys, statuses, timestamps, and bounded categories** are needed. If the test needs specific data constraints, generate **synthetic correlated rows** with fresh FK mappings; do not keep real `birthDate`/`postcode`/`orderHistory` if unnecessary.

For C, keep **HTTP method, route template, status/error code, and timeout behavior** instead of raw headers/bodies. For D, build a **synthetic PDF with a controlled fake text layer** and test watermark. For E, use a **minimal Kafka event fixture** with `eventId`, `orderRef`, `eventType`, `eventVersion`, and ordering to test replay.

### Step 3 – Isolate environments and block side effects

Untrusted PR CI receives only **verified T0**; integration CI runs synthetic data inside test containers. Use network denies or mock providers so tests never send **real SMS/emails/payments/webhooks**. For F, a test email domain is insufficient if the SDK still calls a production endpoint; enforce **test-only credentials, route allowlists, and egress controls**.

### Step 4 – Govern source-derived exceptions

If a bug cannot be simulated synthetically, the data owner creates an **exception** specifying source scope, fields, records, purpose, transformation, privacy risk review, recipient/environment, expiry, and copies. T2/T3 data stays in isolated QA with **strict permissions and TTL**, never placed in local repos or demos.

### Step 5 – Triage emitted artifacts

For C/D/E/G, inspect **Git history/forks, CI caches/logs/reports, screenshots, broker replays/DLQs, object versions, QA snapshots, developer laptops, and AI vendor records**. If the carrier credential in the HAR remained valid or potentially usable, coordinate with its owner to verify post-leak revoke/rotate status. Never claim a secret could not have been compromised merely because it was just rotated.

### Step 6 – Restores/deletions

QA must not restore full production DBs as shared seeds. When restoring for an authorized purpose, do so in an **isolated recovery/test environment**, enforce **current deletion/correction/hold decisions** before serving, and protect all copies. Once a user requests contact deletion, deleting the current source does not render old snapshots harmless.

### Step 7 – AI evaluation

Stop using raw customer ticket prompts without authorization; identify the vendor recipient, region, retention, and copies; create **synthetic evaluation prompts and expected answers** of equivalent difficulty without reusing customer stories/names. If using a production-derived eval set under exception, require risk/recipient approval and the proper handling tier.

### Step 8 – Verification and honest reporting

Create manifests for A–G and every transformed version; run **schema allowlists, content+metadata scans, referential integrity, collision/linkability tests, negative environment checks, network egress tests, and output artifact scans**. Report status per copy: **`QUARANTINED`, `SOURCE_REPLACED`, `ACCESS_RESTRICTED`, `DISPOSITION_PENDING`, `PROVIDER_ATTESTED`, or `VERIFIED_IN_SCOPE`**.

### Step 9 – Completion criteria

Demos or CI sharing may proceed when **only verified T0/T1 matching the purpose** enter them; every T2/T3 has dedicated scope/owner/approval/lifecycle; no known raw leaks remain in checked results; and unhandled copies are explicitly documented. **Never treat "deleted on main branch" as proof of deletion across all Git history or vendors.**

## 46. Anti-patterns and fixes

| Anti-pattern | Why unsafe or insufficient | Improvement |
| --- | --- | --- |
| Treating the test folder as PUBLIC | Directories say nothing about source/content | Classify per artifact/field/version. |
| Assuming staging data is low-sensitivity | Could be a full production copy | Preserve source sensitivity, purpose, and controls. |
| Naming a file `fake_customers.csv` and assuming it is fake | File may be a production export | Provenance/scan/owner evidence. |
| Assuming hashed emails are anonymous | Easy to guess and join across datasets | Linkability review, scoped tokenization, or synthetic. |
| Replacing names with "Test User" as sufficient masking | Postcode, dates, history, and free text remain | Field necessity/independent privacy assessment. |
| Keeping real stable `customerRef` to test FKs | Can trace back to real records | Scoped synthetic refs and referential integrity mapping. |
| Assuming Faker's random phone numbers are safe | Can collide with real numbers and send SMS | Inert values, mock/deny outbound. |
| Using real API keys because integration tests need them | Credentials can leak and be abused | Test-only scoped keys/secrets manager/sandbox. |
| Putting real credentials into negative tests | Creates unnecessary exploitability | Inert canaries with zero live validity. |
| Hardcoding identical seeds in a shared DB | Tests can overwrite/cross-read fixtures | Run-specific namespaces and cleanup. |
| Copying a production dump to a laptop to mask it | Creates broad-access raw local copy | Restricted staging + projection/transform. |
| Treating all stat-synthetic outputs as safe | Models can memorize rare records | Privacy/utility risk evaluation. |
| Publishing because scanner says CLEAN | May miss OCR/JSON/archives/decryption | Coverage state + reviewer + policy. |
| Ignoring EXIF/text layers | Files hide PII outside rendered visuals | Content/metadata inspection. |
| Extracting real HARs into mocks | Headers/queries/bodies hold tokens/PII | Construct synthetic recordings from contracts. |
| Changing only response body while keeping `Authorization` | Mock still contains secret | Whole request/response allowlist. |
| Marking an entire folder T0 for one fake file | Bundle containing T3 gets misclassified | Per artifact/version + highest accessible handling. |
| Labeling via comments without enforcement | CI still publishes raw artifacts | Policy gates + runtime controls. |
| Not versioning fixture manifests | New fields reuse stale approvals | Exact digest/schema/generator binding. |
| Running untrusted PR CI with T2 fixtures | Contributor code can read/exfiltrate | T0-only and zero production credentials. |
| Assuming Testcontainers makes datasets safe | Containers holding raw data remain sensitive | Synthetic seeding and isolation. |
| Assuming container stopped means data erased | Volumes/caches/snapshots can persist | Clean up and verify across copies. |
| Letting tests hit production endpoints | Live side effects on real people | Network deny + mocks + sandboxes. |
| Testing only the happy path | Leaks occur in errors, retries, reports | Negative paths and output scans. |
| Debug-logging full responses for convenience | Creates copies in logs/vendors | Metadata-only structured events. |
| Disabling scanners due to canary false positives | Lets real secrets/PII slip through | Scoped suppressions with owners/reviews. |
| Putting raw customer data into snapshot tests | Snapshots get shared/committed | Synthetic fixtures and exact fieldsets. |
| Not scanning nested ZIPs/packages | Hidden dumps or metadata can leak | Enumerate all entries + format-aware inspection. |
| Assuming binary fixtures hold no PII | PDFs/media/SQLite can store extensive data | Format-aware classification/coverage. |
| Sending T2 fixtures to unreviewed coding assistants | New recipient/region receives data | T0 reproduction or approved tooling. |
| Infinite retention in case a bug returns | Purpose expired, access creep | Purpose-limited expiry/renewal. |
| Deleting at Git HEAD = deleting all copies | History/forks/caches remain | Incident copy inventory/remediation. |
| Wiping entire QA backup for one deletion request | Can break recovery/holds/other data | Per-record/copy decisions + restore reconciliation. |
| Destroying a shared key to erase one record | Can affect unrelated data assets | Scope/copy/dependency review. |
| Revoking OAuth API and assuming vendor copies vanished | Previously synced data remains | Vendor disposition workflow/evidence. |
| Treating a masking percentage as anonymity | Ignores uniqueness/linkability/inference | Content/privacy threat assessment. |
| Measuring only files with YAML | Manifests can be stale/wrong | Verified provenance and actual test outputs. |
| Flipping T3 to T0 just to pass a CI gate | Bypasses classification authority | Independent approval/audit, deny downgrades. |
| Using T0 test coverage to claim T2 safety | The two tiers carry distinct risks | Bind test scope/assurance to exact artifacts. |

## 47. Self-assessment checklist before using a fixture

- Do I understand a **fixture** can be a file, database state, message, mock, image, report, or runtime copy?
- Have I defined the **testing purpose** and why each field/record is necessary?
- Can I distinguish **handcrafted synthetic, generated fake, production-derived, masked, pseudonymized, anonymized, and recorded traffic**?
- Do I refuse to treat **dev**, **test**, or **`src/test/resources`** as automatic label downgrades?
- Do I know **T0/T1/T2/T3/TX** are only illustrative handling tiers, not substitutes for content classification and recipient rights?
- Does the fixture have **`sourceRef`, `ownerRef`, `purposeRef`, `schemaVersion`, generator/transform version, and exact artifact identity/digest**?
- Do I have verified **provenance assurance**, not merely a synthetic claim in metadata?
- Do I recognize data can link via **IDs, quasi-identifiers, rare records, timestamps, joins, and auxiliary data**?
- Do I refuse to treat **hashing emails or deleting names** as proof of anonymity?
- Have I inspected nested JSON, free text, attachments, PDF text layers, images/EXIF, archives, and source recordings?
- Does the scanner report **coverage, detector limitations, and unsupported/decrypt failures** instead of a vague `CLEAN` flag?
- Does an unknown-source or insufficiently scanned fixture carry **`REVIEW_REQUIRED` and a protection floor**?
- Do I prioritize generating **synthetic fixtures from scenarios/contracts** over raw production dumps?
- Does the fixture factory generate only **needed fields**, not full `CustomerEntity` objects or entire DB rows?
- Do synthetic emails use **reserved test domains** and avoid sending real mail?
- Do phone/SMS/payment/webhook tests have **sandboxes, mocks, or outbound network denies**?
- Are deterministic test identifiers prevented from being used as **credentials or ownership proofs**?
- Do parallel test runs have namespaces/scopes so **records are never shared across tenants/jobs**?
- Do SQL seeds enforce foreign keys/business constraints without embedding raw PII/secrets?
- When production-derived data is required, is there **source owner/exception/purpose/scope/expiry/region/access approval**?
- Is raw staging **inventoried, protected, logged safely, and disposed of**, never masked on developer laptops by default?
- Do transformations include **field projection, masking/tokenization, free-text/media handling, and linkability tests**?
- Are masked outputs **verified for data utility** without automatically downgrading labels as a result?
- Do I classify **source artifacts, derived artifacts, and copies** separately?
- Do Testcontainers/container volumes have **cleanup verification**, not just stopping containers?
- Are test jobs blocked from connecting to production DBs/real external providers?
- Do untrusted PR runners receive only **permitted fixtures**, with zero T2/T3 or secrets?
- Does CI enforce **pre-publish gates** for manifests/provenance, schema drift, scanners, and destination policies?
- Does CI scan **post-test** across JUnit XML, screenshots, logs, videos, exports, and archives?
- Do test failure messages avoid dumping entire fixtures/SQL bind values/response bodies?
- Are HTTP recordings free of `Authorization`/`Cookie` headers and real customer payloads?
- Do Kafka/DLQ/replay, GraphQL/gRPC test files, and AI tool responses contain **minimal fields**?
- Do UI/demo/AI evaluations use only fixtures suited to their **audience and third-party recipients**?
- Have I accounted for **IDE plugins, cloud coding assistants, issue tickets, and code review attachments** as potential copy recipients?
- Have fixture packages/public samples been checked for **nested files, old versions, and artifact caches**?
- Do caches/object versions/backups/QA exports have owners, approved recipients, and retention?
- When T2/T3 fixtures reach end of purpose, is there **expiry/renewal and per-copy disposition evidence**?
- When restoring old backups, is there **current deletion/correction/hold reconciliation** before serving?
- Do I understand **deleting at HEAD does not erase Git history/forks/vendor copies**?
- If real secrets are discovered, is **revoke/rotate and access exposure** evaluated rather than only deleting files?
- Is there a runbook to **contain, inventory copies, reclassify, remediate, and verify**?
- Do reports avoid logging raw PII just to prove a detector found PII?
- Do tests cover **negative tier/environment access, unknown fields, scanner failures, hidden media content, outbound side effects, and stale approvals**?
- Do metrics measure **verified provenance, classification coverage, residual linkability risk, artifact leakage, and cleanup**, not just fixture counts?
- Can I explain **who approved a fixture, which version, for which test, where, to whom, and for how long**?
- Can I prove a fixture has **appropriate test content, valid provenance and protection level, authorized recipients, and governed copy lifecycle** within available evidence?

## 48. Minimum implementation package and learning outcomes

A team adopting **Test fixture classification** in its development workflow should maintain four reviewable artifact groups:

1. **Fixture inventory and versioned manifests:** `fixtureRef`, exact digest, source/provenance, data categories/labels, tier, owner, purpose, generator/transform, and schema version.
2. **Policy and approval workflow:** allowed tiers per environment, recipient/region/action rules, production-derived exceptions, CI gates, scanner coverage, and safe fallbacks when `UNKNOWN`.
3. **Technical verification:** synthetic factories, SQL seed/JUnit/Testcontainers examples, schema/field allowlist tests, privacy/linkability and utility checks, network isolation, and CI artifact scans.
4. **Lifecycle and incident evidence:** copy graphs across Git/CI/QA/logs/SaaS/backups, retention/expiry, current deletion/correction reconciliation, actual disposition, and secret/PII leakage runbooks.

Without **(1)**, you cannot know where data came from or which version an approval covers. Without **(2)**, people can type "fake" to slip past builds. Without **(3)**, policies fail to verify actual runtime bytes. Without **(4)**, sensitive data lingers in artifacts long after tests end or bugs are fixed.

### Learning outcomes to achieve

Learners can **classify fixtures by provenance and content**, explain why synthetic/masked/pseudonymized/anonymized differ, select **T0/T1/T2/T3/TX** by scenario and approved environment, preserve test realism via factories/SQL seeds without real PII, build **manifest JSON, policy YAML, SQL catalogs, CI gates, JUnit verification, and Mermaid workflows**, control artifacts/logs/media/AI/vendors, and execute **retention, deletion, restore reconciliation, and incident response** with evidence.

**Conclusion:** Test fixture classification is part of **data protection by design**, not merely naming sample data. A fixture is genuinely fit for use only when it has **clear provenance, minimal content, verified classification and provenance assurance, purpose-aligned permissions/recipients, bounded environments, and a managed copy lifecycle**.
