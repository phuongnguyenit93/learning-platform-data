# Choosing AttributesMapper, ContextMapper, or a Result-Processing Callback

In **Spring Data LDAP**, Java applications can access an LDAP directory via `LdapRepository`, Object-Directory Mapping (ODM), or direct queries with **`LdapTemplate`**. When calling `LdapTemplate.search(...)`, an important decision is **how to turn each LDAP result into Java data**: reading attributes only, also needing the DN, or processing each entry immediately without building a DTO list.

Three common choices are:

1. **`AttributesMapper<T>`** — maps the `Attributes` set of each entry into a Java object.
2. **`ContextMapper<T>`** — maps the entry context, usually a `DirContextAdapter` providing both the **DN** and attribute-reading helpers.
3. **`NameClassPairCallbackHandler`** — receives a callback for each result and decides what to do with it directly.

This lesson examines the semantics and APIs of all three approaches, selection criteria, Java examples, performance, filter security, result limits, and directory testing. You will learn when a compact mapper suffices and when context or a callback is needed.

## 1. The Actual Data Processed by a Mapper

Suppose the LDAP server contains this entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
mail: lan.work@example.org
```

This entry sits in the **Directory Information Tree (DIT)**. `dn` is the entry's hierarchical identifier; `uid`, `cn`, `sn`, `mail`, and `objectClass` are LDAP attributes. An LDAP SearchRequest also has:

```text
Search base : ou=people,dc=example,dc=org
Search scope: SUBTREE
Filter      : (&(objectClass=inetOrgPerson)(uid=lan))
```

Each returned entry is typically represented in JNDI by `javax.naming.directory.SearchResult`, providing the result's name along with an `Attributes` set. `LdapTemplate` can route this data to a mapper or callback:

```text
LDAP SearchResult
   │
   ├── AttributesMapper<T>
   │      └── Attributes -> T -> List<T>
   │
   ├── ContextMapper<T>
   │      └── DirContextAdapter -> T -> List<T>
   │
   └── NameClassPairCallbackHandler
          └── SearchResult -> process each entry; does not return List<T>
```

**Base/scope/filter determine which entries match; the mapper/callback determines how results are handled.** Using `ContextMapper` does not cause the LDAP server to find more entries, and a callback does not automatically limit result counts or optimize the filter.

## 2. Quick Selection Table

| Business Need | Choose | Why |
| --- | --- | --- |
| Return names/emails for a directory page | **`AttributesMapper<T>`** | Only attributes are needed; simple mapping |
| Map a DTO without needing the DN | **`AttributesMapper<T>`** | No dependency on factory context objects |
| Must know the DN to distinguish people sharing `uid` in two OUs | **`ContextMapper<T>`** | Accesses `getDn()` or `getNameInNamespace()` |
| Need helpers like `getStringAttribute` and `getStringAttributes` | **`ContextMapper<T>`** | Uses `DirContextOperations` |
| Only count the search results received | **Callback** | Avoids creating DTOs and retaining a list |
| Accumulate statistics or stream each entry to a processor | **Callback** | Produces side effects while iterating each result |
| Manage entities with `@Entry`/`@Id`/`@Attribute` | **ODM/repository** | Avoids remapping an already-declared object model |
| Need LDAP controls, such as paging | **`DirContextProcessor` alongside** | Controls request/response, does not replace the mapper |

A mapper **returns one Java object per entry** for Spring LDAP to collect into `List<T>`. A callback **performs an action for each result** and the callback overloads of `search` return `void`.

## 3. AttributesMapper: When You Only Need LDAP Attributes

### 3.1. API Contract

`AttributesMapper<T>` belongs to `org.springframework.ldap.core` and has the method:

```java
T mapFromAttributes(javax.naming.directory.Attributes attributes)
        throws javax.naming.NamingException;
```

It receives **one entry's LDAP attributes**, and does not receive the DN/context directly under the interface contract. Do not try to look up an attribute named `dn` to reconstruct the entry name, because DN is a **distinguished name**, not an ordinary content attribute like `cn`.

### 3.2. Example: Contact DTO by `uid`

Assume `LdapContextSource` is configured with base `dc=example,dc=org`; therefore `ou=people` in the query is a relative base. The example uses Java 17+ for `record`; you can replace it with a POJO.

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

record Contact(String uid, String fullName, String email) {}

public class ContactSearchService {
    private final LdapTemplate ldapTemplate;

    public ContactSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<Contact> findByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail")
                .countLimit(100)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(query,
                (AttributesMapper<Contact>) attrs ->
                        new Contact(
                                firstValue(attrs, "uid"),
                                firstValue(attrs, "cn"),
                                firstValue(attrs, "mail")));
    }

    private static String firstValue(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null || attribute.size() == 0
                ? null
                : (String) attribute.get();
    }
}
```

Explanation:

- `.is(uid)` builds an equality filter from the input value and escapes it according to LDAP filter syntax; no string concatenation needed.
- `.attributes("uid", "cn", "mail")` restricts returned data to reduce network traffic and mapping overhead.
- `.countLimit(100)` sets a cap on returned results; it **does not guarantee `uid` is unique** and is not an index hint.
- `firstValue` guards against missing attributes. It reads **one value**, suitable only when the DTO genuinely needs a single value.

### 3.3. Multi-Valued and Binary Attributes

The example entry above has two `mail` values, yet `firstValue` reads only one. If business logic requires all emails, iterate over the `Attribute` values:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

static List<String> stringValues(Attributes attrs, String name)
        throws NamingException {
    Attribute attr = attrs.get(name);
    if (attr == null) {
        return List.of();
    }
    List<String> values = new ArrayList<>();
    for (int i = 0; i < attr.size(); i++) {
        values.add((String) attr.get(i));
    }
    return values;
}
```

Multi-valued LDAP attributes **do not inherently have a meaningful order**. When reading `jpegPhoto` or binary attributes, JNDI may return `byte[]`, not `String`. Always check the LDAP schema/syntax and actual runtime type instead of casting every `Object` to `String`.

**When AttributesMapper is not enough:** if the directory contains both `uid=lan,ou=people,...` and `uid=lan,ou=contractors,...`, a DTO containing only `uid`/`cn` does not indicate which OU the entry came from. When you need the DN to update or delete the exact entry, choose `ContextMapper`.

## 4. ContextMapper: When You Need the DN and Entry Context

### 4.1. Contract and Runtime Object

`ContextMapper<T>` has the method:

```java
T mapFromContext(Object context)
        throws javax.naming.NamingException;
```

The `context` argument is created by `ContextSource`'s **`DirObjectFactory`**. With the default `DefaultDirObjectFactory`, Spring LDAP passes a `DirContextAdapter`, which implements `DirContextOperations`.

Useful APIs on `DirContextOperations`:

| Method | Meaning |
| --- | --- |
| `getStringAttribute("cn")` | Reads one string value of `cn` |
| `getStringAttributes("mail")` | Reads string values of `mail` |
| `getDn()` | DN **relative to the `ContextSource` base** |
| `getNameInNamespace()` | Full name of the entry in the LDAP namespace |
| `getReferralUrl()` / `isReferral()` | Referral details when referral handling and server return them |

If the application uses a **custom `DirObjectFactory`**, the object might not be a `DirContextOperations`. Therefore, the cast in the example is only valid under the default factory assumption.

### 4.2. Example: Retrieving the DN for Identification

```java
import java.util.List;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

record LocatedPerson(String fullDn, String uid, String fullName) {}

public class PersonWithDnService {
    private final LdapTemplate ldapTemplate;

    public PersonWithDnService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<LocatedPerson> findPeople(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("uid", "cn")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(query,
                (ContextMapper<LocatedPerson>) object -> {
                    DirContextOperations entry =
                            (DirContextOperations) object;
                    return new LocatedPerson(
                            entry.getNameInNamespace(),
                            entry.getStringAttribute("uid"),
                            entry.getStringAttribute("cn"));
                });
    }
}
```

For Lan, the DTO may hold:

```text
fullDn   = uid=lan,ou=people,dc=example,dc=org
uid      = lan
fullName = Nguyen Thi Lan
```

**Do not confuse the two DN methods:**

| Method | Example with ContextSource base `dc=example,dc=org` |
| --- | --- |
| `entry.getDn()` | `uid=lan,ou=people` |
| `entry.getNameInNamespace()` | `uid=lan,ou=people,dc=example,dc=org` |

To construct a DN from input, use `LdapNameBuilder`/`LdapName` to handle special characters per RFC 4514. **DN escaping** and **LDAP filter escaping** are two distinct rule sets.

### 4.3. Reusing a Mapper with `AbstractContextMapper`

When multiple services share the same mapping, you can write a dedicated mapper:

```java
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.support.AbstractContextMapper;

public final class LocatedPersonMapper
        extends AbstractContextMapper<LocatedPerson> {

    @Override
    protected LocatedPerson doMapFromContext(DirContextOperations context) {
        return new LocatedPerson(
                context.getNameInNamespace(),
                context.getStringAttribute("uid"),
                context.getStringAttribute("cn"));
    }
}
```

`AbstractContextMapper` handles the cast for the default factory, so subclasses only need to process `DirContextOperations`. Mappers should be **stateless**, never retaining the context object after the search or causing unintended side effects.

### 4.4. Note on the Returning Object Flag

Some low-level overloads accept `SearchControls`. When using `ContextMapper` in a manually configured search/callback flow, **`SearchControls#setReturningObjFlag(true)`** is essential so the factory can convert the returned object into a context. Common overloads like `LdapTemplate.search(LdapQuery, ContextMapper<T>)` already handle the required setup; do not rely on JNDI defaults when assembling low-level `SearchControls` and handlers manually.

Having the DN in `ContextMapper` does not require loading every attribute: `.attributes("uid", "cn")` still restricts the response's attribute set.

## 5. Callback: Processing Each Result Without a List

### 5.1. Spring LDAP's Callback Interface

`NameClassPairCallbackHandler` defines:

```java
void handleNameClassPair(javax.naming.NameClassPair pair)
        throws javax.naming.NamingException;
```

`LdapTemplate` invokes the callback once per returned item. For ordinary `search(...)` calls, the item is a `javax.naming.directory.SearchResult` (a subtype of `NameClassPair`); `list` or `listBindings` operations may pass other `NameClassPair`/`Binding` types. Do not cast callbacks across all APIs unconditionally to `SearchResult`.

Callbacks are suited for **counting**, **aggregating**, **checking data quality**, or **forwarding each entry to a consumer**. Unlike mapper overloads, the callback overloads of `search` do not build and return a `List<T>`.

### 5.2. Example: Counting Results

Spring LDAP provides a built-in counting handler:

```java
import org.springframework.ldap.core.support.CountNameClassPairCallbackHandler;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson");

CountNameClassPairCallbackHandler counter =
        new CountNameClassPairCallbackHandler();
ldapTemplate.search(query, counter);
int returnedEntries = counter.getNoOfRows();
```

`getNoOfRows()` returns the **number of entries received by the handler**, not a server-side COUNT and not necessarily the total number of users in the directory. ACLs, base/scope, size limits, and paging can make the returned set smaller than the actual dataset.

### 5.3. Example: Processing Each `SearchResult`

```java
import java.util.function.Consumer;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchResult;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.NameClassPairCallbackHandler;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public class UidProcessor {
    private final LdapTemplate ldapTemplate;

    public UidProcessor(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void forEachUid(Consumer<String> sink) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("uid")
                .where("objectClass").is("inetOrgPerson");

        NameClassPairCallbackHandler handler = pair -> {
            SearchResult result = (SearchResult) pair;
            Attributes attrs = result.getAttributes();
            Attribute uid = attrs.get("uid");
            if (uid != null && uid.size() > 0) {
                sink.accept((String) uid.get());
            }
        };
        ldapTemplate.search(query, handler);
    }
}
```

In this example, `sink` consumes **standalone string values**, without holding onto `SearchResult` or `DirContext` after the search finishes.

**Limitations to understand clearly:**

- A callback is **not a reactive stream** and does not automatically enable LDAP paging; it runs synchronously while iterating results.
- If the callback is slow (for instance, calling an HTTP API per entry), the context is held open longer and may cause other requests to wait on the pool.
- If the callback throws an exception on the 100th entry, the previous 99 entries may already have produced side effects. **A search is not a transaction** covering all callback actions.
- Do not retain context objects or `SearchResult` directly for asynchronous use after the search completes.
- Callbacks avoid accumulating a `List<T>`, but do not eliminate server-side search and network transfer costs.

### 5.4. Lifecycle of `NamingEnumeration` and `DirContext`

With standard search overloads, `LdapTemplate` takes care of borrowing a `DirContext` from `ContextSource`, iterating the `NamingEnumeration`, invoking the mapper/callback, closing the enumeration, and releasing the context (or returning it to the pool). Spring LDAP also translates common JNDI errors into the library's exception hierarchy.

Therefore, **never call `close()` on the context provided to a mapper/callback and never keep the context for another thread**. If you use JNDI directly outside `LdapTemplate`, you must manage `NamingEnumeration` and `DirContext` inside `finally` blocks yourself.

## 6. Relationship to Lookup, Repositories, and ODM

| Method | When to Use | Result |
| --- | --- | --- |
| `search(LdapQuery, AttributesMapper<T>)` | Filter known, need attributes of multiple entries | `List<T>` |
| `search(LdapQuery, ContextMapper<T>)` | Filter known, need DN and context of multiple entries | `List<T>` |
| `search(LdapQuery, NameClassPairCallbackHandler)` | Filter known, want to process each result inline | `void` |
| `lookup(Name, AttributesMapper<T>)` | DN already known, need attributes only | Single object `T` |
| `lookup(Name, ContextMapper<T>)` | DN already known, need context | Single object `T` |
| `findByDn(Name, Person.class)` | Have ODM entity and DN | Single mapped entity |
| `LdapRepository<Person>` | Entity operations via repository methods | Entity or collection of entities |

If the **exact DN** is already known, using `lookup` or `findByDn` usually expresses intent better than searching with a broad filter. If you only know `uid`, `mail`, or another condition, use an appropriate search.

### 6.1. Spring Data LDAP Entity Example

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "ou=people",
       objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"})
public class Person {
    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    public Person() {}
    // Getters/setters per entity convention.
}
```

ODM/repositories work well when business logic manages full entities and CRUD. `AttributesMapper` can be lighter for a directory API returning only `cn`/`mail`; `ContextMapper` suits screens needing the DN to navigate or identify the entry to edit. There is no requirement that every service use the same mapper type, but **`ContextSource`, base DN, ACLs, and connection security** should be consistent.

## 7. Base, Scope, Filter, and Returned Attributes

Choosing the right mapper cannot rescue a query with an overly broad filter or the wrong search base.

| Query Setting | Effect | Notes |
| --- | --- | --- |
| `base("ou=people")` | Restricts to the `people` branch | Relative to the `ContextSource` base |
| `searchScope(SearchScope.ONELEVEL)` | Direct child entries only | Misses deeper OUs |
| `searchScope(SearchScope.SUBTREE)` | Base and all descendants | May return very many entries |
| `attributes("uid", "cn")` | Limits returned data | Mapper must handle unrequested fields |
| `countLimit(100)` | Caps result count | Not paging or total entry count |
| Filter `(uid=lan)` | Exact lookup | Can benefit from server equality indexes |

Safe filter example:

```java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(userSuppliedUid);
```

Avoid building filters by string concatenation:

```java
// UNSAFE: input may contain *, (, ), \, and special characters.
String filter = "(uid=" + userSuppliedUid + ")";
```

`LdapQueryBuilder` escapes **LDAP filter values** according to the proper syntax. If you need a DN from input, use `LdapNameBuilder` to escape the **DN**, not the filter-escaping utility. Also, do not let user input choose attribute names or arbitrary search bases without an allowlist and access control.

For thousands of results, consider the **paged results control** if supported by the server and use `DirContextProcessor` in Spring LDAP to coordinate control handling. Callbacks **do not paginate automatically**, and `countLimit` can truncate results the business process needs.

## 8. Safety and Performance Practices

### 8.1. Data Minimization

An API that only needs `cn` and `mail` should not request all attributes and forward them externally. LDAP ACLs provide one layer of defense, but mappers and DTOs must still follow the principle of **loading and exposing only necessary data**. Avoid logging credentials, tokens, or unnecessary personal information.

### 8.2. Callbacks Are Not Always Better Than Lists

For 20 entries, a mapper returning `List<Contact>` is usually clearer and easier to test. With many entries, a callback can avoid accumulating a large list, yet a callback performing slow I/O per entry can **increase total latency and context hold time**. Benchmarking should measure p50/p95/p99, CPU, memory, result sizes, and active/idle context counts.

### 8.3. Errors and Consistency

A mapper may throw `NamingException` on attribute read errors, and Spring handles it through its exception translation flow. A callback with side effects may stop midway on a network error or consumer exception. If business logic syncs data to another system, design **idempotency, checkpoints, and bounded retries**; never assume all search results are processed atomically.

## 9. Common Pitfalls

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| DTO needs DN, but mapper only receives attributes | Chose `AttributesMapper` for an identity-sensitive requirement | Use `ContextMapper` |
| `getDn()` lacks the `dc=example,dc=org` suffix | DN is relative to the `ContextSource` base | Use `getNameInNamespace()` for the full DN |
| `ClassCastException` when casting to `DirContextOperations` | Custom `DirObjectFactory` returns a different type | Check the factory or use a compatible mapping |
| `NullPointerException` at `attrs.get("mail").get()` | Attribute missing, not requested, or hidden by ACL | Check `null` and query configuration |
| `mail` has multiple values, but DTO only has one | Called `Attribute.get()` or `getStringAttribute` | Iterate all values if required |
| Reading `jpegPhoto` as `String` fails | Binary attribute returns `byte[]` | Use the appropriate data type/schema |
| Callback returns `void` when caller wants `List<T>` | Chose the wrong overload | Use a mapper or collect intentionally |
| Callback processes 100 entries then fails | Sequential side effects without a shared transaction | Design retries/idempotency |
| `getNoOfRows()` does not equal total user count | Query, size limit, ACL, or paging | Treat it strictly as processed result count |
| Search is slow even without building `List<T>` | Unoptimized server filter or slow handler | Constrain base/scope, indexes, and callback cost |
| DTO misses `cn` after adding `attributes("uid")` | Search did not request `cn` | Adjust returned attributes |
| User entering `*` causes unexpectedly broad filter | Direct string concatenation of filter | Use `LdapQueryBuilder` |

## 10. Practice and Testing

In a test directory, create three sample entries:

```text
dc=example,dc=org
└── ou=people
    ├── uid=lan   (cn, sn, two emails)
    ├── uid=minh  (cn, sn, one email)
    └── uid=mai   (cn, sn, no email)
```

Perform the following:

1. **AttributesMapper:** find Lan, build DTO `Contact` from `uid`, `cn`, `mail`; verify accurate data.
2. **Missing attribute:** find Mai and verify the mapper does not throw `NullPointerException` when `mail` is absent.
3. **Multi-valued:** convert Lan's two emails into a list using `stringValues(...)`.
4. **ContextMapper:** compare `getDn()` and `getNameInNamespace()` against the real base DN.
5. **Callback:** use `CountNameClassPairCallbackHandler` to count returned results; vary `countLimit` to observe the cap.
6. **Callback error:** simulate an exception after a few entries and verify the application does not treat it as a completed sync.
7. **Filter injection:** test inputs containing `*`, parentheses, or backslashes; verify the builder preserves equality semantics.
8. **Permissions and data:** test with a read-restricted account to ensure the mapper handles unreturned attributes.
9. **High load:** compare memory and latency between a mapper returning `List<T>` and a callback processing each entry, while also measuring server search time.

### Simple Unit Test for AttributesMapper Logic

```java
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttributes;
import org.springframework.ldap.core.AttributesMapper;

Attributes attrs = new BasicAttributes(true);
attrs.put("uid", "mai");
attrs.put("cn", "Le Thi Mai");

AttributesMapper<Contact> mapper = value ->
        new Contact((String) value.get("uid").get(),
                    (String) value.get("cn").get(),
                    value.get("mail") == null
                            ? null : (String) value.get("mail").get());

Contact contact = mapper.mapFromAttributes(attrs);
// Expected: contact.uid() = "mai", contact.email() = null.
```

The snippet above assumes `Contact` is defined as shown earlier. Unit tests verify Java mapping logic, while **integration tests against a directory** verify DNs, search base, schema, ACLs, `DirObjectFactory`, and connectivity.

## 11. Self-Check Questions

**Question 1.** An API only returns `cn` and `mail`, and does not need the DN. Which API should you use?

*Hint:* `AttributesMapper<T>`, limit attributes, and handle multi-valued attributes as required.

**Question 2.** Two entries share `uid=lan` under two different OUs. The API must distinguish both DNs. What should you choose?

*Hint:* `ContextMapper<T>`, reading `getNameInNamespace()`.

**Question 3.** You only need to know how many entries a search returned without keeping the list. What should you choose?

*Hint:* Callback `CountNameClassPairCallbackHandler`; do not confuse the count received with the total entries in the whole directory.

**Question 4.** Does a callback automatically enable server-side paging?

*Hint:* No. Paging requires LDAP controls/`DirContextProcessor` and server support.

**Question 5.** Why does `getDn()` sometimes return only `uid=lan,ou=people`?

*Hint:* It returns the DN relative to the `ContextSource` base; use `getNameInNamespace()` when you need the full DN.

**Question 6.** If `attrs.get("mail")` returns `null`, can you conclude the entry has no email?

*Hint:* Not necessarily; the query might not have requested that attribute, or ACLs might disallow reading it.

**Question 7.** A callback sent 50 entries to an external API before an exception occurred. Does the search roll back?

*Hint:* No. Design idempotency and verify the state of side effects when retrying.

## 12. Key Takeaways

- **`AttributesMapper`** is for **attributes → DTO**; use it when the DN is not needed and handle missing, multi-valued, and binary attributes.
- **`ContextMapper`** is for **entry context → DTO**; use it when you need the **DN** or `DirContextOperations` helpers.
- **`NameClassPairCallbackHandler`** performs an action **for each result**, does not return `List<T>`, does not paginate automatically, and does not provide transactions.
- `LdapTemplate` manages the lifecycle of `DirContext`/`NamingEnumeration`; never keep contexts or results alive beyond the callback.
- **Base + scope + filter** determine the results; request only needed attributes and use safe builders for user inputs.
- When managing full Spring Data LDAP entities, use repositories/ODM where appropriate; mappers/callbacks are helpful when you need DTOs or specialized result processing.

**References:**

- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `search` overloads and resource management.
- [Spring LDAP API — AttributesMapper](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/AttributesMapper.html): `mapFromAttributes(Attributes)`.
- [Spring LDAP API — ContextMapper](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/ContextMapper.html): `mapFromContext(Object)` and `DirObjectFactory`.
- [Spring LDAP API — DirContextAdapter](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextAdapter.html): `getDn()` and `getNameInNamespace()`.
- [Spring LDAP API — NameClassPairCallbackHandler](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/NameClassPairCallbackHandler.html): per-result callback.
- [Spring LDAP API — CountNameClassPairCallbackHandler](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/CountNameClassPairCallbackHandler.html): `getNoOfRows()`.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories and ODM.
- [RFC 4511](https://www.rfc-editor.org/rfc/rfc4511) and [RFC 4515](https://www.rfc-editor.org/rfc/rfc4515): SearchRequest and LDAP filters.
