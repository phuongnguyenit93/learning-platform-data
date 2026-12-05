# Enabling the Services Required for Key-Value and SQL++

## Lesson Objectives

In **Spring Data Couchbase**, operations such as `findById`, `save`, `CouchbaseTemplate`, repository queries, and `@Query` can take **different execution paths on Couchbase Server**. An application that declares the right Java SDK and connects to the cluster can still fail when querying if the cluster has not enabled the proper services or lacks indexes.

This lesson in the **Environment** chapter shows how to enable, verify, and use the minimum services needed to learn **Key-Value (KV)** and **SQL++**. It supports building a data access layer with document mapping, repositories, and `CouchbaseTemplate`, while laying the groundwork for buckets/scopes/collections, TTL, CAS, transactions, durability, and reactive APIs.

After this lesson, you will be able to:

- Distinguish the roles of the **Data Service**, **Query Service**, and **Index Service**, and know which Spring Data operations need which service.
- Select all three services when creating a single-node cluster on Docker or a learning environment.
- Verify which services are actually running via the Web Console and REST API rather than only checking Docker ports.
- Validate both the **KV by document key** path and the **SQL++ by attribute** path with separate tests.
- Create an index, confirm its `online` state, and use `EXPLAIN` to analyze queries.
- Handle a cluster that is already initialized without Query/Index Services; understand version requirements and rebalancing.
- Recognize errors from networking, RBAC, indexes, quotas, and the Server before altering Spring Boot dependencies.

> **Prerequisites before practicing:** Couchbase Server is installed/running and you have lab cluster admin permissions. Examples use bucket `training`, scope `commerce`, and collection `orders` on a Server supporting scopes/collections (7.0+). When practicing with Docker, use loopback `127.0.0.1`; the examples are not yet configured for production.

## 1. What Roles Do the Three Services Play?

| Service | Name in REST/CLI | Role | Example Operations |
| --- | --- | --- | --- |
| **Data Service** | `kv` | Stores documents and handles key-based access over the Key-Value protocol. | SDK `collection.get("order::1001")`, `upsert`, `replace` with CAS, per-document expiry. |
| **Query Service** | `n1ql` | Receives, parses, plans, and executes **SQL++** statements. | `SELECT` by `status`, `UPDATE` via SQL++, repository derived queries, or `@Query`. |
| **Index Service** | `index` | Builds, maintains, and serves queries over **global secondary indexes (GSI)** and primary indexes. | `CREATE INDEX idx_orders_status ...`, index scan for `WHERE status = "NEW"`. |

Overview of execution paths:

```mermaid
flowchart LR
  APP["Spring Boot Application"]
  SDK["Spring Data Couchbase / Java SDK"]
  DATA["Data Service (kv)"]
  QUERY["Query Service (n1ql)"]
  INDEX["Index Service (index)"]
  BUCKET["Bucket / scope / collection"]
  APP --> SDK
  SDK -->|"get(id), upsert, CAS, TTL"| DATA
  SDK -->|"SQL++ query"| QUERY
  QUERY -->|"index scan"| INDEX
  QUERY -->|"fetch document"| DATA
  DATA --> BUCKET
  INDEX --> BUCKET
```

**KV and SQL++ are not synonymous.** If you already know the document key, `get(id)` can go directly to the Data Service. If you want to find multiple documents by attribute, aggregate, filter, or JOIN using SQL++, the Query Service must execute the statement and typically uses an index. Therefore, a passing KV test **does not prove** that repository queries are ready.

### 1.1. Does Every SQL++ Statement Require an Index?

For this course, enable **Data + Query + Index**, then create appropriate secondary indexes and inspect the execution plan. This creates a stable environment for learning queries and performance optimization.

There is one version-dependent exception: starting with **Couchbase Server 7.6**, SQL++ supports **sequential scans** based on KV range scans for certain queries **without an index**. This feature does not replace index design for large datasets; its scope, performance, and limitations must be checked for your Server version. Do not conclude that the **Index Service is unnecessary** just because a small `SELECT` succeeds without an index. Lessons on index administration, GSI scans, and plan analysis still require the Index Service.

Sources: [Couchbase Query Service](https://docs.couchbase.com/server/current/learn/services-and-indexes/services/query-service.html), [Query Data with SQL++](https://docs.couchbase.com/server/current/n1ql/query.html), [SQL++ Query Concepts](https://docs.couchbase.com/server/current/n1ql/n1ql-intro/queriesandresults.html), and [SDK Query without Index (Server 7.6+)](https://docs.couchbase.com/cxx-sdk/current/concept-docs/querying-your-data.html).

## 2. Deciding Service Configuration for Each Lab

| Requirement | Data | Query | Index | Explanation |
| --- | :---: | :---: | :---: | --- |
| Save and read documents by ID via `CouchbaseRepository` | Yes | Optional | Optional | For pure KV operations such as key-based `findById`/`save`. |
| `CouchbaseTemplate` with ID-based KV operations | Yes | Optional | Optional | Check the **exact template method** being called. |
| Repository `findByStatus("NEW")` | Yes | Yes | **Recommended** | Derived queries use SQL++; indexes provide planned and efficient filtering. |
| `@Query` with `SELECT`/`JOIN`/aggregation | Yes | Yes | **Recommended** | Query Service plans execution; inspect indexes and matching features. |
| `CREATE INDEX`, inspecting GSI, SQL++ optimization lessons | Yes | Yes | Yes | Practical index administration and querying. |
| Document TTL, CAS on replace | Yes | Optional | Optional | These are KV features; not a reason by themselves to enable Query Service. |
| Reactive repository/template | Depends on op | Depends on op | Depends on query | Reactive is a client-side programming model; Server requirements depend on whether the reactive flow executes **KV or SQL++**. |
| Multi-document transactions | Yes | When transaction uses SQL++ | When query needs an index | Also depends on Server/SDK versions, quotas, replicas, durability, permissions, and transaction configuration. |

**"Recommended"** cells reflect the goal of practicing with secondary indexes. They do not state that every Server/version rejects SQL++ without an index.

**Other services not needed for this lesson:** Search (full-text/vector search), Analytics (OLAP), Eventing (functions reacting to document changes), and Backup Service. Do not enable extra services just to test basic KV/SQL++, because each additional service consumes resources and has its own deployment prerequisites.

## 3. Preparing Resources and Network Ports

### 3.1. RAM Quotas for Data, Query, and Index

In Couchbase, Data and Index quotas work differently:

- **Data Service:** uses RAM quota for KV data; the sum of bucket quotas on a node must fit within the Data quota.
- **Index Service:** has its own buffer cache/index quota to build and serve GSI. Requires disk space, CPU, and memory for indexes.
- **Query Service:** does not require a fixed RAM quota like Data/Index. Newer versions may expose `queryMemoryQuota` as a **soft target** for garbage collection; a value of `0` usually means no soft target is set. Do not mistake `0` for the Query Service using no RAM.

Per sizing docs, the **Data Service** has a minimum quota of 256 MB, and the **Index Service using Standard Global Secondary** has a minimum of 256 MB; when initialized via API, the Index default quota may be 512 MB. For example, a small lab can allocate **512 MiB** for Data and **512 MiB** for Index if hardware/UI permit. This is a **learning suggestion**, not a production sizing recommendation.

On Docker Desktop, memory allocated to the **entire Docker VM** must be enough for Couchbase, both quotas, the Query Service, the OS, logs, and helper processes. If the UI rejects a quota, check remaining total resources rather than arbitrarily lowering values below minimum requirements.

Sources: [Couchbase Sizing Guidelines](https://docs.couchbase.com/server/current/install/sizing-general.html), [General Settings](https://docs.couchbase.com/server/current/manage/manage-settings/general-settings.html), and [REST Getting Memory Information](https://docs.couchbase.com/server/current/rest-api/rest-get-memory-information.html).

### 3.2. Ports to Open from the Learning Machine

| TCP Port | Service / Connection Path | Role in Lab |
| --- | --- | --- |
| `8091` | Admin / Web Console, REST, and bootstrap | Required to open the UI and read cluster configuration. |
| `11210` | Unencrypted KV | Required for the Java SDK to talk to Data Service from the host. |
| `8093` | Unencrypted SQL++ Query | Required for SDK/REST queries from the host. |
| `18091`, `11207`, `18093` | Corresponding TLS ports | Used when TLS connections are configured; do not substitute casually with HTTP lab connections. |
| `9100–9105` | Internal node/indexer communication and some admin tools | **No need to publish to host** for single-node Docker SDK KV + SQL++ lessons. |

**Opening a port is not the same as enabling a service.** A Docker `-p 8093:8093` flag can exist even if the Query Service was not selected during setup; actual connections will still fail. Likewise, enabling Query in the UI while blocking port 8093 from the application lets the SDK bootstrap on 8091 while queries still time out.

Source: [Couchbase Server Ports](https://docs.couchbase.com/server/current/install/install-ports.html).

## 4. Enabling Data, Query, and Index When Creating a New Cluster

### 4.1. If Using Local Docker

On a machine with Docker Engine/Desktop, you can create a lab Couchbase container with a **named volume**. If another Couchbase Server is already running on 8091, do not run this command again:

```bash
docker run -d --name couchbase-services-lab -p 127.0.0.1:8091:8091 -p 127.0.0.1:11210:11210 -p 127.0.0.1:8093:8093 -v couchbase-services-data:/opt/couchbase/var couchbase/server:community-8.0.1
```

The `community-8.0.1` image is just an illustrative tag with a fixed version; verify currently supported versions, SDK compatibility, and the actual image before applying. Use `127.0.0.1` to avoid exposing the Web Console outside the local machine. Data stays in `couchbase-services-data` when stopping the container; deleting the volume deletes lab data.

Verify the container is running:

```bash
docker ps --filter name=couchbase-services-lab
docker logs --tail 100 couchbase-services-lab
```

**This only starts the Server process.** You still need to initialize the cluster and select services in the next step.

### 4.2. Selecting the Three Services in the Web Console

1. Open **http://127.0.0.1:8091** (or your lab environment's admin address) and select **Setup New Cluster**.
2. Set a cluster name and a dedicated admin account/password. Never copy passwords into source code or console examples. Only use `Administrator` for provisioning steps.
3. In the service configuration wizard, select **Data**, **Query**, and **Index**. Leave Search/Analytics/Eventing unchecked unless needed.
4. Allocate **Data** and **Index** quotas fitting available RAM; Query can use the default. If the UI prompts for a storage/index storage backend, select an option supported by your current version/edition.
5. Finish the wizard and wait for the services to report healthy. Open **Servers** to view per-node services and cluster status.
6. Create bucket `training`, scope `commerce`, and collection `orders` if they do not exist yet. For a single-node learning setup, the bucket can use **0 replicas**; do not use this configuration to validate high availability/durable writes.

**Important:** after choosing Data/Query/Index on screen, verify the node actually has `kv`, `n1ql`, and `index`, and run the two KV/SQL++ checks in the sections below. UI service labels may vary, while REST/CLI names provide an exact cross-check.

Documentation: [Couchbase Create a Cluster](https://docs.couchbase.com/server/current/manage/manage-nodes/create-cluster.html).

### 4.3. How to Initialize Services via REST When Automating a Lab

If automation sets up a **brand-new uninitialized node**, Couchbase documentation allows calling `POST /node/controller/setupServices` with `kv,n1ql,index`. The example below illustrates **only the service-selection step**:

```bash
curl --fail --show-error \
  -X POST http://127.0.0.1:8091/node/controller/setupServices \
  --data-urlencode 'services=kv,n1ql,index'
```

Full REST provisioning **also requires** configuring quotas (`/pools/default`), storage paths if needed, and setting up the admin account (`/settings/web`); follow the cluster creation documentation for your exact version. **Do not send this POST to an already configured cluster**, nor use it as a way to add services to a production node. If you already completed Setup New Cluster via the UI, skip this REST initialization section completely.

The reason for mentioning the REST endpoint is to understand the exact mapping `kv` = Data, `n1ql` = Query, `index` = Index when reading configurations or writing provisioning scripts later.

## 5. What If the Cluster Is Already Initialized Without Query or Index?

Do not rush to delete the bucket or recreate the cluster. First open **Servers** or read status via REST as shown in Section 6.

### For Couchbase Server 8.0 and Later

Official documentation describes **Modify Services and Rebalance** on existing nodes:

1. Log in as **Full Administrator** and inspect existing nodes and running services.
2. Open **Servers → Modify Services**.
3. Add **Query (`n1ql`)** and/or **Index (`index`)** on the target node. Do not remove Data (`kv`).
4. Check the Index quota if adding it for the first time, along with disk paths and resources.
5. Confirm **Rebalance and Change Services**. Wait for the rebalance to complete, then re-check node services and indexes.

**Version requirement:** adding/removing **non-Data Services on an existing node this way requires Server 8.0+**. Do not assume the same menu/commands apply identically to Server 7.x. For older versions, consult the release-specific guide for changing topology by adding/removing nodes and plan separately; if this is a fresh lab without important data, you can **intentionally** re-initialize after confirming no data needs to be kept.

**Real-world risk:** changing services can trigger a rebalance and impact system load. **Removing the last Index Service instance can lose all associated indexes/metadata**; never practice removing services on a shared cluster. Only add missing services with proper authorization in an approved environment.

Source: [Modify Services and Rebalance](https://docs.couchbase.com/server/current/manage/manage-nodes/modify-services-and-rebalance.html).

### If Using Capella

Capella manages infrastructure and certain services/tiers differently. Check service/deployment settings in the **Capella Console**, tier feature docs, and cluster status. Do not apply self-managed Server admin REST endpoints like `/node/controller/setupServices` or `Modify Services` to Capella if unsupported by the service.

## 6. Verifying Services Are Actually Enabled

### 6.1. Web Console

Open **Servers** and confirm the services appear on the node in a healthy state. For a single-node environment, expect **Data, Query, Index**. Also verify:

- Data/Index quotas do not exceed available capacity, and there are no indexer initialization errors.
- The cluster is not mid-rebalance or mid-upgrade.
- Bucket `training` is ready and `commerce`/`orders` exist.
- The application account has KV and SQL++ permissions matching requirements/edition; verify using the application identity itself during acceptance steps.

### 6.2. Read-Only REST API

On a **self-managed Server** with lab admin address `127.0.0.1:8091`, run:

```bash
# curl prompts for the password because only username is passed.
curl --fail --show-error --user Administrator \
  http://127.0.0.1:8091/pools/default
```

The JSON response contains a `nodes` array with `services` fields on each node. If `jq` is installed, filter concisely:

```bash
curl --fail --silent --show-error --user Administrator \
  http://127.0.0.1:8091/pools/default \
  | jq -r '.nodes[] | [.hostname, .status, (.services | join(","))] | @tsv'
```

**Illustrative example** (not data taken from a real cluster):

```text
cb-lab.local:8091   healthy   kv,n1ql,index
```

If the Node/Service list differs, **do not mark PASS**. `healthy` means the node reports healthy, yet the data-path checks in Section 7 are still required. In a multi-node cluster, list **all nodes**; Data, Query, and Index may be distributed across different nodes via Multi-Dimensional Scaling.

On PowerShell 5.1, use `curl.exe` instead of `curl` to avoid the `Invoke-WebRequest` alias. `jq` is optional; you can inspect JSON in the UI or an API client if not installed. Never put passwords directly in URLs or shell history. If you get 401/403, check cluster read permissions and credentials rather than assuming services are disabled.

Sources: [Getting Information on Nodes](https://docs.couchbase.com/server/current/rest-api/rest-node-get-info.html) and [Getting Memory Information](https://docs.couchbase.com/server/current/rest-api/rest-get-memory-information.html).

### 6.3. Testing the Query Service Port

`8093` is the HTTP/SQL++ query port when TLS is disabled in the lab. Test it independently with a constant-only SQL++ statement requiring no bucket or index:

```bash
curl --fail --show-error --user Administrator \
  --data-urlencode 'statement=SELECT 1 AS service_check' \
  http://127.0.0.1:8093/query/service
```

Expected result includes row `{"service_check":1}` and a successful query status. This proves only that the **Query Service** path works and credentials are valid; it does **not** prove indexes are online or KV is readable.

If only port 8093 fails to connect, check the `n1ql` service, Docker port mapping, firewall, and advertised node addresses. If HTTP 401/403 occurs, check RBAC. If the constant query works while data queries fail, continue to Section 7.

## 7. Two Practical Tests: Key-Based KV and Attribute-Based SQL++

Assume you have already created:

```text
Bucket:     training
Scope:      commerce
Collection: orders
```

With **Enterprise/Capella** supporting fine-grained RBAC, the application may need `Data Reader`/`Data Writer` for KV and `Query Select` for SQL++ on the corresponding collection. **Community Edition** has different role limits; check the roles actually available in your version/edition and use the lab admin account for Query Workbench if needed. Never use `Administrator` as a runtime secret in production applications.

### 7.1. Testing KV via the Couchbase Java SDK

The Java SDK 3.x snippet below is code **placed inside an application that has already initialized `Cluster`**, not a standalone runnable class. Execute it on a test collection; keys are randomly generated to avoid colliding with other data:

```java
var bucket = cluster.bucket("training");
bucket.waitUntilReady(java.time.Duration.ofSeconds(30));
var orders = bucket.scope("commerce").collection("orders");

var key = "service-check::" + java.util.UUID.randomUUID();

orders.insert(
    key,
    com.couchbase.client.java.json.JsonObject.create()
        .put("type", "serviceCheck")
        .put("status", "NEW"),
    com.couchbase.client.java.kv.InsertOptions.insertOptions()
        .expiry(java.time.Duration.ofMinutes(5))
);

try {
    var result = orders.get(key);
    System.out.println("KV PASS: " + result.contentAsObject());
} finally {
    orders.remove(key);
}
```

**Expected outcome:** inserting, reading, and removing the document succeed; if cleanup fails, the 5-minute TTL bounds its lifetime. This test uses the **Data Service**, issues no SQL++ queries, and needs no index for this document. To test CAS and TTL further, inspect CAS values from `get`/`replace` and expiration via the SDK; the Data Service running alone does not guarantee multi-document features.

If your app uses Spring Data, `CrudRepository.findById` is typically KV-oriented; `CouchbaseTemplate` also offers KV APIs, whereas query methods using SQL++ still route through the Query Service. Identify the exact API being called rather than assuming "every repository method uses KV."

### 7.2. Creating an Index and Reading SQL++ in Query Workbench

In **Query Workbench**, using a provisioning account with proper permissions (not a KV-only account):

```sql
-- Create only once in the learning collection.
CREATE INDEX idx_orders_status
ON `training`.`commerce`.`orders`(status);
```

Wait for the index state to become **online**. You can inspect metadata via:

```sql
SELECT name, state, keyspace_id
FROM system:indexes
WHERE name = "idx_orders_status";
```

Note that index names can repeat across different keyspaces; always verify it belongs to `training.commerce.orders`. To test with sample data, insert a sample document:

```sql
UPSERT INTO `training`.`commerce`.`orders` (KEY, VALUE)
VALUES (
  "service-check::sqlpp-1001",
  {"type": "serviceCheck", "status": "NEW", "amount": 120000}
);

EXPLAIN
SELECT META(o).id AS docId, o.status, o.amount
FROM `training`.`commerce`.`orders` AS o
WHERE o.status = "NEW";

SELECT META(o).id AS docId, o.status, o.amount
FROM `training`.`commerce`.`orders` AS o
WHERE o.status = "NEW";
```

**Expected outcome:** `SELECT` returns `service-check::sqlpp-1001`; `EXPLAIN` shows a proper query plan preferring the secondary index. Because `UPSERT` runs **via SQL++** here, it requires corresponding SQL++ mutation permissions; an account with only KV Data Writer does **not automatically** have permission to run SQL++ `UPSERT`. Use the provisioning/admin account in Query Workbench when creating lab fixtures.

After practicing, you can remove **only the sample key**:

```sql
DELETE FROM `training`.`commerce`.`orders`
USE KEYS "service-check::sqlpp-1001";
```

Never run `DROP INDEX` or bulk deletes on a shared cluster just to clean up an exercise.

### 7.3. When Using a Spring Data Repository

A simple Spring Data Couchbase repository:

```java
public interface OrderRepository
        extends org.springframework.data.couchbase.repository.CouchbaseRepository<Order, String> {
    java.util.List<Order> findByStatus(String status);
}
```

Here, the `Order` entity must map to the configured bucket and `commerce.orders` (for example using `@Document`, `@Scope("commerce")`, and `@Collection("orders")` in the corresponding Spring Data version).

- `findById(id)` and `save(order)` use KV-oriented paths and require the Data Service.
- `findByStatus(status)` typically generates SQL++, requiring the Query Service, Query Select permission, and an appropriate index.
- Spring Data may add type discriminator metadata such as `_class`. Documents inserted manually via SQL++ may lack that metadata, so manual queries return rows while derived repository queries return empty. Create a document using the repository itself and inspect the generated query.
- Index updates are asynchronous; a query issued immediately after a KV mutation may not see the data unless an appropriate scan consistency is chosen. Do not blame every empty result on a missing Query Service.

For reactive APIs (`ReactiveCouchbaseRepository` or `ReactiveCouchbaseTemplate`), distinguish KV from SQL++ by operation in the exact same way, while also testing timeouts, cancellation, and realistic load. The reactive library does not turn on services on the Server.

Sources: [Spring Data Couchbase Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html), [Spring Data Couchbase Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html).

## 8. Diagnosing Errors by Layer Instead of Immediately Changing the SDK

| Symptom | What to Check First | How to Verify |
| --- | --- | --- |
| `docker ps` shows container Up, but `127.0.0.1:8093` does not respond | `n1ql` not enabled, Query Service not ready, or port 8093 not published. | Check Web Console/REST `nodes[].services`, logs, Docker port mappings. |
| `get(id)` succeeds, but `findByStatus` times out | Query Service/network/permission/index or Query load; KV path is healthy. | `SELECT 1` on 8093, actual query, and `EXPLAIN`. |
| Query Service works, but `CREATE INDEX` fails | Index Service missing/not ready, invalid quota/index storage, or user lacks index-creation permission. | Check `index` on nodes, quotas, Indexes tab, and RBAC. |
| `SELECT` reports no suitable index | Index not created/not online; predicate mismatch; Server/version may not support indexless scan for this query shape. | Inspect `system:indexes`, `EXPLAIN`, Server version, and SQL++ syntax. |
| `SELECT` runs but returns empty right after KV `upsert` | Index has not caught up with mutation, wrong scope/collection, or different filter. | Verify key via KV, scan consistency, and type metadata. |
| KV throws `CollectionNotFoundException` | Wrong bucket/scope/collection or manifest not synced yet. | Inspect resource tree, Server 7.0+, and permissions. |
| HTTP 401/403, unauthorized | Wrong credentials or user lacks role for the operation type. | Check user, KV vs. SQL++ permissions, edition, and collection scope. |
| `UnsupportedClassVersionError`/`NoSuchMethodError` | Inconsistent JDK/runtime or Spring Data/SDK dependencies. | `java -version` and dependency tree; this is an application-side issue rather than a Server service issue. |
| Index Service fails to start due to low RAM/disk | Insufficient Index quota, Docker VM memory, or disk/index storage path. | General Settings, node logs, Docker resource usage. |
| Errors persist after fixing services | Rebalance incomplete, index not online, or unhealthy node topology. | Servers/rebalance state, `system:indexes`, and smoke tests. |

### Practical Investigation Workflow

1. Identify whether the failing command is **KV, SQL++, or index management**.
2. Inspect services on **every node** and rebalance status; do not check only the container or a single port.
3. Verify bucket, scope, collection, and RBAC using the exact executing account.
4. For SQL++, run `SELECT 1` to isolate Query endpoint connectivity, then inspect `system:indexes`, `EXPLAIN`, and the actual query.
5. With Docker/multi-node clusters, verify network ports, SDK-advertised node addresses, and resources.
6. Only consider upgrading Spring Boot/Spring Data/Couchbase Java SDK when there is concrete version/API compatibility evidence or a specific dependency bug.

## 9. Practice Exercises

### Exercise A — A Cluster with Only the Data Service

An application succeeds on `get("order::1001")` but fails on `findByStatus("NEW")`. What should be checked first?

**Suggested answer:** Check whether the `n1ql` Query Service exists, whether port 8093 is reachable, and whether Query Select permission is granted. To practice attribute queries with GSI, add the Index Service and a suitable index. There is no need to rewrite `findById` as SQL++.

### Exercise B — Query Service Present, No Secondary Index

`SELECT 1 AS service_check` works; querying `WHERE status = "NEW"` on `orders` lacks a good index plan or reports missing index. Can you conclude the Query Service is disabled?

**Suggested answer:** No. The Query endpoint is already working. Check the Index Service, whether a secondary index is created/online, the predicate, and the Server version. Some queries on Server 7.6+ can use sequential scan, though that is not a default performance choice for larger datasets.

### Exercise C — Data + Query + Index Present, Yet SQL++ Fails

An admin opens Query Workbench and runs `SELECT` successfully, while the KV-only `order-app` account hits 403 on the same SQL++. Which service is missing?

**Suggested answer:** There is no evidence of a missing service. Check the **Query Select** role scoped to bucket/scope/collection on a supporting edition. KV Data Reader/Writer permissions do not substitute for SQL++ Query Select.

### Exercise D — Adding the Index Service to a Running Cluster

A Couchbase Server **8.0+** cluster has Data and Query and needs Index added. Should you use `Servers → Modify Services` or delete and recreate the bucket?

**Suggested answer:** You can use **Modify Services and Rebalance** per the 8.0+ docs after checking permissions, quotas, and cluster impact plans. Do not delete the bucket. For 7.x, do not assume the same UI feature; consult that version's topology-change guide.

### Exercise E — Single-Node Environment and Durability Exercises

All three services are running, yet an operation requesting replica-level durability fails. Is this a Query/Index Service bug?

**Suggested answer:** Not necessarily. Data+Query+Index suffice for basic KV/SQL++ exercises, whereas durability/transactions can require matching node counts, replicas, and durability levels. A multi-node test cluster is required when validating real durability and fault tolerance.

## 10. Checklist Before Learning Spring Data Couchbase

- [ ] Cluster is initialized, Server/edition confirmed, and no rebalance/upgrade is in progress.
- [ ] **Data Service (`kv`)** is running on data-holding nodes.
- [ ] **Query Service (`n1ql`)** is running and the query port is reachable if the app uses SQL++.
- [ ] **Index Service (`index`)** is running to create and test GSI for the course exercises.
- [ ] Data/Index RAM quotas fit hardware and buckets; the indexer starts cleanly without errors.
- [ ] Verified `nodes[].services` and node status via Web Console/REST.
- [ ] Bucket/scope/collection names match, and accounts have distinct permissions for KV and SQL++.
- [ ] Secondary index is `online` and `EXPLAIN` uses the expected access path.
- [ ] Both key-based KV smoke test and attribute-based SQL++ test succeed.
- [ ] Distinguished requirements of reactive repositories/queries from pure KV operations.
- [ ] Understood single-node cluster limitations for replicas, durability, transactions, and HA.

### Official Documentation for Reference

1. [Couchbase Server — Services](https://docs.couchbase.com/server/current/learn/services-and-indexes/services/services.html).
2. [Couchbase Server — Query Service](https://docs.couchbase.com/server/current/learn/services-and-indexes/services/query-service.html).
3. [Couchbase Server — Query Data with SQL++](https://docs.couchbase.com/server/current/n1ql/query.html).
4. [Couchbase Server — Create a Cluster](https://docs.couchbase.com/server/current/manage/manage-nodes/create-cluster.html).
5. [Couchbase Server — Modify Services and Rebalance (8.0+)](https://docs.couchbase.com/server/current/manage/manage-nodes/modify-services-and-rebalance.html).
6. [Couchbase Server — Ports](https://docs.couchbase.com/server/current/install/install-ports.html).
7. [Couchbase Server — General Settings and Memory Quotas](https://docs.couchbase.com/server/current/manage/manage-settings/general-settings.html).
8. [Couchbase Server — System Indexes](https://docs.couchbase.com/server/current/n1ql/n1ql-intro/sysinfo.html).
9. [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).
10. [Spring Data Couchbase — Collections](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html).

**Target outcome:** you not only have a running Couchbase container, but have also verified **Data/Query/Index working**, read/written documents via KV, executed indexed SQL++, and clearly understood when a Spring Data repository requires the Query Service. From there, you can move on to designing document mapping, `CouchbaseTemplate`, indexes, TTL/CAS, transactions, and reactive flows with matching infrastructure requirements.
