# Nested Groups and Cycle Control During Traversal in Spring Data LDAP

In LDAP, a **group entry** can list DNs that are considered members. Enterprise directory systems usually do not assign every employee directly to every permission group: instead, `backend` and `frontend` belong to `engineering`, and the application asks **whether Alice is a member of `engineering` through child groups?**

With **Spring Data LDAP**, repositories and `LdapTemplate` help read entries and attributes. However, **transitive membership does not arise automatically just because an entity has a `member` attribute**. How nested groups are interpreted depends on the schema, organizational conventions, and directory capabilities. If groups reference each other in a circle, a naive traversal algorithm can loop infinitely, overloading LDAP or leading to wrong authorization decisions.

This lesson models groups as a **directed graph**, explains using a `visited` set, distinguishes **revisiting a node** from a **true cycle**, provides a safe traversal example in Java/Spring LDAP, and discusses capabilities specific to Active Directory.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **direct** membership from **indirect** membership across multiple groups.
- Read LDIF using `groupOfNames`/`member`, `groupOfUniqueNames`/`uniqueMember`, and understand differences from `posixGroup`/`memberUid`.
- Represent nested groups as a directed graph, identifying paths, cycles, and shared-subgroup structures.
- Use BFS/DFS with a **visited set** to avoid infinite loops and avoid querying the same group multiple times.
- Apply a **recursion stack** or DFS states to report **true cycles** without confusing them with diamond graphs.
- Bound depth, group/edge counts, and query counts; handle insufficient permissions or indeterminate membership using a **fail-closed** principle.
- Implement an illustrative resolver using `LdapTemplate`, compare it with Microsoft Active Directory's native transitive membership query, and write integration tests.

## 2. Group Model: Membership Relationships Are Edges in a Graph

Suppose the directory has naming context `dc=example,dc=org`, users under `ou=people`, and groups under `ou=groups`:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=alice
│   └── uid=bob
└── ou=groups
    ├── cn=engineering
    ├── cn=backend
    └── cn=frontend
```

The DN tree represents **entry locations**; membership relationships are **references between DNs**:

```mermaid
flowchart TD
    E["Group engineering"] --> B["Group backend"]
    E --> F["Group frontend"]
    B --> A["User alice"]
    F --> U["User bob"]
    B --> E
```

From this:

- Alice is a **direct** member of `backend` but an **indirect** member of `engineering`.
- Bob is a direct member of `frontend` and an indirect member of `engineering`.
- `engineering → backend → engineering` forms a **cycle**. If an algorithm keeps recursing along `member` without tracking already-visited groups, it can run indefinitely.
- Membership relationships **do not have to match parent–child DN structure**: `cn=backend` and `cn=engineering` can be sibling entries under `ou=groups` and still contain each other via `member`.

LDAP groups do not always form a tree; when nested groups exist, treat this structure as a **graph**.

## 3. Three Common Group Representations

| Group type | Typical membership attribute | Member values | Key note |
| --- | --- | --- | --- |
| `groupOfNames` | `member` | DN of a user or group | `member` is a `MUST` attribute in the standard schema; a group generally cannot be completely empty under this schema. |
| `groupOfUniqueNames` | `uniqueMember` | DN, optionally with an optional UID per NameAndOptionalUID syntax | Do not blindly swap `uniqueMember` with `member`; handle its specific syntax. |
| `posixGroup` | `memberUid` | Usually a **uid string**, not a DN | Cannot be traversed as DN links without a dedicated mapping convention. |

In many systems, `groupOfNames` and `groupOfUniqueNames` describe only **direct membership**. They do not require the server to automatically compute indirect members. Supporting nested groups via special filters, `memberOf` backlinks, or plugins depends on **the directory provider and configuration**.

### 3.1. Sample LDIF with `groupOfNames`

Suppose the OUs and both users Alice and Bob already exist with the appropriate `inetOrgPerson` schema. The following group entries describe the **final state** of the example:

```ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: engineering
member: cn=backend,ou=groups,dc=example,dc=org
member: cn=frontend,ou=groups,dc=example,dc=org

dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: backend
member: uid=alice,ou=people,dc=example,dc=org
member: cn=engineering,ou=groups,dc=example,dc=org

dn: cn=frontend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: frontend
member: uid=bob,ou=people,dc=example,dc=org
```

This example **intentionally contains a cycle**. Some directories have referential integrity policies or plugins that forbid creating a member referencing a non-existent entry; when seeding fixtures, create groups with valid initial members first, then add the `backend → engineering` edge with a Modify operation. Do not assume every server accepts bulk LDIF imports in arbitrary order.

**Important:** the `member` attribute stores a **DN**, not the display name `cn` and not a bare `uid`. The string `"alice"` is not equivalent to `uid=alice,ou=people,dc=example,dc=org`.

### 3.2. Group Name Differs from Group Type

An entry `cn=backend,ou=groups,...` is only a group if its schema/object class confirms it under the active model. Never conclude a DN is a group merely because it resides under `ou=groups` without **checking `objectClass`**; for instance, a service might place another kind of entry in the same OU if the schema permits.

## 4. Direct Members vs. Effective Members

Given a graph \(G=(V,E)\), each node is a group or principal; an edge \(g \rightarrow x\) means group `g` contains `x`'s DN in its `member` attribute.

- **Direct membership**: a direct edge \(g \rightarrow u\) exists.
- **Effective/transitive membership** per application convention: a path \(g \rightarrow g_1 \rightarrow \dots \rightarrow u\) exists through groups.
- **Cycle**: a path through groups leads back to a group already on the **currently traversed path**.

Example:

```text
engineering -> backend -> alice
engineering -> frontend -> bob
backend     -> engineering   (cycle)
```

The business conclusion may be `alice ∈ effectiveMembers(engineering)` and `bob ∈ effectiveMembers(engineering)`. However, this is a **transitive membership rule defined by the application**; not every directory lets you test it natively with an equality filter on `member`.

### 4.1. Why One Equality Query Is Not Enough

```ldap
(&(objectClass=groupOfNames)(member=uid=alice,ou=people,dc=example,dc=org))
```

The filter above can find `backend`, because `backend` contains Alice's DN **directly**. It will not automatically find `engineering` if `engineering` only contains `backend`'s DN. To find ancestor groups, the application must trace relationships further or use a server-supported transitive membership mechanism.

## 5. Two Classic Bugs When Traversing Nested Groups

### 5.1. Unbounded Recursion

```java
// WRONG illustration: no visited set, no limits.
boolean containsUser(Group group, String userDn) {
    for (String memberDn : group.getMemberDns()) {
        if (memberDn.equals(userDn)) {
            return true;
        }
        if (isGroup(memberDn)
                && containsUser(loadGroup(memberDn), userDn)) {
            return true;
        }
    }
    return false;
}
```

In the cycle `engineering → backend → engineering`, if the target is not encountered before looping back, recursion continues endlessly. Consequences include `StackOverflowError`, unbounded LDAP searches/lookups, and resource exhaustion.

### 5.2. Checking Only Group Name Collisions

Do not use `cn` as a unique identifier. Two groups can share the name `developers` in two different OUs:

```text
cn=developers,ou=internal,ou=groups,dc=example,dc=org
cn=developers,ou=partners,ou=groups,dc=example,dc=org
```

If you call `visited.add("developers")`, the algorithm can conflate two distinct entries and miss members. Track the **structurally parsed full DN** or a durable entry identifier provided by the server.

## 6. BFS/DFS with a `visited` Set: Stops Loops, Does Not Prove a Cycle

Two common approaches are:

- **BFS (Breadth-First Search):** uses a `queue`, exploring groups closest to the root first before expanding outward. Convenient for finding short membership paths and avoiding deep recursion.
- **DFS (Depth-First Search):** uses a stack or recursion, descending branch by branch. Can add a set of nodes **currently on the active path** to detect true cycles.

To guarantee termination on a finite graph, keep a `visited` set for groups:

```text
queue <- [rootGroup]
visited <- {}

while queue is not empty:
    group <- dequeue from queue
    if group in visited: continue
    add group to visited
    read member DNs of group
    if member DN == target DN: return true
    if member is a group: enqueue member

return false
```

**Mark a group as visited only after properly normalizing its identifier**, and evaluate each group at most once per traversal. For groups with many members, also cap the number of **edges** inspected; `visited` alone does not stop a single group with millions of `member` values.

### 6.1. A Diamond Graph Is Not a Cycle

```mermaid
flowchart TD
    A["group A"] --> B["group B"]
    A --> C["group C"]
    B --> D["group D"]
    C --> D
```

BFS reaches D through B, and later encounters D again through C. D is already in `visited`, yet **this is not a cycle**, because there is no path returning to any ancestor node.

Therefore:

- `visited` **skips redundant work** and prevents infinite loops when cycles exist.
- To **accurately report a cycle**, you must know which groups are currently on the **active DFS path** (recursion stack), rather than concluding a cycle merely from seeing an already-visited node.

### 6.2. Three-State DFS for Cycle Detection

A cycle-diagnostic algorithm can assign each group one of three states:

| State | Meaning |
| --- | --- |
| `WHITE` | Not yet visited. |
| `GRAY` | Currently on the active DFS branch. |
| `BLACK` | Finished traversing all reachable child groups. |

Pseudocode:

```text
dfs(group):
    if state[group] == GRAY: CYCLE detected
    if state[group] == BLACK: return

    state[group] = GRAY
    for each childGroup of group:
        dfs(childGroup)
    state[group] = BLACK
```

Encountering an edge to a `GRAY` node is a **back edge** indicating a cycle. Encountering a `BLACK` node may simply be a shared branch like D in a diamond graph. Use DFS when **auditing/visualizing group structure**, while visited-set BFS is usually sufficient when the goal is simply **finding members** and preventing loops.

## 7. Designing a Safe Resolver Before Writing Code

A production system should define a **traversal contract** rather than guessing across arbitrary DNs in the directory:

1. **Data source:** groups under `ou=groups,dc=example,dc=org`, of class `groupOfNames` using the `member` attribute containing DNs.
2. **Check target:** user DN determined from an **authenticated login session**, never an arbitrary DN passed freely by an HTTP request.
3. **Scope:** valid principals under `ou=people,dc=example,dc=org`; nested groups under `ou=groups`. This rule is an **example policy**, not a mandatory LDAP standard.
4. **Loop protection:** visited groups are recorded in `Set<LdapName>`; never re-read them.
5. **Cost bounds:** bound depth, group count, edge count, and LDAP timeouts. When limits are exceeded, the result is **indeterminate**, never silently returning "not a member" as a definitive answer.
6. **Failure policy:** missing read permissions, invalid DNs, non-conforming group schemas, or an unavailable directory must make the operation **fail in a controlled manner**. When used for authorization, never grant access on an indeterminate result.
7. **Performance:** each group typically requires a lookup; large graphs need caches with explicit expiration policies, optimized read paths, or server-side evaluation if supported.

This example intentionally **does not** concatenate raw user strings into filters. It parses DNs into `LdapName`, checks the allowed subtrees, and uses `LdapTemplate.lookup` per group.

## 8. Java Example: BFS Finding Effective Members with `LdapTemplate`

The illustrative code below uses Java 17 and Spring LDAP. It takes the **full DN** of the root group and the authenticated principal, because LDAP `member` stores full DNs. With `spring.ldap.base=dc=example,dc=org`, before calling `LdapTemplate`, it strips the configured suffix to obtain a **relative DN**.

In `NestedGroupMembershipResolver.java`:

```java
package com.example.directory;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import javax.naming.Name;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.ldap.LdapName;
import javax.naming.InvalidNameException;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class NestedGroupMembershipResolver {
    private static final LdapName ROOT =
            parseDn("dc=example,dc=org");
    private static final LdapName GROUPS =
            parseDn("ou=groups,dc=example,dc=org");
    private static final LdapName PEOPLE =
            parseDn("ou=people,dc=example,dc=org");

    private static final int MAX_DEPTH = 12;
    private static final int MAX_GROUPS = 1_000;
    private static final int MAX_EDGES = 10_000;

    private final LdapTemplate ldapTemplate;

    public NestedGroupMembershipResolver(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public boolean isEffectiveMember(
            String rootGroupFullDn,
            String authenticatedUserFullDn) {

        LdapName rootGroup = parseDn(rootGroupFullDn);
        LdapName user = parseDn(authenticatedUserFullDn);

        if (!rootGroup.startsWith(GROUPS) || !user.startsWith(PEOPLE)) {
            throw new IllegalArgumentException(
                    "Group or user lies outside the allowed LDAP branch");
        }

        ArrayDeque<PendingGroup> queue = new ArrayDeque<>();
        Set<LdapName> visited = new HashSet<>();
        queue.addLast(new PendingGroup(rootGroup, 0));
        int edges = 0;

        while (!queue.isEmpty()) {
            PendingGroup current = queue.removeFirst();
            if (!visited.add(current.dn())) {
                continue; // Already read this group: avoid loops and redundant lookups.
            }
            if (visited.size() > MAX_GROUPS) {
                throw new IllegalStateException(
                        "Exceeded maximum number of groups to traverse");
            }

            for (String memberValue : readGroupMembers(current.dn())) {
                if (++edges > MAX_EDGES) {
                    throw new IllegalStateException(
                            "Exceeded maximum number of membership edges");
                }

                LdapName member = parseDn(memberValue);
                if (!member.startsWith(ROOT)) {
                    throw new IllegalStateException(
                            "Membership relationship crosses permitted naming context");
                }
                if (member.equals(user)) {
                    return true; // Found principal along a valid path.
                }
                if (member.startsWith(GROUPS)) {
                    if (current.depth() >= MAX_DEPTH) {
                        throw new IllegalStateException(
                                "Exceeded maximum nested group depth");
                    }
                    queue.addLast(
                            new PendingGroup(member, current.depth() + 1));
                }
                // Other members do not belong to the group branch of this model.
            }
        }
        return false; // Exhausted the permitted graph without finding the user.
    }

    private List<String> readGroupMembers(LdapName groupFullDn) {
        // LdapTemplate has ContextSource base = dc=example,dc=org.
        Name relativeDn = groupFullDn.getSuffix(ROOT.size());
        return ldapTemplate.lookup(
                relativeDn,
                new String[] { "objectClass", "member" },
                (AttributesMapper<List<String>>) attrs -> {
                    if (!hasObjectClass(attrs, "groupOfNames")) {
                        throw new IllegalStateException(
                                "Referenced DN is not a groupOfNames");
                    }
                    Attribute member = attrs.get("member");
                    if (member == null || member.size() == 0) {
                        // Under standard groupOfNames schema, member is MUST.
                        throw new IllegalStateException(
                                "Group is missing the member attribute");
                    }
                    List<String> values = new ArrayList<>();
                    NamingEnumeration<?> all = member.getAll();
                    try {
                        while (all.hasMore()) {
                            values.add(String.valueOf(all.next()));
                        }
                    } finally {
                        all.close();
                    }
                    return List.copyOf(values);
                }
        );
    }

    private static boolean hasObjectClass(Attributes attrs, String expected)
            throws NamingException {
        Attribute classes = attrs.get("objectClass");
        if (classes == null) {
            return false;
        }
        NamingEnumeration<?> values = classes.getAll();
        try {
            while (values.hasMore()) {
                if (expected.equalsIgnoreCase(
                        String.valueOf(values.next()))) {
                    return true;
                }
            }
            return false;
        } finally {
            values.close();
        }
    }

    private static LdapName parseDn(String dn) {
        if (dn == null || dn.isBlank()) {
            throw new IllegalArgumentException("DN must not be blank");
        }
        try {
            return new LdapName(dn);
        } catch (InvalidNameException ex) {
            throw new IllegalArgumentException("DN has invalid syntax", ex);
        }
    }

    private record PendingGroup(LdapName dn, int depth) { }
}
```

**Explanation of design decisions:**

- `visited` stores `LdapName`, rather than `cn` or ad-hoc `toLowerCase()` strings. `LdapName` understands RDN components and DN escaping. Even so, Java-side comparison **does not completely replace the directory's matching rules/canonical identity** when aliases, referrals, or server-specific DN forms are involved.
- `getSuffix(ROOT.size())` extracts the DN portion **relative to `dc=example,dc=org`** using `LdapName` component order, avoiding manual string slicing.
- `readGroupMembers` enforces both `objectClass` and `member`. If a DN under `ou=groups` is not a `groupOfNames`, the code **refuses** to treat it as a valid group.
- BFS uses `PendingGroup` to track depth. When encountering a cycle, any group already in `visited` is skipped so the algorithm **terminates**.
- `MAX_DEPTH`, `MAX_GROUPS`, and `MAX_EDGES` are **illustrative bounds** that must be tuned to real directory topology, timeouts, and SLAs. An incomplete traversal must never be treated as proof that a user does not belong to a group.
- LDAP exceptions thrown by `lookup` are **never caught and converted to `true`**. The authorization layer must treat indeterminate outcomes as **deny access** and record proper diagnostics.

**Scope limitation of this example:** all nested groups must reside under `ou=groups` and use `groupOfNames.member`. If the directory stores groups in other OUs, uses `groupOfUniqueNames`, aliases, or cross-domain DNs, build a dedicated DN/provider resolution mechanism rather than using this code as-is and assuming complete coverage.

### 8.1. Obtaining the User DN from a Trusted Source

`authenticatedUserFullDn` **must not** be taken raw from a query parameter such as `?userDn=...` to grant permissions to the caller. It must come from the authenticated identity (for instance, after an LDAP user bind) or be authorized according to business rules.

At the same time, because the code matches DNs against `member` values, it **does not automatically prove the user entry still exists or is enabled**. If business logic relies on user existence/status, verify it against a trusted source, especially when the directory does not enforce referential integrity on `member`.

### 8.2. Notes on Depth and Early Return

When the target user DN is found, the method returns `true` without exploring remaining branches. This fits the question **"does at least one valid membership path exist?"**. However, if the application requirement is **full graph auditing**, you must continue traversing all branches and report every issue rather than returning early.

If you need to strictly separate **FOUND / NOT_FOUND / INDETERMINATE**, define a dedicated result type or let exceptions represent `INDETERMINATE` as in this example. In authorization logic, there is never a valid reason to turn LDAP errors, limit overruns, or unresolved cycles into granted access.

## 9. Can You Use a Spring Data LDAP Repository?

Yes. Repositories are very convenient for **CRUD or looking up a specific group**:

```java
package com.example.directory;

import java.util.Set;
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=groups",
    objectClasses = {"top", "groupOfNames"}
)
public class DirectoryGroup {
    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String name;

    @Attribute(name = "member")
    private Set<String> memberDns;

    protected DirectoryGroup() { }
    public Name getDn() { return dn; }
    public String getName() { return name; }
    public Set<String> getMemberDns() { return memberDns; }
}
```

In a separate repository file:

```java
package com.example.directory;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryGroupRepository
        extends LdapRepository<DirectoryGroup> {
    List<DirectoryGroup> findByName(String name);
}
```

However:

- `@Attribute(name="member")` only maps the attribute to Java data; it **does not recursively load child groups**.
- `findByName(...)` queries the **Java property `name`**; it does not magically behave as an "all ancestor groups" query.
- A group can have many `member` values; test collection mapping/converters and schema behavior on the actual provider.
- Repository `save(...)` does not replace cycle checks, versioning, or ACL enforcement when writing memberships.

When graph queries need explicit control over scope, returned attributes, errors, and bounds, using `LdapTemplate` as in section 8 or a dedicated service can be easier to govern than relying on many derived query methods.

### 9.1. Finding Direct Parent Groups

To find `groupOfNames` entries whose `member` equals a specific DN, use the query builder with safely encoded values:

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

String fullMemberDn = "uid=alice,ou=people,dc=example,dc=org";
LdapQuery directParents = query()
        .base("ou=groups")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("groupOfNames")
        .and("member").is(fullMemberDn);
```

`.is(fullMemberDn)` performs **LDAP filter escaping**, which differs from **DN escaping** when building RDNs. Search results (using a mapper returning DNs) yield **direct parent groups**; to compute **all ancestor groups**, iteratively look up parent groups with a similar visited mechanism, or use server-side capabilities if available.

## 10. Active Directory and Server-Side Nested Member Lookup

Microsoft Active Directory Domain Services provides a **dedicated matching rule** `LDAP_MATCHING_RULE_IN_CHAIN` with OID:

```text
1.2.840.113556.1.4.1941
```

This is an **extended matching rule** that performs chained DN relationship evaluation across supported linked attributes in Active Directory. Illustrative example in AD DS:

```ldap
(member:1.2.840.113556.1.4.1941:=CN=Alice,CN=Users,DC=example,DC=org)
```

This filter can be used to find groups where Alice is a direct or indirect member via `member`, where supported by schema/server. An alternative on the user entry side is:

```ldap
(memberOf:1.2.840.113556.1.4.1941:=CN=Engineering,OU=Groups,DC=example,DC=org)
```

**Do not treat this as portable syntax for OpenLDAP, ApacheDS, or arbitrary LDAP servers.** Nor should you assume every membership type in AD (such as primary groups) is completely reflected by `memberOf` or this rule; verify the actual provider behavior, group types, and security principal resolution.

If your application uses AD DS:

1. Verify server version/policies and which attributes support the matching rule.
2. Build filters using an API that **escapes literals** per RFC 4515; **never** concatenate raw DNs from requests into filter strings.
3. Verify search scope, referrals, and ACLs.
4. Compare results against fixtures containing multiple nesting levels and cycles; do not generalize from a single example.
5. For critical authorization, explicitly decide how to handle primary groups, security vs. distribution groups, cross-domain/forest groups, and replication state.

A server-side matching rule can avoid multiple client round-trips, yet **does not make every authorization check portable or exhaustive** across directories.

## 11. Performance, Consistency, and Security

### 11.1. Preventing Graph Traversal Overload

With \(V\) groups and \(E\) traversed membership edges, a well-designed visited-set BFS/DFS performs roughly \(O(V+E)\) work **on the client side**, yet **network** cost includes one or more LDAP lookups/searches per group. If groups have many members, the volume of data transferred over the network can be substantial.

Practical measures:

- Bound **naming context/base**, depth, group count, and total member DNs read.
- Request only `objectClass` and `member` when looking up a group; do not fetch all attributes.
- Configure appropriate query timeouts and result limits. A `lookup` of a single entry with many `member` values can still return a huge attribute; check server-specific limits or range-retrieval mechanisms.
- Optimize with membership caches or parent-group indexes **with clear TTL/invalidation policies**. Stale caches can grant privileges long after a user is removed from a group.
- If the directory offers a verified transitive membership feature, consider server-side evaluation instead of N+1 lookups.

### 11.2. No Default Consistent Snapshot

LDAP lookups during a single BFS traversal occur **at different points in time**. If an administrator modifies memberships mid-traversal, the client may observe a mix of different states.

Example:

```text
T1: Reader sees engineering -> backend
T2: Admin removes Alice from backend
T3: Reader reads backend from an un-updated replica
T4: Reader concludes Alice still belongs to engineering
```

An algorithm with a visited set prevents infinite loops; it is **not a transaction** or snapshot isolation. Systems making authorization decisions requiring strong consistency must design around server models, synchronization mechanisms, and policy evaluation accordingly.

### 11.3. Dangerous Authorization Mistakes

1. **Trusting client-supplied DNs.** A caller could submit another account's DN to probe or claim permissions.
2. **Swallowing LDAP errors and returning true.** Network/ACL failures never prove membership; never allow access by default.
3. **Matching groups by bare `cn`.** Different OUs can share identical group names.
4. **Unbounded traversal.** Graphs with cycles or huge fan-out can exhaust connections and disrupt APIs.
5. **Assuming `memberOf` is always available.** In many directories, it is a plugin/server-maintained backlink, not an automatic attribute of every `groupOfNames`.
6. **Caching permissions for too long.** When a user is removed from a group, membership caches must expire/invalidate within revocation SLAs.
7. **Treating a cycle as a reason to grant access.** An A↔B cycle does not itself contain a user; a path from the group to the principal's DN must actually exist.

## 12. Integration Testing Against a Directory

Unit tests can verify BFS logic on an in-memory mock graph, but only **integration tests** against a directory validate `member` mapping, DN syntax, schema, ACLs, and real query semantics.

Prepare fixtures:

- `engineering` contains `backend` and `frontend`.
- `backend` contains Alice and references `engineering` back to form a cycle.
- `frontend` contains Bob.
- `charlie` exists under `ou=people` without belonging to any group.
- An additional **diamond** structure: `A → B`, `A → C`, `B → D`, `C → D` with no cycle.

Test scenarios:

| Case | Expected result |
| --- | --- |
| Alice is a direct member of `backend`. | `true`. |
| Alice is an indirect member of `engineering`. | `true`. |
| Bob is an indirect member of `engineering`. | `true`. |
| Charlie has no membership path to `engineering`. | `false` after exhausting the valid graph. |
| `engineering → backend → engineering` forms a cycle. | BFS **terminates** without infinite lookups. |
| Diamond graph has two paths to D. | D is processed only once; not falsely reported as a cycle. |
| Depth/group/edge limit exceeded. | **Indeterminate/error** result; no access granted. |
| Malformed member DN or group missing `member`. | Data/schema error reported rather than returning a false success. |
| Account lacks read permission on a child group. | Access denied due to insufficient membership evidence. |
| Data changes during traversal. | Verify sync/cache policy; do not assume snapshot isolation. |

### 12.1. JUnit 5 Example with Cyclic Fixture

```java
package com.example.directory;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class NestedGroupMembershipIT {
    @Autowired NestedGroupMembershipResolver resolver;

    private static final String ENGINEERING =
            "cn=engineering,ou=groups,dc=example,dc=org";
    private static final String BACKEND =
            "cn=backend,ou=groups,dc=example,dc=org";
    private static final String ALICE =
            "uid=alice,ou=people,dc=example,dc=org";
    private static final String BOB =
            "uid=bob,ou=people,dc=example,dc=org";
    private static final String CHARLIE =
            "uid=charlie,ou=people,dc=example,dc=org";

    @Test
    @Timeout(10)
    void findsNestedMembersEvenWhenGroupsContainCycle() {
        assertTrue(resolver.isEffectiveMember(BACKEND, ALICE));
        assertTrue(resolver.isEffectiveMember(ENGINEERING, ALICE));
        assertTrue(resolver.isEffectiveMember(ENGINEERING, BOB));
        assertFalse(resolver.isEffectiveMember(ENGINEERING, CHARLIE));
    }
}
```

This test assumes the directory has loaded the fixture and `spring.ldap.base=dc=example,dc=org`. Use `@Timeout` to prevent hung tests if traversal misbehaves; the 10-second limit is illustrative and should be tuned to CI speed. **Never** run tests that create cycles or write memberships against a production directory.

### 12.2. Testing Race Conditions and Invalid Data

Simulate a scenario where an administrator concurrently modifies membership edges while the API is traversing. Expectations must align with the system's **consistency contract**: if eventual consistency is acceptable, a defined lag window may be tolerated; if sensitive permissions demand immediate effect, multi-step reads across replicas may be insufficient.

For a DFS-based cycle detector, write dedicated tests proving:

- `A → B → A` is detected as a cycle.
- `A → B → D` and `A → C → D` are **not** reported as a cycle.
- A self-reference `A → A` is reported as a cycle.
- A group referenced again after completing traversal is not flagged as a back edge.

## 13. Common Errors and Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Algorithm loops infinitely between A and B. | Missing `visited` set or DFS state. | Use `Set<LdapName>`/DFS colors and bound groups/edges. |
| User is an indirect member, but `member=userDN` misses parent group. | Equality filter only finds direct membership. | Traverse intermediate groups or use server-side transitive features. |
| Reports a cycle in a diamond graph. | Treating "already seen" as proof of a cycle. | Distinguish `GRAY` (in progress) from `BLACK` (finished). |
| Two groups in different OUs are merged into one. | Using only `cn` as the visited key. | Use the full DN or stable server identity. |
| `NameNotFound` when reading a child group. | Broken member DN, deleted entry, alias/referral, or wrong base. | Check DN, parent, context scope; deny access when data is unclear. |
| `InvalidNameException` or wrong branch queried. | Incorrect DN parsing/escaping or mixing full vs. relative DNs. | Use `LdapName` and verify suffix/naming context before lookup. |
| Returns false after hitting depth limit. | Confusing incomplete traversal with "not a member". | Report indeterminate/exception and fail closed in authorization. |
| `memberOf` is empty even though group has `member`. | Provider does not maintain backlinks automatically. | Check schema/plugins, query `member` directly, or use a dedicated approach. |
| `posixGroup` fails to match by DN. | `memberUid` stores uid strings, not DNs. | Write an identity adapter matching the POSIX schema. |
| Permissions persist after removing group member. | Stale cache or replica lag. | Shorten TTL, invalidate caches, and choose proper read consistency. |
| Traversal performs too many lookups. | Wide/unbounded graph and N+1 LDAP I/O. | Bound traversal, project attributes, use controlled caching, or server-side features. |

## 14. Practice Exercises

**Exercise 1.** `engineering` contains `backend`, and `backend` contains Alice. Is Alice a *direct* member of `engineering`? Is she an *effective* member?

**Answer:** Not direct, because `engineering.member` only contains `backend`'s DN; effective under transitive rules, because the path `engineering → backend → Alice` exists.

**Exercise 2.** `engineering → backend → engineering` is a cycle. What does adding a `visited` set solve, and what does it not solve?

**Answer:** It avoids reading/traversing the same group endlessly and eliminates redundant lookups. However, encountering an already-visited group **does not prove a cycle exists**, because diamond graphs also revisit nodes; a recursion stack / DFS colors are needed to diagnose cycles.

**Exercise 3.** A directory has two groups with `cn=developers` in different OUs. Should `"developers"` be stored in `visited`?

**Answer:** No. Use the parsed full DN or a durable entry identifier; two groups with the same name in different DNs are distinct entities.

**Exercise 4.** A group holds hundreds of thousands of `member` entries while there are only a few groups. Is `MAX_GROUPS` alone enough to prevent overload?

**Answer:** No. You also need limits on **edges/members**, depth, timeouts, attribute projection, and server limits. `visited` only bounds the number of groups, not a single entry's fan-out.

**Exercise 5.** While reading a nested group, the LDAP account receives a permission-denied error. In an API using membership to grant access to sensitive info, should it return `true` or `false`?

**Answer:** It must never return `true`. Best practice is to represent **INDETERMINATE/ERROR** and fail closed at the authorization layer; return an appropriate service error rather than silently claiming "not a member".

**Exercise 6.** Given `memberUid=alice` in a `posixGroup`, can you pass `new LdapName("alice")` directly as a user DN?

**Answer:** No. `memberUid` is a string identifier under the POSIX schema, not a full DN. Map `uid` to an entry within the proper naming context if business logic requires it.

**Exercise 7.** Why can't the AD filter `member:1.2.840.113556.1.4.1941:=...` be treated as portable to OpenLDAP?

**Answer:** It is a matching rule **specific to Active Directory**, not a default feature of every LDAP directory. Verify the provider, schema, ACLs, and actual group data before relying on it.

## 15. Key Takeaways

- **Nested groups form a graph**, not just a DN tree. Direct membership is stored in attributes; indirect membership requires traversal or server-specific features.
- `groupOfNames.member` and `groupOfUniqueNames.uniqueMember` hold **DNs**; `posixGroup.memberUid` typically holds **uid strings**. Do not mix the models.
- Use **BFS/DFS and a `visited` set keyed by full DN** to prevent infinite traversal. Do not mistake a revisited node for proof of a cycle; use a **DFS recursion stack/`GRAY` state** to report cycles accurately.
- **Bound depth, group count, edge count, and execution time**; if traversal is incomplete, the outcome is **indeterminate**, not a definitive negative result.
- Never trust client-supplied DNs for authorization decisions; derive principals from authenticated sources, enforce branch scopes and ACLs, and **fail closed** on errors.
- `LdapTemplate`/repositories only provide entry access; they do not compute transitive membership across all directories. Matching rule `1.2.840.113556.1.4.1941` is an **AD DS–specific** option when supported.
- Caching and replication can serve stale membership results; for sensitive permissions, explicitly define consistency guarantees and revocation windows.

## References

- [RFC 4519 — LDAP: Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html): `groupOfNames`, `groupOfUniqueNames`, `member`, and `uniqueMember`.
- [RFC 2307 — An Approach for Using LDAP as a Network Information Service](https://www.rfc-editor.org/rfc/rfc2307.html): `posixGroup`/`memberUid` representation.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `lookup`, `search`, and attribute mapping.
- [Microsoft — LDAP_MATCHING_RULE_IN_CHAIN](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/1e889adc-b503-4423-8985-c28d5c7f89fd): AD DS matching rule OID `1.2.840.113556.1.4.1941`.
