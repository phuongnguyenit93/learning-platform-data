# memberOf, Nested Groups, and the Limits of Permission Inference

In the **Server Differences** chapter of **SPRING_DATA_LDAP**, a common design mistake is reading an LDAP account's `memberOf` attribute and assuming that list contains **all of the user's groups and application permissions**. In reality, `memberOf` does not behave uniformly across every LDAP server. Some directories compute it via a backlink mechanism, some require enabling a plugin/overlay, some do not provide it at all, and nested groups or **primary groups** follow their own rules.

Suppose account `uid=lan` is a member of `engineering`; `engineering` belongs to `platform`; and `platform` belongs to `app-readers`. If you see only one value `memberOf: cn=engineering,...` and conclude "Lan does not belong to `app-readers`," the application may wrongly deny access. Conversely, if you see a group name containing `admin` and automatically grant `ROLE_ADMIN`, the application may grant excessive privileges beyond policy.

This lesson distinguishes **direct membership**, **transitive membership via nested groups**, **primary vs. supplementary groups**, and **application authorization**. It also places differences across OpenLDAP, Active Directory, and other LDAP servers in the proper context of Spring Data LDAP repositories, `LdapTemplate`, schemas, DNs, ACLs, safe filters, TLS, and testing against real directories.

**Objective:** never treat `memberOf` as a global source of truth; know how to ask a directory "which groups does this user belong to?" per schema and topology; bound nested-group traversal algorithms; and map membership results to business permissions through approved rules with explicit complete/incomplete status tracking.

## 1. Four Distinct Questions Often Lumped Into One

Before choosing an LDAP filter, separate these four questions:

| Question | Example | Typical Source of Truth |
| --- | --- | --- |
| **Who is signing in?** | Is the person presenting the password really Lan? | LDAP Bind or an organization-approved authentication system |
| **Direct member of which groups?** | Is Lan listed in `engineering`? | `member`, `uniqueMember`, `memberUid`, or `memberOf` if supported by server |
| **Effective member via nested groups?** | Does Lan belong to `app-readers` via `engineering → platform`? | Server-specific matching rule or group graph traversal algorithm |
| **Allowed to do what in the application?** | May Lan read customer contracts? | Authentication, group-to-authority mapping, app policy, resource context |

Two people in the same LDAP group do not necessarily share identical permissions: permissions may depend on account status, tenant, identity provider, environment, resource attributes, or time-based policies. **LDAP group membership is one input signal for authorization, not the complete authorization decision.**

### 1.1. Key Terminology

- **DN (Distinguished Name):** full name of an entry, e.g., `uid=lan,ou=people,dc=example,dc=org`.
- **RDN (Relative Distinguished Name):** naming component of an entry, e.g., `uid=lan`.
- **`objectClass`:** LDAP entry type defined by schema, e.g., `inetOrgPerson`, `groupOfNames`, `posixGroup`, or `group` in Active Directory.
- **Forward membership:** an attribute on the **group entry** listing members, e.g., `member: uid=lan,...`.
- **Reverse membership / backlink:** `memberOf: cn=engineering,...` appearing on the **member entry**, maintained by the server/overlay.
- **Direct membership:** the group directly lists the user's DN or username according to schema.
- **Transitive/effective membership:** groups inherited through one or more layers of nested groups.
- **Authority/role:** an application or Spring Security concept used for authorization; not inherently synonymous with an LDAP group.

## 2. Illustrative Example: Three Levels of Nested Groups

Suppose an LDAP directory has the following structure:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=nam
└── ou=groups
    ├── cn=engineering
    ├── cn=platform
    ├── cn=app-readers
    └── cn=hr
```

With the `groupOfNames` schema, group relationships are expressed via **`member` holding full DNs**:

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

dn: uid=nam,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: nam
cn: Nam Tran
sn: Tran

dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: engineering
member: uid=lan,ou=people,dc=example,dc=org

dn: cn=platform,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: platform
member: cn=engineering,ou=groups,dc=example,dc=org

dn: cn=app-readers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: app-readers
member: cn=platform,ou=groups,dc=example,dc=org

dn: cn=hr,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: hr
member: uid=nam,ou=people,dc=example,dc=org
```

Each LDIF block above is a separate entry. In this example, `groupOfNames` requires `cn` and at least one `member` value, so do not use empty groups as test data unless the schema permits it.

```mermaid
flowchart BT
    L["uid=lan"] -->|"direct member"| E["cn=engineering"]
    E -->|"group as member"| P["cn=platform"]
    P -->|"group as member"| R["cn=app-readers"]
    N["uid=nam"] --> H["cn=hr"]
```

From this data:

| User | Direct Groups | Transitive Groups |
| --- | --- | --- |
| Lan | `engineering` | `engineering`, `platform`, `app-readers` |
| Nam | `hr` | `hr` |

This is the **membership graph derived from `member` values**. Whether the LDAP server automatically exposes the transitive list in `memberOf` is a separate question. The exact same DIT can yield very different `memberOf` values depending on server software and configuration.

## 3. What Is memberOf Really?

`memberOf` is typically implemented as a **backlink**: if the `engineering` group entry has a `member` attribute referencing Lan's DN, the directory may expose on Lan's entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
memberOf: cn=engineering,ou=groups,dc=example,dc=org
```

This value states that Lan has a membership link to `engineering` under the server's active mechanism. It **does not automatically** generate the next two lines:

```text
memberOf: cn=platform,ou=groups,dc=example,dc=org
memberOf: cn=app-readers,ou=groups,dc=example,dc=org
```

Those two lines represent **transitive relationships**, whereas many `memberOf` implementations only publish **direct links**. Transitive memberships may need to be computed via a separate query, a specialized matching rule, an Identity Management service, or application logic.

### 3.1. member and memberOf Are Asymmetric in How They Are Stored

| Attribute | Usually Found on Entry | Value | Who Maintains It? |
| --- | --- | --- | --- |
| `member` | Groups like `groupOfNames` or AD `group` | DN of user **or child group** | Add/remove member operations and directory mechanisms |
| `uniqueMember` | Groups like `groupOfUniqueNames` | DN in `NameAndOptionalUID` syntax | Group management apps or server |
| `memberUid` | `posixGroup` entries | Login name such as `lan`, **not a DN** | POSIX management apps/sync |
| `memberOf` | User or group that is a member of another group, if supported | DN of the group containing this entry | Backlink mechanism, plugin, overlay, or auxiliary service |

In the `groupOfNames` model, `member` is the **forward** link used to modify membership; `memberOf` is **computed or maintained** from forward links and should not be treated as an application attribute to edit directly to "add a user to a group."

**Update membership in the right place:** if the directory uses `groupOfNames`, the operation is typically a Modify on the group entry's `member` attribute using an account with appropriate ACLs. Modifying `memberOf` directly on a user may be rejected, ignored, or alter something separate from the true membership link depending on the server.

### 3.2. memberOf May Be Missing for Many Reasons

An entry returning no `memberOf` **is insufficient** to conclude "the user belongs to no groups," because:

1. The server does not implement or has not enabled backlink generation.
2. The plugin/overlay only tracks a specific group objectClass and member attribute name.
3. `memberOf` is an **operational/computed attribute** and is excluded from default returned attributes on some servers.
4. The bind account lacks permission to read the attribute or related entries.
5. The group/entry resides in another naming context or server that was not queried.
6. Replication, caches, or asynchronous backlink updates have not yet synced.
7. Primary groups or POSIX groups are represented in a way that **does not populate `memberOf`**.
8. The search hit a time/size limit or encountered an unhandled referral.

The absence of `memberOf` can stem from schema, deployment, permissions, or infrastructure; never silently map it to `ROLE_NONE` without understanding the system's data scope.

## 4. Differences Across OpenLDAP, Active Directory, and Other Directories

LDAP is a **protocol**, while `memberOf`/nested groups result from **schemas and implementations**. No single group query algorithm works out of the box across every server.

| Aspect | OpenLDAP | Microsoft Active Directory Domain Services | Other Directories |
| --- | --- | --- | --- |
| Common group types | `groupOfNames`/`groupOfUniqueNames`, `posixGroup` depending on schema | `group`, with `member`/`memberOf` and AD group metadata | Depends on product, schema, and plugins |
| `memberOf` backlink | Typically requires **memberof overlay** configured for specific group/member types | Has `memberOf` backlink mechanism for corresponding memberships | May be a plugin, virtual attribute, or unsupported |
| Nested groups | Representable via group DNs in `member`; closure evaluation varies | Supports nesting subject to AD **group scopes/types** and rules | Verify actual capabilities and policy |
| Server-side transitive lookup | Does not support AD's in-chain matching rule by default | Supports **LDAP_MATCHING_RULE_IN_CHAIN** OID `1.2.840.113556.1.4.1941` in applicable scenarios | Do not assume support for AD OIDs |
| Primary group | For POSIX, typically via `gidNumber`/`memberUid` | A user's `primaryGroupID` is not reflected in standard `memberOf` | Depends on identity model |
| Completeness of membership | Depends on overlay/ACL/scope/topology | Depends on token, group scope, domain/forest, ACLs, and replication | Requires integration tests with actual configuration |

In the **389 Directory Server/FreeIPA** ecosystem, `memberOf` and nested group capabilities typically tie into plugins and deployment-specific identity models; behavior cannot be guessed solely from the product name. Other directories such as OpenDJ/PingDirectory may also offer virtual attributes or extensions, so APIs must target schemas and features **actually enabled on the destination endpoint**.

### 4.1. OpenLDAP: The memberof Overlay Does Not Automatically Compute Transitive Permissions

In OpenLDAP, exposing `memberOf` for `groupOfNames` groups generally requires enabling and configuring the **memberof overlay**. The overlay has options such as group objectClass, member attribute name, and backlink attribute name depending on version/configuration.

This means:

- An OpenLDAP server without the overlay enabled can return `member` on groups normally yet **omit `memberOf`** on users.
- If the overlay tracks `groupOfNames.member`, it does not automatically interpret `posixGroup.memberUid` or `uniqueMember`.
- If `platform.member` contains `engineering`'s DN, a direct backlink normally appears on the **engineering entry**, rather than giving Lan `memberOf=platform` as an automatic closure.
- If enabled after data already exists, verify how backlinks are initialized/reconciled; do not assume existing entries are automatically backfilled.
- Referential integrity when deleting/renaming member DNs may require separate configuration/overlays; enabling the memberOf overlay alone does not guarantee stale group references are updated cleanly.

**Conclusion:** OpenLDAP provides the building blocks for group modeling, but applications must not assume reading `memberOf` queries all nested groups or replaces querying `member` directly.

### 4.2. Active Directory: memberOf and the In-Chain Matching Rule

In Active Directory, `memberOf` typically represents **direct membership** in corresponding groups; AD also supports **transitive link** queries for certain DN-linked attributes.

An AD-specific filter asking "which users belong to `app-readers` directly or via intermediate groups?" is:

```text
(&(objectCategory=person)(objectClass=user)
  (memberOf:1.2.840.113556.1.4.1941:=cn=app-readers,ou=groups,dc=example,dc=org))
```

In actual code, join those lines into **one valid filter**:

```text
(&(objectCategory=person)(objectClass=user)(memberOf:1.2.840.113556.1.4.1941:=cn=app-readers,ou=groups,dc=example,dc=org))
```

OID `1.2.840.113556.1.4.1941` is **LDAP_MATCHING_RULE_IN_CHAIN** (an AD capability), not standard syntax guaranteed to work on every LDAP server. It evaluates transitive relationships across supported **DN-linked attributes**; it **does not** solve every group model (such as POSIX `memberUid` usernames) and does not bypass group scope rules or ACLs.

Other AD limitations:

- `memberOf` does not list the **primary group** via standard membership; accounts carry a separate `primaryGroupID`.
- **Security groups** and **distribution groups** do not behave identically in access tokens or authorization. Check group type attributes per AD policy rather than treating every group as a security role.
- Nested membership can depend on group scope (domain local, global, universal), domain/forest boundaries, and AD rules.
- `tokenGroups` is one mechanism providing effective security group SIDs in certain AD scenarios, but it is a conditional computed attribute with specific costs, permissions, and usage constraints—it is **not** a portable DN `memberOf` attribute across servers.
- The Global Catalog serves a different scope and attribute set than a domain controller; replication, ACLs, or domain trusts can affect final results.

Never conclude "AD has the in-chain matching rule, so every authorization check across all forests is automatically complete." Verify **the exact domain, group type/scope, identity, and read permissions**, and do not rely solely on a filter when policy requires real access tokens/security groups.

### 4.3. memberOf Does Not Prove a Group Exists Permanently

A group's DN can change after a rename/move, a group can be deleted, or entries can sync across servers. A computed backlink can change over time and by access privileges; a stored/synced attribute can become stale. Critical applications therefore need **stable group identifiers where appropriate**, reference reconciliation, and clear caching policies.

## 5. POSIX Groups: memberUid and Primary GID Are a Different Model

In the RFC 2307 schema, a `posixGroup` typically contains:

```ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: posixGroup
cn: engineering
gidNumber: 21000
memberUid: lan
memberUid: nam
```

`memberUid` holds a **username**, not a DN. A POSIX user may look like:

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
```

Primary group membership is determined by matching **`posixAccount.gidNumber` with `posixGroup.gidNumber`**, without necessarily listing `memberUid: lan` on the group. Consequently:

| Querying Only | May Miss |
| --- | --- |
| `(memberUid=lan)` | The primary group if the username is not duplicated in `memberUid` |
| `(memberOf=cn=engineering,...)` | Even supplementary POSIX groups if the server does not build backlinks from `memberUid` |
| `(gidNumber=21000)` on groups | Supplementary groups listing `memberUid=lan` with a different GID |

To list all groups in the **POSIX model** within a namespace, read the account's `gidNumber` to look up the primary group and search supplementary groups by `memberUid`, then merge/reconcile them. Do not apply AD's in-chain filter directly to `memberUid`.

**Do not assume POSIX groups support nesting.** The `memberUid` schema itself only names member usernames; any notion of "group inside a group" must be defined by a separate extension/policy, not the transitive DN links of `groupOfNames`.

## 6. Reading memberOf with LDAP Search: What to Check

A direct membership read might use:

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=directory-reader,ou=services,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn uid objectClass memberOf
```

If `memberOf` does not appear, check further:

1. Inspect the user entry and its actual `objectClass` values.
2. Read the **group entry** to see what values `member`/`uniqueMember`/`memberUid` hold.
3. Verify the directory server supports `memberOf` and that the overlay/plugin is enabled.
4. Check whether the attribute is operational/computed and must be **explicitly requested**; some servers allow requesting all operational attributes via `+`.
5. Verify Bind identity/ACLs and search base/scope, especially when using a read-only account.
6. Confirm you queried the right naming context without hitting unhandled referrals/partial results, size/time limits, or stale replication.

On some servers, you can request:

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=directory-reader,ou=services,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" memberOf "+"
```

The `+` option requests server-supported operational attributes; it **does not** cause the server to synthesize `memberOf` if none is configured, nor does `+` grant read permissions.

### 6.1. Searching Groups by member Instead of Only Reading memberOf

With `groupOfNames`, you can search for groups containing Lan's **full DN**:

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=directory-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" -s sub \
  "(&(objectClass=groupOfNames)(member=uid=lan,ou=people,dc=example,dc=org))" \
  dn cn member
```

This checks **direct membership** via `member`. If Lan is only listed as a member of `engineering`, that query will not automatically return `platform` and `app-readers`. To find `engineering`'s parent groups, query next:

```text
(&(objectClass=groupOfNames)(member=cn=engineering,ou=groups,dc=example,dc=org))
```

**Note on encoding:** examples use constant DNs to illustrate syntax. When a DN or UID comes from input, never concatenate filter strings: use `LdapQueryBuilder`, `EqualsFilter`, or filter parameterization to escape values per RFC 4515; use `LdapNameBuilder` for DNs per RFC 4514.

## 7. Spring LDAP: Querying Groups with LdapTemplate

Suppose a Spring Boot application connects to an LDAP directory with a shared base:

```yaml
# application.yml — illustrative endpoint and Bind account
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: uid=directory-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

`spring.ldap.urls` is the endpoint, `spring.ldap.base` is the `ContextSource` root DN, and `username` is the **service Bind DN**. A relative search base `ou=groups` resolves under `dc=example,dc=org` in the corresponding API calls; do not duplicate the suffix. Connections must use LDAPS or StartTLS with verified certificates and hostnames.

### 7.1. Finding Direct Groups by Member DN

Java snippet using `LdapTemplate` to run a direct search on `groupOfNames.member`:

```java
import java.util.List;
import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public final class DirectGroupLookup {
    private final LdapTemplate ldapTemplate;

    public DirectGroupLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record GroupSummary(String name) {}

    // memberFullDn is a full DN obtained from a verified source,
    // not a raw DN string supplied directly by an HTTP client.
    public List<GroupSummary> findDirectGroups(Name memberFullDn) {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=groups")
            .searchScope(SearchScope.SUBTREE)
            .countLimit(100)
            .timeLimit(3_000)
            .attributes("cn")
            .where("objectClass").is("groupOfNames")
            .and("member").is(memberFullDn.toString());

        return ldapTemplate.search(
            query,
            (AttributesMapper<GroupSummary>) attrs ->
                new GroupSummary(first(attrs, "cn"))
        );
    }

    private static String first(Attributes attrs, String key)
            throws NamingException {
        Attribute attribute = attrs.get(key);
        return attribute == null || attribute.size() == 0
            ? null : String.valueOf(attribute.get());
    }
}
```

Key points:

- `memberFullDn` is the **actual DN** of a user or group, not a bare `uid` string.
- `LdapQueryBuilder` escapes the filter value; attribute names `member`/`objectClass` are fixed in code, never chosen by callers.
- `countLimit(100)` caps results and **does not prove only 100 groups exist**. If results hit the limit, the algorithm must not treat the `List` as complete.
- `GroupSummary` holds `cn` only for display illustration. **Never use `cn` as a unique key during nested-group traversal**: two OUs or naming contexts can share the same group name. Graph traversal adapters must return the **group's full DN**.
- A `Name` returned from JNDI may be an `LdapName`. Normalize and verify DNs via LDAP name APIs instead of string-concatenating `"uid=" + name + ",..."`.

### 7.2. Reading memberOf on a User with LdapTemplate?

If the server supports `memberOf` and permits reading it, request an explicit projection:

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.ldap.core.AttributesMapper;

LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "memberOf")
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is(uid);

List<Attributes> entries =
    ldapTemplate.search(
        query,
        (AttributesMapper<Attributes>) attrs -> attrs
    );
// Read the "memberOf" Attribute as multi-valued if returned by the server.
```

This snippet lives inside a method that already has `ldapTemplate` and `uid`; `Attributes`, `LdapTemplate`, and related imports belong in the enclosing class. It intentionally **does not** assume every result includes `memberOf`: it may be null/multi-valued, hidden by ACLs, or unimplemented by the directory. When using results after the context closes, **copy needed values into a DTO** inside the mapper rather than retaining raw LDAP `Attributes` long-term.

If a directory treats `memberOf` as an operational attribute omitted from default projections, `.attributes("uid", "memberOf")` can retrieve it **when supported by the server and allowed by ACLs**. Never treat a null DTO field as proof that "the account has no groups."

## 8. Spring Data LDAP: @Entry and Repositories Do Not Compute Nested Groups Automatically

Spring Data LDAP maps entries to Java objects via Spring LDAP ODM annotations:

```java
import java.util.Set;
import javax.naming.Name;

import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "ou=groups", objectClasses = {"groupOfNames"})
public class LdapGroupEntry {
    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String cn;

    @Attribute(name = "member")
    private Set<String> members;

    public LdapGroupEntry() {}
    public Name getDn() { return dn; }
    public String getCn() { return cn; }
    public Set<String> getMembers() { return members; }
}

interface LdapGroupRepository extends LdapRepository<LdapGroupEntry> {
    java.util.List<LdapGroupEntry> findByCn(String cn);
}
```

Here:

- `@Entry` models groups with `objectClass=groupOfNames` under `ou=groups`; `@Id` is the DN, not a role name.
- `@Attribute(name="member")` maps member DNs into a set of values. `Set<String>` illustrates multi-valued mapping; verify mapping/conversion behavior with your library version and real data.
- `findByCn` finds groups by name within repository scope. It **does not recursively traverse** nested groups whose `member` points to other groups.
- `save(...)` or `delete(...)` do not automatically maintain every group/`memberOf` link across different servers. If a directory has a referential integrity plugin, behavior depends on server configuration, not a `LdapRepository` guarantee.

**Never bake business roles into the entity class by turning every `memberOf` or `cn` value straight into a `GrantedAuthority` inside the mapper.** The repository layer should only supply directory data; a dedicated application layer decides which groups carry authorization meaning.

## 9. Computing Transitive Membership: Graph Traversal by DN

When the server lacks an appropriate transitive membership query API, a clean approach is **traversing `member` links upward**:

1. Start with the user's **full DN**.
2. Find groups whose `member` contains that DN.
3. For each group found, use the **group's DN** to find parent groups.
4. Repeat until no parent groups remain or safety bounds are reached.
5. Deduplicate by **normalized DN**, not by `cn`; detect cycles and duplicates.
6. If any required source or query fails, **do not claim the result is complete**.

```mermaid
flowchart TD
    A["User DN"] --> B["Search groupOfNames member = DN"]
    B --> C["Direct groups"]
    C --> D["For each group DN: Search member = group DN"]
    D --> E{"Any new parent groups?"}
    E -->|Yes| F["Enqueue if not visited"]
    F --> D
    E -->|No| G["Effective result + completeness status"]
    D --> H["Timeout / limit / referral / ACL?"]
    H --> I["PARTIAL/UNKNOWN or error; do not grant access blindly"]
```

### 9.1. Pseudocode with Bounds and Cycle Detection

```text
queue = [userFullDn]
scheduledDns = {userFullDn}
effectiveGroups = {}
maxDepth = 16
maxNodes = 2000

while queue not empty:
    (memberDn, depth) = queue.pop()
    if depth > maxDepth:
        raise MembershipIncomplete("Max nesting depth reached")

    parents = findAllDirectParentGroups(memberDn)
    # Must verify search succeeded across the entire scope,
    # handle all paging/referrals; never swallow errors.

    for group in parents:
        effectiveGroups[group.normalizedDn] = group
        if group.normalizedDn not in scheduledDns:
            scheduledDns.add(group.normalizedDn)
            if size(scheduledDns) > maxNodes:
                raise MembershipIncomplete("Max graph nodes reached")
            queue.push((group.normalizedDn, depth + 1))

return MembershipResult(effectiveGroups, COMPLETE)
```

This is **application-service pseudocode**, not a built-in Spring LDAP method. It only produces `COMPLETE` when `findAllDirectParentGroups` can genuinely guarantee it retrieved **all required groups** per schema, base, scope, and topology. A search capped at `countLimit(100)` may return 100 groups without proving all groups were seen if more exist.

### 9.2. Why Bound Depth, Node Count, and Time?

LDAP schemas can allow group A to be a member of group B while group B is a member of group A, or allow multiple branches to converge on a single group. Recursive traversal without a `visited set` can:

- Loop infinitely or issue excessive LDAP queries.
- Exhaust connection pools, starving other API endpoints.
- Trigger request timeouts even while the directory itself is healthy.
- Leak queries into unauthorized OUs or domains.

Limits of 16 levels and 2,000 nodes are **illustrative only**, not universal defaults. Tune limits to your group tree, policy, and measurements. When a limit is exceeded, return **PARTIAL/UNKNOWN or an error**—never truncate the list and label it `COMPLETE`.

### 9.3. Use Consistent DN Formats When Querying

In Spring LDAP, `ContextSource.base` is often configured as `dc=example,dc=org`, and a query base `ou=groups` is **relative** to it. However, `member` values on `groupOfNames` entries are **full DNs** of members.

For example:

```text
Search base passed to LdapTemplate:  ou=groups
ContextSource.base:                  dc=example,dc=org
member value in filter:              uid=lan,ou=people,dc=example,dc=org
```

If you obtain `@Id` or a DN from a mapper in a relative context, **verify** whether it is a full DN or a relative DN before passing it as a `member` assertion. Never append suffixes with naive string concatenation when DNs contain commas, special characters, or multi-valued RDNs; use `LdapName`/`LdapNameBuilder` and test with real DNs.

## 10. Active Directory: Querying Nested Groups via Specialized Matching Rule

In an **AD DS** environment where the server supports `LDAP_MATCHING_RULE_IN_CHAIN`, you can use the filter:

```text
(memberOf:1.2.840.113556.1.4.1941:=cn=app-readers,ou=groups,dc=example,dc=org)
```

Meaning: instructs the server to evaluate the DN-linked `memberOf` relationship along a **chain of links** up to the target group, rather than comparing only a single direct value.

### 10.1. Verifying on AD with ldapsearch

```bash
ldapsearch -x -H ldaps://ad.example.org:636 \
  -D "reader@example.org" -W \
  -b "dc=example,dc=org" -s sub \
  "(&(objectCategory=person)(objectClass=user)(memberOf:1.2.840.113556.1.4.1941:=cn=app-readers,ou=groups,dc=example,dc=org))" \
  distinguishedName sAMAccountName memberOf
```

This example uses the AD model (`objectClass=user` and `objectCategory=person`), unlike the `inetOrgPerson`/`groupOfNames` LDIF used to illustrate generic LDAP directories. Substitute real domain/OU/group values per policy, test against an appropriate domain controller, and verify Bind permissions, TLS, schema, and matching-rule support.

**Do not send this filter verbatim to OpenLDAP** or servers not confirmed to support that OID. A filter that is syntactically valid per RFC 4515 does not mean the server implements that matching rule.

### 10.2. What the Matching Rule Does Not Solve

- Does not make `primaryGroupID` appear fully in `memberOf`.
- Does not turn a `distribution group` into a security group for authorization.
- Does not bypass domain trusts, ACLs, or group scopes.
- Does not search entries in another forest if the current server/topology lacks that scope.
- Does not eliminate replication lag or stale caches.
- Does not guarantee that an application role sharing a group's name is approved by policy.

When making sensitive access decisions, define **precisely** what "effective groups" mean for your organization: direct, transitive, primary, security groups, token SIDs, or an Identity Provider policy. An in-chain `memberOf` query only answers **part** of that question.

## 11. memberOf and Spring Security LDAP Authorities

Spring Security LDAP can authenticate via Bind and look up groups to build `GrantedAuthority` instances. Keep the three layers distinct:

```text
LDAP Bind authentication
    -> Authenticates user credentials

LDAP group lookup
    -> Reads direct/transitive groups per schema and server

Application authorization
    -> Maps approved groups to authorities/roles
       and checks policy per endpoint/resource
```

A common group setup uses `DefaultLdapAuthoritiesPopulator` with a group search. In DN-based models, the filter searches **`member` or `uniqueMember` by user DN**; in POSIX `memberUid`, it searches by **username**.

| Group Model | Example Direct Group Filter | What to Verify |
| --- | --- | --- |
| `groupOfNames` | `(member={0})` | `{0}` resolves to the user DN per the populator API |
| `groupOfUniqueNames` | `(uniqueMember={0})` | Group schema and `uniqueMember` syntax match |
| `posixGroup` | `(memberUid={1})` | `{1}` is the username, not DN; excludes primary group |
| AD nested security groups | Matching rule or AD-specific permission mechanism | Never treat direct `memberOf` alone as the effective token |

### 11.1. Example Group Mapping with DefaultLdapAuthoritiesPopulator

```java
import org.springframework.ldap.core.ContextSource;
import org.springframework.security.ldap.userdetails.DefaultLdapAuthoritiesPopulator;

public final class GroupAuthoritiesConfiguration {
    public DefaultLdapAuthoritiesPopulator create(
            ContextSource securityContextSource) {

        DefaultLdapAuthoritiesPopulator populator =
            new DefaultLdapAuthoritiesPopulator(
                securityContextSource, "ou=groups");

        populator.setGroupSearchFilter("(member={0})");
        populator.setGroupRoleAttribute("cn");
        populator.setSearchSubtree(true);
        return populator;
    }
}
```

This is a **configuration fragment** for direct group lookup in a `groupOfNames` model, not a complete `SecurityFilterChain`, nor does it perform nested-group traversal. These APIs depend on your Spring Security LDAP version and how providers are constructed/injected; verify dependencies before integrating.

**Caution:** using `cn` as the authority risks collisions when the same group name exists in multiple OUs, or when an `ADMIN` group sits outside your application's authorization namespace. A safe design uses an **allowlist of approved group DNs/IDs** mapped to stable authority names, for example:

```text
cn=app-hr-readers,ou=groups,dc=example,dc=org -> ROLE_HR_READ
cn=app-hr-editors,ou=groups,dc=example,dc=org -> ROLE_HR_WRITE

Other groups -> do not auto-generate business authorities
```

Never grant `ROLE_ADMIN` merely because a group name contains `admin`, sits inside an admin OU, or appears in an unverified `memberOf` string. **Never confuse successful authentication with successful authorization.**

### 11.2. Effective Permissions Also Depend on State and Context

Even with complete group membership, authorization can still depend on:

1. Whether the account is enabled and not locked or expired.
2. Whether MFA or session policies are satisfied.
3. Whether the role is scoped to a specific tenant, department, or resource.
4. Separation-of-duties rules, deny groups, or precedence policies.
5. Effective start/end windows and approval requirements.
6. Whether cached roles/claims are stale; older tokens or sessions may not reflect directory updates.

LDAP groups usually supply only part of the required decision signals. **Do not treat a DN in `memberOf` as a standalone "permission" sufficient to allow modifying data or viewing sensitive records.**

## 12. When Is a memberOf Result Incomplete?

An API `getGroups(user)` returning `List<Group>` cannot express whether the result is **complete or partial**. In multi-directory or multi-naming-context systems, define an explicit contract:

```java
import java.util.List;
import javax.naming.Name;

enum Completeness {
    COMPLETE,
    PARTIAL,
    UNKNOWN
}

record GroupMembershipResult(
    Name userDn,
    List<Name> directGroups,
    List<Name> effectiveGroups,
    Completeness completeness
) {}
```

These types are **application domain models**, not built-in Spring Data LDAP classes. Only mark:

- **COMPLETE** if all required sources, group branches, paged searches, and nested lookups finished within the defined scope/ACLs without hitting limits.
- **PARTIAL** if a required region is known to have been skipped or a traversal step failed.
- **UNKNOWN** if you do not know whether the server maintains backlinks, matching rules/ACLs/topology are unverified, or completeness cannot be proven.

For an application managing only `ou=groups` in a single directory, "complete" may mean **all groups managed in that OU under the defined Bind ACL**, not every group across all forests/tenants.

### 12.1. Do Not Swallow PartialResultException

Spring LDAP exposes `LdapTemplate.setIgnorePartialResultException(true)`. When a search hits an unhandled continuation reference/referral, enabling ignore mode can make callers receive a `List` that looks successful even though group data on another server was never queried.

**Never** use such a result to grant or revoke sensitive permissions. An empty group list only means "no matching groups" when the search completed cleanly across the intended scope, permissions, and server capabilities. `TimeLimitExceeded`, `SizeLimitExceeded`, referrals, pool timeouts, and TLS certificate errors never mean "the user is not in any group."

### 12.2. Fail Closed Properly When Membership Cannot Be Verified

For high-risk use cases:

```text
If membership is COMPLETE and role mapping is valid:
    Evaluate authorization per application policy
If membership is PARTIAL/UNKNOWN or directory fails:
    Do not grant access based on an incomplete group set
    Return an unavailable/unverifiable dependency or authorization state
    Log audit event and monitor recovery
```

"Fail closed" must be **distinguished from permanently locking out all users**: an application may allow short-TTL verified caches per risk policy or define fallback handling, while explicitly documenting freshness and allowed permissions. Never silently open access or grant `ROLE_ADMIN` when the directory fails to respond.

## 13. Risks of Inferring Permissions from Group Names

| Anti-Pattern | Risk | Proper Approach |
| --- | --- | --- |
| `memberOf` missing => user has no groups | Server/overlay/ACL may simply not expose the attribute | Check forward membership and server configuration |
| `memberOf` lists one DN => that is all groups | Misses nesting, primary group, cross-domain groups | Design schema-appropriate direct/transitive queries |
| Group DN has `cn=admin` => `ROLE_ADMIN` | Confuses groups in other OUs, tenants, or distribution groups | Allowlist application groups by approved DN/ID |
| Using `cn` as a unique key | Name collisions across OUs or domains | Use normalized DNs or scoped stable identifiers |
| Searching `memberUid=lan` alone is complete | Misses POSIX primary group via GID | Read `posixAccount.gidNumber` and match group GID |
| Applying AD's in-chain matching rule to OpenLDAP | Server does not support AD OID or attribute behavior | Feature detection + provider-specific adapters |
| Unbounded group recursion | Infinite loops, query amplification, overload | Visited set, maxDepth/maxNodes/deadline |
| Ignoring LDAP Search limits/referrals | Granting/revoking permissions from partial data | Track completeness and refuse decisions on partial data |
| Caching groups indefinitely in session | Delayed revocation of access | Policy-driven TTL, revalidation, or update events |
| Using an admin Bind account to bypass missing groups | Excessive privileges and masked ACL bugs | Least-privilege service account and proper access policies |

## 14. Integration Testing Across Servers and Schemas

Unit tests can verify graph traversal algorithms, role allowlists, and fail-closed logic. However, they **cannot prove** that an OpenLDAP overlay or AD matching rule returns the right data if you only mock repositories. Write integration tests against directories with production-like schemas and topologies.

### 14.1. Minimal Test Dataset

Create:

```text
Users:
    Lan
    Nam

DN-based groups:
    engineering  -> member Lan
    platform     -> member engineering
    app-readers  -> member platform
    hr           -> member Nam

POSIX groups (another test namespace):
    posixAccount Lan: gidNumber=21000
    posixGroup engineering-posix: gidNumber=21000
    posixGroup ops-posix: memberUid=lan
```

`groupOfNames` groups must contain at least one valid `member`; POSIX groups need `cn`/`gidNumber` per schema. On AD, model entries with valid **AD** objectClasses/attributes rather than importing `groupOfNames` LDIF verbatim if your AD schema does not use it.

### 14.2. Test Case Matrix

| Test Case | Action | What to Verify |
| --- | --- | --- |
| Direct membership | Read Lan's `memberOf` on a supporting server | Sees `engineering` per config; does not assume `platform` is present |
| Forward membership | Search `groupOfNames.member=LanDN` | Returns `engineering` accurately |
| Two-level nested group | Traverse from Lan through `engineering` to `platform` | `platform` is in effective membership |
| Three-level nested group | Traverse further to `app-readers` | `app-readers` is present once traversal completes |
| Unrelated group | Nam belongs only to `hr` | Does not mix in Lan's groups |
| Missing `memberOf` | Disable overlay on test OpenLDAP where possible | App does not assume "no groups" |
| Server-specific matching rule | Run OID `1.2.840.113556.1.4.1941` filter on test AD | Accurate transitive results on supported DN-linked attributes |
| Unsupported matching rule | Run same filter on an unsupported server | Does not swallow errors or report COMPLETE |
| POSIX supplementary | `memberUid=lan` | Finds `ops-posix` by username |
| POSIX primary | Lan's `gidNumber` matches group | Finds `engineering-posix` even if `memberUid` omits Lan |
| AD primary group | User has `primaryGroupID` | Does not assume primary group is absent just because `memberOf` omits it |
| Distribution group | AD has a non-security group | Does not turn it into a security authority outside policy |
| Group cycle | A contains B, B contains A | Traversal terminates cleanly via visited set |
| Max depth | Chain deeper than maxDepth | Reports incomplete rather than claiming sufficient results |
| Duplicate CN | Two groups share `cn` in different OUs | Distinguished by DN or corresponding identity |
| Rename/move group | Change group DN via allowed operation | References/backlinks/caches are reconciled |
| Restricted ACL | Service Bind account cannot read one group | Reports incomplete or unverifiable per contract |
| Referral/partial result | Another group source is unreachable | Never marks COMPLETE or grants access from partial data |
| Size/time limit | Large group, search truncated | Never marks list complete if pages/results are missing |
| TLS error | Untrusted CA or wrong hostname | Connection fails securely without downgrade |
| App role mapping | User is in an `admin` group outside allowlist | Does not auto-grant `ROLE_ADMIN` |
| Stale cache | Membership revoked on server | Permissions update within documented TTL/revalidation window |

### 14.3. Testing a Concrete Permission Decision

Suppose policy allows reading reports when the user belongs to `cn=app-readers,ou=groups,dc=example,dc=org` **by effective membership**. Tests should cover:

1. Lan is a direct member of `engineering` and effective member of `app-readers` via nesting → **allowed** when traversal/data sources are verified COMPLETE.
2. Nam does not belong to `app-readers` → **denied** when membership is COMPLETE.
3. LDAP server allows reading `engineering` but denies reading `platform` → **must not infer** Lan is definitely not in `app-readers`.
4. Another group also named `cn=app-readers` exists in a different tenant → **denied** despite matching CN.
5. Remove Lan from `engineering` and test cache expiry or invalidation → access is revoked per policy.

If the use case also enforces disabled-account checks, MFA, or resource-level restrictions, test those conditions too. "Being in the right group" is still only part of the authorization decision.

## 15. Operations: Observing Performance and Group Resolution Errors

Nested groups can cause a single HTTP authorization check to issue multiple LDAP searches. To keep the service stable:

- Keep search bases narrow with appropriate scopes; avoid scanning the entire directory with `(objectClass=*)`.
- Use filter builders/parameterization; never accept arbitrary filter strings, group DNs, or matching-rule OIDs from HTTP requests.
- Configure connect/read timeouts, time/count limits, concurrency caps, graph node caps, and per-use-case deadlines.
- If the server supports indexing `member`/`memberOf` for your workload, measure latency before and after changes rather than guessing existing indexes.
- When paging memberships or group searches, consume all cookies/errors and check referrals/completeness.
- Monitor replication lag, stale caches, mapped role counts, and permission revocation events.

Example sanitized log event:

```json
{
  "event": "group_membership_resolution",
  "operation": "resolve_effective_groups",
  "directory_id": "corp-directory",
  "schema_mode": "dn_membership",
  "resolution_mode": "client_graph",
  "completeness": "complete",
  "direct_group_count": 1,
  "effective_group_count": 3,
  "ldap_query_count": 4,
  "duration_ms": 42
}
```

These fields are **application-designed telemetry**; JNDI/Spring LDAP does not generate `effective_group_count` or `completeness` on its own. Metric labels should stick to low-cardinality values such as `directory_id`, `resolution_mode`, `outcome`, and `error_family`. Never use DNs, UIDs, emails, LDAP filters, or trace IDs as metric labels; detailed logs must comply with employee data privacy policies.

## 16. Diagnostic Checklist When Effective Permissions Disagree with memberOf

When a user reports "I'm in the group, yet the app says access denied," investigate in order:

1. **Verify authentication:** whom did the app actually authenticate, and which domain does that UID/UPN/DN belong to?
2. **Clarify permission semantics:** is direct or transitive membership required? Are primary groups, security groups, and tenant boundaries involved?
3. **Identify server and schema:** OpenLDAP with overlay, AD DS, or another directory? `groupOfNames.member`, `groupOfUniqueNames.uniqueMember`, or `posixGroup.memberUid`?
4. **Inspect forward membership:** does the group entry actually list the user's DN/username or child group?
5. **Inspect reverse membership:** does `memberOf` exist, must it be requested explicitly, and does it only reflect direct membership?
6. **Test server-appropriate transitive lookup:** AD matching rule if supported, or bounded graph traversal with a visited set.
7. **Check base/scope/topology:** is the group in another OU/domain, or affected by referrals, Global Catalog, ACLs, limits, or replication?
8. **Verify role mapping:** is the group DN on the application's permission allowlist? Could CN collisions or distribution groups be involved?
9. **Check caches/claims:** do tokens, sessions, or caches reflect recent membership changes yet?
10. **Correlate audits and test cleanly:** use the same Bind account and endpoint as the application—not just admin credentials—and never log passwords or raw credentials.

Never "fix" this by giving the application service LDAP admin rights, ignoring `PartialResultException`, or manually adding `ROLE_ADMIN` to a user as a "temporary check" in production.

## 17. Self-Check Questions

1. **Is `memberOf` a mandatory standard attribute on every LDAP user?** No. Whether it is provided and how it is maintained depend on the directory, schema, and plugins.
2. **If a user has `memberOf=engineering`, does `memberOf` automatically list all parent groups too?** No. Backlinks typically reflect only direct membership.
3. **How do `member` and `memberUid` differ?** `member` normally stores DNs; POSIX `memberUid` stores login names.
4. **Can a group be a member of another group?** Yes in DN-based models permitted by schema/server/policy; traversal must handle nesting and cycles.
5. **Does OpenLDAP enable the memberOf overlay automatically on every installation?** No. You must verify the configuration of the server in use.
6. **What is OID `1.2.840.113556.1.4.1941` used for?** AD's `LDAP_MATCHING_RULE_IN_CHAIN` for querying transitive DN-linked relationships when supported.
7. **Can that OID be used on `posixGroup.memberUid`?** Not by default: `memberUid` holds usernames, and non-AD servers may not support AD's matching rule.
8. **Does `memberOf` in AD always include the user's primary group?** No. Primary groups via `primaryGroupID` require AD-specific handling.
9. **Why shouldn't `cn=admin` automatically grant `ROLE_ADMIN`?** CNs can collide or belong outside the app's permission namespace; use an explicit allowlist and policy.
10. **Does the absence of `memberOf` prove the user belongs to no groups?** No. It could result from lack of server support, ACLs, projections, primary groups, nesting, or incomplete data.
11. **Why does a nested-group algorithm need a visited set?** To prevent infinite loops and redundant queries on cycles or diamond paths.
12. **Does checking the number of returned groups prove a search was complete?** No. You must account for size/time limits, paging, referrals, ACLs, and topology.
13. **Does `LdapRepository` automatically turn `@Entry` into a nested-group traversal algorithm?** No. Repositories map and query entries; nesting requires dedicated queries, matching rules, or adapters.
14. **Does a successful Bind mean the account can read groups or use groups as roles?** No. Bind authenticates identity; ACLs and application authorization are separate checks.
15. **What should a sensitive authorization API do when membership is PARTIAL?** Refuse to grant access based on an incomplete group set; fail or apply a policy-approved fallback with auditing.
16. **How do you prove group mapping works properly on the target server?** Run integration tests against real schemas, Bind permissions, nesting, primary groups, group scopes, and ACLs—not just mock repositories.

**Takeaway:** `memberOf` is one **representation of group membership** whose behavior depends on the LDAP server, not a universal global permission list. Nested groups introduce **transitive membership** that direct backlinks may omit. OpenLDAP may require the memberof overlay; Active Directory has its own backlink rules and matching rules; POSIX `memberUid` with primary GIDs follows a different model altogether. With Spring Data LDAP and `LdapTemplate`, identify the schema and topology, query using the right DNs and group model, track completeness, enforce role allowlists, and run integration tests before turning membership into access decisions.
