# Role of integrations in reading sources and publishing content

> **Chapter: SCM Integration.** In **DEVOPS_BACKSTAGE**, Backstage connects to GitHub, GitLab, Bitbucket, and Azure DevOps to read descriptors, fetch documentation, discover repositories, and publish source code from Software Templates. SCM integrations provide connection configurations and shared access mechanisms for multiple plugins. Understanding their role helps design secure read/write flows, distinguish backend credentials from user sign-in, and avoid confusing integrations with plugins that perform business logic.

## 1. Learning objectives

After this lesson, you can:

1. Explain what an SCM integration provides to Backstage and where it is configured.
2. Distinguish between an integration, URL Reader, Catalog location/discovery provider, Scaffolder action, and authentication provider.
3. Describe the flow of how Backstage reads `catalog-info.yaml` or a source tree from Git.
4. Use URL Reader in a backend plugin to read files, directories, or search files using globs.
5. Explain how Software Templates use integrations and provider-specific actions to create repositories or pull/merge requests.
6. Describe how TechDocs fetches sources from SCM and publishes output to storage.
7. Separate read and write permissions, and manage tokens, GitHub Apps, host allowlists, and secrets.
8. Diagnose errors related to credentials, URLs, providers, publishing actions, TechDocs generators, and storage.

## 2. What problem does SCM integration solve?

Backstage frequently needs to access repositories across various features:

- **Software Catalog:** reads `catalog-info.yaml` from Git repositories or retrieves metadata from an SCM provider.
- **Catalog Import:** allows users to enter a repository/descriptor URL and preview an entity before registering it.
- **Software Templates / Scaffolder:** fetches skeleton sources, creates new repositories, pushes code, or opens pull/merge requests.
- **TechDocs:** downloads Markdown sources, `mkdocs.yml`, and the `docs/` directory to build documentation.
- **Custom backend plugins:** read configuration files, manifests, or source trees from a Git provider.
- **SCM plugins:** display repositories, pull requests, commits, or source-control-related information.

Each feature should not implement its own Git authentication mechanism. SCM integration provides host- and provider-based configuration so that different parts of Backstage can reuse it.

GitHub integration example:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_READ_TOKEN}
```

Integrations reside at the root level of `app-config.yaml`, as multiple core features and plugins can use them. Subkeys such as `github`, `gitlab`, `bitbucketCloud`, `bitbucketServer`, or `azure` identify the provider; each provider has its own configuration.

**An integration does not automatically install plugins, discover all repositories, or create repositories on its own.** It supplies connection details, host matching, credentials, or read/write capabilities that specific plugins, providers, or actions consume.

## 3. Distinguishing components in the SCM flow

| Component | Responsibility | Example |
|---|---|---|
| SCM Integration | Declares the provider/host and access method | `integrations.github` |
| URL Reader | Reads files, directory trees, or searches files in SCM via user-friendly URLs | `urlReader.read(...)`, `readTree(...)`, `search(...)` |
| Catalog Location | Registers a specific descriptor or source for the Catalog to read | `catalog.locations` |
| Discovery / Entity Provider | Finds repositories or syncs a set of entities according to rules | GitHub Discovery |
| Scaffolder Action | Executes write or source publishing operations | `publish:github`, `publish:gitlab` |
| Authentication Provider | Signs users into Backstage | `auth.providers.github` |
| SCM user auth | Requests SCM access under the user's identity when needed by the frontend | `ScmAuthApi` |

```mermaid
flowchart TD
  SCM["GitHub / GitLab / Bitbucket / Azure DevOps"]
  CFG["SCM Integration<br/>app-config.yaml"]
  READER["URL Reader<br/>read / readTree / search"]
  CATALOG["Catalog location / Discovery"]
  SCAFF["Scaffolder action<br/>publish / pull request"]
  DOCS["TechDocs source preparation"]
  CUSTOM["Custom backend plugin"]
  SCM --> CFG
  CFG --> READER
  READER --> CATALOG
  READER --> DOCS
  READER --> CUSTOM
  CFG --> SCAFF
  CATALOG --> ENTITY["Catalog entity"]
  SCAFF --> REPO["Repository / Pull Request"]
```

You can remember it this way: an integration is the connection layer; URL Reader is a reading service; a Catalog provider/location decides what data enters the Catalog; a Scaffolder action executes creation or publishing operations; an auth provider authenticates users.

## 4. Configuring SCM integrations

### 4.1 Root-level configuration in app-config.yaml

Examples of connecting common SCMs:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_READ_TOKEN}

  gitlab:
    - host: gitlab.com
      token: ${GITLAB_READ_TOKEN}

  bitbucketCloud:
    - username: ${BITBUCKET_USERNAME}
      appPassword: ${BITBUCKET_APP_PASSWORD}

  bitbucketServer:
    - host: bitbucket.example.com
      token: ${BITBUCKET_SERVER_READ_TOKEN}

  azure:
    - host: dev.azure.com
      token: ${AZURE_DEVOPS_READ_TOKEN}
```

These are illustrative configurations for common hosts. For GitHub Enterprise, self-managed GitLab, Bitbucket Server/Data Center, or Azure DevOps Server, use the hostname and authentication method matching your deployed system. Some providers support multiple credential formats or advanced settings; check the provider documentation instead of copying a single template for every SCM.

Configuration keys for Bitbucket Cloud and Bitbucket Server are separate. Do not reuse the legacy `integrations.bitbucket` key if your current Backstage version requires `bitbucketCloud` or `bitbucketServer`.

### 4.2 Credential management

The placeholders in the examples represent environment variables. Supply their values at backend runtime via a secret manager or your deployment platform's secret management mechanism.

Principles:

- Never commit real tokens, app passwords, private keys, or client secrets to Git.
- Never place backend credentials in frontend configurations bundled down to the browser.
- Grant repository read permissions for read features; only grant write permissions when an action needs to create repositories, commit, or open pull/merge requests.
- Separate credentials by environment, organization, or purpose when scope isolation is needed.
- Rotate and revoke tokens when owners leave the organization or an integration is no longer in use.
- Never log `Authorization` headers, tokens, or private keys.

For GitHub, you can use a Personal Access Token or a GitHub App depending on your governance model. A GitHub App typically allows scoping permissions by organization/repository with clear installation boundaries. For GitLab, Bitbucket, and Azure DevOps, choose tokens/service credentials with the minimum scope needed for the task.

### 4.3 One integration can serve multiple features

The same GitHub integration can be used by URL Reader to fetch files, by the Catalog to read descriptors, and by another backend module to call the GitHub API. However, one feature working does not prove that every other feature is configured:

- URL Reader being able to read a file does not prove Scaffolder has the `publish:github` action installed.
- Scaffolder being able to create a repository does not prove Catalog discovery is configured.
- Catalog being able to read an entity does not prove the TechDocs generator and publisher are working.
- Having `integrations.github` does not prove users can sign in with GitHub.

## 5. Source reading flow: URL Reader

### 5.1 What is URL Reader?

URL Reader is a backend service that provides a way to read files, directory trees, or search files from SCM systems supported by Backstage. It combines browser-friendly URLs with provider API calls to fetch content, using the corresponding integration when authentication is required.

Three core operations:

| Method | Purpose | Usage example |
|---|---|---|
| `read(url)` | Read a single file | `catalog-info.yaml`, `README.md` |
| `readTree(url)` | Download a directory/repository tree or subdirectory | Source docs, template skeleton |
| `search(urlPattern)` | Search files using a glob pattern | `**/catalog-info.yaml`, `**/*.md` |

URL Reader can return file contents along with an ETag when supported by the provider. ETags allow callers to check whether data has changed, reducing load during repeated reads.

### 5.2 Friendly URLs instead of raw URLs

For GitHub, URL Reader typically accepts URLs copied directly from a browser:

```text
https://github.com/acme/payments-service/blob/main/catalog-info.yaml
https://github.com/acme/payments-service/tree/main/docs
```

Do not manually rewrite URLs to `raw.githubusercontent.com` or API URLs if the provider's URL Reader does not support that format. URL Reader translates friendly URLs into appropriate provider API requests.

Other providers have their own URL structures:

- GitLab may use `/-/blob/` or `/-/tree/` paths.
- Bitbucket Cloud uses the `/src/<branch>/...` structure.
- Azure DevOps uses repository/file URLs scoped by organization and project.
- GitHub Enterprise or self-managed SCMs require the hostname to be declared in the integration.

Always use URLs supported by the respective reader/provider.

### 5.3 Using URL Reader in a backend plugin

In the new backend system, a plugin receives `coreServices.urlReader` via dependency injection:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const sourceInspector = createBackendPlugin({
  pluginId: 'source-inspector',

  register(env) {
    env.registerInit({
      deps: {
        urlReader: coreServices.urlReader,
      },

      async init({ urlReader }) {
        const file = await urlReader.read(
          'https://github.com/acme/payments-service/blob/main/catalog-info.yaml',
        );
        const contents = await file.buffer();

        const tree = await urlReader.readTree(
          'https://github.com/acme/payments-service/tree/main/docs',
        );

        // Process contents and tree in plugin business logic.
      },
    });
  },
});
```

This example illustrates the integration point; in a real plugin, you should not download repositories directly during backend startup. Call the reader inside appropriate request/job handlers, enforce data size limits and timeouts, and handle upstream errors.

Key considerations:

- Validate allowed hostnames and URL sources before reading.
- Only read the required files; avoid downloading an entire repository when a single file suffices.
- Use ETags/caching when data is read repeatedly and supported by the provider.
- Do not trust repository contents as executable instructions; parse and validate data before use.
- Log sanitized URLs (stripping sensitive info), error types, and processing duration.

### 5.4 URL Reader in the Catalog

When registering a location pointing to a descriptor in Git:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/payments-service/blob/main/catalog-info.yaml
      rules:
        - allow: [Component]
```

The Catalog uses the URL reading/integration mechanism to fetch the descriptor, then processes the entity through its pipeline. `catalog.locations` determines which descriptor sources are registered; the integration enables host/repository access; the Catalog processor validates and transforms descriptors into entities.

If your organization has many repositories, you can use an SCM Discovery provider to locate matching repositories instead of listing locations manually. A Discovery provider and an integration are two distinct components: the provider decides where to scan and which files to look for, while the integration handles SCM access.

## 6. Source publishing flow: Software Templates and Scaffolder

### 6.1 Integrations do not create repositories on their own

A Software Template can fetch a skeleton, substitute parameters, create a new repository, and open a pull/merge request. To perform write operations, the backend needs:

1. An SCM integration with appropriate credentials.
2. The Scaffolder backend installed and registered.
3. The corresponding provider-specific action module.
4. A template declaring valid actions and inputs.
5. Controlled user and service credential permissions.

For example, to use GitHub actions, install the module from the Backstage root directory:

```bash
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-github
```

Register the module in the backend:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-github'));

// Other backend plugins/modules...
backend.start();
```

Other SCMs have their own action modules, for example:

| SCM | Scaffolder action module |
|---|---|
| GitHub | `@backstage/plugin-scaffolder-backend-module-github` |
| GitLab | `@backstage/plugin-scaffolder-backend-module-gitlab` |
| Bitbucket Cloud | `@backstage/plugin-scaffolder-backend-module-bitbucket-cloud` |
| Bitbucket Server | `@backstage/plugin-scaffolder-backend-module-bitbucket-server` |
| Azure DevOps | `@backstage/plugin-scaffolder-backend-module-azure` |

Install the module matching the SCM in use. Having an integration config without the action module can still cause templates to fail with `Unknown action ID`.

### 6.2 Example template publishing to GitHub

A simple template can fetch a skeleton and publish a repository:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: node-service
  title: Node.js Service
spec:
  owner: group:default/platform-team
  type: service
  parameters:
    - title: Repository information
      required:
        - name
      properties:
        name:
          title: Repository name
          type: string
          pattern: '^[a-z0-9-]+$'
  steps:
    - id: fetch
      name: Fetch skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}

    - id: publish
      name: Create GitHub repository
      action: publish:github
      input:
        repoUrl: github.com?owner=acme&repo=${{ parameters.name }}
        defaultBranch: main
```

This is an illustrative skeleton. Production configurations may require `description`, visibility, collaborators, topics, `sourcePath`, `targetPath`, commit message, Git author, or other inputs depending on the action/version. The skeleton must exist within the template structure, and the template must be registered in the Catalog.

Processing flow:

```mermaid
sequenceDiagram
  actor Dev as Developer
  participant UI as Scaffolder UI
  participant BE as Scaffolder backend
  participant SCM as Git provider
  Dev->>UI: Fill in parameters
  UI->>BE: Submit template task
  BE->>BE: fetch:template
  BE->>SCM: publish:github
  SCM-->>BE: Repository URL
  BE-->>UI: Task output + log
  UI-->>Dev: Repository link
```

The publish output typically includes the repository URL and related details returned by the action. For the entity to appear in the Catalog, the workflow usually needs an entity registration action or an appropriate discovery process. Creating a repository does not automatically ingest the entity.

### 6.3 Reading and writing require different permissions

A read-only token may be sufficient for the Catalog to fetch `catalog-info.yaml`, but it will not suffice to create repositories. A token with broad write permissions should not be used for routine read operations.

| Operation | Permissions typically required |
|---|---|
| Read descriptor/repository | Read contents / repository read |
| Repository discovery | Read repository metadata and contents per provider API |
| Create repository | Repository creation/write per organization policy |
| Push skeleton/commits | Contents write |
| Open pull/merge request | Pull/merge request write |
| Read PR/commits | Pull request/metadata read |

Exact scopes depend on the provider, token type, GitHub App installation, organization policy, and action. Grant only the permissions needed for the actions being used. Consider separate credentials per environment or dedicated service accounts.

## 7. TechDocs: reading source from SCM and publishing content

TechDocs follows the **Docs Like Code** philosophy: documentation lives in the same repository as the software, is reviewed via pull requests, and is built into a static site.

### 7.1 Source specified via annotation

In `catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

`dir:.` typically means the documentation is co-located with `catalog-info.yaml`, where `mkdocs.yml` is a sibling file and the `docs/` directory holds the content.

Structure:

```text
payments-service/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    ├── index.md
    └── runbook.md
```

If documentation resides in a subdirectory, you can use `dir:./docs-site` when that directory contains `mkdocs.yml` and `docs/`. If documentation lives in a different repository or location, the annotation can use `url:` following the SCM provider format supported by the TechDocs URL Reader.

### 7.2 TechDocs read and build flow

```mermaid
flowchart TD
  ENTITY["Catalog entity<br/>techdocs-ref"] --> PREP["Prepare source"]
  SCM["Git repository"] --> READER["SCM integration + URL Reader"]
  READER --> PREP
  PREP --> GEN["TechDocs generator<br/>MkDocs + techdocs-core"]
  GEN --> STATIC["HTML / CSS / assets"]
  STATIC --> STORE["Publisher / object storage"]
  STORE --> BE["TechDocs backend"]
  BE --> FE["TechDocs Reader"]
```

SCM integration enables reading sources from Git. The TechDocs generator builds Markdown into static files. The publisher stores outputs on a filesystem or object storage as configured. The TechDocs backend serves content to the frontend.

**An SCM integration is not a TechDocs publisher.** The publisher has its own configuration for where outputs are stored, such as local filesystem, Amazon S3, Google Cloud Storage, or Azure Blob Storage. If using CI/CD to build docs, the pipeline needs write access to storage; the TechDocs backend typically only needs read access.

### 7.3 Deployment approaches

- **Basic/local:** The Backstage backend can build and store documentation in a local environment; suitable for testing or development.
- **Recommended/CI:** CI inside the repository builds TechDocs and publishes the static site to cloud storage; Backstage runs in read-only output mode. This approach scales better across multiple instances and repositories.
- **External source:** If TechDocs sources are separated from the repository containing the entity descriptor, use the `url:` annotation with a URL matching the SCM provider and ensure the backend has read access.

When switching to CI builds, `techdocs.builder` is configured in external mode; the publisher/storage must be configured separately. Do not assume adding an SCM integration is enough for TechDocs to publish documentation.

## 8. Authentication: user login vs. SCM integration

Three types of credentials are frequently confused:

| Type | Purpose | Typical location |
|---|---|---|
| Backstage authentication | Signing users into the portal | `auth.providers.*` |
| SCM integration credentials | Backend reading/writing SCM under a service configuration | `integrations.*` |
| User-delegated SCM auth | Users granting SCM access when the frontend needs to act under their identity | `ScmAuthApi` |

GitHub login configuration example:

```yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
```

SCM integration example:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_READ_TOKEN}
```

The two configurations serve different purposes. `auth.providers.github` authenticates users into Backstage. `integrations.github` configures backend access to GitHub for features that read or write repositories. Enabling one does not automatically enable the other.

Some frontend flows like Catalog Import or Scaffolder may require `ScmAuthApi` to request a user token/consent for SCM access. This mechanism is also distinct from backend service credentials. Depending on your frontend system and Backstage version, the default API factory may support GitHub, GitLab, Azure DevOps, and Bitbucket; check version documentation before customizing.

## 9. Secure design for SCM integration

### 9.1 Restricting hosts and URLs

A backend reading user- or descriptor-supplied URLs must validate allowed sources. If URL Reader or a custom plugin can access arbitrary hosts, an attacker could abuse the backend to reach internal services (SSRF).

- Configure only necessary SCM hosts.
- Apply allowlists for hosts, organizations, or projects when business requirements permit.
- Do not allow users to pass arbitrary URLs to backend plugins without validation.
- Do not follow redirects to untrusted hosts when handling sensitive URLs.
- Verify whether URL Reader and the provider support your self-managed Git host properly.

### 9.2 Read/write permission separation

- Use read-only credentials for the Catalog and source-reading tasks.
- Use dedicated write credentials for Scaffolder actions that create repositories/PRs.
- Scope GitHub App installations or tokens to exact organizations/repositories.
- Enable branch protection, pull request reviews, and repository policies.
- Control who can run templates that publish or modify sources.
- Never use a personal token with admin privileges as the portal's default credential.

### 9.3 Data protection and auditing

- Secrets must exist only at backend runtime or in a secret manager.
- Never place tokens in template parameters, outputs, annotations, or Catalog metadata.
- Log the provider, host, operation, status, timestamp, and request/task ID; redact credentials.
- Monitor rate limits, read counts, repository counts, and publish counts.
- Maintain procedures to revoke tokens, rotate secrets, and periodically audit permissions.
- Distinguish the task initiator from the service account performing write operations.

## 10. Common errors and diagnostics

| Symptom | Possible cause | What to check |
|---|---|---|
| Catalog cannot read private descriptor | Integration missing token or token lacks read permission | Host, credentials, repo permissions, and backend logs |
| URL Reader reports unsupported URL | Using raw URL or wrong provider URL structure | Use a friendly URL matching the provider |
| GitHub Enterprise not recognized | Host undeclared or wrong hostname | `integrations.github[].host` |
| GitLab self-managed auth failure | Wrong host/token or missing API permission | `integrations.gitlab`, scopes, and URL |
| Catalog Import cannot fetch user repos | Missing SCM user auth/consent or unconfigured frontend API | `ScmAuthApi`, OAuth flow, and integration |
| Template reports `Unknown action ID` | Action module not installed/registered | Backend action registry and modules |
| Repository publish returns 401/403 | Credential lacks write permission or wrong organization | Scaffolder credentials, App installation, org policy |
| Publish succeeds but Catalog lacks entity | Entity not registered or discovery has not run | `catalog:register`, location, or discovery provider |
| TechDocs cannot fetch source | Incorrect annotation or backend cannot read SCM | `techdocs-ref`, URL Reader, repository access |
| TechDocs builds successfully but does not render | Misconfigured publisher/storage or TechDocs backend | Bucket/path, storage credentials, entity ref |
| High rate limit usage | Scanning/reading too many repositories or overly frequent schedules | Discovery schedule, caching, token/App quota |
| Backend timeout when reading tree | Large repository or slow provider API | Archive size, timeout, reading subdirectories only |

### 10.1 Flow-based debugging procedure

1. **Check host:** Does the URL belong to a host declared in the integration?
2. **Check credential:** Did the backend receive the secret, and is the token still valid?
3. **Check permissions:** Does the task need read or write? Does the credential have the right scope?
4. **Check modules:** Is the Catalog provider, Scaffolder action module, or TechDocs backend registered?
5. **Check URL:** Are you using the exact URL format supported by URL Reader/the provider?
6. **Check downstream:** Does the repository exist, are the branch/path accurate, and is the SCM API available?
7. **Check results:** Are there errors in Catalog processing, Scaffolder task logs, or TechDocs publisher logs?

Never paste tokens or authorization headers into support tickets. When sharing logs, strip secrets and unnecessary user data.

## 11. Hands-on lab: one SCM integration serving read and publish flows

### Context

DEVOPS_BACKSTAGE uses GitHub as its primary SCM. A Component has its descriptor in a repository; users can open the Catalog to view the entity and run a Software Template to create a new service. TechDocs documentation is built in CI and stored in object storage.

### Part A — Configure source reading

1. Declare `integrations.github` with the host and a read-only credential in backend configuration.
2. Supply the secret via environment variables or a secret manager.
3. Register a Catalog location pointing to `catalog-info.yaml` or configure a Discovery provider.
4. Verify the Catalog backend reads the descriptor and the entity appears.
5. If using a custom backend plugin, test `coreServices.urlReader.read()` with a valid file URL.

### Part B — Configure repository publishing

1. Install `@backstage/plugin-scaffolder-backend-module-github`.
2. Register the module in the backend.
3. Configure a credential with write permissions scoped to a sandbox organization.
4. Create a Template with `fetch:template` and `publish:github` steps.
5. Run a task with a valid repository name.
6. Verify task logs, repository URL, and access permissions on the newly created repository.
7. Add Catalog registration or Discovery so the new entity appears.

### Part C — Configure TechDocs

1. Place `catalog-info.yaml`, `mkdocs.yml`, and `docs/` following the docs-like-code structure.
2. Add the annotation `backstage.io/techdocs-ref: dir:.`.
3. Configure CI to build documentation using the TechDocs CLI/container.
4. Publish output to object storage according to the configured publisher.
5. Configure the TechDocs backend to read from storage and open the Component's Docs tab.
6. Modify a Markdown file, rerun CI, and verify the updated content.

### Verification checklist table

| Flow | Core components | Evidence |
|---|---|---|
| Read descriptor | SCM integration + URL Reader + Catalog | Entity appears, accurate source location |
| Create repository | Integration + Scaffolder action module | Task succeeded, repository created |
| Register new entity | Catalog register/discovery | New entity ref is queryable |
| Publish TechDocs | SCM source + CI generator + storage publisher | Docs page renders updated version |

### Completion criteria

- Can explain the roles of integrations and URL Reader.
- Can distinguish integrations from Catalog providers, Scaffolder actions, and auth providers.
- Can read descriptors from SCM using appropriate credentials.
- Template can create a repository in a sandbox via the registered action module.
- TechDocs fetches the correct source and reads published output.
- Read/write credentials are scoped and stored in the backend.
- Can troubleshoot errors stage by stage along the flow.

### Self-check questions

1. Why doesn't `integrations.github` create new repositories by itself?
2. How does URL Reader differ from a Catalog Discovery provider?
3. Why are friendly URLs from Git providers generally preferred over raw URLs?
4. Why does a template with `publish:github` fail if the backend lacks the action module?
5. How does `auth.providers.github` differ in purpose from `integrations.github`?
6. Does an SCM integration replace a TechDocs publisher?
7. Why should credentials for reading descriptors and credentials for creating repositories be separated?
8. If a new repository is published but does not yet appear in the Catalog, which step should be checked?
9. Why must the backend URL Reader restrict input hosts and URLs?

## 12. References

- [Backstage — Integrations overview](https://backstage.io/docs/integrations/)
- [Backstage — URL Reader Service](https://backstage.io/docs/backend-system/core-services/url-reader/)
- [Backstage — GitHub integration](https://backstage.io/docs/integrations/github/)
- [Backstage — GitLab integration](https://backstage.io/docs/integrations/gitlab/)
- [Backstage — Bitbucket Cloud integration](https://backstage.io/docs/integrations/bitbucket-cloud/)
- [Backstage — Bitbucket Server integration](https://backstage.io/docs/integrations/bitbucket-server/)
- [Backstage — Azure DevOps integration](https://backstage.io/docs/integrations/azure/)
- [Backstage — Scaffolder built-in actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [Backstage — TechDocs architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage — TechDocs how-to guides](https://backstage.io/docs/features/techdocs/how-to-guides/)
- [Backstage — Authentication](https://backstage.io/docs/auth/)

> **Version note:** integration configs, URL Reader, ScmAuthApi, action modules, and TechDocs deployments may vary by Backstage version and SCM provider. Examples in this lesson illustrate common flows; verify documentation for your deployed provider/version before granting permissions or deploying to production. This lesson focuses on the role of integrations in reading sources and publishing content; a dedicated technical Content QA pass has not yet been performed.
