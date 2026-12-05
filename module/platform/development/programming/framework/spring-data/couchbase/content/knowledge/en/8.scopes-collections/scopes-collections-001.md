# Distinguishing Between the Default Collection and Application-Created Collections in Couchbase

When getting started with **Spring Data Couchbase**, we typically configure a bucket name, declare a `@Document` entity, and persist data via `CouchbaseRepository`. This approach works without specifying a scope or collection. However, when a system has multiple data types or multiple services sharing a bucket, it is essential to clearly distinguish the **default collection** from **application-created collections** to avoid writing data to the wrong place, querying the wrong set of documents, or granting overly broad permissions.

After this lesson, you will be able to:

- Explain the position of the default collection in the bucket–scope–collection hierarchy.
- Determine the actual path of a document when using the Couchbase Java SDK or Spring Data Couchbase.
- Choose the appropriate collection, create indexes, and write SQL++ queries within the right scope.
- Identify considerations regarding permissions, TTL, CAS, and migrating data between collections.

## 1. Understanding the Bucket, Scope, and Collection Hierarchy

In Couchbase, data is organized into three levels:

| Level | Role | Example |
| --- | --- | --- |
| **Bucket** | Top-level storage space; where resources and many storage policies are configured. | `shop` |
| **Scope** | A group of related collections within a bucket. | `_default`, `commerce` |
| **Collection** | A set of documents that an application reads/writes; a document is identified by its key within that collection. | `_default`, `orders`, `customers` |

Example of a bucket serving an e-commerce system:

```text
bucket: shop
├── scope: _default
│   ├── collection: _default     ← default collection of the bucket
│   └── collection: audit        ← application/administrator-created collection
└── scope: commerce              ← application/administrator-created scope
    ├── collection: orders       ← application/administrator-created collection
    └── collection: customers    ← application/administrator-created collection
```

Every bucket has a scope named **`_default`** and a default collection **`_default`** inside that scope. Therefore, the fully qualified name of the default collection in this example is **`shop`.`_default`.`_default`**. The two `_default` components are different: the first is the *scope*, and the second is the *collection*.

**Common misconception:** An application-created collection can still reside in the `_default` scope (for example, `shop._default.audit`). It does **not** become the default collection simply because it resides in the default scope. The default collection is specifically the collection named `_default` inside the `_default` scope.

## 2. Where Do They Differ?

| Criterion | Default Collection | Application-Created Collection |
| --- | --- | --- |
| **How it is created** | Created automatically with the bucket to support traditional bucket access. | Must be explicitly created via the admin UI, CLI, API, or management SDK. |
| **Path** | Always `<bucket>._default._default`. | `<bucket>.<scope>.<collection>` based on design. |
| **Naming** | Uses the reserved name `_default`. | Uses domain names like `orders`, `customers`, `sessions` following Couchbase naming rules. |
| **Access via Java SDK** | `bucket.defaultCollection()`. | `bucket.scope("commerce").collection("orders")`. |
| **Access via Spring Data** | Can be the default target when the application does not declare a separate scope/collection, depending on configuration. | Explicitly declare the target using `@Scope`, `@Collection`, or the corresponding scope/collection selection mechanism for your version. |
| **SQL++ queries** | Queries `bucket._default._default`; may use shorthand bucket name syntax where context allows. | Should use the full path `bucket.scope.collection`. |
| **Indexes** | Indexes are created on the default collection. | Requires appropriate indexes on the **new collection itself**; does not inherit default collection indexes. |
| **Permissions** | Permissions can be granted at the bucket, scope, or collection level depending on roles. | Permissions can be restricted to a specific domain collection. |
| **Practical purpose** | Legacy applications, experimentation, simple starting points. | Separating data domains, services, and explicit operational policies. |

Both types of collections still follow Couchbase's document/key-value model. Storing data in a custom collection **does not automatically enforce a fixed schema on documents**, nor does it turn each collection into an independent bucket with its own dedicated capacity.

## 3. Example: Same Key, Two Different Collections

Suppose the system has a bucket named `shop`. The legacy application writes orders to the default collection; the new version is designed to write to the `commerce.orders` collection.

With the **Couchbase Java SDK**, the two access paths are different:

```java
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

// cluster is a Cluster already connected to Couchbase.
Bucket bucket = cluster.bucket("shop");

Collection legacy = bucket.defaultCollection();
Collection orders = bucket.scope("commerce").collection("orders");

legacy.upsert("order::1001", JsonObject.create()
    .put("status", "legacy")
    .put("customerId", "C001"));

orders.upsert("order::1001", JsonObject.create()
    .put("status", "confirmed")
    .put("customerId", "C001"));
```

Despite having the same key `order::1001`, these are **two independent documents** because a key uniquely identifies a document **only within a single collection**. Calling `legacy.get("order::1001")` and `orders.get("order::1001")` will return content from two different locations.

This example assumes the bucket, scope, and collection already exist and the account has been granted the corresponding permissions. **Calling `bucket.scope(...).collection(...)` only obtains the accessor object; it does not automatically create the scope or collection on the server.**

### Important Consequences

- If an application switches from the default collection to `commerce.orders` without migrating data, reading old keys from the new collection may result in a *document not found* error.
- Writing the same key in two collections does not update the same document, and there is no automatic data synchronization mechanism between them.
- To look up `order::1001`, you must specify **the exact bucket, scope, collection, and key**. Knowing the key alone is not enough.

## 4. Mapping Collections in Spring Data Couchbase

In Spring Data Couchbase, an entity represents a document type, and a repository provides the API to save, retrieve, and query documents. The bucket name is usually configured at the application level, while the scope and collection can be specified at the entity level.

Example of an entity for an application-created collection:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;

    private String customerId;
    private String status;

    // Constructors and getters/setters omitted to focus on mapping.
}
```

The corresponding repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

When an application uses a Spring Data Couchbase version that supports these two annotations and has no location override configuration, operations on `OrderRepository` are routed to `shop.commerce.orders` (assuming the application bucket is `shop`).

Conversely, the following simple entity **does not require a separate domain collection**:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class LegacyOrderDocument {
    @Id
    private String id;
}
```

If the application retains the default scope/collection configuration, this entity uses the `_default` collection in the `_default` scope. You should verify your configuration, Spring Data Couchbase version, and any active collection-selection mechanisms: **you should not infer the storage target solely from the absence of annotations** in a project with customized configuration.

### What the Annotations Do Not Do

`@Scope("commerce")` and `@Collection("orders")` are **storage location mapping** declarations, not commands to create Couchbase resources. Before running the application, operators or the deployment pipeline must create `commerce` and `orders`, grant appropriate permissions, and prepare indexes for queries. Creation can be done via the Couchbase Web Console or the management API/SDK.

Similarly, a reactive repository (`ReactiveCouchbaseRepository`) does not automatically change the storage target: choosing reactive affects asynchronous processing and data streams, while the **scope/collection must still be properly mapped**.

## 5. SQL++ Queries Must Explicitly Specify the Collection

SQL++ (formerly commonly known as N1QL) uses a *keyspace* to determine where to fetch documents. Use backticks to wrap bucket, scope, and collection names when needed, especially if names contain hyphens or characters requiring escaping.

Querying the default collection:

```sql
SELECT META(d).id AS documentId, d.status
FROM `shop`.`_default`.`_default` AS d
WHERE d.customerId = "C001";
```

Querying a domain collection:

```sql
SELECT META(o).id AS documentId, o.status
FROM `shop`.`commerce`.`orders` AS o
WHERE o.customerId = "C001";
```

Both queries have identical filter conditions, yet they **do not read the same set of documents**. For the default collection, some statements/contexts allow a shorthand syntax by specifying only the bucket name `shop` in the `FROM` clause; however, when teaching, reading logs, or troubleshooting errors, using the full path is usually easier to verify.

For conditional queries, you need to create an index on the collection being queried; for example:

```sql
CREATE INDEX ix_orders_customer
ON `shop`.`commerce`.`orders`(customerId);
```

An index on `shop._default._default` **cannot serve as a substitute for** an index on `shop.commerce.orders`. Actual index design must also account for filter conditions, sorting, repository-generated query shapes, and Spring Data's document type discrimination configuration. Direct access via the KV API (`get`, `upsert`) by key does not require secondary SQL++ indexes.

## 6. Benefits and Limitations of Application-Created Collections

### Clear Separation of Data Domains

Instead of putting all `orders`, `customers`, `sessions`, and `audit` into a single collection, you can separate document sets by business domain. This provides clearer naming, reduces confusion when locating data, and makes it easier to organize indexes, access permissions, or document lifecycles per collection.

However, a collection does not automatically guarantee that all documents share the same structure. The application still needs schema conventions, versioning, and data validation where necessary.

### Fine-Grained Permissions

Couchbase supports granting permissions at granularities appropriate for the roles and version in use. For example, an order management service can be granted permissions on `commerce.orders` without being able to access `commerce.customers`. This aligns well with least-privilege access according to each service's responsibilities.

Separating collections **does not automatically create a security boundary**: if an application account still holds overly broad bucket-level roles, that account can still access other collections under its granted privileges.

### TTL and Consistency Policies

Documents in both types of collections can use TTL/expiry and CAS (*Compare-And-Swap*) according to the APIs and capabilities of your Couchbase version. For custom collections, a maximum lifetime (MaxTTL) policy can be configured at the collection level when supported by the system; you should also check inheritance or limit policies at the bucket level.

- **TTL/expiry** controls when a document expires; moving documents between collections does not automatically preserve expiry unless the copy process handles this attribute properly.
- **CAS** is used to detect conflicts when updating a single document; CAS does not merge or link two documents with the same key residing in different collections.
- **Transactions** must be designed using Couchbase/Spring Data transaction features and their supported conditions; merely splitting data into collections does not automatically provide atomicity across multiple operations.

### Operational Limitations to Keep in Mind

Collections within the same bucket still share the underlying infrastructure and most bucket-level resources. A new collection does not inherently have an independent storage quota, cluster resources, replication, or backup schedule like a separate bucket. Choosing between creating a new collection or a new bucket should be based on resource and operational isolation requirements, not solely on data domain names.

## 7. Which Collection Should You Choose for Your Project?

| Scenario | Recommendation |
| --- | --- |
| Learning basic CRUD APIs or running a quick prototype with one document type. | The default collection is sufficient to start, provided you know exactly where the documents are stored. |
| A project has multiple document types with different queries and indexes. | Create separate collections by domain group, such as `commerce.orders` and `commerce.customers`. |
| Multiple services share a bucket but require restricted permissions. | Choose explicit scopes/collections and grant permissions scoped strictly to what is needed. |
| Different expiration rules are needed for session, cart, and order data. | Consider separate collections and verify TTL capabilities/configuration in your Couchbase version. |
| Legacy data already sits in `_default._default` and the architecture is changing. | Plan a verifiable data migration and mapping change; do not just add annotations. |

There is no rule stating "every entity must have its own collection." You can store multiple document types in a single collection if their queries, indexes, permissions, and data lifecycles are similar. Conversely, if clear operational boundaries are needed, separating collections early often makes the design easier to understand.

## 8. Migrating from the Default Collection to a Custom Collection

Suppose `OrderDocument` was previously written to `shop._default._default`, and the team later decides to use `shop.commerce.orders`. A sound rollout sequence could be:

1. **Inventory:** Identify where order documents currently live, their keys, structures, expiry values, and the flows reading/writing them.
2. **Prepare the target:** Create the `commerce` scope and `orders` collection; grant permissions and create indexes to serve queries on the new collection.
3. **Verifiable migration:** Copy or move documents using an appropriate tool/process, preserving keys and critical attributes as needed; verify counts, contents, and consistency.
4. **Update mappings/access paths:** Update `@Scope`, `@Collection`, SDK operations, SQL++ queries, and related configurations; plan how to handle ongoing writes during the transition window.
5. **Verify before cleaning up the source:** Test key-based CRUD, indexed queries, permissions, TTL, and error flows; delete old data only when a rollback plan is in place and you are certain no dependencies remain.

In particular, **changing `@Collection` is not a migration command**. If you switch mappings while migrating data in a live system that continues to receive writes, you must handle synchronization or downtime according to business requirements; otherwise, new and old orders may end up scattered across two collections.

## 9. Common Errors and How to Identify Them

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `get(id)` does not find the document even though the Console shows a document with the same key. | The application is accessing a different collection. | Compare the full `bucket.scope.collection` in the Console against the SDK/mapping. |
| The application cannot access `commerce.orders`. | The scope/collection does not exist yet or account permissions are insufficient. | Check the resources on the server and the granted roles. |
| KV `get` works, but repository/SQL++ queries fail. | No suitable index exists on the target collection, or the generated query requires different conditions/indexes. | Check the SQL++ query, query error message, and indexes on the exact keyspace. |
| New data goes into `orders`, while old data remains in `_default`. | Mapping was changed without migrating existing data. | Check key existence and document counts in both locations. |
| A service can read data from a collection outside its intended scope. | Roles were granted at too broad a level. | Review the bucket/scope/collection permissions of the service account. |

## 10. Knowledge Check

**Scenario 1.** Bucket `shop` has `shop._default._default` and `shop._default.audit`. Which collection is the default collection?

**Answer:** Only `shop._default._default`. `audit` is an application-created collection, even though it resides in the `_default` scope.

**Scenario 2.** Both `shop._default._default` and `shop.commerce.orders` have a document with key `order::1001`. Are they the same document?

**Answer:** No. A key is unique only within each collection; each collection holds an independent document.

**Scenario 3.** Does adding `@Scope("commerce")` and `@Collection("orders")` to an entity automatically create the collection and migrate old data?

**Answer:** No. You must create the resources in Couchbase and perform data migration through a separate process.

**Scenario 4.** An index on `customerId` already exists on the default collection. Will querying `commerce.orders` by `customerId` automatically use that index?

**Answer:** No. Indexes are bound to the collection on which they are created. An appropriate index on `commerce.orders` is required if the query needs one.

## Key Takeaways

The **default collection** is `<bucket>._default._default`, convenient for simple usage and legacy application compatibility. An **application-created collection** is a set of documents with an explicitly chosen name and location, helping organize data, indexes, permissions, and operational policies by domain. In Spring Data Couchbase, the most important thing is to verify **which collection** an entity/repository is actually operating on, because the same key in two collections represents two different documents.
