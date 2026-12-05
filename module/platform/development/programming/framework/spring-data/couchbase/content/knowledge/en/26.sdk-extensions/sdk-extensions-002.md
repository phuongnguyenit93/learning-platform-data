# Sharing the Spring-Managed Cluster, Bucket, and Collection

In a **Spring Data Couchbase** application, the Repository layer and `CouchbaseTemplate` typically already use a connection to Couchbase Server configured by Spring. When you need to call the **Couchbase Java SDK directly**—for example, `lookupIn`, `mutateIn`, a specialized KV option, or a SQL++ query with a custom result shape—you should **reuse the managed connection infrastructure** rather than creating a new `Cluster.connect(...)` for each operation.

The key point is not merely saving connections. Proper sharing gives the application a single, consistent source of configuration for **cluster endpoints, authentication, TLS, timeouts, SDK environment, observability, and resource lifecycle**. However, sharing the same `Cluster` **does not automatically guarantee** that Repository and SDK paths access the same bucket/scope/collection, apply the same entity mapping, TTL, CAS, scan consistency, or participate in the same transaction.

This lesson belongs to the **Extending with the SDK** chapter of the **SPRING_DATA_COUCHBASE** module: building a Couchbase data access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++, while designing buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs for performance, consistency, and operability.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish the roles and lifecycles of `Cluster`, `Bucket`, `Scope`, and `Collection` in the Couchbase Java SDK.
2. Obtain the `Cluster` managed by Spring Boot/Spring Data via dependency injection (DI) without reconnecting manually.
3. Obtain the right SDK `Bucket`, `Scope`, and `Collection` and reuse their handles inside adapters.
4. Understand the mapping between Spring Data entity `@Scope`/`@Collection` annotations and the SDK's `bucket.scope(...).collection(...)`.
5. Register an SDK `Collection` bean with an explicit name/`@Qualifier` to avoid confusion with the `@Collection` annotation.
6. Use the same connection infrastructure for SDK KV, sub-document, and SQL++ operations without losing tenant, schema, TTL, or CAS guarantees.
7. Use reactive APIs from the managed `Cluster` without creating extra `Cluster` instances or blocking the event loop.
8. Recognize when an application genuinely has multiple clusters or multiple buckets and must route intentionally.
9. Write integration tests verifying that Repository, Template, and SDK paths operate on the exact same data.
10. Configure lifecycle, health/readiness, permissions, errors, timeouts, and monitoring clearly.

> **Practical Rule:** Inject **one application-managed `Cluster`**; obtain `Bucket`/`Scope`/`Collection` handles from it for the configured keyspace; keep those handles in the adapter layer. **Never call `Cluster.connect(...)` per request** and **never call `disconnect()` inside business methods**.

## 2. The Four Couchbase SDK Object Layers

Suppose data lives at the following keyspace:

~~~text
Cluster:   couchbase.example.internal
Bucket:    shop
Scope:     crm
Collection:customers
Document:  customer::42
~~~

Diagram:

~~~text
Spring ApplicationContext
      |
      | manages lifecycle
      v
Couchbase Java SDK Cluster
      |
      +---- bucket("shop") ------> Bucket
                 |
                 +---- scope("crm") --------> Scope
                             |
                             +---- collection("customers") -> Collection
                                             |
                                             +---- get("customer::42")
                                             +---- lookupIn(...)
                                             +---- mutateIn(...)
~~~

| Object | What Does It Represent? | How Should It Be Used? |
| --- | --- | --- |
| `Cluster` | SDK entry point to a configured Couchbase deployment/cluster | A single long-lived, Spring-managed object in single-deployment setups |
| `Bucket` | Logical bucket and operation handle for that bucket | Obtained from `cluster.bucket(name)`, can be retained for reuse |
| `Scope` | Namespace within a bucket | Obtained from `bucket.scope(name)` |
| `Collection` | Document namespace within a scope; executes KV operations | Obtained from `scope.collection(name)`, can be injected or held in an adapter |

These handles are API objects for **addressing and accessing resources**, not "a new TCP connection per Collection." The Couchbase SDK manages underlying network connections and resources according to the SDK environment configuration.

**Never call `close()`/`disconnect()` arbitrarily on handles per request.** In this architecture, Spring is responsible for closing `Cluster` at application shutdown. Exact lifecycle/cleanup details depend on how the bean is created and the corresponding SDK configuration.

### SDK `Collection` Differs from the `@Collection` Annotation

Two names are very easy to confuse:

~~~java
// Spring Data Couchbase annotation, used on entities:
org.springframework.data.couchbase.core.mapping.Collection

// Couchbase Java SDK KV handle:
com.couchbase.client.java.Collection
~~~

If you use both in the same Java file, import one and **use the fully qualified name** for the other; Java does not support import aliases. Meanwhile, `java.util.Collection` is a Java data-structure interface unrelated to Couchbase keyspaces.

## 3. Paths for Repository, Template, and SDK

A typical application has three access branches:

~~~text
                 HTTP / Service / Job
                          |
                  Application service
                          |
        +-----------------+-----------------+
        |                 |                 |
   Repository        CouchbaseTemplate    SDK adapter
        |                 |                 |
        +----- Spring Data mapping ---------+
        |                                   |
        +---------- SDK infrastructure -----+
                                            |
                                   Spring-managed Cluster
                                            |
                                   Bucket/Scope/Collection
                                            |
                                       Couchbase Server
~~~

Repository and `CouchbaseTemplate` use configured Spring Data mapping and client infrastructure. The SDK adapter invokes lower-level operations that the abstraction cannot express sufficiently well.

**Do not interpret the diagram as meaning every method has identical internal handling.** Repository may use KV or SQL++ depending on the operation; Template also has multiple access paths. Spring Data configuration wires client factories, converters, mapping contexts, and other components depending on the version.

The key guarantee is **never accidentally spinning up a second deployment client** when the application already has a Spring-managed `Cluster`.

## 4. Why Is One Long-Lived `Cluster` Better Than Opening a New One?

An anti-pattern:

~~~java
public String findName(String id) {
    Cluster temporary = Cluster.connect(
            "couchbase://server",
            "user",
            "password");
    try {
        return temporary
                .bucket("shop")
                .scope("crm")
                .collection("customers")
                .get(id)
                .contentAsObject()
                .getString("display_name");
    } finally {
        temporary.disconnect();
    }
}
~~~

This snippet illustrates **what not to do**. Opening and closing a new client environment/connection on every request can cause:

- Repeated connection, initialization, and cluster discovery overhead.
- Higher thread/socket/heap consumption and extra pressure on the cluster.
- Difficulty keeping TLS, credentials, timeouts, tracing, and retries consistent.
- Poor control over readiness/health and connection failure handling.
- Risk of closing resources before async operations finish if lifecycle handling is flawed.
- Failing to leverage the infrastructure already used by Spring Data Repository/Template.

Even if an SDK method only runs `get(id)`, that is **no reason** to create a new `Cluster`. The goal is reusing the **application's** cluster, not opening short-lived connections and hoping the SDK optimizes them away.

## 5. Spring Boot Configures a Single Connection Source

In Spring Boot versions using Couchbase auto-configuration, a typical configuration looks like this:

~~~yaml
spring:
  couchbase:
    connection-string: ${COUCHBASE_CONNECTION_STRING}
    username: ${COUCHBASE_USERNAME}
    password: ${COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: ${COUCHBASE_BUCKET_NAME}

app:
  couchbase:
    crm-scope: crm
    customers-collection: customers
~~~

Example environment variables:

~~~text
COUCHBASE_CONNECTION_STRING=couchbases://couchbase.example.internal
COUCHBASE_USERNAME=app-customer-service
COUCHBASE_PASSWORD=<secret loaded by deployment>
COUCHBASE_BUCKET_NAME=shop
~~~

`couchbases://` is the TLS connection form commonly used with properly configured TLS clusters. In local development, the endpoint may differ; never hard-code real passwords in source control.

Here:

- `spring.couchbase.*` holds **connection configuration**.
- `spring.data.couchbase.bucket-name` selects the bucket Spring Data uses under standard Boot configuration.
- `app.couchbase.crm-scope` and `customers-collection` are **application-defined business settings** so adapters do not scatter literal strings everywhere.

**Version note:** property names, how auto-configuration interacts with `AbstractCouchbaseConfiguration`, bean initialization order, and `ClusterEnvironment` customization must be checked against the **Spring Boot/Spring Data Couchbase** versions pinned in your project. The setup above is one typical example, not a guarantee that every project uses the exact same auto-configuration.

### What If Auto-Configuration Is Not Used?

An application may configure Spring Data Couchbase manually via `AbstractCouchbaseConfiguration` or custom configuration. In that case, **reuse the Cluster bean owned by that configuration** or expose the appropriate bean explicitly. Do not accidentally let Boot create one `Cluster` while also calling `Cluster.connect(...)` again in another `@Configuration`.

## 6. Simplest Approach: Constructor-Inject `Cluster`

An SDK adapter can accept the existing `Cluster`:

~~~java
import com.couchbase.client.java.Cluster;
import org.springframework.stereotype.Component;

@Component
public final class CustomerSdkGateway {

    private final com.couchbase.client.java.Collection customers;

    public CustomerSdkGateway(Cluster cluster) {
        this.customers = cluster
                .bucket("shop")
                .scope("crm")
                .collection("customers");
    }

    public String readDisplayName(String id) {
        return customers.get(id)
                .contentAsObject()
                .getString("display_name");
    }
}
~~~

Intentional design choices in this example:

1. The constructor receives `Cluster` from Spring DI; it does **not** call `Cluster.connect(...)`.
2. The `Collection` handle is resolved **once** when the adapter is constructed and stored in a `final` field.
3. Each method only executes KV operations without managing cluster-wide lifecycle.
4. The SDK reads `"display_name"` using the **stored JSON field name**, without automatically applying `@Field` converters.
5. Reading data by key requires tenant/authorization checks on the call path; this example only demonstrates wiring.
6. The adapter does not call `cluster.disconnect()`, because `Cluster` may be shared with Repository/Template.

**Prerequisite:** the `ApplicationContext` must contain a compatible `Cluster` bean. If one does not exist, fix the **application configuration centrally** rather than opening connections inside every adapter's constructor.

## 7. Do Not Hard-Code Keyspaces Across Many Classes

The previous example wrote `"shop"`, `"crm"`, and `"customers"` inline for readability. In real projects, keep keyspace names in configuration.

~~~java
import com.couchbase.client.java.Cluster;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public final class CustomerSdkGateway {

    private final com.couchbase.client.java.Collection customers;

    public CustomerSdkGateway(
            Cluster cluster,
            @Value("${spring.data.couchbase.bucket-name}")
            String bucketName,
            @Value("${app.couchbase.crm-scope}")
            String scopeName,
            @Value("${app.couchbase.customers-collection}")
            String collectionName) {

        this.customers = cluster.bucket(bucketName)
                .scope(scopeName)
                .collection(collectionName);
    }
}
~~~

These names come from **trusted application configuration**, not user-supplied query parameters. An application property may also differ from Spring Boot's property names if the project uses manual configuration; in that case, use a dedicated configuration bean as the shared source.

### When an Application Has Multiple Collections

Avoid copy-pasting literals across ten adapters:

~~~text
CUSTOMERS: shop.crm.customers
ORDERS:    shop.sales.orders
SESSIONS:  shop.auth.sessions
~~~

Extract a component/router with **explicitly registered keyspaces** and methods like `customers()`, `orders()`, rather than `collection(request.getParameter("collection"))`.

## 8. Registering an SDK `Collection` as a Spring Bean

If multiple services need the same collection, you can declare the bean once:

~~~java
import com.couchbase.client.java.Cluster;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CouchbaseSdkHandlesConfiguration {

    @Bean("customersSdkCollection")
    public com.couchbase.client.java.Collection customersSdkCollection(
            Cluster cluster,
            @Value("${spring.data.couchbase.bucket-name}")
            String bucketName,
            @Value("${app.couchbase.crm-scope}")
            String scopeName,
            @Value("${app.couchbase.customers-collection}")
            String collectionName) {

        return cluster.bucket(bucketName)
                .scope(scopeName)
                .collection(collectionName);
    }
}
~~~

Inject by name to prevent ambiguity:

~~~java
import com.couchbase.client.java.Collection;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
public final class CustomerProfileSdkAdapter {

    private final Collection customers;

    public CustomerProfileSdkAdapter(
            @Qualifier("customersSdkCollection")
            Collection customers) {
        this.customers = customers;
    }

    // Use customers.get(...), customers.lookupIn(...), ...
}
~~~

### Should Every Handle Be Registered as a Bean?

**Not necessarily.** Keeping `Collection` inside the constructor of **a single adapter** is also completely reasonable. Separate beans are helpful when multiple components need the same handle or when you want explicit naming and easier DI testing.

The essential principles are:

- `Cluster` is managed consistently.
- Keyspaces are configured explicitly.
- Handles are reused safely.
- Controllers/business code never pick arbitrary collection names.
- Shared beans never accidentally call `disconnect()`.

If multiple beans of type `Collection` exist, use `@Qualifier` or dedicated typed interfaces instead of relying on ambiguous type-based injection.

## 9. Entity `@Scope`/`@Collection` Must Match the SDK Path

Spring Data Couchbase can define an entity like:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
@Scope("crm")
@Collection("customers")
public class Customer {

    @Id
    private String id;

    @Version
    private Long version;

    @Field("display_name")
    private String displayName;

    private String tenantId;

    // Appropriate constructor and accessors.
}
~~~

Corresponding SDK code:

~~~java
com.couchbase.client.java.Collection sdkCollection =
        cluster.bucket("shop")
                .scope("crm")
                .collection("customers");
~~~

The `@Scope("crm")` and `@Collection("customers")` annotations **do not make the SDK choose that path automatically**. The SDK takes explicit strings from your calls.

If an SDK adapter accidentally calls:

~~~java
cluster.bucket("shop").defaultCollection();
~~~

it accesses the **default collection**, not `shop.crm.customers`. Even if both collections contain a document with key `customer::42`, those are **two distinct documents in two different keyspaces**.

### Three-Dimensional Verification

| Component | Spring Data | Java SDK |
| --- | --- | --- |
| Bucket | `spring.data.couchbase.bucket-name` or custom config | `cluster.bucket("shop")` |
| Scope | `@Scope("crm")` or mapping default | `bucket.scope("crm")` |
| Collection | `@Collection("customers")` or mapping default | `scope.collection("customers")` |

Do not check only the bucket name. Verify the entire **bucket + scope + collection** tuple.

## 10. When an Entity Uses the Default Scope/Collection

Couchbase has the concept of a default scope and default collection. You can access it via:

~~~java
com.couchbase.client.java.Collection defaults =
        cluster.bucket("shop").defaultCollection();
~~~

When an entity specifies `@Scope`/`@Collection` annotations, the SDK path must match those annotations.

Common pitfalls:

- The entity omits `@Scope`, yet the SDK adapter calls `scope("crm")`.
- The entity specifies `@Collection("customers")`, yet the adapter calls `defaultCollection()`.
- Dev and staging environments have different namespace layouts, hiding the bug until deployment.
- Tests only verify that `findById` succeeds on Repository without verifying the SDK reads the exact same document.

Put the **keyspace contract** in configuration and integration tests rather than guessing from Java class names.

## 11. Same Cluster Does Not Mean Same Entity Mapping

Spring Data can apply:

- `@Id`: identifies the document key.
- `@Field("...")`: maps Java field names ↔ JSON field names.
- `@Version`: maps optimistic locking to the CAS mechanism.
- Type discriminators and converter metadata.
- Custom conversions for `Instant`, enums, or other domain types.
- Configured auditing/lifecycle callbacks.
- Expiry/TTL depending on entity and operation.

SDK `Collection.get(...)` can return raw JSON bodies:

~~~java
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.json.JsonObject;

GetResult result = customers.get("customer::42");
JsonObject body = result.contentAsObject();

String displayName = body.getString("display_name");
long cas = result.cas();
~~~

`body.getString("display_name")` reads the **stored** field. It does not automatically know about a Java property named `displayName` or converter rules.

Wrong:

~~~java
// Wrong if stored JSON uses "display_name", not "displayName".
String name = body.getString("displayName");
~~~

More importantly, an SDK JSON `upsert` does not automatically invoke Spring Data's conversion, auditing, or type-mapping pipeline. If an SDK adapter writes documents into the same collection as a Repository, it must preserve the **document contract** expected by all other readers and writers.

## 12. Never Treat Raw KV Results as Converter-Built Entities

Suppose the SDK reads:

~~~json
{
  "tenantId": "tenant-01",
  "display_name": "Minh",
  "_class": "com.example.Customer"
}
~~~

The data above only illustrates type metadata; exact field names, values, and discriminator rules depend on the actual converter and configuration. Do not hard-code `_class` if the project uses another convention or does not store that field.

If you construct:

~~~java
Customer customer = new Customer();
// Manually assign a few fields from JsonObject.
~~~

and then call `repository.save(customer)`, the object lacks required fields and the proper version/CAS. The result can be data overwrites, lost updates, or documents that no longer conform to the mapping.

Better options:

1. If the operation is standard entity CRUD, use Repository/Template so the converter runs.
2. If you only need a small read model, create an explicit DTO and never call `save` on it.
3. If you need an SDK mutation on one path, use `mutateIn` with the exact JSON path and CAS when business logic requires it.
4. If you must write raw documents via the SDK, enforce a **schema contract** and cross-path integration tests.
5. If you genuinely need the converter on a specialized SDK flow, use Spring Data's version-verified conversion API; do not reimplement conversion ad hoc.

**Same connection does not mean same mapping.** This is the single most important distinction when extending with the SDK.

## 13. SDK KV Example: Reading the Same Document Saved by Repository

Suppose Repository just saved a `Customer` with key `customer::42` into `shop.crm.customers`.

The SDK adapter reads:

~~~java
public record DisplayNameSnapshot(
        String displayName,
        long cas) {}

public DisplayNameSnapshot readById(String documentId) {
    GetResult result = customers.get(documentId);
    return new DisplayNameSnapshot(
            result.contentAsObject().getString("display_name"),
            result.cas());
}
~~~

`GetResult.cas()` is the document's CAS at the time of that KV read. It is not a JSON field and not a collection-wide sorting timestamp.

If a business method uses `@Version` in Spring Data to save the entity, an SDK mutation that changes CAS can cause a `save` carrying an old version to be rejected; that is the intended behavior when optimistic locking is properly configured.

### Note: KV Authorization Is Still Required

The read snippet only illustrates the API. Knowing `documentId` **does not mean** the user is permitted to view the document. The service must extract the tenant/user from the authenticated context and verify authorization before returning data. If a multi-tenant app shares a collection, verify `tenantId` in the body or an equivalent authorization mechanism rather than trusting a client-supplied ID prefix.

## 14. Sharing `Collection` for Sub-Document Operations

If the requirement is only to change the display name, the SDK can update that single path:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.MutateInSpec;
import java.util.List;
import static com.couchbase.client.java.kv.MutateInOptions.mutateInOptions;

public void changeDisplayName(
        Collection customers,
        String id,
        String newName,
        long expectedCas) {

    customers.mutateIn(
            id,
            List.of(MutateInSpec.replace(
                    "display_name", newName)),
            mutateInOptions().cas(expectedCas));
}
~~~

Here:

- `"display_name"` is the actual JSON field created by Spring Data mapping.
- `replace` requires the path to already exist. If the business allows creating a missing field, intentionally choose `upsert`.
- `expectedCas` must come from a **real read** of the same document, never fabricated on the client.
- CAS mismatch is mapped to a conflict/merge error per business rules, not blindly retried to force an overwrite.
- `mutateIn` updates a single document with sub-document atomic mutation semantics, not a multi-document transaction.
- An SDK operation does not automatically run Spring Data auditing callbacks; if the business requires updating `updatedAt`, include it in the mutation or design the update flow deliberately.

### Same Cluster Does Not Create a Shared Transaction

An SDK `mutateIn` called outside a transaction context does not automatically join a Spring transaction merely because it shares the same `Cluster`. If you need multi-document transactions, inspect Spring Data's transaction integration for your version and the SDK transaction API, ensuring **all operations belonging to the transaction run through the appropriate context**. Do not mix out-of-context operations and expect unified atomic rollback.

## 15. TTL/Expiry: The Same Handle Can Still Write Different Policies

TTL is a document lifecycle policy, not merely a JSON field.

Example:

~~~java
import com.couchbase.client.java.json.JsonObject;
import java.time.Duration;
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

customers.insert(
        "customer-session::123",
        JsonObject.create().put("kind", "session"),
        insertOptions().expiry(Duration.ofMinutes(15)));
~~~

This is an SDK operation setting per-request expiry. It **does not automatically inherit** expiry annotations from another Spring Data entity, even on the same SDK `Collection`.

When running Repository/Template and SDK side by side, clarify:

- Is lifetime governed by the entity, operation, or bucket/collection `maxTTL`?
- On replace/upsert, is expiry reset or preserved under the specific SDK and option semantics?
- Is the preserve-expiry option used when needed?
- Are expired documents allowed to disappear between two read/pagination requests?
- Do both write paths share the same meaning of "expires 15 minutes from when"?

**Do not guess TTL rules.** Run integration tests against the exact SDK/Server versions and exact mutation methods used in your project.

## 16. Durability, Consistency, and Request Options Can Still Differ

One shared `Cluster` can serve requests with different options:

~~~java
import com.couchbase.client.java.durability.DurabilityLevel;
import com.couchbase.client.java.json.JsonObject;

import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;

customers.upsert(
        "audit::event-123",
        JsonObject.create().put("action", "CREATED"),
        upsertOptions().durability(DurabilityLevel.MAJORITY));
~~~

Even though Repository uses the same `Cluster`, an SDK mutation with `MAJORITY` **does not cause** other Repository mutations to automatically require that durability level.

Similarly, with SQL++:

~~~java
import com.couchbase.client.java.query.QueryScanConsistency;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

cluster.query(
        statement,
        queryOptions()
            .parameters(parameters)
            .scanConsistency(QueryScanConsistency.REQUEST_PLUS));
~~~

`REQUEST_PLUS` applies to index freshness for **this query**, and does not automatically apply to every Repository query or other SDK queries.

| Aspect | What Does Sharing Cluster Provide? | What Must Still Be Configured or Verified? |
| --- | --- | --- |
| Endpoint/TLS/credentials | Same Spring-created client config | RBAC scope and security policy |
| SDK network/runtime | Reused SDK environment/connections | Timeouts and request concurrency |
| KV mutation | Correct handle/keyspace and SDK instance | CAS, expiry, durability, idempotency |
| SQL++ | Same client/Query Service endpoint | Predicates, indexes, query options, scan consistency |
| Repository mapping | Repository/Template keep converters | Raw SDK does not run converters automatically |
| Transactions | Shared client used to issue operations | Dedicated transaction context and semantics |
| Reactive | Reactive SDK path from the same Cluster | Non-blocking execution, data limits, and backpressure |

## 17. SQL++ Shares the Cluster but Still Must Specify Keyspace

Example custom SQL++ returning a DTO:

~~~java
public record CustomerCard(String id, String displayName) {}
~~~

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import java.util.List;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public List<CustomerCard> findActiveCustomerCards(
        Cluster cluster,
        String tenantId,
        int limit) {

    if (tenantId == null || tenantId.isBlank()) {
        throw new IllegalArgumentException("Tenant is required");
    }
    if (limit < 1 || limit > 100) {
        throw new IllegalArgumentException("Invalid limit");
    }

    String sql = """
        SELECT META(c).id AS id,
               c.display_name AS displayName
        FROM `shop`.`crm`.`customers` AS c
        WHERE c.tenantId = $tenantId
          AND c.active = TRUE
        ORDER BY c.display_name ASC, META(c).id ASC
        LIMIT $limit
        """;

    JsonObject parameters = JsonObject.create()
            .put("tenantId", tenantId)
            .put("limit", limit);

    QueryResult result = cluster.query(
            sql,
            queryOptions().parameters(parameters));

    return result.rowsAsObject().stream()
            .map(row -> new CustomerCard(
                    row.getString("id"),
                    row.getString("displayName")))
            .toList();
}
~~~

Here:

- `Cluster.query(...)` is a SQL++ query via the Query Service, not a KV get.
- The keyspace name is **fully qualified**: bucket.scope.collection. If using a query context or `scope.query(...)` on an appropriate SDK path, verify the effective context.
- `META(c).id` retrieves the document key; it differs from `c.id` if the body has no `id` field.
- The JSON name `display_name` is the stored field produced by Spring Data mapping.
- `$tenantId` and `$limit` are named parameters for **values**, not for keyspace syntax.
- The DTO is a read model; never pass an object missing fields/CAS to `repository.save(...)`.
- Sharing `Cluster` **does not eliminate SQL++ index requirements**; verify the plan with `EXPLAIN`/profiling.

### Pitfall: Holding a Collection Handle Does Not Set Query Context

An SDK `com.couchbase.client.java.Collection` serves KV operations. It does not make `Cluster.query("SELECT ...")` automatically know to query from that collection handle. SQL++ statements must include a full `FROM` keyspace or an appropriate query context for the chosen API.

## 18. Same Infrastructure, Two Different Types of Consistency

Suppose Repository saves a new `Customer`. Immediately afterward:

~~~java
Customer saved = repository.save(customer);

// SDK KV get by key:
GetResult direct = customersSdkCollection.get(saved.getId());

// SDK SQL++ query by filter:
QueryResult result = cluster.query(sql, queryOptions());
~~~

This is an illustrative flow; the class needs the corresponding accessors and configured beans.

- KV get uses the document key and does not search via secondary indexes.
- A SQL++ `WHERE` query typically uses an index; the index may lag behind if the query does not wait for updates.
- The SDK can specify `QueryScanConsistency.REQUEST_PLUS` for queries that must reflect completed mutations under Couchbase semantics.
- Spring Data Repository/Template may have their own consistency settings for corresponding queries.

**Same Cluster does not mean the same snapshot.** Two independent requests can observe different data due to timing, mutations, or index consistency. `REQUEST_PLUS` does not create a cross-request snapshot, and CAS is not a cluster-wide version watermark.

## 19. Reactive: Derived from the Spring-Injected `Cluster`

If a service uses WebFlux, you can obtain the reactive SDK path from the same managed `Cluster`:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ReactiveCluster;
import org.springframework.stereotype.Component;

@Component
public final class ReactiveCustomerSdkGateway {

    private final ReactiveCluster reactiveCluster;

    public ReactiveCustomerSdkGateway(Cluster cluster) {
        this.reactiveCluster = cluster.reactive();
    }

    public reactor.core.publisher.Mono<String> findDisplayName(
            String id) {

        return reactiveCluster
                .bucket("shop")
                .scope("crm")
                .collection("customers")
                .get(id)
                .map(result ->
                        result.contentAsObject()
                                .getString("display_name"));
    }
}
~~~

`cluster.reactive()` provides a reactive API view over the same SDK infrastructure in supporting SDK versions. This **does not** require creating an extra `Cluster` or connection.

You can optimize the code by retaining a `ReactiveCollection` handle in the constructor if the SDK API version provides the appropriate handle. The example above prioritizes showing the relationship with the Spring-managed `Cluster`.

### Never Block in Reactive Requests

Wrong:

~~~java
// Do not call blocking get on the WebFlux event loop.
return Mono.just(customersSdkCollection.get(id)
        .contentAsObject()
        .getString("display_name"));
~~~

`Mono.just(...)` evaluates its argument **eagerly when constructing the publisher**, so the `get` call is still blocking. `Mono.fromCallable(...)` also does not magically turn a blocking SDK call into a non-blocking one; if you must temporarily bridge synchronous code, choose an explicit scheduler and consider replacing it with the reactive SDK.

The right approach is calling the reactive SDK API/`ReactiveCouchbaseTemplate` and returning the publisher to WebFlux without calling `block()` on the event loop.

### Backpressure Does Not Replace SQL++ LIMIT

A `Flux` does not automatically ensure Couchbase scans only a few documents. `Flux.take(20)` or `limitRate(20)` is not equivalent to a server-side SQL++ `LIMIT 20`. If a query needs a bound, push `WHERE/ORDER BY/LIMIT` into SQL++ and inspect `EXPLAIN`.

## 20. Multiple Clusters: Be Explicit Instead of Silently Duplicating

Some systems legitimately connect to multiple Couchbase deployments: for example, an operational cluster, an analytics cluster, or during a migration.

In those situations, **do not** force a rule like "only one Cluster for all purposes." Instead:

1. Give each `Cluster` a clear **purpose, lifecycle, and owner**.
2. Name beans explicitly and inject with `@Qualifier`.
3. Configure Repositories/Templates against the intended cluster.
4. Ensure each SDK adapter injects the matching bean.
5. Never dynamically create a new `Cluster` per request as a routing shortcut.
6. Never mix data or transactions across two clusters unless the contract supports it.
7. Monitor timeouts, permissions, and shutdown independently for each connection manager.

Structural example:

~~~java
@Component
public final class CustomerSdkGateway {

    private final Cluster customerCluster;

    public CustomerSdkGateway(
            @Qualifier("customerCluster")
            Cluster customerCluster) {
        this.customerCluster = customerCluster;
    }
}
~~~

The example above **assumes** the application already registered a bean named `customerCluster`. Do not copy it and expect Boot to auto-create a bean with that name. Multi-cluster setups must be designed consistently for both Spring Data and the SDK, not just in this constructor.

## 21. Multiple Buckets in the Same Cluster Do Not Require Multiple Clusters

A single Couchbase deployment can hold `shop` and `analytics`:

~~~java
var customers = cluster.bucket("shop")
        .scope("crm")
        .collection("customers");

var aggregates = cluster.bucket("analytics")
        .scope("reports")
        .collection("daily_totals");
~~~

These are two collection handles on the same `Cluster`; you do not call `Cluster.connect(...)` twice. However:

- The `Cluster` credentials must have appropriate RBAC privileges for both keyspaces.
- Verify whether a single service **should** have access to both buckets; least privilege remains preferable.
- A Spring Data Repository for an entity may default to one bucket; do not assume changing `@Scope`/`@Collection` lets you switch buckets arbitrarily.
- The SDK adapter must use the right collection handle and data contract.
- Cross-bucket SQL++ and transactions have version-specific limits and semantics; do not infer them merely from sharing the `Cluster`.

Splitting buckets/scopes/collections by domain is a data and permission decision, not a reason to spawn a separate network client per collection.

## 22. Multi-Tenancy: Avoid Keyspace Injection

There are two common models:

1. Multiple tenants share a collection and are separated by `tenantId` in documents and queries.
2. Tenants are isolated by collection/scope/bucket under controlled system conventions.

In either case, never accept directly:

~~~http
GET /customers?bucket=anyBucket&scope=anyScope&collection=anyCollection
~~~

and then invoke:

~~~java
cluster.bucket(requestBucket)
       .scope(requestScope)
       .collection(requestCollection);
~~~

If clients control keyspace names without authorization checks and allowlists, they can cross intended resource boundaries or point the system at the wrong dataset.

Better design:

- Extract the tenant from a trusted principal/authorization context.
- Map tenant → configured/allowlisted keyspace.
- Enforce RBAC and application-level authorization, not just document key naming.
- Define dedicated per-tenant collections if the architecture requires them.
- Never interpolate arbitrary user-supplied keyspace or SQL++ field names into statements.
- Enforce the same tenant/filter across data queries, counts, aggregations, cursors, and KV operations.

**Sharing `Cluster` does not grant business authorization.** The SDK only knows the service credentials; if the service has permission to read multiple tenants, the application itself must enforce authorization on every request.

## 23. Lifecycle: Who Is Allowed to Close `Cluster`?

If `Cluster` is auto-configured by Spring Boot, the application context owns it. When the application shuts down, Spring and auto-configuration perform cleanup according to the version's bean lifecycle.

**Never** do this:

~~~java
public CustomerCard readThenClose(String id) {
    try {
        return readCustomer(id);
    } finally {
        cluster.disconnect(); // WRONG: closes the shared Cluster.
    }
}
~~~

As a consequence, Repository, Template, and other SDK adapters can no longer use the closed infrastructure.

### If Configuring `Cluster` Manually

Only when **intentionally not using** an auto-configured `Cluster` and managing lifecycle yourself should you define a single bean with a destroy method:

~~~java
import com.couchbase.client.java.Cluster;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ManualCouchbaseSdkConfiguration {

    @Bean(destroyMethod = "disconnect")
    Cluster cluster(CouchbaseConnectionSettings settings) {
        return Cluster.connect(
                settings.connectionString(),
                settings.username(),
                settings.password());
    }
}
~~~

`CouchbaseConnectionSettings` is an **illustrative application configuration type** that must be defined and bound to secrets appropriately if you use this pattern. This snippet **should not be added** to a project where Spring Boot/Spring Data already creates `Cluster`, as it can cause bean ambiguity or two independent connections.

With auto-configuration, prefer injecting the existing bean; with a manual bean, integrate it properly with Spring Data's client factory and mapping configuration rather than assuming Repositories will automatically pick up an isolated `Cluster` bean.

## 24. Startup, Readiness, and Health Checks

The Couchbase Java SDK performs discovery and connection steps that may occur asynchronously depending on the environment. Getting a handle from `cluster.bucket("shop")` **does not prove** the cluster and all services/indexes are ready.

Operational options:

- Check readiness at startup when required—for instance, the SDK provides `waitUntilReady(...)` APIs on relevant objects.
- Use health indicators/Actuator when configured in the application.
- Distinguish readiness from liveness: a transient disconnect need not repeatedly kill the process.
- If SQL++ is a critical dependency, verify Query Service/indexes and permissions as well rather than only pinging KV.
- Never run heavy health queries on every HTTP request.
- Do not assume successfully creating a collection handle guarantees the collection exists and the user has permissions.

Conceptual startup check example:

~~~java
// Illustrative readiness option; call at startup when actually needed,
// do not call on every document GET.
cluster.bucket("shop")
       .waitUntilReady(Duration.ofSeconds(10));
~~~

Here `Duration` is `java.time.Duration`. Selecting timeouts, service readiness criteria, retries, and slow-cluster startup behavior belongs to deployment policy; verify exact APIs and semantics on your actual Java SDK version.

## 25. One Application, Multiple Writers: Schema Consistency and Ownership

A system might write the same document via:

- Spring Data Repository `save(...)`.
- `CouchbaseTemplate.upsertById(...)`.
- SDK `collection.upsert(...)`.
- SDK `collection.mutateIn(...)`.
- An external job or service outside the application.

Even on the same cluster and collection, these paths can diverge on:

| Aspect | Risk When Mixing Paths |
| --- | --- |
| JSON field naming | `display_name` from `@Field` vs. raw SDK writing `displayName` |
| Type metadata | Raw SDK does not automatically add Spring Data's discriminator |
| CAS | Repository uses `@Version` while SDK replace skips the condition |
| TTL | Different write paths reset or preserve expiry differently |
| Auditing | Spring callbacks only fire on certain paths |
| Durability | One path uses `MAJORITY`, another uses default |
| Consistency | Queries on different paths use different scan consistencies |
| Authorization | SDK KV lookup by ID skips tenant checks |
| Error mapping | CAS conflicts, timeouts, and path-not-found handled inconsistently |

The solution is defining an explicit **document contract** and **write invariants**. Whenever possible, route normal entity mutations through Repository/Template; use the SDK only where truly needed, backed by cross-path integration tests.

## 26. Integration Test 1: Repository Writes, SDK Reads

A focused test must verify **the exact same keyspace and mapping**:

~~~java
@SpringBootTest
class SharedCouchbaseWiringIT {

    @Autowired
    CustomerRepository repository;

    @Autowired
    @Qualifier("customersSdkCollection")
    com.couchbase.client.java.Collection sdkCollection;

    @Test
    void repositoryWriteIsVisibleThroughSdk() {
        Customer customer = new Customer(/* valid test data */);
        customer.setId("test::customer::42");
        customer.setDisplayName("Minh");
        customer.setTenantId("tenant-test");

        repository.save(customer);

        GetResult result = sdkCollection.get("test::customer::42");

        assertThat(result.contentAsObject()
                .getString("display_name"))
                .isEqualTo("Minh");
    }
}
~~~

This is an **illustrative test skeleton**: constructors/accessors, imports, cleanup logic, and test data setup must match your project's actual entity. Do not copy the block verbatim expecting it to compile out of the box.

The test must run against real Couchbase / Testcontainers / a suitable test cluster rather than mocking Repository and SDK; mocking hides the bug where two paths point to **two different collections**.

### Test Cleanup

When using real test keys, clean up test data afterward and avoid colliding with keys in shared environments. Never run write/delete integration tests against a production bucket. Multi-tenant test data must be isolated so tests do not interfere with each other.

## 27. Integration Test 2: SDK Mutates, Repository Reads Back

Test flow:

~~~text
Given Repository saves Customer:
      id=test::customer::42
      displayName=Minh
      tenantId=tenant-test

When SDK mutateIn:
      path="display_name"
      value="New Minh"
      with matching CAS

Then Repository.findById:
      displayName="New Minh"
      and entity mapping remains intact
~~~

Checks to perform:

1. The SDK uses the exact `shop.crm.customers` keyspace.
2. The JSON path is `display_name`, not `displayName`.
3. CAS is obtained from a valid read and the mutation checks version when required by the contract.
4. After mutation, the entity can still be read back via Spring's converter.
5. Unmodified fields remain intact.
6. Auditing fields and TTL are preserved per policy.
7. If a mutation drops the type discriminator or stores a mismatched type, tests must catch it.
8. A subsequent Repository save using an older version handles the conflict properly rather than silently overwriting.

The goal is proving a **shared document contract**, not merely that "the SDK returned a success status."

## 28. Integration Test 3: Unintended Duplicate Clusters

A subtle risk hidden by unit tests is an application creating two `Cluster` beans or two manual connections with different configurations.

Verification steps:

- Assert the count of `Cluster` beans in the `ApplicationContext` when the architecture specifies a single one.
- Use `@Qualifier` on adapters when the application intentionally uses multiple clusters.
- Compare effective connection string/bucket/scope/collection settings in the environment without logging credentials.
- Verify a test where Repository writes a document and the SDK adapter reads **that exact document**.
- After the adapter runs, verify Repository/Template methods continue working; the adapter must never close the shared `Cluster`.
- Simulate application shutdown to verify resources are released by the proper owner.
- Confirm via code review or static checks that no `Cluster.connect(...)` calls appear in request-scoped or business code.

If the project genuinely uses multiple clusters, tests should verify **correct routing** rather than blindly asserting "there must always be a single bean."

## 29. Common Mistakes

| Symptom or Anti-Pattern | Why It Is a Problem | Fix |
| --- | --- | --- |
| Calling `Cluster.connect(...)` per request | Creates new clients, loses reuse, complicates resource management | Inject Spring-managed `Cluster` |
| Calling `cluster.disconnect()` after `get` | Shuts down infrastructure Repository/Template still rely on | Let only the Spring owner/lifecycle close it |
| Opening a second `Cluster` in a `@Bean` alongside auto-config | Bean ambiguity or two differently configured infrastructures | Reuse existing `Cluster` or customize intentionally in one place |
| SDK uses `defaultCollection()` while entity is in `crm.customers` | Reads the wrong keyspace | Verify bucket/scope/collection |
| Same `Cluster` yet SQL++ query lacks proper `FROM` | Queries wrong keyspace/context | Specify fully qualified keyspace or query context |
| SDK accesses field `displayName` instead of `display_name` | Converter mapping differs | Match actual JSON field names and integration tests |
| Raw SDK upsert omits discriminator | Repository may fail to recognize/map the document | Preserve document contract or use converter |
| SDK replace skips CAS | Lost update | Use CAS conditional mutations per business rules |
| SDK mutation resets/drops TTL | Wrong document expiration | Enforce expiry / expiry preservation policy |
| Missing `@Qualifier` with two `Collection` beans | Ambiguous injection | Use bean names or typed gateways |
| User input becomes collection name | Authorization / keyspace injection | Allowlist and trusted tenant routing |
| SDK get by ID skips tenant check | Data leak even if key is known | Enforce authorization in application layer |
| Reactive code wraps blocking `get` in `Mono.just` | Still blocks eagerly when constructing publisher | Use the reactive SDK API |
| Repository sees new write while SQL++ does not | Index may lag depending on consistency | Evaluate `REQUEST_PLUS` / mutation consistency |
| Calling `waitUntilReady` on every request | Unnecessary latency | Run health/readiness at appropriate lifecycle points |
| Assuming one `Cluster` means one transaction | No automatic shared transaction context | Design transaction boundaries explicitly |
| Saving raw SDK DTO via `save` as an entity | Missing ID/version/fields | Separate read models from entity mutations |

## 30. Pre-Merge Review Checklist

### Configuration and Ownership

- [ ] Spring Boot/Spring Data or custom configuration clearly owns `Cluster`.
- [ ] No `Cluster.connect(...)` calls inside adapters or request methods.
- [ ] No `disconnect()` calls outside owner shutdown.
- [ ] No unintended duplicate `Cluster` beans.
- [ ] Bucket/scope/collection names come from trusted configuration.
- [ ] `@Qualifier` is used when multiple collection/cluster beans share a type.
- [ ] Readiness/health and timeouts match deployment requirements.

### Data and Semantics

- [ ] SDK path matches entity `@Scope`/`@Collection` and bucket configuration.
- [ ] JSON field names match `@Field` and custom converters.
- [ ] Type discriminator is preserved when raw SDK writes occur.
- [ ] `@Id` and `@Version` are not mistaken for arbitrary JSON fields.
- [ ] CAS conflicts are handled properly without unconditional overwrites.
- [ ] TTL/expiry and durability conform to policy.
- [ ] SQL++ queries explicitly include required tenant/discriminator/filters.
- [ ] SQL++ queries have verified indexes and scan consistency.
- [ ] No data leaks outside the intended tenant or collection.

### Application and Operations

- [ ] SDK adapter exposes domain methods rather than leaking SDK handles to controllers.
- [ ] Read DTOs remain separate; partial entities are never saved via Repository.
- [ ] Blocking and reactive paths are not carelessly mixed; WebFlux never calls `block()`.
- [ ] Error mapping, timeouts, retries, and idempotency suit each operation.
- [ ] Metrics/tracing are present without logging credentials or PII.
- [ ] Bidirectional Repository ↔ SDK integration tests exist.
- [ ] Tests run in an isolated environment against the project's Couchbase/Spring Data versions.
- [ ] Ownership/decision docs exist if scaling out to multiple buckets or clusters.

## 31. Hands-On Exercise

Build a `Customer` management service with data stored in `shop.crm.customers`.

**Part A — Wiring**

1. Configure `spring.couchbase.*` and `spring.data.couchbase.bucket-name` using environment variables.
2. Annotate `Customer` with `@Scope("crm")`, `@Collection("customers")`, and `@Field("display_name")`.
3. Implement standard CRUD through a Spring Data Repository.
4. Create a `customersSdkCollection` bean from the Spring-injected `Cluster`.
5. Create `CustomerProfileSdkAdapter` injecting that bean via `@Qualifier`.
6. Verify there are no `Cluster.connect(...)` calls inside adapters or request methods.

**Part B — Extending with the SDK**

1. Implement `readDisplayName` using KV `get` or `lookupIn`.
2. Implement `changeDisplayName` using `mutateIn` and optional expected CAS per business rules.
3. Add validation, tenant authorization, and handling for not-found and CAS mismatch.
4. Read the document back through Repository; prove the converter parses the updated field.
5. Test with a TTL-enabled document and verify the mutation respects the expiry policy.

**Part C — Reactive and SQL++**

1. Add a method using `cluster.reactive()` to read by key via the reactive API.
2. Create a SQL++ projection against `shop.crm.customers` using a fully qualified keyspace, named parameters, and `META(c).id`. Compare it with a key-based KV get.
3. Compare key-based KV lookups with filter-based SQL++ queries; note differences in indexes and consistency.
4. Avoid `Mono.just(blockingGet())` or `Flux.take(20)` as substitutes for SQL++ `LIMIT 20`.
5. Run `EXPLAIN` on the actual query and record the query plan.

**Part D — Misconfiguration Tests**

1. Change the scope to `_default` in the SDK adapter; verify cross-path tests catch that the document is missing from the expected keyspace.
2. Change the JSON field from `display_name` to `displayName`; verify mapping tests fail.
3. Save via Repository and mutate via SDK; test CAS conflict when another writer intervenes.
4. Define two `Collection` beans of the same type without `@Qualifier`; observe the ambiguous wiring failure and fix it.
5. Verify a tenant A controller cannot read tenant B data using tenant B's document key.

### Self-Check Questions

1. What lifecycle and configuration benefits does a Spring-managed SDK `Cluster` provide?
2. Do `Bucket`/`Scope`/`Collection` handles each open a new network connection?
3. Why should `Cluster.connect(...)` never be called inside each repository method?
4. Does an entity annotated with `@Scope("crm") @Collection("customers")` cause SDK `defaultCollection()` to point to that document?
5. How does Spring Data's `@Collection` differ from `com.couchbase.client.java.Collection`?
6. Does sharing `Cluster` make raw SDK `get`/`upsert` automatically apply `@Field("display_name")` converters?
7. How does `META(c).id` differ from a body field `c.id`?
8. Why can a key-based KV get and a SQL++ `WHERE` query observe newly written data at different times?
9. Does `REQUEST_PLUS` create a snapshot across multiple requests?
10. Why must `disconnect()` never be called inside a shared adapter?
11. When is `@Qualifier` needed for `Collection` or `Cluster`?
12. If an app intentionally uses two clusters, how must lifecycle policy change?
13. Are CAS and TTL automatically preserved between Repository and raw SDK? What must you do?
14. Why is `Mono.just(customers.get(id))` not non-blocking?
15. Which integration test best proves Repository and SDK use the exact **same keyspace and document contract**?

## 32. Official Documentation and Version Notes

- [Spring Data Couchbase — Configuring Couchbase](https://docs.spring.io/spring-data/couchbase/reference/couchbase/configuration.html): configuring Couchbase infrastructure and the Spring Data/SDK relationship.
- [Spring Data Couchbase — CouchbaseTemplate](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): Template, operations, and accessing underlying configuration.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): repository mapping and query methods.
- [Spring Data Couchbase — Object Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Id`, `@Field`, metadata, and converters.
- [Couchbase Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html): Cluster, Bucket, Scope, and Collection handles; lifecycle.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `get`, `upsert`, CAS, expiry, and durability.
- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): `lookupIn`, `mutateIn`, and CAS.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): SQL++, named parameters, scan consistency, and result shapes.
- [Couchbase Java SDK — Reactive APIs](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-async-apis.html): reactive SDK and threading.
- [Spring Boot — Couchbase](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.couchbase): Spring Boot auto-configuration and connection properties.

**Version verification:** Boot property names, bean exposure, `AbstractCouchbaseConfiguration`, handle APIs, mapping metadata, dependency versions, and SDK lifecycle details can vary across Spring Boot, Spring Data Couchbase, Couchbase Java SDK, and Server releases. During implementation, inspect the actual pinned configuration and run integration tests to confirm Spring Data and the SDK share the **same Cluster, same bucket/scope/collection, and right business semantics**.

> **Key Takeaway:** **Sharing the Spring-managed `Cluster`** is an infrastructure organization principle; `Bucket`/`Scope`/`Collection` handles select the keyspace for KV or SQL++ operations. Sharing infrastructure does not automatically give raw SDK calls Repository's converters, CAS, TTL, tenant authorization, or transactions. Inject and reuse the right handles, let Spring own the lifecycle, and verify Repository ↔ SDK interoperability with integration tests.
