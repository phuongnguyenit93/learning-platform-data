# Migrating Documents to a New Version and Verifying Data After Conversion

## 1. Practice Context and Expected Deliverables

A Spring Data Couchbase application has stored millions of order documents in the **V1** structure. The new application version replaces flat fields with the **V2** structure: grouping customer details under `customerSnapshot`, grouping monetary amounts under `total`, normalizing line items, and adding `schemaVersion`. The application must continue reading legacy orders throughout rollout; any document could be updated by another request while the migration job is running.

This is not merely renaming fields. A safe migration must answer these questions:

- Which documents qualify for conversion? Where do invalid documents go?
- How do we **prevent data loss, avoid changing IDs or tenants, and avoid unintentionally resetting TTL**?
- How do we prevent overwriting newer changes with a stale V1 snapshot read earlier?
- Can the job be re-run after crashes, retries, restarts, or dual-version application deployments?
- How do we measure and verify **counts, monetary totals, status distributions, per-order calculations**, as well as API responses?
- When can V1 read support be removed, and how does rollback differ from "changing `schemaVersion` from 2 back to 1"?

This exercise belongs to the **Hands-on Exercises** chapter of the **SPRING_DATA_COUCHBASE** module. Its scope covers document mapping, repositories, `CouchbaseTemplate`, Java SDK, SQL++, buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive API choices to ensure performance, consistency, and operability.

**Deliverables to hand in:** V1/V2 lab datasets, conversion specification, Java program converting each document via KV/CAS, batching and checkpointing design, before/after SQL++ verification queries, idempotency/concurrency test matrix, cutover criteria, and recovery plan. All procedures in this article are guidelines for running in a **lab environment**, not evidence that a cluster was accessed or a benchmark executed.

## 2. Objectives and Completion Criteria

After completing this exercise, learners must be able to:

1. Design a migration across **expand → dual-read → backfill → verify → switch → contract** phases.
2. Specify V1 → V2 mapping rules clearly, stating which values must not be inferred and which data must remain unchanged.
3. Convert a single document using KV `get`/`replace` with **CAS**, validating before writing and preserving expiry as supported by the API.
4. Run the job in small ID pages with checkpointing, handling retries/conflicts without corrupting existing V2 data.
5. Detect unmigrated documents, schema errors, mismatched totals, business-key duplicates, and skipped documents.
6. Reconcile counts/totals/statuses per tenant alongside intra-document invariants.
7. Test the application reading both V1 and V2 concurrently through repositories/DTOs; never drop V1 support before data is clean.
8. Rehearse mid-flight failures, CAS conflicts, timeouts, TTL preservation, deployment rollbacks, and re-runs.

### 2.1. Lab Definition of Done

| Gate | Condition to Prove |
| --- | --- |
| C1 — Scope | Only `commerce.sales.orders` documents belonging to the allowed tenant are touched; other collections are untouched |
| C2 — Mapping | V2 preserves ID, tenant, `orderNumber`, `status`, `createdAt`, and unmapped extension fields |
| C3 — Money | `total.amountMinor` and the sum of `quantity × unitPriceMinor` follow lab rules |
| C4 — Concurrency | Never overwrite a document whose CAS changed between `get` and `replace` |
| C5 — Idempotency | Re-runs do not keep bumping `schemaVersion` or alter valid V2 data |
| C6 — Errors | Invalid documents go to quarantine/review; never guess or silently fix monetary amounts |
| C7 — TTL | Expiry is never accidentally reset or extended during mutation |
| C8 — Verification | Before/after counts, ID-level diffs, and spot checks across both schemas exist |
| C9 — Cutover | App reads V2 accurately while keeping the V1 read path until verification completes |
| C10 — Rollback | Recovery/roll-forward plans and verified backups exist; never rely solely on flipping a version flag |

**Principle:** "The job ran without exceptions" is insufficient to mark completion. Both **data correctness** and **API behavior** must be verified.

## 3. Environment Setup and Risk Management

### 3.1. Lab Prerequisites

Use:

- Couchbase Server with Query Service, Index Service, and bucket/scope/collection support at a version compatible with Spring Data and Java SDK.
- Bucket `commerce`, scope `sales`, and collection `orders` pre-provisioned by the lab or created per administrator instructions.
- A lab user with KV read/write permissions on the collection and required SQL++/index permissions; **never** use production credentials.
- A Java 17+ project using Java SDK 3.x and compatible Spring Data Couchbase; take exact versions from your actual dependency graph/BOM.
- Query Workbench/`cbq` or an authorized SQL++ client to run queries.
- A lab snapshot/backup before attempting writes, plus a test tenant with a clearly identifiable ID prefix.

Run DDL and seeding in a test database. If bucket `commerce` already holds data, **do not overwrite using this lesson's document IDs**, and never run `DELETE WHERE tenantId = ...` against shared data; use an isolated assigned lab namespace.

### 3.2. Least-Privilege Access Control

| Component | Expected Permissions | Restrictions |
| --- | --- | --- |
| Application runtime | Read/write assigned collection | Must not create/drop production indexes |
| Migration worker | Read/replace Orders documents within approved scope | Must not mutate Customer/Shipment out of scope |
| DDL operator | Create/build/inspect required indexes | Requires approval and readiness gate |
| Audit/verification | Read/query/report with sensitive data masked | Must not modify data during verification |

Holding Query permissions on a collection does not bypass **tenant scope** checks. Tenant scope comes from the approved job context, never from an arbitrary end-user ID list.

### 3.3. Required Version Profile

| Component | Actual Version | How to Verify |
| --- | --- | --- |
| Spring Boot/BOM | Undetermined | Dependency/build report |
| Spring Data Couchbase | Undetermined | Dependency graph and version-matched docs |
| Couchbase Java SDK | Undetermined | Dependency graph and Javadoc |
| Couchbase Server/edition | Undetermined | Authorized cluster metadata |
| Scope/collection | `commerce.sales.orders` (lab) | Query/SDK inspection |
| TTL policy | Undetermined | Authorized settings/SDK metadata |
| Backup/restore test | Not yet executed | Lab recovery verification record |

Specifically verify on your exact SDK release that `ReplaceOptions.preserveExpiry(true)` is present and supported by the Server. Do not ignore expiry simply because the lab is short.

## 4. V1 and V2 Data Specifications

### 4.1. V1 — Legacy Structure

ID `order::TENANT-A::1001`:

```json
{
  "_class": "salesOrder",
  "tenantId": "TENANT-A",
  "orderNumber": "ORD-1001",
  "customerName": "Nguyen An",
  "status": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "totalVnd": 1500000,
  "items": [
    { "sku": "SKU-42", "qty": 2, "unitPriceVnd": 350000 },
    { "sku": "SKU-18", "qty": 1, "unitPriceVnd": 800000 }
  ],
  "sourceSystem": "checkout"
}
```

V1 documents may **lack `schemaVersion`** because the legacy app did not track schema versions; when detecting legacy docs, never assume every document missing a version is V1. The job may process a document only when it identifies clear **V1 schema markers** and required fields.

### 4.2. V2 — Target Structure

ID **remains** `order::TENANT-A::1001`:

```json
{
  "_class": "salesOrder",
  "tenantId": "TENANT-A",
  "orderNumber": "ORD-1001",
  "customerSnapshot": { "displayName": "Nguyen An" },
  "status": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "total": { "currency": "VND", "amountMinor": 1500000 },
  "items": [
    { "sku": "SKU-42", "quantity": 2, "unitPriceMinor": 350000 },
    { "sku": "SKU-18", "quantity": 1, "unitPriceMinor": 800000 }
  ],
  "sourceSystem": "checkout",
  "schemaVersion": 2,
  "migratedAt": "2026-11-25T03:00:00Z"
}
```

`migratedAt` above only illustrates a job-written metadata field; actual timestamps will differ. In this lab, VND is stored as an integer in the **business-defined minor unit for VND**, with no ×100 or ÷100 scaling; monetary figures remain exact.

### 4.3. Invariant Mapping Table

| V1 | V2 | Rule |
| --- | --- | --- |
| Document key | Document key | **Keep strictly identical** |
| `_class` | `_class` | Preserve the alias used for Spring Data mapping |
| `tenantId` | `tenantId` | Preserve; never take from untrusted input |
| `orderNumber` | `orderNumber` | Preserve |
| `customerName` | `customerSnapshot.displayName` | Migrate only when a valid string |
| `totalVnd` | `total.currency = "VND"`, `total.amountMinor` | Keep exact integer; no unit conversion |
| `items[].qty` | `items[].quantity` | Positive integer |
| `items[].unitPriceVnd` | `items[].unitPriceMinor` | Non-negative integer; no multiply/divide |
| `items[].sku` | `items[].sku` | Preserve |
| `status` | `status` | Preserve valid status |
| `createdAt` | `createdAt` | Preserve ISO 8601 string intact in lab |
| `sourceSystem`, extension fields | Same field names | Preserve unless listed for removal in mapping |
| Missing `schemaVersion` or `1` | `schemaVersion = 2` | Set only after conversion and validation succeed |
| Metadata expiry/CAS | Expiry preserved; new CAS after replace | CAS is concurrency metadata, never copied into JSON |

**Never drop unknown fields** simply by building V2 from a brand-new constructor. This exercise copies the existing JSON, updates only the specified fields, and removes replaced V1 field names. Preserving extension fields is tested explicitly.

### 4.4. Lab Monetary Total Invariant

In a dataset *without independent discounts, fees, or taxes*, the rule is:

\[
\text{totalVnd}=\sum_{i\in items}\text{qty}_i\times\text{unitPriceVnd}_i
\]

After conversion:

\[
\text{total.amountMinor}=\sum_{i\in items}\text{quantity}_i\times\text{unitPriceMinor}_i
\]

Real applications involving vouchers, taxes, shipping fees, refunds, or currency conversions must **extend the formula per domain rules**. Never apply this demo formula to "fix" invoices with real discounts. With financial data, strictly avoid `double` rounding.

### 4.5. Fields That Must Never Be Guessed

Never infer `customerId` from `customerName` (names collide). Never infer `PAID` just because a total exists. Never coerce floats to integers via casting, change timezones arbitrarily, or assign a default TTL because a document lacks a version field.

If a required field is missing or currency units cannot be proven, mark it **quarantine** for investigation rather than generating an invalid V2 document.

## 5. Lab Seed Dataset

The SQL++ statements below assume lab collection `commerce.sales.orders` exists. If your keyspace name differs, update **the exact** SQL++/SDK statements and record them in the environment table; never modify a production collection by mistake.

### 5.1. Three V1 Orders for TENANT-A

```sql
INSERT INTO `commerce`.`sales`.`orders` (KEY, VALUE)
VALUES (
  "order::TENANT-A::1001",
  {
    "_class": "salesOrder",
    "tenantId": "TENANT-A",
    "orderNumber": "ORD-1001",
    "customerName": "Nguyen An",
    "status": "PAID",
    "createdAt": "2026-11-20T08:15:00Z",
    "totalVnd": 1500000,
    "items": [
      {"sku":"SKU-42","qty":2,"unitPriceVnd":350000},
      {"sku":"SKU-18","qty":1,"unitPriceVnd":800000}
    ],
    "sourceSystem": "checkout"
  }
), (
  "order::TENANT-A::1002",
  {
    "_class": "salesOrder",
    "tenantId": "TENANT-A",
    "orderNumber": "ORD-1002",
    "customerName": "Le Binh",
    "status": "PENDING",
    "createdAt": "2026-11-21T09:00:00Z",
    "totalVnd": 100000,
    "items": [
      {"sku":"SKU-77","qty":1,"unitPriceVnd":100000}
    ],
    "sourceSystem": "mobile-app",
    "campaignTag": "NOV"
  }
), (
  "order::TENANT-A::1003",
  {
    "_class": "salesOrder",
    "tenantId": "TENANT-A",
    "orderNumber": "ORD-1003",
    "customerName": "Pham Chau",
    "status": "PAID",
    "createdAt": "2026-11-22T09:00:00Z",
    "totalVnd": 999000,
    "items": [
      {"sku":"SKU-19","qty":2,"unitPriceVnd":100000}
    ],
    "sourceSystem": "import"
  }
);
```

Order 1003 **intentionally has a wrong total**: 2 × 100,000 = 200,000, not 999,000. The lab requires the job not to auto-fix it and not to migrate it to V2 without a business decision.

### 5.2. An Order Already on V2

```sql
INSERT INTO `commerce`.`sales`.`orders` (KEY, VALUE)
VALUES (
  "order::TENANT-A::1004",
  {
    "_class": "salesOrder",
    "tenantId": "TENANT-A",
    "orderNumber": "ORD-1004",
    "customerSnapshot": {"displayName":"Do Dung"},
    "status": "PAID",
    "createdAt": "2026-11-23T10:00:00Z",
    "total": {"currency":"VND","amountMinor":300000},
    "items": [
      {"sku":"SKU-20","quantity":3,"unitPriceMinor":100000}
    ],
    "sourceSystem": "checkout",
    "schemaVersion": 2
  }
);
```

The migration job must **skip replacing** this document if its V2 structure is valid. Never stamp `migratedAt` onto an existing V2 doc merely for cosmetic uniformity, as doing so changes CAS and adds needless write load.

### 5.3. A V1 Order from Another Tenant

```sql
INSERT INTO `commerce`.`sales`.`orders` (KEY, VALUE)
VALUES (
  "order::TENANT-B::2001",
  {
    "_class":"salesOrder",
    "tenantId":"TENANT-B",
    "orderNumber":"ORD-2001",
    "customerName":"Tenant B Customer",
    "status":"PAID",
    "createdAt":"2026-11-23T11:00:00Z",
    "totalVnd":500000,
    "items":[
      {"sku":"SKU-90","qty":1,"unitPriceVnd":500000}
    ],
    "sourceSystem":"checkout"
  }
);
```

A job targeting `TENANT-A` **must not** modify document 2001 belonging to `TENANT-B`.

### 5.4. Initial Expected Data Matrix

| Document | Tenant | Schema | Total | Expected Result During TENANT-A Migration |
| --- | --- | --- | ---: | --- |
| 1001 | A | V1, missing version | 1,500,000 | Migrate to V2 |
| 1002 | A | V1, missing version | 100,000 | Migrate to V2; preserve `campaignTag` |
| 1003 | A | V1, invalid total | 999,000 | Quarantine; **do not fix** |
| 1004 | A | V2 | 300,000 | Validate; skip replace |
| 2001 | B | V1 | 500,000 | Untouched during A's run |

**Projected state** after one TENANT-A migration pass before remediation: 4 Order A documents total; 3 valid V2 and 1 quarantined V1; TENANT-B still has 1 V1. This is the expected output for the illustrative dataset, not an executed run log.

## 6. Capturing a Baseline and Recording Backups

Before any mutation, take a **backup/snapshot following lab procedures**; where strict audit applies, the snapshot must have a tested restore procedure rather than an untested export file. Never include real PII in lesson reports.

### 6.1. Counting by Tenant and Version

```sql
SELECT o.tenantId,
       CASE
         WHEN o.schemaVersion IS MISSING THEN "legacy"
         ELSE TO_STRING(o.schemaVersion)
       END AS versionLabel,
       COUNT(1) AS docs
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId IN ["TENANT-A", "TENANT-B"]
GROUP BY o.tenantId,
         CASE
           WHEN o.schemaVersion IS MISSING THEN "legacy"
           ELSE TO_STRING(o.schemaVersion)
         END
ORDER BY o.tenantId, versionLabel;
```

If your Query Service version rejects an expression alias inside `ORDER BY`, omit `ORDER BY` or repeat the expression while keeping the `GROUP BY` logic intact.

### 6.2. Schema-Compatible Monetary Sum

```sql
SELECT o.tenantId,
       COUNT(1) AS documentCount,
       SUM(
         CASE
           WHEN o.schemaVersion = 2
             THEN o.total.amountMinor
           ELSE o.totalVnd
         END
       ) AS totalAmountMinor
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId IN ["TENANT-A", "TENANT-B"]
GROUP BY o.tenantId;
```

With the seeded dataset:

- TENANT-A: 1,500,000 + 100,000 + 999,000 + 300,000 = **2,899,000**.
- TENANT-B: **500,000**.

Seeing TENANT-A total 2,899,000 **does not imply the amounts are business-correct**: Order 1003 is intentionally wrong. It serves as a baseline that the schema job must **preserve without silent alteration**. When Order 1003 is fixed after investigation, log it as a separate business remediation and capture a new baseline.

### 6.3. Status Distribution and ID Inventory

```sql
SELECT o.tenantId, o.status,
       COUNT(1) AS documentCount
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId IN ["TENANT-A", "TENANT-B"]
GROUP BY o.tenantId, o.status
ORDER BY o.tenantId, o.status;
```

```sql
SELECT META(o).id AS documentId,
       o.tenantId, o.orderNumber,
       IFMISSINGORNULL(o.schemaVersion, 1) AS effectiveVersion,
       o.sourceSystem
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId IN ["TENANT-A", "TENANT-B"]
ORDER BY documentId;
```

Store `documentId` lists in a controlled location; with real data, compare hashes or ID sets in an approved audit workspace rather than printing full IDs or PII into public logs.

### 6.4. Avoiding Invalid Sum Comparisons Under Concurrent Writes

If writers stay active, baseline and post-check figures can diverge **due to valid business mutations**, not migration bugs. For rigorous verification:

1. Run the lab with no concurrent writers, or use a fixed document ID set and reconciliation cutoff.
2. In production, establish a mutation window, watermark/event log, and incremental reconciliation.
3. Compare counts and totals **over the exact same ID set** or reconciled events.
4. Never claim "zero data loss" solely because two `COUNT(*)` queries taken minutes apart match.

## 7. Preparing Indexes for Candidate Scanning

### 7.1. Index by Tenant and Version

In the lab, create a GSI:

```sql
CREATE INDEX ix_orders_migration_tenant_version
ON `commerce`.`sales`.`orders`(
  `tenantId`,
  `schemaVersion`
);
```

This index is a **candidate** for queries finding orders by `tenantId` and `schemaVersion`. Because V1 docs may lack `schemaVersion`, verify the plan for `IS MISSING`; never assume the optimizer chooses indexes automatically as expected.

If an index with that name already exists, do not re-run `CREATE` blindly and trigger errors; inspect the catalog first. Index creation and maintenance add write overhead, so schedule them properly with valid DDL authorization.

### 7.2. Inspecting the Catalog

```sql
SELECT name, state, index_key, condition,
       bucket_id, scope_id, keyspace_id
FROM system:indexes
WHERE bucket_id = "commerce"
  AND scope_id = "sales"
  AND keyspace_id = "orders";
```

Wait until the index enters an active query-serving state (typically `online`) before scanning large volumes. On large clusters, follow ops policy for deferred index builds.

### 7.3. Inspecting `EXPLAIN`

```sql
EXPLAIN
SELECT RAW META(o).id
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND (
    o.schemaVersion IS MISSING
    OR o.schemaVersion = 1
  )
ORDER BY META(o).id
LIMIT 100;
```

Check `IndexScan`/`Fetch`/`Order`, estimated entry counts, `spans`, and filters. Depending on the plan, this query may sort or scan more entries than `LIMIT`. Monitor Index Service metrics while the job runs.

**Using this GSI is not mandatory** if the lab dataset is small or a `range scan`/`KV scan` supported by your SDK/Server version fits better. Every scan strategy still requires checkpointing, rate limiting, and tenant isolation.

## 8. Job Design: Discover IDs Then Migrate via KV/CAS

The job splits cleanly into two phases:

```mermaid
flowchart TD
    A["Select tenant and cursor/checkpoint"] --> B["SQL++ fetches a page of document IDs"]
    B --> C{"Any IDs?"}
    C -->|"No"| H["Sweep complete / final check"]
    C -->|"Yes"| D["KV GET document + CAS"]
    D --> E{"Check schema/invariants"}
    E -->|"Valid V2"| F["SKIPPED_ALREADY_V2"]
    E -->|"Invalid V1"| G["QUARANTINED"]
    E -->|"Valid V1"| I["Transform JSON copy"]
    I --> J["KV REPLACE CAS + preserve expiry"]
    J --> K{"Outcome?"}
    K -->|"OK"| L["MIGRATED"]
    K -->|"CAS mismatch"| M["CONFLICT / bounded retry"]
    K -->|"Timeout/unknown"| N["Re-read + determine outcome"]
    F --> O["Metrics + checkpoint"]
    G --> O
    L --> O
    M --> O
    N --> O
    O --> B
```

Separating **candidate discovery** (via SQL++) from **mutation** (via KV) establishes one key safety invariant: **never replace using stale row data selected from a GSI**. Always issue a fresh KV GET right before transforming and use that GET's CAS token.

### 8.1. Why Not Run a Bulk SQL++ `UPDATE` Immediately?

SQL++ `UPDATE` works well for simple, controlled transforms. However, with per-item validations, per-ID quarantine requirements, preserving unknown extension fields, and granular error classification, a Java read–validate–CAS–replace worker is much easier to audit and test.

A single `UPDATE WHERE schemaVersion != 2` across millions of documents can corrupt missing fields, invalid values, or concurrent mutations. Never run a blanket `UPDATE` merely to skip writing proper validation logic.

### 8.2. Candidate Scan with ID Cursor

Example per-page query:

```sql
SELECT RAW META(o).id
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND META(o).id > $lastId
  AND (
    o.schemaVersion IS MISSING
    OR o.schemaVersion = 1
  )
ORDER BY META(o).id
LIMIT $batchSize;
```

`$lastId` starts as an empty string in the lab because all seed IDs start with `order::...`, making string cursor ordering consistent. `$batchSize` should be a small validated integer.

**Caveat:** Once migrated, a document leaves the V1 predicate; any new V1 document inserted **behind the cursor after it has already passed that ID** will be missed in the current sweep. Therefore:

- Maintain dual-write/dual-read or fence legacy writers creating V1 at the proper phase.
- Run a **full verification sweep** after each wave; never rely on one cursor scan to prove zero V1s remain.
- Use event streams or watermarks if writers stay active continuously.
- If the discovery query uses an eventually updated index, use appropriate scan consistency and read paths; a fresh KV GET remains mandatory before mutation.

### 8.3. Checkpoints Contain More Than Just `lastId`

Persist inside a controlled operational store:

```json
{
  "jobId": "orders-v2-TENANT-A-2026-11-25",
  "tenantId": "TENANT-A",
  "schemaTarget": 2,
  "lastScannedId": "order::TENANT-A::1002",
  "scanned": 2,
  "migrated": 2,
  "alreadyV2": 0,
  "quarantined": 0,
  "casConflicts": 0,
  "retryPending": 0,
  "state": "RUNNING"
}
```

Checkpoints live outside the lesson file; in **the lab, learners choose their persistence store**. Never write checkpoints into Knowledge content files. Update checkpoints idempotently and retry-safely, and never mark an ID "completed" while a retry is still pending. Exclude emails or full document bodies unnecessarily.

## 9. Java SDK Code: Controlled Single-Document Conversion

This is the core of the lab. The code targets Java 17+ and Couchbase Java SDK 3.x using `JsonObject`/`JsonArray`/`Collection`, `GetResult`, and CAS; match real dependencies and verify `preserveExpiry` support before running. The constructor accepts the **connected Orders `Collection`**. It illustrates a reviewable migration step rather than replacing your project's app config, runner, or telemetry.

### 9.1. Per-ID Outcome Status

```java
public enum MigrationOutcome {
    MIGRATED,
    ALREADY_V2,
    INVALID_DATA,
    UNSUPPORTED_VERSION,
    CAS_CONFLICT,
    NOT_FOUND
}
```

Timeouts, authorization errors, serialization/deserialization failures, and unclassified runtime errors **must not** silently collapse into `INVALID_DATA` or `NOT_FOUND`. Route them to retry/alerting paths per worker policy.

### 9.2. Copy-and-CAS Conversion

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Set;

import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class OrderV2Migrator {
    private static final Set<String> ALLOWED_STATES =
        Set.of("PAID", "PENDING", "CANCELLED");

    private final Collection orders;
    private final String allowedTenant;

    public OrderV2Migrator(
            Collection orders,
            String allowedTenant) {
        this.orders = orders;
        this.allowedTenant = allowedTenant;
    }

    public MigrationOutcome migrateOne(String id) {
        final GetResult current;
        try {
            current = orders.get(id);
        } catch (DocumentNotFoundException notFound) {
            return MigrationOutcome.NOT_FOUND;
        }

        JsonObject source = current.contentAsObject();
        // Do not trust ID prefix alone. Verify tenant inside the body.
        if (!allowedTenant.equals(source.getString("tenantId"))) {
            throw new SecurityException(
                "Cross-tenant migration blocked"
            );
        }

        Object rawVersion = source.get("schemaVersion");
        if (rawVersion != null && !(rawVersion instanceof Number)) {
            return MigrationOutcome.UNSUPPORTED_VERSION;
        }

        Integer version = null;
        if (rawVersion instanceof Number number) {
            try {
                version = new BigDecimal(number.toString())
                    .intValueExact();
            } catch (ArithmeticException invalidVersion) {
                return MigrationOutcome.UNSUPPORTED_VERSION;
            }
        }

        // Explicit null must not be treated as V1.
        if (source.containsKey("schemaVersion")
                && rawVersion == null) {
            return MigrationOutcome.UNSUPPORTED_VERSION;
        }

        try {
            if (Integer.valueOf(2).equals(version)) {
                validateV2(source);
                return MigrationOutcome.ALREADY_V2;
            }

            if (version != null && version != 1) {
                return MigrationOutcome.UNSUPPORTED_VERSION;
            }

            JsonObject target = convertV1(source);
            validateV2(target);

            try {
                orders.replace(
                    id,
                    target,
                    replaceOptions()
                        .cas(current.cas())
                        .preserveExpiry(true)
                );
                return MigrationOutcome.MIGRATED;
            } catch (CasMismatchException changedMeanwhile) {
                return MigrationOutcome.CAS_CONFLICT;
            }
        } catch (IllegalArgumentException | ArithmeticException invalid) {
            // Record an encoded/sanitized reason in the runner; do not log PII.
            return MigrationOutcome.INVALID_DATA;
        }
    }

    private static JsonObject convertV1(JsonObject source) {
        // Accept as V1 only when legacy schema markers are present.
        if (source.containsKey("customerSnapshot")
                || source.containsKey("total")) {
            throw new IllegalArgumentException(
                "Ambiguous mixed V1/V2 document"
            );
        }

        String name = requiredString(source, "customerName");
        String orderNumber = requiredString(source, "orderNumber");
        String status = requiredString(source, "status");
        String createdAt = requiredString(source, "createdAt");
        String tenant = requiredString(source, "tenantId");

        if (!ALLOWED_STATES.contains(status)) {
            throw new IllegalArgumentException("Unknown status");
        }
        // For this lab, timestamps must parse as ISO 8601.
        try {
            Instant.parse(createdAt);
        } catch (DateTimeParseException invalidTime) {
            throw new IllegalArgumentException(
                "Invalid createdAt timestamp", invalidTime
            );
        }
        if (name.isBlank() || orderNumber.isBlank() || tenant.isBlank()) {
            throw new IllegalArgumentException("Blank required field");
        }

        long total = requiredLong(source, "totalVnd");
        if (total < 0) {
            throw new IllegalArgumentException("Negative total");
        }
        JsonArray items = requiredArray(source, "items");
        if (items.size() == 0) {
            throw new IllegalArgumentException("Empty order items");
        }

        long computed = 0L;
        JsonArray mappedItems = JsonArray.create();
        for (int index = 0; index < items.size(); index++) {
            Object rawItem = items.get(index);
            if (!(rawItem instanceof JsonObject item)) {
                throw new IllegalArgumentException("Item is not an object");
            }
            if (item.containsKey("quantity")
                    || item.containsKey("unitPriceMinor")) {
                throw new IllegalArgumentException(
                    "Invalid or ambiguous item shape"
                );
            }
            String sku = requiredString(item, "sku");
            long quantity = requiredLong(item, "qty");
            long price = requiredLong(item, "unitPriceVnd");
            if (sku.isBlank() || quantity <= 0 || price < 0) {
                throw new IllegalArgumentException("Invalid item values");
            }

            computed = Math.addExact(computed,
                Math.multiplyExact(quantity, price));

            JsonObject itemV2 = JsonObject.fromJson(item.toString());
            itemV2.put("quantity", quantity);
            itemV2.put("unitPriceMinor", price);
            itemV2.removeKey("qty");
            itemV2.removeKey("unitPriceVnd");
            mappedItems.add(itemV2);
        }
        if (computed != total) {
            throw new IllegalArgumentException("Total mismatch");
        }

        // Deep-copy the document to preserve valid extension fields.
        JsonObject target = JsonObject.fromJson(source.toString());
        target.put("customerSnapshot",
            JsonObject.create().put("displayName", name));
        target.put("total", JsonObject.create()
            .put("currency", "VND")
            .put("amountMinor", total));
        target.put("items", mappedItems);
        target.put("schemaVersion", 2);
        target.put("migratedAt", Instant.now().toString());
        target.removeKey("customerName");
        target.removeKey("totalVnd");
        return target;
    }

    private static void validateV2(JsonObject doc) {
        if (!Integer.valueOf(2).equals(
                new BigDecimal(
                    String.valueOf(doc.get("schemaVersion"))
                ).intValueExact())) {
            throw new IllegalArgumentException("Not V2");
        }
        JsonObject snapshot = requiredObject(
            doc, "customerSnapshot");
        if (requiredString(snapshot, "displayName").isBlank()) {
            throw new IllegalArgumentException("Blank customer snapshot");
        }
        JsonObject total = requiredObject(doc, "total");
        if (!"VND".equals(requiredString(total, "currency"))) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        long actual = requiredLong(total, "amountMinor");
        JsonArray items = requiredArray(doc, "items");
        if (items.size() == 0) {
            throw new IllegalArgumentException("Empty V2 items");
        }
        long expected = 0L;
        for (int i = 0; i < items.size(); i++) {
            Object rawItem = items.get(i);
            if (!(rawItem instanceof JsonObject item)
                    || requiredString(item, "sku").isBlank()) {
                throw new IllegalArgumentException("Invalid SKU");
            }
            long quantity = requiredLong(item, "quantity");
            long price = requiredLong(item, "unitPriceMinor");
            if (quantity <= 0 || price < 0) {
                throw new IllegalArgumentException("Invalid item");
            }
            expected = Math.addExact(expected,
                Math.multiplyExact(quantity, price));
        }
        if (actual != expected) {
            throw new IllegalArgumentException("Invalid V2 total");
        }
        requiredString(doc, "tenantId");
        requiredString(doc, "orderNumber");
        try {
            Instant.parse(requiredString(doc, "createdAt"));
        } catch (DateTimeParseException invalidTime) {
            throw new IllegalArgumentException(
                "Invalid V2 createdAt timestamp", invalidTime
            );
        }
        if (!ALLOWED_STATES.contains(requiredString(doc, "status"))) {
            throw new IllegalArgumentException("Unknown V2 status");
        }
    }

    private static String requiredString(
            JsonObject obj, String field) {
        Object value = obj.get(field);
        if (!(value instanceof String text)) {
            throw new IllegalArgumentException("Missing string: " + field);
        }
        return text;
    }

    private static long requiredLong(
            JsonObject obj, String field) {
        Object value = obj.get(field);
        if (!(value instanceof Number number)) {
            throw new IllegalArgumentException("Missing number: " + field);
        }
        return new BigDecimal(number.toString()).longValueExact();
    }

    private static JsonArray requiredArray(
            JsonObject obj, String field) {
        Object raw = obj.get(field);
        if (!(raw instanceof JsonArray array)) {
            throw new IllegalArgumentException("Missing array: " + field);
        }
        return array;
    }

    private static JsonObject requiredObject(
            JsonObject obj, String field) {
        Object raw = obj.get(field);
        if (!(raw instanceof JsonObject nested)) {
            throw new IllegalArgumentException("Missing object: " + field);
        }
        return nested;
    }
}
```

**Important note on the snippet:** Verify `ReplaceOptions.preserveExpiry(true)` and the JSON/KV APIs against your actual SDK version. Confirm server-side `preserveExpiry` support and run compile/integration tests before using; this article does not claim the code was pre-built.

### 9.2.1. Invoking on Seeded IDs

Assuming `cluster` is the configured SDK connection in your lab app:

```java
Collection orderCollection = cluster.bucket("commerce")
    .scope("sales")
    .collection("orders");

OrderV2Migrator migrator = new OrderV2Migrator(
    orderCollection, "TENANT-A"
);

System.out.println(migrator.migrateOne("order::TENANT-A::1001"));
System.out.println(migrator.migrateOne("order::TENANT-A::1002"));
System.out.println(migrator.migrateOne("order::TENANT-A::1003"));
System.out.println(migrator.migrateOne("order::TENANT-A::1004"));
```

Expected results on the seeded IDs are `MIGRATED`, `MIGRATED`, `INVALID_DATA`, `ALREADY_V2`. This is only a **single-pass smoke test over known IDs**, not a production runner with cursors, checkpoints, retries, or monitoring. Never invoke TENANT-B IDs on a TENANT-A migrator in normal operation; test tenant isolation in a dedicated test case expecting the security guard to trigger safely.

### 9.3. Safety Decisions in the Code

1. **No `upsert`:** `replace` only on an existing document read by ID; never synthesize a document when missing.
2. **CAS from KV GET:** if another writer updates the document before `replace`, return `CAS_CONFLICT`; the runner re-reads and decides whether to retry.
3. **Never assume every V2 is valid:** `validateV2` before skipping; malformed V2 returns `INVALID_DATA`.
4. **Never guess versions:** unknown `schemaVersion`, decimals, or explicit `null` → `UNSUPPORTED_VERSION`.
5. **Preserve unmapped fields:** copy source to target, deleting only `customerName`/`totalVnd` and replaced V1 item keys.
6. **Never silently fix bad totals:** Order 1003 is quarantined.
7. **Never alter tenant or ID:** validate tenant upfront; pass document key separately and unchanged.
8. **Preserve expiry:** use the version-supported preserve-expiry option; never overwrite TTL arbitrarily.
9. **No PII in logs:** runner logs only masked/hashed IDs, outcomes, reason codes, and trace IDs per policy.
10. **Never swallow infrastructure errors:** timeouts, RBAC denials, and network faults must be handled by the job layer, never misclassified as `NOT_FOUND`.

### 9.4. Adjusting Validation Strictness per Domain

The snippet limits `status` to `PAID/PENDING/CANCELLED` purely because the lab uses those statuses. Real applications with `REFUNDED`/`PARTIALLY_PAID`, discounts, shipping fees, and so on must update the specification prior to migration. **Never classify valid business documents as invalid simply because lab code lacked an enum value.**

`requiredLong` uses `BigDecimal(...).longValueExact()` to reject fractional numbers or `long` overflows. If a system stores currencies in non-integer minor units, write a dedicated domain converter instead of truncating casts.

### 9.5. Avoid "Skipping" Corrupted V2 Documents

`ALREADY_V2` strictly means **valid V2 according to the validator**. A document holding `schemaVersion=2` yet missing `total.currency` represents **schema corruption**; the job must never treat the version number alone as proof of valid conversion.

## 10. Batch Runner, Retries, and Checkpoints

Never wrap the entire migration loop in one giant transaction. Read ID lists in small pages, migrate documents with bounded concurrency, and persist checkpoints only after outcomes are durably recorded.

### 10.1. Runner Pseudocode

```text
tenant = TENANT-A
cursor = checkpoint.lastScannedId or ""
batchSize = 100

repeat:
    ids = queryCandidateIds(tenant, cursor, batchSize)
    if ids.empty:
        break
    for id in ids:
        result = migrator.migrateOne(id)
        if result == MIGRATED or result == ALREADY_V2:
            recordSuccess(id, result)
        else if result == CAS_CONFLICT:
            enqueueBoundedRetry(id, reReadFresh=true)
        else if result == INVALID_DATA or UNSUPPORTED_VERSION:
            quarantine(id, reasonCode, noPayloadInLogs)
        else if result == NOT_FOUND:
            recordDisappearedCandidate(id)
        else:
            stopOrRetryByErrorPolicy(id)
        persistProgressAndCheckpointSafely(id)
    cursor = ids.lastId

runFinalFullSweepAndReconciliation()
```

This is algorithmic pseudocode. `recordSuccess`, `quarantine`, and `persistProgressAndCheckpointSafely` are responsibilities of your runner, not built-in SDK APIs.

### 10.2. Managing CAS Conflicts

When outcome is `CAS_CONFLICT`:

1. Never retry `replace` using the target built from the stale source.
2. Perform a fresh KV GET of the current document.
3. If it is already valid V2, record `ALREADY_V2`.
4. If still V1 and valid, recompute the target from the **fresh body** and new CAS.
5. Retry with limits and backoff; if contention persists, route to a review queue.

Do not allow unbounded retries that overload CPU/KV Service, and never bypass CAS to force an overwrite.

### 10.3. Handling Timeouts and Ambiguous Commit States

If `replace` times out, the mutation may or may not have succeeded on the server. **Never assume failure and fall back to upsert.** Re-read the ID:

- If valid V2, record that the target state was achieved.
- If still V1, retry within bounds.
- If other business mutations occurred, examine CAS/version and run fresh validation.
- If reads fail because infrastructure is unhealthy, pause/retry per SLA.

Because `migratedAt` holds a dynamic timestamp, never compare byte-for-byte against an in-memory target to judge completion; inspect invariants and current document state instead.

### 10.4. Checkpoints, Duplicate Work, and Idempotency

A job can crash immediately after a successful `replace` yet **before saving the checkpoint**. Upon restart, it revisits that ID; `validateV2` and `ALREADY_V2` ensure the re-run leaves the document untouched.

Conversely, saving a checkpoint **before** `replace` finishes can cause the job to skip unfinished work. Organize checkpoints and retry/quarantine lists so unconfirmed work is never dropped. Production systems require durable job state, alerts, and reconciliation.

### 10.5. Limiting Concurrency and Throughput

Start in the lab sequentially or with low concurrency, measuring KV latency, CAS conflicts, Query/Index load, and write throughput. When scaling workers:

- Partition IDs or tenants so two workers never process the same ID simultaneously.
- Keep CAS enabled regardless—partitioning does not guard against concurrent app writes.
- Support pause/resume plus stop thresholds when error rates or latency spike.
- Enforce quotas, `batchSize` limits, timeouts, and circuit breakers.
- Never ship full 10 MB documents into logs or metrics.

## 11. Application Deployment Strategy While Migration Runs

### 11.1. Expand Phase: Reading Both V1 and V2

The new application should read:

```text
Read order
   |
   +-- schemaVersion == 2
   |      -> map V2 and validate
   |
   +-- schemaVersion missing or == 1
   |      -> V1 legacy adapter -> domain model
   |
   +-- other / ambiguous
          -> reject/quarantine/alert
```

A Java domain model can consistently expose:

```java
public record OrderView(
    String id,
    String tenantId,
    String orderNumber,
    String customerName,
    long totalAmountMinor,
    String status
) {}
```

The V1 adapter reads `customerName`/`totalVnd`; the V2 adapter reads `customerSnapshot.displayName`/`total.amountMinor`. You do not have to store both shapes in one persistence class—select a version-aware codec/mapper and test thoroughly.

### 11.2. Repositories and `_class`

Spring Data Couchbase may use the `_class` discriminator or `@TypeAlias` for entity mapping. This lesson keeps `_class: "salesOrder"` across migration to avoid altering entity types unnecessarily. If your legacy codebase used a fully qualified class name or another alias, **never force `"salesOrder"`** without verifying queries and mapping on your real version.

Abbreviated V2 entity example:

```java
import java.time.Instant;
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@TypeAlias("salesOrder")
@Scope("sales")
@Collection("orders")
public class SalesOrderV2 {
    @Id private String id;
    @Version private Long casVersion;
    private String tenantId;
    private String orderNumber;
    private int schemaVersion;
    private String status;
    private Instant createdAt;
    private CustomerSnapshot customerSnapshot;
    private TotalAmount total;
    private List<OrderItemV2> items;
    // Constructor/getters/setters omitted.
}
```

Class and nested-type names above are mapping illustrations; `CustomerSnapshot`, `TotalAmount`, and `OrderItemV2` must reflect your domain. Using `@Version` for CAS mapping is completely separate from `schemaVersion`; **never use `schemaVersion=2` as an optimistic-locking version**.

### 11.3. Dual-Write or V2-Only Write Phase

There are two common options:

- **Preferred when writers are controlled:** new app instances **write V2** while still **reading V1/V2**, followed by V1 backfill. Every old writer must be upgraded or fenced off writes before the contract phase.
- **When long rolling deployments are required:** writers must follow a compatibility protocol. Either populate transitional V1 fields temporarily or funnel writes through a single canonical writer service, keeping strict source-of-truth rules so dual fields never drift.

Never let legacy instances overwrite an already-migrated V2 document with a full V1 payload, stripping V2 fields or downgrading the schema. Test mixed-version writers and fence stale writers via feature flags, authorization, or version checks.

### 11.4. Cutover Roadmap

```mermaid
flowchart TD
    A["Backup + baseline"] --> B["Deploy V1/V2 reader"]
    B --> C["Upgrade/fence legacy writers; write V2"]
    C --> D["Backfill V1 via CAS"]
    D --> E["Quarantine + reconciliation"]
    E --> F{"Verification gates met?"}
    F -->|"No"| G["Keep dual-read, remediate per policy"]
    G --> D
    F -->|"Yes"| H["Canary V2-only read"]
    H --> I{"Error rate/metrics healthy?"}
    I -->|"No"| G
    I -->|"Yes"| J["Shift majority of traffic"]
    J --> K["After rollback window: contract V1 + cleanup indexes"]
```

Never drop V1 read support while quarantined records exist, old writers remain unfenced, or full sweeps have yet to confirm zero missed V1 documents.

## 12. Post-Migration Verification Queries: Counts, Money, Statuses, and Versions

### 12.1. Count All Documents per Tenant

```sql
SELECT o.tenantId,
       COUNT(1) AS documentCount
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId IN ["TENANT-A", "TENANT-B"]
GROUP BY o.tenantId;
```

On the seeded dataset with no concurrent writers: TENANT-A remains **4**, TENANT-B remains **1**. If counts drop, suspect accidental deletes, changed tenant/filter values, expired TTLs, or external interference. Never jump to conclusions before checking IDs and logs.

### 12.2. Count Versions After Migration

```sql
SELECT o.tenantId,
       CASE
         WHEN o.schemaVersion IS MISSING THEN "legacy"
         ELSE TO_STRING(o.schemaVersion)
       END AS versionLabel,
       COUNT(1) AS docs
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId IN ["TENANT-A", "TENANT-B"]
GROUP BY o.tenantId,
         CASE
           WHEN o.schemaVersion IS MISSING THEN "legacy"
           ELSE TO_STRING(o.schemaVersion)
         END
ORDER BY o.tenantId, versionLabel;
```

**Expected counts after migrating TENANT-A with 1003 still quarantined:**

| Tenant | V1/legacy | V2 | Total |
| --- | ---: | ---: | ---: |
| TENANT-A | 1 | 3 | 4 |
| TENANT-B | 1 | 0 | 1 |

This is an **expected result**, not measured execution output. The V2 count includes two newly migrated documents plus one document that was already V2.

### 12.3. Before/After Monetary Sum Remains Unchanged on Pure Schema Migration

```sql
SELECT o.tenantId,
       COUNT(1) AS documentCount,
       SUM(
         CASE WHEN o.schemaVersion = 2
              THEN o.total.amountMinor
              ELSE o.totalVnd
         END
       ) AS amountSum
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId IN ["TENANT-A", "TENANT-B"]
GROUP BY o.tenantId;
```

Expected before **business remediation** of Order 1003: TENANT-A stays 2,899,000 and TENANT-B stays 500,000. Why is the wrong amount still there? Because schema migration **must never unilaterally alter invoice amounts**; that requires a separate business/audit workflow.

### 12.4. Status Distribution

```sql
SELECT o.tenantId, o.status,
       COUNT(1) AS docs
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId IN ["TENANT-A", "TENANT-B"]
GROUP BY o.tenantId, o.status
ORDER BY o.tenantId, o.status;
```

Statuses must remain identical for all IDs touched by the migration. If status counts shift while concurrent writers run, inspect event/transaction logs rather than blaming the job automatically.

### 12.5. Checking for Leftover Legacy Fields in V2

```sql
SELECT META(o).id AS documentId,
       o.schemaVersion,
       o.customerName,
       o.totalVnd
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.schemaVersion = 2
  AND (
    o.customerName IS NOT MISSING
    OR o.totalVnd IS NOT MISSING
  );
```

Per the lab spec, this query must return **0 rows** after migration. Any rows returned indicate either migration code set V2 while forgetting to remove legacy keys, or an unfenced legacy writer wrote V1 fields back; investigate rather than ignoring.

### 12.6. Checking for Missing Required V2 Fields

```sql
SELECT META(o).id AS documentId
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.schemaVersion = 2
  AND (
    o.customerSnapshot IS MISSING
    OR o.customerSnapshot.displayName IS MISSING
    OR o.total IS MISSING
    OR o.total.currency IS MISSING
    OR o.total.amountMinor IS MISSING
    OR o.items IS MISSING
  );
```

This is a minimum sanity check and does not replace Java type/value validation. Fields present with wrong data types still require detection.

## 13. Order-Level Correctness Verification

### 13.1. Summing the Items Array

```sql
SELECT META(o).id AS documentId,
       o.total.amountMinor AS storedTotal,
       ARRAY_SUM(
         ARRAY i.quantity * i.unitPriceMinor
         FOR i IN o.items END
       ) AS computedTotal
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.schemaVersion = 2;
```

On the sample data:

| Order V2 | Stored total | Sum items | Expected |
| --- | ---: | ---: | --- |
| 1001 | 1,500,000 | 1,500,000 | Match |
| 1002 | 100,000 | 100,000 | Match |
| 1004 | 300,000 | 300,000 | Match |

Filtering mismatches:

```sql
SELECT META(o).id AS documentId,
       o.total.amountMinor AS storedTotal,
       ARRAY_SUM(
         ARRAY i.quantity * i.unitPriceMinor
         FOR i IN o.items END
       ) AS computedTotal
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND o.schemaVersion = 2
  AND o.total.amountMinor != ARRAY_SUM(
        ARRAY i.quantity * i.unitPriceMinor
        FOR i IN o.items END
      );
```

**Note:** SQL++ checks are only one layer. If an item or amount is missing or `NULL`, arithmetic may yield `MISSING`/`NULL`, causing `!=` not to match the row. Always pair this with **required-field checks, type checks, and the Java validator**; never conclude every V2 doc is valid just because the mismatch query returned 0 rows.

### 13.2. Finding Invalid Totals in V1 (Quarantine Candidates)

```sql
SELECT META(o).id AS documentId,
       o.totalVnd AS storedTotal,
       ARRAY_SUM(
         ARRAY i.qty * i.unitPriceVnd
         FOR i IN o.items END
       ) AS computedTotal
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "TENANT-A"
  AND (
    o.schemaVersion IS MISSING
    OR o.schemaVersion = 1
  );
```

In the initial seed, Order 1003 shows stored 999,000 vs. computed 200,000. It is a **candidate requiring review**—never blindly run `UPDATE SET totalVnd = computedTotal`.

### 13.3. Preserving Extension Fields

```sql
SELECT META(o).id AS documentId,
       o.sourceSystem,
       o.campaignTag
FROM `commerce`.`sales`.`orders` AS o
WHERE META(o).id IN [
  "order::TENANT-A::1001",
  "order::TENANT-A::1002"
];
```

After migration, Order 1002 must retain `campaignTag = "NOV"`. If it disappears, code constructing V2 solely from known fields stripped unmapped data.

### 13.4. Inspecting Specific IDs and Full Documents

```sql
SELECT META(o).id AS documentId,
       o.tenantId,
       o.orderNumber,
       o.customerSnapshot,
       o.total,
       o.items,
       o.schemaVersion,
       o.migratedAt
FROM `commerce`.`sales`.`orders` AS o
WHERE META(o).id = "order::TENANT-A::1001";
```

Inspect raw JSON/KV as well as Spring Data APIs, since a custom converter can mis-decode valid JSON.

## 14. Verifying Every ID — Not Just Aggregate `COUNT`s

### 14.1. Why Equal `COUNT`s Can Still Hide Data Loss

Suppose before migration IDs were `{A, B, C}` and afterward `{A, C, D}`. Both yield `COUNT=3`, yet **B disappeared** and D materialized. Similarly, two orders with equal and opposite monetary changes preserve the aggregate `SUM`.

Therefore, compare:

1. Exact ID sets before and after across a snapshot or quiet window.
2. Invariant fields per individual ID.
3. Monetary values, statuses, and tenants on matching IDs.
4. Schema versions and line-item validation on every migrated doc.
5. Documents created between snapshots explained via mutation logs.

### 14.2. Using Invariant Fingerprints at Scale

For large clusters, export a controlled inventory containing:

```text
documentId
tenantId
orderNumber
status
createdAt
amountMinorCompatible
sourceSystem
snapshotWatermark
```

Hash canonical representations per audit policy—**ensuring deterministic field ordering and encoding**—and diff the sets. Never hash raw full JSON expecting invariance, because renamed fields and paths intentionally change with the schema.

**Security:** this inventory can contain sensitive data. Store it only in approved locations; never paste full customer names or PII into study reports.

### 14.3. Watch Out for Concurrent Mutations

If an Order updates mid-migration, before/after fingerprints may differ due to **legitimate business updates**. Use mutation logs/watermarks or pause lab writers during comparison; do not attribute every diff to the migration job.

## 15. Re-Run Testing: Idempotency and CAS

### 15.1. First Run

Run the runner for `TENANT-A`:

```text
Expected outcomes on seeded IDs:
1001 -> MIGRATED
1002 -> MIGRATED
1003 -> INVALID_DATA (quarantine: total mismatch)
1004 -> ALREADY_V2
2001 -> not scanned (TENANT-B)
```

Execute verification queries from Sections 12–13. Never treat "2 MIGRATED" as full tenant completion; 1003 still requires review.

### 15.2. Second Run

Once V2 records 1001/1002/1004 are verified valid:

- Do not re-replace those documents.
- `migratedAt` on 1001/1002 remains unchanged.
- Their `CAS` values remain unchanged **due to the second migration pass**, assuming no concurrent writers.
- 1003 stays quarantined pending a business decision.
- 2001 remains V1 when targeting only tenant A.

Verify with KV GET; never infer "idempotent" solely from a green job exit code. A buggy job could silently re-replace V2 documents, mutating CAS and TTL even if fields look identical.

### 15.3. Intentional CAS Conflict Test

In the lab:

1. Job A performs KV GET on Order 1002 and holds its CAS.
2. Writer B updates `status`/`sourceSystem` per policy, saves cleanly, producing a new CAS.
3. Job A attempts `replace` with the stale CAS.
4. Expected: `CAS_CONFLICT`; Writer B's update is preserved.
5. Job A re-reads, recalculates the transform from the fresh body, and performs bounded retry.
6. Verify the V2 document retains Writer B's updates.

Never strip CAS checks "just to make the test pass." Handling live traffic conflicts safely is the point of this exercise.

### 15.4. Simulating a Crash Right After Commit

Simulate:

```text
REPLACE V2 -> success
process crashes before checkpoint
restart -> scan ID again -> detect V2 -> ALREADY_V2
```

Verify the document is neither overwritten nor corrupted. Conversely, if a checkpoint saved before commit confirmation, the job needs a retry queue or full sweep so no ID is skipped.

## 16. TTL, CAS, and Durability: Avoid Unintended Lifecycle Changes

### 16.1. Why `replace` Can Endanger Expiry

Documents can carry KV-level expiry metadata invisible inside the JSON body. If code reads JSON and calls `upsert/replace` with defaults that do not preserve expiry on your SDK/Server version, document lifetimes change unexpectedly.

In the lab:

1. Insert a temporary V1 Order with a TTL, **distinct from core seeded IDs**.
2. Inspect expiry metadata using version-supported APIs or authorized admin tools.
3. Migrate using `preserveExpiry(true)`.
4. Verify expiry was neither extended nor cleared out of policy.
5. Wait past the short test TTL (with a bounded timeout) and verify the document expires as expected.

Never claim "CAS preserves TTL": CAS handles concurrency only. Expiry requires explicit handling.

### 16.2. What Does CAS Protect?

CAS from `GetResult.cas()` lets `replace` detect **whether the document changed since GET**. CAS does not guarantee:

- Business correctness of V1 mapping (validation is required).
- Atomic updates across Customer/Shipment documents.
- That all writers respect schema versions.
- That no new objects appear during an SQL++ scan.

If migration must update **multiple documents** together (e.g., Order plus read model or claim), evaluate transactions or idempotent saga/outbox patterns; never rely on single-document CAS on Order and declare the workflow system-wide atomic.

### 16.3. Durability Is Distinct from Validation

Depending on SDK/Couchbase Server, mutations can specify durability levels. Durability strengthens write acknowledgment guarantees but does not verify JSON shapes, migrated field names, or matching sums.

Set **durability SLAs** independently and still perform content verification. Never equate "durable write succeeded" with business-invariant validity.

### 16.4. GSI Scan Consistency

Candidate ID queries may use an eventually updated GSI:

| Mode | Effect |
| --- | --- |
| `NOT_BOUNDED` | Does not wait for indexes to catch up prior to querying; candidate lists may be slightly stale |
| `REQUEST_PLUS` | Waits for indexes to catch up to mutations at query time; can increase query latency |

`REQUEST_PLUS` does not block writers from inserting new V1 documents after the scan; hence a **final full sweep**, version-aware writers, and watermarks remain essential.

## 17. Invalid Data: Quarantine Does Not Mean "Force-Convert to Hit 100%"

### 17.1. Order 1003 Total Mismatch

```text
stored totalVnd = 999000
calculated items = 2 * 100000 = 200000
difference = 799000
```

It is impossible to know automatically whether `totalVnd` is wrong, `qty` is wrong, `unitPriceVnd` is wrong, or an unmodeled V1 discount applies. The job must log reason `TOTAL_MISMATCH`, leave the V1 document untouched, and enqueue it for review.

### 17.2. Sample Quarantine Record

```json
{
  "jobId": "orders-v2-TENANT-A",
  "documentId": "order::TENANT-A::1003",
  "tenantId": "TENANT-A",
  "reasonCode": "TOTAL_MISMATCH",
  "sourceVersion": "legacy",
  "targetVersion": 2,
  "attempts": 1,
  "reviewState": "OPEN"
}
```

Never copy entire documents or customer names into message queues/logs just for debugging unless authorized. Record the ID cleanly to trace back to source storage securely.

### 17.3. Dedicated Remediation Workflow

1. Reconcile against source-of-truth systems, receipts, or import logs.
2. Determine whether a pricing rule was missing or a field corrupted.
3. Obtain business sign-off before adjusting financial values.
4. Apply the fix via CAS/transactions as appropriate with an audit trail.
5. Capture a fresh baseline after approved remediation.
6. Re-run migration on that ID, verify V2, and close the quarantine item.

If the lab fixes 1003 to 200,000, TENANT-A's total shifts from 2,899,000 to **2,100,000** due to **a business data fix**, not schema migration. Reports must separate both events; otherwise post-checks falsely flag "799,000 lost" even though migration preserved values accurately.

## 18. Rollback: Code, Schema, and Data Are Three Separate Concerns

### 18.1. Rolling Back Code Does Not Restore V1

Once 1001 converts to V2 and drops `customerName`/`totalVnd`, a legacy **V1-only reader** binary may fail to parse it. Redeploying the old binary without a **V2 read path** causes API failures.

Therefore, plan ahead:

- Keep the app dual-read capable throughout the rollback window.
- Never delete V1 adapters prematurely.
- Keep a tested backup restore path or an explicitly designed and validated **reverse migration**.
- Fence legacy writers via version checks so they never overwrite V2.

### 18.2. Reverse Migration Is Not Flipping a Flag

Wrong:

```sql
UPDATE `commerce`.`sales`.`orders` AS o
SET o.schemaVersion = 1
WHERE o.schemaVersion = 2;
```

That query merely flips a number while leaving `customerSnapshot`/`total`/`items.quantity` intact; documents **will not** become valid V1.

A true reverse migration must map:

```text
customerSnapshot.displayName -> customerName
total.amountMinor -> totalVnd
items[].quantity -> items[].qty
items[].unitPriceMinor -> items[].unitPriceVnd
remove V2-only fields per policy
validate & CAS replace & preserve expiry
```

If new V2 features introduced data unrepresentable in V1, reverse mapping may **no longer be lossless**; recovery/roll-forward needs an explicit plan rather than pretending rollback is safe.

### 18.3. Restoring from Backup Can Overwrite Valid Mutations

A full collection restore from an old snapshot drops orders created or edited afterward. Define **RPO/RTO, acceptable data loss bounds, selective restore procedures, and event replay**, testing them in the lab first. Never execute production restores casually over a failed lab trial.

### 18.4. Roll-Forward Is Often Preferable

When most V2 documents are valid and failures affect only a subset:

1. Keep the app in dual-read mode.
2. Pause the worker if errors exceed threshold.
3. Fix the converter/validation logic.
4. Re-run unfinished/affected IDs using CAS.
5. Re-verify and resume canary rollout.

Roll-forward still requires backups, checkpoints, and testing; never rely on "just re-run it" if a converter bug actively corrupted data.

## 19. Common Failures and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| V1 count stays flat while worker runs | Scanning wrong keyspace/tenant, query misses index, active V1 writers | Inspect executed SQL++, `EXPLAIN`, active writer versions |
| Some IDs missed | Cursor/partition bug or GSI lag | Final full sweep, watermarks, retry queue |
| V2 written twice | Runner skips version check/validator | Ensure `ALREADY_V2` skips replace; inspect CAS |
| Extension fields vanish | Rebuilding JSON from field subset instead of copying | Check invariant fields; deep-copy and delete mapped V1 keys only |
| Totals wrong after migration | Rounding, unit mismatch, or converter bug | Enforce exact `BigDecimal`/long math, sums, and audits |
| Invalid 1003 migrated anyway | Replaced before validation ran | Validate upfront, route to quarantine |
| New writer lost status update | Ignored CAS or replaced from stale scan | Re-read after CAS conflict |
| TTL extended | Replace omitted preserve-expiry | Verify SDK option/metadata and test short TTL |
| Post-check misses fresh V2 | GSI lag | Match consistency to SLA and reconcile via KV |
| V2 holds mixed V1 and V2 fields | Unfenced old writer / misaligned dual-write | Fence old writers and check mixed-schema validator |
| Spring Data query fails to map | `_class`/converter/schema version mismatch | Inspect raw JSON and dual-read mapper |
| API breaks after dropping V1 | Quarantined docs or old writers remain | Retain dual-read and enforce cutover gates |
| `COUNT` matches yet an ID disappeared | Checked aggregates without ID sets | Use ID inventories/fingerprints |
| Job times out after many replaces | Overloaded KV/Index Service | Reduce batch size/concurrency, add backoff, verify capacity |
| Cache serves stale structure | Cache keys/invalidation ignore schema | Version cache keys or invalidate properly |
| Reactive job floods requests | Unbounded `flatMap` concurrency | Enforce bounded concurrency / backpressure |
| Retries create duplicates | Using `upsert` or generating new IDs | Keep original document ID; use CAS `replace` |
| Rollback only flipped version flag | Payload still V2 JSON | Run true reverse mapper or controlled restore |

## 20. Reactive Migration and Load Limiting

With Reactor, a batch of IDs can be coordinated using `Flux`:

```java
Flux.fromIterable(ids)
    .flatMap(id ->
        Mono.fromCallable(() -> migrator.migrateOne(id))
            .subscribeOn(Schedulers.boundedElastic()),
        8
    );
```

This snippet **only illustrates coordinating synchronous SDK calls on a blocking scheduler**. It omits subscribing, committing checkpoints, and full error routing, and is not pure non-blocking I/O. Wrapping sync KV inside `Mono.fromCallable` still executes blocking I/O per task; for true non-blocking reactive execution, build the pipeline on reactive SDK / `ReactiveCouchbaseRepository` APIs while keeping the same validation, CAS, and error-handling logic.

**Important:**

- `flatMap(..., 8)` only caps concurrency illustratively—it does not make each mutation cheaper.
- Use `flatMapSequential` if output order matters, though checkpoints must track **completed IDs**, never blindly trust emission ordering.
- Never call `subscribe()` and declare completion before the stream terminates.
- Never collapse errors into `Mono.empty()`; handle retries, quarantine, and alerts explicitly.
- Verify memory usage, cancellation, deadlines, and CAS conflicts.
- Keep the initial lab runner synchronous/sequential first; tune concurrency only after benchmarking.

## 21. Operations: Monitoring, Canaries, and Stop Gates

### 21.1. Essential Metrics

| Suggested Metric | Meaning |
| --- | --- |
| `migration.documents.scanned` | Total documents inspected |
| `migration.documents.migrated` | Successfully migrated V1 → V2 |
| `migration.documents.already_v2` | Already valid V2; skipped write |
| `migration.documents.invalid` | Failed data/shape validation |
| `migration.documents.conflict` | CAS conflict count |
| `migration.documents.not_found` | ID disappeared after scan |
| `migration.retry.pending` | IDs awaiting retry |
| `migration.quarantine.open` | Open cases awaiting review |
| `migration.elapsed` | Total job runtime |
| `migration.kv.replace.latency` | Mutation latency |
| `migration.query.scan.latency` | Candidate scan latency |
| `migration.verification.mismatch` | Post-check discrepancies detected |

Never embed raw `orderId`, `customerName`, or emails inside metric labels. Use trace/correlation IDs, outcome codes, and approved tenant groupings.

### 21.2. Job Pause Gates

Stop/pause migration and evaluate if:

- `INVALID_DATA` rate jumps unexpectedly above baseline.
- Spot checks find wrong V2 totals or stripped extension fields.
- CAS conflict rates spike, signaling heavy concurrent writer contention.
- KV/Query/Index Services exceed latency or error budgets.
- New V1 documents appear from legacy writers after write-V2-only was declared.
- TTLs are altered outside policy.
- Backup/recovery assurances are no longer valid.

Do not pick an arbitrary universal "5%" error threshold; set gates based on business impact and actual volume. Even a single monetary corruption error can warrant an immediate halt.

### 21.3. Canarying by Tenant or ID Group

Progress from 5–10 lab IDs to a small pilot tenant, then larger cohorts. At each stage verify:

1. Valid/invalid records classify accurately.
2. Aggregates and per-document invariants hold.
3. V1/V2 API reads and tenant isolation succeed.
4. CAS, TTL, and transaction behaviors hold under load.
5. Rollback procedures remain executable.

Never roll out to the entire keyspace solely because a 10-document batch succeeded. Legacy data variance in the wild almost always exceeds small demo datasets.

## 22. Required Test Matrix

| Test | Setup | Expected |
| --- | --- | --- |
| Happy path V1 | Valid 1001, missing version | Valid V2, ID preserved |
| V1 with extension field | 1002 with `campaignTag` | Field intact post-migration |
| Invalid total | 1003 | Quarantined; document untouched |
| Already V2 | 1004 | `ALREADY_V2`, no replace |
| Different tenant | 2001 during TENANT-A run | Untouched; cross-tenant blocked safely |
| Unsupported schema version | `schemaVersion=99` | `UNSUPPORTED_VERSION` |
| Explicit `null` version | Key present, value null | Quarantine/unsupported; never assume V1 |
| Missing `customerName` | V1 missing required field | `INVALID_DATA` |
| Decimal amount | `totalVnd=12.5` | Rejected; no truncation |
| Total overflow | Qty/price overflows `long` | Overflow rejected |
| `items=[]` | Empty array | Rejected per lab contract |
| Item extension field | Item carries `giftMessage` | Preserved during conversion |
| Concurrent writer | Status changed after GET | CAS conflict and re-read |
| Timeout after replace | Uncertain commit outcome | Re-read to reconcile state |
| Crash before checkpoint | Replace committed | Re-run sees V2 and skips rewrite |
| Short TTL | V1 with expiry | Expiry preserved per version support |
| GSI lag | Newly written V2 invisible to scan | Handled via consistency/reconciliation |
| Spring Data mapping | V1/V2 via adapter | Equivalent domain DTO |
| Legacy writer | Old writer tries writing V1 over V2 | Blocked/detected |
| Rollback test | Fresh V2-only data | Never flip version flag and pretend it is V1 |

### 22.1. Fault-Injection Exercises

Have learners deliberately:

1. Remove `cas(current.cas())` in the lab and run a concurrent writer to observe lost-update risk.
2. Create a V1 with mismatched `totalVnd` and verify whether the job quarantines or silently converts it.
3. Test `replace` without preserve-expiry **on a TTL-enabled lab doc**, compare TTLs before/after, then restore the safe option.
4. Let an old worker write V1 post-backfill to observe mixed schemas and test writer fencing.
5. Kill the job after committing one ID yet before checkpointing, then restart cleanly.

Never inject faults into production data or execute bulk `UPDATE` statements that could corrupt live datasets.

## 23. Checklist Before Declaring Migration Complete

- [ ] Lab backup/restore tested with verified RPO/RTO records.
- [ ] All active writers write V2 or follow a compatible protocol; legacy writers fenced.
- [ ] Mapping rules reviewed with zero guessing of sensitive or monetary fields.
- [ ] V1 and V2 validators enforce real schema rules; invalid documents quarantined.
- [ ] CAS, retries, timeouts, TTL preservation, and conflicts integration-tested.
- [ ] Job implements checkpointing, resume, stop conditions, and final full sweep.
- [ ] GSI/indexes deployed on target scope/collection; `EXPLAIN` and readiness verified.
- [ ] Zero lost IDs; matching ID sets preserve count/amount/status/tenant or approved diffs.
- [ ] V2 docs contain zero leftover legacy keys per contract and retain extension fields.
- [ ] All V2 `items` carry valid quantities/prices matching domain totals.
- [ ] Zero unresolved V1 records remain, or an explicit cutover deferral exists.
- [ ] Spring Data API reads both schemas cleanly; `_class` mapping remains intact.
- [ ] Canary meets SLAs with zero cross-tenant leakage.
- [ ] Rollback, roll-forward, and backup restore paths rehearsed.
- [ ] Runbooks, sign-offs, cutover timestamps, and audit trails archived.

If Order 1003 remains quarantined, **do not mark C10 "100% migrated."** Report "valid-record backfill complete; one case pending remediation," rather than declaring the whole tenant cleanly on V2.

## 24. Self-Check Questions and Extension Tasks

1. Why must schema migration never silently adjust `totalVnd` when line items fail to add up?
2. How does `schemaVersion` differ from `@Version`/CAS?
3. Why does scanning IDs via GSI and updating straight from the `SELECT` payload risk lost updates?
4. How must `CAS_CONFLICT` be handled to avoid overwriting concurrent writes?
5. Why is `upsert` inappropriate when only existing documents should be transformed?
6. Under what conditions may a document missing `schemaVersion` be treated as V1?
7. Why does `schemaVersion=2` alone fail to prove a V2 document is valid?
8. Why must `customerId` never be inferred from `customerName` into V2?
9. Why must `_class` and all unmapped extension fields be preserved?
10. Which monetary unit does `total.amountMinor` use in this lab? Is it multiplied by 100?
11. How can `COUNT` and `SUM` remain identical while documents were silently lost?
12. Why is a final full sweep still necessary after cursor scanning finishes?
13. What does GSI `REQUEST_PLUS` prevent, and what does it fail to prevent?
14. Why can resuming from a checkpoint encounter an already-migrated ID again?
15. Why must re-runs avoid updating existing valid V2 docs merely to populate `migratedAt`?
16. Can V1 documents be restored simply by running `UPDATE ... SET schemaVersion = 1`?
17. How does rolling back application code differ from rolling back stored data?
18. Why can restoring from an earlier backup lose Orders created after that snapshot?
19. When should dual-read remain active longer than originally scheduled?
20. If a reactive migration app sets a high `flatMap` concurrency limit, which metrics must be monitored?

### Extension Task A — `schemaVersion=3`

Design V3 adding `taxMinor` or `discountMinor` without assuming every V2 record holds those values. Implement **V1 → V2 → V3** conversion paths, step validators, checkpoints, and skipping already-valid V3 records. Advance the target version only after all readers, writers, and tests pass compatibility.

### Extension Task B — Moving Across Buckets or Collections

Migrate documents from `commerce.sales.orders` to a new collection while keeping or transforming IDs per policy. Unlike in-place upgrades, this becomes **copy-verify-switch-delete**, spanning keyspaces with more complex dual-write races. Design idempotency, read routing, data verification, rollback, and Shipment reference updates before implementation.

### Extension Task C — Live-Traffic Reconciliation

Design snapshots, watermarks, and event replay to reconcile aggregates across identical ID sets while writes continue. Clearly separate **valid business updates** from **converter mutations**; never demand halting the entire production platform just to run a counting query.

## 25. References and Example Boundaries

Consult official documentation **for your exact installed versions**:

- [Spring Data Couchbase Reference](https://docs.spring.io/spring-data/couchbase/reference/): mapping, repositories, `@Version`, operations, and configuration.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `get`, `replace`, CAS, expiry, and error types.
- [Couchbase Java SDK — Query](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): SQL++ parameters and query options.
- [Couchbase Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): limits and semantics of multi-document mutations.
- [Couchbase Server SQL++ — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): scan/validation indexes and overhead.
- [Couchbase Server SQL++ — EXPLAIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/explain.html): query execution plans.

APIs such as `preserveExpiry`, CAS exception hierarchies, cursor scans, Query Profiles, or entity mapping vary across releases. The Java snippet demonstrates an isolated **single-document migration path**, omitting `Cluster` setup, authorization config, durable runners, and compilation checks. Learners must compile and run integration tests in their lab before applying them.

## 26. Conclusion

**Document migration is a verifiable data change process, not a simple field-renaming script.** With Spring Data Couchbase, applications must decouple schema versions from CAS, define semantics-preserving mappings, validate before replacing, fetch fresh KV documents with CAS, preserve TTLs, and handle conflicts, retries, and timeouts idempotently. Dual-reading V1/V2, backfilling, quarantining, post-verification, and cutover must be orchestrated like a gated release.

An exercise succeeds only when learners prove **zero lost documents, zero unintended currency/tenant/status mutations, zero overwritten concurrent updates, zero silent corruption passes, and safe crash resumability**. Counting documents is merely step one: inspect every invariant, index status, API mapping, TTL, checkpoint, and recovery drill. Once all of that evidence is recorded, the schema evolution is truly **accurate, repeatable, and production-worthy**.
