# Checking Template Shareability and Context Sharing Limits Across Threads

In a Spring Data LDAP application, **LdapTemplate** is typically a shared Spring bean across many requests. As traffic grows, multiple threads may concurrently call repositories or methods such as **search**, **lookup**, and **modifyAttributes**. Two questions must be separated: can the Template be shared, and can a **DirContext** be shared?

**LdapTemplate** holds configuration and delegates acquiring/closing contexts to **ContextSource**; it is suitable as a shared bean once configuration is complete. **DirContext/LdapContext** is a specific JNDI working session with the directory and is not guaranteed to be safe when multiple threads operate on it concurrently. Each independent operation needs a context with its own lifecycle.

This lesson belongs to the **Connections** chapter of the **SPRING_DATA_LDAP** module. It covers thread safety of Template, ContextSource, DirContext, NamingEnumeration, connection pools, SingleContextSource, transaction-aware contexts, thread-local state, asynchronous execution, and testing thread contention.

> **Rule of thumb:** Share configured `LdapTemplate` and `ContextSource` beans; never store `DirContext`, `LdapContext`, `NamingEnumeration`, or mutable `DirContextOperations` in singleton fields for multiple threads to share.

## 1. Distinguishing Template, ContextSource, and DirContext

| Component | Responsibility | Multi-threaded Usage |
| --- | --- | --- |
| **LdapTemplate** | Search, lookup, bind, modify, rename, unbind APIs; manages context/enumeration lifecycle | Shared singleton bean once configured |
| **ContextSource** | Creates or supplies read-only/read-write/authenticated `DirContext` instances | Shared bean; configure pooling and authentication carefully |
| **DirContext / LdapContext** | Executes JNDI operations on a specific context/session | Keep within an operation/callback scope; never share concurrently |
| **NamingEnumeration** | Iterates results produced by a Context | Iterate and close within the same context ownership scope |
| **DirContextOperations** | Holds DN, attributes, and pending modifications | Never share a mutable instance across requests/threads |

~~~mermaid
flowchart TD
    A["HTTP Thread 1"] --> T["Singleton LdapTemplate"]
    B["HTTP Thread 2"] --> T
    C["Worker thread 3"] --> T
    T --> S["ContextSource"]
    S --> P["Pool / Context factory"]
    P --> C1["DirContext A"]
    P --> C2["DirContext B"]
    P --> C3["DirContext C"]
    C1 --> L["LDAP server"]
    C2 --> L
    C3 --> L
~~~

Threads can invoke the same Template; `ContextSource` supplies an appropriate context for each operation. When an operation finishes, the Template closes the context or returns it to the pool via its wrapper.

## 2. Why Can LdapTemplate Be Shared?

**LdapTemplate** encapsulates acquiring a context, running the LDAP operation, iterating `NamingEnumeration`, translating `NamingException`, and closing resources. The API saves the application from opening and closing a context around every search/lookup/modify call.

Example bean configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
class LdapConfiguration {
    @Bean
    LdapContextSource contextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://ldap.lab.example:636");
        source.setBase("dc=lab,dc=example");
        source.setUserDn("uid=app-reader,ou=services,dc=lab,dc=example");
        source.setPassword(System.getenv("LDAP_BIND_PASSWORD"));
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
~~~

Spring manages a single `LdapTemplate` bean that can be injected into multiple services/repositories. Once the application context finishes initializing, threads invoke Template methods independently.

**Crucial condition:** Do not mutate shared configuration after the bean begins serving requests. Avoid altering `ContextSource`, URLs, base DN, credentials, exception flags, or converters between operations. If endpoints/credentials must change, use a proper lifecycle/configuration refresh rather than mutating a bean actively used by multiple threads.

### 2.1. Stateless Service Example

~~~java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class DirectoryLookupService {
    private final LdapTemplate ldapTemplate;

    public DirectoryLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findUidsBySurname(String surname) {
        return ldapTemplate.search(
            query().base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("sn").is(surname),
            attrs -> (String) attrs.get("uid").get()
        );
    }
}
~~~

The service stores no context, enumeration, or mutable results as shared state. Each invocation creates its own query and returns its own list.

### 2.2. Do Not Store a Context in a Singleton

~~~java
// Do not use: a single DirContext shared across requests.
@Service
class UnsafeDirectoryService {
    private final DirContext sharedContext;

    UnsafeDirectoryService(DirContext sharedContext) {
        this.sharedContext = sharedContext;
    }
}
~~~

If direct context access is required, acquire a context scoped to a single operation and close/return it properly.

## 3. DirContext Is Not Guaranteed Thread-Safe

The JNDI `Context`/`DirContext` API does not guarantee synchronization across concurrent access by multiple threads. The Java SE API explicitly states that threads sharing a single `Context` instance must synchronize externally, whereas threads operating on separate `Context` instances need not lock against one another under that contract.

The JDK LDAP provider is also optimized for single-threaded access on a given context. A context may hold authentication state, environment properties, referrals, controls, or operation results. If two threads use the same instance, they can interleave operations, overwrite request controls, or close the context while the other thread is still using it.

~~~java
DirContext context = contextSource.getReadOnlyContext();

// Thread A
NamingEnumeration<SearchResult> resultsA =
    context.search("ou=people", "(uid=linh)", controls);

// Thread B uses the same context before A finishes iterating
NamingEnumeration<SearchResult> resultsB =
    context.search("ou=groups", "(cn=developers)", controls);
~~~

This is an example of broken context ownership, not production code. Outcomes depend on provider and timing: `NamingException`, corrupted enumeration state, prematurely closed contexts, or hard-to-reproduce bugs.

### 3.1. Separate Contexts Do Not Necessarily Mean Separate TCP Connections

Two threads using two distinct `DirContext` instances may be backed by separate physical connections via the provider/pool, or multiple contexts may share certain underlying resources depending on the implementation. What must be guaranteed at the application layer is that each thread owns its own context instance.

There is no need to globally lock all LDAP access simply because threads talk to the same server. A global lock typically hurts throughput; let Template/`ContextSource` issue separate contexts and use pooling if connection reuse is needed.

### 3.2. Context Operations Are Not Finished While an Enumeration Remains Open

JNDI specifies that an operation returning a `NamingEnumeration` is not considered complete until the enumeration has been consumed/closed; following referrals generated by that operation also falls within that scope. Therefore:

- Do not close the context after obtaining the enumeration before finishing iteration.
- Do not return the enumeration out of a callback for another thread to iterate.
- Close the enumeration in `finally` or `try-with-resources` if the concrete type implements `AutoCloseable`.
- Let `LdapTemplate.search` manage enumerations when using standard search APIs.

## 4. ContextSource Supplies Contexts by Need

**ContextSource** is responsible for configuring and creating/supplying `DirContext` instances. Core APIs include:

| Method | Purpose |
| --- | --- |
| **getReadOnlyContext()** | Acquire a context for read operations |
| **getReadWriteContext()** | Acquire a context for write operations |
| **getContext(principal, credentials)** | Create a context authenticated with a specific principal/credentials |

The Template normally invokes the appropriate method and manages closing the context. When using `ContextSource` directly, application code is responsible for closing the context on all paths, including when exceptions occur.

Standard `ContextSource` implementations in Spring LDAP are designed to serve repeated context requests. If you implement a custom `ContextSource`, never cache a single `DirContext` in a field and hand it back to every caller; the implementation must create/supply contexts with independent lifecycles and handle closing/returning properly.

### 4.1. Using executeReadOnly/executeReadWrite When JNDI APIs Are Needed

If `LdapTemplate` lacks a matching method and direct `DirContext` access is required, use callbacks:

~~~java
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.LdapTemplate;

public Attributes readAttributes(
        LdapTemplate ldapTemplate,
        String relativeDn) {
    return ldapTemplate.executeReadOnly(
        ctx -> ctx.getAttributes(relativeDn)
    );
}
~~~

The Template acquires a read-only context, runs the callback, translates exceptions, and closes/returns the context after the callback finishes. The callback must never return the `DirContext` itself, a `NamingEnumeration`, or objects tied to the context for use on another thread.

Write example:

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

public void updateDescription(
        LdapTemplate ldapTemplate,
        String relativeDn,
        String description) {
    ldapTemplate.executeReadWrite(ctx -> {
        ModificationItem[] mods = {
            new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("description", description)
            )
        };
        ctx.modifyAttributes(relativeDn, mods);
        return null;
    });
}
~~~

**executeReadOnly** and **executeReadWrite** suit special cases; the Javadoc does not treat `executeReadOnly` as a replacement for `search`. For searches, prefer the Template's `search` methods so the Template manages the enumeration automatically.

## 5. NamingEnumeration and Objects Returned from Callbacks

**NamingEnumeration** is a resource that can remain tied to the context and network. Never store it in fields, caches, or pass it into a `CompletableFuture` for another thread to iterate after the callback completes.

~~~java
// Do not do this:
NamingEnumeration<SearchResult> findLater() {
    return ldapTemplate.executeReadOnly(
        ctx -> ctx.search("ou=people", "(objectClass=person)")
    );
}
~~~

When the callback finishes, the Template may close the context; the returned enumeration is then invalid.

Instead, materialize data inside the callback and return an independent Java object:

~~~java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

List<String> readCnValues(LdapTemplate ldapTemplate) {
    return ldapTemplate.executeReadOnly(ctx -> {
        List<String> values = new ArrayList<>();
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[]{"cn"});

        NamingEnumeration<SearchResult> rows = ctx.search(
            "ou=people", "(objectClass=inetOrgPerson)", controls
        );
        try {
            while (rows.hasMore()) {
                SearchResult row = rows.next();
                Object cn = row.getAttributes().get("cn").get();
                values.add(String.valueOf(cn));
            }
        } finally {
            rows.close();
        }
        return values;
    });
}
~~~

This example closes the enumeration in `finally` for compatibility across different JNDI providers. The resulting `List<String>` no longer depends on the context once the callback exits.

## 6. DirContextOperations Can Also Hold Mutable State

**DirContextOperations/DirContextAdapter** holds the DN, attributes, and pending changes. It is a mutable object: calling `setAttributeValue`, `addAttributeValue`, or `removeAttributeValue` mutates internal state.

~~~java
DirContextOperations entry =
    ldapTemplate.lookupContext("uid=linh,ou=people");
entry.setAttributeValue("description", "Updated by request A");
ldapTemplate.modifyAttributes(entry);
~~~

Never put an entry into a singleton field and let request A and request B edit the same instance. Both can overwrite each other's values or modification sets. Fetch a fresh instance with `lookupContext` per operation, update, and submit within the same business flow.

### 6.1. Do Not Share an Entity Being Modified

An ODM entity like `DirectoryPerson` can also be mutable. If two threads share one Java object and edit `mail`/`description` fields, a Java data race occurs before any LDAP operation runs. Use separate objects per request, immutable DTOs, or explicit synchronization.

### 6.2. Avoid Retaining References to Context-Backed Attributes Long-Term

When reading `Attributes` or `Attribute` from JNDI, copy needed data into application DTOs/collections within the current scope. Do not assume every implementation returns fully detached or thread-safe snapshot objects.

## 7. Sharing ContextSource and Connection Pooling

Under heavy LDAP traffic, opening a new connection per operation can be costly. Spring LDAP provides per-`ContextSource` pooling to reuse `DirContext` instances and configure validation.

Key points:

- The pool can manage read-only and read-write contexts separately.
- **max-active** limits active contexts per type.
- **max-total** limits total active contexts in the pool.
- **max-idle** and **min-idle** control idle context counts.
- Validation can check contexts on borrow/return or while idle.
- Borrowed contexts must be closed properly so the wrapper returns them to the pool.

Example XML pool configuration (Spring LDAP XML namespace syntax):

~~~xml
<ldap:context-source
    url="ldaps://ldap.lab.example:636"
    base="dc=lab,dc=example"
    username="uid=app-reader,ou=services,dc=lab,dc=example"
    password="${LDAP_BIND_PASSWORD}">
    <ldap:pooling
        max-active="16"
        max-total="32"
        max-idle="8"
        min-idle="2"
        test-on-borrow="true"
        test-while-idle="true" />
</ldap:context-source>
~~~

This is an illustrative configuration example; add the appropriate namespace/schema and pool dependency compatible with your Spring LDAP version. In newer Spring LDAP releases, pool packages and Commons Pool generations may differ from older versions; use the API matching your project's BOM version.

### 7.1. Pooling Does Not Mean One Context Is Used Concurrently

The pool hands a context to one caller at a time. After the operation completes and the context is closed through the wrapper, the context can be issued to another caller. Never retain a reference to a closed/returned context, because the pool may hand that exact instance to another thread.

### 7.2. Pooling and Custom AuthenticationSource

Spring LDAP documents an important limitation: **PoolingContextSource** assumes contexts obtained via `getReadOnlyContext` share identical environments with each other, and similarly for `getReadWriteContext`. If you attach an `AuthenticationSource` supplying per-thread/per-user credentials to a pool, the pool may be initialized with the first user's credentials; subsequent requests may receive contexts carrying those credentials instead of the requesting thread's credentials.

Therefore, **never use a shared service-account style pool to simulate a per-user-identity pool**. For user-credential authentication, use a dedicated supported authenticated-context flow (e.g., `getContext(principal, credentials)`), verify your specific version's behavior, and keep personal contexts out of shared pools.

## 8. Connection Pool, Thread Count, and Pressure on the LDAP Server

The application's thread pool and the LDAP connection pool are two independent resources:

~~~text
HTTP executor: 100 worker threads
LDAP pool:      16 read-only + 8 read-write contexts
LDAP server:    its own connection and search concurrency limits
~~~

When 100 requests call LDAP simultaneously, only a subset can borrow contexts from the pool at the same time. Remaining requests must wait, time out, or get rejected depending on pool configuration. Increasing worker threads alone does not make LDAP faster; it may only increase waiters and memory usage.

### 8.1. Sizing the Pool by Context Hold Time

An initial estimate via Little's Law:

~~~text
Concurrent LDAP operations ≈ arrival rate × average context hold time

Example:
  40 LDAP operations/second × 0.10 second
  ≈ 4 busy contexts on average
~~~

This estimates only average load. Account for bursts, tail latency percentiles, retries, paged searches, server capacity, and application instance count. Never mechanically set `max-active` equal to total HTTP workers.

### 8.2. Pool Observability

Monitor at least:

- Active/idle context counts for read-only and read-write pools.
- Borrow wait time and waiter count.
- Context hold duration and LDAP operation duration.
- Rate of invalidated contexts / validation failures.
- `CommunicationException`, timeouts, and server unavailable errors.
- Actual open LDAP connections on each server node.

If the pool runs out, identify contexts held too long, unclosed enumerations, blocking callbacks, or unreturned connections. Never just raise `max-total` before finding the root cause.

## 9. SingleContextSource: Keeping the Same Connection Inside a Callback

Some protocol flows require **the same LDAP context/connection across multiple consecutive operations**. A classic example is the **paged results control**: the previous page's response returns a cookie; the client sends that cookie in the next request to fetch the next page. The cookie is often bound to the exact LDAP session/context the server used to issue it.

Spring LDAP provides **SingleContextSource.doWithSingleContext(...)** to execute a callback using one context acquired from `ContextSource`. When the callback finishes, the wrapper is disposed properly.

~~~java
import java.util.LinkedList;
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.support.SingleContextSource;

List<String> readSeveralPages(ContextSource contextSource) {
    final int pageSize = 200;
    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
    PagedResultsControlExchangeDirContextProcessor processor =
        new PagedResultsControlExchangeDirContextProcessor(pageSize);
    AttributesMapper<String> mapper = attrs ->
        (String) attrs.get("cn").get();

    return SingleContextSource.doWithSingleContext(
        contextSource,
        operations -> {
            List<String> names = new LinkedList<>();
            do {
                List<String> page = operations.search(
                    "ou=people",
                    "(&(objectClass=inetOrgPerson))",
                    controls,
                    mapper,
                    processor
                );
                names.addAll(page);
            } while (processor.hasMore());
            return names;
        }
    );
}
~~~

This example uses one processor for one paging sequence and keeps all page requests within the same callback. Confirm the server supports the paged results control; some servers cap page size or do not support the control. In real applications, `mapper` and `SearchControls` should be local to each invocation.

### 9.1. Do Not Turn SingleContextSource into a Shared Singleton Context

`SingleContextSource` serves a single workflow that needs to retain a context within one scope. Never create a global instance and share the underlying context across requests. Two independent paging requests need two separate scopes; never mix cookies, processors, or result state between them.

Never return **LdapOperations**/context wrappers or a processor still attached to the context out of the callback. Return materialized data such as a `List`, DTO, or immutable result.

### 9.2. Stateful Processors Also Need Their Own Scope

**PagedResultsControlExchangeDirContextProcessor** holds the cookie and page state. Create a new processor for each paging sequence. Never keep a mutable processor in a singleton field across threads; request A's cookie could be overwritten by request B.

## 10. Request Controls and State Attached to LdapContext

Certain LDAP operations use controls, such as paged results, server-side sorting, password policy, or assertion controls. With Spring LDAP, **DirContextProcessor** enables pre-processing and post-processing a context around a search. A processor can read response controls or retain state needed for the next page.

~~~java
public interface DirContextProcessor {
    void preProcess(DirContext ctx) throws NamingException;
    void postProcess(DirContext ctx) throws NamingException;
}
~~~

When using a processor:

- Instantiate a separate processor per operation/paging sequence if the processor is stateful.
- Never share an `LdapContext` holding request controls across threads.
- Never let one request's response cookie be reused by another request.
- Always run post-processing and close resources per the Template API.
- Verify the server supports the control; do not assume all LDAP servers implement the same extensions.

**LdapContext** has an API managing request controls. Controls attached to a context can affect subsequent operations on that same context. This is another reason to avoid global contexts or holding onto a context after an operation finishes.

## 11. Transactions and Thread-Bound Contexts

The core LDAP protocol does not define SQL-equivalent transactions; LDAP servers do not provide general multi-operation transactions like relational databases. Spring LDAP supports **client-side compensating transactions** via **ContextSourceTransactionManager**.

In a properly configured transaction, Spring LDAP:

- Records necessary prior state before mutating operations.
- Keeps the same `DirContext` within the transaction scope.
- On rollback, executes compensating operations attempting to restore prior state.
- On commit, ends the transaction scope and releases the context.

This is **client-side compensation**, not a server-side atomic transaction. Compensating rollback can fail if the directory changes concurrently, the server disconnects, or the undo operation is no longer valid.

### 11.1. Transaction-Aware ContextSource

The Template is configured to use **TransactionAwareContextSourceProxy**, while **ContextSourceTransactionManager** receives the actual target `ContextSource`. The proxy makes returned `DirContext` instances transaction-aware: avoiding closing the context mid-transaction and recording modifications so compensation can run on rollback.

Configuration-level wiring example:

~~~java
@Bean
ContextSource transactionAwareContextSource(
        ContextSource targetContextSource) {
    return new TransactionAwareContextSourceProxy(targetContextSource);
}

@Bean
PlatformTransactionManager ldapTransactionManager(
        ContextSource targetContextSource) {
    return new ContextSourceTransactionManager(targetContextSource);
}

@Bean
LdapTemplate ldapTemplate(
        @Qualifier("transactionAwareContextSource")
        ContextSource transactionAwareContextSource) {
    return new LdapTemplate(transactionAwareContextSource);
}
~~~

This is a wiring example requiring the corresponding Spring LDAP transaction and Spring transaction imports. The target `ContextSource` bean must be configured first; the Template uses the proxy, whereas the transaction manager uses the underlying `ContextSource`. If the Template uses the raw `ContextSource` instead of the proxy, operations may not participate in transactions as expected.

Conceptual diagram:

~~~mermaid
sequenceDiagram
    participant T as Thread A
    participant M as ContextSourceTransactionManager
    participant P as TransactionAwareContextSourceProxy
    participant D as DirContext
    participant L as LDAP server
    T->>M: begin transaction
    M->>P: bind transaction resource
    P->>D: acquire context for transaction
    T->>D: bind / modify / rename
    D->>L: LDAP operations
    T->>M: commit or rollback
    M->>D: finalize or run compensation
    M->>P: release transaction resource
~~~

### 11.2. Transaction Context Does Not Automatically Propagate to Other Threads

Spring LDAP's transaction resource is bound to the thread executing the transaction (via transaction synchronization/resource holder). If code inside a transaction invokes **`@Async`**, **`CompletableFuture.runAsync(...)`**, or submits to an `Executor`, the worker thread does not automatically inherit the caller thread's transaction context.

Unsafe transaction-boundary example:

~~~java
@Transactional("ldapTransactionManager")
public void updateDirectory() {
    ldapTemplate.modifyAttributes(...);

    CompletableFuture.runAsync(() -> {
        // This is a different thread; not part of the transaction above by default.
        ldapTemplate.modifyAttributes(...);
    });
}
~~~

The async operation may run after the outer transaction commits or rolls back. It may also borrow a different context and not be compensated with the transaction. When consistency is needed, design an explicit workflow: synchronous transaction scope, outbox/job, or explicit compensation; never expect `ThreadLocal` to propagate automatically into executors.

### 11.3. A Transaction Is Not a Mutex Across All Threads

A transaction holds its context for one execution flow; it does not lock the directory against other transactions or other clients. The LDAP server can still accept updates from other applications while a compensating transaction runs. Design must account for concurrent updates and the possibility that compensating rollback cannot restore an exact prior snapshot.

## 12. ThreadLocal, SecurityContext, and Request State

Several frameworks store state per thread:

| State | Typical Scope | Automatically Propagates to Other Threads? |
| --- | --- | --- |
| Spring transaction resource | Current thread | No |
| Spring SecurityContext | Per `SecurityContextHolder` strategy | Not by default across arbitrary executors; requires proper wrapper/strategy |
| MDC / logging context | Current thread | Not by default |
| Request attributes | Request thread | Not by default |
| LDAP `DirContext` | Specific context instance | Never share concurrently |

Never use `ThreadLocal` to hold a `DirContext` indefinitely. Thread pools reuse worker threads across different requests; if context/credentials are not cleaned up properly, a later request could inadvertently run under an earlier identity or stale state.

If you need to pass `SecurityContext` or trace context to workers, use framework-supported propagation mechanisms. Pass only necessary identity/authorization info and let the worker acquire a fresh LDAP context via Template/`ContextSource`. Never pass `DirContext` or `NamingEnumeration` directly through a queue.

## 13. Asynchronous Execution and Parallel Streams

Each async task should receive immutable inputs (validated DN, query parameters, correlation ID) and invoke `LdapTemplate` itself. Never capture a context inside a lambda.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import org.springframework.ldap.core.LdapTemplate;

CompletableFuture<PersonDto> loadPersonAsync(
        Executor executor,
        LdapTemplate ldapTemplate,
        String relativeDn) {
    return CompletableFuture.supplyAsync(
        () -> ldapTemplate.lookup(
            relativeDn,
            attrs -> new PersonDto(
                (String) attrs.get("uid").get(),
                (String) attrs.get("cn").get()
            )
        ),
        executor
    );
}
~~~

Each lookup has its own context managed by the Template. The returned DTO holds no JNDI resources. The example assumes **PersonDto** is an immutable record/class with a matching constructor.

### 13.1. Parallel Streams Do Not Make LDAP Safer Automatically

~~~java
// Do not share a single context across elements of a parallel stream.
names.parallelStream().forEach(name -> {
    ldapTemplate.lookup(name, mapper);
});
~~~

This pattern does not directly share a context if the mapper is stateless and each lookup goes through the Template, yet it can unleash unexpected numbers of concurrent LDAP operations. Parallel stream thread counts are not tuned to LDAP pool/server limits. Prefer an `Executor` with explicit concurrency bounds and monitor pool waiters.

### 13.2. Bounding Concurrency Before Hitting LDAP

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ExecutorService ldapExecutor = new ThreadPoolExecutor(
    4, 8,
    30, TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(100),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
~~~

This example caps concurrent tasks and queue size; 4/8/100 are illustrative numbers only. Factor in the LDAP pool's `max-active`, application replica count, server connection limits, latency, and response-time targets. Shut down the executor on application shutdown.

## 14. Thread-Safe Does Not Mean Business Logic Is Free of Race Conditions

Even when every thread has its own context and shares the Template properly, two operations can still race on the same LDAP entry. Client thread safety does not create a transaction over an entire multi-step business sequence.

Read-modify-write example:

~~~text
Initial entry: description = "A"

Thread 1 reads "A"
Thread 2 reads "A"
Thread 1 writes "B"
Thread 2 writes "C"

Final result: "C"
~~~

There is no Java object-sharing bug in this example; this is a business-level **lost update**. Separate contexts only ensure requests do not share a JNDI session. They do not stop one request from overwriting another request's changes.

### 14.1. One LDAP ModifyRequest vs. Multiple Requests Are Different Scopes

The LDAP server processes modifications within **a single ModifyRequest** as one operation on one entry. However, a sequence of Search, business-rule evaluation, and then Modify spans multiple operations; another client can alter the entry between steps.

~~~text
Search entry
  -> application evaluates current values
  -> Modify entry
~~~

Never treat that sequence as an atomic transaction. If business rules require pre-write state checks, consider an **assertion control** if supported by the server, a version attribute, business locking, or idempotent operations. Verify server capability and result codes when the assertion no longer holds.

### 14.2. Concurrent Add of the Same DN

Two threads may both observe a DN does not exist and both call Add. One request succeeds; the other typically receives **`entryAlreadyExists` (68)**. This is normal directory contention, not a reason to share a context or lock the whole application.

The application must handle duplicates according to business semantics: re-read the entry, verify whether its content matches the expected object, and return an appropriate result. Never swallow all code-68 errors and report success without verification.

### 14.3. A Connection Pool Is Not an Entry Lock

A pool caps concurrent contexts/connections and reuses resources. It does not prevent two threads from editing the same DN. To prevent lost updates, use directory concurrency controls or suitable domain design; growing or shrinking the pool size does not solve business-level atomicity.

## 15. Separating Contexts by Identity and Access Permissions

In many systems, the application uses a **service account** for repository operations. In certain flows, it binds with a user's own credentials to authenticate or perform operations under their permissions. These two cases must not be mixed inside a single shared context.

| Case | Suitable Context | Notes |
| --- | --- | --- |
| Repository / service account | Read-only or read-write context from a preconfigured `ContextSource` | Can be pooled per context type if environment/credentials are uniform |
| User authentication | Context created with user's principal/password | Never cache or share authentication contexts across users |
| Password change / user operation | Context/extended operation per API and server policy | Use TLS/SASL protection and proper permissions |
| Admin reset | Context with minimal delegated admin identity | Never use the current user's context to reset someone else |

### 15.1. Do Not Leak User Credentials Through the Pool

Standard pools assume contexts of the same kind share the same environment and credentials. If each request uses a different principal/password, you cannot safely borrow a pooled context and swap credentials by mutating environment properties on the borrowed context. Doing so risks identity mix-ups or returning a context to the pool in an unexpected state.

For per-user authentication, use the credential-specific context API, process/close immediately after authentication, and never store passwords or contexts in singletons. Carefully check documented pooling limitations for your Spring LDAP version.

### 15.2. Do Not Rely on ThreadLocal to Select the LDAP User

If an `AuthenticationSource` reads the principal from a `ThreadLocal`, ensure it is set and cleared on the same request thread. When running asynchronously, worker threads may lack that principal; if pooling is still active, a context may not carry the identity the code expects. Prefer passing the verified identity explicitly to a service that acquires an appropriate context.

## 16. Common Anti-Patterns

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| Keeping a `DirContext` in a singleton field | Concurrent access, premature close, mixed controls | Use `LdapTemplate` or per-callback contexts |
| Keeping `NamingEnumeration` after callback finishes | Enumeration depends on a closed context | Consume and close within scope, materializing results |
| Returning `DirContext` from `executeReadOnly` | Template closes/returns context after callback | Return DTO/list, never the context |
| Sharing one mutable `DirContextOperations` across requests | Modification state gets mixed | Look up a fresh instance per operation |
| Sharing one paging processor across all requests | Page cookie/state gets overwritten | Create a fresh processor per paging sequence |
| Singleton `SingleContextSource` holding a shared context | Multiple requests share the underlying context | Use `doWithSingleContext` per callback |
| Pooling user-credential contexts without isolating identities | Requests may use another user's credentials | Dedicated auth contexts; do not pool per-user under uniform pool config |
| Running async expecting transaction propagation | Worker does not belong to original transaction | Design synchronous transaction scope or separate workflow |
| Increasing HTTP thread pool to cure pool exhaustion | Increases waiters and LDAP server pressure | Measure context hold time, bound concurrency |
| Assuming thread-safe means no lost updates | Business data overwrites | Use assertion/version/idempotency appropriately |

## 17. Concurrency Testing Against a Real Directory

Unit tests mocking `LdapTemplate` can verify that a service calls the right methods, yet cannot prove context pooling, JNDI concurrency, controls, or LDAP server behavior. You need integration tests with a dedicated directory (e.g., OpenLDAP/UnboundID test server matching your stack) and resettable fixtures.

### 17.1. Testing Multiple Threads Sharing LdapTemplate

~~~java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
class LdapTemplateConcurrencyIT {
    @Autowired
    LdapTemplate ldapTemplate;

    @Test
    void manyThreadsCanUseTheSameTemplate() throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(8);
        try {
            List<Callable<String>> tasks = java.util.stream.IntStream
                .range(0, 32)
                .mapToObj(i -> (Callable<String>) () ->
                    ldapTemplate.lookup(
                        "uid=linh,ou=people",
                        attrs -> (String) attrs.get("uid").get()
                    )
                )
                .toList();

            List<Future<String>> results = executor.invokeAll(tasks);
            for (Future<String> result : results) {
                assertEquals("linh", result.get());
            }
        } finally {
            executor.shutdownNow();
        }
    }
}
~~~

This is an integration test template; it requires an existing DN fixture, Spring Boot LDAP configuration, and JUnit dependencies. The test uses the same singleton Template while each Template call manages its operation's context. If the project targets Java earlier than 16, replace **`Stream.toList()`** with **`Collectors.toList()`**.

### 17.2. Testing Pool Limits

Configure a pool with a small `max-active` in the test environment, then launch many concurrent tasks. Measure:

- Context borrow duration.
- Number of waiting tasks.
- Active operation count.
- Outcome when the pool exhausts or times out.
- Whether contexts are returned after exceptions.

Do not assert a fixed latency number; tests should verify behavior and zero context leaks once all tasks complete.

### 17.3. Testing That Contexts Are Not Shared

If callback code acquires contexts directly, you can instrument `ContextSource` in tests to record context identity per operation. Assert that concurrent callbacks never operate on the same context instance. Do not compare only TCP connection IDs, since providers/pools may reuse physical resources beneath distinct context instances.

### 17.4. Testing Paging with the Same Context

Seed enough entries to exceed page size and execute paging via **`SingleContextSource.doWithSingleContext`**. Verify:

- Total entries match the fixture.
- No pages are duplicated or skipped.
- A fresh processor/cookie is created per call.
- Two concurrent paging requests do not share processor/cookie state.

### 17.5. Testing That Transactions Do Not Propagate to Async

Write an integration test proving operations inside the main transaction are compensated per configuration, whereas an async task runs as an independent operation and is not treated as part of that transaction. Never write tests relying on random timing; use `CountDownLatch`/barriers to control ordering.

## 18. Troubleshooting by Symptom

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Intermittent `ConcurrentModification`/LDAP exceptions | Shared `DirContext` or mutable object | Search singleton fields holding contexts/adapters/enumerations |
| Enumeration errors after callback | Enumeration leaked outside scope | Consume and close inside the callback |
| Pool exhausted despite low request rate | Context unclosed/unreturned, enumeration held | Check active/idle metrics, exception paths, and blocking callbacks |
| Subsequent requests use wrong identity | Pool paired with per-user `AuthenticationSource` | Inspect context credentials and pool config |
| Paging repeats pages or gets invalid cookie | Different context per page or shared processor | Keep within one `SingleContextSource` scope; dedicated processor |
| Async operation does not roll back | Transaction resource bound to original thread | Do not assume transactions propagate across `Executor` |
| Two requests overwrite `description` | Business-level lost update | Check read-modify-write; use assertion/version if server supports it |
| Adding same DN sometimes returns 68 | Two requests called Add concurrently | Re-read and verify entry after duplicate error |
| Adding workers increases latency | Pool/server cannot sustain concurrency | Bound executor, measure borrow wait and LDAP latency |
| Context fails after returning to pool | Stale connection or unreset state | Enable validation, invalidation, and check wrapper/version |

### 18.1. Diagnostic Flowchart

~~~mermaid
flowchart TD
    A["Error when multiple threads call LDAP"] --> B{"Is DirContext shared?"}
    B -->|Yes| C["Isolate context per operation/callback"]
    B -->|No| D{"Is enumeration or processor retained?"}
    D -->|Yes| E["Scope resources within one block"]
    D -->|No| F{"Pool exhausted or credentials mixed?"}
    F -->|Yes| G["Check pool metrics and AuthenticationSource"]
    F -->|No| H{"Race on read-modify-write?"}
    H -->|Yes| I["Add assertion/version or conflict handling"]
    H -->|No| J["Check server limits, timeouts, and logs"]
    C --> K["Concurrency integration test"]
    E --> K
    G --> K
    I --> K
    J --> K
~~~

## 19. Pre-Deployment Multi-Threading Checklist

~~~text
[ ] LdapTemplate is fully configured before serving requests
[ ] ContextSource is not mutated while in use
[ ] No DirContext/LdapContext stored in singleton fields
[ ] Every direct callback has an explicit context scope
[ ] NamingEnumeration is consumed and closed before callback exits
[ ] Mutable DirContextOperations/entities are not shared across requests
[ ] Read-only/read-write pools are sized to server capacity
[ ] User credentials are not pooled if environments are non-uniform
[ ] Paged-results processor/cookie is created separately per request
[ ] SingleContextSource wraps only a single workflow/callback
[ ] Transaction-aware ContextSource is wired properly
[ ] Transaction/SecurityContext is not expected to propagate across Executors automatically
[ ] Business-level lost updates are handled explicitly
[ ] Executor concurrency aligns with LDAP pool and server capacity
[ ] Integration tests cover concurrency, pool exhaustion, and paging
[ ] Logs/metrics never expose passwords or credentials
~~~

## 20. Hands-on Exercises, Review Questions, and Key Takeaways

### 20.1. Hands-on Exercises

1. Declare a singleton `LdapTemplate` and invoke `lookup` concurrently from 8 threads.
2. Write an intentionally flawed service with a shared `DirContext` field; explain why JNDI does not guarantee thread safety for that instance.
3. Refactor the service to `executeReadOnly`/`executeReadWrite` callbacks and ensure the context never escapes the callback.
4. Write a search returning a `List` of DTOs; close `NamingEnumeration` in `finally`.
5. Configure a pool with a small `max-active` and observe borrow wait when multiple tasks call LDAP concurrently.
6. Use a per-user `AuthenticationSource` in a lab environment, then test the limitation when combined with `PoolingContextSource`.
7. Write a paged search using `SingleContextSource.doWithSingleContext`; instantiate a separate processor per request.
8. Configure `ContextSourceTransactionManager` and `TransactionAwareContextSourceProxy`; test compensating rollback in the lab.
9. Invoke an operation via an `Executor` inside a transaction and prove the worker does not automatically join the original transaction.
10. Have two requests concurrently read/update an attribute; observe the lost update and propose an assertion/version mechanism if supported by the server.
11. Write an integration test using `CountDownLatch` to coordinate two concurrent operations.
12. Record active/idle/waiter metrics and determine an appropriate pool size for the test workload.

### 20.2. Review Questions

1. Why can a singleton `LdapTemplate` be called from multiple threads while a `DirContext` should not be shared concurrently?
2. Which kinds of contexts does `ContextSource` create/supply?
3. How does JNDI define concurrent access on the same `Context` instance?
4. Why does an open `NamingEnumeration` mean the operation has not finished?
5. Why must `DirContext` or `NamingEnumeration` never be returned from an `executeReadOnly` callback?
6. How can `DirContextOperations` cause data races?
7. What are the roles of read-only and read-write context pools?
8. Why does `PoolingContextSource` have limitations when used with a per-user `AuthenticationSource`?
9. What problem does `SingleContextSource` solve when using the paged results control?
10. Why does each paging request need its own processor/cookie?
11. Are Spring LDAP transactions server-side transactions or client-side compensation?
12. Why does the transaction resource not propagate automatically to a `CompletableFuture` thread?
13. Does client-side thread safety prevent lost updates on LDAP entries?
14. When a pool runs out, which metrics should you inspect before increasing `max-active`?
15. How do you test that a shared Template is safe under concurrent load?

### 20.3. Key Takeaways

**LdapTemplate and ContextSource** are normally shared beans once configured. The Template automatically manages acquiring contexts, running LDAP operations, iterating enumerations, and closing resources. **DirContext/LdapContext** is not guaranteed by JNDI to be synchronized when multiple threads access the same instance; each operation needs its own context scope. **NamingEnumeration**, **DirContextOperations**, stateful processors, and request controls must likewise stay within their proper ownership scope.

Connection pools reuse contexts after callers return resources; pooling does not turn a context into a concurrently shareable object and is not an entry lock. **SingleContextSource** holds the same context across a callback when protocol flows like paging require it; **TransactionAwareContextSourceProxy** and **ContextSourceTransactionManager** support thread-bound client-side compensating transactions. Async tasks are separate execution flows; pass immutable DTOs/identities and let workers acquire fresh contexts. Finally, thread safety does not replace handling lost updates or business-level concurrency rules.

## References

- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): context management, search, `executeReadOnly`, and `executeReadWrite`.
- [Spring LDAP — ContextSource API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/ContextSource.html): creating/supplying read-only, read-write, and authenticated contexts.
- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): pooling, validation, read-only/read-write pools, and `AuthenticationSource` limitations.
- [Spring LDAP — SingleContextSource API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/SingleContextSource.html): holding a single context across a callback.
- [Spring LDAP — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html): `DirContextProcessor`, request controls, and paged results.
- [Spring LDAP — Transaction Support](https://docs.spring.io/spring-ldap/reference/transaction-support.html): `ContextSourceTransactionManager` and compensating transactions.
- [Spring LDAP — TransactionAwareContextSourceProxy API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/transaction/compensating/manager/TransactionAwareContextSourceProxy.html): transaction-bound contexts.
- [Oracle Java SE — Context, Concurrent Access](https://docs.oracle.com/en/java/javase/24/docs/api/java.naming/javax/naming/Context.html): concurrent access rules and `NamingEnumeration` lifecycle.
- [Oracle JNDI FAQ — LDAP Contexts](https://docs.oracle.com/javase/tutorial/jndi/ldap/faq.html): JDK LDAP provider and multi-threaded context sharing.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): executors and asynchronous task execution.
