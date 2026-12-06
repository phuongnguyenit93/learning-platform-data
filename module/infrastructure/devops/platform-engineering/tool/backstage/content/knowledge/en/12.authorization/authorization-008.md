# Controlling Permissions to Run Templates, Actions, and Access Tasks

## 1. Lesson Objectives

Backstage Software Templates help developers create services, repositories, and initial configurations via a self-service workflow. A single template run can create a repository, write metadata into the Software Catalog, call Git provider APIs, provision cloud resources, or trigger a deployment step. Tasks also store execution status, events, and logs. Therefore, the portal must clearly control **who can run templates, which actions are permitted to execute, and who can view or cancel tasks**.

Backstage provides the Permission Framework so plugins can declare permissions, backends send authorization requests, and permission policies decide whether to allow or deny. Scaffolder integrates this framework with dedicated permissions for tasks, actions, parameters, and steps.

This lesson belongs to the **Authorization** chapter of the **DEVOPS_BACKSTAGE** module. After this lesson, you will be able to:

- Distinguish authentication, authorization, permission, policy, and enforcement.
- Enable the Permission Framework and register a permission policy.
- Control permissions to create tasks, read tasks/logs, and cancel tasks.
- Restrict specific actions or action inputs in a Software Template.
- Attach permission tags to parameters and steps.
- Use conditional decisions to restrict tasks by creator or resource attributes.
- Check permissions on both frontend and backend, and design tests for allowed/denied scenarios.

## 2. Why Control Templates, Actions, and Tasks?

### 2.1. A Template Run Can Make Real Changes

A template can perform multiple steps:

- Fetch skeleton source code and render files.
- Create a repository on GitHub/GitLab.
- Write configuration files and `catalog-info.yaml`.
- Register a Component in the Software Catalog.
- Create secrets, cloud resources, or pipelines.
- Invoke an internal action to provision an environment.

If everyone can run every template and every action, users can create out-of-process resources, write to out-of-scope repositories, or trigger sensitive deployment steps.

### 2.2. Tasks May Contain Information That Needs Restriction

Scaffolder creates a task for each template execution. The task stores status, step results, events, and logs. Some logs may contain repository paths, environment names, error details, or input data. Consequently, template execution permissions and task reading permissions should be designed separately.

For example:

| Need | Permission to control |
| --- | --- |
| Who can launch a template | `scaffolder.task.create` |
| Who can view tasks and logs | `scaffolder.task.read` |
| Who can cancel a running task | `scaffolder.task.cancel` |
| Who can run a specific action | `scaffolder.action.execute` |
| Who can view tagged parameters/steps | `scaffolder.template.parameter.read`, `scaffolder.template.step.read` |
| Who can submit an inline template dry run | Corresponding `templateDryRunPermission` |

Exact permission names and exports depend on the package version. Examples in this lesson use current permission exports from Scaffolder common, where some APIs reside under `/alpha`.

### 2.3. Decision and Enforcement Model

```mermaid
flowchart TD
    U["Signed-in user"]
    UI["Scaffolder UI / API request"]
    P["Permission Framework"]
    POL["Permission Policy"]
    D{"Decision"}
    PL["Scaffolder backend<br/>enforce permission"]
    AL["Execute task/action"]
    DN["Reject request"]

    U --> UI --> P --> POL --> D
    D -->|"ALLOW / CONDITIONAL met"| PL
    D -->|"DENY / condition not met"| DN
    PL --> AL
```

The policy makes the decision; the plugin/backend is responsible for applying that decision. The UI can hide or disable buttons when a user lacks permission, yet direct requests to the backend must still be checked. Hiding buttons on the frontend does not replace enforcement.

## 3. Components of the Permission Framework

### 3.1. Permission

A permission represents an action or access right that a plugin wants to protect. For example, Scaffolder defines permissions to create tasks, read tasks, cancel tasks, and execute actions. Other plugins can also declare their own permissions for their data or operations.

A permission typically has a unique name and may carry attributes describing the resource/action. The plugin must query the permission on the backend and enforce the returned result.

### 3.2. Permission Policy

The permission policy is a central function receiving a request along with user information, then returning one of these decisions:

| Decision | Meaning |
| --- | --- |
| `ALLOW` | Allow the request |
| `DENY` | Deny the request |
| `CONDITIONAL` | Allow if the resource satisfies the described conditions |

Policies can implement RBAC (role/group-based), ABAC (attribute-based), custom rules, or integrate with an external authorization system. Backstage does not force an organization to use a single authorization model.

### 3.3. Resource, Rule, and Conditional Decision

Some permissions apply to a specific resource. For example, a user may read their own tasks but not someone else's tasks. The policy does not know the specific task data yet when receiving the request, so it returns a conditional decision containing a rule such as `isTaskOwner`.

The plugin owning the resource evaluates the condition on each task. This allows the backend to filter task lists or check a single task without the policy having to load all data itself to filter.

### 3.4. Authentication and Identity Resolver Are Prerequisites

A permission policy needs to know who the user is and, when needed, which Groups they belong to. Therefore, Backstage must have authentication and an appropriate identity resolver to provide `userEntityRef` along with membership/ownership information. If the resolver does not include group membership in identity claims, Group-based policies may not work as expected.

### 3.5. Enabling the Permission Framework

Configuration enabling the framework in `app-config.yaml`:

```yaml
permission:
  enabled: true
```

The backend needs to register the permission backend and a policy module. With the current backend system, the general structure may look like:

```ts
backend.add(import('@backstage/plugin-permission-backend'));
backend.add(
  import('@internal/backstage-plugin-permission-backend-module-custom'),
);
```

Internal package names and module scaffolding depend on workspace structure. You can generate a policy module using the scaffold command documented in Backstage docs, then register the module in the backend.

Some fresh installations include an allow-all policy module to get started. When deploying a real policy, ensure the default allow-all policy no longer precedes or replaces the controlling policy. If the policy returns `ALLOW` for every request, enabling the Permission Framework without restrictive rules still provides no operation protection.

## 4. Controlling Task Creation, Reading, and Cancellation

### 4.1. Three Independent Permissions

Scaffolder provides key permissions:

- `taskCreatePermission`: allows creating a new task, typically resulting from running a Software Template.
- `taskReadPermission`: allows viewing tasks, events, and related logs.
- `taskCancelPermission`: allows canceling a running task.

Do not merge these three permissions into a single “use Scaffolder” permission. For instance, a user might be allowed to create and read their own tasks but not cancel production tasks; a platform team might be allowed to view all tasks to support operations.

### 4.2. Sample Policy by Task Creator

Suppose an organization has two users:

- `alice` is a platform administrator: can create tasks, read all tasks, and cancel all tasks.
- `bob` is a developer: can create tasks, read only tasks he created, and cancel only tasks he created.
- Other users cannot create or cancel tasks; this sample policy also restricts reads by creator.

Condensed policy example:

```ts
import {
  taskCancelPermission,
  taskCreatePermission,
  taskReadPermission,
} from '@backstage/plugin-scaffolder-common/alpha';

import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';

import type {
  PermissionPolicy,
  PolicyDecision,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';

import {
  createScaffolderTaskConditionalDecision,
  scaffolderTaskConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';

export class ScaffolderPolicy implements PermissionPolicy {
  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    const userRef = user?.info.userEntityRef;

    if (isPermission(request.permission, taskCreatePermission)) {
      const allowed = [
        'user:default/alice',
        'user:default/bob',
      ].includes(userRef ?? '');

      return {
        result: allowed ? AuthorizeResult.ALLOW : AuthorizeResult.DENY,
      };
    }

    if (isPermission(request.permission, taskReadPermission)) {
      if (userRef === 'user:default/alice') {
        return { result: AuthorizeResult.ALLOW };
      }

      return createScaffolderTaskConditionalDecision(
        request.permission,
        scaffolderTaskConditions.isTaskOwner({
          createdBy: userRef ? [userRef] : [],
        }),
      );
    }

    if (isPermission(request.permission, taskCancelPermission)) {
      if (userRef === 'user:default/alice') {
        return { result: AuthorizeResult.ALLOW };
      }

      if (userRef === 'user:default/bob') {
        return createScaffolderTaskConditionalDecision(
          request.permission,
          scaffolderTaskConditions.isTaskOwner({
            createdBy: [userRef],
          }),
        );
      }

      return { result: AuthorizeResult.DENY };
    }

    // Integrate other portal permissions here.
    return { result: AuthorizeResult.DENY };
  }
}
```

This example focuses on Scaffolder. If used as the portal's sole policy, the final branch will deny Catalog and other plugin permissions; add rules for required plugins or combine policies per your organization's architecture.

### 4.3. What Does `isTaskOwner` Check?

The `isTaskOwner` rule compares the user's identity with the task creator (`createdBy`). It does not mean the person is the owner of the Template, Component, or Group owning the service. This is access based on **who launched the task**.

For example:

- `bob` creates task T1 → `bob` can read T1 and can cancel T1 under the sample policy.
- `alice` is an administrator → can read/cancel T1.
- `carol` is the owner of the Component generated by the template but did not launch T1 → does not automatically get permission to read T1 under this rule.

If business logic needs to let a Component's owner or Group members view a task, define conditions matching that metadata and inspect identity claims. Do not conflate `createdBy` with `spec.owner` when those two responsibilities are not equivalent.

### 4.4. Task Retry

Retrying is an operation that can re-trigger work and cause external side effects. Following changes in Backstage v1.41.0, retrying a task requires both task read permission and task create permission; task cancel permission is no longer used in place of create permission. Check your project's changelog and package versions before applying policies because task permissions are transitioning to resource permissions in the `/alpha` API.

## 5. Restricting Parameters and Steps in Templates

### 5.1. Tagging Sections Needing Protection

A template can mark a parameter group or step with the `backstage:permissions` property:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: deploy-service
spec:
  type: service
  parameters:
    - title: Basic information
      properties:
        name:
          title: Service name
          type: string

    - title: Production configuration
      properties:
        deploymentTarget:
          title: Target environment
          type: string
      backstage:permissions:
        tags:
          - production

  steps:
    - id: create-repository
      name: Create repository
      action: publish:github
      input:
        repoUrl: github.com?owner=acme&repo=demo

    - id: deploy-production
      name: Deploy to production
      action: deploy:production
      input:
        service: demo
      backstage:permissions:
        tags:
          - production
```

In this example, the production configuration parameter group and the production deployment step are tagged with `production`. Policies can use `templateParameterReadPermission` and `templateStepReadPermission` to restrict who can read the tagged sections.

Tags are only labels for the policy to evaluate; they do not automatically generate allow/deny rules. The policy must return a conditional decision using the corresponding rules.

### 5.2. Policy for Tagged Parameters and Steps

The example below prevents `bob` from reading parameters/steps carrying the `secret` tag:

```ts
import {
  templateParameterReadPermission,
  templateStepReadPermission,
} from '@backstage/plugin-scaffolder-common/alpha';

import {
  createScaffolderTemplateConditionalDecision,
  scaffolderTemplateConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';

if (
  isPermission(request.permission, templateParameterReadPermission) ||
  isPermission(request.permission, templateStepReadPermission)
) {
  if (user?.info.userEntityRef === 'user:default/bob') {
    return createScaffolderTemplateConditionalDecision(
      request.permission,
      {
        not: scaffolderTemplateConditions.hasTag({ tag: 'secret' }),
      },
    );
  }
}
```

Under this condition, `bob` can read parameters/steps without the `secret` tag; sections with that tag are restricted. Other users follow the remaining policy branches. Design default branches intentionally rather than accidentally exposing sensitive content.

### 5.3. Reading Parameters/Steps Differs from Executing Actions

Permission to read parameters/steps controls viewing or accessing the corresponding template content. It does not replace `actionExecutePermission`. If a step contains an action creating repositories or deploying to production, protect action execution as well. Also, never put real passwords, tokens, or secrets into parameter/step inputs or logs just because a permission tag was attached.

## 6. Controlling Permitted Actions

### 6.1. `actionExecutePermission`

Scaffolder provides `actionExecutePermission` so policies can restrict specific actions. This is useful when templates contain actions with varying impacts, such as:

- `debug:log`: writes logs for inspection.
- `publish:github`: creates or updates a GitHub repository.
- Internal actions deploying services or provisioning cloud resources.
- Actions managing DNS, secrets, clusters, or production environments.

Do not grant permission to execute every action merely because a user is allowed to run templates. Each action should be evaluated based on its impact and input data.

### 6.2. Restricting by Action ID

Illustrative example: disallow `bob` from executing the `publish:github` action:

```ts
import { actionExecutePermission } from '@backstage/plugin-scaffolder-common/alpha';

import {
  createScaffolderActionConditionalDecision,
  scaffolderActionConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';

if (isPermission(request.permission, actionExecutePermission)) {
  if (user?.info.userEntityRef === 'user:default/bob') {
    return createScaffolderActionConditionalDecision(
      request.permission,
      {
        not: scaffolderActionConditions.hasActionId({
          actionId: 'publish:github',
        }),
      },
    );
  }
}
```

The policy above illustrates blocking an action ID for a user. Replace `publish:github` with the actual action ID in your Backstage instance and write default branches according to your organization's policy.

### 6.3. Restricting Action Inputs

Multiple rules can be combined to restrict both action ID and input attributes. For example, a policy can deny the `debug:log` action when the `message` input has a specific value:

```ts
if (isPermission(request.permission, actionExecutePermission)) {
  if (user?.info.userEntityRef === 'user:default/bob') {
    return createScaffolderActionConditionalDecision(
      request.permission,
      {
        not: {
          allOf: [
            scaffolderActionConditions.hasActionId({
              actionId: 'debug:log',
            }),
            scaffolderActionConditions.hasProperty({
              key: 'message',
              value: 'not-this!',
            }),
          ],
        },
      },
    );
  }
}
```

Conditions can combine `allOf`, `anyOf`, `not`, action IDs, and input properties using rules provided by Scaffolder. For custom actions, validate input schemas and sensitive fields; do not use simple rules as a substitute for input validation inside the action itself.

### 6.4. Controlling Inline Dry Runs

Permission `templateDryRunPermission` controls who can submit inline Software Template dry runs. It applies to the `/v2/dry-run` endpoint and the `scaffolder:dry-run-template` backend action. Direct requests to the endpoint also require `taskCreatePermission`, and each action executed during the dry run still needs to be evaluated via `actionExecutePermission`.

A dry run is no reason to skip action checks. Template previews may perform simulated operations or invoke actions as supported by the provider; keep action policies consistent between dry runs and real tasks.

## 7. Combining Permissions Across a Template Workflow

A single template run can require multiple different permissions:

```mermaid
flowchart TD
    A["User opens template"]
    B["Read parameters and steps"]
    C["Submit request to run template"]
    D["taskCreatePermission"]
    E["Check action per step"]
    F["actionExecutePermission"]
    G["Create task and execute"]
    H["Read task / logs"]
    I["taskReadPermission"]
    J["Cancel task if needed"]
    K["taskCancelPermission"]

    A --> B --> C --> D --> E --> F --> G --> H --> I
    G --> J --> K
```

Example developer flow:

1. Open an authorized template.
2. Read parameters/steps not restricted by policy.
3. Submit a request to create a task.
4. Policy checks `taskCreatePermission`.
5. Backend checks `actionExecutePermission` for each action.
6. Task is created and executed.
7. Developer views task/logs if `taskReadPermission` allows.
8. Developer cancels task if `taskCancelPermission` allows.

Having permission to create tasks does not mean reading every task is allowed. Having permission to read tasks does not mean canceling tasks is allowed. Having permission to run templates does not mean running every action a template might invoke.

## 8. Restricting Template Sources and Protecting Data

### 8.1. Ingest Templates Only from Trusted Sources

Permissions for actions and steps should be paired with template source governance. Ingest templates into the Catalog only from reviewed repositories/paths; restrict who can edit templates and require change approval workflows. If users can register templates without control, they could introduce a template definition containing out-of-process actions.

### 8.2. Do Not Use Permission Tags as a Substitute for Secret Management

The `secret` tag can restrict reading parameters/steps, but it does not turn secret values into safe data. Make sure to:

- Retrieve secrets from a secret manager or backend credentials via supported mechanisms.
- Pass credentials through the action's secure context.
- Never print secrets to task logs or error messages.
- Never store real tokens in template YAML or repositories.
- Restrict permission to view tasks/logs because logs can contain inputs and error details.

### 8.3. Protecting Custom Actions

Actions with side effects must validate inputs and handle permissions properly on their own. For example, a production deployment action should validate target, project, namespace, and environment against an allowlist. Do not rely solely on the template UI hiding steps or actions not appearing in the list.

When an action calls external systems, actual privileges also depend on the credentials used by the backend and policies on the target system. Backstage permissions govern requests inside the portal; they do not replace IAM/RBAC in Git providers, cloud platforms, Kubernetes, or CI/CD.

## 9. Frontend and Backend Enforcement

### 9.1. Frontend Adapts Experience Based on Permissions

The frontend can check permissions before displaying routes or operations. Example using `RequirePermission` to restrict a route:

```tsx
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
```

This example uses a Catalog permission to illustrate the frontend mechanism. For Scaffolder, the plugin can likewise use corresponding permissions to hide or disable features. However, the backend must still check every request that has an effect.

### 9.2. The Backend Is Where Decisions Are Enforced

Backend plugins request permissions from the permission backend and enforce the results. If the policy denies access, the backend must not proceed with the request. For resource permissions, the plugin must apply conditions to each resource or use conditions to filter lists.

Do not check permissions only inside React components. Users can call endpoints directly with an HTTP client; if the backend does not enforce, hiding UI buttons will not prevent the action.

### 9.3. Plugins Must Integrate the Permission Framework

Not every custom plugin/action is automatically protected simply because the Permission Framework is enabled. Plugins must declare permissions and backends must request/enforce them. For custom-developed plugins, define permissions, check them in backend routes/actions, and provide matching frontend feedback.

## 10. Testing Policies and Troubleshooting

### 10.1. Test Matrix

Use at least three personas: platform administrator, developer, and unauthorized user.

| Operation | Platform admin | Developer | Other user |
| --- | --- | --- | --- |
| Create task | Allow | Allow per policy | Deny |
| Read own created task | Allow | Allow | Per policy |
| Read someone else's task | Allow | Deny | Deny |
| Cancel own task | Allow | Allow | Deny |
| Cancel someone else's task | Allow | Deny | Deny |
| Execute production action | Allow if policy permits | Per action policy | Deny if lacking permission |
| Read parameters/steps tagged `secret` | Per policy | Deny if not granted | Per policy |

This matrix is an example for testing, not Backstage's default permissions.

### 10.2. Layer-by-Layer Verification

1. Confirm `permission.enabled: true`.
2. Confirm permission backend and custom policy module are registered.
3. Check whether the default allow-all policy is still enabled.
4. Check that authentication and identity resolver return accurate `userEntityRef`/Group memberships.
5. Verify permission names match the package version.
6. Verify the policy has branches for the permissions needing protection.
7. Verify conditional decisions use the right resource rules.
8. Verify backend plugins actually request and enforce permissions.
9. Verify the frontend reflects decisions so users understand why actions are hidden or denied.

### 10.3. Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Everyone can run templates | Allow-all policy is still active or `taskCreatePermission` is not enforced | Check permission backend and policy module |
| Users cannot read their own tasks | `userEntityRef` differs from `createdBy` or resolver is inconsistent | Check identity and task metadata |
| Developers can view tasks but cannot cancel them | `taskReadPermission` is allowed, `taskCancelPermission` is denied | Design the two permissions separately per requirements |
| Sensitive actions still run | `actionExecutePermission` is not checked or action plugin is unintegrated | Check action permissions and backend enforcement |
| `secret` tag has no effect | Policy does not handle template parameter/step read permissions | Check tag, permission names, and conditions |
| Policy returns conditional but task list still leaks | Plugin does not filter resources by conditions or version mismatch | Check plugin version and rule registration |
| Permission TypeScript fails to compile | `/alpha` API exports changed across versions | Check package versions and changelog |
| Task retry is denied | Missing `taskCreatePermission` or `taskReadPermission` | Check retry permissions per current version |
| UI hides button yet API allows | Frontend-only check; backend does not enforce | Add backend permission checks |

### 10.4. Version Note

Some Scaffolder permissions and conditional decision factories are exported from `/alpha` paths. These APIs are subject to change. In Backstage v1.41.0, `scaffolder.task.read` and `scaffolder.task.cancel` transitioned to resource permissions in the `/alpha` API; task retry permission requirements also changed. Always verify your workspace's changelog and package versions before copying code into production.

## 11. Hands-On Exercise: Protecting a Production Deployment Template

### Context

The platform team provides a service-creation template and a production-deployment template. Developers can create tasks and read their own tasks. Only platform administrators can read/cancel all tasks and execute the production deployment action.

### Implementation Steps

1. Enable `permission.enabled: true`.
2. Register the permission backend and custom permission policy module.
3. Confirm the identity resolver provides User entity references and Group memberships.
4. Declare policies for `taskCreatePermission`, `taskReadPermission`, and `taskCancelPermission`.
5. Use `isTaskOwner` to restrict reading/canceling tasks by creator.
6. Attach the `production` tag to the production configuration parameter group and production deployment step.
7. Configure `templateParameterReadPermission` and `templateStepReadPermission` so only platform administrators can read tagged content.
8. Configure `actionExecutePermission` so only platform administrators can execute the production deployment action.
9. Restrict template sources to reviewed repositories and inspect actions with side effects.
10. Test running the template as admin, developer, and unauthorized user.
11. Check task list, task detail, logs, and cancel operations with each persona.
12. Call backend APIs directly in the test environment to confirm enforcement does not depend on hiding UI buttons.
13. Verify logs contain no secrets and record allow/deny results.

### Completion Criteria

- Permission Framework is enabled and the custom policy is registered.
- Developers can create tasks only within allowed scope.
- Developers can read/cancel only tasks they created.
- Platform administrators have task support permissions per policy.
- Production deployment actions are restricted by action permissions.
- Sensitive parameters/steps are tagged and protected by policy.
- Backend rejects unauthorized requests even when called directly.
- No real secrets exist in templates, inputs, or logs.
- Permissions are tested separately without merging create/read/cancel into one right.

### Self-Check Questions

1. How do permission policy and backend enforcement differ?
2. Why should `taskCreatePermission`, `taskReadPermission`, and `taskCancelPermission` be handled separately?
3. What information does `isTaskOwner` rely on to determine task read access?
4. Which step in a template does `actionExecutePermission` control?
5. What effect do `backstage:permissions` tags have on parameters and steps?
6. Why does attaching a `secret` tag not replace a secret manager?
7. Why is hiding buttons on the frontend insufficient to protect actions?
8. Why check versions when using permission exports from `/alpha`?

## 12. Principles for Controlling Templates, Actions, and Tasks

- Enable the Permission Framework and replace the allow-all policy with a policy having explicit rules.
- Separate permissions to create tasks, read tasks/logs, and cancel tasks.
- Use resource conditions to restrict tasks by creator or resource attributes.
- Use `actionExecutePermission` to control individual actions and impactful inputs.
- Use permission tags for parameters/steps needing read restrictions.
- Restrict template sources and review templates/actions before ingesting into the Catalog.
- Enforce permissions on the backend; use the frontend to improve UX.
- Never store secrets in templates or task logs.
- Test allow/deny across multiple personas and by calling the backend directly.
- Check changelogs when using `/alpha` permission APIs.

## References

- [Backstage — Permission Framework Overview](https://backstage.io/docs/permissions/overview/): permission, policy, and enforcement architecture.
- [Backstage — Permission Concepts](https://backstage.io/docs/permissions/concepts/): permissions, resources, rules, and conditional decisions.
- [Backstage — Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/): enabling the framework and registering policies.
- [Backstage — Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/): policies, ownership claims, and conditional decisions.
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/): controlling templates, actions, and tasks.
- [Backstage — v1.41.0 Changelog](https://backstage.io/docs/releases/v1.41.0-changelog/): changes to task read/cancel permissions and retry.
