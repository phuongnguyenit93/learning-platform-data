# CommunicationException, Timeouts, and Network Errors

A **Spring LDAP** application can query the exact right DN, use a valid filter, and bind with a valid account, yet still fail due to DNS, TCP connections, TLS, timeouts, or an unavailable LDAP server. These errors must be distinguished from "entry not found" and "wrong password": returning an empty list when the directory is actually disconnected can cause the application to make incorrect business or authorization decisions.

This lesson belongs to the **Exception** chapter of the **SPRING_LDAP** module, focusing on `CommunicationException`, timeout types, and network failures when working with `ContextSource`, `LdapTemplate`, `LdapClient`, or Object–Directory Mapping (ODM). Learners will see how to identify error sources, configure wait limits, design retries and failover, handle indeterminate state after write operations, protect TLS connections, and test outage scenarios.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish JNDI's `javax.naming.CommunicationException` from Spring LDAP's `org.springframework.ldap.CommunicationException`.
2. Distinguish **connect timeout**, **read/response timeout**, **search time limit**, and the overall request deadline.
3. Identify common failure categories: DNS, TCP, TLS/StartTLS, server busy/unavailable, stale pooled connections, referrals, and heavy search operations.
4. Configure timeouts for the JNDI LDAP provider through `LdapContextSource`/`ContextSource`, and understand the limits of this configuration.
5. Decide when to perform bounded retries, when to fix configuration, and why losing connection after `bind`/`modifyAttributes`/`unbind` does not prove the write failed.
6. Build diagnostic workflows, safe logging, and network error tests without exposing credentials or masking directory failures.

## 2. Lifecycle of an LDAP Request: Where Do Errors Occur?

A typical operation using `LdapTemplate`:

```text
Service / Repository
        │
        ▼
LdapTemplate / LdapClient / ODM
        │
        ▼
ContextSource: acquire or create DirContext
        │
        ├── Resolve DNS / select endpoint
        ├── Open TCP connection
        ├── Negotiate TLS/LDAPS or StartTLS (if enabled)
        └── LDAP bind to authenticate connection account
        │
        ▼
LDAP request: Search / Add / Modify / Delete / Compare ...
        │
        ▼
Wait for LDAP response
        │
        ▼
Map data, return result, close/return context to appropriate pool
```

You cannot deduce the exact root cause from the phrase "LDAP timeout" alone. You need to determine whether the failure happened **before sending the request**, **while the server was processing**, **while reading the response**, or **after the server may have already mutated data**.

| Stage | Example Symptoms | Investigation Questions |
| --- | --- | --- |
| DNS | Hostname cannot be resolved | Are FQDN, DNS resolver, network, and endpoint config correct? |
| TCP connect | Connection refused, unreachable, or connect timeout | Are host/port, firewall, route, load balancer ok, and is the server listening? |
| TLS/StartTLS | `SSLHandshakeException`, certificate/truststore failure | Are certificate chain, hostname verification, truststore, and TLS version compatible? |
| Authentication bind | LDAP `49` or auth mechanism error | Is it principal, secret, account policy, or channel security requirement? |
| Sending/awaiting response | Read timeout, connection reset, server unavailable | Did the server receive/process the request? Heavy query or network drop? |
| Search processing | LDAP time limit `3`, size limit `4` | Base DN, scope, indexes, filter, server limits, and result completeness? |
| Context reuse | Idle connection closed by server/network | Does the pool validate stale connections, are connections scoped per identity? |

In environments with load balancers or multiple LDAP replicas, one endpoint failing does not mean all servers are down. Conversely, finding one responsive endpoint does not prove its data is synced or that it shares the same access permissions as another endpoint.

## 3. JNDI and Spring LDAP `CommunicationException`

### 3.1. Same Class Name, Two Different Packages

| Class | Characteristics | Commonly Encountered When |
| --- | --- | --- |
| `javax.naming.CommunicationException` | **Checked exception**, extends `javax.naming.NamingException` | Calling JNDI `DirContext` directly |
| `org.springframework.ldap.CommunicationException` | **Runtime exception**, extends `org.springframework.ldap.NamingException` | Using `LdapTemplate` and Spring LDAP APIs that translate JNDI errors |
| `org.springframework.ldap.ServiceUnavailableException` | Runtime LDAP exception | Server reports busy/unavailable or provider translates from JNDI |
| `org.springframework.ldap.TimeLimitExceededException` | Runtime LDAP exception | Search exceeds time limit per response or corresponding JNDI mechanism |

Spring LDAP provides `LdapUtils.convertLdapException(javax.naming.NamingException)` and translates JNDI checked exceptions into its runtime hierarchy on appropriate call paths. Thus, the snippet below catches the **right package** around `LdapTemplate`:

```java
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.core.LdapTemplate;

public final class DirectoryProbe {
    private final LdapTemplate ldapTemplate;

    public DirectoryProbe(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void checkEntry(String relativeDn) {
        try {
            ldapTemplate.lookup(relativeDn);
        } catch (CommunicationException ex) {
            // LDAP communication error, not proof that the DN does not exist.
            throw new IllegalStateException("Unable to reach LDAP", ex);
        }
    }
}
```

If code calls JNDI directly, the matching exception is `javax.naming.CommunicationException`. Catching `org.springframework.dao.DataAccessException` around `LdapTemplate` **does not by default catch** exceptions under `org.springframework.ldap.NamingException`; achieving a unified DAO contract requires explicit translation in an adapter.

### 3.2. `CommunicationException` Does Not Always Have an LDAP Result Code

An LDAP result code is a response at the **LDAP protocol** layer. When a TCP connection fails to open, DNS fails, or a TLS handshake fails, there may be **no LDAP response yet** to carry a result code.

Examples:

```text
TCP connection refused
  └── JNDI NamingException / CommunicationException
      └── java.net.ConnectException

TCP established, untrusted TLS certificate
  └── JNDI NamingException / CommunicationException
      └── javax.net.ssl.SSLHandshakeException

Request sent, response timed out
  └── JNDI NamingException / CommunicationException
      └── java.net.SocketTimeoutException (possible cause)
```

The exact structure of the `cause` chain depends on the JDK, LDAP provider, and failure stage. The examples above describe **common root causes**, not rigid mapping guarantees. When catching errors, inspect both the Spring-layer exception and `getCause()`/root cause rather than relying on substring matches in messages.

### 3.3. Distinguishing Exceptions Commonly Lumped Together

| Spring LDAP Exception | Common Causes | Handling Direction |
| --- | --- | --- |
| `CommunicationException` | Socket, DNS, TLS, connection reset, response timeout | Check root cause, endpoint, and request state; conditional retry |
| `ServiceUnavailableException` | Server returns `busy (51)` or `unavailable (52)` when mapped by provider | Check server availability/load, failover policy, and quotas |
| `TimeLimitExceededException` | Search exceeded allowed time; LDAP `timeLimitExceeded (3)` is typical | Narrow filter/scope, add indexes, check client/server time limits |
| `SizeLimitExceededException` | Entry count exceeded limit, LDAP `sizeLimitExceeded (4)` | Paginate or narrow query scope; do not silently accept incomplete data |
| `AuthenticationException` | LDAP bind rejected, usually `49` | Check identity/credentials and account policy |
| `NoPermissionException` | LDAP `insufficientAccessRights (50)` | Check bind identity ACLs |
| `NameNotFoundException` | Target DN or search base does not exist, usually `32` | Check DN/base; do not misclassify as network error |

"Server unavailable" and "network unreachable" may trigger similar operational responses, yet they are **not the same exception**. Avoid catching only `CommunicationException` and assuming every availability failure is covered.

## 4. Four Time Limits to Distinguish

In practice, the term *timeout* usually refers to one of these limits:

| Type | When Does It Start Counting? | What It Protects Against | Signs When Exceeded |
| --- | --- | --- | --- |
| **Connect timeout** | When attempting to establish a TCP connection to the LDAP endpoint | Waiting indefinitely when a host is unresponsive | Connection error; may be wrapped as `CommunicationException` |
| **Read / response timeout** | When the client awaits data from the LDAP connection | Hanging forever when the server or network stalls | May be `SocketTimeoutException` wrapped in a JNDI/Spring LDAP error |
| **LDAP search time limit** | During a Search operation per client/server-enforced limit | Runaway searches consuming excessive time | May receive `TimeLimitExceededException` or LDAP `3` |
| **Overall request deadline** | From when the service begins processing until it must return a response | Preserving API SLAs and retry budgets | Managed by application/gateway/framework; not derived from one LDAP property |

These limits **do not replace each other**. For instance, a 3-second connect timeout does not bound a search once the connection is open; a server-side search time limit does not guarantee TLS handshake or bind finishes before an HTTP request deadline.

### 4.1. Connect Timeout

For the standard Oracle/OpenJDK JNDI LDAP provider, the property:

```properties
com.sun.jndi.ldap.connect.timeout=3000
```

is typically interpreted as **3,000 milliseconds** to wait for connection establishment. This is a **JNDI provider-specific property**, not a standard LDAP protocol setting. It does not replace DNS checks, firewalls, truststore validation, or gateway timeouts. DNS/TLS stages, endpoint selection, and connection pooling can make real elapsed time differ from the theoretical budget.

### 4.2. Read Timeout

With the same provider:

```properties
com.sun.jndi.ldap.read.timeout=5000
```

bounds how long the JNDI LDAP client waits for a response per provider mechanics. This is **not the overall deadline for the entire business operation**: an API may run multiple LDAP calls, borrow contexts from a pool, or execute Java logic before/after searching. Adding retries can push total latency well past the HTTP budget even when every single call fits within its read timeout.

Timing out while waiting for a response **does not confirm the server did not process the request**. This is critical for Add, Modify, and Delete operations.

### 4.3. Search Time Limit

LDAP Search has its own dedicated time limit. The server may return `timeLimitExceeded (3)` when a query exceeds its allowance. Additionally, JNDI `SearchControls` provides `setTimeLimit(int)` in **milliseconds** for the search operation. How the provider propagates/enforces this limit depends on the implementation; it **does not replace** socket-level read timeouts.

```java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setTimeLimit(2000); // milliseconds, for search
controls.setCountLimit(100); // result count limit per SearchControls
```

If a query is too broad, merely raising timeouts hides a performance defect. Review search base, scope, filter, server indexes, result size, returned attribute count, and paging (when supported by the server).

### 4.4. Overall Deadline and Retries

Suppose a service has a 6-second HTTP response budget, yet configures a 5-second read timeout per attempt and up to 3 retries. Even if every attempt respects its individual timeout, total elapsed time can far exceed 6 seconds without a top-down cap.

A practical policy requires:

- An overall request deadline and a budget allocated to LDAP.
- Connect/read timeouts **smaller than or aligned with the remaining budget**.
- Bounded retry count, backoff/jitter, and explicit retry conditions.
- Concurrency limits when the LDAP server slows down, avoiding queue buildup and cascading outages.

## 5. Configuring Timeouts in `LdapContextSource`

Java example using `LdapContextSource`. The `ldapUrl` parameter can be an `ldaps://` endpoint configured with trusted TLS. Credentials come from configuration/secret management rather than hardcoded strings:

```java
import java.util.HashMap;
import java.util.Map;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

public final class DirectoryConfiguration {
    private DirectoryConfiguration() {}

    public static LdapTemplate createTemplate(
            String ldapUrl,
            String baseDn,
            String serviceDn,
            String servicePassword) throws Exception {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(ldapUrl);
        source.setBase(baseDn);
        source.setUserDn(serviceDn);
        source.setPassword(servicePassword);

        Map<String, Object> env = new HashMap<>();
        env.put("com.sun.jndi.ldap.connect.timeout", "3000");
        env.put("com.sun.jndi.ldap.read.timeout", "5000");
        source.setBaseEnvironmentProperties(env);

        // If managed by Spring IoC, the framework invokes the lifecycle hook.
        // When instantiating manually, initialize ContextSource:
        source.afterPropertiesSet();

        return new LdapTemplate(source);
    }
}
```

**Explanation:**

1. `LdapTemplate` uses `ContextSource`, so the provider properties above apply to contexts created via this source when supported by the provider.
2. `"3000"` and `"5000"` are **millisecond strings** as required by the standard JNDI LDAP provider; verify against your actual JDK/provider version.
3. `setBase("dc=example,dc=org")` sets the search base; DNs passed to `LdapTemplate` are normally relative to this configured base. The example takes `baseDn` as a parameter to avoid hardcoding environment values.
4. `setUserDn` and `setPassword` are credentials for the **service account** opening contexts. If invalid, you may receive an authentication error (`49`); increasing timeouts will not fix it.
5. Manual instantiation illustrates the API. In Spring Boot/IoC, let the framework manage lifecycle and retrieve sensitive values from an appropriate secret store. Never log configuration containing passwords.

### 5.1. Should You Set a Timeout on `LdapTemplate`?

`LdapTemplate` executes LDAP operations and translates exceptions, whereas **connection and read timeouts** generally belong to `ContextSource`/JNDI provider configuration. Searches can have per-query limits via `SearchControls` or the query API. Do not search for a single "global timeout" property on `LdapTemplate` assuming it covers DNS, TLS, bind, search, retries, and application logic.

### 5.2. Setting Limits Per Search

The following snippet configures `SearchControls` for a specific query and uses a fixed filter to focus on time limits. When building filters from user input, always use a builder for proper escaping rather than raw string concatenation.

```java
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public final class BoundedDirectorySearch {
    private final LdapTemplate ldapTemplate;

    public BoundedDirectorySearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findAn() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setTimeLimit(2000);
        controls.setCountLimit(100);

        return ldapTemplate.search(
                "ou=people",
                "(uid=an)",
                controls,
                (AttributesMapper<String>) attrs -> {
                    Attribute cn = attrs.get("cn");
                    return cn == null ? null : cn.get().toString();
                });
    }
}
```

This is a search example; it **does not guarantee returning all data** if count or time limits are hit. The API must clearly express completeness, narrow the scope, or use paging when supported by the server. If `cn` is mandatory in the business contract, returning `null` when `cn` is absent should be replaced with an explicit data error.

## 6. Service-Layer Error Handling: Empty Results vs. Network Errors

Suppose an application looks up an employee by `uid`. The DN is constructed with `LdapNameBuilder` to escape the RDN; when the DN does not exist, `Optional.empty()` can be returned. Meanwhile, connection errors, server unavailability, and timeouts must be preserved as distinct error outcomes:

```java
import java.util.Optional;
import javax.naming.Name;
import javax.naming.directory.Attribute;

import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.ServiceUnavailableException;
import org.springframework.ldap.TimeLimitExceededException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class DirectoryPersonReader {
    private final LdapTemplate ldapTemplate;

    public DirectoryPersonReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Optional<String> findCommonName(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        try {
            String cn = ldapTemplate.lookup(
                    dn,
                    (AttributesMapper<String>) attrs -> {
                        Attribute attribute = attrs.get("cn");
                        if (attribute == null) {
                            throw new IllegalStateException(
                                    "Entry exists but is missing cn");
                        }
                        return attribute.get().toString();
                    });
            return Optional.ofNullable(cn);
        } catch (NameNotFoundException ex) {
            return Optional.empty(); // Only when DN does not exist.
        } catch (CommunicationException | ServiceUnavailableException ex) {
            throw new DirectoryUnavailableException(
                    "LDAP directory is unavailable", ex);
        } catch (TimeLimitExceededException ex) {
            throw new DirectoryQueryTimeoutException(
                    "LDAP query exceeded time limit", ex);
        }
    }

    public static class DirectoryUnavailableException extends RuntimeException {
        public DirectoryUnavailableException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    public static class DirectoryQueryTimeoutException extends RuntimeException {
        public DirectoryQueryTimeoutException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

Notes:

- `NameNotFoundException` on a **specific DN lookup** can be interpreted as entry absent, whereas `search` with a missing base is a configuration error — same exception, different meaning.
- Network timeouts may arrive via `CommunicationException` or another wrapper depending on provider; `TimeLimitExceededException` normally reflects Search limits rather than every socket read timeout.
- Never catch all `NamingException`s and return `Optional.empty()`: doing so hides authentication, ACL, TLS, and schema failures.
- `DirectoryUnavailableException` / `DirectoryQueryTimeoutException` are **example application domain exceptions**, not built-in Spring LDAP classes. They preserve `cause` so logging/monitoring systems classify them accurately.
- `LdapClient` and ODM can also use Spring LDAP's exception mechanism; verify the API contract for the exact version running when placing handlers at repository/service boundaries.

### 6.1. Context-Aware HTTP Mapping

| Internal Error | Suggested HTTP Status If Endpoint Depends on LDAP | Why |
| --- | --- | --- |
| Lookup DN absent, resource genuinely does not exist | `404 Not Found` | Depends on single-resource lookup contract |
| Search filter matches nothing, valid search base | `200 OK` + `[]` | Valid result, not an outage |
| LDAP temporarily unavailable | `503 Service Unavailable` | Can signal infrastructure dependency failure |
| LDAP query exceeded timeout/deadline | `504 Gateway Timeout` or appropriate internal error code | Depends on backend/gateway role and API contract |
| Technical account bind uses wrong credentials | `500`/`503` depending on architecture | Service config failure, not client entering wrong password |
| LDAP reports technical account lacks permission | Infrastructure/config error | Does not imply the HTTP caller deserves `403` |

These are **conditional suggestions**, not a mandatory standard table for every system. Never expose raw `cause`, internal endpoints, full DNs, or SSL/JNDI messages to clients. If a backend calls LDAP directly rather than acting as a gateway, `504` may be inappropriate; pick codes consistent with the actual API.

## 7. Safe Retries: When to Retry and When to Stop?

Retries only help when there is reason to believe an issue is **transient**. The exact same `CommunicationException` can stem from a momentary connection drop or a permanently misconfigured truststore; they cannot be told apart by exception name alone.

| Scenario | Auto-Retry? | Reason |
| --- | --- | --- |
| Misconfigured DNS hostname | No | Retrying the same hostname cannot fix bad config |
| Expired certificate / truststore missing CA | No | TLS/configuration fix required |
| Brief network blip during read | Conditionally | Few retries, overall deadline, backoff, and jitter |
| LDAP server busy/unavailable | Conditionally | Can try failover or wait for recovery without overloading |
| Read timeout on a very heavy search | Usually do not repeat exact query | Narrow filter, add index, reduce scope, or optimize search |
| LDAP `timeLimitExceeded (3)` | Do not retry same query indefinitely | Optimize query / server-side limits |
| LDAP `invalidCredentials (49)` | Not with same credentials | Fix principal/secret or handle account policy |
| LDAP `insufficientAccessRights (50)` | No | Permissions/config change needed, not a timing issue |
| Lost response after Add/Modify/Delete | Not automatically when outcome is unknown | Server may already have applied the change |

A controlled retry policy usually combines **at most a few attempts**, exponential backoff, jitter, an overall deadline, and a circuit breaker when error rates spike. Specific timings must reflect latency requirements, LDAP load, and server state; do not copy one timeout set across every system.

### 7.1. Why Are Write Operations Especially Dangerous on Timeout?

Suppose an application performs a user Add via `LdapTemplate.bind(dn, null, attrs)`:

```text
Application                             LDAP server
    │                                         │
    ├────── Add(uid=an,ou=people) ───────────>│
    │                                         ├── Entry created
    │<────── Response lost ───────────────────X
    │
    ├── CommunicationException / timeout
    │
    └────── If resending Add ────────────────>│
                                              └── May receive LDAP 68
                                                  (entryAlreadyExists)
```

Receiving `CommunicationException` **does not prove Add failed**. Retrying can cause conflicts; for Modify commands, changes could be applied twice or overwrite another writer's updates.

For write operations:

1. Check whether there is evidence the request was never sent; when uncertain, treat the state as **indeterminate**.
2. Re-read the DN/state from a source with appropriate consistency, if authorized.
3. Cross-check identifying fields, versions, business state, or idempotency keys if supported by the architecture.
4. Only retry when the operation is designed to be idempotent or state has been safely verified.
5. If the outcome cannot be determined, report a state needing reconciliation instead of asserting "complete failure" or silently overwriting.

Reading on **another replica** may miss recent updates due to replication lag. A lookup finding "absent" right after a timeout is insufficient proof that the first Add failed.

### 7.2. Retrying Searches Does Not Mean Ignoring Errors

Reads are generally safer to retry than writes, yet limits still apply:

- An HTTP request must obey its own deadline; multiple retries can cause the client to time out first.
- Queries using referrals or multiple pages may have returned partial data. Retry logic must define whether to restart from scratch, resume pagination, or report incomplete results.
- Directory data or permissions can change between attempts; retried results are not guaranteed to form a single consistent snapshot.
- During widespread LDAP outages, synchronized retries across instances can trigger a *retry storm*. Bound concurrency and apply circuit breakers/bulkheads where appropriate.

## 8. TLS, StartTLS, and Pooling: Frequently Misdiagnosed Error Sources

### 8.1. LDAPS and StartTLS

**LDAPS** establishes a TLS-protected connection from the start; **StartTLS** upgrades a plain LDAP connection to TLS via a protocol negotiation step. Both require server certificate validation and sound TLS policy.

Common causes of failure:

- Server certificate is not trusted by the truststore, or an intermediate certificate is missing.
- Connection hostname does not match the identity presented in the certificate.
- Certificate expired or rotated before the client updated its truststore.
- Server/client fail to agree on enabled TLS versions or cipher suites.
- Wrong endpoint/port, or a proxy/load balancer interferes with the handshake.

Errors like `SSLHandshakeException` may sit inside the JNDI/Spring LDAP `cause` chain. Configuring more retries **never fixes** a broken certificate or truststore. Never disable certificate verification or install a "trust all certificates" trust manager to make systems look healthy; LDAP connections carry credentials and sensitive access-control data.

### 8.2. Connection Pooling and Stale Connections

Pooling reduces the overhead of opening TCP/TLS connections and binding repeatedly, yet introduces a subtle class of failures:

```text
Application acquires DirContext from pool
               │
               ├── Connection alive → operation succeeds
               └── Connection closed by server/LB while idle
                          │
                          ▼
                    I/O failure, reset, or read timeout
```

Check:

- Does the pool enforce size limits, idle eviction, and bad-connection removal properly?
- Does the server or load balancer enforce a shorter idle timeout than the pool keeps connections open?
- Are there multiple endpoints/replicas where some pooled connections still point to a server removed from the cluster?
- Is a **user-authenticated context accidentally shared** across requests? This can severely compromise authorization.

Pooling mechanisms in JNDI and Spring LDAP/integration libraries have version-specific options and limitations. Do not blindly enable pooling for every context type—especially StartTLS or per-user binds—before reviewing provider security guidance. When troubleshooting stale connections, examine pool borrow/return validation and bad-connection eviction instead of just increasing read timeout.

### 8.3. Failover and Multiple LDAP Endpoints

Failover is only safe if all endpoints share:

- Compatible bind rules, ACLs, and schemas for the target operations.
- Data/replication freshness sufficient for the application's consistency needs.
- Valid TLS certificates and trust configuration for every hostname.
- Explicit write policy: where writes are allowed, which nodes are read-only, or how referrals behave.

Never assume listing multiple URLs automatically delivers instant, accurate failover in every scenario. Verify `ContextSource`/provider semantics, DNS/load balancer behavior, and in-flight request handling. In particular, failing over after a write timeout can dispatch the same request to a second server while the first server's outcome remains unknown.

## 9. Diagnostic Workflow When LDAP Slows Down or Disconnects

In production operations, investigate in order:

1. **Identify the operation and stage:** bind, lookup, search, Add, Modify, or Delete? Failed before connecting or while awaiting response?
2. **Read exception and root cause:** distinguish `org.springframework.ldap.CommunicationException`, `ServiceUnavailableException`, `TimeLimitExceededException`; look for `ConnectException`, `SocketTimeoutException`, `UnknownHostException`, `SSLHandshakeException` if present.
3. **Inspect the endpoint:** hostname/DNS, port, route, firewall, LDAP server health, load balancer state, and deployment environment. Use network diagnostic tools where permitted without putting credentials into public commands/logs.
4. **Verify TLS:** certificate chain, truststore, hostname, TLS version, LDAPS/StartTLS, and credential setup. Do not weaken security to bypass handshake errors.
5. **Inspect timeouts per layer:** connect timeout, read timeout, search time limit, request deadline, queue/pool wait, and retry count.
6. **Inspect the query:** search base, scope, filter, indexes, entry count, requested attributes, paging, and referrals; slow searches may be query bugs rather than network bugs.
7. **Inspect pooling/failover:** stale connections, idle timeouts, pool size, destination server after failover, and replication lag.
8. **Assess side effects:** for write operations, reconcile state before retrying.
9. **Monitor trends:** track p50/p95/p99 latency, connect/read/search timeout rates, active connection counts, retries, and per-endpoint error rates rather than total error count alone.

### 9.1. What Log Data Is Useful?

Example **structured log** (containing no credentials or full DNs):

```json
{
  "event": "ldap_request_failed",
  "operation": "search",
  "directory": "corp-directory",
  "endpointAlias": "ldap-primary",
  "exception": "org.springframework.ldap.CommunicationException",
  "rootCauseType": "java.net.SocketTimeoutException",
  "durationMs": 5024,
  "attempt": 1,
  "correlationId": "req-8c21"
}
```

Values in the example illustrate log structure only, not real measurements. Avoid logging passwords, bind secrets, tokens, full DNs, attribute values, or filters containing personal data. If an entry must be correlated during diagnostics, use an internal ID or masked/hashed identifier per data policy. Never return raw diagnostic messages or full stack traces to HTTP callers.

### 9.2. Common Operational Scenarios

**A. Switching from plain LDAP to LDAPS causes all connections to fail**

If the root cause is `SSLHandshakeException`, check the chain/truststore/hostname and endpoint first; changing passwords or increasing retries will not fix certificate errors.

**B. Only a subset of requests fail after long idle periods**

The pool may be handing out connections already closed by a firewall/load balancer or server. Check idle timeouts, bad-connection validation/eviction policies, context recreation, and correlate failure timestamps.

**C. User search runs slowly and throws `TimeLimitExceededException`**

Check whether the filter uses indexed attributes, whether scope is overly broad, whether the base is right, whether the server is under heavy load, and client/server time limits. Do not merely raise limits and accept partial results or ignore the exception.

**D. Some LDAP nodes return `ServiceUnavailableException` while others work**

Check node load, referrals, failover, and replication. Read operations can shift to healthy endpoints per policy; write operations must consider which nodes permit writes and whether the request already executed before disconnect.

**E. After creating an entry, API times out; retry returns "entry already exists"**

The initial Add may have succeeded with a lost response. Re-read the entry and reconcile provenance/idempotency per system capabilities rather than assuming creation failed or attributing it to the new request.

## 10. Testing Timeouts and Network Failures

Unit tests verify that the service classifies exceptions properly; integration tests against an isolated LDAP server or controlled test environment verify connectivity, certificates, search limits, and real server behavior. Never use real credentials or intentionally disrupt production LDAP to test error handling.

| Test Case | Expectation |
| --- | --- |
| Lookup existing DN, healthy connection | Returns accurate data |
| Lookup non-existent DN | Returns not-found per contract; does not report outage |
| Search filter matches nothing, existing base | Empty list, does not emit network error |
| JNDI/Spring LDAP `CommunicationException` | Service reports infrastructure dependency failure; does not convert to `Optional.empty()` |
| `ServiceUnavailableException` | Classified as availability issue; retried if and only if appropriate |
| `TimeLimitExceededException` | Reports timeout/search limit; prompts query optimization and completeness review |
| Wrong DNS or closed TCP port | Identifies root cause; does not retry infinitely |
| Untrusted TLS certificate | Rejects connection and reports config error without disabling validation |
| Read timeout while awaiting Search | Does not ignore and assume results are complete |
| Pool returns stale closed connection | Detects, evicts, and recreates context per pool mechanics |
| Two concurrent read timeouts | Bounded retries do not overload LDAP server |
| Timeout after successful LDAP Add/Modify | Does not replay write operation before reconciling state |
| Failover between two unsynced replicas | Does not immediately treat "entry absent" as proof the earlier write failed |

### 10.1. Unit Test Illustrating Error Classification

JUnit and Mockito example: when `LdapTemplate.lookup` throws `CommunicationException`, the service must raise an availability error. The Spring LDAP exception constructor accepts the JNDI cause:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.core.LdapTemplate;

class DirectoryPersonReaderTest {
    @Test
    void communicationFailureIsNotTreatedAsNotFound() {
        LdapTemplate ldapTemplate = mock(LdapTemplate.class);
        when(ldapTemplate.lookup(any(Name.class), any(
                org.springframework.ldap.core.AttributesMapper.class)))
                .thenThrow(new CommunicationException(
                        new javax.naming.CommunicationException(
                                "LDAP connection failed")));

        DirectoryPersonReader reader =
                new DirectoryPersonReader(ldapTemplate);

        assertThrows(
                DirectoryPersonReader.DirectoryUnavailableException.class,
                () -> reader.findCommonName("an"));
    }
}
```

This is a unit test of **handling decisions**, not proof that sockets or the LDAP server throw the exact exception type in every situation. Real testing requires controlling fault injection, timeouts, and providers. If your Spring LDAP version has different overloads, match the exact `lookup` signature and Mockito generic stubbing rules for that version.

## 11. Common Mistakes

1. **`catch (Exception)` and returning an empty list:** turns outages into "no data", risking wrong authorization decisions.
2. **Catching `javax.naming.CommunicationException` directly around `LdapTemplate`:** Spring LDAP normally converts it to the `org.springframework.ldap` runtime exception.
3. **Treating every timeout as `TimeLimitExceededException`:** connect/read timeouts and Search limits can surface under different types/causes.
4. **Assuming every `CommunicationException` is retryable:** wrong TLS truststores or hostnames require configuration fixes.
5. **Setting connect timeout and assuming the whole request is bounded:** reading responses, search limits, and retries remain separate.
6. **Increasing timeouts for queries missing indexes:** increases latency without solving the root cause.
7. **Swallowing `SizeLimitExceededException` or partial results to return a list:** creates silent inaccuracies due to incomplete data.
8. **Retrying write operations after lost responses without reconciliation:** the server may have already applied Add/Modify/Delete.
9. **Enabling pooling without checking idle connections and bind identity:** risks stale connections or leaking wrong authenticated contexts.
10. **Disabling certificate verification to fix LDAPS errors:** compromises credential and directory data security.
11. **Relying on HTTP `503` to diagnose root cause:** HTTP is an application mapping; inspect the LDAP-side root cause.
12. **Using a single fixed timeout across every endpoint while ignoring overall deadlines:** retries can grow queues and amplify outages.

## 12. Self-Assessment Questions

**Question 1.** Is Spring LDAP's `CommunicationException` a checked exception?

**Answer:** No; `org.springframework.ldap.CommunicationException` is a runtime exception. JNDI's `javax.naming.CommunicationException` is a checked exception.

**Question 2.** TCP connection succeeds, but the TLS certificate is untrusted; will repeated retries help?

**Answer:** No. Check the certificate chain, truststore, hostname, and TLS policy; timeouts/retries cannot replace certificate validation.

**Question 3.** Are connect timeout, read timeout, and search time limit the same thing?

**Answer:** No. Connect timeout bounds connection establishment, read timeout bounds provider response waiting, and search time limit applies to Search query processing.

**Question 4.** Is LDAP code `timeLimitExceeded (3)` guaranteed to be received whenever a client hits `SocketTimeoutException`?

**Answer:** No. The client can time out at the socket before receiving any LDAP response; there may be no server result code to read.

**Question 5.** Why can a read-only API use bounded retries, while Add/Modify/Delete require extra caution?

**Answer:** Write operations may have already produced side effects even when the response is lost. State reconciliation or an idempotent design is needed before resending.

**Question 6.** Are `ServiceUnavailableException` and `CommunicationException` synonymous?

**Answer:** No. They represent distinct LDAP error categories, even though both can render the LDAP dependency unavailable to the application.

**Question 7.** Should an empty search result and an unreachable LDAP server both return `Optional.empty()`?

**Answer:** No. "No matching entry" is a valid business outcome within the query scope, whereas connection failures must be surfaced and monitored separately.

## 13. References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `ContextSource` configuration, `LdapTemplate`, querying, and exceptions.
- [Spring LDAP API — `CommunicationException`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/CommunicationException.html): Spring LDAP communication exception.
- [Spring LDAP API — `LdapTemplate`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): lookup/search/modify operations and exception translation.
- [Spring LDAP API — `LdapContextSource`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/LdapContextSource.html): configuration and lifecycle of the LDAP context source.
- [Java SE JNDI — `javax.naming.CommunicationException`](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/CommunicationException.html): JNDI-layer checked exception.
- [Java SE JNDI — `SearchControls`](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/SearchControls.html): configuring scope, count limit, and time limit.
- [Oracle JNDI LDAP Provider Guide](https://docs.oracle.com/javase/8/docs/technotes/guides/jndi/jndi-ldap.html): JNDI LDAP provider-specific properties, including connect and read timeouts.
- [RFC 4511 — Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511): Search messages and resultCodes such as `timeLimitExceeded`, `busy`, and `unavailable`.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): LDAP authentication security and connection protection.

**Remember:** `CommunicationException` is a signal to investigate the communication path to LDAP; **timeouts** encompass multiple stages and causes. Distinguish connect/read/search timeouts, trace the root cause, enforce overall deadlines and bounded retries, secure TLS/pooling, and always reconcile state before retrying write operations that the server may have already executed.
