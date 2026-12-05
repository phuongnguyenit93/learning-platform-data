# The Role of objectClasses in Entity Query Scope

In the **Repository Queries** chapter of **SPRING_DATA_LDAP**, a question that often comes up when moving from `LdapTemplate` to Spring Data LDAP is: **how does the repository know which directory entries belong to the Java object type being queried?** LDAP does not have a `person` table like a relational database. Entries live inside a Distinguished Name (DN) tree, carry a multi-valued `objectClass` attribute, and must obey a schema.

In Spring LDAP Object-Directory Mapping (ODM), the **`@Entry(base = "...", objectClasses = {...})`** annotation describes the location and entry type a Java class represents. Spring Data LDAP builds on this model when providing `LdapRepository` and attribute-based queries. Therefore, to understand why `findByUid("lan")` returns or misses results, you cannot look only at the method name: you must consider **base DN, search scope, objectClasses, repository-generated filters, Bind permissions, and actual directory data**.

For example, a directory may contain employees, service accounts, and groups. Every entry might have `cn`, yet not every entry has `objectClass=inetOrgPerson`. A repository intended for employees must target the right **set of entries of the matching type** rather than reading groups or accounts outside the data contract.

**Goal:** explain the role of `objectClass` in LDAP schemas and filters, the meaning of `@Entry.objectClasses`, the relationship between entry type, base DN, and derived queries, how to read/query using Spring Data LDAP and `LdapTemplate`, handling mixed schemas, common pitfalls, security, and testing against a real directory.

## 1. An LDAP Tree Contains Multiple Entry Types

Consider an example directory tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan            [inetOrgPerson, posixAccount]
│   ├── uid=nam            [inetOrgPerson]
│   └── uid=legacy         [organizationalPerson]
├── ou=services
│   └── uid=app-reader     [account, simpleSecurityObject]
└── ou=groups
    └── cn=engineering    [posixGroup]
```

The names in brackets indicate representative `objectClass` values; real entries may also include `top` and parent classes required by the schema. The objectClasses for the service account in this example represent one illustrative modeling choice, not a mandatory definition across all directories.

Key characteristics:

- **DN** identifies an entry's location, e.g., `uid=lan,ou=people,dc=example,dc=org`.
- **`objectClass`** determines which LDAP object classes the entry belongs to and helps govern required/optional attributes.
- **`uid`**, `cn`, `mail`, and `gidNumber` are **attributes** used for data and searching, not the complete definition of entry type.
- **Base DN** and **scope** define which subtree is examined; `objectClass` further narrows results by data type.
- **ACLs** can hide entries or attributes even when the filter and schema are completely valid.

Suppose an application has a `PersonRepository` for `inetOrgPerson` under `ou=people`. When searching for `uid=lan`, it must distinguish Lan from group entries of type `posixGroup`, as well as different entry types in `ou=services`.

### 1.1. Set Model of Query Scope

You can picture the valid result set through these intersections:

```text
Repository result set
    ⊆ entries within search base and scope
    ∩ entries matching objectClass type required by mapping/query
    ∩ entries satisfying attribute filters (uid, mail...)
    ∩ entries and attributes visible to the Bind account
    ∩ partial or full results actually returned within server/client limits
```

This is an **explanatory model**, not a claim that every repository method generates the exact same physical LDAP Search filter. Depending on the Spring Data LDAP / Spring LDAP version, `findById`, `findAll`, derived queries, and custom implementations may take different paths. When exact wire-level filter guarantees matter, **verify the actual requests in integration tests**.

```mermaid
flowchart LR
    A["ContextSource\nendpoint, Bind, common base"] --> Q["LdapRepository query"]
    B["@Entry\nbase + objectClasses"] --> Q
    C["Derived method\nfindByUid(value)"] --> Q
    Q --> S["LDAP Search\nbase + scope + filter"]
    S --> D[("Directory: DN, objectClass,\nattributes, ACL")]
    D --> M["ODM mapping\nLDAP entry -> Java entity"]
    M --> R["Repository result"]
```

## 2. objectClass Is a Schema Attribute, Not a Java Class Name

In LDAP, `objectClass` is an attribute holding **one or more values** identifying the object class types declared in the schema. Example of an employee entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: posixAccount
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
uidNumber: 11001
gidNumber: 21000
homeDirectory: /home/lan
```

This entry simultaneously serves as an employee profile and carries POSIX attributes. `inetOrgPerson` is typically used as the **structural object class** for a person entry; `posixAccount` under RFC 2307 is typically an **auxiliary object class** adding POSIX attributes.

With the illustrative schema above, required attributes such as `cn`, `sn`, `uidNumber`, `gidNumber`, and `homeDirectory` must be supplied according to the applied object classes. Merely writing `objectClass: inetOrgPerson` while omitting required attributes does not cause the server to auto-fill them.

### 2.1. Structural, Auxiliary, and Abstract Object Classes

| Object Class Kind | Role | Examples | Consequence for Entities |
| --- | --- | --- | --- |
| **STRUCTURAL** | Defines the entry type along a structural class chain with schema constraints | `person`, `organizationalPerson`, `inetOrgPerson` | Entity must match the real entry model |
| **AUXILIARY** | Adds extra attributes/capabilities to an entry | `posixAccount` in RFC 2307, custom classes | One entry can be both a person and carry extra data |
| **ABSTRACT** | Base class in schema inheritance, not used standalone as the final structural type | `top` | Nearly every entry has this; filter `(objectClass=top)` is usually too broad |

You cannot arbitrarily combine two incompatible structural classes to make an entry both a `person` and a `posixGroup`. The LDAP schema defines inheritance relationships and permitted combinations; a directory may reject invalid entries with **`objectClassViolation` (LDAP result code 65)**.

Key point: **a Java entity does not replace the LDAP schema**. Annotations describe metadata for the mapper; the directory still decides whether an entry is valid.

### 2.2. objectClass Is Multi-Valued, Not a Single Discriminator

A user entry can carry:

```text
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: posixAccount
```

Consequently:

- `(objectClass=inetOrgPerson)` matches Lan's entry.
- `(objectClass=posixAccount)` also matches **that very same entry**.
- `(&(objectClass=inetOrgPerson)(objectClass=posixAccount))` requires **both** conditions on the same entry.
- `(|(objectClass=inetOrgPerson)(objectClass=posixAccount))` requires **at least one** of the two types.

An entry with five `objectClass` values is **not** five different entries. It still has **one DN** and one schema-constrained set of attributes.

### 2.3. Object Class Inheritance and "Does person Include inetOrgPerson?"

`inetOrgPerson` is a structural class in the inheritance chain of `organizationalPerson` and `person`. Real directories typically list the related classes in the `objectClass` attribute as shown in the LDIF above, though how servers apply matching rules, normalization, or schema enforcement must be verified.

Do not write an overly broad repository with `objectClasses={"person"}` if requirements only target `inetOrgPerson` entries. Too broad a query may cause the adapter to map legacy accounts missing `mail` or entries lacking expected business fields.

Conversely, when a system must read **both** legacy `organizationalPerson` **and** `inetOrgPerson` entries, design proper contracts for **both data models**; do not assume one entity expecting subtype fields can safely read every superclass entry.

## 3. @Entry(objectClasses) Describes the Entity Type Managed by the Repository

In Spring LDAP ODM, `@Entry` resides in `org.springframework.ldap.odm.annotations`. It supplies two critical pieces of information:

1. **`base`**: relative base DN under which the entity is managed.
2. **`objectClasses`**: set of object classes describing the LDAP entry type bound to that Java entity.

Example:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"inetOrgPerson"}
)
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getCommonName() { return commonName; }
    public String getSurname() { return surname; }
    public String getEmail() { return email; }
}
```

From this declaration, the framework knows `PersonEntry` represents entries of type `inetOrgPerson` located under `ou=people` relative to the `ContextSource` base DN.

**Three common misconceptions:**

- `objectClasses = {"inetOrgPerson"}` lists **LDAP schema values**, not the Java class name `PersonEntry`.
- `base = "ou=people"` does **not** create that OU in the directory; the OU must already exist and the Bind account must have access.
- Annotations **do not grant ACLs**, guarantee data exists, or make arbitrary filters safe.

### 3.1. Why objectClasses Values Matter for Queries

Entity type metadata helps the ODM/repository build or constrain searches to entries matching the domain type. In typical implementations, **an `objectClass` condition acts as a type constraint** alongside derived query filters. However, exact implementation details, how multiple `objectClasses` combine, and per-method behavior must be checked against your **Spring Data LDAP / Spring LDAP version**.

Intent example:

```text
Java:
    personRepository.findByUid("lan")

Logical constraints:
    Search under ou=people
    Entry has LDAP type matching PersonEntry
    Entry has uid matching "lan"
```

Do not use this logical description to claim every library version sends the exact string `(&(objectClass=inetOrgPerson)(uid=lan))`. If a security or auditing rule depends on the **wire filter**, inspect actual requests or verify with integration tests. A custom repository implementation may craft its own query, and `findById` may behave differently from derived searches.

## 4. Base DN, Scope, and objectClasses Are Three Distinct Constraints

Suppose Spring Boot is configured as:

```yaml
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: uid=app-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

With `@Entry(base = "ou=people")`:

```text
LDAP URL:            ldaps://directory.example.org:636
ContextSource base:  dc=example,dc=org
Entity base:         ou=people
Effective Base DN:   ou=people,dc=example,dc=org
```

The URL specifies the **server**, while the base DN specifies the **data branch**. Once `ContextSource` already configures `dc=example,dc=org`, do not pass that suffix again into APIs expecting relative DNs, or queries will target the wrong DN.

| Parameter | Role | What Changes When Edited? |
| --- | --- | --- |
| `ContextSource.urls` | Network/TLS endpoint | Connects to a different directory/node |
| `ContextSource.base` | Common base of the LDAP source | Prefix/suffix applied to relative DNs used by clients |
| `@Entry(base=...)` | Subtree managing this entity type | Location boundary for entity mapping/repository |
| **Search scope** | `OBJECT`, `ONELEVEL`, or `SUBTREE` | Depth of search under the base |
| `@Entry(objectClasses=...)` | LDAP entry type represented by the entity | Object classes used to identify/constrain targets |
| Derived predicate | `uid`, `mail`, `cn`... | Per-call attribute conditions |
| LDAP ACL | Effective rights of the Bind identity | Which entries/attributes are visible |

**Changing `objectClasses` does not make searches span all OUs.** **Changing `base` does not add `objectClass` values to entries.** **Choosing `SUBTREE` does not automatically cross all naming contexts** when servers use referrals or distributed data.

### 4.1. Example of a Group Misplaced Under ou=people

A directory might contain a `posixGroup` entry under `ou=people` for legacy reasons. Searching under `ou=people` without an entry-type constraint could accidentally match `cn=engineering` as a group. Conversely, filtering `objectClass=inetOrgPerson` prevents that group entry from appearing in employee queries.

That is why combining **location** and **entry type** is usually more reliable than relying solely on folder conventions. Even so, you still need **account ACLs** and application-level DTO/authorization checks.

## 5. LdapRepository and Derived Queries: Understanding the Abstraction Layer

Repository declaration for `PersonEntry`:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
}
```

`findByUid` expresses a condition on the `uid` property mapped via `@Attribute`. The repository returns Java entities mapped from LDAP entries, not SQL rows.

### 5.1. Check All Conditions Before Concluding "Not Found"

If `personRepository.findByUid("lan")` returns an empty list, possible reasons include:

- Lan's entry is outside `@Entry.base` or outside the effective search scope.
- An entry has `uid=lan`, but its `objectClass` does not match the entity/query type.
- The directory uses `uid` in the RDN, yet the `uid` attribute is missing or unreadable in filters as expected.
- The Bind account lacks search/read permissions for certain entries or attributes.
- The filter was constructed differently than assumed by mapping or a custom implementation.
- The directory returned referrals/continuation references, hit size limits, or errors were mishandled by application code.
- The account resides on another server or replication has not yet converged.

**Never fix this by blindly removing the `objectClass` condition**: doing so can expose out-of-contract entries and break entity mapping.

### 5.2. findByUid Does Not Imply Directory-Wide UID Uniqueness

UIDs can collide across two OUs or two naming contexts if organizational policy does not enforce uniqueness. Thus:

```text
ou=people,dc=example,dc=org
  uid=lan

ou=contractors,dc=example,dc=org
  uid=lan
```

A repository scoped to `ou=people` finds one Lan; a repository searching a broader subtree could encounter two entries. If business logic requires unique identifiers, define clear namespaces, directory-level uniqueness constraints, or a stable identifier (such as a server-managed UUID attribute when appropriate), and handle multi-entry results transparently.

### 5.3. Derived Queries Do Not Handle Every LDAP Feature

`LdapRepository` works well for straightforward attributes and entry types, but:

- Not every derived query operator from **Spring Data JPA** applies to Spring Data LDAP.
- Complex operations involving search scope, returning attributes, sort controls, paging cookies, or OR filters across multiple objectClasses may require a **custom adapter using `LdapTemplate`**.
- Never assume `findAll()` synchronizes the entire directory: servers enforce size/time limits, referrals, ACLs, and data changes concurrently.
- When a mapper encounters an entry violating schema expectations or missing DTO-required attributes, handle it explicitly rather than treating `null` as valid in every case.

## 6. Comparing Against Explicit objectClass Filters via LdapTemplate

To observe the "entry type + attribute" logic explicitly, you can write the LDAP Search directly with `LdapTemplate`:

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

public final class PersonSearchAdapter {
    private final LdapTemplate ldapTemplate;

    public PersonSearchAdapter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record PersonSummary(String uid, String name, String email) {}

    public List<PersonSummary> findByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .countLimit(50)
            .timeLimit(3_000)
            .attributes("uid", "cn", "mail")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

        return ldapTemplate.search(
            query,
            (AttributesMapper<PersonSummary>) attrs ->
                new PersonSummary(
                    first(attrs, "uid"),
                    first(attrs, "cn"),
                    first(attrs, "mail"))
        );
    }

    private static String first(Attributes attrs, String key)
            throws NamingException {
        Attribute a = attrs.get(key);
        return a == null || a.size() == 0
            ? null : String.valueOf(a.get());
    }
}
```

Here the equivalent logical parameters are:

```text
Base:   ou=people,dc=example,dc=org
Scope:  SUBTREE
Filter: (&(objectClass=inetOrgPerson)(uid=lan))
Attrs:  uid, cn, mail
```

`LdapQueryBuilder` encodes the `uid` value according to LDAP filter escaping rules, which is safer than concatenating `"(uid=" + uid + ")"`. Attribute and `objectClass` names in the example are **constants controlled by code**, not arbitrary HTTP inputs.

**Mapping note:** `first(...)` takes only the first value. LDAP has optional and multi-valued attributes; for critical fields, check absence, multi-valuedness, and schema rules before returning DTOs. `@Entry` does not perform those business checks automatically.

### 6.1. Why Compare Explicit Code Against Repository Queries?

When repository results differ from expectations:

1. Run an `LdapTemplate` query using the **same ContextSource, Bind principal, base, scope, and expected filter**.
2. Compare the returned DN/`uid` set against the repository's output.
3. If `LdapTemplate` finds the entry while the repository misses it, inspect `@Entry`, `@Attribute`, filter generation/ODM mapping, derived query property names, and library version.
4. If both return nothing, verify actual schema/entries, ACLs, base/scope, and whether the directory returned complete responses.
5. If `LdapTemplate` retrieves the entry while the mapper throws errors, distinguish **mapping failures** from **non-matching queries**.

Never disable `objectClass` checks just to make a unit test pass; fix the entity model or test fixtures to match the real contract.

## 7. One objectClass or Multiple objectClasses?

LDAP allows multiple `objectClass` values on a single entry. However, you must distinguish **one entry carrying multiple classes** from **a query accepting several alternative entry types**.

### 7.1. Both Classes Required

If business logic manages only employee accounts that are **both `inetOrgPerson` and have POSIX attributes**:

```text
(&(objectClass=inetOrgPerson)(objectClass=posixAccount))
```

This condition requires both `objectClass` values to match. It excludes an `inetOrgPerson` lacking `posixAccount` as well as a `posixAccount` entry that is not of the expected employee class.

Spring LDAP example:

```java
LdapQuery posixPeople = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .where("objectClass").is("inetOrgPerson")
    .and("objectClass").is("posixAccount");
```

This snippet assumes the same `LdapQuery`, `LdapQueryBuilder`, and `SearchScope` imports as section 6. **Do not assume `@Entry(objectClasses = {"inetOrgPerson", "posixAccount"})` behaves identically to the AND filter above across all library versions:** verify how the annotation is processed and combined in your actual version.

### 7.2. Any One of Several Entry Types Accepted

If you need to find both modern `inetOrgPerson` and legacy `organizationalPerson` entries, the **OR** intent is:

```text
(|(objectClass=inetOrgPerson)(objectClass=organizationalPerson))
```

Note: because classes in an inheritance chain are related, this OR condition may match more broadly than you expect. An `inetOrgPerson` entry typically also satisfies `organizationalPerson` per server values/schema, so **OR does not yield two disjoint type sets**.

With explicit filters, you can build OR in Spring LDAP:

```java
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.OrFilter;

OrFilter acceptedTypes = new OrFilter();
acceptedTypes.or(new EqualsFilter("objectClass", "inetOrgPerson"));
acceptedTypes.or(new EqualsFilter("objectClass", "organizationalPerson"));

String filter = acceptedTypes.encode();
// Use filter with a Search having controlled base/scope.
```

Do not write `@Entry(objectClasses = {"inetOrgPerson", "organizationalPerson"})` and **assume** Spring Data LDAP treats it as an OR of "either interchangeable type." `objectClasses` is primarily metadata describing the entry type of **one entity**, not an `IN`-style query configuration DSL.

### 7.3. When Should You Split into Two Entities?

Split into separate entities or adapters when:

- The two entry groups have different required attribute sets.
- Some legacy entries lack `mail` or `uid` expected by the new `PersonEntry`.
- Read/write permissions and provisioning workflows differ.
- Separate APIs are needed for human accounts, service accounts, and groups.
- The server uses different structural object classes that cannot be reconciled by adding arbitrary `objectClass` values.

An employee repository should only promise user data of the right type. If the application needs a **unified directory search**, build a service coordinating multiple repositories/adapters, merging by a safe identifier and reporting completeness status, instead of forcing one Java class to map every entry.

## 8. objectClass Mapping and Write Operations: Reading Correctly Does Not Mean Writing Correctly

`@Entry(objectClasses=...)` also participates in mapping entries when creating or saving entities. Do not confuse **metadata for identifying/creating entities** with **server-validated schemas**.

### 8.1. Creating New Entries

An `inetOrgPerson` entry requires MUST attributes along its schema chain, such as `cn` and `sn`; its RDN/DN must be valid and the parent OU must exist.

Conceptually valid LDIF example:

```ldif
dn: uid=mai,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
cn: Mai Nguyen
sn: Nguyen
mail: mai@example.org
```

When a repository saves an entry, the following must hold:

1. `@Id` holds a DN obeying naming rules and the application's base.
2. `objectClass` values and attributes generated by the mapper conform to the **actual schema**.
3. Attribute names from `@Attribute` are recognized by the directory and values follow valid syntax.
4. The parent DN exists, no existing entry occupies the new DN, and the Bind account has Add rights.
5. If auxiliary classes are used, the `objectClass` combination is valid and all required attributes are supplied.

An **`objectClassViolation` (LDAP code 65)** error differs from **`insufficientAccessRights` (50)** and **`entryAlreadyExists` (68)**. Changing `objectClasses` arbitrarily in annotations can cause Add/Save to fail even if earlier searches found entries.

### 8.2. Modifying an Entry's objectClass Can Be Risky

To add `posixAccount` to an existing user, you must supply all required POSIX attributes and be permitted by the server to update auxiliary classes. Never call repository `save` on an entity missing required attributes hoping the server will "auto-upgrade the schema."

Changing structural classes may be disallowed; never treat `objectClass` like an arbitrary enum column you can flip from `"person"` to `"posixGroup"`. That is a data-model/migration concern, not a simple string edit.

### 8.3. Rename/Move Does Not Change objectClass

`LdapTemplate.rename(oldDn, newDn)` is fundamentally a Modify DN operation changing an entry's name/location. **It does not automatically turn `inetOrgPerson` into `posixGroup`.** After a move, the entry may sit outside the old `@Entry.base`, so the previous repository **can no longer find it**, even though the entry still exists with unchanged `objectClass` values.

This "missing data" symptom usually stems from **search scope**, not deletion.

## 9. Using ldapsearch to Verify objectClass Before Blaming the Repository

With an LDAP endpoint and an authorized read-only Bind account, you can test explicit filters.

### 9.1. Inspecting objectClass and Attributes of a Specific Entry

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=app-reader,ou=services,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn objectClass uid cn sn mail
```

`-s base` reads only the target entry, while `-b` holds the entry's **full DN**. If the output lacks `objectClass=inetOrgPerson`, verify the server schema and whether the Java entity is truly meant to represent that entry.

### 9.2. Finding Every inetOrgPerson Under the people Branch

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(objectClass=inetOrgPerson)" dn uid cn
```

### 9.3. Adding a UID Condition

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=lan))" dn uid cn mail
```

Compare results against `findByUid("lan")` under the same account and endpoint. A command succeeding under an admin DN **does not prove** the service account has identical read permissions.

### 9.4. Checking Two objectClasses Simultaneously

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(objectClass=posixAccount))" \
  dn uid uidNumber gidNumber
```

If Lan has `posixAccount` and Nam does not, the search selects only Lan in the sample dataset. If an OU holds entries with varying schemas, that is a clear case for explicit bases/entity types rather than assuming every person has `posixAccount`.

**CLI tools and the application do not necessarily share the same truststore, context base, or referral policy.** After checking with `ldapsearch`, still test the real `LdapRepository` and `LdapTemplate` code paths inside the JVM.

## 10. Schema, objectClass, and Attributes Are Not Synonyms

An entry having `objectClass=inetOrgPerson` does not mean **every MAY attribute exists**. `mail` is a useful example: many entries may lack an email address, or the Bind account may not be permitted to read it.

| Question | Answer |
| --- | --- |
| Does `(objectClass=inetOrgPerson)` guarantee `mail` exists? | No. MAY attributes can be missing and ACLs can hide them. |
| Does `(mail=*)` guarantee the entry is `inetOrgPerson`? | No. Other entry types can also use `mail` if allowed by schema. |
| Does `@Attribute(name="mail")` add `mail` to the schema? | No. It is strictly a Java-side mapping. |
| Does `@Entry.objectClasses` create OUs matching `base`? | No. The directory tree is managed independently. |
| Can you find a `posixAccount` entry without `inetOrgPerson`? | Potentially yes, depending on structural classes and valid directory schema. |
| Does `objectClass=top` filter specifically for persons? | Unreliable. `top` is a very broad base class. |
| Does `@Entry` guarantee unique `uid` values? | No. Requires separate uniqueness/namespace policies. |

### 10.1. Separating objectClass Filters from the Java Mapper

Two phases must be kept distinct:

1. **LDAP Search:** the server evaluates base, scope, filter (including `objectClass` if present), ACLs, and size/time limits.
2. **ODM mapping:** the client converts the returned entry attributes into `PersonEntry`; if data does not align, mapping exceptions, nulls, or partial fields can occur depending on the mapper.

If Search returns an entry and the mapper throws an exception, widening the filter will not fix it. Verify schema, required attributes, type converters, and the relationship between the entity and entry type.

### 10.2. Watch Out for Operational and Server-Managed Attributes

Some LDAP servers maintain operational attributes such as `entryUUID`, `createTimestamp`, or `modifyTimestamp`. They may not be returned by default and are not present as Java fields unless requested. Missing an operational attribute in `@Entry` does not mean an entry is not `inetOrgPerson`; `objectClass` and operational attributes are separate concerns.

When a stable identifier across renames/moves is required, consider directory-issued attributes according to server capabilities. **DNs are not immutable identifiers.** Do not rely on `cn` or `uid` as global keys if the system spans multiple OUs or naming contexts.

## 11. Security: objectClass Filters Are Not Authorization

The condition `(objectClass=inetOrgPerson)` selects entry types, but it does not govern who is allowed to read entries. An HTTP endpoint such as `/users/search` needs:

- Caller authentication via the application's security mechanism (e.g., Spring Security).
- Authorization checks by feature, profile type, and permitted fields.
- A Bind account with least-privilege ACLs reading only required branches/attributes.
- Avoiding returning raw entities containing unapproved DNs or attributes; return DTOs instead.
- LDAPS or StartTLS with verified CA/hostname checks.
- Never letting callers choose `objectClass`, `base`, attribute names, or arbitrary LDAP filters.

### 11.1. Avoiding LDAP Filter Injection

**Unsafe** example:

```java
String filter =
    "(&(objectClass=inetOrgPerson)(uid=" + userInput + "))";
```

If input includes `*`, parentheses, or backslashes, the filter syntax can be altered. Use `LdapQueryBuilder` or `EqualsFilter` to escape values under RFC 4515. When building DNs from input, use `LdapNameBuilder`; **DN escaping differs from filter escaping**.

Do not validate only UID values; an endpoint letting input control `objectClass` could also allow searching groups or service accounts instead of employees. Select entity type and base **via server-side application policy**, never from client-supplied strings.

### 11.2. Entry-Type Authorization Is an Independent Business Policy

For instance, a caller may have `PEOPLE_READ` permission without permission to manage service accounts. Constraining `objectClass=inetOrgPerson` and base `ou=people` helps the adapter stay within its data scope, yet **should never be treated as the sole security barrier**. Both directory ACLs and API authorization must be tested together.

If Spring Security LDAP uses group membership to grant roles, that is a separate authentication/authorization flow. `PersonRepository.findByUid` looking up a user entry is **not** password verification for a logging-in user.

## 12. Performance: objectClass Is Helpful, Not a Magic Index

`objectClass` filters help express the **right data type**, though selectivity and execution cost depend on data distribution, indexes, and schemas.

| Query | Potential Issue | Recommendation |
| --- | --- | --- |
| `(objectClass=top)` under a huge root | Matches nearly every entry | Choose a narrower type and appropriate base |
| `(objectClass=inetOrgPerson)` across all of `dc=example,dc=org` | May scan unnecessary OUs | Scope to `ou=people` if business logic only needs that branch |
| `(&(objectClass=inetOrgPerson)(uid=lan))` | Usually narrower than a type-only filter | Verify `uid` indexing and scope with directory admins |
| `(&(objectClass=inetOrgPerson)(objectClass=posixAccount))` | Selects only entries carrying both classes | Confirm this matches the business contract |
| `(|(objectClass=inetOrgPerson)(objectClass=organizationalPerson))` | May be broad or overlap via inheritance | Define legacy/modern criteria clearly and test with realistic data |

Operational practices:

1. **Indexing of `objectClass` and `uid`** depends on the directory server. Writing a clean filter does not automatically create server indexes.
2. **Projections** retrieving only `uid`, `cn`, and `mail` when APIs do not need other attributes.
3. **Count/time limits** mitigate runaway queries, though they do not replace pagination or guarantee completeness.
4. **Paged Results** require controls and cookie loops when reading complete result sets; never assume `findAll()` handles this automatically.
5. **Isolate interactive user searches from batch sync jobs** so batches do not exhaust API connection pools or budgets.
6. **Measure latency and actual entry counts**, distinguishing a successful 0-entry Search from LDAP error codes 3/4/32/50 and network timeouts.

## 13. Common Bugs When objectClasses Misalign Search Scope

| Symptom | Likely Cause | Diagnostic Step |
| --- | --- | --- |
| Repository returns empty even though user exists | Entry lacks expected `objectClass`; wrong base/ACL | Read `objectClass` on that specific DN using the matching Bind account |
| `LdapTemplate` finds results, repository does not | Different base/filter/scope or `@Entry` mapping | Compare actual wire requests and entity mappings |
| Repository tries to map a service account as `PersonEntry` | Base too broad, entry-type constraint unverified | Fix entity/base and add explicit query filters |
| Only new users appear, legacy users vanish | Legacy accounts use a different structural class | Design adapters/migrations for both schemas |
| Query requiring `posixAccount` drops some people | Not every `inetOrgPerson` has auxiliary POSIX classes | Re-evaluate AND vs. OR requirements |
| Query `objectClass=top` returns too many entries | Base abstract class present on nearly all entries | Use the required subtype and a narrower base |
| `save`/Add fails with code `65` | Invalid `objectClass` or missing MUST attributes | Check schema, mapping, parent DN, and payload |
| Modify rejected with code `50` | Bind account lacks ACLs | Check DN/attribute permissions without over-granting rights |
| Add/rename fails with code `68` | Target DN already exists | Check uniqueness and prior operations |
| User moved and repository no longer sees them | New DN is outside `@Entry.base` | Locate new DN and update scope/reconciliation |
| Search returns 0 entries and code throws NPE | Mapper/API assumes one result always exists | Handle empty/`Optional` results explicitly |
| Groups do not show up in person repository | Groups use `posixGroup`, not `inetOrgPerson` | Use a dedicated `GroupRepository` instead of forcing types |
| Results differ between servers | Different replication state, schema/topology, ACLs, or referrals | Compare identical DNs, Bind accounts, filters, and directory state |
| Search returns partial results | Unresolved size/time limits or referrals | Never treat a `List` as complete; handle completeness |

**Do not conflate LDAP outcomes:** a Search with `resultCode=0` and 0 entries differs from `noSuchObject (32)` when a base does not exist, from `insufficientAccessRights (50)`, and from timeouts receiving no response. A broken entity mapping also does not imply an LDAP protocol bug.

## 14. Integration Testing: Proving Which Entry Types Actually Reach the Repository

To verify `@Entry.objectClasses` works as intended in **your project's library version**, write integration tests against an LDAP directory with a realistic schema. Unit tests mocking the repository only verify Java logic, not generated filters or schemas.

### 14.1. Intentional Test Dataset

```text
ou=people,dc=example,dc=org
  uid=lan     objectClass=inetOrgPerson, posixAccount
  uid=nam     objectClass=inetOrgPerson
  uid=legacy  objectClass=organizationalPerson

ou=services,dc=example,dc=org
  uid=reader  objectClass=account, simpleSecurityObject

ou=groups,dc=example,dc=org
  cn=devs    objectClass=posixGroup
```

Seed valid LDIF entries: each entry must have its proper structural class, all MUST attributes, valid LDAP syntax values, and a DN under an existing parent OU. For instance, `uid=legacy` under `organizationalPerson` still needs `cn` and `sn` per the person schema; `posixGroup` needs `cn` and `gidNumber`.

### 14.2. Test Matrix

| Test Case | Query/Condition | What to Verify |
| --- | --- | --- |
| Matching entity type | `PersonRepository.findByUid("lan")` | Finds Lan; DN and field mapping are accurate |
| Same structural class, different auxiliary | `findByUid("nam")` | Nam (`inetOrgPerson`) is still found despite lacking `posixAccount` |
| Legacy entity | `findByUid("legacy")` | Verify behavior against `PersonEntry` contract by testing type filter and mapping rather than assuming |
| Different branch | Search for `reader` via `PersonRepository` | Does not accidentally read `ou=services` accounts |
| Group entry | Search for `devs` via `PersonRepository` | Does not map `posixGroup` as a person |
| Explicit `objectClass` filter | `(&(objectClass=inetOrgPerson)(uid=lan))` | `LdapTemplate`/`ldapsearch` matches test data |
| Two required `objectClass` values | `(&(objectClass=inetOrgPerson)(objectClass=posixAccount))` | Selects only test entries carrying both classes |
| OR of two types | `(|(objectClass=inetOrgPerson)(objectClass=organizationalPerson))` | Understand inheritance overlap and avoid double-counting |
| Scope | `ONELEVEL` vs. `SUBTREE` with child OUs | Verify location-based differences |
| Relative base | `@Entry.base="ou=people"`, `ContextSource.base=dc=...` | Effective DN is accurate without duplicating suffixes |
| Missing `mail` attribute | Person without email | Mapper/DTO handles `null` per contract |
| Duplicate UID in another OU | `uid=lan` also in `ou=contractors` | Query stays in scope; handles multiple results when broadened |
| Restricted ACLs | Bind account can read only one OU | Do not treat hidden entries as non-existent globally |
| Invalid schema add | Seed/Add missing `sn` or wrong `objectClass` | LDAP rejects properly; do not equate with empty query |
| Rename/move | Move Lan outside `ou=people` | Entry still exists, though repository scope may no longer cover it |
| Server size/time limits | Limit Search or test large data | Do not claim complete results if truncated |
| Special filter input | UID containing `*`/parentheses if schema allows | Builder escapes properly without unexpectedly widening Search |

### 14.3. Java Test for Repository and LdapTemplate

An integration test can run **with the same Bind account and dataset**:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

// This is an illustrative skeleton; repository/template and LDAP test data
// must be injected/seeded by the project's test configuration.
class PersonRepositoryIntegrationTest {
    private PersonRepository personRepository;
    private PersonSearchAdapter personSearchAdapter;

    @Test
    void shouldFindInetOrgPersonByUid() {
        List<PersonEntry> entries =
            personRepository.findByUid("lan");

        assertEquals(1, entries.size());
        assertEquals("lan", entries.get(0).getUid());

        List<PersonSearchAdapter.PersonSummary> mapped =
            personSearchAdapter.findByUid("lan");
        assertEquals(1, mapped.size());
        assertEquals("lan", mapped.get(0).uid());
    }
}
```

**This is only a skeleton, not a standalone runnable test**: it requires `@SpringBootTest` (or a compatible test context configuration), real dependency injection, directory seeding, and cleanup. Also test **negative cases that must not be returned**, such as legacy/service/group entries; verify each case against your library version's generated filters instead of writing assertions based on untested assumptions.

### 14.4. Crucial Practice: Verify the Repository's Actual Filter

If a use case requires `objectClass=inetOrgPerson` as a strict constraint, do not just assert that `findByUid("lan")` returns one expected entry—that could still pass with an overly broad query if your test data is too simple.

Create **control entries with the same UID/attribute but a different type or branch**, then verify the repository rejects the wrong entries. When needed, inspect test-environment LDAP access/audit logs or use suitable instrumentation to observe the **actual sent filter**; never enable full Bind/password tracing in production just to debug a derived query.

## 15. Repository Design Checklist for objectClasses

1. **Identify business entities:** employees, service accounts, or groups; never merge them into one entity merely because they share `cn`.
2. **Inspect the real schema:** structural classes, auxiliary classes, inheritance chains, MUST/MAY attributes, and server-permitted attributes.
3. **Set `@Entry.base` accurately:** relative to `ContextSource.base`, and check search scope for your use case.
4. **Set `@Entry.objectClasses` to the right entity type:** do not interpret the `objectClasses` array as an OR or an automatic permission grant.
5. **Write derived queries for data conditions:** `findByUid`, `findByMail` when supported, using accurate Java property/`@Attribute` names.
6. **Cross-check actual queries:** use `LdapTemplate`/`ldapsearch` and integration tests to verify `objectClass`/base/filter behavior in your library version.
7. **Protect data:** TLS, least-privilege Bind ACLs, API authorization, and DTOs instead of returning raw entries.
8. **Handle multi-valued/optional data:** do not treat `objectClass=inetOrgPerson` as guaranteeing every field is populated.
9. **Separate read filters from write rules:** `objectClasses` sufficient for reading do not guarantee Add/Modify obeys schema, naming rules, or ACLs.
10. **Account for limits and topology:** paging, size/time limits, referrals, replication, and completeness when reading all entries.
11. **Plan DN and schema changes:** renames/moves, legacy data imports, and adding auxiliary classes require migration plans.
12. **Keep filters safe:** never let HTTP clients arbitrarily specify `objectClass`, base DNs, or raw LDAP filter strings.

## 16. Self-Check Questions

1. **Is `@Entry(objectClasses={"inetOrgPerson"})` a Java interface or an LDAP schema?** It is metadata specifying the **LDAP object class** type bound to the Java entity.
2. **Does `@Entry(base="ou=people")` automatically create that OU?** No. It describes the DN scope; the OU must already exist in the directory.
3. **Can an LDAP entry's `objectClass` hold multiple values?** Yes. For example, an `inetOrgPerson` can simultaneously carry the auxiliary `posixAccount` class.
4. **Are `(objectClass=inetOrgPerson)` and `(mail=*)` equivalent?** No. One selects **entry type**, while the other checks **attribute presence**.
5. **Which filter clearly requires an entry to be both `inetOrgPerson` and `posixAccount`?** `(&(objectClass=inetOrgPerson)(objectClass=posixAccount))`.
6. **What should you use when either of two entry types is acceptable?** An LDAP OR filter, while accounting for inheritance overlap and mapping differences.
7. **Should `@Entry.objectClasses` be assumed to act as an OR by default?** No. It is entity metadata; verify exact library-version behavior or use explicit filters when precision matters.
8. **Does `findByUid("lan")` returning empty prove Lan does not exist?** No. Base, scope, `objectClass`, ACLs, filters, and search status all affect the result.
9. **Do Java `String`/`long` types determine `objectClass` or LDAP matching rules?** No. LDAP schema and Java mapping are separate layers.
10. **Why might a repository stop seeing an entry after Modify DN?** The entry moved outside the base searched by the repository, even though its `objectClass` did not change.
11. **Does `@Entry` grant LDAP read/write permissions?** No. Directory ACLs and application authorization must still be enforced.
12. **Why test with entries of different `objectClass` values sharing the same attribute?** To catch overly broad queries or broken mappings that single-entry happy-path tests miss.
13. **Does `findAll()` guarantee reading the entire directory?** No. Limits, paging, referrals, permissions, and concurrent changes still apply.
14. **Why shouldn't every entry type be mapped to `PersonEntry`?** Schemas, attributes, permissions, and business semantics differ; doing so risks misreading or corrupting writes.

**Takeaway:** `objectClass` is the foundation enabling LDAP servers to understand **entry types and schema constraints**, while `@Entry(objectClasses=...)` describes the LDAP entity type managed by Spring LDAP ODM and Spring Data LDAP repositories. Effective query scope is also shaped by **ContextSource/base DN, search scope, derived filters, ACLs, and completeness**. Verify behavior with `LdapTemplate`, `ldapsearch`, and integration tests containing control entries of different object classes; never treat annotations as access rights or assume every method generates the exact same filter, and never treat out-of-scope entries as valid business results.
