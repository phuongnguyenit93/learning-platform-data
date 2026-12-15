# User Directory: The Identity Directory in an IAM System

When an employee starts working, the organization needs to know **who that person is, which accounts they hold, which department they belong to, whether they are active or terminated, and which applications must receive changes**. A component that commonly helps services look up this information is the **user directory**. However, a directory does not automatically decide every access permission or replace the authoritative HR source.

This lesson belongs to the **Directory service** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, focusing on **Joiner–Mover–Leaver (JML)** identity lifecycle management: verification, account creation, access provisioning, role changes, and access revocation upon departure. The topic connects **HRIS, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and ways to reduce residual access.

In this lesson, a **user directory** is understood as a structured directory store for saving and looking up user objects along with their attributes and relationships. Depending on the product, it may be an LDAP/Active Directory service, a cloud identity directory, or an API-accessible directory service. Storage, authentication, and change synchronization differ across platforms; one should not assume every user directory supports LDAP or shares the same schema.

After this lesson, learners will be able to:

- Explain the role of a user directory and distinguish **HR records, IAM identities, directory accounts, credentials, groups, and permissions**.
- Identify concepts such as **LDAP entry, distinguished name (DN), relative distinguished name (RDN), attribute, schema, group**, and persistent IDs.
- Design information mappings from **HRIS → IAM/IGA → directory → IdP/applications**, minimizing duplicate identities and sync errors.
- Describe how the directory supports Joiner, Mover, and Leaver flows and how to verify account deactivation at target systems.
- Apply **TLS, least privilege, ACLs, auditing, replication, and reconciliation** principles to operate a directory securely.

## 1. What Is a User Directory?

A **directory service** provides a way to store, organize, and look up information about objects such as users, groups, devices, or services. A **user directory** is the part focused on **user objects** and their associated attributes.

A user record may contain:

- **Identity**: internal ID, HRIS correlation ID, account name, display name.
- **Organization**: department, job title, unit, manager.
- **Status**: whether the account is active, disabled, or pending activation.
- **Contact**: work email, necessary phone number.
- **Relationships**: group memberships, organizational unit placement, or manager link.
- **Operational metadata**: creation timestamp, last update, sync source, and version.

A directory is typically optimized for **lookup and read-heavy workloads**; it is not synonymous with an HR transactional system or an analytical data warehouse. Many implementations allow record updates, but write permissions and authoritative data sources must be clearly defined.

### 1.1. Why Is the Directory Important to IAM?

In an enterprise, having each application store department, manager name, email, and account status independently can lead to conflicting versions of data. A directory provides **an information model queryable under consistent rules**, while also supporting authentication/integration where the technology provides those capabilities.

For example, when HRIS confirms An has transferred from Sales to Finance, the directory can have the corresponding department attribute and groups updated. The IdP or application uses that information to recalculate policies, **but actual permissions must still be verified at each application**.

**A directory is a component providing identity data and relationships; it is not complete proof that permission provisioning or revocation has finished.**

## 2. Distinguishing the User Directory from Adjacent Components

| Component | Typical responsibility | Should not be equated with |
| --- | --- | --- |
| **HRIS / contract system** | Authoritative source for hiring, transfer, termination events, and many HR attributes. | A directory that only holds existing accounts. |
| **User directory** | Stores/queries user entries, attributes, groups, and status within product scope. | Every permission decision on every resource. |
| **IAM / IGA** | Links identities, orchestrates lifecycles, approvals, desired access calculation, reviews, and reconciliation. | A plain LDAP store. |
| **IdP** | Authentication, MFA, sign-in policies, and issuing SSO/token results. | Assuming a directory storing users always performs authentication. |
| **SCIM provider/client** | Exchanges User and Group resources via a provisioning protocol. | The LDAP protocol or SSO login. |
| **RBAC / ABAC policy engine** | Decides permissions based on roles, attributes, resources, and context. | Assuming directory groups automatically grant all rights across all apps. |
| **Target application** | Stores local accounts, sessions, data, and enforces permissions within application scope. | Assuming IdP success means everything is synchronized. |

A real-world product may integrate multiple roles into a single platform. For instance, a cloud identity service may combine a directory, IdP capabilities, and group management. **The distinction here is one of responsibility**, not necessarily separate servers.

### 2.1. Accounts Differ from Identities, and Accounts Differ from Employment Relationships

In JML design, one should distinguish:

1. **Person/subject**: the governed principal, holding a stable ID within the IAM domain.
2. **Engagement**: a period of Employee, Contractor, or other relationship with its own start/end dates.
3. **Directory account/user entry**: the object representing the subject in a specific directory.
4. **Authenticator/credential**: password, passkey, certificate, or secret used in authentication.
5. **Entitlement**: groups, roles, direct permissions, or API rights in target systems.

One person may have **a standard account, a privileged account, and application-specific accounts**. They may also leave and be rehired under a **new engagement**, while minimal identity history must be retained per policy. Thus, "a user entry exists" should never be treated as proof of an active employment relationship.

## 3. LDAP Directory Structure: Entry, Attribute, and Schema

**LDAP (Lightweight Directory Access Protocol)** is a protocol for accessing directory services. An LDAP directory typically presents data as a **Directory Information Tree (DIT)**.

An **entry** is a record with:

- **Distinguished Name (DN)**: a distinguishing name specifying the entry's location in the directory tree.
- **Attributes**: a set of attributes, each having one or more values depending on the schema.
- **Object classes**: classes describing the object type and mandatory/allowed attributes.

Illustrative structure example:

~~~text
dc=example,dc=test
|
+-- ou=People
|   +-- uid=an.nguyen
|   +-- uid=binh.tran
|
+-- ou=Groups
|   +-- cn=finance-readers
|   +-- cn=operations-editors
|
+-- ou=Services
    +-- uid=svc-reporting
~~~

The OU, UID, and CN names are **examples**; a real LDAP tree may be organized very differently. Cloud directories may not expose a customer-managed DN/DIT structure.

### 3.1. DN and RDN

Example:

~~~text
dn: uid=an.nguyen,ou=People,dc=example,dc=test
~~~

Where:

- **uid=an.nguyen** is the entry's **RDN** in this example.
- **ou=People** is the organizational component containing the entry.
- **dc=example,dc=test** describes the suffix/domain components of the example tree.
- The entire string is the **DN**, used to locate the entry in the directory.

**A DN is not always an immutable ID.** Renaming the RDN or moving the entry to another OU can cause the DN to change. Therefore, if a system needs a long-lived link to an identity, it should use a **persistent identifier issued by the directory/IdP** under an integration contract, with a clear source and namespace.

### 3.2. Object Classes and User Fields

Example of an entry in **LDIF (LDAP Data Interchange Format)**; values and structure are for learning only:

~~~ldif
dn: uid=an.nguyen,ou=People,dc=example,dc=test
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: Nguyen An
sn: Nguyen
givenName: An
mail: an.nguyen@example.test
employeeNumber: EMP-5812
~~~

LDIF illustrates one type of LDAP entry rather than a configuration required in Active Directory or every platform. Vietnamese diacritics and special characters may require proper UTF-8/encoding handling; sensitive data should not be placed in sample files or unprotected logs.

Some common attributes:

| Attribute/concept | Common meaning | Precautions |
| --- | --- | --- |
| **uid, cn, sn, givenName** | Account name/name components per schema. | Not inherently persistent keys or defined identically across providers. |
| **mail / userPrincipalName** | Email address or login name in specific systems. | Can change, be reused, or differ across applications. |
| **employeeNumber** | Personnel ID in some schemas. | May belong to a single engagement; requires namespace and rehire rules. |
| **member / memberOf** | Group relationships, per schema and product. | Some attributes may be derived, read-only, or reflect nested groups differently. |
| **manager** | Manager reference in supported schemas. | May be a directory DN; must resolve the correct manager and update when DN changes. |
| **account enabled/disabled** | Authentication allowance status of the account. | Field names and semantics differ across LDAP servers, AD DS, and cloud directories. |
| **entryUUID, objectGUID, object ID** | Examples of product-issued IDs. | Not a single universal attribute across all directories; may change on delete/recreate or migration. |

Do not create custom fields merely to satisfy sync needs while ignoring schema rules, data ownership, and personal data protection.

## 4. How Do LDAP, Active Directory, and Cloud Directories Differ?

| Platform/concept | Characteristic capabilities | Integration notes |
| --- | --- | --- |
| **LDAPv3** | Protocol for querying and updating directory data by schema, DN, and LDAP operations. | The protocol itself does not define a complete IAM, MFA, or SSO product. |
| **Microsoft Active Directory Domain Services (AD DS)** | Domain directory, user/group/computer objects, Kerberos integration, and domain mechanisms. | Exposes an LDAP interface, but has Windows-specific behaviors, schemas, SIDs, objectGUID, domains, and policies. |
| **OpenLDAP or other LDAP servers** | Directory governed by server schemas and configuration. | Group types, ACLs, replication, and password policies depend on deployment. |
| **Cloud identity directory** | Manages users/groups via portal and APIs, often integrated with IdP/MFA/SSO. | Does not default to offering LDAP bind. For example, Microsoft Entra ID typically uses APIs/SSO; LDAP may require a separate domain service. |
| **SCIM service provider** | Standardized API for managing Users/Groups across systems. | SCIM resource IDs and schemas differ from LDAP DNs/entries. |

**LDAP bind** may be a mechanism an application uses to authenticate against an LDAP server, whereas **OIDC/SAML SSO** is a different flow. AD DS can use Kerberos for domain authentication; one should not assume every Active Directory login uses LDAP simple bind.

Therefore, when investigating a "company User directory," you must identify the **specific product, communication protocols, and scope of authority** before designing an integration.

## 5. Identity Keys and Cross-System Linking

A serious mistake is treating **email = identity ID**.

Email can change due to marriage, domain changes, or rehire; account names can be reassigned. DNs can change when moving OUs. A directory can be rebuilt with new technical IDs. IAM must distinguish:

| ID | Issuer | Purpose |
| --- | --- | --- |
| **subjectId** | Internal IAM | Stable subject identifier within IAM scope. |
| **personId / engagementId** | HRIS/contract source | Links the exact person and employment period. |
| **directoryObjectId** | Specific directory | References the entry/account in that system. |
| **DN** | LDAP directory | Entry location path, which may change. |
| **issuer + sub** | OIDC IdP | Subject identifier per issuer on the RP side. |
| **SCIM id** | SCIM service provider | User resource ID in the target application. |
| **SCIM externalId** | SCIM client | Correlation reference provided by the provisioning side. |

A typical correlation record in IAM might look like:

~~~json
{
  "subjectId": "person-1042",
  "source": {
    "system": "hris-primary",
    "personId": "P000842",
    "engagementId": "EMP-5812"
  },
  "directory": {
    "system": "workforce-directory",
    "objectId": "directory-object-781",
    "currentDn": "uid=an.nguyen,ou=People,dc=example,dc=test"
  },
  "idp": {
    "issuer": "https://idp.example.test",
    "subject": "opaque-oidc-sub-1042"
  },
  "target": {
    "applicationId": "expense-portal",
    "scimUserId": "scim-user-8802"
  }
}
~~~

This is an **illustrative schema**, not an official LDAP, SCIM, or OIDC template. This link must only be created after verifying the exact person/relationship; **records with duplicate emails must never be auto-merged** if the source is not sufficiently trustworthy.

### 5.1. On Name Change, OU Move, or Rehire

- **Account/email rename:** preserve linkage by persistent ID; update username, DN, or required attributes.
- **OU move:** update DN references in systems that rely on DNs; do not create a new human identity just because the tree location changed.
- **Rehire:** verify the same person given evidence, record a **new engagement**, and recalculate permissions; do not automatically restore old credentials and entitlements.
- **Entry delete/recreate:** directory IDs may change; a verified linking/migration procedure is required to prevent privilege hijacking via matching usernames.

## 6. Authoritative Sources and Attribute Mapping

**A directory stores an operational copy of many attributes**, but **is not automatically the authoritative source for all attributes**. For example:

- **HRIS** may own worker type, start date, termination date, job title, department, and direct manager.
- **IAM/IGA** may own the canonical subject ID, computed lifecycle state, and approval history.
- **Directory/IdP** may own account ID, username, credential state, and certain contact attributes.
- **Target applications** may own application roles, business records, or permissions approved by application owners.

### 6.1. HRIS → IAM → Directory Mapping Table

| HRIS data | Canonical IAM attribute | Directory / application | Rule |
| --- | --- | --- | --- |
| **personKey** | **sourcePersonId** | Custom attribute or correlation store | Clear source namespace and verification rules. |
| **employmentKey** | **engagementId** | employeeNumber or suitable extension | Not a unique person ID across rehires. |
| **fullName** | **displayName** | cn/displayName per provider | Preserve Unicode; name is not a key. |
| **deptCode** | **departmentId** | department or related group code | Map only via approved code tables. |
| **jobCode** | **jobCode** | custom field, role assignment if applicable | Do not grant permissions directly from raw job title strings. |
| **managerPersonId** | **managerSubjectId** | manager DN/object ID or SCIM manager value | Resolve the correct manager in the target system. |
| **startDate** | **startDate / activationAt** | pending status or account activation schedule | Convert dates according to timezone and policy. |
| **employmentStatus** | **lifecycleState** | corresponding user/account status | Do not equate HR status with account flags across all products. |

When HRIS and the directory conflict over a department, an **attribute-level authoritative source matrix** must be used; do not arbitrarily overwrite based on the most recently received timestamp.

### 6.2. Blank Fields, Nulls, and Deletions Must Be Distinguished

When a source sends a partial update, the **omission of a `manager` field** usually does not mean a request to delete the manager. Empty or null values have meanings defined by the data contract. Across LDAP Modify, SCIM PATCH, and custom APIs, attribute deletion semantics differ. Rules must be standardized before synchronization, especially for attributes impacting RBAC/ABAC.

## 7. Querying and Updating the Directory Securely

LDAP supports operations such as **Bind, Search, Compare, Add, Modify, Modify DN, and Delete** depending on permissions. These are operations on directory resources; not every application should be allowed to use all of them.

### 7.1. A User Lookup Query

Illustrative logical parameters:

~~~text
server: directory.example.test
baseDN: ou=People,dc=example,dc=test
scope: subtree
filter: (uid=an.nguyen)
attributes: uid, cn, mail, employeeNumber
~~~

**LDAP filters must never be concatenated directly from user input.** Use a library for filter construction/escaping according to standard rules, restrict queryable attributes, and execute using an account with only the necessary permissions. This reduces the risk of **LDAP injection** and out-of-scope queries.

The example above intentionally omits credentials, password-embedded URLs, or instructions placing secrets on the command line. When integrating, applications should use **verified TLS connections**, timeouts, limits, appropriate pagination, and filters requesting only truly needed attributes.

### 7.2. LDAP Bind Is Not the Same as SSO

- **LDAP Bind** establishes the authentication context for an LDAP connection; some systems use it to verify credentials or for service accounts querying the directory.
- **Kerberos** in AD DS is a ticket-based authentication mechanism, not identical to an LDAP Bind operation.
- **OIDC/SAML SSO** transfers authentication results from an IdP to an application via federation, with its own validation of issuer, audience, signature, and timestamps.
- **SCIM** provisions/updates Users/Groups via an HTTP API, not an interactive user login method.

If an application only supports password-based LDAP Bind, evaluate whether it should be replaced by IdP login with phishing-resistant MFA. **User passwords should not be sent to multiple applications merely to facilitate directory lookups.**

### 7.3. LDAP over TLS and Credentials

For traditional LDAP, **LDAPS (LDAP over TLS)** or **StartTLS** over an LDAP connection may be available depending on server/client. What matters is not just "having a padlock icon," but that:

1. The connection is encrypted.
2. The client verifies the server certificate and appropriate hostname/endpoint.
3. Connections do not automatically downgrade to unprotected channels.
4. Simple binds containing passwords are never performed over unprotected channels.
5. Service credentials have least privilege, are stored in an appropriate secrets vault, and have a rotation/revocation schedule.

Never use a "skip certificate verification" setting to fix a production connection error. If TLS fails, inspect CA trust, the chain, hostname, validity dates, and protocol configuration.

## 8. User Directory Data Flow Architecture in IAM

~~~mermaid
flowchart LR
    HR["HRIS / contracts<br/>Joiner, Mover, Leaver events"] --> IGA["IAM / IGA<br/>identity linking + lifecycle policy"]
    IGA --> DIR["User directory<br/>user entry + group + attributes"]
    DIR --> IDP["IdP<br/>authentication, MFA, SSO"]
    IDP -->|"OIDC / SAML"| APP["Business applications"]
    IGA -->|"SCIM / provisioning API"| APP
    DIR -.->|"attribute/group sync per design"| APP
    IGA --> AUD["Audit + reconciliation"]
    DIR --> AUD
    IDP --> AUD
    APP --> AUD
    AUD -->|"Discrepancies / residual accounts"| IGA
~~~

This is an **illustrative** architecture. In practice, an IdP may embed the directory inside the product or own the user objects directly; IAM may provision to the IdP first and then sync to the directory; or a system may have no LDAP server at all. What matters is defining **data sources, sync directions, and where permissions are enforced**.

### 8.1. "Single Source of Data" Does Not Mean a Single Database

An enterprise may maintain multiple directories by legal entity, environment, location, or identity type. The model must define the **source of truth for each attribute**, manage namespaces, and avoid synchronization loops.

For example, if the IdP writes display names back to the directory while an HRIS connector continuously overwrites names, the systems may repeatedly overwrite each other. Rules for **unidirectional updates or controlled precedence**, along with source/version tracking, are required.

## 9. Joiner: Creating a User Entry for the Right Person at the Right Time

### 9.1. From HRIS to Directory

A Joiner may be processed in this sequence:

1. HRIS confirms the **new hire, personnel ID, worker type, and Start date**.
2. IAM performs **identity proofing**, deduplication, and links the exact subject ID.
3. Department code, job title, manager, and record status are validated against the schema.
4. A user entry/account is created in the directory with a **persistent ID** and required attributes.
5. If policy permits **pre-provisioning**, the account may exist in a pending state, unable to log in or hold business access yet.
6. At activation time, after re-checking source data, the IdP/directory enables the account per policy; IAM grants approved entitlements.
7. SCIM/APIs sync to applications; accounts and actual permissions are verified.

### 9.2. Start Date Is Not Synonymous with createdAt

Suppose HRIS creates a record on Nov 20, while the Start date is Dec 1. The directory might create the user entry on Nov 25 so systems can prepare devices/email. **The existence of the entry does not prove the employee is allowed into systems on Nov 25.**

Distinguish between:

- **recordCreatedAt**: when the entry was created.
- **startDate**: business date when the relationship takes effect.
- **activationAt**: technical timestamp when IAM is permitted to activate, calculated per timezone/policy.
- **entitlementEffectiveAt**: when specific permissions begin.

The activation job must re-verify the **latest data version and current HRIS status**, especially if the Start date is postponed or the hire is canceled.

### 9.3. Avoiding Duplicate Users

Do not deduplicate using full name or email alone. Use source IDs with namespaces and the subject–engagement–directory correlation table. If two records show signs of being related without certainty they are the same person, route to a verification workflow instead of merging; an erroneous merge can grant person A's credentials access to person B's permissions.

## 10. Mover: Updating Attributes and Revoking Old Permissions

A **Mover** occurs when someone changes department, job title, manager, location, or responsibilities without leaving the organization. The directory may receive changes through HRIS/IGA, but actions must depend on attribute type and effective date.

### 10.1. Example Transfer from Sales to Finance

| State | Before Mover | After Mover |
| --- | --- | --- |
| **subjectId** | person-1042 | Unchanged. |
| **directoryObjectId** | directory-object-781 | Usually unchanged if same entry/account. |
| **departmentId** | SALES | FINANCE. |
| **managerSubjectId** | person-2010 | person-2088. |
| **Approved business group** | sales-reader | finance-reader. |
| **Permissions to revoke** | No Mover yet | sales-reader and no-longer-appropriate direct permissions. |

A proper workflow does not merely add **finance-reader**; it must **remove old permissions** if the new role no longer requires them. Only adding permissions leads to **privilege creep**.

### 10.2. Groups and Effective Timing

When changing groups:

- A directory update may complete before every domain controller/replica or IdP cache sees the change.
- Application permissions may rely on already-issued tokens/claims that do not update immediately.
- An application may use local group mappings or permissions granted directly outside the directory.
- Policy must know which permissions are **newly granted**, **revoked**, and when they must take effect.

On a manager change, a directory field may update while access request approval routes have not changed. In-flight workflows, delegations, and subordinate data access must be handled under explicit rules; **a manager DN does not automatically grant all administrative rights**.

## 11. Leaver: Disabling the Directory Account Does Not Mean Deprovisioning Is Done

When an authoritative source confirms an Employee or Contractor relationship has ended:

1. IAM records the **subject/engagement** and the effective Leaver timestamp.
2. The directory/IdP **disables authentication** for the associated account per policy.
3. **Groups, entitlements, privileged accounts, and credentials** that are no longer valid are revoked or restricted.
4. **IdP sessions, local app sessions, refresh tokens, PATs, API keys, and certificates** are handled per each system's capabilities.
5. Deprovision status is propagated via SCIM/APIs to applications; avoid relying solely on a flag in the directory.
6. **Read back state from each target**, investigate discrepancies, and retain an audit trail of requests, responses, and verifications.
7. Transfer ownership of data and workloads that must remain running; retain minimal audit records per valid retention schedules.

### 11.1. Common Leaver Mistakes

| Scenario | Why it is dangerous | Control |
| --- | --- | --- |
| Directory user disabled, but app retains local password. | Departed user can log in outside the IdP. | Inventory apps, disable local accounts, and verify directly. |
| User deleted, but tokens/sessions remain valid. | Old access path is not blocked. | Revoke sessions/tokens and check permissions at the API. |
| Immediate entry deletion loses correlation IDs. | Difficult to account for login and approval history. | Store minimal references in an audit store with a separate retention schedule. |
| SCIM connector fails, but IAM job reports completed. | Old app accounts and groups persist. | Track per-system status, retry, and reconcile after commands. |
| Departed employee owned a service account. | Secrets or machine access persist without an owner. | Transfer owner, rotate credentials, review permissions. |
| Restoring from a backup taken before termination date. | Locked accounts may be resurrected. | Re-apply Leaver/deny-access events before serving traffic. |

**A directory typically only knows user status within its own scope.** The absence of an entry in LDAP does not prove that SaaS applications have cleared sessions, standalone credentials, or local roles.

### 11.2. Deletion, Disabling, and Data Retention

For a Leaver, **immediate access revocation per policy** must be separated from **record deletion**. Certain HR, transaction, and log data may need to be retained for legally mandated periods; this **does not require keeping the account active**. Usable password verifiers or API secrets should not be kept active merely for audit purposes.

## 12. Directory Groups, RBAC, and ABAC

### 12.1. Directory Groups Are Not Automatically Business Roles

A group such as **finance-readers** may be mapped by IAM to a report-reading role in an application, but only when appropriate policies and integrations exist.

~~~text
HRIS jobCode / departmentId
       |
       v
IAM policy + approvals + effectiveAt
       |
       v
Expected group membership / entitlement
       |
       v
Directory / SCIM / IdP
       |
       v
Application maps roles and checks permissions at the resource
~~~

Applications must know which groups are trusted, which carry authorization meaning, and who is allowed to modify membership. **Never allow users to add themselves to privileged groups** or edit `departmentId` used for ABAC.

### 12.2. Nested Groups and Dynamic Groups

- **Direct membership:** user is assigned directly to the group.
- **Nested membership:** a group contains another group, if supported by the directory and application.
- **Dynamic membership:** group membership is computed from attributes/policies, depending on the technology.

Do not assume all APIs or SSO claims handle nested groups identically. Some systems return only direct members; others expand indirect members or cap claim/token sizes. **Effective membership** must be checked in the exact system enforcing permissions.

### 12.3. ABAC and Attribute Freshness

Pseudocode example:

~~~text
ALLOW if
    subject.lifecycleState == "ACTIVE"
    AND subject.departmentId == resource.ownerDepartmentId
    AND subject.approvedRole == "READER"
    AND request.action == "read"
~~~

This is an illustrative **Attribute-Based Access Control (ABAC)** model. It is only reliable when `departmentId`, relationship state, and roles are updated from authoritative sources. If the directory has changed departments while the application holds stale claims/caches, a decision that is **logically correct may still be wrong due to stale inputs**.

## 13. Directory and IdP: Data Used in Authentication, MFA, and SSO

An IdP may use a directory as a user source, store accounts directly in a cloud directory, or link via a connector. However:

- **Directory lookup** indicates a user entry exists; it does not prove the user has authenticated.
- **LDAP Bind** is one specific mechanism and does not replace all forms of MFA or OIDC/SAML.
- **SSO** issues a federated login result, but does not automatically create entitlements inside an application.
- **SCIM** provisions Users/Groups under orchestration, but does not issue authentication sessions.

### 13.1. Example of an Issue Often Misnamed an "SSO Error"

The IdP authenticates An successfully and issues a valid OIDC ID token, yet the application returns 403. Possible causes:

1. SCIM has not created the local account yet.
2. Directory membership has not synced yet.
3. The application role has not been approved.
4. The token contains stale group claims.
5. ABAC legitimately denies access because the data is outside An's authorization scope.

**Do not reset passwords or disable MFA just to "fix" a 403 error.** Pinpoint the exact layer failing and verify expected permissions from IAM.

### 13.2. Token Lifetimes and Leaver Status

When a directory account is disabled, the IdP can block new logins. However, a previously issued application session or self-contained access token **may remain usable until expiration** if the resource server lacks a revocation or current-state check mechanism. Therefore, deprovisioning must evaluate tokens, sessions, and target systems, not just user directory status.

## 14. Service Accounts, Privileged Identities, and Devices

A directory can store not only Employees, but also **service accounts, computers, operational groups, and administrative accounts**. Although they are all entries, they have different lifecycle characteristics.

### 14.1. Service Accounts

A reporting service may use a machine account with its own credentials. Attributes requiring governance:

| Attribute | Role |
| --- | --- |
| **principalId / accountId** | Identifies the technical identity. |
| **ownerTeam / technicalOwner** | Responsible person/team. |
| **applicationId / workloadId** | Which service or job uses the account. |
| **environment** | Development, staging, or production. |
| **credentialType / rotationPolicy** | Secret, certificate, managed identity, and rotation/revocation schedule. |
| **entitlementScope** | Which systems/resources are permitted to be accessed. |
| **lifecycleState / reviewAt** | Whether the service is still active and when it is reviewed. |

Do not force service accounts into an Employee model with birthdates, HR managers, or fake HRIS profiles. If an Employee owner leaves, **transfer responsibility**, review permissions, and rotate credentials as needed; do not arbitrarily disable a valid production workload, nor allow ownerless accounts to operate indefinitely.

### 14.2. Privileged Accounts

Admin accounts may exist in the same directory, but should be governed by **dedicated protections**: strong authentication, PAM/just-in-time privilege where appropriate, usage monitoring, expiration, separation of duties, and credential reset controls. Locking a user's standard account does not guarantee all secondary admin accounts have been revoked; linked inventories are required.

### 14.3. Device Directory

Some directories manage computer/device objects. They may participate in conditional access policies or device management; however, **a device existing in the directory does not mean it is healthy or permitted to access resources**. Management status, device posture, and policy must be checked at the enforcement system.

## 15. Synchronization, Replication, and Reconciliation

Enterprise directories typically have **multiple replicas** or connectors syncing to IdPs, SaaS apps, and internal applications. This introduces latency, event ordering challenges, and partial failures.

### 15.1. Types of Discrepancies to Recognize

| Issue | Scenario | Handling approach |
| --- | --- | --- |
| **Replication lag** | Directory node A has the new group; node B has not updated yet. | Measure convergence time; read back using provider mechanisms. |
| **Connector delay** | HRIS updated a Mover, but IdP/SaaS still uses stale attributes. | Monitor queues, retries, versions, and effective timestamps. |
| **Stale event** | Old manager event arrives after a newer event. | Use source record version/effective date; do not overwrite blindly. |
| **Duplicate event** | Same Joiner sent multiple times. | Idempotency by event ID and stable person/engagement ID. |
| **Partial failure** | Adding new group succeeds, but removing old group fails. | Track status per operation and reconcile actual entitlements. |
| **Manual drift** | Admin modifies user/group directly outside IAM workflow. | Alert on changes outside authoritative source, reconcile, and manage exceptions. |
| **Backup restore** | Directory restored to a state before a Leaver was disabled. | Reconcile JML, credentials, and permissions before resuming service. |

### 15.2. Why Reading Back State Matters

An IAM job may have sent a **Modify** request to an LDAP server and received a success response, yet:

- Another replica has not seen the update.
- The IdP cached the old group membership.
- The SaaS app has not synced via SCIM.
- The application holds direct roles outside directory groups.
- Active tokens/sessions do not yet reflect the new state.

Therefore, state must be verified at the **final authorization decision system**, not only at the first command-receiving point.

### 15.3. Pattern for Handling Identity Change Events

~~~text
onAuthoritativeLifecycleEvent(event):
    verifySourceSchemaAndAuthorization(event)
    if eventAlreadyProcessed(event.eventId):
        return

    subject = resolveBySourcePersonAndEngagementId(event)
    if subject is ambiguous:
        openManualIdentityReview(event)
        return

    if event.version < subject.latestTrustedVersion:
        recordIgnoredStaleEvent(event)
        return

    normalized = validateAndMapAttributes(event)
    if normalized.hasCriticalErrors:
        quarantineAndAlertDataOwner(event)
        return

    saveCanonicalStateAndProvenance(subject, normalized, event)
    expected = evaluateJmlAndAccessPolicies(subject, event.effectiveAt)
    updateDirectoryAccountAndGroups(expected)
    synchronizeIdpAndTargetApps(expected)
    verifyDirectoryReplicasAndActualTargetAccess(expected)
    recordAuditableResultsAndOpenExceptions(expected)
~~~

This is **architectural pseudocode**, not runnable LDAP or SCIM code. In real products, one must separate effective-date scheduling jobs, re-check the latest state when due, manage partial transactions, rate limits, retries, backoff, and data conflict handling. Never allow stale events to re-enable a Leaver account.

## 16. Security and Privacy of the User Directory

The directory centralizes organizational data and identity access paths; misreading or mis-modifying a single entry can affect many applications. Both **data**, **integration credentials**, and **permission changes** must be protected.

### 16.1. Read and Write Permissions

- **Least privilege:** applications may look up only required attributes; connectors with write rights must be strictly scoped to the exact OUs, objects/attributes, and operations needed.
- **Administrative ACL / RBAC:** separate permissions to create users, modify HR attributes, alter privileged groups, reset passwords, and delete accounts.
- **Separation of duties:** the approver of privileged access should not simultaneously be able to self-grant that privilege.
- **Privileged access:** administrators use controlled privileged credentials/sessions; restrict standing administrative rights where suitable mechanisms exist.
- **No broad anonymous access:** avoid exposing email lists, department structures, or sensitive groups without justification.

### 16.2. Protecting Communications and Credentials

- Use TLS with **certificate verification**; avoid simple binds over cleartext connections.
- Use **per-application** service principals or integration accounts rather than full-privilege admin accounts.
- Store secrets in a secret vault and rotate/revoke them when owners leave, integrations change, or incidents occur.
- Restrict broad queries, apply timeouts/pagination, and validate inputs to reduce data leakage or overload.
- Monitor anomalous failed logins, bulk enumeration queries, and privileged group modifications.

### 16.3. Personal Data

A directory may store full names, emails, phone numbers, locations, manager relationships, and HR data; this data must be protected according to its purpose and applicable regulations.

Recommended practices:

1. **Attribute minimization:** do not copy medical records, personal ID documents, or salary details into the directory merely for lookup convenience.
2. **Scope access:** if an app does not need `manager` or `employeeNumber`, do not emit those fields.
3. **Log sensitive lookups and permission changes**, without storing passwords/tokens/private keys.
4. **Define retention schedules** for user entries, correlation metadata, and audit records upon Leaver.
5. **Control copies and exports**, especially LDIF files, directory backups, or debug logs.

**Hiding a user from search lists does not mean disabling the account**; disabling an account also does not mean personal data has been deleted per policy.

## 17. Event Tracking and Directory Auditing

To explain an IAM decision, it must be possible to trace **who created/modified a user, from which source, which attributes/groups changed, when, and which target permissions were affected**.

### 17.1. Required Evidence

| Evidence | Suggested content | Purpose |
| --- | --- | --- |
| **Lifecycle source** | HRIS event ID, subject/engagement ID, status, effectiveAt. | Establishes the effective relationship. |
| **Directory object** | Directory ID, before/after DN, account status, schema/namespace. | Identifies the exact account. |
| **Before/after attributes** | Department, manager, critical group memberships. | Analyzes Mover events and prior permissions. |
| **Policy/approval** | Policy ID/version, approver, and justification for change. | Proves grants/revocations had proper authority. |
| **Update command** | Operation, request ID, actor/service principal, timestamp. | Shows who or which workflow executed it. |
| **Target verification** | Readback of IdP, SCIM, local accounts, and entitlements. | Distinguishes sent/acknowledged/verified. |
| **Exceptions and retries** | Failed targets, owner, remediation deadline, closure outcome. | Prevents residual accounts/permissions. |

Example internal audit record (containing no secrets):

~~~json
{
  "eventType": "DIRECTORY_USER_GROUPS_RECONCILED",
  "eventId": "iam-dir-20261123-042",
  "traceId": "mover-person-1042-20261201",
  "subjectId": "person-1042",
  "engagementId": "EMP-5812",
  "directoryObjectId": "directory-object-781",
  "sourceSystem": "hris-primary",
  "sourceEventId": "hr-mover-618",
  "action": "RECONCILE_GROUP_MEMBERSHIP",
  "expectedGroups": ["finance-readers"],
  "removedGroups": ["sales-readers"],
  "result": "VERIFIED",
  "policyVersion": "access-map-v7",
  "verifiedAt": "2026-12-01T01:05:00Z"
}
~~~

This is an **illustrative schema**. Real logs require access control, tamper/deletion protection, retention management, and only necessary data. Never store passwords, sensitive hashes, tokens, session cookies, or full HRIS records just to "make debugging easier."

### 17.2. Conclusions That Must Be Distinguished

- **Directory Modify success**: the server accepted the change at the protocol level within that scope.
- **Replica reconciled**: inspected replicas observe the expected state.
- **IdP synchronized**: the IdP has the appropriate account/attributes.
- **Application provisioned**: the application holds the expected account/groups/roles.
- **Access effectively revoked**: in-scope access paths have been verified to lack permissions, including controlled sessions/tokens.

Do not conflate these five types of evidence.

## 18. Case Study: Mover and Leaver in a Multi-Directory System

**Context:** An enterprise uses AD DS for internal staff, a cloud IdP for SSO, and a SaaS app using SCIM. Employee An transfers from Sales to Finance on Dec 1; one month later An leaves the company. This is an illustrative scenario, not describing a specific product.

### 18.1. On Mover

| Step | Expected data | Risk if missing |
| --- | --- | --- |
| HRIS emits department change with effective timestamp. | `departmentId=FINANCE`, new manager. | IAM processes on wrong date or for wrong person. |
| IAM computes new permissions and permissions to revoke. | Add finance-reader, remove sales-reader. | Accumulates both sets of permissions. |
| Directory updates entry and groups. | Account ID preserved, membership accurate. | DN/username change leads to broken correlation. |
| IdP updates relevant claims/groups. | New data reaches authentication/SSO layer. | Token cache retains old groups. |
| SaaS receives SCIM update and reconciles. | App role reflects Finance only, no longer Sales. | IdP succeeds while app still holds old permissions. |

If SaaS returns **403** on a Finance feature, check **SCIM/role/ABAC** before thinking about resetting passwords. At the same time, prove that Sales permissions were revoked.

### 18.2. On Leaver

| Step | Expected outcome | What to verify |
| --- | --- | --- |
| HRIS notifies termination. | Leaver event has exact subject/engagement and effective time. | Trusted source, timestamp, and version. |
| Directory/IdP locks account. | Blocks new logins per policy. | Secondary accounts and related admin accounts. |
| IAM revokes entitlements. | Finance groups/roles, VPN, SaaS, credentials lose validity. | No remaining direct permissions, nested groups, or PATs. |
| SCIM/API deprovisions SaaS. | Local account disabled via target mechanism. | Response and state readback. |
| Sessions/tokens handled. | Old access paths invalid within scope. | Residual window from caches, token TTLs, and app sessions. |
| Data handover. | Valid owner receives retained business assets. | Do not re-enable the user merely to access documents. |

**Takeaway:** both "AD account disabled" and "SCIM active=false" are evidence at **one layer**, and do not prove that every SaaS session or independent API credential has been invalidated.

## 19. Troubleshooting User Directory Issues by Symptom

| Symptom | Possibilities to check | Safe handling |
| --- | --- | --- |
| **User not found** | Wrong base DN/scope/filter; Joiner sync has not run; wrong ID mapping. | Check object ID, source event, OU, and read permissions; do not rush to create a duplicate. |
| **LDAP Bind failed** | Credentials, account state, TLS, policy, endpoint. | Classify the server-side error; do not disable TLS or test with admin credentials. |
| **User exists in directory, but SSO fails** | IdP sync lag, federation config, MFA, local account. | Check layer by layer: IdP → SAML/OIDC → app; do not conclude from LDAP entry alone. |
| **New group does not take effect** | Replica/cache, nested group, connector, app mapping. | Verify effective membership at the enforcement point. |
| **Username rename created a new account** | Mapping relied on email/UPN/DN instead of stable ID. | Stop auto-merging, verify IDs, and link the account properly. |
| **New manager does not appear** | Manager entry does not exist at target yet or wrong DN/SCIM ID. | Resolve manager in the target system; record an exception. |
| **Leaver still accesses SaaS** | Local account, PAT, session, SCIM failure. | Deprovision/revoke each path, reconcile, and escalate as an incident if needed. |
| **Directory returns different results across servers** | Replication lag, routing, replica failure. | Check replication health, convergence time, and consistency. |
| **Directory queries are slow** | Unselective filters, indexing, paging, or high load. | Restrict attributes/scope, tune queries, and monitor performance. |

For authentication and authorization errors, **never ask users to send passwords, tokens, or private keys over tickets/chat**. Metrics and sanitized technical traces are usually sufficient to locate the failing layer.

## 20. Metrics for Evaluating Directory Quality in IAM

| Metric | Suggested measurement | Meaning |
| --- | --- | --- |
| **Rate of users with stable identity linkage** | Directory accounts properly tied to subject/engagement and source ID ÷ total in-scope users. | Reduces duplicates and mis-attributions. |
| **On-time Joiner provisioning rate** | Eligible Joiners with verified account/groups ÷ Joiners requiring processing. | Measures access readiness. |
| **Mover update latency** | From source effectiveAt until directory/IdP/apps reach expected state. | Monitors attribute and permission freshness. |
| **Complete Leaver deactivation rate** | Accounts/permissions on target systems verified revoked ÷ accounts/permissions due for revocation. | Detects residual access. |
| **Duplicate or ownerless account count** | User entries that cannot resolve to a valid subject/relationship. | Orphaned account risk. |
| **Critical attribute source-accuracy rate** | Department/manager/state matching authoritative source ÷ inspected records. | Mapping and update quality. |
| **Replication lag / connector lag** | Convergence time across relevant replicas/targets. | Detects stale data causing auth/authz errors. |
| **Out-of-process privileged group edits** | Membership events lacking valid policy/approval. | Detects privilege escalation or drift. |
| **Complete audit trail rate** | Changes linking source → IAM policy → directory → app verification ÷ total auditable changes. | Traceability. |
| **Overdue exception count** | Failed connectors, wrong account states, duplicates, and unverified cases. | Security debt and operational incidents. |

Metrics must specify **directory scope, applications, account types, and verification methods**. Never claim "100% deprovisioned" when applications remain uninventoried or lack session/token verification.

## 21. User Directory Implementation Checklist

1. Are **directory, HRIS, IAM/IGA, IdP, SCIM, and application permissions** clearly distinguished?
2. Have **schemas, object classes, DNs/RDNs, namespaces, groups, mandatory attributes**, and authoritative sources been defined?
3. Is there a **stable subject ID** and correlation table from HRIS/engagement to directory object, IdP, and SCIM user ID?
4. Have you avoided using email, displayName, or DN as the sole immutable key?
5. Are there rules handling **renames, OU moves, rehires, duplicate people, and multiple engagements**?
6. Do LDAP queries enforce **TLS, certificate verification, filter escaping, least privilege, query limits**, and protected credentials?
7. Are permissions to edit users, managers, privileged groups, reset passwords, and delete accounts separated?
8. Are **Joiners** verified and activated according to Start date/policy without granting access prematurely?
9. Do **Movers** update attributes/groups on time, **revoke old permissions**, and reconcile applications?
10. Do **Leavers** lock directory/IdP, disable local accounts, handle sessions/tokens/API keys, and preserve required audits?
11. Are direct/nested/dynamic groups and their impact on **RBAC/ABAC** verified at enforcement points?
12. Do service accounts, admin accounts, and devices have **separate owners/policies** instead of being treated mechanically like Employees?
13. Does sync/replication detect stale events, duplicates, per-target errors, and manual changes outside IAM?
14. Is there a process to check **actual state in the IdP, applications, and APIs** rather than relying solely on directory update commands?
15. Are the directory and logs data-minimized for personal data, ACL-protected, backed up, and governed by retention schedules?
16. Can changes be traced from a JML event to **user entry, groups, roles, API/SSO sessions, and final outcomes** without storing secret credentials?

**Key takeaway:** **The user directory is the structured store and lookup repository for user account data, attributes, and group relationships in an IAM ecosystem.** To manage the lifecycle safely, you must link the **right subject to the right directory record via a stable ID**, establish authoritative sources, and synchronize attributes and status at the right time while protecting LDAP/APIs with TLS and least privilege. **A directory update does not equal successful permission granting or revocation**: Joiner, Mover, and Leaver are only verified complete when the IdP, SCIM/applications, and related access paths reflect policy, leave an audit trail, and carry no unintended residual access.
