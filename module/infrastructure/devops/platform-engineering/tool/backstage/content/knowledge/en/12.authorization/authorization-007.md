# Applying Permissions to Catalog Reads, Data Edits, and Entity Registration

## 1. Lesson Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage combines **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a developer self-service experience. The Catalog holds information about Components, APIs, Resources, Systems, Domains, Users, and Groups. Some people only need to browse; service owners may need to update metadata; the Platform team may register entity sources; and Scaffolder can create repositories and register new Components.

If all users have identical permissions, the portal cannot satisfy the principle of least privilege. If buttons are merely hidden in the UI, users can still call backend APIs directly. Therefore, permissions must be designed at the right layers:

- **Authentication:** verify who the caller is.
- **Permission policy:** decide which actions the caller is permitted to perform.
- **Plugin/backend enforcement:** enforce the decision before reading or modifying resources.
- **Data source:** restrict permissions in Git/SCM when metadata is managed in repositories.

After this lesson, you will be able to distinguish entity read permissions, source data modification permissions, location/entity registration permissions, and Software Template execution permissions; design policies based on User/Group/ownership; and test both allowed and denied scenarios.

## 2. Authentication vs. Authorization

**Authentication** answers “who did the request come from?”. Backstage typically authenticates users or services through auth providers and the backend auth framework.

**Authorization** answers “what is this principal allowed to do on which resource?”. Backstage's Permission Framework represents actions as permissions and routes queries to a policy for decisions.

For example:

1. Alice signs in successfully and is mapped to `user:default/alice`.
2. Catalog receives a request to read `component:commerce/orders-api`.
3. The permission policy checks whether Alice has an ownership claim matching the entity.
4. The Catalog backend enforces the decision and returns the entity only if read access is granted.

Signing in successfully does not mean Alice is allowed to read every entity or register every repository. Similarly, a User being a member of a Group does not automatically grant all privileges for that Group; the policy must explicitly specify how membership/ownership is used.

## 3. What Components Make Up the Permission Framework?

| Component | Role | Example |
| --- | --- | --- |
| **Permission** | Represents an action to control | `catalog.entity.read`, `catalog.location.create` |
| **Principal** | User or service making the request | `user:default/alice`, backend service |
| **Permission policy** | Makes decisions based on permission and principal | Only the owner can unregister an entity |
| **Resource** | Object the permission operates on | Catalog entity, Scaffolder task |
| **Rule** | Condition checked on a single resource | Entity owner belongs to one of the claims |
| **Condition** | A rule bound with specific parameters | `isEntityOwner({ claims })` |
| **Decision** | Outcome returned by the policy | `ALLOW`, `DENY`, `CONDITIONAL` |
| **Enforcement** | Plugin/backend applies the decision | Catalog filters entities before returning results |

Backstage separates **decision** from **enforcement**. The central policy returns an outcome; the plugin owning the resource is responsible for enforcing conditions on its own data. Consequently, the policy does not have to load all Catalog entities or know the plugin's internal database details.

~~~mermaid
flowchart TD
  Request["HTTP/API request"]
  Auth["Authentication<br/>identify User/Service"]
  Permission["Permission request<br/>action + resource"]
  Policy["Central permission policy"]
  Decision{"ALLOW / DENY / CONDITIONAL"}
  Enforce["Plugin backend enforcement"]
  Result["Return data or execute action"]
  Reject["Reject request"]
  Request --> Auth --> Permission --> Policy --> Decision
  Decision -->|ALLOW| Enforce
  Decision -->|CONDITIONAL| Enforce
  Enforce --> Result
  Decision -->|DENY| Reject
~~~

### Basic Permissions and Resource Permissions

- **Basic permissions** control actions not tied to a specific existing resource, such as creating a new location. The policy typically returns a definitive `ALLOW` or `DENY`.
- **Resource permissions** apply to a specific resource, such as reading a Catalog entity. The policy can return a conditional decision so the plugin evaluates rules on each resource.

Conditional decisions are especially useful for querying large lists. Catalog can translate conditions into queries/filters instead of the policy loading every entity into memory and filtering manually.

## 4. Permissions Related to Software Catalog

Catalog publishes permissions for various operations. Permission names and API stability may change across versions/plugins; some exports currently reside under `alpha` paths. Check your Backstage dependencies before importing.

| Permission | General meaning | Control type |
| --- | --- | --- |
| `catalog.entity.read` | Read Catalog entity | Resource permission |
| `catalog.entity.create` | Create entity directly via supported API | Basic permission |
| `catalog.entity.delete` | Delete/unregister entity via corresponding API | Resource permission |
| `catalog.entity.refresh` | Request entity refresh | Resource permission |
| `catalog.entity.validate` | Check/validate entity | Per version's permission definition |
| `catalog.location.create` | Register a new location | Basic permission |
| `catalog.location.read` | Read location list/details | Per permission definition |
| `catalog.location.delete` | Remove a location | Per permission definition |
| `catalog.location.analyze` | Analyze a location before registration | Basic permission |
| `catalog.ingestion.read` | Read ingestion information | Per permission definition |
| `catalog.ingestion.manage` | Manage ingestion | Per permission definition |

Do not merge these operations into a single “Catalog admin” privilege. For example, someone who needs to view the Catalog does not necessarily need to register locations; someone permitted to refresh entities does not necessarily have permission to delete them.

### Entity Registration Usually Goes Through Locations

The typical import flow registers a **location** pointing to a descriptor. Thus, `catalog.location.create` and `catalog.location.analyze` are often critical when implementing entity registration. Some APIs/actions may use `catalog.entity.create` or other permissions; verify the actual endpoint/action invoked.

Registering a location can cause Catalog to read and ingest multiple entities from that source. Always validate allowed hosts, repositories, branches, paths, and kinds before accepting.

## 5. Catalog Read Permissions by Ownership

A common policy is:

- Internal users may read public entities in the Catalog.
- Sensitive entities are visible only to owners or designated groups.
- Service principals read only through authorized backend flows.

You can use ownership claims provided by `userInfo` and the `catalogConditions.isEntityOwner` rule to filter entities by owner.

The example policy below illustrates **owner-only reading of Catalog entities**. This is a restrictive policy to demonstrate conditional decisions; real systems may add branches for Platform, Security, or public entities.

~~~ts
import { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isPermission,
  PolicyDecision,
} from '@backstage/plugin-permission-common';
import {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';
import {
  catalogConditions,
  createCatalogConditionalDecision,
} from '@backstage/plugin-catalog-backend/alpha';
import {
  catalogEntityReadPermission,
  catalogLocationCreatePermission,
  catalogEntityDeletePermission,
} from '@backstage/plugin-catalog-common/alpha';

export class CatalogPermissionPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isPermission(request.permission, catalogEntityReadPermission)) {
      const claims = user
        ? (await this.userInfo.getUserInfo(user.credentials))
            .ownershipEntityRefs
        : [];

      return createCatalogConditionalDecision(
        request.permission,
        catalogConditions.isEntityOwner({ claims }),
      );
    }

    if (isPermission(request.permission, catalogLocationCreatePermission)) {
      // Example: only authenticated users may request location registration.
      return {
        result: user ? AuthorizeResult.ALLOW : AuthorizeResult.DENY,
      };
    }

    if (isPermission(request.permission, catalogEntityDeletePermission)) {
      // Do not allow entity deletion in the sample policy.
      return { result: AuthorizeResult.DENY };
    }

    // Deny-by-default pattern: add other valid permissions before
    // deploying the policy to a multi-plugin application.
    return { result: AuthorizeResult.DENY };
  }
}
~~~

**Key points:**

- `userInfo.getUserInfo(user.credentials)` retrieves ownership refs from the authenticated identity.
- `catalogConditions.isEntityOwner` creates a condition checking the owner on each entity.
- `createCatalogConditionalDecision` passes the condition to the Catalog backend for enforcement.
- `catalog.location.create` creates a new resource, so the example returns a definitive decision.
- The sample policy denies other permissions; before production use, add branches for Scaffolder, TechDocs, and required plugins to avoid unintentionally locking valid features.

Never use `ownershipEntityRefs` sent from the frontend. The backend must retrieve claims from verified credentials.

## 6. Catalog Data Editing Permissions: Identify the Source of Truth First

The Catalog is typically a **structured mirror** of descriptors managed in Git or other data sources. In a standard setup, development teams edit `catalog-info.yaml` in a repository and open a pull request; Catalog re-reads the source and updates the entity.

This means:

- Permission to edit metadata in a repository is controlled by SCM (GitHub/GitLab/Bitbucket), branch protection, and review workflows.
- Catalog permissions govern Catalog operations such as reading, refreshing, validating, registering locations, or unregistering.
- Refresh permission is not permission to edit descriptor contents.
- Unregister permission is not synonymous with permission to delete the repository or source files.

| Need | Primary control point | Notes |
| --- | --- | --- |
| View entity | `catalog.entity.read` | Can use conditional policy by owner/visibility |
| Edit `catalog-info.yaml` | SCM repository/branch permissions | Usually done via pull request |
| Refresh entity | `catalog.entity.refresh` | Requests Catalog to re-read the source |
| Validate descriptor/location | Corresponding validate/analyze permission | Does not implicitly grant repository write access |
| Unregister entity/location | `catalog.entity.delete` or `catalog.location.delete` depending on flow | Assess impact on source-managed entities |
| Register new descriptor | `catalog.location.create` or corresponding API/action | Validate allowed location and kinds |

If your application has a custom plugin allowing direct entity edits, that plugin must define its own permissions or use appropriate ones and enforce them on the backend. Never assume Catalog permissions automatically protect another plugin's write APIs.

### Read-only Catalog Mode

If the Catalog is designed as a mirror of external sources and only managed providers/locations may introduce data, consider:

~~~yaml
catalog:
  readonly: true
~~~

This mode disables registering and deleting locations via the Catalog API. It suits Catalog models that strictly read from authoritative sources. However, it can also break plugins relying on the Catalog API to create/update/delete entities; evaluate before enabling. It is not a replacement for permission policies on other APIs.

## 7. Location and Entity Registration Permissions

Registering entities from repositories carries higher risk than reading the Catalog because a location can make the backend access a new source. Break down the flow:

1. **Analyze:** check the URL/location, reach the source, and preview discovered entities.
2. **Authorize:** verify the user is allowed to register that source.
3. **Validate:** check host, kind, repository/namespace, and organizational conventions.
4. **Register:** call the Catalog API/action to create the location.
5. **Observe:** monitor processing status and handle errors.

Example configuration restricting ingested kinds:

~~~yaml
catalog:
  rules:
    - allow: [Component, API, Location, Template]
~~~

When `catalog.rules` is declared, this configuration replaces the default kind list. Include every kind your system actually needs—such as `Group`, `User`, `Domain`, `System`, or `Resource`; otherwise, those entity kinds may be rejected. If you need to ingest Groups from a specific organizational source, set a dedicated rule on that location. **Catalog rules govern which kinds are accepted during ingestion, not user permission policies.** They do not replace checks on who can register locations or read entities.

To reduce risk:

- Allow only organization-managed SCM hosts.
- Do not let users register arbitrary URLs or unauthorized local files.
- Restrict accepted kinds per source.
- Distinguish provider-managed sources from user-registered locations.
- Use permissions and auditing to track who creates/removes locations.
- Consider Catalog readonly mode if all sources must be centrally managed.

## 8. Authorizing Software Templates and Scaffolder

Entity registration is often the final step of a Software Template after creating a repository. Therefore, control all of:

- Who can create a Scaffolder task.
- Who can view template parameters and steps.
- Who can execute specific actions.
- Who can view others' logs/tasks or cancel tasks.
- Which templates are ingested into the Catalog.

Scaffolder provides permissions such as `task.create`, `task.read`, `task.cancel`, `action.execute`, `template.parameter.read`, and `template.step.read` (export and package names may vary by version). Tags can be attached to parameters/steps in templates so policies can enforce conditional access.

Example:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-service
  title: Create Service
spec:
  type: service
  parameters:
    - title: Service details
      properties:
        name:
          type: string
          title: Service name
        repoUrl:
          type: string
          title: Repository location
    - title: Restricted settings
      properties:
        productionNamespace:
          type: string
          title: Production namespace
      backstage:permissions:
        tags:
          - production
  steps:
    - id: publish
      name: Publish repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
      backstage:permissions:
        tags:
          - repository-publish
    - id: register
      name: Register in Catalog
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml
      backstage:permissions:
        tags:
          - catalog-registration
~~~

Tags only mark parameters/steps for the policy to inspect; tags themselves neither grant nor deny permissions. The policy must handle the corresponding parameter/step read permissions and action permissions. Verify action input/output schemas for your Scaffolder version.

To restrict actions, policies can check `actionExecutePermission` and use `scaffolderActionConditions.hasActionId`. To restrict reading parameters/steps, use `templateParameterReadPermission`, `templateStepReadPermission`, and `scaffolderTemplateConditions.hasTag`. Permissions to create tasks, read tasks, and cancel tasks are separate permissions; do not combine them.

## 9. Frontend Permission UI Does Not Replace Backend Enforcement

The frontend can use the Permission API to hide or disable buttons when a user lacks permission:

~~~tsx
import { RequirePermission } from '@backstage/plugin-permission-react';
import { catalogEntityDeletePermission } from '@backstage/plugin-catalog-common/alpha';

export function UnregisterButton() {
  return (
    <RequirePermission permission={catalogEntityDeletePermission}>
      <button type="button">Unregister entity</button>
    </RequirePermission>
  );
}
~~~

This example illustrates a component that renders content only when the permission is granted. In a real application, use components/buttons and APIs compatible with your project's UI framework.

Frontend permission checks improve UX and avoid displaying unavailable actions. **The backend must still enforce permissions** on APIs/actions. Users can call APIs directly, bypassing the UI; therefore, never protect data solely by hiding buttons.

## 10. Configuring and Deploying the Permission Framework

### 10.1. Enabling the Framework

In application configuration:

~~~yaml
permission:
  enabled: true
~~~

The backend must install the Permission backend plugin and a policy module. Newly created apps may include an allow-all module for getting started or demonstrations. Before production, replace the default policy with one matching your organizational model; do not leave allow-all enabled when access control is required.

Conceptual backend registration example:

~~~ts
backend.add(import('@backstage/plugin-permission-backend'));
backend.add(
  import('@internal/plugin-permission-backend-module-policy'),
);
~~~

Module package names follow your workspace structure; replace with the actual policy package created in your project. Policy modules can be scaffolded with the Backstage CLI following the guide for your installed version.

### 10.2. Default Decision

In the policy, explicitly determine how unlisted permissions are handled:

- **Deny-by-default:** deny if no granting rule exists. Safer, but requires declaring sufficient permissions for every plugin in use.
- **Allow-by-default:** allow if no blocking rule exists. Easier initially, but prone to overlooking new permissions when adding plugins.

For production systems, prefer deny-by-default and review new permissions when upgrading plugins. If certain public features must be allowed, write explicit branches rather than defaulting to allowing everything.

### 10.3. User and Group Claims

Permission policies typically use `PolicyQueryUser` to obtain the User entity reference and credentials. For ownership-based policies, use `UserInfoService` to retrieve `ownershipEntityRefs` mapped from the sign-in resolver and Catalog Group memberships.

Ensure:

- The identity resolver provides accurate User entity references.
- Users/Groups are synced into the Catalog.
- Memberships are not stale.
- Email/display names are not arbitrarily used as claims without stable identity conventions.
- Service principals are handled separately rather than impersonating users.

## 11. Sample Permission Matrix for DEVOPS_BACKSTAGE

A reference model:

| Role | Read Catalog | Edit descriptor | Register location/entity | Refresh | Unregister |
| --- | --- | --- | --- | --- | --- |
| Developer | Entities permitted to view | Via PR on authorized repos | Not by default; via approved templates | Not by default | No |
| Service Owner | Owned entities and public entities | PR on service repository | Register via approved workflow/template | Managed entities | Authorized entities/locations within scope |
| Platform Engineering | All entities per policy | PR or source governance workflow | Yes | Yes | Yes with approval |
| Security/Audit | Within audit scope | Not by default | Not by default | Per audit need | Not by default |
| Automation service | Only data needed for jobs | Only granted operations | Only allowed locations/kinds | Per job | Only when workflow requires |

This matrix is a starting point for discussion; translate each cell into concrete permissions, conditions, and enforcement. “Read entire Catalog” may not be appropriate if the Catalog contains sensitive metadata. “Platform has all permissions” should also be split into operational roles and approval roles when organizations require dual control.

## 12. Testing Permissions

Testing must cover both allowed and denied scenarios:

| Scenario | Expected result |
| --- | --- |
| Alice owns Orders API and reads the entity | Allowed if owner-read policy applies |
| Bob is not the owner and reads a private entity | Denied or entity absent from results |
| Developer calls unregister API directly | Denied without delete permission |
| Service Owner registers a location on an allowlisted host | Allowed per policy |
| Developer registers a URL host outside allowlist | Denied |
| User attempts to register a kind disallowed by Catalog rules | Ingestion rejects the kind |
| Developer runs an authorized template | Task created successfully |
| Developer executes a forbidden action | Denied even if the template contains that step |
| User reads another person's task | Per task-read policy; not allowed by default |
| Anonymous request calls an authenticated API | Denied |

Testing layers:

1. **Policy unit tests:** verify each permission/principal returns the right decision.
2. **Backend integration tests:** call real APIs in backend tests and verify enforcement.
3. **Frontend tests:** verify buttons/fields hide or disable according to permissions.
4. **Negative tests:** call endpoints directly when unauthorized.
5. **Regression tests:** when adding plugins or upgrading dependencies, check new permissions and default decisions.

Do not test only the UI. Backend tests are mandatory to prove users cannot bypass the UI.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Hiding buttons only on the frontend | API can still be called directly | Enforce permissions on the backend |
| Treating Catalog rules as permissions | Confuses kind allowlist with user rights | Use Permission Framework and Catalog rules for their intended roles |
| Granting `catalog.location.create` to everyone | Any user can register new sources | Restrict by user/group, host, and workflow |
| Using ownership to allow all operations | Owners might delete/refresh/write unintentionally | Separate permissions by action |
| Treating refresh permission as descriptor edit permission | Catalog still pulls from source; does not edit source contents | Control writes in SCM |
| Policy defaults to `ALLOW` | New permissions can open unexpectedly | Deny-by-default and add explicit branches |
| Policy defaults to `DENY` without declaring new plugins | Valid features break after plugin installation | Review plugin permissions and update policy |
| Failing to distinguish basic/resource permissions | Conditional decision is inappropriate or fails to compile | Use definitive decisions for basic permissions; conditions for resource permissions |
| Checking only Users and ignoring service principals | Jobs/backend-to-backend calls fail or use wrong identity | Design separate rules for service principals |
| Stale Group sync | Wrong owner claims and mis-granted/unrevoked access | Monitor identity provider and membership sync |

## 14. Hands-On Exercise

**Scenario:** DEVOPS_BACKSTAGE has three groups:

- Developers: view Catalog and run templates to create services.
- Service Owners: read owned entities, update descriptors via pull requests, and refresh entities.
- Platform Engineering: register locations, manage ingestion, and handle entities/locations per workflow.

**Requirements:**

1. Create a permission matrix for `catalog.entity.read`, `catalog.location.create`, `catalog.location.analyze`, `catalog.entity.refresh`, and `catalog.entity.delete`.
2. Write a policy allowing owners to read entities using `catalogConditions.isEntityOwner`.
3. Write a basic permission branch allowing only Platform Engineering to register locations.
4. Deny unregistration unless the caller has explicit permission.
5. Identify SCM permissions needed for Service Owners to edit `catalog-info.yaml` via pull request.
6. Design permissions for Scaffolder tasks and publish/register actions.
7. Use template permission tags to restrict a production step.
8. Write tests for owner, non-owner, developer, service principal, and anonymous.
9. Test calling the API directly when the frontend hides the action.

**Completion criteria:** each action has its own permission, the policy returns proper definitive/conditional decisions, the backend enforces decisions, SCM governs source changes, and tests prove both allowed and denied rights.

## 15. Pre-Production Checklist

- [ ] Authentication accurately identifies User/Service principals.
- [ ] Permission Framework is enabled and the policy module is registered.
- [ ] Allow-all policy is not left enabled in controlled environments.
- [ ] Basic permissions and resource permissions are distinguished.
- [ ] Catalog reads are restricted appropriately by public/owner/group/role.
- [ ] Descriptor edits are controlled in SCM.
- [ ] Location registration/analysis is restricted by user/group and source.
- [ ] Refresh, validate, and delete/unregister are separate permissions.
- [ ] Catalog rules only govern kind ingestion and do not replace authorization.
- [ ] Scaffolder tasks, parameters, steps, and actions have suitable permissions.
- [ ] Frontend only supports UX; backend still enforces permissions.
- [ ] Unit, integration, and negative tests exist.
- [ ] Audit logs capture location registration/removal and sensitive actions.
- [ ] User/Group memberships and ownership claims stay synchronized.
- [ ] A permission review process exists when adding plugins or upgrading Backstage.

## 16. Key Takeaways

Applying authorization in Backstage requires accurately identifying **action, principal, and resource**. Permission policies make decisions; backend plugins enforce them; resource rules enable per-entity access checks. For Catalog, separate entity reading, SCM descriptor editing, refreshing, and registering/removing locations. For Scaffolder, control tasks, parameters, steps, and actions. Frontend permissions only enhance UX; true protection must reside on the backend. When ownership claims, Catalog rules, and SCM permissions are used for their intended purposes, DEVOPS_BACKSTAGE can enable self-service while restricting data access and modification.

## References

- [Backstage — Permission Concepts](https://backstage.io/docs/permissions/concepts/)
- [Backstage — Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/)
- [Backstage — Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/)
- [Backstage — Permission Frontend Integration](https://backstage.io/docs/permissions/frontend-integration/)
- [Backstage — Catalog Configuration and Rules](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage — Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
