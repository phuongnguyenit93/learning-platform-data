# Setting up repository discovery or organization sync with the appropriate module

## Learning objectives

After this lesson in the **SCM Integration** chapter, you can:

1. Distinguish repository discovery from organization sync in the Software Catalog.
2. Select the right backend module for GitHub, GitLab, or Azure DevOps.
3. Configure SCM integrations, entity providers, descriptor paths, filters, and scan schedules.
4. Add webhooks/events for fast updates when repositories or memberships change.
5. Sync Users/Groups from GitHub or GitLab when the SCM is the authoritative source for engineering teams.
6. Verify discovered entities, troubleshoot auth errors, API rate limits, and data source conflicts.

In the **DEVOPS_BACKSTAGE** module, the Software Catalog needs to read software metadata from SCM systems and may use SCM organizational data to build ownership relations. Backstage provides platform-specific integration modules. This lesson guides selecting and configuring the right modules while clarifying two distinct flows: **repository discovery** finds software descriptors in repositories; **organization sync** brings Users and Groups into the Catalog.

## 1. Repository discovery vs. organization sync

Both features can connect to the same SCM system yet produce different entity kinds:

| Flow | Input | Output in Catalog | When to use |
| --- | --- | --- | --- |
| **Repository discovery** | List of repositories, branches, and descriptor paths like `catalog-info.yaml` | Locations are discovered; Catalog ingests and processes Components, APIs, Resources, or other entities in descriptors | Automatically finding software across many repositories |
| **Organization sync** | Organizations, teams, members, and group hierarchies in the SCM | User and Group entities and membership relations | When the SCM is the source of truth for engineering teams and memberships |

For example: GitHub Discovery searches for `catalog-info.yaml` across repositories in the `example-org` organization. Catalog processes discovered descriptors and creates Components. GitHub Org Provider reads organization/team memberships and creates Users/Groups. A Component can declare `spec.owner` pointing to `group:default/team-billing`; ownership navigation works completely only once the corresponding Group is registered.

```mermaid
flowchart TB
  SCM["GitHub / GitLab / Azure DevOps"]
  DISC["Repository Discovery Provider"]
  LOC["Catalog Locations"]
  PROCESS["Catalog ingestion + processing"]
  SOFTWARE["Component / API / Resource / System"]
  ORG["Organization Provider"]
  PEOPLE["User / Group / membership"]
  PORTAL["Backstage Catalog UI"]
  SCM --> DISC
  DISC --> LOC
  LOC --> PROCESS
  PROCESS --> SOFTWARE
  SCM --> ORG
  ORG --> PEOPLE
  SOFTWARE --> PORTAL
  PEOPLE --> PORTAL
```

You do not need to enable both flows if your organization only has one need. If identities and memberships are managed by Entra ID or LDAP, keep that system as the authority for Users/Groups; do not also import SCM teams with different semantics into the same namespace as if they were organizational groups.

## 2. Preparing before installing modules

Before configuring providers, align on:

- **SCM source:** GitHub.com, GitHub Enterprise, GitLab.com, self-managed GitLab, or Azure DevOps Services/Server.
- **Discovery scope:** permitted organizations, projects, groups, repositories, branches, and paths.
- **Descriptor convention:** `catalog-info.yaml` or another filename, standard location, and branch.
- **Credentials:** GitHub App, token, or service identity with minimum required permissions.
- **Provider ID:** stable identifier for each repository set or organization provider.
- **Sync schedule:** scan frequency matching repository count, API rate limits, and freshness requirements.
- **Cleanup policy:** how to handle archived repositories, deleted descriptor files, owner changes, or transferred repositories.

SCM entity providers are generally not pre-installed in the new backend system. You must add the corresponding package and register the module during backend initialization. Examples below use the new backend system with `backend.add(import(...))`; if your application uses the legacy backend or another version, match that version's module registration pattern.

## 3. GitHub repository discovery

GitHub Discovery scans an organization or GitHub App installation, finds descriptor files matching `catalogPath`, and registers locations for Catalog processing. Backstage documentation recommends discovery providers over manually maintaining static locations.

### Installing the package and registering the backend module

From the Backstage app root directory:

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github
```

In `packages/backend/src/index.ts`:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github'));
```

### Configuring GitHub integration

Add credentials in root `app-config.yaml` or an environment-specific config file:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

GitHub Enterprise requires a separate entry with the host and API/raw URLs matching the instance. Credentials must come from a secret manager or environment variables; never commit tokens to repositories.

GitHub Discovery supports Personal Access Tokens or GitHub Apps. Per Backstage docs, a PAT needs at least the `repo` scope to read components; a GitHub App needs `Contents: Read-only` to read descriptors. For production organizations, a GitHub App generally offers better per-repository permission scoping and installation management.

### Configuring the discovery provider

Example scanning repositories of any name in the `example-org` organization, reading descriptors at root on branch `main`:

```yaml
catalog:
  providers:
    github:
      engineering:
        organization: example-org
        catalogPath: /catalog-info.yaml
        filters:
          branch: main
          repository: '.*'
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 5 }
```

`engineering` is the provider ID; keep this ID stable across deployments. Key options:

| Field | Meaning |
| --- | --- |
| `organization` | Organization to scan; use `app` instead of `organization` when configuring discovery by GitHub App |
| `catalogPath` | Descriptor path in repository; defaults to `/catalog-info.yaml`, supports globs like `/services/**/*.yaml` |
| `filters.branch` | Branch to scan; if omitted, provider uses the repository's default branch |
| `filters.repository` | Regex filtering repository names |
| `filters.topic.include` / `exclude` | Filter repositories by GitHub topics |
| `filters.visibility` | Filter `public`, `internal`, or `private` |
| `filters.allowArchived` | Include archived repositories in discovery; excluded by default |
| `validateLocationsExist` | Verify location exists before emitting; cannot be combined with wildcard `catalogPath` |
| `schedule` | Scan frequency and maximum duration per run |

Distinct provider IDs allow configuring multiple organizations, hosts, branches, or paths. Avoid creating a single provider scanning every repository from day one; constrain scope using organization, repository regex, topics, or visibility.

### API limits and scan schedule

Each discovery pass can generate many requests to GitHub; after emitting locations, Catalog also fetches descriptors to process entities. GitHub enforces API rate limits, so increasing scan frequency does not always make data fresher. Monitor rate limits and adjust `schedule.frequency`, `timeout`, or `pageSizes.repositories` when hitting query limits.

If a repository contains multiple descriptors, use a controlled glob in `catalogPath`. Avoid overly broad globs that cause the provider to emit huge numbers of unnecessary locations. When using wildcards, do not enable `validateLocationsExist` due to API limitations around path verification.

Reference: [GitHub Discovery](https://backstage.io/docs/integrations/github/discovery/).

## 4. GitLab repository discovery

GitLab Discovery uses an entity provider to scan a GitLab instance, group, or subgroup and locate descriptor files. The provider is not installed by default in the backend.

### Installing the package and registering the module

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-gitlab
```

In `packages/backend/src/index.ts`:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-gitlab'));
```

### Configuring GitLab integration

```yaml
integrations:
  gitlab:
    - host: gitlab.com
      token: ${GITLAB_TOKEN}
```

For self-managed GitLab, replace `host` with your instance hostname; you may need `apiBaseUrl` if the API endpoint is non-default. Current GitLab Locations documentation describes integration tokens with `api`, `read_repository`, and `write_repository` scopes; cross-reference your version's requirements and separate read/write credentials across workflows rather than using one broad token for everything.

### Configuring the provider

Example scanning only the `platform/services` group, branch `main`, file `catalog-info.yaml`:

```yaml
catalog:
  providers:
    gitlab:
      platformServices:
        host: gitlab.com
        group: platform/services
        branch: main
        entityFilename: catalog-info.yaml
        skipForkedRepos: true
        includeArchivedRepos: false
        projectPattern: '[\s\S]*'
        excludeRepos:
          - platform/services/sandbox
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 5 }
```

`platformServices` is the provider ID. Common fields:

- `host`: must match the host declared under `integrations.gitlab`.
- `group`: group/subgroup to scan; if omitted, the provider can scan a broad instance scope. Restrict `group` whenever possible.
- `branch`: branch used to look up descriptors; `fallbackBranch` handles cases where no default branch is set.
- `entityFilename`: filename to search for, defaulting to `catalog-info.yaml`.
- `skipForkedRepos` and `includeArchivedRepos`: control forked or archived repositories.
- `groupPattern`, `projectPattern`, `excludeRepos`: filter groups and projects.
- `useSearch`: uses the Group Search API to find files; current docs note this requires GitLab Premium or Ultimate.
- `schedule`: must be configured for the provider using Backstage's scheduler.

GitLab Discovery can receive push webhooks for event-driven updates. Without Events configured, the provider still runs on schedule; changes appear after the next scan pass.

Reference: [GitLab Discovery](https://backstage.io/docs/integrations/gitlab/discovery/) and [GitLab Locations](https://backstage.io/docs/integrations/gitlab/locations/).

## 5. Azure DevOps repository discovery

Azure DevOps Discovery searches for descriptors in repositories within an organization/project. The provider relies on Azure DevOps **Code Search**, so this feature must be enabled and indexed before discovery works.

### Checking prerequisites

- For Azure DevOps Services, verify the Code Search extension in Organization Settings.
- For Azure DevOps Server, verify the extension in Collection Settings.
- If missing, install Code Search from Visual Studio Marketplace.
- If specifying a branch, ensure the branch is listed under the repository's Searchable branches; after adding a branch, wait for indexing to complete.

### Installing the package and registering the module

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-azure
```

In `packages/backend/src/index.ts`:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-azure'));
```

### Configuring Azure integration

For Azure DevOps Services, Backstage supports PATs, service principals, and managed identities. PAT example:

```yaml
integrations:
  azure:
    - host: dev.azure.com
      credentials:
        - personalAccessToken: ${AZURE_DEVOPS_TOKEN}
```

If running on an Azure resource supporting Managed Identity, consider using workload identity instead of long-lived secrets. Service principals/managed identities apply only to Azure DevOps organizations backed by Microsoft Entra ID; on-premises Azure DevOps Server requires other authentication methods per integration docs.

### Configuring the discovery provider

```yaml
catalog:
  providers:
    azureDevOps:
      billingServices:
        organization: example-org
        project: Billing
        repository: service-*
        path: /catalog-info.yaml
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 5 }
```

Key fields:

| Field | Meaning |
| --- | --- |
| `organization` | Organization slug or collection |
| `project` | Project to search; supports `*` wildcard |
| `repository` | Repository name or pattern; if omitted, searches all repositories |
| `path` | Descriptor path; defaults to `/catalog-info.yaml`, supports patterns |
| `branch` | Branch to search; must be added to Searchable branches |
| `host` | Used for Azure DevOps Server or legacy domains; cloud defaults to `dev.azure.com` |
| `schedule` | Scan schedule; set explicitly to control load |

Provider ID `billingServices` identifies the managed dataset. Keep the ID stable when updating filters or scan schedules.

Reference: [Azure DevOps Discovery](https://backstage.io/docs/integrations/azure/discovery/) and [Azure DevOps Locations](https://backstage.io/docs/integrations/azure/locations/).

## 6. Syncing organization data from GitHub

If GitHub is the authoritative source for engineering teams and memberships, use the GitHub Org provider to create User/Group entities.

### Installing the module

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github-org
```

In `packages/backend/src/index.ts`:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github-org'));
```

### Configuration

```yaml
catalog:
  providers:
    githubOrg:
      - id: githubEngineering
        githubUrl: https://github.com
        orgs:
          - example-org
        schedule:
          initialDelay: { seconds: 30 }
          frequency: { hours: 1 }
          timeout: { minutes: 50 }
```

Provider ID `githubEngineering` must stay stable. Changing the ID can orphan previously ingested entities or create source conflicts. With a single organization, Group entities are created in the `default` namespace; when multiple organizations are configured, Group namespaces may use the organization name.

The provider creates Users and Groups, but **does not provide sign-in**. You must still configure an Auth provider and sign-in resolver separately to link login accounts to User entities. GitHub App/PAT permissions must suffice to read organizations, teams, and memberships. A GitHub App can support event-driven sync when `EventsService` receives `organization`, `team`, `membership`, and `installation` webhooks.

Reference: [GitHub Organizational Data](https://backstage.io/docs/integrations/github/org/).

## 7. Syncing organization data from GitLab

GitLab has an organization provider to import Users and Groups from a GitLab instance. Configuration and packages must be verified against your Backstage version; current GitLab Org documentation is published under the Next branch, so do not copy the config verbatim if your deployed release does not support the same schema.

In versions with the GitLab Org provider, related packages include:

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-gitlab @backstage/plugin-catalog-backend-module-gitlab-org
```

The organization provider module is registered in the backend:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-gitlab-org'));
```

Example group-based provider configuration:

```yaml
catalog:
  providers:
    gitlab:
      engineeringTeams:
        host: gitlab.com
        orgEnabled: true
        group: example-org/engineering
        relations:
          - INHERITED
          - DESCENDANTS
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 5 }
```

The GitLab Org provider requires a GitLab integration with a token; current documentation specifies the `read_api` scope. On GitLab.com, when `orgEnabled: true` is set, the `group` field is required to bound the imported group tree. `relations` can include:

- `INHERITED`: pulls members from parent groups into child groups per GitLab's membership model.
- `DESCENDANTS`: computes members from subgroups into parent groups.
- `SHARED_FROM_GROUPS`: includes members of invited/shared groups into the current group.

Enable only relations matching how your organization wants structure represented in the Catalog. Never infer GitLab permissions directly from Catalog membership relations.

Reference: [GitLab Organizational Data](https://backstage.io/docs/next/integrations/gitlab/org/).

## 8. Scheduled vs. webhook-driven updates

Discovery providers and organization providers typically support sync schedules. Some providers also consume events to update faster when repositories, teams, or memberships change.

| Provider | Common events | Purpose |
| --- | --- | --- |
| GitHub Discovery | `push`, `repository` | Descriptor changed, repository created/renamed/deleted/transferred |
| GitHub Org | `organization`, `team`, `membership`, `installation` | Organization or membership changed |
| GitLab Discovery | `push` | Descriptor in repository changed |
| GitLab Org | `group_create`, `group_destroy`, `group_rename`, `user_create`, `user_destroy`, `user_add_to_group`, `user_remove_from_group` | Groups/Users and memberships changed |

### GitHub Events example

Install the events backend and router:

```bash
yarn --cwd packages/backend add @backstage/plugin-events-backend @backstage/plugin-events-backend-module-github
```

Register in the backend:

```ts
backend.add(import('@backstage/plugin-events-backend'));
backend.add(import('@backstage/plugin-events-backend-module-github'));
```

Configure the HTTP endpoint and webhook secret:

```yaml
events:
  http:
    topics:
      - github
  modules:
    github:
      webhookSecret: ${GITHUB_WEBHOOK_SECRET}
```

In GitHub, configure the webhook to deliver to:

```text
https://backstage.example.com/api/events/http/github
```

Subscribe to `push` and `repository` events for discovery. If using the organization provider, add `organization`, `team`, and `membership` events. The webhook secret must match `GITHUB_WEBHOOK_SECRET`; inspect Recent Deliveries after saving to confirm Backstage receives events.

### GitLab Events example

GitLab Discovery subscribes to the `gitlab.push` topic; GitLab Org provider subscribes to group/user/membership change topics. Install `@backstage/plugin-events-backend` and `@backstage/plugin-events-backend-module-gitlab`, then configure the webhook secret:

```yaml
events:
  http:
    topics:
      - gitlab
  modules:
    gitlab:
      webhookSecret: ${GITLAB_WEBHOOK_SECRET}
```

HTTP endpoint:

```text
https://backstage.example.com/api/events/http/gitlab
```

For discovery, webhooks must emit `push`. For organization sync, configure system hooks for the corresponding group/user/membership events. The GitLab event router must be enabled to dispatch generic events into specific topics consumed by providers. Module/router details may vary by version; consult GitLab Events docs for your running release.

Webhooks/events optimize freshness and do not replace configuring providers and fallback sync schedules. If events are dropped or the endpoint is temporarily unreachable, the next scheduled scan still needs to reconcile state.

## 9. Security and source governance rules

1. **Minimum credentials:** grant only necessary repository/organization read permissions; separate Scaffolder write credentials from discovery credentials whenever possible.
2. **Keep secrets in the backend:** SCM tokens, webhook secrets, and client secrets must be supplied solely via a secret manager or environment variables.
3. **Restrict scope:** do not scan every repository if only a subset of projects is needed; exclude sandbox, forked, or archived repositories per policy.
4. **Stable Provider IDs:** do not rename IDs arbitrarily; IDs tie to entity management provenance and can impact orphaning.
5. **Single authoritative source per entity:** do not let multiple providers emit the same User/Group or Component entity ref.
6. **Control locations:** discovery should trust only approved SCM organizations/projects and branches. Do not let arbitrary repositories inject uncontrolled content into the Catalog without governance.
7. **Monitor rate limits:** tune schedules, page sizes, and scan scopes based on repository counts and API responses.
8. **Handle deletions safely:** distinguish genuinely deleted repositories from API timeouts, missing permissions, or failed scans. Never treat an empty result caused by an access error as a signal to delete all entities.
9. **Do not confuse membership with authorization:** a User belonging to a Group in the Catalog does not automatically hold permissions to write repositories, run deployments, or read secrets.

## 10. Verifying results after configuration

After restarting the backend, verify in sequence:

### Verify SCM integration

- Backend loads `integrations.github`, `integrations.gitlab`, or `integrations.azure` configs cleanly.
- Credentials are valid and can read target organizations/projects/repositories.
- For GitHub Enterprise or self-managed GitLab, host and API base URL match the instance.
- Logs do not leak tokens or webhook secrets.

### Verify providers

- Modules are installed and registered in the backend.
- Provider IDs appear in logs/scheduler with successful runs.
- Scopes for organization, group, project, repository, branch, and path are accurate.
- Runs finish without rate limits, timeouts, or missing permissions.
- Providers do not emit duplicate locations or scan out-of-scope repositories.

### Verify Catalog entities

For repository discovery:

1. Open the Catalog and search for expected Components.
2. Inspect entity refs, owners, lifecycles, repository annotations, and TechDocs references.
3. Confirm descriptors on the configured branch/path.
4. Check processing errors if a location exists but the entity fails to appear.

For organization sync:

1. Query Users/Groups via the Catalog API.
2. Inspect `spec.profile`, `spec.memberOf`, `spec.parent`, `spec.children`, or `spec.members` depending on the provider.
3. Confirm relations point to existing entity refs.
4. Verify the provider does not duplicate entities from another source.
5. Test sign-in resolvers separately if linking login accounts; organization providers do not configure authentication automatically.

## 11. Troubleshooting common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Provider missing after config | Package not installed or backend module not registered | Check dependencies and backend initialization |
| GitHub discovery finds no descriptors | Wrong organization, branch, `catalogPath`, or Contents permission | Check filters, default branch, file path, and GitHub App/PAT permissions |
| GitLab discovery finds no projects | Wrong token/host/group or `projectPattern` excludes repos | Check integration, group path, `entityFilename`, `projectPattern`, and `excludeRepos` |
| Azure discovery finds no files | Code Search not enabled or branch not searchable | Install/enable Code Search, add branch to Searchable branches, and wait for indexing |
| Provider runs slowly or is throttled | Overly broad scan or overly frequent schedule | Narrow scope, adjust schedule/page sizes, and use appropriate credentials |
| GitHub Org has Users but no Groups | Missing team read permissions or wrong organization config | Check GitHub App/PAT permissions and organization slug |
| GitLab Org imports wrong memberships | `inherited`/`descendants`/`shared` relations misconfigured | Review `relations` and group/subgroup hierarchy |
| Webhook returns 401 / receives no events | Wrong secret, endpoint, event type, or event router | Check webhook deliveries, secret, Events module, and topic routing |
| Old entity remains after repo disappears | Provider has not rerun or another source still emits entity | Check provider ownership, last run, and duplicate locations |

## 12. Practice exercise

**Context:** A company has a GitHub Organization `example-org` with multiple repositories containing `catalog-info.yaml`. Some repositories define Components; engineering teams and memberships are managed directly in GitHub. Backstage needs to automatically discover software and display owners.

**Tasks:**

1. Install `@backstage/plugin-catalog-backend-module-github` and register the GitHub discovery provider.
2. Configure `integrations.github` with a GitHub App or PAT holding appropriate read permissions.
3. Set up provider ID, organization, `catalogPath`, branch, repository filters, and schedule.
4. Install the GitHub Org provider, and configure the organization and User/Group sync schedule.
5. Add webhooks/events for `push`, `repository`, and `membership` if rapid updates are needed.
6. Inspect one Component, one User, and one Group in the Catalog; verify owner and membership relations.
7. Test excluding one repository from scope and describe how to inspect entities managed by the provider.
8. Propose how to separate discovery read permissions from Scaffolder repository write permissions.

**Completion criteria:** repository discovery creates accurate locations and entities; the organization provider creates accurate Users/Groups; owner refs point to existing Groups; scan schedules are bounded; webhooks are authenticated; rate limits or timeouts do not wipe out entities en masse.

## 13. Self-check questions

1. How does repository discovery differ from organization sync in inputs and generated entity kinds?
2. Why are GitHub Discovery and GitHub Org provider separate packages?
3. How do `catalogPath` and `filters.branch` affect GitHub discovery scope?
4. Why does GitLab Discovery require configuring `schedule` and `group` scope?
5. How does the Code Search prerequisite affect Azure DevOps discovery?
6. Why must provider IDs stay stable across deployments?
7. Do webhooks replace or complement sync schedules?
8. Why does having Users/Groups in the Catalog not automatically mean users can sign in?

**Hint:** discovery finds descriptors and emits locations; organization sync creates Users/Groups; discovery and org sync modules hold distinct responsibilities; path/branch/filters determine scanned repositories; Azure relies on Code Search and searchable branches; provider IDs tie to entity management provenance; webhooks provide rapid updates while schedules serve as fallback reconciliation; authentication and sign-in resolvers are separate flows.

## References

- [Backstage – Integrations Overview](https://backstage.io/docs/integrations/) — configuring SCM integrations at root `app-config.yaml`.
- [Backstage – GitHub Discovery](https://backstage.io/docs/integrations/github/discovery/) — providers, filters, schedules, GitHub Apps/PATs, and webhooks.
- [Backstage – GitHub Organizational Data](https://backstage.io/docs/integrations/github/org/) — syncing Users/Groups from a GitHub Organization.
- [Backstage – GitLab Discovery](https://backstage.io/docs/integrations/gitlab/discovery/) — GitLab provider, group/project filters, and webhooks.
- [Backstage – GitLab Locations](https://backstage.io/docs/integrations/gitlab/locations/) — configuring host, API URL, and token.
- [Backstage – GitLab Organizational Data](https://backstage.io/docs/next/integrations/gitlab/org/) — User/Group provider, memberships, and event topics; check version support.
- [Backstage – Azure DevOps Discovery](https://backstage.io/docs/integrations/azure/discovery/) — Code Search, provider config, and branch indexing.
- [Backstage – Azure DevOps Locations](https://backstage.io/docs/integrations/azure/locations/) — authenticating with PATs, service principals, and managed identities.

Examples in this lesson are reference configurations. Packages, provider schemas, permissions, and event support may vary by Backstage version; consult documentation for your exact release alongside organizational SCM policies before deployment.
