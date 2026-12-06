# Automatic Discovery of Catalog Descriptors from Source Control

## Learning Objectives

After this lesson from the **Data Ingestion** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Explain how Backstage discovers catalog descriptor files in Git repositories and ingests them into the Software Catalog.
2. Distinguish between static location registration, manual registration, and discovery entity providers.
3. Install, configure, and scope discovery for GitHub, GitLab, or Azure DevOps.
4. Combine scheduled scans with webhooks/events to keep the Catalog updated promptly.
5. Manage repository read permissions, provider identity, entity lifecycle, and the risk of unintended data deletion.
6. Investigate undiscovered repositories, unreadable locations, missing entities, or duplicate data.

## 1. The Problem of Discovering Catalog Descriptors

The Software Catalog can only display software when it knows where to fetch metadata describing that software. Backstage uses entity descriptors, typically `catalog-info.yaml` files, placed in source control alongside source code or in a centralized catalog repository.

If an organization has only a few repositories, administrators can register each YAML file individually. With hundreds or thousands of repositories, however, a manual approach is hard to maintain: new repositories are easily missed, moved metadata files require manual updates, and the platform team must track many individual locations.

A **Discovery provider** solves this by connecting to the source control management system, finding repositories matching the configured scope, discovering descriptor paths, and registering the corresponding locations into the Catalog. The Catalog then reads the descriptors, validates them, and processes the entities.

For example, an organization has a GitHub organization `acme` with 300 repositories. Each service repository may contain:

~~~text
payment-api/
  catalog-info.yaml
  catalog/
    api.yaml
  docs/
    mkdocs.yml
    index.md

order-api/
  catalog-info.yaml

identity-service/
  catalog-info.yaml
~~~

Instead of registering each file by hand, Backstage can scan the `acme` organization to find `catalog-info.yaml` according to configured paths and filters. When a team creates a new repository with a descriptor, the provider discovers it on the next scan or upon receiving a supported event.

**Important prerequisite:** discovery finds descriptor paths in repositories. It does not automatically infer owner, system, dependencies, or lifecycle if that information is absent from the descriptor or not supplied via another integration/processor.

## 2. Flow from SCM to Entities in the Catalog

A discovery provider is not the Catalog UI, nor does it directly turn every repository into a complete Component. The flow typically proceeds as follows:

~~~mermaid
flowchart TD
    SCM["GitHub / GitLab / Azure DevOps"] --> Q["Discovery Provider"]
    Q --> F["Find repositories by scope/filters"]
    F --> P["Find catalog-info.yaml by path/branch"]
    P --> L["Emit Location to Catalog"]
    L --> R["Location reader fetches descriptor"]
    R --> V["Catalog policies + processors"]
    V --> S["Stitching"]
    S --> E["Entity in Catalog API"]
    E --> UI["Catalog UI / Plugins"]
    SCM -. "Webhook / event" .-> Q
    Q -. "Scheduled reconciliation" .-> F
~~~

Responsibilities are separated as follows:

| Component | Responsibility |
| --- | --- |
| SCM integration | Provides connection and authentication to read repositories |
| Discovery provider | Finds repositories and descriptor paths matching filters |
| Location | Records where the Catalog needs to read data |
| UrlReader/processor | Downloads content from URLs and extracts entities |
| Catalog policy | Decides which entity types are permitted for ingestion |
| Catalog processors | Validates, enriches, creates relations, or emits related entities |
| Stitching | Assembles processed data into the final entity |
| Catalog API/UI | Serves entities for search and display |

A discovery provider usually emits Location entities or location references; the Catalog itself reads descriptor contents and processes entities. Therefore, **discovering a file** and **successfully ingesting an entity** are two distinct steps.

If a repository is found but its YAML has syntax errors, lacks kind/name, or is disallowed by Catalog rules, the location may exist while the entity still does not appear in the Catalog UI.

## 3. Three Ways to Bring Repositories into the Catalog

| Method | Mechanism | When Appropriate | Limitations |
| --- | --- | --- | --- |
| Manual registration | User enters descriptor file URL via Catalog Import | Trials or exception repositories | Tedious at scale; requires manual upkeep |
| Static location | Declared in `app-config.yaml` | Small, stable list, central source | Requires config edits to add/remove; does not scan repositories |
| SCM discovery provider | Provider scans organization/project/repositories by filters | Many repositories, automated updates needed | Requires API permissions, scan schedules, scope limits, and provider management |

### 3.1. Static Location

Example registering a descriptor from GitHub:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/payment-api/blob/main/catalog-info.yaml
~~~

The Catalog uses the URL reader and GitHub integration to read the file. This approach is simple, but locations declared statically in configuration cannot be deleted through the Catalog locations API; removing them requires editing `app-config.yaml`.

Static locations are useful for a central catalog repository or a few special entities. They are not a mechanism for crawling an entire organization.

### 3.2. SCM Discovery Provider

The provider scans sources according to configuration. For example, a provider can look for `/catalog-info.yaml` on the `main` branch across all repositories in the `acme` organization, selecting only repositories with the `backstage-catalog` topic.

Advantages:

- New repositories can appear automatically once they meet the criteria.
- A shared descriptor convention can be enforced.
- Reduces repetitive registration tasks.
- Multiple providers can run with different scopes.
- Supports scheduled or event-driven synchronization depending on the integration.

### 3.3. Discovery Does Not Replace Metadata Ownership Processes

Discovery only helps the Catalog locate descriptors. Service-owning teams remain responsible for maintaining metadata through normal Git workflows: pull requests, reviews, merges, and commit history.

Do not let a bot or discovery provider automatically overwrite a team's owner/lifecycle if the organization has not clearly defined authoritative data sources. If owners are synced from IAM or HR, specify which integration is permitted to write that field and how conflicts are resolved.

## 4. Configuring GitHub Discovery

The GitHub discovery provider is the approach recommended by Backstage documentation for ingesting entities from a GitHub organization or GitHub App instead of declaring individual static locations.

### 4.1. Installing the Backend Module

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github
~~~

Register the module in modern backend initialization:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github'));

backend.start();
~~~

This example only illustrates registering the Catalog and GitHub discovery module; a real application also registers other plugins/modules needed by the portal.

### 4.2. Configuring the GitHub Integration

Discovery requires authentication to list repositories and read descriptors. You can use a Personal Access Token or a GitHub App.

Example integration configuration:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

The `GITHUB_TOKEN` variable must be provided via the runtime environment or a secret manager. Never commit real tokens to the configuration repository.

Minimum read permissions per provider documentation:

- Personal Access Token: requires the `repo` scope to read components from corresponding repositories.
- GitHub App: requires `Contents: Read-only` permission for repository contents.

A GitHub App is usually a better fit for organizations that want to manage installation per organization, repository selection, and app permissions. Choose the credential type matching enterprise policy and grant only necessary read permissions.

### 4.3. Declaring the Provider

Example scanning the `acme` organization:

~~~yaml
catalog:
  providers:
    github:
      acmeServices:
        organization: acme
        catalogPath: /catalog-info.yaml
        filters:
          branch: main
          repository: '.*'
          visibility:
            - private
            - internal
          topic:
            include:
              - backstage-catalog
            exclude:
              - archived-experiments
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 3 }
~~~

Explanation:

| Key | Meaning |
| --- | --- |
| `github` | Provider type |
| `acmeServices` | Unique provider ID, in camelCase |
| `organization` | GitHub organization to scan |
| `catalogPath` | Descriptor path within repositories |
| `filters.branch` | Branch used to locate descriptors |
| `filters.repository` | Regex filtering repository names |
| `filters.visibility` | Includes only repositories with listed visibility |
| `filters.topic.include` | Accepts only repositories with at least one specified topic |
| `filters.topic.exclude` | Excludes repositories with topics in the exclusion list |
| `schedule.frequency` | Discovery run interval |
| `schedule.timeout` | Maximum duration for a single run |

The provider ID should remain stable across configuration edits because it identifies the dataset owned by that provider. Multiple provider IDs can be declared to scan different organizations or scopes.

### 4.4. Descriptor Paths and Globs

By default, the provider looks for `/catalog-info.yaml` at the repository root. You can search subdirectories or multiple files using globs:

~~~yaml
catalog:
  providers:
    github:
      acmeCatalog:
        organization: acme
        catalogPath: '/services/**/catalog-info.yaml'
        filters:
          branch: main
          repository: '.*'
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 3 }
~~~

Some common patterns:

| catalogPath | Meaning |
| --- | --- |
| `/catalog-info.yaml` | File at repository root |
| `/services/catalog-info.yaml` | File in the `services` directory |
| `/services/*/catalog-info.yaml` | One directory level under `services` |
| `/**/catalog-info.yaml` | Finds `catalog-info.yaml` at any directory level |
| `/catalog/**/*.yaml` | Finds YAML files under the `catalog` directory |

The provider supports wildcards following glob/minimatch rules. If `validateLocationsExist` is used to verify file existence before emitting a location, GitHub documentation notes that option cannot be combined with wildcards in `catalogPath` due to GitHub API repository object query limitations.

### 4.5. Filtering by Topic, Visibility, and Archived Repositories

Do not scan the entire organization if only a subset of repositories is managed by Backstage. Use topics such as `backstage-catalog` or `platform-service` to define participation scope.

For example, an organization might agree on:

- Repositories with the `backstage-catalog` topic are discovered.
- Repositories with the `archived-experiments` topic are excluded.
- Only the `main` branch is the official metadata source.
- Only `private`/`internal` repositories are ingested into the internal Catalog.
- Archived repositories are not ingested unless there is a historical management requirement.

The GitHub provider has an `allowArchived` option at the provider configuration level; the default is `false`. When changing visibility or topics, understand that repositories may be added to or removed from the entity set managed by the provider.

### 4.6. GitHub Enterprise and Multiple Organizations

For GitHub Enterprise Server, declare the corresponding host in `integrations.github` and use the same host in the provider:

~~~yaml
integrations:
  github:
    - host: github.example.internal
      token: ${GITHUB_ENTERPRISE_TOKEN}

catalog:
  providers:
    github:
      enterpriseServices:
        host: github.example.internal
        organization: engineering
        catalogPath: /catalog-info.yaml
        filters:
          branch: main
          repository: '.*'
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 3 }
~~~

The host in the provider must match the host configured under GitHub integrations. With a GitHub App, a provider can also reference an app ID instead of an organization depending on the integration version's capabilities.

### 4.7. GitHub Webhooks

The GitHub discovery module supports events for the `github.push` and `github.repository` topics. To receive events over HTTP, install the Events backend and GitHub event module:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-events-backend @backstage/plugin-events-backend-module-github
~~~

Register the modules:

~~~ts
backend.add(import('@backstage/plugin-events-backend'));
backend.add(import('@backstage/plugin-events-backend-module-github'));
~~~

Allow the `github` topic over HTTP transport and configure the webhook secret:

~~~yaml
events:
  http:
    topics:
      - github
  modules:
    github:
      webhookSecret: ${GITHUB_WEBHOOK_SECRET}
~~~

After replacing placeholders with secrets provided from a secret manager/environment variable, configure the GitHub webhook for `push` and `repository` events. The payload URL takes the form:

~~~text
https://backstage.example.com/api/events/http/github
~~~

The GitHub Events module routes the generic `github` topic into specific topics subscribed to by the discovery provider. If using SQS, Pub/Sub, or Kafka instead of HTTP, install the corresponding event transport module and configure subscriptions/topics. Webhooks provide fast updates, while the schedule remains the periodic reconciliation mechanism.

## 5. Configuring GitLab Discovery

GitLab has its own entity provider to scan an instance or group and find repositories/projects containing matching descriptors.

### 5.1. Installation and Backend Module

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-gitlab
~~~

Register the module:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend-module-gitlab'));
~~~

You must configure the GitLab integration with a host and a token that can read projects. The provider ID should be stable, and each configuration can scan a separate group/subgroup.

### 5.2. Configuring the Provider

~~~yaml
integrations:
  gitlab:
    - host: gitlab.com
      token: ${GITLAB_TOKEN}

catalog:
  providers:
    gitlab:
      acmeEngineering:
        host: gitlab.com
        group: acme/engineering
        branch: main
        entityFilename: catalog-info.yaml
        skipForkedRepos: true
        includeArchivedRepos: false
        groupPattern:
          - '^acme/engineering(/.*)?$'
        projectPattern: '.*'
        excludeRepos:
          - acme/engineering/experiments
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 3 }
~~~

Notable fields:

- `host`: host of the configured GitLab integration.
- `group`: group/subgroup to scan; if omitted, the provider may scan the entire instance.
- `branch`: specific branch if pinning the metadata source.
- `entityFilename`: descriptor filename; defaults to `catalog-info.yaml`.
- `groupPattern`/`projectPattern`: regexes to filter groups and projects.
- `excludeRepos`: list of project paths to exclude.
- `skipForkedRepos`: skips forked projects.
- `includeArchivedRepos`: determines whether archived projects are included.
- `schedule`: discovery execution schedule; GitLab documentation requires configuring a schedule for the provider.

If using `useSearch` to find files via the GitLab group search API, note that this feature requires GitLab Premium or Ultimate. Do not enable `useSearch` if the instance's license or API capabilities do not support it.

### 5.3. GitLab Webhooks

GitLab discovery can receive push events for faster updates than scheduled scans. According to current documentation, the supported discovery event is `push`.

To use events:

1. Install the GitLab catalog backend module plugin.
2. Install and configure `plugin-events-backend` along with `plugin-events-backend-module-gitlab`.
3. Add a group- or project-level webhook for push events.
4. Configure the webhook secret in the backend.
5. Enable the HTTP event topic `gitlab` if using HTTP transport.

Install the event module packages:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-events-backend @backstage/plugin-events-backend-module-gitlab
~~~

Register in the backend:

~~~ts
backend.add(import('@backstage/plugin-events-backend'));
backend.add(import('@backstage/plugin-events-backend-module-gitlab'));
~~~

The GitLab module receives the generic `gitlab` topic and routes it by event type, such as `gitlab.push`, for the Catalog discovery provider to process.

Example configuration:

~~~yaml
events:
  http:
    topics:
      - gitlab
  modules:
    gitlab:
      webhookSecret: ${GITLAB_WEBHOOK_SECRET}
~~~

Webhook endpoint format:

~~~text
https://backstage.example.com/api/events/http/gitlab
~~~

The webhook secret must match the secret configured in GitLab and be stored in a secret manager/environment variable. Expose only the necessary endpoint, use HTTPS, and verify the webhook authentication mechanism according to the deployed module.

## 6. Configuring Azure DevOps Discovery

Azure DevOps has its own entity provider to scan organizations/projects/repositories by path. The provider relies on Azure DevOps Code Search, which may not be enabled by default.

### 6.1. Prerequisites Before Configuration

- Enable or install the Azure DevOps Code Search extension.
- Configure the Azure integration with host and token.
- Identify organization, project, repository, branch, and path containing `catalog-info.yaml`.
- If targeting a specific branch, that branch must be included in the repository's Searchable branches list; Azure needs time to index before it becomes searchable.

### 6.2. Installing the Module

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-azure
~~~

Register in the backend:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend-module-azure'));
~~~

### 6.3. Configuring the Provider

~~~yaml
integrations:
  azure:
    - host: dev.azure.com
      token: ${AZURE_TOKEN}

catalog:
  providers:
    azureDevOps:
      acmeServices:
        organization: acme
        project: payments
        repository: service-*
        path: /catalog-info.yaml
        branch: main
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 3 }
~~~

Parameters:

| Key | Meaning |
| --- | --- |
| `organization` | Organization slug or collection |
| `project` | Project to search; supports wildcards |
| `repository` | Repository to search; supports wildcards |
| `path` | Descriptor location; defaults to `/catalog-info.yaml` |
| `branch` | Branch to search |
| `host` | Defaults to `dev.azure.com`; must be declared for on-premise or legacy domains |
| `schedule` | Discovery frequency and timeout |

Multiple provider IDs can be declared for multiple projects or repository groups. Using narrow scopes reduces query volume and keeps experimental repositories out of the Catalog.

## 7. Comparing SCM Discovery Providers

| Capability | GitHub | GitLab | Azure DevOps |
| --- | --- | --- | --- |
| Backend module | `catalog-backend-module-github` | `catalog-backend-module-gitlab` | `catalog-backend-module-azure` |
| Scan scope | Organization or GitHub App | Group/subgroup or instance | Organization, project, repository |
| Descriptor path | `catalogPath`, supports glob | `entityFilename` | `path`, supports wildcards |
| Repository filtering | Regex, branch, topic, visibility | Group/project regex, `excludeRepos`, fork/archive | Project/repository wildcard, branch |
| Execution schedule | `schedule` | `schedule`; required | `schedule` |
| Event discovery | `push` and `repository` events | `push` event | Current provider guide focuses on schedules |
| Special dependencies | GitHub integration and API permissions | GitLab integration token; `useSearch` requires Premium/Ultimate | Azure Code Search and Azure integration |

Configuration key names differ across providers. Do not copy a `github` block directly to `gitlab` or `azureDevOps` and merely swap the host name. Follow the schema and module documentation matching the installed Backstage version.

## 8. Scan Schedules and Webhooks: Combining Both Mechanisms

### 8.1. Scheduled Discovery

A periodic scan schedule acts as a full reconciliation mechanism across the configured scope. Example provider running every 30 minutes:

~~~yaml
schedule:
  frequency: { minutes: 30 }
  timeout: { minutes: 3 }
~~~

- `frequency`: interval between runs.
- `timeout`: maximum duration of a single run.
- `initialDelay`: delays the first run if supported.
- `scope`: concurrency coordination scope, per `SchedulerServiceTaskScheduleDefinition`.

Too short an interval can send excessive requests to the SCM, increase API costs, and quickly hit rate limits. Too long an interval delays the appearance of new repositories or metadata changes.

### 8.2. Webhooks/Events

Webhooks send notifications when changes occur. Providers supporting events can process repository push or repository lifecycle events without waiting for the next scan cycle.

Basic flow:

~~~mermaid
sequenceDiagram
    participant G as Git Provider
    participant H as Backstage Events HTTP
    participant E as Event Router
    participant P as Catalog Discovery Provider
    participant C as Catalog

    G->>H: Webhook push/repository
    H->>H: Verify secret/signature
    H->>E: Publish event topic
    E->>P: Deliver specialized event
    P->>G: Re-read repository/descriptor
    P->>C: Update location set
    C->>C: Process + stitch
~~~

Webhooks do not necessarily carry the entire entity descriptor. Usually the event merely signals that the source changed; the provider queries the SCM to fetch the latest state.

### 8.3. Why Is Scheduled Reconciliation Still Needed?

Webhooks can be lost due to endpoint downtime, wrong secrets, queue errors, or expired delivery retries. Therefore, if a provider supports both events and schedules, use events for fast updates and schedules for periodic reconciliation.

These two mechanisms complement each other:

- Webhooks reduce latency after a specific change.
- Schedules catch changes whose events were never delivered.
- Provider identity and Catalog ownership keep the entity set synchronized in a controlled manner.

## 9. Data Ownership and Deletion Behavior

An entity provider has its own identity and manages the set of entities it emits. The Catalog tracks which provider owns each unprocessed entity. Two providers should not emit the same entity identity.

This becomes critical when:

- A repository is discovered by two providers with overlapping filters.
- A provider ID is renamed.
- A provider is removed from `app-config` or backend modules.
- A repository moves to a different organization/group.
- A repository is deleted or no longer matches filters.

By default, when a provider that supplied entities is no longer configured, the Catalog can automatically delete the entities owned by that provider. You can configure `catalog.orphanProviderStrategy: keep` to retain data when a provider is removed, though a governance and cleanup plan is needed afterward.

~~~yaml
catalog:
  orphanProviderStrategy: keep
~~~

This strategy keeps entities from a provider that is no longer configured. It differs from `catalog.orphanStrategy: keep`, which relates to entities orphaned because a location no longer keeps them alive.

**Do not rename provider IDs arbitrarily.** Before changing or removing a provider, identify the entity set owned by that provider, check whether another provider has replaced it, and decide whether to keep data or delete it along with the source lifecycle.

## 10. Catalog Rules and Allowed Entity Types for Ingestion

By default, the Catalog allows only a few basic kinds such as `Component`, `API`, and `Location`. If descriptors in repositories also contain `Group`, `User`, `System`, `Domain`, `Resource`, or `Template`, those kinds must be allowed via Catalog rules.

Example:

~~~yaml
catalog:
  rules:
    - allow:
        - Component
        - API
        - Location
        - Group
        - User
        - System
        - Domain
        - Resource
        - Template
~~~

**Note:** when `catalog.rules` is declared, this list replaces the default list. Thus you must include `Component`, `API`, and `Location` again if the organization still wants to ingest those kinds. Specific rules can be placed on a static location when restricting kinds per source.

A discovery provider finding a file does not mean every entity inside the file is accepted. If an entity kind is rejected by rules, investigate Catalog logs/pipeline rather than modifying SCM filters.

## 11. Security and Limiting Discovery Scope

Discovery has read access across many repositories, so credentials and search scopes must be governed like a backend integration.

### 11.1. Least-Privilege Credentials

- Use a GitHub App with `Contents: Read-only` where appropriate; if using a PAT, grant only scopes required for the repositories to be read.
- GitLab tokens should only have read access to the groups/projects being synced.
- Azure tokens should only grant code/repository read permissions within the organization scope.
- Store credentials in a secret manager or backend environment variables.
- Never put tokens into Catalog annotations, descriptors, frontend config, or logs.

### 11.2. Restricting Scanned Repositories

- Select explicit organizations/groups/projects.
- Filter repositories by naming convention or topic.
- Scan only branches considered official metadata sources.
- Exclude forks, archived repositories, or experiments if unnecessary.
- Use specific `catalogPath` values instead of broad wildcards when possible.
- Split multiple provider IDs by team or domain if permissions and ownership differ.

### 11.3. Securing Webhooks

- Subscribe only to required events.
- Enable HTTPS on the event-receiving endpoint.
- Use a webhook secret and verify requests per the module.
- Restrict endpoint access via ingress/WAF where appropriate.
- Do not trust webhook payloads as validated entity data; the provider should re-query the SCM source.
- Monitor delivery failures and event queue backlogs.

### 11.4. API Rate Limits and Scale

GitHub enforces per-credential API limits; discovery documentation cites a common threshold of 5,000 requests per hour for several credential types, potentially higher with Enterprise. Discovery can generate many requests proportional to the number of repositories/locations, so overly frequent scan schedules easily cause throttling.

When scaling up:

- Monitor the number of repositories scanned, run duration, and rate-limit errors.
- Tune frequency, timeout, and page size as needed.
- Use a GitHub App if suitable for your auth model and API limits.
- Avoid scanning the same repositories redundantly across multiple providers.
- Consider an incremental provider if sources are massive and require appropriate pagination/backoff.

## 12. Verifying Discovery After Configuration

Follow these steps in sequence to pinpoint errors in the right layer.

### Step 1 — Verify the Module Is Loaded

Confirm the provider package is in the backend's dependencies and the module is added to backend initialization. Check startup logs for import or provider configuration errors.

### Step 2 — Verify Integration and Credentials

- Does the host in the provider match the host in `integrations`?
- Is the token valid and authorized to read repositories?
- For a GitHub App, is the App installed on the target organization/repositories?
- For Azure DevOps, is Code Search active and has the branch been indexed?
- For GitLab, does the token have group/project read permissions and is `schedule` configured?

### Step 3 — Verify Filters and Paths

Take a known repository containing a descriptor and compare:

- Is the organization/group/project within the provider's scope?
- Does the repository name match the regex/wildcard?
- Does the searched branch exist and contain the file?
- Does `catalogPath`/`entityFilename`/`path` have the exact casing and path?
- Does the repository have a topic/visibility/archive state that causes filters to exclude it?

Start with one test repository and an explicit path, then expand the scope.

### Step 4 — Verify Locations Were Discovered

After a provider run, look up locations or entities via the Catalog UI/API. You can inspect entities:

~~~bash
curl -sS \
  "http://localhost:7007/api/catalog/entities/by-query?filter=kind=component&limit=20"
~~~

If the entity reference is known:

~~~bash
curl -sS \
  "http://localhost:7007/api/catalog/entities/by-name/component/default/payment-api"
~~~

Location and entity APIs reflect Catalog state after processing stages. A provider logging that it found a file does not prove the entity finished processing/stitching.

### Step 5 — Investigate Invalid Descriptors

If the location appeared but the entity is missing from the Catalog:

- Check whether the YAML parses cleanly.
- Check `apiVersion`, `kind`, and `metadata.name`.
- Check whether Catalog rules allow the kind.
- Check whether the entity reference collides with an entity emitted by another provider.
- Inspect backend logs and Unprocessed Entities to distinguish pending from failed.
- Check read permissions for files referenced relatively from the descriptor.

### Step 6 — Verify Events and Execution Schedule

For webhooks:

- Confirm the callback URL is reachable from the SCM.
- Confirm the secret matches.
- Check Recent Deliveries on the SCM side.
- Check the endpoint HTTP response and published event topic.
- Confirm the provider receives the event and triggers a refresh.

For schedules:

- Confirm the provider has a valid schedule.
- Check the latest run, duration, and timeout.
- Look for API rate limits/throttling.
- Wait for the provider to finish and Catalog processing/stitching to complete.

## 13. Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| No repositories discovered | Provider module not installed, invalid token, or wrong host | Check backend module, integration host, and credentials |
| Some repositories are missed | Regex/filter mismatch, visibility/topic not met | Compare specific repository against filters |
| Repository has file but no location | Wrong branch or `catalogPath`; provider could not find file | Verify path on the right branch and provider config |
| Location exists but entity does not appear | Invalid YAML, kind not allowed, or processing pending/failed | Check Catalog rules, logs, and Unprocessed Entities |
| Entities vanish after config change | Provider ID renamed/removed or repo no longer matches filter | Check provider ownership and `orphanProviderStrategy` |
| Discovery is slow | Schedule interval too long, API throttling, or overly broad scan | Adjust filters, page size, frequency, and credentials |
| GitHub webhook does not trigger updates | Missing events module, wrong topic, or webhook not sending push/repository events | Check endpoint, secret, module, and Recent Deliveries |
| GitLab webhook has no effect | Missing event router/module or wrong webhook secret | Check events backend module and `gitlab.push` |
| Azure cannot find file on branch | Code Search not enabled or branch not yet indexed | Enable Code Search and wait for indexing |
| Duplicate/conflicting entity | Two providers or locations emit the same entity ref | Designate one authoritative source and remove overlap |

## 14. Designing Organizational Discovery Conventions

An organization should publish clear conventions so teams know how to onboard to the Catalog.

Example:

| Convention | Recommended Value |
| --- | --- |
| Descriptor name | `catalog-info.yaml` |
| Default location | Repository root |
| Primary branch | `main` |
| Opt-in topic | `backstage-catalog` |
| Required owner | Group or User existing in the Catalog |
| Component name | Stable service name, lowercase with hyphens |
| Metadata changes | Pull requests and code review |
| Archived repositories | Do not auto-ingest or mark `lifecycle: deprecated` per policy |
| Source of truth | Git repository or authoritative registry system |

You can provide a Software Template to pre-populate `catalog-info.yaml` when creating a new repository. That way, the discovery provider picks up the entity as soon as the file is merged into the configured branch.

For legacy repositories, run discovery in a trial mode with narrow filters and inspect owner/metadata quality before expanding. Do not turn on organization-wide scanning from day one without descriptor conventions and a plan for non-compliant repositories.

## 15. Hands-On Exercise

A company has a GitHub organization `acme` with 500 repositories. The platform team wants to automatically bring service repositories with `catalog-info.yaml` at the root of the `main` branch into the Catalog. Experimental repositories and forks must be excluded. When teams push descriptor changes, the Catalog should update promptly; every 30 minutes, full scope reconciliation must still run.

Design:

1. The backend module and GitHub integration to install.
2. Appropriate provider ID, organization, `catalogPath`, and filters.
3. Execution schedule frequency/timeout.
4. Event modules, webhook topics, and endpoint to configure.
5. Minimum GitHub App or PAT permissions.
6. Catalog rules if descriptors contain Component, Group, System, and Resource entities.
7. Verification scenarios for a discovered repository, a broken descriptor, and an archived repository.
8. How to handle removing the provider from `app-config`.

**Reference hints:** use the GitHub entity provider with a stable ID, path `/catalog-info.yaml`, branch `main`, and filters by topic/repository. Install `catalog-backend-module-github`; if using events, install the Events backend and GitHub events module to receive `push`/`repository` events with a webhook secret. Keep a 30-minute schedule for reconciliation. A GitHub App only needs `Contents: Read-only` for selected repositories. Add required kinds to Catalog rules while preserving `Component`, `API`, and `Location`. Before removing a provider, identify the entity set owned by the provider and decide whether to retain or delete data.

## 16. Key Takeaways

- Discovery providers scan SCMs to find descriptors by organization/group/project, repository, branch, and path.
- Providers emit locations; the Catalog reads descriptors and then validates, processes, and stitches them into entities.
- Static locations fit small lists, while providers fit discovery at the scale of many repositories.
- GitHub, GitLab, and Azure DevOps have different modules, config fields, filters, and event support.
- Schedules act as reconciliation; webhooks reduce latency but require proper secrets, event modules, and endpoints.
- Credentials need least-privilege read permissions, scan scopes must be bounded, and API rate limits must be monitored.
- A provider ID is the dataset identifier owning entities; renaming or removing a provider can delete the entities it manages.
- Descriptors remain metadata sources that owning teams must maintain through Git workflows.

## References

1. [Backstage — GitHub Discovery](https://backstage.io/docs/integrations/github/discovery/) — GitHub Entity Provider, installation, catalogPath, filters, schedule, webhook events, and rate limits.
2. [Backstage — GitLab Discovery](https://backstage.io/docs/integrations/gitlab/discovery/) — GitLab Entity Provider, group/project filters, schedule, and push events.
3. [Backstage — Azure DevOps Discovery](https://backstage.io/docs/integrations/azure/discovery/) — Azure provider, Code Search, project/repository/path, and branch indexing.
4. [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/) — static locations, catalog rules, provider options, readonly, and orphan provider strategy.
5. [Backstage — External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/) — choosing entity providers, processors, and incremental providers.
6. [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/) — ingestion, processing, stitching, and provider-based data ownership.
7. [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/) — overview of ways to bring components into the Catalog and metadata maintenance responsibilities.
