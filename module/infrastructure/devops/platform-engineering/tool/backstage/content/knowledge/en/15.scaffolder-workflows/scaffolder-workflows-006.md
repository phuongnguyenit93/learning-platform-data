# Passing Secrets or Credentials with Least-Privilege Scope

## 1. Why Does Scaffolder Need to Manage Secrets?

Software Templates often perform actions beyond generating files: reading private repositories, publishing source code, creating pull requests, pushing packages, calling cloud APIs, or triggering deployments. These operations require credentials such as OAuth access tokens, API tokens, passwords, or service account credentials.

In the **DEVOPS_BACKSTAGE** module, Software Templates enable developers to self-service create services, websites, libraries, and DevOps workflows following organizational standards. A template may need the running user's permissions to publish their repository, or use backend credentials to perform background platform tasks. If credentials are passed improperly, tokens can leak into the review form, task logs, committed files, or Catalog metadata.

Backstage Scaffolder provides a **secrets context** to deliver sensitive values to actions that require them. For SCM, `RepoUrlPicker` can request OAuth credentials from the user via `ScmAuthApi` and place the token into the `secrets` context. For other API tokens, you can use the `Secret` field or supply secrets when creating tasks via API. The goal is to keep credentials scoped strictly to the necessary flow and enforce the principle of least privilege.

## 2. Distinguishing Three Credential Sources

Before writing a template, determine who owns the token and who is responsible for managing it.

| Credential Type | Identity at Target System | Issuing Source | Appropriate Use Case |
| --- | --- | --- | --- |
| **User delegated credential** | User running the template | OAuth/SCM auth flow via `ScmAuthApi` | Publishing repositories or operations bound to the user's personal permissions |
| **Backend integration credential** | Backstage backend/service account/app | `integrations.*` in `app-config.yaml`, secret manager, or workload identity | Catalog ingestion, background jobs, and portal-owned tasks |
| **User-provided secret** | Depends on the token entered by the user | `ui:field: Secret` or task API `secrets` | Credentials for an external system lacking a delegated auth integration |

Example backend integration credential for GitHub:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

`GITHUB_TOKEN` must be injected from a secret manager or backend environment. This token belongs to the Backstage workload; it does not automatically appear in `${{ secrets.* }}` and does not represent the user running the template.

These three types are not interchangeable:

- A user token represents the template runner's permissions at the Git provider.
- A backend integration credential represents the Backstage workload's permissions, not an individual user's permissions.
- A manually entered secret is sensitive user-supplied data; the template must explicitly define which action consumes it and what permissions are required.

Do not use a shared administrative backend token in place of personal permissions when business rules require the external service to verify the individual user. Conversely, do not force every user to manually paste a token when Backstage can use delegated auth or workload identity appropriately.

## 3. Four Control Layers When Passing Credentials

A secure template requires controlling four layers simultaneously:

1. **Credential source:** who issues the token, whether it represents a user or a service, and its scopes and lifetime.
2. **Template scope:** which hosts, organizations, projects, repositories, and actions are permitted to use the token.
3. **Permissions in Backstage:** who can view the template, read parameters/steps, create tasks, and execute actions.
4. **Secret handling within the task:** the token is passed only to the action needing it and is never written into logs, output files, Catalog metadata, or displayed results.

```mermaid
flowchart TD
    U[Signed-in user] --> P[RepoUrlPicker / Secret field]
    P -->|OAuth token or secret| S[Scaffolder secrets context]
    S -->|Passed only to required input| A[Action handler]
    A -->|Scoped credential| EXT[Target SCM / Cloud / API]
    U --> PERM[Backstage Permission Framework]
    PERM -->|Allow or deny| TASK[Task / Step / Action]
    TASK --> A
    A -->|Never write token to output/log/file| R[Result without secrets]
```

Permissions in Backstage and scopes on the target system are two independent layers. A user permitted to run a template can still be rejected by GitHub if the token lacks scopes; likewise, a GitHub token with write access does not mean the user is allowed to run the template in Backstage.

## 4. Using `RepoUrlPicker` to Request User OAuth Tokens

`RepoUrlPicker` can prompt users to authenticate with the selected SCM provider. The `requestUserCredentials` configuration defines the key storing the token in the template `secrets` context and any additional scopes to request.

GitHub example:

```yaml
parameters:
  - title: Repository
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
          allowedOrganizations:
            - acme
          requestUserCredentials:
            secretsKey: USER_OAUTH_TOKEN
            additionalScopes:
              github:
                - workflow:write
```

When the user chooses a repository, the picker uses `ScmAuthApi` to request credentials from the provider. The token is stored under `USER_OAUTH_TOKEN` in the `secrets` context and can be referenced in the template via `${{ secrets.USER_OAUTH_TOKEN }}`.

`allowedHosts` and `allowedOrganizations` restrict choices in the picker. You can also use `allowedProjects`, `allowedOwners`, and `allowedRepos` when supported by the provider. These are UI selection constraints; backend permissions and the token's actual privileges must still be validated separately.

### Note on Default Scopes of RepoUrlPicker

In the current `RepoUrlPicker` implementation, when `requestUserCredentials` is enabled, the picker calls `ScmAuthApi.getCredentials` with `repoWrite: true` plus any declared `additionalScopes`. Consequently, using the picker for a publish flow may request repository write permissions even if the template only declares a few extra fields. Check your pinned Backstage version and do not treat this flow as a way to obtain a read-only token if security requirements demand narrower scopes.

`additionalScopes` supports providers such as `github`, `gitlab`, `bitbucket`, `azure`, and `gerrit` according to their integrations. Add only genuinely needed scopes; for instance, `workflow` permissions should only be requested if the template creates or modifies CI workflows.

## 5. Passing the Token into the Right Action

After the picker stores the token in the `secrets` context, pass it to the input of the action that needs it. Example with `publish:github`:

```yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      token: ${{ secrets.USER_OAUTH_TOKEN }}
      description: ${{ parameters.description }}
      defaultBranch: main
```

The token is passed only to the publish action. Do not put the token into `fetch:template.values`, because those values can be rendered into workspace files. Do not put the token into `spec.output`, `metadata.annotations`, `catalog-info.yaml`, links, or descriptions.

A complete workflow can use the token in the publish step while the Catalog registration step uses only the output URL:

```yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      token: ${{ secrets.USER_OAUTH_TOKEN }}

  - id: register
    name: Register Component
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
```

`catalog:register` does not need to receive the token again merely because the previous step used it. Pass credentials only to actions whose input contract requires them.

## 6. `ScmAuthApi` and Prerequisites for User Credentials

`ScmAuthApi` is the unified API used by the frontend to request credentials for SCM resources instead of calling provider-specific auth APIs directly. It is used by `RepoUrlPicker`, Catalog Import, and other SCM flows.

For `requestUserCredentials` to work, you must:

- Configure the auth provider for the corresponding SCM, such as GitHub OAuth.
- Register `ScmAuthApi` alongside SCM integrations in the frontend.
- Allow the auth provider's callback/redirect URI to point to the right Backstage instance.
- Ensure the user is signed in and can grant OAuth permissions for the selected host.
- Use the provider key matching `additionalScopes` and the host in `integrations`.

With the **New Frontend System**, the default `ScmAuthApi` supporting GitHub, GitLab, Azure DevOps, Bitbucket Server, and Bitbucket Cloud is registered automatically. With the classic frontend, applications typically register the factory in `packages/app/src/apis.ts`, for example:

```ts
import { ScmAuth } from '@backstage/integration-react';

export const apis = [
  ScmAuth.createDefaultApiFactory(),
  // Other application API factories
];
```

This snippet applies to the classic frontend; do not register a duplicate factory if the New Frontend System already provides the default. If an organization only supports a subset of providers, a custom `ScmAuthApi` can be configured with only the allowed providers.

## 7. Restricting Privileges with `scaffolder.requireScmUserCredentials`

By default, several built-in SCM actions can fall back to backend integration credentials if a template does not pass a user token. If an organization wants SCM operations to execute under the template runner's own permissions, it can enable:

```yaml
scaffolder:
  requireScmUserCredentials: true
```

When enabled, supported built-in mutation actions for GitHub, GitLab, Bitbucket Cloud, Bitbucket Server, and Azure DevOps reject requests lacking a user-provided token. The read actions `fetch:plain`, `fetch:plain:file`, `fetch:template`, and `fetch:template:file` also enforce this requirement for GitHub and GitLab.

Several limitations must be remembered:

- Custom actions are not automatically bound by this flag; custom-written actions must implement their own credential and authorization policies.
- SCM readers that do not accept a user token input are not controlled by this flag.
- This flag does not replace the Backstage Permission Framework; it only alters credential requirements for supported actions.
- For GitLab `publish:gitlab`, the `setUserAsOwner` and `ownerUsername` inputs cannot be used with this flag because they require privileged credentials from the GitLab integration.

This is a helpful safeguard against templates accidentally publishing using a broad-privilege service account credential. Before enabling it in production, audit all existing templates to add `requestUserCredentials` and `token` inputs to required actions.

## 8. Restricting Repositories with RepoUrlPicker

Beyond requesting credentials, the picker helps constrain the repository scope users can select:

```yaml
repoUrl:
  title: Repository location
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
    allowedOrganizations:
      - acme
    allowedOwners:
      - platform-team
      - commerce-team
    allowedRepos:
      - service-template-output
    requestUserCredentials:
      secretsKey: USER_OAUTH_TOKEN
```

Picker allowlists ensure the form presents only predefined choices. However, this is not the sole security boundary: templates can be invoked via API, descriptors can be edited, or custom actions can process inputs independently. Backend actions must still validate the host, owner, project, and credential permissions before execution.

For many SCM providers, `allowedHosts` must match a host configured in `integrations` in `app-config.yaml`. Do not allow `*` or arbitrary hosts if a template only targets a specific organization.

## 9. Collecting Manual API Tokens with `ui:field: Secret`

Some external systems lack a built-in `ScmAuthApi` or OAuth provider. In such cases, a template can ask the user to enter a token using the `Secret` field extension:

```yaml
parameters:
  - title: Registry Connection
    description: Enter a token with permission to publish packages to the test registry
    required:
      - registryToken
    properties:
      registryToken:
        title: Registry token
        type: string
        ui:field: Secret
        ui:help: Token is only used for the package publish step

steps:
  - id: publishPackage
    name: Publish package
    action: acme:registry:publish
    input:
      token: ${{ secrets.registryToken }}
      packageName: ${{ parameters.packageName }}
```

Although the field is declared inside `spec.parameters`, the value of `ui:field: Secret` is accessed via `${{ secrets.registryToken }}`, not `${{ parameters.registryToken }}`. The built-in `Secret` field is designed to protect sensitive values and does not expose them through standard REST endpoints like regular parameters.

Do not replace `ui:field: Secret` with a standard text/password input and assume the browser alone protects the token. `Secret` fields must be handled via the `secrets` context and the required action input.

## 10. Declaring a Schema for Secrets When Creating Tasks via API

Templates can be executed from the frontend or invoked via API. When tasks are created programmatically, you must validate that required secrets have been provided. You can declare `spec.secrets.schema`:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: publish-to-registry
  title: Publish package to registry
spec:
  owner: group:default/platform-team
  type: service
  secrets:
    schema:
      required:
        - NPM_TOKEN
      properties:
        NPM_TOKEN:
          type: string
          description: Token with permission to publish packages to the registry
  parameters:
    - title: Package
      required:
        - packageName
      properties:
        packageName:
          type: string
  steps:
    - id: publish
      name: Publish package
      action: npm:publish
      input:
        packageName: ${{ parameters.packageName }}
        token: ${{ secrets.NPM_TOKEN }}
```

`spec.secrets.schema` describes the structure and required fields of secrets passed when creating a task via API. If a required secret is missing, the API returns a validation error (such as HTTP 400) before the task executes.

`secrets.schema` differs from `ui:field: Secret`: the `Secret` field collects values through the form; `secrets.schema` validates secrets submitted alongside a task creation request. A template may need both approaches depending on task creation sources, but avoid creating two input channels for the same credential without a clear reason.

## 11. Writing Custom Actions That Handle Secrets Safely

Custom actions can accept tokens via inputs, but must treat them as sensitive data throughout the handler. Illustrative logic example:

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

export const createRegistryPublishAction = () =>
  createTemplateAction({
    id: 'acme:registry:publish',
    description: 'Publish package to internal registry',
    schema: {
      input: {
        packageName: z => z.string().min(1),
        token: z => z.string().min(1),
      },
      output: {
        packageUrl: z => z.string().url(),
      },
    },
    async handler(ctx) {
      const { packageName, token } = ctx.input;

      const result = await registryClient.publish({
        packageName,
        authorization: `Bearer ${token}`,
      });

      ctx.output('packageUrl', result.url);
    },
  });
```

This example demonstrates receiving a token and using it to call a client; production code must import schema helpers/clients, validate registry URLs, and handle errors per organizational APIs. Never log `ctx.input`, `token`, `Authorization` headers, or responses that may contain credentials. Outputs should return only non-sensitive package URLs.

Custom actions should:

- Declare a token input only if the action genuinely needs credentials.
- Validate that the token is present and validate the target host before sending requests.
- Use HTTPS and an HTTP client configured with timeouts.
- Never write tokens into workspace files, artifacts, outputs, task metadata, or Catalog entities.
- Never include tokens in exception messages; return sanitized errors stripped of sensitive headers/bodies.
- Support cancellation/abort for long-running requests with side effects.
- Have unit tests confirming loggers and error paths do not leak tokens.

## 12. Authorizing Templates, Parameters, Steps, and Actions

Secret handling is not limited to hiding fields. The Backstage Permission Framework provides Scaffolder permissions covering task creation, task reading, parameter reading, step reading, and action execution. Permission tags can be used in templates to mark sensitive sections.

Example tagging a parameter and step as `sensitive`:

```yaml
spec:
  parameters:
    - title: Basic Information
      properties:
        serviceName:
          type: string

    - title: Sensitive Information
      backstage:permissions:
        tags:
          - sensitive
      properties:
        registryToken:
          type: string
          ui:field: Secret

  steps:
    - id: publishPackage
      name: Publish package
      action: acme:registry:publish
      backstage:permissions:
        tags:
          - sensitive
      input:
        token: ${{ secrets.registryToken }}
```

A permission policy can govern `scaffolder.template.parameter.read` (`templateParameterReadPermission`) and `scaffolder.template.step.read` (`templateStepReadPermission`) based on tags; actions can be restricted using `scaffolder.action.execute` (`actionExecutePermission`) and action conditions. Additionally, `scaffolder.task.create`, `scaffolder.task.read`, and `scaffolder.task.cancel` control creating, reading logs of, and cancelling tasks.

For instance, a policy should decide who can view parameters/steps tagged `sensitive`, who can execute `acme:registry:publish`, and who can create tasks. Never rely solely on hiding form fields in the frontend: the backend Permission Framework must enforce decisions for the corresponding API requests.

Permission tags are purely metadata for policies; tagging something `sensitive` does not protect secrets on its own if the policy does not inspect tags or if the action is left unrestricted.

## 13. Enabling Required User Credentials and Assessing Impact

A production configuration may enforce that built-in SCM actions use tokens provided by the signed-in user:

```yaml
scaffolder:
  requireScmUserCredentials: true
```

Before enabling it, inventory existing templates and classify them:

| Workflow | What to Check |
| --- | --- |
| Publish GitHub/GitLab/Bitbucket/Azure repository | Picker requests user credentials and action receives `token` |
| Create pull/merge request | Token has matching scopes/permissions and action supports user tokens |
| Fetch private GitHub/GitLab skeleton | Supported fetch actions receive user credentials as required by config |
| Background jobs owned by Platform Team | Decide whether service credentials should be used; flag applies only to supported actions |
| Custom SCM action | Must implement user/service credential policy and permission checks explicitly |

When enabled, supported built-in SCM mutation actions reject requests missing a user token. The fetch actions `fetch:plain`, `fetch:plain:file`, `fetch:template`, and `fetch:template:file` enforce this requirement for GitHub and GitLab. Custom actions and SCM readers that do not accept a user token input are unaffected by this flag.

In particular, GitLab `publish:gitlab` cannot use `setUserAsOwner` or `ownerUsername` alongside this flag because both inputs require privileged credentials from the GitLab integration. If existing templates rely on them, redesign the ownership flow before enabling the flag.

## 14. Secret Lifecycle, Storage, and Revocation

Secrets should exist for the shortest time necessary. Once a task finishes, never copy tokens to results or other storage. Organizations must define:

- **Issuing source:** OAuth provider, secret manager, or manual user entry.
- **Scope:** specific repository/project/organization/action.
- **TTL/expiry:** how long the token lives and whether it refreshes.
- **Rotation/revocation:** who revokes tokens when personnel leave or credentials are compromised.
- **Task retention:** how long task parameters/logs are retained and who may read them.
- **Task recovery:** if task recovery is enabled, secrets are retained until the task reaches a terminal state (`completed`/`failed`); factor this into retention and storage design.

Example enabling task recovery:

```yaml
scaffolder:
  taskRecovery:
    enabled: true
```

When recovery is enabled, task secrets are preserved so the task can resume after a worker/backend restart and are only cleared once the task reaches a terminal state. Ensure task storage/databases are protected, task/log read permissions are restricted, and recovery is not used to extend credential lifetimes unnecessarily.

Do not assume all token types share the same lifecycle. OAuth user tokens are managed by the provider; PATs/API keys are managed by the organization or user; backend credentials may be issued via workload identity or secret managers. Each type requires its own rotation/revocation procedure.

When tasks can be retried or recovered, actions may execute again. Therefore, custom actions that create resources must be idempotent and never write credentials into the workspace to "save them for the next run."

## 15. Common Security Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Putting a token in a regular string parameter | Value may appear in review/API responses or task metadata | Use `ui:field: Secret` or `requestUserCredentials` |
| Accessing a Secret via `parameters.token` | Wrong context; may be missing or mishandled | Use `${{ secrets.token }}` |
| Passing a token into `fetch:template.values` | Token may be rendered into source code/committed files | Pass tokens only into the action input that needs them |
| Writing a token via `ctx.output` | Secret becomes a step output and may appear in task results | Output only non-sensitive data |
| Logging entire `ctx.input` | Token may appear in backend logs | Log non-sensitive fields; redact errors and requests |
| Using an admin backend PAT for everyone | User actions run with overly broad service privileges | Use delegated tokens or least-privilege service identities per use case |
| Requesting unnecessarily broad scopes | Token can create workflows/repos or access unrelated resources | Request only required scopes and restrict hosts/owners |
| Only hiding buttons in the frontend | Direct API calls can still be invoked | Enforce Scaffolder permissions in the backend |
| Assuming `requireScmUserCredentials` applies to custom actions | Custom actions may continue using broad credentials | Implement credential policy and validation in custom actions |
| Putting tokens into URLs or Catalog annotations | Tokens easily leak into logs, UI, and indexes | Use `Authorization` headers through secure clients |
| Lacking rotation/revocation | Exposed tokens remain usable indefinitely | Enforce TTLs, secret managers, auditing, and revocation workflows |

## 16. Process for Designing Credentials in a Template

When creating a new template, follow this sequence:

1. List every action that calls an external system and determine whether it supports user tokens.
2. Choose user delegated credentials or backend integration credentials based on business responsibility.
3. For SCM user tokens, configure the auth provider and `ScmAuthApi`; use `RepoUrlPicker` with `requestUserCredentials`.
4. Add only genuinely necessary `additionalScopes`; restrict hosts, organizations, projects, and repositories.
5. For manually entered API tokens, use `ui:field: Secret`, plus `spec.secrets.schema` when tasks are created via API.
6. Pass secrets via `${{ secrets.KEY }}` exclusively to the action requiring them.
7. Enable `requireScmUserCredentials` if the organization wants to prevent supported SCM actions from falling back to integration credentials.
8. Design the Permission Framework to restrict templates, parameters, steps, tasks, and actions.
9. Verify custom actions do not log, persist, or output credentials.
10. Define TTL, task retention, task recovery, rotation, and revocation rules.
11. Run positive/negative tests in a sandbox with users and tokens holding varying scopes.

## 17. Hands-On Exercise

Create a template that publishes a GitHub repository using the runner's permissions:

1. Configure the GitHub auth provider and `ScmAuthApi` in the Backstage frontend.
2. Create a `RepoUrlPicker` field with `allowedHosts: [github.com]`, organization restriction, and `requestUserCredentials.secretsKey: USER_OAUTH_TOKEN`.
3. Request the additional `workflow:write` scope only if the skeleton actually creates GitHub Actions workflows.
4. Add a `publish:github` step and pass `token: ${{ secrets.USER_OAUTH_TOKEN }}`.
5. Add a `catalog:register` step receiving only `repoContentsUrl` from the publish output.
6. Enable `scaffolder.requireScmUserCredentials: true` in a test environment and confirm the publish action rejects requests without a user token.
7. Create a mock custom action accepting an API token via `ui:field: Secret`; confirm the template uses `${{ secrets.registryToken }}`.
8. Verify logs, task outputs, and the created repository contain no tokens.
9. Test with a user token lacking write permission and confirm the SCM provider rejects the operation.
10. Test with a user lacking permission to run the template/action and confirm Backstage rejects it before execution.
11. Revoke the test token or sign out/revoke the OAuth grant following provider procedures.

Record results:

| Item | Expected Verification Result | Notes |
| --- | --- | --- |
| User credential | `RepoUrlPicker` requests token for the right host | ... |
| Scope | Holds only permissions needed for publish | ... |
| Secret context | Token accessed via `${{ secrets.* }}` | ... |
| Action input | Token passed only to the publish action | ... |
| SCM enforcement | `requireScmUserCredentials` rejects requests without a user token | ... |
| Permission | Users with insufficient permissions are denied | ... |
| Secret exposure | Does not appear in logs, outputs, workspace, or repository | ... |
| Revocation | Test token revoked successfully | ... |

## 18. Checklist and Completion Criteria

Before promoting a credentialed template to production, confirm:

- [ ] Clearly identified whether credentials represent the user, backend service, or user-entered secret.
- [ ] User SCM credentials are requested via `ScmAuthApi` and `requestUserCredentials` when delegated access is needed.
- [ ] `secretsKey` is unique, clear, and referenced via `${{ secrets.KEY }}`.
- [ ] `additionalScopes` includes only required extra scopes; picker defaults and Backstage version behavior have been checked.
- [ ] `allowedHosts` and organization/project/owner/repository accurately constrain template scope.
- [ ] Actions receiving tokens have supporting input schemas and receive tokens only when necessary.
- [ ] `scaffolder.requireScmUserCredentials` has been evaluated and tested if user credentials must be enforced for supported SCM actions.
- [ ] Exceptions such as custom actions, SCM readers, and GitLab owner inputs have been reviewed.
- [ ] Manual API tokens use `ui:field: Secret`; API-submitted secrets declare `spec.secrets.schema` for validation if needed.
- [ ] Permission policies restrict tasks, parameters, steps, and actions; the backend enforces permissions.
- [ ] Custom actions do not log, output, persist, or write credentials into workspace/repository.
- [ ] Secrets are never passed into template values, Catalog metadata, links, or `spec.output`.
- [ ] Task retention/recovery and secret lifecycle are well understood; rotation/revocation procedures exist.
- [ ] Tested with under-scoped tokens, unauthorized users, task failure, and task retry/recovery.
- [ ] Logs, task details, and repository outputs contain no credentials.

Learners complete the topic **Scaffolder Workflows — Passing Secrets or Credentials with Least-Privilege Scope** when they can choose the right credential source, request user tokens with `RepoUrlPicker`/`ScmAuthApi`, use the `secrets` context, constrain scopes and repositories, enable required user credentials policies when appropriate, and protect custom actions and task lifecycles from secret leaks. This establishes the foundation for **DEVOPS_BACKSTAGE** to deliver secure Software Templates that respect developer permissions without granting excessive credentials to workflows.

## References

- [Backstage — Writing Templates: Using Secrets](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage — UI Options Examples: RepoUrlPicker](https://backstage.io/docs/features/software-templates/ui-options-examples/)
- [Backstage — Software Template Configuration: Requiring SCM User Credentials](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage — ScmAuthApi](https://backstage.io/api/stable/interfaces/_backstage_integration-react.ScmAuthApi.html)
- [Backstage — Authentication](https://backstage.io/docs/auth/)
