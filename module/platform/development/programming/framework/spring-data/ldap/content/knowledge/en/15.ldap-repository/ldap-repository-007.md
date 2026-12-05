# Deleting Entries by Identifier or Entity

> **Chapter:** LDAP Repository  
> **Module:** SPRING_DATA_LDAP — accessing an LDAP directory service via Spring Data LDAP repositories and Spring LDAP `LdapTemplate`, mapping hierarchical entries to Java objects, understanding DNs, `objectClass`, schema, queries, CRUD, safe filters, connection security, and testing against a directory.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **`repository.deleteById(Name dn)`** from **`repository.delete(entity)`**, knowing when to delete by DN and when to read/verify the entity first.
2. Understand that **the identifier of a Spring Data LDAP entity is its DN**, represented as `javax.naming.Name`; use `LdapNameBuilder` to construct DNs relative to `ContextSource.base`.
3. Know that Spring Data LDAP inherits `deleteAllById(...)`, `deleteAll(Iterable)`, and `deleteAll()`, but **never** assume they execute as an atomic LDAP transaction.
4. Understand a crucial constraint of LDAP Delete per RFC 4511: **a standard DeleteRequest deletes only a leaf entry**, not an entire OU/subtree automatically.
5. Distinguish **deleting an entry**, **removing an attribute value**, **removing a group link**, **renaming/moving**, and **disabling an account**.
6. Handle not-found errors, insufficient permissions, non-leaf entries, and timeouts/lost responses; never blindly retry or record success without verification.
7. Design authorization, auditing, idempotency, retention, and integration tests for delete operations — especially when the directory uses replication and multiple applications share writes.

## 1. Deleting in LDAP Means Deleting an *Entry* at a DN

Suppose the enterprise test directory has the tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=linh
│   ├── uid=mai
│   └── uid=nam
└── ou=groups
    └── cn=developers
```

User entry `uid=linh`:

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

An LDAP **DeleteRequest** (RFC 4511, Section 4.8) requests deletion of **the entry at the target DN**. It differs from:

- A `ModifyRequest` removing an attribute like `description` or a `member` value;
- A `ModifyDN` renaming or moving an entry to another OU;
- A `Search` query with a filter to *find* entries;
- Changing application status so an account is no longer active;
- Deleting profile copies/caches in other systems.

For example, deleting `uid=linh,ou=people,dc=example,dc=org` **does not mean** LDAP automatically deletes SQL order rows, references inside LDAP groups, or data stored in an Identity Provider or search index.

```mermaid
flowchart TD
    A["Request to delete employee uid=linh"] --> B{"Actual intent?"}
    B -->|"Delete LDAP entry"| C["LDAP DeleteRequest by DN"]
    B -->|"Remove from group"| D["Modify member of group entry"]
    B -->|"Change OU / RDN"| E["LDAP ModifyDN"]
    B -->|"Suspend account"| F["Directory-specific status/policy"]
    B -->|"Delete business history"| G["Handle in separate owner systems"]
```

**Separate the intent before writing code.** Deleting an entry is a destructive operation; many requirements such as "employee offboarding", "revoke login", or "remove a role" should be solved with **controlled disabling/deprovisioning**, not immediate account deletion.

Reference: [RFC 4511 — Delete Operation](https://www.rfc-editor.org/rfc/rfc4511.html).

## 2. Two Core APIs: `deleteById(Name)` and `delete(entity)`

Spring Data LDAP provides `LdapRepository<T>`, which extends `ListCrudRepository<T, Name>` and thus inherits deletion methods from Spring Data Commons `CrudRepository`.

```java
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
    // deleteById(Name) and delete(DirectoryPerson) are inherited.
}
```

**The `Name` type matters:** an LDAP repository takes a **Distinguished Name (DN)** as its ID, not a `Long`, `UUID`, or standalone `uid` string.

| API | Input | Primary Intent | Watch Out For |
| --- | --- | --- | --- |
| `deleteById(Name dn)` | Known DN | Requests deletion of the entry at that DN | DN must be in scope; errors/permission issues can occur |
| `delete(DirectoryPerson entity)` | ODM entity | Deletes the entry identified by the entity | `@Id`/DN must identify the target entry; stale fields do not enforce preconditions |
| `deleteAllById(Iterable<Name>)` | Multiple DNs | Deletes by list of IDs | Do not assume atomicity or a single LDAP request |
| `deleteAll(Iterable<DirectoryPerson>)` | Multiple entities | Deletes listed entries | Can partially succeed if an error occurs |
| `deleteAll()` | None | Deletes all entities in repository scope | **Very high risk**; never use casually in production |

Spring Data LDAP Javadoc documents these methods on `SimpleLdapRepository`. The general `CrudRepository.deleteById` contract states that non-existent entities may be silently ignored. However, **do not infer from that contract that every Spring LDAP code path, version, and server produces identical results**: LDAP errors around DNs, ACLs, transport, and entity types must still be handled and tested.

Sources:
- [Spring Data LDAP — LdapRepository API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/LdapRepository.html)
- [Spring Data LDAP — SimpleLdapRepository API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/support/SimpleLdapRepository.html)
- [Spring Data Commons — CrudRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/CrudRepository.html)

### Quick API Selection

**Have the exact DN and authorization to delete that entry?** Use `deleteById(Name)`.

**Already read/verified the entity via the repository and need to delete that entry?** Use `delete(entity)`, while understanding that reading beforehand does not stop someone else from modifying the entry after the read.

**Need to delete an entire OU branch or many entries?** Do not jump straight to `deleteAll()` or `unbind(dn, true)`. Build a bulk operation plan with scope controls, rollback/compensation, authorization, and testing against a test directory.

## 3. LDAP Entity Identified by `@Id Name`

Spring Data LDAP uses **Spring LDAP Object-Directory Mapping (ODM)**. Illustrative entity:

```java
package com.example.directory.ldap;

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
public class DirectoryPerson {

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

Here **`@Entry`, `@Id`, and `@Attribute`** belong to package `org.springframework.ldap.odm.annotations`. **Do not use JPA's `jakarta.persistence.Id`**: in LDAP, identity is a DN of type `javax.naming.Name`.

`@Entry.objectClasses` describes an `inetOrgPerson` entry and its superclass chain. Per standard schema, `person` requires `cn` and `sn`; this matters when **creating/modifying** an entry. When **deleting**, a DeleteRequest does not resend attributes; the server decides whether deletion is permitted based on DN, ACLs, tree state, and current policy.

### Is `@DnAttribute` Required for Delete?

Not necessarily. For an entity **loaded from the repository** whose `@Id` field already holds the DN, that provides the target for deletion. `@DnAttribute` helps compute/build DNs from fields during ODM create/update; do not add the annotation merely because you need to delete a loaded entity.

If an entity is instantiated manually with `new DirectoryPerson()` and `dn == null`, do not treat `delete(entity)` as "delete the user whose uid matches this field". Some ODM APIs may attempt to compute a DN from `@DnAttribute`, but the application must **resolve the DN explicitly and reliably** before permitting deletion rather than relying on an identity-less object.

## 4. LDAP Configuration and Relative DNs

Spring Boot example for a **test** directory:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
```

```yaml
spring:
  ldap:
    urls: "ldap://localhost:389"
    base: "dc=example,dc=org"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
```

**This connection is for local development only.** In production, use proper LDAPS or StartTLS, verify server CA and hostname, and never send simple-bind passwords over plaintext channels. The bind account should have delete permissions **only on the required OU**, rather than full directory admin rights merely because one service deletes employees.

With `spring.ldap.base=dc=example,dc=org`:

| Component | Value |
| --- | --- |
| Full DN in directory | `uid=linh,ou=people,dc=example,dc=org` |
| Base managed by `ContextSource` | `dc=example,dc=org` |
| `@Entry.base` of `DirectoryPerson` | `ou=people` |
| Relative DN passed to repository/template | `uid=linh,ou=people` |
| Entry RDN | `uid=linh` |

**Common mistake:** passing a DN that already includes `dc=example,dc=org` to a template configured with `ContextSource.base`, causing the suffix to be appended twice. Another mistake is passing only `uid=linh`, assuming `@Entry.base="ou=people"` is automatically prepended across every method/version.

Build the **complete relative DN to the entry** following the convention of the injected `ContextSource`.

### Building DNs with a Builder, Not String Concatenation

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder
        .newInstance("ou=people")
        .add("uid", "linh")
        .build();

System.out.println(dn);  // uid=linh,ou=people
```

`LdapNameBuilder` handles name structure and escapes special characters according to DN rules. If `uid` contains commas or plus signs, **never** use:

```java
// Unsafe: data can alter the DN structure.
String dn = "uid=" + userInput + ",ou=people";
```

Distinguish **DN escaping** (RFC 4514) from **LDAP filter escaping** (RFC 4515). In a delete-by-DN operation, you handle a **DN**, rather than building a `(uid=...)` filter and "deleting everything found".

Sources: [Spring LDAP — LdapNameBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapNameBuilder.html), [RFC 4514 — LDAP Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html).

## 5. Deleting by Identifier: `repository.deleteById(Name)`

Repository:

```java
package com.example.directory.ldap;

import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
}
```

Service implementing an explicit operation:

```java
package com.example.directory.service;

import javax.naming.Name;

import com.example.directory.ldap.DirectoryPersonRepository;

import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public final class PersonDeletionService {

    private final DirectoryPersonRepository repository;
    private final PersonDeletionPolicy deletionPolicy;

    public PersonDeletionService(
            DirectoryPersonRepository repository,
            PersonDeletionPolicy deletionPolicy) {
        this.repository = repository;
        this.deletionPolicy = deletionPolicy;
    }

    public void deleteByUidRdn(String uid, String actorId) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid UID");
        }

        // Authorize by actor, target, and business rules.
        deletionPolicy.requirePermission(actorId, uid);

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        repository.deleteById(dn);
    }

    public interface PersonDeletionPolicy {
        void requirePermission(String actorId, String uid);
    }
}
```

This snippet illustrates the rule that **a service deletes only user entries in `ou=people`**. `PersonDeletionPolicy` is a business interface **the application must implement**, not a built-in class in Spring Data LDAP. When there are multiple OUs or tenants in practice, stricter policy checks beyond UID format are required.

Key points:

1. The service **does not** accept raw DNs or arbitrary OU names from HTTP callers.
2. `uid` is validated against application policy; `LdapNameBuilder` prevents RDN escaping bugs.
3. Verify API/actor permissions **before** accessing/deleting from the directory; service bind account permissions **never** substitute for end-user authorization.
4. `deleteById` returns `void`. It does not return "number of entries deleted" or "whether the entry previously existed".
5. Never call `deleteAll()` to try to "delete user with uid=linh"; that is not what that API does.

**Sample limitations:** the method above does not yet implement auditing, deletion confirmation, idempotency keys, record retention policies, or preconditions preventing deletion of a newly replaced entry at the same DN. Such requirements must be engineered for identity management environments.

## 6. Deleting by Entity: `repository.delete(entity)`

If business logic has already **found and read the entity**, you can pass the mapped object directly to the delete method.

```java
import java.util.Optional;
import javax.naming.Name;

import org.springframework.ldap.support.LdapNameBuilder;

public void removeExistingPerson(
        DirectoryPersonRepository repository, String uid) {

    Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

    Optional<DirectoryPerson> existing = repository.findById(dn);

    if (existing.isEmpty()) {
        // Not found per repository and current connection/ACLs.
        return;
    }

    DirectoryPerson person = existing.orElseThrow();

    // Once authorized and business identity is verified:
    repository.delete(person);
}
```

**Why read the entity first?** Not because LDAP DeleteRequest needs all the attributes. In the example, reading first simply allows **inspecting data** (name, business ID, management state) or enforcing administrative rules before deletion.

For instance, an admin screen requesting confirmation ("you are about to delete account Linh Nguyen") might use `findById` to fetch a summary, display it / require re-authentication, and then issue the delete command. However:

> **Read then delete are two separate operations.** The LDAP entry can change or be replaced at the same DN after your read.

`repository.delete(entity)` **does not default** to "delete only if every field currently on the server still matches the entity when read". Spring Data LDAP ODM uses the DN to identify the target; it does not automatically provide optimistic locking equivalent to SQL `DELETE ... WHERE id=? AND version=?` for every entity.

If you must ensure state still satisfies a condition at deletion time, look into **LDAP Assertion Control (RFC 4528)** on directories that support it, or a dedicated lock/coordination workflow. **Standard repository delete must not be assumed to add this assertion automatically.**

### When to Choose Which API?

| Need | Recommended Starting API | What to Control |
| --- | --- | --- |
| A job has an exact, authorized DN | `deleteById(dn)` | Valid DN; never delete subtree/root by mistake |
| Admin loaded entity and verified identity | `delete(entity)` | Entity `@Id` still holds exact DN; race window |
| Want LDAP delete without ODM | `ldapTemplate.unbind(dn)` | Does not delete entries with children |
| Have ODM entity without going through repository | `ldapTemplate.delete(entity)` | Metadata and DN; does not auto-check all fields |
| Need conditional delete if an attribute/version still matches | Low-level LDAP API with **server-supported conditional control** | Do not assume repository has compare-and-delete |
| Delete by `uid` filter across multiple OUs | **First search and inspect each DN per business rules** | Avoid deleting multiple people sharing a UID |

## 7. Deletion Operations at the `LdapTemplate` Level

Spring LDAP offers both **ODM** APIs and **DN/JNDI** APIs:

```java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "linh")
        .build();

// Delete a leaf entry by DN.
ldapTemplate.unbind(dn);

// Or with a properly identified ODM entity:
ldapTemplate.delete(directoryPerson);
```

`LdapTemplate` also has an overload:

```java
ldapTemplate.unbind(dn, false);  // Leaf entry only; fails if children exist.
ldapTemplate.unbind(dn, true);   // Can recursively delete descendants.
```

**Extremely important:** `recursive=true` should never be used just to "make sure deletion succeeds". That behavior **deletes an entire subtree** and can wipe out accounts, groups, devices, or OUs. Spring LDAP deletes subcontexts recursively on the client side; it is not an atomic LDAP DeleteRequest for the whole tree.

In identity management environments, never expose `recursive=true` from HTTP input. If deleting a branch is genuinely required, enforce a **plan, confirmation, scope limits, backup/restore, audit, and approval controls**. Even if using a server-specific tree-delete control, transaction boundaries and permissions must be verified on that server.

Documentation: [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html), [Spring LDAP — LdapOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html).

## 8. Why Can an OU with Child Entries Not Be Deleted with a Regular DeleteRequest?

An LDAP directory stores a **hierarchical tree**; an entry like `ou=people,dc=example,dc=org` can have thousands of child entries.

Per **RFC 4511**, a standard DeleteRequest applies only to a **leaf entry** — an entry **without subordinate entries**. Attempting to delete an OU that still has children typically makes the server return:

```text
resultCode = 66
notAllowedOnNonLeaf
```

Spring LDAP may translate this into `ContextNotEmptyException` or a related exception, depending on JNDI/provider. Do not mistake error 66 for a missing `sn`/`cn`; it is a structural constraint indicating **the entry is not a leaf**.

```mermaid
flowchart TD
    A["Delete target DN"] --> B{"Is DN a leaf entry?"}
    B -->|"Yes"| C{"Do ACLs and policy allow delete?"}
    B -->|"No"| D["notAllowedOnNonLeaf (66)"]
    C -->|"Yes"| E["LDAP Delete succeeds"]
    C -->|"No"| F["insufficientAccessRights (50) or other code"]
    D --> G["Do not auto-switch to recursive delete"]
```

Examples:

- `uid=linh,ou=people,...` is normally a leaf; it can be deleted if permissions allow.
- `ou=people,dc=example,dc=org` has child accounts; it cannot be deleted with a standard DeleteRequest.
- A user entry **can also have child entries** in some DIT designs depending on server/schema; do not assume every `inetOrgPerson` is always a leaf.

Deleting an entire OU branch is **a separate administrative operation**, not a routine CRUD utility on `DirectoryPersonRepository`.

Sources: [RFC 4511 §4.8 — Delete Operation](https://www.rfc-editor.org/rfc/rfc4511.html), [RFC 4511 result code 66](https://www.rfc-editor.org/rfc/rfc4511.html).

## 9. Deleting an Entry Is Not Removing an Attribute, Group Membership, or Renaming

These operations are frequently confused when implementing a "delete user" feature.

### 9.1. Only Need to Remove One Attribute?

To remove `telephoneNumber` or `description` from a user entry, use an LDAP **ModifyRequest**, not repository delete:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "linh")
        .build();

ldapTemplate.modifyAttributes(dn, new ModificationItem[] {
    new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("telephoneNumber")
    )
});
```

For a **`MUST`** attribute like `cn` or `sn` on `person`, removing the last value may be rejected with **`objectClassViolation (65)`**. That is a **schema** error on ModifyRequest, unrelated to DeleteRequest entry-deletion permissions.

### 9.2. Only Want to Remove a User from a Group?

Example:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=example,dc=org
member: uid=mai,ou=people,dc=example,dc=org
```

To ensure Linh **no longer belongs to the developers group**, modify the `member` attribute of **the group entry**. Deleting `uid=linh` may **not automatically remove** that DN from `member`. Standard LDAP does not provide SQL-style foreign-key cascades; some servers have referential integrity modules or special linked attributes, which must be verified on the actual server.

Example operation in LDIF:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
changetype: modify
delete: member
member: uid=linh,ou=people,dc=example,dc=org
```

**Watch out with `groupOfNames`:** the `member` attribute is `MUST`. Removing the **last** member value may be rejected by directories enforcing standard schema; the application must adopt an appropriate approach such as a group model permitting empty groups or a group migration policy, rather than mechanically deleting a required attribute.

**Operation ordering:** removing group links, disabling the account, deleting the entry, and updating audits may involve **multiple operations across different entries and systems**. There is no automatic shared transaction. You need a workflow with checkpoints/idempotency that handles cases where an earlier step succeeded and a later step failed.

### 9.3. Only Want to Move OUs or Rename?

Use **ModifyDN** via `LdapTemplate.rename(oldDn, newDn)` to move or rename an entry. This is not a DeleteRequest and changes the DN, which can leave references holding the old DN inaccurate if the directory does not update them.

### 9.4. Only Want to Block Sign-In?

Consider **disabling the account** according to your directory/Identity Provider policy. There is no universal `active=false` attribute across all LDAP products. Active Directory has its own mechanisms; OpenLDAP and IdPs manage status differently.

If organizational policy requires retaining accounts during an offboarding window for auditing or rollback, controlled disabling is more appropriate than immediate physical deletion. **Do not invent an `@Attribute(name="disabled")` on `inetOrgPerson` if the server schema neither defines nor permits it.**

## 10. Remaining Data After Deletion: Referential Integrity

Consider a workflow:

```mermaid
flowchart TD
    A["User leaves organization"] --> B["Lock / revoke access"]
    B --> C["Remove related memberships"]
    C --> D["Handle application data and retention"]
    D --> E{"Does policy allow entry deletion yet?"}
    E -->|"Yes"| F["Delete leaf entry by DN"]
    E -->|"No"| G["Keep entry in controlled state"]
    F --> H["Re-verify directory and downstream systems"]
```

Data that may still remain after an LDAP Delete:

| Data | Automatically Deleted by LDAP Delete? | What Must Be Done |
| --- | --- | --- |
| User entry at target DN | **Yes, if DeleteRequest succeeds** | Verify on authoritative endpoint if needed |
| `member` values in other groups | **Not by default** | Check server referential integrity and cleanup policies |
| SQL application data: orders, transactions, audits | **No** | Handle per ownership, retention, and legal rules |
| ID/profile caches in APIs | **No** | Invalidate/TTL; redact sensitive data |
| Search indexes, analytics data | **No** | Update/purge derived data per policy |
| Active sessions and issued tokens | **No** | IdP/session revocation; evaluate token expiry |
| Directory backups/snapshots | **Not immediately** | Retention and data recovery policies |
| Other LDAP replicas | **Depends on replication** | Measure lag; avoid assuming deletion completed on all nodes |

**Deleting an LDAP entry is not an automatic system-wide "right to be forgotten".** Managing personal data requires coordinating with owners of every copy, legal requirements, retention, auditing, and recovery mechanisms.

Deleting an account and later reusing the same `uid`/DN carries another risk: third-party systems still holding the old reference might mistake the new user for **the same subject**. Use stable subject IDs, disallow reuse per policy, and design clear identity lifecycles.

## 11. Is Checking Existence Before Deleting Necessary?

A common pattern:

```java
if (repository.existsById(dn)) {
    repository.deleteById(dn);
}
```

However, these are **two independent LDAP operations**. Between the check and the delete, another client could delete, rename, or replace the entry.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant L as LDAP server
    A->>L: existsById(DN)?
    L-->>A: true
    B->>L: Delete DN
    L-->>B: success
    A->>L: Delete DN
    L-->>A: Possible noSuchObject / missing handling per repository
```

Therefore:

- If **you only want the entry gone**, calling `existsById` beforehand is not strictly necessary.
- If **you need to inspect identity, legal hold status, or permissions** based on the entity, you can `findById` and check, though a race window still exists.
- If **you must guarantee deletion only while an attribute still equals an expected value**, use a server-supported precondition or dedicated coordination mechanism.
- If DNs are reused after deletion, a new subject could appear at the same DN after your read; checking only `uid` is not enough to prove it is the same person.

**Do not return HTTP `404` from an `existsById(false)` check while ignoring ACLs, lagging replicas, or directory unavailability.** For destructive operations, distinguish not-found results from unverifiable errors.

## 12. Does Delete-by-ID Mean "Idempotent"?

Regarding **desired end state**, the goal "the entry at this DN no longer exists" can be viewed as idempotent: repeating it after a successful deletion does not make the entry "more deleted". However, that **does not mean every retry is safe**.

Issues:

1. A Delete operation may have succeeded while the client **lost the response**.
2. Repositories may handle non-existent DNs per contract; lower-level APIs may receive `NameNotFoundException`/LDAP code 32.
3. The entry could be **recreated at the same DN** by another workflow; retrying then could accidentally delete the new subject.
4. Replicas may lag, so `existsById(false)` on a reader does not prove the writer deleted it.
5. Audits, downstream hooks, deprovisioning events, or user permissions may require exactly-once processing even if the entry's final state is the same.

Thus, **workflow idempotency** must rely on an **operation ID**, **stable business identity**, final state, and concurrency/retry policies — not solely on the DN.

Example status handling:

| Outcome | Meaning | Next Step |
| --- | --- | --- |
| LDAPResult `success (0)` | Server confirms requested entry deletion | Log audit; update downstream systems per policy |
| LDAPResult `noSuchObject (32)` | Target not found per server reply | Distinguish duplicate request, wrong DN, replica/ACL |
| LDAPResult `notAllowedOnNonLeaf (66)` | Entry has children | Do not auto-enable recursive delete |
| LDAPResult `insufficientAccessRights (50)` | Bind principal lacks permission | Fix ACL/role; do not retry endlessly with admin account |
| Connection drop/timeout **before response** | Delete outcome **UNKNOWN** | Reconcile against authoritative source; no blind retries |
| Read replica still shows entry | Replica may not have synced | Verify against writer/replication health |

A retry should only be issued after confirming **the exact subject**, **the right endpoint role**, and **policy authorization**. Otherwise, mark the state as "needs reconciliation".

## 13. Handling LDAP Errors During Deletion

Spring LDAP translates JNDI `javax.naming.NamingException` errors into corresponding **runtime exceptions** in `org.springframework.ldap`. LDAP result codes are vital diagnostic signals, though there is no guarantee every server maps 1-to-1 to the exact same Java exception.

| LDAP Result Code | Name/Description | Common Spring LDAP Exception | Action |
| --- | --- | --- | --- |
| **32** | `noSuchObject` | `NameNotFoundException` | Check DN, base, rename/move, ACLs/replicas |
| **50** | `insufficientAccessRights` | `NoPermissionException` | Check bind identity and delete permissions |
| **66** | `notAllowedOnNonLeaf` | `ContextNotEmptyException` or related LDAP error | Entry has children; avoid unintended recursive delete |
| **49** | `invalidCredentials` | `AuthenticationException` | Fix password, bind DN, policy; never log secrets |
| **51/52** | `busy` / `unavailable` | `ServiceUnavailableException`/other transport error | Bounded retries based on load and role |
| **53** | `unwillingToPerform` | `OperationNotSupportedException` or server-specific exception | Check directory policy, role, controls |
| **10** | `referral` | `ReferralException`/`PartialResultException` per provider | Evaluate naming context and trust boundaries |
| No response received | TCP reset, TLS, timeout | `CommunicationException` or related error | Outcome unknown; reconcile before retry |

Key exception classes:

```java
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.NoPermissionException;
import org.springframework.ldap.ContextNotEmptyException;
import org.springframework.ldap.CommunicationException;
```

Example deleting **directly by DN** when distinguishing root errors:

```java
public void deleteOneLeaf(
        org.springframework.ldap.core.LdapTemplate ldapTemplate,
        javax.naming.Name dn) {

    try {
        ldapTemplate.unbind(dn, false);
    } catch (org.springframework.ldap.NameNotFoundException ex) {
        // If the API contract requires "already absent", this may be
        // treated as an acceptable outcome after verifying scope.
        throw ex;
    } catch (org.springframework.ldap.ContextNotEmptyException ex) {
        // Never retry with unbind(dn, true).
        throw ex;
    } catch (org.springframework.ldap.NoPermissionException ex) {
        // Do not convert into 404 when this is clearly an ACL error.
        throw ex;
    } catch (org.springframework.ldap.CommunicationException ex) {
        // The server may have deleted the entry before the response was lost.
        throw ex;
    }
}
```

This snippet illustrates **the branches to classify**, not a full REST exception handler. In a real system, classify LDAP errors at the adapter layer, map them to safe business errors at the service/API layer, log a correlation ID, and never return raw `Caused by` traces containing DNs or server internals to clients.

**Compatibility note:** repository methods may handle already-deleted entities differently from `LdapTemplate.unbind`. Test against the exact **Spring Data LDAP/JNDI version and directory** used by your project.

Sources: [Spring LDAP — Exception hierarchy](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/package-summary.html), [RFC 4511 — LDAPResult](https://www.rfc-editor.org/rfc/rfc4511.html).

## 14. Bulk Delete: `deleteAllById`, `deleteAll`, and Atomicity Boundaries

When multiple accounts need deletion, Spring Data LDAP provides inherited methods:

```java
import java.util.List;
import javax.naming.Name;

List<Name> targets = List.of(
    LdapNameBuilder.newInstance("ou=people")
        .add("uid", "test-01").build(),
    LdapNameBuilder.newInstance("ou=people")
        .add("uid", "test-02").build()
);

repository.deleteAllById(targets);
```

This syntax is convenient, but **does not automatically** combine two different entries into one LDAP DeleteRequest. Standard LDAPv3 deletes entries one DN at a time with no atomicity across a sequence of DeleteRequests.

A dangerous scenario:

```text
1. Delete uid=test-01 → success
2. Delete uid=test-02 → insufficientAccessRights (50)
3. Job fails
Result: test-01 is deleted, test-02 still exists
```

Therefore, when deleting multiple entries:

1. **Generate an execution plan** listing DNs/business IDs, OUs, owners, and deletion reasons.
2. **Dry run**: query and report **which entries are expected to be affected**; never treat a dry run as a lock.
3. Require **approval** for sensitive identity data or OU deletions.
4. Set quotas per batch, concurrency, timeouts, and total entry caps.
5. Delete item by item with **checkpoints/auditing**; record successes and failures separately.
6. Reconcile post-job state on an authoritative endpoint.
7. If recovery is needed, maintain **backups/restore procedures and policies**; do not expect `@Transactional` to roll everything back automatically.

### How Dangerous Is `deleteAll()`?

`repository.deleteAll()` does not take a "single user only" filter. Scanning/fetching and deleting entities in the repository's scope can affect **vast numbers of accounts** if the configured base is broad.

In normal application services, **never expose this operation via an endpoint**. If an admin workflow requires bulk deletion, use a dedicated command with allowlisted DN scopes, idempotency/audit/approval, bounded job execution, and thorough testing. Selecting an LDAP filter **does not automatically make deletion safe**, because search results and subsequent delete commands remain separate steps.

### Recursive Delete Is Not Automatically Atomic

`ldapTemplate.unbind(dn, true)` can delete a subtree across multiple steps. If step `k` fails, some entries are already deleted while others remain intact. Never use it to simulate RDBMS `ON DELETE CASCADE`. If a server offers a custom tree-delete extension, examine that extension's own transaction, ACL, and depth guarantees.

## 15. When to Disable Instead of Physically Deleting?

In many organizations, offboarding involves **revoking access immediately**, then retaining data during a retention period before deletion.

| Action | Objective | Notes |
| --- | --- | --- |
| Lock/disable account | Prevent login or credential use | Implementation **depends on directory/IdP** |
| Revoke sessions/tokens | Stop already-issued access | LDAP Delete does not automatically revoke OIDC tokens/sessions |
| Remove groups/roles | Revoke group-based permissions | May be stale in replicas/caches |
| Move administrative OU | Categorize employee status | DN changes; references must be updated |
| Physical entry deletion | Entry no longer exists at DN | Requires policies on data retention, orphan references, backups |
| Delete/anonymize app data | Fulfill data governance requirements | Not solved by LDAP alone |

**Do not invent `@Attribute(name="disabled")` if the schema lacks it.** Active Directory, OpenLDAP, and IdPs have different disable/lock mechanisms. Consult documentation for your deployed system and identify the **authoritative source of account status**.

Even after a successful LDAP delete, issued **OIDC access tokens** may remain valid per token TTL/auth architecture, and **group caches** may not yet be invalidated. If the goal is emergency access revocation, design proper token/session/authorization revocation paths.

## 16. Replication, Failover, and Lost-Response Deletes

Suppose a directory has writer A and replica B.

```text
T0: A and B both contain uid=linh.
T1: App sends Delete uid=linh to A.
T2: A deletes successfully.
T3: TCP drops before client receives DeleteResponse.
T4: App queries B: uid=linh still appears because B has not replicated yet.
```

**At T4, the app cannot conclude "Delete did not run."** This is an **UNKNOWN** outcome requiring reconciliation, not evidence to blindly resend Delete.

```mermaid
sequenceDiagram
    participant App as Spring Boot
    participant W as LDAP writer A
    participant R as LDAP replica B
    App->>W: DeleteRequest uid=linh
    W->>W: May have deleted entry
    W--xApp: Connection lost before DeleteResponse
    App->>R: existsById(uid=linh)?
    R-->>App: true (replica lagging)
    Note over App: Outcome=UNKNOWN; reconcile on authoritative source
```

When handling this:

- Record the operation ID, DN/identity, timestamp, and reconciliation-needed status; **never store passwords**.
- Know which endpoint is **genuinely writable/authoritative** after failover.
- Check replication status and ACLs before interpreting read results.
- Avoid deleting again if **the DN may have been reused** for another identity.
- Use bounded retries/backoff, preconditions, or manual coordination for critical operations.
- When audits/retention/legal holds apply, do not treat "DeleteRequest success" as completing the entire workflow.

**Do not connect to a read-only replica to retry a delete command.** A list in `spring.ldap.urls` may try another URL when creating a context, but it does not turn a replica into a writable leader or safely replay mid-flight write operations.

## 17. HTTP REST: 204, 404, 403, or 409?

Mapping LDAP Delete to an API is an **authorization and business contract** decision; there is no universal "LDAP code X must equal HTTP Y" rule for every application.

| Scenario | Potentially Suitable HTTP Code | Considerations |
| --- | --- | --- |
| Authorized entry deleted successfully | **204 No Content** | Do not leak excess data |
| Idempotent delete when entry is already gone | **204 No Content** | Only if contract permits and LDAP errors are not masked |
| Caller authorized to know entry does not exist | **404 Not Found** | Do not disclose identities outside permitted scope |
| Caller not permitted to delete | **403 Forbidden**, or intentional `404` | Authorize before checking/deleting |
| Entry has children (`66`) | **409 Conflict** | Do not auto-enable recursive delete |
| Retention/legal hold blocks deletion | **409 Conflict** or **423 Locked** if appropriate | Business reason, not a connection error |
| LDAP server/bind unavailable | **503 Service Unavailable** or system error | Never map to 404/204 |
| Delete response lost, outcome unknown | **202 Accepted** for reconciliation workflow or appropriate transient error | Do not falsely confirm deletion |

### Minimum Steps for a Delete Endpoint

```mermaid
flowchart TD
    A["HTTP DELETE /people/{uid}"] --> B["Authenticate + authorize caller"]
    B --> C["Validate UID, tenant, and OU policy"]
    C --> D["Resolve DN via server-side rule"]
    D --> E["Legal hold / deprovision policy"]
    E --> F["LDAP Delete or workflow"]
    F --> G{"Response received?"}
    G -->|"LDAP success"| H["Audit + downstream cleanup"]
    G -->|"LDAP error"| I["Map error properly; do not mask ACLs"]
    G -->|"No / timeout"| J["UNKNOWN + reconciliation"]
```

If you are not allowed to disclose whether an account exists, do not expose a `GET /users/{uid}/exists` endpoint or distinguishable deletion responses that enable enumeration. Enforce rate limits, authentication/authorization, auditing, confirmation for sensitive actions, and least privilege for the **service bind account**.

For asynchronous `202` operations, the application must have a **real workflow** persisting status for the caller to poll; do not use 202 as a convenient placeholder without follow-up processing.

## 18. Integration Testing Against a Test Directory

**Never run failure-inducing deletion test cases against a production directory.** Use a test LDAP server with the `inetOrgPerson` schema, a dedicated fixture OU, and a bind account scoped only to test permissions.

### 18.1. Minimal LDIF Data

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=test-delete-01,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: test-delete-01
cn: Test Delete One
sn: One

dn: uid=test-keep-01,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: test-keep-01
cn: Test Keep One
sn: One
```

If the test directory already contains base `dc=example,dc=org` and the OU, **do not import duplicates**; create only the test entries. For parallel test suites, use per-test unique UIDs rather than reusing fixed DNs without fixture cleanup.

### 18.2. Direct Verification Using OpenLDAP Tools

Inspect the entry beforehand:

```bash
ldapsearch -x \
  -H ldaps://ldap-test.example.org:636 \
  -D "cn=test-writer,ou=services,dc=example,dc=org" -W \
  -b "uid=test-delete-01,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" dn uid cn sn
```

Delete a **leaf entry**:

```bash
ldapdelete -x \
  -H ldaps://ldap-test.example.org:636 \
  -D "cn=test-writer,ou=services,dc=example,dc=org" -W \
  "uid=test-delete-01,ou=people,dc=example,dc=org"
```

Or use LDIF instead of `ldapdelete`:

```ldif
dn: uid=test-delete-01,ou=people,dc=example,dc=org
changetype: delete
```

Apply the LDIF change file with `ldapmodify -f delete-test.ldif` on the test directory. `changetype: delete` in LDIF describes **deleting an entry**, unlike `changetype: modify` with `delete: mail` which removes an attribute.

**Verify afterward:** searching the deleted DN may return `noSuchObject`/no entries depending on client and ACLs; entry `uid=test-keep-01` must still remain. A good test proves **only the target entry changed**, rather than merely asserting the Java method threw no exception.

`-W` prompts for the password interactively; never put passwords on the command line or in committed files. Configure certificate trust for `ldaps://` on test tools; if using StartTLS, apply the appropriate options/configuration.

### 18.3. Integration Testing with Spring Boot and JUnit 5

Example test creating a unique test entry and deleting it via the repository. The snippet assumes `DirectoryPersonRepository` and `LdapTemplate` beans are wired to a **test directory** with write permissions.

```java
package com.example.directory.ldap;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import javax.naming.Name;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class PersonRepositoryDeleteIT {

    @Autowired
    DirectoryPersonRepository repository;

    @Autowired
    LdapTemplate ldapTemplate;

    private static Name personDn(String uid) {
        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid).build();
    }

    @Test
    void deleteByIdRemovesOnlySelectedLeafEntry() {
        String uid = "test-" + UUID.randomUUID().toString()
                .substring(0, 8);
        Name dn = personDn(uid);

        DirContextAdapter ctx = new DirContextAdapter(dn);
        ctx.setAttributeValues("objectClass", new String[] {
            "top", "person", "organizationalPerson", "inetOrgPerson"
        });
        ctx.setAttributeValue("uid", uid);
        ctx.setAttributeValue("cn", "Delete Test");
        ctx.setAttributeValue("sn", "Test");

        ldapTemplate.bind(ctx);

        try {
            assertTrue(repository.existsById(dn));
            repository.deleteById(dn);
            assertFalse(repository.existsById(dn));
        } finally {
            // Clean up fixture if an assertion fails before deletion.
            if (repository.existsById(dn)) {
                ldapTemplate.unbind(dn, false);
            }
        }
    }

    @Test
    void deleteByEntityUsesMappedDn() {
        String uid = "test-" + UUID.randomUUID().toString()
                .substring(0, 8);
        Name dn = personDn(uid);

        DirContextAdapter ctx = new DirContextAdapter(dn);
        ctx.setAttributeValues("objectClass", new String[] {
            "top", "person", "organizationalPerson", "inetOrgPerson"
        });
        ctx.setAttributeValue("uid", uid);
        ctx.setAttributeValue("cn", "Entity Delete");
        ctx.setAttributeValue("sn", "Delete");
        ldapTemplate.bind(ctx);

        try {
            DirectoryPerson person = repository.findById(dn)
                    .orElseThrow();
            assertNotNull(person.getDn());

            repository.delete(person);

            assertFalse(repository.existsById(dn));
        } finally {
            if (repository.existsById(dn)) {
                ldapTemplate.unbind(dn, false);
            }
        }
    }
}
```

**Example limitations:** no server or test profile is included automatically; you must configure embedded LDAP, Testcontainers, or an external test directory, while ensuring the base/OU exist and fixtures do not collide. If a network error happens during cleanup itself, `finally` can still throw an exception; production test suites should have reliable directory fixture isolation/recovery.

If using embedded LDAP, verify whether its implementation enforces schema, ACLs, and result codes accurately like your target directory. Tests on OpenLDAP do not automatically prove all Active Directory behaviors.

### 18.4. Additional Test Cases to Cover

| Case | Operation | What to Verify |
| --- | --- | --- |
| **T1 — Delete by DN** | Delete a leaf `inetOrgPerson` | Entry is gone, other entries remain untouched |
| **T2 — Delete entity** | `findById` then `delete(entity)` | Accurate `@Id Name`; no unintended deletion |
| **T3 — Missing DN** | Delete a non-existent DN | Contract/behavior of repository version; do not mask network errors |
| **T4 — Base DN** | Pass proper relative DN vs. full DN duplicating base | Catch wrong lookup/delete caused by base configuration |
| **T5 — Special RDN** | Test UID containing comma/plus per schema | Builder escapes properly and deletes the exact entry |
| **T6 — Non-leaf** | Try `unbind(ou=people, false)` on test OU with children | Error 66; all child entries remain intact |
| **T7 — ACL** | Read-only account invokes Delete | Insufficient-permission error; do not swap to admin credentials |
| **T8 — Stale entity** | Read entity, another client renames/deletes before delete | Race window is recognized; no assumption of optimistic locking |
| **T9 — Group references** | Delete user whose DN is in `member` | Check whether server cleans up references or not |
| **T10 — Multi-delete** | Delete two test DNs, induce error on second entry | Do not assume first entry rolls back |
| **T11 — Network** | Drop response after Delete | UNKNOWN status reconciled; no unconditional retry |
| **T12 — Replica** | Delete on writer, read immediately from reader | Lag is not misinterpreted as Delete definitely failing |
| **T13 — Retention** | User under legal hold/pending lock | Service policy blocks physical delete |
| **T14 — Authorization** | Cross-tenant caller requests delete | Rejected before touching the DN |
| **T15 — Retry after recreation** | New identity created at same DN after Delete | Workflow does not accidentally delete the new identity on retry |

### Why Mocking the Repository Alone Is Not Enough

Unit tests can verify that the service calls `deleteById` with the right DN and invokes `PersonDeletionPolicy`. However, mocks do not prove:

- RFC 4511 Delete applies only to leaves;
- LDAP ACLs/bind permissions;
- Relative DN/`ContextSource.base` composition;
- Server returns codes 32, 50, 66 as expected;
- Entry was deleted on writer or replicated yet;
- Group membership/referential integrity;
- Whether request timeouts leave an unknown outcome.

Those aspects require integration tests and fault-injection tests against a real directory in a test environment.

## 19. Common Errors When Deleting in LDAP

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `deleteById("linh")` does not compile | LDAP ID is `Name`, not `String` | Use `LdapNameBuilder` to construct DN |
| `LdapRepository<Person, Name>` wrong generic | `LdapRepository` takes only entity type | `LdapRepository<DirectoryPerson>` |
| `delete(entity)` does not know DN | `@Id` is null/wrongly imported or mapping broken | Check `org.springframework.ldap.odm.annotations.Id` |
| Delete "not found" even though entry exists | Missing `ou=people` or duplicated base DN | Review `ContextSource.base` and relative DN |
| Delete OU gives error 66 | Entry still has subordinate entries | Do not auto-switch to recursive; plan admin cleanup separately |
| Delete returns code 50 | Bind account lacks delete permission | Configure appropriate ACL/role; avoid excessive privileges |
| Delete returns code 32 | DN missing, renamed/moved, or ACL/replication effect | Check target, permissions, endpoint, and idempotency policy |
| Deleted user yet group `member` remains | Server does not auto-clean references | Build separate group membership cleanup |
| Deleted user yet token still works | Session/IdP token lifecycle is independent | Revoke sessions/claims/tokens per policy |
| Bulk delete partially succeeds | Sequence of LDAP operations is not one transaction | Checkpoints/auditing/reconciliation |
| Search from replica still shows deleted user | Replication lag | Reconcile from authoritative writer; monitor lag |
| `CommunicationException` after Delete | Response may have been lost | Do not assume rollback; workflow UNKNOWN |
| `deleteAll()` wipes out many accounts | Unscoped/unapproved bulk delete call | Restrict API access, code review, backups, and guardrails |
| Recreated same UID then retried Delete | DN was reused for another subject | Stable identities, conditional delete/idempotency |

## 20. Self-Assessment Questions

**Question 1.** Does Spring Data LDAP `deleteById` take `String uid` or `javax.naming.Name`?  
**Answer:** `Name` representing a DN relative to/compatible with `ContextSource`. `uid` is merely the value of an attribute/RDN in the example, not the entire DN.

**Question 2.** Once you have a `DirectoryPerson` entity read from the repository, which method deletes it?  
**Answer:** `repository.delete(person)`, after authorizing and confirming identity. The DN is typically taken from `@Id Name`; reading beforehand does not create automatic optimistic locking.

**Question 3.** Can you delete `ou=people` containing 500 accounts using `ldapTemplate.unbind(dn, false)`?  
**Answer:** No. Standard LDAP Delete deletes only leaf entries; the server can return `notAllowedOnNonLeaf (66)`.

**Question 4.** Does `ldapTemplate.unbind(dn, true)` mean "the server deletes the entire subtree in an atomic transaction"?  
**Answer:** No. Spring LDAP may delete recursively across multiple operations; a failure partway leaves a partially deleted state. Never use it casually to bypass error 66.

**Question 5.** Does deleting `uid=linh` guarantee `member: uid=linh,...` is removed from every group?  
**Answer:** Not by any general LDAPv3 guarantee. Check server referential integrity/modules and perform policy-driven cleanup if needed.

**Question 6.** Why is `if (existsById) deleteById` no safer against race conditions than a single delete call?  
**Answer:** Those are two separate LDAP operations; the entry may be deleted/renamed/replaced between the existence check and the delete.

**Question 7.** The app sent Delete, the server may have processed it, but TCP reset before the response arrived. What should the status be?  
**Answer:** **UNKNOWN**, requiring verification against the authoritative directory/identity and conditional retry handling rather than assuming deletion did not happen.

**Question 8.** Why might a REST API for deleting an employee need to disable the account and revoke tokens before deleting the entry?  
**Answer:** Access revocation, cache/session consistency, and retention differ from removing the LDAP entry; deleting does not immediately invalidate all tokens or downstream copies.

## 21. Pre-Deployment Checklist for Entry Deletion

- [ ] Determine whether business logic needs **Delete entry**, **Modify attribute**, **remove group membership**, **ModifyDN**, or **disable account**.
- [ ] Entity has `@Entry`/`@Id Name` from the Spring LDAP ODM package; repo is `LdapRepository<DirectoryPerson>`.
- [ ] Understand that `deleteById(Name)` and `delete(entity)` differ in **input**, and do not treat entity fields as automatic optimistic locking.
- [ ] Use `LdapNameBuilder` to construct relative DNs matching `ContextSource.base` and OU/tenant allowlists.
- [ ] HTTP caller is authenticated and specifically authorized; service bind account has least privilege.
- [ ] Never accept raw DNs or a recursive flag from uncontrolled input.
- [ ] Confirm the target is a **leaf entry**; never use recursive delete to dodge `notAllowedOnNonLeaf (66)`.
- [ ] Never call `deleteAll()` on a business endpoint; bulk deletes require scope, approval, quotas, and checkpoints.
- [ ] Handle group references, IdP/sessions/tokens, SQL/cache/search-index copies, and retention.
- [ ] When deleting by read entity, account for the **race** between read and delete; add preconditions/coordination if needed.
- [ ] Distinguish missing DN, ACL errors, server errors, network/timeout errors, and UNKNOWN outcomes.
- [ ] Never retry Delete after a timeout if the DN could be reused for another subject.
- [ ] Target an authoritative writer endpoint; measure replication lag before verifying on readers.
- [ ] Never assume JDBC/JPA `@Transactional` rolls back LDAP operations across multiple entries.
- [ ] Include audit logs, correlation IDs, PII redaction, backups/restore, and reconciliation plans for deletions.
- [ ] Run tests for delete-by-DN/entity, missing DN, non-leaf OU, ACLs, group references, concurrency, and failover against a **test directory**.

## References

- [Spring Data LDAP — LdapRepository API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/LdapRepository.html)
- [Spring Data LDAP — SimpleLdapRepository API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/support/SimpleLdapRepository.html)
- [Spring Data LDAP — Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [Spring Data Commons — CrudRepository.deleteById/delete](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/CrudRepository.html)
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP — LdapTemplate Javadoc (delete, unbind, rename)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — LdapOperations Javadoc (unbind recursive)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html)
- [Spring LDAP — LdapNameBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapNameBuilder.html)
- [Spring LDAP — Exception hierarchy](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/package-summary.html)
- [RFC 4511 — LDAPv3, Section 4.8 Delete Operation and result code 66](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html)
- [RFC 4514 — Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html)
- [RFC 4519 — Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html)
- [RFC 2798 — inetOrgPerson](https://www.rfc-editor.org/rfc/rfc2798.html)
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528.html)
- [OpenLDAP — LDAP Result Codes](https://openldap.org/doc/admin25/appendix-ldap-result-codes.html)
