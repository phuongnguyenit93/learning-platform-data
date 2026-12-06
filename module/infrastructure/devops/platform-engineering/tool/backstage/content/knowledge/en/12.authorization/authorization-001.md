# Role of the Permission Framework in Controlling Actions and Data

## Learning Objectives

After completing this lesson, you will be able to:

- Explain how the Backstage permission framework controls actions and data.
- Distinguish between authentication, authorization, permission, policy, resource, rule, and enforcement.
- Describe the flow from a plugin sending an authorization request to a central policy and the plugin enforcing the decision.
- Distinguish basic permissions from resource-attached permissions; understand `ALLOW`, `DENY`, and `CONDITIONAL` results.
- Design policies based on groups, ownership, and resource attributes.
- Integrate permission checks into backend routes and frontend UI; filter data conditionally to prevent leaks.
- Apply these principles to Software Catalog, Software Templates, TechDocs, and DevOps plugins.

## 1. Why Does Backstage Need a Permission Framework?

A developer portal typically contains data and operations with varying levels of sensitivity. Engineers may need to view Components and operational documentation; service owners may be allowed to update metadata; the platform team may be allowed to create templates or change deployment configurations; certain operations such as deleting entities or triggering production deployments need tighter restrictions.

If each plugin writes its own authorization conditions in an ad-hoc manner, an organization will struggle to maintain consistent policies. One plugin might check a group name in a route handler, another might compare emails, and a third might only hide a button in the UI. These fragmented approaches easily create security gaps, are hard to test, and are difficult to change when team structures or ownership rules evolve.

The **permission framework** provides a shared mechanism so that:

1. Plugins declare the actions that need protection.
2. A central policy decides whether a user is allowed to perform that action.
3. Plugins receive the decision and enforce it at the API or data-processing layer.
4. For per-resource data, the policy can return conditions so the plugin filters data accurately.

The framework enables plugins to share a common authorization model, while organizations still choose how to express policies such as RBAC, ABAC, or custom logic.

## 2. Authentication and Authorization Are Two Different Concerns

Before authorizing, Backstage needs to know who is sending the request. This is the job of **authentication**:

- Authenticating the user via an identity provider.
- Creating an identity in Backstage, typically linked to a User entity.
- Determining related details such as the groups the user belongs to.

**Authorization** answers the next question: is that identity allowed to perform a specific action on specific data or a specific resource?

| Concept | Question | Example |
| --- | --- | --- |
| Authentication | Who is sending the request? | The user is mapped to `user:default/alex` |
| Authorization | What is that person allowed to do? | Alex is allowed to read entities owned by his group |
| Permission | Which action is being requested? | Read entity, create template task, trigger deployment |
| Policy | Which rule determines access? | Only the owner or members of the Platform group can delete an entity |
| Enforcement | Where is the decision applied? | The backend rejects the API call or filters returned records |

A successful sign-in does not mean the user is allowed to access every API. Similarly, having a User entity in the Catalog does not automatically grant ownership rights; the policy must use identity and ownership information to make a decision.

## 3. Permission Framework Architecture

~~~mermaid
flowchart TD
    U[User / client] -->|API request or UI action| P[Backstage plugin]
    P -->|Permission + credentials| PB[Permission backend]
    PB --> POL[Central Permission Policy]
    POL -->|ALLOW / DENY / CONDITIONAL| PB
    PB --> P
    P -->|Enforce decision| DATA[(Business data / resource)]
    P --> UI[Response / UI state]
    IDP[Auth provider + identity resolver] --> ID[Backstage identity and group claims]
    ID --> POL
~~~

Key components:

| Component | Responsibility |
| --- | --- |
| **Plugin** | Defines permissions for actions; sends check requests; enforces decisions on the backend |
| **Permission backend** | Receives authorization requests and forwards them to the configured policy |
| **Permission policy** | Reads the permission and identity; returns a decision according to organizational rules |
| **Permission definitions** | Identifies an action with a unique name, attributes, and optionally a resource type |
| **Resource and rule** | Describes the object to protect and conditions that can be applied to that object |
| **Frontend integration** | Shows, hides, disables, or redirects UI based on permissions to improve user experience |
| **Auth/Identity** | Provides identity and ownership claims to the policy |

A core principle: **policy decides, plugin enforces**. The permission backend does not automatically protect every route of every plugin. A plugin must integrate the permission framework and apply decisions in its own data-processing flow.

## 4. A Permission Is a Contract Describing an Action

In Backstage, an action a user can perform is represented by a uniquely named permission. For example:

- Reading an entity in the Catalog.
- Creating or unregistering an entity.
- Viewing or executing a template.
- Reading documentation or deployment data.
- Triggering a deployment or updating plugin configuration.

A permission can have attributes describing the action, such as `read`, `create`, `update`, or `delete`. The name and attributes are published by the plugin; the policy can use them to identify the request.

Example of declaring a basic permission for a deployment plugin:

~~~ts
import { createPermission } from '@backstage/plugin-permission-common';

export const deploymentRunPermission = createPermission({
  name: 'deployment.run',
  attributes: { action: 'execute' },
});

export const deploymentPermissions = [deploymentRunPermission];
~~~

This permission is not tied to a specific deployment. The policy can decide based on user groups, environment, or a global condition.

A resource-attached permission adds `resourceType`:

~~~ts
export const deploymentReadPermission = createPermission({
  name: 'deployment.read',
  attributes: { action: 'read' },
  resourceType: 'deployment',
});
~~~

Now the policy can distinguish general permission to read deployments from permission to read a specific deployment. The plugin needs to register the permission and corresponding resource type/rules so the framework knows how to evaluate conditional decisions.

Permission definitions should be placed in a shared plugin package (e.g., `*-common`) so the backend, frontend, and policy module can all reference them. This avoids making the policy depend directly on the internal implementation of the backend plugin.

## 5. Policy Is Where the Authorization Model Is Expressed

Backstage does not force an organization to use a single authorization model. Policies can be written in several ways:

| Model | Way of thinking | Example |
| --- | --- | --- |
| RBAC — Role-Based Access Control | Permissions are tied to roles/groups; users receive permissions via membership | Members of `group:default/platform-operators` can run deployments |
| ABAC — Attribute-Based Access Control | Permissions depend on attributes of the user, resource, or environment | Only an entity's owner can edit its metadata |
| Relationship/ownership-based | Permissions are based on the relationship between the user and the resource | Members of the owner group can unregister a Component |
| Hybrid policy | Combines role, ownership, environment, and state | Owners can deploy to staging; production also requires the release managers group |

The permission framework decouples policy from plugin. The plugin asks “is this action allowed?”, while the policy decides using the organization's rules. When an organization moves from simple RBAC to a combined RBAC/ABAC model, the policy can be updated without rewriting all routes in plugins that have properly integrated the framework.

### 5.1. What Information Does the Policy Receive?

The policy receives a request containing the permission being queried and user information if available. In the current API, a policy typically implements `PermissionPolicy.handle(request, user?)`.

User information may be absent, for example when a request has no user identity or the principal is not a user. Therefore, the policy must safely handle the case where `user` is `undefined`.

For group-based policies, Backstage needs an identity resolver that provides group membership upon sign-in. `UserInfoService` can return `userEntityRef` and `ownershipEntityRefs` so the policy can check permissions for the User and related Groups.

For example, if a Catalog entity has `spec.owner: group:default/team-checkout`, an owner-based policy only works properly when Alex's identity has an ownership claim matching `group:default/team-checkout`. Writing `spec.owner` in YAML alone does not verify that Alex is a member of that group.

### 5.2. Do Not Allow Every Permission by Default

In a scaffolded policy module, a starter example may return `ALLOW` for all requests to confirm the framework is wired correctly. This is only a test configuration. In production, the policy needs explicit rules and should handle unrecognized permissions by denying or requiring explicit configuration.

If a policy only checks a few permissions and defaults to `ALLOW`, every remaining permission integrated by plugins will be granted. This can accidentally open permissions to delete, modify, or run sensitive tasks.

## 6. Three Decision Types: ALLOW, DENY, and CONDITIONAL

A permission policy can return three types of results:

| Decision | Meaning | How the plugin handles it |
| --- | --- | --- |
| `ALLOW` | The action is allowed | Continue processing |
| `DENY` | The action is denied | Stop the operation and return an appropriate authorization error |
| `CONDITIONAL` | The policy cannot decide without examining a specific resource; allow only when conditions hold | The plugin/resource owner applies the conditions to the resource or data query |

### 6.1. Basic Permissions

Basic permissions are not tied to a specific resource. For example, `deployment.run` can be decided by membership:

- Members of `platform-operators` can run deployments.
- Members of `release-managers` can run production deployments.
- Other users are denied.

For basic permissions, the policy typically returns `ALLOW` or `DENY`.

### 6.2. Resource Permissions

Resource permissions are attached to a resource type such as a Catalog entity, deployment, secret record, or plugin record. Access can depend on resource attributes:

- Is the user the owner?
- Which System does the resource belong to?
- Does the resource have the label `environment: staging`?
- Is the resource within the scope of a group managed by the user?

The policy may not directly load resources to check them. Instead, it returns typed conditions that the plugin owning the resource will enforce.

### 6.3. Conditional Decisions Decouple Policy from Data Structures

For example, a policy wants to allow only owners to delete a Catalog entity:

~~~ts
import { AuthorizeResult, isPermission } from '@backstage/plugin-permission-common';
import { UserInfoService } from '@backstage/backend-plugin-api';
import {
  PermissionPolicy,
  PolicyDecision,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';
import {
  catalogConditions,
  createCatalogConditionalDecision,
} from '@backstage/plugin-catalog-backend/alpha';
import { catalogEntityDeletePermission } from '@backstage/plugin-catalog-common/alpha';

export class CustomPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isPermission(request.permission, catalogEntityDeletePermission)) {
      const ownershipRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
        : [];

      return createCatalogConditionalDecision(
        request.permission,
        catalogConditions.isEntityOwner({ claims: ownershipRefs }),
      );
    }

    // Illustrative example following a deny-by-default principle.
    return { result: AuthorizeResult.DENY };
  }
}
~~~

The illustrative code uses Catalog exports located under `/alpha` in the current API; verify against your project's Backstage version before using. `ownershipRefs` are retrieved from the authenticated identity; if there is no user, an empty list ensures the owner condition grants no access.

The policy does not have to load each entity itself to compare owners. It returns the `isEntityOwner` condition; the Catalog plugin understands its own rules and evaluates the condition on the entity. As a result, the policy does not need to know storage details or the Catalog's internal schema.

## 7. Rule, Condition, and Resource Type

These three concepts typically go together with conditional decisions:

- **Resource type:** the type of object a permission protects, such as `catalog-entity` or `deployment`.
- **Rule:** a function that checks whether a resource meets criteria, e.g., an entity has a specific annotation or a deployment belongs to the staging environment.
- **Condition:** a rule bound with parameters, e.g., `isEntityOwner({ claims: [...] })`.

For the Catalog plugin, rules such as `isEntityOwner` or `hasAnnotation` are provided by the plugin. The plugin knows how to apply those rules to its entities.

For custom-developed plugins, the plugin author needs to:

1. Define the resource type and corresponding permissions.
2. Define typed rules for the resource.
3. Provide an `apply` function to check a resource in memory.
4. Provide `toQuery` to translate a condition into a filter that can run on the data source.
5. Register the permissions, resource type, and rules via `PermissionsRegistryService` when the plugin supports this registry API.
6. Export condition helpers so policy modules can use them without depending on internal data structures.

Example rule for a deployment:

~~~ts
// Structural illustration; resourceRef and query types must match the plugin's data layer.
const isInEnvironmentRule = createPermissionRule({
  name: 'IS_IN_ENVIRONMENT',
  description: 'Checks whether the deployment belongs to the specified environment',
  resourceRef: deploymentPermissionResourceRef,
  paramsSchema: z.object({
    environment: z.string(),
  }),
  apply: (deployment, { environment }) =>
    deployment.environment === environment,
  toQuery: ({ environment }) => ({
    property: 'environment',
    values: [environment],
  }),
});
~~~

`apply` describes the logic for a single resource; `toQuery` allows the data layer to translate the same condition into a query. The exact implementation depends on the plugin's database structure and filtering API.

## 8. Plugins Must Enforce Decisions on the Backend

When a backend route receives a request, it needs to:

1. Obtain the credentials of the principal sending the request.
2. Send the permission to check to `PermissionsService`.
3. Receive the decision.
4. If denied, stop processing.
5. Call business logic only after the decision has been applied.

Example of a basic permission in a backend plugin using the New Backend System:

~~~ts
const credentials = await httpAuth.credentials(request, { allow: ['user'] });
const [decision] = await permissions.authorize(
  [{ permission: deploymentRunPermission }],
  { credentials },
);

if (decision.result !== AuthorizeResult.ALLOW) {
  throw new NotAllowedError('You are not allowed to run this deployment');
}

await deploymentService.run(request.body);
~~~

In a plugin, `permissions` is typically obtained via `coreServices.permissions`; `httpAuth` helps extract credentials from the request. For APIs serving service principals or background jobs, explicitly define which principals are accepted instead of assuming every request is a user.

### 8.1. Do Not Check Permissions Only on the Frontend

The frontend can hide buttons, disable forms, or omit routes when a user lacks permission. However, users can still call the API directly with an HTTP client or modify requests in the browser.

Therefore:

- The backend must check permissions before reading/writing or performing side effects.
- Frontend checks only improve user experience and help prevent unnecessary operations.
- A route without permission enforcement is not automatically protected just because a policy is configured.
- Do not return sensitive data first and check whether the user has permission to view it afterward.

## 9. Filtering Data with Conditional Permissions

An important case is an API that returns a list of resources. Suppose `GET /deployments` may only return deployments the user is allowed to view.

If the plugin loads all records and checks each record in memory, this approach can:

- Consume significant memory and CPU when data is large.
- Make pagination hard to keep accurate.
- Accidentally leak the count or metadata of filtered-out records.
- Produce inconsistent authorization logic across endpoints.

Conditional permissions allow the policy to return conditions and the plugin to translate them into a filter at the data layer.

~~~ts
const [decision] = await permissions.authorizeConditional(
  [{ permission: deploymentReadPermission }],
  { credentials },
);

if (decision.result === AuthorizeResult.DENY) {
  throw new NotAllowedError();
}

const filter =
  decision.result === AuthorizeResult.CONDITIONAL
    ? transformConditions(decision.conditions)
    : undefined;

const deployments = await deploymentStore.list({ filter });
~~~

This snippet is an illustrative skeleton: `transformConditions` is created from the resource type's ruleset using `createConditionTransformer`; `deploymentStore.list` must actually apply the filter at the data source. If the decision is `ALLOW`, the plugin can return the full set that the endpoint normally permits; if `CONDITIONAL`, it returns only resources satisfying the conditions.

For Catalog, the plugin already provides resource rules and an entity filtering mechanism. For custom plugins, authors must implement `apply` and `toQuery` consistently; never ignore conditions when querying data.

### 9.1. Pagination Must Preserve Conditions

When an API supports pagination, the authorization filter must be applied before computing total record counts, cursors, or page sizes. Fetching a page first and filtering in memory can return incomplete pages, wrong totals, or leak information about unauthorized data.

Combine authorization conditions with search filters using appropriate logical operators such as AND, OR, and NOT at the data source. Policy conditions must be preserved across every page of results.

## 10. Frontend Integration: Reflecting Permissions in the UI

Backstage provides frontend utilities such as `RequirePermission` to protect routes or components based on permissions.

Example of hiding the Catalog Import page from users who lack entity creation permission:

~~~tsx
import { RequirePermission } from '@backstage/plugin-permission-react';
import { catalogEntityCreatePermission } from '@backstage/plugin-catalog-common/alpha';

const routes = (
  <FlatRoutes>
    <Route
      path="/catalog-import"
      element={
        <RequirePermission permission={catalogEntityCreatePermission}>
          <CatalogImportPage />
        </RequirePermission>
      }
    />
  </FlatRoutes>
);
~~~

The frontend can also use permission APIs/hooks to hide or disable action buttons. However, UI results may lag or change over a session; the backend must still re-check permissions when the actual request arrives.

Do not use frontend permission checks as the sole source of truth to decide whether an API call is permitted.

## 11. Applying to DEVOPS_BACKSTAGE Components

The permission framework helps establish consistent rules across self-service journeys. Verify whether each plugin publishes and enforces its corresponding permissions; do not assume every plugin is automatically protected.

| Component | Actions to control | Policy example |
| --- | --- | --- |
| Software Catalog | Read entity, update metadata, unregister entity | Users can read entities within scope; only owners or Catalog admins can edit/delete |
| Metadata ownership | View owner, change owner, or transfer responsibility | Only current owners or an admin group can change `spec.owner` |
| Software Templates | View template, execute template, view task output | Authorized groups can run templates; production templates require the release group |
| TechDocs | Read internal or sensitive documentation | Only groups authorized for the related docs/resources can read |
| CI/CD plugin | View deployments, trigger pipelines, rollback | Readers can view status; only operators can run; production requires an approval role |
| Portal admin plugin | Change configurations or integrations | Only the platform administrators group can perform these actions |

### 11.1. Catalog and Ownership Metadata

A Catalog entity can declare its owner as a User or Group. A policy can use the `isEntityOwner` rule with the user's ownership claims to decide who can act on the entity.

For example:

- Members of `team-checkout` can edit metadata for `component:default/checkout-api`.
- The Platform group can view all entities, but only specific individuals can unregister them.
- Entities belonging to a sensitive System may require additional role or environment conditions.

Ownership metadata must be governed at the source of truth. If `spec.owner` is wrong or the identity resolver fails to include group membership in ownership claims, an owner-based policy can wrongly deny legitimate users or grant overly broad scope.

### 11.2. Software Templates and Side Effects

Running a template can perform multiple actions: reading the template, accessing secrets, creating a repository, pushing code, opening pull requests, and calling deployment systems. Do not treat “run template” permission as implicit permission for all side effects.

Separate:

- Who can view the template?
- Who can execute the template?
- Who can create a repository in a specific organization?
- Who can write workflows or modify branch protection?
- Who can run the production deploy step?

External integration actions still require credentials and permissions in the corresponding SCM/CI/CD systems. Backstage permission policies do not replace GitHub, GitLab, or CI/CD system permissions.

### 11.3. TechDocs and Internal Documentation

If documentation contains sensitive internal information, identify enforcement points on both the frontend page and the backend serving the content. Hiding TechDocs links in the UI is not enough if URLs or storage endpoints remain directly accessible.

Check whether the plugin and publisher/storage in use support corresponding authorization. If not, design appropriate protection layers at the API, reverse proxy, or storage policy.

## 12. Enabling and Configuring the Permission Framework

The permission framework must be integrated into the backend and enabled in application configuration. For example:

~~~yaml
permission:
  enabled: true
~~~

With the New Backend System, the backend typically registers the permission backend plugin and a policy module:

~~~ts
const backend = createBackend();

backend.add(import('@backstage/plugin-permission-backend'));
backend.add(
  import('@internal/backstage-plugin-permission-backend-module-custom'),
);

backend.start();
~~~

In the example above, the custom module provides the organization's policy. When moving from the built-in allow-all module to a custom policy, remove the allow-all module from the backend:

~~~ts
// Do not keep the allow-all policy at the same time in production:
backend.add(
  import('@backstage/plugin-permission-backend-module-allow-all-policy'),
);
~~~

Backstage includes an allow-all policy module to bootstrap or verify the framework. If this module remains active, permission requests accepted by the policy will be allowed; simply enabling `permission.enabled` does not create a safe, restrictive rule set.

Before enabling enforcement in production:

1. Confirm the auth provider and identity resolver work.
2. Ensure group membership/ownership claims are populated accurately.
3. Write a policy with clear rules for sensitive permissions.
4. Check which plugins have defined and enforced permissions.
5. Replace the allow-all policy with the reviewed policy.
6. Test APIs directly, not just by clicking buttons in the UI.

Package names and module registration mechanisms may differ across versions/backend styles; refer to the guide for your version.

## 13. Permission Policy Design Workflow

### Step 1 — List Resources and Actions

List sensitive data and operations with side effects: reading entities, editing owners, running templates, publishing repositories, triggering deployments, reading private TechDocs, changing configuration.

### Step 2 — Define Permissions

Each permission needs a unique name, clear meaning, and a resource type if the decision depends on a resource. Avoid creating a single generic permission like `admin` covering every operation.

### Step 3 — Choose Policy Attributes

Base the policy on:

- User/Group membership.
- Catalog entity ownership.
- Resource attributes such as environment, domain, system, or classification.
- Action context such as staging/production or approval status.

### Step 4 — Design Decisions

Choose `ALLOW`/`DENY` for global actions; choose `CONDITIONAL` when decisions must be evaluated per resource. For data lists, use conditions to filter at the data layer.

### Step 5 — Integrate Backend Enforcement

Place permission checks before business logic and side effects. If an API returns a list, apply the filter before pagination/returning results. Ensure all direct call paths go through enforcement.

### Step 6 — Add Frontend Integration

Hide or disable buttons, routes, and forms that do not match the user's permissions. Provide clear messages and instructions on who to contact when denied.

### Step 7 — Test and Observe

Test allowed, denied, anonymous, service principal, multi-group user, and ownership-change scenarios. Log decisions at a level sufficient for investigation without logging tokens or sensitive data.

## 14. Testing Permissions and Common Pitfalls

| Scenario | Risk | How to verify |
| --- | --- | --- |
| Policy defaults to `ALLOW` | Unhandled permissions remain open | Check default branch and allow-all module |
| Hiding buttons only on the frontend | Users can still call the API directly | Send HTTP requests outside the UI |
| Backend checks permission but does not filter lists | Other users' data still appears | Check conditional filters at the data layer |
| Missing group membership in identity | Valid owners are denied | Check resolver and `ownershipEntityRefs` |
| Plugin has not integrated the permission framework | Policy does not protect that route | Check the plugin's permission definitions and backend enforcement |
| Policy uses the wrong `resourceType` | Conditional decision is incompatible with the plugin | Check resource reference and rule registry |
| Not handling `CONDITIONAL` | Plugin may wrongly deny or return too much data | Check `authorizeConditional` and filters |
| Filter applied after pagination | Wrong page counts or metadata leaks | Check query/filter before pagination |
| Not distinguishing user and service principals | Background jobs may receive the wrong policy | Identify principal and credential types |
| Unregistered permission | Policy or plugin fails to recognize the permission properly | Check permission registry and package definitions |

### 14.1. Minimum Test Suite

For each critical permission, cover these cases:

- Owner performing the action on their own resource.
- Non-owner performing the same action.
- Member of a role-granted group performing the action.
- Unauthenticated user or user without an identity.
- User belonging to multiple Groups with different permissions.
- Resource changing owner after the user has signed in.
- Request called directly via API instead of UI.
- List API with pagination and condition-based filtering.
- Denied permission causing no side effects in SCM/CI/CD.

## 15. Hands-On Exercises

### Exercise A — Distinguish Authentication and Authorization

An engineer signs in successfully via GitHub and is mapped to `user:default/linh`. However, this person cannot unregister Component `component:default/payments-api`.

Requirements:

1. Explain why a successful sign-in does not prove the user has permission to delete the entity.
2. Identify the identity/group membership information the policy needs.
3. Describe how to use an owner-based conditional permission to allow owners to delete entities.
4. Suggest where to inspect if the legitimate owner is still denied.

### Exercise B — Design Permissions for Software Templates

The portal has two templates: create staging service and create production service. Both create a repository; the production template also triggers a deployment pipeline.

Requirements:

1. List the permissions that should be separated.
2. Identify which groups may view, run, and approve the production template.
3. Distinguish permission to run the template from repository-creation and deployment permissions in external systems.
4. Describe how backend enforcement ensures users cannot call the API directly to bypass the UI.

### Exercise C — Conditional Permissions for Deployment Data

A DevOps plugin has thousands of deployments across multiple environments. Users may only view deployments of Systems they own; the Release Managers group can view all.

Requirements:

1. Define `deployment.read` and the resource type.
2. Choose attributes needed to determine owner/System.
3. Describe the `apply` and `toQuery` rules.
4. Explain why filtering at the data layer before pagination is necessary.
5. Provide test cases for owner, Release Manager, and a user belonging to no group.

### Exercise D — Analyze a Permission Bug

A user without permission to view private TechDocs can still access the content by pasting the URL directly into the browser.

Requirements:

1. Identify which part may only be protected on the frontend.
2. Check which endpoint/backend/storage is serving the content.
3. Propose enforcement where the data is actually returned.
4. Describe how to test direct URLs and access after logout.

## 16. Key Takeaways

The Backstage permission framework creates **a shared authorization contract** between plugins and organizational policies. Plugins define actions and resources; policies decide `ALLOW`, `DENY`, or `CONDITIONAL`; plugins enforce decisions on the backend and can reflect results on the frontend.

The framework does not automatically protect every endpoint, does not replace authentication, and does not force organizations to use exclusively RBAC or ABAC. For per-resource data, conditional permissions let policies express conditions while plugins take responsibility for applying them to resources or data queries. This is the foundation for consistently governing Catalog, Templates, TechDocs, and DevOps plugins in a developer portal.

## Official Reference Documentation

- [Permission Framework Overview](https://backstage.io/docs/permissions/overview/)
- [Permission Concepts](https://backstage.io/docs/permissions/concepts/)
- [Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/)
- [Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/)
- [Frontend Integration](https://backstage.io/docs/permissions/frontend-integration/)
- [Defining Custom Permission Rules](https://backstage.io/docs/permissions/custom-rules/)
- [Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/)
- [Resource Permission Checks](https://backstage.io/docs/permissions/plugin-authors/03-adding-a-resource-permission-check/)
- [Authorizing Paginated Data](https://backstage.io/docs/permissions/plugin-authors/04-authorizing-access-to-paginated-data/)
