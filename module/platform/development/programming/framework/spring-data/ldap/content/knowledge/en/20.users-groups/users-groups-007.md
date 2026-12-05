# Distinguishing Written member from Server-Provided memberOf

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **`member` on a group entry** from **`memberOf` on a user entry or member group**.
2. Explain **forward links** (group → member) and **backlinks** (member → group), and identify which side applications normally write to.
3. Understand why `member` is defined in the standard `groupOfNames` schema while `memberOf` **does not exist by default on every LDAP server**.
4. Analyze how the **OpenLDAP memberof overlay** and **Active Directory** maintain reverse relationships, including the primary group exception.
5. Use `LdapTemplate` and `LdapQueryBuilder` to find direct groups via `member=fullUserDn` and read `memberOf` if the server supports it.
6. Add/remove a `member` value on a group using LDAP Modify instead of attempting to write `memberOf` onto a user.
7. Design tests and reconciliation workflows when the two directions diverge due to ACLs, schema, rename/move, replication, or caching.

This lesson belongs to the **Users and Groups** chapter of the `SPRING_DATA_LDAP` module. Java applications interact with LDAP directory services through Spring Data LDAP repositories and hierarchical entry-to-object mapping; group lookup also depends on DNs, `objectClass`, schema, `LdapTemplate`, CRUD operations, safe LDAP filters, TLS, ACLs, and testing against a directory.

## 1. One Membership Relationship, Two Perspectives

Suppose we have user An and group developers:

```text
dc=example,dc=org
├── ou=people
│   └── uid=an.nguyen
└── ou=groups
    └── cn=developers
```

On the **group entry**, membership data is stored:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an.nguyen,ou=people,dc=example,dc=org
```

On the **user entry**, some servers provide an additional value:

```text
dn: uid=an.nguyen,ou=people,dc=example,dc=org
memberOf: cn=developers,ou=groups,dc=example,dc=org
```

**Do not assume the application must write both lines to maintain membership.** The data managed directly is typically `member` on the group, whereas `memberOf` is a reverse view maintained or computed by the server/plugin.

```mermaid
flowchart LR
    W["Group management app"] -->|"Modify member"| G["Group: cn=developers"]
    G -->|"member = An's DN"| U["User: uid=an.nguyen"]
    U -.->|"memberOf = developers DN if supported"| G
    S["Directory server / overlay"] -.->|"Maintains reverse membership"| U
```

### 1.1. Comparison Table

| Property | `member` | `memberOf` |
| --- | --- | --- |
| Entry typically holding it | **Group entry** | **User entry** or a group that is a member of another group |
| Value | DN of the member | DN of the group containing the member |
| Relationship direction | Group → member | Member → group |
| Standard definition | RFC 4519: `member`, `groupOfNames` | Not a feature you can assume on every directory |
| Side normally written | Client updates the group's forward attribute | Usually server/overlay-maintained, often read-only |
| Includes all indirect groups? | Does not expand automatically | Usually not; depends on directory |
| Affected by ACLs? | Yes | Yes |
| Affected by rename/move? | Referenced DN can change | Depends on link/refint mechanisms and replication |
| Returned in default searches? | If permissions and requested attributes allow | May need to be explicitly requested |

**Practical rule:** To add An to developers, you normally modify `member` on **developers**. Do not write `memberOf=developers` onto user An expecting the server to update the group automatically.

## 2. `member`: Forward Link Stored on the Group Entry

RFC 4519 defines `member` as a **multi-valued attribute holding DNs** of objects in a list or group. For `groupOfNames`, both `cn` and `member` are required attributes.

Example:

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

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an.nguyen,ou=people,dc=example,dc=org
member: uid=lan.tran,ou=people,dc=example,dc=org
```

Key points:

- `member` is **one multi-valued attribute**, not two child entries named member.
- Each value is the **full DN** of a member, which can be a user or another group.
- Values have **no business ordering**.
- DN comparisons depend on LDAP syntax/matching rules, not just `String.equals(...)` in Java.
- When adding/removing one member, use LDAP Modify **ADD/DELETE for a single value** on the group; avoid replacing the entire list.
- Because `groupOfNames.member` is required, removing the last value can be rejected by the server as a schema violation.

### 2.1. Querying Direct Groups

Given An's full DN:

```text
uid=an.nguyen,ou=people,dc=example,dc=org
```

An LDAP filter for direct groups can be:

```text
(&(objectClass=groupOfNames)(member=uid=an.nguyen,ou=people,dc=example,dc=org))
```

This filter searches for **group entries whose `member` contains the full user DN**; it does not read `memberOf` on the user. The filter:

```text
(member=an.nguyen)
```

typically does not match the `groupOfNames` schema because `member` expects a DN, not a bare username.

### 2.2. What Is the Source of Truth?

In many directories using `groupOfNames`, forward `member` is the **membership data edited by clients/administrators**. However, the phrase "source of truth" must be understood in context:

- Another upstream system may manage groups via its own API and sync to LDAP.
- A server may use dynamic filter-based groups rather than storing individual `member` values.
- Some groups use `uniqueMember` or `memberUid` instead of `member`.
- ACLs may prevent a client from reading all forward values.

Therefore, never claim every directory or every group model treats `member` as the sole source of membership.

## 3. `memberOf`: Server-Provided Backlink

`memberOf` describes **the groups to which this entry belongs**. It is convenient for the query "which groups does user An belong to?" because a client can read the user entry instead of searching all group entries.

However, distinguish four things:

- **Presence:** whether the server provides `memberOf` under its active schema/plugins.
- **Freshness:** whether updates to `member` have been reflected in `memberOf`.
- **Completeness:** whether the attribute covers primary groups, nested groups, or other group types.
- **Visibility:** ACLs may restrict reading or searching it.

### 3.1. Why Might memberOf Be Missing?

A user query not returning `memberOf` can happen because:

1. The server does not implement this backlink attribute.
2. OpenLDAP has not enabled the **memberof overlay**, or the overlay does not track that group type.
3. The attribute is an **operational attribute**, omitted when only default user attributes are requested.
4. The bind account lacks read permission for `memberOf`.
5. The user only has a **primary group** in Active Directory.
6. Membership lives in `posixGroup.memberUid` or another schema.
7. Data is still replicating between replicas or the backlink has not updated yet.
8. The user genuinely belongs to no groups under the queried model.

**An absent `memberOf` does not conclusively mean the user belongs to no groups.**

### 3.2. Bidirectional Write and Read Flow

```mermaid
sequenceDiagram
    participant App as Spring LDAP client
    participant Group as Group entry
    participant Server as Server / overlay
    participant User as User entry
    App->>Group: Modify ADD member = An's DN
    Group-->>App: LDAP Modify result
    Server->>User: Maintain/provide memberOf if supported
    App->>User: Search / lookup memberOf
    User-->>App: Readable group DNs
```

The diagram illustrates the logical relationship and **does not guarantee** every server updates the backlink before returning `ModifyResponse`. Some implementations compute links at read time, use internal mechanisms, or exhibit synchronization lag.

### 3.3. Why Not Write memberOf Directly?

`memberOf` can be an **operational attribute**, a **system-only backlink**, or absent from the active schema. A write targeting the user such as the following is usually wrong:

```java
// DO NOT DO THIS: attempting to write the backlink directly onto a user.
ModificationItem wrong = new ModificationItem(
    DirContext.ADD_ATTRIBUTE,
    new BasicAttribute(
        "memberOf",
        "cn=developers,ou=groups,dc=example,dc=org"
    )
);
```

The server may reject it due to permissions, schema, read-only rules, or internal policies. Even if a server permits writing a similarly named field, **there is still no guarantee** group membership actually changed.

To manage membership, target the **forward attribute supported by the server** or the product's official group administration API.

## 4. OpenLDAP: The memberof Overlay Is a Configurable Feature

In OpenLDAP, merely having `groupOfNames.member` **does not by default guarantee** users will have `memberOf`. OpenLDAP provides the **memberof overlay** to maintain the reverse direction.

According to the OpenLDAP Administrator's Guide, by default this overlay typically tracks:

- Group object class `groupOfNames`.
- Forward membership attribute `member`.
- Reverse membership attribute `memberOf` on member entries.

Options vary by version and configuration, so inspect the running directory.

### 4.1. Before and After Enabling the Right Overlay

Without the overlay:

```text
Group developers:
  member = uid=an.nguyen,ou=people,dc=example,dc=org

User An:
  memberOf = [not published by server]
```

Once the overlay is active and has processed the relationship:

```text
Group developers:
  member = uid=an.nguyen,ou=people,dc=example,dc=org

User An:
  memberOf = cn=developers,ou=groups,dc=example,dc=org
```

**Note:** Enabling the overlay after groups already exist may require a corresponding backfill/rebuild procedure. Do not assume the overlay immediately rescans all historical data, and never modify production server configurations just to test this.

### 4.2. memberof and refint Serve Different Purposes

| OpenLDAP mechanism | Problem it solves |
| --- | --- |
| **memberof overlay** | Maintains `memberOf` when forward group membership changes |
| **refint (referential integrity) overlay** | Updates DN references such as `member` after rename/move/delete, per configuration |

A directory with the memberof overlay **without an appropriate refint configuration** can still end up with group `member` values pointing to stale DNs after a user rename. The two features are related, yet **should not be conflated**.

### 4.3. Operational Attributes Must Be Requested Explicitly

OpenLDAP exposes the `memberOf` attribute provided by the overlay as an operational attribute. Request it explicitly when testing:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=ldap-reader,ou=service,dc=example,dc=org" -W \
  -b "uid=an.nguyen,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn uid cn memberOf
```

If it still does not appear, inspect **overlay config, group types, ACLs, backend, and replicas** rather than relying solely on its absence from output.

## 5. Active Directory: memberOf and the Primary Group Exception

In Microsoft Active Directory, `memberOf` is a server-managed backlink. It lists the DNs of groups the object belongs to, yet **does not reflect the user's primary group**.

Example of **read output**, not data to import:

```text
dn: CN=An Nguyen,OU=People,DC=example,DC=org
memberOf: CN=Developers,OU=Groups,DC=example,DC=org
memberOf: CN=Reviewers,OU=Groups,DC=example,DC=org
primaryGroupID: 513
```

`primaryGroupID` contains the RID pointing to the primary group in the AD model. For example, `513` is commonly the RID of Domain Users, though identifying the exact group requires inspecting the actual domain/SID.

### 5.1. The Primary Group Is Not in Ordinary memberOf

A user still has a **primary group** even when `memberOf` does not display that group's DN. Thus, reading only `memberOf` to answer "which groups does this user belong to?" can return an **incomplete** list.

Distinguish:

- `memberOf`: backlink of group links exposed by the server.
- `primaryGroupID`: a separate primary-group relationship in AD.
- `tokenGroups` or SID-resolution mechanisms: may be relevant when computing the full security privilege set, depending on requirements and read permissions.

Never assume a `memberOf` list represents the entire Windows access token or all nested groups.

### 5.2. Nested Groups and AD-Specific Matching

Suppose:

```text
An -> directly belongs to Developers
Developers -> belongs to Engineering
Engineering -> belongs to All-Staff
```

An's standard `memberOf` is not a portable way to obtain the **full transitive closure**. Active Directory offers specialized matching rules such as `1.2.840.113556.1.4.1941` for chained-link queries, which is **not standard portable LDAP** across all servers.

If the application requires nested membership, explicitly define the algorithm/feature and test it against the target server, rather than assuming every group along the path appears directly in `memberOf`.

### 5.3. Not Every Group Grants Security Permissions

An AD group can be a distribution group or a security group. A DN appearing in `memberOf` **is not automatically an authority** the application should trust for granting privileges.

Define group allowlists, scope, group types, role mapping rules, and controls over privileged groups.

## 6. Other Group Schemas That Do Not Use member the Same Way

| Group type | Typical forward attribute | Value | Interaction with memberOf |
| --- | --- | --- | --- |
| `groupOfNames` | `member` | Full DN of user/group | Overlays/backlinks can track it |
| `groupOfUniqueNames` | `uniqueMember` | DN and optional UID per schema | Not tracked automatically if overlay only watches `member` |
| `posixGroup` | `memberUid` | POSIX username, not DN | Does not generate `memberOf` by default |
| Active Directory group | `member` | Linked DN attribute | AD maintains backlinks via its own mechanism |
| Dynamic group | Server-specific filter/rule | Does not necessarily store a DN list | Depends on how the server computes membership |

### 6.1. groupOfUniqueNames

```ldif
dn: cn=security-review,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: security-review
uniqueMember: uid=an.nguyen,ou=people,dc=example,dc=org
```

`uniqueMember` uses the **Name and Optional UID** syntax and is not identical to `member`. If an overlay is configured to watch only `member`, `groupOfUniqueNames` groups will not be tracked as expected.

### 6.2. posixGroup

```ldif
dn: cn=unix-ops,ou=groups,dc=example,dc=org
objectClass: top
objectClass: posixGroup
cn: unix-ops
gidNumber: 2201
memberUid: an.nguyen
```

`memberUid` holds usernames; a search using `(member=uid=an.nguyen,ou=people,...)` will not find this group. POSIX also includes primary group membership via `gidNumber`, which sometimes **does not appear in `memberUid`**.

## 7. Java: Finding Direct Groups via Forward member

Assume Spring Boot is configured as:

```yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "uid=ldap-reader,ou=service,dc=example,dc=org"
    password: "${LDAP_BIND_PASSWORD}"
```

With `ContextSource.base` set to `dc=example,dc=org`, search base `ou=groups` is a **relative DN**; `member` values are normally **full user DNs**.

### 7.1. Service Querying by member=fullUserDn

```java
import java.util.List;
import javax.naming.Name;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class ForwardGroupLookup {

    private final LdapTemplate ldapTemplate;

    public ForwardGroupLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findDirectGroupNames(Name userFullDn) {
        if (userFullDn == null || userFullDn.size() == 0) {
            throw new IllegalArgumentException("userFullDn required");
        }

        LdapQuery groupQuery = query()
            .base("ou=groups")
            .searchScope(SearchScope.SUBTREE)
            .attributes("cn")
            .where("objectClass").is("groupOfNames")
            .and("member").is(userFullDn.toString());

        return ldapTemplate.search(
            groupQuery,
            (AttributesMapper<String>) attributes ->
                (String) attributes.get("cn").get()
        );
    }
}
```

Example invocation inside a method handling `InvalidNameException`:

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

Name userFullDn = new LdapName(
    "uid=an.nguyen,ou=people,dc=example,dc=org"
);

// forwardLookup is an instantiated/injected ForwardGroupLookup.
List<String> groups =
    forwardLookup.findDirectGroupNames(userFullDn);
```

**Explanation:**

1. `base("ou=groups")` searches groups in the branch relative to the base DN.
2. `SearchScope.SUBTREE` includes child group OUs.
3. `attributes("cn")` requests only the needed return attribute.
4. `objectClass=groupOfNames` avoids mixing in other group types.
5. `member=userFullDn` looks up **direct** membership without automatically expanding nested groups.
6. `LdapQueryBuilder` escapes filter values; never concatenate DNs directly into filter strings.

The method returns `cn` for illustration. In real authorization applications, two groups in different OUs can share the same `cn`: use the **group DN or a stable ID** instead of treating `cn` as a global key.

### 7.2. Do Not Guess the User DN

A user might have:

```text
dn: cn=An Nguyen,ou=engineering,ou=people,dc=example,dc=org
uid: an.nguyen
```

If you fabricate `uid=an.nguyen,ou=people,dc=example,dc=org`, querying `member` can return empty because the DN is wrong. **Search for the user to obtain the real DN** or use the DN verified in the authentication context.

Use `LdapNameBuilder`/`Rdn` to construct names when the naming convention is guaranteed; never concatenate RDN strings from raw input containing commas or plus signs and treat the result as a safe DN.

### 7.3. DN Escaping Differs from Filter Escaping

`member` holds a DN value per RFC 4514. When placing that DN inside an LDAP filter, follow **RFC 4515**. Do not write:

```java
// DO NOT DO THIS: concatenating a raw DN into an LDAP filter.
String filter = "(member=" + userFullDn + ")";
```

Characters `\`, `*`, `(`, and `)` carry special meaning in filters. Passing `userFullDn.toString()` to `LdapQueryBuilder.where("member").is(...)` avoids conflating the two escaping layers.

## 8. Java: Reading Server-Published memberOf

If the directory supports `memberOf` appropriately, you can read this attribute directly on the user. The example below **explicitly requests memberOf**, checks the user entry count, and does not attempt to write the backlink.

### 8.1. Class for Reading memberOf

```java
import java.util.ArrayList;
import java.util.List;

import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class ServerMemberOfReader {

    private final LdapTemplate ldapTemplate;

    public ServerMemberOfReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> readPublishedMemberOf(String loginId) {
        if (loginId == null || loginId.isBlank()) {
            throw new IllegalArgumentException("loginId required");
        }

        List<List<String>> matches = ldapTemplate.search(
            query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("memberOf")
                .where("uid").is(loginId),
            (AttributesMapper<List<String>>) attributes -> {
                Attribute memberOf = attributes.get("memberOf");

                if (memberOf == null) {
                    // Cannot tell whether user has no groups,
                    // overlay is missing, ACL blocks it, or primary group only.
                    return List.of();
                }

                List<String> groupDns = new ArrayList<>();
                NamingEnumeration<?> values = memberOf.getAll();

                try {
                    while (values.hasMore()) {
                        groupDns.add((String) values.next());
                    }
                } finally {
                    values.close();
                }

                return List.copyOf(groupDns);
            }
        );

        if (matches.size() != 1) {
            throw new IllegalStateException(
                "Expected exactly one user in LDAP search scope"
            );
        }

        return matches.get(0);
    }
}
```

When the server publishes:

```text
memberOf: cn=developers,ou=groups,dc=example,dc=org
memberOf: cn=reviewers,ou=groups,dc=example,dc=org
```

the method returns a list of two DNs. The order of multi-valued attribute values has no business meaning.

**Key limitation:** If `memberOf` is absent from the response, the code returns an empty list. That only indicates **no backlink was read**, which is insufficient to conclude the user belongs to no groups. For sensitive authorization APIs, model capability/ACL states and define policies for missing attributes.

### 8.2. When Should You Read memberOf?

When the application has verified requirements:

- The server **supports** the attribute, and the feature/overlay has been verified.
- The bind account has permission to read `memberOf`.
- You know whether it covers only direct groups and whether primary-group exceptions apply.
- You have tested adding/removing members, nested membership, and rename/move scenarios.
- Appropriate cache/replication and read-after-write policies are in place.

If you must support multiple directory types, design an adapter or strategy selector per server rather than hardcoding `memberOf` as the sole source for every provider.

### 8.3. Comparing the Two Group-Lookup Approaches

| Criterion | Search `group.member=userFullDn` | Read `user.memberOf` |
| --- | --- | --- |
| Requires backlink feature? | No for standard `groupOfNames` | **Yes** |
| Query target | Group branch | User entry |
| Must know full user DN? | Yes | Can look up user by login ID first |
| Covered group types | Groups in search base using `member` | Relationships published by server |
| ACL dependency | Search/filter groups + read returned fields | Read backlink on user |
| Automatic nested group support? | No | Should not be assumed |
| AD primary group | Cannot be fully inferred from `member` alone | Not in ordinary `memberOf` |
| Portability | Fits `groupOfNames` | Product/overlay dependent |

## 9. Writing Members on the Right Side with LDAP Modify

When adding/removing a user in `groupOfNames`, modify **`member` on the group**, not `memberOf` on the user.

### 9.1. Service Example Using LdapTemplate.modifyAttributes

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;

public final class GroupMembershipWriter {

    private final LdapTemplate ldapTemplate;

    public GroupMembershipWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void addMember(Name groupRelativeDn, Name userFullDn) {
        requireDn(groupRelativeDn, "groupRelativeDn");
        requireDn(userFullDn, "userFullDn");

        ModificationItem addOne = new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("member", userFullDn.toString())
        );

        ldapTemplate.modifyAttributes(
            groupRelativeDn, new ModificationItem[] {addOne}
        );
    }

    public void removeMember(Name groupRelativeDn, Name userFullDn) {
        requireDn(groupRelativeDn, "groupRelativeDn");
        requireDn(userFullDn, "userFullDn");

        ModificationItem removeOne = new ModificationItem(
            DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("member", userFullDn.toString())
        );

        ldapTemplate.modifyAttributes(
            groupRelativeDn, new ModificationItem[] {removeOne}
        );
    }

    private static void requireDn(Name dn, String name) {
        if (dn == null || dn.size() == 0) {
            throw new IllegalArgumentException(name + " required");
        }
    }
}
```

Example DN construction when `ContextSource.base = dc=example,dc=org`:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name groupRelativeDn = LdapNameBuilder
    .newInstance("ou=groups")
    .add("cn", "developers")
    .build();

Name userFullDn = LdapNameBuilder
    .newInstance("dc=example,dc=org")
    .add("ou", "people")
    .add("uid", "an.nguyen")
    .build();

// Inside a method with an injected writer instance:
writer.addMember(groupRelativeDn, userFullDn);
```

**The two DNs serve different roles:** `groupRelativeDn` locates the entry **to modify** relative to `ContextSource`'s base; `userFullDn` is the **full DN value** written into the `member` attribute.

Production code must verify the caller's permissions and use **the user's actual DN** rather than guessing every account has a `uid=...` RDN. Never let clients freely specify an admin group DN and then use a privileged service account to ADD members.

### 9.2. Do Not Replace the Whole member Set When Changing One Value

Avoid doing this:

```java
// Do not use if business logic only wants to add one user:
ModificationItem replaceEntireList = new ModificationItem(
    DirContext.REPLACE_ATTRIBUTE,
    new BasicAttribute("member", userFullDn.toString())
);
```

This command can wipe out other members, especially when multiple clients update the group concurrently. Use `ADD_ATTRIBUTE` and `REMOVE_ATTRIBUTE` with **a single specific value**; a `BasicAttribute("member")` without a value in a REMOVE operation can request deleting **the entire attribute**, which violates the `groupOfNames` schema.

### 9.3. Idempotency, Timeouts, and Schema

| Outcome | Common cause | Handling |
| --- | --- | --- |
| `attributeOrValueExists` on ADD | Member value already exists | Re-read; verify target state |
| `noSuchAttribute` on REMOVE | Value being removed is absent | Reconcile before treating as already-applied |
| `objectClassViolation` | Attempted to remove last member of `groupOfNames` | Do not break schema; use a valid empty-group strategy |
| `insufficientAccessRights` | Bind account lacks permission to edit group | Verify permissions; do not grant excessive privileges |
| `noSuchObject` | Wrong or renamed group DN | Locate the actual group |
| Timeout after Modify | Server may have processed it but response was lost | Re-read forward state before retrying |

A `ModifyRequest` on **a single group entry** can execute multiple `ModificationItem` entries sequentially with the atomicity of an LDAP Modify Operation; there is no automatic multi-entry ACID transaction spanning multiple groups, users, and external databases.

## 10. When member and memberOf Are Temporarily or Structurally Inconsistent

A member-addition workflow can be verified step by step:

```mermaid
flowchart TD
    A["ADD group.member = user DN"] --> B{"LDAP result?"}
    B -->|Timeout| C["Re-read forward member before retry"]
    B -->|Success| D["Search group by member = user DN"]
    D --> E{"Forward membership present?"}
    E -->|No| F["Check ACLs, replica, write error"]
    E -->|Yes| G["If server supports, read user.memberOf"]
    G --> H{"Backlink reflected?"}
    H -->|Yes| I["State consistent at read time"]
    H -->|No| J["Check overlay, ACLs, sync, primary group"]
```

Different scenarios:

- Server has no `memberOf`: forward membership can still be valid.
- OpenLDAP overlay not enabled: you cannot expect users to have the backlink.
- AD primary group: `memberOf` omits the primary group **by design**.
- Replica read lag: the two sides can reflect two different points in time.
- Group DN changed or user moved OUs: old references may need refint/link-maintenance mechanisms.
- Service account lacks ACLs: empty results do not prove data is absent.

**Never write `memberOf` manually to "fix" a missing backlink** without confirming the directory's mechanisms and administrative policies.

## 11. Direct Membership Differs from Nested Membership

Example:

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

An belongs to `developers` **directly**, while the relationship to `all-staff` is **indirect** via a nested group.

| Question | Conclusion |
| --- | --- |
| Which group has `member=An's DN`? | `developers` |
| Which group has `member=developers' DN`? | `all-staff` |
| An's direct `memberOf` (with suitable overlay)? | Typically includes `developers` |
| `memberOf` on the `developers` entry (if supported)? | May include `all-staff` |
| Should we assume An's `memberOf` includes `all-staff`? | **No** |

If the application must expand nested groups, use a dedicated algorithm with a **visited set**, depth limits, cycle protection, timeouts, and read permissions. Never infer full transitive memberships solely from a `memberOf` attribute.

## 12. Spring Data LDAP ODM and Attribute Mapping

A group entry can be mapped to a Java object:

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
    public Set<String> getMemberDns() { return memberDns; }
}
```

Key notes:

1. `@Id Name dn` is the **group's DN**, not the member list.
2. `@Attribute(name="member")` maps a **multi-valued attribute** holding DNs.
3. Using `Set<String>` depends on converters/actual ODM version; test the mapping behavior.
4. Do not assume mutating the collection and calling `repository.save(...)` will always emit **a single-value LDAP ADD/DELETE**. For use cases that only add/remove one member, `LdapTemplate.modifyAttributes(...)` states intent more clearly and avoids replacing the whole set.
5. If the server exposes `memberOf` as an operational/system-only attribute, **do not map it onto a writable entity and save** expecting to alter membership. Use a read-only DTO or an appropriately configured read-only mapping.

Read-only DTO example:

```java
import java.util.List;
import javax.naming.Name;

public record UserMembershipView(
    Name userDn,
    List<String> publishedMemberOfDns
) {}
```

The name `publishedMemberOfDns` emphasizes that these are **the group DNs published by the server**, not necessarily all groups the application needs for authorization.

## 13. Rename/Move and Referential Integrity

Suppose a user moves:

```text
oldDn = uid=an.nguyen,ou=people,dc=example,dc=org
newDn = uid=an.nguyen,ou=alumni,dc=example,dc=org
```

The `developers` group may still retain:

```text
member: uid=an.nguyen,ou=people,dc=example,dc=org
```

if the directory lacks an appropriate DN-reference maintenance mechanism. Querying `member=newDn` will now miss the entry.

### 13.1. What to Check After a Rename

| Scenario | Consequence to verify |
| --- | --- |
| OpenLDAP without matching `refint` | Forward `member` may retain the old DN |
| OpenLDAP with `memberof` but mismatched `refint` | Backlink may fail to resolve stale references |
| OpenLDAP with `refint` tracking `member` | Server/overlay may update DN references |
| AD managed linked attributes | Generally maintains links per AD mechanisms; still verify topology/replication |
| Parent group stores `member=child group DN` | Renaming a child group can affect nested membership |
| App cache/tokens store DN as key | Not automatically updated by the LDAP server |

If you need to track **the same entry** across renames/moves, consider a directory-guaranteed stable ID (`entryUUID`, `objectGUID` where appropriate) and store `currentDn` separately. Never assume DNs are immutable.

### 13.2. When an Operation Times Out

After an ADD or rename times out, you cannot know for sure whether the server applied it. Never retry blindly:

1. Read the current DN and forward membership.
2. Check the stable ID if present and supported.
3. Check whether the replica the application reads from has synchronized.
4. Cross-check `memberOf` only if capability is verified.
5. Perform bounded, idempotent retries to avoid duplicates or accidental reference deletion.

## 14. Security and Authorization

Group data can be mapped to Spring Security authorities. However, **successful password authentication** and **application authorization** are two separate concerns.

A user can bind successfully yet receive no roles if:

- Group `member` still holds the old DN after a rename/move.
- The service account cannot search `ou=groups`.
- `memberOf` is hidden or lacks an overlay.
- The app reads only direct groups while permissions expect nested groups.
- Spring Security mapping fails to recognize group DN/`cn`.
- Caches/tokens still hold data from before the membership change.

**Never grant admin roles based on client-supplied group strings.** Use only groups from a trusted directory and an allowlist policy. Verify caller authorization before using a writer account to modify memberships.

Connection and data security:

- Use LDAPS or StartTLS with verified certificates.
- Read accounts should have only necessary ACLs; write accounts should only edit authorized groups.
- Never log passwords, credentials, personal full DNs, or unnecessary raw filters.
- Rate-limit group edits and audit membership changes.
- When searching groups with dynamic input, use `LdapQueryBuilder`; when constructing DNs, use `LdapNameBuilder`.
- Consider cache TTLs and role refresh policies after group membership changes.

## 15. Cross-Checking with ldapsearch and ldapmodify

The commands below target a **test directory**. `-W` prompts interactively for the password so it stays out of shell history.

### 15.1. Reading Forward member

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=ldap-reader,ou=service,dc=example,dc=org" -W \
  -b "cn=developers,ou=groups,dc=example,dc=org" -s base \
  "(objectClass=*)" dn cn member
```

### 15.2. Reading Backlink memberOf

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=ldap-reader,ou=service,dc=example,dc=org" -W \
  -b "uid=an.nguyen,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn uid memberOf
```

### 15.3. Finding Direct Groups by Full DN

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=ldap-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" \
  "(&(objectClass=groupOfNames)(member=uid=an.nguyen,ou=people,dc=example,dc=org))" \
  dn cn
```

### 15.4. Adding a Member with LDAP Modify

File `add-member.ldif`:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
changetype: modify
add: member
member: uid=mai.le,ou=people,dc=example,dc=org
```

Example command:

```bash
ldapmodify -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=group-writer,ou=service,dc=example,dc=org" -W \
  -f add-member.ldif
```

**Do not write `memberOf` on the user** when adding a member. After MODIFY, verify forward membership first, then the backlink if supported.

## 16. Integration Testing on an Isolated Directory

Unit tests can prove Java code invokes `ADD_ATTRIBUTE member` properly, yet **cannot prove the server has the overlay, ACLs, replication, or primary-group behavior**.

### 16.1. LDIF Fixture

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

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

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an.nguyen,ou=people,dc=example,dc=org
```

The fixture **contains no `memberOf` lines**: that is precisely what we test to see whether the server populates it automatically. If running OpenLDAP, configure the overlay in an isolated test server; if running AD, use a controlled test domain. Bind accounts/ACLs and TLS are configured outside the fixture.

### 16.2. Test Matrix

| Scenario | Expected result |
| --- | --- |
| `groupOfNames` has `member` without overlay | Forward search finds it; `memberOf` may be absent |
| OpenLDAP `memberof` overlay active | ADD/REMOVE `member` updates backlinks per config |
| Requesting only default user attributes | Operational `memberOf` may not be returned |
| Account lacks read permission on `memberOf` | Must not conclude user belongs to no groups |
| ADD Lan to developers | Both An and Lan appear in forward `member` |
| REMOVE Lan from developers | An remains; Lan's backlink updates if server supports it |
| ADD Lan a second time | Duplicates handled cleanly; no duplicate values produced |
| Group uses `uniqueMember` | Not confused with `member` |
| Group uses `posixGroup.memberUid` | Query username per schema |
| User belongs to group via nesting | Direct membership differs from transitive |
| AD primary group | Ordinary `memberOf` does not list the primary group |
| Rename/move user | Evaluate `refint`/link maintenance and old/new DNs |
| Child group DN changed | Parent group, backlinks, and caches are reconciled |
| ACL error when editing `member` | Unauthorized writer cannot change the group |
| Untrusted TLS certificate | Client rejects without disabling verification |
| Timeout after MODIFY | Re-read forward state before retrying |
| Two replicas return different data | Do not mistake stale reads for lost updates |

### 16.3. Unit Test Verifying Writes Target the Right Side

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

import javax.naming.Name;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import javax.naming.ldap.LdapName;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.mockito.Mockito;
import org.springframework.ldap.core.LdapTemplate;

class GroupMembershipWriterTest {

    @Test
    void addTargetsMemberOnGroup() throws Exception {
        LdapTemplate template = Mockito.mock(LdapTemplate.class);
        GroupMembershipWriter writer =
            new GroupMembershipWriter(template);

        Name group = new LdapName("cn=developers,ou=groups");
        Name user = new LdapName(
            "uid=lan.tran,ou=people,dc=example,dc=org"
        );

        writer.addMember(group, user);

        ArgumentCaptor<ModificationItem[]> captor =
            ArgumentCaptor.forClass(ModificationItem[].class);

        verify(template).modifyAttributes(eq(group), captor.capture());

        ModificationItem[] changes = captor.getValue();
        assertEquals(1, changes.length);
        assertEquals(
            DirContext.ADD_ATTRIBUTE,
            changes[0].getModificationOp()
        );
        assertEquals("member", changes[0].getAttribute().getID());
        assertEquals(
            user.toString(),
            changes[0].getAttribute().get()
        );
    }
}
```

This test proves **application code edits `member` on the group**. Server-side updates to `memberOf` must be verified with integration tests.

## 17. Common Mistakes

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Group has `member`, user shows no `memberOf` | Missing overlay, operational attr not requested, or ACLs | Explicitly request `memberOf` and inspect server |
| `memberOf` misses some groups | AD primary group, nested groups, different schema, ACLs | Clarify required membership scope |
| Writing `memberOf` is rejected | System-only backlink or schema disallows it | Modify forward `member` instead |
| Role disappears after changing user DN | Group `member` holds stale DN | Check `refint` and caches |
| Enabled `memberof` after groups existed; backlinks missing | Pre-overlay data not rebuilt | Run backfill per admin procedures |
| `posixGroup` missing from `memberOf` | `memberUid` stores username, not full DN | Query according to POSIX schema |
| Sees `developers` but not `all-staff` | Nested membership not expanded | Handle nested groups separately |
| Token keeps old role after group change | Cache/session/replication not updated | Check TTL and token refresh |
| `member` query returns empty | Wrong DN, base/scope/filter, or ACLs | Use real DN and proper query builder |
| Two groups with same `cn` confused | `cn` is not a global ID | Use group DN or stable ID |
| Group ADD wipes other members | Used `REPLACE_ATTRIBUTE` | ADD/REMOVE a single value |
| Removing last member of `groupOfNames` fails | `member` attribute is required | Follow schema rules |
| Query fails on special characters | Concatenated DN straight into filter | Distinguish RFC 4514 and RFC 4515 |
| Bind succeeds but group read fails | Group read/search permissions differ from bind | Health-probe the actual capability |

## 18. Self-Check Exercises

Suppose:

```text
User An:
  dn: uid=an,ou=people,dc=example,dc=org

Group A:
  dn: cn=team-a,ou=groups,dc=example,dc=org
  member: uid=an,ou=people,dc=example,dc=org

Group B:
  dn: cn=team-b,ou=groups,dc=example,dc=org
  member: cn=team-a,ou=groups,dc=example,dc=org
```

**Question A.** To add user Lan to `team-a`, which attribute on which entry should be modified?

**Question B.** `memberOf` is not visible on An. Can you conclude An does not belong to `team-a`?

**Question C.** An's `memberOf` shows `team-a` but not `team-b`. Is this necessarily a bug?

**Question D.** OpenLDAP has the `memberof` overlay enabled, yet `refint` is not configured. Why can moving a user's OU still break group lookups?

**Question E.** An AD user has `primaryGroupID`. Why might `memberOf` omit one group?

**Question F.** Does `posixGroup.memberUid` expect a username or a full DN?

**Question G.** Why should you avoid `REPLACE` on the entire `member` attribute when adding just one person?

**Question H.** What risk arises if an API lets callers pass any group DN and uses a privileged writer account?

**Question I.** When `memberOf` is missing in a default search, what should you inspect?

**Question J.** After an ADD member operation times out, what should you do before retrying?

### Suggested Answers

- **A:** ADD **Lan's full DN** to `member` on the `team-a` entry.
- **B:** No. The server may not provide backlinks, ACLs may hide it, or the operational attribute was not requested.
- **C:** No. `team-b` is an indirect group; standard `memberOf` reflects direct groups.
- **D:** `memberof` maintains the reverse direction, whereas forward DN references after rename/move require `refint`/link maintenance.
- **E:** The primary group referenced by `primaryGroupID` does not appear in ordinary `memberOf`.
- **F:** A POSIX username, not a full DN.
- **G:** `REPLACE` can drop members added concurrently by another actor; ADD exactly one value.
- **H:** Privilege escalation, such as adding oneself to an admin group; enforce authorization and allowlists.
- **I:** Explicitly request `memberOf`, check plugins/overlays, ACLs, group schema, and replicas.
- **J:** Re-read forward `member`, verify state, and only then perform a bounded/idempotent retry.

## 19. Key Takeaways

- **`member` is the forward group → member relationship**, defined in the `groupOfNames` schema.
- **`memberOf` is a reverse view that a directory may provide**, not a universal attribute guaranteed across all LDAP servers.
- OpenLDAP may require the **memberof overlay**; **`memberof` and `refint` serve different functions**.
- Active Directory maintains backlinks, yet **`memberOf` excludes the primary group** and is not automatically a list of all nested groups.
- When adding or removing users in a group, **write `member` on the group** via LDAP Modify; **do not write `memberOf`** as an active input field.
- Querying groups via `member=fullUserDn` and reading `memberOf` are two perspectives with distinct boundaries; both depend on ACLs, schema, and replication.
- Authorization decisions require reliable group mapping, TLS, integration testing, auditing, and reconciliation on DN changes.

## References

1. [RFC 4519 — LDAP: Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html) — `member`, `groupOfNames`, `uniqueMember`.
2. [OpenLDAP Administrator's Guide — Member Of Overlay](https://www.openldap.org/doc/admin26/overlays.html) — `memberof` as an operational attribute requiring explicit request.
3. [OpenLDAP Administrator's Guide — Referential Integrity](https://www.openldap.org/doc/admin26/overlays.html) — `refint` and DN reference management.
4. [Microsoft Learn — Attribute memberOf (MS-ADA2)](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-ada2/cc24555b-61c7-49a2-9748-167b8ce5a512) — backlink and primary group exception.
5. [RFC 2307 — Using LDAP as a Network Information Service](https://www.rfc-editor.org/rfc/rfc2307.html) — `posixGroup` and `memberUid`.
6. [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html) — `search`, `lookup`, and `modifyAttributes`.
7. [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html) — `LdapQueryBuilder`.
8. [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — repositories/ODM.
9. [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html) — LDAP group authority mapping.
10. [RFC 4514 — Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html) and [RFC 4515 — Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html).
