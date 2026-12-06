# Syncing Users or Groups from a Selected Identity Source

## Learning Objectives

After completing this lesson in the **Organizations and Identities** chapter, you will be able to:

1. Distinguish an organizational data source (directory) from the authentication provider used to sign in to Backstage.
2. Choose an authoritative source for Users, Groups, and membership relations.
3. Configure built-in providers to sync organization data from Microsoft Entra ID, LDAP, or GitHub.
4. Map source data into User/Group entities, preserve stable identifiers, and filter data appropriately.
5. Connect login identities to User entities in the Catalog using a sign-in resolver.
6. Verify freshness, membership, permissions, sync errors, and handover processes when users or groups change.

In the **DEVOPS_BACKSTAGE** module, Backstage uses the Software Catalog to display service owners, development teams, points of contact, and organizational relations. For this information to be reliable, the portal needs to synchronize Users and Groups from an authoritative organizational source. This lesson focuses on choosing a source, configuring providers, mapping memberships, and linking that data to signed-in user identities.

## 1. Two Separate Flows: Organizational Data and Login

A common misconception is treating OAuth/OIDC configuration as equivalent to having employee and group data in Backstage. In reality, these are two independent flows:

- **Syncing organization data into the Catalog:** bringing User, Group, and membership records from a directory or org-management platform into the Software Catalog.
- **Authentication and login:** verifying the user through OIDC, OAuth, or an appropriate provider, then mapping the external identity into a Backstage user identity.

Overview diagram:

```mermaid
flowchart TB
  DIR["Authoritative org source<br/>Entra ID / LDAP / GitHub / GitLab"]
  PROVIDER["Catalog Entity Provider"]
  CATALOG["Software Catalog<br/>User + Group + membership"]
  IDP["Identity Provider<br/>OIDC / OAuth / SSO"]
  RESOLVER["Sign-in Resolver<br/>external identity → User entity"]
  USER["Backstage user identity<br/>user ref + ownership refs"]
  PORTAL["Backstage UI / plugins"]
  DIR --> PROVIDER
  PROVIDER --> CATALOG
  IDP --> RESOLVER
  CATALOG --> RESOLVER
  RESOLVER --> USER
  USER --> PORTAL
  CATALOG --> PORTAL
```

For example, Microsoft Entra ID may be the data source for Users/Groups, while a separate OIDC provider handles login. Backstage needs both an org sync provider and a sign-in resolver to link login accounts to the right User entity.

The GitHub Org provider can also bring Users and Groups into the Catalog, but that provider itself **does not provide authentication**. You must configure GitHub Auth or a separate SSO system for the login flow. [GitHub Organizational Data](https://backstage.io/docs/integrations/github/org/)

## 2. Choosing an Authoritative Source

Before installing a provider, determine which system actually governs each type of data. An organization might have multiple copies of group names or emails, but there should only be one place authorized to determine the official value for each field.

| Data | Potential Authoritative Source | Role in Backstage |
| --- | --- | --- |
| Employee identifier | HR directory, Entra ID, LDAP, or enterprise directory | Identify Users stably |
| Display name and work email | Organization-verified directory | Display profiles and support contact |
| Group members | Directory/IdP or team management system | Create User–Group relations |
| Parent/child group structure | Directory or organizational conventions | Build Group tree |
| GitHub/GitLab groups | SCM platform | Can reflect engineering teams or repository groups |
| Backstage login permission | Sign-in policy and IdP | Decide who can authenticate and map to an identity |
| Permission to deploy, edit repos, or access cloud | Target systems and corresponding policies | Must not be inferred solely from Catalog membership |

Not every group in GitHub or GitLab is an official organizational group. For example, a GitHub team may have been created solely to grant access to one repository. If all such teams are imported as business Groups, the Ownership page can become noisy. Choose a source that reflects the actual responsibilities the portal needs to show.

### Principles for Selecting a Source

1. **One owner per field:** determine which system is authorized to edit names, emails, memberships, and group hierarchy.
2. **Durable identifiers:** prefer immutable object IDs or employee IDs; avoid using email as the sole identifier if emails can change.
3. **Clear import scope:** only import users and groups within the scope Backstage needs to support.
4. **Verifiable relations:** memberships should reflect direct relations with clear rules for nested groups.
5. **Offboarding process:** define how locked accounts, departing employees, dissolved groups, or renames are handled.
6. **Traceability:** know which entity came from which provider and whether the latest sync succeeded.

If the organization uses SCIM to provision directory data, identify a connector compatible with your deployed Backstage version. SCIM is an identity data exchange protocol; do not assume every Backstage app comes with a built-in SCIM provider. When no suitable provider exists, a custom entity provider can be built to read the SCIM API, transform Users/Groups, and manage entity lifecycles.

## 3. Users and Groups in the Software Catalog

Backstage represents people with User entities and groups with Group entities. Entity refs have the form:

```text
user:default/jdoe
group:default/team-billing
```

`kind`, `namespace`, and `name` combine to form the identifier. When integrating multiple directories or multiple organizations, namespaces prevent name collisions; agree on naming conventions before importing at scale.

### User Example

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jdoe
  annotations:
    corp.example.com/employee-id: "E10482"
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@example.com
  memberOf:
    - team-billing
```

`spec.profile` contains display details such as display name, email, and picture. `spec.memberOf` is the list of Groups the User directly participates in; this field must be present and can be an empty list if the user does not belong to any group yet.

The `corp.example.com/employee-id` annotation in the example is an illustrative organization-defined key used to maintain a link to the source identifier. Do not put unnecessary sensitive data into Catalog metadata.

### Group Example

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-billing
spec:
  type: team
  profile:
    displayName: Billing Team
    email: team-billing@example.com
  parent: engineering
  children: []
```

`spec.type` classifies the Group according to organizational conventions, such as `team`, `business-unit`, `product-area`, or `root`. `spec.parent` represents the direct parent Group; `spec.children` is the list of direct child Groups and must be present, even when empty. `spec.members` can be used to declare direct User members.

In the model above, membership is declared on the User via `memberOf`, while the Group uses `parent`/`children` to describe group structure. The descriptor format also supports `Group.spec.members`. When designing a sync source, choose a consistent representation for membership and avoid having two sources declare conflicting facts for the same relation.

The Catalog generates relations from these declarations:

| Declaration | Generated Relation |
| --- | --- |
| User `spec.memberOf: [team-billing]` | User has `memberOf` to Group; Group has inverse `hasMember` |
| Group `spec.parent: engineering` | Child Group has `childOf` to parent Group; parent Group has `parentOf` |
| Group `spec.children: [team-billing]` | Parent Group has `parentOf` to child Group; inverse is `childOf` |
| Group `spec.members: [jdoe]` | Group has `hasMember` to User; inverse is `memberOf` |

User membership in a descriptor represents **direct membership**. Do not manually add all parent groups to `spec.memberOf` just to make the list look complete; the Group structure already describes parent/child relations.

## 4. Syncing from Microsoft Entra ID

If the organization uses Microsoft Entra ID (formerly Azure Active Directory), Backstage has a Catalog provider module that reads Users and Groups via the Microsoft Graph API.

### Installing the Provider

From the Backstage app root directory:

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-msgraph
```

Add the module to the backend:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-msgraph'));
```

This provider is not necessarily pre-installed in a new app. After adding the dependency and backend module, configure `catalog.providers.microsoftGraphOrg` in `app-config.yaml`.

### Illustrative Configuration

```yaml
catalog:
  providers:
    microsoftGraphOrg:
      default:
        tenantId: ¤{AZURE_TENANT_ID}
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
```

The filters above are only examples selecting users and groups suited to a specific type of organization. Adjust them according to group types, membership rules, guest accounts, and enterprise directory policies. Do not copy sample filters without verifying the resulting dataset.

### Microsoft Graph Permissions

When using an App Registration or Managed Identity, the provider requires appropriate Application permissions. Current documentation lists commonly used default permissions:

- `GroupMember.Read.All`
- `User.Read.All`

These permissions may require administrator consent. Use a read-only identity and scope permissions to what the provider needs. When deploying on platforms supporting Managed Identity, prefer workload identity over storing long-lived client secrets where applicable.

For local development, you can authenticate via Azure CLI or Azure PowerShell. When using a client secret, supply it via an environment variable such as `AZURE_CLIENT_SECRET`; never commit it to configuration files.

### Large Tenants

The standard provider may load large volumes of data into memory. For very large tenants, Backstage provides an incremental ingestion module for Microsoft Graph to process page by page and resume from a cursor upon process restart. The incremental module has certain limitations regarding membership options and nested groups; review the documentation before choosing it.

Documentation: [Microsoft Entra Tenant Data](https://backstage.io/docs/integrations/azure/org/).

## 5. Syncing from LDAP or Active Directory

If the organization manages identities via LDAP or Active Directory, you can use `@backstage/plugin-catalog-backend-module-ldap`.

### Installing the Provider

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-ldap
```

Add the backend module:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-ldap'));
```

### Illustrative Configuration

```yaml
catalog:
  providers:
    ldapOrg:
      default:
        target: ldaps://directory.example.com
        bind:
          dn: uid=backstage-reader,ou=service-accounts,dc=example,dc=com
          secret: ¤{LDAP_SECRET}
        users:
          - dn: ou=people,dc=example,dc=com
            options:
              filter: (uid=*)
        groups:
          - dn: ou=groups,dc=example,dc=com
            options:
              filter: (objectClass=groupOfNames)
        schedule:
          frequency: PT1H
          timeout: PT15M
```

DNs, object classes, and filters must be adjusted to match your actual LDAP schema. Some directories use `groupOfNames`, while others use `groupOfUniqueNames`, `posixGroup`, or custom schemas. Do not assume every server has the same `memberOf` attribute.

### Attribute Mapping

The LDAP provider allows configuring `map` and `set` to translate LDAP attributes into entity fields. For instance, the `displayName` attribute can map to `spec.profile.displayName`, or an internal description attribute to `metadata.description`. Test mappings against a sample of real records before enabling full-directory sync.

Production connections should use properly configured LDAPS or TLS, a service account with read-only access restricted to required OUs, and a bind password secret managed outside Git. Avoid using directory accounts with administrative privileges.

Documentation: [LDAP Organizational Data](https://backstage.io/docs/integrations/ldap/org/).

## 6. Syncing from GitHub or GitLab

Some organizations manage engineering teams and memberships directly within their SCM platform. Backstage provides providers to import org data from GitHub/GitHub Enterprise or GitLab.

### GitHub Org Provider

Install the package:

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github-org
```

Add the module:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github-org'));
```

Example configuration:

```yaml
catalog:
  providers:
    githubOrg:
      - id: production
        githubUrl: https://github.com
        orgs:
          - example-org
        schedule:
          initialDelay: { seconds: 30 }
          frequency: { hours: 1 }
          timeout: { minutes: 50 }
```

The provider `id` must remain stable. Changing the ID can orphan entities or cause conflicts because the Catalog uses this ID to track the managing source. The provider creates Users and Groups matching GitHub organizations/teams; Group namespaces depend on how many organizations are configured.

The provider requires credentials and appropriate organization read permissions. A GitHub App usually offers better permission scoping and rate limits than personal tokens in enterprise environments. The GitHub Org provider only imports org data; it does not configure Backstage sign-in.

The provider supports scheduled sync and can receive membership/team/organization events via `EventsService` when configured with appropriate webhooks and an event router. If using schedule only, membership changes appear on the sync interval.

Documentation: [GitHub Organizational Data](https://backstage.io/docs/integrations/github/org/).

### GitLab Org Provider

GitLab also has an org provider to import Users and Groups. Installation packages, backend modules, API permissions, and configuration must be checked against your GitLab/Backstage version:

[GitLab Organizational Data](https://backstage.io/docs/integrations/gitlab/org/).

Do not import all groups or subgroups indiscriminately. Choose namespaces, parent groups, and membership scopes so Catalog data reflects the structure the organization intends to publish.

## 7. When No Built-in Provider Fits: Custom Entity Provider

If the organizational source is an HR platform, CMDB, SCIM endpoint, or internal system, you can build a custom entity provider.

A custom provider should fulfill these responsibilities:

1. Connect to the source API using least-privilege read credentials.
2. Paginate and fetch the complete set of Users/Groups within the chosen scope.
3. Transform source records into `User` and `Group` entities conforming to the descriptor format.
4. Maintain mapping between source IDs and Backstage entity refs.
5. Emit new/updated entities and remove deleted entities in a controlled manner.
6. Emit logs and metrics for sync runs, record counts, errors, and latency.

Conceptual mapping example:

| Source Record | Backstage Entity | Suggested Mapping |
| --- | --- | --- |
| Employee ID / immutable object ID | `metadata.name` or annotation | Keep identifier stable, independent of display name |
| Full name | `spec.profile.displayName` | Used for display |
| Verified work email | `spec.profile.email` | Only use if source-verified and permitted for publication |
| Department/team ID | Group entity ref | Normalize namespace and name |
| Direct membership | `User.spec.memberOf` or `Group.spec.members` | Choose one clear source convention |
| Parent group ID | `Group.spec.parent` | Build organizational structure |
| Account disabled / terminated | Filtering rule or custom lifecycle per policy | Handle offboarding intentionally |

Do not use display names as identifiers since names can change or collide. If `metadata.name` must change, treat it as an entity ref change and plan to update all references.

### Entity Provider vs. Processor

An entity provider is suited for fetching and managing a set of entities from an external system. A processor is suited for validating, normalizing, or emitting relations during the Catalog processing loop. Do not turn a processor into a heavy directory sync job that makes paginated API calls every time an entity is processed.

A provider must have a stable ID and clear ownership over the set of entities it emits. If two providers emit the same entity ref, the Catalog can experience source conflicts. Before importing, determine which provider is the primary source for Users and Groups.

## 8. Linking Login Identities to User Entities

When a user signs in via OIDC/OAuth, Backstage needs to map the external identity to an internal entity ref, such as `user:default/jdoe`. This job is handled by the **sign-in resolver**.

For example, if the auth provider returns a verified work email and the User entity has the same trusted email, you can choose the corresponding resolver:

```yaml
auth:
  providers:
    oidc:
      production:
        signIn:
          resolvers:
            - resolver: emailMatchingUserEntityProfileEmail
```

This is only the illustrative resolver config snippet; an OIDC provider also requires issuer, client ID, client secret, callback settings, and frontend configuration.

An email resolver is only safe when the auth provider supplies an authoritative, verified email issued from an immutable organizational source. Do not use self-reported or unverified emails as the sole proof to link accounts.

With specialized providers, you can use provider-specific ID/annotation resolvers. For instance, the GitHub provider has a resolver based on the user ID annotation; ensure the annotation is populated from a trusted ID by the provider or transformer.

### Ownership References at Sign-In

A Backstage user identity consists of:

- The User entity reference of the signed-in user, e.g., `user:default/jdoe`.
- The set of ownership references the user is permitted to represent, usually including the User itself and the direct Groups the User belongs to.

The resolver can look up the Catalog User entity to find memberships and construct ownership claims. Thus, accurate Group/User synchronization helps plugins and permission policies know which groups a user belongs to.

Under standard ownership resolution, direct `memberOf` relations are used to determine Group ownership; do not assume all transitive memberships through multi-level Groups automatically appear in ownership claims. If the organization requires nested membership resolution, design and verify the corresponding resolver/policy.

Do not enable options that skip checking whether a User exists in the Catalog in production without thorough review. Settings like `dangerouslyAllowSignInWithoutUserInCatalog` can allow non-onboarded accounts to sign in and cause ownership/permissions to behave unexpectedly.

Documentation: [Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/).

## 9. Filtering, Normalizing, and Protecting Organizational Data

Not every directory field should enter the Catalog. Only import data needed for discovery, ownership, and the portal experience.

### Filtering Records

- Exclude service accounts, test accounts, or out-of-scope users if they do not need to appear in the portal.
- Clearly define handling for guest, contractor, suspended, and disabled users.
- Only import technical/business groups that carry ownership meaning.
- Avoid importing mailing lists, security groups, or system permission groups as product teams if they have no software responsibility.
- For large organizations, use filters and pagination to bound data volume.

### Normalizing Identifiers

- Choose a stable, lowercase `metadata.name` convention independent of display names.
- Use consistent namespaces when there are multiple sources or organizations.
- Keep external immutable IDs in annotations if traceability is needed.
- Normalize emails to the source-verified form; avoid creating multiple User entities for the same person.
- Define rules for renames, merges, and group splits.

### Protecting Personal Data

- Only publish work emails or avatars when organizational policy allows.
- Do not put national ID numbers, home addresses, personal phone numbers, sensitive HR data, or information irrelevant to the developer portal into the Catalog.
- Restrict who can access directory data via the Catalog API.
- Protect provider logs, as logs may contain IDs, emails, or error responses from the directory.
- Store sync credentials in a secret manager or backend environment variables.

The Catalog is a data source readable by many plugins. Any imported field may appear in the UI or API according to portal access permissions; assess visibility before syncing.

## 10. Membership, Nested Groups, and Owner Relations

Suppose `jdoe` belongs directly to `team-billing`, and `team-billing` is a child of `engineering`.

```mermaid
flowchart TB
  U["User: jdoe"] -->|"memberOf"| T["Group: team-billing"]
  T -->|"childOf"| E["Group: engineering"]
  E -->|"parentOf"| T
  T -->|"hasMember"| U
```

Declaring direct membership on the User:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jdoe
spec:
  profile:
    displayName: Jane Doe
  memberOf:
    - team-billing
```

Declaring Group structure:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-billing
spec:
  type: team
  parent: engineering
  children: []
```

The `memberOf` relation describes direct membership; `childOf` describes group hierarchy. These two relation types serve different purposes. When a Component declares `spec.owner: group:default/team-billing`, the Catalog creates an ownership relation to that Group. Users belonging to the group can be recognized as holding the corresponding ownership claim when the sign-in resolver computes membership.

Do not use membership as implicit access control. Being in `team-billing` does not automatically grant permission to deploy to production or read secrets. The Backstage Permission Framework and target systems must still enforce permissions for each action.

## 11. Sync Schedules, Changes, and Entity Deletion

Organization providers usually run on a schedule and may also support events. When choosing a schedule, consider:

- The number of Users and Groups.
- Directory rate limits and response times.
- How frequently memberships change.
- Acceptable lag before the portal reflects changes.
- Concurrent sync capacity and backend load.

Do not set overly short intervals merely to see changes faster. With the GitHub provider, you can integrate webhooks/event routers for event-driven updates; with Entra/LDAP, sync schedules must suit directory size and API limits.

### When a User's Information Changes

The provider should update the profile and membership without creating a new User entity. Stable identifiers preserve owner references and history.

### When a User Is Locked or Leaves the Organization

The organization must establish a clear policy: stop importing the User, retain the entity with an appropriate status, or remove the entity from the Catalog. Consider Components still pointing to that Group/User and update owners if team responsibilities have been handed over.

### When a Group Is Renamed or Dissolved

If `metadata.name` changes, the entity ref changes. You must update `spec.owner`, `memberOf`, `parent`, `children`, and other references. If only the display name changes, keep the entity ref stable to avoid breaking relations.

### When a Provider Encounters Errors

Do not interpret an API timeout, missing credential, or pagination failure as meaning all Users/Groups were deleted. The provider must distinguish read errors from genuine deletions, implement retry/backoff, and only emit deletions when the source has been successfully read per contract.

For providers with an `id`, keep the ID stable across deployments. Changing a provider ID can cause the Catalog to treat the old and new entity sets as coming from two different sources, leading to orphans or conflicts.

## 12. Verification After Syncing

After enabling a provider, do not just spot a single User in the UI and conclude the integration works. Verify the data, relations, and login flow.

### Checking Users and Groups

The Catalog API can query entities by identifier:

```text
GET /api/catalog/entities/by-name/user/default/jdoe
GET /api/catalog/entities/by-name/group/default/team-billing
```

Verify:

- `kind`, `metadata.namespace`, and `metadata.name` are accurate and free of duplicates.
- `spec.profile` contains necessary details without excess data.
- `User.spec.memberOf` accurately reflects direct memberships.
- `Group.spec.parent`, `children`, and `members` match the chosen model.
- `memberOf`, `hasMember`, `childOf`, and `parentOf` relations point to existing target entities.
- Provider/location metadata indicates the correct managing source.

### Checking Login

1. Sign in with a synchronized account.
2. Confirm the sign-in resolver maps to the right User entity ref.
3. Check that ownership references include the expected User and Groups.
4. Test an out-of-scope account and confirm login is rejected per policy.
5. Check permissions on sensitive operations; verify membership does not grant unintended access.

### Operational Metrics

| Metric | Meaning |
| --- | --- |
| Number of synced Users/Groups | Detect unexpected spikes or drops in data |
| Last successful sync timestamp | Know how fresh directory data is |
| Provider run success rate | Measure integration reliability |
| Processing errors / duplicate entity refs | Detect malformed data or source conflicts |
| Users without a direct Group | Detect missing membership mappings, if required by policy |
| Nonexistent owner refs | Detect services pointing to missing Groups/Users in the Catalog |
| Sign-in resolver failures | Detect account mappings failing to find a User entity |

## 13. End-to-End Scenario: Onboarding a New Member

**Context:** New hire Jane is added to the directory and placed in the Billing group. Backstage needs to show Jane in the Catalog, allow her to sign in, and determine ownership properly.

| Step | System | Result |
| --- | --- | --- |
| 1 | HR/Entra ID or LDAP | Creates official user and membership |
| 2 | Catalog organization provider | Reads users/groups per filter and schedule |
| 3 | Entity mapping/transformer | Generates `user:default/jdoe` and membership relations |
| 4 | Catalog processing/stitching | Final User/Group entities and relations are updated |
| 5 | OIDC/OAuth provider | Authenticates Jane's login credentials |
| 6 | Sign-in resolver | Maps external identity to `user:default/jdoe` |
| 7 | Backstage identity | Generates appropriate identity and ownership references |
| 8 | Portal/permission policy | Displays data and permits authorized actions |

If Jane can log in but does not see ownership for `team-billing`, check `memberOf`, the Group entity, relations, and the resolver. If Jane cannot log in even though the User entity exists, check identity mapping, the email/annotation used for matching, and the sign-in provider configuration.

## 14. Practice Lab

**Context:** A company uses Microsoft Entra ID to manage employees and groups; Backstage uses OIDC for login. The Billing team has Users, a Group, and Components owned by the team.

**Requirements:**

1. Choose the package and configure the Catalog provider to sync Users/Groups from Entra ID.
2. Write sample User and Group entities showing direct membership and parent/child group hierarchy.
3. Determine which external immutable ID will be kept for stable mapping to `metadata.name` or an annotation.
4. Configure a sign-in resolver linking verified OIDC emails to User entities.
5. Identify the minimum Microsoft Graph permissions required and how credentials are managed.
6. Describe how disabled users, renamed groups, and transient sync errors are handled.
7. Propose checks for the Catalog API, relations, ownership claims, and permissions after onboarding.

**Completion criteria:** Users and Groups are synced from the right source; direct memberships and hierarchy do not conflict; the sign-in resolver maps to the right person; directory permissions are read-only least privilege; source changes or errors do not cause unintended data deletion.

## 15. Self-Check Questions

1. Why are an Organization Entity Provider and an OAuth/OIDC Auth Provider two different components?
2. Which kinds represent Users and Groups in the Catalog?
3. Does `User.spec.memberOf` represent transitive memberships through parent groups?
4. When should you use the Microsoft Graph provider, LDAP provider, or GitHub Org provider?
5. Why must a provider ID be stable?
6. Is email always a good identifier for linking login identities to User entities?
7. Why does membership in the Catalog not automatically grant deployment permissions?
8. When a provider times out, why shouldn't an empty result set be treated as a request to delete all Users/Groups?

**Hints:** Org providers bring Users/Groups into the Catalog while Auth providers authenticate; `memberOf` is direct membership; choose providers based on the authoritative source; provider IDs and entity refs must be stable; emails must be verified and authoritative; authorization must be checked separately; read errors must be distinguished from genuine deletions.

## References

- [Backstage – Descriptor Format: Group](https://backstage.io/docs/features/software-catalog/descriptor-format/#kind-group) — Group structure, parent, children, and members.
- [Backstage – Descriptor Format: User](https://backstage.io/docs/features/software-catalog/descriptor-format/#kind-user) — User profile and direct membership.
- [Backstage – Microsoft Entra Tenant Data](https://backstage.io/docs/integrations/azure/org/) — syncing Users/Groups via Microsoft Graph.
- [Backstage – LDAP Organizational Data](https://backstage.io/docs/integrations/ldap/org/) — syncing directories via LDAP.
- [Backstage – GitHub Organizational Data](https://backstage.io/docs/integrations/github/org/) — importing Users and Groups from a GitHub Organization.
- [Backstage – GitLab Organizational Data](https://backstage.io/docs/integrations/gitlab/org/) — importing Users and Groups from GitLab.
- [Backstage – Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/) — mapping external identities to Backstage identities.
- [Backstage – Authentication](https://backstage.io/docs/auth/) — configuring login and authentication providers.

The examples in this lesson are reference configurations. Packages, schemas, filters, directory permissions, mapping approaches, and provider behaviors should be verified against your Backstage version and your organization's actual identity policies.
