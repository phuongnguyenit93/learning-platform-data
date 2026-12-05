# Fetching Only Required Attributes

In **SPRING_DATA_LDAP**, Java applications access an LDAP directory service using Spring Data LDAP repositories and `LdapTemplate`. An LDAP entry is identified by a DN (*Distinguished Name*) and has `objectClass` values and attributes governed by a schema; the application uses a base DN, search scope, and LDAP filter to locate entries. However, **finding the right entries is not enough**: every query must also decide **which attributes need to be returned**.

For example, a user autocomplete screen only needs `uid`, `cn`, and `mail`, yet the actual entry may also contain `telephoneNumber`, `description`, `memberOf`, multiple `objectClass` values, and other attributes. Requesting all attributes when only three fields are used transfers unnecessary data, increases mapping work, and can widen the surface of sensitive data that code touches.

This lesson focuses on **LDAP attribute selection** (or *LDAP-layer attribute projection*): using `LdapQueryBuilder.attributes(...)`, `SearchControls`, and mappers to request only minimal data; distinguishing returning attributes from filters, DNs, and schemas; handling optional/multi-valued attributes; measuring impact; and testing correctness.

## 1. Separating Search Conditions from the Returning Attribute List

Suppose the directory contains a user:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
telephoneNumber: +84 28 1234 5678
description: Platform engineer
```

A directory listing screen displays only name and email. The query should have independent components:

```text
LDAP endpoint : ldaps://ldap.example.org:636
Context base  : dc=example,dc=org
Search base   : ou=people
Search scope  : ONELEVEL
Filter        : (&(objectClass=inetOrgPerson)(uid=lan))
Attributes    : uid, cn, mail
```

Visualizing the processing flow:

```text
Application
  |
  | SearchRequest:
  |   base    = ou=people,dc=example,dc=org
  |   scope   = ONELEVEL
  |   filter  = (&(objectClass=inetOrgPerson)(uid=lan))
  |   attrs   = [uid, cn, mail]
  v
LDAP server -- finds entries matching base/scope/filter
  |
  | SearchResultEntry:
  |   objectName = uid=lan,ou=people,dc=example,dc=org
  |   attributes = {uid=lan, cn=Lan Nguyen, mail=lan@example.org}
  v
AttributesMapper / ContextMapper --> DTO for UI
```

Three concepts to separate:

| Component | What does it control? | Example |
|---|---|---|
| **Base DN + scope** | Region of the LDAP tree to search | `ou=people`, `ONELEVEL` |
| **LDAP filter** | Which entries satisfy the condition | `(uid=lan)` |
| **Returning attributes** | Which attributes the server sends back for matching entries | `uid`, `cn`, `mail` |

**Specifying returning attributes does not change the search condition.** Even when `objectClass` appears in the filter, you are not forced to request `objectClass` from the server if the DTO does not use it. Conversely, adding `mail` to the returning attributes list does **not** make the server find only entries that have `mail`; to check for the existence of that attribute, include `(mail=*)` in the filter.

In LDAPv3, `SearchResultEntry` also carries the entry's name in the `objectName` field; this DN is **not** an LDAP attribute named `dn` inside `Attributes`. Therefore, returning the DN in a DTO usually requires an API that exposes the naming context, rather than merely adding `"dn"` to the attribute list.

## 2. Why Fetch Fewer Attributes?

Fetching only the fields you actually need provides several benefits:

1. **Reduces network traffic.** When each entry has large or multi-valued attributes (such as photos, certificates, or group membership lists), omitting them can significantly shrink payloads when returning hundreds of entries.
2. **Reduces client-side processing overhead.** JNDI/Spring LDAP does not have to instantiate and convert values the application never uses.
3. **Reduces data exposure surface.** A directory lookup feature does not need to read internal or sensitive values; minimizing data flowing through logs, caches, heap, and downstream layers follows the *data minimization* principle.
4. **Clarifies API contracts.** Mappers and DTOs depend only on attributes actually needed for display or business logic.
5. **Makes schema changes easier to spot.** Explicitly declared attribute sets make testing and ACL reviews concrete.

However, projection **does not necessarily make the LDAP server find entries faster**. The server still has to evaluate the filter, read permissions, indexes, and search scope. If the filter is unindexed or the search scope is too broad, trimming returning attributes optimizes only part of the cost. Nor should projection be treated as a security mechanism in place of **directory ACLs**.

Example:

```text
Query A: filter=(uid=lan); return all attributes
Query B: filter=(uid=lan); return uid,cn,mail

Matching entry set: in principle identical.
Data per entry: Query B returns less.
Filter evaluation cost: still depends on LDAP server/indexes/search scope.
```

## 3. User Attributes, Operational Attributes, and Special Selectors

LDAP distinguishes **user attributes** from **operational attributes**. "All attributes" should not be assumed to mean every piece of data the server can provide.

| Selector in LDAP request | Common meaning | Notes |
|---|---|---|
| `uid`, `cn`, `mail` | Explicitly specify user attributes to return | Useful for lightweight DTOs |
| `*` | Request **all user attributes** | Does not automatically include operational attributes |
| `+` | Request **all operational attributes** if the server supports RFC 3673 | Read access and support depend on the server |
| `1.1` | Request **no attributes** | Useful when only entry names are needed; do not combine arbitrarily with other selectors |
| Empty list in LDAP/JNDI API | May mean **no attributes** in JNDI, while another builder/API default may return all | Do not assume identical semantics across APIs |

Example:

```text
attributes: uid cn mail  -> fetch the three requested attributes, if present/permitted
attributes: *            -> fetch all user attributes
attributes: +            -> fetch operational attributes if supported by the server
attributes: 1.1          -> fetch only entry names, without entry Attributes
```

`createTimestamp`, `modifyTimestamp`, or `entryUUID` are common examples of operational attributes, but **not every server uses the same names or grants the same access**. For instance, Microsoft Active Directory has its own specific attributes and metadata. To use operational attributes, verify the schema, ACLs, and backend behavior; do not assume `attributes("*")` fetches everything.

The `1.1` option is defined at the LDAP protocol level; to *check only DN/existence*, it can be used in an appropriate request, but in entity-mapping APIs, missing attributes can prevent mappers from constructing objects. When the goal is simply checking a specific DN, dedicated `lookup` or `exists` APIs often express the intent better.

**Note on attribute naming:** LDAP allows attribute descriptions with options, such as `cn;lang-en`, and servers may use specialized return syntax like `member;range=0-1499`. Do not assume `Attributes.get("member")` always retrieves the full membership on every backend; verify the directory's contract.

## 4. Using `LdapQueryBuilder.attributes(...)` in Spring LDAP

In Spring LDAP, the most convenient way to select attributes during a search is to declare `.attributes(...)` **before** the `.where(...)` criteria:

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery ldapQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .attributes("uid", "cn", "mail")
        .countLimit(100)
        .timeLimit(3000)
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("lan");
```

The snippet assumes `LdapContextSource.base` is `dc=example,dc=org`, so `base("ou=people")` is a **relative name** under the configured base. The server searches inside `ou=people,dc=example,dc=org`. Options:

- `.base("ou=people")`: where the search begins.
- `.searchScope(SearchScope.ONELEVEL)`: searches only direct child entries of `ou=people`; excludes the `ou=people` entry itself.
- `.attributes("uid", "cn", "mail")`: requests returning these three attributes.
- `.countLimit(100)`: limits results at the client/search-controls side; does not replace paging or server limits.
- `.timeLimit(3000)`: time limit per search controls/provider; not the same as a TCP connection timeout.
- `.where(...).is(...)`: builds the filter and safely escapes values.

**There is no `mail` condition in the filter**; therefore, an entry without `mail` can still match and be returned with `mail` absent. The mapper needs to handle that possibility.

## 5. Mapping into a DTO Containing Only Needed Fields

An effective way to reduce coupling to the schema is to select attributes on the LDAP server and then map directly to a small DTO using `AttributesMapper<T>`. Example:

**`PersonSummary.java`**

```java
package com.example.ldap;

public record PersonSummary(
        String uid,
        String displayName,
        String email
) {
}
```

**`PersonSearchReader.java`**

```java
package com.example.ldap;

import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Repository;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Repository
public class PersonSearchReader {

    private final LdapTemplate ldapTemplate;

    public PersonSearchReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery ldapQuery = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail")
                .countLimit(100)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        AttributesMapper<PersonSummary> mapper = attrs ->
                new PersonSummary(
                        requiredString(attrs, "uid"),
                        requiredString(attrs, "cn"),
                        optionalString(attrs, "mail")
                );

        return ldapTemplate.search(ldapQuery, mapper);
    }

    private static String requiredString(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        if (attr == null || attr.size() == 0) {
            throw new IllegalStateException(
                    "Missing required attribute for mapping: " + name);
        }
        Object value = attr.get();
        if (!(value instanceof String text)) {
            throw new IllegalStateException(
                    "Invalid value type for attribute: " + name);
        }
        return text;
    }

    private static String optionalString(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        if (attr == null || attr.size() == 0) {
            return null;
        }
        Object value = attr.get();
        return value instanceof String text ? text : null;
    }
}
```

The code uses Java 17+ because of `record` and pattern matching for `instanceof`. In older Java projects, convert `PersonSummary` into a POJO and use traditional casting.

Important points:

1. `LdapTemplate.search(ldapQuery, mapper)` **returns a list of DTOs** without requiring full entry mapping to an ODM entity.
2. `AttributesMapper` receives only the entry's `Attributes` and is typically suitable when the DTO **does not need the DN**.
3. `uid` and `cn` are required DTO fields under the **application contract** in this example; even if the LDAP schema includes `cn`, insufficient read permissions or misconfigured projection can still leave them out of results.
4. `mail` is an optional field. A missing `mail` does not prove the user has no email: it can also be caused by ACLs or the query not requesting it.
5. Use `.is(uid)` so the builder escapes filter characters; never concatenate `"(uid=" + uid + ")"` from untrusted input.

If an attribute has multiple values, `attr.get()` retrieves only **one value** and must not be mistaken for the entire set. A later section shows an example of reading multi-valued attributes.

## 6. If the DTO Needs the DN, Use a Context-Aware Mapper

`AttributesMapper` does not directly provide the entry's DN. If the UI needs a link to a specific user or business logic must distinguish two entries sharing the same `uid` in different branches, use `ContextMapper<T>`:

```java
import java.util.List;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

record PersonHit(String relativeDn, String uid, String displayName) {}

LdapQuery ldapQuery = query()
        .base("ou=people")
        .attributes("uid", "cn")
        .where("objectClass").is("inetOrgPerson");

ContextMapper<PersonHit> mapper = ctx -> new PersonHit(
        ctx.getDn().toString(),
        ctx.getStringAttribute("uid"),
        ctx.getStringAttribute("cn"));

List<PersonHit> hits = ldapTemplate.search(ldapQuery, mapper);
```

Here `ctx.getDn()` is a DN following **Spring LDAP's context convention** and should not automatically be treated as a full directory-wide DN. When passing it to another service, specify which base it is relative to and which LDAP endpoint/naming context it belongs to; extracting a full DN can depend on the API/provider.

An LDAP entry can be valid even when it lacks attributes the UI expects. In that case, decide whether to return an error, skip the entry, or return `null` according to the product contract, rather than silently inferring values from the RDN.

## 7. When Using `SearchControls` Directly

If you need to operate below `LdapQueryBuilder`, the JNDI API `javax.naming.directory.SearchControls` provides `setReturningAttributes(String[])`:

```java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
controls.setReturningAttributes(new String[]{"uid", "cn", "mail"});
controls.setCountLimit(100);
controls.setTimeLimit(3000);
```

In JNDI calls or `LdapTemplate.search(...)` overloads accepting `SearchControls`, the `getReturningAttributes()` array determines which fields the caller requests. Distinguish:

- `setReturningAttributes(null)` under the JNDI contract means **return all default applicable attributes** (normally user attributes, without operational attributes by default).
- `setReturningAttributes(new String[0])` under the JNDI contract means **return no attributes**.
- `setReturningAttributes(new String[]{"uid", "cn"})` requests only `uid` and `cn`.

Therefore, **do not** apply the same assumption about empty arrays across every builder/helper. Before using dynamically constructed attribute lists, verify the API's behavior and test the empty-array case to avoid inadvertently returning broader or narrower data than intended.

`SearchControls` also holds options such as scope, count/time limits, and the returning object flag. Those settings affect the search execution but do not turn the attribute list into a filter condition. If the filter includes user input, use a filter builder or proper binding/escaping; `SearchControls` does not protect against filter injection when you manually concatenate filter strings.

## 8. Reading Optional and Multi-Valued Attributes

### 8.1. A missing attribute can have multiple causes

`attrs.get("mail") == null` may happen because:

- The entry genuinely has no `mail`.
- The query did not request `mail`.
- The bind user lacks read permission for `mail` or the server applies an attribute-hiding policy.
- The backend does not support the attribute name/syntax as assumed.

To display an optional email, returning `null` or `Optional` per the DTO contract is reasonable; **do not** automatically re-query with `attributes("*")` just to diagnose why it is missing, as that can broaden permissions and payload. Use an appropriate test account and fixture to separate mapping bugs from ACL restrictions.

### 8.2. For multi-valued attributes, read all values

For example, `member` on a `groupOfNames` entry can hold multiple DNs:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
member: uid=binh,ou=people,dc=example,dc=org
```

If business logic needs the list of member DNs, request `member` instead of all group attributes, and iterate over **all** values:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

static List<String> getAllStrings(Attributes attrs, String name)
        throws NamingException {
    Attribute attr = attrs.get(name);
    if (attr == null) {
        return List.of();
    }

    List<String> values = new ArrayList<>();
    NamingEnumeration<?> all = attr.getAll();
    try {
        while (all.hasMore()) {
            Object value = all.next();
            if (value instanceof String text) {
                values.add(text);
            }
        }
    } finally {
        all.close();
    }
    return values;
}
```

**Watch out for `member` on Active Directory:** the server may return the attribute via **range retrieval** when the list has many items, such as `member;range=0-1499`, instead of a single `member` containing all values. This is AD-specific behavior; to retrieve full membership reliably, handle the range mechanism according to server documentation. `getAllStrings(attrs, "member")` above works when the response contains a standard `member` attribute and does **not** automatically resolve AD ranged attributes.

If the application only needs to check whether a user belongs to a group, fetching every `member` of a huge group can be expensive. Depending on the schema, querying groups with the condition `(member=<DN>)` is more suitable than downloading the entire membership and filtering in Java. In that case, build the DN and filter safely, and account for nested membership according to backend policy.

## 9. ODM Repositories and the Risk of Saving Partially Loaded Entities

Spring Data LDAP repositories use ODM annotations such as `@Entry`, `@Id`, and `@Attribute` to map entries into Java entities. Example class:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
        base = "ou=people",
        objectClasses = {
                "top", "person", "organizationalPerson", "inetOrgPerson"
        }
)
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String displayName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() {}
    // Getters/setters for the fields.
}
```

If you need a **complete entity for editing**, you must understand which attributes it was loaded with. With selective queries or projection mapping, fields omitted from the response can become `null` or remain unpopulated. **Do not call `repository.save(...)` on an object missing attributes** without carefully verifying the ODM update semantics of your Spring Data LDAP version and server schema: the write operation can drop or alter values beyond what you intended.

Safe conventions:

| Use case | Recommended read/mapping approach |
|---|---|
| Directory UI, search lists | `LdapTemplate.search` + `attributes(...)` + dedicated DTO |
| Reports needing only `uid`, `cn` | Projection DTO with exactly those two fields |
| Resolving an entry by DN | `lookup` or repository `findById`, loading all needed info |
| Updating `mail` for a verified DN | Consider `LdapTemplate.modifyAttributes` targeting only the `mail` attribute |
| Full ODM entity writes | Load and validate the entity per ODM strategy; verify schema and ACLs before `save` |

**Read projections** and **write entities** are two distinct contracts. If APIs share a single Java type and callers mistake a DTO for an entity, subtle bugs can arise. Separating `PersonSummary`, `PersonDetail`, and `PersonEntry` helps prevent mix-ups.

## 10. Defining Attribute Sets by Business Purpose and Permissions

Do not allow frontends or clients to send arbitrary lists of LDAP attributes and pass them directly to `.attributes(userFields)`. Even as a returning-attribute list, such input can cause the application to read data beyond business needs if the bind account has broad permissions.

A good way to organize this is using **fixed projections or an allowlist**:

```java
enum PersonView {
    SUMMARY, CONTACT
}

static String[] attributesFor(PersonView view) {
    return switch (view) {
        case SUMMARY -> new String[]{"uid", "cn"};
        case CONTACT -> new String[]{"uid", "cn", "mail"};
    };
}
```

If a system exposes multiple APIs, each API should define **its own data contract**. For example:

- Quick search: `uid` and `cn`.
- Authorized internal directory: `uid`, `cn`, `mail`.
- Existence check by DN: no need to return a full attribute list.
- Directory administration: only fields permitted for the admin role, still backed by server-side ACL enforcement.

An attribute can hold sensitive data even when its name sounds harmless; this depends on the actual directory and schema. `returning attributes` only reduces the data the application **requests**. **LDAP ACLs remain the primary security boundary**; do not treat hiding fields in the UI or calling `attributes(...)` as a substitute for authorization.

Do not place `mail`, `uid`, group names, full DNs, or filters containing user details into metric tags or unprotected logs. To observe projection impact, log/measure the **query type name**, entry count, requested attribute count, response size (if measurable), and latency, without logging field contents.

## 11. Evaluating Performance of Attribute Projection

Selecting fewer fields **usually** reduces response size and mapping cost, but you should measure on your specific workload:

```text
Scenario A — return many user attributes by default:
    search base = ou=people
    filter      = (objectClass=inetOrgPerson)
    attributes  = *

Scenario B — return only fields needed for the directory listing:
    search base = ou=people
    filter      = (objectClass=inetOrgPerson)
    attributes  = uid, cn, mail

Keep server, base, scope, filter, and limit unchanged for comparison.
```

Useful metrics:

| Metric | What to observe |
|---|---|
| Returned payload size | Is Response B actually smaller than A? |
| Number of returned entries | Do A and B yield the same DN set under test conditions? |
| p50/p95/p99 latency | Is the network and mapping impact noticeable? |
| Application heap/GC | Do DTOs/projections reduce retention of large data? |
| Server CPU/search time | Is filter/index optimization still the main bottleneck? |
| ACLs and missing fields | Are some fields omitted due to lack of permissions or absence? |

For a fair comparison, test with identical search base/filter/scope/size limit, input data, directory version, and comparable load. If you need all results, do not take the first list from a large search as proof, because server size limits, referrals, or paging can make results incomplete.

**Do not automatically expand the attribute list after a query fails.** If a required field is missing, record a projection or permission error; investigate using a test account with sufficient ACLs and a controlled verification query.

## 12. Testing Important Scenarios

### 12.1. Integration testing projection with a sample directory

To verify that the server returns only the requested fields, set up an LDAP test directory containing `dc=example,dc=org`, `ou=people`, and a Lan entry with `uid`, `cn`, `sn`, `mail`, and `telephoneNumber`. In the test, use a bind account permitted to read those attributes:

**`PersonProjectionIT.java`**

```java
package com.example.ldap;

import java.util.List;
import javax.naming.directory.Attributes;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

@SpringBootTest
class PersonProjectionIT {

    @Autowired
    LdapTemplate ldapTemplate;

    @Test
    void returnsOnlyRequestedUserAttributes() {
        LdapQuery ldapQuery = query()
                .base("ou=people")
                .attributes("uid", "cn", "mail")
                .where("uid").is("lan");

        AttributesMapper<Attributes> mapper = attrs -> attrs;
        List<Attributes> result = ldapTemplate.search(ldapQuery, mapper);

        assertEquals(1, result.size());
        Attributes attrs = result.get(0);
        assertNotNull(attrs.get("uid"));
        assertNotNull(attrs.get("cn"));
        assertNotNull(attrs.get("mail"));
        assertNull(attrs.get("telephoneNumber"));
        assertNull(attrs.get("sn"));
    }
}
```

**Prerequisites:** the test entry genuinely has `sn` and `telephoneNumber`, the bind account can read them, the query matches only one entry, and `LdapContextSource.base` is `dc=example,dc=org`. Without knowing the real fixture, asserting `attrs.get("telephoneNumber") == null` alone does not prove projection worked: the attribute might not exist or might be hidden by an ACL.

After the test above, run a control test query that explicitly requests `sn`/`telephoneNumber` and verify that the server returns those values to the test account; this distinguishes *the server omitted them per projection* from *the server lacks/denies access to the attributes*.

### 12.2. Scenarios to verify

| Scenario | Expected result |
|---|---|
| Request `uid`, `cn`, `mail` | DTO receives those fields; does not receive other fields merely because the entry has them |
| Filter uses `objectClass` without requesting `objectClass` | Filter still selects the right entries |
| Entry lacks `mail` | DTO has `email == null` per contract |
| `uid` input contains `*` or `(` | Filter builder preserves the literal value without unexpectedly broadening matches |
| `ONELEVEL` vs `SUBTREE` scope | Changes which entries are searched, not attribute selector names |
| Need DN while using `AttributesMapper` | DN is not directly available; switch to `ContextMapper` if needed |
| Multi-valued attribute | Read with `Attribute.getAll()`, not just `get()` |
| `1.1` | Returns no normal user attributes; mapper must match |
| `*` and `+` | Distinguish user attributes from operational attributes per backend |
| ACL-restricted attribute | Do not treat a missing attribute as proof that the data does not exist |
| Build a DTO then accidentally `save` as an entity | Design API/block writes to avoid accidentally wiping data outside the projection |
| Directory with referrals or server size limit | Do not report complete results when regions were not fully searched |

Never run write tests on a production directory solely to verify projection. Attribute selection is a **read** operation; evaluate it with a test fixture and read-only account, then benchmark on an environment with comparable load.

## 13. Common Mistakes and Fixes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Search returns all entries but DTO has many `null`s | Projection omits mapped fields, missing ACLs, or attributes do not exist | Check `attributes(...)`, schema, and read permissions |
| Using `attributes("cn")` while mapper reads `mail` | Request does not match mapper expectations | Add `mail` if permitted, or update the DTO |
| Search is slow despite fetching only two attributes | Unindexed filter, overly broad base/scope, network/server bottleneck | Optimize search, check indexes and server latency |
| `Attributes.get("dn")` returns `null` | DN is not implicitly an LDAP attribute | Use a mapper/API that exposes entry name info |
| Receiving only one group member | Calling `Attribute.get()` on a multi-valued attribute | Iterate `getAll()` and check for AD range retrieval if applicable |
| Fetching `*` misses `modifyTimestamp` | Operational attributes are typically excluded from `*` | Check ACLs/server, explicitly select operational attributes or `+` if supported |
| Fewer results than expected | Limits, scope, referrals, ACLs, or filter — not necessarily projection | Inspect each query part individually |
| Accidentally widening data access | Client passes arbitrary attribute list with a privileged bind account | Enforce allowlist/fixed projections, tighten ACLs |
| Calling `save` on a partially loaded entity | Accidentally writing incomplete state | Use DTOs for read-only views or targeted per-attribute modifications |

Never handle projection failures with `catch (Exception) { return List.of(); }`. Doing so disguises schema errors, missing permissions, connection failures, or mapper bugs as "no matching users."

## 14. Self-Check Questions

1. In an LDAP search, how do the three roles **base/scope**, **filter**, and **returning attributes** differ?
2. Why does filtering by `objectClass=inetOrgPerson` not require returning `objectClass` in the results?
3. When you want to return `uid`, `cn`, and `mail`, how should you declare `LdapQueryBuilder.attributes(...)`?
4. What do `*`, `+`, and `1.1` mean? Are they supported and returned identically on every server?
5. Why can't you reliably obtain the full DN by calling `attrs.get("dn")`?
6. When `mail` is absent from the response, can you conclude the user has no email? Why or why not?
7. For the multi-valued `member` attribute, why is `attr.get()` insufficient?
8. Why does separating read-only DTOs from ODM entities prevent data-loss bugs during updates?
9. Which metrics should you measure to prove that selecting fewer attributes actually helps?

**Takeaway:** in Spring Data LDAP/Spring LDAP, **locate the right entries** using base/scope/filter and **return only the attributes** the use case requires via `.attributes(...)` or `SearchControls.setReturningAttributes(...)`. Use `AttributesMapper` for small DTOs; use `ContextMapper` when you need the DN; handle optional/multi-valued attributes and enforce ACLs. Projection reduces unnecessary data transfer but **does not replace** filter/index optimization or directory security policies.

### References

- IETF [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): `SearchRequest`, `attributes`, `SearchResultEntry`, `*` and `1.1` selectors.
- IETF [RFC 3673 — LDAP: All Operational Attributes](https://www.rfc-editor.org/rfc/rfc3673): `+` selector for operational attributes.
- IETF [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): LDAP filter syntax and escaping.
- Spring LDAP API: [`LdapQueryBuilder`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/LdapQueryBuilder.html) and [`LdapTemplate`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html).
- Spring LDAP API: [`AttributesMapper`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/AttributesMapper.html), [`ContextMapper`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/ContextMapper.html).
- Oracle Java SE: [`SearchControls`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/SearchControls.html), [`Attribute`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/Attribute.html).
