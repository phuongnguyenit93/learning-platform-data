# Setting Up Couchbase for Learning with Docker

## Lesson Objectives

To learn **Spring Data Couchbase**, you need a Couchbase Server reachable from Java, sample data, and sufficient services to practice **document mapping**, **repositories**, **CouchbaseTemplate**, and **SQL++**. Only then should you expand to designing buckets/scopes/collections, indexes, TTL, CAS, transactions, durability, and reactive APIs. Docker helps create an isolated environment on your local machine that can be stopped, restarted, and reset as needed.

After this lesson, you will be able to:

- Run a **single-node Couchbase Server Community Edition** using a Docker image with a pinned version.
- Map the Web Console, Query, and KV ports correctly; persist data in a **Docker named volume**.
- Initialize the cluster; create the `training` bucket, `commerce` scope, and `orders` collection.
- Insert sample data, create an index, and run SQL++ queries.
- Connect from a Spring Boot/Spring Data application, test KV operations, and understand how to troubleshoot errors.
- Distinguish between stopping a container, removing a container, and removing a volume to avoid accidental data loss.

> **Scope:** This is a local, **single-node** lab without production fault tolerance. The example uses `couchbase/server:community-8.0.1`, an image tag available on [official Docker Hub](https://hub.docker.com/r/couchbase/server/tags). Pinning the tag makes the lesson reproducible; learners should evaluate patches, lifecycle, and the Server–Java SDK compatibility matrix when applying this later. Do not assume 8.0.1 is always the latest release.

## 1. Visualizing the Environment

```mermaid
flowchart LR
  IDE["Spring Boot + Spring Data Couchbase"]
  BROWSER["Browser / Query Workbench"]
  subgraph DOCKER["Docker on learning machine"]
    CB["Container couchbase-lab"]
    DATA["Bucket training / commerce.orders"]
    VOL["Named volume couchbase-lab-data"]
    CB --> DATA --> VOL
  end
  IDE -->|"couchbase://127.0.0.1"| CB
  BROWSER -->|"http://127.0.0.1:8091"| CB
```

| Component | Role |
| --- | --- |
| **Image** | Couchbase Server software template at a chosen version, e.g. `community-8.0.1`. |
| **Container** | Running Couchbase Server process started from the image. A started container does not mean the cluster is configured yet. |
| **Named volume** | Couchbase data and configuration preserved across container stops or replacements if the same volume is remounted. |
| **Cluster** | Group of Couchbase nodes; this lab has one node but still requires the **Setup New Cluster** step. |
| **Services** | Data serves KV operations, Query processes SQL++, and Index provides index scans. |
| **Bucket/scope/collection** | Three-level document organization; `training.commerce.orders` is the path used throughout this lesson. |
| **Couchbase Java SDK** | Client communicating with the Server; Spring Data Couchbase uses the SDK beneath its mapping/repository layer. |

### Preparation

1. Install Docker Desktop (Windows/macOS) or Docker Engine (Linux). On Windows, use **Linux containers**, typically via WSL2.
2. Verify the Docker daemon is running: `docker version` must show both Client and Server sections.
3. Allocate sufficient RAM/CPU/disk to Docker. With all three services (Data + Query + Index), you can **allocate around 6 GB RAM to Docker** if your machine allows, at least 2 CPUs, and a few GB of free disk; this is a lab suggestion, **not** an official minimum requirement for all OSes/versions.
4. Ensure ports 8091, 8093, and 11210 on the host machine are not occupied by another process.
5. Have a browser ready. You do not need Java/Gradle yet to start the Server, but you will need a JDK and Spring Boot project for the Java connection section.

```bash
docker version
docker info
```

If only the `docker` CLI is present and the daemon is not running, start Docker Desktop/Engine before continuing. See official requirements: [Couchbase Server System Requirements](https://docs.couchbase.com/server/current/install/install-platforms.html).

### Ports Used in This Lesson

| Container Port | Function | Published to Host? |
| --- | --- | --- |
| **8091/tcp** | Web Console, management REST API, and cluster bootstrap info | **Yes** |
| **8093/tcp** | Query Service for SQL++ | **Yes** |
| **11210/tcp** | Data Service for non-TLS KV communication | **Yes** |
| 8094/tcp | Search Service | Only when learning Search and the service is enabled |
| 8095/tcp | Analytics Service | Only when using Analytics and a supported edition |
| 18091/18093/11207 | Corresponding TLS ports | Only when TLS is configured |

On a learning machine, publish only to **`127.0.0.1`** so you do not expose the Web Console directly to the LAN. If studying across a network from another machine, design proper networking/TLS/access controls; never use these loopback settings in production. Source: [Couchbase Server Ports](https://docs.couchbase.com/server/current/install/install-ports.html).

## 2. Running Couchbase Server with Docker

The **single-line** command below works in Bash, PowerShell, and Command Prompt:

```bash
docker run -d --name couchbase-lab -p 127.0.0.1:8091:8091 -p 127.0.0.1:8093:8093 -p 127.0.0.1:11210:11210 -v couchbase-lab-data:/opt/couchbase/var couchbase/server:community-8.0.1
```

| Parameter | Meaning |
| --- | --- |
| `-d` | Run the container in detached/background mode. |
| `--name couchbase-lab` | Assign a fixed name for use with `logs`, `start`, `stop`. |
| `-p 127.0.0.1:HOST:CONTAINER` | Bind the container port to the development machine's loopback interface. |
| `-v couchbase-lab-data:/opt/couchbase/var` | Create/reuse a **named volume** for Couchbase data, metadata, and logs. |
| `couchbase/server:community-8.0.1` | Select the exact Community Edition version for the lab. |

The first time, Docker must pull the image, which can take significant disk space. Wait for the container to start, then verify:

```bash
docker ps --filter name=couchbase-lab
docker logs --tail 100 couchbase-lab
docker inspect --format '{{.Config.Image}}' couchbase-lab
docker volume inspect couchbase-lab-data
```

Open **http://127.0.0.1:8091** in your browser. If the Web Console does not appear, inspect `docker logs`, check available RAM/disk, and verify port bindings. **A container in the `Up` state does not mean the Couchbase cluster is initialized**; that is the next step.

> Keep the image tag fixed so the lesson stays reproducible. When changing the image used with an existing volume, check the official upgrade path; **downgrading an image on data whose format was already upgraded by a newer release** may be unsupported.

## 3. Initializing the Cluster via the Web Console

The UI may vary slightly by version; the basic flow is as follows:

1. At `http://127.0.0.1:8091`, choose **Setup New Cluster**, not **Join Existing Cluster**.
2. Set the **cluster name** to `learning-cluster`; set the admin username to `Administrator` and a strong password **used only for the lab**. Store it in a password manager; do not commit it to source control.
3. Continue through the setup wizard and accept the applicable terms. Select the **Data**, **Query**, and **Index** services. Search, Analytics, and Eventing are not needed for the initial lessons.
4. Allocate memory quotas for Data and Index based on available Docker RAM. If the UI warns that total quotas exceed available memory, adjust the quotas or increase Docker RAM; do not disable Index if you want to run indexed SQL++ queries.
5. Finish the wizard and wait for the dashboard to show the node as active. Open **Servers** to confirm one node, the expected Server version, and Data/Query/Index present.

**Why are all three services needed?** KV calls like `collection.get(id)` use the Data Service and do not require indexes. Repository derived queries or `@Query` rely on SQL++, which requires the Query Service and usually the Index Service with a suitable index. A missing index does not mean the Java SDK version is wrong.

Sources: [Quick Install](https://docs.couchbase.com/server/current/getting-started/do-a-quick-install.html), [Install Couchbase Using Docker](https://docs.couchbase.com/server/current/install/getting-started-docker.html).

### 3.1. Creating the Bucket

Under **Buckets → Add Bucket**, use the sample settings:

| Property | Lab Value | Explanation |
| --- | --- | --- |
| Name | `training` | Bucket name to be used in Spring Boot. |
| Bucket type | **Couchbase** | Stores Couchbase documents. |
| Storage backend | **Couchstore** (Community Edition) | Pick a backend supported by the edition; do not apply Enterprise-only settings. |
| Memory quota | **256 MiB**, if UI and resources allow | Sufficient for a small dataset; can be increased as needed. |
| Number of replicas | **0** in a single-node lab | No other nodes exist to hold replicas. |
| Max TTL | **0** by default | No bucket-wide default expiration. |

Wait for the bucket to become ready before creating scopes. For Couchstore, the docs state a minimum bucket quota of **100 MiB**; 256 MiB is just a practical lab value. **Replica 0 does not support HA/failover testing**; when studying durability or transactions that require replicas, you must set up a matching multi-node topology.

Source: [Create a Bucket](https://docs.couchbase.com/server/current/manage/manage-buckets/create-bucket.html).

### 3.2. Creating the Scope and Collection

Open **Buckets → training → Scopes & Collections**:

1. Observe the pre-created `_default` scope and `_default` collection; do not delete them.
2. Click **Add Scope** and create `commerce`.
3. Inside the `commerce` scope, click **Add Collection** and create `orders`.
4. You can also create `sessions` inside `commerce` to practice separate TTL settings without mixing them with orders.
5. Verify the final structure:

```text
training                              (bucket)
  _default                            (scope)
    _default                          (collection)
  commerce                            (scope)
    orders                            (collection)
    sessions                          (collection - optional)
```

The practice path is **`training.commerce.orders`**. If a repository or SDK mistakenly targets `_default._default`, queries will not see documents in `commerce.orders`. Scope/collection creation can be **asynchronous**; if the SDK does not see a newly created one right away, check the manifest in the UI and retry after the cluster updates.

Source: [Manage Scopes and Collections](https://docs.couchbase.com/server/current/manage/manage-scopes-and-collections/manage-scopes-and-collections.html).

## 4. Inserting Sample Data and Testing SQL++

Open the Web Console's **Query Workbench**. Run this on a **learning** bucket, not an environment containing real data. The two `UPSERT` statements below will insert or **overwrite** documents if the keys already exist:

```sql
UPSERT INTO `training`.`commerce`.`orders` (KEY, VALUE)
VALUES (
  "order::1001",
  {"type":"order","status":"NEW","customerId":"customer::42",
   "total":125000,"currency":"VND"}
);

UPSERT INTO `training`.`commerce`.`orders` (KEY, VALUE)
VALUES (
  "order::1002",
  {"type":"order","status":"PAID","customerId":"customer::55",
   "total":250000,"currency":"VND"}
);
```

Querying directly by document key can run **without an index**:

```sql
SELECT META(o).id AS documentId, o.status, o.total
FROM `training`.`commerce`.`orders` AS o
USE KEYS "order::1001";
```

To query by attribute, create a targeted **secondary index**:

```sql
CREATE INDEX idx_orders_status
ON `training`.`commerce`.`orders`(status);
```

Wait for the index state to become **online**, then run:

```sql
EXPLAIN
SELECT META(o).id AS documentId, o.status, o.total
FROM `training`.`commerce`.`orders` AS o
WHERE o.status = "NEW";

SELECT META(o).id AS documentId, o.status, o.total
FROM `training`.`commerce`.`orders` AS o
WHERE o.status = "NEW";
```

**Expected result:** returns document `order::1001` and not `order::1002`. `EXPLAIN` shows the query plan, confirming that the index and Query Service are working. Do not create a broad primary index across the whole bucket just to bypass missing-index errors; practice designing secondary indexes tailored to your filter predicates.

Sources: [Query Data with SQL++](https://docs.couchbase.com/server/current/n1ql/query.html), [CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html).

## 5. Connecting Spring Data Couchbase

### 5.1. Using the Starter and Environment Variables

In a Spring Boot application with proper BOM/dependency management, for **synchronous** repositories and `CouchbaseTemplate`, declare:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
}
```

When learning **reactive** APIs, you can choose `spring-boot-starter-data-couchbase-reactive` instead. You do not need to change the Server just for using `Mono`/`Flux`; check Server versions based on the **specific KV/SQL++/transaction operations** used.

Add to `application.yml`:

```yaml
spring:
  couchbase:
    connection-string: couchbase://127.0.0.1
    username: ${CB_USERNAME}
    password: ${CB_PASSWORD}
  data:
    couchbase:
      bucket-name: training
```

Supply `CB_USERNAME` and `CB_PASSWORD` from your IDE run configuration, shell environment, or secret manager; **never** write passwords into source code or build files. Use `couchbase://` over loopback for the non-TLS local lab; when deploying against remote servers, use `couchbases://`, valid TLS/certificates, and appropriate connection settings.

In the Web Console under **Security → Users**, create a dedicated application user such as `training-app`. Grant only the permissions needed for the lesson: for example **Data Reader**, **Data Writer**, and **Query Select** scoped to `training.commerce.orders`. Administrators create buckets/indexes ahead of time; regular applications do not need cluster-wide admin privileges.

Source: [Spring Boot — Couchbase Support](https://docs.spring.io/spring-boot/reference/data/nosql.html).

### 5.2. KV Smoke Test from a Spring Boot Application

The Java example below uses the Boot auto-configured `Cluster` and creates/deletes a document with a random key. Place the class in the root package of your Spring Boot project after the bucket/scope/collection exist and the user has read/write permissions:

```java
package com.example.couchbaselab;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

import java.time.Duration;
import java.util.UUID;

@SpringBootApplication
public class CouchbaseLabApplication {

    public static void main(String[] args) {
        SpringApplication.run(CouchbaseLabApplication.class, args);
    }

    @Bean
    CommandLineRunner couchbaseSmoke(Cluster cluster) {
        return args -> {
            var bucket = cluster.bucket("training");
            bucket.waitUntilReady(Duration.ofSeconds(30));
            var orders = bucket.scope("commerce").collection("orders");

            String key = "smoke::" + UUID.randomUUID();
            orders.upsert(key, JsonObject.create()
                    .put("type", "smoke")
                    .put("status", "NEW"));
            try {
                System.out.println("KV smoke test OK: " +
                        orders.get(key).contentAsObject());
            } finally {
                orders.remove(key);
            }
        };
    }
}
```

**Expected output:** the console prints `KV smoke test OK`; document `smoke::...` is read and then removed. This test only verifies **KV and collection** operations. To prove repository queries/SQL++ work, you still must verify Query/Index as in Section 4. Later, write integration tests using entities, repositories, and `CouchbaseTemplate` to verify document mapping, TTL/CAS, and real queries.

### 5.3. What If Spring Boot Runs in Another Container?

If Spring Boot runs **directly on the host machine**, `couchbase://127.0.0.1` uses the published ports. If Spring Boot runs **inside another container**, `127.0.0.1` inside that container points only to **that Spring Boot container itself**; on the same Compose network, use the service DNS name such as `couchbase://couchbase`.

Beyond the bootstrap address, the Couchbase SDK also retrieves **node addresses advertised by the Server** in the cluster topology. When crossing Docker NAT, separate hosts/containers, or complex port mappings, check port reachability, address translation, and Couchbase's **alternate network addresses** mechanism. Reaching the Web Console does not guarantee `11210` and `8093` are reachable.

## 6. Alternative Approach: Using Docker Compose

To store container configuration in a reusable file in the **learner's practice project**, you can use `compose.yaml`:

```yaml
name: couchbase-training

services:
  couchbase:
    image: couchbase/server:community-8.0.1
    ports:
      - "127.0.0.1:8091:8091"
      - "127.0.0.1:8093:8093"
      - "127.0.0.1:11210:11210"
    volumes:
      - couchbase-data:/opt/couchbase/var

volumes:
  couchbase-data:
```

Run in the directory containing the file:

```bash
docker compose up -d
docker compose ps
docker compose logs --tail 100 couchbase
```

**Compose only creates the container/network/volume.** You still need to initialize the cluster via the Web Console and then create the bucket/scope/collection/index. If you need full automation, use REST/CLI provisioning with cluster readiness checks, secure secret handling, and idempotency.

**Pick one approach:** If `couchbase-lab` from `docker run` already occupies ports 8091/8093/11210, stop it before starting Compose. The Compose volume is named after the project (typically `couchbase-training_couchbase-data`); it **does not automatically share** data with `couchbase-lab-data`.

### Stopping, Restarting, and Cleaning Up

| Command | Effect |
| --- | --- |
| `docker stop couchbase-lab` | Stops the `docker run` container without deleting data. |
| `docker start couchbase-lab` | Starts the same container again; data remains in the volume. |
| `docker rm couchbase-lab` | Removes the stopped container; **the named volume remains intact**. |
| `docker volume ls` | Lists existing volumes; read-only operation. |
| `docker volume inspect couchbase-lab-data` | Inspects details of the volume in use. |
| `docker volume rm couchbase-lab-data` | **Deletes data in the named volume** once no container references it. |
| `docker compose down` | Removes Compose containers/networks; keeps the named volume. |
| `docker compose down -v` | **Also deletes the Compose volume**; lab data in that volume is lost. |

For the restart exercise, **do not** run `docker volume rm` or `docker compose down -v`. If you intentionally delete the volume to start fresh, understand that the cluster setup, bucket, and documents will be gone.

## 7. Verifying the Entire Lab

| Check Step | How to Perform | Passing Result |
| --- | --- | --- |
| Docker/container | `docker ps` and `docker logs` | Container runs steadily without restarting repeatedly. |
| Web Console | Open `http://127.0.0.1:8091` | Cluster is configured; setup wizard is gone. |
| Cluster/services | Check Servers/Cluster Settings | Single node with Data/Query/Index present. |
| Storage | Buckets / Scopes & Collections | `training.commerce.orders` exists. |
| SQL++ | Run `EXPLAIN` and `SELECT` from Section 4 | Index is online and filters `order::1001`. |
| Client | Run the Java smoke test from Section 5 | Upsert/get/remove succeeds using the application account. |
| Persistence | Stop/start the container | `order::1001` and `order::1002` still exist. |

To run a **read-only REST** check after initializing the cluster:

```bash
# -u Administrator makes curl prompt for the password when needed.
curl -u Administrator http://127.0.0.1:8091/pools/default
curl -u Administrator http://127.0.0.1:8091/pools/default/buckets/training/scopes
```

On **Windows PowerShell 5.1**, use `curl.exe` instead of `curl` (because `curl` can be an alias for `Invoke-WebRequest`). Never put real passwords in command history or shared logs. REST endpoints can return extensive metadata; record only the fields needed for your lab report.

## 8. Troubleshooting Common Issues

| Symptom | Cause to Check | How to Resolve |
| --- | --- | --- |
| Docker shows only Client info, no Server | Docker daemon/Desktop is not running. | Start the daemon and re-run `docker version`. |
| `port is already allocated` | Another service/container occupies the host port. | Stop the conflicting process or change host ports and client configuration. |
| Container `Exited` or restarts repeatedly | Insufficient RAM/disk, host config, or startup error. | Run `docker ps -a`, `docker logs couchbase-lab`, and check resources. |
| Web Console opens but login fails | Cluster not yet set up or wrong admin password. | Complete Setup New Cluster and verify credentials. |
| Cannot create bucket | Insufficient quota, invalid replicas, or backend unsupported by edition. | Use UI-valid values; single-node lab uses replica = 0. |
| KV reads keys fine, but SQL++ throws index error | Query/Index not enabled or index not yet online. | Check services, create index on `status`, run `EXPLAIN`. |
| SDK times out after bootstrap | Ports 11210/8093, Docker NAT, advertised address, or service not ready. | Check network, SDK logs, and topology; do not merely raise timeouts. |
| `AuthenticationFailureException` or 403 | Wrong username/password or missing RBAC permissions. | Check app user and Data Reader/Writer/Query Select roles. |
| `CollectionNotFoundException` | Wrong `commerce.orders` name or manifest not yet propagated. | Verify three-part name and wait for update. |
| Data missing after replacing container | Mounted a different volume or deleted the volume. | Run `docker volume ls`/`inspect` and remount the right volume. |
| Durable write/transaction fails quorum | Single-node lab topology lacks required replicas. | Test on a multi-node/multi-replica cluster meeting requirements. |

**Two common misconceptions:** (1) `docker ps` showing `Up` does not mean SQL++/indexes are ready; (2) opening the Web Console at 8091 does not mean the SDK can reach Data/Query endpoints. When an error occurs, pinpoint whether it belongs to **Docker, cluster setup, services/indexes, RBAC, networking, or SDK/Server versions** before modifying Spring Boot dependencies.

## 9. Practice Exercises

**Exercise A — Does data survive a restart?** Insert two documents using `UPSERT` and query them. Run `docker stop couchbase-lab` and `docker start couchbase-lab`; wait for the Server to warm up and query again. **Expected answer:** both documents remain because the named volume preserves data.

**Exercise B — How does KV differ from SQL++?** Use the SDK's `collection.get("order::1001")`, then run `SELECT ... WHERE status = "NEW"`. Explain why querying by attribute requires an index while KV `get` by key does not. **Answer:** KV operations and the Query Service use different execution paths.

**Exercise C — TTL and CAS.** Create a `session::001` document in the `sessions` collection (if created) with `upsertOptions().expiry(Duration.ofSeconds(60))`, then try reading it after expiration. In `orders`, read a document's CAS, update the key from another thread, and try `replace` with the old CAS. **Expected answer:** the document expires and the stale CAS is rejected; that is KV behavior, not evidence of multi-document transactions.

**Exercise D — Lab has Web Console working, yet repository queries fail.** List the conditions to check. **Suggested answer:** Data/Query/Index enabled; bucket/scope/collection names match; user has Query Select; index is online; entity mapping targets the right collection; Spring Boot starter/BOM and Couchbase Java SDK are compatible with the Server; Docker ports/topology are reachable.

## 10. Checklist Before Moving to the Spring Data Lessons

- [ ] Docker daemon is running with enough RAM/disk.
- [ ] Specific image/tag is used, and ports are published only to `127.0.0.1`.
- [ ] Named volume is mounted at `/opt/couchbase/var`.
- [ ] Single-node cluster initialized successfully with Data + Query + Index.
- [ ] Bucket `training`, scope `commerce`, and collection `orders` exist.
- [ ] Two sample documents exist and index `idx_orders_status` is online.
- [ ] SQL++ query filtering on `status` and `EXPLAIN` work.
- [ ] Created an app user with required permissions, passing secrets via environment variables.
- [ ] Spring Boot connects and the KV smoke test (upsert/get/remove) succeeds.
- [ ] Tested container restart and understand which commands keep vs. delete data.
- [ ] Noted that durability/transactions/failover lessons require matching topology, and never treat a single-node lab as production proof.

### Official References

1. [Couchbase Server — Install with Docker](https://docs.couchbase.com/server/current/install/getting-started-docker.html).
2. [Docker Hub — couchbase/server tags](https://hub.docker.com/r/couchbase/server/tags).
3. [Couchbase Server — Quick Install](https://docs.couchbase.com/server/current/getting-started/do-a-quick-install.html).
4. [Couchbase Server — Ports](https://docs.couchbase.com/server/current/install/install-ports.html).
5. [Couchbase Server — Create Bucket](https://docs.couchbase.com/server/current/manage/manage-buckets/create-bucket.html).
6. [Couchbase Server — Manage Scopes and Collections](https://docs.couchbase.com/server/current/manage/manage-scopes-and-collections/manage-scopes-and-collections.html).
7. [Couchbase Server — Query Data with SQL++](https://docs.couchbase.com/server/current/n1ql/query.html).
8. [Spring Boot — Working with NoSQL/Couchbase](https://docs.spring.io/spring-boot/reference/data/nosql.html).
9. [Couchbase Java SDK — Compatibility](https://docs.couchbase.com/java-sdk/current/project-docs/compatibility.html).
10. [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/) and [Docker Compose](https://docs.docker.com/compose/).

**Target outcome:** a local Couchbase Server running in Docker with data persisted in a named volume, a real bucket/scope/collection and SQL++ index, and verified KV connectivity from Spring Boot. Once this foundation runs reliably, you can focus on learning repositories, `CouchbaseTemplate`, mapping, queries, and reactive APIs; features relying on durability/HA require an additional test environment with sufficient nodes and replicas.
