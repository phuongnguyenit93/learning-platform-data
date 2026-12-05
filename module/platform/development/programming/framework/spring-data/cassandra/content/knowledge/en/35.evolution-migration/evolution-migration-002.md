# Evolving UDTs, Collections, and Data Converters

Applications using **Spring Data Cassandra** often begin with a straightforward data model: an order has a shipping address modeled as a UDT (*user-defined type*), a `set<text>` of labels, and a `map<text,text>` of properties. Over time, the address needs a country code, the property map requires stricter types, and the Java codebase must update its DTOs and converters. Changing everything at once can leave older application versions unable to understand the new schema, cause written records to miss fields, and cause migration jobs to miss rows currently being updated.

This lesson belongs to the **Evolution and Migration** chapter of the **SPRING_DATA_CASSANDRA** module, where Apache Cassandra is accessed via entity mapping, repositories, `CassandraTemplate`, and CQL. The focus is a testable and recoverable approach to **evolving UDTs, collections, and data converters**, while preserving partition keys, consistency, paging, and the performance limits of distributed Cassandra.

**Principle:** Changing the schema, changing how data is encoded, changing read/write paths, and migrating historical data are related tasks, not equivalent ones. A successful `ALTER TABLE` only proves the schema accepted the command; it does not prove the entire application and dataset are ready.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish evolving a UDT in place from introducing a new UDT version and migrating data.
2. Identify the constraints of `frozen`, nested UDTs, and `list`, `set`, and `map` collections.
3. Design lossless data transformations when changing field types or structure.
4. Map UDTs with `@UserDefinedType`, entities with `@Table`, and separate transformation logic from mappers when needed.
5. Use Spring Data Cassandra custom conversions with appropriate scope and test bidirectional Java–CQL behavior.
6. Execute a controlled **expand -> migrate -> cutover -> contract** workflow with compatibility and rollback.
7. Organize backfills by partition/token range with checkpoints, retries, idempotency, and reconciliation.
8. Measure the right operational metrics, verify old/new data, and avoid adverse impacts on consistency, paging, tombstones, and compaction.

## 2. Sample Scenario: Migrating Shipping Information to a New Model

Suppose an ordering application initially stores addresses and free-form attributes:

~~~sql
-- Single-replica keyspace solely for examples and integration tests.
CREATE KEYSPACE IF NOT EXISTS migration_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TYPE IF NOT EXISTS migration_lab.shipping_address_v1 (
    street text,
    city text,
    postal_code text
);

CREATE TABLE IF NOT EXISTS migration_lab.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    address_v1 frozen<migration_lab.shipping_address_v1>,
    labels set<text>,
    properties map<text, text>,
    updated_at timestamp,
    version bigint
);
~~~

Common read path:

~~~sql
SELECT order_id, customer_id, address_v1, labels, properties, version
FROM migration_lab.orders_by_id
WHERE order_id = ?;
~~~

A record might contain:

~~~yaml
order_id: "..."
address_v1:
  street: "21 Nguyen Hue"
  city: "Ho Chi Minh City"
  postal_code: "700000"
labels: ["vip", "fragile"]
properties:
  source: "mobile"
  priority: "2"
  gift: "true"
version: 7
~~~

New requirements:

- Addresses must have a business-mandatory `country_code` and an optional `geo` location.
- The `priority` attribute must be an integer, and `gift` a boolean; do not continue relying on ad-hoc string parsing.
- Labels need legacy values normalized and may change representation per business rules.
- Old and new Spring services may run concurrently during a rolling deployment.
- Historical data must remain readable, including addresses without `country_code`.

There are two main approaches to consider:

| Approach | When Suitable | Limitations |
|---|---|---|
| **Evolve the same UDT** (add compatible fields when CQL/version allows) | Minor changes where applications can tolerate the new field | Does not backfill historical data; requires codec/mapping compatibility checks |
| **UDT v2 + v2 column** | Renaming/repurposing/changing field types, or needing independent canary and rollback | Consumes extra storage, mutations, backfill effort, and sync logic |
| **Migrate collection to a new type** | Enforcing new type, ordering, or uniqueness rules | Structural change typically needs a new column/table and conversion logic |

The remainder of this lesson uses the **versioned UDT** approach as the primary example because it demonstrates the full migration lifecycle. Do not default to creating a new UDT for every case; minor verified-compatible changes can be simpler.

## 3. Understanding UDTs and Evolution Boundaries

### 3.1. A UDT Is a Named Schema

A UDT describes a set of named fields with CQL types:

~~~sql
CREATE TYPE migration_lab.geo_point (
    lat double,
    lon double
);

CREATE TYPE migration_lab.shipping_address_v2 (
    street text,
    city text,
    postal_code text,
    country_code text,
    geo frozen<migration_lab.geo_point>
);
~~~

Naming them `shipping_address_v1` and `shipping_address_v2` allows both schemas to coexist; columns referencing them do not share a type simply because field names overlap. To the Java Driver, UDT data carries distinct field and type metadata. To Spring Data, Java mappings must match the CQL types and representation of the version in use.

A UDT nested inside another UDT, a collection, or a column is also governed by Cassandra's **frozen/non-frozen** rules.

### 3.2. Frozen Means Writing and Reading as a Single Value

In the sample table:

~~~sql
address_v1 frozen<migration_lab.shipping_address_v1>
~~~

Cassandra treats a frozen UDT as a cell-level value. To change `city` while keeping `street` and `postal_code`, the application must construct the **complete UDT value to store** and replace the entire column. Do not assume you can arbitrarily update a subfield via:

~~~sql
-- Do not use this partial update syntax with a frozen UDT:
-- UPDATE migration_lab.orders_by_id
-- SET address_v1.city = 'Ha Noi'
-- WHERE order_id = ?;
~~~

For non-frozen UDTs in positions supported by Cassandra, individual field update capabilities can differ. When designing a migration, inspect the **actual field type and placement**, rather than seeing a UDT name and guessing update semantics.

When an address contains a nested UDT `geo`, the inner value must also satisfy nesting and `frozen` type constraints. Being able to mutate a deep subfield is not equivalent to mutating the entire outer value.

### 3.3. ALTER TYPE Does Not Replace Data Migration

Some Cassandra versions support adding a new field to a UDT:

~~~sql
-- Example compatible change to be verified on the target version:
ALTER TYPE migration_lab.shipping_address_v1
ADD building text;
~~~

Even when DDL succeeds:

- Previously stored UDT values **do not automatically contain a business `building` value**; the new field may read as null depending on type/codec and version.
- Old clients must be tested against the new metadata/type. Do not assume older drivers or custom codecs always handle schema-modified UDTs.
- Cases where a UDT is used in a primary key or other restricted structures may disallow certain modifications.
- DDL does not rewrite `address_v1` across millions of existing orders.
- Changing an existing field's type, removing a field, or changing semantics usually requires a **new type and controlled migration**, rather than forcing `ALTER TYPE`.

Support for `ALTER TYPE`, field renaming, and constraints when a type is in use depends on the Apache Cassandra version and reference context. Test actual DDL/metadata behavior before committing to a plan. If a change is not directly supported, using a new UDT version/new column is clearer.

### 3.4. Why Not Reuse the Old UDT Name for New Semantics?

Suppose `postal_code` in v1 occasionally held empty strings, whereas v2 mandates a valid postal code; or `country_code` in v2 must belong to a defined country code set. If you change the Java definition and expect every legacy value to pass validation, the mapper may throw errors or emit silently altered data.

Distinguish four dimensions:

- **Schema compatibility:** CQL types and Java codecs can read the data.
- **Data compatibility:** old values are interpreted into the new meaning per business rules.
- **API compatibility:** old and new API clients continue receiving valid responses.
- **Operational compatibility:** concurrently running service versions do not overwrite each other.

A test proving "the new application starts up" checks only a tiny fraction of these four layers.

## 4. Expanding the Schema Compatibly

Add v2 columns so the new application can transition records incrementally:

~~~sql
CREATE TYPE migration_lab.order_attributes_v2 (
    source text,
    priority int,
    gift boolean
);

ALTER TABLE migration_lab.orders_by_id
ADD address_v2 frozen<migration_lab.shipping_address_v2>;

ALTER TABLE migration_lab.orders_by_id
ADD attributes_v2 frozen<migration_lab.order_attributes_v2>;
~~~

The table now contains:

| Old Column | New Column | Meaning |
|---|---|---|
| `address_v1 frozen<shipping_address_v1>` | `address_v2 frozen<shipping_address_v2>` | Extended address + country + geo |
| `properties map<text,text>` | `attributes_v2 frozen<order_attributes_v2>` | Explicitly typed attributes |
| `labels set<text>` | Keep as-is or add `labels_v2` | Depends on whether semantics change |

**Do not drop old columns during the expand phase.** Preserve read paths for un-upgraded application versions and the ability to compare old vs. new data. During deployment, ensure nodes and drivers recognize the schema before enabling code requiring the new columns/types; prepared statements and driver metadata may need refreshing.

### 4.1. When Should You Add a Versioned Collection Column?

If you are only normalizing labels from `"VIP"` to `"vip"`, you can keep `set<text>` and migrate values per policy, while checking all current writers. If changing from `set<text>` to `list<text>` because priority order has business meaning, that is a **semantic** change, so create a new column:

~~~sql
ALTER TABLE migration_lab.orders_by_id
ADD labels_v2 list<text>;
~~~

Do not assume you can alter `set<text>` to `list<text>` in place via `ALTER TABLE ... ALTER` across all Cassandra versions. The safe, rollback-friendly path is adding a new column and backfilling.

If a field becomes a new query key, changing the collection type does not make queries efficient. Cassandra still organizes data by the table's partition key; a dedicated projection table is usually needed for the new query rather than relying on scans or `ALLOW FILTERING`.

## 5. Collection Evolution: Right Type and Right Semantics

### 5.1. Set — Uniqueness Without Insertion Order

`set<text>` stores unique elements. Adding `"vip"` repeatedly will not create duplicate entries. However, a `set` cannot express "which label arrived first" in insertion order.

~~~sql
UPDATE migration_lab.orders_by_id
SET labels = labels + {'priority'}
WHERE order_id = ?;
~~~

An add-element operation on a set does not automatically normalize existing label values. When normalizing casing, define rules for pairs like `VIP` and `vip`, then rewrite the expected label set in a controlled manner. Watch out for tombstones when removing or replacing old elements.

**Required tests:** no duplicates; results do not rely on iteration order; casing/duplicate normalization resolves deterministically; retries produce no out-of-contract side effects.

### 5.2. List — Preserves Order, Harder for Index-Based Concurrency

`list<text>` fits when element position carries meaning. When converting from a set to a list, **historical ordering cannot be inferred** from the old set.

Example:

~~~text
labels_v1 = {"priority", "vip"}
labels_v2 = ["vip", "priority"]
~~~

The v2 order must be defined by business rules (such as configured priority order), not by Java `Set` iteration order.

With lists, index-based operations or concurrent appends/removals by competing clients can lead to unpredictable results or read-before-write behavior. If list state needs version control, apply appropriate coordination and optimistic concurrency. Do not assume list updates are idempotent append operations under every retry scenario.

**Required tests:** ordering, whether duplicates are allowed, position after updates, retries, concurrent writes, list size limits.

### 5.3. Map — Key/Value Types and Single-Entry Updates

`map<text,text>` allows flexible representation but is prone to application-layer type bugs: `"2"` used as a number, `"true"` used as a boolean, and `null` overloaded with multiple meanings.

With a non-frozen map, a single entry can be updated:

~~~sql
UPDATE migration_lab.orders_by_id
SET properties['source'] = 'web'
WHERE order_id = ?;
~~~

When migrating to `order_attributes_v2`, you must **parse and validate**:

| Source Value | Target | Policy to Define |
|---|---|---|
| `properties['source'] = 'mobile'` | `source text` | Keep as-is if valid |
| `properties['priority'] = '2'` | `priority int` | Parse integer, check range |
| `properties['gift'] = 'true'` | `gift boolean` | Accept only defined string set |
| `properties['priority'] = 'high'` | `priority int` | Flag data error or apply explicit policy |
| Missing `gift` key | `gift boolean` | Null or intentional default |
| Key outside UDT v2 | No matching field | Decide to keep in legacy map, store elsewhere, or drop per policy |

Do not silently coerce every unparseable string to `0` or `false`. Doing so makes the migration look "successful" while corrupting business meaning.

### 5.4. Frozen Collections and Collections Containing UDTs

Example:

~~~sql
-- In another schema:
items list<frozen<migration_lab.shipping_address_v2>>
~~~

UDT elements inside a list must be `frozen` per Cassandra nesting rules. The fact that the UDT is frozen does not strip ordering from the list; however, updating a field inside an element typically requires rebuilding the element or collection value according to supported operations.

Distinguish:

- `frozen<map<text,text>>`: the entire map is treated as a single value; no per-entry update semantics like a non-frozen map.
- Regular `map<text,text>`: supports entry updates, though deletes/TTLs and concurrency still require care.
- `list<frozen<UDT>>`: ordered list where each UDT element is a frozen value.
- `frozen<list<text>>`: the entire list is a frozen value; individual element updates differ from non-frozen lists.

Verify DDL and codec behavior with the exact Cassandra/driver version, especially for deeply nested structures or custom types.

### 5.5. Null, Empty, and TTL

Do not build a migration assuming every combination of **null / empty set / empty list / empty map** is stored and read back identically across all versions, frozen modifiers, and update operations. Test actual write/read paths. If business logic must distinguish "never entered" from "explicitly entered empty collection," add a dedicated status field or explicit data rule.

TTLs applied to data can cause old and new fields to expire at different times. A backfill writing data with a default TTL can **extend data lifetime** beyond policy or cause v2 records to expire prematurely. Clarify remaining TTL policy, write timestamps, retention rules, and tombstone impact before moving data.

## 6. Mapping UDTs with Spring Data Cassandra

### 6.1. Two Java Types for Two CQL Versions

Create two distinct mapping classes so one converter does not accidentally mix both schemas:

~~~java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.UserDefinedType;

@UserDefinedType("shipping_address_v1")
public class ShippingAddressV1 {
    @Column("street")
    private String street;

    @Column("city")
    private String city;

    @Column("postal_code")
    private String postalCode;

    // Constructor and getters/setters compatible with Spring Data.
}

@UserDefinedType("shipping_address_v2")
public class ShippingAddressV2 {
    @Column("street")
    private String street;

    @Column("city")
    private String city;

    @Column("postal_code")
    private String postalCode;

    @Column("country_code")
    private String countryCode;

    @Column("geo")
    private GeoPoint geo;

    // Constructor and getters/setters compatible with Spring Data.
}

@UserDefinedType("geo_point")
public class GeoPoint {
    @Column("lat")
    private Double lat;

    @Column("lon")
    private Double lon;

    // Constructor and getters/setters.
}
~~~

Constructors and accessors are omitted here; they illustrate mapping metadata rather than standalone compilable files. For `record`, immutable types, or constructor binding, verify support with your Spring Data Cassandra version.

### 6.2. Mapping Both Old and New Columns in the Same Entity

~~~java
import java.time.Instant;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderRecord {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    @Column("address_v1")
    private ShippingAddressV1 addressV1;

    @Column("address_v2")
    private ShippingAddressV2 addressV2;

    @Column("labels")
    private Set<String> labels;

    @Column("properties")
    private Map<String, String> properties;

    @Column("attributes_v2")
    private OrderAttributesV2 attributesV2;

    @Column("updated_at")
    private Instant updatedAt;

    @Column("version")
    private Long version;

    // Constructor, getters/setters, and mapping for labels_v2 if used.
}
~~~

The `attributes_v2` column requires a Java class `OrderAttributesV2` annotated with `@UserDefinedType("order_attributes_v2")` and declaring matching `source`, `priority`, and `gift` fields.

**Keyspace note:** `@UserDefinedType` and `@Table` in the example use unprefixed names, assuming `CqlSession`/Spring Data is configured with `migration_lab` as the default keyspace. If the session lacks a default keyspace, configure keyspace/mapping/query paths consistently; do not conclude the mapper is broken simply because tests point to a different keyspace.

### 6.3. Separating Public DTOs from Transitional Entities

An entity storing both `addressV1` and `addressV2` is a migration implementation detail. APIs should usually return a single unified `ShippingAddressDto` so clients do not depend on column transition state:

~~~java
public record ShippingAddressDto(
    String street,
    String city,
    String postalCode,
    String countryCode,
    Double latitude,
    Double longitude
) {}
~~~

Readers can prefer a valid v2 column and fall back to v1 with rules supplementing `countryCode` from a trusted source. Do not blindly assign `country_code = "VN"` to every historical address if data may include other countries. Fallbacks must follow an explicit policy: country inferred from address, customer profile data, confirmed domain rules, or flagged as needing completion.

During migration, the DTO acts as an anti-corruption layer against schema changes: API clients can upgrade independently of how many records remain on the old column.

## 7. Data Converters: Mapping vs. Business Transformation

Distinguish three layers:

1. **CQL <-> Java:** Spring Data Cassandra/Java Driver converts UDTs, collections, and scalars to Java properties based on metadata.
2. **Legacy data -> new domain:** services interpret legacy strings into numbers, booleans, country codes, and valid domain values per business rules.
3. **Domain -> API DTO:** services preserve the client contract even while v1 and v2 columns coexist.

For UDTs whose Java fields match CQL directly, use `@UserDefinedType` and default mapping first. Custom converters are only needed when data has a specialized encoding or the domain wants a distinct value type. Simply registering a custom converter does not migrate historical data into a new column.

### 7.1. Bidirectional Converter Example for a Value Object

Add a scalar column:

~~~sql
ALTER TABLE migration_lab.orders_by_id
ADD tracking_code text;
~~~

The domain needs to distinguish a tracking code from an arbitrary string:

~~~java
public record TrackingCode(String value) {
    public TrackingCode {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "tracking code must not be blank");
        }
    }
}
~~~

Converters can be declared as:

~~~java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

@ReadingConverter
public final class TrackingCodeReadConverter
        implements Converter<String, TrackingCode> {
    @Override
    public TrackingCode convert(String source) {
        return new TrackingCode(source);
    }
}

@WritingConverter
public final class TrackingCodeWriteConverter
        implements Converter<TrackingCode, String> {
    @Override
    public String convert(TrackingCode source) {
        return source.value();
    }
}
~~~

Example registration in an application using the corresponding `CassandraCustomConversions` API:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.convert.CassandraCustomConversions;

@Configuration
class CassandraConversionConfiguration {
    @Bean
    CassandraCustomConversions cassandraCustomConversions() {
        return new CassandraCustomConversions(List.of(
            new TrackingCodeReadConverter(),
            new TrackingCodeWriteConverter()
        ));
    }
}
~~~

This illustrates the mechanism, not a recommendation to overwrite an existing converter configuration. When a project already registers custom conversions, preserve existing converters and verify the registration pattern for your Spring Data version so other property mappings do not break.

**Converter scope matters greatly.** A `String -> TrackingCode` converter targets a specific domain type. By contrast, a globally registered `Map<String,String> -> OrderAttributesV2` converter could affect every map field with that signature across the system. For converting legacy maps into typed UDTs, it is usually easier to control via a **dedicated per-column/per-table transformation service**, then persisting with standard UDT mapping.

### 7.2. A Function Converting an Old Map into a Typed Model

Pure Java parser example, without reading or writing Cassandra:

~~~java
import java.util.Locale;
import java.util.Map;

public record AttributesDraft(
    String source,
    Integer priority,
    Boolean gift
) {}

public final class LegacyAttributeParser {
    private LegacyAttributeParser() {}

    public static AttributesDraft parse(Map<String, String> old) {
        if (old == null) {
            return new AttributesDraft(null, null, null);
        }

        String source = old.get("source");
        if (source != null) {
            source = source.strip().toLowerCase(Locale.ROOT);
            if (!source.equals("mobile")
                    && !source.equals("web")
                    && !source.equals("partner")) {
                throw new IllegalArgumentException(
                    "Unknown source: " + source);
            }
        }

        Integer priority = null;
        String rawPriority = old.get("priority");
        if (rawPriority != null) {
            priority = Integer.valueOf(rawPriority);
            if (priority < 0 || priority > 10) {
                throw new IllegalArgumentException(
                    "priority out of range");
            }
        }

        Boolean gift = null;
        String rawGift = old.get("gift");
        if (rawGift != null) {
            switch (rawGift.strip().toLowerCase(Locale.ROOT)) {
                case "true" -> gift = true;
                case "false" -> gift = false;
                default -> throw new IllegalArgumentException(
                    "Invalid gift flag");
            }
        }
        return new AttributesDraft(source, priority, gift);
    }
}
~~~

Mapping `AttributesDraft` to `OrderAttributesV2` belongs to a separate mapper/domain step. This parser demonstrates an **illustrative policy**, not universal rules for `source` values or a `0..10` priority range across all projects. Values like `"high"`, `"Y"`, or out-of-range numbers must be classified and handled intentionally; never silently turn them into `0`/`false` just to give the job a fake success rate.

### 7.3. Transformation Rules Also Need Versioning

During a rolling deployment, an older service may keep writing `properties['gift'] = 'Y'` while the new version only accepts `true/false`. Long-running backfills might also see rules updated across deployments. There must be consistent normalization rules, testing against real production-like data, and a way to identify rows processed under an earlier rule version.

If rules change mid-flight, you need a plan to re-run affected ranges or perform a fresh reconciliation pass. Deploying a new custom converter does not automatically rewrite the stored contents of existing rows.

## 8. The Expand -> Migrate -> Cutover -> Contract Workflow

~~~mermaid
flowchart TD
    A["EXPAND: add v2 UDT/columns"] --> B["Deploy reader with fallback"]
    B --> C["Compatible writers and change capture"]
    C --> D["MIGRATE: checkpointed backfill"]
    D --> E["Reconcile and repair data"]
    E -->|Not met| F["Retry/triage"]
    F --> E
    E -->|Met| G["CUTOVER: canary v2 reads"]
    G --> H["Monitor correctness, lag, latency"]
    H -->|Stable| I["CONTRACT: remove legacy dependencies"]
~~~

### 8.1. Expand: Safely Deploying the Schema

- Create v2 types, v2 columns, and required metadata; do not delete v1.
- Ensure nodes and drivers recognize the schema before enabling code that depends on the new types.
- Deploy readers capable of reading v2 and falling back to v1 when v2 is invalid/missing.
- Test that older services continue reading and writing normally on the expanded schema.
- Define policies for fallback, null/empty values, country codes, and unparseable data.

When the new reader is deployed first and knows how to read legacy data, the upgrade does not depend on every row being backfilled immediately.

### 8.2. Write Path During Transition

For columns on the same row keyed by `order_id`, legacy and v2 columns can be written in **a single UPDATE**:

~~~sql
UPDATE migration_lab.orders_by_id
SET address_v1 = ?,
    address_v2 = ?,
    properties = ?,
    attributes_v2 = ?,
    version = ?
WHERE order_id = ?
IF version = ?;
~~~

This is an example of **LWT** when `IF` is used. The write enforces row-level concurrency control per Cassandra semantics, though LWT adds round-trip cost and should not be enabled everywhere without load evaluation. Bind parameters with the proper UDT/map types rather than concatenating CQL strings. Even without CAS, an explicit race-prevention strategy is still necessary.

Version checks are only trustworthy when **all relevant writers** update `version` per contract. An older service modifying `address_v1` without incrementing `version` can leave v2 stale even if the backfill uses LWT.

For projection tables in **different partitions or tables**, a single UPDATE on `orders_by_id` does not synchronize them. Durable change persistence or an event/CDC mechanism, retries, idempotency, and reconciliation are required. Never assume two repository calls form a multi-table ACID transaction.

### 8.3. Migrate: Historical Backfill

Backfills should operate over checkpointable ranges:

1. Read partitions or token ranges using paging, rate limits, and in-flight caps.
2. Fetch legacy fields, keys, versions, and needed retention metadata.
3. Transform via versioned parser/domain mapping.
4. Validate results and write v2 using idempotent, replay-safe operations.
5. Persist checkpoints after the corresponding work is durably processed.
6. Route unconvertible records to a dead-letter/error queue with reasons.
7. Replay changes that occurred during the scan and reconcile against the authoritative source.

Never run `SELECT *` across an entire production table with `ResultSet.all()` to hold millions of rows in RAM. Use bulk/offline tooling or driver token-range scans with page sizes, throttling, checkpoints, and proper token-ring wrap-around handling. Avoid `ALLOW FILTERING` to hunt for rows missing v2 without an index/query shape designed for it.

### 8.4. Cutover: Preferring v2 on Reads

Switch over only when:

- Backfill coverage is complete across the target scope with no event gaps.
- Parser policies cover malformed data, with mismatches within SLA.
- New writers are deployed per contract, with no un-reconciled v1-only paths causing stale state.
- Tests covering UDTs, collections, converters, null/TTL, and concurrent updates all pass.
- p95/p99 latency, GC, write amplification, and compaction remain within budget.
- Dashboards, shadow reads/canary controls, and a rollback path are in place.

Enable v2 reads for a small fraction of traffic, compare against the authoritative/legacy source where possible, and ramp up only as all guardrails stay green.

### 8.5. Contract: Cleaning Up Legacy Artifacts Once Dependencies Are Gone

Only stop writing v1 once all old consumers/readers have stopped using it and the rollback plan has been updated accordingly. `DROP COLUMN`/`DROP TYPE` may not allow data recovery by rolling back application code; execute cleanup only under a dedicated schema-cleanup plan with backups, dependency checks, and confirmation that no references to old UDTs remain.

**Code rollback does not equal data rollback.** If new writers already stopped writing legacy columns, v1 readers may serve stale records. To remain rollback-capable during canary, maintain compatible read/write paths and reconciliation within a defined rollback window.

## 9. Compatibility Matrix During Rolling Deployment

| State | Reader | Writer | Requirement |
|---|---|---|---|
| Initial V1 | V1 only | V1 only | Normal operation |
| Expanded schema | V1 | V1 | Old code tolerates expanded schema |
| Fallback reader | V2 then v1 | V1 | No missing data when v2 is null |
| Transitional writer | V2/fallback | V1 and v2 | Both representations converge |
| Backfill running | V2/fallback | V1 and v2 | No backward overwrites |
| Canary | Prefer v2 | Per transition mechanism | Metrics, mismatch rate, and rollback pass |
| Post-contract | V2 only | V2 only | No remaining legacy dependencies |

When old and new services write concurrently, "a non-null v2 column" **does not prove** it is the newest. You may need to stop legacy writers first, adjust deployment ordering, or replay legacy mutations so v2 catches up. This is a deployment-architecture constraint rather than a Spring Data-specific bug.

Modifying a UDT already used by clients can break older metadata/codecs. Test the real version matrix: old Spring Data/Driver + new schema, new Spring Data/Driver + old data, and mixed deployments.

## 10. Preventing Lost Updates While Backfill Runs Alongside Writers

Scenario:

1. Backfill reads version 7, address A.
2. Customer updates address to B; live writer persists version 8.
3. Backfill writes v2 with A from the stale snapshot.

Unconditional backfill writes produce corrupted state. When the source has a `version` updated consistently by all writers, you can guard with:

~~~sql
UPDATE migration_lab.orders_by_id
SET address_v2 = ?,
    attributes_v2 = ?
WHERE order_id = ?
IF version = ?;
~~~

If the record has already advanced to version 8, the v7-based backfill is rejected and must re-read. However:

- If any writer fails to increment `version` consistently, the guard is insufficient.
- If two workers see the same version but apply different conversion rules, results remain unstable.
- LWT incurs higher latency than standard writes; measure performance impact.
- Row-level LWT does not protect projections in other partitions.
- For legacy records lacking `version`, a compatibility branch is needed before enabling LWT.

**Idempotent backfill** means repeatedly processing the same key/data causes no out-of-contract side effects. Do not generate a fresh random UUID on every retry, unconditionally append to lists, increment counters, or trigger unintended emails. A client timeout does not prove Cassandra skipped the write; verify/read back when outcomes are uncertain.

## 11. Verifying Transformation Correctness

Comparing before/after `COUNT` is far too weak: two sets with identical counts can still have mismatched IDs or fields.

### 11.1. Comparing According to Defined Semantics

~~~text
expected = normalizeLegacy(
    address_v1, properties, labels, policyVersion
)
actual = normalizeV2(
    address_v2, attributes_v2, labels_v2
)

assert expected == actual
assert sourceVersionIsComparable
~~~

`normalizeLegacy` must precisely specify rules for nulls, blank strings, country codes, `String -> Integer`, `String -> Boolean`, set/list conversion, and dropped fields.

| Legacy | V2 | Classification |
|---|---|---|
| `priority = "2"` | `priority = 2` | Equivalent |
| `gift = "true"` | `gift = true` | Equivalent |
| `city = "HCMC"` | `city = "Ho Chi Minh City"` | Valid only if normalization rule is approved |
| Missing country code | `country_code = "VN"` | Valid only if evidence supports inference |
| `priority = "high"` | `priority = 0` | Wrong without an explicit rule |
| `labels set` | `labels_v2 list` | Requires an ordering rule |

If v1/v2 are being written continuously, compare at a consistent point/version. Do not assume a mismatch caused by an update between two reads is a converter bug without triaging first.

### 11.2. Bidirectional Java and CQL Testing

- **Spring write -> CQL read:** save via repository/`CassandraTemplate`, read via `CqlSession` and `UdtValue` to inspect actual UDT fields and collections.
- **CQL write -> Spring read:** create fixtures using prepared statements/driver codecs, read via Spring Data to verify deserialization and custom conversions.
- **Old/new API -> oracle:** using a stable fixture, compare DTOs across all meaningful fields, including null/empty, exact collection semantics, and parse errors.
- **Race/retry:** update source mid-backfill, deliver duplicate or out-of-order events, simulate timeouts and re-runs, and verify convergence.

Testing only "save then findById with the same entity" can hide symmetric bugs between write and read converters. Verify against independent CQL or an authoritative data source.

### 11.3. Reconciliation Metrics

Track partitions/rows scanned, v2 written, skipped, parse errors, and retries; track mismatches by category: missing v2, stale version, wrong typed value, wrong null/default, missing nested UDT field, wrong collection, and TTL/retention drift. Log sufficient identifying samples for investigation without leaking sensitive data.

A job finishing the full token range **does not mean migration is complete** if unresolved conversion errors, pending retries, or mismatches remain.

## 12. Mandatory Test Suite Before Cutover

A successful migration must verify **schema, converters, migrated data, and live write paths**. Separate test layers to isolate root causes when failures occur:

- **Unit tests:** parsing rules, normalization, fallbacks, idempotency, and building v2 UDTs from source.
- **Integration tests on real Cassandra:** DDL, UDT metadata, `frozen`, collections, `@UserDefinedType`, repositories, `CassandraTemplate`, CQL readbacks, LWT, and retries.
- **Migration rehearsal:** backfill on a representative data copy/snapshot, testing checkpoints, restarts, reconciliation, and runtime.
- **Canary/soak tests:** mixed deployments, error rates, p95/p99, CPU/GC, Cassandra tombstones/compaction, and projection lag.

### 12.1. Regression Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| U01 | Legacy UDT with only three fields | New reader falls back and interprets accurately |
| U02 | V2 with `country_code` + nested `geo` | Bidirectional Java/CQL preserves all fields |
| U03 | V2 without `geo` | Does not fabricate fake coordinates |
| U04 | Frozen UDT address update | Unchanged fields are not lost |
| U05 | DDL adding field to old UDT where supported | Old/new clients stay compatible per contract |
| U06 | Reading v2 type from old Java code | Only contractually compatible paths are used |
| C01 | `set` with duplicate labels | No duplicate elements |
| C02 | `set -> list` | Order follows defined rule, not iteration order |
| C03 | `map` missing `priority` | Null/default handled per policy |
| C04 | `priority = "high"` | Classified data error, not silently turned into 0 |
| C05 | `gift = "true"/"false"` | Correct boolean |
| C06 | `gift = "Y"` | Handled per defined rule, not guessed |
| C07 | Null and empty collections | Matches Cassandra/driver version semantics |
| C08 | Updating a single map entry | Other entries are not lost |
| M01 | Spring write -> CQL read | Actual UDT/collection values match |
| M02 | CQL write -> Spring read | Mapper/converter deserializes accurately |
| M03 | Two registered converter classes | Existing converters are not dropped |
| M04 | New Java mapper reads historical record | Does not throw on optional fields |
| B01 | Backfill same record twice | Identical result, no duplicated data |
| B02 | Stop job mid-token-range then restart | Unprocessed portion is not lost |
| B03 | Source increments version between read and write | Backfill does not overwrite v2 backward |
| B04 | Timeout after a possibly successful mutation | Retry/readback does not double-apply side effects |
| B05 | Single record fails parsing | Quarantined and other records continue |
| B06 | Another worker processes same key | Guard/coordination preserves latest version |
| D01 | V1 and v2 writers active simultaneously | Reconciler detects stale state and converges |
| D02 | Cutover then rollback reads | V1 still holds accurate data within rollback window |
| D03 | Record TTL expiry or deletion | Expired data is not resurrected |
| P01 | Backfill ramps load during peak traffic | Error/latency budgets remain within bounds |
| P02 | Many rows with large collections | Scan memory and duration stay within budget |

### 12.2. Unit Test Example for Parsing Rules

Using JUnit 5 and AssertJ to test `LegacyAttributeParser` from Section 7:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.Map;
import org.junit.jupiter.api.Test;

class LegacyAttributeParserTest {
    @Test
    void parsesKnownLegacyValues() {
        AttributesDraft actual = LegacyAttributeParser.parse(
            Map.of(
                "source", "MOBILE",
                "priority", "2",
                "gift", "true"
            )
        );

        assertThat(actual)
            .isEqualTo(new AttributesDraft("mobile", 2, true));
    }

    @Test
    void rejectsInvalidPriority() {
        assertThatThrownBy(() -> LegacyAttributeParser.parse(
            Map.of("priority", "high")))
            .isInstanceOf(NumberFormatException.class);
    }

    @Test
    void preservesMissingValuesAsNull() {
        assertThat(LegacyAttributeParser.parse(Map.of()))
            .isEqualTo(new AttributesDraft(null, null, null));
    }
}
~~~

This test targets the illustrative parser directly; production code may wrap `NumberFormatException` into a coded migration exception carrying the source record and reason for operations triage. Adjust the test to match the actual contract.

### 12.3. Testing Concurrency Bugs Against Real Cassandra

A critical scenario:

~~~text
Given:
  order_id = X
  address_v1 = A
  version = 7

When:
  backfill reads X at version 7
  live writer updates address_v1 = B, address_v2 = B, version = 8
  backfill attempts to write address_v2 = convert(A) IF version = 7

Then:
  backfill's conditional write is not applied
  address_v2 remains B
  backfill re-reads source and does not mark snapshot v7 as migrated
~~~

You can write an integration test using `CqlSession` and `ResultSet.wasApplied()` to verify LWT conditions for real. Unit tests mocking a repository only prove the code invokes a method; they do not prove Cassandra enforces conditions and timestamps as expected.

When a write times out, the client may not know the outcome. Tests should verify the final post-reconciliation state rather than catching an exception and blindly retrying.

### 12.4. Testing UDT Mapping with Independent Fixtures

With the Java Driver, CQL UDT data can be read as `UdtValue`, then asserted with `getString("country_code")`, nested `getUdtValue("geo")`, and `getDouble("lat")`, `getDouble("lon")`. For nullable fields, check for null before invoking primitive getters.

A test that only calls `repository.save(entity)` followed by `findById` using the same converter may miss symmetric serialization/deserialization bugs. Use independent CQL fixtures or driver metadata to verify field order, names, and types.

## 13. Migration Performance

A migration can slow down an otherwise healthy system because it shares coordinators, CPU, disk, and compaction bandwidth. In particular, repeatedly replacing entire frozen UDTs or large collections can increase writes and tombstones.

### 13.1. Costs to Measure

| Signal | Possible Cause | Action |
|---|---|---|
| API p95/p99 rises during backfill | I/O or coordinator contention | Reduce concurrency/rate |
| Write timeouts increase | Cluster overload or oversized batches | Shrink batch/work unit size |
| Compaction backlog grows | Excessive mutations/tombstones | Monitor and throttle backfill speed |
| Worker heap/GC spikes | Pages or collections too large | Lower page size, stream row-by-row |
| LWT contention rises | Multiple writers on same `order_id` | Coordinate by key, review CAS usage |
| Scan queries slow down | Skewed token ranges/hot partitions | Split ranges smaller and rebalance |
| Mismatches keep rising despite backfill | Legacy writers, event lag, failed retries | Investigate write/reconcile paths |
| Table disk usage jumps sharply | Keeping both v1/v2 during transition | Provision capacity prior to migrating |

Do not use large cross-partition batches as a default throughput booster. CQL logged batches provide mutation atomicity guarantees but do not offer transaction isolation and are not free; independent mutations are often better served by controlled concurrency.

### 13.2. Throttling Backfill Based on Cluster Health

An operational policy might specify:

- Each worker caps the number of in-flight requests.
- When p99 or timeouts breach guardrails, reduce worker concurrency or pause issuing new work.
- Retry with exponential backoff and jitter; distinguish transient failures from unparseable data errors.
- Checkpoint per confirmed range rather than holding an entire token range in memory.
- Benchmark at multiple load tiers and estimate total duration before committing to a schedule.

Do not assume a fixed threshold like "1000 rows/s is always safe" for every cluster. Benchmark from a small trial run factoring in partition distribution and actual UDT/collection cost.

### 13.3. Do Not Lower Consistency Level Just to Make Migration "Faster"

`LOCAL_ONE` may show lower latency than `LOCAL_QUORUM` in some topologies, yet changing consistency levels mid-migration alters read/write guarantees. It does not solve stale projections or lost updates caused by flawed writer/backfill rules. Choose the consistency level based on RF, data centers, and the application contract, then **hold it constant when comparing version performance** to isolate schema/converter effects.

In a multi-replica cluster, backfill reads must be reliable enough not to treat stale values as current data. Reading across multiple partitions does not produce a cluster-wide atomic snapshot. Consistency across v1/v2 columns, projection tables, and events must be managed at the application layer.

## 14. TTL, Tombstones, and Deletes During Schema Evolution

### 14.1. Preserving Expiration Policies

An older record might have only 3 days left in its retention window. If the migration writes the v2 column with a fresh 30-day TTL starting today, data can outlive its original policy. If v2 is written without a TTL while v1 expires, the new column could persist indefinitely by mistake.

Clarify:

- Whether TTL applies at the column or row level per actual schema and write paths.
- Whether expiration should derive from business timestamps or migration execution time.
- How remaining TTL metadata is collected for CQL column types where Cassandra supports it.
- What workers must do if remaining TTL is tiny or expires between read and write.
- Whether reconciliation is permitted to "resurrect" policy-expired information.

If retention semantics cannot be preserved under the new data model, treat that as an intentional policy change and verify it separately.

### 14.2. Deletes and Tombstones

Deleting collection elements, replacing frozen UDT values, dropping v1 columns, or moving data between tables can all generate tombstones. Backfills should not repeatedly rewrite rows that are already up to date; use versions, checksums, or checkpoints to prevent unnecessary write amplification.

When a source record has been deleted, the reconciler must not infer from a lingering v2 value that the record is still valid. Maintain an authoritative source or deletion record sufficient to purge or avoid restoring deleted data per policy. If v1 was deleted while a backfill worker is still reading an old snapshot, that worker could unintentionally re-write v2.

`gc_grace_seconds`, replica repair, compaction, and deletion mechanics must be evaluated against your actual Cassandra configuration and version; never arbitrarily shorten the grace period to clear tombstones faster without understanding zombie-data resurrection risks.

## 15. Common Mistakes

**"We ran ALTER TYPE so all data is migrated."** DDL updates metadata; it does not run business normalization for country codes, parse numbers, or fix historical values.

**"Adding a UDT field is always compatible with every service."** Read compatibility depends on Cassandra version, driver, codecs, and mappings. Test mixed versions against a real schema.

**"Frozen is just a performance tuning flag."** Frozen dictates whole-value replacement semantics and restricts per-field operations. It directly shapes migration logic.

**"Convert set to list using the set's iteration order."** Sets have no insertion order; priority history cannot be inferred from an unordered set.

**"Parsing most of the old map is good enough."** Records with invalid values must be classified and triaged. Silent defaults can corrupt business meaning.

**"A custom converter automatically migrates every old row."** Converters execute during mapping; they do not backfill new data into Cassandra or repair bad source data.

**"Repository.save updates any column safely."** When an entity is partially loaded or null/unset fields change, the emitted CQL may not behave as expected. Verify write paths with CQL readbacks, especially with frozen UDTs and static columns if present.

**"Having a version column prevents backward overwrites."** A version column only helps if every writer follows the contract and guards/coordination are enforced—not merely by storing a number.

**"Finishing all token ranges means backfill is done."** Retries, failed records, events emitted during the scan, mismatches, and TTLs still need resolution.

**"Rolling back the service definitely restores old data."** If dual-write was stopped or columns were dropped, legacy data may be stale or gone. Rollback planning must cover both write paths and data recovery.

## 16. Practice Exercise

A system uses `shipping_address_v1` and `properties map<text,text>`. Migrate to `shipping_address_v2` with `country_code` and `geo`, while creating `attributes_v2` with `priority int` and `gift boolean`.

Source rows:

| Order | Legacy | Challenge |
|---|---|---|
| A | `priority="2", gift="true"`, address in Vietnam with verified country | Can migrate automatically |
| B | `priority="high"`, missing country | Unparseable, missing data |
| C | `priority="3", gift="Y"` | Inconsistent legacy boolean convention |
| D | `properties=null`, valid address | Must define null/default handling |
| E | `labels={"vip","fragile"}` | Switching to list requires defined ordering |
| F | Address updated from version 7 to 8 while backfill read v7 | Risk of backward overwrite |
| G | Order deleted/TTL-expired mid-migration | Risk of data resurrection |

**Tasks:**

1. Separate records that can migrate automatically from records needing policy-driven data handling.
2. Write a `priority` conversion function ensuring `"high"` is never silently turned into `0`.
3. Define how to derive `country_code` with evidence; if unavailable, how should the API respond?
4. Explain why `labels set` lacks sufficient information to reconstruct `list` order.
5. Design a guarded write step so a worker reading version 7 cannot overwrite version 8.
6. Outline a test suite covering Spring write -> CQL read, CQL write -> Spring read, and retry/reconciliation.
7. Plan cutover and rollback if the new reader only reads `address_v2` once coverage is sufficient.

**Solution guide:** A can migrate via verified rules. B/C need explicit policy or error-queue routing. D requires deciding that null is not an arbitrary default. E must obtain ordering from an external rule/source. F requires coordination or real conditional writes; G requires deletion/TTL policies and avoiding stale snapshot replays. From a deployment perspective, reader fallback, checkpointed backfill, dual-write during the rollback window, and reconciliation should not be skipped.

## 17. Pre-Completion Migration Checklist

- [ ] Identified authoritative data source, old/new schemas, and all affected query patterns.
- [ ] Documented UDT and collection layout, specifying frozen/non-frozen, nested types, and target versions.
- [ ] Verified DDL support on the actual Cassandra and driver versions.
- [ ] Tested Java mappings, codecs, bidirectional custom converters, and null/empty cases.
- [ ] Established versioned data normalization rules; malformed values are categorized.
- [ ] Deployed v1/v2 compatible readers and a rolling deployment plan.
- [ ] Enforced version contracts, idempotency, and stale-write protection on writers/updates/backfills.
- [ ] Implemented checkpoints, retries, rate limits, dead-letter/quarantine, and resume support.
- [ ] Implemented key- and field-level reconciliation rather than COUNT-only checks.
- [ ] Tested races, timeouts, duplicate/out-of-order events, deletes, and TTLs.
- [ ] Measured p95/p99, throughput, CPU/GC, compaction, tombstones, and storage growth.
- [ ] Executed cutover via canary with clear guardrails and dashboards.
- [ ] Verified rollback path preserves accurate data within the committed window.
- [ ] Cleaned up old columns/types only after confirming zero dependencies and preparing a recovery plan.

---

## Summary

In Cassandra, **UDTs and collections are part of the distributed data-access model**, not merely Java class organization. Changing fields, altering `frozen`, switching `set` to `list`, or turning `map<text,text>` into a strongly typed UDT can affect writes, reads, concurrency handling, TTLs, and performance.

Spring Data Cassandra provides `@UserDefinedType`, entity mapping, repositories, `CassandraTemplate`, and custom conversions, while historical data conversion rules, checkpoints, stale-write prevention, reconciliation, cutover, and rollback remain application-design responsibilities. The reliable approach is **expand schema -> deploy compatible code -> controlled backfill -> compare real data -> gradual read cutover -> clean up legacy when safe**.

**Version-specific references to verify:** Apache Cassandra CQL documentation on user-defined types, frozen values, collections, ALTER TYPE/ALTER TABLE, TTL, tombstones, and lightweight transactions; Spring Data for Apache Cassandra Reference on mapping annotations, `CassandraCustomConversions`, repositories, and `CassandraTemplate`; DataStax Java Driver documentation on `UdtValue`, prepared statements, metadata, and paging. The DDL/Java examples in this lesson illustrate the approach and must be verified against your actual Cassandra, Spring Data, and driver versions before production use.
