# Creating Objects and Binding Entries in Spring LDAP ODM

When adding a user account, a group, or an organizational unit to LDAP, the application must **create a new entry at a specific DN** with attributes conforming to the schema. In Spring LDAP, there are at least two approaches: preparing the data manually and calling `LdapTemplate.bind(...)`, or declaring an entity with **Object-Directory Mapping (ODM)** and calling `LdapTemplate.create(entity)`.

Both approaches aim to create an entry on the directory server. The difference lies in how data is described and mapped: **ODM uses annotations to convert a Java object into an LDAP entry**, whereas direct binding gives the developer closer control over `Attributes` and `DirContextOperations`. Regardless of the approach, the LDAP server still decides whether the DN is valid, whether the parent exists, whether the target entry already exists, whether the schema is satisfied, and whether the connection account has creation permissions.

This lesson belongs to the **ODM operations** section of the Spring LDAP module. It focuses on the workflow **creating the Java object → declaring DN/objectClass/attributes → creating the entry on the LDAP server**, along with result verification, common errors, security, and practice exercises.

After this lesson, you will be able to:

- Distinguish between **Java object instantiation**, **ODM create**, and **LDAP bind/add entry**.
- Declare `@Entry`, `@Id`, and `@Attribute` so Spring LDAP knows what data to persist.
- Use `LdapTemplate.create(Object)` to add an entry using ODM mapping.
- Compare that operation with `LdapTemplate.bind(DirContextOperations)`.
- Design relative DNs with `LdapNameBuilder`, avoiding DN string concatenation from input data.
- Handle missing object classes/attributes, non-existent parents, duplicate DNs, or insufficient permissions.
- Read the entry back from the server and test both success and failure cases.

## 1. Three Easily Confused Concepts: Object, Entry, and Bind

Suppose the application wants to create user `lan`:

```text
Target DN:
uid=lan,ou=people,dc=example,dc=org

Attributes:
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
objectClass: top, person, organizationalPerson, inetOrgPerson
```

There are three steps with distinct meanings:

1. **Creating the Java object:** `new DirectoryPerson()` only creates an object in JVM memory. No LDAP operation has been sent yet.
2. **Mapping the object to an LDAP entry:** ODM reads annotations and fields to determine the DN, object classes, and attributes to write.
3. **Creating the entry on the server:** `ldapTemplate.create(person)` triggers the write operation; the server processes the request according to DN, schema, and ACLs.

Overview:

```mermaid
flowchart TD
    A[new DirectoryPerson] --> B[Set DN and field values]
    B --> C[ODM reads @Entry, @Id, @Attribute]
    C --> D[LdapTemplate.create]
    D --> E[ContextSource provides LDAP connection]
    E --> F{Does LDAP server accept Add entry?}
    F -- Yes --> G[Entry exists at new DN]
    F -- No --> H[Schema, ACL, DN, duplicate name error...]
    G --> I[Read back and verify]
```

**Important:** Successfully creating a Java object **does not mean** the entry exists in LDAP. Only a successful create operation on the server lets the application confirm the entry was persisted; for critical requests, read it back to verify.

### LDAP Bind Has Two Meanings to Distinguish

The term *bind* appears in two contexts:

| Context | Meaning |
| --- | --- |
| **LDAP authentication bind** | The client proves its identity to the server using a DN/credential or supported authentication mechanism |
| **JNDI `Context.bind` / Spring LDAP `LdapTemplate.bind`** | Associates an object/attribute set with a name in the directory; with an LDAP provider, typically used to **create an entry** |

When Spring LDAP documentation says `ldapTemplate.bind(...)` in the entry operations section, it refers to **creating an entry at a name**, not logging in with a password. Do not confuse the two meanings and assume that `bind` for creating an account is a user authentication step.

## 2. LDAP Context: DN, Parent, and Schema

Suppose the test LDAP tree already contains:

```text
dc=example,dc=org
├── ou=people
│   └── (uid=lan does not exist yet)
└── ou=service
    └── uid=app-writer
```

The application can create:

```text
uid=lan,ou=people,dc=example,dc=org
```

if it has appropriate permissions and valid data.

To add an entry successfully, at minimum consider:

| Requirement | Verification Question |
| --- | --- |
| DN | Is the syntax valid? Is it under a branch the application is allowed to write to? |
| Parent | Does `ou=people,dc=example,dc=org` already exist? |
| Name collision | Does `uid=lan,ou=people,...` already exist? |
| Object class | Does the entry using `person`/`inetOrgPerson` fit the server schema? |
| MUST attributes | Are required attributes present, especially `cn` and `sn` from `person`? |
| RDN attribute | Does the entry have the `uid=lan` value matching its naming component? |
| ACL | Is the application account allowed to create entries under this parent? |
| Connection security | Is the connection using TLS with proper certificate/hostname verification? |

Example with `inetOrgPerson` in a common schema:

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
```

**`cn` and `sn` are mandatory** along the `person`-based object class chain. `mail` can be an optional attribute. `uid` can be used as the RDN depending on server design and schema. Java annotations do not override these rules.

## 3. Declaring an ODM Entity with `@Entry`, `@Id`, and `@Attribute`

Spring LDAP ODM maps Java objects to LDAP entries using annotations in the `org.springframework.ldap.odm.annotations` package.

Minimal model:

```java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(objectClasses = {
        "top",
        "person",
        "organizationalPerson",
        "inetOrgPerson"
})
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String username;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String familyName;

    @Attribute(name = "mail")
    private String email;

    public DirectoryPerson() {
        // No-arg constructor so ODM can instantiate the entity.
    }

    public Name getDn() {
        return dn;
    }

    public void setDn(Name dn) {
        this.dn = dn;
    }

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getFamilyName() {
        return familyName;
    }

    public void setFamilyName(String familyName) {
        this.familyName = familyName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

Meaning:

| Declaration | Role |
| --- | --- |
| `@Entry(objectClasses = {...})` | Declares the entry's object classes according to ODM mapping |
| `@Id private Name dn` | Holds the DN used by ODM to identify the entry |
| `@Attribute(name = "uid")` | Maps Java field `username` to LDAP attribute `uid` |
| `@Attribute(name = "cn")` | Maps `fullName` to LDAP `cn` |
| `@Attribute(name = "sn")` | Maps `familyName` to LDAP `sn` |
| `@Attribute(name = "mail")` | Maps `email` to LDAP `mail` |

The **names inside `@Attribute(name = "...")` are actual LDAP attribute names**, not Java field names. Thus, `@Attribute(name = "mail")` does not mean the server must have an attribute type named `email`.

**Do not confuse `@Id` with `uid`:** a DN can consist of multiple RDNs; `uid=lan` is only the RDN in the example, whereas `uid=lan,ou=people,dc=example,dc=org` is the full DN.

### Is `@DnAttribute` Needed?

`@DnAttribute` is an additional ODM annotation used when a field is tied to a naming component within the DN. It is useful for models wanting to synchronize naming logic and attribute values. However, **it is not required in every entry-creation example**.

This lesson chooses **explicitly setting `@Id`** and using `@Attribute` to map values. That approach lets learners see the exact DN sent to the server and avoids guesswork around automatic DN construction via `@DnAttribute`. When choosing automatic DN generation, carefully verify `@DnAttribute`'s contract and syntax for your Spring LDAP version, the number of RDN components, and the actual base DN.

## 4. Preparing `LdapContextSource` and `LdapTemplate`

ODM does not open connections independently. `LdapTemplate` operations rely on a configured `ContextSource`. Example in a Spring application:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryConfig {
    @Bean
    LdapContextSource ldapContextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://ldap.example.org:636");
        source.setBase("dc=example,dc=org");

        // Illustrates loading credentials from outside the codebase only.
        source.setUserDn(System.getenv("LDAP_BIND_DN"));
        source.setPassword(System.getenv("LDAP_BIND_PASSWORD"));

        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
```

Explanation:

- `setUrl` specifies the LDAP server; `ldaps://` uses TLS from connection startup.
- `setBase("dc=example,dc=org")` sets the common base DN for application operations.
- `setUserDn` and `setPassword` illustrate a service account with access permissions. Real values must be managed via secure secret/configuration mechanisms.
- `LdapTemplate` uses `ContextSource` to acquire contexts and manage resources for standard calls.
- `@Entry` does not configure URLs, TLS, or bind accounts.

In Spring Boot applications, you can use appropriate auto-configuration instead of declaring every bean manually; the choice depends on existing dependencies and configuration.

**Security:** Never commit passwords to source control, and never configure a trust manager that trusts all certificates. LDAPS/StartTLS requires proper trust store and hostname verification. An entry-creation account should only have necessary permissions on authorized branches.

## 5. Creating the Object and DN Before Calling `create`

If `ContextSource` has base `dc=example,dc=org`, the DN passed to Spring LDAP is typically a **relative** DN:

```text
ContextSource base:  dc=example,dc=org
Relative DN:         uid=lan,ou=people
Actual LDAP DN:      uid=lan,ou=people,dc=example,dc=org
```

Use `LdapNameBuilder` instead of string concatenation for DNs:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String uid = "lan";

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", uid)
        .build();
```

Why not use `"uid=" + uid + ",ou=people"`? Real data may contain commas, plus signs, backslashes, or characters requiring escaping inside an RDN. `LdapNameBuilder.add("uid", uid)` represents the RDN much more safely than concatenating strings from input.

**Note:** DN/RDN escaping differs from LDAP search filter escaping. Use `LdapQueryBuilder` for filters; do not use DN escaping techniques to build filters.

### Initializing an Entity Ready for Entry Creation

```java
DirectoryPerson person = new DirectoryPerson();

person.setDn(relativeDn);
person.setUsername("lan");
person.setFullName("Lan Nguyen");
person.setFamilyName("Nguyen");
person.setEmail("lan@example.org");
```

At this point **no LDAP operation has been sent**. The developer has only prepared the state of a Java object.

Check consistency between the DN and the attribute used as the RDN:

```text
DN:            uid=lan,ou=people
Attribute uid: lan
               └─ same value
```

Setting `person.setUsername("binh")` while keeping DN `uid=lan,ou=people` is a data-creation logic bug: the server may reject it or the created entry may not match expectations, depending on schema and policy.

## 6. `LdapTemplate.create(Object)`: Creating an Entry with ODM

With the entity from section 3 and a configured `LdapTemplate`, the core operation is:

```java
ldapTemplate.create(person);
```

A complete service example:

```java
import java.util.Objects;

import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class DirectoryPersonCreationService {
    private final LdapTemplate ldapTemplate;

    public DirectoryPersonCreationService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Name createPerson(
            String uid,
            String commonName,
            String surname,
            String email) {

        Objects.requireNonNull(uid, "uid");
        Objects.requireNonNull(commonName, "commonName");
        Objects.requireNonNull(surname, "surname");

        if (uid.isBlank() || commonName.isBlank() || surname.isBlank()) {
            throw new IllegalArgumentException(
                    "uid, cn, and sn must not be blank");
        }

        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        DirectoryPerson person = new DirectoryPerson();
        person.setDn(relativeDn);
        person.setUsername(uid);
        person.setFullName(commonName);
        person.setFamilyName(surname);
        person.setEmail(email);

        // Send the entry creation request using ODM mapping.
        ldapTemplate.create(person);

        return relativeDn;
    }
}
```

Usage example:

```java
DirectoryPersonCreationService service =
        new DirectoryPersonCreationService(ldapTemplate);

Name createdDn = service.createPerson(
        "lan",
        "Lan Nguyen",
        "Nguyen",
        "lan@example.org");

System.out.println(createdDn);
```

In this model:

1. The service receives data and validates required fields per application needs.
2. `LdapNameBuilder` constructs the relative DN `uid=lan,ou=people`.
3. The entity holds the DN and annotated Java properties.
4. `LdapTemplate.create(person)` uses ODM mapping to prepare adding the entry.
5. The LDAP provider and server execute the add operation. When the server rejects it, Spring LDAP translates errors via its exception hierarchy.
6. The caller should treat the entry as created only after the call succeeds; if verification is needed, read it back from the server using the returned DN.

**Important limitation:** `create` is for **creating new entries**, not *upserting*. Do not call `create` with an existing DN expecting the old data to be updated automatically. Updating an existing entity uses another operation such as `update`; renaming a DN uses `rename`; deleting uses `delete` or corresponding delete operations.

### Something to Check in Your Environment

The example code uses `@Id` with a DN relative to `ContextSource` and does not set `base` inside `@Entry`. If a project simultaneously uses `@Entry(base = "...")`, `@DnAttribute`, or sets another base in a repository, verify **how your Spring LDAP version constructs the DN** before creating an entry. Do not prepend the base DN twice and do not assume the same DN is interpreted identically by every API if configured differently.

## 7. Comparison with Creating Entries via `LdapTemplate.bind(...)`

The same entry can be created without ODM. When using `DirContextAdapter`, the application explicitly declares the DN and each attribute:

```java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class DirectoryPersonBindService {
    private final LdapTemplate ldapTemplate;

    public DirectoryPersonBindService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void bindNewPerson(
            String uid, String commonName, String surname) {

        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        DirContextAdapter entry = new DirContextAdapter(relativeDn);

        entry.setAttributeValues("objectClass", new String[] {
                "top",
                "person",
                "organizationalPerson",
                "inetOrgPerson"
        });
        entry.setAttributeValue("uid", uid);
        entry.setAttributeValue("cn", commonName);
        entry.setAttributeValue("sn", surname);

        // Bind an entry at the new DN. This is not an authentication bind.
        ldapTemplate.bind(entry);
    }
}
```

This example highlights the differences:

- **`ldapTemplate.create(person)`**: attribute details live in the entity + ODM annotations.
- **`ldapTemplate.bind(entry)`**: the developer directly assigns attributes to write on `DirContextAdapter`.
- Both require a non-existent target DN, a valid parent, and compliant schema and ACLs.
- Both can fail when creating an entry; there is no generic "auto-fix to match schema" mechanism.

### Practical Comparison Table

| Criterion | ODM `create(entity)` | `bind(DirContextOperations)` |
| --- | --- | --- |
| Data model | Java POJO annotated with `@Entry`, `@Id`, `@Attribute` | `DirContextAdapter` and direct attributes |
| Java → LDAP name mapping | Centralized in annotations | Performed via names passed to `setAttributeValue` |
| `objectClass` declaration | Usually from `@Entry(objectClasses=...)` | Set explicitly on the context |
| Model reuse | Great when the app performs frequent CRUD on the same entry type | Great for infrequent ops, dynamic data, or just a few fields |
| Per-attribute control | Via mapping and ODM rules | More explicit at the entry creation site |
| ODM dependency | Yes, requires valid entity and annotations | No dependency on ODM annotations |
| Parent/schema/ACL/duplicate DN | Still enforced by the server | Still enforced by the server |

Choose ODM if the module has a clear object model and needs repeated operations on the same entry type. Choose direct bind if you need explicit control over individual attributes or do not want to declare an ODM entity for a rarely created entry type.

**Avoid mixing the two approaches unintentionally.** For example, creating an entry via direct bind and later updating it through ODM with a mapping missing some attributes can make state and update behavior hard to reason about.

## 8. `@DnAttribute`, RDN, and Object Class: Essential Details

### `@DnAttribute` Is Not an Alias for `@Attribute`

`@Attribute(name = "uid")` maps the `uid` data. `@DnAttribute` describes the relationship between a field and a DN component, commonly used when you want the framework to help represent an RDN value in the entity.

Logical example:

```text
uid=lan,ou=people,dc=example,dc=org
│
└── RDN uid=lan
    ├─ attribute type: uid
    └─ attribute value: lan
```

You can manage the DN with explicit `@Id` as in the main example. If adding `@DnAttribute`, design the exact position in the DN and verify how your Spring LDAP version's mapper handles the relationship between the RDN and the field. Do not assume `@DnAttribute` makes the LDAP server allow changing a DN via a setter.

### Attribute Name and RDN Value Must Match

If the DN uses `uid` as the RDN, the entry must satisfy the server's naming value rules. If the DN is `cn=Lan Nguyen,ou=people,...` but the entity only declares `uid` and lacks the required `cn` value, creation may fail or behave unexpectedly.

### `@Entry` Does Not Replace the Server Schema

The annotation:

```java
@Entry(objectClasses = {
    "top", "person", "organizationalPerson", "inetOrgPerson"
})
```

tells Spring LDAP ODM which object classes to represent in the mapping. It **does not install schema**, does not govern which classes are allowed in the DIT, and does not automatically populate missing required attributes. Before creating entries, verify actual object classes, `MUST`/`MAY` attributes, syntax, and directory server constraints.

### Multi-Valued and Optional Attributes

Some attributes such as `telephoneNumber` or `description` can hold multiple values. A model using `String` reflects only a single value; if business logic needs to keep all values, choose a collection/array supported by your ODM version and test the mapping.

During entry creation, an optional attribute **without a value** should be handled per the mapper and schema contract rather than writing an empty string as a default. Required attributes must have valid data before sending the request.

## 9. Common Errors When Creating Entries

| Error or Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| LDAP `entryAlreadyExists` (68) | Target DN is already taken | Do not overwrite; verify exact DN and whether an update is actually intended |
| LDAP `noSuchObject` (32) | Parent DN does not exist, or wrong base/name | Create/verify parent per separate permissions and workflow; check base DN |
| LDAP `insufficientAccessRights` (50) | Bind account lacks entry creation rights | Check ACLs on the parent and object class |
| LDAP `objectClassViolation` (65) | Missing `cn`/`sn` or invalid objectClass | Cross-check schema, MUST attributes, and mapping |
| LDAP `namingViolation` (64) | RDN/DN violates naming rules | Check DN, naming attribute, and schema |
| LDAP `invalidAttributeSyntax` (21) | Value syntax is invalid | Verify attribute format and schema |
| LDAP `constraintViolation` (19) | Value, cardinality, or server constraint violated | Check SINGLE-VALUE, data rules, and policies |
| `CommunicationException` or timeout | Connection drop/TLS/network/overloaded server | Check TLS, timeouts, and operation state before retrying |
| Entity created but not yet visible on another replica | Replication lag or cache | Check source server/replica and replication delay |
| Java object created, LDAP entry missing | `ldapTemplate.create` not called or call failed | Trace execution path and exceptions |
| Entry has `uid` differing from RDN | Inconsistent model/DN building logic | Use the same validated value for both DN and attribute |
| Attribute empty after creation | Wrong `@Attribute(name)` or missing optional attribute | Cross-check mapping, actual LDIF, and read permissions |

### Duplicate DN Is Not an Ignorable Error

If two concurrent requests both attempt to create `uid=lan,ou=people`:

```text
Request A: checks "uid=lan does not exist"
Request B: checks "uid=lan does not exist"
Request A: create → succeeds
Request B: create → entryAlreadyExists
```

**Checking existence then creating** is not an atomic transaction. The LDAP server is the authority deciding whether a DN collides at operation time. The application should catch the duplicate DN error and return a clear business response; never silently turn that error into updating another entry's data.

### Timeout Does Not Always Mean "Entry Was Not Created"

A request may already have been processed by the server while the response was lost due to a connection interruption. If the client receives a timeout and immediately retries, the second attempt may hit `entryAlreadyExists`. Therefore, for sensitive creations, **read the target DN back to verify** before deciding to retry or report total failure.

## 10. Verifying Results with `findByDn` or `lookupContext`

A complete workflow does not stop at `create`; it also checks that the entry holds expected values. With ODM:

```java
import javax.naming.Name;

Name relativeDn = service.createPerson(
        "lan", "Lan Nguyen", "Nguyen", "lan@example.org");

DirectoryPerson created =
        ldapTemplate.findByDn(relativeDn, DirectoryPerson.class);

if (!"lan".equals(created.getUsername())
        || !"Lan Nguyen".equals(created.getFullName())
        || !"Nguyen".equals(created.getFamilyName())) {
    throw new IllegalStateException("LDAP values differ from created data");
}
```

When verifying exact LDAP attributes independent of ODM mapping, use `lookupContext`:

```java
import org.springframework.ldap.core.DirContextOperations;

DirContextOperations stored = ldapTemplate.lookupContext(relativeDn);

String storedUid = stored.getStringAttribute("uid");
String storedCn = stored.getStringAttribute("cn");
String storedSn = stored.getStringAttribute("sn");

System.out.println(storedUid + " / " + storedCn + " / " + storedSn);
```

**Why are both checks valuable?**

- `findByDn` verifies the **ODM entity** can be accurately read back from real data.
- `lookupContext` inspects specific LDAP attribute names; useful when suspecting a misconfigured annotation mapping.
- Reading back does not guarantee all replicas have synchronized, and results still depend on the read account/ACLs.
- Avoid printing full entries or credentials to logs merely to verify a user-creation operation.

### Additional ObjectClass Verification

When creating an `inetOrgPerson`, you can inspect the `objectClass` attribute returned by the server to ensure the entry was stored with schema-compliant classes. Some servers normalize or return class names with different casing; compare according to LDAP schema and semantics rather than relying on display casing.

## 11. Security and Permission Boundaries When Creating Entries

Creating entries has long-lasting effects on the directory, especially if entries are used for login and authorization. Essential rules include:

1. **Restrict target branches.** The application should only be granted create permissions under `ou=people` or a dedicated branch. Never accept arbitrary DNs and allow writes anywhere in the DIT.
2. **Do not concatenate DNs from input.** Use `LdapNameBuilder`/`Rdn` to avoid syntax errors and risks from special characters.
3. **Do not concatenate LDAP filters from input.** If lookups are needed before creation, use `LdapQueryBuilder` or parameterized filters.
4. **Use proper LDAPS or StartTLS.** Trust stores and certificate/hostname verification must be configured; avoid sending passwords over unprotected LDAP.
5. **Apply least privilege.** The creation account does not need full-directory admin privileges or read access to secret attributes.
6. **Do not store plaintext user passwords in sample entities.** Real credential/account provisioning must follow the directory server's authentication, hashing, and password policies.
7. **Do not treat `uid` as globally unique unless the schema enforces it.** The DN is the unique identifier in the tree; the same `uid` value can appear across multiple OUs if policy permits.
8. **Separate account creation from privilege assignment.** Adding an `inetOrgPerson` entry does not mean authentication setup, activation, group membership, or application role assignment is complete.

For systems with multi-step post-creation flows such as group additions, role grants, audit logging, or database updates, remember that multiple LDAP and database operations **do not automatically form an atomic transaction**. If adding to a group fails after entry creation, the entry may still exist; design compensating actions or pending states accordingly.

## 12. Designing an Entry Creation Service in Real Applications

An account creation service can be divided into clear stages:

```mermaid
flowchart TD
    A[Receive user data] --> B[Validate uid, cn, sn, and policy]
    B --> C[Build relative DN in allowed OU]
    C --> D[Prepare ODM entity]
    D --> E[Call LdapTemplate.create]
    E --> F{Server returns success?}
    F -- Yes --> G[Read entry back and verify]
    F -- Duplicate DN error --> H[Report account already exists]
    F -- ACL/schema error --> I[Report config or data error]
    F -- Timeout/unknown --> J[Look up DN to determine state]
    G --> K[Write audit and business status]
```

Responsibility breakdown table:

| Layer | Responsibility |
| --- | --- |
| Controller/API | Receive requests and return business errors; never build arbitrary DNs |
| Validation | Verify input completeness, validity, and compliance with account policies |
| Service | Select OU/parent, build DN safely, coordinate create and verification |
| ODM entity | Declare DN/objectClass/attribute mappings |
| `LdapTemplate` / `ContextSource` | Execute LDAP operations, manage connections, translate exceptions |
| LDAP server | Enforce DN uniqueness, schema, ACLs, and store entries |
| Audit/monitoring | Record requester, operation type, DN, and outcome; avoid credentials |

**Do not cram everything into the controller.** Entry creation requires security logic, testability, and error handling; a service layer centralizes this boundary.

## 13. Testing Entry Creation: Beyond Checking Objects in RAM

### Essential Scenarios to Cover

| Scenario | Expected Behavior |
| --- | --- |
| Create a valid user | New entry appears at expected DN with required objectClasses/attributes |
| Missing `cn` or `sn` | Rejected by validation or server reports schema violation |
| Duplicate DN | Server rejects creation and does not overwrite existing entry |
| Parent OU does not exist | Receives appropriate error; does not auto-create parent chain outside policy |
| Read-only bind account | Creation operation is rejected |
| UID contains comma or special DN chars | DN is properly escaped or input is rejected per policy |
| Missing optional `mail` | Handled per schema/mapper workflow; no dummy values written |
| Timeout mid-create | Re-query entry to determine whether created before retrying |
| Create via ODM, read via JNDI/lookupContext | Actual LDAP values match mapping |
| Readback via ODM | `findByDn` maps Java properties accurately |

### An Illustrative Integration Test

The example below assumes an LDAP test server, Spring test context, and `ou=people,dc=example,dc=org` branch are prepared. The UID must be unique per test run; **never run against production LDAP**.

```java
import static org.junit.jupiter.api.Assertions.*;

import javax.naming.Name;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.ldap.core.LdapTemplate;

class DirectoryPersonCreationTest {
    @Autowired
    private DirectoryPersonCreationService service;

    @Autowired
    private LdapTemplate ldapTemplate;

    @Test
    void createAndReadBack() {
        // Use a test-only UID, ensuring it does not already exist in the test DIT.
        String uid = "test-create-001";

        Name dn = service.createPerson(
                uid,
                "Test User",
                "User",
                "test-create-001@example.org");

        DirectoryPerson stored =
                ldapTemplate.findByDn(dn, DirectoryPerson.class);

        assertEquals(uid, stored.getUsername());
        assertEquals("Test User", stored.getFullName());
        assertEquals("User", stored.getFamilyName());
    }
}
```

**Note on test environment:** This example only illustrates the test body; running it requires appropriate integration test configuration (service bean, `LdapTemplate`, test LDAP server, schema/ACL). When re-running, safely clean up created test entries or use distinct UIDs to avoid duplicate DN errors.

### Testing Mapping Annotations Directly

Beyond integration tests, you can verify metadata with reflection:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.lang.reflect.Field;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.odm.annotations.Attribute;

class DirectoryPersonMetadataTest {
    @Test
    void emailMapsToMail() throws Exception {
        Field field = DirectoryPerson.class.getDeclaredField("email");
        Attribute attribute = field.getAnnotation(Attribute.class);

        assertNotNull(attribute);
        assertEquals("mail", attribute.name());
    }
}
```

Annotation unit tests catch accidental mapping renames during refactoring, **but do not verify** that the server allows creation or that the entity is actually written. Therefore, combine mapping tests with real LDAP tests in an authorized environment.

## 14. Practice: Designing a Safe Entry Creation Workflow

Suppose the practice environment has `ou=people,dc=example,dc=org` and you are permitted to create new users under this OU. User to create:

```text
uid:      mai
cn:       Mai Tran
sn:       Tran
mail:     mai@example.org
DN:       uid=mai,ou=people,dc=example,dc=org
```

**Exercise A – Create the ODM object.** Declare class `DirectoryPerson` with `@Entry`, `@Id`, and `@Attribute` for `uid`, `cn`, `sn`, `mail`. Explain why `@Id Name dn` differs from `@Attribute(name = "uid")`.

**Exercise B – Build the DN.** Use `LdapNameBuilder` to create a relative DN when `ContextSource` has base `dc=example,dc=org`. Verify the result before calling `create`.

**Exercise C – Create via ODM.** Instantiate the Java object, set fields, and call `ldapTemplate.create(person)`. Read `mail` back from the server to verify.

**Exercise D – Create via direct bind.** Retry on a different UID with `DirContextAdapter` and `ldapTemplate.bind(entry)`. Compare line count and where attribute mappings are defined.

**Exercise E – Controlled error testing.** In a test environment, create a duplicate DN and observe the result; next try omitting `sn` or using a non-existent parent. Distinguish application-side validation errors from server errors.

### Self-Check Questions

**Question 1.** Does `new DirectoryPerson()` create an LDAP entry on the server?

**Answer:** No. It only creates a Java object; an LDAP operation such as `ldapTemplate.create(person)` or a corresponding bind must be executed.

**Question 2.** Does using `@Entry(objectClasses=...)` automatically make the LDAP server accept missing `cn` and `sn`?

**Answer:** No. The server's LDAP schema still enforces required attributes and object class rules.

**Question 3.** Are `@Id Name dn` and `@Attribute(name = "uid") String username` the same thing?

**Answer:** No. `@Id` represents the entry's DN; `username` represents the `uid` attribute value. In the example, the `uid` value is part of the RDN, not the entire DN.

**Question 4.** Does `ldapTemplate.create(person)` automatically update an old entry when the DN already exists?

**Answer:** Do not treat it that way. `create` is for creating new entries; a duplicate DN is normally rejected by the server. Updates use operations intended for existing entries.

**Question 5.** When `ContextSource` already has base `dc=example,dc=org`, why must you pay attention to relative DNs?

**Answer:** Because if you include the base in the DN when the API also applies the base, the DN can be duplicated. Maintain consistent DN representation according to your Spring LDAP configuration.

**Question 6.** Why is it necessary to read back the entry after a create operation returns a timeout error?

**Answer:** The server may have processed the Add request before the response was lost. Reading the DN back determines the state before retrying and avoids false conclusions.

**Question 7.** Are entry creation and LDAP authentication bind the same operation?

**Answer:** No. Entry creation adds an object to the directory; authentication bind authenticates a client/account against the LDAP server.

**Question 8.** Should you use ODM `create` or `bind` when the application has a uniform user model?

**Answer:** ODM `create` is usually more convenient because mappings are centralized on the entity; `bind` fits when direct per-attribute control is needed. Both remain subject to server DN, schema, and ACL constraints.

## Key Takeaways

**Creating an object is preparing data in Java; creating/binding an entry is a write operation on the LDAP server.** With Spring LDAP ODM, declare `@Entry`, `@Id`, and `@Attribute`, then use `LdapTemplate.create(Object)` to create an entry from the model. If explicit attribute-level operations are needed, use `DirContextAdapter` with `LdapTemplate.bind(...)`. Either way, construct DNs safely, ensure the parent exists, match object classes and required attributes to the schema, ensure the account has create permissions, use trusted TLS connections, and read back to verify. Do not confuse `create` with upsert, entry-creation `bind` with authentication bind, or a DN with a standalone `uid` value.
