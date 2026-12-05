# POSIX Groups and the memberUid Attribute

In the **Users and Groups** chapter of **SPRING_DATA_LDAP**, not all LDAP groups store members as Distinguished Names (**DN**). Groups following the **POSIX** model, typically represented with `objectClass=posixGroup`, use the multi-valued **`memberUid`** attribute to list members' **usernames**. This is a major difference compared to `groupOfNames`, which uses `member` containing DNs, or `groupOfUniqueNames`, which uses `uniqueMember`.

In Java applications, Spring Data LDAP can map `posixGroup` to an entity and `LdapRepository`; Spring LDAP's `LdapTemplate` supports querying groups by `memberUid`, finding groups by `gidNumber`, and updating a single member without overwriting the entire list. You also need to understand that **a POSIX user's primary group is usually determined by `gidNumber` on the account**, so querying `memberUid` alone can return an **incomplete group list**.

**Objectives:** read the POSIX schema accurately, distinguish `uid`/`uidNumber`/`gidNumber`/`memberUid`, identify both primary and supplementary groups, structure repository/`LdapTemplate` queries, add/remove members safely, prevent LDAP injection, and test against a directory with realistic data.

## 1. Reviewing LDAP Entries and Group Types

LDAP organizes entries in a directory tree. Each entry has a **DN** specifying its location and attributes governed by **schema** and **`objectClass`**. With an illustrative tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   ├── uid=nam
│   └── uid=binh
└── ou=groups
    ├── cn=engineering
    ├── cn=ops
    └── cn=hr
```

The group `cn=engineering,ou=groups,dc=example,dc=org` can carry `objectClass=posixGroup`. Two groups with the same name in different OUs will have **different DNs**. Searching a group by `cn` returns a single result only when the application defines the search scope and uniqueness policy.

Common group models:

| Model | Common `objectClass` | Membership attribute | Sample values |
| --- | --- | --- | --- |
| **POSIX group** | `posixGroup` | `memberUid` | `lan`, `nam` — **usernames** |
| **DN-based group** | `groupOfNames` | `member` | `uid=lan,ou=people,dc=example,dc=org` — **DNs** |
| **DN-based unique group** | `groupOfUniqueNames` | `uniqueMember` | DNs, optionally with identifier metadata per attribute syntax |
| **Custom-schema group** | Directory-dependent, e.g. vendor-extended objectClass | Per server rules | Do not assume `memberUid` or `memberOf` exists |

**First takeaway:** you cannot write a group membership query like `(member=uid=lan,...)` and reuse it unchanged for `posixGroup`. The membership attribute name, value syntax, and relationship maintenance mechanism are all different. In particular, `memberOf` is typically a reverse-link or server-computed attribute (if supported), **not** a required attribute of the standard `posixGroup`.

## 2. posixGroup in the RFC 2307 Schema

RFC 2307 defines a way to map UNIX-style account and group information to LDAP. Directories implementing the RFC 2307 schema or compatible variants can provide `posixGroup` with key attributes:

| Attribute | Meaning | Typical status |
| --- | --- | --- |
| `cn` | Group name, e.g. `engineering` | Required attribute of `posixGroup` |
| `gidNumber` | Numeric Group ID used in the POSIX model | Required attribute of `posixGroup` |
| `memberUid` | List of usernames belonging to the group, multi-valued | Optional; may be absent |
| `description` | Group description | Optional |
| `userPassword` | Schema-dependent attribute, not used as a group auth basis in typical use cases | No need to read or write for membership lookup use cases |

LDIF example for a group:

```ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: posixGroup
cn: engineering
gidNumber: 21000
memberUid: lan
memberUid: nam
description: Engineering supplementary group
```

In this entry:

- The DN `cn=engineering,ou=groups,dc=example,dc=org` is the name and location of the **group entry**.
- `cn=engineering` is the group's **RDN**, not a member DN.
- `gidNumber=21000` is the group ID in the POSIX model; this is **not** a user UID.
- The two values `memberUid: lan` and `memberUid: nam` indicate **login names**. They have no `uid=`, `ou=people`, or `dc=...` suffix.
- The entry may have **0 or more** `memberUid` values. A group listing no supplementary members can still be valid if `cn` and `gidNumber` satisfy the schema.

**`memberUid` is a multi-valued attribute, not a comma-separated string.** In LDIF, each value appears on a separate line with the same attribute name; when mapping in Java, use an appropriate collection/set type. The list has no guaranteed business ordering.

### 2.1. Is GID Required to Be Unique?

POSIX administration applications **should enforce a uniqueness policy for `gidNumber`** within the relevant namespace, because two groups sharing the same GID can cause confusion when resolving permissions on UNIX hosts. However, never assume the bare LDAP schema alone enforces a unique constraint on `gidNumber` across all entries. Likewise, `cn` and `uid` may collide across different OUs/naming contexts unless forbidden by server configuration or policy.

When implementing provisioning, check both **the organization's GID allocation rules** and existing data, handle race conditions/conflicts, and never derive GIDs randomly from group names.

## 3. posixAccount: Users Linked by uid and gidNumber

The POSIX model typically places `posixAccount` attributes on the user entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: posixAccount
uid: lan
cn: Lan Nguyen
sn: Nguyen
uidNumber: 11001
gidNumber: 21000
homeDirectory: /home/lan
loginShell: /bin/bash
```

Fields to distinguish:

| Account attribute | Example | What is it used for? |
| --- | --- | --- |
| `uid` | `lan` | **Username**; `memberUid` typically references this value |
| `uidNumber` | `11001` | Numeric user ID under POSIX |
| `gidNumber` | `21000` | User's **Primary GID** |
| `homeDirectory` | `/home/lan` | Home directory path in UNIX/Linux environments |
| `loginShell` | `/bin/bash` | Login shell, if permitted by environment policy |

In RFC 2307, `posixAccount` has required attributes such as `uid`, `uidNumber`, `gidNumber`, `cn`, and `homeDirectory`. When combined with `inetOrgPerson` to store users, the entry must also satisfy required attributes of the structural objectClass, such as `sn`. The actual directory schema may differ or use the RFC 2307bis variant; always inspect the enabled schema.

### 3.1. Primary Group Differs from Supplementary Group

This is the most important boundary when reading POSIX membership:

A user's **Primary group** is determined from `posixAccount.gidNumber`. For example:

```text
uid=lan:
    uidNumber=11001
    gidNumber=21000

cn=engineering:
    gidNumber=21000
    memberUid=[lan, nam]
```

Lan has primary GID `21000` and the `engineering` group also has GID `21000`, so POSIX applications treat `engineering` as Lan's **primary group**. This relationship exists **even if** the `engineering` entry does not have a `memberUid: lan` line.

**Supplementary groups** are typically represented by the username appearing in the `memberUid` values of other groups. For example:

```ldif
dn: cn=ops,ou=groups,dc=example,dc=org
objectClass: top
objectClass: posixGroup
cn: ops
gidNumber: 22000
memberUid: lan
```

Lan can be:

- A **Primary member** of `engineering` because `gidNumber` on the account is `21000`.
- A **Supplementary member** of `ops` because `ops`'s `memberUid` includes `lan`.

Not every group containing Lan in `memberUid` is a primary group. And not every primary membership is listed in `memberUid`.

### 3.2. Why Searching Only memberUid Can Miss Results

Suppose group `engineering` has:

```ldif
cn: engineering
gidNumber: 21000
memberUid: nam
```

Lan can still belong to `engineering` via **primary GID**, even though querying `(memberUid=lan)` **does not match** this entry. An API to "list all of Lan's groups" that only searches `memberUid=lan` will **miss engineering**.

The right approach when a use case requires both primary and supplementary groups:

1. Look up the user with `uid=lan` within the proper account scope.
2. Read the user's `gidNumber` to determine the primary GID.
3. Find the group with the matching `gidNumber` within the managed group scope.
4. Find `posixGroup` entries with `memberUid=lan`.
5. **Merge and deduplicate** by a trusted group identifier; handle duplicate GIDs, multiple domains, and missing data.

Note that this rule applies **when the system uses the POSIX schema/group semantics described above**. Identity-mapping mechanisms in SSSD/NSS, Active Directory, LDAP proxies, or organizational policies may add other rules; never hardcode every directory into a single model.

```mermaid
flowchart TD
    U["User uid=lan"] --> P["posixAccount.gidNumber=21000"]
    U --> S["Find groups with memberUid=lan"]
    P --> PG["Find posixGroup.gidNumber=21000"]
    S --> SG["Supplementary groups: ops, ..."]
    PG --> M["Merge group lists"]
    SG --> M
    M --> V["Check duplicates/missing, return group list"]
```

## 4. memberUid Is Not a DN and Is Not Auto-Maintained by LDAP

Compare the values directly:

```text
POSIX:
    memberUid: lan

DN-based:
    member: uid=lan,ou=people,dc=example,dc=org
```

This very difference determines how you search, modify, and synchronize:

| Scenario | `posixGroup.memberUid` | `groupOfNames.member` |
| --- | --- | --- |
| Member value | Login name such as `lan` | Full DN of the entry |
| Finding groups containing Lan | `(memberUid=lan)` | Filter on Lan's DN |
| Changing Lan's RDN/OU | May not need to edit `memberUid` if `uid` stays unchanged | May require reconciling the referenced DN |
| Changing `uid` from `lan` to `lan.nguyen` | **Must reconcile and update `memberUid`** across relevant groups | Member DN may also change; depends on naming/rename and server |
| Account deleted | `memberUid: lan` can become an **orphaned value** | DN in group may become a dangling reference, depending on server mechanisms |
| Nested group model | No standard nested group semantics from `memberUid` alone | Also requires dedicated schema and policies |

**The LDAP server does not by default verify that `memberUid: lan` has a corresponding `uid=lan` entry.** Even if adding the value succeeds, that does not prove the account exists or points to the right person. Renaming usernames, deleting accounts, and syncing groups require a separate reconciliation workflow; plugins/overlays on certain servers can provide extra handling, but it is not part of the default POSIX schema.

Furthermore, case sensitivity, Unicode handling, allowed characters, and username normalization must follow the **LDAP attribute matching rules, schema, and system policies**. Do not force lowercase or compare strings using SQL rules without verifying how the directory matches `memberUid`.

## 5. Reading posixGroup with a Spring Data LDAP Repository

Assume a Spring Boot application connects to a directory with base DN `dc=example,dc=org`, and groups reside under `ou=groups`.

### 5.1. Endpoint and Base DN Configuration

```yaml
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: uid=group-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

`spring.ldap.urls` is the **LDAP endpoint**, while `spring.ldap.base` is the **shared base of `ContextSource`**. A relative base query `ou=groups` corresponds to the branch `ou=groups,dc=example,dc=org`, not the server hostname. The Bind account should only have read access to required entries/attributes; LDAPS must verify the CA and hostname. If using StartTLS, the upgrade must complete before simple Bind.

### 5.2. Entity for a POSIX Group

```java
import java.util.Set;
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "ou=groups", objectClasses = {"top", "posixGroup"})
public class PosixGroupEntry {
    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String cn;

    @Attribute(name = "gidNumber")
    private String gidNumber;

    @Attribute(name = "memberUid")
    private Set<String> memberUid;

    public PosixGroupEntry() {}

    public Name getDn() { return dn; }
    public String getCn() { return cn; }
    public String getGidNumber() { return gidNumber; }
    public Set<String> getMemberUid() { return memberUid; }
}
```

The example declares `memberUid` as `Set<String>` to reflect the **multi-valued** attribute, and `gidNumber` as `String` to preserve how the LDAP attribute is read before converting to numeric types and validating against policy. With your actual library version and schema, verify ODM mapping behavior, null/empty collection handling, and collection update support. Do not mistake `@Id` for the GID: `@Id Name dn` stores the **entry's DN**, which can change when a group is renamed or moved.

### 5.3. Repository Querying by Group Attributes

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PosixGroupRepository
        extends LdapRepository<PosixGroupEntry> {
    List<PosixGroupEntry> findByCn(String cn);
    List<PosixGroupEntry> findByGidNumber(String gidNumber);
}
```

Repository methods locate mapped entries. Return `List` if uniqueness across the LDAP scope is not guaranteed by the application. The `@Entry(base = "ou=groups")` scope only covers the declared group branch; when a directory has multiple OUs or naming contexts, do not assume a single repository will find everything.

If you need to query by `memberUid`, choose a custom repository implementation or `LdapTemplate` to explicitly control base, scope, filter, result limits, and projection. Do not expose `PosixGroupEntry` or `Name` directly in controllers if the API only needs a group DTO.

## 6. Querying Supplementary Groups by memberUid with LdapTemplate

`LdapTemplate` is convenient when searching a multi-valued attribute by individual value. The LDAP equality filter `(memberUid=lan)` matches groups having **at least one `memberUid` value equal to `lan`** per the server's matching rule.

```java
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.NamingException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public class PosixGroupSearchAdapter {
    private final LdapTemplate ldapTemplate;

    public PosixGroupSearchAdapter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record GroupSummary(String name, String gidNumber) {}

    public List<GroupSummary> supplementaryGroupsOf(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=groups")
            .searchScope(SearchScope.SUBTREE)
            .attributes("cn", "gidNumber")
            .where("objectClass").is("posixGroup")
            .and("memberUid").is(uid);

        return ldapTemplate.search(query,
            (AttributesMapper<GroupSummary>) attrs ->
                new GroupSummary(
                    first(attrs, "cn"),
                    first(attrs, "gidNumber")));
    }

    private static String first(Attributes attrs, String key)
            throws NamingException {
        Attribute attribute = attrs.get(key);
        return attribute == null || attribute.size() == 0
            ? null : String.valueOf(attribute.get());
    }
}
```

The example assumes `ContextSource.base=dc=example,dc=org` and uses relative base `ou=groups`. The query is constructed by the builder using code-controlled attribute names and `uid` values escaped according to LDAP filter rules; never assemble raw filters from user input. `.attributes("cn", "gidNumber")` fetches only the group fields needed for the DTO, **avoiding loading the entire `memberUid` list**, which can be very large.

**Key limitation:** `supplementaryGroupsOf("lan")` only reads groups listing `memberUid=lan`. This method is insufficient to claim "these are all of Lan's groups" because the primary group may not list `memberUid`.

### 6.1. Finding the Primary Group via gidNumber

To find the primary group, first look up account `uid=lan` and read `gidNumber`. Depending on the schema, a user repository can be declared as:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.data.ldap.repository.LdapRepository;
import java.util.List;

@Entry(base = "ou=people",
       objectClasses = {"inetOrgPerson", "posixAccount"})
public class PosixAccountEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "gidNumber")
    private String gidNumber;

    public PosixAccountEntry() {}
    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getGidNumber() { return gidNumber; }
}

interface PosixAccountRepository
        extends LdapRepository<PosixAccountEntry> {
    List<PosixAccountEntry> findByUid(String uid);
}
```

For an account with `gidNumber=21000`, look up the `PosixGroupEntry` with `gidNumber=21000` via `PosixGroupRepository.findByGidNumber("21000")`. If it returns `cn=engineering`, that is the candidate primary group under the chosen POSIX model.

However, in directories spanning multiple tenants/domains or with duplicate GIDs, **multiple entries** may share the same `gidNumber`. In that situation, never silently take the first element: resolve the proper domain/namespace and agreed uniqueness policy. If a user lacks `gidNumber` or `posixAccount`, do not synthesize an assumed primary group either.

### 6.2. Merging Both Membership Types at the Application Layer

A business contract can be defined as follows:

```java
import java.util.List;

public interface PosixMembershipPort {
    MembershipResult findGroupsForUser(String uid);
}

record MembershipResult(
    String uid,
    List<String> primaryGroups,
    List<String> supplementaryGroups
) {}
```

An adapter implementing this contract can:

1. Validate the UID and locate exactly one account within the user scope.
2. Read `gidNumber` and locate the group with the matching GID.
3. Query groups whose `memberUid` matches the UID.
4. Deduplicate by **group DN/trusted identifier**, rather than only by `cn` when multiple OUs exist.
5. Return data distinguishing **primary** from **supplementary**; if the source/search is incomplete, report an error or incomplete status according to policy.

For APIs making access-control decisions, never treat failed queries, results truncated by size limits, or unhandled referrals as "the user belongs to no groups".

## 7. Adding and Removing a Single memberUid Value Without Losing Other Members

If the application is authorized to manage membership, the appropriate operation is typically **LDAP Modify** on an existing `posixGroup` entry. `memberUid` is a multi-valued attribute; do not rebuild the whole Set from a stale snapshot and overwrite it with `REPLACE_ATTRIBUTE` when you only want to add or remove one user.

### 7.1. Adding a Supplementary Member

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

public class PosixGroupMembershipWriter {
    private final LdapTemplate ldapTemplate;

    public PosixGroupMembershipWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // groupRelativeDn is a trusted DN verified by the adapter.
    public void addSupplementaryMember(
            Name groupRelativeDn, String validatedUid) {
        ModificationItem add = new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("memberUid", validatedUid));

        ldapTemplate.modifyAttributes(
            groupRelativeDn, new ModificationItem[]{add});
    }

    public void removeSupplementaryMember(
            Name groupRelativeDn, String validatedUid) {
        ModificationItem remove = new ModificationItem(
            DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("memberUid", validatedUid));

        ldapTemplate.modifyAttributes(
            groupRelativeDn, new ModificationItem[]{remove});
    }
}
```

In this example, `groupRelativeDn` must match the relative scope of `ContextSource` (e.g., `cn=ops,ou=groups` with base `dc=example,dc=org`). **Never accept an arbitrary DN directly from an HTTP client** and pass it straight into `modifyAttributes`. Look up the group's actual DN, verify the group lies in an authorized OU, and confirm the caller has permission to perform the operation.

`ADD_ATTRIBUTE` appends a single value to the multi-valued attribute; `REMOVE_ATTRIBUTE` with a specific value removes only that value per LDAP Modify semantics. If the value already exists when adding, the server may return `attributeOrValueExists` (LDAP code 20); if the value does not exist when removing, it may return `noSuchAttribute` (code 16). Applications must define the desired idempotency behavior and handle conflicts rather than **blindly treating all exceptions as success**.

If you remove the last `memberUid` value, the server may drop the `memberUid` attribute completely. This is generally valid for `posixGroup` because `memberUid` is optional; still, verify the actual directory's schema, ACLs, and policies.

### 7.2. Safeguards Before Modifying

Typical business workflow:

```mermaid
flowchart TD
    A["API request to add/remove memberUid"] --> B["Authentication + Authorization"]
    B --> C["Validate UID, permissions, and group scope"]
    C --> D["Locate exact account and posixGroup"]
    D --> E["Get actual group DN, verify schema"]
    E --> F["LDAP Modify single memberUid value"]
    F --> G{"Operation succeeded?"}
    G -->|Yes| H["Read/reconcile membership, audit"]
    G -->|No| I["Classify error, controlled retry if appropriate"]
```

Details to consider:

- **Account existence:** because `memberUid` is just a string, the server does not necessarily check whether the referenced UID exists. Provisioning applications should verify the target account and namespace to prevent orphaned members.
- **Permissions:** only a service account granted the necessary privileges should Modify `memberUid`; both LDAP ACLs and API-level authorization are mandatory.
- **Consistency:** LDAP Modify on a single entry is processed as a single operation by the server, yet it does not create an ACID transaction spanning multiple groups, accounts, and databases. When updating multiple groups, ensure auditing, retry/idempotency, and reconciliation.
- **Race conditions:** read-then-write is vulnerable to concurrent changes. Modifying **one value** is generally safer than overwriting the entire attribute, yet conflict/retry policies are still required.
- **Source of truth:** if group membership is owned by an IAM or sync system, other applications should not write directly to LDAP, even if they technically have permissions.

### 7.3. Changing UID and Its Impact on Groups

Suppose an account name changes from `lan` to `lan.nguyen` and the user entry is updated/renamed accordingly. POSIX groups may still contain `memberUid: lan`. A UID-change workflow must:

1. Identify all POSIX groups containing `memberUid=lan` across **the entire managed scope**.
2. Decide on the policy for keeping the old alias versus switching to the new UID (mind multi-valued `uid` attributes).
3. Update each group through an approved workflow, checking for conflicts and reconciling afterward.
4. Refresh caches or systems relying on username, including NSS/SSSD configurations and related application permissions.
5. Verify the account's primary GID is **not confused** with `memberUid`-based membership.

**Do not assume `LdapTemplate.rename(...)` on a user will automatically update `memberUid` across all groups.** This is a username string, not a DN backlink tracked by every server on rename.

## 8. memberUid and Group Membership in Spring Security LDAP

Spring Security LDAP supports authentication and mapping groups to application authorities, but requires matching the schema configuration. Many DN-based group examples use the filter:

```text
(uniqueMember={0})
```

Here `{0}` usually represents the user's full DN in `DefaultLdapAuthoritiesPopulator`. For POSIX groups, the filter needs to be based on **username**:

```text
(memberUid={1})
```

In `DefaultLdapAuthoritiesPopulator`'s group search filter mechanism, `{1}` represents the authenticated user's username. Conceptual configuration example:

```java
import org.springframework.ldap.core.ContextSource;
import org.springframework.security.ldap.userdetails.DefaultLdapAuthoritiesPopulator;

public class PosixAuthorityMapping {
    public DefaultLdapAuthoritiesPopulator create(
            ContextSource ldapContextSource) {
        DefaultLdapAuthoritiesPopulator populator =
            new DefaultLdapAuthoritiesPopulator(
                ldapContextSource, "ou=groups");
        populator.setGroupSearchFilter("(memberUid={1})");
        populator.setGroupRoleAttribute("cn");
        return populator;
    }
}
```

This covers only the **group mapping configuration**, not the `SecurityFilterChain` or full LDAP authentication setup. Check your Spring Security version, `ContextSource.base` configuration, and how the populator is wired into the project's authentication provider. Importantly:

- Filtering on **`memberUid`** only finds **listed supplementary memberships**, not automatically the primary group via `posixAccount.gidNumber`.
- Turning `cn=ops` into a role/authority must follow an **explicit allowlist or mapping rule**; an LDAP group does not automatically constitute an application admin role.
- Do not rely on `memberOf` if the server does not provide that mapping for `posixGroup`.
- Never use the presence of `memberUid` to **verify passwords**. Authentication via Bind (or an approved mechanism) and authorization/group lookup are two separate steps.
- If access permissions depend on the primary group, the application must additionally look up `gidNumber` or use an identity system that handles full POSIX semantics; do not assume the populator handles it automatically.

On Linux environments, **NSS/SSSD** can map LDAP groups into OS groups; the output of `id` or `getent group` also depends on identity source configuration, caching, group policies, and update lag. Spring Security LDAP does not automatically inherit NSS's semantics or cache.

## 9. Filter Safety, DN Safety, and Group Identity

### 9.1. Filter Injection

An **unsafe** way to query groups:

```java
String filter = "(memberUid=" + userInput + ")"; // Do not do this
```

Characters such as `*`, `(`, `)`, `\`, and NUL bytes carry special meaning in LDAP filter syntax. Use `LdapQueryBuilder`, `EqualsFilter`, or LDAP API parameter escaping per RFC 4515. Search attributes like `memberUid` must come from constants/allowlists chosen by the application, never directly from user requests.

### 9.2. DN Injection and Scope Confusion

When you need to construct a group DN, use `LdapNameBuilder`:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeGroupDn = LdapNameBuilder.newInstance()
    .add("ou", "groups")
    .add("cn", "ops")
    .build();
// cn=ops,ou=groups (relative to dc=example,dc=org)
```

This example is only valid if the group genuinely has RDN `cn=ops` under `ou=groups`. For existing entries, use **the actual DN retrieved from the directory** rather than guessing the DN from `cn`. Never let callers supply arbitrary base DNs, OUs, or hosts when modifying groups. DN escaping (RFC 4514) is separate from filter escaping (RFC 4515).

### 9.3. Integrity and Least Privilege

Core principles:

1. **Verified LDAPS or StartTLS:** require TLS for simple Bind and Modify; validate the CA and hostname, and never fall back to unencrypted connections.
2. **Separate read/write accounts:** accounts that only read groups must not have permission to modify `memberUid`; membership management accounts should only modify approved OUs and attributes.
3. **Choose the right management domain:** `uid=lan` can collide across multiple domains. Business contracts must constrain the namespace before modifying membership.
4. **Audit:** log group membership add/remove events using controlled business IDs without logging passwords or full personal attributes.
5. **Do not guess permissions:** an LDAP group name or gidNumber does not automatically grant an API permission; mapping to roles must be explicitly controlled.

## 10. Querying with ldapsearch and POSIX Tools

Examples with OpenLDAP `ldapsearch` against an LDAPS endpoint:

### 10.1. Reading a Group and Its memberUid Values

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=group-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" -s sub \
  "(&(objectClass=posixGroup)(cn=engineering))" \
  dn cn gidNumber memberUid
```

If the server returns:

```ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
cn: engineering
gidNumber: 21000
memberUid: lan
memberUid: nam
```

then `memberUid` holds two separate values, **not** Lan/Nam's DNs. If the group has no `memberUid`, the command may print no lines for that attribute; do not conclude the group does not exist.

### 10.2. Finding All Listed Supplementary Groups for a User

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=group-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" -s sub \
  "(&(objectClass=posixGroup)(memberUid=lan))" \
  dn cn gidNumber
```

This is conceptually equivalent to the `LdapTemplate` query in section 6. Results also depend on ACLs, base scope, and whether the directory completed the search. No matching results does not prove Lan has no **primary group**.

### 10.3. Finding the Primary Group via gidNumber

First read the account:

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=group-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=posixAccount)(uid=lan))" \
  dn uid uidNumber gidNumber
```

Assuming the result returns `gidNumber: 21000`, query the group:

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=group-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" -s sub \
  "(&(objectClass=posixGroup)(gidNumber=21000))" \
  dn cn gidNumber
```

Both commands must run within **the same identity namespace and account/group policy** for the link to be valid. If multiple groups share the same GID or a group resides in another naming context, handle it explicitly.

### 10.4. Why getent and id May Differ from Direct Queries

On Linux configured with NSS/SSSD using the corresponding LDAP source:

```bash
getent group engineering
id lan
```

`getent group` typically returns group info from the NSS source, including group name/GID and represented supplementary members; **it is not guaranteed to list all primary group members**. `id lan` can aggregate primary and supplementary groups per NSS logic. Output is also affected by caching, domain configuration, mappings, and service versions. Therefore, when debugging differences between Linux and Spring LDAP, compare the LDAP source, search scope, attribute matching, NSS/SSSD configuration, and cache refresh timing.

## 11. Error Scenarios to Distinguish

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Searching `memberUid=lan` misses primary group | Account has `gidNumber` pointing to the group, but the group does not list `lan` | Look up `posixAccount.gidNumber`, then search `posixGroup.gidNumber` |
| Group has `memberUid` but app cannot find the user | Value is just a username with no entry referential guarantee; user is in another OU or deleted | Check namespace, UID, search base, ACLs, and sync state |
| `findByCn` returns multiple entries | Group name collides across OUs/domains | Constrain scope and handle non-unique data |
| Two groups share the same `gidNumber` | Uncontrolled GID assignment policy | Reconcile namespace; do not silently pick the first group |
| Add `memberUid` fails with LDAP code 20 | Value already exists per server matching rules | Implement idempotency or re-read before concluding |
| Remove `memberUid` fails with LDAP code 16 | Value to remove does not exist | Decide whether repeated removal is no-op or conflict; reconcile |
| LDAP code 50 on Modify | Bind account lacks permissions | Check ACLs and service account; do not switch to a broad admin account |
| LDAP code 65 on Add group | Required objectClass/attribute violates schema | Check `posixGroup`, `cn`, `gidNumber`, and actual schema |
| UID changed but group still holds old name | `memberUid` does not auto-update on user rename | Audit groups and run migration/reconciliation |
| Slow group search | Many groups, unindexed filter, overly broad scope | Narrow OU, index `memberUid`/`gidNumber` on the directory, and bound searches |
| Linux `id` differs from Spring LDAP | NSS/SSSD uses caches, primary GID, another source, or mapping policies | Compare primary/supplementary groups, caches, and LDAP source |
| Group or user lacks `memberOf` | POSIX `memberUid` does not require this backlink | Query `memberUid` properly instead of assuming server `memberOf` support |
| Filtering by `memberUid` returns partial results | Referrals, size/time limits, or ACLs | Never claim the group list is complete |

LDAP result code **0** with an empty Search result differs from code **32** when the base DN does not exist, and differs from network/TLS errors with no response. For security-sensitive operations related to authorization, preserve this distinction in adapters and services.

## 12. Testing with a Directory and Group Permissions

To verify POSIX semantics, set up a test directory containing:

```text
ou=people:
  uid=lan  (uidNumber=11001, gidNumber=21000)
  uid=nam  (uidNumber=11002, gidNumber=23000)
  uid=binh (uidNumber=11003, gidNumber=21000)

ou=groups:
  cn=engineering (gidNumber=21000, memberUid=nam)
  cn=ops         (gidNumber=22000, memberUid=lan, memberUid=nam)
  cn=hr          (gidNumber=23000, no memberUid)
```

This dataset intentionally highlights:

- **Lan** has primary group `engineering` even without being listed in its `memberUid`; Lan is a supplementary member of `ops`.
- **Nam** has primary group `hr` (which has no `memberUid`), while also being a supplementary member of `engineering` and `ops`.
- **Binh** has primary group `engineering` despite not appearing in `memberUid` of any group.

| Test case | Action | Expected verification |
| --- | --- | --- |
| Read `posixGroup` | Repository `findByCn("ops")` | `cn`, `gidNumber`, and `memberUid` Set map accurately |
| Find Lan's supplementary groups | Query `(memberUid=lan)` | Returns `ops`; does not include `engineering` via `memberUid` |
| Find Lan's primary group | Read `gidNumber=21000` and find group with that GID | Returns `engineering` despite missing `memberUid: lan` |
| Find all of Nam's groups | Merge `gidNumber` and `memberUid` | Returns `hr`, `engineering`, and `ops`, distinguishing roles |
| Add member | LDAP Modify ADD `memberUid: binh` to `ops` | Adds only Binh without losing Lan or Nam |
| Remove member | LDAP Modify REMOVE `memberUid: nam` | Removes only Nam from `ops`; Nam's primary group stays unchanged |
| Add a second time | Add duplicate `memberUid` | Handle server error/status per idempotency contract |
| Change username | Update `uid=lan` per approved workflow | Groups holding old username are reconciled; no auto-fix assumed |
| Orphaned reference | `memberUid: ghost` with no account | App detects/flags it; does not treat it as an existing account |
| Duplicate GID | Add another group with `gidNumber=21000` in test if server allows | Service does not silently pick the first group |
| Missing Modify permissions | Bind with a read-only account | Server rejects; app does not bypass permissions |
| Filter injection | UID containing schema-allowed special characters | Builder escapes properly; query does not expand unexpectedly |
| Search limit/referral | Shrink sizeLimit or add another naming context | Does not mark COMPLETE when results are incomplete |
| Untrusted TLS | Misconfigure CA/hostname | Connection fails securely without downgrading |

**Unit tests** are well suited for testing primary/supplementary group merging, permission checks, and conflict-resolution logic. **Integration tests** against an LDAP server are needed to verify filters, base DNs, schema, multi-valued attributes, ACLs, Modify operations, and real matching rules. A mocked `LdapRepository` returning a hardcoded List is insufficient to conclude POSIX membership works end-to-end.

### 12.1. Result Contracts Must State Completeness Guarantees

A service managing only `ou=groups` for a single domain can return "user's groups **within this domain**". If the system has multiple OUs or multiple servers, clearly define:

1. Mandatory account and group search scope.
2. Rules linking primary GID and supplementary lists.
3. Handling for duplicate UIDs/GIDs and missing accounts.
4. Semantics when LDAP Search returns empty, times out, lacks permissions, or encounters unhandled referrals.
5. Whether partial results are allowed or authorization/sync decisions must fail closed when verification is incomplete.

Never rely on a successfully returned `List<Group>` if lower layers swallowed `PartialResultException` or ignored size/time limits; that can lead to granting or revoking permissions incorrectly.

## 13. Self-Check Questions

1. **Does `memberUid` store a DN or a username?** Under the RFC 2307 `posixGroup` model, it stores a **username**, such as `lan`, not `uid=lan,ou=people,...`.
2. **Do `posixGroup`'s `gidNumber` and a user's `uidNumber` mean the same thing?** No. GID identifies a group; numeric UID identifies a user.
3. **Can a user have a primary group without appearing in that group's `memberUid`?** Yes. Primary membership is typically determined via `posixAccount.gidNumber`.
4. **Is `(memberUid=lan)` sufficient to find all of Lan's groups?** No, if primary groups must be included. You must also look up `gidNumber` on the account and group.
5. **Why doesn't `memberUid` update automatically when a user is renamed from `lan` to `lan.nguyen`?** Because the value is simply a username string, not a DN backlink automatically updated by the server.
6. **Should you `REPLACE_ATTRIBUTE` on the entire `memberUid` to add one person?** Usually no. Use Modify ADD/REMOVE on a single value to avoid losing other members, alongside concurrent update handling.
7. **Is `memberOf` required on every `posixAccount`?** No. It depends on schema, plugins, and the directory; query `memberUid`/`gidNumber` according to your system.
8. **Why check both ACLs and application permissions?** LDAP ACLs control operations on the directory; application authorization decides who can invoke the use case; the two layers complement each other.
9. **Is GID always unique because the LDAP schema guarantees it?** Never assume so. You need a namespace uniqueness policy and real data checks.
10. **Must every supplementary member have a DN entry in a POSIX group?** No. `memberUid` holds login name strings; account existence and identity must be verified separately.

**Key takeaway:** **`posixGroup`** is the POSIX group model with `cn`, `gidNumber`, and multi-valued `memberUid`. **`memberUid` points via username, not DN**; the **primary group** is based on `posixAccount.gidNumber` and may not appear in `memberUid`. When using Spring Data LDAP/Spring LDAP, map collections strictly to the schema, query `memberUid` with safe filters, correlate GIDs within the right namespace, perform controlled single-value updates, and thoroughly test both primary and supplementary groups before using membership for access-control decisions.
