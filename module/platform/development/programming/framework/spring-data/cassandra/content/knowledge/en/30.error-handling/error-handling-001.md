# Spring Data Exception Hierarchy and Underlying Driver Exceptions

**Chapter: Error Handling** — Spring Data Cassandra.

When using **Spring Data Cassandra** to access Apache Cassandra, an error may appear under a Spring class name or a Java Driver class name. Those two names usually describe **the same incident at two layers of abstraction**. For example, Cassandra returns a read timeout error; the Driver receives `ReadTimeoutException`, while Spring's data access layer may translate it into `CassandraReadTimeoutException` so application code can handle it under the `DataAccessException` hierarchy.

Understanding these layers clearly helps answer three critical questions: **where did it fail, was the data written yet, and is it safe to retry?** In a distributed system, simply seeing a "timeout" message and retrying every request can cause duplicate writes, increase load on the Cassandra cluster, or mask a table design that does not fit the query.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish between Spring's `DataAccessException`, exceptions in `org.springframework.data.cassandra`, and the Java Driver's `DriverException`.
- Explain the exception translation mechanism in `CassandraRepository`, `CassandraTemplate`, `CqlTemplate`, and when calling `CqlSession` directly.
- Identify differences between Driver-side timeouts, coordinator-returned timeouts, insufficient replicas, unreachable nodes, and invalid CQL queries.
- Trace `cause`, inspect per-node errors when encountering `AllNodesFailedException`, and choose appropriate handling actions.
- Build consistent error handling for synchronous or reactive APIs, preserving the root cause for observability and investigation.

## 2. Two Exception Layers: Spring and Cassandra Java Driver

### 2.1. Path of a Query

~~~mermaid
flowchart TD
    A["Service / API"] --> B["CassandraRepository / CassandraTemplate / CqlTemplate"]
    B --> C["Cassandra Java Driver 4.x"]
    C --> D["Coordinator and Cassandra replicas"]
    D -->|"CQL / consistency error response"| C
    C -->|"DriverException or other error"| E["Spring Data Exception Translator"]
    E -->|"If translatable"| F["DataAccessException (Spring)"]
    E -->|"Not eligible for translation"| G["Original exception / exception from another layer"]
    F --> A
    G --> A
~~~

The diagram illustrates the typical flow when a query goes through the **data access API provided by Spring Data**. Not all exceptions originate from the Cassandra server: malformed data during entity mapping, application configuration, Java code bugs, or improper API usage can occur right on the client.

| Layer | Role | Common Type Groups | What should the application do? |
|---|---|---|---|
| Cassandra server | Validates CQL, consistency, and executes reads/writes | Error codes such as `READ_TIMEOUT`, `WRITE_TIMEOUT`, `UNAVAILABLE`, `INVALID` | Understand execution state and replicas |
| Java Driver 4.x | Cluster communication, node selection, error decoding, and applying retry policies | `DriverException`, `ReadTimeoutException`, `AllNodesFailedException` | Use when deep technical details are needed |
| Spring Data Cassandra | Translates exceptions to align with Spring's data access contract | `CassandraReadTimeoutException`, `CassandraInvalidQueryException`, ... | Usually catch exceptions at the repository/service boundary |
| Spring DAO | Provides a storage-technology-agnostic exception hierarchy | `DataAccessException`, `QueryTimeoutException`, `InvalidDataAccessApiUsageException` | Build generic error handling for the business layer |

An example cause chain might look like this:

~~~text
org.springframework.data.cassandra.CassandraReadTimeoutException
  caused by: com.datastax.oss.driver.api.core.servererrors.ReadTimeoutException
    consistency=LOCAL_QUORUM, received=1, blockFor=2
~~~

This is an **illustrative example**, not a mandatory stack trace format. The actual message and wrapper classes depend on the Driver version, Spring Data version, the API being invoked, and where the failure occurs.

### 2.2. Spring's Exception Hierarchy

The root class for Spring applications to handle data access errors is `org.springframework.dao.DataAccessException`, which is a `RuntimeException`. The subgroups describe the nature of the error, rather than guaranteeing that a given retry strategy is always correct.

~~~text
DataAccessException
├── TransientDataAccessException
│   ├── QueryTimeoutException
│   │   ├── CassandraReadTimeoutException
│   │   ├── CassandraWriteTimeoutException
│   │   └── CassandraDriverTimeoutException
│   └── CassandraInsufficientReplicasAvailableException
└── NonTransientDataAccessException
    ├── InvalidDataAccessApiUsageException
    │   ├── CassandraQuerySyntaxException
    │   └── CassandraInvalidQueryException
    └── NonTransientDataAccessResourceException
        └── DataAccessResourceFailureException
            └── CassandraConnectionFailureException
~~~

Names starting with `Cassandra...` in the diagram belong to the `org.springframework.data.cassandra` package; the rest belong to `org.springframework.dao`. The diagram only extracts representative branches and does not show the entire inheritance tree. In particular, `CassandraConnectionFailureException` extends `DataAccessResourceFailureException` even though connection failures in practice are sometimes only transient. **Never assume that every error labeled "Transient" should be retried, or that "NonTransient" errors are always unrecoverable.**

### 2.3. Java Driver's Exception Hierarchy

With Java Driver 4.x, exceptions raised by the Driver typically extend `com.datastax.oss.driver.api.core.DriverException`. Groups to remember:

- **Errors returned by the coordinator:** `com.datastax.oss.driver.api.core.servererrors.ReadTimeoutException`, `WriteTimeoutException`, `UnavailableException`, `InvalidQueryException`, `SyntaxError`, `UnauthorizedException`.
- **Client-side timeout errors:** `com.datastax.oss.driver.api.core.DriverTimeoutException` — the Driver did not receive a result within the request timeout; distinct from a timeout actively reported by the server.
- **Errors after trying nodes:** `com.datastax.oss.driver.api.core.AllNodesFailedException`; `NoNodeAvailableException` is a case within this group.
- **Other client-side errors:** configuration/codecs/mapping can raise their own exceptions or standard Java exceptions, and are not necessarily converted by the Cassandra exception translator.

Starting from Java Driver 4.x, most Driver classes reside in `com.datastax.oss.driver.api.core...`. Older examples written with `com.datastax.driver.core...` belong to Driver 3.x; avoid mixing the two package hierarchies when looking up documentation or handling exceptions.

## 3. How Does Spring Data Translate Exceptions?

Spring Data Cassandra provides `org.springframework.data.cassandra.core.cql.CassandraExceptionTranslator`, implementing the `CqlExceptionTranslator` / `PersistenceExceptionTranslator` contract. This translator attempts to map a Driver exception to a corresponding exception in the Spring DAO hierarchy:

1. If the input is already a `DataAccessException`, that exception is preserved as-is.
2. If the input is a recognized `DriverException`, Spring selects a specific `DataAccessException` and preserves the Driver exception in the cause chain when possible.
3. For a `DriverException` without a detailed mapping rule, `CassandraUncategorizedException` may be used.
4. For a `RuntimeException` outside the Driver group requiring translation, `translateExceptionIfPossible(...)` may return `null`; there is no guarantee that every Java error becomes a `DataAccessException`.

This allows the service layer to catch `QueryTimeoutException` or `DataAccessException` without directly depending on the Driver. However, when analyzing replicas, consistency, coordinator node, or write type, you still need to inspect which specific Driver class is in `cause`.

**Scope of application:** operations through repositories, `CassandraTemplate`, `CqlTemplate`, and Spring Data components typically participate in the translation mechanism. If you inject `CqlSession` directly and call `session.execute(...)`, exceptions may emerge directly from the Driver; **do not assume** that simply annotating your class with `@Repository` causes every Driver call to be translated. For custom repository beans, AOP-based translation also depends on configuring `PersistenceExceptionTranslationPostProcessor` and an appropriate translator.

### 3.1. Reference Table for Reading Stack Traces

| Cause / Driver Class | Common Spring Data Class | Meaning to Inspect | Initial Handling Approach |
|---|---|---|---|
| `ReadTimeoutException` | `CassandraReadTimeoutException` | Coordinator waited past timeout for read responses from replicas | Check `received`, `blockFor`, `dataPresent`, latency, replica load |
| `WriteTimeoutException` | `CassandraWriteTimeoutException` | Coordinator did not receive enough write acknowledgments on time | **Do not conclude the write failed**; inspect `writeType` and idempotency |
| `DriverTimeoutException` | `CassandraDriverTimeoutException` | Client exceeded timeout waiting for Driver response | Check network, request timeout, overloaded coordinator; distinguish from server timeout |
| `UnavailableException` | `CassandraInsufficientReplicasAvailableException` | Insufficient available replicas for the requested consistency | Check RF, CL, node up/down, DC, repair/topology |
| `AllNodesFailedException` / `NoNodeAvailableException` | May be mapped to a connection error like `CassandraConnectionFailureException` depending on the situation | All attempted nodes failed | Inspect errors **per node** before concluding |
| `InvalidQueryException` | `CassandraInvalidQueryException` | Syntactically valid CQL, but invalid for the schema/query rules | Fix query, table model, partition key, or binding |
| `SyntaxError` | `CassandraQuerySyntaxException` | CQL syntax error | Fix CQL, check identifiers and generated statements |
| `UnauthorizedException` | `CassandraUnauthorizedException` | Account lacks permission for the operation | Check grants/roles and least-privilege principle |
| `AlreadyExistsException` | `CassandraTableExistsException` / `CassandraKeyspaceExistsException` | Creating a schema object that already exists | Clarify migration/schema state, avoid duplicate creation |

This table is a **diagnostic map**, not a guarantee of a one-to-one mapping across all versions. A Driver exception may be wrapped inside `AllNodesFailedException` or another Java exception; if the error occurs before the translation layer, the service may also see a different type. When catching specific classes, verify against your project's actual Spring Data/Driver versions.

## 4. Distinguishing Easily Confused Error Scenarios

### 4.1. Coordinator Timeout vs. Driver Timeout

**Server-side read timeout:** The coordinator received the query command but did not gather enough required responses before its internal timeout. The Driver receives `ReadTimeoutException`. Key details include:

- `getConsistencyLevel()`: the consistency level of the request.
- `getReceived()` and `getBlockFor()`: number of responses received and number of responses required.
- `wasDataPresent()`: whether actual data was received or only digest responses; especially useful when analyzing read timeouts.

**Server-side write timeout:** The coordinator did not gather enough write acknowledgments. `WriteTimeoutException` can also carry `getWriteType()`. You cannot infer that no replicas wrote the data: some may have already applied the mutation before the coordinator reported a timeout.

**Driver-side timeout:** `DriverTimeoutException` occurs when the Driver does not complete the request within its own timeout budget, for example when the coordinator has not responded to the client. In this case, there is not necessarily a `READ_TIMEOUT`/`WRITE_TIMEOUT` error response from the server.

For example, both may show up as "timeout" on a dashboard, but the investigation differs:

| Scenario | Useful Observations | Risk of Mishandling |
|---|---|---|
| Server-side read timeout | Consistency, `received/blockFor`, `wasDataPresent`, replica metrics | Mass retries further congest the cluster |
| Server-side write timeout | Write type, mutation timestamp and key, idempotency | Duplicate writes or repeated side effects |
| Driver timeout | Client timeout budget, network, pool, coordinator, tracing | Raising timeouts hides bottlenecks or piles up requests |

### 4.2. `UNAVAILABLE` vs. `READ_TIMEOUT`

Suppose a keyspace has **replication factor 3**, and a `LOCAL_QUORUM` request requires **2 replicas** in the local DC to confirm:

- Only 1 replica is known to be available at the moment of processing → the coordinator may return `UNAVAILABLE` (`UnavailableException`).
- Enough replicas are available to start, but after the timeout only 1 response has been received → you may receive `READ_TIMEOUT` (`ReadTimeoutException`).

The two cases lead to different operational decisions. For `UNAVAILABLE`, check node status, topology, datacenter, and consistency level. For timeouts, also look at load, hot partitions, overly broad queries, tombstones, disk/GC, and network. Do not lower consistency just to make errors disappear if doing so breaks data correctness requirements.

### 4.3. `AllNodesFailedException` Does Not Just Mean "Cluster Down"

The Driver may try multiple coordinators. When all attempted paths fail, the outer exception may be `AllNodesFailedException` instead of individual errors. In modern Java Driver 4.x, `getAllErrors()` returns a map from node to its corresponding list of errors.

~~~java
import com.datastax.oss.driver.api.core.AllNodesFailedException;
import com.datastax.oss.driver.api.core.metadata.Node;
import java.util.List;
import java.util.Map;

void inspectNodeFailures(AllNodesFailedException ex) {
    for (Map.Entry<Node, List<Throwable>> entry : ex.getAllErrors().entrySet()) {
        Node node = entry.getKey();
        for (Throwable failure : entry.getValue()) {
            // Log safely: error type and appropriate node identifier;
            // do not log tokens, passwords, or full query data.
            System.out.printf("node=%s, error=%s%n",
                    node.getHostId(),
                    failure.getClass().getSimpleName());
        }
    }
}
~~~

In some older Driver versions, the detailed API differs (`getErrors()` instead of `getAllErrors()`); check the Javadoc for your exact version. If the exception has already been wrapped by Spring, first find `AllNodesFailedException` in the `cause` chain before inspecting per-node errors. One node might have a connection error while another is overloaded; do not diagnose the entire cluster solely from the wrapper class name.

### 4.4. Invalid CQL Queries Can Be a Data Modeling Issue

Consider a table designed for looking up a profile by ID:

~~~sql
CREATE TABLE profiles_by_id (
    profile_id uuid PRIMARY KEY,
    display_name text,
    email text
);

-- Valid with partition key:
SELECT profile_id, display_name
FROM profiles_by_id
WHERE profile_id = ?;

-- Incompatible with the table's key without an index/supporting mechanism:
SELECT profile_id, display_name
FROM profiles_by_id
WHERE email = ?;
~~~

The second query may be rejected or require filtering beyond the current model's capability. `InvalidQueryException` translated into `CassandraInvalidQueryException` is not a transient issue: retrying the same query will not change the table structure. The fix is usually a lookup table by `email`/a query-specific table, an index suited to the workload, or changing the query condition; avoid using `ALLOW FILTERING` as a default solution for production queries.

Similarly, `SyntaxError` usually stems from invalid syntax, whereas mapping/conversion errors can occur **before or after** the query and do not necessarily belong to the `DriverException` hierarchy. Distinguish between "invalid CQL" and "Java entity cannot read the CQL result".

With **paging** queries, an overly large page size or an overly wide partition can increase latency and lead to timeouts. Paging state is also tied to the query and pagination progress; do not arbitrarily reuse it for different statements or parameters. An error while fetching a subsequent page must be treated as a real data access error, not silently treated as "end of data".

## 5. Catching Exceptions at the Application Layer

Practical principle: the data access layer retains technical details; the service layer decides whether to translate into a business or infrastructure error; the API layer encodes the result according to the system contract. Controllers should not know every Driver exception package.

### 5.1. Example with Spring Data Repository

Suppose `CustomerProfile` is mapped to the `profiles_by_id` table:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;
import org.springframework.data.cassandra.repository.CassandraRepository;

@Table("profiles_by_id")
public class CustomerProfile {
    @PrimaryKey("profile_id")
    private UUID id;

    @Column("display_name")
    private String displayName;

    // Constructor and getters/setters omitted to focus on error handling.
}

interface CustomerProfileRepository
        extends CassandraRepository<CustomerProfile, UUID> {
}
~~~

At the service layer, catch the branches that the service can actually handle. The following example classifies timeouts and replica/connection issues as transient errors of the profile lookup feature, while API/invalid query errors are preserved for investigation:

~~~java
import java.util.Optional;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.InvalidDataAccessApiUsageException;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.data.cassandra.CassandraConnectionFailureException;
import org.springframework.data.cassandra.CassandraInsufficientReplicasAvailableException;
import org.springframework.stereotype.Service;

@Service
public class ProfileService {
    private static final Logger log = LoggerFactory.getLogger(ProfileService.class);
    private final CustomerProfileRepository repository;

    public ProfileService(CustomerProfileRepository repository) {
        this.repository = repository;
    }

    public Optional<CustomerProfile> findById(UUID id) {
        try {
            return repository.findById(id);
        } catch (QueryTimeoutException ex) {
            log.warn("Cassandra profile lookup timed out; cause={}",
                    ex.getMostSpecificCause().getClass().getSimpleName());
            throw new ProfileStoreUnavailableException("Profile lookup timed out", ex);
        } catch (CassandraInsufficientReplicasAvailableException
                 | CassandraConnectionFailureException ex) {
            log.warn("Cassandra profile lookup unavailable; cause={}",
                    ex.getMostSpecificCause().getClass().getSimpleName());
            throw new ProfileStoreUnavailableException("Profile store unavailable", ex);
        } catch (InvalidDataAccessApiUsageException ex) {
            log.error("Invalid Cassandra query or data access API usage", ex);
            throw ex; // This is usually a bug that needs fixing in code/schema.
        }
    }

    public static class ProfileStoreUnavailableException extends RuntimeException {
        public ProfileStoreUnavailableException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
~~~

The specific error types above belong to Spring. Because `CassandraReadTimeoutException`, `CassandraWriteTimeoutException`, and `CassandraDriverTimeoutException` are all subclasses of `QueryTimeoutException`, a single shared catch branch handles them; if you want different behavior, inspect the subclass or cause.

**Note on return values:** `Optional.empty()` from `findById` means "no record found"; it is **not** synonymous with a Cassandra timeout or connection error. Turning every Cassandra error into "not found" will cause the API to return incorrect data to users.

### 5.2. Direct Driver Access: Understanding the Translator Boundary

When calling `CqlSession`, you can handle Driver exceptions directly or explicitly use `CassandraExceptionTranslator` if you want to unify with Spring's contract. Illustrative example:

~~~java
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DriverException;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.springframework.dao.DataAccessException;
import org.springframework.data.cassandra.core.cql.CassandraExceptionTranslator;

public class NativeProfileReader {
    private static final String CQL =
            "SELECT profile_id, display_name FROM profiles_by_id WHERE profile_id = ?";

    private final CqlSession session;
    private final CassandraExceptionTranslator translator = new CassandraExceptionTranslator();

    public NativeProfileReader(CqlSession session) {
        this.session = session;
    }

    public Row load(UUID id) {
        try {
            return session.execute(SimpleStatement.newInstance(CQL, id)).one();
        } catch (DriverException ex) {
            DataAccessException translated = translator.translate("read profile", CQL, ex);
            if (translated != null) {
                throw translated;
            }
            throw ex;
        }
    }
}
~~~

This only illustrates how to invoke the translator; in real applications, prefer the project's consistent data access mechanism and avoid manually translating the same error multiple times. If a mapping/codec error occurs outside `DriverException`, this catch block is not guaranteed to intercept it.

### 5.3. Reactive: Errors Surface Upon Subscription

With `ReactiveCassandraRepository`, a method can return a `Mono` before executing the query. Therefore, a `try/catch` merely around *creating* the `Mono` usually does not catch asynchronous I/O errors. Place error handling directly on the reactive pipeline:

~~~java
import java.util.UUID;
import reactor.core.publisher.Mono;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;

interface ReactiveCustomerProfileRepository
        extends ReactiveCassandraRepository<CustomerProfile, UUID> {
}

class ReactiveProfileService {
    private final ReactiveCustomerProfileRepository repository;

    ReactiveProfileService(ReactiveCustomerProfileRepository repository) {
        this.repository = repository;
    }

    Mono<CustomerProfile> findById(UUID id) {
        return repository.findById(id)
                .onErrorMap(QueryTimeoutException.class,
                        ex -> new ProfileService.ProfileStoreUnavailableException(
                                "Profile lookup timed out", ex));
    }
}
~~~

A `Mono.empty()` still means "no result"; error signals propagate through `onError`. Only use `retryWhen` after checking the error type, attempt limits, idempotency, and the Driver's retry policy. Stacking retries across multiple layers can multiply request volume significantly.

## 6. Procedure for Tracing the Root Cause

When encountering an exception in logs or alerts, investigate in sequence:

1. **Identify the operation:** read or write; which service; which table/keyspace; which query shape; consistency level; timeout budget; start and end times. Record the request/trace ID if available.
2. **Read the outermost class:** which specific `DataAccessException`, or a direct `DriverException`? Is there a business exception wrapping it on the outside?
3. **Follow `cause`:** use `getCause()`, `getRootCause()`, or `getMostSpecificCause()` from Spring, then locate the relevant `DriverException`. Do not rely solely on matching message strings.
4. **If encountering `AllNodesFailedException`:** inspect `getAllErrors()` per node; distinguish timeout, handshake/TLS, authentication, host down, network, and overload.
5. **If it is a server consistency error:** read `received`, `blockFor`, `consistency`, and write type; compare with RF, number of live replicas, and topology in the serving DC.
6. **If it is a query/mapping issue:** check partition key, clustering key, bound data, codecs, column/table names, and deployed schema. An invalid query does not become valid on retry.
7. **Only then decide:** return an appropriate business/API error, perform a bounded retry, change the query/schema, or address the infrastructure issue.

Example small helper function to find a cause of a specific type in an exception chain:

~~~java
import java.util.Optional;

static <T extends Throwable> Optional<T> findCause(Throwable error, Class<T> type) {
    Throwable current = error;
    while (current != null) {
        if (type.isInstance(current)) {
            return Optional.of(type.cast(current));
        }
        current = current.getCause();
    }
    return Optional.empty();
}
~~~

Example usage:

~~~java
import com.datastax.oss.driver.api.core.servererrors.ReadTimeoutException;

findCause(error, ReadTimeoutException.class).ifPresent(cause -> {
    System.out.printf("received=%d, required=%d, dataPresent=%s%n",
            cause.getReceived(),
            cause.getBlockFor(),
            cause.wasDataPresent());
});
~~~

The function above only traverses `cause` linearly. It does not automatically traverse the sublists inside `AllNodesFailedException`, so you need an extra step to inspect `getAllErrors()` when encountering that error type. In production logs, avoid logging full bound CQL, tokens, passwords, personal information, or sensitive data.

## 7. Retry Decisions, Consistency, and API Responses

Exception classification helps guide handling decisions, but **the class name alone does not determine whether retrying is safe**.

| Incident Group | Should Auto-Retry? | Preferred Approach |
|---|---|---|
| `InvalidQueryException`, `SyntaxError` | No | Fix query/schema/mapping, test the query |
| Authentication/unauthorized | No with the same credentials | Check credentials/roles/grants, do not hammer with retries |
| `UnavailableException` | Conditionally, usually requires restoring replicas first | Investigate RF, CL, DC, node status; limit retries |
| Read timeout | Possibly if the read is safe and budget remains | Bounded retry with jittered backoff; optimize query/partition |
| Write timeout / Driver timeout on a write | **Only when idempotency or duplicate-write protection is guaranteed** | Determine how far it was applied; consider reconciliation |
| All nodes failed | Do not infer from the outer class alone | Inspect `getAllErrors()` to choose the handling direction |
| Incorrect mapping/codec | No | Fix entity, converter, or schema |

**Idempotent** means re-executing the same operation does not cause unintended changes to the business outcome. For example, an `INSERT`/`UPDATE` assigning a fixed value to the same key is usually easier to control than incrementing a counter, generating a new key each time, or emitting external events. For writes that mutate multiple systems, relying solely on Cassandra's "upsert" nature is not enough; you may need a unique request ID, idempotency key, or reconciliation mechanism.

Driver 4.x has its own retry policy and may perform some retries automatically before an error reaches Spring. Therefore, the service should not wrap an unbounded retry loop on the outside. Define a total time budget, attempt count, backoff, idempotency conditions, and observability for retry counts.

When returning errors over HTTP, distinguish between: record not found, business input error, CQL error caused by application code, timeout, or infrastructure unavailability. For instance, an invalid query in backend code is usually a server bug to fix; do not automatically return HTTP 400 to the user simply because the word "invalid" appears in `CassandraInvalidQueryException`. Specific HTTP codes (503/504/500...) depend on the API contract and the system's gateway role.

## 8. Common Mistakes

| Mistake | Why Is It Dangerous? | Better Practice |
|---|---|---|
| `catch (Exception e) { return Optional.empty(); }` | Turns an outage into "no data", masking operational failures | Separate empty results from exception branches |
| Catching all `DataAccessException` and retrying | Includes syntax, query, and permission errors that cannot be fixed by retrying | Classify based on root cause and idempotency |
| Treating `WriteTimeoutException` as "write definitely failed" | Some replicas may have already written | Clarify mutation semantics and reconciliation plan |
| Looking only at `AllNodesFailedException` | Misses differing errors across individual nodes | Inspect `getAllErrors()` |
| Always increasing timeouts or lowering consistency | Masks expensive queries or weakens consistency guarantees | Measure p95/p99, identify hotspots, balance RF/CL, and optimize the model |
| Mixing Driver 3.x and 4.x imports | Catches the wrong classes, mismatched library dependencies | Use packages matching the active dependency |
| Dropping `cause` when converting to a business error | Loses the trail needed for analysis | Use a constructor accepting `Throwable cause` |
| Catching reactive errors with `try/catch` around `Mono` | Errors execute after subscription, outside the catch block | Use `onErrorMap`, `doOnError`, or an appropriate operator |

## 9. Self-Check Scenarios

**Scenario A.** A read request at `LOCAL_QUORUM` fails with `CassandraReadTimeoutException`; the cause reports `received=1`, `blockFor=2`. Has readable data been received yet? Should the timeout be increased immediately?

**Hint:** You cannot draw a full conclusion from these two numbers alone; also inspect `wasDataPresent()`, latency, replica status, and the query. Increasing the timeout only makes sense after understanding the root cause and the application's latency budget.

**Scenario B.** A service sends a write command, receives `CassandraWriteTimeoutException`, and the user clicks submit again. Is it certain the first attempt did not write?

**Hint:** No. Design write flows to be retry-safe or reconcilable; be especially cautious with counters, operations generating new IDs, and side effects outside Cassandra.

**Scenario C.** Logs show `CassandraInvalidQueryException` when filtering by a column not in the primary key and without a suitable index. Will retrying after 200 ms help?

**Hint:** No. This is a signal to review the query-driven table model, indexes, or CQL-generating code.

**Scenario D.** With `AllNodesFailedException`, the error on node A is connection refused while node B is request timeout. Should "Cassandra cluster down" be written in the report?

**Hint:** Not enough evidence. Analyze nodes A and B separately, network routing, potential node overload, and metrics at the time of the failure.

## 10. Key Takeaways

- **Spring DAO** gives application code a consistent `DataAccessException` hierarchy; **Cassandra Java Driver** preserves technical details close to the server/coordinator.
- `CassandraExceptionTranslator` bridges the two worlds, though translation scope depends on the access path. Direct `CqlSession` calls can emit `DriverException`.
- **Read timeout**, **write timeout**, **driver timeout**, **unavailable**, and **all nodes failed** are distinct phenomena; read `cause` and metadata before deciding.
- CQL errors due to schema/query design cannot be fixed by retrying. With Cassandra, designing tables **around queries and partition keys** directly affects both correctness and performance.
- Retrying is only sensible when idempotency, consistency, time budgets, and the Driver's built-in retries are all accounted for; always preserve the root cause for investigation.

## References

- [Spring Data Cassandra — CassandraExceptionTranslator API (4.5)](https://docs.spring.io/spring-data/cassandra/reference/4.5/api/java/org/springframework/data/cassandra/core/cql/CassandraExceptionTranslator.html)
- [Spring Data Cassandra — Cassandra Exception Classes (4.5)](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/package-summary.html)
- [DataStax Java Driver — DriverException](https://docs.datastax.com/en/latest-java-driver-api/com/datastax/oss/driver/api/core/DriverException.html)
- [DataStax Java Driver — AllNodesFailedException and getAllErrors](https://docs.datastax.com/en/latest-java-driver-api/com/datastax/oss/driver/api/core/AllNodesFailedException.html)
- [DataStax Java Driver — Retries](https://docs.datastax.com/en/developer/java-driver/4.11/manual/core/retries/index.html)
