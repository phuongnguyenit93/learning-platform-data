# Preparing for When the Directory Is Slow or Unavailable

In **Spring Data LDAP**, applications typically depend on one or more directories to look up users, groups, organizational info, or identity data. When LDAP responds slowly, loses connectivity, rejects binds, or exhausts resources, failures can cascade into APIs, thread pools, and connection pools, ultimately slowing down the entire application.

Production deployments must plan in advance how the application **detects incidents, bounds wait times, isolates load, degrades gracefully, and recovers**. Simply adding a fallback URL or raising timeouts does not solve every failure mode. An LDAP server may accept TCP connections without returning results; a pool may run out of contexts even when the server is healthy; a replica may connect cleanly while holding unsynced data.

This lesson belongs to the **Deployment** chapter and guides you in building an operational plan for Spring Data LDAP applications when the directory is slow or unavailable. Key focus areas:

1. Distinguish timeouts across JNDI, LDAP search, connection pools, and HTTP.
2. Configure finite timeouts, bounded pools, and appropriate concurrency.
3. Use readiness/liveness probes properly; avoid cascading restarts during LDAP incidents.
4. Apply circuit breakers, bulkheads, and bounded retries.
5. Design degraded modes, caching, and fail-closed policies for authentication/authorization.
6. Prepare failover, graceful shutdown, observability, and runbooks.
7. Test network faults, TLS errors, pool exhaustion, slow servers, and recovery.

## 1. Identify the Exact Failure Mode

“LDAP down” is far too vague. Each failure mode calls for a different response:

| Scenario | Symptom | Impact |
| --- | --- | --- |
| DNS fails to resolve hostname | Unknown host, DNS timeout | Cannot locate endpoint |
| TCP connection refused | Connection refused | Host/port not listening or blocked by firewall |
| TCP packets dropped/blackholed | Connect timeout | Threads block until connect timeout expires |
| TLS handshake/certificate error | `SSLHandshakeException`, trust/hostname error | Cannot establish secure channel |
| Bind rejected | `AuthenticationException`, invalid credentials | Wrong credentials, account, or policy |
| LDAP server accepts TCP but never replies | Read timeout | Operation can hang until read timeout expires |
| Overly broad search or overloaded server | `TimeLimitExceeded`, rising latency | Higher latency and resource exhaustion |
| Results exceed limit | `SizeLimitExceeded` | Data may be incomplete |
| Pool has no free contexts | Waiting to borrow context, pool exhausted | Requests stall even if the server is healthy |
| Unsynced replica | Stale or inconsistent reads | Read-after-write or authorization may be wrong |
| Referral points to unreachable server | `PartialResultException` or referral failure | Partial search failure |
| Directory recovers while old connections are broken | Errors on pooled contexts | Initial post-recovery requests may still fail |

Separate **reachability**, **bind capability**, **search capability**, **result completeness**, and **data freshness**. A passing TCP check only proves the port accepts connections; it does not prove LDAP bind/search works properly.

### 1.1. How Failures Cascade

```text
Slow LDAP server
      |
      v
LDAP operations hold threads long
      |
      v
HTTP requests wait on LDAP
      |
      v
Tomcat/Jetty request threads saturate
      |
      v
Other requests queue and time out
      |
      v
Retries amplify load and exhaust pools
      |
      v
Entire application degrades
```

The operational goal is to **break this propagation chain**: bound every wait, bound concurrent operations, never retry infinitely, and decide explicitly which features can keep running when the directory fails.

## 2. Designing a Time Budget from Request to LDAP

An HTTP request has an overall deadline. Inner LDAP operations must have tighter limits so the application still has time to map results, log, and return a response.

Illustrative budget for a profile lookup endpoint:

```text
HTTP request deadline                         2,500 ms
|
|-- Wait for LDAP pool                         <= 200 ms
|-- Connect / TLS / bind (if new connection)   <= 500 ms
|-- LDAP response read                         <= 1,200 ms
|-- Map result + build HTTP response            <= 200 ms
|
+-- Safety margin                              >= 400 ms
```

These numbers only illustrate how to slice a budget; measure real latency, directory SLAs, and ingress/gateway timeouts before choosing production values.

Not every operation executes every step above. With a connection pool, requests may borrow an existing context; on a new connection, connect/TLS/bind occur. With multiple URLs, trying each endpoint can add up. If one request makes multiple LDAP calls, budget across all operations and retries combined.

### 2.1. Five Limits to Distinguish

| Limit | Controlled By | Unit | What Does It Bound? |
| --- | --- | ---: | --- |
| Connect timeout | JNDI LDAP provider | ms | Time to establish a connection to an endpoint |
| Read timeout | JNDI LDAP provider | ms | Time waiting for an LDAP response |
| Search time limit | JNDI `SearchControls` / LDAP query | ms | Server-requested search processing limit |
| Pool max-wait | Spring LDAP `PoolingContextSource` | ms | Time waiting for a context to return to the pool |
| HTTP/gateway deadline | Web server, reverse proxy, client | ms | Total request duration |

**One timeout does not replace the others.** For example, if an HTTP gateway cuts off requests after 2.5 seconds while JNDI read timeout is unset, the LDAP operation can keep holding an application server thread after the client disconnected.

### 2.2. JNDI Connect Timeout

With the default JDK LDAP provider, the standard environment property is:

- `com.sun.jndi.ldap.connect.timeout`
- Value is an integer string in milliseconds.
- Must be greater than 0 to enforce a finite limit.

If unset, the provider may wait for OS/TCP defaults, which can far exceed request budgets. This property is specific to the JDK LDAP provider; if using another provider, verify its property names and behavior.

### 2.3. JNDI Read Timeout

With the default JDK LDAP provider:

- `com.sun.jndi.ldap.read.timeout` bounds waiting for an LDAP response.
- Value is a string in milliseconds.
- Leaving it unset or non-positive can mean waiting indefinitely.

Read timeouts are critical when a server accepts connections yet hangs, is overloaded, or drops responses in transit. It is not the same as search time limit: read timeout is a client/provider wait limit; search time limit is a processing limit sent inside the LDAP search request.

### 2.4. Configuring Timeouts on `LdapContextSource`

Spring LDAP lets you pass JNDI environment properties via `setBaseEnvironmentProperties(...)`:

```java
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration(proxyBeanMethods = false)
public class LdapConnectionConfiguration {

    @Bean
    LdapContextSource ldapContextSource(
            LdapConnectionProperties properties) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(properties.url());
        source.setBase(properties.base());
        source.setUserDn(properties.bindDn());
        source.setPassword(properties.password());
        source.setBaseEnvironmentProperties(Map.of(
                "com.sun.jndi.ldap.connect.timeout", "500",
                "com.sun.jndi.ldap.read.timeout", "1200"));
        source.setPooled(false);
        return source;
    }
}
```

`LdapConnectionProperties` is an application-defined config class; the example omits the record declaration and property binding. Values `500` and `1200` are examples, not mandatory thresholds for every system.

Inside a Spring container, `LdapContextSource`'s bean lifecycle is managed by Spring. If instantiating sources outside the container, finish configuration and lifecycle initialization via the API before use.

**Note on property names:** the JDK LDAP provider uses `com.sun.jndi.ldap.connect.timeout` and `com.sun.jndi.ldap.read.timeout`. Never rename them to `java.naming.ldap.connect.timeout` unless documented by your provider.

### 2.5. Search Time Limit and Count Limit

An individual query can be bounded separately:

```java
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.LdapTemplate;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setCountLimit(100);
controls.setTimeLimit(800);

ldapTemplate.search(
        "ou=people",
        "(objectClass=inetOrgPerson)",
        controls,
        personMapper());
```

`setTimeLimit(800)` sets the search time limit in milliseconds in JNDI `SearchControls`; `setCountLimit(100)` caps returned entries. The server may terminate the search with a time/size limit error. Never treat a capped result set as complete if business logic requires syncing all users or memberships.

### 2.6. Multiple URLs Can Lengthen Total Connection Time

Spring LDAP allows listing multiple URLs on a `ContextSource` for failover:

```java
source.setUrls(new String[] {
        "ldaps://ldap-a.example.org:636",
        "ldaps://ldap-b.example.org:636"
});
```

URLs must represent **the same logical directory** or replicas with matching naming contexts, schemas, permissions, and semantics. Never use this URL list to combine two independent directories.

The JDK provider can try multiple URLs; connect timeout applies per attempt. Total time spent trying endpoints can therefore exceed a single connect timeout. Measure and include it in request budgets. Failover also does not guarantee fresh replica data or immediately replicated writes.

## 3. Connection Pools Must Be Bounded and Validated

Opening an LDAP connection can be expensive due to TCP, TLS handshakes, bind, and DNS. Pools reuse contexts, yet also introduce a finite resource. When a pool runs out of contexts, requests must wait or fail.

Spring LDAP provides `PoolingContextSource`. Key operational settings:

| Property | Meaning | Notes |
| --- | --- | --- |
| `maxActive` | Maximum active contexts per pool scope | Must match concurrency and server limits |
| `maxIdle` | Maximum idle contexts | Avoid holding excessive idle connections |
| `minIdle` | Minimum idle contexts | Can warm up the pool, yet opens connections eagerly |
| `maxWait` | Borrow wait duration | Must be finite; never wait indefinitely |
| `testOnBorrow` | Validate context before handing to caller | Cuts dead-context errors; adds borrow latency |
| `testWhileIdle` | Validate contexts while idle | Evicts stale contexts; requires eviction schedule |
| `testOnReturn` | Validate on context return | Can add extra LDAP operations |
| `nonTransientExceptions` | Exceptions causing context eviction | Handles `CommunicationException` by default |

Per Spring LDAP docs, the pool can validate contexts with a lightweight search; the default validator uses a ~500 ms timeout and a limit of one result. Validating every borrow adds overhead and must be balanced against latency targets. In environments with load balancer idle timeouts or firewalls dropping idle sockets, validation is helpful.

### 3.1. Never Let the Pool Wait Forever

If `maxWait` is non-positive, the pool may block indefinitely when exhausted (depending on exhausted-action settings). That ties up request threads even if JNDI read timeouts are configured.

Choose:

- Finite `maxActive`.
- Finite `maxWait` smaller than the remaining request budget.
- When exhausted, return a retryable error or HTTP 503/429 per cause and API contract.
- Never use `GROW` mode to spawn unbounded connections under load spikes.

### 3.2. Illustrative Pool Configuration

Pool APIs depend on the Spring LDAP/Commons Pool version chosen by dependency management. The snippet below illustrates core ideas; check exact setters and exhausted actions for your project version:

```java
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.ldap.pool.validation.DefaultDirContextValidator;
import org.springframework.ldap.pool.factory.PoolingContextSource;
import org.springframework.ldap.core.support.LdapContextSource;

@Bean
LdapContextSource ldapTargetContextSource(LdapConnectionProperties properties) {
    LdapContextSource target = new LdapContextSource();
    target.setUrl(properties.url());
    target.setBase(properties.base());
    target.setUserDn(properties.bindDn());
    target.setPassword(properties.password());
    target.setPooled(false);
    target.setBaseEnvironmentProperties(Map.of(
            "com.sun.jndi.ldap.connect.timeout", "500",
            "com.sun.jndi.ldap.read.timeout", "1200"));
    return target;
}

@Bean
PoolingContextSource ldapPoolingContextSource(LdapContextSource target) {
    PoolingContextSource pool = new PoolingContextSource();
    pool.setContextSource(target);
    pool.setDirContextValidator(new DefaultDirContextValidator());
    pool.setMaxActive(16);
    pool.setMaxIdle(8);
    pool.setMaxWait(200);
    pool.setTestOnBorrow(true);
    return pool;
}
```

Numbers are examples for a fixed service account. Spring manages the target bean's lifecycle before injecting it into the pool; the pool requires a validator when `testOnBorrow` is enabled. Eviction intervals and pool exhausted actions must still be tuned to your Spring LDAP/Commons Pool version and real load.

### 3.3. Do Not Fall Back to Native JNDI Pooling Without Evaluation

Spring LDAP warns that native JNDI pooling is quite limited regarding validation and maintenance. Spring LDAP documentation recommends evaluating `PoolingContextSource` when pooling is needed. Native pooling also does not work cleanly with TLS connections as noted by Spring LDAP.

Never stack multiple pooling layers without understanding context lifecycles; nested pools make wait times, actual socket counts, and broken-connection eviction hard to predict.

### 3.4. Pooling by Principal vs. Service Account

Pools work best when contexts use a fixed service account for application reads/writes. If every request binds with a different user's credentials, never assume a pool can safely reuse contexts across principals. Spring LDAP documentation warns that `PoolingContextSource` assumes a consistent authentication environment for pooled contexts.

For user-credential LDAP authentication, use a dedicated bind flow and inspect pooling carefully; never share one user's bound context with another user's request.

## 4. Limiting Concurrency with a Bulkhead

Even with timeouts set, too many concurrent requests can exhaust pool contexts, saturate directory connections/threads, and tie up application request threads waiting on LDAP.

A **bulkhead** caps concurrent LDAP operations so directory slowness cannot consume all application resources.

```text
HTTP request threads
       |
       v
Semaphore / bounded executor
       |
       +---- up to N LDAP operations -----> LDAP pool
       |
       +---- over limit ------------------> fail fast
```

Choose limits based on:

- Connections the server allows per application instance.
- Concurrent deployed instances.
- Pool `maxActive`.
- Real endpoint concurrency.
- Directory search capacity.

For instance, with 5 pods each running a pool of 16 contexts, the system can open up to 80 active contexts for the same service account, before counting health checks and background jobs. Always calculate **deployment-wide totals**, not just per JVM.

Never use an executor with an unbounded queue. When the bulkhead is full, fail cleanly instead of queuing infinitely until gateway timeouts hit.

## 5. Circuit Breaker: Pause Directory Calls on Sustained Failures

A circuit breaker tracks operation outcomes and temporarily blocks calls when a dependency repeatedly fails:

```text
             CLOSED
       (normal LDAP calls)
              |
     failures exceed threshold
              v
              OPEN
     (fail fast, skip LDAP calls)
              |
         wait duration expires
              v
           HALF-OPEN
       (allow a few test calls)
          /           \
       success       failure
          |             |
          v             v
        CLOSED         OPEN
```

Circuit breakers stop piling waiting requests onto a failing directory, reduce held connections/threads, and give the server room to recover.

### 5.1. Wrapping Service Operations with a Circuit Breaker

Illustrative example using Resilience4j:

```java
import io.github.resilience4j.circuitbreaker.annotation.CircuitBreaker;
import org.springframework.stereotype.Service;

@Service
public class PersonLookupService {

    private final PersonRepository repository;

    public PersonLookupService(PersonRepository repository) {
        this.repository = repository;
    }

    @CircuitBreaker(name = "ldapDirectory", fallbackMethod = "fallback")
    public PersonSummary findByUid(String uid) {
        return repository.findByUid(uid)
                .map(PersonSummary::from)
                .orElse(null);
    }

    private PersonSummary fallback(String uid, Throwable error) {
        throw new DirectoryUnavailableException(
                "Directory lookup is temporarily unavailable", error);
    }
}
```

This is an illustrative template; your app needs Resilience4j dependencies/config and domain-specific exceptions. Fallback methods must match the original method signature with a trailing `Throwable` parameter per Resilience4j rules.

Do not count every error as a circuit failure:

- `CommunicationException`, `ServiceUnavailableException`, timeouts, or pool exhaustion may signal infrastructure outages.
- `AuthenticationException` from misconfigured credentials requires alerting; endless retries will not fix it.
- `NameNotFoundException` is a business outcome, not directory unavailability.
- `SizeLimitExceededException` may signal a poorly bounded query/limit rather than a server outage.

### 5.2. Do Not Share One Circuit Breaker Across All LDAP Operation Types

Directory lookups, group/role checks, and authentication binds have different requirements. Split circuit breakers by logical operation or directory:

| Operation | Fallback |
| --- | --- |
| Public/internal directory lookup | May return cached data marked stale if policy allows |
| Credential verification | Fail closed; never accept login because LDAP is down |
| Group/role checks | Fail closed; never grant permissions from missing data |
| Profile updates | Report unavailable; never pretend a write succeeded |
| Sync jobs | Pause cleanly, save checkpoint, retry later |

A circuit breaker does not replace timeouts. If an operation hangs indefinitely, the breaker only records a failure once the call finishes or a timeout wrapper aborts it. Configure JNDI connect/read timeouts and pool wait limits first.

## 6. Retries: Retry Only When Justified

Retries can smooth over brief network blips, yet can also amplify outages. One error causing 100 requests to retry 3 times sends 300 extra operations onto an overloaded directory.

### 6.1. Appropriate Retries

Consider bounded retries only for idempotent read-only searches/lookups encountering transient connect failures or server busy/unavailable responses.

Rules:

- Cap attempt counts, e.g., at most 1 retry after the initial attempt.
- Use exponential backoff with jitter.
- Keep total retry duration within the request/job deadline.
- Respect circuit breakers and bulkheads.
- Avoid stacking retries at every layer simultaneously (HTTP client, service, LDAP wrapper, job scheduler).

### 6.2. Never Retry Write Operations Blindly

A dangerous scenario:

1. App sends LDAP Add.
2. Server commits the entry.
3. Response drops on the network.
4. Client times out and assumes failure.
5. Client resends Add.
6. Server returns `entryAlreadyExists`.

The true state is **indeterminate from a timeout alone**. For writes, implement idempotency or reconciliation:

- Look up the DN/identifier before deciding whether to retry.
- Compare existing state against intended state.
- Use operation IDs/business markers if schema and policy permit.
- Distinguish “committed but response lost” from “never committed.”
- Never report success to callers until state is verified per contract.

For `modifyAttributes`, retries behave differently by modification type: adding the same value can fail as duplicate; increments or state transitions may not be idempotent. Evaluate exact operation semantics.

### 6.3. Errors You Should Never Retry

| Error | Remediation |
| --- | --- |
| Invalid credentials / `AuthenticationException` | Check secret, account lock, and bind DN |
| `InsufficientAccessRightsException` | Fix ACLs/authorization |
| Schema violation / `ObjectClassViolationException` | Fix payload or schema mapping |
| Invalid filter / `InvalidSearchFilterException` | Fix filter and input validation |
| `NameNotFoundException` | Handle per domain logic or inspect DN/base |
| Attribute/value constraint errors | Fix payload and data rules |

Retrying configuration or permission errors only floods logs and wastes load.

## 7. Degraded Mode: Which Features Can Keep Running?

When LDAP is unavailable, use a behavior matrix rather than a single generic fallback for all endpoints.

| Feature | When LDAP Is Unavailable | Safe Behavior |
| --- | --- | --- |
| Basic directory lookup | May use cache | Return timestamped stale data if policy allows |
| Detailed profile lookup | Depends on fields | Return only approved cached view fields |
| Login via LDAP bind | Cannot verify credentials | Reject temporarily; never accept passwords from cache |
| Role/group checks | Cannot verify current permissions | Fail closed; do not grant privileges |
| Create/modify/delete LDAP entries | Cannot write or outcome unknown | Return unavailable; reconcile ambiguous timeouts |
| Employee sync job | Pause | Preserve checkpoint and resume cleanly |
| LDAP-independent pages | Unaffected | Continue serving normally |

**A profile cache is not an authorization cache.** A user's group membership may have been revoked in LDAP while stale cache still lists the old group. Never grant resource access from stale group memberships.

### 7.1. Bounded, Explicitly Labeled Stale Caches

```java
public record CachedPersonSummary(
        PersonSummary value,
        Instant fetchedAt) {

    public boolean isStale(Duration maxAge, Instant now) {
        return fetchedAt.plus(maxAge).isBefore(now);
    }
}
```

A degraded response can look like:

```json
{
  "data": {
    "uid": "lan",
    "displayName": "Nguyen Thi Lan"
  },
  "source": "cache",
  "stale": true,
  "fetchedAt": "2026-11-26T10:00:00Z"
}
```

Never serve old cached data disguised as a fresh directory read. Choose `maxAge` based on sensitivity and business workflows. Past maximum age, return unavailable instead of serving infinitely stale data.

### 7.2. Partition Caches by View and Tenant

Never cache entire LDAP entities and share them across endpoints with differing access levels. Cache keys must include logical directory/tenant and view; cache values should contain only permitted DTO fields. If shared across principals, authorization must still be evaluated on the live request.

### 7.3. Never Queue Writes Unboundedly

If LDAP pauses, never accept unbounded writes into an in-memory queue. When the queue fills or the app restarts, requests vanish. If business requirements permit async writes:

- Use a durable queue/outbox with persistence.
- Require an idempotency key.
- Enforce backlog age and count limits.
- Expose clear accepted/pending/failed statuses to callers.
- Provide dead-letter/reconciliation and replay workflows.

Without that architecture, returning HTTP 503 so callers retry per contract is safer.

## 8. Readiness, Liveness, and Startup

Spring Boot Actuator may provide `LdapHealthIndicator` to check the LDAP server. However, **the overall health endpoint does not automatically equal pod readiness**.

### 8.1. Liveness Should Not Depend on LDAP

Liveness answers: “Is this process alive and able to keep running?”

If LDAP blips and liveness reports `DOWN`, Kubernetes may restart every pod. Restarting pods does not fix LDAP; worse, simultaneous pod startups create a storm of new connections and binds, worsening the outage.

**Keep LDAP health out of liveness.** Liveness should reflect internal process health, such as deadlocks or an inability to make progress.

### 8.2. Readiness Depends on Business Requirements

Readiness answers: “Should this instance receive new traffic?”

If all critical endpoints require LDAP and there is no degraded mode, including LDAP checks in readiness makes sense. If the app still serves LDAP-independent routes or valid cached modes, marking every pod `DOWN` removes all instances from load balancers even while partial service remains healthy.

Spring Boot does not include every external health indicator in the default readiness group. Putting LDAP into readiness must be an **explicit architectural decision**, not a habit.

### 8.3. Illustrative Actuator Configuration

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,ldap
  health:
    ldap:
      enabled: true
```

This configuration illustrates the case where LDAP is strictly required for main traffic. If your system has degraded modes serving routes during LDAP outages, design custom readiness/health groups matching your traffic contract rather than placing `ldap` in default readiness.

Actuator health endpoints can expose dependency details. Expose them only over admin networks or protect them with authentication/network policies; never expose bind DNs, internal hostnames, exception messages, or secret configs in public health details.

### 8.4. Kubernetes Probes

```yaml
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3

readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
```

These are examples only; tune probe frequency, timeouts, thresholds, and LDAP check cost. Never let probes trigger heavy searches or run faster than the directory handles.

If startup takes time due to config or dependency setup, consider `startupProbe` so Kubernetes does not kill liveness before startup finishes. Still, avoid blocking startup indefinitely during an LDAP outage if the app can boot into a not-ready state.

## 9. Startup Strategy: Fail Fast or Boot Degraded?

| Strategy | When Appropriate | Risk |
| --- | --- | --- |
| Fail fast if LDAP unreachable | App has zero useful features without directory; deployment requires ready dependency | Deployments cannot come up during an LDAP outage |
| Boot unready/degraded | App has independent endpoints or valid caches | Must manage readiness and LDAP flows until dependency recovers |

Never let startup hooks call LDAP with infinite timeouts. If startup checks the directory:

- Set finite timeouts.
- Distinguish configuration errors (certificates, credentials, base DN) from transient outages.
- Enforce bounded startup retries.
- Set readiness `DOWN` for required capabilities.
- Emit clear alerts when running degraded.

Creating an `LdapContextSource` bean does not mean business searches are verified. Health checks should use a lightweight, properly authorized, tightly timed-out operation.

## 10. Failover and Replicas

Spring LDAP allows multiple URLs on one `ContextSource`, which helps when endpoints are replicas of the **same logical directory**:

```java
source.setUrls(new String[] {
        "ldaps://ldap-a.example.org:636",
        "ldaps://ldap-b.example.org:636",
        "ldaps://ldap-c.example.org:636"
});
```

Before deploying, verify:

- Identical naming context/base DN.
- Compatible schemas and attribute mappings.
- Consistent bind/ACL policies and TLS trust.
- Expected replica replication lag.
- Whether read-after-write can tolerate reading another replica.
- Sequential or other failover order in your provider.
- Total multi-URL attempt time within request deadlines.

### 10.1. Failover Does Not Solve Replication Lag

A write goes to node A, then a read fails over to node B before replication arrives. The app may read stale data or miss the newly created entry.

For workflows requiring read-after-write:

- Prefer reading from the written node or one with appropriate consistency guarantees.
- Design bounded read retries if replication SLA is known.
- Never use stale replica data for authorization decisions.
- Reconcile timed-out writes.

### 10.2. Never Mix Independent Directories in One URL List

Two independent directories may have different base DNs, schemas, credentials, and data. Listing them together as if they were replicas makes request results vary randomly by endpoint. Use separate `ContextSource`/`LdapTemplate` beans per logical directory and select the source explicitly in services.

### 10.3. Referrals Are Not Free Failover

LDAP referrals can direct clients to different hosts/ports with different TLS and credentials. If enabling referral following, understand credential forwarding, trust, timeouts, and hop limits. Never use referrals as automatic access to arbitrary directories. For unneeded referrals, choose an explicit policy such as ignore or throw per application requirements.

## 11. Handling Errors by Category

Spring LDAP translates many JNDI exceptions into runtime exceptions under `org.springframework.ldap`. At service boundaries, classify errors and return appropriate HTTP status codes without leaking stack traces or internal directory details to clients.

| Error Category | Example | Remediation |
| --- | --- | --- |
| Connectivity | `CommunicationException` | Mark dependency unavailable; trigger circuit breaker |
| Server unavailable | `ServiceUnavailableException` | Bounded read retries if transient |
| Read timeout | Corresponding JNDI/Spring LDAP exception | Abort operation; record latency and timeout metrics |
| Search time limit | `TimeLimitExceededException` | Narrow query; do not retry endlessly |
| Search size limit | `SizeLimitExceededException` | Page or narrow results; track completeness |
| Bind/authentication | `AuthenticationException` | Check secret/account; do not retry repeatedly |
| Permission | Matching LDAP result code | Check ACLs and business permissions |
| Missing DN | `NameNotFoundException` | HTTP 404 or domain handling |
| Pool exhausted | `NoSuchElementException` from pool | Inspect concurrency, `maxActive`, `maxWait`, and context leaks |
| TLS | `SSLHandshakeException` | Check certs, truststore, hostname, and clocks |

Exact exception names vary by provider and Spring translation layer. Log sanitized cause chains instead of matching fixed message strings to classify errors.

### 11.1. HTTP Mapping

A reference mapping:

| Scenario | Typical HTTP Response |
| --- | --- |
| LDAP temporarily unavailable/timed out | 503 Service Unavailable |
| Pool or bulkhead overloaded | 503 or 429 per load contract |
| Entry does not exist | 404 Not Found |
| Caller unauthorized | 403 Forbidden or 404 per anti-enumeration policy |
| Invalid input/filter | 400 Bad Request |
| Incomplete results from size/time limit | 503/422 or domain error per contract; never pretend full success |

If returning `Retry-After`, pick a reasonable retry interval without promising the directory will definitely be healthy at that exact time.

## 12. Observability: Monitor the Directory as a Production Dependency

Do not wait for user complaints to discover LDAP is slow. Monitor at minimum:

| Metric | Meaning |
| --- | --- |
| LDAP operation latency p50/p95/p99 | Latency broken down by operation type |
| LDAP success/error/timeout rate | Operation success vs. failure ratios |
| Connect/bind failure count | Network, TLS, or credential problems |
| Pool active/idle/waiters | Pool utilization and exhaustion |
| Pool borrow wait duration | Time spent waiting for a context |
| Circuit breaker state | `CLOSED`/`OPEN`/`HALF_OPEN` |
| Retry attempts | Retry count and fraction of requests retried |
| Bulkhead rejected count | Requests rejected for exceeding concurrency |
| Cache fallback rate / stale age | Frequency and staleness of degraded responses |
| Replica/endpoint selected | Which endpoint is serving requests |

Break down metrics by logical directory and operation, for example:

```text
directory=staff, operation=search-person, result=success
directory=staff, operation=bind-user, result=timeout
directory=partner, operation=lookup-contact, result=unavailable
```

Never put full DNs, UIDs, emails, or filters into metric labels due to high cardinality and personal data exposure. Never log bind passwords, raw credentials, full `Attributes`, or raw LDAP filters.

### 12.1. Alert on Symptoms and Blast Radius

Alerts should watch:

- Sustained p95/p99 latency above threshold.
- Rising timeout/error rates.
- Rising pool waiters or bulkhead rejections.
- Circuit breaker staying open.
- Readiness flipping `DOWN`.
- Cache stale age exceeding max limit.
- Replication lag or replica mismatches where instrumented.

A single failed health check is not necessarily an outage; use evaluation windows and thresholds to prevent alert flapping.

### 12.2. Keep Health Checks Lightweight

A health check should:

- Run one tiny bind/lookup/search.
- Use short, bounded timeouts.
- Never scan all users or memberships.
- Never write data.
- Never expose credentials or raw exceptions externally.

If Actuator's `LdapHealthIndicator` is enabled, verify the exact operation it performs and its context timeout. If writing a custom indicator, never run heavy searches on every probe.

## 13. Graceful Shutdown and Deployment Rollouts

When deploying a new version or terminating pods:

1. Take the instance out of readiness to stop receiving new traffic.
2. Wait for in-flight requests within the termination grace period.
3. Stop background schedulers/jobs calling LDAP.
4. Finish or cleanly cancel pending operations.
5. Close pools/context sources to release connections.
6. Persist job state/checkpoints so another instance can resume if needed.

Never force-kill processes mid-LDAP write if business flows need reconciliation. On write timeouts or process termination, server state may be unknown; reconcile before replaying.

### 13.1. Pool Lifecycle

`PoolingContextSource` implements lifecycle hooks to destroy the pool when the Spring context closes. Ensure beans are Spring-managed rather than creating unmanaged pools with no shutdown path. When using multiple directories, close every pool cleanly.

### 13.2. Rolling Deployments

When many pods boot simultaneously, they can trigger initial pool creation, health checks, and connection bursts. Consider:

- Low or zero `minIdle` if large pre-warming is unnecessary.
- Rolling updates with conservative `maxSurge`.
- Deployment-wide connection budgets across all pods.
- Jitter on scheduled jobs and health tasks.
- Avoiding full directory syncs triggered simultaneously at startup across all pods.

## 14. Runbook When LDAP Is Slow or Unreachable

When an alert fires, troubleshoot layer by layer:

### Step 1: Scope the Incident

- One logical directory or all of them?
- One pod/zone or the entire deployment?
- Searches only, or binds and lookups too?
- Elevated latency or total connectivity loss?
- Is readiness `DOWN` or is the app serving cached/degraded mode?

### Step 2: Check Network and TLS

- Does DNS resolve the hostname?
- Are TCP ports 389/636 reachable from application pods/hosts?
- Are certificates valid, with accurate trust chains and hostnames?
- Were any firewalls, routes, DNS records, or network policies recently changed?

Never disable certificate checks or drop down to plain LDAP as a quick fix without security approval.

### Step 3: Check Bind and Permissions

- Were bind DNs/secrets rotated or expired?
- Is the service account locked?
- Did ACLs/schemas change?
- Are search bases and filters still accurate?

Never log passwords while investigating; use authorized secret managers and admin tools.

### Step 4: Check Server and Queries

- What are server CPU, memory, threads, connection counts, and replication status?
- Do filters hit proper indexes?
- Is search scope overly broad?
- Are time/size limits or referral issues occurring?
- Are other clients driving heavy load?

### Step 5: Check the Application

- Pool active/idle/waiters and borrow wait times?
- Circuit breaker state?
- Bulkhead rejections?
- Rising retry counts?
- Are request deadlines appropriate?
- Are connections leaking or sync jobs running too aggressively?

### Step 6: Controlled Recovery

- Confirm endpoint/replica health with a lightweight probe.
- Close or evict broken contexts from pools via validation/invalidation.
- Re-open traffic via readiness/circuit breakers; avoid massive retry bursts.
- Check read-after-write behavior and replication lag.
- Reconcile timed-out writes or interrupted jobs.
- Watch latency and error rates post-recovery.

## 15. Testing Resilience Before Deployment

Operational resilience cannot be proven by unit-testing mappers alone. Run integration tests and fault injection in controlled test/staging environments.

### 15.1. Test Matrix

| Scenario | How to Simulate | Expectation |
| --- | --- | --- |
| DNS failure | Nonexistent hostname or failing test DNS | Connect fails within budget |
| TCP refused | Stop listener | Fast failure without holding requests |
| TCP blackhole | Drop packets between client and server | Finite connect timeout |
| LDAP read stall | Server accepts request yet delays reply | Read timeout triggers |
| Slow search | Delayed test filter/search | Search time limit or HTTP deadline applies |
| Invalid TLS cert | Expired cert/hostname mismatch in test | Connection safely rejected |
| Bad bind credentials | Wrong test secret | No continuous retries |
| ACL denial | Underprivileged principal | Never falls back to broader permissions |
| Pool exhaustion | Saturate contexts via concurrent test load | Bounded max wait/rejection |
| Circuit open | Trigger failures past threshold | Requests fail fast |
| Bulkhead full | Send concurrency past cap | Controlled rejections |
| Replica lag | Delay updates on test node B | Stale data never used for authorization |
| Directory recovery | Restart server after outage | Broken contexts evicted; new requests recover |
| Lost write response | Server commits while test proxy drops response | Reconciliation prevents duplicate writes |
| Shutdown mid-search | Terminate test instance with active requests | Requests drain/time out; pool closes cleanly |

### 15.2. Verifying Real Timeouts

Measure elapsed time from request start to returned exception—do not merely assert the exception class. Verify:

- Connect timeout stays within budget, including fallback URLs.
- Read timeout is finite when the server stops replying.
- Search time limit is forwarded properly and treated as potentially incomplete results.
- Pool max-wait is finite when contexts run out.
- HTTP responses return before gateway deadlines with safety margin.
- Total retry time never exceeds job/request deadlines.

### 15.3. Post-Recovery Checks

A server coming back online does not mean old pooled contexts are valid. After recovery:

- Run a lightweight lookup on a fresh connection.
- Verify pool validation/invalidation.
- Confirm circuit breakers move through `HALF_OPEN` to `CLOSED`.
- Measure initial failure rate on first post-recovery requests.
- Check replica consistency and unknown-outcome writes.

### 15.4. Test Data and Credentials

Use only test/staging directories, dummy data, and restricted service accounts. Never run disruptive fault injection against production without dedicated plans and authorization. Never put real credentials in test files or logs.

## 16. Consolidated Deployment Configuration Example

The YAML below illustrates Spring Boot Actuator settings alongside custom application properties:

```yaml
app:
  ldap:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    bind-dn: uid=app-reader,ou=services,dc=example,dc=org
    bind-password: ${LDAP_BIND_PASSWORD}
    connect-timeout-ms: 500
    read-timeout-ms: 1200
    search-timeout-ms: 800
    pool:
      max-active: 16
      max-idle: 8
      max-wait-ms: 200

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,ldap
  health:
    ldap:
      enabled: true
```

The `app.ldap.*` fields are **custom properties** requiring a `@ConfigurationProperties` record and Java config mapping them to `LdapContextSource`, `SearchControls`, pooling, and resilience policies. Spring Boot does not automatically understand custom fields simply because they appear in YAML.

If your app supports degraded modes and serves some routes when LDAP fails, consider excluding LDAP from the general readiness group or creating route-specific health groups. Never tie liveness to LDAP.

## 17. Common Deployment Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only setting HTTP timeouts | LDAP threads can still hang | Configure JNDI connect/read, search, and pool timeouts |
| Leaving read timeout unset | Requests hang when server stops replying | Set `com.sun.jndi.ldap.read.timeout` |
| Wrong JNDI property name | Timeouts silently ignored | Use exact provider names; JDK LDAP uses `com.sun.jndi.ldap.*` |
| Infinite pool max-wait | Request threads block on pool exhaustion | Set finite `maxWait` |
| Unvalidated pools | Stale connections fail after idle/network drops | Configure `testOnBorrow`/`testWhileIdle` per load |
| Unbounded `maxActive` | Directory connection overload | Cap relative to total pod count |
| Retrying every exception | Amplifies load and hides config bugs | Retry only transient, idempotent reads |
| Blindly retrying Add/Modify | Duplicate entries or repeated mutations | Reconcile state after timeouts |
| Putting LDAP health in liveness | Cascading Kubernetes pod restarts | Base liveness strictly on internal app health |
| Making every LDAP failure fail readiness | Independent features stop serving too | Decide based on dependencies and degraded modes |
| Using stale cache for roles/groups | Grants access from revoked memberships | Fail closed for authz/authentication |
| Listing independent directories in URLs | Results vary by endpoint and schema/base | One `ContextSource` per logical directory |
| Ignoring replica lag | Read-after-write failures | Define explicit consistency policies |
| Heavy health-check searches | Probes overload LDAP | Use lightweight operations and short timeouts |
| No shutdown drain | Requests/jobs aborted mid-operation | Drop readiness, drain gracefully, checkpoint |
| Logging raw DNs/filters/credentials | Leaks internal and personal data | Redact and use logical labels |

## 18. Self-Practice Exercises

**Q1.** An HTTP request has a 2-second deadline. Why shouldn't LDAP read timeout be set to 5 seconds?

*Hint:* The LDAP operation can hold a thread longer than the caller's deadline. Slice the budget across pool wait, connect/read, mapping, and margin.

**Q2.** How do JNDI connect timeout and read timeout differ?

*Hint:* Connect timeout limits opening a connection; read timeout limits waiting for an LDAP reply after the connection is established.

**Q3.** A pool already has 16 active contexts and the 17th request waits. Which parameter bounds the wait time?

*Hint:* Pool `maxWait`; set it finitely and pair with a bulkhead.

**Q4.** LDAP goes down, every pod's liveness flips `DOWN`, and Kubernetes restarts pods nonstop. Which config needs fixing?

*Hint:* Keep external LDAP dependencies out of liveness. Readiness is where service-serving dependencies belong.

**Q5.** Can cached group memberships be used to authorize users while LDAP is failing?

*Hint:* No, because caches may retain revoked permissions. Authentication and authorization must fail closed.

**Q6.** An LDAP Add timed out. Should it be resent immediately?

*Hint:* No. The server may have committed while the response dropped. Look up and reconcile state before replaying.

**Q7.** Three LDAP URLs each have a 500 ms connect timeout. Can you guarantee requests always connect within 500 ms?

*Hint:* No. The provider can try multiple URLs; attempts can add up, plus DNS/TLS/bind overhead.

**Q8.** The circuit breaker opens while an operation is blocked inside JNDI. Does the breaker automatically cancel the network call?

*Hint:* Not by default. You need finite connect/read timeouts; the breaker mainly blocks new calls and tracks outcomes.

**Q9.** When should `LdapHealthIndicator` be included in readiness?

*Hint:* When the instance cannot serve critical traffic while LDAP is down. If degraded modes exist, design route/health groups accordingly.

**Q10.** The directory recovered, yet initial requests still fail on old pooled contexts. What must be prepared?

*Hint:* Context validation/invalidation, test-on-borrow or broken-context eviction, and recovery probes.

## 19. Key Takeaways

- **Classify failures before acting:** DNS, TCP, TLS, bind, read timeouts, search limits, pool exhaustion, and replication lag are distinct issues.
- **Set timeouts at every layer:** JNDI connect/read, search time limits, pool max-wait, and HTTP deadlines must fit inside one budget.
- For the JDK LDAP provider, the property names are **`com.sun.jndi.ldap.connect.timeout`** and **`com.sun.jndi.ldap.read.timeout`** in milliseconds.
- **Keep pools bounded:** cap `maxActive`, `maxWait`, and concurrency; validate contexts per load and avoid unbounded pools.
- **Bulkheads and circuit breakers** isolate dependencies; they do not replace network timeouts.
- **Retry selectively:** favor idempotent read-only operations; never blindly retry Add/Modify after timeouts when outcomes are unknown.
- **Bound degraded modes:** directory lookup caches can be acceptable if marked stale; authentication and authorization must fail closed.
- **Liveness must not depend on LDAP.** Readiness may depend on LDAP if required to serve traffic.
- **Failover URLs are only for the same logical directory**; replica lag can make read-after-write inconsistent.
- **Graceful shutdown and reconciliation** handle in-flight requests/jobs and ambiguous writes.
- Test DNS, TCP blackholes, read stalls, TLS, binds, pool exhaustion, circuit breakers, replica lag, and recovery before production.

**Official References:**

- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource`, URLs, environment properties, referrals, and pooling.
- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): `PoolingContextSource`, validation, `maxActive`, `maxWait`, and exception invalidation.
- [Spring LDAP API — PoolingContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool/factory/PoolingContextSource.html): pool configuration and lifecycle.
- [Spring LDAP API — AbstractContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextSource.html): `setUrls`, `setBaseEnvironmentProperties`, and native pooling.
- [Oracle Java — JNDI LDAP Provider Properties](https://docs.oracle.com/en/java/javase/26/docs/api/java.naming/module-summary.html): JDK provider connect/read timeouts and JNDI environment.
- [Oracle JNDI Tutorial — Setting Timeout for LDAP Operations](https://docs.oracle.com/javase/tutorial/jndi/newstuff/readtimeout.html): read timeouts vs. connect timeouts.
- [Oracle JNDI Tutorial — Connection Creation](https://docs.oracle.com/javase/tutorial/jndi/ldap/create.html): connect timeouts and multiple provider URLs.
- [Spring Boot Actuator — Endpoints and Health](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): `LdapHealthIndicator`, readiness/liveness, and Kubernetes probes.
- [Spring Boot 3.5 — Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html): health groups and external dependency guidance.
- [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker): state machine, failure classification, sliding windows, and event handling.
- [Spring Cloud CircuitBreaker — Resilience4j](https://docs.spring.io/spring-cloud-circuitbreaker/docs/current/reference/html/spring-cloud-circuitbreaker-resilience4j.html): integrating circuit breakers, `TimeLimiter`, and `Bulkhead` in Spring.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories, ODM, and LDAP queries.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): LDAP operations and result codes.
