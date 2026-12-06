# Classifying Sensitive Data Before Processing

## 1. Objectives and Context

In the **DATA_PROCESSING** module, a pipeline typically reads data from files, databases, APIs, or message brokers, then normalizes, filters, transforms, groups, joins, and aggregates it using Java Collections, the Stream API, or a distributed batch/streaming system. Every operation can cause data to appear in an additional location: logs, caches, window states, checkpoints, intermediate tables, error messages, and final outputs.

If the data includes customer emails, identifiers, payment information, or access tokens, processing it under the same rules as public data creates risks of leakage, unauthorized access, and misuse. Therefore, the pipeline must **identify, classify, and label data before performing business transformations**. Performing the minimal read needed to recognize the data type must take place in a zone with appropriate access permissions.

After this lesson, learners will be able to:

- Distinguish between **sensitive data category** (why protection is needed) and **classification level** (how strictly it must be controlled).
- Inventory sources, fields, and data flows; classify by content, usage context, and combinability.
- Enforce classification rules at the ingestion boundary and propagate labels across filter, map, join, group, and aggregate steps.
- Choose data minimization, access restrictions, encryption, masking, tokenization, or pseudonymization measures according to policy.
- Test schema drift, unclassified data, free-text fields, and data stored in state/checkpoints.

> **Core Principle:** Do not decide where data is allowed to go based solely on its Java type (`String`, `long`, `Map`), column name, or the fact that it has already undergone a transformation. Decisions must be based on classification, processing purpose, access roles, and applicable policy.

## 2. What Is Data Classification?

**Data classification** is the process of determining the content and context of a dataset or data field, then attaching metadata that helps the system select the protection level, allowed processing locations, retention period, and export conditions.

Two classification dimensions often go together, though they are not synonymous:

| Dimension | Question | Example |
| --- | --- | --- |
| **Data category** (*category*) | What does the data contain or reveal? | Personally identifiable information, financial data, authentication secrets, health data, business secrets |
| **Sensitivity level** (*classification level*) | How severe are the consequences if exposed or misused? | Public, internal, confidential, strictly restricted |

An organization might define the following four illustrative levels; exact level names and actions must come from the organization's policy:

| Level | Reference Meaning | Example | Typical Controls |
| --- | --- | --- | --- |
| **PUBLIC** – Public | Approved for public release | Published product descriptions | Integrity, provenance, and version controls |
| **INTERNAL** – Internal | Shared only within the scope of work | Internal SKU codes, unpublished operational metrics | Authentication, reader restrictions, sharing controls |
| **CONFIDENTIAL** – Confidential | Disclosure could affect individuals or the business | Customer emails, transaction amounts tied to an account | Least privilege, encryption, access logging, data minimization |
| **RESTRICTED** – Strictly Restricted | Requires the strictest processing conditions | Active passwords/tokens, private keys, specially sensitive information | Isolation, secret management, prohibition on raw export, specific access approval |

**A label is a governance attribute**, not proof that the data is already safe. For example, an email string remains personally identifiable data even when encrypted for storage. A hashed value can also continue to be linkable to an individual when used as a stable key.

### Data Groups to Identify

- **Direct identifiers:** name, email, phone number, ID document number, address, account number tied to a person.
- **Indirect identifiers and behavioral data:** IP, device ID, cookie ID, precise location, transaction history; combining multiple fields can identify a person even when each individual field seems harmless.
- **Financial and transaction data:** account numbers, payment details, revenue per customer, payment information depending on usage.
- **Information requiring special protection:** health data, biometrics, information related to children, or other sensitive data categories under applicable law and policy.
- **Authentication/system secrets:** passwords, API keys, access tokens, session cookies, private keys, connection strings containing credentials.
- **Business secrets:** unpublished source code, pricing strategies, partner customer data, business forecasts.
- **Unstructured content:** free-text notes, file attachments, images, logs, JSON payloads; these may contain sensitive data outside the expected schema.

Not every field with the same name has the same sensitivity level. A published product's `id` differs from a user's `id`. A country-level `location` may be handled differently from precise GPS coordinates. Both **semantics, linkability, and business context** must be considered.

## 3. Why Classify Before Normalization and Transformation?

Late classification can allow sensitive data to enter places that are hard to control:

1. The entire record is written with `log.info("{}", event)` before a token is detected.
2. A `join` combines purchase history with a contact directory, making the resulting dataset more sensitive than either source alone.
3. `groupingBy(customerId)` stores customer IDs in keyed state, checkpoints, and spill files.
4. A parsing error sends the raw payload to a dead-letter queue without encryption or access restrictions.
5. A batch job writes a temporary CSV file to shared storage; a downstream processor reads unnecessary data.

**Pre-processing classification** means attaching labels right at the ingestion boundary or immediately after minimal decryption inside a trusted zone, before distributing data to business processing components. It does not mean the system can know the content without reading any bytes: the classification component itself must still be protected appropriately for raw data.

~~~text
Source / schema contract
          |
          v
    Trusted ingestion gate
  - verify source/schema
  - minimal read, classify
  - block/quarantine unknown fields
          |
          v
  Attach labels + check policy
          |
          +--> Only allowed to process in appropriate zone
          |          |
          |          v
          |     Minimize / mask / tokenize
          |          |
          |          v
          |   filter -> map -> join -> aggregate
          |          |
          |          v
          |   Re-evaluate derived labels
          |          |
          |          v
          |   Check permissions before sink
          |
          +--> Unknown / policy violation
                     |
                     v
              Safe quarantine + alert
~~~

Quarantine is also a location containing potentially sensitive data; it must not be treated as a public zone simply because a record was rejected.

## 4. Inventorying and Labeling at Multiple Levels

Before implementation, answer: where does the data come from, who owns it, what fields does it contain, what purpose is it used for, where can it be stored, and who is permitted to access it?

An inventory table for a sales transaction pipeline:

| Field | Data Category | Example Initial Level | Where Is It Used? |
| --- | --- | --- | --- |
| `eventId` | Technical event ID | INTERNAL | Deduplication, tracing via an ID that contains no personal info |
| `customerId` | User identifier | CONFIDENTIAL | Joins in a controlled zone, protected state |
| `email` | Direct identifier | CONFIDENTIAL | Only tasks that need to contact the customer |
| `sku` | Internal product code | INTERNAL | Product-level statistics |
| `amountCents` | Transaction value | CONFIDENTIAL | Aggregation in an authorized zone |
| `paymentToken` | Payment reference token usable for operations | RESTRICTED if capable of access/payment | Authorized payment service |
| `accessToken` | Active authentication secret | RESTRICTED | Should not enter the analytics pipeline |
| `note` | Free text that may contain personal data | Temporarily RESTRICTED until inspected | Separate processing and classification zone |

A **dataset-level** label indicates the minimum level required to protect the entire table or topic; **field-level** labels help apply policies more precisely. For nested JSON data, **path-level** labels such as `customer.contact.email` are needed. Some systems also require record-level labels, because two events sharing the same schema can contain content of different sensitivity levels.

Useful metadata documentation should include:

- Schema identifier/version, data source, and data owner.
- `classification_level` and `categories` for the dataset/field.
- Approved processing purposes, allowed processing zones, and permitted sinks.
- Access policy, retention period, deletion requirements, and downstream handling details.
- Classification rationale, confidence score when automated detection is used, and the person or process approving changes.

Metadata should be versioned alongside the schema. When a new field is added, the pipeline should not silently treat it as `PUBLIC` merely because it lacks a label.

## 5. How to Identify Sensitive Data

Multiple methods should be combined because no single detector covers every situation:

| Method | Strengths | Limitations |
| --- | --- | --- |
| Schema contracts and data catalog | Has clear ownership, verifiable in CI, low ambiguity | Can drift from actual payloads |
| Rules by field/source name | Fast for `email`, `password`, `token` | Misleading names, misses generic field names |
| Value/pattern format checks | Recognizes certain phone, email, and key patterns | Prone to false positives/false negatives; a valid pattern alone does not prove sensitivity |
| DLP/NLP detectors in text | Useful for notes, logs, free-form documents | Requires accuracy evaluation, has language and context limitations |
| Data owner review | Understands purpose, regulations, and business impact | Does not scale automatically at event speed if done manually |

**Safe strategy:** use labels from an approved schema as a starting point, check for schema drift and anomalous values inside a trusted zone, then block or route unknown data to quarantine. A temporary `RESTRICTED` label can be applied when undetermined; whether to continue processing or block must be governed by policy.

Do not store raw suspicious strings in alert logs. Instead, log the schema ID, field name, violation type, approved event ID, and count metrics. If samples are needed for investigation, store them separately under strict access controls and retention limits.

## 6. Java 17 Example: Checking Labels Before Using the Stream API

The following example implements a **static classification contract** for sales data. Fields not yet in the schema are rejected before aggregation. The pipeline only uses SKU and amount inside an authorized processing zone; email, customer ID, and token are excluded from the intermediate records of this task.

> The example uses `Map<String, ?>` for readability. In a real system, the schema registry, validation, data catalog, and access control must ensure metadata cannot be arbitrarily modified from a sender's payload.

~~~java
import java.util.*;
import java.util.stream.Collectors;

public final class ClassifiedSalesPipeline {
    enum Level { PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED }
    enum Category { PERSONAL, FINANCIAL, CREDENTIAL, BUSINESS }

    record Rule(Level level, Set<Category> categories) {
        Rule {
            Objects.requireNonNull(level);
            categories = Set.copyOf(categories);
        }
    }

    // Approved by the data owner; versioned alongside the source schema.
    private static final Map<String, Rule> SCHEMA = Map.of(
        "eventId", new Rule(Level.INTERNAL, Set.of()),
        "customerId", new Rule(Level.CONFIDENTIAL,
                Set.of(Category.PERSONAL)),
        "email", new Rule(Level.CONFIDENTIAL,
                Set.of(Category.PERSONAL)),
        "sku", new Rule(Level.INTERNAL,
                Set.of(Category.BUSINESS)),
        "amountCents", new Rule(Level.CONFIDENTIAL,
                Set.of(Category.FINANCIAL)),
        "accessToken", new Rule(Level.RESTRICTED,
                Set.of(Category.CREDENTIAL)),
        "note", new Rule(Level.RESTRICTED,
                Set.of(Category.PERSONAL))
    );

    // Contains only fields needed in the internal computation stage.
    // This record still contains confidential data: amountCents.
    record InternalSale(String sku, long amountCents) {}
    record ProductSummary(String sku, long count, long revenueCents) {}

    static Map<String, Rule> classify(Map<String, ?> row) {
        Objects.requireNonNull(row);
        if (!row.keySet().containsAll(Set.of("sku", "amountCents"))) {
            throw new IllegalArgumentException("Missing required field");
        }

        Map<String, Rule> labels = new HashMap<>();
        for (String name : row.keySet()) {
            Rule rule = SCHEMA.get(name);
            if (rule == null) {
                // Do not attach payload content to the exception.
                throw new IllegalArgumentException(
                        "Unclassified field: " + name);
            }
            labels.put(name, rule);
        }
        return Map.copyOf(labels);
    }

    static InternalSale projectInControlledZone(Map<String, ?> raw) {
        classify(raw); // Mandatory before any business processing.
        Object skuValue = raw.get("sku");
        Object amountValue = raw.get("amountCents");
        if (!(skuValue instanceof String sku) || sku.isBlank()
                || !(amountValue instanceof Long amount) || amount < 0) {
            throw new IllegalArgumentException("Invalid field type/value");
        }
        return new InternalSale(sku, amount);
    }

    // Output may only be released after evaluating release policy
    // for this specific summary table.
    static List<ProductSummary> aggregateForReview(
            List<Map<String, ?>> rawEvents, long minimumCount) {
        if (minimumCount < 2) {
            throw new IllegalArgumentException("Invalid minimumCount");
        }
        return rawEvents.stream()
                .map(ClassifiedSalesPipeline::projectInControlledZone)
                .collect(Collectors.groupingBy(
                        InternalSale::sku,
                        Collectors.summarizingLong(InternalSale::amountCents)))
                .entrySet().stream()
                .filter(e -> e.getValue().getCount() >= minimumCount)
                .map(e -> new ProductSummary(
                        e.getKey(),
                        e.getValue().getCount(),
                        e.getValue().getSum()))
                .toList();
    }
}
~~~

Key takeaways from the example:

1. `SCHEMA` assigns a **category** and **level** to each field. `classify()` inspects every received field; unapproved new fields are blocked.
2. `projectInControlledZone()` creates only the data needed for the statistics task, without passing the entire event into subsequent `map`, `groupingBy`, and state operations.
3. `amountCents` remains confidential data inside `InternalSale`. Removing email or converting data into another record **does not automatically downgrade its classification**.
4. `aggregateForReview()` filters out groups with too few records as an example of an additional control. **A count threshold alone does not prove anonymity**: groups, outliers, and combinations with other data can still reveal information; risk assessment and policy approval are required before publication.

Constraints to finalize in real-world adoption: large monetary amounts need overflow-control strategies or appropriate numeric types; validate currency units, record types, schema versions, and business constraints; do not send unfiltered exceptions/payloads to shared logging systems. Tests must verify that unknown fields are rejected and sensitive data does not enter unauthorized outputs.

### Testing Schema Drift in Unit Tests

~~~java
import org.junit.jupiter.api.Test;
import java.util.Map;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ClassifiedSalesPipelineTest {
    @Test
    void rejectsUnexpectedSensitiveField() {
        Map<String, Object> event = Map.of(
                "sku", "P-01",
                "amountCents", 1_500L,
                "newSecret", "not-for-analytics");

        assertThrows(IllegalArgumentException.class,
                () -> ClassifiedSalesPipeline.projectInControlledZone(event));
    }
}
~~~

This test verifies **fail closed** behavior before transformation. Other tests should check valid data paths, error codes without secret values, approved schema changes, and sink policies.

## 7. Labels Must Follow Data Through Every Processing Step

Labeling at ingestion alone is not enough. The pipeline needs **label propagation** rules and re-evaluation of derived results:

| Processing Step | Classification Risk | Practical Rule |
| --- | --- | --- |
| Normalization `trim()`, uppercasing, date parsing | Does not remove identifiability | Keep the original sensitivity label |
| `filter()` dropping records | Remaining records still carry sensitive attributes | Keep labels for remaining fields |
| `map()` selecting fewer columns | Reduces data volume but may still retain identifiers | Compute labels from retained fields; assess inference risk |
| `join()` two sources | Combining sources may identify individuals or expose new relationships | Evaluate result label, join purpose, and permissions on both sources |
| `groupingBy()` by customer | Group keys and state may contain identifiers | Protect keys, map/state, checkpoints, and spill files accordingly |
| `aggregate()` | Small groups, outliers, or set intersections can infer individuals | Check thresholds, grouping, query outputs, and intended use |
| `distinct()`, sort, window, cache | May retain raw records in memory or on disk | Protect intermediate zones and set retention limits |
| Serialize, export, publish | Labels may be lost when crossing a new protocol | Enforce policy checks at data export boundaries |

A conservative rule is that the label of derived data is at least the highest level of the inputs that can influence the result, **until an approved assessment and de-sensitization mechanism is in place**. Do not downgrade a label simply because data was mapped, hashed, or aggregated.

For example, `COUNT(*) BY city` appears anonymous; if a city has only one customer in the dataset, someone with auxiliary data can still infer them. Similarly, an `emailHash` column can link multiple tables using the same hash value, so it still requires classification.

## 8. Choosing Controls Based on Processing Purpose

Classification is useful when it drives concrete actions at every boundary:

| Measure | When to Use | What to Remember |
| --- | --- | --- |
| **Data minimization** | A task only needs a few fields | Drop unnecessary data immediately after ingestion in a trusted zone |
| **Masking/redaction** | Display, logs, or reports need to preserve partial formatting | Do not show original data; masking does not necessarily prevent inference |
| **Pseudonymization** | Records must be linked while limiting exposure of direct identifiers | Mapping keys/tokens/HMAC keys must be managed; access must still be restricted |
| **Tokenization** | Replace secrets with references managed by a dedicated service | Tokens can remain sensitive if they allow actions or value retrieval |
| **Encryption in transit/at rest** | Protect data during transmission and in storage or checkpoints | Requires key management, authorization, and protecting decrypted data in memory |
| **RBAC/ABAC and sink policies** | Multiple roles, environments, data zones | Sensitivity level + purpose + role together determine access |
| **Retention and deletion** | Reduce lingering copies once purpose ends | Apply across replicas, state, checkpoints, DLQs, and intermediate outputs |
| **Audit and alerts** | Need to detect violations or investigate | Log minimal metadata; restrict payload exposure and log viewing rights |

Do not treat `SHA-256(email)` as an anonymity guarantee: emails have a guessable value space and stable hashes are vulnerable to dictionary guessing or correlation. HMAC with properly managed keys can reduce dictionary-guessing risk when a linking key is needed, but a stable HMAC value remains linkable data and must be classified. Rotating HMAC keys also affects joins, deduplication, state, and reprocessing.

**Anonymization** is a stronger goal than pseudonymization; it requires evaluating direct identifiability, indirect identifiability, cross-source linkage, and inference attacks. Do not assume that a single technical operation is enough to downgrade a label to `PUBLIC`.

## 9. Commonly Overlooked Locations in Batch, Streaming, and Distributed Systems

### Batch and Java Collections/Stream API

A job may write temporary files, heap dumps, stack traces, partition output files, or caches. `peek(System.out::println)` used during debugging frequently leaks entire records by accident. Java objects with auto-generated `toString()`, including records, can leak emails/tokens into logs if printed directly.

Steps like `sorted`, `distinct`, `groupingBy`, and `collect` can hold many records or keys in memory. When sensitive data is present in these structures, controlling job execution permissions, dumps, intermediate storage, and debug outputs is an essential requirement.

### Streaming, State, and Time Windows

State keyed by `customerId`, two-stream join buffers, late-arriving data, and window state can all contain personal data. State may be written to checkpoints or changelogs, even when the public sink only outputs aggregates.

All of the following must be classified:

- State keys, value state, list/map state, and timer metadata containing identifying information.
- Checkpoints/savepoints, state backends, changelogs, and backups; align retention with recovery capabilities.
- Error events, retry queues, dead-letter queues, rejected payloads, and replay logs.
- Data on other workers after rescaling, when the pipeline migrates keys to new partitions.

When event structures or data labels change, restore/replay logic must also be checked: an old record might be re-read under new processing rules; classification metadata must not be lost during migration.

### Continuity Across Boundaries

A topic properly labeled at the source does not guarantee that a CSV file exported by a job is also labeled. Every boundary crossing (service, host, bucket, data warehouse, partner, dev/test environment) requires verifying labels and data-receiving permissions. Apply encryption, least privilege, and policy enforcement at read points, processing points, temporary storage, and export points.

## 10. Practical Implementation Process

1. **Inventory:** map data flows from source to every sink, including error branches, backfill jobs, logs, and checkpoints. Identify the data owner and purpose of each step.
2. **Define taxonomy:** agree on data categories, sensitivity levels, policies, and rules for unknown labels; store in an approved catalog/schema.
3. **Label at ingestion:** check schema version, detect fields and data patterns, and mark trusted sources. Quarantine when unknown fields or policy violations are detected.
4. **Minimize data before transformation:** keep only fields needed for the task inside the appropriate processing zone; do not pass tokens or emails into a job that only computes product revenue.
5. **Propagate and re-evaluate labels:** protect joins, aggregates, windows, and derived outputs; assess small-group or linkable-data risks.
6. **Control sinks and storage:** match labels against sink capability, permissions, purpose, retention, and storage location; reject export if incompatible.
7. **Monitor and verify:** track drift, classification errors, rejected fields, and unauthorized access; re-verify when schemas or policies change.

Do not rely solely on a single Java function to guarantee security. Policy must exist across multiple layers: authentication/authorization mechanisms, storage configuration, secret management, schema approval workflows, telemetry, and integration testing.

## 11. Test Suite for Correctness and Security

| Scenario | Expectation |
| --- | --- |
| Event matches schema, fully labeled | Processed for intended purpose; only necessary fields continue |
| Payload adds `accessToken` or unknown field | Rejected or safely quarantined according to policy |
| Sensitive value inside `note` | Content inspector detects/quarantines per verified capability and policy |
| Missing metadata label or schema version | Not automatically treated as public |
| `join` creates new identifiability | Output label and permissions are re-evaluated |
| Aggregated group has only one record | Not exported per small-group protection policy |
| Parsing or retry error | Raw tokens/emails are not written to logs or broadly accessible queues |
| Checkpoints, state, spill files, DLQ | Appropriate access permissions, encryption, and retention period |
| Schema upgrade or old event replay | Labels mapped correctly; no unapproved downgrades |
| Export to sink not permitted for `CONFIDENTIAL` | Sink or enforcement step blocks it and logs audit metadata |

Beyond unit tests, integration tests should verify actual permissions on buckets/topics/databases and dead-letter queues; inspect logs after running synthetic events tagged with simulated sensitive values; and verify the pipeline after restarts and parallelism changes. Use synthetic data in tests—never copy real credentials or real customer data into fixtures.

### Pre-Run Checklist for Jobs

- [ ] Every source, field, error branch, state, and sink has an owner and classification policy.
- [ ] Rules for handling unlabeled fields are defined and tested.
- [ ] Data unnecessary for the purpose has been stripped from transformations and state.
- [ ] Keyed state, checkpoints, logs, DLQs, caches, and temporary outputs have appropriate protection.
- [ ] Joins and aggregates are re-evaluated for identifiability and inference risk.
- [ ] Sinks only receive data permitted by label, role, purpose, and retention.
- [ ] Schema changes, replays, and backfills do not bypass classification rules.
- [ ] Accountable personnel can trace label provenance and explain allow/block decisions.

## 12. Practice Scenario

A pipeline reads two topics:

- `orders`: `orderId`, `customerId`, `sku`, `amountCents`, `note`.
- `customer_profile`: `customerId`, `email`, `city`.

The business requirement is to publish **daily total revenue by SKU** for the operations team, without needing customer identity.

Analyze on your own:

1. Which fields are allowed into the revenue calculation branch? Is joining `customer_profile` necessary?
2. What sensitive data might `note` contain? Where should controls be placed before `map` or logging?
3. If `groupingBy(sku)` contains SKUs sold to only one customer, can the output label immediately be downgraded to `PUBLIC`?
4. When a streaming worker stores `customerId` and `note` in checkpoints, which components must be protected?
5. If a `paymentToken` field is added tomorrow, how should the pipeline handle events before classification rules are approved?

Typical approach: ingest data in a trusted zone, verify labels, **do not join profiles when unnecessary**, keep only `sku`, the timestamp needed for daily grouping, and `amountCents` in a controlled aggregation step; assess small-group risk and check permissions before export. `note`, `email`, `customerId`, and `paymentToken` must not enter the revenue calculation branch without a clear purpose and policy approval.

## 13. Summary

Sensitive data classification is an **input to pipeline design**, directly determining which steps data may pass through and where it may be stored. Pipeline builders must know the data category, sensitivity level, and processing purpose, then apply labels from ingestion, minimize data, maintain/evaluate labels across transformations, and verify at sinks.

For Java Collections, the Stream API, batch, and distributed streaming, the general principle is: **process only necessary data within authorized boundaries, protect intermediate data as well, and test that labels are never lost through joins, aggregates, state, checkpoints, or replays**. This is the foundation for all downstream security measures to operate on solid ground.
