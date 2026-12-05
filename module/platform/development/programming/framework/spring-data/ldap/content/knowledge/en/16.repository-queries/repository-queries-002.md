# Mapping Java Property Names to Mapped LDAP Attributes

## Learning Objectives

In **Spring Data LDAP**, a method like `findByLoginId(...)` is declared using the **Java property name**, while the directory server stores and searches by **LDAP attributes** such as `uid`. After this lesson, you will be able to:

1. Distinguish between a Java entity field/property name, an attribute name in the LDAP schema, an attribute value, and an entry's DN.
2. Explain how `@Attribute(name = "...")` connects a Java property name to an LDAP attribute name when a **Spring Data LDAP repository derives a query from a method name**.
3. Read and write `findBy...` and `findBy...And...` methods, and spot invalid method names caused by mixing up the two naming systems.
4. Distinguish naming rules across **derived queries**, `@Query` declarations with LDAP filters, and `LdapTemplate`.
5. Verify actual mappings against a directory, understanding the roles of `@Id`, `@DnAttribute`, `objectClass`, schema, multi-valued attributes, and safe filters.

This lesson belongs to the **Repository Queries** chapter of the `SPRING_DATA_LDAP` module. The module focuses on accessing LDAP through repositories and mapping hierarchical entries to Java objects, alongside understanding DNs, schemas, `LdapTemplate` queries, CRUD operations, connection security, and directory testing.

## 1. Two Naming Systems Developers Must Distinguish

In the relational model, developers typically deal with Java fields and SQL column names. With LDAP, you need to distinguish more carefully:

| Concept | Example | Role |
| --- | --- | --- |
| **Java property/field** | `loginId`, `fullName`, `familyName` | Member name in the entity, chosen by the application developer |
| **LDAP attribute type** | `uid`, `cn`, `sn` | Name or OID defined by the LDAP schema |
| **LDAP attribute value** | `an.nguyen`, `An Nguyen`, `Nguyen` | Concrete data stored on an entry |
| **DN** | `uid=an.nguyen,ou=people,dc=example,dc=org` | Distinguished Name of the entry in the directory tree, composed of RDNs |
| **Object class** | `inetOrgPerson` | Defines which attributes are required or allowed by the schema |
| **Repository method name** | `findByLoginId` | Parsed by Spring Data into conditions based on **Java properties** |

The key point is that **`loginId` and `uid` do not have to share the same name**. The entity can declare `loginId` to match business terminology while the directory stores the standard `uid` attribute.

Conversely, if the entity has a `loginId` property and the repository declares `findByUid` simply because LDAP uses `uid`, Spring Data will not find a `uid` property on the entity and will throw an error during repository initialization.

### 1.1. Illustrating with an LDIF Entry

Suppose the directory contains the entry:

```ldif
dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen
mail: an.nguyen@example.org
mail: an.work@example.org
description: Engineering department employee
```

Each line after `dn` has the form `attributeType: value`. The two `mail` lines represent **two values of a single multi-valued attribute**. The `objectClass` values and schema define which attributes are allowed and required; for example, `person` requires `cn` and `sn`.

For example, to find the user with ID `an.nguyen`, the semantically equivalent LDAP filter is:

```text
(uid=an.nguyen)
```

Remember that `uid` in the filter is the **LDAP attribute name**. It does not depend on whether Java names the field `loginId`, `username`, or `accountCode`.

## 2. Declaring Mappings with Spring LDAP ODM

Spring LDAP uses **Object-Directory Mapping (ODM)** to populate Java object fields from LDAP entry values. Spring Data LDAP repositories operate on ODM-annotated entities.

Example:

```java
import java.util.Set;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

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
    private String loginId;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String familyName;

    @Attribute(name = "mail")
    private Set<String> emailAddresses;

    private String description;

    @Transient
    private String displayLabel;

    // Constructor, getters/setters as needed by the application.
}
```

This is an illustrative entity; production usage requires constructors and accessors appropriate for ODM. Two scoping details also need consistent configuration: `base = "ou=people"` is resolved relative to the **`ContextSource` base DN**, and the object classes must match actual directory data.

### 2.1. Side-by-Side Comparison of the Two Naming Systems

| Java Field | Annotation | LDAP Attribute | Illustrative LDIF Value |
| --- | --- | --- | --- |
| `dn` | `@Id` | **No corresponding data attribute**; this is the DN | `uid=an.nguyen,ou=people,...` |
| `loginId` | `@Attribute(name = "uid")` | `uid` | `an.nguyen` |
| `fullName` | `@Attribute(name = "cn")` | `cn` | `An Nguyen` |
| `familyName` | `@Attribute(name = "sn")` | `sn` | `Nguyen` |
| `emailAddresses` | `@Attribute(name = "mail")` | `mail` | Two email addresses |
| `description` | No `@Attribute` | `description` by default naming rule | `Engineering department employee` |
| `displayLabel` | `@Transient` | Not mapped to LDAP | UI-only purpose |

**`@Attribute(name = "...")` explicitly specifies the LDAP attribute name** when it differs from the Java field name. Without this annotation, ODM maps by field name by default: `description` → `description`. With `@Transient`, ODM neither reads nor writes the field as an LDAP attribute.

**`@Id` is an important exception:** the `dn` field holds the Distinguished Name, usually of type `javax.naming.Name`. It is not an arbitrary LDAP attribute named `dn`, and finding an entry by DN is a different kind of lookup from searching by `uid`.

### 2.2. Name Resolution Flow in Derived Queries

```mermaid
flowchart LR
    A["findByLoginId('an.nguyen')"] --> B["Extract Java property name: loginId"]
    B --> C["@Attribute(name = 'uid')"]
    C --> D["LDAP condition based on uid"]
    D --> E["Directory returns matching entry"]
    E --> F["ODM maps entry to PersonEntry"]
```

This is a **conceptual** flow, not a class-by-class description of Spring Data internals. The framework may also add `objectClass` constraints, scope limits from `@Entry`, escaping, and version-specific details.

## 3. Writing Derived Queries with Java Property Names

When extending `LdapRepository<PersonEntry>`, Spring Data LDAP can derive queries from method names declared in the repository interface.

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByLoginId(String loginId);

    List<PersonEntry> findByFamilyName(String familyName);

    List<PersonEntry> findByFullName(String fullName);

    List<PersonEntry> findByFamilyNameAndLoginId(
        String familyName, String loginId
    );

    List<PersonEntry> findByDescription(String description);
}
```

Reading them one by one:

- `findByLoginId("an.nguyen")`: identifies Java property `loginId`, resolves `@Attribute(name = "uid")`, and searches by LDAP attribute `uid`.
- `findByFamilyName("Nguyen")`: property `familyName` maps to LDAP `sn`.
- `findByFullName("An Nguyen")`: property `fullName` maps to LDAP `cn`.
- `findByFamilyNameAndLoginId("Nguyen", "an.nguyen")`: combines two conditions with AND; each part maps from its Java property to its LDAP attribute.
- `findByDescription(...)`: the `description` field has no `@Attribute`, so ODM uses the default name `description`.

### 3.1. How to Read the Resulting Filters

The two methods:

```java
findByLoginId("an.nguyen");
findByFamilyNameAndLoginId("Nguyen", "an.nguyen");
```

correspond in intent to the LDAP conditions:

```text
(uid=an.nguyen)
(&(sn=Nguyen)(uid=an.nguyen))
```

These are **semantically illustrative filters**. Do not assume the exact string sent to the server matches these examples verbatim: Spring Data LDAP may add `objectClass` conditions or search base constraints, and will encode values according to proper filter syntax.

When querying through the repository, you write **`findByFamilyName`**, even though the underlying filter uses **`sn`**. That relationship is essential to keep straight.

### 3.2. Common Method Naming Mistakes

With the entity from section 2, the following declarations **do not match** Java field names:

```java
// WRONG in this model: the entity has no "uid" property.
List<PersonEntry> findByUid(String uid);

// WRONG in this model: the entity has no "sn" property.
List<PersonEntry> findBySn(String sn);

// WRONG in this model: the entity has no "cn" property.
List<PersonEntry> findByCn(String cn);
```

They can only become valid derived queries if the entity **actually** declares the corresponding properties (`uid`, `sn`, `cn`). Putting `@Attribute(name = "uid")` on `loginId` does not create a Java property named `uid`.

This error surfaces when Spring creates the repository at startup, typically as a property/query method parsing error. **The Java compiler only checks that the method signature is valid Java syntax; it does not validate derived query names against entity properties.** You need Spring context startup tests or repository tests to catch these issues early.

### 3.3. Method Names, Parameter Types, and Uniqueness

A method returns `List<PersonEntry>` because LDAP can return **multiple entries** sharing the same `sn`, `cn`, or even `uid` across different branches. Never assume `uid` is globally unique across the entire directory unless backed by explicit policy and exact search scope.

Suffixes like `And`, `Or`, `NotNull`, and `StartingWith` are supported by Spring Data according to the **specific capabilities of the LDAP module**. Do not assume every keyword from Spring Data JPA translates to LDAP. Sorting and pagination also depend on LDAP controls and server integration, and must be verified separately when needed.

## 4. When Using `@Query`: Write LDAP Attribute Names

Not every query should be derived from a method name. For explicit LDAP filter expressions, Spring Data LDAP lets you declare `@Query` on repository methods.

**Critical difference:** Inside a `@Query` filter string, attribute names must be **LDAP attribute names**, not Java properties.

```java
import java.util.List;

import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.ldap.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends LdapRepository<PersonEntry> {

    // Derived query: the part after By uses Java property names.
    List<PersonEntry> findByFamilyNameAndLoginId(
        String familyName, String loginId
    );

    // Explicit LDAP query: sn and uid are LDAP attributes.
    @Query("(&(sn=:familyName)(uid=:loginId))")
    List<PersonEntry> searchByIdentity(
        @Param("familyName") String familyName,
        @Param("loginId") String loginId
    );
}
```

In the annotation:

- `sn` and `uid` are **LDAP attributes** understood by the directory server.
- `:familyName` and `:loginId` are **bind parameter names**; they are not LDAP attributes.
- `searchByIdentity` is the Java method name, while the search condition is explicitly declared by `@Query`.

Comparison summary:

| Where Written | Which Name Is Used? | Example |
| --- | --- | --- |
| Derived method | **Java property** | `findByFamilyNameAndLoginId(...)` |
| `@Attribute` annotation | **LDAP attribute** | `@Attribute(name = "sn")` |
| `@Query` filter string | **LDAP attribute** | `(sn=:familyName)` |
| Placeholder name in `@Query` | **Bound Java parameter name** | `:familyName` |
| Method name annotated with `@Query` | Business name chosen by the author | `searchByIdentity(...)` |

For standard `@Query` parameters, Spring Data LDAP encodes values according to LDAP filter escaping rules. However, **never concatenate raw input** into filters, and do not assume SpEL expressions or property placeholders inside `@Query` receive the same escaping as normal parameters: the Spring Data LDAP documentation warns that those expression forms require ensuring appropriate escaping yourself.

### 4.1. An Incorrect `@Query` Example

```java
// WRONG: familyName and loginId are Java names,
// not LDAP attributes of the sample entry.
@Query("(&(familyName=:familyName)(loginId=:loginId))")
List<PersonEntry> findWithWrongFilter(
    @Param("familyName") String familyName,
    @Param("loginId") String loginId
);
```

This code may still initialize and execute a filter with attribute names `familyName` and `loginId`, but typical directory servers do not have them in the sample `inetOrgPerson` schema. The result may be empty or fail depending on the schema/server. Fix it by using `sn` and `uid` in the filter.

Not every semantically wrong string fails early: unlike derived queries, handwritten filters may not be checked against Java ODM properties before being sent to the server.

## 5. When Using `LdapTemplate`: Attribute Names Are Also LDAP Names

Spring LDAP provides `LdapTemplate` for direct searching and object mapping. With `LdapQueryBuilder`, names passed to `where(...)` are **LDAP attribute names**.

```java
import java.util.List;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class PersonDirectorySearch {

    private final LdapTemplate ldapTemplate;

    public PersonDirectorySearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonEntry> findByUidAndSurname(
            String loginId, String familyName) {

        LdapQuery ldapQuery = query()
            .base("ou=people")
            .where("uid").is(loginId)
            .and("sn").is(familyName);

        return ldapTemplate.find(ldapQuery, PersonEntry.class);
    }
}
```

Here:

1. `where("uid")` and `and("sn")` use **LDAP names** because the query builder constructs schema-level filters.
2. `PersonEntry.class` specifies the Java type that ODM maps returned entries into.
3. Java variables `loginId` and `familyName` only hold the **values** passed into the filter.
4. `base("ou=people")` selects the search branch relative to the configured base DN; it is not derived from Java field names.
5. Use `where(...).is(value)` or other Spring LDAP binding/escaping APIs. Avoid concatenating user values into LDAP filter strings.

**Same requirement, three different syntaxes:**

```java
// Repository derived method: Java property names.
repository.findByFamilyNameAndLoginId("Nguyen", "an.nguyen");

// Repository @Query: sn/uid written inside the LDAP filter.
// repository.searchByIdentity("Nguyen", "an.nguyen");

// LdapTemplate query builder: LDAP attribute names as strings.
ldapTemplate.find(
    query().base("ou=people")
        .where("sn").is("Nguyen")
        .and("uid").is("an.nguyen"),
    PersonEntry.class
);
```

These snippets are shown side-by-side for comparison. `repository` and `ldapTemplate` must be wired from your actual application configuration.

## 6. DN, RDN, and Property Names: Three Things to Separate

Sample DN:

```text
uid=an.nguyen,ou=people,dc=example,dc=org
```

Here `uid=an.nguyen` is the **RDN**, while the entire string is the entry's **DN**. There are two related but distinct mappings:

- `@Id private Name dn` maps the **entry's DN**.
- `@Attribute(name = "uid") private String loginId` maps the **value of the LDAP `uid` attribute**.

If a repository extends `LdapRepository<PersonEntry>`, CRUD operations based on **ID/DN** have different semantics from query methods like `findByLoginId(...)`. The DN identifies the entry in the tree; `loginId` is just a search criterion.

### 6.1. Role of `@DnAttribute`

ODM also provides `@DnAttribute` to tie a field to a component of the DN, for example in another model:

```java
@Attribute(name = "uid")
@org.springframework.ldap.odm.annotations.DnAttribute(
    value = "uid", index = 0
)
private String loginId;
```

`@DnAttribute` can extract values from the RDN and, when all components with `index` are declared, help ODM compute the DN during create/update operations. It **does not change the fundamental rule** that derived queries use the Java property name `loginId`. For a field that serves as both a DN component and a data attribute, check how ODM maps it under your configuration. Do not treat `@DnAttribute` as an automatic fix for mixing up Java and LDAP names.

Changing a `uid` used as an RDN may involve a **rename/ModifyDN** operation and should not be treated like updating a regular attribute such as `description`. CRUD operations and moving entries belong to a separate lesson; here we only need to distinguish entry identity from query criteria.

## 7. Even When Names Match, You Still Need to Understand Schemas and Data Types

When a Java field and an LDAP attribute share the same name, such as `description`, default rules keep mapping simple. However, matching names **do not guarantee** every query will be valid.

### 7.1. Attributes Must Be Allowed by the Schema

The LDAP schema defines which attributes an object class supports, their data types, and their matching rules. For example, `inetOrgPerson` typically includes `uid` and `mail` and inherits required attributes such as `cn` and `sn`.

If a Java entity declares:

```java
@Attribute(name = "favoriteColor")
private String favoriteColor;
```

but the directory server does not define or allow `favoriteColor` on the corresponding entry, no annotation or repository method will automatically make the schema valid. Searches may return nothing, and writes may be rejected by the server.

### 7.2. Multi-Valued Attributes Need Appropriate Java Types

The sample entry has two `mail` values, so the sample entity uses:

```java
@Attribute(name = "mail")
private Set<String> emailAddresses;
```

Do not replace a collection with a single `String` when the business domain needs to preserve all addresses. Querying by a single value of a multi-valued attribute requires verifying the semantics of the operators supported by your Spring Data LDAP version; when explicit LDAP filter control is needed, use `@Query` or `LdapTemplate` and test against the directory.

Do not assume values of a multi-valued LDAP attribute have a stable order. Do not blindly pick the "first" element as the primary email unless the directory enforces such a convention.

### 7.3. Java Types and LDAP Comparison Are Different Layers

Java `String` does not dictate how LDAP performs comparisons. One attribute might use a case-insensitive matching rule, while another follows different rules. Java's `equals` is not the server's LDAP matching rule.

Misspelling an attribute name can silently yield empty results even though Spring still initializes the repository. Therefore, test against a real directory schema and data rather than relying solely on compilation.

### 7.4. Nested Properties Do Not Automatically Represent LDAP Structure

Spring Data has property-path parsing rules (such as nested expressions) at the repository framework level. However, an **LDAP entry is a set of attributes**, with no nested-object concept equivalent to JPA relationships. Do not assume `findByAddressCity(...)` will traverse the DN tree or search attributes of another entry. Check how the LDAP store actually supports such paths; if you need to query across multiple branches or entries, design dedicated LDAP queries.

## 8. Refactoring Entities Without Breaking Mappings

Suppose the team wants to rename the Java field `familyName` to `surname` to unify the domain model, while LDAP still stores the standard `sn` attribute.

**Before:**

```java
@Attribute(name = "sn")
private String familyName;

// Repository
List<PersonEntry> findByFamilyName(String familyName);
```

**After:**

```java
@Attribute(name = "sn")
private String surname;

// Repository
List<PersonEntry> findBySurname(String surname);
```

What must change are the **Java field name and the derived query method**. The LDAP name `sn` in `@Attribute` remains unchanged; existing LDAP entries do not need schema changes just because a Java field was refactored.

If you also have `@Query("(&(sn=:surname)(uid=:loginId))")`, `sn` and `uid` inside the filter remain LDAP names. Only the bind parameter `:surname` needs to match `@Param("surname")` if you rename the parameter.

Conversely, if the **LDAP schema actually renames an attribute** from `employeeCode` to `staffId`, you must update the mapping and any manual filters using the old name, even if you keep the Java field name unchanged. That is a directory-level change, which usually requires a data migration plan and server testing.

### Impact Table for Renames

| Change | Derived Query | `@Attribute` | Filter String in `@Query`/`LdapTemplate` |
| --- | --- | --- | --- |
| Rename Java `familyName` → `surname`, LDAP stays `sn` | Must change `findByFamilyName` → `findBySurname` | Keep `name = "sn"` | Keep LDAP name `sn` |
| Rename LDAP attribute in schema `employeeCode` → `staffId` | Can keep method name if Java property stays the same | Must update LDAP attribute name | Must update filters to use the new attribute name |
| Rename parameter `familyName` → `surname` | Not required if method name still parses properly, though signature should stay consistent | Unrelated | Update `@Param`/placeholder when using named binding |
| Change RDN/DN to move an entry | Cannot be derived from renaming a field | Insufficient to move an entry | Requires dedicated LDAP rename/move operation |

## 9. Diagnosing Errors and Verifying Mappings

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| Startup error `"No property 'uid' found..."` | Calling `findByUid` when entity only has `loginId` | Inspect entity property names; rename method to `findByLoginId` |
| Derived query runs but returns no results | Mapping points to wrong attribute; wrong base DN; ACL hides data; filter mismatch | Compare `@Attribute` against LDIF/schema; test query via LDAP client with appropriate credentials |
| `@Query` returns empty even though derived query works | Java names written inside raw LDAP filter | Fix filter to use LDAP names like `sn`, `uid` |
| Returns results from unexpected directory branch | Search base/scope too broad or incorrect | Check `@Entry(base=...)` and `ContextSource` base DN |
| Entry found, but field mapped incorrectly or null | Wrong attribute name, missing read permission, incompatible type converter | Inspect raw LDAP attributes returned and ODM mapping |
| Only one email read despite directory having several | Model uses a single-valued field for a multi-valued attribute | Use an appropriate collection type; test with multi-valued entries |
| Updating `loginId` keeps the entry's old DN | Confusing an attribute with DN/RDN | Clarify renaming policy; use rename/ModifyDN when needed |
| Valid filter fails with read denied | Server ACL or bind DN lacks permissions | Check service account permissions and TLS/bind configuration |
| Filter derived from input errors or alters condition | Raw string concatenation into LDAP filter | Use `@Query` named parameters or `LdapQueryBuilder` |

### 9.1. Integration Testing with a Directory

Create test data comprehensive enough to catch mapping mistakes:

```ldif
dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen
mail: an.nguyen@example.org

dn: uid=lan.tran,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan.tran
cn: Lan Tran
sn: Tran
mail: lan.tran@example.org
```

In a test environment with the corresponding base DN and schema configured:

1. Call `findByLoginId("an.nguyen")`, expect An's entry, and check that `dn` and `loginId` are populated.
2. Call `findByFamilyName("Nguyen")`, verify `familyName` is mapped from `sn`.
3. Call `findByFamilyNameAndLoginId("Nguyen", "lan.tran")`, expect no results since both conditions do not match the same entry.
4. Compare `@Query("(&(sn=:familyName)(uid=:loginId))")` against the equivalent derived query.
5. Test an input containing special LDAP filter characters through proper binding/escaping APIs to confirm query safety.
6. Test a bind account with read access to only a subset of attributes to verify results accurately reflect ACLs.

Do not use real user data in test suites. Connect to test directories over LDAPS/StartTLS with certificate verification as appropriate for the environment; limit search scope and result counts to avoid unnecessary load.

## 10. Self-Check Questions

**Question 1.** An entity has `@Attribute(name = "uid") private String loginId;`. Which method properly derives a query from the Java property?

A. `findByUid(String value)`  
B. `findByLoginId(String value)`  
C. `findByDn(String value)`

**Question 2.** With `@Attribute(name = "sn") private String familyName;`, which annotation uses the correct LDAP attribute name?

A. `@Query("(familyName=:name)")`  
B. `@Query("(sn=:name)")`

**Question 3.** When renaming the Java field `familyName` → `surname` while LDAP remains `sn`, what parts need to be updated?

**Question 4.** If an entry has multiple `mail` values, can you rely on the first value's position to determine the primary email?

**Answers and Explanations:**

- **1 — B.** Derived queries use the property name `loginId`. `@Attribute` maps this property to LDAP `uid`.
- **2 — B.** Raw filter strings in `@Query` use the LDAP attribute name `sn`; `:name` is the bind parameter name.
- **3.** Rename the field and the corresponding derived method, e.g., `findBySurname(...)`; keep `@Attribute(name = "sn")`. If `@Query` is present, keep the LDAP name `sn` and only sync the bind parameter name if you renamed it.
- **4.** No. LDAP does not guarantee ordering of multi-valued attributes; a separate business rule is needed to identify the primary address.

## 11. Key Takeaways

When writing queries in a **Spring Data LDAP repository**, always ask: **"Is the name I am typing a Java property name or an LDAP attribute name?"**

- **`findBy...`:** uses **Java property** names parsed by Spring Data.
- **`@Attribute(name = "...")`:** links a Java property to a schema-defined **LDAP attribute** name.
- **`@Query`, `LdapTemplate.where(...)`:** write filters using **LDAP attribute** names.
- **`@Id`:** stores the entry's DN; it is not a data attribute named `dn`.
- **`@DnAttribute`:** links a field to a DN/RDN component; it does not change derived method naming rules.

Understanding this relationship helps you read repository code faster, avoid query bugs during refactoring, test accurately against directories, and maintain safe rules for LDAP filters, connections, and access control.

## References

1. [Spring Data LDAP — Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html) — derived queries, `@Query`, and parameter escaping.
2. [Spring Data LDAP — Defining Query Methods](https://docs.spring.io/spring-data/ldap/reference/repositories/query-methods-details.html) — method name parsing and property expressions.
3. [Spring Data LDAP — Usage](https://docs.spring.io/spring-data/ldap/reference/ldap/usage.html) — ODM entities and `LdapRepository`.
4. [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html) — `@Entry`, `@Id`, `@Attribute`, `@Transient`, `@DnAttribute`.
5. [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html) — building safe LDAP filters.
6. [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html) — entries, DNs, object classes, and attributes.
