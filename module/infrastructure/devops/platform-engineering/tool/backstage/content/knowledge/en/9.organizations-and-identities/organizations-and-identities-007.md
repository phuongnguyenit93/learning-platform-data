# Controlling Membership Changes and Deactivated Accounts

## 1. Why Must Membership Lifecycle Be Managed?

In the **DEVOPS_BACKSTAGE** module, the Software Catalog does not only store Components, APIs, and Systems—it also reflects organizational structure through `User` and `Group` entities. Membership relations tell Backstage which groups a person belongs to, which team owns a service, and which ownership references a user holds when using the portal.

In a real organization, memberships change continuously: employees join teams, transfer departments, take on multiple roles, leave the company, or have accounts locked for security reasons. If the Catalog is not updated, the portal may continue showing outdated owners, old groups, or inaccurate membership relations. Conversely, if a User entity is deleted too early without transferring service ownership, operations teams can lose critical contact details.

It is important to distinguish three layers:

1. **Organizational data in the Catalog:** Users, Groups, memberships, and ownership.
2. **Identity and authentication:** The Identity Provider (IdP) verifies who is signing in and whether the account is allowed to log in.
3. **Access permissions:** Backstage permission policies and permissions in target systems decide what the user is permitted to do.

Changing a membership relation in the Catalog does not automatically lock an account in the IdP. Deleting a User entity also does not guarantee every auth resolver will reject that person. Therefore, the offboarding process must coordinate the identity source, Catalog, permissions, and credentials across DevOps systems.

## 2. Users and Groups in the Software Catalog

Backstage models people and groups with two entity kinds:

- **User:** represents a user identity in the organization.
- **Group:** represents a team, department, organizational unit, or accountable group.

User example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jane-doe
  namespace: default
  annotations:
    acme.org/employee-id: 'E-10482'
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@acme.example
  memberOf:
    - group:default/team-platform
    - group:default/security-reviewers
~~~

Group example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-platform
  namespace: default
spec:
  type: team
  profile:
    displayName: Platform Engineering
    email: platform@acme.example
  parent: group:default/engineering
  children: []
~~~

In the examples:

- `metadata.name` and namespace form the stable EntityRef of the User/Group.
- `spec.profile` holds the display name, contact email, and other profile details.
- `spec.memberOf` describes the Groups of which the User is directly a member.
- `spec.parent` describes the parent group in the organizational structure.
- The `acme.org/employee-id` annotation is an example of an organization-defined stable employee identifier; it is not a required Backstage field.

For a Group, `spec.children` is the list of child Groups and must be present (can be an empty array); `spec.members` is the list of direct Users and is optional. Membership can be expressed from the User side via `spec.memberOf` or from the Group side via `spec.members`; pick one authoritative source to avoid conflicting declarations on both sides.

The Catalog generates relations such as `memberOf` from User to Group and `hasMember` in the reverse direction. Group hierarchy generates `childOf` and `parentOf` relations. Relations are derived from ingested metadata; it is not a standalone HR management system.

### 2.1. Direct Members and Nested Groups

A User can belong to multiple Groups:

~~~yaml
spec:
  memberOf:
    - group:default/team-platform
    - group:default/on-call
~~~

A Group can belong to a parent Group:

~~~yaml
spec:
  parent: group:default/engineering
~~~

This allows the Catalog to represent structures such as:

~~~mermaid
flowchart TD
    ENG["Group: engineering"]
    PLATFORM["Group: team-platform"]
    SECURITY["Group: security-reviewers"]
    JANE["User: jane-doe"]
    ENG -->|"parentOf"| PLATFORM
    PLATFORM -->|"hasMember"| JANE
    SECURITY -->|"hasMember"| JANE
~~~

When computing ownership references in the sign-in flow, the `ctx.resolveOwnershipEntityRefs` helper defaults to including the User itself and Groups with a direct `MEMBER_OF` relation. Do not assume all parent Groups are automatically added to ownership references. If policy requires transitive membership, custom logic must be designed and tested separately.

### 2.2. Distinguishing a User Entity from an IdP Account

A User entity can be synced from LDAP, Microsoft Entra ID, GitHub, GitLab, or an HR system. It is a descriptor in the Catalog with its own EntityRef such as `user:default/jane-doe`.

An IdP account is an authentication record in the identity system. It may have an immutable subject/object ID, enabled/disabled status, sessions, refresh tokens, and credentials. The two objects need a stable mapping, yet they are not the same physical record.

Do not use email as the sole identifier if emails can change or be reassigned to someone else. Prefer an immutable ID from the identity source, mapping it into an annotation or a stable EntityRef convention. Email and display name are better suited for display/contact than serving as long-term identification keys.

## 3. Sources of Truth for Members and Groups

The platform team should choose one authoritative source for organizational data. Common sources include:

| Source | Suitable Data |
| --- | --- |
| LDAP / Active Directory | Users, Groups, memberships, group hierarchy, and account status per directory schema |
| Microsoft Entra ID | Users, groups, directory objects, and status details from Microsoft Graph |
| GitHub / GitLab | Organizations, teams, and members tied to software development permissions |
| HR System | Employee profiles, employee IDs, departments, start/termination dates |
| Identity Governance / IAM | Provisioning status, access groups, and joiner/mover/leaver workflows |
| Internal API | Custom data source when the organization has proprietary systems |

Backstage recommends ingesting Users and Groups in bulk from an organizational source rather than only creating Users when they log in for the first time. The Catalog can then serve as a directory to look up owners, teams, and contact channels even for people who have never opened the portal.

### 3.1. One Authoritative Source per Data Type

If LDAP and GitHub both emit `user:default/jane-doe` with different emails or memberships, the Catalog can encounter data source conflicts. Clearly define:

- Which source owns User entities.
- Which source owns Group entities.
- Which source is authorized to update `spec.memberOf`.
- Which source is authorized to update profiles.
- Which provider is responsible for removing entities when accounts are no longer eligible.

Avoid letting multiple providers emit the same EntityRef as independent sources. If multiple systems must be aggregated, build a single provider/transformer with clear merge rules and maintain one authoritative source per field.

## 4. Syncing Organization Data from LDAP

Backstage provides an LDAP organizational data provider to ingest Users and Groups from an LDAP-compatible service. The provider is not pre-installed in every backend; add the module:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-ldap
~~~

Then register the module in the backend:

~~~ts
// packages/backend/src/index.ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-ldap'));
~~~

Simplified configuration example:

~~~yaml
catalog:
  providers:
    ldapOrg:
      default:
        target: ldaps://directory.acme.example
        bind:
          dn: uid=backstage-reader,ou=service,dc=acme,dc=example
          secret: ${LDAP_SECRET}
        users:
          - dn: ou=people,dc=acme,dc=example
            options:
              scope: sub
              filter: (&(uid=*)(accountStatus=active))
            map:
              rdn: uid
              name: uid
              displayName: cn
              email: mail
              memberOf: memberOf
            set:
              metadata.namespace: default
        groups:
          - dn: ou=groups,dc=acme,dc=example
            options:
              scope: sub
              filter: (objectClass=groupOfNames)
            map:
              rdn: cn
              name: cn
              description: description
              memberOf: memberOf
              members: member
            set:
              metadata.namespace: default
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 10 }
~~~

This is an illustrative example. `accountStatus`, the `active` value, objectClass, and LDAP attributes depend on each directory's schema; replace them with actual attributes from Active Directory/OpenLDAP/FreeIPA or your directory system. Do not copy sample filters into production without verifying the LDAP query results.

### 4.1. Filtering Deactivated Accounts

The LDAP provider lets you use `users.options.filter` to select the set of users to ingest. Backstage documentation explicitly notes that filters can be used to exclude disabled users. The example above only ingests users with `accountStatus=active`, assuming the organization's directory has that attribute.

When an account switches to disabled:

1. The IdP/LDAP updates the account status.
2. The next sync run no longer returns that user if the filter only selects active accounts.
3. The provider updates the set of entities it manages.
4. The Catalog processes the change and may remove the User entity no longer emitted by the provider.

With providers using full updates, entities no longer in the snapshot can be removed from the provider's bucket. When a provider issues entity deletions, the Catalog applies eager deletion to that entity and child data it spawned if no other parent/source retains them. Check the exact semantics of your provider and removal behavior before deploying.

Distinguish a valid sync result excluding a disabled user from a failed directory read caused by network issues, bind credentials, or timeouts. A provider must not emit an empty snapshot simply because the source is temporarily unreachable; review logs, retries, and provider failure behavior before relying on sync-based deletion.

If the organization wants to retain departed User records for ownership or historical lookup, you can design a separate archival process or retain User entities with a custom status. However, retaining the entity must never allow the account to continue signing in or keep permissions in external systems.

### 4.2. Membership Mapping

The LDAP provider can map a user's `memberOf` attribute to `spec.memberOf`. For Groups, the provider can also read group hierarchy relations from `memberOf` and member lists according to the corresponding schema.

In LDAP provider configuration, mappings in the `users` and `groups` blocks have different meanings: `users.map.memberOf` puts User memberships into `spec.memberOf`; `groups.map.memberOf` determines the parent Group (`spec.parent`); `groups.map.members` determines child Groups (`spec.children`). Do not confuse a Group's LDAP `member` attribute with a User list in `spec.members`; verify how your directory represents memberships and inspect the entities generated by the provider.

When a user leaves a group:

- The directory updates membership.
- The provider reads the new relation on the next sync run.
- The User entity is updated with the new `spec.memberOf`.
- The Catalog recomputes `memberOf`/`hasMember` relations.
- The new ownership references take effect at the next sign-in/identity resolution according to the app's auth mechanism.

If LDAP uses case-sensitive DNs, configure and test `vendor.dnCaseSensitive` appropriately to avoid broken membership links caused by casing differences between `dn`, `member`, and `memberOf`.

## 5. Membership Changes: Joiner, Mover, and Leaver

Membership management is commonly divided into three event types:

| Event | Organizational Source Change | Change in Catalog |
| --- | --- | --- |
| Joiner | New person created or activated and added to groups | Create/update User, add `memberOf` |
| Mover | Person changes teams, roles, or units | Update memberships and related profile/metadata |
| Leaver | Account locked or employee leaves the organization | Remove memberships, handle User entity per retention policy |

### 5.1. Joiner: Adding a Member

When Jane joins Platform Engineering:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jane-doe
  namespace: default
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@acme.example
  memberOf:
    - group:default/team-platform
~~~

The provider ingests the User and Group, and the Catalog creates the `memberOf` relation. If the sign-in resolver uses the Catalog to locate Users, the entity must be ingested and processed before Jane can successfully sign in under that resolver.

### 5.2. Mover: Changing Teams

If Jane moves from Platform Engineering to Security:

~~~yaml
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@acme.example
  memberOf:
    - group:default/team-security
~~~

The old membership is removed from `spec.memberOf`, and the new membership is added. Do not merely add the new group while forgetting to remove the old one; otherwise the Catalog continues treating Jane as a member of both groups and ownership references may grant broader access than intended.

When someone changes teams, check:

- Owners of Components/APIs Jane was accountable for.
- Access permissions in CI/CD, cloud, repositories, and production environments.
- Approval, on-call, or security reviewer groups.
- Whether workflows and Software Templates rely on the old membership.

### 5.3. Leaver: Account Leaving the Organization

When Jane leaves the company, HR records may be retained under retention policies, but Backstage must reflect that the account is no longer permitted to use the portal or related systems. Lock the account at the IdP and revoke credentials first per the offboarding process; Catalog sync then reflects the updated organizational data.

Do not simply delete `user:default/jane-doe` from the Catalog and assume offboarding is complete. A custom sign-in resolver might issue identities without needing a User entity; existing sessions/tokens also have their own lifecycles.

## 6. Separating Catalog Membership from Authentication and Authorization

Three related concepts that do not replace each other:

| Layer | Question to Answer | Mechanism |
| --- | --- | --- |
| Catalog membership | Which groups does Jane belong to? | User `spec.memberOf`, Group hierarchy, and Catalog relations |
| Authentication | Did Jane prove her identity and is she allowed to log in? | IdP, Auth provider, and sign-in resolver |
| Authorization | What is Jane allowed to view/perform? | Backstage permission policy and target system permissions |

### 6.1. Sign-In Resolver Maps Identity

Backstage must map an identity from an external auth provider to a Backstage User identity. The resolver can look up a User entity in the Catalog by annotation, email, or name depending on the provider. A Backstage identity comprises the User EntityRef and a set of ownership references.

Example GitHub resolver configuration:

~~~yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

The `userIdMatchingUserEntityAnnotation` resolver is specific to the GitHub provider and requires the matching annotation in the User entity. Other providers have corresponding resolvers; choose based on the identity data the provider returns.

### 6.2. Not Every Resolver Requires a User Entity

Many built-in resolvers use the Catalog to look up Users. If the User does not exist, sign-in can fail. However, Backstage also lets you write custom resolvers that do not query the Catalog and issue identities based on data from the IdP or external sources.

Therefore:

- Removing a User entity from the Catalog can cause a resolver that requires Catalog lookup to reject future logins.
- Deleting a User entity is not a universal login-blocking mechanism.
- A resolver that bypasses the Catalog may still let a user log in if it does not check account status at the authoritative source.
- Disabling the account at the IdP and revoking sessions/credentials are mandatory steps in real-world offboarding.

Do not enable allowing sign-in without a User in the Catalog in production unless a clear, controlled resolver and policy are in place. Backstage warns that skipping the Catalog user check can admit unintended users and cause permissions to behave unexpectedly.

### 6.3. Membership and Ownership References

When a sign-in resolver uses `ctx.signInWithCatalogUser`, Backstage retrieves the User entity and the Groups the user is directly a member of to construct ownership references. In the new backend system, user/ownership info is served via the auth user info API; in the legacy backend, ownership references may reside in the token's `ent` claim.

When membership changes, the Catalog updates relations on the next sync/processing cycle. However, do not assume every active login session immediately receives updated ownership references. Depending on the backend system, version, and how the app refreshes identity, ownership may be cached in tokens or fetched via the user info endpoint. Test session/refresh lifecycles and design appropriate lifetimes.

### 6.4. Authorization Must Still Be Checked at Enforcement Points

A Group relation in the Catalog does not automatically grant permissions in GitHub, Kubernetes, the cloud, or CI/CD. Plugins may use ownership references to decide who can view or act inside Backstage, while target systems must maintain their own permissions.

When an employee leaves a team:

- Update Catalog membership.
- Update Backstage policies/permissions if Group-based.
- Revoke memberships and credentials in Git providers, cloud, Kubernetes, CI/CD, and secret managers.
- Audit service accounts, personal tokens, and keys created during their tenure.

## 7. Managing Deactivated Accounts

Backstage does not define a universal `active: false` flag that automatically locks every auth provider for all User entities. Organizations can store a custom status in an annotation or custom metadata, provided resolvers/policies understand that field and enforce the check.

Example of a User entity retained for lookup:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jane-doe
  namespace: default
  annotations:
    acme.org/account-status: disabled
    acme.org/employee-id: 'E-10482'
spec:
  profile:
    displayName: Jane Doe (Inactive)
  memberOf: []
~~~

The `acme.org/account-status` annotation is an organization-specific convention, not a standard field automatically enforced by Backstage Auth. For it to have security effect, the resolver must read authoritative status or check the annotation reliably and deny token issuance for disabled accounts.

If a User entity is excluded from the provider snapshot, the Catalog may delete the provider-managed entity. If the entity is retained, ensure memberships have been cleared and the resolver does not permit login merely because the entity still exists.

### 7.1. Three Strategies for Departed Users

| Strategy | Behavior | When Appropriate |
| --- | --- | --- |
| Delete User from Catalog | Provider stops emitting entity; Catalog removes record if no other source holds it | Only active data is needed and resolver uses Catalog as allow-list |
| Retain User but mark inactive | Keep entity and identity info, strip memberships, and check status in resolver/policy | Need to show historical ownership or look up past maintainers |
| Store historical records elsewhere | Catalog keeps only active people; HR/IAM/audit holds departed records | Need long-term retention/audit and a lean Catalog |

None of these strategies replace locking the account at the IdP and revoking credentials. Choose based on ownership needs, audit requirements, and how your resolvers operate.

## 8. Secure Offboarding Workflow

A leaver process should start from the authoritative identity system and then update dependent systems:

~~~mermaid
flowchart TD
    EVENT["HR/IAM: employee leaves organization"]
    IDP["Disable account at IdP<br/>Revoke sessions / refresh tokens"]
    ACCESS["Revoke access and credentials<br/>Git, CI/CD, Cloud, Kubernetes"]
    ORG["Update HR/Directory<br/>membership and account status"]
    CATALOG["Provider syncs Users/Groups<br/>Catalog updates relations"]
    OWNER["Transfer ownership<br/>Component/API/System"]
    VERIFY["Verify sign-in, permissions<br/>and audit"]
    EVENT --> IDP --> ACCESS
    EVENT --> ORG --> CATALOG
    CATALOG --> OWNER --> VERIFY
    ACCESS --> VERIFY
~~~

Specific steps:

1. **Lock identity:** disable the user at the IdP, revoke refresh tokens/sessions as supported, and block new sign-ins.
2. **Revoke non-Backstage access:** remove the user from GitHub/GitLab groups, CI/CD, cloud IAM, Kubernetes RBAC, VPN, and secret managers.
3. **Revoke personal credentials:** personal access tokens, SSH keys, deploy keys, API tokens, certificates, and secrets owned by that person.
4. **Update organizational source:** set inactive status, clear memberships, and update manager/team records in LDAP/Entra/HR.
5. **Sync Catalog:** wait for the provider run or trigger sync via supported mechanisms; verify User and Group relations updated.
6. **Transfer ownership:** reassign Components/APIs/Systems owned by the user to a Group or new owner.
7. **Verify permissions:** confirm the user cannot perform new sign-ins, retains no unintended ownership/permissions, and old tokens/sessions are handled.
8. **Record audit:** log timestamp, systems, approver, and revocation outcomes per organizational procedures.

### 8.1. Transferring Ownership Before Deleting Profiles

If a Component declares:

~~~yaml
spec:
  owner: user:default/jane-doe
~~~

When Jane leaves the organization, transfer the owner to the accountable Group:

~~~yaml
spec:
  owner: group:default/team-platform
~~~

This keeps the Component page displaying a valid owner and prevents services from becoming unowned. Prefer Groups as owners for team-maintained assets; specific Users can be noted in metadata or maintainer roles if needed by the model.

### 8.2. Checking Related Systems

Do not check only the Backstage UI. Verify:

- The IdP no longer permits authenticating the account.
- Refresh tokens and sessions are revoked or expired per policy.
- The sign-in resolver rejects invalid accounts.
- Backstage permissions no longer carry stale ownership references after identity refresh.
- Git, CI/CD, cloud, clusters, and secret stores hold no remaining user credentials.
- Service accounts or automations are not mistakenly deleted if they are non-human accounts.

## 9. Troubleshooting Membership and Account Sync Issues

| Symptom | Common Cause | How to Investigate |
| --- | --- | --- |
| User still belongs to old Group | Directory not updated, provider hasn't run, or wrong mapping | Check LDAP `memberOf`, filters, schedule, and output User entity |
| User disappears from Catalog | Provider stopped emitting entity or bucket mutation removed it | Check provider logs, authoritative source, and orphan/provider strategy |
| User can still log in after Catalog deletion | Resolver doesn't require User entity or session/token still valid | Check IdP, sign-in resolver, and session revocation |
| User cannot log in after changing teams | User entity not found or identity mapping changed | Check EntityRef, annotations, and resolver |
| Old owner still appears on Component | Component metadata not transferred or Catalog hasn't reprocessed | Check `spec.owner`, processing errors, and relations |
| Missing membership due to DN casing differences | LDAP mapping is DN case-sensitive | Check `vendor.dnCaseSensitive` and DN attributes |
| Group still contains departed user | Filter only excluded user while Group membership wasn't synced | Check both User `memberOf` and Group `member` |
| User deleted then reappears | Another source still emits EntityRef or provider keeps ingesting | Find entity-owning source and provider ID |
| User has multiple different identities | Unstable email/username mapping or inconsistent resolvers | Pick an immutable identifier and unify EntityRef |

## 10. Operating and Controlling Organizational Data Quality

To keep organizational data reliable, platform teams should monitor:

| Metric | Meaning |
| --- | --- |
| Number of ingested Users/Groups | Detect missing data sources or abnormal spikes |
| Users without `memberOf` | Find people unassigned to teams or mapping errors |
| Membership changes per sync | Detect unexpectedly large waves of changes |
| Inactive Users remaining in Catalog | Check retention policy and resolvers |
| Owners pointing to nonexistent Users | Find assets needing ownership transfer |
| Provider last run, duration, and errors | Assess data freshness |
| Sign-in failures by resolver | Detect identity mapping errors or rejected accounts |

### 10.1. Periodic Checks

1. Reconcile User/Group counts in the Catalog against the authoritative source.
2. Check Users without Groups or belonging to inactive groups.
3. Check Components/APIs whose owner points to a departed User.
4. Verify identifier annotations are neither duplicated nor unexpectedly altered.
5. Test joiner/mover/leaver workflows in a staging environment.
6. Verify resolvers only permit the right set of users to sign in.
7. Check ownership references after membership changes and user identity refresh.
8. Audit permissions in systems outside Backstage on an audit schedule.

### 10.2. Avoid Using the Catalog as an HR or Audit System

The Catalog is a data model for software discovery, ownership, and relations. It does not replace HR, IAM, directory services, or audit systems. Data such as termination dates, termination reasons, personnel files, and approval histories must be managed in authoritative systems with proper retention policies.

Only put attributes needed for the developer portal experience into the Catalog. Minimize unnecessary personal data, avoid writing sensitive details into annotations, and do not log full profile/identity payloads.

## 11. Design Principles for DEVOPS_BACKSTAGE

1. **Choose an authoritative source:** unify where Users, Groups, and memberships are governed.
2. **Use immutable identities:** map Users by stable IDs rather than mutable emails or display names.
3. **Sync in batches or via events:** ensure membership changes are reflected within acceptable latency.
4. **Filter inactive accounts intentionally:** use LDAP/IdP filters aligned with actual schema and verify impact before rollout.
5. **Separate membership from sign-in:** updating Group relations does not automatically lock accounts.
6. **Separate Catalog from authorization:** permission policies and target systems must enforce permissions separately.
7. **Transfer ownership before deletion:** ensure Components/APIs/Systems retain an accountable owner.
8. **Do not rely on an assumed default active flag:** if using a status annotation, resolvers/policies must read and enforce it.
9. **Check sessions and tokens:** new memberships do not guarantee all active sessions update immediately.
10. **Store audit trails in appropriate systems:** the Catalog is not an immutable personnel history store.

## 12. Guided Practice Lab

Suppose Jane belongs to `team-platform` and `security-reviewers`, and is the owner of `platform-api`. Jane transfers to `team-security`, and one month later leaves the organization.

Perform the following:

1. Create User and Group entities with appropriate `spec.memberOf` and `spec.parent`.
2. Configure the LDAP provider to ingest Users/Groups, map `memberOf`, and set an active-account filter matching the test directory schema.
3. Move Jane from `team-platform` to `team-security`; verify the old relation is removed and the new relation appears.
4. Inspect ownership references before and after identity refresh.
5. Transfer `platform-api.spec.owner` to the new accountable Group.
6. Disable Jane at the IdP, revoke sessions/refresh tokens, and revoke access in Git/CI/CD/cloud.
7. Update the directory so Jane no longer matches the active-user filter.
8. Run provider sync and verify whether the User entity is retained or removed per your chosen policy.
9. Attempt to sign in again with the disabled account and confirm the resolver/IdP rejects it.
10. Document offboarding results, revoked credentials, and transferred ownerships.

**Expected outcome:** learners can model User/Group memberships, sync changes from organizational sources, distinguish Catalog membership from authentication/authorization, and design an offboarding process that ensures accounts are locked, permissions are revoked, ownership is transferred, and Catalog data is updated.

## References

- [Backstage – Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – LDAP Organizational Data](https://backstage.io/docs/integrations/ldap/org/)
- [Backstage – Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/)
- [Backstage – Authentication in Backstage](https://backstage.io/docs/auth/)
- [Backstage – Catalog FAQ](https://backstage.io/docs/features/software-catalog/faq/)
- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [Backstage – Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
