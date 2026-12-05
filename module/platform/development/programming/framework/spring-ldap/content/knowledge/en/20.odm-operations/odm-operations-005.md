# Deleting Objects and Verifying DNs in Spring LDAP ODM

When an application has a Java object mapped from LDAP, **deleting the object** looks simple: call `ldapTemplate.delete(person)`. However, an LDAP Delete operation acts on an **entry at a Distinguished Name (DN)**, not a "table row with a primary key" as in a relational ORM. A Java object may hold a stale DN, a DN misassigned by the client, or a DN computed from modified identifier fields. If the application does not verify the DN and allowed scope, a very short delete command can remove the wrong account.

This lesson belongs to the **ODM operations** chapter of **SPRING_LDAP**. Learners will practice `delete(Object)` in Object-Directory Mapping (ODM), distinguish it from `unbind(Name)`, read and verify `@Id`, compare relative DNs against `ContextSource`'s base, handle renamed/moved entries, safeguard delete operations, and design tests. The examples use Spring LDAP with a test LDAP server, secure connections, and appropriate permissions.

## 1. What Does Deleting an Object via ODM Actually Delete?

Suppose the directory has the entry:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
mail: an@example.org
~~~

ODM maps that entry to `PersonEntry`. When calling:

~~~java
ldapTemplate.delete(person);
~~~

Spring LDAP uses **ODM metadata** to determine the entry's DN and then instructs the server to perform an **LDAP Delete**. The delete command operates on the entry in the Directory Information Tree (DIT)—it does not just clear Java fields, does not automatically clean up all group references, and does not delete an entire subtree with child entries by default.

~~~mermaid
flowchart TD
    A["Receive account deletion request"] --> B["Verify business authorization"]
    B --> C["Build DN from trusted key"]
    C --> D["Check DN is within allowed scope"]
    D --> E["Read actual entry via findByDn"]
    E --> F["Verify identity / objectClass"]
    F --> G["LdapTemplate.delete(entity)"]
    G --> H{"LDAP Delete succeeded?"}
    H -->|Yes| I["Verify state, write audit"]
    H -->|No| J["Classify error, do not assume deleted"]
~~~

**Core point:** `delete(Object)` does not itself act as an authorization mechanism or validate all attributes at deletion time. Server behavior depends on the DN, permissions, and entry state when the request arrives.

### Comparing Related APIs

| API | Required Input | Meaning |
|---|---|---|
| `ldapTemplate.delete(person)` | Object with `@Entry`, `@Id`, and/or `@DnAttribute` metadata | Deletes the entry ODM resolves from the object |
| `ldapTemplate.unbind(relativeDn)` | Relative DN of the entry | Deletes the entry at DN without needing an ODM object |
| `ldapTemplate.unbind(relativeDn, true)` | DN and recursive flag | Recursively deletes a subtree if supported by version; dangerous if DN is wrong |
| `ldapTemplate.findByDn(dn, PersonEntry.class)` | DN and ODM type | Reads entry to verify before/after operation |
| `ldapTemplate.update(person)` | ODM object | Modifies entry; not a delete |
| `ldapTemplate.create(person)` | New ODM object | Adds entry; not a delete |

**Do not confuse** `ldapTemplate.delete(Object)` with an LDAP **Bind** used for authentication. Nor confuse it with Spring LDAP's `unbind(Name)` method: "unbind" in this directory-operation API deletes an entry, unlike the *LDAP protocol Unbind* that closes an LDAP session.

## 2. Requirements for a Class to Work with `delete(Object)`

Under Spring LDAP ODM, the entity needs annotations from `org.springframework.ldap.odm.annotations`, specifically:

- `@Entry`: describes the LDAP object classes the domain object represents and may declare a `base`.
- `@Id`: marks the field carrying the DN, of type `javax.naming.Name` or a type compatible with the ODM contract.
- `@Attribute`: maps attributes such as `uid`, `cn`, and `sn` to Java fields.
- `@DnAttribute`: allows ODM to compute the DN from RDN components when the entity is designed that way.
- `@Transient`: excludes application-only fields from LDAP mapping.

Account entity example:

~~~java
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

    public PersonEntry() {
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

    public String getCommonName() {
        return commonName;
    }

    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }

    public String getSurname() {
        return surname;
    }

    public void setSurname(String surname) {
        this.surname = surname;
    }
}
~~~

This is an object mapping for an `inetOrgPerson` entry. The LDAP classes `top`, `person`, `organizationalPerson`, and `inetOrgPerson` are **distinct** from the Java class `PersonEntry`. In LDAP, the DN is the entry's location identifier; `uid` is simply an attribute that may serve as the RDN.

At deletion time, **the `dn` field matters more than what user display name happens to be**. If `dn` points to a different entry, the operation can target the wrong object.

### How Do `@Id` and `@DnAttribute` Determine the DN?

The `LdapTemplate.delete(Object)` API documentation describes two paths:

1. **`@Id` already has a value:** uses the DN from the `@Id`-annotated field to identify the entry.
2. **`@Id` is unset:** ODM attempts to **compute the DN** from `@DnAttribute` fields configured for name calculation.

Snippet illustrating `@DnAttribute`:

~~~java
import org.springframework.ldap.odm.annotations.DnAttribute;

@Attribute(name = "uid")
@DnAttribute(value = "uid", index = 0)
private String uid;
~~~

This is just **one field inside a class**; a complete entity still needs `@Entry` and `@Id`. With `@Entry(base="ou=people")`, appropriate DN metadata lets ODM compute `uid=an,ou=people` when `@Id` has not been assigned.

In deletion workflows, **never let RDN fields supplied arbitrarily by an HTTP request become the deletion DN without verification**. A safer practice is to take a verified business key, construct the DN under an allowlisted branch, and read the entry back from LDAP before calling `delete`.

## 3. Checking the DN: Relative DN, Full DN, and `ContextSource` Base

Suppose:

~~~text
ContextSource base: dc=example,dc=org
@Entry.base:        ou=people
Entry full DN:      uid=an,ou=people,dc=example,dc=org
Relative DN:        uid=an,ou=people
Leaf RDN:           uid=an
~~~

Several easily confused items:

| Component | Role | Note |
|---|---|---|
| `ContextSource.base` | Base DN of the Spring LDAP connection | Many `LdapTemplate` operations accept DNs relative to this base |
| `@Entry.base` | Base used in ODM metadata, especially when computing DN from `@DnAttribute` | Does not create a container entry |
| `@Id Name dn` | DN of the managed entry | If explicitly set, ODM uses this name |
| `uid` in `@Attribute` | Attribute value | Does not guarantee uniqueness across the entire DIT |
| `uid=an` in DN | A single RDN | Does not replace the full parent path |

Passing a full DN again on top of `ContextSource.base` can cause the application to look under the wrong branch. Conversely, using only `uid=an` when the real account lives under `ou=people` can also point to the wrong DN.

In the example, build:

~~~java
Name personDn = LdapNameBuilder.newInstance()
        .add("ou", "people")
        .add("uid", "an")
        .build();

// Corresponding result: uid=an,ou=people
// ContextSource operates under base dc=example,dc=org.
~~~

Do not rely on `String.replace`, `split(",")`, or concatenating `uid + ",ou=people"` when building DNs from input: commas, plus signs, equals signs, spaces, and escape sequences carry special meaning under RFC 4514.

### A DN Is a Structured Name, Not a Suffix-Matched String

Suppose deletions are only allowed for users under `ou=people`. Checking:

~~~java
if (dn.toString().endsWith("ou=people")) {
    // Not safe enough.
}
~~~

is not a proper DN relationship check. Text representations can vary in escaping, whitespace, or RDN delimiters; string suffix checks themselves also fail to validate child depth.

**Use `LdapName`/`Name`** and compare RDN components. Do not treat a DN like an OS file path or a URL.

## 4. Designing Account Deletion Around a Trusted DN

Example of a service allowed to delete **only direct user entries under `ou=people`**. It does not accept arbitrary DNs from clients; it only takes a UID verified by the business layer.

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonDeletionService {
    private final LdapTemplate ldapTemplate;

    public PersonDeletionService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void deleteDirectPerson(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid is required");
        }

        Name targetDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", uid)
                .build();

        // Fetch the actual entry from the server instead of trusting a client-supplied object.
        PersonEntry current =
                ldapTemplate.findByDn(targetDn, PersonEntry.class);

        if (current == null || current.getDn() == null) {
            throw new IllegalStateException("Person not found");
        }

        if (!targetDn.equals(current.getDn())) {
            throw new IllegalStateException("Unexpected LDAP DN");
        }

        if (!uid.equals(current.getUid())) {
            throw new IllegalStateException("Unexpected LDAP identity");
        }

        ldapTemplate.delete(current);
    }
}
~~~

**Meaning of each step:**

1. The service layer must already **authenticate the caller, check delete permissions**, and ensure the UID belongs to the business domain.
2. `LdapNameBuilder` constructs the DN under a **fixed parent**, preventing clients from submitting a DN in another OU.
3. `findByDn` reads the object via `@Entry`/`@Id` metadata to inspect the actual entry.
4. Comparing `targetDn` with the retrieved DN catches abnormal mapping/base mismatches.
5. Comparing the entry's UID against the requested UID; for higher assurance, also verify a server-stable identifier.
6. `delete(current)` issues the delete operation for the entry referenced by `@Id`.

**This is an illustrative pattern, not an atomic conditional-delete guarantee.** Between `findByDn` and `delete`, the entry could be deleted or replaced by another process. When that race matters, use business-level locking or server-side conditional checks (if supported); reading then deleting is a *best effort* check.

### When Should You Avoid `delete(Object)`?

If the application only has the exact DN and does not need object mapping, `ldapTemplate.unbind(targetDn)` expresses direct leaf-entry deletion. Conversely, when an ODM object has already been loaded from LDAP and you want to preserve an entity-based CRUD model, `ldapTemplate.delete(person)` fits better.

**Do not use `delete(Object)` as a shortcut to skip DN validation.** ODM only assists with mapping; it does not replace authorization logic or parent allowlisting.

## 5. Checking DNs with `LdapName` and Allowlist Boundaries

In a multi-branch repository, ensure the target DN lies **beneath an allowed base**, and is never the base itself. When deleting **direct child accounts only**, also enforce exact depth of one level.

Example helper reading `Name` and validating structure:

~~~java
import javax.naming.Name;
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;

public final class DnGuards {
    private static final LdapName ALLOWED_PARENT;

    static {
        try {
            // DN relative to ContextSource base dc=example,dc=org.
            ALLOWED_PARENT = new LdapName("ou=people");
        } catch (InvalidNameException impossible) {
            throw new ExceptionInInitializerError(impossible);
        }
    }

    private DnGuards() {
    }

    public static void requireDirectChild(Name rawDn) {
        if (rawDn == null) {
            throw new IllegalArgumentException("DN is required");
        }

        final LdapName dn;
        try {
            dn = new LdapName(rawDn.toString());
        } catch (InvalidNameException invalid) {
            throw new IllegalArgumentException("Invalid LDAP DN", invalid);
        }

        // LdapName orders RDNs with the root at index 0.
        if (!dn.startsWith(ALLOWED_PARENT)
                || dn.size() != ALLOWED_PARENT.size() + 1) {
            throw new IllegalArgumentException("DN outside allowed OU");
        }

        // Beyond structural checks, also verify the RDN is uid,
        // along with the entry's objectClass and identity in LDAP.
        if (!dn.getRdn(dn.size() - 1).getType().equalsIgnoreCase("uid")) {
            throw new IllegalArgumentException("Expected uid RDN");
        }
    }
}
~~~

**Explanation:** With `LdapName`, RDN components are parsed according to DN rules, unlike splitting strings on commas. `startsWith(ALLOWED_PARENT)` checks prefix hierarchy **in `Name`'s internal RDN order**, where the base sits at the start of the list. The check `size() == parent.size() + 1` allows **only direct children**, blocking deletion of the parent OU or grandchild entries.

Important security notes:

- This is an application-level **scope guardrail**, not a replacement for ACLs on the LDAP server.
- If multiple child OUs must be permitted, design explicit rules and allow deleting only expected object classes.
- Never rely solely on string suffix `endsWith("ou=people")`, which violates DN semantics.
- If `ContextSource` uses a different base than this example, `ALLOWED_PARENT` must be expressed in the same DN coordinate system.
- Multi-valued RDNs or special characters must be constrained according to real schema and business rules.

In account-deletion code, **fixing the parent and building the DN from UID** is generally simpler and safer than exposing an API that accepts arbitrary DN strings. DN guards like the above are helpful when calls originate from multiple sources or external DN inputs.

## 6. Stale or Invalid `@Id`: Why Guard Against It?

Consider an entity's lifecycle:

~~~text
T0: Read uid=an,ou=people               -> person.dn = oldDn
T1: Admin moves entry to ou=alumni      -> entry gets new DN
T2: App calls delete(person)            -> still carries oldDn
~~~

The issues here:

- The entry at the old DN may **no longer exist**; deletion will fail.
- A **different** entry may have been created at the old DN after T1, if server and policy allow it.
- If the application caches ODM objects for a long time, attributes and identifiers may also be stale.
- Modifying `uid` or a `@DnAttribute` field can alter DN computation when the entity lacks an explicit `@Id`.

**Do not treat DN as an immutable identifier across renames/moves.** For directories providing a server-assigned stable ID attribute (such as `entryUUID` or `objectGUID` depending on product), you can use that ID to verify identity in the pre-delete read step. However, there is no universal stable ID attribute guaranteed across all LDAP servers.

### When `@Id` Is Null, ODM May Compute the Wrong Target If Data Changed

Spring LDAP documentation notes that `delete(Object)` attempts to compute the DN from `@DnAttribute` if no DN is set in `@Id`. That is convenient for CRUD, but risky when identifier values come from unverified requests.

Example entity declaration:

~~~java
@Entry(base = "ou=people",
       objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"})
public class PersonByDnAttribute {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    @DnAttribute(value = "uid", index = 0)
    private String uid;

    @Attribute(name = "cn")
    private String cn;

    @Attribute(name = "sn")
    private String sn;
}
~~~

If code constructs an instance with only `uid` from user input, leaves `dn == null`, and calls `delete(instance)`, ODM can infer the DN from UID and `@Entry.base`. **Do not use this pattern for public deletion endpoints.** Build the target DN within an allowed scope and verify the real entry, or require `@Id` to come from an object freshly read from LDAP.

### Does Checking the DN Before and After Delete Give an Absolute Guarantee?

No. Two lookups show **state at two distinct points in time**, without creating a transaction between read and delete. If another object is recreated at the exact same DN in between, the operation could hit the new object. For strict requirements, consider:

- Enforcing tight LDAP permissions on the target OU.
- Marking a "deleting" state, coordinating business-level locks, and pausing concurrent provisioning.
- Checking whether the server supports LDAP Assertion Control (RFC 4528) or product-specific CAS/transaction mechanisms; use only after verifying API and product policy.
- Auditing DN, stable ID, and result codes; never assume "pre-lookup succeeded" equals an atomic guarantee.

## 7. Deleting a Leaf Entry Differs from Deleting a Subtree with Children

Standard LDAP Delete only succeeds on **leaf entries** (having no child entries). If a parent entry still has children, the result may be `notAllowedOnNonLeaf` (**66**).

~~~text
dc=example,dc=org
└── ou=people                    [parent entry]
    ├── uid=an                   [leaf entry]
    └── ou=contractors           [parent entry]
        └── uid=binh             [leaf entry]
~~~

When `person.dn` is `uid=an,ou=people`, `delete(person)` targets a leaf entry. But if a domain object represents `ou=contractors,ou=people`, directly deleting that entry while `uid=binh` still exists will be rejected by standard LDAP servers.

| Command | Scenario | Remarks |
|---|---|---|
| `ldapTemplate.delete(person)` | User entity is a leaf | Uses `@Id` DN or DN computed from ODM metadata |
| `ldapTemplate.unbind(dn)` | Delete leaf entry by DN | Does not require a domain object |
| `ldapTemplate.unbind(dn, true)` | Need to delete a branch containing multiple entries | Must be tightly restricted; risks mass deletion |
| Calling `delete(ouEntity)` when OU has children | Entry is not a leaf | Do not assume ODM deletes the entire subtree automatically |

**Never add the recursive flag just to "fix" a non-leaf deletion error** when the actual goal is deleting a single account. Doing so can mask a DN mistakenly pointing to a container. Treat error 66 as a stop signal to inspect the target object.

When business logic genuinely needs to delete a branch, use a separate workflow: preview entry count, confirm root DN, protect out-of-scope branches, clean up level by level children-first or use supported server features, reconcile, and prepare a recovery plan.

## 8. Cross-Checking `objectClass` When Verifying a DN

A syntactically valid DN inside an allowed OU is **not enough** to prove the entry is a user account. An LDAP entry could be a group, an organizationalUnit, or a server-specific type.

Example:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
~~~

To delete a user account safely, the application can verify:

1. The entry is read using the target DN.
2. The `objectClass` set reflects a supported entry type, such as `inetOrgPerson`.
3. Identifier values such as `uid` or a stable key match business requirements.
4. The object is not on a protected list of system/service accounts.
5. The DN remains inside a policy-compliant OU.
6. The requester holds application-level permission to delete that account.

`@Entry.objectClasses` metadata helps ODM recognize matching entries during mapping. However, **do not assume calling `delete(Object)` automatically reads and verifies the full `objectClass` set on the server right before deleting**. When strict guarantees are needed, perform a lookup/verification step and consider server-side conditional delete controls.

Some servers add extended object classes or operational attributes. When checking, account for inherited and auxiliary classes; do not require "exact match to four literal strings" if the real environment permits valid additional classes.

## 9. Error Handling and Meaning of `delete(Object)` Results

The `ldapTemplate.delete(Object)` method does not return a "deleted" boolean. If an LDAP or mapping error occurs, Spring LDAP throws an exception. Depending on provider and version, Java exceptions map differently from LDAP result codes.

| LDAP Result Code | Name | Meaning in Delete |
|---|---|---|
| **0** | `success` | Server accepted the delete operation |
| **32** | `noSuchObject` | Entry no longer exists at DN or path not found |
| **34** | `invalidDNSyntax` | Invalid DN syntax |
| **50** | `insufficientAccessRights` | Bind identity lacks delete permissions |
| **53** | `unwillingToPerform` | Server refused due to policy |
| **64** | `namingViolation` | Naming/location rule issue (if enforced by server) |
| **66** | `notAllowedOnNonLeaf` | Entry still has child entries |
| **80** | `other` | Other error; requires appropriate diagnostics |

Beyond server results, **mapping** errors can occur in the application:

- Class lacks valid `@Entry`/`@Id` metadata.
- Passed object is `null`.
- Missing `@Id` and missing/invalid `@DnAttribute` to compute DN.
- DN built incorrectly or supplied relative to the wrong base.
- `findByDn` cannot map attributes because actual schema differs from the model.

Do not collapse all errors into "account does not exist". If permissions are missing or the connection drops, the server may not have deleted the entry.

### Idempotent Deletion Must Be Explicitly Defined

Some APIs want "delete account" to mean **after the request, the account no longer exists**, even if previously deleted. In that case, `noSuchObject` may be treated as acceptable **only if** the DN was properly validated and you are sure it truly represents an absent entry.

Be careful though:

- Some servers under restricted permissions mask existence with a "not found"-like response.
- Timeouts do not tell you whether the request already executed.
- After a rename/move, the entry may have moved to a new DN rather than being deleted.
- If business logic needs to audit every successful deletion, "already absent" is a different state from "just deleted".

**Permission errors, network errors, and non-leaf errors must never be treated as success.**

## 10. When Delete Succeeds, What Still Remains?

LDAP Delete removes the entry at the DN, but does not automatically clean up data in related systems.

For example, a group has:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an,ou=people,dc=example,dc=org
~~~

After deleting `uid=an,ou=people`:

- The `member` attribute may **still contain the deleted DN**.
- Search caches, principal mappings, sessions, and other applications may still hold old references.
- The LDAP server may support a referential integrity plugin that updates references automatically, but that depends on product and configuration.
- Audit and data-archival systems follow their own retention policies.

Therefore, define explicit **pre- and post-deletion workflows**: remove group memberships if needed, invalidate sessions, clear or update caches, write audit logs, and check retention rules. None of these are performed automatically by `@Entry` or `delete(Object)`.

### Soft Delete Is Not `delete(Object)`

If the business requirement is "disable login while retaining data", perform a server-appropriate status modification or move the entry to an archive OU, not `delete(Object)`. Standard LDAP Delete has no universal "recycle bin" across all servers. Product-specific recycle bin features must be evaluated separately.

## 11. Safe Workflow: Preview → Verify → Delete → Reconcile

For critical accounts, design a dedicated workflow:

~~~mermaid
flowchart TD
    A["Receive delete request by UID/ID"] --> B{"Authorization valid?"}
    B -->|No| Z["Reject"]
    B -->|Yes| C["Build target DN under allowlisted OU"]
    C --> D["Parse/validate DN and entry type"]
    D --> E["Lookup current entry"]
    E --> F{"DN + identity + policy match?"}
    F -->|No| Z
    F -->|Yes| G["Check dependencies, save audit, confirm"]
    G --> H["LdapTemplate.delete(entity)"]
    H --> I{"Operation succeeded?"}
    I -->|No| J["Log error and reconcile actual state"]
    I -->|Yes| K["Read back by DN and update dependencies"]
~~~

Concrete steps:

1. **Identify actor and business permissions.** An LDAP account with write access does not mean every API caller may delete.
2. **Select target using a trusted business key.** Never let clients set `@Id` arbitrarily.
3. **Build and validate the DN** under an allowed OU, protecting the directory root and administrative OUs.
4. **Read the current object.** If needed, verify objectClass, UID, stable identifier, and lock status.
5. **Check references/retention** before issuing a destructive operation.
6. **Execute delete** via `ldapTemplate.delete(object)` or `unbind(dn)` per design.
7. **Reconcile post-operation**; when lookup finds nothing, still account for ACLs and replication.
8. **Record controlled audit logs** without logging passwords, sensitive values, or connection credentials.

No step in this workflow guarantees atomicity between LDAP and another database. When coordinating multiple data sources, design compensating processes or appropriate intermediate states.

## 12. How `findByDn`, `search`, and `lookup` Differ for Verification

Common choices in Spring LDAP:

| Method | Characteristics | When to Use |
|---|---|---|
| `findByDn(dn, PersonEntry.class)` | ODM maps entry by class at DN | Need the loaded object to verify before calling `delete(Object)` |
| `lookup(dn)` or mapper | Reads attributes at a specific DN | Need to inspect objectClass/attributes outside the model |
| `search(query, mapper)` | Searches by base/filter/scope, possibly multiple entries | DN unknown; need to find candidates then verify |
| `findOne(query, PersonEntry.class)` | Finds one matching object by query | Only when conditions truly identify a single unique entry |

If a user supplies UID `an`, searching the whole directory may find **multiple** entries with the same UID under different OUs. Never pick the first match and delete without verifying the OU and DN.

When the DN is known, `findByDn` or direct lookup avoids filter ambiguity. However, **both still operate under current read permissions**, so a negative result does not prove the entry physically does not exist if ACLs hide data.

### Example Filter to Find Candidates Before Deletion

~~~java
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery q = query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(uid);

List<PersonEntry> matches =
        ldapTemplate.find(q, PersonEntry.class);

if (matches.size() != 1) {
    throw new IllegalStateException(
            "Expected exactly one authorized LDAP person");
}
~~~

Even then, **still verify** that the returned element's DN sits under an allowed parent, especially if deletion rights are scoped to a specific OU. Filters built with the query builder escape values, but **escaping does not replace authorization**.

## 13. Deleting Objects Under Concurrent Rename, Delete, or Re-Creation

Three common race scenarios:

| Concurrent Event | Risk | Appropriate Handling |
|---|---|---|
| Process A reads `uid=an`, Process B deletes first | A gets `noSuchObject` on delete | Handle idempotency per policy, re-read if needed |
| A reads old DN, B moves entry to another OU | A deleting old DN may fail | Do not search the whole tree and delete any object matching that UID |
| A reads entry, B deletes and creates another entry at same DN | A may delete the new entry if relying solely on DN | Use stable keys/identifiers, server assertions if supported, or business coordination |

**Find-then-delete by DN is a two-operation sequence**, not a transaction. `@Id` alone provides no cross-server optimistic locking mechanism. Some LDAP servers support assertion controls to enforce data conditions at delete time; if that level of safety is required, select the appropriate API/connection and verify actual control support.

For accounts managed across multiple systems, a safer option can be **disabling and waiting for a reconciliation cycle** before permanent deletion. That is a business decision guided by retention policies.

## 14. Testing `delete(Object)` and DN Guards

Run tests in an isolated LDAP environment with appropriate schema and ACLs. Seed clear test data and ensure cleanup never deletes outside the test branch.

| Scenario | Input Data | Expected Result |
|---|---|---|
| **Delete valid leaf entry** | `PersonEntry` with valid `@Id` | Deletion succeeds; old DN is gone |
| **Null `@Id`, missing `@DnAttribute`** | ODM object cannot compute DN | DN resolution error; no blind delete sent |
| **DN outside allowlist** | Entry in `ou=admins` | Application rejects before calling LDAP |
| **DN points to root OU** | `ou=people` | Guard blocks deletion |
| **Multi-level child DN when only direct child allowed** | `uid=an,ou=team,ou=people` | Guard rejects due to RDN depth |
| **Non-existent entry** | Valid DN with no object | Handle `noSuchObject`/readback per policy |
| **Non-leaf entry** | OrganizationalUnit with children | `notAllowedOnNonLeaf` error; subtree not deleted |
| **DN built from UID with special characters** | e.g., UID containing a comma if policy allows | RDN properly escaped; does not target wrong entry |
| **Stale DN after move** | Cached object holds `oldDn` | Does not automatically delete at another location by UID |
| **DN reuse from delete + re-create** | Concurrent operations | Identify race risk; apply suitable safeguards |
| **Insufficient LDAP permissions** | Bind account lacks delete rights | Never treat error as success |
| **Connection lost mid-command** | Timeout after sending delete | Re-read state; do not assume deleted or failed |
| **Group still holds old DN** | `member` points to deleted person | Detect/update references per policy |

**Mock tests** can verify that `ldapTemplate.delete()` is called only after guards pass and the object is verified. **Integration tests** against an LDAP server are necessary to test ACLs, result codes, schema, and real deletion behaviors.

### Case Study Exercise

Suppose the system is allowed to delete employees only directly inside:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=mai
│   └── ou=contractors
│       └── uid=binh
└── ou=admins
    └── uid=operator
~~~

**Tasks:**

1. Identify which entry is allowed by the "direct child of `ou=people`" guard.
2. Why must you not validate using `dn.toString().endsWith("dc=example,dc=org")`?
3. If `PersonEntry` has `@Id = uid=mai,ou=people`, which ODM call performs the deletion?
4. If `@Id` is empty but `@DnAttribute` is configured for UID, what does ODM do?
5. If the entry is moved to `ou=alumni` after being read, what problem occurs when deleting using the old DN?
6. If `uid=mai` appears in a group's `member` attribute, how should post-deletion state be checked?

**Suggested answers:**

- `uid=mai,ou=people` is a direct child and passes the guard. `uid=binh,ou=contractors,ou=people` is not a direct child; `uid=operator,ou=admins` is outside the allowed scope.
- A domain suffix only says the entry lies somewhere in a broad subtree; it does not prove it sits directly under the allowed OU. Moreover, raw string comparison ignores RDN semantics and escaping.
- Call `ldapTemplate.delete(person)` after verifying business permissions, DN, and identity.
- When `@Id` is absent, ODM **attempts to compute the DN** from `@DnAttribute` fields that have sufficient metadata. Never rely on untrusted input for deletions.
- The old DN may no longer exist or could have been reused for a different object; verify state and identity rather than deleting by assumption.
- Check group memberships, referential integrity plugins (if present), and update required references.

## 15. Misconceptions to Avoid

| Misconception | Correct Understanding |
|---|---|
| "`delete(Object)` finds the entry by all fields of the object." | ODM resolves the DN from `@Id` or `@DnAttribute`; it does not match all fields by default. |
| "`@Id` is just the UID." | `@Id` is a structured DN; UID is an attribute that may act as one RDN. |
| "`@Entry.base` auto-creates missing parent entries." | Base is location metadata; it does not perform LDAP Add. |
| "Having a Java object means no DN verification is needed." | Stale/wrong DNs can delete the wrong entry or fail. |
| "Checking DN string suffix is enough to validate an OU." | Parse the DN and compare by RDNs, enforcing depth and entry type rules. |
| "`delete(person)` can delete an entire OU if it has children." | Standard LDAP Delete only removes leaf entries; non-empty OUs return error 66. |
| "Lookup before delete guarantees no race-condition mis-deletes." | Lookup and delete are two separate operations, not atomic without dedicated controls. |
| "Entry missing after delete means all groups are updated." | Group references may remain, depending on server/plugins. |
| "Timeout means delete did not run." | The server may have applied the command before the connection dropped. |
| "`unbind(dn, true)` is a fix for all delete errors." | It performs recursive deletion and risks mass removal if the DN is wrong. |

## References

- [Spring LDAP Reference — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): ODM metadata, `@Entry`, `@Id`, `@DnAttribute`, and CRUD with `LdapTemplate`.
- [Spring LDAP API — LdapOperations](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapOperations.html): contracts for `delete(Object)`, `findByDn(...)`, and DN handling.
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `delete(Object)`, `unbind(Name)`, and `unbind(Name, boolean)`.
- [Spring LDAP API — @Entry](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/annotations/Entry.html): object classes metadata and base DN.
- [Java SE — LdapName](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/LdapName.html): parsing and comparing RDN components.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Delete operation and LDAP result codes.
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN representation and escaping.
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528): server-side conditional checks if supported by deployment.

## Key Takeaways

**Deleting an object in Spring LDAP ODM means deleting the entry at a specific DN.** `LdapTemplate.delete(object)` relies on `@Entry` metadata and the DN from `@Id`; if `@Id` is unset, ODM may compute the DN from `@DnAttribute`. Before deleting, construct and **validate the DN by RDN structure**, ensure the target lies within an allowed OU, verify the current object, and enforce authorization. Standard delete fits leaf entries; for non-empty branches, never switch blindly to recursive deletion. Treat deletion outcomes, errors, race conditions, and DN references as parts of a single safe operational workflow rather than automatic ODM behavior.
