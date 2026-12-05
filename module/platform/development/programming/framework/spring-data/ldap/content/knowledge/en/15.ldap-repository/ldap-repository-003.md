# Identifying Entries by `Name` and CRUD Method Contracts in LDAP Repository

## 1. Why Is an LDAP ID Different from a Relational Database ID?

In **Spring Data LDAP**, each entry in a directory service has a **Distinguished Name (DN)** identifying its position in the tree. An entry also has a set of attributes such as `uid`, `cn`, `sn`, `mail`, `member`, along with `objectClass` values that define its structure and schema. Repositories allow accessing entries as Java objects, but unlike a relational table with a `Long` or UUID primary key, **the canonical identifier of an entry is its DN**.

Consider the directory tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=alice
│   │   ├── objectClass: inetOrgPerson
│   │   ├── uid: alice
│   │   ├── cn: Alice Nguyen
│   │   └── sn: Nguyen
│   └── uid=bob
│       ├── uid: bob
│       ├── cn: Bob Tran
│       └── sn: Tran
└── ou=groups
    └── cn=reviewers
```

Alice's full DN is:

```text
uid=alice,ou=people,dc=example,dc=org
```

Here `uid=alice` is the **Relative Distinguished Name (RDN)** of the entry relative to its parent entry `ou=people,...`. Having only the attribute `uid=alice` does not necessarily uniquely identify the entry across the entire directory: another entry could also have `uid=alice` under `ou=contractors`. Therefore, when calling `findById`, `deleteById`, or receiving `@Id` in the Spring Data LDAP model, **the ID is the DN**, not the value of a single attribute.

| Concept | Example | Role |
| --- | --- | --- |
| Business attribute | `uid=alice`, `mail=alice@example.org` | Used for searching/filtering and business logic; not necessarily unique across the whole directory |
| RDN | `uid=alice` | Identifies the entry relative to its parent entry |
| Full DN | `uid=alice,ou=people,dc=example,dc=org` | Identifies the entry's position in the directory |
| `javax.naming.Name` | `new LdapName("uid=alice,ou=people")` | Java type representing a DN for repository/ODM use |
| Repository ID | `Name`, via the `@Id` property | Identifying key for the CRUD contract |

**Goal:** understand why Spring Data LDAP uses `javax.naming.Name`, how DNs map to entities, the actual CRUD contract, and how to avoid errors when creating, updating, deleting, or renaming a DN.

## 2. `javax.naming.Name`, `LdapName`, and Relative DNs

### 2.1. Key Java Types

`javax.naming.Name` is an interface representing a hierarchical name in JNDI. `javax.naming.ldap.LdapName` is an implementation suited to LDAP DN syntax; Spring LDAP's `LdapNameBuilder` helps build DNs component by component and escape values.

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.springframework.ldap.support.LdapNameBuilder;

Name aliceDn = new LdapName("uid=alice,ou=people");

// Use builder with user-supplied values:
String inputUid = "alice";
Name safeDn = LdapNameBuilder
        .newInstance("ou=people")
        .add("uid", inputUid)
        .build();
```

Both variables represent the relative DN `uid=alice,ou=people`. The builder allows passing RDN values containing special characters such as commas or escape characters without constructing an invalid DN syntax. You still must validate **business rules** for `uid` (length, allowed character set, permitted OU scope); escaping only guarantees syntax.

Do not construct DNs directly with:

```java
// Do not use with untrusted input:
String dn = "uid=" + inputUid + ",ou=people";
```

With values containing commas, `=`, `+`, special characters, or separators, string concatenation can produce an invalid DN or cause data to be interpreted as another name component.

### 2.2. How Does `ContextSource` Base DN Affect This?

Suppose `LdapContextSource` is configured as:

```yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
```

DNs passed into `LdapTemplate`/LDAP repositories are typically **relative to the base `dc=example,dc=org`**, for example:

```text
uid=alice,ou=people
```

While the actual DN on the server is:

```text
uid=alice,ou=people,dc=example,dc=org
```

APIs can follow relative DN conventions according to `ContextSource`; do not append `dc=example,dc=org` when the base is already configured, as doing so easily creates an incorrect path. When changing `ContextSource.base` or configuring multiple directories, inspect all input DNs. A DN string that works in application A may not have the exact same meaning in application B.

**A DN is not an immutable ID:** moving Alice from `ou=people` to `ou=contractors` changes the DN. From the repository's perspective, that is an **entry rename/relocation**, not just editing a text field.

## 3. ODM: Marking the DN with `@Id`

Spring Data LDAP uses Spring LDAP's Object-Directory Mapping (**ODM**). An entity needs `@Entry` and an `@Id` field of type `javax.naming.Name` or one of its implementations.

Pay attention to the exact imports:

```java
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
```

**Do not use** `org.springframework.data.annotation.Id` or `jakarta.persistence.Id` for LDAP ODM entities. They belong to different mapping mechanisms and cannot replace `org.springframework.ldap.odm.annotations.Id`.

### 3.1. Illustrative Entity

Suppose user entries are stored directly under `ou=people`. To create a new entry when no DN exists yet, the `uid` field can use `@DnAttribute(index = 0)` to form the RDN directly beneath the `@Entry` base.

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
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    @DnAttribute(value = "uid", index = 0)
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String value) { this.commonName = value; }

    public String getSurname() { return surname; }
    public void setSurname(String value) { this.surname = value; }

    public String getEmail() { return email; }
    public void setEmail(String value) { this.email = value; }
}
```

Explanation:

- **`@Entry`** declares the branch holding entries and the `objectClass` values to map/create. The class list must match the actual server's schema and inheritance.
- **`@Id Name dn`** holds the DN to read, update, and delete the right entry. A DN does not turn into a `Long` or UUID.
- **`@DnAttribute(..., index = 0)`** declares an RDN component so ODM can compute the DN when creating a new entry with `dn == null`. In a single-level example, `uid` forms the RDN under `ou=people`.
- **`@Attribute(name = "uid")`** indicates `uid` must also be stored as an LDAP attribute. `@DnAttribute` by itself does not exempt attribute mapping; the schema must accept the chosen mapping.
- **`cn` and `sn`** are required attributes under the common `person`/`inetOrgPerson` schema. Do not attempt to `save` without them.
- **`mail`** is an optional attribute in many schemas; the entity/mapper must handle missing values.

Examples may need adjustments to `@DnAttribute` if entries sit deeper across multiple OUs, if the RDN is not `uid`, or if the directory uses a custom schema. If the ID configuration is incomplete, ODM may fail to derive a DN when creating an entry and throw an error; do not assume `save` generates a random DN like a database key generator.

### 3.2. `@DnAttribute` Can Affect Identity

In the example, the `uid` field is both an LDAP attribute and part of DN computation. If you call `person.setUid("alice2")` and update, the path computed from `@DnAttribute` may differ from the original DN. Some ODM update paths may perform an entry move/recreate depending on configuration; this should not be treated as a plain attribute edit.

For business logic that only wants to update `mail`, leave `uid` unchanged. For business logic that changes an RDN or moves between OUs, design a dedicated DN-change workflow using **ModifyDN/rename**, checking effects on group memberships and DN references in other entries.

## 4. Declaring `LdapRepository<T>` and the CRUD Contract

Once the entity has appropriate ODM mapping, a repository can be declared:

```java
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    // Attribute-based finder methods can be added here.
}
```

`LdapRepository<PersonEntry>` defines the ID type as **`javax.naming.Name`**. In current Spring Data LDAP versions, it extends `ListCrudRepository<PersonEntry, Name>` and CRUD methods from `CrudRepository`.

Another basic declaration is:

```java
import javax.naming.Name;
import org.springframework.data.repository.CrudRepository;

public interface BasicPersonRepository
        extends CrudRepository<PersonEntry, Name> {
}
```

If you want to use LDAP-specific methods taking `LdapQuery`, prefer `LdapRepository<T>` over `CrudRepository<T, Name>`. A **wrong ID type** such as `CrudRepository<PersonEntry, Long>` is incompatible with LDAP ODM.

Repository scanning can be enabled via `@EnableLdapRepositories` if the application does not already have an appropriate auto-configuration mechanism. `LdapTemplate`/`ContextSource` configuration and LDAP URLs must be completed before running examples; avoid hardcoding bind passwords in source code.

### Contract of Each Method

| API | Typical Return/Type | What to Understand in LDAP |
| --- | --- | --- |
| `save(entity)` | Returns the saved entity | Picks create or update path based on entity/ID state; not an unconditional UPSERT |
| `saveAll(entities)` | `List<T>` in current `LdapRepository` versions | Multiple operations; does not create a single atomic LDAP transaction across all entries |
| `findById(Name dn)` | `Optional<T>` | Looks up an entity by **DN**, not `uid` or `mail` |
| `existsById(Name dn)` | `boolean` | Checks existence at query time; does not lock the entry against concurrent modification/deletion |
| `findAll()` | `List<T>` | Iterates over entries of the entity type by mapping/base; can be resource-intensive |
| `findAllById(Iterable<Name>)` | `List<T>` | May omit entries not found; return order is not guaranteed |
| `count()` | `long` | Counts entries of the entity type found by the repository, not rows in an SQL table |
| `deleteById(Name dn)` | `void` | Deletes by DN; requires delete permissions and must obey directory constraints |
| `delete(entity)` | `void` | Uses the mapped entity's identifier to delete |
| `deleteAll()` | `void` | Can affect the entire set of entries managed by the repository; must be safeguarded |
| `findOne(LdapQuery)` | `Optional<T>` | Searches by filter; may fail if more than one entry matches |
| `findAll(LdapQuery)` | `List<T>` | Searches using the specified filter, base, and scope |

CRUD methods inherit general rules from **Spring Data Commons**: ID/entity parameters must not be `null` where the API forbids it, `findById` returns `Optional.empty()` when not found, `findAllById` may return fewer elements than the input ID list, and the return value of `save` should be retained for further use. Connection, schema, permission, or LDAP operation errors may still be translated into appropriate Spring `DataAccessException` subclasses; not every failure turns into an empty list or `false`.

> **Note on `deleteById`:** the current `CrudRepository` contract allows ignoring non-existent IDs. However, the application must still handle other errors such as connection loss, insufficient permissions, or directory policy violations; do not treat it as a guarantee that every delete succeeded.

### Guarantees Not to Infer from the Word "CRUD"

`CrudRepository` is a **programming interface**; it does not turn LDAP into a relational database. Do not implicitly assume:

- LDAP's `save` is SQL `INSERT ... ON CONFLICT UPDATE`.
- All items in `saveAll` commit/roll back together like a database transaction.
- `@GeneratedValue`, auto-increment sequences, or integer primary keys exist.
- A read-then-update cycle is isolated from all other clients.
- `findAll()` supports sorting/pagination via `Pageable` like JPA. Spring Data LDAP documentation notes that LDAP repositories do not support paging and sorting in the common way other repositories do; for large or specialized needs, use `LdapTemplate` and LDAP server controls.

## 5. CRUD Operations on a User

Service example using `PersonRepository`, assuming:

- `ContextSource.base = dc=example,dc=org`.
- Parent `ou=people,dc=example,dc=org` already exists.
- The server accepts the `inetOrgPerson` schema with the mapped attributes.
- The bind account has appropriate read/add/modify/delete permissions.
- The environment uses LDAPS or StartTLS with verified server certificates.

### 5.1. Create: Creating a New Entry with ODM-Computed DN

```java
import org.springframework.stereotype.Service;
import javax.naming.Name;
import javax.naming.ldap.LdapName;
import java.util.Optional;

@Service
public class PeopleService {
    private final PersonRepository repository;

    public PeopleService(PersonRepository repository) {
        this.repository = repository;
    }

    public PersonEntry create(
            String uid, String commonName,
            String surname, String email) {

        PersonEntry person = new PersonEntry();
        person.setUid(uid);
        person.setCommonName(commonName);
        person.setSurname(surname);
        person.setEmail(email);

        // dn == null. @DnAttribute(index = 0) will use uid
        // to determine the DN of the new entry under ou=people.
        PersonEntry saved = repository.save(person);
        return saved;
    }

    public Optional<PersonEntry> getAlice() throws Exception {
        Name id = new LdapName("uid=alice,ou=people");
        return repository.findById(id);
    }
}
```

In the example, `create("alice", "Alice Nguyen", "Nguyen", "alice@example.org")` expects to create an entry with full DN `uid=alice,ou=people,dc=example,dc=org`. If this entry already exists, creation may fail with **entryAlreadyExists**; if the parent does not exist, it may fail with **noSuchObject**; if `sn` is missing, the schema may reject it.

**Important:** the creation path of `save` depends on the *new entity* detection mechanism. For ordinary entities, a `null` DN ID is the usual indicator treating the entity as new. If you manually assign a non-`null` `dn` to an instance that has never been persisted, the repository may treat it as an existing entity and take the update path. Therefore, `save` should not be thought of as "insert if absent, update if present" in every case.

If the application **must** create an entry at an explicitly specified DN, design the creation path via `LdapTemplate.create(...)` with proper ODM, or use an intentional new-state detection mechanism. Do not work around this by calling `existsById()` and then deciding on `save`: between two requests, another client can still create a duplicate DN.

### 5.2. Read: Reading the Exact DN and Handling `Optional`

```java
import org.springframework.ldap.support.LdapNameBuilder;

public PersonEntry requirePerson(String uid) {
    Name relativeDn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

    return repository.findById(relativeDn)
            .orElseThrow(() ->
                new IllegalArgumentException("User not found"));
}
```

The input `uid` is placed into an **RDN value**, never concatenated directly into an LDAP filter string or DN. This method checks a specific DN; it is not a search query `(uid=<input>)` across all OUs.

`findById` returns `Optional.empty()` when no matching entry exists. However, if the server is unreachable, the TLS certificate is invalid, or the bind account lacks permissions, you must distinguish the corresponding exceptions rather than collapsing all errors into HTTP 404.

If the business logic only knows `uid` and users may live in multiple branches, use an attribute query with a **safe** base DN, scope, and filter, then handle cases where multiple DNs share the same `uid`.

### 5.3. Update: Keeping the DN Unchanged, Changing Attributes

```java
public PersonEntry changeEmail(String uid, String newEmail) {
    PersonEntry person = requirePerson(uid);

    // Do not change uid because uid participates in forming the RDN.
    person.setEmail(newEmail);

    // Entity already has a DN from the read; updates the existing entry.
    return repository.save(person);
}
```

This behavior is tied to **the DN of the retrieved entity**. If the entry was deleted before `save`, the update may fail instead of automatically recreating it. If someone else modified the same attribute between `findById` and `save`, a *lost update* can occur. Basic CRUD repositories do not automatically guarantee JPA-style optimistic locking across all LDAP servers.

`save` can synchronize the object's **mapped attributes** with server data. Do not pass a DTO containing only `mail` and DN while leaving required/other attributes `null` as a full entity to save, as the mapping/update mechanism may cause unintended attribute modifications. The safe pattern is to read the existing entity, update desired fields, verify schema rules, and save; when needing to change **a single** value of a multi-valued attribute, `LdapTemplate.modifyAttributes(...)` with `ADD_ATTRIBUTE`/`REMOVE_ATTRIBUTE` may be more appropriate.

### 5.4. Delete: Deleting an Entry by DN

```java
public void removePerson(String uid) {
    Name relativeDn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

    repository.deleteById(relativeDn);
}
```

Deleting an LDAP entry does not mean "cascade deleting" every group referencing that DN. For `groupOfNames`, `groupOfUniqueNames`, and similar schemas, the application may need a separate workflow to update `member`/`uniqueMember` on **other entries**. An LDAP server may also refuse to delete an entry that still has child entries or is restricted by policy.

Therefore, you should:

1. Verify the requester's permission to delete and ensure the DN belongs to an allowed branch.
2. Check group references and business rules; do not assume arbitrary deletion is permitted.
3. Call `deleteById` only with a validated DN.
4. Read back/reconcile results when needed; record an audit log per policy.

Do not use `deleteAll()` in single-user operations because that API has a very broad scope.

## 6. Changing `uid`, Renaming, and Moving Are Identity Changes

Suppose Alice moves from:

```text
uid=alice,ou=people,dc=example,dc=org
```

to:

```text
uid=alice,ou=contractors,dc=example,dc=org
```

This is a **DN** change. If the group `cn=reviewers,ou=groups,...` contains a `uniqueMember` attribute with the old DN, those references also need to be checked/adjusted per server policy. A single `repository.save(person)` does not automatically resolve updating every related entry.

LDAPv3 provides the **ModifyDN** operation to rename an RDN or move within the tree when permitted by the server. Spring LDAP provides the appropriate rename API:

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.springframework.ldap.core.LdapTemplate;

public void moveToContractors(LdapTemplate ldapTemplate) throws Exception {
    Name oldDn = new LdapName("uid=alice,ou=people");
    Name newDn = new LdapName("uid=alice,ou=contractors");

    ldapTemplate.rename(oldDn, newDn);
}
```

The DNs in the example are relative to the base `dc=example,dc=org`. Before calling, verify that the target OU exists, ModifyDN permissions, schema constraints, impact on referencing entries, and the specific LDAP server's behavior. Under some ODM configurations, modifying a `@DnAttribute` field may trigger a move/rename during update, but do not rely on that behavior without testing against your actual server/version.

Do not alter an entity's `@Id dn` and assume the LDAP server will interpret it as a safe rename operation. You must choose the **rename API**, group migration policy, and dedicated error handling for rename workflows.

## 7. Common Misconceptions in the CRUD Contract

### 7.1. Having a DN Does Not Mean the Entry Exists

A `Name` object is merely a valid name; it does not prove the entry exists. With `save`, the distinction between *new entity* and *existing entity* determines the execution path; with `findById`, `existsById`, and `deleteById`, the outcome still depends on what the server returns given current state and ACLs.

```text
Valid Name id created
       |
       +--> findById(id)      -> Optional<PersonEntry>
       +--> existsById(id)    -> boolean
       +--> deleteById(id)    -> delete request at DN
       +--> save(entity)      -> create/update branch based on entity state
```

Do not use an `existsById()` result from seconds ago as a transaction lock. Under concurrent writes, two clients can both observe `false`, both attempt to create the DN, and one may be rejected due to a duplicate DN.

### 7.2. Do Not Equate `Name` with `String`, UID, or UUID

| Programming Mistake | Consequence | Fix |
| --- | --- | --- |
| Repository declares ID as `Long`/`UUID` | Does not match LDAP ODM identity | Use `LdapRepository<T>` or `CrudRepository<T, Name>` |
| Calling `findById("alice")` | Wrong parameter type and wrong DN semantics | Build a `Name` such as `uid=alice,ou=people` |
| Building DN via string concatenation from input | Invalid DN syntax/escaping or unintended branch | Use `LdapNameBuilder`/`LdapName` and validate allowed OUs |
| Using `@Id` from Spring Data/JPA | ODM fails to recognize LDAP metadata | Import `org.springframework.ldap.odm.annotations.Id` |
| Treating `uid` as a global identifier | Duplicate UIDs across OUs and ambiguous identity | Distinguish attribute search from DN lookup |
| Changing `uid` without considering DN | May cause computed DN to differ from old DN, impacting references | Design rename/move with testing |
| Passing full DN into an API using a relative base | May double-append the base or search the wrong location | Standardize DN conventions with `ContextSource` |
| Treating `saveAll` as one transaction | May stop partway after some entries are written | Design retries/compensation/reconciliation by state |
| Calling `findAll` on a very large tree | High memory usage, exceeds server size/time limits | Search with filter/scope, limit results, and page with suitable controls |

### 7.3. `Name` and DN Reference Values Inside Attributes

A DN can be an **attribute value** of another entry:

```text
dn: cn=reviewers,ou=groups,dc=example,dc=org
objectClass: groupOfUniqueNames
uniqueMember: uid=alice,ou=people,dc=example,dc=org
```

In this case, the `Name` of the group entry is `cn=reviewers,ou=groups` (assuming base `dc=example,dc=org`); `uniqueMember` is a **multi-valued attribute holding member DNs**. These are two distinct concepts:

- **`@Id Name dn`:** identifier of **the group entry itself**.
- **`Set<Name> members` mapped to `uniqueMember`:** DNs **referencing** other entries.

Do not assume deleting/renaming Alice will automatically update `uniqueMember` on every server. Some directories have referential integrity plugins, but that is a vendor/server configuration, not a general guarantee from `CrudRepository`.

## 8. Transaction, Concurrency, and Security Limitations

### 8.1. One LDAP Operation Does Not Create a Multi-Entry Transaction

An LDAP `Modify` request can update multiple attributes on **the same entry** atomically per protocol rules, but `saveAll` or a "update user then update group" workflow consists of multiple requests. If the second request fails, the first request may already be persisted.

Similarly, creating via `save` and then adding the DN to a group via `modifyAttributes` are two separate entry modifications. When business logic requires consistency, define target states, handle partial failures, verify state after errors, and use server-supported transaction mechanisms if available.

### 8.2. Concurrent Overwrites

With a `findById` → update `email` → `save` workflow, another client can modify the entry between the two steps. Merely having the exact DN does not provide *optimistic locking*. You may need the LDAP Assertion Control (RFC 4528), custom versioning rules, and retry strategies if supported by server/client. Avoid overwriting multi-valued attributes with stale snapshots when only adding/removing one value; consider `LdapTemplate.modifyAttributes(...)`.

### 8.3. Access Permissions and DN Control

- Connect via **LDAPS or StartTLS** with verified certificates. Never put bind passwords in source code.
- Grant the bind account only the necessary read/write permissions on relevant OUs. ACLs may allow reading while denying modification/deletion.
- Do not let users input arbitrary DNs and execute `deleteById` across the entire directory. Restrict valid branches and verify business authorization.
- When querying by `uid`, `mail`, or name, use Spring LDAP's builder/filter escaping (`LdapQueryBuilder`, `EqualsFilter`); **LDAP filter escaping differs from DN escaping**.
- Do not log entire entities/sensitive attributes. Audit the DN, operation type, and outcome per security policy.
- If the directory has multiple replicas, a successful write on node A does not guarantee an immediate search on node B will see the new result.

## 9. Testing the CRUD Contract Against a Test Directory

Test with an LDAP server whose schema, permissions, and base DN resemble the production environment; do not only mock the repository.

| Scenario | Prepared Data | Expected Verification |
| --- | --- | --- |
| Create with `dn == null` | Valid `uid`, `cn`, `sn`, parent OU exists | New entry has correct DN; `@Id` updated if ODM computes DN |
| Create duplicate DN | `uid=alice,ou=people` already exists | Creation reports an error, no second entry created |
| Read existing ID | Call `findById(Name)` with relative DN | Retrieves exact entity and attributes |
| Read non-existent ID | Valid DN with no entry | `Optional.empty()` per repository contract |
| Same UID across two OUs | Two entries with different DNs sharing `uid` | `findById` distinguishes DNs; search may return multiple entries |
| Update `mail` | Read entity, change mail, save | DN stays unchanged, attribute updated |
| Change `@DnAttribute` | Change value participating in DN | Observe ODM/LDAP behavior; do not assume attribute-only edit |
| Delete by DN | Entry exists with delete permission | Entry is deleted; check group references |
| Delete without permission | ACL denies deletion | Appropriate exception; do not interpret as success |
| `saveAll` with one failing entry | List of multiple entities, schema/ACL error in the middle | Do not assume rollback of already processed entries |
| Two clients updating same entry | Interleaved read/modify/write | Detect and define policy for handling lost updates |
| Wrong base DN | Pass full DN into ContextSource that already has base | Verify failure and fix DN convention |

You should verify **actual state in the directory after each operation** via an independent lookup or an LDAP tool (`ldapsearch -s base`) using an account with matching permissions. A test that only checks `save(...)` throws no exception without re-reading the DN/attributes can miss mapping bugs.

### Hands-On Exercise

Create the `PersonEntry` entity for OU `ou=people` and repository `PersonRepository`. Perform the following in order:

1. Create Alice with `dn == null`, `uid=alice`, `cn=Alice Nguyen`, `sn=Nguyen`; observe the DN after `save`.
2. Read Alice using `findById(new LdapName("uid=alice,ou=people"))`.
3. Update `mail`, call `save` again, and re-read to confirm **the DN did not change**.
4. Try looking up DN `uid=alice,ou=contractors`; explain why the result differs from searching by `uid` across multiple OUs.
5. Try `deleteById` on the safely created DN; re-read to verify.
6. Discuss what happens if Alice is a member of a group where `uniqueMember` stores the old DN.

## 10. Self-Check Questions

1. Why is `uid=alice` not always a unique identifier in an LDAP directory?
2. Why must the repository ID type be `javax.naming.Name`, and which `@Id` annotation must be imported?
3. How do `@Id` and `@DnAttribute` differ? When does `@DnAttribute(index = 0)` help compute the DN?
4. When a new entity already has `dn` assigned before `save`, why should you not assume it will be created as new?
5. How does `findById(Name)` differ from a search method using filter `(uid=alice)`?
6. Why does `saveAll(...)` not guarantee multi-entry atomicity?
7. When `uid` participates in forming the RDN, how can changing `uid` affect other entries?
8. Why is `existsById` insufficient to prevent two clients from concurrently creating the same DN?
9. To move a user between two OUs, which LDAP operation is appropriate and what must be checked?
10. Why do LDAP repositories not automatically support `Pageable`/`Sort` like some database repositories?

## 11. Summary

**The DN is the identifier of an LDAP entry**, so **`Name` is the ID type of a Spring Data LDAP repository**. Declare entities with `@Entry`, Spring LDAP ODM's `@Id`, and matching attributes/schema; use `@DnAttribute` when forming an RDN. CRUD repositories let you work with Java objects while still obeying LDAP rules: `save` depends on entity state, `findById` and `deleteById` take a DN, changing a DN is a rename/move, and multiple requests do not automatically form one transaction.

In real deployments, standardize the base DN, construct DNs safely, control permissions, verify state after operations, and test against a real directory. These practices ensure the repository model accurately reflects the **LDAP tree structure** rather than inadvertently carrying JPA/SQL assumptions into a directory system.

### References

- [Spring Data LDAP Reference — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html).
- [Spring Data LDAP API — `LdapRepository<T>`](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/LdapRepository.html).
- [Spring Data LDAP API — `SimpleLdapRepository<T>`](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/support/SimpleLdapRepository.html).
- [Spring LDAP Reference — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html).
- [Spring LDAP API — `LdapOperations`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapOperations.html).
- [Spring Data Commons API — `CrudRepository<T, ID>`](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/CrudRepository.html).
- [RFC 4511 — LDAPv3 Protocol](https://www.rfc-editor.org/rfc/rfc4511).
