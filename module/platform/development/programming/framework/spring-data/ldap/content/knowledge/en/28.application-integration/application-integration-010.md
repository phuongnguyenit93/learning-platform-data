# Isolating Base DNs and Access Permissions per Tenant

## Learning Objectives

After this lesson, you will be able to:

1. Design a DIT tree so each tenant's data resides in its own subtree or naming context.
2. Distinguish the **ContextSource base DN** from **access permissions enforced by the LDAP server**.
3. Configure `LdapContextSource` and `LdapTemplate` per tenant, avoiding mutating the base DN on a shared bean.
4. Route queries based on the authenticated tenant rather than trusting a client-supplied tenant ID.
5. Combine tenant-scoped queries, repository facades, and directory-side ACLs to protect both reads and writes.
6. Design service accounts, group memberships, DN references, and connection pools following least-privilege principles.
7. Recognize differences between OpenLDAP ACLs, Active Directory DACLs, and other LDAP servers.
8. Run cross-tenant tests covering search, lookup, create, update, delete, rename, referrals, and error scenarios.

This lesson belongs to the **Application Integration** chapter of the `SPRING_DATA_LDAP` module. The module helps Java applications access LDAP directory services via Spring Data LDAP repositories, map hierarchical entries to Java objects, understand DNs, `objectClass`, schemas, repository/`LdapTemplate` queries, CRUD, safe filters, connection security, and directory testing.

In a multi-tenant application, each tenant requires its own data scope and access boundaries. Configuring a search base helps routine queries start in the right branch. However, security boundaries must be enforced by the LDAP server via ACLs or equivalent permission controls. If the application uses a bind identity with read access across the entire directory, merely changing the base DN in Java cannot stop a bug or malicious request from reading another tenant.

## 1. LDAP Data Model for Multiple Tenants

LDAP stores entries in a Directory Information Tree (DIT). A straightforward layout creates a separate container per tenant beneath a shared management OU.

### 1.1. Sample DIT Tree

```text
dc=example,dc=org
└── ou=tenants
    ├── ou=tenant-a
    │   ├── ou=people
    │   │   ├── uid=acct-1001
    │   │   └── uid=acct-1002
    │   ├── ou=groups
    │   │   └── cn=grp-hr
    │   └── ou=service-accounts
    │       └── uid=app
    └── ou=tenant-b
        ├── ou=people
        │   ├── uid=acct-1001
        │   └── uid=acct-2002
        ├── ou=groups
        │   └── cn=grp-sales
        └── ou=service-accounts
            └── uid=app
```

Two tenants can use the same `uid` value such as `acct-1001` because their full DNs differ:

```text
uid=acct-1001,ou=people,ou=tenant-a,ou=tenants,dc=example,dc=org
uid=acct-1001,ou=people,ou=tenant-b,ou=tenants,dc=example,dc=org
```

If business rules require globally unique IDs across the whole platform, the application must still enforce global uniqueness. If IDs are only unique within a tenant, treat the business key as the pair `tenantId + localId`.

### 1.2. Choose a Stable Tenant Key

Never use a company display name, email domain, or administrator name as the RDN if those values can change.

Prefer a stable tenant key, for example:

```text
ou=tenant-a,ou=tenants,dc=example,dc=org
ou=tenant-8f31c2,ou=tenants,dc=example,dc=org
```

When building a DN from a provisioned tenant key, use a DN builder API instead of string concatenation:

```java
import javax.naming.Name;

import org.springframework.ldap.support.LdapNameBuilder;

Name tenantBaseDn = LdapNameBuilder
    .newInstance("ou=tenants,dc=example,dc=org")
    .add("ou", trustedTenantKey)
    .build();
```

`trustedTenantKey` must come from a verified, allowlisted registry/configuration. The builder escapes the RDN value; it does not replace checking whether the tenant is actually provisioned or whether the actor is authorized.

Display names, contract codes, billing status, and login domains should live in separate attributes or a tenant management store. When a customer renames their company, the root DN does not need to change.

Never place secrets, access tokens, passwords, or sensitive personal data inside a tenant DN.

### 1.3. Separating Data by Entry Type

Inside each tenant, you can use stable branches:

| Branch | Contents | Example |
| --- | --- | --- |
| people | Tenant users/people | `uid=acct-1001` |
| groups | Groups and memberships | `cn=grp-hr` |
| service-accounts | Application/job identities | `uid=app` |
| devices | Tenant devices | `deviceId=dev-01` |
| policies | Configuration entries if schema allows | `cn=password-policy` |

Departments, locations, HR status, or teams should usually be attributes or group memberships. Avoid creating OUs for every organizational change if doing so forces DNs of large numbers of entries to change.

### 1.4. Three Common Isolation Models

| Model | Organization | Isolation Level | Operational Cost |
| --- | --- | --- | --- |
| Shared directory, tenant subtree | One naming context; each tenant gets an OU subtree and ACLs | Depends on ACLs and bind identity | Low to medium |
| Shared server, separate naming contexts | Each tenant has its own naming context/database on shared infra | Clearer boundary when ACLs/backends are configured properly | Medium |
| Dedicated directory/server | Each tenant has a dedicated endpoint or cluster | Stronger operational boundary | Higher |

Shared subtrees fit when tenants share schemas and operational policies. Separate naming contexts help when partitioning, backup/restore, or per-tenant replication is needed. Dedicated directories suit strict requirements around infrastructure isolation, encryption keys, data residency, or independent lifecycles.

No model guarantees security solely from DN structure. You still must verify ACLs, bind identities, admin rights, replication, backups, and secondary access paths.

## 2. Base DN and ACLs Solve Two Different Problems

This is the most important principle in this lesson.

### 2.1. Base DN Is the Client's Default Operation Scope

A Spring LDAP `ContextSource` can configure a base DN. Operations using relative DNs resolve beneath that base.

For instance, tenant A's `ContextSource` has base:

```text
ou=tenant-a,ou=tenants,dc=example,dc=org
```

When the application searches under:

```text
ou=people
```

the search executes inside:

```text
ou=people,ou=tenant-a,ou=tenants,dc=example,dc=org
```

Setting a base DN helps avoid forgetting the tenant subtree and repeating full DNs on every query. It also keeps repository/ODM mappings concise.

### 2.2. Base DN Is Not a Security Boundary

A client can attempt to send another DN, use another template, invoke a lower-level API, or instantiate a new `ContextSource`. If the bind identity has rights over tenant B, pointing the default `ContextSource` to tenant A will not stop access to tenant B.

Therefore:

- Base DN is a query scoping configuration.
- ACL is a server-enforced policy evaluated on every operation.
- Application authorization determines which tenants and use cases the current principal may access.
- Stable tenant routing ensures requests reach the right `ContextSource`/template.

All four layers must work together.

### 2.3. Why Must ACLs Live on the LDAP Server?

Suppose the application has a bug:

```java
// Bug: base is replaced with another tenant's branch.
LdapQuery query = query()
    .base("ou=tenant-b,ou=tenants,dc=example,dc=org")
    .searchScope(SearchScope.SUBTREE)
    .where("objectClass").is("inetOrgPerson");
```

If the active bind identity can read the entire directory, the LDAP server can return tenant B's data. The server has no way of knowing the application intended to access only tenant A.

If the bind identity is only permitted to read tenant A's subtree, the server rejects operations outside that scope even if the client alters the base DN.

That is why a base DN can never substitute for ACLs.

## 3. Resolving the Tenant from the Authenticated Identity

Tenant routing must rely on trusted data inside the security context.

### 3.1. Never Trust a Client-Supplied Tenant ID

All of the following can be tampered with on a request unless verified:

- HTTP headers such as `X-Tenant-ID`.
- Query parameters like `tenantId`.
- Path segments like `/tenants/{tenantId}`.
- Form fields or JSON properties.
- Client-supplied cookies.

A client can send tenant B even though the user belongs only to tenant A. If the backend uses that raw value to select a `ContextSource`, that is a horizontal cross-tenant authorization vulnerability.

### 3.2. Derive Tenant from Principal or Verify Membership

A secure flow:

1. Authenticate the user through the application's login mechanism.
2. Validate the token/session and issuer/audience/signature per policy.
3. Extract a tenant claim issued by a trusted identity provider, or resolve membership from an authoritative source.
4. Verify the user is permitted to access the target tenant.
5. Resolve the tenant key to a registered directory configuration.
6. Execute the operation using the matching template/identity.
7. Audit tenant, actor, operation, and outcome.

If a user is a platform administrator able to access multiple tenants, enforce dedicated administrative permissions and audit the target tenant per operation. Never infer cross-tenant rights solely from a generic role like `ADMIN`.

### 3.3. Separate Tenant Resolution from Repositories

Repositories should never read HTTP headers or guess tenants themselves. An application service or tenant-aware directory facade accepts the authenticated principal, checks permissions, and picks the directory.

```mermaid
sequenceDiagram
    participant U as API Client
    participant A as Authentication
    participant Z as Tenant Authorization
    participant R as Tenant Directory Registry
    participant L as LDAP Directory
    U->>A: Request + access token
    A-->>Z: Authenticated principal
    Z->>Z: Verify tenant membership
    Z->>R: Resolve trusted tenant key
    R-->>Z: Tenant-scoped LdapTemplate
    Z->>L: Search/update inside tenant subtree
    L-->>Z: Result or access denied
    Z-->>U: Authorized response
```

Repository fragments can handle LDAP mechanics. Tenant authorization and tenant routing belong in the application layer before invoking a fragment.

## 4. Configuring a Separate ContextSource per Tenant

For a finite set of tenants or tenants with stable configurations, the simplest approach is creating a separate `ContextSource` and `LdapTemplate` per tenant.

### 4.1. Tenant Directory Descriptor

Do not store passwords in a tenant descriptor record because default `toString()` methods can print passwords. Keep only identifying metadata and the template:

```java
package com.example.directory.tenant;

import org.springframework.ldap.core.LdapTemplate;

public record TenantDirectory(
    String tenantKey,
    String baseDn,
    LdapTemplate ldapTemplate
) {
}
```

Connection details and secrets belong in configuration/secret providers, never in DTOs returned by APIs.

### 4.2. Factory Creating ContextSource per Tenant

The example below assumes the tenant's service account lives inside the tenant subtree. When `ContextSource` sets the tenant's base DN, the bind user DN is configured relative to that base.

```java
package com.example.directory.tenant;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

public final class TenantDirectoryFactory {

    public TenantDirectory create(
            String tenantKey,
            String ldapUrl,
            String tenantBaseDn,
            String bindUserRelativeDn,
            String bindPassword) throws Exception {

        LdapContextSource contextSource = new LdapContextSource();
        contextSource.setUrl(ldapUrl);
        contextSource.setBase(tenantBaseDn);
        contextSource.setUserDn(bindUserRelativeDn);
        contextSource.setPassword(bindPassword);
        contextSource.afterPropertiesSet();

        return new TenantDirectory(
            tenantKey,
            tenantBaseDn,
            new LdapTemplate(contextSource)
        );
    }
}
```

Example for tenant A:

```text
tenantBaseDn:
ou=tenant-a,ou=tenants,dc=example,dc=org

bindUserRelativeDn:
uid=app,ou=service-accounts
```

Corresponding full bind DN:

```text
uid=app,ou=service-accounts,ou=tenant-a,ou=tenants,dc=example,dc=org
```

Verify bind DN semantics for your Spring LDAP version and `ContextSource` setup. If the service account lives outside the tenant subtree, configure the bind identity according to your `ContextSource` full/relative DN rules; never mutate a shared base DN during live requests.

### 4.3. Reading Secrets from a Secret Provider

Never hardcode passwords inside factories or source code. For example:

```java
public interface DirectorySecretProvider {
    String readSecret(String secretReference);
}
```

Configuration stores only references:

```yaml
directory:
  tenants:
    tenant-a:
      url: ldaps://ldap.example.org:636
      base-dn: ou=tenant-a,ou=tenants,dc=example,dc=org
      bind-user-dn: uid=app,ou=service-accounts
      password-secret-ref: secret/ldap/tenant-a
```

Passwords are read from a secret manager or environment secret mechanism. Never log resolved configurations, `ContextSource` properties, or exception messages that could leak sensitive details.

### 4.4. Never Mutate Base DN on a Shared ContextSource

Never write logic like:

```java
// UNSAFE: shared ContextSource is mutated per request.
contextSource.setBase(tenantBaseDn);
return ldapTemplate.search(query, mapper);
```

`ContextSource` is typically a singleton shared across threads. Two concurrent requests can overwrite each other's base DN:

- Request A sets tenant A's base.
- Request B sets tenant B's base.
- Request A proceeds with its operation while the context or subsequent operations see the updated base.

This causes cross-tenant access or elusive data bugs.

Configure endpoint, base, and identity once when constructing the `ContextSource`. For routing, select a pre-configured `ContextSource`/`LdapTemplate` for the tenant before invoking the operation.

### 4.5. Never Create a New ContextSource per Request

Repeatedly instantiating `ContextSource`/`LdapTemplate` causes:

- Increased connection counts and TLS handshakes.
- Wasted socket, thread, and pool resources.
- Difficult shutdown and reconnection lifecycle management.
- Too many connection pools as tenant count grows.
- Harder observability and credential rotation.

For finite tenants, initialize the directory registry at startup. For dynamic tenants, use a registry with explicit caching/lifecycle management, cap total context sources/pools, and close resources when a tenant is removed. Never create unbounded pools simply because new tenant keys appear.

## 5. Registry and Tenant-Aware Directory Facade

When serving multiple tenants, maintain a registry mapping verified tenant keys to their corresponding directories.

### 5.1. Registry Holds Only Provisioned Tenants

```java
package com.example.directory.tenant;

import java.util.Map;

public final class TenantDirectoryRegistry {

    private final Map<String, TenantDirectory> directories;

    public TenantDirectoryRegistry(
            Map<String, TenantDirectory> directories) {
        this.directories = Map.copyOf(directories);
    }

    public TenantDirectory require(String tenantKey) {
        TenantDirectory directory = directories.get(tenantKey);

        if (directory == null) {
            throw new IllegalArgumentException(
                "Tenant directory is not configured"
            );
        }

        return directory;
    }
}
```

The registry never constructs a tenant directory dynamically from an arbitrary DN sent in a request. Tenants must be provisioned via an authenticated admin workflow that validates schemas, ACLs, and secrets.

In production, map unconfigured-tenant errors to controlled application errors without exposing base DNs or connection info to clients.

### 5.2. Principal Carrying Tenant Context

Illustrative principal produced by the authentication layer:

```java
public record TenantPrincipal(
    String subject,
    String tenantKey
) {
}
```

Never accept `TenantPrincipal` from a JSON body. It must be built from an authenticated security context or resolved from authoritative membership data.

For platform admins accessing multiple tenants, rather than skipping checks, use an authorization service verifying that the actor may access the target tenant for that specific operation.

### 5.3. Service Selecting the Template Before Querying

```java
package com.example.directory.tenant;

import java.util.List;
import java.util.Optional;

import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import com.example.directory.PersonEntry;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class TenantPersonDirectory {

    private final TenantDirectoryRegistry registry;

    public TenantPersonDirectory(TenantDirectoryRegistry registry) {
        this.registry = registry;
    }

    public Optional<PersonEntry> findByUid(
            TenantPrincipal principal,
            String uid) {

        TenantDirectory directory =
            registry.require(principal.tenantKey());

        LdapQuery ldapQuery = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

        List<PersonEntry> matches =
            directory.ldapTemplate().find(
                ldapQuery,
                PersonEntry.class
            );

        if (matches.size() > 1) {
            throw new IllegalStateException(
                "UID is not unique inside the tenant"
            );
        }

        return matches.stream().findFirst();
    }
}
```

Here:

- `tenantKey` comes from the authenticated principal.
- The registry returns only pre-configured directories.
- Search base is `ou=people`, relative to the `ContextSource` tenant base DN.
- `SUBTREE` scope searches only within the current tenant's `people` branch.
- `uid` is passed as an assertion value via the query builder, never concatenated into a filter.
- When UID must be unique within a tenant, multiple matches signal an integrity error to alert on.

In a real application, add null/blank checks, use-case authorization, timeout/count policies, and appropriate logging. This example highlights the path `tenant → directory → query`.

### 5.4. Never Let Callers Pass Arbitrary DNs

Business APIs should accept stable local IDs like `uid` or `personId` and resolve them within tenant scope. Never let request bodies pass full DNs straight into lookup/update calls.

If a use case truly requires accepting a DN, parse it with `LdapName`, verify it lies beneath the allowed base DN, and still rely on server ACLs to block cross-tenant access. String prefix checks are insufficient because DNs involve escaping, RDNs, and matching rules.

### 5.5. Static Repositories or Dynamic Directory Facade?

| Scenario | Appropriate Approach |
| --- | --- |
| Single directory | One `ContextSource`, one `LdapTemplate`, standard repositories |
| Small fixed set of tenants | One `ContextSource`/template per tenant; optionally separate repository packages with `ldapTemplateRef` |
| Many dynamic tenants | `TenantDirectoryRegistry` and application facade selecting `LdapTemplate` by principal |
| Tenants with separate endpoints | Registry holding per-tenant endpoints/templates with lifecycle and health checks |
| Tenants sharing one endpoint with separate ACLs | Per-tenant bind identity and base `ContextSource`, or controlled identity routing |

`@EnableLdapRepositories` binds a repository configuration to one specific `LdapTemplate` via `ldapTemplateRef`. It does not dynamically switch templates per request's tenant claim. For dynamic tenants, a facade explicitly choosing the template is easier to verify than mutating beans or base DNs per thread.

## 6. Configuring ACLs on the LDAP Server

ACLs are the decisive protection layer. Syntax and structure depend on the LDAP product.

### 6.1. Principle of Least Privilege

Each tenant application identity should hold only the permissions needed on that tenant's subtree.

Reference permission matrix:

| Principal | Tenant A | Tenant B | Root Naming Context |
| --- | --- | --- | --- |
| `tenant-a-reader` | read | none | none |
| `tenant-a-writer` | business-scoped write | none | none |
| `tenant-b-reader` | none | read | none |
| `tenant-b-writer` | none | business-scoped write | none |
| `directory-admin` | task-scoped manage | task-scoped manage | audited admin rights |
| `anonymous` | none | none | approved public reads only |

If the application only performs lookups, use a reader identity. If writes are needed, separate writer identities or grant write access only on required attributes/operations. Never grant `manage`/admin rights to ordinary service accounts.

### 6.2. OpenLDAP: Subtree ACLs

OpenLDAP defines access control lists in server configuration. Illustrative `slapd.conf`-style example:

```text
access to dn.subtree="ou=tenant-a,ou=tenants,dc=example,dc=org"
    by dn.exact="uid=app,ou=service-accounts,ou=tenant-a,ou=tenants,dc=example,dc=org" write
    by self auth
    by * none

access to dn.subtree="ou=tenant-b,ou=tenants,dc=example,dc=org"
    by dn.exact="uid=app,ou=service-accounts,ou=tenant-b,ou=tenants,dc=example,dc=org" write
    by self auth
    by * none
```

Meaning:

- Tenant A's bind identity has write access inside tenant A's subtree.
- Tenant B's bind identity has write access inside tenant B's subtree.
- Users may authenticate against their own entries via the `self auth` rule.
- All other principals receive no access via `by * none`.

In this example, the `app` bind identity is a writer with write rights across its entire tenant subtree. That is still broad within the tenant; production should separate readers/writers and restrict writers to specific attributes/operations where business rules allow. For read-only access, replace `write` with `read`. If administrators need `manage`, add an explicit admin rule before `by * none` bound to a controlled group/identity.

This is a policy illustration, not a copy-paste config for every OpenLDAP deployment. ACLs are evaluated in order; placing tenant-specific rules relative to broader rules affects evaluation. With dynamic config (`cn=config`), `olcAccess` LDIF syntax differs from `slapd.conf` above. Convert syntax properly and validate server config before applying.

For Add/Delete operations, the server may check permissions on parent entry/`children` access as well as entry attributes. Do not assume write access on a DN subtree automatically permits every operation; test create/delete with the actual bind identity and ACLs.

### 6.3. Active Directory: DACLs on OUs

In Active Directory Domain Services, permissions are typically set via security descriptors/DACLs on OUs and inherited by child objects.

A common design:

- Create security groups `tenant-a-directory-readers` and `tenant-a-directory-writers`.
- Add the application's service accounts to the appropriate groups.
- Grant Read/List Contents/Read Properties on tenant A's OU to the reader group.
- Grant write permissions only on required attributes/operations to the writer group.
- Maintain inheritance across child OUs appropriately.
- Grant no permissions on tenant B's OU to tenant A's groups.
- Audit permissions inherited from the domain/root and privileged group memberships.

Exact permission names depend on object classes, attributes, and operations. DACLs can mix inherited and explicit ACEs; verify effective access using the actual service account rather than inspecting only top-level OU ACLs.

### 6.4. Never Rely on Application ACLs Instead of Directory ACLs

Application authorization protects normal request paths. However, if the bind credential can read the entire directory, a code bug or secondary endpoint can still expose another tenant's data.

Conversely, strong server ACLs do not replace business authorization. For example, a tenant A user may read subtree A yet still should not view payroll records or sensitive attributes of every user in tenant A.

You need both:
- Application authorization by actor, tenant, resource, and use case.
- Directory ACLs by bind identity, DN subtree, and attribute.
- Auditing to trace administrative and cross-tenant actions.

## 7. Isolating Permissions at the Attribute and Operation Level

Subtree separation alone is sometimes insufficient. A single tenant may hold data with differing sensitivity levels.

### 7.1. Attribute-Level Access

Example person entry:

```ldif
dn: uid=acct-1001,ou=people,ou=tenant-a,ou=tenants,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: acct-1001
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
telephoneNumber: +84-28-5550-0101
employeeNumber: E1001
userPassword: {SSHA}...
```

A directory app may need `uid`, `cn`, `mail`, and `telephoneNumber`. An HR admin service may need `employeeNumber`. Password verifiers or other sensitive attributes must not be returned to an application service merely because it can read the entry.

Separate identities per use case or apply attribute-level ACLs where supported by the server. Never request broader returning attributes than required.

### 7.2. Search, Compare, Read, Write, and Manage

Access level names and granularity depend on the server. OpenLDAP ACLs include levels such as `auth`, `compare`, `search`, `read`, `write`, and `manage`. Active Directory expresses permissions via extended rights, property sets, and ACEs.

Analyze each operation:

| Operation | Security Question |
| --- | --- |
| Bind/authenticate | Is this principal allowed to authenticate with this credential? |
| Search | Is searching permitted in this subtree and on these attributes? |
| Compare | Is evaluating assertions on this attribute permitted? |
| Read/lookup | Is reading this entry and these attributes permitted? |
| Add | Is creating children under this parent and writing required attributes permitted? |
| Modify | Is modifying these exact attributes permitted? |
| Delete | Is deleting this entry and handling related references permitted? |
| Modify DN | Is renaming/moving within the allowed boundary permitted? |

Never grant broad write/manage permissions when a use case only needs reading or updating one attribute. In particular, rename/move rights can relocate entries and affect references; govern them with dedicated policies.

### 7.3. Group Memberships Must Not Cross Tenants

Example group in tenant A:

```ldif
dn: cn=grp-hr,ou=groups,ou=tenant-a,ou=tenants,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: grp-hr
member: uid=acct-1001,ou=people,ou=tenant-a,ou=tenants,dc=example,dc=org
```

When adding a member, the application must:

1. Resolve the stable person ID within tenant A.
2. Verify the person entry belongs to tenant A.
3. Verify the group entry belongs to tenant A.
4. Check that the actor is authorized to change membership.
5. Write the current DN into `member`.
6. Audit actor, group, person ID, and tenant.

Never let an API accept an arbitrary member DN and add it to a group. A DN reference pointing to tenant B can establish cross-tenant links or leak relationships depending on ACLs and server behavior.

### 7.4. Manager, Owner, and DN-Valued References

Attributes like `manager`, `owner`, `member`, or `uniqueMember` store DNs. When an entry moves or is renamed, references may need updating according to directory/overlay semantics.

To preserve tenant boundaries:

- Only allow references to entries within the same tenant when business rules require isolation.
- Resolve stable IDs via tenant-scoped lookups before writing DNs.
- Verify references after renames/moves.
- Never trust client-supplied DN values.
- If cross-tenant relationships are explicitly permitted, enforce explicit policies, auditing, and safe reference resolution.

Subtree ACLs do not automatically verify that a DN value written into an attribute points to the same tenant. That is a separate business validation check.

## 8. Using Repositories Within Tenant Scope

Spring Data LDAP repositories bind to a specific `LdapTemplate`. Two primary strategies exist.

### 8.1. Fixed Tenants: Repositories Bound to Dedicated Templates

With a small, fixed number of tenants, configure separate repository packages:

```java
@Configuration
@EnableLdapRepositories(
    basePackages = "com.example.tenanta.repository",
    ldapTemplateRef = "tenantALdapTemplate"
)
public class TenantARepositoryConfiguration {
}
```

Tenant B uses another package and configuration:

```java
@Configuration
@EnableLdapRepositories(
    basePackages = "com.example.tenantb.repository",
    ldapTemplateRef = "tenantBLdapTemplate"
)
public class TenantBRepositoryConfiguration {
}
```

This makes tenant routing static and easy to audit. However, never generate thousands of repository proxies/configurations to represent dynamic tenants.

### 8.2. Dynamic Tenants: Facade Selecting LdapTemplate

With many tenants, a service facade accepts the principal and picks the directory from the registry. It can call `LdapTemplate` directly or delegate to a specialized component.

If you want a repository-like abstraction, build a domain facade exposing repository-style methods that require `TenantPrincipal` at the boundary. Never share a single repository proxy while mutating the `ContextSource` base DN before each request.

### 8.3. ODM Entities and Base DN

An entity can declare a relative base:

```java
@Entry(
    base = "ou=people",
    objectClasses = {
        "top",
        "person",
        "organizationalPerson",
        "inetOrgPerson"
    }
)
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;
}
```

When using tenant A's `ContextSource` base, `ou=people` resolves under tenant A. With tenant B's template, the same mapping class operates under tenant B's base.

Keep one consistent convention:
- `ContextSource` base is the tenant root.
- ODM base and query bases are relative DNs beneath the tenant root.
- `Name`/DNs passed to templates follow the relative/absolute semantics expected by your `ContextSource` version.
- Never set `ContextSource` base to the tenant root while also passing the full tenant DN in the query base, as that duplicates the DN or targets the wrong path.

Write integration tests verifying the actual resolved DN after combining `ContextSource` base, `@Entry` base, and `LdapQuery.base`.

## 9. Preventing Tenant Escape Across LDAP Operations

Isolating searches alone is insufficient. Every operation type must be checked.

### 9.1. Read/Lookup

- Look up by stable local ID within tenant base.
- If a caller supplies a DN, parse and verify it belongs under the permitted subtree.
- Rely on ACLs to reject unauthorized DNs.
- Never return raw LDAP error details that could disclose whether an entry exists in another tenant.

### 9.2. Add/Create

- Compute target DN from tenant context and stable ID.
- Never accept arbitrary parent DNs from requests.
- Validate `objectClass` and attributes against schema.
- Verify the service identity can Add only inside the tenant subtree.
- Test parent/`children` access permissions and collisions.
- Never let clients set privileged `objectClass` values or ACL-controlling attributes.

### 9.3. Modify/Update

- Resolve the entry by stable ID within the tenant.
- Update only attributes permitted by the use case.
- Never let callers send arbitrary `ModificationItem` lists.
- Server ACLs restrict editable attributes/operations.
- If using optimistic concurrency/version attributes, validate before writing.

### 9.4. Delete

- Verify tenant ownership and authorization.
- Check child entries, group memberships, and references.
- Apply retention/soft-delete policies if defined.
- Grant minimal Delete privileges.
- Audit stable ID and tenant key rather than logging only raw DNs.

### 9.5. Rename/Move

- Normally disallow tenant applications from moving entries outside the tenant root.
- When moving within a tenant, verify the new DN remains inside the subtree.
- Never allow moving into another tenant simply because a caller supplied `newSuperior`.
- Resolve the existing entry by stable ID.
- Test server ACLs for Modify DN; regular Modify rights do not necessarily include rename/move rights.
- Update DN-valued references per server/application policy.

### 9.6. Referrals and Aliases

Referrals can redirect clients to another endpoint or naming context. If automatic referral following is enabled, verify targets, TLS, credentials, and tenant boundaries. Never let a referral from tenant A point to tenant B and have the client follow it with a broadly privileged identity.

Alias dereferencing can also cause searches to visit entries outside expected bounds depending on directory and dereference policy. For tenant isolation, explicitly define alias/referral policies and test those cases.

## 10. Connection Pooling and Tenant Context Lifecycle

A `ContextSource`/`LdapTemplate` can manage connections across many operations. Multi-tenant routing raises requirements around identity and pool management.

### 10.1. Pools Must Bind to the Right Security Identity

If each tenant uses its own bind identity, configure a dedicated pool/`ContextSource` for that identity. Never take a pooled context bound as tenant A and reuse it as if it were tenant B.

Pay special attention to:

- Never changing bind DN/password on an active `ContextSource`.
- Never mixing connections authenticated for one tenant into another tenant's pool.
- Rotating secrets via clean context recreation/reinitialization lifecycles.
- Closing pools/contexts when a tenant is deprovisioned.
- Bounding total connections based on tenant count and real load.

### 10.2. Avoid Unmanaged ThreadLocal Tenant Routing

Some applications build a routing `ContextSource` backed by `ThreadLocal`. If misused, tenant context can leak across requests:

- Missing `ThreadLocal` cleanup in `finally`.
- Thread pools reusing threads for subsequent requests.
- Async tasks missing tenant context.
- Scheduled jobs running without a security principal.
- Reactive pipelines not pinned to a single thread.

Prefer passing tenant context explicitly into facades/services. If `ThreadLocal` is unavoidable, wrap it in an auto-clearing scope object, test async and exception paths, and never treat `ThreadLocal` as the sole authorization mechanism.

### 10.3. Tenant Lifecycle

When a tenant is created, suspended, or deleted:

- Provision/deprovision OUs and service accounts via administrative workflows.
- Apply ACLs before enabling traffic.
- Generate/rotate secrets.
- Initialize or close `ContextSource`/pools.
- Update the registry in a thread-safe manner.
- Ensure in-flight requests do not continue using revoked configs.
- Record audit logs for tenant state and change timestamps.

Never remove a registry entry before draining in-flight operations and closing pool resources safely.

## 11. Logging, Auditing, and Cross-Tenant Observability

Logs must support investigation without exposing credentials or excessive directory data.

### 11.1. Fields to Record

| Field | Purpose |
| --- | --- |
| Normalized tenant key | Identifies boundary |
| Actor / service identity category | Identifies executing principal |
| Operation | Search, lookup, add, modify, delete, rename |
| Resource stable ID | Identifies object without relying on mutable DNs |
| Directory endpoint alias | Identifies cluster/partition |
| Result category | Success, not found, access denied, limit, connection failure |
| Latency | Detects slow tenants or endpoints |
| Correlation ID | Connects request and LDAP operation |
| Authorization decision | Shows which policy allowed/denied |

Never log passwords, bind credentials, tokens, raw secrets, or full attribute values. DNs may contain personal data or internal topology; log them only when policy permits, otherwise log stable IDs and tenant keys.

### 11.2. Detecting Tenant Escape Attempts

Monitor signals such as:

- Tenant A request hitting tenant B's endpoint or template.
- Search base falling outside the registered tenant base.
- LDAP returning `insufficientAccessRights` on cross-tenant attempts.
- Spikes in `noSuchObject` after a tenant is disabled.
- Unusual spikes in accesses targeting out-of-tenant DNs.
- Tenant A service account binding or operating on a non-tenant-A endpoint.
- Referral targets outside the allowlist.

Alerts should distinguish misconfigurations from unauthorized access attempts. Never log raw filters containing user input purely for troubleshooting.

## 12. Testing Tenant Isolation

Tests must prove tenant A cannot read or alter tenant B, even if the application supplies the wrong base DN.

### 12.1. Two-Tenant Fixture

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=tenants,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: tenants

dn: ou=tenant-a,ou=tenants,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: tenant-a

dn: ou=people,ou=tenant-a,ou=tenants,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=acct-1001,ou=people,ou=tenant-a,ou=tenants,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: acct-1001
cn: Alice Tenant A
sn: A
mail: alice@tenant-a.example

dn: ou=tenant-b,ou=tenants,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: tenant-b

dn: ou=people,ou=tenant-b,ou=tenants,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=acct-1001,ou=people,ou=tenant-b,ou=tenants,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: acct-1001
cn: Bob Tenant B
sn: B
mail: bob@tenant-b.example
```

Both tenants use the same `uid` to prove uniqueness is tenant-scoped. In a real fixture, include service accounts and ACLs matching your test server.

### 12.2. Required Test Matrix

To test ACLs independently of the application's base DN, create a test-only `ContextSource` in an isolated test environment with its base set to the parent naming context and bind as tenant A's service account. Use that context to attempt accessing tenant B's DN. Never use that root-based `ContextSource` in production. If a test fails merely because a DN got concatenated wrongly against a tenant base, that does not prove server ACLs blocked access.

| Scenario | Action | Expected Outcome |
| --- | --- | --- |
| Tenant A reads user A | Bind tenant A, search base A | Returns Alice |
| Tenant B reads user B | Bind tenant B, search base B | Returns Bob |
| Tenant A searches shared UID | Search A for `acct-1001` | Returns only Alice |
| Tenant B searches shared UID | Search B for `acct-1001` | Returns only Bob |
| Tenant A switches base to B | Test-only root-based `ContextSource`, bind tenant A, search DN B | Server ACL denies or returns nothing |
| Tenant A looks up DN B | Test-only root-based context, bind tenant A, lookup DN B | Denied by ACL |
| Tenant A adds into B | Test-only root-based context, bind tenant A, pass parent DN in B | Server rejects |
| Tenant A modifies B | Test-only root-based context, bind tenant A, edit Bob's mail | Server rejects; Bob unchanged |
| Tenant A deletes B | Test-only root-based context, bind tenant A, delete DN B | Server rejects |
| Tenant A renames into B | Test-only root-based context, bind tenant A, use `newSuperior` in B | Server rejects |
| Tenant A adds member from B | Add Bob's DN to group A | Application validation rejects |
| Client spoofs tenant header | Principal A with header B | Resolver still picks A or returns forbidden |
| Principal missing tenant | Invoke facade | Rejected before bind/search |
| Unprovisioned tenant | Resolve from registry | Controlled configuration error |
| Disabled tenant | Send new request | Rejected per lifecycle policy |
| ACL updated | Revoke A's permission | Next operation is denied |
| Referral to another tenant | Server returns off-allowlist referral | Client does not follow |
| Connection pool | Send parallel A/B requests | Never reuses wrong bind identity |
| Async task | Run job with tenant context | Tenant passed explicitly without thread reliance |
| DN with special characters | Provision valid tenant key | Builder constructs DN cleanly without concatenation |
| Attribute-level ACL | Reader requests sensitive attribute | Server denies or omits attribute per policy |

### 12.3. Testing ACLs with Real Bind Identities

Mocking `LdapTemplate` cannot verify server ACLs. Critical tests must bind with each real service account inside the LDAP test environment:

1. Bind tenant A reader/writer.
2. Attempt operations in subtree A.
3. Attempt the same operations on subtree B.
4. Verify appropriate result codes/exceptions.
5. Bind tenant B and test the reverse direction.
6. Confirm data remained untouched after rejected operations.

Never use a directory admin account to run tenant isolation tests. Admin accounts can bypass ACLs or hold broad rights, producing misleading passes.

### 12.4. Testing Concurrency and Tenant Context Leakage

Run concurrent requests:

- Thread 1 handles tenant A.
- Thread 2 handles tenant B.
- Both search the same `uid`.
- Repeat for many iterations with a warmed pool.
- Inject mid-flight exceptions to test cleanup.
- Run async jobs and scheduled jobs with distinct tenant contexts.

Results must always match the principal's tenant, regardless of request ordering or thread reuse.

### 12.5. Testing Tenant Provisioning

A provisioning test should verify:

- Tenant base DN is created properly.
- Child OUs and schemas are valid.
- Service account is created in the expected tenant subtree or bind location.
- ACLs are applied before activating the tenant.
- Tenant A cannot read tenant B.
- Registry publishes the tenant only after health checks and ACL tests pass.
- Deprovisioning revokes credentials/pools and blocks new requests.

## 13. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Tenant A reads tenant B | Over-privileged bind identity; relying only on base DN | Per-tenant server ACLs per identity |
| Tenant B request queries A | Tenant resolver reads wrong claim or misconfigured registry | Resolve from authenticated principal; audit tenant/template |
| Per-request base DN mutation mixes data | Singleton `ContextSource` mutated | Create immutable per-tenant `ContextSource` |
| Shared `uid` across tenants picks wrong user | Searching at root or unscoped base | Use tenant-scoped base and composite business keys |
| Repository uses wrong template automatically | Wrong `ldapTemplateRef` or package scan | Separate configurations/packages and verify bean wiring |
| Tenant A adds member from tenant B | DN reference not validated | Resolve stable ID within tenant scope and validate membership |
| Service account has admin rights | Using admin credentials for app | Create least-privilege bind identities |
| Add/Delete denied despite write on entry | Missing parent/`children` access permissions | Verify ACLs for parent and specific operations |
| User bind fails | ACL missing `auth` on `userPassword` or wrong credential DN | Check bind identity, auth ACLs, and base semantics |
| Pool uses wrong tenant | Sharing pool across different bind identities | Separate pools per identity/security config |
| Tenant context lost in async tasks | Relying on non-propagated `ThreadLocal` | Pass tenant context explicitly |
| Referrals cross tenant boundaries | Uncontrolled referral following | Allowlist targets, verify TLS/credentials and policies |
| Isolation tests pass yet production fails | Tests used admin bind identity | Test with real tenant service accounts |
| Logs leak tenant details | Logging full DNs/filters/credentials | Log tenant key, stable ID, and result category |

## 14. Practice Exercise

A SaaS platform shares OpenLDAP across 200 tenants. Each tenant has its own OU under `ou=tenants`. The Spring Data LDAP app uses one `LdapTemplate` and a bind account with read access to the entire directory. Requests pass an `X-Tenant-ID` header to select the tenant.

A bug in the controller lets a client tamper with the header and read users from another tenant.

**Question A.** Why is changing `LdapQuery.base()` from `X-Tenant-ID` insufficient for security?

**Question B.** Where should the tenant ID come from, and what must be verified?

**Question C.** Name two ways to configure `ContextSource`/`LdapTemplate` to isolate tenants.

**Question D.** If using a singleton `ContextSource`, why must you never call `setBase()` per request?

**Question E.** What must OpenLDAP ACLs enforce if tenant A's bind identity attempts to search tenant B?

**Question F.** Why does testing as Directory Manager not prove tenant isolation?

**Question G.** If group A stores a `member` DN pointing to user B, where must checks happen?

**Question H.** The platform grows to 20,000 dynamic tenants; is creating 20,000 repository configurations appropriate?

**Question I.** When a tenant is disabled, how should the registry, secrets, and connection pools be handled?

**Question J.** How do you detect tenant context leakage under concurrent requests?

### Suggested Answers

- **A:** Base DN is only a client-selected scope; the bind identity still holds read access across the entire directory.
- **B:** Derive it from an authenticated principal/token or authoritative membership data; verify the actor is authorized to access that tenant.
- **C:** Fixed tenants can use dedicated `ContextSource`/`LdapTemplate` beans; dynamic tenants use a registry/facade selecting a pre-configured template per principal. Both require server-side ACLs.
- **D:** A singleton `ContextSource` is shared across threads; mutating it lets concurrent requests A/B overwrite each other's settings.
- **E:** ACLs must deny bind identity A on subtree B, even when a client sends a full DN or base B.
- **F:** Directory Manager has broad administrative privileges and does not reflect the actual permissions of a tenant service account.
- **G:** Enforce application validation before writing plus server ACLs/policies; a DN-valued attribute does not enforce same-tenant membership by itself.
- **H:** Do not create thousands of repository proxies/configurations. Use a tenant registry and application facade with bounded lifecycle and pooling.
- **I:** Reject new requests, revoke secrets/credentials, safely close pools/contexts, update the registry in a thread-safe manner, and audit.
- **J:** Run parallel A/B tests through the pool verifying endpoint, base DN, and bind identity per operation, including exception and async paths.

## 15. Core Takeaways

- **Base DN guides queries; server-side LDAP ACLs enforce permission boundaries.**
- Organize the DIT into tenant subtrees or naming contexts using stable tenant keys; never use frequently changing display names as RDNs.
- Tenant routing must rely on authenticated principals and authorization, never trusting raw headers/paths/query parameters.
- For fixed tenants, use dedicated `ContextSource`/`LdapTemplate` instances; for dynamic tenants, use a registry/facade explicitly picking the template.
- Never mutate base DN or bind identity on a singleton `ContextSource` serving concurrent requests.
- Service accounts should hold only necessary permissions within their tenant's subtree; separate readers and writers where appropriate.
- Check search, lookup, add, modify, delete, rename, group memberships, and DN-valued references.
- Prevent DNs from other tenants from entering `member`/`manager`/`owner` unless explicitly allowed by policy.
- Bind pools and connections to the right security identity; never share pools across different tenant bind accounts.
- Test using real tenant bind identities, cross-tenant attempts, concurrency, and referrals; never rely on admin accounts to verify isolation.
- Audit by tenant key, actor, stable ID, and operation; never log passwords, tokens, or sensitive data.

## References

1. [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html) — `ContextSource`, base DN, bind identity, and `LdapTemplate`.
2. [Spring LDAP — LdapContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/LdapContextSource.html) — configuring LDAP context sources.
3. [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html) — search, lookup, bind, modify, and delete.
4. [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html) — `EnableLdapRepositories` and `LdapTemplate` selection.
5. [RFC 4511 — Lightweight Directory Access Protocol: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html) — LDAP operations, search scopes, bind, modify, and result codes.
6. [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html) — DIT, naming contexts, schemas, and object classes.
7. [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html) — DN/RDN syntax and escaping.
8. [OpenLDAP Administrator's Guide — Access Control](https://www.openldap.org/doc/admin26/access-control.html) — ACL targets, access levels, ordering, and authorization identities.
9. [OpenLDAP Administrator's Guide — Access Control Configuration](https://www.openldap.org/doc/admin26/slapdconf2.html) — access directives and dynamic configuration.
10. [Microsoft — Access Control and Authorization](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/plan/security-best-practices/active-directory-domain-services-security-best-practices) — securing AD DS and managing permissions.
11. [Microsoft — Access Control Lists](https://learn.microsoft.com/en-us/windows/win32/secauthz/access-control-lists) — DACLs, ACEs, and the Windows permission model.
12. [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html) — filter syntax and escaping assertion values.
