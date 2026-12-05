# Avoiding Repeated Queries When Mapping Users and Groups

In a **Spring Data LDAP** application, mapping LDAP entries to Java objects via ODM makes handling users and groups convenient. However, if loading each user triggers an additional LDAP query to find that user's groups, a request returning 100 users can generate **101 LDAP searches** or more. This phenomenon resembles the **N+1 query** problem, except here the cost lies in the network, LDAP server, connection pool, TLS, schema, and directory tree searches rather than SQL JOINs.

This lesson belongs to the **Performance** chapter, on the topic **"Avoiding Repeated Queries When Mapping Users and Groups"**. It covers how to identify extra queries generated during user–group mapping, measure actual LDAP operations, and design **two-phase loading**, **batched filter conditions**, **attribute projection**, **nested group** controls, caching, and consistency guarantees. Solutions stay within the scope of **Spring Data LDAP**: using DNs, `objectClass`, schema, `LdapRepository`/`LdapTemplate`, safe LDAP filters, least-privilege bind accounts, and testing against a directory.

**Principle:** do not try to optimize merely by increasing connection pool size. First understand why a business action generates multiple LDAP operations, and whether you can reduce search count while preserving exact results, base DNs, ACLs, and consistency.

## 1. Example Model: Users and Groups Are Separate Entries

Suppose the LDAP server serves the naming context `dc=example,dc=org`:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=u1001
│   ├── uid=u1002
│   └── uid=u1003
├── ou=groups
│   ├── cn=developers
│   ├── cn=reviewers
│   └── cn=operators
└── ou=service-accounts
    └── cn=svc-reader
```

A user entry:

```ldif
dn: uid=u1001,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: u1001
cn: An Nguyen
sn: Nguyen
mail: an@example.org
```

A group following the `groupOfNames` schema:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=u1001,ou=people,dc=example,dc=org
member: uid=u1002,ou=people,dc=example,dc=org
```

Key characteristics:

- Users have full DNs such as `uid=u1001,ou=people,dc=example,dc=org`; **a standalone UID is not a DN**.
- Groups also have their own DNs. `cn=developers` may not be unique if it appears in different OUs.
- The `member` attribute can be **multi-valued** and holds **member DNs**, not an SQL foreign key.
- `objectClass=groupOfNames` is an example model; other servers and object classes may use `uniqueMember` or different attributes and rules.
- A group can contain users or other groups as members. **Nested groups** are a separate problem.
- The LDAP server enforces schema and ACLs; if an account can read users but cannot read `member`, you cannot assume a Java-mapped field will automatically resolve membership.

This lesson uses test data and does not assume every directory shares the exact schema or naming convention above. In **Active Directory** in particular, users often have RDN `CN=...` and groups use `objectClass=group`; choose filters and attributes matching your actual AD setup.

## 2. How Does the N+1 LDAP Search Problem Arise?

A REST endpoint needs to return a list of users along with their groups:

```json
[
  {
    "uid": "u1001",
    "name": "An Nguyen",
    "groups": ["developers", "reviewers"]
  },
  {
    "uid": "u1002",
    "name": "Binh Tran",
    "groups": ["developers"]
  }
]
```

An intuitive but expensive implementation:

```text
1 LDAP search to fetch 100 users
      │
      ├── user 1   → LDAP search for groups with member=user1 DN
      ├── user 2   → LDAP search for groups with member=user2 DN
      ├── user 3   → LDAP search for groups with member=user3 DN
      ├── ...
      └── user 100 → LDAP search for groups with member=user100 DN

Total: 1 + 100 = 101 LDAP searches (excluding paging/retries)
```

For each person, the application may execute:

```ldap
(&(objectClass=groupOfNames)(member=uid=u1001,ou=people,dc=example,dc=org))
```

and repeat with the next user's DN. **The bottleneck is not ODM automatically "joining"**, but application code **actively issuing one search per object**.

### The Cost Is More Than Just Command Count

Each LDAP operation can entail:

- A network round trip to the LDAP server or domain controller.
- Attribute evaluation plus ACL, matching rule, and index checks.
- Allocating or borrowing a `DirContext` from the pool; potentially opening a connection, binding, and TLS handshaking.
- Serializing LDAP data and converting it to Java objects/DTOs.
- Referrals, paging, retries, or failovers generating even more operations.
- Connection pool contention when many HTTP requests run concurrently.

Thus **101 fast searches** locally can turn into severe latency in production over a network or under concurrent directory load.

## 3. Measure N+1 Before Changing Code

Before picking a strategy, record the **actual LDAP searches per business call**, latency, and payload size. Do not measure only Java method invocation counts.

| Metric | Meaning | Example Symptom |
|---|---|---|
| LDAP search operations / API request | Searches actually sent to the server | Scales roughly linearly with user count |
| LDAP lookup operations | Direct reads of a single DN | One lookup per member |
| p50/p95/p99 latency | Latency of the endpoint and LDAP operations | p95 spikes sharply as page size grows |
| Connection borrow wait | Time spent waiting to borrow a context | Pool exhausts when loading many users |
| Payload bytes / attributes | Volume of data returned by the directory | Large groups pull excessive `member` values |
| Search base, scope, filter shape | Search domain and selectivity | Overly broad or unindexed filters |
| Paging/referral/retry count | Additional protocol operations | One logical search triggers multiple requests |
| Error rate, size/time limits | Whether results are complete | Server truncates or rejects results |

### Concrete Evidence

In an authorized test environment, you can count operations from **LDAP server access logs** (if enabled) or LDAP client-layer instrumentation. Logs should capture **operation type**, correlation ID, page count, duration, and sanitized filter identifiers; never log raw DNs/emails or bind credentials.

An expected comparison table in a test:

| Users Returned | One Search per User | Batched 20 Users per Search |
|---:|---:|---:|
| 1 | 2 LDAP searches | 2 LDAP searches |
| 20 | 21 LDAP searches | About 2 LDAP searches |
| 100 | 101 LDAP searches | About 6 LDAP searches |
| 200 | 201 LDAP searches | About 11 LDAP searches |

The batched column shows an **illustrative model**: 1 user search + 1 group search per batch, **excluding paging, referrals, retries, and fallback lookups**. Actual numbers must be measured on your target infrastructure.

## 4. ODM Does Not Have Automatic JPA-Style Lazy Relationship Loading

Spring LDAP ODM provides annotations like `@Entry`, `@Id`, and `@Attribute` to map entries to Java objects. A user entity:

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
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    public DirectoryPerson() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }
}
```

Example group entity holding a set of member DNs:

```java
import java.util.Set;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "ou=groups", objectClasses = {"top", "groupOfNames"})
public class DirectoryGroup {

    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "member")
    private Set<String> memberDns;

    public DirectoryGroup() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }
    public Set<String> getMemberDns() { return memberDns; }
    public void setMemberDns(Set<String> memberDns) {
        this.memberDns = memberDns;
    }
}
```

This example assumes ODM in your framework version supports this collection mapping and the directory permits reading `member`. **Always test converters/element types, optional attributes, and multi-valued attributes against the target server.**

Key points to remember:

- `DirectoryGroup.memberDns` is not a `@OneToMany` that automatically loads `DirectoryPerson`.
- ODM maps `member` into **attribute values**; it does not perform SQL JOINs.
- If a `getGroups()` getter calls a repository to search, the application **has created its own N+1**.
- If JSON serialization invokes a getter with an LDAP side effect, extra searches become even harder to spot.

**Recommendation:** cleanly separate **entities read from LDAP** from **API response DTOs**. Perform controlled membership enrichment in the service layer, never inside an entity getter.

## 5. Two Directions to Resolve Membership and Their Differences

Given a known user DN, there are at least two main strategies:

| Query Direction | How It Searches | Benefits | Limitations |
|---|---|---|---|
| User to group | Search groups with `member=userDN` | Fits group schemas with `member` and indexes | Can become N searches for N users |
| Group to user | Read group's `member` and map DNs to users | One group returns many DNs | Huge groups cause huge payloads |
| Backlink attribute like `memberOf` | Read group DNs directly from the user if provided by server | Can eliminate extra queries | Non-universal; may miss special/nested groups |
| Internal membership index/cache | Store user stable ID ↔ group DN map from sync | Fast reads, avoids per-request LDAP search | Needs refresh/reconcile/ACL and stale-data handling |

No single approach fits every directory. The decision depends on **scope**, **user count**, **group count**, **membership size**, **matching rules/indexes**, **permissions**, and **freshness** requirements.

### What Must You Understand About `memberOf`?

Some directories, notably AD, expose a `memberOf` backlink attribute. However:

- Not every LDAP schema has this attribute.
- It may be a **server-computed attribute** rather than directly stored.
- Values may reflect **direct membership only**, without expanding nested groups.
- In AD, primary groups and group types follow special rules; do not equate `memberOf` with full effective permissions.
- If the attribute is hidden by ACLs or a Global Catalog endpoint holds a partial attribute set, values can be missing.

Therefore, **optimize using a single `memberOf` read only when the target directory's contract is verified** and business logic accepts those limits.

## 6. Anti-Pattern: Looping Searches per User

A service might look like this (anti-pattern illustration; do not copy into production):

```java
import java.util.ArrayList;
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class NaiveGroupLookup {

    private final LdapTemplate ldap;

    public NaiveGroupLookup(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public List<String> groupsForOneUser(String fullUserDn) {
        LdapQuery q = query()
                .base("ou=groups")
                .where("objectClass").is("groupOfNames")
                .and("member").is(fullUserDn);

        return ldap.search(q, (attrs) ->
                (String) attrs.get("cn").get());
    }

    public List<List<String>> groupsForUsers(
            List<String> fullUserDns) {

        List<List<String>> result = new ArrayList<>();
        for (String fullUserDn : fullUserDns) {
            // Each iteration triggers another LDAP search.
            result.add(groupsForOneUser(fullUserDn));
        }
        return result;
    }
}
```

Because the code uses `LdapQueryBuilder`, it **does not necessarily suffer from LDAP injection**, yet it can still be very slow due to **N searches**. Avoid confusing **"safe filter"** with **"efficient query"**.

If each user also reads every group via `lookup(groupDn)` to fetch names or attributes, another N+1 layer appears. Before optimizing, trace the actual sequence of operations in a request rather than looking only for a single `for` loop.

## 7. Two-Phase Strategy: Load Users Then Batch Membership Queries

Instead of querying user by user, you can:

1. Search users in `ou=people` with a tight filter, returning only needed attributes.
2. Collect the **verified full DNs** of users in that result page.
3. Split the list into small batches, e.g., **20 users/batch**.
4. For each batch, search groups whose `member` equals **any of the user DNs** in the batch.
5. From returned groups, read `member` DNs and **reverse-map** them back to the requested users.
6. Attach groups to DTOs in the service and verify search completeness.

An LDAP filter for three users looks like:

```ldap
(&(objectClass=groupOfNames)
  (|(member=uid=u1001,ou=people,dc=example,dc=org)
    (member=uid=u1002,ou=people,dc=example,dc=org)
    (member=uid=u1003,ou=people,dc=example,dc=org)))
```

When sent over LDAP, the filter is on a single line (no decorative whitespace):

```ldap
(&(objectClass=groupOfNames)(|(member=uid=u1001,ou=people,dc=example,dc=org)(member=uid=u1002,ou=people,dc=example,dc=org)(member=uid=u1003,ou=people,dc=example,dc=org)))
```

This is still **one LDAP search** with an OR of multiple equalities on `member`, **not an SQL JOIN**. The server can leverage a membership index if configured appropriately; performance must be measured.

### Caution: OR Filters Are Not Free

- Overly long filters can exceed request limits or cost more on the server.
- The directory must evaluate each equality branch; efficiency depends on the `member` index.
- A group with huge membership returns a **large payload** if you request the `member` attribute.
- Matching groups may exceed size limits; paging and completeness checks are needed.
- If memberships span DNs across multiple suffixes, verify each DN is within permitted scope.

**A batch size of 20 is only an example**, not an LDAP standard threshold. Benchmark different batch sizes based on filter length, entry counts, server load, and latency.

## 8. Java Example: Batching Multiple User DNs into One Group Query

The following example demonstrates a **batch resolver** for the `groupOfNames` schema, assuming:

- Spring LDAP `LdapContextSource` has base `dc=example,dc=org`.
- `fullUserDn` **was already fetched and verified from the directory/trusted identity mapping**, not an arbitrary DN submitted by an HTTP client.
- Groups reside under `ou=groups`; the `member` attribute holds full DNs.
- Each group permits returning all `member` values and group sizes fit within test bounds.
- The `LdapTemplate` bean uses a read-only account, valid TLS, and least-privilege ACLs.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.OrFilter;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class GroupBatchResolver {

    private static final int MAX_USERS_PER_BATCH = 20;
    private static final int MAX_GROUPS_PER_SEARCH = 200;

    private final LdapTemplate readLdapTemplate;

    public record PersonRef(String uid, String fullUserDn) {}

    public record GroupRow(String relativeGroupDn,
                           List<String> memberDns) {}

    public GroupBatchResolver(LdapTemplate readLdapTemplate) {
        this.readLdapTemplate = readLdapTemplate;
    }

    // Call only with PersonRef fetched/verified within
    // permitted scope and privileges; never accept arbitrary DNs from clients.
    public Map<Name, Set<String>> groupDnsByUser(
            List<PersonRef> people) throws NamingException {

        if (people == null || people.size() > MAX_USERS_PER_BATCH) {
            throw new IllegalArgumentException("Invalid batch size");
        }
        Map<Name, Set<String>> result = new LinkedHashMap<>();
        OrFilter anyMember = new OrFilter();

        for (PersonRef person : people) {
            Name canonicalDn = new LdapName(person.fullUserDn());
            if (result.putIfAbsent(
                    canonicalDn, new LinkedHashSet<>()) != null) {
                throw new IllegalArgumentException("Duplicate user DN");
            }
            anyMember.or(
                    new EqualsFilter("member", person.fullUserDn()));
        }

        if (people.isEmpty()) {
            return result; // Do not send an empty OR to the server.
        }

        AndFilter all = new AndFilter();
        all.and(new EqualsFilter("objectClass", "groupOfNames"));
        all.and(anyMember);

        LdapQuery q = query()
                .base("ou=groups")
                .searchScope(SearchScope.SUBTREE)
                .attributes("cn", "member")
                .timeLimit(3000)
                .countLimit(MAX_GROUPS_PER_SEARCH + 1)
                .filter(all);

        ContextMapper<GroupRow> mapper = ctx -> {
            DirContextOperations group =
                    (DirContextOperations) ctx;
            String[] members =
                    group.getStringAttributes("member");
            return new GroupRow(
                    group.getDn().toString(),
                    members == null
                            ? List.of()
                            : List.copyOf(Arrays.asList(members)));
        };

        List<GroupRow> matchedGroups =
                readLdapTemplate.search(q, mapper);

        // Conservative: reject if threshold reached, because
        // a potentially truncated result cannot be treated as complete.
        if (matchedGroups.size() >= MAX_GROUPS_PER_SEARCH) {
            throw new IllegalStateException(
                    "Group search may be incomplete");
        }

        for (GroupRow group : matchedGroups) {
            for (String memberDn : group.memberDns()) {
                Name parsed = new LdapName(memberDn);
                Set<String> groupDns = result.get(parsed);
                if (groupDns != null) {
                    groupDns.add(group.relativeGroupDn());
                }
            }
        }
        return result;
    }
}
```

**Usage:** given a page of 20 `PersonRef` items with full DNs, the service calls `groupDnsByUser(page)` **once**, then attaches group DNs to each DTO. For 100 users, split into five batches; **do not pass 100 users at once when the method enforces a limit of 20**.

### Notes to Avoid Misusing This Code

1. `Name` in the map is a structured JNDI object, reducing risks from string-splitting DN comparisons. **It does not guarantee equivalence across every DN/alias/server matching-rule variant**.
2. `relativeGroupDn` from `DirContextOperations.getDn()` must be interpreted relative to **Spring LDAP's context base**. If forwarded to another system, normalize it into a verifiable full DN.
3. `member` can be huge. This example fits **groups with bounded member counts where all values are returned**; switch strategies if the server truncates attribute values or data grows too large.
4. `countLimit` is a query-level limit and does not guarantee the LDAP server returns 201 groups cleanly. Handle **size/time limits, paging, and partial results** separately; a failed request must never return an incomplete group list as complete.
5. `objectClass=groupOfNames` **does not apply verbatim to AD groups** or schemas using `groupOfUniqueNames`. Adjust object class and membership attributes and test directly.
6. `EqualsFilter` escapes **DN values inside an LDAP filter**. For equality on `member`, pass the **exact DN**; this is distinct from building an RDN with `LdapNameBuilder`.
7. `PersonRef.fullUserDn` must be verified by the server/trusted mapping. If input comes from an arbitrary API, validate OU, naming context, and permissions before querying.
8. Group `cn` must not be treated as a directory-wide unique key; the example returns **group DN** to avoid collisions across OUs.

This code is an illustrative pattern; for huge group counts, groups with thousands of members, or AD ranged retrieval, build a dedicated reader and paging strategy rather than treating this as a universal optimum.

## 9. Going Further: You Do Not Always Need Every `member`

In a batch of 20 users, a group with 30,000 members may match because of a single user. Fetching **all** `member` values just to build a reverse map can trade N+1 searches for **one search with megabytes of payload**.

Consider the options:

| Approach | Advantage | Trade-off |
|---|---|---|
| Read full `member` as in example | Easy group→multi-user mapping | High bytes/memory for giant groups |
| Use `memberOf` on user | Fewer extra queries if server provides full set | Server-specific behavior; may omit primary/nested groups |
| Read group metadata and check via compare | Avoids transferring all member values | Still requires extra operations; ACL/compare semantics need testing |
| Build/maintain membership index in app | Fast single internal lookup | Sync overhead and freshness governance |
| Per-user indexed queries | Bounded payload; reasonable for small user counts | N operations; p95 may climb |
| Use server-specific mechanism | Leverages directory capabilities | Lower portability; requires thorough testing |

There is no rule that "OR batching is always best." **Optimize total cost**: LDAP operation count, latency, bytes transferred, attribute value count, server CPU, client memory, and result reliability.

## 10. Active Directory-Specific Constraints

Active Directory organizes users/groups and membership differently from the `groupOfNames` example:

- Groups typically use `objectClass=group` and the `member` attribute.
- Users may carry a `memberOf` backlink for direct membership, **not necessarily capturing all primary-group or nested-group logic**.
- `objectGUID` is a binary attribute more stable over an AD object's lifetime than DN; use proper converters when keying caches/replicas.
- Querying AD via the **Global Catalog** differs in scope, attribute set, and permissions from a regular domain controller; do not assume group data is always complete on the GC.
- AD may return large multi-valued attributes via **ranged retrieval**, with attribute names like `member;range=0-1499`. If code looks strictly for `member` when the server returns a ranged attribute name, it risks falsely seeing an empty group.

### Ranged Retrieval Is Not LDAP Paging

Distinguish two mechanisms:

| Mechanism | Unit Split | What Must Be Done |
|---|---|---|
| LDAP Paged Results Control | **Entries** in a search result | Track cookie and page count; handle consistency |
| AD ranged retrieval | **Values of a multi-valued attribute on one entry** | Fetch all ranges per AD contract; handle limits/ACLs |

Receiving 100 group entries does not mean receiving 100% of every group's members. For authorization mapping or membership reconciliation, **a truncated attribute can be more dangerous than a truncated search** because the application may falsely conclude someone is no longer a member.

Do not write a generic ranged-retrieval handler for all LDAP servers; implement and test it **specifically for AD**.

## 11. Nested Groups: Avoiding Multi-Level N+1

Suppose:

```text
group developers
  ├── uid=u1001
  └── group backend
        ├── uid=u1002
        └── group platform
              └── uid=u1003
```

If an application traverses nested groups by looking up each member and then looking up every group containing that member, it can trigger **hundreds of LDAP operations**, infinite loops, or stack overflows on cycles.

Distinguish:

- **Direct membership:** the group has `member=userDN`.
- **Transitive membership:** the user belongs via one or more intermediate groups.
- **Effective permissions:** subject to server-specific rules, app policies, group types, and authentication mechanisms.

When business logic requires nested groups:

1. Verify whether the server offers a **server-specific matching rule/control** for transitive queries; never assume standard LDAP has SQL JOINs or recursive queries.
2. If traversing on the client, keep a **visited set by group identity/DN** to prevent cycles.
3. Enforce **maxDepth**, **maxGroups**, and max duration; fail if data is incomplete.
4. If traversing breadth-first, **batch group DNs level by level** instead of looking up one group at a time.
5. Expand only branches permitted by ACLs and business rules.
6. For authorization decisions, never grant or revoke access based on **partial** results.

In AD, `LDAP_MATCHING_RULE_IN_CHAIN` can assist certain transitive membership checks depending on attribute and server, but **semantics must be tested specifically**; do not generalize it to OpenLDAP or every group type.

## 12. Projection: Return Only What Needs to Be Displayed

Not every endpoint needs full membership lists. Many list APIs only need:

```json
{
  "uid": "u1001",
  "name": "An Nguyen",
  "groupCount": 2
}
```

or simply `uid` and `name`.

**Performance trap:** if `DirectoryPerson` has a `getGroups()` getter calling LDAP for JSON output, a 100-row list endpoint still incurs N+1 simply because the serializer invokes the getter.

Design APIs around actual needs:

| Endpoint | Data Needed | Strategy |
|---|---|---|
| User directory list | UID, name | Search users only; **do not load groups** |
| Single user detail | User info + direct groups | One user lookup + scoped group search |
| List with group badges | User page + memberships for that page | Batching or verified backlink |
| Group management | Group metadata + paged/bounded members | Read group by DN; handle multi-valued limits |
| Realtime authz check | Trustworthy, fresh membership | Dedicated policy; no naive caching or partial acceptance |

**Often the best optimization is not running an unneeded query.** When a UI asks for `groupCount`, also check whether the directory supports server-side counting; do not assume SQL-style `COUNT` aggregates exist.

### Using `AttributesMapper` for Thin DTOs

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public record UserSummary(String uid, String name) {}

// Placed in a service with an injected readLdapTemplate field.
LdapQuery q = query()
        .base("ou=people")
        .attributes("uid", "cn")
        .where("objectClass").is("inetOrgPerson");

AttributesMapper<UserSummary> mapper = attrs ->
        new UserSummary(
                (String) attrs.get("uid").get(),
                (String) attrs.get("cn").get());

List<UserSummary> users =
        readLdapTemplate.search(q, mapper);
```

This snippet **illustrates code inside a method**, not a complete Java source file. Add validation, search scope, paging/limits, and missing-attribute handling per real requirements. When only two fields are needed, a DTO mapper is usually clearer than loading a heavy entity that risks triggering membership logic.

## 13. Page Users, Then Batch Groups for That Exact Page

Do not fetch all 50,000 users just to assemble a multi-megabyte OR filter. Instead:

```text
LDAP search users (appropriate page size)
           │
           ▼
  50 users on one page
           │
           ▼
  Split into membership batches: 20 + 20 + 10
           │
           ▼
  3 LDAP group searches (if complete)
           │
           ▼
    Attach group DNs to DTOs
           │
           ▼
      Return one API page
```

A paginated endpoint must determine:

- Does the server support server-side paging control? Check the server's `supportedControl`.
- Are the search filter and sort stable enough across pages?
- Could **time/size limits** or referrals leave results incomplete?
- How does a user moving OUs mid-paging affect consistency?
- Member DNs can change on rename/move; membership mapping must cope with how the directory updates references.

**An LDAP page is not an atomic snapshot** if data mutates during reads. For general display UIs, eventual consistency may be acceptable; for authorization or reconciliation, stricter contracts are required.

## 14. Membership Caching Can Help, but Must Never Corrupt Authorization

Caching can cut LDAP round trips when users/groups are read repeatedly:

```text
HTTP request
    │
    ▼
Cache user-group membership
    │  hit        miss/expired
    │             │
    ▼             ▼
DTO           LDAP resolver
                  │
                  ▼
           cache result with TTL
```

Choose the **cache key** carefully:

- DNs can change when users/groups are renamed or moved across OUs.
- If the server provides `entryUUID` or `objectGUID`, you can use a stable ID while accounting for lifecycle/migration.
- Keys also need **source directory/tenant**, scope, and membership mode (direct vs. nested).
- If cached data is governed by **per-caller ACLs**, never serve data read by a privileged principal to unauthorized callers.

### Three Refresh Strategies

| Strategy | Advantage | Limitation |
|---|---|---|
| Short TTL | Simple, bounds staleness | Still stale within TTL window |
| Invalidate on successful app writes | Reduces app-induced staleness | Misses changes made by external systems |
| Sync directory changes + reconcile | Near real-time freshness | Requires change tracking, retries, delete/rename verification |

**Never use stale cached group membership for sensitive security authorization.** If a privileged group was just revoked, a stale cache can preserve access longer than intended. When state cannot be verified or the directory errors, fail closed on high-privilege actions.

**Negative caching** (caching "no groups") must also have a TTL and apply only when the LDAP result was **complete**. An ACL-masked or timed-out query is not proof that a user belongs to no groups.

## 15. Read/Write Separation, Pooling, and TLS

Membership queries are usually read-only. Therefore:

- Use a **read-only bind account** scoped to permitted entries/attributes.
- Never use an account with modify/delete privileges just to read group names.
- If the system separates read and write paths, route group queries to **readLdapTemplate** or repositories bound to the read context.
- If connection pooling is needed, set sensible limits and timeouts; **do not** fix N+1 by expanding the pool indefinitely.
- With StartTLS, verify pooling compatibility with TLS/context lifecycle; do not enable native JNDI LDAP pooling blindly.
- All connections must use LDAPS or StartTLS with certificate and hostname verification.

### Why Increasing Pool Size Is Not the Root Fix

Suppose 20 concurrent HTTP requests each load 100 users and run 100 group searches. Total extra searches reach roughly **2,000 searches**. Increasing the pool from 5 to 50 connections may reduce client wait time, yet the LDAP server still has to process the same workload (possibly in sharper bursts).

Reducing this to 5 group searches/request via batching drops the same workload to roughly **100 extra searches** (excluding paging/retries). That difference usually outweighs changing connection counts, though **it counts as an optimization only after measuring and verifying completeness**.

## 16. DN, Filter, and Permission Notes When Batching

Filtering groups by `member=userDN` involves at least three distinct escaping/validation layers:

1. **DN syntax:** when building a DN from RDNs, use `LdapNameBuilder`; never concatenate `"uid=" + input + ",ou=people"`.
2. **LDAP filter syntax:** when placing a DN into an equality filter, use `EqualsFilter("member", fullDn)` to escape values per RFC 4515.
3. **Authorization:** a valid DN and safe filter **do not mean** the caller is authorized to read that user's memberships.

In addition:

- `@Id Name` in ODM typically represents a DN relative to the context base, not necessarily a full DN.
- Group `member` typically stores **full DNs**; convert accurately rather than comparing UID substrings.
- Clients must track source/server to avoid mixing DNs across two naming contexts or domains.
- A filter listing 20 caller-supplied DNs can become an **enumeration** vector without business authorization.
- Queries must pin the `ou=groups` base, object class, attribute allowlist, and scope; never search an entire forest dynamically.
- When DNs contain commas, plus signs, equals signs, or special characters, test DN parsers and filter builders against real data.

**Never use group `cn` as a global membership key**, and never assume `member` values always point to users: they may point to other groups or objects per schema.

## 17. When Should You Keep a Few Small Queries Instead of a Large Batch?

Batching is not mandatory everywhere. Cases where separate queries may make sense:

- A page has only one or two users, so batching/parsing overhead brings no benefit.
- The server has a strong membership index, and each small search returns tiny payloads with low latency.
- Huge groups make fetching all `member` values for reverse mapping more expensive than multiple targeted queries.
- Different callers require different per-user ACL evaluations that cannot safely share one principal/scope.
- A server-native backlink or API provides faster, accurate lookups.
- The directory limits OR-filter complexity or rejects oversized requests.

Decide via **A/B benchmarks** on the same dataset, bind account, and limits rather than counting searches in isolation.

| Option | LDAP Ops | Bytes Returned | Correctness | p95 Latency |
|---|---|---|---|---|
| N group searches | High | Potentially small per search | Easy per-user comparison | Measure |
| Batched OR | Lower | Can be large for multi-valued groups | Must check completeness/limits | Measure |
| `memberOf` | Potentially very low | Usually compact | Server-specific | Measure |
| Membership cache | Near 0 on hits | From cache | Needs freshness/invalidation | Measure |

## 18. Common Errors and Anti-Patterns

| Symptom | Likely Cause | Action |
|---|---|---|
| Page of 50 users triggers 51 LDAP searches | Group search inside a loop | Batch queries or load groups only when needed |
| Searches drop yet payload explodes | Groups return huge `member` lists | Measure bytes/attribute values; switch strategy |
| Memberships are missing | Size/time limit, paging, or range retrieval incomplete | Mark incomplete; retrieve fully per server contract |
| User has groups yet API returns empty | Reader ACL lacks `member` read access or wrong scope | Check bind account and permissions |
| AD groups are skipped | `groupOfNames` filter does not match AD schema | Use the matching objectClass |
| Nested groups hang | Missing visited set or `maxDepth` | Bound traversal and prevent cycles |
| Old group appears after rename | Unrefreshed cache/DN mapping | Invalidate by stable identity/scope |
| Revoked permission lingers | Membership cache TTL too long | Enforce consistency policy and fail closed |
| Larger pool does not help | LDAP server overloaded or unindexed filter | Measure actual operations and server search plans |
| Filter breaks on DNs with special characters | Raw DN/filter string concatenation | Use DN builders and filter builders |
| User vanishes from results after move | Fixed base DN no longer contains entry | Handle moves per business rules; do not scan whole directory |
| `getGroups()` causes surprise N+1 | Getter/serializer calls LDAP | Move enrichment into the service layer |
| Tests pass despite looping queries | Test fixture has only 1 user | Increase page size and assert operation counts |

**Classify errors clearly:** network/TLS, authentication, ACL, schema, filter, size/time limit, paging, and mapping. Never collapse all failures into "user has no groups."

## 19. Integration Test Suite for Eliminating N+1

Mocking a repository verifies how many times a service invokes a method, not whether the server returns complete memberships quickly. You need a test directory whose schema, ACLs, and layout resemble the target environment.

| Test Case | Setup | Expected Result |
|---|---|---|
| One user, one group | `u1001` in `developers` | Maps exact group DN |
| N users without groups | 20 users in no groups | Returns no spurious groups |
| One group with multiple users | `developers` contains `u1001` and `u1002` | Single group search maps both |
| User in multiple groups | `u1001` in `developers`, `reviewers` | No memberships lost |
| Two groups with same `cn` in different OUs | Distinct group DNs | Not merged mistakenly by `cn` |
| Group containing another group | Nested group | Not treated as direct user automatically |
| Very large group | Thousands of `member` entries | Does not claim complete if ranged/truncated |
| DN with commas/escapes | Special UID or RDN in test | Does not break filters or matching |
| User moves OU | User DN changes | Mapping/invalidation honors contract |
| ACL blocks reading `member` | Reader lacks permission | Error/restricted result handled, not treated as zero groups |
| Size limit on OR batch | Many matching groups | Truncated results never returned as complete |
| Different group class | `groupOfUniqueNames` or AD `group` | Schema-specific adapter tested |
| Invalid TLS certificate | Test server with invalid CA/hostname | Fails closed; no fallback to plain LDAP |
| 1/20/100 users | Varying page sizes | LDAP operation count scales with batching, not linearly with N |
| High concurrency | Bounded load test | Pool wait, p95, and server metrics stay acceptable |

**Performance criteria:** on the same dataset and server, compare the naïve and batched implementations by **actual LDAP search count**, p95 latency, payload bytes, server CPU, and accurate membership results. Faster execution **fails acceptance** if achieved by violating ACLs or dropping members.

### Testing Membership Matching Logic

Given groups:

```text
developers:
  member = uid=u1001,ou=people,dc=example,dc=org
  member = uid=u1002,ou=people,dc=example,dc=org

reviewers:
  member = uid=u1001,ou=people,dc=example,dc=org
```

When resolving both users in the same batch, the result must be:

```text
u1001 → developers, reviewers
u1002 → developers
```

Tests should compare **sets of full group DNs or group IDs**, not only `cn` strings. LDAP does not guarantee result order without a sort control, so do not assert list order without justification.

## 20. Design and Evaluation Exercises

An endpoint must return 120 users, each with their direct groups. The directory uses `groupOfNames` and `member`, base `dc=example,dc=org`, user OU `ou=people`, group OU `ou=groups`. The service account can read only selected attributes.

Answer the following:

1. If code fetches users once and searches groups per user, what is the minimum number of LDAP searches needed? What is excluded from that count?
2. With batches of 20 users, how many group searches are expected when every search completes cleanly?
3. Why must the OR filter on `member` use **full DNs** rather than just UIDs?
4. How does `EqualsFilter` prevent LDAP injection when a member DN contains special characters?
5. Why can one huge group make batching **slower** even though it lowers the search count?
6. When the server uses AD ranged retrieval, what must you check before trusting that `member` data is complete?
7. If nested groups are required, how do you avoid reference cycles and multi-level N+1 queries?
8. Under what conditions can `memberOf` reduce queries, and what are its limitations?
9. Why must a group membership cache handle renames/moves and revoked permissions?
10. If a list API displays only names, should it load group memberships?
11. Design a benchmark matrix to select an appropriate batch size instead of hardcoding 20 everywhere.
12. When a group search fails with a size-limit error, may you return an empty or partial group list as "complete"?

**Hints:** the looping approach takes at least **121 searches** (1 user search + 120 group searches) assuming one group search per user. Batching 20 users expects **6 group searches**, plus the user search for **7 total** (excluding paging/retries). For accurate mapping, use real DNs and group DNs rather than single names/UIDs as universal keys. For partial results or insufficient ACLs, report incomplete status and never use them in authorization decisions.

## 21. Operational Checklist

Before promoting user–group mapping optimizations to production:

- [ ] Measured **actual LDAP search/lookup counts** per request and per page size.
- [ ] Identified N+1 sources: service loops, entity getters, JSON serializers, or nested group queries.
- [ ] Chose a clear strategy: **skip if unneeded**, OR batching, backlink, index, or caching.
- [ ] Enforced batch/filter length caps, time/size limits, paging, and completeness checks.
- [ ] Did not confuse **LDAP paged results** with **AD ranged attribute values**.
- [ ] Mapped membership using proper **DN/identity**, not just `cn` or `uid`.
- [ ] Distinguished direct vs. nested groups, with max depth and visited sets where needed.
- [ ] Built queries with filter builders to escape values while pinning base DN, scope, and attribute allowlists.
- [ ] Used a read-only bind account, verified TLS, and least-privilege ACLs.
- [ ] Configured cache TTL/invalidation, consistency rules, and never granted access from stale data.
- [ ] Tested target schemas, missing attributes, large memberships, renames/moves, server limits, and ACLs.
- [ ] Compared before–after p95 latency, LDAP operations, payload bytes, and server load.

### Technical References

- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/).
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/).
- [RFC 4511 – Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4512 – LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512).
- [RFC 4515 – LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515).

**Conclusion:** avoiding repeated queries when mapping users and groups in **Spring Data LDAP** requires understanding the **DN-based relationship model**, measuring LDAP operation counts, and choosing a query strategy tailored to real data. OR batching, projections, backlinks, or caching can eliminate N+1 searches, while preserving schema fidelity, base/scope, escaping, TLS/ACLs, membership completeness, and consistency requirements. A successful optimization means **fewer operations with accurate data and correct permissions**, not just a smaller bar on a chart.
