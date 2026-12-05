# Distinguishing Missing Fields, Null Values, and Default Values in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **non-existent field (MISSING)**, a **field with JSON `null` (NULL)**, a **valid empty value**, and an **application-supplied default value**.
2. Write SQL++ checking `IS MISSING`, `IS NULL`, and `IS VALUED`; use `IFMISSING` and `IFMISSINGORNULL` purposefully.
3. Understand limits of Java primitives, wrappers, constructors, records, and `@Field` when Couchbase data has heterogeneous schemas.
4. Design default rules at the **read layer, business layer, or migration layer**, without conflating the three.
5. Build PATCH operations with clear semantics: keep unchanged, set value, set `null`, or remove field.
6. Test legacy data, index queries, concurrent CAS updates, TTL, and repository/`CouchbaseTemplate`/reactive flows.

This lesson belongs to the **Document Modeling** chapter of the **SPRING_DATA_COUCHBASE** module. The module builds the Couchbase access layer via document mapping, repositories, `CouchbaseTemplate`, SQL++, and bucket/scope/collection, index, TTL, CAS, transaction, and reactive API design. A major source of bugs in flexible JSON systems is that **Java may not preserve every state stored by Couchbase**.

## 1. Four Documents That Look Similar in Java Yet Differ in JSON

Suppose collection `shop.catalog.products` has four product documents, each containing a name and stock state:

| Document Key | Compact JSON Body | Possible Meaning |
| --- | --- | --- |
| `product::a` | `{"name":"A"}` | Never had a `stock_quantity` field |
| `product::b` | `{"name":"B","stock_quantity":null}` | Field exists; value unknown/pending confirmation |
| `product::c` | `{"name":"C","stock_quantity":0}` | Stock quantity is known to be **0** |
| `product::d` | `{"name":"D","stock_quantity":12}` | Stock quantity is known to be **12** |

These four cases are **not equivalent**:

- `MISSING`: the `stock_quantity` key **does not exist** in the JSON object.
- `NULL`: the key exists and its value is the JSON literal `null`.
- `0`: a **valid number**, which may mean out of stock.
- `12`: another valid number.

In the business domain, defaulting missing stock data to `0` can be wrong: "unknown stock" is not synonymous with "out of stock." Conversely, a missing `visibility` field in legacy documents might legitimately mean `"DRAFT"` once approved by the business team. **Default values are an application decision, not an inherent property of JSON.**

~~~mermaid
flowchart LR
    J["JSON field stock_quantity"] --> A{"Does key exist?"}
    A -->|"No"| M["MISSING"]
    A -->|"Yes"| B{"Is value null?"}
    B -->|"Yes"| N["NULL"]
    B -->|"No"| V["VALUE: 0, 12, ..."]
    M --> P["Handling policy"]
    N --> P
    V --> P
~~~

**Note:** SQL++ has a special `MISSING` value in query expressions, yet **standard JSON has no `missing` literal**. In a JSON body, representing a missing field means **omitting the key altogether**; writing `"stock_quantity": missing` is invalid JSON.

## 2. How SQL++ Interprets MISSING, NULL, and VALUE

Couchbase SQL++ distinguishes `MISSING` from `NULL` to query documents without enforcing uniform schemas.

| SQL++ Expression | Missing Field | Field Equals `null` | Field Equals `0` or `false` |
| --- | :---: | :---: | :---: |
| `x IS MISSING` | TRUE | FALSE | FALSE |
| `x IS NOT MISSING` | FALSE | TRUE | TRUE |
| `x IS NULL` | FALSE | TRUE | FALSE |
| `x IS NOT NULL` | **TRUE** | FALSE | TRUE |
| `x IS VALUED` | FALSE | FALSE | TRUE |
| `x IS NOT VALUED` | TRUE | TRUE | FALSE |

The easiest row to misread is **`IS NOT NULL`**: in Couchbase Server SQL++, this expression checks whether the field is **not NULL**, so a **MISSING field still satisfies it**. If you genuinely need a field that exists and is non-null, use **`IS VALUED`**.

SQL++ examples:

~~~sql
-- Field has never appeared in JSON:
SELECT META(p).id AS productKey
FROM `shop`.`catalog`.`products` AS p
WHERE p.stock_quantity IS MISSING;

-- Key exists, yet JSON value is null:
SELECT META(p).id AS productKey
FROM `shop`.`catalog`.`products` AS p
WHERE p.stock_quantity IS NULL;

-- Has a value other than NULL and MISSING, including 0:
SELECT META(p).id AS productKey
FROM `shop`.`catalog`.`products` AS p
WHERE p.stock_quantity IS VALUED;
~~~

`IS VALUED` only states that a value exists; it **does not guarantee business validity**. For example, `stock_quantity: -5`, `stock_quantity: ""`, and `stock_quantity: []` are neither `NULL` nor `MISSING`, yet must be rejected by inventory rules.

### 2.1. MISSING in SELECT Results

Consider:

~~~sql
SELECT META(p).id AS productKey,
       p.stock_quantity AS stockQuantity
FROM `shop`.`catalog`.`products` AS p
USE KEYS ["product::a", "product::b", "product::c"];
~~~

Illustrative output:

~~~json
[
  {"productKey":"product::a"},
  {"productKey":"product::b","stockQuantity":null},
  {"productKey":"product::c","stockQuantity":0}
]
~~~

When an expression evaluates to `MISSING`, the corresponding attribute may **be omitted from the result object**. When it is `NULL`, the attribute typically appears with value `null`. Hence a JSON DTO created from projections can vary in shape across rows of the same query.

Do not write tests assuming "all three query rows always contain the `stockQuantity` key." Check both **field presence** and the value when present.

### 2.2. NULL, Empty, and Default Are Distinct States

~~~json
{
  "discount_percent": 0,
  "active": false,
  "note": "",
  "tags": [],
  "attributes": {}
}
~~~

All keys above **exist** and hold valid JSON values:

- `0` is a number, not null.
- `false` is a boolean, not null.
- `""` is an empty string, not null.
- `[]` is an empty array.
- `{}` is an empty object.

A `tags: []` field can mean "confirmed to have no tags," whereas missing `tags` can mean "document from an old schema before tags existed." Merge the two states only when **domain rules permit**.

## 3. Three Fallback Functions in SQL++

Couchbase provides functions to apply fallback values during queries.

| Function | Ignores What? | Result When First Arg Is `MISSING` | When First Arg Is `NULL` |
| --- | --- | --- | --- |
| `IFMISSING(x, fallback)` | `MISSING` only | `fallback` | Keeps `NULL` |
| `IFNULL(x, fallback)` | `NULL` only | Keeps `MISSING` | `fallback` |
| `IFMISSINGORNULL(x, fallback)` | Both | `fallback` | `fallback` |

`COALESCE(...)` is an equivalent alias for `IFMISSINGORNULL(...)` in SQL++ Server.

~~~sql
SELECT META(p).id AS productKey,
       IFMISSING(p.stock_quantity, -1) AS missingOnly,
       IFNULL(p.stock_quantity, -2) AS nullOnly,
       IFMISSINGORNULL(p.stock_quantity, -3) AS missingOrNull
FROM `shop`.`catalog`.`products` AS p
USE KEYS ["product::a", "product::b", "product::c"];
~~~

Given the earlier data, logical output is:

| Document | `missingOnly` | `nullOnly` | `missingOrNull` |
| --- | --- | --- | --- |
| `product::a` (MISSING) | `-1` | Property may be omitted (MISSING) | `-3` |
| `product::b` (NULL) | `null` | `-2` | `-3` |
| `product::c` (0) | `0` | `0` | `0` |

Values `-1`, `-2`, and `-3` are merely **illustrative sentinels** to show behavior clearly, not values to use as actual stock counts. When exposing data via APIs, prefer explicit status structures or `null` under a documented contract.

For an approved business rule: products lacking `visibility` in the **old schema** are treated as `DRAFT`, whereas an explicit `null` means "undecided" and must not be coerced to `DRAFT`:

~~~sql
SELECT META(p).id AS productKey,
       IFMISSING(p.visibility, "DRAFT") AS effectiveVisibility
FROM `shop`.`catalog`.`products` AS p;
~~~

If both `NULL` and `MISSING` should become `DRAFT`, choose `IFMISSINGORNULL` **intentionally**—never swap functions just to make a query look cleaner.

## 4. Nested Fields, Lists, and Empty Objects

Given the document:

~~~json
{
  "shipping_address": {
    "city": "Ho Chi Minh City"
  },
  "items": [],
  "notes": null
}
~~~

Cases:

| SQL++ Path | State | Explanation |
| --- | --- | --- |
| `p.shipping_address` | Valued object | Object exists |
| `p.shipping_address.city` | Valued string | Child field present |
| `p.shipping_address.postal_code` | MISSING | Child field absent from object |
| `p.items` | Empty array | Not NULL/MISSING |
| `p.notes` | NULL | Key `notes` exists with JSON null |
| `p.discount_code` | MISSING | Top-level key does not exist |

Multi-level paths must consider the **parent object** state. If `shipping_address` is missing, `shipping_address.city` cannot hold a normal value. If the parent is `null`, the path expression likewise cannot resolve as a full object. Do not inspect only the leaf property and treat every case as "no address."

In Java, distinguish:

~~~java
List<String> tags = List.of();  // List exists, currently empty.
List<String> unknownTags = null; // No mapped value yet.
~~~

Yet a Java `null` **does not by itself reveal** whether JSON stored `"tags": null` or omitted the `tags` key. Inspect the raw JSON or run a classification query before conversion when that distinction matters.

## 5. Spring Data Couchbase Entity Mapping: Where Information Is Easily Lost

With a standard POJO entity:

~~~java
package com.example.shop.catalog;

import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("catalog")
@Collection("products")
public class Product {

    @Id
    private String id;

    @Version
    private Long version;

    @Field("display_name")
    private String displayName;

    @Field("stock_quantity")
    private Integer stockQuantity;

    @Field
    private boolean active;

    @Field("review_note")
    private String reviewNote;

    @Field
    private List<String> tags = new ArrayList<>();

    protected Product() {
        // Constructor used for materialization.
    }

    public Product(String id, String displayName) {
        this.id = id;
        this.displayName = displayName;
        this.active = false;
        this.tags = new ArrayList<>();
    }

    public String getId() { return id; }
    public String getDisplayName() { return displayName; }
    public Integer getStockQuantity() { return stockQuantity; }
    public boolean isActive() { return active; }
    public String getReviewNote() { return reviewNote; }
    public List<String> getTags() { return List.copyOf(tags); }

    public void setStockQuantity(Integer stockQuantity) {
        if (stockQuantity != null && stockQuantity < 0) {
            throw new IllegalArgumentException("Stock quantity cannot be negative");
        }
        this.stockQuantity = stockQuantity;
    }
}
~~~

This is an **illustrative design**, not a guarantee that Java nulls are written as JSON nulls by converters in every version/configuration.

Key takeaways:

- `@Id` is the Couchbase **document key**, not a JSON `id` field.
- `@Version` holds **CAS metadata**, not `schema_version`.
- `@Field("stock_quantity")` maps the Java property `stockQuantity` to JSON name `stock_quantity`.
- `Integer stockQuantity` receives `null` in Java, which **can represent either MISSING or NULL** after materialization. Never conclude the raw JSON state from `getStockQuantity() == null` alone.
- Java's `boolean active` defaults to `false`. A document missing `active` can look identical to one with `active: false` in code; losing that distinction can cause business bugs. When "unknown" matters, consider `Boolean`.
- `tags = new ArrayList<>()` is a Java field initializer. Do not assume initializers are always preserved or always overwritten with null across **every** materialization path: test constructors, converters, and existing data on your active Spring Data version.
- `reviewNote == null` does not prove JSON stored `review_note: null`.

### 5.1. Choosing Primitives vs. Wrappers

| Requirement | Suggested Java Type | Why |
| --- | --- | --- |
| Required value always present, validated before reading | `int`, `long`, `boolean` | Avoids null checks after valid data |
| Need to represent **no value yet** | `Integer`, `Long`, `Boolean` | Provides Java `null` state, though still collapses JSON missing/null |
| Need to distinguish **MISSING**, **NULL**, and **VALUE** | Explicit DTO/state or raw JSON inspection | A single `Integer` wrapper lacks three distinct states |
| List always valid and may be empty | `List<T>` with canonical normalization | Define separate rules for legacy missing/null data |

**Do not use `Optional<T>` as a blanket solution for every entity field.** `Optional` fits return APIs well; how persistence converters treat `Optional` properties depends on version/configuration and must be tested. To express three states, an explicit domain type is clearer.

## 6. Constructors, Records, and Default Values on Readback

Suppose we use a Java record:

~~~java
import java.util.List;
import java.util.Objects;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public record CatalogItem(
    @Id String id,
    @Field("display_name") String displayName,
    @Field List<String> tags,
    @Field("stock_quantity") Integer stockQuantity
) {
    public CatalogItem {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(displayName, "displayName");
        tags = tags == null ? List.of() : List.copyOf(tags);
    }
}
~~~

A record uses its canonical constructor for materialization. When `tags` is missing or mapped to Java `null`, `tags == null ? List.of() : ...` produces an empty list. This is a **Java-layer default policy** that leaves the underlying JSON untouched. Once instantiated, you can no longer tell from `item.tags()` whether `tags` was originally MISSING or NULL.

Likewise, if the constructor enforces `stockQuantity != null` while legacy data lacks `stock_quantity`, reading will **fail**. That is no reason to silently turn missing stock into `0`. Decide upfront what legacy data actually means.

### 6.1. Do Not Generate Historical Data Inside Persistence Constructors

~~~java
// Wrong if this constructor is also used to load legacy documents:
public Order(String id, String status) {
    this.id = id;
    this.status = status;
    this.createdAt = Instant.now();
}
~~~

If `createdAt` is MISSING in legacy data, using `Instant.now()` "invents" a new creation timestamp on every read. For historical timestamps, run a migration or use a separate factory **for creation**, while the persistence constructor restores persisted values.

### 6.2. A Default Value Does Not Mean the Field Was Saved

Suppose an API returns `"visibility": "DRAFT"` even when an old document lacks `visibility`; if the DTO/service fills in the default, **the document in Couchbase still lacks that key**.

Consequences:

- A SQL++ query `WHERE visibility = "DRAFT"` will miss old documents even though the API displays `DRAFT`.
- An index on `visibility` does not treat MISSING as `DRAFT` automatically.
- Another service reading via raw SDK still sees MISSING.
- A later full `save` writes the new field, mixing schemas unless migration is controlled.

Therefore, state explicitly whether a default is a **display value**, a **processing-time domain value**, or a **persisted storage value**.

## 7. Three Layers for Applying Defaults and Their Trade-offs

| Layer | Example | Pros | Risks |
| --- | --- | --- | --- |
| **Read fallback** in DTO/query | `IFMISSING(p.visibility, "DRAFT")` | Modifies no data; easy compatibility rollout | Underlying JSON stays MISSING; other filters/indexes may behave differently |
| **Domain default** in creation factory/constructor | `Product.create(...)` sets `visibility=DRAFT` | Ensures new documents are consistent | Legacy documents and other writers may still omit it |
| **Data migration** | `UPDATE ... SET visibility="DRAFT" WHERE ... IS MISSING` | Unifies stored data; simplifies queries | Needs backups, CAS/concurrent write handling, index checks, and rollback |

Defaults are valid only when backed by **justified business rules**. For stock counts, monetary amounts, consent flags, access permissions, or payment statuses, coercing `MISSING`/`NULL` to a number or boolean can cause wrong system decisions. For permissions, **fail closed** when information is missing: never grant access via a default.

To make choices verifiable, document the contract as a table:

| Field | MISSING Means | NULL Means | Valid Values |
| --- | --- | --- | --- |
| `visibility` | Old schema doc; read policy temporarily assumes `DRAFT` | Status assignment incomplete; needs handling | `DRAFT`, `PUBLIC`, `ARCHIVED` |
| `stock_quantity` | No stock data yet | Pending inventory count | Non-negative integer |
| `review_note` | Never had a note | Note cleared/unknown per contract | String, including `""` if permitted |
| `tags` | Not yet migrated | Unconfirmed | Array, including `[]` |

This is purely a **sample contract**. Another system may treat `NULL` as clearing a note and `MISSING` as keeping old schema semantics; what matters is that all writers and readers agree rather than guessing from syntax.

## 8. HTTP PATCH: An Omitted Field Is Not a Request to Set Null

An HTTP PATCH endpoint may receive three payloads:

~~~json
{}
~~~

~~~json
{"reviewNote": null}
~~~

~~~json
{"reviewNote": ""}
~~~

Per your PATCH contract, they can mean:

- `{}`: **keep** `reviewNote` unchanged.
- `{"reviewNote":null}`: **clear the value**, either by saving JSON `null` or removing the key; document the chosen behavior.
- `{"reviewNote":""}`: **set empty string**, if business rules allow it.

You cannot use a DTO like:

~~~java
public record ProductPatch(String reviewNote) {}
~~~

and rely on `patch.reviewNote() == null` to distinguish "client omitted the field" from "client explicitly sent null." Both collapse to Java `null` in the DTO.

### 8.1. Using JsonNode to Preserve Field Presence

Example at the controller/service layer (request JSON parsed via Jackson):

~~~java
import com.fasterxml.jackson.databind.JsonNode;

public void inspectPatch(JsonNode payload) {
    if (!payload.has("reviewNote")) {
        // KEEP: client did not include this field in the request.
        return;
    }

    JsonNode node = payload.get("reviewNote");
    if (node.isNull()) {
        // CLEAR: client explicitly sent null.
        return;
    }

    if (!node.isTextual()) {
        throw new IllegalArgumentException("reviewNote must be a string or null");
    }

    String nextValue = node.textValue(); // May be "".
    // SET_VALUE: run validation and update with CAS.
}
~~~

`JsonNode.has(...)` differs from checking Java `null`. Production logic must also restrict which fields are patchable, enforce input size limits, check permissions, and handle unknown fields.

### 8.2. Designing a Four-State Persistence Operation

When updating JSON in Couchbase, separate **update intent** from **final value**:

| Intent | Meaning | Suitable Implementation |
| --- | --- | --- |
| KEEP | Leave field untouched | Emit no mutation for that path |
| SET_VALUE | Set `"text"`, `0`, `false`, `[]`, ... | Write field with exact type |
| SET_NULL | Key exists with JSON literal `null` | SQL++ `SET field = NULL` or appropriate SDK sub-document op |
| REMOVE | Key disappears, becoming MISSING | SQL++ `UNSET field` or SDK sub-document remove |

`@Field`/POJO setters do not natively expose this four-state interface. If the API must **remove the key** rather than store JSON `null`, do not simply call `setReviewNote(null)` assuming every converter writes what you want. Use explicit sub-document/SQL++ mutations or model update operations explicitly in the service.

Watch out for **JSON Merge Patch (RFC 7396)**: in that standard, `null` means **delete member**, not "store literal null." If your API follows Merge Patch, do not redefine `null` as `SET_NULL` without documenting the deviation. Keep HTTP JSON, service update commands, and Couchbase JSON bodies cleanly separated.

## 9. SET NULL and UNSET Differ in SQL++

Given a `Product` document:

~~~json
{
  "name": "Coffee",
  "review_note": "Under review"
}
~~~

To keep the key while setting its value to JSON null:

~~~sql
UPDATE `shop`.`catalog`.`products` AS p
USE KEYS "product::coffee250"
SET p.review_note = NULL;
~~~

Intended body result:

~~~json
{
  "name": "Coffee",
  "review_note": null
}
~~~

To remove the key completely from the body:

~~~sql
UPDATE `shop`.`catalog`.`products` AS p
USE KEYS "product::coffee250"
UNSET p.review_note;
~~~

Intended body result:

~~~json
{
  "name": "Coffee"
}
~~~

After the first operation, `review_note IS NULL` is true; after the second, `review_note IS MISSING` is true. Both mutate the document, so **CAS changes**. If the application already loaded the entity with Spring Data `@Version`, a `save` with the old CAS will report a conflict.

**Never treat `SET p.review_note = NULL` and `UNSET p.review_note` as interchangeable.** Logging, auditing, data exports, indexes, and business logic can distinguish the two states.

## 10. Migrating Legacy Documents: Apply Defaults Only with Sufficient Evidence

Suppose `Product` previously lacked `visibility`, while the new version requires every `Product` to have `visibility`. Agreed rule: **only documents missing the field receive `"DRAFT"`**; leave `visibility: null` untouched because it requires manual review.

Workflow:

1. Count documents with `visibility IS MISSING`, `IS NULL`, and `IS VALUED` per document type and collection.
2. Inspect sample JSON to make sure defaults are not accidentally applied to non-Product documents.
3. Ensure new writers always write valid `visibility` before or alongside migration.
4. Back up data and prepare rollback or conditional/idempotent fixes.
5. Run small batches, monitoring CAS errors, index lag, and query impact.
6. Reconcile MISSING/NULL/VALUE ratios after each batch; scale out only when verified.

Example SQL++ assuming bodies contain `entity_kind: "PRODUCT"`:

~~~sql
-- Determine how many legacy documents need migration:
SELECT COUNT(1) AS missingCount
FROM `shop`.`catalog`.`products` AS p
WHERE p.entity_kind = "PRODUCT"
  AND p.visibility IS MISSING;
~~~

Only after agreeing on the business default:

~~~sql
UPDATE `shop`.`catalog`.`products` AS p
SET p.visibility = "DRAFT"
WHERE p.entity_kind = "PRODUCT"
  AND p.visibility IS MISSING;
~~~

If actual JSON lacks `entity_kind`, use a discriminator predicate that **genuinely exists** (such as a verified `_class`) or a verified document-key list. **Never invent a type-filter field and run UPDATE.**

Important:

- The statement updates only **MISSING**. Documents with `visibility: null` are not converted to `"DRAFT"`.
- Active writers may write concurrently; a SQL++ `UPDATE` does not automatically prevent business conflicts with services.
- Batch mutations trigger secondary index updates; measure overhead and scan consistency.
- Ensure a **preserve expiry** policy if documents carry TTL. Do not assume every update path preserves or resets expiry identically; check APIs, options, and server version.
- For large datasets, run controlled batches with backups and mismatch audits rather than unmonitored cluster-wide `UPDATE`s.

### 10.1. Do Not Blindly Convert NULL to MISSING

Someone might ask to strip `review_note: null` fields to save space and unify schemas:

~~~sql
UPDATE `shop`.`catalog`.`products` AS p
UNSET p.review_note
WHERE p.review_note IS NULL;
~~~

This **changes data semantics** if clients previously distinguished "user cleared the note" (NULL) from "note field never existed" (MISSING). Apply only when all readers, API contracts, and audit rules agree to merge the two states.

## 11. Indexes and Querying Low-Quality Data

A standard index is built from document values/expressions. For MISSING fields, **index inclusion/exclusion rules**, especially on the leading index key, affect whether and how the optimizer uses an index. Never assume that merely creating:

~~~sql
CREATE INDEX ix_products_visibility
ON `shop`.`catalog`.`products`(visibility);
~~~

makes every `visibility IS MISSING` or `IFMISSING(visibility, ...)` query use the index optimally.

Test with:

~~~sql
EXPLAIN
SELECT META(p).id AS productKey
FROM `shop`.`catalog`.`products` AS p
WHERE p.visibility IS MISSING;
~~~

and compare with:

~~~sql
EXPLAIN
SELECT META(p).id AS productKey
FROM `shop`.`catalog`.`products` AS p
WHERE p.visibility = "DRAFT";
~~~

If business logic queries `IFMISSING(p.visibility, "DRAFT")`, inspect whether the optimizer picks an index, when an expression index is needed, or whether migrating the field for uniform schema is better. Never create indexes on guesswork; check `EXPLAIN`, latency, and write impact.

### 11.1. Detecting Wrong Types Even When a Field Is Valued

`IS VALUED` does not check data type. For example:

~~~json
{"stock_quantity": "12"}
~~~

differs in type from:

~~~json
{"stock_quantity": 12}
~~~

A document containing string `"12"` passes `IS VALUED`, yet a Java `Integer` mapper or arithmetic expression may handle it differently depending on the converter. Separate **presence** checks from **type and range** checks.

SQL++ supports type-checking functions such as `ISNUMBER(...)` depending on version context; for example:

~~~sql
SELECT META(p).id AS productKey
FROM `shop`.`catalog`.`products` AS p
WHERE p.stock_quantity IS VALUED
  AND NOT ISNUMBER(p.stock_quantity);
~~~

Verify function compatibility on your target Couchbase Server version and distinguish wrong-type data from negative numbers. For money, inventory, and security state, **reject or route to data remediation** rather than performing uncontrolled implicit casts.

## 12. Repositories, CouchbaseTemplate, and SDK: Choosing Where to Inspect State

Repositories receive an entity with mapped Java types:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository extends CouchbaseRepository<Product, String> {
}
~~~

~~~java
Product product = productRepository
    .findById("product::coffee250")
    .orElseThrow();

Integer stock = product.getStockQuantity();
if (stock == null) {
    // No reliable quantity in the materialized Java model.
    // Do not conclude whether raw JSON was MISSING or NULL from this line alone.
}
~~~

This typically uses the **Key-Value path by document key**, needing no secondary index. `CouchbaseTemplate` uses the same entity mapping metadata:

~~~java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

public Product load(CouchbaseTemplate template, String key) {
    return template.findById(Product.class).one(key);
}
~~~

If you must **accurately distinguish MISSING from NULL in raw JSON**, read the body via the Couchbase Java SDK or query SQL++ with `IS MISSING`/`IS NULL` before converters collapse them into Java properties:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;

Collection products = cluster.bucket("shop")
    .scope("catalog")
    .collection("products");

GetResult result = products.get("product::coffee250");
JsonObject body = result.contentAsObject();

boolean hasStockField = body.containsKey("stock_quantity");
Object rawStock = hasStockField ? body.get("stock_quantity") : null;

if (!hasStockField) {
    // MISSING: JSON lacks the stock_quantity key.
} else if (rawStock == null) {
    // NULL: key exists but JSON value is null.
} else {
    // VALUE: must validate type and constraints before using.
}
~~~

This check preserves **key presence in the body** instead of reading only an `Integer`. When consistency matters, read the body once and inspect that same snapshot; never call the repository and then call the SDK separately assuming the document could not change in between.

In addition, `GetResult` provides CAS metadata. When conditional updates are needed, coordinate mutations with CAS to prevent concurrent overwrites.

## 13. CAS, Transactions, TTL, and Reactive Do Not Erase These Distinctions

| Mechanism | How It Relates to MISSING/NULL/Defaults |
| --- | --- |
| **CAS / `@Version`** | Concurrent requests reading and updating a field can conflict; retries must re-read and re-evaluate policies on the current value |
| **Transactions** | When multiple documents must be migrated/written together under business invariants, consider multi-doc transactions; separate `save` calls do not form a transaction |
| **TTL / expiry** | Expiration metadata lives outside the JSON body; a JSON field `expires_at: null` does not set or clear TTL |
| **SQL++ indexes** | Queries on MISSING/NULL have distinct index behavior; `EXPLAIN` and index consistency matter |
| **Reactive API** | `Mono<Product>`/`Flux<Product>` cannot recover JSON state lost once mapped to `Integer null`; use DTOs/SDK/SQL++ if distinction is required |
| **Collections** | The same field name can have different contracts across collections; target migrations to the exact keyspace and entity type |

Suppose service A sets `review_note: null` via SQL++, while service B previously loaded `Product` with an older CAS. B's `save` is rejected due to CAS mismatch. B must never retry by blindly re-saving the stale snapshot: doing so would **resurrect the cleared note**. Re-reading data and re-applying the PATCH intent is essential.

Reactive APIs only alter I/O scheduling; they do not enforce schema constraints or add default rules. High-concurrency document PATCHes still require CAS checks, bounded retries, and idempotency around side effects.

## 14. Test Matrix: Verifying Every State Against Real Couchbase

A strong test suite creates fixtures with **exact JSON bodies**, then reads and writes through the paths the application actually uses.

| Fixture | JSON | What to Verify |
| --- | --- | --- |
| A | `{"name":"A"}` | SQL++ `IS MISSING` is true; what does the entity receive on materialization? |
| B | `{"name":"B","stock_quantity":null}` | SQL++ `IS NULL` is true; is the Java wrapper null? |
| C | `{"name":"C","stock_quantity":0}` | SQL++ `IS VALUED` is true; Java preserves `0` |
| D | `{"name":"D","stock_quantity":12}` | Java preserves `12` |
| E | `{"name":"E","tags":[]}` | Empty list, not treated as missing |
| F | `{"name":"F","tags":null}` | Intentional null handling |
| G | `{"name":"G","stock_quantity":"12"}` | Type mismatch; detected or handled by explicit converter policy |
| H | `{"name":"H","visibility":"DRAFT"}` | Persisted default visible to queries and indexes |

### 14.1. SQL++ Verifying All Three States

~~~sql
SELECT META(p).id AS productKey,
       p.stock_quantity IS MISSING AS isMissing,
       p.stock_quantity IS NULL AS isNull,
       p.stock_quantity IS VALUED AS isValued,
       IFMISSING(p.stock_quantity, -1) AS missingFallback,
       IFMISSINGORNULL(p.stock_quantity, -2) AS anyFallback
FROM `shop`.`catalog`.`products` AS p
USE KEYS ["product::a", "product::b", "product::c", "product::d"];
~~~

Tests should assert **field presence** in results, not just stringified values. When using DTO records where every component is required, account for `MISSING` projections omitting keys.

### 14.2. Testing Migration Idempotency

After migrating `visibility IS MISSING` → `DRAFT`, re-run the migration on the same dataset:

- Zero documents are updated a second time if `visibility` is already present.
- Documents with `visibility: null` remain unchanged per policy.
- Documents with `visibility: "PUBLIC"` remain unchanged.
- Other writers running old code might create new documents missing the field; verify concurrent write paths.
- Monitor CAS/expiry changes and index updates, not just document counts.

### 14.3. Testing PATCH

For `reviewNote`, send four requests: field omitted, `null`, `""`, and a real string. After each request, inspect the **raw JSON body** and confirm exact `KEEP`, `SET_NULL`, `REMOVE`, or `SET_VALUE` semantics per the API contract. If the contract specifies `REMOVE`, the key must be **absent**, not merely Java `null`.

## 15. Common Pitfalls

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Java `int stockQuantity` reads as `0` despite old doc lacking field | Primitives cannot represent "unknown" | Use wrappers/domain states and audit legacy data |
| API returns `DRAFT` yet SQL++ filtering `DRAFT` misses documents | Default applied only on read; JSON remains MISSING | Align query fallbacks or run an intentional migration |
| `IS NOT NULL` returns documents missing the field | Misunderstood SQL++ semantics | Use `IS VALUED` to exclude both NULL and MISSING |
| `IFMISSING` does not replace `null` | Function handles MISSING only | Use `IFMISSINGORNULL` if contract permits merging |
| PATCH omits field yet service clears value | DTO does not track field presence | Inspect `JsonNode`/presence; separate KEEP |
| PATCH sends `null` yet DB stays unchanged | Mapper/patch handler skips nulls | Decide between SET_NULL and REMOVE and emit explicit mutation |
| Java `tags` is empty yet Couchbase lacks the field | Initializer/constructor masks MISSING | Inspect raw JSON and test materialization |
| Legacy doc makes record constructor throw | Newly required field is missing/null in old JSON | Compatible reader or verified migration |
| `IS VALUED` accepts `stock_quantity: "12"` | `VALUED` does not check types | Validate types and value ranges separately |
| `SET field=NULL` assumed to delete the field | Confused NULL with MISSING | Use `UNSET` when the key must be removed |
| Migration overwrites newer data | Concurrent writes or overly broad WHERE clause | Use CAS/transactions or conditional batches with reconciliation |
| MISSING query is slow despite an index | Index does not cover MISSING/fallback expressions | Check `EXPLAIN`, adjust index/query, or normalize data |
| TTL resets after migration | Expiry/preserve-expiry options overlooked | Verify how mutations handle expiry |
| HTTP API and Couchbase JSON differ | Jackson/DTO and Couchbase mapper are separate layers | Keep HTTP and persistence contracts distinct |

## 16. Practice Exercise: Order Data with a New Discount Field

**Prompt:** a system has `Order` in `shop.sales.orders`. Field `discount_percent` was added in schema version 2, while legacy schema version 1 documents lack it. Approved business rules:

- **MISSING:** legacy schema orders had no discount; display as `0` and migrate to `0`.
- **NULL:** discount is pending review; **do not** auto-convert to `0`.
- **Number `0`:** confirmed no discount.
- **Positive `1..100`:** valid discount percentage.
- **Negative or string type:** corrupted data requiring remediation.

Sample documents:

~~~json
{"schema_version":1,"status":"CONFIRMED"}
~~~

~~~json
{"schema_version":2,"discount_percent":null,"status":"REVIEW"}
~~~

~~~json
{"schema_version":2,"discount_percent":0,"status":"CONFIRMED"}
~~~

### 16.1. Display Query Preserving NULL

~~~sql
SELECT META(o).id AS orderKey,
       o.discount_percent IS MISSING AS missingDiscount,
       o.discount_percent IS NULL AS pendingReview,
       IFMISSING(o.discount_percent, 0) AS effectiveDiscount
FROM `shop`.`sales`.`orders` AS o;
~~~

`effectiveDiscount` receives `0` when MISSING, yet stays `null` during REVIEW. The UI must check `pendingReview` instead of printing `0%` unconditionally.

### 16.2. Migration Targeting Old Schema Only

~~~sql
UPDATE `shop`.`sales`.`orders` AS o
SET o.discount_percent = 0,
    o.schema_version = 2
WHERE o.schema_version = 1
  AND o.discount_percent IS MISSING;
~~~

Run this query only after backups, old-schema audits, and concurrent-writer checks. When `discount_percent` is NULL, this statement **leaves it untouched**, regardless of version 1 or 2. Documents missing `schema_version` must be classified separately.

### 16.3. Java Code Reading Mapped Data

~~~java
public String discountLabel(Integer discountPercent) {
    if (discountPercent == null) {
        return "Discount not yet determined";
    }
    if (discountPercent < 0 || discountPercent > 100) {
        throw new IllegalArgumentException("Invalid discount");
    }
    return discountPercent + "%";
}
~~~

After mapping, `Integer == null` is **not enough** to distinguish MISSING from NULL, so applying `0` for schema 1 must rely on **source schema attributes or migrated values**, never guessing between the two from a bare `Integer`.

### Self-Check Questions

1. **Are `{"x":null}` and `{}` identical?** No. One is NULL; the other is MISSING.
2. **Does `x IS NOT NULL` exclude MISSING in SQL++?** No; use `IS VALUED` to exclude both.
3. **Does `IFMISSING(x,0)` turn `null` into `0`?** No.
4. **Does `IFMISSINGORNULL(x,0)` turn `null` into `0`?** Yes; use only when business rules allow it.
5. **Are `false`, `0`, `""`, `[]` considered MISSING?** No; they are present JSON values.
6. **Does a null `Integer` prove the raw JSON had `"x":null`?** No; the field could be MISSING.
7. **Does adding a default in a constructor fix legacy documents?** No, unless the document is subsequently saved or migrated.
8. **How does `SET x=NULL` differ from `UNSET x`?** `SET` creates/keeps the key with null; `UNSET` deletes the key.
9. **Should PATCH `{}` delete an omitted field?** No, if the contract defines omitted fields as KEEP.
10. **Is a secondary index needed for `findById(key)`?** No, that is a key-based KV lookup.
11. **Can a reactive repository preserve MISSING/NULL if both map to Java null?** No; non-blocking I/O does not recover discarded distinction.
12. **Does CAS change when mutating a field from MISSING to NULL?** Yes, if the document write succeeds; CAS tracks document mutations.

## 17. Application Checklist

- [ ] Write an explicit domain contract per field: MISSING, NULL, VALUE, and defaults.
- [ ] Never treat `0`, `false`, `""`, `[]`, or `{}` as "no value."
- [ ] Use `IS MISSING`, `IS NULL`, and `IS VALUED` instead of guessing from NULL comparisons.
- [ ] Choose `IFMISSING` vs. `IFMISSINGORNULL` per exact preserve/coalesce semantics.
- [ ] When using `Integer`/`Boolean`/records, document what distinctions are lost after mapping.
- [ ] Place every default at one explicit layer: read fallback, business factory, or migration.
- [ ] Never use persistence constructors to fabricate fresh historical timestamps or IDs.
- [ ] Define clear PATCH contracts: KEEP, SET_VALUE, SET_NULL, REMOVE.
- [ ] Use `UNSET` to remove keys and `SET NULL` to write literal null.
- [ ] Before migrating, audit MISSING/NULL/VALUE distributions, wrong types, and legacy schema versions.
- [ ] Protect CAS, expiry, and concurrent writers when updating documents.
- [ ] Inspect `EXPLAIN` when querying MISSING/NULL/fallbacks across collections.
- [ ] Verify converter behavior against real JSON rather than unit-testing Java constructors alone.
- [ ] Use explicit DTOs and policies when HTTP JSON differs from Spring Data persistence JSON.

## Official References

- [Couchbase Server — SQL++ Data Types](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/datatypes.html): distinguishing MISSING and NULL in the SQL++ data model.
- [Couchbase Server — Comparison Operators](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/comparisonops.html): `IS MISSING`, `IS NULL`, `IS VALUED`, and comparison operators.
- [Couchbase Server — Conditional Functions for Unknowns](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/condfununknown.html): `IFMISSING`, `IFNULL`, `IFMISSINGORNULL`, and `COALESCE`.
- [Couchbase Server — UPDATE](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/update.html): `SET`, `UNSET`, UPDATE predicates, and manipulating JSON fields.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Field`, object creation, constructors, `@Id`/`@Version`, and mapping.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): key-based KV access and SQL++ queries.
- [Spring Data Commons — Object Mapping Fundamentals](https://docs.spring.io/spring-data/commons/reference/object-mapping.html): constructors, records, and property population when data may be missing.
