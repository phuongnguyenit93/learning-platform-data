# Verifying Server Version Requirements for Each Feature Used

## Objectives

In a **Spring Data Couchbase** project, choosing the right Java, Spring Boot, Spring Data, and Couchbase Java SDK versions only addresses the **application side**. On the database side, each feature can also depend on the **Couchbase Server version**, edition, deployed services, bucket configuration, access permissions, and cluster upgrade state. This lesson in the **Environment** chapter guides you through building a per-feature requirements matrix and verifying it with both official documentation and practical tests.

After this lesson, you will be able to:

- Identify Server requirements for document mapping, repositories, `CouchbaseTemplate`, SQL++ queries, buckets/scopes/collections, indexes, TTL, CAS, durability, transactions, and reactive APIs.
- Distinguish between the **first version milestone that introduced a feature** and a **vendor-supported combination**.
- Retrieve per-node version information, detect whether a cluster is undergoing a rolling upgrade, and verify edition/services/permissions.
- Cross-check the Couchbase Java SDK used by Spring Data against the Server–SDK–feature compatibility matrix.
- Produce test evidence before approving a development, staging, or production environment.

> **Scope:** The milestones in this lesson are historical reference points showing when a feature first became available. Do **not** assume that older versions are still maintained, secure, or supported for production. Support tables and guidance on Couchbase's `current` docs pages may be updated after the writing date (November 25, 2026).

## 1. "Server Support" Has at Least Five Conditions

For example, a Spring Data repository might call `findByStatus` and generate a SQL++ query. For it to execute, having that method in the Java library is not enough; the system also needs:

1. **Version:** The Server has the corresponding syntax/protocol/feature.
2. **Compatibility:** The **Couchbase Java SDK** version actually loaded on the classpath is tested or compatible with the Server; Spring Data Couchbase is integrated with that SDK.
3. **Deployment:** The cluster has the required services: **Data** to store documents, **Query** to run SQL++, **Index** to provide index scans; other features may require **Search/Analytics**.
4. **Configuration & permissions:** Bucket, scope, collection, index, replica, TTL, and RBAC match the statements/APIs being used.
5. **Operational state:** The cluster has completed any upgrade, and the feature is not restricted by edition/tier, patch level, lifecycle status, or mixed-version state.

Decision flow:

```mermaid
flowchart TD
    A["List operations the application needs"]
    B["Look up Server milestones and per-feature requirements"]
    C["Inspect entire cluster: version, edition, services"]
    D["Cross-check Java SDK / Spring Data / Server"]
    E["Check bucket, scope, index, permissions, config"]
    F["Test in staging"]
    G{"Meets criteria?"}
    H["Finalize config and record evidence"]
    I["Fix version / infrastructure / config"]
    A --> B --> C --> D --> E --> F --> G
    G -->|Yes| H
    G -->|No| I --> C
```

**Do not infer Server milestones from Java method names.** For example, `ReactiveCouchbaseTemplate` is a client-side API choice and does not require a separate Server version just for being reactive; conversely, running SQL++ by collection name requires a Server that understands the scope/collection model.

## 2. Per-Feature Requirements Matrix

This table focuses on capability groups commonly used in a Spring Data Couchbase data access layer. For long-standing features, the table notes **no separate new milestone within the 6.5–8.x range** instead of guessing an exact debut version.

| Application Feature Needed | Couchbase Server Milestone to Note | Additional Conditions to Verify | Test Evidence |
| --- | --- | --- | --- |
| **KV CRUD / document mapping / ID-based repository / KV `CouchbaseTemplate`** | No separate new version gate in the Server 6.5–8.x range; depends on the SDK–Server matrix and actual API used. | Data Service, accessible bucket, valid key, read/write RBAC. | Read an existing key; in staging, test insert/get/replace/remove. |
| **CAS (optimistic concurrency)** | Long-standing KV mechanism; Server 7.0 is not required merely for CAS. | Send the CAS received from `get`/`MutationResult`; handle conflicts properly. | Two concurrent threads modifying the same document: the operation with the stale CAS must be rejected. |
| **Per-document TTL; bucket default TTL** | Expiration mechanisms existed before Server 7.0; verify semantics for your actual version. | Bucket `maxTTL` configuration and mutation timing. | Write a document with a short TTL in staging and confirm it expires as expected. |
| **Preserve TTL on `replace`/`upsert` (`preserveExpiry`)** | Requires **Server 7.0+** for the Java SDK `preserveExpiry` option. | SDK exposes the corresponding API; option must be passed, otherwise mutations may change expiry. | Set TTL then replace with `preserveExpiry(true)`, verify the expiration time stays unchanged. |
| **Non-default scope/collection; mapping entities to collections** | **Server 7.0+** fully supports scopes/collections. | Scope and collection must exist; permissions at scope/collection level; SDK and Spring Data must support the corresponding APIs. | Access `bucket.scope("commerce").collection("orders")` and read/write a test key. |
| **SQL++ queries on collections; scope-level query context** | **Server 7.0+** for the collection model and three-part qualified names. Bucket-level SQL++ existed earlier. | Query and Index Services, SELECT permissions, suitable index, SDK supports scope-level query APIs. | `EXPLAIN` and execute `SELECT` on `bucket.scope.collection`. |
| **Secondary index / repository derived query / `@Query`** | SQL++ and indexes existed before 7.0; indexes **on specific collections** rely on the Server **7.0+** model. | Query + Index + Data Services; valid and online index; index-creation permissions if self-provisioning. | Run `EXPLAIN` to inspect the plan, benchmark query with realistic data and parameters. |
| **Server-acknowledged Durable Writes** | **Server 6.5+** for synchronous server-side durability levels. | Bucket has appropriate replica count, topology satisfies `MAJORITY`/requested level, SDK supports the option. | Mutation with durability set; verify success and `DurabilityImpossibleException` when configuration is insufficient. |
| **Multi-document ACID transactions via SDK** | **Server 6.6.1+** per Java SDK Transactions requirements; using **SQL++ inside transactions** requires checking corresponding support from **Server 7.0+**. | Spring Data/SDK version has matching transaction APIs; time sync (NTP), replicas, permissions, Query/Index if transactions use SQL++; ATR metadata. | Integration tests for commit, rollback, conflict, and queries inside a transaction. |
| **Collection `maxTTL`** | Depends on scopes/collections from **Server 7.0+**; **7.6+** allows modifying collection `maxTTL` after creation and setting `-1` to opt out of inheriting bucket TTL. | Admin SDK/API supports the corresponding parameter; understand precedence across bucket/collection/document. | Check collection configuration and actual expiry after write/update. |
| **KV Range Scan** *(if used by the app)* | Available from **Server 7.6+**. | Java SDK new enough to expose the API; performance limits and use cases differ from SQL++/indexes. | Run a small range scan in staging, verify endpoints and returned data volume. |
| **Vector Search / vector index** *(if used by the app)* | **Server 7.6+** for Vector Search; Vector Queries via GSI require checking the **8.0** line and separate SDK requirements. | Appropriate services/indexes/config and Java SDK for each search type. | Test the corresponding vector query/index; do not conflate Search with SQL++ vector GSI. |
| **Reactive KV/query/repository** | **No separate Server milestone just for reactive APIs**; follows the milestone of the underlying operation (KV, SQL++, collection, transaction, etc.). | Spring Data Couchbase reactive + SDK/reactive API, corresponding Data/Query/Index services, timeout/backpressure configuration. | Run `Mono`/`Flux` on real workloads, checking both results and load behavior. |

### Sources for the Milestones in the Table

- Scopes/collections fully supported from 7.0: [Couchbase Scopes and Collections](https://docs.couchbase.com/server/current/learn/data/scopes-and-collections.html), [SDK Collections](https://docs.couchbase.com/java-sdk/current/concept-docs/collections.html).
- SQL++ and required services: [Query Data with SQL++](https://docs.couchbase.com/server/current/n1ql/query.html), [Java SDK Query](https://docs.couchbase.com/java-sdk/current/concept-docs/n1ql-query.html).
- Durable Writes from 6.5: [Java SDK — Data, Durability & Transactions](https://docs.couchbase.com/java-sdk/current/concept-docs/data-durability-acid-transactions.html).
- Java SDK transactions require Server 6.6.1+: [Distributed ACID Transactions from the Java SDK](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html). Distinguish query-in-transaction capabilities per the [SDK 3.4 Matrix](https://docs.couchbase.com/java-sdk/3.4/project-docs/compatibility.html) or release notes for your exact SDK version.
- `maxTTL`/`maxExpiry` and changes in Server 7.6: [Couchbase Expiration](https://docs.couchbase.com/server/current/learn/data/expiration.html), [What's New in 7.6](https://docs.couchbase.com/server/7.6/introduction/whats-new.html).
- `preserveExpiry` requires Server 7.0: [Java SDK ReplaceOptions API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/ReplaceOptions.html).
- KV Range Scan and Vector Search: [What's New in 7.6](https://docs.couchbase.com/server/7.6/introduction/whats-new.html), [Java SDK Compatibility & Feature Matrix](https://docs.couchbase.com/java-sdk/current/project-docs/compatibility.html).

### Important Limitations of the Table

**Feature milestone ≠ current support milestone.** For example, a Server 7.0 environment historically introduced scopes/collections, but current compatibility documentation may mark Server 7.0 as **End of Life**. Therefore, you cannot conclude "production-ready" solely from `serverVersion >= 7.0`.

**Feature milestone ≠ all API variants.** SQL++ outside a transaction and SQL++ inside a transaction do not necessarily share the same requirements; setting `maxTTL` on a collection at creation time vs. modifying it afterward also differs. When a requirement says "supports TTL" or "supports transactions," describe the exact behavior rather than using a broad label.

## 3. Verifying the Running Server Version

### 3.1. Collect Information from the Entire Cluster, Not Just One Node

For **self-managed Couchbase Server**, open the Web Console and check each node's version under **Servers/Nodes**, along with the list of services on that node. Record:

- Cluster/environment and connection details; **full Server version** (`major.minor.patch`), Enterprise/Community edition, and per-node versions.
- Present services: `Data`, `Query`, `Index`; plus `Search/Analytics` when used.
- Whether the cluster is currently undergoing **rebalance**, failover, or a **rolling upgrade**.
- Bucket names, scopes/collections needed, replica counts, TTL settings, index types, and application account permissions.

If you have permission to call the **Cluster Management REST API**, you can inspect per-node versions via the read-only endpoint `GET /pools/default`:

```bash
# Set the actual admin hostname. --user has only the username so curl prompts for the password.
# Use a trusted CA certificate; do not add -k to skip TLS in real environments.
curl --fail --silent --show-error \
  --user 'cluster-auditor' \
  'https://cb-admin.example.com:18091/pools/default' \
  | jq -r '.nodes[] | [.hostname, .version] | @tsv'
```

Sample output structure (for illustration only, not output from a real cluster):

```text
cb-node-a.example.com   8.0.1
cb-node-b.example.com   8.0.1
cb-node-c.example.com   8.0.1
```

Prerequisites to run: `curl`, `jq`, DNS/network access to the TLS admin port, and an account with cluster read permissions. Some environments with a private CA require `--cacert /path/to/ca.pem`. If you receive HTTP 401/403, do not assume a version error; check the account and permissions. You can use the Web Console instead of REST. **Never embed passwords in commands or shared logs**.

Official API endpoints and examples: [Couchbase REST — Nodes & Clusters](https://docs.couchbase.com/server/current/rest-api/rest-cluster-intro.html), [General Settings / `GET /pools/default`](https://docs.couchbase.com/server/current/manage/manage-settings/general-settings.html).

**Why check every node?** During a rolling upgrade, a cluster can be in *mixed mode*. Couchbase only supports that state during the upgrade process; new features may remain unavailable until **all nodes** finish upgrading. In particular, **scopes/collections cannot be used in mixed mode when upgrading from pre-7.0 to 7.0+**. Do not mark "PASS" just because one node reports the new version number. See [Upgrade](https://docs.couchbase.com/server/current/install/upgrade.html) and [Feature Availability During Upgrade](https://docs.couchbase.com/server/7.6/install/upgrade-feature-availability.html).

### 3.2. Specifically for Couchbase Capella

Capella is a managed service, so viewing versions and update schedules differs from self-managed Server. In the Capella Console, check the **deployment/tier type, enabled features, and current cluster configuration**. Use [SDK Compatibility with Capella](https://docs.couchbase.com/cloud/reference/sdk-compatibility.html) to verify the application's actual SDK; **do not assume** that because it is Capella, every Server option or experimental feature is enabled.

For Capella, prioritize the service's own compatibility matrix/feature documentation and test in an authorized test environment. The fact that the Java SDK supports a given Couchbase Server version does not automatically prove that the same feature is enabled on that Capella tier.

## 4. Checking the Client Version Paired with the Server

Spring Data Couchbase uses the **Couchbase Java SDK** underneath; Spring Boot applications typically obtain versions via a BOM/starter. Therefore, record the **triplet**:

```text
Spring Data Couchbase = <resolved version>
Couchbase Java SDK    = <resolved version, artifact com.couchbase.client:java-client>
Couchbase Server      = <version of the entire cluster>
```

In a Maven project, inspect the actually resolved dependencies:

```bash
mvn dependency:tree -Dincludes=org.springframework.data:spring-data-couchbase
mvn dependency:tree -Dincludes=com.couchbase.client:java-client
```

Or Gradle:

```bash
./gradlew dependencyInsight --dependency spring-data-couchbase --configuration runtimeClasspath
./gradlew dependencyInsight --dependency java-client --configuration runtimeClasspath
```

**Do not run these commands in an unrelated repo just to complete the lesson; they are instructions for learners to run on their own projects.** On Windows, you can use `gradlew.bat`.

After obtaining the actual numbers:

1. Open [Java SDK Compatibility](https://docs.couchbase.com/java-sdk/current/project-docs/compatibility.html), or the **documentation page for the exact SDK version** if the application is still on an older line.
2. Distinguish between **Supported** (actively tested and supported), **Compatible** (tested previously, but not a currently recommended combination), and **Unsupported**.
3. Read the SDK's **New Feature Availability Matrix** next: wire compatibility does not mean an older SDK exposes APIs for a newer Server feature.
4. Cross-check your Spring Data Couchbase and Spring Boot versions against those products' own matrices; avoid upgrading the SDK alone without verifying integration.
5. Check EOL, patch versions, release notes, and edition/tier limits before signing off for production.

**Example distinction:** Server 7.6 and SDK 3.8 may be a compatible/supported combination in the matrix, yet if you need functionality introduced in a later SDK, you still must check the **feature availability** column. Conversely, Server 7.0 has had scopes/collections since release, but its EOL status determines whether it is still suitable for a new deployment.

## 5. From Business Requirements to Concrete Checks

Suppose an order management service uses:

- Bucket `shop`, scope `commerce`, collection `orders`;
- A Spring Data Repository querying orders by `status` via SQL++;
- A 30-minute TTL on a temporary document type; CAS to prevent concurrent overwrite;
- `MAJORITY` Durable Writes for critical operations;
- Transactions updating multiple documents (`order` + `inventory`);
- Some endpoints using reactive repositories/templates.

For this feature set, the **historical feature floor** is governed by scopes/collections **7.0+**, Durable Writes **6.5+**, SDK transactions **6.6.1+**, plus verifying query-in-transaction support. However, the **environment decision** must choose a Server release that is still supported with the chosen SDK/Spring Data, along with the right edition/tier, services, and operational setup; do not deploy production on Server 7.0 just because it meets the feature milestone.

### 5.1. Checking Scope/Collection and Query Capability (Without Writing Data)

First verify the bucket/scope/collection and read permissions in the console. Then run in the **Query Workbench of a test environment**:

```sql
-- Query a fully 3-part qualified collection.
SELECT META(o).id AS documentId, o.status
FROM `shop`.`commerce`.`orders` AS o
WHERE o.status = "NEW"
LIMIT 5;

-- Check whether the query uses the expected index.
EXPLAIN
SELECT META(o).id AS documentId, o.status
FROM `shop`.`commerce`.`orders` AS o
WHERE o.status = "NEW"
LIMIT 5;
```

Bucket, scope, and collection names in SQL++ are wrapped in backticks to avoid collisions with keywords or special characters. If the query fails, check in order:

1. Does the Server support scopes/collections? Has the cluster exited mixed mode?
2. Does the collection exist at exactly `shop.commerce.orders`?
3. Are the Query and Index Services running? Does the user have `Query Select` permission on the keyspace?
4. Is there an index matching the query predicate, and is its status **online**?
5. Are the SQL++ syntax and Query Context correct?

**Do not create a primary index across all data in production** just to make queries pass a missing-index error. Design secondary indexes matching your filters, check `EXPLAIN`, and provision them through your operational process.

### 5.2. Write Tests with TTL, CAS, and Durability in Staging

The Java SDK 3.x snippet below illustrates the kinds of operations to test; assume `cluster` has already been created with valid connection details. Use a **test collection**, restricted permissions, dedicated keys, and a bucket with enough replicas to satisfy durability. This example is not a standalone Java class:

```java
var orders = cluster.bucket("shop")
        .scope("commerce")
        .collection("orders");

var id = "preflight::" + java.util.UUID.randomUUID();

// SDK 3.x; use the static factory methods on the Options classes.
var inserted = orders.upsert(
        id,
        com.couchbase.client.java.json.JsonObject.create()
                .put("status", "NEW"),
        com.couchbase.client.java.kv.UpsertOptions.upsertOptions()
                .expiry(java.time.Duration.ofMinutes(5))
                .durability(
                    com.couchbase.client.core.msg.kv.DurabilityLevel.MAJORITY
                )
);

var current = orders.get(id);
var updated = orders.replace(
        id,
        com.couchbase.client.java.json.JsonObject.create()
                .put("status", "PAID"),
        com.couchbase.client.java.kv.ReplaceOptions.replaceOptions()
                .cas(current.cas())
                .preserveExpiry(true)
);

// Clean up the test key after reading/verifying the result.
orders.remove(id);
```

**What to measure and record:** whether the write succeeds or returns a durability error; whether a stale CAS is rejected in a two-thread test; whether `preserveExpiry(true)` preserves the configured TTL; and whether operations against the new collection work. For TTL testing, create another key with a very short TTL and verify expiration separately; **you cannot prove TTL by writing a key and deleting it immediately**.

**Topology note:** a single-node environment with a bucket configured for one replica that does not physically exist can throw `DurabilityImpossibleException`; this is a topology/configuration issue, not proof that the Server lacks the Durable Writes feature. For transactions, the SDK uses durable writes and can fail for the same reason.

### 5.3. Transactions and Reactive Require Separate Tests

**Transactions:** create a KV-only integration test updating two documents in one transaction; test both commit and rollback paths. If the system uses SQL++ inside transactions, add query cases with the Index/Query Services, verify permissions and ATR state, and then trigger update conflicts to verify the retry strategy. Per [Java SDK Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html), the cluster requires NTP time synchronization and a qualifying Server version. Only enable multi-document transactions when business logic truly requires atomicity beyond a single document.

**Reactive:** use `ReactiveCouchbaseRepository` or `ReactiveCouchbaseTemplate` to test the KV/query operations the system will use; the Server needs to support the corresponding **operation**, while reactive vs. synchronous is an API-layer choice. Check timeouts, cancellation, concurrency levels, permissions, and Query/Index Services if SQL++ is involved. Do not create an unfounded Server upgrade requirement merely to adopt `Mono`/`Flux`.

## 6. Compatibility Sign-Off Template to Keep with the Project

Record one sign-off sheet per **environment**; the data below is a **mock example** and does not reflect a real cluster:

| Item | Sample Value | Verification Result |
| --- | --- | --- |
| Environment | Staging, self-managed | Specific cluster identified |
| Server | 3 nodes all on 8.0.x, no mixed mode | Needs patch and current lifecycle cross-check |
| Edition/services | Enterprise; Data, Query, Index | Verify expected services running and permissions |
| Client | Spring Data + Java SDK 3.x (from dependency tree) | Not PASS until full version numbers are recorded |
| Collection | `shop.commerce.orders` | Ran KV read and three-part SQL++ |
| Query/index | Query + Index + index on `status` | Checked `EXPLAIN` and results |
| TTL/CAS | 5 minutes, optimistic locking | Tested expiry and CAS conflict |
| Durability | `MAJORITY` | Tested mutation on production-like topology |
| Transactions | KV commit/rollback; SQL++ if app uses it | Verified success, rollback, conflict, time sync |
| Reactive | Reactive repository query | Checked stream behavior and timeouts |

An incomplete sheet **must not be marked PASS**. Statuses should be `PASS`, `FAIL`, or `NOT_TESTED`, accompanied by links to logs/tests, check timestamp, patch versions, owner, and tracking issues if fixes are needed. Do not write only "Server 8," because a specific patch may contain behavioral changes or fixes added in a subsequent patch.

### Rule for Choosing a Target When a Server Upgrade Is Required

Compute the **feature-based floor** from the highest requirement the application actually uses, then select a **currently supported version** compatible with the resolved SDK:

```text
Business example: scope/collection + durable writes + KV transaction

Feature floors:
  scope/collection   >= 7.0
  durable writes     >= 6.5
  KV transaction     >= 6.6.1

Combined capability floor: >= 7.0

To finalize the environment:
  + check SDK/Server matrix
  + check Server patch, edition, EOL
  + check services, RBAC, topology, mixed mode
  + run integration tests in staging
```

If business needs add features only available from 7.6 (for example, KV Range Scan or changing collection `maxTTL` after creation), **the floor shifts**. When upgrading across multiple major/minor versions, read [Couchbase Upgrade Paths](https://docs.couchbase.com/server/current/install/upgrade.html) rather than assuming you can jump directly from any old version to the target version.

## 7. Diagnosing Failed Checks

| Symptom | What to Verify First | Cause Category |
| --- | --- | --- |
| Scope/collection not found | Server below 7.0? Cluster in mixed mode? Do scope/collection actually exist with exact names? | Feature gate, upgrade topology, or uncreated resource |
| SQL++ returns keyspace/index error | Correct three-part name? Are Query + Index Services present, SELECT permission granted, and index online? | Services, RBAC, index; not necessarily version |
| Query on collection works, but query inside transaction fails | Do Server/SDK support combining SQL++ + transactions? Are permissions and indexes sufficient? | Feature variant and configuration |
| `DurabilityImpossibleException` | Available replica count, bucket settings, healthy nodes, and requested durability level | Topology/quorum |
| Document expires too early or never expires | Bucket/collection `maxTTL`, per-document expiry, `preserveExpiry`; availability of `-1` from 7.6 | Layered/versioned TTL semantics |
| `CasMismatchException` or equivalent conflict error | Did another thread modify the document since reading CAS? | Concurrency control (often expected behavior) |
| Reactive request times out while single synchronous call succeeds | Query/index, system load, timeouts, backpressure, connections, Schedulers, and resource limits | Operations/performance, do not assume version |
| SDK lacks method for a new feature | Actual `java-client` version and API/feature matrix; does Spring Data expose it? | SDK/API, not necessarily Server |
| One node upgraded to new version but feature remains locked | Remaining nodes, rolling upgrade/finalize status | Mixed mode |

**Recommended investigation order:** read the root error message → confirm the environment and actual versions → check the feature matrix → check services/permissions/config → run a minimal reproduction → decide whether to upgrade or fix config. Avoid blaming every timeout, query, or transaction failure on an insufficient Server version.

## 8. Practice Exercises

**Exercise 1.** A Server 6.6.1 cluster stores data at the bucket level. A new Spring Data application wants to map `Order` to scope `commerce`, collection `orders` and run three-part SQL++ queries. Can we conclude it meets requirements because the Server already supports transactions?

**Suggested answer:** No. The core requirement for full scopes/collections is Server 7.0+. Transaction availability does not imply collection availability. Move to a currently supported version, cross-check the SDK, complete the cluster-wide upgrade, create the scope/collection/indexes, and then test.

**Exercise 2.** A Server 7.2 cluster has a bucket with `maxTTL` = 3,600 seconds. The team wants to alter the existing `orders` collection to set `maxTTL = -1` so orders do not inherit the bucket TTL. What needs to be checked?

**Suggested answer:** Modifying a collection's `maxTTL` after creation and using `-1` were introduced in Server 7.6; Server 7.2 does not support this specific variant. Check a Server 7.6+ patch, admin SDK/APIs, current support status, and test expiration behavior.

**Exercise 3.** All nodes run Server 8.0.x, yet a two-document transaction throws `DurabilityImpossibleException` in a single-node development environment. Should the team upgrade the Java SDK first?

**Suggested answer:** Check the bucket replica count and actual node count first. If a replica is required but does not exist, durable writes/transactions cannot achieve the requested safety level; upgrading the SDK will not fix missing replicas. Use a staging topology representative of production for testing.

**Exercise 4.** A team uses synchronous KV repositories and plans to migrate to reactive repositories without changing data operations or queries. Do they need a separate Server version bump just for reactive?

**Suggested answer:** There is no independent Server minimum for reactive. Verify the Spring Data Couchbase and Java SDK versions, reactive API support, the features actually used by the commands, and system load/timeout settings.

## 9. Checklist Before Approving an Environment

- [ ] Listed **specific operations**, not just broad technology labels: collection queries, Durable Writes, updating collection `maxTTL`, KV/SQL++ transactions, etc.
- [ ] Identified **version + patch + edition** for **all nodes**; cluster is not in an unsupported mixed mode for the desired features.
- [ ] Checked **EOL**, release notes, upgrade paths, and support status for **Server–Java SDK–Spring Data**.
- [ ] Verified the actual SDK via the dependency tree and cross-checked the corresponding feature/API matrix.
- [ ] Verified Data/Query/Index and any other services required by the application.
- [ ] Verified bucket/scope/collection, RBAC, indexes, replicas, TTL, and time sync when using transactions.
- [ ] Executed smoke/integration tests in staging with appropriate data and topology.
- [ ] Saved the sign-off sheet, test results, discrepancies, and remediation plan.

### Official Documentation References to Keep in the Sign-Off Sheet

1. [Java SDK — Compatibility & Feature Availability](https://docs.couchbase.com/java-sdk/current/project-docs/compatibility.html).
2. [Couchbase Server — Release Notes/Upgrade](https://docs.couchbase.com/server/current/install/upgrade.html).
3. [Couchbase Server — Scopes and Collections](https://docs.couchbase.com/server/current/learn/data/scopes-and-collections.html).
4. [Couchbase Server — SQL++ Query](https://docs.couchbase.com/server/current/n1ql/query.html).
5. [Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html).
6. [Couchbase Server — Expiration](https://docs.couchbase.com/server/current/learn/data/expiration.html).
7. [Capella — SDK Compatibility](https://docs.couchbase.com/cloud/reference/sdk-compatibility.html).
8. [Server Upgrade — Feature Availability During Mixed Mode](https://docs.couchbase.com/server/7.6/install/upgrade-feature-availability.html).

**Practical takeaway:** A Server version is only approved when **the feature matches, the API variant matches, the SDK/Spring Data set aligns, services/permissions/topology are sufficient, and the release is operationally viable**. Cross-check all five groups before implementing document mapping, repositories, `CouchbaseTemplate`, SQL++, TTL/CAS, transactions, or reactive flows in a real application.
