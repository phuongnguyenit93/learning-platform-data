# Replica Reads and Freshness Tradeoffs

In **Spring Data Couchbase**, looking up an entity by document key normally prioritizes the **active** copy of the document. Couchbase can also store **replica** copies to improve fault tolerance and serve certain read patterns when availability or latency matters most. The Couchbase Java SDK provides methods such as `getAnyReplica(...)` and `getAllReplicas(...)` for that style of access.

The benefit can be substantial when the active node responds slowly or has an outage. However, **the fastest copy returned is not necessarily the newest**. A replica may lag behind active; two reads of the same key may see different versions; a deleted or recently updated document may also appear differently depending on mutation replication timing.

This lesson belongs to the **Extending with the SDK** chapter of the **SPRING_DATA_COUCHBASE** module: building a data access layer with document mapping, Repository, `CouchbaseTemplate`, SQL++, bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive API selection for performance, consistency, and operability.

The goal is knowing **when freshness can be traded for availability/latency**, how to implement a clean SDK adapter, and when **not** to use replica reads.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish active vBuckets, replica vBuckets, KV reads, and queries via the Index/Query Service.
2. Call `Collection.get(...)`, `getAnyReplica(...)`, and `getAllReplicas(...)` under the right contract.
3. Understand that `getAnyReplica` returns **active or replica**, never guarantees hitting a replica, and never guarantees the latest version.
4. Inspect `GetReplicaResult.isReplica()`, `cas()`, and JSON content to analyze replication lag.
5. Recognize that `getAllReplicas` is best-effort, individual errors may be ignored, and results do not automatically constitute a quorum.
6. Evaluate read-after-write, deletes/TTL, permission updates, pricing, inventory, and sensitive data.
7. Distinguish **write durability** from **read freshness/consistency**.
8. Avoid conflating SQL++ `REQUEST_PLUS` with KV replica read options.
9. Use Spring-managed `Cluster` and `Collection` for sync/reactive SDK paths while isolating SDK code inside an adapter.
10. Write integration tests and measure `stale read rate`, latency, and availability by workload and topology.

> **Principle:** Use active `get(...)` when business logic needs current state. Consider `getAnyReplica(...)` when **stale data is acceptable** and availability matters. Use `getAllReplicas(...)` when **observing multiple copies** or applying an explicit reconciliation algorithm—never treat it as automatic "pick the right data."

## 2. Sharding and Replication Overview

Couchbase distributes documents across **vBuckets** based on the document key. Each vBucket has one **active** copy and may have a number of **replica** copies per bucket configuration.

~~~text
Couchbase Cluster
  |
  +-- Node A: active vBucket for customer::42
  |       body: { "displayName": "New Minh", "revision": 12 }
  |
  +-- Node B: replica of the same vBucket
  |       body: { "displayName": "Minh", "revision": 11 }
  |
  +-- Node C: replica of the same vBucket
          body: { "displayName": "New Minh", "revision": 12 }
~~~

The example above illustrates a **transient lag state**, not a required topology. The `revision` value is an application-defined field for observation; Couchbase does not automatically create a JSON field with that name.

Key points to remember:

- Active handles the normal write path for the vBucket owning the key.
- Replicas receive mutations through Data Service replication.
- A replica is not a separate collection with an application-chosen key.
- Replica count, node placement, server groups, rebalancing, and failover are **cluster configuration/topology**, not `@Document` attributes.
- Intra-cluster replicas differ from **XDCR between datacenters/clusters**.
- Index Service index replicas are also not the same as Data Service KV replicas.

Document `customer::42` is still addressed by `bucket/scope/collection + document key`. The SDK selects the read source based on routing and the read API invoked.

## 3. What Options Exist When Reading a Key?

| Java SDK API | Copies Targeted | Sync Result Type | Usage Mindset |
| --- | --- | --- | --- |
| `collection.get(id)` | Active copy for the key | `GetResult` | Default when current data is needed |
| `collection.getAnyReplica(id)` | Active and available replicas; returns first success | `GetReplicaResult` | Availability/latency-first reads; may be stale |
| `collection.getAllReplicas(id)` | Requests available copies including active and replicas | `Stream<GetReplicaResult>` | Observation/reconciliation; best-effort |
| `collection.reactive().getAnyReplica(id)` | Same model, non-blocking | `Mono<GetReplicaResult>` | WebFlux/reactive |
| `collection.reactive().getAllReplicas(id)` | Same model, non-blocking | `Flux<GetReplicaResult>` | Observing multiple results |

These signatures reflect **Couchbase Java SDK 3.x**. Verify exact APIs against your project's pinned dependency.

A common misconception is interpreting `getAnyReplica` as "always read from a replica to offload active." Per the SDK, this method can return **active or a replica**: whichever responds successfully first wins.

## 4. Data Example: Read-After-Write May Return Stale Data

Suppose an application manages customer profiles:

~~~json
{
  "tenantId": "tenant-01",
  "display_name": "Minh",
  "revision": 11,
  "updatedAt": "2026-11-25T02:00:00.000Z"
}
~~~

At T1, Spring Data Repository or the SDK updates the name to `New Minh` and `revision` to 12.

~~~text
T0    Active = revision 11       Replica = revision 11
T1    Active receives mutation 12 Replica still has revision 11
T2    Write acknowledged per operation's durability
T3    getAnyReplica(id) may receive result from Replica 11
T4    Replica catches up to revision 12
~~~

Exact timing depends on durability settings, replica count, and network paths; the timeline only illustrates possible replica lag without synchronization guarantees.

If a user just clicked "Rename" and reloads their profile via a replica read, the UI **may show the old name**, making them think saving failed. This is a **read-after-write UX contract** bug, not necessarily a lost write.

### What Matters More Than Average Latency

Some use cases tolerate data stale by a few hundred milliseconds, but cannot tolerate scenarios like:

- **Revoking permissions** while a replica still returns `permission=true`.
- Updating **price/inventory** while a replica returns the prior price.
- Locking an account while a replica still reports `active=true`.
- Expiring credentials while a stale state keeps allowing access.

For data **used to make impactful decisions**, prefer an authoritative source/consistency level rather than picking the fastest responder just for nice p50 numbers.

## 5. Reading Active via `get(...)`

This is the standard KV read path:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;

public String readDisplayNameFromActive(
        Collection customers, String id) {

    GetResult result = customers.get(id);
    return result.contentAsObject()
            .getString("display_name");
}
~~~

`Collection.get` reads by document key and needs no secondary index like a SQL++ `WHERE` query.

Strengths:

- Reflects active state rather than a lagging replica.
- The baseline choice for read-after-write, read-before-CAS-write, permission state, and decision-critical data.
- Exposes `GetResult.cas()` for expected CAS in a subsequent conditional mutation.

However, never claim `get` creates a **multi-document** or cross-request **snapshot**: two consecutive `get` calls can still observe different versions if another writer updates in between. Active reads can also time out or fail when nodes or topology encounter issues.

## 6. `getAnyReplica(...)` Returns the First Successful Copy

Reading data where staleness is acceptable:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetReplicaResult;

public record CustomerPreview(
        String displayName,
        boolean fromReplica) {}

public CustomerPreview readPreview(
        Collection customers, String id) {

    GetReplicaResult result =
            customers.getAnyReplica(id);

    return new CustomerPreview(
            result.contentAsObject().getString("display_name"),
            result.isReplica());
}
~~~

`GetReplicaResult` provides content-reading methods similar to `GetResult`, plus:

- `isReplica()`: whether the result came from a replica or active.
- `cas()`: CAS of **the copy that was read**.
- `contentAsObject()` or an appropriate transcoder for the body.

### What `getAnyReplica` Does Not Promise

- Does not guarantee reading from a replica; active may win the race.
- Does not guarantee the newest body on active.
- Does not guarantee faster response than `get` under every load/topology.
- Does not make subsequent requests stick to the replica read previously.
- Does not guarantee a result if every copy errors or the key does not exist.
- Does not pick the copy with the "highest" CAS.

On the blocking path, when no successful copy can be returned, the API can throw `DocumentUnretrievableException`—do not assume every failure is `DocumentNotFoundException`. Distinguish **no readable copy found**, **key genuinely does not exist**, and **network/cluster error** per specific error semantics.

## 7. `getAllReplicas(...)` for Observing Multiple Copies

When you need to inspect whichever copies the SDK can retrieve:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetReplicaResult;
import java.util.List;
import java.util.stream.Stream;

public record ReplicaObservation(
        boolean fromReplica,
        long cas,
        Long revision,
        String displayName) {}

public List<ReplicaObservation> inspectCopies(
        Collection customers, String id) {

    try (Stream<GetReplicaResult> results =
                 customers.getAllReplicas(id)) {

        return results
                .map(result -> new ReplicaObservation(
                        result.isReplica(),
                        result.cas(),
                        result.contentAsObject().getLong("revision"),
                        result.contentAsObject().getString("display_name")))
                .toList();
    }
}
~~~

Meaning:

- `getAllReplicas` can yield multiple results from **active and available replicas**.
- `isReplica()` classifies each source.
- `revision` is an **application field for illustration**, not an SDK-assigned sequence number.
- `cas()` is a version token for conditional writes, **not a global clock or ordering index for picking the newest copy**.

### "All" Is Still Best-Effort

The SDK documents that individual errors may be ignored. Therefore:

1. The returned list **may miss** some copies due to errors, network issues, or timeouts.
2. An empty result or missing copy **does not prove the document was deleted**.
3. Element count may be smaller than the configured active + replica count.
4. Emission order is **not newest → oldest**.
5. Never treat "majority of returned copies agree" as a DIY quorum-read protocol.
6. Reading all copies increases network requests, payload bytes, and decoding CPU.

Appropriate for **diagnostics, observing transient lag, and certain availability-first read patterns**. If you only need to return a preview, `getAnyReplica` is usually much simpler.

## 8. `isReplica()` and CAS Provide No Freshness Guarantee

Suppose results look like:

| Source | `isReplica()` | Business `revision` | `cas()` |
| --- | --- | ---: | --- |
| Active | false | 12 | opaque-token-A |
| Replica 1 | true | 11 | opaque-token-B |
| Replica 2 | true | 12 | opaque-token-C |

This table intentionally shows symbolic CAS strings. In Java, `cas()` is a `long`; its meaning is an **opaque version token**, not a monotonically increasing chronological counter.

Do not write:

~~~java
// DO NOT USE: CAS is not defined as a timestamp/sequence for sorting.
GetReplicaResult newest = results.stream()
        .max(Comparator.comparingLong(GetReplicaResult::cas))
        .orElseThrow();
~~~

If the application maintains a reliable `revision`, you can **observe lag** via that revision. Yet even if all returned copies report revision 12:

- They may have been read **at different instants**.
- They do not form a multi-document snapshot.
- They say nothing about mutations **in flight** after each copy was read.
- Producers must increment `revision` consistently; if any writer skips it, comparison loses meaning.

### Using a Replica's CAS for Subsequent Writes?

A CAS obtained from a replica may already be stale. Using it as `expectedCas` for a replace on active can get rejected with a CAS mismatch. For reliable optimistic locking, **read from active** and then perform the conditional write, handling conflicts per business rules.

## 9. Read-Path Selection Policy by Use Case

| Need | Initial Choice | Why |
| --- | --- | --- |
| Display-name preview tolerant of brief staleness | `getAnyReplica` may fit | Prioritizes returning something if one node is slow |
| Informational product feed | Replica read may be considered | Must document/label acceptable staleness |
| Reading profile right after updating it | Active `get` | Avoids "showing the old name again" |
| Permission checks / revocation | Source with strict consistency policy | Stale authorization is unsafe |
| Price at checkout step | Active + verify price at commit | Never use stale preview as final price |
| Checking stock before deducting inventory | Conditional mutation / transaction | Replica read does not enforce invariants |
| Granting quota | CAS / transaction / invariant design | Replica get is read-only and may be stale |
| Near-real-time count dashboard | Suitable aggregate / materialized view | Do not treat single-key replica reads as a snapshot |
| Inspecting active/replica divergence | `getAllReplicas` | Observation only, not quorum inference |
| Exporting report as of T0 | Dedicated snapshot / versioned export | A series of replica reads does not form a snapshot |

**Freshness is a business requirement**, not a blanket performance flag. One application can use active reads for checkout and replica reads for previews on **the same collection**.

## 10. Spring-Managed Cluster, Bucket, and Collection

Since this lesson belongs to **Extending with the SDK**, the adapter must share the same infrastructure as Spring Data:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import org.springframework.stereotype.Component;

@Component
public final class CustomerReplicaReader {

    private final Collection customers;

    public CustomerReplicaReader(Cluster cluster) {
        this.customers = cluster.bucket("shop")
                .scope("crm")
                .collection("customers");
    }

    public CustomerPreview preview(String id) {
        var result = customers.getAnyReplica(id);
        return new CustomerPreview(
                result.contentAsObject().getString("display_name"),
                result.isReplica());
    }
}
~~~

`Cluster` is managed by Spring Boot/Spring Data or project configuration. Never call `Cluster.connect(...)` per request and never call `cluster.disconnect()` in the adapter. `Bucket`/`Scope`/`Collection` handles can be retained long-term.

**Sharing `Cluster` is not enough.** You must also select the exact `bucket/scope/collection`. Entities may declare `@Scope("crm")` and `@Collection("customers")`, whereas SDK `bucket.defaultCollection()` points to a different keyspace.

### Preserve Mapping Conventions

If the Spring Data entity has:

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
}
~~~

then raw SDK `contentAsObject().getString("display_name")` reads the **stored** field name. It does not invoke `CouchbaseConverter` or map `@Field` to the Java `displayName` property.

Return a **DTO/read model** from the replica adapter—never pass a raw partial body into `repository.save(...)` as a full entity.

## 11. Boundaries Between Repository, Template, and SDK

In a Spring Data Couchbase application:

- `CouchbaseRepository.findById(id)` handles standard entity access under Repository semantics.
- `CouchbaseTemplate` offers finer operation and mapping control when needed.
- SDK `Collection.get(...)` explicitly performs an active KV read.
- SDK `Collection.getAnyReplica(...)` and `getAllReplicas(...)` are explicit replica-aware APIs.

Do not assert that "Repository can never work with replicas" across all versions or extensions. However, when the current abstraction **does not expose replica reads with a clear contract**, writing an SDK adapter is the transparent solution.

Do not blindly replace every Repository method with `getAnyReplica` just to look "more HA." Doing so alters **read semantics**, which must be driven by product requirements.

### Intent-Expressing Port

~~~java
public interface CustomerReadPort {

    CustomerPreview readPossiblyStalePreview(String id);

    CustomerSnapshot readAuthoritative(String id);
}
~~~

Example:

~~~java
public record CustomerSnapshot(
        String displayName,
        long cas) {}

public CustomerSnapshot readAuthoritative(String id) {
    var result = customers.get(id);
    return new CustomerSnapshot(
            result.contentAsObject().getString("display_name"),
            result.cas());
}
~~~

Method names like `readPossiblyStalePreview` keep callers from **mistaking** the result for the latest authoritative copy. If consumers do not need CAS, omit that token from the public API rather than exposing it just "to have extra metadata."

## 12. Distinguishing Replica Reads from Index Replicas and SQL++

An example SQL++ query:

~~~sql
SELECT META(c).id AS id,
       c.display_name AS displayName
FROM `shop`.`crm`.`customers` AS c
WHERE c.tenantId = $tenantId
  AND c.active = TRUE
ORDER BY c.display_name ASC, META(c).id ASC
LIMIT $limit;
~~~

This query is **not** `getAnyReplica`. It runs through the Query Service and typically uses a secondary index to filter/sort rows rather than performing a KV lookup by known key.

**Do not conflate** these concepts:

| Concept | What Purpose Does It Serve? |
| --- | --- |
| KV active/replica | Selecting which document copy to read by key in Data Service |
| Secondary index | Locating documents/rows matching SQL++ predicates |
| Index replica | Improving Index Service availability per configuration |
| SQL++ scan consistency | Controlling index freshness the query waits for/observes |
| XDCR | Replication across deployments/datacenters |
| Transaction | Preserving multi-operation invariants within supported scope |

An SDK `Cluster.query(...)` call does not automatically run against KV replicas merely because it shares a `Cluster` with `Collection.getAnyReplica(...)`.

## 13. `REQUEST_PLUS` Is Not a Replica Freshness Switch

In the Java SDK, SQL++ can be told to wait for indexes:

~~~java
import com.couchbase.client.java.query.QueryScanConsistency;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

var options = queryOptions()
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS);
~~~

`REQUEST_PLUS` primarily governs **index scan consistency** of a SQL++ query: the Query Service waits for indexes to reflect mutations per that option's semantics, potentially increasing latency.

It does **not**:

- Turn `getAnyReplica(...)` into an active read.
- Force all KV replicas to synchronize at the moment of an HTTP request.
- Provide a shared snapshot across multiple paginated requests.
- Create a transaction or stop writers from mutating data afterward.

`NOT_BOUNDED` is the SQL++ option for not waiting for the index to catch up. Never use query consistency flags as a fix for KV replica lag; they belong to two different paths.

## 14. How Write Durability Affects the Staleness Window

Normal mutations are processed on active and replicated to replicas. Couchbase supports **durable writes** at levels:

- `DurabilityLevel.MAJORITY`.
- `DurabilityLevel.MAJORITY_AND_PERSIST_TO_ACTIVE`.
- `DurabilityLevel.PERSIST_TO_MAJORITY`.

SDK example:

~~~java
import com.couchbase.client.java.durability.DurabilityLevel;
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;

customers.upsert(
        "customer::42",
        body,
        upsertOptions().durability(DurabilityLevel.MAJORITY));
~~~

Durability specifies **the replication/persistence acknowledgment level a mutation must reach** before reporting success, depending on topology and Server semantics. It can narrow some replica-lag windows at write completion, yet:

1. It does not automatically force **every** replica to hold the latest version.
2. With multiple replicas, a majority need not include the specific replica `getAnyReplica` hits.
3. Right after that write, **newer mutations** can arrive, so reads may still observe older or mixed states.
4. Do not enable a durability level on writes and assume all reads at any point become linearizable.
5. Durability adds latency/throughput cost that must be benchmarked against your workload.

Couchbase provides specific guidance on durability levels and preferred-server-group replica reads. Guarantees based on replica count and topology must be verified **for your exact Server/SDK versions and bucket configuration**—never generalize from a single `MAJORITY` setting.

## 15. Replica Reads, Availability, and Failover

When the active node is slow or unreachable, replicas can help **retrieve a copy** faster instead of stalling on active.

~~~text
Client ── get(id) ──────> Slow / unresponsive Active
Client ── getAnyReplica(id) ──> Active + replicas
                                    |
                                    +-- first successful copy
~~~

However, note:

- `getAnyReplica` is not a **failover promotion** mechanism; the SDK/cluster handle topology and failover separately.
- There is no promise that every active outage is rescued by replicas—replicas can also fail, be absent, or sit behind unstable topology.
- If a bucket is configured with **0 replicas**, there are no secondary copies to improve read options.
- Rebalance, failover, and topology updates shift active/replica placement; `isReplica()` describes the source **of that single read**.
- Higher read availability can come at the cost of lower freshness. That is a design tradeoff, not an SDK bug.

Right after failover, test client re-routing, durability-confirmed data, and time for the service to return to healthy operation.

## 16. Deletes and TTL: Gone Documents Can Still Mislead

Two scenarios demand caution:

### Recently Deleted Document

~~~text
T0 Both Active and Replica hold customer::42
T1 Active processes delete customer::42
T2 A replica may not reflect the delete yet
T3 Replica read can still observe the old copy
~~~

If the UI only shows a preview, this brief window may be acceptable. However, if a user just revoked an access token or permission, reading a stale replica for re-authentication is unsafe.

### Documents with TTL

TTL expires documents under Couchbase policy. Replicas and expiry/delete visibility may not take effect at the exact same instant across all scenarios. Never treat a replica read returning a body as proof that a token or session is still valid under current policy.

Perform authorization, expiry, and invariant checks on paths **designed for correctness** instead of using replica previews as the source of truth.

**Never assume:** "The replica still has the document" means "the document is still valid," or "one replica returned not found" means "every copy is deleted."

## 17. Reading Multiple Copies Does Not Create True Consensus

One might be tempted to write:

~~~text
Read active + 2 replicas
If 2 out of 3 copies return name "Minh", return "Minh"
~~~

This approach has several flaws:

1. `getAllReplicas` is **best-effort**; not every copy is guaranteed to respond.
2. Copies are read **at different points in time**, not as an atomic snapshot.
3. A missing copy may be a read error, not a vote for "document absent."
4. New mutations can land right after one copy was read.
5. CAS is opaque; "larger CAS" is not a criterion for newer data.
6. A majority among responding copies is not equivalent to a Server-enforced quorum protocol.
7. Reading from multiple copies multiplies network/CPU load, potentially worsening strain when the cluster is degraded.

If the application requires a stronger read protocol, use a design officially supported by Couchbase Server/SDK or an appropriate transaction/invariant at the right layer—never build DIY consensus in a Java stream.

## 18. Server Group–Preferred Replica Read Path

In supported versions, Couchbase allows configuring **server groups** and selecting `ReadPreference.PREFERRED_SERVER_GROUP` to prefer reading from a desired server group, such as nodes in the same availability zone to cut cross-AZ network costs.

Version prerequisites to verify:

- Java SDK **3.7.4 or higher** with Couchbase Server **7.6.2 or higher** per feature documentation.
- Cluster environment configured with **preferred server group**.
- Server groups and replica placement must align; rebalancing may be required after topology changes.
- Read preference controls **preferred routing**—it does not turn a replica into the latest copy.

Example API shape:

~~~java
import com.couchbase.client.java.kv.ReadPreference;

import static com.couchbase.client.java.kv.GetAnyReplicaOptions
        .getAnyReplicaOptions;

var result = customers.getAnyReplica(
        "customer::42",
        getAnyReplicaOptions()
                .readPreference(ReadPreference.PREFERRED_SERVER_GROUP));
~~~

**Prerequisite:** the preferred server group must already be configured in the SDK environment. Without matching configuration or supporting Server/SDK versions, do not copy this snippet into production assuming local-zone reads will magically work.

Especially for consistency-sensitive data, Couchbase advises weighing replica preference very carefully. Never use cross-AZ cost optimization as an excuse to break read-after-write contracts.

## 19. Reactive `getAnyReplica`: Never Block the Event Loop

With Spring WebFlux, obtain the reactive collection from the SDK `Collection` provided by the Spring-managed `Cluster`:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetReplicaResult;
import reactor.core.publisher.Mono;

public Mono<CustomerPreview> previewReactive(
        Collection customers, String id) {

    return customers.reactive()
            .getAnyReplica(id)
            .map(result -> new CustomerPreview(
                    result.contentAsObject().getString("display_name"),
                    result.isReplica()))
            .switchIfEmpty(Mono.error(
                    new IllegalStateException(
                            "No readable copy returned")));
}
~~~

In the reactive Java SDK, `getAnyReplica` can complete empty if read requests yield no successful result per SDK semantics. Thus **`Mono.empty` does not automatically mean the document truly does not exist on active**.

Do not do this:

~~~java
// WRONG: blocking getAnyReplica executes eagerly.
Mono<CustomerPreview> bad = Mono.just(
        previewBlocking(customers, id));
~~~

or:

~~~java
// WRONG on the WebFlux event loop: block() turns reactive into blocking.
CustomerPreview bad = previewReactive(customers, id).block();
~~~

A non-blocking application must return `Mono<CustomerPreview>` to the controller or compose it with Reactor operators without calling `block()` on the event loop.

## 20. Reactive `getAllReplicas` and `collectList()` Bounds

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetReplicaResult;
import reactor.core.publisher.Mono;

import java.util.List;

public Mono<List<ReplicaObservation>> inspectCopiesReactive(
        Collection customers, String id) {

    return customers.reactive()
            .getAllReplicas(id)
            .map(result -> new ReplicaObservation(
                    result.isReplica(),
                    result.cas(),
                    result.contentAsObject().getLong("revision"),
                    result.contentAsObject().getString("display_name")))
            .collectList();
}
~~~

Unlike a SQL++ query returning millions of rows, `getAllReplicas` for **a single key** is naturally bounded by the topology's active + replica count. Thus `collectList()` stays small here.

However:

- Do not treat `collectList()` as proof that **all replicas responded**.
- Across multiple keys, `flatMap(id -> getAllReplicas(id))` can fan out many concurrent operations; bound concurrency.
- Copies may arrive out of order.
- Define timeouts, cancellation behavior, metrics, and error handling clearly.
- Never replace a correctness-critical active read by fetching all copies and picking randomly.

For availability-oriented reads, `getAnyReplica` usually fits better than `getAllReplicas` because it avoids complex client-side selection logic.

## 21. SDK Replica Reads Do Not Auto-Run Spring Converters

A Spring Data entity:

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

Raw SDK replica read:

~~~java
GetReplicaResult result = customers.getAnyReplica(id);

String rawName = result.contentAsObject()
        .getString("display_name");
~~~

The SDK call **does not automatically apply** Repository or `CouchbaseTemplate` converters. It reads the JSON body from whichever copy responded.

Consequences:

- `@Field("display_name")` must be reflected in the JSON path.
- Entity `@Version`/CAS does not turn raw JSON into a complete entity.
- Custom converters for `Instant`, enums, or value objects may need explicit mapping.
- Spring Data type discriminators may require filtering/checking when a collection holds multiple entity types.
- If a DTO lacks fields, never pass it to `repository.save(...)` to perform a full document update.

**Replica reads should be read-only paths.** When updates follow a read, read active with CAS and execute a conditional write rather than treating stale replica data as safe to overwrite.

## 22. Multi-Tenancy and Authorization: Never Decide Based on Stale Data

This design mistake has far worse consequences than showing an old display name.

Suppose a document contains:

~~~json
{
  "tenantId": "tenant-01",
  "canDownloadInvoice": true,
  "updatedAt": "2026-11-25T02:00:00Z"
}
~~~

An admin just revoked invoice download access, yet a replica still holds `canDownloadInvoice=true`. If the service trusts the replica and serves the invoice, the system can **bypass the latest authorization decision**.

Principles:

1. Extract the tenant from the **authenticated principal/context**—never trust only a client-supplied field.
2. Read authorization state from a source designed **for the required consistency level**.
3. Never use replica reads for permission revocation, account locking, final pricing, or fund transfers when staleness is unacceptable.
4. Key-based KV reads must still enforce authorization; knowing a key does not grant access.
5. Service credentials/RBAC may span multiple tenants; the business layer must filter scope.
6. Never log full bodies, tokens, or PII into metrics while measuring replica lag.

**A faster API returning stale authorization decisions is not a successful optimization.**

## 23. Conditional Fallback: Stale Preview vs. Authoritative Read

A clean strategy separates two methods:

~~~java
public interface CustomerReader {

    CustomerPreview previewPossiblyStale(String id);

    CustomerSnapshot currentForUpdate(String id);
}
~~~

Implementation:

~~~java
@Override
public CustomerPreview previewPossiblyStale(String id) {
    GetReplicaResult r = customers.getAnyReplica(id);
    return new CustomerPreview(
            r.contentAsObject().getString("display_name"),
            r.isReplica());
}

@Override
public CustomerSnapshot currentForUpdate(String id) {
    GetResult r = customers.get(id);
    return new CustomerSnapshot(
            r.contentAsObject().getString("display_name"),
            r.cas());
}
~~~

Another pattern is trying active `get(id)` first and **falling back to `getAnyReplica(id)` on permitted error types**. However:

- Only do this if the product **tolerates stale data**.
- Never fall back on auth/RBAC or validation errors.
- Never turn every `DocumentNotFoundException` into a replica read that accidentally "resurrects" deleted documents.
- Fallback adds an extra read attempt, which can raise latency when the cluster is degraded.
- Enforce proper timeout budgets and circuit breaker/failure policies.

### Unretrievable Error Differs from Non-Existent Data

For example, an active timeout while a replica still holds an older copy differs from "document does not exist in the system." Differentiate responses:

- `200 OK` for preview if staleness is permitted by contract.
- `404 Not Found` only when the application has appropriate evidence the key truly does not exist, per policy.
- `503 Service Unavailable` or a transient error when no sufficiently reliable source can confirm state.

Never map every `DocumentUnretrievableException` to `404` merely because the class name contains "document."

## 24. Should You Surface a "Stale" Flag to Clients?

`GetReplicaResult.isReplica()` only identifies the **read source**, not whether the data is actually stale. A replica may be completely caught up with active. Conversely, an active read can become stale immediately afterward if another writer updates the document.

Therefore a response might include:

~~~json
{
  "customer": {
    "displayName": "Minh"
  },
  "readSource": "REPLICA",
  "freshnessGuarantee": "BEST_EFFORT"
}
~~~

Do not set `stale=true` solely from `isReplica()==true` and treat it as an exact lag measurement. To report "as of," you need a timestamp/revision **properly maintained by producers**, with clear documentation of what milestone it reflects.

A simpler API contract states explicitly: preview endpoints **may return stale data**, whereas edit/checkout endpoints always read current state before commit. Document freshness guarantees in the service contract, not just on internal dashboards.

## 25. Measuring Replica Lag Without Falling into the CAS Trap

One experimental approach:

1. Write document `revision=1` to active.
2. Write `revision=2, 3, ...` sequentially.
3. After each mutation, read active with `get` and inspect `getAnyReplica`/`getAllReplicas`.
4. Record each result's `revision` and `isReplica()`.
5. Measure elapsed time until all **observed** replicas reflect the target revision within a test window.
6. Repeat across multiple keys/vBuckets and under cluster load.

Important:

- `revision` must be incremented consistently by producers (this is an **application field**).
- `cas()` is opaque—never use `max(cas)` to infer freshness.
- `getAllReplicas` may omit copies due to best-effort behavior; an unobserved copy does not mean infinite lag.
- Concurrent mutations can interleave, making "all copies equal" only a momentary observation.
- If a maximum staleness SLA of `N` seconds is required, validate the SLA by measuring lag distributions under configuration and designing appropriate fallback/refresh behavior.

For production metrics, avoid logging PII; use anonymized key IDs and relevant revisions/timestamps.

## 26. Experiment Table with Interleaved Writes and Reads

Suppose a document has `revision` and the following states:

| Time | Action | Active | One Replica | Possible `getAnyReplica` |
| --- | --- | --- | --- | --- |
| T0 | Synchronized | v1 | v1 | v1 |
| T1 | Write v2 without waiting for all replicas | v2 | v1 | v1 **or** v2 |
| T2 | Replica catches up | v2 | v2 | v2 |
| T3 | Write v3 | v3 | v2 | v2 **or** v3 |
| T4 | Delete doc | Gone | May briefly hold v3 | Varies by copy |
| T5 | Copies reflect delete | Gone | Gone | No body returned |

This table is not a timing or ordering guarantee for any specific cluster. It simply helps learners visualize why picking the first response can alter read behavior.

### Durability Caveat

If mutations require high durability, certain intermediate states may change or not be observed the same way. Do not treat this illustrative table as a deterministic Couchbase schedule across every configuration.

## 27. Performance: Potentially Faster, Potentially Costlier

Replica reads sometimes help when active is slow or a replica sits closer to the client. Yet request counts, processing, and topologies vary.

Measure separately:

| Metric | Meaning |
| --- | --- |
| p50/p95/p99 of `get` | Active KV baseline |
| p50/p95/p99 of `getAnyReplica` | Benefit/cost of racing multiple copies |
| p50/p95/p99 of `getAllReplicas` | Cost of fetching multiple copies |
| `isReplica()` ratio | Share of races won by replicas |
| Stale observation rate | Rate at which returned revision lags a reference milestone by design |
| Availability/error rate | Share of requests receiving a copy while active is slow |
| Bytes and SDK resources | Extra payload/network/CPU from reading multiple copies |
| Retries/timeouts | Impact when certain nodes fail |
| Server-group/zone egress | Cross-zone read cost |
| Topology/failover recovery time | Time for the service to stabilize |

Do not claim `getAnyReplica` is always faster than `get`, because it can fan out multiple requests and face differing contention and network paths. `getAllReplicas` usually performs more total work and is not a default endpoint optimization tool.

### Never Optimize by Changing Semantics Quietly

If an endpoint decides "should this payment be approved," a benchmark measuring only latency while ignoring **stale decision rate** is incomplete. Include correctness in acceptance criteria—never trade correctness for a few milliseconds without business sign-off.

## 28. Common Mistakes and Fixes

| Misconception | Why It Is Wrong | Right Approach |
| --- | --- | --- |
| "`getAnyReplica` always reads a replica" | Active can win too | Inspect `isReplica()` |
| "The first copy returned is the newest" | Replicas can lag | Make freshness tradeoffs explicit |
| "`getAllReplicas` returns every single copy" | Best-effort; individual errors can be skipped | Use for observation, not quorum inference |
| "Highest CAS is the newest copy" | CAS is opaque | Never use CAS as a timestamp |
| "With `MAJORITY`, all replicas are current" | Majority is not all | Understand replica count and topology |
| "`REQUEST_PLUS` makes KV replicas fresh" | That is SQL++ scan consistency | Separate Data Service from Index Service |
| "Replica reads always increase availability" | Replicas may not exist or may all fail | Test topology and failure modes |
| "Replica still holds token means token is valid" | Deletes/TTL may not have propagated | Use an authoritative auth source |
| "Retry until a replica returns a body" | May read a deleted document | Classify errors and policy |
| "Repository shares Cluster so raw SDK maps entities" | SDK does not run converters | Map DTOs explicitly and match field names |
| "`getAllReplicas` is snapshot-consistent" | Copies are read at different times | Use dedicated snapshots/transactions |
| "A replica missing the update means the write failed" | May simply be replication lag | Check mutation acknowledgment and durability |
| "`isReplica` is a staleness metric" | Source is not freshness | Track revision/freshness independently |
| "Server group preference gives stronger consistency" | It is a routing preference | Balance latency/zone cost vs. stale tolerance |
| "XDCR works just like KV replicas" | Different replication layer | Respect cluster boundaries |

## 29. Integration Tests: Success Cases

A purposeful test suite:

1. Seed a document in `shop.crm.customers` with `revision=1`.
2. Verify `customers.get(id)` reads both body and CAS.
3. Call `customers.getAnyReplica(id)` and verify `GetReplicaResult` contains a valid body and `isReplica()` returns the source boolean.
4. Call `customers.getAllReplicas(id)` and record how many copies were read; do not assert it always equals configured copies if faults occur.
5. Mutate to `revision=2` and observe whether `revision=1` can appear within a transient window.
6. Wait for catch-up using an appropriate test mechanism and verify copies converge to `revision=2`.
7. Test concurrently across multiple keys mapped to different vBuckets.
8. Account for replica counts = 0, 1, 2... and actual topology; never hard-code tests that only pass with exactly 2 replicas.
9. When using `@Field("display_name")`, verify SDK reads the raw field correctly and Repository reads the entity back cleanly.
10. Test both sync and reactive paths on your pinned SDK/Spring Data versions.

### Avoid Timing-Dependent Flaky Assertions

**Do not** assert: "Immediately after writing, `getAnyReplica` is guaranteed to return v1." It may return active v2 or an already caught-up replica.

Instead:

- Assert **guaranteed API invariants**.
- Record stale observations as probability/lag measurements.
- Use controlled configuration or network fault injection when testing failover.
- Avoid fixed-millisecond sleeps masquerading as consistency proofs.

## 30. Integration Tests: Failures and Security

### A. Slow Active / Responsive Replica

Experiment in a fault-injectable environment:

~~~text
Given the active path is slowed per test scenario
When  calling get(id) and getAnyReplica(id)
Then  compare latency and error rates
And   inspect the returned source via isReplica()
~~~

`getAnyReplica` need not succeed 100% of the time; the goal is **measuring** availability under that topology.

### B. Deletes and TTL

~~~text
Given a document has a TTL or is about to be deleted
When  reading via getAnyReplica right before/after mutation
Then  track observed discrepancies
And   ensure security endpoints never decide based on stale results
~~~

### C. Permission Changes

1. Grant `allowed=true`.
2. Revoke permission via an authoritative mutation.
3. Verify the authorization endpoint does **not** rely on a replica preview.
4. You do not need to force the SDK to return stale data to prove policy; verify the configured service path.

### D. All Copies Failing

- Simulate no copy succeeding and classify `DocumentUnretrievableException` and timeouts on blocking calls.
- On reactive paths, verify empty/error semantics per SDK contract—never blindly turn them into `404`.
- Confirm logs contain no PII, bodies, or tokens.
- Verify fallbacks never bypass tenant authorization.

### E. Two Collections with the Same Key

Write `customer::42` in `shop.crm.customers` and a different document under `shop._default._default`. Tests must prove the adapter reads the **right keyspace**, not merely the right document ID string.

## 31. Application Architecture and Review Checklist

### Choose Semantics First

- [ ] Each endpoint explicitly states whether staleness is acceptable.
- [ ] Data driving permissions, pricing, quotas, or inventory never reads replicas carelessly.
- [ ] Read-after-write flows use an active/consistency-appropriate path.
- [ ] `getAllReplicas` is never turned into a homemade quorum protocol.
- [ ] Policies define when to return `404`, `503`, or best-effort data.
- [ ] Replica reads are never substituted for an "as of T0" snapshot.

### Connections and Data

- [ ] Inject Spring-managed `Cluster`.
- [ ] Target the right bucket/scope/collection.
- [ ] Raw SDK mapping uses actual stored JSON fields rather than relying on `@Field` automatically.
- [ ] Tenant authorization, discriminators, and read-model DTOs are preserved.
- [ ] CAS from a replica is never treated as proof of current state.
- [ ] Replica reads are never the sole precondition for constrained writes.

### Operations

- [ ] Bucket replica count and placement are verified.
- [ ] Latency, stale observations, and availability are measured together.
- [ ] Failover, rebalance, and network faults are tested in controlled environments.
- [ ] Timeouts and retries are configured deliberately.
- [ ] When using server-group read preference, SDK/Server versions and topology are verified.
- [ ] Reactive paths never call `block()` on the event loop.
- [ ] Metrics never contain PII or secrets.
- [ ] Network egress/cost of multi-copy reads is evaluated.
- [ ] Public API docs state what freshness guarantees clients can expect.

## 32. Hands-On Exercise

Design two endpoints for a customer:

**Endpoint A — Possibly Stale Preview**

~~~http
GET /customers/{id}/preview
~~~

Requirements:

1. Use the Spring-managed `Cluster`.
2. Build an SDK adapter targeting `shop.crm.customers` and calling `getAnyReplica(id)`.
3. Return a slim DTO containing display name and `readSource` metadata if helpful.
4. Enforce tenant authorization via trusted context—never trust only a stale document field.
5. When no successful copy is returned, handle errors per semantics; do not blindly map to `404`.
6. Measure p95 latency and `isReplica()` ratio.

**Endpoint B — Read for Editing**

~~~http
GET /customers/{id}/edit
~~~

Requirements:

1. Use active `Collection.get(id)` or an appropriate Repository/Template path.
2. Return full required data plus the CAS/version token if the UI uses optimistic locking.
3. On edit submission, enforce expected CAS and update permissions at the right moment.
4. Never take a stale replica body and unconditionally replace the full document.
5. Test concurrent writers, CAS mismatch, and TTL/delete between read and write.

**Extension — Diagnostics**

1. Call `getAllReplicas(id)` in an operator-only test tool.
2. Record `isReplica`, `cas`, `revision`, and per-result latency without logging PII.
3. Demonstrate that result ordering is not guaranteed.
4. Increase mutation durability and measure the effect on both write latency and stale observations.
5. If supported by infrastructure, enable `ReadPreference.PREFERRED_SERVER_GROUP` and compare cross-zone latency/egress against freshness differences.
6. Run fault injection to test slow active nodes without impacting production clusters.

### Self-Check Questions

1. How do replica vBuckets differ from XDCR across clusters?
2. Why can `getAnyReplica` return a result from active?
3. Does `getAllReplicas` guarantee returning every copy?
4. Does `isReplica()` mean the data is stale?
5. Why must `max(cas)` never be used to pick the newest copy?
6. Does `DocumentUnretrievableException` always mean the document was deleted?
7. How can read-after-write be affected when using replicas?
8. Why should permissions, pricing, inventory, and quotas not rely on stale replicas?
9. Does `MAJORITY` durability force all replicas to be updated?
10. Does `REQUEST_PLUS` make `getAnyReplica` return the newest copy?
11. Can `getAllReplicas` serve as a DIY quorum? Why or why not?
12. When is a replica-aware SDK adapter preferable to a default Repository query?
13. How does the reactive path differ from the blocking path, and does it change consistency?
14. Why can preferred server groups cut egress yet increase the chance of reading lagging replicas?
15. When is a snapshot/versioned export required instead of replica reads?

## 33. Official Documentation and Version Notes

- [Couchbase Java SDK — Data Modelling, Durability, and Consistency](https://docs.couchbase.com/java-sdk/current/concept-docs/data-durability-acid-transactions.html): active/replica reads, durable writes, and preferred server groups.
- [Couchbase Java SDK — KV Data Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): KV get, expiry, CAS, and durability.
- [Java SDK API — Collection](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/Collection.html): `get`, `getAnyReplica`, `getAllReplicas`.
- [Java SDK API — GetReplicaResult](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/GetReplicaResult.html): `isReplica()`, `cas()`, and body decoding.
- [Java SDK API — GetAnyReplicaOptions](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/GetAnyReplicaOptions.html): timeout, transcoder, and read preference.
- [Java SDK API — ReadPreference](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/ReadPreference.html): `PREFERRED_SERVER_GROUP` and `NO_PREFERENCE`.
- [Java SDK API — ReactiveCollection](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/ReactiveCollection.html): `Mono<GetReplicaResult>`, `Flux<GetReplicaResult>`, and empty-result semantics.
- [Couchbase Java SDK — Reactive APIs](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-async-apis.html): non-blocking execution, publishers, and lifecycle.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): entity reads, converters, and repositories.
- [Spring Data Couchbase — Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): control levels with Template and SDK.
- [Couchbase Server — SQL++ Query Scan Consistency](https://docs.couchbase.com/server/current/learn/services-and-indexes/indexes/index-scans.html): index scan consistency, distinct from KV replica reads.

**Compatibility note:** Examples use standard **Couchbase Java SDK 3.x** APIs. In particular, replica sub-document methods and preferred server groups have Couchbase Server/SDK version prerequisites; do not use them if your deployment does not yet support them. Read details, error/result semantics, topology, and mapping must be verified against your pinned **Spring Data Couchbase, Java SDK, and Couchbase Server** versions. Technical/editorial Content QA takes place in the testing phase after STEP 4.

> **Key Takeaway:** `getAnyReplica` is an **availability-first read option** that can return either active or a replica; `getAllReplicas` is **best-effort observation**, not consensus or a snapshot. Use them when business rules tolerate stale data, measure stale observations, and implement sound fallbacks. For read-after-write, permissions, pricing, inventory, and CAS updates, use read/mutation paths with the required consistency; **write durability and SQL++ scan consistency do not eliminate the tradeoffs of KV replica reads**.
