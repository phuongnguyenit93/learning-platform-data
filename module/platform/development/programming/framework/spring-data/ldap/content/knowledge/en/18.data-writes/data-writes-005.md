# Adding or Removing a Single Value in a Multi-Valued Attribute

## Learning Objectives

After this lesson, you will be able to:

1. Explain the meaning of a **multi-valued LDAP attribute** and distinguish it from an ordered list in Java.
2. Distinguish **ADD a single value**, **DELETE a single value**, and **REPLACE the entire attribute** in an LDAP Modify Operation.
3. Use `LdapTemplate.modifyAttributes(...)` with `javax.naming.directory.ModificationItem` and `BasicAttribute` to add or remove **exactly one value** without overwriting other values.
4. Understand the impact of **schema**, `objectClass`, matching rules, and ACLs on write operations, especially `groupOfNames.member`.
5. Use the right **DN of the entry being modified** and **full DN value of the member**; avoid confusing DN escaping with LDAP filter escaping.
6. Design operations that can be safely retried after timeouts, handle duplicate/missing values, and prevent lost updates when multiple actors modify concurrently.
7. Test successes, errors, preservation of unrelated values, and write permissions against a test directory.

This lesson belongs to the **Data Writes** chapter in the `SPRING_DATA_LDAP` module. The module covers accessing an LDAP directory via Spring Data LDAP repositories and mapping hierarchical entries to Java objects; the data-writes section requires understanding DNs, `objectClass`, schemas, `LdapTemplate`, CRUD, safe LDAP filters, connection security, and directory testing.

## 1. What Is a Multi-Valued LDAP Attribute?

An LDAP entry consists of a **DN**, one or more `objectClass` values, and **attributes**. Each attribute has a type (attribute description) and a set of values conforming to the schema.

For example, a `developers` group containing two members:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an.nguyen,ou=people,dc=example,dc=org
member: uid=lan.tran,ou=people,dc=example,dc=org
```

Here `member` is **one attribute with two values**, not two independent attributes named `member`. Each value is the DN of a member entry.

Similarly, a user entry may hold multiple phone numbers or email addresses if the schema and business policy allow:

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
mail: an.nguyen@team.example.org
telephoneNumber: +84 28 5555 0101
telephoneNumber: +84 28 5555 0102
```

### 1.1. Do not treat a multi-valued attribute as an ordered array

In the LDAP model, the values of an attribute are normally treated as an **unordered set without business ordering semantics**. When reading via JNDI/ODM:

- The order in which values are returned **must not be assumed stable**.
- Two reads of the same entry may return values in different orders.
- Uniqueness is governed by the **LDAP equality matching rule**, not necessarily Java's `String.equals(...)`.
- An ADD of an already-existing value may be rejected by the server; do not assume it will create a duplicate third item.
- Attributes marked **SINGLE-VALUE** in the schema cannot arbitrarily accept a second value.

| Example Attribute | Data | Notes |
| --- | --- | --- |
| `groupOfNames.member` | Multiple member DNs | Must have at least one value under the `groupOfNames` schema |
| `groupOfUniqueNames.uniqueMember` | Name and Optional UID syntax values | Different syntax from `member`; do not arbitrarily treat as plain DNs |
| `posixGroup.memberUid` | Multiple POSIX login names | Values are usernames, **not full DNs** |
| `mail` | Can hold multiple emails if schema and policy allow | Do not infer uniqueness or priority order |
| `telephoneNumber` | Can hold multiple phone numbers | Must follow LDAP syntax/matching rules |
| `objectClass` | Multiple object class names | Do not add/remove arbitrarily because it affects schema and allowed attributes |

**Lesson goal:** modify **one value** of an attribute—such as adding a user to a group—while **preserving all unrelated values**.

## 2. ADD, DELETE, and REPLACE at the LDAP Protocol Layer

LDAPv3 defines the **Modify Operation** in RFC 4511. A Modify request consists of the target entry's DN and a **list of modifications** on that entry's attributes.

The three modification types have distinct semantics:

| LDAP Operation | Meaning | Example with `member` |
| --- | --- | --- |
| `add` | Adds the listed values to the attribute | Adds Minh's DN to the group |
| `delete` with values | Deletes **only the listed values** | Removes An's DN, keeping Lan and Minh |
| `delete` without values | Deletes the **entire attribute** | Drops all `member` values; may violate schema |
| `replace` | Replaces current values with a new set | Rewrites all `member` values from input |
| `replace` without values | Removes the attribute | May be rejected if the attribute is required |

### 2.1. A before-and-after example

Initial state:

```text
member:
  - uid=an.nguyen,ou=people,dc=example,dc=org
  - uid=lan.tran,ou=people,dc=example,dc=org
```

After **ADD** of one value `uid=minh.le,...`:

```text
member:
  - uid=an.nguyen,ou=people,dc=example,dc=org
  - uid=lan.tran,ou=people,dc=example,dc=org
  - uid=minh.le,ou=people,dc=example,dc=org
```

After **DELETE specifying the value** `uid=an.nguyen,...`:

```text
member:
  - uid=lan.tran,ou=people,dc=example,dc=org
  - uid=minh.le,ou=people,dc=example,dc=org
```

If instead of deleting An's value, the client sends **REPLACE** with a list containing only Minh, then Lan would also be dropped from the group:

```text
member:
  - uid=minh.le,ou=people,dc=example,dc=org
```

This is a dangerous bug when multiple applications manage groups or multi-valued fields concurrently.

### 2.2. What does a `ModifyRequest` process in order?

```mermaid
flowchart TD
    A["Current entry: member = {An, Lan}"] --> B["ModifyRequest for group"]
    B --> C["ADD member = Minh"]
    C --> D["DELETE member = An"]
    D --> E{"Schema / ACL / matching rules all valid?"}
    E -->|Yes| F["Commit on single entry: member = {Lan, Minh}"]
    E -->|No| G["Request fails; no partial commit"]
```

Modifications within a single **`ModifyRequest` on one entry** are processed in order and are **atomic** under the LDAP protocol. Therefore, combining ADD and DELETE in the same request can be appropriate when swapping one value without touching other members.

**Do not extrapolate this atomicity into a system-wide transaction.** Modifying two groups, renaming a user's DN, and updating an external database do not automatically become a single ACID transaction.

## 3. Mapping LDAP Modify to JNDI and Spring LDAP

Java JNDI provides:

- `javax.naming.directory.DirContext.ADD_ATTRIBUTE`.
- `javax.naming.directory.DirContext.REMOVE_ATTRIBUTE`.
- `javax.naming.directory.DirContext.REPLACE_ATTRIBUTE`.
- `javax.naming.directory.ModificationItem`.
- `javax.naming.directory.BasicAttribute`.

Spring LDAP provides `LdapTemplate.modifyAttributes(...)` to apply those modification descriptors against the directory without manually opening/closing a `DirContext`.

| LDAP Operation | JNDI Constant | Representation in Spring LDAP |
| --- | --- | --- |
| Add a value | `DirContext.ADD_ATTRIBUTE` | `new ModificationItem(..., new BasicAttribute("member", userDn))` |
| Delete a value | `DirContext.REMOVE_ATTRIBUTE` | `new ModificationItem(..., new BasicAttribute("member", userDn))` |
| Replace values | `DirContext.REPLACE_ATTRIBUTE` | `new ModificationItem(..., attrWithAllNewValues)` |

**The decisive part is the value inside `BasicAttribute`.** To remove one member, pass `BasicAttribute("member", fullMemberDn)` containing **the exact value to remove**. If REMOVE is sent with a value-less attribute, it means **delete the entire attribute**.

### 3.1. Why use `LdapTemplate` instead of calling `DirContext` directly?

`LdapTemplate` helps by:

- Acquiring a context through `ContextSource` configured with URL, base DN, and bind credentials.
- Managing closing/returning the context to the underlying pool/source.
- Translating directory/JNDI errors into Spring LDAP exceptions.
- Applying operations against a relative DN based on the source configuration.

Even so, `LdapTemplate` **does not bypass server write permissions**, does not define schemas, and does not turn multiple `ModifyRequest` calls into a global transaction.

## 4. Java Example: Adding One Specific Member to `groupOfNames`

Suppose Spring Boot is configured as:

```yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "uid=group-writer,ou=service,dc=example,dc=org"
    password: "${LDAP_GROUP_WRITER_PASSWORD}"
```

The `group-writer` account in this example is only permitted to modify memberships in specific managed groups; there is no reason to grant write access to every entry in the directory.

Inside the code, distinguish two kinds of DNs:

```text
Entry DN to modify (relative to ContextSource base):
  cn=developers,ou=groups

Value to add to member (user's full DN):
  uid=minh.le,ou=people,dc=example,dc=org
```

### 4.1. Service class using `ModificationItem`

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public final class GroupMembershipWriter {

    private final LdapTemplate ldapTemplate;

    public GroupMembershipWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void addMember(
            Name groupRelativeDn,
            Name userFullDn) {

        requireDn(groupRelativeDn, "groupRelativeDn");
        requireDn(userFullDn, "userFullDn");

        ModificationItem addOne = new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute(
                "member", userFullDn.toString()
            )
        );

        ldapTemplate.modifyAttributes(
            groupRelativeDn,
            new ModificationItem[] {addOne}
        );
    }

    public void removeMember(
            Name groupRelativeDn,
            Name userFullDn) {

        requireDn(groupRelativeDn, "groupRelativeDn");
        requireDn(userFullDn, "userFullDn");

        ModificationItem removeOne = new ModificationItem(
            DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute(
                "member", userFullDn.toString()
            )
        );

        ldapTemplate.modifyAttributes(
            groupRelativeDn,
            new ModificationItem[] {removeOne}
        );
    }

    private static void requireDn(Name dn, String field) {
        if (dn == null || dn.size() == 0) {
            throw new IllegalArgumentException(field + " is required");
        }
    }
}
```

Key points:

1. `groupRelativeDn` points to the **group entry to modify**. With base `dc=example,dc=org`, it is `cn=developers,ou=groups`.
2. `userFullDn` is the **`member` value** and contains the full DN `uid=...,ou=people,dc=example,dc=org`.
3. `new BasicAttribute("member", userFullDn.toString())` targets **one specific value**, not the entire member set.
4. `ADD_ATTRIBUTE` is used for adding; `REMOVE_ATTRIBUTE` is used for removing.
5. `LdapTemplate.modifyAttributes(...)` sends the request via the configured context; the LDAP server validates schema, permissions, and duplicate/missing values.
6. This example **does not yet implement idempotency** if adding an already-present value or removing one no longer in the group. That design extension is covered in Section 8.

### 4.2. Building DNs with `LdapNameBuilder`

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name groupRelativeDn = LdapNameBuilder
    .newInstance("ou=groups")
    .add("cn", "developers")
    .build();

Name userFullDn = LdapNameBuilder
    .newInstance("dc=example,dc=org")
    .add("ou", "people")
    .add("uid", "minh.le")
    .build();

// In a class where GroupMembershipWriter is injected:
groupMembershipWriter.addMember(groupRelativeDn, userFullDn);
```

The final line illustrates calling the method where `groupMembershipWriter` is already declared. Do not place standalone statements outside a class/method in an actual Java file.

**Why use a builder?** DNs are built from structured RDNs. If a username contains a comma or plus sign, `LdapNameBuilder.add(type, value)` encodes the value per DN syntax, which is safer than manual string concatenation:

```java
// AVOID:
String userDn = "uid=" + input + ",ou=people,dc=example,dc=org";
```

**Do not assume the username is always the RDN value.** If a user is named with `cn=...` or resides in another OU, **look up the actual DN** first before writing it into `member`. Never allow a client to supply arbitrary full DNs outside the authorized scope.

## 5. Removing One Value vs. Removing the Entire Attribute

Suppose the `developers` group has:

```ldif
member: uid=an.nguyen,ou=people,dc=example,dc=org
member: uid=lan.tran,ou=people,dc=example,dc=org
member: uid=minh.le,ou=people,dc=example,dc=org
```

The goal is to **remove only An from the group**. The right JNDI operation is:

```java
ModificationItem deleteAn = new ModificationItem(
    DirContext.REMOVE_ATTRIBUTE,
    new BasicAttribute(
        "member",
        "uid=an.nguyen,ou=people,dc=example,dc=org"
    )
);
```

After the operation, Lan's and Minh's `member` values must remain intact.

### 5.1. Anti-example: REMOVE without a value

```java
// DANGEROUS: attribute carries no specific value to remove.
ModificationItem removeAllMembers = new ModificationItem(
    DirContext.REMOVE_ATTRIBUTE,
    new BasicAttribute("member")
);
```

This request is interpreted as **deleting the entire `member` attribute**, not removing the single DN you intended. With `groupOfNames`, `member` is required; a schema-compliant server will reject leaving the group without `member`.

Do not rely on server rejection to protect every multi-valued attribute: for example, `telephoneNumber` may be optional and deleting the whole attribute could succeed, wiping out multiple phone numbers.

### 5.2. Anti-example: REPLACE with a stale snapshot

```java
// DANGEROUS if you only want to remove one user:
ModificationItem replaceEveryone = new ModificationItem(
    DirContext.REPLACE_ATTRIBUTE,
    new BasicAttribute(
        "member", "uid=lan.tran,ou=people,dc=example,dc=org"
    )
);
```

Suppose an admin just added Minh while the application read the group and constructed the REPLACE command. The REPLACE command above would also drop Minh, even though the business action only intended to remove An.

**Rule:** When you only want to add/remove **one value**, use **ADD/REMOVE for that exact value**; only use REPLACE on the whole attribute when the business requirement genuinely intends to replace the **entire set** and appropriate concurrency controls are in place.

## 6. Swapping One Member for Another in the Same Request

Sometimes a business workflow needs to replace an old member DN with a new DN, for example when a user is renamed or moved:

```text
old: uid=an.nguyen,ou=people,dc=example,dc=org
new: uid=an.nguyen,ou=alumni,dc=example,dc=org
```

You can send **two `ModificationItem` entries for the same group entry** to ADD the new DN and then REMOVE the old DN:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;

public final class GroupMemberDnReplacer {

    private final LdapTemplate ldapTemplate;

    public GroupMemberDnReplacer(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void replaceMemberDn(
            Name groupRelativeDn,
            Name oldUserFullDn,
            Name newUserFullDn) {

        if (groupRelativeDn == null
                || oldUserFullDn == null
                || newUserFullDn == null) {
            throw new IllegalArgumentException("DN required");
        }

        if (oldUserFullDn.equals(newUserFullDn)) {
            return;
        }

        ModificationItem[] modifications = {
            new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute(
                    "member", newUserFullDn.toString()
                )
            ),
            new ModificationItem(
                DirContext.REMOVE_ATTRIBUTE,
                new BasicAttribute(
                    "member", oldUserFullDn.toString()
                )
            )
        };

        ldapTemplate.modifyAttributes(
            groupRelativeDn, modifications
        );
    }
}
```

**Why this order:** `groupOfNames.member` is a required attribute. Adding the new DN before removing the old DN avoids an intermediate state in the sequence where the member set would become empty. The LDAP server still validates the whole request against schema and permissions.

**Limitations:** If the new DN already exists in the group, ADD may be rejected as a duplicate. If the old DN is already gone, REMOVE may fail. Reconcile state before/after the operation and handle retries appropriately; do not treat this snippet as a complete idempotent algorithm.

This is **a single `ModifyRequest` for one group**, not a global transaction spanning a user rename and updates to multiple other groups.

## 7. How Are Other Multi-Valued Attributes Handled?

### 7.1. Adding an email address

If the schema permits multi-valued `mail` and the application is authorized to update it:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;

public final class PersonContactWriter {

    private final LdapTemplate ldapTemplate;

    public PersonContactWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void addEmail(Name userRelativeDn, String email) {
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("email required");
        }

        ldapTemplate.modifyAttributes(
            userRelativeDn,
            new ModificationItem[] {
                new ModificationItem(
                    DirContext.ADD_ATTRIBUTE,
                    new BasicAttribute("mail", email)
                )
            }
        );
    }
}
```

This code **does not verify email validity**, does not check directory-wide uniqueness, and does not distinguish primary vs. secondary email. Those belong to **business logic** and require additional validation and policies.

Do not assume `mail` is editable in every LDAP schema or by every bind account.

### 7.2. Removing one phone number

```java
ModificationItem removeOnePhone = new ModificationItem(
    DirContext.REMOVE_ATTRIBUTE,
    new BasicAttribute(
        "telephoneNumber", "+84 28 5555 0101"
    )
);
```

For an `inetOrgPerson` entry with two numbers, only the number matching the requested value is removed. The outcome also depends on the server's matching rule for `telephoneNumber`. Do not compare values using Java string comparison and assume it matches the LDAP equality rule identically.

### 7.3. POSIX groups and unique names

Not every group schema stores full DNs in `member`:

| Schema | Membership Attribute | Value to Add/Remove |
| --- | --- | --- |
| `groupOfNames` | `member` | **Full DN** |
| `groupOfUniqueNames` | `uniqueMember` | Name and Optional UID syntax value |
| `posixGroup` | `memberUid` | POSIX username, e.g. `an.nguyen` |
| Active Directory groups | Usually `member` | DN in forward link; `memberOf` backlink is server-maintained |

Example with `posixGroup`:

```java
ModificationItem addPosixMember = new ModificationItem(
    DirContext.ADD_ATTRIBUTE,
    new BasicAttribute("memberUid", "an.nguyen")
);
```

Here **do not use a full DN** if the schema expects `memberUid` to be a username string. For Active Directory, do not try to modify `memberOf` directly on the user to grant group rights; normally you modify the **`member` forward link** on the group.

## 8. When a Value Already Exists or No Longer Exists

A network call may succeed while the response is lost, or another worker may have updated the group ahead of you. Therefore, add/remove operations need **idempotent retry semantics**.

### 8.1. Adding a duplicate value

```text
Current group:
  member = Lan's DN

Client sends:
  ADD member = Lan's DN
```

The server typically returns **`attributeOrValueExists` (LDAP result code 20)** per the attribute's matching rule, rather than creating a duplicate value.

**Do not** treat every ADD error as a success. It could be a schema error, ACL denial, connection drop, or wrong target entry. When a value already exists, verify that it matches the exact **entry and member** intended by the operation.

### 8.2. Removing a non-existent value

```text
Current group:
  member = Lan's DN

Client sends:
  REMOVE member = An's DN
```

The server may return **`noSuchAttribute` (LDAP result code 16)** because that specific value does not exist. Treating "already removed" as complete can be acceptable **after reconciliation**, but never swallow all exceptions blindly.

### 8.3. Idempotency does not mean blind retries

A retryable workflow:

```mermaid
flowchart TD
    A["Receive add or remove member command"] --> B["Check permissions / DN / group type"]
    B --> C["Read member state"]
    C --> D{"Value already in target state?"}
    D -->|Yes| E["Return desired state already achieved"]
    D -->|No| F["Send ADD or REMOVE for exact value"]
    F --> G{"Clear response?"}
    G -->|Success| H["Re-read if needed"]
    G -->|Timeout/unclear| I["Query current state before retry"]
    I --> C
    H --> J["Write audit log and finish"]
```

Important notes:

- **Read-before-write does not prevent race conditions**: another admin may modify the group between the two steps.
- If the server supports the LDAP **Assertion Control (RFC 4528)** or another conditional mechanism, consider atomic conditional checks per provider capabilities; do not assume `LdapTemplate` enables this automatically.
- Use an operation ID / idempotency key at the application layer for critical workflows to avoid competing business requests.
- On timeout, **you do not know for certain whether the server executed the request**. Re-read the group rather than sending infinite ADD/REMOVE retries.
- If the LDAP server maintains referential integrity after a rename/move, a `member` update may already have been handled by the server; reconcile before writing again.

## 9. Re-Reading Multi-Valued Attributes to Verify

After making a change, look up the entry again to verify both the **target value** and that **unrelated values remain intact**.

Example of a mapper that reads only `member` and returns a set of strings:

```java
import java.util.LinkedHashSet;
import java.util.Set;

import javax.naming.Name;
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public final class GroupMemberReader {

    private final LdapTemplate ldapTemplate;

    public GroupMemberReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Set<String> readMemberDns(Name groupRelativeDn) {
        return ldapTemplate.lookup(
            groupRelativeDn,
            (AttributesMapper<Set<String>>) attributes -> {
                Attribute member = attributes.get("member");

                if (member == null) {
                    // May be due to ACLs, schema, or anomalous data.
                    // Do not assume by default that this is a valid empty group.
                    throw new IllegalStateException(
                        "Required member attribute not readable"
                    );
                }

                Set<String> members = new LinkedHashSet<>();
                NamingEnumeration<?> values = member.getAll();
                try {
                    while (values.hasMore()) {
                        members.add((String) values.next());
                    }
                } finally {
                    values.close();
                }
                return members;
            }
        );
    }
}
```

This example intentionally **does not** turn `member` into a business-ordered list; `LinkedHashSet` merely deduplicates Java strings and preserves iteration order from **one read**. The LDAP server **does not guarantee that order** across subsequent lookups.

If you want to verify membership **accurately per DN syntax/matching rules**, do not rely solely on `Set<String>.contains(...)` as final proof. You can query LDAP with a parameterized filter on `member` or parse with `LdapName` and compare against live data; the server is the authority on attribute equality.

### 9.1. Finding groups by a member DN

```java
import java.util.List;
import javax.naming.Name;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class DirectGroupFinder {

    private final LdapTemplate ldapTemplate;

    public DirectGroupFinder(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findGroupNames(Name memberFullDn) {
        return ldapTemplate.search(
            query()
                .base("ou=groups")
                .attributes("cn")
                .where("objectClass").is("groupOfNames")
                .and("member").is(memberFullDn.toString()),
            (AttributesMapper<String>) attributes ->
                (String) attributes.get("cn").get()
        );
    }
}
```

`where("member").is(memberFullDn.toString())` lets Spring LDAP handle **LDAP filter escaping**, which differs from RDN encoding. With the seeded test data, the group that received the new member must appear in this search.

If groups span more than one OU, specify the appropriate search scope, `objectClass` filter, and search permissions. An empty result can also be caused by ACLs; do not immediately assume the membership does not exist.

## 10. Spring Data LDAP ODM: When Should You Modify a Collection on an Entity?

A group can be mapped to a Java object:

```java
import java.util.Set;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=groups",
    objectClasses = {"top", "groupOfNames"}
)
public class GroupEntry {

    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "member")
    private Set<String> memberDns;

    public GroupEntry() {}

    public Name getDn() { return dn; }
    public Set<String> getMemberDns() { return memberDns; }
}
```

Repository:

```java
import org.springframework.data.ldap.repository.LdapRepository;

public interface GroupRepository
        extends LdapRepository<GroupEntry> {
}
```

ODM makes it convenient to represent LDAP data as objects, yet you should not assume that:

```java
// Do not assume this only creates a single LDAP ADD:
group.getMemberDns().add(newMemberDn);
groupRepository.save(group);
```

will emit **an LDAP Modify ADD for just one value** across all versions and mappings. Depending on the API/ODM, saving an updated entity may compute diffs or replace the entire attribute; there is also a risk of **lost updates** when the entity was loaded before another actor added a member.

**Design choices:**

| Need | Suitable Approach |
| --- | --- |
| Read groups as domain objects | ODM/repository |
| Add/remove one specific member DN | `LdapTemplate.modifyAttributes` with single-value ADD/REMOVE |
| Replace entire membership from an authoritative source | Full-set reconciliation workflow with race and schema controls |
| Rename a user or group DN | Modify DN/`LdapTemplate.rename`, plus reference reconciliation |
| Verify user permissions after group change | Spring Security/group lookup, cache invalidation |

`@Id Name dn` is the DN of the **group entry**; `memberDns` holds the **member DNs**. Never mix up those two identifier types when writing to the directory.

## 11. Schema, `objectClass`, and Rejected Cases

The same ADD/REMOVE operation can behave differently depending on **schema and `objectClass`**:

### 11.1. Removing the last value of `groupOfNames`

Under RFC 4519, `groupOfNames` requires `cn` and `member`. If a group has only **one member** and you remove that last person, the entry will lack the required `member` attribute and the server may return **`objectClassViolation` (65)**.

Example:

```ldif
dn: cn=one-person-team,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: one-person-team
member: uid=an.nguyen,ou=people,dc=example,dc=org
```

If the business requires an empty group, you may need a **different server-supported object class** or a policy such as deleting the group, rather than breaking the schema by removing every `member`.

When **replacing** the last member, ADD the new member and REMOVE the old one in the **same `ModifyRequest`** after validating the new value/policy; do not send two separate requests that leave the group temporarily empty.

### 11.2. Attributes that may be read-only or server-managed

Some attributes **cannot be modified directly**:

- `entryUUID` or `objectGUID` are typically managed by the directory.
- `memberOf` is usually a computed/backlink attribute for group membership.
- Certain operational attributes, timestamps, and directory-specific attributes are controlled by the server.

Do not assume that because an attribute can be read through a repository, a client is allowed to ADD/REMOVE it. Verify the schema, permissions, and exact behavior of the specific LDAP product.

### 11.3. Equality rules and duplicates

LDAP may apply matching rules that differ from Java's `equals`. For example, a DN in `member` may be normalized in spacing/casing before comparison according to server rules.

Therefore:

- Two visually different strings may represent **the same LDAP value**.
- ADD may be rejected as a duplicate even when `String.equals(...)` returns false.
- REMOVE with an equivalent DN may match even if its string representation differs.
- Do not write ad-hoc non-schema escaping/canonicalization logic and assume the server behaves identically to Java.

## 12. Write Permissions, Safe Filters, and Connection Security

### 12.1. What permissions does the bind account have?

An LDAP service account may be granted:

- Read access on `ou=groups`.
- Permission to modify `member` on **specific groups**.
- No permission to modify `cn`, `objectClass`, or delete entries.
- No permission to modify memberships of sensitive security groups.

**Least privilege** is the core rule. Method names like `getReadWriteContext()` or successfully initializing an `LdapTemplate` bean **do not prove** the LDAP server permits modifications.

If an "add user to group" API is exposed to clients, check the **caller's business authorization** in addition to the LDAP service account's ACLs. Never let a user submit an arbitrary group DN and abuse a privileged service account to add themselves to an admin group.

### 12.2. DNs and filters have two different escaping rules

The `member` parameter is typically a full DN:

```text
uid=an\,qa,ou=people,dc=example,dc=org
```

The comma in the RDN is escaped per **DN syntax (RFC 4514)**. When placing that DN into a filter to search for groups, the filter has its own syntax per **RFC 4515**. You should:

1. Construct DNs with `LdapNameBuilder` or `Rdn`.
2. Pass the structured DN into `LdapQueryBuilder.where("member").is(...)`.
3. Never concatenate raw input like `"(member=" + input + ")"`.
4. Never use filter escaping in place of DN escaping, or vice versa.

In `modifyAttributes(...)`, `BasicAttribute("member", fullDn.toString())` passes an **attribute value**, not a raw filter. Therefore, do not manually filter-escape the value before writing it into `member`.

### 12.3. TLS and secrets

- Use **LDAPS or StartTLS** with verified certificates.
- Never log bind passwords, credentials, or sensitive DN details broadly.
- Never disable TLS verification to fix handshake failures.
- Use a secret manager/environment variables for service accounts.
- Limit operation counts and rate-limit group-modification APIs.
- Audit actor, group, operation type, and outcome per security policy; avoid exposing personal data unnecessarily.

## 13. Error Handling and Concurrency Across Multiple Writers

| Outcome / Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `attributeOrValueExists` (20) on ADD | Value already exists per LDAP equality rule | Re-read; if target state is already met, consider returning already-applied |
| `noSuchAttribute` (16) on REMOVE | Value does not exist or attribute is absent | Re-read; distinguish already-removed from wrong entry |
| `noSuchObject` (32) | Wrong group/parent DN or entry was renamed | Verify current group DN |
| `insufficientAccessRights` (50) | ACL does not grant modify access on `member` | Check bind identity and caller authorization |
| `objectClassViolation` (65) | Removed a required value or violated schema | Check `objectClass` and required attributes |
| `constraintViolation` (19) | Server constraint or custom policy violated | Check schema/server logs |
| LDAP timeout | Request may have executed while client missed response | Query state before retrying |
| Read result missing values | Read ACL, replication lag, or wrong mapping | Check bind identity and server data |
| Member unexpectedly disappeared | `REPLACE_ATTRIBUTE` used a stale snapshot | Use single-value ADD/REMOVE |
| Single-member group rejects REMOVE | `member` required in `groupOfNames` | Design empty-group handling or member swap |
| Primary group exists but `memberUid` not shown | POSIX primary group relies on `gidNumber` | Do not conflate the two group mechanisms |
| Group roles stale in app | Spring Security/token cache is stale | Review refresh/invalidation policy |
| App reads replica but writes primary | Replication not yet caught up | Review topology/read-after-write |

### 13.1. No shared transaction across multiple LDAP entries

Suppose a user needs to be added to two groups:

```text
ADD member to cn=developers -> success
ADD member to cn=reviewers  -> failure
```

The `ModifyRequest` for `developers` has already succeeded; a failure on the second group does not automatically roll back the first. For multi-group workflows:

- Track the outcome of each step.
- Record operation IDs/audits per policy.
- Use idempotent retries and re-reads to avoid blind duplicate sends.
- Have a compensation strategy or explicitly support partial success.
- Do not report that all groups were updated if only a subset succeeded.

## 14. Integration Testing on an Isolated Directory

Unit tests can verify that your code passes `DirContext.ADD_ATTRIBUTE`/`REMOVE_ATTRIBUTE`, but only a **real directory** verifies schemas, ACLs, matching rules, and last-value behavior.

### 14.1. LDIF Fixture

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen

dn: uid=lan.tran,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan.tran
cn: Lan Tran
sn: Tran

dn: uid=minh.le,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh.le
cn: Minh Le
sn: Le

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an.nguyen,ou=people,dc=example,dc=org
member: uid=lan.tran,ou=people,dc=example,dc=org
```

The fixture uses **dummy data**. Configure the schema, service account, modify permissions, and TLS on the test LDAP server. Never run write/delete exercises against production just to complete a lab.

### 14.2. Recommended test matrix

| Test | Action | Expected Result |
| --- | --- | --- |
| ADD a new member | Add Minh to `developers` | An/Lan remain, Minh is present |
| REMOVE a member | Remove An | Lan/Minh remain |
| Duplicate ADD | Add Minh again | Value-exists error or verified rule; no duplicate record |
| REMOVE non-existent | Remove an absent DN | Appropriate error/reconciliation; no other members lost |
| Single-member group | Remove the last value | Rejected by schema for standard `groupOfNames` |
| ADD then REMOVE in one request | Replace An with Minh | Group retains all other members |
| User with comma in RDN | Add valid DN via builder | `member` value is accurate, no LDAP injection |
| Read-only bind | Attempt to modify `member` | Rejected by LDAP ACL |
| Wrong group DN | Attempt ADD | Does not modify other entries, classified as `noSuchObject` |
| Invalid attribute | Attempt to add schema-disallowed attribute | Rejected by server |
| Timeout after ADD | Query state before deciding to retry | No duplicate members or infinite retries |
| Multiple clients editing same group | Add two different DNs | Neither client's addition is lost |
| Query group membership | Search `(member=<fullDN>)` | Finds the right group when authorized |
| Untrusted TLS connection | Test bad CA/hostname | Rejected without disabling certificate validation |

### 14.3. Unit test checking operation type with Mockito

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

import javax.naming.Name;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import javax.naming.ldap.LdapName;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.mockito.Mockito;
import org.springframework.ldap.core.LdapTemplate;

class GroupMembershipWriterTest {

    @Test
    void addsOnlyOneMemberValue() throws Exception {
        LdapTemplate template = Mockito.mock(LdapTemplate.class);
        GroupMembershipWriter writer =
            new GroupMembershipWriter(template);

        Name group = new LdapName("cn=developers,ou=groups");
        Name member = new LdapName(
            "uid=minh.le,ou=people,dc=example,dc=org"
        );

        writer.addMember(group, member);

        ArgumentCaptor<ModificationItem[]> captor =
            ArgumentCaptor.forClass(ModificationItem[].class);

        verify(template).modifyAttributes(
            eq(group), captor.capture()
        );

        ModificationItem[] actual = captor.getValue();
        assertEquals(1, actual.length);
        assertEquals(
            DirContext.ADD_ATTRIBUTE,
            actual[0].getModificationOp()
        );
        assertEquals("member", actual[0].getAttribute().getID());
        assertEquals(
            member.toString(),
            actual[0].getAttribute().get()
        );
    }
}
```

This test only checks **API intent** and the number of `ModificationItem` entries sent. It does not prove the server accepts the DN, matching rule, schema, or ACLs. Integration tests must run against real entries on a test server.

### 14.4. Cross-checking with `ldapmodify`

An LDIF file modifying **one value** (for example, adding Minh):

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
changetype: modify
add: member
member: uid=minh.le,ou=people,dc=example,dc=org
```

Illustrative command in a test environment:

```bash
ldapmodify -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=group-writer,ou=service,dc=example,dc=org" -W \
  -f add-member.ldif
```

Removing only An's value with another LDIF file:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
changetype: modify
delete: member
member: uid=an.nguyen,ou=people,dc=example,dc=org
```

The two files above represent **two separate operations**. If you want ADD and DELETE within a single LDIF `ModifyRequest`, place both change records inside **the same `changetype: modify`**, separated by a `-` line per the LDIF standard.

Example swapping An for Minh in **one request**:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
changetype: modify
add: member
member: uid=minh.le,ou=people,dc=example,dc=org
-
delete: member
member: uid=an.nguyen,ou=people,dc=example,dc=org
```

Do not run the "add Minh" example and then the "swap An for Minh" example back-to-back on the same unreset fixture, because the second ADD for Minh may fail since the value already exists.

## 15. Practice Exercises

Suppose the group currently contains:

```ldif
dn: cn=team-a,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: team-a
member: uid=an,ou=people,dc=example,dc=org
member: uid=lan,ou=people,dc=example,dc=org
```

And `ContextSource` has base `dc=example,dc=org`.

**Question A.** To add `uid=minh,ou=people,dc=example,dc=org` while keeping An/Lan, which JNDI operation should you use?

**Question B.** To remove only An, what name and value must `BasicAttribute` have?

**Question C.** If you use `REPLACE_ATTRIBUTE` with only Minh, what happens to An/Lan?

**Question D.** Why can't you remove the last `member` value in a standard `groupOfNames` entry?

**Question E.** After sending ADD Minh, the client hits a timeout. Should it immediately retry ADD indefinitely?

**Question F.** When you only have permission to edit one group, why is accepting a raw group DN from a client without business authorization checks dangerous?

**Question G.** When the group is a `posixGroup`, can you assume adding a full DN to `memberUid` works?

### Answer Hints

- **A:** `DirContext.ADD_ATTRIBUTE` with `new BasicAttribute("member", fullDnMinh)`; call `LdapTemplate.modifyAttributes(groupRelativeDn, ...)`.
- **B:** `BasicAttribute("member", "uid=an,ou=people,dc=example,dc=org")` with `REMOVE_ATTRIBUTE`.
- **C:** REPLACE resets the entire value set; **An and Lan would be removed** from the group.
- **D:** `groupOfNames` requires the `member` attribute; removing the last member leaves the entry schema-invalid.
- **E:** No. A timeout does not confirm whether the server wrote the change; re-read the members, reconcile, and then perform bounded/idempotent retries.
- **F:** It can lead to privilege escalation, such as a user adding themselves to an admin group via a privileged service account; verify caller permissions, group allowlists, and ACLs.
- **G:** No. `posixGroup.memberUid` normally stores **usernames** like `an`, unlike `groupOfNames.member` which stores full DNs.

## 16. Core Takeaways

- **A multi-valued LDAP attribute is a set of values**, not an ordered list that should be overwritten whenever one element changes.
- **Add exactly one value:** `DirContext.ADD_ATTRIBUTE` + `BasicAttribute(attributeName, value)`.
- **Remove exactly one value:** `DirContext.REMOVE_ATTRIBUTE` + `BasicAttribute(attributeName, value)`.
- **Do not use REPLACE or value-less REMOVE** when the goal is only to add or remove a single member.
- **Schema, `objectClass`, matching rules, and ACLs** determine whether the operation is valid; `groupOfNames.member` is a required attribute.
- **A single `ModifyRequest` can contain multiple `ModificationItem` entries atomically on one entry**, but does not guarantee transactions across entries.
- **Timeouts, duplicates, and concurrent updates** require reconciliation/idempotency; do not retry blindly and do not use stale snapshots to REPLACE the set.
- **Test against a real directory** to verify memberships, permissions, TLS, and that unrelated values remain intact.

## References

1. [RFC 4511 — LDAP: The Protocol, Modify Operation](https://www.rfc-editor.org/rfc/rfc4511.html) — add, delete, replace operations and single-entry atomicity.
2. [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html) — attributes, schema, and multi-valued attributes.
3. [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html) — `groupOfNames`, `member`, `groupOfUniqueNames`.
4. [RFC 2307 — Using LDAP as a Network Information Service](https://www.rfc-editor.org/rfc/rfc2307.html) — `posixGroup`, `memberUid`.
5. [Oracle Java SE — ModificationItem API](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/ModificationItem.html).
6. [Oracle Java SE — DirContext API](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/DirContext.html).
7. [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html) — `modifyAttributes`, `lookup`, and `search`.
8. [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — write operations, context sources, and query builders.
9. [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — repositories and LDAP entity mapping.
10. [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html), [RFC 4515 — Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html), and [RFC 4528 — Assertion Control](https://www.rfc-editor.org/rfc/rfc4528.html).
