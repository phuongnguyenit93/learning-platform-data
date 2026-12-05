# Safety Boundaries When Multiple Data Types Share a Keyspace

A keyspace is the namespace that Spring Data KeyValue uses to group values. An entity is typically mapped to a keyspace via metadata, such as `@KeySpace`, or through the configured keyspace resolution mechanism. Each value within a keyspace is located by a key, usually taken from the `@Id` property. Therefore, the storage address should be viewed as a `(keyspace, key)` pair.

Multiple entity types can be configured with the same keyspace, but this organization creates a shared boundary. If two data types use the same keyspace and the same key, they target the same storage location. Even when keys differ, they still reside in the same namespace and can share query scope, cleanup jobs, lifecycle management, or adapter constraints. These consequences must be understood clearly before deciding to share a keyspace.

## Keyspaces Do Not Automatically Partition by Java Type

Suppose an application has two entities:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("records")
public class Product {

    @Id
    private String id;

    private String name;

    // Constructor, getters, and setters omitted.
}

@KeySpace("records")
public class Customer {

    @Id
    private String id;

    private String email;

    // Constructor, getters, and setters omitted.
}
```

Both classes declare the `records` keyspace. Different class names do not automatically add an extra component to the key-value address. If both entities have ID `100`, their logical addresses are both `(records, 100)`. With an adapter using the keyspace/key pair as the storage location, two writes will target the same slot; the later write may replace the earlier value depending on adapter semantics.

It is important to distinguish Java type identity from storage identity. The class names `Product` and `Customer` only distinguish types in source code. If the adapter does not use the entity type as part of the key, that distinction does not protect two records from a key collision.

## Risks of Sharing a Keyspace

| Risk | Scenario | Possible Consequence |
|---|---|---|
| Key collision | Two entity types generate the same ID | One value overwrites another or operations target the same slot |
| Wrong type read | Code reads a key assuming the value belongs to a different type | Conversion errors, cast failures, or corrupted business data |
| Accidental deletion | Two types share a key and a flow deletes by key | The value of the other type may be deleted |
| Mixed query results | Query engine operates on a namespace containing multiple value types | Results may not match expected types or conditions |
| Overly broad cleanup | Job deletes by keyspace | Data across multiple entity types is affected together |
| Difficult migration | One keyspace contains data with differing schemas and lifecycles | Harder to change schemas, ID rules, or separate storage policies |

The exact severity of each risk depends on the adapter and query engine. For example, how an entity-based delete maps to the adapter, or how the query engine filters by entity type, must be verified on the version in use. Do not infer that every adapter automatically adds a type discriminator or isolates results by Java class.

## Safe Approach: Separate Keyspaces per Entity Type

When data types have different lifecycles, ID rules, or query needs, separating keyspaces is usually the clearest and lowest-risk choice:

```java
@KeySpace("products")
public class Product {
    @Id
    private String id;
    private String name;
}

@KeySpace("customers")
public class Customer {
    @Id
    private String id;
    private String email;
}
```

Then, a `Product` with ID `100` is stored at `(products, 100)`, while a `Customer` with ID `100` is stored at `(customers, 100)`. Identical ID values no longer collide because the two entities belong to two separate namespaces.

Separating keyspaces also limits the blast radius of administrative operations. Data cleanup, record counts, migrations, or ID rule changes can be designed independently for each group. When two data types require different storage policies, separating namespaces makes that boundary explicit.

Keyspace names should be stable, meaningful, and centrally managed. Avoid arbitrarily encoding environment or version names in entity metadata, as renaming can cause the application to look in the new namespace while old data remains in the previous one.

## When Sharing a Keyspace Is Actually Necessary

There are cases where multiple data types sharing a single namespace is an intentional design choice, such as an aggregated record store managed by a single adapter and shared access rules. In that case, keys must be unique across the entire namespace, not only within each entity type.

A simple approach is adding a type prefix directly to the ID:

```java
String productId = "product:p-100";
String customerId = "customer:c-100";
```

If `Product` and `Customer` are both in the `records` keyspace, the two keys will be `product:p-100` and `customer:c-100`. Store this exact identifier value in the `@Id` property so the key used when writing matches the entity's ID. Avoid passing a prefixed key only through a template overload while the ID property inside the entity holds a different value, as metadata-based read/update/delete operations may resolve a different ID.

Another option is using a clearly structured composite ID, such as a record key built from the data type and business ID. Encoding rules must avoid ambiguity between components; joining strings with a delimiter is unsafe if the components themselves are allowed to contain that delimiter without escaping.

Even when IDs are prefixed, sharing a keyspace still means data types share a namespace scope. Clearly define:

- Which data types are permitted to write to the keyspace.
- Who is responsible for generating namespace-wide unique IDs.
- Which queries can read or scan the entire namespace.
- Whether cleanup jobs filter properly by prefix and data type.
- How to handle type renames, prefix changes, or ID format changes.

## ID Control and Concurrent Operations

Do not rely on a "check key does not exist, then write" sequence as the sole safeguard for a shared keyspace when multiple threads or instances write concurrently. Two threads can both observe that the key does not exist and then both write. This is a race condition.

If business logic requires preventing overwrites when a key already exists, check whether the adapter/backend provides an atomic operation equivalent to `put-if-absent`, uniqueness-enforcing insert, or compare-and-set. If not, use a coordination mechanism suited to the application's deployment scope. An in-memory lock in one instance does not protect multiple independent instances.

With a shared keyspace, ID generators must account for all entity types. If each type has its own counter starting at 1, IDs can collide even when each counter functions properly. Type prefixes, UUIDs, or a shared allocator can solve this, chosen based on length, ordering, and coordination requirements.

## Querying and Type Conversion Rules

A repository is normally declared for a single entity type and uses that type's metadata to determine the keyspace and ID property. When multiple types share a keyspace, do not assume every query automatically filters by Java type or that every value in the namespace can be converted to the repository's expected type.

Before sharing a namespace, verify:

1. Does the query engine restrict results by entity type or merely evaluate criteria against values in the keyspace?
2. If a value has a different type, how does conversion or mapping react?
3. Do queried properties exist on all entity types in the namespace?
4. Does any operation scan the entire keyspace and return values of heterogeneous types?
5. Is the repository using the expected keyspace and query mechanism?

If the backend has its own type discriminator or metadata, verify that the adapter uses and preserves it across write, read, update, and migration operations. Do not add a `type` field to values and assume the query engine will automatically understand and filter by it; that filtering must be explicitly implemented in queries or the data access layer.

## Keyspace Lifecycle and Cleanup

A keyspace is often a convenient boundary for managing a data group. When multiple entity types share a keyspace, clearing the entire namespace can affect all of those types. A job intended only to purge old `Product` records can accidentally delete `Customer` records as well if it deletes by keyspace without filtering keys.

Before implementing cleanup jobs, define the deletion scope:

- Deleting a single entity by keyspace and ID pair.
- Deleting keys matching a specific data type's prefix.
- Deleting the entire keyspace.

These three scopes carry different blast radii. When using ID prefixes to distinguish data types, cleanup jobs must handle prefix rules accurately and never assume all keys share the same format if legacy data exists.

When changing a keyspace, have a data migration plan. You may need to read from the old namespace, write to the new namespace, verify counts and contents, and only then stop accessing the old namespace. For data in the Map adapter, restarting the process can lose everything in the map, so it cannot serve as the sole store for a migration process that must preserve data across restarts.

## Safety Testing Before Sharing a Keyspace

A test suite should simulate at least two entity types with both identical and distinct IDs:

| Scenario | What to Verify |
|---|---|
| Product and Customer with same ID, same keyspace | Does overwriting or conflict occur? |
| Product and Customer with same ID, different keyspaces | Do both values coexist independently? |
| Two types in same keyspace with separate ID prefixes | Do read, update, and delete target the right value? |
| Two threads concurrently creating the same ID | Does the adapter enforce atomic protection as required? |
| Repository query on shared keyspace | Do results contain only the right type and matching records? |
| Cleaning up one record type | Does it affect the remaining record type? |
| Renaming keyspace or ID prefix | Can old data be read and migration completed? |

Run these tests against the real adapter/backend with a configuration close to deployment. Testing on an in-process Map can catch basic key collisions, but does not prove distributed uniqueness, durability, or query semantics of another backend.

## Design Checklist

Before allowing multiple entity types to share a keyspace, answer:

1. What concrete access or operational benefit does sharing the namespace provide?
2. Are IDs unique across the entire keyspace or only within each entity type?
3. Does the adapter include the data type in the storage key or a discriminator? Where is the evidence?
4. How do repositories and the query engine handle values of a different type?
5. Can delete and cleanup operations be scoped accurately to the right data type?
6. Is there a mechanism to prevent overwrites when multiple threads create the same key?
7. Does the migration process account for legacy data, the old keyspace, and rollback capability?

Without a clear need to share or without proving the conditions above, separating keyspaces per entity type is usually the more controllable design. When sharing is unavoidable, treat key uniqueness, type filtering, querying, and cleanup as contracts that must be explicitly implemented and tested.

## Conclusion

A keyspace is part of the storage address together with the key. Java class names do not isolate values if multiple entity types share one keyspace. ID collisions can cause overwrites or cause read/delete operations to target the wrong data; even when keys differ, sharing a namespace still affects querying and cleanup. Separating keyspaces by data type is the safe default. When sharing is required, design namespace-wide unique IDs, control queries by type, and test concurrent operations alongside the data lifecycle.
