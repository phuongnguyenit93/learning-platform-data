# Designing Policies by Group, Ownership, or Resource Attributes

## Learning Objectives

After completing this lesson in the **Authorization** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Distinguish permission, policy, decision, resource, rule, and enforcement in the Backstage Permission Framework.
2. Design policies based on groups (RBAC), entity ownership (ownership/ReBAC), and resource attributes (ABAC).
3. Combine Group membership, User identity, and Catalog metadata to make consistent decisions.
4. Choose between direct `ALLOW`/`DENY` decisions and `CONDITIONAL` decisions depending on the permission type.
5. Use built-in Catalog conditions or create custom permission rules to check System, annotations, labels, and business attributes.
6. Ensure the backend enforces decisions, the frontend only reflects permission status, and APIs are not left open.
7. Build a test matrix covering owners, group members, administrators, out-of-scope users, and resources with varying attributes.

## 1. The Authorization Problem in a Developer Portal

In **DEVOPS_BACKSTAGE**, Backstage combines Software Catalog, Software Templates, and TechDocs into a self-service portal for developers. The portal can display thousands of Components, APIs, Systems, Resources, and documents. The teams using the portal also have different responsibilities:

- The Payments team manages payment services.
- The Platform team manages templates and shared infrastructure.
- The Security team views entities with sensitive data classifications.
- Platform Admins administer configurations and handle portal-wide incidents.
- A developer may be able to view many services, but only perform certain operations on services owned by their team.

If only a single shared permission is used for all users, the portal cannot protect operations such as deleting entities, managing templates, running privileged workflows, or viewing restricted resources. If permission checks are written ad-hoc in individual routes, logic easily diverges and becomes hard to audit.

Backstage provides the **Permission Framework** to standardize this. Plugins declare the actions that can be protected; organizations write a central policy; plugin backends query the policy and enforce decisions. A policy can express RBAC, ABAC, ownership, or a combination of them.

## 2. What Components Make Up the Permission Framework?

| Component | Question answered | Example |
| --- | --- | --- |
| Permission | Which action is the user trying to perform? | `catalog.entity.delete` |
| Policy | Under which organizational rules is the action allowed? | Only the owner or Platform Admin can delete an entity |
| Subject / Identity | Who is performing the action? | `user:default/mai` and Group membership |
| Resource | Which object does the action affect? | Component `payment-api` |
| Rule | How is an attribute of the resource checked? | Entity belongs to System `commerce` |
| Condition | A rule bound with parameters to form a specific condition | `isEntityOwner` with the caller's claims |
| Decision | The result of policy evaluation | `ALLOW`, `DENY`, or `CONDITIONAL` |
| Enforcement | Which component blocks or allows the request to proceed? | Backend Catalog/Scaffolder plugin |

### 2.1. Permissions Are Defined by Plugins

A permission has a unique name and can carry attributes describing the action. The plugin owning the permission must publish it and integrate checks into its backend. For example, Catalog has permissions related to reading, creating, deleting, or refreshing entities; Scaffolder has permissions related to templates, tasks, and actions.

Specific permission names must be taken from the package/API of the plugin in use. An organization cannot protect an endpoint merely by inventing a permission name string if the backend plugin does not call the Permission Framework to check that string.

### 2.2. Policy Decides, Plugin Enforces

Two responsibilities must be kept separate:

1. **Decision:** the policy receives the permission and the caller's identity, then returns a decision.
2. **Enforcement:** the plugin backend applies that decision before reading data or performing the action.

For example, the policy states that Mai cannot delete `payment-api`. The Catalog backend must reject the request to delete that entity. If the frontend merely hides the Delete button while the backend route does not check permissions, users can still call the API directly.

~~~mermaid
sequenceDiagram
    participant U as User / Browser
    participant P as Plugin Backend
    participant F as Permission Framework
    participant C as Custom Policy
    U->>P: Call API or perform action
    P->>F: Request decision for permission
    F->>C: Send permission + identity
    C-->>F: ALLOW / DENY / CONDITIONAL
    F-->>P: Return decision
    P->>P: Enforce decision on request/resource
    P-->>U: Result or rejection
~~~

The Permission Framework does not automatically protect every route in every plugin. Only plugins that have integrated permissions have corresponding enforcement. During rollout, inventory critical plugins, APIs, and actions to know where protection is already in place.

## 3. Three Common Policy Models

RBAC, ownership, and ABAC address different dimensions. Backstage does not force an organization to pick a single model; a policy can combine them.

### 3.1. RBAC — Group-Based Permissions

RBAC (Role-Based Access Control) assigns permissions to roles, and users receive roles via Group membership.

For example:

| Group | Business permissions |
| --- | --- |
| `group:default/platform-admins` | Administer portal management features |
| `group:default/payments` | Manage Components owned by Payments |
| `group:default/security-reviewers` | View and inspect resources with security classifications |
| `group:default/template-maintainers` | Manage organization-approved templates |

Backstage typically represents Group membership in User entities and identity ownership references. The policy can check for Group references in this list.

The advantage of RBAC is that it is easy to explain and administer by team. The drawback is that a Group can be overly broad when access depends on individual entities or data attributes.

### 3.2. Ownership — Permissions by Ownership Relationship

Ownership checks whether a user or Group is the owner of an entity.

Example entity:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  namespace: default
spec:
  type: service
  owner: group:default/payments
  system: commerce
~~~

If Mai's identity has the ownership reference `group:default/payments`, the policy can allow Mai to perform owner-only operations on `payment-api`.

Ownership is useful when permissions vary per resource. People in Payments can manage Payments' Components; people in Platform can manage Platform's Components.

### 3.3. ABAC — Permissions by Resource Attributes

ABAC (Attribute-Based Access Control) relies on attributes of the subject, resource, and sometimes context.

For example:

- Only Security Reviewers can read entities with a `restricted` data-classification annotation.
- People in Platform can modify templates labeled `managed-by: platform`.
- Entities belonging to System `commerce` can only be managed by owners or the System administration group.
- Entities with lifecycle `production` require higher privileges than `experimental` entities.

Attributes can reside in metadata, annotations, labels, spec, or relations of a Catalog entity. Determine who is allowed to modify those attributes and who is responsible for validating values.

### 3.4. Quick Comparison

| Model | Primary data | Best suited for |
| --- | --- | --- |
| RBAC | Group/role membership | General admin permissions, team-level access |
| Ownership / ReBAC | User/Group relationship with resources | Owners managing resources they are responsible for |
| ABAC | Subject/resource/context attributes | Data classification, System, lifecycle, business labels |
| Hybrid | Combination of the above sources | Enterprise portals with diverse resource types and sensitivity levels |

**Practical designs are usually hybrid:** the Platform Admin group has global administrative permissions; owner Groups have permissions on their entities; classification attributes restrict who can view sensitive data.

## 4. Subject: Getting Group Membership and Ownership from Identity

A policy needs to know who is making the request. Backstage passes identity to the Permission Framework via `PolicyQueryUser`. Inside the policy module, `UserInfoService` can retrieve `ownershipEntityRefs` from the user's credentials.

Example ownership references:

~~~text
user:default/mai
group:default/payments
group:default/oncall
~~~

This list typically contains the User reference and Group memberships provided by the resolver. Therefore, a group-based policy is only accurate if the authentication flow maps the signed-in user to a User entity and synchronizes membership properly.

### 4.1. Preparing User and Group

User:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  namespace: default
  name: mai
spec:
  profile:
    displayName: Mai Nguyen
  memberOf:
    - group:default/payments
~~~

Group:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  namespace: default
  name: payments
spec:
  type: team
  profile:
    displayName: Payments Team
  children: []
  members:
    - user:default/mai
~~~

The user resolver must return the correct entity reference; the Org provider or Catalog source must keep memberships up to date. If a user just switched teams while a token or identity data still holds the old Group, the policy may evaluate against stale membership.

### 4.2. Direct Membership vs. Parent Groups

Do not assume parent Group memberships are always included in ownership references. If a policy relies on `group:default/engineering`, ensure the identity actually carries that claim under the current resolver/provider or implement intentional inheritance logic.

A parent Group may be an organizational structure; it does not automatically become an administrative role. Explicitly define which Groups grant permissions and how membership is computed.

### 4.3. Anonymous or Missing Identity

The policy must handle the absence of a user. For instance, if no user exists, ownership references should be treated as an empty list. Never treat missing identity as a default permission.

~~~ts
const ownershipEntityRefs = user
  ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
  : [];
~~~

For sensitive operations, unauthenticated users must be denied. Public APIs requiring anonymous access should have dedicated permissions and policies rather than inferring access from missing credentials.

## 5. Resource: Identifying Objects and Attributes to Protect

A permission can be an action not tied to a specific resource, or an action on a resource.

| Type | Example | What can the policy do? |
| --- | --- | --- |
| Basic permission | Create a new entity | Decide directly by Group/role |
| Resource permission | Delete Component `payment-api` | Return a condition for Catalog to evaluate the entity's owner |
| Resource permission | Read entities belonging to System `commerce` | Check entity relations or attributes |

### 5.1. Why Do Resource Permissions Need Conditional Decisions?

When a user requests permission to delete an entity, the policy knows the permission and identity, but does not necessarily have the full entity to inspect `spec.owner`. If the policy had to load every entity itself and filter in memory, it would introduce schema coupling and increase overhead.

With `CONDITIONAL`, the policy returns parameterized conditions. The plugin owning the resource applies those conditions to real resources. The plugin can translate conditions into database queries/filters instead of loading every entity and checking each record individually.

This keeps the policy decoupled from every plugin's internal data structures.

### 5.2. Three Decision Types

| Decision | Meaning | Case |
| --- | --- | --- |
| `ALLOW` | Unconditional allow | User in Platform Admin group uses a global operation |
| `DENY` | Unconditional deny | Lacks permission to create templates |
| `CONDITIONAL` | Allow if resource satisfies condition | Entity must be owned by the caller's User/Group |

`CONDITIONAL` can only be used when the permission is a resource permission and the plugin can apply conditions to the corresponding resource. Entity creation permissions usually need `ALLOW` or `DENY` because the resource does not exist yet to evaluate.

## 6. Building a Policy by Group and Ownership

The following example illustrates two rules:

- Only the `platform-admins` Group may create Catalog entities.
- When deleting an entity, Platform Admins are allowed; others must be the entity's owner.
- All other permissions are denied in this minimal example.

~~~ts
import { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';
import {
  catalogConditions,
  createCatalogConditionalDecision,
} from '@backstage/plugin-catalog-backend/alpha';
import {
  catalogEntityCreatePermission,
  catalogEntityDeletePermission,
} from '@backstage/plugin-catalog-common/alpha';
import {
  PermissionPolicy,
  PolicyDecision,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';

const PLATFORM_ADMINS = 'group:default/platform-admins';

export class CustomPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    const ownershipEntityRefs = user
      ? (await this.userInfo.getUserInfo(user.credentials))
          .ownershipEntityRefs
      : [];

    const isPlatformAdmin =
      ownershipEntityRefs.includes(PLATFORM_ADMINS);

    if (isPermission(request.permission, catalogEntityCreatePermission)) {
      return {
        result: isPlatformAdmin
          ? AuthorizeResult.ALLOW
          : AuthorizeResult.DENY,
      };
    }

    if (isPermission(request.permission, catalogEntityDeletePermission)) {
      if (isPlatformAdmin) {
        return { result: AuthorizeResult.ALLOW };
      }

      return createCatalogConditionalDecision(
        request.permission,
        catalogConditions.isEntityOwner({
          claims: ownershipEntityRefs,
        }),
      );
    }

    // Sample policy uses deny-by-default for undeclared permissions.
    return { result: AuthorizeResult.DENY };
  }
}
~~~

This example focuses on two Catalog permissions. In a real portal, the policy must explicitly declare necessary permissions for Catalog read, refresh, Scaffolder, TechDocs, and other plugins. If the final branch always returns `DENY`, actions not yet added to the policy will be blocked.

### 6.1. Why Are Create and Delete Handled Differently?

- `catalogEntityCreatePermission` has no target entity at check time. The policy decides directly based on Platform Admin membership.
- `catalogEntityDeletePermission` acts on an existing entity. The policy can return the `isEntityOwner` condition so Catalog checks whether the entity's owner matches the caller's ownership references.

Do not attempt to return an `isEntityOwner` condition for entity creation operations because no resource exists yet to apply the condition to.

### 6.2. Group-Based Policies for Multiple Actions

You can scale by defining Group lists mapped to permissions:

~~~ts
const GROUPS = {
  platformAdmins: 'group:default/platform-admins',
  templateMaintainers: 'group:default/template-maintainers',
  securityReviewers: 'group:default/security-reviewers',
} as const;

const hasGroup = (
  ownershipRefs: string[],
  groupRef: string,
) => ownershipRefs.includes(groupRef);
~~~

Then map specific permissions to the corresponding Groups. Avoid writing rules like “allow every permission containing the word admin” because permission names are not a reliable role taxonomy.

A policy table might start like this:

| Permission | Group/condition |
| --- | --- |
| Create Catalog entity | `platform-admins` |
| Delete entity | Owner or `platform-admins` |
| Edit Software Template | `template-maintainers` |
| View `restricted`-classified entity | `security-reviewers` or approved owner |
| Refresh entity | Owner or `platform-admins` |

Specific permission names must come from the plugin packages and version in use. The table represents a business design, not a built-in permission list for every Backstage installation.

## 7. Using Catalog Conditions for Resource Attributes

Catalog provides rules usable in conditional decisions. Common rules:

| Rule | Parameters | Checks |
| --- | --- | --- |
| `isEntityOwner` | `claims` | Whether the entity's owner is in the ownership references |
| `hasAnnotation` | `annotation`, optional `value` | Whether the entity has the matching annotation |
| `hasLabel` | `label`, optional `value` | Whether the entity has the matching label |
| `hasMetadata` | `key`, optional `value` | Whether metadata has the matching key/value |
| `hasSpec` | `key`, optional `value` | Whether spec has the matching key/value |
| `isEntityKind` | `kinds` | Whether the entity belongs to the specified kinds |

Example allowing reading only entities with classification `public`:

~~~ts
return createCatalogConditionalDecision(
  request.permission,
  catalogConditions.hasAnnotation({
    annotation: 'acme.org/data-classification',
    value: 'public',
  }),
);
~~~

Example allowing access only to entities with label `acme.org/visibility: internal`:

~~~ts
return createCatalogConditionalDecision(
  request.permission,
  catalogConditions.hasLabel({
    label: 'acme.org/visibility',
    value: 'internal',
  }),
);
~~~

These conditions are evaluated on entities by the Catalog plugin. The policy only defines the condition; Catalog is responsible for applying it to the data.

### 7.1. Combining Ownership and Attributes

A business rule might be:

- Owners can manage their own entities.
- Security Reviewers can view entities with classification `restricted`.
- Platform Admins can perform global administrative operations.

These are three different branches. Determine precisely whether they are combined with AND or OR:

- **AND:** all conditions must hold, e.g., owner and entity belongs to System `commerce`.
- **OR:** only one condition needs to hold, e.g., owner or Platform Admin.
- **NOT:** excludes a specific group/resource, e.g., disallow operations on entities marked `frozen`.

Permission criteria support structured logical expressions such as `allOf`, `anyOf`, and `not`. When combining them, test edge cases to ensure permissions are not unintentionally broadened.

### 7.2. Metadata Must Come from a Trusted Source

If a policy allows viewing any entity with annotation `classification: public`, anyone able to edit descriptors could alter the annotation to open access. Control who can modify such attributes:

- Use pull request reviews for sensitive metadata.
- Sync classifications from an authoritative system.
- Use processors or providers that validate values.
- Prevent users from arbitrarily assigning privileged owners/labels without controlled review.

A policy is only as trustworthy as the data it relies on.

## 8. Creating a Custom Permission Rule by System

Suppose an organization wants to allow operations on any Component belonging to System `commerce`, regardless of owner. Built-in Catalog conditions may not yet provide a rule matching the exact relational attribute needed. In that case, you can create a custom permission rule.

A rule has two parts:

- `apply`: checks a resource in memory.
- `toQuery`: converts the condition into a filter that the plugin can execute efficiently.

Example rule checking whether an entity has a `partOf` relation to a specified System:

~~~ts
import type { Entity } from '@backstage/catalog-model';
import { catalogEntityPermissionResourceRef } from '@backstage/plugin-catalog-node/alpha';
import {
  createConditionFactory,
  createPermissionRule,
} from '@backstage/plugin-permission-node';
import * as z from 'zod';

export const isInSystemRule = createPermissionRule({
  name: 'IS_IN_SYSTEM',
  description: 'Checks whether an entity belongs to a system',
  resourceRef: catalogEntityPermissionResourceRef,
  paramsSchema: z.object({
    systemRef: z.string(),
  }),
  apply: (resource: Entity, { systemRef }) => {
    return (
      resource.relations?.some(
        relation =>
          relation.type === 'partOf' &&
          relation.targetRef === systemRef,
      ) ?? false
    );
  },
  toQuery: ({ systemRef }) => ({
    key: 'relations.partOf',
    values: [systemRef],
  }),
});

export const isInSystem = createConditionFactory(isInSystemRule);
~~~

Ensure both parts have identical semantics:

- `apply` checks the `partOf` relation against the exact entity reference.
- `toQuery` builds an equivalent filter so Catalog can query it.

If `apply` returns true while `toQuery` filters out a different set, users may see list results that disagree with checks on a single entity. Test both evaluation paths.

### 8.1. Using a Custom Rule in a Policy

Example policy allowing entities belonging to System `commerce`:

~~~ts
import { isResourcePermission } from '@backstage/plugin-permission-common';
import {
  createCatalogConditionalDecision,
} from '@backstage/plugin-catalog-backend/alpha';
import { isInSystem } from '../permissionRules';

if (isResourcePermission(request.permission, 'catalog-entity')) {
  return createCatalogConditionalDecision(
    request.permission,
    isInSystem({
      systemRef: 'system:default/commerce',
    }),
  );
}
~~~

This snippet illustrates only the System-condition branch. If you want owner OR System `commerce`, combine the owner condition and `isInSystem` using `anyOf` in `PermissionCriteria`. If you want owner AND System, use `allOf`.

Do not use `isInSystem` for permissions without resource type `catalog-entity`. Check the permission type first with `isResourcePermission`.

### 8.2. Registering the Rule with Catalog

Custom rules must be provided to the plugin owning the resource. In versions supporting `PermissionsRegistryService`, rules can be registered via a backend module targeting Catalog:

~~~ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { isInSystemRule } from '@internal/backstage-plugin-permission-backend-module-custom';

export default createBackendModule({
  pluginId: 'catalog',
  moduleId: 'permission-rules',
  register(reg) {
    reg.registerInit({
      deps: {
        permissionsRegistry: coreServices.permissionsRegistry,
      },
      async init({ permissionsRegistry }) {
        permissionsRegistry.addPermissionRules([isInSystemRule]);
      },
    });
  },
});
~~~

Then register the module in the backend:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('./extensions/catalogPermissionRules'));
~~~

`PermissionsRegistryService` is a newer mechanism and support depends on plugin/version. If a plugin still uses legacy permission integration that does not support registry extensions, follow that plugin's compatibility guide; do not assume every plugin accepts custom rules the same way.

## 9. Enabling the Permission Framework and Installing the Policy Module

### 9.1. Enabling the Permission System

In `app-config.yaml`:

~~~yaml
permission:
  enabled: true
~~~

Backstage provides the Permission backend and a default policy allowing all requests. When using a custom policy, remove the allow-all module from the backend so the custom policy actually takes effect.

### 9.2. Creating a Permission Policy Module

From the Backstage root directory:

~~~bash
yarn new --select permission-policy-module
~~~

Choose a module ID, such as `custom`. The scaffold creates a policy class and module wiring. The backend must include the Permission backend and custom policy module, for example:

~~~ts
backend.add(import('@backstage/plugin-permission-backend'));
backend.add(
  import('@internal/backstage-plugin-permission-backend-module-custom'),
);
~~~

If the backend still registers:

~~~ts
backend.add(
  import('@backstage/plugin-permission-backend-module-allow-all-policy'),
);
~~~

then remove the allow-all module when switching to your own policy. Do not leave the default allow-all policy active unintentionally.

### 9.3. Identity Resolver Is a Prerequisite

Group-based permission policies require the identity resolver to supply membership at sign-in. Verify:

- Auth Provider authenticates users.
- Sign-in resolver maps to the right User entity.
- User entity has accurate memberships.
- Ownership references are emitted properly.
- `UserInfoService` returns expected data.

If identity lacks Group membership, an RBAC policy may deny users who ought to be allowed. If membership is wrong or stale, the policy may grant access to the wrong people.

## 10. Backend Must Enforce Permissions

Example backend plugin using the Permissions Service to check a basic permission before performing an action:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { NotAllowedError } from '@backstage/errors';
import { AuthorizeResult } from '@backstage/plugin-permission-common';
import Router from 'express-promise-router';

export default createBackendPlugin({
  pluginId: 'example',
  register(env) {
    env.registerInit({
      deps: {
        permissions: coreServices.permissions,
        httpRouter: coreServices.httpRouter,
        httpAuth: coreServices.httpAuth,
      },
      async init({ permissions, httpRouter, httpAuth }) {
        const endpoints = Router();

        endpoints.post('/operation', async (request, response) => {
          const [decision] = await permissions.authorize(
            [{ permission: myCustomPermission }],
            {
              credentials: await httpAuth.credentials(request),
            },
          );

          if (decision.result !== AuthorizeResult.ALLOW) {
            throw new NotAllowedError(
              'You are not permitted to perform this action',
            );
          }

          // Execute operation after permission is granted.
          response.status(204).end();
        });

        httpRouter.use(endpoints);
      },
    });
  },
});
~~~

This is a basic permission example: only `ALLOW` is accepted. If the permission is a resource permission and the policy may return `CONDITIONAL`, the plugin must use the appropriate conditional authorization mechanism, apply conditions to the right resource, and return only permitted data/actions. Never treat `CONDITIONAL` as an unconditional `ALLOW`.

### 10.1. Frontend Only Assists User Experience

The frontend can use `RequirePermission` or the `usePermission` hook to show/hide routes, buttons, or content:

~~~tsx
import { RequirePermission } from '@backstage/plugin-permission-react';
import { catalogEntityCreatePermission } from '@backstage/plugin-catalog-common/alpha';

<Route
  path="/catalog-import"
  element={
    <RequirePermission permission={catalogEntityCreatePermission}>
      <CatalogImportPage />
    </RequirePermission>
  }
/>
~~~

This prevents users from seeing actions they cannot perform. However, the frontend is not a security boundary. The backend must still check permissions on real requests.

### 10.2. Multi-Step Actions

A workflow may require multiple permissions:

1. User creates a Scaffolder task.
2. Scaffolder reads the template.
3. Action creates a repository.
4. Action calls a namespace-provisioning API.
5. Catalog registers the new entity.

Allowing the first step does not mean subsequent steps are automatically allowed. Each plugin/action must check appropriate permissions, and target systems still require their own authorization.

## 11. Designing a Policy for a DEVOPS_BACKSTAGE Scenario

Suppose the portal has the following resources and users:

| Object | Attributes | Requirement |
| --- | --- | --- |
| Component `payment-api` | owner = Payments, System = `commerce` | Payments can manage entity; Platform Admin has administrative privileges |
| Component `identity-service` | owner = Platform, lifecycle = `production` | Platform manages; sensitive operations require reviewers |
| Template `spring-service` | label = `platform-managed` | Only Template Maintainers may edit |
| Entity `customer-data` | annotation classification = `restricted` | Security Reviewers and owner may read |
| System `commerce` | multiple Components/Resources | Management permissions depend on owner and administrative roles |

### 11.1. Proposed Permission Matrix

| Action | Developer | Owner Group | Platform Admin | Security Reviewer |
| --- | --- | --- | --- | --- |
| View public entity | Allow | Allow | Allow | Allow |
| View restricted entity | Per policy/grant | Allowed within scope | Allowed per policy | Allow |
| Delete entity | Deny | Only owned entities | Allow | Deny by default |
| Create Catalog entity | Deny or via workflow | Per workflow | Allow | Deny |
| Edit platform template | Deny | Deny | Allow | Deny |
| Review restricted metadata | Deny | Within scope | Per policy | Allow |

This is a sample business matrix. Organizations must verify actual permissions supported by plugins and required exceptions.

### 11.2. Translating Rules into Policy

The policy can be expressed with these statements:

- If permission is Catalog entity create, only Platform Admin is allowed.
- If permission is Catalog entity delete, Platform Admin or the entity's owner is allowed.
- If permission is read on an entity with classification `restricted`, require Security Reviewer or approved owner.
- If permission relates to editing a template labeled `platform-managed`, require Template Maintainers.
- If no rule matches, deny by the principle of least privilege.

Crucially, rules must clearly specify subject, permission, and resource. Never use a vague condition like “people in Engineering can do everything.”

## 12. Matrix-Based Policy Testing

A policy must be tested for both decision and enforcement. Minimum scenarios:

| Subject | Resource | Action | Expected result |
| --- | --- | --- | --- |
| Mai in Payments | `payment-api` owner Payments | Delete | CONDITIONAL, entity permitted |
| Mai in Payments | `identity-service` owner Platform | Delete | CONDITIONAL, entity denied |
| Platform Admin | `identity-service` | Delete | ALLOW |
| Developer without Group | Catalog create | Create | DENY |
| Security Reviewer | Entity classification `restricted` | Read | Allowed per policy |
| Regular Developer | Entity classification `restricted` | Read | Denied per policy |
| Anonymous | Catalog delete | Delete | Denied |
| Mai after leaving Payments | `payment-api` owner Payments | Delete | Denied once identity/membership updates |

### 12.1. Testing Conditions and Queries

For custom rules:

- Test `apply` with entities inside the System and entities outside the System.
- Test `toQuery` builds the right filter.
- Compare the entity set returned by the query with `apply` results.
- Test entities missing relations, missing annotations, or invalid metadata.
- Test entity references with explicit namespaces.

### 12.2. Testing Direct API Paths

Do not just click buttons in the UI. Call APIs directly using credentials for:

- Owner.
- Non-owner.
- Platform Admin.
- Anonymous or expired token.

Verify the backend rejects unauthorized requests, even when users bypass the frontend or craft HTTP requests directly.

### 12.3. Testing Membership Changes

When a user switches Groups, verify:

- Org provider has synced User/Group.
- User entity reflects new memberships.
- Sign-in resolver and `UserInfoService` return updated ownership references.
- Old tokens/sessions do not retain previous Groups.
- Permission policy uses updated data when requests are evaluated.

Revoked permissions must be verified after organizational changes, not only after initial sign-in.

## 13. Common Mistakes

**Allowing all in the default branch.** Backstage sample policies may start with allow-all to test wiring. In production, a trailing `ALLOW` opens every unreviewed permission. Use deny-by-default or an intentional allowlist.

**Thinking hiding buttons is enough.** Users can call APIs directly. Plugin backends must enforce decisions.

**Using `spec.owner` as execution privilege in external systems.** Owner in Catalog is ownership relationship metadata. It does not automatically grant Git, cloud, Kubernetes, or CI/CD permissions.

**Returning `ALLOW` for resource permissions without checking the resource.** If decisions depend on owner, System, or classification, use conditional decisions so the plugin evaluates against resources.

**Using conditional for resource creation.** The resource does not exist yet to evaluate conditions on a target entity. Decide directly based on subject/context.

**Using inherited membership without defining semantics.** Parent Groups are not automatically ownership claims in all setups. Verify resolver/provider and identity data.

**Letting users self-edit attributes that govern permissions.** If any contributor can add a `classification: public` annotation or change owners freely, policies can be bypassed via source data. Govern metadata change workflows.

**Loading all resources in the policy.** For large lists, reading every entity and filtering in memory wastes resources and invites bugs. Conditional rules let plugins translate conditions into queries.

**Uneven protection across plugins.** The Permission Framework only protects plugins that integrate it. Check which endpoints and actions still lack permission enforcement.

## 14. Production Policy Design Checklist

- [ ] Inventory actual permissions provided by each plugin.
- [ ] Identify authoritative Groups/roles and resource owners.
- [ ] Standardize User/Group entity references and the identity resolver.
- [ ] Identify resource attributes used in policies and their authoritative data sources.
- [ ] Classify basic permissions vs. resource permissions.
- [ ] Use `ALLOW`/`DENY` for non-resource permissions.
- [ ] Use `CONDITIONAL` for resource-dependent permissions supported by plugins.
- [ ] Combine `allOf`, `anyOf`, `not` matching business semantics.
- [ ] Ensure custom rules have equivalent `apply` and `toQuery`.
- [ ] Register custom rules with the resource-owning plugin.
- [ ] Enable Permission Framework and replace allow-all policy with custom policy.
- [ ] Use deny-by-default or a reviewed allowlist.
- [ ] Enforce on the backend; frontend only improves UX.
- [ ] Test permissions directly against APIs.
- [ ] Test anonymous, missing Group, stale Group, owner change, and invalid resource metadata.
- [ ] Do not replace SCM, cloud, Kubernetes, or CI/CD IAM/RBAC with Catalog ownership.
- [ ] Maintain logs/audits for decisions and policy changes.
- [ ] Review policies when adding new plugins, permissions, or resource attributes.

## 15. Hands-On Exercise

An organization has three Groups:

- `platform-admins`: portal administration.
- `payments`: develops and owns payment Components.
- `security-reviewers`: reviews sensitive data.

The Catalog contains:

- `payment-api`, owner is Payments, System is `commerce`.
- `customer-data`, owner is Payments, annotation `acme.org/data-classification: restricted`.
- `spring-service`, Template with label `acme.org/managed-by: platform`.

Design a policy for these requirements:

1. Only Platform Admins can create and delete Locations.
2. Payments can delete Components they own.
3. Platform Admins can delete any Component.
4. Security Reviewers and owners can read `customer-data`.
5. Only Template Maintainers or Platform Admins can edit template `spring-service`.
6. Anonymous users cannot perform administrative actions.
7. Users cannot gain access merely by editing an annotation themselves in a repository.

Identify which permissions are basic and which are resource permissions; which rules can be reused from built-ins and which must be created custom; which backend enforces each; and how to test owner, reviewer, admin, and out-of-group users.

**Reference hints:**

- Use definitive decisions for operations without a target resource at check time.
- Use Catalog conditional decisions with `isEntityOwner` for Component ownership.
- Use `hasAnnotation` or a custom rule for classification.
- Use Group membership in ownership references to identify Platform Admins and Security Reviewers.
- Govern classification annotations via review workflows or authoritative sources.
- Check permissions on the backend and call APIs directly with each identity type.
- Actual deployment or data-read permissions must still be enforced in target systems.

## 16. Key Takeaways

- Permissions describe actions; policies decide; plugin backends enforce.
- RBAC uses Group membership, ownership uses User/Group relationships with resources, ABAC uses subject/resource/context attributes.
- Backstage has three decision types: `ALLOW`, `DENY`, and `CONDITIONAL`.
- Resource permissions can return conditional decisions so plugins apply rules to entities.
- Catalog supports conditions such as `isEntityOwner`, `hasAnnotation`, `hasLabel`, `hasMetadata`, `hasSpec`, and `isEntityKind`.
- Custom rules must define both single-resource evaluation (`apply`) and corresponding filters (`toQuery`).
- Resource-creation permissions typically need direct decisions because the resource does not exist yet.
- The identity resolver must provide accurate Group membership for group-based and ownership policies to work.
- Frontend permission checks only assist UI; backends and target systems must still enforce access.
- Use deny-by-default, govern security-relevant metadata, and test APIs directly.

## References

1. [Backstage — Permission Framework Overview](https://backstage.io/docs/permissions/overview/) — overall architecture, policy, plugin, and enforcement.
2. [Backstage — Permission Concepts](https://backstage.io/docs/permissions/concepts/) — permissions, policies, resources, rules, and conditional decisions.
3. [Backstage — Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/) — enabling the framework, identity resolver, and creating a policy module.
4. [Backstage — Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/) — `ALLOW`, `DENY`, `CONDITIONAL`, ownership, and resource types.
5. [Backstage — Defining Custom Permission Rules](https://backstage.io/docs/permissions/custom-rules/) — `createPermissionRule`, `apply`, `toQuery`, and `PermissionsRegistryService`.
6. [Backstage — Frontend Integration](https://backstage.io/docs/permissions/frontend-integration/) — `RequirePermission` and UI gating.
7. [Backstage — Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/) — how backend plugins invoke the Permission Framework.
8. [Backstage — Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/) — identities and ownership references generated at sign-in.
