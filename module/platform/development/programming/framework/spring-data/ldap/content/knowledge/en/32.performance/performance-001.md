# Measuring Latency, Throughput, and Actual LDAP Request Count

When an application uses **Spring Data LDAP** to read users, groups, or update entries, slow response times can stem from the network connection, connection acquisition, LDAP server processing, query count, result size, or the mapping of entries into Java objects itself. Merely observing that `repository.findByUid(...)` "takes 100 ms" is not enough to know where to optimize.

In the **Performance** chapter, this lesson guides you through measuring three foundational metrics: **latency**, **throughput**, and **actual LDAP request count**. The goal is to establish verifiable measurements from the Java application to the directory service, properly accounting for DN, `objectClass`, schema, search scope, and returned entry count; and then use that evidence to decide whether to tune repositories, `LdapTemplate`, connections, or queries.

## 1. Formulate Measurement Questions Before Optimizing

Suppose an application's `GET /users/{uid}` API:

1. Receives an HTTP request.
2. Looks up the account by `uid` in LDAP.
3. Reads the user's groups to determine permissions.
4. Maps the LDAP entry to a Java object.
5. Returns JSON to the client.

A single API call can generate **multiple LDAP operations**. If each group requires an additional lookup, latency increases with the number of groups; if paging is used, one logical search can generate multiple search requests sent to the LDAP server. Conversely, when connection reuse is active, no new bind operation may occur on every request.

```text
Client
  │ GET /users/u1001
  ▼
HTTP Controller ─── Service ─── Repository / LdapTemplate
                          │
                          ├── LDAP search: user
                          ├── LDAP search: groups
                          └── LDAP search: additional groups (if any)
                                            │
                                            ▼
                                 LDAP directory server
```

To make measurements meaningful, each experiment must clearly state: **the business operation being measured**, **measurement boundaries**, **LDAP operation types**, **dataset**, **load intensity**, **observation window**, and **connection conditions**.

## 2. Three Metrics That Must Be Distinguished

| Metric | Definition | Common Units | Question Answered |
|---|---|---|---|
| Latency | Time from the start to the end of an operation within the chosen boundary | ms, s | How long does one call take? |
| Throughput | Number of completed operations within a time interval | requests/s, LDAP operations/s | How many operations per second can the system handle? |
| Actual LDAP request count | Number of protocol operations sent by the client to the directory server in the measurement window | search, bind, modify, ... | How many LDAP interactions did one business operation generate? |

You should also measure **error rate**, **number of entries returned**, **response size**, **connection count**, **connection wait queue**, **timeouts**, and **concurrency** to explain the three metrics above.

### 2.1. Latency: Averages Are Not Enough

Given `N` timing measurements `t₁, t₂, ..., tₙ`:

```text
Average latency = (t₁ + t₂ + ... + tₙ) / N
```

Usually you should also track **p50**, **p95**, and **p99**. If p95 = 120 ms, it means roughly 95% of measurements complete in **no more than** 120 ms, according to the measurement system's percentile definition. p99 describes the slow tail, which is useful when a small fraction of requests experience very long delays. These percentiles must be computed from a sufficiently large dataset within the same measurement window; p99 from just a few dozen samples is usually unreliable.

Illustrative example (not real measurement data):

| Metric | LDAP lookup in application | Full HTTP request |
|---|---:|---:|
| p50 | 18 ms | 35 ms |
| p95 | 68 ms | 110 ms |
| p99 | 145 ms | 260 ms |

Do not sum the p95 of individual steps to infer the end-to-end p95: steps have different distributions and correlations. Measure the **entire path** if your goal is an API SLO.

### 2.2. Throughput: Specify What Is Being Counted

```text
Throughput = Completed operations / Observation duration (seconds)
```

For example, in a steady 60-second window:

- 1,200 HTTP requests completed ⇒ **20 HTTP requests/s**.
- The LDAP server recorded 3,000 operations from the load stream under test ⇒ **50 LDAP operations/s**.
- On average, each HTTP request generated **3,000 / 1,200 = 2.5 LDAP operations**.

These three numbers are directly related only when all 3,000 LDAP operations truly belong to those exact 1,200 requests, without background traffic, administrative activity, or other clients mixed in. Therefore, you must define how to filter and correlate measurement sources.

**High throughput does not mean good performance** if error rates, p99 latency, or timeout counts increase. During load testing, report both successful throughput and total completed operations, while tracking error rates separately.

### 2.3. "LDAP Request Count" Can Be Counted in Multiple Ways

| Unit Counted | Example | Does It Represent Actual LDAP Requests? |
|---|---|---|
| HTTP request | `GET /users/u1001` | No; may involve zero or multiple LDAP operations |
| Repository call | `findByUid(...)` | Not necessarily; one method does not guarantee exactly one protocol operation |
| `LdapTemplate` call | `find(query, Person.class)` | Only measures client API-level calls; there may also be binds, referrals, pages, retries |
| LDAP search operation on the wire | Search request per LDAP protocol | Yes, for the **search** operation type |
| LDAP bind/modify/add/delete/compare/modifyDN | Other protocol operations | Yes, but you must agree on whether they are included in the total |
| Entries found | `nentries=400` | No; a single search can return many entries |
| Server log lines | One SEARCH line and one RESULT line | No; these may be two lines for the same operation |

One **LDAP search** can return 0, 1, or thousands of entries; the entry count and the search request count are two different numbers. With LDAP-side paging, the client typically issues **one search request per page**. If a search triggers referrals to other servers or retries on failure, the total number of operations across all servers can also be higher than the number of Java calls.

Name metrics after the exact entity being counted, such as `ldap.client.logical.calls` and `ldap.server.search.operations`, rather than vague names like `ldap.requests`.

## 3. Define Measurement Boundaries and Break Down Latency by Layer

For a Java application, choose at least three measurement boundaries:

1. **End-to-end API:** from when the request arrives at the application until the response completes. Includes business logic, LDAP, and serialization.
2. **LDAP client call:** wraps the repository or `LdapTemplate` call; includes client-side processing, connection acquisition if any, network communication, waiting for the server, and ODM mapping.
3. **LDAP server operation:** the time the server spends processing the search/modify according to the server's measurement mechanism. Does not necessarily include full network RTT and application-side result mapping time.

```text
|<---------------------- API latency ---------------------->|
   auth            business logic         serialize response
                    |<--- LDAP client latency --->|
                      acquire context / connection
                      |<-- network + server + network -->|
                                |<server time>|
                                map LDAP entry → Java object
```

The diagram only illustrates the timing components; individual steps can overlap or interleave. If you only measure `LdapTemplate.find(...)`, you can tell that the application-side LDAP call is slow, but **you cannot yet conclude that the LDAP server is slow**. You need to cross-check server processing time, connection counts, network status, and JVM profiling.

When measuring an operation in Java code, prefer a **monotonic** clock (`System.nanoTime()` or a `Micrometer Timer`) rather than subtracting `System.currentTimeMillis()`, because wall-clock time can be adjusted. For logs across multiple hosts, synchronize system clocks and use a correlation ID; timestamp differences are inaccurate if clocks drift.

## 4. Instrument Spring Data LDAP at the Application Level

Suppose the directory has `inetOrgPerson` entries under `ou=people,dc=example,dc=org`, and the application configures `LdapContextSource` with base `dc=example,dc=org`. A minimal ODM entity:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(objectClasses = {"inetOrgPerson"})
public class DirectoryPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    public DirectoryPerson() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) { this.commonName = commonName; }
}
```

Measure query execution time with **Micrometer `Timer`**:

```java
import java.util.List;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class DirectoryLookupService {
    private final LdapTemplate ldapTemplate;
    private final MeterRegistry metrics;

    public DirectoryLookupService(LdapTemplate ldapTemplate,
                                  MeterRegistry metrics) {
        this.ldapTemplate = ldapTemplate;
        this.metrics = metrics;
    }

    public List<DirectoryPerson> findByUid(String uid) {
        Timer.Sample sample = Timer.start(metrics);
        String outcome = "error";

        try {
            LdapQuery ldapQuery = query()
                    .base("ou=people")
                    .where("uid").is(uid);

            List<DirectoryPerson> people =
                    ldapTemplate.find(ldapQuery, DirectoryPerson.class);

            outcome = "success";
            return people;
        } finally {
            sample.stop(metrics.timer(
                    "ldap.client.logical.duration",
                    "operation", "search_by_uid",
                    "outcome", outcome));
        }
    }
}
```

Each time the method finishes, `Timer` records the **measurement count**, **total time**, and distribution data according to the metrics system configuration. To obtain p95/p99 from the monitoring system, configure histograms/SLOs appropriate for the backend in use; not every exporter provides percentiles by default.

Here, the `operation=search_by_uid` tag indicates the **operation type**; `outcome` distinguishes success/error. Do not attach raw `uid`, DN, email, or full filter values directly as metric tags: they contain sensitive information and create **very high cardinality**. Also, never log bind passwords verbatim.

**Limitation of this measurement:** `Timer.count()` is the number of measured calls to `findByUid`, **not** the actual number of LDAP search/bind operations on the network. To confirm the protocol request count, use the other data sources in the next section.

Measuring repositories is similar: place the `Timer` in the service calling `LdapRepository`. For finer breakdown, instrument a shared LDAP access layer, while avoiding double-counting when one service calls multiple methods in the same layer. Do not arbitrarily replace Spring LDAP infrastructure with custom wrappers if doing so alters connection handling, transactions, or exceptions.

## 5. Count Actual LDAP Operations: Reconciling Client and Server Sides

When the question is **"How many LDAP search/bind/modify operations did 1,000 business requests generate?"**, you need reliable counts from the LDAP communication path:

| Observation Source | What You Get | Limitations to Know |
|---|---|---|
| LDAP server access logs | `SEARCH`, `BIND`, `MODIFY` operations, results, error codes, possibly timing | Log syntax and capabilities vary by server; must filter by client/window |
| Directory counters/monitoring | Operation rate, connection counts, errors, server resources | May only be server-wide totals without per-application tags |
| LDAP client-layer instrumentation | Operations sent, retries, paging, referrals if captured properly by the tool | Interception capabilities depend on library/provider; API wrappers do not always see protocol operations |
| Network capture | Connections, sizes, and transfer timing | With LDAPS/StartTLS, protocol payloads are encrypted; search/bind cannot be read from encrypted packets alone |
| Application traces | Relationship between HTTP requests and logical LDAP calls, duration of each span | Reflects real LDAP request count only if instrumentation truly captures each protocol operation |

For example, on **OpenLDAP** with an appropriate statistics logging level enabled, the server can log events showing `conn`, `op`, `SEARCH`, and `RESULT`. Two lines with the same `conn/op` typically describe **one** search and its corresponding result; do not sum both as two requests. On Active Directory, 389 Directory Server, or other products, field names, log configuration, and completeness differ. Use the observability features supported by your specific server.

For more accurate counts, follow these steps:

1. Choose a clear **time window**, such as 10 minutes of steady load after warm-up.
2. Distinguish clients/applications by bind account, network address, connection, or system-supported correlation. If multiple applications share an account/IP, filtering by account/IP alone can still be inaccurate.
3. Count **operations** by type using the operation identifier in logs or appropriate counters; deduplicate result records against request records.
4. If there are multiple replicas, referrals, or LDAP proxies, aggregate across all relevant servers; a single server might not see all requests.
5. Compare against the number of business requests and logical LDAP calls in the same window. Account for background traffic and other reconciliation jobs.
6. Sanity-check the numbers: does the search count match the lookup strategy? Are there unusually many `BIND` operations? Are result paging or retries increasing the operation count?

**Distinguish `bind` from "user login":** An LDAP bind is an authentication/connection operation to the directory. A connection pool may bind when creating connections; an application may authenticate users via a dedicated bind or use another mechanism. Therefore, the number of LDAP binds does not necessarily equal the number of times users click sign-in.

### Example of an Auditable Reconciliation Table

Suppose a test runs for exactly 60 seconds with application traffic isolated:

| Count in the Same Window | Illustrative Value |
|---|---:|
| Completed HTTP requests | 1,200 |
| Recorded `findByUid` calls | 1,200 |
| LDAP search requests to relevant servers | 2,400 |
| LDAP bind requests | 80 |
| Other LDAP operations | 20 |
| Total LDAP operations | 2,500 |
| LDAP operations / HTTP request | ~2.08 |
| LDAP search operations / `findByUid` call | 2.0 |

**Do not jump to conclusions:** `2.0 search/call` is a clue worth investigating, not proof that `findByUid` itself runs two searches. Other searches in the same HTTP request, paging, group lookups, retries, or unisolated background traffic can all produce that ratio. Use tracing/correlation and log inspection to attribute each operation accurately to its source.

## 6. Measure Throughput and Latency Under Increasing Load

A single measurement from a development environment only reflects timing under current conditions. To understand performance under realistic load, design a repeatable experiment:

**Environment setup:**

- Use a test directory with **schema, tree size, objectClasses, indexes, group sizes, and ACLs** close to the production environment. Keep real passwords and personal data out of the test dataset.
- Document the application version, JVM, `LdapContextSource` configuration, base DN, filter, search scope, connection pooling, TLS, number of replicas, and LDAP server size/time limits.
- Separate queries that **find 1 entry**, **find nothing**, and **return multiple entries**; test data must be representative to avoid measuring entirely against a single cached entry.
- Separate read-only operations from writes. Only test `add`/`modify`/`delete` against datasets and directories designated for testing.

**Illustrative load scenario:**

| Phase | Generated Load | Suggested Duration | Goal |
|---|---|---|---|
| Warm-up | Low, steady load | Several minutes | Stabilize JIT, connection pool, and caches |
| Baseline | 1–5 business requests/s | Enough samples | Establish reference numbers when the server is unsaturated |
| Ramp-up | 10, 20, 40 requests/s (example) | Long enough per step | Observe how p95/p99, errors, and throughput change |
| Target load | Expected operating level | Several continuous minutes | Verify SLO compliance at target load |
| Recovery | Drop load back to baseline | Enough time | Verify timeouts/queues and resources recover |

The levels above are only **examples**, not universal defaults for every directory. Duration and load levels must match environment capacity, business targets, and operational limits.

At each load level, record separately: issued requests, completed requests, successes, errors, successful throughput, end-to-end p50/p95/p99, LDAP client p95 duration, LDAP operation count, operations/business request ratio, and application/LDAP server resources. As load increases, you may see concurrent requests rise while throughput plateaus and p99 and timeouts keep climbing — a sign that the system is hitting a bottleneck.

Do not compare two runs if one uses fresh connections and the other uses a warm pool, or if one looks up a single user while the other queries a group with thousands of members, without explicitly noting those differences.

## 7. Query Design Directly Affects Request Count and Latency

### 7.1. Search Base and Search Scope

LDAP locates entries in the tree by DN, base, and search scope. With a context base configured as `dc=example,dc=org`, a query:

```java
LdapQuery ldapQuery = query()
    .base("ou=people")
    .where("uid").is(userInput);
```

targets the search region `ou=people` relative to the context base. If the data resides in a single OU, narrowing the base can reduce the entries examined. `ONELEVEL` scope scans only immediate child entries; `SUBTREE` scope searches the entire subtree. Choose based on the actual DN structure; too narrow a scope can miss entries, while too broad a scope can increase cost.

Spring LDAP's filter builder handles escaping values according to LDAP filter syntax; **do not concatenate strings** like `"(uid=" + userInput + ")"`. Beyond LDAP injection risk, an arbitrary filter can unintentionally broaden the search scope and skew measurements.

### 7.2. Indexes and Schema

A search `(uid=u1001)` can be faster on a directory with an appropriate index, but specific index behavior and optimization **depend on the LDAP server**. Verify using server metrics rather than assuming every attribute is indexed. `objectClass`, matching rules, and attribute types affect how matching works; substring/wildcard filters can be more expensive than equality filters.

Indexes do not reduce the number of LDAP requests for a lookup, but they can often reduce server processing time. Thus, when **the request count stays nearly constant while server time drops**, that is a different kind of improvement from eliminating redundant lookups.

### 7.3. N+1 Searches When Reading Groups

Suppose a user belongs to 20 groups, and the application fetches the user and then loads each group sequentially:

```text
1 user search + 20 group searches = 21 search operations (in a simple example)
```

This is the N+1 pattern at the directory query layer. Fetching groups with an appropriate filter, requesting only needed attributes as supported by the server, or adjusting the access design can reduce requests; however, you must verify ACL permissions, consistency, and result sizes. **Do not assume LDAP supports relational joins or JPA lazy loading** during ODM entry mapping.

### 7.4. Paging, Result Limits, and Multi-Valued Attributes

A query returning 5,000 entries may hit server limits or require paging; in that case **1 business call** can result in multiple search requests or multiple round trips. Measure `nentries`, page count, byte size, query count, and mapping time together.

For group entries with many `member` values, client payload and processing can be large even when only a single entry is returned. A low entry count does not mean a small payload. Different directories also have specific rules for retrieving large multi-valued attributes; do not assume all servers return all values the same way.

### 7.5. Connections, Binds, and TLS

If the application opens a connection and performs a new bind for almost every request, connection/TLS/bind overhead can dominate search cost. Connection pooling and reuse can help, but you must also measure active connections, pool wait time, timeouts, bind count, and server connection limits.

**Do not disable LDAPS/StartTLS or skip certificate validation just to get nicer benchmark numbers** and then use those results as an operational baseline. Connection security is part of real-world load conditions.

## 8. Separate Errors from Slowness and Avoid False Conclusions

LDAP can return errors due to schema, DN, filter, timeout, ACL, or connection issues. Statistics that include only successful requests can hide the fact that many slow requests timed out. For each operation type, record:

```text
attempted = success + failure + cancelled/timed-out (per measurement convention)
error_rate = failure / attempted
```

Agree on how timeouts and cancellations are counted: a **Java-side timeout** does not prove the LDAP server stopped processing at the same moment; the operation may still continue on the server. Name application-side timeouts and LDAP-returned errors separately to avoid confusion.

Some common misinterpretations:

| Observation | Unsupported Conclusion | How to Verify Next |
|---|---|---|
| `findByUid` p95 increases | The LDAP server is definitely slow | Compare client latency with server time, network, and pool wait |
| 1 repository call | Definitely only 1 LDAP request | Count search/bind/paging/referral at the protocol layer |
| Server returns 2,000 entries | 2,000 requests were sent | Check operation count; one search can return many entries |
| Average latency drops | User experience improved | Check p95/p99, timeouts, error rate at equivalent load |
| Throughput rises with concurrency | Can scale indefinitely | Check saturation point, queues, errors, CPU, and connection limits |
| Search returning 0 entries is very fast | Query is optimal | Verify base DN, ACLs, filter, and test data |
| Server time is low, client time is high | LDAP is the bottleneck | Check network transfer, TLS, mapping, pool, and payload size |

When using multiple LDAP replicas, inspect **traffic and latency distribution per endpoint**. One faulty or lagging replica can push p99 up even though the overall average still looks good. If you point tests at a single endpoint while production routes through a multi-endpoint load balancer, results will not be fully equivalent.

## 9. Example of a Repeatable Experiment

Suppose the business requirement is: **at 20 API requests/s, user-lookup API p95 is under 200 ms, error rate is under 0.5%, and average LDAP searches per API request do not exceed 3**. This is an illustrative target, not a default SLO for Spring Data LDAP.

**Step 1 — Lock down the workload:** 80% lookups for existing users, 20% non-existent users; some users with 0 groups and some with many groups. Keep data fixed across runs unless testing CRUD.

**Step 2 — Measure at the application:** record `http.server.requests` (if the application is instrumented), `ldap.client.logical.duration`, response status, and service-layer timing. Use a correlation ID at the API boundary to match logs; avoid putting personally identifiable information in metric tags.

**Step 3 — Measure at the directory:** collect access logs or metrics for the test connection/account, counting search/bind/modify operations and outcomes per server. If the directory has multiple nodes, collect from all nodes.

**Step 4 — Run warm-up then steady load:** use the same scenario, same pool/TLS config, same client count, and same account set; repeat runs to observe variance. Do not substitute a single manual query for the full workload.

**Step 5 — Tabulate the results:** the following summary example uses **hypothetical numbers**:

| Metric | 5 requests/s | 20 requests/s | 40 requests/s |
|---|---:|---:|---:|
| Completed API throughput | 5/s | 20/s | 33/s |
| API p95 | 48 ms | 132 ms | 510 ms |
| API p99 | 88 ms | 245 ms | 1,200 ms |
| LDAP client p95 | 30 ms | 84 ms | 360 ms |
| LDAP searches / API request | 2.0 | 2.1 | 2.2 |
| API error rate | 0% | 0.1% | 4.0% |

According to this hypothetical data, 20 requests/s meets the p95, error rate, and search count targets; 40 requests/s fails to sustain throughput matching the offered load, while p95/p99 and errors climb. The next step is to compare server time, pool wait, search/index limits, and JVM/directory resources at 40/s to pinpoint the bottleneck. This table alone is not enough to conclude that increasing pool size or adding nodes will definitely solve the issue.

## 10. Checklist Before Reporting Results

A Spring Data LDAP performance report is verifiable by others if it states:

1. **Goal:** business operation, SLO, and reason for measuring (slowness, errors, directory cost).
2. **Environment:** app/JVM, Spring Data LDAP and directory versions, schema/indexes, entry count, OUs, TLS, pooling, network, and replicas.
3. **Workload:** found/not-found ratio, filtered attributes, group sizes, client count, concurrency, warm-up/steady-state durations.
4. **Metric definitions:** latency boundaries, counted operation types, throughput calculation, error calculation, and percentile aggregation.
5. **Data sources:** application metrics, directory access logs/counters, trace/correlation, timestamps, and traffic filtering method.
6. **Results:** p50/p95/p99, successful throughput, error rate, LDAP operations by type, operations/business request, server time, and resource usage.
7. **Limitations:** unisolated background traffic, missing logs, clock skew, small sample size, single-replica testing, filters differing from real workload, or cache-dependent workload.
8. **Hypotheses to test:** e.g., eliminating repeated group lookups, narrowing search scope, adding server-appropriate indexes, or tuning the connection pool — measuring each change again under identical conditions.

**Self-check questions:**

- `findByUid()` returns one entry, yet logs show three searches. List at least three possible causes and how to distinguish them.
- Why can't repository `Timer.count()` replace LDAP access logs when you need the protocol request count?
- A run has p50 = 15 ms and p99 = 2 s. What issues can reporting only the average time hide?
- If increasing concurrency from 20 to 100 yields only a slight throughput gain, which metrics should you inspect before adjusting the pool?
- In queries taking user input, why should you use the filter builder and restrict base/scope before optimizing for speed?

**Remember:** measuring **time per business operation**, **business operations completed per second**, and **actual LDAP operations on the server** are three distinct tasks. Spring Data LDAP provides repositories and `LdapTemplate` to read/write entries via DN, `objectClass`, schema, and LDAP filters; Java instrumentation tells you logical call duration, while directory logs/counters verify protocol operation counts. Only by combining these sources under the same workload can you optimize the true root cause and confirm improvements with data.
