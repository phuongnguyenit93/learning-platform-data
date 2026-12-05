# Reading Objects with LdapTemplate and ODM Mapping

## Learning Objectives

**Spring LDAP** allows directory operations at two levels: working directly with DNs and LDAP attributes, or **mapping an LDAP entry to a Java object** using Object-Directory Mapping (**ODM**). In the **ODM operations** chapter, this lesson focuses on how to **read objects** via `LdapTemplate` and ODM annotations.

After this lesson, you will be able to:

1. Explain the flow **LDAP entry → LDAP attributes → ODM mapping → Java object** and distinguish it from JPA/JDBC.
2. Define an ODM class with `@Entry`, `@Id`, `@Attribute`; understand the roles of DN, objectClass, and attribute names in the schema.
3. Use `LdapTemplate.findByDn(...)` to load a single object from a DN and `LdapTemplate.find(...)` to search for multiple objects using a filter.
4. Handle missing attributes, multi-valued attributes, Java names differing from LDAP names, and data types requiring conversion.
5. Distinguish errors for **entry not found**, **invalid mapping**, **insufficient permissions**, and **LDAP connection**; test on a suitable LDAP server.

The content uses Spring LDAP's `ContextSource`, `LdapTemplate`, and ODM. The principles regarding DN, schema, filter, and TLS continue to apply when an application uses `LdapClient` or JNDI; however, the ODM APIs introduced here belong specifically to Spring LDAP.

## 1. Why Use ODM When Reading LDAP?

Suppose the directory has an employee entry:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Tran
sn: Tran
mail: lan@example.org
telephoneNumber: +84 90 111 2222
telephoneNumber: +84 28 3822 0000
~~~

Without ODM, an application can read each attribute individually:

~~~java
DirContextOperations ctx = ldapTemplate.lookupContext(dn);

String fullName = ctx.getStringAttribute("cn");
String email = ctx.getStringAttribute("mail");
String[] phones = ctx.getStringAttributes("telephoneNumber");
~~~

This approach works well for flexible operations, but when a system repeatedly needs to map many entries into business objects, lines reading by string names become repetitive. ODM lets you define the **Java class and mapping rules** once, and then use `LdapTemplate` to load the populated object.

Target example:

~~~java
DirectoryPerson person =
    ldapTemplate.findByDn(dn, DirectoryPerson.class);

System.out.println(person.getFullName());
~~~

Here, `getFullName()` is a getter on the Java object. It is populated from the LDAP attribute `cn` via an annotation, without requiring the Java property to have the exact name `cn`.

### Object Reading Flow

~~~mermaid
flowchart LR
    A["DN or LDAP filter"] --> B["LdapTemplate"]
    B --> C["ContextSource / LDAP server"]
    C --> D["LDAP entry and Attributes"]
    D --> E["Spring LDAP ODM mapper"]
    E --> F["@Entry / @Id / @Attribute"]
    F --> G["DirectoryPerson"]
    G --> H["Service / API"]
~~~

**ODM does not replace the LDAP server.** Authentication, read permission checks, search scope, filters, TLS, and query limits are still governed by `ContextSource`, `LdapTemplate`, and the LDAP server. ODM primarily addresses **how an entry is represented as a Java object**.

## 2. Essential ODM Annotations

Spring LDAP ODM defines annotations in the `org.springframework.ldap.odm.annotations` package.

| Annotation | Role | Example |
| --- | --- | --- |
| `@Entry` | Marks a class representing an LDAP entry; declares objectClasses and optionally a base DN | `@Entry(base = "ou=people", objectClasses = {"inetOrgPerson", ...})` |
| `@Id` | Marks the field holding the entry's DN, typically of type `javax.naming.Name` | `@Id private Name dn;` |
| `@Attribute` | Binds a Java field to an LDAP attribute name | `@Attribute(name = "cn") private String fullName;` |
| `@DnAttribute` | Binds a field to an RDN component to support name handling in the ODM model | Used when the model needs to extract/construct a DN component |
| `@Transient` | Excludes a field from LDAP data mapping | For computed data that exists only in Java |

Annotations are read by Spring LDAP's mapping mechanism; they do **not** create new objectClasses in the server or automatically modify the schema.

### 2.1. Java Class Representing an Entry

Full definition of an object type:

~~~java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top",
        "person",
        "organizationalPerson",
        "inetOrgPerson"
    }
)
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    // Java field name differs from the LDAP attribute name.
    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    @Attribute(name = "telephoneNumber")
    private String[] phoneNumbers;

    public DirectoryPerson() {
        // ODM needs to be able to instantiate the object.
    }

    public Name getDn() {
        return dn;
    }

    public String getUid() {
        return uid;
    }

    public String getFullName() {
        return fullName;
    }

    public String getSurname() {
        return surname;
    }

    public String getEmail() {
        return email;
    }

    public String[] getPhoneNumbers() {
        return phoneNumbers;
    }
}
~~~

Key points to remember:

- `@Entry` declares the class mapped from the corresponding entry type. `objectClasses` must match the directory's actual schema and data; the example here is for `inetOrgPerson`, not a default for every kind of account.
- `@Id` is the **DN**, for example `uid=lan,ou=people,dc=example,dc=org`. A DN is a name/location in the tree, not an auto-incrementing numeric id like in SQL.
- `@Attribute(name = "cn")` allows Java to name the field `fullName`, while the data comes from the `cn` attribute.
- `telephoneNumber` can have multiple values. This example uses `String[]` to represent it, though the **order** of values in LDAP carries no priority meaning unless business logic defines one.
- A no-argument constructor and field access according to ODM rules must be ensured. In practice, setters/validation can be added according to domain model needs.

**Note:** The DN and the `uid` attribute are related but not identical. `@Id` reads the entry name, whereas `@Attribute(name = "uid")` reads the `uid` attribute from the data returned by the server. When moving an entry to another OU, the DN may change while `uid` remains unchanged.

### 2.2. Two Levels of Base DN to Distinguish

Usage example:

~~~text
ContextSource base: dc=example,dc=org
@Entry base:       ou=people
Relative DN:       uid=lan,ou=people
Full DN:           uid=lan,ou=people,dc=example,dc=org
~~~

- `ContextSource.base` defines the **relative naming context** in which `LdapTemplate` typically operates.
- `@Entry(base = "ou=people")` describes the base location of the object type in the mapping.
- The DN argument passed to a specific operation must follow the **convention of the API being used and ContextSource**; in the `findByDn` example below, the DN includes `ou=people` without duplicating the base `dc=example,dc=org`.

Do not concatenate DN strings directly from user input. Use `LdapNameBuilder` for proper RDN escaping and verify that the user is authorized to read the target object.

## 3. Reading a Single Object with `findByDn`

`LdapTemplate.findByDn(Name dn, Class<T> clazz)` is a concise way to read an entry **whose DN is already known** into an object of an ODM class.

Service example:

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryPersonService {

    private final LdapTemplate ldapTemplate;

    public DirectoryPersonService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public DirectoryPerson findLan() {
        Name dn = LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", "lan")
            .build();

        return ldapTemplate.findByDn(dn, DirectoryPerson.class);
    }
}
~~~

**Step-by-step breakdown:**

1. `LdapNameBuilder` safely builds the relative DN `uid=lan,ou=people`.
2. `LdapTemplate` uses `ContextSource` to access the LDAP server and look up the target entry.
3. The ODM mapper reads the relevant attributes and instantiates a `DirectoryPerson`.
4. `@Id` receives the DN; fields with `@Attribute` receive the corresponding values if returned by the server and permitted by read permissions.

Data available for use after reading:

~~~java
DirectoryPerson person = service.findLan();

System.out.println(person.getUid());      // lan
System.out.println(person.getFullName()); // Lan Tran
System.out.println(person.getEmail());    // lan@example.org

String[] phones = person.getPhoneNumbers();
if (phones != null) {
    for (String phone : phones) {
        System.out.println(phone);
    }
}
~~~

This is a functional example; logging personally identifiable data or user phone numbers in production systems is discouraged. In real applications, map the object to a DTO containing only the data the API actually needs.

### 3.1. When to Prefer `findByDn`?

- You **already know the exact DN** from a prior workflow or data.
- You need to retrieve **a single entry** rather than searching across an entire subtree.
- The DN is still valid, matches `ContextSource.base`, and the entry belongs to an objectClass accepted by the mapper.

If you only know `uid` and do not know which OU the entry lives in, do not guess the DN. Search with a safe filter within the appropriate base and scope.

### 3.2. Non-Existent Entry

When the DN is wrong or the entry has been deleted/moved, `findByDn` may throw a name lookup error from LDAP (typically `org.springframework.ldap.NameNotFoundException` depending on the lookup implementation of the version used).

If the business logic wants to represent "present or absent", you can normalize it in the repository:

~~~java
import java.util.Optional;
import javax.naming.Name;

import org.springframework.ldap.NameNotFoundException;

public Optional<DirectoryPerson> findOptionalByDn(Name dn) {
    try {
        return Optional.ofNullable(
            ldapTemplate.findByDn(dn, DirectoryPerson.class)
        );
    } catch (NameNotFoundException ex) {
        return Optional.empty();
    }
}
~~~

This snippet illustrates a method in a repository/service with an `ldapTemplate` field. Only use `Optional.empty()` to represent **entry not found**; do not broadly catch permission, schema, mapper, or connection errors and treat them as if the user does not exist.

More importantly, a not-found error can also be caused by an **incorrect base DN or parent OU**, so verify the configuration before directly translating it into an HTTP 404 for the end user.

## 4. Finding Multiple Objects by Filter with `find`

When the DN is not known in advance, `LdapTemplate.find(LdapQuery query, Class<T> clazz)` can execute an LDAP Search and map matching entries into a list of objects.

Example query by `uid`:

~~~java
import java.util.List;

import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public List<DirectoryPerson> findByUid(String uid) {
    LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("uid").is(uid);

    return ldapTemplate.find(query, DirectoryPerson.class);
}
~~~

The result is a `List<DirectoryPerson>`; if the search base exists but no entry matches the filter, a normal search result is an empty list. It does not throw `NameNotFoundException` merely because **the filter did not match**.

Explanation:

- `base("ou=people")` restricts the search area relative to `ContextSource.base`.
- `where("uid").is(uid)` builds the filter via Spring LDAP's API, avoiding direct concatenation of user-supplied filter strings.
- `find(...)` executes the search through the LDAP server and maps found entries using ODM annotations.
- The result may contain multiple entries if `uid` is not guaranteed unique within the search scope; the LDAP schema does not automatically guarantee that a `uid` attribute is a unique key across an entire subtree.

If exactly one object is required, you can use `findOne(...)` as supported by your API version, but you must **define the rule when there are 0 or multiple results**, and test it. Do not simply take `results.get(0)` and assume it is the only person: LDAP Search does not guarantee ordering without a sort control.

### 4.1. DNs and Filters Use Different Escaping Rules

The following two cases **differ in syntax and purpose**:

~~~java
// When the DN is known, escape according to LDAP naming structure.
Name dn = LdapNameBuilder.newInstance()
    .add("ou", "people")
    .add("uid", uid)
    .build();

// When searching, use Spring LDAP's LDAP filter builder.
LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .where("uid").is(uid);
~~~

Do not concatenate manually:

~~~java
// Avoid building filters with untrusted input like this:
String unsafeFilter = "(uid=" + uid + ")";
~~~

If `uid` contains characters with special meaning in LDAP filters, string concatenation can produce a malformed filter or cause LDAP injection. The DN builder handles **name escaping**, while the filter builder handles **filter expression escaping**.

### 4.2. Search Scope and Limits

When searching for multiple objects, specify the search scope: only the base entry itself, one child level, or the entire subtree. With multi-level data, the scope affects the number of entries found and processing time.

If the entire directory has tens of thousands of entries, `find(...)` returning `List<T>` can consume significant memory. You should restrict the scope, load only needed attributes, or use search APIs with paging mechanisms (RFC 2696) when the problem genuinely requires handling large volumes. **ODM mapping does not automatically turn every search into a paged search.**

## 5. Comparing ODM with Reading via `lookupContext` and Mappers

Spring LDAP supports multiple levels of abstraction. Choosing the right API avoids unnecessary code complexity.

| Reading Approach | Result | When Appropriate | Points to Note |
| --- | --- | --- | --- |
| `ldapTemplate.lookupContext(dn)` | `DirContextOperations` | Inspect/modify attributes of a single DN directly | Call getters manually for each attribute |
| `ldapTemplate.lookup(dn, mapper)` | Object created by `ContextMapper`/`AttributesMapper` | Custom mapping per query | Must write the mapper yourself |
| `ldapTemplate.search(..., mapper)` | List of mapped results | Filter-based search with flexible data mapping | Mapper is usually defined by the application |
| `ldapTemplate.findByDn(dn, clazz)` | ODM object for a single DN | Class already has full annotation declarations | Depends on the class's mapping structure |
| `ldapTemplate.find(query, clazz)` | ODM `List<T>` | Filter-based search returning typed objects | Need to manage scope, result count, and exceptions |

Direct comparison:

~~~java
// 1. Read attribute directly.
DirContextOperations entry = ldapTemplate.lookupContext(dn);
String name = entry.getStringAttribute("cn");

// 2. Read using ODM.
DirectoryPerson person =
    ldapTemplate.findByDn(dn, DirectoryPerson.class);
String nameFromObject = person.getFullName();
~~~

With the ODM approach, the `cn → fullName` mapping is defined once in the class. However, if a query only needs one or two attributes or the LDAP data does not match the domain model, `AttributesMapper`/`ContextMapper` can be simpler and easier to control.

**Do not equate ODM with JPA.** Spring LDAP ODM does not inherently provide a persistence context, lazy-loading relationships, RDBMS-style transactions, or automatic detection/syncing of every object change. Updating LDAP, when needed, must use supported APIs like `ldapTemplate.update(...)` or `modifyAttributes(...)` and respect schema and ACLs.

## 6. Mapping Edge Cases to Handle Carefully

### 6.1. Missing or Unreadable LDAP Attributes

If `mail` does not exist, the object's `email` field may be `null` depending on the field/mapper type. If an ACL hides this attribute, the result may also omit it.

Do not conclude "has no email" solely because `getEmail() == null` if the business logic must distinguish between **unassigned**, **not permitted to read**, and **field missing from mapping**. This situation differs from a non-existent entry.

### 6.2. Multi-Valued LDAP Attributes

With:

~~~ldif
telephoneNumber: +84 90 111 2222
telephoneNumber: +84 28 3822 0000
~~~

the `String[] phoneNumbers` field can receive multiple values if the mapper and schema allow. Do not rely on `phoneNumbers[0]` as the "primary number": multi-valued LDAP attributes do not define an order with business meaning.

If primary and secondary numbers need to be distinguished, design separate attributes or clear processing rules; ODM reading into an array does not create an inherent ordering.

### 6.3. Type Conversion and Binary Attributes

LDAP has many syntaxes: strings, booleans, numbers, timestamps, octet strings, etc. Not every attribute can be cast to `String`.

For example, `jpegPhoto` typically holds binary data. When mapping a `byte[]` field or a corresponding converter, verify that the server returns the expected data format and that Spring LDAP ODM supports the configured mapping. Never convert `byte[]` to a string using `toString()` and treat it as image content.

Similarly, `createTimestamp`, `entryUUID`, or operational attributes only appear when the server supports them and the client explicitly requests their names with appropriate ACLs; the `@Attribute` annotation does not automatically grant access or force the server to return operational attributes.

### 6.4. ObjectClass and Schema

`@Entry(objectClasses = ...)` specifies the type of entry the ODM class represents. It does not automatically create those `objectClass` values in the directory when merely **reading** data.

If the actual object uses the `organizationalUnit` class instead of `inetOrgPerson`, the `DirectoryPerson` class is not a suitable model. Define a class for each entry type and cross-check the schema, avoiding lumping every object into a single Java type and reading the wrong fields.

With `@Attribute(name = "cn")`, the difference between `cn`/`fullName` is explicitly declared. If you omit the annotation on a field whose name does not match the LDAP attribute, do not expect ODM to infer your application's naming convention.

### 6.5. DN Changes After Rename/Move

When an entry is renamed or moved from:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

to:

~~~text
uid=lan,ou=alumni,dc=example,dc=org
~~~

the old DN no longer points to that entry. An object read prior to the move may still hold the old `dn`; do not use it as proof of current location. After a successful operation, re-read using the new DN or adjust the model according to the designed API/business flow.

Directories may provide more stable identifiers than DN (such as `entryUUID` or `objectGUID` on corresponding servers), but do not assume these attributes always exist or are automatically mapped by ODM.

## 7. Error Handling When Reading with ODM

Using ODM is still an LDAP operation. Classifying errors at the repository/service layer helps avoid turning infrastructure failures into "employee not found".

| Situation | Common Symptom | Appropriate Action |
| --- | --- | --- |
| DN does not exist | `NameNotFoundException` on DN lookup, depending on API | Return Not Found status after verifying base and parent |
| Search filter matches nothing | Empty `List<T>` from `find(...)` | Handle empty result per business contract |
| Attribute missing or hidden by ACL | Java field may be `null`/default value | Inspect data, mapping, and ACL |
| ObjectClass/schema mismatch | Mapper fails to recognize or does not map as expected | Verify `@Entry` and actual objectClass |
| Incompatible field type | Conversion/mapping error | Adjust type/converter according to LDAP syntax |
| Bind account lacks permissions | Permission error/unable to read entry or field | Check ACL and access rights; do not treat as empty result |
| Wrong DN/base | Name lookup error or wrong branch results | Check `ContextSource.base`, OU, and DN construction |
| LDAP unavailable, timeout, TLS error | Connection or protocol exception | Classify as infrastructure error and verify security config |

Avoid writing:

~~~java
// Wrong: permission, connection, and mapper errors are all treated as "no data".
try {
    return ldapTemplate.findByDn(dn, DirectoryPerson.class);
} catch (Exception ignored) {
    return null;
}
~~~

A better approach is to catch **only the specific exception types allowed to translate into business states**, while letting other errors propagate to a monitored error-handling layer. When logging, avoid recording passwords, sensitive personal information, connection strings with credentials, or entire LDAP attributes.

## 8. Safe ODM Repository Design Workflow

For an HR application reading profiles via LDAP, a sensible workflow includes:

1. **Define target schema:** determine objectClasses, required/allowed attributes, data types, and naming conventions.
2. **Choose small, clear mappings:** create `@Entry` and `@Attribute` for the fields actually used, and declare `@Id` appropriately.
3. **Configure `ContextSource`:** choose the LDAP URL, base DN, and least-privilege read account; enable LDAPS or StartTLS and verify certificates.
4. **Choose query strategy:** use `findByDn` when the DN is known; use `find` with a safe filter/search branch when only attributes are known.
5. **Limit returned data:** avoid unnecessary full-subtree queries, and consider result limits/paging for large datasets.
6. **Normalize results:** distinguish between a single object, an empty list, `null` attributes, and LDAP errors.
7. **Map to output DTOs:** never directly expose raw LDAP objects containing DNs and sensitive attributes on public APIs.
8. **Test against a policy-compliant server:** verify schema, ACLs, operational attributes, encoding, and behavior when an entry does not exist.

Do not let a DTO/ODM object live for a long time and assume it always reflects the latest LDAP state; it is data read at a point in time. If fresh data is needed after an update, actively re-read it.

## 9. Integration Testing Object Reads with ODM

Prepare an LDAP test server with base `dc=example,dc=org`, OU `ou=people`, and a schema supporting `inetOrgPerson`. Initialize data before each test case to avoid results depending on leftover data.

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| Read a valid entry | Create `uid=lan,ou=people` with `cn`, `sn`, `mail` | `findByDn` returns `DirectoryPerson` with accurate fields |
| Field name differs from attribute | `cn=Lan Tran`, Java field named `fullName` | `getFullName()` receives `Lan Tran` |
| Read DN | Read object with `@Id Name dn` | DN is mapped according to the appropriate library/base context |
| Missing optional attribute | Omit `mail` | Object is still read; optional field is handled safely |
| Multi-valued attribute | Two `telephoneNumber` values present | All values are read without relying on order |
| Non-existent DN | Do not create `uid=unknown` | Absence state is classified properly; not treated as a mapper error |
| Search filter matches nothing | Search `uid=unknown` on a valid OU | `find(...)` returns an empty list |
| Valid search filter | Search `uid=lan` using builder | Retrieves the right object without concatenating input directly into the filter |
| Insufficient read permissions | Bind with an account not allowed to read certain attributes | Reflects ACL restriction; does not fabricate values |
| Wrong objectClass | Read an OU-type entry via `DirectoryPerson` | Do not assume the mapper fits every entry type |
| Attribute with binary data | Read a binary attribute type on an appropriate class | Do not arbitrarily cast binary data to String |
| Load many results | Many entries under the OU | Review search limits, memory usage, and paging policy |
| Move entry | Change Lan's parent after the initial read | Lookup with new DN succeeds; old object does not auto-update its DN |

A mock test only verifies that Java methods were called; it does not confirm that the LDAP server returns data matching the real schema, filters, and permissions. Therefore, at least the critical integration cases must run against a server supported by the system.

### Practice Exercises

Given the data:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Nguyen
sn: Nguyen
mail: an@example.org

dn: uid=binh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: binh
cn: Binh Le
sn: Le
~~~

Do the following:

1. Create an ODM class with `@Entry`, `@Id`, `@Attribute` to read `dn`, `uid`, `cn`, `sn`, `mail`; the Java name for `cn` must be `fullName`.
2. Build the DN to read An using `findByDn(...)`. Explain which DN is relative to the base.
3. Use `LdapQueryBuilder` to find Binh by `uid` and explain why the result is a list.
4. Check Binh's `email` when the entry has no `mail`; distinguish this from the case where the entire entry is not found.
5. Add two `telephoneNumber` values for An and read all values without relying on order.
6. Suppose `uid=an` is moved to `ou=alumni`. What happens if the repository keeps calling `findByDn` with the old DN?
7. Given a bind account that can only read `cn`, `sn`. How should you adjust the tests/mapping so results remain accurate and no unauthorized data is exposed?

## 10. Key Takeaways

**Spring LDAP ODM** converts LDAP entries into Java objects through annotation mapping. For a known DN, use `LdapTemplate.findByDn(dn, DirectoryPerson.class)`; when searching by attributes, use `LdapTemplate.find(query, DirectoryPerson.class)` and a safely constructed LDAP filter.

`@Entry` describes the entry type, `@Id` represents the DN, and `@Attribute` links an LDAP attribute name to a Java field. ODM reduces manual mapping boilerplate, but it **does not bypass** LDAP's schema requirements, base DNs, ACLs, connection limits, or multi-value rules. Read results must be validated, error-classified, and mapped into appropriate business data before use.

## References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): Object-Directory Mapping, `LdapTemplate`, and `ContextSource` configuration sections.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): object search and mapping operations.
- [Spring LDAP — Entry annotation](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/odm/annotations/Entry.html): `@Entry` and objectClass details.
- [Spring LDAP — Attribute annotation](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/odm/annotations/Attribute.html): defining how Java fields bind to LDAP attributes.
- [Spring LDAP — LdapQueryBuilder API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/LdapQueryBuilder.html): building base and filter for queries.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): schema, objectClass, and entry structure.
