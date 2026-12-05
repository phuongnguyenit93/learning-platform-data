# Entry Already Exists, Missing Attributes, and Schema Violations

> **Chapter:** Error Handling  
> **Module:** SPRING_DATA_LDAP — managing LDAP entries by DN, objectClass, and schema with Spring Data LDAP repositories, ODM mapping, and Spring LDAP `LdapTemplate`.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **`entryAlreadyExists (68)`**, **`attributeOrValueExists (20)`**, and missing object/attribute errors such as **`noSuchObject (32)`** and **`noSuchAttribute (16)`**.
2. Explain why omitting `cn` or `sn` when creating an `inetOrgPerson` usually causes **`objectClassViolation (65)`**, and distinguish it from `undefinedAttributeType (17)`, `constraintViolation (19)`, and `invalidAttributeSyntax (21)`.
3. Recognize exceptions translated by Spring LDAP from JNDI, especially `NameAlreadyBoundException`, `SchemaViolationException`, `NameNotFoundException`, and `NoPermissionException`.
4. Implement entry creation using `LdapTemplate.bind(...)`, handling duplicate DNs and schema-invalid data in a controlled manner.
5. Understand when you may retry, when you need to re-read state, and why you must not use `rebind` to mask duplicate errors.
6. Prepare a test suite for creating/modifying entries in a test directory without exposing user data or authentication credentials.

## 1. Context: Creating an LDAP Account Is Not Like Inserting a SQL Row

In a directory using base `dc=example,dc=org`, users may be placed under `ou=people`:

```text
dc=example,dc=org
└── ou=people
    ├── uid=linh
    └── uid=mai
```

A sample `inetOrgPerson` entry:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
```

Here:

- **DN** (`uid=linh,ou=people,dc=example,dc=org`) is the entry's distinguished name and location. Two entries cannot coexist at the **same DN**.
- **RDN** (`uid=linh`) is the name component relative to the parent; the RDN value must conform to the directory's naming rules.
- **`objectClass`** is a multi-valued attribute defining the entry type and the schema constraints that apply.
- **`cn` and `sn`** are `MUST` attributes of `person`, inherited by `inetOrgPerson`.
- **`uid` and `mail`** are `MAY` per the standard `inetOrgPerson` definition; in this example, `uid` is also needed because it is chosen as the RDN.
- **Parent DN** `ou=people,dc=example,dc=org` must exist, and the bind identity must have permission to add child entries.

The LDAP server validates multiple layers, not merely "whether Java fields are populated." A request can fail because the DN is already in use, the parent does not exist, the `objectClass` chain is invalid, a required attribute is missing, an attribute is disallowed by the schema, the value syntax is wrong, or ACL permissions are insufficient.

```mermaid
flowchart TD
    A["Application sends LDAP Add/Modify"] --> B{"Valid DN/parent?"}
    B -->|"No"| C["32 noSuchObject / 34 invalidDNSyntax / 64 namingViolation"]
    B -->|"Yes"| D{"Does target DN already exist on Add?"}
    D -->|"Yes"| E["68 entryAlreadyExists"]
    D -->|"No"| F{"Valid schema + objectClass + MUST/MAY?"}
    F -->|"No"| G["65 objectClassViolation / 17 / 19 / 21"]
    F -->|"Yes"| H{"Is bind identity permitted?"}
    H -->|"No"| I["50 insufficientAccessRights"]
    H -->|"Yes"| J["Execute, return LDAPResult"]
```

**This diagram is a diagnostic model, not a mandatory processing order for every LDAP server.** A directory may check permissions before disclosing an entry's existence, may return different codes for the same invalid data, and may intentionally withhold DNs/attributes that the account is not allowed to view.

## 2. LDAP Result Codes: Similar Names, Different Meanings

An LDAP server returns `LDAPResult.resultCode` per [RFC 4511](https://www.rfc-editor.org/rfc/rfc4511.html). The table below is the baseline for classifying errors:

| Code | LDAP Name | Common Scenario | First Action |
| --- | --- | --- | --- |
| **0** | `success` | Operation accepted | Verify the result when required by business logic |
| **16** | `noSuchAttribute` | Attempted to delete/modify an attribute or value that does not exist for the operation | Read current attributes, review modification type |
| **17** | `undefinedAttributeType` | Writing an attribute name not defined in the directory schema | Check attribute name, `@Attribute`, schema extensions |
| **19** | `constraintViolation` | Violates a constraint, e.g., writing multiple values to a `SINGLE-VALUE` attribute | Check `attributeTypes`/policy, fix the data |
| **20** | `attributeOrValueExists` | Adding a value that already exists in a multi-valued attribute (e.g., group already has that `member`) | Check existing values; do not blindly retry `ADD` |
| **21** | `invalidAttributeSyntax` | Value does not match attribute syntax | Fix type/string/DN per schema |
| **32** | `noSuchObject` | Target or parent DN cannot be found | Check base DN, path, ACLs, and parent |
| **34** | `invalidDNSyntax` | Malformed DN/RDN syntax | Use `LdapNameBuilder` or `LdapName` |
| **49** | `invalidCredentials` | Invalid bind DN/password | Check credentials and policy |
| **50** | `insufficientAccessRights` | Insufficient permission to read/write entry or attribute | Check ACLs/bind account |
| **64** | `namingViolation` | Entry name violates naming rules | Check RDN and naming rules |
| **65** | `objectClassViolation` | Missing `MUST`, disallowed attribute, invalid class chain | Review `objectClass`/`SUP`/`MUST`/`MAY` |
| **67** | `notAllowedOnRDN` | Attempted to remove a value currently used as the RDN | Use ModifyDN/rename properly |
| **68** | `entryAlreadyExists` | `Add` or `ModifyDN` collides with an existing DN | Treat as a **name conflict**; do not auto-overwrite |
| **69** | `objectClassModsProhibited` | Attempted a prohibited structural class modification | Review schema/migration model |
| **51/52** | `busy` / `unavailable` | Server busy or unavailable | Check server; consider bounded retry |

These codes do not necessarily map 1-to-1 to specific Java exception classes. **Log the LDAP code and a safe diagnostic message** when possible, while avoiding logging sensitive data or assuming every LDAP server returns identical messages. See [OpenLDAP — LDAP Result Codes](https://openldap.org/doc/admin25/appendix-ldap-result-codes.html).

### Two Different "Already Exists" Errors

- **`entryAlreadyExists (68)`:** the target **entry DN** already exists. For example, calling `Add` twice with `dn: uid=linh,ou=people,...`; or trying to rename `uid=mai` to `uid=linh`'s DN.
- **`attributeOrValueExists (20)`:** **the value of an attribute** is already present in the entry. For example, entry `cn=developers,...` already contains `member: uid=linh,...`, yet the client sends `Modify ADD member: uid=linh,...`.

They require different handling. Code 68 concerns the identity/DN; code 20 concerns an attribute or value inside an **existing entry**. Do not lump both into "user already exists" and make the same overwrite decision.

## 3. Duplicate DN: Why You Must Not Call `rebind` to Fix It

Suppose a user-creation service runs:

```text
Add uid=linh,ou=people,dc=example,dc=org
→ LDAP result 68: entryAlreadyExists
```

There are two main reasons:

1. **Re-creating the same object:** an earlier request succeeded and the client retried; or the user clicked a button twice.
2. **Genuine conflict:** someone else already used that DN for another entry; the application picked a colliding identifier.

You cannot distinguish these two cases from code 68 alone. You need a clear identity policy: whether `uid` is unique within the OU, whether the existing account belongs to the same subject, and whether the create API supports an **idempotency key**.

### `bind`, `rebind`, and `save`

| Spring API | Typical Meaning | When the DN Already Exists |
| --- | --- | --- |
| `LdapTemplate.bind(ctx)` | **Create a new entry** at the specified DN | Fails with name-already-bound error if entry exists |
| `LdapTemplate.create(entity)` | **Create a new entry** from an ODM entity | Also not an upsert by default |
| `LdapTemplate.rebind(ctx)` | Replace an existing entry | **Not** a safe way to ignore duplicates; can lose existing attributes |
| `LdapTemplate.modifyAttributes(...)` | Modify one or more attributes of an existing entry | Not a command to create a new entry |
| `LdapRepository.save(entity)` | Repository chooses create/update based on entity state | Must understand `isNew`/DN detection; do not assume atomic upsert |

**Do not write** logic such as "if `bind` throws `NameAlreadyBoundException`, call `rebind`". You could accidentally overwrite someone else's account or lose `objectClass` values, group-related data, ACL metadata, and attributes not mapped in Java.

If the business requirement genuinely calls for updating an existing entry, first **verify that the existing entry belongs to the right subject**, determine which attributes are allowed to change, and then use `modifyAttributes` or a controlled ODM update. If create-only semantics are desired, return a **conflict** result.

### Race Condition When Checking Existence First

```text
Client A: lookup(uid=linh) → not found
Client B: lookup(uid=linh) → not found
Client A: Add uid=linh → success
Client B: Add uid=linh → entryAlreadyExists (68)
```

Therefore, `if (!exists) create()` **does not eliminate race conditions**. The Add operation on the server is the final conflict check. The API must handle duplicates **at the write call itself**, even if it performs a pre-check to improve UX.

## 4. Missing `cn`/`sn` and `inetOrgPerson` Schema Violations

LDAP schemas define **object classes** of kind `ABSTRACT`, `STRUCTURAL`, or `AUXILIARY`. They specify `SUP` (superclass), `MUST`, and `MAY`. For a standard `inetOrgPerson` user:

```mermaid
flowchart TD
    A["top — ABSTRACT; MUST objectClass"] --> B["person — STRUCTURAL; MUST cn, sn"]
    B --> C["organizationalPerson — STRUCTURAL"]
    C --> D["inetOrgPerson — STRUCTURAL; MAY uid, mail..."]
```

`inetOrgPerson` inherits `cn` and `sn` from `person`. An entry **that has all the `objectClass` values but is missing `sn`** is still invalid.

### Valid LDIF

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
```

### Invalid LDIF: Missing `MUST` Attribute

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
mail: linh@example.org
# Missing sn:
```

The example above is for illustrating the error only; when importing test LDIF, remove comment lines or follow LDIF comment syntax. A schema-enforcing directory can return `objectClassViolation (65)` due to the missing `sn`. Fix this by **supplying a valid `sn` value**, not by removing `person` from `objectClass`, since `inetOrgPerson` inherits from it.

### Different Schema Errors to Recognize

**Attribute not permitted in object class**:

```ldif
dn: cn=basic-person,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
cn: Basic Person
sn: Person
mail: basic@example.org
```

Under the standard `person` schema, `mail` is neither `MUST` nor `MAY`. Without an auxiliary class or DIT content rule extending it, the directory may return `objectClassViolation (65)`. Fix this by choosing the **appropriate structural class** (for example `inetOrgPerson` with its full parent chain) or using a deliberate schema extension; do not just add attributes arbitrarily.

**Attribute completely undefined**:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
internalUnknownAttribute: A123
```

If `internalUnknownAttribute` is not in the server's `attributeTypes`, you may receive `undefinedAttributeType (17)`. If the server defines it but the entry's classes do not permit it, you may receive `objectClassViolation (65)`. **These two situations are not fixed the same way**.

**Constraint-violating values**:

- A `SINGLE-VALUE` attribute written with two values: typically `constraintViolation (19)`.
- An attribute with numeric or DN syntax receiving a malformed value: possibly `invalidAttributeSyntax (21)`.
- An LDAP server with custom policies may return `unwillingToPerform (53)` or another code; inspect the diagnostic message and that directory's documentation.

Beyond `objectClass`, distinguish **schema-required attributes** from **RDN naming** and **business** requirements. `uid` and `mail` are not `MUST` in `inetOrgPerson` per RFC 2798, yet `uid` must be present/valid if `uid=...` is chosen as the RDN; the application itself may require `mail` due to registration rules.

Authoritative sources: [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html), [RFC 4519 — Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html), [RFC 2798 — inetOrgPerson](https://www.rfc-editor.org/rfc/rfc2798.html).

## 5. Spring Data LDAP Mapping: A Valid Java Class Does Not Guarantee a Valid Entry

Spring Data LDAP maps LDAP entries to Java entities via Spring LDAP ODM:

```java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class DirectoryPerson {

    @Id
    private Name dn;

    @DnAttribute(value = "uid", index = 0)
    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    @Transient
    private String fullLabel;

    public DirectoryPerson() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }

    public String getSurname() { return surname; }
    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

Important points:

- `@Entry` and `@Id` **must** come from `org.springframework.ldap.odm.annotations`. `@Id` uses `javax.naming.Name`, not a JPA `Long` key.
- `@Entry.objectClasses` should declare the exact classes managed by the entity; when ODM creates an entry, the annotation's class list is written. It does not automatically populate every `MUST` attribute.
- `@Attribute(name="sn")` must map to the `sn` attribute; if a Java field named `surname` is mapped by default as `surname`, the server may report `undefinedAttributeType` or a disallowed attribute.
- `@DnAttribute(index=0)` works with `@Entry.base` to build the RDN. If `spring.ldap.base=dc=example,dc=org`, do not repeat this suffix in `@Entry.base`.
- `@Transient` prevents a UI-only field from being written as an LDAP attribute that does not exist in the schema.

Repository example:

```java
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
    DirectoryPerson findByUid(String uid);
}
```

Calling `repository.save(entity)` may take the create or update path depending on entity state. To make **Add (new creation)** explicit, you can use `LdapTemplate.create(entity)` or `LdapTemplate.bind(ctx)`; do not assume `save` always means create.

Documentation: [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html), [`LdapTemplate` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html).

## 6. Java: Creating Entries with Duplicate DN and Schema Error Handling

Suppose Spring Boot configures `LdapTemplate` and the LDAP base:

```yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
```

The hostname is illustrative only. A real environment needs the actual hostname, certificate/trust chain, and a bind account permitted to add entries under `ou=people`. Never commit passwords to source control or print secrets to logs.

The following snippet uses the lower-level API so **DN**, **objectClasses**, and `MUST` attributes are explicit:

```java
import javax.naming.Name;

import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.NoPermissionException;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.SchemaViolationException;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonDirectoryWriter {

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public enum CreateOutcome {
        CREATED, DN_ALREADY_EXISTS
    }

    public CreateOutcome create(
            String uid, String commonName, String surname, String mail) {

        validateRequired(uid, commonName, surname);

        // DN relative to spring.ldap.base = dc=example,dc=org.
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        DirContextAdapter ctx = new DirContextAdapter(dn);
        ctx.setAttributeValues("objectClass", new String[] {
                "top", "person", "organizationalPerson", "inetOrgPerson"
        });
        ctx.setAttributeValue("uid", uid);
        ctx.setAttributeValue("cn", commonName);
        ctx.setAttributeValue("sn", surname);
        if (mail != null && !mail.isBlank()) {
            ctx.setAttributeValue("mail", mail);
        }

        try {
            ldapTemplate.bind(ctx);   // LDAP Add for a DN.
            return CreateOutcome.CREATED;
        } catch (NameAlreadyBoundException ex) {
            // Report conflict only; DO NOT rebind or blindly update.
            return CreateOutcome.DN_ALREADY_EXISTS;
        } catch (SchemaViolationException ex) {
            throw new DirectoryEntryRejectedException(
                    "Directory rejected due to objectClass/schema rules", ex);
        } catch (NameNotFoundException ex) {
            throw new DirectoryEntryRejectedException(
                    "Parent DN or base DN does not exist or is unreachable", ex);
        } catch (NoPermissionException ex) {
            throw new DirectoryEntryRejectedException(
                    "Bind account does not have permission to create entry", ex);
        }
    }

    private static void validateRequired(
            String uid, String cn, String sn) {
        if (uid == null || uid.isBlank()
                || cn == null || cn.isBlank()
                || sn == null || sn.isBlank()) {
            throw new IllegalArgumentException(
                    "uid, cn, and sn must have values");
        }
    }

    public static final class DirectoryEntryRejectedException
            extends RuntimeException {
        public DirectoryEntryRejectedException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

Usage example:

```java
PersonDirectoryWriter writer = new PersonDirectoryWriter(ldapTemplate);

var outcome = writer.create(
        "linh", "Linh Nguyen", "Nguyen", "linh@example.org");

if (outcome == PersonDirectoryWriter.CreateOutcome.DN_ALREADY_EXISTS) {
    // Create-only API: return conflict or handle verified idempotency.
}
```

**Why does the code catch exceptions by class?**

- `org.springframework.ldap.NameAlreadyBoundException` reflects a **name already bound** error. In an Add operation, this usually corresponds to LDAP code 68.
- `org.springframework.ldap.SchemaViolationException` corresponds to schema errors; it can appear on `objectClassViolation (65)`.
- `org.springframework.ldap.NameNotFoundException` typically indicates the target/parent DN does not exist or cannot be found within current scope/permissions.
- `org.springframework.ldap.NoPermissionException` points to insufficient permissions.

Spring LDAP translates JNDI `NamingException` instances into **runtime exceptions** in the `org.springframework.ldap` package. **There is no guarantee that every server result code maps to one fixed exception class**: some violations return different codes, get wrapped in another exception, or include vendor-specific details. Therefore, inspect `Caused by` and the server result for accurate diagnostics.

If input data is invalid before writing, the service can return a validation error. If the directory rejects it due to schema rules, log it as a data/LDAP rule error; avoid returning the server's raw exception message in HTTP responses, as it can leak DNs, OUs, accounts, or directory structure.

### Handling Code 20 When Adding a Group Member

Suppose the group `cn=developers,ou=groups,dc=example,dc=org` already has:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=example,dc=org
```

Sending **the same `member`** via `Modify ADD_ATTRIBUTE` can return LDAP code 20 — `attributeOrValueExists`. In Spring LDAP, depending on the JNDI mapping, this error may be translated into `AttributeInUseException`. This is **not** a duplicate DN for the group or user; the group entry already existing is expected.

For an idempotent "ensure user belongs to group" operation, read membership and treat an already-present value as "goal already satisfied" **only after verifying** the exact DN and permissions. Even after pre-reading, you still must handle race conditions if another client modifies the group concurrently. Do not replace the entire `member` set with a list derived from stale reads if doing so could cause lost updates.

## 7. When Attributes Are Missing: Distinguishing Create, Modify, and Mapping

The phrase "missing attribute" can refer to **three different errors**:

### 7.1. Creating an Entry Missing a `MUST` Attribute

For example, creating an `inetOrgPerson` while omitting `sn`. The directory rejects it under schema rules, usually `objectClassViolation (65)`. **Fix:** include `sn` in the initial Add request, and also check `cn` and any requirements introduced by schema extensions.

### 7.2. Deleting a `MUST` Attribute from an Existing Entry

A `ModifyRequest` removing `sn` from an `inetOrgPerson` entry can also be rejected with code 65. If this request contains multiple modifications, per RFC 4511, **the entire list of modifications in the request is processed atomically**: if the server returns an error, no part of the request is applied.

LDIF example illustrating an intentionally failing request:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
changetype: modify
replace: description
description: Changed
-
delete: sn
```

Since `sn` is `MUST` and the server rejects deleting it, `description` in **the same ModifyRequest** is also not applied. However, if Java executed a separate ModifyRequest updating `description` first and then sent a second request deleting `sn`, an error in the second request **does not roll back** the first request. Do not equate a Java method or an arbitrary `@Transactional` annotation with a multi-request LDAP transaction.

### 7.3. Finding/Deleting an Attribute That Does Not Exist

When sending `Modify DELETE mail=...` on an entry that has no `mail` or lacks the value to delete, the server may return `noSuchAttribute (16)`. This is **different from a missing `MUST` attribute**.

- A missing `MUST` attribute violates entry structural constraints.
- `noSuchAttribute (16)` involves an operation targeting a non-existent attribute or value.
- Reading `mail` and getting `null` is not necessarily an error: `mail` is `MAY` in the `inetOrgPerson` schema and may also be hidden by ACLs.

### 7.4. Java Field Has Data, but LDAP Does Not Write It Correctly

With ODM, a `surname` field needs `@Attribute(name="sn")`. Omitting the annotation when the Java name differs from the LDAP name can cause the mapper to attempt writing `surname`, triggering `undefinedAttributeType`/`objectClassViolation`, while the required `sn` remains missing.

Similarly, a UI-only field `displayLabel` needs `@Transient` so it is not mapped as an unknown LDAP attribute. `@Entry.objectClasses` must include the classes required for all attributes managed by the entity. Inspect the **actual mapping emitted** and the attributes received by the server rather than looking only at DTOs or JSON requests.

## 8. Analyze by Root-Cause Branch, Not Just the Outermost Exception Name

```mermaid
flowchart TD
    A["LDAP write failed"] --> B{"Is there an LDAP result code?"}
    B -->|"No: network/timeout error"| C["Outcome may be uncertain; re-read state"]
    B -->|"Yes"| D{"Which code?"}
    D -->|"68"| E["Duplicate DN: check identity/idempotency; do not rebind"]
    D -->|"65"| F["objectClasses, MUST/MAY, structural chain, schema"]
    D -->|"17/19/21"| G["Attribute name, SINGLE-VALUE, syntax, and policy"]
    D -->|"16/20"| H["Attribute/value already missing or already exists"]
    D -->|"32/34/64"| I["Base DN, parent, RDN, and DN syntax"]
    D -->|"49/50"| J["Credentials, ACLs, and bind identity"]
    E --> K["Fix the root cause and verify"]
    F --> K
    G --> K
    H --> K
    I --> K
    J --> K
```

When an exception in `PersonService` looks like:

```text
org.springframework.ldap.SchemaViolationException: ...
Caused by: javax.naming.directory.SchemaViolationException:
  [LDAP: error code 65 - ...]
```

inspect the **failing operation** (Add or Modify), DN, attributes intended to be written, `objectClass`, and server diagnostic message. With `repository.save(...)`, check whether it is creating a new entry or updating an existing one. A "repository error" can actually be a server-side schema error, not a Spring bean creation issue.

Do not turn on trace-level logging for credentials in production just to inspect LDAP requests. When technical logs are needed, include correlation ID, operation type, error code, timestamp, and **masked** DNs according to your data protection policy.

## 9. Direct Observation with `ldapsearch` and `ldapadd`

Use a **test** LDAP server with a prepared tree and schema; never intentionally send malformed writes to a production directory. With the OpenLDAP client, check the parent:

```bash
ldapsearch -x -H ldaps://ldap.example.org:636 \
  -D "cn=test-writer,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn objectClass ou
```

To add an entry, create `person-valid.ldif` containing a single entry:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
```

Then submit:

```bash
ldapadd -x -H ldaps://ldap.example.org:636 \
  -D "cn=test-writer,ou=services,dc=example,dc=org" \
  -W -f person-valid.ldif
```

- The first run succeeds if the parent and permissions are valid.
- The second run with the same DN returns **`Already exists (68)`**.
- If you remove `sn: Nguyen` from the file and use a DN that does not yet exist, a standard-compliant directory returns **`Object class violation (65)`**.
- If you substitute an attribute name not defined by the server, you may receive **`Undefined attribute type (17)`**.

Use `-W` to prompt interactively for the password. With `ldaps://`, configure appropriate trust material to verify the server certificate. If testing commands over `ldap://` in a test environment, do not send passwords over an unencrypted channel; use StartTLS if supported by the server. Replace hostnames and DNs in these examples with your actual test server/data.

### Inspecting the Active Schema on the LDAP Server

Do not guess `MUST/MAY` from Java classes. Many LDAP servers publish subschema information in the `subschemaSubentry` attribute:

```bash
ldapsearch -x -H ldaps://ldap.example.org:636 \
  -D "cn=test-writer,ou=services,dc=example,dc=org" -W \
  -s base -b "" subschemaSubentry
```

Take the **actual** subschema DN and read `objectClasses` and `attributeTypes` if the account has permission. A server may use a name like `cn=Subschema`, but do not assume every directory uses that DN. Follow `SUP` to accumulate `MUST` attributes from superclasses; check syntax, `SINGLE-VALUE`, and auxiliary/DIT content rules. This is how you tell `objectClassViolation` apart from custom attribute errors.

## 10. Retries, Idempotency, and Errors Without a Response

### When Receiving an Error Code from the Server

| State | Reasonable Default Behavior |
| --- | --- |
| `entryAlreadyExists (68)` | **Do not auto-retry Add** or call `rebind`; check conflict/idempotency |
| `objectClassViolation (65)` | Fix classes and `MUST/MAY` attributes; retry with **corrected data** |
| `undefinedAttributeType (17)` | Fix attribute name or schema; retrying with the same payload is useless |
| `constraintViolation (19)` / `invalidAttributeSyntax (21)` | Fix invalid value; do not treat as a transient network error |
| `attributeOrValueExists (20)` | Read current value; treat as complete only if it satisfies requirements and policy |
| `noSuchObject (32)` | Check parent DN, base DN, permissions, and actual entry |
| `insufficientAccessRights (50)` | Request proper permissions; do not retry repeatedly with an under-privileged account |
| `busy (51)` / `unavailable (52)` | Consider bounded retry with backoff and load limits; check request state |

### When Connection Drops or Times Out Before Receiving a Response

Suppose the application sends LDAP Add and the network drops before receiving a response. The server **may have created the entry successfully**. The client cannot infer that "exception = not written."

Safe workflow:

1. Attach an **operation/correlation ID** at the application layer to track business execution; never log passwords or PII.
2. Determine whether an **LDAPResult** was received or only a **transport exception**.
3. If the response is uncertain, **look up the target DN** using an account with read access. Check whether the entry has the expected `uid`, `cn`, `sn`, and business identifier.
4. If the state is already correct, mark the step complete; if the DN exists but belongs to someone else, return a conflict and do not overwrite.
5. If the DN is not found, consider retrying per policy and timeout budget, while still catching code 68 because another client might create it concurrently.
6. For multi-step workflows (add user, add to group, write DB audit), record checkpoints per step and handle compensation/idempotency; standard LDAP does not provide multi-entry transactions like JDBC.

**Re-reading also has limits:** ACLs may hide entries, replication may lag, or another client may modify the entry. For critical identity management systems, verify against the authoritative source and design synchronization appropriately rather than relying unconditionally on a single search.

## 11. What HTTP/API Errors Should the Application Return?

Mapping LDAP errors to a REST API is a **business decision**, not a rigid protocol lookup table:

| Business Scenario | Commonly Appropriate HTTP Status | Notes |
| --- | --- | --- |
| Create-only hits existing DN, caller is authorized to know | **409 Conflict** | Do not disclose account existence to unauthorized callers |
| Missing `cn`/`sn` due to client input | **400 Bad Request** or **422 Unprocessable Content** | Validate early; explain which fields are required |
| Directory schema differs from app expectations | **500** or dedicated configuration error | Do not blame the client when mapping or server schema is wrong |
| Caller lacks operation permissions | **403 Forbidden** | Distinguish caller permissions from service bind identity |
| Service account bind failed or LDAPS broken | **503** or system error per policy | This is not necessarily an HTTP caller 401 |
| Directory temporarily unavailable | **503 Service Unavailable** | Include Retry-After when justified; do not send raw LDAP messages |
| LDAP Add lost response, state unknown | Depends on workflow | May need 202/reconciliation; do not claim it rolled back |

If the **service account** LDAP bind fails, returning `401 Unauthorized` to end users is usually misleading: the user may be validly authenticated while the backend is misconfigured. Conversely, when the endpoint is an actual authentication service, apply dedicated response policies and account-enumeration defenses.

Example error returned to an authorized user:

```json
{
  "code": "DIRECTORY_ENTRY_CONFLICT",
  "message": "The user identifier is already in use.",
  "correlationId": "req-42e2"
}
```

Never return raw `Caused by` chains, internal DNs, bind account names, detailed certificate errors, or LDAP filters containing sensitive data in public responses.

## 12. Practical Troubleshooting Table

| Symptom | Check First | Avoid Doing |
| --- | --- | --- |
| Second Add returns 68 | Does the target DN actually belong to the same subject? | Calling `rebind` to overwrite as an "upsert" |
| `inetOrgPerson` missing `sn` | `MUST` from `person` and values produced by mapper | Removing `person` from `objectClass` |
| `@Entry` declares `top/person` yet writes `mail` | `mail` requires a suitable class like `inetOrgPerson` | Adding unfamiliar attributes without updating schema |
| Code has `surname` field but LDAP lacks `sn` | `@Attribute(name="sn")` | Assuming the mapper guesses from Java field names |
| LDAP returns 17 | Is the attribute name defined in subschema? | Inventing arbitrary attribute names |
| LDAP returns 19 | `SINGLE-VALUE`, server constraints/policies | Simply increasing retry counts |
| LDAP returns 20 when adding `member` | Does the value already exist in the group? | Treating it as a duplicate DN |
| LDAP returns 21 | Actual syntax of the attribute | Casting every value to String regardless of schema |
| LDAP returns 32 | Parent OU, base DN, ACLs | Changing only `objectClass` |
| LDAP returns 50 | Bind account and ACLs | Weakening server controls or using admin long-term |
| Error after renaming DN | RDN/naming rules, target DN collision, or missing entry | Building DNs by raw string concatenation |
| Timeout after `bind` | Did the request actually succeed? | Auto-retrying Add infinitely or recording a guaranteed "failure" |

## 13. Integration Testing Against a Test Directory

Use a test directory or embedded LDAP configured with the `inetOrgPerson` schema; never deliberately create schema-violating data in production. Fixtures should include parent `dc=example,dc=org` and `ou=people`. For write test cases, use an account with create/modify permissions limited to the test scope.

### Recommended Test Suite

1. **Happy path:** create `uid=test-a` with `top`, `person`, `organizationalPerson`, `inetOrgPerson`, `cn`, `sn`, and `uid`; read back the expected DN/attributes.
2. **Duplicate DN:** create `uid=test-a` a second time; verify conflict/68 (or service-handled `NameAlreadyBoundException`) and confirm the existing entry is unchanged.
3. **Missing `sn`:** create `uid=test-b` without `sn`; verify the directory rejects it with no partial entry created.
4. **Missing `cn`:** create `uid=test-c` without `cn`; verify schema validation.
5. **Optional mail:** creating `uid=test-d` without `mail` still succeeds under the standard `inetOrgPerson` schema.
6. **Undefined attribute:** add an attribute name not in the schema; distinguish error 17 from 65 if the server differentiates them.
7. **Wrong structural chain:** try `inetOrgPerson` together with `organizationalUnit`; a standard-compliant server must reject it.
8. **Non-existent parent:** create under `ou=missing`; distinguish `noSuchObject (32)` from missing `MUST` attributes.
9. **Duplicate group member:** send `ADD_ATTRIBUTE member=<DN>` twice; verify code 20 and idempotency policy.
10. **ACLs:** use a read-only account and attempt Add; verify insufficient-permission error.
11. **Timeout during Add:** simulate a network error against the test directory; do not assume rollback; re-read DN/identity before deciding to retry.
12. **Concurrency:** two clients Add the same DN simultaneously; expect at most one success and one conflict.

Not every LDAP server throws **the exact same Java exception class** for each scenario, because implementations and Spring/JNDI exception translation can vary. Tests should assert **LDAP semantics and final state**; only assert specific exception classes when the project has pinned its library and test server versions.

### A Minimal Java Integration Test

This example shows test structure when an `LdapTemplate` bean and `PersonDirectoryWriter` are already configured against a **test directory**. Use a unique DN per run or clean up fixtures after the test:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class DirectoryWriterIntegrationTest {

    private final PersonDirectoryWriter writer;

    DirectoryWriterIntegrationTest(PersonDirectoryWriter writer) {
        this.writer = writer;
    }

    @Test
    void duplicateDnDoesNotOverwriteExistingEntry() {
        String uid = "test-duplicate";

        var first = writer.create(uid, "First Name", "User", null);
        assertEquals(
            PersonDirectoryWriter.CreateOutcome.CREATED, first);

        var second = writer.create(uid, "Different Name", "User", null);
        assertEquals(
            PersonDirectoryWriter.CreateOutcome.DN_ALREADY_EXISTS, second);

        // Also add a DN lookup to confirm cn is still "First Name".
    }
}
```

**Note:** the snippet above illustrates the idea and will not auto-inject via a JUnit 5 constructor without Spring test integration enabled. In a Spring Boot project using `@SpringBootTest` or `@SpringJUnitConfig`, configure the appropriate extension/bean injection and prepare independent fixtures for repeatability. Avoid running the test twice with the same DN without cleaning up data.

### Inspecting the Entry After Operations

```bash
ldapsearch -x -H ldaps://ldap.example.org:636 \
  -D "cn=test-reader,ou=services,dc=example,dc=org" -W \
  -b "uid=test-a,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" dn objectClass uid cn sn mail
```

Readable output confirms success, attribute integrity, and that the entry was not overwritten during a conflict.

## 14. Self-Assessment Questions

**Question 1.** Two callers simultaneously create an entry at `uid=mai,ou=people,dc=example,dc=org`. The second client receives code 68. What does this error mean?  
**Answer:** The target DN already exists; check conflict/idempotency. Do not assume it is the same person and do not automatically `rebind`.

**Question 2.** An `inetOrgPerson` entry has `uid`, `cn`, and `mail`, but no `sn`. Which error code is typically involved?  
**Answer:** `objectClassViolation (65)`, because `person` is a superclass and requires `cn`/`sn`.

**Question 3.** Are `uid` and `mail` `MUST` attributes of `inetOrgPerson` according to RFC 2798?  
**Answer:** No, they are `MAY`. `uid` is still needed in examples whose DN uses `uid=...`; `mail` may be required by business rules.

**Question 4.** Is `entryAlreadyExists (68)` the same as `attributeOrValueExists (20)`?  
**Answer:** No. Code 68 is a duplicate DN during Add/rename; code 20 is an existing attribute value during Modify ADD.

**Question 5.** A Java method sends two LDAP modify requests, and the second request omits a `MUST` attribute and fails. Does the first request roll back automatically?  
**Answer:** No. LDAP guarantees atomicity within a single `ModifyRequest`, not across a sequence of multiple requests.

**Question 6.** After sending Add, Java hits a timeout with no LDAPResult. Can you conclude the entry does not exist?  
**Answer:** No. The outcome is uncertain; check state by DN/identity and handle retries/idempotency safely.

## 15. Pre-Closure Incident Checklist

- [ ] Identified the failing **operation**: Add, Modify, ModifyDN, or repository save/create/update.
- [ ] Distinguished **duplicate DN (68)** from **duplicate attribute/value (20)**.
- [ ] Checked parent/base DN, RDN rules, and relative DN concatenation.
- [ ] Verified all `objectClass` and `MUST` attributes along the `SUP` chain; provided `cn`/`sn` for `inetOrgPerson`.
- [ ] Distinguished disallowed attribute (65), undefined attribute (17), constraint violation (19), and syntax error (21).
- [ ] Checked `@Entry`, `@Attribute`, `@Id` typed as `javax.naming.Name`, `@Transient`, and repository create/update paths.
- [ ] Did not call `rebind` or overwrite an entry without verifying subject identity and permissions.
- [ ] Read `Caused by`, result code, and diagnostic message with sensitive data masked.
- [ ] Confirmed the bind account has least-privilege permissions and connections use LDAPS/StartTLS where appropriate.
- [ ] For timeouts, did not assume rollback; verified state and designed retry/idempotency.
- [ ] Ran duplicate/missing MUST/schema/ACL/concurrency cases against a **test directory** and read back the results.

## References

- [RFC 4511 — LDAPv3 Protocol: result codes and ModifyRequest](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html)
- [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html)
- [RFC 2798 — inetOrgPerson Object Class](https://www.rfc-editor.org/rfc/rfc2798.html)
- [OpenLDAP — LDAP Result Codes](https://openldap.org/doc/admin25/appendix-ldap-result-codes.html)
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP — LdapTemplate API: bind, create, rebind, modifyAttributes](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — Exception hierarchy (NameAlreadyBound, SchemaViolation, NoPermission)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/package-summary.html)
- [Spring Data LDAP — Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
