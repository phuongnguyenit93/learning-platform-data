# Isolating Scaffolder Privileges for Repository and Resource Creation

## 1. Lesson Objectives

Backstage Software Templates let developers create repositories, register Components in the Software Catalog, initialize pipelines, and deploy infrastructure through a self-service workflow. Scaffolder executes actions on the backend, where credentials for GitHub, GitLab, cloud providers, or Kubernetes may be configured. As a result, a user with only Developer Portal UI access could trigger high-impact operations if Scaffolder policies and credentials are granted too broadly.

Protecting Scaffolder requires multiple independent layers of control:

- Who is permitted to create Scaffolder tasks.
- Who is permitted to view task parameters, steps, and logs.
- Who is permitted to execute each specific action.
- Which inputs and targets an action is permitted to run with.
- Which operations SCM/cloud/Kubernetes credentials are capable of performing.
- Who is permitted to ingest Templates into the Catalog and modify Template contents.
- Who can view, cancel, or retry tasks.
- Resource creation, modification, and deletion operations are audited and traceable.

This lesson belongs to the **Security** chapter of the **DEVOPS_BACKSTAGE** module. The module builds a developer portal with the Software Catalog, ownership metadata, Software Templates, and TechDocs; templates help create new services and integrate DevOps tools through self-service workflows. After this lesson, you will be able to:

- Describe Scaffolder trust boundaries and the risks when actions use highly privileged credentials.
- Enable and configure the Permission Framework for Scaffolder.
- Distinguish task permissions, action execution permissions, and template parameter/step read permissions.
- Restrict users from creating, viewing, canceling, and retrying tasks.
- Restrict `publish:github` or resource-provisioning actions by user, group, and input.
- Use `RepoUrlPicker` with `allowedHosts`, `allowedOwners`, and `allowedRepos`.
- Use the template runner's OAuth token instead of shared integration tokens when appropriate.
- Restrict Template sources ingested into the Catalog.
- Build custom actions enforcing allow-lists for projects, namespaces, and environments.
- Apply least privilege to GitHub Apps, cloud roles, and Kubernetes service accounts.
- Test policies, tasks, actions, and permissions on target systems.
- Monitor audit events, task logs, and resource creation/deletion operations.

## 2. Scaffolder Risk Model

### 2.1. Why Does Scaffolder Need Isolated Privileges?

Scaffolder executes templates on the backend. A template typically consists of steps to fetch a skeleton, render files, create a repository, configure branch protection, create a pipeline, register an entity, or deploy resources. These actions may use credentials configured by operators on the backend.

For example, `publish:github` may use a GitHub App or integration token granted access across an entire organization. If every developer can run every template with that credential, they could create repositories in places their personal account is not permitted to, or trigger operations outside their scope of work.

Common risk scenarios:

- An ordinary user runs a template creating a repository in a production organization.
- A template permits entering arbitrary project IDs or Kubernetes namespaces.
- A step includes a repository-deletion or cloud-resource-deletion action without a restrictive policy.
- A template pulls high-privilege credentials from a global integration configuration.
- A user injects arbitrary Template YAML into the Catalog and causes the backend to execute actions they control.
- Task logs or outputs contain tokens, secrets, or deployment details.
- Users view or cancel other users' tasks.
- A template re-runs resource-creation steps after a retry, causing duplicates or extra resources.

### 2.2. Control Layers

| Layer | Question to answer | Mechanism |
| --- | --- | --- |
| Template source | Who is allowed to define code running on the backend? | Catalog locations, ingestion rules, reviews, and ownership |
| Task creation | Who is allowed to start a template? | `taskCreatePermission` |
| Reading parameters/steps | Who is allowed to view sensitive contents or steps? | `templateParameterReadPermission`, `templateStepReadPermission`, and tags |
| Action execution | Who is allowed to run which action? | `actionExecutePermission` and action conditions |
| Input/target | Which repo/project/namespace may the action affect? | Action conditions and server-side allow-lists |
| Credential | What permissions does the action hold on the target system? | User OAuth, GitHub App, cloud IAM, Kubernetes RBAC |
| Task lifecycle | Who can read, cancel, or retry tasks? | Task read/cancel/create permissions |
| Audit | Who created, canceled, retried, or executed tasks? | Scaffolder audit events and logs/traces |

No single layer replaces the others. For example, a policy allowing `publish:github` does not mean GitHub will allow creating the repository; the token sent to GitHub must still carry appropriate permissions. Conversely, a GitHub App with repository creation rights does not mean every Backstage user should be allowed to use it.

The control flow proceeds from user identity to action, and only then to credentials and the target system:

```mermaid
flowchart TD
    U[Backstage User] --> T[taskCreatePermission]
    T --> S[Template from trusted source]
    S --> A[actionExecutePermission]
    A --> I[Input and target allow-list checks]
    I --> C[User OAuth or least-privilege service credential]
    C --> X[GitHub, Cloud, or Kubernetes]
    X --> L[Audit events and logs]
```

### 2.3. Trust Boundaries

Backstage views authenticated internal users as people permitted to interact with granted data and features, but does not assume by default that they will always protect data confidentiality and integrity. Operators are responsible for protecting configuration and secrets; template authors are actors capable of introducing code and actions that run on the backend.

Therefore:

- Template sources must be managed like code capable of triggering backend operations.
- Templates require review before ingestion into the Catalog.
- Third-party plugins/actions must be audited like dependencies running in the backend.
- Credentials used by Scaffolder must have tightly scoped permissions.
- Never let user input arbitrarily control URLs, accounts, projects, namespaces, or deletion operations.
- Sensitive operations must be verified on both the backend and the target system.

## 3. Enabling the Permission Framework

### 3.1. Verify the Backend Has the Permission Plugin and a Policy

The Permission Framework receives authorization requests from plugins, forwards them to the organization's policy, and returns an `ALLOW`, `DENY`, or `CONDITIONAL` decision. Plugins are responsible for enforcing that decision.

In the New Backend System, the backend requires the permission plugin and a permission policy module. Example initialization:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-permission-backend'));
backend.add(
  import('@internal/backstage-plugin-permission-backend-module-custom'),
);

backend.add(import('@backstage/plugin-scaffolder-backend'));

backend.start();
```

The permission policy module package name is an example of an internal package scaffolded in the project. Use the actual package created by your workspace and confirm it is added to the backend instance.

Backstage may ship with an allow-all policy in some starter configurations. When applying a custom policy, remove the allow-all module so the custom policy actually takes effect.

### 3.2. Enable Permissions in Configuration

In `app-config.yaml`:

```yaml
permission:
  enabled: true
```

Once enabled, verify that plugin requests actually route through the Permission Framework. Do not check only whether the frontend hides a button; try calling the corresponding API directly with an unauthorized user.

### 3.3. Identity Resolvers and Group Membership

Policies may rely on user entity references or a user's ownership groups. For group-based policies to work properly, the sign-in resolver must map the identity to a User entity in the Catalog and supply required membership claims.

Example groups used in this lesson:

- `group:default/platform-engineering`: group permitted to create tasks for platform templates.
- `group:default/repository-creators`: group permitted to create repositories in the sandbox organization.
- `group:default/platform-operators`: group permitted to perform high-impact operational tasks.

Group names are examples only. Use your organization's actual entity refs and ensure User/Group data is ingested from a trusted source.

### 3.4. Do Not Let the Policy Accidentally Allow Everything

A policy with dedicated branches for Scaffolder still needs explicit decisions for all other permissions. If the policy returns `ALLOW` for unmatched requests, newly added permissions in the future could automatically be permitted.

You can use an existing policy as a baseline, but review fallback branches and unhandled permissions. For systems requiring deny-by-default, return `DENY` for undeclared permissions and explicitly add required permissions for Catalog, TechDocs, Search, Auth, and other plugins. Never copy a short Scaffolder policy snippet as the global Backstage policy without assessing the impact.

## 4. Distinguishing Scaffolder Permissions

### 4.1. Task Create

`taskCreatePermission` controls creating Scaffolder tasks. It is the first checkpoint when a user clicks Create or calls the task creation endpoint directly.

Task creation permission does not decide which actions inside the task may run. A user allowed to create a task can still be denied a specific action by `actionExecutePermission`.

### 4.2. Task Read and Task Cancel

`taskReadPermission` controls reading tasks and related data such as events/logs. `taskCancelPermission` controls canceling running tasks.

Users may be permitted to read tasks they created, while operators can read all tasks. Reading and canceling are two distinct permissions. Never grant cancel permission merely because a user is allowed to view logs.

In current Scaffolder versions, task read/cancel are modeled as resource permissions with the `isTaskOwner` rule. Exports and permission types may change across plugin versions; check the API of the installed Backstage version.

### 4.3. Task Retry

Retrying can re-execute steps and produce new side effects. In newer Scaffolder versions, retry requires `taskReadPermission` and `taskCreatePermission`; older versions used task cancel in the retry flow. When upgrading, check release notes and policies for that exact version.

Never grant retry solely based on task view permission. For resource-creating actions, require idempotency or check whether the resource already exists before re-executing.

### 4.4. Template Parameter and Step Read

`templateParameterReadPermission` and `templateStepReadPermission` control whether users can view tagged parameters/steps. Templates can attach tags to a parameter or step:

```yaml
parameters:
  - title: Basic information
    properties:
      name:
        title: Service name
        type: string

  - title: Operator-only information
    backstage:permissions:
      tags:
        - restricted
    properties:
      productionChangeReason:
        title: Production change reason
        type: string

steps:
  - id: deployProduction
    name: Deploy to production
    action: deploy:production
    backstage:permissions:
      tags:
        - restricted
    input:
      serviceName: payments-api
```

Policies use `scaffolderTemplateConditions.hasTag` to decide who can read sections tagged `restricted`. These read permissions protect visibility of template details. They do not replace action execution permissions. To prevent a user from running `deploy:production`, restrict the action with `actionExecutePermission`.

### 4.5. Action Execute

`actionExecutePermission` controls executing actions. This is a critical layer when templates contain actions that create repositories, delete repositories, provision cloud resources, or deploy workloads.

Conditions can check:

- Action ID, such as `publish:github` or `github:repo:delete`.
- Properties in the action's input, such as `repoUrl`, `owner`, `projectId`, `namespace`, or `environment`.
- Combinations of conditions using `allOf`, `anyOf`, and `not`.

Action permissions are evaluated on the backend. Users cannot bypass the policy by tampering with the frontend form or sending crafted API requests.

### 4.6. Inline Template Dry Run

`templateDryRunPermission` controls who can submit inline template dry runs. Direct dry-run requests also require `taskCreatePermission`, and actions executed during dry runs still require `actionExecutePermission`.

Dry runs are not a separate trust zone bypassing action permissions. Actions capable of producing side effects must support dry-run safely or skip real operations when running in dry-run mode.

## 5. Restricting Who Can Create, Read, and Cancel Tasks

### 5.1. Restrict Task Creation to Platform Engineering

Example policy fragment using `UserInfoService` to retrieve the user's `ownershipEntityRefs`:

```ts
import { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';
import {
  PermissionPolicy,
  PolicyDecision,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';
import { taskCreatePermission } from '@backstage/plugin-scaffolder-common/alpha';

export class ScaffolderPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isPermission(request.permission, taskCreatePermission)) {
      const ownershipRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
        : [];

      return {
        result: ownershipRefs.includes('group:default/platform-engineering')
          ? AuthorizeResult.ALLOW
          : AuthorizeResult.DENY,
      };
    }

    // Delegate other permissions to the organization's main policy.
    return { result: AuthorizeResult.DENY };
  }
}
```

This is a policy fragment illustrating the `taskCreatePermission` branch. When integrating into a real policy, include other permissions the organization needs, such as Catalog reads, task read/cancel, TechDocs, and internal plugin permissions. Never use this `DENY` fallback as the full policy without adding valid permissions.

### 5.2. Allow Reading Only Tasks Created by Oneself

`taskReadPermission` is a resource permission. The `isTaskOwner` rule lets the Scaffolder backend filter tasks by `createdBy`:

```ts
import {
  createScaffolderTaskConditionalDecision,
  scaffolderTaskConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';
import {
  taskReadPermission,
} from '@backstage/plugin-scaffolder-common/alpha';

if (isPermission(request.permission, taskReadPermission)) {
  return createScaffolderTaskConditionalDecision(
    request.permission,
    scaffolderTaskConditions.isTaskOwner({
      createdBy: user?.info.userEntityRef
        ? [user.info.userEntityRef]
        : [],
    }),
  );
}
```

Operators may receive `ALLOW` prior to this conditional branch to read all tasks. When a policy returns a conditional decision, the Scaffolder plugin evaluates the condition per task rather than the policy loading every task into memory to filter them.

### 5.3. Allow Canceling Only One's Own Tasks

Task cancellation also needs its own owner rule:

```ts
import {
  createScaffolderTaskConditionalDecision,
  scaffolderTaskConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';
import {
  taskCancelPermission,
} from '@backstage/plugin-scaffolder-common/alpha';

if (isPermission(request.permission, taskCancelPermission)) {
  return createScaffolderTaskConditionalDecision(
    request.permission,
    scaffolderTaskConditions.isTaskOwner({
      createdBy: user?.info.userEntityRef
        ? [user.info.userEntityRef]
        : [],
    }),
  );
}
```

An operator branch allowing cancellation of any user's tasks can be added. Audit cancellations because a task may be in the middle of creating a repository or deploying resources. Canceling a task does not automatically undo side effects already completed in previous steps.

## 6. Restricting Repository and Resource Creation Actions

### 6.1. Blocking Actions by ID

For instance, users outside the `repository-creators` group cannot execute `publish:github`:

```ts
import { actionExecutePermission } from '@backstage/plugin-scaffolder-common/alpha';
import {
  createScaffolderActionConditionalDecision,
  scaffolderActionConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';

if (isPermission(request.permission, actionExecutePermission)) {
  const ownershipRefs = user
    ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
    : [];

  const canCreateRepository = ownershipRefs.includes(
    'group:default/repository-creators',
  );

  if (!canCreateRepository) {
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

This condition permits other actions per existing policy while excluding `publish:github` for users outside the group. If the organization has multiple resource-creation/deletion actions, add every risky action ID to the policy.

Built-in module action IDs may include `publish:github`, `publish:gitlab`, `publish:bitbucket`, repository management actions, or organization-written actions. Inspect the list of registered actions on `/create/actions` and audit each one before granting permissions.

### 6.2. Restricting Actions by Input

Permit repository creation only at a specific target. Example policy allowing `publish:github` when `repoUrl` equals an approved sandbox address:

```ts
const allowedPublishCondition = {
  not: {
    allOf: [
      scaffolderActionConditions.hasActionId({
        actionId: 'publish:github',
      }),
      {
        not: scaffolderActionConditions.hasProperty({
          key: 'repoUrl',
          value: 'github.com?owner=platform-sandbox&repo=payments-api',
        }),
      },
    ],
  },
};

return createScaffolderActionConditionalDecision(
  request.permission,
  allowedPublishCondition,
);
```

This condition allows non-`publish:github` actions; `publish:github` is permitted only when `repoUrl` matches the specific value. This is an exact-match example for a single repository. If multiple repositories must be permitted, combine exact conditions with `anyOf` or build a custom rule matching the action's input schema.

Do not assume an owner prefix string is safe if the policy compares exact values. If the requirement is to allow all repositories within an organization, build a rule that parses and normalizes `repoUrl` host/owner/repo structure, or use a custom action with a server-side allow-list.

### 6.3. Restricting Deletion or Modification Actions

Creation and deletion actions must be classified separately. Example:

| Action | Risk | Recommended control |
| --- | --- | --- |
| `publish:github` | Create repository | Permitted group only and target owner allow-list |
| `github:repo:delete` | Delete repository | Operator or separate approval; owner/repo restriction |
| `publish:gitlab` | Create project | Group/project namespace restriction |
| `deploy:development` | Create dev deployment | Allow developer group, dev namespace |
| `deploy:production` | Modify production | Release/operator group, change/approval checks |
| `cloud:createResource` | Provision cloud resource | Project/account allow-list and scoped IAM role |
| `cloud:deleteResource` | Delete cloud resource | Deny by default or require break-glass process |

Never use a generic action such as `resource:manage` for create, update, and delete when each operation carries different risk. Splitting action IDs by specific capability makes policies easier to verify and audit.

### 6.4. Server-Side Allow-Lists in Custom Actions

Permission policies control who can invoke an action. Custom actions must still validate inputs before calling provider APIs:

- Parse and normalize host, owner, repository, or resource ID.
- Verify targets belong to a backend-configured allow-list.
- Never trust `environment`, `project`, `account`, `subscription`, or `namespace` values sent from forms.
- Reject wildcards or URLs outside permitted hosts.
- Prevent inputs from selecting arbitrary internal endpoints.
- Distinguish create/update/delete operations.
- Use idempotency keys or check state prior to retries.

For example, a Kubernetes deploy action accepts only `dev-*` namespaces for developers. Even if a user alters the request to target a production namespace, the action must reject it on the backend before calling the Kubernetes API.

## 7. Restricting Repository Permissions in Templates

### 7.1. `RepoUrlPicker` Restricts Frontend Selections

Templates can use `RepoUrlPicker` to help users choose accepted hosts, owners, and repositories:

```yaml
parameters:
  - title: Select repository
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Repository location
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
          allowedOwners:
            - platform-sandbox
          allowedRepos:
            - payments-api
```

`allowedHosts`, `allowedOwners`, and `allowedRepos` constrain form choices and reduce input errors. They are field picker settings; never use them as a substitute for backend permission policies or GitHub permissions.

### 7.2. Requesting User OAuth Tokens When Publishing

One way to reduce Scaffolder privileges is using the template runner's OAuth token rather than a high-privilege shared integration token. `RepoUrlPicker` can request user credentials and inject the token into template secrets:

```yaml
parameters:
  - title: Select repository
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Repository location
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
          allowedOwners:
            - platform-sandbox
          requestUserCredentials:
            secretsKey: USER_OAUTH_TOKEN
            additionalScopes:
              github:
                - workflow

steps:
  - id: publish
    name: Create repository
    action: publish:github
    input:
      repoUrl: github.com?owner=platform-sandbox&repo=payments-api
      description: Repository created from Developer Portal
      token: ${{ secrets.USER_OAUTH_TOKEN }}
```

This requires configuring the corresponding auth provider and `ScmAuthApi`. The token is stored in template secrets under `secretsKey` and passed to the action via the `token` input.

The benefit is that GitHub enforces the signed-in user's own permissions. If the user lacks repository creation rights in the target organization, GitHub rejects the action. Request minimal additional scopes; for example, `workflow` is needed only when the template actually creates or updates workflows.

### 7.3. When to Use Integration Credentials

Sometimes templates must create repositories automatically for users without direct access, or an organization wants repositories owned by a GitHub App. In those cases, backend integration credentials can be used, provided you:

- Use a dedicated GitHub App or credential with least privilege.
- Grant permissions strictly to required organizations/repositories.
- Never use a personal admin token as a shared credential.
- Constrain actions via policies and target allow-lists.
- Monitor GitHub App and Backstage audit logs.
- Separate sandbox and production credentials.
- Rotate secrets and review permissions periodically.

A credential with organization-wide repository creation rights turns Scaffolder into a service capable of creating repositories anywhere in the organization. Scope integrations to actual template needs.

### 7.4. Never Pass Credentials via Regular Parameters

Do not ask users to type tokens into text form fields. Use template secrets or an appropriate credential provider mechanism. Never write tokens into rendered files, step outputs, task logs, or Catalog entity annotations.

## 8. Restricting Template Sources Ingested into the Catalog

### 8.1. Templates Are Code Executed on the Backend

Template YAML contains a list of actions and inputs executed by the backend. Anyone with permission to modify a Template can alter what Scaffolder executes. Therefore, permissions to add/edit Templates must be governed like pipeline code changes.

Template sources should be controlled:

- Template repositories owned by Platform Engineering.
- Protected branches requiring code review.
- `CODEOWNERS` or approval workflows for Template changes.
- Static Catalog locations or providers reading only trusted sources.
- Prevent users from arbitrarily registering Templates from personal repositories.
- Never allow public sources or unreviewed branches to supply production actions.

### 8.2. Restricting Catalog Entity Kinds

By default, the Catalog permits only certain kinds such as `Component`, `API`, and `Location`. Adding `Template` to the global allowlist makes every location eligible to ingest Templates under those rules. Keep `Template` restricted strictly to trusted locations.

Example configuration permitting Templates only from a managed URL:

```yaml
catalog:
  rules:
    - allow:
        - Component
        - API
        - Location

  locations:
    - type: url
      target: https://github.com/acme/platform-templates/blob/main/templates/service/template.yaml
      rules:
        - allow:
            - Template
```

When `catalog.rules` is declared, it replaces the default rules; retain all kinds needed by the system. The location rule in the example grants `Template` ingestion permission only to that specified source. Also audit discovery providers and API-created locations to ensure no untrusted ingestion path exists.

### 8.3. Restricting Changes to Catalog Locations

If an organization relies solely on statically configured Catalog sources or trusted providers, consider `catalog.readonly: true` to disable location registration and deletion APIs. This setting can affect plugins that register entities/locations via the Catalog API; test import and registration flows before enabling it.

Never allow arbitrary registration of `User` or `Group` entities if the Catalog serves as the organizational data source. Template sources and User/Group sources should be governed independently.

## 9. Building Policies for Scaffolder Actions and Tasks

### 9.1. Example Group-Based Action Policy

The following example restricts `publish:github` to the `repository-creators` group and validates `repoUrl`. This is the Scaffolder branch within an existing policy:

```ts
import { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';
import {
  PermissionPolicy,
  PolicyDecision,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';
import { actionExecutePermission } from '@backstage/plugin-scaffolder-common/alpha';
import {
  createScaffolderActionConditionalDecision,
  scaffolderActionConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';

export class ScaffolderActionPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isPermission(request.permission, actionExecutePermission)) {
      const ownershipRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
        : [];

      const canCreateRepository = ownershipRefs.includes(
        'group:default/repository-creators',
      );

      if (!canCreateRepository) {
        return createScaffolderActionConditionalDecision(
          request.permission,
          {
            not: scaffolderActionConditions.hasActionId({
              actionId: 'publish:github',
            }),
          },
        );
      }

      return createScaffolderActionConditionalDecision(
        request.permission,
        {
          not: {
            allOf: [
              scaffolderActionConditions.hasActionId({
                actionId: 'publish:github',
              }),
              {
                not: scaffolderActionConditions.hasProperty({
                  key: 'repoUrl',
                  value: 'github.com?owner=platform-sandbox&repo=payments-api',
                }),
              },
            ],
          },
        },
      );
    }

    // Other permissions are handled by the organization's main policy.
    return { result: AuthorizeResult.DENY };
  }
}
```

This policy focuses on action execution. In a real project, integrate this branch into the main policy and keep explicit decisions for `taskCreatePermission`, `taskReadPermission`, `taskCancelPermission`, other plugins, and all enabled permissions. The `DENY` fallback in this example does not replace a complete configured main policy.

### 9.2. Action Conditions Can Inspect Inputs

`scaffolderActionConditions` can combine `hasActionId` with `hasProperty`. For example, a user may publish only a specific repository. For multiple allowed targets, exact conditions can be combined using `anyOf`.

Do not assume an owner prefix string is safe if the policy compares exact values. If the requirement is to allow all repositories belonging to an organization, build a rule that checks `repoUrl` structure after parsing and normalizing host/owner/repo, or use a custom action with a server-side allow-list.

### 9.3. Policy for Task Read/Cancel

Example allowing users to read and cancel only tasks they created:

```ts
import {
  taskReadPermission,
  taskCancelPermission,
} from '@backstage/plugin-scaffolder-common/alpha';
import {
  createScaffolderTaskConditionalDecision,
  scaffolderTaskConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';

if (
  isPermission(request.permission, taskReadPermission) ||
  isPermission(request.permission, taskCancelPermission)
) {
  return createScaffolderTaskConditionalDecision(
    request.permission,
    scaffolderTaskConditions.isTaskOwner({
      createdBy: user?.info.userEntityRef
        ? [user.info.userEntityRef]
        : [],
    }),
  );
}
```

Operators can be handled with a dedicated `ALLOW` branch before the owner condition. Never merge task read and cancel into a single custom permission; use Scaffolder-provided permissions so the plugin enforces them on the right endpoints.

### 9.4. Policy for Template Parameter/Step Tags

Example hiding parameters and steps tagged `restricted` from users outside the operator group:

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
  const ownershipRefs = user
    ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
    : [];

  const isOperator = ownershipRefs.includes(
    'group:default/platform-operators',
  );

  if (!isOperator) {
    return createScaffolderTemplateConditionalDecision(
      request.permission,
      {
        not: scaffolderTemplateConditions.hasTag({
          tag: 'restricted',
        }),
      },
    );
  }
}
```

This snippet restricts reading tagged content. Separate action permissions are still needed to prevent step execution, and backend actions must verify permissions on target systems.

## 10. Protecting Cloud, Kubernetes, and Other Resources

### 10.1. Cloud Resources

If templates provision cloud resources, never use credentials with Owner/Administrator rights across an entire subscription or organization. Create dedicated roles/service accounts for Scaffolder per environment:

- Development: create resources only in the development project/account.
- Staging: deploy only into the staging project/account.
- Production: separate action, separate role, separate policy, and approval per release process.
- Delete: separate action with even narrower permissions, auditing, and confirmation mechanisms.

Never let users enter arbitrary `subscriptionId`, `projectId`, `accountId`, `region`, or `endpoint` values. Backend actions must check allow-lists, and credentials must be constrained in cloud IAM.

### 10.2. Kubernetes

For Kubernetes deploy actions:

- Use a dedicated service account for Scaffolder.
- RBAC restricts namespaces and required verbs.
- Never grant `cluster-admin` simply to deploy ordinary workloads.
- Separate development and production deploy actions.
- Validate namespace, resource kind, name, and manifest on the backend.
- Restrict image registries and manifest sources.
- Never let templates arbitrarily create `ClusterRole`, `RoleBinding`, or privileged `Secret` objects.
- Monitor Kubernetes API server audit logs.

A policy allowing `deploy:kubernetes` does not restrict namespaces. The action must validate namespaces on the backend, and Kubernetes RBAC must reject operations outside the service account's scope.

### 10.3. Internal Resources

If a custom action provisions resources in internal systems, define a clear contract:

- Whether the resource owner is a user, group, or service.
- Whether the template runner has permission to create that resource.
- Which project/environment the resource is created in.
- Whether approval or a change ticket is required.
- How to roll back or clean up when a task fails.
- How to handle retries to avoid duplicate resources.
- Who is allowed to delete or update the resource afterward.

## 11. Managing Secrets, Logs, and Task Outputs

### 11.1. Keep Secrets in Template Secrets

Tokens obtained from `RepoUrlPicker` or credential providers should be passed via `secrets.NAME`. Never place secrets in ordinary parameters, template outputs, or source files.

### 11.2. Never Write Tokens to Logs

Custom actions must not log entire inputs when inputs contain tokens. Avoid serializing the whole `ctx.input` object into logs. Log only sanitized fields such as action ID, target host, owner, repo name, and request ID.

### 11.3. Never Export Secrets to the Catalog

Never write tokens, private keys, cloud credentials, connection strings, or login details into `catalog-info.yaml`, entity annotations, or metadata. Catalog metadata is commonly visible widely across the portal and can be indexed by Search.

### 11.4. Restrict Task Logs

Task logs can contain outputs from actions, shell commands, or external systems. Restrict task read permissions to owners, operators, or support teams. Never treat task logs as secret storage or as the sole audit record of production operations.

## 12. Auditing and Monitoring

### 12.1. Scaffolder Audit Events

The Scaffolder backend emits audit events for operations:

| Group | Event/actionType | Meaning |
| --- | --- | --- |
| Template | `template-parameter-schema` | Read parameter schema |
| Action | `action-fetch` | List installed actions |
| Task | `create` | Create task |
| Task | `list`, `get` | Read task list or details |
| Task | `cancel` | Cancel task |
| Task | `retry` | Retry task |
| Task | `stream`, `events` | Read task logs/events |
| Task | `dry-run` | Run template dry run |
| Task | `execute` | Start/complete real task execution |

Use audit events to answer: who created the task, which task ran which action, whether the task was canceled or retried, and when it ran. Correlate with GitHub/cloud/Kubernetes audit logs to identify actual resources created or modified.

### 12.2. Logs and Metrics to Monitor

Monitor:

- Task success/failure rates by template.
- Actions denied by permission policy.
- Active task counts and run durations.
- Retry/cancel counts.
- Counts of repository or resource creation actions.
- Target owners/projects/namespaces used.
- Credential provider or integration denials.
- Tasks running production actions outside normal windows or workflows.

Never write access tokens or secret contents into metric labels, log fields, or audit metadata.

## 13. Testing Policies and Actions

### 13.1. Test Matrix

| User | Task create | `publish:github` | Task read | Task cancel |
| --- | --- | --- | --- | --- |
| Regular developer | Per organization policy | Deny or sandbox only | Own tasks | Own tasks |
| Repository creator | Allow | Allow approved sandbox target | Own tasks | Own tasks |
| Platform operator | Allow | Per operator policy | All tasks if granted | Per operator policy |
| Unauthenticated user | Deny | Deny | Deny | Deny |

Test both frontend requests and direct backend API calls. Test a user with valid group membership and a user without membership; also test cases where the user entity is missing or ownership claims are empty.

### 13.2. Testing Action Conditions

For action permissions, verify:

- Disallowed action IDs are rejected.
- Permitted action IDs execute properly.
- `repoUrl` matching the allow-list is accepted.
- `repoUrl` with wrong owner or host is rejected.
- Input `projectId`, `namespace`, or `environment` outside the allow-list is rejected.
- Tampering with inputs via direct requests cannot bypass policy.
- Delete actions remain denied even when create actions are allowed.

### 13.3. Testing Target System Credentials

Do not rely solely on mocked policies. Use test credentials or sandbox organizations/projects:

- A GitHub token lacking repo creation rights must be rejected by GitHub.
- User OAuth tokens create repos only within the user's own permissions.
- A GitHub App lacking delete permission cannot delete repositories.
- A Kubernetes service account lacking permissions in production namespaces receives Forbidden.
- A cloud role lacking permissions in another project is denied by IAM.

### 13.4. Testing Tasks and Dry Runs

Verify:

- Users disallowed from creating tasks are rejected at the task create endpoint.
- Users disallowed from inline dry runs are rejected by `templateDryRunPermission`.
- Dry runs do not bypass `actionExecutePermission`.
- Users cannot read others' tasks.
- Users cannot cancel others' tasks.
- Retries enforce permissions per the deployed Scaffolder version.
- Task logs do not leak tokens or secrets.

## 14. Hands-On Exercise: Restricting Repository Creation to Platform Sandbox

### Context

The Platform Engineering team provides a template for creating new services. Developers enter the service name and owner, after which Scaffolder creates a GitHub repository, registers the entity in the Catalog, and creates a pipeline. Currently, the GitHub App holds permissions across multiple organizations, including production.

The goal is to let the `repository-creators` group create repositories in `platform-sandbox`, while other developers can run templates that do not create repositories, and everyone can view/cancel tasks strictly according to their permissions.

### Steps to Execute

1. Verify the Scaffolder backend and permission plugin are installed.
2. Enable `permission.enabled`.
3. Replace the allow-all policy with the organization's custom permission policy.
4. Verify the sign-in resolver maps users into the Catalog with group membership.
5. Create or verify `platform-engineering`, `repository-creators`, and `platform-operators` groups from a trusted organizational source.
6. Restrict Template sources in the Catalog using static locations or reviewed providers.
7. Prevent users from arbitrarily ingesting Templates from personal repositories.
8. Create a service template with `RepoUrlPicker`.
9. Set `allowedHosts: [github.com]` and `allowedOwners: [platform-sandbox]`.
10. Configure `requestUserCredentials` to receive the user's OAuth token if supported by the SCM model.
11. Pass the token through template secrets into `publish:github`.
12. Configure `taskCreatePermission` for the Platform Engineering group.
13. Configure `actionExecutePermission` so only `repository-creators` can run `publish:github`.
14. Restrict `repoUrl` to approved targets using action conditions or custom server-side validation.
15. Configure task read/cancel so users access only their own tasks, with broader operator access as needed.
16. Add the `restricted` tag to parameters/steps requiring restricted visibility.
17. Create policies for `templateParameterReadPermission` and `templateStepReadPermission`.
18. Verify task dry runs still enforce action permissions.
19. Test running the template as a regular user, repository creator, and operator.
20. Test tampering directly with the request body to change owner or repository; confirm backend policy rejects it.
21. Test using a token lacking GitHub permissions to verify SCM rejection.
22. Inspect task logs, audit events, and GitHub audit logs.
23. Test a template containing a delete action; confirm only approved groups can execute it.
24. Write policy unit tests for allow/deny and integration tests against a sandbox repository.
25. Document GitHub App permissions, user OAuth scopes, the permission matrix, and the template review process.

### Completion Criteria

- Permission Framework is enabled and the policy is actively enforced.
- Only designated groups can create sensitive tasks.
- `publish:github` is restricted by group and target.
- `RepoUrlPicker` guides users to valid host/owner/repo selections.
- Backend actions/policies validate inputs independently of the frontend.
- GitHub tokens hold least privilege or are appropriate user OAuth tokens.
- Templates are ingested only from trusted sources.
- Task read/cancel/retry have distinct policies.
- Dry runs do not bypass action authorization.
- Cloud/Kubernetes actions have allow-lists and dedicated IAM/RBAC.
- Secrets do not appear in task logs, outputs, or Catalog metadata.
- Audit events trace tasks and resource operations.
- Unit/integration tests cover both allow and deny cases.
- Review, rollback, and failed-task handling procedures are documented.

### Self-Check Questions

1. Why should signed-in Backstage users not be allowed to run every Scaffolder action by default?
2. How does `taskCreatePermission` differ from `actionExecutePermission`?
3. Why does `templateStepReadPermission` not replace action execution permissions?
4. How can `taskReadPermission` and `taskCancelPermission` have different policies?
5. Why must dry runs still enforce action permissions?
6. Is `RepoUrlPicker.allowedOwners` sufficient to protect repositories?
7. When should user OAuth tokens be preferred over integration credentials?
8. Why do GitHub App tokens need least privilege?
9. How do you restrict which Template sources can be ingested into the Catalog?
10. Why must custom actions validate project/namespace on the backend?
11. Why should resource creation and resource deletion permissions be separated?
12. Which audit events trace task creation, retry, and execution?
13. Why should task logs never contain credentials?
14. How do you test policies against direct request body tampering?

## 15. Principles of Scaffolder Privilege Isolation

- Enable the Permission Framework and replace allow-all policies with controlled policies.
- Explicitly define `taskCreate`, `taskRead`, `taskCancel`, `taskRetry`, and `actionExecute` permissions.
- Use `actionExecutePermission` to restrict actions by ID and input.
- Use parameter/step tags to limit reading sensitive details.
- Never treat UI filters or `RepoUrlPicker` as security boundaries.
- Ingest Templates only from reviewed, trusted sources.
- Use user OAuth tokens when real permissions of the repository creator must apply.
- When using integration credentials, restrict organizations/repositories and scopes.
- Separate create, update, delete, and production deployment actions.
- Validate projects, accounts, namespaces, and environments inside backend actions.
- Use cloud IAM and Kubernetes RBAC to enforce real target privileges.
- Keep secrets in template secrets and secret managers; never log or write them to the Catalog.
- Restrict task logs, task cancellation, and retries by owner/role.
- Record audit events and reconcile them against target system audit logs.
- Test permission policies, action inputs, and target system credentials end-to-end.

## References

- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/): task, action, parameter, and step permissions.
- [Backstage — Threat Model](https://backstage.io/docs/next/overview/threat-model/): risks of highly privileged Scaffolder, Template ingestion, and delegated user credentials.
- [Backstage — Permission Framework Getting Started](https://backstage.io/docs/permissions/getting-started/): enabling permissions and installing custom policies.
- [Backstage — Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/): policies, user ownership refs, and conditional decisions.
- [Backstage — Permission Concepts](https://backstage.io/docs/permissions/concepts/): permissions, policies, resources, rules, and enforcement.
- [Backstage — Writing Templates](https://backstage.io/docs/next/features/software-templates/writing-templates/): `RepoUrlPicker`, allowed hosts/owners, and user OAuth tokens.
- [Backstage — Adding Templates](https://backstage.io/docs/features/software-templates/adding-templates/): adding Templates to the Software Catalog.
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/): Catalog rules, static locations, and readonly mode.
- [Backstage — Builtin Scaffolder Actions](https://backstage.io/docs/features/software-templates/builtin-actions/): action modules and publish actions.
- [Backstage — Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/): task, action, and execution audit events.
- [Backstage — Software Templates API](https://backstage.io/docs/features/software-templates/api/scaffolder/): task API and Bearer authentication.
