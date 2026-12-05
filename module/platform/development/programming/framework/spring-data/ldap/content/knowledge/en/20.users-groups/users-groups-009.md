# Designing Application Role Models from Group Information

> **Chapter:** Users and Groups  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directory services through Spring Data LDAP using the repository model and Spring LDAP LdapTemplate; mapping hierarchical entries to Java, understanding DNs, objectClass, schemas, queries, CRUD, safe filters, connection security, and testing against a directory.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish LDAP groups, application roles, and permissions.
2. Recognize common group models such as groupOfNames, groupOfUniqueNames, and Active Directory groups.
3. Read direct membership using member or memberOf, understanding the limitations of each approach.
4. Handle nested groups in a controlled manner and prevent cycles.
5. Map group identities to stable application role codes using an allowlist.
6. Design tenant/resource-scoped roles without inadvertently turning a group into global permissions.
7. Query membership with Spring LDAP LdapTemplate and a safe query builder.
8. Integrate role mapping with Spring Security and distinguish roles from authorities/permissions.
9. Establish policies for caching, freshness, revocation, and failing closed when the directory encounters errors.
10. Test mappings, membership, nested groups, tenant boundaries, and permission changes.

## 1. The Problem: LDAP Groups Are Not Application Roles

An organization uses LDAP to manage employees and groups. An invoice approval application needs three roles:

- VIEWER: view invoices;
- APPROVER: approve invoices within an assigned scope;
- FINANCE_ADMIN: administer financial configuration.

The directory has these groups:

```text
cn=invoice-readers,ou=groups,dc=example,dc=org
cn=invoice-approvers,ou=groups,dc=example,dc=org
cn=finance-operations,ou=groups,dc=example,dc=org
```

If an application directly treats every LDAP group as a role, it runs into problems:

- A group may have been created for email, mailing lists, or organizational charting rather than application authorization.
- `cn` can change according to naming conventions.
- One group can be shared across multiple applications with different meanings.
- Nested groups can unexpectedly broaden permissions.
- Membership can include DNs of users in another tenant or naming context.
- A group named something like `admins` does not mean the application should grant administrative rights.

**An LDAP group is source data describing membership. An application role is a concept defined by the application.** The application needs an explicit policy layer to decide which group maps to which role, within what scope, and under what conditions.

## 2. Distinguishing Identity, Group, Role, and Permission

These four concepts are related but not interchangeable:

| Concept | Question answered | Example |
| --- | --- | --- |
| **User identity** | Who is making the request? | source=CORP_LDAP, subjectId=EMP-1001 |
| **LDAP group** | Which groups does the directory say the user belongs to? | cn=invoice-approvers,... |
| **Application role** | What business role does the user hold in the application? | APPROVER |
| **Permission / authority** | What actions is the user allowed to perform? | invoice:approve, invoice:read |

An authorization flow can be modeled as:

```mermaid
flowchart LR
    U["LDAP user identity"] --> M["Directory membership"]
    M --> G["LDAP group"]
    G --> MAP["Explicit group-to-role mapping"]
    MAP --> R["Application role"]
    R --> P["Application permission"]
    P --> A["Authorization decision"]
```

Example:

```text
LDAP group:
  cn=invoice-approvers,ou=groups,dc=example,dc=org

Application role:
  APPROVER

Permissions:
  invoice:read
  invoice:approve
```

If the group is renamed or its DN changes, the role code `APPROVER` remains unchanged. The application should not tie all business code to DIT structure.

### Roles and Permissions Should Be Separated

Roles typically bundle a set of permissions by job function. Permissions represent specific actions.

| Application role | Permissions |
| --- | --- |
| VIEWER | invoice:read, invoice:download |
| APPROVER | invoice:read, invoice:approve |
| FINANCE_ADMIN | invoice:read, invoice:approve, invoice:configure |

A user can receive multiple roles from multiple LDAP groups. The application aggregates permissions from the accepted roles.

Never grant permissions directly from arbitrary attributes or arbitrary groups returned by the directory. High-privilege roles must be governed as security-sensitive mappings.

## 3. How Does LDAP Represent Groups?

LDAP has no single group object class universal across all products. Group structure depends on the schema and directory server.

### 3.1. groupOfNames

Under the standard schema in RFC 4519, groupOfNames has key attributes:

- cn: group name;
- member: DNs of members;
- objectClass: includes groupOfNames and appropriate inherited object classes.

LDIF example:

```ldif
dn: cn=invoice-approvers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: invoice-approvers
member: uid=linh,ou=people,dc=example,dc=org
member: uid=mai,ou=people,dc=example,dc=org
```

`member` is a multi-valued attribute. Each value references an entry by DN.

One detail to note: the `groupOfNames` schema requires at least one `member`. If business logic requires empty groups, this schema may forbid storing them; inspect the schemas/group types supported by your directory.

### 3.2. groupOfUniqueNames

groupOfUniqueNames uses `uniqueMember` to store member DNs:

```ldif
dn: cn=invoice-readers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: invoice-readers
uniqueMember: uid=linh,ou=people,dc=example,dc=org
uniqueMember: uid=mai,ou=people,dc=example,dc=org
```

`uniqueMember` uses the `NameAndOptionalUID` syntax; it is not strictly identical to `member`. If a directory uses the optional UID component, do not assume every `uniqueMember` value is merely a plain DN string.

### 3.3. Active Directory Groups

Active Directory normally uses the `group` object class, with attributes such as:

- cn, sAMAccountName;
- member holding member DNs;
- groupType describing group kind/security scope;
- objectGUID as a binary identifier;
- memberOf as a directory-maintained backlink for membership.

AD also has its own concepts like primary groups and nested groups. The `memberOf` attribute does not include the primary group in the way many beginners assume. If an application needs full AD membership, explicitly define how `primaryGroupID` and AD group query mechanisms are handled.

Do not apply `groupOfNames` schema syntax to AD groups or vice versa. Inspect the actual schema and LDIF of the target directory.

### Quick Comparison

| Model | Membership attribute | Notes |
| --- | --- | --- |
| groupOfNames | member | Member DNs; groups usually require at least one member |
| groupOfUniqueNames | uniqueMember | NameAndOptionalUID; parse per syntax |
| Active Directory group | member | Includes groupType, objectGUID, memberOf, primary group semantics |
| Custom schema | Per custom schema | Must verify matching rules, ACLs, and backlink maintenance |

Sources: [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html), [RFC 4517 — LDAP Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517.html).

## 4. Does Membership Live on the Group or the User?

There are two common ways to look up group membership.

### 4.1. Reading Membership from the Group: member

The application searches groups by the user's DN:

```text
Search base: ou=groups,dc=example,dc=org
Filter:      (&(objectClass=groupOfNames)
               (member=uid=linh,ou=people,dc=example,dc=org))
```

The directory returns groups whose `member` contains the user's DN.

Advantages:

- The relationship is read from the group side, close to the authoritative membership attribute;
- Groups can be searched by naming context and schema;
- Does not depend on whether the server maintains `memberOf`.

Disadvantages:

- Searching the group subtree can be expensive if there are many groups;
- Requires search permission on the group container and read permission on membership;
- Each group schema must be handled appropriately;
- The user's DN must match the reference stored in `member`.

### 4.2. Reading Backlinks from the User: memberOf

Some directories maintain `memberOf` on user entries:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
memberOf: cn=invoice-approvers,ou=groups,dc=example,dc=org
memberOf: cn=invoice-readers,ou=groups,dc=example,dc=org
```

Advantages:

- Membership can be read directly from the user entry;
- Can reduce group search cost if the server has suitable indexes/backlinks.

Disadvantages:

- `memberOf` is not a universal standard attribute maintained by every LDAP server;
- May require a product-specific overlay/plugin or backlink mechanism;
- May reflect only direct membership;
- May be hidden by ACLs or omitted from default searches;
- Nested group semantics vary across directories.

**Choose one authoritative membership source per directory.** Do not mix `member`, `memberOf`, caches, and application data without defining which source holds authority.

### 4.3. Direct Membership and Nested Membership

Suppose:

```text
cn=invoice-approvers
  member: uid=linh,...

cn=finance-team
  member: cn=invoice-approvers,...
```

Linh is a direct member of `invoice-approvers`. If the application treats nested membership as effective, Linh may also inherit roles mapped from `finance-team`.

That is a policy decision. Not every directory or application expands nested groups by default.

Explicitly answer:

- Is only direct membership effective?
- Up to how many levels are nested groups expanded?
- Which groups are allowed to nest other groups?
- Are nested groups allowed across tenants or naming contexts?
- When a child group is disabled/deleted, when are parent-group roles revoked?

Never let a structural group change unintentionally grant extra privileges in the application.

## 5. Identifying Users and Groups

### 5.1. Do Not Use Email or Display Name as an Identity Key

Email, `cn`, and `displayName` can change or collide. DNs can also change when entries are renamed or moved.

Applications should link users via a namespaced stable subject key:

```text
(source_system, source_subject_id)

("CORP_LDAP", "EMP-1001")
("PARTNER_LDAP", "EMP-1001")
```

`employeeNumber` is suitable only if HR guarantees it is unique, immutable, and never reused. If you need the identity of the LDAP entry itself, consider `entryUUID` per RFC 4530 where supported, or `objectGUID` in AD.

### 5.2. Groups Also Need Stable Identities

Do not map roles solely by `cn` such as `admins` or `invoice-approvers`.

Order of preference:

1. An immutable identifier provided by the directory, such as `entryUUID`;
2. A vendor-specific identifier with a stable contract, such as AD `objectGUID`;
3. DN if the directory lacks a stable group identifier, paired with a migration workflow when groups are renamed or moved.

`entryUUID` is an operational attribute and may need to be requested explicitly in searches. AD's `objectGUID` is binary and requires a properly formatted converter. Never use `byte[].toString()` to create a group key.

If forced to use DNs, store both the source system and the canonical DN per directory rules, along with a migration workflow when DNs change. Do not fall back to `cn` because `cn` is merely a display name and is not guaranteed unique.

## 6. Designing an Allowlist Mapping Groups to Roles

The application should maintain a controlled mapping table. For example:

| Directory source | Group identity | Application role | Scope |
| --- | --- | --- | --- |
| CORP_LDAP | group UUID g-100 | VIEWER | GLOBAL |
| CORP_LDAP | group UUID g-200 | APPROVER | TENANT:acme |
| CORP_LDAP | group UUID g-300 | FINANCE_ADMIN | TENANT:acme |
| PARTNER_LDAP | group UUID p-020 | VIEWER | TENANT:partner-a |

Only configured groups can produce roles. Unknown groups, unmapped groups, or disabled mappings produce no authorities.

### 6.1. Example Mapping Schema

A minimal database model:

```sql
CREATE TABLE app_role (
    role_code       VARCHAR(80) PRIMARY KEY,
    description     VARCHAR(300) NOT NULL,
    enabled         BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE directory_group_role_mapping (
    source_system       VARCHAR(80)  NOT NULL,
    group_key           VARCHAR(512) NOT NULL,
    role_code           VARCHAR(80)  NOT NULL REFERENCES app_role(role_code),
    scope_type          VARCHAR(24)  NOT NULL,
    scope_id            VARCHAR(160) NOT NULL,
    enabled             BOOLEAN      NOT NULL DEFAULT TRUE,
    PRIMARY KEY (
        source_system,
        group_key,
        role_code,
        scope_type,
        scope_id
    )
);

CREATE TABLE role_permission (
    role_code       VARCHAR(80) NOT NULL REFERENCES app_role(role_code),
    permission_code VARCHAR(120) NOT NULL,
    PRIMARY KEY (role_code, permission_code)
);
```

`group_key` is the stable group identifier normalized by the directory adapter. `scope_type` and `scope_id` represent scope, such as `GLOBAL/*` or `TENANT/acme`.

Never let an LDAP group determine `scope_id` via an uncontrolled attribute. Tenant mappings must be administered by the application or an authoritative policy source.

### 6.2. Role Codes Belong to the Application

Role codes should be stable names defined by the application, such as `VIEWER`, `APPROVER`, and `FINANCE_ADMIN`.

Do not use raw `cn` as a role code. Do not automatically turn every group into `ROLE_` + group name. A directory administrator might create a new group for operational purposes; the application should not automatically grant privileges simply because that group appeared.

### 6.3. Mappings Need Owners and Auditing

Changing a mapping can grant or revoke permissions for many people at once. Therefore, you need:

- Business owner approval for sensitive roles;
- Auditing of who created/modified a mapping and when;
- Periodic reviews of groups mapped to admin roles;
- Verification of group membership before enabling a mapping;
- Rollback and revocation procedures;
- Separation between directory group administration and application role mapping administration if organizational policy requires separation of duties.

## 7. Querying Direct Membership with Spring LDAP

The example below uses the `groupOfNames` schema, where `member` stores user DNs.

### 7.1. DTO for a Directory Group

```java
package com.example.security.directory;

import javax.naming.Name;

public record DirectoryGroup(
    Name dn,
    String stableId,
    String commonName
) {}
```

This is an immutable application DTO, not an ODM entity.

### 7.2. Reader Using LdapTemplate/LdapOperations

```java
package com.example.security.directory;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import javax.naming.Name;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Component;

@Component
public class GroupMembershipReader {

    private final LdapOperations ldap;

    public GroupMembershipReader(LdapOperations ldap) {
        this.ldap = ldap;
    }

    public List<DirectoryGroup> findDirectGroups(Name userDn) {
        return ldap.search(
            query()
                .base("ou=groups")
                .searchScope(SearchScope.SUBTREE)
                .attributes("cn", "entryUUID")
                .where("objectClass").is("groupOfNames")
                .and("member").is(userDn.toString()),
            (ContextMapper<DirectoryGroup>) context -> {
                DirContextOperations entry =
                    (DirContextOperations) context;

                return new DirectoryGroup(
                    entry.getDn(),
                    entry.getStringAttribute("entryUUID"),
                    entry.getStringAttribute("cn")
                );
            }
        );
    }
}
```

In this snippet:

- `base("ou=groups")` is a DN relative to `ContextSource`'s base;
- `SearchScope.SUBTREE` searches within the OU and its child OUs;
- The filter requires groups with `objectClass=groupOfNames` and `member` matching the user's DN;
- `attributes(...)` requests only the fields needed for mapping;
- `entryUUID` serves as the stable group key if supported and readable on the server.

If the directory does not support `entryUUID`, use another stable identifier or the DN with an explicit rename-mapping workflow. Never silently fall back to `cn`.

### 7.3. Filter Encoding and DN Encoding Are Two Different Things

DNs have their own escaping syntax (RFC 4514). LDAP search filters have their own escaping syntax (RFC 4515).

When passing a DN as a filter assertion value:

```java
.and("member").is(userDn.toString())
```

`LdapQueryBuilder` handles encoding the filter value. Never concatenate filters from raw inputs:

```java
// Do not do this: DN may contain filter special characters.
String filter = "(member=" + userDn + ")";
```

If building filters manually, use a compliant filter encoder. Escaping a DN string per RFC 4514 does not replace escaping a filter value per RFC 4515.

Never take a DN passed directly by an HTTP caller to determine membership. Obtain the DN from the authenticated identity already resolved/authorized inside the application.

### 7.4. groupOfUniqueNames Groups

If the directory uses `groupOfUniqueNames`, the query must filter by `uniqueMember`, and the mapping must handle the `NameAndOptionalUID` syntax. Do not merely swap the object class name while keeping `member` data assumptions.

### 7.5. Active Directory

For AD, queries can use the `group` object class and `member` attribute. Add handling for:

- Binary `objectGUID`;
- `groupType` and security-enabled groups;
- `memberOf` backlinks;
- Primary group (`primaryGroupID`);
- Nested group semantics.

Do not run `groupOfNames` queries against AD if the actual schema lacks that object class.

## 8. Nested Groups: Choose Semantics Before Implementing

Example:

```text
cn=invoice-approvers
  member: uid=linh,ou=people,...

cn=finance-team
  member: cn=invoice-approvers,ou=groups,...
```

If nested groups are enabled, Linh can receive roles mapped from `finance-team` even without being a direct member.

There are two common approaches:

### Approach A — Directory Provides Transitive Queries

Some directories offer matching rules or vendor-specific APIs to query indirect membership.

For example, Active Directory supports matching rule in chain:

```text
(member:1.2.840.113556.1.4.1941:=uid=linh,ou=people,dc=example,dc=org)
```

OID `1.2.840.113556.1.4.1941` is an AD extension, not a portable filter across all LDAP servers. Verify server support, search permissions, performance, and result limits.

### Approach B — Application Traverses Parent Groups

With schemas storing group DNs in `member`, you can:

1. Find direct groups containing the user DN.
2. For each discovered group, find parent groups whose `member` contains that group's DN.
3. Repeat until no more parent groups exist.
4. Aggregate the discovered stable group IDs.

Pseudocode:

```java
Set<Name> visitedDns = new HashSet<>();
Deque<Name> frontier = new ArrayDeque<>(directGroupDns);
Set<String> groupIds = new HashSet<>();

int depth = 0;
while (!frontier.isEmpty() && depth < MAX_DEPTH) {
    // Process the entire level before incrementing depth.
    int nodesAtThisLevel = frontier.size();
    for (int i = 0; i < nodesAtThisLevel; i++) {
        Name current = frontier.removeFirst();

        if (!visitedDns.add(current)) {
            continue; // Already seen this group: avoid loops.
        }

        DirectoryGroup group = loadGroup(current);
        if (group.stableId() == null || group.stableId().isBlank()) {
            throw new IncompleteMembershipException(
                "A group has no configured stable identifier");
        }
        groupIds.add(group.stableId());

        for (DirectoryGroup parent : findGroupsContaining(current)) {
            if (!visitedDns.contains(parent.dn())) {
                frontier.addLast(parent.dn());
            }
        }
    }
    depth++;
}
if (!frontier.isEmpty()) {
    throw new IncompleteMembershipException("Maximum nesting depth exceeded");
}
```

This is illustrative pseudocode, not a complete implementation. `MAX_DEPTH` counts graph levels; also add caps on total nodes, query count, and deadlines. `IncompleteMembershipException` is an application-defined exception. Every parent group must be checked against the same naming context/allowlist and tenant policy.

### Loop Detection and Bounds Are Mandatory

A group graph can contain cycles:

```text
Group-A → Group-B
Group-B → Group-C
Group-C → Group-A
```

Without a visited set, the resolver can loop infinitely.

Enforce bounds:
- MAX_DEPTH: maximum nesting levels;
- MAX_GROUPS: maximum total groups traversed;
- MAX_QUERIES: maximum LDAP queries per request;
- DEADLINE: total time budget;
- ALLOWED_GROUP_BASES: permitted naming contexts;
- MAX_MEMBERS: maximum members processed.

If any bound is exceeded, return an incomplete authorization evaluation status and never grant privileges based on the partial graph already read.

### Do Not Confuse Nested Groups with Role Hierarchy

Nested LDAP groups represent membership structure. Role hierarchy is an application policy.

For example, group `finance-team` containing `invoice-approvers` does not automatically mean every permission of `APPROVER` becomes a permission of `FINANCE_TEAM`. Create a role hierarchy only when explicitly defined by business owners.

## 9. Mapping Groups to Role Codes and Spring Security Authorities

After obtaining group IDs, the application consults the allowlist mapping:

```java
public record RoleGrant(
    String roleCode,
    String scopeType,
    String scopeId
) {}
```

Example resolver:

```java
public interface GroupRoleMappingRepository {
    List<RoleGrant> findEnabledGrants(
        String sourceSystem,
        Set<String> groupStableIds
    );
}
```

Convert validated role codes into Spring Security authorities:

```java
import java.util.Collection;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

public final class AuthorityFactory {

    private static final Set<String> ALLOWED_ROLES = Set.of(
        "VIEWER",
        "APPROVER",
        "FINANCE_ADMIN"
    );

    private AuthorityFactory() {
    }

    public static Collection<GrantedAuthority> fromGlobalRoleGrants(
            Collection<RoleGrant> grants) {

        return grants.stream()
            // Only global roles may be represented as global authorities.
            .filter(grant -> grant.scopeType().equals("GLOBAL"))
            .map(RoleGrant::roleCode)
            .filter(ALLOWED_ROLES::contains)
            .map(code -> new SimpleGrantedAuthority("ROLE_" + code))
            .toList();
    }
}
```

In Spring Security:
- `hasRole("APPROVER")` typically checks the authority `ROLE_APPROVER`;
- `hasAuthority("invoice:approve")` checks that exact permission/authority string.

Do not prepend `ROLE_` twice. Never accept arbitrary role codes from LDAP `cn`, `description`, or user-editable attributes.

The `AuthorityFactory` example above converts only `GLOBAL` grants into global authorities. Do not flatten `TENANT` grants into a generic `ROLE_APPROVER`, because doing so strips away the scope. Retain scoped `RoleGrant` objects to check per resource using policies such as `canApprove`.

### Tenant-Aware Authorization

If `APPROVER` is only permitted to approve invoices for tenant `acme`, a global `ROLE_APPROVER` is insufficient.

Authorization must verify all of:
- User subject;
- Role code;
- Tenant/resource scope;
- Target resource being accessed;
- Other business rules such as invoice status or approval limits.

Example policy:

```java
boolean canApprove(
        Set<RoleGrant> grants,
        String tenantId) {

    return grants.stream().anyMatch(grant ->
        grant.roleCode().equals("APPROVER")
            && (
                grant.scopeType().equals("GLOBAL")
                || (
                    grant.scopeType().equals("TENANT")
                    && grant.scopeId().equals(tenantId)
                )
            )
    );
}
```

This is only an example policy. Never use a tenant ID from a request without verifying the user is authorized to access that tenant.

## 10. Integrating with Spring Security

Role mapping results can be wired into the authentication flow via Spring Security extension points.

Options:

- `LdapAuthoritiesPopulator`: retrieves additional authorities from LDAP when using an LDAP authentication provider;
- `DefaultLdapAuthoritiesPopulator`: suitable for simple group searches and cleanly structured role attributes;
- `GrantedAuthoritiesMapper`: normalizes/transforms authorities after the authentication provider returns;
- Custom authorization service: ideal when allowlist mapping, tenant scoping, nested group policies, multiple directories, and auditing are required.

Do not assume `DefaultLdapAuthoritiesPopulator` alone solves every application policy. For complex role mappings, implement a custom `LdapAuthoritiesPopulator` or a dedicated service, then construct authorities from verified role grants.

### Recommended Flow

```mermaid
sequenceDiagram
    participant Client
    participant Security as Spring Security
    participant LDAP as LDAP Directory
    participant Policy as Role Mapping Service
    participant DB as Application DB

    Client->>Security: Request with credentials/token
    Security->>LDAP: Authenticate user (if LDAP bind is used)
    LDAP-->>Security: Authenticated identity
    Security->>LDAP: Resolve direct/nested groups
    LDAP-->>Security: Group stable IDs
    Security->>Policy: Map group IDs + source + subject
    Policy->>DB: Load enabled group-role mappings
    DB-->>Policy: Role grants + tenant scopes
    Policy-->>Security: Granted authorities / role grants
    Security-->>Client: Authentication context
```

In systems using OIDC/SAML, LDAP may act solely as a group/role enrichment source while authentication is handled by another IdP. In that case, link identities using `issuer + subject` or a provisioned stable directory subject key, never by email.

### Do Not Mix Authentication with Authorization

- Authentication answers who the user is.
- Authorization answers what the user can do on a specific resource.
- LDAP group membership is only one input to authorization.
- Role mapping is an application policy.

A user who binds successfully is not automatically allowed to call every endpoint. A user holding `APPROVER` cannot approve every invoice if the role is scoped by tenant, amount, or workflow.

## 11. Caching, Freshness, and Privilege Revocation

Membership lookups can be expensive, especially when expanding nested groups. Caching helps, yet stale privileges pose a security risk.

### Cache Keys

Use stable, namespaced identities:

```text
(source_system, source_subject_id)
```

If results depend on tenant or application client, include that scope in the cache key. Never use email as a cache key.

### Cache Policies to Define

- Maximum TTL for membership and role grants;
- When invalidation triggers after group membership changes;
- How to behave when LDAP is unavailable;
- Whether cached authorization is permitted during an outage;
- Maximum time window before revoked privileges take effect;
- How to invalidate existing sessions, tokens, or security contexts.

For sensitive privileges, long TTLs can allow removed members to retain access. Consider refreshing before critical operations or using reliable event/change tracking.

### Fail Closed When Data Is Incomplete

Distinguish three states:

| State | Meaning | Behavior |
| --- | --- | --- |
| COMPLETE | Membership query completed and policy was applied | Can evaluate roles |
| EMPTY | Query completed; no permitted memberships found | Grant no LDAP-derived roles |
| INCOMPLETE / UNAVAILABLE | Timeout, partial result, unhandled referral, ACL, or server error | Do not treat as empty; fail closed per policy |

Never catch all exceptions and return `Set.of()`. Treating LDAP errors as "no groups" causes false negatives and masks outages; unbounded caching preserves stale privileges indefinitely. Choose an explicit policy with TTLs and auditing.

## 12. Securing Group Management

Role mapping is only as safe as the administration of the membership source.

Principles:

1. Only identity/group owners may add or remove members in sensitive groups.
2. Separate group administration from role-mapping administration where separation of duties is required.
3. Never allow users to edit their own group membership or role-affecting attributes.
4. Never blanket-map every group whose name contains `admin`, `finance`, or `approver`.
5. Use an exact allowlist keyed by source and stable group identity.
6. Enforce tenant scope in application authorization.
7. Audit membership and role-mapping changes, including actor, timestamp, and source.
8. Periodically review members of privileged groups.
9. Maintain emergency revocation, cache invalidation, and session/token invalidation procedures.
10. Avoid logging full DNs or member lists containing unnecessary personal data.

If a group maps to `FINANCE_ADMIN`, permission to edit that group's membership is effectively partial permission to grant application administrator access. Govern it as a privileged access path.

## 13. Common Mistakes and How to Handle Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| User logs in but has no roles | Membership query missed or group is unmapped | Check source, DN, base, filter, and allowlist mapping |
| Every user receives `VIEWER` | Default role granted without policy | Grant roles only from approved mappings |
| Group rename breaks roles | Mapping keyed by `cn` or DN without migration | Use stable group IDs or a DN-mapping update workflow |
| Nested groups are ignored | Querying only direct membership | Explicitly define nested policy and implement traversal/transitive query |
| User gains access via out-of-tenant group | Scope not checked while expanding nested groups | Enforce allowed bases, tenant mappings, and resource authorization |
| Role persists after member removal | Stale cache/session/token | Enforce TTL, invalidation, refresh, and revocation flows |
| Unknown group generates a role | Mapping every group name to an authority | Use exact allowlists; deny unknown groups |
| Group search returns empty | Wrong schema/filter/base, ACLs, or no membership | Verify directory model and bind identity |
| `memberOf` misses groups | Backlinks not maintained, direct-only, or primary group | Verify server semantics; check `member`/primary group |
| Nested resolver loops infinitely | Missing visited set | Add loop detection, max depth/nodes, and deadlines |
| Directory error treated as no roles | Catching exceptions and returning empty set | Return `INCOMPLETE` status and fail closed |
| Cannot parse `uniqueMember` | `NameAndOptionalUID` syntax | Use a proper parser instead of treating it as a plain string |
| AD groups are skipped | Running `groupOfNames` query against AD | Use AD's actual schema and attributes |
| DN comparison fails | Comparing raw Strings or unnormalized DNs | Parse into `Name`; understand directory matching rules |
| `entryUUID` attribute missing | Server does not support it or operational attr not requested | Pick a supported identifier and request it explicitly |
| AD `objectGUID` produces wrong key | Calling `toString()` on byte array | Use a tested binary-to-canonical GUID converter |

## 14. Testing the Group-to-Role Model

Use a dedicated test directory with user and group fixtures. Never mutate privileged group memberships in production for testing.

### Suggested Fixture

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
employeeNumber: EMP-1001
cn: Linh Nguyen
sn: Nguyen

dn: cn=invoice-readers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: invoice-readers
member: uid=linh,ou=people,dc=example,dc=org

dn: cn=invoice-approvers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: invoice-approvers
member: uid=linh,ou=people,dc=example,dc=org
```

Mappings in the test database:

```text
CORP_LDAP / group-id-readers / VIEWER / GLOBAL
CORP_LDAP / group-id-approvers / APPROVER / TENANT:acme
```

Expected outcome: Linh receives global `VIEWER` and `APPROVER` for tenant `acme`. Accessing another tenant is denied approval by policy.

### Test Matrix

| Test | Scenario | Expectation |
| --- | --- | --- |
| **T1 — Direct membership** | User listed directly in `member` | Group is found |
| **T2 — No membership** | User belongs to no groups | Membership is COMPLETE and empty |
| **T3 — Unknown group** | User belongs to an unmapped group | No role generated |
| **T4 — Allowlisted group** | Group has a `VIEWER` mapping | Role is granted |
| **T5 — Privileged group** | Group maps to `FINANCE_ADMIN` | Granted only when mapping is enabled and policy permits |
| **T6 — Group rename** | DN/CN changes while stable group ID stays fixed | Mapping still resolves |
| **T7 — DN rename** | User entry is renamed/moved | Directory references and user identity resolve properly |
| **T8 — Nested group** | Parent group contains child group containing user | Outcome matches chosen nested policy |
| **T9 — Nested cycle** | A contains B, B contains A | Resolver terminates without infinite loop |
| **T10 — Max depth** | Nested chain exceeds bound | Result is INCOMPLETE; no privileges granted from unverified part |
| **T11 — Cross-tenant group** | Nested group resides in another tenant's naming context | Rejected by allowlist/scope |
| **T12 — AD primary group** | User belongs only to primary group | Handled per AD-specific policy |
| **T13 — memberOf absent** | Server does not maintain backlinks | Uses chosen membership source; never assumes attribute exists |
| **T14 — Attribute ACL** | Service account cannot read membership | INCOMPLETE/denied; never treated as empty |
| **T15 — Referral/partial result** | Group search incomplete | Never computes roles from a partial graph |
| **T16 — LDAP unavailable** | Directory times out | Fail closed or bounded-TTL cache policy |
| **T17 — Cache revoke** | Member removed from group | Role revoked within revocation SLA |
| **T18 — Duplicate source ID** | Two directories share the same group ID | Source namespace prevents collision |
| **T19 — Tenant scope** | `APPROVER` mapped only to tenant `acme` | Cannot approve resources of another tenant |
| **T20 — Filter injection input** | DN contains special characters | Query builder encodes filter value; query hits the right entry |

### What to Assert

Do not assert only the returned `Set<String>`. Verify:

- Directory source and stable user identity;
- Stable group ID used for mapping lookups;
- Unknown groups generate zero authorities;
- Role scopes are preserved when building the security context;
- Nested groups expand strictly per policy;
- Loop, depth, query, and deadline limits trigger properly;
- LDAP errors never turn into empty membership;
- Cache invalidation/revocation takes effect within SLA;
- No cross-tenant role grants occur;
- Logs contain no credentials or sensitive member lists.

Mocking `LdapOperations` tests mapping logic, yet integration tests against a directory server with real schemas and ACLs are required to verify `member`, `memberOf`, nested groups, referrals, and attribute visibility.

## 15. Design Checklist

- [ ] Distinguished user identity, LDAP group, application role, and permission.
- [ ] Identified actual group schema: `groupOfNames`, `groupOfUniqueNames`, AD group, or custom schema.
- [ ] Selected one authoritative membership source (`member` or `memberOf`) per directory.
- [ ] Defined direct vs. nested membership semantics.
- [ ] Group mapping uses stable group identity and namespaced source.
- [ ] Not using `cn`, email, or raw DN as role codes.
- [ ] Explicit allowlist in place; unknown groups grant no permissions.
- [ ] Role codes and permissions managed by the application.
- [ ] Tenant/resource scope enforced in application authorization.
- [ ] Filters built with query builders/encoders, never raw string concatenation.
- [ ] DNs handled as `Name`, not arbitrary raw string comparisons.
- [ ] Nested resolver enforces visited set, max depth, node/query caps, and deadline.
- [ ] AD primary group and `objectGUID` handled with dedicated semantics when needed.
- [ ] LDAP errors, partial results, and empty membership clearly distinguished.
- [ ] Caches have TTLs, invalidation, and a revocation SLA.
- [ ] Privileged mappings have owners, audits, and periodic reviews.
- [ ] Integration tests cover schema, ACLs, nested groups, and tenant boundaries.

## 16. Self-Assessment Questions

**Question 1.** Is an LDAP group synonymous with an application role?  
**Answer:** No. A group is directory membership data; a role is an application business concept. An explicit allowlist mapping is required.

**Question 2.** Why shouldn't `cn` be used as a long-term group identity?  
**Answer:** `cn` can change and is not guaranteed unique. Use a stable identifier such as `entryUUID` or `objectGUID` when supported.

**Question 3.** How do `member` and `memberOf` differ?  
**Answer:** `member` normally stores user/group DNs on the group side; `memberOf` is a user-side backlink maintained by some directories. Not every server supports the same semantics.

**Question 4.** Does a direct membership search automatically include nested groups?  
**Answer:** No. You need either a directory-specific transitive query extension or application-level graph traversal with loop/depth limits.

**Question 5.** Why don't nested groups automatically imply a role hierarchy?  
**Answer:** Nested membership is directory structure; role hierarchy is application policy. They align only when business owners explicitly define it.

**Question 6.** What should the application do if a user belongs to an unmapped group?  
**Answer:** Grant no roles from that group. Unknown groups are ignored and can be audited for mapping administration.

**Question 7.** If LDAP times out, should you return an empty group list?  
**Answer:** No. A timeout is an `INCOMPLETE/UNAVAILABLE` state, distinct from a completed query with no memberships. Fail closed or apply an approved TTL-bounded cache policy.

**Question 8.** Should `APPROVER` allow approving across every tenant?  
**Answer:** Not by default. Role grants must retain tenant/resource scope, and authorization must validate the target resource's scope.

## References

- [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html)
- [RFC 4517 — LDAP Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517.html)
- [RFC 4511 — LDAPv3 Protocol](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 4514 — LDAP Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html)
- [RFC 4515 — LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515.html)
- [RFC 4530 — LDAP entryUUID Operational Attribute](https://www.rfc-editor.org/rfc/rfc4530.html)
- [Spring LDAP — Query Builder](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring LDAP — LdapOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html)
- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html)
- [Spring Security — GrantedAuthority](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html)
- [Microsoft — LDAP_MATCHING_RULE_IN_CHAIN](https://learn.microsoft.com/en-us/windows/win32/adsi/search-filter-syntax)
- [Microsoft — Group Objects](https://learn.microsoft.com/en-us/windows/win32/ad/group-objects)
