# Distinguishing `ADD_ATTRIBUTE`, `REPLACE_ATTRIBUTE`, and `REMOVE_ATTRIBUTE`

## 1. Learning Objectives

In **Spring Data LDAP**, users, groups, and directory objects are stored as **entries** in an LDAP tree. Each entry has a **distinguished name (DN)**, `objectClass` values, and a set of **attributes** that must conform to the directory's schema. An attribute can hold **one or multiple values**, unlike how a scalar column in an SQL table is typically imagined.

When writing data with **Spring LDAP `LdapTemplate`** or JNDI, three constants on `javax.naming.directory.DirContext` determine the meaning of a change:

- `ADD_ATTRIBUTE`: adds an attribute or appends new values **without removing existing values**.
- `REPLACE_ATTRIBUTE`: **replaces the entire set of values** of the attribute with the sent values.
- `REMOVE_ATTRIBUTE`: removes the specified values, or **deletes the entire attribute** if no value is specified.

At the LDAP protocol level (RFC 4511), these three semantics correspond to `add`, `replace`, and `delete` operations **within a `ModifyRequest`**. `REMOVE_ATTRIBUTE` is not a `DeleteRequest` that deletes the entire entry.

After this lesson, you will be able to distinguish the effects of these three operations on single-valued and multi-valued attributes; write `ModificationItem[]` to update entries; understand duplicate-value, missing-value, schema, and ACL errors; safely update group memberships; compare direct attribute updates with `LdapRepository.save`; and test before/after states on a real LDAP server.

## 2. Sample Data and One Crucial Principle

Suppose Spring Boot connects to the directory:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

The directory has the structure:

```text
dc=example,dc=org                     <- ContextSource base DN
├── ou=people
│   ├── uid=linh
│   ├── uid=an
│   └── uid=minh
└── ou=groups
    └── cn=developers
```

User entry:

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
description: Technical staff
```

Group entry with **multiple `member` values**:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=example,dc=org
member: uid=an,ou=people,dc=example,dc=org
```

**Core warning:** if the group currently contains Linh and An and you use `REPLACE_ATTRIBUTE` with the value `uid=minh,...`, the server will remove both Linh's and An's memberships. The right operation to **only add Minh** is `ADD_ATTRIBUTE`.

The DNs passed to `LdapTemplate` in the examples are DNs **relative to the base**: `uid=linh,ou=people` or `cn=developers,ou=groups`. However, the value of `groupOfNames.member` is the **full DN** such as `uid=linh,ou=people,dc=example,dc=org`. Do not duplicate the base DN in `LdapTemplate` calls.

## 3. Semantics Comparison Table

Suppose an attribute `description` currently has two values `{A, B}`, the schema allows multi-valued entries, and there are no concurrent updates:

| Goal | JNDI operation | Sent value(s) | State after write |
| --- | --- | --- | --- |
| Add one value | `ADD_ATTRIBUTE` | `C` | `{A, B, C}` |
| Replace all with one value | `REPLACE_ATTRIBUTE` | `C` | `{C}` |
| Replace all with two values | `REPLACE_ATTRIBUTE` | `C, D` | `{C, D}` |
| Remove only B | `REMOVE_ATTRIBUTE` | `B` | `{A}` |
| Delete the entire attribute | `REMOVE_ATTRIBUTE` | No value | Attribute no longer exists |
| Replace with an empty set | `REPLACE_ATTRIBUTE` | No value | Attribute no longer exists |

If the attribute **does not yet exist**:

| Operation | Typical Outcome |
| --- | --- |
| `ADD_ATTRIBUTE` with valid value(s) | Creates the attribute and adds the value(s). |
| `REPLACE_ATTRIBUTE` with valid value(s) | Creates the attribute with the new value set. |
| `REMOVE_ATTRIBUTE` with one or more values | Server may return `noSuchAttribute`. |
| `REMOVE_ATTRIBUTE` with no value | Server may return `noSuchAttribute` because there is no attribute to delete. |

If the attribute already exists, **ADD with a duplicate value** is usually rejected with `attributeOrValueExists`. If **REMOVE is given a value not present**, the server usually returns `noSuchAttribute`. Whether two values are considered duplicates depends on the **attribute's matching rule in the schema**, not just Java's `String.equals`.

```text
Before: {A, B}
          |
          +-- ADD C ---------> {A, B, C}
          |
          +-- REPLACE C -----> {C}
          |
          +-- REMOVE B ------> {A}
          |
          +-- REMOVE all ----> attribute removed
```

The state "attribute does not exist" differs from "attribute contains an empty string". Depending on the schema, an empty string may be invalid, whereas a replace/delete request with an **empty value set** is an attribute-deletion request at the LDAP Modify level.

## 4. Essential Java Classes

JNDI provides the following foundational classes:

| API | Package | Responsibility |
| --- | --- | --- |
| `DirContext` | `javax.naming.directory` | Constants `ADD_ATTRIBUTE`, `REPLACE_ATTRIBUTE`, `REMOVE_ATTRIBUTE`, and `modifyAttributes`. |
| `ModificationItem` | `javax.naming.directory` | Describes one operation paired with an `Attribute`. |
| `Attribute` | `javax.naming.directory` | Attribute name and value set, potentially multi-valued. |
| `BasicAttribute` | `javax.naming.directory` | Common implementation used to build data for `ModificationItem`. |
| `LdapTemplate` | `org.springframework.ldap.core` | Executes operations against `ContextSource`, manages contexts, and translates exceptions. |
| `LdapNameBuilder` | `org.springframework.ldap.support` | Constructs DNs from RDNs, safely escaping special characters. |

An email update request using JNDI:

```java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

// ctx is a connected DirContext with an appropriate base.
ModificationItem[] changes = {
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("mail", "linh.new@example.org")
    )
};
ctx.modifyAttributes("uid=linh,ou=people", changes);
```

Equivalent using Spring LDAP:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

void updateMail(LdapTemplate template) {
    Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "linh")
        .build();

    ModificationItem item = new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("mail", "linh.new@example.org")
    );
    template.modifyAttributes(dn, new ModificationItem[] {item});
}
```

`new BasicAttribute(...)` only builds a Java object; it does not affect LDAP until `modifyAttributes(...)` is executed. The numeric values of the `DirContext` constants are JNDI API details, **not** byte-level LDAP operation codes; the provider is responsible for mapping them properly.

## 5. `ADD_ATTRIBUTE` — Adding Without Losing Old Values

### 5.1. Adding a new attribute

If Linh does not yet have a `telephoneNumber`:

```java
ModificationItem addPhone = new ModificationItem(
    DirContext.ADD_ATTRIBUTE,
    new BasicAttribute("telephoneNumber", "+84-28-5555-0101")
);
ldapTemplate.modifyAttributes(userDn, new ModificationItem[] {addPhone});
```

Once accepted by the server, the entry gains `telephoneNumber`. If the attribute already has values and **allows multiple values**, ADD appends rather than replacing them.

For an attribute defined as `SINGLE-VALUE`, adding a second value may be rejected. Read the LDAP server schema; do not infer the maximum value count solely from a `String` field type in an ODM entity.

### 5.2. Adding a `member` value to `groupOfNames`

Suppose the `developers` group currently has Linh and An; we need to add Minh without affecting the existing two members:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.support.LdapNameBuilder;

Name groupDn = LdapNameBuilder.newInstance("ou=groups")
    .add("cn", "developers")
    .build();

Name fullMemberDn = LdapNameBuilder.newInstance("dc=example,dc=org")
    .add("ou", "people")
    .add("uid", "minh")
    .build();

ModificationItem addMember = new ModificationItem(
    DirContext.ADD_ATTRIBUTE,
    new BasicAttribute("member", fullMemberDn.toString())
);
ldapTemplate.modifyAttributes(
    groupDn, new ModificationItem[] {addMember}
);
```

Expected result:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
member: uid=linh,ou=people,dc=example,dc=org
member: uid=an,ou=people,dc=example,dc=org
member: uid=minh,ou=people,dc=example,dc=org
```

If `member` already contains Minh, the server usually returns `attributeOrValueExists` (LDAP result code `20`); do not assume a repeated ADD is a successful no-op.

### 5.3. Possible errors with ADD

| Scenario | Possible Outcome |
| --- | --- |
| Value already exists | `attributeOrValueExists`. |
| Single-valued attribute receives a second ADD | Schema/constraint violation. |
| Attribute not permitted by object class | `objectClassViolation` or corresponding schema error. |
| Attribute name undefined | `undefinedAttributeType`. |
| Value violates syntax | `invalidAttributeSyntax`. |
| Bind account lacks modify permission | `insufficientAccessRights`. |
| Entry DN does not exist | `noSuchObject`. |

Exact errors can vary across servers/providers. Do not solve a schema error by "trying REPLACE instead of ADD" without understanding the business requirement; doing so can erase existing data.

## 6. `REPLACE_ATTRIBUTE` — Replacing the *Entire* Value Set

### 6.1. Changing email per business rule

```java
ModificationItem replaceMail = new ModificationItem(
    DirContext.REPLACE_ATTRIBUTE,
    new BasicAttribute("mail", "linh.new@example.org")
);
ldapTemplate.modifyAttributes(
    userDn, new ModificationItem[] {replaceMail}
);
```

The `mail` value set after the operation is replaced with `{"linh.new@example.org"}`. If two email values existed previously, **both are removed**. This example intends to retain one email by application rule; that **does not mean** every server's LDAP schema defines `mail` as single-valued.

When the attribute does not yet exist, `REPLACE_ATTRIBUTE` with a non-empty value set usually creates the new attribute (if schema permits).

### 6.2. Replacing with multiple values

```java
import javax.naming.directory.Attribute;
import javax.naming.directory.BasicAttribute;

Attribute descriptions = new BasicAttribute("description");
descriptions.add("Information verified");
descriptions.add("Engineering team lead");

ModificationItem replaceDescriptions = new ModificationItem(
    DirContext.REPLACE_ATTRIBUTE, descriptions
);
ldapTemplate.modifyAttributes(
    userDn, new ModificationItem[] {replaceDescriptions}
);
```

The old `description` set is replaced with **precisely the two values** in `descriptions`. Previous values not included in the request disappear.

### 6.3. Pitfall with the `member` attribute

The following snippet is **wrong** if the goal is to add Minh:

```java
// WARNING: replaces all members with a single person!
ModificationItem wrong = new ModificationItem(
    DirContext.REPLACE_ATTRIBUTE,
    new BasicAttribute(
        "member",
        "uid=minh,ou=people,dc=example,dc=org"
    )
);
ldapTemplate.modifyAttributes(groupDn, new ModificationItem[] {wrong});
```

Once accepted by the server, the group will contain **only Minh**. If the business rule is "add one specific DN", use `ADD_ATTRIBUTE`. If it is "remove one specific DN", use `REMOVE_ATTRIBUTE`.

In particular, never read all members into a Java list, append a new person, and `REPLACE_ATTRIBUTE` the entire list in a system where multiple clients edit concurrently: additions made by someone else in the meantime can be overwritten (*lost update*).

### 6.4. REPLACE with an empty value set

Under LDAP Modify, replacing an attribute with **no values** means **deleting the attribute**:

```java
ModificationItem clearDescription = new ModificationItem(
    DirContext.REPLACE_ATTRIBUTE,
    new BasicAttribute("description") // no value
);
ldapTemplate.modifyAttributes(
    userDn, new ModificationItem[] {clearDescription}
);
```

This is **not** a way to assign an empty string `""`. For required attributes like `cn` or `sn` on `person`, this request is normally rejected by the schema because it would leave the entry invalid.

## 7. `REMOVE_ATTRIBUTE` — Removing Specific Values or the Entire Attribute

### 7.1. Removing one specific value

The `developers` group currently has Linh, An, and Minh; we need to remove only Minh:

```java
ModificationItem removeMember = new ModificationItem(
    DirContext.REMOVE_ATTRIBUTE,
    new BasicAttribute(
        "member",
        "uid=minh,ou=people,dc=example,dc=org"
    )
);
ldapTemplate.modifyAttributes(
    groupDn, new ModificationItem[] {removeMember}
);
```

Only the value matching Minh's DN is removed; Linh's and An's values remain. Using `REMOVE_ATTRIBUTE` with a single value is the right choice for "revoking one person's membership".

### 7.2. Removing an entire attribute

```java
ModificationItem removeAllDescriptions = new ModificationItem(
    DirContext.REMOVE_ATTRIBUTE,
    new BasicAttribute("description") // no value
);
ldapTemplate.modifyAttributes(
    userDn, new ModificationItem[] {removeAllDescriptions}
);
```

Under LDAP Modify, **REMOVE without specifying a value** means **delete the entire attribute**. If the attribute does not exist, the server may report `noSuchAttribute`. If the attribute is required by the schema, deletion may also be rejected.

### 7.3. Removing a value that does not exist

If the group no longer contains Minh, a REMOVE request for Minh's DN is not guaranteed by the protocol to be a no-op. The server usually reports `noSuchAttribute` (result code `16`).

To implement "ensure this person is not in the group", the service can:

1. Read/check current membership.
2. If absent, consider the business state already satisfied.
3. If present, send REMOVE for the exact DN.
4. If the connection drops after the request, re-read state before retrying.

**Read-before-write does not provide isolation**: another request can modify the group right after the read step. In multi-client systems, analyze race conditions and write permissions.

### 7.4. Caution with the last value of a group

Under the `groupOfNames` schema, the `member` attribute is required. If you attempt to remove the **last member**, leaving the entry with no `member`, the server may return `objectClassViolation`. Some group types or custom schemas allow empty groups, but this must not be assumed for every LDAP directory.

## 8. Choosing the Right Operation for the Business Requirement

| Need | Suitable Operation | Reason |
| --- | --- | --- |
| Add a phone number, keeping old ones (if multi-valued) | `ADD_ATTRIBUTE` | Leaves existing values untouched. |
| Replace the entire set of phone numbers | `REPLACE_ATTRIBUTE` | Sets the exact new value set. |
| Remove one specific phone number | `REMOVE_ATTRIBUTE` + value | Keeps other numbers. |
| Add a user to a group | `ADD_ATTRIBUTE` + user DN | Preserves existing members. |
| Remove a user from a group | `REMOVE_ATTRIBUTE` + user DN | Removes only the target membership. |
| Reset all members to an authoritative list | `REPLACE_ATTRIBUTE` + DNs | Intentionally replaces all; requires concurrency control. |
| Remove an optional attribute | `REMOVE_ATTRIBUTE` with no value | Deletes the entire attribute. |
| Remove an attribute via empty replace | `REPLACE_ATTRIBUTE` with no value | Also deletes the attribute under LDAP Modify. |
| Delete an entire user/entry | `LdapTemplate.unbind` or repository delete | Do not use `REMOVE_ATTRIBUTE`. |

**Design rule:** when the requirement only changes **one value within a multi-valued set**, use ADD/REMOVE with that exact value instead of replacing the entire set.

## 9. Implementing a Spring LDAP Service

Here is an example suitable for a Spring Boot project using Java 17 and `spring-boot-starter-data-ldap`. `ContextSource` is configured with base `dc=example,dc=org`:

```java
package com.example.directory;

import java.util.Objects;
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryAttributeService {
    private final LdapTemplate ldapTemplate;

    public DirectoryAttributeService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    private Name userDn(String uid) {
        return LdapNameBuilder.newInstance("ou=people")
            .add("uid", Objects.requireNonNull(uid))
            .build();
    }

    private Name groupDn(String cn) {
        return LdapNameBuilder.newInstance("ou=groups")
            .add("cn", Objects.requireNonNull(cn))
            .build();
    }

    private Name fullUserDn(String uid) {
        return LdapNameBuilder.newInstance("dc=example,dc=org")
            .add("ou", "people")
            .add("uid", Objects.requireNonNull(uid))
            .build();
    }

    public void addPhone(String uid, String phone) {
        modify(userDn(uid), DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("telephoneNumber", phone));
    }

    public void replaceMail(String uid, String email) {
        modify(userDn(uid), DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", email));
    }

    public void removePhone(String uid, String phone) {
        modify(userDn(uid), DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("telephoneNumber", phone));
    }

    public void removeAllDescriptions(String uid) {
        modify(userDn(uid), DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("description"));
    }

    public void addGroupMember(String group, String uid) {
        modify(groupDn(group), DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("member", fullUserDn(uid).toString()));
    }

    public void removeGroupMember(String group, String uid) {
        modify(groupDn(group), DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("member", fullUserDn(uid).toString()));
    }

    private void modify(Name dn, int operation, Attribute values) {
        ModificationItem item = new ModificationItem(operation, values);
        ldapTemplate.modifyAttributes(dn, new ModificationItem[] {item});
    }
}
```

Notes:

- Service methods choose **fixed operation codes per business action**, never accepting arbitrary attribute names or operation codes from HTTP clients.
- `userDn` and `groupDn` are DNs relative to `ContextSource`'s base. `fullUserDn` is used solely as a **`member` attribute value** in this example.
- `Objects.requireNonNull` only guards against null; it **does not** replace validation of length, format, UID naming, email/phone syntax, or caller authorization.
- These operations only modify **existing** entries; they do not create new users or groups. If a DN does not exist, handle the error rather than auto-creating the entry.
- In production, use LDAPS/StartTLS with certificate validation, a least-privilege bind account, and avoid logging secrets or sensitive values.

### 9.1. Combining multiple changes in one `ModifyRequest`

To replace an email and add a phone number in a single LDAP request for one user:

```java
ModificationItem[] changes = {
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("mail", "linh.new@example.org")
    ),
    new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("telephoneNumber", "+84-28-5555-0101")
    )
};
ldapTemplate.modifyAttributes(userDn, changes);
```

**Under RFC 4511, modifications within a single LDAP `ModifyRequest` are applied in order and as an atomic operation on that entry.** If one modification is rejected by the server, the entire request must fail; partially applying half of the list is not permitted.

Conversely, **two separate `modifyAttributes(...)` calls** do not form an ACID transaction across requests; the first operation may already be committed before the second fails. JDBC `@Transactional` does not roll back LDAP either.

### 9.2. Modification order matters

For the same attribute, the order of `ADD`, `REMOVE`, and `REPLACE` within one request can affect the outcome or whether the server accepts it. When you clearly want to replace the entire set, `REPLACE_ATTRIBUTE` usually expresses intent better than a remove/add combination. However, when only adding/removing one member, **do not** use REPLACE in place of ADD/REMOVE.

## 10. Comparison with ODM and LDAP Repositories

Spring Data LDAP provides ODM:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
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

    public DirectoryPerson() {}
    // Add getters/setters in a real project.
}
```

Repository:

```java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
    Optional<DirectoryPerson> findByUid(String uid);
}
```

Calling `repository.findByUid("linh")`, updating `email`, and calling `repository.save(person)` fits **entity** CRUD. However, do not assume a `save` call on an entity containing a member list will automatically know to send only `ADD_ATTRIBUTE` for one DN without affecting other values. Understand the mapping and how the framework processes changes.

| `LdapRepository.save(entity)` | `LdapTemplate.modifyAttributes(dn, changes)` |
| --- | --- |
| Works with ODM-mapped Java objects. | Works directly with one or more `ModificationItem` entries. |
| Less code for user CRUD or simple metadata. | Exact control over modification type and affected values. |
| Identified via `@Id Name` and `@DnAttribute`. | Explicitly specifies target DN, typically via `LdapNameBuilder`. |
| Requires careful handling of multi-valued field mappings. | Well-suited for ADD/REMOVE of one value in a multi-valued attribute. |
| Does not create an ACID transaction across multiple entries. | A single `ModifyRequest` is atomic on the target entry, not across other requests. |

Spring LDAP also provides `DirContextOperations` for working with entries and tracking changes:

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

void updateEmail(LdapTemplate template, Name dn, String newMail) {
    DirContextOperations entry = template.lookupContext(dn);
    entry.setAttributeValue("mail", newMail);
    template.modifyAttributes(entry);
}
```

`DirContextOperations` is not raw `javax.naming.directory.DirContext`; it is a Spring abstraction for accessing attributes and recording modifications. When the requirement is strictly "add/remove only one value" in a group or multi-valued attribute, explicit `ModificationItem[]` is usually easier to control.

## 11. Server Errors, Exception Handling, and Retries

| Case | Common LDAP Result Code | Cause / Resolution |
| --- | --- | --- |
| `ADD` duplicate value | `20 — attributeOrValueExists` | Check data; do not retry indefinitely. |
| `REMOVE` non-existent value | `16 — noSuchAttribute` | Check current state and business intent. |
| Delete required `cn`/`sn` | `65 — objectClassViolation` | Schema requires the attribute; cannot be removed arbitrarily. |
| Undefined attribute | `17 — undefinedAttributeType` | Verify attribute name and schema. |
| Invalid value syntax | `21 — invalidAttributeSyntax` | Verify formatting per server expectations. |
| Constraint violation | `19 — constraintViolation` | Check single-valued rules, matching rules, and constraints. |
| Bind account lacks modify permission | `50 — insufficientAccessRights` | Check ACLs on the right account; do not over-privilege. |
| DN does not exist | `32 — noSuchObject` | Verify base DN, RDN, and whether the entry was created. |
| Connection lost during modify | May have no result code | Verify whether the server applied the change before retrying. |

JNDI may throw exceptions such as `javax.naming.directory.AttributeInUseException`, `javax.naming.directory.NoSuchAttributeException`, or `javax.naming.directory.SchemaViolationException`. `LdapTemplate` translates checked `javax.naming.NamingException` into runtime exceptions in the `org.springframework.ldap` hierarchy. Therefore, when catching Spring LDAP errors, pay attention to the **package** and `cause` chain, not just the simple class name.

Example:

```java
try {
    ldapTemplate.modifyAttributes(dn, changes);
} catch (org.springframework.ldap.NoPermissionException ex) {
    // Access permission error, not user-not-found.
    throw ex;
} catch (org.springframework.ldap.CommunicationException ex) {
    // The server may have already executed the operation before the response was lost.
    throw ex;
} catch (org.springframework.ldap.NamingException ex) {
    // Preserve cause to investigate schema/value errors.
    throw ex;
}
```

### Retries and idempotency

`ADD_ATTRIBUTE`/`REMOVE_ATTRIBUTE` are not necessarily idempotent in terms of response:

- A second ADD may report duplicate even when the first attempt actually succeeded.
- A second REMOVE may report missing value after the first attempt already removed it.
- REPLACE with the same value set may yield the same final state, yet it is **unsafe under concurrent updates** if it overwrites someone else's newer change.

When a network or TLS failure occurs right after `modifyAttributes`, do not conclude the request definitely failed. Re-check the LDAP state with appropriate read permissions; use bounded retries and reconcile against the **desired business state** rather than blindly repeating the same operation.

## 12. Concurrency, Atomicity, and Data Integrity

### 12.1. One `ModifyRequest` vs. multiple modify calls

```text
modifyAttributes(userDn, [
    REPLACE mail,
    ADD telephoneNumber
])
        |
        +-- single LDAP ModifyRequest: atomic on that entry

modifyAttributes(userDn, [REPLACE mail]);  // request 1
modifyAttributes(groupDn, [ADD member]);   // request 2
        |
        +-- NO default atomicity/rollback across two requests
```

Even when two `ModificationItem` operations share the same request, do not assume that transaction spans SQL or HTTP calls. Workflows that update a user and then update a group may need compensation or recovery mechanisms if one step succeeds and the other fails.

### 12.2. Lost-update risk of `REPLACE_ATTRIBUTE`

```text
Initially: member = {Linh, An}

A reads {Linh, An}, intending to remove An
B ADDs member Minh         -> {Linh, An, Minh}
A REPLACEs with {Linh}     -> {Linh}

Minh is lost even though A's request only intended to remove An.
```

To remove only An, A should send `REMOVE_ATTRIBUTE(member, DN_An)`. This avoids overwriting the whole set from a stale read, though you must still account for permissions, schema, other requests, and post-error state.

When conditional updates like "write only if no one modified since read" are needed, evaluate LDAP controls or check/serialization mechanisms supported by the **specific server**. `ModificationItem[]` does not inherently provide SQL-transaction isolation levels.

## 13. Testing Against a Real Directory

Unit tests can verify that a service sends the expected `ModificationItem[]`. To prove the server actually adds/removes/replaces values, write integration tests against a test LDAP server with base `dc=example,dc=org`, branch `ou=people`, and the `inetOrgPerson` schema. Never run these modify/delete exercises against a production directory.

### Test matrix

| Data Before | Operation | Expected After |
| --- | --- | --- |
| No `description` | ADD A | `{A}` |
| `description={A}` | ADD B | `{A,B}` |
| `description={A,B}` | ADD A | Duplicate error; state remains `{A,B}` |
| `description={A,B}` | REPLACE C | `{C}` |
| `description={A,B}` | REMOVE B | `{A}` |
| `description={A}` | REMOVE with no value | Attribute removed |
| `description={A}` | REPLACE with no value | Attribute removed |
| `description={A}` | REMOVE B | Server reports missing value |
| `member={Linh,An}` | ADD Minh | Contains Linh, An, and Minh |
| `member={Linh,An,Minh}` | REMOVE An | Contains Linh and Minh |
| `member={Linh,An}` | REPLACE Minh | Contains only Minh |
| Valid `person` entry | REMOVE `sn` | Rejected by schema |
| Valid entry | One `ModifyRequest` with REPLACE mail and ADD duplicate value | Entire request fails; mail is not modified |

### Integration test example (JUnit 5)

The code below assumes a connection to a configured test directory where `ou=people` exists. The test creates a random UID, verifies ADD/REMOVE/REPLACE, and cleans up the entry.

```java
package com.example.directory;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import javax.naming.Name;
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

@SpringBootTest
class AttributeModificationIT {
    @Autowired private LdapTemplate ldap;

    @Test
    void addReplaceRemoveDescriptions() {
        String uid = "lab" + UUID.randomUUID().toString()
            .replace("-", "").substring(0, 10);
        Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid).build();

        Attributes attrs = new BasicAttributes(true);
        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attrs.put(classes);
        attrs.put("uid", uid);
        attrs.put("cn", "Test " + uid);
        attrs.put("sn", "Test");

        boolean created = false;
        try {
            ldap.bind(dn, null, attrs);
            created = true;

            apply(dn, DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("description", "A"));
            apply(dn, DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("description", "B"));
            assertThat(descriptions(dn))
                .containsExactlyInAnyOrder("A", "B");

            apply(dn, DirContext.REMOVE_ATTRIBUTE,
                new BasicAttribute("description", "B"));
            assertThat(descriptions(dn)).containsExactly("A");

            apply(dn, DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("description", "C"));
            assertThat(descriptions(dn)).containsExactly("C");

            apply(dn, DirContext.REMOVE_ATTRIBUTE,
                new BasicAttribute("description"));
            assertThat(descriptions(dn)).isEmpty();
        } finally {
            if (created) {
                ldap.unbind(dn);
            }
        }
    }

    private void apply(Name dn, int operation, Attribute value) {
        ldap.modifyAttributes(dn, new ModificationItem[] {
            new ModificationItem(operation, value)
        });
    }

    private List<String> descriptions(Name dn) {
        return ldap.lookup(dn,
            (AttributesMapper<List<String>>) attrs -> {
                List<String> result = new ArrayList<>();
                Attribute attr = attrs.get("description");
                if (attr == null) return result;

                NamingEnumeration<?> values = attr.getAll();
                try {
                    while (values.hasMore()) {
                        result.add((String) values.next());
                    }
                } finally {
                    values.close();
                }
                return result;
            });
    }
}
```

When running the test, you need a bind account with CRUD permissions, the right OU, and matching schema. If the LDAP server loses connection during cleanup, the test entry may remain: check and clean it up manually in the test directory. This snippet is illustrative documentation and was not compiled/executed during authoring.

### Cross-checking with `ldapsearch`

```bash
ldapsearch -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=test-reader,dc=example,dc=org" -W \
  -b "uid=linh,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" description mail telephoneNumber
```

`ldapsearch -b` here takes the **full** DN, whereas `LdapTemplate` in the examples takes a relative DN when `ContextSource` has `base=dc=example,dc=org`. Do not duplicate the base when debugging `NameNotFoundException`.

## 14. Input Safety and Write Security

An API allowing clients to pass arbitrary LDAP attribute names and `ADD`/`REPLACE`/`REMOVE` codes is risky: clients could attempt to alter `objectClass`, sensitive group memberships, or unauthorized attributes. Instead, design endpoints around approved business operations:

```text
PATCH  /users/{uid}/mail               -> REPLACE mail
POST   /users/{uid}/phone-numbers      -> ADD one telephoneNumber
DELETE /users/{uid}/phone-numbers/...  -> REMOVE one telephoneNumber
POST   /groups/{group}/members         -> ADD one DN to member
DELETE /groups/{group}/members/{uid}   -> REMOVE one DN from member
```

All endpoints require authentication, authorization, validation, and data size limits. For DNs, use `LdapNameBuilder` to escape RDNs from input; for search queries, use `LdapQueryBuilder` to escape **LDAP filters**. The two escaping rule sets are not the same.

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

var findUid = query()
    .base("ou=people")
    .where("uid").is(userInput);
```

Never build filters using `"(uid=" + userInput + ")"`. Never write secrets, sensitive full DNs, or personal attribute values to uncontrolled logs. Use LDAPS/StartTLS, verify certificates, and use a bind account with minimum permissions on the target OU and attributes.

### Checklist before performing write operations

- [ ] Verified the exact entry DN and base DN.
- [ ] Checked the schema to know whether the attribute is single-valued or multi-valued.
- [ ] If only adding one value, chose `ADD_ATTRIBUTE`.
- [ ] If only removing one value, chose `REMOVE_ATTRIBUTE` with that exact value.
- [ ] If choosing `REPLACE_ATTRIBUTE`, accepted that **all old values** are replaced.
- [ ] If using REMOVE/REPLACE with no value, understood it can delete the **entire attribute**.
- [ ] Did not remove attributes required by `objectClass`.
- [ ] Handled duplicate-value, missing-value, ACL, schema, and connection-loss errors.
- [ ] Established a post-error/concurrency verification strategy and integration tests against a dedicated directory.

## 15. Practice Exercises

1. Given `description={A,B,C}`. Write `ModificationItem` instances to (a) add D, (b) remove B, (c) replace all with `{X,Y}`, and (d) delete the attribute. Predict the state after each operation.
2. A group currently contains Linh and An. Minh wants to join, but the code uses `REPLACE_ATTRIBUTE(member, DN_Minh)`. Describe the business bug and write the correct call.
3. Explain the difference between `REMOVE_ATTRIBUTE(member, DN_Linh)` and `REMOVE_ATTRIBUTE(new BasicAttribute("member"))`.
4. Why does `REPLACE_ATTRIBUTE` with `new BasicAttribute("description")` not mean "set description to an empty string"?
5. Simulate calling ADD twice for the same phone number, observe the actual exception from the LDAP server, and outline the retry strategy.
6. Place two modifications inside the same `ModifyRequest`: REPLACE `mail` and ADD an already-duplicate value. Verify the request fails atomically without partially updating `mail`.
7. Use ODM/`LdapRepository` to update `mail`, then use `LdapTemplate` to add only one `telephoneNumber` value. Compare the level of operational control.
8. Illustrate a lost update when A uses REPLACE on all of `member` while B adds a membership with ADD while A is processing.

## 16. References

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511): `Modify Operation`, add/delete/replace, and single-request atomicity.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): attributes, schema, single/multi-valued, and `objectClass`.
- [Java SE 17 — DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html): the three attribute modification constants and `modifyAttributes`.
- [Java SE 17 — ModificationItem](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/ModificationItem.html): representing a single modification.
- [Java SE 17 — BasicAttribute](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/BasicAttribute.html): constructing attribute values.
- [Spring LDAP — Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `DirContextOperations`, DN handling, and exceptions.
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/): ODM, `LdapRepository`, and CRUD.
- [RFC 4514 — DN String Representation](https://www.rfc-editor.org/rfc/rfc4514) and [RFC 4515 — LDAP Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515): distinguishing DN and filter escaping.
