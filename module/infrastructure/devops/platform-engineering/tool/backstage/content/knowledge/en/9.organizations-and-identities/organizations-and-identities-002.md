# Declaring Members, Parent Groups, and Organizational Structure

## Learning Objectives

After completing this lesson in the **Organizations and Identities** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Model employees, teams, parent groups, and child groups using **User** and **Group** entities in the Software Catalog.
2. Properly declare **spec.profile**, **spec.memberOf**, **spec.members**, **spec.parent**, and **spec.children**.
3. Read **memberOf**, **hasMember**, **childOf**, and **parentOf** relations, and distinguish direct membership from inherited membership.
4. Choose a suitable organization synchronization source such as GitHub, GitLab, Microsoft Entra ID, or LDAP.
5. Connect identities from a login provider to Backstage User entities using a sign-in resolver.
6. Handle group, membership, namespace, and ownership discrepancies without turning Catalog metadata into a runtime authorization mechanism.

## 1. Why Does a Portal Need an Organizational Model?

A developer portal is only useful when developers know who is responsible for which service, find the right support contacts, and understand how groups relate to each other. For example, the **payment-api** Component may belong to the **payments** Group; this Group is a child of the **engineering** unit; and a user may participate in both the **payments** team and the **oncall** rotation group.

If the Catalog only contains Components and Resources without Users/Groups, **spec.owner** will point to a nonexistent group or lack profiles for users to navigate to. Identity management also becomes difficult: when users log in via SSO, Backstage needs to map the external identity to a consistent user identifier across the Backstage ecosystem.

Backstage models organizational data using two main kinds:

- **User:** a person, such as an employee, contractor, or collaborator.
- **Group:** an organizational group, such as a development team, department, business unit, or community group.

These entities belong to the Software Catalog and can be declared manually or synced from an organizational data source. They help establish membership relations, group structures, and ownership so Catalog pages can display organizational context.

### 1.1. Three Layers to Distinguish

| Layer | Question | Example |
| --- | --- | --- |
| Organization source | Who are the employees, what groups exist, and who belongs to which group? | Microsoft Entra ID, LDAP, GitHub Organization, GitLab |
| Catalog User/Group | Which entities does Backstage use to represent people and groups? | user:default/mai, group:default/payments |
| Login identity | Which User is the logged-in person mapped to, and what ownership references do they have? | OIDC/GitHub Auth + sign-in resolver |

The organizational data source and authentication provider can be two different systems. For example, a company may use Microsoft Entra ID for login while using GitHub Organization as the source for teams; Backstage needs clear mapping rules so both sources resolve to the right User and Group.

**An org data provider is not an auth provider.** The provider imports Users/Groups into the Catalog; the auth provider verifies login sessions. The sign-in resolver connects the two concepts by mapping an external identity to a Backstage identity.

## 2. Group and User Structure

Both entities use **apiVersion: backstage.io/v1alpha1**, the corresponding **kind**, and common **metadata** fields. The **spec** field depends on the kind.

### 2.1. Group: Modeling a Group

A Group describes a team, unit, or collection of people. Key fields:

| Field | Required? | Meaning |
| --- | --- | --- |
| spec.type | Yes | Group classification, e.g., team, business-unit, product-area, root |
| spec.profile | No | Display information such as displayName, email, picture |
| spec.parent | No | Direct parent group; a Group can have at most one parent |
| spec.children | Yes | List of direct child groups; can be [] |
| spec.members | No | List of Users who are direct members of the group |

spec.children must always be present in a Group descriptor, even when the group has no child groups yet. spec.parent can be omitted if this is a root group in the tree; the Catalog supports multiple independent organizational trees.

Example Engineering Group:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  namespace: default
  name: engineering
  description: Engineering division
spec:
  type: business-unit
  profile:
    displayName: Engineering
    email: engineering@example.com
  children:
    - group:default/platform
    - group:default/payments
  members: []
~~~

Example Payments child Group:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  namespace: default
  name: payments
  description: Payments service development team
spec:
  type: team
  profile:
    displayName: Payments Team
    email: payments@example.com
  parent: group:default/engineering
  children: []
  members:
    - user:default/mai
    - user:default/an
~~~

spec.type is a taxonomy defined by the organization; Backstage does not enforce a fixed list of values for every organization. You can standardize on business-unit, team, product-area, and root, and then apply the same classification consistently across the Catalog.

### 2.2. User: Modeling a User

A User represents a person. The profile is strictly for display and contact purposes; displayName, email, and picture are all optional.

The key membership field is **spec.memberOf**:

- It lists Groups of which the User is a direct member.
- This field is required, though it can be an empty list [].
- Each element is an entity reference to a Group.
- Order in the list is not guaranteed.

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  namespace: default
  name: mai
  annotations:
    github.com/user-id: '12345678'
spec:
  profile:
    displayName: Mai Nguyen
    email: mai@example.com
  memberOf:
    - group:default/payments
    - group:default/oncall
~~~

The github.com/user-id annotation is an example of a GitHub identifier used by the corresponding resolver; it is not a required field for every User and is only meaningful if the integration/auth configuration uses it.

If a User does not belong to any group yet, still declare:

~~~yaml
spec:
  profile:
    displayName: An Tran
  memberOf: []
~~~

Do not omit memberOf from a User descriptor because it is a required field in the Backstage descriptor format.

### 2.3. Comparing Group and User

| Attribute | Group | User |
| --- | --- | --- |
| Represents | Team, department, unit, community group | A person |
| spec.type | Required | Not present in default User schema |
| spec.profile | Optional | Optional |
| Membership | spec.members optional | spec.memberOf required |
| Parent/child structure | spec.parent optional, spec.children required | No parent/children |
| Generated relations | hasMember, childOf, parentOf | memberOf |

Entity references still distinguish kind, namespace, and name. group:default/payments and user:default/payments are two different entities even though the name part is identical.

## 3. Parent Groups, Child Groups, and Membership Relations

Organizational structure in the Catalog has two independent relationship types:

1. **Group hierarchy relations:** a Group can have a parent or children.
2. **Membership relations:** a User belongs directly to one or more Groups.

Do not equate parent groups with membership rights. A child group may belong to a department, but that does not automatically mean every User in the child group is treated as a direct member of the parent group in all calculations.

### 3.1. Hierarchy Relations

Fields that generate relations:

| Source Field | Generated Relation | Target |
| --- | --- | --- |
| Group spec.parent | childOf | Direct parent Group |
| Group spec.children | parentOf | Direct child Groups |

Example:

~~~mermaid
flowchart TD
    ENG["Group: engineering"]
    PLAT["Group: platform"]
    PAY["Group: payments"]
    ONCALL["Group: oncall"]

    ENG -->|"parentOf"| PLAT
    ENG -->|"parentOf"| PAY
    PAY -->|"parentOf"| ONCALL
~~~

In the diagram, engineering has two direct child groups; oncall can be a child group of payments. A Group can have at most one parent, but can have multiple children. If a group needs to appear in multiple organizational units, identify which is the official parent; other cross-cutting ties can be modeled via membership or appropriate custom relations rather than declaring multiple spec.parent values.

### 3.2. Membership Relations

Fields that generate relations:

| Source Field | Generated Relation | Target |
| --- | --- | --- |
| User spec.memberOf | memberOf | Direct Group |
| Group spec.members | hasMember | Direct User |

Both directions represent the same relationship. For example, User Mai is a member of Payments:

~~~mermaid
flowchart LR
    U["User: mai"] -->|"memberOf"| G["Group: payments"]
    G -->|"hasMember"| U
~~~

Membership can be declared from the User side with spec.memberOf or from the Group side with spec.members. If descriptors are managed manually on both sides, keep both lists consistent. With providers, let the provider generate fields and relations according to the org source rather than manually editing provider-managed entities.

### 3.3. Direct Membership vs. Inherited Membership

Suppose:

- Mai is a direct member of Group payments.
- Group payments is a child of Group engineering.

The Catalog describes two separate facts:

- Mai memberOf payments.
- payments childOf engineering.

User.spec.memberOf is a list of direct groups, not a list of transitive memberships. Do not manually add engineering to Mai's memberOf just because payments is a child of Engineering, unless organizational policy or the provider intentionally puts inherited memberships into the data.

This matters for the sign-in resolver: standard ownership logic relies on the User's direct memberOf relations. If you want tokens to include parent groups, the resolver/provider must compute that explicitly; do not assume the Catalog automatically infers all inherited memberships from the Group tree.

Some sources have their own inheritance semantics. For example, the GitLab Org provider offers INHERITED, DESCENDANTS, and SHARED_FROM_GROUPS options; these are specific to the GitLab provider, not universal properties of every Group in the Catalog.

## 4. Modeling a Complete Organization

Suppose a company has the following structure:

~~~mermaid
flowchart TD
    ROOT["Group: engineering"]
    PLATFORM["Group: platform"]
    PAYMENTS["Group: payments"]
    ONCALL["Group: oncall"]
    MAI["User: mai"]
    AN["User: an"]
    LINH["User: linh"]

    ROOT -->|"parentOf"| PLATFORM
    ROOT -->|"parentOf"| PAYMENTS
    PAYMENTS -->|"parentOf"| ONCALL
    MAI -->|"memberOf"| PAYMENTS
    AN -->|"memberOf"| PAYMENTS
    LINH -->|"memberOf"| PLATFORM
    LINH -->|"memberOf"| ONCALL
~~~

The corresponding descriptor set can consist of multiple YAML documents in a single file:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: engineering
spec:
  type: business-unit
  profile:
    displayName: Engineering
  children:
    - group:default/platform
    - group:default/payments
---
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform
spec:
  type: team
  parent: group:default/engineering
  children: []
  members:
    - user:default/linh
---
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
spec:
  type: team
  parent: group:default/engineering
  children:
    - group:default/oncall
  members:
    - user:default/mai
    - user:default/an
---
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: oncall
spec:
  type: team
  parent: group:default/payments
  children: []
  members:
    - user:default/an
    - user:default/linh
---
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: mai
spec:
  profile:
    displayName: Mai Nguyen
  memberOf:
    - group:default/payments
---
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: an
spec:
  profile:
    displayName: An Tran
  memberOf:
    - group:default/payments
    - group:default/oncall
---
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: linh
spec:
  profile:
    displayName: Linh Pham
  memberOf:
    - group:default/platform
    - group:default/oncall
~~~

This is a simple example using the default namespace. In large organizations with multiple sources or units that might share group names, use clear namespace conventions and full entity references.

### 4.1. A Group Is Not a Domain or System

Backstage also includes Domain and System kinds in the software model:

- **Group** describes organizational structure and members.
- **Domain** describes a bounded context or business area of software.
- **System** describes a collection of related Components and Resources.
- **Component** describes a service, website, library, or software unit.

A Group can own a Domain/System/Component via spec.owner, but a Group does not replace a Domain or System. For example, payments is the responsible team, while commerce is the System containing payment-api and its database.

### 4.2. Ownership and Membership Are Different Relations

- memberOf indicates that a user is a member of a Group.
- ownedBy indicates that a software entity has a responsible owner.
- ownerOf is the inverse relation of ownedBy.

For example, payment-api may be ownedBy Group payments. When Mai logs in with an ownership reference to group:default/payments, Backstage can determine that Mai has an ownership connection to that Component. This supports UI display and plugins that use ownership claims.

**Ownership in the Catalog is not RBAC for external systems.** It does not automatically grant permissions to deploy to Kubernetes, access cloud accounts, read private repositories, or run pipelines. Those permissions must be enforced by IAM, Git providers, CI/CD, Kubernetes, and each system's own policies.

## 5. Declaring Users and Groups Manually

For small organizations or initial trials, organizational data can be declared in a file, such as org.yaml, and registered as a Catalog location.

~~~yaml
catalog:
  locations:
    - type: file
      target: ../../org.yaml
      rules:
        - allow: [User, Group]
~~~

The target path depends on where the config file is located and how the application is packaged. If using a Git URL, ensure the backend has read access to the repository and the URL points to the right branch/file.

Advantages of manual declaration:

- Easy to review via pull requests.
- Change history is stored in Git.
- Suitable when the organization is small and structure changes infrequently.
- Consistent metadata rules can be enforced.

Limitations:

- Membership must be updated whenever personnel change.
- Easily diverges from HR/IdP/SCM if multiple data sources exist.
- Impractical when there are thousands of Users or Groups.
- Requires a clear offboarding process.

When using a manual org file, define who is responsible for updates and the SLA after personnel changes. Do not let a static file become an outdated copy of the company directory.

## 6. Syncing Users and Groups from a GitHub Organization

The GitHub Org provider imports Users and Groups directly from a GitHub Organization or GitHub Enterprise. It can create a Group tree matching Organizations/Teams and generate memberships based on GitHub member data.

### 6.1. Installing the Backend Module

The provider is not installed by default. Install the package:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github-org
~~~

Register the module in the modern backend system:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github-org'));

// Other application plugins and modules...
backend.start();
~~~

### 6.2. Configuring the Provider

Example syncing the acme Organization:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}

catalog:
  providers:
    githubOrg:
      - id: corporate-github
        githubUrl: https://github.com
        orgs:
          - acme
        schedule:
          initialDelay: { seconds: 30 }
          frequency: { hours: 1 }
          timeout: { minutes: 50 }
~~~

Key points to note:

- id is a stable provider ID. Do not change it arbitrarily because entities are tied to this provider; changing it can cause orphans or conflicts.
- githubUrl must match the host in the GitHub integration.
- orgs limits which Organizations are synchronized.
- schedule sets the refresh cadence.
- pageSizes can be tuned for teams, team members, and organization members if encountering GraphQL query limits.

If configuring a single Organization, created Groups typically use the default namespace; if importing multiple Organizations, namespaces may be set to the Organization name to avoid entity reference collisions. Check namespace behavior before linking spec.owner from Components.

### 6.3. Webhooks and Transformers

The GitHub Org provider supports event topics related to installation, membership, organization, and team. You can install the GitHub Events module to translate webhooks into events for the provider. Webhooks need to deliver organization, team, and membership events; scheduled runs remain useful for periodic reconciliation.

If you want to customize how Users/Teams are mapped, the provider supports custom transformers. For example, you can add a verified corporate email to the User profile or skip certain technical accounts. Transformers must preserve the User/Group schema and agreed-upon naming rules.

### 6.4. The GitHub Org Provider Does Not Sign Users In

The provider only imports Users/Groups. To use GitHub for login, you must install and configure the GitHub auth provider separately, then set up a sign-in resolver to map the GitHub identity to a User entity.

Do not treat a person's presence in a GitHub Organization as proof that they are permitted to log in to Backstage. The auth provider and resolver must still enforce access policies for authorized users.

## 7. Syncing Structure from GitLab

The GitLab Org provider imports Users and Groups from GitLab, including groups/subgroups and memberships. Two packages must be installed:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-gitlab @backstage/plugin-catalog-backend-module-gitlab-org
~~~

Register the module:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend-module-gitlab-org'));
~~~

Example GitLab SaaS configuration:

~~~yaml
integrations:
  gitlab:
    - host: gitlab.com
      token: ${GITLAB_TOKEN}

catalog:
  providers:
    gitlab:
      engineeringOrg:
        host: gitlab.com
        orgEnabled: true
        group: acme/engineering
        relations:
          - INHERITED
          - DESCENDANTS
          - SHARED_FROM_GROUPS
        restrictUsersToGroup: true
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 3 }
~~~

The token needs the read_api scope; fetched Users/Groups are those visible to the token's account. With GitLab.com, when orgEnabled: true, you must specify group to restrict ingestion to that group and its subgroups. The group value must not end with a trailing /.

Membership options:

| Option | Meaning |
| --- | --- |
| No relations configured | Direct members of a GitLab group are placed into the corresponding Group |
| INHERITED | Members of a parent group are counted as members of subgroups |
| DESCENDANTS | Members of a subgroup are counted as members of the parent group |
| SHARED_FROM_GROUPS | Members of invited/shared groups are included in the inviting group |

This is how the GitLab provider models GitLab's membership semantics. Only enable options that the organization actually wants reflected in Backstage; inherited memberships can broaden ownership references.

With self-managed GitLab, the default User scope can span the entire instance. Use restrictUsersToGroup: true or appropriate filters if you only want to import users within the managed organization's scope.

## 8. Syncing from Microsoft Entra ID

Microsoft Entra ID (formerly Azure Active Directory) can provide Users and Groups via the Microsoft Graph API.

### 8.1. Module Installation and Configuration

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-msgraph
~~~

~~~ts
backend.add(import('@backstage/plugin-catalog-backend-module-msgraph'));
~~~

Example configuration:

~~~yaml
catalog:
  providers:
    microsoftGraphOrg:
      default:
        tenantId: ${AZURE_TENANT_ID}
        user:
          filter: userType eq 'member'
        group:
          filter: >
            securityEnabled eq false
            and mailEnabled eq true
            and groupTypes/any(c:c+eq+'Unified')
        schedule:
          frequency: PT1H
          timeout: PT50M
~~~

The Group filter in this example only selects groups matching the specified Microsoft Graph conditions; it does not cover every Group type in a tenant. Adjust user.filter, group.filter, search, or membership parameters to match the types of groups the organization wants to synchronize.

### 8.2. Microsoft Graph Authentication

When running in an Azure service that supports Managed Identity, you can use the identity assigned to the workload. If using an App Registration, the provider needs Microsoft Graph Application permissions such as:

- GroupMember.Read.All
- User.Read.All

These permissions generally require admin consent. Provide the Client Secret or certificate via environment variables/secret manager; do not commit credentials to app-config.yaml.

### 8.3. Large Tenants

The standard provider loads larger datasets into memory. For very large tenants, there is an incremental ingestion module that processes page by page and persists a cursor to resume after pod restarts. However, the incremental provider does not support certain membership/subgroup options such as userGroupMember* and groupIncludeSubGroups; you must weigh memory usage against relationship modeling capabilities.

Do not start by importing the entire tenant. Test with narrow filters, inspect the number of Users/Groups and relations created, and then expand.

## 9. Syncing from LDAP or Active Directory

The LDAP Org provider can read data from an OpenLDAP-compatible server, Active Directory, or FreeIPA. It supports mapping LDAP attributes into User/Group entities.

Install the module:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-ldap
~~~

Basic configuration:

~~~yaml
catalog:
  providers:
    ldapOrg:
      default:
        target: ldaps://directory.example.com
        bind:
          dn: uid=backstage-reader,ou=service-accounts,dc=example,dc=com
          secret: ${LDAP_SECRET}
        users:
          - dn: ou=people,dc=example,dc=com
            options:
              scope: sub
              filter: (uid=*)
            map:
              rdn: uid
              name: uid
              displayName: cn
              email: mail
              memberOf: memberOf
        groups:
          - dn: ou=groups,dc=example,dc=com
            options:
              scope: sub
              filter: (objectClass=groupOfNames)
        schedule:
          frequency: PT1H
          timeout: PT15M
~~~

Parts to customize according to the actual directory:

- target: LDAP/LDAPS URL.
- bind: reader account and secret used for authentication.
- users.dn, groups.dn: directory trees to read.
- options.filter: filter entries to import, e.g., excluding disabled accounts or unrelated groups.
- map: map LDAP attributes to entity metadata/profile/membership.
- schedule: sync interval.

LDAP attribute names vary by vendor/schema. For instance, memberOf, member, uid, cn, and mail may differ between Active Directory and OpenLDAP. Check actual attributes in the directory before finalizing mappings. When reading Users and Groups from the same provider block, the provider can detect membership based on memberOf. If the directory uses the member attribute to represent nested groups, map it to parent/children according to the Group schema; do not confuse a list of User DNs with child Groups.

Use LDAPS or appropriate TLS, verify the directory certificate, and limit the bind account to necessary read permissions. Avoid disabling certificate verification in production merely to bypass connection errors.

## 10. Choosing an Organization Source and Avoiding Duplicate Sync

| Source | Best When | Considerations |
| --- | --- | --- |
| GitHub Organization | Engineering groups and teams are managed in GitHub | Provider imports Users/Groups, does not provide auth; API permissions and verified emails must be checked |
| GitLab | Group, subgroup, and membership structure is managed in GitLab | Has inheritance/invited group semantics; requires read_api and group scoping |
| Microsoft Entra ID | Employee directory, Microsoft 365/security groups | Microsoft Graph permissions, filters, and tenant scale |
| LDAP/Active Directory | Enterprise directory is the authoritative source | DN, LDAP schema, memberOf/member mapping, and TLS |
| Custom Entity Provider | Internal HR/CMDB source or multiple sources need merging | Must define mapping, identity, ownership, and lifecycle yourself |

An organization may use multiple providers, but must clearly define the **authoritative source for each type of data**. For example:

- Entra is the source of truth for Users and corporate emails.
- GitHub is the source of truth for engineering teams and repository memberships.
- The HR system is the source of truth for employment status and termination dates.
- Backstage descriptors in Git are the source of truth for Component owners.

If multiple providers emit the same entity reference, the Catalog may encounter conflicts or data may be overwritten/deleted depending on lifecycle rules. Use intentional namespaces/provider IDs and transformers to normalize data, and avoid having two providers manage the same User/Group identity without explicit merging rules.

## 11. Mapping Login Identities to User Entities

Login and organizational data are two separate flows:

~~~mermaid
flowchart TD
    IDP["Identity Provider<br/>GitHub / Entra / Okta / OIDC"]
    IDP --> AUTH["Backstage Auth Provider<br/>Verify logged-in user"]
    AUTH --> RES["Sign-in Resolver<br/>Map external identity"]
    RES --> USER["Backstage User Entity Ref<br/>user:default/mai"]
    ORG["Org Entity Provider<br/>Sync Users and Groups"] --> CAT["Software Catalog"]
    USER --> TOKEN["Backstage Identity Token<br/>user ref + ownership refs"]
    CAT --> RES
    TOKEN --> PLUGINS["Backstage plugins"]
~~~

### 11.1. What Does a Backstage Identity Contain?

A Backstage identity has two key components:

- **User entity reference:** unique identifier of the signed-in user, e.g., user:default/mai.
- **Ownership references:** set of entity references the user is considered to own, typically including the User itself and its Group memberships.

The Backstage token carries identity information. In the legacy token model, the user ref sits in the sub claim and ownership refs in the ent claim; in the new backend, ownership information is provided via the auth backend's user info API. When integrating, always use full entity references rather than relying on short names like mai or user:mai.

### 11.2. What Does a Sign-In Resolver Do?

A resolver maps information from an external auth provider to a Backstage User. For instance, GitHub returns a user ID, while the Catalog has a User entity containing the github.com/user-id annotation. The userIdMatchingUserEntityAnnotation resolver can locate the matching entity.

Example GitHub sign-in configuration:

~~~yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

The corresponding User entity has the annotation:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: mai
  annotations:
    github.com/user-id: '12345678'
spec:
  profile:
    displayName: Mai Nguyen
  memberOf:
    - group:default/payments
~~~

The GitHub Org provider can import Users/Groups; the GitHub Auth provider verifies login; the resolver finds the User based on the annotation. The three steps serve different purposes and must all be properly configured.

### 11.3. Email Resolvers and Domain Restrictions

Some resolvers can match the profile email against spec.profile.email or use the email local part as the User name. When using email, ensure:

- The email provided by the auth provider is verified or issued by a trusted source.
- Domains are restricted using allowedDomains if supported by the resolver.
- Emails are not changed or reused in a way that lets someone take over an old identity.
- User names do not collide when multiple domains share the same local part.

Email matching should only be used when the email source is authoritative and login policies are clear. When durable identification is required, prefer an external immutable ID or a custom resolver checking a trusted identity source.

### 11.4. Caution with Multiple Resolvers

An auth provider should only have one sign-in resolver unless the organization intentionally allows multiple login methods. If the same person can sign in via multiple providers, all providers must map them to the same Backstage identity. Otherwise, one person could appear under two User refs and receive different ownership claims.

Do not use guest auth in production. The Guest provider is helpful for local development, but it makes everyone share a single identity, which is unsuitable for an enterprise portal.

## 12. Membership and Ownership References

When a resolver uses ctx.signInWithCatalogUser, Backstage can look up the User entity and compute ownership references from the User and its direct memberOf relations to Groups.

For example, User Mai has:

~~~yaml
spec:
  memberOf:
    - group:default/payments
    - group:default/oncall
~~~

Ownership references can include:

~~~text
user:default/mai
group:default/payments
group:default/oncall
~~~

These references enable plugins to determine which entities fall within Mai's ownership scope. However:

- Membership in the Catalog does not automatically grant IAM permissions in GitHub, GitLab, Kubernetes, or the cloud.
- Parent groups are not necessarily included in ownership claims if only direct membership exists.
- If inherited membership is required, you must define whether the provider or resolver computes it.
- When a User leaves a Group, synchronize the new membership and account for previously issued sessions/tokens according to expiration/refresh mechanisms.

A user may belong to multiple direct Groups, such as a development team and an on-call group. That does not mean every Group carries the same permissions or responsibilities; each plugin/system policy must interpret ownership for its specific purpose.

## 13. Managing Personnel and Group Lifecycle

Organizational data constantly changes: new hires join, people transfer teams, groups are renamed, employees leave, or groups are dissolved. Providers need to synchronize these changes on a schedule or via events.

| Event | Catalog Update | What to Verify |
| --- | --- | --- |
| New employee | Create User and membership | Can the resolver find the User when they log in? |
| Team transfer | Update memberOf/members | Are old ownership refs no longer valid? |
| Group renamed | Update entity ref or provider mapping | Do spec.owner and relations still point correctly? |
| Group dissolved | Delete or replace Group per authoritative source | Component owners must be transferred beforehand |
| Employee leaves | Disable identity at IdP, sync User/membership | Have sessions, tokens, SCM access, and runtime permissions been revoked? |
| Contractor expires | Exclude from provider scope or mark per policy | Ensure no technical accounts or external identities retain access |

Do not merely delete the User entity from the Catalog and consider offboarding complete. You must revoke login sessions and permissions at the IdP, SCM, CI/CD, cloud, and target systems. The Catalog helps display organizational status and ownership, but does not replace secure offboarding processes.

### 13.1. Provider ID and Entity Deletion

An entity provider has a stable ID and owns the set of Users/Groups it emits. Changing the provider ID or removing the provider can cause entities to become orphaned or deleted according to the Catalog provider strategy. Before replacing a provider:

1. Identify the entity refs currently managed by the provider.
2. Check whether another provider is taking over.
3. Verify whether namespaces/names will remain unchanged.
4. Decide whether to retain or delete entities when the provider stops running.
5. Test the change in a staging environment and observe the Catalog before applying to production.

In particular, do not change metadata.name just to display a prettier name. Use spec.profile.displayName for the display name; keep identifiers stable so spec.owner, memberOf, and relations do not break.

## 14. Security and Privacy

Organizational data contains personal information and internal relationships. When bringing it into the Catalog, only import fields necessary for the developer portal experience.

- **Data minimization:** import only display names, work contact emails, and necessary memberships; do not put sensitive ID numbers, irrelevant personal details, or confidential HR attributes into metadata.
- **Credentials:** GitHub/GitLab tokens, Microsoft Graph client secrets, and LDAP bind secrets must be stored in a secret manager/environment variables, never committed to YAML.
- **Scope:** restrict organizations/groups/tenants/OUs and read permissions on a need-to-know basis.
- **Identity mapping:** use external immutable IDs or verified emails; avoid matching identities based solely on display names.
- **Offboarding:** synchronize account disabling and permission revocation across IdP/SCM/runtime.
- **RBAC:** do not use spec.owner or memberOf as a substitute for permission checks in target systems.
- **Audit:** monitor provider runs, User/Group additions/deletions, mapping errors, and large membership changes.

If profile pictures or emails are pulled from external sources, review visibility policies and accessibility before bringing them into the Catalog. User/Group profiles primarily serve the UI display experience; there is no need to pull every directory attribute into Backstage.

## 15. Troubleshooting Users, Groups, and Membership

| Symptom | Common Cause | How to Investigate |
| --- | --- | --- |
| Login reports User not found | Resolver cannot locate a matching User entity | Compare external identity, annotations/email, and entity ref |
| User exists in Catalog but has no groups | Provider is not reading membership or filters exclude Groups | Check scope, memberOf, members, and API permissions |
| Group does not appear | Provider not installed, filter too narrow, or missing read permissions | Check module, schedule, source filter, and logs |
| Group exists but parent/child tree is wrong | parent or children mismatch, source lacks hierarchy | Compare DN/path/parent group and entity refs |
| User in subgroup lacks parent membership | Provider only emits direct memberships | Check if provider has inheritance options or resolver handles transitivity |
| Component owner cannot be navigated to | spec.owner points to wrong namespace/name or Group not ingested | Look up the full entity ref |
| One person has two User entities | Two auth providers/resolvers produce different identifiers | Standardize on an immutable ID and use only appropriate resolvers |
| Entities disappear after provider change | Provider ID changed/removed or source stopped emitting entities | Check provider ownership and orphan strategy |
| User email is blank | Source lacks email or token lacks permissions | Check provider transformer and permissions |
| Directory sync is too slow | Large tenant, schedule too short, or overly broad query | Filter data, use pagination/incremental ingestion, and adjust schedule |

### 15.1. "Unable to resolve user identity" Error

This error typically appears when the sign-in resolver cannot find a matching User. Check in order:

1. Is the auth provider configured to support sign-in?
2. Is the resolver properly declared in provider config?
3. Is the external identity returned by the provider an ID, username, or email?
4. Does the User entity exist in the Catalog with the right annotation/profile?
5. Do the namespace/name match what the resolver expects?
6. Has the org data provider run successfully and completed processing?
7. If using email, is the email verified and within an allowed domain?

Do not enable dangerouslyAllowSignInWithoutUserInCatalog solely to mask mapping errors in production. This option can allow un-onboarded individuals to sign in without proper supplemental checks.

### 15.2. Membership Not Reflected Properly

When a user belongs to a team in GitHub/GitLab but Backstage does not show it, verify whether the source actually emits that relation. For LDAP, check memberOf/member attributes; for GitLab, check direct, inherited, or invited group memberships; for Entra, check which filters the provider uses for Users and whether it retrieves direct group members.

After fixing the mapping, wait for the provider to refresh and inspect the User/Group entities and relations again. Do not manually edit an entity managed by a provider because the next sync run may overwrite your changes.

## 16. Organizational Structure Implementation Checklist

- [ ] Identify the authoritative source for Users, Groups, and memberships.
- [ ] Standardize namespaces and stable naming conventions for Users/Groups.
- [ ] Declare Group.spec.type following a shared taxonomy.
- [ ] Every Group has spec.children, even groups with no children ([]).
- [ ] spec.parent points to at most one direct parent Group or is omitted for root groups.
- [ ] User.spec.memberOf is always present; use [] if not yet in any group.
- [ ] Direct membership and inherited membership are clearly distinguished.
- [ ] spec.owner of Components/Systems/APIs points to existing Groups/Users.
- [ ] Providers only import data within the required scope.
- [ ] Credentials and read permissions are restricted.
- [ ] Auth providers have sign-in resolvers that map external identities accurately.
- [ ] Resolvers do not allow identity confusion or out-of-scope accounts.
- [ ] Offboarding revokes access at the IdP and runtime systems, not just deleting Catalog entities.
- [ ] Provider IDs and entity deletion/retention policies are managed through reviewed changes.
- [ ] Monitor sync failures, membership drift, and entity conflicts.

## 17. Hands-On Exercise

An organization has the following structure:

- Engineering is the parent unit.
- Payments and Platform are two child teams under Engineering.
- Mai belongs to Payments.
- An belongs to Payments and On-call.
- Linh belongs to Platform and On-call.
- payment-api is owned by Payments.

Perform the following tasks:

1. Write Group entities for Engineering, Payments, Platform, and On-call.
2. Write User entities for Mai, An, and Linh.
3. Declare parent, children, members, and memberOf consistently.
4. Identify the childOf, parentOf, memberOf, and hasMember relations.
5. Determine the ownership references a standard resolver would generate for An when counting only direct memberships.
6. Explain why An belonging to Payments does not automatically prove An has permission to deploy to production.
7. Select the right provider if the org source is Microsoft Entra ID; specify the package, Graph permissions, and how to filter Users/Groups.

**Reference hints:**

- Engineering has children: [group:default/payments, group:default/platform].
- Payments and Platform have parent: group:default/engineering; each Group has children: [] if it has no subgroups.
- An has memberOf: [group:default/payments, group:default/oncall].
- Group Payments can declare members: [user:default/mai, user:default/an]; On-call has An and Linh; Platform has Linh.
- An's direct ownership refs include user:default/an, group:default/payments, and group:default/oncall if the resolver uses standard membership.
- Production deployment permissions must be checked by permission policies and the deployment system.
- Entra uses @backstage/plugin-catalog-backend-module-msgraph, Microsoft Graph Application permissions GroupMember.Read.All and User.Read.All, tenant-appropriate filters, and a sync schedule.

## 18. Key Takeaways

- A User describes a person; a Group describes a team or organizational unit.
- Group.spec.children is required and lists direct child groups; Group.spec.parent is the direct parent group, at most one parent.
- User.spec.memberOf is required and describes only direct group memberships.
- Group.spec.members lists Users directly in the group; parentOf/childOf describe the organizational tree.
- A Group tree does not automatically mean inherited membership. The provider or resolver must explicitly account for it if transitive membership is desired.
- The org data provider imports Users/Groups; the auth provider verifies login; the sign-in resolver maps the external identity to a User entity.
- Ownership references help Backstage understand ownership relationships, but do not replace IAM/RBAC in Git, CI/CD, Kubernetes, or the cloud.
- Choose an authoritative source, standardize identifiers, and manage personnel/group lifecycles so the Catalog remains trustworthy.

## References

1. [Backstage — Descriptor Format: Group and User](https://backstage.io/docs/features/software-catalog/descriptor-format/) — Group and User schema, profile, parent/children, and membership.
2. [Backstage — Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/) — Backstage identity, ownership references, and sign-in resolvers.
3. [Backstage — GitHub Organizational Data](https://backstage.io/docs/integrations/github/org/) — GitHub Org provider, User/Group ingestion, schedule, webhooks, and transformers.
4. [Backstage — GitLab Organizational Data](https://backstage.io/docs/integrations/gitlab/org/) — GitLab Org provider, groups/subgroups, and membership inheritance.
5. [Backstage — Microsoft Entra Tenant Data](https://backstage.io/docs/integrations/azure/org/) — Microsoft Graph provider, filters, permissions, and incremental ingestion.
6. [Backstage — LDAP Organizational Data](https://backstage.io/docs/integrations/ldap/org/) — LDAP provider, attribute mapping, membership, and TLS.
7. [Backstage — Authentication](https://backstage.io/docs/auth/) — auth provider configuration and sign-in flow.

The examples in this lesson are reference configurations. Packages, schemas, filters, directory permissions, mapping methods, and provider behaviors must be verified against your Backstage version and your organization's actual identity policies.
