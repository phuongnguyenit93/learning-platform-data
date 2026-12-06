# Modeling Users and Groups in the Backstage Software Catalog

## 1. Learning Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage is used to build a developer portal, combining the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a self-service experience. For the Catalog to accurately reflect who develops, operates, and is responsible for software, people and working groups must be modeled using two key entity kinds: **User** and **Group**.

Users and Groups are not just for displaying people's names and team names. They are entities with identifiers, membership relations, and ownership links to Components, APIs, Resources, Systems, or Domains. This data can also be used in sign-in workflows and the permission framework, if the application configures the corresponding mechanisms.

After this lesson, learners will be able to:

- Distinguish between Catalog Users, Groups, authentication identities, and authorization.
- Write descriptors for Users and Groups.
- Model membership, child groups, and owner relations.
- Synchronize organization data from an identity provider or external data source.
- Link login identities to User entities in the Catalog.
- Safely manage organizational changes, offboarded users, and identity data.

## 2. Distinguishing Users, Groups, and Authentication Identities

### User entity

A **User** represents a person in the organization from the Software Catalog perspective. A User entity can contain a display name, work email, avatar, and Group membership relations. A User is referenced in the Catalog by an entity reference, for example `user:default/alice.nguyen`.

### Group entity

A **Group** represents an organizational unit or collaborative group, such as Platform Engineering, SRE, Payments Team, or Developer Experience. A Group can have Users and child Groups as members, allowing the Catalog to represent organizational structure.

### Authentication identity

An authentication identity is produced by a login system, such as Microsoft Entra ID, Okta, GitHub, or another identity provider. The provider verifies the user and returns identity/session information to Backstage. Backstage needs to map that identity to a User entity in the Catalog via a **sign-in resolver**.

### Authorization

Authorization determines which actions a user is permitted to perform, such as viewing an entity, creating from a template, modifying a catalog location, or administering plugins. Being a member of a Group does not automatically grant all permissions to that Group. Permissions must be configured using the permission framework, policies, and application rules.

| Concept | Question Answered | Example |
| --- | --- | --- |
| User entity | Who is this person in the Catalog? | `user:default/alice.nguyen` |
| Group entity | Which group does this person belong to? | `group:default/platform-engineering` |
| Authentication identity | How did the user prove their identity? | Authenticated Entra ID or GitHub account |
| Sign-in resolver | Which User entity corresponds to the external identity? | Mapping verified subject/email to a User entity |
| Authorization | What is the user allowed to do? | Allowed to create from a template or view a set of entities |

A person may have multiple profile records or accounts in external systems, but in the Catalog a stable User identifier following organizational conventions is needed. Do not use login tokens, passwords, or session IDs as `metadata.name`.

## 3. User Entity Model

A User descriptor typically uses `kind: User`. Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: alice.nguyen
  namespace: default
spec:
  profile:
    displayName: Alice Nguyen
    email: alice.nguyen@example.com
    picture: https://avatars.example.com/alice-nguyen.png
  memberOf:
    - group:default/platform-engineering
~~~

Explanation:

- `kind: User` identifies the entity as a user.
- `metadata.name` is the stable identifier in the Catalog.
- `metadata.namespace` partitions identifiers; if omitted, the Catalog uses the default namespace `default`.
- `spec.profile.displayName` is the display name.
- `spec.profile.email` is the profile email.
- `spec.profile.picture` is the avatar URL if the organization permits its use.
- `spec.memberOf` represents the Groups of which the User is a member according to the descriptor.

Full entity reference:

~~~text
user:default/alice.nguyen
~~~

### User Naming Conventions

A User name should be:

- Stable and unique within the namespace.
- Based on a controlled organizational identifier, such as a username/employee handle synced from an identity source.
- Independent of display names that may change when a user changes their name.
- Free of unnecessary personal data or tokens.

For example, `alice.nguyen` can be a standard username if the identity provider guarantees uniqueness and stability. If usernames can change or be reused, choose an immutable identifier from the identity source and establish appropriate mapping rules.

## 4. Group Entity Model

A Group descriptor uses `kind: Group`. Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-engineering
  namespace: default
spec:
  type: team
  profile:
    displayName: Platform Engineering
    email: platform-engineering@example.com
    picture: https://avatars.example.com/platform-team.png
  members:
    - user:default/alice.nguyen
    - user:default/bob.tran
~~~

Important fields:

| Field | Meaning |
| --- | --- |
| `metadata.name` | Group identifier |
| `metadata.namespace` | Group namespace |
| `spec.type` | Group classification according to organizational taxonomy, e.g., `team`, `department`, `business-unit` |
| `spec.profile.displayName` | Display name |
| `spec.profile.email` | Shared contact email if applicable |
| `spec.profile.picture` | Avatar if applicable |
| `spec.members` | Users or child Groups that are members according to the descriptor model |

Entity reference:

~~~text
group:default/platform-engineering
~~~

### A Group Is Not Synonymous with a System or Domain

- **Group** describes people organization and responsibilities.
- **Domain** describes a business area.
- **System** describes a collection of software cooperating within a capability/product.

For example, the Platform Engineering Group may own the Backstage Portal System; the Group is the responsible unit, while the System is the software product the team maintains.

## 5. Membership and Group Structure

### 5.1. Users Belonging to a Group

Membership can be declared from the Group side using `spec.members`, or from the User side using `spec.memberOf`, depending on how data sources are organized and which Catalog APIs are used. The two representations describe the same membership relation from two perspectives:

~~~yaml
# Perspective from the Group
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: sre
spec:
  type: team
  profile:
    displayName: Site Reliability Engineering
  members:
    - user:default/alice.nguyen
~~~

~~~yaml
# Perspective from the User
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: alice.nguyen
spec:
  profile:
    displayName: Alice Nguyen
    email: alice.nguyen@example.com
  memberOf:
    - group:default/sre
~~~

Within an organization, choose a clear source of truth for membership and synchronization method. Avoid having two independent sources write membership without precedence rules, as data can conflict. When a provider manages Groups/Users, follow the provider's contract and Catalog version instead of manually editing synced entities.

### 5.2. Nested Groups

An organization can have parent Groups and child Groups. Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: engineering
spec:
  type: department
  profile:
    displayName: Engineering
  children:
    - group:default/platform-engineering
    - group:default/product-engineering
~~~

Child Groups can be declared with the corresponding parent relation:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-engineering
spec:
  type: team
  profile:
    displayName: Platform Engineering
  parent: group:default/engineering
  members:
    - user:default/alice.nguyen
~~~

In the Catalog, relations such as `parentOf`/`childOf` and `hasMember`/`memberOf` help represent the structure. Maintain an authoritative declaration method for each source and ensure parent/child data is consistent. Do not create Group cycles, such as Engineering being the parent of Platform Engineering while Platform Engineering is also the parent of Engineering.

### 5.3. Group Type Is an Organizational Taxonomy

The `spec.type` value is not a fixed enum list for all organizations. Teams can define `team`, `department`, `business-unit`, `chapter`, or types fitting their governance model. Each value should have a clear definition to avoid synonymous variants like `squad`, `team`, and `dev-team` being used arbitrarily.

## 6. User/Group Relations with the Software Catalog

Users and Groups form the foundation for ownership of software entities. Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: backstage-portal
  namespace: default
  title: Backstage Portal
spec:
  type: website
  lifecycle: production
  owner: group:default/platform-engineering
  system: system:default/developer-platform
~~~

The `spec.owner` field references a Group. The Catalog can generate ownership relations such as `ownedBy` and the inverse relation `ownerOf`. This allows users to view which Components a team is responsible for from the Group page.

A Component can also be owned directly by a User if the model and organizational policy allow it:

~~~yaml
spec:
  owner: user:default/alice.nguyen
~~~

In practice, prefer Groups as owners for services operated by a team. A User owner is suitable for personal assets or special cases with direct individual responsibility; clearly define how ownership is transferred when that person leaves the organization.

### Common Relations

| Relation | Meaning |
| --- | --- |
| `memberOf` | User/Group is a member of a Group |
| `hasMember` | Group has a User or Group as a member |
| `parentOf` | Group is the parent of another Group |
| `childOf` | Group is a child of another Group |
| `ownedBy` | Entity is owned by a User/Group |
| `ownerOf` | User/Group owns an entity |

Relations are derived by the Catalog from standard fields/entity references. Do not create custom annotations or labels to replace relations when standard fields already exist.

## 7. Synchronizing Users and Groups from an Identity Provider

In real organizations, employee rosters and team structures are usually managed in another system. Backstage can synchronize organizational data into the Catalog using an appropriate provider or integration.

Data sources may include:

- LDAP or Active Directory.
- Microsoft Entra ID / Microsoft Graph.
- Okta or an Identity Governance system.
- SCM organizations such as GitHub/GitLab if the organization uses groups there as the management source.
- HRIS or CMDB via internal integrations/providers.

Not every source has a built-in provider available in every Backstage version. Check compatible plugins/providers, supported data scope, and how they manage entities.

### 7.1. Choosing a Source of Truth

Before configuring a provider, agree on:

1. Which system is the authoritative source for Users?
2. Which system manages Groups and parent/child structures?
3. Which attributes are synchronized: username, email, display name, picture, membership?
4. How often does synchronization run, and by what mechanism are changes handled?
5. Who has permission to modify source data?
6. What happens when a User is disabled or a Group is dissolved?

If an IdP manages identities and an HRIS manages organizational structure, it may be necessary to merge data via a custom provider. Do not let two providers own the same User/Group without clear rules.

### 7.2. Static YAML and Providers

| Management Approach | When Appropriate | Limitations |
| --- | --- | --- |
| Static YAML descriptors | Small teams, infrequently changing data, Git review required | Must be updated manually; easily becomes stale when the organization changes |
| Identity/SCM provider | Many Users/Groups, automated sync needed | Requires credentials, access permissions, mapping, and provider monitoring |
| Internal provider | Data comes from HRIS/CMDB or specialized systems | Requires developing and operating the integration |

With static YAML, register a location containing User/Group descriptors and ensure the Catalog allows the corresponding kinds. With a provider, configuration typically resides in backend config and credentials must be protected. Do not place provider tokens in descriptors.

### 7.3. Attribute Mapping

Conceptual mapping example:

| Identity Source | Catalog User |
| --- | --- |
| Immutable subject/employee handle | `metadata.name` by convention |
| Preferred display name | `spec.profile.displayName` |
| Verified work email | `spec.profile.email` |
| Sharable avatar URL | `spec.profile.picture` |
| Team membership | `spec.memberOf` or Group `spec.members` per source of truth |

Do not use email as the unique identifier if emails can change or be reused. Email remains useful for display or mapping if verified and unique, but an immutable identifier from the identity source is generally more stable.

## 8. Linking Login Identities to User Entities

### 8.1. Authentication Does Not Automatically Create Catalog Permissions

The login flow can be summarized as:

~~~mermaid
sequenceDiagram
  actor User as User
  participant Portal as Backstage
  participant IdP as Identity Provider
  participant Resolver as Sign-in Resolver
  participant Catalog as Software Catalog
  User->>Portal: Initiate sign-in
  Portal->>IdP: Redirect to authentication
  IdP-->>Portal: Return authenticated identity info
  Portal->>Resolver: Map identity to Catalog User
  Resolver->>Catalog: Look up/verify User entity
  Catalog-->>Resolver: User entity reference
  Resolver-->>Portal: Sign-in identity
  Portal-->>User: Login session
~~~

A **sign-in resolver** decides which User entity corresponds to an identity from the provider. For example, a resolver can use an immutable subject or verified work email to look up the User. The resolver must avoid ambiguous mapping; if no User is found or multiple results match, it should reject the sign-in or follow an approved provisioning workflow.

### 8.2. Safe Resolver Rules

- Prefer a stable, unique identifier provided by the IdP.
- If using email, only use verified emails with clear uniqueness rules.
- Do not allow users to freely pick any User entity to attach to their login session.
- Do not use display names as an identifier key.
- Do not enable mechanisms allowing sign-in when the User does not exist in the Catalog without sound justification and proper controls.
- Verify disabled users at the IdP; removing a User entity from the Catalog does not replace revoking login access.

The exact names and APIs of resolvers depend on the auth provider and Backstage version. When implementing, use resolvers supported by the provider and configure them according to the current version's documentation.

### 8.3. User Entities Do Not Store Authentication Credentials

A Catalog User describes profile details and organizational relations. Passwords, refresh tokens, access tokens, MFA secrets, and session credentials belong to the authentication/secret management system and must not be stored in User descriptors or Catalog metadata.

## 9. Ownership, Membership, and Permissions

These three concepts are related but do not replace one another:

- **Membership:** Alice is a member of Platform Engineering.
- **Ownership:** Platform Engineering is responsible for Backstage Portal.
- **Permission:** Alice or a group is allowed to execute a Software Template, modify a location, or perform a given action.

Group membership can serve as an input for a permission policy to determine permissions. However, Backstage requires configuring the permission framework and corresponding policies. Do not assume that merely adding a User to a Group automatically grants Catalog admin rights or read access to all data.

### Example Role-Based Permissions

| Group | Responsibilities | Permissions That May Be Granted |
| --- | --- | --- |
| Platform Engineering | Operate Backstage and Catalog | Manage plugins/config or locations per policy |
| Service Owners | Responsible for Components | Update service metadata and documentation |
| Developers | Create and consume services | View Catalog, run permitted templates |
| Security | Govern security standards | Review policies and metadata classification |

This is a reference model. Actual permissions must be determined following the principle of least privilege, permission framework configuration, and each plugin's capabilities.

## 10. Managing User and Group Changes

### 10.1. User Changes Name or Email

If a display name or email changes, update the profile from the source of truth. Keep `metadata.name` unchanged if the Catalog identifier still represents the same person. If the identifier must be changed, migrate related references, resolvers, and ownership data.

### 10.2. User Changes Teams

1. Update membership in the organizational source.
2. Sync the provider or update the descriptor.
3. Verify that `memberOf`/`hasMember` relations have changed.
4. Verify that permission policies reflect the new membership.
5. Check Components owned directly by the User and transfer ownership to a Group/replacement if needed.

### 10.3. User Leaves the Organization

- Disable the account and revoke sessions/credentials at the IdP following the offboarding process.
- Transfer entities owned directly by the User.
- Remove membership from Groups.
- Sync or remove the User entity according to retention policies and the management source.
- Verify that permissions granted via membership are no longer effective.

Do not simply delete the User from the Catalog while ignoring the IdP; that does not guarantee the user loses login access. Conversely, do not immediately delete the entity when an account is disabled if the organization needs to preserve ownership/audit trails or still has references to transfer.

### 10.4. Group Renames, Splits, or Merges

A Group name is part of its entity reference. Renaming a Group can affect:

- `spec.owner` of Components, APIs, Resources, and Systems.
- User memberships.
- Parent/child Groups.
- Permission policies referencing the Group.
- Templates or automations using entity references.

Prefer keeping identifiers stable when only changing the display name. If splitting/merging Groups, plan the migration of memberships, owner references, and policies before deleting the old Group.

## 11. Example Organization Model for DEVOPS_BACKSTAGE

Suppose Developer Platform has one department and two teams:

~~~mermaid
flowchart TD
  Eng["Group: engineering"]
  Platform["Group: platform-engineering"]
  SRE["Group: sre"]
  Alice["User: alice.nguyen"]
  Bob["User: bob.tran"]
  Portal["Component: backstage-portal"]
  Eng -->|"parentOf"| Platform
  Eng -->|"parentOf"| SRE
  Platform -->|"hasMember"| Alice
  SRE -->|"hasMember"| Bob
  Portal -->|"ownedBy"| Platform
~~~

The entities can be declared in separate descriptors. Example top-level Group:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: engineering
spec:
  type: department
  profile:
    displayName: Engineering
  children:
    - group:default/platform-engineering
    - group:default/sre
~~~

Platform Engineering Group:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-engineering
spec:
  type: team
  profile:
    displayName: Platform Engineering
  parent: group:default/engineering
  members:
    - user:default/alice.nguyen
~~~

User Alice:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: alice.nguyen
spec:
  profile:
    displayName: Alice Nguyen
    email: alice.nguyen@example.com
~~~

Component Backstage Portal:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: backstage-portal
spec:
  type: website
  lifecycle: production
  owner: group:default/platform-engineering
~~~

Once the entities are ingested and references resolve successfully, the Catalog can display Alice as a member of Platform Engineering and Platform Engineering as the owner of Backstage Portal.

## 12. Security and Privacy

User and Group metadata are typically accessible to many portal users. Only store information necessary for discovery and accountability:

- Use work emails if permitted by the organization; avoid syncing personal phone numbers, home addresses, or sensitive HR data.
- Only use avatars from trusted sources permitted for sharing.
- Do not put passwords, tokens, MFA secrets, private keys, or session credentials into descriptors.
- Protect provider credentials using a secret manager/backend environment variables.
- Restrict permissions to read/edit locations and provider configs.
- Do not treat Group membership as the sole security boundary; authentication and authorization must be designed separately.
- During offboarding, revoke permissions at the IdP and external systems outside Backstage.

If the Catalog displays emails or avatars, consider the audience and internal data policies. Not every attribute available from the IdP should be synced to the developer portal.

## 13. Troubleshooting User/Group Issues

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| User does not appear | Descriptor not registered or provider not syncing | Check location/provider, filters, and processing status |
| Group does not appear | Wrong kind/schema or identity source does not detect Group | Check Group descriptor/provider mapping |
| User has no Group | Membership not declared or sync failed | Check `spec.members`/`spec.memberOf` per source of truth |
| Group does not show child groups | Wrong parent/children reference namespace or missing target entity | Check Group references and relations |
| Component reports missing owner | Wrong owner reference or Group/User not yet ingested | Check kind, namespace, name, and Catalog entity |
| Login succeeds but fails to map User | Sign-in resolver cannot find entity or mapping is ambiguous | Check provider identity, resolver, and User entity |
| User is denied permission | Permission policy not granted or membership not synced | Check permission framework, ownership refs, and policy |
| Departed user still accesses portal | Account/session not revoked at IdP | Check offboarding, session revocation, and auth provider |
| One person has two User entities | Unstable identifier rule or overlapping provider sources | Check immutable ID, namespace, and provider ownership |

When investigating, record the full entity reference, management source, last sync timestamp, processing errors, and identity status at the IdP. Do not resolve issues by granting broad permissions to an entire Group to mask mapping errors.

## 14. Hands-On Exercise

**Scenario:** A company has an Engineering department consisting of three teams: Platform Engineering, SRE, and Payments. Alice belongs to Platform Engineering; Bob belongs to SRE; Carol belongs to Payments. Backstage Portal is owned by Platform Engineering, while Payments API is owned by Payments Team.

**Requirements:**

1. Create User descriptors for Alice, Bob, and Carol.
2. Create the Engineering Group with the three corresponding child Groups.
3. Declare membership following a single unified source of truth.
4. Create the Backstage Portal and Payments API Components with accurate owner references.
5. Design a mapping from the identity provider to Catalog Users.
6. Describe a sign-in resolver mapping authenticated identities to User entities.
7. Distinguish between Catalog read permission, template execution permission, and entity modification permission.
8. Describe the procedure when Alice transfers to SRE or when Bob leaves the company.

**Completion criteria:** Users/Groups have unique entity references; memberships and group hierarchy resolve properly; Component owners point to the right Groups; the login flow maps to the right User; permissions are designed separately and offboarding revokes access at the IdP.

## 15. Implementation Checklist

- [ ] Users and Groups have stable identifiers and consistent namespaces.
- [ ] Profiles contain only attributes permitted for sharing.
- [ ] Group types follow an agreed-upon taxonomy.
- [ ] Memberships and nested groups have a clear source of truth.
- [ ] Component/API/Resource/System owners use valid entity references.
- [ ] Identity provider mapping does not create duplicate or ambiguous Users.
- [ ] Sign-in resolver uses a stable and verified identifier.
- [ ] Authentication identity is distinguished from Catalog User.
- [ ] Permission framework is configured separately following least privilege.
- [ ] Provider credentials are protected; no secrets stored in entities.
- [ ] Processes exist for team transfers, renames, Group splits/merges, and offboarding.
- [ ] Monitoring is in place for sync errors and stale memberships.

## 16. Key Takeaways

A **User** represents a person in the Software Catalog; a **Group** represents a team and organizational structure. Users/Groups link together through membership, while Components and other entities reference owners via entity references. The identity provider authenticates users; the sign-in resolver maps external identities to User entities; the permission framework decides allowed actions. When these layers are cleanly separated and synchronized from a source of truth, Backstage can display reliable ownership and support a secure self-service experience.

## References

- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/)
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage — Authentication](https://backstage.io/docs/auth/)
- [Backstage — Sign-in Resolver](https://backstage.io/docs/auth/identity-resolver/)
- [Backstage — Permission Framework](https://backstage.io/docs/permissions/overview/)
