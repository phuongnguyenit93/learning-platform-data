# Execution profiles, timeouts, and query options

> **Chapter:** Connection Configuration  
> **Technologies:** Spring Data Cassandra, Spring Boot, Apache Cassandra, and the Cassandra Java Driver.  
> **Focus:** establishing default configuration, grouping queries by execution profile, setting timeouts and CQL options around business requirements, and verifying impacts on consistency, paging, and performance.

## 1. The problem: one cluster, operations with different requirements

Suppose an application receives events from IoT devices, persists them to Apache Cassandra, and exposes two APIs:

1. `GET /devices/{id}/events?day=...`: loads the 50 most recent events for a device on a given UTC day. Users want the first page fast and may paginate further.
2. `POST /device-events`: ingests events and writes data durably. For critical events, the system prioritizes acknowledgment from enough replicas before returning success.

Another administrative job, such as exporting device history over a bounded time window, can tolerate longer wait times than an interactive API.

All three share the same `CqlSession` and Cassandra cluster, yet they do not necessarily share:

- **Target latency:** interactive screens and background jobs have different time budgets.
- **Consistency level:** required acknowledgment level for reads or writes.
- **Fetch page size:** how many rows the driver retrieves per page from Cassandra.
- **Retry and idempotency:** which operations can safely be re-executed on timeout.
- **Data scope:** a single known partition versus multiple time buckets.

Instead of setting one huge timeout for every query or letting every call site override values ad hoc, the Java driver supports **execution profiles**: named configuration sets that statements can select per workload.

Core principle: execution profiles adjust **how the driver executes a request**. They do not change the partition key, create indexes, or turn a multi-partition scan into an efficient query.

### Overview diagram

~~~mermaid
flowchart LR
    A["Device history API"] --> B["Read statement"]
    C["Ingest flow"] --> D["Write statement"]
    E["Data export job"] --> F["Export statement"]
    B --> P["Profile: timeline-read"]
    D --> Q["Profile: durable-write"]
    F --> R["Profile: export-read"]
    P --> S["CqlSession / Cassandra driver"]
    Q --> S
    R --> S
    S --> T["Cassandra cluster"]
~~~

Good configuration clearly ties together the **business contract**, **CQL shape**, and **driver options**. Naming profiles "fast" or "safe" without measuring latency, replication factor, and retry behavior is not enough.

## 2. What is an execution profile in the Java driver?

Cassandra Java Driver 4.x has a **default execution profile** and **named execution profiles**. Each profile holds values for a set of driver options. Statements use the default profile unless code specifies a profile name to apply a different option set.

Common options in this section:

| Concept | Driver setting | Meaning |
| --- | --- | --- |
| Request timeout | `basic.request.timeout` | Client-side time budget for a request |
| Default consistency | `basic.request.consistency` | Replica acknowledgment level for normal reads/writes |
| Serial consistency | `basic.request.serial-consistency` | Used with conditional/LWT operations when appropriate |
| Page size | `basic.request.page-size` | Fetch page size, not `LIMIT` |
| Execution profile | `profiles.<name>` | Named option set, inheriting default values |
| Per-statement override | `setTimeout`, `setConsistencyLevel`, `setPageSize` | Specific override for an individual statement |

The HOCON paths above are **Java driver** keys; `spring.cassandra.*` keys are **Spring Boot** configuration. They are related, not two configuration namespaces that can be mechanically substituted for each other.

Order of evaluation when the driver executes a statement:

1. Start from values in the **default profile**.
2. If the statement selects a **named profile**, apply that profile's declared values; remaining options inherit per driver configuration rules.
3. If the statement applies **direct overrides**, those options take precedence for that statement.

For example, if `timeline-read` has an 800 ms timeout while a specific statement sets a 2-second timeout, that statement uses 2 seconds. Avoid scattering unjustified overrides everywhere, or profiles lose their value as shared policies.

**A named profile is not a new `CqlSession`, a separate transaction, or an isolated physical connection pool.** It is primarily an execution parameter bundle. Routing/load-balancing options can interact with profile settings and driver versions, yet creating multiple profiles does not provide resource isolation equivalent to separate clusters.

## 3. Distinguishing four kinds of timeouts

In real incidents, the word "timeout" can refer to multiple layers. Identify which layer reported the error before tuning numbers.

| Timeout type | Bounded phase | Key takeaway |
| --- | --- | --- |
| **Connect timeout** | Opening a TCP connection to a node | If the cluster is unreachable or the network is slow, raising request timeout will not save connections |
| **Session/initialization timeout** | Initializing or checking the session and init queries | Affects startup; verify configuration and cluster readiness |
| **Driver request timeout** | Client waiting for a CQL request to complete | Client timing out does not prove Cassandra aborted the operation |
| **API/gateway timeout** | Entire HTTP request or business task | Includes auth, lookups, multiple queries, serialization, and network transfer |

In addition, the Cassandra server can return timeout/unavailable errors based on replica and consistency conditions. Distinguish **client-side wait expiration** from **server/coordinator reporting insufficient replica responses**. The two cases do not necessarily share the same cause or fix.

Example of an API with SLO p95 ≤ 300 ms:

~~~text
Total API budget:      300 ms (p95 target, not a hard timeout)
Auth + routing:         30 ms (assumed)
Cassandra read:        180 ms (target budget)
Serialize + network:    50 ms (assumed)
Buffer:                 40 ms
~~~

Given this budget, setting `basic.request.timeout = 30 seconds` to "avoid errors" is inappropriate. Yet setting 180 ms mechanically is also flawed: timeouts are **cutoff thresholds** that must account for tail latency distributions and stability under load; a p95 SLO and a hard timeout are not the same concept. Measure p95, p99, and timeout rates before deciding.

**Write safety point:** a client timeout does not guarantee the write failed. The coordinator/replicas may have applied the mutation while the response failed to arrive in time. Before retrying, know whether the write is idempotent—especially with counters, list appends, inappropriate batches, or conditional operations.

## 4. Default configuration in Spring Boot

For a Spring Boot 3.x application using the synchronous starter:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'
}
~~~

Spring Boot normally auto-configures `CqlSession`, mapping, `CassandraTemplate`, and repository integration when dependencies and connection details are valid.

Example `src/main/resources/application.yml` for a development environment:

~~~yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: telemetry
    schema-action: none
    request:
      timeout: 2s
~~~

Explanation:

- `contact-points` and `port` specify where the driver begins discovering topology.
- `local-datacenter` must be the **actual** datacenter name in the Cassandra cluster; do not default to `datacenter1` if the cluster uses another name.
- `keyspace-name` is the session's default keyspace; keyspace and tables must already exist when `schema-action: none` is set.
- `request.timeout` is the Spring Boot property configuring the driver's request timeout.
- `schema-action: none` prevents the application from modifying schemas at startup; real environments use dedicated migration workflows.

**Note:** property names and auto-configuration may change across Spring Boot generations. Code here follows Spring Boot 3.x naming; when upgrading, consult the configuration metadata and release notes for your exact project version.

To configure multiple named profiles, Spring Boot provides a hook to customize the **driver config loader** builder. You do not need to replace the entire `CqlSession` just to add a profile. Use Boot's extension point so you preserve the connection, security, and lifecycle handling managed by Boot.

## 5. Creating named execution profiles in Spring Boot

Suppose you need three policies:

- `timeline-read`: interactive history page, relatively short timeout, small page size.
- `durable-write`: event writes requiring quorum in the current datacenter.
- `export-read`: paged queries for background jobs, longer timeout while keeping data volume bounded.

In Spring Boot 3.x you can register a `DriverConfigLoaderBuilderCustomizer`:

~~~java
import java.time.Duration;

import com.datastax.oss.driver.api.core.config.DefaultDriverOption;
import org.springframework.boot.autoconfigure.cassandra.DriverConfigLoaderBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CassandraExecutionProfileConfig {

    @Bean
    DriverConfigLoaderBuilderCustomizer executionProfiles() {
        return builder -> builder
            // Default configuration for requests that do not select a custom profile.
            .withDuration(DefaultDriverOption.REQUEST_TIMEOUT,
                          Duration.ofSeconds(2))
            .withInt(DefaultDriverOption.REQUEST_PAGE_SIZE, 200)

            // Interactive queries: focus on minimizing payload per fetch.
            .startProfile("timeline-read")
            .withDuration(DefaultDriverOption.REQUEST_TIMEOUT,
                          Duration.ofMillis(800))
            .withInt(DefaultDriverOption.REQUEST_PAGE_SIZE, 50)
            .withString(DefaultDriverOption.REQUEST_CONSISTENCY, "LOCAL_ONE")
            .endProfile()

            // Event writes: require quorum in the local datacenter.
            .startProfile("durable-write")
            .withDuration(DefaultDriverOption.REQUEST_TIMEOUT,
                          Duration.ofSeconds(3))
            .withString(DefaultDriverOption.REQUEST_CONSISTENCY,
                        "LOCAL_QUORUM")
            .endProfile()

            // Batch reads, still using paging and bounded work.
            .startProfile("export-read")
            .withDuration(DefaultDriverOption.REQUEST_TIMEOUT,
                          Duration.ofSeconds(8))
            .withInt(DefaultDriverOption.REQUEST_PAGE_SIZE, 500)
            .endProfile();
    }
}
~~~

`DriverConfigLoaderBuilderCustomizer` customizes Java driver configuration while Boot builds the session. In real projects, verify the extension point, package, and builder API for **the Boot/driver version selected by your dependency management**; never mix in an incompatible driver version alongside Spring Data Cassandra.

Values like 800 ms, 3 seconds, 8 seconds, 50, 200, and 500 are **illustrative parameters for practicing policy differentiation**, not universal defaults for every cluster. Measure latency and throughput on representative data and calibrate accordingly.

### Alternative: Java driver HOCON file

If a standalone Java app uses the Java driver directly, or a project already loads driver configuration from files, the equivalent HOCON syntax is:

~~~hocon
datastax-java-driver {
  basic.request {
    timeout = 2 seconds
    page-size = 200
  }

  profiles {
    timeline-read {
      basic.request {
        timeout = 800 milliseconds
        page-size = 50
        consistency = LOCAL_ONE
      }
    }

    durable-write {
      basic.request {
        timeout = 3 seconds
        consistency = LOCAL_QUORUM
      }
    }

    export-read {
      basic.request {
        timeout = 8 seconds
        page-size = 500
      }
    }
  }
}
~~~

**Do not assume a HOCON file automatically overrides every Spring Boot property.** Config sources, `DriverConfigLoader` loading, and customizer precedence depend on your version and how `CqlSession` is built. Pick **one intentional configuration path** and inspect resolved runtime values before deploying. If you call `withConfigLoader(...)` directly inside a `CqlSessionBuilderCustomizer`, verify it does not discard Boot-managed settings.

### A profile is not an authorization role

Names like `timeline-read` or `durable-write` are **client-side** performance/consistency policies. They do not grant CQL permissions to users. Tenant, device, and query authorization must still be enforced at the application layer and via Cassandra roles/keyspaces/tables where appropriate. Never accept a profile string sent by an HTTP client and pass it directly into statements.

## 6. Applying a profile to a specific CQL statement with the Java driver

Suppose a table is designed for timeline queries:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.events_by_device_day (
    device_id   uuid,
    event_day   date,
    event_time  timestamp,
    event_id    uuid,
    kind        text,
    payload     text,
    PRIMARY KEY ((device_id, event_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
~~~

The partition key is `(device_id, event_day)`, and clustering keys are `event_time` and `event_id`. A query specifying the full partition key and bounding data can be executed by the driver using a dedicated profile.

~~~java
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.springframework.stereotype.Repository;

@Repository
public class TimelineCqlReader {
    private final CqlSession session;

    public TimelineCqlReader(CqlSession session) {
        this.session = session;
    }

    public ResultSet readDay(UUID deviceId, LocalDate utcDay) {
        SimpleStatement statement = SimpleStatement.newInstance(
            "SELECT event_time, event_id, kind, payload "
          + "FROM telemetry.events_by_device_day "
          + "WHERE device_id = ? AND event_day = ? LIMIT 50",
            deviceId, utcDay
        )
        .setExecutionProfileName("timeline-read")
        .setIdempotent(true);

        return session.execute(statement);
    }
}
~~~

`SimpleStatement.newInstance(...)` here uses positional bind values for `?` placeholders; never concatenate `deviceId`/`utcDay` into the CQL string. In production code, prefer prepared statements for repeated queries to reuse statement preparation and enforce parameter types.

Spring Data Cassandra repositories or templates can continue handling entity mapping. Use `CqlSession` directly only where you need fine-grained driver options not conveniently expressed by higher-level abstractions. Pick one consistent path per business flow and test both mapping and CQL.

**Important:** `LIMIT 50` caps the total rows the query may return, while the profile's `page-size = 50` sets the fetch page size. If you set `LIMIT 500` with `page-size = 50`, multiple page fetches may be required to retrieve 500 rows. Exhausting a `ResultSet` pulls subsequent pages automatically; do not convert every result into an unbounded `List` just because a profile uses a small page size.

## 7. Overriding options on individual statements

Named profiles set general policies, yet a special statement may need a tighter limit or stronger consistency. Example:

~~~java
import java.time.Duration;
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

public class StatementOptionsExample {
    public SimpleStatement create(UUID deviceId, LocalDate day) {
        return SimpleStatement.newInstance(
            "SELECT event_time, event_id, kind "
          + "FROM telemetry.events_by_device_day "
          + "WHERE device_id = ? AND event_day = ? LIMIT 20",
            deviceId, day
        )
        .setExecutionProfileName("timeline-read")
        .setTimeout(Duration.ofSeconds(1))
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setPageSize(20)
        .setIdempotent(true);
    }
}
~~~

In this example:

| Option | `timeline-read` profile | Value actually used by statement |
| --- | --- | --- |
| Timeout | 800 ms | 1 second |
| Consistency | `LOCAL_ONE` | `LOCAL_QUORUM` |
| Page size | 50 | 20 |
| Idempotent | Determined per statement | `true` because the sample `SELECT` can safely retry under the same conditions |

In Java driver 4, `set...` methods on statements return a statement with the updated option; always capture the returned instance or chain calls as shown. Do not assume calling `set...` while discarding the return value mutates the statement in place.

**Governance rule:** use profiles for groups of requests sharing a policy; use overrides for technically justified exceptions; track exception counts. If nearly every statement overrides timeout and consistency, redesign your profiles.

## 8. Timeouts do not replace query-driven table design

A query matching the schema in section 6:

~~~sql
SELECT *
FROM telemetry.events_by_device_day
WHERE device_id = ?
  AND event_day = ?
  AND event_time >= ?
  AND event_time < ?
LIMIT 100;
~~~

This query routes directly to a single partition and slices the `event_time` clustering range.

Conversely:

~~~sql
-- This query does not fit the current primary key:
SELECT * FROM telemetry.events_by_device_day
WHERE kind = 'BATTERY_LOW';
~~~

`kind` is not part of the partition key; Cassandra cannot efficiently scan the entire cluster to answer this. Increasing the timeout from 2 seconds to 30 seconds or increasing page size will not conjure up the missing partition key. If the product needs low-battery alerts by branch, evaluate a dedicated read table, an index appropriate for your Cassandra version, or a specialized search/analytics engine.

Before adjusting timeouts, answer:

- Does the query include the full partition key?
- Is the partition oversized or absorbing concentrated traffic?
- Are there tombstones, compaction backlogs, or cross-datacenter network latency?
- How many replicas does the consistency level require?
- Is the query scanning across many day buckets?
- Is the client inadvertently iterating through every result page?

These are typically far more important sources of slowness than a specific timeout number.

## 9. Choosing consistency around the read/write contract

Consistency directly governs distributed data freshness guarantees.

| Consistency | High-level meaning | Scenario to consider |
| --- | --- | --- |
| `LOCAL_ONE` | One replica in the local datacenter responds | Reading timelines where occasionally missing the latest write is acceptable |
| `LOCAL_QUORUM` | Majority of replicas in the local datacenter respond | Reads/writes needing stronger acknowledgment within the local DC |
| `ALL` | Every relevant replica must respond | Lower availability if any replica has an outage; rarely chosen for continuous ingest |
| `LOCAL_SERIAL` | Serial consistency for the conditional phase of LWTs | Only for appropriate LWT contexts, not a direct drop-in for `LOCAL_QUORUM` on regular queries |

Assuming a keyspace has replication factor 3 in one datacenter, `LOCAL_QUORUM` requires 2 replicas to respond. When the same replica set participates under normal operation, quorum reads and writes overlap—helping read recently written data. Still, overlap **does not automatically provide multi-partition ACID transactions**, and concurrent writes, clock skew, hinted handoff, replica failures, or write timestamps must still be analyzed.

### Distinguishing consistency from pipeline freshness

A system might write `events_by_device_day` first and later write a projection `alerts_by_site_day` via an asynchronous worker. Even if both writes use `LOCAL_QUORUM`, the second projection **will not contain the event** until the worker processes it. Cassandra consistency level only governs per-request replica acknowledgments, never synchronizing two writes across different partitions like a transaction.

### When should you not use the same consistency everywhere?

Examples of settled requirements:

- Observational timeline screens: may use `LOCAL_ONE` when slight staleness is acceptable in favor of latency/availability.
- Critical event ingestion: may use `LOCAL_QUORUM` when majority replica acknowledgment is required.
- Reading immediately after an action that just wrote data and must display the updated state: evaluate the appropriate read level, application read-your-writes mechanisms, and write success confirmation.
- Reconciliation jobs: may require stricter consistency, though consistency alone cannot fix upstream source or pipeline bugs.

Do not pick profiles by intuition such as "LOCAL_ONE is faster" or "QUORUM is always safe." Account for RF, topology, SLOs, freshness requirements, fault tolerance, and timeout rates.

## 10. Retries, speculative execution, and idempotency

When a query times out or a node fails to respond, the driver may apply a retry policy; some setups also enable speculative execution to send an extra attempt before the first returns. Both strongly affect cluster load.

| Scenario | Questions to answer before retrying |
| --- | --- |
| Read-only `SELECT` | Can the query re-run with the same filter/cursor without side effects? |
| `INSERT` with same key and values | Does retrying change timestamps, TTLs, race conditions, or external side effects? |
| Counter update | Will running again double-count the increment? |
| Appending to a collection/list | Will repeating add the element twice? |
| Lightweight transaction `IF NOT EXISTS` | Did the conditional write already complete, and how should state be rechecked? |
| Parallel external event dispatch | Will retrying re-emit an HTTP webhook or message unexpectedly? |

Marking idempotency on a statement:

~~~java
SimpleStatement readStatement = SimpleStatement.newInstance(
    "SELECT event_time FROM telemetry.events_by_device_day "
  + "WHERE device_id = ? AND event_day = ? LIMIT 50",
    deviceId, day
).setExecutionProfileName("timeline-read")
 .setIdempotent(true);
~~~

**Do not mark every statement idempotent out of habit.** For an event row with a deterministic key `(deviceId, day, eventTime, eventId)` and unchanged values, repeated writes can often be designed to be idempotent. But if each retry generates a new `eventId`, shifts timestamps, refreshes TTLs, or triggers side effects, re-evaluate carefully.

An overly short hard timeout can trigger retries and extra load right when the cluster is already slow. That creates a harmful feedback loop: slow cluster → timeouts → more retries → heavier cluster load. Monitor retry/speculative execution rates and cap them; never treat them as a band-aid for queries missing a partition key.

## 11. Page size, LIMIT, and cursors are three distinct concepts

In Cassandra:

- `LIMIT n`: caps the total number of rows returned by the CQL query.
- **Fetch page size**: target number of rows the driver requests per fetch round trip—not the total rows returned by an API.
- **Paging state**: continuation state for reading a result set, tied to the exact same query, parameters, and execution shape.

Suppose a table has 1,000 events for one device/day:

| Setting | Effect |
| --- | --- |
| `LIMIT 50` and page size 100 | Query returns at most 50 rows |
| `LIMIT 500` and page size 50 | Reading up to 500 rows may require multiple fetches |
| `LIMIT 500` and page size 500 | May increase data volume/network payload per fetch |
| Page size 50, no `LIMIT` | Driver may keep fetching pages until exhausted if the app iterates all rows |

With Spring Data Cassandra, repositories can return `Slice<T>` alongside `CassandraPageRequest` to step through pages:

~~~java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {

    @Query("SELECT * FROM events_by_device_day "
         + "WHERE device_id = ?0 AND event_day = ?1")
    Slice<DeviceEvent> findByDeviceAndDay(
        UUID deviceId, LocalDate eventDay, Pageable pageable);
}
~~~

Above, `DeviceEvent` and `DeviceEventKey` are entity/key classes mapped to the CQL table with annotations such as `@Table`, `@PrimaryKey`, and `@PrimaryKeyClass`.

Calling it:

~~~java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Slice;

Slice<DeviceEvent> first =
    repository.findByDeviceAndDay(deviceId, day,
                                  CassandraPageRequest.first(50));

if (first.hasNext()) {
    Slice<DeviceEvent> second =
        repository.findByDeviceAndDay(deviceId, day, first.nextPageable());
}
~~~

Never use offsets to jump arbitrarily to page 1,000. Paging state resumes the previous query stream rather than indexing by page number. If an API exposes cursors externally, authenticate or sign tokens, bound lifetimes, bind tokens to `deviceId`, `day`, filters, and page size, and account for inserts/deletes occurring while paginating.

**Named profiles do not replace Spring Data pagination.** When a repository already uses `CassandraPageRequest.first(50)`, verify Spring Data and driver page-size semantics rather than layering a second implicit page size without measuring real data.

## 12. Combining Spring Data repositories, CassandraTemplate, and CqlSession

Spring Data Cassandra offers three common working levels:

| API | Strengths | Choice when driver options are needed |
| --- | --- | --- |
| `CassandraRepository` | Clean domain-oriented CRUD and declared queries | Inherits default driver config; use supported annotations/APIs for special cases |
| `CassandraTemplate` | `Query`/`Criteria` queries, entity mapping, flexible data operations | Fits custom criteria logic respecting the partition key; check version APIs for specific driver options |
| `CqlSession` | Direct control over CQL statements, execution profiles, timeouts, page size, consistency | Use when queries require fine-grained driver controls not cleanly expressed by repositories/templates |

Repository example with a specific consistency requirement:

~~~java
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Consistency;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {

    @Consistency(DefaultConsistencyLevel.LOCAL_QUORUM)
    @Query("SELECT * FROM events_by_device_day "
         + "WHERE device_id = ?0 AND event_day = ?1")
    Slice<DeviceEvent> findByDeviceAndDay(
        UUID deviceId, LocalDate day, Pageable pageable);
}
~~~

The `@Consistency` annotation here applies to **the annotated repository method**, meaning it does not automatically change `save(...)` calls on the repository to the same consistency. If business rules require quorum writes, verify the write path and configure consistency for the write operation itself.

`CassandraTemplate` example with a full-key query:

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.stereotype.Service;

@Service
public class DeviceEventLookup {
    private final CassandraTemplate template;

    public DeviceEventLookup(CassandraTemplate template) {
        this.template = template;
    }

    public List<DeviceEvent> latest(UUID deviceId, LocalDate utcDay) {
        Query query = Query
            .query(Criteria.where("device_id").is(deviceId))
            .and(Criteria.where("event_day").is(utcDay))
            .limit(50);

        return template.select(query, DeviceEvent.class);
    }
}
~~~

`CassandraTemplate` still generates CQL targeting **a specific partition**. Switching from a repository to a template will not enable cluster-wide filtering by `kind`. When driver-level custom profiles/timeouts are needed, you can implement a custom repository fragment backed by `CqlSession` so the rest of the application keeps a consistent domain interface.

Do not mix Spring Data repositories and ad-hoc `CqlSession` calls inconsistently for the same task: standardize where consistency, timeouts, and paging are applied, or two read paths may return inconsistent views while the cluster is updating.

## 13. Techniques for verifying the active profile

A very common bug: a profile is declared in config, yet statements never actually select it. Metrics that appear to reflect `timeline-read` are really using the default profile.

Verification steps:

1. Start the application with finalized configuration and driver versions.
2. Confirm the profile name exists in the **runtime driver configuration** of `CqlSession`.
3. Create statements with the exact name via `setExecutionProfileName("timeline-read")`.
4. Inspect resolved timeout, consistency, and page size—not just config files on disk.
5. Run CQL against a sample partition and measure latency/responses; watch timeouts/errors/retries.
6. Compare against the same CQL using a different profile on identical test data and load.

You can inspect driver config values at runtime via the session's config API:

~~~java
import java.time.Duration;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.config.DefaultDriverOption;
import com.datastax.oss.driver.api.core.config.DriverExecutionProfile;

public class ProfileInspector {
    public Duration readTimeout(CqlSession session) {
        DriverExecutionProfile profile = session.getContext()
            .getConfig()
            .getProfile("timeline-read");

        return profile.getDuration(DefaultDriverOption.REQUEST_TIMEOUT);
    }
}
~~~

Config inspection APIs are for verifying policies—**never log usernames/passwords, tokens, secret endpoints, or entire configs** in production. Use health checks and metrics to observe the driver and cluster, logging only targeted non-sensitive diagnostic options.

When a profile name is misspelled, do not assume "it ran without crashing" means it is working: inspect config errors or effective runtime values. Profile names are exact strings; centralize them as constants or enums in source code to prevent typos.

## 14. Choosing timeout values with data

Suppose staging measurements for a partition read yield:

| Metric | Hypothetical observation |
| --- | ---: |
| p50 | 18 ms |
| p95 | 85 ms |
| p99 | 230 ms |
| p99.9 | 600 ms |
| Current timeout | 2,000 ms |
| API SLO p95 | 300 ms |
| Error rate | 0.1% |

Do not conclude that a 250 ms timeout is always right merely because p99 = 230 ms. Too tight a timeout spikes failures during peak load, GC/compaction pauses, or network congestion. Conversely, do not use p99.9 as the timeout for every operation when the API has a tighter hard deadline.

A controlled tuning workflow:

1. **Measure end-to-end** at the API: separate Cassandra wait time from serialization, auth, and networking.
2. **Group queries:** single-partition timeline, ingest writes, multi-page exports. Never mix latency histograms across distinct query groups.
3. **Budget deadlines:** each query timeout must fit within the overall request budget; for sequential multi-query flows, enforce a shared deadline.
4. **Pick candidate thresholds** from latency distributions, acceptable error budgets, and availability goals.
5. **Canary** on a slice of traffic; compare timeout rates, retries, p95/p99, CPU, pending requests, and compaction activity.
6. **Iterate** if metrics reveal rising errors, worsening tail latency, or replica overload.

When request timeouts climb while latency remains poor, return to inspecting CQL, partition sizes, tombstones, fetch pages, consistency, and cluster health. **Timeouts are a policy for ending waits, not a query optimization mechanism.**

## 15. Scenario example: fast reads without blind trade-offs

Problem: a dashboard displays the 50 most recent events by `deviceId` and UTC day; data is written with `LOCAL_QUORUM`. Product accepts that the dashboard may occasionally lag by a couple of seconds, provided the page stays fast.

One plausible configuration:

~~~text
Profile timeline-read:
  REQUEST_TIMEOUT       = 800 ms
  REQUEST_PAGE_SIZE     = 50
  REQUEST_CONSISTENCY   = LOCAL_ONE

Profile durable-write:
  REQUEST_TIMEOUT       = 3 s
  REQUEST_CONSISTENCY   = LOCAL_QUORUM
~~~

Trade-off: reading with `LOCAL_ONE` may miss a freshly written record if a replica serving the read has not received the mutation yet. If the UI displays "saved" and immediately refreshes the timeline expecting **guaranteed visibility**, this contract no longer holds; adjust consistency or UX/confirmation flows, and test delayed-replica scenarios.

Fast vs. strict choices also depend on replication factor:

- RF=1 in a demo environment: `LOCAL_QUORUM` effectively hits a single local-DC replica; you cannot extrapolate RF=3 latency from a demo.
- RF=3 in a local DC: quorum needs 2 replicas; stronger acknowledgment increases availability dependencies and can affect latency.
- Multi-datacenter: `LOCAL_*` targets the local datacenter; ensure `local-datacenter` matches real topology.

If users view newly written events through an asynchronous projection pipeline, no consistency level on the projection table guarantees the row exists before the projector processes it. Measure **projection lag** as well.

## 16. Common configuration mistakes

| Symptom | Likely cause | How to resolve |
| --- | --- | --- |
| Profile declared yet timeout unchanged | Statement omits profile name, applies direct override, or another config source wins | Read runtime resolved config, verify profile name and statement |
| Short timeout causes frequent failures for previously working queries | Higher tail latency, retry/speculative surge, replica pressure | Compare histograms, shed/bound load, optimize schema, set realistic timeout |
| Timeout raised to 30s yet API still fails at 2s | Gateway/API deadline or another layer's timeout is shorter | Trace per-layer timeline and align unified timeout budgets |
| `LOCAL_ONE` reads miss new events | Queried replica has not received the latest mutation | Re-evaluate read/write consistency and UX requirements |
| Write times out yet row appears afterward | Client timeout does not cancel server-side mutation | Design idempotent retries and reconcile by event ID |
| First page slow with oversized page size | Fetching too many rows/bytes, wide rows, or workload exceeds capacity | Measure row sizes, reduce page size, apply appropriate `LIMIT` |
| UI falsely reports "no next page" | Offset-based logic or mishandled paging state | Use `Slice`/`CassandraPageRequest` or driver paging APIs properly |
| Query slow despite "fast" profile | Missing partition key, hot partition, tombstones/compaction | Fix the data model and query pattern |
| Boot properties ignored by driver | Custom config loader or unexpected config precedence | Check customizers, HOCON, resolved profiles, and dependency versions |
| Confusing `LOCAL_SERIAL` with normal read consistency | Serial consistency configured for non-LWT queries | Reserve serial consistency intentionally for conditional operations |

## 17. Checklist for taking execution profiles to production

Before rolling out configuration changes, complete this checklist:

| Check | Specific question |
| --- | --- |
| Query contract | Does each API group clearly define its partition key, bounds, SLO, and freshness requirement? |
| Right profile | Which statements select which profile? Are any unintentionally falling back to default? |
| Precedence | Do Boot properties, profile configs, and statement overrides conflict? |
| Timeout budget | Do driver timeouts fit inside API/job deadlines? |
| RF and consistency | Do RF/DC topology satisfy the chosen consistency and SLO? |
| Page size | Have row bytes/page and multi-page behavior been measured? |
| Retry/idempotency | Are retried operations genuinely idempotent? |
| Environment | Are contact points, local DC, TLS/auth, and keyspace accurate? |
| Metrics | Are p95/p99, timeouts, unavailable errors, retries, speculative executions, and page fetch latencies tracked? |
| Rollback | Can you roll back to the previous profile quickly and verify results? |

When introducing a new configuration, canary a small traffic slice first; inspect both **errors and cluster pressure**, not client latency alone. A profile that trims client wait time while multiplying retries can destabilize the system.

## 18. Practice exercises

### Exercise A — Identifying timeout sources

An API uses the `timeline-read` profile with an 800 ms timeout. Users receive HTTP 504 after 2 seconds; driver logs show no query timeouts. Identify which layers could produce the 504, what to measure to distinguish gateway/API timeouts from Cassandra driver timeouts, and why raising `REQUEST_TIMEOUT` to 10 seconds will likely not fix the problem.

### Exercise B — Designing profiles by contract

Consider three flows:

1. Device history screen: reads one partition, 50 rows, tolerates slight staleness.
2. Critical event write: requires local-DC quorum with idempotent retries by `eventId`.
3. Background export: reads up to 7 day buckets, paged with bounded concurrency.

Propose profile names, candidate timeouts, consistency levels, and page sizes for each flow. For every parameter, explain **the assumptions that must be measured** rather than picking bare numbers.

### Exercise C — Verifying overrides

Profile `timeline-read` sets `timeout=800ms`, `consistency=LOCAL_ONE`, `page-size=50`. A statement selects this profile and then calls:

~~~java
statement = statement
    .setTimeout(Duration.ofSeconds(2))
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setPageSize(20);
~~~

What are the final values of those three options? Why must you inspect runtime resolved config and avoid unrestricted per-service overrides?

### Exercise D — Evaluating a query with the wrong partition key

Table `events_by_device_day` has key `((device_id, event_day), event_time, event_id)`. Product asks to find all `BATTERY_LOW` events system-wide for a day. Should you raise timeout/page size for the `kind` query? Propose a better read table or architecture, noting extra write costs and consistency implications.

### Exercise E — Timeout after writing

A client sends an `INSERT`, receives a timeout, and retries. Describe how to design the primary key using `deviceId`, `eventTime`, and `eventId` to avoid duplicate rows; which cases make retries unsafe (counters, list appends, newly generated random IDs, changing TTLs)? Distinguish "client timeout" from "Cassandra definitely did not write."

### Exercise F — Pagination

A repository reads device history with `Slice<DeviceEvent>` and page size 50. Write the flow to fetch two pages using `CassandraPageRequest.first(50)` and `nextPageable()`, explain why SQL-style offset `page=1000` is unsuitable, and design a cursor API valid only for the same filter and bucket.

**Mastery criteria:** learners can explain default/named profiles, configuration precedence, request timeout vs. API deadline, how consistency relates to replicas, how page size differs from `LIMIT`, idempotent retry rules, and why profiles cannot substitute for query-driven data modeling.

## References

- [Spring Boot — Data / NoSQL](https://docs.spring.io/spring-boot/reference/data/nosql.html): Cassandra configuration and extension points in Boot.
- [Spring Data Cassandra — Reference](https://docs.spring.io/spring-data/cassandra/reference/): repositories, `CassandraTemplate`, entity mapping, and queries.
- [Java Driver 4 — Configuration](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/configuration/): default/named execution profiles and driver configuration.
- [Java Driver 4 — Query Execution](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/): statement options, timeouts, consistency, and paging.
- [Apache Cassandra — CQL Reference](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/cql_singlefile.html): `SELECT`, partition keys, `LIMIT`, and replication.
