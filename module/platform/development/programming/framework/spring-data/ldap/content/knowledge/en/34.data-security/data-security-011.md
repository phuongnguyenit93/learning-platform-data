# Isolating Data and Operation Permissions by Directory Branch

## Learning Objectives

After this lesson, you will be able to:

1. Design a Directory Information Tree (DIT) organized into data branches with clear administrative and security boundaries.
2. Distinguish client-selected query scope from access permissions enforced by the LDAP server.
3. Identify the authorization identity of an LDAP operation and understand the impact of shared bind accounts.
4. Separate permissions for search, read, compare, authenticate, add, modify, delete, and Modify DN.
5. Write subtree/attribute ACL policies following least-privilege principles on OpenLDAP and understand Active Directory's DACL model.
6. Configure Spring LDAP to use the right `ContextSource`/`LdapTemplate` and avoid accidental privilege escalation via service accounts.
7. Verify permissions across entries, attributes, parents, and DN-valued references.
8. Build negative integration tests proving a principal cannot read or modify branches outside its scope.

This lesson belongs to the **Data Security** chapter of the `SPRING_DATA_LDAP` module. The module helps Java applications access LDAP directory services via Spring Data LDAP repositories, map hierarchical entries to Java objects, and understand DNs, `objectClass`, schemas, repository/`LdapTemplate` queries, CRUD, safe filters, connection security, and directory testing.

In LDAP, DIT structure is often used to partition data by administrative unit, application, tenant, or object type. That structure aids query routing and permission organization. However, merely placing entries in separate OUs does not create a security boundary. The LDAP server must verify authorization identities and ACLs on every operation. The application must also authenticate callers, determine which branch they may operate on, and use least-privilege credentials.

## 1. Isolating Data via DIT Branch Structure

LDAP stores entries in a tree. A DN identifies an entry's location; entries beneath the same ancestor form a subtree.

### 1.1. Example Data Tree by Organizational Unit

An organization might separate employee data by unit:

```text
dc=example,dc=org
├── ou=people
│   ├── ou=engineering
│   │   ├── uid=emp-1001
│   │   └── uid=emp-1002
│   ├── ou=finance
│   │   └── uid=emp-2001
│   └── ou=human-resources
│       └── uid=emp-3001
├── ou=groups
│   ├── cn=engineering-readers
│   └── cn=hr-operators
└── ou=service-accounts
    ├── uid=app-engineering
    ├── uid=app-finance
    └── uid=app-hr
```

DN of an Engineering entry:

```text
uid=emp-1001,ou=engineering,ou=people,dc=example,dc=org
```

DN of a Finance entry:

```text
uid=emp-2001,ou=finance,ou=people,dc=example,dc=org
```

This structure allows placing separate policies on the Engineering and Finance subtrees. A service account serving Engineering can be granted access to the Engineering branch without permission to read the entire `people` subtree.

### 1.2. Choosing Branches Along Stable Boundaries

A branch should represent a meaningful boundary in terms of permissions, lifecycle, or administration.

| Branch | Data | Applicable boundary |
| --- | --- | --- |
| `ou=engineering` | Engineering personnel | Engineering apps, unit management |
| `ou=finance` | Finance personnel | Finance apps, data controls |
| `ou=human-resources` | HR profiles | Authorized HR teams |
| `ou=service-accounts` | Application identities | Separate credential administration |
| `ou=groups` | Groups and memberships | Scoped group management |

Avoid creating OUs for every minor change like project names, shifts, or temporary states. If data moves frequently between OUs, DNs and DN-valued references change along with them. A sound boundary should be stable enough that ACLs do not require constant edits.

### 1.3. A Subtree Is a Data Scope, Not Automatically a Permission Scope

Suppose an application sends a search with base:

```text
ou=engineering,ou=people,dc=example,dc=org
```

and `SUBTREE` scope. Normal searches traverse only the Engineering branch. Yet if the bind identity has permission to read the entire directory, a code bug could change the base to:

```text
ou=people,dc=example,dc=org
```

The LDAP server would still return Engineering, Finance, and HR entries. The search base is a client choice; ACLs are the policy enforced by the server.

Therefore, two independent layers are needed:

- The application restricts operations to branches permitted by business rules.
- The LDAP server rejects operations outside the authorization identity's privileges.

With only the first layer, a coding bug or abused endpoint can cross the boundary. With only ACLs while the app skips end-user permission checks, the service account can perform unauthorized business actions within its granted subtree.

### 1.4. Isolating by Naming Context or Subtree?

| Model | Characteristics | When appropriate |
| --- | --- | --- |
| Separate subtrees in one naming context | Multiple OUs share suffix, schema, and server | Units share infrastructure yet need different ACLs |
| Separate naming contexts | Each partition has its own suffix/database | Need independent backup, replication, delegation, or lifecycle |
| Separate directories/servers | Separate endpoints and infrastructure | Need strong operational isolation or strict compliance |

Subtree ACLs suffice for many internal applications. Separate naming contexts do not replace ACLs or application authorization. Separate directories increase isolation while adding independent operations, replication, monitoring, and credentials.

## 2. Identifying Who Executes an LDAP Operation

The LDAP server evaluates permissions based on the connection/operation's authorization identity. In Spring apps, this identity is typically the bind DN configured in `ContextSource`.

### 2.1. Service Accounts Acting on Behalf of End Users

An application usually binds using a service account:

```text
uid=app-engineering,ou=service-accounts,dc=example,dc=org
```

The app then looks up profiles for the logged-in user. From the LDAP server's perspective, all those operations are executed by `uid=app-engineering`. The server does not automatically know whether the original request came from Alice or Bob.

This has consequences:

- ACLs restrict only the service account, without distinguishing end users.
- If the service account can read all profiles, a bug in an application service can expose all profiles within that scope.
- Application authorization must verify actor, resource, and use case before calling LDAP.
- Audits must record both the application actor and the LDAP bind identity.

If the LDAP server must enforce permissions per end user, you can bind with user credentials or use an appropriate proxy authorization/SASL mechanism supported by the server. That is a distinct architectural choice; never pass user passwords across unnecessary layers or assume every LDAP server supports the same proxy authorization extension.

### 2.2. Separating Service Accounts by Branch and Role

Instead of a single broad-privilege admin account, create:

| Bind identity | Allowed branch | Role |
| --- | --- | --- |
| `uid=app-engineering-reader` | Engineering | Search/read directory attributes |
| `uid=app-engineering-writer` | Engineering | Update permitted attributes |
| `uid=app-finance-reader` | Finance | Search/read approved Finance data |
| `uid=app-hr-operator` | HR | HR operations per policy |
| `uid=directory-provisioner` | Assigned provisioning branch | Create entries and OU structures |

A service account should never get directory-admin rights merely because the app needs a few write operations. When reads and writes carry different risk profiles, separating read-only and writer identities limits impact if a credential leaks.

### 2.3. Never Use Root/Admin Identities in Routine Applications

OpenLDAP has a database `rootdn` setting; the root DN is exempt from regular ACL checks on that database. Active Directory likewise has privileged administrative identities.

Never use these identities as runtime application credentials. When an app binds as root/admin, subtree ACLs no longer provide the intended isolation.

Administrative credentials should be used only in controlled provisioning or maintenance workflows with auditing, secret rotation, and appropriate time limits.

### 2.4. Authentication and Authorization Are Two Different Things

- **Authentication:** verifies whether a principal knows a credential or satisfies the bind mechanism.
- **Authorization:** determines what a principal may do on which entries/attributes.

A user binding successfully does not mean that user may search the whole directory, read every attribute, or edit other entries. Conversely, a successful application login does not prove the LDAP service account has appropriate rights.

## 3. Authorizing by Operation and Attribute

Permissions on a branch are not a single read/write flag. LDAP has multiple operations with distinct access requirements.

### 3.1. Operation Matrix

| Operation | Permissions to consider | Policy example |
| --- | --- | --- |
| Bind/authenticate | Auth permission per server mechanism | User may verify their own credentials |
| Search | Search permission on filter attributes; read permission on returned attributes | Reader searches by `uid` and reads `cn`/`mail` |
| Compare | Compare permission on the checked attribute | Allows verifying a specific assertion |
| Lookup/read | Read permission on entries and attributes | Directory reads names/emails |
| Add | Permission to create children under parent and write valid attributes | Provisioner creates users in assigned OU |
| Modify | Modify permission per attribute | Writer updates `telephoneNumber` |
| Delete | Delete permission on entry and related parent/children rights | Deprovisioner deletes in-scope entries |
| Modify DN | Rename/move permission and rights on source/target parents | Operator moves within approved subtree |

Permission names and server evaluation semantics vary. Never infer that modify rights on an attribute automatically allow Add/Delete/Modify DN.

### 3.2. Search and Read Are Separate Permissions

A search may require:

1. Search permission on attributes used in the filter.
2. Read permission on attributes returned in results.

For example, an app searches users by `employeeNumber` yet returns only `cn` and `mail`. The directory can allow searching `employeeNumber` without allowing reading `employeeNumber` values in results. This is useful when an attribute is used for routing/lookup without needing to display it to callers.

In OpenLDAP, access levels such as `search` and `read` are hierarchically ordered; verify the effective permission of each rule. Do not grant broad `read` when the use case only needs `search`.

### 3.3. Attribute-Level ACLs

A person entry may contain:

```ldif
dn: uid=emp-1001,ou=engineering,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: emp-1001
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
telephoneNumber: +84-28-5550-0101
employeeNumber: E1001
userPassword: {SSHA}...
```

A directory app might need only `uid`, `cn`, `mail`, and `telephoneNumber`. Only an HR app should read `employeeNumber`. `userPassword` should never be read as normal data.

Design policy by need:

- Directory reader: search/read `cn`, `mail`, `telephoneNumber`, and `uid`.
- HR reader: read `employeeNumber` in assigned branches.
- Writer: modify only `telephoneNumber` or a specific attribute subset.
- Password self-service: use a dedicated password-change flow with appropriate permissions.
- Provisioner: add/delete within assigned OUs.

### 3.4. Attributes Can Be Multi-Valued

LDAP attributes such as `telephoneNumber` or `member` can hold multiple values per schema. Write permission on an attribute can allow changing the entire set of values, depending on server and operation. To add or remove a single value, the application must use the proper Modify operation, and ACLs may still govern only at the attribute level rather than per value.

Do not treat sending a small `ModificationItem` as a security boundary. Clients could craft another operation; server ACLs are what enforce permissions.

### 3.5. Password Attributes Have Their Own Policy

In OpenLDAP, `userPassword` is typically protected so users can authenticate without reading the verifier as a normal attribute. A common rule grants `anonymous` `auth` access to verify binds and `self` permission to change passwords, though actual policy depends on deployment.

Never return `userPassword` through `AttributesMapper`, ODM projections, debug logs, or REST responses. Never grant full-entry read access to a flow that only performs authentication.

## 4. OpenLDAP ACLs: Target, Who, and Access Level

OpenLDAP provides ACLs in `slapd` configuration. An access directive specifies target entries/attributes along with principals and access levels.

### 4.1. Structure of an Access Directive

General form:

```text
access to <what>
    by <who> <access>
    by <who> <access>
    by * <access>
```

- `what` selects protected entries or attributes, such as a DN subtree.
- `who` selects an authorization identity, group, or `self`/`anonymous`.
- `access` specifies the level such as `auth`, `compare`, `search`, `read`, `write`, or `manage`.
- Directives are evaluated in configuration order; specific rules must precede matching general rules.

OpenLDAP ACLs offer many target types, selectors, and control clauses. The examples below serve as policy templates; verify syntax against your server version and `slapd.conf` or `cn=config` setup.

### 4.2. Read-Only ACL for a Branch

Example allowing directory service accounts to read selected Engineering attributes:

```text
access to dn.subtree="ou=engineering,ou=people,dc=example,dc=org"
    attrs=uid,cn,mail
    by dn.exact="uid=app-engineering-reader,ou=service-accounts,dc=example,dc=org" read
    by dn.exact="uid=app-engineering-writer,ou=service-accounts,dc=example,dc=org" read
    by * none
```

This rule applies to the Engineering subtree and listed attributes. Other principals receive no access under this rule.

If you need `employeeNumber` in filters without returning its value to callers, grant `search` on that attribute and `read` on display attributes. For example:

```text
access to dn.subtree="ou=engineering,ou=people,dc=example,dc=org"
    attrs=employeeNumber
    by dn.exact="uid=app-engineering-reader,ou=service-accounts,dc=example,dc=org" search
    by dn.exact="uid=app-hr-reader,ou=service-accounts,dc=example,dc=org" read
    by * none
```

Actual outcomes depend on overall ACLs and directive ordering. Test both filtering on `employeeNumber` and requesting `employeeNumber` in the returning attributes list using each bind identity.

### 4.3. Separating Read and Write Permissions

You can write a dedicated rule for the writer:

```text
access to dn.subtree="ou=engineering,ou=people,dc=example,dc=org"
    attrs=telephoneNumber
    by dn.exact="uid=app-engineering-writer,ou=service-accounts,dc=example,dc=org" write
    by dn.exact="uid=app-engineering-reader,ou=service-accounts,dc=example,dc=org" read
    by * none
```

This rule confines writes to `telephoneNumber`. If the writer needs to read other attributes, grant `read` in an appropriate rule. Never grant `write` across the whole subtree when the use case only updates phone numbers.

### 4.4. Blocking Password Reads While Allowing Auth/Change per Policy

A common example for `userPassword`:

```text
access to attrs=userPassword
    by self write
    by anonymous auth
    by * none
```

This illustrative rule lets principals authenticate via bind and lets users change their own passwords via `self`. It does not let applications read password verifiers.

If HR/helpdesk performs password resets, design a dedicated group/operator and reset permissions per server; never grant `read` on `userPassword`. Some directories use extended operations or dedicated password-change policies, so never copy OpenLDAP rules verbatim to other products.

### 4.5. Add/Delete Permissions on Parent and Children

Add/Delete may require permissions on the parent entry or `children` pseudo-attribute, in addition to attributes of the created/deleted entry. For example, creating a user under the Engineering OU may require the writer/provisioner to have permission to create children under that OU.

Therefore, test separately:

- Adding an entry under an allowed parent.
- Adding an entry under another parent.
- Deleting an entry in an allowed branch.
- Deleting an entry in another branch.
- Deleting an entry that has children or references.
- Creating an entry with invalid `objectClass`/attributes.

Never conclude Add/Delete is allowed just because the writer can modify `cn`/`mail`/`telephoneNumber`.

### 4.6. ACL Ordering and Catch-All Rules

OpenLDAP evaluates access directives in order; the first rule matching the target governs evaluation of its `by` clauses. If a broad rule appears before a rule protecting sensitive attributes, the later sensitive rule may never be evaluated.

For example, if a subtree-wide `write` rule precedes a rule limiting `employeeNumber` reads to HR, the writer may gain unintended access. Place sensitive-attribute rules and specific rules ahead of general subtree rules, then test effective access using the actual service accounts.

Also review `by * none` and control clauses such as `break`/`continue`/`stop` in complex policies. Never edit production ACLs simply by inserting a rule without reading the entire existing rule order.

### 4.7. `slapd.conf` and `cn=config`

The `access to ...` examples above illustrate policy readability. With OpenLDAP dynamic configuration, ACLs are stored in the `olcAccess` attribute under `cn=config`, usually in LDIF format with ordered indexes.

Syntax, quoting, and rule modification mechanics differ from `slapd.conf`. Never paste a raw `slapd.conf` block into `olcAccess`. ACL changes require backing up config, reviewing order, applying in a test environment, and verifying permissions after reload.

## 5. Active Directory: DACLs, OU Inheritance, and Property Rights

Active Directory Domain Services uses security descriptors and Discretionary Access Control Lists (DACLs) to govern object permissions.

### 5.1. Delegating by OU

One organizational approach:

- Create security group `Engineering Directory Readers`.
- Create group `Engineering Directory Writers`.
- Add corresponding service accounts to those groups.
- Assign permissions on the Engineering OU.
- Allow necessary ACEs to inherit down to child objects.
- Do not grant equivalent permissions on Finance/HR OUs.

Readers may need List Contents and Read Properties to browse/read entries. Writers may need only Write Property for specific attributes. Provisioning needs Create Child on the parent; deprovisioning needs Delete Child or appropriate delete rights. Modify DN/move rights must be checked on both the source object and destination parent.

### 5.2. Using Object-Specific ACEs

Never grant GenericAll or Full Control to an application service account just to update a few attributes.

Instead:

- Grant Read Property for the properties that need reading.
- Grant Write Property for `telephoneNumber` if the writer only updates phone numbers.
- Grant Create Child for the exact object class on the OU if the service creates entries.
- Grant Delete Child / appropriate delete rights if the service deletes entries.
- Grant specific extended rights only if password resets or special actions are needed.
- Scope inheritance to the relevant object class/OU.

Exact permission names and ACE settings depend on admin tools, object classes, and property sets. Use Effective Access / Security tab or equivalent admin tooling to verify effective permissions.

### 5.3. Inheritance and Explicit ACEs

A DACL can contain both explicit ACEs and ACEs inherited from parents. An OU can block inheritance or hold special ACEs that make effective permissions differ from expectations.

When designing:

1. Inspect security descriptors of parent and child OUs.
2. Check inheritance flags and object-specific scopes.
3. Verify the service account's group memberships.
4. Check effective access on a real object.
5. Test operations using the application's bind identity.

Never rely on a screenshot of the parent OU's ACL to conclude every child object shares identical permissions.

### 5.4. Do Not Use Deny ACEs to Patch Overly Broad Allows

Deny ACEs interact in complex ways with explicit/inherited ACEs, group memberships, and canonical ordering. A more manageable approach is granting minimal Allow permissions to tightly scoped security groups and removing unnecessary broad Allows.

If Deny ACEs must be used, understand ACE ordering, inheritance, and effects across every group the identity belongs to; test effective access before deployment.

## 6. Integrating ACLs with Spring LDAP

Spring LDAP provides APIs to connect to and operate on directories; it does not replace the LDAP server's ACL engine. Every operation via `LdapTemplate` runs under the identity used by `ContextSource` to bind.

### 6.1. Configuring `ContextSource` with a Dedicated Identity

Example where the Engineering app uses a dedicated bind identity. The `ContextSource` base is the shared naming context; query bases constrain operations to the Engineering branch.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class EngineeringDirectoryConfiguration {

    @Bean
    ContextSource engineeringContextSource(
            DirectorySecrets secrets) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://ldap.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn(
            "uid=app-engineering-reader,ou=service-accounts,dc=example,dc=org"
        );
        source.setPassword(secrets.engineeringReaderPassword());
        return source;
    }

    @Bean
    LdapTemplate engineeringLdapTemplate(
            @Qualifier("engineeringContextSource")
            ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

This is a Spring configuration example. In production, fetch endpoints and secrets from configuration/secret managers; never hard-code or log passwords. When using a reader identity, write operations must flow through a separate writer template/identity and remain constrained by server ACLs.

`setUserDn` must receive the full DN from the root of the LDAP tree, even when `ContextSource` has a configured base. The base only makes DNs used in `LdapTemplate` operations relative. Thus the example sets the full bind DN, while search/query bases can be relative DNs beneath `dc=example,dc=org`.

### 6.2. Never Mutate Bind Identity or Base DN per Request

Do not do this:

```java
// UNSAFE: mutating a shared ContextSource while multiple requests use it.
contextSource.setUserDn(requestUserDn);
contextSource.setPassword(requestPassword);
contextSource.setBase(requestBaseDn);
```

`ContextSource` is typically shared across threads and may interact with a connection pool. Mutating identity/base on a singleton can cause concurrent requests to mix configurations or reuse connections bound with another identity.

Configure an immutable `ContextSource`/`LdapTemplate` for each security identity/branch policy. If routing is needed, select among preconfigured beans via a registry/facade; never mutate a shared bean.

### 6.3. One Template for Reader, One Template for Writer

Example:

```java
@Bean
LdapTemplate engineeringReaderTemplate(
        @Qualifier("engineeringReaderContextSource")
        ContextSource source) {
    return new LdapTemplate(source);
}

@Bean
LdapTemplate engineeringWriterTemplate(
        @Qualifier("engineeringWriterContextSource")
        ContextSource source) {
    return new LdapTemplate(source);
}
```

Application services inject the writer only into components that modify data. Query/reporting components receive only the reader template.

Bean separation prevents read code from accidentally writing with a broader identity. Yet bean names are not security boundaries; server ACLs must enforce the permissions of each corresponding bind DN.

### 6.4. Repositories and Base DNs

A Spring Data LDAP repository typically uses a specific `LdapTemplate` configured when creating the repository proxy. When an entity specifies `@Entry(base = "ou=engineering")`, that base is part of mapping/query config relative to the `ContextSource` base.

Do not automatically treat `@Entry(base=...)` as an ACL. If the template binds with a directory-wide identity, repositories or other calls can still access outside the branch. Use server ACLs to restrict the identity and verify real base DNs in integration tests.

For branches with different policies, configure separate repository packages/templates or use an application facade selecting preconfigured templates. Never swap `ContextSource` base/credentials per request.

### 6.5. Applications Using Service Accounts Must Authorize End Users

If every request binds as `app-engineering-writer`, the LDAP server sees only that service account. Before every operation, the application service must verify the actor has permission to:

- Read that resource.
- Edit the specific attribute.
- Delete entries or alter group memberships.
- Perform rename/move if the use case permits.

Never let controllers accept raw `ModificationItem`s, target DNs, or arbitrary LDAP filters from clients. Expose specific domain methods such as `updateTelephoneNumber(personId, value)` and resolve the DN yourself within the allowed branch.

## 7. Verifying DNs and DN-Valued References

A DN identifies an entry's location, yet a DN value stored inside an attribute does not by itself create a safe authorization relationship.

### 7.1. Never Check Subtrees Using String Prefixes

Do not write:

```java
if (requestedDn.toString().startsWith(branchBaseDn)) {
    // Allow access
}
```

String prefixes can fail due to RDN ordering, escaping, commas inside values, or equivalent DN representations. A string starting with text matching a base is not guaranteed to be a descendant of that DN.

Better approach:

- Accept a stable local ID in the API instead of a full DN.
- Build or resolve DNs from controlled branch configuration.
- If accepting a DN is unavoidable, parse into `LdapName` and compare RDN structure with tested logic.
- Even when application checks pass, rely on server ACLs to block out-of-scope operations.

### 7.2. Group Memberships Can Create Cross-Branch Links

Example Engineering group:

```ldif
dn: cn=engineering-readers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: engineering-readers
member: uid=emp-1001,ou=engineering,ou=people,dc=example,dc=org
```

When adding a member, the application should resolve the person ID inside the Engineering branch and verify the group belongs to the same boundary. Never accept an arbitrary member DN from a request.

If cross-branch membership is allowed, enforce an explicit policy, check permissions on both group and member, and audit the relationship. An ACL permitting edits to `member` does not necessarily check whether the DN value points to an object in the same branch.

### 7.3. Managers, Owners, and Other References

Attributes like `manager`, `owner`, `member`, `uniqueMember`, or custom DN-valued attributes can hold DNs. When a target entry is renamed/moved, references may need updating via server overlays or application workflows.

Clarify:

- Which attributes are DN-valued.
- Whether the server enforces referential integrity / link semantics.
- Who may edit references.
- Whether cross-branch references are allowed.
- How renames/deletes handle existing references.
- Whether stable IDs should also be stored to resolve new DNs.

Never assume every server automatically updates all DN-valued attributes.

## 8. Add, Modify, Delete, and Modify DN Within Boundaries

A subtree policy must evaluate each specific operation.

### 8.1. Add Entry

When creating a user under the Engineering OU:

```text
uid=emp-4001,ou=engineering,ou=people,dc=example,dc=org
```

The application must compute the DN from branch configuration and a stable ID. The server must check permissions on parent/children and on the new entry's attributes/`objectClass`.

Never accept an arbitrary `parentDn` from a request. If the application service account has directory-wide add permission, a controller bug could create entries inside the Finance OU.

### 8.2. Modify Attribute

A writer that only updates `telephoneNumber`:

- Resolves the user by stable ID within the branch.
- Validates the value against business rules.
- Sends a modification targeting only `telephoneNumber`.
- Relies on server ACLs to verify write access on the attribute.
- Reads back to confirm the change.

Sending a single `ModificationItem` in code does not replace ACLs. Another endpoint could send different modifications if the credential has broad privileges.

### 8.3. Delete Entry

Deletion may require rights on both the entry and parent/children depending on the server. Before deleting, the application must verify ownership, lifecycle state, child entries, and DN references.

Never use an account with directory-wide delete rights for single-branch deprovisioning. If subtree deletion is required, isolate it into a dedicated administrative workflow with approvals/audits and strict target-DN limits.

### 8.4. Rename/Move

Modify DN can change an RDN or move an entry to another parent. A user allowed to modify attributes is not automatically allowed to rename/move entries.

If moving is permitted within the same branch:

- Verify the source DN belongs to the branch.
- Compute the target DN from a parent allowlist.
- Verify the target DN stays within the branch.
- Verify the new parent exists.
- Check server permissions on both source and destination parents.
- Update DN-valued references per policy.
- Audit the stable ID and before/after DNs.

Never let an application identity move entries to another branch merely because a request passes a syntactically valid `newSuperior`.

## 9. Search Base, Aliases, and Referrals

Search scopes help apps locate the right region, yet mechanisms that widen scope must be examined.

### 9.1. Base and Scope

LDAP search has three common scopes:

| Scope | Coverage |
| --- | --- |
| `BASE` | Only the entry at the base DN |
| `ONELEVEL` | Direct child entries |
| `SUBTREE` | Base and all descendants |

The application should pick the narrowest base and smallest scope sufficient for the use case. However, this is an optimization and client-side defense-in-depth; server ACLs must still constrain the authorization identity.

### 9.2. Alias Dereferencing

If the directory contains aliases, searches may dereference aliases depending on configuration. An alias can point to an entry outside the branch the caller thinks it is searching.

For sensitive data:

- Define an explicit alias policy.
- Do not enable broad dereferencing unless the use case requires it.
- Test aliases pointing outside the branch.
- Ensure server ACLs are still enforced on the target.

### 9.3. Referrals

A referral can direct the client to another endpoint or naming context. If the client follows referrals automatically, govern targets, TLS, credentials, and trust boundaries.

Never follow arbitrary referrals from directory data without an allowlist. A referral can route operations to another server with different policies/identities. Where tenant/branch isolation matters, define an explicit referral policy and test out-of-scope referrals.

## 10. Connection Pools and Credential Isolation

Connection pools are a common source of bugs when an application uses multiple bind identities.

### 10.1. Pools Must Be Bound to One Identity

If Engineering reader and Engineering writer use different credentials, a connection pool must never mix connections of the two identities. Likewise, Finance and HR must not share a pool when ACLs depend on distinct bind DNs.

Principles:

- Configure each `ContextSource`/pool for one explicit security identity.
- Never alter user DN/password on a running `ContextSource`.
- Never reuse an authenticated context from one identity for another identity.
- Rotate secrets on a clear lifecycle.
- Close pools/contexts when an identity is revoked.
- Cap total connections and configure idle/validation timeouts.

### 10.2. Do Not Enable Pooling Without Understanding the Auth Model

Some pools keep bound connections open. If an app expects end-user binds yet the pool is configured with a service account, every operation may actually run as the service account. Conversely, if a pool reuses contexts across different identities, permissions can get mixed up.

Before enabling pooling:

1. Identify which identity binds each connection.
2. Verify whether connections are re-bound.
3. Verify whether pool keys include principal/credentials.
4. Test two differently privileged identities running concurrently.
5. Test behavior during credential rotation/revocation.

### 10.3. Separating Reader and Writer in Code

Create two beans with distinct qualifiers:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.LdapTemplate;

public final class EmployeeLookupService {

    private final LdapTemplate reader;

    public EmployeeLookupService(
            @Qualifier("engineeringReaderTemplate")
            LdapTemplate reader) {
        this.reader = reader;
    }
}

public final class EmployeeUpdateService {

    private final LdapTemplate writer;

    public EmployeeUpdateService(
            @Qualifier("engineeringWriterTemplate")
            LdapTemplate writer) {
        this.writer = writer;
    }
}
```

This structure makes code easy to review. However, if both beans bind using one identity with broad write privileges, naming them reader/writer does not reduce real privileges. Credentials and ACLs must match each role.

## 11. Auditing and Access Observability

ACLs may deny operations without explaining business context. Application logs and LDAP server logs must complement each other.

### 11.1. Recommended Audit Fields

| Field | Purpose |
| --- | --- |
| Application actor | User or workload initiating the request |
| LDAP authorization identity | Bind DN/service account executing the operation |
| Branch key | Requested data branch |
| Resource stable ID | Target object acted upon |
| Operation | Search, lookup, add, modify, delete, Modify DN |
| Attribute names | Attributes read/written, without necessarily logging values |
| Decision | Allowed, denied, not found, limit, error |
| Result code/category | Distinguish insufficient access, schema, conflict, timeout |
| Correlation ID | Links request to LDAP server logs |
| Latency | Tracks latency by branch/operation |

Never log passwords, tokens, bind credentials, or full attribute values. DNs may contain personal data; log raw DNs only when policy permits. Prefer stable IDs and branch keys.

### 11.2. Detecting Cross-Branch Behavior

Monitor for:

- Engineering service account searching DNs in Finance/HR.
- Unusual spikes in `insufficientAccessRights`.
- Application query bases differing from registered branch bases.
- Writers editing attributes outside the allowlist.
- Readers attempting Add/Modify/Delete.
- Referrals pointing to untrusted endpoints.
- Bind identities mismatching the selected template/branch.
- Connection pools returning results from the wrong branch.

Alerts should reference actor, bind DN, operation, and branch key. Avoid logging raw filters containing user data unless necessary.

## 12. Testing ACLs by Directory Branch

Unit tests checking application authorization are necessary yet do not prove server ACLs work. You need integration tests against a real directory or ACL-compatible test server, binding with the actual identities.

### 12.1. Two-Branch Fixture

Example data:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=engineering,ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: engineering

dn: uid=emp-1001,ou=engineering,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: emp-1001
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
telephoneNumber: +84-28-5550-0101
employeeNumber: E1001

dn: ou=finance,ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: finance

dn: uid=emp-2001,ou=finance,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: emp-2001
cn: Bob Tran
sn: Tran
mail: bob@example.org
telephoneNumber: +84-28-5550-0201
employeeNumber: F2001
```

Fixtures must be loaded by the test directory administrator before running ACL tests. Afterward, all authorization tests must bind using the respective service accounts, never the administrator.

### 12.2. Test Matrix by Identity

| Identity | Operation | Engineering branch | Finance branch |
| --- | --- | --- | --- |
| `engineering-reader` | Search/read `cn`, `mail` | Allowed | Denied / returns no data |
| `engineering-reader` | Modify `telephoneNumber` | Denied | Denied |
| `engineering-writer` | Read `cn`/`mail` | Allowed if policy grants | Denied |
| `engineering-writer` | Modify `telephoneNumber` | Allowed | Denied |
| `engineering-writer` | Modify `employeeNumber` | Denied unless granted | Denied |
| `finance-reader` | Search/read `cn`, `mail` | Denied | Allowed |
| `finance-writer` | Modify `telephoneNumber` | Denied | Allowed per policy |
| `provisioner` | Add under assigned OU | Allowed | Denied if out of scope |
| `engineering-writer` | Delete/Modify DN | Per dedicated policy | Denied |

Server responses may be `insufficientAccessRights`, empty results, or another error depending on the ACL/server and how the operation runs. Tests must assert that data is neither returned nor altered out of scope; never assume every server always returns the same result code.

### 12.3. Testing Search Filters and Returning Attributes

For `engineering-reader`:

1. Search by `uid` in Engineering.
2. Search by `employeeNumber` if search permission is granted.
3. Request returning `employeeNumber` in the attributes list.
4. Request returning `userPassword`.
5. Search all of `ou=people`.
6. Attempt lookup of a Finance DN.

Test search access and read access separately. A search returning entries while omitting sensitive attributes can be correct ACL behavior.

### 12.4. Testing Writes by Attribute

For `engineering-writer`:

- Modify `telephoneNumber`: allowed.
- Modify `mail` if not allowlisted: denied.
- Modify `employeeNumber`: denied.
- Add entry under Engineering: allowed only if writer holds provisioning role.
- Add under Finance: denied.
- Delete entry: denied without delete role.
- Modify DN into Finance OU: denied.
- Re-read entry after every failed operation to confirm no partial modification occurred.

### 12.5. Testing Permissions on Parents

Test Add/Delete separately because the server may check permissions on parents or `children`:

- Add under Engineering parent.
- Add under Finance parent.
- Delete child under Engineering.
- Delete child under Finance.
- Delete an OU containing children.
- Create an entry with an invalid `objectClass`.
- Attempt creating an already existing DN.

Never infer create/delete permissions from attribute modify permissions on an existing entry.

### 12.6. Testing Concurrency and Pools

Run concurrently:

- Request A binds as `engineering-reader`.
- Request B binds as `finance-writer`.
- Both access entries sharing the same `uid` across two branches.
- Repeat across a warmed-up pool.
- Trigger mid-operation exceptions to verify cleanup.
- Rotate credentials in the test environment and verify stale connections are not reused beyond policy.

Results must always match the selected bind identity and branch. No response may return the wrong entry due to mis-shared connections/contexts.

### 12.7. Testing with Real Identities, Not Admin

An integration test running solely with Directory Manager / root DN can read and modify everything, so it never verifies ACLs. ACL testing requires:

1. Provisioning fixtures via test admin.
2. Configuring ACLs.
3. Binding separately as each reader/writer/provisioner.
4. Running allowed operations.
5. Running out-of-scope operations.
6. Reading data back via an auditor/test admin to verify no unintended modifications.
7. Recording result categories and bind identities in test reports.

With OpenLDAP, run against a version/config close to production, including ACL order and backend type. With Active Directory, test using real domain identities and DACLs in a test OU.

## 13. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Reader can read the whole directory | Broad bind identity or using root/admin | Create per-branch identities and tighten ACLs |
| Correct search base yet other branches leak | Server ACL does not restrict service account | Configure server ACLs and test full DNs outside branch |
| Search finds no entries despite successful bind | Missing search access or wrong base/scope | Check filter attributes, search ACLs, and base |
| Entry appears yet attributes are missing | Has search access but lacks read on attributes | Grant read on exact attributes if business requires |
| Filter finds nothing even though entry exists | Missing search permission on filter attribute | Verify search access explicitly |
| Compare fails | Missing compare permission or attribute policy | Grant compare per use case |
| User bind succeeds yet cannot read other entries | Authentication does not imply authorization | Design separate search/read permissions |
| Writer can edit password/`employeeNumber` | Overly broad attribute ACL or wrong rule order | Place sensitive rules before general subtree rules |
| Add/Delete rejected | Missing parent/`children` permissions | Inspect parent ACLs and pseudo-attribute/operation rights |
| Modify DN crosses branches | Writer has overly broad rename/move rights | Restrict rights and validate source/destination |
| OpenLDAP ACL behaves unexpectedly | General rule precedes specific rule or wrong `olcAccess` order | Inspect rule order and effective access |
| AD user has unexpected rights | Inherited ACEs or broad group memberships | Inspect effective DACLs and inheritance |
| Reader app can still write | Reader bean wired to writer template/credential | Verify `@Qualifier`, `ContextSource`, and bind DN |
| Pool mixes identities | Pool not isolated per bind credential | Separate pools/contexts per security identity |
| Unit tests pass yet production ACLs fail | Tests used mocks or admin identities | Run integration tests with real bind identities |
| Logs cannot trace the actor | Logged only DN or result code | Log app actor, bind identity, branch, and correlation ID |

## 14. Practice Exercise

A Spring Data LDAP system has three branches: Engineering, Finance, and HR. A directory app needs to search users and read `cn`/`mail` in Engineering. An HR management app needs to read `employeeNumber` and update `telephoneNumber` in HR. Currently both apps bind using one service account with read/write rights over all of `ou=people`.

**Question A.** Why is having each app use a different search base insufficient to isolate data?

**Question B.** Propose bind identities and least-privilege permissions for the two applications.

**Question C.** Why must search permission and read permission be distinguished?

**Question D.** If `engineering-reader` has search permission on `employeeNumber` without read permission, what can the app do with that attribute?

**Question E.** Why must attribute-specific ACL rules precede general subtree rules?

**Question F.** Which permissions on parents might Add/Delete require beyond attribute rights?

**Question G.** Why should OpenLDAP root DN or Domain Admin never be used by applications?

**Question H.** How do you verify a writer can modify only `telephoneNumber`?

**Question I.** If every request binds with a service account, does the LDAP server know whether the end user is Alice or Bob?

**Question J.** Why must ACL tests use dedicated bind identities rather than an administrator?

### Suggested Answers

- **A:** Base is a client-chosen scope; a service account with rights over the whole `people` subtree can still switch bases and read other branches.
- **B:** `engineering-reader` only searches/reads `cn`, `mail`, and directory attributes; separate HR reader/writer accounts only read `employeeNumber` and modify `telephoneNumber` within HR.
- **C:** Search governs attributes used in filters; read governs returned values. You can allow searching without disclosing values.
- **D:** It can use `employeeNumber` in filters if search access exists, yet cannot read its value in results.
- **E:** OpenLDAP evaluates ACLs in order; an earlier general rule can prevent sensitive-attribute rules from taking effect.
- **F:** Create/delete child permissions on the parent or `children` access, depending on server and operation.
- **G:** Privileged identities can bypass ACLs or hold broad rights, defeating least privilege.
- **H:** Grant write solely on `telephoneNumber`, attempt modifying other attributes and confirm the server rejects them; re-read the entry to confirm nothing changed.
- **I:** No. The server sees only the app's bind identity unless user binds or a supported proxy authorization mechanism is used.
- **J:** Administrators hold broad rights and may bypass ACLs; tests must mirror the exact privileges of production apps.

## 15. Core Takeaways

- **Subtrees organize data; server ACLs enforce permission boundaries.** Client-chosen search bases are not security boundaries.
- Clearly identify the authorization identity seen by the LDAP server; if all requests use a service account, the server cannot automatically distinguish end users.
- Separate readers, writers, and provisioners by branch and responsibility; never use root/admin credentials for applications.
- Authorize search, read, compare, auth, add, modify, delete, and Modify DN individually per use case.
- Control both sensitive attributes and parent/`children` permissions for Add/Delete.
- With OpenLDAP, understand target, who, access levels, and ACL ordering; protect `userPassword` and place specific rules ahead of general rules.
- With Active Directory, verify DACLs, object-specific ACEs, inheritance, and effective access.
- Spring LDAP sends operations solely under the `ContextSource` identity; reader/writer beans must use genuinely distinct credentials when distinct privileges are required.
- Never mutate `ContextSource` or share pools across different bind identities.
- Verify DN-valued references, aliases, referrals, renames/moves, and group memberships within the same boundary.
- Integration-test ACLs with real service accounts; never use an administrator account to conclude isolation works.

## References

1. [RFC 4511 — Lightweight Directory Access Protocol: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html) — Bind, Search, Compare, Add, Modify, Delete, and Modify DN operations.
2. [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html) — DIT, entries, naming contexts, schemas, and object classes.
3. [RFC 4513 — LDAP: Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513.html) — authentication, bind, and security considerations.
4. [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html) — search filter syntax and assertion value escaping.
5. [OpenLDAP Administrator's Guide — Access Control](https://www.openldap.org/doc/admin26/access-control.html) — ACL targets, authorization identities, access levels, and rule ordering.
6. [OpenLDAP Administrator's Guide — Access Control Configuration](https://www.openldap.org/doc/admin26/slapdconf2.html) — access directives and `slapd`/`cn=config` configuration.
7. [Spring LDAP Reference — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html) — `ContextSource`, bind identity, and `LdapTemplate`.
8. [Spring LDAP — LdapContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/LdapContextSource.html) — configuring LDAP context sources.
9. [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html) — search, lookup, bind, modify, and delete operations.
10. [Microsoft — Access Control and Authorization](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/plan/security-best-practices/active-directory-domain-services-security-best-practices) — securing Active Directory Domain Services.
11. [Microsoft — Access Control Lists](https://learn.microsoft.com/en-us/windows/win32/secauthz/access-control-lists) — DACLs, ACEs, and the Windows permission model.
12. [Microsoft — Security Descriptors](https://learn.microsoft.com/en-us/windows/win32/secauthz/security-descriptors) — owner, DACL, SACL, and security descriptors.
