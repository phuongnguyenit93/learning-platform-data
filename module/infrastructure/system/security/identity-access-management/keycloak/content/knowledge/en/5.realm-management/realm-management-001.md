# Role of the master Realm and Application Realms

Keycloak uses realms to organize identities, clients, and authentication policies. In this model, `master` serves a special role for platform administration, while realms created by the organization typically contain the identities and configurations of business applications. Distinguishing these two roles helps limit privileges, select the right issuer, and determine who can modify a login policy.

An application can authenticate successfully under many different configurations. However, how realms are partitioned should reflect trust boundaries and operational responsibilities, rather than simply reusing the first realm visible in the Admin Console.

## 1. What Does a Realm Manage?

A realm is a management space containing related objects and policies, including:

- Users, Keycloak-managed credentials, and identity links.
- OIDC or SAML clients.
- Roles, groups, and permission assignments.
- Authentication flows, MFA, required actions, and account policies.
- Session, token, and signing or verification component configurations as configured.
- Identity providers and federated user sources.

Objects exist within the context of a realm. A client named `employee-portal` in the `workforce` realm does not automatically become the same client with an identical name in the `customers` realm.

Similarly, a username is an attribute within an identity namespace. Two accounts with the same username in two different realms do not automatically share credentials, permissions, or sessions. If identities need to be linked across realms or with external sources, an intentional linking mechanism must be designed.

## 2. `master` Is the Realm for Platform Administration

`master` is created to support Keycloak administration. Accounts with appropriate permissions in this realm can perform platform-scope tasks, such as creating realms and managing authorized realms.

Not every user existing in `master` automatically has system-wide administrative privileges. Effective permissions still depend on assigned roles and administrative permissions. Nevertheless, this is a sensitive space because it is directly tied to the mechanism for administering multiple realms.

### 2.1. Tasks Within the Platform Scope

Examples of platform administration team responsibilities:

- Provisioning realms for teams or systems.
- Establishing and controlling appropriate administrative identities.
- Managing permissions that affect multiple realms.
- Maintaining common standards for deployment, protection, and operations.
- Handling incidents that require higher privileges than application-level administration.

Infrastructure operations such as configuring the database, proxy, or opening network ports also require tools and permissions outside Keycloak. Having Keycloak administrative permissions does not mean having host server administrative permissions, and vice versa.

### 2.2. Why Should `master` Stay Focused on Administration?

Using `master` to hold all business users and clients increases mixing between application operations and administrative functions. Testing flows, modifying roles, enabling registration, or changing account policies would happen right in the space serving platform administrative identities.

Creating dedicated realms for applications helps:

- Clearly define the issuer an application should trust.
- Bound where users and business policies are managed.
- Delegate realm administration responsibilities more cleanly.
- Test or change configurations within an intentional scope.
- Avoid granting platform privileges to users who only need to use an application.

This is a design and governance decision. It should not be framed as Keycloak being strictly incapable of creating clients or users in `master`; the issue is intended purpose and the consequences of mixing scopes.

## 3. Application Realms as Identity and Business Policy Scopes

An application realm can serve a single application or multiple applications sharing a user community and login policies.

For example, the `workforce` realm has these clients:

```text
employee-portal
expense-mobile
reporting-web
invoices-api
```

Applications in the same realm can participate in SSO according to their sessions and respective configurations. A user who has logged into one application can proceed to another without re-entering credentials, if policies and context allow.

SSO does not automatically grant every client permission to call every API. Each API still needs to validate audience, permissions, and resource scopes. A shared realm name defines part of the trust boundary; it does not replace access contracts between applications.

### 3.1. One Realm per Application Is Not Mandatory

If three applications share the same users and authentication policies, splitting them into three realms can increase identity linking and operational synchronization overhead.

Conversely, putting all objects into one realm solely for SSO may be inappropriate when user communities, policies, or administrative units need separation.

The question to answer is: who needs to share an identity and policy space, and who is permitted to administer that space?

## 4. Responsibility Model Between Platform and Applications

```mermaid
flowchart TB
    Platform[Platform Administration Team]
    Master[master Realm]
    Workforce[workforce Realm]
    Customers[customers Realm]
    WAdmin[Delegated Administrators of workforce]
    CAdmin[Delegated Administrators of customers]
    WApps[Internal Applications and APIs]
    CApps[Customer Portal and APIs]
    Platform -->|Authentication and appropriate admin permissions| Master
    Master -->|Manages per granted permissions| Workforce
    Master -->|Manages per granted permissions| Customers
    WAdmin -->|Administers within permitted scope| Workforce
    CAdmin -->|Administers within permitted scope| Customers
    Workforce -->|Tokens / SSO per configuration| WApps
    Customers -->|Tokens / SSO per configuration| CApps
```

The diagram shows two types of paths: administration and identity consumption. Users do not need to pass through `master` on every application login just because `master` exists on the same server.

| Organizational Role | Example Responsibilities | Scope That Should Be Granted |
| --- | --- | --- |
| Platform administration | Create realms, control multi-realm administration | Only necessary platform permissions |
| Business unit identity administration | Manage users or groups in assigned realm | Task-scoped realm administration permissions |
| Application development team | Configure clients for assigned system | Appropriate application configuration scope |
| Business administration | Approve records, manage content or orders | Business permissions within the application |
| Regular user | Use granted features | Access permissions to business resources |
| Automation tool | Execute a set of repetitive operations | Machine identity and task-scoped permissions |

One person may hold multiple organizational roles, but permissions still need to be separated. Using dedicated administrative identities can help reduce privilege exposure in day-to-day operations.

## 5. Three Commonly Confused Concepts

### 5.1. The Realm Being Administered Differs from the Realm That Authenticated the Administrator

In the Admin Console, an administrator can switch the selector to `workforce` after authenticating via `master`. This means the UI is managing `workforce` under granted permissions, not necessarily that the admin re-authenticated as a user belonging to `workforce`.

Conversely, local administrators can be designed within a realm with appropriate realm administration permissions. These accounts do not inherently gain access to administer every other realm.

When investigating an operation, determine:

```text
Who is the calling identity?
Which realm authenticated the identity?
What is the target realm of the operation?
Which permission authorizes that operation?
```

### 5.2. Application Admin Permissions Differ from Keycloak Admin Permissions

An application may define roles like `content-admin` or `order-admin`. These roles allow performing business operations within the application according to the application's policies.

They do not automatically become permissions to create users, change authentication flows, or administer clients in Keycloak. Conversely, a Keycloak administrative account can affect the identity system without necessarily being recognized by a business API as a business administrator.

Avoid naming or mapping schemes that mislead operators into thinking a generic role named `admin` carries the same meaning across every system.

### 5.3. Administrative Clients Differ from Business Clients

Keycloak has built-in clients and roles for administration. A business client created by a team should not accidentally be granted administrative permissions just because it needs user information.

For example, an invoices API needs to verify tokens and read issued claims. It does not need full Admin REST API permissions for that. If a task genuinely needs to create or update users, grant permissions to the identity performing that task within a clearly defined scope.

## 6. Realm Administration via Delegated Permissions

Keycloak provides realm-scoped administrative permissions; in many configurations, client roles under an administrative client such as `realm-management` are part of this model.

Familiar names such as `view-users`, `query-users`, `manage-users`, or `realm-admin` denote different scopes. Never assume `manage-users` is a narrow permission for a single data field, or that `realm-admin` is merely a UI login permission.

Before granting permissions:

1. List the actual operations the operator needs to perform.
2. Identify the resources and realms allowed to be affected.
3. Check which permissions in the running version cover those operations.
4. Check composite and inherited permissions.
5. Test both permitted operations and out-of-scope operations.

Some models require more fine-grained administrative mechanisms, depending on supported capabilities and version configuration. Do not look solely at role names and conclude that restrictions by user group, client, or attribute have been achieved.

### 6.1. Do Not Turn Default Roles into Privilege Escalation Paths

Default roles, composite roles, or groups can propagate permissions to more people than intended. If a default role contains administrative permissions, new users can receive privileges that the account creator did not intentionally choose.

Therefore, when auditing realm administration, inspect indirect assignment paths as well. Do not check only a single direct role-mapping page of one sample account.

### 6.2. Automation Must Also Be Scoped

A user synchronization tool can use a service identity or supported administrative mechanism. It should have its own credentials and only be permitted to perform necessary tasks in the target realm.

Sharing a platform administrator account across all automation creates a large blast radius if credentials are compromised. It also makes it difficult to determine which tool performed a change.

## 7. Admin URLs and Issuers Are Two Different Dimensions

Consider an Admin REST API request like:

```http
GET /admin/realms/workforce/users HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-access-token>
```

The path indicates that the target resource belongs to the `workforce` realm. It does not itself tell you which realm issued the caller's token.

An administrator from `master` may be permitted to manage the target realm under Keycloak's permission model. A local administrator in `workforce` may also have appropriate permissions for operations in that realm.

This does not mean business APIs should accept tokens from `master`. The Admin REST API is an administrative interface governed by Keycloak's trust and authorization model. An application's resource server must maintain its own issuer, audience, and permission policies.

For example, an employee API is configured to trust:

```text
https://identity.example.com/realms/workforce
```

The API should not accept a token from a different issuer simply because that token was issued on the same host. Platform administration permissions and business API access permissions must be explicitly designed rather than inferred from deployment co-location.

## 8. Choosing the Number of Realms by Trust Scope

Several questions help decide whether to share or separate realms:

- Do the applications share the same set of users?
- Is SSO required between them?
- Are MFA, account recovery, and session policies compatible?
- Does any unit need to independently administer its own identity policies?
- Is there a requirement to separate issuers, keys, IdP links, or client configurations?
- Can the operations team manage the projected number of realms?
- Does separation need to be logical only, or is infrastructure isolation also required?

| Model | When It May Fit | Costs to Consider |
| --- | --- | --- |
| One realm, multiple clients | Shared user community and policies, SSO needed | Managing permissions and tenant scopes within the same space |
| Multiple application or community realms | Need to separate issuers, policies, or administration | More configurations, integrations, and realm lifecycles |
| One realm per tenant | Tenants require some independent identity attributes | Provisioning, update, and observability costs scale with tenant count |
| Multiple Keycloak deployments | Stronger infrastructure or operational isolation needed | Higher operational, data, and identity-linking costs |

The table does not prescribe a single choice for all multi-tenant systems. An organization may combine models, provided boundaries and responsibilities are clearly documented.

## 9. Separating Realms Does Not Replace Infrastructure Isolation

Realms provide logical boundaries for identities and policies, but realms on the same deployment may still share:

```text
Processes and compute resources
Database or storage layer
Caching mechanisms and cluster networking
Proxies and load balancers
Backup, upgrade, and recovery procedures
Permissions of certain platform administrators
```

A traffic spike in one realm can impact other realms if shared resources are insufficient. Database restores or Keycloak upgrades can also affect multiple realms.

If a requirement states that "administrators of platform A must never be able to affect data of platform B", all infrastructure and administrative permissions must be evaluated. Simply creating two realms on the same deployment may not satisfy that requirement.

Similarly, do not use hard-to-guess realm names as a security control. Protocol endpoints generally need to be reachable and the issuer is published to trusting clients.

## 10. Partitioning Example for an Enterprise

An enterprise has three groups of needs:

1. Employees use the internal portal and business systems.
2. Customers use external service portals.
3. The platform team operates Keycloak and provisions identity spaces.

A possible design includes:

```text
master
    Identities and permissions for platform administration

workforce
    Employee users or federated workforce sources
    Clients employee-portal, expense-mobile, invoices-api
    Internal login policies and corresponding MFA

customers
    Customer identities or appropriate IdP links
    Clients customer-web, customer-mobile, service-api
    Customer-facing registration and account recovery policies
```

Accompanying decisions:

- Customer administrators only have assigned permissions in `customers`.
- The employee administration team does not automatically have permission to alter customer policies.
- The platform team retains necessary provisioning and recovery permissions.
- Internal APIs trust the `workforce` issuer; customer APIs trust the `customers` issuer per contract.
- A person holding both account types is handled by an explicit linking policy, rather than automatically merging accounts by email.

If SSO or linking between the two communities is needed, that is an additional design element. There is no automatic SSO simply because realms were created by the same `master`.

## 11. Verifiable Realm Administration Procedure

When provisioning a new application realm:

1. Identify the owner and purpose of the realm.
2. Choose a stable name because the name affects URLs and the issuer.
3. Create the realm using an account with appropriate permissions.
4. Verify discovery and published endpoints.
5. Create identities, clients, and policies in the right realm.
6. Grant administrative permissions according to responsibilities, checking indirect permissions as well.
7. Verify that out-of-scope operations are denied.
8. Document change, backup, and realm decommissioning procedures.

Before performing a sensitive operation in the Admin Console, check the currently selected realm. When calling the Admin REST API, verify the realm in the path and the permission scope of the credentials being used.

For changes affecting administrative authentication, have an organization-approved recovery plan. A misconfigured flow can prevent administrators from completing login even while the Keycloak process remains healthy.

## 12. Common Misconceptions to Avoid

**"Every application should use `master` because it is the default realm."** The pre-created realm is not the default choice for business identities.

**"Having a user in `master` means having full permissions."** Permissions still depend on authorization, though administration-related identities and credentials still need protection commensurate with their actual scope.

**"Selecting another realm in the UI switches to another account."** The selector sets the management context; the authenticated administrative identity may remain unchanged.

**"A role named `admin` means the same thing everywhere."** Application roles and Keycloak administrative permissions have their own enforcement models.

**"Separate realms have separate databases and compute capacity."** Logical isolation does not automatically provide physical or resource isolation.

**"Tokens from any realm on the same host are trustworthy."** Resource servers must validate the exact issuer and their own constraints.

**"Every application must have its own realm."** Scope should be chosen based on identities, policies, and responsibilities, while considering SSO needs.

## 13. Self-Check Questions

- Who can create realms and with what permissions?
- Which team administers identities in each application realm?
- Are platform administrative accounts used in regular application operations?
- Which clients are granted administrative permissions and why?
- Which issuer do business APIs trust, and could they accept unintended issuers?
- Through which composite roles or groups could permissions be inherited?
- Which realms share infrastructure and would be jointly impacted by a restore?
- When retiring an application, who is responsible for revoking related clients, credentials, and permissions?

Answering these questions helps keep `master` in its platform administration role and application realms in their role of providing business identities. Permission assignment, SSO integration, and multi-realm operations can then rely on a clear responsibility model instead of configurations accreted without defined scope.