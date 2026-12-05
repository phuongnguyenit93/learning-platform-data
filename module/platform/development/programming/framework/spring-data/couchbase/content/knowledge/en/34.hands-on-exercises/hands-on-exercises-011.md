# Testing with Testcontainers and Load Measurement Under a Specific Access Pattern in Spring Data Couchbase

> **Chapter:** Hands-on Exercises  
> **Module:** `SPRING_DATA_COUCHBASE` — building a Couchbase access layer using document mapping, `CouchbaseRepository`, `CouchbaseTemplate`, and SQL++; applying keyspaces, indexes, TTL, CAS, transactions, and reactive access to ensure correctness, performance, and operability.  
> **Practice goal:** use **Testcontainers** to run real Couchbase in integration tests, then measure a **precisely defined workload** without extrapolating container numbers into production throughput.

## 1. Objectives and Deliverables

After this lesson, you will be able to:

1. Distinguish unit tests, integration tests, workload experiments, and capacity benchmarks.
2. Start **Couchbase Server with Testcontainers** in JUnit 5 using Spring Boot dynamic connections rather than hardcoded ports.
3. Write a `@Document`/`@Id`/`@Version` entity and `CouchbaseRepository` to test ID-based KV with CAS.
4. Prepare seed data **outside the measurement window**, waiting for Couchbase KV readiness before running.
5. Specify a **fixed access pattern**: 90% logical operations are KV `GET`, 10% are read–modify–write with CAS.
6. Build a reproducible **hot-set distribution**: 70% of requests target 1% of document IDs, and the rest target the cold key set.
7. Run a small load test with deterministic worker counts, random seeds, operation counts, document sizes, and CAS conflict handling.
8. Measure throughput, p50/p95/p99 latency, successes, optimistic-lock conflicts, and other errors separately.
9. Understand the difference between **closed-loop** (workers run continuously) and **open-loop** (predefined arrival rate).
10. Evaluate measurement validity: startup/warm-up/GC, seed overhead, Docker CPU/memory, single-node setup, Index Service, and retry budgets.
11. Write reproducible acceptance criteria and reports without overclaiming from lab numbers.
12. Extend experiments to SQL++/GSI, `CouchbaseTemplate`, durability, and reactive APIs without mixing experimental variables.

### 1.1. Expected Deliverables

- A Spring Boot project containing `BenchOrder` and `BenchOrderRepository`.
- A `CouchbaseRepositoryIT` suite running real Couchbase via Testcontainers.
- A harness measuring the 90/10 workload under the defined key distribution.
- Report tables for concurrency runs of 1/4/8/16 (or scaled to machine limits).
- Analysis of why latency rises, where CAS conflicts arise, and the inference limits of the lab.

**No pre-filled measurements exist in this article.** Illustrative numbers or configurations are examples, not executed benchmark outputs.

## 2. Real-World Scenario: Order Detail Page

An API has two flows:

- `GET /orders/{id}`: returns an order by document ID via **KV read**.
- `POST /orders/{id}/view` or an internal action: reads the document, increments `viewCount`, and writes back **with CAS**.

In reality, a few orders receive far more views than the rest. If tests pick IDs **uniformly**, load can look artificially light even though production suffers from hot keys.

This exercise uses a concrete model:

~~~text
Dataset:          1,000 seed documents
Document keys:    bench::order::0000 ... bench::order::0999
Hot set:          First 10 documents (1% of keys)
Cold set:         Remaining 990 documents
Request mix:      90% GET by ID, 10% read+CAS replace
Key distribution: 70% of operations to hot set
                  30% of operations to cold set
Workers:          1, 4, 8, 16 (run sequentially)
Per worker:       400 logical operations
Random seed:      fixed per worker and run
Write retries:    0 in baseline (conflicts are measured)
Warm-up:          executed separately before the measured window
~~~

These parameters form an **educational profile**, not a universal ratio for all systems. Change only one factor between two runs when attributing root causes.

### 2.1. Why Is "Read–Modify–Write" One Logical Write?

One update:

~~~text
GET document + CAS
          ↓
Increment viewCount
          ↓
REPLACE document with CAS
~~~

Thus 10% **logical operations** are writes, which correspond to **two KV calls** when unconflicted. Never interpret "90/10" as literally 90% KV read packets and 10% KV write packets. To measure **KV command** ratios, instrument each command or use a different workload.

### 2.2. Why Choose CAS?

When two requests both read `viewCount=5`, both attempt to write 6. Using unconditional `upsert` silently drops one increment. With `@Version`, only one replace carrying the old CAS succeeds; the other receives a conflict and is counted separately. The exercise **intentionally measures conflicts** to expose contention rather than hiding it behind infinite retries.

### 2.3. What Is Excluded from the Baseline Profile

- No HTTP serialization, gateway, or authentication overhead.
- No SQL++ queries or GSI in the primary KV phase.
- No TTL set, avoiding automatic expiration mid-measurement.
- No `MAJORITY` durability enabled on a single-node container just to mimic HA.
- No multi-document transactions, failovers, rebalances, or live production traffic.
- No test data seeding inside the measurement window.

A useful benchmark also declares **what it does not measure**.

## 3. What Makes an Integration Test and Benchmark Valid?

| Type | System Under Test | Question | What Can Be Concluded? |
|---|---|---|---|
| **Unit test** | Mock repository/clock | Does the service map data properly? | Pure logic and mock behavior |
| **Testcontainers integration test** | Real Couchbase Server in container | Do mapping, KV insert/get, and CAS work? | Technical contract on chosen image/version |
| **Micro-load lab** | Same container + JVM under controlled load | How do p99 and conflicts change as workers scale? | Trends under lab conditions, not capacity |
| **Staging performance test** | Production-like topology, isolated infra | Does it meet SLOs under realistic load? | Performance evidence in staging |
| **Production observability** | Live traffic, monitoring policies | What are peak p99/error rates? | Actual SLIs; never inject dangerous faults |

**Testcontainers runs real Couchbase, yet does not create a production topology.** A single Data-node container with zero replicas is great for API verification, not for promising RPO/RTO, multi-node throughput, or failover durability.

### 3.1. "Auto-Starting" Does Not Mean "Always Ready Immediately"

Couchbase startup takes longer than lightweight mock DBs: bootstrapping the cluster, creating the bucket, initializing Data Service, exposing ports, and fetching SDK cluster config. Running tests before Data Service is ready causes initial timeouts unrelated to steady-state performance.

### 3.2. Measuring Load on the Same Docker Host Introduces Noise

CPU scheduling, memory pressure, page cache, Docker Desktop/WSL2, disk filesystems, JVM warm-up/GC, and image pulls all perturb latency. A p99 figure has meaning only alongside **host, image, JVM, heap, workers, samples, and time window**.

## 4. Lab Architecture Design

~~~mermaid
flowchart LR
    JUnit["JUnit 5<br/>Testcontainers"]
    Container["CouchbaseContainer<br/>ephemeral DB instance"]
    Boot["Spring Boot Test Context"]
    Repo["BenchOrderRepository<br/>Spring Data"]
    Driver["Load Driver<br/>90% GET / 10% CAS"]
    KV["Couchbase Data Service<br/>bench_lab._default._default"]
    Metric["Per-op samples<br/>latency / outcomes"]
    JUnit --> Container
    Container -->|"Dynamic service connection"| Boot
    Boot --> Repo
    Driver --> Repo --> KV
    Driver --> Metric
~~~

On the main path, data resides in the **default scope and default collection of bucket `bench_lab`**. This minimizes configuration variables so focus stays on the performance experiment. Later, an extension provisions a dedicated scope/collection to verify production-like mapping.

### 4.1. Why Start with `_default._default`?

In Couchbase, a `Bucket` holds scopes and collections. Testcontainers `withBucket(...)` creates the bucket; it **does not automatically create custom scopes/collections** you might assume exist. Putting `@Scope("sales")` and `@Collection("orders")` on the entity upfront requires provisioning both and waiting for manifest propagation—otherwise tests fail with `CollectionNotFound`.

Use the default collection for the baseline, then switch keyspaces in a separate extension once basic CRUD is proven.

### 4.2. Reuse One Client/Connection Pool, Never Reconnect per Operation

A common benchmark bug:

~~~java
// WRONG: never create a new Cluster for every GET.
for (int i = 0; i < n; i++) {
    Cluster cluster = Cluster.connect(...);
    // ...
}
~~~

SDK bootstrapping spawns IO threads and network connections and severely skews latency. Reuse Spring Boot's auto-configured `Cluster`/Repository throughout the test.

## 5. Tools and Prerequisites

- JDK compatible with your Spring Boot version, e.g., Java 21.
- Maven/Gradle and a running Docker-API-compatible runtime.
- Sufficient Docker RAM/CPU/disk; the Couchbase image is fairly large.
- Spring Boot with `spring-boot-starter-data-couchbase` and `spring-boot-starter-test`.
- Testcontainers Couchbase module and JUnit 5 integration.
- When using `@ServiceConnection`: `spring-boot-testcontainers` matching your Spring Boot version.
- No pre-installed Couchbase needed on the host; Testcontainers launches an ephemeral container.

**Connection addresses use random mapped ports**; never hardcode `localhost:8091` or `127.0.0.1:11210` when Testcontainers assigns ports dynamically.

### 5.1. Lock Versions for Reproducible Results

At the time of writing, Testcontainers Java 2.x uses artifacts:

~~~text
org.testcontainers:testcontainers-couchbase
org.testcontainers:testcontainers-junit-jupiter
~~~

**Note:** In Testcontainers 1.x, module artifacts are `org.testcontainers:couchbase` and `org.testcontainers:junit-jupiter`. Never mix 1.x coordinates with a 2.x BOM; examples here use 2.x naming. Lock **one Testcontainers BOM** alongside a compatible Spring Boot BOM.

### 5.2. Maven: Spring Initializr + Test Dependencies

In a `pom.xml` generated by Spring Initializr, add dependencies (fragment):

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-couchbase</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-testcontainers</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-couchbase</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The Testcontainers version is selected via a compatible BOM (e.g., 2.0.x)—do not attach 1.x versions to individual dependencies. If your Spring Boot BOM pulls another Testcontainers major version, import the intended BOM explicitly and verify the dependency tree. This snippet is **not a complete `pom.xml`**; parent, compiler, and surefire/failsafe plugins come from your project.

Example `dependencyManagement` for **Testcontainers 2.0.5** (when the Spring Boot parent does not yet manage Testcontainers 2.x majors/artifact names):

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>testcontainers-bom</artifactId>
            <version>2.0.5</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Use the same Testcontainers 2.x version for both Couchbase and JUnit, and inspect `mvn dependency:tree` when practicing. If another Spring Boot parent manages `org.testcontainers` 1.x, check BOM/override ordering and resolved versions so 2.x modules never pull 1.x core jars. `2.0.5` is an illustrative published release, not necessarily the latest when you run.

### 5.3. Pre-Run Runtime Checks

- Docker daemon is running and accessible to the test runner.
- Couchbase image pull is allowed and edition/license fits the lab.
- Sufficient RAM/disk for both container and JVM.
- Do not set `TESTCONTAINERS_RYUK_DISABLED=true` or enable container reuse just to mask cleanup bugs.
- CI workers must permit Docker sockets and container lifecycles; otherwise run against an authorized staging cluster via a separate workflow—never pretend Testcontainers ran.
- Do not run micro-load benchmarks alongside heavy builds on the same host when comparing p99.

## 6. Project Structure and Data

~~~text
src/main/java/com/example/cbbench/
  CouchbaseBenchApplication.java
  BenchOrder.java
  BenchOrderRepository.java
src/test/java/com/example/cbbench/
  BenchSeed.java
  AccessProfile.java
  ReportPrinter.java
  CouchbaseRepositoryIT.java
  AccessPatternLoadIT.java
  AccessPatternRunner.java
src/test/resources/
  application-test.yml
~~~

Use `package com.example.cbbench;` for Java files. `BenchSeed`, `AccessProfile`, `ReportPrinter`, and `AccessPatternRunner` belong in **test sources**, not packaged into the runtime service. Separating test classes lets **smoke tests** run by default when Docker is present while **load tests** require an opt-in flag.

### 6.1. Entity with Key and CAS

~~~java
package com.example.cbbench;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class BenchOrder {
    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String state;
    private long viewCount;
    private String padding;

    public BenchOrder() {}

    public BenchOrder(
            String id, String tenantId,
            String state, long viewCount, String padding) {
        this.id = id;
        this.tenantId = tenantId;
        this.state = state;
        this.viewCount = viewCount;
        this.padding = padding;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) {
        this.version = version;
    }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public String getState() { return state; }
    public void setState(String state) { this.state = state; }

    public long getViewCount() { return viewCount; }
    public void setViewCount(long viewCount) {
        this.viewCount = viewCount;
    }

    public String getPadding() { return padding; }
    public void setPadding(String padding) {
        this.padding = padding;
    }
}
~~~

### 6.2. Repository

~~~java
package com.example.cbbench;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface BenchOrderRepository
        extends CouchbaseRepository<BenchOrder, String> {
}
~~~

`findById(id)` is a KV lookup requiring no SQL++/GSI. `save` on a new entity with `@Version=null` is treated by Spring Data Couchbase as a new-entity insert; an already-loaded entity with CAS uses replace with optimistic locking. The integration test verifies these semantics.

### 6.3. Application

~~~java
package com.example.cbbench;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CouchbaseBenchApplication {
    public static void main(String[] args) {
        SpringApplication.run(
            CouchbaseBenchApplication.class, args);
    }
}
~~~

### 6.4. Test Configuration

~~~yaml
# src/test/resources/application-test.yml
spring:
  data:
    couchbase:
      bucket-name: bench_lab
  couchbase:
    env:
      timeouts:
        connect: 60s
        key-value: 10s
~~~

Do not set static `spring.couchbase.connection-string`, username, or password in the test profile when `@ServiceConnection` manages connection details. Bucket name must still be supplied to Spring Data. These timeouts are for **test setup** to reduce bootstrap flakiness on slower machines; never arbitrarily raise timeouts to hide performance bugs.

## 7. Starting `CouchbaseContainer` in JUnit 5

~~~java
package com.example.cbbench;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.test.context.ActiveProfiles;
import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Bucket;

@SpringBootTest(properties = {
    "spring.data.couchbase.bucket-name=bench_lab"
})
@ActiveProfiles("test")
@Testcontainers(disabledWithoutDocker = true)
class CouchbaseRepositoryIT {

    @Container
    @ServiceConnection
    static final CouchbaseContainer couchbase =
        new CouchbaseContainer(DockerImageName.parse(
            "couchbase/server:7.6.6"))
            .withBucket(new BucketDefinition("bench_lab"));

    @Autowired BenchOrderRepository repository;
    @Autowired Cluster cluster;

    @Test
    void repositoryWorksAgainstRealCouchbase() {
        Bucket bucket = cluster.bucket("bench_lab");
        bucket.waitUntilReady(Duration.ofSeconds(90));

        String id = "it::" + UUID.randomUUID();
        BenchOrder doc = new BenchOrder(
            id, "LAB", "CREATED", 0, "payload"
        );

        try {
            repository.save(doc);

            BenchOrder loaded =
                repository.findById(id).orElseThrow();

            assertEquals("CREATED", loaded.getState());
            assertNotNull(loaded.getVersion());

            Long versionBeforeUpdate = loaded.getVersion();
            loaded.setViewCount(1);
            repository.save(loaded);

            BenchOrder next =
                repository.findById(id).orElseThrow();

            assertEquals(1, next.getViewCount());
            assertNotEquals(
                versionBeforeUpdate, next.getVersion());
        } finally {
            repository.findById(id).ifPresent(
                repository::delete
            );
        }
    }
}
~~~

### 7.1. What Does `@ServiceConnection` Do?

Spring Boot inspects `CouchbaseContainer` and supplies connection details to auto-configured Couchbase beans, avoiding hardcoded mapped ports, usernames, or passwords. `@ServiceConnection` requires `spring-boot-testcontainers`; on older Spring Boot versions lacking it, use `@DynamicPropertySource` per documentation.

### 7.2. Container Lifecycle

- A `static @Container` field starts **once per test class**, not per test method.
- Omit `static` if each method needs a clean container, at the cost of much slower startup.
- `@Testcontainers(disabledWithoutDocker=true)` skips when Docker is absent, which must never be reported as a CI database verification pass.
- Do not enable parallel test method execution on a shared container without isolated state and cleanup: Testcontainers Jupiter extension is primarily verified for sequential execution.
- Do not enable container reuse by default on CI: risk of state leakage across runs.

### 7.3. One Project-Specific API Detail to Check

In some Spring Data versions, `save` may mutate the passed entity's CAS in place or return a new instance with the fresh CAS. When relying on the returned entity:

~~~java
BenchOrder saved = repository.save(loaded);
BenchOrder reloaded = repository.findById(id).orElseThrow();
assertEquals(saved.getViewCount(), reloaded.getViewCount());
~~~

**Never assume** `loaded.version` stays unchanged after `save`, since mutation may update the instance. When testing stale CAS, record the old token **before** mutation and test a separate writer instance carrying that token rather than relying on an object the framework might mutate.

## 8. Testing Real Optimistic Locking, Not Just Calling `save` Twice

Place the following `@Test` method **inside `CouchbaseRepositoryIT` in section 7**, not as a standalone top-level method.

~~~java
@Test
void staleWriterMustNotOverwriteLatest() {
    String id = "it::cas::" + UUID.randomUUID();
    repository.save(new BenchOrder(
        id, "LAB", "CREATED", 0, "padding"
    ));

    try {
        BenchOrder writerA =
            repository.findById(id).orElseThrow();
        BenchOrder writerB =
            repository.findById(id).orElseThrow();

        // Two distinct entity instances sharing the same old CAS.
        writerA.setViewCount(1);
        repository.save(writerA);

        writerB.setViewCount(1);
        assertThrows(
            org.springframework.dao.OptimisticLockingFailureException.class,
            () -> repository.save(writerB)
        );

        assertEquals(
            1,
            repository.findById(id)
                .orElseThrow().getViewCount()
        );
    } finally {
        repository.findById(id).ifPresent(repository::delete);
    }
}
~~~

If your Spring Data/SDK version translates CAS mismatch into another exception class, inspect the `cause` chain in integration tests and adjust the assertion for your release. **Never** bypass CAS errors with `upsert` to make tests pass—that defeats lost-update prevention.

### 8.1. Why Haven't We Measured Load Yet?

These two tests verify mapping, KV operations, CAS, and container bootstrap. They lack warm-up, distributions, concurrency levels, and sufficient samples for p95/p99. Name functional tests `IT` rather than "PerformanceBenchmark."

## 9. Provisioning a Dedicated Scope/Collection: Config Extension

Once the default-collection baseline works, you can extend:

~~~java
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.manager.collection.CollectionManager;

Bucket bucket = cluster.bucket("bench_lab");
bucket.waitUntilReady(Duration.ofSeconds(90));

CollectionManager manager = bucket.collections();
manager.createScope("sales");
manager.createCollection("sales", "orders");
~~~

Run this **only once** during setup when the keyspace does not exist. Re-running can throw `ScopeExistsException`/`CollectionExistsException`, so handle setup idempotently per your API/version. Wait for the collection manifest to propagate to the SDK before seeding; an immediate `CollectionNotFound` after DDL is not always a Repository bug.

Mapping for an **alternative entity**:

~~~java
@Document
@Scope("sales")
@Collection("orders")
class BenchOrder {
    // Fields as in section 6; use only once custom keyspace is ready.
}
~~~

**Never declare two identically named classes in the project.** When using a custom keyspace, route all direct SDK calls to `bucket.scope("sales").collection("orders")` and verify real config. Never assume Query Service indexes appear automatically from a bucket name.

## 10. Locking Down the Access Profile Before Collecting Results

| Characteristic | Exercise Baseline | Why Fix This Value? |
|---|---|---|
| Operation mix | 90% GET, 10% CAS update | Avoids comparing mismatched profiles |
| Seed records | 1,000 | Keyspace size |
| Key prefix | `bench::order::` | Avoids colliding with other tests |
| Hot records | 10 | Focused contention |
| Hot traffic share | 70% | Non-uniform skew |
| Cold records | 990 | Produces skewed distribution |
| Concurrency | 1/4/8/16 workers | Throughput–latency curve |
| Operations/worker | 400 | Total ops scale with concurrency |
| Payload body | 256-char `padding` | Keeps serialization uniform |
| CAS retries | 0 in baseline | Measures conflicts instead of masking them |
| Warm-up | Outside measured window | Excludes JIT/bootstrap |
| Time source | `System.nanoTime()` | Measures elapsed time within one JVM |
| Dataset reuse | Reset state before each run | Keeps starting states equivalent |
| Docker image | Pin tag/digest | Reduces Server version variance |
| Environment | Stable JVM/CPU/RAM/disk | Reduces measurement noise |

### 10.1. Assumptions to State Explicitly

- Records are seeded prior to every measurement.
- `GET` by ID uses `repository.findById(id)`, not SQL++.
- Each write runs `findById` + counter increment + `repository.save` with CAS.
- GET/UPDATE ratios count **logical operations dispatched**, not exact server-observed packet ratios.
- Hot keys are sampled probabilistically; any finite run may drift a few percent from 70%.
- Each worker uses a deterministic seed, yet **thread interleaving is non-deterministic**, so CAS conflict rates still vary.
- Load driver and Couchbase container share one host; CPU contention affects measurements.

## 11. Seeding Data Outside the Benchmark Window

A helper populating 1,000 documents:

~~~java
package com.example.cbbench;

import java.util.Locale;
import org.springframework.stereotype.Component;

@Component
public class BenchSeed {
    public static final int RECORDS = 1_000;
    public static final int HOT_KEYS = 10;

    private final BenchOrderRepository repository;

    public BenchSeed(BenchOrderRepository repository) {
        this.repository = repository;
    }

    public static String key(int index) {
        if (index < 0 || index >= RECORDS) {
            throw new IllegalArgumentException("Bad index: " + index);
        }
        return "bench::order::" +
            String.format(Locale.ROOT, "%04d", index);
    }

    public void resetAndSeed() {
        String padding = "X".repeat(256);

        // Lesson uses fake data; never seed real PII.
        for (int i = 0; i < RECORDS; i++) {
            String id = key(i);
            // Reset state for the next run.
            // Lab uses upsert/replace during SETUP;
            // NEVER include this in benchmark latency.
            var value = new BenchOrder(
                id, "LAB", "CREATED", 0, padding
            );
            // To reset cleanly with @Version, delete existing
            // test key and re-insert during SETUP.
            repository.findById(id).ifPresent(repository::delete);
            repository.save(value);
        }
    }
}
~~~

### 11.1. Why Must Seeding Be Excluded from GET Throughput?

Seeding has completely different characteristics: inserts/deletes, cold caches, bucket memory allocation, and index updates (if any). Including it in the measured window corrupts GET throughput and misrepresents the profile.

### 11.2. Never Clean Up the Whole Bucket Indiscriminately

`repository.deleteAll()` may execute SQL++ requiring an index and is dangerous if pointed at the wrong bucket. The helper deletes strictly **1,000 keys under a known test prefix** inside a **Testcontainers-owned container**. Never copy this helper into a production service or run it on a shared bucket.

### 11.3. `@Version` in Seeding and Conflicts

The helper creates a fresh entity after deletion with `version=null`. During measurement, updates mutate freshly loaded entities carrying valid `@Version` tokens. When `save` encounters a stale snapshot, record the conflict rather than hiding it with unconditional `upsert`.

## 12. Defining the Load Driver: Measuring Logical Operations Accurately

Write a lightweight driver in `src/test/java` without pulling in a heavy benchmark framework for this lesson. The driver will:

1. Spawn a fixed pool of worker threads.
2. Wait until all workers are ready, then release a shared `CountDownLatch`.
3. Have each worker execute a fixed number of logical operations.
4. Pick `GET` vs. `UPDATE` with 90/10 probability using `SplittableRandom`.
5. Pick hot vs. cold keys with 70/30 probability using a **fixed seed**.
6. Call the Spring-injected Repository directly.
7. Measure elapsed time with `System.nanoTime()`.
8. Classify `SUCCESS`, `CAS_CONFLICT`, and `ERROR`.
9. Collect latency samples into a **per-worker list** to avoid shared lock contention on the hot path.
10. Stop the overall timer once all futures finish and print the report **after the measured window**.

### 12.1. Profile and Sample Records

~~~java
package com.example.cbbench;

import java.util.List;

public record AccessProfile(
        int workers,
        int operationsPerWorker,
        int readPercent,
        int hotPercent,
        long seed
) {
    public AccessProfile {
        if (workers <= 0 || operationsPerWorker <= 0) {
            throw new IllegalArgumentException(
                "Workers/operations must be positive");
        }
        if (readPercent < 0 || readPercent > 100
                || hotPercent < 0 || hotPercent > 100) {
            throw new IllegalArgumentException(
                "Percent must be between 0 and 100");
        }
    }

    public enum Kind { GET, CAS_UPDATE }
    public enum Outcome { SUCCESS, CAS_CONFLICT, ERROR }

    public record Sample(
        Kind kind,
        Outcome outcome,
        long latencyNanos
    ) {}

    public record Report(
        AccessProfile profile,
        long wallNanos,
        List<Sample> samples
    ) {}
}
~~~

`readPercent=90` and `hotPercent=70` are **sampling probabilities**. Actual GET and hot-key counts across 400 operations/worker will vary slightly; always report **observed** counts rather than claiming an exact 90.000%.

### 12.2. Sampling Hot Keys Correctly

~~~java
private static String sampleKey(
        java.util.SplittableRandom random,
        int hotPercent) {

    // 70% of operations to 10 / 1000 keys.
    boolean hot = random.nextInt(100) < hotPercent;

    int index = hot
        ? random.nextInt(BenchSeed.HOT_KEYS)
        : BenchSeed.HOT_KEYS +
            random.nextInt(
                BenchSeed.RECORDS - BenchSeed.HOT_KEYS);

    return BenchSeed.key(index);
}
~~~

Never instantiate `new Random()` per request because default seeds vary and add overhead. Per-worker `SplittableRandom` produces reproducible key sequences across runs with the same config (though thread execution interleaving still depends on the OS scheduler).

## 13. `AccessPatternRunner`: Running the Closed-Loop Profile

Primary runner implementation:

~~~java
package com.example.cbbench;

import java.util.ArrayList;
import java.util.List;
import java.util.SplittableRandom;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import com.couchbase.client.core.error.CasMismatchException;
import org.springframework.dao.OptimisticLockingFailureException;

import static com.example.cbbench.AccessProfile.Kind;
import static com.example.cbbench.AccessProfile.Outcome;
import static com.example.cbbench.AccessProfile.Report;
import static com.example.cbbench.AccessProfile.Sample;

public final class AccessPatternRunner {
    private final BenchOrderRepository repository;

    public AccessPatternRunner(BenchOrderRepository repository) {
        this.repository = repository;
    }

    public Report run(AccessProfile profile) throws Exception {
        ExecutorService pool =
            Executors.newFixedThreadPool(profile.workers());

        CountDownLatch ready =
            new CountDownLatch(profile.workers());
        CountDownLatch start = new CountDownLatch(1);
        List<Future<List<Sample>>> futures =
            new ArrayList<>();

        try {
            for (int worker = 0; worker < profile.workers();
                    worker++) {
                final int workerIndex = worker;

                Callable<List<Sample>> task = () -> {
                    SplittableRandom random =
                        new SplittableRandom(
                            profile.seed() +
                            0x9E3779B97F4A7C15L * workerIndex);

                    List<Sample> samples =
                        new ArrayList<>(
                            profile.operationsPerWorker());

                    ready.countDown();
                    start.await();

                    for (int i = 0;
                            i < profile.operationsPerWorker();
                            i++) {
                        Kind kind =
                            random.nextInt(100) < profile.readPercent()
                                ? Kind.GET : Kind.CAS_UPDATE;

                        String id = sampleKey(
                            random, profile.hotPercent());

                        long begin = System.nanoTime();
                        Outcome outcome = Outcome.ERROR;

                        try {
                            if (kind == Kind.GET) {
                                repository.findById(id)
                                    .orElseThrow();
                            } else {
                                BenchOrder doc =
                                    repository.findById(id)
                                        .orElseThrow();
                                doc.setViewCount(
                                    doc.getViewCount() + 1);

                                // @Version CAS: a stale
                                // writer will be rejected.
                                repository.save(doc);
                            }
                            outcome = Outcome.SUCCESS;
                        } catch (
                            OptimisticLockingFailureException
                            | CasMismatchException conflict
                        ) {
                            outcome = Outcome.CAS_CONFLICT;
                        } catch (RuntimeException failure) {
                            // This demo groups other errors together.
                            // Production tests should track exception types/counts
                            // in a bounded collector.
                            outcome = Outcome.ERROR;
                        } finally {
                            samples.add(new Sample(
                                kind,
                                outcome,
                                System.nanoTime() - begin));
                        }
                    }
                    return samples;
                };
                futures.add(pool.submit(task));
            }

            ready.await();
            long wallStart = System.nanoTime();
            start.countDown();

            List<Sample> merged = new ArrayList<>();
            for (Future<List<Sample>> future : futures) {
                merged.addAll(future.get());
            }

            long elapsed = System.nanoTime() - wallStart;

            return new Report(profile, elapsed, merged);
        } finally {
            pool.shutdownNow();
            // Prevent thread leaks when tests fail.
            pool.awaitTermination(15, TimeUnit.SECONDS);
        }
    }

    private static String sampleKey(
            SplittableRandom random, int hotPercent) {
        boolean hot = random.nextInt(100) < hotPercent;

        int index = hot
            ? random.nextInt(BenchSeed.HOT_KEYS)
            : BenchSeed.HOT_KEYS
                + random.nextInt(
                    BenchSeed.RECORDS - BenchSeed.HOT_KEYS);

        return BenchSeed.key(index);
    }
}
~~~

### 13.1. What Is Measured and What Is Not?

`nanoTime()` measures from immediately before the Repository operation until success or error. This covers Spring Data conversion, SDK networking, Data Service, and the read/replace steps for an update. It **excludes** HTTP/gateway, REST controller serialization, and request queue wait time outside the executor.

A `CAS_UPDATE` actually involves **two KV round trips**; therefore, UPDATE p99 cannot be directly compared to GET p99 as equivalent single commands. Each latency is **end-to-end logical operation latency**, not per-request KV socket latency.

### 13.2. Why Is the Driver Closed-Loop?

Each thread **waits for the current operation's result before sending the next**, so outstanding requests never exceed the worker count. When the cluster slows down, the arrival rate drops with latency. This suits small-scale lab exploration of concurrency–throughput relationships, but risks **coordinated omission** if used to promise SLOs at a fixed user arrival rate.

To simulate 500 requests/s independently of latency, you need an **open-loop/rate-controlled generator** with queueing, max in-flight limits, and tracking for drops/timeouts; never change one variable and assume equivalent results.

### 13.3. Exceptions Must Not Drop Out of Measured Samples

`Sample` is recorded in `finally` even when an operation fails. Dropping all timeouts/CAS conflicts from the histogram can make success p99 look better right as the system degrades. Reports require percentiles across **all attempts** alongside outcome ratios.

In this demo, all non-CAS `RuntimeException` failures are grouped into `ERROR` to keep code concise. In real practice, expand this to per-exception-class counts (`DocumentNotFound`, `UnambiguousTimeout`, `AmbiguousTimeout`, durability errors, connection errors) using bounded counters; avoid logging full stack traces for thousands of requests.

### 13.4. Why Does `Future.get()` Have No Timeout in This Abbreviated Version?

The driver relies on SDK-level timeouts. If a worker blocks due to a harness bug or non-SDK dependency, `Future.get()` may wait a long time. In a serious suite, add an **overall deadline** or `Future.get(timeout, unit)`, cancel remaining tasks, and emit a partial report. Never treat partial results as full sample coverage for the profile.

## 14. Computing Meaningful Throughput and Percentiles

Percentiles must be computed from **the latency samples of the measured group itself**, not by averaging each thread's p99. A simple lab approach collects them into a `long[]` and sorts it.

~~~java
package com.example.cbbench;

import java.util.Locale;

import static com.example.cbbench.AccessProfile.Kind;
import static com.example.cbbench.AccessProfile.Outcome;
import static com.example.cbbench.AccessProfile.Report;

public final class ReportPrinter {
    private ReportPrinter() {}

    public static void print(Report report) {
        var samples = report.samples();
        long get = samples.stream()
            .filter(s -> s.kind() == Kind.GET).count();
        long writes = samples.size() - get;
        long successes = samples.stream()
            .filter(s -> s.outcome() == Outcome.SUCCESS).count();
        long conflicts = samples.stream()
            .filter(s -> s.outcome() == Outcome.CAS_CONFLICT).count();
        long errors = samples.stream()
            .filter(s -> s.outcome() == Outcome.ERROR).count();

        double seconds =
            report.wallNanos() / 1_000_000_000.0;

        System.out.printf(Locale.ROOT,
            "threads=%d ops=%d seconds=%.3f "
              + "throughput=%.1fops/s GET=%d UPDATE=%d "
              + "success=%d casConflict=%d error=%d%n",
            report.profile().workers(),
            samples.size(),
            seconds,
            seconds == 0 ? 0 : samples.size() / seconds,
            get, writes, successes, conflicts, errors
        );

        printLatencies("GET", report, Kind.GET);
        printLatencies("CAS_UPDATE", report, Kind.CAS_UPDATE);
    }

    private static void printLatencies(
            String name, Report report, Kind kind) {
        long[] all = report.samples().stream()
            .filter(s -> s.kind() == kind)
            .mapToLong(s -> s.latencyNanos())
            .sorted().toArray();

        long[] successOnly = report.samples().stream()
            .filter(s -> s.kind() == kind)
            .filter(s -> s.outcome() == Outcome.SUCCESS)
            .mapToLong(s -> s.latencyNanos())
            .sorted().toArray();

        printRow(name + "-all-attempts", all);
        printRow(name + "-success-only", successOnly);
    }

    private static void printRow(String label, long[] ns) {
        if (ns.length == 0) {
            System.out.println(label + " n=0");
            return;
        }
        System.out.printf(Locale.ROOT,
            "%s n=%d p50=%.2fms p95=%.2fms "
              + "p99=%.2fms max=%.2fms%n",
            label, ns.length,
            millis(nearestRank(ns, 0.50)),
            millis(nearestRank(ns, 0.95)),
            millis(nearestRank(ns, 0.99)),
            millis(ns[ns.length - 1])
        );
    }

    // Accepts a sorted array; computes nearest-rank percentile.
    private static long nearestRank(long[] sorted, double p) {
        int index = Math.max(0,
            (int) Math.ceil(p * sorted.length) - 1);
        return sorted[index];
    }

    private static double millis(long nanoseconds) {
        return nanoseconds / 1_000_000.0;
    }
}
~~~

### 14.1. Nearest-Rank Is One Convention, Not the "Only p99"

Other tools use interpolation, HDR histograms, t-digest, or alternative quantile estimators. When comparing tables of numbers, **use the same estimator**; for small sample counts, p99 has high variance. Production histograms typically use HdrHistogram or Micrometer + appropriate tracing/metrics to minimize overhead and capture distributions accurately.

### 14.2. Why Print Both "all attempts" and "success only"?

- **All attempts:** reflects the latency callers endure, including conflicts and errors.
- **Success only:** shows how long successfully completed operations take.
- **Conflict/error counts:** show how much business work failed to complete as intended.

If raising worker count causes 30% of updates to hit CAS conflicts, you cannot boast about higher total throughput while ignoring rejected business operations.

### 14.3. Total Throughput Is Not Success Throughput

`samples.size()/seconds` measures **attempt throughput**. A second metric you must calculate is:

~~~text
successful logical ops per second = successes / elapsedSeconds

conflict rate = conflicts / attempted CAS updates
error rate = errors / all logical attempts
~~~

A profile yielding 10,000 attempts/s with 5,000 errors/s cannot call itself 10,000 successful operations/s.

## 15. Runbook for Running Opt-In Micro-Load on Testcontainers

Create a **separate** test class from the smoke test, running only when the `RUN_CB_BENCH=true` flag is enabled. Ensure sufficient CPU/RAM and avoid running other tests in parallel against the same container.

~~~java
package com.example.cbbench;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.test.context.ActiveProfiles;
import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest(properties = {
    "spring.data.couchbase.bucket-name=bench_lab"
})
@ActiveProfiles("test")
@Testcontainers(disabledWithoutDocker = true)
@EnabledIfEnvironmentVariable(
    named = "RUN_CB_BENCH",
    matches = "true"
)
class AccessPatternLoadIT {

    @Container
    @ServiceConnection
    static final CouchbaseContainer couchbase =
        new CouchbaseContainer(DockerImageName.parse(
            "couchbase/server:7.6.6"))
            .withBucket(new BucketDefinition("bench_lab"));

    @Autowired BenchOrderRepository repository;
    @Autowired BenchSeed seed;

    @Test
    void readHeavyHotKeyProfile() throws Exception {
        var runner = new AccessPatternRunner(repository);

        for (int threads : new int[] {1, 4, 8, 16}) {
            // PREPARE window, outside latency measurement.
            seed.resetAndSeed();

            // Small warm-up; samples are not recorded as results.
            runner.run(new AccessProfile(
                threads, 100, 90, 70, 20261125L));

            // Clear side effects of warm-up writes; reset outside measurement.
            seed.resetAndSeed();

            AccessProfile profile = new AccessProfile(
                threads, 400, 90, 70, 20261125L
            );

            var report = runner.run(profile);
            ReportPrinter.print(report);

            assertEquals(
                threads * 400, report.samples().size());

            // Verify data still has a valid structure.
            // This runs AFTER the measured window.
            assertEquals(
                "CREATED",
                repository.findById(BenchSeed.key(0))
                    .orElseThrow().getState()
            );
        }
    }
}
~~~

### 15.1. Why Must `RUN_CB_BENCH` Be Opt-In?

A micro-load test should not execute automatically every time a developer runs `mvn test` in general CI; it consumes heavy resources and yields unstable numbers on busy hosts. Use a Maven/Failsafe profile/tag or environment flag to isolate it from the functional suite. Depending on your build setup, `*IT` classes may be executed by Maven Failsafe instead of Surefire; configure execution explicitly.

### 15.2. Why Seed Before Each Concurrency Level?

If C1 incremented `viewCount` on hot keys and C4 ran immediately without resetting, conflict/serialization load would start from a different data state. Resetting keeps `viewCount=0` and the key set identical before every run. Note that resetting also warms the cache; document this and apply consistent warm-up.

### 15.3. Higher Concurrency Means More Total Operations

With `operationsPerWorker=400`, C1 runs 400 operations while C16 runs 6,400. Measurement durations and p99 stability differ accordingly. This design suits demonstrating operations and initial trends; for serious performance reporting, switch to **fixed-duration measurement**, time-based warm-up, minimum sample counts per category, and multiple repetitions.

### 15.4. Code Alone Does Not Mean the Benchmark Ran Automatically

`AccessPatternLoadIT` is instructional material; STEP 4 did not run Docker, Maven, Testcontainers, or a real benchmark. Learners obtain actual numbers only after running on an authorized environment, saving logs, and verifying setup.

## 16. Verifying Counter Correctness After Measurement

Even though benchmarks focus on latency, **data correctness** still requires verification. In a baseline without CAS conflict retries, each successful update increments `viewCount` by exactly one. With an isolated dataset and no other writers, the expected invariant is:

~~~text
Sum(viewCount of 1,000 documents)
    == number of SUCCESS CAS_UPDATE operations
~~~

A verification helper executed outside the measurement window:

~~~java
long storedViews = 0;
for (int i = 0; i < BenchSeed.RECORDS; i++) {
    BenchOrder doc = repository
        .findById(BenchSeed.key(i)).orElseThrow();
    assertEquals("CREATED", doc.getState());
    storedViews += doc.getViewCount();
}

long successfulWrites = report.samples().stream()
    .filter(s -> s.kind()
        == AccessProfile.Kind.CAS_UPDATE)
    .filter(s -> s.outcome()
        == AccessProfile.Outcome.SUCCESS)
    .count();

assertEquals(successfulWrites, storedViews);
~~~

### 16.1. When the Invariant Does Not Hold

- Were other updates outside the driver touching the collection?
- Did seeding finish before opening the measurement gate?
- Was an ambiguous error counted as `ERROR` even though the server committed it?
- SDK timeouts/pending mutations can leave outcomes indeterminate; reconcile before asserting strictly.
- Was `viewCount` overwritten by an unconditional upsert without CAS?
- Did cleanup/TTL/expiry touch data mid-measurement?

In a healthy single-node lab without timeouts, the invariant should generally hold. If ambiguous outcomes occur, do not conclude a lost update solely from a count mismatch.

### 16.2. A CAS Conflict Is Not a "Silently Dropped Success"

A stale-CAS update is intentionally rejected to protect newer data. If business rules require *every view to increment the counter*, the application must perform bounded retries or use an appropriate sub-document counter/atomic increment. That constitutes a **different workload** with different latency and contention characteristics.

## 17. Sample Results Report Table

Do not invent fake numbers as if a benchmark were run. When executing for real, record a table:

| Run | Concurrency | Attempts | Actual GET / UPDATE | Success | CAS conflict | Other error | Attempt throughput | p50 GET | p95 GET | p99 GET | p99 UPDATE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| R1 | 1 | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |
| R2 | 4 | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |
| R3 | 8 | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |
| R4 | 16 | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |

**Include environment metadata:** image digest/tag, Testcontainers + Spring Boot/Java SDK versions, JDK/JVM flags, host CPU/RAM/Docker quota, repetition count, warm-up duration, seed, document size, test timestamp, current system load, and error classification.

### 17.1. Choosing Values to Evaluate

- `p99 GET` if the API has a read SLO.
- `p99 UPDATE` to track optimistic update costs.
- `successful operations/s` to measure real completed business work.
- `CAS conflict rate` to assess hot-key contention.
- `timeout/errors` to track stability.
- `CPU/GC/network/disk utilization` to explain bottlenecks.

A single line reading "throughput = 4,000 ops/s" says too little without error rates, workload definition, and configuration.

## 18. Warm-Up, Cold Cache, and Experiment Ordering

~~~mermaid
flowchart LR
    Init["START CONTAINER"]
    Ready["WAIT KV READY"]
    Seed["SEED 1000 DOCS"]
    Warm["WARM-UP (excluded)"]
    Reset["RESET VIEW COUNTS"]
    Measure["MEASURED RUN"]
    Validate["VALIDATE DATA"]
    Export["EXPORT REPORT"]
    Init --> Ready --> Seed --> Warm --> Reset --> Measure --> Validate --> Export
~~~

### 18.1. What Does Warm-Up Do?

- Allows JVM JIT to compile hot code paths.
- Exercises SDK connections, routers, and serializers ahead of measurement.
- Lets server caches/pages warm up.
- Initializes driver threads and data structures.

A brief 100-operation/worker warm-up is only **illustrative** and cannot guarantee steady JIT/GC behavior. Serious performance suites need time-based warm-up, steady-state monitoring, and multiple repetitions.

### 18.2. Cold-Start vs. Steady-State Are Two Different Tests

If you want the latency of **the very first request after deploy**, measure cold-start separately with startup included, and never fold that figure into steady-state p99. Here, **startup is excluded from the measured window** to measure behavior after the cluster and SDK are ready.

### 18.3. Execution Order Can Introduce Bias

C1 always runs before C16; hardware, JIT, disk cache, and heap can warm up over time. For rigorous comparisons:

1. Run several repetitions in alternating or randomized order.
2. Control or record host thermals/system load.
3. Report medians/variance across runs rather than a single p99.
4. Separate outliers only with justification and report failed samples too; never cherry-pick or delete arbitrarily.
5. At minimum keep data size, mix, seed, and deadlines identical.

## 19. Closed-Loop vs. Open-Loop: Reading Charts Correctly

~~~mermaid
flowchart TD
    Goal{"Performance question?"}
    Closed["Concurrency fixed<br/>Workers wait for response before sending next"]
    Open["Arrival-rate fixed<br/>Requests arrive independently of response"]
    A["Explore throughput-latency<br/>as concurrency scales"]
    B["Validate latency SLO<br/>at offered load X req/s"]
    Goal -->|"Concurrency scaling"| Closed --> A
    Goal -->|"Time-based arrival load"| Open --> B
~~~

Closed-loop exposes how latency, throughput, and conflicts shift as workers scale from C1 → C16. However, when the DB slows down, threads send **fewer requests**, throttling the load source automatically. This can mask overload compared to real arrival rates.

Open-loop requires:

- Fixed request schedules or defined arrival distributions.
- Bounded outstanding requests/queues to prevent memory exhaustion.
- Recording dropped requests, timeouts, and queue delay—not just completed requests.
- Reporting offered vs. achieved throughput.
- Separating HTTP end-to-end latency from backend timings.

You can use Gatling/k6/JMeter for realistic HTTP load or a properly paced driver; **never** claim a simple `for` loop fires an exact `X req/s`.

## 20. Three Comparison Runs to Understand Hot-Key Contention

Do not change all variables simultaneously. Keep the same entity, container, document size, workers, operations, and most code; vary **one dimension of the profile**:

| Scenario | GET / UPDATE | Hot traffic | What to learn |
|---|---|---|---|
| **A — Read-only uniform** | 100 / 0 | 1% or uniform distribution | Baseline KV GET latency and throughput |
| **B — Mixed uniform** | 90 / 10 | 1% to 1% of keys, or uniform across all keys | Cost of CAS updates under low contention |
| **C — Mixed hot** | 90 / 10 | **70% to 1% of keys** | Hot-key conflicts and tail latency |

In the written code, `hotPercent=70` means 70% of requests choose randomly across 10 hot keys—**not 70% of traffic on a single key**. To produce a truly uniform distribution over 1,000 keys, use a dedicated uniform sampler; setting `hotPercent=1` is not strictly uniform because it adds an extra 1% baseline-shifted probability onto the 1% hot keys.

### 20.1. A Clear Uniform Sampler

~~~java
// Used only for alternative scenario A/B.
private static String uniformKey(
        java.util.SplittableRandom rng) {
    return BenchSeed.key(
        rng.nextInt(BenchSeed.RECORDS));
}
~~~

**Comparing A with B** shows how adding writes affects latency/throughput, though it also changes the packet mix. **Comparing B with C** better isolates the effect of a skewed distribution, provided both workloads share the same read/write ratio and environment.

### 20.2. Should You Keep the Same Random Seed?

Keeping a fixed seed removes one source of variance. Still, when the sampler changes, the key sequence differs and thread interleaving remains non-deterministic. For complete trace control, you can **pre-generate the list of logical operations with keys** before the measured window and replay it. That is the next level beyond this lesson.

### 20.3. Why Can High CAS Conflicts Be Normal?

If 10% of operations are read+replace and many writes target the same 10 hot keys, two workers can read the same CAS and one writer loses. This is the expected outcome of optimistic locking, **not necessarily Data-node overload**. Track conflict rates alongside timeout/error rates instead of calling every exception a database outage.

## 21. Spring Data Repository, Template, and SDK: Measure One Thing at a Time

The primary pattern uses `CouchbaseRepository`. Within the Spring Data Couchbase module, you can build two comparison tests using the same keyspace and ratio:

### 21.1. Spring Data Template — GET by ID Operation

~~~java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

// Template is auto-configured by Spring Boot.
BenchOrder order = template
    .findById(BenchOrder.class)
    .one(BenchSeed.key(42));
~~~

Update with CAS via entity metadata:

~~~java
BenchOrder order = template
    .findById(BenchOrder.class)
    .one(BenchSeed.key(42));

order.setViewCount(order.getViewCount() + 1);

BenchOrder saved = template
    .replaceById(BenchOrder.class)
    .one(order);
~~~

With `@Version`, verify Template's CAS translation for your release, and do not use `upsertById` to "reduce conflicts." Template supports per-operation expiry/durability overrides; keep options equivalent to Repository when comparing the same workload.

### 21.2. Direct Java SDK — Pure KV Operations

~~~java
import com.couchbase.client.java.Collection;

Collection collection = cluster.bucket("bench_lab")
    .defaultCollection();

var content = collection.get(BenchSeed.key(42))
    .contentAsObject();
~~~

This path measures SDK KV + JSON decoding, **not** Spring Data mapping/entity conversion. Never rely on a p95 difference alone to label Repository "slow" or Template "better" when the benchmark paths return different types.

### 21.3. Conditions Required for a Fair Comparison

| Property | Repository | Template | Direct SDK |
|---|---|---|---|
| Keyspace | Same `bench_lab` | Same | Same |
| KV GET ID | `findById` | `findById(...).one` | `get(id)` |
| Decode | Entity converter | Entity converter | JSON or POJO serializer |
| Update | `save` with `@Version` | `replaceById` with CAS | `replaceOptions().cas(...)` |
| Durability | Default / entity policy | Overridable | Per operation |
| TTL | Entity metadata | Fluent overrides | `expiry/preserveExpiry` |
| Error mapping | Spring Data exceptions | Spring Data exceptions | SDK exceptions |

Never mix latencies of JSON-only SDK GETs and entity-mapping Repository calls in the same p99 if your goal is measuring the same semantic operation.

## 22. SQL++/GSI Is a Different Profile, Not KV GET

If the product needs a screen showing "CREATED orders for tenant LAB," you can add a query:

~~~sql
CREATE INDEX ix_bench_tenant_state
ON `bench_lab`.`_default`.`_default`(tenantId, state);
~~~

Alternative Spring Data Repository example:

~~~java
import java.util.List;
import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.repository.ScanConsistency;

// Add to BenchOrderRepository when an SQL++ lab is needed.
@ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
List<BenchOrder> findByTenantIdAndState(
    String tenantId, String state);
~~~

### 22.1. Why Exclude Queries from the Initial 90/10 Profile?

Query Service, Index Service, GSI update lag, scan consistency, and result size are completely different variables from KV GET by ID. Changing 50% of GETs to SQL++ while still calling it a "90/10 KV profile" invalidates the report definition.

When a query profile is needed, specify:

~~~text
Scenario Q:
  80% KV get by ID
  10% SQL++ findByTenantIdAndState
  10% CAS update
  Query consistency: REQUEST_PLUS
  Result size: bounded / pagination
  GSI: ix_bench_tenant_state online
~~~

**Run Scenario Q only when Index/Query services are enabled in `CouchbaseContainer`**; `withBucket` and `KV ready` do not prove Query/Index are ready. Testcontainers provides options to enable services depending on edition/image and version docs, so provision/enable them properly in a dedicated fixture and wait for the index to come online.

### 22.2. SQL++ Consistency Changes Latency

`QueryScanConsistency.NOT_BOUNDED` uses current index state and may miss very recent writes. `REQUEST_PLUS` waits for the index to catch up to the query timestamp and can increase latency during DCP backlogs.

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;

var result = cluster.query(
    "SELECT META(o).id AS id, o.tenantId, o.state "
  + "FROM `bench_lab`.`_default`.`_default` AS o "
  + "WHERE o.tenantId = $tenant AND o.state = $state "
  + "LIMIT 20",
    queryOptions()
      .parameters(
          com.couchbase.client.java.json.JsonObject.create()
              .put("tenant", "LAB")
              .put("state", "CREATED"))
      .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
);
~~~

SQL++ statements in Java need real backticks around the keyspace, not Markdown formatting characters. Check the code block carefully when copying into an IDE. Never conclude a KV write was lost simply because an SQL++ query has not seen the order yet.

### 22.3. Indexes Must Be Provisioned Outside the Measured Window

`CREATE INDEX` DDL and index builds consume substantial time, CPU, and disk. Create indexes during setup, wait for `ONLINE`, warm up queries, and only then start measurement. Index builds overlapping the measurement window prevent p99 from reflecting query steady state.

## 23. Durability: Do Not Use a Single Container to Test HA

A `CouchbaseContainer` is typically **one Data node**, and test buckets often have zero replicas. That works well for testing CRUD, CAS, TTL, and lightweight harnesses; it does not validate HA.

| Want to test | Minimum condition | Must not infer from one container |
|---|---|---|
| `DurabilityLevel.NONE` | Explicitly recorded default/bucket policy | Data guaranteed to survive node loss |
| `DurabilityLevel.MAJORITY` | Eligible topology, majority defined | A surviving node when the host dies |
| `MAJORITY_AND_PERSIST_TO_ACTIVE` | Couchbase bucket with disk persistence | Multi-node replica availability |
| `PERSIST_TO_MAJORITY` | Majority of copies persisted | Region-wide DR |
| Failover/rebalance | Properly managed multi-node lab cluster | Single-node Testcontainers creating replicas automatically |

In Couchbase, majority with 0 replicas is 1/1; satisfying 1/1 majority **does not protect against losing the sole node**. Never put `DurabilityLevel.MAJORITY` in code and claim "tested surviving loss of a Data node."

### 23.1. Durability Extensions Need Independent Profiles

If using Template:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;

// Run only on a lab cluster supporting this level.
BenchOrder saved = template
    .replaceById(BenchOrder.class)
    .withDurability(DurabilityLevel.MAJORITY)
    .one(order);
~~~

Comparing against default only makes sense when recording **effective bucket minimum durability**, replica count, disk health, failover policy, and operation size. Stronger writes may raise p99; that is not proof you should lower the policy if business RPO forbids it.

### 23.2. Parameters That Must Not Change Silently

- Write durability level.
- Timeout/retry config.
- Bucket replica count.
- Storage quota/disk type.
- GSI Query/Index services.
- Payload size.
- Read preferences/consistency.
- Cache/Spring converter.
- JVM heap/GC.
- Access key distribution.

If any variable changes, mark the run as a new experiment; never group it with prior runs as "re-measured under the same conditions."

## 24. Reactive Access and Backpressure Are a Separate Experiment

Spring Data Couchbase provides `ReactiveCouchbaseRepository` and `ReactiveCouchbaseTemplate`; the Java SDK also offers reactive `Mono` APIs. A reactive read prototype:

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Mono;

interface ReactiveBenchOrderRepository
        extends ReactiveCouchbaseRepository<BenchOrder, String> {}

Mono<BenchOrder> read =
    reactiveRepository.findById(BenchSeed.key(42));
~~~

### 24.1. Never Mix `block()` on an Event Loop

If the driver already runs on a WebFlux/Netty event loop, calling a blocking Repository or `Mono.block()` can stall the event loop. To benchmark reactive flows, use `flatMap` with **bounded concurrency**, track throughput/latency per logical operation, and handle `onError`.

### 24.2. Reactive Does Not Automatically Make the KV Server Faster

Reactive helps manage client resources and many concurrent I/O-bound requests without dedicating a platform thread per request. Server-side KV, CAS conflicts, durability, and networking still apply. Comparing reactive with blocking requires matching semantics, batch sizes, concurrency, error handling, JSON converters, and memory budgets.

### 24.3. Backpressure Does Not Replace Retries/Idempotency

On an ambiguous write timeout, never blindly apply `retryWhen(Retry.max(100))` to all errors. Distinguish idempotent operations, CAS conflicts, duplicates, ambiguous outcomes, and total retry budgets. A reactive load driver can flood inflight requests very quickly if `flatMap` has unbounded concurrency.

## 25. Reading Charts: Throughput Rises While p99 Degrades

Expected pattern (illustrative, not actual measurements):

~~~text
C1  -> throughput rises with worker count
C4  -> more KV requests waiting simultaneously
C8  -> hot-key CAS conflicts may climb
C16 -> p99 may climb and throughput may saturate
~~~

There is no guarantee C16 is always faster than C8. When p99 degrades, inspect simultaneously:

- In-flight worker requests.
- Round-trip time between client and Data Service.
- CPU/GC on both the JVM app and the Couchbase container.
- Disk/IO/network and Docker resource caps.
- CAS contention across the 10 hot keys.
- SDK timeouts/retries.
- Whether another query/index workload shares the host.

### 25.1. Identifying the "Breaking Point" by SLO

If the product team defines an SLO such as GET p99 below a threshold at a target load, the breaking point is the offered load/concurrency where p99 or error rate breaches the criterion. This lesson does not invent `100ms` or `10,000 ops/s` baselines because every system differs.

### 25.2. Using Little's Law Without Misapplying It

In steady state:

~~~text
L ≈ λ × W
  L: average number of requests in the system
  λ: average throughput (ops/s)
  W: average time in the system (s)
~~~

This relationship holds for averages—it is not a formula for deriving p99 or predicting successes under errors. With closed-loop threads, in-flight requests are capped by worker count; if λ is low because W is high, adding workers may worsen queueing.

## 26. Statistical Noise and Sample Size

At concurrency 1 with `operationsPerWorker=400` and a 90/10 mix, there are only about 40 logical updates. UPDATE p99 there sits right near the **max sample**, making it highly sensitive to a single GC or IO spike. Never sign off on an SLO from that sample size.

### 26.1. When Must Sample Counts Increase?

- For meaningful p99, collect enough samples **in each operation category**, not just 100,000 GETs paired with 30 UPDATEs.
- Measure long enough to span multiple GC cycles at steady state, excluding startup and seeding.
- Repeat multiple runs on the same configuration, reporting medians, variance, and confidence bands where available.
- For high-percentile production SLO testing, use dedicated tooling and rigorous noise isolation.

### 26.2. Avoid Averaging Percentiles Incorrectly

Do not compute:

~~~text
p99_total = (p99_worker1 + p99_worker2 + ...)/workerCount
~~~

This does not yield the p99 of **all** samples. Merge compatible distributions/histograms first, then compute the global percentile. Here, sorted `long[]` arrays merge samples across all workers.

### 26.3. Do Not Probe the JVM or Container Mid-Measurement

- Avoid attaching heavy profilers during baseline benchmarks.
- Do not log every operation.
- Do not call `System.out.println` inside worker loops.
- Do not recreate Clients/Clusters per request.
- Do not modify host settings between runs.
- If you need JFR/async-profiler, label it as a separate profiling run carrying measurement overhead.

## 27. Common Testcontainers Environment Failures

| Symptom | Likely Cause | Appropriate Action |
|---|---|---|
| `Could not find a valid Docker environment` | Docker daemon stopped or missing permissions | Verify Docker runtime/CI policy |
| Very slow image pull | Large image, proxy, registry throttling | Pre-pull/cache authorized images; exclude from latency |
| Container start timeout | Insufficient RAM/CPU, slow bootstrap | Check resource limits and logs; raise startup budget reasonably |
| Boot app fails to connect | Missing `@ServiceConnection` or conflicting credentials | Check `spring-boot-testcontainers` and dependency alignment |
| `BucketNotFoundException` | Wrong `bench_lab` name or bucket not provisioned | Check `withBucket` and `spring.data.couchbase.bucket-name` |
| `CollectionNotFoundException` | Entity uses custom scope not yet created | Provision scope/collection and wait for manifest |
| `No index available` | Running SQL++ without a GSI | Create index on target keyspace and wait until online |
| `AuthenticationFailureException` | Static credentials mismatched in app | Let container supply dynamic connection details |
| `CasMismatchException` | Hot-key update contention | Measure conflicts; do not mask with upsert |
| Unusually high first-run p99 | SDK bootstrap/JIT/cold cache | Warm up and separate cold-start |
| Benchmark runs with zero samples | Test skipped or empty profile | Check opt-in flag and operation counts |
| Parallel JUnit methods collide | Shared container + shared key prefix | Run sequentially or use isolated test namespaces |
| Port collision | Hardcoded host port | Let Testcontainers assign random mapped ports |
| Test hangs indefinitely | Missing SDK/driver deadline | Add overall deadline, cancel, preserve partial diagnostics |

### 27.1. Do Not Disable Resource Cleanup to "Fix" CI Failures

Testcontainers uses cleanup mechanisms for containers and networks. Disabling Ryuk/cleanup or enabling unpoliced reuse leaves dangling containers and credentials behind, contaminating later tests. Fix Docker permissions, runner setup, and cleanup policies properly with the CI team.

### 27.2. Windows / Docker Desktop

When running Docker Desktop/WSL2 on a laptop, disk, network, and VM performance differ from real servers. Testcontainers integration tests remain valid; performance numbers should be treated solely as **local comparative evidence**. Never copy laptop p99 figures into cloud cluster capacity planning.

## 28. CI Pipeline: Running the Right Tests at the Right Stage

One way to structure a pipeline:

~~~mermaid
flowchart LR
    Unit["Unit tests<br/>always"]
    Integration["Testcontainers integration<br/>Docker-enabled CI"]
    Load["Opt-in micro-load<br/>dedicated runner"]
    Staging["Staging performance test<br/>topology near production"]
    Review["Report + SLO review"]
    Unit --> Integration --> Load --> Staging --> Review
~~~

| Stage | Condition | Primary Criteria |
|---|---|---|
| Unit | No Docker | Correct logic, fast |
| Testcontainers IT | Docker available | Mapping/CAS/Repository correctness |
| Opt-in micro-load | `RUN_CB_BENCH=true` + controlled host | Complete samples, report without crashes |
| Staging perf | Proper load driver and cluster | Latency SLOs, throughput, error budget |
| Production | Never inject ad-hoc faults/benchmarks | Live traffic metrics and alerts |

### 28.1. Do Not Turn Micro-Load Performance into a Hard CI Gate

If tests run on shared runners with fluctuating CPU, assertions like `p99 < 20ms` become uselessly flaky. CI should assert **functional invariants, zero unexpected errors, and expected sample counts**. Gate on performance thresholds only on **controlled dedicated runners** with statistical policies/tolerances.

### 28.2. Version Drift Invalidates Comparisons

If the Docker tag points to a new image, Spring Boot/SDK converters change, Testcontainers upgrades a major version, or the JDK changes, treat it as **new run metadata** rather than overwriting an old baseline. Pin tags/digests, capture `dependency:tree` outside the lesson (performed by the practitioner), and schedule security patches intentionally.

## 29. Logging and Observability: Do Not Distort the Measured Path

Logging every operation inside the benchmark driver will:

- Introduce I/O and lock contention in the app.
- Alter thread scheduling.
- Increase allocation, GC, and latency.
- Cause p99 to measure the log sink more than Couchbase.

Instead, increment counters in worker-local structures and print aggregates after the run. In production, use policy-driven sampling for metrics/tracing and attach correlation IDs for targeted debugging.

### 29.1. Minimum Metrics Table

| Metric | Unit | Meaning |
|---|---|---|
| Attempt throughput | logical ops/s | Attempts completed per second |
| Success throughput | successful ops/s | Real work successfully completed |
| GET p50/p95/p99 | ms | Logical KV read latency |
| UPDATE p50/p95/p99 | ms | Read–CAS replace, potentially 2 calls |
| CAS conflict rate | % writes | Optimistic-locking contention level |
| Other error rate | % all attempts | Infrastructure/code errors |
| Sample count | count | Statistical confidence of percentiles |
| Application CPU/GC | %/pause ms | Client overhead |
| Container CPU/memory/disk | %/bytes/IOPS | Lab Couchbase bottlenecks |
| Hot-set actual share | % all attempts | Sampler verification |
| SDK timeout/retry count | count | Latency/resilience impact |

**Every metric must belong to the same time window and run ID.** Never pair run R1's GET p99 with run R3's conflict rate and present them as a single result.

## 30. Case Study A — Testcontainers Passes, Yet Spring Data Writes to the Wrong Collection

**Scenario:** A team adds `@Scope("sales")` and `@Collection("orders")` to their entity to match production, while the container only configures `withBucket(new BucketDefinition("bench_lab"))`.

**Symptom:** Smoke tests used to pass, then after adding annotations `repository.save` fails with collection not found. A developer removes the annotations or renames the bucket arbitrarily to get green tests.

**Analysis:** Testcontainers Couchbase provides **Couchbase Server**, not automatic keyspace provisioning inferred from Spring Data annotations. Buckets, scopes, and collections are distinct resources. `@Scope`/`@Collection` require an already-provisioned collection manifest.

**Fix:**

1. Keep `_default._default` for the baseline or explicitly create `sales.orders` during setup.
2. Call `bucket.collections().createScope("sales")` and `createCollection("sales","orders")` according to supported server versions.
3. Wait for manifest/SDK routing updates before seeding.
4. Assert by reading back directly from the target collection via SDK.
5. Never create scopes/collections inside every logical operation or during the measured window.

**Takeaway:** Keyspace mismatches are setup/integration bugs, **not** latency benchmark issues.

## 31. Case Study B — p99 Rises While Rising Throughput Is Still Celebrated

**Scenario:** After scaling concurrency from 4 to 16, attempt throughput increases; meanwhile hot-key CAS conflicts surge.

**Mistake:** Reporting "the backend processes faster because attempts/s went up." `CAS_CONFLICT` attempts **produce zero business increments**, so successful throughput may actually drop below expectations.

**Analysis:**

- Count successful `CAS_UPDATE` operations separately from conflicts.
- Calculate `successful ops/s` rather than only `attempts/s`.
- Compute GET p99 and UPDATE p99 separately.
- Verify `sum(viewCount) == successful CAS updates` in a healthy, unambiguous run.
- Compare mixed-uniform vs. mixed-hot scenarios to isolate contention.
- If business rules require every increment to succeed, test atomic counters or bounded retries as **a new profile**.

**Takeaway:** Celebrating "high" throughput while ignoring correctness and failure rates lacks foundation.

## 32. Case Study C — Using Laptop Benchmarks for Production Sizing

**Scenario:** A Couchbase container and JVM run together on a Docker Desktop laptop with zero replicas, a small dataset, 256-char payloads, and 400 ops/worker. The team takes p99 from one run and concludes a single production node can handle millions of requests/day.

**Problems:**

- 1-node topology ≠ production clusters with dedicated Data/Index/Query nodes.
- Docker Desktop/WSL2 disk, networking, and VM CPU differ from cloud infrastructure.
- 1,000 documents stay almost entirely cached, failing to model a real working set.
- Lacks production TLS, auth, API gateway, and telemetry overhead.
- Workload includes hot keys, yet ratios/payloads are educational choices.
- C1 has only a few hundred samples, making update p99 unreliable.
- Does not measure failures, rebalances, backups, or recovery.

**Fix:** Use the lab as a functional baseline and code-path check. Production capacity planning requires staging topologies resembling production, realistic datasets, production-like workload traces, open-loop offered rates, repetitions, and business-approved SLOs.

**Takeaway:** Testcontainers guarantees **reproducible integration setup**, not **reproducible production performance**.

## 33. Case Study D — The Load Driver Itself Causes High p99

**Scenario:** The benchmark logs a line containing the JSON document/stack trace on every operation. JVM CPU spikes, GC runs frequently, and p99 rises while Couchbase Data node CPU remains low.

**Analysis:** Measurements cover not just Couchbase, but **driver + Spring Data + SDK + server**. Synchronous logging inside the hot loop becomes the primary bottleneck.

**Fix:**

1. Remove per-operation logging inside the measured interval.
2. Collect samples in worker-local arrays/lists and aggregate post-run.
3. Compare client CPU/GC alongside container CPU/disk/network.
4. Never recreate `Cluster`/connections per request.
5. When JFR/async-profiler is needed, run a separate profiling pass labeled with its overhead.
6. Inspect sample distributions before blaming the database for bottlenecks.

**Takeaway:** Measurement methodology matters just as much as tool choice.

## 34. Case Study E — An Index Exists, Yet `findById` Remains Slow

**Scenario:** A developer creates a GSI on `state`, expecting `repository.findById` to get faster. GET p99 barely changes.

**Explanation:** `findById` by document ID is a **KV operation** using vBucket key routing—it never consults a GSI. Secondary indexes accelerate SQL++ queries filtering on fields such as `state` or `tenantId`. Creating an index cannot cure KV GET latency caused by SDK queueing, network hops, Data node CPU, or hot-key contention.

**Fix:** Classify the actual access path; inspect operation types via metrics, tracing, and SDK logs. If using `findByTenantIdAndState`, benchmark SQL++ separately with proper index and scan consistency; never blend it with KV GET.

## 35. Recommended Test and Experiment Matrix

| Code | Scenario | Condition | Assertion / Report |
|---|---|---|---|
| T01 | Docker/Testcontainers bootstrap | Docker available | Container ready, Spring context holds Cluster |
| T02 | Bucket mapping | `bench_lab` | Repository reads/writes target bucket |
| T03 | Create/read one document | Unique test ID | Body and CAS metadata accurate |
| T04 | Update with CAS | Writer A already read | Save succeeds, `viewCount` increments |
| T05 | Stale CAS | Writers A/B share old CAS | Only one update succeeds; state intact |
| T06 | Dataset seed | 1,000 documents | No missing IDs, uniform payloads |
| T07 | No-index KV path | Default collection | `findById` runs without requiring GSI |
| T08 | Load C1 | 90/10, hot70 | Exact sample count, no crash |
| T09 | Load C4 | Unchanged profile | Latency/outcome report |
| T10 | Load C8 | Unchanged profile | Latency/outcome report |
| T11 | Load C16 | Unchanged profile | Latency/outcome report |
| T12 | All-attempts percentile | Same sample dataset | p50/p95/p99 from global distribution |
| T13 | Success-only percentile | Filter by outcome | Success p99 not misrepresented |
| T14 | Counter invariant | No other ambiguous writers | Total views == successful updates |
| T15 | Uniform vs. hot | Change only key distribution | Compare contention and latency |
| T16 | 100% GET baseline | GET only | Isolate read-only latency |
| T17 | SQL++ query | Query/Index enabled + GSI ONLINE | Query returns data, p99 measured separately |
| T18 | Query freshness | `NOT_BOUNDED`/`REQUEST_PLUS` | Do not confuse index lag with KV data loss |
| T19 | Container resource cap | Controlled resource limits | Mark as distinct scenario |
| T20 | Retry policy | Bounded retries after CAS | Successes vs. latency and retries |
| T21 | Reactive path | Reactive backend, bounded `flatMap` | Never block event loop |
| T22 | CI opt-in | `RUN_CB_BENCH` absent | Micro-load does not run unintentionally |
| T23 | Docker unavailable | No daemon | Clear skip/fail, never report true PASS |
| T24 | Cleanup | Test completes | No dangling containers outside policy |
| T25 | Production comparability | Single container only | Report clearly states not sizing/HA |

### 35.1. PASS Criteria in Functional Tests

T01–T07 must achieve **correctness**; if they fail, do not run benchmarks or try interpreting p99. Specifically, missing buckets or unexpected CAS mismatches indicate broken test setup or semantics.

### 35.2. PASS Criteria in Micro-Load Tests

T08–T16 require first and foremost:
- Exact sample counts with no mixed seed/warm-up samples.
- Classification of success/CAS/other errors.
- No masked unexpected errors.
- Counter invariant holds when no ambiguous outcomes exist.
- Reproducible metadata saved for every run.
- No arbitrary "magic" performance threshold asserted without a defined SLO.

## 36. Advanced Hands-On Exercises

### A — Defining the Profile

Rewrite a workload contract specifying GET/UPDATE ratio, dataset size, payload size, hot/cold distribution, concurrency, seed, and retry policy. Why does omitting even one of these variables render results incomparable?

### B — Testcontainers Artifact Migration

Explain the difference between `org.testcontainers:couchbase` in Testcontainers 1.x and `org.testcontainers:testcontainers-couchbase` in 2.x. Why can mixing BOM major versions cause compile or runtime errors?

### C — Dynamic Connection

Explain the roles of `@Container`, `@Testcontainers`, and `@ServiceConnection`. Without `@ServiceConnection`, which Spring properties must be supplied via `@DynamicPropertySource`?

### D — Mapping a Custom Collection

Move the entity from `_default._default` to `sales.orders`. Which resources must be provisioned, how do you wait for the manifest, and what test avoids mistaking `CollectionNotFound` for a Spring Data bug?

### E — CAS Conflict

Suppose two workers both read `counter=8` and CAS `V1`. One writer saves `9`, and the other attempts to save `9` using the stale CAS. What is the correct outcome? What happens if replace is swapped for unconditional upsert?

### F — Percentiles

Why cannot you average the p99s of four threads to obtain the system-wide p99? Use global latency samples with nearest-rank, and explain limitations when sample counts are low.

### G — Successful Throughput

A run logs 4,000 attempts, including 100 CAS conflicts and 20 errors. Express the formula for successful throughput given `elapsedSeconds`. Why does `attempts/s` not equal `successes/s`?

### H — Hot-Key Distribution

Route 70% of operations to 10 hot keys out of 1,000 keys. How does this differ from uniform access? How can CAS conflict counts shift as workers increase?

### I — Query Lag

A KV write succeeded, yet an SQL++ `NOT_BOUNDED` query does not see it yet. Is this a durability bug? Contrast KV `get` by ID with `REQUEST_PLUS` index freshness.

### J — Resource Pressure

When p99 rises on Docker Desktop while Data-node CPU stays low, list five non-database causes and how to gather evidence for each.

### K — Closed vs. Open Loop

Why can a fixed-concurrency load driver send fewer requests when the DB slows down? To test a user arrival rate of 200 req/s, how must the generator and metric collection change?

### L — Durability

A bucket has one Data node and zero replicas; a `MAJORITY` mutation achieves 1/1 majority. Can that result promise survival if the sole node is permanently lost? Why or why not?

### M — CAS Retries

Change an UPDATE from "conflict is a final outcome" to bounded retries up to twice. Redefine the logical operation and report retries/latency so the profile is not silently conflated.

### N — Reactive

Use `ReactiveCouchbaseRepository` or `ReactiveCouchbaseTemplate` to read `BenchOrder` in WebFlux. Design a `flatMap` concurrency limit without calling `block()` on the event loop, while preserving the same key distribution and workload ratio.

### O — Test Report

Write a report template including version/image digest, hardware, JVM configuration, dataset size, read/write ratio, hot set, concurrency, seed, p50/p95/p99, attempts/s, successes/s, conflict%, error%, and conclusion boundaries.

## 37. Grading Guide and Acceptance Criteria

Suggested evaluation across four categories:

| Category | Reference Weight | Must Demonstrate |
|---|---:|---|
| **Integration Correctness** | 30% | Bucket, KV CRUD, CAS, cleanup, error translation |
| **Workload Reproducibility** | 30% | Seed, key distribution, operation mix, warm-up, gate, dataset |
| **Metric Quality** | 25% | p50/p95/p99, samples, error/conflict, success throughput |
| **Awareness of Limits** | 15% | Single-node/CI noise, closed-loop, index, durability, SLO |

Weights are purely educational guidelines. Do not reward high points merely for large throughput figures; **measurement validity and accurate interpretation** matter far more.

### 37.1. Errors That Must Be Fixed Before Approval

1. Benchmarks mixing seeding, DDL, or index builds into the measured interval.
2. Substituting a Query Service result for KV GET within the same profile without stating so.
3. Failing to guard updates with CAS while claiming zero lost updates.
4. Logging inside the hot loop, turning the driver into the main bottleneck.
5. Failing to collect latency samples for failed attempts.
6. Folding CAS conflicts into successes.
7. Running all tests in parallel on a shared container/dataset without isolation.
8. Running micro-load tests against production or shared CI without approval.
9. Claiming single-node Testcontainers p99 represents production p99.
10. Ignoring Spring Boot/Testcontainers version compatibility.

## 38. Lab Execution Checklist

- [ ] Verified Docker daemon is running with container execution permissions.
- [ ] Pinned a **fixed image tag/digest** and compatible Testcontainers/Spring Boot BOMs.
- [ ] Testcontainers 2.x dependencies use the correct artifact names.
- [ ] `@ServiceConnection` or `@DynamicPropertySource` supplies dynamic connection details.
- [ ] `bench_lab` bucket is created by the Testcontainers fixture.
- [ ] Waited for KV readiness instead of sending requests immediately after container start.
- [ ] Entity defines `@Id`/`@Version`, targets the right keyspace, and has no unintended TTL.
- [ ] Save/get/update/CAS smoke tests run independently from micro-load tests.
- [ ] No GSI required for `findById`.
- [ ] If using a custom scope/collection, setup provisions them and awaits manifest propagation.
- [ ] Dataset of 1,000 documents and payload size are fixed.
- [ ] Seeding/resetting executes outside the measurement window.
- [ ] Workload clearly defines 90% GET and 10% CAS UPDATE at the logical-operation level.
- [ ] Hot set of 10 keys and 70% hot traffic share are measured and recorded.
- [ ] Fixed random seeds per worker; understands thread scheduling remains non-deterministic.
- [ ] Warm-up samples are excluded from reported results.
- [ ] Concurrency and operations/worker are recorded in the report.
- [ ] Driver does not open a new `Cluster` per operation.
- [ ] No per-operation logging inside the measured interval.
- [ ] Latency uses `System.nanoTime()`, not an NTP-adjusted wall clock.
- [ ] p50/p95/p99 reported separately for GET and UPDATE with complete sample counts.
- [ ] `SUCCESS`/`CAS_CONFLICT`/`ERROR` classified explicitly without dropping failed attempts.
- [ ] `attempts/s` and `successful ops/s` reported separately.
- [ ] Checked `sum(viewCount) == successful writes` when applicable.
- [ ] On ambiguous timeouts, reconciled before concluding lost updates.
- [ ] Micro-load runs gated by `RUN_CB_BENCH=true` on a dedicated environment.
- [ ] `@Testcontainers(disabledWithoutDocker=true)` skips are not treated as real test passes.
- [ ] Monitored Docker/JVM CPU, memory, GC, disk, and network.
- [ ] SQL++/GSI measured only in a separate scenario with online index and consistency recorded.
- [ ] Durability/replicas/failover are not extrapolated from a single-node container.
- [ ] Distinguished closed-loop concurrency from open-loop offered rate.
- [ ] Report documents versions, resources, date/time, seed, SLOs, and limits.
- [ ] Container reuse / disabled cleanup not enabled outside CI policy.
- [ ] Laptop results not used directly for production capacity planning.

## 39. Summary

**Testcontainers lets you test Spring Data Couchbase against a real Couchbase Server launched in a reproducible environment**, rather than trusting mock repositories to prove mapping, CAS, and SDK behavior. Using `@ServiceConnection` or dynamic properties, Spring Boot receives the container's dynamically assigned endpoints and credentials without hardcoded ports.

The load-measurement section poses a **specific, testable question**: what happens to throughput, p50/p95/p99 latency, and CAS conflicts as worker count scales under a 90% GET-by-ID / 10% read–CAS-replace profile with 70% of traffic targeting 1% hot keys? Answering accurately requires fixing dataset, operation mix, key distribution, warm-up, retry policy, versions, and host resources—while keeping seeding/DDL out of measurement and recording failures alongside successes.

The exercise's closed-loop pattern teaches concurrency scaling and **does not** accurately simulate a fixed real-world arrival rate. A single-node Testcontainers instance verifies KV, Repository/Template, and CAS, yet **cannot** prove HA, replica durability, backup/DR, or production cluster capacity. When those assurances are needed, design a dedicated staging benchmark with an appropriate topology, load profile, and SLOs.

## Official References

1. [Testcontainers Java — Couchbase module](https://java.testcontainers.org/modules/databases/couchbase/): `CouchbaseContainer`, `BucketDefinition`, and module dependencies.
2. [Testcontainers Java — JUnit Jupiter integration](https://java.testcontainers.org/test_framework_integration/junit_5/): `@Testcontainers`, `@Container`, container lifecycle, and parallel execution caveats.
3. [Testcontainers Java — Version management](https://java.testcontainers.org/): Testcontainers 2.x artifacts/BOM and module versioning.
4. [Testcontainers Java — Supported container runtimes](https://java.testcontainers.org/supported_docker_environment/): Docker API runtime and CI environments.
5. [Spring Boot — Testcontainers service connections](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html): `@ServiceConnection`, `@DynamicPropertySource`, and test dependency requirements.
6. [Spring Boot — Couchbase auto-configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html): `spring.data.couchbase.bucket-name` and Spring Data integration.
7. [Spring Data Couchbase — Repository reference](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): KV by ID, query derivation, and repository behavior.
8. [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Id`, `@Version`, and CAS.
9. [Spring Data Couchbase — Template operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): fluent KV operations and durability options.
10. [Couchbase Java SDK — Managing connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html): bootstrap, `waitUntilReady`, and connection reuse.
11. [Couchbase Java SDK — Provisioning cluster resources](https://docs.couchbase.com/java-sdk/current/howtos/provisioning-cluster-resources.html): scopes, collections, and indexes.
12. [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): index consistency and `REQUEST_PLUS`.
13. [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): get/insert/replace/CAS and timeouts.
14. [Couchbase Server — Durability](https://docs.couchbase.com/server/current/learn/data/durability.html): replica majority, persistence, and failure scenario limits.

**Scope Limitations of STEP 4:** The code in this document serves as a guide for learners to set up the project and run it in an authorized Docker/lab environment; the author did not execute a Maven build, JUnit/Testcontainers suite, benchmark, cluster operation, or specialist Content QA/refactoring. All assertions, image tags, plugin versions, and metrics must be verified in a real environment before being used as SLO or capacity evidence.



