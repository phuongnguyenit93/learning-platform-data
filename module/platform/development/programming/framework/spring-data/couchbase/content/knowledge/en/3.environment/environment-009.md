# Checking Readiness Before Running Applications and Tests

## Lesson Objectives

A **SPRING_DATA_COUCHBASE** project can compile successfully and connect to Couchbase Server, yet still fail when using **document mapping**, **CouchbaseRepository**, **CouchbaseTemplate**, or **SQL++** queries. The cause may lie in networking, certificates, account permissions, buckets/scopes/collections, an index that is not yet online, unseeded data, or a feature unsupported by the Server version. Therefore, **readiness** (being fit to serve requests) must be verified **before launching the application and integration tests**, rather than merely looking at container status.

This lesson in the **Environment** chapter establishes a verification workflow with clear **PASS/FAIL** criteria for two common environment types: **Couchbase Server in Docker/self-managed** and **Couchbase Capella**. The workflow also outlines extended checks when exercises involve TTL, CAS, durable writes, transactions, or reactive APIs.

After this lesson, you will know how to:

- Distinguish between **container Up**, **node healthy**, **SDK bootstrapped**, **KV ready**, **SQL++ ready**, and **app authorized**.
- Identify mandatory criteria by exercise type: KV-only, repository queries, transactions, or reactive.
- Check Docker/Capella, DNS, TCP ports, TLS, RBAC, versions, and cluster resources.
- Verify `training.commerce.orders`, sample data, and index `idx_orders_status` accurately.
- Combine `waitUntilReady`, `ping`, and `diagnostics` with **KV and SQL++** checks to gather reliable evidence.
- Write a **read-only JUnit integration test** configured from the environment that fails cleanly when prerequisites are missing.
- Distinguish prerequisites for **running the application** from prerequisites for **running tests**, minimizing checks that mutate data.

> **Principle:** No single `ping` proves that every Spring Data Couchbase operation will succeed. Readiness is a **capability-specific property**; a KV-only app has different requirements from an app running SQL++ or transactions. Examples use Couchbase Java SDK 3.x via the Spring Boot starter; syntax and behavior must be cross-checked against your actual Boot/SDK/Server version set.

## 1. Designing Readiness Verification Gates

Instead of concluding "the database is up," step through **gates**:

```mermaid
flowchart TD
    START["Start preflight"]
    A["G0: Right environment, versions, config & secrets"]
    B["G1: Network / TLS / DNS / RBAC bootstrap"]
    C["G2: Cluster and required services ready"]
    D["G3: Bucket / scope / collection exist"]
    E["G4: KV read works with app user"]
    Q{"Does app use SQL++?"}
    F["G5: Query Service + Query Select"]
    G["G6: Index online + attribute query"]
    H["G7: Sample data & mapping consistent"]
    I{"Need TTL/CAS/transactions/HA?"}
    J["G8: Feature-specific gate"]
    READY["READY for checked scope"]
    START --> A --> B --> C --> D --> E --> Q
    Q -->|Yes| F --> G --> H --> I
    Q -->|No| H
    I -->|Yes| J --> READY
    I -->|No| READY
```

| Gate | What to Verify | Example PASS Evidence |
| --- | --- | --- |
| **G0 — Configuration** | Endpoint and edition/Server version, JDK/Gradle/Spring Boot/SDK compatibility, config has no hardcoded secrets. | Environment manifest, recorded versions, active profile verified. |
| **G1 — Connectivity** | From the **exact place the app runs**, DNS and TCP succeed; TLS/CA valid; credentials authenticate. | SDK bootstraps; no authentication/TLS/network errors. |
| **G2 — Cluster** | Nodes/services healthy; Data Service present; Query/Index enabled when needed; no active rebalance/upgrade. | Web Console/REST shows `kv`, `n1ql`, `index` as required. |
| **G3 — Resources** | Bucket `training`, scope `commerce`, collection `orders` exist and are accessible. | REST manifest or SDK collection lookup throws no error. |
| **G4 — KV** | App user can actually read a sample key in the target collection. | SDK `exists`/`get` succeeds with expected sample data. |
| **G5 — Query** | Query Service reachable and user has matching SQL++ permissions. | `SELECT ... USE KEYS` via SDK returns the known row. |
| **G6 — Index** | Secondary index needed for derived repository queries is online with an appropriate plan. | `system:indexes` and `EXPLAIN` verified with an authorized user. |
| **G7 — Data** | Seed has matching ID, fields/types, repository mapping, and query consistency. | Test confirms `order::demo-1001` and status `NEW` in the sample set. |
| **G8 — Advanced** | TTL, CAS, durability, transaction metadata, replicas/topology, or reactive/backpressure, **only when used**. | Dedicated integration tests executed on a qualifying cluster. |

**Order matters:** if G1 fails with TLS errors, do not hunt for index bugs yet. If G4 passes while G6 fails, KV SDK is fine; continue investigating Query/Index. Any gate not executed must be recorded as **NOT RUN**, never assumed PASS.

### 1.1. Defining READY by Exercise Goal

| Exercise Type | Mandatory Gates | Gates Not Yet Mandatory |
| --- | --- | --- |
| Key-based read/write, TTL, CAS on a single document | G0–G4; specific feature test when using TTL/CAS | G5–G6 if SQL++ is not used at all. |
| `CouchbaseRepository.findById` / `save` | G0–G4 and accurate entity/collection mapping | Query/Index not strictly required for KV-only operations. |
| Derived queries like `findByStatus`, `@Query` | G0–G7 | Transaction/replica tests if not used yet. |
| Multi-document KV/SQL++ transactions | G0–G4, G8; add G5–G7 if using SQL++ | KV-only results cannot serve as transaction proof. |
| Reactive APIs `Mono`/`Flux` | Gates matching actual KV/SQL++ operations; test reactive flow separately | Reactive is **not** a separate Server Service. |
| Failover, durable writes, HA | G8 topology/replica/durability gates | Do not mark passing from a single-node Docker lab with replica = 0. |

## 2. Configuration Preflight: Which Environment Are You Testing?

A readiness report should capture:

| Property | Lab Example | Why Needed |
| --- | --- | --- |
| Environment | `local-docker` or `capella-staging` | Prevents running tests against production. |
| Connection string | `couchbase://127.0.0.1` (lab) | Initial seed; contains no passwords. |
| Security mode | No TLS on Docker loopback; TLS for Capella | Wrong scheme causes handshake or connection errors. |
| Server version/edition | Value read from Dashboard/REST | Scopes/collections and feature gating depend on Server/edition. |
| Java/Gradle/Boot/SDK | Versions from wrapper and dependency graph | Catches mismatched stacks before debugging data. |
| Bucket/scope/collection | `training / commerce / orders` | Avoids accidentally querying `_default._default`. |
| Runtime account | `training-app` or Capella cluster access credential | Evaluates the **application's own** permissions, not admin rights. |
| Test type | KV-only, query, transaction, reactive | Determines which gates must FAIL when unready. |
| Seed document | `order::demo-1001` | Enables deterministic read checks. |

### 2.1. Verifying the Dependency Set Without Guessing Versions

In a Gradle project with a wrapper, learners run **on their own development/CI machine**:

```bash
./gradlew --version
./gradlew dependencyInsight --dependency spring-data-couchbase --configuration runtimeClasspath
./gradlew dependencyInsight --dependency java-client --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-data-commons --configuration runtimeClasspath
```

On Windows, use `gradlew.bat`. In multi-module builds, replace `./gradlew` with the module-scoped task, e.g., `./gradlew :order-service:dependencyInsight --dependency java-client --configuration runtimeClasspath`.

Record the actual **selected version**; do not inspect only declarations in `build.gradle`. The Spring Boot BOM keeps Spring Data/Java SDK aligned by default, yet dependency overrides, version catalogs, constraints, or locking can alter resolution. Cross-check Spring Boot system requirements, Java SDK compatibility, and Server feature support before running TTL/CAS/transaction exercises.

**Running `classes` only proves compilation under current settings**, not Couchbase connectivity. These are separate gates.

## 3. Checking a Self-Managed Docker Environment

If Couchbase is already running in Docker from a previous lab, **reuse the existing container** rather than starting another container on conflicting ports. The commands below illustrate inspecting a container named `couchbase-lab`; substitute your container name if different:

```bash
docker ps --filter name=couchbase-lab
docker logs --tail 100 couchbase-lab
docker port couchbase-lab
docker inspect --format '{{.State.Status}}' couchbase-lab
```

**Expected:** container is `running`, not crashing/restarting continuously, and required ports from the **application host** are published or connected via a Docker network. For a lab where Spring Boot runs directly on the host:

| Port | Purpose | Expected |
| --- | --- | --- |
| `127.0.0.1:8091` | Web Console/REST/SDK bootstrap | Reachable, cluster initialized. |
| `127.0.0.1:11210` | Non-TLS Key-Value Data Service | SDK executes KV successfully. |
| `127.0.0.1:8093` | Non-TLS Query Service | SQL++ works via SDK/REST when needed. |

**Container Up is not enough:** the Web Console might still show the **Setup New Cluster** wizard, buckets may be missing, or the Query Service may not be ready. Never mark G2 solely from `docker ps`.

### 3.1. Distinguishing Host, Container, and Remote Networks

| Where Spring Boot Runs | Typical Seed | What to Check |
| --- | --- | --- |
| On Docker host | `couchbase://127.0.0.1` | Ports published to loopback and node addresses discovered by the SDK. |
| Another container on same Compose network | `couchbase://couchbase` | Service name in Docker DNS, internal network, and hostname advertised by Server. |
| Another VM | Internal DNS/IP of Couchbase Server | Ports/routing/firewalls, TLS, and **alternate addresses** when crossing NAT. |

Inside an app container, `localhost` is **the app container itself**; update the connection string for the right network. If bootstrapping via 8091 works while KV still times out, check the node IP/port advertised by Couchbase in the topology rather than merely raising timeouts.

### 3.2. Checking Resources, Quotas, and Node Status

Log into the Web Console at `http://127.0.0.1:8091` using the **lab** admin account:

1. **Servers:** node is healthy; Data Service is active, Query/Index are present if using SQL++; cluster is not mid-rebalance or mid-upgrade.
2. **Buckets:** `training` is ready, quota fits Docker RAM; no critical low-RAM/disk warnings.
3. **Scopes & Collections:** `commerce.orders` exists inside the bucket.
4. **Indexes:** `idx_orders_status` is online if `findByStatus` exercises query by `status`.
5. **Security → Users:** the application user has matching permissions. Community Edition may not support collection-level Query Select roles like Enterprise/Capella; verify edition capabilities rather than making admin the runtime account.

On a self-managed Server, an admin can **read** node info via REST:

```bash
# curl prompts for the password when only username is passed.
curl --fail --show-error --user Administrator \
  http://127.0.0.1:8091/pools/default
```

The response contains cluster and per-node metadata; inspect `nodes[].status` and `nodes[].services`. If `jq` is installed, print only the needed fields:

```bash
curl --fail --silent --show-error --user Administrator \
  http://127.0.0.1:8091/pools/default \
  | jq -r '.nodes[] | [.hostname, .status, (.services | join(","))] | @tsv'
```

**Illustrative sample output**, not logs from a live running cluster:

```text
cb-lab.internal:8091    healthy    kv,n1ql,index
```

If the app only needs KV, `kv` is the minimum. If using indexed SQL++, `n1ql` and `index` plus sufficient resources are required. In multi-node clusters, services may be spread across nodes; **inspect every node**, not only the bootstrap node.

### 3.3. Checking the Bucket/Scope/Collection Manifest

With the read-only REST API:

```bash
curl --fail --show-error --user Administrator \
  http://127.0.0.1:8091/pools/default/buckets/training/scopes
```

**Expected:** JSON includes `scopes` containing `commerce`, and within that scope's `collections` array appears `orders`. If just created and not visible yet, wait for the cluster manifest to sync and perform bounded retries; do not repeatedly spam Create Collection.

Documentation: [Couchbase Server — Manage Scopes and Collections](https://docs.couchbase.com/server/current/manage/manage-scopes-and-collections/manage-scopes-and-collections.html).

## 4. Checking Couchbase Capella Before Running the App

Capella does not give you the same infrastructure administration model as self-managed Docker. Key readiness factors are the **service-provided connection endpoint**, network egress, TLS, credentials, and buckets/collections/indexes.

1. **Operational Cluster:** confirm the cluster is active and not being created, upgraded, or paused in a way that blocks access.
2. Open **Connect → SDK** and copy the **exact connection string** for public or private connectivity; never fabricate DNS names from another cluster.
3. Select or create dedicated **Cluster Access Credentials** for the application. This is a data-access user, **distinct** from your Capella Console login account. Grant permissions scoped to the exact bucket/scope/collection.
4. For public connectivity, under **Allowed IP Addresses**, add the **public egress/NAT IPv4** of the **application host** (not just the administrator's laptop IP). Wait for the rule status to become **Active**, and avoid leaving `0.0.0.0/0` long-term.
5. Use `couchbases://` and TLS. Modern Java SDKs trust Capella's standard CAs; if certificate/trust store errors occur, inspect the certificate chain and DNS hostname, and **never disable TLS validation**.
6. Verify that the application host's resolver returns DNS SRV and IPv4 records for the endpoint; if the network is IPv6-only or blocks DNS SRV, connections may fail.
7. Verify buckets/scopes/collections and indexes via Capella's UI/services; do not send self-managed Server admin REST calls to Capella if unsupported.

**From the app host**, you can test DNS SRV:

```bash
# Replace host with the actual hostname from Capella Connect, without the scheme.
dig SRV _couchbases._tcp.<capella-hostname>
```

On Windows PowerShell:

```powershell
Resolve-DnsName -Type SRV "_couchbases._tcp.<capella-hostname>"
```

**Do not conclude FAIL from an ICMP ping** to Capella: cloud infrastructure often blocks ICMP even when SDK TLS works fine. Final decisions must rely on DNS/TLS/SDK operations against the actual service.

Sources: [Capella — Connect To Your Cluster](https://docs.couchbase.com/cloud/get-started/connect.html), [Capella — Allowed IP Addresses](https://docs.couchbase.com/cloud/clusters/allow-ip-address.html), [Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html).

## 5. Spring Boot Configuration Reusable Across Docker and Capella

### 5.1. Starter and Configuration

In a **Spring Boot** project with compatible BOM/dependency management, for synchronous access with `CouchbaseRepository` or `CouchbaseTemplate`:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

If the lesson uses reactive repositories/templates, pick the reactive starter matching your Spring Boot version and test with `Mono`/`Flux` APIs. This **does not change** cluster DNS/TLS/RBAC requirements.

In `src/main/resources/application.yml`:

```yaml
spring:
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
    username: ${CB_USERNAME}
    password: ${CB_PASSWORD}
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME:training}
```

**Never commit passwords** to source control or expose them in URLs, logs, or screenshots. Provide `CB_CONNECTION_STRING`, `CB_USERNAME`, `CB_PASSWORD`, and `CB_BUCKET_NAME` via IDE/CI environment variables or a secret manager. Examples:

| Environment | `CB_CONNECTION_STRING` | Notes |
| --- | --- | --- |
| Docker on host | `couchbase://127.0.0.1` | Non-TLS loopback lab only. |
| Docker Compose same network | `couchbase://couchbase` | Requires matching service DNS and node addresses. |
| Capella public | **`couchbases://...` string from Connect → SDK** | Requires IP allowlist, DNS SRV, TLS, and cluster access user. |
| Capella private | **Private** connection string from Capella config | Private DNS, VPC/routes, and security rules must match. |

**Avoid calling `Cluster.connect(...)` on every request.** Spring Boot manages the `Cluster` lifecycle for the application; opening a new client per operation wastes connection pools and easily causes timeouts.

### 5.2. Do Not Confuse Compilation, Context Load, and Readiness

| Check | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| `./gradlew classes` | Application code compiles. | Couchbase Server is reachable. |
| `./gradlew test` with mocked repository unit tests | Unit logic runs. | Live cluster, RBAC, indexes, and SQL++ work. |
| `@SpringBootTest` context startup | Auto-configuration/bean wiring is valid at startup. | Every KV/SQL++ operation will succeed. |
| SDK `cluster.waitUntilReady(...)` | SDK finished bootstrapping/client-level readiness within timeout. | Collection access permissions, sample data, or online indexes. |
| `bucket.ping()` / `cluster.ping()` | Actively probes selected endpoints/services. | Document contents, RBAC on all collections, or transactions. |
| `cluster.diagnostics()` | Connection state **currently known to the SDK**. | A fresh network probe; state may be stale. |
| `exists/get` and `SELECT` as **app user** | Actual operations succeed on their respective paths. | Other use cases requiring different roles/indexes. |

## 6. Checking SDK Bootstrap, Ping, and Diagnostics

### 6.1. `waitUntilReady`: Use at the Right Level

Couchbase Java SDK 3.x supports waiting for a cluster/bucket to become ready within a timeout:

```java
// cluster is managed by Spring Boot; do not recreate on every call.
cluster.waitUntilReady(java.time.Duration.ofSeconds(30));
var bucket = cluster.bucket("training");
bucket.waitUntilReady(java.time.Duration.ofSeconds(30));
```

**Passing here is not enough for repository queries.** You still must verify the exact collection, permissions, and Query/Index Services. Choose timeouts based on network latency and environment policy rather than assuming 30 seconds is a universal production standard.

### 6.2. `ping()`: Active Probe That Does Not Replace Data Tests

```java
var ping = bucket.ping();
System.out.println(ping.exportToJson());
```

Ping actively probes relevant service endpoints and reports endpoint states and latencies. **In some Server versions, `cluster.ping()` may exclude KV**, so `bucket.ping()` is a good choice for checking the Data Service. Inspect the report contents and specific services; **do not** just grep for `OK` and declare the whole cluster ready.

### 6.3. `diagnostics()`: Passive Observational Info

```java
var diagnostics = cluster.diagnostics();
System.out.println(diagnostics.exportToJson());
```

`diagnostics` performs no extra I/O to probe directly and reflects endpoint states already known to the SDK. Statuses can be `ONLINE`, `DEGRADED`, or `OFFLINE` from the client's perspective, **not a guarantee that every API or node is healthy**.

Use ping/diagnostics to **pinpoint trouble spots**, not as the sole assertion in integration tests. `ping` is also not completely free: it performs active network exchanges and can reopen connections. Do not call ping at high frequency on every HTTP request.

Sources: [Couchbase Java SDK — Health Check](https://docs.couchbase.com/java-sdk/current/howtos/health-check.html) and [Managing Connections — Waiting for Bootstrap](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html).

## 7. Business-Level Readiness: KV, SQL++, and Sample Data

### 7.1. G4 — Checking KV Using the Application User Itself

The example here assumes `order::demo-1001` is loaded into `training.commerce.orders`. `exists` is a metadata read that does not modify data:

```java
var orders = bucket.scope("commerce").collection("orders");
var result = orders.exists("order::demo-1001");

if (!result.exists()) {
    throw new IllegalStateException(
        "Missing seed document: order::demo-1001 in training.commerce.orders"
    );
}

System.out.println("KV seed check PASS");
```

**Classifying outcomes:**

- `exists = true`: the SDK found the key in the right collection and can use KV with the active account.
- `exists = false`: connectivity may be fine, yet the **seed data is missing**, the bucket/scope/collection is wrong, or the key expired/was deleted. For tests requiring seed data, this is a **G7 FAIL**, not evidence that the Data Service is down.
- `AuthenticationFailureException`: check credentials/user.
- `CollectionNotFoundException`: check scope/collection and manifest.
- `TimeoutException`: check network, advertised node addresses, load, and server health; do not confuse with a missing document.

To verify **values** rather than mere existence, read `orders.get("order::demo-1001")` and check `status` via `contentAsObject().getString("status")`.

**Never substitute an admin account for the runtime account in positive tests.** Admin access succeeding does not prove the application user has been granted permissions.

### 7.2. G5 — Checking Query Service and Query Select Permission

To isolate indexing factors first, use `USE KEYS` with a known document:

```sql
SELECT META(o).id AS docId, o.status
FROM `training`.`commerce`.`orders` AS o
USE KEYS "order::demo-1001";
```

With the Java SDK:

```java
var qr = cluster.query(
    "SELECT META(o).id AS docId, o.status " +
    "FROM `training`.`commerce`.`orders` AS o " +
    "USE KEYS $docKey",
    com.couchbase.client.java.query.QueryOptions.queryOptions()
        .parameters(
            com.couchbase.client.java.json.JsonObject.create()
                .put("docKey", "order::demo-1001")
        )
);

var rows = qr.rowsAsObject();
if (rows.size() != 1) {
    throw new IllegalStateException("SQL++ seed query did not return one row");
}
```

**Expected:** one row with `docId = "order::demo-1001"`. Because `USE KEYS` specifies the document ID, this test needs no secondary index. It separates **Query Service/Query Select** from **Index Service**.

Permission note: KV `Data Reader` and `Data Writer` **do not automatically grant** `Query Select`. On some editions, especially Community Edition, assignable roles are restricted. If the app user cannot hold Query Select in the lab, mark only **KV READY** and use a properly supported environment for derived repository query exercises; never grant `Administrator` to runtime as a shortcut.

### 7.3. G6 — Checking Index Service and Attribute Queries

A provisioning/admin account can use **Query Workbench** to inspect indexes:

```sql
SELECT name, state, bucket_id, scope_id, keyspace_id
FROM system:indexes
WHERE name = "idx_orders_status"
  AND bucket_id = "training"
  AND scope_id = "commerce"
  AND keyspace_id = "orders";
```

**Expected:** the index has `state = "online"`. Querying `system:indexes` requires permissions on the system catalog and related resources; **do not assume a runtime user unable to read the catalog means the Index Service is broken**. You can inspect indexes under **Indexes** in the Web Console with an admin user.

Next, verify the data query:

```sql
EXPLAIN
SELECT META(o).id AS docId, o.status
FROM `training`.`commerce`.`orders` AS o
WHERE o.status = "NEW";

SELECT META(o).id AS docId, o.status
FROM `training`.`commerce`.`orders` AS o
WHERE o.status = "NEW";
```

With the two NEW orders in the seed set, the second query should return the sample documents if the collection contains only the sample set; if other data exists, filter further by ID/prefix to compare. **Only `EXPLAIN` reveals whether the right index is actually used.**

**Version note:** from Couchbase Server **7.6+**, some SQL++ queries can run without a secondary index via sequential scans. A query succeeding **does not mean** `idx_orders_status` is online or performs well. For courses on indexing and SQL++ optimization, gate G6 passes only when the actual index/plan is verified.

### 7.4. G7 — Data Types and Spring Data Semantics

With the sample set:

| Key | `status` | `total` |
| --- | --- | ---: |
| `order::demo-1001` | `NEW` | 125000 |
| `order::demo-1002` | `PAID` | 250000 |
| `order::demo-1003` | `NEW` | 99000 |
| `order::demo-1004` | `CANCELLED` | 45000 |

Expected `COUNT = 4` and `SUM(total) = 519000` when querying only these four IDs. Using SQL++:

```sql
SELECT COUNT(1) AS sampleCount, SUM(o.total) AS totalVnd
FROM `training`.`commerce`.`orders` AS o
USE KEYS [
  "order::demo-1001", "order::demo-1002",
  "order::demo-1003", "order::demo-1004"
];
```

**Important note for repositories:** documents loaded manually via the UI/SQL++ may lack `_class` type metadata used by Spring Data Couchbase in derived queries. If `findById` reads a document while `findByStatus` returns empty, inspect `@Scope`/`@Collection` entity mapping, the actual SQL++ generated by Spring Data, type metadata, and scan consistency. A good practice is saving at least **one entity through the repository itself** in an isolated dataset and verifying its query path.

Indexes update asynchronously. If a test queries immediately after a KV mutation, consider `REQUEST_PLUS` or appropriate consistency mechanisms when business logic requires read-your-own-write, rather than inserting arbitrary `Thread.sleep` calls.

## 8. Read-Only JUnit Integration Test: A Repeatable GO/NO-GO Check

Unlike unit tests with mocked repositories, **integration tests must call live** Couchbase from the same kind of environment where the application runs. This example uses the Spring Boot Couchbase starter and JUnit Jupiter (via `spring-boot-starter-test`).

### 8.1. Independent Test That Neither Writes Nor Deletes Data

Create the test file in your **own practice project**, e.g., `src/test/java/com/example/orders/CouchbaseReadinessTest.java`:

```java
package com.example.orders;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;

import java.time.Duration;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Tag("integration")
@SpringBootTest
class CouchbaseReadinessTest {

    private static final String SEED_ID = "order::demo-1001";

    @Autowired
    Cluster cluster;

    @Value("${spring.data.couchbase.bucket-name}")
    String bucketName;

    @Test
    void keyValueIsReadyAndSeedDocumentExists() {
        var bucket = cluster.bucket(bucketName);
        bucket.waitUntilReady(Duration.ofSeconds(30));

        var orders = bucket.scope("commerce").collection("orders");
        assertTrue(
            orders.exists(SEED_ID).exists(),
            "Seed " + SEED_ID + " is absent from " +
                bucketName + ".commerce.orders"
        );

        var document = orders.get(SEED_ID).contentAsObject();
        assertEquals("NEW", document.getString("status"));
    }

    @Test
    void queryServiceCanReadSeedByKey() {
        cluster.waitUntilReady(Duration.ofSeconds(30));

        var options = QueryOptions.queryOptions()
            .parameters(JsonObject.create().put("id", SEED_ID));

        var result = cluster.query(
            "SELECT META(o).id AS docId, o.status " +
            "FROM `training`.`commerce`.`orders` AS o USE KEYS $id",
            options
        );

        var rows = result.rowsAsObject();
        assertEquals(1, rows.size(), "SQL++ seed row missing");
        assertEquals(SEED_ID, rows.get(0).getString("docId"));
    }
}
```

**Conditions for this test to be meaningful:**

- The Spring Boot project must have a main class/configuration discoverable by `@SpringBootTest` and a compatible Couchbase starter.
- The test is **read-only**; `order::demo-1001` must be seeded beforehand with `status = "NEW"`.
- `queryServiceCanReadSeedByKey` requires **Query Service and Query Select**. For accounts with KV-only rights, **do not** run the whole suite as a KV-only gate; separate or filter query tests according to your project's test strategy.
- The SQL++ query hardcodes bucket `training`; if your project uses a different bucket, align the query with `CB_BUCKET_NAME`. Never point environment properties at one bucket while querying another in the test.
- This test does not yet verify the **Index Service** because `USE KEYS` needs no index. If your goal is derived queries, add a `WHERE status = ...` test and verify the online index per Section 7.3.

### 8.2. Running the Test with Gradle

In the project directory configured with the Gradle wrapper:

```bash
./gradlew test --tests "com.example.orders.CouchbaseReadinessTest"
```

On Windows, use `gradlew.bat`. `CB_CONNECTION_STRING`, `CB_USERNAME`, `CB_PASSWORD`, and `CB_BUCKET_NAME` must be **supplied in the Gradle/CI execution environment** from a secret manager or terminal/IDE settings; never hardcode real credentials in source files.

**Interpreting the results:**

- Both tests PASS: the app can read KV and key-based SQL++ using the configured account against seeded data.
- KV test PASS, SQL++ test FAIL with 403: check Query Select and edition limits; do not assume KV is broken.
- Test FAIL due to missing seed: environment or data provisioning step is incomplete; do not alter the cluster without confirming connectivity first.
- Passing tests do **not** prove transactions, durability, all derived queries, all indexes, or fault tolerance.

If CI has no connectivity to a live Couchbase environment, **do not** turn integration tests into unit tests by mocking `Cluster` and calling it readiness. Separate tasks/test suites or run this gate only in jobs with a provisioned environment.

### 8.3. When Should You Add Write Checks?

For services that write data, test **Data Writer** with mutations only in an authorized **staging/test cluster**. Use random keys (e.g., `preflight::<UUID>`), set a short TTL, read back, and clean up only the created key. Place cleanup in `finally` while ensuring cleanup **does not** mask the primary exception; if insert fails, do not attempt remove. Never write to fixed business keys in production just to test readiness.

To test **CAS**, execute two competing mutations on the same test key and verify the stale CAS is rejected. To test **expiry/TTL**, verify expiration per SDK/Server semantics. To test **transactions**, use dedicated fixtures and configure metadata collections/roles and topology per the docs; a single-node cluster with replica = 0 does not represent HA/durability.

## 9. Orchestration Workflow: Before App Startup, in CI, and in Operations

### 9.1. Before Starting Spring Boot in a Learning Environment

1. **G0**: select the right env profile, check Spring Boot/SDK/Server versions, and verify environment variables exist without printing secrets.
2. **G1–G2**: verify DNS/network/TLS, cluster status, and Data/Query/Index as needed for the exercise.
3. **G3**: confirm the bucket/scope/collection exist with exact names.
4. **G4**: run KV `exists`/`get` with the application user.
5. If SQL++ is needed, run **G5–G6**: `USE KEYS` query, online index, and `EXPLAIN`.
6. **G7**: seed data/types/mapping match. Only then run `./gradlew test` integration tests or start the application.

If a mandatory gate FAILS, stop running tests **that depend on it** and report the cause. Do not run an entire suite only to collect dozens of identical timeout failures, which are harder to diagnose than an early preflight failure.

### 9.2. In CI/CD

A typical layered pipeline:

```text
Compile + Unit Tests
        |
        v
Provision / Select Isolated Couchbase Test Environment
        |
        v
Preflight: DNS/TLS/RBAC -> Cluster -> Keyspace -> Seed -> Index
        |
    PASS / FAIL
        |
        v
Integration Tests: KV -> SQL++ -> Advanced Features
        |
        v
Build / Release Decision
```

**Prefer isolated, reproducible environments.** You can spin up test Couchbase via Docker/Testcontainers or a dedicated cluster; if using Capella staging, isolate buckets/scopes/collections and test data per run with a cleanup policy. Docker Compose `depends_on` only controls container start order and **does not wait** for cluster setup, quotas, buckets, and indexes.

For tests checking basic bootstrapping, lightweight fixtures suffice. For transactions/durability, use proper topology/replicas; do not force heavy checks onto a single-node local setup and misread failures as SDK bugs.

### 9.3. Distinguishing Startup, Liveness, and Readiness in Deployment

| Purpose | Meaning | Recommendation |
| --- | --- | --- |
| **Startup** | App initialization has progressed far enough for health evaluation. | Give the app enough time for SDK/bean/startup initialization within designed bounds. |
| **Liveness** | Whether the app process is alive or deadlocked beyond recovery. | Do **not** couple tightly to Couchbase availability; a database outage is not automatically a reason to restart all app pods. |
| **Readiness** | Whether this instance can currently serve Couchbase-dependent requests. | Can verify minimal connectivity/capability with proper timeouts and caching, avoiding overloading the cluster with polling. |
| **Integration preflight** | Whether the test/app environment has schema/data/indexes/rights before a run. | Deeper than runtime readiness, yet **never** executed per HTTP request. |

Spring Boot Actuator can expose Couchbase health indicators when the starter and Actuator are present; exact indicator names, readiness groups, and behavior depend on Boot version and configuration. **Do not assume HTTP 200 from `/actuator/health` automatically proves Query Select, online indexes, and seed data.** Design runtime health/readiness to check only minimal dependencies for accepting traffic; keep deep checks in preflight or standalone monitors.

## 10. Pre-Test Troubleshooting Table

| Symptom | Likely Cause | Gate / Resolution Step |
| --- | --- | --- |
| `docker ps` is Up, yet Web Console shows setup wizard | Cluster has not run Setup New Cluster. | G2: complete node/service setup first. |
| `8091` reachable, yet SDK times out on KV | Port 11210/11207, advertised addresses, or NAT mismatch. | G1: check post-bootstrap endpoints, Docker network, and firewalls. |
| App in container, `couchbase://127.0.0.1` fails | `localhost` resolves to the app container itself. | G1: use service DNS/alternate addresses matching topology. |
| Capella times out even with valid credentials | App egress IP not allowed, entry not Active, or DNS SRV/TLS blocked. | G1: test from the app runtime and verify Capella Connect. |
| `SSLHandshakeException` | Wrong scheme, certificate/hostname/trust store/TLS proxy issue. | G1: configure valid TLS; never disable verification. |
| `AuthenticationFailureException` | Wrong username/password or Capella Console login used instead of cluster credential. | G1: verify secret and right account. |
| `CollectionNotFoundException` | Wrong `commerce.orders`, manifest not synced, or Server lacks feature support. | G3: check bucket/scopes API and mapping. |
| SDK `exists` succeeds and returns `false` | `order::demo-1001` absent, deleted/expired, or wrong collection. | G4/G7: re-seed in lab; do not blame Data Service. |
| KV PASS, SQL++ returns 403 | User lacks Query Select, or edition/role unsupported. | G5: check RBAC per operation type. |
| SQL++ `USE KEYS` PASS, `WHERE status` fails | Missing/offline index, predicate mismatch, or Index Service unready. | G6: inspect `system:indexes`, Indexes UI, and `EXPLAIN`. |
| Query runs yet misses recent mutation | Index updates asynchronously; chosen scan consistency insufficient. | G7: consider `REQUEST_PLUS`/mutation tokens and check data. |
| Manual SQL++ finds rows, repository derived query returns empty | `_class` metadata/mapping differs, wrong collection, or consistency. | G7: save a test entity via repository and inspect actual SQL++. |
| Single-node test env fails replica/durability | Topology/replicas cannot satisfy feature requirements. | G8: use a multi-node cluster for durability/HA tests. |
| `NoSuchMethodError` after dependency change | Resolved Spring Data/Java SDK/Framework versions inconsistent. | G0: check `dependencyInsight`, BOM, and overrides. |
| `ping` shows endpoints healthy, yet queries still fail | `ping` does not test SQL++ permissions/indexes/data. | G5–G7: run real operations using the app user. |
| All tests time out together | Missing preflight or job runs before cluster/seed are ready. | Fail fast with evidence-based gates; bound retries. |

**Layered diagnosis:** identify the failing operation type → check connectivity/credentials → services → bucket/scope/collection → roles → indexes → data/mapping → feature-specific topology. Never inflate every timeout to huge values to mask missing permissions or missing indexes.

## 11. Scenario Exercises

### Exercise 1 — Does Container Up Equal READY?

Docker reports `couchbase-lab` is running and port 8091 is open, yet Java SDK `get` times out. List the gates that are not yet proven.

**Suggested answer:** G1 (KV path 11210, advertised address, auth), G2 (cluster/services initialized), G3 (bucket/collection), and G4 (KV operation). `docker ps` only proves the container process exists.

### Exercise 2 — `waitUntilReady` Passes, Repository Query Fails

`bucket.waitUntilReady` succeeds and `findById` returns an entity, while `findByStatus` reports no index. Should you change the Java SDK?

**Suggested answer:** No. G4 already passed, whereas G5/G6 are incomplete. Check Query/Index Services, Query Select role, online index, and the SQL++ generated by the repository. Swapping the SDK will not create an index.

### Exercise 3 — Seed Has Four Documents, Yet JUnit Fails

Documents Workbench shows `order::demo-1001` has `status = PAID` from an earlier edit exercise. `CouchbaseReadinessTest` expects `NEW` and fails. Is this a connection failure?

**Suggested answer:** No; this is a **G7 data fixture mismatch**. Restore lab data to the seed state through a controlled process, or isolate fixtures per test run. Do not change assertions to arbitrary values just to turn tests green.

### Exercise 4 — Unable to Read System Catalog

An Enterprise/Capella app has Query Select and `SELECT ... WHERE status` works, yet the user cannot query `system:indexes`. Should you grant full admin to the app?

**Suggested answer:** No. System catalogs have separate permissions; use a provisioning/observability identity with appropriate privileges to inspect indexes, separate from the runtime user. G6 can be verified via UI/admin plus actual queries run by the app user.

### Exercise 5 — Capella Already Allows Laptop IP

A developer connects to Capella from their laptop successfully, while a GitHub Actions/cloud CI job cannot connect. Why?

**Suggested answer:** CI has a **different public egress/NAT IP from the laptop**; it may need its own Allowed IP rule or private connectivity. Check DNS SRV, TLS, and credentials from the CI runner itself rather than extrapolating from a personal laptop.

### Exercise 6 — Why Not Put Heavy Queries in Liveness Probes?

A Kubernetes liveness probe runs an aggregate SQL++ query every few seconds. When Query Service slows down, all pods restart and immediately repeat the query. How should you redesign it?

**Suggested answer:** Liveness should reflect process health, not require the database to stay healthy at all times. Readiness can reflect serving capability with proper timeouts and caching; move heavy schema/index/aggregate checks to preflight or an independent monitor. Use backoff and avoid cascading restart loops.

## 12. GO / NO-GO Checklist Before Running Apps and Tests

### GO — Mandatory Within Scope

- [ ] **G0:** Right profile/environment; Spring Boot, Java SDK, Server versions, and Gradle wrapper cross-checked.
- [ ] **G1:** Connection string matches host/container/Capella; DNS/TCP/TLS/credentials tested from the **exact place the app runs**.
- [ ] **G2:** Cluster is healthy, Data Service present; Query/Index present when needed by the exercise.
- [ ] **G3:** Bucket/scope/collection created, manifest synced, no permission errors on target resources.
- [ ] **G4:** KV read of `order::demo-1001` via the app user succeeds.
- [ ] **G5:** If using SQL++, `USE KEYS` query via the runtime account succeeds.
- [ ] **G6:** If using attribute-based derived queries, matching index is online and `EXPLAIN` verified.
- [ ] **G7:** Seed data has expected IDs/types/values; Spring Data mapping does not mismatch `_default`/`_class`.
- [ ] **G8:** If using transactions/TTL/CAS/durability/reactive, added matching feature gates and topology-appropriate tests.
- [ ] Recorded PASS/FAIL/NOT RUN status, timestamp, versions, and **secret-free** evidence.

### NO-GO — Halt Dependent Tests When

- Any **mandatory** gate cannot be verified or is FAILING.
- You are unsure whether you are pointing at lab/staging vs. production; halt all mutations immediately.
- The cluster is rebalancing/upgrading, causing unstable results or resource quota pressure.
- Tests require SQL++/indexes while only KV works, or the runtime user lacks the required roles.
- Tests require replicas/durability/transactions that a single-node topology cannot satisfy.

**Definition of "READY":** Only declare **"READY for KV," "READY for SQL++,"** or **"READY for transactions"** once the exact gates for that scope have PASSED. There is no single blanket READY label covering all Couchbase features.

### Official Documentation References

1. [Couchbase Java SDK — Managing Connections / waitUntilReady](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html).
2. [Couchbase Java SDK — Health Check (Ping, Diagnostics)](https://docs.couchbase.com/java-sdk/current/howtos/health-check.html).
3. [Couchbase Java SDK — Query with SQL++](https://docs.couchbase.com/java-sdk/current/concept-docs/n1ql-query.html).
4. [Couchbase Server — Manage Scopes and Collections](https://docs.couchbase.com/server/current/manage/manage-scopes-and-collections/manage-scopes-and-collections.html).
5. [Couchbase Server — System Information / Indexes](https://docs.couchbase.com/server/current/n1ql/n1ql-intro/sysinfo.html).
6. [Couchbase Server — Manage Indexes](https://docs.couchbase.com/server/current/manage/manage-indexes/manage-indexes.html).
7. [Couchbase Server — Ports](https://docs.couchbase.com/server/current/install/install-ports.html).
8. [Capella — Connect To Your Cluster](https://docs.couchbase.com/cloud/get-started/connect.html).
9. [Capella — Allowed IP Addresses](https://docs.couchbase.com/cloud/clusters/allow-ip-address.html).
10. [Spring Boot — Couchbase Support](https://docs.spring.io/spring-boot/reference/data/nosql.html).
11. [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).
12. [Gradle — Dependency Insight](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html).

**Conclusion:** Launch your Spring Data Couchbase application after proving **networking and TLS are right**, **Server and bucket/collection are ready**, **the application user is authorized**, and **KV/SQL++/indexes serve the actual requirements**. A clear gate checklist catches infrastructure issues early, protects test data, and avoids misdiagnosing repository, `CouchbaseTemplate`, or reactive issues as dependency bugs.
