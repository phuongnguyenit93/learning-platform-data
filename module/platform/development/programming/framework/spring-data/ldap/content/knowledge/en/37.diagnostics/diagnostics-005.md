# Diagnosing Why `save` Creates a New Entry or Updates Unexpectedly in Spring Data LDAP

A subtle bug when learning Spring Data LDAP is calling `personRepository.save(person)` to **create a new employee**, only for the program to take the **update** branch and fail reporting the DN was not found. Conversely, an operation intended to **edit an existing employee** can take the **create new entry** branch, then fail with entry-already-exists or silently create an entry in a different location.

The root cause rarely lies in the `save` method itself; instead, it stems from how Spring Data LDAP determines whether an entity is **new or existing**, how `@Id` maps to a Distinguished Name (DN), how DN computation from `@DnAttribute` works, as well as schema, ACLs, and actual directory state.

This lesson belongs to the **Diagnostics** chapter of the `SPRING_DATA_LDAP` module: accessing LDAP via repositories and `LdapTemplate`, mapping hierarchical entries into Java objects, performing CRUD, safe searching, and directory testing. It focuses on pinpointing the true cause when **`save` creates or updates unexpectedly**, rather than blindly modifying data or retrying.

## 1. Learning Objectives

After this lesson, learners can:

- Explain how `LdapRepository.save(...)` chooses **`create` or `update`** based on entity state.
- Distinguish an **entry's DN** from domain attributes like `uid`, `cn`, `mail` and from the `ContextSource` base DN.
- Understand the roles of `@Entry`, `@Id`, `@DnAttribute`, `@Attribute`, and `@Transient` in LDAP Object-Directory Mapping (ODM).
- Recognize symptoms: create intent triggering update; update intent triggering create; unintended DN rename/move; wrong or unchanged attributes on update.
- Interpret exceptions and LDAP result codes by root-cause category: missing DN, duplicate DN, schema violation, insufficient rights, or bind/TLS errors.
- Use `LdapTemplate.create(...)` and `LdapTemplate.update(...)` when **explicit operational intent** is needed.
- Write unit tests and integration tests verifying both **the create/update path** and **actual entry state in the directory**.
- Avoid designing `save` as an "unconditional upsert" or assuming an ACID transaction protects against races.

## 2. An LDAP Tree for Analyzing `save` Outcomes

Sample data resides under naming context `dc=example,dc=org`:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
└── ou=groups
    └── cn=developers
```

Entry for Lan:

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
```

Four concepts are easily confused:

| Concept | Example | Meaning |
|---|---|---|
| **Full DN** | `uid=lan,ou=people,dc=example,dc=org` | Current location and identifier of the entry. |
| **RDN** | `uid=lan` | Name segment distinguishing an entry from siblings under the same parent. |
| **Connection base** | `dc=example,dc=org` | Operational root configured on Spring LDAP `ContextSource`. |
| **Domain attributes** | `uid=lan`, `cn=Lan Nguyen` | Values stored inside the entry, used for searches and application logic. |

In Spring LDAP, `@Id` typically maps the **DN** via a field of type `javax.naming.Name`, rather than just `uid` or an auto-incrementing numeric key as in relational databases.

Example application configuration:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-directory,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

With that connection base, Lan's relative DN is typically `uid=lan,ou=people`. When reading and modifying via `LdapTemplate`, keep your DN frame of reference consistent with how `ContextSource` handles the base. Never prepend/append `dc=example,dc=org` twice onto a DN already defined relative to the connection base.

**Note:** A DN can change when an entry's RDN is renamed or moved to another OU. It does not share the same semantics as an immutable surrogate key in JPA.

## 3. Technical Flow from `save` to the LDAP Server

A repository call traverses several layers:

```mermaid
flowchart LR
    A["Application service"] --> B["PersonRepository.save(entity)"]
    B --> C["Spring Data LDAP repository implementation"]
    C --> D{"Is entity considered new?"}
    D -->|Yes| E["LdapOperations.create(entity)"]
    D -->|No| F["LdapOperations.update(entity)"]
    E --> G["ODM: DN + attributes"]
    F --> G
    G --> H["JNDI / DirContext"]
    H --> I[("LDAP server: schema, ACL, DN")]
```

In the **default `SimpleLdapRepository`**, the core idea behind `save` is:

```java
// Pseudocode explaining the mechanism, not verbatim source code.
public <S extends T> S save(S entity) {
    Name id = odm.getId(entity);

    boolean newEntity = entity instanceof Persistable<?>
        ? ((Persistable<?>) entity).isNew()
        : id == null;

    if (newEntity) {
        ldapOperations.create(entity);
    } else {
        ldapOperations.update(entity);
    }

    return entity;
}
```

This illustrates the common branching behavior of `SimpleLdapRepository`. **Actual behavior must be verified against your Spring Data LDAP version, any custom repository fragments, and whether the entity implements `Persistable`**. It is not a guarantee for every repository method named `save`.

### 3.1. Decision Matrix

| Entity State When Calling `save` | Typical Branch Taken | Impact If Actual Directory State Differs |
|---|---|---|
| `@Id dn == null`, not `Persistable` | `create` | If computed DN already exists → duplicate DN error. |
| `@Id dn != null`, not `Persistable` | `update` | If that DN does not exist → entry not found error. |
| `Persistable.isNew() == true` | `create` per custom logic | Even if DN exists, still attempts create and fails on duplicate. |
| `Persistable.isNew() == false` | `update` per custom logic | Even if entry does not exist, attempts update on missing DN. |

**Key takeaway:** `save` does not search by `uid`, `mail`, or `cn` to infer whether a person already exists. Nor should `save` be assumed to act as a "safe upsert" (*insert if absent, update if present*).

### 3.2. `@Id` Is Not `@Attribute(name="uid")`

If an entity has:

```java
@Id
private Name dn;

@Attribute(name = "uid")
private String uid;
```

then `dn` identifies the entry and newness; `uid` is a data attribute. Setting `uid="lan"` while leaving DN null **does not** tell Spring Data LDAP "update Lan". Conversely, setting a non-null new DN on an unsaved entity causes `save` to pick `update`.

Spring Data LDAP ODM requires `org.springframework.ldap.odm.annotations.Id`, **not** `org.springframework.data.annotation.Id`. Always verify imports when mapping fails.

## 4. A Sound Baseline ODM Entity for Diagnostics

The following entity allows computing the DN from `uid` when an explicit DN is not supplied:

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
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() {
    }

    public PersonEntry(
            String uid, String fullName,
            String surname, String email) {
        this.uid = uid;
        this.fullName = fullName;
        this.surname = surname;
        this.email = email;
    }

    public Name getDn() {
        return dn;
    }

    public void setDn(Name dn) {
        this.dn = dn;
    }

    public String getUid() {
        return uid;
    }

    public void setUid(String uid) {
        this.uid = uid;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getSurname() {
        return surname;
    }

    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

Repository:

```java
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
}
```

Reading the annotations carefully:

- `@Entry` declares the entity's `objectClass` values and relative branch `ou=people`.
- `@Id` maps the **current DN**; the field must be `Name` or a compatible type expected by ODM.
- `@DnAttribute(value="uid", index=0)` extracts `uid` from the DN component and **computes the DN for create/update** from the field according to ODM rules. The exact effect of index and DN components depends on `@Entry`/base configuration.
- `@Attribute(name="uid")` ensures `uid` is also mapped as an entry attribute, not solely treated as a naming component.
- `@Attribute(name="cn")` and `@Attribute(name="sn")` map required schema attributes of `person`.
- `email` maps to `mail`; renaming the Java property does not rename the attribute on the LDAP server.

**Important:** `@DnAttribute` can cause the **entry location to move** if a DN-participating field is modified during an update. Never use it casually on a field that business logic allows changing without changing the DN.

### 4.1. How Spring LDAP ODM and Spring Data Repositories Cooperate

ODM handles DN computation and Java field ↔ LDAP attribute mapping. The repository uses ODM and `LdapOperations` to execute create/update. Three separate questions must be answered:

1. **Which branch?** The repository decides whether the entity is new or existing.
2. **Which entry identifier?** ODM resolves the DN from `@Id` or `@DnAttribute`.
3. **Is the operation valid?** The LDAP server checks the DN, parent, schema, permissions, and existing state.

Conflating any of these three layers makes `save` look as if it is "acting strangely", even when each layer is executing its own logic faithfully.

## 5. Case A: Intending to Create, but `save` Updates Instead

### 5.1. Scenario

The application constructs a new Lan object and manually assigns a DN right before saving:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

PersonEntry person = new PersonEntry(
    "lan", "Lan Nguyen", "Nguyen", "lan@example.org"
);

Name dn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "lan")
    .build();

person.setDn(dn);               // Non-null DN
personRepository.save(person);  // Typically takes the UPDATE branch
```

If DN `uid=lan,ou=people` **does not exist yet**, the outcome is usually `NameNotFoundException` or LDAP result code **32 (noSuchObject)** rather than automatically creating the entry.

Root cause: `@Id dn` is already non-null, so the default repository treats the entity as **not new**. Proactively assigning a DN is a statement about **entity state**, not merely filling in data.

### 5.2. Fix When the DN Can Be Computed from `@DnAttribute`

If entity mapping supports computing the DN from `uid` as shown in section 4, leave `@Id` as `null` when creating:

```java
PersonEntry fresh = new PersonEntry(
    "it-lan", "Lan Nguyen", "Nguyen", "lan@example.org"
);

assert fresh.getDn() == null;   // State before create.

PersonEntry created = personRepository.save(fresh);

// ODM can compute and populate DN on the entity upon create.
Name createdDn = created.getDn();
```

This works only when all required `@DnAttribute`/`@Entry` fields are provided and the parent `ou=people` exists. If ODM **cannot compute the DN** from the mapping, create fails before or while sending the request; never work around it by setting a non-null DN and calling `save` as an update.

If you must create with an explicit prebuilt DN, consider `LdapTemplate.create(entity)` or implementing `Persistable` properly instead of expecting `save` to guess intent.

### 5.3. What If the DN Already Exists?

When the entity is treated as new, the create branch attempts to create the entry at the computed DN. If the DN already exists, LDAP typically returns code **68 (entryAlreadyExists)** and Spring LDAP translates it to `NameAlreadyBoundException`.

This is an **identity collision**, not a signal to immediately switch to update. Determine whether the request is a genuine create, a retry from an earlier creation, or the same `uid` submitted concurrently by two sources. Never overwrite an existing entry without verifying permissions and contents.

## 6. Case B: Intending to Update, but `save` Creates Instead

### 6.1. Scenario

An API parses JSON input and constructs a fresh entity instance:

```java
// Taken from PATCH /people/lan request, but new object has no DN yet.
PersonEntry incoming = new PersonEntry(
    "lan", "Lan Nguyen", "Nguyen", "new@example.org"
);

personRepository.save(incoming); // Null DN: CREATE branch
```

If `uid=lan` already exists under `ou=people`, the create branch throws `NameAlreadyBoundException`. If the request happens to alter `uid` or base/mapping differs, the application can create **a second entry at a different DN**, making it appear as though "edit email" somehow "created a new person".

**Misconception:** assuming that having `uid=lan` in the payload tells the repository to edit Lan. `uid` is a domain attribute; `save` does not query by `uid` before choosing create vs. update.

### 6.2. Safe Pattern: Load Existing Entry by DN Then Modify

When the business goal is updating **an existing person**, fetch the entity using a trusted DN:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name existingDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "lan")
    .build();

PersonEntry existing = personRepository.findById(existingDn)
    .orElseThrow(() -> new IllegalArgumentException(
        "Entry does not exist"
    ));

existing.setEmail("new@example.org");
personRepository.save(existing); // @Id DN present: UPDATE branch
```

In this flow:

- `findById` verifies the exact entry the service intends to modify (with the same connection base and data source).
- The loaded entity has a populated `@Id`, so the repository takes the update path.
- Only `email` changes, without accidentally altering `uid`/RDN.
- The LDAP update must still satisfy server schema and ACLs.

**Concurrency note:** `findById → save` are two separate operations. Another writer may modify or delete the entry in between. This is neither compare-and-set nor an automatic ACID transaction.

### 6.3. Is Explicitly Setting a DN for Update Valid?

Yes, once the target DN has been verified, rather than building an object that merely "assumes existence". However, never design an update API that lets users submit arbitrary DNs directly into `setDn` without authorization checks. Derive the DN from trusted paths and validated mappings, verify it belongs under an allowed OU/department, and enforce authorization separately.

When changing only a single attribute, `LdapTemplate.modifyAttributes(...)` expresses a selective update more clearly than reconstructing the entire entity from a payload.

## 7. Case C: `save` Changes the DN or Moves the Entry to Another Branch

A more dangerous failure mode occurs when **an entry appears to vanish from its old DN after an update**.

Suppose the entity maps:

```java
@DnAttribute(value = "uid", index = 0)
private String uid;
```

Suppose the application loads Lan:

```text
@id: uid=lan,ou=people,dc=example,dc=org
uid: lan
```

And then updates the DN-participating field:

```java
PersonEntry existing = personRepository.findById(existingDn)
    .orElseThrow();

existing.setUid("lan-new");
personRepository.save(existing);
```

With ODM `@DnAttribute(index=...)`, `LdapOperations.update(entity)` detects that **the DN computed from fields no longer equals the DN in `@Id`** and performs a move/rename of the entry. Spring LDAP Javadoc notes an execution path that may perform **unbind/bind** rather than just `modifyAttributes`.

Consequences to inspect:

- The entry is no longer at `uid=lan,ou=people`; it may now exist at `uid=lan-new,ou=people`.
- The entity's `@Id` field may be updated to the new DN.
- Other entries storing `manager` or `member` references to the old DN **are not automatically updated on every LDAP server**.
- The DN change itself can fail due to ACLs, missing parent, schema, colliding target DN, or server restrictions.
- With an implementation spanning multiple LDAP operations, you must not assume the process is atomic like a SQL UPDATE statement.

### 7.1. Why Is This More Than Just Editing an Attribute?

A DN is a **location-based identifier in the tree**. In a directory, changing an RDN or moving an entry is not equivalent to editing an arbitrary text attribute. Therefore, if business rules treat `uid` as immutable, **disallow changing `uid`** in profile update APIs.

If business workflows genuinely require rename/move:

1. Clearly identify the old DN, new DN, and reason for change.
2. Verify ACLs and schema at the destination location.
3. Audit DN references such as group `member`, `manager`, and `owner`.
4. Confirm whether the directory supports referential integrity / link maintenance.
5. Use a tested rename workflow with auditing and reconciliation; never "sneak" a DN-field edit inside an email update.

### 7.2. When `@DnAttribute` Is Insufficient to Compute the DN

Suppose an entity declares `@Id` without matching `@DnAttribute` metadata for its RDN and target location:

- For a new entity with `dn=null`, ODM lacks enough metadata to build the entry name.
- The create path may throw `IllegalArgumentException` regarding an indeterminate DN before sending an LDAP request.
- If a developer "quick-fixes" it by calling `setDn(...)` before `save`, the repository switches to **update**, triggering a different failure.

Resolution: complete the DN model cleanly by specifying `@Entry(base)` and proper `@DnAttribute` components, and test the generated names. If manually assigned DNs are required, call the explicit `create` API.

## 8. Case D: Update Succeeds but Attributes Do Not Match Expectations

Sometimes `save` reports no error and the entry stays at the right DN, yet email, name, groups, or other attributes hold unexpected values.

### 8.1. Wrong LDAP Attribute Name in Mapping

Example:

```java
// Wrong if the directory actually uses the "sn" attribute:
@Attribute(name = "surname")
private String surname;
```

When the schema defines `sn` rather than `surname`, the mapping misses the target attribute. It can trigger a schema error or write a separate attribute if the server permits, instead of "updating the surname as intended".

Correct for the fixture:

```java
@Attribute(name = "sn")
private String surname;
```

### 8.2. `@Transient` and Unmanaged Fields

`org.springframework.ldap.odm.annotations.Transient` indicates a field **is not persisted by ODM**. If the field you intended to update is marked `@Transient`, changing that Java field produces no LDAP attribute update.

Conversely, a field **without `@Attribute`** is not automatically ignored: ODM can map it by default using the Java field name. When an entity contains helper fields that should not be persisted, annotate them with `@Transient`.

### 8.3. Absent Attributes Are Not Always "Null Values"

A loaded entity may lack `mail` because:

- The LDAP entry does not currently have `mail`.
- The bind account lacks ACL permission to read `mail`.
- The query or mapper selected only a subset of returning attributes.
- The server uses a different schema/attribute than expected.

Saving an entity with `mail=null` without understanding why it was absent can cause unintended side effects depending on the diff/update strategy and mapping. Inspect actual directory data before allowing broad writes from partially populated objects.

### 8.4. ODM Updates May Use Read/Diff Instead of "Blind" Single-Field Edits

Javadoc for `LdapOperations.update(Object)` explains that when the DN does not need to change, the framework reads the current state, computes the required `ModificationItem` entries from differences between the entity and the existing entry, and calls `modifyAttributes`.

Therefore, do not confuse:

```java
personRepository.save(existing);
```

with:

```java
// Replaces only the mail attribute of the exact DN.
ldapTemplate.modifyAttributes(dn, oneModification);
```

The ORM/ODM update path manages **all mapped fields** based on entity state. When you only intend to replace a single multi-valued `member` entry or a sensitive attribute, a targeted modify operation states intent more clearly and reduces the risk of overwriting from a stale snapshot.

## 9. Common LDAP Codes and Exceptions During `save`

The table below separates errors in **create/update branch selection**, **DN computation**, **schema/permissions**, and **communication**:

| Symptom / LDAP Code | Common Meaning | Investigation Path |
|---|---|---|
| **32 – noSuchObject** / `NameNotFoundException` | Update or operation targeting a non-existent DN; sometimes wrong parent DN | Log safely normalized DN, verify base/parent, confirm existence on write node |
| **68 – entryAlreadyExists** / `NameAlreadyBoundException` | Create targeting an existing DN | Check `@Id`, `isNew`, RDN, duplicate requests |
| **34 – invalidDNSyntax** / `InvalidNameException` | Malformed DN syntax | Use `LdapNameBuilder`; never concatenate RDNs manually |
| **65 – objectClassViolation** / `SchemaViolationException` | Missing required attribute or schema violation | Check `objectClass`, `cn`, `sn`, allowed attributes |
| **50 – insufficientAccessRights** / `NoPermissionException` | Bind account lacks create/modify rights on DN/attribute | Check ACLs on OU, entry, and attributes |
| **49 – invalidCredentials** / `AuthenticationException` | Service account failed to bind | Check bind DN, secret, and account status |
| TCP drop / TLS failure / timeout | Never reached create/update or lost response | Inspect `CommunicationException` and TLS/socket root cause |
| ODM cannot determine DN | `@Id=null` and missing valid RDN calculation metadata | Check `@DnAttribute`, `@Entry(base)`, required fields |
| Attribute missing after update | Mapping, ACL, schema, search base, or replica lag | Lookup exact DN on writable node and inspect attributes |

These exception names are **common mappings**, not a guarantee that every LDAP server, JDK, and Spring LDAP version raises the exact same outer exception class. Inspect **the root cause, LDAP result code, and operation phase**.

**Do not treat every `NameNotFoundException` as "user does not exist yet, so call create".** The base or parent OU may be wrong, the account may see a restricted view under ACLs, or the app may be pointing at the wrong directory.

### 9.1. Diagnosing Code 32 vs. Code 68 Differently

Examples after calling `save`:

```text
Case A:
  entity.@Id = uid=lan,ou=people
  repository picks UPDATE
  LDAP code 32
  -> check whether that entry DN actually exists

Case B:
  entity.@Id = null
  @DnAttribute computes DN uid=lan,ou=people
  repository picks CREATE
  LDAP code 68
  -> check existing DN, duplicate requests, or wrong isNew
```

Use the error code to narrow the search, but still verify **the exact branch chosen by the repository**. A single exception class alone is not enough to pinpoint which part of the application is wrong.

## 10. Diagnostic Workflow from Request to LDAP Entry

```mermaid
flowchart TD
    A["save(entity) behaves unexpectedly"] --> B["Determine intent: CREATE or UPDATE"]
    B --> C{"@Id DN null / isNew?"}
    C -->|New| D["CREATE branch"]
    C -->|Existing| E["UPDATE branch"]
    D --> F{"Can DN be computed?"}
    F -->|No| G["@DnAttribute / base / RDN"]
    F -->|Yes| H{"Does DN already exist?"}
    H -->|Yes| I["Check code 68, duplicate requests"]
    H -->|No| J["Check parent/schema/ACL"]
    E --> K{"Does target DN exist?"}
    K -->|No| L["Check code 32, wrong base or DN"]
    K -->|Yes| M["Check field mapping / rename / ACL"]
    J --> N["Re-read entry on appropriate node"]
    M --> N
```

Practical steps:

1. **Identify intent:** is the API performing a create or an update? A generic `save` name does not capture business intent.
2. **Inspect entity state before the call:** is `getDn()==null`? Does it implement `Persistable`, and what does `isNew()` return?
3. **Compute the target DN:** compare `ContextSource.base`, `@Entry.base`, and `@DnAttribute` fields. Never log credentials.
4. **Verify routing:** is the repository truly the default `SimpleLdapRepository`? Does any custom fragment override `save`?
5. **Inspect the directory:** run `lookup`/`findById` on the **exact endpoint and DN**, and check the parent OU.
6. **Read the exception chain:** LDAP result code, entry/attribute names, and root cause.
7. **Inspect mapping:** persisted fields, `@Transient`, `objectClass`, and whether DN fields changed.
8. **Re-read state after the operation:** prefer a writable server or a node with suitable read-after-write semantics; do not draw conclusions from a lagging replica.
9. **Write a reproducing integration test:** cover both the success path and the failure path before changing production code.

### 10.1. What Logs Should Be Added?

A safe operational log might include:

```text
level=INFO operation=ldap.person.save
requestId=2af30a entityType=PersonEntry
intent=UPDATE idPresent=true
targetOu=people expectedUid=lan
outcome=FAILED reason=entry_not_found
```

Never log bind passwords, full employee payloads, raw TLS secrets, or sensitive diagnostics. DNs or `uid` values may still constitute personal data; log them only when policy permits and restrict retention and access.

In test environments, you can temporarily enable logging for `org.springframework.data.ldap` and `org.springframework.ldap` or observe LDAP calls via test doubles/instrumentation. Do not rely on **one log line in a single version** to infer branching; verify from actual behavior and APIs.

## 11. When Clear Operational Intent Is Needed: `LdapTemplate.create` and `update`

If your system API clearly distinguishes `POST /employees` from `PATCH /employees/{uid}`, the safest pattern is calling **explicit APIs** rather than letting `save` guess from incoming object state.

`LdapTemplate` provides ODM methods:

```java
ldapTemplate.create(entity);  // Forces creating a new entry.
ldapTemplate.update(entity);  // Forces updating an existing entry.
```

Their contracts are much clearer:

- `create` requires the entry not to exist; if `@Id` is set it uses that DN, otherwise it computes the DN from `@DnAttribute` when metadata suffices.
- `update` requires the entry to exist; if the computed DN changes via `@DnAttribute`, it can trigger an ODM move/rename.
- Neither API turns LDAP into an ACID transaction or bypasses schema/ACLs.
- For selective edits to one attribute or multi-valued item, consider `modifyAttributes`.

### 11.1. Service with Two Methods Having Clear Contracts

```java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonDirectoryService {

    private final PersonRepository repository;
    private final LdapTemplate ldapTemplate;

    public PersonDirectoryService(
            PersonRepository repository,
            LdapTemplate ldapTemplate) {
        this.repository = repository;
        this.ldapTemplate = ldapTemplate;
    }

    public void createPerson(
            String uid,
            String fullName,
            String surname,
            String email) {

        PersonEntry person = new PersonEntry(
            uid, fullName, surname, email
        );

        // DN will be computed by ODM from @DnAttribute + @Entry.
        // Do not artificially mark as existing with a synthetic @Id.
        ldapTemplate.create(person);
    }

    public void changeEmail(String uid, String newEmail) {
        Name dn = LdapNameBuilder
            .newInstance("ou=people")
            .add("uid", uid)
            .build();

        PersonEntry person = repository.findById(dn)
            .orElseThrow(() -> new PersonMissingException(
                "Person entry not found"
            ));

        person.setEmail(newEmail);
        ldapTemplate.update(person);
    }
}

class PersonMissingException extends RuntimeException {
    PersonMissingException(String message) {
        super(message);
    }
}
```

This code demonstrates **create/update orchestration**, not a complete production endpoint. You still need `uid`/email validation, OU restrictions, caller authorization, immutable-field policies, and duplicate/race handling.

**DN builders** protect DN structure against syntactically invalid RDN strings. However, a syntactically valid UID may still be unauthorized for create/modify under business rules. Never allow users to arbitrarily pick another entry's DN.

### 11.2. When Updating Only `mail`, `ModificationItem` Can Be Clearer

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;

public void replaceEmail(
        LdapTemplate template,
        Name personRelativeDn,
        String newEmail) {

    ModificationItem change = new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("mail", newEmail)
    );

    template.modifyAttributes(
        personRelativeDn, new ModificationItem[] {change}
    );
}
```

This method sends an operation replacing only the `mail` attribute without rebuilding the whole entity or touching `uid`/DN. However, **this is still an LDAP Modify request that can fail**, and it does not block another writer from editing `mail` right before or after it. If conditional versioned updates are required, use a server-side check such as the LDAP Assertion Control where supported.

## 12. Never Use Read-Before-Save as an Atomic Upsert

A seemingly reasonable pattern:

```java
if (repository.existsById(dn)) {
    repository.save(existing);
} else {
    repository.save(newPerson);
}
```

However, **checking existence** and **saving** are two independent operations:

```mermaid
sequenceDiagram
    participant A as Service A
    participant D as LDAP
    participant B as Service B
    A->>D: existsById(uid=lan)? false
    B->>D: create(uid=lan)
    D-->>B: success
    A->>D: create(uid=lan)
    D-->>A: entryAlreadyExists (68)
```

Thus, `existsById` can help return friendlier domain errors, but **it does not lock the DN**. Only the LDAP server decides whether a create request succeeds. When two writers create concurrently:

- One request may succeed.
- The other receives a duplicate-DN error.
- Never automatically convert duplicate errors into overwrites without an explicit policy.

If the goal is "ensure the entry reaches state X", design reconciliation rules, bounded retries, and conflict checks. For workflows requiring strict preconditions, LDAP Assertion Control (RFC 4528) applies to individual operations if supported by the directory; it is not a multi-entry transaction.

## 13. Concurrency and Stale Entities on Update

Suppose two services read Lan:

```text
Initial state:
  mail = lan@example.org
  description = Developer
```

Writer A changes `mail` while Writer B changes `description` based on the earlier snapshot. If both save entities managing fields from stale state, depending on the diff strategy and LDAP state, one update can silently clobber the other.

You cannot assume `save` protects against **lost updates** like a version-checked SQL update. LDAP does not automatically acquire JPA-style optimistic locking simply because Spring Data exposes a similar repository interface.

Ways to reduce risk:

- **Minimize update scope:** use `modifyAttributes` for the exact attribute or value.
- **Make DN-participating fields immutable** outside dedicated rename workflows.
- **Use server-side preconditions** if LDAP supports Assertion Control (RFC 4528).
- **Restrict writers and define conflict policies**, especially for groups and multi-valued attributes.
- **Re-read after update** from an appropriate node and reconcile when a response is lost.
- **Never retry writes indefinitely** without knowing whether the server already applied the request.

A compensating Spring LDAP transaction does not provide snapshot isolation or multi-entry ACID semantics either. Outcomes after a network failure remain indeterminate to the client.

## 14. Unit Testing: Proving Service Intent

Unit tests are useful to prove **the service invokes the right API** rather than guessing paths from payloads. Example with Mockito:

```java
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.LdapTemplate;

class PersonDirectoryServiceTest {

    private PersonRepository repository;
    private LdapTemplate template;
    private PersonDirectoryService service;

    @BeforeEach
    void setUp() {
        repository = mock(PersonRepository.class);
        template = mock(LdapTemplate.class);
        service = new PersonDirectoryService(repository, template);
    }

    @Test
    void createUsesExplicitCreateOperation() {
        service.createPerson(
            "it-new", "New Employee", "Employee", "it-new@example.org"
        );

        verify(template).create(any(PersonEntry.class));
        verify(template, never()).update(any(PersonEntry.class));
        verifyNoInteractions(repository);
    }
}
```

This test proves the service flow **calls `LdapTemplate.create`**, but **does not verify** whether the ODM-computed DN is right, whether the schema accepts the entry, or whether the server creates the entry.

To test `changeEmail`, you can mock `findById` returning an entity with a `dn`, then verify `template.update` and the updated email. However, testing the create/update branching of **`SimpleLdapRepository.save`** requires testing the real configured repository, not mocking the repository itself.

## 15. Integration Testing: Distinguishing Create/Update and Verifying Real Entries

An integration test should use a dedicated LDAP server (embedded or containerized) with a schema accepting `inetOrgPerson`, a test account with CRUD permissions, and data isolated from production.

### 15.1. LDIF Fixture

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

If the test directory already contains the base DN or OU, do not load duplicates. Have each test create entries with a **unique** UID to prevent cross-test interference and clean up entries afterward.

### 15.2. Testing Create When Initial DN Is Null

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import javax.naming.Name;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("ldap-test")
class PersonSaveIntegrationTest {

    @Autowired
    private PersonRepository repository;

    @Test
    void nullDnCreatesEntryAndPopulatesId() {
        String uid = "it-" + UUID.randomUUID().toString().substring(0, 8);
        PersonEntry person = new PersonEntry(
            uid, "Integration Test", "Test", uid + "@example.org"
        );

        assertThat(person.getDn()).isNull();

        PersonEntry saved = repository.save(person);
        Name savedDn = saved.getDn();

        assertThat(savedDn).isNotNull();

        try {
            PersonEntry fromLdap = repository.findById(savedDn)
                .orElseThrow();

            assertThat(fromLdap.getUid()).isEqualTo(uid);
            assertThat(fromLdap.getEmail())
                .isEqualTo(uid + "@example.org");
        } finally {
            repository.deleteById(savedDn);
        }
    }
}
```

This test verifies **actual persisted results** rather than only checking that `save` throws no exception. With matching Spring Data LDAP/ODM setup, `@DnAttribute` computes the DN on create and `@Id` is populated afterward. The test requires the `ldap-test` profile with the right endpoint, schema, and repository beans.

### 15.3. Testing Update on an Already-Loaded Entry

You can add another test method to the same test class:

```java
@Test
void loadedEntryIsUpdatedRatherThanCreatedAgain() {
    String uid = "it-" + UUID.randomUUID().toString().substring(0, 8);
    PersonEntry initial = repository.save(new PersonEntry(
        uid, "Integration Test", "Test", "old@example.org"
    ));

    Name dn = initial.getDn();

    try {
        PersonEntry existing = repository.findById(dn).orElseThrow();
        assertThat(existing.getDn()).isNotNull();

        existing.setEmail("new@example.org");
        repository.save(existing);

        PersonEntry actual = repository.findById(dn).orElseThrow();
        assertThat(actual.getEmail()).isEqualTo("new@example.org");
        assertThat(actual.getDn()).isEqualTo(dn);
    } finally {
        repository.deleteById(dn);
    }
}
```

Here, loading from the directory ensures the entity carries its DN. The test demonstrates **updating an attribute while keeping the DN unchanged**. To test renaming, write a separate test modifying `uid` and observing both old and new DNs.

**Preconditions:** both tests belong in the same `PersonSaveIntegrationTest` class sharing the `repository` field. Use only a dedicated test directory; never execute create/delete operations on a production directory.

### 15.4. Negative Cases You Must Not Skip

| Test Case | Setup | Expectation |
|---|---|---|
| Non-null DN when entry does not exist | Set DN of `it-unknown` and call `save` | Update branch; entry-not-found error per implementation. |
| Null DN when UID already exists | Build new entity with UID colliding with `lan` | Create branch; duplicate DN error (usually code 68). |
| Missing DN calculation metadata | `dn=null`, missing or wrong `@DnAttribute` | Cannot build entry name; mapping/argument exception. |
| Modifying a DN-participating field | Load entry and change `uid` | Verify whether move/rename happens, old/new DNs, and references. |
| Schema missing `sn` | Create `inetOrgPerson` without required attribute | Server rejects due to schema (usually code 65). |
| Reader account attempts modify | Read-only account | Server rejects per ACL (usually code 50). |
| Wrong base DN | Mismatched connection base and `@Entry(base)` | Fails to create/update in the right tree or reports missing DN. |
| Connection drop after sending create/update | Simulate network fault on test directory | Outcome may be unknown; re-read before retrying. |
| Missing `mail` in data | Mapper/ACL withholds attribute | Do not treat success as proof that email matched. |
| Two requests concurrently creating one UID | Send concurrently to the same directory | Only one DN can exist; verify duplicate error handling. |

**Connectivity, credential, and entry-modification tests must run in isolated environments.** Never use a production directory to create test-UID entries or simulate races.

## 16. Case Study: "Update Email" API Creates Another Person Instead

### 16.1. Incident Description

The API receives JSON:

```json
{
  "uid": "lan-new",
  "email": "lan.new@example.org"
}
```

Yet the business requirement is "update Lan's email" at DN `uid=lan,ou=people`. A poorly designed service instantiates a fresh `PersonEntry` from the JSON, leaves `dn=null`, and calls `repository.save(incoming)`.

If the mapping computes the DN from `uid=lan-new`, the repository treats the entity as **new** and **creates a new entry** at `uid=lan-new,ou=people` — as long as schema, required attributes, and ACLs allow it.

The issue is not that "`save` clones people"; the issue is that the service **lost the target resource's DN** and allowed external input to alter the DN-forming attribute.

### 16.2. Fix Design

- Obtain the target `uid` from the verified URL path or authenticated identity, not from an arbitrary identifier field in the PATCH body.
- Build the target DN safely with `LdapNameBuilder`, or look up by a controlled identity managed by the application.
- Call `repository.findById(dn)` and update only `mail`; or call `modifyAttributes` on the exact DN.
- Lock down `uid` changes on the email-update endpoint. If renames are required, design a separate workflow that manages group/manager links.
- Emit an audit record with `intent=UPDATE_MAIL`, policy-compliant target DN, and verification outcome.
- Write a regression test proving **no new entry is created** and only Lan's `mail` changes.

This case clearly shows that "create instead of update" bugs usually originate in **API contracts and entity mapping**, not solely in the framework.

## 17. Common Misconceptions

**"`save` is an upsert, so whether ID is set does not matter."** False. The repository decides whether an entity is new; create and update have different preconditions.

**"Because `uid` is populated, Spring knows the entry already exists."** False. `uid` is an LDAP attribute, whereas `@Id` maps the DN. Without explicit lookup/reconciliation logic, `save` never queries by `uid`.

**"Setting a DN on a new entity makes create safer."** Not necessarily. On default repositories, a non-null DN causes `save` to take the update branch.

**"Omitting the DN on update lets the framework identify the person by uid."** False. A new entity with a null DN may be created at the computed DN, triggering a collision or creating another entry.

**"`@DnAttribute` is only a convenience for reading the name."** Incomplete. With a suitable `index`, it also computes DNs and can cause updates to move entries.

**"Updating email via `repository.save` guarantees only one `mail` `ModificationItem` is sent."** Cannot be assumed for every entity; ODM updates may read/diff multiple mapped attributes.

**"A successful update means every replica sees it immediately."** False. Replication lag and caches can cause subsequent searches to read stale data.

**"Exception 32 means the person does not exist, so call create immediately."** Unjustified. Base DN, parent OU, or target endpoint may be wrong.

**"If a network exception happens, just call `save` again."** Dangerous. The prior request may already have applied; retries must verify state after the error.

**"`@Transactional` rolls back all LDAP operations just like JPA."** False. Spring LDAP provides compensating transactions with distinct limitations, not multi-entry ACID transactions.

## 18. Practice Exercises

### Exercise 1 – Predicting `save` Branching

With default `SimpleLdapRepository` and an entity not implementing `Persistable`, predict create vs. update for four cases: `dn=null`/`uid=lan`; `dn=uid=lan,ou=people`/entry does not exist; `dn` present and entry actually exists; `dn=null`/`uid` colliding with an existing DN. List the LDAP error codes that may occur.

### Exercise 2 – Fixing an ODM Entity

An entity has `@Id Name dn` and `@Attribute(name="uid") String uid`, but `save` with `dn=null` fails saying the DN cannot be computed. Add `@DnAttribute` consistent with `@Entry(base="ou=people")` and explain how the name is computed for a new entry.

### Exercise 3 – Diagnosing an Accidental Rename

A service loads Lan, changes both `uid` and `mail`, and calls `save`. Afterward, looking up `uid=lan` at the old DN finds nothing. Explain the role of `@DnAttribute(index=...)`, how to find the new DN, and why group `member=OldLanDN` references must be audited.

### Exercise 4 – Explicit Create/Update Separation

Design `POST /employees` and `PATCH /employees/{uid}/email` using `LdapTemplate.create`, `LdapTemplate.update`, or `modifyAttributes` appropriately. State the required validations and authorization checks.

### Exercise 5 – Testing Real Directory State

Write two integration tests: create a new entry from `dn=null` with a unique UID and verify the assigned DN; load that entry, update `mail`, call `save`, and verify the DN stays unchanged. Add negative tests for duplicates and non-existent non-null DNs.

### Exercise 6 – Concurrency Scenario

Two requests concurrently create `uid=hoa` on one directory. Why is `existsById` before `save` insufficient? Which LDAP server response must be handled, and when can the second request consider the desired state achieved?

### Exercise 7 – Fixing an Endpoint That Creates Entries Unexpectedly

A PATCH body includes both `uid` and `email`; the service constructs a new entity without setting DN and calls `save`. Propose a flow using the DN from the URL path and a strategy to prevent unwanted RDN field edits.

## 19. Quick Checklist When Debugging `save`

| Check | What Did It Verify? |
|---|---|
| Is API intent CREATE or UPDATE? | Do not let the name `save` obscure business semantics. |
| Does the entity implement `Persistable`? | If so, inspect `isNew()` and state management. |
| Is `@Id` null or non-null before `save`? | Indicates create vs. update branch. |
| Using `org.springframework.ldap.odm.annotations.Id`? | Avoids accidentally importing Spring Data/JPA `@Id`. |
| Do `@Entry(base)` and `ContextSource.base` align? | Ensures target DN does not hit the wrong branch. |
| Are `@DnAttribute(index)` annotations right? | Computed DN matches RDN/OU without unintended moves. |
| Do `objectClass`, `cn`, `sn` satisfy the schema? | Server accepts create/update. |
| Does the bind account have matching rights? | ACLs may differ for add/modify/rename. |
| Using the right LDAP endpoint? | Avoids reading stale replicas or the wrong environment. |
| Does a custom repository fragment override `save`? | Do not assume the repository is always default. |
| Touching multi-valued fields? | Avoid replacing the entire set when editing one value. |
| Are other readers/writers updating concurrently? | Account for races and lost responses. |
| Integration test re-reading by real DN? | Proves directory state instead of trusting Java objects. |
| Do logs exclude credentials and sensitive data? | Meets security requirements. |

## 20. Conclusion and References

The key when diagnosing **`save` creating new entries or updating unexpectedly** is separating three decisions: **the repository choosing create vs. update**, **ODM resolving the DN from `@Id`/`@DnAttribute`**, and **the LDAP server accepting or rejecting the operation** based on existence, schema, and ACLs.

With default LDAP repositories, a null DN sends `save` down the create branch and a non-null DN sends it down the update branch, unless new-entity detection is customized (e.g., `Persistable.isNew()`). `save` never automatically becomes an upsert by `uid`. When business intent is explicit, using `LdapTemplate.create`, `update`, or `modifyAttributes` reduces ambiguity; always test real state against a directory and maintain clear handling for DN, duplicate, and unintended-edit errors.

Version-specific reference documentation:

- [Spring Data LDAP – Repositories and Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [Spring Data LDAP – SimpleLdapRepository API](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/support/SimpleLdapRepository.html)
- [Spring Data Commons – Entity State Detection Strategies](https://docs.spring.io/spring-data/ldap/reference/data-commons/is-new-state-detection.html)
- [Spring LDAP – Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP – LdapOperations create/update API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapOperations.html)
- [Spring LDAP – LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html)
- [RFC 4511 – LDAP Protocol, Add/Modify/Modify DN](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4514 – LDAP Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514)
- [RFC 4528 – LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528)
