# Distinguishing User Entities from External Login Accounts

## Lesson Objectives

After completing this lesson, you will be able to:

- Distinguish a **User entity** in the Software Catalog, an account at an external identity provider, and a **Backstage user identity** created after login.
- Explain the distinct roles of an Authentication Provider, Sign-In Resolver, User entity, and Group entity.
- Describe how to map GitHub, Microsoft Entra ID, or enterprise IdP accounts to a unified identity in Backstage.
- Declare User/Group metadata, membership relations, and annotations used to locate the matching User.
- Select an appropriate resolver, validate domains/emails/IDs, and avoid mapping to the wrong user.
- Design secure onboarding, organization sync, and sign-in flows for the **DEVOPS_BACKSTAGE** portal.

## 1. Why Distinguish Users from Login Accounts?

In an organization, the same person can have multiple identifying records: a Microsoft Entra ID account for corporate login, a GitHub account for working with source code, a corporate email, an employee ID, and a profile in Backstage. These pieces of information may pertain to the same person, but they are not the same type of data.

Backstage separates two needs:

- **Describing the organization and people in the Software Catalog:** who is an employee/contractor, which groups they belong to, which services each group is responsible for, and what contact profile they have.
- **Authenticating the person accessing the portal:** which provider the user proved their identity to, and which user identity Backstage will recognize them by.

Both needs can share a single data source, yet they involve different processes and responsibilities. For example, GitHub can serve both as the place storing accounts, teams, and members, and as an OAuth login provider. In Backstage, the **GitHub Org provider** syncs Users/Groups into the Catalog; the **GitHub Auth Provider** handles the authentication flow. Installing an org provider does not automatically enable sign-in, and configuring OAuth does not guarantee the Catalog already contains Users/Groups.

### 1.1. Four Concepts to Separate

| Concept | What Does It Describe? | Example |
| --- | --- | --- |
| **External account** | A person's account in another system. | GitHub account jane-doe, Microsoft Entra account with an object ID. |
| **User entity** | A user profile managed in the Software Catalog. | user:default/jane-doe, with email, display name, and memberships. |
| **Authentication Provider** | Mechanism for authenticating against an external identity service. | GitHub OAuth, Microsoft, Google, Okta, Keycloak, or OIDC provider. |
| **Backstage user identity** | The Backstage identity issued for a login session after successful mapping. | user:default/jane-doe along with that person's ownership references. |

```mermaid
flowchart LR
    EXT[External account<br/>GitHub / Entra ID / OIDC] --> AUTH[Authentication Provider]
    AUTH --> PROFILE[External identity / profile]
    PROFILE --> RES[Sign-In Resolver]
    USER[User entity in Catalog] --> RES
    GROUP[Group entity and membership] --> RES
    RES --> ID[Backstage user identity]
    ID --> PORTAL[Backstage portal and plugins]
```

The external provider proves that the user controls their account. The resolver determines which Backstage identity corresponds to that account. The Catalog provides profiles and organizational relations so the portal can look up users, display ownership, and support plugins needing user info.

## 2. User Entity — User Profile in the Software Catalog

### 2.1. A User Entity Represents a Person

Kind User describes an individual such as an employee, collaborator, or partner. This entity has a stable identifier in the Catalog and can hold profile details as well as the groups the person is a member of.

Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jane-doe
  title: Jane Doe
  annotations:
    github.com/user-id: "12345678"
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@acme.org
    picture: https://avatars.example.org/jane-doe.png
  memberOf:
    - team-platform
    - employees
```

In the example:

- metadata.name is the User entity's identifier in the Catalog; it does not have to match the login provider's username.
- metadata.title and spec.profile.displayName help display the user's name. The profile can also contain an email and avatar URL.
- github.com/user-id is an illustrative annotation storing the GitHub account's stable identifier. GitHub's resolver can use this annotation to locate the right User.
- spec.memberOf lists the Groups the User directly participates in. This field is required; if the user does not belong to any group yet, declare an empty list.

Emails, usernames, and display names can change. Whenever possible, map using a stable ID issued by the identity system and maintain the corresponding annotation. Do not treat metadata.name as proof that the signed-in person controls an account of the same name.

### 2.2. Entity References Identify Users

An entity in the Catalog is identified by three parts: kind, namespace, and name. Example:

```text
user:default/jane-doe
group:default/team-platform
```

If metadata.namespace is omitted, the entity typically belongs to the default namespace. When configuring resolvers or referencing entities, use full entity references to avoid confusion between Users/Groups or across namespaces.

user:default/jane-doe is the identifier of the user profile inside Backstage. It is not an email, GitHub username, or Microsoft object ID. An external account can be mapped to this User entity via a resolver.

### 2.3. A User Entity Is Not a Login Account

A User entity does not store Backstage login passwords and does not authenticate users by itself. It is Catalog data generated from a source of truth, such as:

- Microsoft Entra ID / Microsoft Graph.
- GitHub organization or GitHub Enterprise.
- GitLab group.
- LDAP/Active Directory.
- Internal HR system or CMDB.
- An organizational repository managed by the platform team.

Having a User entity allows the portal to show profiles and group relations. Many built-in sign-in resolvers look up the corresponding User entity before issuing an identity; some custom scenarios may issue an identity without a User entity. Therefore, one should not conclude that every login approach strictly requires a User entity, though syncing Users/Groups generally yields a much better ownership model and organizational experience.

## 3. Group Entity — Describing Groups and Org Structure

Kind Group represents a group of people, engineering team, department, or organizational unit. A Group can contain Users, child groups, and parent-child relations.

Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-platform
  description: Team building and operating the developer platform
spec:
  type: team
  profile:
    displayName: Platform Engineering
    email: platform@acme.org
  parent: engineering
  children: []
  members:
    - jane-doe
    - alex-nguyen
```

Common fields:

| Field | Meaning |
| --- | --- |
| spec.type | Group type, e.g., team, department, business-unit; taxonomy agreed upon by the organization. |
| spec.profile.displayName | Display name of the group. |
| spec.profile.email | Shared contact email if any. |
| spec.parent | Parent Group that this group belongs under. |
| spec.children | Child Groups. |
| spec.members | Users or Groups that are direct members. |

Membership relations can be declared from the User side via spec.memberOf or from the Group side via spec.members. Choose one primary declaration source to avoid conflicting data during sync. The Catalog can generate the corresponding inverse relations in entity relations.

Groups help Backstage understand which groups a User belongs to. For example, Jane may be a member of team-platform and employees; a component with owner group:default/team-platform can appear in the list of assets that team is responsible for.

### 3.1. Membership Is Not Automatic Access Permission

The memberOf relation helps express organizational structure and supports ownership calculation. It does not automatically grant access to GitHub repositories, cloud accounts, CI/CD, or production. To restrict actions inside Backstage, configure the Permission Framework and related policies; target systems must still enforce their own permissions.

## 4. External Account — Account at an Identity Provider

### 4.1. External Accounts Have Their Own Identifiers

Identity providers typically assign a distinct identifier to each account:

| Provider | Identifying Data You May Encounter | Notes |
| --- | --- | --- |
| GitHub | Numeric user ID, node ID, username, email. | Usernames can change; prefer the stable ID issued by GitHub. |
| Microsoft Entra ID | Tenant ID, object ID, user principal name, email. | Object IDs are tenant-scoped; consider tenant when using multiple tenants. |
| Google Workspace | Subject ID, email, hosted domain. | Emails and domains must be verified per organizational policy. |
| Okta / OIDC | Issuer (iss), subject (sub), claims. | sub is usually unique only within the issuer; match the issuer as well. |
| LDAP / Active Directory | DN, object GUID, username, or org attributes. | DN/username may change when moving OUs or renaming. |

An email can appear across multiple systems or change over time. A username can be reused. Consequently, mapping based solely on display names or unverified email strings can cause two different accounts to be mistakenly bound to the same User entity.

### 4.2. External Identity Differs from Backstage Identity

When a user signs in with GitHub, the provider authenticates the GitHub account and returns the authentication result to the Backstage Auth backend. This result can contain the GitHub profile and identifier. Backstage then needs a rule mapping it to its own entity reference, such as user:default/jane-doe.

Therefore:

- A GitHub user ID is not automatically a Backstage User entity reference.
- An email from an IdP does not automatically become metadata.name.
- A successful OAuth login does not necessarily mean the user is permitted into Backstage.
- A User entity in the Catalog cannot replace account authentication.

## 5. Authentication Provider — Authenticating and Delegating External Access

Backstage Auth supports two distinct needs:

1. **Sign-in:** authenticating the person accessing Backstage and establishing their identity within the portal.
2. **Access delegation:** allowing plugins to request access to an external service on the user's behalf, such as reading GitHub info or re-triggering a CI pipeline.

An Authentication Provider can support one or both needs depending on configuration. By default, a provider is not automatically chosen as a sign-in method; the login flow and resolver must be explicitly configured.

### 5.1. Distinguishing GitHub Configurations

In app-config.yaml, these two configuration branches serve different goals:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_INTEGRATION_TOKEN}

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
```

integrations.github configures credentials for the backend to read repositories, organizations, or SCM content. auth.providers.github configures the OAuth provider to authenticate users. Both branches can point to GitHub without replacing each other.

To complete sign-in, the app must also configure the frontend login UI to display the GitHub provider (via SignInPage). Backend auth config and resolvers process the identity; the frontend presents sign-in options and receives the identity result.

The userIdMatchingUserEntityAnnotation resolver is specific to the GitHub provider. It uses the GitHub account identifier to find a User entity with the matching annotation. The User entity must be synced into the Catalog and the annotation must match the signing-in account.

### 5.2. The Guest Provider Is Only Suitable for Development

Backstage apps scaffolded with @backstage/create-app often include a Guest configuration for quick local startup. The Guest provider gives everyone a shared guest identity. This is a convenient way to explore the portal during development, but it is unsuitable for production, and the default Guest provider refuses to run in a production environment.

Before deploying DEVOPS_BACKSTAGE for real users, the platform team must choose an authentication provider fitting the organization, set up a sign-in resolver, and verify how identities/ownerships are generated.

## 6. Sign-In Resolver — Mapping External Accounts to Backstage Users

### 6.1. What Does a Resolver Do?

A Sign-In Resolver is a function that determines the Backstage identity corresponding to a login result from an Authentication Provider. The resolver receives the successful login info and a context providing helpers to look up User entities, compute ownership references, and issue tokens.

General flow:

```mermaid
sequenceDiagram
    participant U as User
    participant IDP as External IdP
    participant AUTH as Backstage Auth Backend
    participant RES as Sign-In Resolver
    participant CAT as Software Catalog
    participant APP as Backstage Portal

    U->>IDP: Sign in / authenticate
    IDP-->>AUTH: External profile and identifier
    AUTH->>RES: Pass login result
    RES->>CAT: Find matching User entity
    CAT-->>RES: User and membership
    RES->>RES: Build user identity and ownership refs
    RES-->>AUTH: Issue Backstage token
    AUTH-->>APP: Sign-in result
    APP->>APP: Render portal for identity
```

A resolver must not simply take a string from the profile and issue a token without verifying that the person belongs to the organization or is allowed to sign in. The resolver is a critical security boundary: it decides which external account gets bound to which Backstage identity.

### 6.2. What Does a Backstage User Identity Contain?

A Backstage identity is typically built from:

- **User entity reference:** the user's identifier in Backstage, e.g., user:default/jane-doe.
- **Ownership references:** the set of entity references the user is considered to own or represent, usually including the User itself and the direct Groups they belong to.

For example, Jane has identity user:default/jane-doe and ownership references:

```text
user:default/jane-doe
group:default/team-platform
group:default/employees
```

As a result, the portal can identify that Jane directly owns her own entity as well as entities assigned to the Groups Jane belongs to. How ownership is specifically calculated depends on the resolver and memberships in the Catalog.

The Backstage token carries identity information used across plugins. In the legacy token model, the user entity reference was stored in the sub claim and ownership references in the ent claim; in the new backend system, ownership information is served via the user info API rather than relying on reading the old claim directly. When implementing or debugging, follow the documentation for your backend version.

### 6.3. Common Built-in Resolvers

Common resolvers include:

| Resolver | Mapping Rule | Conditions and Notes |
| --- | --- | --- |
| userIdMatchingUserEntityAnnotation | Uses the ID from the provider to look up a User entity via annotation. | Provider-specific resolver; ideal when a stable ID like GitHub user ID is available. |
| emailMatchingUserEntityProfileEmail | Matches profile email against the User entity's spec.profile.email. | Email must be verified or come from a trusted org source; avoid aliases or unverified emails. |
| emailLocalPartMatchingUserEntityName | Takes the part before @ to look up the User's metadata.name. | Use only when naming conventions are uniform and allowed domains are restricted. |

The list of available resolvers depends on each provider. Check the documentation for your provider before choosing; not all resolvers are available for every IdP.

For each Authentication Provider, typically configure only **one sign-in resolver**. If multiple login methods are allowed, ensure every resolver maps the same person to the same User entity and understand the order in which resolvers are attempted. Multiple login paths increase the risk of a weaker resolver being exploited to take over an identity.

### 6.4. Example Email Resolver Configuration

Suppose a User entity has:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jane-doe
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@acme.org
  memberOf:
    - team-platform
```

You can configure a resolver using email:

```yaml
auth:
  providers:
    google:
      production:
        clientId: ${AUTH_GOOGLE_CLIENT_ID}
        clientSecret: ${AUTH_GOOGLE_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: emailMatchingUserEntityProfileEmail
```

This example is only suitable when the Google provider is configured to allow only intended users to sign in and the returned email is authoritative/verified. Do not use an email resolver merely because two email strings match; verify the email issuer and domain.

If using emailLocalPartMatchingUserEntityName, restrict allowedDomains to the corporate domain:

```yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: emailLocalPartMatchingUserEntityName
              allowedDomains:
                - acme.org
```

This resolver is only appropriate if the email local part always matches the User entity name and email domains are controlled. If usernames or emails can change, prefer a stable ID.

### 6.5. Custom Resolvers for Organization-Specific Rules

If built-in resolvers do not meet your organization's rules, you can write a custom resolver. The following example illustrates looking up a User via an organization-standardized email annotation, then letting Backstage compute ownership references:

```ts
import { stringifyEntityRef } from '@backstage/catalog-model';

async signInResolver(info, ctx) {
  const email = info.profile.email;

  if (!email) {
    throw new Error('Login failed: identity provider returned no email');
  }

  if (!email.toLowerCase().endsWith('@acme.org')) {
    throw new Error('Login failed: account is outside the allowed organization');
  }

  const { entity } = await ctx.findCatalogUser({
    annotations: {
      'acme.org/verified-email': email.toLowerCase(),
    },
  });

  const { ownershipEntityRefs } = await ctx.resolveOwnershipEntityRefs(entity);

  return ctx.issueToken({
    claims: {
      sub: stringifyEntityRef(entity),
      ent: ownershipEntityRefs,
    },
  });
}
```

This is the resolver body using current helper APIs; the stringifyEntityRef import sits at the top of the file. How the provider module is registered and the exact info types depend on the provider/backend version. In actual code, use the exact TypeScript types from the installed package.

A resolver should reject login if required identifying info is missing, a unique User cannot be found, or data fails policy checks. Never arbitrarily pick the first record when multiple Users share an email/annotation.

## 7. Syncing Users and Groups from an Org Source

### 7.1. Why Maintain a Single Source of Truth?

If the platform team creates Users manually, but employees change emails, switch departments, or leave the company without the Catalog being updated, resolvers may mis-map users or memberships will become inaccurate. The organization should establish a single source of truth for people and group data:

- HR/Identity directory can manage employment status, employee IDs, and departments.
- Microsoft Entra ID can manage Users, Groups, and memberships.
- GitHub Organization can manage GitHub users and teams.
- LDAP/Active Directory can serve as the internal identity source.

The Backstage Catalog should receive data from the right source via an entity provider, Location, or managed sync process. Avoid letting multiple providers write the same User reference without a conflict strategy.

### 7.2. GitHub Org Provider Is Not GitHub Auth Provider

The GitHub Org provider imports organizational data from a GitHub organization into the Catalog as Users and Groups. It creates user/group structures reflecting the GitHub org, but **does not provide authentication**. For users to log in with GitHub, you must still configure the GitHub Auth provider and a Sign-In Resolver.

Example org provider configuration:

```yaml
catalog:
  providers:
    githubOrg:
      - id: production
        githubUrl: https://github.com
        orgs:
          - acme
        schedule:
          initialDelay: { seconds: 30 }
          frequency: { hours: 1 }
          timeout: { minutes: 50 }
```

The backend must install @backstage/plugin-catalog-backend-module-github-org and register it in the backend:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github-org'));
```

The provider can sync users/teams and membership relations. The id should be stable; changing the provider ID can leave old entities orphaned or cause conflicts. Grant appropriate GitHub permissions and verify the organization scope accessible by the credentials.

### 7.3. Microsoft Entra ID / Microsoft Graph Provider

If the organization uses Microsoft 365 and Entra ID as its primary directory, you can use the Microsoft Graph Org provider to sync Users and Groups:

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-msgraph
```

Simplified example configuration:

```yaml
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
```

The provider must be configured with Azure credentials via a supported method such as Managed Identity or App Registration and granted appropriate Graph permissions. The filter example above is illustrative; the organization should adjust it for the actual Groups and Users the portal needs to display.

Like the GitHub Org provider, the Microsoft Graph provider only syncs org data into the Catalog. It does not replace the Microsoft Auth provider or an OIDC sign-in resolver.

### 7.4. When an Org Source Has No Built-in Provider

You can write a custom entity provider to read an HR API or internal directory system. The provider should:

- Use a stable ID to generate metadata.name and annotations linking external accounts.
- Fetch only Users/Groups permitted to appear in the Catalog.
- Sync active/inactive status and memberships when changes occur.
- Handle entity deletion or transfer systematically, avoiding accidental deletion of data managed by other providers.
- Not bring sensitive details like national ID numbers, birthdates, or unnecessary personal data into the Catalog.

If a User has multiple external accounts, multiple annotations can be stored for resolvers or integrations, but clearly define which provider each annotation belongs to and ensure no ambiguous mappings are created.

## 8. Safe Mapping Rules

### 8.1. Prefer Stable Identifiers

The practical order of preference is usually:

1. Immutable ID issued by the IdP with clear scoping, e.g., GitHub numeric ID or Entra object ID combined with tenant.
2. OIDC issuer and subject if the issuer is trusted and subject is unique within the issuer.
3. Verified corporate email, if the organization guarantees uniqueness and non-reuse.
4. Username/local part only when the organization enforces strict naming rules and domain control.

Do not use display name as a mapping key because multiple people can share the same name and users can change their names.

### 8.2. One External Identity Maps to Exactly One Backstage Identity

If a person logs in using multiple providers, the resolvers must return the **same Backstage user identity** for that same individual. For example, both Jane's GitHub and Microsoft logins should map to user:default/jane-doe.

If two providers produce two different User identities for the same person, ownership, history, and features relying on user references become fragmented. Conversely, if two different people map to the same User, one may inherit ownership or permissions that do not belong to them.

Backstage allows multiple providers to support sign-in, but this increases complexity and account hijacking risk. For most organizations, a single primary sign-in method is easier to govern. If multiple providers exist, verify that they map consistently and that no weaker login path can be used to hijack another provider's identity.

### 8.3. Do Not Arbitrarily Bypass User Entity Checks

Some resolvers offer the dangerouslyAllowSignInWithoutUserInCatalog option. This skips confirming that a User entity exists in the Catalog. While useful in certain specialized setups, in production it risks allowing un-onboarded users to sign in and causing ownership/permissions to behave unexpectedly.

If you do not use the Catalog as a user allow-list, the resolver must independently verify the signing-in user against another trusted source, such as corporate domain, tenant, authorized groups, or employee status. Never enable this option merely to work around a User not found error.

### 8.4. Separate Authentication and Authorization

Authentication verifies who the user is. Authorization determines what they are allowed to do. Having the resolver map Jane to user:default/jane-doe does not automatically allow Jane to deploy to production or read secrets.

Actual permissions can depend on:

- The Backstage Permission Framework and installed policies.
- Ownership claims or Group relations used by plugins.
- Repository, cloud, CI/CD, and API permissions in target systems.
- Roles and additional conditions such as environment, service status, or approvals.

Specifically, Catalog spec.owner is ownership metadata for visibility and routing responsibility. It is not an ACL replacing target system controls.

## 9. User Lifecycle and Organizational Changes

A solid identity model must also handle post-onboarding changes:

| Event | Source Data to Update | Expected Behavior in Backstage |
| --- | --- | --- |
| New hire joins | Create account and membership in IdP/HR. | Provider syncs User/Group; resolver finds User upon login. |
| Name or email change | Update profile while preserving stable identifier ID. | User entity is updated; resolver still maps to the same identity. |
| Team transfer | Update membership in source of truth. | memberOf/Group relations sync; group-based ownership updates per new data. |
| Account locked or employee leaves | Disable account and revoke sessions/credentials at IdP. | User cannot perform new sign-ins; non-Backstage access revoked per process. |
| Changing IdP | Define mapping from old account to new identifier. | New resolver still maps to the same Backstage User entity if it's the same person. |
| Group rename or restructuring | Update Group references, parent/children, and entity owners. | Catalog reflects new memberships/ownership; handle legacy refs systematically. |

Do not delete a User entity simply because an external account temporarily fails to log in. Distinguish locked accounts, deleted accounts, departed employees, and sync errors. Some organizations retain User entities in a historical state to preserve service ownership trails while blocking sign-in at the IdP.

## 10. Troubleshooting Common Errors

| Symptom | Possible Cause | How to Check / Fix |
| --- | --- | --- |
| OAuth login succeeds but reports User not found | Resolver requires a User entity, but the Catalog lacks a matching one. | Check User/Group sync provider, entity reference, annotations, and profile email. |
| Reports provider is not configured for sign-in | signIn.resolvers not configured or misconfigured. | Check auth.providers.<provider>.<environment>.signIn.resolvers and run yarn backstage-cli config:check --strict. |
| Email resolver cannot find User | IdP email differs from spec.profile.email, unverified, or uses alias. | Check source profile and spec.profile.email; consider mapping by stable ID. |
| Two external accounts log into the same User | Resolver uses non-unique email/local part or unrestricted domain. | Audit resolvers, check IDs, issuer/domain, and Catalog data; close ambiguous paths. |
| One person has two Backstage identities | Providers use different resolvers or inconsistent metadata. | Standardize one entity reference for that person and ensure all resolvers map to it. |
| Group membership is incorrect | Provider isn't syncing teams/groups or member mapping is wrong. | Check source of truth, provider filters, spec.memberOf, spec.members, and sync schedule. |
| GitHub Org provider runs but login fails | Org provider only imports Users/Groups, does not provide auth. | Install and configure the GitHub Auth provider with a sign-in resolver separately. |
| User entity exists but still cannot sign in | Resolver looks up wrong annotation or auth profile lacks needed data. | Check exact provider-specific resolver, annotation key/value, and Auth backend logs. |
| Departed user can still access portal | IdP hasn't locked account, session remains valid, or resolver doesn't check status. | Revoke sessions/credentials at IdP; check session policy and deprovisioning flow. |
| Guest identity appears in production | Sign-in page or auth backend still has Guest provider enabled. | Remove Guest sign-in from production and configure an enterprise provider. |

## 11. Practice Lab: Mapping a GitHub Account to a User Entity

### Problem Statement

Acme organization uses the GitHub organization acme to manage source code and wants engineers to sign in to Backstage using GitHub. The Catalog needs to display Users, Groups, and service ownership.

Design a configuration such that:

- The GitHub Org provider syncs users/teams into the Catalog.
- Each User has an annotation containing a stable GitHub user ID.
- The GitHub Auth provider authenticates users.
- The Sign-In Resolver maps GitHub accounts to the correct User entity.
- Users outside the organization or lacking a User mapping are not automatically issued an identity.

### Step 1. Declare a Sample User Entity

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jane-doe
  annotations:
    github.com/user-id: "12345678"
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@acme.org
  memberOf:
    - team-platform
```

In an actual deployment, this User entity should be generated by the GitHub Org provider or authoritative org source—do not manually enter duplicates if a provider already manages it.

### Step 2. Configure the GitHub Org Provider

Install @backstage/plugin-catalog-backend-module-github-org, register the module in the backend, and configure the acme organization, a stable provider ID, and a sync schedule. Grant organization, user, team, and membership read permissions to the GitHub App or appropriate credentials.

### Step 3. Configure the GitHub Auth Provider

Create an OAuth App or configure the provider per the GitHub Auth guide. Provide clientId and clientSecret via environment variables or a secret store; never commit credentials to the repository.

### Step 4. Configure the Sign-In Resolver

```yaml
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
```

The resolver must match the annotation generated by the provider. Confirm the actual annotation in the User entity after the first sync; do not assume username or email serves as a substitute key for user ID.

### Step 5. Verify the Login Flow

1. Confirm Jane appears in the Catalog under user:default/jane-doe.
2. Check that the github.com/user-id annotation matches the ID supplied by GitHub.
3. Verify team-platform exists and the User has membership.
4. Log in using Jane's GitHub account.
5. Confirm the resolver returns the expected Backstage user identity.
6. Check ownership of entities assigned to team-platform.
7. Try an account outside the organization or without a User mapping and confirm it is rejected.

### Completion Criteria

- [ ] Distinguish between GitHub Org provider and GitHub Auth provider.
- [ ] User entity has a stable entity reference and ID annotation.
- [ ] Group entities and memberships sync properly.
- [ ] Sign-In Resolver maps external accounts to the right User.
- [ ] Guest provider is not used in production.
- [ ] Invalid or unauthorized accounts are rejected.
- [ ] Ownership and access permissions are verified separately.

### Self-Check Questions

**1. Is a User entity a Backstage login account?**

No. A User entity is a user profile in the Catalog. Login accounts reside in the external identity provider; the resolver maps that account to a Backstage identity.

**2. Does the GitHub Org provider allow users to log in?**

No. This provider syncs Users/Groups from a GitHub organization into the Catalog. To log in with GitHub, you must separately configure the GitHub Auth provider and a sign-in resolver.

**3. Why shouldn't you map solely by display name?**

Display names are not unique and can change. Using a stable ID or verified email from a trusted source reduces the risk of mis-assigning identities.

**4. Does spec.memberOf grant deployment permissions?**

No. It describes membership in the Catalog. Deployment permissions must be checked by Backstage permission policies and CI/CD/cloud systems.

**5. Can login be allowed if a User entity does not yet exist?**

You can implement a custom resolver or an option bypassing the Catalog check, but you must independently verify the user via a trusted source. Skipping User entities in production can cause onboarding and permission inaccuracies.

## References

- [Backstage — Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/): Backstage user identity, ownership references, built-in/custom resolvers, and signing in without a User entity.
- [Backstage — Authentication](https://backstage.io/docs/auth/): Authentication Providers, sign-in, and access delegation.
- [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/): User and Group entities, profiles, and membership.
- [Backstage — GitHub Organizational Data](https://backstage.io/docs/integrations/github/org/): syncing Users/Groups from a GitHub organization and provider configuration.
- [Backstage — Microsoft Entra Tenant Data](https://backstage.io/docs/integrations/azure/org/): syncing Users/Groups from Microsoft Graph.
- [Backstage — Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/): sign-in resolver errors, User not found, and configuration checks.
- [Backstage — Entity References](https://backstage.io/docs/features/software-catalog/references/): how entities are identified and referenced.

## Conclusion

**User entity**, **external account**, and **Backstage user identity** are three related data layers with distinct roles. Users/Groups in the Catalog describe people and organizational structure; the Authentication Provider authenticates external accounts; the Sign-In Resolver maps authentication results into a Backstage user identity with ownership references. For DEVOPS_BACKSTAGE, syncing Users/Groups from a source of truth, using stable identifiers, and configuring controlled resolvers allow the portal to display accurate ownership, support onboarding, and safeguard access throughout the employee lifecycle.
