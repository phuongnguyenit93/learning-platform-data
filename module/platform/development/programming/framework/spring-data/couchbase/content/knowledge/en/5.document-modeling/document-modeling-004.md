# Nested Objects, Lists, Sets, and Maps in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Represent **nested Java objects** as JSON objects and distinguish them from standalone Couchbase documents.
2. Map `List<T>`, `Set<T>`, and `Map<String, V>` to suitable JSON structures, understanding differences in ordering, uniqueness, and keys.
3. Build a `@Document` entity with value objects, child lists, tag sets, and extensible attribute maps.
4. Read/write nested structures via repositories or `CouchbaseTemplate`; query child fields and arrays with SQL++.
5. Handle missing data, incompatible types, concurrent writes, document growth, and indexing requirements.

In the **Document Modeling** section of the **SPRING_DATA_COUCHBASE** module, document mapping connects Java classes to JSON in Couchbase. Embedding nested objects and collections reduces read round-trips, but must be grounded in aggregate design and data access patterns; repositories, templates, SQL++, CAS, TTL, transactions, and reactive APIs only work effectively when the document structure matches actual read/write requirements.

## 1. Four Java Structures and Their JSON Representation

Couchbase stores JSON, not raw in-memory Java object graphs. JSON has objects, arrays, strings, numbers, booleans, and null, but has no `Set` type or Java generics at the storage level. Spring Data Couchbase provides converters to translate data back and forth.

| Java Model | Common JSON Representation | Properties to Preserve |
| --- | --- | --- |
| `Address address` | Nested object `"address": { ... }` | Child object shares lifecycle with root document |
| `List<OrderLine> items` | Array of objects `"items": [ { ... } ]` | **Ordered**, allows duplicate elements |
| `Set<String> tags` | String array `"tags": ["sale", "coffee"]` | **Unique** in Java; JSON arrays do not enforce uniqueness themselves |
| `Map<String, String> attributes` | Object `"attributes": {"origin":"VN"}` | Dynamic string keys, one value per key |

~~~mermaid
flowchart LR
    A["Java Product @Document"] --> C["Couchbase document"]
    A --> B["Dimensions<br/>value object"]
    A --> L["List&lt;PriceTier&gt;"]
    A --> S["Set&lt;String&gt;"]
    A --> M["Map&lt;String,String&gt;"]
    B -.->|JSON object| C
    L -.->|JSON array| C
    S -.->|JSON array| C
    M -.->|JSON object| C
~~~

For a root document, nested values are written in the **same body** and share one **document key/CAS/expiry** at the root level. Nesting `Address`, `PriceTier`, or `Map` does not automatically create extra documents in the collection. **Only when you explicitly create an entity with its own `@Id` and persist it separately** do they become independent documents.

## 2. When Should You Embed Objects in the Same Document?

A child object is a good candidate for embedding when it is typically read alongside the root, managed through the root, bounded in size, and business rules require unified updates.

For example, a `Product` with packaging dimensions, a tag set, quantity price tiers, and descriptive attributes:

- **Dimensions:** width/height/depth of the product itself; read together with Product.
- **List<PriceTier>:** a few known price tiers whose order is meaningful for UI/logic.
- **Set<String>:** classification tags that must not repeat in Java.
- **Map<String, String>:** a small set of custom attributes such as `origin`, `roast`, `material`.

Conversely, millions of comments, click histories, inventory events, or independent orders **should not be embedded unboundedly** inside Product. Entities with independent lifecycles, separate update permissions, or high write contention usually belong in separate documents referenced by key.

**Distinguishing the two boundaries:** an aggregate is the unit that guarantees business invariants; a document is the unit of storage and atomic mutation. Good design often places a small aggregate inside one document, but the two concepts are not synonymous in every system.

## 3. Complete Example: Product Containing Object, List, Set, and Map

Suppose there is bucket `shop`, scope `catalog`, collection `products`. The bucket is configured via application connection settings; `@Scope` and `@Collection` bind the entity to its default storage target.

### 3.1. Root Entity Product.java

~~~java
package com.example.shop.catalog;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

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

    @Field("display_name")
    private String displayName;

    @Field
    private Dimensions dimensions;

    @Field("price_tiers")
    private List<PriceTier> priceTiers = new ArrayList<>();

    @Field
    private Set<String> tags = new LinkedHashSet<>();

    @Field
    private Map<String, String> attributes = new LinkedHashMap<>();

    @Version
    private Long version;

    protected Product() {
        // Constructor for Spring Data's materialization mechanism.
    }

    public Product(String sku, String displayName, Dimensions dimensions) {
        if (sku == null || !sku.matches("[a-z0-9-]+")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (displayName == null || displayName.isBlank() || dimensions == null) {
            throw new IllegalArgumentException("Incomplete product information");
        }
        this.id = "product::" + sku;
        this.displayName = displayName;
        this.dimensions = dimensions;
    }

    public void addPriceTier(PriceTier tier) {
        if (tier == null || priceTiers.size() >= 20) {
            throw new IllegalArgumentException("Invalid price tier or limit exceeded");
        }
        boolean exists = priceTiers.stream()
            .anyMatch(t -> t.getMinQuantity() == tier.getMinQuantity());
        if (exists) {
            throw new IllegalArgumentException("Duplicate quantity threshold");
        }
        priceTiers.add(tier);
        priceTiers.sort(Comparator.comparingInt(PriceTier::getMinQuantity));
    }

    public void addTag(String tag) {
        if (tag == null || !tag.matches("[a-z0-9-]+")) {
            throw new IllegalArgumentException("Invalid tag");
        }
        tags.add(tag);  // Set keeps each tag at most once.
    }

    public void setAttribute(String key, String value) {
        if (key == null || !key.matches("[a-z][a-z0-9_]*")
                || value == null || value.length() > 200) {
            throw new IllegalArgumentException("Invalid attribute");
        }
        if (!attributes.containsKey(key) && attributes.size() >= 30) {
            throw new IllegalArgumentException("Too many custom attributes");
        }
        attributes.put(key, value);
    }

    public String getId() { return id; }
    public String getDisplayName() { return displayName; }
    public Dimensions getDimensions() { return dimensions; }
    public List<PriceTier> getPriceTiers() { return List.copyOf(priceTiers); }
    public Set<String> getTags() { return Set.copyOf(tags); }
    public Map<String, String> getAttributes() { return Map.copyOf(attributes); }
}
~~~

Limits such as 20 price tiers, 30 attributes, and 200 characters in the example are **illustrative rules** and should be tuned to real workloads. There is no separate `Repository` for `Dimensions` or `PriceTier`: all changes to them belong to operations on `Product`.

### 3.2. Value Object Dimensions.java

~~~java
package com.example.shop.catalog;

import org.springframework.data.couchbase.core.mapping.Field;

public class Dimensions {

    @Field("width_mm")
    private int widthMm;

    @Field("height_mm")
    private int heightMm;

    @Field("depth_mm")
    private int depthMm;

    protected Dimensions() {}

    public Dimensions(int widthMm, int heightMm, int depthMm) {
        if (widthMm <= 0 || heightMm <= 0 || depthMm <= 0) {
            throw new IllegalArgumentException("Dimensions must be positive");
        }
        this.widthMm = widthMm;
        this.heightMm = heightMm;
        this.depthMm = depthMm;
    }

    public int getWidthMm() { return widthMm; }
    public int getHeightMm() { return heightMm; }
    public int getDepthMm() { return depthMm; }
}
~~~

`Dimensions` is an embedded POJO and **does not need** `@Document` or `@Id`. The mapping mechanism still maps `@Field` on nested classes. For truly immutable value objects, you can use an appropriate constructor or Java record; verify round-tripping with your Spring Data Couchbase version.

### 3.3. List Element PriceTier.java

~~~java
package com.example.shop.catalog;

import org.springframework.data.couchbase.core.mapping.Field;

public class PriceTier {

    @Field("min_qty")
    private int minQuantity;

    @Field("unit_price_vnd")
    private long unitPriceVnd;

    protected PriceTier() {}

    public PriceTier(int minQuantity, long unitPriceVnd) {
        if (minQuantity <= 0 || unitPriceVnd < 0) {
            throw new IllegalArgumentException("Invalid threshold or price");
        }
        this.minQuantity = minQuantity;
        this.unitPriceVnd = unitPriceVnd;
    }

    public int getMinQuantity() { return minQuantity; }
    public long getUnitPriceVnd() { return unitPriceVnd; }
}
~~~

### 3.4. Creating Objects and Resulting Document Shape

~~~java
Product product = new Product(
    "coffee250",
    "Coffee Beans 250 g",
    new Dimensions(90, 160, 55)
);
product.addPriceTier(new PriceTier(1, 150000));
product.addPriceTier(new PriceTier(10, 138000));
product.addTag("coffee");
product.addTag("organic");
product.addTag("coffee"); // Does not create a duplicate.
product.setAttribute("origin", "VN");
product.setAttribute("roast", "medium");
~~~

After being saved by the repository, the resulting JSON body can look like:

~~~text
Bucket:      shop
Scope:       catalog
Collection:  products
Document ID: product::coffee250
~~~

~~~json
{
  "_class": "com.example.shop.catalog.Product",
  "display_name": "Coffee Beans 250 g",
  "dimensions": {
    "width_mm": 90,
    "height_mm": 160,
    "depth_mm": 55
  },
  "price_tiers": [
    {"min_qty": 1, "unit_price_vnd": 150000},
    {"min_qty": 10, "unit_price_vnd": 138000}
  ],
  "tags": ["coffee", "organic"],
  "attributes": {
    "origin": "VN",
    "roast": "medium"
  }
}
~~~

This is an **illustrative JSON structure** under standard mapping; `_class` may appear depending on type mapper configuration. Document key `product::coffee250` and CAS `version` are not business fields in the JSON body. The order of the two `tags` elements above illustrates this write, **not a guarantee of `Set` ordering** as the system converts, reloads, and uses different Set implementations.

## 4. Nested Objects: Objects Inside the Same Document

Declaration:

~~~java
@Field
private Dimensions dimensions;
~~~

Typically produces:

~~~json
{
  "dimensions": {
    "width_mm": 90,
    "height_mm": 160,
    "depth_mm": 55
  }
}
~~~

Field names at every level follow mapping rules. Therefore, in SQL++ you reference `dimensions.width_mm`, not the Java name `widthMm` directly if `@Field("width_mm")` is applied.

### A Nested Object Is Not a Document with Its Own Key

- `Product.id` is the key of the root document.
- `dimensions` is a JSON object in the body and has no separate CAS or TTL.
- Modifying `Dimensions` and calling `save(product)` affects the `Product` document.
- You cannot call `findById` separately for a `Dimensions` that is not persisted as a standalone entity.

If you want to read `Dimensions` without loading `Product`, or if multiple `Product`s share an entity with its own lifecycle, consider extracting it into a separate document with its own key and access mechanism; you cannot achieve that merely by adding `@Document` to a nested class without designing how it is stored and referenced.

### Constructors, Records, and Nested Classes

Spring Data needs a way to instantiate and populate properties when reading data: a no-arg constructor, a constructor selected by the persistence mechanism, or a Java record with a matching canonical constructor. Avoid **non-static inner classes** because they hold an implicit reference to the enclosing instance; use top-level classes or `static class` for value objects. If using `record Dimensions(...)`, verify property names, converters, and null handling when reading legacy documents.

## 5. List: Preserving Order and Allowing Duplicates

`List<PriceTier>` maps naturally to a JSON array. JSON arrays are ordered, making `List` a good choice when position or priority order carries business meaning. Spring Data can restore elements using the declared `PriceTier` type.

~~~java
@Field("price_tiers")
private List<PriceTier> priceTiers = new ArrayList<>();
~~~

| Property | List in Java | JSON Array |
| --- | --- | --- |
| Ordering | Yes, by index | Yes, by position |
| Duplicates | Allowed | Allowed |
| Element access | `list.get(0)` | `price_tiers[0]` |
| Element type | Generic `PriceTier` | JSON does not carry Java generics |
| Element count | Constrained by memory/app rules | Constrained by document size and system limits |

For example, `List<String>` becomes `["coffee", "tea"]`, `List<Integer>` becomes `[1, 2]`, and `List<PriceTier>` becomes `[{"min_qty": 1, ...}]`. With `List<List<String>>` or deeper nesting, JSON can represent it accordingly, though complex type mapping should be tested.

**Note on updating lists:** if multiple clients load the document concurrently, append an item, and call `save`, the later write can overwrite the earlier state without conflict management. `@Version` on the root enables CAS checks; on conflict, re-read and re-evaluate rules before retrying the write.

Do not use an ever-growing array for comments, events, or change history just because `List` maps conveniently. Every read of the whole document carries the entire array; mutations, retries, and indexes grow costly with size.

## 6. Set: Uniqueness Belongs to Java, Not JSON Arrays

`Set<String>` is used when a tag may appear at most once in the domain model:

~~~java
@Field
private Set<String> tags = new LinkedHashSet<>();
~~~

~~~java
tags.add("coffee");
tags.add("organic");
tags.add("coffee"); // Returns false; Set still has only two elements.
~~~

JSON only has arrays, so data is typically stored as `["coffee", "organic"]`. When working with `Set`:

1. **Do not rely on order:** `HashSet` has no guaranteed order; `LinkedHashSet` preserves insertion order in memory, but round-tripping through converters should not be treated as a UI ordering contract. If stable ordering is needed, use a `List` and enforce uniqueness yourself.
2. **Uniqueness follows `equals`/`hashCode`:** `Set<String>` handles string equality cleanly; for `Set<Tag>`, define proper equality semantics or use immutable value types.
3. **JSON does not reject duplicates itself:** data written via another SDK or SQL++ could contain `["coffee","coffee"]`. When read back into a `Set`, duplicates may be dropped by the converter; do not expect exact preservation of the input array.
4. **Test actual mapping:** different Spring Data/SDK versions and custom converters may differ in the collection implementation instantiated. Write round-trip tests for `Set` rather than guessing the returned implementation class.

For example, a `Set` containing mutable `ProductOption` objects easily breaks if properties used in `hashCode()` are mutated after insertion into the `Set`. Prefer immutable value objects or stable string keys.

## 7. Map: JSON Objects with Dynamic Keys

`Map<String, String>` fits when attribute names are not fixed, values share the same type, and entry counts are bounded:

~~~java
@Field
private Map<String, String> attributes = new LinkedHashMap<>();
~~~

~~~json
{
  "attributes": {
    "origin": "VN",
    "roast": "medium",
    "packaging": "paper"
  }
}
~~~

During mapping, each entry becomes a name–value pair in a JSON object. **JSON keys are strings**; hence `Map<String, V>` is the clear choice. Do not assume `Map<Integer, V>` or maps with arbitrary object keys round-trip as expected; those cases require verified conversion rules.

### Map of Nested Values

You can model:

~~~java
@Field("warehouses")
private Map<String, WarehouseInfo> warehouses;
~~~

~~~json
{
  "warehouses": {
    "hn": {"zone": "north", "priority": 1},
    "hcm": {"zone": "south", "priority": 2}
  }
}
~~~

This is still **one** document; `WarehouseInfo` is a child object, and `hn`/`hcm` are merely keys inside the map. If warehouse count, stock state, or update frequency grows large, separating warehouse data into its own aggregate/document is better.

### When Not to Use Map?

Do not replace every fixed field with `Map<String, Object>` just to get a "flexible schema." Overly broad maps forfeit compile-time type checking, complicate conversion of numbers and nested objects, and easily spawn inconsistent data variants that are hard to query and index. For stable structures like `address.city`, using a POJO with explicit `@Field` annotations is usually better.

If keys originate from users, restrict length, allowed characters, entry count, and key allowlists. Dynamic keys also affect SQL++: **values** can be safely parameterized, but query field paths must be controlled or selected from an allowlist; never concatenate raw user input into SQL++ expressions.

## 8. Differences Between Null, Missing Fields, and Empty Collections

In JSON and Java, several states look similar yet carry different meanings:

| Existing JSON | Java May Receive | Meaning to Decide |
| --- | --- | --- |
| `"tags": []` | Empty Set/List | Field exists, currently has zero elements |
| `"tags": null` | `null` or converter-defined value | Field exists with JSON null |
| `tags` absent | `null`, initialized value, or constructor/mapping default | Field was never written or was unset |
| `"attributes": {}` | Empty Map | Object exists with no entries |
| `"dimensions": {}` | Object with default/missing fields | Object exists but lacks required data |
| `"price_tiers": [{...}]` | List of child values | Must validate each element's shape |

Under default mapping rules, `null` Java properties are typically omitted from the body; documents written by other SDKs or SQL++ may still contain explicit JSON `null`s. Consequently, **MISSING** and **NULL** are distinct cases in SQL++, and Java code must have an explicit handling strategy.

A common pitfall: a newer entity initializes `tags = new LinkedHashSet<>()`, while legacy documents lack the `tags` field; depending on constructor and mapping behavior, the loaded object may not be empty as expected. Verify with integration tests. In business APIs, you can normalize collections after loading or run migrations; never assume all existing data matches the current Java class schema.

**Constraint recommendation:** nested structures should have invariants enforced by the aggregate root: `dimensions` is never null, `priceTiers` has no duplicate thresholds, `tags` has at most N items, and `attributes` contains only valid keys/values.

## 9. Using Repositories and Templates to Read/Write Nested Structures

Root repository:

~~~java
package com.example.shop.catalog;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository extends CouchbaseRepository<Product, String> {
}
~~~

Service operating through the root:

~~~java
import org.springframework.stereotype.Service;

@Service
public class ProductCatalogService {
    private final ProductRepository products;

    public ProductCatalogService(ProductRepository products) {
        this.products = products;
    }

    public Product createExample() {
        Product product = new Product(
            "coffee250", "Coffee Beans 250 g",
            new Dimensions(90, 160, 55)
        );
        product.addPriceTier(new PriceTier(1, 150000));
        product.addPriceTier(new PriceTier(10, 138000));
        product.addTag("coffee");
        product.addTag("organic");
        product.setAttribute("origin", "VN");
        return products.save(product);
    }

    public Product addTag(String productId, String tag) {
        Product product = products.findById(productId)
            .orElseThrow(() -> new IllegalArgumentException("Product not found"));
        product.addTag(tag);
        return products.save(product);
    }
}
~~~

With a known document key, `findById` normally takes the **Key-Value** path and needs no secondary index on `tags` or `attributes`. Spring Data mapping serializes `Product` into a JSON body and deserializes it back when you call the repository.

`CouchbaseTemplate` uses the same mapping system:

~~~java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

public Product find(CouchbaseTemplate template, String id) {
    return template.findById(Product.class).one(id);
}
~~~

This reads the root by key; do not create repositories for child objects. For high-frequency updates to a few nested paths, the Couchbase SDK offers **sub-document** operations, though you must weigh CAS, invariant protection, and synchronization with the entity mapper. Direct sub-document calls do not automatically enforce domain rules inside methods like `Product.addTag`.

**Creation note:** `save` does not automatically replace an *insert-only* operation. If duplicate `productId` creation must be prevented, use controlled insert semantics and handle key-already-exists errors. If multiple clients concurrently modify lists/maps, use optimistic locking with `@Version` and handle conflicts.

## 10. Querying Nested Fields, Arrays, and Maps with SQL++

Queries must use **actual JSON field names**. Sample data resides in `shop.catalog.products`.

### 10.1. Filtering Fields of a Nested Object

~~~sql
SELECT META(p).id AS productId, p.display_name, p.dimensions
FROM `shop`.`catalog`.`products` AS p
WHERE p.dimensions.width_mm >= 80
ORDER BY p.dimensions.width_mm;
~~~

Candidate index for frequent access patterns:

~~~sql
CREATE INDEX ix_products_width
ON `shop`.`catalog`.`products`(dimensions.width_mm);
~~~

A single index does not guarantee optimal coverage for every filter/sort; verify with `EXPLAIN` and real workloads.

### 10.2. Finding Products with at Least One Matching PriceTier

~~~sql
SELECT META(p).id AS productId, p.display_name
FROM `shop`.`catalog`.`products` AS p
WHERE ANY tier IN p.price_tiers
      SATISFIES tier.min_qty >= 10 END;
~~~

You can create an **array index** on element properties rather than indexing the entire array:

~~~sql
CREATE INDEX ix_products_tier_min_qty
ON `shop`.`catalog`.`products`
(DISTINCT ARRAY tier.min_qty FOR tier IN price_tiers END);
~~~

An index like this is only a starting point; the query optimizer, data size, and additional predicates determine whether it helps. Run `EXPLAIN`, compare latencies, and verify which index is selected.

### 10.3. Filtering by Tags

~~~sql
SELECT META(p).id AS productId, p.display_name
FROM `shop`.`catalog`.`products` AS p
WHERE ANY tag IN p.tags SATISFIES tag = "organic" END;
~~~

When querying by tag frequently, consider a matching array index:

~~~sql
CREATE INDEX ix_products_tags
ON `shop`.`catalog`.`products`
(DISTINCT ARRAY tag FOR tag IN tags END);
~~~

### 10.4. Filtering by Map or Listing Keys

The `attributes` map is a JSON object, so known keys can be accessed via dot notation or bracket syntax:

~~~sql
SELECT META(p).id AS productId, p.attributes["origin"] AS origin
FROM `shop`.`catalog`.`products` AS p
WHERE p.attributes.origin = "VN";
~~~

If `origin` is an established schema key queried frequently, you can create an index on `attributes.origin`. For dynamic keys, SQL++ provides `OBJECT_NAMES(p.attributes)` to list keys; never allow users to splice arbitrary key names into queries.

**Querying is not the same as materializing entities:** the `SELECT` statements above return projections and display document IDs, not the full body needed to construct `Product`. When returning `Product` via a repository/`CouchbaseTemplate`, custom SQL++ queries must select all fields and metadata required by Spring Data's mapper (including ID and type metadata when required).

## 11. Concurrent Reads/Writes, Transactions, TTL, and Reactive APIs

| Concern | Impact on Nested Structures | Appropriate Handling |
| --- | --- | --- |
| **CAS / `@Version`** | Concurrent updates to `tags`, `priceTiers`, and `attributes` write the same root document | Keep `@Version` on root; handle `OptimisticLockingFailureException` with bounded read–check–write retries |
| **Atomicity** | One document mutation updates multiple nested fields | Invariants within the document commit atomically in one mutation |
| **Transactions** | A workflow must update `Product` and an independent `Inventory` aggregate | Consider multi-document transactions or compensating workflows per consistency requirements |
| **TTL** | Root `Product` has expiry | TTL applies to the **document**, not individual items inside a List or Map |
| **Reactive API** | Many concurrent requests read/write `Product` | Reactive enables non-blocking I/O; it does not alter JSON shape or resolve CAS automatically |
| **Indexes/SQL++** | Deep array/map filtering needs matching indexes | Design indexes for queries, check index freshness and `EXPLAIN` |

If `PriceTier` entries have mutual constraints, changes should flow through the `Product` root. If writers need to update individual tags without loading the entire `Product`, a sub-document API can reduce payload size, but you must guard concurrent writes and avoid violating invariants when other parts of `Product` are also updated.

**Do not turn one JSON document into an entire database.** Even though JSON supports deep nesting, document size, read/write volume, and CAS conflicts grow with payload size. Cap element counts and identify what should be split along independent lifecycles.

## 12. Corrupted Data, Schema Evolution, and Conversion

### 12.1. Changing List/Set/Map Types After Data Exists

Suppose legacy documents store:

~~~json
{
  "tags": "coffee"
}
~~~

While new code expects `Set<String> tags` (a JSON array). Mapping may fail or produce unexpected results; **do not assume** converters automatically turn a string into a collection. Migrate the data to:

~~~json
{
  "tags": ["coffee"]
}
~~~

Similarly, if legacy `attributes` was an array `[{"key":"origin","value":"VN"}]`, changing Java to `Map<String,String>` does not transform legacy JSON into an object. Controlled backward-compatible reading or data migration is required.

### 12.2. Numeric Fields and Precision

JSON numbers do not encode Java `int`, `long`, `BigDecimal`, or currency types directly. Choose types based on the domain; for whole-unit VND amounts, the example uses `long`. For timestamps, enums, high-precision decimals, special objects, or custom converters, verify the JSON representation and test reading–writing with your actual Spring Data version.

### 12.3. Custom Converters

Spring Data Couchbase allows registering `@WritingConverter` and `@ReadingConverter` for types lacking a suitable JSON representation. Writing converters should produce types understood by the mapper (primitives, maps, lists, or Couchbase-compatible structures), and reading converters must handle legacy data intentionally.

Do not write custom converters for basic `List<String>` or `Map<String,Integer>` if default mapping already works. Add converters only for real requirements: value wrappers, timestamp formats, enum encodings, or schema compatibility.

### 12.4. Mandatory Round-Trip Tests for Complex Structures

For every new entity, create a sample document in a test environment, then:

1. Save `Product` with `dimensions`, `priceTiers`, `tags`, and `attributes`.
2. Reload via `findById` and verify values, types, element counts, `List` ordering, and `Set` uniqueness.
3. Inspect the actual JSON body (field names, arrays/objects, metadata) via Couchbase UI or SDK.
4. Test legacy documents with missing fields, empty fields, nulls, and mismatched types; verify desired behavior.
5. Send two concurrent updates to the same `Product`; verify CAS raises a conflict and code loses no updates.
6. Run `EXPLAIN` on array/map queries, measure performance, and verify index freshness when read-after-write is required.

There is no need to mock the mapper itself; valuable tests perform **real writes and real reads** against the Couchbase version used in your environment.

## 13. Common Design Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| A child value has no standalone document | Object is embedded under the root | Extract into a document with its own `@Id` only if an independent lifecycle is needed |
| `Set<String>` changes order after loading | `Set` has no stable ordering contract | Use `List` if UI/logic depends on order |
| Two objects in `Set<ValueObject>` are still business duplicates | `equals`/`hashCode` not defined by value identity | Use immutable value objects with proper equality |
| `Map<Integer, V>` does not round-trip as expected | JSON object keys are strings | Use `Map<String,V>` or a verified converter |
| Map accumulates thousands of dynamic keys | Unbounded entry count and overly loose schema | Normalize into typed objects or separate child documents |
| Query returns empty despite matching data | Used `minQuantity` instead of JSON `min_qty` | Query using the actual `@Field` name |
| Adding entries causes updates to overwrite each other | Two writers save stale snapshots of the root document | Use `@Version`/CAS and retry the entire cycle |
| List items vanish when TTL expires | TTL actually applies to the whole root document | Move items with independent expiration to separate documents |
| Mapper fails reading legacy documents | Field changed from string to array or object | Migrate or add compatible reader and run round-trip tests |
| `Map<String,Object>` yields unwieldy data | Lack of type contracts and converters | Prefer value objects/DTOs or typed Maps, and restrict keys |

## 14. Practice Exercise: Designing a Shopping Cart

**Prompt:** a shopping cart has `cartId`, a temporary delivery address, a list of cart lines, a set of applied promo codes, and a map of options `gift_message` and `delivery_note`. Define the Java and JSON structures, and identify the root document.

**Design suggestion:**

~~~java
@Document(expiry = 3600)
public class Cart {
    @Id
    private String id;

    @Field("delivery_address")
    private Address deliveryAddress;

    @Field
    private List<CartLine> lines;

    @Field("applied_codes")
    private Set<String> appliedCodes;

    @Field
    private Map<String, String> options;

    @Version
    private Long version;
}
~~~

Here `Address` and `CartLine` are child value objects (with suitable constructors/mappings), and `Cart` is the aggregate root with document key, CAS, and TTL. `lines` uses `List` to preserve item addition order; `appliedCodes` uses `Set` to prevent applying the same code twice in the Java model; `options` uses `Map` because option names vary while all values are strings.

~~~json
{
  "delivery_address": {
    "city": "Ho Chi Minh City",
    "district": "Binh Thanh"
  },
  "lines": [
    {"sku": "coffee250", "quantity": 2},
    {"sku": "cup01", "quantity": 1}
  ],
  "applied_codes": ["WELCOME10"],
  "options": {
    "gift_message": "Happy Birthday",
    "delivery_note": "Call before delivery"
  }
}
~~~

**Analysis:** the 3,600-second TTL in the example is a policy for the **entire Cart**. If only the promo code expires after 15 minutes while the Cart must live longer, store an expiration timestamp and validate it in business logic or extract data needing independent expiry; putting `@Document(expiry=900)` on a child value class will not make part of an array expire automatically.

### Self-Check Questions

1. **Do `List` and `Set` store the same JSON form?** Usually both are JSON arrays; differences in duplicates and ordering belong to the Java model.
2. **What does `Map<String,String>` serialize to in JSON?** An object with string keys and string values.
3. **Does an embedded `Address` need `@Id`?** No, unless it is designed and stored as an independent entity.
4. **What SQL++ finds carts containing a line with `sku="coffee250"`?** `ANY x IN lines SATISFIES x.sku = "coffee250" END`; evaluate an array index if queried frequently.
5. **Does `@Version` go on `Cart` or `CartLine`?** On the `Cart` root, because one document holds the entire list and CAS operates at the document level.
6. **Is `Map<String,Object>` a good choice for every open schema?** No; it trades off type safety, migrations, indexing, and data stability.
7. **Does using a reactive repository change JSON representation?** No; it changes the asynchronous/I-O processing interface, not the nature of object/list/set/map mapping.

## 15. Application Checklist

- [ ] Choose the root and bound child data based on invariants, lifecycles, and access patterns.
- [ ] Use nested POJOs/records for value objects; verify constructors and converters.
- [ ] Use `List` when order matters or duplicates are allowed; `Set` for uniqueness without order dependence.
- [ ] Only use `Map` with string keys and clear bounds; prefer concrete value types over generic `Object`.
- [ ] Place `@Field("...")` consistently and write SQL++ using JSON field names.
- [ ] Define handling for nulls, missing fields, empty collections, and legacy data.
- [ ] Use `@Version`/CAS and evaluate write contention if multiple writers modify the same root.
- [ ] Check performance, document size, element counts, array indexes, and TTL.
- [ ] Run round-trip integration tests for `List`, `Set`, `Map`, and nested objects on real Couchbase.

## Official References

- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): Map/List, object composition, converters, `@Document`, `@Field`, and CAS.
- [Couchbase — The Couchbase Data Model](https://docs.couchbase.com/server/current/learn/data/document-data-model.html): choosing embed vs. reference and its impact on access patterns.
- [Couchbase — SQL++ Array Indexing](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/indexing-arrays.html): `ANY ... SATISFIES` and array indexing.
- [Couchbase — SQL++ Object Functions](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/objectfun.html): working with JSON object keys and values.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): ID access and SQL++ queries.
