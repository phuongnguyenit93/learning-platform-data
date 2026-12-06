# Passing Only Necessary Attributes Through Each Stage

## 1. Why Can a Pipeline That Computes Correct Results Still Be Insecure?

In the **DATA_PROCESSING** module, a pipeline typically executes **normalize → filter → transform → join → group → aggregate**, combining Java Collections and the Stream API. Input data may contain customer names, emails, phone numbers, shipping addresses, account IDs, and transaction details. However, the final report only needs **order count and total revenue by region**.

If the entire `CustomerOrder` object is passed through every step, stages that do not need emails or addresses can still:

- Write them to logs when an exception occurs.
- Hold them in queues, caches, checkpoints, or temporary files.
- Transmit them over the network during joins, shuffles, or repartitions.
- Accidentally serialize the full object into a topic, API response, or reporting warehouse.
- Expand the scope of components and personnel with access to sensitive data.

**Core principle:** *each stage receives, retains, and outputs only the attributes required for its defined task*. This principle is commonly called **data minimization**, **field-level projection**, and **least privilege** at the access level. It does not replace encryption, authorization, or data retention controls, but it reduces the blast radius if a component fails or is compromised.

### Learning Objectives

After this lesson, you will be able to:

1. Identify which fields are actually needed at each step of normalization, filtering, joining, deduplication, and aggregation.
2. Design dedicated DTOs or schemas for each boundary instead of passing wide multi-field records everywhere.
3. Use the Java Stream API to **project data early** and drop unnecessary fields before grouping, storing state, or publishing results.
4. Distinguish between **hiding fields in the UI**, **dropping fields from data**, **encryption**, **tokenization**, and **pseudonymization**.
5. Test that forbidden attributes do not leak into logs, caches, topics, intermediate data, lineage, and outputs.
6. Apply this principle in **batch, streaming, and distributed** pipelines while preserving correctness.

## 2. Terms to Distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| **Data minimization** | Collect and process only the data needed for a specific purpose | Revenue report uses only region and amount |
| **Projection** | Select specific fields of a record to pass to the next step | `OrderRaw → RegionAmount` |
| **Least privilege** | A role/service may only access the resources and fields required for its task | Aggregation job cannot read shipping addresses |
| **Schema allowlist** | Only permitted field names may be serialized/published | Report API exposes only `region`, `count`, `totalVnd` |
| **Pseudonymization** | Replace direct identifiers with substitute values that remain linkable under certain conditions | Customer token used for joins |
| **Anonymization** | Reduce identifiability of an individual per specific requirements and context | Sufficiently coarse aggregated report with re-identification risk assessed |
| **Encryption** | Protect data confidentiality using cryptographic keys | Encrypting stored files and network connections |
| **Retention** | Policy governing how long data is kept and when it is deleted | Raw records retained per policy; aggregated reports retained separately |

**Do not confuse them:** setting `email = null` before returning an API response only modifies **one copy of the data**; full records may still exist on the heap, in queues, and in logs from earlier steps. Likewise, encrypting data does not mean a stage that does not need that data should be allowed to read it.

Data that has been **hashed** or replaced with a token can still be personal data if it remains linkable or indirectly identifiable. Never assume that `SHA-256(email)` alone makes data anonymous: emails have a guessable domain and can be tested via dictionary attacks. If a stable identifier is genuinely required for matching, tokenization or HMAC must be designed with securely managed keys, scoped usage, and appropriate retention.

## 3. Start with the Question: What Does This Stage Need to Know?

Suppose incoming order events contain:

```text
orderId, customerId, customerName, email, phone,
shippingAddress, region, productId, amountVnd,
paymentStatus, createdAt, sourceSystem
```

Task: produce a report of **paid order count and total paid amount by region**, without publishing customer information.

| Stage | Minimum Attributes for This Example | Attributes Not to Forward |
| --- | --- | --- |
| Data ingestion and schema validation | Fields required by the source contract; may need to read raw record in a protected zone | Do not send raw records to logs or monitoring systems |
| Normalize region, amount, status | `orderId`, `region`, `amountVnd`, `paymentStatus` | Name, email, phone, address, product fields if unused by report |
| Deduplicate by order | `orderId` and fields needed to resolve record conflicts | Contact info, address; keep ID only until deduplication finishes |
| Filter paid orders | `paymentStatus`, region, and amount | Order ID once deduplication is complete |
| Group and sum | `region`, `amountVnd` | Order ID, customer ID, payment status, and all other fields |
| Publish results | `region`, `count`, `totalVnd` | Per-order data, customer info, raw error records |

This table is a **design for the stated reporting goal**, not a mandatory structure for every business case. If filtering by `createdAt` is needed, keep the timestamp until after window assignment. If joining with a product catalog is required, keep `productId` until that join, then drop it when no longer needed.

Some fields that are not direct identifiers can still be sensitive when combined. For instance, **a very small region + exact timestamp + a rare transaction** can allow inferring an individual. "Only three fields left" is not sufficient to declare an output safe for public release.

## 4. Designing Data Boundaries with Schemas and DTOs

Instead of using **one large object everywhere**, define separate input/output types for each stage:

```mermaid
flowchart LR
    A["RawOrder<br/>PII + order info"] --> B["Validation / projection<br/>restricted trust zone"]
    B --> C["ProcessingOrder<br/>orderId, region, amount, status"]
    C --> D["Deduplicate by orderId"]
    D --> E["PaidRegionAmount<br/>region, amount"]
    E --> F["Group + aggregate"]
    F --> G["RegionSummary<br/>region, count, total"]
    G --> H["Output schema allowlist"]
    B -. "Validation error" .-> I["Access-restricted quarantine"]
```

**Trust boundary note:** projection does not protect raw data **before** projection occurs. The component receiving raw data still requires proper access control, encryption, log controls, memory handling, and error handling. The goal is to **prevent unnecessary data from propagating further into downstream components**.

### Why Do Per-Stage DTOs Help?

- **Clear contracts:** a `RegionAmount` type has no `email` field, so code consuming it cannot accidentally read the email via a getter.
- **Compile-time checks:** field changes force review of every place using that contract.
- **Smaller serialization surface:** JSON/Avro/Protobuf libraries only see fields defined in the output DTO/schema.
- **Easier verification:** tests can assert the field list of the output schema rather than hunting for secret fields inside a huge object.
- **Less intermediate data:** holding only needed fields in collectors, state stores, or queues can reduce heap usage, network payload size, and I/O cost.

**However, do not treat data types as an absolute authorization mechanism.** Code can still access other variables, raw sources still exist before transformation, and a DTO can be misconfigured during serialization. Maintain access controls and output tests at every boundary.

## 5. Java 11 Example: Reducing Attributes Stage by Stage

The following program is a self-contained **Java 11+** example using Java Collections and the Stream API. The report goal is solely to count paid orders and sum amounts by region. `email` and `shippingAddress` appear **only in `RawOrder`**; they are never placed in downstream processing DTOs.

```java
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public final class MinimizeFieldsDemo {
    // Only the source ingestion and validation stage may use this type.
    static final class RawOrder {
        final String orderId;
        final String customerEmail;
        final String shippingAddress;
        final String region;
        final String paymentStatus;
        final long amountVnd;

        RawOrder(String orderId, String customerEmail,
                 String shippingAddress, String region,
                 String paymentStatus, long amountVnd) {
            this.orderId = orderId;
            this.customerEmail = customerEmail;
            this.shippingAddress = shippingAddress;
            this.region = region;
            this.paymentStatus = paymentStatus;
            this.amountVnd = amountVnd;
        }
    }

    // Retains orderId strictly until the deduplication stage.
    static final class ProcessingOrder {
        final String orderId;
        final String region;
        final String status;
        final long amountVnd;

        ProcessingOrder(String orderId, String region,
                        String status, long amountVnd) {
            this.orderId = orderId;
            this.region = region;
            this.status = status;
            this.amountVnd = amountVnd;
        }
    }

    // No longer carries order identifier or payment status.
    static final class RegionAmount {
        final String region;
        final long amountVnd;

        RegionAmount(String region, long amountVnd) {
            this.region = region;
            this.amountVnd = amountVnd;
        }
    }

    // Output type contains only report attributes.
    static final class RegionSummary {
        final long count;
        final long totalVnd;

        RegionSummary(long count, long totalVnd) {
            this.count = count;
            this.totalVnd = totalVnd;
        }

        @Override
        public String toString() {
            return "count=" + count + ", totalVnd=" + totalVnd;
        }
    }

    // Internal accumulator, contains no per-customer/per-order data.
    static final class MutableSummary {
        long count;
        long totalVnd;

        void add(long amount) {
            count = Math.addExact(count, 1L);
            totalVnd = Math.addExact(totalVnd, amount);
        }

        MutableSummary merge(MutableSummary other) {
            count = Math.addExact(count, other.count);
            totalVnd = Math.addExact(totalVnd, other.totalVnd);
            return this;
        }
    }

    static ProcessingOrder validateAndProject(RawOrder raw) {
        // Do not include raw or email/address values in error messages.
        if (raw == null || raw.orderId == null
                || raw.orderId.trim().isEmpty()
                || raw.region == null || raw.region.trim().isEmpty()
                || raw.paymentStatus == null || raw.amountVnd < 0) {
            throw new IllegalArgumentException(
                    "Order failed data contract validation");
        }

        String status = raw.paymentStatus.trim()
                .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID")
                && !status.equals("PENDING")
                && !status.equals("CANCELLED")) {
            throw new IllegalArgumentException(
                    "Invalid payment status");
        }

        return new ProcessingOrder(
                raw.orderId.trim(),
                raw.region.trim().toUpperCase(Locale.ROOT),
                status,
                raw.amountVnd);
    }

    static Map<String, RegionSummary> summarize(List<RawOrder> raw) {
        // Step 1: strip email and address before creating intermediate data.
        List<ProcessingOrder> validated = raw.stream()
                .map(MinimizeFieldsDemo::validateAndProject)
                .collect(Collectors.toList());

        // Step 2: deduplicate by ID, after which the ID is no longer needed.
        Map<String, ProcessingOrder> uniqueByOrderId =
                validated.stream().collect(Collectors.toMap(
                        o -> o.orderId,
                        Function.identity(),
                        (left, right) -> {
                            throw new IllegalArgumentException(
                                    "Duplicate order ID detected");
                        },
                        LinkedHashMap::new));

        // Step 3: filter and forward only the two fields needed for aggregation.
        List<RegionAmount> paid = uniqueByOrderId.values().stream()
                .filter(o -> o.status.equals("PAID"))
                .map(o -> new RegionAmount(o.region, o.amountVnd))
                .collect(Collectors.toList());

        // Step 4: group without retaining List<RawOrder> per region.
        Map<String, MutableSummary> grouped = paid.stream()
                .collect(Collectors.groupingBy(
                        o -> o.region,
                        TreeMap::new,
                        Collector.of(
                                MutableSummary::new,
                                (acc, o) -> acc.add(o.amountVnd),
                                MutableSummary::merge)));

        // Step 5: create compact output entries containing only count and sum.
        Map<String, RegionSummary> result = new TreeMap<>();
        grouped.forEach((region, stats) -> result.put(
                region, new RegionSummary(stats.count, stats.totalVnd)));
        return result;
    }

    public static void main(String[] args) {
        List<RawOrder> raw = Arrays.asList(
                new RawOrder("O101", "a@example.invalid",
                        "Sample Address A", " hn ", "PAID", 120_000),
                new RawOrder("O102", "b@example.invalid",
                        "Sample Address B", "HCM", "PAID", 80_000),
                new RawOrder("O103", "c@example.invalid",
                        "Sample Address C", "HN", "PAID", 30_000),
                new RawOrder("O104", "d@example.invalid",
                        "Sample Address D", "DN", "PENDING", 45_000),
                new RawOrder("O105", "e@example.invalid",
                        "Sample Address E", "HCM", "CANCELLED", 50_000)
        );

        Map<String, RegionSummary> report = summarize(raw);
        report.forEach((region, stats) ->
                System.out.println(region + ": " + stats));
        // HCM: count=1, totalVnd=80000
        // HN: count=2, totalVnd=150000
    }
}
```

### Explaining the Data Cut Points

1. `validateAndProject` removes `customerEmail` and `shippingAddress` **from the forwarded data type**. Downstream steps never receive `RawOrder` objects.
2. `ProcessingOrder` keeps `orderId` **because order-ID deduplication needs it**. If removed too early, the pipeline could not detect two records with the same ID or resolve updates.
3. After `uniqueByOrderId`, `RegionAmount` keeps only `region` and `amountVnd`. The aggregator cannot read order IDs from this DTO.
4. `MutableSummary` holds only a counter and sum, rather than keeping the entire list of orders in each group. Constructing `RegionSummary` defines the output contract.
5. Console output contains no email, address, or order ID. The example does not log raw data objects, even when validation fails.

**Explicitly noted limitation:** the variables `raw`, `validated`, and `uniqueByOrderId` may still remain on the heap while running. Projection **reduces data propagation** but does not guarantee immediate erasure of sensitive characters from memory. Java GC provides no contract to securely wipe `String` instances once unreferenced. For secrets with special requirements, appropriate lifecycle/memory management must be applied and unnecessary copies minimized.

To stay focused on field-level security, the example **rejects the entire batch** when an invalid row or duplicate ID is found. A production system may choose quarantine; in that case, the quarantine zone needs restricted access, encryption, retention limits, and access restricted to authorized personnel.

## 6. Projection in Java Streams: Place It as Early as Possible, but Not Too Early

For already-validated data, a pipeline can project directly to small values before aggregation:

```java
Map<String, Long> paidTotalByRegion = validatedOrders.stream()
        .filter(o -> o.status.equals("PAID"))
        .map(o -> new RegionAmount(o.region, o.amountVnd))
        .collect(Collectors.groupingBy(
                a -> a.region,
                Collectors.reducing(
                        0L, a -> a.amountVnd, Math::addExact)));
```

Above, `validatedOrders` is a list of `ProcessingOrder` already created and deduplicated as needed. The grouping stage sees only `RegionAmount`; `Collectors.reducing` does not retain the remaining fields either.

### Why Does Operation Order Matter?

The order **validate → deduplicate → filter → project → aggregate** matters:

- Dropping `orderId` before deduplication removes the information needed to catch duplicate records.
- Dropping `paymentStatus` before filtering prevents knowing which records were paid.
- Dropping `createdAt` before event-time windowing prevents accurate grouping by business time.
- Dropping `productId` before joining with the product catalog prevents enriching product categories.

**Rule:** drop a field **immediately after the last stage that still needs it**. For sensitive fields not permitted for the current processing purpose, drop them right at the controlled ingestion boundary rather than keeping them "just in case needed later."

### Watch Out for Lambdas Capturing References to Raw Data

Even when the final output has only two fields, a callback may close over a `RawOrder` object or a `Map<String,Object>` holding the full record. Similarly, collecting `List<RawOrder>` per group before summing keeps all raw objects in the aggregation step. Prefer converting to **small DTOs** and using downstream collectors that retain only required state.

## 7. Joins and Enrichment: Keep Needed Keys, Avoid Copying All Fields

A `join` is often where sensitive data spreads to another system because the joined result carries both sides.

Suppose a report needs total revenue by **product category**:

```text
orders:  orderId, productId, amountVnd, customerEmail, shippingAddress, ...
catalog: productId, category, productDescription, internalCost, supplierContact, ...
report:  category, orderCount, totalVnd
```

To implement this accurately while minimizing attributes:

1. At the orders source, project to `(orderId if needed for dedup, productId, amountVnd, status needed for filtering)`.
2. At the catalog source, project to `(productId, category)`; do not forward `supplierContact` or `internalCost` if unused in calculations.
3. Join on `productId` in an environment authorized to access both sources.
4. Immediately after the join, project to `(category, amountVnd)`.
5. Aggregate into `(category, count, totalVnd)` for report output.

Model diagram:

```mermaid
flowchart LR
    O["Orders: productId, amount"] --> J["Join productId"]
    C["Catalog: productId, category"] --> J
    J --> P["Projection: category, amount"]
    P --> A["Aggregate: category, count, total"]
    A --> S["Report sink"]
```

Do not run `SELECT *` from two tables and trim columns only when writing the report if you can **project directly in the source query**. With databases or query engines supporting pushdown, selecting columns at the source reduces data crossing the network and memory. However, field-level access permissions in the DB must still be restricted: application-side projection does not replace DBMS access controls.

### Mind Join Cardinality

A one-to-many join can multiply rows, increasing both **copies of sensitive data** and revenue totals if computed incorrectly. Define unique keys and join rules before processing. Reducing fields **does not replace** cardinality verification: `count`, `sum`, `unmatched` counts, and duplicate keys must be reconciled against the contract.

## 8. Leak Surfaces Outside the Main Processing Flow

Data minimization must be applied **everywhere a record can be duplicated or persist longer than expected**, not just inside `map()`.

| Boundary | Risk | Practical Measures |
| --- | --- | --- |
| **Logs and exceptions** | Logging entire requests or `RawOrder.toString()` containing PII | Log error codes, stage, counts; forbid emitting payloads/secrets; controlled masking only when truly needed |
| **Tracing/APM** | Span attributes contain emails, tokens, sensitive IDs | Telemetry field allowlist, cardinality limits, disable payload capture if unneeded |
| **Queue / message broker** | Serializing entire input DTO to downstream topics | Separate schema, project before publish, topic ACLs, retention |
| **Cache / state store** | Storing `RawOrder` instead of compact keys and aggregates | Store minimal state; appropriate TTL/cleanup; authorization and encryption |
| **Checkpoints / snapshots** | State recovery may contain PII from earlier steps | Control state schema, storage location, encryption, backups, and retention |
| **Temporary / spill files** | Shuffle engines, external sorts, or joins write raw data to disk | Early projection, storage encryption, lifecycle and read-permission management |
| **Dead-letter / quarantine** | Malformed records carry full customer details | Store only minimal data for investigation or in restricted zones; delete per retention |
| **Analytics / reports** | Small or rare groups allow inferring individuals | Reduce granularity, count thresholds, re-identification risk review |
| **Data lineage** | Tracing metadata stores raw email or address values | Store field names, schema versions, controlled reference IDs instead of payloads |

**Do not log errors like this:**

```java
// Avoid: easily leaks email/address if toString() changes.
logger.error("Failed to process raw order: {}", rawOrder, exception);
```

**Log minimal operational information instead:**

```java
// Logger is part of the project's logging infrastructure.
// No raw payload, email, or address in the message.
logger.warn("Validation failed: stage={}, reason={}, batch={}",
        "normalize-order", "INVALID_INPUT", batchReference);
```

These two snippets illustrate how to use placeholder-based logger APIs (such as SLF4J) in an application with configured `logger` and `batchReference`; they are not part of the pure JDK program in Section 5. **Batch reference** must also be chosen so that it does not directly contain personal information. If tracing a specific record is required, use an identifier with clear access controls and lifecycle rather than passing raw values into shared monitoring systems.

## 9. Tokenization and Protecting Identifiers When Required for Joins

Sometimes customers must be matched across multiple sources. If a less sensitive internal identifier cannot be used and linking is mandatory, a **controlled stable token** can be designed.

| Option | When to Consider | Limitations |
| --- | --- | --- |
| Internal ID not directly exposing info | System-issued key already exists with proper permissions | Still links a person's activity; requires access control |
| Random token + protected mapping table | Need matching without passing direct identifiers to processors | Must protect mapping service/table and revocation policy |
| HMAC with securely managed secret key | Need stable matching from source values within a defined scope | Key management, key rotation, purpose separation, and linkability risk |
| Encryption | Authorized parties need to recover original data | If processors hold the decryption key, data can still leak |
| Unkeyed hash of email/phone | **Should not be considered anonymous** | Predictable values are vulnerable to dictionary attacks |

Do not reuse one global stable token across all data domains without valid justification: **cross-system linkability** adds privacy risk. Systems should separate token keys/scopes by purpose where appropriate and use secret management instead of hardcoding keys in source code.

**Business example:** if the revenue team only needs `region`, there is no reason to generate an HMAC of email; the safest solution here is **not sending email to the aggregation step at all**.

## 10. Batch, Streaming, and Distributed Processing: Where Does Data Flow?

### Batch with Java Collections and Stream API

For a bounded batch, data typically flows through `List`, `Map`, and collectors. Avoid:

- Using default `groupingBy(Order::getRegion)` to create `Map<String,List<RawOrder>>` when only total revenue is needed.
- Passing wide multi-field DTOs to file writers or reporting streams.
- Saving a copy "for later debugging" without clear purpose and retention limits.
- Using `peek(System.out::println)` on a Stream carrying sensitive objects.

Prefer `map` to a small DTO followed by `groupingBy(..., downstream)` such as `counting`, `summingLong`, or custom collectors. For money, check overflow and use appropriate numeric types to prevent aggregation discrepancies.

### Stateful and Windowed Streaming

In Kafka Streams/Flink/Spark Structured Streaming pipelines, an attribute can persist in more places than the original record:

- **Input topic** and its retention.
- **Repartition/changelog topics** or shuffle paths depending on the engine.
- **State stores**, window state, checkpoints, and backups.
- **Output topics/sinks**, dead-letter queues, and logs.

If grouping by `region` needs only `(region, amountVnd, eventTime)`, project before data enters **repartition, keyBy/groupBy, window, and state** steps—except for fields genuinely required for deduplication or joins. Once the window is determined, event IDs/timestamps can be dropped from aggregates if they no longer serve computation, recovery, or verification.

**Caution:** in streaming, explicitly define handling for late events, updates/cancellations, idempotency, and state retention policies. Do not drop `eventId` before deduplication checks if outputs must avoid double-counting. **Dropping attributes too early can corrupt results**, so balance according to the data contract and each field's lifecycle.

### Distributed Processing

In Spark or multi-node systems, data may be serialized and sent across the network during `shuffle`, `join`, and `groupBy`; large datasets may spill to disk. Early projection:

1. Reduces the size of each transmitted record.
2. Limits sensitive fields from appearing on more workers than necessary.
3. Can reduce serialization CPU, I/O, RAM, and network bandwidth.

However, **correctness and performance must be measured**: what keys does a join need, can projection be pushed down to the source, is caching used, and do outputs leak fields via another path? If raw data is distributed to all executors **before** projection, the first protective boundary remains too wide.

## 11. Testing Field Security and Business Correctness

### 11.1. Allowlist-Based Schema Tests

Design tests for every data output point:

| Output Point | Allowed Fields | Forbidden Fields |
| --- | --- | --- |
| `ProcessingOrder` after validation | `orderId,region,status,amountVnd` | `email,phone,address` |
| `RegionAmount` after dedup and filter | `region,amountVnd` | `orderId,customerId,email,address,status` |
| `RegionSummary` to sink | `region,count,totalVnd` | Record IDs, contact fields, per-order data |
| Metrics and tracing | Stage code, error type, record count, latency | PII in labels/spans, raw payloads |

Preferably verify the **final serialized schema/payload**, not just fields in Java classes: a framework may inject metadata or expand nested objects. For JSON APIs, parse output and compare the field name set against the allowlist; for Kafka/Avro/Protobuf, check the serialized schema and payload. If the contract changes, review new fields before release.

### 11.2. Canary Data Leak Tests

In test environments, inject **easily recognizable synthetic values**:

```text
email:   leak-check-9f6c@example.invalid
address: TEST-PRIVATE-ADDRESS-9F6C
```

After running the pipeline, verify these canary strings **do not appear** in outputs, intermediate messages, logs, and accessible test files anywhere testable. Never use real PII as canary data. Do not assume absolute safety merely because string search finds nothing: data may be encoded, encrypted, reformatted, truncated, or written to an unchecked destination.

### 11.3. Correctness Tests When Dropping Fields

Reducing attributes must never break results. Invariants to verify:

- **Valid row count preservation:** one-to-one before/after projection, record counts remain equal except for intentionally filtered records.
- **Total reconciliation:** total paid amount by region equals the sum of valid paid orders after deduplication, excluding pending/cancelled orders.
- **No loss of required keys:** converting `RawOrder` to `ProcessingOrder` preserves `orderId` for deduplication.
- **No multiplication on join:** with a uniquely keyed catalog, a left join does not duplicate orders; verify counts/sums before and after match expectations.
- **No information leakage:** output contains no email, address, orderId, or other identifiers outside the approved allowlist.
- **Correctness on rerun:** if the pipeline has retries, replays, or checkpoints, totals are not double-counted due to missing IDs/idempotency.

### 11.4. Test Example for the Program in Section 5

```java
// Placed in the same class or a test in the same package,
// reusing RawOrder, RegionSummary, and summarize(...) from Section 5.
Map<String, RegionSummary> report = summarize(Arrays.asList(
        new RawOrder("O1", "private-a@example.invalid",
                "TEST-SECRET-A", "HN", "PAID", 100),
        new RawOrder("O2", "private-b@example.invalid",
                "TEST-SECRET-B", "HN", "PAID", 50),
        new RawOrder("O3", "private-c@example.invalid",
                "TEST-SECRET-C", "DN", "PENDING", 999)
));

if (report.size() != 1
        || report.get("HN").count != 2L
        || report.get("HN").totalVnd != 150L) {
    throw new AssertionError("Incorrect aggregation");
}

String output = report.toString();
if (output.contains("private-a@example.invalid")
        || output.contains("TEST-SECRET-A")
        || output.contains("O1")) {
    throw new AssertionError("Output contains forbidden fields");
}
```

This final check only demonstrates leak detection in the **report string**. Real tests must inspect **post-serialization payloads**, output schemas, related topics/queues, logs across stages, and access controls; checking only three strings cannot replace comprehensive data review.

## 12. Data Lineage and Audit: Tracing Without Exposing Payloads

A pipeline must be able to answer: *"Which source did this report come from, and which transformations produced it?"* However, lineage metadata does not have to store raw records.

A safer trace event might carry:

```json
{
  "runId": "report-2026-11-29-01",
  "source": "orders-events",
  "sourceSchemaVersion": "orders-v4",
  "stage": "aggregate-by-region",
  "transformVersion": "revenue-v2",
  "fieldsConsumed": ["region", "amountVnd"],
  "fieldsProduced": ["region", "count", "totalVnd"],
  "acceptedRecords": 10000,
  "rejectedRecords": 12,
  "recordIds": "omitted",
  "rawPayload": "omitted"
}
```

This example is a **metadata structure sample**, not an actual log. Store schema names, transform versions, sources, windows/partitions, and verification statistics; never store emails or addresses in traces. If per-record tracing is required, use references with separate access permissions and appropriate retention rather than exposing sensitive IDs on public dashboards.

**Metric and lineage risks:** labels like `user_email` or `order_id` create massive cardinality, increasing operational cost while leaking data. Record counts by safe groups instead of placing per-individual data in labels.

## 13. Decision Process and Pipeline Review Checklist

An engineer can apply the following steps for each stage:

1. **Identify purpose:** what output must this step produce? Is there a valid business need for each field?
2. **List mandatory attributes:** include join/dedup keys, filter predicates, calculation fields, window timestamps, and metadata needed for verification.
3. **Classify sensitivity and access rights:** identify PII, secrets, linkable identifiers, and internal fields; assign permissions by service and operator.
4. **Project at the earliest suitable boundary:** create compact DTOs/schemas; avoid reading or forwarding unneeded fields from the source when pushdown is possible.
5. **Control where copies arise:** queues, caches, logs, traces, shuffles, checkpoints, DLQs, temporary files, reports, and backups.
6. **Define lifecycles:** who holds the data, for how long, what must be deleted or expire, and replay policies after source retention ends.
7. **Review joins/aggregates:** retain sufficient keys for correctness, then drop after last use; prevent raw data from entering groups/aggregates.
8. **Test schema allowlists and calculations:** compare before/after row counts and totals, check forbidden fields in real payloads, and test canary data plus exception/retry cases.
9. **Monitor schema drift:** new fields from sources **must not automatically be permitted** in DTOs, sinks, or telemetry.
10. **Evaluate aggregated outputs:** small groups, rare keys, and overly precise timestamps can allow inferring personal information even after direct identifiers are removed.

### Common Mistakes

| Mistake | Why It Is Dangerous | Remedy |
| --- | --- | --- |
| Passing `RawOrder` through every step | Every stage receives excess sensitive fields | Dedicated DTOs/schemas and early projection |
| Stripping fields only at the final API | Earlier queues, logs, and checkpoints already retained the data | Cut at early boundaries; check all output points |
| Dropping `orderId` before dedup | Hard to control duplicate records and replays | Retain until the exact step needing it, then drop |
| Using `SELECT *` / automatic serialization | Pulls in new out-of-purpose fields | Column allowlists and output schemas |
| Unkeyed hashing called anonymization | Identity can still be recovered/linked | Evaluate tokenization/HMAC and usage scope |
| Publishing revenue by tiny region publicly | Individual transactions may be inferred | Reduce granularity, apply thresholds and re-identification checks |
| Logging full records on parse errors | PII spreads to broad monitoring infrastructure | Error codes and minimal metadata; protected quarantine |
| Bulk reading then `collect()` on all raw records | Holds many sensitive copies in memory | Early projection/filtering, chunked processing, and load limits |
| Assuming encryption alone is enough | Unneeded components may still decrypt/read it | Combine authorization and data minimization with encryption |

**Remember:** pipeline security is not just protecting data at **sources and sinks**. Every stage, queue, join, collector, topic, state store, and temporary file is a data boundary. **Keeping only the necessary attributes for only the necessary duration**, then dropping them from downstream flows, reduces leakage, lowers cost, and preserves verifiability of DATA_PROCESSING results.
