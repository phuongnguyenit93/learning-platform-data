# Criteria for Using the SDK Directly When Repository or Template Is Insufficient

In the **SPRING_DATA_COUCHBASE** module, Spring Data provides two very useful access layers: **Repository** for domain-oriented operations and **CouchbaseTemplate** for more flexible operations that still rely on Spring Data's mapping mechanism. Underneath, the application still uses the **Couchbase Java SDK** to communicate with Couchbase Server.

The design question is not "Is the SDK faster than Repository?", but rather:

> **Does this problem have a clear requirement that the Repository and Template in the current version cannot express properly, or can only accomplish with disproportionate cost/complexity?**

If the answer is backed by evidence, **using the SDK directly inside a scoped adapter** is a reasonable choice. Otherwise, dropping straight down to the SDK can force the project to take over responsibilities that Spring Data already handles: mapping, document identification, optimistic locking, auditing, type discriminator, lifecycle, and access conventions.

This lesson belongs to the **Extending with the SDK** chapter, in the context of building a Couchbase data access layer with document mapping, bucket/scope/collection, SQL++, TTL, CAS, indexes, transactions, and reactive APIs. The goal is to understand **when to lower the abstraction layer**, how to lower it within the right scope, and how to avoid creating two conflicting ways of writing data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the responsibilities and scope of Repository, `CouchbaseTemplate`, `ReactiveCouchbaseTemplate`, and the Java SDK.
2. Set measurable criteria to decide when a feature requires using the SDK directly.
3. Identify cases where the SDK offers clear benefits: **KV/sub-document**, specialized CAS operations, SQL++ query options, or request controls not equivalently supported by the current abstraction.
4. Avoid the false conclusion that Repository/Template do not support durability, scan consistency, projections, or custom queries.
5. Write an SDK adapter for a specific business capability with domain-oriented input/output instead of exposing `Cluster`/`Collection` across the codebase.
6. Preserve document keys, type discriminators, JSON field mapping, TTL, CAS, and authorization rules when mixing Spring Data with the SDK.
7. Separate key-based KV lookups from SQL++ via the Query Service and design appropriate indexes.
8. Handle concurrency, timeouts, retries, durability, reactive flows, and transactions according to the business contract.
9. Write tests comparing both access paths and gather performance evidence before/after switching to the SDK.

## 2. Access Layer Diagram

~~~text
HTTP / Scheduler / Consumer
            |
      Application service
            |
     Domain port / contract
       /         |         \\
Repository   CouchbaseTemplate   SDK adapter
       \\        |             /
         Spring Data / SDK
                  |
         Couchbase Java SDK
             /           \\
           KV          Query
             \\           /
             Couchbase Server
~~~

The diagram illustrates **entry-point selection**. Repository and Template ultimately rely on the underlying SDK, but add mapping rules and code organization conventions. An SDK adapter is an intentional path when requirements exceed the capabilities or flexibility of the upper two layers.

| Access Path | Strengths | When to Prefer |
| --- | --- | --- |
| **Repository** | Domain-oriented CRUD, query derivation, pagination/sorting, converter integration | Common entity read/write flows |
| **`CouchbaseTemplate`** | Fluent operations, more flexible queries and options, still tied to entity mapping | Repository is too high-level, yet Spring Data conventions are still desired |
| **`ReactiveCouchbaseTemplate`** | Similar to Template on the reactive path supported by the version | WebFlux and domain mapping require non-blocking execution |
| **Java SDK – KV API** | `get/insert/replace/remove`, CAS, expiry, sub-document, durability, and specific request options | Access by document key or specialized KV operations |
| **Java SDK – SQL++** | Full control over query text, parameters, query options, and result row mapping | Queries with shapes/plans/options not well expressed by the abstraction |
| **Java SDK – transactions** | SDK transaction control within its supported scope | Specific transaction semantics needed, after checking Spring integration capabilities |

**Do not treat this table as an exclusive feature list.** Many SDK options may already be exposed by Template or Repository in the version you are using. The selection rule is to **check existing capabilities first**, and only then drop down a layer.

## 3. Decision Ladder: Start from Requirements, Not API Names

For each use case, walk through these questions in order:

1. **Are you operating on an entity by key or a simple filter?** If yes, try Repository.
2. **Do you need more flexible queries, consistency, durability, or scope/collection selection?** Check Template and Spring Data configuration.
3. **Do you need KV/sub-document or an SDK operation/request option with no suitable equivalent?** Try the Java SDK for that exact operation.
4. **Is there a specific performance requirement?** Measure before and after on the same workload; avoid assuming the SDK is always faster.
5. **Does it bypass domain/mapping constraints?** If yes, add a protective adapter and integration tests.
6. **Can SDK usage be narrowed down to a single method?** If yes, avoid migrating an entire module to the SDK just for one special operation.

A decision is easy to evaluate during code review when it includes three things: **the requirement**, **evidence that the abstraction cannot satisfy it**, and **how the alternative is verified**.

### Quick Decision Table

| Scenario | Where to Start? | When Is Direct SDK Justified? |
| --- | --- | --- |
| Single-entity CRUD by `@Id` | Repository | When a specific KV option is needed that the current path cannot express |
| Selecting a collection or customizing a fluent query | Template | When the API or return shape cannot cover it |
| SQL++ query with custom projection/DTO | Repository `@Query` or Template | If mapping, options, or auto-generated clauses impose a real limitation |
| Reading only a few nested fields of a known-key document | Check Template capabilities | `lookupIn` is needed and avoids loading the entire document |
| Updating a single path or atomically incrementing a counter | Check Template capabilities | `mutateIn`/KV counter is a better fit than read–modify–replace |
| Conditional replace using CAS | Repository `@Version` or Template | Need raw CAS or SDK-level options |
| Per-request expiry/TTL/durability | Check annotations/Template | When granularity not yet supported by the current path is required |
| SQL++ query needing specialized profile, scan consistency, or params | Template/`@Query` | When custom `QueryOptions` or distinct result shapes are needed |
| Multi-document transaction | Check transaction integration/project capabilities | When a verified specific SDK transaction API is needed |
| Reactive KV/query access | Reactive Repository/Template | When a specific non-blocking reactive SDK operation is needed |

## 4. Turn "Insufficient" into Verifiable Criteria

The phrase "Repository is not enough" is too vague. A sound decision should have concrete evidence such as:

- **Missing operation:** the use case requires `mutateIn` to modify a nested path and the abstraction in use has no reliable equivalent method.
- **Shape mismatch:** an analytical query returns a scalar or nested JSON that the current repository converter cannot map according to the contract.
- **Lack of request-option control:** the business requirement needs a specific per-request SDK option, and the pinned version's Template/Repository does not expose that option.
- **Inability to express predicate/query plan:** the query must use `META()` expressions, hints, or custom SQL++, while the repository path generates unintended clauses.
- **Resource requirement:** only two fields of a large JSON document are needed, and measurements confirm KV sub-document reduces payload/latency compared to reading the full entity.
- **Asynchronous lifecycle:** the application needs specific operation/reactive stream composition that the current adapter does not provide, and blocking calls are unacceptable.
- **Correctness:** two standard read–modify–write operations could cause a lost update; the SDK provides an appropriate atomic command.

Conversely, the following reasons are **not sufficient**:

- "The SDK looks lower-level, so it must be faster."
- "Using `Cluster.query(...)` means we won't need an index."
- "Template doesn't support complex queries" without trying `@Query`/fluent queries.
- "Repository doesn't support CAS/TTL" without checking `@Version`, entity configuration, and Template.
- "Switching to the reactive SDK gives us transactions or snapshots."
- "The SDK lets us drop all document mapping responsibilities."

A small spike with **correctness tests, query plans, latency numbers, and operational cost** is usually far more convincing than debates over API preference.

## 5. Repository Remains a Good Default for Entity CRUD

Illustrative Couchbase entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@Scope("crm")
@Collection("customers")
public class Customer {
    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String fullName;
    private boolean active;

    // Constructor/getter/setter following mapping rules.
}
~~~

Repository:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    Page<Customer> findByActiveTrue(Pageable pageable);
}
~~~

Service:

~~~java
public Customer findRequired(String id) {
    return customerRepository.findById(id)
            .orElseThrow(() -> new CustomerNotFoundException(id));
}
~~~

`CustomerNotFoundException` is an application exception. Here we do not need direct `Collection.get(...)` access just to read a single entity by key.

**Note:** `@Version` ties into optimistic locking under Spring Data semantics. Do not equate the Java `version` field with an integer JSON field named "version" written manually by the SDK; the converter may use CAS metadata and not persist a version field the way you assume. Always verify the mapping mechanism in the version you are using.

## 6. Template Is an Important Middle Ground

`CouchbaseTemplate` is not just another name for Repository. It provides fluent operations and finer-grained control while preserving Spring Data converters and conventions.

Illustrative example using common Template APIs:

~~~java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

public Customer loadById(
        CouchbaseTemplate template,
        String documentId) {

    return template.findById(Customer.class)
            .one(documentId);
}
~~~

Saving an entity:

~~~java
Customer saved = template
        .upsertById(Customer.class)
        .one(customer);
~~~

In certain Spring Data Couchbase versions, Template can configure **durability** and **scan consistency** directly via fluent operations. For example, when your version supports it:

~~~java
Customer saved = template.upsertById(Customer.class)
        .withDurability(DurabilityLevel.MAJORITY)
        .one(customer);
~~~

Do not treat durability as an automatic reason to drop to the SDK. Likewise, queries with specific scan consistency may already be expressible via the Template API.

**Point to verify:** the exact signature of `withDurability(...)`, query options, scope/collection resolution, and mapping behavior for your **pinned version**. In another version, the option may differ or live elsewhere.

### Why Prefer Template Over the SDK?

When using Template, the application continues to benefit from:

- `@Field` mapping or custom converters.
- `@Id` and document key resolution.
- Collection/scope resolution from the entity or configuration.
- Type metadata when multiple entity types share a collection.
- Corresponding optimistic locking and auditing policies.
- Consistency between the query path and write path.

If you switch to the SDK, list which of these conventions must be **explicitly preserved**.

## 7. Clear Case for the SDK: Reading Part of a Document via KV Sub-Document

Suppose `customers` contains large documents:

~~~json
{
  "tenantId": "tenant-01",
  "fullName": "Minh Tran",
  "profile": {
    "displayName": "Minh",
    "city": "Hanoi",
    "preferences": {
      "language": "vi",
      "notifications": true
    }
  },
  "orders": [
    {"id": "order::1"},
    {"id": "order::2"}
  ]
}
~~~

An endpoint only needs `profile.displayName` for a **document with a known key**. Reading the full entity via Repository works, but may transfer a lot of unnecessary data. The SDK provides `lookupIn`:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;
import java.util.List;

public String findDisplayName(
        Collection collection,
        String documentId) {

    LookupInResult result = collection.lookupIn(
            documentId,
            List.of(LookupInSpec.get("profile.displayName")));

    return result.contentAs(0, String.class);
}
~~~

`lookupIn` is a **KV sub-document operation**, not a SQL++ `SELECT profile.displayName`. It is beneficial when you know the key, only need a small slice of the JSON, and have measured the gain from transferring less data.

**Do not use `lookupIn` to replace filter-based search queries.** It requires the document key. If you do not know the key and must filter across fields/indexes, use SQL++ or an appropriate query strategy.

When the SDK path bypasses the converter, the JSON path uses the **stored field names**. If the entity uses `@Field("display_name")` on a Java `displayName` property, the SDK will not automatically translate `"displayName"` to `"display_name"`.

## 8. Sub-Document Mutation: An Atomic Command Within a Single Document

Another use case is modifying `profile.displayName` alone. You can use `mutateIn`:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.MutateInSpec;
import java.util.List;

public void renameDisplayName(
        Collection collection,
        String id,
        String newDisplayName) {

    collection.mutateIn(
            id,
            List.of(MutateInSpec.upsert(
                    "profile.displayName",
                    newDisplayName)));
}
~~~

`mutateIn` updates the path without requiring the application to read and rewrite the entire body. Multiple mutate specs inside **the same command** execute atomically at the **single-document** level: if one mutation cannot be applied, the command will not leave partial updates behind the way a sequence of independent replaces would.

However:

- **Single-document** atomicity does not turn `mutateIn` into a multi-document transaction.
- `upsert("profile.displayName", ...)` still requires a valid parent path unless SDK path-creation options are used.
- A misspelled path can introduce an unintended field outside the domain schema; validate both paths and payloads.
- If the use case requires preventing overwrites when another writer has modified the document, consider CAS.
- Direct SDK writes do not automatically trigger Spring Data lifecycle callbacks or auditing the way `save(...)` might.

### CAS with Sub-Document

~~~java
import com.couchbase.client.java.kv.GetResult;
import static com.couchbase.client.java.kv.MutateInOptions.mutateInOptions;

GetResult current = collection.get(id);

collection.mutateIn(
        id,
        List.of(MutateInSpec.upsert(
                "profile.displayName", newDisplayName)),
        mutateInOptions().cas(current.cas()));
~~~

If the CAS no longer matches at mutation time, the server returns a concurrency error instead of overwriting the newer version. You must map CAS mismatch errors to an appropriate domain conflict exception and only retry when business rules allow.

**Note:** sub-document operations such as append or increment can guarantee atomicity on their own without a preceding CAS read round-trip; adding CAS mechanically can increase contention. Choose CAS based on the requirement "only modify if the document is still as read," not out of habit.

## 9. SDK KV and SQL++ Are Two Separate Paths

If you already know the document key:

~~~java
GetResult result = collection.get("customer::42");
~~~

This is a KV get. There is no need to query through an index just to find a document by key. Repository `findById(...)` also generally solves this at a higher abstraction level.

When you need to find "all active customers of tenant X":

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName
FROM `shop`.`crm`.`customers` AS c
WHERE c.tenantId = $tenantId
  AND c.active = TRUE
ORDER BY c.fullName ASC, META(c).id ASC
LIMIT $limit;
~~~

This is a SQL++ query serving filters and ordering, typically relying on an appropriate secondary index. Writing it with `Cluster.query(...)` in the SDK **does not bypass the Query Service, indexes, or SQL++ overhead**.

### When to Use SDK Query?

- You need explicit SQL++ with `META(c).id`, `LET`, `JOIN`, `UNNEST`, `GROUP BY`, or a custom result shape where repository mapping does not fit well.
- You need specific query options for profiling, timeout, scan consistency, readonly mode, or client context IDs per your API version.
- Repository `@Query` combined with `Pageable` generates clauses that break query correctness, requiring full manual control over `WHERE/ORDER BY/LIMIT`.
- The result is not an entity—for instance a scalar `COUNT` or summary DTO—that is cleaner to map directly from JSON rows.

However, **do not assume by default** that every complex query requires the SDK. `@Query` and Template can handle many cases; verify against the Spring Data version in use.

## 10. Example: SDK SQL++ Returning a DTO Without Forcing an Entity

Problem: fetch customers by tenant and return a slim read model with the ID:

~~~java
public record CustomerCard(String id, String fullName) {}
~~~

Custom adapter:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import java.util.List;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public List<CustomerCard> listActiveCustomers(
        Cluster cluster,
        String tenantId,
        int limit) {

    if (tenantId == null || tenantId.isBlank()) {
        throw new IllegalArgumentException("tenantId required");
    }
    if (limit < 1 || limit > 100) {
        throw new IllegalArgumentException("Invalid limit");
    }

    String statement = """
        SELECT META(c).id AS id,
               c.fullName AS fullName
        FROM `shop`.`crm`.`customers` AS c
        WHERE c.tenantId = $tenantId
          AND c.active = TRUE
        ORDER BY c.fullName ASC, META(c).id ASC
        LIMIT $limit
        """;

    JsonObject parameters = JsonObject.create()
            .put("tenantId", tenantId)
            .put("limit", limit);

    QueryResult result = cluster.query(
            statement,
            queryOptions().parameters(parameters));

    return result.rowsAsObject().stream()
            .map(row -> new CustomerCard(
                    row.getString("id"),
                    row.getString("fullName")))
            .toList();
}
~~~

Here:

1. The DTO does not represent a full entity with all fields and CAS.
2. `META(c).id AS id` is the document key; it differs from `c.id` inside the JSON body.
3. Named parameters apply to **values** such as tenant and limit. Bucket/scope/collection identifiers or `ORDER BY` structure must come from trusted configuration or an allowlist—never concatenate raw user input.
4. `ORDER BY` includes a tie-breaker key; if multiple `fullName` values collide, ordering remains deterministic over a static dataset.
5. The query must use an index and be verified with `EXPLAIN`/profiling—never assume the SDK optimizes queries automatically.
6. The DTO is a read model; **do not** pass it to Repository `save(...)` as though it were a complete `Customer`.

## 11. Mapping Rules Do Not Disappear When Using the SDK

Projects typically establish mapping conventions:

~~~java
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
}
~~~

When Repository/Template saves an entity, the converter may add or process:

- Identifier and version/CAS metadata.
- JSON field names per `@Field`.
- A type discriminator or metadata field identifying the entity type.
- Custom conversions for Java types.
- Configured auditing and lifecycle callbacks.
- Configured expiry or durability rules.

If SDK code writes directly:

~~~java
JsonObject body = JsonObject.create()
        .put("displayName", "Minh")
        .put("tenantId", "tenant-01");

collection.upsert("customer::42", body);
~~~

it may store the field `displayName`, whereas the Spring Data entity expects the JSON field `display_name`. The system ends up with **two schemas** in the same collection.

Especially avoid:

- Writing JSON without the type discriminator when a collection holds multiple document types and Spring Data relies on that discriminator to query/map.
- Overwriting a document that contains fields the SDK adapter neither reads nor writes.
- Bypassing auditing logic such as `updatedAt` normally populated by Spring Data.
- Losing TTL or CAS checks during a full-body replacement.
- Reading a document via the SDK and then calling Repository `save(...)` on an object whose version was not properly initialized by the converter.

**Implementation approach:** define a shared **document contract** across all writers, or use Spring Data's official converter if you genuinely need entity mapping on an SDK path, using verified converter APIs. Do not assume Gson/Jackson/SDK `JsonObject` behaves identically to every custom converter.

## 12. TTL, Expiry, and Preserving Document Lifetime

In Couchbase, a document can have a time-to-live. In Spring Data, expiry can be configured at the entity or operation level depending on version; the SDK also exposes options on KV mutations.

Example of a temporary document created via the SDK:

~~~java
import java.time.Duration;
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

collection.insert(
        "token::123",
        JsonObject.create().put("purpose", "reset-password"),
        insertOptions().expiry(Duration.ofMinutes(15)));
~~~

If the application enforces a rule like "auto-delete after 15 minutes," SDK writes must **explicitly apply the expiry policy**—do not assume annotations on an entity unused by the SDK will apply automatically.

When replacing or upserting a document that already has a TTL, check:

- Does that mutation preserve or reset expiry under server/SDK/operation semantics?
- Is there an appropriate option to preserve expiry?
- Is there a `maxTTL` at the bucket/collection level affecting effective lifetime?
- Is there a requirement not to extend the lifetime of a token/session?
- Do you need to verify the expiry value after the mutation?

**Do not treat TTL as an ordinary JSON field.** It is storage metadata and semantics. "Preserve expiry" and "reset expiry" policies differ significantly in security and operations.

## 13. CAS: Choosing Optimistic Locking on the Right Path

An entity-level flow can use `@Version` and Repository save to detect concurrent edits. When SDK-level conditional mutation is needed, the SDK accepts the CAS value obtained from a KV result.

~~~java
import com.couchbase.client.java.kv.GetResult;
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

GetResult current = collection.get("customer::42");

JsonObject body = current.contentAsObject();
body.put("fullName", "Updated Name");

collection.replace(
        "customer::42",
        body,
        replaceOptions().cas(current.cas()));
~~~

If the document was modified by another writer, `replace` fails with a CAS mismatch. This pattern prevents lost updates on **a single document**, provided the application handles the error properly.

Cautions:

1. `replace(...)` replaces the **entire body**, which can affect schema, TTL, or auditing if not preserved correctly.
2. Never reuse an old CAS after a successful mutation to attempt another write.
3. Do not blindly retry CAS mismatches by re-reading and unconditionally overwriting; re-evaluate the business condition.
4. CAS is not a global ordering timestamp or a collection-wide snapshot token.
5. If you only need to modify one path, `mutateIn` may make more sense than a full-document replace.

### Idempotency Differs from CAS

CAS prevents overwriting an unintended version; **idempotency** ensures safe handling when a request is retried after a timeout or ambiguous outcome. A mutation may have committed on the server even though the application never received the response. Resending an "increment points by 1" operation without an idempotency mechanism can increment the points twice.

Especially for counters, `arrayAppend`, payments, or side effects, design an explicit idempotency strategy whenever the business requires it.

## 14. Durability: More Than Just "Write Succeeded"

The Java SDK supports durability requirements on KV mutations, for example:

~~~java
import com.couchbase.client.java.durability.DurabilityLevel;
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;

collection.upsert(
        "audit::abc",
        JsonObject.create().put("action", "CREATED"),
        upsertOptions().durability(DurabilityLevel.MAJORITY));
~~~

`DurabilityLevel.MAJORITY` requires a higher acknowledgment level than the default under durable write semantics. This does **not** mean offsite backup, immutable history, or immunity to data loss in every failure scenario.

Before dropping to the SDK for durability, check Template or Spring Data configuration: Template APIs in relevant versions may support `withDurability(...)`. Use the SDK only when you need an option or combination not accurately exposed by the current abstraction.

Key operational decisions:

- Which durability level suits each type of data?
- How much are latency and throughput affected?
- Do the replicas and bucket configuration support the requested level?
- How will post-mutation timeouts be classified and retried?
- Do logs/tracing distinguish confirmed mutations, failures, and ambiguous states?

Do not return an HTTP "success" response before knowing the mutation reached the **business-required durability level**, unless the API intentionally exposes a separate accepted/processing state.

## 15. Scan Consistency: KV Reads Differ from SQL++ Queries

Couchbase SQL++ queries typically rely on secondary indexes. After a KV mutation, an index may not reflect the change immediately, depending on scan consistency.

The SDK allows configuring this:

~~~java
import com.couchbase.client.java.query.QueryScanConsistency;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

QueryResult result = cluster.query(
        statement,
        queryOptions()
            .parameters(parameters)
            .scanConsistency(QueryScanConsistency.REQUEST_PLUS));
~~~

- `NOT_BOUNDED`: the query may observe an index state that has not yet caught up to the latest mutation.
- `REQUEST_PLUS`: the query waits for the index to reflect mutations completed up to request time per Query Service semantics, at the cost of potentially higher latency.
- Some query paths/APIs support consistency requirements based on specific mutation states/tokens.

**Do not conclude that only the SDK has `REQUEST_PLUS`.** Template may also provide query consistency settings; check the exact version's API.

**Do not conclude that `REQUEST_PLUS` is a transaction or a multi-request snapshot.** It does not guarantee that page 1 and page 2 read minutes apart observe the exact same dataset.

## 16. Batches, Counters, and Specialized Mutations

The SDK provides operations well suited when the unit of change is **a single key** or **part of a document**:

- KV counters to increment/decrement counts without a manual read–modify–replace loop.
- `mutateIn` with `arrayAppend`, `arrayPrepend`, `insert`, `remove`, `upsert`, and other path operations.
- Executing multiple sub-document mutations within one document-level atomic command.
- Operations/options specifically for expiry, durability, CAS, or replica reads when genuinely needed.

However, avoid two false assumptions:

1. **Multiple operations sent concurrently do not form a multi-document transaction.** Atomicity in one `mutateIn` applies only to that command's target document.
2. **Using `arrayAppend` for an endlessly growing list does not bypass document size limits.** Consider a one-item-per-document model or separate collection if the array can grow unbounded.

If the SDK supports batching by issuing multiple asynchronous KV operations, that is usually a way to **optimize request pipelining**, not a guarantee that the server commits all documents together. You must bound concurrency, handle per-item errors, checkpoint, and manage retries/idempotency.

## 17. Transactions: Direct SDK Is Not an "Automatic Upgrade"

The Couchbase Java SDK provides a transaction API for certain combinations of KV and SQL++ operations. This is an option when business logic requires multi-operation atomicity under Couchbase-supported transaction semantics.

However:

- Check **Spring Data transaction integration** on your actual version first; do not assume Repository/Template have no transaction support at all.
- The SDK transaction context is a **separate mechanism**—never mix an out-of-context repository call inside the callback and assume it participates in the transaction.
- Do not run arbitrary DDL like `CREATE INDEX` inside a transaction if the server does not support it.
- Understand transaction lambda retries: code with external side effects (sending emails, charging payments, publishing directly) must not be assumed to run exactly once.
- Do not hold a transaction open across multiple HTTP requests to simulate an indefinite snapshot.
- Account for ambiguous/expired transaction errors, timeouts, durability, and idempotency.

If the use case is merely "update one field on one document," an atomic `mutateIn` or `replace` with CAS can be **simpler than a transaction**.

### Business Analysis Tip

For example, "deduct inventory and create an order" touches multiple documents. Do not jump straight to coding just because the SDK has `transactions()`. Determine:

1. What is the exact invariant that must be preserved?
2. Where do the documents live, and are they within supported transaction scope?
3. Are there side effects outside Couchbase?
4. How will retries/timeouts affect idempotency?
5. Is there an alternative domain design that reduces contention?

Transaction decisions must follow **semantics**, not framework preference.

## 18. Reactive SDK: Never Block and Do Not Equate Publishers with Query Optimization

The Java SDK exposes reactive paths on Cluster/Collection:

~~~java
import com.couchbase.client.java.ReactiveCluster;
import com.couchbase.client.java.json.JsonObject;
import reactor.core.publisher.Flux;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public Flux<CustomerCard> listActiveReactive(
        ReactiveCluster cluster,
        String tenantId,
        int limit) {

    String sql = """
        SELECT META(c).id AS id,
               c.fullName AS fullName
        FROM `shop`.`crm`.`customers` AS c
        WHERE c.tenantId = $tenantId
          AND c.active = TRUE
        ORDER BY c.fullName ASC, META(c).id ASC
        LIMIT $limit
        """;

    JsonObject args = JsonObject.create()
            .put("tenantId", tenantId)
            .put("limit", limit);

    return cluster.query(sql, queryOptions().parameters(args))
            .flatMapMany(result -> result.rowsAsObject())
            .map(row -> new CustomerCard(
                    row.getString("id"),
                    row.getString("fullName")));
}
~~~

The project must inject `ReactiveCluster` from a managed SDK connection—never create a new connection per request.

Keep in mind:

- `Flux` does not automatically produce a `Page` or total element count.
- `Flux.take(20)` in Java does not necessarily push `LIMIT 20` down into SQL++; result limits belong in the query.
- `Flux.skip(100000)` is not equivalent to an efficient server-side pagination plan.
- `collectList()` on an unbounded query risks holding massive amounts of data in RAM.
- Never call `block()` on a WebFlux event loop thread.
- Backpressure regulates data flow; it does not replace indexes, query plans, or reduce aggregation cost.

If you need a specific SDK operation while keeping Spring Data's domain converter, design the adapter boundary carefully and avoid mixing blocking and reactive calls across layers.

## 19. Recommended Architecture: A Small SDK Adapter Behind a Domain Port

Do not inject `Cluster` or `Collection` into every business service. Define an interface that expresses **domain intent**:

~~~java
public interface CustomerProfilePort {
    String readDisplayName(String customerId);

    void changeDisplayName(
            String customerId,
            String newName,
            long expectedCas);
}
~~~

Adapter for the SDK use case:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.MutateInSpec;
import java.util.List;

import static com.couchbase.client.java.kv.MutateInOptions.mutateInOptions;

public final class CouchbaseCustomerProfileAdapter
        implements CustomerProfilePort {

    private final Collection collection;

    public CouchbaseCustomerProfileAdapter(Cluster cluster) {
        this.collection = cluster.bucket("shop")
                .scope("crm")
                .collection("customers");
    }

    @Override
    public String readDisplayName(String customerId) {
        LookupInResult result = collection.lookupIn(
                customerId,
                List.of(LookupInSpec.get("profile.displayName")));

        return result.contentAs(0, String.class);
    }

    @Override
    public void changeDisplayName(
            String customerId,
            String newName,
            long expectedCas) {

        collection.mutateIn(
                customerId,
                List.of(MutateInSpec.upsert(
                        "profile.displayName", newName)),
                mutateInOptions().cas(expectedCas));
    }
}
~~~

This is an **illustrative skeleton**: the application layer must verify tenant/permissions and pass `expectedCas` from a read that returned a valid CAS; `readDisplayName` currently returns only a string and thus **does not provide CAS**. In a real application, if updates use optimistic locking, change the read contract to a DTO containing both value and CAS.

Benefits:

- Controllers and services remain unaware of SDK APIs.
- The specialized access path is isolated in a single adapter.
- The implementation can be swapped back to Template if framework support improves.
- Unit tests can easily mock the port while integration tests focus on Couchbase.
- Error mapping, timeouts, metrics, retries, and security are enforced consistently.

### Refining the Contract to Include Valid CAS

~~~java
public record DisplayNameSnapshot(
        String value,
        long cas) {}

public interface CustomerProfilePort {
    DisplayNameSnapshot read(String customerId);

    void replaceName(
            String customerId,
            String name,
            long expectedCas);
}
~~~

The adapter can read CAS via KV `GetResult.cas()` or the corresponding metadata from a sub-document lookup depending on the SDK used. **Never fabricate CAS on the client**, never derive CAS from `updatedAt`, and never reuse a stale token after another mutation.

## 20. Spring Configuration: Using the Managed Connection

Spring Data Couchbase typically configures a `Cluster` and SDK connection infrastructure. Per Spring Data documentation, the SDK can be accessed directly through beans exposed by the Couchbase configuration.

Lifecycle principles:

- Use a `Cluster` injected via **dependency injection** from the managed configuration.
- Never call `Cluster.connect(...)` inside individual repository methods.
- Never close the application's shared `Cluster` after each request.
- Reuse `Bucket`/`Scope`/`Collection` handles appropriately.
- Centralize timeouts, TLS, credentials, observability, and connection management.
- For multi-tenant setups with multiple buckets/collections, use a controlled registry/config instead of taking collection names directly from user URLs.

Constructor injection example:

~~~java
import com.couchbase.client.java.Cluster;
import org.springframework.stereotype.Component;

@Component
public final class SdkCustomerGateway {
    private final Cluster cluster;

    public SdkCustomerGateway(Cluster cluster) {
        this.cluster = cluster;
    }

    // Methods using the existing cluster/collection.
}
~~~

Whether the `Cluster` bean is available, its scope, and how it is exposed depend on the project's **Spring Boot/Spring Data Couchbase configuration**. If the current setup does not expose the expected bean, create integration configuration consistently rather than spinning up an unmanaged second connection just to work around DI.

## 21. Authorization and Multi-Tenancy: The SDK Does Not Filter for You

This is the biggest risk when writing raw SDK SQL++.

A Repository may have query methods that routinely include type filters or service-level checks. When code is rewritten with the SDK:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE;
~~~

If `tenantId` is omitted, the SDK can return customers belonging to other tenants.

Ensure that:

1. You obtain the tenant from the **authenticated context**—never trust a client-supplied `tenantId`.
2. Every query, including `COUNT`/`EXPLAIN` in internal tools, obeys tenant and permission boundaries when touching real data.
3. If a collection stores multiple document types, add the exact type predicate matching stored data; do not expect Spring Data's `#{#n1ql.filter}` to apply automatically to raw SDK SQL++.
4. Key-based KV operations also require access checks. Knowing a document key **does not mean the caller is authorized to read it**.
5. If keys encode the tenant, enforce key/tenant rules and authorization; do not merely trust a user-supplied prefix.
6. Never allow clients to concatenate bucket, scope, collection, sort fields, or arbitrary SQL++ expressions.
7. Audit who executed each mutation, on which tenant, on which resource, and whether it succeeded.

Bind parameters prevent **values** from turning into query syntax, but they **do not replace authorization** and cannot bind every identifier or structural SQL++ clause.

## 22. Errors, Timeouts, and Retries Must Follow Policy

The SDK surfaces more failure modes closer to the application:

| Error Category | Example | Handling Approach |
| --- | --- | --- |
| Not found | `get`/`lookupIn` on a missing key | Map to domain not-found; consider avoiding existence disclosure |
| Path error | Invalid or missing sub-document path | Map to validation or data corruption depending on context |
| CAS mismatch | `replace/mutateIn` with stale expected CAS | Return conflict or re-read/merge per business rules |
| Timeout | Uncertain whether server processed the request | Never blindly retry non-idempotent mutations |
| Durability ambiguity | Mutation may or may not have reached durability | Enforce a verification/reconciliation policy |
| Mapping | Missing JSON field or mismatched type | Validate/migrate; never silently return a broken DTO |
| Query/index | Missing index or query syntax/runtime error | Inspect `EXPLAIN`, deploy index, and roll back appropriately |
| Permission | Missing RBAC privilege or wrong tenant | Block access, audit, never fall back to broader permissions |

**Never use** `catch (Exception) { return null; }` for all errors. Query failures, missing valid documents, and permission errors must be distinguished.

### Retries

- KV `get` is a read and can be retried within bounds per SDK/policy.
- Conditional mutations with CAS must handle conflicts according to domain rules.
- Counter increment/append operations have side effects; retrying after a timeout can duplicate the effect.
- SDK transactions have their own retry behavior; callbacks must not execute external side effects without an outbox or idempotency.
- Set meaningful timeouts and observe operation/client context IDs for tracing.

In practice, verify the exact SDK version to classify ambiguous vs. unambiguous errors and retryability—do not build an unbounded retry loop outside the SDK.

## 23. Performance: Measure Fairly Before Concluding the SDK Is Better

A fair comparison requires equivalent semantics:

| Comparison | Equivalence to Preserve |
| --- | --- |
| Repository `findById` vs. SDK `get` | Same key, data, serialization/mapping, consistency |
| Full-document entity vs. SDK `lookupIn` | Same required fields; explicitly account for intentional payload reduction |
| Template SQL++ vs. SDK `query` | Same SQL++, index, scan consistency, params, projection |
| Entity replace vs. `mutateIn` | Same business invariants, CAS, TTL, and auditing |
| Blocking vs. reactive | Same concurrency, thread pool, workload, and server resources |

Measure:

- Client-side p50, p95, and p99 latency.
- Couchbase request count and requests per second.
- Payload bytes and document sizes.
- Application CPU, heap, and GC overhead.
- SQL++ index entries scanned, Fetch, Order, and query duration.
- Rate of CAS conflicts, timeouts, retries, and ambiguous results.
- Converter/mapping cost if actually significant.
- Data correctness and post-mutation consistency.

**Different APIs with different semantics do not make a fair benchmark.** For instance, SDK `lookupIn` fetching a single field faster than Repository `findById` loading the full entity shows the benefit of **reading less data**, not that the entire SDK is inherently faster.

## 24. Index Design When Writing Raw SQL++

SDK queries still run SQL++ and require appropriate indexes:

~~~sql
EXPLAIN
SELECT META(c).id AS id,
       c.fullName AS fullName
FROM `shop`.`crm`.`customers` AS c
WHERE c.tenantId = "tenant-01"
  AND c.active = TRUE
ORDER BY c.fullName ASC, META(c).id ASC
LIMIT 20;
~~~

Candidate index:

~~~sql
CREATE INDEX ix_customers_tenant_active_name
ON `shop`.`crm`.`customers` (
    tenantId,
    active,
    fullName
);
~~~

This index must be **verified with `EXPLAIN`**; do not assume it covers every field, satisfies the `META(c).id` sort order, or achieves pagination pushdown. With `JOIN`, `UNNEST`, or `GROUP BY`, operators can trigger `Fetch`/`Order` and large intermediate row sets.

Ask:

1. Are the tenant/active predicates supported by an index scan?
2. Does the query need to Fetch the document body for projection?
3. Is sorting satisfied by the index, or must the Query Service re-sort?
4. Are `LIMIT`/`OFFSET` pushed down where applicable?
5. How many index entries are scanned relative to returned rows?
6. Does the query require a consistency level that increases latency?
7. Does the new index introduce unexpected write amplification?

Do not use the SDK just to "avoid" a necessary index: the SQL++ query path does not remove that requirement.

## 25. Checklist Before Approving an SDK Adapter

### Technical Decision

- [ ] Clearly state the use case and access unit: document key, nested path, query result, or transaction.
- [ ] Provide evidence that Repository is insufficient: API/test/behavior or version limitation.
- [ ] Tried Template or an appropriate Spring Data solution first.
- [ ] If motivated by performance, provide before/after benchmarks with matching semantics.
- [ ] Keep SDK usage to the smallest scope without leaking `Cluster`/`Collection` into the domain.
- [ ] Document a plan to return to higher abstractions when framework support improves.

### Correctness and Data

- [ ] Document body schema, `@Field`, converters, and type discriminators match other writers.
- [ ] Document keys, scope, collection, and tenant are resolved safely.
- [ ] CAS/`@Version` rules are preserved on concurrent writes.
- [ ] TTL/expiry is set or preserved according to business rules.
- [ ] Durability and consistency choices are justified.
- [ ] Mutations with side effects have retry/idempotency policies.
- [ ] Partial result projections are never used to replace a full document body.

### Operations

- [ ] SDK `Cluster` is injected via DI with centralized lifecycle management.
- [ ] Reactive paths never block the event loop.
- [ ] Timeouts, error mapping, metrics, tracing, and PII-safe logs are in place.
- [ ] `EXPLAIN`/profiling is documented for critical SQL++ queries.
- [ ] Integration tests run against the pinned Couchbase Server/Java SDK/Spring Data versions.
- [ ] Tests cover concurrent writers, tenant authorization, TTL expiration, and retries.
- [ ] Ownership and upgrade path are documented to prevent an unbounded SDK wrapper layer.

## 26. Mandatory Tests When Mixing Repository and SDK

A useful integration test suite should run against real Couchbase, not merely mocked SDK calls.

### Test A — Same Document Through Both Paths

1. Repository saves a `Customer` entity with `@Id`, `@Version`, and `@Field("display_name")`.
2. SDK `get` verifies the stored body contains the exact `display_name` key.
3. SDK `lookupIn` reads the target nested path.
4. SDK `mutateIn` updates a business field.
5. Repository reads the entity back and verifies the converter parses the updated field properly.
6. Repository modifies the document and SDK `get` verifies the updated body and metadata.

If the two paths produce differing schemas, the adapter is not complete just because each path passes in isolation.

### Test B — CAS Conflict

~~~text
Given  KV get reads CAS=A
When   another writer mutates the document -> CAS=B
And    the adapter calls replace/mutateIn with expected CAS=A
Then   a conflict error is returned without silently overwriting
~~~

Also test retry handling after conflict per domain rules; if merging is invalid, the service must return a conflict rather than an unintended "last write wins."

### Test C — TTL

~~~text
Given  a document has a policy-defined expiry
When   the SDK adapter updates or replaces it
Then   the expiry still matches the chosen policy
And    the document expires at the expected time
~~~

Do not check only JSON body fields; TTL is a lifecycle property.

### Test D — Auth/Multi-Tenancy

- A user in tenant A cannot KV-get a tenant B document simply by knowing its key.
- Raw SDK SQL++ enforces `tenantId` and type discriminator properly.
- Count/aggregate queries do not accidentally include other tenants.
- Collection/field names from requests cannot be injected into arbitrary SQL++ syntax.

### Test E — Load and Resilience

- Compare full-entity read against sub-document read on large documents.
- Measure request latency across different durability levels.
- Simulate timeouts/retries and verify counters/appends do not duplicate effects outside policy.
- For the reactive SDK, verify zero `block()` calls and bounded concurrency.
- For SQL++, compare `EXPLAIN` plans and scanned index entries before/after query or index tuning.

## 27. Hands-On Exercise

Design a customer listing and customer profile module with two use cases:

**Use Case 1 — Standard CRUD**

~~~text
createCustomer(customer)
findCustomerById(id)
findActiveCustomers(pageable)
~~~

Requirement: use Repository/Template while preserving entity mapping, validation, and proper pagination. Do not write an SDK adapter just to replicate standard CRUD.

**Use Case 2 — Updating a Single Field in a Large Profile**

~~~text
changeDisplayName(customerId, expectedCas, newDisplayName)
~~~

Requirements:

1. Explain why `mutateIn` may fit better than full-document read–modify–replace.
2. Build a dedicated domain port and SDK adapter for this operation.
3. Read the real CAS from KV; enforce the CAS condition when optimistic locking is required.
4. Ensure the field path matches the schema and that parent paths exist.
5. Verify tenant and access permissions prior to mutation.
6. Test concurrent writers and path errors.
7. Verify TTL before and after the mutation.
8. Compare latency, network payload, and semantics against a Template implementation.
9. Prove Repository can read back the document modified by the SDK.
10. Write a short **Architecture Decision Record (ADR)**: problem, options, evidence, tradeoffs, and rollback plan.

**Use Case 3 — Custom Reporting SQL++**

Create a query returning a `CustomerCard` DTO or per-tenant statistics. Try `@Query`/Template first; only write SDK `Cluster.query(...)` if you demonstrate that the existing abstraction cannot support the required shape or options. Choose scan consistency, bind parameters, and inspect `EXPLAIN`.

### Self-Check Questions

1. Why should "the SDK is lower-level" never be used as proof of better performance?
2. How do Repository and Template differ in control level and mapping?
3. Are durability and `REQUEST_PLUS` SDK-only features? Why or why not?
4. How does `lookupIn` differ from a SQL++ projection when the document ID is already known?
5. When using `mutateIn` on two paths in the same document, what is the scope of atomicity?
6. When should you pass CAS to `mutateIn`, and when might an atomic command suffice?
7. What happens if the SDK writes field `displayName` while the Spring Data entity uses `@Field("display_name")`?
8. Why does `collection.upsert` with raw JSON not automatically apply entity TTL or auditing annotations?
9. Why is knowing a document key insufficient authorization for a KV get?
10. Does using `Cluster.query(...)` eliminate the need for secondary indexes?
11. Why can retrying a counter increment after a timeout be dangerous?
12. What is the risk of mixing an external Repository operation inside an SDK transaction callback?
13. When do you need a dedicated snapshot/export rather than just raising scan consistency?
14. Should a good SDK adapter expose `Collection` or domain methods? Why?
15. What evidence should be required before merging a change that migrates from Template to the SDK?

## 28. Official Documentation

- [Spring Data Couchbase — Template & direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): Template as a layer below Repository, fluent operations, durability/consistency, and SDK access.
- [Spring Data Couchbase — Couchbase Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): repository methods, `@Query`, entity mapping, and pagination.
- [Spring Data Couchbase — Object Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Id`, field mapping, metadata, and converters.
- [Couchbase Java SDK — KV Data Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `get`, `insert`, `replace`, `upsert`, CAS, expiry, and durability.
- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): `lookupIn`, `mutateIn`, CAS, single-document atomicity, and path operations.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): query parameters, `QueryOptions`, scan consistency, and result rows.
- [Couchbase Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions.html): SDK transaction semantics and limitations.
- [Couchbase Java SDK — Reactive APIs](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-async-apis.html): blocking/async/reactive and threading.
- [Couchbase Server — EXPLAIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/explain.html): analyzing SQL++ query plans.

**Version cross-check:** Spring Data Couchbase, Spring Boot, Couchbase Java SDK, and Couchbase Server may add/remove capabilities or change APIs. When concluding that "Template is insufficient," anchor the assessment to the **pinned versions, actual requirements, and a proving test**. This article does not assume every SDK capability mentioned above is absent from Repository/Template.

> **Key Takeaway:** Use **Repository** to express standard entity operations, use **Template** when you need greater flexibility while retaining Spring Data mapping, and use the **Java SDK directly with intent** when you need specific operations, options, or query shapes that the upper two layers do not adequately satisfy. The SDK does not exempt you from mapping, TTL, CAS, tenant authorization, consistency, retries, and operations; encapsulate it behind a domain port and verify it with integration tests.
