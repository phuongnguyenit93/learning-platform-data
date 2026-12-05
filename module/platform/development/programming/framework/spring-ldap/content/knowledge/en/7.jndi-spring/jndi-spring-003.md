# How `ContextSource` Creates and Manages LDAP Connections in Spring LDAP

## 1. Why Does an Application Need `ContextSource`?

A Java application using LDAP must know **which server to connect to, which identity to bind with, which DN to start queries from, and how to close resources**. When operating directly with JNDI, this information is often duplicated in every method that creates users, reads groups, or looks up accounts. Spring LDAP extracts that infrastructure layer into **`ContextSource`**, so business classes primarily work with `LdapTemplate`, `LdapClient`, or ODM.

`ContextSource` belongs to the Spring LDAP API and is responsible for supplying **directory contexts** to access the directory. `LdapContextSource` is a commonly used implementation built on JNDI. It uses the configured endpoint, base DN, credentials, and JNDI environment properties to create contexts as needed. `LdapTemplate` takes a `ContextSource` and executes queries/operations with consistently managed resource lifecycles.

```text
                  Spring Application
                        |
              Service / Repository
                        |
           LdapTemplate / LdapClient
                        |
                  ContextSource
                        |
           LdapContextSource (JNDI)
                        |
          DirContext / LDAP operation
                        |
                  LDAPS / LDAP
                        |
                   LDAP server
```

In the **Spring LDAP** module, understanding `ContextSource` connects knowledge of DNs, schemas, filters, search scopes, and entry operations with operational concerns: **binds, user authentication, TLS, pooling, timeouts, error handling, and safe directory access testing**. This lesson belongs to the **JNDI and Spring** chapter and focuses on the boundary between connection configuration and business code.

By the end of this lesson, you should be able to explain:

- How `ContextSource` differs from `DirContext`, `LdapTemplate`, and an actual TCP connection.
- Why `base`, bind DN, and password settings are not interchangeable.
- When the framework acquires/closes contexts and when the developer must close them manually.
- How to use a service account for reads/writes and how to handle user identities during authentication.
- What conditions must be evaluated when configuring TLS, pooling, timeouts, and tests.

## 2. From Direct JNDI to `ContextSource`

### 2.1. A Basic JNDI Operation

To find a user in LDAP via JNDI, an application typically has to build the connection environment, create an `InitialDirContext`, configure the search, map results, and close resources:

```java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.NamingEnumeration;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

Hashtable<String, String> env = new Hashtable<>();
env.put(Context.INITIAL_CONTEXT_FACTORY,
        "com.sun.jndi.ldap.LdapCtxFactory");
env.put(Context.PROVIDER_URL, "ldaps://ldap.example.org:636");
env.put(Context.SECURITY_AUTHENTICATION, "simple");
env.put(Context.SECURITY_PRINCIPAL,
        "cn=directory-reader,ou=system,dc=example,dc=org");
env.put(Context.SECURITY_CREDENTIALS,
        System.getenv("LDAP_BIND_PASSWORD"));

DirContext context = new InitialDirContext(env);
try {
    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.SUBTREE_SCOPE);

    NamingEnumeration<SearchResult> results = context.search(
            "ou=people,dc=example,dc=org",
            "(uid=alice)", controls);
    try {
        while (results.hasMore()) {
            SearchResult entry = results.next();
            System.out.println(entry.getName());
        }
    } finally {
        results.close();
    }
} finally {
    context.close();
}
```

This is a straightforward illustrative example and does not cover all operational scenarios. If there are ten query methods, the blocks setting up `env`, managing `DirContext`, iterating `NamingEnumeration`, and translating `NamingException` can be duplicated ten times. Changing the endpoint or credential delivery requires editing code in many places.

### 2.2. `ContextSource` Centralizes Configuration, Templates Centralize Lifecycles

Spring LDAP separates responsibilities into the following components:

| Component | Responsibility | Example |
| --- | --- | --- |
| `ContextSource` | Interface supplying directory contexts | `getReadOnlyContext()`, `getReadWriteContext()`, `getContext(...)` |
| `LdapContextSource` | JNDI-based `ContextSource` implementation with URL, base, bind credentials, and environment config | Bean configured once |
| `DirContext` | Concrete JNDI context for searching or modifying entries | Calling `search`, `lookup`, `modifyAttributes` |
| `LdapTemplate` | Executes LDAP operations and manages context/resource lifecycles for template calls | `search`, `lookup`, `bind`, `modifyAttributes` |
| `LdapClient` | Higher-level API with fluent invocation in supported Spring LDAP versions | Searching and operating via context |
| ODM | Maps LDAP entries and attributes to Java domain models | Mapped user and group classes |

`ContextSource` **is not a fixed TCP socket**. It is a component that provides contexts. Each time an operation needs LDAP access, the implementation may create a new context or obtain an appropriate connection from a configured pooling mechanism. Calling `close()` on a context releases/returns the resource according to the actual implementation; when pooled, this operation may return the context to the pool rather than immediately closing the physical socket.

> **Principle:** applications should inject a configured `ContextSource` bean into LDAP access components and use templates/clients for standard operations. Use `DirContext` directly only when specialized behavior not exposed by higher-level APIs is required.

## 3. Configuring `LdapContextSource` with Spring

### 3.1. Java Config Setup

The example below uses a test server at `ldap.example.org` with the `dc=example,dc=org` branch and a service account granted the necessary read permissions. The password is provided from external configuration rather than written directly in source code:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConfiguration {

    @Bean
    public LdapContextSource contextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

```yaml
# application.yml
app:
  ldap:
    url: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
```

Within a Spring-managed `@Bean`, `LdapContextSource` receives bean lifecycle initialization callbacks, including validating/finalizing configuration parameters. If you instantiate `LdapContextSource` manually **outside the Spring container**, you must ensure you invoke the required initialization method (such as `afterPropertiesSet()`) per the implementation's contract before using it.

This is plain Spring Framework configuration. When using Spring Boot with supported LDAP configuration features, you can use `spring.ldap.urls`, `spring.ldap.base`, `spring.ldap.username`, `spring.ldap.password`, and the corresponding auto-configuration. **Do not simultaneously declare duplicate beans** when auto-configuration already provides the desired beans; pick one approach consistently across the project.

### 3.2. Distinguishing URL, Base DN, and Bind DN

| Setting | Example | Role |
| --- | --- | --- |
| `url` | `ldaps://ldap.example.org:636` | Server endpoint, protocol, and port |
| `base` | `dc=example,dc=org` | Root DN used to resolve relative DNs in operations |
| `bind-dn` | `cn=directory-reader,ou=system,dc=example,dc=org` | Application login identity when an authenticated context is required |
| `bind-password` | Loaded from environment variable/secret manager | Secret used to bind with the configured identity |

**Bind DN** is an identity, whereas **base DN** is the logical root for queries. They can reside in completely different locations. Do not infer that an application using base `dc=example,dc=org` must bind with a user located directly under that base.

With the sample configuration, issuing a query with relative base `ou=people` queries under `ou=people,dc=example,dc=org`. Avoid putting `dc=example,dc=org` in the URL and also repeating this DN elsewhere without understanding how the library/provider handles it: keep endpoint and base cleanly separated to avoid duplicate suffixes.

### 3.3. Base Is Not Search Scope

`ContextSource.setBase(...)` sets the prefix/root for relative DNs; it **does not automatically decide** whether to search only the exact entry, one child level, or the entire subtree. Scope and filter are parameters of the search operation, for example:

```text
ContextSource base:   dc=example,dc=org
Search base:          ou=people
Effective search DN:  ou=people,dc=example,dc=org
Search scope:         subtree
Filter:               (uid=alice)
```

If an LDAP server hosts multiple naming contexts, choosing the base still depends on directory structure and permissions. `ContextSource` cannot automatically discover the "right people branch" from the hostname alone.

## 4. Context Lifecycle When Using `LdapTemplate`

### 4.1. Contexts Are Acquired at Operation Execution Time

A typical search flow can be illustrated as follows:

```text
UserDirectoryRepository.findUser("alice")
        |
        v
LdapTemplate.search(query, mapper)
        |
        v
ContextSource.getReadOnlyContext()
        |
        v
JNDI searches using DirContext
        |
        v
Mapper converts Attributes -> Java result
        |
        v
Template releases result/context per lifecycle
        |
        v
Repository receives data or exception
```

Successfully configuring the `LdapContextSource` bean **does not prove** that the LDAP server is reachable: many implementations only actually open a connection/bind when a context is acquired and used. A connectivity check must **execute a real LDAP operation**, not merely verify that the bean was created.

### 4.2. Search Repository Example

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Repository;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Repository
public class UserDirectoryRepository {
    private final LdapTemplate ldapTemplate;

    public UserDirectoryRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findDisplayNamesByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery q = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("cn")
                .where("uid").is(uid);

        return ldapTemplate.search(
                q,
                (AttributesMapper<String>) attrs -> {
                    if (attrs.get("cn") == null) {
                        return ""; // Replace with the appropriate business policy.
                    }
                    return String.valueOf(attrs.get("cn").get());
                }
        );
    }
}
```

The repository does not manually open and close `DirContext`. `LdapTemplate` obtains the needed context via `ContextSource`, manages operation resources, and maps results into `List<String>`. The query builder constructs the filter from the `uid` value, escaping it according to LDAP filter syntax; it **does not** replace identity validation or access control rules.

If no matching entry exists, a standard `search` operation returns an empty list. If the bind fails, the server is unavailable, the base DN is invalid, or access is denied, the failure may be mapped to a Spring LDAP exception. Never catch all exceptions and return an empty list, as that makes connectivity failures look like valid empty results.

### 4.3. Searching and Updating Have Different Context Needs

`ContextSource` exposes these common methods:

```java
DirContext readContext = contextSource.getReadOnlyContext();
DirContext writeContext = contextSource.getReadWriteContext();
DirContext userContext = contextSource.getContext(principal, credentials);
```

The names `getReadOnlyContext()` and `getReadWriteContext()` reflect API usage intent. **Do not interpret `getReadOnlyContext()` as an enforced server-side authorization boundary**: actual permissions are still governed by the bind identity, ACLs, and LDAP server policies. A context obtained for a read-only account cannot modify entries if ACLs forbid it, regardless of which context-acquisition method the application calls.

When using `LdapTemplate` for standard calls such as `search`, `lookup`, `bind`, `modifyAttributes`, and `unbind`, acquiring and releasing contexts is managed internally by the template. Do not retain a context across HTTP requests or pass an active context arbitrarily across multiple threads.

## 5. When `DirContext` Must Be Used Directly

Certain specialized LDAP/JNDI operations may require low-level context access. When using `ContextSource` directly, **the caller is responsible for closing the context** even when an error occurs:

```java
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;

public final class LowLevelLdapCheck {
    private final ContextSource contextSource;

    public LowLevelLdapCheck(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public boolean canReadPeopleOu() throws NamingException {
        DirContext context = contextSource.getReadOnlyContext();
        try {
            return context.getAttributes("ou=people", new String[] {"ou"})
                    .get("ou") != null;
        } finally {
            context.close();
        }
    }
}
```

The snippet above is **illustrative only** and assumes the provided context resolves DNs consistently with the chosen configuration. For most application needs, `ldapTemplate.lookup("ou=people", ...)` or `ldapTemplate.search(...)` is simpler and avoids manual context lifecycle management.

If a direct operation returns a `NamingEnumeration` or other LDAP resource, close those in `finally` as well. When using a wrapper or pool, calling `close()` per the wrapper's contract returns the context to the management layer—do not attempt to hold onto a context for long-term reuse after closing it.

### 5.1. Template Callbacks Instead of Holding Contexts in the Service Layer

When low-level work is needed while still letting the template manage the lifecycle, Spring LDAP provides context callback mechanisms (such as `ContextExecutor`/`DirContextProcessor`, depending on the API and version). Use the appropriate callback when an operation must run within an LDAP context instead of leaking `DirContext` out of the data-access layer. Inside a callback, do not close the template-owned context unless the callback contract explicitly specifies doing so.

## 6. Service Bind and User Authentication Are Two Different Concerns

### 6.1. Binding with a Service Account

`setUserDn(...)` and `setPassword(...)` configure the identity typically used when `LdapContextSource` creates contexts for the application. For instance, a `directory-reader` account may have permission to read user entries without modifying schemas or deleting accounts. Conversely, an account-management feature may require a different identity with write privileges restricted to a specific OU.

Do not configure a broad directory administrator account as the default identity solely so the application can look up `uid` or `mail`. Least-privilege access reduces blast radius if application code has bugs and makes ACL testing clearer.

### 6.2. Verifying User Credentials

When an application needs to verify a user's password, you cannot run a successful `search` with a service account and conclude the user's password is valid. A common workflow is:

1. Use a service account with search privileges to locate the user's entry and DN.
2. Attempt a bind or use an `authenticate(...)` mechanism with the user's DN and supplied password over an appropriate TLS connection.
3. Translate the outcome into an authentication status according to application policy; distinguish wrong credentials from network errors, certificate errors, or an unavailable LDAP service.

For example, in Spring LDAP versions that support `LdapTemplate.authenticate(LdapQuery, String)`:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

boolean authenticated = ldapTemplate.authenticate(
        query().base("ou=people").where("uid").is(username),
        suppliedPassword
);
```

This operation performs **user authentication** and does not change the default bind account of `LdapContextSource`. Never write `suppliedPassword` into logs, caches, or exception messages, or store it as an LDAP attribute. Rate-limit login attempts and clearly define behavior when multiple entries match a UID. If the project uses Spring Security, the security layer can orchestrate authentication and authorization while `ContextSource` remains the underlying directory-access infrastructure.

### 6.3. `getContext(principal, credentials)` and Closing Responsibility

At a lower level, `ContextSource.getContext(principal, credentials)` requests a context using the supplied credentials. Call this only when you genuinely need specific bind control and understand the implementation's contract. Close the context properly after use. **Never share a context bound as User A for a request from User B**; this is a critical identity boundary when configuring pooling or long-lived sessions.

## 7. TLS, Endpoints, and Connection Security Configuration

`ContextSource` configures how connections are created, but it does not replace system network security policies. With LDAP, common options are:

| Mode | Example Endpoint | Items to Verify |
| --- | --- | --- |
| LDAPS | `ldaps://ldap.example.org:636` | TLS from connection establishment, hostname and certificate verification |
| LDAP with StartTLS | `ldap://ldap.example.org:389` then TLS upgrade | Client must perform StartTLS before sending sensitive data; configuration may need special JNDI handling |
| Plain LDAP without TLS | `ldap://ldap.example.org:389` without upgrade | Unsuitable for sending simple-bind passwords or sensitive data over untrusted networks |

Important point: simply setting an `ldap://...` URL **does not automatically initiate StartTLS**. When StartTLS is needed, the application must configure the proper TLS upgrade mechanism supported by its API/library version, accounting for context creation/closing, pooling, and server TLS behavior. If your organization standardizes on LDAPS, `ldaps://...` can simplify connection lifecycles.

Common operational errors include certificate chains not trusted by the truststore, hostname mismatches, URLs pointing to the wrong port, or network blocks. **Do not disable certificate or hostname verification to bypass errors**; fix the endpoint, certificate, and truststore. Secrets should come from a secret manager or securely managed environment variables; avoid committing passwords into configuration files or exposing them in logs.

### 7.1. Multiple LDAP Servers and Failover

Depending on library version and JNDI provider, `LdapContextSource` can be configured with multiple URLs, such as endpoints serving the same directory. However, listing multiple URLs does not automatically guarantee consistent data across servers, safe write failover, or automatic retries for all errors. Verify replication behavior, read/write routing, timeouts, and retry policies across your infrastructure.

In particular, if a write request has been sent and the connection drops before receiving a response, **you cannot be sure** whether the server applied the change. Before retrying a create/modify/delete operation, re-read the state to prevent duplicates or data conflicts.

## 8. Pooling: Reducing Overhead While Controlling Identity

Creating a new connection and bind per operation incurs network and TLS overhead. Pooling helps reuse connections/contexts under high workload, but **not every LDAP connection should be reused indiscriminately**.

Spring LDAP provides ways to integrate with pooling, such as `PoolingContextSource` in the corresponding module of supported library versions, or the JNDI provider's built-in pooling. APIs, dependencies, and configuration vary by version. Choose a single mechanism aligned with your authentication design, TLS setup, and server; do not unknowingly enable multiple pooling layers simultaneously.

### 8.1. Parameters to Monitor

| Topic | Question to Answer |
| --- | --- |
| Pool size | What is the peak concurrent load, and how many connections does the server allow? |
| Wait timeout | If the pool runs out of contexts, how long does an operation wait before failing? |
| Validation | Are stale/disconnected contexts detected before reuse? |
| Idle/eviction | How long are idle connections kept, and what closes them? |
| Bind identity | Can contexts be reused under the same identity, or must user authentication be kept separate? |
| TLS/StartTLS | Is the pooling mechanism compatible with the TLS upgrade lifecycle? |

Do not use pooling to mask overly broad subtree queries or unindexed filters. Excess idle connections can also increase server resource usage. When users authenticate via individual binds, ensure there is zero identity-state leakage between requests.

### 8.2. `close()` with Pooling

At the code level, the rule remains **close the context when finished**. If `ContextSource` serves a context from a pool, calling `close()` via the wrapper typically returns the resource to the pool; if unpooled, it closes the connection. Thus, the right pattern is not omitting `close()` to manually "reuse connections", but configuring pooling properly and honoring the library's resource-closing contract.

## 9. Timeouts, Errors, and Observability

### 9.1. Timeouts Span Multiple Layers

An LDAP application must consider at least three timeout/limit groups:

1. **Connection establishment timeout:** server does not respond or network blocks connection.
2. **Socket read/response timeout:** TCP is connected, but the operation does not finish.
3. **Search operation limits:** count/time limits in `SearchControls` or server-enforced LDAP limits.

For the JNDI LDAP provider, common environment properties are `com.sun.jndi.ldap.connect.timeout` and `com.sun.jndi.ldap.read.timeout` (in milliseconds per provider docs). Passing these to `LdapContextSource` can use the environment properties mechanism supported by the library version:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> env = new HashMap<>();
env.put("com.sun.jndi.ldap.connect.timeout", "3000");
env.put("com.sun.jndi.ldap.read.timeout", "5000");

source.setBaseEnvironmentProperties(env);
```

This snippet supplements a configuration method holding an `LdapContextSource` variable named `source`. These are **JNDI LDAP provider-specific** properties, not universal standards across every LDAP client or Java provider. Adjust these illustrative values to match actual latency, SLAs, and server behavior.

### 9.2. Categorizing Errors by Scenario

| Symptom | Root Cause Group | Appropriate Response |
| --- | --- | --- |
| Search returns empty list | No entries match base/filter, or ACLs hide results | Verify base, scope, filter, and permissions; do not treat as a connection error by default |
| Bind fails | Wrong credentials, auth policy, or locked user | Handle authentication per policy without exposing internal DNs |
| Connection refused/timeout | Server, firewall, network, pool, or endpoint issue | Flag infrastructure failure, monitor, and apply bounded retries where appropriate |
| TLS handshake fails | Certificate/hostname/truststore mismatch or incompatible protocol | Fix security config; never disable TLS verification |
| LDAP result `32` (`noSuchObject`) | Base DN or target entry does not exist or is invisible | Check full DN and configured base |
| LDAP result `50` (`insufficientAccessRights`) | Bind DN lacks permissions for the operation | Fix ACLs or select an account with approved scope |
| LDAP result `65` (`objectClassViolation`) | Added/modified entry violates schema | Check `objectClass`, `MUST`/`MAY`, and attributes |
| Results truncated/limited | Size/time limit or incomplete paging | Do not assume data is complete; adjust query/paging |

Spring LDAP translates many JNDI exceptions into Spring LDAP's exception hierarchy. Callers should handle errors by **business/infrastructure category**, not by parsing free-form server error strings. Logs should contain enough diagnostic context (operation type, endpoint, LDAP code when available, correlation ID) without exposing passwords or excessive personal data.

### 9.3. Health Checks Should Perform Real LDAP Access

Creating an `LdapContextSource` bean or opening a TCP socket to the LDAP port is insufficient to prove the application can bind and search. A health check should run a **lightweight** read operation compatible with the account's permissions, such as looking up a known entry or running a tightly scoped/filtered query. Overly broad or high-frequency health checks can burden the server; also avoid returning DNs, credentials, or detailed TLS internals in public health endpoints.

## 10. Testing Connections and Context Management

To verify the application, use a test LDAP directory with the `dc=example,dc=org` branch, sample users, and bind accounts with different permission levels. An integration test should connect to a real LDAP server rather than only mocking `LdapTemplate`, because bind, ACL, TLS, and pooling behaviors depend on the server.

| Test Case | Setup | Expected Observation |
| --- | --- | --- |
| Valid bean, server ready | Correct URL, base, bind credentials | Search/lookup via template succeeds |
| Server down or wrong port | Endpoint unavailable | Real operation fails within configured timeout; bean creation may still succeed |
| Wrong bind password | Bind DN exists, password wrong | Cannot query with authenticated context; error classified properly |
| Wrong base DN | ContextSource configured with nonexistent suffix | Search/lookup fails or yields no results per server behavior; not misdiagnosed as schema error |
| Read-only account attempts write | ACL denies update | Permission error; entry remains in pre-test state |
| Untrusted TLS certificate | Mismatched truststore | Secure connection fails; no fallback to unencrypted connection |
| Concurrent requests | Moderate load against test LDAP server | Monitor resources, pool, timeouts, and per-context identity |
| Look up nonexistent user | Valid filter, no matching entry | Search returns empty list, not a network error |

### 10.1. Practice Exercise: From JNDI to Spring LDAP

1. Set up a test LDAP server over LDAPS, ensuring its certificate is trusted by your truststore. Create a read account in `ou=system` and at least two `inetOrgPerson` users in `ou=people`.
2. With direct JNDI, write a DN lookup operation and examine the code required to initialize `DirContext`, configure the provider, use `NamingEnumeration` (if searching), and close resources.
3. Migrate to Spring LDAP: create an `LdapContextSource` with URL, base, bind DN, and password from external configuration, then declare an `LdapTemplate` bean.
4. Search for the same user using `LdapTemplate.search(query().base("ou=people").where("uid").is(uid), ...)`. Confirm the effective DN aligns with the configured `base`.
5. Test with a wrong bind password and a wrong base DN. Compare a valid empty result list against connection exceptions or other LDAP result codes.
6. Use the read-only account to attempt updating a controlled test entry; verify that ACLs block the operation rather than the framework granting write access.
7. Configure connect/read timeouts in the test environment, simulate an unavailable server, and measure the response. Verify there are no infinite retries and no credentials logged.
8. If testing pooling, monitor borrowed/returned contexts, wait times, and behavior across multiple identities. Ensure every directly acquired context is closed in `finally`.

### 10.2. Self-Check

1. Why does `LdapContextSource` not equate to a single always-open TCP connection?
2. When do you use `getReadOnlyContext()`, when do you use `getReadWriteContext()`, and what determines actual permissions?
3. If `ContextSource` has base `dc=example,dc=org`, what relative DN should you pass to search under `ou=people`?
4. Why is `LdapTemplate.search(...)` generally safer than holding a shared `DirContext` across requests?
5. Why is successful bean creation insufficient to conclude that the LDAP connection works?
6. When users authenticate with their own passwords, what can go wrong if a pool reuses a context bound as a different user?
7. When encountering a timeout or TLS error, why is returning "user not found" the wrong handling strategy?

## 11. Key Takeaways

**`ContextSource` is the boundary between a Spring application and LDAP directory context provisioning.** `LdapContextSource` holds endpoint, base DN, and bind identity settings; `LdapTemplate` and `LdapClient` use it to execute operations and manage resource lifecycles per the API. A context may be newly created or reused from a pool, yet every operation must still respect ACLs, schemas, search scopes, and DN/filter rules. For secure connectivity, verify TLS, manage secrets outside source code, isolate user identities, configure appropriate timeouts, and test against real LDAP access. Understanding `ContextSource` makes applications easier to govern, diagnose, and extend without duplicating JNDI boilerplate across every feature.
