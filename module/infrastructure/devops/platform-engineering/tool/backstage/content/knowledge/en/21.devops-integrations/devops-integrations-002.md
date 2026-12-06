# Displaying Builds and Pipelines via a Selected CI Plugin

> **Chapter: DevOps Integrations.** In **DEVOPS_BACKSTAGE**, a Software Catalog entity page can display builds and pipelines from the CI system your team operates. A CI plugin connects an entity to a repository or build definition, queries run statuses, and presents execution history and details directly inside Backstage. This lesson guides you through choosing the right plugin, configuring a GitHub Actions example, comparing it with Azure Pipelines and Jenkins, and governing credentials, annotations, and operational permissions.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish between a CI provider, CI frontend plugin, backend integration, and entity annotation.
2. Select a plugin based on CI platform, required display capabilities, maintenance status, and Backstage frontend system.
3. Link a Component in the Catalog to a CI repository or build definition.
4. Configure GitHub OAuth and install the GitHub Actions plugin.
5. Add a CI/CD or GitHub Actions tab to an entity page in both the legacy and new frontend systems.
6. Display workflow runs, statuses, branches, commits, jobs, steps, and logs.
7. Configure Azure Pipelines or Jenkins using each plugin's specific annotations.
8. Handle monorepos, multiple repositories, and multiple CI instances.
9. Protect OAuth credentials, API tokens, and workflow retry permissions.
10. Verify that build data is bound to the right entity and diagnose integration errors.

## 2. The CI Integration Model in Backstage

A CI integration typically consists of four parts:

1. **CI provider:** GitHub Actions, Azure Pipelines, Jenkins, or another build system. This is where workflows actually run.
2. **Backstage plugin:** a frontend component displaying build information, plus a backend module if the plugin queries the provider through the server.
3. **Entity annotation:** metadata telling the plugin which repository, project, or job at the CI provider corresponds to the entity.
4. **Credentials and access policy:** authentication details allowing the plugin to read build data or perform supported actions.

```mermaid
flowchart LR
  DEV["Developer"] --> PORTAL["Backstage Entity Page"]
  PORTAL --> PLUGIN["CI Plugin UI"]
  PLUGIN -->|Entity annotations| CATALOG["Software Catalog"]
  PLUGIN -->|Authenticated request| BACKEND["Backstage Backend / Auth Provider"]
  BACKEND -->|Provider API| CI["GitHub Actions / Azure Pipelines / Jenkins"]
  CI --> RUNS["Workflow runs, builds, jobs, logs"]
  RUNS --> BACKEND
  BACKEND --> PLUGIN
  CI -->|Status and commit| SCM["Source repository"]
```

The Catalog stores the relationship between a Component and a repository/CI job. The plugin uses that metadata to fetch data from the provider. The CI provider remains the source of truth for run statuses, logs, and build results.

### 2.1 Information That Can Be Displayed

Depending on the plugin, the entity page can display:

- Build status: success, failure, cancelled, queued, or running.
- Workflow/pipeline name and run number.
- Branch, commit SHA, commit message, and triggering user.
- Start time, duration, and link to the CI provider.
- Jobs belonging to a workflow run.
- Job steps and logs.
- Multi-run history and pagination.
- Actions to retry or open the run in the CI provider if supported by the plugin.

Not every plugin provides all of the fields above. Read the plugin's feature list, limitations, and release status before designing the UI.

### 2.2 Build Status Is Not Deployment Health

A passing pipeline only proves that the steps reported by the pipeline completed. It does not by itself prove that the workload is healthy in production.

For example:

- Build and unit tests pass, but deployment has not run yet.
- The deployment pipeline succeeds, but the Pod crashes afterward.
- The build ran on a feature branch, not the version running in production.
- The workflow was cancelled midway or ran only a subset of jobs.

If you need post-deploy health, combine the CI plugin with Kubernetes, Argo CD, monitoring, or an appropriate deployment plugin. Do not use a CI checkmark as a substitute for runtime operational health.

## 3. Selecting the Right CI Plugin

Start by identifying which CI platform is your team's source of truth. Choose a plugin whose annotations match your repository/job model and whose packages are maintained for your Backstage version.

| CI provider | Reference plugin | Entity linking metadata | Key characteristics |
|---|---|---|---|
| GitHub Actions | `@backstage-community/plugin-github-actions` | `github.com/project-slug: owner/repository` | Workflow runs, jobs, steps, logs, retry; uses GitHub OAuth |
| Azure Pipelines | `@backstage-community/plugin-azure-devops` | `dev.azure.com/project-repo`, optionally `dev.azure.com/build-definition` | Has backend integration; supports pipeline builds and some Azure Repos views |
| Jenkins | `@backstage-community/plugin-jenkins` and `@backstage-community/plugin-jenkins-backend` | `jenkins.io/job-full-name` | Separate frontend/backend; plugin currently marked Alpha |
| CircleCI, Buildkite, and GitLab CI | Search for an appropriate plugin in the Backstage Plugin Directory | Plugin-dependent | Verify package, annotations, provider auth, release status, and compatibility |

The plugin catalog and each project's README can change over time. Do not copy annotations from one provider to another; an annotation is a contract read by a specific plugin to locate builds.

### 3.1 Plugin Selection Checklist

Before installing, verify:

- The CI provider and how repositories/projects/jobs are organized.
- That the plugin supports your running Backstage version.
- Whether the plugin supports the new frontend system, old frontend system, or both.
- Whether a frontend package, backend package, or both are required.
- Exact annotations and how monorepos are handled.
- Whether credentials require OAuth, PAT, service account, or API token.
- Whether the plugin integrates with the permission framework, supports retries, or performs write actions.
- Whether the plugin is Stable, Beta, Alpha, or unmaintained.
- Whether it supports GitHub Enterprise, Azure DevOps Server, or multiple Jenkins instances.

Do not install multiple plugins simultaneously just to experiment. Pick one provider as the primary source for an entity, then expand when a clear need arises.

## 4. Primary Example: Displaying GitHub Actions

The Backstage Community GitHub Actions plugin displays workflow runs for the repository linked to an entity. The plugin can render a table or card view, open run details, show job/step logs, and retry runs.

The plugin currently requires Backstage UI (BUI); BUI has been integrated into Backstage since version 1.41.0. Verify that your organization's app has the corresponding UI layer enabled.

### 4.1 Creating a GitHub OAuth App

In your GitHub Organization, create an OAuth App for Backstage and set the Authorization callback URL to your backend URL:

```text
https://backstage.example.com/api/auth/github/handler/frame
```

For local development, the callback can use `http://localhost:7007/api/auth/github/handler/frame`. In production, replace it with the actual base URL of your Backstage backend.

Retrieve the Client ID and Client Secret. Store them in your deployment environment's secret/environment store, for example:

```text
AUTH_GITHUB_CLIENT_ID
AUTH_GITHUB_CLIENT_SECRET
```

Never commit secrets to a repository or place them in `catalog-info.yaml`.

Configure the auth provider in `app-config.yaml`:

```yaml
auth:
  providers:
    github:
      development:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
```

The `development` profile name is an example for development environment configuration; production configuration must use the profile and callback URL matching your deployment. If Backstage already uses GitHub sign-in, the provider may already exist. If not, install the GitHub auth backend module per the Backstage Auth Provider documentation and register the module in the backend.

The account or organization owning the OAuth App determines which repositories the app can access. Use an organization-approved OAuth App, review your GitHub Organization's OAuth policies, and grant only the read scopes needed to display builds.

### 4.2 Installing the Frontend Plugin

From the Backstage root directory:

```bash
yarn --cwd packages/app add @backstage-community/plugin-github-actions
```

If the GitHub provider is not yet installed on the backend:

```bash
yarn --cwd packages/backend add @backstage/plugin-auth-backend-module-github-provider
```

Register the auth provider module in the backend if not already present:

```ts
backend.add(
  import('@backstage/plugin-auth-backend-module-github-provider'),
);
```

Installing the auth provider complements the GitHub authentication configuration. The GitHub Actions plugin uses the OAuth provider to obtain API access; never place the GitHub Client Secret in frontend code.

### 4.3 Linking a Component to a GitHub Repository

In the Component's `catalog-info.yaml`, add the `github.com/project-slug` annotation with `owner/repository`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  namespace: default
  name: payments-service
  description: Payment processing service
  annotations:
    github.com/project-slug: acme/payments-service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

The value `acme/payments-service` must match the exact owner and repository on GitHub. This annotation links the entity to the repository so the plugin can find workflow runs. It is not a GitHub token and does not grant permissions to users.

After updating the descriptor, ensure the entity is registered or refreshed in the Catalog. Verify that the annotation appears in the entity's metadata.

### 4.4 Adding the Tab for the Old Frontend System

In the old frontend system, add the component to `EntityPage.tsx`:

```tsx
import {
  EntityGithubActionsContent,
  isGithubActionsAvailable,
} from '@backstage-community/plugin-github-actions';

const serviceEntityPage = (
  <EntityLayout>
    {/* Other tabs */}
    <EntityLayout.Route
      path="/github-actions"
      title="GitHub Actions"
      if={isGithubActionsAvailable}
    >
      <EntityGithubActionsContent />
    </EntityLayout.Route>
  </EntityLayout>
);
```

`isGithubActionsAvailable` checks whether the entity has the annotation required by the plugin. As a result, the tab only appears for entities linked to a repository.

You can render a card view instead of the table view:

```tsx
<EntityGithubActionsContent view="cards" />
```

Use the table view when comparing many runs; use the card view when you want a compact layout and quick branch selection.

### 4.5 Enabling the Plugin in the New Frontend System

If your Backstage app uses the new frontend system, import the alpha export and add the plugin to `features`:

```tsx
import githubActionsPlugin from
  '@backstage-community/plugin-github-actions/alpha';

export const app = createApp({
  features: [
    // Other plugins
    githubActionsPlugin,
  ],
});
```

Do not add both the old frontend route and the new frontend feature for the same plugin simultaneously. Choose the wiring approach that matches your current app architecture.

### 4.6 GitHub Enterprise or Self-Hosted GitHub

For GitHub Enterprise Server, configure the host and API base URL in `app-config.yaml`:

```yaml
integrations:
  github:
    - host: github.example.com
      apiBaseUrl: https://github.example.com/api/v3
```

The `host` value must match the host of the source location and repository. `apiBaseUrl` must point to the GitHub Enterprise instance's API endpoint. Verify TLS certificates, DNS, and network routing from the Backstage backend to GitHub Enterprise.

### 4.7 Data Displayed on the Entity Page

Once installed and linked to the entity, the plugin can display:

- A list of recent workflow runs.
- Status and branch for each run.
- Commit information and execution timing.
- Job details for a run.
- Step logs to diagnose failure causes.
- A link to open the run in GitHub.
- Run retry if allowed by the plugin version and credentials.

The GitHub Actions plugin currently has a documented limit of up to 100 apps per OAuth client/token pair. For large organizations, check this limit alongside GitHub API rate limits.

## 5. Integrating Azure Pipelines

If your primary CI is Azure DevOps, use `@backstage-community/plugin-azure-devops`. The plugin supports Azure Pipelines builds, Azure Repos pull requests, Git tags, and READMEs. You must configure the Azure DevOps backend before adding the frontend.

### 5.1 Linking an Entity to a Project/Repository

Basic annotation:

```yaml
metadata:
  annotations:
    dev.azure.com/project-repo: payments-platform/payments-service
```

Here, `payments-platform` is the Team Project and `payments-service` is the repository inside that Team Project.

To specify a particular build definition—especially when a monorepo has multiple entities or pipelines—add:

```yaml
metadata:
  annotations:
    dev.azure.com/project-repo: payments-platform/payments-service
    dev.azure.com/build-definition: payments-ci
```

If the pipeline resides in a different project from the source repository, you may need the `dev.azure.com/project` annotation to identify the project containing the build.

### 5.2 Installing the Frontend and Displaying Pipelines

Install the package:

```bash
yarn --cwd packages/app add @backstage-community/plugin-azure-devops
```

Add the content component to the CI/CD section of the entity page:

```tsx
import {
  EntityAzurePipelinesContent,
  isAzureDevOpsAvailable,
} from '@backstage-community/plugin-azure-devops';

const cicdContent = (
  <EntitySwitch>
    <EntitySwitch.Case if={isAzureDevOpsAvailable}>
      <EntityAzurePipelinesContent defaultLimit={25} />
    </EntitySwitch.Case>
  </EntitySwitch>
);
```

The plugin has separate backend packages; install and configure the backend according to the README for your exact version. For the new frontend system, use the alpha export provided by your installed plugin version.

## 6. Integrating Jenkins

Jenkins fits organizations operating Jenkins controllers that want per-Component build visibility. The community plugin currently splits frontend and backend into two packages, and its README marks the plugin as Alpha.

### 6.1 Installing the Backend

```bash
yarn --cwd packages/backend add @backstage-community/plugin-jenkins-backend
```

Register the plugin in the backend:

```ts
backend.add(
  import('@backstage-community/plugin-jenkins-backend'),
);
```

The backend plugin locates the Jenkins instance and job matching the entity, calls the Jenkins API, and serves the data to the frontend.

### 6.2 Configuring Jenkins Credentials

Example of a single Jenkins instance:

```yaml
jenkins:
  baseUrl: https://jenkins.example.com
  username: backstage-bot
  apiKey: ${JENKINS_API_KEY}
  projectCountLimit: 50
```

Use a dedicated service account with the required build/job read permissions. Read the API key from a secret store or environment variable. Never store API keys directly in source control.

If you have multiple Jenkins controllers, configure `jenkins.instances` with distinct instance names and reference that instance in the entity annotation. Check `allowedBaseUrlOverrideRegex` if allowing entity metadata to override the base URL; do not allow arbitrary URLs, as doing so can introduce SSRF or leak credentials to untrusted hosts.

### 6.3 Linking an Entity to a Jenkins Job

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
  annotations:
    jenkins.io/job-full-name: payments/payments-service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

`jenkins.io/job-full-name` is the annotation currently recommended by the plugin README. The older `jenkins.io/github-folder` annotation is kept for compatibility but has been superseded by the new key.

### 6.4 Installing the Frontend and Displaying Data

```bash
yarn --cwd packages/app add @backstage-community/plugin-jenkins
```

In the old frontend system, add `EntityJenkinsContent` to the CI/CD tab and `EntityLatestJenkinsRunCard` to the overview page:

```tsx
import {
  EntityJenkinsContent,
  EntityLatestJenkinsRunCard,
  isJenkinsAvailable,
} from '@backstage-community/plugin-jenkins';

const cicdTab = (
  <EntitySwitch>
    <EntitySwitch.Case if={isJenkinsAvailable}>
      <EntityJenkinsContent />
    </EntitySwitch.Case>
  </EntitySwitch>
);

const latestBuildCard = (
  <EntitySwitch>
    <EntitySwitch.Case if={isJenkinsAvailable}>
      <EntityLatestJenkinsRunCard
        branch="main,master"
        variant="gridItem"
      />
    </EntitySwitch.Case>
  </EntitySwitch>
);
```

For the new frontend system, use the alpha export and extensions documented in the installed version's README. Because the plugin is still Alpha, evaluate its suitability for production requirements and review API changes before upgrading.

## 7. Monorepos and Multiple Pipelines per Entity

A single repository can contain multiple Components. For example:

```text
platform/
├── services/
│   ├── payments/
│   └── orders/
└── .github/
    └── workflows/
        ├── payments-ci.yml
        └── orders-ci.yml
```

The GitHub Actions annotation `github.com/project-slug` identifies the repository. If multiple entities point to the same repository, the plugin may query workflow runs for that same repository; this annotation does not by itself identify a separate workflow file per Component.

To avoid showing misleading context:

- Standardize workflow naming by service.
- Establish clear workflow filter/branch conventions.
- Verify plugin-returned data against the entity's source location.
- If you need exact differentiation by workflow path or subdirectory, verify whether the plugin supports such filtering or requires a custom integration.
- Do not assume a repository-level annotation can isolate pipelines across multiple Components.

For Azure DevOps, the plugin provides `dev.azure.com/build-definition` to pinpoint an entity's build definition. For Jenkins, the full job name annotation points to a specific job/folder.

### 7.1 Multiple CI Jobs for One Entity

If a Component has multiple independent pipelines (build, security scan, release), choose a representation supported by your plugin:

- Use a plugin capable of attaching multiple jobs/definitions.
- Structure pipelines into multiple jobs that the plugin can group within one run.
- Build a custom card displaying status links if the plugin does not support multiple jobs.
- Document primary and secondary pipelines clearly in metadata.

Never define duplicate annotation keys in YAML. If the plugin only supports a single repository or job reference, select a primary source or extend the plugin.

## 8. Credentials, Access Control, and Operational Safety

CI plugins often read sensitive data at the repository/build-log level. Some plugins also allow retrying runs. Permissions must match the data and operations exposed by the portal.

### 8.1 Credential Management

- Store OAuth Client Secrets, Jenkins API keys, and Azure credentials in a secret store or environment variables.
- Use a dedicated service account for the Backstage integration.
- Grant least-privilege permissions per repository, project, and operation.
- Prefer credentials that can be rotated and revoked.
- Never place tokens in entity annotations, labels, public template parameters, or frontend bundles.
- Never log `Authorization` headers or tokens in application logs.
- Separate credentials across development, staging, and production.

A GitHub OAuth App should belong to the organization managing the repositories. For Jenkins, use a bot account's API key. For Azure DevOps, use the auth mechanism supported by the backend plugin and grant only the required pipeline/repository read permissions.

### 8.2 Read Access vs. Retry Permissions

A user may be allowed to view build history without being allowed to retry pipelines. Retrying can trigger workflows, consume runners, deploy code, or alter system state.

If a plugin exposes a retry action:

- Verify whether the plugin integrates with the permission framework for that operation.
- Restrict permissions by entity owner/team or appropriate role.
- Enforce authorization on the backend before sending commands to the CI provider.
- Audit actor, entity, workflow/run ID, timestamp, and outcome.
- Keep links to the CI provider so users can inspect detailed logs when needed.
- Never rely on hiding a button in the frontend as the sole protection mechanism.

Even for read-only status plugins, review read permissions because logs can contain internal details. Inspect provider access controls and how the plugin distributes data across backend and frontend.

### 8.3 Build Logs and Sensitive Information

Build logs can occasionally contain internal URLs, package names, environment details, or accidentally printed data. Be sure to:

- Enable secret masking at the CI provider.
- Prevent pipelines from printing environment variables or tokens.
- Verify log read permissions at the provider.
- Do not cache logs longer than allowed by policy.
- Consider restricting the plugin tab to appropriate entity/user groups.
- Rely on the provider's audit and retention policies.

## 9. Verifying Build Data on the Entity Page

After installing the plugin, verify layer by layer:

1. **Catalog:** entity has the correct annotation without a wrong owner/repository/project/job.
2. **Frontend:** plugin is installed and the route/extension appears.
3. **Availability check:** `isGithubActionsAvailable`, `isAzureDevOpsAvailable`, or `isJenkinsAvailable` returns the expected result based on the annotation.
4. **Authentication:** OAuth/provider/backend credentials work.
5. **Provider access:** Backstage can read the repository, job, or build definition.
6. **Build data:** workflow runs show the right branch, commit, status, and timestamps.
7. **Details:** open a run and check jobs, steps, and logs.
8. **External link:** link opens the exact run in the provider.
9. **Permission:** unauthorized users cannot read restricted data or trigger retries.
10. **Freshness:** displayed status is sufficiently up to date compared to the CI provider.

Compare an in-progress run, a successful run, and a failed run. This helps catch status-mapping bugs or wrong-repository bindings early.

## 10. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| CI/CD tab not visible | Frontend plugin not installed or extension/route not added | Check packages and EntityPage/App features |
| Tab missing for a specific entity | Missing annotation or wrong key | Compare `catalog-info.yaml` against plugin README |
| GitHub Actions shows no runs | Wrong owner/repo in `github.com/project-slug` or OAuth cannot read repo | Check slug and organization OAuth approval |
| GitHub OAuth callback error | Callback URL does not match backend URL | Update callback URL to match the environment |
| GitHub Enterprise fails to connect | Missing `host`/`apiBaseUrl` or backend lacks network route | Configure integration and verify DNS/TLS |
| Azure Pipelines shows no builds | Missing `project-repo` or wrong build definition | Check Team Project, repo, and annotations |
| Jenkins returns 401 | Wrong username/API key or bot lacks permissions | Rotate key and grant required read permissions |
| Jenkins cannot find job | Incorrect job full name/folder path | Use `jenkins.io/job-full-name` with exact path |
| Monorepo entity shows runs from other services | Plugin maps only at repository level | Check workflow filters or use dedicated annotation/build definition if supported |
| Stale build status | Provider API rate limit, caching, or failed requests | Check backend logs, API quota, and refresh |
| Run shows up but logs fail to load | Credential lacks log read scope or plugin cannot fetch job details | Check provider scopes/permissions |
| Retry fails | User/plugin lacks write permission or provider rejects request | Check retry permissions and provider policies |
| Type/module error when building app | Package version incompatible with Backstage | Check peer dependencies and release notes |
| New frontend system does not show plugin | Feature not added or wrong alpha export | Follow the README for your plugin version |
| Wrong annotation used across providers | Copied metadata from another plugin | Verify each plugin's specific annotation key and schema |

## 11. Guided Lab: Displaying the Payments Service Pipeline

### Context

DEVOPS_BACKSTAGE has a `payments-service` Component in the Catalog. The `acme/payments-service` repository uses GitHub Actions to run tests, build containers, and deploy to staging. The goal is to display pipeline status directly on the entity page.

### Part A — Linking the Catalog

1. Open `catalog-info.yaml` for Payments Service.
2. Add `github.com/project-slug: acme/payments-service`.
3. Ensure the entity has an appropriate owner and system.
4. Commit the descriptor and refresh the entity in the Catalog.
5. Open metadata and verify the annotation.

### Part B — Configuring OAuth

1. Create a GitHub OAuth App in the organization.
2. Set the callback URL to `/api/auth/github/handler/frame` on the Backstage backend.
3. Save the Client ID/Secret into your secret store.
4. Configure the GitHub auth provider.
5. Verify that the organization has approved the OAuth App and repository access.

### Part C — Installing the Plugin and Wiring the UI

1. Install `@backstage-community/plugin-github-actions`.
2. If needed, install and register the GitHub auth provider backend module.
3. Add `EntityGithubActionsContent` to the entity page or enable `githubActionsPlugin` in the new frontend system.
4. Verify the availability condition.
5. Start the frontend app and backend.

### Part D — Verifying the Workflow

1. Open the `payments-service` entity.
2. Open the GitHub Actions tab.
3. Confirm the runs belong to the right repository.
4. Open a successful run and inspect jobs/steps.
5. Open a failed run and inspect logs.
6. Follow the external link to compare with GitHub.
7. Only test retry on a test/staging run when the user has permission and process allows it.

### Part E — Testing Permissions and Mapping

| Scenario | Expected result |
|---|---|
| Entity has valid slug | Displays workflow runs for the corresponding repo |
| Entity missing annotation | Tab does not appear when using availability check |
| OAuth not authorized for repo | Plugin cannot read data for that repository |
| Successful run | Success status and link to the exact run |
| Failed run | Job/step/log details can be opened if credentials allow |
| User lacks retry permission | Cannot trigger retry via backend/provider |
| Two entities share the same repository slug | Risk of both seeing repo runs; requires clear monorepo design |
| Repository changed | Update annotation and verify new data |

### Completion Criteria

- Able to select a plugin matching the current CI provider.
- Understand the roles of frontend, backend, annotations, and credentials.
- Entity is linked to the right repository or build definition.
- Plugin displays build status and run history.
- Able to inspect run, job, step, or log details as supported by the plugin.
- OAuth/API credentials are protected and rotatable.
- New/old frontend wiring is configured properly.
- Monorepo mapping does not mix pipelines across entities.
- Read and retry permissions are controlled.
- Understand how build status differs from runtime deployment health.

### Self-Check Questions

1. How does a CI provider differ from a Backstage CI plugin?
2. Why must entity annotations match the exact repository/project/job?
3. What value does `github.com/project-slug` represent?
4. Why does the GitHub Actions plugin need an OAuth App?
5. Why should OAuth Client Secrets never be placed in the frontend?
6. Which annotations does Azure Pipelines need to identify a build definition?
7. What target does `jenkins.io/job-full-name` look up?
8. Why should an Alpha Jenkins plugin be evaluated carefully before production?
9. Why might two Components in a monorepo see the same workflow runs?
10. Does a passing build prove a service is healthy?
11. Why is permission to view build logs different from permission to retry a run?
12. When a plugin does not show runs, which layers should you check?

## 12. References

- [Backstage Community — GitHub Actions Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/github/plugins/github-actions)
- [Backstage Community — Azure DevOps Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/azure-devops/plugins/azure-devops)
- [Backstage Community — Jenkins Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/jenkins/plugins/jenkins)
- [Backstage Community — Jenkins Backend Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/jenkins/plugins/jenkins-backend)
- [Backstage — Software Catalog Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
- [Backstage — Auth Provider Configuration](https://backstage.io/docs/auth/)
- [Backstage — GitHub Auth Provider](https://backstage.io/docs/auth/github/provider/)
- [Backstage Plugin Directory — CI/CD](https://backstage.io/plugins/)

> **Version note:** Packages, annotations, frontend exports, backend modules, and permission behaviors vary across plugin releases. The GitHub Actions, Azure DevOps, and Jenkins examples here are based on current Community Plugin documentation; the Jenkins plugin is marked Alpha. Always check the README and peer dependencies for your installed version before upgrading. This lesson focuses on displaying builds/pipelines; a specialist Content QA pass has not yet been performed.
