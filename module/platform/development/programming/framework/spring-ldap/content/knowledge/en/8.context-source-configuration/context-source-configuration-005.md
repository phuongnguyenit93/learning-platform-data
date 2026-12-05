# ContextSource Proxy and Lazy Context in Spring LDAP

In a Spring LDAP application, `ContextSource` is the entry point for obtaining JNDI `DirContext` objects. From a `DirContext`, a client can search, read, or modify entries on the LDAP server. As an application grows, we often want to **wrap `ContextSource` in a proxy** to add behavior such as query observation, context management in compensating transactions, or connection reuse. At the same time, Spring Framework allows **on-demand bean initialization** (lazy initialization) instead of creating beans eagerly at application startup.

These two ideas are related but **not identical**: a `ContextSource` proxy can alter how `DirContext` instances are acquired and closed without delaying bean creation; conversely, `@Lazy` can delay bean creation without guaranteeing delayed TCP connections or providing pooling. Understanding the distinction helps you configure Spring LDAP safely, avoid context leaks, and easily test connection failures.

After this lesson in the **ContextSource Configuration** chapter, you will be able to:

- Explain the responsibilities of `ContextSource`, `DirContext`, `LdapTemplate`, and proxies/decorators.
- Distinguish **lazy beans**, **lazy dependency proxies**, and **when LDAP contexts/connections are actually opened**.
- Identify use cases for `TransactionAwareContextSourceProxy`, `SingleContextSource`, pooling, and observation.
- Use `@Lazy` appropriately, clearly stating the conditions under which error detection shifts to the first access.
- Test context acquisition/closing counts and behavior when the LDAP server is unavailable.
- Choose mechanisms suited to TLS, authentication, access permissions, and real workloads.

## 1. From `ContextSource` to an LDAP operation

`ContextSource` is the Spring LDAP interface responsible for **configuring and providing `DirContext`** instances. Its three main methods:

| Method | Typical purpose |
| --- | --- |
| `getReadOnlyContext()` | Acquire a context intended for read operations |
| `getReadWriteContext()` | Acquire a context for potentially write operations |
| `getContext(principal, credentials)` | Acquire a context authenticated with a specific identity/password, commonly used for credential checks |

The name “read-only” describes the API's intent, **not an automatic security mechanism**. Permission to read or modify entries is still determined by authentication and LDAP server ACLs. By default, some `ContextSource` implementations use the same configured account for both read and write contexts unless configured otherwise.

`LdapContextSource` is the common configuration implementation; it holds parameters such as URL, base DN, bind DN, password, and JNDI environment to create contexts. `LdapTemplate` is the higher-level class that uses `ContextSource` to acquire a context, invoke LDAP, and close resources when the operation completes.

```text
EmployeeDirectory / application
             │
             ▼
       LdapTemplate
             │ calls ContextSource.getReadOnlyContext()
             ▼
       ContextSource
             │ provides DirContext
             ▼
          DirContext ── LDAP server
             │
             └── close() when operation ends
```

For many typical operations, `LdapTemplate` handles the “plumbing”: acquiring the context, executing the command, processing `NamingEnumeration` during searches, translating JNDI errors, and closing the context. As a result, business code usually does not need to create `InitialDirContext` or call `close()` manually. This lifecycle can be adjusted by specialized proxies.

Example using `LdapTemplate` with `ContextSource.base = "dc=example,dc=org"`:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class PeopleReader {
    private final LdapTemplate template;

    public PeopleReader(LdapTemplate template) {
        this.template = template;
    }

    public List<String> findUids(String uid) {
        return template.search(
            query().base("ou=people").where("uid").is(uid),
            (AttributesMapper<String>) attributes ->
                (String) attributes.get("uid").get()
        );
    }
}
```

In this code, `ou=people` is a **search base relative** to the `ContextSource` base; the query builder handles escaping the `uid` value. The `LdapTemplate` instance may live for the lifetime of the application, but that **does not mean** a single `DirContext` is shared across the entire runtime.

## 2. What is a ContextSource proxy?

A **`ContextSource` proxy/decorator** also implements the `ContextSource` interface, wraps a target `ContextSource`, and forwards or modifies how calls are handled:

```text
LdapTemplate
    │
    ▼
ContextSource proxy
    │     ├── observe / record metrics
    │     ├── manage context per transaction
    │     └── context issuance and return policy
    ▼
LdapContextSource (target)
    │
    ▼
JNDI DirContext → LDAP server
```

The idea is to **keep the same interface** for clients. `LdapTemplate` still calls `getReadOnlyContext()` or `getReadWriteContext()`; the proxy can wrap the returned context, track operation timing, or alter close lifecycle behavior.

Proxying can occur at two different levels:

1. **`ContextSource` proxy:** intercepts context acquisition requests and decides which object to return.
2. **`DirContext` proxy:** intercepts methods such as `search`, `modifyAttributes`, or `close` on the context the client is using.

An implementation may combine both: the source proxy returns a proxied context. **Never assume** all proxies share the same capabilities; behavior must be checked against the specific wrapper's API/documentation.

### Real wrappers in the Spring LDAP ecosystem

| Component | Purpose | Do not confuse with |
| --- | --- | --- |
| `TransactionAwareContextSourceProxy` | Enlists `DirContext` into Spring LDAP's compensating transaction mechanism | Lazy beans or atomic server-side LDAP transactions |
| `SingleContextSource` | Keeps **the same context** across a group of operations, e.g., a paged traversal | Application-wide pool or singleton `DirContext` shared across threads |
| `PoolingContextSource` / version-supported pool variants | Manages a pool of contexts/connections for controlled reuse | `@Lazy`, which only relates to bean instantiation |
| `ObservationContextSource` (in supported versions) | Wraps contexts to record timings and traces for LDAP operations | Retry mechanisms or result caching |
| Spring Framework's `@Lazy` | Delays dependency resolution/instantiation at the IoC layer | A specialized Spring LDAP `ContextSource` proxy class |

Specific wrappers and APIs may differ across **Spring LDAP and Spring Framework versions**. Cross-check your application's dependencies against documentation for the exact version before configuring.

## 3. Three meanings of “lazy” that are easily confused

The phrase “lazy context” is often used loosely. When discussing design, specify **what is being deferred**:

| Aspect | What happens | How it is controlled |
| --- | --- | --- |
| **Lazy bean** | Spring container creates a bean on demand instead of eagerly at startup | `@Lazy` on bean/class or lazy initialization config |
| **Lazy dependency resolution** | A collaborator receives a proxy; the target dependency is resolved on first use | `@Lazy` at injection point, or `ObjectProvider` |
| **DirContext acquisition** | Code only requests a context when starting an LDAP operation that needs it | How `LdapTemplate` and `ContextSource` work |
| **Actual network connection** | TCP/TLS/bind occurs at a time determined by provider, config, pool, and call path | Observing JNDI provider, network, pool, and operation timing |

Two points to remember:

- **Creating the `LdapContextSource` bean does not mean the LDAP connection succeeded.** Some URL/configuration errors may be detected early, whereas DNS, TLS, bind, or connection errors may only appear when acquiring a context or executing an operation. Exact timing depends on version/provider/configuration.
- **Annotating with `@Lazy` does not guarantee “no sockets open at startup”** if another bean, health check, initialization step, or background task still actively uses LDAP.

When a system has a *fail-fast* requirement (must not accept traffic if LDAP is down), deferring too much can push the failure to the first request. Conversely, if LDAP only serves an optional feature, lazy initialization can let parts of the application that do not depend on LDAP start more independently. Choose based on the system's availability requirements.

## 4. Using `@Lazy` to defer bean resolution

Suppose a Spring application has `LdapTemplate` configured with a `ContextSource` (via Spring Boot auto-configuration or custom Java config). A service only uses LDAP when a user actually opens the directory feature:

```java
import java.util.List;
import org.springframework.context.annotation.Lazy;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class OptionalDirectoryFeature {
    private final LdapTemplate ldapTemplate;

    public OptionalDirectoryFeature(@Lazy LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findUserIds(String uid) {
        return ldapTemplate.search(
            query().base("ou=people").where("uid").is(uid),
            (AttributesMapper<String>) attributes ->
                (String) attributes.get("uid").get()
        );
    }
}
```

`@Lazy` on the constructor parameter lets Spring inject a **lazy-resolution proxy**. The service can be instantiated without resolving this dependency at the injection point; calling `ldapTemplate.search(...)` forces the proxy to retrieve the target when needed.

**Important note:** if `LdapTemplate` was already created eagerly as a singleton by Spring or triggered by another bean at startup, the lazy-resolution proxy in this service **cannot turn back time to undo that bean's creation**. It only makes resolution lazy at this specific injection point.

If the application declares its own `LdapTemplate` bean, you can mark that bean itself as lazy:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Lazy;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;

@Configuration(proxyBeanMethods = false)
public class DirectoryTemplateConfiguration {
    @Bean
    @Lazy
    LdapTemplate directoryLdapTemplate(ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

This snippet applies when you **manage the template bean yourself**. If Boot already creates an `LdapTemplate`, avoid accidentally creating multiple beans of the same type and causing dependency ambiguity errors; use consistent configuration and `@Qualifier` when multiple templates exist. Under Spring rules, **a lazy bean will still be created at startup if another eager singleton directly depends on it**, so inspect the entire dependency graph.

### Using `ObjectProvider` when programmatic control is needed

Spring's `ObjectProvider<T>` lets you defer **retrieving the dependency** until logic explicitly calls `getObject()`:

```java
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class DirectoryAvailabilityProbe {
    private final ObjectProvider<LdapTemplate> templateProvider;

    public DirectoryAvailabilityProbe(ObjectProvider<LdapTemplate> provider) {
        this.templateProvider = provider;
    }

    public boolean canReadRoot() {
        // Only here do we explicitly request the bean via the provider.
        LdapTemplate template = templateProvider.getObject();
        return template.lookup("") != null;
    }
}
```

This is a simple example of **dependency resolution timing**, not a complete production health check. `lookup("")` is only useful if the base context exists and the account has read permission. If any other bean used the target earlier, the target may already have been created beforehand. `getObject()` also does not automatically protect against timeouts or LDAP errors.

## 5. Distinguishing Spring lazy proxies from `ContextSource` proxies

The two execution flows differ:

```text
Case A — @Lazy at injection point

Service ── lazy Spring bean proxy ── (first call) ── LdapTemplate
                                                           │
                                                           ▼
                                                     ContextSource
                                                           │
                                                           ▼
                                                        DirContext

Case B — ContextSource wrapper

Service ── LdapTemplate ── ContextSource proxy ── target ContextSource
                                │
                                ▼
                       DirContext (may be a proxy)
                                │
                                ▼
                             LDAP server
```

In **A**, the main question is “has Spring instantiated/resolved the collaborator yet?”. In **B**, the main question is “which context is acquired, is it wrapped or held, and what happens to the real context when closed?”.

Both mechanisms can be used together, but they do not have to go hand in hand. Adding `@Lazy` does not automatically give `LdapTemplate` transactional contexts or a connection pool, and using `TransactionAwareContextSourceProxy` does not make every bean in the application initialize on demand.

## 6. Example of `TransactionAwareContextSourceProxy`

Spring LDAP provides a **compensating transaction** mechanism in supporting versions/modules. This mechanism can record LDAP modification operations and execute compensating operations to attempt restoring state on rollback.

`TransactionAwareContextSourceProxy` wraps the target `ContextSource` so that `DirContext` instances obtained by `LdapTemplate` are aware of the transaction context. It works alongside `ContextSourceTransactionManager`, rather than **creating a transaction on its own** merely by wrapping the source.

A configuration diagram:

```text
ContextSourceTransactionManager ────────┐
     uses target ContextSource          │
                                        ▼
                                  LdapContextSource
                                        ▲
                                        │ proxy's target
LdapTemplate ── TransactionAwareContextSourceProxy
                   (wraps DirContext when used)
```

Abbreviated wiring example, assuming the raw source bean is configured elsewhere:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.transaction.compensating.manager.TransactionAwareContextSourceProxy;

@Configuration(proxyBeanMethods = false)
public class LdapTransactionProxyConfiguration {
    @Bean("transactionAwareContextSource")
    ContextSource transactionAwareContextSource(
            @Qualifier("rawLdapContextSource") ContextSource target) {
        return new TransactionAwareContextSourceProxy(target);
    }

    @Bean("transactionAwareLdapTemplate")
    LdapTemplate transactionAwareLdapTemplate(
            @Qualifier("transactionAwareContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }
}
```

**Regarding completeness:** this example only illustrates **wiring the proxy and template**. To use real transactions in an application, you must configure `ContextSourceTransactionManager` with the **target context source** (not the proxy), configure transaction boundaries/annotations, and verify your library version provides this support. If Boot already creates a template/source, manage bean names/qualifiers to avoid ambiguity.

> Spring LDAP's compensating transactions are **not ACID atomic transactions guaranteed by the LDAP server**. If the connection drops during rollback, part of the operations may remain un-reverted. Do not rely on this proxy as a guarantee for sensitive data updates or operations requiring cross-system atomicity.

Use cases for the transaction proxy typically involve sequences of write operations with a compensating policy; it is unnecessary for simple `lookup` read queries and is not a solution for latency caused by slow LDAP connections.

## 7. `SingleContextSource`: keeping the same context across a group of operations

By default, multiple independent calls to `LdapTemplate` may acquire different `DirContext` instances. Certain specialized tasks, such as **paged results** required by an LDAP server, need to keep the same connection/context across cookie-processing steps.

Spring LDAP provides `SingleContextSource` as a decorator: within the scope of a callback, it can make `LdapOperations` actions use **the same context**. The context wrapper can **suppress intermediate `close()` calls** so the underlying context remains usable, then close it when the callback completes.

Standalone example illustrating how operations are grouped:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.support.SingleContextSource;

public final class RelatedLookups {
    private final ContextSource source;

    public RelatedLookups(ContextSource source) {
        this.source = source;
    }

    public List<String> readTwoCommonNames() {
        return SingleContextSource.doWithSingleContext(source, operations -> {
            String first = operations.lookup(
                "uid=lan,ou=people",
                (AttributesMapper<String>) attrs ->
                    (String) attrs.get("cn").get()
            );
            String second = operations.lookup(
                "uid=minh,ou=people",
                (AttributesMapper<String>) attrs ->
                    (String) attrs.get("cn").get()
            );
            return List.of(first, second);
        });
    }
}
```

The code above assumes `ContextSource.base = "dc=example,dc=org"` and that the entries have `cn`. This is an example of **sharing a single context**; for simple name lookups in practice, `SingleContextSource` is not necessarily needed. Use it when there is a clear technical reason, such as a workflow split into multiple steps that depend on connection state.

**Never keep a `DirContext` alive permanently as an application singleton** and share it indiscriminately across requests/threads. `DirContext` is a stateful resource with a lifecycle; doing so easily causes concurrency issues, expired connections, and difficulty recovering when the LDAP server closes the session. `SingleContextSource.doWithSingleContext(...)` has a bounded usage/cleanup scope, unlike using a global context.

## 8. Pooling and observation are also wrappers, not “lazy”

**Pooling:** a `PoolingContextSource` or a variant supported by your Spring LDAP version can manage a set of contexts to reduce connection creation overhead. When the application “closes” a borrowed context, the wrapper may **return the resource to the pool** instead of immediately closing the network connection. Hence, calling `close()` does not imply the TCP socket was disconnected.

Pooling requires policies for pool size, validation, timeouts, evicting broken connections, and credential rotation. With Java/JNDI native pooling, watch out for limitations around connection validation and TLS interactions; never turn on pooling just because you want “lazy connections”. Never use a pool to share the wrong identity when each request binds with different credentials.

**Observation:** in versions supporting `ObservationContextSource`, the context is wrapped to record timings and traces for directory operations. The wrapper helps observe latency, errors, and slow LDAP call sites. It is a measurement tool; it does not perform retries, caching, or deferred bean creation.

| Need | Suitable mechanism to consider | What must be verified |
| --- | --- | --- |
| Instantiate beans only when a feature is used | `@Lazy`, `ObjectProvider` | Dependency graph, startup behavior |
| Multiple operations must keep the same context | `SingleContextSource` inside a callback | Cleanup, session scope, provider behavior |
| Group of writes needs compensating rollback management | Transaction-aware proxy + manager | Rollback constraints and failure modes |
| Reduce repeated connection allocation cost | Dedicated pooling | Pool validation, TLS, credentials, timeouts |
| Want traces/metrics for LDAP operations | Observation wrapper if supported | Version, sensitive data in metrics |
| Require faster queries | Indexes, filters, base/scope, and benchmarking | Server performance; not inferred from a proxy |

In a real system, multiple wrappers may be combined. **Wrapping order** affects which context gets passed to the template, manager, or pool; follow each component's documentation and test the lifecycle after configuring. Never assume every proxy ordering is equivalent.

## 9. Secure connections and when errors are detected

With Spring Boot, basic configuration can pass environment values into `application.yml`:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

The values above are examples; never put real passwords in files. Use LDAPS or StartTLS configured with trusted certificates and proper hostname verification. Lazy beans or proxies **do not change security requirements**:

- **LDAP server ACLs** still determine what the bind account can do.
- **TLS** must be enabled/verified; deferring context creation does not fix an invalid certificate configuration.
- **Timeouts** for connecting and reading data must be set per the JNDI provider/library in use; a lazy proxy does not create timeouts automatically.
- **Do not log credentials or full sensitive DNs/filters** when enabling tracing/observability.
- **Health/readiness:** if the directory is a mandatory dependency, provide a way to verify connectivity with a valid bind/read before the service accepts traffic; if optional, return a clear feature-access error when the context is created lazily.

Distinguishing errors by phase:

| Phase | Example error | How to interpret |
| --- | --- | --- |
| Bean creation / reading properties | Type mismatch in config, missing bean, invalid URL | Spring configuration error |
| First call on lazy proxy | Target dependency cannot be constructed | Error deferred until first use |
| Acquiring `DirContext` / bind | TLS handshake, wrong credentials, server unreachable | LDAP authentication or connection error |
| Executing search/modify | ACL, schema, timeout, referral, server limit | Query or data error |
| Returning context to pool/cleanup | Broken context, closed pool, expired resource | Resource lifecycle error |

Do not catch every exception and return “user not found”: an incomplete LDAP error does not prove the entry does not exist. The integration layer must propagate failures to the application with appropriate retry, fallback, or error reporting policies.

## 10. Testing proxies and lazy contexts

When testing, separate the following into distinct criteria:

1. **Lazy bean:** is the target bean created at startup, or only after the first call?
2. **Lazy dependency:** can a service receiving a proxy invoke methods and resolve the right target?
3. **Context acquisition:** does each operation normally call `getReadOnlyContext()` or `getReadWriteContext()` as intended?
4. **Cleanup:** on both success and error paths, is the context closed/returned to the pool as expected?
5. **Proxy wrapping:** does the template use the right context source proxy bean, and does the transaction manager receive the right target bean?
6. **Real infrastructure:** are LDAP downtime, bad certificates, revoked credentials, timeouts, and ACLs represented by sensible errors?

### 10.1. Unit testing context lifecycle with `LdapTemplate`

With Mockito and JUnit 5, you can verify acquire/close behavior for an isolated read operation:

```java
import static org.mockito.Mockito.*;

import javax.naming.directory.DirContext;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;

class LdapTemplateContextLifecycleTest {
    @Test
    void closesContextAfterReadOnlyOperation() throws Exception {
        ContextSource source = mock(ContextSource.class);
        DirContext context = mock(DirContext.class);
        when(source.getReadOnlyContext()).thenReturn(context);

        LdapTemplate template = new LdapTemplate(source);
        template.executeReadOnly(ctx -> {
            ctx.getAttributes("uid=lan,ou=people");
            return null;
        });

        verify(source, times(1)).getReadOnlyContext();
        verify(context, times(1)).close();
    }
}
```

This test checks the **Java call path** and `LdapTemplate`'s callback; it does not prove a real LDAP server received a request, nor does it prove a pool closed a socket. If `source` is a pooling or transaction-aware wrapper, the meaning of `close()` can differ from a plain source.

### 10.2. Integration tests require a representative environment

Against a test LDAP server or embedded LDAP with an appropriate schema, verify:

- Correct `ContextSource.base`: `uid=lan,ou=people` points to the right full DN.
- Read queries succeed using a bind account with only necessary permissions.
- Bad TLS/credentials return clear errors; enabling `@Lazy` does not cause the application to report false success.
- Concurrent operations do not share stateful contexts outside their designed scope.
- When pooling is enabled, broken contexts are evicted/validated per actual policy.
- When using a transaction-aware proxy, rollback scenarios are tested within “compensating” limits, without assuming server-side atomicity.
- If using `SingleContextSource` for multiple result pages, verify complete data and that the context is released when the callback ends.

Test one special scenario as well: **the LDAP server is down at startup but recovers before the first request**. With lazy configuration, the application may start up, so verify whether the first request connects properly. Conversely, if the directory is mandatory, decide whether starting up in an unready state is acceptable.

## 11. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| `@Lazy` is declared, so definitely no LDAP connection exists yet | The bean/proxy is resolved lazily; actual connections depend on the provider and other beans' activity |
| Every `ContextSource` proxy defers bean creation | LDAP proxies mainly wrap context acquisition/usage for specific purposes |
| `getReadOnlyContext()` guarantees the server rejects all write commands | Only the LDAP server and ACLs form a reliable authorization boundary |
| `LdapTemplate` is a singleton, so it uses one singleton `DirContext` | The template can acquire and close contexts per operation; pools/wrappers alter this policy |
| `close()` always closes the physical socket immediately | Proxies/pools may intercept `close()` or return the resource to a pool |
| `SingleContextSource` means pooling | It holds one context within a callback; a pool manages multiple contexts across borrows |
| Transaction-aware proxy guarantees ACID rollback | Compensating mechanisms have limits, especially when connections drop |
| `@Lazy` makes LDAP faster | It changes initialization timing, not filters, indexes, or network speed |
| Enabling a proxy/lazy skips timeouts, TLS, or credentials | Connection and security constraints still need configuration |
| Unit tests mocking contexts prove real LDAP integration is right | Separate integration tests are needed to verify real bind, schema, ACLs, and TLS |

## 12. Self-check hands-on exercise

Suppose an application has an `LdapTemplate` using `ContextSource.base = "dc=example,dc=org"`. The directory contains:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
```

**Questions:**

1. If a service is constructed with `@Lazy LdapTemplate` via constructor injection, can we guarantee the `LdapTemplate` bean has not been created anywhere in the application?
2. What kind of object does `ContextSource` provide to `LdapTemplate` for LDAP operations?
3. Why is `TransactionAwareContextSourceProxy` not equivalent to `@Lazy`?
4. If two steps of paged results must run on the same connection, which wrapper is an option to look into?
5. Why should you not store a single `DirContext` in a singleton field shared across all requests?
6. Does a unit test verifying `DirContext.close()` was called prove the TCP connection closed?
7. If LDAP is a mandatory dependency for every request, should all connection errors be deferred until the first request?
8. In this example, to `lookup` Lan via the template that already has a base set, what should the relative DN be?

**Answers and explanations:**

1. No. `@Lazy` at an injection point creates a dependency-resolution proxy for **that injection site**; another bean may already have caused the target to be created earlier.
2. A JNDI `DirContext`, which may be wrapped/proxied according to the source configuration.
3. The transaction-aware proxy intervenes in the transaction context/context lifecycle, whereas `@Lazy` concerns bean resolution/instantiation timing.
4. `SingleContextSource` with a single-context callback; you must test how the server handles cookies and cleanup.
5. Contexts carry state, lifecycle, and timeouts and may not be safe to share across threads; let the template/pool manage the proper scope.
6. No. `close()` may be interpreted by a wrapper/pool as “return context”, and mocks have no real sockets.
7. It depends on operational requirements; systems strictly dependent on LDAP usually need readiness checks or clear fail-fast behavior. Do not use lazy init to hide an outage.
8. `uid=lan,ou=people`. The `dc=example,dc=org` portion already belongs to `ContextSource`'s base context.

## 13. Summary and references

A **`ContextSource` proxy** is a layer preserving the `ContextSource` interface to customize how `DirContext` instances are issued, wrapped, and released. Each wrapper has a distinct purpose: compensating transactions, keeping one context for a group of operations, pooling, or observation. Spring's **lazy initialization** is a separate IoC-layer mechanism to defer bean creation/resolution. When an actual LDAP connection opens depends on the provider, configuration, and when the application requests an operation.

When configuring Spring LDAP, choose mechanisms based on concrete goals, manage `DirContext` lifecycle properly, verify TLS/ACLs/timeouts, and test behavior when LDAP is unavailable. Combining `ContextSource` with `LdapTemplate` or `LdapClient` keeps JNDI and connection handling in the integration layer while business code sees only the directory capabilities it needs.

Official documentation:

- [Spring LDAP — ContextSource API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/ContextSource.html): contract for issuing contexts for LDAP operations.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): lifecycle, searching, closing contexts, and exception translation.
- [Spring LDAP — TransactionAwareContextSourceProxy](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/transaction/compensating/manager/TransactionAwareContextSourceProxy.html): proxy integrating compensating transactions.
- [Spring LDAP — SingleContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/SingleContextSource.html): holds a single context for a callback, useful for paged results.
- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): context pooling, validation, and implementation limitations.
- [Spring LDAP — Observability Support](https://docs.spring.io/spring-ldap/reference/observability.html): observation wrappers and metrics.
- [Spring Framework — Lazy-initialized Beans](https://docs.spring.io/spring-framework/reference/core/beans/dependencies/factory-lazy-init.html): lazy bean initialization policies.
- [Spring Framework — `@Lazy` API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/annotation/Lazy.html): lazy-resolution proxy at injection points.
