# Legacy Documents, New Fields, and Reading Heterogeneous Data in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **multiple JSON schema versions can coexist inside the same Couchbase collection**.
2. Distinguish **new code reading old data** from **old code reading new data** during multi-version deployments.
3. Identify schema change categories: adding fields, renaming, changing types, altering nested structures, changing type aliases, changing document keys, and splitting collections.
4. Design **compatible readers**, justified default rules, normalized DTOs, safe constructors, and custom converters when needed.
5. Execute a controlled **expand → migrate → contract** process without losing data while old and new app versions run concurrently.
6. Write SQL++ queries to detect legacy documents, wrong-type data, and `MISSING`/`NULL` fields, and track migration progress.
7. Handle implications for **CAS, TTL, indexes, repositories, CouchbaseTemplate, transactions, and reactive APIs**.
8. Build a test matrix and cutover criteria to evolve document models without breaking reads of existing data.

This lesson belongs to the **Document Modeling** chapter of the **SPRING_DATA_COUCHBASE** module: building the Couchbase access layer via Spring Data document mapping, repositories, `CouchbaseTemplate`, and SQL++. Couchbase's flexible JSON allows incremental schema changes, yet **it does not mean Spring Data automatically transforms every legacy document into a business-valid new entity**.

## 1. The Core Problem: New Code Does Not Mean New Data

Suppose an e-commerce app stores `Product` under key `product::coffee250` in collection `shop.catalog.products`.

**Version V1**, before the new naming convention:

~~~json
{
  "name": "Coffee Beans 250 g",
  "price_vnd": 150000,
  "active": true
}
~~~

**Version V2**, after adding currency, schema version, and renaming a field:

~~~json
{
  "display_name": "Coffee Beans 250 g",
  "price_vnd": 150000,
  "currency": "VND",
  "active": true,
  "schema_version": 2
}
~~~

During rollout, the collection can simultaneously hold:

| Document Group | Product Name Field | `currency` | `schema_version` |
| --- | --- | --- | --- |
| Original V1 | `name` | MISSING | MISSING |
| Versioned V1 | `name` | MISSING | `1` |
| In transition | Both `name` and `display_name` | Possibly present | `1` or `2`, depending on workflow |
| Standard V2 | `display_name` | `"VND"` | `2` |
| Corrupted data | Missing name or wrong type | `null`, number, etc. | Invalid value |

This table shows that schema cannot be inferred **from deployment dates alone**. Data from imports, other SDKs, retries, legacy jobs, or backups can introduce additional variants.

Some applications keep running normally for months because legacy fields go untouched. Once a new class deploys with a constructor requiring `displayName != null`, failures surface: **this is a data compatibility problem, not merely a constructor bug**.

~~~mermaid
flowchart TD
    A["Product Collection"] --> V1["V1: name, price_vnd"]
    A --> P["Transition: name + display_name"]
    A --> V2["V2: display_name, currency, schema_version"]
    V1 --> R["Compatible Reader"]
    P --> R
    V2 --> R
    R --> M["Normalized ProductView for domain logic"]
~~~

### 1.1. JSON Schema and Java Schema Are Two Separate Contracts

Couchbase does not force every document in a collection to share a fixed field set. In Java, entities and constructors enforce specific types:

~~~java
@Field("display_name")
private String displayName;
~~~

This annotation only says: **when mapping this property, the JSON name used is `display_name`**. It **does not automatically read both `name` and `display_name`**, nor does it migrate millions of legacy documents to the new schema.

Similarly, adding:

~~~java
@Field("currency")
private String currency;
~~~

does not write `"VND"` into old documents. A `null` Java property can also correspond to either a **MISSING JSON field or a JSON `null` literal**, requiring an explicit policy before choosing defaults.

## 2. Two Compatibility Directions Must Be Tested Separately

Never claim broadly that "this change is backward compatible" without specifying who reads which data.

| Scenario | Test Question | Meaning |
| --- | --- | --- |
| **New reader → old document** | Can V2 code read Product V1? | Historical data read compatibility |
| **Old reader → new document** | Can V1 code read Product V2? | Compatibility during rolling deploy/rollback |
| **New writer → old reader** | Does the new field break or misread in V1 code? | Safety while two versions run side by side |
| **Old writer → new reader** | V1 writer still writes `name`; does V2 reader handle it? | Safety before retiring old writers |
| **New reader → corrupted data** | What happens on `currency: null` or `price_vnd: "150000"`? | Fail fast instead of arbitrary casting |

**Additive changes are generally lower risk than deleting/renaming fields** if old readers tolerate unknown fields. Even then, behavior depends on constructors, converters, polymorphism, and whether old readers rewrite entire documents.

Important warning: **an old reader reading a new document does not mean an old writer preserves new fields**. An older app can load JSON containing `currency` into a class that lacks that property and call `save` on the full entity, dropping the unfamiliar field from the document. That is why you must test *read–modify–write*, not reads alone.

## 3. Classifying Schema Changes by Risk

| Change | Example | Primary Risk | Recommended Rollout |
| --- | --- | --- | --- |
| Add optional field | `tags: []` | Old reader ignores or old writer drops field | Compatible reading, round-trip tests |
| Add required field | `currency` | V1 lacks it; V2 constructor rejects | Valid default or pre-migration |
| Rename field | `name` → `display_name` | Old queries, indexes, mappers miss new name | Read both during transition |
| Change type | `price_vnd` string → number | Converter fails or miscasts | Validate and migrate under control |
| Change structure | `address` string → object | Completely different mapping class | Converter/DTO or parallel new field |
| Change enum | `PENDING` → `AWAITING_REVIEW` | Old reader rejects new value | Expand readers before writers emit new values |
| Change `_class` / alias | FQCN → `@TypeAlias("product")` | Mapper fails to resolve old type | Register legacy types; separate migration |
| Change key | `coffee250` → `product::coffee250` | KV/references cannot find doc | Copy document + repoint references |
| Split collection | `shop.catalog.products` → elsewhere | Repository points to wrong keyspace | Compatible read path; cutover migration |
| Change TTL | Non-expiring Product → expiring | Historical data vanishes | Review retention, backups, and expiry |

Every change needs an explicit **read/write contract** and **real data tests**. Avoid bundling everything into one giant migration when risk can be staged.

## 4. MISSING, NULL, Default Values, and Wrong-Type Data

Consider four documents:

~~~json
{"name":"A","price_vnd":100000}
~~~

~~~json
{"name":"B","price_vnd":100000,"currency":null}
~~~

~~~json
{"name":"C","price_vnd":100000,"currency":"VND"}
~~~

~~~json
{"name":"D","price_vnd":"100000","currency":"VND"}
~~~

They are not equivalent:

- A: `currency` is **MISSING**.
- B: `currency` is present but **NULL**.
- C: `currency` is valid.
- D: `price_vnd` exists yet has the **wrong type** if the contract demands a JSON number.

In Couchbase SQL++:

| Predicate | MISSING | NULL | Valid Value |
| --- | :---: | :---: | :---: |
| `x IS MISSING` | TRUE | FALSE | FALSE |
| `x IS NULL` | FALSE | TRUE | FALSE |
| `x IS VALUED` | FALSE | FALSE | TRUE |
| `x IS NOT MISSING` | FALSE | TRUE | TRUE |
| `x IS NOT NULL` | TRUE | FALSE | TRUE |

Common trap: **`IS NOT NULL` still evaluates true for MISSING**. To require a field that both exists and is non-null, use `IS VALUED`.

Two key functions:

~~~sql
IFMISSING(p.currency, "VND")
IFMISSINGORNULL(p.currency, "VND")
~~~

- `IFMISSING` replaces only when the field **does not exist**; preserves `null`.
- `IFMISSINGORNULL` replaces **both MISSING and NULL**.
- Neither detects wrong-type data (`currency: 123`).

**Example business rule:** all V1 Products are known to be priced in VND. Therefore, `"VND"` can be inferred only if the document is **verified as V1 and `currency` is MISSING**. If a V2 document has `currency: null`, that is corrupted data needing investigation—never silently turn it into VND.

### 4.1. Where Should Defaults Live?

| Application Layer | Example | Modifies Underlying JSON? |
| --- | --- | --- |
| Read query/DTO | `IFMISSING(currency, "VND")` | No |
| Domain normalizer | V1 reader with missing currency → `"VND"` | No |
| Creation factory | `Product.create(...)` sets currency | Only for newly saved documents |
| Data migration | `UPDATE ... SET currency="VND"` | Yes |

Never see `"currency": "VND"` in an API response and conclude all documents in Couchbase contain that field. When defaults live only in Java, SQL++ queries filtering on `currency` will miss legacy documents.

## 5. Limits of @Field, Constructors, and Records

### 5.1. @Field Does Not Read Two JSON Names Automatically

Example V2 entity:

~~~java
import org.springframework.data.couchbase.core.mapping.Field;

@Field("display_name")
private String displayName;
~~~

Spring Data looks up `display_name` for this property, so documents having only `name` supply no value. Solutions:

1. **Temporarily map both fields** to two separate properties to read transitional data.
2. **Read raw JSON**, inspect field presence, and convert to a normalized DTO.
3. **Custom reading converter**, if complexity warrants it and the mapping API supports it.
4. **Migrate first** before switching the entity exclusively to the new field.

Do not add `@Field("display_name")` and assume V1 documents still load seamlessly. Nor should you expect one property to bind to two arbitrary JSON names unless the mapper explicitly provides that feature.

### 5.2. Validating Constructors Can Break Reads of Legacy Documents

~~~java
public record ProductRecord(
    String id,
    String displayName,
    String currency
) {
    public ProductRecord {
        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException("Name is required");
        }
        if (currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("Currency is required");
        }
    }
}
~~~

In a record used as an entity, the canonical constructor participates in materialization. If the mapper finds neither `display_name` nor `currency`, the constructor throws. Never patch around it by blindly writing:

~~~java
currency = currency == null ? "VND" : currency;
~~~

without knowing whether `null` came from a **missing field**, an **explicit JSON null**, or a **corrupt V2 document**. When those states mean different things, simple wrappers or constructors already discard vital context.

### 5.3. Primitives Also Discard State

~~~java
private boolean active;
private int stockQuantity;
~~~

Java primitives always hold a value; `false` or `0` does not prove legacy JSON actually stored those values. If "unknown" differs from "no" or "out of stock," use `Boolean`/`Integer` or an explicit domain model, and test converter behavior on MISSING/NULL fields.

`Optional<T>` does not magically preserve all three states (MISSING/NULL/VALUE) in persistence; the distinction must be captured **before collapsing to a Java null**.

## 6. Temporary Spring Data Couchbase Entity Reading Two Schemas

Suppose the goal is purely **read compatibility** during transition. A transitional entity can declare both legacy and new fields:

~~~java
package com.example.shop.catalog;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("catalog")
@Collection("products")
public class ProductDocument {

    @Id
    private String id;

    @Version
    private Long cas;

    // V1 uses "name", V2 uses "display_name".
    @Field("name")
    private String legacyName;

    @Field("display_name")
    private String displayName;

    @Field("price_vnd")
    private Long priceVnd;

    @Field
    private Boolean active;

    @Field
    private String currency;

    @Field("schema_version")
    private Integer schemaVersion;

    protected ProductDocument() {}

    public String getId() { return id; }
    public Long getCas() { return cas; }
    public String getLegacyName() { return legacyName; }
    public String getDisplayName() { return displayName; }
    public Long getPriceVnd() { return priceVnd; }
    public String getCurrency() { return currency; }
    public Integer getSchemaVersion() { return schemaVersion; }
    public Boolean getActive() { return active; }
}
~~~

`@Id` is the **document key** and `@Version` is the Couchbase-managed CAS; neither is `schema_version`. `@Scope`/`@Collection` pick the storage location; bucket `shop` is configured at the connection layer.

Both `legacyName` and `displayName` map to **two distinct JSON fields**. This is an intentional way to accept both V1 and V2 schemas without changing document keys.

### 6.1. Repository and Normalized DTO

~~~java
package com.example.shop.catalog;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<ProductDocument, String> {
}
~~~

Class returned to business/API layers with a unified schema:

~~~java
package com.example.shop.catalog;

public record ProductView(
    String documentKey,
    String displayName,
    long priceVnd,
    String currency,
    boolean active
) {}
~~~

Service reading mapped data and normalizing **within safe limits**:

~~~java
import java.util.Objects;

public ProductView toView(ProductDocument document) {
    Objects.requireNonNull(document, "document");

    int schema = document.getSchemaVersion() == null
        ? 1 : document.getSchemaVersion();

    if (schema != 1 && schema != 2) {
        throw new IllegalStateException("Unsupported schema version");
    }

    String name = document.getDisplayName();
    if (name == null && schema == 1) {
        name = document.getLegacyName();
    }
    if (name == null || name.isBlank()) {
        throw new IllegalStateException("Invalid Product name");
    }

    Long price = document.getPriceVnd();
    if (price == null || price < 0) {
        throw new IllegalStateException("Invalid price");
    }

    String currency = document.getCurrency();
    if (currency == null && schema == 1) {
        // Valid only if all V1 Products are guaranteed to be priced in VND.
        currency = "VND";
    }
    if (!"VND".equals(currency)) {
        throw new IllegalStateException("Unsupported currency");
    }

    Boolean active = document.getActive();
    if (active == null) {
        throw new IllegalStateException("Missing active status");
    }

    return new ProductView(
        document.getId(), name, price, currency, active
    );
}
~~~

This example uses `ProductDocument` as a **transitional read model** and `ProductView` as the normalized model. It works when data has been audited and Java `null` suffices for domain rules.

**Explicit limit:** once `getCurrency() == null`, the entity can no longer tell **MISSING** from **NULL**. If business rules must reject `currency: null` even on V1, this approach **is not safe enough**; inspect raw JSON or use a converter that preserves field presence. Likewise, `schemaVersion == null` does not prove `schema_version` was MISSING—it might have been stored as JSON null.

**Never blindly reuse a transitional read model to `save` the whole document back.** Re-serializing may write or drop legacy/new fields unpredictably depending on converters. Keep query-only read models separate from write entities/SDK APIs with explicit contracts, and round-trip test to verify unfamiliar fields are not lost.

## 7. Reading Raw JSON When Exact Legacy State Matters

The Couchbase Java SDK lets you inspect the raw body before Spring Data materialization:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.json.JsonObject;

Collection products = cluster.bucket("shop")
    .scope("catalog")
    .collection("products");

String key = "product::coffee250";
GetResult result = products.get(key);
JsonObject body = result.contentAsObject();

boolean hasSchemaVersion = body.containsKey("schema_version");
boolean hasCurrency = body.containsKey("currency");

Object rawCurrency = hasCurrency ? body.get("currency") : null;

if (!hasCurrency) {
    // MISSING: JSON lacks the currency key.
} else if (rawCurrency == null) {
    // NULL: currency key exists but JSON value = null.
} else if (rawCurrency instanceof String currencyCode) {
    // VALUE: still must validate against valid currency allowlist.
}

long cas = result.cas(); // Metadata, not inside the JSON body.
~~~

A stronger compatibility reader **classifies schemas by both version and field presence**, converting each valid variant into one unified DTO. The Java 17+ snippet below intentionally rejects undefined states.

### 7.1. ProductView and Validating Normalizer

~~~java
import java.math.BigDecimal;
import com.couchbase.client.java.json.JsonObject;

public final class LegacyProductNormalizer {

    private LegacyProductNormalizer() {}

    public static ProductView normalize(String key, JsonObject json) {
        int version;

        if (!json.containsKey("schema_version")) {
            version = 1; // Convention: V1 never stored version.
        } else {
            Object rawVersion = json.get("schema_version");
            if (!(rawVersion instanceof Number number)) {
                throw new IllegalArgumentException(
                    "schema_version must be an integer");
            }
            try {
                // Reject 1.5 being truncated to 1 by Number.intValue().
                version = new BigDecimal(number.toString()).intValueExact();
            } catch (ArithmeticException | NumberFormatException ex) {
                throw new IllegalArgumentException(
                    "schema_version is not a valid integer", ex);
            }
            if (version != 1 && version != 2) {
                throw new IllegalArgumentException(
                    "Unsupported schema_version");
            }
        }

        String displayName;
        if (json.containsKey("display_name")) {
            // Do not fall back if V2 has the key with NULL or wrong type.
            displayName = requiredString(json, "display_name");
        } else if (version == 1) {
            displayName = requiredString(json, "name");
        } else {
            throw new IllegalArgumentException(
                "Product V2 missing display_name");
        }

        long priceVnd = requiredNonNegativeLong(json, "price_vnd");
        boolean active = requiredBoolean(json, "active");

        String currency;
        if (json.containsKey("currency")) {
            currency = requiredString(json, "currency");
        } else if (version == 1) {
            currency = "VND"; // Only when the V1 contract is verified.
        } else {
            throw new IllegalArgumentException("Product V2 missing currency");
        }

        if (!"VND".equals(currency)) {
            throw new IllegalArgumentException("Unsupported currency");
        }

        return new ProductView(
            key, displayName, priceVnd, currency, active
        );
    }

    private static String requiredString(JsonObject doc, String field) {
        Object value = doc.get(field);
        if (!(value instanceof String s) || s.isBlank()) {
            throw new IllegalArgumentException(
                field + " must be a non-blank string");
        }
        return s;
    }

    private static boolean requiredBoolean(JsonObject doc, String field) {
        Object value = doc.get(field);
        if (!(value instanceof Boolean flag)) {
            throw new IllegalArgumentException(
                field + " must be a boolean");
        }
        return flag;
    }

    private static long requiredNonNegativeLong(
            JsonObject doc, String field) {
        Object value = doc.get(field);
        if (!(value instanceof Number n)) {
            throw new IllegalArgumentException(
                field + " must be a number");
        }

        long result;
        try {
            result = new BigDecimal(n.toString()).longValueExact();
        } catch (ArithmeticException | NumberFormatException ex) {
            throw new IllegalArgumentException(
                field + " must be an integer within long range", ex);
        }

        if (result < 0) {
            throw new IllegalArgumentException(field + " cannot be negative");
        }
        return result;
    }
}
~~~

Purpose of the normalizer:

- V1 lacking `schema_version` is recognized by the **legacy data contract**, not by guessing Java names.
- A `display_name` field that is **present yet NULL** errors instead of falling back to `name`.
- V1 missing `currency` defaults conditionally to VND; V2 missing/null errors.
- String prices like `"150000"` are not silently coerced to numbers; fractional or overflowing numbers are also rejected.
- Only after validation is a unified `ProductView` returned.

In production, place the normalizer at the persistence boundary, test against your exact SDK/JSON codec version, guard memory and JSON depth, and avoid logging full payloads containing personal data. Route malformed documents to a **quarantine queue** rather than crashing unrelated requests.

### 7.2. Why Not Just Call Repository?

Repositories work well when schemas are stable or a two-field read model suffices. When distinguishing **MISSING vs. NULL**, a Java `String` property lacks enough information. You can either write a **custom reading converter** transforming the raw representation before entity instantiation, or an **SDK adapter** like above.

Spring Data supports registering `@ReadingConverter`/`@WritingConverter`, though input types, `CustomConversions` registration, and **whole-document** conversion vary by Spring Data Couchbase version. Never assume a `String -> String` converter handles JSON field renames; design converters around what they actually receive and test on your active dependency version.

## 8. SQL++ Surveys Across Multiple Schemas in One Collection

Before migrating, discover **which JSON shapes exist**, their proportions, and which records have wrong types. Never start with an `UPDATE`.

### 8.1. Counting Schema Versions

~~~sql
SELECT IFMISSING(p.schema_version, -1) AS storedVersion,
       COUNT(1) AS total
FROM `shop`.`catalog`.`products` AS p
GROUP BY IFMISSING(p.schema_version, -1);
~~~

Here `-1` is merely a **reporting sentinel** for MISSING. Documents with `schema_version: null` stay grouped as NULL separately; do not use `IFMISSINGORNULL` when you need accurate counts.

Bad data such as `schema_version: "2"` must be reported separately; never equate string `"2"` with integer `2`.

### 8.2. Counting Legacy Names, New Names, and Conflicts

~~~sql
SELECT
    COUNT(1) AS total,
    COUNT(1) FILTER (WHERE p.name IS VALUED) AS hasLegacyName,
    COUNT(1) FILTER (WHERE p.display_name IS VALUED) AS hasNewName
FROM `shop`.`catalog`.`products` AS p;
~~~

If your Query Service version does not support aggregate `FILTER`, replace with `SUM(CASE WHEN ... THEN 1 ELSE 0 END)`, or run separate `SELECT COUNT(1) ... WHERE ...` queries.

A less syntax-sensitive conflict check:

~~~sql
SELECT META(p).id AS productKey,
       p.name AS oldName,
       p.display_name AS newName
FROM `shop`.`catalog`.`products` AS p
WHERE p.name IS VALUED
  AND p.display_name IS VALUED
  AND p.name != p.display_name
LIMIT 100;
~~~

Documents with **two conflicting names** must be investigated; never arbitrarily keep `display_name` and delete `name` while old writers may still update `name`.

### 8.3. Finding Corrupted Data

~~~sql
SELECT META(p).id AS productKey,
       p.price_vnd,
       p.currency,
       p.schema_version
FROM `shop`.`catalog`.`products` AS p
WHERE (p.price_vnd IS VALUED AND NOT ISNUMBER(p.price_vnd))
   OR (p.currency IS VALUED AND NOT ISSTRING(p.currency))
   OR p.schema_version IS NULL
LIMIT 100;
~~~

`ISNUMBER` and `ISSTRING` check **JSON types** in SQL++. The predicate above does not catch every domain violation (negative prices, invalid currencies, version 99, blank names); add domain-specific checks.

### 8.4. Temporary Compatibility Read Query

~~~sql
SELECT META(p).id AS productKey,
       IFMISSING(p.display_name, p.name) AS effectiveName,
       p.price_vnd AS priceVnd,
       CASE
         WHEN (p.schema_version IS MISSING OR p.schema_version = 1)
              AND p.currency IS MISSING
           THEN "VND"
         ELSE p.currency
       END AS effectiveCurrency
FROM `shop`.`catalog`.`products` AS p
WHERE p.active = TRUE
LIMIT 20;
~~~

`IFMISSING` **does not hide `NULL`** in `display_name`. That is intentional so corrupted data surfaces. The output is a **read projection**, not a full `Product` entity, and writes no defaults back to stored documents.

If list screens filter or sort by name frequently, remember that filtering solely on `display_name` **misses V1 Products**. During transition, design queries/indexes for both shapes or accelerate migration once compatible readers are deployed.

## 9. Indexes for Heterogeneous Data

For the V2 schema, a candidate index:

~~~sql
CREATE INDEX ix_products_display_name
ON `shop`.`catalog`.`products`(display_name);
~~~

However, an index whose **leading key is MISSING** normally excludes documents lacking that field unless configured otherwise. V1 Products having only `name` may not appear in a `display_name` index, so mixed-schema queries require `EXPLAIN` analysis.

If querying across both names during transition, consider an **expression index** matching the compatibility expression:

~~~sql
CREATE INDEX ix_products_name_compat
ON `shop`.`catalog`.`products`(
    IFMISSING(display_name, name)
);
~~~

Verify whether the planner actually selects that index for queries using the same expression; if not, adjust queries/indexes for your Server version and access patterns.

To scan documents missing a leading index key, Couchbase supports `INCLUDE MISSING` on the leading index key in supported versions:

~~~sql
CREATE INDEX ix_products_schema_scan
ON `shop`.`catalog`.`products`(
    schema_version INCLUDE MISSING
);
~~~

This temporary index makes sense only if `EXPLAIN` and build cost justify it; never leave forgotten migration indexes around. Key-based KV inspections need no secondary indexes. Over millions of documents, account for memory, scan consistency, permissions, and writer impact.

## 10. The Expand → Migrate → Contract Process

A safe operational pattern is to **expand read support before changing the write contract**.

~~~mermaid
flowchart TD
    A["Audit existing JSON"] --> B["EXPAND: readers handle V1 + V2"]
    B --> C["Staged rollout & test old/new writers"]
    C --> D["MIGRATE: conditional backfill + reconciliation"]
    D --> E["Stop V1 writers; emit V2 only"]
    E --> F["CONTRACT: remove legacy logic/fields"]
    F --> G["Monitor & keep rollback ready"]
~~~

### 10.1. Phase 0 — Audit and Freeze the Contract

Before editing code:

- List old/new fields, JSON types, constraints, owners, and business-approved defaults.
- Count `MISSING`, `NULL`, wrong types, version distributions, and documents lacking `_class`.
- Inventory all writers: primary APIs, batch jobs, CDC connectors, imports, other SDKs, consumers, and older app versions.
- Inspect indexes, TTLs, keyspaces, permissions, read/write workloads, and sensitive fields.
- Choose idempotent migration logic and checkpoints without inadvertently resetting metadata.

**Never edit production data based on inspecting a handful of JSON samples.** Measure full distributions, edge cases, and why legacy writers still exist.

### 10.2. Phase 1 — EXPAND: Ship Compatible Readers

- New readers accept valid V1 and V2 records.
- Explicit rules handle documents carrying both `name` and `display_name`.
- `null` and wrong-type data are not coerced silently.
- New writers do not yet emit shapes unreadable by old readers during rolling deploys.
- Test old writers' read–modify–write paths to confirm whether they strip unknown fields.
- Instrument metrics counting V1 fallbacks and normalization errors.

New readers supporting V1 **must finish rolling out before** emitting V2 Products on any compatibility-sensitive path.

### 10.3. Phase 2 — Parallel / Conditional Writes

While older app instances still run, you may temporarily write both `name` and `display_name`, **only if they are kept identical** and old writers do not drop new fields.

This increases consistency burden, so keep it a **time-bounded transition phase**, not a permanent design. If safe dual-writes cannot be guaranteed, keep writers on the old schema until all readers upgrade, then switch atomically by group or through a single write-owning adapter.

Within a single update to the **same Product document**, both fields can be updated together; if two services modify the same document at different times, CAS and conflict policies remain mandatory.

### 10.4. Phase 3 — MIGRATE: Normalize Stored Data

Once readers are safe, run batched backfills:

1. Scope target documents by keyspace and version/field predicates.
2. Route wrong-type or conflicting documents to a remediation queue.
3. Update only documents matching **explicit predicates**, never overwriting existing V2 fields.
4. Preserve expiry per policy.
5. Record checkpoints/logs of counts and batch statuses; redact keys/PII in logs.
6. Re-running a batch must remain valid (idempotent).
7. Reconcile V1/V2 counts, error records, business totals, and retries/collisions.

### 10.5. Phase 4 — CONTRACT: Retire Legacy Schema Support

Drop legacy fields and V1 reader code only when:

- Zero V1 writers remain, including scheduled jobs or backlogged consumers.
- Remaining V1 document count is 0 **or** exceptions are formally approved.
- All queries, indexes, and APIs have switched to new fields.
- Rolling back to the old app is no longer needed, or rollback readers handle V2.
- Backups/snapshots and recovery plans are in place.

**Contracting too early** is a top cause of failed rolling deploys and broken rollbacks even after a migration "succeeded."

## 11. Conditional SQL++ Migration Examples

### 11.1. Backfilling Clear V1 Documents Only

The statement below applies only when V1 records are verified as VND and `price_vnd` must be a non-negative number.

~~~sql
UPDATE `shop`.`catalog`.`products` AS p
SET p.display_name = p.name,
    p.currency = "VND",
    p.schema_version = 2
WHERE (p.schema_version IS MISSING OR p.schema_version = 1)
  AND p.display_name IS MISSING
  AND p.currency IS MISSING
  AND ISSTRING(p.name)
  AND p.name != ""
  AND ISNUMBER(p.price_vnd)
  AND p.price_vnd >= 0;
~~~

Predicate intent:

- Leaves documents that already have `display_name` or `currency` untouched, avoiding overwriting newer changes.
- Leaves `currency: null` untouched for separate remediation.
- Refuses to coerce string prices into numbers silently.
- Stamps version `2` **only in the same mutation** that populates all required fields.

This statement does not cover every variant (e.g., V1 missing `active`, `schema_version: null`, `name: null`, or invalid type aliases). Inventory those variants before full migration.

### 11.2. Why Must Migrations Be Idempotent?

After the first pass, qualifying documents hold `schema_version=2`, `display_name`, and `currency`. Re-running the statement **does not touch** them again. This makes batch retries safe after network drops or restarts.

However, **data-level idempotency does not prevent races**. If an old writer still writes `name` to the same document, or a new writer edits prices during backfill, you still need CAS, write-path ownership, staging, or checkpointed reconciliation.

### 11.3. Removing Legacy Fields Only After Cutover

Once V2 is standard and legacy readers/writers are gone:

~~~sql
UPDATE `shop`.`catalog`.`products` AS p
UNSET p.name
WHERE p.schema_version = 2
  AND p.display_name IS VALUED
  AND p.name IS NOT MISSING;
~~~

`UNSET p.name` makes the field **MISSING**; it differs from `SET p.name = NULL`. Reconcile any documents where `name` and `display_name` disagreed before deleting the old field.

### 11.4. Important Warning: SQL++ UPDATE and TTL

Per Couchbase Server documentation, SQL++ `UPDATE` has a request-level **`preserve_expiry`** parameter. When no expiry is specified and this parameter is `false`, expiry can reset to `0` or the bucket/collection default; when `true`, existing expiry is preserved.

Consequently, **migrations can accidentally make temporary documents live forever** if expiry preservation is overlooked. Configure query options or metadata-preserving update syntax for your Server/SDK version, and verify with short-TTL test documents. Never assume all write paths (KV, sub-document, SQL++) preserve TTL identically.

In systems with legal retention rules, expired documents must follow retention policies—never "rescue" data by altering TTLs arbitrarily.

## 12. CAS and Conflicts with Active Writers

Suppose request A edits a V1 `Product` while migration B converts it to V2:

~~~mermaid
sequenceDiagram
    participant A as Old API writer
    participant DB as Couchbase
    participant B as Migration
    A->>DB: Read Product CAS=10
    DB-->>A: V1, name="Coffee"
    B->>DB: UPDATE adding display_name, currency, version
    DB-->>B: Success, CAS=11
    A->>DB: Save full snapshot using CAS=10
    DB-->>A: Conflict if CAS check enabled
~~~

If the API uses `@Version`, CAS **detects** stale writes from pre-migration snapshots. Without CAS, a full-document write can **overwrite V2 back into V1**, wiping out new fields.

Options:

- **Upgrade writers first** or pause the old write path.
- Use `@Version` with retry: **re-read → re-evaluate business rules → write again**, never re-saving a stale snapshot.
- For tiny edits, consider **sub-document operations** or conditional mutations to avoid rewriting whole bodies, while still protecting invariants.
- When a migration must commit multiple documents atomically, consider multi-doc transactions—but never wrap millions of documents in one giant transaction.

A per-document `UPDATE` is atomic at the document mutation level, **not a guarantee that every API writer across the cluster obeys the new contract**. CAS, idempotency, and cutover planning remain separate requirements.

## 13. Type Discriminators, @TypeAlias, and schema_version Are Not the Same

Spring Data Couchbase may store type information like:

~~~json
{
  "_class": "com.example.shop.catalog.ProductDocument",
  "display_name": "Coffee",
  "schema_version": 2
}
~~~

Distinct roles:

| Metadata / Field | Purpose | Auto-Migrates Schema? |
| --- | --- | --- |
| Couchbase document key | Identifies document within collection | No |
| CAS / `@Version` | Optimistic locking | No |
| `_class` | Spring Data mapping type hint | No |
| `@TypeAlias("product")` | Provides a relatively stable type name | No |
| JSON `schema_version` | App-managed data format contract | No; only describes version |
| `created_at` | Business/audit timestamp | No |

Moving `com.old.Product` → `com.new.Product` leaves legacy documents holding the old Java class name in `_class`. Adding `@TypeAlias` to the new class **does not update stored `_class` values**. Configure mapping context/converters to recognize old aliases or run a dedicated migration.

**Never use `_class` in place of `schema_version`**: one `Product` type can pass through multiple JSON schemas over time. Conversely, `schema_version=2` does not guarantee `_class` is valid; verify both independently.

### 13.1. Document Keys and Collections Also Do Not Change Automatically

When renaming `product::coffee250` to `catalog-product::coffee250`, editing a JSON `id` field does not change the document key. Create a document at the new key, repoint references, and delete the old key under control.

When moving from `shop.catalog.products` to a new collection, account for `@Scope`, `@Collection`, permissions, and legacy readers. **Document keys inside a collection are independent of JSON schema**, so field-only migrations never solve keyspace moves.

## 14. Why Testing `findById` Alone Is Not Enough

`findById("product::coffee250")` normally uses KV by document key, needing no secondary index. Successfully loading an entity via KV **does not prove SQL++ queries on new fields work**.

Example:

~~~sql
SELECT META(p).id AS productKey, p.display_name
FROM `shop`.`catalog`.`products` AS p
WHERE p.display_name = $name;
~~~

V1 Products having only `name` are skipped. If a list screen runs this query, users see missing products even though key-based detail pages still work.

Test all three paths:

1. **KV / entity read:** repository `findById`, template `findById`, SDK `get`.
2. **SQL++ query:** filters, projections, sorting, pagination, indexes, query consistency.
3. **Read–modify–write:** load legacy document, update one field, save, and verify unrelated fields remain intact.

SQL++ projections may also lack ID/CAS/type metadata required by Spring Data to materialize full entities. For narrow list queries, use DTOs/projections instead of forcing full root entities whose constructors expect many fields.

### 14.1. Repository Queries Depend on Java Property Names

If an entity has:

~~~java
@Field("display_name")
private String displayName;
~~~

A derived query `findByDisplayName(...)` filters on the mapped JSON field. It does not automatically `OR` in V1's `name` field. For compatible queries:

- Use explicit `@Query` predicates covering legacy/new expressions (with matching indexes);
- Or migrate data before relying on simple derived queries;
- Or maintain a separate list read model.

`CouchbaseTemplate` does not guess between two field names either; it uses the entity's mapping metadata. Reactive APIs carry identical data-structure requirements, differing only in I/O orchestration.

## 15. Rollback and Multi-Version Deployments

For safe rollbacks, answer: **which documents will old code encounter after rolling back?**

If V2 wrote `display_name` and deleted `name`, V1 code knowing only `name` fails to read. If V2 converted `price_vnd` into a Money object, V1 code may crash in converters or miscalculate prices.

Practical release sequence:

| Milestone | Readers | Writers | Data |
| --- | --- | --- | --- |
| Pre-upgrade | V1 | V1 | V1 |
| Expand | V1/V2 readers coexist | Mostly V1-compatible | V1 plus tested transitional shapes |
| Switch writers | V2 readers on all paths | V2, with legacy compatibility if rollback needed | V1/V2 |
| Backfill | V2 | V2 | V1 shrinking |
| Cutover | V2 | V2 | V2 is standard |
| Contract | V2-only | V2-only | Legacy fields dropped after verification |

Not every system needs dual-write; if coordinated downtime/cutover is safe, the sequence is simpler. With slow consumers, scheduled jobs, or legacy mobile apps, the compatibility window lasts longer than expected.

### 15.1. Event and CDC Compatibility Matter Too

A CDC pipeline or analytics consumer may still emit `name` while the new API reads only `display_name`. Beyond repositories, audit:

- Consumers deserializing JSON payloads;
- CDC pipelines, downstream indexes, and reports;
- CSV/JSON exports and backup restores;
- Un-upgraded batch jobs;
- Services calling the Couchbase Java SDK directly.

A new schema is stable only once **every participating read/write path** has been verified, not just the primary microservice.

## 16. Compatibility and Migration Test Matrix

Test fixtures should contain **raw JSON bodies** from every version, not just Java instances built by new constructors.

| Fixture | JSON Data | Expectation |
| --- | --- | --- |
| V1 missing version | `name`, `price_vnd`, no currency/version | Reader accepts V1 per contract |
| V1 version=1 | `name`, `schema_version:1` | Reader accepts V1 |
| Standard V2 | `display_name`, `currency:"VND"`, version=2 | Reader accepts V2 |
| Transition matching values | Identical `name` and `display_name` | Reader picks consistently |
| Transition conflict | Differing `name` and `display_name` | Errors or routes to reconciliation |
| V2 missing display_name | Only `name`, version=2 | Does not fall back silently |
| V2 currency:null | Key exists, JSON null | Errors separately from MISSING |
| Schema version null | `schema_version:null` | Does not default to V1 |
| String price | `price_vnd:"150000"` | Rejects or uses approved converter |
| Fractional price | `price_vnd:150000.5` | Does not truncate silently |
| Negative price | `price_vnd:-1` | Domain error |
| Future version | `schema_version:3` | Does not guess future schema |
| Legacy type alias | Old Java FQCN in `_class` | Resolves per prepared strategy or errors clearly |
| Old writer re-saves V2 | JSON has new field absent from old class | New field preserved or old writer blocked |
| CAS conflict | Two writers from same CAS | No lost updates |
| TTL | Doc with 60s expiry migrated | Expiry matches policy |
| SQL++ query | Filter by name across V1/V2 | No documents skipped due to field name |
| Rollback | Old reader runs after V2 writer | Intentionally supported or gated per plan |

### 16.1. Testing Tiers

- **Normalizer unit tests:** raw JSON inputs covering `MISSING`, `NULL`, values, and wrong types.
- **Spring Data integration tests:** `findById`, `CouchbaseTemplate`, `save`, constructor mapping, and CAS.
- **SQL++ integration tests:** `EXPLAIN`, indexes, projections, and scan consistency.
- **Load tests:** batched backfill, p95 latency, index mutation rate, heap/GC.
- **Canary tests:** deploy a subset of new readers/writers, track fallbacks/errors, and rehearse rollback.
- **Data reconciliation:** counts per schema, checksums/critical fields, and list of remaining malformed documents.

Never run a real migration solely because Java unit tests passed. In test Couchbase environments, insert **raw V1 JSON directly** to ensure new code does not rely accidentally on V2 serializers.

### 16.2. Testing Idempotency and Coverage

After running the migration twice:

1. Valid V1 Products become V2 exactly once in content.
2. Already-valid V2 Products keep their names and prices unchanged.
3. Products with `currency: null` are not converted to VND.
4. Malformed V1 Products remain in the remediation list without fake `schema_version: 2` stamps.
5. Zero documents are deleted or re-keyed unexpectedly.
6. TTL/CAS behave per contract; if unnecessary mutations fired, tighten `WHERE` predicates.
7. All primary read/query paths keep acceptable latency.

## 17. Monitoring: Knowing When Legacy Compatibility Code Can Be Removed

Long-running migrations need metrics, not just "job finished."

| Metric | Meaning |
| --- | --- |
| `products_schema_v1_count` | Actual documents still on V1 |
| `products_schema_v2_count` | Normalized documents |
| `legacy_read_fallback_total` | How often readers still fall back to `name` |
| `schema_invalid_total` | JSON nulls, wrong types, unknown versions, or conflicting fields |
| `migration_updated_total` | Documents actually backfilled |
| `migration_skipped_total` | Documents failing criteria and needing remediation |
| `cas_conflict_total` | Conflicts with active writers |
| `query_p95_latency` | Name/price query performance on new indexes |
| `expiry_regression_total` | Documents whose expiry diverged from policy |
| `old_writer_activity` | Whether V1 writers still populate `name` |

Metric names are **illustrative conventions**. Track **rates** per endpoint, segment by keyspace/tenant, scrub sensitive info from logs, and attach alerts to clear owners.

If `legacy_read_fallback_total` keeps climbing after backfill, a V1 writer may still be running, another collection may remain unmigrated, or a backup restore reintroduced old data. Never remove compatibility code until the source is identified.

## 18. Common Mistakes

| Mistake | Why Dangerous | Fix |
| --- | --- | --- |
| "Adding `@Field` lets us read old data" | Annotations do not alias legacy field names automatically | Two-field read model, converter, or migration |
| "Any null means VND" | MISSING differs from NULL; masks V2 data bugs | Default only by verified version and field presence |
| "Primitive `int = 0` means old data had 0" | Java loses the "unknown" state | Wrappers/DTO/raw JSON + validation |
| "Derive schema version from CAS" | CAS changes on every mutation, not JSON format | Persist an explicit schema version field |
| "Changing `@TypeAlias` updates old docs" | Stored `_class` values do not auto-migrate | Compatible mapping or controlled updates |
| "New code reads fine, so we're done" | Old writers may strip new fields on save | Test read–modify–write |
| "`SELECT p.*` returns the document key" | Keys live in metadata | Select `META(p).id` explicitly |
| "New name query finds V1 Products" | V1 lacks `display_name` | Compatibility query + index or migration |
| "One-shot UPDATE has no races" | Old APIs can overwrite back to V1 | Writer cutover, CAS, idempotency, reconciliation |
| "SQL++ UPDATE always keeps TTL" | `preserve_expiry` governs expiry behavior | Configure and verify on actual Server/SDK |
| "Stamp every document version 2 first" | New fields may still be missing or invalid | Set version only once data passes validation |
| "Rollback just means redeploying old code" | Old code may crash on V2 schema | Compatibility window and rollback drills |
| "Reactive auto-handles legacy schemas" | Reactive does not alter converters or JSON semantics | Reuse the same normalizer and mapping tests |
| "One global transaction for million-doc backfill" | Unbounded resource, lock, and rollback risk | Idempotent batches + checkpoints |
| "Ignoring malformed docs is harmless" | Products vanish from search and reports | Quarantine queue, metrics, and reconciliation |

## 19. Practice Exercise: Migrating Customer Profiles from V1 to V2

**Context:** collection `shop.crm.customers` holds historical data:

V1:

~~~json
{
  "fullName": "Nguyen Van A",
  "phone": "0900000000",
  "status": "ACTIVE"
}
~~~

V2 requires:

~~~json
{
  "full_name": "Nguyen Van A",
  "phone_e164": "+84900000000",
  "status": "ACTIVE",
  "schema_version": 2
}
~~~

Constraints:

- Never assume every legacy phone number is a valid Vietnamese number.
- If `phone: null` or `phone` is malformed, route to data remediation.
- V1 and V2 apps may run concurrently during rolling deploys.
- Customer ID stays the document key across the schema change.

**Task:** propose a compatible reader, migration steps, and a cleanup plan for old fields.

### 19.1. Suggested Solution

**Reader:**

- V1 lacking `schema_version`: read `fullName` and `phone`, validate, and normalize `phone_e164` using an approved phone parsing library/rule set.
- V2: read only `full_name` and `phone_e164`; missing/null required fields fail validation.
- If both `fullName` and `full_name` exist and differ, route to reconciliation.
- Read via SDK/raw DTO when MISSING vs. NULL matters; use entity wrappers only when policies permit collapsing them.

**Migration:**

1. Audit V1, V2, malformed phone counts, and documents carrying both old and new fields.
2. Deploy readers capable of handling both schemas.
3. Prevent V1 writers from overwriting new fields or enable audited dual-writes.
4. Backfill `full_name` when `fullName` is valid; normalize phone numbers via a library with explicit country classification.
5. Set `schema_version=2` only when **all V2 fields are valid**.
6. Reconcile and manually remediate flagged Customers.
7. Only after V1 readers/writers stop, run `UNSET fullName, phone`.
8. Test rollback, CAS, TTL if applicable, and queries by name/phone.

Specifically, **never run a SQL++ statement prepending `"+84"` to every `phone`**. That corrupts international or malformed phone strings into plausible-looking fake data.

### 19.2. Pre-Migration Inventory SQL++

~~~sql
SELECT META(c).id AS customerKey,
       c.fullName AS legacyFullName,
       c.full_name AS currentFullName,
       c.phone AS legacyPhone,
       c.phone_e164 AS currentPhone,
       IFMISSING(c.schema_version, -1) AS storedVersion
FROM `shop`.`crm`.`customers` AS c
WHERE c.schema_version IS MISSING
   OR c.schema_version = 1
LIMIT 100;
~~~

This query is strictly **read-only for inventory**; it does not normalize phone numbers. Because records hold personal data, never dump full outputs to logs or public files; restrict permissions and limit row counts.

### 19.3. Self-Check Questions

1. **Does adding `@Field("full_name")` automatically read V1's `fullName`?** No.
2. **Are `MISSING` and JSON `null` identical?** No; readers need distinct contracts.
3. **Is `@Version` the same as `schema_version`?** No; `@Version` tracks CAS.
4. **Does V2 reader reading V1 prove V1 writer won't break V2?** No; test read–modify–write.
5. **Why expand before migrating?** So every reader can handle both schemas during transition.
6. **When is it safe to delete legacy fields?** After all legacy readers/writers stop, data is reconciled, and rollback plans are ready.
7. **If Products/Customers carry TTL, does migration `UPDATE` automatically preserve it?** No; check and configure `preserve_expiry`.
8. **Does renaming a field automatically rename the document key?** No.
9. **What happens if `WHERE full_name = $name` runs over V1 data?** It misses documents containing only `fullName`.
10. **Should malformed string phone numbers be auto-cast to numbers?** No; validate and classify first.
11. **Does a reactive repository automatically normalize JSON schemas?** No; use the same mapping/normalizer rules.
12. **Can a single transaction migrate millions of documents?** Unsuitable; use batching, checkpoints, idempotency, and reconciliation.

## 20. Implementation Checklist

- [ ] Inventory V1/V2 JSON shapes and real variants within the collection.
- [ ] Distinguish new-reader-on-old-data from old-reader-on-new-data.
- [ ] Identify MISSING, NULL, empty, wrong-type, and domain-invalid values.
- [ ] Include explicit `schema_version` when needed; never confuse it with `@Version`/CAS/`_class`.
- [ ] For field renames, choose dual-field reads, converters, DTOs, or migrations rather than relying on `@Field` alone.
- [ ] Apply defaults only with verified legacy schema evidence and approved domain rules.
- [ ] Never generate IDs, timestamps, or fresh historical state in persistence constructors.
- [ ] Test `findById`, `CouchbaseTemplate`, SQL++ queries, and read–modify–write paths.
- [ ] Design transitional queries/indexes for legacy and V2 fields; inspect `EXPLAIN` before adding indexes.
- [ ] Deploy compatible readers and inventory all old writers before migrating.
- [ ] Backfill in conditional, idempotent batches with checkpoints, reconciliation, and rollback.
- [ ] Increment `schema_version` only when all required V2 fields are valid.
- [ ] Guard CAS, write permissions, concurrency, and `preserve_expiry` during `UPDATE`s.
- [ ] Never contract old fields while V1 readers/writers or consumer backlogs remain.
- [ ] Test with real legacy JSON fixtures, malformed JSON, TTL, CAS conflicts, and rollbacks.
- [ ] Monitor fallback/version distributions and drop temporary indexes after cutover.
- [ ] Protect customer metrics/PII in migration reports per security policies.

## Official References

- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Field`, object mapping, constructors, metadata, and entity materialization.
- [Spring Data Commons — Object Mapping Fundamentals](https://docs.spring.io/spring-data/commons/reference/object-mapping.html): constructor resolution, records, property population, and immutable data.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): CRUD via KV, derived queries, and SQL++.
- [Spring Data Couchbase — Collections](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): bucket/scope/collection and entity mapping.
- [Couchbase Server — SQL++ Conditional Functions for Unknowns](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/condfununknown.html): `IFMISSING`, `IFNULL`, `IFMISSINGORNULL`.
- [Couchbase Server — SQL++ Type Functions](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/typefun.html): `ISNUMBER`, `ISSTRING`, and type checking.
- [Couchbase Server — SQL++ UPDATE](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/update.html): `SET`, `UNSET`, UPDATE predicates, and `preserve_expiry`.
- [Couchbase Server — SQL++ CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): secondary indexes, expression indexes, and `INCLUDE MISSING`.
- [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): accessing JSON bodies, CAS, and document keys.
