# Integrating LDAP According to the Organizational Identity Model

## 1. Objectives and Design Principles

Sonatype Nexus Repository typically sits among multiple user groups: developers, CI/CD, release managers, security, auditors, and administrators. When an organization already manages identities centrally using LDAP or Active Directory, LDAP integration enables users to log in to Nexus with organizational accounts and allows managing permissions via directory groups.

A good design answers four questions:
1. Which directory does Nexus connect to, over which secure protocol, and with which bind account?
2. Which base DN, filter, and identifier attribute does Nexus use to look up users?
3. Which LDAP/AD groups represent roles in Nexus?
4. If the directory loses connectivity, changes OU structure, or a user switches groups, how do permissions change?

Keep the two layers separate:
- **Authentication:** LDAP verifies identity and credentials.
- **Authorization:** Nexus decides which repositories that identity may browse, read, upload, delete, or administer.

LDAP confirming a valid user does not mean the user automatically has Nexus administrative privileges. Permissions must be mapped and granted via least-privilege roles/privileges.

**Scope:** This lesson guides LDAP/Active Directory integration with Nexus Repository 3. Menu names, LDAP realm configuration, supported attributes, group mapping capabilities, and failover depend on version/edition. Domains, DNs, and OUs below are illustrative; verify your schema and exact version documentation before deployment.

## 2. Organizational Identity Model

### 2.1. Example Directory Structure

Suppose Acme's LDAP domain is:

```text
dc=acme,dc=example
```

Illustrative structure:

```text
dc=acme,dc=example
├── ou=People
│   ├── uid=linh
│   ├── uid=minh
│   └── uid=ci-publisher
├── ou=Groups
│   ├── cn=nexus-readers
│   ├── cn=nexus-developers
│   ├── cn=nexus-publishers
│   ├── cn=nexus-release-managers
│   └── cn=nexus-admins
└── ou=ServiceAccounts
    └── uid=svc-nexus-ldap
```

Real directories may use sAMAccountName, userPrincipalName, uid, cn, nested groups, or different OUs. Before configuring Nexus, work with the directory owner to identify:
- LDAP/AD endpoints and standby servers.
- Base DNs for users and groups.
- Stable login attributes.
- Group schema and how membership is represented.
- Service account allowed to bind/search.
- CA certificates and TLS requirements.
- Lockout, password expiry, and account disable policies.

### 2.2. Using Functional Groups

| LDAP/AD Group | Organizational Purpose | Expected Nexus Permissions |
| --- | --- | --- |
| nexus-readers | View/download artifacts only | Read on permitted repositories |
| nexus-developers | Developers consuming artifacts | Read/browse on group repositories |
| nexus-publishers | CI or publishing teams | Add/upload to specific hosted repositories |
| nexus-release-managers | Release approvers | Release permissions per process |
| nexus-admins | Platform administrators | Administrative privileges per assignment |

Separating directory groups enables managing personnel lifecycles and permissions from a centralized source. However, LDAP groups only supply membership data; Nexus still requires mapping them to roles/privileges.

### 2.3. Avoiding Overly Broad Groups

Do not map Domain Users, All Employees, or Authenticated Users to roles with broad write permissions. Do not grant admin to a general IT group merely because they manage servers. Every group needs an owner, purpose, membership approver, and periodic review.

## 3. Authentication and Authorization Flow

```mermaid
sequenceDiagram
    participant U as User / CI
    participant N as Nexus Repository
    participant L as LDAP / Active Directory
    participant R as Nexus Roles & Privileges
    U->>N: Login with username/password
    N->>L: Bind/search user per config
    L-->>N: User entry and attributes
    N->>L: Verify credential
    L-->>N: Authentication result
    N->>L: Look up group membership
    L-->>N: Group memberships
    N->>R: Map group/user to roles
    R-->>N: Effective privileges
    N-->>U: Session and access permissions
```

The diagram shows the logical flow; exact bind/search details, membership caching, and processing order depend on Nexus version and realm configuration.

- LDAP answers whether the user's login is valid.
- Group membership helps Nexus determine roles.
- Nexus roles/privileges decide which actions the user can perform.
- A user may belong to multiple groups; effective permissions can be the union of multiple roles.
- When a user is disabled or removed from a group, when permissions change depends on sessions/caches and product mechanics.

Do not use LDAP group membership to infer permissions without verifying effective privileges in Nexus.

## 4. Preparing a Secure LDAP Connection

### 4.1. Choosing Endpoints and Protocols

The directory may provide LDAP over TLS (LDAPS) or LDAP with StartTLS, depending on organizational policy and Nexus version support. Example endpoints:

```text
ldaps://ldap01.acme.example:636
ldaps://ldap02.acme.example:636
```

Do not use clear-text LDAP across untrusted networks to transmit passwords or identity data. Use stable DNS hostnames and certificates with Subject Alternative Names (SANs) matching the hostname.

### 4.2. Trusting Certificates

If the directory uses an internal CA:
1. Obtain the root/intermediate CA from the PKI owner via a trusted channel.
2. Verify certificate fingerprints and validity periods.
3. Install the CA into the trust store actually used by JVM/Nexus per deployment instructions.
4. Test TLS from the exact host/container running Nexus.
5. Test every standby LDAP node.
6. Schedule CA/server certificate renewals and trust anchor updates.

Do not disable certificate validation or switch to clear-text LDAP to bypass trust errors. When TLS handshakes fail, investigate hostname, SAN, chain, expiry, protocol/ciphers, and trust store.

### 4.3. Read-Only Bind Account

Create a dedicated service account, such as svc-nexus-ldap, with bind/search/read permissions limited to required OUs.

Do not use Domain Administrator, directory manager/root accounts, or personal administrator accounts. Separate LDAP bind credentials from Nexus login credentials. Store the bind password in a protected secret/config mechanism per Nexus guidance; restrict read access and keep passwords out of Git, shell history, and logs.

### 4.4. Availability and Timeouts

Identify standby endpoints if the directory has HA. Test behavior when the primary LDAP is down, DNS fails, certificates expire, the bind account is locked/password expires, the directory is slow, or two nodes return different memberships.

Failover, connection pooling, and timeouts depend on Nexus version. Do not assume declaring two URLs automatically guarantees failover; test it.

## 5. Configuring User Search

### 5.1. Base DN

The user search base defines the directory subtree where Nexus searches for accounts. Example:

```text
ou=People,dc=acme,dc=example
```

Narrowing the base DN avoids matching unintended service accounts or out-of-scope users. If users span multiple OUs, coordinate with the directory owner to pick an appropriate base and understand how subtree search behaves.

### 5.2. Username Attribute

The login attribute must be stable and unique within the search scope. Common examples:
- uid in OpenLDAP.
- sAMAccountName in Active Directory.
- userPrincipalName if the organization uses UPN as login.

Do not change attributes by guesswork. Test valid users, aliases, names with special characters, and disabled accounts.

### 5.3. User Search Filter

Conceptual filter for OpenLDAP:

```text
(&(objectClass=inetOrgPerson)(uid={0}))
```

Conceptual filter for Active Directory:

```text
(&(objectCategory=person)(objectClass=user)(sAMAccountName={0}))
```

Placeholder {0} only illustrates where the username sits; exact syntax depends on the Nexus version's LDAP realm configuration. Verify configuration fields and how LDAP filter values are escaped before applying.

You can add active-user conditions using directory-supported attributes. Do not guess account status attributes; consult your organization's AD/LDAP schema and policies.

### 5.4. Escaping and Untrusted Input

Client-supplied usernames are untrusted input. If writing filters or verification scripts outside Nexus, use an LDAP library that escapes filter assertion values per RFC rather than raw string concatenation. Pay attention to characters like *, (, ), backslash, and null byte, which can alter filter semantics if unhandled.

## 6. Configuring Group Search and Membership

### 6.1. Group Base DN

Example:

```text
ou=Groups,dc=acme,dc=example
```

Limiting group scope keeps Nexus looking only at groups designed for repository access.

### 6.2. Membership Schema

OpenLDAP may represent membership on group entries via member, uniqueMember, or memberUid. Active Directory typically uses member on groups and may provide memberOf on users. Do not assume all LDAP servers share the same schema.

Clarify with the directory owner:
- Group object class and group name attribute.
- Whether membership resides on the group or the user.
- Whether DNs or usernames are stored as member values.
- Whether nested groups exist.
- Whether dynamic/expiring memberships exist.
- Whether disabled users remain members.

### 6.3. Nested Groups

If nexus-publishers is a member of nexus-developers, users in publishers may or may not be treated as members of developers depending on how Nexus/LDAP queries nested membership.

Do not assume nested groups expand recursively. Verify behavior on your exact Nexus version and directory schema. If unsupported or inconsistent, use direct groups dedicated to Nexus to keep permissions clear.

### 6.4. Group Mapping

Each group must be mapped to Nexus-created roles/privileges. Do not treat group names as proof of permission if role mappings are missing or mispointed.

## 7. Mapping LDAP Groups to Nexus Roles

### 7.1. Separating Roles by Action

| Logical Nexus Role | Illustrative Privileges | LDAP Group |
| --- | --- | --- |
| role-nexus-read | Read/browse approved repositories | nexus-readers |
| role-nexus-developer | Read developer group repositories | nexus-developers |
| role-nexus-publish-maven | Add/upload specific Maven hosted repo | nexus-maven-publishers |
| role-nexus-publish-npm | Add/upload specific npm hosted repo | nexus-npm-publishers |
| role-nexus-release | Specifically defined release permissions | nexus-release-managers |
| role-nexus-admin | Required administrative privileges | nexus-admins |

Actual role and privilege names must come from your Nexus version/format. This table shows permission targets, not guaranteed verbatim privilege names.

### 7.2. Least Privilege

Do not create a single Nexus User role with full permissions on all repositories. Separate:
- Read on group repositories needed for consumption.
- Upload only to hosted repositories of the right format.
- Delete/edit per process and limited to specific people.
- Repository administration for platform administrators.
- User/security administration for the responsible team.

A CI publisher typically needs to read dependencies through a group and upload artifacts to a hosted repo; it does not need to administer realms, create repositories, or delete another team's assets.

### 7.3. Cumulative Permissions

Users may belong to multiple groups and receive multiple roles. Restrictive roles do not necessarily override broader privileges from other roles. Check effective permissions of actual users, including LDAP mappings, local Nexus roles, built-in roles, anonymous access, and role inheritance.

Do not inspect roles individually; log in with a test account and verify allowed/denied actions.

## 8. Realms and Emergency Local Accounts

Nexus has a security realm mechanism to enable authentication methods. The LDAP realm must be configured and activated per version instructions. If multiple realms are active, order/priority can affect how users are verified; verify actual behavior before making changes.

### 8.1. Break-Glass Account

Maintain an emergency local admin account per policy to handle LDAP/DNS/certificate failures. The account must have a strong credential stored in a vault, not used daily, accessible only to authorized personnel, with checkout/audit/rotation and periodic testing.

Break-glass is a controlled recovery mechanism, not a routine account. Do not create multiple ownerless local admins.

### 8.2. Identity Collision

Depending on version/configuration, LDAP users may be searched/logged in and mapped to roles as needed; do not assume all users provision identically. Verify how Nexus creates identities, stores user state, and handles local users sharing the same username.

Specifically test colliding local and LDAP usernames, users changing UPN/login attributes, deleted and recreated users with new DNs, or usernames reused for new hires. Never let a new account inherit a predecessor's permissions.

## 9. Deployment Workflow

### 9.1. Preparation

Work with the directory owner to obtain LDAP URLs, base DNs, user/group attributes and filters, bind account/read scope, CA chain, TLS policy, group names, timeout/failover expectations, and escalation contacts.

Document the current configuration, back up per Nexus procedures, and identify the fallback login path. Never store plaintext bind passwords in documentation/tickets.

### 9.2. Logical Configuration in Nexus

Menu names depend on version; in administration settings, locate Security/LDAP or the corresponding realm per documentation.

1. Configure LDAP server endpoints and TLS.
2. Test connectivity from the Nexus host/container to the directory.
3. Configure the bind DN/service account and credential.
4. Configure user base DN, login attribute, and search filter.
5. Configure group base DN, group object/name attribute, and membership.
6. Create Nexus roles/privileges per purpose.
7. Map LDAP groups to roles via the Nexus-supported mechanism.
8. Test authentication and authorization with sample accounts.
9. Move the LDAP realm into the primary login flow only after tests pass.

Some versions include test connection/user mapping features or differ in UI/API configuration. Use published features; never edit the database or internal files unless documentation requires it.

### 9.3. Test Matrix

| Test Identity | LDAP Status/Group | Action | Expected Result |
| --- | --- | --- | --- |
| dev-read-01 | Active, nexus-readers | Browse/pull | Repository read allowed |
| dev-read-01 | Not in publisher group | Upload hosted | Denied |
| ci-publish-01 | Active, publisher group | Upload to right hosted | Succeeds |
| ci-publish-01 | Publisher group | Admin UI/repository config | Denied |
| former-user | Disabled/removed from group | Login/action | Denied per policy |
| multi-role-user | Reader + publisher | Read and upload in scope | Only approved permissions |
| unknown-user | Does not exist | Login | Denied |
| break-glass-admin | Local account | Login during LDAP outage | Recovers per runbook |

Use test identities created/deleted by the directory owner; avoid using real employee accounts where possible.

## 10. Verification After Enabling LDAP

### 10.1. Authentication

Verify valid users can log in; wrong passwords and nonexistent users are denied; disabled/locked users are handled per policy; the bind account searches only the right OUs; TLS certificates are validated; and secondary LDAP works.

### 10.2. Authorization

Readers can download but not upload/delete; publishers upload to target hosted repos but cannot administer repositories; release managers have only approved actions; admins have scoped permissions; users outside groups are denied; and anonymous access does not accidentally widen permissions.

### 10.3. Group Changes and Revocation

Test moving a test user from publisher to reader:
1. Remove the user from the publisher group.
2. Add the user to the reader group.
3. Measure how long Nexus takes to reflect the new membership.
4. Check active logged-in sessions and new requests.
5. If needed, use supported logout/session/token revocation mechanisms.
6. Record cache/session delays and operational expectations.

Do not promise that removing a user from an LDAP group immediately terminates every session/token without verifying it.

## 11. Operations, Monitoring, and Auditing

Monitor connection failures, bind/search errors, anomalous authentication failures/successes, login latency/timeouts, TLS certificate expiry, service account lockouts/password expiry, group mapping changes, users granted roles, and repository actions by principal.

Audit logs must answer which user performed which action, on which repository, and when. Never log passwords, bind secrets, tokens, or raw credentials. Restrict log readers because usernames, groups, and paths can be internal information.

### 11.1. Membership Reviews

Directory owners and Nexus owners periodically review together:
- Who is in nexus-admins?
- Do publisher groups still have the right members and CI service accounts?
- Do service accounts have excess permissions?
- Can unused legacy groups be retired?
- Were departed personnel disabled/revoked on time?
- Are any local accounts colliding with LDAP identities?

Joiner/mover/leaver processes must cover Nexus permissions so repository access does not linger after team moves or project departures.

## 12. Troubleshooting LDAP

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Connection timeout | DNS, firewall, routing, or LDAP down | Resolve hostname, port, network path, server health |
| TLS handshake/certificate error | Untrusted CA, SAN mismatch, expired cert | Chain, hostname, JVM trust store, expiry |
| Bind failed | Wrong DN/password, account locked/expired | Bind DN, secret rotation, account status |
| User not found | Wrong base DN/filter/attribute | Search base, login attribute, filter |
| Can log in but lacks permissions | Wrong group search/mapping/role | Group base, membership attribute, role mapping |
| User has too many permissions | Group overlap/cumulative roles | Effective privileges, nested groups, anonymous/local roles |
| Nested group not recognized | Behavior differs from expectation | Verify support; use direct groups if needed |
| LDAP primary down | Failover not working | Secondary, timeouts, and DNS |
| User removed from group still acts | Session/token/cache still valid | Logout/revoke via supported mechanism |
| Admin locked out | Realm/realm order or directory outage | Break-glass per runbook, restore LDAP |
| Only CI gets 401/403 | CI uses a different identity than developers | Secrets, service account, role mapping, endpoint |
| Slow login | Broad search scope/poor filter/LDAP latency | Base DN, directory indexes, timeouts, pool |

Runbook:
1. Record timestamp, Nexus version, LDAP endpoint, and request/correlation ID.
2. Classify the failure: connectivity, TLS, bind, user search, authentication, or authorization.
3. Check DNS/network from the Nexus host/container.
4. Verify certificate chain and trust store.
5. Test the bind account with an approved directory tool; do not log secrets.
6. Test user search with the configured base DN/filter.
7. Check group memberships and effective roles in Nexus.
8. Check sessions/caches and revocation timing.
9. If needed, switch to standby endpoint or break-glass per runbook.
10. After recovery, re-verify test account permissions and audits.

Do not modify filters, role mappings, or grant broad admin in production by guesswork just to let one user log in.

## 13. Directory Changes and Nexus Upgrades

LDAP integration is impacted when the organization changes domains/base DNs, moves OUs, changes login attributes, group naming/schemas, nested memberships, CAs, LDAPS endpoints, bind account passwords, or Nexus/Java runtimes.

Before changes:
1. Confirm the target Nexus version and LDAP configuration capabilities.
2. Update staging configuration using a secure secret mechanism.
3. Test user search, group search, role mapping, and TLS.
4. Test old/new identities and deny cases.
5. Test failover and break-glass.
6. Roll out within a change window.
7. Monitor login, authorization, and audits.
8. Save redacted configs and a rollback plan.

When changing base DN or username attribute, evaluate existing identities in Nexus. Do not assume existing users automatically re-link cleanly to new entries if DNs/logins change.

## 14. Practice Scenarios

**Scenario A.** A user logs in successfully but cannot see repositories.

**Answer:** Authentication succeeded; authorization likely lacks group mapping or roles. Check group search base/filter, privileges, and effective permissions; do not change the LDAP password to fix permission errors.

**Scenario B.** A user is in nexus-publishers yet uploads return 403.

**Answer:** Verify Nexus finds the group per membership schema, the group maps to an upload role, the role targets the exact hosted repository/format, and the client uses the right identity.

**Scenario C.** All LDAP users fail to log in after certificate replacement.

**Answer:** Investigate TLS chain, SAN, expiry, and JVM trust store. Check every standby LDAP endpoint. Use break-glass only per runbook.

**Scenario D.** An employee leaves the publisher group yet still uses an open session.

**Answer:** New membership may not apply to active sessions/tokens/caches immediately. Check revocation mechanics, execute supported logout/session revocation, and verify new requests.

**Scenario E.** nexus-admins gains members after enabling nested groups.

**Answer:** Nested membership can pull in unintended groups. Test in staging, inspect membership graphs and role mappings; use direct groups with owners if needed.

**Scenario F.** The bind account gets locked after repeated failed logins.

**Answer:** This is the service account Nexus uses for bind/search, not a user password. Check credential rotation, lockout, secret store, and connectivity; coordinate with the directory owner to unlock per procedure.

**Scenario G.** Primary LDAP is down while secondary is healthy.

**Answer:** Verify failover is configured per version capability, timeouts are reasonable, and certificates/credentials are valid on secondary. Check logs to confirm requests failed over to the secondary endpoint.

## 15. Acceptance Checklist

- [ ] Directory owner confirmed endpoints, base DNs, schema, and group owners.
- [ ] Nexus version/edition supports the planned LDAP configuration.
- [ ] TLS/LDAPS or StartTLS verified from the Nexus host/container.
- [ ] CA chain, SAN, and certificate expiry are valid.
- [ ] Dedicated bind account has only required search/read permissions.
- [ ] User base DN, login attribute, and filter tested with test accounts.
- [ ] Group base DN, membership attribute, and nested-group behavior verified.
- [ ] LDAP groups mapped to least-privilege Nexus roles/privileges.
- [ ] Effective permissions, anonymous access, and local roles checked.
- [ ] Readers cannot upload; publishers are not admins; admin groups have owners.
- [ ] Break-glass local admin is protected and rehearsed.
- [ ] Runbooks exist for failover, timeouts, bind account rotation, and cert renewal.
- [ ] Session/cache/revocation behavior is understood and tested.
- [ ] Audits/logs contain no passwords, tokens, or bind secrets.
- [ ] Staging tests, rollback, and monitoring passed before production.
- [ ] Memberships reviewed per joiner/mover/leaver.

## 16. Conclusion

Effective LDAP integration starts with the organization's identity model: the directory provides owned users/groups; Nexus uses a minimal bind account to look up identities; TLS protects connections; and group mapping translates into properly scoped roles/privileges. Authentication and authorization must be tested separately.

Before production, test user search, group membership, allow/deny permissions, nested groups, session revocation, TLS, failover, and break-glass on staging. When the directory changes, re-evaluate base DNs, login attributes, and group mappings. This lets Nexus leverage centralized identity while keeping artifact access clear, auditable, and recoverable during LDAP disruptions.