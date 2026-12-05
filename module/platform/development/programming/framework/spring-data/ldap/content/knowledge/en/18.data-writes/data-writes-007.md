# Distinguishing Selective Updates from Full-Entry Rebind

In the **Data Writes** chapter of **SPRING_DATA_LDAP**, a user entry typically contains many attributes managed by different systems: `cn`, `sn`, `mail`, `telephoneNumber`, `description`, `memberOf`, POSIX details, and directory-server metadata. Suppose an HR application only needs to change an employee's **email**. If the application loads a partial entry, edits `mail`, and writes back **the entire entry** from an incomplete snapshot, it can lose other attributes or trigger schema/ACL errors.

In LDAP, two intents must be distinguished:

1. **Selective update (attribute-level update):** send an **LDAP Modify** containing only the modifications to perform, such as replacing a `mail` value or adding a `memberUid` value without touching the remaining values.
2. **Overwriting a binding/entry under a full-entry model:** use APIs like JNDI **`DirContext.rebind(...)`** to reattach an object along with an attribute set, or a mapper/full-entity write flow. Here the application must understand replacement semantics, which attributes are supplied, schema, ACLs, and how the provider implements it.

**The most important point:** LDAPv3 defines protocol operations such as **Add, Modify, Delete, and Modify DN**, yet **there is no standalone protocol operation named "Rebind"**. `rebind` is a **JNDI API** concept; the provider is responsible for implementing its effect using appropriate LDAP operations. Never assume `rebind` always sends one Modify command, always performs Delete then Add, always preserves identifiers, or guarantees a single transaction across every directory.

Spring Data LDAP helps map hierarchical entries to Java objects via `@Entry`, `@Id`, `@Attribute`, and `LdapRepository`. Spring LDAP `LdapTemplate` provides explicit APIs like `modifyAttributes(...)` and ODM support. **Do not infer that `repository.save(entity)` is always "PATCH a few fields" or always equivalent to JNDI `rebind`:** you must verify the write path and mapping behavior of the library version you use.

**Objective:** choose the right write approach for the business need; distinguish Replace/Add/Remove on multi-valued attributes, understand the risks of stale snapshots and rebind, avoid accidentally deleting `objectClass`/required attributes/operational metadata, handle concurrent updates and unknown timeout outcomes, and test against a real directory.

## 1. The Problem: Changing Email Without Touching Other Attributes

Suppose the directory has the entry:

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
telephoneNumber: +842839001234
description: Employee record managed by HR
```

Another application may manage `telephoneNumber`; an IAM system manages `uid` and `objectClass`. The HR API only has permission to edit email:

```json
{
  "uid": "lan",
  "newEmail": "lan.new@example.org"
}
```

What the application **wants to do**:

```text
Before:
  mail: lan@example.org
  telephoneNumber: +842839001234
  description: Employee record managed by HR

After:
  mail: lan.new@example.org
  telephoneNumber: +842839001234  (kept intact)
  description: Employee record managed by HR  (kept intact)
```

Here the requirement is strictly **replacing the `mail` value**, not "replacing all state of the entry". This is a case where **selective LDAP Modify** should be preferred.

### 1.1. Comparing intent across the two write approaches

| Question | Selective LDAP Modify | Rebind / Full-Binding Write |
| --- | --- | --- |
| What does the client send? | A list of `ADD` / `REPLACE` / `REMOVE` operations on specified attributes | An object and attribute set used to **reattach the binding**, per the JNDI/provider contract |
| Unmentioned attributes | **Not requested to change** by the modification items | **Should not be assumed preserved**; depends on rebind semantics and provider |
| Appropriate when | Updating email, phone number, adding/removing a group member | Restoring/managing an entire entry when holding a **complete, valid, owned snapshot** |
| Common risks | Overwriting the same attribute currently edited by another client | Losing unloaded fields, conflicting with schema, ACLs, or metadata |
| Wire-level specification | Explicit LDAP `ModifyRequest` | **No "LDAP RebindRequest" exists** |
| Transaction boundary | Modification items of **one LDAP Modify on one entry** are atomic by protocol | Must not be assumed to carry the same guarantee across every JNDI rebind implementation |
| LDAP permissions | Write permissions on the modified attributes and related constraints | May require broader permissions or hit additional constraints |
| Required testing | Verify both modified and unmodified attributes | Verify all attributes, DN, operational attrs, identifiers, and provider behavior |

## 2. Add, Modify, Delete, Modify DN, and Rebind at the Right Layer

LDAP is a protocol operating on **entries with DNs**. Distinguish these operations:

| LDAP Operation | Purpose | Example |
| --- | --- | --- |
| **Add** | Create a new entry at an unoccupied DN | Add `uid=mai,ou=people,...` |
| **Modify** | Add/replace/delete **attribute values** on an existing entry | Replace Lan's `mail` |
| **Delete** | Delete an entry by DN | Remove an expired test user |
| **Modify DN** | Rename RDN or move an entry in the tree per directory capabilities | `uid=lan` to `uid=lan.nguyen` |
| **Bind** | Authenticate connection identity | Bind service account before Modify |
| **Search/Compare** | Read or compare data | Look up DN by `uid` or check an attribute |

**`DirContext.rebind(...)` is a Java method in JNDI**, sitting **above** the LDAP protocol. The name "rebind" in the Java Naming API means overwriting an existing binding; it is **distinct** from an LDAP `BindRequest` used to authenticate credentials. Therefore:

- `ctx.rebind(...)` **does not mean** "re-bind the user's password".
- `LdapRepository.save(...)` **does not automatically equal** `ctx.rebind(...)`.
- `ldapTemplate.modifyAttributes(...)` explicitly expresses **LDAP Modify** intent.
- Changing an RDN/OU requires **Modify DN**, not simply modifying the `uid` attribute.

```mermaid
flowchart TD
    A["Directory update use case"] --> B{"What is changing?"}
    B -->|"One/few attributes of entry"| M["LDAP Modify\nADD / REPLACE / REMOVE"]
    B -->|"Create new entry"| N["LDAP Add"]
    B -->|"Delete entry"| D["LDAP Delete"]
    B -->|"Change DN / move"| R["LDAP Modify DN"]
    B -->|"Reattach binding per full model"| J["JNDI rebind / full-entry workflow"]
    J --> P["Provider executes LDAP operations\ndepending on implementation"]
    M --> S[("LDAP server: schema + ACL")]
    N --> S
    D --> S
    R --> S
    P --> S
```

## 3. Selective Updates with LDAP Modify

**ModifyRequest** sends the DN of the target entry along with an ordered list of modifications. The basic modification types:

| Modification Type | JNDI Constant | Meaning |
| --- | --- | --- |
| **add** | `DirContext.ADD_ATTRIBUTE` | Adds one or more values to an attribute; can create an absent attribute |
| **replace** | `DirContext.REPLACE_ATTRIBUTE` | Replaces the **value set** of the specified attribute |
| **delete/remove** | `DirContext.REMOVE_ATTRIBUTE` | Deletes specified values or the entire attribute depending on payload |

LDAP Modify operates on a single entry. Under LDAPv3 protocol semantics, a Modify containing multiple changes must be processed **in order** and **atomically for that entry**: either all changes in the request succeed, or none of the changes in that request are applied. **Do not** extrapolate this into a multi-entry, multi-HTTP-request, or cross-system transaction.

### 3.1. LDIF: Replace `mail` only

Create a change record:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
changetype: modify
replace: mail
mail: lan.new@example.org
```

Meaning: **replace the value set of `mail` alone**. In the sample entry, `cn`, `sn`, `telephoneNumber`, and `description` are not part of the modification request.

If `mail` originally held multiple values, `replace: mail` with one value will **remove the other old mail values** (per matching rules/schema) and set the new value set. This is still selective at the **attribute** level, yet it **does not** mean editing only part of a multi-valued attribute. If business rules require preserving secondary emails, design the appropriate granular modification.

### 3.2. LDIF: multiple modification items in one request

Another example:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
changetype: modify
replace: mail
mail: lan.new@example.org
-
add: description
description: HR verified contact
-
delete: telephoneNumber
telephoneNumber: +842839001234
```

In this example, `add: description` **assumes** the value `HR verified contact` does not yet exist, and `delete: telephoneNumber` assumes that phone number currently exists. If one modification item fails due to schema/ACL/duplicate value/missing value, **the entire LDAP Modify** fails and earlier items in the list are not applied.

Common errors:

- **`attributeOrValueExists (20)`:** attempted to add an already-existing value per the server's matching rule.
- **`noSuchAttribute (16)`:** attempted to delete a missing value or operate on a non-existent attribute under specific conditions.
- **`constraintViolation (19)`:** constraint violation.
- **`insufficientAccessRights (50)`:** bind account lacks the corresponding write permissions.
- **`objectClassViolation (65)`:** change leaves the entry violating schema/`objectClass`.

**Do not retry indefinitely** with the same change record when the server rejected it for data or permission reasons.

### 3.3. Deleting one value vs. deleting the entire attribute

```ldif
# Remove exactly one value from a multi-valued attribute
dn: cn=ops,ou=groups,dc=example,dc=org
changetype: modify
delete: memberUid
memberUid: lan
```

Contrast with:

```ldif
# Delete the entire memberUid attribute and its existing values
dn: cn=ops,ou=groups,dc=example,dc=org
changetype: modify
delete: memberUid
```

With `posixGroup`, `memberUid` is a username (`lan`), not a DN. On `groupOfNames`, `member` holds DNs and may be required: you cannot delete the last value if doing so leaves the entry schema-invalid. Even a single omitted line in a change record can alter the operation's meaning from "remove one member" to "delete all memberships".

## 4. JNDI: Calling Modify Instead of Rewriting the Entry

JNDI provides `DirContext.modifyAttributes(...)`. The following snippet uses a **relative DN** with a `ContextSource` whose base is `dc=example,dc=org` (if using a raw `DirContext` without a configured base, pass the appropriate full DN).

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

public final class EmployeeMailWriter {
    private final LdapTemplate ldapTemplate;

    public EmployeeMailWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void replaceMail(Name employeeRelativeDn, String verifiedMail) {
        ModificationItem change = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", verifiedMail));

        ldapTemplate.modifyAttributes(
            employeeRelativeDn,
            new ModificationItem[]{change});
    }
}
```

In this snippet:

1. `employeeRelativeDn` is the **verified DN of an actual entry** within the scope the application is permitted to edit. Never let an HTTP caller submit an arbitrary DN for direct Modify.
2. `verifiedMail` must already be **business-validated**; filter escaping does not replace email content validation.
3. `ModificationItem` specifies the exact attribute `mail` and operation `REPLACE_ATTRIBUTE`.
4. `LdapTemplate` manages contexts per Spring LDAP configuration; code does not manually open/close TCP sockets per method call.
5. A successful call does not prove the data has replicated immediately to every replica or cache.

If instead of replacing an email, the application adds **one** `memberUid` value to a POSIX group:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

public void addSupplementaryMember(Name groupDn, String validatedUid) {
    ModificationItem add = new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("memberUid", validatedUid));
    ldapTemplate.modifyAttributes(
        groupDn, new ModificationItem[]{add});
}
```

This second snippet is an **illustrative method inside an adapter with an `ldapTemplate` field**, not a standalone Java file. For multi-valued attributes, `ADD_ATTRIBUTE` appends one value without **unintentionally replacing the whole set**. On duplicate add, the server may return code 20; decide whether idempotent handling via read-back is needed.

### 4.1. Direct JNDI also has the corresponding API

If using low-level `DirContext`:

```java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

// ctx is a DirContext bound over valid TLS;
// dn is a context-appropriate DN verified by the application.
ctx.modifyAttributes(
    dn,
    new ModificationItem[]{
        new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", "lan.new@example.org"))
    }
);
```

This snippet assumes a method where `ctx` and `dn` are already available. If managing JNDI contexts manually, you must close `DirContext` and handle lifecycle exceptions/credentials properly. In Spring applications, prefer `LdapTemplate` to reduce manual resource management.

## 5. Rebind in JNDI: Intent Is Reattaching the Entire Binding

JNDI has the overload:

```java
void rebind(Name name, Object obj, Attributes attrs)
```

Under the JNDI contract, `rebind` **rebinds a name to an object/attributes, overwriting the existing binding**. With an LDAP provider, this behavior can affect many attributes on the entry depending on the supplied data and how the provider implements it. In Java Naming, it is a different API from **`modifyAttributes`**, not an equivalent syntax for "replace `mail` only".

An example to **illustrate the difference in intent**:

```java
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;

// ONLY illustrates JNDI rebind for an entry wholly owned by the application.
// Do not run on production entries managed by multiple systems.
Attributes replacement = new BasicAttributes(true);

BasicAttribute classes = new BasicAttribute("objectClass");
classes.add("top");
classes.add("person");
classes.add("organizationalPerson");
classes.add("inetOrgPerson");
replacement.put(classes);

replacement.put("uid", "lan");
replacement.put("cn", "Lan Nguyen");
replacement.put("sn", "Nguyen");
replacement.put("mail", "lan.new@example.org");

// Does not supply telephoneNumber, description, or other fields.
// The API expresses REBIND of a binding/entry, not PATCH of mail alone.
ctx.rebind("uid=lan,ou=people,dc=example,dc=org", null, replacement);
```

This snippet is **not a recommended pattern for editing an email**. It intentionally omits `telephoneNumber` and `description` to highlight the risk: a full-entry write **without full ownership or a complete snapshot** can drop data, be rejected by the server, or behave differently from expectations. On an LDAP provider, the operation may be implemented using different LDAP requests. **Never assert** that JNDI `rebind` always performs Delete then Add, always preserves `entryUUID`, or always keeps every operational attribute; verify against the actual provider/JDK/server in use.

### 5.1. Typical risks of full-entry rebind

| Risk | Illustration | Potential Consequence |
| --- | --- | --- |
| **Incomplete snapshot** | Repository only reads `uid`, `cn`, `mail` | `description` or `telephoneNumber` may not be preserved under the write flow's semantics |
| **Stale snapshot** | Loaded entry at 10:00, wrote back at 10:05 | Changes made by another client may be overwritten |
| **Required schema** | Missing required `sn`, `objectClass` | Server returns `objectClassViolation (65)` |
| **Read-only attributes** | Attempting to write `modifyTimestamp`, `entryUUID` | Server rejects due to schema or policy |
| **Restricted ACLs** | App only has permission to edit `mail` | Full-entry flow may touch permissions on other fields |
| **Multi-valued** | Group snapshot holds only one `member` | Loses other members if the whole value set is replaced |
| **RDN/DN** | Mixing a `uid` change with the old entry name | Naming violation or `notAllowedOnRDN (67)` |
| **Provider differences** | Different JNDI providers/JDKs | How commands are sent or metadata is preserved is not guaranteed identical |

### 5.2. When might rebind be considered?

Some administrative or synchronization flows need to recreate/assert **the entire state that the application truly owns** under a clear contract with the directory. When considering rebind:

1. The application is the **sole owner** of all relevant mutable user attributes.
2. The managed attribute set is fully specified per schema, including MUST/MAY and multi-valued rules.
3. **Operational/server-managed** attributes are handled separately and not blindly written back.
4. Mechanisms exist for concurrent modifications, entry identity, rename/move, and rollback/reconciliation.
5. ACLs are scoped to least privilege for the exact domain.
6. The rebind behavior of your specific **JNDI provider/Spring LDAP version** has been proven against a real directory.

Even when these conditions hold, **selective LDAP Modify is still usually easier to control** for use cases that only change a few fields.

## 6. Comparison Across Three Layers: Protocol, Spring LDAP, Spring Data LDAP

| Layer | API / Mechanism | How to Understand It |
| --- | --- | --- |
| **LDAP protocol** | `ModifyRequest` with ADD/REPLACE/DELETE | Modifies specific attributes/values of **one entry** |
| **LDAP protocol** | `AddRequest` | Creates a new entry, not a rebind |
| **LDAP protocol** | `ModifyDNRequest` | Renames RDN/moves entry, not a plain `uid` Replace |
| **JNDI** | `DirContext.modifyAttributes(...)` | Java's way to send modification items to the LDAP provider |
| **JNDI** | `DirContext.rebind(...)` | Overwrites a binding per JNDI contract; **no wire RebindRequest exists** |
| **Spring LDAP** | `LdapTemplate.modifyAttributes(...)` | Explicit way to apply controlled LDAP Modify |
| **Spring LDAP ODM** | `LdapTemplate.create(...)` / `update(...)` | Persists mapped entities; diff, lifecycle, and write mechanics depend on API/version |
| **Spring Data LDAP** | `LdapRepository.save(...)` | Saves an entity via repository mechanics; **not automatically PATCH or JNDI rebind** |

**Regardless of the API used, the LDAP server still checks DN, `objectClass`, schema, ACLs, and connection state.** Using a repository does not grant the application account permission to alter attributes it is unauthorized to write.

### 6.1. Why not equate `save` with `rebind`?

Spring Data LDAP uses Spring LDAP's ODM model and detects new vs. existing entities; `save` behavior also depends on configuration and library version. Some write paths compute or apply changes from entity mapping, whereas JNDI `rebind` has its own binding-overwrite contract.

Never write in design documents:

```text
repository.save(person) == JNDI rebind(personDN, person)
repository.save(person) == PATCH only changed Java fields
```

because **neither equality holds universally**. If you must prove out-of-scope fields are not lost, inspect data before/after `save` and, where appropriate, capture LDAP request logs in a protected test environment to observe the actual operations and attribute modifications.

### 6.2. HTTP PATCH intent does not automatically become LDAP Modify

An API `PATCH /employees/{id}/email` expresses the **business intent** to change one field, while how the application implements it determines the impact on the directory:

```mermaid
flowchart LR
    C["HTTP PATCH: change email"] --> S["Service: validate + authorize"]
    S --> A["Adapter: LDAP Modify\nREPLACE mail"]
    A --> D[("LDAP entry")]
    S -. "Should not assume" .-> R["Load old entity\nserialize full entry\nunverified rebind/save"]
    R -.-> D
```

Conversely, HTTP `PUT` does not always require JNDI `rebind`. API design and the LDAP protocol are separate layers; an API contract can be implemented with a set of LDAP Modify items if that best preserves invariants.

## 7. Designing Entities with Spring Data LDAP

Example entity for `inetOrgPerson`:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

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
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() {}
    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getCommonName() { return commonName; }
    public String getSurname() { return surname; }
    public String getEmail() { return email; }
}
```

This is an **illustrative model**, not a claim that every `inetOrgPerson` entry contains only these fields. A real entry may also have `telephoneNumber`, `description`, plugin-created attributes, additional `objectClass` values, or attributes visible only to accounts with different permissions.

`@Entry` describes the entry type/base; `@Id` maps the DN, **not an immutable UUID**; `@Attribute` describes the Java field mapping, **it does not make the field writable**. Do not assume any field omitted from the model has been deleted by the server.

### 7.1. Repositories serve queries, not every write policy

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
}
```

`personRepository.findByUid("lan")` can locate the entity, while editing an email should follow the **use case**:

1. Find the right user in the permitted namespace.
2. Verify the caller's permission to change the email.
3. Obtain the entry's **actual DN**; do not guess the DN from `uid` alone if entries can move.
4. Validate the email, schema, and related invariants.
5. Apply an LDAP Modify on `mail` alone via an adapter.
6. Re-read/reconcile as needed and write an audit entry.

The service layer can continue using the repository for lookups while using `LdapTemplate.modifyAttributes` for selective writes. This is **not** a rejection of repositories; it is choosing the right level of abstraction per operation.

### 7.2. Do not treat `objectClass` as an arbitrary overwrite field

An `inetOrgPerson` entry must satisfy its structural object class and `MUST` attributes like `cn` and `sn`. Creating an entry without `sn` can fail with code 65. "Replacing the whole entry" with only `uid` and `mail` not only drops metadata, it can also submit a **schema-invalid** entry.

Conversely, adding `posixAccount` as an auxiliary class may require `uidNumber`, `gidNumber`, and `homeDirectory` per RFC 2307. That is a **schema migration**, not editing an email; it needs a dedicated process to supply the class and its required attributes.

## 8. Null, Absent Attributes, and DTO Semantics

One source of data loss is how `null` is interpreted in Java:

```json
{
  "uid": "lan",
  "email": "lan.new@example.org",
  "phone": null
}
```

`phone=null` can have at least three **different** meanings:

1. The client omitted `phone`, and the DTO/deserializer assigned null by default.
2. The client **wants to delete** the phone number.
3. The client lacked permission to read `telephoneNumber`, so the data was not returned.

Never collapse all three cases into a single "delete LDAP attribute" behavior.

### 8.1. Designing commands with clear intent

Instead of passing an entire `PersonEntry` from HTTP into a repository, use a command containing only the fields allowed to change:

```java
public record ChangeEmployeeMail(
    String employeeId,
    String newEmail
) {}
```

For multi-field edit APIs, the input model should distinguish **field not sent**, **sent to delete**, and **sent replacement value**. This convention must be part of the HTTP/domain contract, **not** inferred from `String == null` on a partially mapped entity.

### 8.2. Risks of partial projections

When `LdapTemplate` searches with:

```text
Returning attributes: uid, cn, mail
```

`description`, `telephoneNumber`, and operational attributes are not fetched. If you build a **"complete"** entity from this result and feed it to a rebind/full-binding API, the missing fields may be interpreted as "no longer present". Even when every field is requested, ACLs may **hide** certain attributes; a client has no reliable way to assert "I hold a complete snapshot of the entire entry" without understanding permissions, schema, and server behavior.

Therefore, an adapter using a partial projection should normally only produce a **read DTO** or apply corresponding **Modify items**, never turn the result into an authoritative full-entry replacement.

## 9. Multi-Valued Attributes: Replace Whole Attribute vs. Add/Remove One Value

LDAP attributes such as `member`, `uniqueMember`, `memberUid`, `objectClass`, or multiple phone numbers/emails can hold multiple values (per schema). When modifying:

| Business Intent | Suitable LDAP Modification | What to Avoid |
| --- | --- | --- |
| Change a single email | `REPLACE mail` with valid value | Do not replace the entire entry |
| Add one POSIX member | `ADD memberUid=lan` | Do not replace the entire `memberUid` set from a stale snapshot |
| Remove one POSIX member | `REMOVE memberUid=lan` | Do not REMOVE the whole attribute if others remain |
| Add one DN to `groupOfNames` | `ADD member=<user DN>` | Do not store a username in a DN-typed `member` attribute |
| Remove one DN from `groupOfNames` | `REMOVE member=<DN>` | Check whether the group would become illegally empty per schema |
| Replace entire membership set | `REPLACE member` with **newly approved set** | Must handle lost updates and full group admin permissions |
| Change structural `objectClass` | Do not treat as normal field CRUD | Requires dedicated schema/migration workflow |

### 9.1. Lost-update example on a group

```text
T0 - ops group: memberUid = [lan, nam]
T1 - Service A reads list [lan, nam]
T2 - Service B ADDs memberUid=binh
T3 - Service A intends to swap Lan for Mai based on stale snapshot:
                 REPLACE memberUid = [mai, nam]

Result:
    memberUid = [mai, nam]
    Binh is lost even though A never intended to delete Binh
```

If A truly only intended to **remove Lan and add Mai**, an LDAP Modify containing **`REMOVE memberUid=lan`** and **`ADD memberUid=mai`** in the same request expresses the narrower intent. When a value changed concurrently, the server responds per current state; the adapter must classify the conflict rather than masking errors.

### 9.2. Multi-valued LDAP attributes have no business ordering

Never use element position in a Java `Set<String>` to decide who is "the first member". Multi-valued LDAP attributes do not guarantee ordering with business semantics. Serializing a collection in a different order **does not necessarily** mean membership changed. Compare using LDAP matching rules/schema and normalized member identifiers.

## 10. Concurrent Updates: Selective Modify Can Still Overwrite Peers

**Selective Modify shrinks the blast radius**, yet **does not automatically provide optimistic locking** for an attribute:

```text
T0: mail = lan@example.org
T1: A reads mail = lan@example.org
T2: B REPLACE mail = lan.b@example.org
T3: A REPLACE mail = lan.a@example.org
T4: mail = lan.a@example.org
```

A and B both edit `mail`; A overwrote B's value. Even with a single modification item, this is still a **lost update**. You must decide whether last-write-wins is acceptable or conflict detection is required.

### 10.1. One Modify with multiple items is atomic on a single entry

Example where business logic must update `mail` and `description` together:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

public void changeMailAndNote(Name dn, String mail, String note) {
    ModificationItem[] changes = {
        new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", mail)),
        new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("description", note))
    };
    ldapTemplate.modifyAttributes(dn, changes);
}
```

This is a method inside an adapter with an injected `ldapTemplate` field, not a standalone source file. LDAP Modify processes the modification items of **one request/entry** as an atomic unit under the protocol. However, if a service updates a user and then updates a group at **two DNs**, those are **two LDAP operations** with no automatic shared transaction.

### 10.2. Assertion Control when write-time conditions are required

If the server supports the **LDAP Assertion Control** (RFC 4528, OID `1.3.6.1.1.12`), the client can ask the server to execute the operation only if a filter condition holds when processing the Modify.

Example intent:

```text
Entry: uid=lan,ou=people,dc=example,dc=org
Assertion: (mail=lan@example.org)
Modify:    REPLACE mail = lan.new@example.org
```

If the condition fails, the server can return **`assertionFailed (122)`**. This lets you detect a class of conflicts instead of blindly overwriting. To use the real control, implement/encode it properly according to your LDAP library and server support; never pass a raw filter string directly into `BasicControl` without proper BER encoding per spec.

Other options include an application/sync-managed version attribute, a business-layer lock/coordination mechanism, or a serialized write queue. **Re-reading the entry before writing is not atomic optimistic locking** if no condition is verified at write time.

### 10.3. Read-back after Modify aids verification, not transaction guarantees

After writing, the application can search `mail` again and compare. This is useful for auditing and catching mapping bugs, though another client could still overwrite the change between those two steps. Read-back is a **point-in-time state observation**, not proof that every user sees the same value or that no race condition occurred.

## 11. Entry Rename/Move Must Use Modify DN, Not Rebind as a Shortcut

An entry:

```text
uid=lan,ou=people,dc=example,dc=org
```

needs its username/RDN changed to:

```text
uid=lan.nguyen,ou=people,dc=example,dc=org
```

This is a **DN change**, not merely `REPLACE uid`. If `uid` participates in the RDN, a standard Modify may be rejected with **`notAllowedOnRDN (67)`**. Use LDAP **Modify DN** (such as `LdapTemplate.rename(oldDn, newDn)` where supported by API/server) and handle RDN values per policy.

**Never blindly do "copy entire entry to new DN via rebind, then delete old DN".** That approach can:

- Create a new entry instead of preserving existing identity/metadata.
- Lose or alter `entryUUID`/`objectGUID` or operational attrs.
- Break DN-based group references and `memberOf` backlinks.
- Hit differing ACLs between the old and new parent DNs.
- Lack atomicity across the two entries, leaving duplicate accounts if it fails midway.

For POSIX groups, `memberUid` is a username rather than a DN; changing `uid` also requires reconciling POSIX group memberships. For DN-based groups, updating references after move/rename depends on server/plugins and provisioning workflows. Never assume the server automatically updates all references.

## 12. Operational Attributes and Schema: Do Not Write Snapshots Back Verbatim

Many directories maintain metadata such as:

```text
createTimestamp
modifyTimestamp
creatorsName
modifiersName
entryUUID
subschemaSubentry
```

These may be returned when a client requests **operational attributes** by explicit name or the `+` selector when supported by the server. Most of this metadata is directory-managed and may carry `NO-USER-MODIFICATION`.

**Never implement a flow that "searches with `*` and `+`, serializes all values, and rebinds the entire entry"** expecting the directory to accept it as a complete writable clone. The problems:

1. Operational attributes may **forbid user modification**.
2. Some values are binary or have specialized formats that cannot arbitrarily be converted to `String`.
3. Visible attributes depend on ACLs and are not guaranteed to represent the entire entry.
4. Some metadata updates automatically after Modify per server policy.
5. `MUST`/`MAY` and structural `objectClass` constraints must still hold.
6. Computed attributes like `memberOf` may be server/plugin-maintained rather than directly writable fields.

### 12.1. Boundary between read model and write model

```mermaid
flowchart LR
    A["LDAP Search"] --> B["Read DTO\nmail + viewable metadata"]
    B --> C["Application service\nvalidate + authorize"]
    C --> D["ChangeEmail command\nnewEmail only"]
    D --> E["LdapTemplate Modify\nREPLACE mail"]
    E --> F[("LDAP server: schema + ACL")]
    F --> G["Read-back / audit\nif use case requires"]
```

A read DTO can include `modifyTimestamp` for display to administrators, yet **a write command must never carry `modifyTimestamp` into a Modify request** simply because that field appeared on the read side.

## 13. Rebind Failure Cases Beyond Data Loss

| Symptom | Possible Cause | How to Identify |
| --- | --- | --- |
| Rebind rejected with code **65** | Invalid schema/`objectClass`/required attributes | Check `MUST`/`MAY` and structural class |
| Rebind rejected with code **50** | Bind principal lacks required permissions | Inspect ACLs for the right DN/attribute/operation |
| Rebind rejected with code **53** | Server rejects due to policy/state | Check server logs; do not assume ACL |
| Rebind hits code **68** | Provider/Add path targets an existing DN | Inspect actual operations and entry state |
| Modify reports code **16** | Target value/attribute to delete does not exist | Check REMOVE payload and matching rules |
| Modify reports code **20** | Value to ADD already exists | Design idempotency per intent |
| Modify reports code **67** | Directly modifying an attribute used in the RDN | Choose Modify DN if renaming |
| Post-write search misses entry | Entry moved out of base, ACL, or replication lag | Check DN, scope, identity, endpoint |
| Client read timeout | Server may have executed while response was lost | Mark outcome unknown, read-back before retry |
| Certain attributes "vanished" | Rebind/full-replace flow used an incomplete snapshot | Compare raw entry before/after in test directory |

Not every Spring LDAP exception exposes a numeric LDAP result code. Only record `result_code=50` when you have a **reliable response** from LDAP or server audit; DNS/TCP/TLS failures may **have no LDAP result code**.

## 14. Retries, Idempotency, and Consequences of Unknown Outcomes

Modifying an entry is not like sending an email: the server may finish processing the Modify right before the client loses the response. If you see a read timeout:

```text
T0: client sends REPLACE mail
T1: server executes Modify successfully
T2: connection is lost before client receives resultCode=0
T3: client sees timeout
```

At T3, **you cannot conclude with certainty that no change occurred**. The same holds for Add/Delete/Modify DN; with rebind where the provider issues multiple LDAP operations, the state can be even more complex.

### 14.1. Retry policy by operation group

| Scenario | Resolution |
| --- | --- |
| `REPLACE mail` with the exact same value when targeting one entry with no external side effects | Can be designed idempotent **at final-state level**, while still accounting for concurrency/audit/controls |
| Second `ADD memberUid=lan` | Server may return code 20; check if member is already present and handle per contract |
| Second `REMOVE memberUid=lan` | Server may return code 16; reconcile state before concluding |
| `Modify DN` lost response | Check old DN, new DN, and stable identifier before retrying |
| Rebind lost response | Re-read entry with a trusted identity, verify all required attributes and metadata |
| LDAP codes **49/50/53/65** | Generally do not blindly retry the same request |
| LDAP codes **51/52** | Can perform **bounded** retries with backoff/jitter only if safe and within deadline |

**Idempotent does not mean "cannot cause data loss".** A repeated `REPLACE mail` can overwrite another user's valid concurrent update during a race condition. For workflows requiring strong consistency, use version tokens/Assertion Control or appropriate coordination.

### 14.2. Multiple entries have no default transaction

Suppose you must:

1. Update the user's `mail`.
2. Add the user to a group.
3. Write data to an internal database.

These three steps **do not automatically share an LDAP transaction**; step 1 may succeed before step 2 or 3 fails. The application needs workflow state, auditing, idempotency keys, reconciliation, and appropriate compensation mechanisms. Never use JNDI rebind to pretend multiple changes across multiple DNs form one atomic operation.

## 15. Security: Selective Write Permissions Are a Key Boundary

LDAP ACLs can grant a service account permissions such as:

```text
service hr-writer:
    allow REPLACE mail at ou=people
    deny write userPassword
    deny write memberOf/member
    deny Delete and Modify DN
```

This is an **illustrative policy intent**, not real ACL syntax for any product. Permission configuration on OpenLDAP, Active Directory, and other servers has distinct semantics, including attribute/entry/parent-level rights.

If an application only needs to edit `mail`, grant **minimum permission to edit `mail`**. A rebind/full-entry flow may be rejected because it touches more attributes or due to how the provider executes the operation. **Never fix this by granting Directory Admin**, disabling TLS, or turning off schema validation.

### 15.1. Safe DN and filter checks

When a user selects an employee by `uid`:

- Look up the DN using `LdapQueryBuilder`/filter builders; never build raw filters like `"(uid=" + input + ")"`.
- Verify the entry belongs to the `objectClass` and OU/tenant managed by the application.
- Use the **entry's actual DN** for Modify; do not guess location from username if entries can move.
- When building DNs, use `LdapNameBuilder` to escape RDNs rather than concatenating `"uid=" + input + ",ou=people"`.
- Domain validation of email/UID is independent of filter escaping and DN escaping.
- Never allow clients to specify arbitrary attribute names or modification types; use allowlists and dedicated commands.

### 15.2. TLS, credentials, and logs

- Use **LDAPS** or **StartTLS** with verified CA/hostname before a simple Bind.
- Bind using a service account scoped to the use case; do not conflate user Binds for login authentication with service Binds for directory writes.
- Never log passwords, tokens, `userPassword`, raw filters containing personal data, or full sensitive LDIFs to centralized logs.
- For high-risk operations (Delete, Modify DN, membership changes), enforce independent authorization and auditing at the API layer.
- Classify errors based on actual operation and response; never return raw LDAP diagnostic messages exposing internal DNs/accounts to HTTP clients.

## 16. Observing and Testing the Write Path

To distinguish a selective flow from a risky full-entry write, observe the **exact operations and modified attributes**, not just that the API returned 200.

| Metric / Log Field | Example | Note |
| --- | --- | --- |
| `operation` | `modify` / `modify_dn` / `rebind_api` | `rebind_api` is an **application** branch name, not a protocol operation |
| `changed_attribute_types` | `["mail"]` | Allowlisted list of attribute types, without sensitive values |
| `outcome` | `success` / `error` / `unknown` | `unknown` when response is lost |
| `ldap_result_code` | `0`, `50`, `65`, or `unknown` | Record real code only from reliable sources |
| `duration_ms` | `38` | Measured from adapter invocation until response/timeout |
| `directory_id` | `corp-directory` | Bounded alias, never a URL containing secrets |
| `write_strategy` | `attribute_modify` / `full_entry` | Helps detect unintended full-entry write paths |

Never use DNs, UIDs, emails, phones, passwords, raw LDAP filters, or trace IDs as high-cardinality **metric labels**. Sensitive audits can store protected business identifiers in a dedicated store subject to retention and access policies.

### 16.1. Using `ldapsearch` and `ldapmodify` to verify against a test directory

First read the entry and the attributes you will monitor:

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=test-reader,ou=services,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn uid cn sn mail telephoneNumber description
```

Save the `mail` Modify LDIF to `change-mail.ldif` in an approved test environment:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
changetype: modify
replace: mail
mail: lan.new@example.org
```

Then run:

```bash
ldapmodify -x -H ldaps://directory.example.org:636 \
  -D "uid=test-writer,ou=services,dc=example,dc=org" -W \
  -f change-mail.ldif
```

**This command genuinely modifies the directory if accepted by the server.** Run only on a test LDAP server or authorized environment; never run it directly with production credentials. Re-read the entry and verify:

- `mail` updated accurately.
- `telephoneNumber` and `description` **did not change**.
- `objectClass`, `uid`, `cn`, and `sn` remain valid.
- Operational metadata updated automatically per server rules.
- A read-only account cannot perform the same Modify.

### 16.2. Integration test matrix

| Test Case | Operation | Expectation |
| --- | --- | --- |
| Replace one field | `REPLACE mail` | `mail` changes; `telephoneNumber`/`description` unchanged |
| Replace multi-valued | `REPLACE memberUid` with new set | Old values outside the new set are removed per Replace semantics |
| Add one value | `ADD memberUid=binh` | Other members remain intact |
| Remove one value | `REMOVE memberUid=lan` | Removes only Lan, not all members |
| Remove entire attribute | `REMOVE memberUid` without value | Whole attribute removed if schema/ACLs permit |
| Duplicate add | Re-ADD same `memberUid` | Server code 20 error/reconciliation; no silent duplicate |
| Remove missing | REMOVE non-existent value | Server code 16 error/reconciliation |
| Multiple changes in one Modify | Replace mail + Add description, one item violates ACL | Entire request fails with no partial change on entry |
| Incomplete client snapshot | Rebind a test entry having only `uid`, `cn`, `sn`, `mail` | Observe exactly which attributes are replaced, rejected, or retained per provider |
| Repository save | Read entry, change email, then `save` | Compare entry before/after, document library/version behavior |
| Protected RDN | Directly modify `uid` used as RDN | Distinguish code 67 from Modify DN use cases |
| Required schema | Attempt to delete `sn` on `inetOrgPerson` entry | Rejected by server per schema |
| Operational attr | Attempt to Modify `modifyTimestamp` in test | Server enforces `NO-USER-MODIFICATION`/ACL |
| Concurrent on different fields | A edits mail, B edits phone | Selective Modify does not unintentionally overwrite the other's field |
| Concurrent on same field | A and B edit mail | Clarify last-write-wins vs. Assertion Control |
| Timeout after send | Server receives Modify, client loses response | Adapter reports unknown/read-back; no blind retry |
| Two entries in workflow | Update user then update group, step two fails | No illusion of multi-entry transaction |
| Least-privilege ACL | Service only permitted to edit mail | Modify mail succeeds; writing other attributes fails |
| TLS error | Invalid truststore/hostname | No downgrade or plaintext credential transmission |
| Rename/move | Modify DN in test | DN updates cleanly; verify identifiers and references |

**Unit tests** are sufficient to verify the adapter picks the right `ModificationItem`s, validates commands, and handles exceptions. However, **integration tests** on a real directory prove how the provider handles `rebind`, schema, ACLs, atomic Modify, operational attrs, and concurrency as specified.

### 16.3. Do not assert only the modified field

A test that easily misses risk:

```java
assertEquals("lan.new@example.org", reloaded.getEmail());
```

A better test also verifies **fields that must remain untouched**:

```java
assertEquals("lan.new@example.org", reloaded.getEmail());
assertEquals(previousPhone, reloaded.getPhone());
assertEquals(previousDescription, reloaded.getDescription());
```

These are illustrative assertions in a test where `reloaded` and before-snapshot variables are declared, not a standalone Java file. For rebind/full-entry flows, add checks for `objectClass`, RDN, group memberships, and server-managed identifiers (if supported by the server).

## 17. Application Write Decision Flow

```mermaid
flowchart TD
    A["LDAP write request"] --> B{"Entry already exists?"}
    B -->|"No"| C["LDAP Add\nfull schema/MUST + ACL"]
    B -->|"Yes"| D{"Need to change DN/RDN?"}
    D -->|"Yes"| E["LDAP Modify DN\nverify references"]
    D -->|"No"| F{"App owns only a subset of fields?"}
    F -->|"Yes"| G["Selective LDAP Modify\nADD / REPLACE / REMOVE"]
    F -->|"Full entry and full contract"| H["Consider full-entry workflow\nverify rebind semantics"]
    G --> I["Concurrency guard / assertion if needed"]
    H --> I
    I --> J["Server: schema, ACL, TLS, result"]
    J --> K["Read-back, audit,\nreconcile unknown outcomes"]
```

For most profile-update APIs, the answer is **selective Modify**. Consider full-entry writes only when ownership, snapshots, and verification capabilities genuinely match the risk.

## 18. Pre-Deployment Checklist

1. **Choose the right protocol operation:** Add, Modify, Delete, or Modify DN; never call JNDI rebind just because you want an "update".
2. **Define ownership boundaries:** which application service owns `mail`, `telephoneNumber`, `member`, `objectClass`?
3. **Use dedicated commands:** never take a raw HTTP DTO/partially mapped entity to rebind an entire entry.
4. **For Modify, specify each attribute explicitly:** `REPLACE` replaces the attribute's entire value set; `ADD/REMOVE` handle specific values.
5. **Check the schema:** structural/auxiliary `objectClass`, `MUST`/`MAY`, multi-valued, RDN, and `NO-USER-MODIFICATION`.
6. **Use the real DN:** check `ContextSource` base, permitted OU/tenant, and whether the DN can change after Modify DN.
7. **Security:** verified TLS, least-privilege Bind/ACL, service-layer authorization and validation.
8. **Do not arbitrarily write operational attrs:** `entryUUID`, `modifyTimestamp`, `memberOf` have dedicated semantics.
9. **Protect concurrency:** bound last-write-wins, use Assertion Control/version policies when needed.
10. **Handle timeouts properly:** if no response arrives, outcome may be unknown; reconcile before retrying.
11. **Do not assume multi-entry transactions:** use workflows/audits/compensation.
12. **Integration test on real provider/server:** assert both changed attributes **and preserved attributes**, plus schema, ACL, and timeout errors.

## 19. Self-Check Questions

1. **Does LDAPv3 have a `RebindRequest` operation?** No. `rebind` is a Java Naming/JNDI API, not a standalone protocol operation.
2. **If you only want to update `mail`, what should you choose?** LDAP Modify `REPLACE mail`, with the right DN, validation, and ACL.
3. **Does `REPLACE memberUid` with a single value preserve the remaining members?** No. It replaces the attribute's value set, which can lose the other values.
4. **How does `REMOVE memberUid=lan` differ from `REMOVE memberUid`?** One targets Lan's value; the other targets the entire attribute.
5. **Are multiple `ModificationItem` entries in one LDAP Modify on one entry atomic?** Yes, per protocol; do not extrapolate to multi-DN transactions.
6. **Why is rebinding a snapshot with only `uid`, `cn`, `mail` dangerous?** The snapshot lacks `sn`, phone, description, metadata, or other fields, which fails full-entry/schema semantics.
7. **Does `repository.save(entity)` always call JNDI `rebind`?** Never assume so. Check the version/ODM and actual operations.
8. **Does `repository.save(entity)` automatically act as a PATCH of changed Java properties?** There is no universal guarantee of that.
9. **Does a null Java DTO field always mean the user wants to delete the attribute?** No. It could mean omitted field, lack of read permission, or deletion intent; separate them.
10. **Why can selective Modify still suffer from lost updates?** Two clients can both `REPLACE` the same attribute and overwrite each other.
11. **What does Assertion Control help with?** Requiring a condition to hold on the server when executing the operation, if supported; may return `assertionFailed (122)`.
12. **Should changing `uid` when it is part of the RDN use only `REPLACE uid`?** No. Evaluate Modify DN and naming rules.
13. **Should you fetch `*` and `+` and rebind all received data?** No. Operational attrs, ACLs, and snapshots can cause the operation to fail or be rejected.
14. **Does a read timeout after Modify prove the server made no changes?** No. The server may have already applied the change before the response was lost.
15. **What else must be tested besides email after an update?** Fields that must not change, `objectClass`, DN, and metadata/identifiers to be preserved.
16. **Is granting LDAP admin an appropriate way to avoid ACL errors during rebind?** No. Grant least-privilege permissions for the use case or choose a narrower Modify.

**Key takeaway:** **LDAP Modify** is the precise way to express **selective attribute/value changes** on an entry; `REPLACE` affects the target attribute's entire value set, while `ADD`/`REMOVE` edit single values in multi-valued attributes. **JNDI `rebind` is a binding-overwrite API, not a separate LDAP protocol operation**, and must not be used to "edit one field" from a partial snapshot. With Spring Data LDAP, never equate `save` with PATCH or rebind; choose the right adapter/`LdapTemplate` method, respect schema and ACLs, protect concurrent updates, handle unknown timeout outcomes, and **verify both modified data and data that must stay intact** on a real directory.
