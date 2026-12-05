# Using `DirContextProcessor` to Send and Receive LDAP Controls

## 1. Why Handle LDAP Controls?

In **Spring Data LDAP**, repositories and `LdapTemplate` allow Java applications to search, read, update, and map entries in a directory service. Entries are identified by a **DN** (*Distinguished Name*), conform to `objectClass` and schema definitions, and queries typically specify a **base DN**, **scope**, and **LDAP filter**.

Standard operations such as `ldapTemplate.search("ou=people", "(uid=alice)", mapper)` cover many use cases. However, some requirements demand additional communication with the LDAP server:

- Fetching many entries page by page, using the **Paged Results Control** (RFC 2696).
- Asking the server to **sort results** by an attribute, using the **Server Side Sort Control** (RFC 2891).
- Enforcing an assertion condition before modifying an entry, using the **Assertion Control** (RFC 4528), if supported by client and server.
- Inspecting specialized server feedback accompanying an LDAP operation, beyond just the list of returned entries.

The LDAPv3 protocol allows attaching **controls** to a request, and depending on the control, the server can return **response controls**. In Spring LDAP, `DirContextProcessor` is the extension hook that runs code **before and after a Search operation**, specifically to attach request controls to `LdapContext` and retrieve response controls after the Search completes.

> **Learning goal:** Understand the `preProcess`/`postProcess` lifecycle, distinguish the different kinds of "controls", send and receive controls via `LdapTemplate`, apply a pagination example, read a sort response, and handle LDAP server support safely.

## 2. Distinguishing Three Types of "Controls"

The word *control* appears at different layers and should not be used interchangeably.

| Component | Which layer? | Examples and role |
| --- | --- | --- |
| `javax.naming.directory.SearchControls` | **JNDI API** describing search parameters | Scope `OBJECT`/`ONELEVEL`/`SUBTREE`, returning attributes, time limit, and count limit |
| `javax.naming.ldap.Control` | **LDAPv3 request/response controls** | OID, *criticality* flag, BER-encoded payload; sent alongside LDAP requests |
| `org.springframework.ldap.core.DirContextProcessor` | **Spring LDAP extension hook** | `preProcess(ctx)` to prepare `LdapContext`, `postProcess(ctx)` to read response controls |

For example, `SearchControls.setCountLimit(100)` is a **result count cap for a single Search**, **not** the Simple Paged Results Control, and it does not generate cookies to fetch subsequent pages. Likewise, setting `SearchControls.SUBTREE_SCOPE` does not ask the server to sort results.

An LDAP control has the logical structure:

```text
Control
├── controlType: OID (e.g., 1.2.840.113556.1.4.319)
├── criticality: true / false
└── controlValue: BER-encoded bytes (control-dependent)
```

- **OID** identifies the control type.
- **Criticality** indicates whether processing is mandatory. If the client marks a control *critical* and the server does not recognize or support that control for the operation, the server must reject it with `unavailableCriticalExtension` (`unsupportedCriticalExtension` is wording that sometimes appears in tools/errors, though the standard LDAP result code name is **`unavailableCriticalExtension`**, code 12).
- If **non-critical**, the server may ignore an unsupported control. Therefore, a request completing without error **does not prove** the feature was actually applied.
- **Response controls** carry control-specific feedback, such as a cookie to continue to the next page or a status code from server-side sorting; they must not be confused with `SearchResultEntry` items.

### Useful OIDs

| Control | OID | Purpose |
| --- | --- | --- |
| Simple Paged Results | `1.2.840.113556.1.4.319` | Requests pagination and exchanges cookies |
| Server Side Sort request | `1.2.840.113556.1.4.473` | Requests sorting on the server |
| Server Side Sort response | `1.2.840.113556.1.4.474` | Reports sorting status |
| Assertion Control | `1.3.6.1.1.12` | Enforces an assertion condition on supported operations |

A control is defined for specific types of LDAP operations; not every control works with every CRUD/repository call. `DirContextProcessor` in this lesson is used on **Search** operations via the `LdapTemplate` API.

## 3. Lifecycle of `DirContextProcessor` in `LdapTemplate`

The interface in Spring LDAP:

```java
package org.springframework.ldap.core;

import javax.naming.NamingException;
import javax.naming.directory.DirContext;

public interface DirContextProcessor {
    void preProcess(DirContext ctx) throws NamingException;
    void postProcess(DirContext ctx) throws NamingException;
}
```

A `LdapTemplate` call with all parameters:

```java
List<String> names = ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    searchControls,
    attrs -> (String) attrs.get("cn").get(),
    processor
);
```

Lifecycle during a normal Search:

```mermaid
sequenceDiagram
    participant App as Java Service
    participant Proc as DirContextProcessor
    participant Ldap as LdapTemplate/JNDI
    participant Server as LDAP server
    App->>Ldap: search(base, filter, controls, mapper, processor)
    Ldap->>Proc: preProcess(DirContext)
    Proc->>Ldap: attach request control to LdapContext
    Ldap->>Server: LDAP SearchRequest + request controls
    Server-->>Ldap: SearchResultEntry... + SearchResultDone
    Ldap->>Ldap: iterate results and invoke mapper
    Ldap->>Proc: postProcess(DirContext)
    Proc->>Ldap: read response controls / update state
    Ldap-->>App: Result list + processor state for inspection
```

**Key lifecycle points:**

1. `preProcess` runs **before the Search** on the context that the operation will use.
2. `LdapTemplate` executes the Search, iterates over `NamingEnumeration`, and maps the entries.
3. `postProcess` runs **after results are processed successfully**, to read response controls from the context.
4. The mapper output (`List<Person>`, `List<String>`, etc.) and the processor state (cookie, sort status) are **two separate data channels**.

`postProcess` **is not a finally-hook guaranteed to execute on every error**. If the server throws an exception or the result-processing callback fails, do not assume the processor holds valid response controls. A processor's state should be scoped to **a single execution or a Search sequence with an explicit lifecycle**.

### Why Must `LdapContextSource` Be Used?

`DirContextProcessor` parameters are typed as `DirContext` for general JNDI compatibility. However, handling LDAPv3 controls requires APIs present only on **`javax.naming.ldap.LdapContext`**, specifically:

```java
LdapContext ldapContext = (LdapContext) ctx;

ldapContext.getRequestControls();
ldapContext.setRequestControls(...);
ldapContext.getResponseControls();
```

Therefore, Spring LDAP recommends **`LdapContextSource`** whenever controls are needed. If passed a `DirContext` that is not an `LdapContext`, do not cast blindly. Spring LDAP helpers can actively reject incompatible contexts.

## 4. Connection Configuration and Server Prerequisites

Suppose the server has the tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=alice
│   │   ├── cn: Alice Nguyen
│   │   └── uid: alice
│   └── uid=bob
│       ├── cn: Bob Tran
│       └── uid: bob
└── ou=groups
    └── cn=reviewers
```

A Spring Boot application might use:

```yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
```

With this base configured, a Search base of `"ou=people"` is typically interpreted **relative to** `dc=example,dc=org`. Bind identity permissions and server schema still determine which entries/attributes can be read.

### Checking Whether the Server Supports a Control

LDAP servers typically publish `supportedControl` on the **Root DSE** (empty DN). You can query it using the OpenLDAP client:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "" -s base "(objectClass=*)" supportedControl
```

If the output contains `supportedControl: 1.2.840.113556.1.4.319`, the server advertises the Paged Results Control. If it contains `1.2.840.113556.1.4.473`, the server advertises the server-side sort request control.

Check the **exact endpoint, server version, and bind account** your application uses; some deployments restrict Root DSE attributes or enable features conditionally. Seeing the OID is only an indication of **potential support** and does not replace a real Search test with request and response controls.

## 5. Sending and Receiving Paged Results Control with a Built-in Processor

This is the most important example for seeing bidirectional control handling.

### 5.1. Protocol Idea

With RFC 2696, the first Search carries:

```text
request control:
  OID: 1.2.840.113556.1.4.319
  pageSize: 100
  cookie: empty
```

The LDAP server returns a batch of entries along with a response control:

```text
response control:
  resultSize: estimated total entries (may be 0)
  cookie: server-generated bytes (non-empty if continuation is possible)
```

The client repeats **the same Search** with the new cookie and stops when the response cookie is empty. The cookie is **opaque**, not a page number, offset, or token you can decode and send arbitrarily across connections.

### 5.2. Spring LDAP 4.1 and Later Example

Starting in Spring LDAP 4.1, **`PagedResultsControlExchangeDirContextProcessor`** replaces the older `PagedResultsDirContextProcessor` (which is deprecated in the newer API). This class combines attaching the request control in `preProcess` and reading the response control in `postProcess`.

The example below uses `LdapTemplate` via `LdapOperations`, while maintaining **one connection** across pages:

```java
import java.util.ArrayList;
import java.util.List;

import javax.naming.directory.SearchControls;

import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.support.SingleContextSource;

public class DirectoryPagedReader {

    private final ContextSource contextSource;

    public DirectoryPagedReader(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public List<String> loadAllUserIds() {
        final SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] { "uid" });
        controls.setTimeLimit(5000);

        final var processor =
            new PagedResultsControlExchangeDirContextProcessor(100);

        return SingleContextSource.doWithSingleContext(
            contextSource,
            operations -> {
                List<String> result = new ArrayList<>();
                do {
                    List<String> page = operations.search(
                        "ou=people",
                        "(&(objectClass=inetOrgPerson)(uid=*))",
                        controls,
                        attributes -> {
                            var uid = attributes.get("uid");
                            return uid == null
                                ? null
                                : String.valueOf(uid.get());
                        },
                        processor
                    );

                    // Do not treat a missing response as "no more pages".
                    if (processor.getExchange().getResponse() == null) {
                        throw new IllegalStateException(
                            "Server did not return Paged Results response control"
                        );
                    }

                    for (String uid : page) {
                        if (uid != null) {
                            result.add(uid);
                        }
                    }
                } while (processor.hasMore());

                return result;
            }
        );
    }
}
```

Explanation:

- `SearchControls` sets the **scope** and returning attributes; it does **not** paginate on its own.
- `PagedResultsControlExchangeDirContextProcessor(100)` prepares the first-page request control.
- Inside each `operations.search(...)`, Spring LDAP calls `preProcess`, executes the Search, and calls `postProcess`. The processor receives the **response control** and prepares the cookie for the next request.
- `processor.hasMore()` uses state from the response. When the server fails to return a response control, the snippet **throws an explicit error** rather than treating one page of results as the full dataset.
- `SingleContextSource.doWithSingleContext(...)` keeps the same **LDAP connection** across the entire page sequence. This is a critical requirement noted in Spring LDAP documentation for cookies to remain valid.
- Afterward, the context is managed by the callback lifecycle. Do not retain and share the processor and cookie across multiple HTTP requests or Java threads.

The example gathers data into a `List` for illustration. In large sync/export applications, process **page by page**, cap total entries/duration, control memory, and include reconciliation. Do not rely on paged search results as a consistent directory snapshot when entries may change between requests.

### 5.3. Keeping Query Conditions Identical Across Pages

A paging sequence must keep the same:

- Base DN and scope.
- Safely encoded LDAP filter.
- List of requested attributes and related controls.
- Valid connection/server for the cookie.

RFC 2696 allows adjusting certain fields like page size when continuing, but changing the base/filter arbitrarily breaks the relationship between the cookie and the search sequence. For user-supplied input, build filters using `LdapQueryBuilder`, `EqualsFilter`, or a proper encoder; the hardcoded filter above is for illustration only.

Returned cookies can expire, be canceled, or become unusable if the connection/server changes. On timeout or connection loss, do not convert a cookie into a long-lived "resume token"; restart the sequence and/or use a DN/identifier-based sync strategy.

### 5.4. Why Calling `LdapTemplate.search` Separately in a Loop Can Fail

By default, each `LdapTemplate` call may borrow a context from `ContextSource` and release it after the Search. Therefore:

```java
// Illustrates incorrect connection lifecycle:
// Does not guarantee the same underlying LDAP connection across all calls.
do {
    ldapTemplate.search(
        "ou=people", filter, controls, mapper, processor
    );
} while (processor.hasMore());
```

`SingleContextSource` guarantees that calls inside the callback use the same connection. A transaction-aware setup with `ContextSourceTransactionManager` can also reuse connections if configured properly, though **that does not mean paging automatically creates an atomic data transaction**.

## 6. Writing a Custom `DirContextProcessor`

Processors are not limited to paging. For custom controls, you can extend `AbstractRequestControlDirContextProcessor`, a base class that **preserves existing request controls** and appends the new control to `LdapContext`.

### 6.1. Example: Sending Server Side Sort Control, Reading SortResponseControl

JNDI provides `SortControl` and `SortResponseControl`. The example below requests ascending sorting by `cn` and inspects the response. The server must support RFC 2891, and ACLs/schema must permit sorting on the chosen attribute.

```java
import java.io.IOException;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.ldap.Control;
import javax.naming.ldap.LdapContext;
import javax.naming.ldap.SortControl;
import javax.naming.ldap.SortResponseControl;

import org.springframework.ldap.control.AbstractRequestControlDirContextProcessor;

public final class SortByCnProcessor
        extends AbstractRequestControlDirContextProcessor {

    private final SortControl request;
    private boolean confirmedSorted;

    public SortByCnProcessor() throws IOException {
        // critical=true: do not silently accept unsorted results.
        this.request = new SortControl("cn", true);
    }

    @Override
    public Control createRequestControl() {
        return request;
    }

    @Override
    public void postProcess(DirContext ctx) throws NamingException {
        if (!(ctx instanceof LdapContext ldapCtx)) {
            throw new NamingException("LdapContext is required to read controls");
        }

        Control[] responses = ldapCtx.getResponseControls();
        if (responses == null) {
            throw new NamingException(
                "Did not receive SortResponseControl");
        }

        for (Control control : responses) {
            if (control instanceof SortResponseControl sortResponse) {
                if (!sortResponse.isSorted()) {
                    throw new NamingException(
                        "Server could not sort: LDAP result="
                        + sortResponse.getResultCode());
                }
                confirmedSorted = true;
                return;
            }
        }

        throw new NamingException(
            "Server did not return SortResponseControl");
    }

    public boolean isConfirmedSorted() {
        return confirmedSorted;
    }
}
```

How to invoke it:

```java
import java.io.IOException;
import java.util.List;

import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.LdapTemplate;

public class SortedPeopleService {
    private final LdapTemplate ldapTemplate;

    public SortedPeopleService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> loadSortedNames() throws IOException {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
        controls.setReturningAttributes(new String[] { "cn" });

        SortByCnProcessor processor = new SortByCnProcessor();

        List<String> names = ldapTemplate.search(
            "ou=people",
            "(objectClass=inetOrgPerson)",
            controls,
            attrs -> (String) attrs.get("cn").get(),
            processor
        );

        if (!processor.isConfirmedSorted()) {
            throw new IllegalStateException(
                "Server-side sorting was not confirmed");
        }
        return names;
    }
}
```

**What to read closely in this code:**

- `createRequestControl()` builds the request control. `AbstractRequestControlDirContextProcessor` supplies `preProcess` to append the control to the context without overwriting any existing controls array.
- `postProcess` retrieves **response controls** via `LdapContext.getResponseControls()` **after** the Search, then checks whether the server confirmed sorting.
- `critical=true` requires the feature. If the server lacks support, an error may come directly from the Search instead of reaching the response check branch.
- Response decoding depends on the JNDI LDAP provider. With providers that do not automatically return `SortResponseControl`, a corresponding response control factory/decoder may be required; **never assume every `Control` with a matching OID has already been decoded successfully**.
- Some servers support paging but not sorting. Do not assume every control type is available just because a server speaks LDAPv3.
- This processor holds **state (`confirmedSorted`)**, so instantiate a fresh one per operation. Never share one instance concurrently across threads.

This example clarifies the bidirectional lifecycle; for Spring LDAP **4.1 and later**, consider `SortControlExchange` and `ControlExchangeDirContextProcessor` instead of custom implementations, depending on your project's API version. The older `SortControlDirContextProcessor` is deprecated in the newer API line.

### 6.2. If You Must Implement `DirContextProcessor` Directly

When not extending a Spring LDAP helper, two methods must be handled manually:

```java
@Override
public void preProcess(DirContext ctx) throws NamingException {
    LdapContext ldapCtx = (LdapContext) ctx;

    // Read existing controls, add the new control, without losing
    // controls set by the framework or other libraries.
    Control[] existing = ldapCtx.getRequestControls();
    // ... create new Control[] array, preserve existing, append new control ...
    // ldapCtx.setRequestControls(combined);
}

@Override
public void postProcess(DirContext ctx) throws NamingException {
    LdapContext ldapCtx = (LdapContext) ctx;
    Control[] response = ldapCtx.getResponseControls();
    // ... find matching OID, decode response, check status ...
}
```

This is an **intentional sketch**, not a standalone runnable snippet. When implementing it yourself, add imports, `null` checks, incompatible-context handling, duplicate-OID protection, error handling, and connection state management.

A request can carry **multiple controls**, so calling `setRequestControls(new Control[]{myControl})` without checking existing controls can accidentally wipe out controls set by other components. Whenever applying a new control, consider criticality, ordering, combinability, and API lifecycle.

## 7. Choosing Helpers Across Spring LDAP Generations

Control APIs evolve across versions; always check your project's dependencies:

| Use case | API to consider | Notes |
| --- | --- | --- |
| Custom pre/post-Search logic | `DirContextProcessor` | General interface; callback receives `DirContext` |
| Adding **one** request control yourself | `AbstractRequestControlDirContextProcessor` | Helper preserving existing request controls; subclasses implement `createRequestControl` and `postProcess` |
| Paging on Spring LDAP 4.1+ | `PagedResultsControlExchangeDirContextProcessor` | Current API for cookie + `hasMore()` |
| Paging on older versions | `PagedResultsDirContextProcessor` | Still seen in legacy code; deprecated in newer APIs |
| Generic control send/receive in 4.1+ | `ControlExchange<S,T>` and `ControlExchangeDirContextProcessor` | Abstracts request control, response control, and state |
| Sorting in 4.1+ | `SortControlExchange` with generic processor | Replaces the older `SortControlDirContextProcessor` pattern |
| Combining multiple processors | Aggregate API of your version or a custom processor | Avoid duplicate controls, ordering dependencies, and test against the server |

Not every control requires writing a custom processor; **prefer built-in helpers** for common needs when supported by your library version. Never copy Spring LDAP 3.x examples verbatim into a 4.x project without checking class names, imports, and deprecated APIs.

### Does `LdapRepository` Automatically Send Controls?

Spring Data LDAP repositories are useful for CRUD and query methods, but **do not assume** every repository query can accept a caller-supplied `DirContextProcessor`. When you need specific LDAP Search-level controls (paging, sorting, or vendor controls), place that logic in a service using `LdapTemplate` or the appropriate Spring LDAP API; repositories can continue serving simple queries.

If both repositories and `LdapTemplate` access the directory, align their `ContextSource`, base DN, TLS, credentials, and transaction/connection policies.

## 8. Handling When the Server Ignores or Rejects a Control

### 8.1. Criticality and Response Controls

| Situation | Likely behavior | How the application handles it |
| --- | --- | --- |
| Server supports control | Operation succeeds, returns response control if required by spec | Decode response and verify specific outcome |
| Server lacks support, control is **critical** | Search is rejected (`unavailableCriticalExtension`, code 12) | Report an explicit error; do not treat as success |
| Server lacks support, control is **non-critical** | Server may ignore control and still return SearchResultEntry items | Do not conclude paging/sorting occurred merely because Search succeeded |
| Server supports it but rejects due to limits | Time, resources, ACLs, or policies disallow it | Distinguish errors from "zero results"; apply appropriate limits/retries |
| Expected response control missing | Uncertain whether control was processed; provider might not decode it | Verify OID, version, connection, server, and response pipeline |

Confirming that "the control was applied" must rest on **behavior and response controls** matching the specification. For instance, seeing entries appear in `cn` order during one test run does not prove the server processed the Sort Control: that order could be coincidental or due to pre-sorted data import.

### 8.2. Relationship with LDAP Permissions and Search Filters

Controls **do not bypass ACLs**. Paged Results still returns only entries the bind identity is permitted to find; Sort Control does not grant permission to read the attribute used for sorting. If filters are built from input, escape them per **LDAP filter syntax**; never use string concatenation.

LDAP controls and user data attributes live at two different layers. When logging failures, usually only record the **OID**, operation name, result code, page size, and entry count; never log raw encoded controls, cookies, bind passwords, or sensitive payload data.

## 9. Testing Against a Real LDAP Server

Integration tests require a directory that supports the control under test. Embedded LDAP or containers can be convenient, but **do not assume** an embedded directory's control behavior matches your production server. Some controls are optional or carry vendor-specific semantics.

### 9.1. Quick Verification with `ldapsearch`

The OpenLDAP client can send the paging request control using `-E`:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  -E pr=100/noprompt \
  "(objectClass=inetOrgPerson)" dn uid cn
```

Depending on tool version, you can also request server-side sorting with the corresponding extension, for example:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  -E sss=cn \
  "(objectClass=inetOrgPerson)" dn cn
```

`-E` syntax may vary across OpenLDAP versions; check `ldapsearch -E help` for your installed tool. To verify sorting genuinely works, create **out-of-order** test data and inspect the response control as well, not just a few output lines.

### 9.2. Minimum Test Matrix

| Scenario | Test | What to verify |
| --- | --- | --- |
| Server supports paging | Branch has more entries than page size | Multiple requests and cookies; stops cleanly on empty cookie |
| Server lacks paging support | Send critical control | Explicit error received; first page not treated as everything |
| Sort supported | Send Sort Control and read SortResponseControl | Sort status succeeds; ordering matches request |
| Sort unsupported | Send critical Sort Control | Does not silently return an unsorted list as sorted |
| ACL error | Bind with an account lacking permissions | Distinguish permission errors from missing data |
| Expired cookie | Pause/interrupt between pages | Application does not blindly reuse stale tokens |
| Connection changes mid-way | Intentionally open a different connection | Detect server rejection/inability to continue; do not promise portable cookies |
| Two concurrent threads | Each thread gets its own processor | Cookies/state never leak across threads |
| Directory mutates during paging | Add/delete entries between pages | Do not assume consistent snapshot; rely on reconciliation |
| Filter changes mid-sequence | Reuse old cookie with a different filter | Do not treat result as valid continuation; restart sequence |

When testing multiple controls simultaneously (such as paging + server-side sort), verify that **the server supports that combination**. Many directories impose specific restrictions on combining sort, paging, and virtual list view.

### 9.3. Limits and Resource Protection

- Set an appropriate scope (`OBJECT`, `ONELEVEL`, `SUBTREE`); avoid scanning the entire directory when only one OU is needed.
- Request only required attributes; for large datasets, use a mapper and process page by page.
- Enforce timeouts, total page/entry caps, and concurrent export thread limits.
- Monitor latency, result counts, Search errors, open paging sessions, and alert when the server rejects controls.
- For paging, never store a `processor` as a singleton Spring bean or cache cookies for reuse after a connection closes.
- If consistency verification is required, design a dedicated sync/versioning mechanism. LDAP Paged Results does not guarantee a fixed point-in-time snapshot of data.

## 10. Exercises and Self-Check Questions

1. Why is `SearchControls.setCountLimit(100)` not equivalent to a Paged Results Control with page size `100`?
2. When do `preProcess` and `postProcess` run? Is `postProcess` guaranteed to run if the Search fails mid-way?
3. Why is `LdapContext` needed instead of a plain `DirContext` to call `getRequestControls()` and `getResponseControls()`?
4. Why shouldn't you arbitrarily call `setRequestControls(new Control[]{...})` when other controls may already be present?
5. With Paged Results, if you receive a page of 70 entries when page size is 100, can you conclude there are no more results? What is the proper termination signal?
6. Why shouldn't a paging cookie be stored directly on an HTTP client for later reuse after switching to a different LDAP connection?
7. When a server does not support a control marked critical, what standard LDAP result code is expected?
8. If the server returns `SearchResultEntry` items without a `SortResponseControl`, can you assume the results are sorted?
9. State the advantage of `AbstractRequestControlDirContextProcessor` compared to implementing `preProcess` manually and overwriting all controls.
10. Why isn't `LdapRepository` necessarily the best API when you need control over LDAP request/response controls?
11. When is `SingleContextSource` needed? Does it mean you are executing an atomic multi-entry LDAP transaction?
12. Design an integration test that distinguishes "server ignores control", "server rejects control", and "server processes control successfully".

## 11. Summary

**`DirContextProcessor` bridges Spring LDAP's Search API with the LDAP request/response control lifecycle.** `preProcess` prepares the context before invoking Search; `postProcess` reads control status after Search and result mapping complete. For common controls, prefer built-in classes like `PagedResultsControlExchangeDirContextProcessor`, while respecting constraints around **versions, server support, response controls, cookies, and connections**.

In Spring Data LDAP, repositories handle DN-based mapping and CRUD cleanly, whereas fine-grained Search control management belongs in `LdapTemplate` and `DirContextProcessor`. Choosing the right OID/criticality, verifying server control enforcement, and testing against a production-equivalent directory prevent silent truncation or false sorting bugs.

### References

- [Spring LDAP 4.2 — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html).
- [Spring LDAP API — DirContextProcessor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/DirContextProcessor.html).
- [Spring LDAP API — AbstractRequestControlDirContextProcessor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/AbstractRequestControlDirContextProcessor.html).
- [Spring LDAP API — PagedResultsControlExchangeDirContextProcessor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html).
- [Spring LDAP API — ControlExchangeDirContextProcessor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/ControlExchangeDirContextProcessor.html).
- [RFC 4511 — LDAPv3 Protocol: Controls](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 2696 — Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696).
- [RFC 2891 — Server Side Sorting of Search Results](https://www.rfc-editor.org/rfc/rfc2891).
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528).
