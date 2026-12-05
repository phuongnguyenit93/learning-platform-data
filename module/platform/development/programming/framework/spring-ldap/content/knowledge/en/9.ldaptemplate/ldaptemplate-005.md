# Renaming Entries and Changing DNs

When an employee changes their login ID, transfers to another unit, or a group is renamed, an application may need to change an entry's **Distinguished Name (DN)** in LDAP. In **Spring LDAP**, `LdapTemplate.rename(...)` provides this operation, yet the outcome is not merely "changing a display name": a DN is the **entry's location in the Directory Information Tree (DIT)**. Changing a DN can affect child entries, access permissions, DN-linked data, and external systems storing the DN as an identifier.

This lesson belongs to the **LdapTemplate** chapter of the **SPRING_LDAP** module. It focuses on renaming/moving entries with `LdapTemplate`, building names via `LdapNameBuilder`, the semantics of the LDAP **Modify DN** operation, error handling, and testing against a real directory. These principles also remain valuable when using `LdapClient` or Object-Directory Mapping (ODM), since all rely on DNs, schemas, filters, `ContextSource`, and server permissions.

**Learning Outcomes:**

- Distinguish changing an **RDN** from moving an entry to a different **parent DN**.
- Explain the four fields `entry`, `newrdn`, `deleteoldrdn`, and `newSuperior` of LDAP Modify DN per RFC 4511.
- Use `LdapTemplate.rename(Name, Name)` and `rename(String, String)` with relative DNs matching `ContextSource.base`.
- Construct DNs containing special characters safely instead of concatenating user input strings.
- Predict the impact of renaming on naming attributes, child entries, groups with `member`, applications storing DNs, and the `entryUUID` attribute.
- Recognize `NameNotFoundException`, `NameAlreadyBoundException`, insufficient permissions, schema violations, and operations unsupported by the server.
- Design a test procedure, track state, and handle mid-operation network drops.

## 1. DN, RDN, and Entry Location

Consider a directory tree:

```text
dc=example,dc=org
├── ou=People
│   ├── uid=an
│   └── uid=binh
├── ou=Alumni
└── ou=Groups
    └── cn=Engineering
```

A user entry has a full DN:

```text
uid=an,ou=People,dc=example,dc=org
│      │         └───────── naming context/suffix
│      └─────────────────── parent (ou=People,...)
└────────────────────────── entry's RDN (uid=an)
```

- **DN** identifies the path to the entry in the DIT.
- **RDN** (Relative Distinguished Name) identifies the entry relative to its immediate parent.
- **Parent DN** is the DN after removing the leftmost RDN.
- **Naming attribute** is the attribute used in the RDN, such as `uid` or `cn`.

For example, changing `uid=an` to `uid=an.nguyen` changes the DN from:

```text
uid=an,ou=People,dc=example,dc=org
```

to:

```text
uid=an.nguyen,ou=People,dc=example,dc=org
```

Meanwhile, moving An to `ou=Alumni` while keeping the same RDN makes the DN:

```text
uid=an,ou=Alumni,dc=example,dc=org
```

**Changing the `cn` or `displayName` attribute does not automatically change the DN.** If an entry has RDN `uid=an`, changing `cn: An Nguyen` to `cn: An Tran` only changes attribute data; the DN remains `uid=an,ou=People,...`. Conversely, to change `uid=an` to `uid=an.nguyen` in the RDN position, use Modify DN/`rename` rather than arbitrarily editing the `uid` value alone.

## 2. Three Common DN Change Scenarios

| Scenario | DN Before | DN After | Change |
| --- | --- | --- | --- |
| **Change RDN** | `uid=an,ou=People,...` | `uid=an.nguyen,ou=People,...` | RDN changes, parent stays the same |
| **Move entry** | `uid=an,ou=People,...` | `uid=an,ou=Alumni,...` | RDN stays the same, parent changes |
| **Change RDN and move** | `uid=an,ou=People,...` | `uid=an.nguyen,ou=Alumni,...` | Both RDN and parent change |

The `...` symbol in the table represents the `dc=example,dc=org` suffix.

All three can be expressed via the **LDAP Modify DN** operation. `LdapTemplate.rename(...)` takes the **old DN** and **new DN**; when supported by the server, it can rename an RDN, move to a different parent, or do both.

### 2.1. When Is Rename/Move Needed?

Real-world scenarios:

- Changing an account ID in the RDN when a business decision requires it.
- Moving an entry from `ou=Pending` to `ou=Active` upon activation.
- Moving an entry from `ou=People` to `ou=Alumni` when status changes.
- Renaming a group from `cn=DevTeam` to `cn=Engineering`.
- Renaming an OU or branch containing child entries, **if the LDAP server supports Modify DN on non-leaf entries**.

Not every business change should move an entry. For example, department changes can usually be represented by the `departmentNumber` attribute while keeping the DN stable. The more tightly a DIT design couples with volatile data, the more references a rename/move will force you to update.

## 3. LDAP Modify DN per RFC 4511

**RFC 4511, Section 4.9** defines the request:

```text
ModifyDNRequest ::= [APPLICATION 12] SEQUENCE {
    entry           LDAPDN,
    newrdn          RelativeLDAPDN,
    deleteoldrdn    BOOLEAN,
    newSuperior     [0] LDAPDN OPTIONAL
}
```

Meaning of each field:

| Field | Meaning | Example |
| --- | --- | --- |
| `entry` | **Current** DN of the entry to modify | `uid=an,ou=People,dc=example,dc=org` |
| `newrdn` | **New** RDN; mandatory even when only changing the parent | `uid=an.nguyen` |
| `deleteoldrdn` | Whether to delete the attribute value used in the old RDN | `TRUE` |
| `newSuperior` | **New parent** DN, optional; omit if keeping the same parent | `ou=Alumni,dc=example,dc=org` |

A request with `newSuperior` must still specify `newrdn`. When only moving an entry to a new parent, `newrdn` is typically **identical to the old RDN**.

### 3.1. Does Changing the RDN Affect Attributes?

Suppose the entry before the change is:

```ldif
dn: uid=an,ou=People,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Nguyen
sn: Nguyen
mail: an@example.org
```

Execute Modify DN to `uid=an.nguyen,ou=People,dc=example,dc=org` with `deleteoldrdn = TRUE`. According to RFC 4511, the server adds the new RDN value if needed and removes old RDN values **no longer present in the new RDN**, provided the result complies with the schema.

The result is typically:

```ldif
dn: uid=an.nguyen,ou=People,dc=example,dc=org
uid: an.nguyen
cn: An Nguyen
sn: Nguyen
mail: an@example.org
```

This LDIF snippet omits `objectClass` to focus on the change. `cn`, `sn`, and `mail` do not automatically change just because the `uid` RDN changed.

### 3.2. `deleteoldrdn = TRUE` vs. `FALSE`

| Setting | Changing `uid=an` to `uid=an.nguyen` |
| --- | --- |
| `deleteoldrdn = TRUE` | Removes old `uid: an` value if no longer in the new RDN; ensures `uid: an.nguyen` exists |
| `deleteoldrdn = FALSE` | Keeps `uid: an` and adds `uid: an.nguyen` if needed, when the schema allows |

**Do not interpret `deleteoldrdn` as deleting the old entry and creating a new one.** It is a flag controlling the **naming attribute value** within the same Modify DN operation, not an entry-deletion operation.

If the RDN attribute is constrained as `SINGLE-VALUE` or has special schema rules, keeping both old and new values can violate the schema. The outcome depends on server policy and entry validity after the change.

### 3.3. The New Parent Must Exist

To move to `ou=Alumni,dc=example,dc=org`, the parent entry `ou=Alumni,...` must already exist. If the parent is missing or the bind account lacks permissions on the new parent, the server can reject the Modify DN request.

**Do not assume entries can be moved across arbitrary naming contexts or to another server.** RFC 4511 warns clients not to expect arbitrary moves across multiple servers or naming contexts; an LDAP server may reject operations exceeding its scope.

## 4. Spring LDAP's `LdapTemplate.rename(...)`

In the `LdapTemplate` API, there are two common overloads:

```java
void rename(javax.naming.Name oldDn, javax.naming.Name newDn);
void rename(String oldDn, String newDn);
```

**`oldDn` and `newDn` describe locations relative to the base configured in `ContextSource`** in standard Spring LDAP operations. For example:

```java
contextSource.setBase("dc=example,dc=org");
```

Then:

| Argument Passed to Template | Corresponding Full DN |
| --- | --- |
| `uid=an,ou=People` | `uid=an,ou=People,dc=example,dc=org` |
| `uid=an.nguyen,ou=People` | `uid=an.nguyen,ou=People,dc=example,dc=org` |
| `uid=an,ou=Alumni` | `uid=an,ou=Alumni,dc=example,dc=org` |

Do not include the `dc=example,dc=org` suffix again when the template operates relative to that base. If you need to move **outside** the configured base, revisit your `ContextSource` design and server capabilities; do not treat `rename` as an unrestricted move API.

### 4.1. Changing RDN: `uid=an` to `uid=an.nguyen`

Example service using `LdapTemplate`:

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class UserDnService {
    private final LdapTemplate ldapTemplate;

    public UserDnService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    private static Name userDn(String organizationalUnit, String uid) {
        return LdapNameBuilder.newInstance()
            .add("ou", organizationalUnit)
            .add("uid", uid)
            .build();
    }

    public void renameUser(String oldUid, String newUid) {
        Name oldDn = userDn("People", oldUid);
        Name newDn = userDn("People", newUid);
        ldapTemplate.rename(oldDn, newDn);
    }

    public void moveUserToAlumni(String uid) {
        Name oldDn = userDn("People", uid);
        Name newDn = userDn("Alumni", uid);
        ldapTemplate.rename(oldDn, newDn);
    }

    public void renameAndMove(String oldUid, String newUid) {
        Name oldDn = userDn("People", oldUid);
        Name newDn = userDn("Alumni", newUid);
        ldapTemplate.rename(oldDn, newDn);
    }
}
```

With `ContextSource.base = dc=example,dc=org`:

- `renameUser("an", "an.nguyen")` changes the RDN within the same `ou=People`.
- `moveUserToAlumni("an")` changes the parent from People to Alumni, keeping the RDN.
- `renameAndMove("an", "an.nguyen")` changes both RDN and parent if the server permits.

**The `rename` method returns `void`.** Returning without throwing an exception indicates the API reported success based on the received response, yet when business caches or indexes need updating, the application should still verify state and run appropriate reference-sync steps.

### 4.2. Why Pass `Name`?

`LdapNameBuilder` takes the **attribute type** and **value** separately, handling escaping according to DN syntax. For instance, suppose a user has the name:

```text
Doe, Jane
```

If the RDN uses `cn`, the string DN must represent the comma inside the value as `\,`:

```text
cn=Doe\, Jane,ou=People,dc=example,dc=org
```

Building `Name`:

```java
Name oldDn = LdapNameBuilder.newInstance()
    .add("ou", "People")
    .add("cn", "Doe, Jane")
    .build();

Name newDn = LdapNameBuilder.newInstance()
    .add("ou", "Alumni")
    .add("cn", "Doe, Jane")
    .build();

ldapTemplate.rename(oldDn, newDn);
```

**Do not concatenate manually:** `"cn=" + commonName + ",ou=People"`. Values containing commas, plus signs, equals signs, or backslashes can produce malformed DNs. Also do not pre-escape a value and then pass the already-escaped string into `add(attribute, value)`, as that risks *double escaping*.

DN escaping per RFC 4514 is **different** from LDAP filter escaping per RFC 4515. `rename` requires valid target DNs; if you need to search for the entry before renaming, construct the search filter separately with a query/filter builder.

### 4.3. When Is the String Overload Appropriate?

If both old and new DNs are already **valid DN strings** from a controlled source, you can use:

```java
ldapTemplate.rename(
    "uid=an,ou=People",
    "uid=an.nguyen,ou=People"
);
```

For end-user-supplied values, construct each RDN from raw data via `LdapNameBuilder` and whitelist allowed attribute types and OUs. Never accept an **arbitrary target DN** from an external request and move an entry to it, as users could request moving entries into unintended directory regions.

## 5. Keeping or Deleting the Old RDN Value in Spring LDAP?

The `LdapTemplate.rename(oldDn, newDn)` overload does not directly accept a boolean `deleteoldrdn` parameter. When the template operates through the **JDK's JNDI LDAP provider**, removing or keeping the old RDN value is controlled by the environment property:

```text
java.naming.ldap.deleteRDN
```

According to Oracle JNDI documentation:

- `"true"`: deletes the old RDN value when appropriate; this is the provider's **default**.
- `"false"`: retains the old RDN value as an attribute value, if schema permits.

This property can be set when configuring `LdapContextSource`:

```java
import java.util.Map;
import org.springframework.ldap.core.support.LdapContextSource;

LdapContextSource source = new LdapContextSource();
source.setUrl("ldaps://ldap.example.org:636");
source.setBase("dc=example,dc=org");
source.setUserDn("cn=app-writer,ou=ServiceAccounts,dc=example,dc=org");
source.setPassword(System.getenv("LDAP_BIND_PASSWORD"));

// Use only when business rules require keeping the old RDN and schema allows it.
source.setBaseEnvironmentProperties(
    Map.of("java.naming.ldap.deleteRDN", "false")
);
```

This snippet shows only the relevant configuration; Spring-managed beans must be properly initialized and TLS connections must verify certificates. **Configure this intentionally**, because disabling old-RDN deletion across an entire `ContextSource` can cause all rename operations through that context to retain old naming attribute values.

Keeping the old value **does not** automatically create a DN alias. After changing `uid=an` to `uid=an.nguyen`, the old DN `uid=an,ou=People,...` **is no longer a valid location for looking up the entry**, even though the `uid` attribute may still contain `an`. Looking up the old DN and searching with filter `(uid=an)` are two distinct operations.

## 6. Performing Modify DN with LDIF for Comparison

If you need to inspect exactly what the server receives, you can use `ldapmodify` with a rename LDIF. Comparing against Spring LDAP helps diagnose cases where `rename` behaves unexpectedly.

### 6.1. Changing an RDN in Place

```ldif
dn: uid=an,ou=People,dc=example,dc=org
changetype: modrdn
newrdn: uid=an.nguyen
deleteoldrdn: 1
```

This requests the change:

```text
uid=an,ou=People,dc=example,dc=org
    → uid=an.nguyen,ou=People,dc=example,dc=org
```

The line `deleteoldrdn: 1` requests removing the old RDN value when appropriate; it is not an entry-deletion command.

### 6.2. Moving to a Different Parent

Suppose the previous step renamed the RDN to `uid=an.nguyen`. To move the entry to Alumni:

```ldif
dn: uid=an.nguyen,ou=People,dc=example,dc=org
changetype: modrdn
newrdn: uid=an.nguyen
deleteoldrdn: 1
newsuperior: ou=Alumni,dc=example,dc=org
```

`newrdn` is still required even when the RDN value does not change. `newsuperior` specifies the new parent.

You can run the CLI tool in a test environment:

```bash
ldapmodify -x -H "ldaps://ldap.example.org:636" \
  -D "cn=app-writer,ou=ServiceAccounts,dc=example,dc=org" -W \
  -f rename-entry.ldif
```

In this example, `rename-entry.ldif` is an LDIF file **prepared by the practitioner** containing one of the two snippets above. Avoid running against production data without first assessing ACLs, replication, and DN links.

### 6.3. Rename Is Not `modifyAttributes`

| Operation | Meaning | Affects DN |
| --- | --- | --- |
| `ldapTemplate.rename(oldDn, newDn)` | Requests renaming/moving an entry via LDAP Modify DN | **Yes** |
| `ldapTemplate.modifyAttributes(...)` | Edits attribute values via LDAP Modify | Does not change DN itself |
| `ldapTemplate.bind(...)` | Creates a new entry at a DN | Creates DN for new entry |
| `ldapTemplate.unbind(...)` | Deletes an entry | Entry ceases to exist |
| `ldapTemplate.rebind(...)` | Replaces an entry at a DN per JNDI semantics | Not the recommended rename API |

**Do not simulate rename by deleting the old entry and adding a new one** when the server supports Modify DN. Copy-and-delete easily loses metadata and relationships, creates a data availability gap, and can fail mid-way. Modify DN is a dedicated protocol operation, though any external side effects are not necessarily updated atomically.

## 7. How Does Changing a DN Affect Child Entries?

If the entry being renamed **has child entries**, changing the parent node's DN changes the **DN paths of the entire subtree** when the server supports that operation.

Example:

```text
Before:
ou=Engineering,ou=People,dc=example,dc=org
├── uid=an,ou=Engineering,ou=People,dc=example,dc=org
└── uid=binh,ou=Engineering,ou=People,dc=example,dc=org

After renaming ou=Engineering to ou=Development:
ou=Development,ou=People,dc=example,dc=org
├── uid=an,ou=Development,ou=People,dc=example,dc=org
└── uid=binh,ou=Development,ou=People,dc=example,dc=org
```

An's and Binh's DNs change along with the parent node; attribute values such as `uid` or `mail` do not necessarily change.

**Practical limits:** some LDAP servers only support Modify DN on leaf entries or restrict subtree moves. Some servers reject the operation when there are many child entries, when crossing database boundaries, when the new parent conflicts with the schema, or when the bind account lacks permissions. Never assume that because RFC 4511 describes Modify DN on subtrees, every server permits renaming entire OUs arbitrarily.

For large branches, account for duration, replication, ACL impacts, and application references. Test on a **data copy or staging environment** before changing the DN of a branch containing many users.

## 8. DN References After Renaming

A DN can appear as **values of other attributes**. For example, a group entry:

```ldif
dn: cn=Engineering,ou=Groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: Engineering
member: uid=an,ou=People,dc=example,dc=org
member: uid=binh,ou=People,dc=example,dc=org
```

Suppose An changes to `uid=an.nguyen,ou=People,dc=example,dc=org`.

**Renaming An's entry does not necessarily update `member` values on groups automatically.** Different servers may provide referential integrity mechanisms, overlays/plugins, or business logic to adjust them. Without such a mechanism, `member` may continue pointing to the old DN.

Places to inspect:

| Reference Storage | Example | Risk |
| --- | --- | --- |
| Group attributes | `member`, `uniqueMember` | Membership contains a DN that no longer exists |
| Management hierarchy | `manager` | Manager referenced by old DN |
| Custom DN attributes | `ownerDn` in organization schema | Business link breaks |
| Application cache | Map keyed by DN | Cache returns stale record or misses |
| External systems | DB storing `ldapDn` | Cannot look up by old DN |
| ACLs containing DNs | ACL/schema rules or server policies | Permissions may change unexpectedly |
| Sync pipelines | Source–target mapping table by DN | Renamed entry easily mistaken for delete + add |

**A DN is a location-based distinguished name, not necessarily an immutable identifier key.** If the server supports `entryUUID` per RFC 4530, that value can help track an entry across DN changes; however, understand server behavior, import/export processes, and cross-environment sync before using it as a cross-system key.

### 8.1. Checking Groups Before and After Rename

For example, before the operation, find groups containing the old DN:

```text
(&(objectClass=groupOfNames)
  (member=uid=an,ou=People,dc=example,dc=org))
```

After renaming, verify that references have been updated properly:

```text
(&(objectClass=groupOfNames)
  (member=uid=an.nguyen,ou=People,dc=example,dc=org))
```

Use a query builder to escape **filter values** containing DNs, especially when RDNs contain commas or special characters. Do not manually concatenate filters from user-supplied DNs.

### 8.2. A Multi-Step Business Operation

Example workflow changing `uid` and updating `member` across 10 groups:

```text
1. Verify target entry, parent, and permissions
2. Record groups currently referencing the old DN
3. Execute Modify DN (rename entry)
4. Update related member attributes (if the server does not handle it automatically)
5. Confirm lookup by new DN and all required links
6. Sync caches, search indexes, and external systems
```

Modify DN **is an individual LDAP operation**. Reference updates in step 4 and cache updates in step 6 are usually **not part of a cross-system atomic transaction**. If a step fails, the application needs a recovery or reconciliation plan; rollback is not always as simple as calling rename in reverse because concurrent changes may have occurred.

## 9. Verifying Before and After the Operation

A safe workflow should execute deliberate verification steps.

### 9.1. Before Rename

1. Identify the exact entry by its old DN; record required attributes and any stable identifier if available.
2. Verify the target DN is **not already occupied** per application policy, while still preparing to handle conflicts in case of race conditions.
3. Verify the target parent exists, belongs to an allowed OU, and the bind account has modification permissions.
4. Verify the schema for the naming attribute and post-rename attributes.
5. Search for attribute values referencing the old DN (such as `member`) and plan updates.
6. If renaming an entire subtree, check server support, data volume, and replication/ACL impact.

### 9.2. After Rename

- Look up by the **new DN** and verify the entry and required attributes.
- Looking up by the old DN should no longer resolve to the old entry, unless special mechanisms like aliases or other states exist; do not rely on this check alone as comprehensive proof.
- Re-read `uid` or `cn` used in the RDN to verify `deleteoldrdn`.
- Check child entries if a branch was renamed.
- Check DN references in groups and related applications.
- Log an audit event for the DN change with old/new DNs handled per security policy.

### 9.3. Verification Snippet with Spring LDAP

The code below illustrates looking up an entry after renaming:

```java
import javax.naming.Name;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public String lookupUid(LdapTemplate ldapTemplate, String uid) {
    Name dn = LdapNameBuilder.newInstance()
        .add("ou", "People")
        .add("uid", uid)
        .build();

    return ldapTemplate.lookup(
        dn,
        (AttributesMapper<String>) attributes -> {
            Attribute value = attributes.get("uid");
            return value == null ? null : String.valueOf(value.get());
        }
    );
}
```

This is an **observation of readable data**. If a replica has not yet received replication or ACLs hide the attribute, results may differ across endpoints. When immediate post-rename confirmation is required, read from an endpoint/path aligned with your consistency requirements.

## 10. Common Errors When Renaming Entries

`LdapTemplate` translates many JNDI errors into corresponding runtime exceptions under `org.springframework.ldap`.

| Symptom | Common Exception | Causes to Check |
| --- | --- | --- |
| Old DN does not exist | `NameNotFoundException` | Wrong DN, wrong base, entry already moved, ACLs |
| Target parent does not exist yet | `NameNotFoundException` or related server result code | `newSuperior` does not exist |
| Target DN is already in use | `NameAlreadyBoundException` or corresponding provider error | RDN collision under the same parent |
| New DN has invalid syntax | `InvalidNameException` | Unescaped RDN, bad string concatenation |
| Insufficient permissions to change DN | `NoPermissionException` | Permissions on entry, old parent, and new parent |
| Naming attribute violates schema | `SchemaViolationException` or `InvalidAttributeValueException` | RDN, attribute type, `SINGLE-VALUE`/syntax |
| Server forbids move or subtree rename | `OperationNotSupportedException` or other result code | Server limitation, non-leaf, cross-naming-context |
| Connection lost during operation | `CommunicationException` | TCP/TLS, server failover, uncertain state |
| Target parent produces invalid tree | Schema or naming violation | Server DIT and parent/child rules |

**Do not treat every failure as "DN not found".** Network errors, permission errors, or unsupported server operations require different handling than invalid input data.

### 10.1. Handling Conflicts with Specific Exceptions

Example:

```java
import javax.naming.Name;
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.NoPermissionException;
import org.springframework.ldap.core.LdapTemplate;

public void renameChecked(
        LdapTemplate ldapTemplate, Name oldDn, Name newDn) {
    try {
        ldapTemplate.rename(oldDn, newDn);
    } catch (NameNotFoundException ex) {
        throw new IllegalArgumentException(
            "Source entry or destination parent is missing", ex);
    } catch (NameAlreadyBoundException ex) {
        throw new IllegalStateException(
            "Destination DN is already occupied", ex);
    } catch (NoPermissionException ex) {
        throw new IllegalStateException(
            "LDAP bind identity cannot rename this entry", ex);
    }
}
```

This illustrates exception classification, **not a complete HTTP error policy**. In a real application, translate these into domain-specific errors and map HTTP responses in the controller; never expose raw DNs, stack traces, or credentials in public interfaces.

### 10.2. Connection Drop After the Server May Already Have Renamed

Suppose:

```text
Client sends Modify DN to server A
Server A executes rename successfully
Network drops before client receives ModifyDNResponse
Client receives CommunicationException
```

The client **cannot be sure** whether the rename succeeded. Retrying immediately on A or B may encounter `NameNotFoundException` at the old DN, or replica B may not yet reflect the new state.

Reconcile using the old DN, new DN, and a stable identifier if available; account for replication lag and concurrent edits. Never blindly retry write operations indefinitely. In large systems, plan reconciliation for indeterminate states.

## 11. ODM and Java Objects After Changing a DN

If the application uses Spring LDAP ODM, an entity may carry `@Entry`, `@Id`, and `@DnAttribute`. These annotations map entries to Java objects, yet **changing a Java field and calling update does not automatically mean it produces a Modify DN identical to `LdapTemplate.rename`**.

In some versions/APIs, `LdapOperations.update(Object entry)` may handle a modified DN differently (API docs describe an unbind/bind path for certain situations). Therefore, if your goal is to **move or rename an entry using the LDAP Modify DN operation**, use the explicit `rename` API or verify precisely how ODM handles DN changes in your library version.

After renaming, **a previously loaded Java object may still hold the old DN** in its `@Id` field. Refresh the object, cache, or application state per your contract rather than continuing to use the old DN for updates or deletes.

The general rules still apply: names must be escaped properly, the base must be accurate, the server must allow the operation, and DN references must be handled by system design.

## 12. Security and Governance for DN Changes

Rename is a **write** operation with potentially broad impact, especially when moving users between OUs with different ACLs or renaming a subtree.

Key principles:

- **Least privilege:** only authorized accounts/roles may rename within required DIT regions.
- **Validate targets:** restrict valid destination parent DNs per business rules; never let requests arbitrarily target `ou=Admins` or another naming context.
- **Use TLS:** LDAPS or StartTLS with certificate verification for bind/write connections.
- **Verify schema before changing:** the new RDN must match the attribute type and objectClass.
- **Audit logging:** record who requested it, which entry, old/new DNs, outcome, and correlation ID; avoid logging credentials or unnecessary sensitive data.
- **Control replication:** with multiple LDAP servers, confirm changes propagate as required and do not treat a lagging replica as proof that rename failed.
- **Separate service operations:** keep rename/move APIs separate from regular profile-update APIs to minimize accidental DN changes.

A DN change is rarely trivial to undo if downstream workflows already updated multiple systems, changed ACLs, or modified linked entries. Before major changes, prepare a corresponding rollback/reconciliation plan.

## 13. Practical Rename Testing

Unit tests can verify that a service builds the right `Name` objects and calls `ldapTemplate.rename(oldDn, newDn)`. Only **integration tests** on a server with production-like schema and policies confirm RDN changes, subtree moves, ACLs, and DN references.

| Scenario | Setup | Verification |
| --- | --- | --- |
| Rename RDN within same OU | Create `uid=test-an` under People | New DN can be looked up; old DN is gone |
| Move entry to another OU | Create People/Alumni; test entry under People | New parent is right; RDN stays intact |
| Rename RDN and move | Independent test entry | Target DN has both desired RDN and parent |
| Keep old RDN | Provider/test with `deleteRDN=false`; schema allows multivalued | Attribute contains both old and new values |
| Delete old RDN | `deleteRDN=true` | Old RDN value removed if no longer needed in new RDN |
| Target DN already exists | Prepare two entries with corresponding RDNs | Collision is caught properly |
| Target parent missing | Choose a non-existent OU | Appropriate error; old entry remains per server behavior |
| Insufficient permissions | Read-only bind account | Rename rejected without data loss |
| Special characters in RDN | Data like `Doe, Jane` or `Ops+Dev` | `LdapNameBuilder` produces a valid DN |
| Move non-leaf | Create test OU containing children | Verify server support and updated descendant DNs |
| Group references | Group `member` pointing to old DN | Verify automatic update or reference-repair workflow |
| Connection loss mid-rename | Permitted fault-injection environment | Determine state without blind retries |
| Replication lag | Read across two servers after rename | Do not mistake stale data for a failed operation |

**Do not run disconnect tests, large OU moves, or ACL changes on production** outside approved administrative procedures. For embedded directories used in unit tests, keep in mind they may not mirror every detail of real Active Directory or OpenLDAP servers.

### 13.1. Testing Relative DNs in Java

Example pure Java / Spring LDAP naming API check:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

// ContextSource.base = dc=example,dc=org
Name oldDn = LdapNameBuilder.newInstance()
    .add("ou", "People")
    .add("uid", "an")
    .build();

Name newDn = LdapNameBuilder.newInstance()
    .add("ou", "Alumni")
    .add("uid", "an.nguyen")
    .build();

// You can assert the Name objects before calling rename.
assert "uid=an,ou=People".equals(oldDn.toString());
assert "uid=an.nguyen,ou=Alumni".equals(newDn.toString());
```

These assertions prove only that **the paths were constructed correctly**; they do not replace integration tests verifying that the server executed Modify DN.

## 14. Practice Exercises

Assume `ContextSource.base = dc=example,dc=org`; the server has `ou=People`, `ou=Alumni`, and `ou=Groups`; the bind account has rename permissions in the test area.

**Exercise 1.** Entry `uid=an,ou=People,dc=example,dc=org` changes its RDN to `uid=an.nguyen`. Write the new full DN. Is `newSuperior` required in LDAP Modify DN?

**Exercise 2.** To move entry `uid=binh` from `ou=People` to `ou=Alumni` without changing the RDN, state `newrdn` and `newSuperior`.

**Exercise 3.** `LdapTemplate.rename(...)` is called with the base configured above. Which old/new DN strings should be passed for Exercise 1?

**Exercise 4.** If `deleteoldrdn = FALSE` when changing `uid=an` to `uid=an.nguyen`, what can happen to the `uid` attribute? Can the DN `uid=an,ou=People,...` still be used to look up the entry as before?

**Exercise 5.** A group has `member: uid=an,ou=People,dc=example,dc=org`. After changing An's DN, is this reference guaranteed to update automatically? State how to verify.

**Exercise 6.** An OU with 2,000 child entries is renamed. How can child entry DNs be affected? Should you assume every LDAP server supports this operation?

**Exercise 7.** Value `cn = "Doe, Jane"` comes from a request. Why shouldn't you write `"cn=" + value + ",ou=People"`? Which API helps build the DN?

**Exercise 8.** The client receives `CommunicationException` during a DN change. Can it conclude the rename failed? What approach is better than retrying immediately?

### Suggested Answers

1. New DN: `uid=an.nguyen,ou=People,dc=example,dc=org`. `newSuperior` is optional when the parent stays the same.
2. `newrdn = uid=binh`; `newSuperior = ou=Alumni,dc=example,dc=org`.
3. Use `"uid=an,ou=People"` and `"uid=an.nguyen,ou=People"`, or two equivalent `Name` objects.
4. `uid` may retain both `an` and `an.nguyen` if the schema permits. The old DN does not automatically become an alias for the new DN; looking up the old DN generally no longer accesses that entry.
5. **Not guaranteed.** Depends on server referential integrity. Search `member` for the old/new DNs, check update mechanisms, and repair references if necessary.
6. DNs of all descendants change along with the parent OU when the server supports Modify DN on non-leaf entries. Many servers impose limits; test in staging and evaluate impact.
7. The comma inside the RDN value must be escaped. Use `LdapNameBuilder.newInstance().add("ou", "People").add("cn", value).build()`.
8. **No.** The server may have changed the DN and the response was lost. Check old DN state, new DN state, stable identifiers, and replication lag before deciding next steps.

## 15. Summary

- **Changing a DN = LDAP Modify DN**, which can change the RDN, parent, or both; `LdapTemplate.rename(oldDn, newDn)` provides this operation.
- **`newrdn` is always required**, `newSuperior` is optional, and `deleteoldrdn` controls whether the old naming attribute value is kept or removed.
- In Spring LDAP, operation DNs are usually **relative to `ContextSource.base`**. Use `LdapNameBuilder` to escape RDN values safely.
- Changing a parent node's DN can alter descendant DNs, but non-leaf rename/move support **depends on the server**.
- Renaming **does not guarantee updating all DN-referencing attributes**, caches, or external databases outside LDAP. Plan reconciliation.
- **Network errors during write operations can leave uncertain state**. Do not retry blindly and do not treat behavior on a lagging replica as proof the operation failed.
- Verify permissions, schema, target parent, links, and post-rename state with appropriate integration tests.

### References

- [RFC 4511 — LDAP: The Protocol, Section 4.9 Modify DN](https://www.rfc-editor.org/rfc/rfc4511.html#section-4.9): definitions of `entry`, `newrdn`, `deleteoldrdn`, `newSuperior`, and move limitations.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html): DIT, DN, entries, schemas, and naming.
- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html): DN/RDN syntax and escaping.
- [RFC 4530 — LDAP: entryUUID Operational Attribute](https://www.rfc-editor.org/rfc/rfc4530.html): entry identification when supported by the server.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `rename(Name, Name)` and `rename(String, String)` overloads.
- [Spring LDAP — LdapNameBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapNameBuilder.html): constructing safe DNs.
- [Oracle JNDI — More LDAP Operations](https://docs.oracle.com/javase/tutorial/jndi/ldap/rename.html): `Context.rename(...)` and `java.naming.ldap.deleteRDN`.
