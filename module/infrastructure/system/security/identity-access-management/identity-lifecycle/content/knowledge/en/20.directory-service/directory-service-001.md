# What Is a Directory in an IAM Identity Lifecycle Management System?

## 1. Directory Service Concept

A **directory service** is a system used to **store, organize, and look up information about objects** such as users, groups, devices, service accounts, and resources within an administrative scope. Unlike a simple phonebook that only contains names and phone numbers, a directory serves **identification, search, attribute management, group relationships, and access policies**.

For example, an enterprise has thousands of employees. When an application wants to know which department the account `linh` belongs to, whether it is still active, or whether it belongs to the `project-p1-readers` group, the application or IAM system can consult the managed data in the directory.

Common functions include:

- **Storing objects**: users, groups, devices, computers, services, or schema-extended objects.
- **Organizing structure**: arranging objects by domain, organizational unit, container, or tenant depending on the product.
- **Structured lookup**: searching by attributes, groups, and directory scope.
- **Managing relationships**: which groups an account belongs to, who manages an object, and which attributes are inherited.
- **Supporting authentication**: some directories can verify credentials or integrate with Kerberos/other mechanisms.
- **Supporting authorization**: using groups, security identifiers, access control lists (ACLs), and other information as inputs for access decisions.
- **Synchronization**: providing changes to or receiving changes from HRIS, IAM, IdP, applications, and provisioning systems.

**A directory is not synonymous with the entire IAM system.** It is an important data and management component, but initial identity proofing, access approval, Joiner–Mover–Leaver (JML) management, auditing, and session/token revocation typically require coordination across multiple other systems.

### 1.1. A Brief Example

Suppose employee **Linh** is hired into the Data Analytics team:

1. HRIS confirms the employment relationship and a stable employee ID.
2. IAM creates or links Linh's identity.
3. The directory holds an account record with the required attributes: employee ID, display name, department, and status.
4. IAM adds the account to the `data-readers` group if policy and approvals permit.
5. The IdP uses the directory or data synchronized from the directory for authentication/identification.
6. The application checks permissions by group or by entitlements provisioned to the target.
7. When Linh changes roles or leaves the company, the directory must be updated **and** related systems must reconcile actual effective permissions.

This typical lifecycle illustrates that a directory enables **centralized object management**, but cannot replace the steps of granting and revoking permissions.

## 2. Why Is It Called a "Directory"?

Think of a directory as a **structured, governed address book**. Each object has an identity within the directory scope and a set of attributes describing it.

For example, a user may have:

| Logical attribute | Hypothetical value | Purpose |
|---|---|---|
| `identity_id` or `worker_id` | `W-5210` | Links to the authoritative HR source |
| `uid` or username | `linh` | Login name or lookup attribute |
| `displayName` | `Trần Minh Linh` | Human-readable display name |
| `mail` | `linh@example.org` | Contact and lookup |
| `department` | `DATA` | Policy-driven RBAC/ABAC input |
| `manager` | Manager reference | Approval workflows and org chart |
| `status` | `ACTIVE` | Condition for account usability |
| `groupMembership` | `data-readers` | Group-based permission relationship |

The field names in this table represent a **logical model**, not a single unified LDAP schema: Active Directory Domain Services (AD DS), OpenLDAP, and cloud directories differ in attributes, syntax, and storage mechanisms.

### 2.1. Characteristics of a Directory

Many traditional directories are optimized for:

- **Read-heavy lookups and controlled updates**.
- **Hierarchy or partitioning** to define administrative scope.
- **Schema-governed data** and attribute validation rules.
- **Indexing** for searching people, groups, and attributes.
- **Replication** across servers to improve availability.
- **Granular read/write permissions** over objects and attributes.

Specific characteristics depend on the product. Not every directory should be treated as a relational database, an LDAP server, or a complete IdP.

## 3. How Does a Directory Differ from HRIS, IAM, IdP, and a Database?

This distinction is especially important in the **identity lifecycle**.

| Component | Primary responsibility | What it does not guarantee by itself |
|---|---|---|
| **HRIS/HCM** | Personnel records, start/termination dates, contracts, and employment events | Does not prove the person logging in is the employee; does not manage every application account |
| **Directory service** | Stores/looks up objects, attributes, and groups; sometimes supports authentication | Does not independently approve all permissions or handle the full JML lifecycle |
| **IAM/IGA** | Coordinates identities, approvals, authorization, SoD, access reviews, and reconciliation | Requires data sources and enforcement mechanisms at target systems |
| **Identity Provider (IdP)** | Authenticates users, enforces MFA, issues SSO/federation assertions, manages sessions | Does not automatically know every local permission in every application |
| **SCIM / provisioning** | Protocol/mechanism to sync users, groups, and status to applications | Does not replace LDAP bind, SSO, or business authorization policies |
| **Target application** | Manages sessions, local accounts/roles, and enforces data permissions | Not necessarily the authoritative source of personnel data |
| **RDBMS** | Stores business data and executes general queries/transactions | Does not inherently provide standard identity schemas, protocols, and relationships |

For example: HRIS confirms `W-5210` has left; IAM calculates that their permissions must be revoked; the directory disables the account or removes groups; the IdP blocks new authentications; SCIM/APIs update the account in SaaS; and the application revokes sessions and enforces updated roles. **No single step completely replaces the others**.

### 3.1. A Directory Can Be a Source of Truth, but Not for Everything

A directory can be the **authoritative source for technical attributes** such as username, object ID, internal groups, or account status. However, **contract start and end dates** typically must come from HRIS or a designated contract system.

It is necessary to define the **authoritative source per attribute** to avoid synchronization loops: the directory updating HRIS and HRIS overwriting the directory without clear ownership rules.

## 4. Directory Data Model: Entry, Attribute, and Schema

In directory systems using **LDAP (Lightweight Directory Access Protocol)**, data is typically represented as **entries**. Each entry has a **Distinguished Name (DN)** and a set of attributes.

### 4.1. What Is an Entry?

An entry may represent:

- A user (user/person).
- A group.
- An Organizational Unit (OU).
- A computer, device, or service account.
- Any resource permitted by the schema.

An entry contains attributes such as `cn`, `sn`, `uid`, `mail`, or `member`, depending on the object class and server.

### 4.2. What Is an Attribute?

An **attribute** is a named data field with a specific type/syntax. Some attributes are single-valued, while others allow multiple values. For example:

- `cn`: common name.
- `sn`: surname or family name according to the schema.
- `mail`: email address.
- `member`: list of member DNs in a `groupOfNames` group.
- `objectClass`: describes the object type and schema constraints.

Do not assume every attribute exists on every server or carries the same meaning. For instance, `memberOf` may be a computed attribute or supported via a specific extension/product feature, and cannot always be read and written like a static stored field.

### 4.3. Schema and objectClass

A **schema** specifies which object classes an entry belongs to, which attributes are mandatory or allowed, and how values are compared. For example:

- `person` may require `sn` and `cn` under the corresponding LDAP schema.
- `inetOrgPerson` extends common attributes for people.
- `organizationalUnit` is used to represent an OU.
- `groupOfNames` is a group type that lists members by DN.

Systems have **extended schemas**, so do not take an example from one server and assume it applies verbatim to AD DS or a cloud directory.

## 5. Directory Information Tree, DN, and RDN

In traditional LDAP, entries are typically arranged in a **Directory Information Tree (DIT)**. The DIT is an identification tree and does not necessarily mirror the company's actual departmental org chart.

Example hypothetical tree:

```text
dc=example,dc=org
├── ou=People
│   ├── uid=linh
│   └── uid=an
├── ou=Groups
│   ├── cn=data-readers
│   └── cn=finance-readers
└── ou=Services
    └── uid=svc-report-sync
```

### 5.1. DN (Distinguished Name)

A **DN** uniquely identifies the position of an entry in the tree, for example:

```text
uid=linh,ou=People,dc=example,dc=org
```

Components of the DN:

- `uid=linh`: **Relative Distinguished Name (RDN)** of the entry within its parent container.
- `ou=People`: organizational unit/container holding the entry.
- `dc=example,dc=org`: domain components in the directory model.

The DN is used to locate an entry in the LDAP structure; **a DN should not be treated as an immutable user ID**. When an entry is moved to another OU or renamed, its DN can change.

### 5.2. Stable Identifiers

To correlate identities across systems, organizations should use a **stable internal ID** and a vendor-supported immutable/low-churn attribute, such as `objectGUID` in Active Directory or `entryUUID` in some LDAP servers. These IDs have **product-specific scope and stability rules**; forest moves, migrations, or delete-and-recreate operations may require new mappings.

**Email, DN, display name, and username should not serve as the sole correlation key**: they can change, collide, or be reused.

## 6. What Is LDAP and How Is a Directory Accessed?

**LDAP** is a protocol that allows clients to **look up and manage directory information**. An LDAP server implementing the directory model can accept search and entry modification requests according to granted permissions.

Typical operations:

| LDAP operation | General meaning | IAM example |
|---|---|---|
| **Bind** | Establishes the authentication context for a connection | Service connector authenticates before querying |
| **Search** | Finds entries by base DN, scope, filter, and attributes | Looks up an account by worker ID |
| **Compare** | Compares an attribute against a value as supported by the server | Verifies a single attribute value |
| **Add** | Creates a new entry | Provisions a user or group |
| **Modify** | Changes attributes/values | Updates department or membership |
| **Modify DN** | Changes the RDN or moves the entry if supported | Changes OU/username |
| **Delete** | Deletes an entry | Cleans up accounts after retention period |
| **Unbind** | Terminates the LDAP session | Closes the connection in a controlled manner |

**LDAP is not synonymous with an HTTP API.** It has its own semantics, schema, session controls, and operations. SCIM is another way to manage users/groups, commonly using HTTP/JSON in modern applications; both protocols can coexist in an IAM architecture.

### 6.1. Base DN, Scope, and Filter

An LDAP search must answer:

1. **Where should the search start?** `base DN`.
2. **How deep should it search?** `scope`: base, one-level, or subtree per LDAP semantics.
3. **Which objects match the condition?** `filter`.
4. **Which attributes should be read?** Request only the needed data.

Example:

```text
Base DN: ou=People,dc=example,dc=org
Scope: subtree
Filter: (&(objectClass=inetOrgPerson)(uid=linh))
Attributes: dn, cn, mail, uid
```

The filter `(&(...)(...))` means **AND**. Common operators may include `&` (AND), `|` (OR), and `!` (NOT), with comparison expressions following valid LDAP syntax.

**User-supplied values must be escaped** according to the appropriate LDAP filter rules; never concatenate raw strings into a filter, as this can introduce **LDAP injection**. DNs and filters have **different escaping rules** and must not be mixed up.

### 6.2. Lookup Operation Example

An example using `ldapsearch` in a supported environment; hostnames, accounts, and DNs are all fictitious data:

```bash
ldapsearch \
  -H ldaps://directory.example.org \
  -x \
  -D "uid=svc-iam-reader,ou=Services,dc=example,dc=org" \
  -W \
  -b "ou=People,dc=example,dc=org" \
  -s sub \
  '(&(objectClass=inetOrgPerson)(uid=linh))' \
  dn cn mail uid
```

`-W` prompts interactively for the secret instead of placing the password on the command line. In production deployments, connectors should use approved service authentication mechanisms, **TLS with certificate/hostname verification**, least privilege, result size limits, and query timeouts.

Do not run broad unfiltered queries or grant overly broad read permissions on a production directory without policy approval and load assessment.

## 7. LDIF Example: User and Group

**LDAP Data Interchange Format (LDIF)** is a text format commonly used to describe entries and LDAP operations. A simple example:

```ldif
dn: uid=linh,ou=People,dc=example,dc=org
objectClass: top
objectClass: inetOrgPerson
uid: linh
cn: Tran Minh Linh
sn: Linh
mail: linh@example.org

dn: cn=project-p1-readers,ou=Groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: project-p1-readers
member: uid=linh,ou=People,dc=example,dc=org
```

Meaning:

- The first entry is a user following an illustrative schema.
- The second entry is a group with one member, referenced by DN.
- The `objectClass` lines determine which attributes are allowed/required by the schema.
- `member` represents group membership, which may affect permissions through authorization mechanisms outside LDAP.

**Do not copy sample LDIF into production without checking the schema.** Active Directory has its own user/group model, attributes, and operational rules; not all object classes in this example represent how users are provisioned in AD.

### 7.1. Group Membership Is Not the Final Entitlement

Being listed in `member` does not automatically prove permission to read a report. Permissions also depend on:

- Does the application use that group?
- Which role is the group mapped to?
- Is the role denied or restricted by ABAC?
- Are there nested groups, dynamic groups, or directly assigned permissions?
- Has the application synced the group change and refreshed its cache/session?

**Effective permissions** must be reconciled, not merely the presence of a membership line.

## 8. How Do Active Directory, OpenLDAP, and Cloud Directories Differ?

"Directory" is a **system concept**, not the name of a single product.

| Technology | Key characteristics | IAM considerations |
|---|---|---|
| **Microsoft Active Directory Domain Services (AD DS)** | Directory for Windows domains; user/group/computer objects, LDAP, Kerberos, Group Policy, domain controllers | Has SID/GUID, OU/domain/forest, group scope, and its own permissions and replication mechanisms |
| **OpenLDAP** | Software suite implementing an LDAP server with configurable schemas and backends | Requires designing schemas, ACLs, replication, connectors, and maintenance |
| **Other LDAP servers** | Provide directory services over LDAP with product-specific identity management features | Do not assume all attributes/extensions are identical |
| **Microsoft Entra ID / cloud identity directory** | Manages identities and groups in a cloud tenant; integrates authentication, SSO, and management APIs | Not a drop-in replacement for an AD DS LDAP server; interfaces and policies differ |
| **Platform/application built-in directory** | Internal user/group list of a single system | May require SCIM/APIs and separate account mapping |

### 8.1. AD DS: Domain, OU, User, Group, and SID

In AD DS:

- **Domain** is a directory and authentication administration boundary in AD design.
- **Forest** consists of one or more domains with trust relationships and a shared schema/architecture.
- **Organizational Unit (OU)** helps organize objects, delegate administration, and apply policies in appropriate environments.
- **Domain Controller (DC)** provides directory/domain-related services.
- **Security Identifier (SID)** is a security identifier used in Windows access control.
- **Object GUID** supports identifying objects within the directory.
- **Group** can have different scopes/types that affect how permissions are used.

**An OU is not a security group.** Placing a user in the `Finance` OU does not automatically grant them the same permissions as the `Finance-Readers` group, unless another policy explicitly maps it.

### 8.2. Entra ID Is Not an LDAP Replica of AD DS

Microsoft Entra ID supports cloud identities, tenants, groups, access policies, and SSO, but **does not share AD DS's LDAP/OU/Group Policy semantics**. Applications typically integrate via OIDC/SAML, Microsoft Graph, or SCIM depending on specific capabilities.

When an enterprise combines on-prem AD DS and Entra ID, it must define the **sync direction**, which source owns which attribute, how cloud-only accounts are handled, and when changes take effect. Do not assume that removing a group in AD immediately revokes all cloud tokens and sessions.

## 9. Directory and Authentication: Bind, Kerberos, IdP

A directory may participate in authentication, but **not every directory is an IdP providing SSO**.

### 9.1. LDAP Bind

An application may perform an LDAP Bind to authenticate an account as supported by the server. However:

- **Simple Bind with a password must be protected by TLS** with proper certificate/server verification.
- Do not send credentials over plaintext LDAP across untrusted networks.
- Do not let applications arbitrarily use a bind account with directory administrator privileges.
- Control retry attempts, access errors, and auditing.
- Do not cache or log user passwords in applications just to perform bind operations.

Depending on the server, **SASL, Kerberos, or other mechanisms** may be used per policy. `Bind success` should not be interpreted as proof that the user has been granted all business permissions.

### 9.2. Kerberos and AD

In an AD DS environment, **Kerberos** is a key authentication component. It uses tickets and appropriate trust relationships to support authentication without requiring applications to resend the user's password at every step.

Kerberos, LDAP, and SAML/OIDC serve different purposes: LDAP manages/queries the directory; Kerberos can authenticate within the domain; and an IdP can issue SSO assertions/tokens for web applications.

### 9.3. The Directory in an IdP System

An IdP can:

1. Use the directory as a **user store** or attribute store.
2. Verify credentials against configured sources.
3. Enforce MFA, login policies, and its own sessions.
4. Issue OIDC/SAML login results to each application.

**Successfully finding a user in the directory does not prove that the user currently has a valid login session**, and a valid IdP session does not automatically guarantee all permissions inside target applications.

## 10. Groups, RBAC, ABAC, and Effective Permissions

Directories typically hold **security groups and attributes** as input data for authorization.

### 10.1. Group-Based RBAC

**Role-Based Access Control (RBAC)** can map groups to entitlements:

| Group | Illustrative application role | Allowed permissions |
|---|---|---|
| `employees` | `employee_basic` | Access internal portal |
| `project-p1-readers` | `project_p1_viewer` | Read P1 documents |
| `finance-analysts` | `finance_reader` | View assigned financial reports |
| `production-admins` | `prod_admin` | Administrative privileges with additional controls |

Mappings only take effect when **configured and approved**. Do not infer from a group name that it definitely grants the expected permissions.

### 10.2. Attribute-Based ABAC

**Attribute-Based Access Control (ABAC)** evaluates user, resource, and context attributes, for example:

```text
allow(user, "read", report) when
    user.account_status == "ACTIVE"
    and user.department_id == report.owner_department
    and report.classification != "restricted"
    and user.tenant_id == report.tenant_id
```

If `department_id` in the directory is slow to update after a Mover event, the application may continue making decisions based on stale data. For sensitive permissions, data freshness and effective permissions must be verified at the **policy enforcement point**, not just by updating a display field.

### 10.3. Direct Groups, Nested Groups, and Dynamic Groups

- **Direct group:** an account is explicitly assigned membership.
- **Nested group:** one group is a member of another group; permissions may be inherited when supported by the platform.
- **Dynamic group:** membership is derived from attributes/rules rather than direct add/remove operations like static groups.
- **App-local group:** permissions exist inside a SaaS or standalone application and do not necessarily appear in the central directory.

To revoke access properly, IAM must inspect **all observable permission sources**, not just a single group in the directory.

## 11. The Directory in the IAM Lifecycle Architecture

An architecture depicting the relationships among HRIS, directory, IdP, and applications:

```mermaid
flowchart TD
    HR["HRIS / contracts / sponsor"] -->|"Joiner–Mover–Leaver, effective_at"| IAM["IAM / IGA"]
    IAM -->|"Approvals, role mapping, policy"| POLICY["RBAC / ABAC / SoD"]
    IAM -->|"Create/update/disable accounts and groups"| DIR["Directory service"]
    DIR -->|"Accounts, attributes, groups"| IDP["IdP: MFA, login, SSO"]
    IDP -->|"OIDC / SAML"| APP1["Application A"]
    IDP -->|"OIDC / SAML"| APP2["Application B"]
    IAM -->|"SCIM / API provisioning"| APP1
    IAM -->|"SCIM / API provisioning"| APP2
    DIR -->|"Readback account/group"| REC["Reconciliation"]
    APP1 -->|"Readback role/entitlement"| REC
    APP2 -->|"Readback role/entitlement"| REC
    REC -->|"Drift, errors, residual access"| IAM
    IAM --> AUD["Audit / monitoring"]
    REC --> AUD
```

In other architectures, **the IdP may have a built-in directory** or be a cloud directory; there do not always have to be two separate products. The diagram only shows **logical roles**, without mandating specific technologies.

### 11.1. Why Is Reconciliation Necessary?

A successful directory update command **does not prove** that a SaaS application has changed permissions. The following can happen:

- The SCIM connector fails or syncs slowly.
- The application maintains independent local roles.
- Previously issued OIDC/SAML tokens or sessions still carry old group claims.
- An administrator assigned permissions directly inside the application.
- A dynamic group automatically re-adds the user.
- A directory replica has not yet received the change.

Therefore, IAM must reconcile the **desired state** against the **observed state** at each target and record verified results.

## 12. Joiner: Onboarding a New Identity into the Directory

In the **Joiner lifecycle**, the directory typically receives a new object after confirmation from an authoritative business source.

Illustrative workflow:

1. **HRIS/HCM** provides the worker ID, employment relationship, start date, and required attributes.
2. **Identity proofing** verifies that the person receiving the account matches the record.
3. IAM checks whether an account already exists, handling duplicate identities, rehires, or multiple contracts.
4. IAM creates a directory entry or links to an existing entry using a stable ID.
5. Technical attributes such as username, DN/OU, and account status are generated per policy.
6. Baseline groups and roles are added under **RBAC/ABAC** after approval and SoD checks.
7. The IdP enrolls authenticators/MFA and manages authentication sessions.
8. SCIM/APIs provision accounts/groups to authorized applications.
9. Activation occurs according to the effective date; access is not opened simply because pre-provisioning occurred.
10. Each application is reconciled to verify that the account and permissions are ready.

### 12.1. Pre-Provisioning and Effective Time

A company may create a directory account before an employee's start date to prepare email and devices. However, **creating an entry is different from allowing login or resource access**. The `PREPROVISIONED` state must be separated from `ACTIVE`, and proofing, MFA, effective date, and policy checks must be enforced before granting actual access.

### 12.2. Preventing Duplicates on Retry

A user creation request may time out **after the directory has already created the entry**. On retry, IAM should read back using a **stable identifier** and verify the correct person and tenant/domain before issuing a new create command. Never merge accounts automatically just because usernames or emails match.

## 13. Mover: Synchronizing Attributes and Recalculating Groups

A **Mover** occurs when an employee changes department, role, project, manager, or contract scope.

Example: `W-5210` moves from `SALES` to `FIN`:

| Information | Before Mover | After Mover |
|---|---|---|
| Worker ID | `W-5210` | Unchanged if the same identity |
| Department | `SALES` | `FIN` |
| Business group | `sales-report-readers` | `finance-report-readers` if approved |
| Project access | Previous Sales projects | Recalculated based on still-valid assignments |
| IdP account | May still be the same account | Attributes and policies updated per new state |
| SaaS application | Local Sales role may remain | SCIM/API revokes/grants permissions and reconciles |

Key steps:

1. Receive the Mover event from the authoritative source and determine `effective_at`.
2. Compute **desired groups/entitlements** based on all still-valid assignments.
3. Revoke old groups and roles **that no longer have a valid basis**.
4. Grant new groups after approval, checking **Separation of Duties (SoD)**.
5. Update directory, IdP, and application attributes; handle old tokens/sessions according to risk.
6. Read back actual permissions at each target, not just verifying groups in the directory.

### 13.1. Moving OUs Does Not Automatically Resolve Authorization

If a user entry is moved from `ou=Sales` to `ou=Finance`, the DN may change. However, **moving an OU does not automatically remove Sales groups or grant Finance groups**, unless a dedicated policy performs that action. Each authorization mechanism must be explicitly defined.

### 13.2. Avoiding Privilege Accumulation

If each Mover only **adds new groups**, users accumulate entitlements and may end up holding conflicting permissions. IAM should compute the delta between **desired access** and **actual effective access**, including direct grants, nested groups, and time-bound exceptions.

## 14. Leaver: Directory Accounts, Groups, and Residual Access

When an authoritative source confirms a **Leaver**, IAM must **block access at the effective time** and continue revoking permissions across all related targets.

### 14.1. Actions at the Directory

Depending on platform and policy:

- Set the account status to disabled/unauthenticatable.
- Remove membership from authorization groups that no longer have a valid basis.
- Handle privileged groups, project groups, delegated rights, and other grants.
- Check account locks, login restrictions, and alternate authentication paths.
- Retain the object for the period required for auditing/data workflows, and only delete it afterward per policy.
- Record clearly which actions were executed and read back.

**Disable and delete are different.** Disabling is intended to prevent account usage; deleting can affect data, ownership, referential integrity, and forensic investigation capability. Do not delete automatically just because immediate access blocking is needed.

### 14.2. Do Not Merely Delete the User from the Directory

A SaaS application may still hold:

- A local account and its own password.
- Active application sessions and valid refresh/access tokens.
- Roles or memberships assigned directly outside the directory.
- API keys, personal access tokens, SSH keys, or independent credentials.
- Permissions in partner tenants or legacy systems.

Therefore, **a Leaver is considered complete within the control scope only when each critical target has been verified**. A disable command in the directory does not automatically revoke every cloud session or token.

### 14.3. Caution with Multiple Valid Relationships

If a person terminates contract A while still holding contract B, the system must determine **which identities and accounts are affected**. Do not automatically disable a shared identity if relationship B remains active and policy permits continued access.

## 15. LDAP Replication, Latency, and Consistency

Many directories deploy **replication** to serve across multiple servers and increase availability. Depending on the product, an update on one node may not appear immediately on another node.

### 15.1. Latency Example

1. IAM removes a user from the `finance-readers` group on one directory server.
2. An application reads membership from a replica that has not yet received the change.
3. The application temporarily still sees the user as a member of the group.
4. After replication, lookup results reflect the removed membership.
5. If the application maintains its own cache or old sessions/tokens, effective access may persist even longer than replication.

Therefore, it is necessary to understand **latency across multiple layers**: directory replication, IdP sync, SCIM provisioning, application caches, and tokens/sessions.

### 15.2. Designing for Latency Tolerance

- Define sync SLAs and appropriate read sources for each operation type.
- Use versions, timestamps, and product sync mechanisms to detect stale data.
- Separate `SENT`, `APPLIED`, and `VERIFIED` states.
- Retry with backoff and idempotency on transient errors.
- Prevent old Joiner/Mover events from re-running after a Leaver has taken effect.
- Use state-based reconciliation rather than relying entirely on a single event.
- For privileged access, apply access-blocking measures at supporting layers instead of merely waiting for replication.

**Do not use a fixed sleep duration as proof that permissions have been revoked.** Checking actual state through an authorized mechanism is a much more reliable basis.

## 16. Synchronizing the Directory with HRIS, IdP, and SCIM

In large enterprises, a directory rarely stands alone. There may be **bidirectional or unidirectional synchronization**, but data ownership must be very clearly designed.

### 16.1. Typical Synchronization Flows

| Flow | Example | Risks to manage |
|---|---|---|
| HRIS → IAM → directory | Worker status, department, manager | Source data is inaccurate or arrives late |
| Directory → IdP | Username, groups, user attributes | IdP claims/sessions may be stale |
| IAM/IdP → SaaS via SCIM | Create/update/disable users and groups | Provider only supports a subset of features |
| SaaS → IAM reconciliation | Observed account/role | Missing read permissions or incomplete target data |
| Service catalog → IAM | Owner and purpose of a workload | Confusing machine accounts with employees |
| Admin changes permissions in app → audit | Detecting out-of-policy direct grants | Invisible if only reading the directory |

### 16.2. Avoiding Overwrite Loops

If HRIS owns `department` but an administrator edits it in the directory, synchronization may overwrite that edit. Without clear ownership rules, two systems can continuously **overwrite each other back and forth**.

A data contract should specify:

- Which system owns which attribute.
- Which ID links a person or an account.
- Which party has write permission and which is read-only.
- Rules for conflict handling and source unavailability.
- How to handle late-arriving, canceled, or retroactive events.
- Which final state must be verified.

### 16.3. When to Use LDAP vs. SCIM

**LDAP** typically serves queries/administration against a structured directory with its own schema. **SCIM** typically synchronizes identities and groups between an identity management system and target applications. **Both** can be used together: IAM updates AD/LDAP while also provisioning accounts into SaaS via SCIM.

SCIM should not be viewed as a complete replacement for Kerberos, LDAP Search, or all AD DS capabilities.

## 17. Securing the Directory Service

Because a directory typically contains **lists of users, groups, technical accounts, and organizational structure information**, protecting it directly affects IAM security.

### 17.1. Encryption and Connection Authentication

- Use **LDAP over TLS** as supported by the vendor, such as properly configured LDAPS or StartTLS.
- Verify the certificate chain, hostname, TLS version, and policy; **never disable certificate validation to fix connection errors**.
- Avoid unencrypted Simple Bind over untrusted networks.
- Prefer appropriate connector authentication mechanisms per policy and infrastructure.
- Protect connector credentials using a secret manager or equivalent mechanism, never in source code or logs.
- Restrict network connections to the directory via firewall rules and least-necessary access.

### 17.2. Least Privilege and ACLs

Each technical account should only be allowed to:

- Read the necessary OUs/attributes.
- Create users in a specific scope if tasked with provisioning.
- Modify group memberships within its granted scope.
- Disable accounts per policy on Leaver.
- **Never automatically receive Domain Admin or directory-wide write access** unless required.

Distinguish between **permission to read an entry** and **permission to modify/delete an entry**. A connector that only needs to look up email addresses should not be allowed to edit administrative group memberships.

### 17.3. LDAP Injection and Safe Searching

If an application concatenates user-supplied values into a filter without escaping, an attacker can alter the query's meaning. Countermeasures:

1. Use an LDAP library that supports proper **filter escaping**.
2. Restrict the search base and scope instead of searching the entire directory.
3. Read only the required attributes.
4. Apply appropriate paging, size/time limits, and rate limiting.
5. Do not allow clients to arbitrarily specify raw base DNs or filters without policy controls.
6. Audit anomalous queries without exposing sensitive data or credentials.

**Filter escaping and DN escaping are two different operations.** Do not use generic string concatenation to construct filters, especially with usernames, emails, and identifiers from requests.

### 17.4. Data Minimization and Privacy Protection

A directory may contain personal data. Do not copy full HR dossiers or sensitive attributes into every directory or SSO token just for programming convenience. Limit purpose, attribute read permissions, synchronized data, and retention periods in accordance with applicable laws and policies.

## 18. Managing Service Accounts and Workloads in the Directory

A directory does not hold only human accounts. It can contain **service accounts**, machine accounts, integration accounts, or workload identities; each type has a different lifecycle.

### 18.1. Do Not Tie Every Account to HRIS

An account `svc-report-sync` may continue running report synchronization even if its technical owner leaves the company. Authoritative sources should include:

- Service catalog or CMDB.
- Business and technical owners.
- Purpose, application, tenant/domain, and environment.
- Required permissions, secrets/credentials, and expiration.
- Procedures for owner transfer, rotation, and deactivation when the workload is no longer needed.

**Do not automatically delete a service account simply because it is not found in HRIS.** It may be a valid workload; however, an ownerless account must be flagged and addressed.

### 18.2. When an Owner Becomes a Mover/Leaver

If the owner of a service account transfers departments or leaves:

1. Identify which workloads fall under that owner's responsibility.
2. Reassign ownership to an approved person/team.
3. Review credentials, keys, access permissions, and secret storage locations.
4. Rotate credentials when required by policy or risk.
5. Disable the workload only if there is evidence it is no longer valid.
6. Reconcile permissions and update audit records.

MFA is suited for **humans administering vaults/consoles**; workloads typically require machine identities and mechanisms such as mTLS, keys, or short-lived tokens, rather than sharing an individual's TOTP across systems.

## 19. Practical Scenario: The Directory Across JML

Suppose **An** is hired as a data analyst with employee ID `W-5210`. The company uses AD DS for some internal applications, an IdP for SSO, and SCIM for SaaS software.

### 19.1. Joiner — Creating the Identity for the Right Person

- HRIS confirms `W-5210` with a start date of Dec 1.
- The proofing workflow ensures the person activating the account is indeed An.
- IAM creates or links the account in the directory with a stable ID and minimal employment attributes.
- The `data-readers` group is granted according to the baseline role.
- The IdP provides MFA/SSO; SCIM creates the analytics application account.
- IAM verifies permissions at the target, not merely that the add-group operation succeeded.

### 19.2. Mover — Transferring from Data to Finance

- HRIS updates `department_id=FIN` and the effective date.
- IAM determines that the `data-readers` group no longer has a valid basis, while `finance-report-readers` requires approval.
- The directory is updated, but changing OU/attributes **does not automatically revoke all permissions**.
- SCIM and connectors update SaaS apps; old tokens/sessions are evaluated based on risk.
- Reconciliation finds a data export role assigned directly in the old app; the owner must revoke this permission.

### 19.3. Leaver — Blocking and Revoking

- HRIS notifies contract termination at the effective time.
- IAM disables the account in the directory/IdP and revokes groups and privileged rights.
- SaaS applications are deprovisioned; independent sessions/tokens/credentials are handled as supported.
- One SaaS app still reports the account as active because the SCIM connector failed: the system records `RETRY_PENDING` rather than reporting completion.
- After the connector recovers, IAM reads back the state and records `VERIFIED`.

**Lesson:** a directory helps centralize identity and group management, but a successful JML process requires **the ability to verify that permissions have actually changed at every critical target**.

## 20. Common Mistakes When Using a Directory

| Symptom | Possible cause | Proper handling |
|---|---|---|
| User not found via LDAP | Wrong base DN/scope, filter, ACL, or account in another OU | Check mapping and search scope; do not bypass access controls |
| LDAP Bind failure | Wrong credential, locked account, or authentication/TLS policy | Check root cause and authentication mechanism; do not log secrets |
| Account OU change causes app to "lose user" | App correlates by DN instead of stable ID | Use stable mapping and handle renames/moves properly |
| Slow search or too many records returned | Broad filter, missing index, no pagination | Constrain filters, attributes, scope, paging, and load |
| Group removed but access remains | Nested groups, app-local roles, stale tokens/sessions | Reconcile effective permissions at the app |
| Dynamic group re-adds the user | Rule or source attribute still satisfies the condition | Fix the source/rule with the proper owner and re-check |
| HRIS reports Leaver but directory remains active | Sync failure, delayed event, wrong mapping | Prioritize blocking access, retry/escalate, and read back |
| AD group changed but SaaS not updated | SCIM/sync delay or connector error | Check target status and sync queue |
| Two accounts share the same email | Email was reused or multiple relationships exist | Do not auto-merge; verify identity ID and authoritative source |
| LDAP queries fail after cert rotation | Mismatched trust/certificate | Fix certificate/CA properly; do not disable TLS validation |
| Service account flagged as orphan | Absent from HRIS | Check service catalog/CMDB and owner |
| Users receive wrong permissions after reorganization | Bulk changes to OU/role mappings or policies | Dry-run, check SoD, control blast radius, and reconcile |

## 21. Auditing and Operational Metrics

A directory must be able to trace **who changed which entry/group, why, when, and whether the change has taken effect**.

### 21.1. Suggested Audit Metadata

| Field | Meaning |
|---|---|
| `event_id` / `operation_id` | Links the HR event to the directory operation |
| `identity_id` / `worker_id` | Ties to the right person or workload |
| `directory_object_id` / `account_id` | Identifies the actual object, not just DN/email |
| `source_system` / `source_version` | Authoritative source and version |
| `operation_type` | Create, Modify, Add/Remove Group, Disable, Delete |
| `effective_at` / `executed_at` | Business effective timestamp and execution timestamp |
| `target_server` / `domain_or_tenant` | Execution target, for checking replicas/tenants |
| `policy_version` / `approval_ref` | Authorization and approval basis |
| `result` / `verified_at` | Distinguishes command sent from verified state |
| `exception_owner` / `deadline` | Manages errors or unresolved residual access |

**Do not store passwords, bind tokens, private keys, secrets, or full sensitive HR records in audit logs.** Use correlation IDs, object identifiers, and appropriate metadata.

### 21.2. Meaningful KPIs

- **Joiner provisioning latency:** from when a valid relationship takes effect until the directory account is ready.
- **Mover group-change latency:** time to update and verify memberships after a role change.
- **Leaver account-disable latency:** time to block the account after the effective termination event.
- **Residual entitlement count:** number of permissions at targets that lack a valid basis yet persist.
- **Identity-linking error rate:** duplicate records or mis-mapped subjects.
- **Directory replication lag:** delay for records to propagate across replicas within observability limits.
- **SCIM/API sync failure rate:** rate of failed updates from directory/IAM to applications.
- **Orphan service account count:** technical accounts lacking a valid owner.
- **Reconciliation coverage:** proportion of systems with readback and permission verification.
- **Privileged group drift:** out-of-process changes to administrative group permissions.

Do not optimize solely for "fast user creation" while neglecting identity verification, mis-provisioned permissions, or revocation time after a Leaver event.

## 22. Key Test Scenarios

| Scenario | Expected outcome |
|---|---|
| Search user with valid base DN/scope/filter | Finds the exact entry and permitted attributes |
| Username contains special characters in LDAP filter | Properly escaped; no LDAP injection occurs |
| User changes email | Linking ID stays unchanged; no duplicate record created |
| Entry is moved to another OU | Account linking remains accurate despite DN change |
| Add user to an approved static group | Membership appears and access stays within policy scope |
| User has nested groups and direct grants | Effective permissions are calculated across all sources |
| Dynamic group receives delayed HR data | Do not assume permissions are updated; reconciliation catches it |
| Joiner arrives before start date | May pre-provision, but access remains restricted |
| Joiner retried after user creation timeout | No duplicate account is created |
| Mover Sales → Finance | Revokes ungrounded Sales permissions and grants approved Finance permissions |
| Mover requires SoD-conflicting permissions | Prohibited permission combination is not granted |
| Leaver takes effect | Blocks directory/IdP login and handles application permissions |
| IdP disabled while SaaS remains active | Detected and handled as state drift, not VERIFIED |
| One contract ends while another remains active | Does not erroneously disable the entire shared identity |
| Group removal ran in directory but app holds old token | Sessions/tokens handled as supported and risk recorded |
| LDAP endpoint uses invalid/untrusted certificate | Rejected or trust fixed; never skip TLS verification |
| Service bind account assigned overly broad permissions | Detected and connector privileges reduced |
| Service account has no HR record | Checked against technical source; not arbitrarily deleted |
| Two sources edit the same attribute | Ownership rules prevent overwrite loops |
| Replica returns stale state | Consistency/retry handled; does not falsely report completion |
| Directory lacks visibility into SaaS entitlements | Recorded as `UNVERIFIED` with supplemental verification workflow |
| Deleting user instead of disabling for urgent block | Prevented by policy if retention/deletion criteria are not met |

## 23. Misconceptions to Avoid

| Misconception | Correct understanding |
|---|---|
| "A directory is just a simple user table" | A directory also has schemas, hierarchy, groups, ACLs, search, and replication |
| "LDAP and Active Directory are the same thing" | LDAP is a protocol; AD DS is a directory system supporting LDAP alongside other mechanisms |
| "Entra ID uses LDAP/OUs like AD DS" | Cloud identity directories have different models/APIs and policies |
| "The directory is the HRIS" | HRIS manages HR relationships; the directory manages technical identities/accounts within scope |
| "Having a user in the directory means you can log into every app" | IdP, sessions, MFA, provisioning, and app authorization are also involved |
| "Being in a directory group means immediate permissions" | Mappings, synchronization, target policies, and session state are also required |
| "DN or email is an immutable ID" | They can change; use stable IDs per source and product |
| "Changing OU transfers all permissions" | OUs differ from groups/roles; entitlements must be evaluated and updated separately |
| "LDAP Bind success means admin access" | Bind establishes authentication context; permissions still depend on ACLs/policies |
| "SCIM is the new LDAP and replaces Kerberos" | SCIM supports user/group syncing, not all roles of LDAP/Kerberos |
| "Disabling in the directory logs out everywhere" | Tokens, SaaS apps, and local sessions may remain valid |
| "No HR record means a fake account" | It may be a guest, contractor, service account, or missing mapping data |
| "Update command succeeded means permissions are revoked" | Actual state must be verified at each target |

## 24. Design Principles to Remember

**A directory service is the foundation for storing, organizing, and looking up identities and group relationships in many IAM systems**, but it must be placed properly within the access governance lifecycle.

To implement responsibly:

1. **Distinguish system roles:** HRIS is the business source; the directory manages objects/attributes/groups; the IdP handles authentication/SSO; IAM/IGA coordinates approvals and permissions.
2. **Understand the LDAP model:** entries, schemas, `objectClass`, DIT, DN, RDN, base/scope/filter, and ACL permissions.
3. **Never use email or DN as the sole key:** use stable IDs and domain/tenant-scoped mappings.
4. **Protect the directory:** verified TLS, least-privilege connectors, filter escaping, and query limits.
5. **Manage groups as a conditional permission source:** check nested/dynamic groups, direct roles, and RBAC/ABAC policies.
6. **Integrate tightly with Joiner:** proofing, safe pre-provisioning, proper effective date, MFA enrollment, and approved baseline access.
7. **Execute Mover bidirectionally:** grant new permissions and revoke old ones without accumulating groups across roles.
8. **Execute Leaver end-to-end:** disable directory/IdP, revoke groups/apps/sessions/tokens, and reconcile.
9. **Account for replication and eventual consistency:** do not treat a single successful response as proof that every target has updated.
10. **Handle workloads and guests separately:** owners, authoritative sources, credentials, and lifespans differ from workforce personnel.
11. **Establish clear data ownership:** prevent sync loops, duplicate accounts, and residual permissions.
12. **Maintain audit/reconciliation:** conclude success only when actual state has been verified within the control scope.

**Conclusion:** Understanding directories properly helps design IAM systems with **consistent identities, efficient lookups, and reliable groups and attributes**, while avoiding confusion between storing an account and **granting or revoking actual access**. When coordinated with IdP, SSO, SCIM, RBAC/ABAC, and JML, the directory becomes a vital component for reducing **residual access** throughout the entire identity lifecycle.
