# Choosing the Right Publish Action for Your Repository Provider

## Learning Objectives

After completing this lesson in the **Scaffolder Workflows** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Choose the right Scaffolder publish action for GitHub, GitLab, Azure DevOps, Bitbucket Cloud, or Bitbucket Server/Data Center.
2. Distinguish actions that create a new repository from actions that open a Pull Request or Merge Request on an existing repository.
3. Install the backend action module and configure the SCM integration matching the target host.
4. Use `RepoUrlPicker` to collect owner, workspace, project, and repository in the exact provider format.
5. Choose between backend integration credentials and tokens provided by the signed-in user while restricting publish permissions.
6. Pass step outputs to subsequent steps, especially registering `catalog-info.yaml` in the Software Catalog.
7. Troubleshoot missing actions, wrong hosts, insufficient permissions, already-existing repositories, or Catalog descriptor ingestion failures.
8. Design reusable templates without mixing provider-specific SCM behaviors.

## 1. Why Must You Choose the Right Publish Action?

Software Templates in Backstage typically end with a source code publishing step. After Scaffolder renders the skeleton into the task workspace, a publish action initializes a Git repository or sends contents to a Source Control Management (SCM) system. These systems have different APIs, namespace structures, authentication mechanisms, and URL formats.

An organization might use GitHub Enterprise for product services, GitLab for subgroup-organized projects, Azure DevOps for repositories grouped by organization/project, Bitbucket Cloud for SaaS workspaces, or Bitbucket Data Center for self-managed internal systems.

Each platform has its own action module. Choosing the wrong action can cause Scaffolder to fail to parse `repoUrl`, fail to find an integration, or send requests to an API in the wrong format.

In this lesson, **publish** means pushing the contents of a task workspace to a target repository. Two goals must be distinguished:

- **Creating a new repository:** initialize a repository/project and push the rendered skeleton contents. Use actions such as `publish:github` or `publish:gitlab`.
- **Updating an existing repository:** create a branch and a Pull Request/Merge Request to propose changes. Use the corresponding PR/MR action if supported by the provider.

Do not use a new-repository publish action when the goal is only to update an existing repository.

## 2. Choosing an Action by SCM Provider

Official publish modules provided by Backstage:

| Provider | Backend Module | Action to Create New Repository | Action to Propose Changes |
| --- | --- | --- | --- |
| GitHub / GitHub Enterprise | @backstage/plugin-scaffolder-backend-module-github | publish:github | publish:github:pull-request |
| GitLab / GitLab Self-Managed | @backstage/plugin-scaffolder-backend-module-gitlab | publish:gitlab | publish:gitlab:merge-request |
| Azure DevOps | @backstage/plugin-scaffolder-backend-module-azure | publish:azure | Check additional modules/actions or custom workflows |
| Bitbucket Cloud | @backstage/plugin-scaffolder-backend-module-bitbucket-cloud | publish:bitbucketCloud | publish:bitbucketCloud:pull-request |
| Bitbucket Server / Data Center | @backstage/plugin-scaffolder-backend-module-bitbucket-server | publish:bitbucketServer | publish:bitbucketServer:pull-request |

Some modules also provide specialized actions such as triggering pipelines, creating issues, configuring webhooks, setting branch protection, or manipulating repositories. Those actions do not replace publish actions when the goal is initializing a repository from a workspace.

Backstage also provides modules for Gerrit and Gitea. If your organization uses those systems, check the corresponding module in the Built-in Actions documentation and the backend's actual action list.

### 2.1. Note on Bitbucket Action Names

Older Backstage versions had a generic `publish:bitbucket` action. That action was split into:

- `publish:bitbucketCloud` for Bitbucket Cloud.
- `publish:bitbucketServer` for Bitbucket Server/Data Center.

When creating new templates, use the exact dedicated action and integration for each type. Do not use the legacy action for new deployments when current modules provide the two replacement actions.

### 2.2. Rules for Selecting an Action

Before writing a template, determine:

1. Which platform hosts the repository?
2. Is the target cloud or self-hosted?
3. Does the repository already exist or will it be newly created?
4. Which organization, workspace, project, or group does the repository belong to?
5. Has the Backstage backend installed the corresponding module?
6. Which credentials are allowed to create repositories in that scope?
7. After publishing, which step needs the repository URL or ID?

An action name is a registered backend ID, not a string you can substitute freely by provider name. The action ID in the template must match the backend action exactly.

## 3. Publish Flow in a Scaffolder Workflow

~~~mermaid
flowchart TD
    T["Template entity"] --> F["Developer selects SCM and enters repoUrl"]
    F --> V["Validate parameters and permissions"]
    V --> FETCH["fetch:template<br/>Render skeleton into workspace"]
    FETCH --> PUB["Provider-specific publish action"]
    PUB --> REPO["New repository on SCM"]
    PUB --> OUT["Step outputs"]
    OUT --> REG["catalog:register"]
    REG --> CAT["Component in Software Catalog"]
    OUT --> LINKS["Task output links"]
~~~

| Step | Responsibility |
| --- | --- |
| RepoUrlPicker | Select host, owner/workspace/project, and repository |
| fetch:template | Render template files into workspace |
| publish action | Create repository and push workspace contents |
| Step output | Return repository URL, ID, or metadata |
| catalog:register | Register `catalog-info.yaml` for Catalog ingestion |
| Template output | Display repository and Component links |

A successful publish does not automatically mean the Component has appeared in the Catalog. For the Catalog to recognize the new service, the repository must contain a valid descriptor and the template must register the exact path.

## 4. Installing Backend Action Modules

The Scaffolder backend and SCM modules must be installed separately. Configuring an integration in `app-config.yaml` alone is not enough for actions to appear; conversely, installing a module without configuring integrations/credentials cannot publish either.

### 4.1. Installing Modules by Provider

Run the corresponding command from the Backstage root directory:

~~~bash
# GitHub
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-github

# GitLab
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-gitlab

# Azure DevOps
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-azure

# Bitbucket Cloud
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-bitbucket-cloud

# Bitbucket Server / Data Center
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-bitbucket-server
~~~

Install only the modules your portal needs to support. If the application supports multiple SCM providers, each module must be registered in the backend.

### 4.2. Registering Modules in the Backend

Example backend using the modern backend system:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(
  import('@backstage/plugin-catalog-backend-module-scaffolder-entity-model'),
);
backend.add(import('@backstage/plugin-scaffolder-backend'));

// Register the action modules that the portal actually uses.
backend.add(import('@backstage/plugin-scaffolder-backend-module-github'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-gitlab'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-azure'));
backend.add(
  import('@backstage/plugin-scaffolder-backend-module-bitbucket-cloud'),
);
backend.add(
  import('@backstage/plugin-scaffolder-backend-module-bitbucket-server'),
);

backend.start();
~~~

This example applies when the portal supports all five SCM types. If you only use GitHub, you only need the GitHub module and related platform components.

### 4.3. Verifying Registered Actions

After the backend starts, open:

~~~text
/create/actions
~~~

This page lists the actions actually registered by the backend along with descriptions, input schemas, and examples. Locate the exact action ID before writing templates.

If an action does not appear:

- Verify the package was added to `packages/backend` dependencies.
- Verify the backend entrypoint imports the module.
- Check startup logs for module loading errors.
- Verify package compatibility with the running Backstage version.
- Restart the backend after updating dependencies or configuration.

## 5. Configuring SCM Integrations and Credentials

Backstage integrations are declared at the root level of `app-config.yaml`. Integrations provide connection details and credentials for the backend to read or write data on SCM systems.

Configuration example:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}

  gitlab:
    - host: gitlab.com
      token: ${GITLAB_TOKEN}

  azure:
    - host: dev.azure.com
      credentials:
        - personalAccessToken: ${AZURE_TOKEN}

  bitbucketCloud:
    - username: ${BITBUCKET_USERNAME}
      token: ${BITBUCKET_TOKEN}

  bitbucketServer:
    - host: bitbucket.example.internal
      apiBaseUrl: https://bitbucket.example.internal/rest/api/1.0
      token: ${BITBUCKET_SERVER_TOKEN}
~~~

These are examples for common hosts. For GitHub Enterprise Server, GitLab Self-Managed, or Bitbucket Data Center, specify the exact internal host/API base URL.

### 5.1. GitHub

GitHub integrations can use a Personal Access Token or GitHub App credentials depending on supported configuration. In enterprise environments, a GitHub App often simplifies managing installations and repository permissions across organizations.

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

For GitHub Enterprise Server, `host` in the integration must be the instance's hostname. `RepoUrlPicker` and publish actions must also select that exact host.

### 5.2. GitLab

~~~yaml
integrations:
  gitlab:
    - host: gitlab.com
      token: ${GITLAB_TOKEN}
~~~

For GitLab Self-Managed, replace `host` with the internal domain and configure the API endpoint if required by your deployment. The token needs permission to create projects and write repositories in the target group. Read-only repository permissions are insufficient to create projects or push code.

### 5.3. Azure DevOps

~~~yaml
integrations:
  azure:
    - host: dev.azure.com
      credentials:
        - personalAccessToken: ${AZURE_TOKEN}
~~~

The token needs permission to create repositories and push code within the target project. The token's account must also have access to the project. If the organization uses Azure DevOps Server or a different hostname, configure the corresponding host.

### 5.4. Bitbucket Cloud

~~~yaml
integrations:
  bitbucketCloud:
    - username: ${BITBUCKET_USERNAME}
      token: ${BITBUCKET_TOKEN}
~~~

In current configurations, use an API token. App Passwords are a legacy mechanism: Bitbucket stopped allowing new App Password creation on 2025-09-09 and scheduled deprecation/removal for 2026-06-09. Do not design new configurations around App Passwords.

### 5.5. Bitbucket Server / Data Center

~~~yaml
integrations:
  bitbucketServer:
    - host: bitbucket.example.internal
      apiBaseUrl: https://bitbucket.example.internal/rest/api/1.0
      token: ${BITBUCKET_SERVER_TOKEN}
~~~

Basic Authentication can be used if policy and integration version support it, though tokens are typically easier to manage over their lifecycle. The host in `RepoUrlPicker` must match the configured instance hostname.

### 5.6. Protecting Secrets

Never write tokens directly into `template.yaml` or template repositories. Use environment variables, a secret manager, or user credential mechanisms. Do not pass secrets into Component metadata, annotations, output links, or skeleton files.

Credentials should be granted least-privilege access scoped to the right organization/project/repository. If an action only needs to create repositories and push source code, do not grant organization admin or repository deletion permissions unnecessarily.

## 6. Selecting a Repository with RepoUrlPicker

`RepoUrlPicker` is a Scaffolder custom field that lets users choose a host, owner/namespace, project/workspace, and repository name. It generates a `repoUrl` in a format understood by integrations and actions.

GitHub field example:

~~~yaml
parameters:
  - title: Choose repository destination
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Target repository
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
          allowedOwners:
            - acme
~~~

Important options:

| Option | Purpose |
| --- | --- |
| allowedHosts | Restrict selectable hosts; each host must have a matching integration |
| allowedOwners | Restrict owners, organizations, or namespaces depending on provider |
| allowedOrganizations | Restrict organizations on providers supporting this field |
| allowedProjects | Restrict projects |
| allowedRepos | Restrict repository names |
| requestUserCredentials | Request SCM credentials of the currently signed-in user |
| repoLabel / repoDescription | Customize label and helper text for the repository field |

`RepoUrlPicker` does not grant repository creation permissions by itself. It only helps enter a valid target and optionally acquire user tokens if configured; final authorization is still enforced by the SCM API and backend action.

### 6.1. Selecting Supported Hosts

~~~yaml
repoUrl:
  title: Target repository
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
      - gitlab.com
    allowedOwners:
      - acme
~~~

Only include a host in `allowedHosts` when the integration is configured, the backend action module is installed, the organization permits publishing to that host, and credentials have proper permissions.

For multiple providers, `RepoUrlPicker` detects the host type to display appropriate fields. Do not allow arbitrary hosts merely because an action accepts a URL string.

### 6.2. Restricting Project/Workspace/Repository

Azure DevOps requires users to choose organization, project, and repository. Bitbucket Cloud requires workspace and repository; Bitbucket Server requires project/repository matching the instance structure.

You can restrict selections with `allowedProjects`, `allowedOwners`, or `allowedRepos` depending on the provider. Consult the `RepoUrlPicker` docs to verify which fields apply to your SCM type.

### 6.3. Do Not Manually Concatenate repoUrl Strings

Consume the value directly from `RepoUrlPicker`:

~~~yaml
repoUrl: ${{ parameters.repoUrl }}
~~~

Do not append query strings to `repoUrl` without understanding the provider's parser. URLs with nested namespaces or owner/project IDs may require specific representations. Avoid adding a second `owner` parameter when `RepoUrlPicker` already embeds the owner in the URL.

## 7. Choosing Credentials: Backend Integration or User Token?

Two common models exist:

| Model | Credential | Who Holds Responsibility for Permissions? | When Appropriate |
| --- | --- | --- | --- |
| Backend integration | Backstage token/service credential | Platform service account or GitHub App | Repositories are created under centralized permissions |
| User SCM credentials | OAuth/API token provided by signed-in user | Identity of the user running the template | Actions and audit trails must be attributed to individual developers |

### 7.1. Using Backend Credentials

When a publish action does not receive an explicit token, the module can fall back to credentials from the configured integration. The repository is created under the permissions of the Backstage service account or app.

Advantages:

- Developers do not need to supply additional tokens.
- Platform manages repository creation permissions centrally.
- Ownership, visibility, and repository policies can be standardized.
- Well-suited for Platform-controlled self-service workflows.

Operational considerations:

- The service token becomes a credential with repository write access.
- Organizations/projects accessible to the token must be tightly scoped.
- SCM audit logs may record the service account instead of the requester.
- You must govern who is allowed to run templates capable of creating repositories.

### 7.2. Requesting User Tokens

`RepoUrlPicker` can prompt users to authenticate with the SCM and store the token in the `secrets` context:

~~~yaml
parameters:
  - title: Target repository
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Repository
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
          requestUserCredentials:
            secretsKey: USER_OAUTH_TOKEN
            additionalScopes:
              github:
                - workflow
~~~

Then pass the token to the publish action:

~~~yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      token: ${{ secrets.USER_OAUTH_TOKEN }}
      defaultBranch: main
~~~

`RepoUrlPicker` obtains credentials via the SCM auth API and stores them under the key declared in `secretsKey`. The template references the token via `secrets.USER_OAUTH_TOKEN`. The token is only used within the action execution context; do not write it to generated files or outputs.

Providers have specific scopes. For example, GitHub may require repository write and `workflow` permissions if the skeleton creates GitHub Actions workflows. Request only additional scopes that are genuinely needed.

### 7.3. Requiring User Credentials for Mutation Actions

If an organization wants SCM mutation actions to require user-provided credentials, it can enable:

~~~yaml
scaffolder:
  requireScmUserCredentials: true
~~~

When enabled, supported built-in mutation actions for GitHub, GitLab, Bitbucket Cloud, Bitbucket Server, and Azure DevOps reject requests without a user-provided token.

Certain fetch actions also enforce user credentials for GitHub/GitLab reads. Custom actions or SCM readers that do not support user tokens are not automatically governed by this setting.

Special note: for GitLab, `publish:gitlab`'s `setUserAsOwner` and `ownerUsername` inputs are incompatible with `requireScmUserCredentials` because they require privileged credentials from the GitLab integration.

### 7.4. Which Model Should You Choose?

Use backend integration credentials when the Platform needs centralized ownership of repository creation. Use user tokens when the organization requires SCM actions to execute under individual permissions. You can apply different policies per template type, but it must be clear which actor is recorded on the SCM.

## 8. Publishing to GitHub

The GitHub action module provides `publish:github` to initialize a Git repository with workspace contents and publish it to GitHub. The module also includes `publish:github:pull-request` and other repository management actions.

### 8.1. Installing the Module

~~~bash
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-github
~~~

~~~ts
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-github'));
~~~

### 8.2. Template Parameters

~~~yaml
parameters:
  - title: Service Information
    required:
      - name
      - owner
    properties:
      name:
        title: Service name
        type: string
        pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
      owner:
        title: Owning group
        type: string
        ui:field: OwnerPicker
        ui:options:
          catalogFilter:
            kind: Group
  - title: GitHub Repository
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Target repository
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
          allowedOwners:
            - acme
~~~

### 8.3. Publish Action

~~~yaml
steps:
  - id: fetch
    name: Render skeleton
    action: fetch:template
    input:
      url: ./template
      values:
        name: ${{ parameters.name }}
        owner: ${{ parameters.owner }}

  - id: publish
    name: Publish to GitHub
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: Service ${{ parameters.name }}
      defaultBranch: main
      repoVisibility: private
~~~

Common inputs include `repoUrl`, `description`, `defaultBranch`, `repoVisibility`, and `token` if the template uses user credentials. Some versions also support commit metadata such as `gitCommitMessage`, `gitAuthorName`, and `gitAuthorEmail`. Check the actual action schema before using additional inputs.

Current Backstage documentation notes that the default branch of `publish:github` is `main`. Templates should still explicitly declare the branch to avoid relying on version defaults.

### 8.4. Outputs and Catalog Registration

Common outputs of `publish:github` include the repository URL and repository contents URL:

~~~yaml
  - id: register
    name: Register Component
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml

output:
  links:
    - title: GitHub repository
      url: ${{ steps.publish.output.remoteUrl }}
    - title: Component in Catalog
      entityRef: ${{ steps.register.output.entityRef }}
      icon: catalog
~~~

`remoteUrl` is used to open the repository; `repoContentsUrl` is used for the Catalog registration step. Do not swap these two values.

### 8.5. GitHub Enterprise Server

~~~yaml
integrations:
  github:
    - host: github.example.internal
      token: ${GITHUB_ENTERPRISE_TOKEN}
~~~

In `RepoUrlPicker`, `allowedHosts` must use `github.example.internal`. The backend must have the GitHub action module installed and credentials must hold write permissions to the corresponding organization/repository.

## 9. Publishing to GitLab

The GitLab action module provides `publish:gitlab` to create a project/repository and push workspace contents. The module also includes Merge Request actions and GitLab API helper actions.

### 9.1. Installing the Module and Integration

~~~bash
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-gitlab
~~~

~~~yaml
integrations:
  gitlab:
    - host: gitlab.com
      token: ${GITLAB_TOKEN}
~~~

~~~ts
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-gitlab'));
~~~

### 9.2. Selecting Group and Repository

~~~yaml
parameters:
  - title: GitLab Repository
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Project location
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - gitlab.com
          allowedOwners:
            - acme/platform
            - acme/payments
~~~

With GitLab, `owner` can be a group or subgroup path. The token needs permission to create projects within the selected namespace. If using GitLab Self-Managed, the host must match the integration.

### 9.3. Publish Action

~~~yaml
steps:
  - id: publish
    name: Publish to GitLab
    action: publish:gitlab
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: Service ${{ parameters.name }}
      defaultBranch: main
      sourcePath: .
~~~

Inputs such as `repoUrl`, `description`, `defaultBranch`, and `sourcePath` are used according to the module schema. `token` can come from the integration or be passed via `secrets` if the template uses user credentials.

The GitLab action can return outputs such as `remoteUrl`, `repoContentsUrl`, and `projectId`. `projectId` is useful when subsequent steps need to create project variables, deploy tokens, or interact with the GitLab API.

### 9.4. Registering the Component

~~~yaml
  - id: register
    name: Register Component
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
~~~

If the project was created but registration fails, verify that the project exists, the descriptor was pushed, the URL is readable, and `catalogInfoPath` is accurate before retrying.

### 9.5. Nested Groups and Project Owner

Do not manually append an `owner` query parameter to `repoUrl` if `RepoUrlPicker` has already generated the owner. For complex groups/subgroups, inspect the actual `repoUrl` value and the action schema for your version. If you need to create a group prior to publishing, use the corresponding GitLab action and pass the output group ID per official examples; avoid producing duplicate `owner` query strings.

## 10. Publishing to Azure DevOps

The Azure DevOps module provides `publish:azure` to initialize a Git repository in Azure DevOps and push workspace contents.

### 10.1. Installing the Module and Integration

~~~bash
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-azure
~~~

~~~yaml
integrations:
  azure:
    - host: dev.azure.com
      credentials:
        - personalAccessToken: ${AZURE_TOKEN}
~~~

~~~ts
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-azure'));
~~~

### 10.2. repoUrl Format

The Azure DevOps publish action uses the format:

~~~text
dev.azure.com?organization=<organization>&project=<project>&repo=<repository>
~~~

Example:

~~~yaml
repoUrl: dev.azure.com?organization=acme&project=payments&repo=payment-api
~~~

In real templates, obtain the value from `RepoUrlPicker`:

~~~yaml
repoUrl:
  title: Azure DevOps repository
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - dev.azure.com
    allowedOrganizations:
      - acme
    allowedProjects:
      - payments
~~~

### 10.3. Publish Action

~~~yaml
steps:
  - id: publish
    name: Publish to Azure DevOps
    action: publish:azure
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: Service ${{ parameters.name }}
      defaultBranch: main
      gitCommitMessage: Initial project setup
~~~

Per the current module schema, `publish:azure` supports these inputs:

- `repoUrl`: organization, project, and repository.
- `description`: repository description.
- `defaultBranch`: default branch; current module docs note the default is `master`, so explicitly specify `main` if your organization uses `main`.
- `sourcePath`: subdirectory within the workspace to publish; if omitted, the entire workspace is used.
- `token`: Personal Access Token if passed explicitly.
- `gitCommitMessage`, `gitAuthorName`, `gitAuthorEmail`: commit metadata.
- `signCommit`: sign the commit if the backend is configured with an appropriate PGP key.

### 10.4. Outputs of the Azure Action

The Azure module currently exposes these outputs:

| Output | Meaning |
| --- | --- |
| remoteUrl | Repository URL |
| repoContentsUrl | Web URL to the repository root |
| repositoryId | Repository ID in Azure DevOps |
| commitHash | Initial commit created |

Example of registering the Component:

~~~yaml
  - id: register
    name: Register Component
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml

output:
  links:
    - title: Azure DevOps repository
      url: ${{ steps.publish.output.remoteUrl }}
    - title: Component in Catalog
      entityRef: ${{ steps.register.output.entityRef }}
      icon: catalog
~~~

## 11. Publishing to Bitbucket Cloud

Bitbucket Cloud uses a dedicated action module and integration key. Do not use the Server/Data Center module for `bitbucket.org`.

### 11.1. Installing the Module and Integration

~~~bash
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-bitbucket-cloud
~~~

~~~yaml
integrations:
  bitbucketCloud:
    - username: ${BITBUCKET_USERNAME}
      token: ${BITBUCKET_TOKEN}
~~~

~~~ts
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('@backstage/plugin-scaffolder-backend-module-bitbucket-cloud'),
);
~~~

Bitbucket Cloud integration currently supports API tokens, OAuth client credentials, and compatible mechanisms. App Passwords are a legacy mechanism being retired according to Atlassian's schedule; use API tokens for new configurations.

### 11.2. RepoUrlPicker

~~~yaml
parameters:
  - title: Bitbucket Cloud Repository
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Repository
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - bitbucket.org
          allowedOwners:
            - acme
~~~

`RepoUrlPicker` lets users select the workspace and repository. Do not construct `repoUrl` strings by guesswork; use the value returned by the picker and inspect the action schema of your installed module.

### 11.3. Publish Action

~~~yaml
steps:
  - id: publish
    name: Publish to Bitbucket Cloud
    action: publish:bitbucketCloud
    input:
      repoUrl: ${{ parameters.repoUrl }}
~~~

The Cloud module also provides actions to create Pull Requests and run Bitbucket Pipelines. If a template requires those operations, check `/create/actions` to review input schemas and additional permissions.

After publishing, read the action's outputs according to your running backend schema. Do not assume all action modules expose the exact same set of outputs; use the outputs listed in `/create/actions` to connect with `catalog:register` or task outputs.

## 12. Publishing to Bitbucket Server / Data Center

Bitbucket Server/Data Center uses a separate module and integration. Hosts are typically internal domains, such as `bitbucket.example.internal`.

### 12.1. Installing the Module and Integration

~~~bash
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-bitbucket-server
~~~

~~~yaml
integrations:
  bitbucketServer:
    - host: bitbucket.example.internal
      apiBaseUrl: https://bitbucket.example.internal/rest/api/1.0
      token: ${BITBUCKET_SERVER_TOKEN}
~~~

~~~ts
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('@backstage/plugin-scaffolder-backend-module-bitbucket-server'),
);
~~~

### 12.2. Selecting Project and Repository

~~~yaml
parameters:
  - title: Internal Repository
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Bitbucket Server repository
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - bitbucket.example.internal
          allowedProjects:
            - PAY
            - PLAT
~~~

The host must match the `bitbucketServer` integration configuration. The project key and repository slug must exist or be creatable under the token's permissions.

### 12.3. Publish Action

~~~yaml
steps:
  - id: publish
    name: Publish to Bitbucket Server
    action: publish:bitbucketServer
    input:
      repoUrl: ${{ parameters.repoUrl }}
~~~

The Server module has its own Pull Request creation action. Distinguish Server/Data Center from Bitbucket Cloud when choosing the package, action ID, and integration key.

## 13. Creating a New Repository or Updating an Existing Repository?

This is a critical decision before selecting an action.

| Goal | Typical Action | Behavior |
| --- | --- | --- |
| Create a new GitHub repository | publish:github | Creates repo and pushes workspace contents |
| Propose changes to an existing GitHub repo | publish:github:pull-request | Creates a branch and Pull Request |
| Create a new GitLab project | publish:gitlab | Creates project and pushes contents |
| Propose changes to an existing GitLab project | publish:gitlab:merge-request | Creates a branch and Merge Request |
| Create an Azure DevOps Git repo | publish:azure | Creates repository and pushes contents |
| Create a Bitbucket Cloud repo | publish:bitbucketCloud | Creates repository and publishes contents |
| Propose changes to Bitbucket Cloud | publish:bitbucketCloud:pull-request | Creates a Pull Request |
| Create a Bitbucket Server/Data Center repo | publish:bitbucketServer | Creates repository and publishes contents |
| Propose changes to Bitbucket Server | publish:bitbucketServer:pull-request | Creates a Pull Request |

Action names may vary by version/module. Always check the backend's action registry.

### 13.1. Creating a New Repository

Use a publish action when the user wants to create a standalone repository from a skeleton. The action typically initializes Git, creates the repository/project on the SCM, and pushes the workspace.

Once the action succeeds, outputs can be used to display the repository link, register `catalog-info.yaml`, record the repository ID in an internal management system, or run branch protection/CI setup steps if the template requires them.

### 13.2. Updating an Existing Repository

If the goal is to update an existing repository, use the corresponding Pull Request/Merge Request action. The workflow typically needs `repoUrl`, a new branch name, title/description for the PR/MR, `sourcePath` or `targetPath` if updating only a directory, and a token with permissions to create branches and Pull/Merge Requests.

Do not run a new-repository publish action against an existing `repoUrl` unless the action is specifically designed for it. You may receive a conflict or "repository already exists" error.

### 13.3. When a Provider Lacks a Corresponding PR/MR Action

Not every SCM module ships the same set of actions. The Azure module focuses on `publish:azure` in current action documentation. If you need to open a Pull Request for Azure DevOps, identify an appropriate module/action or build a custom action using the Azure DevOps API. Do not assume GitHub/GitLab actions work with Azure simply by changing `repoUrl`.

## 14. One Template Supporting Multiple SCM Providers

A Template can support multiple SCM providers, but action IDs must be declared statically. You cannot pass an arbitrary string into the `action` field and expect Scaffolder to dynamically load the corresponding module.

There are two ways to organize this:

### 14.1. Separating Templates by Provider

For example: `Java Service — GitHub`, `Java Service — GitLab`, and `Java Service — Azure DevOps`.

Advantages:

- Parameters contain only fields relevant to that provider.
- Permissions and credentials are clear.
- Action steps are simple.
- Fewer conditional branches and easier testing.

The downside is maintaining multiple similar descriptors and skeletons. You can use a shared repository or reusable skeleton to avoid duplicating content.

### 14.2. One Template with Conditional Branches

You can have a `provider` parameter and separate publish steps, each using `if` to execute the right provider. Every branch needs corresponding Catalog registration and output steps; never reference outputs from a skipped step.

Conceptual example:

~~~yaml
steps:
  - id: publishGithub
    if: ${{ parameters.provider === 'github' }}
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: publishGitlab
    if: ${{ parameters.provider === 'gitlab' }}
    action: publish:gitlab
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: publishAzure
    if: ${{ parameters.provider === 'azure' }}
    action: publish:azure
    input:
      repoUrl: ${{ parameters.repoUrl }}
~~~

This illustrates only the publish portion. To complete the workflow, add register steps/outputs per branch or use a well-tested intermediate step with clear logic to select valid outputs.

If providers differ significantly in namespaces, projects, visibility, credentials, and approval flows, splitting Templates is usually easier to operate.

## 15. Connecting Publish Outputs to Catalog and Task Outputs

Publish actions typically return data needed by subsequent steps. Common outputs can include `remoteUrl`, `repoContentsUrl`, `repositoryId`/`projectId`, or `commitHash`. Output names and sets vary across action modules. Inspect the installed action's schema instead of assuming a universal output structure across all providers.

Example with an action returning `repoContentsUrl`:

~~~yaml
steps:
  - id: publish
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: register
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml

output:
  links:
    - title: Repository
      url: ${{ steps.publish.output.remoteUrl }}
    - title: Component
      entityRef: ${{ steps.register.output.entityRef }}
      icon: catalog
~~~

Do not hardcode Component URLs if the register action already returns `entityRef`. Entity references can depend on namespaces or how `catalog-info.yaml` was rendered.

### 15.1. catalogInfoPath Must Match the Skeleton

If the skeleton places the descriptor at the root:

~~~text
catalog-info.yaml
~~~

then `catalogInfoPath` is typically:

~~~text
/catalog-info.yaml
~~~

If the descriptor resides in another directory, use the corresponding path. A successful publish followed by a wrong path in register will prevent the Catalog from finding the file.

### 15.2. Register Before or After Publish?

For a new repository, publish must finish before `catalog:register` reads the repository contents URL. If register runs before files are pushed, the Catalog cannot access the descriptor.

After register, the Catalog still takes time to process the location and entity. A completed task does not guarantee the Catalog UI displays the entity instantaneously.

## 16. Repository Permissions, Branches, and Commit Metadata

### 16.1. Repository Visibility

Some publish actions support configuring visibility such as `public`, `private`, or `internal`. Do not assume all providers share the same allowed values or defaults.

For GitHub, action documentation allows configuring `repoVisibility`. If omitted, the module applies its own default; set it explicitly according to organizational policy.

For GitLab, Bitbucket, and Azure DevOps, check the action schema and token permissions. Visibility may depend on project type, workspace, or organizational policy.

### 16.2. Default Branch

Explicitly declare `defaultBranch` if the action supports it. Do not assume all SCMs use the same default branch:

- Current GitHub action defaults to `main`.
- Current Azure publish action docs note `master` if `defaultBranch` is omitted.
- Other providers may depend on platform defaults or settings.

Organizational templates should standardize a convention, such as `main`, and pass it explicitly to actions when supported by the schema.

### 16.3. Commit Author and Message

Some actions accept `gitCommitMessage`, `gitAuthorName`, and `gitAuthorEmail`. Backstage also provides `scaffolder.defaultAuthor` and `scaffolder.defaultCommitMessage` configurations for supported publishing defaults.

~~~yaml
scaffolder:
  defaultAuthor:
    name: Backstage Scaffolder
    email: scaffolder@example.com
  defaultCommitMessage: Initial service scaffold
~~~

If commits must be attributed to the developer, use user credentials and author metadata per SCM policy. Do not fabricate a user's email without a trusted profile source.

## 17. Securing Credentials and Publish Destinations

Publish actions can create repositories, write source code, and alter SCM configurations. Therefore, both credentials and target URLs must be controlled.

### 17.1. Restricting Hosts and Owners

Use `RepoUrlPicker` with `allowedHosts` and `allowedOwners`/`allowedProjects`. Never allow users to enter arbitrary URLs if an action might send credentials to that host.

~~~yaml
repoUrl:
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
    allowedOwners:
      - acme
~~~

Backend integrations must also restrict trusted hosts. UI restrictions do not replace backend or SCM API checks.

### 17.2. Using Least Privilege

Credentials for each provider need permissions to create repositories/projects and push source code within the intended scope. Do not grant organization admin rights if only repository creation is needed.

If a template also creates webhooks, deploy keys, repository secrets, branch protection rules, or pipelines, those operations may require additional permissions. Grant only the scopes needed by the actions in use.

### 17.3. Never Expose Tokens

- Never put tokens in regular parameters.
- Never write tokens into skeleton files.
- Never print tokens in `debug:log`.
- Never return tokens via outputs.
- Use the `secrets` context or backend environment secrets.
- Never commit configuration files containing real credentials.

Secrets passed through the `secrets` context should only be consumed by the actions that require them. Custom actions must avoid writing secrets into logs or checkpoint state.

### 17.4. Template Execution Permissions and Auditing

Not every user who can view a Template should be allowed to run every publish workflow. Use Scaffolder permissions to govern templates/tasks/steps/actions per organizational policy.

Decide who can create public repositories, who can create repositories in production organizations, who can supply tokens, and who can run templates with deployment privileges. Monitor audit events and SCM activity to trace the requester and the credential actually used.

## 18. Troubleshooting by Layer

| Symptom | Layer to Inspect | Common Cause |
| --- | --- | --- |
| Action does not appear in /create/actions | Backend module | Package not installed or module not registered |
| Unknown action: publish:... | Template/backend | Wrong action ID or module not loaded |
| Repository picker does not show host | Integration/frontend | Host lacks integration or is missing from `allowedHosts` |
| Incomplete repository location | RepoUrlPicker | Missing owner/workspace/project/repo or malformed URL |
| Authentication failed | Credential | Expired token, wrong host, or wrong credential type |
| Permission denied creating repo | SCM authorization | Token lacks permission to create repo/project or push code |
| Repository already exists | Publish action | Using new-repo action against an existing repository |
| Wrong namespace/group | RepoUrlPicker/repoUrl | Incorrect owner path or project/workspace |
| GitLab project not created in subgroup | GitLab namespace | Mismatched namespace path, group ID, or owner parameter |
| Azure repository in wrong project | Azure repoUrl | Incorrect organization/project/repo query fields |
| Bitbucket Cloud fails authentication | Integration | Using deprecated App Password or mismatched token/username |
| Push succeeded but Component missing | Catalog registration | Missing `catalog-info.yaml`, wrong path, or Catalog processing error |
| Task output has no links | Step outputs | Action output name differs from template expression |
| Retry fails due to existing repo | Workflow state | Previous run created repo before failing at a later step |

### 18.1. Action Does Not Exist

Check `/create/actions` and backend logs. Compare the action ID in the Template with the actual ID, especially the split Bitbucket Cloud/Server names.

### 18.2. Repository Picker Reports Incomplete URL

Ensure `RepoUrlPicker` uses the correct host type and fills all provider-required fields. For Azure, select organization, project, and repository. For Bitbucket Cloud, select workspace and repository. For Bitbucket Server, select project and repository.

Do not manually append query strings when the picker already generates those fields. If a default URL is needed, use the exact format supported by the corresponding provider's picker/parser.

### 18.3. Valid Credentials but Insufficient Permissions

A token may be able to read repositories without having permission to create repositories or push. Check permissions at the organization, group, project, and repository levels; verify token scopes or GitHub App installation permissions.

If `requireScmUserCredentials` is enabled, confirm the template requests user tokens and the publish action receives the right secrets key.

### 18.4. Repository Created but Catalog Registration Failed

This is a multi-step failure. Do not re-run immediately because the repository may already exist. Check:

1. Was the repository created?
2. Does the initial commit contain `catalog-info.yaml`?
3. Was the published branch the one pointed to by the output URL?
4. Does `repoContentsUrl` have the right host and path?
5. Does `catalogInfoPath` match the file's location?
6. Does the Catalog backend have permission to read the repository?
7. Was the Location rejected by Catalog rules or hit by a processing error?

After fixing the issue, refresh or re-register the location following Catalog procedures. Do not delete an already-created repository merely to make a task re-run unless there is a clear reason.

## 19. Pre-Production Testing Procedure

### Step 1 — Identify Provider and Workflow Type

Document the SCM host, cloud/self-hosted status, new vs. existing repository, namespace/project, and branch convention.

### Step 2 — Check Backend

- Scaffolder backend is installed.
- Provider action module is installed and registered.
- Action ID appears in `/create/actions`.
- Package version is compatible with the Backstage app.

### Step 3 — Check Integrations and Credentials

- Host integration matches the host users select.
- Credentials are valid and unexpired.
- Credentials have permissions to create repositories and push.
- Secrets are loaded from environment/secret manager.
- If user tokens are required, `RepoUrlPicker` enables `requestUserCredentials` and the action consumes the right secrets key.

### Step 4 — Check RepoUrlPicker

- `allowedHosts` includes only permitted hosts.
- Owner/workspace/project values are appropriately restricted.
- Repository name follows naming conventions.
- `repoUrl` is generated in the right provider format.

### Step 5 — Test Run on a Sandbox Repository

Use a test organization/project and private visibility. Inspect each step in the Scaffolder task logs. Never run an initial test with a broad production token.

### Step 6 — Verify the Repository

Open the SCM directly and check that the repository/project exists, owner/workspace/project match, the default branch is correct, the initial commit includes source code and descriptor, and visibility/permissions follow policy.

### Step 7 — Verify the Catalog

Read `catalog-info.yaml` from the repository and check entity name, owner, system, type, and lifecycle. Then search for the Component in the Catalog and confirm the task output link works.

### Step 8 — Test Failures and Retries

Intentionally test with an under-privileged token, an existing repository, a wrong path, or a failed registration in a sandbox environment. Record side effects created prior to failure and define safe retry handling.

## 20. Standard Publish Design for DEVOPS_BACKSTAGE

For an enterprise portal, the Platform team should publish clear SCM conventions:

| Convention | Sample Value |
| --- | --- |
| Default SCM | GitHub Enterprise or GitLab per organization |
| Repository owner | Approved organization/group |
| Repository naming | Lowercase, kebab-case |
| Default branch | `main` if supported by provider/action |
| Visibility | `private`/`internal` per policy |
| Commit author | Service account or user token per audit policy |
| Catalog descriptor | `/catalog-info.yaml` |
| Component owner | Group selected by user from Catalog |
| Template owner | Platform Group |
| Publish credentials | Service integration or user token per workflow type |
| Repository creation | Only via approved templates |
| Existing repository updates | Dedicated PR/MR workflows |

Do not offer too many SCM options if the organization does not operate credentials, permissions, and support for all of them. A concise list with clear conventions helps developers store source code in the right place and reduces errors.

## 21. Hands-On Exercise

The Platform team needs to provide a Java Service Template for the Payments and Identity teams. The organization uses both GitHub Enterprise and Azure DevOps. Each service creation run must render the skeleton into the workspace, create a repository on the user-selected provider, set the default branch to `main`, push `catalog-info.yaml` with the user-selected owner, register the Component in the Software Catalog, and return links to the repository and Component.

Design:

1. Backend modules to install for GitHub and Azure DevOps.
2. Integration configs and least-privilege credentials for each SCM.
3. `RepoUrlPicker` parameters with `allowedHosts`/`allowedOwners`/`allowedProjects`.
4. Two conditional publish steps by provider, using static action IDs.
5. How to wire `repoContentsUrl` output to `catalog:register` for each branch.
6. How to decide between backend integration tokens and user tokens.
7. How to handle the case where the repository was created but registration failed.
8. Tests for insufficient token permissions, wrong project, wrong branch, and pre-existing repository.
9. How to verify the final Component in the Catalog.
10. Why `publish:github` cannot be used for Azure DevOps merely by changing `repoUrl`.

**Reference Hints:**

- GitHub uses `@backstage/plugin-scaffolder-backend-module-github` and action `publish:github`.
- Azure DevOps uses `@backstage/plugin-scaffolder-backend-module-azure` and action `publish:azure`.
- Azure `repoUrl` contains organization, project, and repo.
- Each provider has its own publish step; action IDs are not dynamic expressions.
- Each publish branch needs a corresponding register step or a tested output consolidation mechanism.
- Specify `main` explicitly instead of relying on differing provider defaults.
- `repoContentsUrl` is the input to `catalog:register`; `remoteUrl` is the repository link.
- If publish already created a repo, inspect the repository and descriptor before retrying.

## 22. Key Takeaways

- Choose the publish action matching the exact SCM provider and cloud/self-hosted deployment type.
- GitHub uses `publish:github`; GitLab uses `publish:gitlab`; Azure DevOps uses `publish:azure`.
- Bitbucket Cloud and Bitbucket Server/Data Center have separate modules/actions: `publish:bitbucketCloud` and `publish:bitbucketServer`.
- Publish actions create new repositories; Pull Request/Merge Request actions propose changes to existing repositories.
- `RepoUrlPicker` formats `repoUrl` per provider and should restrict `allowedHosts`, owner, project, and repository.
- Both backend action modules and SCM integrations must be configured.
- Decide clearly between backend integration credentials and user SCM credentials; never expose tokens in parameters, source code, or outputs.
- `requireScmUserCredentials` can force supported built-in SCM mutation actions to require user-provided tokens.
- `remoteUrl` opens the repository; `repoContentsUrl` is typically passed to `catalog:register`.
- Do not assume identical inputs/outputs across providers; check `/create/actions`.
- Publish success does not guarantee Catalog registration success; verify the descriptor and Catalog processing.
- When a task fails after publish, inspect already-created side effects before retrying.

## References

1. [Backstage — Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/) — list of action modules, installing backend modules, and the `/create/actions` page.
2. [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/) — `RepoUrlPicker`, parameters, step inputs, action outputs, and user SCM credentials.
3. [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/) — publishing defaults, default environment, secrets, and `requireScmUserCredentials`.
4. [Backstage — GitHub Scaffolder Module](https://backstage.io/api/next/modules/_backstage_plugin-scaffolder-backend-module-github.html) — `publish:github`, Pull Request, and GitHub actions.
5. [Backstage — GitLab Scaffolder Module](https://backstage.io/api/next/modules/_backstage_plugin-scaffolder-backend-module-gitlab.html) — `publish:gitlab`, Merge Request, and GitLab actions.
6. [Backstage — Azure DevOps Scaffolder Module](https://backstage.io/api/next/modules/_backstage_plugin-scaffolder-backend-module-azure.html) — `publish:azure`, `repoUrl` format, inputs, and outputs.
7. [Backstage — Bitbucket Cloud Scaffolder Module](https://backstage.io/api/next/modules/_backstage_plugin-scaffolder-backend-module-bitbucket-cloud.html) — `publish:bitbucketCloud` and Bitbucket Pipelines actions.
8. [Backstage — Bitbucket Server Scaffolder Module](https://backstage.io/api/next/modules/_backstage_plugin-scaffolder-backend-module-bitbucket-server.html) — `publish:bitbucketServer` and Pull Request actions.
9. [Backstage — Integrations](https://backstage.io/docs/integrations/) — configuring credentials and hosts for SCM providers.
10. [Backstage — RepoUrlPicker Options](https://backstage.io/docs/features/software-templates/ui-options-examples/) — `allowedHosts`, `allowedOwners`, `allowedProjects`, `allowedRepos`, and `requestUserCredentials`.
11. [Backstage — Bitbucket Cloud Integration](https://backstage.io/docs/integrations/bitbucketCloud/locations/) — API tokens, legacy App Passwords, and OAuth credentials.
12. [Backstage — Azure DevOps Publish Action](https://backstage.io/api/next/modules/_backstage_plugin-scaffolder-backend-module-azure.html) — default branch, `sourcePath`, and commit metadata.
