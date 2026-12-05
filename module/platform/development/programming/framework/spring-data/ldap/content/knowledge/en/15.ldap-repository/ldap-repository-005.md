# `save` Semantics When Creating or Updating an Entry

In Spring Data LDAP, calling `personRepository.save(person)` looks familiar to developers who have used Spring Data JPA. However, LDAP has no tables, auto-increment primary keys, or `INSERT ... ON CONFLICT DO UPDATE` statements. Each saved object corresponds to an **entry with a Distinguished Name (DN)** in the directory tree, and **creating** versus **updating** are two operations with different preconditions, constraints, and error modes.

A classic mistake is creating a new `PersonEntry` object, pre-assigning `dn=uid=lan,ou=people`, and calling `save`, expecting the repository to check and create the entry if absent. In the common Spring Data LDAP repository implementation, **having a non-null DN/`@Id` causes the object to be treated as already existing**, so `save` may take the update path. If that DN does not yet exist on the server, the update fails instead of falling back to creation.

This **LDAP Repository** lesson explains `save` semantics, ODM metadata (`@Entry`, `@Id`, `@DnAttribute`, `@Attribute`), the entry creation/update flow, the impact of DN changes, and how to verify behavior with `LdapTemplate` against a real directory. Examples belong to the **SPRING_DATA_LDAP** module: mapping hierarchical entries to Java, repository/`LdapTemplate` queries, CRUD, safe filters, schema/`objectClass`, connection security, and testing.

## 1. Objectives

After this lesson, you will be able to:

1. Explain why `save(entity)` **is not synonymous with an upsert based on whether the entry exists**.
2. Recognize how the repository classifies an entity as **new** versus **existing**, typically via the `@Id` DN or `Persistable.isNew()` when supported/configured.
3. Create new entries using `@DnAttribute` metadata that allows computing the DN when `@Id` is unset.
4. Read an existing entry, mutate attributes, and call `save` to update at the exact DN.
5. Choose `LdapTemplate.create/update/modifyAttributes` when you need to express explicit create/update intent or modify a single attribute.
6. Identify errors for DN already exists, DN does not exist, schema, ACLs, RDN changes, lost updates, and unsafe write retries.
7. Design tests to distinguish **create**, **update**, **rename**, and errors after a lost LDAP response.

## 2. Recap: An LDAP Entry Has a DN, Not an Auto-Increment Table ID

Test directory:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
├── ou=groups
│   └── cn=developers
└── ou=services
    └── cn=app-directory-writer
~~~

Example user entry:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
description: Software engineer
~~~

Key components:

| Concept | In the Example | Role for `save` |
| --- | --- | --- |
| **Full DN** | `uid=lan,ou=people,dc=example,dc=org` | Unique name of the entry in the directory. |
| **RDN** | `uid=lan` | Component identifying the entry relative to its parent; can change on rename. |
| **ContextSource Base DN** | `dc=example,dc=org` | Root used by Spring LDAP to interpret relative DNs. |
| **`@Entry.base`** | `ou=people` | Directory branch managed by the entity. |
| **`@Id`** | Java field of type `javax.naming.Name` | DN of the LDAP object, **not** a database sequence ID. |
| **`@DnAttribute`** | `uid` field used as the RDN | Allows ODM to derive the DN according to the declared structure. |
| **`objectClass` / schema** | `inetOrgPerson` and superclasses | Determines required and allowed attributes when creating/modifying. |

For instance, `cn` and `sn` are typically required attributes under the `person` class. The directory may reject entry creation if they are missing, even when the Java entity is type-valid.

**DNs can change:** when an entry is renamed or moved to another OU, the new DN differs from the old DN. Therefore, do not use a DN as an immutable employee identifier in a long-lived business database if you need to sync accounts across systems; use a stable identifier provided by an authoritative source and a mapping table when required.

## 3. Core Mechanism: How Does `save` Decide Between Create and Update?

In a standard Spring Data LDAP repository (such as `SimpleLdapRepository`), `save` relies on whether the entity is considered **new** or **existing**. Under common default behavior:

- Entity **not implementing `Persistable`**: a `null` DN declared via `@Id` is typically treated as a new entity; a non-null `@Id` DN is typically treated as an existing entity.
- Entity **implementing `Persistable`**: classification can rely on the entity's own `isNew()` method rather than just inspecting the DN. You must manage the `isNew` state accurately across creation, reading, and updating lifecycles.
- The repository selects the corresponding ODM **create** or **update** flow. It is not a query guaranteeing `existsById` runs before every `save`.

Conceptual decision diagram:

~~~mermaid
flowchart TD
    A["repository.save(entity)"] --> B{"Is entity considered new?"}
    B -- "Yes" --> C["ODM create"]
    B -- "No" --> D["ODM update"]
    C --> E{"Does target DN already exist?"}
    E -- "Yes" --> F["Error: entry already exists"]
    E -- "No" --> G["Server checks parent, ACL, schema"]
    D --> H{"Does target entry exist?"}
    H -- "No" --> I["Error: entry not found"]
    H -- "Yes" --> J["Read/diff data and update"]
    G --> K["Create entry if valid"]
    J --> L["Write changes if valid"]
~~~

This diagram illustrates the **create/update branching** without promising that every library version uses identical internal classes or call ordering. When upgrading Spring Data LDAP/Spring LDAP, verify APIs and behavior with integration tests.

### Table of Easily Confused Scenarios

| Java Object | Entry on Server | Branch Usually Chosen | Common Outcome |
| --- | --- | --- | --- |
| `@Id == null`, sufficient `@DnAttribute` to derive DN | Does not exist | **Create** | Creates entry; ODM may populate the new DN on the object. |
| `@Id == null`, computed DN collides with existing entry | Already exists | **Create** | Server rejects duplicate DN creation; does not auto-merge. |
| `@Id != null`, that DN exists | Already exists | **Update** | Updates entry per ODM metadata and ACLs. |
| `@Id != null`, that DN does not exist | Does not exist | **Update** | Entry-not-found error for the DN; does not auto-create. |
| `@Id == null`, unable to compute DN | Irrelevant | **Create** but missing target name | DN resolution error before/at the create step. |
| Entity implements `Persistable.isNew()` | Depends on code-managed state | Per new/existing flag | Must test the flag and ensure it is updated after create/read. |

**Key takeaway:** `save` is an API that persists an entity according to the new/existing state perceived by the repository; there is no automatic guarantee of "insert if DN is absent, update if present" like a database upsert.

## 4. Configuring the Spring Boot Environment

Gradle Kotlin DSL dependency:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

`application.yml`:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE_DN:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

An example bind identity in a **test directory** is `cn=app-directory-writer,ou=services,dc=example,dc=org`. This account needs appropriate permissions to create or update entries in `ou=people`. For secure deployments, separate read-only and write accounts whenever possible; do not use a directory administrator account for every request.

With `spring.ldap.base=dc=example,dc=org`, Lan's relative DN is `uid=lan,ou=people`. Avoid constructing the DN as `uid=lan,ou=people,dc=example,dc=org` and then manually appending the context base again.

Spring Boot can auto-configure `LdapContextSource`, `LdapTemplate`, and repository support when the starter and configuration are in place. If the application has multiple `ContextSource` beans or custom beans, ensure proper wiring and repository scanning per source rather than assuming every repository automatically uses the desired account.

## 5. Building an ODM Entity with Enough Information to Compute the DN

A natural way to create an entry with `repository.save` is to **leave `@Id` unset**, while declaring how to compute the DN from the naming attributes.

~~~java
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

    @Attribute(name = "description")
    private String description;

    public PersonEntry() {}

    public PersonEntry(
            String uid, String commonName, String surname, String email) {
        this.uid = uid;
        this.commonName = commonName;
        this.surname = surname;
        this.email = email;
    }

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getCommonName() { return commonName; }
    public void setCommonName(String name) { this.commonName = name; }
    public String getSurname() { return surname; }
    public void setSurname(String name) { this.surname = name; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
    public String getDescription() { return description; }
    public void setDescription(String description) {
        this.description = description;
    }
}
~~~

Design notes:

1. `@Entry` declares the entity branch and required schema classes; it **does not create a schema on the server**.
2. `@Id Name dn` represents the DN. For a new entity, this field is left `null` so the repository selects the create branch by default behavior.
3. `@DnAttribute(value = "uid", index = 0)` specifies the DN component from `uid`. With a single dynamic RDN before `@Entry.base="ou=people"`, index `0` is the only component to derive; **`index` becomes critical when there are multiple dynamic RDNs**.
4. `@Attribute(name = "uid")` ensures the `uid` field is also mapped as an LDAP attribute, not merely used for naming.
5. `cn` and `sn` are present because the `person` schema requires them. Other fields must match the real schema; never assume every directory uses the same objectClasses.

**About `@DnAttribute`:** the annotation can extract naming components from a DN. When you want ODM to **automatically compute the DN** for create/update, configure `index` completely and in the exact order for dynamic DN components. Do not assume the DN is computed automatically just because the entity has `@Attribute(name="uid")`.

## 6. Repository and New Entry Creation Flow

Repository declaration:

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    Optional<PersonEntry> findByUid(String uid);
}
~~~

Entry creation service:

~~~java
import org.springframework.stereotype.Service;

@Service
public class PersonRegistrationService {
    private final PersonRepository repository;

    public PersonRegistrationService(PersonRepository repository) {
        this.repository = repository;
    }

    public PersonEntry createPerson(
            String uid, String commonName, String surname, String email) {
        if (uid == null || !uid.matches("[a-zA-Z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("invalid uid");
        }
        if (commonName == null || commonName.isBlank()
                || surname == null || surname.isBlank()) {
            throw new IllegalArgumentException(
                    "cn and sn are required");
        }

        PersonEntry person = new PersonEntry(
                uid, commonName, surname, email);

        // person.getDn() == null: the repository treats the entity as new.
        // @DnAttribute(index=0) + @Entry(base="ou=people")
        // supply the metadata for ODM to compute the DN to create.
        return repository.save(person);
    }
}
~~~

With `uid=mai` and context base `dc=example,dc=org`, the expected DN after creation is:

~~~text
uid=mai,ou=people,dc=example,dc=org
~~~

**Conditions for creation to succeed:**

- Parent entry `ou=people,dc=example,dc=org` already exists.
- The DN `uid=mai,...` **does not yet exist** in the directory.
- The entity satisfies the `objectClass` and mandatory attributes per schema.
- The bind account has ACL permission to **add** entries in that branch.
- TLS connection and bind are valid; the operation encounters no network/server error.

After `save` succeeds, ODM may populate the computed DN into the object's `@Id` field. Do not assume the server generates a sequential number like a database; the entry name is formed from DN/ODM rules.

### What If `uid=mai` Already Exists?

In the **create** flow, the server may return LDAP result code **68** (`entryAlreadyExists`). `save` is not responsible for finding Mai's entry and merging every field from the new object. This is a business case to handle explicitly:

- If "new registration", return a duplicate identifier error and ask the user to choose another name.
- If "update existing user", look up the actual entry and go through an authorized **update** flow.
- If the API requires "create or update", build an explicit upsert policy and handle races; do not rely on a blind `save` call to make that decision.

**Do not treat `existsById` before create as an absolute duplicate lock:** between the check request and the create request, another worker may have created the same DN. The directory will still reject duplicates, and the application must handle that error.

## 7. Update Flow: Reading an Existing Entry Then Calling `save`

To update Lan's description:

~~~java
import org.springframework.stereotype.Service;

@Service
public class PersonProfileService {
    private final PersonRepository repository;

    public PersonProfileService(PersonRepository repository) {
        this.repository = repository;
    }

    public PersonEntry changeDescription(String uid, String description) {
        PersonEntry person = repository.findByUid(uid)
                .orElseThrow(() ->
                        new IllegalArgumentException(
                                "Account not found"));

        // The fetched entity has a DN via @Id, so it takes the update flow.
        person.setDescription(description);
        return repository.save(person);
    }
}
~~~

Conceptual flow:

~~~mermaid
sequenceDiagram
    participant API as Service
    participant Repo as LdapRepository
    participant ODM as Spring LDAP ODM
    participant Dir as LDAP server
    API->>Repo: findByUid("lan")
    Repo->>Dir: Search by uid + base/schema
    Dir-->>Repo: DN + attributes
    Repo-->>API: PersonEntry with @Id
    API->>API: setDescription(newValue)
    API->>Repo: save(person)
    Repo->>ODM: update(existing entity)
    ODM->>Dir: Read state / compute diff
    ODM->>Dir: Modify matching attributes
    Dir-->>API: Complete or report error
~~~

Exact internal calls may differ across Spring LDAP and ODM versions; the diagram highlights **classifying an entity that already has a DN** and **updating data on the same entry**.

### Avoid Creating a "Partial Entity" and Calling `save` to Edit One Field

This is a dangerous mistake:

~~~java
// NOT RECOMMENDED: trying to update with an entity having only DN and description.
PersonEntry partial = new PersonEntry();
partial.setDn(existingDn);
partial.setDescription("Transferred department");
repository.save(partial);
~~~

Because ODM maps **the entity's fields** and may diff against the real entry, remaining `null`/empty fields could be interpreted as deleting or replacing existing attributes depending on mapping/version. The risk is losing `cn`, `sn`, `mail`, violating the schema, or causing unintended modifications.

**Safer approach:** read the entity with all managed attributes populated, change the needed field, and save. When the requirement is to change **only one** attribute by DN, use `LdapTemplate.modifyAttributes` (Section 10), especially when the entity has sensitive fields or attributes that must not be touched.

Do not equate read-then-save with **guaranteed optimistic locking**: another actor may modify the entry between the read and the write.

## 8. `@Id` Is Set, Yet the Entry Does Not Exist: Why Does `save` Fail?

Consider this code:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

PersonEntry person = new PersonEntry(
        "mai", "Mai Le", "Le", "mai@example.org");

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "mai")
        .build();
person.setDn(dn);

// With the default repository, having @Id set before save
// usually causes the entity to be classified as existing.
repository.save(person);
~~~

If the DN `uid=mai,ou=people` **does not exist**, the repository may select the **update** branch and fail with `noSuchObject` (typically LDAP result code **32**). Do not try to fix this by "setting the DN to a random string" or assuming `save` always creates new entries.

### Wanting to Create an Entry with a Known DN

When business logic has already computed the DN and wants to **explicitly express a create operation**, use ODM directly:

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public PersonEntry createWithExplicitDn(
        LdapTemplate ldapTemplate) {
    PersonEntry person = new PersonEntry(
            "mai", "Mai Le", "Le", "mai@example.org");

    Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", "mai")
            .build();
    person.setDn(dn);

    // Explicitly expresses CREATE without relying on save's new/existing inference.
    ldapTemplate.create(person);
    return person;
}
~~~

`LdapTemplate.create(Object)` uses ODM metadata, attempts to create the entry at the DN, and is not an upsert. If the entry already exists, the server rejects the duplicate. For an **explicit update**, Spring LDAP also provides `ldapTemplate.update(person)` to update an existing entry.

### Advanced: `Persistable` to Control Newness State

Spring Data provides `org.springframework.data.domain.Persistable<ID>` with `getId()` and `isNew()`. An entity can use this mechanism when the DN is pre-assigned yet the repository still needs to treat it as **new**:

~~~java
// Concept sketch, not a complete production-ready entity:
// implements Persistable<Name>:
//
// @Override public Name getId() { return dn; }
// @Override public boolean isNew() { return newEntry; }
//
// @Transient (LDAP ODM annotation) private boolean newEntry;
~~~

You must set `newEntry=false` **at the right time after creation succeeds and when the entity is loaded**, otherwise an existing entity would still be viewed as new and `save` would attempt duplicate creation. Do not make `isNew()` always return `true` as a trick to bypass DN errors. If the design requires complex lifecycle tracking, consider preferring explicit `create`/`update` calls in the service layer to reduce hidden state.

## 9. Changing `uid`, RDN, or OU Is Not Simply an Attribute Update

Because `uid` in the sample entity carries `@DnAttribute(index = 0)`, it participates in **computing the DN**. Suppose Lan changes username from `lan` to `lan.nguyen`.

~~~text
Before:
uid=lan,ou=people,dc=example,dc=org

After:
uid=lan.nguyen,ou=people,dc=example,dc=org
~~~

This is a **DN/RDN change**, not merely a `REPLACE_ATTRIBUTE` on `uid`. Spring LDAP ODM has logic to handle DNs computed from `@DnAttribute` fields, and in some update paths may perform a move/recreate when the newly computed DN differs from the old DN. Exact behavior must be tested for your version; do not assume every `save` changing `uid` is an atomic LDAP Modify DN.

Risks when changing a DN:

- Groups using `member`/`uniqueMember` may store **the old member DN** and require a mechanism to update references.
- The directory may restrict rename/move or grant different ACLs on the target branch.
- The entry may have operational attributes/internal IDs that must remain stable; a delete/recreate operation could alter entry identity.
- Other applications may cache DNs or key business data by DN.
- An update workflow may fail partway without multi-entry transactions.

**Recommendation:** if the product requires rename/move, design it as a dedicated feature, use APIs like `LdapTemplate.rename(oldDn, newDn)` when appropriate, and verify directory behavior, schema, ACLs, and group links. Do not allow an HTTP client to arbitrarily alter `@DnAttribute` through a general profile-update DTO.

## 10. `save` vs. Explicit `LdapTemplate` Operations

| Need | API | Characteristics |
| --- | --- | --- |
| New entity, DN derivable automatically via ODM. | `repository.save(newEntity)` | Depends on new/existing classification rules. |
| Loaded entity, modifying some mapped fields. | `repository.save(existingEntity)` | Uses ODM and entity metadata to update. |
| Mandatory create operation, DN already determined. | `ldapTemplate.create(entry)` | Expresses create intent explicitly; server rejects duplicates. |
| Mandatory entity update operation. | `ldapTemplate.update(entry)` | Expresses update intent explicitly; entry must exist. |
| Change only a single attribute by DN. | `ldapTemplate.modifyAttributes(dn, changes)` | Explicitly specifies ADD/REPLACE/REMOVE. |
| Change RDN or move entry. | `ldapTemplate.rename(oldDn, newDn)` | Renames instead of treating DN as an arbitrary field. |

Example updating **only `description`**:

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

public void updateDescriptionAtDn(
        LdapTemplate ldapTemplate, Name relativeDn, String newValue) {
    ModificationItem change = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("description", newValue));

    ldapTemplate.modifyAttributes(
            relativeDn, new ModificationItem[] {change});
}
~~~

In practice, the service must validate `newValue`, verify the caller is authorized to edit, and ensure `relativeDn` is resolved from a trusted source rather than accepting arbitrary DNs to modify entries outside managed scopes.

**For multi-valued attributes:** `REPLACE_ATTRIBUTE` can overwrite the entire set of values. When adding/removing just one phone number or one group member DN, use `ADD_ATTRIBUTE`/`REMOVE_ATTRIBUTE` with the specific value while checking schema and already-present/absent errors.

## 11. Do Not Confuse `save` with Transactions, Merge, and Optimistic Locking

### 11.1. One LDAP Request Is Not Equivalent to a Database Transaction

An LDAP Modify on **a single entry** applies the changes in the request sequentially and atomically. However, a workflow that creates a `PersonEntry`, adds the member to a group, and writes an audit record to PostgreSQL involves **multiple requests and multiple systems**.

~~~text
1. repository.save(person)         -> writes user entry to LDAP
2. ldapTemplate.modifyAttributes() -> adds member to LDAP group
3. auditRepository.save(...)       -> writes audit to RDBMS
~~~

Do not assume `@Transactional` on a service rolls back all three operations if step 3 fails. You need a transaction/compensation/outbox/saga or reconciliation strategy depending on directory capabilities and system design. `saveAll` **should also not be treated as an atomic multi-entry LDAP transaction**.

### 11.2. Read-Then-Write Has a Race Window

Two admins both read Lan's entry with `description=A`. Admin 1 updates to B, then admin 2 updates to C from the stale read. Without concurrency controls, the later update can overwrite the earlier one.

LDAP repository `save` does not natively carry the same optimistic locking semantics as a JPA entity with `@Version` in an RDBMS. If conflict control is required, design a mechanism supported by your server/provider, such as **LDAP Assertion Control (RFC 4528)** or an explicitly implemented and tested conditional update flow. Pre-checking on the client before writing **does not eliminate race conditions**.

### 11.3. Lost Response After Server Write

If the socket drops after sending create, the server may have already created the entry while the client receives a timeout error. Retrying `save(newEntity)` can hit a duplicate DN error. Likewise, after an update, a retried request may overwrite data just modified by someone else.

When a write outcome is **indeterminate**, re-read the state from an authoritative source by DN or stable ID, compare the relevant attributes, and then decide whether to retry. With multiple LDAP endpoints, account for replication lag before concluding an entry does not exist.

### 11.4. True Upsert Is a Separate Business Requirement

If an API exposes `createOrUpdate(uid, data)`, the workflow must explicitly define:

1. Determining a **trusted identifier** and search scope, not merely matching duplicate emails.
2. Deciding whether the caller is authorized to **create**, **update**, or both.
3. If the entry exists, reading the current version and applying only allowed updatable fields.
4. If absent, creating it with a valid DN/schema.
5. Handling create races across multiple workers, connection failures, and DN changes between search and write.

This is not an automatic guarantee of `repository.save`; the LDAP server remains the authority deciding whether the entry exists and whether ACLs and schema permit the operation.

## 12. Security When Creating or Updating Entries

### 12.1. Checking Permissions at Two Layers

~~~mermaid
flowchart LR
    A["HTTP caller"] --> B["Spring Security<br/>authentication + authorization"]
    B --> C["Service<br/>attribute allowlist + validation"]
    C --> D["LdapRepository / LdapTemplate"]
    D --> E["LdapContextSource<br/>bind account"]
    E --> F["LDAP server<br/>ACL + schema"]
~~~

Having a `save` method on a repository **does not grant write permissions to HTTP callers**. You need Spring Security or an equivalent mechanism to verify the caller is authorized to create/modify the specific entry, while the directory grants matching ACLs to the bind account.

Minimum principles:

- Use properly configured **LDAPS or StartTLS** with hostname/CA verification. Never transmit credentials over unencrypted LDAP.
- Store bind passwords in a secret manager/environment variables; never commit secrets or log passwords.
- Restrict **write ACLs** by OU/attribute; separate read and write accounts where appropriate.
- Use allowlisted DTOs so clients cannot arbitrarily modify `objectClass`, group attributes, passwords, or operational attributes like `entryUUID`.
- Use `LdapQueryBuilder` to escape search filter values; `LdapNameBuilder` to handle dynamic RDNs/DNs. DN escaping and filter escaping follow **two different rules**.
- Do not assume a username or email is unique across every directory; check search base/schema/identity source.
- Log audit records for administrative actions, without logging full personal information or security attributes.

### 12.2. Do Not Grant Arbitrary Create and Modify Rights Through One Endpoint

For example, a profile-update endpoint that only permits editing `description` should call `modifyAttributes` with a fixed attribute name. Do not deserialize JSON directly into a full `PersonEntry` and call `save` without validating allowed fields; doing so could allow callers to tamper with `uid`, DN, `objectClass`, or unintended attributes.

In workflows capable of modifying groups or account status, separate privileged operations, use dedicated permissions, and apply appropriate approval/audit mechanisms.

## 13. Testing Create/Update Semantics Against a Real Directory

To verify the code takes the intended `save` branch, test against a test directory with proper write ACLs and schema. Unit tests mocking the repository only verify the service invokes `save`; they **do not prove the server executed an LDAP Add or Modify**.

### 13.1. Inspecting an Entry Before/After

Query an entry in a test environment with `ldapsearch`:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=app-directory-writer,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(uid=mai)" dn uid cn sn mail description
~~~

`-W` prompts interactively for the password instead of placing secrets directly on the command line. If Mai's entry does not yet exist, run `createPerson(...)` and repeat the query. After successful creation, update `description` via `changeDescription(...)` and verify **the DN remains exact**, the edited attribute changed, and other attributes were not lost.

### 13.2. Key Test Matrix

| Scenario | Test Step | Expectation |
| --- | --- | --- |
| New entity, `@Id=null`, valid `@DnAttribute`. | `repository.save(newEntity)`. | Entry created; DN derived and verified on server. |
| Create when DN already exists. | Repeat create after entry exists. | Duplicate error (typically code 68); does not silently update. |
| Manually set `@Id` for non-existent DN. | `repository.save(entityWithDn)`. | Update branch may return `noSuchObject` (typically code 32). |
| Read entry then edit `description`. | `findByUid` → mutate → `save`. | Existing entry updated; DN stays intact. |
| Partial object with only DN/description. | Test **only on test data**. | Exposes risk of attribute loss or schema error; do not use in production. |
| Missing `cn`/`sn` on create. | Create entry lacking mandatory attributes. | Server rejects per schema. |
| Write using read-only account. | Call create/update. | Server rejects per ACL (typically code 50). |
| Changing `uid` alters RDN. | Change `@DnAttribute` value on test entry. | Observe new DN and reference impact; do not treat as simple field update. |
| Two workers create same DN concurrently. | Run concurrent creates on test data. | Cannot create two entries with same DN; handle duplicate/race. |
| Timeout after sending write. | Simulate controlled network drop. | Reconcile state before retrying; do not assume write did not happen. |
| `saveAll` with one failing entry. | Execute batch on test directory. | Do not assume previously written entries roll back. |

### 13.3. Verification via LDIF

A newly created entry may look like:

~~~ldif
dn: uid=mai,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
cn: Mai Le
sn: Le
mail: mai@example.org
~~~

An explicit description update can be represented in LDIF as:

~~~ldif
dn: uid=mai,ou=people,dc=example,dc=org
changetype: modify
replace: description
description: In charge of integration
~~~

These are examples to understand **directory data** and **LDAP operations**, not literal commands emitted verbatim by `repository.save`. During testing, operate only on a test OU and maintain proper cleanup/restore procedures.

## 14. Common Troubleshooting Table

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| Code **32** (`noSuchObject`) on initial `save`. | Entity has `@Id` so it enters update branch, but DN does not exist; or wrong DN/base. | Check newness, `@Id`, `@DnAttribute`, and context base. |
| Code **68** (`entryAlreadyExists`) on `save`. | Create branch chosen for an already existing DN. | Handle duplicate per business rules; do not auto-merge. |
| Code **65** (`objectClassViolation`). | Missing `cn`/`sn`, `objectClass`/attributes mismatch schema. | Check annotations and directory schema. |
| Code **50** (`insufficientAccessRights`). | Bind account lacks create/update permission on branch/attribute. | Adjust ACLs per least privilege; avoid arbitrary admin accounts. |
| Code **19** (`constraintViolation`). | Invalid attribute value/type or constraint. | Check matching rules and specific schema constraints. |
| DN after save differs from expected. | Wrong `@DnAttribute.index`, `@Entry.base`, or `spring.ldap.base`. | Compare relative DN against full DN; write DN tests. |
| Changing `uid` causes entry to vanish from old DN. | RDN/DN changed; entry may have moved/recreated. | Design dedicated rename flow; check identity stability and group references. |
| Other fields disappear after update. | Used partial entity, null mapping, or schema mismatch in ODM. | Use read–modify–save properly or attribute-level `modifyAttributes`. |
| `SSLHandshakeException` / timeout. | TLS, truststore, network, or failure mid-write. | Verify CA/hostname; distinguish errors before vs. after sending write. |
| `save` succeeds yet HTTP 403 occurs. | Spring Security denies another request or service call path is wrong. | Separate HTTP authN/authZ from LDAP ACLs and trace call path. |

LDAP error codes may be translated by Spring into different `DataAccessException` subclasses depending on context/version. Never expose raw internal DNs, credentials, or stack traces to HTTP clients; log bounded diagnostic info with PII controls.

## 15. Scenario Exercise

A test directory has base `dc=company,dc=internal`, branch `ou=employees`, and entry:

~~~ldif
dn: uid=mai,ou=employees,dc=company,dc=internal
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
cn: Mai Le
sn: Le
mail: mai@company.internal
description: Employee
~~~

In Java there are `@Entry(base="ou=employees", objectClasses={...})`, `@Id Name dn`, and `@DnAttribute(value="uid",index=0)` on the `uid` field.

**Questions:**

1. A new object `uid=an` has `dn=null` and valid `cn`/`sn`. Which branch does `repository.save` typically pick? What is the expected DN?
2. Object `uid=an` has DN `uid=an,ou=employees` assigned, but the entry does not exist yet. Why can `save` fail instead of creating it?
3. Which API can explicitly express "create an entry at a specified DN" without relying on repository newness detection?
4. To change Mai's `description` without altering other fields, present two approaches: **read–modify–save** and **`modifyAttributes`**.
5. If you create a new object containing only `dn` and `description` and call `save`, what is the risk of mapping the remaining `null` fields?
6. Explain how changing `uid` can alter the DN/RDN, and why it should not be treated as a plain string edit.
7. If two workers simultaneously create entry `uid=an`, is checking existence beforehand with `existsById` enough to prevent races?
8. Why can `saveAll` not be treated as a multi-entry transaction, and why must you not retry blindly after a timeout?
9. If an HTTP caller lacks `DIRECTORY_WRITE` permission while the bind account has write ACLs, what must the API do?

**Suggested Answers:**

- (1) Create branch; expected full DN `uid=an,ou=employees,dc=company,dc=internal` when mapping, parent, and schema are valid.
- (2) A non-null `@Id` usually causes the repository to treat the entity as existing and enter the update branch; the server returns `noSuchObject` if the DN is absent.
- (3) `ldapTemplate.create(person)` with an explicit DN; or carefully design `Persistable` newness state if a repository must be used.
- (4) Option A: `repository.findByUid("mai")` → `setDescription(...)` → `repository.save(...)`. Option B: `ldapTemplate.modifyAttributes(dn, new ModificationItem[] { ...REPLACE_ATTRIBUTE... })`.
- (5) ODM may modify/delete mapped attributes that were left unset; avoid partial entities.
- (6) `uid` is a `@DnAttribute`, which can alter the RDN; this affects groups, ACLs, and DN references and requires a dedicated rename/move strategy.
- (7) No: there is a race window between check and create; the server still enforces DN uniqueness.
- (8) There is no default multi-entry transaction; a timeout response does not prove the server did not write, so state must be reconciled.
- (9) Deny at application authorization even though the service account holds LDAP permissions.

## 16. Key Takeaways

**`repository.save` in Spring Data LDAP is not an unconditional LDAP upsert.** Under the common implementation, a new entity with `@Id=null` follows the **create** branch, while an entity with a DN follows the **update** branch; `Persistable.isNew()` can customize classification when used properly. `@DnAttribute` helps ODM derive the DN when creating an entry, while `@Entry` and `@Attribute` define the corresponding mapping/schema.

To create a new entry, ensure **the DN does not already exist**, the parent entry exists, the schema is valid, and ACLs allow it. To update, prefer **reading the entity, mutating it, and saving**, or use `LdapTemplate.modifyAttributes` to change only the target attribute. Do not pre-assign a DN and assume `save` will insert; do not use partial entities for updates; and do not treat renames, write retries, or `saveAll` as simple transactions. Verify everything against a test directory before managing real data.

### References

- [Spring Data LDAP — Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [Spring Data LDAP — LdapRepository API](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/LdapRepository.html)
- [Spring Data LDAP — SimpleLdapRepository API](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/support/SimpleLdapRepository.html)
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — Updating Attributes via DirContextAdapter](https://docs.spring.io/spring-ldap/reference/dirobjectfactory.html)
- [RFC 4511 — LDAPv3 Add, Modify and Modify DN](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528)
