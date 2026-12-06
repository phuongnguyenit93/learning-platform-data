# Mapping Login Identities to Canonical Entity References in Backstage

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain why successfully authenticating with an Identity Provider is not sufficient on its own to identify a user in Backstage.
2. Distinguish **external identity**, **User entity**, **userEntityRef**, and **ownershipEntityRefs**.
3. Describe how a sign-in resolver maps a login profile to a canonical entity reference of the form `user:namespace/name`.
4. Design User and Group metadata in the Software Catalog to link accounts, profiles, and memberships.
5. Select resolvers based on stable identifiers, handle missing or duplicate data, and avoid mis-mapping accounts.
6. Understand how identity and ownership claims are used in permission policies, plugins, Software Templates, and portal experiences.

> **DEVOPS_BACKSTAGE Context:** The portal combines the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience, while integrating DevOps tools, identity management, and secure deployments. Accurate identity mapping enables Backstage to recognize who is signed in, which groups they belong to, and which resources they can be evaluated for permissions on.

## 1. Why Is Identity Mapping Necessary?

A person may sign in through GitHub, Microsoft Entra ID, Google, Okta, or an internal SSO system. Each provider represents users differently:

- GitHub has a user ID and username.
- OIDC providers typically return issuer and subject (`iss`, `sub`), along with claims such as email, name, or groups.
- SAML/SSO may return a NameID, employee ID, email, and organizational attributes.
- An internal identity proxy may provide a username or an employee code.

Backstage requires a unified identity to associate the user with a User entity in the Software Catalog, service-owning groups, and portal permission policies. Therefore, after the provider authenticates the user, Backstage must **map the external identity to an internal entity reference**.

General flow:

```mermaid
flowchart TD
    U[User] --> IDP[Identity Provider / SSO]
    IDP --> PROFILE[External profile and identifier]
    PROFILE --> RESOLVER[Backstage sign-in resolver]
    RESOLVER --> MATCH[Look up User entity in Catalog]
    MATCH --> USERREF[Canonical userEntityRef]
    MATCH --> GROUPS[Membership and ownership refs]
    USERREF --> TOKEN[Backstage user identity]
    GROUPS --> TOKEN
    TOKEN --> PORTAL[Frontend and backend plugins]
    TOKEN --> POLICY[Permission policies]
```

For example, GitHub may authenticate an account with username `jane-doe`, while the Catalog uses User entity `user:default/jane.doe`. The resolver bridges the two systems and returns a Backstage identity. The external username does not need to match the entity name in the Catalog; what matters is that the linking rule is stable, unique, and controlled by the organization.

**Authentication** answers "has this person successfully proven their identity to the provider?". **Identity resolution** answers "which User entity in Backstage does this person correspond to?". **Authorization** answers "is this identity allowed to perform a specific action?". These are three related steps with distinct responsibilities.

## 2. Components of a Backstage Identity

A Backstage user identity consists of two key parts:

| Component | Meaning | Example |
| --- | --- | --- |
| `userEntityRef` | Unique entity reference of the signed-in user | `user:default/jane.doe` |
| `ownershipEntityRefs` | Set of entity references representing the user and verified groups/ownership | `user:default/jane.doe`, `group:default/platform-engineering` |

### 2.1. userEntityRef

`userEntityRef` uniquely identifies a User within the Catalog's namespace. A full entity reference has the form:

```text
<kind>:<namespace>/<name>
```

Examples:

- `user:default/jane.doe`
- `user:engineering/alex.nguyen`
- `group:default/platform-engineering`

For a login identity, `kind` is typically `user`. The default namespace is usually `default`, though an organization may use other namespaces if its Catalog model is designed that way.

Always use **full entity references**. Shorthand forms such as `jane`, `user:jane`, or just `platform-engineering` omit the explicit kind and namespace; they easily cause ambiguity when multiple groups or namespaces exist.

Having a corresponding User entity in the Catalog is recommended to store profile details, membership relations, and data for plugins. However, some resolvers or deployments allow issuing an identity even without a User entity; this approach requires dedicated security controls and should not be considered the default choice.

### 2.2. ownershipEntityRefs

`ownershipEntityRefs` is the set of entity references Backstage attaches to a user to represent ownership. This set typically includes:

- The signed-in user's own User entity.
- The Groups that the User is directly a member of in the Catalog.
- Additional entities if the organization intentionally implements custom ownership rules.

Example:

```text
userEntityRef:
  user:default/jane.doe

ownershipEntityRefs:
  - user:default/jane.doe
  - group:default/platform-engineering
  - group:default/on-call
```

If a Component has `spec.owner: group:default/platform-engineering`, Jane's identity can be recognized as holding ownership of that Component through the group claim, depending on the active permission rules.

Ownership claims do not necessarily apply only to the `ownedBy` relation; an organization can use similar claims for rules such as maintainer or operator. Exact semantics are determined by permission policies and plugins.

### 2.3. Identity Tokens and Backend Differences

A Backstage token is a JWT used to identify the user across the Backstage ecosystem.

- The User entity reference is placed in the `sub` claim.
- In the legacy backend system, ownership references were placed in the custom `ent` claim.
- In the new backend system, ownership information is served via the auth backend's User Info API and accessed through `UserInfoService`.

Therefore, do not write new plugins assuming every backend reads `ent` directly from the JWT. Use the API/service appropriate for the backend system and Backstage version your project deploys.

When a resolver calls `ctx.issueToken`, Backstage normalizes entity references in `sub` and `ent` into canonical form; duplicate values in `ent` are removed. If `ent` is omitted, the ownership claim defaults to containing `sub` itself.

## 3. User and Group Entities in the Software Catalog

An identity resolver can only map reliably when the organization has a clear User and Group model, or a verified alternative data source.

### 3.1. User Entity

Example of a User entity:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jane.doe
  annotations:
    github.com/user-id: "12345678"
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@example.com
  memberOf:
    - group:default/platform-engineering
    - group:default/on-call
```

Important fields:

- `metadata.name`: entity name in the Catalog, used to form `userEntityRef`.
- `metadata.annotations`: place to store keys mapping to external systems, such as GitHub user ID or an IdP identifier.
- `spec.profile`: display information such as display name, email, and avatar.
- `spec.memberOf`: Groups of which the User is directly a member.

`spec.memberOf` is a list of direct memberships; this field must be present and can be an empty list. Do not confuse the display email in `spec.profile` with an immutable identifier key. Emails can change, have aliases, or be reused under the source system's policies.

### 3.2. Group Entity

Example Group:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-engineering
spec:
  type: team
  profile:
    displayName: Platform Engineering
    email: platform@example.com
  children: []
```

A Group can represent a team, business unit, or functional group. `spec.children` describes direct child groups and must be present; `spec.members` can be used to declare Users directly belonging to the Group.

The organization must align on how membership is managed. For example, if the IdP is the source of truth, the provider syncs membership to the Catalog; do not allow users to self-declare groups in their login profile without verification.

### 3.3. Membership Relations

Backstage creates corresponding relations from descriptors:

| Declaration | Formed Relation |
| --- | --- |
| User `spec.memberOf: group:default/platform-engineering` | User `memberOf` Group |
| Group `spec.members: [user:default/jane.doe]` | Group `hasMember` User |
| Group `spec.parent` / `spec.children` | Hierarchy relations `childOf` / `parentOf` |

Typically, select a single source of truth for membership and configure providers/descriptors consistently. Avoid having Users and Groups synced from two different sources with conflicting member data.

## 4. Sign-In Resolver: The Bridge Between IdP and Catalog

### 4.1. What Does a Resolver Do?

A sign-in resolver is a function configured for an auth provider. After the provider authenticates the user, the resolver receives the login result along with a context containing helpers to look up Users and issue tokens.

The resolver is responsible for:

1. Reading trusted identifying information from the login result.
2. Checking conditions for the account to be allowed portal access.
3. Finding the matching User entity in the Catalog or an approved identity system.
4. Producing a canonical `userEntityRef`.
5. Computing `ownershipEntityRefs` from the User and memberships.
6. Issuing a Backstage identity token.

Backstage does not automatically select a default resolver suitable for every organization. In current auth backend versions, sign-in resolvers must be explicitly configured. This enables each organization to decide precisely how an external account binds to an internal User entity.

### 4.2. Resolver vs. Profile Transform

These two extension points are often confused:

| Component | Responsibility |
| --- | --- |
| Profile transform | Validates and transforms profile fields returned by the IdP, e.g., display name, email, avatar |
| Sign-in resolver | Decides which User entity corresponds to the account and issues the Backstage identity |
| Permission policy | Decides whether an identity is allowed to perform a specific action |

A profile transform can normalize profiles for display and perform validation. However, changing a display name or email in a profile does not determine `userEntityRef`; that responsibility belongs to the sign-in resolver.

### 4.3. Configuring Providers and Resolvers

Example GitHub provider configuration:

```yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: YOUR_GITHUB_CLIENT_ID
        clientSecret: YOUR_GITHUB_CLIENT_SECRET
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
```

This configuration assumes the backend has installed the GitHub auth provider module and the frontend has a sign-in page using the GitHub provider. Actual secrets must be supplied from a secret manager or environment variables per deployment processes.

The `userIdMatchingUserEntityAnnotation` resolver finds the User entity whose `github.com/user-id` annotation matches the authenticated GitHub user ID. This is a safer mapping than relying on username, because GitHub usernames can change and later be claimed by someone else.

### 4.4. Common Built-in Resolvers

Available built-in resolvers vary depending on the auth provider:

| Resolver | Matching Rule | When Appropriate | Risks to Consider |
| --- | --- | --- | --- |
| `userIdMatchingUserEntityAnnotation` | Immutable GitHub ID with `github.com/user-id` annotation | GitHub/GitHub Enterprise | Requires accurate annotation sync |
| `emailMatchingUserEntityProfileEmail` | Provider email with `User.spec.profile.email` | Email verified by IdP and controlled by org | Emails can change or have aliases |
| `emailLocalPartMatchingUserEntityName` | Part before `@` of email with `metadata.name` | Uniform username/email conventions | Can collide across domains; restrict domains |
| `usernameMatchingUserEntityName` | External username with User entity name | Only when usernames are guaranteed stable | Usernames can change or be reused; deprecated by some providers |

If using an email resolver, ensure the provider only allows the intended group of users and that emails are verified or issued from a trusted org source. Having a User in the Catalog with an email matching the login email does not prove the logged-in user owns that email.

With a local-part resolver, configure `allowedDomains` to restrict which domains are permitted to sign in. Example:

```yaml
signIn:
  resolvers:
    - resolver: emailLocalPartMatchingUserEntityName
      allowedDomains:
        - example.com
```

Do not use a local part like `alex` as a unique key if the organization has multiple domains, contractors, or accounts that could collide in name.

## 5. Choosing a Stable Mapping Key

### 5.1. Order of Priority When Selecting a Key

When designing identity mapping, prioritize:

1. **Immutable subject/ID issued by the IdP:** e.g., a stable OIDC subject within an issuer or a GitHub numeric user ID.
2. **Managed employee ID / organizational identifier:** use only if the system guarantees uniqueness, non-reuse, and lifecycle governance.
3. **Verified and governed email:** use when the provider guarantees the email belongs to the logged-in user and the organization has processes for aliases/address changes.
4. **Username:** use only if no better key is available and the organization guarantees immutability and non-reuse.

An external identifier may only be unique within a single issuer or tenant. With OIDC, treat the issuer and subject pair (`iss`, `sub`) as the provider-scoped key rather than assuming `sub` is identical across providers.

### 5.2. Storing External Keys in Annotations

Example of a User mapped from an internal SSO system:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: alex.nguyen
  annotations:
    sso.example.com/subject-id: "00u8abc123xyz"
spec:
  profile:
    displayName: Alex Nguyen
    email: alex.nguyen@example.com
  memberOf:
    - group:default/platform-engineering
```

Annotations should follow organizational naming conventions, use a namespace belonging to a domain the organization controls, and be documented as to the source of the value. Do not store access tokens, refresh tokens, passwords, or private keys in annotations.

### 5.3. Do Not Map by Display Name

The following values are unsuitable as unique identity keys:

- Display names like `Jane Doe`.
- Full names with diacritics or varying spellings across systems.
- Unverified emails.
- Usernames that can change or be reused.
- Group display names like `Platform Team`.

Display names can be used for presentation in the portal. Mapping keys must rely on unique identifiers from an authoritative source.

## 6. Customizing a Resolver When Built-in Rules Are Insufficient

If the IdP returns a custom key that needs to match an internal annotation, you can write a custom sign-in resolver. The example below illustrates **the callback logic portion**, not the complete provider/module setup.

```ts
import { stringifyEntityRef } from '@backstage/catalog-model';

// Pseudocode inside an auth provider's signInResolver:
async function signInResolver(info, ctx) {
  // Retrieve the immutable ID from the provider-authenticated result.
  // Exact field name depends on the provider and authenticator.
  const providerUserId = info.result.fullProfile.id;

  if (!providerUserId) {
    throw new Error('Identity provider did not return a stable user ID');
  }

  // Find the matching User in the Catalog via the synced annotation.
  const { entity } = await ctx.findCatalogUser({
    annotations: {
      'sso.example.com/subject-id': String(providerUserId),
    },
  });

  // Resolve ownership refs according to Catalog-verified memberships.
  const { ownershipEntityRefs } =
    await ctx.resolveOwnershipEntityRefs(entity);

  // Issue identity with the canonical entity reference.
  return ctx.issueToken({
    claims: {
      sub: stringifyEntityRef(entity),
      ent: ownershipEntityRefs,
    },
  });
}
```

Key takeaways:

- `info.result.fullProfile.id` is only an illustrative field name; use the actual field returned by your provider/authenticator.
- `ctx.findCatalogUser` looks up a User entity by entity reference, annotation, or appropriate filter.
- `ctx.resolveOwnershipEntityRefs` defaults to including the User itself and Groups connected via direct `memberOf` relations.
- `stringifyEntityRef` produces the entity reference in canonical format.
- `ctx.issueToken` issues the Backstage identity token.
- If no User is found or the ID is invalid, the resolver should reject sign-in and log an investigable error; never fabricate a privileged identity from arbitrary input strings.

When full control over ownership is needed, you can compute memberships from another trusted source or filter Groups before issuing tokens. Ensure any generated entity references remain full, valid, and auditable.

### 6.1. Direct Membership vs. Transitive Membership

By default, `ctx.resolveOwnershipEntityRefs` relies on the User entity and the Groups to which the User has direct `memberOf` relations. If an organization has nested group structures, such as:

```text
user:default/jane.doe
  memberOf -> group:default/platform-engineering
  group:default/platform-engineering
    childOf -> group:default/engineering
```

Do not assume the resolver automatically adds all parent groups into ownership claims. If a policy requires transitive membership, explicitly design the calculation with cycle detection, scope limits, and verification against the source of truth. You can either maintain verified effective memberships in the User entity or implement appropriate resolver logic.

## 7. Multiple Auth Providers Must Converge to One Identity

A Backstage instance can support multiple sign-in methods, such as GitHub and Microsoft Entra ID. If one person can use both methods, both resolvers must return the **same `userEntityRef`**.

Example:

| Provider | External Identifier | Annotation / User Match | Result |
| --- | --- | --- | --- |
| GitHub | ID `12345678` | `github.com/user-id: "12345678"` | `user:default/jane.doe` |
| Entra ID | Object ID `a1b2...` | `graph.microsoft.com/user-id: "a1b2..."` | `user:default/jane.doe` |
| OIDC SSO | Subject in corporate issuer | `sso.example.com/subject-id` | `user:default/jane.doe` |

Resolvers must be intentionally configured. Multiple resolvers or multiple providers must not be used as an arbitrary fallback chain without clear rules. If a person is permitted to sign in through multiple providers, verify that they do not generate two distinct User identities and cannot be exploited to take over an account.

A provider can declare multiple resolvers in order; subsequent resolvers are only attempted when the preceding resolver throws a `NotFoundError`. Do not treat authentication failures or system errors as signals to fall back to another identity.

## 8. Ownership Claims Do Not Replace Authorization

This is a critical boundary in DEVOPS_BACKSTAGE.

`ownershipEntityRefs` helps Backstage determine which User/Groups a user is associated with. However, **holding an ownership claim does not automatically grant permission to do everything**.

For example:

- A User is a member of `group:default/platform-engineering`.
- Component `payment-api` has `spec.owner: group:default/platform-engineering`.
- The portal can display that Jane belongs to the Component's owning team.
- The permission policy must still decide whether Jane is allowed to unregister an entity, run a template, read sensitive data, or perform a specific action.
- CI/CD, Git, and cloud systems must still enforce their own permissions.

In the new backend system, permission policies can use `UserInfoService` to retrieve `ownershipEntityRefs` from credentials, and combine them with Catalog conditional rules like `isEntityOwner`.

Separation of responsibilities diagram:

```mermaid
flowchart LR
    IDP[IdP authenticates account] --> RES[Sign-in resolver]
    RES --> ID[Backstage identity]
    ID --> OWN[Ownership references]
    ID --> API[Backend request credentials]
    OWN --> POLICY[Permission policy]
    API --> POLICY
    POLICY -->|Allow / Deny / Conditional| ACTION[Plugin action]
    ACTION --> EXT[Git / CI / Cloud API]
    EXT --> EXTACL[Target system permissions]
```

Do not use `spec.owner` as a direct runtime permission-granting mechanism. Catalog ownership is metadata about accountability; authorization must be enforced in the permission framework and target systems.

## 9. When There Is No User Entity in the Catalog

Backstage can be configured to allow sign-in without requiring a User entity to exist in the Catalog, though this carries risks.

When bypassing Catalog lookup:

- The resolver must independently verify that the signed-in user is within the permitted scope.
- There must be a way to generate a stable `userEntityRef`.
- Ownership claims must be determined from a trusted source; typically at least including the User itself.
- Plugins that depend on a User entity in the Catalog may not work as expected.
- Permission policies may not receive Group context as they would with User/Group entities.

The `dangerouslyAllowSignInWithoutUserInCatalog` option can skip the Catalog User existence check for certain built-in resolvers. Backstage documentation warns that enabling this option in production may allow un-onboarded users to log in and cause permission behavior to diverge from expectations. Never enable it merely to hide missing User/Group errors; fix the identity source or implement a controlled resolver.

The Guest provider is a convenient tool for local development where everyone shares one guest identity. It is not suitable as a production user identification mechanism.

## 10. Identity Lifecycle and Organizational Sync

Correct mapping at login time is only one part of the picture. User and Group data must keep pace with organizational changes:

| Event | Required Update | Impact if Missed |
| --- | --- | --- |
| New hire | Create User entity, sync ID and membership before granting access | Resolver cannot find User |
| Employee renames/changes email | Update profile while keeping stable identifier key | Email-based resolvers may fail to match |
| Employee changes teams | Update `spec.memberOf` from source of truth | Old ownership claims may persist until token re-issuance |
| Employee leaves company | Revoke account at IdP, remove memberships, handle sessions and User entity per policy | Old account may retain access |
| Group renamed | Keep or migrate entity reference per plan | Component owners and memberships may break |
| Sync provider fails | Alert and restore pipeline | Stale User/Group data persists |

The Backstage auth backend can verify User entity existence on token refresh. When a User is deleted from the Catalog, refresh can be rejected and the session revoked under default configuration. However, previously issued tokens may remain valid until expiration; token lifetimes and revocation mechanisms must be considered in lifecycle design.

For departing personnel, revoke access at the IdP, invalidate sessions via auth mechanisms, update memberships, and audit related service credentials/offline access. Deleting a User from the Catalog does not replace the full deprovisioning process.

## 11. Diagnosing Identity Mapping Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Provider login succeeds but reports unable to resolve user | Missing resolver or resolver cannot find User | Check `auth.providers.*.signIn.resolvers` and User entity |
| Reports provider is not configured for sign-in | Provider only enables access delegation or lacks resolver | Check provider sign-in configuration |
| Email resolver fails to find User | IdP email differs from `spec.profile.email`, alias, or not synced | Compare verified email with User entity |
| Two people log into the same User | Mapping by local part/display name collides | Check unique keys and annotations |
| One person has two User identities | Providers use different resolvers | Ensure all providers map to a single User entity |
| Username change breaks login | Resolver relies on mutable username | Switch to immutable ID and sync annotation |
| User logs in but cannot see team services | Group membership missing or not synced | Check `spec.memberOf`, Group entity, and ownership claims |
| Permissions do not reflect membership | Token/session not refreshed or policy ignores ownership refs | Check `UserInfoService`, policy, and token lifecycle |
| User rejected despite having Catalog entity | Wrong annotation, wrong namespace, or mismatched provider ID | Check full entity ref and annotation match |
| Resolver unexpectedly falls back to another account | Multiple resolvers/providers poorly designed | Check resolver order and `NotFoundError` conditions |

When troubleshooting, trace in order:

1. Did the provider successfully authenticate the account?
2. Which stable identifier does the provider result contain?
3. Which resolver is configured and executing?
4. Does the Catalog have the right User entity and annotation?
5. Which `sub` does the resolver issue?
6. Which User/Groups do the ownership refs contain?
7. Does the permission policy use those claims correctly?

## 12. Practice Lab: Mapping SSO and GitHub to One User Entity

**Context:** A company offers two ways to log into the developer portal: GitHub for engineering teams and internal SSO for all employees. Some individuals may use both. The Catalog already syncs Users and Groups from an internal directory.

**Tasks:**

1. Choose one canonical User entity for Jane Doe and identify `userEntityRef`.
2. Write a User descriptor containing `spec.profile`, `spec.memberOf`, and annotations for both an immutable GitHub ID and an SSO subject ID.
3. Write a Group descriptor for `platform-engineering` showing direct membership.
4. Select appropriate resolvers for GitHub and SSO; explain why display names or unverified emails are not used.
5. Describe the resulting `userEntityRef` and `ownershipEntityRefs` after Jane signs in through each provider.
6. If Jane transfers to the `developer-experience` group, identify which data must be updated and when the new identity reflects the new membership.
7. Design a permission policy allowing only a Component's owner to perform an unregister operation; explain the role of `UserInfoService`.
8. Simulate these scenarios: missing annotation, two Users sharing an email, provider returning an unverified email, Group not yet synced, and User deleted from the Catalog.
9. Propose a deprovisioning workflow when Jane leaves the company.

Note template:

```markdown
# Identity mapping design

Canonical User:
- Entity ref: ...
- Catalog source of truth: ...
- Stable external identifiers: ...

| Provider | External key | Resolver | Matched User entity |
| --- | --- | --- | --- |
| GitHub | ... | ... | ... |
| SSO / OIDC | ... | ... | ... |

Catalog membership:
- Direct groups: ...
- Ownership refs: ...
- Group sync source: ...

Authorization:
- Permission: ...
- Ownership rule: ...
- UserInfoService: ...
- Target system permissions: ...

Lifecycle:
- New user onboarding: ...
- Group change: ...
- Provider/account deprovisioning: ...
- Session/token revocation: ...
```

### Self-Assessment Criteria

- Every provider for the same person returns the same User entity reference.
- Entity references include kind, namespace, and name.
- Linking keys rely on stable identifiers or verified emails.
- User and Group metadata have a clear update source.
- Direct and transitive memberships are distinguished.
- Ownership claims are not confused with actual access permissions.
- Clear handling exists for nonexistent Users, duplicate data, or departing employees.

## 13. Connecting to DEVOPS_BACKSTAGE Capabilities

Identity mapping underpins self-service experiences:

- **Software Catalog:** identifies Users, Groups, and teams owning Components.
- **Software Templates:** identifies who is scaffolding a service, populates user info, and restricts which groups can run templates.
- **TechDocs:** enforces view permissions on documentation or related resources if the deployment has corresponding policies.
- **DevOps Plugins:** identifies the requesting user, passes appropriate identity to backends, and enforces permissions.
- **Permission framework:** uses ownership references to evaluate conditions on entities.
- **Secure operations:** revokes accounts, updates memberships, and controls sessions when personnel change.

When designing identities, treat the User entity reference as the user's stable internal Backstage identifier; treat external IDs as linking keys to IdPs; treat ownership references as verified relationships; and treat permission policies as the authority deciding allowed actions.

## References

Official Backstage documentation:

- [Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/): identity model, built-in resolvers, custom resolvers, and ownership resolution.
- [Authentication in Backstage](https://backstage.io/docs/auth/): auth provider setup, sign-in page, and access delegation.
- [GitHub Authentication Provider](https://backstage.io/docs/auth/github/provider/): GitHub provider and immutable user ID-based resolver.
- [Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/): User, Group, profile, and membership fields.
- [Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/): using `UserInfoService` and ownership claims in permission policies.
- [Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/): common provider and sign-in resolver errors.
