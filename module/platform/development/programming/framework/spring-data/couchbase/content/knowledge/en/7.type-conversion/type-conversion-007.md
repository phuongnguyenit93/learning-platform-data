# Type Information, `@TypeAlias`, and Compatibility When Renaming Packages or Classes

## 1. The Problem: Java Class Names Can Become Persisted Data

In the **SPRING_DATA_COUCHBASE** module, applications use Spring Data to map Java entities into Couchbase JSON documents, save/read them via repositories or `CouchbaseTemplate`, and query them via SQL++. JSON understands strings, numbers, booleans, objects, arrays, and null, but has no concept of Java interfaces, subclasses, records, or package names. Therefore, Spring Data Couchbase sometimes needs **type information** to reconstruct the right Java object on read.

Consider this illustrative JSON body:

```json
{
  "_class": "com.acme.orders.OrderDocument",
  "status": "PAID",
  "totalMinor": 155000
}
```

The `_class` field is a **type hint** used by Spring Data's mapping mechanism. If `com.acme.orders.OrderDocument` later moves to package `com.acme.sales.persistence`, older document bodies still retain the old class name string. This is a real hazard when Couchbase data outlives individual application deployments.

`@TypeAlias` allows using a stable type identifier, such as `"order-document"`, instead of a fully qualified class name. However, adding the annotation **does not rewrite** existing documents automatically. Developers must understand how Spring Data writes/decodes type hints, the conditions under which the mapping context recognizes aliases, and the migration path.

After this lesson, you will be able to:

1. Distinguish the `_class` field, Java classes, business discriminators, and Couchbase metadata.
2. Use `@TypeAlias` to define stable type identifiers, reducing coupling to packages.
3. Know when a root entity or nested subtype needs a type hint.
4. Explain why the mapping context must know classes bearing aliases.
5. Plan package/class renames while keeping old data and new readers compatible.
6. Verify SQL++, indexes, projections, repository/template/reactive paths, and direct SDK usage.
7. Build a migration plan covering CAS, TTL, schema versions, rollback, and round-trip tests.

## 2. What Is a Type Hint in Spring Data Couchbase?

A JSON object:

```json
{
  "provider": "PAY_WALLET",
  "transactionRef": "TX-42"
}
```

does not carry enough information on its own to conclude whether it is `WalletPayment`, `PaymentResult`, or `Map<String,Object>`. If a Java property is declared as interface `PaymentDetails`, the converter needs a rule to determine the concrete subtype.

When a type mapper is configured to emit type information, an illustrative shape is:

```json
{
  "_class": "com.acme.payments.WalletPayment",
  "provider": "PAY_WALLET",
  "transactionRef": "TX-42"
}
```

On the **write** path, `MappingCouchbaseConverter` and the type mapper can write a type hint based on the runtime type. On the **read** path, the converter uses the target type, `CouchbaseMappingContext` metadata, and available type hints to pick the class to instantiate.

```mermaid
flowchart LR
    A["Java Entity / subtype"] --> B["MappingCouchbaseConverter.write"]
    B --> C["MappingContext + type mapper"]
    C --> D["JSON body, may contain _class"]
    D --> E["Couchbase Server"]
    E --> F["Read JSON"]
    F --> G["Target type + type hint"]
    G --> H["MappingCouchbaseConverter.read"]
    H --> I["Concrete Java Entity"]
```

**Not every JSON object contains `_class`.** Type hints can appear at the root, on nested objects carrying a runtime subtype, or be omitted when configuration/target type is unambiguous. The exact shape depends on the type mapper, entity metadata, property types, and framework version. Always verify the actual representation rather than treating illustrative JSON as a byte-for-byte guarantee.

### 2.1. Components Responsible for Mapping

| Component | Responsibility |
| --- | --- |
| `CouchbaseMappingContext` | Metadata on entities, properties, mapping annotations, and known classes. |
| `MappingCouchbaseConverter` | Converts Java entities into `CouchbaseDocument` and reads them back. |
| Type mapper | Determines how type information like `_class` is written/decoded. |
| `@TypeAlias` | Declares an alias mapped to a Java type already known to the mapping context. |
| `CouchbaseCustomConversions` | Converts values by type pairs; does not replace full type mapping on its own. |
| `CouchbaseDocument` | Intermediate representation of entity and document data; performs no network I/O itself. |

`@Field("name")` controls a business field's name in JSON; it is not an annotation for mapping class aliases. `@Id` controls the document key; it is not a type hint name.

## 3. Distinguishing Type Hints, Discriminators, and Server Metadata

A Couchbase document consists of a document key, a JSON body, and server metadata. Three kinds of information are easily confused:

| Data | Example | Where It Lives and What It Does |
| --- | --- | --- |
| Spring Data type hint | `"_class":"order-document"` | JSON body; used for class identification. |
| Business discriminator | `"payment_kind":"WALLET"` | JSON body; a type code understood across clients. |
| Schema version | `"schema_version":2` | JSON body; application-controlled structure version. |
| Document key | `order::1001` | Document ID in the collection; may come from `@Id`. |
| CAS | Server-issued CAS number | Metadata; used for optimistic locking/`@Version`. |
| TTL/expiry | Document expiration time | Server metadata; not a `_class` field. |
| Bucket/scope/collection | `shop/sales/orders` | Storage/read location and query scope. |

Never use CAS as a schema version. Never treat `_class` as a standard JSON type defined by Couchbase Server: it is a **Spring Data convention**. If a document is created directly via the Couchbase SDK, it may omit `_class` and still be completely valid JSON.

## 4. Default FQCN and Consequences of Renaming Packages

Initial entity:

```java
package com.acme.orders;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public record OrderDocument(
    @Id String id,
    @Field String status,
    @Field long totalMinor
) {}
```

When configured to store the fully qualified class name as the type hint, the body may be:

```json
{
  "_class": "com.acme.orders.OrderDocument",
  "status": "PAID",
  "totalMinor": 155000
}
```

Move the class to:

```java
package com.acme.sales.persistence;

// Business properties remain the same as the old class.
```

Existing documents **do not automatically change** `_class` when source code changes. The collection can contain multiple representations simultaneously:

```json
{
  "_class": "com.acme.orders.OrderDocument",
  "status": "PAID"
}
```

```json
{
  "_class": "com.acme.sales.persistence.OrderDocument",
  "status": "PAID"
}
```

New readers may need to resolve both names, or data must be migrated beforehand. If the old FQCN is no longer recognized by the mapping context/classpath, reads risk failing or materializing incorrectly when type resolution is needed.

**Not every package rename necessarily breaks every read path.** Some operations already supply a concrete target class, and the type mapper may behave differently from instantiating subtypes through an interface. However, never assume documents are safe just because business fields remained unchanged: test with old JSON against the new reader.

### 4.1. Refactors That Can Become Storage Contract Changes

- Changing the package or name of a concrete entity class.
- Moving a subtype of a sealed hierarchy.
- Renaming a published type alias.
- Changing a field from a concrete class to an interface or abstract base class.
- Removing a class/constructor that historical JSON still depends on.
- Changing type key / type mapper configuration.
- Changing a projection so it drops a type hint required during entity instantiation.

These changes must be evaluated against **long-lived data**, not just the compiler.

## 5. `@TypeAlias`: Creating a Stable Type Identity

Spring Data Commons provides `org.springframework.data.annotation.TypeAlias`.

Example placing an alias on a root entity:

```java
package com.acme.orders;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
@TypeAlias("order-document")
public record OrderDocument(
    @Id String id,
    @Field String status,
    @Field long totalMinor
) {}
```

When the type mapper uses aliases and the mapping context knows this class, illustrative JSON is:

```json
{
  "_class": "order-document",
  "status": "PAID",
  "totalMinor": 155000
}
```

Suppose the class later moves to `com.acme.sales.persistence.OrderDocument` while retaining `@TypeAlias("order-document")`: documents **already storing the alias** can be read by the new reader once metadata is registered and properties/constructors remain compatible.

### 5.1. Choosing Aliases as Durable Identifiers

| Principle | Good Example | Avoid |
| --- | --- | --- |
| Independent of Java package | `order-document` | `com.acme.orders.OrderDocument` if the goal is avoiding package refactor breakage. |
| Clear business or persistence meaning | `wallet-payment` | Undocumented `wp2x`. |
| Stable across deployments | Keep `order-document` after class rename | Changing the alias on every code rename. |
| Unique within mapping context | Distinct code per persistent subtype | Two different subtypes sharing `payment`. |
| Governed by migration policy | Document V1 alias and upgrade path | Deleting an old alias without auditing stored documents. |

**Adding `@TypeAlias` does not automatically rewrite documents already storing an old FQCN.** The annotation primarily governs new mappings under current configuration; historical data stays untouched until backfilled or read via a compatibility path.

### 5.2. Limitations of the Annotation

`@TypeAlias` does not automatically:

1. Scan the collection to replace old `_class` values.
2. Register every subtype not yet known to the mapping context.
3. Map every historical FQCN to the new class.
4. Create a business `kind` field for non-Java clients.
5. Fix constructors or property names that no longer match legacy JSON.
6. Update SQL++/indexes that hard-code old class names.
7. Alter CAS, TTL, document keys, or enable transactions for migration.

Thus, aliases are part of a compatibility solution **designed up front**, not a magic fix for existing data.

## 6. The Mapping Context Must Know Subtype Aliases

Spring Data cannot infer from the string `"wallet-payment"` which class to instantiate unless metadata has been loaded.

Suppose:

```java
import org.springframework.data.annotation.TypeAlias;

@TypeAlias("wallet-payment")
public record WalletPayment(
    String provider,
    String transactionRef
) implements PaymentDetails {}
```

One service may know `WalletPayment` through its mapped entities; another service declaring only the interface field `PaymentDetails` might not have loaded the subtype yet. In that case, alias resolution can fail.

Ways to ensure the context knows the type:

1. Include the subtype in the entity set scanned/discovered by the mapping context via domain/repositories.
2. Declare **initial entities** in supported configuration so metadata is available at startup.
3. Use mapping metadata extension points for your deployed Spring Data Couchbase version and verify inside the Spring context.
4. When you prefer not to rely on framework type discovery, use a persistence DTO with an explicit discriminator and a whitelist-based mapper.

Do not treat having `WalletPayment.java` on the classpath as proof that the alias is registered. You do not necessarily need a separate repository for every subtype; what matters is that the mapping context knows its metadata.

### 6.1. Checklist When an Alias Fails to Resolve

- Does the concrete class carry `@TypeAlias`?
- Does the `_class` string in JSON match the alias exactly?
- Does the running reader have the corresponding class and registered metadata?
- Is the target property an interface or a concrete class?
- Does the type hint appear at the **correct object level**?
- Did a custom mapper/converter strip or alter the type hint?
- Did a query projection drop `_class` or required fields?

Verify inside the **actual Spring context of the reader**, not merely in a unit test invoking constructors directly.

## 7. Root Type and Nested Subtypes: Two Metadata Levels

A polymorphic payment model:

```java
public sealed interface PaymentDetails
        permits CardPayment, WalletPayment {}

@TypeAlias("card-payment")
public record CardPayment(
    String last4, String network
) implements PaymentDetails {}

@TypeAlias("wallet-payment")
public record WalletPayment(
    String provider, String transactionRef
) implements PaymentDetails {}
```

Public top-level types in the example should be placed in separate Java files. Root entity:

```java
@Document
@TypeAlias("order-document")
public record OrderDocument(
    @Id String id,
    @Field String status,
    @Field PaymentDetails payment
) {}
```

Once the mapping context recognizes the subtypes and the type mapper emits hints on the polymorphic field, illustrative JSON is:

```json
{
  "_class": "order-document",
  "status": "PAID",
  "payment": {
    "_class": "wallet-payment",
    "provider": "PAY_WALLET",
    "transactionRef": "TX-42"
  }
}
```

The root type hint `"order-document"` identifies `OrderDocument`. The type hint inside `payment` selects subtype `WalletPayment`. **Do not assume every nested object needs or contains `_class`.** If the property declares a concrete class that already provides full type information, the shape can differ; changing a concrete property into an interface requires checking legacy data.

### 7.1. When a Nested Object Lacks a Type Hint

JSON:

```json
{
  "_class": "order-document",
  "payment": {
    "provider": "PAY_WALLET",
    "transactionRef": "TX-42"
  }
}
```

With `PaymentDetails payment`, the framework may lack enough basis to instantiate a subtype. You cannot safely guess that `provider` and `transactionRef` definitely mean `WalletPayment`: a future subtype might share similar fields.

Architecture-dependent solutions:

- Write complete type hints on polymorphic properties and ensure aliases are known to the mapping context.
- Use a persistence DTO carrying `payment.kind`/`schema_version` and convert to domain subtypes with tested logic.
- Migrate legacy data to a schema with an explicit discriminator.
- If only one concrete subtype exists and polymorphism is unnecessary, declare the concrete property directly.

### 7.2. Do Not Confuse with Jackson

Annotations like `@JsonTypeInfo` or `@JsonSubTypes` govern JSON APIs using Jackson. They do not automatically replace Spring Data Couchbase's type mapper, just as `@TypeAlias` does not automatically teach a JSON REST API about subtypes.

If a system both exposes entities over REST and persists them via repositories, test **both pipelines** rather than assuming they emit identical JSON.

## 8. `_class` Versus Business Discriminator `kind`

When multiple clients share a collection, a less Java-coupled schema might define:

```json
{
  "payment": {
    "kind": "WALLET",
    "provider": "PAY_WALLET",
    "transactionRef": "TX-42"
  }
}
```

`kind` is a business field agreed upon across systems. It does not automatically make `MappingCouchbaseConverter` instantiate the right subtype if the converter only looks at `_class`; a corresponding mapper or custom conversion is needed.

| Criterion | `_class` FQCN | `_class` alias | `payment.kind` |
| --- | --- | --- | --- |
| Coupling to Java names | High | Low if alias is stable | None if business codes stay stable |
| Who defines it? | Class/type mapper | `@TypeAlias` and mapping metadata | Application JSON schema |
| Used for subtype reconstruction | Spring Data can use automatically | Spring Data can use automatically if alias is known | Requires custom rules/mapper if type mapper does not use it |
| Readability outside Java | Low | Medium | High |
| Package rename | May require migration | Keeping alias limits risk | Unaffected if `kind` stays unchanged |
| SQL++ queries | Coupled to FQCN | More stable values | Aligned with business concepts |

You can use **both `_class` and `kind`**, provided you verify they never contradict each other. If `payment._class="card-payment"` while `payment.kind="WALLET"`, the application should detect a contract violation rather than arbitrarily picking one interpretation.

## 9. Renaming Packages/Classes: Three Distinct Scenarios

### 9.1. Scenario A — Documents Already Stored an Alias from the Start

Old version:

```java
package com.acme.orders;

@Document
@TypeAlias("order-document")
public record OrderDocument(/* properties */) {}
```

New version:

```java
package com.acme.sales.persistence;

@Document
@TypeAlias("order-document")
public record OrderDocument(/* compatible properties */) {}
```

Old documents storing `"_class":"order-document"` can be read by the new code once the mapping context recognizes the new class and schema fields remain compatible. Test against **pre-existing documents** rather than only newly created objects in tests.

### 9.2. Scenario B — Historical Documents Use the Old FQCN

Old body:

```json
{
  "_class": "com.acme.orders.OrderDocument",
  "status": "PAID"
}
```

The new class uses `@TypeAlias("order-document")`. Adding the annotation alone does not guarantee `"com.acme.orders.OrderDocument"` automatically resolves to the new class. Options include:

1. **Temporary compatible reader** handling both the old FQCN and the new alias via a tested mapping/adapter strategy.
2. **Retaining a compatibility type** if structure and framework allow, after evaluating side effects on repositories/type mappers.
3. **JSON backfill** updating the relevant old `_class` values to the alias already known by the new reader.
4. **Migrating before refactoring** while the old class is still available, then cutting over to the new code.

Never blindly rewrite FQCN strings with global JSON text replacement, as documents may contain nested type hints, unrelated data with similar text, or an old class with a different meaning.

### 9.3. Scenario C — Refactor Simultaneously Changes Entity Structure

If you add `payment.kind`, rename `payment`, convert a nested object to a scalar, or alter an interface hierarchy, the problem goes beyond type aliases. You need persistence DTOs, schema versions, and field migrations.

`@TypeAlias` solves **type identification**, not **document structural transformation**.

## 10. Auditing Type Hints with SQL++

Suppose bucket `shop`, scope `sales`, collection `orders`.

### 10.1. Summarizing Currently Stored Types

```sql
SELECT o._class AS storedType,
       COUNT(1) AS documentCount
FROM `shop`.`sales`.`orders` AS o
GROUP BY o._class
ORDER BY documentCount DESC;
```

Possible results include:

- `com.acme.orders.OrderDocument` — old FQCN.
- `com.acme.sales.persistence.OrderDocument` — new FQCN.
- `order-document` — stable alias.
- `MISSING`/`NULL` — documents with no type hint or null, typically from another producer or configuration.

Never automatically treat documents lacking `_class` as corrupted JSON: direct Couchbase SDK writes are not required to emit Spring Data type hints.

### 10.2. Finding Documents Using the Old FQCN

```sql
SELECT META(o).id AS docId,
       o._class AS storedType,
       o.status
FROM `shop`.`sales`.`orders` AS o
WHERE o._class = "com.acme.orders.OrderDocument";
```

For nested payment:

```sql
SELECT META(o).id AS docId,
       o.payment._class AS paymentType
FROM `shop`.`sales`.`orders` AS o
WHERE o.payment._class = "com.acme.payments.WalletPayment";
```

Field names in SQL++ must match **actual JSON**, not Java property names prior to `@Field` renaming.

### 10.3. Example Migration of a Root Type Hint

Once the new reader is verified to resolve `"order-document"`, an illustrative statement is:

```sql
UPDATE `shop`.`sales`.`orders` AS o
SET o._class = "order-document"
WHERE o._class = "com.acme.orders.OrderDocument"
RETURNING META(o).id AS docId, o._class AS newType;
```

**Do not run a bulk statement verbatim in production without an operational plan.** Batch the work, track failed documents, implement retry/idempotency, guard against concurrent updates, and confirm TTL behavior for your API/version. This statement updates only the **root** `_class`; nested `payment._class` requires separate auditing and migration.

If filtering type hints frequently and the workload warrants it, an index to consider is:

```sql
CREATE INDEX ix_orders_type_hint
ON `shop`.`sales`.`orders`(_class);
```

Design indexes based on selectivity, predicates, and `EXPLAIN`, not assuming converters create them. For long-term reporting, prefer business fields like `kind`/`status` over coupling every dashboard to framework `_class` internals.

## 11. Query Projections and Missing Metadata

Custom queries may return only part of a body:

```sql
SELECT o.status, o.payment.provider
FROM `shop`.`sales`.`orders` AS o
WHERE o.status = "PAID";
```

This projection does not necessarily include `_class` at the root or nested `payment`, and may omit the ID or required properties. Trying to instantiate a full `OrderDocument` entity or interface subtype from that result can fail due to missing data.

A dedicated reporting DTO is usually a better choice. When a full polymorphic entity must be reconstructed, queries/mappers must carry all necessary fields and metadata. Do not equate `SELECT o.status` with reading a full document via a repository.

## 12. Multiple Readers and Non-Spring-Data SDKs

In multi-service systems, producers may serialize differently:

| Write Path | Uses Java Spring Data `@TypeAlias` Automatically? | What Must Be Checked |
| --- | --- | --- |
| `CouchbaseRepository` | Can use configured Spring Data type mapper | Alias, type metadata, entity round-trip. |
| `CouchbaseTemplate` with entities | Same Spring Data pipeline | Resulting JSON shape and operation options. |
| Reactive repository/template | Corresponding Spring Data mapping rules | Mapping configuration, queries, actual JSON. |
| Java SDK `JsonObject` | Unaware of Spring Data annotations | JSON contract, discriminator, and extra metadata needed. |
| Node.js/Go SDK or imports | Does not understand Java classes/aliases by default | `kind` field contract, versioning, and validation. |
| SQL++ UPDATE | Operates directly on JSON body | Impact on type hints, CAS/TTL, and readers after update. |

If a non-Java service needs to read subtypes, do not force it to parse package names from `_class`. A JSON schema with `kind` and `schema_version` is usually clearer. If both type hints and discriminators are used, maintain a consistent policy across producers.

## 13. Schema Version Differs from Type Alias and CAS

Example:

```json
{
  "_class": "wallet-payment",
  "kind": "WALLET",
  "schema_version": 2,
  "provider": "PAY_WALLET",
  "transactionRef": "TX-42"
}
```

- `_class` is the type hint for class mapping.
- `kind` is the system-defined business label.
- `schema_version` is the payload structure version.
- CAS is server metadata for detecting concurrent writes; it is none of the fields above.

Renaming an alias from `wallet-payment` to `wallet` is also a storage contract change. If only field structure changes while the subtype's meaning stays the same, you can **keep the alias** and bump `schema_version` instead of renaming the alias on every code release.

When a reader encounters an unknown schema version, enforce a clear policy: fail fast, compatible read, or version-based migration. Never guess payload meaning from a few overlapping fields when business misinterpretation is risky.

## 14. Caution with Type Hints from Untrusted Data

Data in a collection may arrive from direct SDK calls, batch imports, other services, or less controlled sources. Never take a `_class` string from JSON and blindly invoke `Class.forName()` to instantiate arbitrary classes.

Safe practices:

1. Only allow subtypes explicitly supported/mapped by the application.
2. Treat aliases as an allowlist of valid values; never let clients pick internal classes arbitrarily.
3. Validate business fields after materialization.
4. Log mapping errors with document ID and alias while avoiding exposing sensitive data.
5. Avoid leaking internal Java FQCNs in public APIs unnecessarily.
6. Plan handling for unknown types instead of coercing them into an arbitrary valid subtype.

`@TypeAlias` decouples stored identifiers from packages, but **does not replace validation rules and trust boundaries**.

## 15. Safe Package-Rename Roadmap

### Step 1 — Audit

Count existing root/nested type hints, identify all readers/writers (repositories, templates, reactive, SDK, import/ETL), queries/indexes, and rollback feasibility.

### Step 2 — Finalize the Alias Contract

Pick stable, unique, documented aliases with clear ownership. Distinguish aliases from business `kind` and `schema_version`.

### Step 3 — Prepare Compatible Readers

Ensure new readers can read both the old FQCN and the target alias **via a tested mechanism**. Do not merely add an annotation and assume legacy data automatically works.

### Step 4 — Enable New Writers

Once compatible readers are deployed, new writers can begin emitting aliases. Verify actual JSON and nested type hints via raw SDK or SQL++.

### Step 5 — Controlled Backfill

Convert exact old FQCNs in batches with appropriate conditional updates, monitoring CAS conflicts, retry/idempotency, TTL/expiry, and incompatible-schema errors.

### Step 6 — Verify All Read Paths and Queries

Re-read V1/V2 documents, run integration tests, SQL++ queries, projections, dashboards, non-Java clients, and reactive paths. Track remaining old FQCN counts.

### Step 7 — Planned Deprecation of Legacy Support

Remove old FQCN reading paths only after historical data is migrated or governed by an explicit retention policy, and rollback will not break reading.

| Readiness Criterion | What to Verify |
| --- | --- |
| Mapping context | Root and subtype aliases are all registered. |
| Historical data | No remaining old FQCN without a valid read path. |
| Nested polymorphism | No type hints missed on nested fields. |
| Non-Spring JSON | Other producers understand the contract. |
| SQL++/indexes | Queries filter accurately throughout the V1/V2 transition. |
| CAS/TTL | Migration does not overwrite updates or break expiry. |
| Rollback | Older readers have a strategy to handle new aliases. |
| Monitoring | Metrics and logs exist for unknown aliases/mapping errors. |

## 16. Testing Against Realistic Data

### 16.1. In-Memory Round-Trip Example

Suppose `OrderDocument` has `@TypeAlias("order-document")` and `converter` is a bean configured in the Spring context:

```java
OrderDocument original = new OrderDocument(
    "order::1001",
    "PAID",
    155000L
);

CouchbaseDocument intermediate = new CouchbaseDocument();
converter.write(original, intermediate);

System.out.println(intermediate.export());
// Inspect actual _class if the type mapper writes a type hint.

OrderDocument restored =
    converter.read(OrderDocument.class, intermediate);

assert original.status().equals(restored.status());
assert original.totalMinor() == restored.totalMinor();
```

This is an illustrative test snippet, **not a standalone Java class**, and performs no network I/O. Follow it with integration tests via repository or template and inspect raw JSON in a test collection.

### 16.2. Required Test Matrix

| Scenario | Expected Verification |
| --- | --- |
| JSON storing old FQCN | Compatible reader reads it or fails intentionally before migration. |
| JSON storing new alias | New reader resolves alias to the right class. |
| Package renamed, alias kept | Documents already using the alias remain readable. |
| Root vs. nested `_class` | Type hint suffices to materialize interface subtypes. |
| Mapping context missing subtype | Failure caught during startup/round-trip tests. |
| Duplicate aliases | Prevented to avoid mapping wrong subtypes. |
| Projection missing type hint | Avoids trying to build a full polymorphic entity without enough data. |
| Document without `_class` | Policy for external SDK clients is tested. |
| Unknown alias | Fail-fast or fallback behavior is explicitly designed. |
| CAS/TTL after migration | Consistency and data lifecycle preserved. |
| Mixed FQCN/alias | SQL++ queries/indexes and readers work during rollout. |
| Rollback | Old version can handle new data or rollback plan is verified. |

### 16.3. Practice Exercise A — From FQCN to Alias

Create an `OrderDocument` entity and save a document before adding an alias. Inspect the actual `_class`. Then add `@TypeAlias("order-document")` and save a new document. Compare old/new JSON and explain why the old document did not change automatically.

### 16.4. Practice Exercise B — Renaming a Package

Move the class to a new package in a test branch. Read back both the old and new documents. Record which read paths succeed or fail. Propose a compatible reader or migration for historical FQCNs; confirm the new class's mapping context recognizes the alias.

### 16.5. Practice Exercise C — Subtypes and Discriminators

Create `PaymentDetails` with `CardPayment` and `WalletPayment`, assigning distinct aliases. Save via repository, read raw JSON, and inspect nested type hints. Remove the hint from a test JSON copy and observe the outcome. Add `payment.kind` as a business schema for non-Java clients.

### 16.6. Practice Exercise D — SQL++ and Backfill

Count FQCNs/aliases using SQL++, write an illustrative UPDATE to migrate one type hint, and design a batching strategy. Recheck queries, indexes, and metadata after migration. Explain when CAS/retries are needed to prevent concurrent writer overwrites.

### Self-Check Questions

1. Does JSON directly store Java classes or interfaces?
2. Why is `_class` different from document key and CAS?
3. When might Spring Data need a type hint on a nested object?
4. Why can renaming a package make old documents difficult to read?
5. Which part of the refactoring problem does `@TypeAlias` solve?
6. Why does adding a new annotation not automatically update historical `_class` values?
7. Why must the mapping context know about aliases?
8. How do interface properties and concrete properties differ in their need for type hints?
9. Does `@TypeAlias` replace Jackson's `@JsonTypeInfo`?
10. Why use `payment.kind` when multiple clients do not use Spring Data?
11. What problems can a SQL++ projection omitting `_class` cause?
12. Does renaming an alias require migration and rollback testing?
13. How does `schema_version` differ from `@Version`/CAS?
14. Does a SQL++ UPDATE on `_class` automatically update document keys, metadata, or index schemas?
15. Why should you never take an arbitrary `_class` value from input to dynamically load Java classes?

## References

- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): entity mapping, `_class`, `@TypeAlias`, and metadata types.
- [Spring Data Commons — Object Mapping](https://docs.spring.io/spring-data/commons/reference/object-mapping.html): persistent entity metadata and object reconstruction.
- [Spring Data Commons — TypeAlias API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/TypeAlias.html): alias declaration annotation.
- [Spring Data Couchbase — MappingCouchbaseConverter API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/convert/MappingCouchbaseConverter.html): conversion and type metadata.
- [Couchbase Server — SQL++ Language Reference](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/index.html): `META()`, `SELECT`, `UPDATE`, `CREATE INDEX`.
- [Couchbase Java SDK — JSON Modelling](https://docs.couchbase.com/java-sdk/current/howtos/json.html): JSON bodies when operating outside Spring Data.

> **Conclusion:** Java class names can become part of durable stored data via `_class`. `@TypeAlias` keeps **storage identity** stable during refactors, but only when aliases are governed consistently and the mapping context knows the target classes. Legacy FQCN data, nested subtypes, and non-Java services still require compatibility strategies, migrations, and testing against real JSON.
