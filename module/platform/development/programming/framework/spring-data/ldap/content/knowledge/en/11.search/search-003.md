# Configuring SearchControls

In the **Search** chapter of **SPRING_DATA_LDAP**, a Java application typically uses a Spring Data LDAP repository to find entries by attributes and uses Spring LDAP's `LdapTemplate` when finer control over the search operation is needed. A key component is JNDI's **`javax.naming.directory.SearchControls`**: an object that configures the **search scope**, **maximum number of results**, **time limit**, **list of attributes to retrieve**, and several object-handling options.

For example, an API only needs to look up `uid`, `cn`, and `mail` for at most 100 employees in the `ou=people` branch. Leaving defaults or searching too broadly can cause the application to read more entries and attributes than needed, increase load on the LDAP server, or inadvertently bring unrelated data into memory. Conversely, choosing `ONELEVEL_SCOPE` can cause employees in a child OU to not appear.

**Lesson goal:** understand every `SearchControls` property accurately, use it in `LdapTemplate`, distinguish it from base DN and filter, handle limits/timeouts, keep queries safe, and test behavior against a directory with real schema, `objectClass`, and DN structure.

## 1. Where Does SearchControls Fit in an LDAP Search?

An LDAP search must distinguish several inputs:

| Component | Example | Question it answers |
| --- | --- | --- |
| **LDAP endpoint** | `ldaps://directory.example.org:636` | Which server to connect to, and with what security? |
| **Base DN** | `ou=people,dc=example,dc=org` | At which entry should searching start? |
| **Search scope** | `SUBTREE_SCOPE` | Inspect the base itself, direct children, or the entire branch? |
| **LDAP filter** | `(&(objectClass=inetOrgPerson)(uid=lan))` | Which entries satisfy the condition? |
| **Returning attributes** | `uid`, `cn`, `mail` | Which attributes of matching entries should be fetched? |
| **Count/time limit** | `100` entries, `3000` ms | How to cap result volume and requested search time? |
| **Bind identity and ACL** | Read-only service account | Which entries/attributes is the caller permitted to see? |

`SearchControls` does not hold all of the above. **The base DN and filter are passed separately** when calling JNDI `DirContext.search(...)` or the corresponding `LdapTemplate.search(...)` overloads. `SearchControls` governs part of **how** the query executes, while `ContextSource` governs the endpoint, Bind, TLS, and shared base for the application.

```mermaid
flowchart LR
    A["ContextSource\nendpoint, TLS, Bind, shared base"] --> Q["LdapTemplate.search(...)"]
    B["Relative base:\nou=people"] --> Q
    C["Filter:\n(uid=lan)"] --> Q
    D["SearchControls\nscope, count/time limit,\nreturningAttributes"] --> Q
    Q --> E[("LDAP server")]
    E --> F["Matching entries + returned attributes"]
    F --> G["AttributesMapper / Java DTO"]
```

## 2. Important Constants and Properties of SearchControls

The `SearchControls` class belongs to **Java JNDI**, not a custom class defined by Spring Data LDAP:

```java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setCountLimit(100);
controls.setTimeLimit(3_000);
controls.setReturningAttributes(new String[]{"uid", "cn", "mail"});
controls.setReturningObjFlag(false);
```

| Method | Value/unit | Meaning |
| --- | --- | --- |
| `setSearchScope(int)` | `OBJECT_SCOPE`, `ONELEVEL_SCOPE`, `SUBTREE_SCOPE` | Specifies which entries are evaluated by tree position |
| `setCountLimit(long)` | Number of entries; `0` means no client-side limit requested | Limits the number of results the client wants to receive |
| `setTimeLimit(int)` | **Milliseconds**; `0` means no limit requested in SearchControls | Limits the search processing time |
| `setReturningAttributes(String[])` | Names of attributes to return | Reduces data transferred, mapped, and held in memory |
| `setReturningObjFlag(boolean)` | Usually `false` when mapping LDAP attributes | Controls whether JNDI objects are requested in the results |
| `setDerefLinkFlag(boolean)` | Per JNDI/provider link semantics | Controls link handling in JNDI; **should not be treated as complete configuration for all LDAP alias modes** |

**Defaults to watch out for:** a `new SearchControls()` in JNDI defaults to `ONELEVEL_SCOPE`, count/time limits of `0`, and no custom returning-attribute list. Therefore, if you want to scan deeply across multiple OUs or fetch only essential fields, **set them explicitly**. For libraries that construct `SearchControls` on your behalf, the library or query defaults may differ; do not infer them from `new SearchControls()` without checking the actual code path.

`SearchControls` is a mutable configuration object with setters, so **create a new one per query or use an instance configured strictly before use**. Do not share and mutate a single instance across threads performing concurrent searches.

## 3. Search Scope: The Difference That Commonly Causes Missing Results

Consider an illustrative LDAP tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan              (inetOrgPerson)
│   ├── uid=nam              (inetOrgPerson)
│   └── ou=contractors
│       └── uid=kim          (inetOrgPerson)
└── ou=groups
    └── cn=developers
```

Suppose the **search base** is `ou=people,dc=example,dc=org`:

| Scope | JNDI constant | Which entries are evaluated? |
| --- | --- | --- |
| **Base/Object** | `SearchControls.OBJECT_SCOPE` | **Only** the `ou=people` entry |
| **One level** | `SearchControls.ONELEVEL_SCOPE` | **Direct** child entries: `uid=lan`, `uid=nam`, `ou=contractors` |
| **Subtree** | `SearchControls.SUBTREE_SCOPE` | The base entry **and all descendants**, including `uid=kim` |

If the filter is `(objectClass=inetOrgPerson)`:

- With `OBJECT_SCOPE`, there may be **no results** because the `ou=people` entry typically does not have `objectClass=inetOrgPerson`.
- With `ONELEVEL_SCOPE`, Lan and Nam can be found, but **Kim in the child OU is not**.
- With `SUBTREE_SCOPE`, Lan, Nam, and Kim can all be found, if the Bind account has read permission.

Changing `setSearchScope(...)` does **not** change the base DN. Changing the base from `ou=people` to `ou=groups` does **not** change the selected scope. The filter only decides which entries inside the evaluated scope match the condition.

### 3.1. Choosing scope by use case

| Use case | Reasonable base | Usually reasonable scope |
| --- | --- | --- |
| Read an exact entry by known DN | DN of the entry | `OBJECT_SCOPE` |
| List direct child entries of an OU | DN of the OU | `ONELEVEL_SCOPE` |
| Find accounts inside child OUs of `people` | DN of `ou=people` | `SUBTREE_SCOPE` |
| Find groups in the group management branch | DN of `ou=groups` | `ONELEVEL_SCOPE` or `SUBTREE_SCOPE` depending on the tree |

The narrowest base that meets requirements usually reduces load and limits unintended entries. However, **query scope does not replace authorization checks** in the API and LDAP ACLs; the Bind account must still follow least privilege.

## 4. Count Limit: Preventing Queries from Returning Too Many Entries

`controls.setCountLimit(100)` requests a limit on the number of entries in a single search. For an API that displays only a small number of results, this is a useful safeguard.

```java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setCountLimit(100L);
```

Understand these limitations:

1. **`0` does not mean the directory will return unlimited entries.** It merely requests no limit in `SearchControls`; the server still enforces its own administrative, size, and time limits.
2. **Hitting the limit does not prove there are only 100 entries.** If the client receives all 100, more data may exist without being fully returned.
3. **Not synonymous with pagination.** `SearchControls` provides no page number, page size, or server-side paging cookie; true pagination requires corresponding LDAP controls and library/server capabilities (such as Simple Paged Results per RFC 2696).
4. **Does not guarantee stable result ordering.** LDAP does not promise that a Search without server-side sorting returns entries in a fixed order. `countLimit=100` does not mean "the first 100 people by name."
5. **Exceeding the limit may raise an exception or return a bounded response.** The server may return `sizeLimitExceeded` (LDAP code 4) after the client has already received partial data; how Spring LDAP/JNDI handles those partial results should be verified.

If an API truly needs pagination, design a contract with proper pages/cookies, handle complete results, and test against the specific directory. Do not simply fetch 100 entries and declare "no more pages."

## 5. Time Limit: Search Limit vs. Network Timeout

`controls.setTimeLimit(3_000)` uses **milliseconds** in the JNDI API:

```java
SearchControls controls = new SearchControls();
controls.setTimeLimit(3_000); // 3000 ms = 3 seconds
```

This is a requested time limit **for the search operation** passed through the provider and appropriate protocol; it does not guarantee the entire Java call finishes in exactly 3 seconds. Connection setup, TLS, Bind, DNS, socket reads, mapping, and retries can each have their own durations.

| Timeout / limit | Where is it configured? | What is typically observed on failure |
| --- | --- | --- |
| Search time limit | `SearchControls.setTimeLimit(milliseconds)` | May receive `timeLimitExceeded` (LDAP code 3) or a corresponding exception when the server enforces the limit |
| Connect timeout | JNDI/provider configuration or connection factory, e.g., `com.sun.jndi.ldap.connect.timeout` | Unable to connect; may have **no** LDAP response code |
| Socket/read timeout | JNDI/provider configuration, e.g., `com.sun.jndi.ldap.read.timeout` | Waiting too long for a response; usually a client/transport error |
| Server admin limit | Directory policy | Server may reject resource-intensive queries |
| HTTP request timeout | Gateway, controller, or service | HTTP client times out even though the LDAP request may still be running |

Do not blindly assign LDAP result code `3` to every Java-side timeout: attach that code only when a corresponding protocol response is actually received. If the application uses retries, total user wait time can exceed `setTimeLimit` across multiple attempts.

**Good practice:** apply reasonable limits per use case; combine connection-layer timeouts, API timeouts, and result count limits. Test slow network scenarios or server-enforced limits instead of measuring latency only on small datasets.

## 6. Returning Attributes: Fetching Only Needed Data

For an `inetOrgPerson` entry, LDAP may store many attributes beyond `uid`, `cn`, and `mail`. If the API only needs these three fields:

```java
controls.setReturningAttributes(new String[]{
    "uid", "cn", "mail"
});
```

Benefits:

- Reduces data transferred from server to client and mapping overhead.
- Avoids accidentally loading large or multi-valued attributes such as group memberships, photos, or custom attributes.
- Makes it easier to verify DTOs contain only allowed fields.

**Meaning of input values:**

| Value | Expected meaning in JNDI |
| --- | --- |
| `new String[]{"uid", "cn", "mail"}` | Requests exactly the listed attributes, subject to ACLs and server capabilities |
| `null` | Does not restrict the user attribute list returned under JNDI/provider defaults |
| `new String[0]` | Requests no attributes |

A DN is not merely an ordinary `dn` attribute: each search result also carries the entry's name via the result/context object. When you need the DN in a Spring LDAP application, use an appropriate mapper such as `ContextMapper`/`DirContextOperations` rather than assuming `attrs.get("dn")` is always present.

Some **operational attributes** (such as modification timestamps or server-generated UUIDs) are typically not returned by default; requesting them and their attribute names can depend on the server. Returned attributes also depend on **ACLs**, schema, and directory capabilities. `setReturningAttributes` does not grant additional read permissions.

### 6.1. Do not confuse "returning fewer attributes" with "guaranteeing no data leaks"

Projection only limits the data of that specific Search operation. It does not replace controls at other endpoints, logs, caches, or mapping logic. An API can still leak data if the raw serializable entity is returned directly, or if the service account holds permissions beyond business needs. Build DTOs containing only exposed fields, enforce LDAP ACLs, and redact logs appropriately.

## 7. Integrating with Spring LDAP: LdapTemplate + SearchControls

Suppose Spring Boot connects to an LDAPS-enabled LDAP server:

```yaml
# application.yml — values are for illustration only
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: uid=app-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

In this example, `spring.ldap.urls` is the **endpoint**, `spring.ldap.base` is the **shared root DN** of `ContextSource`, and `username` is the **Bind DN**. When code passes the relative search base `ou=people`, the actual search location is `ou=people,dc=example,dc=org`. Do not repeat `dc=example,dc=org` in calls that already expect relative DNs.

Connections need valid TLS with CA and hostname verification. If using StartTLS instead of LDAPS, you must configure the StartTLS strategy so the handshake completes before a simple Bind; a `ldap://` URL alone is not enough.

### 7.1. Full example: finding employees with explicit limits

The Java snippet below uses `LdapTemplate.search(...)`, configures `SearchControls`, and builds a filter with Spring LDAP's API to avoid string concatenation from user input:

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.stereotype.Repository;

@Repository
public class PersonDirectoryAdapter {
    private final LdapTemplate ldapTemplate;

    public PersonDirectoryAdapter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record PersonSummary(String uid, String name, String email) {}

    public List<PersonSummary> findByUid(String uid) {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setCountLimit(100L);
        controls.setTimeLimit(3_000);
        controls.setReturningAttributes(new String[]{
            "uid", "cn", "mail"
        });
        controls.setReturningObjFlag(false);

        AndFilter filter = new AndFilter();
        filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
        filter.and(new EqualsFilter("uid", uid));

        return ldapTemplate.search(
            "ou=people",       // relative to ContextSource.base
            filter.encode(),   // escape value according to LDAP filter rules
            controls,
            (AttributesMapper<PersonSummary>) attrs ->
                new PersonSummary(
                    firstString(attrs, "uid"),
                    firstString(attrs, "cn"),
                    firstString(attrs, "mail"))
        );
    }

    private static String firstString(Attributes attrs, String key)
            throws NamingException {
        Attribute attribute = attrs.get(key);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }
        return String.valueOf(attribute.get());
    }
}
```

Key points to note:

1. **Base and scope:** searches only under `ou=people` with `SUBTREE_SCOPE`, including users in child OUs.
2. **Filter:** both `objectClass=inetOrgPerson` and `uid` must match. The `uid` value may come from an HTTP request, but must never be concatenated directly into a filter string.
3. **Projection:** requests only `uid`, `cn`, and `mail`; the mapper does not attempt to read other attributes.
4. **Count/time limit:** caps results and search duration, but does not provide pagination or guarantee against connection timeouts.
5. **Result:** returns `List<PersonSummary>`. For a directory where `uid` is guaranteed unique, business code can check for 0/1/many results; **do not blindly take the first element** when duplicate data exists.

The `firstString` helper reads only **one value** and returns `null` if the attribute is missing. That is an illustrative choice: LDAP attributes can be multi-valued, especially for email, groups, or custom schemas. If a use case needs all values, the mapper must read the corresponding `NamingEnumeration`/collection; if a field is required for the DTO, validate and report a data error rather than silently accepting `null`.

### 7.2. Configuring the same intent with LdapQueryBuilder

Spring LDAP also provides `LdapQueryBuilder`, allowing most options to be expressed in an `LdapQuery` object:

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .countLimit(100)
    .timeLimit(3_000)
    .attributes("uid", "cn", "mail")
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is(uid);

List<PersonDirectoryAdapter.PersonSummary> results =
    ldapTemplate.search(
        query,
        (AttributesMapper<PersonDirectoryAdapter.PersonSummary>) attrs ->
            new PersonDirectoryAdapter.PersonSummary(
                attrs.get("uid") == null ? null
                    : String.valueOf(attrs.get("uid").get()),
                attrs.get("cn") == null ? null
                    : String.valueOf(attrs.get("cn").get()),
                attrs.get("mail") == null ? null
                    : String.valueOf(attrs.get("mail").get())
            )
    );
```

This is an **alternative approach** in the same context, assuming `ldapTemplate` and `uid` are available. It shows `base`, `searchScope`, `countLimit`, `timeLimit`, `attributes`, and filter conditions grouped in `LdapQuery`. In a real application, use a consistent mapper/helper rather than repeating attribute-reading code; the snippet here is structured so learners can see the relationship between the two configuration styles.

`LdapQueryBuilder` is often convenient when assembling controlled dynamic filters and conditions, whereas `SearchControls` is useful when working directly with `LdapTemplate` overloads or JNDI integration. **Neither replaces LDAP ACLs or TLS.**

### 7.3. How does SearchControls differ from LdapRepository methods?

Spring Data LDAP provides entity-based repositories, for example:

```java
import java.util.List;
import javax.naming.Name;
import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "ou=people", objectClasses = {"inetOrgPerson"})
class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    public PersonEntry() {}
    public Name getDn() { return dn; }
    public String getUid() { return uid; }
}

interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
}
```

`findByUid` is a **derived query** on the repository; the method signature does not accept `SearchControls` as a parameter to configure scope/time/attributes in this example. If a use case requires very specific limits or projections, you can implement an **adapter using `LdapTemplate`** or a **repository fragment/custom implementation** following your project's conventions.

`PersonEntry` still adheres to the schema/`objectClass` and DN mapping via `@Id`; `SearchControls` controls *how the search is executed*, not the schema, entry structure, or permissions to modify/delete entries.

## 8. SearchControls with Plain JNDI: Understanding Resource Lifecycle

`LdapTemplate` helps Spring applications manage `ContextSource` and result mapping. When using JNDI directly, the `SearchControls` logic remains the same:

```java
import javax.naming.NamingEnumeration;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
controls.setCountLimit(50);
controls.setReturningAttributes(new String[]{"uid", "cn"});

// ctx is an opened, authenticated, connection-secured DirContext.
NamingEnumeration<SearchResult> entries = ctx.search(
    "ou=people,dc=example,dc=org",
    "(objectClass=inetOrgPerson)", // constant filter
    controls
);
try {
    while (entries.hasMore()) {
        SearchResult entry = entries.next();
        // Process entry.getAttributes() as needed.
    }
} finally {
    entries.close();
}
// Close or return ctx properly according to application-managed lifecycle.
```

With JNDI, `NamingEnumeration` and `DirContext` must be released according to resource ownership rules. With Spring `LdapTemplate`, the library handles connection/context lifecycle in standard operations, avoiding repetitive open/close boilerplate. Either way, receiving a list of entries does not automatically prove the result was not truncated by a server-side limit.

## 9. Options Often Misunderstood

### 9.1. returningObjFlag and derefLinkFlag

`setReturningObjFlag(true)` relates to returning **JNDI objects** in the results rather than relying solely on attribute sets. For Spring Data LDAP applications mapping entries via `AttributesMapper`, `false` is usually all you need. Do not enable object returning without a concrete use case, and do not treat the object flag as a way to ask LDAP for extra attributes.

`setDerefLinkFlag(...)` relates to link handling per JNDI/provider semantics. **LDAP alias dereferencing** has its own semantics in LDAP Search; the degree of alias control depends on the provider and LDAP configuration (such as how aliases are dereferenced during search or when resolving the base). Do not assume that merely setting `setDerefLinkFlag(true)` will traverse all aliases across every LDAP server exactly as expected.

When a system uses aliases, referrals, or multiple naming contexts, test actual behavior and check the LDAP provider's policies. Referrals can lead to accessing another endpoint, so credentials, TLS, and permissions at the target endpoint must be considered.

### 9.2. SearchControls does not provide ordering, pagination, or full business rules

`SearchControls` is **not** an `ORDER BY`, has no standard LDAP cursor, and does not grant the application permission to read extra data. Server-side sorting and paged results usually require dedicated **LDAP controls**, and the directory must support them. Controlling read access per attribute requires ACLs and application authorization, not just projection.

### 9.3. Count and time limits can return incomplete results

A search may have already received several entries before the server returns a limit result. Depending on the provider/API, the application may receive partial results, `SizeLimitExceededException`, or `TimeLimitExceededException`. Do not treat an incomplete list as "fully loaded" when business logic requires exact completeness.

In a list-display API, you can specify "returns at most N results" and advise users to narrow their filter criteria. In an audit flow or full group-member sync, **never** treat a truncated list as complete when making permission-revocation or deletion decisions.

## 10. Verifying with ldapsearch

With the OpenLDAP `ldapsearch` tool, corresponding options let you observe the behavior:

| SearchControls/JNDI | Option in `ldapsearch` | Notes |
| --- | --- | --- |
| Search base passed to `LdapTemplate` | `-b "ou=people,dc=example,dc=org"` | Choose base DN |
| `OBJECT_SCOPE`, `ONELEVEL_SCOPE`, `SUBTREE_SCOPE` | `-s base`, `-s one`, `-s sub` | Choose search scope |
| `setCountLimit(100)` | `-z 100` | Requested size limit |
| `setTimeLimit(3000)` | `-l 3` | **Different units:** Java uses ms; `ldapsearch -l` uses seconds |
| `setReturningAttributes(...)` | List attribute names at the end of the command | E.g., `uid cn mail` |
| Search filter | `"(objectClass=inetOrgPerson)"` | LDAP condition |

Example (hostname and DNs are illustrative only):

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  -s sub -z 100 -l 3 \
  "(objectClass=inetOrgPerson)" uid cn mail
```

Run another variant with `-s one` to see whether entries in deeper child OUs disappear. Change `-b` to test another branch on the **same endpoint**; change the attribute names at the end of the command to observe the different returned payload. The server may still enforce limits or return errors even with reasonable `-z` and `-l` values, depending on ACLs, indexes, and policies.

`ldapsearch` and the JVM have separate CA/truststore configurations. A succeeding CLI command does not by itself prove the Spring application's TLS configuration or Bind permissions are correct; verify the exact connection path used by `ContextSource`.

## 11. Common Mistakes When Configuring SearchControls

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Users in child OU are not found | Using default `ONELEVEL_SCOPE` or base is too narrow | Use `SUBTREE_SCOPE` when deep search is needed; check base and ACLs |
| Search returns 0 entries despite valid DN | Filter does not match `objectClass`/`uid`, user is in another OU, or restricted permissions | Compare base, scope, filter, schema, and Bind account |
| `mail` attribute missing in mapper | `mail` not requested in returningAttributes; not stored on server or hidden by ACL | Add `mail` to projection, verify data/schema/permissions |
| Mapper throws NullPointerException | Calling `attrs.get("mail").get()` directly when attribute is missing | Check for null/multi-valued attributes, define required fields clearly |
| Query returns exactly 100 entries and stops | `countLimit=100` or directory limit | Do not assume all entries were fetched; design pagination or narrower filters |
| `sizeLimitExceeded` error (code 4) | Client/server result limit exceeded | Narrow scope, tighten filter, use paging if supported |
| `timeLimitExceeded` error (code 3) | Server aborted Search due to time limit | Optimize base/scope/filter/indexes, adjust limit appropriately |
| Socket read timeout | Network/provider timeout error; may receive no LDAP code | Check connect/read timeouts, server load, TLS, and retries |
| Slow query despite low countLimit | Broad search base, unoptimized filter, server scanning many entries | Narrow branch, check indexes and server query profile |
| LDAP results look right but API misses users | Wrong attribute type mapping, overly narrow projection, or post-Search filtering logic | Compare projection, mapper, and DTO contract |
| Result DN does not appear in `Attributes` | DN is not a normal attribute requested by name `dn` | Use a mapper/context that provides the entry name |
| Results change across 100-entry fetches | No sorting or underlying data changed | Design appropriate paging/sorting, do not rely on implicit ordering |

Do not reduce every Search error to "no user found." **0 results with LDAP result code 0** differs from **nonexistent base with `noSuchObject` (32)**, **server limits (3/4)**, **insufficient permissions (50)**, or **connection errors with no LDAP code**.

## 12. Practical Testing with a Directory and Spring LDAP

To verify that `SearchControls` takes effect, test against a directory populated with sample data:

```text
dc=example,dc=org
└── ou=people
    ├── uid=lan          (cn, mail)
    ├── uid=nam          (cn, no mail)
    └── ou=contractors
        └── uid=kim      (cn, mail)
```

Test cases:

1. **ONELEVEL scope:** base `ou=people` with `(objectClass=inetOrgPerson)` evaluates only Lan/Nam directly and does not see Kim in the child OU.
2. **SUBTREE scope:** the same base and filter find Kim as well if ACLs allow.
3. **OBJECT scope:** base set to Lan's DN with a matching filter returns only Lan's entry itself.
4. **Projection:** set `returningAttributes={"uid","cn"}`, verify mapper receives no `mail`; change to `{"uid","cn","mail"}` and confirm the attribute is returned if present and permitted.
5. **Missing optional attribute:** Nam's entry has no `mail`; mapper handles it cleanly without throwing NullPointerException.
6. **Count limit:** create more entries than the limit, observe actual results/exceptions, and never treat the received count as the full dataset.
7. **Time limit:** use a large dataset or test-server-supported limit to observe the difference between LDAP code 3 and a socket read timeout.
8. **Filter with special characters:** use a `uid` containing parentheses, `*`, or backslashes allowed by schema; verify the builder escapes them properly without expanding unintended conditions.
9. **Nonexistent base:** search under `ou=missing`, verify `noSuchObject`/infrastructure error handling instead of returning an unsubstantiated empty list.
10. **Read permissions:** run with a Bind DN allowed to see only certain entries/attributes to confirm projection does not bypass ACLs.

In Spring Data LDAP integration tests, beyond checking filters and counts, verify **`ContextSource.base`**, **`@Entry(base=...)`**, query base, and actual scope. Testing with a mocked repository does not prove the server supports the search scope or return limits.

### 12.1. Unit test example for controls configuration

You can isolate configuration into a small factory and assert each property without requiring LDAP:

```java
import javax.naming.directory.SearchControls;

public final class PersonSearchControlsFactory {
    public static SearchControls create() {
        SearchControls c = new SearchControls();
        c.setSearchScope(SearchControls.SUBTREE_SCOPE);
        c.setCountLimit(100);
        c.setTimeLimit(3_000);
        c.setReturningAttributes(new String[]{"uid", "cn", "mail"});
        c.setReturningObjFlag(false);
        return c;
    }
}
```

In a test, you can assert `getSearchScope() == SearchControls.SUBTREE_SCOPE`, `getCountLimit() == 100`, `getTimeLimit() == 3000`, and that `getReturningAttributes()` matches the configured list. This test verifies only **Java configuration**; verifying actual search results, schema, and ACLs still requires integration tests against a directory.

## 13. Self-Check Questions

1. **Does SearchControls determine the LDAP host or port?** No. The endpoint is configured on `ContextSource`/URL; `SearchControls` configures specific properties of the search operation.
2. **Does a default `new SearchControls()` scan the entire subtree?** No; JNDI uses `ONELEVEL_SCOPE` by default. Set `SUBTREE_SCOPE` explicitly when deep scanning is required.
3. **Does `setCountLimit(100)` mean the server definitely has only 100 entries?** No. It is a requested limit; more entries may exist, and the server also has its own limits.
4. **Do `setTimeLimit(3000)` and `ldapsearch -l 3` use the same unit?** No. Java uses 3000 milliseconds; `ldapsearch -l` uses 3 seconds.
5. **If only `uid` and `cn` are requested, can the mapper still always read `mail`?** No. Projection may omit `mail`; additionally, the attribute may be absent or hidden by ACLs.
6. **Is an empty Search always a `noSuchObject` (32) error?** No. A successful Search with no matching entries returns LDAP code 0.
7. **Does SearchControls provide pagination/sorting and full ACL enforcement?** No. You need LDAP controls/server support and independent authorization policies.
8. **Why avoid concatenating `"(uid=" + input + ")"`?** Because of LDAP filter injection risk; use `LdapQueryBuilder`/filter builders to escape values.
9. **When a repository derived query misses users in a child OU, what should you check?** Effective base, actual scope, filter, schema/`objectClass`, and Bind permissions — do not automatically blame the server URL.

**Takeaway:** `SearchControls` configures **how a search executes**, focusing on **scope**, **count limit**, **time limit**, and **returning attributes**. In Spring Data LDAP/Spring LDAP, pair it with the proper **LDAP endpoint, ContextSource base, relative DNs, safe filters, ACLs, and TLS**. Test result truncation, timeouts, missing attributes, and pagination against a real directory before using Search for business decisions.
