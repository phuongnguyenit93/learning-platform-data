# Identifying Legacy APIs and Examples From Older SDK and Spring Data Generations

## 1. The Problem: Last Year's Correct Example May Break Today's Dependencies

In the **SPRING_DATA_COUCHBASE** module, we build Couchbase data-access layers with Spring Data—from document mapping, repositories, `CouchbaseTemplate`, and SQL++ to buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs. When reading a blog post, Stack Overflow answer, or legacy codebase, it is common to run into snippets that look completely reasonable:

```java
// Historical Java SDK 2.x code, NOT the SDK 3.x API.
JsonDocument document = JsonDocument.create(
    "order::1001",
    JsonObject.create().put("state", "READY"));

bucket.upsert(document);
JsonDocument loaded = bucket.get("order::1001");
```

Or:

```java
// Historical Spring Data Couchbase 3.x code,
// NOT recommended for Spring Data 4+/5+/6+.
couchbaseTemplate.save(order);
```

Both may have been **completely valid examples in their original library generation**, rather than code you can paste verbatim into a modern application. Renaming one class or import is not enough: newer APIs change where operations live, result types, error handling, the reactive engine, configuration, repository queries, and certain data semantics.

This lesson teaches **how to identify and classify legacy sources**, rather than claiming every old API is “wrong.” If a project still runs SDK 2 or Spring Data Couchbase 3, those examples may compile fine. You need to know **which generation it belongs to**, **which versions your real app runs**, and **whether/how migrating is appropriate**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Couchbase Server version**, **Java SDK version**, **Spring Data Couchbase version**, **Spring Boot version**, and **Spring Data Commons version**.
2. Inspect imports, dependencies, classes, and methods to tell SDK 2.x apart from SDK 3.x.
3. Recognize Spring Data Couchbase **3.x → 4.x** shifts, especially configuration, annotations, fluent Template APIs, and repository queries.
4. Explain why SDK 3 moved KV to `Collection`, Query to `Cluster`, and introduced `GetResult`/`MutationResult`.
5. Distinguish SDK 2's legacy RxJava 1 from SDK 3's Reactor `Mono`/`Flux` and `CompletableFuture`.
6. Identify legacy Sub-document builders, `N1qlQuery`, Views, Query DSL, and counter APIs.
7. Read SQL++ examples by checking bucket/scope/collection keyspaces, parameter binding, and index/query consistency.
8. Verify actually supported APIs against **resolved dependencies** rather than guessing from “current” docs.
9. Build a migration checklist covering mapping, CAS, expiry, durability, auditing, retries, and error semantics.
10. Write compatibility tests proving new code preserves storage contracts and business behavior.

## 2. Four Version Labels That Must Be Read Separately

The phrase “Couchbase 4” is ambiguous: it could mean Spring Data Couchbase 4, Couchbase Server 4, another Java SDK version, or a blog written in 2024.

| Component | Role | What does it NOT tell you? |
| --- | --- | --- |
| **Couchbase Server** | Data/Query/Index services, storage, scopes/collections, transaction features | Does not tell you which Java SDK/imports are used. |
| **Couchbase Java SDK** | `Cluster`/`Bucket`/`Collection` APIs, KV, SQL++, reactive/async, serializers, exceptions | Does not dictate every Spring Data method. |
| **Spring Data Couchbase** | Entity mapping, `CouchbaseRepository`, `CouchbaseTemplate`, auditing, query derivation | Major number does not match Java SDK or server major numbers. |
| **Spring Boot** | Dependency management, starters, auto-configuration, lifecycle, metrics | Never infer Spring Data major version from an article title alone. |
| **Spring Data Commons** | Base repository contracts, `@Id`, `@Version`, events, auditing | Does not provide direct Couchbase SDK operations. |
| **JDK/Project Reactor** | Runtime/syntax, `Mono`/`Flux`, scheduling | Does not prove the server supports new features. |

**Rule:** migration advice is valid only when you know **the exact resolved version tuple** and the capabilities of the deployed Couchbase Server.

### 2.1. Definite Historical Milestones

- Java SDK **2.x → 3.x** was a **breaking API overhaul**: removed SDK `Document` wrappers, routed KV through `Collection`, changed Query/results/options, switched RxJava to Reactor, and replaced environments. Couchbase publishes a dedicated migration guide.
- Spring Data Couchbase **3.x → 4.x** upgraded the underlying Java SDK 2 → 3, redesigned `Template` around a fluent API, and changed several annotations/imports, repository queries, and configurations. Official migration documentation exists.
- Spring Data 5.x/6.x continued evolving. Never assume a new method shown in 6.x docs exists in Spring Data 4.0.
- Scopes and collections became full server features in Couchbase Server **7.0**; Java SDK 3 introduced these abstractions beforehand. On older servers lacking collections, use `defaultCollection()` per SDK guidance.

### 2.2. An Unversioned Example Is Weak Evidence

If an article merely says “Use Couchbase SDK” without a `pom.xml`, package imports, Javadoc version, or publish/update date, tag it **UNVERIFIED**. Many methods keep similar names across major versions while **changing receiver, parameters, return types, or error semantics**.

## 3. Identification Workflow Before Copying Any Snippet

```mermaid
flowchart TD
    A["Encounter snippet / blog / Stack Overflow"] --> B["Inspect imports + dependencies + publish date"]
    B --> C{"Has JsonDocument / RxJava / Bucket KV?"}
    C -->|"Yes"| D["Suspect Java SDK 2.x"]
    C -->|"No"| E{"Collection + GetResult + Reactor?"}
    E -->|"Yes"| F["Suspect Java SDK 3.x"]
    E -->|"No"| G["Insufficient evidence: check API/Javadoc"]
    D --> H["Consult SDK migration guide"]
    F --> I["Check exact SDK 3 minor release"]
    G --> I
    H --> J["Verify resolved Spring Data/Boot versions"]
    I --> J
    J --> K["Build adapter + contract tests"]
    K --> L["Adopt only once storage + semantics match"]
```

Separate two questions:

1. **Which stack was the example written for?**
2. **Which stack does your project actually run?**

Even within the same major version, a `current` example may rely on a minor-release API or server feature your cluster lacks.

## 4. Inspect Packages and Imports: More Reliable Than Variable Names

The class names below are **indicators**, not a 100%-certain heuristic:

| Clue in code | Likely generation | What to verify |
| --- | --- | --- |
| `com.couchbase.client.java.document.JsonDocument` | Java SDK 2.x | SDK 3 KV dropped `Document` wrappers. |
| `com.couchbase.client.java.document.RawJsonDocument` | Java SDK 2.x | SDK 3 uses `RawJsonTranscoder` when needed. |
| `com.couchbase.client.java.env.DefaultCouchbaseEnvironment` | Java SDK 2.x | SDK 3 uses `ClusterEnvironment`. |
| `com.couchbase.client.java.query.N1qlQuery` | Java SDK 2.x query API | SDK 3 uses `cluster.query(statement, options)`. |
| `com.couchbase.client.java.subdoc.MutateInBuilder` | SDK 2 sub-document builder | SDK 3 uses a list of `MutateInSpec`. |
| `rx.Observable`, `rx.Single`, `rx.Completable` in Couchbase code | SDK 2 reactive stack | SDK 3 `.reactive()` uses Reactor. |
| `com.couchbase.client.java.document.json.JsonObject` | Java SDK 2.x | `JsonObject` moved packages in SDK 3. |
| `com.couchbase.client.java.json.JsonObject` | Java SDK 3.x | Distinguish from SDK 2's `document.json` package. |
| `com.couchbase.client.java.kv.GetResult` | Java SDK 3.x | Verify `Collection` receiver and imports. |
| `com.couchbase.client.java.kv.MutateInSpec` | Java SDK 3.x | Sub-document spec API. |
| `com.couchbase.client.java.env.ClusterEnvironment` | Java SDK 3.x | Updated environment/options. |
| `org.springframework.data.couchbase.core.mapping.Document` | Multiple Spring Data generations | Insufficient alone to distinguish 3.x from 4+. |
| `org.springframework.data.couchbase.repository.Query` | Spring Data 4+ repository `@Query` path | Check imports and resolved module. |
| `org.springframework.data.couchbase.core.query.Query` (old annotation) | Spring Data 3.x-style | Annotation moved packages in 4.x migration. |

**Watch out:** in modern Spring Data, `@Id` lives in `org.springframework.data.annotation.Id`, and `@Field` lives in `org.springframework.data.couchbase.core.mapping.Field`. When two classes share a name on a classpath, IDEs easily auto-import the wrong one.

### 4.1. Never Just Grep for a Generic Word

Searching for `Cluster`, `Bucket`, `Document`, or `Query` alone is noisy. `Bucket` remains valid in SDK 3 for bucket management and `bucket.scope`/`defaultCollection`, Spring Data `@Document` still exists, and SQL++ is still called N1QL in older docs.

Combine **full package + receiver type + return type + version metadata** before drawing conclusions.

## 5. SDK 2 vs. SDK 3 Matrix: Where Operations Moved

| Capability | Historical SDK 2.x | SDK 3.x |
| --- | --- | --- |
| KV get/insert/upsert/replace/remove | `Bucket.get/insert/upsert/replace/remove` | `Collection.get/insert/upsert/replace/remove`. |
| KV existence | `Bucket.exists` | `Collection.exists`. |
| Replicas | `Bucket.getFromReplica` | `Collection.getAnyReplica` or `getAllReplicas`. |
| Lock/touch | `Bucket.getAndLock/getAndTouch/touch` | Corresponding `Collection` methods. |
| Sub-document | `Bucket.lookupIn/mutateIn` builders | `Collection.lookupIn/mutateIn` with spec lists. |
| Binary append/prepend | `Bucket.append/prepend` | `collection.binary().append/prepend`. |
| KV binary counter | `Bucket.counter` | `collection.binary().increment/decrement`. |
| SQL++/N1QL | `bucket.query(N1qlQuery...)` | `cluster.query(statement, QueryOptions)`. |
| Analytics | Legacy bucket-level query | `cluster.analyticsQuery(...)`. |
| Search | Legacy bucket-level API | `cluster.searchQuery(...)` (check exact API per version). |
| Query index management | Legacy BucketManager/ClusterManager | `cluster.queryIndexes()` and `QueryIndexManager`. |
| KV return values | `JsonDocument` or `Document` subtype | `GetResult`, `MutationResult`, `ExistsResult`. |
| Environment | `CouchbaseEnvironment` / `DefaultCouchbaseEnvironment` | `ClusterEnvironment` / builder. |
| Reactive | RxJava 1 SDK integration | Reactor `Mono`/`Flux` under `.reactive()`. |
| Async | AsyncBucket/Rx-era APIs | `.async()` returning `CompletableFuture`. |

**Caution:** these rows map API locations, **not identical semantics**. Binary counters and JSON path increments serve different storage models; `Collection.defaultCollection()` is not equivalent to a new tenant scope.

## 6. SDK 2: `JsonDocument` → SDK 3: `GetResult`/`MutationResult`

### 6.1. Historical SDK 2.x Code

```java
// HISTORICAL SDK 2.x — for recognition only.
JsonDocument doc = JsonDocument.create(
    "order::1001",
    JsonObject.create().put("state", "READY")
);

bucket.upsert(doc);

JsonDocument loaded =
    bucket.get("order::1001");

String state =
    loaded.content().getString("state");

long oldCas = loaded.cas();
```

Signatures to spot:

- `JsonDocument.create(id, JsonObject)`.
- `bucket.upsert(document)`, `bucket.get(id)`.
- `content()` returns payload, `cas()` lives on the document wrapper.

### 6.2. SDK 3.x: Key as Parameter, Separate Result Objects

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutationResult;

Cluster cluster = Cluster.connect(
    connectionString, userName, password
);
Bucket bucket = cluster.bucket("shop");
Collection orders = bucket.defaultCollection();

MutationResult saved = orders.upsert(
    "order::1001",
    JsonObject.create().put("state", "READY")
);

GetResult loaded = orders.get("order::1001");
String state =
    loaded.contentAsObject().getString("state");

long readCas = loaded.cas();

// Cluster/environment lifecycle is framework-managed in
// Spring Boot; standalone examples should disconnect when finished.
```

**Never** try calling `saved.content()` as if `MutationResult` were a full document. In SDK 3, result types return only operation metadata such as `cas()`; reading payloads requires `get` or `lookupIn`.

### 6.3. Less Obvious Behavioral Shifts

- `bucket.defaultCollection()` targets **`_default._default`**, never automatically routing to `shop.sales.orders`.
- Result CAS is an opaque token; never increment it manually.
- Uses the SDK's `JsonObject` serializer; raw Java SDK calls do not run Spring Data's `MappingCouchbaseConverter`.
- SDK 3 opens buckets lazily; connection errors may surface on the first operation rather than at `cluster.bucket()`.
- In production, load username/password from a secrets manager; never hardcode them as in examples.
- Never call `cluster.disconnect()` inside each repository method.

## 7. Scopes/Collections: Same Key Name Can Point to Different Data

SDK 2 typically exposed only bucket-level keyspaces. SDK 3 makes namespaces explicit:

```java
Bucket shop = cluster.bucket("shop");
Collection orders = shop
    .scope("sales")
    .collection("orders");
```

Compare with:

```java
Collection defaultOrders =
    shop.defaultCollection();
```

These two collections are **not the same location by default**.

### 7.1. Critical Migration Pitfall

If legacy data lives in the default collection and you change code to `scope("sales").collection("orders")`, the app will see `DocumentNotFoundException` even though keys still exist. The cause is **changed routing**, not automatic data migration.

### 7.2. When the Server Lacks Full Collections Support

SDK migration guides note that Collections became standard in Server 7.0. Against older clusters lacking custom scopes/collections, use `defaultCollection()` per guidance; never assume calling `.scope(...)` in SDK 3 auto-provisions server namespaces.

### 7.3. Keyspace Migration Takes More Than a Java Diff

- Provision scopes/collections via admin tools or IaC.
- Configure matching RBAC permissions.
- Copy, dual-write, or migrate documents per business rules.
- Update indexes and SQL++ keyspaces.
- Switch Repository, Template, and SDK routing.
- Verify TTL, CAS, uncorrupted data, and type hints.
- Measure queries/CRUD and rehearse a rollback plan.

## 8. Old Overloaded Options → `GetOptions`/`UpsertOptions`

### 8.1. Before: Timeout Overloads

```java
// Historical SDK 2.x.
JsonDocument loaded =
    bucket.get("order::1001", 5, TimeUnit.SECONDS);
```

### 8.2. After: Options Objects and `Duration`

```java
import java.time.Duration;
import com.couchbase.client.java.kv.GetOptions;

GetResult loaded = orders.get(
    "order::1001",
    GetOptions.getOptions()
        .timeout(Duration.ofSeconds(5))
);
```

Optional parameters now live on `*Options` builders instead of combinatorial overloads. When migrating:

1. Compare old and new default timeouts.
2. Never confuse milliseconds, seconds, and `Duration`.
3. Verify which exact operations support `expiry`, `preserveExpiry`, `durability`, and `cas`.
4. Cap overall deadlines when SDK retries are active.
5. Never just bump timeouts higher to “silence errors”; inspect p95/p99 latency and root causes.

## 9. CouchbaseEnvironment → ClusterEnvironment

### 9.1. Legacy Code Clues

```java
// Historical SDK 2.x; do not copy to SDK 3.x.
CouchbaseEnvironment env =
    DefaultCouchbaseEnvironment.builder()
        .kvTimeout(TimeUnit.SECONDS.toMillis(5))
        .build();
```

### 9.2. SDK 3.x

```java
import java.time.Duration;
import com.couchbase.client.java.env.ClusterEnvironment;
import com.couchbase.client.java.env.TimeoutConfig;

ClusterEnvironment environment =
    ClusterEnvironment.builder()
        .timeoutConfig(
            TimeoutConfig.kvTimeout(
                Duration.ofSeconds(5)))
        .build();
```

If creating a standalone `ClusterEnvironment`, the app must manage its lifecycle per contract (disconnect cluster, then shut down environment); in Spring Boot, let configuration beans manage shared resources rather than constructing environments or clusters per call.

### 9.3. Not Every Field Maps 1-to-1

Config options from `DefaultCouchbaseEnvironment` (endpoint counts, thread pools, SSL, timeouts, retry strategies) may have been:

- Renamed.
- Moved into `IoConfig`/`TimeoutConfig`/`SecurityConfig`.
- Given different semantics.
- Removed entirely.
- Managed differently by the new SDK core.

Never blindly convert `.kvEndpoints(x)` to `.numKvConnections(x)` ignoring connection limits and behavior. Consult the **Environment Options Reference** table in the migration guide for your exact SDK minor version.

## 10. Authentication: Old Bucket Passwords vs. Modern RBAC

SDK 2 supported older clusters using bucket-level passwords. SDK 3 supports only RBAC per the migration guide. Connection API:

```java
Cluster cluster = Cluster.connect(
    connectionString,
    userName,
    password
);
```

In production:

- Keep secrets outside source code.
- Grant least-privilege RBAC across buckets/scopes/collections and Query/Index as needed.
- Enforce TLS and proper credential/certificate policies.
- Never use `Administrator` in applications just because an old blog post did.
- Check backup/restore/bootstrap configs; fixing auth is more than a method rename.

Very old docs showing `Cluster.connect("host", "bucket", "bucket-password")` reflect obsolete auth semantics; confirm API signatures and cluster versions before running anything.

## 11. Bootstrap Became Lazy: Errors Surface Later

In SDK 2, certain resource failures appeared right when opening a bucket. SDK 3 made bootstrap lazy so `cluster.bucket("name")` returns a handle immediately while network readiness and errors surface on actual operations.

```java
Bucket b = cluster.bucket("shop"); // Does not prove keyspace is reachable.
Collection c = b.defaultCollection();
GetResult result = c.get("health::probe"); // May timeout or fail.
```

**Never** rely on `bucket(...)` alone as a health check. For readiness, use diagnostic/ping/`waitUntilReady` APIs per SDK version and check the exact services and collections required.

### 11.1. Exception Behavior Also Changed

SDK 3 uses `CouchbaseException`/`ErrorContext` and proactive retries. Errors that previously failed fast may now retry until timeout. Check:

- Specific exception classes, never parsing message strings.
- `AmbiguousTimeoutException` vs. `UnambiguousTimeoutException` on writes.
- CAS mismatches requiring a fresh state read.
- What the SDK already retried so services don't layer unbounded retries on top.
- `ErrorContext` can expose document keys, SQL statements, or endpoints; never log it raw to broadly accessible dashboards.

## 12. SDK 2 Sub-Document Builders → SDK 3 Spec Lists

### 12.1. Historical Builder Style

```java
// Historical Java SDK 2.x.
bucket.mutateIn("order::1001")
    .upsert("shipping.tracking_code", "VN123456")
    .execute();
```

Some older variants also chain `MutateInBuilder.upsertDocument(true)`, `.insert(...)`, and `.execute()`.

### 12.2. Modern `MutateInSpec` Style

```java
import java.util.List;
import com.couchbase.client.java.kv.MutateInSpec;
import com.couchbase.client.java.kv.MutateInResult;

MutateInResult changed = orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.upsert(
            "shipping.tracking_code", "VN123456"),
        MutateInSpec.replace(
            "shipping.status", "SHIPPED")
    )
);

long newCas = changed.cas();
```

When you need to create the document if absent (the old builder `upsertDocument(true)` semantics), the SDK migration guide uses `MutateInOptions.storeSemantics(StoreSemantics.UPSERT)`; **this differs from** `MutateInSpec.upsert` on an inner path.

### 12.3. Two Distinct Meanings of “Upsert”

- `MutateInSpec.upsert("path", value)`: inserts or updates a **path inside an existing target document**.
- `MutateInOptions.storeSemantics(StoreSemantics.UPSERT)`: controls **whether the outer document gets created if missing**, per operation/server support.

Confusing these turns requests that used to create missing documents into `DocumentNotFound`, or accidentally creates documents when business rules allow updates only.

### 12.4. Do Not Break Atomicity When Migrating

All specs inside **one `mutateIn`** execute atomically on that document. Splitting an old builder into three separate `mutateIn` calls introduces partial updates and concurrency races. Keep spec counts within SDK/server limits (typically 16 max), check CAS, and handle errors properly.

## 13. Binary Counters Differ From JSON Path Increments

An SDK 2 blog might show:

```java
// Historical SDK 2.x: bucket.counter(...)
// Dedicated binary key-value counter, NOT a nested JSON field.
```

SDK 3 groups binary/non-JSON operations under:

```java
// SDK 3.x: dedicated binary KV.
orders.binary().increment(counterKey);
```

When targeting **a JSON field** such as `stats.views`, use Sub-document:

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.increment("stats.views", 1)
    )
);
```

These two examples use **different storage representations**: a binary counter document is not a JSON document holding a counter field. Never replace `bucket.counter(key)` with `mutateIn(key, "counter")` if the old key holds a binary counter rather than JSON; run a data migration or dual-read instead.

### 13.1. Raw Append Also Differs From Array Append

`collection.binary().append(...)` appends raw bytes to an appropriate binary/string document; `MutateInSpec.arrayAppend(...)` appends elements **to a JSON array** at a path. Legacy posts mentioning “append” may mean raw strings/bytes; check the receiver class and content type.

## 14. Raw JSON, Serializers, and Transcoders

SDK 2 used `Document` subclasses to pick encodings:

| SDK 2 | SDK 3 handling |
| --- | --- |
| `JsonDocument`/`JsonArrayDocument` | Default JSON serialization/transcoding. |
| `RawJsonDocument` | `RawJsonTranscoder.INSTANCE` for pre-encoded JSON bytes. |
| `StringDocument` | `RawStringTranscoder` when matching storage contracts. |
| `ByteArrayDocument`/`BinaryDocument` | `RawBinaryTranscoder`. |
| `SerializableDocument` | `SerializableTranscoder` in verified compatible cases. |
| `LegacyDocument` | Removed; do not keep fragile compatibility hacks. |

Raw JSON example in SDK 3:

```java
import java.nio.charset.StandardCharsets;
import com.couchbase.client.java.codec.RawJsonTranscoder;
import com.couchbase.client.java.kv.UpsertOptions;

byte[] bytes = "{\"state\":\"READY\"}"
    .getBytes(StandardCharsets.UTF_8);

orders.upsert(
    orderId,
    bytes,
    UpsertOptions.upsertOptions()
        .transcoder(RawJsonTranscoder.INSTANCE)
);
```

**Storage semantics warnings:**

- `JsonObject` is not equivalent to Spring Data's entity converter. `MappingCouchbaseConverter` and `CouchbaseCustomConversions` operate at a different layer.
- Raw String, Binary, and JSON differ in content flags; SQL++ queries on non-JSON docs may behave differently.
- Never serialize `BigDecimal`/Money, `Instant`, enums, or booleans via “whatever the SDK picks” if the old schema used custom conversions.
- When migrating transcoders, test raw bytes, content flags, JSON types, and entity readbacks—not just `upsert` success.
- Raw SDK patches bypass Spring Data repository auditing and lifecycle callbacks.

## 15. N1QL and SQL++: Renaming the Language Is Not the Same as Changing the API

Couchbase called the query language **N1QL** in older docs and **SQL++** in newer docs. The name change alone does not invalidate old `SELECT` statements. The **SDK query execution API** is what changed substantially.

### 15.1. SDK 2 Query Objects

```java
// Historical SDK 2.x.
N1qlQueryResult result = bucket.query(
    N1qlQuery.simple(
        "SELECT * FROM `shop` LIMIT 10")
);

for (N1qlQueryRow row : result) {
    JsonObject value = row.value();
}
```

Indicators: `N1qlQuery`, `N1qlQueryResult`, `N1qlQueryRow`, `bucket.query(...)`.

### 15.2. SDK 3 Query Service on Cluster

```java
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.json.JsonObject;

String sql = """
    SELECT META(o).id AS orderId,
           o.state
    FROM `shop`.`sales`.`orders` AS o
    WHERE o.state = $state
    """;

QueryResult result = cluster.query(
    sql,
    QueryOptions.queryOptions()
        .parameters(
            JsonObject.create().put("state", "READY"))
        .readonly(true)
);

for (JsonObject row : result.rowsAsObject()) {
    String id = row.getString("orderId");
}
```

Differences:

- Queries moved from `bucket.query(N1qlQuery...)` to `cluster.query(sql, options)`.
- Bind parameters live inside `QueryOptions.parameters(...)`.
- Results expose `QueryResult.rowsAsObject()` and `metaData()`.
- `readonly(true)` is strictly for read-only SELECTs; never attach it to UPDATEs to force retries.
- On servers supporting scopes/collections, specify the three-level keyspace rather than just swapping `FROM bucket` names.
- Evaluate SQL++ indexes and `QueryScanConsistency.REQUEST_PLUS` for consistency vs. latency trade-offs.

### 15.3. `N1qlQuery.simple` Does Not Exist in SDK 3

A snippet using `bucket.query(N1qlQuery.parameterized(...))` cannot be fixed by swapping imports to `N1qlQueryResult`: SDK 3 removed that query wrapper altogether. Rewrite it as a SQL statement string + `QueryOptions`, check prepared query `adhoc(...)` settings if used, and verify named/positional parameters.

### 15.4. Legacy Query DSL

SDK 2 offered a fluent N1QL Query DSL. Migration guides note that the DSL was not carried into SDK 3; unofficial “migration kits” are **unsupported reference tools**. Prefer tested SQL++ statements with parameters over hand-copied unmaintained DSLs.

## 16. Query Errors: Do Not Look Only for `finalSuccess()`

SDK 2 code checked `N1qlQueryResult.finalSuccess()` or iterated `errors()` to detect failures. SDK 3 changed that behavior, typically throwing `CouchbaseException` on the query call or emitting error signals on reactive streams.

### 16.1. Legacy Code Clues

```java
// SDK 2.x-style pseudocode.
N1qlQueryResult result = bucket.query(query);
if (!result.finalSuccess()) {
    // Inspect result.errors().
}
```

### 16.2. Modern Code

```java
try {
    QueryResult result = cluster.query(sql, options);
    List<JsonObject> rows = result.rowsAsObject();
    // Business processing...
} catch (com.couchbase.client.core.error.CouchbaseException ex) {
    // Classify by type/category, not raw ErrorContext.
    throw ex;
}
```

`options`, `sql`, and imports are defined outside the snippet. Never turn a Query failure into `Collections.emptyList()` pretending “zero rows matched”: that masks outages and corrupts business logic.

`ErrorContext` may include document IDs, SQL statements, endpoints, or sensitive data; never log raw `ex.getMessage()` or `ex.context()` to broad dashboards.

## 17. Replica Read Semantics: `getFromReplica` Split in Two

SDK 2 offered `Bucket.getFromReplica` with `ReplicaMode`. SDK 3 uses:

```java
// Returns earliest available result from active or replicas per API semantics.
var one = orders.getAnyReplica(orderId);

// Collects results from available sources for application comparison.
var many = orders.getAllReplicas(orderId);
```

Never assume replica reads return the latest write; replicas can lag depending on consistency and durability. If SDK 2 code used `ReplicaMode.ALL` to reconcile copies, blindly switching to `getAnyReplica` **changes semantics**. Read the `getAllReplicas` guidance and aggregate explicitly when business logic needs it.

## 18. SDK 2 RxJava 1 → SDK 3 Reactor

| SDK 2 reactive | SDK 3 reactive | Equivalent |
| --- | --- | --- |
| `rx.Observable<T>` | `reactor.core.publisher.Flux<T>` | 0..N values. |
| `rx.Single<T>` | `reactor.core.publisher.Mono<T>` | Typically 0..1 value. |
| `rx.Completable` | `Mono<Void>` | Completion/error. |
| `bucket.async()` + Rx APIs | `collection.reactive()` | New Reactive SDK. |
| Legacy async | `collection.async()` | `CompletableFuture` API. |

### 18.1. Reactor Code

```java
import reactor.core.publisher.Mono;
import com.couchbase.client.java.kv.GetResult;

Mono<GetResult> operation =
    orders.reactive().get(orderId);

Mono<String> state = operation.map(result ->
    result.contentAsObject().getString("state")
);
```

**Do not confuse:** Spring Data reactive and SDK reactive both return `Mono`/`Flux`, yet do not share the same persistence pipeline. Raw `orders.reactive().mutateIn` does not automatically update `@LastModifiedDate` or trigger Spring Data callbacks.

### 18.2. More Than Changing Generic Types

- Check whether `Single` → `Mono` permits empty signals.
- Verify scheduling, cancellation, backpressure, and error propagation.
- Verify cold/lazy subscription and `retryWhen`/resubscription behavior.
- Never call `block()` on a WebFlux event-loop thread.
- Use `StepVerifier` to test completion, errors, and cancellation.
- Never retry non-idempotent writes after ambiguous timeouts.
- `collection.async()` and `collection.reactive()` differ in execution models and are not unconditionally interchangeable.

## 19. Views: SDK View API Differs From Repository View Support

Spring Data Couchbase 4.x migration notes state **repository support for Views was removed**, shifting queries to SQL++/N1QL. Meanwhile, Java SDK 3 migration docs still describe `bucket.viewQuery(...)` for the View Service. Do not assume Couchbase Server's View Service and every SDK View API vanished at the exact same moment.

### 19.1. Legacy Spring Data Clues

```java
// Historical Spring Data Couchbase 3.x API names.
couchbaseTemplate.findByView(...);
couchbaseTemplate.findBySpatialView(...);
```

Spring Data 4+ uses `findByQuery`, repository queries, or direct SDK calls where appropriate. **There is no 1-to-1 drop-in for View semantics**: rewrite queries, indexes, sorting, consistency, and data tests carefully.

### 19.2. Never Promise Unchanged Performance

MapReduce/Spatial Views and SQL++/GSI have distinct indexing and consistency mechanics. Measure `EXPLAIN`, query latency, index builds, filter predicates, and `MISSING`/`NULL` handling rather than swapping annotations and stopping once code compiles.

## 20. Spring Data 3.x → 4.x: Major Shifts to Memorize

Per the Spring Data Couchbase 3.x → 4.x migration guide:

1. Underlying Java SDK upgraded **2.x → 3.x**.
2. XML configuration removed in favor of Java/annotation config.
3. `AbstractCouchbaseConfiguration` uses `getConnectionString`, `getUserName`, `getPassword`, and `getBucketName` for RBAC.
4. Old `@Id`/`@Field` imports moved from the SDK into Spring Data packages.
5. `Template` was redesigned into a **fluent API**.
6. Repository `@Query` changed packages and several older interfaces were removed.
7. Spring Data repository View support was removed; SQL++/N1QL became the primary query path.

**Consequence:** never force transitive Java SDK 2 onto Spring Data Couchbase 4+ or vice versa. Spring Boot starters align dependency versions by release train; verify compatibility and dependency resolution before crossing major versions.

## 21. Spring Data: `@Id` and `@Field` Annotations From the Legacy SDK

### 21.1. Historical Imports

```java
// Spring Data Couchbase 3.x-era / SDK 2 imports.
import com.couchbase.client.java.repository.annotation.Id;
import com.couchbase.client.java.repository.annotation.Field;
```

### 21.2. Modern Imports

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
```

Illustrative entity:

```java
@Document
class OrderDocument {

    @Id
    String id;

    @Version
    Long version;

    @Field("state")
    String state;

    @Field("customer_id")
    String customerId;
}
```

With the wrong imports, Spring Data may fail to recognize IDs or property names, saving `customerId` instead of `customer_id` or failing to bind `@Version` to CAS. Such bugs can **compile cleanly without warnings** while corrupting data, queries, and optimistic locking.

**Caution:** `@Document` in `org.springframework.data.couchbase.core.mapping.Document` spans multiple generations and does not prove a modern version.

### 21.3. Test Mapping After Updating Imports

1. Repository saves an entity with `id`.
2. SDK raw `get` reads exact key and body.
3. Verify JSON field `customer_id` in storage.
4. Repository `findById` round-trips and field queries match.
5. Two writers update via `@Version`/CAS to verify lost-update protection.

## 22. Spring Data Configuration: JavaConfig, RBAC, and Boot

Spring Data Couchbase 4.x requires Java/annotation configuration; example `AbstractCouchbaseConfiguration`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.config.AbstractCouchbaseConfiguration;

@Configuration
class CouchbaseConfig extends AbstractCouchbaseConfiguration {

    @Override
    public String getConnectionString() {
        return "couchbase://127.0.0.1";
    }

    @Override
    public String getUserName() {
        return "app-user";
    }

    @Override
    public String getPassword() {
        // Demo placeholder; inject via secret manager in production.
        return "replace-with-secure-secret";
    }

    @Override
    public String getBucketName() {
        return "shop";
    }
}
```

In typical Spring Boot apps, starters and auto-configuration already wire these beans. Never blindly copy a custom `AbstractCouchbaseConfiguration` alongside Boot auto-config: you risk duplicate `Cluster` beans, broken metrics, connection lifecycle leaks, or misrouted calls.

### 22.1. Things Not Solved by Renaming Config Methods

- RBAC secrets/credentials replacing bucket passwords.
- TLS truststores and certificate policies.
- Scope/collection routing per tenant or entity.
- Timeout, retry, and SDK environment tuning.
- Health/readiness checks and lazy bucket bootstrap.
- Single shared `Cluster` bean and clean shutdown lifecycle.
- Repository/Template mappings and custom conversions.

### 22.2. Scope/Collection in Spring Data

Newer servers support scopes and collections, yet `getBucketName` **does not automatically** route entities to custom collections. Supporting Spring Data versions provide `getScopeName`, `@Scope`/`@Collection`, and fluent operations; check exact APIs and behavior for your release instead of inventing methods on Spring Data 4.0.

## 23. Spring Data Template: Old `save`/`findByN1QL` → Fluent

Per the official migration table:

| Spring Data 3.x | Spring Data 4.x+ | Change |
| --- | --- | --- |
| `save` | `upsertById` | Fluent upsert by entity type. |
| `insert` | `insertById` | Create. |
| `update` | `replaceById` | Replace existing. |
| `findById` | Fluent `findById` | Entity class supplied upfront. |
| `findByN1QL` | `findByQuery` | SQL++ entity query. |
| `findByN1QLProjection` | `findByQuery` | Adjusted projection flow. |
| `queryN1QL` | Raw SDK query | Use `Cluster.query`. |
| `exists` | `existsById` | Existence by key. |
| `remove` | `removeById` | Delete. |
| `findByView` / `findBySpatialView` | Removed | Redesign queries/indexes. |
| `execute` | Direct raw SDK | Check transactional/conversion boundaries. |

### 23.1. Before/After Snippets

```java
// Historical Spring Data 3.x:
couchbaseTemplate.save(order);
```

```java
// Spring Data 4+:
couchbaseTemplate
    .upsertById(OrderDocument.class)
    .one(order);

OrderDocument found = couchbaseTemplate
    .findById(OrderDocument.class)
    .one(orderId);
```

```java
List<OrderDocument> found = couchbaseTemplate
    .findByQuery(OrderDocument.class)
    .all();
```

Return types (entity vs. null vs. result wrappers) vary across operations; inspect Javadoc instead of copying 3.x signatures. `Upsert`, `Insert`, and `Replace` have **distinct semantics**—never swap them casually just to satisfy the compiler.

### 23.2. `CouchbaseTemplate` Is Not the Raw Java SDK

`Template` knows entity classes, converters, and mappings. Raw `Collection` calls do not run custom converters or auditing. In hybrid apps, test against the same JSON storage contract. Current `Template.mutateInById` documents path mutations (insert/upsert/replace/remove); never assume every SDK counter, array, lookup, or XATTR feature has a matching wrapper across all Spring Data versions.

## 24. Repository `@Query` Package and Removed Interfaces

Migration guide highlights:

- `org.springframework.data.couchbase.core.query.Query` (old annotation) → `org.springframework.data.couchbase.repository.Query`.
- `ReactiveCouchbaseSortingRepository` removed; evaluate `ReactiveSortingRepository` or `ReactiveCouchbaseRepository`.
- `CouchbasePagingAndSortingRepository` removed; evaluate `PagingAndSortingRepository` or `CouchbaseRepository`.
- Repository `getCouchbaseOperations()` no longer matches the old API; inject `CouchbaseTemplate` or `Cluster` via adapters/services.

### 24.1. Modern Example

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;

interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    @Query("#{#n1ql.selectEntity} WHERE state = $1")
    List<OrderDocument> findByState(String state);
}
```

Verify `#{#n1ql.selectEntity}` and positional bindings against your **exact version and repository query contract**; in many cases a derived method `findByState` is sufficient. For custom queries, verify tenant scoping, indexes, types, and `MISSING`/`NULL`.

### 24.2. Spring Data Commons Notes

CRUD, paging, and sorting interfaces in Spring Data Commons changed across release trains; swapping `extends` without testing paging/sorting can drop methods or alter query behavior. Read the resolved Javadoc rather than guessing methods from interface names.

## 25. Legacy Automatic Index Annotations Should Not Be Copied

Spring Data migration guides note index management was redesigned and removed these annotations:

- `@ViewIndexed`.
- `@N1qlSecondaryIndexed`.
- `@N1qlPrimaryIndexed`.

Seeing them in a blog is a **clear sign of an older source**. Never create primary indexes in production just because a test lacked an index. Design GSIs via DDL/index migrations matching real queries, inspect `EXPLAIN`, and gate on build/readiness.

### 25.1. “Changing Annotations” Does Not Move Server Artifacts

An old index on the default collection does not automatically cover a custom collection; a new SQL++ query does not automatically gain a covering index. Migrate DDL, RBAC, and query plans—not just Java source files.

## 26. Auditing and Lifecycle Across Generations

Spring Data provides `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, `@LastModifiedBy`, callbacks, and `AuditorAware`/`ReactiveAuditorAware`. When changing Repository, Template, or raw SDK paths:

- Verify `@Version` and CAS.
- Confirm new-entity vs. existing-entity detection.
- Verify JSON field names via `@Field`.
- Confirm which callbacks actually fire on the new operation.
- Compare timestamps and actors in raw JSON after updates.
- Ensure updates never overwrite creation fields.
- Never assume raw SDK `mutateIn` triggers auditing or Bean Validation.

Specifically, migrating SDK 2 raw `JsonDocument` to SDK 3 `collection.upsert(key, JsonObject)` **remains raw SDK usage**—it does not magically turn into a Spring Data entity save.

## 27. CAS, TTL, and Durability: Easy to Compile, Easy to Corrupt Data

| Contract to preserve | Migration trap | Verification |
| --- | --- | --- |
| Key/ID | ID used to sit inside `JsonDocument`; now passed separately | Accurate IDs and key routing. |
| CAS | Dropping optimistic locking when swapping replace/save | Stale-write tests, `@Version`. |
| TTL/expiry | Legacy time-unit overloads vs. `Duration`/options | Metadata expiry readbacks. |
| Preserve expiry | Updates inadvertently resetting document lifetimes | Test `preserveExpiry(true)` per SDK/Server. |
| Durability | Legacy `PersistTo`/`ReplicateTo` vs. `DurabilityLevel` | Verify topology and semantics. |
| Serializer | SDK document types vs. transcoders | JSON types, content flags, entity mapping. |
| Auditing | Repository vs. raw SDK paths | Created/modified fields. |
| Type hints | `_class`/`@TypeAlias`/package renames | Subtype materialization. |
| GSI | Different indexes, keyspaces, and field paths | `EXPLAIN`, index states. |
| Reactive | RxJava → Reactor resubscription | Idempotency and cancellation. |

### 27.1. Durability Is Not a Simple Enum Rename

Legacy `PersistTo`/`ReplicateTo` and synchronous durability levels like `MAJORITY` or `PERSIST_TO_MAJORITY` differ in semantics and cluster requirements. Check server compatibility, bucket types, and replication/persistence behavior—**never** drop durability just to make tests pass.

### 27.2. TTL Is Document-Level Metadata

A JSON field `expires_at` is an application field, not server expiration. Never convert it automatically into `MutateInOptions.expiry(...)` without confirming retention policies. Likewise, never assume updating a single JSON path automatically “renews” TTL.

## 28. Check Resolved Versions Before Calling Anything “Deprecated”

Never treat version numbers in comments, blog posts, or someone else's parent POM as ground truth. Inspect the **resolved dependency graph of your application**.

### 28.1. Maven: Inspect Dependency Management and Dependency Trees

Commands for **learners to run in their own projects** when appropriate:

```bash
mvn -q dependency:tree \
  -Dincludes=org.springframework.data:spring-data-couchbase

mvn -q dependency:tree \
  -Dincludes=com.couchbase.client:java-client

mvn -q dependency:tree \
  -Dincludes=io.projectreactor:reactor-core
```

```bash
mvn help:effective-pom
```

Check scopes, BOM dependency management, exclusions, codegen plugins, runtime classpaths, and test classpaths. Never just `grep` `pom.xml`: a Spring Boot parent/BOM or multi-module root may manage versions elsewhere.

**In this assignment, only author the lesson without running the commands above.** They are examples for learners to execute in an appropriate workspace.

### 28.2. Gradle: Verify the Runtime Classpath

```bash
./gradlew dependencies \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency java-client \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-data-couchbase \
  --configuration runtimeClasspath
```

Configuration names like `runtimeClasspath` can vary by module or custom configurations. Check the exact configuration packaged and deployed by your app.

### 28.3. Dependency Conflict Symptoms

If one module uses modern Spring Data Couchbase while another pulls in SDK 2, you can hit:

- `NoSuchMethodError` or `ClassNotFoundException` at runtime.
- Multiple versions of `core-io` or Reactor.
- Compile-time APIs differing from the deployed classpath.
- Duplicate or shaded classes hard to diagnose.
- Demos working in an IDE yet failing in service builds.

Never add arbitrary exclusions just to silence warnings before building a compatibility matrix. Spring Boot starters manage compatible sets; if overriding, document why and verify vendor support notices.

## 29. Tagging Documentation Sources by Version

Tag every referenced snippet with metadata:

```yaml
source_url: "https://docs.couchbase.com/java-sdk/..."
source_date: "access-date-or-article-date"
sdk_family: "java-sdk"
sdk_major: "2-or-3-or-unknown"
spring_data_major: "3-or-4-or-5-or-6-or-unknown"
server_min_feature: "requires-collections-or-unknown"
status: "legacy | supported | needs-verification"
risk: "api-only | semantic | data-migration | security"
```

This is a **classification template inside this lesson**, not a module metadata file to edit.

### 29.1. Five Verification Steps Stronger Than Any Web Answer

1. Read **versioned URLs** in SDK/Spring Data docs, not only `current`.
2. Check publish dates, release branches, and whether imports are complete.
3. Inspect the Javadoc signature for your exact resolved version.
4. Inspect resolved dependencies in your build tool or IDE.
5. Write compile tests plus integration/contract tests on a test cluster.

Whenever a blog contradicts your resolved Javadoc and official release notes, trust the Javadoc and release notes of your running version.

### 29.2. Deprecated Differs From Removed; Unsupported Differs From Incompatible

| Label | Meaning | Action |
| --- | --- | --- |
| **Supported** | Present and supported in current version | Test behavior per use case. |
| **Deprecated** | Still present, yet scheduled/advised for replacement | Plan migration; do not delete blindly. |
| **Removed** | Absent in target version | Refactor/migration mandatory. |
| **Internal/Volatile** | No public stability compatibility commitment | Avoid depending on it or pin carefully. |
| **Unsupported bridge** | Unofficial shim or migration kit | Temporary only after code review, license check, and tests. |
| **Server feature unavailable** | Java method exists, yet cluster lacks support | Use fallback/default or upgrade server. |
| **Unknown** | Missing reliable version/source info | Never paste straight into production. |

A method that “looks like an old API” yet remains in SDK 3 is **not automatically deprecated**; for example, `Bucket` is still used for buckets, views, and accessing scopes.

## 30. Quick Classification Checklist for Legacy Snippets

Ask a quick series of questions:

| Question | If “yes” |
| --- | --- |
| Uses `JsonDocument`/`RawJsonDocument`? | Likely SDK 2; convert to result + transcoder model. |
| Uses `DefaultCouchbaseEnvironment`? | Likely SDK 2 config; check `ClusterEnvironment`. |
| Calls `bucket.get/upsert(...)` instead of `collection`? | Likely SDK 2 KV; verify keyspace. |
| Uses `N1qlQuery.simple/parameterized`? | Likely SDK 2 Query. |
| Calls `MutateInBuilder.execute()`? | Likely SDK 2 Sub-document. |
| Uses `rx.Observable`/`rx.Single`? | Likely SDK 2 reactive stack. |
| Calls `bucket.counter`? | Likely SDK 2 binary counter semantics. |
| Has `@ViewIndexed`/`@N1qlPrimaryIndexed`? | Likely Spring Data 3-era automatic indexing. |
| Calls `couchbaseTemplate.save`? | Likely Spring Data Template 3.x-style. |
| Calls `findByN1QL`/`queryN1QL`? | Likely Spring Data Template 3.x-style. |
| Extends `ReactiveCouchbaseSortingRepository`? | Legacy Spring Data interface. |
| Uses `org.springframework.data.couchbase.core.query.Query` annotation? | Spring Data 3-era import. |
| Uses XML Couchbase configuration? | Likely Spring Data pre-4.x. |
| Only shows `@Document` or `Bucket`? | Insufficient evidence alone. |
| Only shows `JsonObject`? | Insufficient evidence; check imports and context. |
| Shows `@Version`? | Insufficient for version ID alone, yet must test CAS. |

These are **heuristics**, not an automated refactoring rule. Assign a **confidence level** and verify explicitly rather than jumping to binary conclusions from a grep match.

## 31. Case Study: Migrating an Order Repository Mixed With Raw SDK Calls

Starting state:

- Older Spring Boot with Spring Data Couchbase 3.x.
- Java SDK 2.x with `JsonDocument` and `bucket.mutateIn` builders.
- Entity using `@Field("customer_id")` imported from the SDK.
- Queries via Views or `findByN1QL`.
- A background worker using RxJava.
- Production bucket storing documents with `_class`, TTLs, and a few counters.

Goal: modern Spring Data and SDK 3 compatible with the server.

### 31.1. Inventory Before Touching Code

Document:

```text
Framework: Spring Boot / Spring Data Couchbase / Commons
Driver: Couchbase Java SDK / core-io / Reactor
Server: supported major/minor and features
Keyspace: bucket / scope / collection
Stored documents: JSON content & flags, type hint, TTL, CAS
Queries: SQL++ / Views, named/positional params, indexes
Operations: GET, UPSERT, REPLACE, mutating subdoc, counter
Reactive: RxJava pipeline / scheduler / retry
Security: RBAC, TLS, tenant boundaries
Reliability: CAS, durability, timeout, idempotency
```

You cannot schedule dependency swaps safely without knowing the live cluster capabilities and data contracts.

### 31.2. Risk Classification

**API-only refactor:** `JsonDocument` wrappers → `GetResult`, when content/flags match and serializer semantics stay intact.

**Semantic migration:** `getFromReplica` → `getAnyReplica`/`getAllReplicas`, View → SQL++, Reactor retries, lazy bootstrap/errors.

**Data migration:** default bucket → custom collection, `@Field` storage name changes, custom converter formats, binary counters → JSON fields.

**Security/operations migration:** RBAC, TLS, index management, durability, observability.

Only “API-only” changes can rely heavily on compiler-assisted refactoring. The other categories need data/infra tests and staged rollouts.

### 31.3. Do Not Change Everything at Once

A risk-reducing order:

1. Lock the compatibility matrix and supported target versions.
2. Write integration tests against old data fixtures and current APIs.
3. Normalize domain/persistence adapters, isolating raw SDK calls from business logic.
4. Build versioned/CAS schema migrations for any storage changes.
5. Upgrade Spring Data and SDK under proper dependency management.
6. Migrate imports, methods, Templates, Repositories, and reactive pipelines.
7. Update DDL/keyspaces and inspect query plans.
8. Test transactions, TTL, durability, errors, and idempotency.
9. Canary deploy, monitor metrics, and keep policy-aligned rollback ready.
10. Remove legacy compatibility adapters only after data and clients finish transitioning.

## 32. Code Migration Is Not Data Migration

This is the easiest point to overlook.

### 32.1. Old Data Survives an SDK Upgrade

```json
{
  "_class": "com.example.legacy.Order",
  "customerId": "customer::42",
  "createdAt": "2024-10-01T10:20:30Z",
  "money": "VND:150000"
}
```

SDK 3 can read this raw JSON as before, yet the new Spring Data entity might expect:

```json
{
  "_class": "order-document",
  "schema_version": 2,
  "customer_id": "customer::42",
  "created_at_ms": 1727778030000,
  "money": {
    "currency": "VND",
    "amount_minor": 150000
  }
}
```

**Never** claim two documents are equivalent without verifying timezone/precision, monetary converters, and type hints; the example shows how storage representations **can** shift.

### 32.2. Safe Workflow When Schemas Change

1. Define the authoritative representation for each field.
2. Build fixtures for every schema version, null/missing fields, and corrupt cases.
3. Implement readers supporting V1/V2 during transition.
4. Migrate data in batches with CAS or transactions as needed.
5. Update `schema_version` atomically alongside fields inside the same document mutation.
6. Run dual-reads/comparisons, metrics, and reconciliation.
7. Switch writers to V2 once readers are proven safe.
8. Build/switch indexes and verify query paths.
9. Test rollback: do new writes break old readers?
10. Retire V1 fallbacks only when legacy docs approach zero and sign-off is granted.

### 32.3. CAS Protects Concurrency, Not Broken Converters

If migration reads an entity through a buggy new converter, CAS only stops overwriting concurrent writers—it **does not** fix wrong transformed data. Use raw JSON fixtures and semantic assertions.

## 33. Contract Test: Spring Data and Java SDK Must See the Same Document

An integration test should verify:

1. Repository saves `OrderDocument` with `@Id`, `@Field`, `@Version`, and auditing.
2. SDK `Collection.get(id).contentAsObject()` reads raw JSON and checks `_class`/alias, field names, and types.
3. SDK `lookupIn` reads nested fields and retrieves CAS.
4. SDK `mutateIn` updates a field plus audit fields with CAS.
5. Repository `findById` reloads the entity.
6. SQL++ queries verify field paths and indexes.
7. Repository `save(staleEntity)` fails with optimistic locking when `@Version` works.
8. Verify expiry/durability policies and index visibility.
9. Test the reactive counterpart with `StepVerifier`.
10. Verify secrets are never logged on query or mapping failures.

Never assert only `upsert` returning success: new code can write to the wrong field path and become invisible to queries and repositories.

### 33.1. JSON Type Hints Can Silently Break Migrations

`_class` may store full class names; renaming packages or classes can prevent old readers from materializing entities. `@TypeAlias` or custom type keys in Spring Data reduce coupling, yet **do not** automatically rewrite V1 documents. Test subtype readbacks and migrate aliases explicitly.

## 34. SQL++ Keyspace and Index Migration

### 34.1. From Bucket-Level Queries to Scope/Collection

Legacy query might look like:

```sql
SELECT * FROM `shop` WHERE type = "order";
```

With a custom collection, the new keyspace query becomes:

```sql
SELECT META(o).id, o.state
FROM `shop`.`sales`.`orders` AS o
WHERE o.state = "READY";
```

**This is a data/routing change**, not merely syntax. Indexes on the default collection do not index documents inside a custom collection; the new collection may start empty.

### 34.2. Manage Query Indexes Through Migrations

```sql
CREATE INDEX ix_orders_state
ON `shop`.`sales`.`orders`(state);
```

In a lab, check `EXPLAIN` and index states. Production index DDL needs formal approval workflows—never let REST endpoints auto-create indexes when SQL++ reports no index available.

### 34.3. Do Not Equate KV Consistency With Query Consistency

KV `get` by key does not need a GSI; SQL++ using an index may not immediately see fresh mutations under weaker scan consistency. When testing read-after-write, use `QueryScanConsistency.REQUEST_PLUS` or mutation-state tokens and record latency. Never blame converters for GSI lag, and never blame GSI when raw JSON fields were written under the wrong names.

## 35. Error Handling Shifts: From Legacy Result Codes to Exceptions + Context

SDK 3 uses typed `CouchbaseException`, `ErrorContext`, and proactive retries. Migration requires more than swapping catch blocks:

- `DocumentNotFoundException` may be a domain state rather than a transient error.
- `CasMismatchException` requires reloading and revalidating—never retrying the same stale CAS.
- `AmbiguousTimeoutException` on increments or appends requires reconciliation, never blind resends.
- `UnambiguousTimeoutException` may retry depending on operation idempotency and deadlines.
- `PathMismatch`/`ParsingFailure` requires fixing schemas or queries.
- The SDK may have already retried internally before reaching app code.
- `ErrorContext` may contain document keys or SQL statements; never log it raw.

### 35.1. Never Use `catch (Exception e) { retry(); }` to “Become SDK 3 Compatible”

Compiler errors from legacy APIs are never solved by runtime retries. Conversely, when moving from RxJava to Reactor, adding a careless `retryWhen` can cause double side effects if a mutation committed before the response dropped.

### 35.2. Tracing and Metrics Differ Across Generations

SDK 2 integrations differ from SDK 3. Read `EventBus`, loggers, Micrometer/OpenTelemetry modules, and tracing thresholds for your exact SDK version. Never assume legacy `OpenTracing` or metric classes work unchanged. Track p95/p99 latency, retry counts, and categorized exceptions while avoiding document IDs and high-cardinality labels.

## 36. Anti-Patterns When Reading Legacy Docs

### 36.1. Copying Imports and Forcing Dependencies to Make Old Code Compile

```text
Snippet expects JsonDocument.
Current project runs Spring Data 6.x / SDK 3.x.
Developer forces java-client:2.x onto classpath.
=> Dependency conflict, runtime API mismatch.
```

The fix is **migrating source code to match the target stack**, not dragging SDK 2 back onto the classpath just for `JsonDocument`.

### 36.2. Changing `bucket.get` to `collection.get` on the Wrong Collection

```text
Old: bucket="shop", default collection
New: bucket="shop", scope="sales", collection="orders"
```

If data hasn't been copied yet, `DocumentNotFoundException` is expected because the keyspace changed. Never add retries hoping “the document shows up”; migrate the data or keep pointing at the default collection per plan.

### 36.3. Dropping `JsonDocument` While Losing CAS

```java
// Wrong if read-modify-write requires optimistic locking:
GetResult old = orders.get(id);
JsonObject state = old.contentAsObject();
state.put("status", "SHIPPED");
orders.upsert(id, state); // Can overwrite concurrent writers.
```

When business logic depends on the read snapshot, use `replace(id, content, options.cas(old.cas()))` or Spring Data `@Version`, retrying with full revalidation.

### 36.4. Confusing SDK `JsonObject` With Entity Converters

`JsonObject` reflects only raw SDK JSON; it knows nothing of Spring `@Field`, `@TypeAlias`, custom conversions, or auditing. A raw patch writing `customerId` alongside `customer_id` leaves repositories reading the wrong field.

### 36.5. Swapping RxJava `retry` for Reactor `retryWhen` on Writes

Reactor resubscribes upstream; if the server already committed an `increment` or `arrayAppend` yet the client hit an ambiguous timeout, resubscribing causes duplicate side effects. Use operation IDs, CAS, and reconciliation instead of generic retries.

### 36.6. Dropping Views Without Creating SQL++ Indexes

Removing legacy Repository `findByView` and switching to `findByQuery` without creating GSIs and verifying scan consistency leads to query planning failures or full scans. Test DDL, readiness, and performance.

### 36.7. Migrating `@Id`/`@Field` While Silently Changing the Schema

Wrong auto-imports or dropped field aliases write different JSON paths. Inspect raw JSON after repository saves and verify SQL++ queries target the exact field names.

### 36.8. Using `@Version` as Schema Version

CAS is an opaque concurrency token; `schema_version` in JSON is an application-managed field. Never collapse both into a single `version` field during migration.

### 36.9. Assuming Index/Query APIs Match Across SDK Minor Releases

Java SDK 3.1, 3.7, and 3.13 differ in feature availability; Spring Data 4.0, 5.5, and 6.2 differ in APIs too. Read Javadoc for your **exact version** rather than copying `current` blindly.

### 36.10. Creating Database Clients per Request

SDK 3 `Cluster` and `ClusterEnvironment` are long-lived resources, managed as shared beans in Spring. Never call `Cluster.connect`/`disconnect` per HTTP request while porting old code—that destroys connection pooling and spikes latency and overhead.

## 37. Mandatory Integration Test Suite During Migration

At minimum, run against a test cluster matching target server version, dedicated keyspaces, historical schema fixtures, and resolved Spring Boot/Data/SDK versions.

| Case | Data/Operation | Expectation |
| --- | --- | --- |
| SDK KV | Insert/get/upsert/replace/remove | Key, content, CAS, and results accurate. |
| Keyspace | Default vs. custom collection | Never reads/writes across namespaces by mistake. |
| Mapping | `@Id`/`@Field`/`@TypeAlias` | Raw JSON and entity round-trips align. |
| Custom converter | Money, enums, timestamps | Types, precision, and timezones preserved. |
| CAS | Two racing writers | Stale overwrite rejected. |
| TTL | Create/update/preserve expiry | Retention never shifts outside policy. |
| Durability | KV writes with explicit requirement | Honored or errors cleanly; never silently downgraded. |
| Sub-document | Multi-spec mutations | One failing spec never commits partially. |
| Sub-document | Raw SDK vs. Template | Paths, metadata, and auditing compatible. |
| SQL++ | Named parameters and `WHERE` | Returns exact rows without string interpolation. |
| GSI | Keyspace/indexes post-migration | `EXPLAIN` shows expected plan. |
| Query consistency | KV write then SQL++ read | Honors scan consistency. |
| Repository | Derived queries + custom `@Query` | Find, count, paging, and sorting accurate. |
| View migration | View output vs. SQL++ | Row counts, filters, sorting, and aggregations match. |
| Reactive | Completion/error/cancellation | `Mono`/`Flux` never blocks or hangs. |
| Reactive retry | Ambiguous write | Zero duplicate increments/appends. |
| Spring auditing | Create/update | Created/modified fields populated accurately. |
| Spring error translation | SDK failure vs. repository failure | Typed causes/errors preserved. |
| Missing/NULL | Legacy JSON schemas | Mapping, queries, and filters behave accurately. |
| Security | RBAC-restricted user | Only permitted operations succeed. |
| Config | TLS/timeouts/bootstrap | Accurate readiness and health reporting. |
| Index deployment | Not ready / missing index | Zero permanent query failures on rollout. |
| Rollback | Old reader + new writer compatibility | Verified or explicitly gated per plan. |
| Data migration | V1→V2 batch/CAS | Zero dropped fields or overwritten updates. |

### 37.1. Which Tests Require Real Couchbase?

Mocking `Cluster`, repositories, or `Collection` tests service branching yet **never proves**:

- JSON field paths and type hints serialize as expected.
- CAS actually stops concurrent lost updates.
- Real TTL, expiry, and durability semantics.
- GSI, indexes, and query scan consistency.
- Scope/collection routing and RBAC enforcement.
- Sub-document mutation atomicity.

Run integration tests against an appropriate Couchbase Server. Never run destructive integration tests against production.

### 37.2. What to Archive in Test Reports

- Server version, keyspace, and topology.
- Resolved Spring Boot, Data, Commons, and SDK versions.
- JDK version.
- Feature flags and configuration.
- Source fixture schema versions.
- Raw JSON + entity round-trip results.
- Query plans and performance metrics.
- Classified known/ambiguous failure outcomes.

Never log secrets, raw customer data, or credentialed connection strings in test artifacts.

## 38. Contract Test Example: Entity → SDK → Repository

Sample target Spring Data entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class OrderDocument {

    @Id
    private String id;

    @Version
    private Long version;

    @Field("customer_id")
    private String customerId;

    @Field("state")
    private String state;

    // Constructors, getters, setters omitted.
}
```

Test flow (pseudocode using real APIs):

```java
// 1. Repository path saves target entity.
OrderDocument order = new OrderDocument();
// Set ID, customerId, and state in test fixture.
OrderDocument saved = repository.save(order);

// 2. SDK raw read asserting actual JSON field names.
JsonObject raw = orders.get(saved.getId())
    .contentAsObject();
assert "customer::42".equals(
    raw.getString("customer_id"));

// 3. SDK patch with CAS (fetch fresh snapshot if needed).
GetResult snapshot = orders.get(saved.getId());

orders.mutateIn(
    saved.getId(),
    List.of(
        MutateInSpec.replace("state", "SHIPPED")
    ),
    MutateInOptions.mutateInOptions()
        .cas(snapshot.cas())
);

// 4. Repository reloads and asserts entity materialization.
OrderDocument actual = repository
    .findById(saved.getId())
    .orElseThrow();

assert "SHIPPED".equals(actual.getState());
```

**Warning:** this skeleton assumes constructors, accessors, beans, and fixtures from test setup and is not a standalone compilable class. It verifies **storage interoperability**, not that raw SDK calls invoke Spring callbacks or auditing. When auditing is required, update `modified_at_ms`/`modified_by` in the same mutation or route writes through entity paths.

### 38.1. Testing Stale Entities

1. Repository reads entity A and captures `@Version`.
2. Raw SDK updates `state` yielding a new CAS.
3. Repository calls `save(A)` with the stale version.
4. Expect an optimistic locking failure or contract-defined handling.
5. Read raw JSON again and prove the SDK change was not overwritten.

### 38.2. Testing Query Consistency

After the SDK update, query for `state="SHIPPED"`. If Query Service/GSI does not see it immediately, pass `REQUEST_PLUS` in read-after-write tests. Never confuse GSI scan lag with broken entity mapping.

## 39. Phased Migration Plan With Rollback Readiness

A recommended roadmap, especially when multiple services share a collection:

### Phase A — Inventory and Baseline

- List build, dependency, and runtime versions for every service.
- List all legacy snippets and APIs in use.
- Document storage schemas, keyspaces, indexes, TTL/durability, and field converters.
- Capture p50/p95/p99 latencies, error rates, query plans, CPU, and sizes.
- Build V1/V2 fixtures plus MISSING/NULL/mistyped edge cases.

### Phase B — Compatibility Adapters

- Decouple domain logic from `JsonDocument` and SDK-specific result types.
- Define persistence ports with domain methods like `loadOrder` and `markShipped`.
- Keep one adapter for legacy SDK if still required, and one target adapter aligned with approved dependencies.
- Avoid mixing SDK 2 and SDK 3 on the **same classpath** to prevent class/API clashes.
- Write contract tests exercised against each implementation under its respective version.

### Phase C — Storage and Infrastructure Readiness

- Provision target scopes/collections and RBAC.
- Establish index migration and readiness gates.
- Verify target server/SDK compatibility.
- If schemas change, deploy readers supporting both old and new versions.
- Choose a copy/backfill strategy with checkpoints and CAS.
- Adopt dual-read/dual-write only if truly needed, paired with reconciliation.

### Phase D — Code Refactoring and Rollout

- Update SDK APIs with tests—never via blind search-and-replace.
- Update Spring Data configs, imports, repositories, and Templates.
- Migrate RxJava pipelines, query names, and options.
- Run integration tests and fault injection.
- Canary a slice of traffic, measuring errors, performance, and data divergence.
- Verify operational observability and secret redaction.

### Phase E — Finalize and Clean Up

- Switch writers and readers to the target contract once compatibility is proven.
- Rebuild/cut over indexes and remove unused Views and legacy paths.
- Retire dual-writes and review removing compatibility shims.
- Confirm zero legacy runtime dependencies remain.
- Archive rollback runbooks and record when data format changes close the rollback window.

### 39.1. What Is Real Rollback?

Rollback is not merely redeploying an old JAR. If the new app already wrote documents with a new `_class` alias, renamed fields, or moved from the default collection to a custom collection, the old binary may **fail to read new data**. Real rollback plans require data compatibility or forward-fix procedures rather than promising effortless reverts.

## 40. Hands-On Labs

### Lab 1 — Identify SDK 2 From Imports

Given a snippet with `JsonDocument`, `DefaultCouchbaseEnvironment`, `rx.Single`, and `bucket.query(N1qlQuery.simple(...))`, classify each clue and name its SDK 3 replacement.

### Lab 2 — Identify Insufficient Evidence

A snippet contains only `@Document`, `Bucket`, and `JsonObject`. Explain why exact versions cannot be inferred and which imports/dependencies must be inspected next.

### Lab 3 — KV Document/Result

Rewrite SDK 2 `bucket.upsert(JsonDocument)` / `bucket.get` into SDK 3 `Collection.upsert/get`, asserting JSON payload and CAS.

### Lab 4 — Deliberate Keyspace Migration

Legacy data sits in the default collection. Create scope `sales` / collection `orders` on a test cluster; demonstrate that switching the SDK handle does not move documents automatically. Design copy/migration and rollback steps.

### Lab 5 — Environment and Timeouts

Map `DefaultCouchbaseEnvironment.kvTimeout(milliseconds)` to `ClusterEnvironment.timeoutConfig(TimeoutConfig.kvTimeout(Duration))`. Test overall deadlines without hardcoding credentials.

### Lab 6 — Sub-Document Builders

Rewrite `bucket.mutateIn(key).upsert(...).execute()` into `Collection.mutateIn` using a `MutateInSpec` list. Test atomicity and CAS; explain how `storeSemantics(UPSERT)` differs from path upsert.

### Lab 7 — Binary vs. JSON Counters

Distinguish legacy `Bucket.counter`, modern `collection.binary().increment`, and `MutateInSpec.increment("stats.views", 1)`. Build fixtures for both storage formats and show why they cannot be swapped blindly.

### Lab 8 — SQL++ Query Wrappers

Convert `N1qlQuery.parameterized` and `N1qlQueryResult` to `cluster.query` / `QueryOptions.parameters` / `QueryResult`. Test named parameters, syntax errors, and safe error logging.

### Lab 9 — Replica Semantics

Migrate `getFromReplica(ReplicaMode.ALL)` to `getAllReplicas`; explain why substituting `getAnyReplica` alters results in quorum or validation use cases.

### Lab 10 — RxJava → Reactor

Convert an `Observable<LegacyOrder>` flow to `Flux<Order>`. Test completion, errors, cancellation, scheduling, and non-blocking execution in WebFlux.

### Lab 11 — Spring Data Annotations

Replace `com.couchbase.client.java.repository.annotation.Id/Field` with Spring Data imports. Test raw JSON field `customer_id`, `@Version` optimistic locking, and entity round-trips.

### Lab 12 — Fluent Template

Migrate `couchbaseTemplate.save` and `findByN1QL` to `upsertById` and `findByQuery`. Verify insert/replace/upsert semantics, auditing, and converters.

### Lab 13 — Repository `@Query`

Update legacy `@Query` imports, switch to derived queries or custom SQL++ backed by field indexes, and test pagination/sorting under your target Spring Data Commons version.

### Lab 14 — Views → SQL++

Design a SQL++ query replacing Spring Data `findByView`. Compare filters, sorting, aggregations, index scan consistency, and latency.

### Lab 15 — Legacy Index Annotations

Locate `@ViewIndexed` / `@N1qlPrimaryIndexed` in an old sample. Design DDL migrations and readiness gates instead of copying the annotations.

### Lab 16 — TTL/CAS/Durability

Create fixtures with expirations and concurrent writers. After migrating SDK APIs, test stale-CAS rejection, TTL preservation, and requested durability.

### Lab 17 — Converters/Timestamps/Type Hints

Create V1 using a legacy class name in `_class`, ISO timestamps, and string Money; create V2 using an alias, epoch millis, and Money objects. Implement a schema-versioned reader/migration and test equivalence.

### Lab 18 — Safe Reactive Retries

Use `StepVerifier` on read-only GET retries; demonstrate why generic retries must not wrap `increment`/`arrayAppend` after ambiguous timeouts.

### Lab 19 — Dependency Graphs

Create a sample POM/Gradle build where SDK 2 is pulled transitively alongside modern Spring Data; use `dependency:tree` / `dependencyInsight` to locate and resolve it via a compatible BOM rather than blind overrides.

### Lab 20 — Rollback Rehearsal

Deploy new readers/writers on a test cluster, migrate a batch of data, then test rolling back to the old reader. Document the recovery procedure when old binaries cannot read new fields or type aliases.

## 41. Self-Check Questions

1. Why can't you infer the Spring Data Couchbase version from the phrase “Couchbase 4”?
2. How does the Server version differ from the Java SDK version?
3. Why does the Spring Boot BOM govern resolved dependencies?
4. How does `JsonDocument` identify Java SDK 2?
5. How did `JsonObject`'s package change between SDK 2 and SDK 3?
6. Why doesn't `@Document` pinpoint a specific Spring Data generation?
7. Which class replaced `Bucket` for KV APIs in SDK 3?
8. How does `defaultCollection()` differ from `scope(...).collection(...)`?
9. Why does changing the `Collection` handle not move documents?
10. What result type replaced `JsonDocument` for GET in SDK 3?
11. Does `MutationResult` return the full document content?
12. Why did `RawJsonDocument` require an explicit transcoder in SDK 3?
13. How do `RawStringTranscoder` and JSON transcoders differ in storage type?
14. Which class replaced `CouchbaseEnvironment`?
15. How does `Duration` improve upon old timeout overloads?
16. How did SDK 3's lazy bootstrap change where errors surface?
17. Why is calling `bucket(...)` insufficient as a readiness check?
18. How do legacy bucket passwords differ from RBAC?
19. Which API replaced `MutateInBuilder.execute`?
20. How does `MutateInSpec.upsert` differ from `StoreSemantics.UPSERT`?
21. How do binary counters differ from `MutateInSpec.increment` in storage?
22. Which API replaced `N1qlQuery.simple`?
23. Why is the Query Service invoked on `Cluster` in SDK 3?
24. How does `QueryResult.rowsAsObject()` differ from `N1qlQueryRow`?
25. How does modern query error handling differ from checking `finalSuccess()`?
26. Is SQL++ a completely different language from N1QL?
27. Which queries are `readonly(true)` strictly intended for?
28. How does `getFromReplica` differ from `getAnyReplica`/`getAllReplicas`?
29. Which Reactor type corresponds to `rx.Observable`?
30. Do `rx.Single` and `Mono` share identical empty/error semantics?
31. How does `CompletableFuture` differ from a reactive publisher?
32. Why can `Mono.retryWhen` be dangerous for non-idempotent mutations?
33. How did Spring Data 3.x → 4.x change the underlying SDK?
34. Is XML configuration still supported in Spring Data 4.x migrations?
35. Which imports must `@Id` and `@Field` move to?
36. Did the `@Document` import change during 3.x → 4.x?
37. Which fluent method replaced Spring Data Template `save`?
38. What replaced `findByN1QL`?
39. Was `queryN1QL` replaced by a identically named Template method?
40. How did Spring Data's `@Query` annotation change packages?
41. How should `ReactiveCouchbaseSortingRepository` be replaced?
42. Why did removing repository View support not immediately eliminate SDK View APIs?
43. What do `@ViewIndexed` and `@N1qlPrimaryIndexed` tell you about a snippet's age?
44. Why must GSIs and indexes be managed via separate migrations?
45. Does `@Version` map to CAS or to JSON schema version?
46. Does the raw SDK automatically trigger Spring auditing or converters?
47. How can changing a field alias accidentally produce duplicate JSON properties?
48. Does CAS protect against a buggy converter?
49. What document-lifecycle risk comes from changing TTL options?
50. Can legacy `PersistTo`/`ReplicateTo` be replaced with modern durability by a blind 1-to-1 rename?
51. How do you inspect the actually resolved Maven/Gradle dependencies?
52. Why should SDK 2 never be forced onto a Spring Data 4+ classpath?
53. How do deprecated, removed, and unsupported differ?
54. When is a snippet using `Bucket` still valid in SDK 3?
55. Why can missing query rows be caused by GSI lag?
56. Why are mocked repository tests insufficient to prove keyspace routing?
57. Does moving from the default collection to a custom collection require data migration?
58. When do dual-read and dual-write become necessary?
59. Why can't rolling back a JAR always roll back data?
60. Which metadata must be verified on any API sample claiming to target “latest”?

## 42. Official Sources and How to Use Them

The links below are **verification references** and never substitute for exact-version Javadoc or your project's resolved dependency graph:

1. [Couchbase — Migrating Java SDK 2.x Code to 3.x](https://docs.couchbase.com/java-sdk/current/project-docs/migrating-sdk-code-to-3.n.html): `Bucket`→`Collection` API mapping, environments, transcoders, queries, replicas, and RxJava→Reactor.
2. [Couchbase — Java SDK Compatibility](https://docs.couchbase.com/java-sdk/current/project-docs/compatibility.html): Java/JDK/server compatibility and feature support.
3. [Couchbase — Java SDK Release Notes](https://docs.couchbase.com/java-sdk/current/project-docs/sdk-release-notes.html): version-specific additions, breaking changes, and behavioral notes.
4. [Couchbase — Java SDK KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `GetResult`, mutations, CAS, and expiration.
5. [Couchbase — Java SDK Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): `lookupIn`, `mutateIn`, atomic specs, and errors.
6. [Couchbase — Java SDK SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): `cluster.query`, options, parameters, and index/consistency.
7. [Couchbase — Java SDK Error Handling](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): exceptions, SDK retries, ambiguous timeouts, and idempotency.
8. [Couchbase — Java SDK Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transactional operations and callback lifecycles.
9. [Spring Data Couchbase — Migration from 3.x to 4.x](https://docs.spring.io/spring-data/couchbase/reference/commons/migrating.html): configs, annotations, Templates, repositories, indexes, and Views.
10. [Spring Data Couchbase — Installation and Configuration](https://docs.spring.io/spring-data/couchbase/reference/couchbase/configuration.html): dependency/Boot compatibility and `AbstractCouchbaseConfiguration`.
11. [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Field`, `@Version`, and conversions.
12. [Spring Data Couchbase — Template & Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): fluent entity APIs, sub-document limits, and exception translation.
13. [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): derived queries, custom queries, and repository contracts.
14. [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html): created/modified fields and auditor contexts.
15. [Spring Data Commons — Upgrade Notes](https://docs.spring.io/spring-data/couchbase/reference/commons/upgrade.html): release-train upgrades and release-note links.
16. [Javadoc — Couchbase SDK 2.7 JsonObject](https://javadoc.io/static/com.couchbase.client/java-client/2.7.23/com/couchbase/client/java/document/json/JsonObject.html): historical JSON package proof.
17. [Javadoc — Couchbase SDK 3 JsonObject](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/json/JsonObject.html): current `com.couchbase.client.java.json` package.
18. [Project Reactor — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): retries/resubscription and error signals.
19. [Project Reactor — StepVerifier](https://projectreactor.io/docs/test/release/reference/): testing reactive pipelines.

> **Conclusion:** Whenever you encounter `JsonDocument`, `DefaultCouchbaseEnvironment`, `N1qlQuery`, `MutateInBuilder`, `rx.Observable`, `couchbaseTemplate.save`, or repository View APIs in an article, **identify the SDK/Spring Data generation before applying it**. Java SDK 2→3 and Spring Data Couchbase 3→4 introduced major architectural and semantic shifts; a simple rename is never enough. Always cross-check **resolved dependencies + exact-version Javadoc + Couchbase Server compatibility + raw JSON/storage contracts**, then test CAS, TTL, durability, auditing, SQL++ indexes, and reactive behavior. Safe migration means **data and business invariants stay intact**, not merely that the code compiles.
