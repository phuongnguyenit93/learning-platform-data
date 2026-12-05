# Looking Up a User's Direct Groups

## Learning Objectives

After this lesson, you will be able to:

1. Explain what **direct group membership** is and distinguish it from **indirect membership via nested groups (nested/transitive membership)**.
2. Recognize how common schemas store membership relationships: `groupOfNames.member`, `groupOfUniqueNames.uniqueMember`, `posixGroup.memberUid`, and `memberOf` in certain directories.
3. Build LDAP filters to find groups containing **a user's full DN** in the `member` attribute using `LdapTemplate` and `LdapQueryBuilder`.
4. Determine the correct **base DN**, search scope, user DN, LDAP attribute names, and read permissions, avoiding confusing `uid` with DN.
5. Connect group lookup results with Spring Data LDAP entities and mapping groups to authorities in Spring Security.
6. Test valid results, users with no groups, nested groups, DN changes, ACLs, filters with special characters, and Active Directory caveats.

This lesson belongs to the **Users and Groups** chapter of the `SPRING_DATA_LDAP` module. The module focuses on accessing LDAP via repositories and mapping hierarchical entries to Java objects; looking up groups requires understanding DNs, `objectClass`, schemas, `LdapTemplate`, safe filters, read permissions, TLS connections, and testing against a real directory.

## 1. What Does Direct Group Mean?

In an LDAP directory, a group can be an **entry** containing a list of objects considered members. With the standard `groupOfNames` schema, this list resides in the multi-valued `member` attribute; each value is typically **the DN of a user entry or another group**.

Suppose:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=an.nguyen
│   └── uid=lan.tran
└── ou=groups
    ├── cn=developers
    ├── cn=managers
    └── cn=all-staff
```

Membership relationships:

```mermaid
flowchart LR
    A["User An"] -->|direct member| B["developers"]
    C["User Lan"] -->|direct member| B
    C -->|direct member| D["managers"]
    B -->|group as member| E["all-staff"]
```

Based on the data above:

- **An** is a direct member of `developers`.
- **Lan** is a direct member of both `developers` and `managers`.
- **An** can be considered an **indirect** member of `all-staff` because `developers` is in `all-staff`, **if** the system applies nested group rules.
- A **direct group** query does not automatically traverse `developers → all-staff`.

**Core point:** "Direct" is an explicitly stored relationship between a **user entry** and a **group entry**, not every group a user might receive permissions from after nested expansion.

### 1.1. Example LDAP Data

Users:

```ldif
dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen

dn: uid=lan.tran,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan.tran
cn: Lan Tran
sn: Tran
```

Groups:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an.nguyen,ou=people,dc=example,dc=org
member: uid=lan.tran,ou=people,dc=example,dc=org

dn: cn=managers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: managers
member: uid=lan.tran,ou=people,dc=example,dc=org

dn: cn=all-staff,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: all-staff
member: cn=developers,ou=groups,dc=example,dc=org
```

Under **RFC 4519**, `groupOfNames` requires the two attributes `cn` and `member`. Thus `member` is **multi-valued**; each `member: ...` line in LDIF is one value, not a child entry. `objectClass` and value requirements are validated by the LDAP schema upon data import.

When querying An's direct groups, the expected result is `developers`; **`all-staff` is not** in the direct result because the `all-staff` entry holds the DN of the `developers` group, not An's DN.

## 2. Looking Up Groups by DN or by Username?

Distinguish three key pieces of data:

| Data | Example | Role |
| --- | --- | --- |
| Username/login ID | `an.nguyen` | Value entered into the application; usually stored in the LDAP `uid` attribute |
| User full DN | `uid=an.nguyen,ou=people,dc=example,dc=org` | Name pinpointing the user entry in the DIT |
| Group full DN | `cn=developers,ou=groups,dc=example,dc=org` | Name pinpointing the group entry |

With `groupOfNames`, a `member` value is a **full DN**. Therefore, the search condition:

```text
(member=uid=an.nguyen,ou=people,dc=example,dc=org)
```

differs from:

```text
(member=an.nguyen)
```

The second condition searches for a member value equal to the string `an.nguyen`, not a user DN; it will generally **not match** the schema/groups in this example.

### 2.1. LDAP Filter to Find Direct Groups

To restrict results to groups following the `groupOfNames` schema:

```text
(&(objectClass=groupOfNames)(member=uid=an.nguyen,ou=people,dc=example,dc=org))
```

Reading the filter from the inside out:

1. `(objectClass=groupOfNames)`: consider only entries of this group object class.
2. `(member=...)`: require An's DN value to appear in the group's `member` attribute.
3. `&`: both conditions must hold true.

This is an **illustrative filter** with a simple DN; when integrating real data in code, use a filter-building API with escaping rather than direct string concatenation.

### 2.2. Do Not Guess a User DN from Username When RDN Rules Are Not Fixed

A user can have:

```ldif
dn: cn=An Nguyen,ou=engineering,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen
```

If you guess the DN as `uid=an.nguyen,ou=people,dc=example,dc=org`, you can look up the wrong groups. In real systems:

- If **the DN rule is guaranteed**: you may construct the DN using a verified template/builder.
- If users span multiple OUs or use RDNs other than `uid`: **search for the entry first by its login attribute**, then use the **actual returned DN**.
- If Spring Security LDAP is already used for authentication: the auth flow may already provide the user's DN; consider using that identity per the API contract rather than relying on client-supplied strings.

Because DNs can change when entries are renamed or moved, DN-keyed caches also need an invalidation policy and group checks after changes.

## 3. Common Approach: Searching Groups from the Group Entry Side

The `groupOfNames` model stores relationships on the **group entry**:

```text
Group entry: cn=developers,ou=groups,...
    member = uid=an.nguyen,ou=people,...
    member = uid=lan.tran,ou=people,...
```

To find all direct groups of An, the application **searches within the groups branch** filtering where `member` equals the **full user DN**.

This differs from:

1. Reading all group entries.
2. Pulling thousands of `member` values into the JVM.
3. Iterating over every list in Java to look for the user DN.

The second approach wastes bandwidth and depends on permission to read entire member lists; the first lets the LDAP server **filter groups before returning results**, which is far cleaner when schema, indexes, and server capabilities allow it.

### 3.1. Search Base and Search Scope

Suppose `LdapContextSource` has base:

```text
dc=example,dc=org
```

And the group is at:

```text
cn=developers,ou=groups,dc=example,dc=org
```

In `LdapQueryBuilder`, specify:

```java
query().base("ou=groups")
```

to search under `ou=groups,dc=example,dc=org` **relative to the ContextSource base**.

If groups live in child OUs such as `ou=engineering,ou=groups`, choose the appropriate search scope:

| Scope | Meaning when base is `ou=groups` |
| --- | --- |
| `OBJECT` | Only the `ou=groups` entry itself |
| `ONELEVEL` | Direct child entries, such as `cn=developers,ou=groups` |
| `SUBTREE` | Base and all entries below it, including child OUs |

Avoid widening scope to the entire directory when business logic only needs a specific group branch. Server ACLs and query indexes can affect both completeness and performance.

## 4. Java Example: LdapTemplate Looking Up Direct Groups

This example uses **Spring LDAP**, Java 17+, and an `LdapTemplate` configured with a secure connection. The method accepts a **full DN resolved from a trusted source**, not a raw DN from an unauthenticated query parameter.

```java
import java.util.List;
import javax.naming.Name;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class DirectGroupLookup {

    private final LdapTemplate ldapTemplate;

    public DirectGroupLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findDirectGroupNames(Name userFullDn) {
        if (userFullDn == null || userFullDn.size() == 0) {
            throw new IllegalArgumentException(
                "Full user DN is required"
            );
        }

        LdapQuery groupsForUser = query()
            .base("ou=groups")
            .searchScope(SearchScope.SUBTREE)
            .attributes("cn")
            .where("objectClass").is("groupOfNames")
            .and("member").is(userFullDn.toString());

        List<String> names = ldapTemplate.search(
            groupsForUser,
            (AttributesMapper<String>) attributes ->
                (String) attributes.get("cn").get()
        );

        return names.stream().distinct().sorted().toList();
    }
}
```

An illustrative call:

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

Name userFullDn = new LdapName(
    "uid=an.nguyen,ou=people,dc=example,dc=org"
);

List<String> directGroups =
    directGroupLookup.findDirectGroupNames(userFullDn);

// For the fixture in section 1, expected result: ["developers"].
```

`new LdapName(...)` can throw `InvalidNameException`, so production code must catch or declare the checked exception. `directGroupLookup` is an injected/initialized instance; the snippet illustrates usage, not a standalone program.

### 4.1. How Each Line Works

- `base("ou=groups")`: specifies the group search region; does not search `ou=people`.
- `searchScope(SearchScope.SUBTREE)`: includes groups in child OUs.
- `attributes("cn")`: fetches only `cn` for display, reducing returned payload.
- `where("objectClass").is("groupOfNames")`: restricts by group schema.
- `and("member").is(userFullDn.toString())`: matches membership by **full user DN**. `LdapQueryBuilder` handles filter value escaping; the server applies the DN attribute's matching rule.
- `AttributesMapper`: reads `cn` from each group entry and builds the result list.
- `distinct().sorted()`: ensures returned names are deduplicated and deterministically ordered for display/testing. **Do not use this `cn` list as a unique security key** if groups in different OUs can share the same `cn`.

If `cn` is missing or hidden due to ACLs, the mapper may throw an exception. Treat this signal according to the application contract rather than assuming "user belongs to no groups".

### 4.2. Why Not Concatenate LDAP Filters Manually?

Never write:

```java
String filter = "(member=" + userFullDn + ")";
```

A full DN is an LDAP name structure and can contain characters that need escaping in **filter syntax**. **DN escaping** (RFC 4514) and **filter escaping** (RFC 4515) are two separate rule sets; formatting a valid DN string does not automatically make it a safe assertion value when concatenated raw into a filter.

Use a builder as in section 4 so the framework encodes the value. Never use a client-supplied DN to decide whose groups a user can access; derive identity from the authenticated session or a trusted lookup with permission and scope checks.

### 4.3. Returning Group DNs When a More Stable Identifier Is Needed

`cn` is a display name or group name within one scope; two entries in different OUs can share the same `cn`. If the application needs to identify the exact **group entry**, use `ContextMapper` / `DirContextOperations` to obtain each result's DN and normalize relative/full DNs per the `ContextSource` contract.

Example DTO design at the application layer:

```java
import javax.naming.Name;

public record DirectoryGroup(Name dn, String commonName) {}
```

To keep semantics accurate in production code, verify which base the mapper's `getDn()` is relative to and standardize the DN format used across the application. A DN can still change if a group is moved; if an immutable key is required, use a durable ID genuinely supported by the directory.

## 5. Spring Data LDAP Repositories and Group Mapping

A group entry can still be mapped to a Java object using ODM:

```java
import java.util.Set;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=groups",
    objectClasses = {"top", "groupOfNames"}
)
public class GroupEntry {

    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "member")
    private Set<String> memberDns;

    public GroupEntry() {}

    public Name getDn() { return dn; }
    public String getCommonName() { return commonName; }
    public Set<String> getMemberDns() { return memberDns; }
}
```

Explanation:

- `@Id Name dn` is the DN of the **group entry**, not a numeric ID or `cn` string.
- `@Attribute(name = "cn")` maps the group name.
- `@Attribute(name = "member")` maps the **multi-valued attribute** holding DNs. The example uses `Set<String>` for educational clarity; specific type/collection conversions should be verified against your ODM version.
- `@Entry(base="ou=groups")` scopes group searches relative to `ContextSource`; it does not automatically create OUs or groups on the server.
- If a group uses `groupOfUniqueNames` or `posixGroup`, map the entity to that schema rather than changing only the attribute name while keeping `member` assumptions.

Minimal repository:

```java
import org.springframework.data.ldap.repository.LdapRepository;

public interface GroupRepository extends LdapRepository<GroupEntry> {
}
```

**Note:** Having an entity and repository **does not mean** every Spring Data JPA collection query keyword is identically supported by Spring Data LDAP. For direct group lookup based on `member=<DN>`, `LdapTemplate` and `LdapQueryBuilder` express scope and filters clearly.

If using `@Query` on a repository, the filter string must use the **LDAP attribute name `member`**, not the Java property name `memberDns`; also verify parameter binding and escaping behavior in your Spring Data LDAP version.

## 6. Not Every LDAP Group Stores Members as DNs

Before writing code, inspect the real directory's schema. The attribute names in the table below **cannot be interchanged arbitrarily**:

| Group type | Membership attribute | Member value | Typical filter |
| --- | --- | --- | --- |
| `groupOfNames` | `member` | Full DN of user or group | `(member=<full-user-DN>)` |
| `groupOfUniqueNames` | `uniqueMember` | DN, optionally with standard-syntax UID component | `(uniqueMember=<matching-value>)` |
| `posixGroup` (RFC 2307) | `memberUid` | Username/UID string, not a DN | `(memberUid=an.nguyen)` |
| Certain LDAP/AD with backlinks | `memberOf` on user | Direct group DNs | Read user attribute if the server actually provides it |

### 6.1. `groupOfUniqueNames` and `uniqueMember`

Example:

```ldif
dn: cn=security-review,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: security-review
uniqueMember: uid=an.nguyen,ou=people,dc=example,dc=org
```

This is still a model storing members by entry name, except the attribute is `uniqueMember`, not `member`. Under RFC 4519, `groupOfUniqueNames` requires `cn` and `uniqueMember`.

If the server uses this group type, update both the object class condition and attribute query:

```java
LdapQuery groupQuery = query()
    .base("ou=groups")
    .where("objectClass").is("groupOfUniqueNames")
    .and("uniqueMember").is(userFullDn.toString());
```

Note that `uniqueMember` syntax may include an optional UID identifier part. Querying strictly by DN as above works for fixtures with plain DN values, but **should not be assumed to match values carrying a UID suffix** on every directory; verify matching rules and real data.

### 6.2. `posixGroup` and `memberUid`

An RFC 2307 directory can store POSIX-style groups:

```ldif
dn: cn=unix-ops,ou=groups,dc=example,dc=org
objectClass: top
objectClass: posixGroup
cn: unix-ops
gidNumber: 2201
memberUid: an.nguyen
memberUid: lan.tran
```

Here **`memberUid` holds usernames**, not user DNs. A matching query:

```java
LdapQuery posixQuery = query()
    .base("ou=groups")
    .where("objectClass").is("posixGroup")
    .and("memberUid").is(loginId);
```

Do not replace `loginId` with `userFullDn.toString()` in a `memberUid` filter. In Unix environments, primary group membership can also come from the user account's `gidNumber` and need not be listed in `memberUid`. Thus, "full group membership" differs from the list of groups whose `memberUid` matches the username.

### 6.3. `memberOf`: Reading from the User Side, Not a Universal Standard

Some LDAP servers or plugins expose the `memberOf` attribute on user entries. For example:

```ldif
dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen
memberOf: cn=developers,ou=groups,dc=example,dc=org
```

The `memberOf` line above only illustrates **data returned when a server provides that feature**, not a standard LDIF entry importable into any server. In many directories, `memberOf` is **derived or maintained by an overlay/backlink**, not a field clients should write directly.

When using Active Directory, keep in mind:

- `memberOf` generally lists **direct groups**, not automatically every parent group through nesting.
- The user's **primary group**, indicated via `primaryGroupID`, is not included in ordinary `memberOf`.
- Results also depend on domain controller/global catalog, group scope, and read permissions.
- `memberOf` behavior on OpenLDAP may require enabling and properly configuring an overlay.

Therefore, you cannot equate "no `memberOf`" with "no groups"; account for server type, schema, read permissions, and group organization.

## 7. Direct Groups Are Not Nested Groups

Consider these groups:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an.nguyen,ou=people,dc=example,dc=org

dn: cn=all-staff,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: all-staff
member: cn=developers,ou=groups,dc=example,dc=org
```

For user An:

| Question | Result |
| --- | --- |
| Groups with `member=An's DN`? | `developers` |
| Groups with `member=developers' DN`? | `all-staff` |
| An's direct groups? | `developers` |
| An's indirect groups through one nesting level? | `all-staff` |

`DirectGroupLookup` does **not** expand nesting; it runs a single search for `member=userFullDn`. Depending on the application, nested membership can be a separate requirement calling for iterative parent-group lookups with cycle detection, depth bounds, timeouts, and ACL awareness.

### 7.1. Why Not Use Unbounded Recursion?

If you expand group nesting in application code, cycles can occur:

```text
group-A -> member group-B
group-B -> member group-C
group-C -> member group-A
```

An algorithm without a `visitedGroupDns` set and a depth limit can loop forever. Even though the LDAP schema permits such data relationships, application authorization must use an explicit algorithm with timeouts and clear error policies.

Some directories like Active Directory provide proprietary recursive membership/filter mechanisms; do not treat those as **portable LDAP features** available on every server. This lesson focuses on **direct groups**.

## 8. Using LDAP Groups with Spring Security

Applications often look up groups to **assign authorities/roles** after a user authenticates.

Spring Security LDAP provides `LdapAuthoritiesPopulator` and its implementation `DefaultLdapAuthoritiesPopulator`. This class can search groups by the user's DN and map the group name attribute into an authority.

Example for `groupOfNames.member`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.ldap.userdetails.DefaultLdapAuthoritiesPopulator;
import org.springframework.security.ldap.userdetails.LdapAuthoritiesPopulator;

@Configuration
public class LdapGroupAuthorityConfig {

    @Bean
    LdapAuthoritiesPopulator ldapAuthorities(
            BaseLdapPathContextSource contextSource) {

        DefaultLdapAuthoritiesPopulator populator =
            new DefaultLdapAuthoritiesPopulator(
                contextSource, "ou=groups"
            );

        populator.setGroupSearchFilter("(member={0})");
        populator.setGroupRoleAttribute("cn");
        populator.setSearchSubtree(true);
        populator.setRolePrefix("ROLE_");

        return populator;
    }
}
```

Meaning:

- `groupSearchBase = "ou=groups"`: searches groups in the groups branch relative to `ContextSource`'s base DN.
- `groupSearchFilter("(member={0})")`: `{0}` is the **user's full DN** under the populator's contract; `{1}`, if used, is the username.
- `setGroupRoleAttribute("cn")`: extracts group names from the `cn` attribute.
- `setSearchSubtree(true)`: includes groups in child OUs; do not assume the populator uses subtree search in every setup.
- `setRolePrefix("ROLE_")`: one example of prefixing roles. Upper-casing/case-conversion rules may also apply in configuration.

To use this in HTTP authentication, you must also **wire the populator into the LDAP authentication manager/provider**; defining this bean alone does not ensure all endpoints consume LDAP authorities. Verify with your project's Spring Security version.

**Security note:** `cn=administrators` does not automatically grant admin privileges in the application. Only groups explicitly mapped to valid authorities by business policy should receive elevated permissions. Protect group membership modification rights, distinguish security groups from distribution groups in Active Directory, and enforce permissions at the web layer.

## 9. ACLs, Safe Filters, and Query Limits

### 9.1. Read Permissions Determine Visible Results

To search groups by `member`, the bind account needs search permissions on group entries and the relevant attributes. A directory might:

- Deny the reader access to the groups OU.
- Allow reading `cn` while disallowing filtering on `member`.
- Expose only a subset of groups based on ACLs.
- Hide certain `memberOf` backlinks.

Thus, an empty `List.of()` can mean **no matching groups within the observable scope**, not necessarily that the user belongs to no groups across the entire directory.

When groups drive authorization, a **fail-closed** policy is usually appropriate if the directory fails, lacks permissions, or returns untrusted results; never grant a privileged default role to "compensate" for a failed lookup.

### 9.2. DN Escaping Differs from LDAP Filter Escaping

Suppose a username is `an,qa`. Use `LdapNameBuilder.add("uid", loginId)` to build a syntactically valid RDN containing a comma; then, when placing that DN into a **search filter**, let `LdapQueryBuilder.where("member").is(fullDn.toString())` perform **filter escaping**.

Never use a single manual string-escaping function for both DNs and LDAP filters. The two syntaxes are standardized separately in **RFC 4514** and **RFC 4515**.

Never accept an arbitrary `userFullDn` from a client to look up someone else's groups on an unauthorized API; callers can guess DNs. Obtain the identity from the authenticated session or perform an authorized, scoped lookup.

### 9.3. Performance with Large Groups

Factors affecting latency:

- Overly broad search base or scope.
- `member` or `uniqueMember` attributes not indexed to optimize the server's filter evaluation.
- Many groups matching one user, or groups scattered across multiple naming contexts.
- Server-enforced time/size/partial-result limits.
- Network, TLS, bind account, connection pooling, and mapping overhead.
- Groups using dynamic membership or virtual attributes rather than static stored lists.

When many groups are returned, consider controlled limits or LDAP server-side paging; **never silently truncate results** and treat an incomplete list as complete for authorization decisions. If caching membership, define appropriate TTL/invalidation rules when group members change or user DNs are renamed/moved.

## 10. Testing Direct Group Lookups

Use a dedicated test LDAP server/container, create `ou=people`, `ou=groups`, the entries from section 1, and a bind account with appropriate read permissions.

### 10.1. Independent Verification with ldapsearch

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=ldap-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" \
  "(&(objectClass=groupOfNames)(member=uid=an.nguyen,ou=people,dc=example,dc=org))" \
  dn cn member
```

With the section 1 fixture, only group `cn=developers` is expected. `-W` prompts interactively for the password; never pass passwords in CLI arguments or shell history. The endpoint and account above are illustrative placeholders, not real deployment details.

To observe safe filtering with special characters, create a test entry with an appropriate RDN and run it through the application's builder API. Avoid hand-assembling raw filters in production code.

### 10.2. Integration Test Matrix

| Scenario | Expected result |
| --- | --- |
| User An in `developers` | Returns only `developers` on direct search |
| User Lan in `developers` and `managers` | Returns both groups, in a deterministic order if sorted by the app |
| `all-staff` contains only `developers`' DN | Does not treat `all-staff` as a direct group of An |
| User belongs to no groups | Empty list within the allowed scope and ACLs |
| User has `cn=...` RDN while keeping the same `uid` | Querying by **actual DN** still matches `member` |
| LDAP group uses `uniqueMember` | Querying `member` misses it; must match schema |
| LDAP group uses `posixGroup.memberUid` | Query by username, not user DN |
| Search base narrowed to `ou=departments,ou=groups` | Does not return groups outside that branch |
| Bind account cannot search `member` | Must distinguish insufficient permissions from no groups if signaled |
| User DN is renamed/moved | Verify referential integrity and update DN-valued group references |
| AD user has primary group | `memberOf` may omit the primary group; test this edge case |
| Input contains commas, asterisks, or parentheses | Filter builder escapes properly, preventing LDAP injection |
| Server timeout/size limit | Never return a truncated list as complete for sensitive decisions |

### 10.3. JUnit 5 for Application Logic

You can mock a dependency such as `GroupDirectory` to test **business rules** (for instance, granting `ROLE_REPORT_READ` only when a group is in an allowlist). However, mocks do not test LDAP filters or schemas.

Example interface at the service boundary:

```java
import java.util.Set;
import javax.naming.Name;

public interface GroupDirectory {
    Set<String> findDirectGroupNames(Name userFullDn);
}
```

For unit tests, this dependency can be stubbed to return `Set.of("developers")` or `Set.of()`. Meanwhile, LDAP integration tests must verify `member`, DNs, ACLs, search bases, and parsing against a real directory.

**Never use arbitrary client-supplied group names as roles**. Role mapping must be governed by the application's server-side policy and tested against renamed, deleted, or out-of-scope groups.

## 11. Common Mistakes

| Symptom | Likely cause | What to check |
| --- | --- | --- |
| Filter `(member=an.nguyen)` finds no groups | `member` expects a DN, not a username | Supply the accurate full user DN |
| User lookup succeeds but group lookup returns empty | Group outside search base, wrong objectClass, or ACLs | Verify OU, scope, schema, and reader permissions |
| Returns `all-staff` as An's direct group | Expanded nested groups unexpectedly | Distinguish direct vs. indirect membership |
| Querying `groupOfUniqueNames` with `member` | Wrong membership attribute name | Use `uniqueMember` per schema |
| Querying `posixGroup` with a full DN | `memberUid` is a username string | Use the normalized `uid`/login ID |
| Using `memberOf` misses primary group in AD | `primaryGroupID` behavior | Handle primary group per AD policy |
| Group DN changed, role disappears | Cache/`member` holds stale DN; server did not auto-update references | Verify referential integrity and caches |
| Found two groups with identical `cn` | Treating `cn` as a global ID | Distinguish by group DN or a guaranteed stable key |
| Raw filter breaks on special characters in DN | Mixing DN escaping and filter escaping | Use `LdapNameBuilder` + `LdapQueryBuilder` |
| Only partial groups returned | ACLs, referrals, page/size limits, directory topology | Check server logs and search responses |
| No groups found yet API grants admin role | Failing open on query errors | Fail closed / quarantine when authorization data is unreliable |

## 12. Hands-on Practice

Assume `ContextSource` has base `dc=example,dc=org`. The directory contains:

```text
user:  uid=mai,ou=people,dc=example,dc=org

group: cn=team-a,ou=groups,dc=example,dc=org
       member: uid=mai,ou=people,dc=example,dc=org

group: cn=team-b,ou=groups,dc=example,dc=org
       member: cn=team-a,ou=groups,dc=example,dc=org

group: cn=unix-tools,ou=groups,dc=example,dc=org
       objectClass: posixGroup
       memberUid: mai
```

**Question A.** If you look up only `groupOfNames` direct groups by `member`, which group is returned for Mai?

**Question B.** Is `team-b` a direct group of Mai? What extra step is needed to count it as an indirect permission?

**Question C.** To find `unix-tools`, should you query `member` with a DN or `memberUid` with a username?

**Question D.** Why should code not always construct `uid=<username>,ou=people` if a user's RDN might be `cn=...`?

**Question E.** If an application uses Spring Security's `DefaultLdapAuthoritiesPopulator`, what data does `{0}` represent in `(member={0})`?

**Question F.** An LDAP search returns no groups due to an ACL error. Should you conclude the user definitely belongs to no groups and automatically update roles?

### Suggested Answers

- **A:** `team-a`, because this group directly stores **Mai's DN** in `member`.
- **B:** No; `team-b` stores `team-a`'s DN. If business rules allow nested groups, a separate controlled membership-expansion step is required.
- **C:** `(memberUid=mai)` for `posixGroup` per the RFC 2307 schema.
- **D:** A username does not necessarily equal the RDN; the DN might use `cn` or the user may have moved OUs. Obtain the actual DN or follow a guaranteed naming convention.
- **E:** The full DN of the user resolved during the LDAP authentication flow.
- **F:** No. Lack of read permissions does not prove the user has no groups. For sensitive authorization, fail closed and handle directory errors.

## 13. Key Takeaways

**Looking up direct groups** in the `groupOfNames` model means finding **group entries whose `member` attribute contains the user's full DN**. Querying via `LdapTemplate`/`LdapQueryBuilder` builds safe filters and clearly scopes search base/scope; results must be verified against schema, ACLs, and real data.

- `member` and `uniqueMember` typically hold **DNs**; `memberUid` in `posixGroup` holds **usernames**.
- `memberOf` cannot be assumed across all LDAP servers; Active Directory also has the **primary group** exception.
- **Direct membership differs from nested membership** and from the final effective authorities of an application.
- `cn` values can collide across OUs, and DNs can change. Choose group identification keys and cache policies carefully.
- Groups used for authorization must be mapped using trusted server-side rules, never inferred from client-supplied data.

## References

1. [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html) — `member`, `groupOfNames`, `groupOfUniqueNames`, and `uniqueMember`.
2. [RFC 2307 — Using LDAP as a Network Information Service](https://www.rfc-editor.org/rfc/rfc2307.html) — `posixGroup`, `gidNumber`, and `memberUid`.
3. [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html) — `LdapQueryBuilder` and building safe filters.
4. [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html) — `search` methods.
5. [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html) — `@Entry`, `@Id`, `@Attribute`.
6. [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html) — `LdapAuthoritiesPopulator` and group queries.
7. [Spring Security — DefaultLdapAuthoritiesPopulator API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/ldap/userdetails/DefaultLdapAuthoritiesPopulator.html) — `groupSearchBase`, `{0}`, `{1}`, search scope, and group roles.
8. [Microsoft Learn — User Security Attributes](https://learn.microsoft.com/en-us/windows/win32/ad/security-properties) — `memberOf`, primary group, and domain controller caveats.
9. [RFC 4514 — Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html) and [RFC 4515 — Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html).
