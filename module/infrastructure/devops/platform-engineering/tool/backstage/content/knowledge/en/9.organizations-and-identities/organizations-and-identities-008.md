# Distinguishing Ownership Metadata from Execution Authorization Policies

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** Organizations and Identities  
> **Objective:** Build a developer portal with Backstage combining the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience. This lesson helps design a clear User/Group model and apply proper authorization policies to read, create, update, or execute actions in the portal.

## 1. Why Is Owner Not Synonymous with Access Permission?

In Backstage, entities commonly have an owner field indicating the individual or team accountable for a component, API, resource, or system. This field helps users know whom to contact with questions, who is responsible for updating metadata, and which team should respond during a service incident.

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Payment processing API
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
~~~

The definition above states that Group Payments is the owner of component payments-api. It **does not automatically mean** every member of Group Payments is authorized to deploy to production, view secrets, delete the repository, or modify component configurations.

These are two separate concepts:

- **Ownership metadata:** accountability information modeled in the Software Catalog.
- **Authorization policy:** rules deciding which actions a principal is allowed to perform on which resources.

Using owner as an implicit permission-granting mechanism can over-privilege people who only need visibility into accountability. Conversely, omitting ownership leaves users unable to tell which team to contact to request access or handle incidents.

## 2. Four Layers to Distinguish

To understand an access request in Backstage, separate four questions:

| Layer | Question | Example |
| --- | --- | --- |
| Authentication | Who is accessing the portal? | Signed in via SSO and successfully authenticated |
| Identity resolution | Which User in Backstage corresponds to the external identity? | IdP account mapped to user:default/linh.nguyen |
| Ownership | Who is accountable for the entity? | payments-api has owner group:default/payments |
| Authorization | Is this person allowed to perform a specific action? | Allowed to read the entity, but not delete it or run a production template |

~~~mermaid
flowchart TD
  Person["User"] --> Auth["Authentication<br/>Verify identity"]
  Auth --> Resolve["Identity resolution<br/>Map User / Group"]
  Resolve --> Principal["Principal and credentials"]
  Catalog["Software Catalog<br/>owner, memberOf, relations"] --> Context["Resource context"]
  Principal --> Policy["Authorization policy"]
  Context --> Policy
  Request["Action + resource<br/>read / create / delete / deploy"] --> Policy
  Policy --> Decision["ALLOW / DENY / CONDITIONAL"]
  Decision --> Backend["Backend executes or denies"]
~~~

These layers are interconnected but cannot substitute for one another. Successful authentication does not mean the user is allowed to do everything. Being the owner of a component does not prove a user logged in with the right identity. Groups recorded in the Catalog do not automatically create permissions for plugins.

## 3. Ownership Metadata in the Software Catalog

### 3.1. The spec.owner Field

In the Catalog descriptor format, spec.owner typically references a User or Group accountable for the entity.

Example of a component belonging to Group Payments:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
~~~

An API can have its own owner:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  definition: |
    openapi: 3.0.0
    info:
      title: Payments API
      version: 1.0.0
    paths: {}
~~~

The Catalog can generate corresponding relations:

- ownedBy: the current entity is the responsibility of a User or Group.
- ownerOf: the User or Group owns the entity.

These relations support discovery, displaying owners, filtering lists, and navigating between entities and responsible teams.

### 3.2. User and Group Entities

A Group can be described using a descriptor:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
  description: Payments platform engineering team
spec:
  type: team
  profile:
    displayName: Payments
    email: payments@example.internal
  children: []
~~~

A User can reference Groups they belong to:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: linh.nguyen
spec:
  profile:
    displayName: Linh Nguyen
    email: linh.nguyen@example.internal
  memberOf:
    - group:default/payments
~~~

Common organizational relations:

| Field | Meaning |
| --- | --- |
| Group spec.children | Direct child groups |
| User/Group spec.memberOf | Groups of which the user or group is a member |
| Entity spec.owner | User or Group accountable for the entity |

The organizational model helps the portal know which groups a user belongs to and which group owns a component. However, membership data must be synced and governed from a trusted source. If anyone could declare themselves a member of Group Payments in an unreviewed YAML file, any membership-based policy could be manipulated.

### 3.3. Owner Is Not Necessarily a Direct Operator

A component is usually owned by a Group so accountability does not depend on one individual. Team members may change over time while the component's owner stays stable.

In other cases, an entity may belong to a specific User. Choosing User or Group should reflect the organization's operating model:

- Use Group when accountability belongs to a team.
- Use User when accountability genuinely rests with one individual.
- Use consistent owners across entities belonging to the same service/system.
- Require a review workflow when transferring owners, especially for production entities or sensitive integrations.

Do not assign a broad group like platform-admins as the default owner for every component just to avoid ownerless entities. That destroys the value of accountability information.

## 4. Authentication and Identity Resolution

### 4.1. Authentication Verifies the User

Authentication determines whether a user has proven their identity to the system. Backstage can integrate with your organization's login providers and SSO systems.

General flow:

1. User opens the portal.
2. Backstage redirects the user to the configured identity provider or login mechanism.
3. The identity provider authenticates credentials and returns the result.
4. Backstage establishes identity/credentials for the session.
5. Subsequent requests can be identified as originating from the signed-in principal.

Distinguish user login tokens from server integration tokens. A user token represents a user's identity and permissions in a given context; a Git provider token or service credential may represent a workload. Never use one token type in place of the other.

### 4.2. Identity Resolution Maps Identities to User Entities

After authentication, Backstage needs to know which User entity corresponds to the principal. The sign-in resolver performs this mapping per provider configuration.

Example external identity:

~~~text
IdP subject: 00u12345
Email: linh.nguyen@example.internal
Username: linh.nguyen
~~~

Can be mapped to:

~~~text
user:default/linh.nguyen
~~~

The external identifier and Catalog entity reference do not need to be identical. The resolver must use stable attributes and organization-approved rules; do not trust a self-reported email field if that email is unverified.

Principles:

- Prefer subjects or stable identifiers issued by the IdP.
- Validate verified domains/emails when used as mapping conditions.
- Do not let a user pick another User entity by tampering with client data.
- Avoid mapping multiple distinct accounts to the same principal unless intentional.
- Establish procedures for username changes, email changes, departing employees, and locked accounts.

### 4.3. Syncing Users/Groups Is Not Signing In

Catalog providers can import Users and Groups from LDAP, Microsoft Entra ID, GitHub organizations, or other identity sources. The provider is responsible for updating organizational entities on the schedule or events supported by the integration.

This is a separate flow from the sign-in resolver:

| Component | Responsibility |
| --- | --- |
| Sign-in provider/resolver | Authenticates and maps the signed-in user to a principal/User |
| Organization entity provider | Syncs Users, Groups, and memberships into the Catalog |
| Software Catalog | Stores entities and organizational relations for plugins to query |
| Permission policy | Decides what a principal is allowed to do with which resources |

If a user logs in successfully but their User entity is not synced, policies needing Catalog data may fail to evaluate owner/membership conditions as expected. If a Group exists in the Catalog but the sign-in resolver maps to the wrong User, accurate membership still will not help policies recognize the right principal.

## 5. Authorization and the Permission Framework

Authorization answers whether a principal is permitted to perform a specific action. Backstage provides the Permission Framework for plugins to declare permissions and for the backend to evaluate decisions.

An access decision should evaluate at minimum:

- Principal: who is making the request?
- Permission/action: are they trying to read, create, update, delete, or execute?
- Resource: which entity, template, task, or resource is being acted upon?
- Context: what status, environment, owner, membership, or extra conditions apply?

~~~mermaid
flowchart LR
  Principal["Principal<br/>user:default/linh.nguyen"]
  Permission["Permission<br/>catalog.entity.delete"]
  Resource["Resource<br/>component:default/payments-api"]
  Context["Context<br/>environment, owner, membership"]
  Eval["Permission policy / evaluator"]
  Result{"Decision"}
  Principal --> Eval
  Permission --> Eval
  Resource --> Eval
  Context --> Eval
  Eval --> Result
  Result -->|"ALLOW"| Allow["Allow"]
  Result -->|"DENY"| Deny["Deny"]
  Result -->|"CONDITIONAL"| Cond["Apply conditions<br/>on resource"]
~~~

The Permission Framework enables plugins to declare permissions, permission policies to determine outcomes, and plugins/backends to integrate enforcement at execution points. A permission can apply to a specific action or to a resource type.

### 5.1. Permissions Are Not Just Role Names

Role names like developer, maintainer, and platform-admin are ways of grouping permissions at the policy/RBAC layer. The Permission Framework needs to know the concrete action being requested.

Example matrix:

| Permission | Resource | Meaning |
| --- | --- | --- |
| Catalog entity read | Component or API | View entity metadata |
| Catalog entity create | Catalog entity | Register/create entities per granted rights |
| Catalog entity delete | Catalog entity | Delete entity from the Catalog |
| Scaffolder task create | Template/task | Start a template execution |
| Scaffolder action execute | Action | Allow executing a protected action |
| Custom deploy permission | Service/environment | Request deployment to a specific environment |

Not all plugins share the same permissions. Each plugin must declare and check the permissions its actions require. Permission to read an entity does not automatically grant permission to run templates or deploy that service.

### 5.2. Allow, Deny, and Conditional

A permission policy can return three decision types:

- **ALLOW:** permits the request for the queried permission.
- **DENY:** rejects the request.
- **CONDITIONAL:** permits when a condition on the resource is satisfied; the plugin must support and enforce that condition.

Conditional authorization is useful when policies depend on entity attributes. For example, a user may read a component if they belong to the component's owner Group, or a maintainer may only deploy services owned by their team to staging.

A condition that is not enforced in the backend provides no real protection. If a plugin receives a conditional decision yet still returns all data, that policy has been bypassed. Therefore, verify that a plugin's resource permission integration actually applies the rule before returning data or executing an action.

### 5.3. Owner Can Be a Policy Input, Not the Policy Itself

An organization might choose rules such as:

- Members of the owner Group can read component details.
- Only maintainers of the owner Group can edit metadata.
- Only the platform team can modify integration settings.
- Only the release team can deploy to production.
- The security team has audit read permissions for metadata without necessarily editing service configs.

These are rules defined by the organization in a permission policy or RBAC system. The owner relation supplies data for the policy to evaluate; it does not generate those rules by itself.

Example with the same owner:

~~~yaml
spec:
  owner: group:default/payments
~~~

The following policy could be applied:

| Requester | Action | Outcome Under Example Policy |
| --- | --- | --- |
| Payments member | Read metadata | ALLOW |
| Payments member | Edit metadata | ALLOW if holding maintainer role |
| Payments member | Deploy production | ALLOW only if holding release role |
| Member of another team | Read internal public metadata | ALLOW |
| Member of another team | Delete entity | DENY |
| Platform administrator | Modify integration config | ALLOW per separate admin rights |

This table is an example policy, not default behavior automatically enforced by Backstage.

## 6. Permission Policy and Backend Enforcement

### 6.1. Permissions Declared by Plugins

Plugins can declare permissions to describe protected actions. The illustrative example below conveys the concept of declaring a deployment-status read permission:

~~~typescript
const deploymentReadPermission = createPermission({
  name: 'platform.deployment.read',
  attributes: {
    action: 'read',
  },
});
~~~

This is a conceptual structure example; exact imports, permission registration, and types must follow the package/API of your Backstage version.

Permissions need stable names, clear action descriptions, and resource types if the plugin supports resource-based permissions. Avoid creating a catch-all permission like platform.admin for many unrelated actions.

### 6.2. Policy Evaluates Requests

A permission policy receives the queried permission and principal info, then produces a decision. Pseudocode example:

~~~typescript
async function evaluate(request, principal) {
  if (request.permission.name === 'platform.deployment.read') {
    if (principal.groups.includes('group:default/platform')) {
      return { result: 'ALLOW' };
    }
    return { result: 'DENY' };
  }

  return { result: 'DENY' };
}
~~~

This is pseudocode explaining the logic, not an implementation to copy directly into Backstage. In a real application, the policy must use principal/credentials supplied by Backstage, normalize entity references, and handle errors when identity or group membership data is unavailable.

A production policy must answer:

- Who can modify the policy and review those changes?
- Which source validates Group membership?
- What happens when a principal lacks a User entity?
- Do any permissions apply by environment or resource type?
- How are ALLOW/DENY decisions audited?
- How are denial scenarios tested?

### 6.3. The Backend Must Check Permissions at Execution Points

The frontend can hide buttons or menus when a user lacks permission. That improves UX, but it is not a security boundary. Users can still call APIs directly using curl, scripts, or DevTools.

The backend must perform authorization before:

- returning sensitive data;
- modifying entities or metadata;
- starting a Scaffolder task;
- running actions with side effects;
- accessing secrets or calling external systems;
- executing deployments or infrastructure changes.

Example processing flow:

~~~text
HTTP request
   |
   v
Authenticate request
   |
   v
Resolve principal
   |
   v
Load resource context
   |
   v
Authorize permission
   |
   +---- DENY ------> Return forbidden
   |
   +---- ALLOW -----> Execute operation
   |
   +---- CONDITIONAL -> Evaluate resource rule
                         |
                         +-- pass --> Execute
                         +-- fail --> Return forbidden
~~~

Do not check permissions on only one UI route and assume other backend endpoints are protected. Every entry point capable of performing the same action must be checked under consistent policies.

## 7. Applying This to Catalog, Software Templates, and DevOps Integrations

### 7.1. Reading Catalog Entities

An organization may let all employees read a component's name, description, and owner, while restricting certain operational metadata to owning team members.

For example:

- Internal public metadata: name, description, lifecycle, owner.
- Restricted metadata: internal annotations, operational info, or links to restricted systems.
- Administrative actions: registering, modifying, or deleting entities.

Distinguish entity read permissions from access permissions to target systems linked by the entity. The Catalog displaying a dashboard URL does not grant access to that dashboard.

### 7.2. Software Templates

Templates that create repositories or infrastructure resources can cause side effects. Do not use the template entity's owner as the sole condition deciding who can run the template.

You can design permission tiers:

| Action | Recommended Controls |
| --- | --- |
| View template | Template read permission |
| Create experimental repository | Task creation permission and org/repo restrictions |
| Run infrastructure-creating action | Action permission, allowlist, and scoped credentials |
| Create production resource | Dedicated role, approval, or gated workflow |
| View task logs | Task read permission and sensitive-data scrubbing |

A person may be allowed to read a template without being allowed to run it. Someone may run a template to create a repository without being allowed to execute an action granting cloud admin access. Every sensitive action requires separate controls.

### 7.3. CI/CD and Kubernetes Integrations

Suppose component payments-api belongs to Group Payments. A deployment plugin can use owner as an attribute to identify the accountable team, while still enforcing separate policies:

- Developers can view pipeline status.
- Maintainers can trigger staging deployments.
- Release managers can request production deployments.
- Platform administrators can alter cluster configurations.
- Security auditors can view audit records.

The backend must accurately resolve the target environment and resource, then evaluate the corresponding permission. Never trust an environment, entity reference, or role sent by the frontend unless the backend validates and checks it.

## 8. Designing a Trustworthy User/Group Model

Permission policies based on owner or membership are only accurate when organizational data is well-governed.

### 8.1. Choosing a Source of Truth for the Organization

Identity sources commonly include:

- Identity provider/SSO: authenticates users and provides subjects.
- HR directory or directory service: personnel and group information.
- LDAP/SCIM: syncs Users, Groups, and memberships.
- Git provider organization: development groups or repository-based teams.
- Catalog descriptors: metadata declared and reviewed in Git.

Do not let multiple sources overwrite the same owner or membership field without precedence rules. Determine who owns User/Group data and how out-of-sync sources are handled.

### 8.2. Managing Memberships

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
spec:
  type: team
  children: []
  members:
    - linh.nguyen
    - minh.tran
~~~

Exact field structures for Groups/Users and how providers generate memberships must comply with the descriptor format or corresponding provider. When using an organization provider, memberships can be populated from an external source rather than maintained manually in YAML.

Processes needed:

1. When staff join a team, update membership in the authoritative source.
2. Sync changes into the Catalog.
3. Verify the user maps to the right principal.
4. Test permission policies using the updated membership.
5. When staff transfer teams or leave, revoke memberships and sessions/tokens per IdP procedures.
6. Verify old permissions are no longer granted after syncing.

### 8.3. Avoiding Stale Ownership and Stale Membership

An entity with a nonexistent owner, a Group with no members, or an inactive User degrades data quality and can affect authorization decisions.

Recommended checks:

- Owner references must point to existing User/Group entities.
- Owner Groups must have at least one accountable person or process.
- Memberships must sync periodically.
- Accounts disabled at the IdP must be handled in Backstage.
- Owner transfers require review and history tracking.
- Permission policies must never treat missing data as default authorization.

## 9. Example Policy Design for a Portal

Suppose an organization has three groups:

- Payments: develops payment services.
- Platform: operates the portal and deployment platform.
- Security: governs policies and audits.

A simple permission matrix:

| Principal/Role | Read Catalog | Edit Owner Metadata | Run Dev Template | Deploy Staging | Deploy Production |
| --- | --- | --- | --- | --- | --- |
| Internal employee | Yes | No | Yes, per allowlist | No | No |
| Payments maintainer | Yes | Yes for Payments components | Yes | Yes for Payments services | No |
| Platform operator | Yes | Yes within support scope | Yes | Yes | Yes per release process |
| Security auditor | Yes | No | No | No | No |
| External guest | Per allowlist | No | No | No | No |

This matrix is an example for discussion; real policies must be based on the organization's data classification, control requirements, and approval workflows.

### 9.1. Example Decision by Owner and Action

A policy may evaluate factors such as:

~~~text
ALLOW catalog.entity.read
  WHEN entity.visibility = internal

ALLOW catalog.entity.update
  WHEN principal is maintainer of entity.owner

ALLOW deployment.staging
  WHEN principal is release-member of entity.owner

ALLOW deployment.production
  WHEN principal has production-release role
   AND approval is valid

DENY all unmatched sensitive actions
~~~

This is an illustrative policy, not Backstage configuration syntax. It shows that owner is an input defining resource scope; execution permissions still depend on role, action, environment, and approvals.

### 9.2. Entity-Level Permissions and Permission Conditions

With resource-based permissions, plugins may need to evaluate conditions on entities rather than making a blanket ALLOW/DENY decision for an entire resource type. For example, a policy might allow reading an entity if the requester belongs to the owner Group.

To achieve this:

1. The plugin declares permissions and resource types.
2. The backend integrates the permission framework with resource authorization.
3. The policy returns the appropriate decision, which may be conditional.
4. The plugin supplies resource data and applies the condition before returning results.
5. Test entities with matching owners, different owners, missing owners, and unmapped principals.

Not every plugin supports conditional permissions. If a plugin only supports action-level permissions, design appropriate enforcement or extend the integration instead of assuming conditions are applied automatically.

## 10. Testing and Auditing Authorization Decisions

A sound policy must be tested for both allow and deny cases. Testing only with an admin user can create the illusion that everything works while the policy accidentally grants overly broad access.

### 10.1. Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Valid logged-in user, member of owner Group | Permissions granted according to role and action |
| Valid logged-in user, not member of owner Group | Only general permissions allowed by policy |
| User without a User entity in Catalog | Does not receive owner-based permissions by default |
| Entity missing an owner | No owner-based permissions granted |
| Invalid owner reference or nonexistent Group | Report data error; do not guess an owner |
| User left the Group | Permissions relying on old membership revoked after sync per policy |
| User calls API directly even though UI hides button | Backend still denies when lacking permission |
| Template has sensitive action | Action is checked for permissions separately |
| User has staging rights but not production rights | Production deployment is denied |
| Permission service unavailable | Handled per org fail-safe policy, never bypasses checks |

### 10.2. Audit Logging

When recording an authorization decision, store sufficient context for investigation:

- authenticated principal or subject;
- requested permission/action;
- resource reference and environment;
- ALLOW/DENY/CONDITIONAL decision;
- policy version or rule identifier if applicable;
- request/correlation ID;
- timestamp and execution outcome.

Do not log access tokens, refresh tokens, passwords, cookies, or secrets in audit logs. Restrict who can read logs and set appropriate retention policies.

### 10.3. Tracking Ownership Changes

When an owner changes from Group A to Group B, track:

- Who proposed and who reviewed the change?
- Where was the source of truth updated?
- Has the Catalog ingested the new owner yet?
- Does the policy use the new owner immediately after refresh?
- Does the old team still retain rights from independent roles or memberships?
- Does the new team have accountable owners assigned?

Changing owner metadata does not automatically revoke credentials or permissions in Git providers, Kubernetes, cloud IAM, or CI/CD. Those systems may require separate updates.

## 11. Practice Lab: Owner Does Not Grant Production Deploy Permission

### Objective

Model a component belonging to Group Payments and design a policy such that team members can view info, but only users with the release role are permitted to deploy to production.

### Step 1 — Create Entities and Organization

Create Group:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
spec:
  type: team
  children: []
~~~

Create Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
~~~

Create User entities and memberships from a trusted organizational source. Do not let users edit their own memberships to gain permissions.

### Step 2 — Authentication and Identity Mapping

- Configure a sign-in provider suited to the lab environment.
- Define a resolver mapping authenticated identities to user:default/...
- Verify the logged-in user maps to the right User entity.
- Sync Group Payments and memberships into the Catalog.
- Verify membership and owner relations.

### Step 3 — Define Permissions

Create illustrative permissions:

- Read component metadata.
- Edit component metadata.
- Create Scaffolder task.
- Deploy staging.
- Deploy production.

Build a policy using principal, role, and owner relations per the selected matrix. Production deployment permission requires the release role and valid approval; owner metadata alone is insufficient.

### Step 4 — Backend Enforcement

- Place permission checks on the deployment execution endpoint.
- Derive entity and environment from authenticated/controlled data.
- Never trust role or owner sent by the frontend.
- Return an appropriate forbidden error when the user lacks permission.
- Only invoke CI/CD or Kubernetes after authorization succeeds.

### Step 5 — Testing

Test at least four cases:

1. Payments member with read permission but no release role: can read metadata, production deploy is denied.
2. Payments release member: allowed to deploy under policy conditions.
3. User outside Payments: cannot edit metadata or deploy service if policy does not grant rights.
4. User who left Payments: after membership sync, permissions based on old membership no longer apply.

### Completion Criteria

| Criterion | Evidence |
| --- | --- |
| Accurate owner | Catalog entity displays owner Group Payments |
| Accurate identity | Signed-in principal maps to the right User entity |
| Trusted membership | Group membership comes from a governed source |
| Policy separates actions | Read, update, staging, and production have distinct decisions |
| Backend enforcement | Direct API calls are still denied when lacking permissions |
| Owner does not grant implicit rights | Owner group members do not automatically get production deploy rights |
| Useful audit | Logs contain principal, permission, resource, and decision without secrets |

## 12. Common Pitfalls

| Pitfall | Consequence | Correct Understanding |
| --- | --- | --- |
| Having spec.owner means full rights | Owner group members may be over-privileged | Owner only describes accountability |
| Successful login means full plugin access | Authentication confused with authorization | Every action needs appropriate permissions |
| Catalog Users/Groups auto-create roles | Membership and roles conflated | Roles/policies are separate access governance configs |
| Hiding UI buttons is enough | APIs can still be called directly | Backend must enforce permissions |
| Trusting groups sent by client | Users can spoof memberships | Obtain principal from verified credentials and trusted org data |
| Allowing all requests when owner is missing | Missing metadata becomes an access bypass | Handle missing data with fail-safe policies |
| Changing owner updates cloud permissions | External permissions may persist | Sync Git, CI/CD, cloud, and Kubernetes IAM separately |
| One permission for all actions | Hard to control and audit | Separate read, update, delete, execute, and deploy |
| Conditional decision not applied | Plugin may return data regardless of condition | Resource permission integration must enforce conditions |
| Group membership not synced | Policy evaluates against stale data | Define source of truth and sync cadence |

## 13. Ownership and Authorization Design Checklist

- [ ] Every critical entity has a valid User or Group owner.
- [ ] Owner reflects the actually accountable team.
- [ ] Users and Groups are synced from an authoritative identity source.
- [ ] Sign-in resolver maps principals accurately to User entities.
- [ ] Ownership relations are never treated as permissions.
- [ ] Plugins declare permissions for every protected action.
- [ ] Policies distinguish read, create, update, delete, execute, and deploy.
- [ ] Backend checks permissions on every endpoint with side effects or restricted data.
- [ ] Frontend permission checks are used solely to tailor UX.
- [ ] Conditional permissions are only used when the plugin actually enforces resource conditions.
- [ ] Default access is never granted when principal, owner, or membership is missing.
- [ ] Production access has dedicated conditions and approvals.
- [ ] Tests exist for non-group users, stale memberships, missing owners, and direct API calls.
- [ ] Audit logs never record tokens or secrets.
- [ ] Owner change and team departure processes cover Catalog, IdP, and related DevOps systems.

## References

- [Backstage — Software Catalog Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/): User, Group, Component structures, and owner field.
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/): ownedBy, ownerOf, and membership relations.
- [Backstage — Authentication](https://backstage.io/docs/auth/): authentication, sign-in providers, and identity resolvers.
- [Backstage — Permission Framework](https://backstage.io/docs/permissions/overview/): permissions, policies, and authorization integration.
- [Backstage — Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/): how to build policies evaluating requests.
- [Backstage — Permission Integration](https://backstage.io/docs/permissions/plugin-authors/01-setup/): declaring permissions and integrating enforcement in plugins.

> **Version note:** Authentication, permission policy, and plugin integration APIs may vary across Backstage versions. Policy examples in this lesson include pseudocode to illustrate principles; use the packages and APIs of the version pinned in your repository during actual implementation.
