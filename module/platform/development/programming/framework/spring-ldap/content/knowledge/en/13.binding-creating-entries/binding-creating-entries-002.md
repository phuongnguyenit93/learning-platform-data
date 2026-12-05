# Binding an Entry with Attributes

In LDAP, **creating a new entry** is commonly called *binding* in the Java Naming and Directory Interface (JNDI) API. With **Spring LDAP**, a direct and controllable way to create an entry is to construct a `javax.naming.directory.Attributes` object, specify the entry's Distinguished Name (DN), and then call:

```java
ldapTemplate.bind(dn, null, attributes);
```

This call adds **a new entry** to the Directory Information Tree (DIT), rather than performing a **bind to authenticate a password**. The distinction is crucial: learners may write the right Java method yet misunderstand its purpose, construct a DN with a missing parent, omit required schema attributes, or create entries with an account lacking write permissions.

This lesson belongs to the **Binding and Creating Entries** chapter of the **SPRING_LDAP** module. We will focus on using `BasicAttributes`, `BasicAttribute`, and `LdapTemplate.bind(Name, Object, Attributes)` in a Spring application, connecting them with `ContextSource`, DNs, schemas, error control, and safe directory access testing. Where helpful, the lesson compares creating entries via `DirContextAdapter`, `LdapClient`, and ODM so learners know how to make the right choice.

**After this lesson, you will be able to:**

- Distinguish *LDAP Add / creating an entry* from *LDAP bind / authenticating an account*.
- Build a DN relative to `ContextSource.base` using `LdapNameBuilder`, with proper escaping for RDN values.
- Construct an `Attributes` set with `BasicAttributes(true)`, `BasicAttribute`, and complete `objectClass` and required attributes.
- Create test users and groups using `LdapTemplate.bind(dn, null, attributes)`.
- Distinguish creating a new entry from updating with `modifyAttributes`, overwriting with `rebind`, and moving with `rename`.
- Handle duplicate DNs, nonexistent parents, insufficient permissions, schema violations, and connection failures.
- Write unit tests for DN/Attributes construction, integration tests for actual entry creation, and avoid retry mistakes when write status is uncertain.

## 1. What Does Creating an Entry Mean?

An LDAP directory is a tree of entries with unique DNs. For example:

```text
dc=example,dc=org
├── ou=People
│   ├── uid=an
│   └── uid=binh
├── ou=Groups
│   └── cn=Engineering
└── ou=ServiceAccounts
    └── cn=app-writer
```

If the application needs to add a new user `uid=chi`, the target entry will have the full DN:

```text
uid=chi,ou=People,dc=example,dc=org
```

Example entry content in LDIF:

```ldif
dn: uid=chi,ou=People,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: chi
cn: Chi Nguyen
sn: Nguyen
givenName: Chi
mail: chi@example.org
```

Conditions that must be guaranteed:

1. **Parent exists:** `ou=People,dc=example,dc=org` has already been created.
2. **DN is unoccupied:** no other entry exists at `uid=chi,ou=People,...`.
3. **Valid object classes:** the server accepts the `objectClass` values matching the schema.
4. **Required attributes are provided:** for `person`, for example, `cn` and `sn` are required attributes under the standard schema.
5. **RDN value is present in the entry:** if the RDN is `uid=chi`, the entry must have a matching `uid` value.
6. **Principal has creation permission:** the bind account is allowed to add entries under the `ou=People` branch.
7. **Secure connection:** LDAPS or StartTLS with certificate/hostname verification when transmitting data and credentials.

**Creating an entry is not modifying an existing entry.** If the DN is already in use, the Add operation normally fails with `entryAlreadyExists` at the LDAP protocol level and the corresponding exception in Spring LDAP.

## 2. Two Different Meanings of the Word "bind"

The term *bind* appears with two meanings:

| Context | Meaning | API or operation |
| --- | --- | --- |
| **LDAP BindRequest** | Authenticating/associating an identity with an LDAP connection | LDAP simple bind, SASL bind; `ContextSource`, `LdapTemplate.authenticate(...)` |
| **JNDI Context.bind** | Associating an object/attributes with a name; with the LDAP provider, creating an entry | `DirContext.bind(...)`, `LdapTemplate.bind(dn, obj, attrs)` |
| **Spring LDAP bind entry** | Creating a new entry from a DN and data | `LdapTemplate.bind(dn, null, attributes)` |

Example:

```java
// Creates an entry, does not authenticate a user:
ldapTemplate.bind(dn, null, attrs);
```

Different from:

```java
// Conceptual example: authenticating a user's password.
boolean authenticated = ldapTemplate.authenticate(
    "ou=People",
    "(uid=chi)",
    suppliedPassword
);
```

The `authenticate(...)` snippet illustrates a common Spring LDAP overload; when handling real logins, you must protect passwords, constrain filter scope, prevent enumeration, and choose an appropriate authentication mechanism.

**Do not confuse adding a user with granting login capability.** Creating an `inetOrgPerson` entry does not automatically guarantee that the account has a password, an enabled login state, or application authorization.

## 3. The `LdapTemplate.bind(...)` API

Spring LDAP Javadoc publishes the following entry-creation overloads:

```java
void bind(Name dn, Object obj, Attributes attributes);
void bind(String dn, Object obj, Attributes attributes);
void bind(DirContextOperations ctx);
```

In versions with nullability annotations, the two parameters `obj` and `attributes` may be `null`, **but must not both be `null` at the same time**. In this lesson, we use:

```java
ldapTemplate.bind(relativeDn, null, attributes);
```

| Parameter | Usage in this lesson | Role |
| --- | --- | --- |
| `dn` | `Name` or `String` describing the relative DN | Location of the entry to add |
| `obj` | `null` | No separate Java object/DirContext supplied |
| `attributes` | `BasicAttributes` | Attributes for creating the entry, including objectClass and required fields |

### 3.1. Why Is `obj` `null`?

JNDI `DirContext.bind(Name, Object, Attributes)` allows supplying both an object and an attribute set. For a typical LDAP entry, **Attributes alone are sufficient to describe the data to create**, so `null` can be passed for `obj`.

Conversely, the following call makes no sense:

```java
// Invalid according to the bind contract: obj and attrs are both null.
ldapTemplate.bind(relativeDn, null, null);
```

If you want to use an object such as `DirContextAdapter`, there is the `bind(DirContextOperations)` overload or the corresponding `LdapClient` APIs. Do not mix the two styles unnecessarily.

### 3.2. Does `bind` Return the Created Entry?

`LdapTemplate.bind(...)` returns `void`. If the server returns a successful Add result, the call completes without an exception. When you need to verify the contents, call `lookup` or `search` in a subsequent step.

In a multi-server replication environment, reading from another replica **immediately after writing** may see stale state; choose an endpoint/verification strategy suitable for your consistency requirements.

## 4. Building `Attributes` with JNDI

JNDI uses:

```java
javax.naming.directory.Attributes
javax.naming.directory.Attribute
javax.naming.directory.BasicAttributes
javax.naming.directory.BasicAttribute
```

- `Attributes` is the collection of attribute types of an entry.
- `Attribute` holds one attribute type and its values.
- `BasicAttributes` is a standard implementation of `Attributes`.
- `BasicAttribute` is a standard implementation of `Attribute`.

### 4.1. Example Creating an Attribute Set for `inetOrgPerson`

```java
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

public static Attributes newPersonAttributes() {
    // true: case-insensitive attribute ID lookup.
    Attributes attrs = new BasicAttributes(true);

    BasicAttribute objectClasses = new BasicAttribute("objectClass");
    objectClasses.add("top");
    objectClasses.add("person");
    objectClasses.add("organizationalPerson");
    objectClasses.add("inetOrgPerson");

    attrs.put(objectClasses);
    attrs.put("uid", "chi");
    attrs.put("cn", "Chi Nguyen");
    attrs.put("sn", "Nguyen");
    attrs.put("givenName", "Chi");
    attrs.put("mail", "chi@example.org");

    return attrs;
}
```

The lines:

```java
attrs.put("uid", "chi");
attrs.put("cn", "Chi Nguyen");
```

create/set an `Attribute` for each corresponding name. Meanwhile, `BasicAttribute("objectClass")` allows adding multiple values `top`, `person`, `organizationalPerson`, `inetOrgPerson` before putting the entire attribute into `attrs`.

**Do not call `attrs.put("objectClass", value)` multiple times intending to add multiple objectClasses.** The `put(String id, Object value)` overload **replaces the attribute** with the new value rather than appending an element to the existing attribute. Use a `BasicAttribute` and call `add(...)` for the values.

### 4.2. Why Should You Use `BasicAttributes(true)`?

JNDI `BasicAttributes` has a constructor taking `boolean ignoreCase`:

```java
Attributes attrs = new BasicAttributes(true);
```

`true` enables **case-insensitive lookup of attribute IDs** inside the JNDI container. For example, `attrs.get("CN")` and `attrs.get("cn")` find the same attribute.

This does **not** mean all LDAP values become case-insensitive. Matching rules for `uid`, `cn`, DNs, or custom attributes are governed by the **LDAP server schema**.

### 4.3. Multi-Valued Attributes

If the application is allowed to store multiple email addresses, you can use:

```java
BasicAttribute emails = new BasicAttribute("mail");
emails.add("chi@example.org");
emails.add("chi.work@example.net");
attrs.put(emails);
```

Multi-valued LDAP attributes normally have **set semantics**; you should not rely on the order in which code calls `add` to determine a primary email.

Some schemas or application policies restrict `mail` to a single value. Verify the actual schema/validation rules before adding multiple values.

### 4.4. Non-String Binary Attributes

Some attributes contain binary data such as `jpegPhoto` or certificates. If permitted by the server/schema, the value may be a `byte[]` rather than a `String`.

Do not convert a `byte[]` with `String.valueOf(...)` and send it to LDAP, as the result will not carry the binary content. For sensitive data, restrict size, read/write permissions, logging, and appropriate transmission mechanisms.

## 5. New DN and `ContextSource.base`

Suppose Spring LDAP is configured with:

```java
contextSource.setBase("dc=example,dc=org");
```

Calls to `LdapTemplate` normally use DNs **relative to that base**:

| DN passed to template | Full DN in directory |
| --- | --- |
| `uid=chi,ou=People` | `uid=chi,ou=People,dc=example,dc=org` |
| `cn=Engineering,ou=Groups` | `cn=Engineering,ou=Groups,dc=example,dc=org` |
| `ou=People` | `ou=People,dc=example,dc=org` |

With `ContextSource.base = dc=example,dc=org`, if you mistakenly pass:

```java
ldapTemplate.bind(
    "uid=chi,ou=People,dc=example,dc=org",
    null,
    attrs
);
```

the application may construct a path with a **duplicated suffix** when Spring LDAP resolves the DN relative to the base. This typically results in a missing-parent error or an incorrect DN.

### 5.1. Building DNs with `LdapNameBuilder`

`LdapNameBuilder` joins RDNs with proper escaping instead of string concatenation:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance()
    .add("ou", "People")
    .add("uid", "chi")
    .build();

ldapTemplate.bind(relativeDn, null, attrs);
```

If `uid` comes from user input and contains a comma or plus sign:

```text
uid = "chi,qa"
```

the builder escapes special characters according to DN syntax, preventing a comma inside the value from being interpreted as an RDN separator.

**DN escaping differs from LDAP filter escaping.** When searching with filters, use `LdapQueryBuilder` or filter APIs that escape according to **RFC 4515**; when building DNs, use `LdapNameBuilder` following the DN rules of **RFC 4514**.

### 5.2. The RDN Must Match an Attribute in the Entry

For the DN:

```text
uid=chi,ou=People,dc=example,dc=org
```

the entry should include the attribute:

```ldif
uid: chi
```

An RDN is not just an "arbitrary directory label". The schema/naming model requires the value used in the RDN to match the entry's contents. If using `cn=Chi Nguyen` as the RDN, the application must include the corresponding `cn` value in the attribute set and a permitted objectClass.

### 5.3. The Parent Must Exist First

LDAP Add does not automatically create all parents in a DN.

If the following does not exist yet:

```text
ou=People,dc=example,dc=org
```

then you cannot expect `bind("uid=chi,ou=People",...)` to automatically create `ou=People` and the `dc=example,dc=org` suffix.

For provisioning applications, create the required OU branches through a dedicated infrastructure process, in the proper order, and with a privileged account. Directory structure creation should not happen ad hoc simply because a user-creation request names a nonexistent OU.

## 6. Complete Spring LDAP Repository Example

A repository should accept data already validated at the application layer and **only perform the mapping and entry-creation task**. The example below uses Java 17+ and a Spring-configured `LdapTemplate`.

### 6.1. Input DTO

```java
public record NewPerson(
    String uid,
    String commonName,
    String surname,
    String givenName,
    String email
) {}
```

`uid` is the identifier used in the RDN. `commonName` and `surname` supply `cn` and `sn` per the `person` schema.

In a real API, validate required fields before calling the repository: non-blank, acceptable length, controlled attribute names and OU, and specific business rules. DN escaping **does not replace** data validation.

### 6.2. Repository

```java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class LdapPersonRepository {
    private final LdapTemplate ldapTemplate;

    public LdapPersonRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void create(NewPerson person) {
        if (person.uid() == null || person.uid().isBlank()
                || person.commonName() == null
                || person.commonName().isBlank()
                || person.surname() == null
                || person.surname().isBlank()) {
            throw new IllegalArgumentException(
                "Missing required person fields");
        }

        Name relativeDn = LdapNameBuilder.newInstance()
            .add("ou", "People")
            .add("uid", person.uid())
            .build();

        Attributes attributes = personAttributes(person);

        // Only this operation sends the entry creation request to LDAP.
        ldapTemplate.bind(relativeDn, null, attributes);
    }

    static Attributes personAttributes(NewPerson person) {
        Attributes attrs = new BasicAttributes(true);

        BasicAttribute objectClasses =
            new BasicAttribute("objectClass");
        objectClasses.add("top");
        objectClasses.add("person");
        objectClasses.add("organizationalPerson");
        objectClasses.add("inetOrgPerson");
        attrs.put(objectClasses);

        attrs.put("uid", person.uid());
        attrs.put("cn", person.commonName());
        attrs.put("sn", person.surname());

        if (person.givenName() != null
                && !person.givenName().isBlank()) {
            attrs.put("givenName", person.givenName());
        }
        if (person.email() != null && !person.email().isBlank()) {
            attrs.put("mail", person.email());
        }
        return attrs;
    }
}
```

**Assumptions of this example:**

- `ContextSource.base = dc=example,dc=org`.
- Parent `ou=People` already exists.
- The server supports object classes `top/person/organizationalPerson/inetOrgPerson` with the corresponding attributes.
- `uid` is an allowed naming attribute for this entry type.
- The bind account has permission to add entries under People.
- Business policy accepts creating the entry without a password; passwords and activation are managed through a separate workflow.

The code creates **one new entry**, without implicitly performing side actions such as granting group memberships, sending activation emails, or writing to an HR system. Those steps must be orchestrated at the use-case layer, not hidden inside `personAttributes(...)`.

### 6.3. Service Call

```java
NewPerson person = new NewPerson(
    "chi",
    "Chi Nguyen",
    "Nguyen",
    "Chi",
    "chi@example.org"
);

repository.create(person);
```

If creation succeeds, the entry can be looked up by:

```text
uid=chi,ou=People,dc=example,dc=org
```

In a real environment, clarify authorization to create users, duplicate prevention, audit event storage, and account activation rules. Creating an LDAP record alone is **not** the end of the entire onboarding workflow.

## 7. Schema and `objectClass` Determine Which Data Is Valid

The LDAP server validates entries against its schema. An `Attributes` set cannot contain only `uid` and `mail` if the objectClass requires other attributes.

### 7.1. Common Standard Inheritance Chain

```text
top
  └── person
       └── organizationalPerson
            └── inetOrgPerson
```

Personal accounts using `inetOrgPerson` can declare multiple objectClasses in this inheritance hierarchy. Under the standard schema:

| ObjectClass / kind | Example requirements or capabilities |
| --- | --- |
| `top` | Base superclass, required objectClass |
| `person` | Requires `cn` and `sn` |
| `organizationalPerson` | Extends `person` with organizational attributes |
| `inetOrgPerson` | Extends to support attributes commonly used for Internet users such as `uid`, `mail` |

**Not every directory uses the exact default schema.** Active Directory, OpenLDAP with extensions, and custom schemas may impose additional constraints or different objectClasses. Before creating entries in production, inspect the server's schema and the organization's provisioning policy.

### 7.2. Can You Send Only `objectClass=inetOrgPerson`?

Some LDAP servers may infer superclasses or accept specific objectClass lists, but you should not assume every server behaves identically. The examples in this lesson explicitly list `top/person/organizationalPerson/inetOrgPerson` for clarity.

**Schema inheritance** is not the same as a developer inventing an arbitrary list of names. If a structural objectClass is invalid or missing a `MUST` attribute, the server may return `objectClassViolation` and Spring LDAP translates it into a schema-related exception.

### 7.3. The RDN Must Not Be a Schema-Disallowed Field

If you build a DN with `uid=chi` while `attributes` omits `uid: chi`, the entry may be rejected. If `cn` has an invalid type, `sn` is empty where disallowed by rules, or an attribute is added that belongs to neither `MUST` nor `MAY` of the declared objectClasses, the server may reject the request as well.

Create a **single** helper function that constructs both the DN and attributes from the same validated input to reduce the risk of RDN/attribute mismatch.

## 8. Another Example: Creating a Group with `groupOfNames`

To illustrate a multi-valued attribute clearly, consider adding the Engineering group under `ou=Groups`.

A `groupOfNames` group typically has these `MUST` attributes:

- `cn` — common name of the group.
- `member` — at least one member DN under the standard schema.

Example:

```java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import org.springframework.ldap.support.LdapNameBuilder;

Name groupDn = LdapNameBuilder.newInstance()
    .add("ou", "Groups")
    .add("cn", "Engineering")
    .build();

Attributes groupAttrs = new BasicAttributes(true);

BasicAttribute classes = new BasicAttribute("objectClass");
classes.add("top");
classes.add("groupOfNames");
groupAttrs.put(classes);

groupAttrs.put("cn", "Engineering");

BasicAttribute members = new BasicAttribute("member");
members.add("uid=an,ou=People,dc=example,dc=org");
members.add("uid=chi,ou=People,dc=example,dc=org");
groupAttrs.put(members);

ldapTemplate.bind(groupDn, null, groupAttrs);
```

In this example:

- `groupDn` is the DN relative to `ContextSource.base`.
- The values of `member` are **full DNs** of members, not DNs relative to Spring LDAP's base.
- The multi-valued `member` attribute is constructed with a single `BasicAttribute` containing multiple values.
- The People entries for An and Chi must comply with data policies; existence checks and ACLs depend on server rules.

**Do not try to create an empty `groupOfNames` group by omitting `member`** if the schema still enforces it as `MUST`. If the application needs groups with no members, choose an appropriate group model/schema (if supported by the server) rather than breaking the rules.

### 8.1. A DN Used as an Attribute Value Does Not Automatically Apply the Base

Do not confuse them:

```java
// Path to the entry to create: relative to ContextSource.base
Name groupDn = LdapNameBuilder.newInstance()
    .add("ou", "Groups")
    .add("cn", "Engineering")
    .build();

// Value of the member attribute: full DN per the directory schema
String memberValue =
    "uid=an,ou=People,dc=example,dc=org";
```

Choosing the right DN form becomes even more critical when an organization has multiple nested OUs, multiple suffixes, or groups spanning multiple naming contexts.

## 9. Use `Attributes` or `DirContextAdapter`?

Both can be used for entry creation. However, this lesson focuses on **binding entries with plain Attributes**.

| Criterion | `BasicAttributes` + `bind(dn,null,attrs)` | `DirContextAdapter` + `bind(ctx)` |
| --- | --- | --- |
| Data model | JNDI `Attributes`/`Attribute` | Spring LDAP `DirContextOperations` |
| Setting values | `put(...)`, `BasicAttribute.add(...)` | `setAttributeValue(s)`, `addAttributeValue` |
| Where is DN passed? | The `dn` argument to bind | DN attached to the context |
| Attribute set | Built explicitly before the bind call | Built inside the adapter |
| Best suited for | Understanding JNDI mechanics, simple data | Spring LDAP code wanting a more ergonomic API |
| Updating existing entry | Use `modifyAttributes` separately | `lookupContext` then `modifyAttributes(ctx)` |

Creating via adapter:

```java
import org.springframework.ldap.core.DirContextAdapter;

DirContextAdapter ctx = new DirContextAdapter(relativeDn);

ctx.setAttributeValues(
    "objectClass",
    new String[] {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
);
ctx.setAttributeValue("uid", "chi");
ctx.setAttributeValue("cn", "Chi Nguyen");
ctx.setAttributeValue("sn", "Nguyen");

ldapTemplate.bind(ctx);
```

Choose **one** clear approach. Do not create both `BasicAttributes` and `DirContextAdapter` to do the same job when there is no special need.

### 9.1. `LdapClient` and ODM

Spring LDAP also provides the fluent `LdapClient` API—for example, binding a prepared context—and ODM offers `create(Object entry)` when an entity is mapped with appropriate annotations.

Those APIs must still satisfy the LDAP server's conditions: new DN, existing parent, valid objectClass/schema, and write permissions. **Choosing an API does not remove LDAP's limits or constraints.**

## 10. Differences Between `bind`, `rebind`, `modifyAttributes`, and `rename`

| Method | Primary meaning | Use case |
| --- | --- | --- |
| `bind(dn, null, attrs)` | **Create a new entry** at the DN | Onboarding a new entry |
| `rebind(dn, null, attrs)` | Replace an existing entry per the API contract | Consider carefully: may overwrite a lot of data |
| `modifyAttributes(dn, items)` | Modify attributes of an existing entry | Updating mail, phone, description |
| `modifyAttributes(ctx)` | Apply changes tracked by the adapter | Updating a looked-up context |
| `rename(oldDn, newDn)` | Change RDN or move entry location | Changing UID in DN, moving OU |
| `unbind(dn)` | Delete an entry per the API contract | Decommissioning an unused entry |

**Do not use `rebind` as "create if not exists"** when the goal is duplicate protection. Spring LDAP Javadoc describes `rebind` as replacing an existing entry; accidental replacement can wipe out attributes not included in the payload.

**Do not use `bind` to update values** of an existing entry. A creation request at an already-occupied DN normally fails—that is a data-protection behavior, not a bug to bypass by overwriting.

### 10.1. Creating an Entry Does Not Automatically Update External Relationships

If the application creates a new user and then needs to add them to a group's `member`, that is a **second operation**: modifying the group entry's attribute.

```text
Step A: Add user uid=chi
Step B: Modify group cn=Engineering, add member=DN_Chi
Step C: Verify state and audit
```

This is not an atomic multi-entry LDAP transaction guaranteed across all servers. If step A succeeds but B fails, you need a recovery or reconciliation plan rather than assuming the entire workflow succeeded.

## 11. Verifying an Entry Before and After Creation

### 11.1. Should You Check Whether the DN Exists Before Binding?

You can perform a lookup to return a friendlier message, but **pre-checking does not eliminate race conditions**:

```text
Request A: lookup(uid=chi) -> not found
Request B: lookup(uid=chi) -> not found
Request A: bind(uid=chi) -> success
Request B: bind(uid=chi) -> NameAlreadyBoundException
```

The application must still catch duplicate-DN errors on the actual bind operation.

For idempotent provisioning APIs, you can use a business key and inspect current state after a conflict; however, do not **silently treat a duplicate DN as success** if the existing entry has different data from the request.

### 11.2. Lookup to Verify

After binding, you can check:

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;

Name dn = LdapNameBuilder.newInstance()
    .add("ou", "People")
    .add("uid", "chi")
    .build();

Object created = ldapTemplate.lookup(dn);
```

`lookup(dn)` typically returns an object or context adapter depending on the configured `ContextSource` and `DirObjectFactory`. If you only need to confirm a few attributes, use an appropriate mapping overload:

```java
import org.springframework.ldap.core.AttributesMapper;

String createdUid = ldapTemplate.lookup(
    dn,
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("uid").get()
);
```

The mapper must handle cases where an attribute is absent (due to projection, ACLs, or data), rather than letting a `NullPointerException` be misinterpreted as a nonexistent user.

**If reading from a standby replica**, the entry may not appear immediately due to replication lag. For workflows requiring read-after-write consistency, choose an appropriate server/read path and confirmation mechanism.

### 11.3. Using `ldapsearch` to Verify

OpenLDAP tool example:

```bash
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -D "cn=app-reader,ou=ServiceAccounts,dc=example,dc=org" -W \
  -b "uid=chi,ou=People,dc=example,dc=org" -s base \
  "(objectClass=*)" uid cn sn objectClass
```

`-b` in the CLI takes a **full DN**, unlike the relative DN typically passed to `LdapTemplate` when `ContextSource.base` is configured.

`-W` prompts for the password instead of putting the password directly on the command line. Use TLS and verify certificates according to system policy.

## 12. Common Errors When Binding an Entry

Spring LDAP translates many JNDI checked `javax.naming.NamingException` errors into runtime exceptions under `org.springframework.ldap`.

| Situation | Common exception/result | How to handle |
| --- | --- | --- |
| DN already exists | `NameAlreadyBoundException` / `entryAlreadyExists` | Handle conflict, check data and idempotency |
| Parent DN does not exist | `NameNotFoundException` / `noSuchObject` | Create parent per workflow, verify base DN |
| Invalid DN syntax | `InvalidNameException` / `invalidDNSyntax` | Build using `LdapNameBuilder` |
| Missing `cn`/`sn` or wrong objectClass | `SchemaViolationException` / `objectClassViolation` | Fix payload according to schema |
| Disallowed attribute or invalid syntax | `InvalidAttributesException` / schema error | Check MAY/MUST, values, syntax |
| Bind account lacks add permission | `NoPermissionException` / `insufficientAccessRights` | Fix ACL/role scope, avoid blanket admin accounts |
| Server unavailable | `ServiceUnavailableException` | Monitor infrastructure and retry with policy |
| Network/TLS error | `CommunicationException` | Check socket, timeout, TLS, and operation state |
| Server disallows operation | `OperationNotSupportedException` or other result code | Check LDAP server policies and capabilities |

**Exact exception types depend on the server and JNDI provider.** Do not write code assuming all schema errors always throw a single class or that every network error can be retried safely.

### 12.1. Business-Level Conflict Handling

```java
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.SchemaViolationException;
import org.springframework.ldap.NoPermissionException;

public void provision(NewPerson person) {
    try {
        repository.create(person);
    } catch (NameAlreadyBoundException ex) {
        throw new IllegalStateException(
            "An LDAP entry already uses this DN", ex
        );
    } catch (SchemaViolationException ex) {
        throw new IllegalArgumentException(
            "Entry attributes do not satisfy LDAP schema", ex
        );
    } catch (NoPermissionException ex) {
        throw new IllegalStateException(
            "Provisioning account lacks LDAP permissions", ex
        );
    }
}
```

In a real application, replace these illustrative exceptions with appropriate service/domain error types and map them at the API layer. Never expose raw bind DNs, passwords, detailed schema internals, or stack traces in public responses.

### 12.2. Connection Loss Does Not Prove Add Failed

```text
Client sends AddRequest uid=chi
LDAP server creates entry successfully
Network drops before AddResponse
Client receives CommunicationException
```

You must not assume **"the entry was not created"**. Retrying immediately may hit `NameAlreadyBoundException`; if the client switches to an out-of-date replica, it may create conflicts or read stale data.

You need a **state reconciliation** workflow: look up the target DN on a source with appropriate consistency, verify the expected business key/attributes, record audit/correlation IDs, and only retry after evaluating idempotency. Above all, avoid infinite retries during infrastructure outages.

## 13. Security When Creating Entries

Creating an entry can issue a new identity and affect authentication, groups, or authorization. Multiple layers of protection are therefore required.

### 13.1. Least Privilege

The `app-writer` account should only be allowed to add/modify the required objects and branches. If the API only creates users under `ou=People`, do not grant write permissions across the entire `dc=example,dc=org` suffix.

Authorization policies must be enforced via **LDAP server ACLs**. Application-level validation is useful, but it does not replace ACLs.

### 13.2. Do Not Embed Passwords in Source Code

The `inetOrgPerson` creation examples in this lesson **do not set `userPassword`**. This is a deliberate choice to avoid encouraging cleartext passwords in source code/logs or suggesting that setting a single attribute constitutes a secure authentication flow.

If business logic requires creating credentials, follow the directory's password provisioning workflow:

- Use verified TLS across the entire transport path.
- Never store or log passwords in log files or exception messages.
- Respect password policies and server-supported hashing/update mechanisms.
- For Active Directory or specialized servers, setting passwords may use separate attributes/APIs and require different connection security/ACLs.
- Account activation, password resets, and authorization are typically separate business steps.

### 13.3. Validating User Input

Even though `LdapNameBuilder` escapes special characters in DNs, you must still validate:

- Allowed characters and lengths for `uid`.
- Data contracts for `cn`, `sn`, and `mail`.
- The `objectClass` set fixed per use case, never accepted arbitrarily from requests.
- Approved parent/OU where entries may be created.
- Default groups or permissions determined by policy, never taken directly from user input.
- Disallowing creation of service accounts or administrative entries via normal user endpoints.

**Escaping protects syntax; authorization determines whether the operation is allowed.**

### 13.4. Logging and Auditing

Log provisioning events with a correlation ID, outcome, and permitted business principal. Avoid logging full user DNs, emails, and especially passwords or sensitive attributes.

A `SchemaViolationException` may require technical details for investigation, but public APIs should only display appropriate messages; internal logs must be protected according to data policies.

## 14. Unit Testing DN and `Attributes`

No LDAP server is needed to test **how the application builds DNs and attribute sets**. You can create `BasicAttributes` and assert required fields with JUnit.

### 14.1. Testing the Attribute Set

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.*;

import javax.naming.directory.Attributes;
import javax.naming.directory.Attribute;
import org.junit.jupiter.api.Test;

class PersonAttributesTest {

    @Test
    void includesRequiredClassesAndAttributes() throws Exception {
        NewPerson p = new NewPerson(
            "chi", "Chi Nguyen", "Nguyen", "Chi", "chi@example.org"
        );

        Attributes attrs = LdapPersonRepository.personAttributes(p);

        Attribute classes = attrs.get("objectClass");
        assertTrue(classes.contains("top"));
        assertTrue(classes.contains("person"));
        assertTrue(classes.contains("organizationalPerson"));
        assertTrue(classes.contains("inetOrgPerson"));

        assertEquals("chi", attrs.get("uid").get());
        assertEquals("Chi Nguyen", attrs.get("cn").get());
        assertEquals("Nguyen", attrs.get("sn").get());
        assertEquals("chi@example.org", attrs.get("mail").get());
    }

    @Test
    void omitsOptionalBlankEmail() {
        NewPerson p = new NewPerson(
            "chi", "Chi Nguyen", "Nguyen", "Chi", ""
        );

        Attributes attrs = LdapPersonRepository.personAttributes(p);
        assertNull(attrs.get("mail"));
    }

    @Test
    void attributeNamesAreCaseInsensitiveLocally() {
        NewPerson p = new NewPerson(
            "chi", "Chi Nguyen", "Nguyen", "Chi", null
        );
        Attributes attrs = LdapPersonRepository.personAttributes(p);

        assertNotNull(attrs.get("OBJECTCLASS"));
        assertNotNull(attrs.get("CN"));
    }
}
```

These tests verify the **client-generated payload**, not whether the server shares the expected schema/ACLs. `BasicAttribute.contains(...)` also only checks values inside the local object and does not prove server matching rules.

### 14.2. Testing DNs with Special Characters

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance()
    .add("ou", "People")
    .add("uid", "chi,qa")
    .build();

// This name must contain exactly one uid RDN and one ou RDN.
assertEquals(2, dn.size());
assertEquals(
    "uid=chi\\,qa,ou=People",
    dn.toString()
);
```

This test shows that the comma in `uid` is escaped as a **data character** rather than becoming an RDN separator. Backslashes in Java string literals must be escaped as `\\`.

### 14.3. Verifying the Repository Calls `bind`

Use a mocked `LdapTemplate` in unit tests to verify:

1. The passed DN is `uid=chi,ou=People`, without duplicate suffixes.
2. The `obj` parameter is `null`.
3. `Attributes` contains the object classes and values for `uid`, `cn`, and `sn`.
4. `rebind` or `modifyAttributes` is not called when the intent is creating a new entry.
5. Inputs missing required fields are rejected before sending any LDAP request.

Depending on your mocking framework, you can use argument captors for `Name` and `Attributes` and inspect their state. There is no need to start an LDAP server to test call structure.

## 15. Integration Testing with an LDAP Server

Integration tests should use a test directory close to the real schema/ACLs. Some embedded servers may not accurately emulate Active Directory or production limits/schemas.

| Scenario | Setup | Expected outcome to verify |
| --- | --- | --- |
| Create valid new user | Parent `ou=People` exists, DN unused | Add succeeds; entry can be looked up |
| Re-create same DN | Entry already exists | Reports conflict/`NameAlreadyBoundException` |
| Parent does not exist | Use `ou=Unknown` | Reports appropriate parent/DN error |
| Missing `sn` | `person` schema requires `sn` | Server rejects payload |
| RDN `uid` absent from attrs | Attempt creation without `uid` | Server rejects per naming/schema |
| DN syntax with comma | `uid=chi,qa` | DN parses cleanly, no erroneous RDN split |
| Missing or wrong ObjectClass | Payload violates schema | Invalid entry is not created |
| User account lacks add permission | Bind principal is read-only | Add is rejected |
| Multi-valued attribute | Create group with multiple `member` values | All values read back per permissions |
| Read back on replica | Create on A, lookup on B | Recognizes replication lag |
| Network drop after Add | Simulated in authorized staging | No blind write retries; reconcile state |
| TLS handshake fail | Test server has invalid certificate | Fail closed, do not disable TLS verification |

### 15.1. Test Data Teardown Process

If tests actually create entries, use **dedicated test DNs** and clean up in a controlled manner—for example `uid=test-create-...` under a test OU.

Do not write teardown logic using `unbind` across all of `ou=People` or production branches. Delete only the exact test entries created, using appropriate identity/permissions, and handle cases where a test failed partway before the entry existed.

If a creation command encountered a connection error, teardown must also check actual state to avoid leaving stale garbage entries or deleting the wrong data.

## 16. Safe Entry Creation Implementation Checklist

Before calling `ldapTemplate.bind(...)`, ask yourself:

| Check | Question |
| --- | --- |
| DN | Built with `LdapNameBuilder`, with the right RDN and base? |
| Parent | Does the parent OU exist on the target write server? |
| Schema | Are ObjectClass, MUST, MAY, syntax, and naming attributes valid? |
| Attributes | Used `BasicAttributes(true)` and `BasicAttribute` properly for multi-valued fields? |
| Uniqueness | Could DN or business keys collide? Are race conditions handled? |
| Security | Does the bind principal have least privilege? Does TLS verify certificates? |
| Password | Is credential provisioning separated and are secrets kept out of logs? |
| Intent | Is this truly **creating a new entry**, not update/replace/rename? |
| Error handling | Does it distinguish duplicate DN, schema errors, ACL, network, and unknown state? |
| Verification | Can the entry be looked up on an appropriate source after creation? |
| Audit | Are correlation IDs and audit trails captured per security policy? |
| Testing | Are payload unit tests and schema/ACL integration tests complete? |

**Do not rely solely on a pre-check lookup to conclude there is no concurrency conflict.** Only the bind result and conflict-handling logic determine whether the entry creation was accepted by the server.

## 17. Practice Exercises

Suppose `ContextSource.base = dc=example,dc=org`, and OUs `ou=People` and `ou=Groups` already exist. The bind account has permission to create test entries.

**Exercise 1.** Create entry `uid=chi` under `ou=People`. When using `LdapTemplate.bind(Name, Object, Attributes)`, what should the `obj` parameter be if complete `Attributes` are provided?

**Exercise 2.** List the minimum objectClasses and attributes needed for `inetOrgPerson` per the lesson example. Why can missing `sn` cause the operation to fail?

**Exercise 3.** With `ContextSource.base = dc=example,dc=org`, should you pass the full DN `uid=chi,ou=People,dc=example,dc=org` or the relative DN `uid=chi,ou=People` to the template?

**Exercise 4.** In the following code, why does only one `objectClass` value remain?

```java
attrs.put("objectClass", "top");
attrs.put("objectClass", "person");
attrs.put("objectClass", "inetOrgPerson");
```

**Exercise 5.** Two requests simultaneously check that `uid=chi` does not exist and then both create it. What error can occur on the second request? Is pre-checking enough to prevent race conditions?

**Exercise 6.** The application wants to create a `groupOfNames` group with no members yet. Can you omit `member` by default? What should be done if business rules require an empty group?

**Exercise 7.** Why shouldn't you call `rebind` to avoid exceptions when a DN already exists?

**Exercise 8.** The client receives `CommunicationException` while adding a user, yet the server might have succeeded before the network dropped. What is the right handling approach instead of immediately retrying?

**Exercise 9.** In a user entry, `mail` has two values. Should you call `attrs.put("mail", value)` twice or use one `BasicAttribute("mail")` and `add` two values?

**Exercise 10.** A user has `uid = "chi,qa"`. Why must you not concatenate `"uid=" + uid + ",ou=People"` directly? Which API should be used?

**Exercise 11.** An entry already exists, and the application only wants to change the phone number. Should you use `bind`, `modifyAttributes`, or `rename`?

**Exercise 12.** `ldapTemplate.bind(dn, null, attrs)` finished running, but reading from LDAP B does not show the entry; the write went to LDAP A. Can you conclude the creation operation failed?

### Suggested Answers

1. `obj = null`; provide non-null `attrs`. This is an **entry creation** operation, not user authentication.
2. The example lists `top`, `person`, `organizationalPerson`, `inetOrgPerson` with `cn`, `sn`, and `uid` for the RDN. `person` requires `cn` and `sn` under the standard schema.
3. Pass the **relative DN** `uid=chi,ou=People` because the suffix is configured in `ContextSource.base`.
4. `Attributes.put(String,Object)` **sets/replaces the attribute** with that ID rather than appending individual values. Use `BasicAttribute("objectClass")` and call `add(...)`.
5. `NameAlreadyBoundException` or the corresponding duplicate-DN result code. Pre-lookup does not prevent race conditions.
6. `groupOfNames` marks `member` as MUST in the standard schema. Choose an appropriate group type/schema or another initialization workflow per server policy.
7. `rebind` has entry-replacement semantics and can unintentionally overwrite data; conflicts must be handled explicitly.
8. Reconcile the DN and payload against a source with appropriate consistency, record the status, and apply controlled/idempotent retry logic.
9. Use a single `BasicAttribute("mail")` and `add` the values. Calling `put` multiple times overwrites the previous value.
10. Commas act as RDN separators; use `LdapNameBuilder` to escape according to DN syntax.
11. Use `modifyAttributes` on the existing entry; `rename` is only for when the DN changes.
12. **No.** Replica B may not have received replication yet. Check the write source and replication lag.

## 18. Key Takeaways

- **`LdapTemplate.bind(dn, null, attributes)` creates a new LDAP entry**, distinct from an *LDAP bind request* for authentication.
- **The DN must be unique, the parent must exist, the RDN must be valid**, and the attributes must satisfy the schema/objectClass.
- Use **`BasicAttributes(true)`** for the attribute set; use **`BasicAttribute.add(...)`** to build multi-valued attributes such as `objectClass` or `member`.
- When `ContextSource.base` is set, **the DN passed to the template is usually relative**. Use `LdapNameBuilder` to escape RDN values.
- **`bind` is not update/upsert**; use `modifyAttributes` to edit entries, `rename` to change DNs, and weigh the risks of `rebind` carefully.
- **Do not blindly retry Add operations after network errors**, because the server may have already created the entry. Handle duplicate DNs, schema/ACL issues, and uncertain states according to business logic.
- Test both **local payloads** and **real servers**; use TLS, least-privilege write permissions, and avoid exposing credentials or sensitive data.

### References

- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `bind`, `rebind`, `lookup`, and `modifyAttributes` overloads.
- [Spring LDAP — Basic Operations](https://docs.spring.io/spring-ldap/reference/basic-operations.html): adding entries with `Attributes`, modifying/deleting entries, and DNs.
- [Spring LDAP — Simplifying Attribute Access with DirContextAdapter](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html): binding with adapters, mapping attributes, and updates.
- [Java SE — Attributes](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/Attributes.html): attribute set contract.
- [Java SE — BasicAttributes](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/BasicAttributes.html): using `put` and `ignoreCase`.
- [Java SE — BasicAttribute](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/BasicAttribute.html): adding values to multi-valued attributes.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): AddRequest, BindRequest, DNs, and result codes.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html): objectClass, MUST/MAY attributes, and naming.
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html): DN syntax and escaping.
- [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html): escaping filter data.
