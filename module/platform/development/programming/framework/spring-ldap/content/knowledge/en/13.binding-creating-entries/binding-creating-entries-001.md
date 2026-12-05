# Preparing a New DN and Object Class Before Creating an LDAP Entry

Creating an entry in LDAP is not just a matter of sending a username and a few attributes to the server. First, the application must choose the right **location in the Directory Information Tree (DIT)**, construct a valid **Distinguished Name (DN)**, determine the **object class** according to the schema, and provide all required attributes. If any of these elements is prepared incorrectly, the entry creation request may be rejected or the entry may be created in an unintended location.

In Spring LDAP, we typically build the DN with `LdapNameBuilder`, prepare the attributes with `DirContextAdapter`, and finally call `LdapTemplate.bind(...)`. This lesson belongs to the **Binding and Creating Entries** chapter of the **Spring LDAP** module, as part of the practical path covering DNs, schemas, filters, entry operations, `ContextSource` configuration, TLS connections, and secure directory access permissions.

After this lesson, you will be able to:

- Point out the differences between a DN, RDN, relative DN, and the base DN of `ContextSource`.
- Select an **existing parent DN** and build the new entry's DN using the LDAP name-handling API.
- Explain the roles of `objectClass`, structural object class, auxiliary object class, `MUST`/`MAY` attributes, and schema inheritance.
- Prepare an `inetOrgPerson`, an `organizationalUnit`, and distinguish the requirements of other object classes.
- Create an entry using `DirContextAdapter` and `LdapTemplate.bind(...)` without confusing it with LDAP Bind for authentication.
- Handle common errors: duplicate DN, missing parent, invalid RDN, missing `cn`/`sn`, schema errors, and insufficient permissions.
- Design pre-/post-creation tests, validate input data, and restrict write privileges.

## 1. Scenario: Adding an Account to the Directory Tree

Suppose the LDAP server currently has the following tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
├── ou=groups
│   └── cn=developers
└── ou=services
```

The application needs to create the user `uid=an` under the `ou=people` branch. Expected new DN:

```text
uid=an,ou=people,dc=example,dc=org
```

To submit an entry creation request successfully, you need to ensure:

1. **Parent entry** `ou=people,dc=example,dc=org` already exists.
2. **New RDN** `uid=an` complies with the server's naming policy and schema.
3. **New DN** is not already used by any entry in the same directory.
4. **Object class** of the entry accurately describes the type of user to be created.
5. **Required attributes** of the object class are declared.
6. The account used for the connection has **permission to add entries** in this branch.

Example of the desired entry in LDIF format:

```ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Nguyen
sn: Nguyen
givenName: An
mail: an@example.org
```

The `objectClass` lines represent the classes participating in the entry's hierarchy. `uid` is the attribute used as the RDN in this example, while `cn` and `sn` are attributes required by the `person` class. The final set of attributes must be valid against the schema of the actual LDAP server.

**Note on the term "bind":** in the LDAP protocol, the **Bind operation** is used to authenticate a connection. In JNDI/Spring LDAP, `LdapTemplate.bind(...)` is instead used in the workflow of **creating/binding an entry into the directory** (corresponding to adding an entry). These two operations serve different purposes: calling `ldapTemplate.bind(entry)` **does not log in a new user**, and does not automatically create a password or login permissions for that user.

## 2. DN and RDN: Identifying the Exact Address of the New Entry

A **DN** is a name that identifies an entry's location in the LDAP tree. The name is written from the entry's own RDN to the RDNs of its parent levels.

```text
Full DN: uid=an,ou=people,dc=example,dc=org
             │       │           └── suffix / domain components
             │       └── Parent OU
             └── RDN of the new entry
```

| Concept | Example | Meaning |
| --- | --- | --- |
| New RDN | `uid=an` | The name of the entry relative to its parent entry |
| Full Parent DN | `ou=people,dc=example,dc=org` | The entry directly containing the new entry |
| New Full DN | `uid=an,ou=people,dc=example,dc=org` | The entry name on the directory server |
| `ContextSource.base` | `dc=example,dc=org` | The relative root for Spring LDAP operations |
| New Relative DN | `uid=an,ou=people` | The name typically passed to `LdapTemplate.bind` |

**The parent DN must exist first.** LDAP does not automatically create `ou=people` when you add `uid=an`. If the people branch does not exist yet, you must first create the parent OU in a separate request, with the appropriate schema and write permissions.

The uniqueness of a DN is **tree-structured**: two entries with the same RDN `uid=an` but located under two different parent OUs can still have distinct DNs, if directory policy allows it. Conversely, you cannot create two different entries with the **same DN** within a single directory.

### Do Not Confuse "Unique uid" with "Unique DN"

Suppose you have:

```text
uid=an,ou=employees,dc=example,dc=org
uid=an,ou=contractors,dc=example,dc=org
```

Both entries have the value `uid=an`, but their DNs are different. LDAP **does not guarantee by default** that the `uid` attribute is unique across the entire tree. If an enterprise requires a unique login ID, it must implement a separate policy and control mechanism; do not rely solely on the new DN not colliding.

## 3. Relative DN When ContextSource Already Configures a Base

An illustrative Spring Boot configuration:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

The example above uses environment variables for the URL, bind DN, and password. In a production system, you need to configure trusted certificates/CAs, verify the TLS hostname, and keep passwords out of the repository.

With `ContextSource.base = "dc=example,dc=org"`:

```text
Relative DN to pass into LdapTemplate:
uid=an,ou=people

ContextSource base:
dc=example,dc=org

DN located by the LDAP server:
uid=an,ou=people,dc=example,dc=org
```

| ContextSource base configuration | DN to pass to `LdapTemplate` |
| --- | --- |
| `dc=example,dc=org` | `uid=an,ou=people` |
| `ou=people,dc=example,dc=org` | `uid=an` |
| Empty base | `uid=an,ou=people,dc=example,dc=org` |

If the template already has the base `dc=example,dc=org` and you pass the full DN `uid=an,ou=people,dc=example,dc=org`, the suffix may be applied **twice**, causing the operation to target the wrong location.

**The service account's Bind DN** (for example `cn=app-writer,ou=services,dc=example,dc=org`) is the identity used for connecting/authenticating. It is not the DN of the new entry and is usually configured separately.

## 4. Building DNs Safely with LdapNameBuilder

A DN is structured and should not be built by string concatenation:

```java
// Avoid:
String dn = "uid=" + suppliedUid + ",ou=people";
```

If `suppliedUid` contains commas, plus signs, backslashes, special characters, or spaces in positions requiring escaping, raw string concatenation can produce a malformed DN or point to another entry.

Spring LDAP provides `LdapNameBuilder`:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

public static Name newPersonDn(String suppliedUid) {
    if (suppliedUid == null || suppliedUid.isBlank()) {
        throw new IllegalArgumentException("uid must not be blank");
    }

    return LdapNameBuilder.newInstance()
        .add("ou", "people")
        .add("uid", suppliedUid)
        .build();
}
```

With `suppliedUid = "an"`, the relative name is represented as:

```text
uid=an,ou=people
```

With `suppliedUid = "an,qa"`, the builder treats the comma as **part of the RDN value**, rather than splitting it into a new RDN. However, **proper escaping does not mean the data is allowed to be used**: business logic must still validate length, patterns, normalization, and UID rules. An application might only allow UIDs consisting of letters, digits, and hyphens; that is a separate decision for the application/directory.

### Creating a DN with Multiple OUs

If the entry needs to reside directly under `ou=hanoi,ou=employees,ou=people`:

```java
Name dn = LdapNameBuilder.newInstance()
    .add("ou", "people")
    .add("ou", "employees")
    .add("ou", "hanoi")
    .add("uid", suppliedUid)
    .build();
```

The relative result has the form:

```text
uid=an,ou=hanoi,ou=employees,ou=people
```

Every parent entry `ou=people`, `ou=employees`, and `ou=hanoi` must exist along the exact path. If the application has multiple organizations/tenants, **do not take a raw OU string directly from a request to decide the parent DN unchecked**. Map permissions/tenants to an allowed set of branches on the application server side.

### The RDN Might Not Be uid

Some directories use `cn=...` as the RDN for naming a person, `ou=...` for an organizational unit, or multi-valued RDNs. There is no universal rule that every `inetOrgPerson` must use `uid` as its RDN. Follow the directory structure and any **name forms / DIT structure rules** enforced by the server, if present.

When the RDN contains `uid=an`, the new entry must carry the `uid` attribute with a matching value. Do not just set the name via the RDN and forget the attribute value required by the schema/naming rules.

## 5. Object Classes Determine the Entry Model

**`objectClass` is a multi-valued LDAP attribute** that indicates which object classes an entry belongs to. From the schema of each object class, the LDAP server determines constraints on attribute types and counts.

Three key groups of object classes:

| Object class type | Role | Example |
| --- | --- | --- |
| **Abstract** | Serves as a base for inheritance; not used alone as a concrete entry type | `top` |
| **Structural** | Defines the structural nature of the entry and inherits requirements | `person`, `organizationalPerson`, `inetOrgPerson`, `organizationalUnit` |
| **Auxiliary** | Adds extra attributes/behavior to a structural class if permitted by the schema | Auxiliary classes deployed by the directory |

A regular entry must follow valid structural object class rules. In the example:

```text
top (ABSTRACT)
    └── person (STRUCTURAL)
         └── organizationalPerson (STRUCTURAL)
              └── inetOrgPerson (STRUCTURAL)
```

This is **one structural inheritance chain**, not four independent competing structural classes. Creating an entry with `inetOrgPerson` requires accounting for the requirements inherited from `person` as well.

### MUST and MAY

| Schema concept | Meaning |
| --- | --- |
| `MUST` | Attribute required to be present for the entry to conform to the schema |
| `MAY` | Attribute allowed to be present, but not required |
| `SINGLE-VALUE` | Attribute type that permits at most one value |
| Syntax / matching rule | Defines the valid value format and how comparisons are performed |

For the `person` object class, two key required attributes are **`cn` and `sn`**. `inetOrgPerson` inherits these requirements. An entry containing `uid`, `mail`, or `givenName` may use them if the schema permits, but they cannot replace `cn` and `sn`.

### Do Not Arbitrarily Pick an Object Class by Business Name

"Employee" is not necessarily an object class named `employee`. In many systems, users are modeled with `inetOrgPerson` along with custom attributes or auxiliary classes. Choosing a class must be based on the **actual schema** of the server, not inferred from Java DTO names or SQL tables.

If the system needs an auxiliary class such as `posixAccount`, make sure that class actually exists in the schema and provide its additional `MUST` attributes. Adding only the new class name without providing all required attributes may cause the server to return an `objectClassViolation` error.

## 6. Preparing the objectClass Set for inetOrgPerson

An explicit way to declare this when creating a new entry:

```java
context.setAttributeValues("objectClass", new String[] {
    "top",
    "person",
    "organizationalPerson",
    "inetOrgPerson"
});
```

This is the full inheritance class chain in the example. `objectClass` is a multi-valued attribute; calling `setAttributeValue("objectClass", "...")` consecutively for each class may overwrite the previous value, leaving you without the desired set of classes.

Then provide the attributes:

```java
context.setAttributeValue("uid", "an");       // RDN name and UID attribute
context.setAttributeValue("cn", "An Nguyen");  // Required by person
context.setAttributeValue("sn", "Nguyen");     // Required by person
context.setAttributeValue("givenName", "An");  // Optional in a matching schema
context.setAttributeValue("mail", "an@example.org");
```

**Do not simply use `objectClass: inetOrgPerson` as a shortcut and assume every directory server will handle it identically**: the server may infer or require the full class chain depending on policy/implementation. When using examples for learning or testing, explicitly listing the class hierarchy makes the inherited requirements clear.

If the directory includes custom object classes, read the schema definitions, `MUST/MAY` attributes, class kinds, superclasses, and naming/DIT constraints before adding them to an entry.

## 7. Creating an organizationalUnit Before Creating Child Entries

When you want to add users to a new OU, create the **parent OU** first, in top-down order.

For example, creating `ou=contractors,ou=people,dc=example,dc=org` when `ou=people` already exists:

```ldif
dn: ou=contractors,ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: contractors
description: External contractors
```

Unlike `inetOrgPerson`, the `organizationalUnit` object class requires the `ou` attribute. You should not add `cn` and `sn` and treat an OU as a user.

Java example:

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.support.LdapNameBuilder;

Name ouDn = LdapNameBuilder.newInstance()
    .add("ou", "people")
    .add("ou", "contractors")
    .build();

DirContextAdapter ouContext = new DirContextAdapter(ouDn);
ouContext.setAttributeValues("objectClass",
    new String[] {"top", "organizationalUnit"});
ouContext.setAttributeValue("ou", "contractors");
ouContext.setAttributeValue("description", "External contractors");

ldapTemplate.bind(ouContext);
```

This snippet assumes a configured `ldapTemplate` variable and a service account with permission to create OUs. This operation adds **one OU entry**. Only after that OU exists should you create users directly beneath it:

```text
uid=an,ou=contractors,ou=people,dc=example,dc=org
```

If multiple OUs need to be created, adding multiple entries are separate requests. Do not assume a sequence of multiple `bind` calls is an LDAP transaction with full rollback.

## 8. Writing a Repository to Create Users with Spring LDAP

The following Java 17+ example demonstrates the workflow of **preparing the DN, object classes, and attributes**, and only then sending the Add request via `LdapTemplate.bind(...)`. It uses `DirContextAdapter` to avoid manually building JNDI `Attributes` structures.

```java
import java.util.List;
import java.util.Objects;
import javax.naming.Name;

import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonEntryRepository {
    private final LdapTemplate ldapTemplate;

    public PersonEntryRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void create(
            String uid,
            String commonName,
            String surname,
            List<String> emails) {

        requireText(uid, "uid");
        requireText(commonName, "commonName");
        requireText(surname, "surname");
        Objects.requireNonNull(emails, "emails");

        // The app confirms the user is created under ou=people.
        Name relativeDn = LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", uid)
            .build();

        // New context: no entry has been written to the server yet.
        DirContextAdapter entry = new DirContextAdapter(relativeDn);
        entry.setAttributeValues("objectClass", new String[] {
            "top", "person", "organizationalPerson", "inetOrgPerson"
        });
        entry.setAttributeValue("uid", uid);
        entry.setAttributeValue("cn", commonName);
        entry.setAttributeValue("sn", surname);

        // Mail is optional; this example sets the entire submitted set.
        if (!emails.isEmpty()) {
            entry.setAttributeValues(
                "mail",
                emails.toArray(String[]::new)
            );
        }

        // Only this call asks the LDAP server to create the entry.
        ldapTemplate.bind(entry);
    }

    private static void requireText(String value, String fieldName) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                fieldName + " must not be blank");
        }
    }
}
```

Explanation of each decision:

1. **Validate required data before sending.** This example only checks for blank values; a real application needs UID policies, lengths, email formats, and business constraints.
2. **Use `LdapNameBuilder` to construct the DN safely.** Select the `ou=people` parent controlled by the application rather than accepting an entire DN from the request.
3. **Create `DirContextAdapter(relativeDn)`.** This is an in-memory object preparing the new entry, not the result of `lookupContext`.
4. **Set object classes first.** The array contains the abstract class and structural chain appropriate for a user.
5. **Populate the attributes.** `uid` matches the RDN; `cn` and `sn` satisfy the requirements from `person`.
6. **Set `mail` only when values are present.** Do not pass an empty array to represent "an empty email".
7. **Call `ldapTemplate.bind(entry)`.** Spring LDAP obtains a context via `ContextSource` and sends the entry creation request. If the server returns an error, do not record the creation as successful.

### Why Doesn't the Example Create userPassword?

Creating a directory entry and setting **login credentials** are two related but distinct operations. `userPassword`, password policies, hashing methods, security requirements, and password change flows depend on the LDAP server. Do not add plaintext passwords to LDIF files or logs. If there is a requirement to create a login account, handle it separately according to the directory's authentication, TLS, and secret-management policies.

### What About LdapClient and ODM?

In supported Spring LDAP versions, `LdapClient` and ODM can provide ways to express entry creation operations or map from models. Whichever API you choose, the **DN, object class, required attributes, and permission to add entries** must still be right. `LdapTemplate.bind(...)` is used in this lesson because it makes the data preparation process clearest.

## 9. Entry Creation Flow and Notes on Updates

Once prepared, the basic flow is:

```text
Business request
      │
      ▼
Select allowed OU, verify parent already exists
      │
      ▼
LdapNameBuilder → valid relative DN
      │
      ▼
Choose structural object class + MUST/MAY attributes
      │
      ▼
DirContextAdapter → objectClass, uid, cn, sn, ...
      │
      ▼
LdapTemplate.bind(entry)
      │
      ├── Success → new entry exists at DN
      └── Error → classify root cause / decide handling
```

**`bind` is a creation operation, not an automatic "create-or-update".** If an entry at the DN already exists, the server may return `entryAlreadyExists`. When you want to **modify** attributes of an existing entry, the proper workflow is usually:

```java
// Update concept, not a replacement for bind when creating a new entry:
var current = ldapTemplate.lookupContext(relativeDn);
current.setAttributeValue("displayName", "An N.");
ldapTemplate.modifyAttributes(current);
```

When you want to **move an entry to a new DN**, use the appropriate rename/ModifyDN operation instead of changing the `uid` attribute and assuming the DN has changed.

### "Check Existence Then Bind" Still Has a Race Condition

Applications sometimes check first:

```text
lookup(DN) → not found
bind(DN)   → create
```

Between those two calls, another request may have created an entry at the same DN. Therefore, pre-checking only helps display a friendly message; **the server remains the authority on uniqueness at the moment of addition**. Always handle `entryAlreadyExists` right when calling `bind`.

Similarly, if the connection drops **after** the Add request has been sent but before the application receives a response, the actual state may be unknown. Do not retry blindly as if the operation definitely did not happen. You can look up the DN again with appropriate permissions, verify identifying attributes, and apply your application's idempotency policy.

## 10. Creating Groups or Other Entry Types Requires Different Schemas

Choosing `inetOrgPerson` for an individual account **does not mean** every other entry uses the same set of attributes.

| Entry type | Illustrative structural object class | Typical required attributes | Common RDN |
| --- | --- | --- | --- |
| User | `inetOrgPerson` (inherits from `person`) | `cn`, `sn` | `uid` or `cn` per naming policy |
| Organizational unit | `organizationalUnit` | `ou` | `ou` |
| Group of names | `groupOfNames` | `cn`, `member` | `cn` |
| Domain component | `domain` or equivalent class supported by server | Schema-dependent, usually includes `dc` | `dc` |

Minimal example of a group:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
```

The `groupOfNames` class typically requires at least one `member` value. If business logic requires an **empty group**, do not simply omit `member` and assume the server will still allow creation; choose a group model/schema supported by your directory server.

The `member` value is the **DN of the member entry**, not the DN of the group itself. The parent `ou=groups` must also exist. Whether the server validates that the member DN actually exists depends on the implementation/policy, so the application needs an appropriate validation policy.

**Do not mix incompatible structural object classes.** For example, attaching both `inetOrgPerson` and `organizationalUnit` as two independent structural branches to the same entry may cause an `objectClassViolation` error. If you need to attach additional information, select an appropriate auxiliary class and check the schema.

## 11. Common LDAP Errors When Preparing DNs and Schemas

| Result/error from server | Common meaning | How to check |
| --- | --- | --- |
| `entryAlreadyExists (68)` | The new DN is already in use | Check normalized name and duplicate handling policy |
| `noSuchObject (32)` | The parent entry or a required branch does not exist | Check parent DN, base context, create parent OU first |
| `objectClassViolation (65)` | Missing `MUST`, disallowed attribute, or wrong object class chain | Read schema; check `objectClass`, `cn`, `sn` |
| `invalidAttributeSyntax (21)` | Value does not match the attribute's syntax | Verify format and data type |
| `namingViolation (64)` | Name violates naming rules/DIT structure | Check RDN and name forms enforced by the server |
| `insufficientAccessRights (50)` | Bind account lacks Add/write permissions in the OU | Check ACLs and service account scope |
| Connection, bind, or TLS error | Server unreachable, invalid bind, or invalid certificate | Check URL, CA/truststore, secret, and network |

The codes in the table are LDAP protocol result codes; the Spring LDAP library typically represents errors via corresponding exceptions. **Exact exception class names depend on the version and error translation**, so you should not catch a single `Exception` and treat every situation as "already exists".

Two issues that are easy to confuse:

- **Parent entry does not exist:** a child entry cannot be created directly even if the child's DN looks valid.
- **Child entry already exists:** return a duplicate error or run an intentional update flow; do not repeatedly call Add trying to "upsert".

If a connection fails mid-operation, record the state as **unknown** when no final response is received. Do not rely solely on the client throwing an exception to conclude the server definitely did not create the entry.

## 12. Safety Checklist Before Creating an Entry

For an endpoint that allows adding users, check:

| Item to verify | Why it matters |
| --- | --- |
| **Target branch is approved** | Prevents requests from arbitrarily creating entries in unauthorized OUs/tenants |
| **Parent DN exists** | LDAP Add does not automatically create the entire parent path |
| **RDN has appropriate attribute type** | Name conforms to naming policy, schema, and entry data |
| **RDN value is escaped** | Avoids unchecked DN string concatenation |
| **DN is not a duplicate** | Returns a clear error on `entryAlreadyExists`, avoids assuming tree-wide UID uniqueness |
| **Object class exists in schema** | Prevents sending custom classes not registered on the server |
| **Valid MUST/MAY and syntax** | Includes inherited attributes and single/multi-value constraints |
| **ACL of entry-creating account** | Grants Add permission only on necessary branches |
| **Secure TLS and secrets** | LDAPS/StartTLS, trusted certificates, bind password not in logs |
| **Do not send unnecessary sensitive data** | Reduces risk surface and avoids disallowed attributes |
| **Clear entry creation error handling** | Distinguishes duplicate DN, missing parent, missing permission, schema errors, and outages |
| **Retry handling strategy** | Avoids duplicates or misreporting in unknown-response scenarios |

A **read-only** service account should not be granted permission to create entries. If an application performs both reads and writes, you can separate bind credentials or restrict ACLs by function/OU; do not use a directory administrator account for all routine requests.

For enterprise environments, configure timeouts, monitor Add failure rates, and ensure connection resilience. Pooling or a `ContextSource` proxy can aid operations, but **does not replace schema validation, ACLs, or DN placement decisions**.

## 13. Verifying Creation Operations with Command-Line Tools

The OpenLDAP client command `ldapadd` can be used to cross-check Spring LDAP in a test environment where writes are permitted. The file `new-person.ldif` is sample data following section 1, without a password.

```bash
ldapadd -x -H ldaps://ldap.example.org:636 \
  -D "cn=app-writer,ou=services,dc=example,dc=org" -W \
  -f new-person.ldif
```

After creation, read back that exact entry:

```bash
ldapsearch -x -LLL -H ldaps://ldap.example.org:636 \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "uid=an,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn objectClass uid cn sn mail
```

Note: `ldapadd` and `ldapsearch -b` typically use **full DNs** in LDIF and on the command line, unlike the **relative DN** passed to `LdapTemplate` when `ContextSource.base` is configured.

In practice, the creating account and the reading account may differ. If an entry was just added but the reader account lacks permission to view it, do not immediately conclude that the Add command failed; distinguish access permissions from write results.

**Do not run test commands in production**, do not use admin accounts without an authorization process, and do not pass passwords directly as command-line arguments to avoid exposing them via shell history or process lists.

## 14. Testing DN Construction and Object Classes in Spring LDAP

Testing should be separated into two layers: **unit tests for preparing data** without an LDAP server and **integration tests to verify actual Add operations**.

### 14.1. Unit Testing DN Construction

Java 17 + JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.support.LdapNameBuilder;

class PersonDnTest {
    @Test
    void buildsExpectedRelativeDn() {
        Name dn = LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", "an")
            .build();

        assertEquals("uid=an,ou=people", dn.toString());
    }

    @Test
    void commaInsideUidDoesNotCreateAnotherRdn() {
        Name dn = LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", "an,qa")
            .build();

        assertEquals(2, dn.size());
        assertTrue(dn.toString().contains("\\,"));
    }
}
```

The second test is important because the value `an,qa` still creates only **one uid RDN** under `ou=people`; the comma is escaped in the DN. If the UID policy does not permit commas, the validation layer must still reject this value, even though the builder can produce a valid name.

### 14.2. Unit Testing the New Entry's Attribute Set

No Add request needs to be sent to verify that the object has populated `objectClass`, `cn`, and `sn` properly:

```java
import static org.junit.jupiter.api.Assertions.*;

import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.support.LdapNameBuilder;

class NewPersonAttributesTest {
    @Test
    void preparesRequiredAttributesBeforeBind() {
        Name dn = LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", "an")
            .build();

        DirContextAdapter entry = new DirContextAdapter(dn);
        entry.setAttributeValues("objectClass", new String[] {
            "top", "person", "organizationalPerson", "inetOrgPerson"
        });
        entry.setAttributeValue("uid", "an");
        entry.setAttributeValue("cn", "An Nguyen");
        entry.setAttributeValue("sn", "Nguyen");

        assertEquals("uid=an,ou=people", entry.getDn().toString());
        assertEquals("an", entry.getStringAttribute("uid"));
        assertEquals("An Nguyen", entry.getStringAttribute("cn"));
        assertEquals("Nguyen", entry.getStringAttribute("sn"));
        assertEquals(4, entry.getStringAttributes("objectClass").length);
    }
}
```

These tests verify the **local dataset** of the adapter. They do not prove that the parent DN exists, that the server accepts the schema, or that the account has Add permissions.

### 14.3. Integration Testing with a Test LDAP Server

Prepare a dedicated subtree (for example `ou=people,dc=test,dc=example,dc=org`) and an account with pre-granted permissions. Cases to verify:

1. **Parent exists:** `bind` successfully creates a user in the test branch.
2. **Exact DN:** `lookup` by relative DN returns the right entry without duplicating the base suffix.
3. **Object classes:** reading back shows the structural chain and attributes matching the server schema.
4. **Missing `cn` or `sn`:** the server rejects the invalid entry.
5. **Missing parent:** Add does not automatically create the OU and returns the corresponding error.
6. **DN already exists:** the second creation attempt is rejected; no second entry is created with the same name.
7. **RDN with special characters:** if permitted by the naming policy, the builder constructs the name properly; the server resolves the escaped name accurately.
8. **ACL:** a read-only account cannot Add; a write account has permissions only in the allowed test OU.
9. **TLS/credentials:** connections with invalid certificates or wrong bind credentials must fail clearly.
10. **Uncertain outcome after timeout:** the application has a way to check the entry before retrying, rather than definitively reporting "not created".

Testing with real data should only be done in an appropriate test environment. If cleanup is needed, delete test entries with proper permissions in child-before-parent order; do not touch entries belonging to real users.

## 15. Misconceptions to Avoid

| Misconception | Correct understanding |
| --- | --- |
| `LdapTemplate.bind` is a login operation | In the context of creating an entry, it requests **adding an entry**; LDAP Bind authentication is a separate operation |
| Only `uid` and `mail` are needed to create an `inetOrgPerson` | `cn` and `sn` are also required due to inheritance from `person` |
| `objectClass` can be chosen just from the Java DTO name | It must follow the schema and valid structural/auxiliary types |
| DNs can be built freely via string concatenation | RDNs must be escaped and OUs/tenants must be controlled |
| Both `ContextSource.base` and the new entry's DN must be full DNs | When a base context is set, the template typically expects a relative DN |
| LDAP automatically creates parent OUs if the DN is long enough | LDAP Add does not create missing parents |
| `uid` is always the RDN for every user | The RDN depends on the naming policy; it may be `cn` or another attribute |
| An unused new DN means the uid is unique across the whole tree | UIDs can collide across different OUs unless a separate policy prevents it |
| Call `bind` again to update an existing entry | Modifying an existing entry requires Modify; changing a DN requires ModifyDN |
| Calling `setAttributeValue` saves data on the server | The setter only modifies the in-memory adapter; `bind` is what sends the Add request |
| A timeout definitely means the Add was not executed | The server may have created the entry before the response was lost |
| Search permission implies Add permission | LDAP ACLs can grant read permission while denying entry additions |

## 16. Self-Check Exercise

Given the directory tree:

```text
dc=example,dc=org
├── ou=people
│   └── ou=employees
└── ou=groups
```

The application uses `ContextSource.base = "dc=example,dc=org"` and needs to create user `uid=mai` under `ou=employees,ou=people`. Assume the LDAP server supports `inetOrgPerson`, RDN `uid`, and the service account has permission to create entries in that OU.

**Questions:**

1. What must Mai's full DN be?
2. Which relative DN should be passed to `new DirContextAdapter(dn)`?
3. In what order should `LdapNameBuilder` be called to construct the relative DN?
4. Which names should `objectClass` contain in the `inetOrgPerson` inheritance chain?
5. Which two required attributes are inherited from `person`?
6. Why can't `uid=mai,ou=contractors,ou=people,...` be created immediately if `ou=contractors` does not exist yet?
7. Do the two entries `uid=mai,ou=employees,...` and `uid=mai,ou=contractors,...` have the same DN?
8. What typically happens if `bind` is called twice with the same DN?
9. Once the user has just been created, should you call `bind` again to change `displayName`?
10. If the client times out after sending Add, can you be sure the server did not create the entry?

### Answers and Explanations

1. `uid=mai,ou=employees,ou=people,dc=example,dc=org`.
2. `uid=mai,ou=employees,ou=people` because ContextSource already contains `dc=example,dc=org`.
3. `newInstance().add("ou","people").add("ou","employees").add("uid","mai").build()`.
4. `top`, `person`, `organizationalPerson`, and `inetOrgPerson`.
5. `cn` and `sn`; you must provide them with valid values.
6. LDAP does not create parents automatically; you need to create/ensure `ou=contractors` first.
7. No. The two DNs are different because their parent OUs differ, even though the UID value is the same.
8. The first call may succeed; the second will usually be rejected because the DN already exists. Do not treat `bind` as an upsert.
9. No; use the appropriate Modify / `LdapTemplate.modifyAttributes` operation.
10. No. The request may have reached the server and succeeded before the connection failed; you must re-verify the state according to your workflow.

## 17. Summary and References

Before calling `LdapTemplate.bind(...)` to create an entry, you must prepare the **new DN** according to the DIT structure and an **object class** compliant with the schema. The DN must have an existing parent, a valid RDN, no name collision, and be built safely with `LdapNameBuilder`. If `ContextSource` already has a base DN, Spring LDAP operations typically use a **relative DN** rather than a full DN.

For `inetOrgPerson`, declare a valid class chain and populate inherited required attributes such as `cn`/`sn`. `DirContextAdapter` prepares attributes in memory, while `LdapTemplate.bind` actually asks the LDAP server to create the entry. Final success always depends on the schema, naming policy, ACLs, TLS, and the Add result from the server. Modify/ModifyDN are separate operations and must not be replaced by repeated Add calls.

References:

- [Spring LDAP — Reference Documentation](https://docs.spring.io/spring-ldap/reference/): bind/create entry operations, `DirContextAdapter`, `LdapTemplate`, and `ContextSource`.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `bind` overloads, lookup, modify, and rename.
- [Spring LDAP — DirContextAdapter API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextAdapter.html): creating a context holding a new entry's attributes.
- [Spring LDAP — LdapNameBuilder API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapNameBuilder.html): building escaped DNs/RDNs.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DNs, object classes, `MUST`/`MAY`, and schema.
- [RFC 4514 — LDAP Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN/RDN representation and escaping.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Bind, Add, Modify, ModifyDN, and LDAP result codes.
- [RFC 2798 — Definition of the inetOrgPerson LDAP Object Class](https://www.rfc-editor.org/rfc/rfc2798): definition of `inetOrgPerson`.
