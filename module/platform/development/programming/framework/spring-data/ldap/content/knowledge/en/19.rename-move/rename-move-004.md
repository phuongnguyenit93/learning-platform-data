# Impact of Changing a DN on Entity Identity

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **DN (Distinguished Name)** — an entry's locator name in LDAP — from the **persistent identity** of a business entity.
2. Understand the difference between renaming an **RDN**, moving an entry to another branch, and changing both RDN and parent branch.
3. Explain LDAP **Modify DN** and the roles of `newrdn`, `deleteoldrdn`, and `newSuperior` per RFC 4511.
4. Identify the impact of changing a DN on `@Id Name` in Spring Data LDAP, caches, loaded Java objects, group memberships, and attributes containing referencing DNs.
5. Distinguish `LdapTemplate.rename(...)` from updating an ODM object with `@DnAttribute`; do not assume both approaches share the same entry-preservation mechanics.
6. Design a safe DN change workflow and test against a directory: schema, permissions, TLS, name conflicts, references, subtrees, and timeout handling.

This lesson belongs to the **Rename and Move** chapter of the `SPRING_DATA_LDAP` module. The context is a Java application working with an LDAP directory service via repositories, mapping hierarchical entries to Java objects, performing CRUD operations, and querying via `LdapTemplate`. To change a DN properly, you need to combine knowledge of DN/RDN, `objectClass`, schemas, safe filters, connection security, and testing against a real directory.

## 1. DN Identifies an Entry by Position, Not as an Immutable ID

The Directory Information Tree (**DIT**) is the tree of LDAP entries. Each entry is identified by a DN, consisting of **RDNs** ordered from the most specific entry up to the root.

Example:

```text
dc=example,dc=org
├── ou=people
│   └── uid=an.nguyen
└── ou=alumni
```

Initial full DN:

```text
uid=an.nguyen,ou=people,dc=example,dc=org
```

Example entry data:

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
```

A DN has two properties you must keep in mind simultaneously:

- **It is the entry's current name in the directory**: used for lookups, DN binds, or group references.
- **It can change**: when an entry is renamed or moved, the new DN differs from the old DN, even though the underlying person, profile, or business account remains the same logical object.

Do not infer from "a DN is unique in the tree at a given moment" that "a DN never changes over an entity's lifetime." Conversely, do not assume an operation producing a new DN always preserves the physical entry: **how the operation is executed** determines whether the object is renamed in place or deleted and recreated.

### 1.1. Four Things Commonly Lumped Together as "ID"

| Concept | Example | Can it change? | What is it used for? |
| --- | --- | --- | --- |
| **DN** | `uid=an.nguyen,ou=people,dc=example,dc=org` | Yes, on rename/move | Locates the entry in the DIT |
| **RDN** | `uid=an.nguyen` | Yes, when renamed within the same branch | Distinguishes the entry from siblings under the same parent |
| **Attribute value** | `uid: an.nguyen` | Depends on schema/policy | Lookups, business logic, sometimes part of the RDN |
| **Stable identifier (if provided by server)** | `entryUUID` or `objectGUID` | Usually stable across internal renames, depending on server/operation | Tracks an entry across DN changes |

A persistent identifier **does not share one universal attribute name across all LDAP servers**. `entryUUID` is common in OpenLDAP and several directories; `objectGUID` is a key attribute in Active Directory. Readability, data type, immutability, and behavior during migrate/copy/recreate must be verified for the actual product and policy.

A business field like `employeeNumber` is only a persistent key if the organization truly enforces its uniqueness and non-reuse rules.

## 2. Three DN Change Scenarios to Distinguish

### 2.1. Rename: Change RDN, Keep Parent

```text
Before:
uid=an.nguyen,ou=people,dc=example,dc=org

After:
uid=an.tran,ou=people,dc=example,dc=org
```

The entry stays under `ou=people`, but the **RDN changes from `uid=an.nguyen` to `uid=an.tran`**. If `uid` is also a data attribute and the rename policy requires updating the login ID, related attributes must be kept in sync as permitted by the server.

### 2.2. Move: Keep RDN, Change Parent Branch

```text
Before:
uid=an.nguyen,ou=people,dc=example,dc=org

After:
uid=an.nguyen,ou=alumni,dc=example,dc=org
```

The user's relative name stays `uid=an.nguyen`, but its position in the DIT changes. If the application only searches under `ou=people`, the moved entry **no longer falls under that search base** and can "disappear" from results even though the account still exists.

### 2.3. Rename + Move: Change Both RDN and Parent

```text
Before:
uid=an.nguyen,ou=people,dc=example,dc=org

After:
uid=an.tran,ou=alumni,dc=example,dc=org
```

In LDAP, this can be **a single Modify DN request** if the server supports moving to the target parent within a valid scope. Do not assume every directory supports arbitrary moves across naming contexts, partitions, or servers.

```mermaid
flowchart TD
    A["Original entry: uid=an.nguyen,ou=people"] --> B["Rename: uid=an.tran,ou=people"]
    A --> C["Move: uid=an.nguyen,ou=alumni"]
    A --> D["Rename + move: uid=an.tran,ou=alumni"]
    B --> E["DN changes"]
    C --> E
    D --> E
    E --> F["Review @Id, DN references, caches, and ACLs"]
```

**Conclusion:** A DN change may leave user profile contents unchanged, yet **every client holding the old DN must reconsider how it locates the entry**.

## 3. Modify DN at the LDAP Protocol Layer

RFC 4511 defines the **Modify DN** operation (often also called *modrdn*, *rename*, *move*). The logical request includes:

```text
ModifyDNRequest
  entry         = current DN
  newrdn        = new RDN
  deleteoldrdn  = true or false
  newSuperior   = new parent DN (optional)
```

| Field | Meaning | Example |
| --- | --- | --- |
| `entry` | DN currently being changed | `uid=an.nguyen,ou=people,dc=example,dc=org` |
| `newrdn` | Entry's RDN after the operation | `uid=an.tran` |
| `deleteoldrdn` | Whether to keep or remove old RDN values from the entry's attributes | `true` / `false` |
| `newSuperior` | New parent DN, when moving to another branch | `ou=alumni,dc=example,dc=org` |

Per RFC 4511, if the new RDN's value is not yet present on the entry, the server adds it while performing Modify DN (if the schema permits). The `deleteoldrdn` field decides whether old RDN values no longer part of the new RDN are deleted from the entry's attributes or retained as ordinary values.

### 3.1. Meaning of deleteoldrdn

Suppose we rename `uid=an.nguyen` to `uid=an.tran`:

- `deleteoldrdn: 1`: the server removes the `an.nguyen` value from the old RDN attributes if no longer part of the new RDN, while ensuring `uid=an.tran` is on the entry.
- `deleteoldrdn: 0`: the server retains `an.nguyen` as a regular non-naming attribute value alongside `an.tran`.

**Do not treat `deleteoldrdn: 0` as a built-in login alias mechanism.** That also depends on whether `uid` allows multiple values, uniqueness rules, indexing, and authentication logic. If the application needs aliases, design dedicated attributes and policies.

Changes must also comply with the schema. The server may reject a request if removing a mandatory value violates constraints, or if the new RDN violates naming rules.

### 3.2. LDIF changetype: modrdn Example

A rename and move request represented in an LDIF change record:

```ldif
dn: uid=an.nguyen,ou=people,dc=example,dc=org
changetype: modrdn
newrdn: uid=an.tran
deleteoldrdn: 1
newsuperior: ou=alumni,dc=example,dc=org
```

Using an LDAP client in a **test environment**, for example:

```bash
ldapmodify -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=directory-admin,ou=service,dc=example,dc=org" -W \
  -f rename.ldif
```

This is a syntax illustration, not an instruction to run in production. The `rename.ldif` file must follow test policies; the parent `ou=alumni` must exist and the account must have rename/move permissions. `-W` prompts interactively for the password, avoiding putting passwords directly in the command.

### 3.3. Limitations of Modify DN

The server may reject the operation because:

- The old DN does not exist or the target DN already exists (`entryAlreadyExists`).
- The new parent does not exist (`noSuchObject`).
- The bind account lacks permissions to rename, remove from the old parent, or add under the new parent.
- It produces an invalid RDN/schema structure.
- Moving across naming contexts/partitions or servers is unsupported.
- The entry has a child subtree and the server disallows moving subtrees as requested.

**A Modify DN operation is not a guarantee that "all external references will update."** Updating DNs inside attributes like `member`, `manager`, or external systems depends on the directory's capabilities and configuration.

## 4. Impact on Java Identity in Spring Data LDAP

Spring LDAP Object-Directory Mapping (ODM) commonly uses `@Id` on a field of type `javax.naming.Name`:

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
    private String loginId;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public PersonEntry() {}

    public Name getDn() {
        return dn;
    }

    public String getLoginId() {
        return loginId;
    }
}
```

In this example:

- `@Id` represents the entry's **current LDAP DN**. It is not a numeric JPA ID or an immutable persistent key.
- `loginId` is the Java property mapped to the LDAP `uid` attribute, used for queries like `findByLoginId(...)`.
- `@Entry(base = "ou=people")` scopes the entry region in the ODM configuration. After moving to `ou=alumni`, the same repository type may no longer find the entry if the search base or entity constraint only covers `ou=people`.

### 4.1. What Happens to an Object Holding the Old DN After Rename?

Suppose `PersonEntry person` was loaded before the operation, and `person.getDn()` currently holds:

```text
uid=an.nguyen,ou=people
```

When the directory changes it to:

```text
uid=an.tran,ou=people
```

the loaded Java object **does not automatically learn the new DN** if the change happens outside its awareness. Lookups by the old DN may fail with not-found errors. Caches or maps keyed by the old DN will also fail or return stale data.

**Safe rule:** After a successful DN change, **re-read the entry using the new DN** or a supported stable key, update objects/caches, and synchronize reference stores. Do not keep using the stale object for writes under the assumption that `@Id` updated itself.

### 4.2. Impact on Repository CRUD

A repository such as:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByLoginId(String loginId);
}
```

has distinct concepts to separate:

| Task | Identification basis | Note when DN changes |
| --- | --- | --- |
| Lookup by DN | `Name`/`@Id` | Old DN is no longer a valid address |
| Derived query by `loginId` | LDAP `uid` attribute | Can still find the entry despite a move, **if** search scope still covers it and `uid` matches |
| Normal attribute update | Current DN plus schema/ACL | Do not treat changing `uid` used as the RDN as editing an independent field |
| Delete entry | Current DN | Deleting by old DN after a rename may fail |
| Cache/entity reconciliation | Usually DN or business key | Must define key-change policies, invalidation, and reference storage |

**Do not confuse:** "Querying by `uid` still finds the same person" does not prove "`uid` is an immutable ID"; if the login ID is also changed, both DN and `uid` can change.

## 5. Rename and Move via LdapTemplate

Spring LDAP exposes `LdapOperations.rename(Name oldDn, Name newDn)`, implemented by `LdapTemplate`. It accepts two DNs as `Name` instances.

The example below assumes `ContextSource` has base DN `dc=example,dc=org`; thus DNs supplied to `LdapTemplate` are **relative to the base**.

```java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonDnChangeService {

    private final LdapTemplate ldapTemplate;

    public PersonDnChangeService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void changeLoginRdn(String oldLoginId, String newLoginId) {
        if (oldLoginId == null || oldLoginId.isBlank()
                || newLoginId == null || newLoginId.isBlank()) {
            throw new IllegalArgumentException("loginId must not be blank");
        }

        Name oldDn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", oldLoginId)
            .build();

        Name newDn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", newLoginId)
            .build();

        ldapTemplate.rename(oldDn, newDn);
    }
}
```

**Explanation:**

1. Both `oldDn` and `newDn` sit under `ou=people` and are interpreted relative to the context source base.
2. `LdapNameBuilder.add("uid", value)` builds a syntactically valid RDN, avoiding raw string concatenation into DNs.
3. `rename(...)` executes a DN change through Spring LDAP/JNDI; it is not `modifyAttributes(...)` or entity `save(...)`.
4. The server enforces ACLs, schema, name collisions, and directory tree constraints. On failure, Spring LDAP translates JNDI errors into exceptions per its API.
5. After renaming, the client should **look up the new DN** and confirm the expected attribute/identity values.

In production code, the input DN may come from a freshly looked-up entry rather than being guessed from `uid`; this avoids issues where a user has a `cn=...` RDN or resides in another OU. The example above intentionally uses a fixed DN pattern to illustrate the API.

### 5.1. Moving with the Same RDN to Another OU

```java
public final class PersonMoveService {
    public void movePerson(LdapTemplate ldapTemplate, String loginId) {
        Name oldDn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", loginId)
            .build();

        Name newDn = LdapNameBuilder.newInstance("ou=alumni")
            .add("uid", loginId)
            .build();

        ldapTemplate.rename(oldDn, newDn);
    }
}
```

This example uses the same `javax.naming.Name`, `LdapTemplate`, and `LdapNameBuilder` imports as section 5. It requires `ou=alumni` to exist and the server to permit moving the entry. If the entity only maps under `@Entry(base = "ou=people")`, reading via the original repository after the move must be re-evaluated.

### 5.2. Can You Choose deleteOldRdn Directly via rename(...)?

The `LdapTemplate.rename(oldDn, newDn)` signature **has no `deleteoldrdn` parameter**. Whether the old RDN value is retained or removed depends on how Spring LDAP / the JNDI provider configures the operation. Do not deduce a specific value from the method signature alone; **test against the active provider/server** if the application requires retaining aliases or removing old values.

Also remember: in LDAP, **rename/move is not a copy-then-delete by default**. However, ODM APIs changing a DN may take a different strategy, as explained in the next section.

## 6. An Important Pitfall: ODM Update May Move via unbind + bind

Spring LDAP ODM provides the `@DnAttribute` annotation to map fields to RDNs. When `index` is declared, the mapper can compute the DN from the entity's components.

Example for an entry with RDN `uid` under `ou=people`:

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
    @DnAttribute(index = 0)
    private String loginId;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public PersonEntry() {}

    // Getters/setters needed for business code.
}
```

`@DnAttribute(index = 0)` lets the mapper reference the DN component closest to `@Entry(base)` in a single-RDN model. `@Attribute(name = "uid")` still specifies the LDAP attribute corresponding to the Java field `loginId`. DN computation must match the actual entry's RDN layout.

**Important:** The Javadoc for `LdapTemplate.update(Object)` describes what happens when the recomputed DN differs from the existing DN: the operation may be carried out via **`unbind(old)` followed by `bind(new)`**, rather than a Modify DN/`rename` command. That creates major differences regarding:

- Between the two operations there may be a window where the old entry is gone and the new entry is not yet created.
- If the new bind fails, restoring the original entry may be required.
- Server-assigned operational/stable identifiers (such as `entryUUID`) may change when an entry is deleted and recreated.
- Data excluded from entity mapping or server-managed attributes risk not being preserved.
- Auditing/replication may see this as a **delete + add**, rather than a rename of the same entry.

Therefore, **do not assume changing `loginId` and calling `save(...)` or `update(...)` preserves the entry's server identity**. Check the contract of your exact Spring Data LDAP / Spring LDAP version and test the actual directory behavior. When the business requirement is "rename the same entry while preserving internal IDs if supported by the directory," evaluate using `LdapTemplate.rename(...)`/Modify DN explicitly instead of simply editing a Java property and saving.

> **Identity distinction:** `@Id Name dn` on the entity is the **locator name**. `entryUUID`/`objectGUID`, when present, are typically **server-managed identifiers**. Changing a DN can preserve these values under Modify DN within the same directory, whereas delete-and-recreate or moving to another directory carries no such guarantee.

## 7. DN References in Groups and Related Data

DNs can be stored inside other attributes, especially in organizations using LDAP as an identity and authorization source.

Example `groupOfNames` group:

```ldif
dn: cn=report-readers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: report-readers
member: uid=an.nguyen,ou=people,dc=example,dc=org
```

After the user moves to:

```text
uid=an.nguyen,ou=alumni,dc=example,dc=org
```

the `member` value points to the **old DN** if the directory does not auto-update it. As a result, group membership checks may be wrong or Spring Security may fail to resolve roles as expected.

Places where DNs may be stored:

| Reference storage | Example | Risk when DN changes |
| --- | --- | --- |
| LDAP groups | `groupOfNames.member` | Group permissions no longer point to the current DN |
| Management relationships | `manager` | Reference to the manager becomes stale |
| External applications | DBs, workflows, directory sync | Storing DN as a key breaks lookups |
| Caches | Key = full DN | Stale cache hits occur or entries cannot be found |
| Authorization | Policies/ACLs containing DNs | Permissions change or apply to the wrong scope |
| Logs and audits | DNs in historical events | Must distinguish DN at event time from current DN |

Some directories offer a **referential integrity plugin**, overlay, or custom mechanism to update DN references. **Never assume it is always enabled** or that every referencing attribute type is covered. Even when the server fixes `member` automatically, external apps and your caches still need handling.

### 7.1. Subtree Moves Impact Child DNs

If moving a **parent OU**:

```text
ou=engineering,ou=people,dc=example,dc=org
  └── uid=an.nguyen,ou=engineering,ou=people,dc=example,dc=org
```

to:

```text
ou=engineering,ou=departments,dc=example,dc=org
```

then the full DN of child entries also changes if the server accepts the subtree move. This can create **many DN references needing updates**. Do not inspect only the parent entry afterward: check child entries and every system storing child DNs.

Never treat moving an entire subtree as a simple, risk-free operation in a large authorization system. Account for create/delete permissions under the parent, naming context limits, provider policies, caches, and replication sync.

## 8. Designing Application Identifiers When DNs Can Change

Not every application needs its own separate ID. However, if a system must track the same person across OU/RDN changes, define a **DN-independent identity key**.

An illustrative design:

```text
Business record (application database)
  externalIdentityKey = "directory-managed ID or guaranteed mapping"
  lastKnownDn         = "uid=an.nguyen,ou=people,dc=example,dc=org"
  loginId             = "an.nguyen"
```

During an LDAP rename/move:

1. Locate/record the entry using its current DN and, if supported, its stable ID.
2. Execute the DN change operation.
3. Verify the entry at the target DN and reconcile the **stable ID** (if available).
4. Update `lastKnownDn`, invalidate caches, and update DN references and external links.
5. Record an audit event with old/new DNs per security policy, without logging credentials.

Attributes to consider:

- **`entryUUID`**: used by several LDAP directories to represent an entry's internal identifier; may be an operational attribute and not always returned by default. Check read permissions and syntax.
- **`objectGUID`**: Active Directory's specific identifier attribute, typically binary; do not treat it as an ordinary string without proper client decoding.
- **`employeeNumber` / external ID**: reliable as a key only if data governance guarantees uniqueness, stability, and non-reuse.

**Never claim a universal "global immutable LDAP ID" across all servers.** Behavior across backup/restore, forest moves, sync/copy, delete/recreate, or migrations is specific to each system.

### 8.1. Distinguishing Identity, Address, and Login

```text
stable identity (if any): tracks "the same entity"
current DN:               the entity's address in the directory
login name (uid/mail):    value users enter to search/authenticate
```

A surname change may update `cn` without needing a DN change if the RDN is `uid`. A department transfer may change the OU in the DN while keeping `uid`. An account rename may change both DN and login ID. Do not collapse these three layers into one ambiguous `id` variable.

## 9. Safe DN Change Workflow in Spring Data LDAP

Changing a DN can directly affect login and authorization. The workflow should separate preparation, execution, and verification.

### 9.1. Before the Change

1. **Confirm intent:** renaming within the same OU or moving branches; what is the new RDN?
2. **Read the current entry** by DN, retrieving needed attributes and any server-provided stable ID.
3. **Verify target parent DN** exists; target DN is not taken; new RDN is schema-valid.
4. **Assess dependencies:** `member` groups, `manager`, ACLs, external apps, caches, subtrees, sync, and audits.
5. **Check permissions and connection:** executing account holds proper permissions on both old/new parents; connection uses TLS with certificate validation.
6. **Choose the explicit API:** `rename` for intentional DN changes; avoid accidentally triggering an ODM update that may unbind/bind.
7. **Prepare a recovery plan:** if the server lacks multi-system rollback, retain enough state to reconcile/fix references on failure.

Checking "target DN does not exist" before the request **does not replace execution-time conflict handling**: another actor can still create the target DN in between.

### 9.2. During Execution

```mermaid
flowchart TD
    A["Receive DN change request"] --> B["Validate input + business permissions"]
    B --> C["Read entry by existing DN/ID"]
    C --> D["Normalize target DN via LdapNameBuilder"]
    D --> E["Execute LDAP Modify DN / rename"]
    E --> F{"Outcome?"}
    F -->|"Success"| G["Re-read entry at new DN"]
    F -->|"Timeout or error"| H["Reconcile old/new DN; no blind retry"]
    G --> I["Verify identity, schema, references"]
    I --> J["Update caches, DB, group/manager per policy"]
    H --> K["Classify error, recover, or investigate"]
```

After a request times out, **never assume the operation did not happen**. The server may have changed the DN while the response was lost. Check the old DN, new DN, and stable ID before retrying to avoid duplicate operations causing incorrect results.

### 9.3. After the Change

Verify systematically:

- The entry is **no longer at the old DN** and **is present at the new DN**, via permitted search/lookup.
- Whether the stable ID remained intact if that is a critical requirement.
- `uid`/RDN/mandatory attributes match `objectClass` and the `deleteoldrdn` policy.
- `PersonRepository` and related search bases can still find the entry at its new location.
- Group memberships/authorization, `manager`, ACLs, and application references remain accurate.
- Caches and background sync have picked up the new DN.
- Where multiple replicas exist, propagation delay and consistency have been accounted for.

Do not expose sensitive full DNs in metric labels or broad logs; audits can record old/new DNs in an access-controlled store retained per policy.

## 10. Common Errors and Root Causes

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `NameNotFoundException` when looking up old DN | Rename/move already succeeded or old DN is wrong | Check new DN and stable ID; avoid blind retries |
| `NameAlreadyBoundException` / target name exists | Target DN collides with another entry | Check collision and uniqueness policy |
| Modify DN rejected | ACLs on entry/parent, schema, or naming context policy | Inspect server access logs; check permissions and move limits |
| Querying by `uid` after move returns empty | Search base/`@Entry(base)` no longer covers the new OU | Intentionally adjust query scope |
| Login fails even though user still exists | DN pattern in Spring Security points to old OU | Update DN resolution strategy; consider search-then-bind |
| Lost group membership after rename | Group `member` still holds old DN | Check referential integrity and update references properly |
| `entryUUID` changed after a "rename" | May have been deleted and recreated via ODM update or sync | Check executing API and audit delete/add/ModifyDN |
| Cache returns stale user | Keyed by full DN without invalidation | Use a stable identity key and update/invalidate cache |
| Error after timeout even though server moved entry | LDAP result never reached client; state unknown | Reconcile old/new DNs and ID before retrying |
| Child subtree no longer found | Parent OU was moved; child DNs changed accordingly | Update paths and references for the whole subtree |
| DN string with comma misinterpreted | Manual concatenation of unescaped RDN values | Use `Rdn` / `LdapNameBuilder` |
| Cross-server or cross-naming-context move rejected | Backend Modify DN limits | Check server capabilities; design a dedicated migration workflow |

## 11. Integration Testing Rename/Move with a Directory

Service unit tests can mock a `rename(oldDn, newDn)` port and verify business rules. However, **only a test directory** verifies actual Modify DN execution, schema compliance, LDAP permissions, and entry existence/identity.

### 11.1. Test Fixture

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=alumni,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: alumni

dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: cn=report-readers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: report-readers
member: uid=an.nguyen,ou=people,dc=example,dc=org
```

The fixture is dummy data only; configure the test LDAP server's schema, execution account, and TLS appropriately. Never run rename/move tests against production data.

### 11.2. Recommended Test Matrix

| Test case | What to verify |
| --- | --- |
| Rename `uid=an.nguyen` → `uid=an.tran` in same OU | Old DN not found; new DN holds entry and right attributes |
| Move to `ou=alumni` | New DN is right, entry sits in new search base; repository scoped to old OU no longer returns entry |
| `deleteoldrdn: 1` and `0` | Old attribute value removed or retained per server rules |
| Target DN already exists | Server rejects; original entry intact; no overwrite |
| Target parent does not exist | Returns error; original data not lost |
| Bind account lacks move permission | Operation fails; no sensitive information leaked |
| RDN containing comma or special chars | Builder preserves valid DN structure; no unintended branch created |
| Entry with children | Subtree move behavior follows server limits; child DNs verified |
| Group pointing to old DN | Whether auto-updated; if not, reference-fixing process works |
| Compare Modify DN vs ODM `update` | Whether stable IDs/operational attrs and audit logs differ |
| Timeout mid-rename | Retry/reconciliation neither duplicates nor loses entry |
| LDAPS/StartTLS connection | Certificate validated; passwords never logged |

**Specifically:** A test that only asserts `ldapTemplate.rename(...)` does not throw an exception **is insufficient**. Look up **both the old DN and new DN**, compare attribute values, and verify references and identity within scope.

## 12. Self-Check Exercise

Suppose an application has `ContextSource` base `dc=example,dc=org`. An initial entry is:

```text
uid=lan.tran,ou=people,dc=example,dc=org
```

The application needs to move the entry to:

```text
uid=lan.tran,ou=alumni,dc=example,dc=org
```

**Question A.** Is this an RDN change or a parent change? Does the entry's DN change?

**Question B.** For `LdapTemplate` using the base above, state the appropriate relative `oldDn` and `newDn`.

**Question C.** A group contains `member: uid=lan.tran,ou=people,dc=example,dc=org`. Can you conclude the server will automatically replace it with the new DN?

**Question D.** After the move, a previously loaded `PersonEntry` still holds the old `@Id Name dn`. Should you continue calling update with that object without re-reading it?

**Question E.** If the requirement is "preserve `entryUUID`," can you assume changing a `@DnAttribute` field and calling ODM `update` guarantees this?

### Suggested Answers

- **A:** This is a **move**, changing the parent from `ou=people` to `ou=alumni`; the RDN stays the same, but the full DN changes.
- **B:** `oldDn = uid=lan.tran,ou=people` and `newDn = uid=lan.tran,ou=alumni` (both relative to base `dc=example,dc=org`).
- **C:** No. Updating DN-valued references depends on the directory's referential integrity feature or application workflow.
- **D:** No. You must refetch/reconcile because the object still holds the old DN; updating blindly can fail or cause unintended side effects.
- **E:** No. Per `LdapTemplate.update(Object)` behavior, a changed DN may execute via `unbind + bind`; use an appropriate Modify DN mechanism and verify the ID on the server.

## 13. Core Takeaways

- A DN is an **entry's locator name in the directory tree**; rename/move changes the DN even though the business entity may remain the same.
- LDAP **Modify DN** supports changing RDNs, changing parents, and choosing whether to retain/remove old RDN values, subject to schema, ACLs, and server capabilities.
- `@Id Name` in Spring Data LDAP is the **current DN**, not an immutable ID. Java objects, caches, and non-LDAP data holding the old DN must be updated.
- **`LdapTemplate.rename` differs potentially in mechanics from ODM `update` recomputing the DN**; unbind/bind can affect server-managed IDs and data. Do not equate the two operations.
- Group `member`, `manager`, authorization rules, child DNs, external apps, and sync systems can all be affected by rename/move; **never assume the server updates all references automatically**.
- To achieve persistent identity, choose an ID **genuinely guaranteed** by the directory or business rules and test it across the entire lifecycle, including rename, delete/recreate, and migration.

## References

1. [RFC 4511 — LDAP: The Protocol, Section 4.9 Modify DN Operation](https://www.rfc-editor.org/rfc/rfc4511.html) — `newrdn`, `deleteoldrdn`, `newSuperior`, and constraints.
2. [Spring LDAP — LdapOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html) — `rename(Name oldDn, Name newDn)`.
3. [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html) — `rename` and differences with `update(Object)`.
4. [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html) — `@Entry`, `@Id`, `@DnAttribute`, DN computation, and mapping.
5. [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — repositories, CRUD, and LDAP queries.
6. [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html) — entry naming, schema, and data model.
7. [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html) — DN syntax and escaping.
