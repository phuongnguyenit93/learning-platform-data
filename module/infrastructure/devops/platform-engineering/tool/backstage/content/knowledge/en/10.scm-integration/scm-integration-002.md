# Configuring GitHub, GitLab, Bitbucket, or Azure DevOps by selected provider

## 1. What is an SCM integration in Backstage?

An SCM (Source Code Management) integration connects Backstage with source control systems such as **GitHub, GitLab, Bitbucket, or Azure DevOps**. Integrations allow Backstage components to recognize repository URLs, read metadata files, fetch documentation contents, call provider APIs, and execute Git operations required for software development workflows.

In the **DEVOPS_BACKSTAGE** module, SCM is a foundational pillar of the developer portal. The Software Catalog reads `catalog-info.yaml` from repositories; Software Templates generate source code and publish new repositories; TechDocs fetches documentation from source repositories; DevOps plugins display links and project information. With proper SCM integration, developers can perform many tasks from the portal while keeping repositories as the source of truth for source code.

Backstage supports multiple providers, though **each provider has its own configuration and credential types**. An organization may pick a single primary platform or configure multiple providers if systems run in parallel. You do not need to declare all four just to complete a portal.

An integration is typically configured at the root of `app-config.yaml`:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Each key under `integrations` configures one provider. Plugins and core features consume this configuration via Backstage's shared integration APIs. See [SCM integrations overview](https://backstage.io/docs/integrations/).

## 2. Distinguishing SCM integration, sign-in, and user permissions

Three mechanisms are frequently confused:

| Mechanism | Configuration/location | Purpose |
| --- | --- | --- |
| **SCM integration** | `integrations.github`, `integrations.gitlab`, `integrations.bitbucketCloud`, `integrations.bitbucketServer`, `integrations.azure` | Enables Backstage to recognize providers/hosts, read repositories, and execute supported operations using the integration's credentials |
| **User authentication** | `auth.providers` and sign-in resolvers in the auth backend | Authenticates users signing into Backstage and maps external identities to Backstage users |
| **Delegated SCM authentication** | `ScmAuthApi` / `ScmIntegrationsApi` in the frontend | Requests appropriate credentials to execute an SCM operation on behalf of the user when supported by the feature |

For example, `integrations.github.token` can allow the backend to read a private repository. That does not automatically configure a GitHub sign-in button. Conversely, configuring GitHub OAuth for sign-in does not automatically grant the backend permission to read every repository or publish source code.

Backstage uses `ScmAuthApi` to authenticate SCM access based on the resource being accessed. This API is used by features such as Scaffolder and Catalog Import. The New Frontend System registers GitHub, GitLab, Azure DevOps, Bitbucket Server, and Bitbucket Cloud providers by default; classic frontend apps may need to register the corresponding API factory. See [Authentication in Backstage](https://backstage.io/docs/auth/) and the [ScmAuthApi](https://backstage.io/api/stable/interfaces/_backstage_integration-react.ScmAuthApi.html) documentation.

When configuring sign-in, the provider must have a suitable sign-in resolver to map the external identity to a Backstage user entity. Do not treat a repository-reading token as a user identity, and do not share a single administrative credential across everyone.

## 3. Preparing configuration and credentials

Before configuring a provider, determine:

1. Whether the provider is GitHub, GitLab, Bitbucket Cloud, Bitbucket Server/Data Center, or Azure DevOps Services/Server.
2. The exact host, such as `github.com`, `gitlab.com`, `bitbucket.org`, `bitbucket.corp.example`, or `dev.azure.com`.
3. What permissions Backstage needs: reading Catalog metadata only, reading organizations/users, creating repositories, pushing commits, or opening pull/merge requests.
4. Which secret manager, environment variable, or managed identity will provide the credential.
5. Which packages/backend modules must be installed to support discovery or repository publishing.

Credentials should have the minimum permissions required for the function. If the portal only needs to read `catalog-info.yaml`, do not grant organization admin or repository deletion permissions. If Software Templates need to create repositories and workflows, grant only the write permissions required by the corresponding actions.

Never write tokens, app passwords, client secrets, or private keys directly into YAML files committed to Git. Use environment variable placeholders or your deployment platform's secret mechanism, such as `${GITHUB_TOKEN}`. Only the backend runtime should read secrets; never place credentials in React components, frontend bundles, template parameters, or logs.

## 4. Configuring GitHub and GitHub Enterprise

### GitHub.com

For GitHub.com, a common configuration is:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Backstage automatically adds a public GitHub provider at startup to support anonymous access. You only need to declare `github.com` when supplying a token or customizing provider configuration. When a token is provided, the integration uses it for the corresponding API/raw requests.

Token scopes depend on purpose:

| Purpose | Permissions/scopes to review |
| --- | --- |
| Read Component metadata from private repositories | `repo` for PATs per the GitHub integration guide |
| Read organization data | `read:org`, `read:user`, `user:email` depending on features used |
| Publish repositories via Software Templates | `repo`; add `workflow` if templates create GitHub Actions workflows |

For GitHub organizations, Backstage also supports GitHub Apps. A GitHub App provides a clearer authorization model and higher rate limits in many scenarios. For large-scale production operations, evaluate a GitHub App instead of a long-lived shared PAT. Scope details and GitHub Apps are described in [GitHub Locations](https://backstage.io/docs/integrations/github/locations/) and [GitHub Apps](https://backstage.io/docs/integrations/github/github-apps/).

### GitHub Enterprise Server

If using GitHub Enterprise, declare the host and corresponding endpoints:

```yaml
integrations:
  github:
    - host: github.corp.example
      apiBaseUrl: https://github.corp.example/api/v3
      rawBaseUrl: https://github.corp.example/raw
      token: ${GITHUB_ENTERPRISE_TOKEN}
```

`host` is the hostname used to match repository URLs. `apiBaseUrl` points to the v3 API; `rawBaseUrl` points to the endpoint for fetching raw contents. For GitHub Enterprise, at least one of these two URLs must be declared; if a token is used, the API base URL takes precedence. Actual endpoints depend on how your organization installed GitHub Enterprise, so verify with your GitHub administrator before deployment.

Multiple entries can be declared under `github` if the portal connects to multiple GitHub Enterprise hosts. Each host requires a token and endpoints matching its respective instance.

## 5. Configuring GitLab.com and self-managed GitLab

The GitLab integration supports both GitLab.com and self-managed GitLab. Basic GitLab.com configuration:

```yaml
integrations:
  gitlab:
    - host: gitlab.com
      token: ${GITLAB_TOKEN}
```

For self-managed GitLab, declare the host and API URL:

```yaml
integrations:
  gitlab:
    - host: gitlab.corp.example
      baseUrl: https://gitlab.corp.example
      apiBaseUrl: https://gitlab.corp.example/api/v4
      token: ${GITLAB_SELF_MANAGED_TOKEN}
```

`host` identifies the GitLab instance; `apiBaseUrl` is the API URL. If `baseUrl` is omitted, Backstage defaults to `https://{host}`. The public GitLab.com provider is added automatically; an entry is only needed when credentials or a private host are required.

Current Backstage documentation notes that a GitLab integration token requires `api`, `read_repository`, and `write_repository` scopes. However, review your actual features and GitLab instance token policies, and create dedicated credentials scoped to the required projects/groups with appropriate expiration. If reading metadata only, do not grant admin or unnecessary write permissions. When publishing is required, verify write permissions for the relevant actions.

The GitLab integration is documented in [GitLab Locations](https://backstage.io/docs/integrations/gitlab/locations/). For self-managed GitLab, verify the API URL, TLS certificates, reverse proxies, and network access from the backend.

## 6. Configuring Bitbucket Cloud

Bitbucket Cloud uses the `bitbucketCloud` key. The recommended approach in current documentation is an API token paired with the account's username/email:

```yaml
integrations:
  bitbucketCloud:
    - username: ${BITBUCKET_CLOUD_USERNAME}
      token: ${BITBUCKET_CLOUD_API_TOKEN}
```

In the API token example, `username` is the email address of the Bitbucket Cloud account. Documentation also describes other credential methods:

```yaml
# Legacy configuration using App Password
integrations:
  bitbucketCloud:
    - username: ${BITBUCKET_USERNAME}
      appPassword: ${BITBUCKET_APP_PASSWORD}
```

Or using OAuth 2.0 client credentials:

```yaml
integrations:
  bitbucketCloud:
    - clientId: ${BITBUCKET_OAUTH_CLIENT_ID}
      clientSecret: ${BITBUCKET_OAUTH_CLIENT_SECRET}
```

Current Backstage documentation recommends API tokens; App Password is a legacy method. An Atlassian Account API key does not replace the credentials supported by this integration. The public Bitbucket Cloud provider is added automatically, so declare an entry only when credentials are needed.

Bitbucket Cloud and Bitbucket Server are two distinct integrations. Misusing `bitbucketServer` for `bitbucket.org` or `bitbucketCloud` for a self-hosted instance will prevent URLs from being handled according to the expected configuration. See [Bitbucket Cloud Locations](https://backstage.io/docs/integrations/bitbucketCloud/locations/).

## 7. Configuring Bitbucket Server or Data Center

For self-managed Bitbucket Server/Data Center, use the `bitbucketServer` key, the instance host, and the API base URL. Using a personal access token:

```yaml
integrations:
  bitbucketServer:
    - host: bitbucket.corp.example
      apiBaseUrl: https://bitbucket.corp.example/rest/api/1.0
      token: ${BITBUCKET_SERVER_TOKEN}
```

If the instance uses Basic Authentication, you can configure username/password:

```yaml
integrations:
  bitbucketServer:
    - host: bitbucket.corp.example
      apiBaseUrl: https://bitbucket.corp.example/rest/api/1.0
      username: ${BITBUCKET_SERVER_USERNAME}
      password: ${BITBUCKET_SERVER_PASSWORD}
```

A token can be used in place of a password via the HTTP access token mechanism supported by Bitbucket Server. Choose one authentication method appropriate for your instance version and policy; do not configure multiple credential types simultaneously unnecessarily.

For self-hosted instances, confirm `apiBaseUrl` includes the right context path if Bitbucket is deployed under a non-root path. Verify internal certificates, proxies, and repository read permissions for the integration's user/token. Official documentation: [Bitbucket Server Locations](https://backstage.io/docs/integrations/bitbucketServer/locations/).

## 8. Configuring Azure DevOps Services and Azure DevOps Server

The Azure DevOps integration uses the `azure` key. For Azure DevOps Services, the common host is `dev.azure.com`. Supported credential mechanisms include service principals, certificates, managed identities, and PATs where still appropriate.

### Service principal with client secret

```yaml
integrations:
  azure:
    - host: dev.azure.com
      credentials:
        - clientId: ${AZURE_CLIENT_ID}
          clientSecret: ${AZURE_CLIENT_SECRET}
          tenantId: ${AZURE_TENANT_ID}
```

The service principal must be granted access to the corresponding Azure DevOps organization/project/repository. `clientId`, `clientSecret`, and `tenantId` come from the authorized Entra ID app registration/service principal.

### Managed identity

If the backend runs on an Azure resource with a managed identity, you can avoid managing client secrets. System-assigned managed identity example:

```yaml
integrations:
  azure:
    - host: dev.azure.com
      credentials:
        - clientId: system-assigned
```

For a user-assigned managed identity, `clientId` is the managed identity's client ID. The identity must still be granted permissions in the Azure DevOps organization.

### Personal Access Token

PATs remain supported in certain scenarios, such as Azure DevOps Server or environments not yet ready to migrate to Entra credentials:

```yaml
integrations:
  azure:
    - host: dev.azure.com
      credentials:
        - organizations:
            - my-org
          personalAccessToken: ${AZURE_DEVOPS_PAT}
```

**Note on PAT lifecycle:** current Azure DevOps integration documentation marks PATs as deprecated for Azure DevOps Services (`dev.azure.com` and `*.visualstudio.com`). Microsoft announced that global PATs will be retired on **2027-01-27**; organization-scoped PATs still work, but Entra ID service principals or managed identities are recommended for production. Backstage may also log warnings when PATs are configured for Azure DevOps Services. PATs remain supported for on-premises Azure DevOps Server.

Microsoft Entra credentials only work with the `dev.azure.com` host. If you are using legacy `*.visualstudio.com` hosts, migrate the integration host and repository URLs to `dev.azure.com` before switching to Entra credentials. For multiple Azure DevOps organizations, separate credential entries can be declared and scoped using the `organizations` field.

Official documentation and updated examples for service principals, managed identities, and PATs are available at [Azure DevOps Locations](https://backstage.io/docs/integrations/azure/locations/).

## 9. Selecting providers and configuring multiple hosts

An organization might use multiple SCM providers—for example, GitHub for new products, GitLab for internal projects, and Azure DevOps for legacy systems. In that case, declare each provider under root `integrations`, ensuring every entry has the exact host and credentials.

Condensed example for two providers:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}

  gitlab:
    - host: gitlab.corp.example
      apiBaseUrl: https://gitlab.corp.example/api/v4
      token: ${GITLAB_TOKEN}
```

Do not declare a single token for all hosts unless the provider and organization intentionally support it. Host mappings must match repository URLs used in `catalog.locations`, `catalog-info.yaml`, TechDocs, and Software Templates.

Provider selection decisions should be based on:

| Criterion | Questions to answer |
| --- | --- |
| Operating systems | Where is source code currently stored? Are there multiple hosts/instances? |
| Authentication | Does the provider support tokens, Apps, OAuth, service principals, or managed identities? |
| Catalog | Does Backstage need to read files from repositories, import manually, or run automatic organization discovery? |
| Scaffolder | Do templates need to create repos, push code, create PRs/MRs, or configure pipelines? |
| Governance | Who owns the credentials, who is allowed to publish, and how is access revoked? |
| Operations | How are rate limits, proxies, TLS, auditing, and rotation managed? |

Configure only the providers your organization actually uses. Redundant configurations increase the number of credentials to maintain and expand the access surface.

## 10. Connecting SCM with Software Catalog

An SCM integration lets the Catalog read descriptors from repositories, but **configuring an integration alone does not automatically bring all repositories into the Catalog**. You must choose an appropriate registration or discovery approach.

### Static locations or manual registration

Example location pointing to `catalog-info.yaml` in GitHub:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/payments-api/blob/main/catalog-info.yaml
      rules:
        - allow: [Component]
```

The URL must match the format supported by the GitHub integration. The backend uses the configured integration to read the contents; the entity is ingested through the Catalog processing pipeline.

### Organization-based discovery

With many repositories, you can use a discovery provider to find `catalog-info.yaml` files across organizations/projects. For example, GitHub discovery requires installing `@backstage/plugin-catalog-backend-module-github`, adding the module to the backend, and configuring `catalog.providers.github`. GitLab and other providers have corresponding discovery guides.

A discovery provider is a separate component and does not appear automatically simply because `integrations.github` is declared. You must install the right package/backend module and configure the schedule, organization, branch, repository filters, and catalog path according to your actual sources.

When using the Catalog, keep `catalog-info.yaml` alongside the source code and let repository-owning teams update metadata via pull/merge requests. This maintains a source of truth and allows reviewing owner/lifecycle changes within standard Git workflows.

## 11. Connecting SCM with Software Templates and Scaffolder

Software Templates typically create new projects, write generated files to a repository, publish the repository, and register the entity in the Catalog. To publish to the selected provider, the backend needs the corresponding action module.

Official action modules include:

| Provider | Scaffolder backend module |
| --- | --- |
| GitHub | `@backstage/plugin-scaffolder-backend-module-github` |
| GitLab | `@backstage/plugin-scaffolder-backend-module-gitlab` |
| Bitbucket Cloud | `@backstage/plugin-scaffolder-backend-module-bitbucket-cloud` |
| Bitbucket Server | `@backstage/plugin-scaffolder-backend-module-bitbucket-server` |
| Azure DevOps | `@backstage/plugin-scaffolder-backend-module-azure` |

In the new backend system, after installing the package, register the module at the backend entrypoint. GitHub example:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-github'));

backend.start();
```

Add only the modules for providers in use. For GitLab, Bitbucket, or Azure DevOps, substitute the corresponding package from the table. Some legacy backend projects register actions via different initialization patterns; follow the backend system and exact version in your repository.

In a Software Template, the corresponding publish action may be `publish:github`, `publish:gitlab`, or the Bitbucket/Azure DevOps actions provided by the module. GitHub example:

```yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: github.com?owner=acme&repo=${{ parameters.name }}
      defaultBranch: main

  - id: register
    name: Register component
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
```

This example illustrates the GitHub flow; input and output fields depend on the action/module version and credential permissions. Do not copy GitHub's `repoUrl` format verbatim to other providers. Use the official action reference of the installed module.

Scaffolder requires suitable credentials to publish. Depending on configuration, an action may use the backend's integration credential or a user-delegated credential. If requiring SCM user credentials for mutation actions is enabled in supported Backstage versions, prepare the credential retrieval flow and inform users clearly before running templates.

## 12. Frontend APIs for SCM and Catalog Import

Frontend plugins typically require two capabilities:

- `ScmIntegrationsApi` to identify which provider a URL belongs to and apply the corresponding configuration.
- `ScmAuthApi` to request credentials matching the SCM resource when an operation needs delegated user access.

In classic frontend apps, the default API factory can be registered via `ScmAuth.createDefaultApiFactory()` from `@backstage/integration-react`. The New Frontend System registers supported providers by default. If your organization permits only a specific subset of providers, you can create a custom `ScmAuthApi` containing only those providers per the authentication documentation.

Example importing the API helper in a classic app:

```ts
import {
  ScmAuth,
} from '@backstage/integration-react';

export const scmAuthApiFactory = ScmAuth.createDefaultApiFactory();
```

This is only a snippet showing the API; where the factory is registered depends on your `apis.ts` structure and frontend system. Do not register a duplicate factory over one already automatically created by the new frontend system.

Catalog Import uses the SCM integration to accept URLs and read descriptors from repositories. Users can pick a repository or metadata path, though the backend still requires repository read access and the Catalog must allow the corresponding entity kind. A successful login does not guarantee a user has permission to read every private repository.

## 13. Validating configuration and provider connectivity

After declaring an integration, verify layer by layer rather than just inspecting YAML syntax:

1. **Config validation:** confirm keys and structure match the provider schema in your current Backstage version.
2. **Credential presence:** confirm environment variables/secrets are provided to the backend without printing values to logs.
3. **Network and TLS:** confirm the backend can reach the SCM host, API endpoint, proxy, and certificates.
4. **Read test:** try reading a repository and `catalog-info.yaml` file that the credential is allowed to access.
5. **Catalog ingestion:** register a location or enable a discovery provider; verify the entity appears with no ingestion errors.
6. **Write test:** if using Software Templates, run a test template to create a repository/PR in a sandbox project.
7. **Permission test:** confirm unauthorized users cannot publish or act out of scope.
8. **Rotation test:** perform a test credential rotation, update the secret, and verify the backend continues operating.

You can use the Backstage CLI config checker if your repository has an appropriate script:

```bash
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
```

This example reflects the current CLI; flags and scripts must align with the version pinned in your repository. The config checker validates configuration structure and schema, but does not replace verifying credentials, networking, repository permissions, or actual publishing actions.

### Common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Repository URL not recognized | Wrong hostname or mismatched provider key | Check the host in the URL and `integrations` |
| GitHub/GitLab returns `401` | Token missing, incorrect, expired, or secret not injected | Check secret presence and credential rotation |
| Provider returns `403` | Valid token but missing scope/project permission | Grant the minimum permissions required for the task |
| Private repository unreadable | Backend lacks integration credential or wrong URL format | Check the integration reader, host, and URL format |
| Catalog does not show entity | Missing location/discovery registration or invalid descriptor | Check Catalog provider, location, and ingestion errors |
| Scaffolder reports missing publish action | Provider action module not installed/registered | Check dependencies and backend registration |
| Publish creates repo but push fails | Credential lacks write permission or blocked by branch policy | Check token scopes, repository permissions, and branch rules |
| Frontend prompts for auth while backend can read | Delegated user auth and backend integration tokens are separate mechanisms | Check `ScmAuthApi` and the action's credential flow |
| Self-hosted provider TLS error | Internal CA not trusted or wrong endpoint | Configure trust store/proxy per deployment standards |
| Rate limit | Shared PAT or app credential making too many requests | Evaluate GitHub App, per-workload credentials, and caching/schedules |

## 14. Security and operations for SCM integrations

SCM credentials can often read source code or create repositories, so manage them like secrets that impact the software supply chain:

- Create dedicated credentials for Backstage rather than using employee personal tokens.
- Grant the smallest scope/project access covering Catalog reads, org imports, or Scaffolder publishing.
- Prefer GitHub Apps for large GitHub organizations; prefer Entra service principals/managed identities for production Azure DevOps Services.
- Use a secret manager or workload identity; never commit tokens to `app-config.yaml`, template YAML, `catalog-info.yaml`, or documentation.
- Separate read-only credentials from write-capable credentials where architecture permits.
- Restrict who can execute Software Templates that create repositories and who can edit template publish actions.
- Monitor SCM provider and Backstage audit logs; never log Authorization headers, tokens, or private keys in application logs.
- Maintain a revoke/rotate process for personnel changes, credential expiration, or suspected leaks.
- Enforce branch protection, repository visibility, and workflow creation permissions so templates cannot publish code violating policy.
- Use sandbox projects/organizations to test publish actions before granting production permissions.

For Azure DevOps Services, prioritize Entra ID credentials because PATs are on a deprecation path; for Bitbucket Cloud, prioritize API tokens over legacy App Passwords. For all providers, valid credentials do not replace Backstage user authorization checks and repository policies.

## 15. Hands-on lab: integrating an SCM provider

Select the provider used by your organization and practice in a test repository:

1. Identify the host and service type: SaaS or self-hosted; record the API endpoint and sample repository URL.
2. Create a dedicated credential for Backstage with read access to the test repository; only grant write access if testing Scaffolder.
3. Store the credential in a secret manager or backend runtime environment; declare the corresponding placeholder in `app-config.yaml`.
4. Configure the correct integration key and provider-specific fields such as `host`, `apiBaseUrl`, `rawBaseUrl`, `username`, or `credentials`.
5. Run config check and start the backend; confirm there are no parse errors or missing secrets.
6. Add a test `catalog-info.yaml` to the Catalog via location/import; verify the entity is ingested.
7. If discovery is needed, install the corresponding provider module and configure organization/project, path, filters, and schedule.
8. If publishing is needed, install the provider's Scaffolder action module, create a test template, and publish to a sandbox repository.
9. Test frontend SCM APIs/credential flows if Catalog Import or templates require delegated auth.
10. Revoke the test credential, test rotation, and confirm logs contain no secrets.

Record results:

| Item | Value to record |
| --- | --- |
| Provider/host | ... |
| Integration key | ... |
| Authentication method | ... |
| Granted scopes/permissions | ... |
| Catalog read test | PASS / FAIL |
| Discovery (if used) | PASS / FAIL / N/A |
| Scaffolder publish (if used) | PASS / FAIL / N/A |
| Credential rotation | PASS / FAIL |
| Secret exposure check | PASS / FAIL |

## 16. Checklist and completion criteria

Before moving an SCM integration to production, confirm:

- [ ] Selected the right provider and host; distinguished Bitbucket Cloud from Bitbucket Server and Azure DevOps Services from Server.
- [ ] Provider configuration resides under root `integrations` in the `app-config.yaml` loaded by the backend.
- [ ] Provider-specific fields match the schema and current Backstage version.
- [ ] Credentials are supplied via a secret mechanism and do not appear in source code, frontend bundles, or logs.
- [ ] Tokens/apps/identities have minimum permissions for Catalog reads, organization imports, or publish actions.
- [ ] SCM integration is distinguished from auth provider sign-in and delegated user credentials.
- [ ] Catalog locations/discovery are configured separately; do not assume the integration automatically ingests all repositories.
- [ ] Scaffolder backend has installed and registered action modules for providers requiring publish.
- [ ] Frontend `ScmAuthApi`/`ScmIntegrationsApi` are registered appropriately for the frontend system.
- [ ] Tested reads, writes, permissions, TLS/networking, and credential rotation in a sandbox environment.
- [ ] Auditing, revocation, and credential rotation processes are in place.
- [ ] For Azure DevOps Services, there is a plan to migrate from PATs to Entra credentials; for Bitbucket Cloud, API tokens are preferred over legacy App Passwords.

Learners complete the topic **SCM Integration — Configuring GitHub, GitLab, Bitbucket, or Azure DevOps by selected provider** when they can select the right provider, configure credentials and hosts, connect the Catalog to read repositories, integrate Scaffolder publish actions, and clearly distinguish backend permissions from user identities. This forms the foundation for **DEVOPS_BACKSTAGE** to connect source code, ownership metadata, Software Templates, and TechDocs into a controlled self-service workflow.

## References

- [Backstage Integrations — Overview](https://backstage.io/docs/integrations/)
- [GitHub Locations](https://backstage.io/docs/integrations/github/locations/)
- [GitLab Locations](https://backstage.io/docs/integrations/gitlab/locations/)
- [Bitbucket Cloud Locations](https://backstage.io/docs/integrations/bitbucketCloud/locations/)
- [Bitbucket Server Locations](https://backstage.io/docs/integrations/bitbucketServer/locations/)
- [Azure DevOps Locations](https://backstage.io/docs/integrations/azure/locations/)
- [Authentication in Backstage](https://backstage.io/docs/auth/)
- [Software Template Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [Software Template Configuration](https://backstage.io/docs/next/features/software-templates/configuration/)
- [Software Catalog](https://backstage.io/docs/features/software-catalog/)
