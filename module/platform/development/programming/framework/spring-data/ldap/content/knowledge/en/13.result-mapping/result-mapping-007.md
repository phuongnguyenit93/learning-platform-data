# Preserving the Entry DN in Mapping Results

In **SPRING_DATA_LDAP**, a Java application accesses an LDAP directory service using Spring Data LDAP repositories or `LdapTemplate`. A directory organizes entries in a hierarchical tree, where each entry is identified by a **DN** (*Distinguished Name*) and associated with `objectClass`, schema, and attributes. During searches, developers often map `uid`, `cn`, and `mail` into a DTO. However, if the DTO drops the DN, the application may **read the right person without knowing exactly which entry to act on next**.

For example, a directory search screen looks up `uid=lan`. One user may live at `uid=lan,ou=employees,dc=example,dc=org`, while another lives at `uid=lan,ou=partners,dc=example,dc=org`. Both results share the same `uid` yet have **different DNs**. If you only return the username and reconstruct the DN under a fixed container, subsequent operations like viewing details, updating email, or adding group membership can target the wrong entry.

This lesson belongs to the **Result Mapping** chapter and focuses on **preserving the exact DN of the matched entry** in Spring LDAP results, distinguishing relative vs. full DNs, using `ContextMapper`, `DirContextOperations`, and ODM `@Id`, and testing that identity information is preserved even when projecting a subset of attributes.

After this lesson, you will be able to:

- Explain why a DN differs from `uid`, `cn`, and ordinary attribute names.
- Know when `AttributesMapper` is insufficient and `ContextMapper` is required.
- Read `ctx.getDn()` and `ctx.getNameInNamespace()` accurately relative to `ContextSource.base`.
- Design DTOs carrying both display fields and entry identifiers without confusing relative DNs with full DNs.
- Use the captured DN for `lookup`, `modifyAttributes`, `rename`, and `groupOfNames.member` when appropriate.
- Understand limitations around entry renames, multiple directories/replicas, referrals, ACLs, and sensitive data.
- Write unit and integration tests verifying DN preservation and preventing mis-targeted operations.

## 1. What does an LDAP search result contain besides Attributes?

A sample entry:

```ldif
dn: uid=lan,ou=employees,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

The entry's DN is:

```text
uid=lan,ou=employees,dc=example,dc=org
```

In RFC 4514 string form, a DN consists of comma-separated **RDNs** (*Relative Distinguished Names*), with the most specific RDN on the left. It represents **the entry's location/name in the LDAP namespace**, whereas attributes like `uid` or `cn` hold the entry's data.

A query has three independent parts:

```text
ContextSource.base = dc=example,dc=org
Search base        = ou=employees
Search filter      = (&(objectClass=inetOrgPerson)(uid=lan))
Returning attrs    = uid,cn,mail

Server finds entries by base/scope/filter
               |
               v
SearchResultEntry:
  objectName = uid=lan,ou=employees,dc=example,dc=org
  attributes = {uid=lan, cn=Lan Nguyen, mail=lan@example.org}
               |
               v
Mapper -> DTO containing data + entry DN
```

Per the LDAP protocol, **the entry name and the attribute set are two separate parts** of `SearchResultEntry`. A client requesting only `uid`, `cn`, and `mail` still receives **the entry name** in the result metadata. You do not need to add `dn` to the returning attributes list to retrieve that name. See RFC 4511 and the Spring LDAP API links at the end of this lesson.

### 1.1. Why not build the DN from display attributes?

Two entries can easily look like:

```ldif
dn: uid=lan,ou=employees,dc=example,dc=org
uid: lan
cn: Lan Nguyen

dn: cn=Lan Nguyen,ou=contractors,dc=example,dc=org
uid: lan
cn: Lan Nguyen
```

These are **illustrative LDIF snippets**, not complete import files since they omit `objectClass` and required attributes. They show:

| Attribute/identifier | Employee entry | Contractor entry |
|---|---|---|
| `uid` | `lan` | `lan` |
| `cn` | `Lan Nguyen` | `Lan Nguyen` |
| RDN | `uid=lan` | `cn=Lan Nguyen` |
| Parent DN | `ou=employees,dc=example,dc=org` | `ou=contractors,dc=example,dc=org` |
| Full DN | `uid=lan,ou=employees,dc=example,dc=org` | `cn=Lan Nguyen,ou=contractors,dc=example,dc=org` |

If the program uses `"uid=" + uid + ",ou=employees,..."` to reconstruct DNs for every result, the second entry is mapped incorrectly. Even when an organization enforces a fixed RDN convention, **the DN returned from the actual search result** remains the authoritative source for the lookup that just ran.

## 2. Comparing AttributesMapper and ContextMapper

Spring LDAP offers two common interfaces for converting LDAP search results into Java objects:

| Criterion | `AttributesMapper<T>` | `ContextMapper<T>` |
|---|---|---|
| Mapper receives | `javax.naming.directory.Attributes` | A context object, typically `DirContextAdapter` |
| Reading `cn`, `mail` | `attrs.get("cn")`, `attrs.get("mail")` | `ctx.getStringAttribute("cn")`, `ctx.getStringAttribute("mail")` |
| Reading DN from result metadata | **Not directly** | **Yes**, via `DirContextOperations` |
| Can capture relative name | Not present in `Attributes` | `ctx.getDn()` |
| Can capture name in LDAP namespace | Not from raw `Attributes` | `ctx.getNameInNamespace()` |
| Best suited for | DTOs needing only attributes | DTOs needing attributes **and DN**, or working with `DirContextAdapter` |

Example reading only attributes:

```java
AttributesMapper<PersonCard> mapper = attrs ->
        new PersonCard(
                (String) attrs.get("uid").get(),
                (String) attrs.get("cn").get());
```

If `PersonCard` holds only `uid` and `cn`, once the mapper returns, **the entry's DN from the result** is lost. `AttributesMapper` cannot infer the exact DN when names are not guaranteed to follow `uid`. Notably, `attrs.get("dn")` usually returns `null` because **`dn` is not a standard attribute always included in `Attributes`**.

Some servers expose attributes like `distinguishedName` (e.g., Active Directory environments), but that is backend/schema-specific behavior, **not a portable substitute** for the search result's DN metadata.

**Selection rule:** if the DTO will be used to open a detail view, create group links, update/delete/rename a specific entry, or verify identity across multiple OUs, choose `ContextMapper` from the start.

## 3. Reading the DN properly via DirContextOperations

When `ContextSource` uses the default `DefaultDirObjectFactory`, Spring LDAP builds a `DirContextAdapter` for each found entry. `ContextMapper<T>` receives that object, which you can cast to `DirContextOperations` to access both attributes and names.

Short example:

```java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

ContextMapper<String> dnMapper = source -> {
    DirContextOperations ctx = (DirContextOperations) source;
    return ctx.getDn().toString();
};
```

Here `ctx.getDn()` returns a `javax.naming.Name`, typically an `LdapName`. **Per current Spring LDAP Javadoc, it is the DN relative to `ContextSource`'s base path**, not automatically the directory-wide full DN.

### 3.1. Relative DN vs. full DN

Given configuration:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=reader,ou=service,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

and entry `uid=lan,ou=employees,dc=example,dc=org`:

| API | Example output | Purpose |
|---|---|---|
| `ctx.getDn()` | `uid=lan,ou=employees` | Name **relative to `dc=example,dc=org`**; used in many `LdapTemplate` calls |
| `ctx.getNameInNamespace()` | `uid=lan,ou=employees,dc=example,dc=org` | Entry's name in the LDAP namespace; usually the **full DN** |
| `ctx.getStringAttribute("uid")` | `lan` | Value of login attribute, **not** a DN |
| Query search base | `ou=employees` | Search subtree, **not necessarily** identical to the entry's parent DN |

A crucial distinction: **`DirContextAdapter`'s relative DN is relative to the base managed by the context source**, not simply "the remainder below the search base". If the query uses `.base("ou=employees")` and the context base is `dc=example,dc=org`, the result is `uid=lan,ou=employees`, not just `uid=lan`.

When the full DN is needed, `getNameInNamespace()` is the first API to check. Verify its output against your actual backend/provider and topology, especially when **referrals, aliases, or multiple naming contexts** are involved. A full DN still **excludes the LDAP server hostname/port**; a DN and an LDAP URL are different identifiers.

### 3.2. Keeping both forms in a DTO

A clean DTO suitable for REST APIs or internal layers can hold:

**`PersonSearchHit.java`**

```java
package com.example.ldap;

public record PersonSearchHit(
        String relativeDn,
        String fullDn,
        String uid,
        String displayName,
        String email
) {}
```

The two fields `relativeDn` and `fullDn` have **different contracts**; do not collapse both into a vague `id` field if the system uses multiple context bases. In DTOs serialized to JSON, strings are more convenient than storing a potentially mutable `Name`. When executing an LDAP operation, **parse it back into an `LdapName`**, verify scope, and choose the right DN form for the target API.

If the application only uses the DN internally, it can also retain a copy of `Name`. However, `Name` has **mutable** implementations; when caching or sharing across threads, defensively copy or wrap it so another layer cannot mutate the stored RDNs.

## 4. Complete example: searching users and keeping the DN in a DTO

Suppose an LDAP directory uses `dc=example,dc=org` as its connection base and stores `inetOrgPerson` users under `ou=employees`. Java 17+ supports `record`, and Spring LDAP provides `AbstractContextMapper<T>`.

**`PersonDirectorySearch.java`**

```java
package com.example.ldap;

import java.util.List;

import javax.naming.Name;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.AbstractContextMapper;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Repository;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Repository
public class PersonDirectorySearch {

    private final LdapTemplate ldapTemplate;

    public PersonDirectorySearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public static final ContextMapper<PersonSearchHit> PERSON_MAPPER =
            new AbstractContextMapper<>() {
                @Override
                protected PersonSearchHit doMapFromContext(
                        DirContextOperations ctx) {

                    String uid = required(ctx, "uid");
                    String cn = required(ctx, "cn");

                    return new PersonSearchHit(
                            ctx.getDn().toString(),
                            ctx.getNameInNamespace(),
                            uid,
                            cn,
                            ctx.getStringAttribute("mail"));
                }
            };

    public List<PersonSearchHit> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery ldapQuery = query()
                .base("ou=employees")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail")
                .countLimit(100)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(ldapQuery, PERSON_MAPPER);
    }

    public PersonSearchHit findByRelativeDn(Name relativeDn) {
        return ldapTemplate.lookup(
                relativeDn,
                new String[]{"uid", "cn", "mail"},
                PERSON_MAPPER);
    }

    private static String required(DirContextOperations ctx, String attr) {
        String value = ctx.getStringAttribute(attr);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Entry is missing attribute to map: " + attr);
        }
        return value;
    }
}
```

In the class above:

1. `PERSON_MAPPER` uses `AbstractContextMapper` so `doMapFromContext(DirContextOperations ctx)` receives the typed context directly without manual casting from `Object`.
2. `ctx.getDn().toString()` stores the name relative to `ContextSource.base`.
3. `ctx.getNameInNamespace()` stores the entry's full name in the namespace.
4. `.attributes("uid", "cn", "mail")` requests **only the attributes needed for mapping**; DN metadata remains available through the context mapper.
5. `.where("uid").is(uid)` builds the condition and handles filter value escaping via the Spring LDAP API. Never concatenate `"(uid=" + uid + ")"` from untrusted input.
6. `.countLimit(100)` only caps returned entries per search; it is **not** a paging mechanism.
7. `findByUid` returns a `List` because a login may not be unique across branches/tenants if the directory does not enforce uniqueness across the application's scope.
8. `findByRelativeDn` uses the `lookup(Name, String[], ContextMapper)` overload, demonstrating you can **request only three attributes** while still preserving the DN.

Example usage:

```java
List<PersonSearchHit> results = directorySearch.findByUid("lan");

for (PersonSearchHit hit : results) {
    System.out.println(hit.uid());
    System.out.println(hit.displayName());
    System.out.println(hit.relativeDn());
    System.out.println(hit.fullDn());
}
```

Never log real DNs in production as `System.out.println` illustrates here. DNs can leak account names, departments, OUs, and internal structure. Use appropriate log levels, redaction, or correlation IDs.

### 4.1. Writing a ContextMapper lambda directly

Extending `AbstractContextMapper` is not mandatory:

```java
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

ContextMapper<PersonSearchHit> mapper = value -> {
    DirContextOperations ctx = (DirContextOperations) value;
    return new PersonSearchHit(
            ctx.getDn().toString(),
            ctx.getNameInNamespace(),
            ctx.getStringAttribute("uid"),
            ctx.getStringAttribute("cn"),
            ctx.getStringAttribute("mail"));
};
```

This achieves the same data mapping, though the lambda omits required-attribute checks and requires a manual cast. `AbstractContextMapper` handles the cast for you. Both assume `ContextSource` uses a compatible `DirObjectFactory` (by default `DefaultDirObjectFactory`, producing `DirContextAdapter`). If your system replaces the factory and no longer returns `DirContextOperations`, adapt the mapper rather than casting blindly.

## 5. Attribute projections still preserve the DN

Many developers assume they must return all attributes to get the DN. That is false: **an LDAP `SearchResultEntry` carries the entry name separately**.

```text
filter  = (uid=lan)
attrs   = [uid, cn, mail]
output  = {
  relativeDn: "uid=lan,ou=employees",
  fullDn:     "uid=lan,ou=employees,dc=example,dc=org",
  uid:        "lan",
  name:       "Lan Nguyen",
  email:      "lan@example.org"
}
```

There is no need for:

```java
// No need to add "dn" to the returning attributes list.
// .attributes("uid", "cn", "mail", "dn")
```

Adding `dn` usually achieves nothing because it is not a regular user attribute. If you use `AttributesMapper` and query `distinguishedName` on another LDAP server, it might work by accident on that vendor while remaining **non-portable**.

| Data needed | Mapping choice |
|---|---|
| `cn`, `mail`, no further entry operations | `AttributesMapper` is usually sufficient |
| `cn`, `mail`, and DN to open a detail page | `ContextMapper` |
| DN only / counting entries | `ContextMapper` with minimal projection or `1.1` per API/server capability |
| Full LDAP entity with identity | ODM `@Id` of type `Name` |
| Operational attributes like `entryUUID` | Request explicitly per schema/ACL; not included in `*` by default |

To keep payloads lean, still request only `uid`, `cn`, and `mail` when a screen uses only those three fields. **The DN is not security-free**: even though it is not in returning attributes, it may still expose internal hierarchy that should be restricted.

### 5.1. Missing attributes do not make an entry anonymous

Suppose an LDAP server denies `mail` due to ACLs; the mapper can still receive:

```text
relativeDn = uid=lan,ou=employees
fullDn     = uid=lan,ou=employees,dc=example,dc=org
uid        = lan
cn         = Lan Nguyen
mail       = null
```

The entry's DN is still known from the result; **the absence of `mail` does not mean an email definitely does not exist**. It may be absent because it was not requested, does not exist, or is hidden by ACLs. The mapper pattern above treats `mail` as optional while requiring `uid` and `cn` per the DTO contract.

## 6. Using the returned DN for lookup instead of guessing

Once a user selects a search result, the service may need to look up that exact entry's details:

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

PersonSearchHit selected = results.get(0);

// Use only after the service has verified authorization and trust boundaries.
Name target = new LdapName(selected.relativeDn());

PersonSearchHit detail = directorySearch.findByRelativeDn(target);
```

**Important:** the snippet above assumes `selected` came from a DAO within the same request/trust boundary. If a client submits `relativeDn` over HTTP, never treat it as "verified" solely because it parses into an `LdapName`. Verify authorization, tenant, allowed subtree, and current entry state.

### 6.1. Avoiding double base DN concatenation

With `ContextSource.base=dc=example,dc=org`:

```text
Relative DN (for LdapTemplate):
  uid=lan,ou=employees

Full DN (for LDAP references):
  uid=lan,ou=employees,dc=example,dc=org
```

Do not pass a full DN to an API that interprets `Name` as **relative to the base** without checking its contract. Depending on how the provider/context joins paths, it can produce an invalid path:

```text
uid=lan,ou=employees,dc=example,dc=org,dc=example,dc=org
```

Conversely, if `ContextSource.base` is already `ou=employees,dc=example,dc=org`, `ctx.getDn()` will simply be `uid=lan`. That is not data loss; it is a **coordinate shift** for relative DNs. Document which base corresponds to each DAO/repository.

### 6.2. Reconstructing a full DN from a trusted base

If a target API only exposes a relative DN and you hold a trusted `base` from configuration, combine them with **`Name` objects**, not arbitrary string concatenation:

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.springframework.ldap.support.LdapNameBuilder;

LdapName contextBase = new LdapName("dc=example,dc=org");
Name relativeDn = new LdapName("uid=lan,ou=employees");

LdapName fullDn = LdapNameBuilder.newInstance(contextBase)
        .add(relativeDn)
        .build();

// uid=lan,ou=employees,dc=example,dc=org
```

This is an ideal use case for `LdapNameBuilder.add(Name)`. Never pass unvalidated user input into `add(String)` as a raw DN segment; for **dynamic RDN values**, use `add("uid", rawUid)` so the library escapes it properly.

Spring LDAP also provides mechanisms to inject the base path into Spring-managed beans via `BaseLdapNameAware` and `BaseLdapPathBeanPostProcessor` when reusing the base across services. With multiple `ContextSource` instances, target the right source explicitly; never combine a DN with another directory's base.

## 7. Using the full DN in group membership attributes

In the `groupOfNames` schema, the `member` attribute holds **the DN referencing a user**, not a username string:

```ldif
dn: cn=app_readers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: app_readers
member: uid=lan,ou=employees,dc=example,dc=org
```

After searching for a user and adding them to a group, use **the preserved full DN** from the search result:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

void addToReadersGroup(
        LdapTemplate ldapTemplate, PersonSearchHit person) {

    // Target group is named relative to ContextSource.base.
    Name groupRelativeDn = LdapNameBuilder.newInstance("ou=groups")
            .add("cn", "app_readers")
            .build();

    // The member value is the user's full DN.
    ModificationItem addMember = new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("member", person.fullDn()));

    ldapTemplate.modifyAttributes(
            groupRelativeDn, new ModificationItem[]{addMember});
}
```

In this example:

- `groupRelativeDn` points to the group under the current base.
- `person.fullDn()` supplies the value of **the `member` attribute**, which has DN syntax.
- Do not use `person.relativeDn()` as the `member` value when the schema expects a full DN.
- Do not use `person.uid()` as a `groupOfNames` member; that violates the schema.
- If the directory uses `posixGroup.memberUid`, the expected value is a **login ID**, not a DN—adapt your model to the actual schema rather than reusing `groupOfNames` code verbatim.

**Safety conditions:** before modifying membership, verify the entry belongs to a trusted directory/tenant, the group resides in an allowed branch, and the caller is authorized to manage groups. The LDAP server must still enforce ACLs and schema. If the user's DN changes between reading and updating the group, the `member` reference can become stale; preserving a DN does not create a cross-entry transaction.

## 8. Modifying attributes or renaming using the preserved DN

When updating the email of a selected entry, do not search again by `uid` and blindly pick the first result:

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

void changeEmail(
        LdapTemplate ldapTemplate, PersonSearchHit selected,
        String newEmail) throws Exception {

    Name target = new LdapName(selected.relativeDn());

    ModificationItem replaceMail = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", newEmail));

    ldapTemplate.modifyAttributes(
            target, new ModificationItem[]{replaceMail});
}
```

This illustrates a DN flow **controlled by the application**. In production, add email validation, authorization, tenant boundary checks, identity verification, and conflict handling. **Saving the DN does not prevent race conditions**: another request could change the email, delete, or rename the entry before this operation executes on the server.

### 8.1. Renaming changes the DN

Example:

```text
Before:
  uid=lan,ou=employees,dc=example,dc=org

RDN rename:
  uid=lan.nguyen,ou=employees,dc=example,dc=org

Or OU move:
  uid=lan,ou=contractors,dc=example,dc=org
```

`LdapTemplate.rename(oldRelativeDn, newRelativeDn)` updates the DN on the server as supported by the provider/backend. After a rename:

- DTOs holding `oldRelativeDn` can no longer look up the entry.
- Group `member` attributes referencing the old DN may remain stale if the server lacks a referential-integrity plugin.
- Links or caches keyed by DN require invalidation.
- If user identity must survive renames, a DN **is not a permanent key**.

Some servers provide more stable identifiers, such as `entryUUID` (LDAP servers supporting that operational attribute) or `objectGUID` (Active Directory). These attributes are typically operational or vendor-specific—you must **request them explicitly, check ACLs, and understand their semantics**, rather than assuming `.attributes("*")` includes them. Even when using them as business identities, you still need the current DN as **the address for LDAP operations**.

## 9. Spring Data LDAP ODM: @Id stores the DN

Beyond `LdapTemplate`, Spring Data LDAP repositories use **Object-Directory Mapping (ODM)**. Per the Spring Data LDAP documentation, an entity annotated with `@Entry` can declare an `@Id` field of type `javax.naming.Name` to store the DN.

**`PersonEntry.java`**

```java
package com.example.ldap;

import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
        base = "ou=employees",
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

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getSurname() { return surname; }
    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

**`PersonRepository.java`**

```java
package com.example.ldap;

import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
}
```

`LdapRepository<T>` takes **a single type parameter** and uses `Name` as the ID; do not write `LdapRepository<PersonEntry, Long>` as in JPA. `@Id` here must be the **Spring LDAP ODM** annotation, not `jakarta.persistence.Id` or another datastore's `@Id`.

Once the repository reads an entry, the entity's `dn` field stores the name per Spring LDAP's **mapping/base conventions** under the active configuration. Before passing it elsewhere or comparing it to `groupOfNames.member`, verify whether it is a **relative or full DN**; do not assume `person.getDn().toString()` always includes `dc=example,dc=org`.

`@DnAttribute` can map an individual DN component to a Java property, such as `uid` from the RDN, but **does not replace `@Id Name`** when the full DN path is needed. Follow your ODM version's `@DnAttribute` rules, especially for entries with multiple RDNs or multi-valued RDNs.

### 9.1. When to use ODM vs. ContextMapper?

| Need | Option to consider |
|---|---|
| Entities with repository read/save lifecycle | ODM `@Entry` + `@Id Name` |
| Reading a few attributes into a DTO while keeping the DN | `LdapTemplate.search(query, ContextMapper)` |
| Returning lightweight search hits without saving entities | Dedicated `PersonSearchHit` DTO |
| Updating a specific attribute on a selected DN | `LdapTemplate.modifyAttributes` with `ModificationItem` |
| Full DN needed for group membership | `getNameInNamespace()` or combining with a trusted base |

**Write warning:** never take a DTO containing only `uid`/`cn`/`mail`, copy it into an ODM entity, and call `repository.save(...)` without knowing how the mapper handles absent attributes. Doing so can drop or alter unloaded attributes. Read projections and write entities should have distinct contracts, especially on entries with `objectClass` and multi-valued attributes.

## 10. Comparing DNs structurally instead of using arbitrary strings

DNs follow RFC 4514 syntax. Commas, plus signs, equals signs, backslashes, and special whitespace can appear inside **RDN values** and are escaped in string form:

```text
uid value:
  lan,team

Displayed DN:
  uid=lan\,team,ou=employees,dc=example,dc=org
```

Incorrect:

```java
String rawUid = "lan,team";
String guessedDn = "uid=" + rawUid + ",ou=employees,dc=example,dc=org";
// A parser may interpret the comma in the input as an RDN separator.
```

Correct when the location is **already known**:

```java
import javax.naming.ldap.LdapName;
import org.springframework.ldap.support.LdapNameBuilder;

String rawUid = "lan,team";
LdapName safelyBuilt = LdapNameBuilder
        .newInstance("dc=example,dc=org")
        .add("ou", "employees")
        .add("uid", rawUid)
        .build();
```

However, in **result mapping**, the best approach is still to retain **the server-returned DN** via `ContextMapper` instead of rebuilding it solely from `uid` when you cannot be certain of the tree's naming rules.

### 10.1. Verifying a DN belongs to a trusted branch

When checking whether a received full DN falls inside an allowed subtree, parse its structure:

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

LdapName expectedBranch =
        new LdapName("ou=employees,dc=example,dc=org");
LdapName userFullDn =
        new LdapName("uid=lan,ou=employees,dc=example,dc=org");

boolean inside = userFullDn.startsWith(expectedBranch);
// true: Name is matched starting from the least specific components.
```

Never use `fullDnString.endsWith("dc=example,dc=org")` as a security boundary. DN strings can be escaped in multiple ways, vary in whitespace/casing, and cannot be reliably matched structurally with `String.endsWith`.

In `LdapName`, `startsWith` compares RDNs starting from the least specific component; this can feel **counterintuitive** when viewing string DNs whose leaf is on the left. Even when a DN falls inside an allowed branch, **authorization in the service and LDAP ACLs are still mandatory**. DN parsing does not verify whether the caller is allowed to modify the entry.

### 10.2. Stripping a base suffix with Name instead of substring

Suppose a full DN comes from **a trusted source**, while an `LdapTemplate` call expects a DN relative to `dc=example,dc=org`:

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

Name fullDn = new LdapName(
        "uid=lan,ou=employees,dc=example,dc=org");
Name configuredBase = new LdapName("dc=example,dc=org");

if (!fullDn.startsWith(configuredBase)) {
    throw new IllegalArgumentException(
            "Entry does not belong to the configured naming context");
}

Name relativeDn = fullDn.getSuffix(configuredBase.size());
// uid=lan,ou=employees
```

This conversion is **only appropriate when the target context's base is known with certainty**. With referrals or multiple naming contexts, source and target bases may differ. Never strip a suffix from a DN belonging to another directory and send it to the current server.

## 11. A single DN does not cover every kind of identity

A DN answers **"where does this entry live in the directory?"**, not every question about durable identity:

| Identifier | Purpose | Can it change? |
|---|---|---|
| `uid` | User's login attribute | May change or collide across OUs depending on policy |
| `cn` | Display name or naming attribute | May change, not always unique |
| DN | Entry locator in the LDAP namespace | **Changes on rename/move** |
| `entryUUID` | Server-assigned ID (operational) | Usually more stable than DN, backend dependent |
| `objectGUID` | Active Directory-specific ID | Has AD-specific semantics |
| LDAP server/tenant identifier | Identifies directory authority | Needed when connecting to multiple LDAP servers/domains |

When storing references outside LDAP (e.g., an approval workflow database), storing `fullDn` alone does not guarantee accuracy after a rename or OU move. You may need a `directoryId + stableEntryId` pair and a service resolving it to the **current DN**. Even then, when calling JNDI Modify/Delete, the application still needs **the DN address expected by the target server**.

**Referrals:** when a search crosses a referral, results may belong to the referred naming context/server depending on how the provider follows referrals. `DirContextOperations` provides `isReferral()` and `getReferralUrl()` in certain code paths. If your environment uses referrals, track **LDAP endpoint + naming context + full DN** before using a result for writes; never treat `fullDn` alone as a unique key across independent directories.

## 12. Security and designing APIs that return DTOs with DNs

A DN may reveal:

- Usernames, departments, locations, or organizational unit (OU) structure.
- Administrative, service, system, or tenant branches.
- RDNs containing sensitive values under directory naming conventions.

Therefore, an API returning `fullDn` is often unsuitable for public frontends. Separate internal and external models:

```text
Internal DTO:
  relativeDn, fullDn, uid, cn, mail
                 |
                 | Authorization + redaction
                 v
Public DTO:
  opaqueId, displayName, permitted email
```

When a user clicks `opaqueId`, the backend resolves an authorized mapping to the current DN. Never let clients submit arbitrary DNs for a service with a privileged bind account to pass directly into `lookup`/`modifyAttributes`. Even when parsed with `LdapName`, **DN traversal into unauthorized branches** remains an authorization risk if base and ACL checks are skipped.

Principles:

1. Query only branches the caller is authorized to view.
2. Expose DNs through an API **only when genuinely required by business logic**, following data minimization.
3. If using a DN in HTTP routes, apply proper URI encoding; never paste raw RFC 4514 strings into URLs.
4. Never attach full DNs to metric tags, unprotected logs, or browser-facing error messages.
5. Enforce both LDAP server ACLs and application authorization on reads and writes.
6. Use `LdapNameBuilder.add(attribute, rawValue)` for dynamic RDNs; never confuse **DN escaping** with **LDAP filter escaping**.
7. If caching, key entries by directory/base/tenant and invalidate on renames and deletes.

**Key takeaway:** preserving the result's DN is **for targeting the exact entry**, not for granting implicit authorization on that entry.

## 13. Unit testing whether a mapper preserves the DN

You do not need an LDAP server to verify that a mapper captures both name forms. `DirContextAdapter` has a constructor taking `Attributes`, a relative DN, and a base DN:

**`PersonMapperTest.java`**

```java
package com.example.ldap;

import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.ldap.LdapName;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PersonMapperTest {

    @Test
    void preservesBothRelativeAndFullDn() throws Exception {
        Attributes attrs = new BasicAttributes(true);
        attrs.put(new BasicAttribute("uid", "lan"));
        attrs.put(new BasicAttribute("cn", "Lan Nguyen"));
        attrs.put(new BasicAttribute("mail", "lan@example.org"));

        LdapName relative =
                new LdapName("uid=lan,ou=employees");
        LdapName contextBase =
                new LdapName("dc=example,dc=org");

        DirContextAdapter adapter =
                new DirContextAdapter(attrs, relative, contextBase);

        PersonSearchHit result =
                PersonDirectorySearch.PERSON_MAPPER
                        .mapFromContext(adapter);

        assertEquals("uid=lan,ou=employees", result.relativeDn());
        assertEquals(
                new LdapName(
                        "uid=lan,ou=employees,dc=example,dc=org"),
                new LdapName(result.fullDn()));
        assertEquals("lan", result.uid());
        assertEquals("Lan Nguyen", result.displayName());
        assertEquals("lan@example.org", result.email());
    }
}
```

This unit test verifies the **mapping logic** of `ContextMapper` using a mock context adapter. It does not prove a real directory returns the expected DN across searches, referrals, or ACLs—that requires integration testing. Comparing `LdapName` structurally is much more reliable than comparing escaped/cased string variants.

### 13.1. Testing special characters in RDNs

When a UID contains a comma, a proper mapper **must not split it into an extra RDN**. You can verify:

```java
import javax.naming.ldap.LdapName;
import org.springframework.ldap.support.LdapNameBuilder;

LdapName full = LdapNameBuilder
        .newInstance("dc=example,dc=org")
        .add("ou", "employees")
        .add("uid", "lan,team")
        .build();

assertEquals(4, full.size());
assertEquals("lan,team",
        full.getRdn(full.size() - 1).getValue());
```

If a value containing a comma gets parsed as a fifth RDN, the code is using unsafe DN string concatenation. `LdapName` models RDNs structurally; checking the RDN count and leaf value is stronger evidence than simply asserting `String.contains("\\,")`.

## 14. Integration testing with a real LDAP directory

Set up an LDAP test directory, for instance:

```ldif
dn: ou=employees,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: employees

dn: uid=lan,ou=employees,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

The fixture assumes `dc=example,dc=org` already exists. `ContextSource.base` is set to `dc=example,dc=org` and the bind identity has read permission on `ou=employees`.

**`PersonDirectorySearchIT.java`**

```java
package com.example.ldap;

import java.util.List;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class PersonDirectorySearchIT {

    @Autowired
    PersonDirectorySearch directorySearch;

    @Test
    void searchKeepsExactEntryDn() throws Exception {
        List<PersonSearchHit> results =
                directorySearch.findByUid("lan");

        assertEquals(1, results.size());
        PersonSearchHit hit = results.get(0);

        assertEquals(
                new LdapName("uid=lan,ou=employees"),
                new LdapName(hit.relativeDn()));

        assertEquals(
                new LdapName(
                        "uid=lan,ou=employees,dc=example,dc=org"),
                new LdapName(hit.fullDn()));

        assertEquals("lan", hit.uid());
        assertEquals("Lan Nguyen", hit.displayName());

        PersonSearchHit reread = directorySearch.findByRelativeDn(
                new LdapName(hit.relativeDn()));
        assertEquals(
                new LdapName(hit.fullDn()),
                new LdapName(reread.fullDn()));
    }
}
```

This test requires a real, embedded, or Testcontainers LDAP server populated with matching data and permissions. **Do not assume** `@SpringBootTest` automatically starts an LDAP server. If the server uses aliases/referrals, replication, or routing across multiple naming contexts, expand the scenarios before assuming all DNs match the fixture shape.

### 14.1. Scenario matrix to verify

| Scenario | Expected outcome |
|---|---|
| Search under `ou=employees`, context base `dc=example,dc=org` | `relativeDn` includes `ou=employees`; `fullDn` includes the full suffix |
| Change context base to `ou=employees,dc=example,dc=org` | Relative DN adjusts cleanly to match the new base |
| Request only `uid`, `cn`, `mail` | DTO still receives the DN without requesting a `dn` attribute |
| Two entries with identical `uid` in two OUs | DTOs keep two distinct DNs; never collapsed by login |
| Entry whose `cn` differs from its RDN | Server-returned DN is preserved rather than rebuilt from `cn` |
| RDN containing `,`, `+`, or `\\` | Mapper never splits RDNs with `String.split` |
| LDAP omits `mail` | DTO has `null` email while preserving the DN |
| LDAP omits `cn` due to ACL/schema | Mapper throws per contract instead of silently returning an unidentified display object |
| Search hits size limit/referral | Never treat a partial list as the entire directory |
| Entry renamed after search | Lookup via old DN fails or points elsewhere; refresh required |
| Add user to `groupOfNames.member` | Uses full DN; server enforces syntax/ACL |
| User outside allowed branch | Service rejects request before lookup/modify |
| Spring Data LDAP repository `@Id Name` | DN aligns with mapping and `ContextSource.base` |
| DN came from referral or another directory | Never send it to a context source targeting the wrong endpoint |

### 14.2. Testing permissions and DN changes

In tests with write permissions:

1. Create a new entry under a dedicated test OU using `LdapNameBuilder`.
2. Search and store both relative and full DNs in the DTO.
3. Update an attribute via `modifyAttributes` using the DTO's relative DN.
4. Change the RDN or move OUs using `rename` as supported by the server.
5. Confirm the old DN no longer locates the entry; search again and receive the new DN.
6. Verify group memberships or external caches follow your update/reconciliation policy.
7. Test with an account lacking rename/modify permissions; the server must reject it.

Run these scenarios **only against a test directory**—never run write or rename operations against production merely to verify a mapper.

## 15. Common bugs when dropping the DN

| Symptom | Cause | Fix |
|---|---|---|
| Search returns user, but detail page fails to open | DTO only captured `uid`/`cn` | Use `ContextMapper`, retain `relativeDn`/`fullDn` |
| `attrs.get("dn")` returns `null` | DN is `SearchResultEntry` metadata, not a regular user attribute | Use `DirContextOperations.getDn()` |
| Modify fails with `NameNotFoundException` | Passed full DN where relative DN was expected, or entry moved | Verify `ContextSource.base` and current DN |
| Group has `member`, yet membership isn't recognized | Stored relative DN or username instead of full DN | Store full DN per `groupOfNames` schema |
| Two results with same `uid` overwrite each other in a Map | Used `uid` as key when it is not unique in scope | Use proper identity and manage DN/tenant |
| DN from `ctx.getDn()` lacks suffix | It is relative to the context base | Use `getNameInNamespace()` or join with a trusted base |
| DN from `getNameInNamespace()` looks unexpected in referral | Different naming context/provider | Inspect endpoint/referral and test mapping |
| `ClassCastException` using `ContextMapper` | Custom `DirObjectFactory` does not return `DirContextOperations` | Fix factory/mapper or use default configuration |
| Entry renamed, yet cache still points to old DN | DN is a mutable locator | Invalidate cache; use a stable ID if needed |
| Wrong group/entry targeted with special characters | String concatenation or splitting of DNs | Use `LdapName` and `LdapNameBuilder` |
| Having a DN allows modifying any entry | Missing authorization and LDAP ACLs | Enforce tenant/subtree/role checks and server permissions |
| Full DNs of all users written to logs | Lack of data minimization | Redact or omit sensitive DNs from logs/metrics |

Never suppress errors by catching all `Exception`s and returning `List.of()`: that disguises network failures, permission denials, invalid DNs, referrals, or mapper bugs as "user not found".

## 16. Practice exercise

1. Write a `ContextMapper<PersonSearchHit>` using `DirContextOperations` to return `relativeDn`, `fullDn`, `uid`, `cn`, and `mail`.
2. Configure `ContextSource.base=dc=example,dc=org`; search under `ou=employees` and verify the relative DN retains `ou=employees`.
3. Add another entry `uid=lan,ou=partners,dc=example,dc=org` and widen the search base to cover both OUs; verify the results retain **two distinct DNs**.
4. Create an entry with RDN `uid=lan\,team` via the builder and confirm `LdapName.getRdn(...).getValue()` equals `lan,team`.
5. Switch the DTO to `AttributesMapper` and compare: how would you still reliably capture the entry's exact DN from results?
6. Use the mapped full DN as a `groupOfNames.member` value in a test directory; contrast that with passing the relative DN to `LdapTemplate.modifyAttributes`.
7. Rename an entry in the test directory, re-query the new DN, and identify where cache invalidation is required.
8. Add a public REST DTO using an opaque ID instead of exposing full DNs to clients; specify how authorization runs when the backend resolves the ID to a DN.
9. Use ODM `@Entry`/`@Id Name` to read the same entry and compare its DN against `ContextMapper` under the same context base.

## 17. Self-check questions

1. Why are `uid` or `cn` not always enough to reconstruct the DN of a matched entry?
2. How do `AttributesMapper` and `ContextMapper` differ in their ability to preserve the entry name?
3. With `ContextSource.base=dc=example,dc=org`, what name forms do `ctx.getDn()` and `ctx.getNameInNamespace()` return?
4. Is `ctx.getDn()` relative to the search base `ou=employees` or to `ContextSource`'s base?
5. Why does `.attributes("uid", "cn", "mail")` still allow `ContextMapper` to read the DN?
6. Why is `attrs.get("dn")` not a portable LDAP way to obtain the DN?
7. Which DN form should be stored in `groupOfNames.member`, and which form is typically passed to `LdapTemplate.lookup` with a fixed base?
8. If `ContextSource.base` changes, how does the `relativeDn` field in the DTO change?
9. Why is `LdapName.startsWith(...)` preferable to `String.endsWith(...)` when checking subtrees?
10. When an entry changes its RDN or OU, does the old DN remain a durable identity?
11. What does ODM `@Id Name` provide for Spring Data LDAP entities, and why not use an ID type like `Long`?
12. Does a DTO containing a DN grant permission to modify that entry? What additional checks are required?
13. When a search encounters referrals, why must you track both the endpoint and naming context before using the DN for writes?

**Remember:** whenever LDAP search results must be **looked up again, modified, renamed, or referenced in group memberships**, preserve **the exact DN returned by the server**. `AttributesMapper` receives only attributes, whereas `ContextMapper`/`DirContextOperations` provides `getDn()` (relative to base) and `getNameInNamespace()` (name in the LDAP namespace). In Spring Data LDAP ODM, `@Id Name` stores the entity identifier. A DN is a locator that **can change** on rename or move; always respect context bases, schemas, ACLs, tenants, and directory boundaries, and test against real data rather than guessing DNs from `uid`.

### References

- IETF [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): `SearchResultEntry`, `objectName`, and returned attribute lists.
- IETF [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): RDNs, component order, and DN escaping.
- Spring LDAP Reference — [Simplifying Attribute Access with DirContextAdapter](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html): mapping with `ContextMapper` and `DirContextAdapter`.
- Spring LDAP API — [`DirContextAdapter`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextAdapter.html): `getDn()`, `getNameInNamespace()`, constructors, and reading attributes.
- Spring LDAP API — [`ContextMapper`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/ContextMapper.html), [`AbstractContextMapper`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextMapper.html).
- Spring LDAP API — [`LdapTemplate`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `search(LdapQuery, ContextMapper)` and `lookup(Name, String[], ContextMapper)`.
- Spring LDAP Reference — [Obtaining a Reference to the Base LDAP Path](https://docs.spring.io/spring-ldap/reference/configuration.html): `BaseLdapNameAware` and assembling full DNs from the base path.
- Spring LDAP API — [`LdapNameBuilder`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapNameBuilder.html): working with structured `LdapName` values.
- Spring Data LDAP — [Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html), [Spring Data LDAP Repository Usage](https://docs.spring.io/spring-data/ldap/reference/ldap/usage.html): `@Entry`, `@Id Name`, entity IDs, and mapping.
- Oracle Java SE — [`LdapName`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/LdapName.html), [`Name`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/Name.html).
