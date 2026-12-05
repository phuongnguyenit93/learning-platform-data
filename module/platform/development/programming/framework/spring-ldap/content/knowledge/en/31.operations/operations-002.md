# Connect, Read, and Response Timeouts in Spring LDAP

## 1. Operational Context: Why Can an LDAP Query "Hang"?

An application using Spring LDAP often needs to query the directory for logins, employee lookups, group resolution, or entry updates. When an LDAP server is slow or the network is disrupted, an LDAP operation can occupy an HTTP worker thread longer than the API's time budget. Configuring timeouts at the wrong layer easily leads to paradoxical situations: the service has already returned an error to the user while the thread keeps waiting on LDAP, or TCP connects quickly yet the search still drags on.

This lesson in the **Operations** section of **SPRING_LDAP** focuses on configuring and verifying three concepts:

- **Connect timeout:** the budget for establishing a new TCP connection to the LDAP server.
- **Read timeout:** the wait interval for data returned from LDAP over the socket; in Java JNDI, this is the configuration typically used to prevent waiting indefinitely for a response.
- **Response timeout / operation deadline:** the deadline the application or business task accepts for receiving **the entire result**. In Spring LDAP using JNDI, this is not a single standalone JNDI property named `response.timeout`.

The goal is to know how to configure `ContextSource`/`LdapTemplate`, set search limits, test over LDAPS/StartTLS, recognize pooling effects, handle errors, and measure latency safely. Examples use Spring Boot 3.x, Java 17+, Spring LDAP, and a model with a server at `ldaps://ldap.example.org:636`.

## 2. Properly Distinguishing the Scope of the Three Timeout Types

| Concept | When Does Counting Start? | Where Is It Typically Configured? | What Is *Not* Guaranteed? |
| --- | --- | --- | --- |
| Connect timeout | When the client attempts to open a new TCP connection | JNDI `com.sun.jndi.ldap.connect.timeout`, in milliseconds | Does not bound total time for bind, search, TLS handshake, or multiple retries |
| Read timeout | When JNDI waits for data/responses on the LDAP connection | JNDI `com.sun.jndi.ldap.read.timeout`, in milliseconds | Not the total deadline for a multi-response search or a chain of operations |
| Search time limit | When executing a search query | `SearchControls.setTimeLimit(...)` or LDAP server limits | Does not cover DNS, TCP, bind, or all application processing |
| Response deadline | When a request or business operation starts | At the service/API layer, job, gateway, async boundary, or time-limiter tool | Does not automatically cancel blocking LDAP I/O if lower layers do not support cancellation |
| Pool borrow timeout | When waiting to borrow a connection from a pool | Depends on the pooling library and pool configuration | Not controlled solely by JNDI connect/read timeouts |

In the JDK's common JNDI LDAP provider, the two primary properties are:

~~~properties
com.sun.jndi.ldap.connect.timeout=1000
com.sun.jndi.ldap.read.timeout=2500
~~~

These values are in **milliseconds**. They apply to JNDI operations that match the provider's mechanics; they should not be treated as a single countdown timer wrapping everything from API entry to HTTP response. Without timeouts configured, waiting phases can drag on for a very long time depending on OS, JDK, LDAP server, and network layer settings.

### 2.1. Viewing a Request Along a Timeline

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["Select endpoint / DNS"]
    B --> C["TCP connect"]
    C --> D["TLS + LDAP bind"]
    D --> E["LDAP search"]
    E --> F["Receive responses"]
    F --> G["Data mapping / HTTP response"]
~~~

Each arrow is a stage that can fail. Just because **TCP connect** completes in 20 ms does not mean **LDAP search** will return results within 2 seconds. If search results arrive in multiple batches, each time data arrives on the socket, progress can continue; `read.timeout` does not inherently force total elapsed time from A to G to be less than its value.

For example:

1. TCP connect takes 100 ms.
2. Bind/TLS takes 500 ms.
3. The server sends data chunks every 1,500 ms while the client sets a 2,000 ms read timeout.
4. The request can still take 6 seconds or longer because no single individual read wait exceeds 2,000 ms.

Therefore, "read timeout = 2 seconds" does not equal "every LDAP API call finishes under 2 seconds."

## 3. Configuring Connect and Read Timeouts via ContextSource

Spring LDAP provides `ContextSource` to create/close LDAP contexts and `LdapTemplate` to perform searches or entry modifications. With `LdapContextSource` using JNDI, you can pass both timeout settings in the JNDI environment when initializing the bean.

### 3.1. Application Configuration

~~~yaml
# application.yml
app:
  ldap:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    user-dn: uid=svc-directory-reader,ou=service,dc=example,dc=org
    password: ${LDAP_SERVICE_PASSWORD}
    connect-timeout-ms: 1000
    read-timeout-ms: 2500
~~~

Store passwords in a secret manager or environment variables; do not commit real passwords. LDAPS requires a valid server certificate and a trusted truststore. This example does not use negative or unlimited timeouts as defaults.

### 3.2. Spring LDAP Configuration

~~~java
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryLdapConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.user-dn}") String userDn,
            @Value("${app.ldap.password}") String password,
            @Value("${app.ldap.connect-timeout-ms}") int connectMs,
            @Value("${app.ldap.read-timeout-ms}") int readMs) {

        if (connectMs <= 0 || readMs <= 0) {
            throw new IllegalArgumentException("LDAP timeouts must be positive");
        }

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(userDn);
        source.setPassword(password);
        source.setPooled(false);

        source.setBaseEnvironmentProperties(Map.of(
                "com.sun.jndi.ldap.connect.timeout",
                Integer.toString(connectMs),
                "com.sun.jndi.ldap.read.timeout",
                Integer.toString(readMs)));

        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
~~~

**How the code works:**

- `setBaseEnvironmentProperties` adds properties to the JNDI environment when Spring creates an LDAP context. Place them on the exact `ContextSource` the application actually uses.
- `connect.timeout` applies when the provider needs to create a new connection; `read.timeout` guards waits for LDAP responses across operations such as bind/search.
- `setPooled(false)` makes new connections easy to observe in the example. In an application using pooling, configuration will also need to be checked at the pool layer.
- Because `LdapContextSource` is a Spring-managed bean, initialization lifecycle is handled by the container. If instantiating outside Spring, ensure the proper initialization step is called per the `ContextSource` API.
- When declaring `ContextSource` manually, check interactions with Spring Boot LDAP auto-configuration and injection points if the project has multiple `ContextSource` beans.

**Note on TLS configuration:** TCP connect timeout does not replace TLS verification, nor is it an absolute guarantee for the entire TLS handshake. Monitor certificate, hostname, and truststore errors independently from connect/read wait failures. With StartTLS, enforce TLS before sending bind credentials; do not allow fallback to binding over an unencrypted channel.

## 4. Timeouts in Searches: SearchControls, Filters, and Responses

Even with a read timeout configured, an unbounded search query can return thousands of entries, span many response batches, and consume CPU/heap while mapping data. `SearchControls` lets you specify scope, returned attributes, entry count limits, and a search-specific time limit.

~~~java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;

public class DirectoryLookupService {
    private final LdapTemplate ldapTemplate;

    public DirectoryLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findUid(String userProvidedUid) {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"uid"});
        controls.setCountLimit(10);
        controls.setTimeLimit(1500); // milliseconds; limit for the search

        String filter = new EqualsFilter("uid", userProvidedUid).encode();

        return ldapTemplate.search(
                "ou=people",
                filter,
                controls,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("uid").get());
    }
}
~~~

Key decisions:

- **Restrict base DN:** search only within `ou=people` rather than scanning the entire tree.
- **Limit data:** fetch only `uid` and at most 10 results; choose the actual limit based on business requirements.
- **Safe filtering:** `EqualsFilter` encodes the value placed into the filter, avoiding direct string concatenation from user input.
- **Search time limit:** `setTimeLimit(1500)` supplies a search time limit enforced according to the JNDI provider and LDAP server. Expiration behavior may be an exception or partial results; handle it according to the business contract.
- **Attribute checks:** the mapper above assumes returned entries always have `uid`. In production systems, handle missing attributes if schema/ACLs allow it so a `NullPointerException` does not mask the real cause.

### 4.1. Why SearchControls.timeLimit Is Not Yet a Response Deadline

Search time limits and response read timeouts serve different purposes. The search time limit targets **search execution**; read timeout guards waiting for data on the connection. An API may perform several other steps: acquiring a token, reading groups, looking up individual DNs, calling downstream services, and mapping results. If a request makes three sequential LDAP calls and each uses nearly the full read timeout, exceeding the API budget is entirely possible.

The LDAP server can also enforce server-side `timeLimit`/`sizeLimit` settings, often based on configuration and the bind DN's privileges. Server-side limits should be viewed as an additional guardrail, not a replacement for limits set by the client and business layer.

### 4.2. Different Types of Responses

In LDAP, a search can consist of multiple `SearchResultEntry` and `SearchResultReference` messages ending with `SearchResultDone`. Other operations such as bind or modify receive a single terminal response. Thus, "fast response" can mean very different things:

| Metric | What Is Being Measured | Suitable For |
| --- | --- | --- |
| First response latency | Time to the first LDAP response | Analyzing delays before the server starts returning data |
| Search completion latency | Time to the terminal response and complete search results | Searches, paging, statistics |
| End-to-end LDAP operation latency | From before borrowing a connection until results are received and processed | Health checks, service methods |
| HTTP/API response latency | From when the HTTP request arrives until the application sends the response to the client | User and gateway SLOs |

If a team needs a "response timeout" for a business flow, it must first specify **which response** and the **start/end points** of the measurement.

## 5. Setting Time Budgets According to Application SLAs

Suppose an API needs to respond within about **3 seconds**. One initial baseline to measure and refine:

| Layer | Example Value | Meaning |
| --- | ---: | --- |
| Gateway / HTTP request budget | 3000 ms | Client-side or gateway limit |
| Internal API deadline | 2700 ms | Leaves margin for serialization and network transit |
| LDAP connect timeout | 600 ms | Bounds overly slow TCP connects |
| LDAP read timeout | 1600 ms | Bounds a single excessively long LDAP response wait |
| LDAP search time limit | 1200 ms | Caps a single search operation |
| Pool borrow timeout (if any) | 300 ms | Caps waiting for an available connection |

**This is an example budget, not a formula guaranteeing total duration will be at or below 2,700 ms.** Connect/read timeouts do not share the same start point, may repeat across connections/reads, and do not cover all processing; pool borrow behavior also depends on the library. Business-layer deadlines are only useful when lower-level operations also honor appropriate timeouts or cancellation mechanisms.

If a single HTTP request may query LDAP multiple times, track **remaining time** rather than granting the full budget to every call:

~~~text
remaining = deadline - now
if remaining <= 0: stop before sending a new LDAP request
for each LDAP call:
    choose timeouts within remaining budget
    execute safely
    recompute remaining after call
~~~

This is **pseudocode**, not a built-in `LdapTemplate` API. A time limiter running on another thread may return a timeout to the caller while the underlying LDAP thread continues waiting on the socket. Therefore, do not treat `CompletableFuture.orTimeout`, `Future.get(timeout)`, or HTTP timeouts as a reliable way to abort blocking JNDI I/O. Controlling total latency requires coordinating timeouts across the LDAP provider, pool, search, application layer, and retry counts.

**Retry principle:** retry only when the error is likely transient and business semantics permit it. Read searches may be retried within the remaining budget; modify/add/delete operations require evaluating idempotency and the possibility that the server executed the write before the client timed out. Never automatically resend a write without a state-verification and deduplication strategy.

## 6. Timeouts and Common Surprises

### 6.1. TLS and DNS

- DNS lookup may be governed by separate OS or resolver timeouts; do not assume `connect.timeout` reliably bounds the entire DNS phase.
- TLS handshake, certificate verification, and bind responses can add latency after TCP opens. During testing, separate socket-open time from bind-response time.
- With LDAPS, verify the CA chain and hostname. With StartTLS, upgrade to a secure channel before sending credentials. Never "fix" timeouts by skipping certificate verification.
- When multiple endpoints or referrals exist, each subsequent connection can consume its own time. Limit referrals and follow them only to trusted servers if required.

### 6.2. Connection Pooling

When using a pool, a call may **not open a new TCP connection** and instead borrow an existing one:

1. Acquire a connection from the pool — may wait up to the pool borrow timeout.
2. If the connection was closed by a firewall or server while idle, the first operation may fail during the read phase.
3. The pool needs connection validation, broken-connection eviction, idle time limits, and appropriate pool sizing.
4. Timeout settings on already-open connections are not guaranteed to update merely by changing configuration; verify context lifecycle and pool rotation plans.

`LdapContextSource.setPooled(true)` relates to JNDI connection pooling, whereas `PoolingContextSource` (if used by the project) has its own borrow/return and validation settings. Do not confuse `read.timeout` with pool borrow timeout. When using StartTLS, check the limitations of the corresponding pooling mechanism; do not assume every pooling mode is safe or compatible with StartTLS.

### 6.3. Paged Searches, Referrals, and Large Result Sets

- **Paged search** consists of multiple request/response round trips; a per-page timeout does not bound the entire session.
- **Referrals** can add connections to other servers, each with different latency and TLS/ACL policies.
- **Large payloads** slow down entry-to-object mapping and result transfer. Do not attribute all of this time to the LDAP server.
- **Broad search scopes** or unindexed filters can create server-side delays even on a healthy network.

## 7. Observing and Diagnosing Timeouts

When calling LDAP, measure duration with a monotonic clock such as `System.nanoTime()`, not differences between two wall-clock timestamps. Metrics should include counts, error rates, and p50/p95/p99 by operation type. Do not log passwords, sensitive LDAP attributes, or full DNs unless required for investigation.

~~~java
long started = System.nanoTime();
String outcome = "success";
try {
    return directoryLookupService.findUid(userProvidedUid);
} catch (RuntimeException ex) {
    outcome = "error:" + ex.getClass().getSimpleName();
    throw ex;
} finally {
    long elapsedMs =
            java.util.concurrent.TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started);
    // Emit metric tagged with operation, outcome, elapsedMs.
    // Do not use uid values or full DNs as metric tags.
}
~~~

The snippet above illustrates wrapping a call inside a method **with the corresponding return type**; the `outcome` variable should be recorded by the actual metrics/logging system. For services running on a thread pool, also measure **queue wait time before execution**, since resource contention wait time does not show up in the LDAP method's own latency.

| Symptom | Possible Cause Group | Next Check |
| --- | --- | --- |
| Error immediately on opening connection | DNS, wrong endpoint, firewall, LDAP server not listening | Check host/port, TCP logs, connect latency |
| Connects successfully but bind receives no response | Overloaded server, TLS/bind handshake, packet loss | Check TLS, bind result, `read.timeout`, and server logs |
| Search runs long then times out | Unindexed filter, broad search scope, overloaded server | Inspect base DN, scope, filter, server search logs |
| Occasional timeouts after idle periods | Dead pooled connections, NAT/firewall idle timeout | Check validation, eviction, keepalive, and pool config |
| Short individual operations yet slow HTTP API | Chained LDAP calls, pool wait, retries, JSON mapping | Trace the full request and count LDAP round trips |
| Client times out while server keeps processing | Gateway deadline shorter than the LDAP task | Compare deadline, search time limit, and query cancellation |
| Occurs only after CA/certificate change | Wrong TLS truststore/hostname/chain | Verify certificates and TLS errors; do not blindly raise timeouts |

Some failures may surface as `javax.naming.CommunicationException`, `javax.naming.NamingException`, or corresponding Spring LDAP translated exception types. Exceeding search limits can produce time-limit errors, server-limit errors, or partial results. **Do not classify solely by exception class name**: inspect root cause, failure timing, LDAP result codes if available, and server metrics.

### 7.1. Relationship to Health/Readiness

Health checks should use a small query to a stable entry, bounded timeouts, and a sufficiently low frequency. Do not put large tree scans in a readiness probe. When LDAP is a hard dependency for core requests, readiness can reflect LDAP status; however, liveness should not fail solely due to temporary LDAP downtime, to avoid restart loops. Trigger alerts based on **sustained error rates and latency** rather than a single slow sample.

## 8. Hands-On Practice with a Test LDAP Environment

Before testing, set up a test LDAP server with valid TLS, a read-only test account, a base DN, and dummy entries. Use dummy data and safe search operations; never deliberately slow down or disrupt a production directory.

### 8.1. Verifying the Normal Path

~~~bash
# Bind over LDAPS, prompting interactively for the password to avoid putting secrets in shell history.
ldapwhoami -x -H ldaps://ldap.example.org:636 \
  -D "uid=svc-directory-reader,ou=service,dc=example,dc=org" -W

# Small search, base scope, retrieving only the required attribute.
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "uid=svc-directory-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=health,dc=example,dc=org" -s base \
  "(objectClass=*)" ou
~~~

These commands are independent of the Java application's timeouts. They are useful for verifying DNS/TLS/bind/ACLs, but do not prove that `ContextSource` configuration has taken effect. You must run the application to measure JNDI timeouts.

### 8.2. Test Matrix

| Case | Scenario | Expected Observation |
| --- | --- | --- |
| T1 | Test LDAP running, normal network | Bind/search succeed; metrics within normal range |
| T2 | TCP cannot be established to test endpoint | Bounded failure at connect layer; actual time depends on network |
| T3 | TCP connects, but test server delays LDAP response | Response wait hits read timeout; record duration and error type |
| T4 | Test query intentionally slow via test dataset/index | Search time limit or read timeout, depending on server response |
| T5 | Test pool returns a closed idle connection | Failure on borrow/read, then pool evicts broken connection |
| T6 | Single API calls LDAP multiple times sequentially | HTTP latency can exceed a single read timeout; measure end-to-end |
| T7 | Gateway deadline shorter than LDAP operation | Client receives timeout while underlying work may continue |
| T8 | Misconfigured TLS truststore in test environment | Separate certificate/SSL error; raising timeouts does not make connection valid |

You can use a network proxy in a lab to simulate latency or disconnects, such as Toxiproxy or Linux traffic control. Make tests time-bounded and restore state after each case. A server hanging indefinitely during a test is not a valid baseline for running subsequent cases on the same pool.

### 8.3. Budget Calculation Exercise

An API calls LDAP sequentially:

- Acquiring a connection takes 100 ms.
- Bind and first search take 900 ms.
- Second search takes 1,400 ms.
- Mapping/serialization takes 250 ms.

**Total duration is roughly 2,650 ms.** If the API SLA is only 2,000 ms, each individual operation can easily fit within `read.timeout=1500ms` while the API still violates its SLA. Propose ways to reduce query count, enforce an operation deadline before each call, optimize filters/indexes, and allocate the budget to meet the SLA.

One approach is to skip initiating the second search when remaining budget is insufficient, reduce round trips by fetching the needed attributes in the first query, or use controlled caching. Verify data correctness and cache expiration policies if the feature relies on group or access-permission data.

## 9. Pre-Production Checklist

- [ ] Clearly defined which timeouts govern TCP connect, socket read, search time limit, pool borrow, and API deadline.
- [ ] All critical timeouts configured in a consistent unit (milliseconds) with positive, finite values.
- [ ] LDAP uses LDAPS or mandatory StartTLS with CA/hostname verification.
- [ ] Searches restrict base DN, scope, attributes, result count, and use index-friendly filters.
- [ ] Logs/metrics track elapsed time by operation type, retry count, and error category without logging secrets or sensitive LDAP data.
- [ ] Verified actual timeout behavior in a lab for both unreachable TCP endpoints and servers holding connections open with slow responses.
- [ ] Verified pool connection validation, broken-connection eviction, and borrow wait limits.
- [ ] Confirmed overall endpoint/API latency fits within the SLO and handles deadline expiration cleanly.
- [ ] Retries apply only to safe operations within a retry budget, avoiding load amplification on a degraded LDAP server.
- [ ] Readiness/alerts reflect real dependencies; do not restart the entire application when LDAP is merely temporarily slow.

When operating **Spring LDAP**, setting `connect.timeout` and `read.timeout` is the foundation for preventing indefinite waits. A business-meaningful **response deadline** must be designed at the appropriate layer based on LDAP call count, connection borrow time, search limits, TLS, and observed end-to-end latency.
