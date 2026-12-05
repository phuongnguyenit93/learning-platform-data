# Add, Modify, Delete, and Modify DN in LDAP

In **Spring Data LDAP**, a Java application manages directory service entries through repositories and Spring LDAP APIs such as `LdapTemplate`. Unlike relational databases, LDAP organizes data into a **Directory Information Tree (DIT)**, where each entry has a **Distinguished Name (DN)** and a set of attributes defined by a schema. The four key operations for altering content or tree structure are **Add**, **Modify**, **Delete**, and **Modify DN**.

This lesson explains the meaning of each operation at the LDAP protocol level, its success conditions, how to invoke it with Spring LDAP, and common errors. The goal is to safely manipulate entries mapped to Java while knowing when to change attributes versus when to change the DN.

After this lesson, you will be able to:

- Point out the differences between creating a new entry, updating attributes, deleting an entry, and renaming/moving an entry.
- Write calls to `LdapTemplate.bind`, `modifyAttributes`, `unbind`, and `rename`.
- Choose appropriately among `ADD_ATTRIBUTE`, `REPLACE_ATTRIBUTE`, and `REMOVE_ATTRIBUTE` in JNDI.
- Explain requirements around parent DN, `objectClass`, schema, RDN, access permissions, and atomicity.
- Relate low-level operations to `LdapRepository`, ODM, and build tests against a test directory.

## 1. Placing the Four Operations in the DIT Model

Consider a directory branch:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
├── ou=staff
└── ou=groups
    └── cn=backend
```

The labels above are **RDNs (Relative Distinguished Names)**. For instance, Lan's full DN is `uid=lan,ou=people,dc=example,dc=org`. An account or API can search for Lan with the filter `(uid=lan)`, but a filter is a **query condition**, whereas a DN is the **name identifying a specific entry**. Write operations typically target a DN, not just `uid`.

| LDAP Operation | Purpose | Before → After | Changes DN? |
| --- | --- | --- | --- |
| **Add** | Create a non-existent entry | Add `uid=mai` under `ou=people` | Has a new DN |
| **Modify** | Change attribute values of an existing entry | `mail: lan@old.example` → `mail: lan@example.org` | Usually **no** |
| **Delete** | Delete an entry | Delete leaf entry `uid=mai` | That DN no longer exists |
| **Modify DN** | Change the RDN or move an entry/subtree to another parent | `uid=lan,ou=people,...` → `uid=lan,ou=staff,...` | **Yes** |

An entry can have multiple attributes, such as `uid`, `cn`, `sn`, `mail`, `objectClass`; the schema dictates which attributes are mandatory (MUST), which are optional (MAY), and their value types. Calling the right Java API method does **not** guarantee the server must accept the change: the directory also checks naming, schema, data constraints, ACLs, and tree state.

## 2. Quick General Rules Before Writing Data

In the examples, `LdapContextSource` is assumed to have base DN:

```text
dc=example,dc=org
```

Therefore `LdapTemplate` usually receives a **relative DN** such as `uid=lan,ou=people`. If the application's context has a different or empty base, how DNs are constructed and passed to the API must change accordingly.

**Cross-cutting conditions:**

1. **Correct DN:** each operation works on an entry identified by its DN. Build DNs using `LdapNameBuilder`, `LdapName`, or `Rdn` instead of concatenating raw strings from input.
2. **Valid schema:** the entry must have appropriate `objectClass` values and satisfy MUST/MAY requirements; the RDN attribute must be valid.
3. **Valid branch:** the parent entry/naming context must exist, and the server must serve that branch and permit the relevant operations.
4. **Proper permissions:** the bind account needs permission to create children, modify attributes, delete entries, or rename DNs according to server policy; read permission does not imply write permission.
5. **Secure connection:** the application must protect credentials and sensitive data via valid TLS/LDAPS; never write secrets to logs.

## 3. Add: Creating a New Entry

### 3.1. Meaning in LDAP

**Add** asks the server to create a new entry with a **DN** and an initial set of **attributes**. For example, adding Mai to `ou=people`:

```ldif
dn: uid=mai,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
cn: Le Thi Mai
sn: Le
mail: mai@example.org
```

With the standard `inetOrgPerson` schema inheriting from `person`, `cn` and `sn` are mandatory attributes. `uid` is used as the RDN in this example and must conform to naming rules/server settings. The entry `ou=people,dc=example,dc=org` must already exist.

The server typically rejects Add if:

- The DN already exists, e.g., an entry already exists at `uid=mai,ou=people,...`;
- The parent does not exist or lies outside the naming context served by the server;
- `objectClass`, `cn`, `sn` is missing or violates schema/naming rules;
- The principal lacks permission to create an entry under the parent or add the requested attributes;
- Values have formats, multiplicity, or characters not accepted by the schema.

LDAP Add is **not** a default UPSERT operation: if the entry already exists, creating a new one must fail with an error; the application must explicitly decide whether that is an update or a conflict.

### 3.2. Creating with `LdapTemplate.bind`

In Spring LDAP, `bind` corresponds to the entry-creation action. Java example:

```java
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class PersonWriter {
    private final LdapTemplate ldapTemplate;

    public PersonWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void addMai() {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "mai")
                .build();

        Attributes attrs = new BasicAttributes(true);
        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attrs.put(classes);
        attrs.put("uid", "mai");
        attrs.put("cn", "Le Thi Mai");
        attrs.put("sn", "Le");
        attrs.put("mail", "mai@example.org");

        ldapTemplate.bind(dn, null, attrs);
    }
}
```

`BasicAttributes(true)` uses **case-insensitive lookup for attribute names** inside the JNDI `Attributes` object. It does not replace the LDAP server's matching rules for **values**. Defining multi-valued `objectClass` via `BasicAttribute` lets the server see the complete schema classes during the Add operation.

The path `ou=people` is resolved relative to the configured base DN. `LdapNameBuilder` handles escaping values inside the DN; avoid code like `"uid=" + userInput + ",ou=people"` because RDNs with special characters must follow RFC 4514.

### 3.3. Add with `DirContextAdapter` or ODM

Spring LDAP also provides `DirContextAdapter` to construct attribute sets more readably:

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextAdapter;

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "mai").build();

DirContextAdapter entry = new DirContextAdapter(dn);
entry.setAttributeValues("objectClass",
        new String[] {"top", "person", "organizationalPerson", "inetOrgPerson"});
entry.setAttributeValue("uid", "mai");
entry.setAttributeValue("cn", "Le Thi Mai");
entry.setAttributeValue("sn", "Le");
entry.setAttributeValue("mail", "mai@example.org");

ldapTemplate.bind(dn, entry, null);
```

In the **Spring Data LDAP ODM** model, if a Java class is annotated with `@Entry`, its DN field has `@Id`, and attribute fields are mapped properly, you can call `ldapTemplate.create(person)` or create via a repository. How the DN is computed depends on `@Entry(base=...)`, the `@Id` field, and, if used, `@DnAttribute(index=...)`. Verify the final DN before writing to the directory.

## 4. Modify: Changing Attributes of an Existing Entry

### 4.1. Distinguishing Three Attribute Modification Types

**Modify** operates on **an existing entry**, selected by DN. A `ModifyRequest` carries an **ordered list of modifications**; each modification specifies the attribute name, operation type, and relevant values.

| LDAP Modification Type | JNDI Constant | Meaning | Example |
| --- | --- | --- | --- |
| **Add values** | `DirContext.ADD_ATTRIBUTE` | Adds values to an attribute, or creates the attribute if it does not yet exist | Add a `mail` value |
| **Delete values/attribute** | `DirContext.REMOVE_ATTRIBUTE` | Removes the specified values, or the entire attribute if no values are provided | Remove an old email address |
| **Replace values** | `DirContext.REPLACE_ATTRIBUTE` | Replaces the entire set of values; an empty set deletes the attribute under LDAP semantics | Set a new `mail` |

Here we must distinguish **Add entry** from **ADD_ATTRIBUTE**. The two operations are at different levels:

```text
Add entry:     Create uid=mai,ou=people,...   (new entry)
ADD_ATTRIBUTE: Add mail=mai@work.example      (existing entry)
```

For multi-valued attributes such as `mail`, **Replace** typically overwrites the **entire set of values**, rather than replacing just one element. If you want to keep remaining email addresses, specify the full new value set or use Add/Remove appropriately. Some servers disallow modifying server-managed operational attributes such as `createTimestamp` and `modifyTimestamp`.

### 4.2. Modify Using `ModificationItem[]`

Example replacing the email and adding a description for Lan in **a single LDAP Modify operation**:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();

ModificationItem[] changes = {
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("mail", "lan@example.org")
    ),
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("description", "Backend engineer")
    )
};

ldapTemplate.modifyAttributes(dn, changes);
```

If the `description` attribute is permitted by the schema but does not yet exist, the Replace operation can create it. If the attribute is not allowed by `objectClass`, the server reports a schema error. Replacing with a single value requires checking whether the attribute is multi-valued to avoid losing other data.

### 4.3. Adding and Removing *a Single Value* in a Multi-Valued Attribute

Suppose `mail` already has two values and you want to add a secondary email:

```java
ModificationItem addSecondaryMail = new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("mail", "lan.secondary@example.org"));

ldapTemplate.modifyAttributes(dn,
        new ModificationItem[] {addSecondaryMail});
```

Removing a single specific email:

```java
ModificationItem removeSecondaryMail = new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("mail", "lan.secondary@example.org"));

ldapTemplate.modifyAttributes(dn,
        new ModificationItem[] {removeSecondaryMail});
```

Removing the **entire** optional `description` attribute:

```java
ModificationItem removeDescription = new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("description"));

ldapTemplate.modifyAttributes(dn,
        new ModificationItem[] {removeDescription});
```

You cannot remove `cn` or `sn` if it is the sole mandatory value for `inetOrgPerson`, and you cannot arbitrarily delete an attribute value that forms the entry's RDN. You must respect the LDAP server's naming and schema rules.

### 4.4. Modify via `DirContextOperations`

When you need to edit several fields of an existing entry without manually computing each `ModificationItem`, Spring LDAP offers `DirContextOperations`:

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan").build();

DirContextOperations entry = ldapTemplate.lookupContext(dn);
entry.setAttributeValue("mail", "lan@example.org");
entry.setAttributeValue("description", "Backend engineer");

ldapTemplate.modifyAttributes(entry);
```

`lookupContext` reads the current entry and creates an adapter that tracks attribute changes. `modifyAttributes(entry)` sends the computed list of changes. If two clients read and update concurrently, a **lost update** can still occur: LDAP ODM does not automatically provide transactions or optimistic locking like `@Version` in some ORMs. When business logic needs to prevent concurrent overwrites, check whether the directory supports assertion controls/versioning and design conflict-handling rules.

### 4.5. Atomicity of a Single Modify

**RFC 4511 requires the entire list of changes in a single ModifyRequest to be processed in order and atomically**: if the server returns an error, the client can expect no change in the list to have been applied; if it succeeds, all changes have been applied. This is the advantage of sending two or three `ModificationItem` entries in **one** `modifyAttributes` call.

This does **not** mean:

- Two independent `modifyAttributes` calls automatically combine into one transaction.
- Modifying entry A and then entry B shares a rollback.
- If the connection drops before receiving a response, the client knows for certain whether the server finished the Modify.

On network errors that lose the response, **re-read the entry** to determine its state before deciding to retry.

## 5. Delete: Removing an Entry

### 5.1. LDAP Delete Only Removes Leaf Entries

**Delete** targets the **DN of an existing entry**. Per RFC 4511, a standard LDAP Delete operation is only permitted on a **leaf entry**, i.e., an entry with **no children**.

```text
dc=example,dc=org
└── ou=people                  <- Has children: Delete is typically rejected
    ├── uid=lan                <- Leaf: can be deleted with sufficient permissions
    └── uid=minh               <- Leaf: can be deleted with sufficient permissions
```

Deleting `ou=people` while `uid=lan` and `uid=minh` still exist usually returns `notAllowedOnNonLeaf`. Deleting an entire subtree requires an application-side recursive delete mechanism or a specialized server-supported extension; this is a high-impact operation and must be separated from standard single-entry deletion flows.

### 5.2. Deleting with `LdapTemplate.unbind`

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "mai")
        .build();

ldapTemplate.unbind(dn);
```

`unbind` is the JNDI/Spring LDAP API name corresponding to deleting an entry. It is **not** "logging out" or "re-binding LDAP" for an account. If the DN does not exist, the server returns an appropriate error; if delete permission is missing, the server may return `insufficientAccessRights` or another result depending on ACLs and the directory's disclosure policy.

Spring LDAP has a recursive delete API for special cases (for example, the `unbind(dn, true)` overload in versions that support it). Do not use it by default in user deletion tasks, as it can easily wipe out child entries unexpectedly. Deleting a leaf entry can also leave group references dangling if the server does not automatically maintain referential integrity.

### 5.3. Checklist Before and After Delete

Before deleting an entry, verify:

- The exact absolute DN or relative DN matching `ContextSource`; avoid accidentally targeting an entry with the same `uid` in another OU.
- The entry has no children, or a clear workflow exists to handle child entries.
- Appropriate delete permissions, along with any account lock or protection policies.
- Whether references from groups (`member`/`uniqueMember`), `manager` attributes, ACLs, and external systems need updating.
- Whether this is a **permanent deletion** or whether business rules only require disabling/hiding the account.

After Delete succeeds, verify that `lookup`/`findById` with the old DN no longer returns the entry. If the application has its own cache or another service keeps a copy, an appropriate synchronization or invalidation policy is needed.

## 6. Modify DN: Renaming the RDN or Moving an Entry

### 6.1. How Modify DN Differs from Regular Modify

**Modify DN** changes the **distinguished name** of an entry in the tree. It can:

1. Change the **RDN** under the same parent.
2. Move the entry to a **new parent**, keeping the RDN.
3. Combine changing the RDN and moving to a new parent.

Example changing the RDN:

```text
Before: uid=lan,ou=people,dc=example,dc=org
After:  uid=lan.nguyen,ou=people,dc=example,dc=org
```

Example moving to another OU:

```text
Before: uid=lan,ou=people,dc=example,dc=org
After:  uid=lan,ou=staff,dc=example,dc=org
```

Changing the value of the `ou` attribute on a user entry does **not** automatically move the entry to another parent. Position in the DIT is represented by the **DN**, so Modify DN is required to switch branches.

### 6.2. Fields of `ModifyDNRequest` per RFC 4511

| Field | Meaning | Example |
| --- | --- | --- |
| `entry` | Current DN of the entry | `uid=lan,ou=people,dc=example,dc=org` |
| `newrdn` | New RDN, even when only moving parents and the RDN stays the same | `uid=lan.nguyen` |
| `deleteoldrdn` | Whether to remove the old RDN attribute values from the entry | `TRUE` or `FALSE` |
| `newSuperior` (optional) | DN of the new parent if moving branches | `ou=staff,dc=example,dc=org` |

With `deleteoldrdn=TRUE`, old RDN values no longer needed for the new RDN are removed from the entry's attributes (if schema permits). With `FALSE`, they are kept as **ordinary attribute values**; this can cause surprises when reading back a multi-valued `uid`. When using Spring LDAP `rename`, check the configuration and behavior of the JNDI provider/server regarding retaining or deleting old RDN values; the `LdapTemplate.rename(oldDn, newDn)` API does not expose every protocol field as separate Java parameters.

### 6.3. Changing a DN with `LdapTemplate.rename`

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name oldDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();

Name newDn = LdapNameBuilder.newInstance("ou=staff")
        .add("uid", "lan")
        .build();

ldapTemplate.rename(oldDn, newDn);
```

In this example, `ou=staff,dc=example,dc=org` must exist; the account calling the API must have appropriate permissions for both source and destination. If the target DN already exists, or the server does not allow moving across two naming contexts, the operation will fail.

**Do not expect unrestricted moves across LDAP servers.** RFC 4511 does not require supporting every entry/subtree move across DSAs or naming contexts. If an entry has children, Modify DN can cause the DNs of the entire subtree to change as well, though support for moves and constraints depend on the server.

### 6.4. DN References After Renaming

Suppose the backend group contains:

```ldif
dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: groupOfNames
cn: backend
member: uid=lan,ou=people,dc=example,dc=org
```

If Lan is moved to `ou=staff`, the `member` value in the group entry may **still point to the old DN**. Some directories have overlays/plugins that automatically update references; many directories do not, or require enabling the feature. The application needs to verify the actual state and update references with Modify when necessary.

Other related cases include `manager`, the group attribute `uniqueMember`, applications with hardcoded DNs, DN-based access permissions, and external identity caches. Avoid assuming that Modify DN automatically updates all business relationships.

## 7. Distinguishing `bind`, `rebind`, `modifyAttributes`, and `rename`

Java API names can be confusing, especially `bind` when LDAP documentation also uses that word for **login/authentication**:

| Spring LDAP API | Meaning When Managing Data | When to Use |
| --- | --- | --- |
| `LdapTemplate.bind(dn, ..., attrs)` | Create an entry | Add a new entry at a non-existent DN |
| `LdapTemplate.modifyAttributes(dn, items)` | Modify an entry via attribute changes | Update specific attributes/values |
| `LdapTemplate.unbind(dn)` | Delete an entry | Remove a leaf entry |
| `LdapTemplate.rename(oldDn, newDn)` | Modify DN | Change RDN or parent |
| `LdapTemplate.rebind(dn, ..., attrs)` | Replace an existing entry via an unbind/bind-like operation | Use only if you truly want to replace the entire entry and understand the impact |
| `LdapTemplate.create/update/delete(entity)` | ODM operations with `@Entry` entities | When the Java model is fully mapped, with controlled DN and schema |

**Distinguishing the two meanings of "bind":** the LDAP protocol **Bind operation** authenticates/establishes the session's authentication state, whereas the JNDI/Spring method `bind(dn, ..., attrs)` is an API to **add an entry**. Interpreting the word `bind` in an API name must depend on context; you cannot assume it always means login.

### 7.1. Why `rebind` Is Not a Normal Modify

`rebind` is a fairly coarse way to replace an entry: it can drop values not included in the new object and does not preserve the behavior of a `ModifyRequest` with an atomic list of changes. Especially for entries with operational attributes, multiple object classes, or references, replacing the entire entry can lose data or violate schema. **Prefer `modifyAttributes`** when the goal is to change a few attributes.

### 7.2. Caution When ODM Recomputes the DN Automatically

Spring LDAP ODM provides `create(Object)`, `update(Object)`, and `delete(Object)`. The API documentation for `LdapTemplate.update(Object)` notes that if the DN computed from `@DnAttribute` differs from the stored DN, this mechanism may **unbind the old entry and bind the new entry**. That is not always an **atomic Modify DN operation** at the protocol level.

Therefore, when business requirements call for **renaming or moving an entry**, consider using `LdapTemplate.rename` explicitly so the server performs Modify DN, then re-read the entry and update related references. Do not assume modifying `uid` on an object and calling `save` guarantees a safe rename across all versions/frameworks.

## 8. Mapping with Spring Data LDAP Repositories

At a higher level, an ODM entity might look like this:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class Person {
    @Id
    private Name dn;

    @DnAttribute(value = "uid", index = 0)
    private String uid;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String mail;

    public Person() {}
    // Getters/setters per the application's entity style.
}
```

Repository:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<Person> {
    List<Person> findByUid(String uid);
}
```

Operations like `save(entity)`, `findById(dn)`, or `deleteById(dn)` let developers work at the object level. However, when you need to **distinguish exact protocol operations** and control the consequences of rename, Delete, or multi-valued attribute Modify, `LdapTemplate` remains the direct, explicit API.

When calling a repository, understand that:

- `@Id Name dn` represents the **DN**, not just the `uid` string.
- `@Entry(base=...)` specifies the root branch for the entity type; it does not automatically ensure the parent exists.
- `@Attribute` maps attributes; the server still validates schema and ACLs.
- `@DnAttribute` may participate in computing the DN; changing it affects identity, unlike editing `mail`.
- Repositories do not automatically create an LDAP transaction spanning multiple entries when the application calls `save` multiple times.

## 9. Atomicity, Idempotency, and Error Handling

### 9.1. One Operation vs. a Sequence of Multiple Operations

An LDAP server returns one result per Add/Modify/Delete/Modify DN request. Within a single **ModifyRequest**, all items in the list are executed atomically per RFC 4511. However, a workflow such as:

```text
Add user → Modify backend group → Modify manager attribute
```

consists of **three independent requests**. If the third request fails, the first two may already have succeeded. Never assume that a typical database `@Transactional` annotation will roll back all three LDAP operations. Some directories support dedicated transaction extensions, but you must confirm that both server and client actually support, configure, and use them.

### 9.2. Retrying After a Network Error Can Produce Unpredictable State

| Operation | When Retrying Blindly | Safer Approach |
| --- | --- | --- |
| Add | If the first attempt succeeded, the next may report `entryAlreadyExists` | Read the target DN, compare contents, then decide |
| Modify (ADD value) | May add duplicate value and receive `attributeOrValueExists` | Check current state before retrying |
| Modify (REPLACE) | May overwrite a newer valid change from another client | Use concurrency controls when needed; read/compare |
| Delete | If the first attempt succeeded, the next may report `noSuchObject` | Verify the DN is absent and business rules allow |
| Modify DN | If the first attempt succeeded, the old DN is gone and the new DN exists | Check both old and new DNs and related references |

If the client loses the connection **after sending a request but before receiving the response**, the client cannot be certain whether the server applied the operation. Therefore, retries must be based on directory state and business semantics, not solely on exceptions.

### 9.3. Common Error Codes

| LDAP Error Code / Common Name | Context | Diagnostic Direction |
| --- | --- | --- |
| `entryAlreadyExists (68)` | Add/Modify DN to an already-existing DN | Check target DN and uniqueness rules under parent |
| `noSuchObject (32)` | DN or parent does not exist | Check base DN, suffix, and each parent entry |
| `objectClassViolation (65)` | Missing required attribute, incompatible class | Inspect schema, `objectClass`, `cn`/`sn` |
| `namingViolation (64)` | Invalid RDN or entry placement | Check naming rules, parent, and RDN attribute |
| `notAllowedOnNonLeaf (66)` | Deleting an entry that still has children | List descendants and choose an appropriate deletion workflow |
| `insufficientAccessRights (50)` | Principal lacks write/rename permission | Inspect ACLs and permissions on source/destination |
| `attributeOrValueExists (20)` | Adding a value that already exists | Read current values before adding |
| `noSuchAttribute (16)` | Removing a non-existent value/attribute | Check which attributes the entry currently has |
| `constraintViolation (19)` | Violation of value/schema/server constraints | Check single-valuedness, syntax, policy |
| `unwillingToPerform (53)` | Server refuses due to policy/state | Inspect logs, permissions, server capabilities |

Spring LDAP typically translates JNDI/LDAP errors into exceptions in the `org.springframework.ldap` hierarchy. When diagnosing, log the exception type, operation, target DN, and LDAP code (if available), but **never log passwords or sensitive values**.

## 10. End-to-End Practice on a Test Directory

Prepare a test directory, such as OpenLDAP or an embedded LDAP server compatible with your project version. Configure `LdapContextSource` pointing to `dc=example,dc=org` over LDAPS/TLS if needed, and pre-create the two parent entries `ou=people` and `ou=staff`. Use a **test account** with permissions restricted to these two branches. Do not run delete or move examples against a production directory.

### Step 1: Add

Create `uid=mai,ou=people` with complete `objectClass`, `uid`, `cn`, and `sn`. After `bind`, execute `lookup`/`findById` or search under the corresponding base to confirm:

```text
uid=mai,ou=people,dc=example,dc=org
```

### Step 2: Modify

Use `REPLACE_ATTRIBUTE` to change `mail` to `mai.new@example.org`, then verify the value is updated and no mandatory attributes were lost. Add two `mail` values if the schema allows multi-valued `mail`, then delete one specific value using `REMOVE_ATTRIBUTE`.

### Step 3: Modify DN

Move Mai from `ou=people` to `ou=staff`:

```text
oldDn = uid=mai,ou=people
newDn = uid=mai,ou=staff
```

Call `rename`, then verify **the old DN is not found**, **the new DN is found**, and attributes remain valid. If the entry is referenced by any group, check the DN in `member` as well.

### Step 4: Delete

Delete `uid=mai,ou=staff` after verifying the entry has no children. Verify the new DN is gone; `ou=staff` and `ou=people` still exist.

### Step 5: Try Intentional Error Cases

- Add the same DN again to observe `entryAlreadyExists`.
- Add under a non-existent parent to observe `noSuchObject`.
- Omit `sn` from a new `inetOrgPerson` entry to observe a schema violation.
- Delete an OU that still has children to confirm the server blocks non-leaf deletion.
- Modify DN to an already-existing DN or an unauthorized parent to verify error reporting.
- Drop the test connection right as a request is sent, then re-read the directory instead of blindly retrying.

Confine testing to the mock data tree and restore state after each case so subsequent cases do not depend on the outcome of earlier ones.

## 11. Self-Check Questions

**Question 1.** Lan already exists at `uid=lan,ou=people,...`. To change her email, should you choose Add, Modify, or Modify DN?

*Suggested answer:* **Modify**, because the DN stays the same and only the `mail` attribute changes; use `REPLACE_ATTRIBUTE` if you want to replace the current set of values.

**Question 2.** Is adding a secondary email for Lan with `ADD_ATTRIBUTE` the same as adding a new entry?

*Suggested answer:* No. `ADD_ATTRIBUTE` adds a value to an **existing entry**; Add creates a **new entry** at a non-existent DN.

**Question 3.** What happens under standard LDAP Delete if you delete `ou=people` while it still contains `uid=lan` and `uid=minh`?

*Suggested answer:* It is rejected because the parent is a non-leaf entry; LDAP Delete per RFC 4511 deletes only leaf entries.

**Question 4.** Lan transfers from `ou=people` to `ou=staff`. Can you just modify Lan's `ou` attribute?

*Suggested answer:* No. You must use **Modify DN** because the parent is part of the DN; you must ensure the target parent exists and permissions are valid.

**Question 5.** A `ModifyRequest` contains two changes: updating `mail` and updating `description`. If the second part violates the schema, is the first part written?

*Suggested answer:* Under RFC 4511's atomicity requirement, **no** changes in the same request are applied when the server returns an error.

**Question 6.** Is calling `ldapTemplate.update(entity)` after changing `@DnAttribute` always equivalent to an atomic LDAP Modify DN?

*Suggested answer:* No. The ODM update path may go through `unbind` followed by `bind` when the DN changes. For renaming or moving branches, understand the API and consider calling `rename` explicitly.

## 12. Key Takeaways

- **Add** creates a new entry at a non-existent DN; requires parent, `objectClass`, mandatory attributes, and appropriate permissions.
- **Modify** changes **attribute values** of an existing entry; `ADD_ATTRIBUTE`/`REMOVE_ATTRIBUTE`/`REPLACE_ATTRIBUTE` differ, and the entire list of modifications in **one** `ModifyRequest` is atomic.
- **Delete** removes an entry, normally permitted only on **leaf entries**; deleting an entire subtree is a separate case requiring dedicated control.
- **Modify DN** changes an entry's name or position in the DIT; it can affect descendant DNs and references from groups/applications.
- Spring LDAP provides `bind`, `modifyAttributes`, `unbind`, and `rename`; ODM/repositories help work with Java objects, but **do not replace** understanding the protocol.
- Every write operation requires controlling DN, schema, ACLs, TLS, concurrency, and retries when responses are lost.

**References:**

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511) (Add, Modify, Delete, Modify DN, result codes).
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512) (entries, schema, DIT, and naming).
- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514) (DN, RDN, and escaping).
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html) (`bind`, `modifyAttributes`, `unbind`, `rename`, `create/update/delete`).
- [Spring LDAP — Basic Usage](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html).
- [Spring LDAP — Simplifying Attribute Access with DirContextAdapter](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html).
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/).
