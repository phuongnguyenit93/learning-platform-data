# Relationship Between the New DN and Naming Attributes

In the **Rename and Move** chapter of **SPRING_DATA_LDAP**, an operation that looks as simple as changing `uid=linh` to `uid=linh.tran` actually involves **two things that must remain consistent**: the entry's address in the LDAP tree (**Distinguished Name – DN**) and the attribute value used as the entry's name (**Relative Distinguished Name – RDN**). Spring Data LDAP maps entries to Java objects via `@Entry`, `@Id`, and `@Attribute`; Spring LDAP provides `LdapTemplate` to perform rename/move operations. However, the client must understand LDAP rules before updating data or saving an entity.

**Objective:** After this lesson, you will be able to explain how a new DN is formed, when naming attribute values are added/removed/retained, the effect of `deleteOldRDN` and `newSuperior`, how to call `LdapTemplate.rename`, and why you must verify schema, DN references, access permissions, and data after renaming.

## 1. DN, RDN, and Naming Attributes Are Not Three Independent Strings

Example of an employee entry:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Tran
sn: Tran
mail: linh@example.org
```

Key components:

| Component | Example value | Role |
| --- | --- | --- |
| **Current DN** | `uid=linh,ou=people,dc=example,dc=org` | Identifies the entry's position in the LDAP tree |
| **Current RDN** | `uid=linh` | Name component of the entry within its parent entry |
| **Naming attribute** | `uid` | Attribute name appearing in the RDN |
| **Naming value** | `linh` | Attribute value used in the RDN |
| **Parent entry DN** | `ou=people,dc=example,dc=org` | Branch containing the entry |
| **Regular attributes** | `cn`, `sn`, `mail` | Other entry data; only related to the RDN if chosen as the naming component |

The RDN sits on the **left side** of the DN in standard LDAP notation; each RDN is separated by a comma from its parent level's RDN. The full DN can be understood by the formula:

```text
Entry DN = Entry RDN + "," + Parent entry DN

uid=linh,ou=people,dc=example,dc=org
└─ RDN ─┘ └────── Parent DN ──────┘
```

**Core rule:** the attribute values appearing in an entry's RDN must correspond to valid attribute values on that entry itself. For example, when an entry has RDN `uid=linh`, its `uid` attribute must contain the value `linh`. The RDN is not merely a UI-assigned label; the LDAP server maintains the link between the RDN and entry data according to protocol and schema rules.

### 1.1. DN vs. Login Username, Display Name, and Persistent Identifier

- `uid=linh` in the DN **may** also serve as the username, but LDAP does not force an application to authenticate users using that exact string.
- `cn=Linh Tran` is the common name (`common name`); if the RDN uses `uid`, modifying `cn` alone **does not automatically change the DN**.
- A DN can change when renaming the RDN or moving the entry to another OU. Do not assume the DN is a permanent key for an employee in the application database. You may need a system-assigned stable ID or a server-supported attribute such as `entryUUID`/`objectGUID`, governed by its own policy.
- RDN values may contain commas, plus signs, spaces, or special characters escaped per DN rules. Never split a DN simply using `String.split(",")`.

## 2. The New DN Is Formed from the New RDN and New Parent DN

Starting from the old DN:

```text
uid=linh,ou=people,dc=example,dc=org
```

There are three main scenarios:

| Operation | New DN | Changed part |
| --- | --- | --- |
| **Rename RDN, keep OU** | `uid=linh.tran,ou=people,dc=example,dc=org` | `uid=linh` → `uid=linh.tran` |
| **Move to another OU, keep RDN** | `uid=linh,ou=active,dc=example,dc=org` | Parent DN `ou=people` → `ou=active` |
| **Change both RDN and OU** | `uid=linh.tran,ou=active,dc=example,dc=org` | Both RDN and parent DN change |

**Renaming the RDN** can change the naming attribute `uid`. **Changing only the parent DN** typically does not change `uid` because the RDN remains `uid=linh`. This is the most important distinction when reasoning about data after a rename/move.

```mermaid
flowchart TD
    OLD["Old DN: uid=linh,ou=people,dc=example,dc=org"]
    OLD --> R["Rename RDN: uid=linh.tran"]
    OLD --> M["Change Parent DN: ou=active"]
    OLD --> B["Change both RDN and Parent DN"]
    R --> RN["New DN: uid=linh.tran,ou=people,...\nNaming value uid may change"]
    M --> MN["New DN: uid=linh,ou=active,...\nNaming value uid stays unchanged"]
    B --> BN["New DN: uid=linh.tran,ou=active,...\nBoth naming value and position change"]
```

Target parent DNs must exist and the server must permit the operation. Moving across naming contexts, partitions, or different servers may be restricted or require a separate workflow; you cannot treat every move case as a simple copy-paste of the entry.

## 3. LDAP Modify DN Is the Operation That Changes Entry Name and Position

LDAP defines the **Modify DN** operation (`ModifyDNRequest`, RFC 4511). The client sends the following key components:

| Protocol parameter | Meaning | Example |
| --- | --- | --- |
| `entry` | Current DN of the entry to be changed | `uid=linh,ou=people,dc=example,dc=org` |
| `newRDN` | New RDN, **not including the full DN** | `uid=linh.tran` |
| `deleteOldRDN` | Whether to remove the attribute value corresponding to the old RDN | `TRUE` or `FALSE` |
| `newSuperior` | DN of the new parent entry, optional when relocating | `ou=active,dc=example,dc=org` |

The semantics can be described conceptually as:

```text
New DN = newRDN + Target parent DN

Target parent DN = newSuperior, if present;
                   or current parent DN, if newSuperior is absent.
```

`ModifyDN` is an **LDAP server** operation; use the corresponding rename API. Merely changing the DN string on a Java object, or modifying `uid` via a regular LDAP Modify, does **not** mean the entry has been renamed in the directory.

### 3.1. `deleteOldRDN = TRUE`: Remove the Old Naming Value

Suppose the entry currently has `uid: linh` and RDN `uid=linh`. Request:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
changetype: modrdn
newrdn: uid=linh.tran
deleteoldrdn: 1
```

This is an **LDIF change record** example describing the operation; it is not content you can pass directly into `LdapRepository.save()`. Expected result if the server accepts and the schema allows:

```ldif
dn: uid=linh.tran,ou=people,dc=example,dc=org
uid: linh.tran
cn: Linh Tran
sn: Tran
mail: linh@example.org
```

The server ensures the `uid=linh.tran` component of the new RDN is reflected in the `uid` value; the old RDN value `linh` is removed from the corresponding attribute when `deleteOldRDN` is TRUE, subject to applicable schema and server constraints. Attributes **not** participating in the RDN, such as `cn` or `mail`, do not automatically change alongside `uid`.

**Distinguish between two actions:** changing `uid` may affect the application's login username **if** the system uses this attribute to sign in, but Modify DN does not mean the server automatically updates email, display name, the HR system, or other applications.

### 3.2. `deleteOldRDN = FALSE`: Retain the Old Value If Valid

Same RDN rename to `uid=linh.tran`, but with:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
changetype: modrdn
newrdn: uid=linh.tran
deleteoldrdn: 0
```

If `uid` allows multiple values and the server accepts, the entry may become:

```ldif
dn: uid=linh.tran,ou=people,dc=example,dc=org
uid: linh
uid: linh.tran
cn: Linh Tran
sn: Tran
```

Retaining `uid: linh` does **not** mean the entry still exists under the old DN. The DN identity has changed to `uid=linh.tran,...`; `linh` merely remains as an attribute value. This affects:

- Derived query `findByUid("linh")`: may **still find the entry** because the `uid` attribute retains the old value.
- Application UID uniqueness: may produce multiple aliases or collide with another account.
- Sync and login rules: you must decide whether the old UID is kept for compatibility or must be removed.

If the naming attribute is **single-valued** or schema/server constraints forbid adding another value, a request to keep both old and new values may be **rejected**. You cannot apply a single `deleteOldRDN` policy across all objectClasses and attributes.

### 3.3. Changing the Attribute Used as the RDN: `cn` to `uid`

An entry with DN:

```text
cn=Linh Tran,ou=people,dc=example,dc=org
```

and attributes `cn: Linh Tran`, `uid: linh`. When switching the RDN from `cn=Linh Tran` to `uid=linh`:

```ldif
dn: cn=Linh Tran,ou=people,dc=example,dc=org
changetype: modrdn
newrdn: uid=linh
deleteoldrdn: 0
```

Setting `deleteoldrdn: 0` keeps `cn: Linh Tran`, which fits cases where the schema still requires `cn`. For example, `person`/`inetOrgPerson` requires `cn` according to the inherited objectClasses; if you choose to delete the only `cn` value, the server may reject the request for violating the schema.

Therefore, **the naming attribute is not necessarily fixed to `uid`**. A directory may use `cn`, `ou`, or multi-valued RDNs. Changing the attribute type in the RDN requires checking the schema, entry naming rules, and preservation of mandatory attributes.

## 4. Moving to Another OU: DN Changes, RDN Can Stay the Same

Example moving Linh from `ou=people` to `ou=active` **without changing UID**:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
changetype: modrdn
newrdn: uid=linh
deleteoldrdn: 0
newsuperior: ou=active,dc=example,dc=org
```

Result if successful:

```text
Old DN: uid=linh,ou=people,dc=example,dc=org
New DN: uid=linh,ou=active,dc=example,dc=org
Attribute uid: linh
```

Here `newRDN` **matches the old RDN**; the actual change comes from `newSuperior`. Naming values do not need to change solely because the entry moved OUs. Only when the request changes the RDN does updating the corresponding naming attribute components arise.

Keep in mind:

1. The target OU must exist; the server may check ACLs at both the old and target locations.
2. The server may restrict moves across different naming contexts/partitions or disallow renaming entries that have children.
3. If moving an entry with a child subtree and the server allows it, descendant DNs are also affected; verify actual server limits and behavior.
4. Groups or applications storing the entry's DN may need reference reconciliation. Never assume every server automatically updates `member` or `uniqueMember` values containing the old DN; some systems have their own linking mechanisms.
5. Rename/move generally does not alter `objectClass`, ACLs, or other business attributes per user intent; however, policies applied at the target OU location may cause effective access permissions to change.

## 5. Multi-Valued RDNs and Special Values

An RDN does not always consist of a single attribute–value pair. Example of a multi-valued RDN:

```text
cn=Linh Tran+uid=linh,ou=people,dc=example,dc=org
```

The entry above must have `cn=Linh Tran` and `uid=linh` values matching the RDN components. When changing `uid` in a multi-valued RDN, the client must build the **complete new RDN**, not merely replace a substring in the DN. The server may have to add/remove multiple attribute values depending on `newRDN` and `deleteOldRDN`.

Characters such as commas, plus signs, equals signs, `\` characters, or leading/trailing spaces in DN values must be properly represented per the standard (RFC 4514). **DN escaping differs from LDAP filter escaping** (RFC 4515). Never build DNs by concatenating `"uid=" + userInput + ",ou=people"` because special input can alter RDN syntax and meaning.

Use `LdapNameBuilder` or `javax.naming.ldap.LdapName`/`Rdn` to construct and handle names properly, while verifying that the target DN branch is one permitted by the application.

## 6. Performing Rename with Spring LDAP

Spring Data LDAP repositories handle CRUD and queries on Java-mapped entries; `LdapTemplate` in Spring LDAP provides the **`rename`** API for DN changes. The illustrative example uses `LdapContextSource` with base `dc=example,dc=org` and an LDAP server allowing renames:

```yaml
# application.yml - illustrative configuration
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: uid=directory-writer,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

DNs passed into `LdapTemplate` APIs under this configuration are normally **DNs relative to `ContextSource`'s base**, such as `uid=linh,ou=people`. Do not manually append `dc=example,dc=org` again if the API already prepends/appends the base.

### 6.1. Renaming an RDN Within the Same OU

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class PersonDnService {
    private final LdapTemplate ldapTemplate;

    public PersonDnService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void renameUid(String oldUid, String newUid) {
        Name oldRelativeDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", oldUid)
                .build();

        Name newRelativeDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", newUid)
                .build();

        ldapTemplate.rename(oldRelativeDn, newRelativeDn);
    }
}
```

With `oldUid="linh"` and `newUid="linh.tran"`, this expresses the rename intent:

```text
oldRelativeDn: uid=linh,ou=people
newRelativeDn: uid=linh.tran,ou=people
ContextSource base: dc=example,dc=org
```

`LdapNameBuilder` escapes RDN values when necessary, but **does not verify business permissions on its own**: the service must still validate input, account rename authorization, that the target UID is not already taken, permitted OUs, and naming rules. This example is intentionally simplified: in a real directory, an entry might use `cn` as its RDN or reside in another OU. In that case, look up the **existing DN** before renaming rather than guessing its location from the UID alone.

**Note on `deleteOldRDN`:** calling `LdapTemplate.rename(oldDn, newDn)` at this level does not expose a direct `deleteOldRDN` parameter. Whether the old RDN value is retained or deleted depends on how Spring LDAP / the JNDI provider sends the request and environment configuration; the Java JNDI LDAP provider supports configuring `java.naming.ldap.deleteRDN`. If business logic strictly depends on keeping the old value, verify the provider configuration and **inspect the entry after renaming**, or use an LDAP access path that exposes explicit Modify DN semantics. Do not assume that editing `@Id` or the `newDn` parameter controls `deleteOldRDN`.

### 6.2. Moving OUs While Keeping the RDN

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class PersonMoveService {
    private final LdapTemplate ldapTemplate;

    public PersonMoveService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void moveToActive(String uid) {
        Name oldDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", uid)
                .build();
        Name newDn = LdapNameBuilder.newInstance()
                .add("ou", "active")
                .add("uid", uid)
                .build();

        ldapTemplate.rename(oldDn, newDn);
    }
}
```

These two DNs share the same RDN `uid=...` and differ in parent DN. If the LDAP server supports moving to the target branch, `uid` stays unchanged. If the server rejects changing the parent, handle it as an operation failure; **do not automatically copy the entry and delete the old one** without a clearly designed policy for preserving attributes, ACLs, metadata, group references, and error recovery.

### 6.3. Re-Reading the New DN and Naming Attribute After Rename

After the operation succeeds, verify the entry at the new DN and check the actual `uid` value. Example:

```java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public class PersonRenameVerification {
    private final LdapTemplate ldapTemplate;

    public PersonRenameVerification(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String readUid(Name newRelativeDn) {
        return ldapTemplate.lookup(
                newRelativeDn,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("uid").get());
    }
}
```

The mapper above assumes the `uid` attribute exists and the application wants to read a single value; if `uid` is multi-valued, read **all** values to verify whether the old UID was retained. Also confirm that the old DN can no longer locate the entry, while the new DN holds the expected entry and required attributes (`cn`, `sn`, `objectClass`) remain valid.

## 7. Role of `@Id`, `@Entry`, and Repositories After Changing DN

A Spring Data LDAP entity can be mapped as follows:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    public PersonEntry() {}
    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getCommonName() { return commonName; }
}
```

Key distinctions:

- **`@Id Name dn`** represents the entry's DN identity in Spring Data LDAP mapping. After a rename, Java objects already held in memory **do not automatically update from the server**.
- **`@Attribute(name="uid")`** represents the entry's `uid` attribute value, including the value appearing in the RDN when `uid` is used for naming.
- **`@Entry(base="ou=people")`** defines the mapping/search scope for that entity type. If an entry moves to `ou=active`, a repository that only searches under `ou=people` **may no longer find the entry** even though the move succeeded.
- **`repository.save(person)`** is the entity persistence API; do not assume changing `uid` or `dn` on the object and calling `save` is equivalent to a controlled Modify DN operation. When a rename/move is needed, invoke an explicit rename API, then reload the entity at the new DN using an appropriate repository/adapter strategy.

For example, after changing DN from `uid=linh,ou=people` to `uid=linh.tran,ou=people`:

| Query | What can happen? |
| --- | --- |
| Lookup by **old DN** | Usually does not find the entry at the old DN |
| Lookup by **new DN** | Finds the entry if rename succeeded and read access is granted |
| `findByUid("linh.tran")` | Can find the entry because the new RDN requires `uid=linh.tran` on the entry |
| `findByUid("linh")` | Not found if old RDN was deleted; **can still match** if `uid: linh` was retained |
| Repository searching only under `ou=people` after move to `ou=active` | May return empty due to **search scope**, not because the entry was deleted |

This distinction is very helpful when encountering scenarios like "rename succeeded, yet querying the old UID still returns results" or "move succeeded, yet the repository returns empty."

## 8. Schema and Conditions That Can Cause Rename to Fail

The LDAP schema and server policies restrict naming and attribute values:

| Condition | Why does it matter? | Example |
| --- | --- | --- |
| **Naming attribute exists/is valid** | The new value must fit the attribute type and naming rules | Changing RDN to a disallowed attribute may be rejected |
| **Mandatory attributes per objectClass** | Cannot remove the last mandatory value | `cn` is required across inherited `person`/`inetOrgPerson` classes |
| **Single-value/multi-value** | Keeping the old RDN value while adding a new one may violate single-value rules | `deleteOldRDN=FALSE` when the attribute forbids two values |
| **Target DN does not yet exist** | Two entries cannot occupy the same DN in the same tree | `entryAlreadyExists` if the new DN is already taken |
| **Parent OU exists and move is allowed** | Server checks create/delete naming permissions on involved branches | Moving to a non-existent OU or lacking ACLs |
| **Server move/rename limits** | Not every server supports all forms of `newSuperior` or subtree moves | Moving across naming contexts/partitions may not be supported |
| **Application and sync rules** | Changing UID/RDN can affect identity, groups, and linked accounts | HR uses the old UID as a foreign key |

Specifically, `inetOrgPerson` commonly includes `uid` but **does not require every directory to base its RDN on `uid`**. In Active Directory, OpenLDAP, or other providers, DN patterns and naming attributes can differ; verify against actual data and schema.

## 9. Which References Are Affected When a DN Changes?

A DN is not only used to locate an entry; it can appear as a **value** in another attribute. For example, a `groupOfNames` group:

```ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: groupOfNames
cn: engineering
member: uid=linh,ou=people,dc=example,dc=org
```

After Linh is moved to `uid=linh.tran,ou=active,dc=example,dc=org`, the `member` value on the group **may still contain the old DN** if the server does not maintain referential integrity automatically. Some directories have linked attributes or plugins tracking renames, but you cannot rely on that behavior without testing.

Beyond LDAP groups, systems may also store:

1. **Caches containing DNs** or user–group mappings.
2. **Application databases** storing DN as an identifier or foreign key.
3. **Access policies/ACLs** referencing specific DNs or OUs.
4. **Sync jobs, events, audit logs** using the old DN to look up entries.
5. **Authentication flows** if the application uses DN to Bind after looking up a username.

Thus, a Modify DN operation can be consistent for the entry handled by the server, yet **does not create a distributed transaction** that automatically updates all clients, databases, caches, and external systems.

### 9.1. Designing a Safe Rename Operation

An employee rename use case typically follows these business steps:

```mermaid
flowchart TD
    A["Receive UID/OU change request"] --> B["Check permissions and policies"]
    B --> C["Find current entry, get actual DN"]
    C --> D["Validate target DN, schema, conflicts"]
    D --> E["LDAP Modify DN via LdapTemplate.rename"]
    E --> F{"Succeeded?"}
    F -->|No| X["Report appropriate error; do not auto-delete/copy entry"]
    F -->|Yes| G["Re-read new DN, RDN, and naming attribute"]
    G --> H["Reconcile group references, caches, other systems"]
    H --> I["Write audit log and publish result"]
```

In distributed systems, check-then-rename steps can encounter a **race condition**: a target entry may be created between the two steps. The server remains the authority on DN collisions; the client handles conflict errors and may retry using a designed idempotent strategy. When retrying after a timeout where it is unclear whether the first operation succeeded, inspect **both the old DN and new DN along with the entry's stable identifier** before re-issuing the command.

## 10. Security When Renaming RDNs or Moving Entries

Changing a DN is a write operation with broader impact than searching. Essential controls include:

- **Enforce TLS:** use LDAPS or StartTLS with certificate and hostname verification; never transmit Bind credentials or sensitive operations over unencrypted channels.
- **Least privilege:** the application's Bind account should only have rename/move permissions within approved OUs; verify directory ACLs and avoid using a global admin account for all use cases.
- **Business authorization checks:** is the API caller truly authorized to change the UID or move an account to another OU? Never let the client supply an arbitrary target DN directly to `rename`.
- **Safe DN construction:** use `LdapNameBuilder`/`LdapName`, validate allowed RDN types, target OU, and relationship to the base DN. Escaping filters during searches is a separate concern.
- **Proper auditing:** record request ID, actor, reason, and old/new DNs in appropriate security logs; avoid logging credentials or sensitive attributes. Limit logging DNs in public-facing systems.
- **Blast radius control:** determine whether the operation could rename an entire subtree's DNs, affect group memberships, or cross OU permission boundaries.

Do not assume that because an entry gets a new `uid`, the user automatically receives new access rights; Bind, group memberships, and ACL policies must be re-evaluated after the operation.

## 11. Testing Rename/Move Against a Directory

Unit tests can verify **business rules** (who is allowed to rename, RDN format, valid target OUs), but real effects on DNs and attributes must be verified via **integration tests** against a directory whose schema/ACLs resemble the target environment.

| Test case | Setup | Expected result to verify |
| --- | --- | --- |
| Change `uid=linh` to `uid=linh.tran`, drop old RDN | Entry has one UID value | New DN exists, old DN is gone; new UID is added, old UID is removed if server/schema allows |
| Change UID and keep old RDN | Multi-valued UID attribute, `deleteOldRDN=FALSE` | New DN exists; both old and new UIDs are present if accepted |
| Switch RDN from `cn` to `uid` | `inetOrgPerson` entry with mandatory `cn` | Last `cn` value is not lost; schema-violating operations must error |
| Move from `ou=people` to `ou=active` | Target OU exists | DN changes branch; `uid` stays intact and is not altered by OU |
| Target DN already has an entry | Create colliding entry | Server rejects; original entry remains untouched |
| Missing rename or move permissions | Bind with read-only account | Command fails; ACL is not bypassed |
| Rename entry with children | Create OU and child entries | Verify server support, descendant DNs/references, and post-operation permissions |
| Group references old DN | Entry is a group member | Re-read `member`/`uniqueMember` or actual linked-attribute behavior |
| Lookup by old and new DN | Rename succeeds | Old DN does not exist; new DN reads the right entry |
| Repository lookup by UID after rename | `deleteOldRDN` TRUE/FALSE | Correctly understand why `findByUid(oldUid)` may or may not still return a result |
| Retry after timeout | Unclear if first request succeeded | Reconcile DNs and stable ID; avoid wrong operations or duplicate writes |

### 11.1. Verification Example Using `ldapsearch`

Suppose you renamed to `uid=linh.tran` and use an LDAPS endpoint; query at the new DN with base scope:

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=directory-reader,ou=services,dc=example,dc=org" -W \
  -b "uid=linh.tran,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn uid cn sn objectClass
```

Check the old DN:

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=directory-reader,ou=services,dc=example,dc=org" -W \
  -b "uid=linh,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn uid
```

If the rename succeeded and no entry remains at the old DN, the second query typically returns `noSuchObject` (LDAP result code 32), provided ACLs do not hide results. To see whether the old `uid` was kept or removed, read the **attribute values at the new DN**, not just by querying the old DN.

For a move to `ou=active`, replace the search base with `uid=linh,ou=active,dc=example,dc=org`. These commands use illustrative hostnames, accounts, and DNs; appropriate read permissions and a trusted CA certificate must be configured.

## 12. Common Pitfalls When Working with the New DN

| Symptom | Explanation/check |
| --- | --- |
| Edited `uid` on Java entity and called `save`, but DN didn't change | Modifying an attribute differs from Modify DN; call rename explicitly and reload the entry |
| RDN rename succeeded, yet searching old UID still returns results | Old RDN value may have been retained due to `deleteOldRDN=FALSE` |
| RDN rename rejected due to schema | New RDN uses an invalid attribute or removes the last `MUST` value |
| Rename failed because target DN exists | Handle collision; do not overwrite the entry |
| Move succeeded, yet repository returns empty | Repository/`@Entry(base)` still searches the old OU |
| After rename, groups no longer recognize the user | Member attribute contains the old DN; check the directory's auto-update mechanism |
| New DN duplicates `dc=example,dc=org` | Passed an absolute DN to an API that already applies `ContextSource.base` |
| DN contains commas/plus signs and code mishandles it | Use `LdapNameBuilder`/`LdapName`; never manually `split` or concatenate strings |
| Cannot move to another branch | Target OU, ACL permissions, server limits, or naming context must be checked |
| `cn` attribute did not change even though UID in DN changed | Because `cn` is not part of the `uid=...` RDN; it is independent data |

## 13. Self-Check Questions

1. **If a DN changes from `uid=linh,ou=people,...` to `uid=linh.tran,ou=people,...`, which attribute must be examined?** `uid` is the naming attribute; the new value must exist, and the old value is kept or removed according to `deleteOldRDN` semantics and schema.
2. **Does moving `uid=linh` from `ou=people` to `ou=active` force changing `uid`?** No. If the RDN does not change, the naming value can remain intact.
3. **Does `deleteOldRDN=FALSE` keep the old DN as an alias?** No. It keeps the old naming attribute value if the server permits; the current DN has already changed.
4. **Can you delete the only `cn` value of an `inetOrgPerson` entry when switching the RDN to `uid`?** Usually no, because `cn` is a mandatory attribute of inherited objectClasses; the schema must remain valid.
5. **Why does `findByUid(oldUid)` sometimes still return the entry after a rename?** Because `oldUid` may still remain as a value of the `uid` attribute if it was not deleted.
6. **Does `@Id` on a Spring Data LDAP entity update automatically from the server after `LdapTemplate.rename`?** No. You must re-read/reload the object at the new DN and update application caches/references.
7. **Why check `member` in groups after a rename/move?** Because some groups store member DNs; changing an entry's DN does not guarantee all other references update automatically.
8. **What are the two main components forming a new DN?** The new RDN and the target parent entry's DN (`newSuperior` if moving).

**Key takeaway:** LDAP renaming must be understood as a **Modify DN operation on the actual entry**. The new DN depends on **the new RDN and new parent DN**; a new RDN triggers rules regarding **naming attribute values** and `deleteOldRDN`, whereas moving OUs with an unchanged RDN does not require altering that value. When using Spring Data LDAP, keep DN/`@Id` and `@Attribute` properties consistent, invoke `LdapTemplate.rename` in a controlled manner, re-read the result, and reconcile schemas, groups, ACLs, caches, and related systems.
