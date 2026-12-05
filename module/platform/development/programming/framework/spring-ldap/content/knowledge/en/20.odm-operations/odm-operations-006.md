# Converting Between Object Model and Directory Model in Spring LDAP ODM

An HR management system typically works with Java objects such as `Employee` or `DirectoryUser`, while LDAP stores information as **entries**, identified by a **Distinguished Name (DN)** and a set of **attributes**. If every read or user update had to manipulate `javax.naming.directory.Attributes` directly, business code would become tightly coupled to directory structure.

**Object-Directory Mapping (ODM)** in **Spring LDAP** converts data in both directions: **LDAP entry → Java object** on reads and **Java object → LDAP entry/attribute modifications** on creates or updates. This lesson belongs to the **ODM operations** chapter and explains the conversion contract, how to build an entity, how to call `LdapTemplate`, what data may be lost or altered during round-trips, and how to verify results safely.

## 1. Two Data Models and Conversion Flows

Consider an LDAP entry representing a user:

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
telephoneNumber: +84-28-1234-5678
telephoneNumber: +84-90-123-4567
```

The **directory model** represents data via DN, object classes, schema, attribute names, and LDAP values (single-valued, multi-valued, or binary). The **object model** represents data via Java classes, fields, and types such as `String`, `Set<String>`, or `Name`.

| Directory Model | Object Model | Meaning |
| --- | --- | --- |
| `dn: uid=lan,ou=people,dc=example,dc=org` | `Name dn` annotated with `@Id` | Entry address in the LDAP tree |
| `uid: lan` | `String uid` | User identifier |
| `cn: Lan Nguyen` | `String commonName` | Common name; Java field name can differ from attribute name |
| `sn: Nguyen` | `String surname` | Surname |
| `mail: lan@example.org` | `String email` | Email, single-valued in this example |
| Two `telephoneNumber` lines | `Set<String> phoneNumbers` | One LDAP attribute with multiple values |
| `objectClass` lines | `@Entry(objectClasses = {...})` | Metadata on the object classes managed by the entity |

```text
                          READ PATH
   LDAP entry (DN, objectClass, attributes)
                       │
                       ▼
          LdapTemplate.findByDn/find
                       │
                       ▼
              ObjectDirectoryMapper
                       │
                       ▼
               Java ODM entity
                       │
             (optional further mapping)
                       ▼
                Domain DTO/API

                          WRITE PATH
   Java ODM entity with @Id and mapped fields
                       │
                       ▼
              ObjectDirectoryMapper
                       │
                       ▼
            LdapTemplate.create/update
                       │
                       ▼
     LDAP bind / modify attributes on server
```

ODM focuses on mapping **entry ↔ entity**. Creating a separate DTO for an API is an application-layer design choice, not a mandatory ODM feature.

## 2. `ObjectDirectoryMapper` and the Annotations Driving Conversion

`LdapTemplate` uses an `ObjectDirectoryMapper` component, which by default can be instantiated without extra configuration. Two methods on this interface clearly describe both mapping directions:

- `mapFromLdapDataEntry(..., Class<T>)`: turns a directory entry representation into a Java object.
- `mapToLdapDataEntry(Object entry, ...)`: writes fields from a Java object into an entry representation to execute LDAP operations.

Normally, **the application calls `LdapTemplate`'s ODM APIs**, while `ObjectDirectoryMapper` works under the hood. You do not need to call these two lower-level methods directly in a standard repository.

Annotations belong to the `org.springframework.ldap.odm.annotations` package:

| Annotation | Where Placed? | Effect |
| --- | --- | --- |
| `@Entry` | Class | Declares an LDAP entity and the `objectClass` values the class manages; required. |
| `@Id` | Field of type `javax.naming.Name` | Indicates the entry's DN; required. |
| `@Attribute(name = "...")` | Field | Specifies the LDAP attribute name corresponding to the Java field. |
| `@DnAttribute(value = "...", index = ...)` | Field of type `String` | Extracts a DN component; when `index` values are complete, can compute DN from fields. |
| `@Transient` | Field | Excludes the field from LDAP attribute mapping. |

If a field lacks `@Attribute`, Spring LDAP ODM **still normally maps that field to an LDAP attribute of the same name**, unless excluded via `@Transient` or adjusted via annotations. This differs from some other frameworks where unmarked fields are skipped automatically.

`@Entry` can also declare `base = "ou=people"` to define the entity type's root branch. In the main example, we **omit `@Entry.base`** and explicitly supply DNs relative to `ContextSource`'s base, avoiding ambiguity across DN levels.

## 3. Building a Java Entity Representing an LDAP Entry

Suppose the application configured `ContextSource` with base DN `dc=example,dc=org`. The following Java entity uses `@Attribute` to specify exact LDAP names; the `uiLabel` field exists only in the application:

```java
import java.util.LinkedHashSet;
import java.util.Set;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

@Entry(objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
})
public class DirectoryUser {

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

    @Attribute(name = "telephoneNumber")
    private Set<String> phoneNumbers = new LinkedHashSet<>();

    @Transient
    private String uiLabel;

    public DirectoryUser() {
        // No-arg constructor for ODM to instantiate the entity.
    }

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }

    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public Set<String> getPhoneNumbers() { return phoneNumbers; }
    public void setPhoneNumbers(Set<String> phoneNumbers) {
        this.phoneNumbers = phoneNumbers == null
                ? new LinkedHashSet<>()
                : new LinkedHashSet<>(phoneNumbers);
    }

    public String getUiLabel() { return uiLabel; }
    public void computeUiLabel() {
        uiLabel = commonName == null ? uid
                : commonName + " (" + uid + ")";
    }
}
```

Several intentional choices in this mapping:

1. `@Id` binds to `Name`; the DN is not stored as a `dn` attribute inside the entry.
2. `commonName` and `surname` are convenient Java field names, while still reading/writing LDAP attributes `cn` and `sn`.
3. `phoneNumbers` uses `Set<String>` because multi-valued LDAP attributes normally have no meaningful order. Do not rely on the "first" element to identify the primary phone number.
4. `uiLabel` is marked `@Transient`, so it is not an LDAP attribute. ODM also **does not automatically invoke** `computeUiLabel()` after each read.
5. The entity has a no-arg constructor and fields that ODM can populate during data mapping.

The order of a `Set` in Java or received from LDAP is not a sorting contract. For binary attributes, use appropriate types and conversion config rather than arbitrarily converting photos or certificates to strings.

## 4. Read Direction: Directory Model → Object Model

### 4.1. Looking Up a Single Entry by DN

`LdapTemplate.findByDn(Name dn, Class<T> clazz)` takes a DN and an ODM-annotated class, reads the entry, and returns the Java entity.

```java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class DirectoryUserService {
    private final LdapTemplate ldapTemplate;

    public DirectoryUserService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public DirectoryUser loadUser(String uid) {
        if (uid == null || uid.trim().isEmpty()) {
            throw new IllegalArgumentException("uid must not be empty");
        }

        Name relativeDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", uid)
                .build();

        DirectoryUser user =
                ldapTemplate.findByDn(relativeDn, DirectoryUser.class);

        user.computeUiLabel();
        return user;
    }
}
```

With `ContextSource` having base `dc=example,dc=org`, `relativeDn` corresponds to `uid=lan,ou=people`. The actual DN in the directory is `uid=lan,ou=people,dc=example,dc=org`; avoid appending the base DN twice.

The read process conceptually proceeds in order:

1. `LdapTemplate` looks up the entry by DN under the current bind permissions.
2. `ObjectDirectoryMapper` uses `@Entry`, `@Id`, and `@Attribute` metadata to select and convert returned values.
3. ODM instantiates `DirectoryUser`; single-valued fields, multi-valued fields, and `dn` receive their respective data.
4. `uiLabel` is not fetched from LDAP due to `@Transient`. The service explicitly computes derived data after reading.

If the DN does not exist, `findByDn` cannot invent a new entity; the application must handle the corresponding LDAP exception. Reading `null` for a field is also not enough to conclude the attribute does not exist on the server: it may be absent in returned data or restricted by ACLs.

### 4.2. Finding Multiple Entries with `find`

When the DN is unknown but a filter is known, use `LdapTemplate.find(LdapQuery, Class<T>)`:

```java
import java.util.List;

import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

// Placed in DirectoryUserService, with ldapTemplate available:
public List<DirectoryUser> findBySurname(String lastName) {
    LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .countLimit(100)
            .timeLimit(3_000)
            .where("sn").is(lastName);

    List<DirectoryUser> results =
            ldapTemplate.find(query, DirectoryUser.class);

    results.forEach(DirectoryUser::computeUiLabel);
    return results;
}
```

ODM appends conditions matching `@Entry.objectClasses` alongside the query filter, ensuring only structurally compatible entries are accepted. `countLimit` and `timeLimit` cap query cost; a list of 100 items **does not prove** LDAP holds only 100 entries. When all entries are required, handle server quotas, size/time limits, and paging appropriately.

Compared to `ldapTemplate.search(query, ContextMapper<T>)`: `find(query, DirectoryUser.class)` uses ODM to build objects automatically from annotations. `ContextMapper` fits when you want programmatic control over mapping each context instead of ODM metadata.

## 5. Write Direction: Object Model → Directory Model

When the application creates or modifies an entity, `ObjectDirectoryMapper` converts data from Java fields back into DNs and LDAP attributes. `LdapTemplate` provides three commonly used operations:

| ODM Command | Meaning | Points to Note |
| --- | --- | --- |
| `create(entry)` | Creates a new LDAP entry from a Java object | DN must be resolvable, schema must allow it, DN must not already exist. |
| `update(entry)` | Reads current state and applies attribute changes computed by the mapper | Do not assume cross-system transactions. |
| `delete(entry)` | Deletes the entry represented by the object | May be rejected by ACL, non-existent DN, or non-leaf constraint. |

### 5.1. Creating a New Entry with `create`

Example adding the following method to `DirectoryUserService`:

```java
import java.util.Arrays;
import java.util.LinkedHashSet;
import javax.naming.Name;

// Assumes "ou=people" already exists and the server allows creating inetOrgPerson.
public DirectoryUser createLan() {
    Name dn = LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", "lan")
            .build();

    DirectoryUser user = new DirectoryUser();
    user.setDn(dn);
    user.setUid("lan");
    user.setCommonName("Lan Nguyen");
    user.setSurname("Nguyen");
    user.setEmail("lan@example.org");
    user.setPhoneNumbers(new LinkedHashSet<>(Arrays.asList(
            "+84-28-1234-5678", "+84-90-123-4567")));

    ldapTemplate.create(user);
    return user;
}
```

If DN `uid=lan,ou=people` already exists, `create` **must be rejected**, and the application should report a conflict instead of trying to overwrite the entry. Additionally, `objectClass` declared by `@Entry` must satisfy the server schema, required fields such as `cn` and `sn` must have valid values, and the LDAP account must have permission to create entries under `ou=people`.

On the write path, the mapper uses `uid`, `cn`, `sn`, `mail`, and `telephoneNumber`; `uiLabel` **does not produce an LDAP attribute**. Assigning a Java value to `uiLabel` does not cause that field to be persisted.

When `@Id` is unset, ODM can compute the DN from `@DnAttribute`-annotated fields if metadata supplies sufficient indexes and base. The current example **explicitly assigns the DN** via `LdapNameBuilder`, so it does not depend on automatic DN calculation.

### 5.2. Updating an Existing Entry with `update`

```java
// Placed in DirectoryUserService:
public void changeEmail(String uid, String newEmail) {
    DirectoryUser user = loadUser(uid);
    user.setEmail(newEmail);
    ldapTemplate.update(user);
}
```

For an entry whose DN stays the same, `LdapTemplate.update` reads existing data from the directory, compares it against the mapped object, and performs the necessary attribute modifications. This is an **ODM update**, distinct from manually assembling a list of `ModificationItem`s.

Do not treat the entire Java object as a perfect mirror of the LDAP entry:

- Fields with `@Transient` are not written to LDAP.
- Unmapped attributes may be absent in the object yet remain on the server; what changes still depends on metadata and the update algorithm.
- Setting `null` or an empty collection on a mapped field may be interpreted by the mapper as removing attribute values; the schema will reject this if the attribute is required.
- Multi-valued attributes are generally treated with set semantics, not by appearance order in an LDIF file.

**DNs require special caution.** If an entity uses `@DnAttribute(index = ...)` to compute the DN and naming components change, `update` may result in a move/rename DN operation rather than merely editing attributes. Mechanics and safety of DN changes depend on version and LDAP server; never perform it as a "normal field edit" without explicitly designing for rename requirements.

## 6. Reading the Entry Back to Verify Conversion

A safe verification step in test environments is **create/update then read back from LDAP**, rather than only checking the Java object kept in memory.

```java
import org.springframework.ldap.core.DirContextOperations;

// Assuming the user was just created or updated successfully:
Name dn = LdapNameBuilder.newInstance()
        .add("ou", "people")
        .add("uid", "lan")
        .build();

DirectoryUser readAsObject =
        ldapTemplate.findByDn(dn, DirectoryUser.class);

DirContextOperations readAsDirectory =
        ldapTemplate.lookupContext(dn);

System.out.println("Object uid = " + readAsObject.getUid());
System.out.println("LDAP uid   = "
        + readAsDirectory.getStringAttribute("uid"));
System.out.println("LDAP cn    = "
        + readAsDirectory.getStringAttribute("cn"));
System.out.println("LDAP mail  = "
        + readAsDirectory.getStringAttribute("mail"));
```

This snippet illustrates two views **of the same entry**: the ODM API returns `DirectoryUser`, while `lookupContext` returns `DirContextOperations` for inspecting raw attributes. Do not add this lookup to every production request if it is only intended for testing or diagnostics.

For `telephoneNumber`, use `getStringAttributes("telephoneNumber")` when reading on the directory side and compare **value sets**, avoiding positional array comparisons. For the `@Transient` `uiLabel` field, do not expect an `uiLabel` attribute on the server simply because the application computed it.

## 7. ODM Object Model and Domain DTO Are Separate Layers

A `DirectoryUser` annotated with ODM still knows about LDAP structure: it carries `@Id`, `@Attribute`, and directory-mapped fields. The API layer may prefer a separate model containing only publicly exposed data, for example:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public final class UserProfile {
    private final String username;
    private final String fullName;
    private final String email;
    private final List<String> phones;

    public UserProfile(
            String username,
            String fullName,
            String email,
            List<String> phones) {
        this.username = username;
        this.fullName = fullName;
        this.email = email;
        this.phones = Collections.unmodifiableList(
                new ArrayList<>(phones));
    }

    public String getUsername() { return username; }
    public String getFullName() { return fullName; }
    public String getEmail() { return email; }
    public List<String> getPhones() { return phones; }
}
```

Mapping from ODM entity to DTO is handled explicitly in the application layer:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Set;

public final class UserProfileMapper {
    private UserProfileMapper() {
    }

    public static UserProfile fromDirectoryUser(DirectoryUser user) {
        Set<String> phones = user.getPhoneNumbers();
        return new UserProfile(
                user.getUid(),
                user.getCommonName(),
                user.getEmail(),
                phones == null
                        ? Collections.emptyList()
                        : new ArrayList<>(phones));
    }
}
```

With this separation:

- The ODM entity expresses data and mapping rules of the **LDAP schema**.
- The DTO expresses data the API or UI wants to expose.
- You are not forced to expose raw DNs or all LDAP attributes via the API.
- When mapping back from a DTO update request to an ODM entity, the service should load the existing entry and apply only editable fields; never accept every field from the request to overwrite the directory.

Reverse update snippet:

```java
// With user as an already loaded DirectoryUser and validatedEmail verified:
user.setEmail(validatedEmail);
ldapTemplate.update(user);
```

Here `validatedEmail` has been validated by the API/service layer according to application rules. Writing request data directly into every ODM field can cause unintended changes to DN, privileges, or attributes.

## 8. Where Data Easily Changes During Round-Trips

A **round-trip** is reading an LDAP entry into a Java object, optionally modifying the object, and writing it back as an entry. Bidirectional conversion reduces boilerplate, but **does not guarantee the transformations are exact inverses**.

| Case | Risk | Handling |
| --- | --- | --- |
| Single-valued LDAP attribute with mismatched Java field type | Mapper fails to convert or loses information | Choose a schema-compatible Java type and test conversion. |
| Multi-valued LDAP attribute | Value order is not guaranteed | Use `Set`/appropriate collection; compare sets. |
| Attribute absent in entry or unreadable | Java field may be `null` or collection empty | Distinguish required/optional fields and read permissions. |
| Binary attribute, e.g., `jpegPhoto` | Casting to `String` corrupts data | Use binary types and proper conversion config. |
| `@Transient` | Field belongs only to Java, not persisted | Recompute after reading; never use as directory source. |
| DN from `@Id` | DN is not an ordinary attribute | Build with `LdapNameBuilder`, avoid arbitrary concatenation. |
| DN computed from `@DnAttribute` | Changing field may trigger rename/move | Clearly separate DN-change flows from attribute updates. |
| Server has operational attributes or normalizes values | Raw values may differ from input | Read back and compare by schema semantics. |
| Search hits size/time limits | Java list may be incomplete | Handle size/time limits; use paging when needed. |

### 8.1. String, Collection, Name, and Binary Data

Commonly used types:

- `String` fits most single-valued text attributes.
- `Set<String>` or an appropriate collection fits multi-valued attributes; do not assume order.
- `javax.naming.Name` fits DNs, including when DNs sit inside multi-valued LDAP group attributes. Spring LDAP ODM supports mapping `Set<Name>` in official group documentation examples.
- `byte[]` or an appropriate binary type should be used for photos/certificates, paired with suitable type conversion.

The LDAP schema determines which attributes may be single-valued or multi-valued. For instance, some directories permit multiple `mail` values; this lesson's `String email` mapping is only valid when business rules agree on selecting one value.

### 8.2. Custom Type Conversion

If an entity has complex business fields like enums, custom date/time formats, or specialized binary values, default types may not suffice. `ObjectDirectoryMapper` supports Spring's `ConversionService` for adding bidirectional `Converter`s.

Current Spring LDAP documentation outlines two configuration options:

1. In **Spring Boot**, `Converter` beans can be picked up by the Boot-provided `ObjectDirectoryMapper`.
2. When **not using Boot**, import `ObjectDirectoryMapperConfiguration` to provide an `ObjectDirectoryMapper` bean, then pass it to `LdapTemplate` via `setObjectDirectoryMapper(...)`.

This allows defining conversions from LDAP format to Java type and vice versa, though **both directions** must be tested if the application both reads and writes. Do not assume every enum or custom Java type converts automatically to a valid LDAP attribute.

## 9. Errors to Distinguish in Both Conversion Directions

| Situation | Common Cause | Resolution |
| --- | --- | --- |
| `findByDn` cannot find entry | Wrong DN, different base, or entry does not exist | Verify relative DN and context; handle not-found errors. |
| `find` returns fewer results than expected | Search filter, ACL, quota, or limits | Check filter, search scope, size/time limits. |
| Field reads as `null` | Attribute missing, hidden, or wrong mapping name | Check `@Attribute`, schema, and read permissions. |
| `create` rejected because target DN exists | Name collision | Do not delete/overwrite target entry; choose another DN. |
| `create/update` schema error | Missing required attribute or wrong data type | Check `objectClass`, `cn`, `sn`, and server constraints. |
| `update` makes unintended changes | Overly broad mapping, setter overwrote field, or DN recomputed | Separate input DTO, restrict editable fields, test readback. |
| ODM reports conversion error | No suitable type converter | Choose correct Java type or register a `Converter`. |
| Auth/ACL/TLS error | Misconfigured security or permissions | Handle at connection and authorization layer; do not treat as pure mapping error. |

**Do not log full entries** if they contain emails, phone numbers, permission groups, or sensitive info. In particular, never put passwords or bind credentials into domain DTOs merely for convenience. When user authentication is needed, use proper bind/authentication flows rather than comparing password values read from LDAP.

## 10. Testing Bidirectional Conversion

To test mapping reliably, use a test LDAP server with an appropriate schema. Unit tests checking only a Java DTO mapper do not verify ODM persistence behavior against a directory.

### 10.1. Practice Lab

Suppose the test server has base `dc=example,dc=org` and branch `ou=people`, and the bind account has read/write rights for test entries:

1. **Read:** Create the entry using the LDIF from section 1 (or prepare an equivalent entry), call `findByDn`, and verify `uid`, `commonName`, `surname`, `email`, and the `phoneNumbers` set.
2. **DTO mapping:** Call `UserProfileMapper.fromDirectoryUser(user)`, confirm display fields transfer into `UserProfile`, and verify no DN is in the DTO.
3. **Create:** Use `create` for a non-existent test `uid`; use `lookupContext` to inspect LDAP attributes written by the mapper.
4. **Update:** Change `email` on the object, call `update`, then read back from LDAP with a fresh `findByDn` call to confirm.
5. **Multi-valued:** Add and remove a phone number; compare **value sets** between object and directory after writing, not ordering.
6. **Transient:** Populate `uiLabel` via `computeUiLabel()`, call `update`, and verify ODM does not create an `uiLabel` attribute from this field.
7. **Errors:** Try creating the same DN twice; verify the application classifies the conflict without corrupting the existing entry.
8. **Permissions:** Test with a read-only account; verify write operations are rejected and handled properly without privilege escalation.
9. **Cleanup:** Delete or revert test entries per environment procedure; avoid touching production data.

### 10.2. Expectation Matrix

| Operation | Directory Model | Object Model |
| --- | --- | --- |
| `findByDn` | Entry with matching DN and attributes | Entity populated with `dn` and mapped fields |
| `find(query, clazz)` | Multiple entries matching filter and object class | `List<DirectoryUser>` |
| `create(entity)` | New entry with `objectClass` and mapped fields | Object remains the supplied Java object |
| `update(entity)` | Attributes modified based on mapping and current state | Object used as write input |
| `@Transient` | No corresponding attribute added from derived field | Field can be computed in memory |
| Lookup again after update | Values currently stored by the server | New entity reflects data read at that point |

For critical application data, add tests for empty values, schema constraints, multi-valued attributes, and concurrent modifications. A successful `create/update` return **does not mean** other systems caching DNs or LDAP data are synchronized immediately.

## 11. Self-Check Questions

1. How does `ObjectDirectoryMapper`'s role differ from `LdapTemplate`'s role?
2. Why are `@Entry` and `@Id` required metadata for an ODM entity?
3. For Java field `commonName`, which annotation reads/writes LDAP attribute `cn`?
4. Why does `@Transient` not automatically recompute a display label after `findByDn`?
5. If using `Set<String>` for `telephoneNumber`, why should you not assert element positions?
6. When might `update(entity)` involve a DN change rather than just editing attributes?
7. Why read back from the directory after `create` or `update` in an integration test?
8. If an API only lets users change their email, why map the request onto the loaded entity's email field instead of accepting a full ODM entity from the client?
9. Does a successful conversion guarantee that the LDAP search returned all matching entries?

## 12. Key Takeaways

- **Read path:** `LdapTemplate.findByDn/find` uses ODM to convert LDAP entries into Java entities via `@Entry`, `@Id`, `@Attribute`, and related annotations.
- **Write path:** `LdapTemplate.create/update` converts entities into entry creation or attribute modification operations in LDAP, subject to schema, ACLs, and server state.
- `ObjectDirectoryMapper` executes the mapping logic internally; interact through `LdapTemplate` in most applications.
- Distinguish **DN** from regular attributes, single-valued from multi-valued data, and persisted fields from `@Transient` fields.
- **Round-trips do not necessarily preserve every detail**: watch access permissions, data types, empty values, ordering, operational attributes, and concurrent changes.
- For business-oriented APIs, map ODM entities to separate DTOs to control exposed data and editable fields.

## References

- [Spring LDAP Reference — Object-Directory Mapping (ODM)](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP Javadoc — ObjectDirectoryMapper](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/core/ObjectDirectoryMapper.html)
- [Spring LDAP Javadoc — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP Javadoc — LdapOperations](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html)
- [Spring LDAP Javadoc — DnAttribute](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/annotations/DnAttribute.html)
- [Spring LDAP Reference — Simplifying Attribute Access with DirContextAdapter](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html)
