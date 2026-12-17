# Connecting User Directories, SSO, and Group Permissions

An organization may use Microsoft Active Directory, LDAP, or Atlassian Crowd to manage thousands of employee accounts while still needing Bitbucket Data Center to control who can log in, who can view repositories, and who can push or merge. If every application keeps a separate user/group list, operations must create and revoke accounts repeatedly; if you simply connect a directory and assume everyone now has Bitbucket access, users encounter login failures or receive permissions beyond need.

To organize identity properly, distinguish **directory**, **authentication**, **single sign-on (SSO)**, **group membership**, and **authorization**. Directories supply accounts/groups; LDAP, Crowd, or a SAML IdP can authenticate users; SSO lets users sign in across multiple applications with one authentication session; Bitbucket still enforces **global, project, repository, and branch permissions** to decide which actions are allowed.

This lesson belongs to the **Data Center** chapter of the **COLLABORATION_BITBUCKET** module. Content connects directory integration with collaborative development on Bitbucket: workspace/instance, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Pipelines, webhooks, runners, and source security. The focus is **self-managed Bitbucket Data Center**; Bitbucket Cloud procedures, menus, and permissions must not be substituted for Data Center.

> **Core principle:** **SSO authenticates users; directories supply users/groups; Bitbucket permissions grant application access.** Connecting LDAP/Crowd/Jira does not automatically grant global Bitbucket access. SAML SSO does not automatically sync group memberships or grant Read/Write on repositories. Verify all three parts independently before wide rollout.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish the four functions: **authentication, authorization, user management, and group membership**.
2. Describe the roles of **internal directory, LDAP/Active Directory, Jira Data Center, Atlassian Crowd, and SAML IdP**.
3. Choose appropriately between **LDAP full user/group management** and **delegated LDAP authentication**.
4. Explain why external directories are typically **read-only** in Bitbucket and where user/group memberships must be updated.
5. Configure key LDAP parameters: host, port, SSL/TLS, bind account, Base DN, user/group filters, and schemas.
6. Understand **directory order**, duplicate usernames/groups, nested groups, and multi-directory synchronization.
7. Distinguish Jira Data Center connections from Jira Cloud and understand Jira directory integration limits.
8. Explain when to use Crowd as a user/group management and SSO layer across multiple applications.
9. Describe the **SAML 2.0 SSO** flow across browser, Bitbucket Data Center, and identity provider (IdP).
10. Configure SAML conceptually: issuer, SSO URL, X.509 certificate, NameID/username mapping, ACS URL, and Audience/Entity ID.
11. Distinguish SSO from **JIT provisioning**, directory synchronization, and global Bitbucket access.
12. Design group mappings to **global/project/repository permissions** using least privilege.
13. Control license counts, onboarding, team transfers, and offboarding.
14. Plan an SSO pilot, fallback, testing, and troubleshooting without locking out all administrators.

## 2. Four Identity Functions to Keep Separate

Atlassian describes user management as comprising four components. An external directory may handle one or more components, but **do not treat them as a single unified function**.

| Component | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is logging in? | LDAP verifies password; IdP sends SAML assertion |
| **Authorization** | What is that person allowed to do? | Bitbucket permissions allow Read/Write/Admin |
| **User management** | Where are account profiles created/updated? | LDAP manages name, email, status |
| **Group membership** | Which groups does that person belong to? | AD group `commerce-developers` |

Example of a user existing in Active Directory:

~~~text
AD user: an.nguyen
  account: active
  group: commerce-developers

Bitbucket:
  LDAP directory: connected
  SAML SSO: successful
  Global Bitbucket User: granted
  Project COM: Write
  Repository payment-service: access via project
  Branch main: protected
~~~

When the user logs in, SAML/LDAP verifies identity. Bitbucket then checks `an.nguyen`'s permissions and synchronized group memberships. **Successful SAML does not automatically create `Project COM: Write`**; permissions must be configured inside Bitbucket.

### 2.1. Overall Flow Diagram

~~~mermaid
flowchart TD
    HR["HR / IT: employee lifecycle"] --> IDP["Identity Provider / AD / LDAP"]
    IDP --> DIR["Bitbucket user directory: users + groups"]
    IDP -->|"SAML 2.0 assertion"| SSO["Bitbucket SSO authentication"]
    DIR --> AUTH["Bitbucket identity + group membership"]
    SSO --> AUTH
    AUTH --> GLOBAL["Global permission: login / admin"]
    GLOBAL --> PROJECT["Project permission"]
    PROJECT --> REPO["Repository permission"]
    REPO --> BRANCH["Branch permissions / PR / merge checks"]
    BRANCH --> GIT["Git / pull request / release actions"]
~~~

**The diagram shows two parallel flows:** directory and SSO can draw from the same IdP/enterprise identity source, yet Bitbucket still evaluates users/groups and permissions separately. Group changes in AD require directory sync; SAML policy changes do not automatically update group mappings.

## 3. Internal Directory and External Directories

### 3.1. Internal Directory

Bitbucket Data Center enables an **internal user directory** out of the box upon installation. The initial administrator account is stored here. Admins/System Admins can create users, groups, edit profiles, alter memberships, and assign permissions for internal accounts.

The internal directory fits when:

- The instance has a small user base or is a lab environment.
- The organization wants Bitbucket to manage users/groups natively.
- No enterprise directory system exists yet.
- A backup internal account is needed per admin/recovery procedures.

The drawback is user/group duplication across applications; onboarding, team transfers, and offboarding must be repeated in every system.

### 3.2. External Directories

Bitbucket Data Center supports enterprise directory models such as:

- **Microsoft Active Directory**.
- LDAP/LDAPS and LDAP-compatible directories such as OpenLDAP.
- **Atlassian Crowd**.
- **Atlassian Jira Data Center** under supported delegated user management models.

External directories allow reusing existing accounts/groups and centralizing edits in the source system. With an external directory in read-only mode, Bitbucket pulls users/groups/memberships from the source and prevents editing them directly in Bitbucket's UI.

### 3.3. External Directories Do Not Automatically Grant Login Access

This is the most critical point during deployment:

~~~text
LDAP account exists                   : YES
LDAP group membership                 : YES
Bitbucket directory sync              : SUCCESS
Global Bitbucket User permission      : NO
Bitbucket login                       : DENIED
~~~

After granting global permission:

~~~text
LDAP account exists                   : YES
LDAP group membership                 : YES
Bitbucket directory sync              : SUCCESS
Group has Global Bitbucket User       : YES
Bitbucket login                       : ALLOWED
Project / repository permissions     : evaluated separately
~~~

Bitbucket requires assigning **global access permission** to users or groups. Organizations commonly maintain a group like `bitbucket-users` or `bb-users` and assign global **Bitbucket User** to it. Members of that group become eligible to log in; project/repository permissions are still configured separately.

## 4. Choosing the Right LDAP Model

Bitbucket supports two common ways to connect LDAP; choose the right one from the start.

### 4.1. LDAP Managing Users/Groups and Authentication

The **Connect to an LDAP directory** model uses LDAP for user authentication and account management:

1. Bitbucket connects to LDAP and syncs users/groups/memberships into its application directory cache.
2. LDAP is the authoritative source for attributes and group membership.
3. Bitbucket authenticates passwords against LDAP.
4. Bitbucket evaluates permissions from synchronized group/user data.
5. Edits to user details or group memberships must happen in LDAP.

Fits when the enterprise wants AD/LDAP as the **source of truth** for users and groups.

### 4.2. LDAP Authentication Only, Bitbucket Managing Users/Groups

The **Internal with LDAP Authentication** model uses LDAP to verify passwords while keeping user/group management in Bitbucket's internal directory:

- Bitbucket manages accounts and groups.
- LDAP checks passwords on login.
- Users can be created manually in the internal directory, or created on first sign-in using **Copy users on login**.
- Group memberships are managed inside Bitbucket.

Fits when the enterprise wants LDAP strictly as an authentication provider while managing users/groups inside Bitbucket.

### 4.3. Comparing the Two Models

| Criterion | LDAP user/group management | Delegated LDAP authentication |
| --- | --- | --- |
| User profile source | LDAP | Bitbucket internal directory |
| Group membership source | LDAP | Bitbucket internal directory |
| Password verification | LDAP | LDAP |
| User/group edits in Bitbucket | No for read-only directories | Yes in internal directory |
| User/group sync | Yes | Not in the internal management sense |
| Copy user on login | Not the primary purpose | Can be enabled |
| Offboarding location | LDAP, then audit Bitbucket grants | Bitbucket account/group and LDAP password state |
| Use when | Organization standardized enterprise directory | Only delegating password authentication |

**Do not configure both models casually just to test on the same users/groups without understanding directory order and duplicate names.** If a user exists in multiple directories, lookups and memberships depend on ordering.

## 5. Connecting LDAP/Active Directory

### 5.1. Prerequisites

Before adding a directory:

1. Hold authorized Bitbucket Admin rights to configure User Directories.
2. Identify LDAP host/FQDN, port, and network path from all Bitbucket nodes.
3. Have a **bind account** with read-only permissions sufficient for users, groups, and memberships to sync.
4. Know Base DN, User DN, Group DN, schema attributes, and membership model.
5. Have a valid TLS certificate if using LDAPS/SSL.
6. Define which users/groups to sync via LDAP filters.
7. Check license user count and group mappings before granting global access.
8. Keep a backup internal admin and rollback plan if the new directory fails.

### 5.2. Important Configuration Fields

| Field | Meaning | Illustrative example |
| --- | --- | --- |
| Directory name | Friendly name for directory | Corporate Active Directory |
| Directory type | Schema type | Microsoft Active Directory |
| Hostname | LDAP server FQDN | ad.example.internal |
| Port | LDAP/LDAPS port | 389 or 636 per config |
| Use SSL | Use SSL/TLS connection | Enable after installing trust certificate |
| Username / Bind DN | Account Bitbucket uses to query LDAP | cn=bb-reader,ou=service,dc=example,dc=com |
| Password | Bind account password | Store in secure config, never write in docs |
| Base DN | Root DN for queries | dc=example,dc=com |
| Additional User DN | Subtree for users | ou=Users |
| Additional Group DN | Subtree for groups | ou=Groups |
| User schema | Username, display name, email attributes | `uid`, `cn`, `mail` per schema |
| Group schema | Group name and object class | `cn`, `group` per schema |
| Membership schema | How group membership is represented | `member`, `memberOf`, or matching attribute |

Values above are **examples only**. Never copy `uid`, `cn`, `member`, or Base DN from another environment without verifying your real directory schema.

### 5.3. LDAP and LDAPS

Atlassian documentation illustrates LDAP port 389 and port 636 for SSL. Choose based on your actual LDAP setup:

- **Plain LDAP:** unencrypted transport unless StartTLS is enabled; avoid across untrusted networks.
- **LDAPS/SSL:** requires a certificate chain trusted by the Bitbucket JVM; verify hostname, expiry, and CA.
- **StartTLS:** use only if properly configured and supported by version; do not confuse with the UI's Use SSL checkbox.

Never disable certificate validation to work around TLS errors. Update truststores/certificates via approved organizational procedures.

### 5.4. Bind Account Permissions

The bind account needs minimum permissions to:

- Bind to LDAP.
- Read user records.
- Read group records and membership attributes.
- Read attributes needed for incremental sync if enabled.
- Access Deleted Objects or special containers only if sync truly requires them and proper rights are granted.

Never use a domain administrator account just because Bitbucket needs to read the directory. Insufficient read rights can break full/incremental sync or leave group memberships stale.

### 5.5. LDAP Filters to Scope Synchronization

LDAP filters ensure only users/groups needed for Bitbucket are synced, reducing unnecessary data and search latency.

Illustrative example filtering two groups:

~~~ldap
(&(objectClass=group)(|(cn=bitbucket-users)(cn=commerce-developers)))
~~~

Actual filters depend on directory schema and naming conventions. Active Directory may use `objectCategory`, `objectClass`, `sAMAccountName`, `memberOf`; OpenLDAP may use different attributes. **Test filters with an LDAP browser or IT-approved tool** before deploying to production.

### 5.6. Configuration in Bitbucket UI

General path:

~~~text
Bitbucket Data Center
  → Administration
  → Accounts
  → User Directories
  → Add Directory
  → Microsoft Active Directory / LDAP
  → enter Server, LDAP schema, permissions, and advanced settings
  → Test connection
  → Save
  → check Directory order
~~~

After saving:

1. Wait for synchronization to complete.
2. Verify user/group counts and several sample memberships.
3. Verify usernames/emails match existing Bitbucket accounts where expected.
4. Check global Bitbucket access groups.
5. Test login with a test account.
6. Test cloning a repository under granted permissions.

## 6. LDAP Permissions, Synchronization, and Nested Groups

### 6.1. Read Only

With LDAP **Read Only**, users/groups/memberships are read from the directory server. Bitbucket prevents editing them in application admin screens; changes must occur in LDAP.

### 6.2. Read Only, with Local Groups

Some setups support **Read Only, with Local Groups**:

- Origin LDAP users, groups, and memberships remain editable only in LDAP.
- Admins can create local groups in the internal directory.
- LDAP users can be added to local groups to grant Bitbucket-specific project permissions.

This is useful when enterprise directories own base users while Bitbucket needs local project-level groups. Name them clearly to distinguish LDAP groups from local groups.

### 6.3. Synchronization

Bitbucket syncs user/group data from external directories on a configured schedule. **Incremental synchronization** fetches only changes since the last sync; major changes or membership inconsistencies may require full synchronization.

Factors affecting sync:

- Number of users, groups, and memberships.
- LDAP search scope and filters.
- Overly broad Base DN.
- Nested groups and membership schema.
- Bind account read privileges.
- Network latency and directory availability.
- Synchronization interval and caches.

Do not assume AD group changes appear instantaneously in Bitbucket. Verify the sync interval, monitor logs, and check when updated memberships take effect.

### 6.4. Nested Groups

Nested groups allow one group to be a member of another group. Example:

~~~text
bitbucket-users
  ├── commerce-developers
  │     ├── checkout-team
  │     └── payment-team
  └── platform-engineers
~~~

When enabling nested group support:

- Confirm LDAP/Crowd actually supports nested groups.
- Confirm parent and child groups are both synced.
- Test that a user in a child group inherits permissions granted to the parent group.
- Monitor sync performance under deep nesting.
- Avoid circular group memberships.

Nested groups do not create permissions on their own; they supply memberships evaluated by Bitbucket grants.

### 6.5. Warning on Manage User Status Locally

Bitbucket LDAP documentation states **Manage User Status Locally** does not work in Bitbucket and should not be enabled. Do not rely on this setting to deactivate an active LDAP user; change status in the source directory and verify synchronization.

## 7. Directory Order and Multiple Directories

### 7.1. What Does Directory Order Affect?

Bitbucket searches users/groups in the order listed under **User Directories**:

- Higher-ordered directories are searched first.
- When modifying users/groups, the app writes only to the first directory where it has write permission.
- If multiple directories hold duplicate usernames/group names, ordering affects which identity is resolved and effective membership.

Example:

~~~text
Order 1: Internal Directory
Order 2: Corporate LDAP
Order 3: Contractor LDAP
~~~

If `an.nguyen` exists in both Internal and Corporate LDAP, directory ordering must be intentional. Never create duplicate usernames expecting Bitbucket to merge profiles cleanly.

### 7.2. Naming Rules

- Avoid duplicate usernames between internal and external directories.
- Avoid identical group names if memberships differ.
- Use source-indicating prefixes such as `ad-`, `crowd-`, `local-` when multiple sources exist.
- Document directory owners and sources of truth.
- Never rename a username for an employee with existing PRs, commits, access tokens, or audit records without assessing impact.

### 7.3. Aggregating vs. Non-Aggregating Membership

When multiple directories are connected, Bitbucket calculates group memberships in one of two ways:

| Mode | Meaning | Risks to verify |
| --- | --- | --- |
| **Aggregating membership** | Combines memberships across matching directories | Removing from a group may require removing across multiple directory records |
| **Non-aggregating membership** | Membership follows documented directory/identity precedence | User may still retain membership in another directory |

Current documentation notes aggregating membership is default in some newer installations; with Crowd multi-directory, the scheme can also be configured. Switching schemes affects authorization and adding/removing users from groups. **Never switch membership schemes in production without running a test matrix.**

### 7.4. Order and User Status

With multiple directories, Bitbucket may evaluate active/inactive status in the highest-priority directory where the user appears. If the same username appears in multiple places, an inactive record in a higher-priority directory can block login even if another record is active.

Solution:

1. Clean up duplicate usernames/groups before connecting multiple directories.
2. Define explicit directory priority.
3. Verify user status and memberships in each source.
4. Test login, global access, and project/repository authorization.
5. Document which directories are writable and which are read-only.

## 8. When to Use Jira Data Center as a User Directory?

Bitbucket Data Center can connect to **Atlassian Jira Data Center** to delegate user/group management and authentication. From Bitbucket's side, this connection is **read-only**: users/groups are managed on the Jira server and not edited inside Bitbucket.

**Do not use Jira Software Cloud to manage users/groups for Bitbucket Data Center** under this guide. Jira Cloud and Jira Data Center are distinct models.

### 8.1. When Appropriate

- The organization already runs Jira Data Center and wants shared users/groups.
- Directory scale and complexity are manageable.
- Jira admins and Bitbucket System Admins coordinate changes.
- Crowd is not needed to unify complex multi-directory topologies.

### 8.2. General Procedure

1. Jira administrator authorizes Bitbucket via Jira User Server/application connections per Jira docs.
2. Define an application name and credential between the two apps.
3. Restrict connectivity by the Bitbucket instance's IP/CIDR.
4. In Bitbucket, open **Administration → Accounts → User Directories → Add Directory → Atlassian Jira**.
5. Enter Jira URL and the application name/password created in Jira.
6. Test connection, save, and set directory order.
7. Create/define Bitbucket groups inside Jira.
8. Assign global Bitbucket permissions to appropriate groups.

### 8.3. The `bitbucket-users` Group

Atlassian notes you can use a group like `bitbucket-users` to control who may use Bitbucket. Users must belong to this group or be granted an equivalent Bitbucket global permission.

Example:

~~~text
Jira Data Center:
  bitbucket-users
    ├── commerce-developers
    ├── platform-engineers
    └── security-auditors

Bitbucket:
  bitbucket-users       → Global Bitbucket User
  commerce-developers   → Project COM / Write
  platform-engineers   → Project PLAT / Write
  security-auditors    → Project COM / Read
~~~

Group mapping is only a design; actual groups and grants must exist in the respective products. Do not confuse having a Jira account with having Bitbucket permissions.

**Note on the base group:** the example assumes role groups are members of `bitbucket-users` via supported nested groups, or each role group is also granted global Bitbucket User directly. If the directory does not support nested groups, grant global login access to each group needing login or manage membership via another verified method. Granting only Project Write to `commerce-developers` does not automatically let its members log in.

## 9. When to Use Atlassian Crowd?

**Crowd** is an identity/access management framework spanning multiple web applications and user directories. Bitbucket Data Center can connect to Crowd for user/group management, authentication, and authorization.

### 9.1. Crowd Fits When

- The organization runs multiple web applications needing one shared identity source.
- Multiple heterogeneous directories must be consolidated in Crowd.
- Centralized user/group administration is required.
- SSO is needed across Crowd-integrated applications.

### 9.2. Connecting Bitbucket to Crowd

General procedure:

1. In Crowd, create an application entry for Bitbucket.
2. Restrict allowed IP addresses/CIDRs.
3. Create a dedicated application name/password and protect the credential.
4. In Bitbucket, open **Administration → Accounts → User Directories → Add Directory → Atlassian Crowd**.
5. Enter Crowd server URL and application name/password.
6. Test connection and save.
7. Set directory order.
8. Map groups and grant global/project/repository permissions in Bitbucket.

Bitbucket treats Crowd directories as **Read Only**: edit users/groups/memberships in Crowd, not from Bitbucket.

### 9.3. Crowd SSO

Crowd can provide SSO across client applications. Bitbucket docs note:

- The Bitbucket directory must be configured for Crowd SSO.
- The Crowd application must permit **generating user tokens**.
- Shared domain/cookie scope across apps must be properly configured.
- `shared/bitbucket.properties` may require `plugin.auth-crowd.sso.enabled=true` per version guidance.

Example property:

~~~properties
# Applies only when using Crowd SSO on a supported version.
plugin.auth-crowd.sso.enabled=true
~~~

This is an instance-wide setting; changes require admin privileges, backups, and appropriate rolling maintenance. Do not add this property if using Crowd solely as a directory without Crowd SSO.

## 10. SAML SSO for Bitbucket Data Center

### 10.1. What Is SAML SSO?

**SAML 2.0** allows Bitbucket (Service Provider — SP) to redirect users to an IdP to authenticate. Once the user signs in and the IdP confirms identity, the IdP sends a SAML response/assertion back to Bitbucket.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Bitbucket Data Center
    participant I as Identity Provider
    participant D as User Directory
    U->>B: Open Bitbucket
    B->>I: Redirect to IdP via SAML
    I->>U: Password / MFA / Conditional Access
    U->>I: Complete authentication
    I-->>B: SAML Response / Assertion
    B->>B: Verify signature, issuer, audience, validity
    B->>D: Resolve username and user status
    D-->>B: User + group memberships
    B->>B: Evaluate global/project/repo permissions
    B-->>U: Issue session if valid and authorized
~~~

### 10.2. Versions and IdPs

**SSO for Atlassian Data Center** docs describe SAML for **Bitbucket Data Center 7.12 and later**. Atlassian Support notes versions **before 7.14** require installing the SSO app from Marketplace; from **7.14 onward** the feature is bundled with the product. On older versions or Server, features/SSO apps may differ; check release notes and app docs.

The SSO app supports IdPs implementing the **SAML 2.0 Web Browser SSO Profile** with HTTP POST binding. Atlassian lists tested IdPs including Microsoft Entra ID/Azure AD, ADFS, Okta, OneLogin, and PingIdentity; other IdPs can work if standards-compliant and compatibly configured.

### 10.3. SSO Handles Authentication Only

Atlassian explicitly states SSO for Data Center handles only **authentication**. Application access and authorization must still be configured in the user directory and/or Bitbucket.

Therefore:

- Successful SAML login does not automatically add the user to `bitbucket-users`.
- A SAML assertion does not automatically grant Project Write or Repository Admin.
- The user must already resolve in a directory before signing in, unless JIT provisioning is enabled and working properly.
- SAML group claims must not be treated as a replacement for LDAP/Crowd group sync unless a supported mapping mechanism exists.

## 11. Preparing SAML: Username, Certificate, and URLs

### 11.1. Choosing a Stable Username

Bitbucket must map the SAML identity to a known username in a user directory. Atlassian requires NameID/username mapping to correspond to the user's username in the application.

Example:

~~~text
LDAP username : an.nguyen
IdP NameID    : an.nguyen
Bitbucket user: an.nguyen
~~~

If the IdP sends email `an.nguyen@example.com` while Bitbucket's directory has username `an.nguyen`, SSO can fail because the user is not found. Never change username mappings to email without auditing all existing accounts and integrations.

### 11.2. SAML Parameters

| Parameter | Source | Role |
| --- | --- | --- |
| SSO Issuer / IdP Entity ID | IdP | Identifies the IdP trusted by Bitbucket |
| IdP SSO URL | IdP | URL to redirect browsers to the IdP |
| X.509 signing certificate | IdP | Verifies SAML response/assertion signatures |
| Username mapping / NameID | IdP and directory schema | Maps identity to Bitbucket username |
| Assertion Consumer Service (ACS) URL | Bitbucket | Endpoint receiving SAML responses |
| Audience URL / SP Entity ID | Bitbucket | Identifies the target SP of the assertion |
| Sign request certificate (if used) | Bitbucket | Lets the IdP verify requests signed by the SP |

**Never enter dummy values in production.** Copy URLs/certificates from the Authentication methods screen and real IdP metadata. Never paste private keys into docs, tickets, or chat.

### 11.3. Where to Configure

General path:

~~~text
Bitbucket Data Center
  → Administration
  → Accounts
  → Authentication methods
  → Add configuration
  → SAML single sign-on
  → enter issuer, SSO URL, X.509 certificate, username mapping
  → copy ACS URL and Audience URL from Bitbucket
  → configure IdP accordingly
  → Save configuration
~~~

Menu names may differ by version or SSO app. For Bitbucket, Atlassian docs specifically indicate **Administration → Accounts → Authentication methods**.

### 11.4. Security Conditions

- Use **HTTPS** for Bitbucket's base URL and IdP endpoints.
- Synchronize clocks across Bitbucket nodes and the IdP via NTP; SAML assertions are time-bounded.
- Verify certificate chains, expiry, and rotation schedules.
- Ensure assertions are signed as required by Bitbucket/SSO app.
- Restrict which users/groups can access the app at the IdP.
- Verify username mapping and case sensitivity.
- Verify exact ACS URL/Audience URL, including context path and reverse proxy.
- Never enable primary SSO for all users before verifying a tested fallback.

## 12. JIT Provisioning and Directory Synchronization

### 12.1. JIT Provisioning

Some SSO setups support **Create users on login to the application**. With JIT enabled, users can be created/updated automatically on first SSO login.

JIT reduces pre-provisioning steps, but:

- JIT does not automatically grant global Bitbucket User unless an accompanying workflow/config grants it.
- JIT does not automatically grant Project/Repository permissions.
- JIT does not replace LDAP/Crowd group synchronization.
- Bad username mappings can create unintended duplicate identities or break logins.
- Access eligibility must still be gated at the IdP.

### 12.2. SAML and LDAP Can Work Together

A common pattern:

~~~text
Active Directory:
  source of users and groups

Bitbucket:
  LDAP directory → synchronize users/groups
  Global permissions → grant bitbucket-users
  Project/repository permissions → map AD groups

IdP:
  SAML SSO → authenticate browser login
  MFA / Conditional Access → identity policy
~~~

LDAP provides identities and memberships; SAML handles browser authentication; Bitbucket permissions handle authorization. All three layers complement each other.

### 12.3. Do Not Confuse Group Claims with Group Sync

An IdP may include group attributes inside SAML assertions. However, do not assume Bitbucket automatically creates groups, persists memberships, or grants project permissions from those claims. Use an Atlassian-supported directory/group integration and verify actual users/groups in Bitbucket before applying policies.

## 13. SSO Fallback and Lockout Prevention

### 13.1. Risk

If SAML is primary authentication and the IdP/metadata/certificate is misconfigured, users may be redirected to a broken login endpoint and lose access to the internal login form. If every admin is locked out too, fixing configuration becomes difficult.

### 13.2. Fallback Plan

Before enabling SSO:

1. Maintain an emergency admin account with an owner and securely stored credentials.
2. Verify this account does not depend on the IdP being modified.
3. Configure **Authentication Fallback** per Atlassian docs for your exact version.
4. Test the fallback path in staging/sandbox.
5. Document who is authorized to toggle fallback and under what conditions.
6. After maintenance, disable fallback to restore intended SSO enforcement.
7. Log and audit every fallback use.

### 13.3. Authentication Fallback with SSO for Atlassian Data Center

Atlassian Support documents the fallback mechanism for the SSO app from version 7.12 onward. Configuration can be checked via REST endpoint:

~~~text
GET /rest/authconfig/1.0/sso
~~~

When authorized, an admin can send a **PATCH** to that endpoint enabling `enable-authentication-fallback` per instructions:

~~~json
{
  "enable-authentication-fallback": true
}
~~~

The documented fallback login path is:

~~~text
/login?auth_fallback
~~~

This is an **emergency admin procedure**, not an endpoint for regular users. You must:

- Verify the exact base URL/context path and version.
- Use a secure REST client/credential manager without leaving passwords in shell history or tickets.
- Enable only during maintenance windows.
- Check rolling restart/cache requirements if the KB notes them for that version.
- Disable fallback immediately once SSO is fixed.

Never edit the database directly with unsupported SQL to disable SSO. Use official REST/APIs and runbooks.

## 14. Web SSO Differs from Git, SSH, and REST APIs

Browser SAML SSO does not automatically generate Git SSH keys or HTTP access tokens. Users can log into the web UI cleanly while `git clone`, `git fetch`, `git push`, or REST API calls still fail if credentials/methods are invalid.

| Channel | Mechanism to verify |
| --- | --- |
| Browser login | SAML SSO / Crowd SSO / directory authentication |
| Git over SSH | SSH public key, user association, SSH access policy |
| Git over HTTPS | HTTP access token/password method supported by version and policy |
| REST API | HTTP access token, OAuth/plugin auth, or instance-supported method |
| CI service account | Bot identity, scoped token, permissions, expiry, and rotation |

If SAML is primary authentication and CAPTCHA is enabled, Atlassian warns HTTP Basic requests (e.g., REST or Git HTTPS) can lock out after repeated bad passwords. Always test Git/API authentication separately rather than assuming browser login covers everything.

## 15. User Groups and Bitbucket Permissions

### 15.1. Groups Do Not Grant Permissions on Their Own

A group is simply a set of users. Permissions take effect only when the group is assigned to:

1. **Global permissions:** grants login and instance admin privileges.
2. **Project permissions:** grants Read/Write/Create repository/Admin in a project.
3. **Repository permissions:** grants Read/Write/Admin for an individual repo.
4. **Branch permissions:** restricts operations on branches/tags after repo access is granted.

### 15.2. Group Mapping Template

| Directory group | Global permission | Project / Repository grant | Purpose |
| --- | --- | --- | --- |
| `bitbucket-users` | Bitbucket User | No automatic repo access | Eligible to log in |
| `bb-project-creators` | Project Creator | Per assigned projects | Create projects |
| `commerce-developers` | Bitbucket User via base group | Project COM / Write | Commerce development |
| `commerce-auditors` | Bitbucket User via base group | Project COM / Read | Auditing |
| `payment-maintainers` | Bitbucket User via base group | `payment-service` / Admin | Repo administration |
| `bb-app-admins` | Admin | Instance-wide admin rights | App administration |
| `bb-sysadmins` | System Admin | System rights | Infrastructure operations |

Group names are examples. Grants must be configured in Bitbucket Global permissions, Project permissions, or Repository permissions; **SAML login or LDAP group sync never creates these grants automatically**.

### 15.3. Global Bitbucket Access

Global **Bitbucket User** is required for a user to log in to Bitbucket. A user present in LDAP/Jira/Crowd lacking global access still cannot use the application.

Typically:

~~~text
Global permissions:
  Group: bitbucket-users
  Permission: Bitbucket User

Project permissions:
  Group: commerce-developers
  Project: COM
  Permission: Write

Repository permissions:
  Group: payment-maintainers
  Repository: payment-service
  Permission: Admin
~~~

### 15.4. Group Membership and Permission Inheritance

If `commerce-developers` holds Project Write in COM, members inherit that access on repositories in the project. If a user belongs to multiple groups, access may come from multiple sources. Therefore, audits must check:

- Direct user grants.
- Global-scope group grants.
- Project permissions.
- Repository-specific entries.
- Branch permissions/exemptions.
- Memberships via nested groups and duplicate-named directories.

Never grant Write on sensitive source code projects to an `all-employees` group.

## 16. License Counts and Global Access

Bitbucket Data Center counts users holding global **Bitbucket User** or higher toward licensed user seats. Users present in LDAP without global Bitbucket access do not necessarily consume license seats.

If directory sync imports thousands of directory users, **never grant Bitbucket User to the entire directory** if only 200 people need Bitbucket.

Procedure:

1. Create an app-specific `bitbucket-users` group in the source directory.
2. Add only employees genuinely needing Bitbucket.
3. Sync that group into Bitbucket.
4. Assign global Bitbucket User to that group.
5. Monitor user counts and license limits.
6. Check whether users obtain Bitbucket access via other groups or direct grants.

Atlassian's FAQ states that exceeding the license limit triggers warnings and after a grace period can block users from pushing commits until seat counts are brought within limits or the license is upgraded. Never wait until teams cannot push to check user counts.

## 17. Designing Role-Based Groups

### 17.1. Naming Conventions

Use names reflecting scope and purpose:

~~~text
bb-users
bb-global-admins
bb-project-creators
proj-com-developers
proj-com-auditors
repo-payment-maintainers
repo-payment-release
~~~

Avoid ambiguous group names like `admins`, `developers`, `users` that hide whether they apply at global, project, or repository scope.

### 17.2. One Group, One Clear Purpose

- `bb-users`: eligible to log in.
- `proj-com-developers`: Write in project COM.
- `proj-com-auditors`: Read in project COM.
- `repo-payment-maintainers`: Admin on `payment-service`.
- `bb-global-admins`: global Admin.

Do not merge developers, release operators, and admins into one group when responsibilities and privileges differ.

### 17.3. Directory Groups vs. Local Groups

If LDAP is read-only:

- Core groups must be created/managed in LDAP.
- Bitbucket can use **Read Only, with Local Groups** when internal supplemental groups are needed.
- Local groups should carry a `local-` prefix or clearly distinct naming.
- Never try editing LDAP groups in the Bitbucket UI.

### 17.4. Nested Groups

If AD group nesting is enabled:

~~~text
bitbucket-users
  ├── engineering
  │     ├── commerce-developers
  │     └── platform-developers
  └── security
        └── source-auditors
~~~

Verify actual nested group synchronization before relying on parent groups to convey global permissions. If child memberships fail to sync, users may lose login or project access.

## 18. Onboarding: New Employee Joining a Team

**Context:** `lan.tran` joins the Checkout team and needs read/write access to `checkout-api`.

### Procedure

1. HR/IT creates the account in AD/LDAP and sets status active.
2. Add user to `bitbucket-users` and `commerce-developers`.
3. Wait for Bitbucket directory sync or run approved manual sync.
4. Confirm user and group memberships appear in Bitbucket.
5. Verify `bitbucket-users` holds global Bitbucket User permission.
6. Verify `commerce-developers` holds Project COM / Write.
7. User logs in via SAML SSO.
8. User tests cloning the repository with SSH key or HTTP token per policy.
9. Create a feature branch and PR; verify branch restrictions/merge checks.
10. Reviewer confirms proper access and team owner marks onboarding complete.

### Acceptance Criteria

~~~text
Directory user active             : PASS
Directory group membership        : PASS
Bitbucket sync                    : PASS
Global Bitbucket User             : PASS
SAML browser login                : PASS
Project COM Write                 : PASS
Repository checkout-api access    : PASS
Protected main direct push        : DENIED
Feature branch push               : ALLOWED
PR workflow                       : PASS
~~~

## 19. Offboarding: Departures and Team Transfers

### 19.1. Do Not Just Delete Accounts

Offboarding must address simultaneously:

- Deactivate the user in the source directory.
- Remove the user from `bitbucket-users` or relevant groups.
- Sync changes into Bitbucket.
- Audit direct global/project/repository grants.
- Revoke personal SSH keys, HTTP access tokens, and personal credentials per policy.
- Reassign ownership of repositories, hooks, service integrations, or automation if needed.
- Review open pull requests, approvals, deployment duties, and access keys.
- Check audit logs and close the offboarding ticket.

### 19.2. Team Transfers Differ from Departures

If a user moves from Payments to Checkout:

1. Remove from `payment-developers`.
2. Add to `commerce-developers`.
3. Wait for group sync.
4. Verify effective permissions across both projects.
5. Check whether direct repo grants still leave Write/Admin in Payments.
6. Reassign reviewer/PR ownership and rotate credentials if needed.

If a user leaves the company, deactivate the account in the source directory and revoke all associated grants/tokens.

## 20. Security for Directory Integration and SSO

### 20.1. Directory Connection

- Use TLS/LDAPS with valid certificate chains.
- Bind account with least-privilege read access.
- Scope Base DN and LDAP filters.
- Never sync the entire directory if only a subset uses Bitbucket.
- Monitor sync intervals, nested groups, and directory order.
- Protect bind credentials in configuration and at the OS level.

### 20.2. SAML SSO

- Enforce HTTPS on both Bitbucket and the IdP.
- Verify issuer, audience, ACS URL, and username mapping.
- Require SAML signatures per supported security settings.
- Monitor certificate expiry and rotation.
- Synchronize clocks/NTP.
- Test login/logout/session behavior.
- Enforce MFA/Conditional Access at the IdP.
- Maintain admin fallback and a lockout recovery runbook.

### 20.3. Permissions

- Grant global Bitbucket User only to required groups.
- Never grant Global Admin/System Admin to regular developers.
- Use Project Write for dev teams; Repository Admin for appropriate owners.
- Protect `main` and `release/*` with branch restrictions.
- Enforce PR quality with merge checks and review policies.
- Audit group memberships periodically and upon organizational changes.

## 21. Pre-Production Testing for SSO/Directory Rollout

| Scenario | Expected outcome |
| --- | --- |
| Wrong LDAP host | Test connection fails cleanly without breaking existing directory |
| Expired/untrusted LDAP cert | TLS connection fails, warning investigated |
| Bind account lacks privileges | Sync or query fails; missing permissions identified |
| Overly broad Base DN | Sync/login latency climbs; narrow scope |
| User in LDAP without global access | Cannot log in to Bitbucket |
| User in `bitbucket-users` | Can log in when sync and global grant align |
| SAML NameID mismatches username | Login fails; fix mapping before rollout |
| SAML certificate mismatch | Assertion verification fails |
| IdP MFA incomplete | Login denied per policy |
| User has SSO yet no project permission | Login succeeds; repo access denied |
| Group membership changed | After sync, effective permissions update accurately |
| Nested group | Child user receives permissions when sync works |
| Duplicate username across directories | Precedence/identity collision detected |
| Directory order changed | No unintended identity or membership shift |
| Directory unavailable | Defined outage/recovery behavior confirmed |
| Broken primary SAML config | Admin uses fallback per runbook |
| Git SSH after SSO | SSH keys still authenticate per policy |
| Git HTTPS after SSO | Valid tokens/credentials work independent of browser cookies |
| License count exceeded | Alert fires before pushes are impacted |
| Offboarded user | Loses global/project/repo access and credentials revoked |

## 22. Lab 1: Designing LDAP Group Mapping

**Objective:** Design directory groups and map them to Bitbucket permissions.

### Context

Organization has:

~~~text
Active Directory
  bitbucket-users
  commerce-developers
  commerce-auditors
  payment-maintainers
~~~

Requirements:

- Members of `bitbucket-users` can log in.
- `commerce-developers` has Write in project COM.
- `commerce-auditors` has Read in project COM.
- `payment-maintainers` has Admin on repository `payment-service`.
- Never grant global Admin to any of these groups.

### Sample Solution

| Group | Directory | Bitbucket grant |
| --- | --- | --- |
| `bitbucket-users` | AD/LDAP | Global Bitbucket User |
| `commerce-developers` | AD/LDAP | Project COM / Write |
| `commerce-auditors` | AD/LDAP | Project COM / Read |
| `payment-maintainers` | AD/LDAP | Repository `payment-service` / Admin |

### Verification Steps

1. Sync users/groups from AD into Bitbucket.
2. Verify memberships for a test user.
3. Grant global permission to `bitbucket-users`.
4. Grant project/repository grants per table.
5. Verify a developer user can log in and push a feature branch.
6. Verify an auditor has read-only access.
7. Verify a maintainer holds Admin only on the intended repo.
8. Confirm direct and group grants do not over-privilege.

## 23. Lab 2: Simulating a SAML SSO Pilot

**Objective:** Define required SAML settings and verify username mapping.

### Preparation

- Bitbucket Data Center sandbox.
- Test IdP application.
- User `lab.dev` already present in Bitbucket user directory.
- Global Bitbucket User granted to the user.
- Backup admin and fallback runbook ready.

### Steps

1. Create SAML application in the IdP.
2. Retrieve IdP issuer, SSO URL, and X.509 signing certificate.
3. In Bitbucket, open **Administration → Accounts → Authentication methods**.
4. Create SAML configuration.
5. Enter issuer, SSO URL, certificate, and username mapping.
6. Copy ACS URL and Audience/Entity ID from Bitbucket into the IdP.
7. Ensure IdP NameID returns `lab.dev` matching the directory username.
8. Assign the test user to the SAML application in the IdP.
9. Verify HTTPS, clock sync, and signed assertions.
10. Test browser login and inspect logs on any failure.
11. Confirm project/repository permissions are still evaluated separately.
12. Test fallback per runbook and disable fallback afterward.

### Expected Outcome

~~~text
SAML response signature          : VALID
Issuer / Audience / ACS          : MATCH
NameID / Bitbucket username      : MATCH
User exists in directory         : YES
Global Bitbucket User            : YES
Browser SSO                      : SUCCESS
Project permission               : evaluated separately
Repository permission            : evaluated separately
Fallback path                    : tested by admin
~~~

## 24. Lab 3: LDAP + SAML + Permissions

**Objective:** Demonstrate all three layers working together properly.

~~~text
AD / LDAP:
  user = lab.dev
  group = bitbucket-users
  group = commerce-developers

Bitbucket directory:
  user/group sync enabled

SAML IdP:
  NameID = lab.dev
  MFA = required

Bitbucket permissions:
  bitbucket-users → Global Bitbucket User
  commerce-developers → Project COM / Write
  main → Prevent changes without a pull request
~~~

Verify:

1. Log in to web via SAML.
2. Inspect group membership in Bitbucket.
3. Confirm user receives Project COM / Write.
4. Push a feature branch.
5. Attempt direct push to `main` in sandbox; must be blocked if restriction is active.
6. Create a PR and check merge checks/review workflow.
7. Test an account outside `bitbucket-users`; login must be denied.
8. Remove user from group, wait for sync, confirm permissions revoke cleanly.

## 25. Troubleshooting: Directory, SSO, and Group Permission Issues

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| LDAP connection timeout | DNS, firewall, routing, or wrong port | Test from every Bitbucket node to LDAP host |
| LDAP invalid credentials | Wrong Bind DN/password or disabled account | Check bind account and read privileges |
| SSL handshake error | Certificate/CA/hostname mismatch | Update truststore and certificate chain |
| User missing after sync | Wrong user filter, Base DN, or schema | Check filter, DN, and attributes |
| Group not synced | Wrong group filter or membership schema | Check Group Object Filter and membership attributes |
| Nested group not working | Unsupported directory or incomplete full sync | Check nested groups setting and run full sync |
| User exists yet cannot log in | Missing global Bitbucket User | Grant global access to user/group |
| User logs in yet sees no repos | Missing project/repository permission | Check grants and group memberships |
| SAML reports user does not exist | NameID mismatches username or user missing from directory | Sync/provision user and fix username mapping |
| SAML invalid issuer | IdP issuer differs from Bitbucket config | Align issuer on both sides |
| SAML invalid audience | Wrong SP Entity ID/Audience URL | Copy exact Audience URL from Bitbucket |
| SAML invalid signature | Wrong/expired certificate or unsigned assertion | Update signing certificate and IdP signing policy |
| SAML request expired | Clock skew | Sync NTP on Bitbucket nodes and IdP |
| SSO login loop | Base URL, reverse proxy, domain/cookie, or IdP config | Check HTTPS/base URL/context path and logs |
| All admins locked out | Broken primary SAML config without fallback | Use `auth_fallback` per KB and repair config |
| Crowd SSO failing | User token generation disabled or domain mismatch | Check Crowd app options and SSO domains |
| Jira directory blocks group edits | Read-only connection | Edit groups in Jira Data Center |
| Group changes do not take effect | Sync interval/cache or membership scheme | Check directory sync and effective membership |
| Duplicate username across directories | Directory order and duplicate identities | Eliminate duplicates or adjust directory precedence |
| License exceeded | Too many users hold global access | Audit `bitbucket-users` group and global grants |
| Git HTTPS fails despite SAML web login | Wrong Git/API credential | Use supported auth method/token |
| SSH clone fails | SSH key unregistered or SSH access disabled | Check SSH key and instance SSH configuration |
| Offboarded user retains access | Direct grants, other groups, or incomplete sync | Audit all memberships/grants and revoke credentials |

### Diagnostic Order

~~~text
1. Identify Bitbucket version and SSO app type.
2. Check user directory order and connection status.
3. Confirm user exists in directory.
4. Verify username/NameID mapping.
5. Verify group membership post-synchronization.
6. Verify global Bitbucket User permission.
7. Verify project/repository/branch grants.
8. Verify SAML issuer, ACS, audience, certificate, signature, and clock.
9. Inspect Bitbucket logs and IdP sign-in logs.
10. If locked out, use approved fallback.
11. Test Git SSH/HTTPS/API independently of browser SSO.
12. Document root cause, affected users/groups, and recovery actions.
~~~

## 26. Self-Check Questions

1. **How does authentication differ from authorization?** Authentication verifies identity; authorization determines permitted operations.
2. **What can an external directory manage?** Authentication, authorization data, user profiles, and group memberships depending on connection model.
3. **What is the internal directory?** Bitbucket's built-in user/group store enabled out of the box on install.
4. **Does connecting LDAP automatically let users log in?** No; global Bitbucket access permission is required.
5. **How does LDAP full user/group management differ from delegated LDAP authentication?** One manages users/groups in LDAP; the other keeps users/groups in the internal directory and delegates only password checks.
6. **Can read-only external directories be edited inside Bitbucket?** No; changes must be made in the source directory.
7. **How is Read Only, with Local Groups helpful?** Allows adding local groups inside Bitbucket to include LDAP users.
8. **Why use LDAP filters?** To scope synced users/groups and reduce unnecessary data.
9. **What is the LDAP Base DN?** The root DN anchoring directory queries.
10. **When is LDAPS needed?** When encrypted LDAP transport is required and certificate trust is configured.
11. **What permissions does the bind account need?** Bind and read privileges for required user/group/membership attributes.
12. **What does directory order affect?** Lookup order for users/groups and the first writable directory.
13. **Should usernames be duplicated across directories?** Avoid it, as it causes precedence and membership errors.
14. **What are nested groups?** Groups that are members of other groups.
15. **Do nested groups grant Bitbucket permissions automatically?** No; they only supply memberships for grants to evaluate.
16. **Can Jira Cloud serve as a Bitbucket Data Center user directory under this guide?** No; documentation requires Jira Data Center.
17. **What does Crowd provide?** Identity management, authentication/authorization, and SSO across integrated applications.
18. **Which part does SAML SSO handle?** Authentication.
19. **Does a successful SAML login automatically grant Project Write?** No.
20. **What must NameID match?** The user's username in Bitbucket's application/user directory per mapping.
21. **Who provides the ACS URL?** Bitbucket as the Service Provider.
22. **What is the Audience/Entity ID for?** Identifies the intended SP for the assertion.
23. **What is the X.509 certificate used for?** Verifying SAML signatures.
24. **What is JIT provisioning?** Creating/updating users on SSO login when enabled.
25. **Does JIT automatically grant repository permissions?** No.
26. **Why is NTP needed?** SAML assertions are time-bounded and validate timestamps.
27. **What does authentication fallback solve?** Gives admins an internal login path when primary SAML fails.
28. **Why can Git SSH still fail after web SSO succeeds?** SSH keys/SSH access authenticate separately.
29. **Does Global Bitbucket User let someone read every repository?** No; project/repository permissions are still needed.
30. **During offboarding, what must be checked beyond the directory account?** Global access, group memberships, direct grants, tokens, SSH keys, and integrations.

## 27. Directory, SSO, and Group Permissions Deployment Checklist

**Identity Architecture**

- [ ] Confirmed exact Bitbucket Data Center version and SSO app version.
- [ ] Defined source of truth for users, groups, and memberships.
- [ ] Chose LDAP full management or delegated authentication.
- [ ] Decided whether Jira Data Center or Crowd is needed.
- [ ] Avoided treating Jira Cloud as a Jira directory for Bitbucket Data Center.
- [ ] Checked directory order and duplicate usernames/groups.
- [ ] Defined nested group support and membership aggregation scheme.

**LDAP / Crowd / Jira**

- [ ] Verified host, port, DNS, firewall, and network paths.
- [ ] Bind account has least-privilege read permissions.
- [ ] TLS/LDAPS certificates are trusted and valid.
- [ ] Base DN, user/group filters, and schema attributes verified.
- [ ] Directory sync succeeds with reasonable user/group counts.
- [ ] External read-only users/groups edited only at source directory.
- [ ] Global access granted via appropriate groups.
- [ ] License seat counts monitored.

**SAML SSO**

- [ ] IdP app created and assigned strictly to intended users/groups.
- [ ] Issuer, SSO URL, and X.509 certificate are accurate.
- [ ] ACS URL and Audience URL copied from Bitbucket.
- [ ] NameID mapping matches Bitbucket usernames.
- [ ] Users exist in directory or JIT is configured properly.
- [ ] HTTPS, NTP, signing certificates, and assertion signatures verified.
- [ ] MFA/Conditional Access configured at IdP.
- [ ] Browser SSO pilot succeeded.
- [ ] Authentication fallback tested and assigned an owner.
- [ ] Fallback turned off again post-maintenance.

**Group Permissions**

- [ ] `bitbucket-users` holds only users needing login.
- [ ] Global/project/repository permissions assigned via purpose-built groups.
- [ ] Group grants do not over-privilege.
- [ ] Project inheritance and repository-specific exceptions reviewed.
- [ ] Branch permissions and merge checks protect critical branches.
- [ ] Git SSH/HTTPS/API verified independently of browser SSO.

**Lifecycle and Auditing**

- [ ] Onboarding includes sync, global access, project grants, and Git credentials.
- [ ] Transfers include removing old permissions and granting new ones.
- [ ] Offboarding deactivates source account and revokes Bitbucket grants.
- [ ] SSH keys, HTTP tokens, access keys, and service credentials inventoried.
- [ ] Periodic review schedule exists for group memberships and global admins.
- [ ] Logs/audit evidence and exception owners documented.

## 28. Summary and References

To connect user directories, SSO, and group permissions in Bitbucket Data Center:

1. **Choose the source of truth** for users/groups and separate the four identity functions.
2. **Choose the proper LDAP model**: LDAP managing users/groups or delegated LDAP authentication.
3. **Configure external directories securely**: TLS, least-privilege bind accounts, Base DN, filters, schema, sync, and directory order.
4. **Use Crowd or Jira Data Center** when centralized management fits; remember external directories are read-only and require separate global Bitbucket access.
5. **Configure SAML SSO** with accurate username mapping, issuer, ACS, audience, certificates, HTTPS, and clock sync.
6. **Decouple SSO from authorization**: group memberships and Bitbucket global/project/repository/branch permissions still require explicit assignment.
7. **Maintain fallback and run pilots** to avoid locking out admins.
8. **Manage the full lifecycle** from onboarding to offboarding, including tokens/SSH keys and license counts.

### Official Atlassian References Reviewed

1. [External user directories — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/external-user-directories-1822591459.html) — four user management functions, LDAP/Jira/Crowd, multiple directories, and global access.
2. [Connect to an LDAP directory — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/connect-to-an-ldap-directory-1822591464.html) — LDAP sync, filters, authentication, server settings, schema, and read-only modes.
3. [Delegate authentication to an LDAP directory](https://confluence.atlassian.com/bitbucketserver/delegate-authentication-to-an-ldap-directory-776640402.html) — LDAP authentication while Bitbucket retains user/group management.
4. [Connect Bitbucket to Crowd — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/connect-bitbucket-to-crowd-1904481105.html) — Crowd application, directory order, read-only mode, nested groups, and SSO.
5. [Delegate user management to Jira — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/delegate-user-management-to-jira-776640400.html) — Jira Data Center directory, read-only mode, `bitbucket-users`, and group access.
6. [SAML single sign-on for Atlassian Data Center applications](https://confluence.atlassian.com/enterprise/saml-single-sign-on-for-atlassian-data-center-applications-857050705.html) — SAML 2.0, IdP, ACS, audience, NameID, JIT, and fallback guidance.
7. [How to enable auth_fallback functionality when using SSO in Bitbucket Data Center](https://support.atlassian.com/bitbucket-data-center/kb/how-to-enable-auth_fallback-functionality-when-using-sso-in-bitbucket-data-center/) — fallback URL, REST flag, and recovery procedure.
8. [How to configure SAML SSO for Bitbucket Data Center with Okta](https://support.atlassian.com/bitbucket-data-center/kb/how-to-configure-saml-sso-for-bitbucket-data-center-with-okta/) — IdP and Bitbucket configuration example.
9. [Bitbucket Data Center FAQ](https://confluence.atlassian.com/bitbucketserver/faq-776640880.html) — licensed users and impact when exceeding user limits.
10. [Bitbucket Data Center release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-and-server-release-notes-872139866.html) — version history; Bitbucket Data Center 11.0 released December 8, 2026.

*Version and operations note:* This lesson was compiled against Atlassian documentation reviewed as of **December 2026**. Some user directory pages currently display 10.4/10.5, whereas SSO docs are Enterprise latest and Jira directory has an 11.0 page. Menus, schemas, and options may differ across versions. Bitbucket Server has reached end of support; this lesson focuses on **Bitbucket Data Center**. Never place real bind passwords, SAML private keys, recovery credentials, or employee data into lab materials. Production changes to directory order, sync filters, SAML primary mode, global permissions, or group memberships require change approval, pilots, fallback plans, and recovery procedures.