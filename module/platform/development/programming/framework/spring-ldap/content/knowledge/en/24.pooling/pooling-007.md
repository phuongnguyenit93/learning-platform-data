# Do Not Return a Closed Context to the Pool

## 1. Problem and Objective

In **Spring LDAP**, Java applications typically use `LdapTemplate`, `LdapClient`, or Object-Directory Mapping (ODM) to search, authenticate, and modify entries in a directory service. These operations require an LDAP context provided by `ContextSource`. Creating a new context may require opening a TCP connection, negotiating TLS, binding, and initializing a network session, so **pooling** helps reuse healthy connections to reduce latency and system overhead.

A pool is only beneficial when every returned context remains **safe to use**. If a real context has already been closed, its socket dropped, or its TLS/LDAP session invalidated, yet it is still placed back into the idle list, the next request may borrow a dead connection, encounter a `CommunicationException`, or waste time waiting before retrying. In authentication and directory access systems, improper context reuse can also affect bind state or access identity.

**A distinction to make immediately:** inside a pool, calling `close()` can carry **two different meanings**:

- On a **proxy/context lent by the pool**, `close()` is typically an operation that **returns usage rights (logical close/release)** to the pool. The underlying physical object remains open if healthy; that is normal behavior.
- On a **physical JNDI context**, `close()` closes the resource it manages. Once physically closed or broken, it **must not** be placed back into the pool of reusable resources; it must be removed/destroyed (*invalidate/destroy*).

Therefore, the rule "**Do not return a closed context to the pool**" applies to **physical contexts that are already closed or no longer valid**. It does not mean forbidding clients from calling `close()` on a borrowed proxy: in an appropriate pooling mechanism, that very call is how the proxy is returned to the pool. This lesson shows how to manage this boundary, from Spring LDAP code through error handling and testing.

After this lesson, you will be able to identify context states, distinguish `return` from `invalidate`, handle connection errors, avoid using a context after returning it, and build tests that catch closed contexts slipping back into a pool.

## 2. Lifecycle of an LDAP Context in a Pool

A pool manages multiple **physical resources** and hands callers a temporary **handle**. With a proxy-based pool, the handle can usually be closed with "return" semantics without closing the physical socket right away. When a physical context fails, the pool must discard it rather than reuse it.

~~~mermaid
flowchart LR
    NEW["Create physical context"] --> IDLE["Idle in pool"]
    IDLE --> BORROW["Borrowed"]
    BORROW -->|Return valid handle| CHECK["Check per pool policy"]
    CHECK -->|Valid| IDLE
    CHECK -->|Broken or physically closed| DESTROY["Invalidate / destroy"]
    BORROW -->|Broken connection or explicitly discarded| DESTROY
    IDLE -->|Expired / eviction / shutdown| DESTROY
    DESTROY --> CLOSED["Close physical resource"]
~~~

The diagram illustrates a conceptual lifecycle. State names and validation timing depend on the **pool implementation**. Not every pool validates on every borrow/return: mechanisms such as `testOnBorrow`, `testOnReturn`, or *idle validation* must be configured separately if supported by the pool.

### 2.1. Three States Never to Confuse

| State | Physical context | Caller's handle | Correct action |
| --- | --- | --- | --- |
| Borrowed, healthy | Valid connection | Permitted for use | Execute business operation within borrow scope |
| Handle had `close()` called per pool contract | May remain open and healthy in the pool | **No longer usable** | Pool reclaims the resource if valid |
| Physical context had `close()` called or is broken | Unusable or untrustworthy | Cannot continue using | Invalidate/destroy; create a new physical context as needed |

A proxy already returned to the pool **must not be retained for reuse** in a service variable, singleton field, or another thread. The pool may already have issued that physical connection to the next request. This holds true even when the Java object reference for the handle still exists.

### 2.2. "Close" Can Mean Return; "Destroy" Must End Reuse

Suppose a pool returns a wrapped `DirContext`. The caller executes a query and calls `close()`. The pool can intercept this call to mark the handle released and return the healthy physical context to the pool. Only when the pool genuinely discards the context (due to failure, age, or shutdown) does it close the underlying connection.

Conversely, if code directly closes the **physical delegate** and then calls `returnObject(...)` on a custom pool, the pool may hold an inoperable reference. A similar bug occurs when a network socket breaks, StartTLS fails, or the LDAP server closes the session, yet logic still marks the object idle.

Design rule: **the borrower ends handle ownership once; the pool decides whether the physical context is reused or destroyed**.

## 3. Common Mistakes in Spring LDAP Applications

### 3.1. Returning a Closed Physical Context to a Custom Pool

This is **bug-illustrating pseudocode**, not a Spring LDAP API:

~~~text
ctx = pool.borrowPhysicalContext()
try:
    use(ctx)
finally:
    ctx.close()          # Physically closes the JNDI/TCP connection
    pool.return(ctx)     # WRONG: pool may retain a closed context
~~~

If a pool owns physical resources, the **pool/factory** must be responsible for closing them on destroy. Callers must never both close the delegate themselves and push it back into the valid context pool. Beyond the risk of dead connections, the snippet above easily causes double-close operations or state-management bugs.

### 3.2. Retaining a `DirContext` Already Returned to the Pool

This is also pseudocode illustrating incorrect behavior:

~~~text
sharedField = poolingContextSource.getReadOnlyContext()
sharedField.search(...)
sharedField.close()      # Handle is returned to the pool
...
sharedField.search(...)  # WRONG: using the handle after release
~~~

`DirContext` carries connection and bind state, so never store it in a singleton Spring service field to share across requests or threads. Services should hold **`LdapTemplate` or `ContextSource`**, keeping context acquisition and release scoped to each operation.

### 3.3. Failing to Separate Network Errors from Business Errors

Not every LDAP exception proves the physical connection is broken:

- `NameNotFoundException` may simply mean the base DN/entry does not exist.
- `NoSuchAttributeException` may mean the attribute is not stored on the entry.
- An LDAP ACL error or valid filter rejection does not mean the socket is unusable.
- `CommunicationException` or `ServiceUnavailableException` usually signals a connection/network issue and should be evaluated to **evict the context from the pool**.
- Failed TLS handshakes, closed sockets, or unexpected changes to context authentication state are reasons not to treat that context as a healthy session for reuse.

Do not "invalidate everything on any exception," as that increases churn, wastes connections, and masks business errors. Conversely, never blindly `return` a broken connection.

## 4. Writing Applications with `LdapTemplate` to Keep Lifecycles Short

For standard business logic, **prefer `LdapTemplate` or `LdapClient`**. They encapsulate borrowing, using, and releasing the LDAP context. Whether pooling is active depends on the `ContextSource` provided to them.

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class DirectoryLookupService {
    private final LdapTemplate ldapTemplate;

    public DirectoryLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findDisplayNames(String uid) {
        return ldapTemplate.search(
            query().base("ou=people").where("uid").is(uid),
            (AttributesMapper<String>) attributes ->
                (String) attributes.get("displayName").get()
        );
    }
}
~~~

Business code holds only `LdapTemplate` as a dependency, not a shared `DirContext`. `LdapTemplate` acquires the needed context for the operation and cleans up under the `ContextSource` contract. When the connection source is a **pooling context source**, finishing context usage returns the handle to the pool via the wrapper's mechanism.

This does not replace configuring **validation, timeouts, eviction, and broken-context destruction** on the pool. An `LdapTemplate` backed by a pooled source without validation configured can still encounter dead contexts.

### 4.1. If You Must Work Directly with `ContextSource`

A special task might require `DirContext`. In that case, limit borrow scope and always call the close method according to the **contract of the returned context**:

~~~java
import javax.naming.NamingException;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;

import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;

public final class DirectContextLookup {
    private final ContextSource contextSource;

    public DirectContextLookup(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public String readCommonName(String relativeDn) throws NamingException {
        DirContext context = contextSource.getReadOnlyContext();
        try {
            Attributes attributes =
                context.getAttributes(relativeDn, new String[] {"cn"});
            return (String) attributes.get("cn").get();
        } finally {
            // Close the handle. If this is a pool proxy, the pool decides release.
            LdapUtils.closeContext(context);
        }
    }
}
~~~

This is a minimal example for handle usage scope. `LdapUtils.closeContext(...)` helps clean up the context and should not be assumed to automatically guarantee that a **broken physical connection** has been invalidated. If a transport error occurs, rely on the pooling implementation's broken-context detection/destruction mechanism or handle invalidation appropriately for the chosen pool.

One thing to avoid is calling `close()` on a context and then continuing to use that same handle; likewise, never capture the handle inside an asynchronous callback to run after the method returns.

### 4.2. Do Not Treat `DirContext` as Thread-Safe

An LDAP context can hold authentication and communication session state. Never pass a single borrowed `DirContext` to multiple threads concurrently unless official documentation explicitly guarantees such usage. The standard design is for independent requests to borrow independent handles, while `LdapTemplate` is configured with `ContextSource` and manages access per call.

If authenticating a user by binding on a context, do not allow that object to be reused under another identity before the pool resets or properly separates context types. The pool must preserve identity and access boundaries.

## 5. Distinguishing `return`, `invalidate`, and `destroy` in a Pool

These operations must carry consistent meanings:

| Operation | Meaning | When to use |
| --- | --- | --- |
| **Borrow** | Acquire usage rights to a pool-managed context | Starting an LDAP operation |
| **Return/release** | Return a **still-valid** context so it can be issued again | Operation finished and connection remains healthy |
| **Invalidate** | Mark an object as unusable for reuse | Dead connection, socket error, broken TLS session, untrusted state |
| **Destroy** | Pool/factory closes the physical connection and releases resources | After invalidate, eviction, end of lifetime, or shutdown |
| **Validate** | Verify whether an object meets usage requirements | Per policy on borrow, return, or idle check |

A common design mistake is equating physical `close()` with `return`. Conversely, when using a Spring LDAP pooled wrapper, **`close()` on the handle is typically the pool-managed release step**—there is no reason to reach into the delegate to close it and then return it.

### 5.1. Example of Manual Pool Orchestration

If you genuinely must manage Apache Commons Pool yourself instead of using a Spring LDAP wrapper, branch to **return or invalidate exactly once**. The code below illustrates only the borrow/return part; the factory and `GenericObjectPool` configuration are omitted:

~~~java
import javax.naming.CommunicationException;
import javax.naming.ServiceUnavailableException;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import org.apache.commons.pool2.impl.GenericObjectPool;

public final class PhysicalContextBorrower {
    private final GenericObjectPool<DirContext> pool;

    public PhysicalContextBorrower(GenericObjectPool<DirContext> pool) {
        this.pool = pool;
    }

    public String readCn(String dn) throws Exception {
        DirContext context = pool.borrowObject();
        boolean broken = false;
        try {
            Attributes attributes =
                context.getAttributes(dn, new String[] {"cn"});
            return (String) attributes.get("cn").get();
        } catch (CommunicationException | ServiceUnavailableException ex) {
            broken = true;
            throw ex;
        } finally {
            if (broken) {
                pool.invalidateObject(context);
            } else {
                pool.returnObject(context);
            }
        }
    }
}
~~~

In this example, the borrower **does not call `context.close()`** before `pool.returnObject(context)`. The pool's factory must close the physical context during the destroy step, and the validator must detect closed/broken objects. Error classification should be extended for the actual JNDI/LDAP provider and tested with real failures; `CommunicationException` and `ServiceUnavailableException` are only two illustrative cases, not an exhaustive list of every condition requiring invalidation.

The `GenericObjectPool` snippet explains the semantics of a **custom-built** pool, not a recommendation to replace Spring LDAP's `PoolingContextSource`. When using a Spring LDAP wrapper, follow that wrapper's borrow/close API; **never manually call `returnObject(...)` on a handle from a pooling context source**.

### 5.2. Validation Cannot Repair a Closed Context

A validator can verify health with a lightweight LDAP operation (such as checking the root DSE or a permission-appropriate test entry). If it detects that the context is closed or unresponsive, the validator must report **invalid** so the pool destroys it; you cannot "revive" the same physical object by resetting a status flag.

Never assume a context is healthy just because the Java object is still referenced or the socket worked previously. After idle periods, the server may close sessions; firewalls/NATs may expire state tables; certificates or authentication identities may change.

## 6. Spring LDAP Pooling and JNDI Pooling

In the Spring LDAP ecosystem, two different layers of pooling exist:

1. **Native JNDI LDAP connection pooling:** a mechanism inside the JNDI provider, controlled via `LdapContextSource#setPooled(...)`. Enabling it does not provide the full health-checking and observability features of an application-level pool wrapper.
2. **Spring LDAP pooling support:** a pool wrapping a `ContextSource` and issuing borrowed handles, supporting lifecycle/validation configuration depending on version and implementation, such as implementations based on Apache Commons Pool.

With Spring LDAP, use the pooling support class matching your **actual library version** and configure it based on that version's documentation. Do not assume class names, packages, or `PoolingContextSource` properties are identical across every Spring LDAP generation.

### 6.1. Placing Validation at the Right Times

A pooling implementation may support:

| Mechanism | Purpose | Cost/limitation |
| --- | --- | --- |
| Check on borrow (*test on borrow*) | Prevent handing a dead context to a new request | Adds a check or round trip, increasing latency |
| Check on return (*test on return*) | Catch some errors before moving to idle | Adds overhead at operation completion; does not replace explicit invalidation logic |
| Periodic idle check | Evict dead connections caused by network/server timeouts | Requires an evictor/validation scheduler; detection is not instantaneous |
| Idle lifetime limit | Reduce holding connections too long | May increase connection-opening frequency |
| Pool size and borrow wait limits | Avoid resource exhaustion or indefinite hangs | Requires sizing based on load and server connection limits |

A validator should test using an operation that is lightweight enough, has a timeout, and does not mutate data. Avoid health checks relying on DNs/entries that may not exist or require high privileges, as they can falsely evict healthy contexts.

### 6.2. Notes on StartTLS

**StartTLS** initializes over `ldap://`, upgrades to TLS, and only then binds. Reusing a physical connection requires the pool to preserve TLS session validity, authentication state, and proper context closure. Therefore:

- Do not enable **native JNDI pooling** for StartTLS solely to save handshake time without verified compatibility.
- If using a pool wrapper, verify how new contexts are created, along with the TLS strategy, validation, close/release, and destroy behavior.
- When a StartTLS handshake fails, destroy the unprotected connection; **do not place it into the pool to serve subsequent requests**.
- When server/CA certificates or credentials change, manage pool lifecycle so old contexts do not continue using obsolete security state.

With LDAPS, connections can also die due to network issues, server restarts, or TLS policy changes. LDAPS does not eliminate the need for validation; it only changes when the TLS handshake occurs.

### 6.3. Do Not Confuse Closing a Handle with Closing a Socket

Suppose `LdapTemplate` finishes a search and releases the context. If the pool returns that physical context to the idle state, that is **correct**. Only when an underlying error has invalidated the physical connection must the pool destroy it.

For accurate testing, logs and metrics should distinguish **handle release**, **validation failure**, **invalidate**, and **physical close**. Counting every `close()` call as "closed a socket" leads to false conclusions about reuse rates.

## 7. When Must a Context Not Be Returned?

| Observed situation | Assessment | Appropriate action |
| --- | --- | --- |
| Valid search, context remains connected and properly authenticated | Safe to reuse | Release via pool wrapper/return per contract |
| Entry not found, LDAP server returns normal business error | Context may still be healthy | Do not invalidate by default; classify the error |
| Socket closed, connection reset, server terminated session | Physical connection no longer trustworthy | Invalidate/destroy |
| `CommunicationException` or severe network error | Context likely broken | Invalidate or inspect specifically per pool contract |
| TLS handshake/StartTLS failed | Secure channel not established | Close and destroy; do not bind or return |
| Physical context had `close()` called directly | Cannot be reused | Do not return; destroy/discard |
| Pooled proxy handle already released via `close()` | Borrower no longer owns it | Do not use handle again; pool decides physical resource fate |
| Auth failure altered bind state or identity leak suspected | Context state no longer guarantees right permissions | Do not return to shared pool; handle per pool/identity policy |
| Pool shutdown or object evicted | No longer part of active pool | Close physically via factory |

If it is unclear whether an error broke the connection state, prefer **not re-issuing** that context before proper validation. Discarding one connection has a cost, whereas re-issuing an unsafe connection can cause cascading errors or permission mix-ups.

### 7.1. Avoiding Double Close and Double Return

With a pooled wrapper:

~~~text
handle = poolingContextSource.getReadOnlyContext()
try:
    performSearch(handle)
finally:
    handle.close()     # Once, per the pool's release contract
    # Do not additionally call pool.returnObject(handle)
    # Do not call handle.search(...) after close
~~~

The snippet above is **pseudocode**. When using the `LdapTemplate` API, the template itself handles ending the context; do not add an extra `close()` in the service. When using `ContextSource` directly, you can use `LdapUtils.closeContext(...)` as shown in section 4.1.

In a custom-written pool, ensure every borrow leads to **exactly one** of two terminal branches: return or invalidate. Calling both, calling repeatedly, or returning after physical close corrupts pool accounting, exhausts connections, or causes reuse errors.

## 8. Diagnosing and Observing Dead-Context Errors

Common symptoms of closed contexts being returned to the pool:

- The first request after an idle period hits errors like `javax.naming.CommunicationException` or `javax.naming.NamingException` related to a closed connection.
- Errors arrive in bursts after an LDAP server restart, load balancer reset, or firewall timeout.
- The pool reports many idle contexts, yet borrow success is low, triggering repeated retries.
- A borrowed context reports "context is closed" or a socket error despite just having been returned.
- `LdapTemplate` operations time out or concurrent requests queue up because the pool is filled with dead resources.

Do not conclude all such errors are caused by the pool; DNS, TLS, certificates, ACLs, and bind credentials can also fail. Correlate pool lifecycle timestamps (**borrow → validate → operation → return/invalidate → destroy**) with symptoms from the LDAP server and network.

### 8.1. Metrics to Collect

| Metric | Meaning |
| --- | --- |
| Active / borrowed contexts | Number of contexts currently in use |
| Idle contexts | Number of spare contexts available to borrow |
| Borrow wait time | Signal of resource starvation, leaks, or overload |
| Validation failures | Contexts detected invalid on borrow/return/idle |
| Invalidations / destroys | Rate at which resources are discarded |
| Physical connection creations | Cost of establishing new connections |
| LDAP operation latency/errors | Impact on requests and separation of network vs. business errors |

A spike in destroys right after a server restart can be expected. If nearly every request has to recreate connections and many dead contexts are borrowed, inspect idle limits, validation, and error classification.

### 8.2. Handling Server- or Proxy-Initiated Idle Disconnects

LDAP servers often enforce connection limits, inactivity timeouts, or undergo restarts. Network intermediaries can also close idle sessions. The pool does not receive advance notice in every case.

One response is configuring appropriate idle retention times, enabling validation on borrow or idle checks, bounding connection wait times, and applying **controlled** retries. If a request fails due to a dead connection, the broken context must be discarded before obtaining a fresh one. For LDAP write operations, only retry automatically if execution semantics can be determined and **unintended duplicate mutations are avoided**.

## 9. Testing Lifecycle in a Lab Environment

### 9.1. Minimum Scenarios

A lab environment with a test LDAP server, Spring LDAP, and a configured pool should verify:

1. **Normal borrow/return:** repeatedly call `LdapTemplate.search(...)` and verify active contexts return to baseline with no leak growth.
2. **Closing the handle:** after calling `close()` on a pooled proxy, attempting to use the old handle must be disallowed by contract; new requests must receive validly issued contexts.
3. **Physical close:** force-close a delegate context in a test setup and ensure it is **never** re-issued as a healthy context.
4. **Server restart:** restart the LDAP server while the pool holds idle connections; dead contexts must be evicted and new connections re-authenticated.
5. **Idle timeout:** leave connections idle longer than the server/proxy timeout; verify validation and eviction before issuing to requests.
6. **Network failure:** sever the path between client and server; network failures must never leave a broken context marked validly idle.
7. **Concurrent requests:** never share a borrowed context across threads; active counts, wait times, and borrow/return balance after load subsides.
8. **TLS failure:** with LDAPS/StartTLS, invalid certificates or handshake errors must not place a context into a healthy pool; never fall back to cleartext LDAP.

### 9.2. Expected Verification Matrix

| Test | Assertion to verify |
| --- | --- |
| 100 valid searches through the pool | Active contexts do not stay held indefinitely; no "closed" errors |
| Healthy context released via wrapper | Pool can reuse the physical resource after validation |
| Closed physical context sent to custom pool return branch | Validator catches and discards it; test must fail if the dead object is re-borrowed |
| Attempting to use handle after release | Rejected per wrapper contract; no subsequent LDAP query runs on the old handle |
| Socket reset during query | Broken context is invalidated/destroyed, never becomes healthy idle |
| LDAP search returns `NameNotFoundException` | Handled as content error; does not wipe out the entire pool by default |
| StartTLS handshake fails | No simple bind on cleartext connection; no TLS-less session returned |
| Pool shutdown | All idle/active contexts handled per lifecycle; no new allocations |

Never run network fault injection or certificate failure tests against production accounts. If packet capture is needed for verification, use dummy data only in an authorized environment.

### 9.3. A More Valuable Test Than Mocking `returnObject`

Instead of only mocking `pool.returnObject(...)` and asserting it was called, run an integration test against a **test LDAP server** or a fake context tracking `open/closed` state:

- Borrow the first context, close it physically to simulate failure, and execute the invalidate branch.
- Borrow a second context and execute a real `search`.
- Ensure the second context is **distinct** from the destroyed physical context; no query runs through the closed object.
- Check destroy counts and final active/idle counts at the end of the test.

This proves **observable behavior** rather than merely echoing implementation statements.

## 10. Real-World Scenario: Errors After an LDAP Server Restart

**Context:** An internal application uses `LdapTemplate` to look up users and check `memberOf` over LDAPS. To reduce latency, the dev team built a custom `DirContext` pool of max size 20. After every operation, the code calls:

~~~text
finally:
    context.close()
    pool.returnObject(context)
~~~

After the LDAP server restarts overnight, queries the next morning throw numerous `CommunicationException` errors. Operations sees the pool still reporting 15 idle contexts and assumes the server is short on resources.

**Questions:**

1. What is wrong with those two `finally` lines if `context` is a **physical context** managed by a custom pool?
2. If `context` is actually a proxy from a pooling context source, how does the meaning of `context.close()` change?
3. How should the return/invalidate branching be changed after network errors?
4. Which validation and eviction settings help discard contexts closed by the server while idle?
5. How can you prove the fix works through an integration test?

**Solution hints:**

1. `context.close()` closes the physical resource, yet `returnObject(context)` still places the closed object back into the pool; borrowing it again triggers errors. The pool/factory must control physical closing during destroy.
2. With a pooled wrapper, `close()` is typically a **handle release** under the pool contract, not closing the physical socket. Do not additionally call `returnObject(...)` manually on this proxy.
3. Evaluate errors: when there is evidence of broken connection/TLS state, invalidate so the pool destroys it; only return valid contexts. Each borrow ends in a single terminal branch.
4. Configure validation on borrow, while idle, or on return as needed, appropriate idle timeouts, and bounded connect/read timeouts; avoid heavy health checks.
5. Use a lab LDAP server: run searches, create idle contexts, restart the server, verify dead contexts are evicted, and confirm subsequent borrows use only fresh valid connections. Collect active/idle metrics and destroy/validation failure counts.

## 11. Implementation Checklist

- [ ] Clearly identify whether the pool manages **physical contexts** or issues **pooled proxies** where `close()` means release.
- [ ] Ensure services hold only `LdapTemplate`/`ContextSource`, never retaining a borrowed `DirContext` across requests or threads.
- [ ] Every borrow terminates **exactly once** via return or invalidate; never both physical close and return.
- [ ] Contexts with network errors, closed sockets, broken TLS, or untrusted authentication state must be **invalidated/destroyed**.
- [ ] LDAP business errors are classified separately without wiping out healthy contexts en masse.
- [ ] The pool has appropriate validation, timeouts, eviction, max size, and metrics to detect stale connections.
- [ ] StartTLS, LDAPS, failover endpoints, referrals, and bind identity isolation are all tested alongside pooling.
- [ ] Integration tests prove a closed physical context **can never reappear** in a subsequent borrow.

**Remember:** `close()` on a **pooled handle** can be normal release behavior, whereas `close()` on a **physical context** renders it non-reusable. What must be guaranteed in Spring LDAP is **never re-issuing a physical context that is closed, broken, or no longer holds valid authentication/TLS state**, and never reusing a handle already returned to the pool.
