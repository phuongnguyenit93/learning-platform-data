# Realms by Environment, Organization, or Trust Domain

## 1. Choosing a Realm Means Choosing an Identity Boundary

When deploying Keycloak for multiple applications or multiple customers, one question surfaces very early: should we use one shared realm or create multiple realms?

There is no "one realm per application" or "one realm per customer" rule that fits every system. A realm is a scope for managing identities and issuing authentication results. Decisions to split realms directly affect users, clients, login policies, SSO sessions, issuers, signing keys, and administrative permissions.

Three common partitioning axes are:

- By **environment**: development, testing, production.
- By **organization**: enterprise, school, business unit, or tenant customer.
- By **trust domain**: groups of systems sharing an identity authority and accepted trust conditions.

These three axes can intersect, but they are not synonymous. One organization may have multiple environments and multiple trust domains. Multiple organizations can also accept the same identity platform, policies, and SSO sessions within a single realm.

This lesson uses the example of a learning platform serving internal staff, public learners, and partner schools. The goal is to choose realm boundaries explainable through security and operational requirements, rather than relying solely on org charts or application names.

## 2. What Does a Realm Separate and What Does It Not?

In a typical deployment, a realm maintains separate scope for key objects:

| Component | Meaning of Realm Scope |
|---|---|
| Users | Accounts and identity data are managed within the respective realm |
| Clients | Each realm has its own clients and protocol configurations |
| Roles and groups | Names and assignments have meaning within the configured realm/client scope |
| Authentication policies | Authentication flows, credential policies, and conditions apply per configuration capabilities |
| Sessions | User sessions and relationships with clients belong to that realm |
| Issuer | Clients/APIs recognize the issuing source by realm and published URL |
| Keys and issuance settings | Managed within the realm scope according to the deployment mechanism |
| Administration | Realm administration permissions can be delegated per the supported model |

However, two realms on the same cluster can still share:

- Keycloak processes or node groups.
- Physical database, storage infrastructure, and backups.
- Reverse proxies, published hostnames, or network routes.
- CPU, memory, and connection resources.
- Infrastructure admin permissions capable of affecting multiple realms.
- Upgrade processes and maintenance schedules of the same platform.

Thus, a realm creates an important logical boundary, but it is not an independent server, database, or physical fault domain. An overload incident, deployment failure, or compromised platform admin credential can affect multiple realms simultaneously.

If requirements call for infrastructure isolation, separate upgrade schedules, or restricting platform operations team permissions, separate deployments/clusters must be evaluated. Creating more realms does not by itself satisfy those requirements.

## 3. Examining the Three Partitioning Axes Separately

| Axis | Primary Question | Example |
|---|---|---|
| Environment | Is this the same deployment lifecycle and data protection level? | `dev`, `test`, `prod` |
| Organization | Who owns the users, configurations, and business workflows? | School A, School B, internal company |
| Trust domain | Who has authority to issue identities and which policies are accepted? | Privileged staff, public learners, external partners |

A name like `school-a-prod` combines organization and environment. It still does not answer whether that organization needs its own realm, or whether it needs a separate deployment due to administrative permissions and data protection requirements.

Conversely, a `public-learners` realm can serve many organizations if tenant authorization and membership management are designed properly. Having multiple organizations does not automatically force splitting every account into separate realms.

Document decisions using specific questions:

```text
Who creates and locks accounts?
Who controls login methods and MFA?
Who administers clients and redirect URIs?
Which issuer and audience do applications/APIs trust?
Do users need a shared SSO session?
To what degree must data and operational schedules be isolated?
```

## 4. Partitioning by Environment

### 4.1. Why Environments Need Separation

A development environment may allow mock accounts, local URLs, experimental authentication flows, and verbose logging. A production environment handles real users, real keys, and integrations trusted by live applications.

If they share a realm, a change intended for testing can directly impact real users. For example:

- Adding a local redirect URI to a client used in production.
- Changing an authentication flow so users bypass or cannot complete MFA.
- Assigning test roles to real accounts.
- Sending recovery emails from the wrong environment.
- Accidentally using production secrets or identity providers.

Separating realms is a protective layer to prevent mixing identity data and configurations. When impact is high, production environments also require separate deployments and access controls.

### 4.2. Two Levels of Separation to Distinguish

| Model | Advantages | Limitations |
|---|---|---|
| Environment realms in the same deployment | Saves resources, convenient for labs or small controlled systems | Still shares infrastructure, upgrades, and some platform permissions |
| Separate deployment per environment | Clearer separation of permissions, data, resources, and lifecycle | Higher deployment and operational costs |

Example realm names if environment must be reflected:

```text
learning-dev
learning-test
learning-prod
```

If deployments are fully separated and hostnames clearly indicate the environment, the same realm name `learning` can be kept in each place:

```text
https://sso-dev.example.vn/realms/learning
https://sso-test.example.vn/realms/learning
https://sso.example.vn/realms/learning
```

Even though the realm names are identical, those issuers remain distinct. Production applications and APIs must trust only issuers approved for production, never accepting test tokens just because the realm has the same name.

### 4.3. Separate Sensitive Inputs as Well

Environment separation must be paired with:

- Administrative accounts and access permissions tailored per environment.
- Databases, connection secrets, and signing keys with separate lifecycles.
- Separate client secrets and redirect URIs.
- Email configurations that avoid accidentally sending to real users.
- Directory/IdP integrations strictly within permitted scope.
- Appropriate backup, logging, and personal data policies.

Copying raw user data and credentials from production to a lab does not become safe merely by renaming the realm.

## 5. Partitioning by Organization

### 5.1. When Multiple Organizations Can Share a Realm

A learning platform serving many schools may share common requirements:

- Learners use a single account to participate in multiple schools/courses.
- The platform acts as the primary identity manager.
- Authentication and account protection policies are compatible.
- Applications require shared SSO.
- Tenant data authorization is consistently enforced in applications and APIs.

In this case, a shared realm paired with an organization/tenant membership model may fit. Depending on version and design, you can use Keycloak-supported organization features, groups, attributes, or relationship models in the business system.

Do not treat those options as wholly equivalent. A group can be used to assign roles, but it does not automatically provide the full membership lifecycle, invitations, tenant administration, and business constraints of an organization. If using the Organizations feature, verify exact version support rather than relying solely on the feature name.

### 5.2. When an Organization May Need Its Own Realm

A dedicated realm is worth considering when an organization needs an independent identity management scope, such as:

- Having its own administrative authority and requiring that it cannot alter other organizations' configurations.
- Having its own user set, IdP, or directory with an independent lifecycle.
- Having credential policies or realm settings incompatible with the supported shared model.
- Requiring separate issuers, signing keys, or SSO boundaries.
- Needing to export/migrate configurations and tenant lifecycles along clear boundaries.

Not every difference forces creating a realm. Some requirements can be addressed with supported clients, flows, or authentication conditions. Check actual configuration capabilities before concluding a split is required, while avoiding forcing a shared realm to rely on fragile conventions.

### 5.3. An Organization Is Not Synonymous with One User Type

A person can be both an instructor at School A and a student at School B. If each school is a separate realm, that person may have two accounts or two separate identity representations. Using the same email does not automatically link them.

If using a shared realm, the system can maintain one identity and multiple membership relationships. In return, APIs must check the active organization and the user's role within that exact organization, rather than just seeing a `teacher` role and allowing access to every school.

Realm decisions must account for the journeys of users holding multiple organizational roles, not just the convenience of provisioning a new tenant.

## 6. Partitioning by Trust Domain

A trust domain defines who has authority to make identity assertions, which policies are applied, and which parties accept those assertions under defined conditions.

For example, the platform has three groups:

| Group | Trust Characteristics |
|---|---|
| Operations staff | Corporate-issued accounts, strict revocation procedures, strong authentication requirements |
| Public learners | Self-registration allowed, diverse identity sources, different recovery mechanisms |
| Course-managing partners | Identities may be partner-issued; permissions and trust are bounded by contract |

These groups do not necessarily require exactly three realms. However, if sharing an issuer makes it hard for applications to distinguish trust levels, administrative authority, or enforced policies, that is a sign to redesign boundaries or acceptance conditions.

### 6.1. Splitting Realms Does Not Replace Token Validation

An API should not accept every token from a realm solely because its signature is valid. It still needs to check issuer, audience, timestamps, and resource access permissions.

Similarly, clients belonging to the same realm do not automatically have permission to call every API in the realm. Audience settings, scopes, role mappings, and resource policies still govern token usage.

Realms help establish issuing authority and administrative scope; they do not replace the authorization model at each receiving system.

### 6.2. Administrative Boundaries Are Part of Trust

An administrator with permission to edit clients, flows, or identity links can alter how users are authenticated or where results are returned. Therefore, identity configuration administration carries high security impact.

If two organizations do not accept the same authority being able to alter their identity policies, consider both separate realms and the platform administration model. Infrastructure administrators with broad permissions on the same deployment/database can still affect multiple realms.

Separating realms helps with logical authorization. Separating deployments may be necessary when operations team permissions or platform incidents must also be isolated.

## 7. Comparing Key Models

| Model | Identity and SSO | Administration/Policy | Main Costs and Risks |
|---|---|---|---|
| One realm, multiple clients | Favorable for shared identities and SSO | Split by client and supported admin capabilities | Must control tokens, permissions, and shared settings |
| One realm, multiple organizations/tenants | One identity can join multiple organizations | Requires strict membership and tenant authorization model | Faulty tenant checks can cause cross-tenant access |
| Dedicated realm per organization or trust domain | Accounts and sessions have separate scope | Easier to maintain independent issuers and configurations | More configurations, integrations, and account lifecycles |
| Separate deployments per isolation requirement | Can combine one or multiple realms in each | Clearer separation of platform and operational schedules | Increases infrastructure cost and required operational capacity |

Do not set a fixed organization-count threshold and deduce the right model from it. Ten organizations with vastly different administrative requirements can be more complex than hundreds of organizations accepting the same identity model.

## 8. A Practical Selection Process

Walk through these questions in order:

1. **Are these different operational environments?** Separate environment data and permissions first; evaluate separate deployments for the needed isolation level.
2. **Do the parties accept the same identity management authority?** If not, stronger boundaries or explicitly conditional linking mechanisms are needed.
3. **Are independent realm policies needed that a shared configuration cannot satisfy?** If yes, a dedicated realm is a candidate.
4. **Do users need a shared identity and SSO?** If yes, weigh the cost of splitting accounts and sessions.
5. **Can tenant isolation be enforced on every resource?** If using a shared realm, this is a mandatory multi-tenant architecture requirement.
6. **Can the operations team manage the projected number of realms?** Consider provisioning, updates, monitoring, and offboarding.
7. **Do resources, databases, or upgrade schedules need isolation?** If yes, solve this at the appropriate deployment layer.

A decision should record both the rationale and conditions for re-evaluation. For example: "Use one realm for learners because of multi-organization identities; move a customer to an isolated scope when they require an independent issuer and administration unattainable in the shared model."

## 9. Example: One Shared Realm for Multiple Schools

Suppose Schools A and B accept the platform managing accounts, share the same authentication policy, and allow an instructor to participate in both schools.

The design could be:

```text
Realm: learning
Clients: learner-web, teacher-web, course-api
Identities: one account per person within platform scope
Membership relation: user ↔ school ↔ role
Business data: every course belongs to a specific tenant
```

When an instructor calls the API to edit a course, the permission check takes the conceptual form:

```text
Valid token for course-api
AND user still has active membership in the requested tenant
AND user has permission to edit courses in that tenant
AND the course actually belongs to that tenant
```

Do not replace those conditions with:

```text
Token has role teacher → allow editing any course
```

A tenant ID in a URL or header only indicates the requested object; it does not prove the user is a member. If tenant information is placed in a claim, you still need to define how the claim is populated, its freshness, and how it is validated against resources.

This model reduces the need for users to switch accounts when participating in multiple schools. In return, tenant authorization must be consistent across all APIs, background jobs, and business administration functions.

## 10. Example: Dedicated Realms for Independent Partners

Suppose Partners A and B administer their own users, use different IdPs, and require independent issuers.

```text
Realm: partner-a
Issuer: https://sso.example.vn/realms/partner-a

Realm: partner-b
Issuer: https://sso.example.vn/realms/partner-b
```

An application serving both needs a server-managed trust mapping. Conceptual example:

```yaml
tenants:
  partner-a:
    issuer: https://sso.example.vn/realms/partner-a
    clientId: learning-web-a
    redirectUri: https://learn.example.vn/auth/callback/a
    apiAudience: course-api-a
  partner-b:
    issuer: https://sso.example.vn/realms/partner-b
    clientId: learning-web-b
    redirectUri: https://learn.example.vn/auth/callback/b
    apiAudience: course-api-b
```

This is illustrative design data, not a mandatory configuration schema for Keycloak or any framework.

When starting login, the application identifies a valid tenant and stores the expected issuer/client/redirect URI in the transaction. Upon receiving the callback, it validates against that transaction rather than using an arbitrary tenant parameter to choose where to exchange the code.

APIs can support multiple issuers, but the list must be controlled. You may inspect an unverified `iss` to look up a known table; never dynamically fetch metadata/keys from an arbitrary URL and trust that source just because a token claims an issuer.

Dedicated realms help establish issuing boundaries. APIs must still bind identities to the resource's tenant rather than treating tokens from an issuer list as having equal permissions everywhere.

## 11. Stable Identity Across Multiple Realms

In OIDC, an appropriate way to identify an entity is the pair:

```text
(issuer, subject)
```

Two tokens with the same `sub` value but different issuers do not by default represent the same person. Likewise, two accounts with the same email in two realms do not automatically become a single internal identity.

If the platform wants one person to link multiple identities, a verifiable linking workflow is required. Emails can change, be recycled, or remain unverified under different standards; do not use email as the sole proof to automatically merge permissions.

A conceptual data model:

```text
InternalPerson
  ├── ExternalIdentity(issuer A, subject A)
  └── ExternalIdentity(issuer B, subject B)
```

That link requires appropriate permissions and proof. It also must handle when an external account is locked or an organization ends its partnership. Do not let linking accidentally preserve permissions for a tenant after membership has ended.

## 12. SSO and Identity Linking Across Realms

SSO within the same realm and linking across realms are two distinct problems.

Within the same realm, multiple clients can rely on a single user session if authentication requirements and policies allow. When splitting realms, a session in realm A does not automatically become a session in realm B.

Identity brokering or a common IdP can be configured:

```text
App A → Realm A → Common IdP
App B → Realm B → Common IdP
```

Users may be recognized by the common IdP without re-entering their password. However, the realms still maintain separate account relationships, sessions, claim mappings, and policies. That is not a single session existing by default across all realms.

Questions to resolve when linking include:

- Which user does an identity from the IdP map to?
- Is verification or linking to an existing account required?
- Is upstream MFA accepted for the downstream realm's requirements?
- When a user is locked at the source, how are current sessions and tokens handled?
- Across which components is logout propagated, and what are its limitations?

Do not use IdP linking to assume all realms share the same trust level or that every logout operation immediately revokes tokens across all APIs.

## 13. Number of Realms and Operational Capacity

If there are `E` environments and each environment needs `P` identity partitions, the number of business realms can be approximated by:

```text
R = E × P
```

For example, three environments and four partitions per environment yield twelve business realms across the system, excluding administrative realms or exceptions. The formula is only for estimating configuration management overhead, not a design target.

Each realm can entail:

- Clients, scopes, mappers, roles, and groups.
- Authentication flows, MFA, and required actions.
- IdPs, directories, and email configurations.
- Keys, token policies, and session policies.
- Administrative accounts and authorization.
- Dashboards, alerts, auditing, and support procedures.
- Creation, update, verification, and decommissioning workflows.

If realms are cloned manually, configurations can drift over time. One realm receives a security/policy update while another keeps the old configuration. Automation needs templates, version control, and per-realm verification; do not just run a creation script and neglect the rest of the lifecycle.

Many realms also do not guarantee protection against cross-realm overload. If sharing one platform, appropriate limits, monitoring, and resource design are needed. Evaluate capacity using real load and journeys, not merely from realm count.

## 14. Tenant Administration and Lifecycle

A tenant onboarding process should define:

```text
Stable tenant name/identifier
Shared or dedicated realm model
Owners and delegated administrators
Identity source, authentication policies, and trust level
Clients, redirect URIs, and audiences to create
Email settings, keys, and dedicated secrets to provision
Verification of login, permissions, and tenant isolation
Monitoring, support, and offboarding procedures
```

With a shared realm, offboarding may involve removing membership relationships while keeping the identity of someone still participating in other organizations. Deleting the whole account could strip valid permissions in remaining tenants.

With a dedicated realm, removing the realm has a clearer boundary, yet business data, audits, retention periods, issued tokens, and integrations trusting that issuer must still be reviewed. Deleting a realm does not automatically remove all data in external applications.

The `master` realm should serve its platform administration purpose as designed, not become a catch-all for business users simply because administrators logged in there. Check the selected realm before creating users, clients, or changing policies.

## 15. Hands-On Comparison of Two Realms

In an isolated lab environment, you can create two realms:

```text
school-a-lab
school-b-lab
```

In each realm, create a user with username `learner01` and set separate lab credentials. Do not use production accounts or passwords.

Perform:

1. Open the discovery endpoint of each realm and compare `issuer`.
2. Log into the Account Console of realm A using A's account.
3. Open the Account Console of realm B in the same browser profile.
4. Observe that B still requires an appropriate authentication result when no B session/automatic link exists.
5. Inspect user and session records in their respective realms.
6. Create roles with the same name in both realms and recognize they are objects in two separate scopes.

If realm B already had a prior session or an automatic IdP, UI results may differ. Document those conditions rather than concluding two realms automatically share users/sessions.

This test demonstrates that having the same username on the same server does not make two realms one identity domain. It does not yet verify full API data isolation; that requires testing actual resource access requests.

## 16. Splitting or Merging Realms After Launch

Changing realm boundaries after users and applications are live is usually an integration project, not just a rename operation.

Areas to assess include:

| Component | Possible Impact |
|---|---|
| Issuer and endpoints | Applications/APIs must update trusted sources within exact scope |
| User identifiers | Old and new identities must be mapped; do not auto-merge by email |
| Clients | Redirect URIs, secrets, scopes, and audiences need corresponding configuration |
| Sessions and tokens | Existing sessions and old tokens do not transfer to the new boundary |
| Roles/groups | Permissions must transfer with equivalent meaning, avoiding unintended expansion |
| IdP/directory | Mappings, links, and account lifecycles must be checked |
| Business data | Identity reference keys must be handled consistently |
| Audit | Must retain the ability to interpret events before and after transition |

Even if an import process preserves some IDs, changing the issuer still changes the OIDC identifier pair. Conversely, renaming a realm in the same system can also impact URLs/issuers and all dependent integrations; do not judge solely by whether user IDs in the database remain identical.

A migration plan should include a test environment, account mapping, transition period, permission checks, and handling of old tokens. If both old and new issuers are temporarily accepted, that scope must be controlled and have an end date, avoiding keeping a retired identity source indefinitely.

## 17. Documenting Decisions with a Verifiable Model

A concise yet useful architecture summary should answer:

```text
Which environments are separated at the deployment layer?
Which business realms exist within each environment?
Which organization or trust domain does each realm represent?
How are multi-organization identities and SSO handled?
Who has permission to modify realm and platform configurations?
By what rules do APIs accept issuers/audiences and tenants?
When a tenant leaves the system, which data and permissions are revoked?
What conditions require re-evaluating the model?
```

Sound realm boundaries emerge from identity authority, policies, SSO requirements, and necessary isolation levels. Environment, organization, and trust domain are three lenses for analyzing that decision; the number of realms is an outcome of the design, not a goal in itself.