# Looking Up an Entry by DN

In **Spring Data LDAP**, Java applications work with user, group, and configuration data as objects, while the actual data resides in a **directory** consisting of LDAP entries organized in a tree. When the exact **Distinguished Name (DN)** of an entry is already known, accessing it directly via **`LdapTemplate.lookup(...)`** is usually more appropriate than an attribute-based search query: you specify the exact entry to read and map the result to the desired Java type.

This lesson in the **LdapTemplate** chapter guides you through reading an LDAP entry by DN: understanding DNs relative to the base, building DNs safely, using `AttributesMapper` or `ContextMapper`, comparing with Spring Data LDAP ODM mapping and repositories, handling not-found cases, checking schema/`objectClass`, securing connections, and writing directory tests.

## 1. What Is a Lookup by DN?

LDAP stores data in a **Directory Information Tree (DIT)**. Each entry has a DN that identifies its name and location in the tree at the time of access. For example:

```text
dc=example,dc=org
└── ou=people
    └── uid=u1001
        ├── objectClass: inetOrgPerson
        ├── cn: An Nguyen
        ├── sn: Nguyen
        ├── uid: u1001
        └── mail: an.nguyen@example.org
```

The full DN of the user entry is:

```text
uid=u1001,ou=people,dc=example,dc=org
```

In that string:

- **`uid=u1001`** is the **Relative Distinguished Name (RDN)** of the user entry under its parent branch.
- **`ou=people`** is the RDN of the people organizational unit entry; **`dc=example,dc=org`** are the components above it.
- A **DN** identifies an entry by its hierarchical path, unlike a location-independent primary key in a relational database.
- **`objectClass`** determines required and allowed attributes according to the schema; `inetOrgPerson` inherits from other classes in the object class hierarchy.

A corresponding entry can be prepared in a test directory using LDIF:

```ldif
dn: uid=u1001,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: u1001
cn: An Nguyen
sn: Nguyen
mail: an.nguyen@example.org
```

A **lookup by DN** call means: "Read the entry currently at this DN and return its attributes." It **differs from a search** ("Find all entries with `uid=u1001`"), because an attribute is not necessarily unique across all LDAP branches. If two entries in two different OUs share the same `uid`, their two DNs remain distinct and can be looked up separately.

> The LDAP protocol does not have a dedicated request type named `LOOKUP`. `lookup` is a JNDI/Spring LDAP API; the LDAP provider may execute it as a base-scoped read/search operation at that DN. Do not infer that "one Java lookup call is guaranteed to be exactly one LDAP packet" when measuring performance.

## 2. Distinguishing Full DNs from DNs Relative to the LDAP Base

In Spring Boot, Spring LDAP connection configuration typically looks like the following (values are illustrative only; do not use directly in production):

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=readonly,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

`spring.ldap.base` specifies the **base DN** of `LdapContextSource`. Operations through `LdapTemplate` generally accept **DNs relative to this base**. With the example above:

| Concept | Value |
|---|---|
| Context base DN | `dc=example,dc=org` |
| Full DN in the directory | `uid=u1001,ou=people,dc=example,dc=org` |
| DN passed to `LdapTemplate.lookup` | `uid=u1001,ou=people` |
| If base DN were already `ou=people,dc=example,dc=org` | Relative DN would be just `uid=u1001` |

**Common mistake:** calling `lookup` with a DN that already includes `dc=example,dc=org` while the context also has this base configured. Depending on how the context is constructed, the suffix may be appended twice and return a not-found error. Before modifying filters or adjusting repositories, verify the exact DN passed to `LdapTemplate` and the configured base.

For the **`ou=people`** entry directly under the base, its relative DN is simply `ou=people`. A child entry under that branch prepends `uid=u1001`. If the OU or RDN changes, the DN also changes; a DN should not be treated as an immutable business identifier for a person.

## 3. Building DNs with `LdapNameBuilder`

DNs have their own syntax and escaping rules (for example, commas, plus signs, equals signs, or spaces in special positions). **Do not concatenate DNs from input strings** like:

```java
// Do not use when uid comes from external data.
String dn = "uid=" + uid + ",ou=people";
```

Instead, construct DNs using Spring LDAP's builder:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String uid = "u1001";

Name relativeDn = LdapNameBuilder
    .newInstance("ou=people")
    .add("uid", uid)
    .build();

// relativeDn represents uid=u1001,ou=people
```

`LdapNameBuilder` accepts RDN components and produces a `javax.naming.Name`, preventing special characters in values from being interpreted as DN structure. **Proper syntax escaping does not replace business data validation:** if application policy only allows UIDs matching a certain pattern, validate the UID before building the DN. Building a DN also differs from escaping strings used in **LDAP search filters**.

If the system receives a **full DN** from elsewhere, establish clearly whether it already includes the context base; strip the base only after verifying that the DN belongs to an authorized subtree. Never allow a client-supplied DN to arbitrarily read entries outside the authorized scope.

## 4. Lookup with `LdapTemplate` and `AttributesMapper`

`LdapTemplate` is a **Spring LDAP** abstraction that lets applications use JNDI without manually managing each `DirContext`. With a known DN, you can call `lookup(Name, AttributesMapper<T>)`: the mapper function receives the LDAP attributes (`javax.naming.directory.Attributes`) and produces a Java object.

The following example illustrates a service looking up a user by a known `uid` RDN under `ou=people`. To keep the data model concise, the result uses a Java record (requires Java 16+).

```java
import java.util.Optional;
import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

record PersonView(String uid, String commonName, String surname, String email) {}

@Service
public class PersonLookupService {
    private final LdapTemplate ldapTemplate;

    public PersonLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Optional<PersonView> findByUidAtKnownOu(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        AttributesMapper<PersonView> mapper = attrs -> new PersonView(
                readText(attrs, "uid"),
                readText(attrs, "cn"),
                readText(attrs, "sn"),
                readText(attrs, "mail"));

        try {
            return Optional.ofNullable(ldapTemplate.lookup(dn, mapper));
        } catch (NameNotFoundException ex) {
            return Optional.empty();
        }
    }

    private static String readText(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null ? null : (String) attribute.get();
    }
}
```

Key takeaways from the example:

1. **`Name dn`** is the DN relative to the configured LDAP base, not just the `uid` value.
2. **`lookup(dn, mapper)`** accesses the specific entry and uses the mapper to create `PersonView`.
3. **`AttributesMapper<T>`** receives only the attribute set, which is convenient for simple data. If you need the entry's actual DN or `DirContext` features, consider `ContextMapper`.
4. `readText` is only suitable for **single-valued text attributes** in this example. A missing attribute returns `null`; missing `cn`/`sn` on a schema-valid `person` entry is abnormal, whereas `mail` may be absent. For binary or multi-valued attributes, read and convert types according to the schema.
5. **`NameNotFoundException`** indicates the name/entry was not found in the operation's context. Returning `Optional.empty()` is this service's policy; authentication, permission, connection, or schema errors must not be turned into "user not found".

To run in practice, the application needs the appropriate Spring LDAP/Spring Data LDAP dependency, `LdapContextSource` and `LdapTemplate` configuration (which Spring Boot can auto-configure when conditions match), a populated directory, a valid bind account, and a secured connection.

## 5. Lookup with `ContextMapper`: When You Need More Context

`ContextMapper<T>` receives a context object representing the entry. In Spring LDAP, the common approach is to use `DirContextOperations` or `DirContextAdapter` to retrieve both attributes and the DN.

```java
import javax.naming.Name;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

ContextMapper<PersonView> mapper = context -> {
    DirContextOperations entry = (DirContextOperations) context;
    String uid = entry.getStringAttribute("uid");
    String cn = entry.getStringAttribute("cn");
    String sn = entry.getStringAttribute("sn");
    String mail = entry.getStringAttribute("mail");
    return new PersonView(uid, cn, sn, mail);
};

PersonView person = ldapTemplate.lookup(relativeDn, mapper);
```

Here, `relativeDn` is the `Name` created in the previous section. `DirContextOperations` also provides methods like `getDn()` to access the entry name managed by the adapter. Context mappers are useful when you need convenient access to multi-valued attributes, the DN, or complex LDAP data; `AttributesMapper` is usually sufficient when only a few simple values are needed.

| Read Approach | Mapper Input | Suitable When | Notes |
|---|---|---|---|
| `lookup(dn, AttributesMapper<T>)` | `Attributes` | Converting a few attributes into a simple DTO | Mapper is not passed the DN directly |
| `lookup(dn, ContextMapper<T>)` | Entry context/adapter | You need the DN and `DirContextOperations` helpers | Requires understanding the context type provided by Spring LDAP |
| ODM `findByDn(dn, Entity.class)` | Entity annotation metadata | Reusing `@Entry`, `@Attribute`, `@Id` | Entity, DN, and schema must align |
| Spring Data LDAP repository `findById(dn)` | Repository and ODM | Working in a repository model | `Id` is still a DN, not a SQL primary key |

**Note on overloads:** Java may fail to resolve a bare lambda when multiple overloads accept functional interfaces. Assign the lambda to a typed variable such as `AttributesMapper<PersonView>` or `ContextMapper<PersonView>`, as shown in the two examples above, so the compiler selects the right overload.

## 6. Lookup by DN vs. LDAP Filter Search

A common misconception is calling `lookup("u1001", ...)` to "find by UID". However, **lookup takes a DN**, not an attribute value. Only when the DN has `uid=u1001` as its RDN and you know the exact `ou=people` branch can you build the DN to look up.

If you only know an email, employee ID, or UID without **knowing the exact OU/RDN**, search using an LDAP filter and an appropriate search base:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery ldapQuery = query()
        .base("ou=people")
        .where("uid").is(userInput);

AttributesMapper<String> uidMapper =
        attrs -> (String) attrs.get("uid").get();

List<String> ids = ldapTemplate.search(ldapQuery, uidMapper);
```

`LdapQueryBuilder` constructs and escapes LDAP filter values safely instead of concatenating strings like `"(uid=" + userInput + ")"`. **Filter escaping** follows different rules from **RDN escaping**; choose the right API for each purpose. Also, a search may return **0, 1, or many entries**; if business logic requires uniqueness, check the result count and handle duplicates rather than blindly taking the first element.

| Scenario | Appropriate Choice | Reason |
|---|---|---|
| Full DN of an entry is known | `lookup(dn, mapper)` | Accesses the exact entry by address |
| UID and fixed OU/RDN convention are known | Build DN with `LdapNameBuilder` then lookup | No need to search across branches |
| Only email or UID is known, OU is unknown | `search(query, mapper)` | Must find the entry by attribute |
| Finding multiple people in a department | `search` with base/scope and filter | Returns a list of entries |
| Reading an ODM entity by DN | `findByDn` or repository `findById` | Reuses Java mapping metadata |

Avoid chaining **search to get the DN followed by another lookup** if the search already returns all the attributes the application needs; the second lookup adds latency without providing new information. Only do so when there is a clear reason, such as fetching different attributes or re-verifying the entry later.

## 7. Combining with Spring Data LDAP ODM and Repositories

`LdapTemplate.lookup` lets you define a mapper inline. If the application performs many CRUD operations on the same entry type, you can model the entry with **Object–Directory Mapping (ODM)**:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class DirectoryPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String mail;

    public DirectoryPerson() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) { this.commonName = commonName; }
    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }
    public String getMail() { return mail; }
    public void setMail(String mail) { this.mail = mail; }
}
```

With ODM mapping in place, `LdapTemplate` can map an entity directly by DN:

```java
// dn is javax.naming.Name, relative to the context base.
DirectoryPerson person = ldapTemplate.findByDn(dn, DirectoryPerson.class);
```

With a **Spring Data LDAP repository**, you can declare:

```java
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
}
```

Then read via `repository.findById(dn)` according to the repository API (typically returning `Optional<DirectoryPerson>`), provided the repository is configured, the DN is valid, and the entry matches the mapping.

Important points:

- ODM's `@Id` uses a **DN of type `javax.naming.Name`**, not a numeric JPA ID.
- `@Entry` along with `objectClasses` and `@Attribute` provide mapping metadata, but the **LDAP server's schema and ACLs** still govern what data can be read or written.
- Reading entities via ODM/repository is convenient for object models; `lookup` with a manual mapper fits well when you only need a small DTO or custom attribute handling.
- Changing an RDN/OU changes the DN; do not assume a `save` call will automatically rename/move an entry like an `UPDATE` on a relational table.

## 8. Handling Errors and Incomplete Data

A lookup can fail for many reasons; **do not collapse all of them into "not found"**:

| Scenario | Symptom / Mechanism | Application-Layer Handling |
|---|---|---|
| Entry does not exist at specified DN | `NameNotFoundException` after Spring LDAP translates JNDI exception | Return `Optional.empty()`/404 if consistent with business policy |
| Wrong base DN or DN doesn't match current OU | Often manifests as not found | Check base and DN construction; do not broaden search permissions |
| Invalid DN syntax | Invalid name/DN error | Validate input; build with `LdapNameBuilder` |
| Bind account lacks read permission | Permission error, or sometimes hidden by server policy | Check ACLs/bind account; do not assume a permission error means the entry does not exist |
| Wrong password or expired credentials | Authentication/bind error | Handle as system error; protect credentials, do not retry indefinitely |
| Server unreachable, timeout, TLS failure | Appropriate communication/timeout/SSL exception | Report dependency error; configure timeouts and bounded retries |
| Missing required attribute in DTO | `null` value, or mapper failure if calling `get()` on a missing attribute | Distinguish optional data from mapping assumption violations |
| Multi-valued attribute | One `Attribute` may hold multiple values | Handle as a collection or read all values; do not assume single value |

For example, `mail` may be an optional attribute. Instead of requiring `mail` to always exist, you can represent it as nullable/`Optional` in your service model depending on your design. For multi-valued attributes like `member` on a group entry, calling `attrs.get("member").get()` returns only **one** value; read the full list via `Attribute.getAll()` or corresponding helpers, check value types, and close the enumeration per JNDI conventions.

In addition, **a DN pointing to an entry whose `objectClass` does not match expectations** is not the same as a missing entry. With a manual mapper, you may need to read `objectClass` and verify the entry type before processing. With ODM, verify `@Entry` metadata and the directory schema. If one branch contains both `person` and `device` entries, direct lookup by DN alone does not guarantee the entry is a "valid user".

## 9. Security and Performance for Lookups

**Lookups by DN still require security controls** even without an LDAP filter:

1. **Connections:** prefer LDAPS or StartTLS per infrastructure standards, validate the server certificate, and set appropriate timeouts. Never disable TLS checks just to "make lookup work".
2. **Bind privileges:** read-only lookup accounts should have read-only ACLs scoped to permitted branches and attributes. Do not use a directory admin account for every request.
3. **Input:** normalize and validate UIDs/RDNs per business rules; use `LdapNameBuilder` to escape DNs. Do not let clients supply arbitrary DNs to read unauthorized OUs.
4. **Sensitive information:** do not return sensitive attributes, secrets, or password hashes from APIs; avoid logging full DNs/emails unnecessarily. Never log bind passwords or commit them to source code.
5. **API authorization:** enforce authorization at the application layer before reading and before returning data. Being readable in LDAP does not mean every end user is allowed to view those attributes.

**On performance:** looking up by DN avoids searching across a broad set when the exact location is known. Still, latency depends on RTT, connection count, bind/TLS overhead, ACL evaluation, entry size, and number of attributes returned. Using API overloads that select specific attribute names can reduce payload size if you only need `cn`/`mail`. Measure actual timings before optimizing; avoid assuming every lookup maps to exactly one network round-trip across all providers.

If the application processes a very large list of DNs and looks them up sequentially one by one, total operations grow linearly with entry count. Re-evaluate the data access pattern, batch size, and directory characteristics; do not assume LDAP supports `JOIN`s or JPA lazy loading. Never cache identity/authorization data indefinitely: define expiration times and refresh strategies per security requirements.

## 10. Testing Against a Real or Test Directory

Mocking a mapper can verify `Attributes` → Java conversion, but **cannot test base DNs, connections, ACLs, or real schemas**. Therefore, write integration tests against a test LDAP directory (such as a container or embedded directory with matching schema) using isolated LDIF data.

| Test Case | Prepared Data | Expected Result |
|---|---|---|
| Lookup valid DN | Entry `uid=u1001,ou=people,...` with `cn`, `sn`, `mail` | Returns matching `PersonView` |
| Missing DN | `uid=missing,ou=people` | Service returns `Optional.empty()` for not-found error |
| Wrong base DN | Context base and DN intentionally mismatched | Not-found / mislocation error is detected |
| Special characters in RDN | A test entry with a schema-valid UID containing characters needing escaping | `LdapNameBuilder` produces a DN that reads the entry properly |
| Entry missing `mail` | Valid `inetOrgPerson` without mail | Mapper handles `null` or default policy |
| Entry with different objectClass | DN points to a group or device | Application does not misclassify it as a user |
| Bind account lacks read permission | Bind with restricted ACL | No data leaked; error categorized properly |
| LDAP timeout / disconnect | Server temporarily unavailable in test environment | Reports system error, does not mistakenly return 404 |
| Entry changes RDN/OU | Rename/move entry between two reads | Old DN no longer points to entry; identification mechanism verified |

When measuring performance, place timers at the service layer to observe application-level `lookup` latency, and correlate with LDAP server logs/counters if you need the actual number of protocol operations. The number of `LdapTemplate.lookup` calls is **not** always the exact count of LDAP search/bind operations.

### A Practice Exercise

A test directory has base `dc=example,dc=org` and two entries:

```text
uid=u1001,ou=people,dc=example,dc=org
uid=u1001,ou=contractors,dc=example,dc=org
```

Determine:

1. The relative DN to pass to `lookup` for each entry.
2. Why passing just the string `"u1001"` is insufficient for an accurate lookup.
3. Whether to use lookup or search if the application only knows `uid=u1001` and does not know which OU the user belongs to.
4. When `mail` is absent, should `AttributesMapper` throw an exception? On what business conditions does this depend?
5. If the old DN stops working after an employee moves OUs, what should you do to avoid falsely concluding that the account was deleted?

**Hint:** The relative DNs are `uid=u1001,ou=people` and `uid=u1001,ou=contractors`, respectively. Knowing only the UID does not tell you the path; use search with a safe base/scope/filter and handle multiple potential matches. Optional attributes may be absent. When an entry moves OUs, its DN changes; look it up by a stable business key or update the stored DN reference rather than relying on the old location.

## 11. Summary

- **`LdapTemplate.lookup(dn, mapper)`** reads an entry with a known DN, unlike `search` which uses an LDAP filter to search by attributes.
- The DN passed in is typically **relative to the `LdapContextSource` base**. Use `LdapNameBuilder` to construct RDNs safely and never concatenate DNs from input strings.
- `AttributesMapper` fits mapping attributes to a DTO; `ContextMapper` is useful when you need the DN or `DirContextOperations` utilities. ODM/`LdapRepository` helps manage entities in a repository model.
- Do not confuse **entry not found** with permission, network, or TLS errors. Always verify schema, `objectClass`, multi-valued attributes, and bind permissions.
- A proper lookup should be verified against a test directory covering success, missing attributes, wrong DNs, OU changes, and connection errors.

Mastering DN lookups helps you pick the right place to use `LdapTemplate` in **Spring Data LDAP**: accurately reading an entry when its address is known, mapping it to a Java object, and keeping access secure, predictable, and testable.
