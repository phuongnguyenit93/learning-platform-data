# Designing DN Naming Rules to Minimize Renames and Moves

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Distinguished Name (DN)**, Relative Distinguished Name (RDN), position in the DIT, and an object's durable identity.
2. Choose naming attributes and OU structures that rarely change when users change names, change emails, switch departments, or change roles.
3. Design RDNs based on stable keys while keeping display names and business information in updatable attributes.
4. Establish a naming contract with clear rules for uniqueness, schema, escaping, casing, and lifecycle.
5. Understand the impact of Modify DN on full DNs, RDN attributes, group memberships, caches, and referencing systems.
6. Use `LdapNameBuilder`, `LdapName`, and Spring Data LDAP repositories to create, store, and look up entries safely.
7. Distinguish server-specific referential integrity capabilities from standard LDAP behavior.
8. Plan naming convention migrations and test renames/moves without losing identity or data relationships.

This lesson belongs to the **Distinguished Names and Identities** chapter of the `SPRING_DATA_LDAP` module. The module helps Java applications access an LDAP directory service via Spring Data LDAP repositories, map hierarchical entries to Java objects, and work with DNs, `objectClass`, schemas, repositories/`LdapTemplate`, CRUD, safe filters, connection security, and directory testing.

A well-designed DN naming rule makes the directory readable and easy to administer. More importantly, it minimizes situations where a routine business change forces the application to change an entry's address, bulk-update references, and invalidate caches.

## 1. A DN Is a Directory Tree Address, Not an Immutable Identity

LDAP stores entries in a Directory Information Tree (DIT). Each entry has a DN defining its position in the tree.

Example:

```text
uid=alice,ou=people,dc=example,dc=org
```

This DN consists of:

| Component | Role |
| --- | --- |
| `uid=alice` | RDN of the user entry |
| `ou=people` | RDN of the parent container |
| `dc=example` | Naming context component |
| `dc=org` | Remaining root-side component of the DN |

In standard DN representation, the leftmost RDN is closest to the entry; subsequent RDNs identify parents and ancestors in turn.

### 1.1. RDN and Full DN

- **RDN (Relative Distinguished Name):** name distinguishing the entry within its immediate parent.
- **DN (Distinguished Name):** sequence of RDNs from the entry to the tree's naming context/root.
- **Parent DN:** DN of the immediate parent entry.
- **Naming context:** the subtree that a directory server is responsible for serving as a data unit.

For example, two users can share the same `uid` if they reside under two different parents:

```text
uid=alice,ou=employees,dc=example,dc=org
uid=alice,ou=contractors,dc=example,dc=org
```

The two full DNs differ. However, if the system requires a unique key organization-wide, guaranteeing uniqueness within a single OU is not enough.

### 1.2. DNs Can Change on Rename or Move

Suppose a user changes their display name from Alice to Alicia:

```text
Before:
cn=Alice Nguyen,ou=people,dc=example,dc=org

After:
cn=Alicia Nguyen,ou=people,dc=example,dc=org
```

If `cn` is used as the RDN, the DN changes whenever the display name changes.

Similarly, if a user moves from OU `employees` to `alumni`:

```text
Before:
uid=acct-7f31,ou=employees,dc=example,dc=org

After:
uid=acct-7f31,ou=alumni,dc=example,dc=org
```

The RDN does not change, yet the full DN still changes because the parent DN changed.

This is a critical design point: **a stable RDN only prevents renames in the entry's own name component; it does not make the DN immutable if the parent container also changes.**

### 1.3. Distinguishing Four Types of Names/Identifiers

| Concept | Example | Mutable? | Used For |
| --- | --- | --- | --- |
| DN | `uid=acct-7f31,ou=people,...` | Yes, on rename/move | Entry address in the DIT |
| RDN | `uid=acct-7f31` | Yes, on rename | Entry name under parent |
| Business/login name | `alice`, `alice@example.org` | May change per policy | Login, communication, display |
| Stable identity | Immutable UUID/ID | Unchanged over identity lifecycle | Data correlation, auditing, cache keys |

Do not use DNs as long-term primary keys in application databases, events, public URLs, or cache keys if objects can be renamed or moved.

### 1.4. @Id in Spring Data LDAP Does Not Make a DN an Immutable ID

An entity typically uses the DN as its ID:

```java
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

    @Attribute(name = "mail")
    private String email;
}
```

`@Id Name dn` is the address Spring Data LDAP uses to locate the entry. When the entry is moved, the new DN differs; already-loaded objects or cached entries do not automatically switch to the new address.

If the application needs to locate the same person again after a rename/move, also store a stable identity such as a contractually immutable `uid`, `appPersonId`, `entryUUID`, or `objectGUID` depending on the directory.

## 2. DN Naming Rules That Cause Costly Changes

A naming convention causes frequent renames and moves when mutable business attributes are placed into the RDN or parent OUs.

### 2.1. Using Display Name as the RDN

Example:

```text
cn=Alice Nguyen,ou=people,dc=example,dc=org
```

`cn` is usually the common name/display name. Names can change due to marriage, spelling corrections, formatting changes, or HR system sync updates.

If the DN is based on `cn`, every name correction can trigger:

- Modify DN.
- Updating referencing attributes that store DNs.
- Invalidating caches holding old DNs.
- Re-syncing systems storing DNs.
- Re-evaluating DN-based permissions and policies.
- Updating audit/integration logs if they rely on DNs as identifiers.

### 2.2. Using Email or UPN as the RDN

Example:

```text
mail=alice@example.org,ou=people,dc=example,dc=org
```

Emails and UPNs are often convenient login names, yet they can change when someone changes their legal name, changes email domains, switches companies/tenants, merges domains, or updates identity policies.

If email is in the RDN, changing email means changing the DN. Keep email in its own attribute and only use it as an RDN if the organization commits to its immutability for the entry's entire lifecycle.

### 2.3. Encoding Department, Title, or Location in OUs

Example:

```text
cn=Alice,ou=Engineering,ou=HoChiMinh,ou=Employees,dc=example,dc=org
```

This forces organizational changes to trigger entry moves:

- Alice transfers from Engineering to Platform.
- Alice relocates from Ho Chi Minh City to Hanoi.
- The Engineering group splits into two units.
- An employee becomes a contractor while remaining the same identity.

If OUs mirror a frequently changing org chart, DNs become a mirror of the org chart and require constant updates.

### 2.4. Using Group Name as the DN When Groups Rename Often

Example:

```text
cn=Engineering,ou=groups,dc=example,dc=org
```

If the group is renamed to Platform Engineering, the DN changes and every reference to the group can be impacted.

Separate:

- Stable group identity: immutable group code.
- Group display name: updatable display name.
- Description/department/owner: business metadata updated independently.

### 2.5. Putting Personal Data or Secrets in a DN

DNs can appear in logs, audits, referrals, error messages, URLs, or traces. Never place national IDs, birth dates, personal phone numbers, or secrets in an RDN.

A random/opaque identifier reduces information leakage and avoids changing DNs when personal details are updated.

## 3. Designing RDNs Around a Stable Key

The goal is choosing a value that is:

- Unique within the required scope.
- Unchanged when name, email, department, or job title changes.
- Never reused for a different identity.
- Controlled by an authoritative issuing system.
- Compatible with directory schemas and matching rules.
- Free of unnecessary sensitive data.

### 3.1. Example Using `uid` as an Immutable Account Key

If the organization defines `uid` as an immutable internal account key, you can structure entries as:

```ldif
dn: uid=acct-7f31a2,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: acct-7f31a2
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
```

When Alice changes her name or email:

```ldif
dn: uid=acct-7f31a2,ou=people,dc=example,dc=org
changetype: modify
replace: cn
cn: Alicia Nguyen
-
replace: mail
mail: alicia@example.org
```

The DN stays unchanged because the RDN uses `uid=acct-7f31a2`, independent of `cn` and `mail`.

**Condition:** `uid` in this example is guaranteed by organizational contract to be an immutable internal key. In many systems, `uid` is a mutable username; if so, do not apply this pattern without revising the naming contract.

### 3.2. Using a Custom Stable ID When Standard Attributes Do Not Fit

If `uid` must reflect the username, you can define a dedicated attribute such as `appPersonId` in your organization's schema:

```ldif
dn: appPersonId=01J9Q7M2R4K8,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: appPerson
appPersonId: 01J9Q7M2R4K8
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
```

`appPerson` here is an illustrative auxiliary object class defined by the organization to allow `appPersonId`. Before using it, deploy the attribute/objectClass schema across all relevant servers/replicas and verify that the naming attribute is permitted by the schema.

When Alice changes her username:

```ldif
dn: appPersonId=01J9Q7M2R4K8,ou=people,dc=example,dc=org
changetype: modify
replace: uid
uid: alicia
```

The DN does not change.

Do not invent custom schemas just to avoid an occasional rename. Evaluate compatibility with other LDAP applications, provisioning, replication, backup/restore, and administration tools.

### 3.3. Server-Assigned vs. Application-Assigned Identifiers

Some directories provide stable operational identifiers:

| Directory / Attribute Type | Role | Should It Be Used Directly as an RDN? |
| --- | --- | --- |
| Active Directory `objectGUID` | Server-assigned GUID, unchanged when object is renamed/moved in AD DS | Usually used for identification/referencing; do not assume it can be used as a naming attribute |
| OpenLDAP `entryUUID` | Server-assigned operational identifier for an entry | Used as a stable lookup key; not a typical user-modifiable naming attribute |
| Application-issued `appPersonId` | Application-controlled durable key | Can be used as RDN if schema permits and contract is enforced consistently |
| Contractually immutable `uid` | Account key | Can be used as RDN if it is not a mutable login name |

**Do not confuse a stable identifier with a naming attribute.** An attribute may be immutable yet be a server-managed operational attribute that clients cannot write or the schema does not allow as an RDN.

### 3.4. Stable IDs Must Never Be Reused

If a user leaves the company and another person receives the same `uid`, applications storing `uid` as a foreign key may mistakenly merge the history of two people.

Rules should clearly state:

- Stable IDs are issued only once.
- Never reuse after deletion or disabling.
- Clear policy on whether a rehire retains the same identity or gets a new one.
- If data is restored/migrated, preserve the ID of the same identity.
- If two identities are merged, keep a mapping/audit trail from old IDs to the canonical new ID.

### 3.5. Stable IDs in Groups

Groups can also change names or owners. You can use a stable group code in the RDN and store the display name in an attribute:

```ldif
dn: cn=grp-01J8D2,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: grp-01J8D2
description: Platform Engineering
member: uid=acct-7f31a2,ou=people,dc=example,dc=org
```

In this example, `cn` is both the naming attribute and a required attribute of `groupOfNames`, while its value is a stable group code. The friendly name resides in `description` (or a schema-appropriate display attribute).

If the application needs a dedicated `displayName`, verify that the schema/server supports that attribute; do not assume every directory shares the same custom attributes.

## 4. Designing a Low-Churn OU Hierarchy

Even when a user's RDN is stable, changing the parent OU still changes the DN. Thus the upper tree structure must also be designed thoughtfully.

### 4.1. Create Containers Along Stable Lifecycle and Governance Boundaries

A basic structure:

```text
dc=example,dc=org
├── ou=people
├── ou=groups
├── ou=service-accounts
└── ou=devices
```

These OUs classify entries by relatively stable entry types. A user switching departments remains in `ou=people`; a renamed group remains in `ou=groups`.

Examples:

```text
uid=acct-7f31a2,ou=people,dc=example,dc=org
uid=acct-9b28c1,ou=people,dc=example,dc=org
cn=grp-01J8D2,ou=groups,dc=example,dc=org
```

Department, location, manager, cost center, or employment status are represented via attributes and group memberships.

### 4.2. When Should OUs Be Split by Tenant, Region, or Lifecycle?

A deeper hierarchy makes sense when it reflects a stable boundary with operational meaning:

| Boundary | When Appropriate | Risk |
| --- | --- | --- |
| Tenant | Tenant is an independent, rarely changing data/lifecycle unit | Tenant transfers change DNs |
| Region | Stable residency, replication, or admin boundary requirements | Regional reorganization forces bulk moves |
| Identity type | People, groups, devices, service accounts have different policies | Reclassification may trigger a move |
| Department | Only when the OU is a durable administrative boundary | Org charts change frequently |
| Manager/team | Rarely suitable as a parent OU | One team shuffle changes many DNs |

Do not pick a hierarchy merely because it mirrors today's org chart. Ask: **if this unit renames, merges, or splits, do we genuinely need to move entries in the directory?**

### 4.3. Do Not Encode the Entire Org Tree into the DN

Instead of:

```text
uid=acct-7f31,
ou=platform,
ou=engineering,
ou=technology,
ou=ho-chi-minh,
ou=employees,
dc=example,dc=org
```

Consider:

```text
uid=acct-7f31,ou=people,dc=example,dc=org
```

and store organizational details as attributes:

```ldif
departmentNumber: D042
departmentName: Platform Engineering
l: Ho Chi Minh City
employeeType: permanent
manager: uid=acct-91b2,ou=people,dc=example,dc=org
```

`manager` in the example is a DN reference and can still change if the manager moves. If the application needs a durable reference, store the stable manager ID in the authoritative source and resolve it to the current DN when writing to LDAP.

### 4.4. Parent Containers Also Need Stable Naming

Avoid creating `ou=2026-hiring` if entries will stay in the directory after the hiring campaign ends. Containers tied to campaigns or project teams force bulk moves when the lifecycle concludes.

Containers should reflect **long-term storage and administrative boundaries**, while campaigns, projects, and lifecycle states should be attributes or group memberships.

## 5. Writing a Naming Contract Before Creating Entries

A naming convention is more than a DN string template. It is a contract across applications, schemas, administrators, provisioning, and integrated systems.

### 5.1. Contract Elements to Define

| Element | Question to Answer |
| --- | --- |
| Stable identity | Which key identifies the same object across renames/moves? |
| RDN attribute | Which attribute forms the RDN? Is it permitted by the schema? |
| Uniqueness scope | Is the ID unique per OU, naming context, tenant, or forest-wide? |
| Immutability | Which actors may change the key, if ever? |
| Reuse policy | Can an ID be reused after deletion or disabling? |
| Parent hierarchy | Which container holds entries, and is that container stable? |
| Attribute lifecycle | How do `cn`, `mail`, `uid`, department, and manager change? |
| Case/matching | Which equality matching rule does the server enforce? |
| Encoding | How are Unicode, whitespace, and special characters handled? |
| Move policy | Can entries change parents? Within the same naming context or across? |
| References | How do groups, managers, and external apps update DNs? |
| Ownership | Which system is the authoritative owner of the stable ID and parent DN? |

### 5.2. Choose One Simple Naming Attribute

An RDN can contain multiple AVAs, for example:

```text
ou=people+cn=Directory Users,dc=example,dc=org
```

Multi-valued RDNs are valid in LDAP, yet usually make naming contracts harder to manage. For business applications, prefer a single naming attribute with a clear stable key and easily verifiable uniqueness rules.

### 5.3. Check the Schema Before Finalizing the Naming Attribute

When choosing an attribute as the RDN, verify:

- Is the attribute type declared in the schema?
- Does the entry's object class allow that attribute?
- Does the attribute syntax fit the ID values?
- Is the equality matching rule clear?
- Is the attribute operational / `no-user-modification`?
- Can the attribute be written during Add / Modify DN?
- Do schemas across all servers/replicas in the topology share the same version?

Do not use `entryUUID`, `objectGUID`, `createTimestamp`, or other operational attributes as an RDN simply because they are stable. Server-managed attributes may not allow clients to use them as naming attributes.

### 5.4. Uniqueness and Collision Rules

If the RDN uses `uid`, `appPersonId`, or `cn`, determine:

- Is naming-context-wide uniqueness required?
- Can multiple OUs contain the same value?
- When two workers generate the same ID, who handles collisions?
- Should you pre-check before Add or rely on the Add result code?
- When restoring from backup, can IDs collide?

A pre-Add search check does not eliminate race conditions. The server remains the final authority on whether a DN already exists; applications must handle `entryAlreadyExists` and distinguish valid duplicates from identity conflicts.

### 5.5. Normalizing Naming Values

Establish clear rules for letter casing, Unicode normalization if the application requires a single canonical form, leading/trailing spaces, schema-disallowed characters, maximum length, and ID prefixes/suffixes.

Do not invent DN comparison logic by lowercasing the entire string. DN equality depends on each attribute type's matching rule; different string representations may still represent the same DN.

## 6. DN Escaping and Building DNs Safely in Java

A DN string uses commas to separate RDNs. If an RDN value also contains commas, plus signs, quotes, or backslashes, it must be escaped per RFC 4514.

Example common name value:

```text
CN=Nguyen, Alice
```

With manual string concatenation, the comma in the name can be misinterpreted as an RDN boundary. Proper escaped representation:

```text
cn=Nguyen\, Alice,ou=people,dc=example,dc=org
```

### 6.1. Characters Requiring Attention

RFC 4514 defines escaping for cases such as:

- Leading or trailing spaces in a value.
- Leading `#` in a value.
- Characters `"`, `+`, `,`, `;`, `<`, `>`, `\`.
- Null byte.

Do not manually replace a handful of characters with regex and assume the DN is safe. Use an RDN/DN library to encode properly.

### 6.2. Using LdapNameBuilder

Spring LDAP provides `LdapNameBuilder` to construct `LdapName`:

```java
import javax.naming.Name;

import org.springframework.ldap.support.LdapNameBuilder;

String stableUid = "acct-7f31a2";

Name personDn = LdapNameBuilder
    .newInstance("dc=example,dc=org")
    .add("ou", "people")
    .add("uid", stableUid)
    .build();

System.out.println(personDn);
```

The output looks like:

```text
uid=acct-7f31a2,ou=people,dc=example,dc=org
```

`LdapNameBuilder` prepends each new component to the start of the constructed DN. Starting from the base DN, adding the OU, and then adding the entry's RDN produces the proper leaf-to-root order.

### 6.3. Values with Commas Are Still Handled as One RDN Value

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name unusualName = LdapNameBuilder
    .newInstance("dc=example,dc=org")
    .add("ou", "people")
    .add("cn", "Nguyen, Alice")
    .build();

System.out.println(unusualName);
```

The builder constructs the RDN and escapes the value properly. Never concatenate:

```java
// Do not do this: values containing commas can break DN structure.
String dn = "cn=" + displayName + ",ou=people,dc=example,dc=org";
```

When input comes from users, validate against the business contract and use the builder; escaping does not replace authorization or validation.

### 6.4. Parsing Existing DNs with LdapName

When parsing a DN from LDAP:

```java
import javax.naming.ldap.LdapName;

LdapName currentDn = new LdapName(
    "uid=acct-7f31a2,ou=people,dc=example,dc=org"
);

```

`LdapName` stores the DN structure rather than treating it as an arbitrary string. Even so, do not use `toString().equals(...)` as a global identity check. When identifying the same object, look up the stable ID in the directory or authoritative system.

## 7. Finding Entries by Stable Identity Instead of Holding Old DNs

Applications should provide a function that resolves a stable ID to its current DN.

### 7.1. Repository Queries on an Immutable Attribute

If `uid` is designated as the stable key:

```java
import java.util.Optional;

import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    Optional<PersonEntry> findByUid(String uid);
}
```

Callers can look up by `uid` instead of storing DNs in many places:

```java
PersonEntry person = personRepository.findByUid("acct-7f31a2")
    .orElseThrow(() -> new PersonNotFoundException("acct-7f31a2"));

Name currentDn = person.getDn();
```

Derived query method names depend on the entity's property/attribute mappings. If using a custom stable ID, map the corresponding property and verify the generated query matches the schema.

### 7.2. Resolving with LdapTemplate

You can look up the DN by a stable attribute:

```java
import java.util.List;
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public Name findPersonRelativeDnByUid(LdapTemplate ldapTemplate, String uid) {
    LdapQuery search = query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(uid);

    List<Name> dns = ldapTemplate.search(
        search,
        (ContextMapper<Name>) context -> context.getDn()
    );

    if (dns.size() != 1) {
        throw new IllegalStateException(
            "Expected exactly one person for stable uid"
        );
    }

    return dns.get(0);
}
```

`ContextMapper` returns a DN relative to `ContextSource`'s base. If the caller needs a full DN, combine the relative DN with the configured base using the `LdapName` API rather than string concatenation. Spring LDAP's query builder handles filter values as assertion values. Never concatenate user-input `uid` directly into a filter string. The application must also enforce uniqueness per contract; multiple matching entries indicate a data integrity issue that must be handled.

### 7.3. Do Not Cache DNs Indefinitely

If you cache:

```text
personId -> uid=acct-7f31a2,ou=people,dc=example,dc=org
```

after a move, that mapping becomes stale. You may cache DNs briefly if you have an invalidation/refresh strategy, while keeping the stable ID as the cache key.

Options:

- Resolve the DN just before writes or sensitive operations.
- Invalidate the mapping upon rename/move events.
- Use a short TTL and handle `noSuchObject` by re-resolving via the stable ID.
- Store `currentDn` as a cacheable locator, not as an identity.
- Never rely on a stale DN in authorization decisions if the entry may have moved or the DN may have been reused.

## 8. Group Membership and DN-Valued References

One of the highest costs of changing a DN is that other entries may store that DN as a value.

Example group:

```ldif
dn: cn=grp-01J8D2,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: grp-01J8D2
description: Platform Engineering
member: uid=acct-7f31a2,ou=people,dc=example,dc=org
```

If the user is moved to another parent, the `member` value may need to be updated to the new DN.

### 8.1. The LDAP Protocol Does Not Guarantee All DN References Auto-Update

Modify DN renames or moves the specified entry. It does not mean every application, cache, database, or DN-valued attribute across the entire directory is automatically updated.

Depending on server and configuration:

- A referential integrity mechanism may auto-update referencing attributes.
- Applications or provisioning services may need to update references.
- There may be server-managed backlinks/linked attributes.
- External data outside the directory may hold references unknown to the server.

Do not assume OpenLDAP behavior matches Active Directory or another LDAP appliance.

### 8.2. OpenLDAP `refint` Overlay Is a Server-Specific Example

OpenLDAP provides the `refint` overlay to maintain certain DN-valued reference attributes. When an entry is renamed or deleted, the overlay can find DN values pointing to that entry and update or remove references.

Example configuration:

```text
overlay refint
refint_attributes member manager
```

Configured attributes must have `distinguishedName` syntax. `refint` is a feature that administrators must configure and test; it is not automatic behavior across all LDAP servers.

Some schemas such as `groupOfNames` require at least one `member`. If removing a reference deletes the last value, configure an appropriate policy such as `refint_nothing` rather than assuming groups can be empty.

### 8.3. Active Directory Has Stable objectGUID

In Active Directory Domain Services, `objectGUID` is a server-issued identifier that does not change when an object is renamed or moved. Microsoft recommends applications store object references using `objectGUID` instead of DN when references must survive renames/moves.

However:

- `objectGUID` is a server-managed identifier, not an application-assigned naming attribute.
- DNs are still required for many LDAP operations.
- When an operation requires a DN, the application must resolve `objectGUID` to the current DN via the appropriate API/LDAP query.
- Other directories use different identifiers; do not assume `objectGUID` exists in OpenLDAP.

### 8.4. Do Not Use Group DN or Member DN as a Business Key

At the database/event layer, prefer storing:

```text
groupId: grp-01J8D2
personId: acct-7f31a2
membershipState: PRESENT
```

When writing to LDAP, resolve the stable identity to the current DN and place it into `member`. This decouples the business relationship from the entry's current address.

If LDAP is the authoritative source, establish a strategy to retrieve stable IDs and reconcile DN references after renames/moves. If multiple systems write memberships, define clear ownership and conflict policies.

## 9. Rename and Move via LDAP Modify DN

LDAPv3 defines the Modify DN operation to:

- Change an entry's RDN.
- Move an entry to a new parent.
- Move a subtree to a new location.

The request has these fields:

| Field | Role |
| --- | --- |
| `entry` | Current DN of the entry to change |
| `newrdn` | New RDN |
| `deleteoldrdn` | Whether to delete the old RDN value or keep it as an ordinary attribute |
| `newSuperior` | New parent DN when performing a move |

### 9.1. Renaming an RDN

Example changing an RDN:

```text
Before:
cn=Alice Nguyen,ou=people,dc=example,dc=org

newrdn:
cn=Alicia Nguyen

After:
cn=Alicia Nguyen,ou=people,dc=example,dc=org
```

`newrdn` is an RDN, not a full DN.

If `deleteoldrdn=TRUE`, the attribute value forming the old RDN (if no longer used by the new RDN) is removed from the entry. If `FALSE`, the old value is retained as an ordinary attribute.

For example, an entry has `cn: Alice Nguyen` and is renamed to `cn=Alicia Nguyen`:

- `deleteoldrdn=TRUE`: the old `cn: Alice Nguyen` value is removed if no longer part of the new RDN.
- `deleteoldrdn=FALSE`: `cn: Alice Nguyen` may be kept as a `cn` value that no longer distinguishes the entry.

### 9.2. Moving to a New Parent

Example moving a user:

```text
Current DN:
uid=acct-7f31a2,ou=people,dc=example,dc=org

New parent:
ou=alumni,dc=example,dc=org

New DN:
uid=acct-7f31a2,ou=alumni,dc=example,dc=org
```

The new parent must exist. The server checks schema and data constraints. LDAP clients should not assume they can move entries arbitrarily across any naming context or across servers.

### 9.3. Moving and Renaming Together

Modify DN can change both the RDN and the parent in the same operation:

```ldif
dn: cn=Alice Nguyen,ou=people,dc=example,dc=org
changetype: modrdn
newrdn: cn=Alicia Nguyen
deleteoldrdn: 1
newsuperior: ou=alumni,dc=example,dc=org
```

This is an illustrative Modify DN LDIF. Support for moving subtrees and naming context boundaries depends on the server.

### 9.4. Do Not Use Regular Modify to Remove an RDN Value

LDAP Modify must not be used to delete a distinguished value currently forming the RDN. To rename, use the Modify DN operation.

Therefore, when an entity has `@Id Name dn` and a naming attribute is part of the RDN, an ordinary update to that attribute is not equivalent to changing the DN. You must execute the proper rename operation, update object state, and resolve the new DN afterward.

### 9.5. Do Not Assume Cross-Naming-Context or Cross-Server Moves Are Always Supported

RFC 4511 requires `newSuperior` to exist and notes that clients should not expect arbitrary moves across naming contexts or servers to succeed. Some products offer extensions, which must be verified individually.

When moving data between two naming contexts or servers:

1. Identify the stable identity.
2. Export the entry and any necessary subordinates.
3. Create the entry at the target per target schema.
4. Verify attributes, ACLs, and memberships.
5. Update references per policy.
6. Switch traffic/consumers to the new DN.
7. Delete the old entry after reconciliation, with a rollback plan.

This is a multi-step migration workflow and must not be treated as a simple rename command.

## 10. Spring LDAP Example for a Controlled Move Operation

Spring LDAP provides `rename(Name oldDn, Name newDn)` on `LdapTemplate`. The API accepts the old DN and the new full DN.

Illustrative example:

```java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

Name oldDn = LdapNameBuilder
    .newInstance("ou=people")
    .add("uid", "acct-7f31a2")
    .build();

Name newDn = LdapNameBuilder
    .newInstance("ou=alumni")
    .add("uid", "acct-7f31a2")
    .build();

ldapTemplate.rename(oldDn, newDn);
```

Before calling:

- Verify `oldDn` belongs to the expected stable identity.
- Verify the parent of `newDn` exists.
- Verify the caller has rename/move permissions.
- Verify no entry already occupies the destination DN.
- Verify the move does not cross naming context or server boundaries.
- Plan how `member`, `manager`, and DN-valued references will be updated.
- Prepare cache refreshes and event publishing after the server confirms success.

This example assumes `ContextSource` is configured with base `dc=example,dc=org`, so the two passed `Name` objects are relative to that base. If `ContextSource` declares no base, use full DNs for both `oldDn` and `newDn`.

## 11. Recommended DN Naming Rules

You can use the following checklist when designing naming conventions for a new directory.

### 11.1. Rules for Users / Persons

- RDN uses an organization-issued stable key, not display name.
- If `uid` is a mutable login name, do not treat it as a stable key.
- Email, UPN, display name, department, location, and manager are mutable attributes.
- Parent OU should be a stable container such as `ou=people`.
- Stable IDs are never reused for another person.
- If the directory provides `entryUUID`/`objectGUID`, store it as a stable identifier per product capabilities.

### 11.2. Rules for Groups

- Groups have their own stable IDs.
- Group display names and descriptions reside in appropriate attributes.
- Parent OU is `ou=groups` or another stable boundary.
- Memberships are stored per the directory's schema/attributes.
- When a group is renamed, update references and caches per policy.

### 11.3. Rules for Service Accounts

- Use stable service/client codes, e.g., `svcId=payments-api` or `uid=svc-payments-01`.
- Do not use mutable hostnames or pod names as RDNs.
- Never include secrets, passwords, or tokens in DNs.
- Service accounts should live in a stable container such as `ou=service-accounts`.
- ACL permissions bind to the stable identity with clear scope.

### 11.4. Rules for OUs / Containers

- Name along stable storage, administrative, or replication boundaries.
- Avoid encoding department names, projects, or hiring campaigns if they change frequently.
- Keep naming contexts clean and plan partitioning/replication.
- If splitting OUs is necessary, design migration and DN reference updates before rollout.
- Do not create deep layers solely to mirror an org chart.

### 11.5. Sample Naming Convention

| Entry Type | Suggested RDN | Stable Parent | Mutable Information Stored In |
| --- | --- | --- | --- |
| Person | `uid=acct-7f31a2` (if `uid` is immutable) | `ou=people` | `cn`, `mail`, `departmentNumber`, `l` |
| Group | `cn=grp-01J8D2` | `ou=groups` | `description`, display name, owner |
| Service account | `uid=svc-payments-01` | `ou=service-accounts` | description, owner, environment |
| Device | `deviceId=dev-83af` (if schema allows) | `ou=devices` | hostname, IP, location |
| Tenant | `ou=tenant-4d21` if it is a stable boundary | Dedicated naming context | tenant display name, contact |

This is an illustrative convention; attribute names and object classes must match the target directory's schema.

## 12. Migrating from Legacy Naming Conventions

If a system already uses name-based or department-based DNs, never bulk-change them directly in production.

### Step 1: Inventory DNs and Dependencies

Locate everywhere DNs are stored or used:

- `@Id Name dn` in entities/caches.
- Database foreign keys or DN columns.
- Group `member`, `uniqueMember`, `manager`, and DN-valued attributes.
- Event payloads, queue messages, search indices.
- ACLs/ACIs or policies targeting DNs.
- Application configs, provisioning scripts, scheduled jobs.
- Monitoring/auditing and external integrated systems.

Document which system owns each reference.

### Step 2: Select and Backfill a Stable Identity First

- Pick an ID with clear uniqueness and reuse policies.
- Add the attribute to schema/entries if needed.
- Backfill stable IDs onto existing entries.
- Check for collisions and missing values.
- Block provisioning from creating new entries without a stable ID.
- Maintain a `stable ID → current DN` mapping.

### Step 3: Update Consumers Before Moving

Consumers should accept stable IDs or resolve current DNs. If consumers still store old DNs, changing DNs before updating consumers can break workflows.

A common rollout strategy:

1. Deploy code capable of reading both stable IDs and old DNs.
2. Backfill the mapping.
3. Switch consumers to stable IDs.
4. Monitor requests still relying on old DNs.
5. Only after old usage drops to an acceptable level, begin renames/moves.

### Step 4: Execute Migration in Small Batches

For each entry:

1. Resolve `stable ID → current DN`.
2. Compute the target DN from the naming contract.
3. Verify the target parent DN exists.
4. Verify the target DN is unoccupied.
5. Execute Modify DN or the appropriate migration workflow.
6. Re-read the entry by stable ID.
7. Verify the RDN attribute and parent.
8. Check group/manager references.
9. Invalidate caches and publish an event with the stable ID.
10. Write an audit record of the outcome.

Never run a script moving thousands of entries before testing on a directory replica with matching schemas and ACLs.

### Step 5: Reconcile References and Plan Rollback

- Verify referential integrity overlays or linked attribute semantics.
- Reconcile all application-managed DN references.
- Retain the `old DN → stable ID → new DN` mapping during the transition window.
- If a step fails, halt the batch and identify which entries already moved.
- Rollback must use the stable ID to locate the entry; do not blindly rename back to the old DN, as that DN may have been reused.
- Never delete old entries in cross-context migrations before confirming complete target data.

## 13. Testing Naming Conventions and Renames/Moves

A naming convention must be tested at both the Java level and the LDAP server level.

### 13.1. Testing DN Structure

| Scenario | Expected Result |
| --- | --- |
| Normal stable ID | DN has proper parent/RDN |
| Value containing comma | Builder escapes properly |
| Value containing plus/quote/backslash | DN re-parses with intact structure |
| Unicode | DN is stored/read consistently per encoding |
| Leading/trailing spaces | Properly escaped per RFC 4514 |
| Leading `#` in value | Properly escaped |
| Duplicate RDN under same parent | Server rejects entry collision |
| Same RDN under different parents | Allowed if naming scope and business contract permit |
| Attribute absent from schema | Add/Modify DN fails per schema |
| Operational attribute as RDN | Server rejects if modification/naming use is disallowed |

### 13.2. Testing Business Changes

| Change | Should DN Change Under a Stable Convention? |
| --- | --- |
| Change `cn`/display name | No |
| Change email | No |
| Change UPN/login alias | No, unless alias is the stable key |
| Change department | No, if OU does not encode department |
| Change manager | No |
| Change group display name | No |
| Transition employee → alumni | Only if policy requires moving parents; needs migration/reference plan |
| Switch tenant | May change if tenant is a naming boundary; needs explicit migration |
| Rotate service credential | No |
| Change hostname/device IP | No if RDN uses a stable device ID |

### 13.3. Testing Modify DN

- Rename RDN and verify `deleteoldrdn` behaves as expected.
- Move parent and verify new DN.
- Move subtree containing subordinate entries.
- Missing destination parent.
- Destination DN already exists.
- Caller lacks rename permission.
- Unsupported move across naming contexts/servers.
- Schema disallows new naming attribute.
- `member`, `manager`, or other references after rename.
- Verify pre-rename cached entries/entities refresh properly.
- Verify what error clients using the old DN receive after rename and whether they can re-resolve via stable ID.

### 13.4. Testing Server-Specific Referential Integrity

If using OpenLDAP `refint`:

- Configure `refint_attributes` for the proper `distinguishedName`-syntax attributes.
- Rename a user and verify `member`/`manager` are updated.
- Delete a user and verify references are removed.
- Test `groupOfNames` when the last member is removed.
- Verify the overlay is active on the relevant database/backend.

If using Active Directory or another directory:

- Test linked attributes/backlinks according to that server.
- Test rename/move within the same domain and across supported boundaries.
- Verify `objectGUID` remains constant across rename/move.
- Do not extrapolate behavior from OpenLDAP test fixtures.

## 14. Common Mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Name change causes repository to lose entry | `cn` is the RDN so the DN changed | Look up by stable ID and resolve the new DN |
| Department transfer breaks multiple services | Department was encoded in OUs | Use stable OUs and keep department as an attribute |
| Group membership points to old DN | Server does not auto-update references or overlay unconfigured | Use proper referential integrity and reconcile |
| `NoSuchObject` after move | Consumer still uses old DN | Resolve current DN via stable identity |
| `entryAlreadyExists` on rename | Target RDN/parent already holds an entry | Check for collisions; do not overwrite |
| `notAllowedOnRDN` on modify | Tried removing distinguished value with Modify | Use Modify DN |
| `invalidDNSyntax` | DN string concatenation without escaping | Use `LdapNameBuilder`/`LdapName` |
| Unicode DN corrupted | Wrong encoding/escaping or string handling | Test RFC 4514 and UTF-8 |
| Duplicate stable ID | Missing uniqueness scope or centralized issuance | Enforce uniqueness and collision handling |
| Both old and new entries coexist after migration | Multi-step cross-context transfer | Use migration journal, stable ID, and reconciliation |
| Cache returns stale DN | Cache keyed by DN or missing invalidation | Key caches by stable ID and refresh current DN |
| `entryUUID` cannot be used as RDN | Operational attribute is not a user-modifiable naming attribute | Keep as lookup key; use a schema-permitted naming attribute |
| Subtree move fails | New parent missing or boundary unsupported by server | Check `newSuperior`, naming context, and product support |

## 15. Hands-On Exercise

An application currently stores users by DN:

```text
cn=Alice Nguyen,ou=Engineering,ou=HoChiMinh,dc=example,dc=org
```

The application database, group memberships, and caches all store this DN. Alice changes her name to Alicia, then transfers to the Platform department in Hanoi.

**Question A.** How many parts of the DN change across these two events?

**Question B.** Why do `cn` and department/location-based OUs increase operational costs?

**Question C.** Propose a stable ID and a new DN with minimal dependence on mutable business data.

**Question D.** If using `entryUUID` or `objectGUID`, can you default to placing it as the RDN? Why or why not?

**Question E.** When moving an entry, why is changing only the user's DN often insufficient?

**Question F.** How do `deleteoldrdn=TRUE` and `FALSE` differ?

**Question G.** Why can't you use a regular LDAP Modify to delete a value forming the current RDN?

**Question H.** Does RFC 4511 guarantee clients can move entries arbitrarily between two naming contexts or servers?

**Question I.** If the application caches `DN → profile`, how must the cache key and refresh strategy change?

**Question J.** When a cross-context migration fails midway, why are a stable ID and migration journal required?

### Suggested Answers

- **A:** Renaming changes the RDN if `cn` is used; transferring departments/locations changes parent OUs. Both cause the full DN to change.
- **B:** Such attributes change frequently; every change triggers Modify DN, reference updates, cache invalidation, and consumer migration.
- **C:** Use an immutable code such as `uid=acct-7f31a2,ou=people,dc=example,dc=org`; store `cn`, email, department, and location in attributes.
- **D:** No. `entryUUID`/`objectGUID` are typically operational/server-managed identifiers; check schema and naming capabilities. Using them as stable lookup keys is more appropriate.
- **E:** Attributes such as `member`/`manager`, databases, caches, and external systems may still hold the old DN.
- **F:** `TRUE` deletes the old RDN value if no longer part of the new RDN; `FALSE` retains the old value as an ordinary attribute.
- **G:** LDAP forbids Modify from removing a distinguished value; you must use a Modify DN operation.
- **H:** No. The RFC states clients should not expect arbitrary moves across naming contexts/servers; the new parent must exist and the server must support the move.
- **I:** Use the stable ID as the cache key, with the DN as a refreshable/invalidatable locator.
- **J:** Entries may have been partially created or moved; a journal identifies each identity and enables controlled resume or rollback.

## 16. Key Takeaways

- **A DN is an address in the DIT; a stable identity is the object's correlation key.** Never use a DN as a business primary key if entries can be renamed or moved.
- Choose RDNs based on an organization-issued stable key; use `uid` only if it is genuinely immutable by contract.
- Display name, email, UPN, department, title, and location should generally be mutable attributes.
- Design parent OUs around stable administrative/lifecycle boundaries; do not encode the entire org chart into DNs.
- `entryUUID` and `objectGUID` can serve as server-provided stable identifiers, but should not be assumed to be naming attributes.
- Use `LdapNameBuilder` instead of DN string concatenation; test escaping per RFC 4514.
- Renames/moves use Modify DN; understand `newrdn`, `deleteoldrdn`, `newSuperior`, and naming context/server limits.
- Verify all DN-valued references, group memberships, caches, and consumers after renames/moves.
- Use server-specific referential integrity such as OpenLDAP `refint` where appropriate, always testing against an actual directory.
- When migrating naming conventions, roll out stable IDs and update consumers first; migrate in batches with a journal, audit trail, and reconciliation.

## References

1. [RFC 4511 — Lightweight Directory Access Protocol: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html) — DIT, Modify DN, `newrdn`, `deleteoldrdn`, `newSuperior`, and move constraints.
2. [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html) — DN syntax, RDN, and escaping.
3. [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html) — schema, attribute types, object classes, and naming contexts.
4. [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517.html) — syntaxes and matching rules for attribute values.
5. [Spring LDAP — LdapNameBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapNameBuilder.html) — building `LdapName`/RDNs and component ordering.
6. [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — `ContextSource`, `LdapTemplate`, rename, and directory operations.
7. [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — repository abstraction and Object-Directory Mapping.
8. [Microsoft — Object Names and Identities](https://learn.microsoft.com/en-us/windows/win32/ad/object-names-and-identities) — DN changes on rename/move, stable `objectGUID`.
9. [Microsoft — Using objectGUID to Bind to an Object](https://learn.microsoft.com/en-us/windows/win32/ad/using-objectguid-to-bind-to-an-object) — using GUID to identify/bind objects after rename/move.
10. [OpenLDAP Administrator's Guide — Referential Integrity Overlay](https://www.openldap.org/doc/admin26/overlays.html) — `refint`, `refint_attributes`, and updating DN references.
11. [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html) — standard attributes such as `uid`, `cn`, `member`, and `groupOfNames`.
12. [RFC 4530 — LDAP entryUUID Operational Attribute](https://www.rfc-editor.org/rfc/rfc4530.html) — `entryUUID` as a server-issued, operational, non-user-modifiable UUID immutable across renames.
