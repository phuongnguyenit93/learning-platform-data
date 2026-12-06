# Declaring Permissions, Resource Types, and Actions

## Learning Objectives

After completing this lesson in the **Authorization** chapter, you will be able to:

1. Explain the roles of permission, resource type, resource reference, and action in the Backstage Permission Framework.
2. Distinguish basic permissions from resource permissions and choose the appropriate kind for each operation.
3. Declare permissions using `createPermission` with stable names, meaningful actions, and appropriate resource types.
4. Register permissions and resource types via `PermissionsRegistryService`.
5. Describe how a policy returns `ALLOW`, `DENY`, or `CONDITIONAL` decisions.
6. Connect policy with backend enforcement and frontend UX without missing API checks.

In the **DEVOPS_BACKSTAGE** module, Backstage combines Software Catalog, Software Templates, and DevOps plugins into a self-service experience. Operations such as reading entities, creating repositories, running templates, updating configuration, or deploying services all need to be controlled by identity and resource scope. This lesson focuses on how to **declare permissions, resource types, and actions** so plugins can query policies consistently.

## 1. What Does the Permission Framework Solve?

Authentication answers **who the user is**. Authorization answers **what that user is allowed to do, on which resource, and under what conditions**.

The Backstage Permission Framework provides a shared mechanism for plugins to declare actions that need protection, send requests to a central policy, and enforce decisions. Policies can be built using RBAC, ABAC, custom rules, or connected to an external authorization system.

Overall flow:

```mermaid
sequenceDiagram
  actor User as User
  participant UI as Backstage UI
  participant Plugin as Plugin Backend
  participant Perm as Permission Backend
  participant Policy as Permission Policy
  participant Data as Data Service

  User->>UI: Perform action
  UI->>Plugin: Send API request
  Plugin->>Plugin: Identify permission and resource
  Plugin->>Perm: Request authorization
  Perm->>Policy: Send permission + user identity
  Policy-->>Perm: ALLOW / DENY / CONDITIONAL
  Perm-->>Plugin: Decision
  Plugin->>Plugin: Enforce decision
  Plugin->>Data: Execute if allowed
  Data-->>Plugin: Result
  Plugin-->>UI: Response
```

Three roles to distinguish:

- **Plugin author** declares permissions and integrates backend checks.
- **Policy author/integrator** decides which users are allowed to perform which actions.
- **Plugin backend** enforces decisions on requests and actual data.

The permission framework does not automatically infer rules from Group names, owners, or routes. Plugins must declare permissions and actually invoke the authorization mechanism at the point of execution.

## 2. Four Concepts to Distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| **Permission** | A uniquely named permission representing a requested action | `invoice.read`, `invoice.create` |
| **Action** | Attribute describing the type of operation the permission represents | `read`, `create`, `update`, `delete`, `use` |
| **Resource type** | The category of object a resource permission applies to | `invoice-record`, `catalog-entity` |
| **Resource reference** | Identifier of a specific object belonging to a resource type | `inv-2026-0042` |

For example: `invoice.read` is the permission; `read` is the action; `invoice-record` is the resource type; `inv-2026-0042` is the resource reference of a specific invoice.

**A resource in the Permission Framework is not synonymous with the `Resource` kind in Software Catalog.** A permission resource is an object that a plugin wants to protect. It can be a Catalog entity, an invoice record, a template, a deployment, or a custom business resource. A Catalog `Resource` is an entity kind describing infrastructure such as a database or queue.

A permission may not be tied to a specific resource. For example, permission to create a new invoice can be decided based on the user's identity and role without needing to know which invoice record will be created. That case is usually a **basic permission**.

## 3. Basic Permissions and Resource Permissions

Backstage distinguishes two types of permissions depending on whether the decision depends on a specific resource.

| Characteristic | Basic permission | Resource permission |
| --- | --- | --- |
| Has `resourceType`? | No | Yes |
| Can attach `resourceRef` per object? | No | Yes |
| Decision based on resource characteristics? | No | Possible |
| Policy result | ALLOW or DENY | ALLOW, DENY, or CONDITIONAL |
| Example | Allow creating a new service | Allow reading or editing a specific service |

### Basic permission

Basic permissions fit when authorization does not depend on an existing object:

- Creating a new record.
- Opening an administrative feature.
- Running a global operation.
- Accessing an endpoint that does not represent a specific resource instance.

For example, `invoice.create`: the policy can allow members of the Billing group to create invoices regardless of what the new invoice ID will be.

### Resource permission

Resource permissions fit when authorization depends on resource attributes:

- Only the owner may edit a service.
- Only the assigned management group may read a record.
- Users can view entities belonging to Systems they are responsible for.
- Only a specific group may delete deployments in a given namespace.

For example, `invoice.update` can be decided based on the `owner`, `status`, or `tenantId` of the invoice record. The policy does not need to load all records itself; the plugin can provide conditions so the backend filters data efficiently.

Do not attach `resourceType` to a permission simply because the operation produces data. Ask whether the decision needs to inspect characteristics of a specific resource.

## 4. Declaring Permissions with `createPermission`

Permissions should be defined in a plugin's shared package (such as a `common` package) so the backend, frontend, and policy module can all import them. Avoid forcing the policy module to import internal backend plugin code just to get permission constants.

Example of an invoice management plugin:

```ts
// plugins/invoice-common/src/permissions.ts
import { createPermission } from '@backstage/plugin-permission-common';

export const INVOICE_RESOURCE_TYPE = 'invoice-record';

// Basic permission: create a new invoice.
export const invoiceCreatePermission = createPermission({
  name: 'invoice.create',
  attributes: { action: 'create' },
});

// Resource permissions: decided per invoice.
export const invoiceReadPermission = createPermission({
  name: 'invoice.read',
  attributes: { action: 'read' },
  resourceType: INVOICE_RESOURCE_TYPE,
});

export const invoiceUpdatePermission = createPermission({
  name: 'invoice.update',
  attributes: { action: 'update' },
  resourceType: INVOICE_RESOURCE_TYPE,
});

export const invoiceDeletePermission = createPermission({
  name: 'invoice.delete',
  attributes: { action: 'delete' },
  resourceType: INVOICE_RESOURCE_TYPE,
});

export const invoicePermissions = [
  invoiceCreatePermission,
  invoiceReadPermission,
  invoiceUpdatePermission,
  invoiceDeletePermission,
];
```

In this example:

- `name` is the unique permission identifier; use a naming convention with the plugin namespace to avoid collisions.
- `attributes.action` describes the action the permission represents.
- `resourceType` indicates which resource type the permission applies to. Exporting a constant avoids string mismatches between permissions, rules, and the registry.
- `invoiceCreatePermission` has no `resourceType` because at creation time there is no specific invoice to inspect yet.
- `invoiceReadPermission`, `invoiceUpdatePermission`, and `invoiceDeletePermission` are tied to `invoice-record` because the policy may need to evaluate each invoice.

Actions such as `read`, `create`, `update`, `delete`, and `use` are common values. Action is metadata describing the permission; it neither protects endpoints nor generates access rules on its own. The plugin must invoke the permission framework and enforce decisions.

### Naming Conventions

1. Permission names must remain stable across plugin versions.
2. Namespace by plugin or domain, e.g., `invoice.read`, `catalog.entity.delete`.
3. One permission should represent one clear action semantics.
4. Avoid generic names like `admin`, `allowed`, or `access` if the exact action and scope cannot be determined.
5. Do not embed user, group, or resource IDs into permission names; those belong to identity, resource references, or conditions.

## 5. Choosing an Appropriate Action

Action expresses the intent of the operation, not the user's role. The same `read` action can be granted to different groups depending on the resource; a person may be allowed to `read` but not `update`.

| Action | Common interpretation | Example |
| --- | --- | --- |
| `read` | View or retrieve data | View invoice details |
| `create` | Create a new object | Create an invoice or service |
| `update` | Modify an existing object | Edit service metadata |
| `delete` | Delete or remove an object | Delete an approved resource |
| `use` | Use a capability or resource | Run a template or use an integration |

These are semantic conventions for designing permissions. A plugin can define specific permissions suited to its behavior. For instance, a deploy operation might be represented by `deployment.execute` or a custom action name according to the plugin's design; what matters is consistency between naming and policy.

### Avoid Combining Multiple Actions into One Permission

If a single `invoice.manage` permission allows reading, editing, and deleting invoices, policies will struggle to express least privilege. During an incident, it is also hard to tell which action was granted. Separate permissions by the behavior needing protection; they can always be grouped later in a policy or role.

### Do Not Confuse Action with Role

`read` is an action; `team-billing` is a Group; `billing-admin` can be an organization-defined role/group. The policy combines identity, group/role, and permission to decide access. A permission definition does not itself define who belongs to which role.

## 6. Declaring Resource Type and Resource Reference

Resource type is the name of the protected object category, not the name of a specific record. For example, `invoice-record` represents all invoices managed by the plugin. Resource reference identifies a specific invoice, such as `inv-2026-0042`.

A resource type should be defined when:

- The plugin manages a set of objects with a clear structure and lifecycle.
- Multiple permissions need decisions based on the same object type.
- The policy needs to inspect resource attributes such as owner, status, tenant, or namespace.
- The plugin can load resources and apply conditions consistently.

Resource types should not be renamed arbitrarily once a plugin is in use. They are part of the contract between permission definitions, the registry, policies, and the backend.

### Declaring a Typed Resource Reference

A backend plugin can create a resource reference to bind the resource type to internal data:

```ts
// plugins/invoice-backend/src/permissions/resourceRef.ts
import { createPermissionResourceRef } from '@backstage/plugin-permission-node';
import { INVOICE_RESOURCE_TYPE } from '@internal/invoice-common';
import type { Invoice } from '../service/InvoiceService';

export const invoiceResourceRef = createPermissionResourceRef<
  Invoice,
  { owner: string }
>().with({
  pluginId: 'invoice',
  resourceType: INVOICE_RESOURCE_TYPE,
});
```

`pluginId` identifies the plugin owning the resource; `resourceType` must match the value used in `createPermission`. The TypeScript generics describe the resource and the filter structure the backend can translate into data queries.

## 7. Defining Rules for Resource Permissions

Resource permissions may require the policy to decide based on attributes of each object. A rule describes how to check that condition.

For example, allow reading an invoice only when the user is the owner:

```ts
// plugins/invoice-backend/src/permissions/rules.ts
import { createConditionExports, createPermissionRule } from '@backstage/plugin-permission-node';
import * as z from 'zod';
import { invoiceResourceRef } from './resourceRef';
import type { Invoice } from '../service/InvoiceService';

export const isInvoiceOwnerRule = createPermissionRule({
  name: 'IS_INVOICE_OWNER',
  description: 'Allow if the user owns the invoice',
  resourceRef: invoiceResourceRef,
  paramsSchema: z.object({
    ownerRefs: z.array(z.string()),
  }),
  apply: (invoice: Invoice, { ownerRefs }) => {
    return ownerRefs.includes(invoice.owner);
  },
  toQuery: ({ ownerRefs }) => ({
    property: 'owner',
    values: ownerRefs,
  }),
});

const { conditions, createConditionalDecision } = createConditionExports({
  resourceRef: invoiceResourceRef,
  rules: { isInvoiceOwner: isInvoiceOwnerRule },
});

export const invoiceConditions = conditions;
export const createInvoiceConditionalDecision = createConditionalDecision;
```

A rule has two parts:

- `apply` checks the condition against a resource already loaded into memory.
- `toQuery` translates the condition into a filter so the data layer can execute queries efficiently.

Both parts must have the **same semantics**. If `apply` permits an invoice but `toQuery` filters it out (or vice versa), results will differ between an endpoint returning one object and an endpoint listing multiple objects. The key structure in the example depends on the plugin's data layer; a real plugin must translate the filter into the corresponding query.

Rules can be combined into conditions. Policies use conditions to ask the plugin to evaluate permissions on real resources rather than needing to know the plugin's internal data structures.

## 8. Registering Basic Permissions and Resource Types

Permission definitions must be registered by the plugin so the framework knows which permissions and resource types the plugin supports. With the modern backend system, plugins receive `coreServices.permissionsRegistry`.

### Registering basic permissions

Basic permissions have no resource type and are registered with `addPermissions`:

```ts
permissionsRegistry.addPermissions([
  invoiceCreatePermission,
]);
```

### Registering resource types

Resource types are registered along with their list of permissions, rules, and resource loader function:

```ts
permissionsRegistry.addResourceType({
  resourceRef: invoiceResourceRef,
  permissions: [
    invoiceReadPermission,
    invoiceUpdatePermission,
    invoiceDeletePermission,
  ],
  rules: [isInvoiceOwnerRule],
  getResources: async resourceRefs => {
    return Promise.all(
      resourceRefs.map(ref =>
        invoiceService.getById(ref),
      ),
    );
  },
});
```

`getResources` accepts a list of resource references and returns the corresponding resources in the same order. If a resource does not exist, the service can return `undefined` at that position. Do not turn connection errors or query failures into `undefined`; represent a resource as non-existent only when that case has been definitively confirmed.

The snippet above illustrates registration during plugin initialization; `invoiceService` is an internal service injected from the backend plugin. Creating `invoiceResourceRef`, registering permissions, and supplying rules must match the same `resourceType`.

### Checking That Values Match

| Component | Value that must align |
| --- | --- |
| `createPermission.resourceType` | `INVOICE_RESOURCE_TYPE` |
| `createPermissionResourceRef().with()` | `pluginId: invoice`, `resourceType: invoice-record` |
| `createPermissionRule.resourceRef` | `invoiceResourceRef` |
| `permissionsRegistry.addResourceType()` | `resourceRef: invoiceResourceRef` |
| Request `resourceRef` | ID of the specific invoice |

If resource types do not match, the framework cannot properly associate permissions, conditions, and resource adapters.

## 9. Which Decisions Does a Policy Return?

The permission policy is where authorization logic is centralized. The policy receives a permission request and user information, then returns one of these decision types:

| Result | Meaning | When used |
| --- | --- | --- |
| `AuthorizeResult.ALLOW` | Allow the action | Policy has sufficient data to confirm access |
| `AuthorizeResult.DENY` | Deny the action | User does not meet criteria |
| `CONDITIONAL` | Pass conditions to the plugin to evaluate on resources | Decision depends on attributes of each resource |

Example of a simple policy:

```ts
import {
  AuthorizeResult,
  isPermission,
  type PolicyDecision,
} from '@backstage/plugin-permission-common';
import type { UserInfoService } from '@backstage/backend-plugin-api';
import { invoiceCreatePermission } from '@internal/invoice-common';
import type {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';

export class InvoicePermissionPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isPermission(request.permission, invoiceCreatePermission)) {
      const ownershipRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
        : [];
      const isBillingMember = ownershipRefs.includes('group:default/team-billing');
      return {
        result: isBillingMember
          ? AuthorizeResult.ALLOW
          : AuthorizeResult.DENY,
      };
    }

    return { result: AuthorizeResult.DENY };
  }
}
```

This example illustrates the basic permission `invoice.create`; production policies must determine how to retrieve ownership claims matching the Backstage version and identity resolver in use. The default `DENY` branch reflects a fail-closed approach: permissions not yet handled by the policy are denied until explicit rules are added.

For resource permissions, the policy can return conditions exported from the backend plugin:

```ts
import type { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isResourcePermission,
  type PolicyDecision,
} from '@backstage/plugin-permission-common';
import type {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';
import {
  invoiceConditions,
  createInvoiceConditionalDecision,
} from '@internal/invoice-backend';
import { INVOICE_RESOURCE_TYPE } from '@internal/invoice-common';

export class InvoiceResourcePolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isResourcePermission(request.permission, INVOICE_RESOURCE_TYPE)) {
      const ownershipRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
        : [];

      return createInvoiceConditionalDecision(
        request.permission,
        invoiceConditions.isInvoiceOwner({ ownerRefs: ownershipRefs }),
      );
    }

    return { result: AuthorizeResult.DENY };
  }
}
```

This snippet illustrates the policy portion for resource permissions. In a real application, combine specific permissions/actions with additional conditions such as invoice status, tenant, or manager roles. Avoid applying the exact same owner condition to every action if read, edit, and delete permissions have different requirements.

The two policy classes above are separated to clarify basic vs. resource permissions. In real applications, branches are typically combined into a single `PermissionPolicy` registered with the Permission Backend.

Do not copy the allow-all example from the Getting Started trial step into a production policy. Backstage may be configured with a default policy allowing all requests to verify integration; replace it with a real policy and enable the Permission Framework per deployment configuration.

## 10. Conditional Decisions for Catalog Entities

A built-in example in Backstage is permission to delete Catalog entities. A policy can allow users to delete entities they own. Catalog already defines the `catalog-entity` resource type and rules such as `isEntityOwner`.

Example policy:

```ts
import { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isPermission,
  type PolicyDecision,
} from '@backstage/plugin-permission-common';
import {
  catalogConditions,
  createCatalogConditionalDecision,
} from '@backstage/plugin-catalog-backend/alpha';
import { catalogEntityDeletePermission } from '@backstage/plugin-catalog-common/alpha';
import type {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';

export class CatalogPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isPermission(request.permission, catalogEntityDeletePermission)) {
      const ownershipRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials))
            .ownershipEntityRefs
        : [];

      return createCatalogConditionalDecision(
        request.permission,
        catalogConditions.isEntityOwner({
          claims: ownershipRefs,
        }),
      );
    }

    return { result: AuthorizeResult.DENY };
  }
}
```

The policy does not need to load every Catalog entity itself. It returns the `isEntityOwner` condition; the Catalog backend knows how to apply the condition to entities. This decouples the policy from plugin data structures and allows Catalog to optimize filtering. Some Catalog permission APIs still reside under `alpha` paths; check API status for your version.

If a policy applies to every permission with the `catalog-entity` resource type, you can use `isResourcePermission(request.permission, 'catalog-entity')` to narrow the permission type. However, not all Catalog permissions are resource permissions. Entity creation permissions cannot check ownership on an entity that does not exist yet; that case requires a direct `ALLOW` or `DENY` decision.

## 11. Enforcing Decisions in the Backend

Defining permissions and policies is not enough. The plugin backend must call the Permission Service at the route or service performing the operation.

### For basic permissions

Use `permissions.authorize` when a definitive decision is needed:

```ts
const credentials = await httpAuth.credentials(request, {
  allow: ['user'],
});

const [decision] = await permissions.authorize(
  [{ permission: invoiceCreatePermission }],
  { credentials },
);

if (decision.result !== AuthorizeResult.ALLOW) {
  throw new NotAllowedError('You are not allowed to create invoices');
}

const invoice = await invoiceService.create(input);
```

The plugin extracts credentials from the request, asks the Permission Service, checks the result, and performs the business operation only when allowed. Permission checks should run before creating side effects.

### For resource permissions and conditional decisions

When an endpoint lists data, the policy can return conditions that need to be translated into a data-layer filter:

```ts
const credentials = await httpAuth.credentials(request, {
  allow: ['user'],
});

const [decision] = await permissions.authorizeConditional(
  [{ permission: invoiceReadPermission }],
  { credentials },
);

if (decision.result === AuthorizeResult.DENY) {
  throw new NotAllowedError('You are not allowed to read invoices');
}

const filter =
  decision.result === AuthorizeResult.CONDITIONAL
    ? decision.conditions
    : undefined;

const invoices = await invoiceService.list({ permissionFilter: filter });
response.json(invoices);
```

This example illustrates a resource-listing endpoint. `invoiceService.list` must know how to translate conditions into data queries; never ignore filters when the policy returns `CONDITIONAL`. For a specific resource, the authorization request must include the exact ID's resource reference, and the plugin must handle the decision using the appropriate API.

Never fetch all data and return it to the client while merely hiding rows on the frontend. Conditions must be applied at the backend/data layer before data is returned externally.

## 12. Frontend Only Supports User Experience

The frontend can use permissions to show, hide, or disable action buttons. For example, an invoice creation button can be disabled if the user lacks `invoiceCreatePermission`.

```tsx
import { usePermission } from '@backstage/plugin-permission-react';
import { invoiceCreatePermission } from '@internal/invoice-common';

export function CreateInvoiceButton() {
  const { allowed, loading } = usePermission({
    permission: invoiceCreatePermission,
  });

  return (
    <Button disabled={loading || !allowed}>
      Create Invoice
    </Button>
  );
}
```

For application-level routes, `RequirePermission` can block unauthorized users from opening a page. For components or actions, `usePermission` helps display appropriate state.

Frontend authorization only improves UX. Users can still call backend APIs directly or modify requests with other tools. Therefore, backend routes must enforce the same permissions; do not rely on hiding buttons to protect data or actions.

## 13. Enabling and Configuring the Permission Framework

In `app-config.yaml`, enable the permission framework:

```yaml
permission:
  enabled: true
```

The backend needs to register the Permission Backend and policy module. Example with the new backend system:

```ts
backend.add(import('@backstage/plugin-permission-backend'));
backend.add(
  import('@internal/backstage-plugin-permission-backend-module-custom'),
);
```

If the application scaffold registers the allow-all module for testing, replace it with the organization's policy module before deployment. Check `packages/backend/src/index.ts` to ensure the intended policy is actually loaded.

Items to verify:

- `permission.enabled` is enabled in environments requiring enforcement.
- Permission backend is registered.
- Only one authoritative policy is configured per application design.
- Plugins have registered the permissions/resource types they use.
- Backend routes actually call the Permission Service.
- Sign-in resolver provides appropriate identity and ownership claims.
- Frontend permission checks do not replace backend checks.

Package names, modules, and registration mechanisms may differ between legacy backend and the new backend system. Use the integration approach matching your application version.

## 14. Permission Matrix for a Developer Portal

Example of a portal with Catalog, Scaffolder, and a deployment plugin:

| Permission | Type | Action | Applicable rule |
| --- | --- | --- | --- |
| `catalog.entity.read` | Resource: `catalog-entity` | `read` | Organization members can read entities within scope |
| `catalog.entity.delete` | Resource: `catalog-entity` | `delete` | Owner or platform admin can unregister entity |
| `scaffolder.template.execute` | Can be basic or resource depending on plugin definition | `use` | Only authorized groups can run the selected template |
| `scaffolder.task.read` | Resource if decided per specific task | `read` | Task creator or operator can view |
| `invoice.create` | Basic | `create` | Team Billing members can create invoices |
| `invoice.update` | Resource: `invoice-record` | `update` | Owner or management group can edit invoices |
| `deployment.execute` | Can be a resource permission if dependent on environment/service | `use` | Only release managers can deploy to production |

This is an illustrative design matrix, not a default list of built-in permissions for every plugin. Use the actual permission constants exported by each plugin; do not guess permission names for other plugins.

### Role-Based Model

| User group | Catalog read | Create service | Update owned service | Deploy production |
| --- | --- | --- | --- | --- |
| Developer | Allowed per policy | Per golden path | Only entities within owned scope | Denied |
| Team Lead | Allowed | Allowed within team scope | Entities belonging to team | Per approval workflow |
| Platform Engineer | Allowed | Manage templates/platform | Per platform responsibility | Per operational permissions |
| Release Manager | Allowed | Per policy | Per assigned scope | Allowed per policy |

Roles are a way to organize policies. Permissions remain the technical unit a plugin requests when performing an action. A person can have multiple roles and ownership references; policies must clearly define how they combine.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Declaring permissions without enforcing them on the backend | API still executes the action | Call Permission Service in executing routes/services |
| Using basic permission for actions requiring per-resource owner checks | Cannot filter permissions per object | Switch to resource permission and define rules |
| Confusing `resourceType` with resource ID | Permission bound to wrong scope | Use `resourceType` for the category; `resourceRef` for the instance |
| Policy returns CONDITIONAL but backend ignores conditions | Out-of-scope data is still returned | Translate conditions into data-layer filters |
| `apply` and `toQuery` have different semantics | List and detail endpoints produce different authorization results | Test both evaluation paths on the same dataset |
| Frontend only hides buttons | API can be called directly | Enforce on the backend; frontend only improves UX |
| Policy defaults to ALLOW | New permissions may open unexpectedly | Design default DENY or explicit rules per permission |
| Treating Catalog owner as system privilege | Ownership metadata used to grant overly broad access | Check authorization at the backend and target systems |
| Unplanned renaming of permissions/resource types | Plugin, policy, and registry fall out of sync | Manage as a contract change, update in sync, and test |

## 16. Design and Verification Workflow

When adding a new action to a plugin:

1. Describe the exact action needing protection.
2. Determine whether the decision depends on a resource instance.
3. Choose basic permission or resource permission.
4. Pick stable permission and action names.
5. If a resource permission, define `resourceType`, `resourceRef`, and necessary rules.
6. Register permissions/resource types via `PermissionsRegistryService`.
7. Write policies for ALLOW, DENY, and CONDITIONAL as needed.
8. Enforce at backend routes and pass conditions to the data layer when required.
9. Add frontend checks so users know whether an action is available.
10. Test with multiple identities, resource owners, and resource states.

### Minimum Test Matrix

| User | Resource | Action | Expected result |
| --- | --- | --- | --- |
| Owner | Own invoice | `read` | ALLOW |
| Owner | Own invoice | `update` | ALLOW |
| Other developer | Someone else's invoice | `read` | DENY or filtered out of list |
| Other developer | Someone else's invoice | `update` | DENY |
| Billing member | Create new invoice | `create` | ALLOW |
| Unauthenticated user | Private invoice | `read` | DENY |
| Release Manager | Production deployment | `use` | ALLOW per policy |
| Developer | Production deployment | `use` | DENY |

Test calling the API directly, not just clicking buttons in the UI. For resource permissions, test both detail endpoints and list endpoints to confirm conditions are applied correctly.

## 17. Hands-On Exercise

**Context:** the Billing team is building an invoice management plugin in Backstage. Members of Team Billing can create invoices; only the owner or authorized personnel can read/edit invoices; deletion requires a separate permission.

**Requirements:**

1. Declare `invoice.create` as a basic permission.
2. Declare `invoice.read`, `invoice.update`, and `invoice.delete` with resource type `invoice-record`.
3. Create `invoiceResourceRef` and rule `isInvoiceOwner`.
4. Register the basic permission using `addPermissions` and the resource type using `addResourceType`.
5. Write a policy deciding `invoice.create` based on Team Billing membership and returning conditional decisions for resource permissions.
6. Integrate `permissions.authorize` or `authorizeConditional` into the corresponding backend routes.
7. Use `usePermission` to disable the create-invoice button when the user lacks permission.
8. Write a test matrix for owner, non-owner, Billing member, and anonymous user.

**Completion criteria:** permission name, action, resource type, and resource reference are consistent; policy produces clear decisions; backend enforces every operation; conditions are applied before returning data; frontend reflects permissions enforced by the backend.

## 18. Self-Check Questions

1. How does a permission differ from an action?
2. When should you choose a basic permission instead of a resource permission?
3. How does `resourceType` differ from `resourceRef`?
4. Why can `invoice.create` usually be a basic permission?
5. What must the plugin backend do next upon receiving `CONDITIONAL`?
6. Why must `apply` and `toQuery` share the same semantics?
7. Why is hiding a button on the frontend not enough to protect an API?
8. Does a permission definition automatically grant permissions to a Group?

**Hints:** a permission is a named right; an action describes the operation; basic permissions do not depend on a resource instance; resource permissions are tied to a resource category and can inspect instances; `resourceType` is the category while `resourceRef` is the specific ID; `CONDITIONAL` requires the plugin to apply conditions; the frontend only improves UX; policies decide access based on identity and rules.

## References

- [Backstage – Permissions Overview](https://backstage.io/docs/permissions/overview/) — Permission Framework architecture and authorization flow.
- [Backstage – Permission Concepts](https://backstage.io/docs/permissions/concepts/) — permissions, policies, resources, rules, and conditional decisions.
- [Backstage – Getting Started](https://backstage.io/docs/permissions/getting-started/) — enabling the framework and scaffolding a permission policy.
- [Backstage – Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/) — policies, ownership conditions, and resource types.
- [Backstage – Defining Custom Permission Rules](https://backstage.io/docs/permissions/custom-rules/) — creating rules and conditions for resources.
- [Backstage – Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/) — using the Permission Service in backend plugins.
- [Backstage – Frontend Integration](https://backstage.io/docs/permissions/frontend-integration/) — protecting routes and UI with permissions.
- [Backstage – Plugin Permission Integration](https://backstage.io/docs/next/golden-path/plugins/integrations/permissions/) — basic/resource permissions, registry, rules, and backend enforcement; verify supported version.

Examples in this lesson are design skeletons for learning. Permission constants, package exports, alpha APIs, and resource type registration must be verified against your actual Backstage version and plugins before implementation.
