# User-Defined Types with `@UserDefinedType` in Spring Data Cassandra

## 1. What Problem Does a User-Defined Type Solve?

**Apache Cassandra** provides **user-defined types (UDTs)** to describe a structured value composed of multiple named fields, such as a shipping address, coordinates, or contact details. In **Spring Data Cassandra**, the `@UserDefinedType` annotation maps that CQL type to a Java class; an entity can hold the UDT object as a property and access it via repositories, `CassandraTemplate`, or CQL queries.

Suppose a customer management application needs to store a home address:

~~~text
Customer
  customer_id: UUID
  display_name: String
  home_address:
    street: String
    city: String
    postal_code: String
~~~

If you flatten each component into `street`, `city`, and `postal_code` columns directly on the customer table, the schema still works. A UDT is appropriate when those fields form **a cohesive structured domain concept**, are reused in multiple places, or should be represented as a nested value within a row. However, a UDT **is not an independent relational table**, has no primary key of its own, and does not automatically provide efficient queries by its internal fields.

After this lesson, you should be able to:

1. Write CQL `CREATE TYPE` statements and use the new type in `CREATE TABLE`.
2. Distinguish **frozen UDTs** from **non-frozen UDTs** and pick the appropriate update strategy.
3. Map UDTs with `@UserDefinedType`, `@Column`, and when necessary `@CassandraType` in Spring Data Cassandra.
4. Save, read, and update entities containing UDTs using repositories or `CassandraTemplate`.
5. Identify risks around UDT schema changes, `null` values, UDTs inside collections, and large-scale reads/writes.

This lesson belongs to the **Data Types** chapter of the `SPRING_DATA_CASSANDRA` module. It extends entity mapping knowledge, while choosing **partition keys**, consistency, paging, and performance controls must still follow Cassandra's distributed data model.

## 2. How Do UDTs Differ from Cassandra Tables and Collections?

| Storage Approach | Example | Characteristics | Suitable Scenarios |
| --- | --- | --- | --- |
| **Flat columns** | `street text, city text` | Flat schema; individual columns can be manipulated independently | Simple data that does not need a separate value object |
| **UDT** | `home_address frozen<postal_address>` | A value with named fields stored inside its parent row | Tightly coupled attributes forming one concept |
| **Collection** | `set<text>`, `map<text,text>` | Homogeneous sets or key-value maps | Lists/tags/maps with uniform element types |
| **Separate table** | `addresses_by_customer` | Has its own primary key and partition key; can serve its own read path | Addresses that need independent querying, pagination, or lifecycle management |

A UDT is **declared within the scope of a single keyspace** and can be referenced by multiple tables in that keyspace. It describes a **column data type**, not an independent partition. For example, the `home_address` column in a customer row is still stored and accessed via the customer table's primary key.

> **Design rule:** choose a UDT for the data structure you need to represent; choose partition keys and clustering columns based on the queries you must serve. Never use a UDT as a substitute for query-driven table design.

## 3. Creating a UDT and Table with CQL

In a **single-node** Cassandra instance dedicated to practice, you can prepare the keyspace as follows:

~~~sql
-- Only for single-node test environments.
CREATE KEYSPACE IF NOT EXISTS app_ks
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

USE app_ks;

CREATE TYPE IF NOT EXISTS postal_address (
    street text,
    city text,
    postal_code text
);

CREATE TABLE IF NOT EXISTS customers_by_id (
    customer_id uuid PRIMARY KEY,
    display_name text,
    home_address frozen<postal_address>
);
~~~

For multi-node or production environments, choose **NetworkTopologyStrategy** with replication factors and datacenter names matching reality—do not keep the lab example's `SimpleStrategy`/RF = 1.

In the schema above:

- `postal_address` is the **CQL UDT name**, created **before** any table that references it.
- `street`, `city`, and `postal_code` are **UDT fields**, not top-level columns in `customers_by_id`.
- `home_address` is a **column** of type `frozen<postal_address>`.
- `customer_id` is the table's **partition/primary key**; the address plays no role in identifying the row.
- The `postal_address` type reference in `CREATE TABLE` resolves inside `app_ks` because `USE` selected the keyspace.

To inspect metadata in `cqlsh`:

~~~sql
DESCRIBE TYPE app_ks.postal_address;
DESCRIBE TABLE app_ks.customers_by_id;
~~~

Availability of `DESCRIBE` commands depends on the CQL client tool, not the Java Driver API. In applications, use a versioned schema migration mechanism; Java annotations **do not guarantee** that the UDT and table exist before a repository uses them.

### 3.1. Writing and Reading UDT Values with CQL

CQL expresses UDTs using field-named literals:

~~~sql
INSERT INTO app_ks.customers_by_id
    (customer_id, display_name, home_address)
VALUES (
    11111111-1111-4111-8111-111111111111,
    'An',
    {
        street: '12 Nguyen Trai',
        city: 'Ho Chi Minh City',
        postal_code: '700000'
    }
);

SELECT customer_id, display_name, home_address
FROM app_ks.customers_by_id
WHERE customer_id = 11111111-1111-4111-8111-111111111111;
~~~

When receiving user input in an application, use **bind parameters / mapped objects** instead of concatenating input strings into CQL literals. Strings like `street` and `city` live inside the UDT value, while the read query still routes by **`customer_id`**.

~~~mermaid
flowchart LR
    A[Java Customer entity] --> B[homeAddress: PostalAddress]
    B --> C[Spring Data converter]
    C --> D[CQL UDT value]
    D --> E[home_address in customers_by_id]
    E --> F[Partitioned by customer_id]
~~~

## 4. Mapping UDTs with `@UserDefinedType`

### 4.1. Java Class Representing the UDT

In Spring Data Cassandra, `@UserDefinedType` marks a class mapped to a Cassandra UDT. `@Column` specifies exact CQL field names, especially when camelCase Java names differ from snake_case CQL names.

~~~java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.UserDefinedType;

@UserDefinedType("postal_address")
public class PostalAddress {

    @Column("street")
    private String street;

    @Column("city")
    private String city;

    @Column("postal_code")
    private String postalCode;

    // A no-arg constructor lets property-based mapping work simply.
    public PostalAddress() {
    }

    public PostalAddress(String street, String city, String postalCode) {
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
    }

    public String getStreet() {
        return street;
    }

    public void setStreet(String street) {
        this.street = street;
    }

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }

    public String getPostalCode() {
        return postalCode;
    }

    public void setPostalCode(String postalCode) {
        this.postalCode = postalCode;
    }
}
~~~

Points to remember:

- `@UserDefinedType("postal_address")` references the **CQL type name**, not a table name.
- `@Column("postal_code")` maps `postalCode` to the exact **UDT field**.
- `PostalAddress` **has no `@PrimaryKey`**: it is a value object nested inside a row, not an independent keyed entity.
- This example uses a POJO with getters/setters to make mapping easy to follow. You can design an **immutable value object** with constructor binding if your Spring Data Cassandra version and mapping configuration support it; verify with integration tests.
- Do not place `@Table` on a UDT class. `@Table` is for entities mapped to tables.

### 4.2. Entity Containing a UDT Property

~~~java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.CassandraType;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("customers_by_id")
public class Customer {

    @PrimaryKey("customer_id")
    private UUID customerId;

    @Column("display_name")
    private String displayName;

    @Column("home_address")
    @CassandraType(
        type = CassandraType.Name.UDT,
        userTypeName = "postal_address"
    )
    private PostalAddress homeAddress;

    public Customer() {
    }

    public Customer(UUID customerId, String displayName,
                    PostalAddress homeAddress) {
        this.customerId = customerId;
        this.displayName = displayName;
        this.homeAddress = homeAddress;
    }

    public UUID getCustomerId() {
        return customerId;
    }

    public void setCustomerId(UUID customerId) {
        this.customerId = customerId;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public PostalAddress getHomeAddress() {
        return homeAddress;
    }

    public void setHomeAddress(PostalAddress homeAddress) {
        this.homeAddress = homeAddress;
    }
}
~~~

`@CassandraType(type = CassandraType.Name.UDT, userTypeName = "postal_address")` explicitly declares the **column's CQL data type**. Depending on your Spring Data version and metadata converter, some cases can infer the UDT type from the `@UserDefinedType` class; declaring it explicitly helps clarify the link between column and type. **Annotation syntax and inference behavior must be tested on your project's exact Spring Boot / Spring Data Cassandra version.**

The `Customer` entity maps to `customers_by_id` in the **keyspace configured on the session/template**, unless the application explicitly overrides keyspace mapping. Do not assume `@UserDefinedType` creates a keyspace or selects a different cluster on its own.

### 4.3. Distinguishing the Mapping Annotations

| Annotation | Where Applied? | Primary Effect |
| --- | --- | --- |
| `@Table("customers_by_id")` | `Customer` entity | Associates the class with a Cassandra table |
| `@UserDefinedType("postal_address")` | `PostalAddress` class | Associates the class with a CQL UDT |
| `@Column("postal_code")` | `PostalAddress.postalCode` field | Specifies the exact CQL field/column name |
| `@CassandraType(...Name.UDT...)` | `Customer.homeAddress` property | Explicitly describes the UDT column type when needed |
| `@PrimaryKey("customer_id")` | Entity ID property | Maps the row identifier within the table |

A UDT value is stored **inside the entity's row**. It cannot be managed through a standalone `CassandraRepository<PostalAddress, ...>` without its own table and primary key.

## 5. Saving and Reading UDTs via Repository and `CassandraTemplate`

### 5.1. Repository

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CustomerRepository
        extends CassandraRepository<Customer, UUID> {
}
~~~

With `CustomerRepository` injected by Spring, standard CRUD operations look like:

~~~java
UUID id = UUID.fromString(
    "11111111-1111-4111-8111-111111111111"
);

PostalAddress address = new PostalAddress(
    "12 Nguyen Trai", "Ho Chi Minh City", "700000"
);
Customer customer = new Customer(id, "An", address);

repository.save(customer);

Customer loaded = repository.findById(id).orElseThrow();
String city = loaded.getHomeAddress().getCity();
~~~

`save` operates on the **`Customer` row**, while Spring Data converts `PostalAddress` into the corresponding UDT value. There is no "save a UDT on its own" as a standalone row in Cassandra. Keeping `customerId` fixed and changing `homeAddress` updates that row's data rather than changing the partition key.

### 5.2. `CassandraTemplate` / `CassandraOperations`

In a service with `CassandraOperations` injected:

~~~java
import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {
    private final CassandraOperations operations;

    public CustomerService(CassandraOperations operations) {
        this.operations = operations;
    }

    public Customer load(UUID id) {
        return operations.selectOneById(id, Customer.class);
    }

    public Customer save(Customer customer) {
        return operations.insert(customer);
    }
}
~~~

This example **inserts a new entity**; repeating `insert` with the same key can carry upsert semantics under CQL/mapping. In practice, decide clearly when to use `insert`, `update`, or repository `save`, along with write conditions and TTLs matching business rules. `CassandraTemplate` enables more flexible operations and queries, but does not replace proper table and key design.

> **Using a UDT does not alter consistency or transaction boundaries.** The CQL statement remains a standard Cassandra operation governed by its keyspace, partition key, replication factor, and consistency level.

## 6. Frozen UDT vs. Non-Frozen UDT

### 6.1. Frozen: A Value Replaced Wholesale

In the sample table, `home_address frozen<postal_address>` stores the address as a **frozen value**. To change the city, the application normally constructs and writes the **entire new UDT value**, including all fields to preserve.

~~~sql
UPDATE app_ks.customers_by_id
SET home_address = {
    street: '12 Nguyen Trai',
    city: 'Da Nang',
    postal_code: '550000'
}
WHERE customer_id = 11111111-1111-4111-8111-111111111111;
~~~

Key points to note:

- `home_address` remains inside the **same row**; no extra partition is created.
- Writing a frozen UDT replaces the column's previous value; there is no mechanism to update an inner field of `home_address` as an independent cell.
- If writers A and B both read the old address and write back the full frozen UDT, one update can overwrite a field just changed by the other writer.
- When concurrency control is required, design domain versioning, apply conditional writes per Cassandra rules, and weigh LWT overhead when truly needed.

**Invalid operation when the column is frozen**:

~~~sql
-- Illustrates an operation disallowed on a frozen UDT:
UPDATE app_ks.customers_by_id
SET home_address.city = 'Da Nang'
WHERE customer_id = 11111111-1111-4111-8111-111111111111;
~~~

### 6.2. Non-Frozen: Field-Level Updates Depending on Version Support

When a schema declares a **non-frozen** UDT directly, Cassandra versions supporting mutable UDTs allow updating individual UDT fields independently:

~~~sql
CREATE TABLE app_ks.customers_address_mutable_by_id (
    customer_id uuid PRIMARY KEY,
    home_address postal_address
);

UPDATE app_ks.customers_address_mutable_by_id
SET home_address.city = 'Da Nang'
WHERE customer_id = 11111111-1111-4111-8111-111111111111;
~~~

Support for non-frozen UDTs depends on **Cassandra version, type placement, and schema restrictions**. When deploying, verify DDL/CQL on your target environment and check whether Spring Data Cassandra's converter emits field-level updates. **Calling `repository.save(entity)` does not imply Spring Data automatically generates `SET home_address.city = ...`**; explicit CQL update statements are usually needed for field-level control.

| Criterion | Frozen UDT | Non-Frozen UDT |
| --- | --- | --- |
| Value model | Single composite value | Fields can be managed as independently updatable parts |
| Updating the address | Write the entire UDT | Write the entire UDT or update individual fields where supported |
| `SET home_address.city = ...` | **No** | **Possible**, if schema and version permit |
| Lost-update risk on full-address write | Yes, if writers use stale snapshots | Still present if writes are uncoordinated |
| Best fit | Value objects updated together, keeping semantics simple | When business logic frequently modifies individual fields |

### 6.3. UDTs in Collections and Nested UDTs

Example storing multiple addresses for one customer:

~~~sql
CREATE TABLE app_ks.customer_address_lists_by_id (
    customer_id uuid PRIMARY KEY,
    addresses list<frozen<postal_address>>
);
~~~

Inside collections, using `frozen<postal_address>` as the **element type** is typically required so Cassandra treats each UDT element as a single value. Similarly, you may encounter `map<text, frozen<postal_address>>` depending on access patterns and Cassandra version.

However, a large collection must not be treated as an unbounded child table: reading/writing a huge address list increases row size, paging cost, and tombstones. If each address has its own ID, lifecycle, update frequency, and query requirements, consider designing an **`addresses_by_customer` table** with a proper primary key.

When mapping `List<PostalAddress>` or `Map<String, PostalAddress>`, element type metadata and custom conversions may require `@CassandraType` with UDT details matching your **Spring Data version**. Do not assume an annotation for a single UDT column can be copied verbatim onto every nested collection.

## 7. Important Limitations of UDTs

### 7.1. UDTs Do Not Enable Arbitrary Queries

Do not assume that because a UDT has a `city` field, Cassandra can quickly find "all customers in Da Nang." `customers_by_id` is designed solely with **primary key `customer_id`**. Querying by city requires a dedicated access path—either a query-driven table or an indexing/search mechanism chosen deliberately and benchmarked.

Example table serving a query listing customers by city per tenant:

~~~sql
CREATE TABLE app_ks.customers_by_tenant_city (
    tenant_id uuid,
    city text,
    customer_id uuid,
    display_name text,
    PRIMARY KEY ((tenant_id, city), customer_id)
);
~~~

This is an **illustrative design only**: evaluate cardinality and partition size, especially for cities with many customers, and keep the ID-lookup table and city-lookup table synchronized when addresses change. UDTs model the address structure, whereas finding customers by city is a **query-first modeling** decision.

### 7.2. UDT Schema Changes Require Migrations

Suppose the domain adds a country field:

~~~sql
ALTER TYPE app_ks.postal_address
ADD country text;
~~~

Before running in production:

1. Check your Cassandra version and alteration rules for types referenced by tables or collections.
2. Prepare a migration and test against legacy data; UDT values written before the new field may lack a `country` value.
3. Add the corresponding Java field, e.g., `@Column("country")`, and update APIs/services.
4. Check driver schema metadata and refresh behavior across versions; concurrent old/new application instances must be tested with both populated and missing fields.
5. Test rolling deployments and rollbacks. Changing a field's type, dropping, or renaming fields may be restricted or break compatibility depending on version.

Never derive UDT names from Java class names alone and let application startup auto-mutate production schemas. **A UDT schema is a contract between the database and multiple application versions**, so changes must be managed deliberately.

### 7.3. `null`, `UNSET`, and Missing Fields

An address might lack a postal code. In Java, `postalCode` is `null`; in Cassandra, distinguish:

- **UDT field omitted / read as `null`:** no concrete value stored for that field.
- **Writing `null` in a CQL mutation:** may represent deleting the value and generate a tombstone under Cassandra semantics.
- **`UNSET` when binding a statement:** typically means **leave the existing value untouched** in supported contexts, distinct from writing `null`.
- **Rewriting a frozen UDT:** fields omitted from the new value do not retain prior values automatically; explicitly carry over any fields to preserve.

Never apply a vague "ignore nulls" assumption to every `save`/`update` call. Behavior depends on mutation type, mapper configuration, and parameter binding. When partial updates are needed, write tests covering preserve, delete, and replace behaviors; if field-level mutations are frequent, evaluate non-frozen designs or separate columns.

### 7.4. TTL, Tombstones, and Performance

A UDT lives inside a Cassandra column/row and shares its storage lifecycle:

- Writing with a **TTL** causes the value to expire; with a frozen UDT, replacing the column acts on one composite value.
- Deleting or writing `null` can produce **tombstones**; frequent overwrites and expirations must be evaluated in the context of compaction and read amplification.
- UDTs with many fields or large payloads increase row size, network transfer, and deserialization cost, especially across multi-row queries.
- Never turn a UDT into a deeply nested structure or ever-growing collection just because it maps conveniently to a Java class.

At high traffic, measure latency, partition sizes, read/write throughput, TTLs, and tombstones scanned using **real queries**. `@UserDefinedType` only describes mapping; it does not optimize Cassandra performance on its own.

## 8. UDTs at Two Layers: Spring Mapping and the Java Driver

Spring Data Cassandra maps `PostalAddress` to a CQL UDT via converters and metadata. At the Java Driver layer, a UDT is represented through type metadata and **`UdtValue`**; that is a driver data type, **distinct** from the `@UserDefinedType` annotation.

Example creating a UDT value directly via the Java Driver (illustrative; requires a connected session and existing schema):

~~~java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.data.UdtValue;
import com.datastax.oss.driver.api.core.type.UserDefinedType;

CqlIdentifier keyspace = CqlIdentifier.fromCql("app_ks");
CqlIdentifier typeName = CqlIdentifier.fromCql("postal_address");

UserDefinedType addressType = session.getMetadata()
    .getKeyspace(keyspace)
    .flatMap(ks -> ks.getUserDefinedType(typeName))
    .orElseThrow();

UdtValue addressValue = addressType.newValue()
    .setString("street", "12 Nguyen Trai")
    .setString("city", "Ho Chi Minh City")
    .setString("postal_code", "700000");
~~~

`session` is a `CqlSession` configured for the target cluster/keyspace, and this snippet illustrates the **driver API** layer. When using repositories or `CassandraTemplate`, let Spring Data convert `PostalAddress` automatically rather than constructing `UdtValue` manually everywhere. When writing custom converters or low-level driver queries, distinguish:

| Layer | Type or Annotation | Purpose |
| --- | --- | --- |
| Cassandra schema | `CREATE TYPE postal_address` | Defines the storage structure in the keyspace |
| Spring Data mapping | `@UserDefinedType("postal_address")` | Maps a Java class to a CQL UDT |
| Spring Data property typing | `@CassandraType(type = Name.UDT, ...)` | Explicitly declares a field's Cassandra type when needed |
| Java Driver | `UserDefinedType` and `UdtValue` | Accesses UDT metadata and values at the driver layer |

The name `UserDefinedType` exists in **two different packages**. Do not accidentally import `com.datastax.oss.driver.api.core.type.UserDefinedType` when annotating a Java class: Spring's annotation is `org.springframework.data.cassandra.core.mapping.UserDefinedType`.

## 9. Keyspaces, Versions, and Consistency with UDTs

### 9.1. UDTs Are Scoped per Keyspace

`app_ks.postal_address` belongs to `app_ks`. Another keyspace can define a UDT with the same name but different fields; **matching names do not guarantee matching schemas**. If an application uses multiple sessions/templates across multiple keyspaces, verify UDT schemas in **each keyspace** and ensure repositories/mappings bind to the right session.

In a distributed cluster, nodes can take time to propagate schema changes. After migrating types/tables, wait for schema agreement through your deployment workflow, verify driver metadata state, and avoid serving code relying on new fields before all relevant nodes see the updated schema.

### 9.2. UDTs Do Not Solve Consistency Problems

Writing `home_address` still goes through a coordinator to the replicas for the `customer_id` partition. Success or failure depends on replication, consistency level, and cluster health. A `WriteTimeout` does not guarantee the mutation failed; when retrying, design idempotency and guard against clobbering concurrent updates.

Writing a frozen UDT is a mutation to a column in one row, yet that **does not create an ACID transaction across multiple partitions or tables**. If an address change must also update `customers_by_tenant_city`, the two tables can be temporarily out of sync; design synchronization, reconciliation, and partial-failure handling.

### 9.3. Paging Does Not Operate Inside a UDT

A UDT is **a single column's value**. Paging in Cassandra reads rows by query/partition key and driver paging state. Adding a UDT to an entity does not paginate internal fields of that UDT; if addresses must be paginated independently, revisit the table model.

## 10. Meaningful Testing for UDT Mappings

Unit tests on `PostalAddress` can verify constructors, getters/setters, and validation, yet **are insufficient** to catch mismatched CQL field names, missing UDT definitions, or converters failing on nested values. Write **integration tests against a test Cassandra instance**.

### 10.1. Preparing Fixtures

Create the keyspace, type, and table as in Section 3. With Spring Boot versions using `spring.cassandra` properties, for example:

~~~yaml
spring:
  cassandra:
    contact-points:
      - 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: app_ks
~~~

**`datacenter1` is only an example value**; use your cluster's real datacenter name and compatible Spring Boot/Spring Data/Java Driver versions. Older Spring Boot releases use `spring.data.cassandra.*` instead of `spring.cassandra.*`.

### 10.2. Scenarios to Test

| Check | Action | Expected Result |
| --- | --- | --- |
| Schema accuracy | Inspect `postal_address` metadata | Contains `street`, `city`, and `postal_code` in the right keyspace |
| Write/read UDT | Save `Customer` via repository, look up by `customer_id` | All `PostalAddress` fields read back accurately |
| Frozen update | Replace entire `homeAddress` and save | New value replaces old without altering `customer_id` |
| Missing values | Write `postalCode = null` under an explicit strategy | Observe expected null/tombstone semantics on readback |
| Non-frozen | Update `home_address.city` on a non-frozen table | Succeeds if schema/version support it; rejected on frozen |
| Schema compatibility | Add `country` field in test environment | Old/new app versions behave cleanly with missing fields |
| Keyspace isolation | Use two keyspaces with same-named UDTs | Repository uses only the configured keyspace's schema |
| Query-first design | Test a requirement to search by `city` | Avoid table-scan queries; plan an appropriate read table/path |

Example round-trip mapping test, assuming Spring injects the repository and test data is isolated:

~~~java
@Test
void shouldRoundTripUserDefinedAddress() {
    UUID id = UUID.randomUUID();
    Customer saved = new Customer(
        id,
        "An",
        new PostalAddress("12 Nguyen Trai", "Ho Chi Minh City", "700000")
    );

    repository.save(saved);
    Customer loaded = repository.findById(id).orElseThrow();

    assertEquals("An", loaded.getDisplayName());
    assertNotNull(loaded.getHomeAddress());
    assertEquals("12 Nguyen Trai", loaded.getHomeAddress().getStreet());
    assertEquals("Ho Chi Minh City", loaded.getHomeAddress().getCity());
    assertEquals("700000", loaded.getHomeAddress().getPostalCode());
}
~~~

This snippet requires JUnit 5 imports, an injected `repository`, a running test Cassandra/schema, and test cleanup. It verifies **Java ↔ Cassandra mapping**, though it does not replace tests for consistency, performance, or concurrent writers modifying frozen UDTs.

## 11. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`@UserDefinedType` creates a new table." | The annotation maps a **data type**, not an independent entity/table |
| "A UDT can have its own repository like an entity with an ID." | A separate repository requires an actual table and primary key |
| "Frozen UDTs allow arbitrary per-field updates." | For frozen UDTs, you must replace **the entire UDT value** |
| "Any non-frozen UDT works identically across all versions." | Verify Cassandra and mapper support for your versions |
| "Adding a UDT enables efficient `WHERE city = ?` queries." | Queries must be designed around proper partition keys or indexes |
| "Two keyspaces with same-named UDTs share the same schema." | UDTs are **keyspace-scoped**; metadata can differ |
| "Writing `null` always equals `UNSET`." | Writing `null` can delete values; `UNSET` preserves values in supported ops |
| "`@CassandraType` completely replaces `@UserDefinedType`." | They describe different parts of mapping and work together |
| "Saving a UDT guarantees multi-table transactions." | A UDT is a column value; Cassandra consistency/transaction limits still apply |
| "Adding many UDT fields has no resource cost." | Larger values increase row size, network transfer, and deserialization overhead |

## 12. Hands-On Practice and Self-Check Questions

**Exercise:** Build an API to look up and update a customer's address by `customer_id`. Use `customers_by_id` and `postal_address` as in the examples. When a customer moves to a new city, update the address and verify the stored result.

Suggested steps:

1. Create the lab keyspace, `CREATE TYPE`, and `CREATE TABLE`, and inspect the schema via CQL.
2. Create `PostalAddress` with `@UserDefinedType` and `Customer` with the UDT field; verify Java/CQL column names.
3. Create `CustomerRepository` or use `CassandraTemplate`; write a customer and read back every field.
4. Update the address on the **frozen** table using the full object; verify `customer_id` stays unchanged.
5. Create a **non-frozen** test table, update only `city` via CQL, and compare with frozen behavior.
6. Test an address missing `postal_code` and a migration adding `country`, documenting cases to handle.
7. Simulate two writers reading the old address and updating different fields; describe the overwrite risk and one mitigation strategy.
8. If the domain requires "list customers by city," design a **query-driven table** and synchronization approach instead of expecting the UDT to act as an index.

Answer for yourself:

1. How does a UDT differ from a table and from `map<text,text>`?
2. Which class gets `@UserDefinedType`, and which gets `@Table`?
3. Why must `postal_code` specify an explicit mapping if the Java field is `postalCode`?
4. In what order must `CREATE TYPE` and `CREATE TABLE` be executed?
5. How does updating a `frozen<postal_address>` value differ from updating a non-frozen UDT column?
6. When should you use `list<frozen<postal_address>>` vs. creating a separate addresses table?
7. Does a UDT automatically enable querying all customers by `city`? Why or why not?
8. After `ALTER TYPE ADD country`, what must old/new application versions and existing data watch out for?
9. What is the difference between Spring's `@UserDefinedType` annotation and the driver's `UserDefinedType` class?
10. Why does switching from a repository to `CassandraTemplate` not automatically solve lost updates, timeouts, or paging?

**Key takeaway:** **`@UserDefinedType` turns a CQL user-defined type into a structured Java value object**. That value still lives inside a Cassandra row, governed by the parent table's primary key and consistency level. Use UDTs when a group of fields genuinely forms one domain concept, choose frozen vs. non-frozen deliberately, version schema changes, and always validate mappings against a real Cassandra instance.
