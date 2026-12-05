# Search Result Iteration and Callback Handlers in Spring LDAP

## 1. The Problem: Processing Each Result Without Holding an Entire List

A directory management service needs to traverse all accounts under `ou=people` to count records, compute statistics, or forward each profile to another processing component. If you use:

~~~java
List<String> names = ldapTemplate.search(
        "ou=people",
        "(objectClass=inetOrgPerson)",
        (AttributesMapper<String>) attributes ->
                String.valueOf(attributes.get("cn").get())
);
~~~

`LdapTemplate` collects the values returned by the mapper into a `List`. This approach is very convenient when you need a small list to return to a controller. However, if the query matches tens of thousands of entries, keeping the entire list in memory may be unnecessary.

In **Spring LDAP**, the `NameClassPairCallbackHandler` interface provides a way to **process each result one by one** while `LdapTemplate.search(...)` iterates over results returned by the LDAP provider. With callback overloads, the `search` method returns `void` instead of collecting all mapped objects into a `List`.

Important point: **a callback does not mean an asynchronous query, a reactive stream, or server-side pagination**. It only describes how the program receives and processes each item from a single search execution.

This lesson belongs to the **Advanced Search** chapter of the **Spring LDAP** module, connecting DN, schema, LDAP filters, scope, `ContextSource`, and `LdapTemplate` to safe data handling, authentication/TLS, query limits, paging, and testing.

**Learning goals:** you will distinguish the three mapping/iteration APIs; use `NameClassPairCallbackHandler` with the proper signature; receive `SearchResult` and read `Attributes`; control memory load, callback errors, and side effects; avoid confusing iteration with paging; and test against an LDAP server with appropriate ACLs/TLS.

## 2. Search Flow in Spring LDAP

~~~text
Application calls ldapTemplate.search(...)
             |
             v
ContextSource provides read-only DirContext
             |
             v
LDAP Search(base, scope, filter, attributes, limits)
             |
             v
JNDI NamingEnumeration<SearchResult>
             |
     +-------+--------+
     |                |
  List mapper     Callback handler
     |                |
  map entry         process entry
  and collect List  during iteration
     |                |
     +-------+--------+
             |
             v
LdapTemplate closes enumeration/context,
translates JNDI exceptions per framework contract
~~~

Along this path there are three layers of responsibility:

| Component | Responsibility |
| --- | --- |
| **LDAP server** | Determines entries matching base/scope/filter/schema/ACLs and enforces server limits |
| **JNDI provider and LdapTemplate** | Sends the Search, iterates elements, and manages connection/enumeration resources |
| **Application mapper or callback** | Converts `SearchResult` into a DTO, counts, aggregates, or passes each entry to a consumer |

Every strategy depends on the data the server actually returns. If ACLs hide certain entries or attributes, the callback cannot retrieve that data on its own.

### 2.1. Three Concepts to Distinguish

**Iteration:** traversing each result of an LDAP Search, optionally invoking a callback for each result.

**Materialization:** collecting all mapped results into a `List<T>` on the client.

**Paging:** requesting the server to return one **page** of a result set at a time via an LDAP control, managing a cookie and multiple Search requests.

A callback can avoid building a large `List` yourself, yet if a Search is overly broad, the server, provider, and network still bear the load. Paging governs how **data is received from the server**; a callback defines **how each entry in the received data is processed**.

## 3. Key Data Types and Callbacks

In JNDI, the relevant types are:

| Type | Role |
| --- | --- |
| `javax.naming.NameClassPair` | Name and class of an enumerated element; common supertype |
| `javax.naming.directory.SearchResult` | Search result; extends `NameClassPair` and provides `getAttributes()` |
| `javax.naming.directory.Attributes` | Set of attributes returned for an entry |
| `javax.naming.directory.Attribute` | A single attribute type, potentially holding multiple values |
| `javax.naming.NamingEnumeration` | JNDI result iteration mechanism |
| `org.springframework.ldap.core.NameClassPairCallbackHandler` | Callback processing each `NameClassPair` |
| `org.springframework.ldap.core.AttributesMapper<T>` | Maps an entry's `Attributes` into a Java object |
| `org.springframework.ldap.core.ContextMapper<T>` | Maps an entry's context object, optionally with its DN |
| `org.springframework.ldap.core.LdapTemplate` | Executes the Search, invokes mappers/callbacks, and manages resources |

Essential handler signature:

~~~java
import javax.naming.NameClassPair;
import javax.naming.NamingException;

import org.springframework.ldap.core.NameClassPairCallbackHandler;

public class MyHandler implements NameClassPairCallbackHandler {

    @Override
    public void handleNameClassPair(NameClassPair pair)
            throws NamingException {
        // Invoked for each result element.
    }
}
~~~

With `LdapTemplate.search(...)`, the passed element is usually a `SearchResult`. With `list(...)` or `listBindings(...)`, it can be a `NameClassPair` or `Binding` respectively. **Never cast every `NameClassPair` to `SearchResult` in a handler shared across different listing operations.**

### 3.1. How SearchResult Differs From AttributesMapper

`AttributesMapper` receives only `Attributes`; it is convenient when you need `uid`, `cn`, and `mail` without needing the entry's DN.

`NameClassPairCallbackHandler` receives a `NameClassPair`; in a Search, you can check and cast it to `SearchResult` and then read `getAttributes()` along with the result's name. For DNs, `getName()` and `getNameInNamespace()` have semantics dependent on the provider and search environment; **do not assemble a DN manually from unverified strings**.

If business logic needs a canonical DN for modifying an entry later, use an appropriate API such as `ContextMapper`/`DirContextOperations` and verify relative vs. full DNs against `ContextSource.base`.

## 4. Configuring ContextSource and SearchControls

This example uses Spring Java Config, a **test** LDAP directory, base DN `dc=example,dc=org`, and an LDAPS connection.

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(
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
~~~

~~~yaml
# application.yml — illustrative, contains no real passwords
app:
  ldap:
    url: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

`app.ldap.*` are configuration properties **defined by this example**. Projects using Spring Boot auto-configuration may opt for the `spring.ldap.*` group instead of declaring beans manually, depending on dependencies and versions. Avoid creating duplicate infrastructure beans whose usage is unclear.

Read using a least-privilege LDAP account and verify TLS certificates and hostnames. `ldap://` does not automatically enable StartTLS; upgrade the connection properly **before a simple bind** if StartTLS is used.

### 4.1. Setting Scope and Returning Attributes

~~~java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {
        "uid", "cn", "mail"
});
controls.setCountLimit(200L);
controls.setTimeLimit(5000);
controls.setReturningObjFlag(false);
~~~

Parameters:

- `SUBTREE_SCOPE`: searches at the base and all child entries beneath it.
- `setReturningAttributes(...)`: requests only the attributes the callback needs; does not alter the filter.
- `setCountLimit(200L)`: caps the maximum results requested on the client; does not automatically create a next page.
- `setTimeLimit(5000)`: sets the Search time limit at the JNDI API layer in milliseconds; distinct from socket connect/read timeouts.
- `setReturningObjFlag(false)`: sufficient for callbacks that only read `SearchResult.getAttributes()`; no need to return bound JNDI objects.

**Count limits or time limits can result in incomplete results or limit exceptions.** Never treat the number of entries processed by a callback as the complete count in the directory when limits apply or paging is unfinished.

If `ContextSource.base = dc=example,dc=org`, passing `"ou=people"` to search targets the full branch `ou=people,dc=example,dc=org`. This relative DN does not automatically search into `ou=groups`.

## 5. Primary Example: Invoking a Callback per SearchResult

Suppose the LDAP tree contains:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=alice
│   ├── uid=bob
│   └── ou=engineering
│       └── uid=carol
└── ou=groups
    └── cn=developers
~~~

User entries have object class `inetOrgPerson`; UIDs and names are stored under `uid` and `cn`. Goal: **count all entries with a readable UID**, without storing the entire result set in a List.

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import javax.naming.NameClassPair;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.NameClassPairCallbackHandler;

public class DirectoryCounter {
    private final LdapTemplate ldapTemplate;

    public DirectoryCounter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public int countVisiblePeople() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"uid"});
        controls.setReturningObjFlag(false);

        AtomicInteger count = new AtomicInteger();

        NameClassPairCallbackHandler handler = pair -> {
            if (!(pair instanceof SearchResult)) {
                throw new NamingException(
                        "Expected SearchResult from LDAP search");
            }

            SearchResult result = (SearchResult) pair;
            Attributes attributes = result.getAttributes();
            Attribute uid = attributes.get("uid");

            if (uid != null && uid.size() > 0) {
                count.incrementAndGet();
            }
        };

        ldapTemplate.search(
                "ou=people",
                "(objectClass=inetOrgPerson)",
                controls,
                handler
        );

        return count.get();
    }
}
~~~

**Reading the code:** `ldapTemplate.search(...)` invokes the handler for each Search element. The handler does not return a DTO for the template to collect into a List; it performs its work directly on a counter created **per invocation**.

`AtomicInteger` is used here mainly so the variable can be referenced and mutated inside a lambda; the example **does not claim callbacks are invoked concurrently**. Another accumulator object could be used if needed. Never share a singleton counter across concurrent requests when independent counts are required.

**Definition of the number:** this method counts **entries with `objectClass=inetOrgPerson` that have at least one `uid` returned to the bind identity**. It is not the total number of accounts across all of LDAP, does not count entries outside `ou=people`, does not count entries hidden by ACLs, and does not verify uniqueness across the subtree.

### 5.1. Callbacks Work With SearchResult, Not a String

Do not write a callback as if `handleNameClassPair`'s parameter were a username:

~~~java
// Wrong in both type and semantics:
// handler.handleNameClassPair("alice");
~~~

The handler receives a `NameClassPair` (Search usually passes a `SearchResult`). You must extract `Attributes` and then read values:

~~~java
SearchResult result = (SearchResult) pair;
Attributes attrs = result.getAttributes();

Attribute cn = attrs.get("cn");
String displayName = cn == null || cn.size() == 0
        ? null
        : String.valueOf(cn.get());
~~~

For multi-valued attributes, `Attribute.get()` retrieves only one value, not the full set. You can read all values with `Attribute.getAll()` if required by business logic; see section 8.

### 5.2. Skipping an Entry Inside the Callback

A handler can use `return;` to skip processing the current entry:

~~~java
NameClassPairCallbackHandler handler = pair -> {
    SearchResult result = (SearchResult) pair;
    Attribute mail = result.getAttributes().get("mail");

    if (mail == null || mail.size() == 0) {
        return; // Skip this entry; the Search continues.
    }

    // Process mail for entries where the attribute was returned.
};
~~~

**A `return` inside the lambda does not tell the LDAP server to stop sending results**; it only exits the callback for the current entry. The `handleNameClassPair` method returns `void`; there is no standard boolean flag to "stop after N entries."

To limit the number of Search results, use filters, base/scope, `SearchControls`, or server-side paging/controls rather than hoping an early return in the callback aborts the server.

## 6. Comparing Callbacks With List-Returning Mappers

Three common APIs:

### 6.1. AttributesMapper: Convert Each Entry to a DTO

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;

List<String> uids = ldapTemplate.search(
        "ou=people",
        "(objectClass=inetOrgPerson)",
        (AttributesMapper<String>) attrs -> {
            Attribute uid = attrs.get("uid");
            return uid == null ? null : String.valueOf(uid.get());
        }
);
~~~

`AttributesMapper` maps `Attributes` to a `String`. `LdapTemplate` collects the returned values into `List<String>`. Suitable when the application **actually needs to retain the list of results**.

### 6.2. ContextMapper: Use Context and DN

~~~java
import java.util.List;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

List<String> dns = ldapTemplate.search(
        "ou=people",
        "(objectClass=inetOrgPerson)",
        (ContextMapper<String>) context -> {
            DirContextOperations entry = (DirContextOperations) context;
            return entry.getDn().toString();
        }
);
~~~

`ContextMapper` is appropriate when you want to map **both the DN and entry/context information** rather than attributes alone. Distinguish the relative DN from `entry.getDn()` from the full DN including `ContextSource.base`. In some raw Search/JNDI overloads, returning objects must be enabled; framework mapper overloads are designed to prepare the appropriate context.

### 6.3. NameClassPairCallbackHandler: Act on Each Entry

~~~java
NameClassPairCallbackHandler handler = pair -> {
    SearchResult result = (SearchResult) pair;
    // Process entry and return void.
};

ldapTemplate.search(
        "ou=people",
        "(objectClass=inetOrgPerson)",
        controls,
        handler
);
~~~

| Criterion | `AttributesMapper<T>` | `ContextMapper<T>` | `NameClassPairCallbackHandler` |
| --- | --- | --- | --- |
| Input | `Attributes` | Entry context | `NameClassPair`, usually `SearchResult` for Search |
| Callback return value | `T` | `T` | `void` |
| Typical `search` return value | `List<T>` | `List<T>` | `void` |
| Reading DN | Not directly via `Attributes` alone | Convenient via `DirContextOperations` | Possible via `SearchResult` info, must verify semantics |
| Aggregation/counting | Possible, but usually builds a List | Possible, but usually builds a List | Well-suited for an accumulator |
| Built-in paging? | No | No | No |
| Runs async automatically? | No | No | No |

**None of these options bypass ACLs or server-side limits.** The main difference lies in how the application **consumes the returned results**.

## 7. Counting With a Built-In Callback

Spring LDAP provides `CountNameClassPairCallbackHandler` to count the elements received by the handler, avoiding a custom counter when all you need is to count discovered entries.

~~~java
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.support.CountNameClassPairCallbackHandler;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"uid"});

CountNameClassPairCallbackHandler counter =
        new CountNameClassPairCallbackHandler();

ldapTemplate.search(
        "ou=people",
        "(objectClass=inetOrgPerson)",
        controls,
        counter
);

int returnedCount = counter.getNoOfRows();
~~~

**The variable name `returnedCount` is intentional:** this is the number of items **processed by the handler**, not an LDAP count command guaranteeing the server tallied every entry. If the Search hit a limit, did not finish all pages, or missed entries due to ACLs, this number cannot be used as the "total number of users in the organization."

When you need conditional counts, write a custom handler or use a selective server-side filter instead of fetching every entry and filtering in Java.

## 8. Handling Missing and Multi-Valued Attributes in a Callback

Not every LDAP entry attribute is single-valued or guaranteed to be returned. `mail` may be optional, `telephoneNumber` may be multi-valued, and ACLs or returning attributes may hide values.

### 8.1. Distinguishing a Missing Attribute From a Missing Entry

~~~java
Attribute mail = result.getAttributes().get("mail");

if (mail == null) {
    // Not returned in the result; insufficient to conclude the server does not store it.
}
~~~

A missing attribute may mean the entry has no value, the query did not request that field, ACLs blocked reading it, or the attribute is operational. By contrast, **no Search results** means the handler was never invoked for any entry.

### 8.2. Reading All Values of a Multi-Valued Attribute

~~~java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

public static List<String> readTextValues(
        Attributes attrs, String attributeId) throws NamingException {

    Attribute attribute = attrs.get(attributeId);
    if (attribute == null || attribute.size() == 0) {
        return List.of();
    }

    List<String> values = new ArrayList<>();
    NamingEnumeration<?> items = attribute.getAll();

    try {
        while (items.hasMore()) {
            Object value = items.next();
            if (!(value instanceof String)) {
                throw new NamingException(
                        "Unexpected non-text attribute: " + attributeId);
            }
            values.add((String) value);
        }
    } finally {
        items.close();
    }

    return List.copyOf(values);
}
~~~

`Attribute.getAll()` returns a `NamingEnumeration` that has `close()`. When you open this enumeration yourself inside a callback, close it in `finally`. For the outer Search results, `LdapTemplate` is responsible for iterating and closing the JNDI `NamingEnumeration`; never store or reuse it after the search method finishes.

**Multi-valued attribute values normally have no guaranteed business ordering.** For `telephoneNumber`, never assume the first element is the "primary number." If business logic requires priority, model an explicit field or policy.

### 8.3. Do Not Retain JNDI Objects Beyond the Callback

A handler must not store references to `SearchResult`, `Attributes`, or managed contexts for arbitrary processing on another thread after the Search closes its resources. **Convert the required data into an immutable DTO** inside the callback and hand off that DTO through a well-defined mechanism.

Similarly, binary attributes can be `byte[]`; do not call `toString()` to convert arbitrary types to text. Check the schema/provider and bound data size before copying, storing, or transmitting.


## 9. Callbacks With Side Effects: Why Mid-Iteration Failures Are Dangerous

A callback may be used to write results to another data store, update business counters, export reports, or send messages. These are **side effects** that are not managed by LDAP Search as a transaction.

Suppose:

~~~text
Search returns: Alice, Bob, Carol, David
                   |
                   v
callback(Alice) -> writes to CSV successfully
callback(Bob)   -> writes to CSV successfully
callback(Carol) -> CSV write fails
callback(David) -> never called

Outcome: CSV already contains partial data.
~~~

LDAP Search does not guarantee automatic rollback of side effects performed before a callback error. Likewise, a callback does not participate in a distributed transaction spanning the LDAP server and an external database.

**Design principle:** callbacks should perform small, fast, easily verifiable work; if external systems must be updated, design explicit **idempotency, checkpoints, and partial/failed states**.

### 9.1. Do Not Catch Every Exception and Blindly Continue

Example to avoid:

~~~java
NameClassPairCallbackHandler handler = pair -> {
    try {
        externalSystem.save(pair);
    } catch (Exception ex) {
        // Swallowing all errors: results may be incomplete yet report "success".
    }
};
~~~

This allows `ldapTemplate.search(...)` to finish normally even though some results **were never processed**. If an entry fails, define a clear policy: fail the whole job, record to a dead-letter/error list, retry per entry, or allow partial results. Every policy requires controlled logging/auditing and explicit reporting of incomplete status.

### 9.2. Example Handler Passing a DTO to a Consumer

~~~java
import java.util.Objects;
import java.util.function.Consumer;
import javax.naming.NameClassPair;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchResult;

import org.springframework.ldap.core.NameClassPairCallbackHandler;

record PersonRow(String uid, String displayName) {}

public final class PersonRowHandler
        implements NameClassPairCallbackHandler {

    private final Consumer<PersonRow> consumer;
    private int processed;

    public PersonRowHandler(Consumer<PersonRow> consumer) {
        this.consumer = Objects.requireNonNull(consumer);
    }

    @Override
    public void handleNameClassPair(NameClassPair pair)
            throws NamingException {

        if (!(pair instanceof SearchResult)) {
            throw new NamingException("Expected SearchResult");
        }

        Attributes attrs = ((SearchResult) pair).getAttributes();

        String uid = requiredOne(attrs, "uid");
        String cn = requiredOne(attrs, "cn");

        PersonRow row = new PersonRow(uid, cn);
        consumer.accept(row);
        processed++;
    }

    public int getProcessed() {
        return processed;
    }

    private static String requiredOne(
            Attributes attrs, String name) throws NamingException {

        Attribute attr = attrs.get(name);
        if (attr == null || attr.size() != 1) {
            throw new NamingException(
                    "Expected exactly one readable value: " + name);
        }
        Object value = attr.get();
        if (!(value instanceof String)) {
            throw new NamingException(
                    "Expected text value: " + name);
        }
        return (String) value;
    }
}
~~~

Usage:

~~~java
PersonRowHandler handler = new PersonRowHandler(row -> {
    // Example: forward DTO to a job-managed writer/buffer.
    // Do not use SearchResult or Attributes outside the callback.
    System.out.println(row.uid());
});

ldapTemplate.search(
        "ou=people",
        "(objectClass=inetOrgPerson)",
        controls,
        handler
);

int completedRows = handler.getProcessed();
~~~

**Note:** `System.out.println` is a simple demo; in production, avoid printing UIDs or personal data unnecessarily. When a Consumer sends data over a network or queue, plan a retry policy and handle possible duplicates. If `consumer.accept(row)` throws an error, `processed` is not incremented for that row, yet the consumer may have **performed a partial side effect** before throwing—so the counter is not absolute proof of transactional success.

Because the handler holds `processed` state, **create a new instance for each Search job**, never a singleton bean with a shared counter across concurrent requests.

### 9.3. Callbacks Are Not a Background Processing Mechanism

`LdapTemplate.search(...)` runs the search and calls the handler on the calling thread under standard synchronous API semantics. It does not spawn background jobs or turn data into a reactive `Flux`. Never push raw `SearchResult` instances to a thread pool without synchronization and lifecycle controls.

If your application uses a queue or executor, map to DTOs early, bound the queue to prevent unbounded memory growth, and define clear completion/processed signals. Callbacks do not provide reactive backpressure across the LDAP provider and server.

## 10. Exception Handling and Resource Lifecycle

An advantage of `LdapTemplate` is handling the "plumbing" of an LDAP Search: acquiring a context, iterating `NamingEnumeration`, invoking the callback, and closing resources. Many `NamingException` instances are translated into appropriate Spring exceptions.

### 10.1. Callbacks May Throw NamingException

The interface permits:

~~~java
@Override
public void handleNameClassPair(NameClassPair pair)
        throws NamingException {
    // May throw NamingException if data is invalid.
}
~~~

If the callback detects an entry missing an attribute that **business logic requires**, it can signal an error instead of fabricating data. However, throwing an exception generally **aborts result processing**, and side effects already performed by earlier callback invocations **are not rolled back**.

Errors from consumers or SQL can also cause runtime exceptions that fail the search. Never convert all read/write failures into an empty result list, as doing so confuses "failed mid-way" with "LDAP has no entries."

### 10.2. Do Not Close the Context Managed by the Template

When calling standard `LdapTemplate.search(...)` overloads, the template owns the Search context and enumeration lifecycle. A handler must **not** close the framework-supplied `DirContext`, nor retain references to provider objects for use after the callback returns.

If using JNDI `DirContext.search(...)` directly:

~~~java
// Lifecycle outline when using raw JNDI:
NamingEnumeration<SearchResult> results =
        directoryContext.search(baseDn, filter, controls);

try {
    while (results.hasMore()) {
        SearchResult result = results.next();
        // Process each entry.
    }
} finally {
    results.close();
}
~~~

This snippet assumes `directoryContext` was created and is owned by the calling code; it must also be closed per contract after use. That is part of the boilerplate `LdapTemplate` eliminates.

### 10.3. A Search Error Is Not Necessarily a Callback Bug

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Handler is never invoked | No matching entries, unsuitable scope/base/filter/ACLs | Verify the query and underlying data |
| Handler runs several times then fails | Mapper/consumer error, network issue, server limit | Separate partial processing from failure |
| Missing `mail` | Entry lacks it, not requested, or hidden by ACL | Check returning attributes and visibility |
| `sizeLimitExceeded`, LDAP **4** | Server/client hit result count limit | Narrow the query or implement paging |
| `timeLimitExceeded`, LDAP **3** | Exceeded search time limit | Optimize base/filter/indexes and time limit |
| `noSuchObject`, LDAP **32** | Base does not exist or is invisible | Check DN/base; some APIs treat name-not-found as empty |
| LDAP **50** | Insufficient search/read privileges | Review ACLs; do not escalate privileges arbitrarily |
| LDAP **87** | Malformed filter syntax | Use a filter builder and proper escaping |
| Bind/TLS/connection error | Credentials, truststore, network | Handle as a connectivity failure, not an empty list |

**Do not assume fewer callback invocations than expected indicates a framework bug.** The server may return fewer entries due to filters, ACLs, quotas, or current data. Conversely, if an error occurs after partial results, treat **the whole job as incomplete** unless business logic explicitly defines and records partial outcomes.

## 11. Safe Filters When Values Come From Users

LDAP filters have their own syntax. Never concatenate raw input into a filter string:

~~~java
String unsafeFilter = "(uid=" + userProvidedUid + ")";
~~~

If `userProvidedUid` is `*`, the expression becomes `(uid=*)`—a **presence filter** that can match every entry with a UID instead of searching for a literal asterisk.

With callback overloads that take a filter string, you can use Spring LDAP's `EqualsFilter` or `AndFilter`:

~~~java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

AndFilter safeFilter = new AndFilter();
safeFilter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
safeFilter.and(new EqualsFilter("uid", userProvidedUid));

ldapTemplate.search(
        "ou=people",
        safeFilter.encode(),
        controls,
        handler
);
~~~

`EqualsFilter` encodes **LDAP filter values**; `LdapNameBuilder` is a separate tool for building **DNs/RDNs**. Never use filter escaping to build a DN or vice versa.

Even with encoded values, the application must still validate UIDs, restrict attribute names and base DNs, enforce length/rate limits, authorize callers, and avoid overly broad filters.

### 11.1. Base and Scope Determine Which Entries Are Traversed

Suppose `uid=carol` resides under `ou=engineering,ou=people`:

- `SearchControls.OBJECT_SCOPE` inspects only the base entry.
- `ONELEVEL_SCOPE` inspects only immediate children of the base.
- `SUBTREE_SCOPE` includes the base and all descendants, so it reaches Carol in the nested OU.

Even a valid filter `(uid=carol)` will not find Carol if the scope does not cover that entry. Do not try to compensate for scope by broadening the filter.

### 11.2. Optimize the Query Before Optimizing the Callback

A callback can reduce client-side memory retention, yet a subtree Search with `(objectClass=*)` on a very broad root still causes heavy load. Prioritize a narrow base, selective filters, required attributes only, proper server indexes, and result limits.

If the application only needs one small page for a user, do not scan the entire directory and discard most results inside the callback.

## 12. Paging: Handling Multiple Pages and Cookies

When a result set is large and the server supports the LDAP Simple Paged Results control, the application can issue **multiple Search requests**, each returning one page. The server returns a cookie to continue to the next page. Spring LDAP provides the `DirContextProcessor` mechanism to attach a request control before the Search and read the response control afterward.

Diagram:

~~~text
LDAP Search + page size = 100 + empty cookie
        |
        v
100 SearchResults -> handler processes each entry
        |
        v
Server returns cookie K1
        |
        v
Next LDAP Search + cookie K1
        |
        v
Next page -> handler processes each entry
        |
        v
...
        |
        v
Empty cookie / no more pages -> done
~~~

**Key takeaway:** each page can use a callback to avoid buffering the entire result set, yet the callback **does not create pages or manage cookies on its own**. Paging requires configuring request/response controls, looping across pages, and proper connection lifecycle management.

### 12.1. What Does DirContextProcessor Do?

With an overload accepting `DirContextProcessor`:

~~~java
ldapTemplate.search(
        "ou=people",
        "(objectClass=inetOrgPerson)",
        controls,
        handler,
        processor
);
~~~

Here `processor` is a `DirContextProcessor` created and configured as needed. The framework calls `preProcess` before the Search and `postProcess` after processing the enumeration, enabling interaction with LDAP controls.

Spring LDAP includes processors for paged results; depending on the version, this is `PagedResultsControlExchangeDirContextProcessor` (recommended in newer documentation) or `PagedResultsDirContextProcessor` in older releases. When implementing, verify **the exact API and deprecation status of your library version**.

The snippet above only shows the overload; **it is not runnable paging** without instantiating the processor, keeping the connection across requests, and writing the cookie loop.

### 12.2. Keeping the Same Connection Across Pages

In classic Spring LDAP/JNDI paged results implementations, the cookie is tied to **the same LDAP connection/context**. Standard `LdapTemplate` calls may close the context after each call, so simply calling it repeatedly with a processor without connection management can break paging or be rejected.

Spring LDAP documentation describes approaches such as `SingleContextSource.doWithSingleContext(...)` or an appropriate transaction-aware context mechanism to keep one connection across a sequence of pages. Confirm server support for the control, cookie validity, data ordering/consistency during paging, and timeout policies.

**Pooling does not automatically guarantee the same connection for every page** if borrowing a context each time may yield a different connection.

### 12.3. Paging Does Not Automatically Provide a Consistent Snapshot

If the directory changes while you iterate across multiple pages, entries may be added, deleted, or moved between groups. Do not assume a multi-page result set is a transactional snapshot. For high-accuracy data synchronization, design reconciliation strategies, checkpoints, and duplicate/missing handling keyed by DN/entry identity and server characteristics.

### 12.4. Count Limit Is Not Paging

`setCountLimit(100)` does not mean "fetch the first page and automatically open page two." It only caps the current Search; the application must still use a paging control or a valid query-splitting mechanism to retrieve full data. Results stopped by a count limit **cannot be reported as having read the entire directory**.

## 13. Why Unusual Results Should Not Be Ignored

In a pipeline processing many entries, you may encounter an entry lacking an attribute required by the DTO. There are three strategies, which must be chosen deliberately:

| Strategy | When appropriate | Risks to control |
| --- | --- | --- |
| **Fail fast** | Missing UID violates the data contract | The job may already have produced side effects on prior entries |
| **Skip with audit** | Attribute is optional and business rules permit skipping | Track skipped count; never falsely report "complete" |
| **Dead-letter/retry** | Transient failure writing to an external system | Requires minimal payload, idempotency, retry limits, retention |

None of these strategies turns an LDAP Search into a cross-system transaction. When accurate entry reporting is required, record `processed`, `skipped`, `failed`, `unknown`, and received page status rather than a single naive total.

### 13.1. Do Not Write Sensitive Data to Logs

For exceptions inside a callback, logs should include operation type, correlation ID, LDAP result code, allowlisted field names, and job position at an appropriate level. Avoid printing full `SearchResult` objects, `Attributes`, passwords, hashes, certificates, group lists, or DNs containing personal data unnecessarily.

If reprocessing is needed, store a protected entry identifier or checkpoint in dedicated storage rather than copying entire user profiles into logs.

## 14. Testing Callbacks Without an LDAP Server

You can **invoke the handler directly** with a mock `SearchResult` to test mapping and side effects in Java.

### 14.1. Testing an Entry With Complete uid/cn

~~~java
import java.util.ArrayList;
import java.util.List;

import javax.naming.directory.BasicAttributes;
import javax.naming.directory.SearchResult;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class PersonRowHandlerTest {

    @Test
    void handlesOneSearchResult() throws Exception {
        List<PersonRow> rows = new ArrayList<>();
        PersonRowHandler handler = new PersonRowHandler(rows::add);

        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put("uid", "alice");
        attrs.put("cn", "Alice Nguyen");

        SearchResult result = new SearchResult(
                "uid=alice", null, attrs);

        handler.handleNameClassPair(result);

        assertEquals(1, handler.getProcessed());
        assertEquals(1, rows.size());
        assertEquals("alice", rows.get(0).uid());
        assertEquals("Alice Nguyen", rows.get(0).displayName());
    }
}
~~~

`BasicAttributes(true)` is a JNDI class usable in tests that treats attribute names case-insensitively according to its constructor flag. This test verifies handler logic; it **does not verify** ACLs, filters, networking, or server paging capabilities.

### 14.2. Testing a Missing Required Attribute

~~~java
import javax.naming.NamingException;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.SearchResult;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PersonRowHandlerMissingAttributeTest {

    @Test
    void missingCnIsRejected() {
        PersonRowHandler handler =
                new PersonRowHandler(row -> fail("Must not consume"));

        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put("uid", "alice");

        SearchResult result = new SearchResult(
                "uid=alice", null, attrs);

        assertThrows(NamingException.class,
                () -> handler.handleNameClassPair(result));
        assertEquals(0, handler.getProcessed());
    }
}
~~~

If business rules permit a missing `cn`, both test and handler must adopt a different policy, such as storing `null` in the DTO or skipping with tracking. **Never alter a test to hide an ill-defined data contract.**

### 14.3. Testing Callback Behavior When the Consumer Fails

~~~java
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.SearchResult;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PersonRowHandlerFailureTest {

    @Test
    void consumerFailureStopsTheHandler() {
        PersonRowHandler handler =
                new PersonRowHandler(row -> {
                    throw new IllegalStateException(
                            "Downstream unavailable");
                });

        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put("uid", "alice");
        attrs.put("cn", "Alice Nguyen");

        SearchResult result = new SearchResult(
                "uid=alice", null, attrs);

        assertThrows(IllegalStateException.class,
                () -> handler.handleNameClassPair(result));

        assertEquals(0, handler.getProcessed());
    }
}
~~~

This unit test cannot prove the external sink wrote nothing if the sink performed a partial side effect before throwing. That is a **downstream idempotency/transaction** concern and requires a separate integration or failure-injection test.

## 15. Integration Testing With an LDAP Server

Use a **dedicated test** directory with data:

~~~text
ou=people,dc=example,dc=org
├── uid=alice
├── uid=bob
└── ou=engineering
    └── uid=carol
~~~

Assume all three are schema-valid `inetOrgPerson` entries containing both `uid` and `cn`. Configure the reader identity to have permission to view all three entries. Then:

| Test case | Expected result |
| --- | --- |
| Base `ou=people`, scope SUBTREE | Handler receives Alice, Bob, and Carol |
| Base `ou=people`, scope ONELEVEL | Handler receives Alice and Bob |
| Filter `(uid=alice)` | Only Alice within the selected branch |
| No matching entries | Handler is never invoked |
| Returning attributes `uid` only | Handler requiring `cn` reports missing per policy |
| Optional `mail` absent | Logic for optional mail handles it cleanly |
| Multi-valued `telephoneNumber` | Uses `getAll()` without relying on order |
| Low count limit | Does not conclude all entries were visited |
| Callback throws on second entry | Job fails; verify side effect from first entry |
| ACL hides `cn` or an OU | Handler cannot access hidden data |
| Wrong TLS or bind credentials | Connection/auth failure, not turned into "0 entries" |
| Multi-page paging | Cookie preserved; result set matches server/consistency |
| Two concurrent jobs | Handler states independent; counts do not mix |

### 15.1. Minimal Integration Test

~~~java
import javax.naming.directory.SearchControls;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.CountNameClassPairCallbackHandler;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LdapCallbackIntegrationTest {
    private final LdapTemplate template;

    // Spring Test/fixture must supply a configured template.
    LdapCallbackIntegrationTest(LdapTemplate template) {
        this.template = template;
    }

    @Test
    void countsVisiblePeopleInSubtree() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"uid"});

        CountNameClassPairCallbackHandler handler =
                new CountNameClassPairCallbackHandler();

        template.search(
                "ou=people",
                "(objectClass=inetOrgPerson)",
                controls,
                handler
        );

        assertEquals(3, handler.getNoOfRows());
    }
}
~~~

This is a **test skeleton**, valid only when the test directory contains **exactly three** matching entries, the reader sees all of them, and Spring Test/the fixture injects the template. If the environment contains additional entries, do not treat the assertion `3` as universal truth.

When verifying the set of objects, compare **verified DNs or UIDs as a set** rather than relying on callback order: standard LDAP Search does not guarantee business ordering. Where UIDs can repeat across OUs, use the DN/entry identity rather than UID alone.

### 15.2. Testing Mid-Iteration Failures

You should test what happens when the handler throws an exception on the second entry:

1. Verify the workflow does not report the job as `COMPLETE`.
2. Verify the count of previously processed entries is recorded accurately (or `UNKNOWN` if downstream state is uncertain).
3. Do not assume the first entry's side effects rolled back automatically.
4. Verify the LDAP context/enumeration is managed and released by the framework per contract.
5. Verify retries do not create duplicates downstream.

This scenario tests **pipeline reliability**, not just attribute extraction.

## 16. Lab Exercise: Directory Reporting With a Callback

**Context:** the operations team needs to iterate over LDAP users to count accounts by OU while limiting memory usage and handling entries with missing information.

1. Prepare a test LDAP directory with three users across two OU levels; add an entry without `mail` and an entry with two phone numbers if the schema permits.
2. Configure `LdapContextSource` with LDAPS, trusted certificates, and a read-only bind identity.
3. Configure `SearchControls` with base `ou=people`, scope SUBTREE, and returning attributes `uid`, `cn`, `mail`; avoid overly broad filters beyond what is needed.
4. Call `LdapTemplate.search(..., NameClassPairCallbackHandler)` and count the received results.
5. Print `NameClassPair`/`SearchResult` safely in a controlled way, distinguishing relative names from full DNs.
6. Use `AttributesMapper` to collect a List of UIDs with the same filter; compare the item count against the handler in the small test directory.
7. Change the scope to ONELEVEL and explain why users in nested child OUs are skipped.
8. Test a multi-valued attribute and read all values via `Attribute.getAll()`, closing the enumeration in `finally`.
9. Simulate an error inside the callback; record the number of entries already processed and explain why the job must not report completion.
10. Add a count/time limit and explain why the callback count cannot be treated as the total user count across all of LDAP.
11. If the server supports paging, implement a cookie loop with the appropriate `DirContextProcessor` and retain the connection according to your Spring LDAP version's guide.
12. Test a UID input containing `*`; use `EqualsFilter` to prevent turning it into a wildcard/presence filter.
13. Test an ACL-restricted reader account or an invalid TLS truststore; ensure connection errors do not turn into "0 entries."
14. Write handler unit tests and directory integration tests, comparing result sets without relying on search order.
15. Evaluate whether a callback is warranted or whether a mapper/List is preferable for a screen returning only a few results.

### Self-Check Questions

1. What data type does `NameClassPairCallbackHandler` receive, and what is the handler method name?
2. Why does `SearchResult` differ from `NameClassPair` when reading attributes?
3. Why do `AttributesMapper<T>` and a callback usually lead to two different return types on `LdapTemplate.search`?
4. Does a callback automatically make a query asynchronous or paginated?
5. Does `return;` in a handler stop the LDAP Search on the server?
6. Why can the same filter produce different callback counts under OBJECT, ONELEVEL, and SUBTREE scopes?
7. When `Attribute.get("mail")` returns null, can you conclude the server stores no email?
8. Why must multi-valued attributes be read via `getAll()` with the enumeration closed?
9. When the third callback fails, are the first two side effects automatically rolled back?
10. How does a count limit differ from server-side paging?
11. How do paging cookies relate to the connection/context lifecycle?
12. When is `DirContextProcessor` used?
13. Why is `EqualsFilter` needed for dynamic input instead of string concatenation?
14. Does counting callback invocations equal the total entry count in the entire directory?
15. If you need a DN for a subsequent Modify operation, how do you avoid confusing relative and full DNs?

## 17. Summary

**Search result iteration and callback handlers** in Spring LDAP let you process each Search result as `LdapTemplate` iterates over `NamingEnumeration`, rather than always collecting a `List<T>`. The `NameClassPairCallbackHandler` interface provides `handleNameClassPair(NameClassPair)`; for a Search, each element is a `SearchResult` from which `Attributes` can be read, whereas `AttributesMapper`/`ContextMapper` are suited to converting results into objects and collecting a list.

A callback does **not** automatically provide paging, reactive streaming, access permissions, or transactions for side effects. For large datasets, use narrow filters, resource limits, proper cookie/connection-scoped paging when supported by the server, mid-iteration error handling, and reconciliation when downstream writes are incomplete. Combining filter escaping, verified TLS, least-privilege ACLs, mappers aware of missing/multi-valued attributes, and integration testing makes LDAP directory traversal accurate, efficient, and safe.

### References

- Spring LDAP API — `LdapTemplate`: https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html
- Spring LDAP API — `NameClassPairCallbackHandler`: https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/NameClassPairCallbackHandler.html
- Spring LDAP Reference — `Processing the DirContext` (including paged results): https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html
