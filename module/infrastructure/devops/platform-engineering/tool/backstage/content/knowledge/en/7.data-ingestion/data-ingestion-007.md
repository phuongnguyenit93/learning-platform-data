# Tuning Sync Schedules and Limiting Discovery Scope

## 1. Why Tune Discovery Schedules and Scope?

In the **DEVOPS_BACKSTAGE** module, the Software Catalog serves as the central lookup directory for services, libraries, APIs, owning teams, and system relationships. Metadata typically lives in `catalog-info.yaml` alongside source code, while repositories and organizational data may be stored in GitHub, GitHub Enterprise, GitLab, or another internal system.

When an organization has only a few repositories, manually registering each location may suffice. As the count grows to hundreds or thousands of repositories, the platform team needs to automatically discover entities, sync changes, and control which repositories enter the Catalog.

If discovery runs too frequently, Backstage can send excessive requests to the Git provider, hit rate limits, and load the backend. If it runs too infrequently, the Catalog displays stale metadata longer. If the discovery scope is too broad, the portal may ingest experimental repositories, forks, archived repos, or out-of-scope projects. If the scope is too narrow, critical services may fail to appear.

This lesson focuses on:

- Selecting the right source types and providers to synchronize the Catalog.
- Tuning `frequency`, `timeout`, `initialDelay`, and `scope` of provider schedules.
- Limiting discovery by organization, branch, repository, catalog path, topic, visibility, and archive state.
- Distinguishing provider schedules from the Catalog's entity processing loop.
- Managing orphaned entities or entities removed from the sync source.
- Monitoring rate limits, processing errors, and update latency.

## 2. Software Catalog Ingestion Flow

The Catalog does not merely read YAML and display it immediately. Data passes through stages:

~~~mermaid
flowchart LR
    SRC["Data source<br/>Git / GitHub / LDAP / internal systems"]
    PROV["Entity provider<br/>Discovery and sync"]
    RAW["Input entity<br/>Unprocessed"]
    PROC["Processing loop<br/>Policies and processors"]
    STITCH["Stitching<br/>Consolidate entities and relations"]
    DB["Catalog database"]
    API["Catalog API"]
    UI["Backstage portal"]
    SRC --> PROV --> RAW --> PROC --> STITCH --> DB --> API --> UI
~~~

### 2.1. Entity Provider: Fetching Data from Sources

An **Entity provider** is responsible for discovering and introducing raw entities from authoritative sources into the Catalog. The provider decides how and when to fetch data: on a schedule, via webhooks/events, or both. The provider also reports entities added, updated, or removed from the dataset it manages.

Examples:

- The GitHub discovery provider scans an organization or GitHub App to find repositories with descriptor files.
- An internal provider can sync Users/Groups from an HR system.
- An LDAP provider can read a directory service periodically.
- A custom-built provider can fetch data from an internal service management API.

Each provider has a stable identifier so the Catalog knows which entity comes from which source. Providers manage separate entity buckets; one entity should not be emitted by multiple providers as if both owned the same record.

### 2.2. Processor: Processing Ingested Entities

After ingestion, entities enter a queue for the **processing loop** to run policies and processors. Processors can read, validate, append annotations, transform data, create relations, or emit child entities. Processors run repeatedly on already-ingested entities; they are not the primary mechanism for periodically scanning entire external systems.

### 2.3. Stitching: Building the Final Entity

Stitching merges processed entity data, errors, and relations into the final output returned by the Catalog API. Entities that have not finished processing/stitching may not yet appear completely in the API/UI.

Key point to remember: **provider schedule, processing interval, and stitching strategy are three distinct mechanisms**. Adjusting one schedule does not automatically change the other two.

## 3. Source Types and How to Choose an Ingestion Method

Backstage supports several ways to bring data into the Catalog:

| Ingestion Method | When to Use | Characteristics |
| --- | --- | --- |
| Static locations in `catalog.locations` | Small, fixed number of locations or bootstrapping | Declares descriptor URLs in app-config; changed by editing configuration |
| User-registered locations | Users register existing repositories/descriptors | Fits controlled import workflows |
| Entity provider | Need to sync a remote data source on a schedule or events | Provider manages its own entity set and can add/update/delete |
| Custom processor | Need to read custom locations, enrich metadata, or validate entities in pipeline | Runs in processing loop; does not replace providers for syncing external sources |
| Incremental entity provider | Very large data sources with pagination requiring backoff control | Reads in bursts, commits deltas, avoids holding entire dataset in memory |

If the organization already has a software management or HR system as the authoritative source, an entity provider is usually better than copying data into many manual YAML files. If you only need to declare a few special repositories, static locations can be simpler.

## 4. Configuring Provider Sync Schedules

Discovery providers typically accept a `schedule` field structured as `SchedulerServiceTaskScheduleDefinition`. Key properties:

| Property | Meaning | How to Choose |
| --- | --- | --- |
| `frequency` | Interval or cron expression between runs | Choose based on data change rate and upstream API limits |
| `timeout` | Maximum duration for a single run before the scheduler considers it expired and allows a new run to take over | Set long enough for normal scans, with an upper bound |
| `initialDelay` | Wait time before a worker's first run | Used to prevent heavy tasks from starting simultaneously after deploy |
| `scope` | Coordination/locking scope across workers | `global` so only one worker runs at a time; `local` so each host runs independently |

### 4.1. Frequency

`frequency` supports durations, cron expressions, or manual triggers per the Scheduler Service. Example:

~~~yaml
schedule:
  frequency: { minutes: 30 }
  timeout: { minutes: 5 }
~~~

This schedule asks the provider to run roughly every 30 minutes. This cadence is best-effort; the scheduler attempts to avoid overlapping runs. If the previous run is still active, the next one may be delayed. Do not treat `frequency` as a guarantee that every scan starts on the exact second.

To use cron, configure:

~~~yaml
schedule:
  frequency:
    cron: '0 */2 * * *'
  timeout: { minutes: 10 }
~~~

This example requests execution at minute 0 every two hours. Verify cron syntax against the Scheduler Service of your Backstage version.

### 4.2. Timeout

`timeout` limits how long an invocation is considered to hold the execution lock. Once the timeout expires, the scheduler releases the task so a new invocation can take over, potentially on another worker. Timeout should not be assumed to forcefully cancel all ongoing upstream requests; the provider must handle cancellation signals, retries, and network errors appropriately.

Too short a timeout can cause large scans to repeatedly expire. Too long a timeout can delay the next retry if a task hangs. Choose a value based on observed runtimes, repository count, and API speed.

### 4.3. Initial Delay

`initialDelay` gives a worker time to stabilize after startup before beginning heavy tasks. This delay is per-worker. With `scope: global`, another already-running worker can still execute the task; thus `initialDelay` is not a way to pause discovery across the entire cluster.

### 4.4. Global and Local Scope

- `global` is the default. The scheduler attempts to ensure only one worker host runs the task at a time cluster-wide, distributing runs across hosts.
- `local` does not coordinate locks across hosts. Each host runs on its own schedule, though the scheduler still avoids overlapping runs on the same host.

For discovery reading a shared GitHub organization or common source, `global` is usually appropriate to prevent multiple backend replicas from scanning the same source simultaneously. Choose `local` only when the task genuinely needs to run on every host or has its own coordination mechanism.

Example `local` configuration:

~~~yaml
schedule:
  frequency: { minutes: 15 }
  timeout: { minutes: 5 }
  scope: local
~~~

If there are three backend hosts, a local schedule can trigger three independent discovery runs every cycle. Calculate total load on the external source before choosing this option.

## 5. Limiting GitHub Discovery Scope

The GitHub discovery provider scans an organization or GitHub App and registers entities found at configured descriptor paths. This is a popular choice for automatically discovering repositories instead of manually adding individual locations.

The GitHub provider must be installed in the backend:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github
~~~

And loaded alongside the Catalog backend:

~~~ts
// packages/backend/src/index.ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github'));
~~~

### 5.1. Example Configuration by Organization and Filters

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}

catalog:
  providers:
    github:
      platformEngineering:
        organization: acme
        catalogPath: '/catalog-info.yaml'
        filters:
          branch: main
          repository: '^(platform|payments|commerce)-.*$'
          topic:
            include:
              - backstage-catalog
            exclude:
              - archived
              - experiments
          visibility:
            - private
            - internal
          allowArchived: false
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 5 }
          initialDelay: { seconds: 30 }
          scope: global
        pageSizes:
          repositories: 15
~~~

This example is illustrative; tokens must be injected from a secret manager or secure environment variables—never commit real values to Git. The GitHub integration needs a Personal Access Token with repository read permission (minimum `repo` scope per current guides) or a GitHub App with `Contents: Read-only` permission.

### 5.2. Meaning of Each Filter

| Property | Scope Limitation |
| --- | --- |
| `organization` | Organization/account to scan; each organization can have its own provider ID |
| `app` | GitHub App used for discovery; used instead of `organization` in corresponding provider config |
| `host` | GitHub Enterprise host declared in `integrations.github` |
| `catalogPath` | Descriptor file path to locate; defaults to `/catalog-info.yaml` |
| `filters.branch` | Reads only the specified branch; branch names must not contain `/` |
| `filters.repository` | Regular expression filtering by repository name |
| `filters.topic.include` | Accepts only repositories having at least one topic in the include list |
| `filters.topic.exclude` | Excludes repositories having at least one topic in the exclude list; exclude takes precedence over include |
| `filters.visibility` | Accepts only repositories with `private`, `internal`, or `public` visibility in the list |
| `filters.allowArchived` | Allows archived repositories; defaults to `false` |
| `validateLocationsExist` | Verifies location existence before emitting; cannot be combined with wildcards in `catalogPath` |

A provider ID like `platformEngineering` is the identifier key for a configured provider instance, allowing multiple GitHub provider configurations in one backend. Choose descriptive IDs indicating source or organization; do not omit the provider ID level unnecessarily, as Backstage will default to ID `default`.

### 5.3. Limiting `catalogPath` with Globs

If repositories store descriptors in different directories, `catalogPath` can use wildcards:

~~~yaml
catalog:
  providers:
    github:
      platformEngineering:
        organization: acme
        catalogPath: '/services/**/catalog-info.yaml'
        filters:
          branch: main
          repository: '^platform-.*$'
        schedule:
          frequency: { hours: 1 }
          timeout: { minutes: 10 }
~~~

Some examples:

| Pattern | Search Scope |
| --- | --- |
| `/catalog-info.yaml` | Descriptor at repository root |
| `/services/*/catalog-info.yaml` | One subdirectory level inside `services` |
| `/services/**/catalog-info.yaml` | Multiple subdirectory levels |
| `/**/*.yaml` | YAML files at many levels, risking overly broad scope |

Wildcards fit monorepo layouts, but overly broad patterns can cause the provider to pick up non-descriptor files. If `validateLocationsExist: true` is enabled, wildcards are unsupported due to GitHub API limitations when querying repository objects.

### 5.4. Pagination and API Limits

`pageSizes.repositories` adjusts how many repositories are fetched per GitHub GraphQL query page. The default is 25; lower this value if encountering `RESOURCE_LIMITS_EXCEEDED` errors or when needing smaller query payloads.

GitHub enforces API rate limits; current discovery documentation cites 5,000 requests per hour for several auth types, potentially higher for Enterprise or GitHub Apps depending on permissions and token type. Each discovery run can make requests proportional to the number of repositories/locations. At scale, balance:

- Scan frequency.
- Number of repositories in the organization.
- Number of descriptor files per repository.
- GraphQL page size.
- Credential type and actual rate limits.
- Number of provider instances and configured organizations.

Do not simply raise timeouts to solve rate limits; timeouts do not increase GitHub quota. Narrow scope, lower frequency, tune page size, or use an appropriate GitHub App.

## 6. Event-Driven Sync and Periodic Schedules

The GitHub provider supports receiving events such as `github.push` and `github.repository` when configured with the Events backend and GitHub Events module. Webhooks allow Backstage to react faster to repository changes instead of waiting for the next discovery cycle.

Illustrative event flow:

~~~mermaid
flowchart LR
    GH["GitHub repository"] -- "push / repository webhook" --> WH["Events endpoint"]
    WH --> EVT["Events backend<br/>GitHub module"]
    EVT --> GP["GitHub discovery provider"]
    GP --> CAT["Catalog ingestion"]
    CAT --> UI["Portal updates"]
    SCH["Scheduled discovery"] --> GP
~~~

To use events, you need to:

1. Configure a GitHub webhook for `push` and `repository` events.
2. Install `@backstage/plugin-events-backend` and `@backstage/plugin-events-backend-module-github`.
3. Configure the appropriate endpoint/event topic, typically `/api/events/http/github`.
4. Set up a webhook secret and verify request signatures.
5. Monitor GitHub's Recent Deliveries and Events backend logs.

Event-driven updates reduce latency on changes, while periodic schedules keep discovery reconciling the source. Verify the exact provider behavior in your running version; do not assume webhooks replace the entire schedule or guarantee zero missed events.

## 7. Distinguishing Provider Schedule from `processingInterval`

This is a frequent confusion when tuning Catalog update speeds:

| Configuration | Affects | When to Tune |
| --- | --- | --- |
| `catalog.providers.<provider>.<id>.schedule` | Provider schedule for scanning external sources and emitting entities | When adjusting discovery/sync cadence |
| `catalog.processingInterval` | Processing loop cadence running processors over ingested entities | When adjusting entity re-processing frequency |
| `catalog.stitchingStrategy.pollingInterval` | Worker polling cadence for entities needing stitching | When tuning the entity finalization pipeline |
| `catalog.stitchingStrategy.stitchTimeout` | Lease duration of a stitching job | When changing how long a worker can hold a stitch task |

Example:

~~~yaml
catalog:
  providers:
    github:
      platformEngineering:
        organization: acme
        catalogPath: '/catalog-info.yaml'
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 5 }

  processingInterval: { minutes: 20 }

  stitchingStrategy:
    pollingInterval: { seconds: 1 }
    stitchTimeout: { minutes: 1 }
~~~

Here, the provider asks to scan GitHub roughly every 30 minutes; the processing loop has a suggested 20-minute cadence; the stitching worker polls every second. These are three different stages, and do not imply an entity will appear exactly 1 second or 20 minutes after a GitHub change.

`processingInterval` is a suggested minimum interval; the Catalog may multiply it by a small factor and randomize timing to spread load. If the system is overloaded, actual times will be longer. Setting it too low can consume rate limits of external systems queried by processors.

## 8. Limiting Scope with Catalog Rules and Provider Options

### 8.1. Catalog Rules Control Permitted Entity Kinds

`catalog.rules` restricts which entity types are permitted into the Catalog. By default, the Catalog permits `Component`, `API`, and `Location`. If `catalog.rules` is declared, the new list replaces the default; thus you must re-include any default kinds still required.

~~~yaml
catalog:
  rules:
    - allow: [Component, API, System, Domain, Resource, Location, Template]
~~~

Rules can be applied per location. For example, allowing Groups only from an `org-data` file:

~~~yaml
catalog:
  rules:
    - allow: [Component, API, System, Domain, Resource, Location, Template]
  locations:
    - type: url
      target: https://github.com/acme/org-data/blob/main/org-data.yaml
      rules:
        - allow: [Group, User]
~~~

Rules control kinds; they do not replace a discovery provider's repository/branch/topic filters. These two layers complement each other: providers limit which sources/files are scanned, while rules limit which entity types are accepted.

### 8.2. Disabling a Provider with `providerOptions`

An entity provider can be disabled via configuration:

~~~yaml
catalog:
  providerOptions:
    github:
      disabled: true
~~~

The provider name must match the provider registered in the backend. Check the configuration and schema of the provider version in use; some providers have multiple instances with different provider IDs.

### 8.3. Disabling or Ordering Processors

`catalog.processorOptions` controls processors, not entity providers:

~~~yaml
catalog:
  processorOptions:
    myCompanyMetadataProcessor:
      disabled: false
      priority: 10
~~~

Lower priority runs first; default is 20. Adjust only when you understand what the processor does and have ordering dependencies. Do not use processor priority to limit repository discovery counts.

## 9. Orphans, Entity Deletion, and Inactive Data Sources

Narrowing discovery scope can cause a repository or entity to stop being discovered by a provider. Understand how the Catalog handles disappearing data to avoid accidental deletion or retaining stale metadata.

### 9.1. Orphans from the Processing Graph

An entity can become orphaned when its parent stops emitting that child entity, for example:

- A `catalog-info.yaml` file is moved, but the registered location has not been updated.
- A parent Location removes a target pointing to a child entity.
- A processor scanning an external system no longer finds a previously existing User/Group.

When no parent retains an entity, the Catalog attaches the `backstage.io/orphan: 'true'` annotation. By default, the Catalog automatically deletes orphaned entities; you can retain them with:

~~~yaml
catalog:
  orphanStrategy: keep
~~~

Failure to read a single file or broken YAML does not automatically make an entity an orphan. The Catalog can record processing errors on the existing entity for owners to investigate.

### 9.2. Provider-Managed Entities

An entity provider manages a dedicated bucket. When the provider reports an entity removed from its bucket, the Catalog performs eager deletion of the entity and derived data created from it if no other parent retains it. This mechanism differs from orphaning caused when a processor stops emitting a child entity.

If a provider is removed from configuration, entities supplied by that provider are removed from the Catalog by default. To retain these entities, configure:

~~~yaml
catalog:
  orphanProviderStrategy: keep
~~~

If a provider previously ingested data and you now want to pause runs while keeping entities, Backstage documentation recommends adding the provider back and setting a very large schedule interval instead of immediately deleting the provider configuration.

### 9.3. Readonly Mode

If Backstage serves as a mirror of an authoritative data source and you do not want users manually registering/removing locations via the Catalog API, enable:

~~~yaml
catalog:
  readonly: true
~~~

Readonly mode disables registering and deleting locations via the Catalog API. Plugins that rely on the API to create, update, or delete locations may no longer behave as before. This mode is not a discovery filter; providers and static locations still require proper configuration.

## 10. Designing Schedules and Scopes by Scale

There is no single optimal frequency for every organization. Start from data change rates and API call costs:

| Source Type | Reference Starting Schedule | Scope |
| --- | --- | --- |
| GitHub org with a few dozen repos | 30–60 minutes | Select primary branch, repos with catalog topic |
| GitHub Enterprise with hundreds of repos | 1–2 hours, with webhooks if fast updates are needed | Repo regex, visibility, archived, `catalogPath` |
| HR system changing daily | Scheduled every few hours or event-driven | Only active groups/users and necessary fields |
| Data source with tens of thousands of entities | Incremental provider, multiple bursts | Pagination, backoff, and delta updates |
| Fixed static locations | Loaded from config at backend startup | Declare only required locations |

These intervals are starting points for experimentation, not mandatory Backstage defaults. Measure runtimes, API requests, entity counts, and actual latency, then tune.

### Tuning Workflow

1. **Measure baseline:** record repository count, descriptor count, entity count, scan duration, and source request count.
2. **Narrow scope first:** exclude forks, archived repos, unnecessary branches, and repositories lacking standard metadata.
3. **Set appropriate schedules:** pick `frequency` from change velocity; `timeout` from observed runtime; `initialDelay` to stagger startup load.
4. **Choose scope:** prefer `global` for tasks reading shared sources; `local` only with a clear reason.
5. **Monitor rate limits:** watch responses/API quotas and adjust page size, credentials, or frequency.
6. **Verify Catalog outcomes:** confirm new entities appear, changed entities update, and removed sources follow the chosen orphan strategy.
7. **Expand incrementally:** add new organizations/provider IDs after the current provider stabilizes.

## 11. Monitoring and Troubleshooting

Signals to monitor:

| Signal | What It Indicates |
| --- | --- |
| Last run time and next scheduled run | Whether the provider runs on its expected cadence |
| Duration per invocation | Whether timeout is sufficient and workload is growing |
| Discovered repository/location/entity counts | Whether scope is abnormally wide or narrow |
| HTTP 403/429 or rate-limit responses | Missing credential permissions or API quota reached |
| Unprocessed/processed/stitched entity counts | Whether the pipeline keeps up with ingested data |
| Entities with processing errors/orphans | Whether metadata, sources, or relations have issues |
| Provider logs/events | Which repos were skipped, unreadable files, recurring errors |

Remediation approaches:

- **Discovery misses repositories:** check organization/App, provider ID, branch, regex, topic, visibility, and `catalogPath`.
- **Cannot read `catalog-info.yaml`:** check GitHub App/PAT permissions, integration host, branch, path, and `Contents` read access.
- **Hitting rate limits:** decrease frequency, narrow repositories, lower page size, consider a GitHub App, or split organizations into scoped providers.
- **Task timeout:** measure repo counts and query times, raise timeout reasonably, split scope, or switch to an incremental provider.
- **Entities disappear after filter change:** check provider buckets and `orphanProviderStrategy` before concluding a processing bug.
- **Entities show errors or fail to update:** inspect processing errors, processor logs, event logs, and the stitching queue.
- **Entities reappear after deletion:** identify which source/parent still manages the entity; remove the location or update the authoritative source instead of deleting only the output entity.

Backstage can emit events when the Catalog encounters errors. You can subscribe via the Events backend to centralize logs/alerts, while using Unprocessed Entities and entity status to aid investigation. Never rely solely on entity counts on the Catalog page to conclude a provider synced cleanly.

## 12. Deployment Example for DEVOPS_BACKSTAGE

Suppose organization `acme` has three repository groups:

- `platform-*`: platform tools and libraries.
- `payments-*`: payment services.
- `commerce-*`: commerce services.

The platform team wants to ingest only repositories on the `main` branch, with `catalog-info.yaml` at root, topic `backstage-catalog`, `private`/`internal` visibility, and excluding archived repositories.

A suitable configuration:

~~~yaml
catalog:
  providers:
    github:
      acmePlatform:
        organization: acme
        catalogPath: '/catalog-info.yaml'
        filters:
          branch: main
          repository: '^(platform|payments|commerce)-.*$'
          topic:
            include:
              - backstage-catalog
            exclude:
              - experiments
          visibility:
            - private
            - internal
          allowArchived: false
        schedule:
          frequency: { minutes: 45 }
          timeout: { minutes: 8 }
          initialDelay: { seconds: 60 }
          scope: global
        pageSizes:
          repositories: 20
~~~

If multiple organizations need discovery, create a separate provider ID per organization or use a GitHub App configuration as supported by the provider. Do not lump all sources into one overly broad regex when teams have different ownership and lifecycle rules.

For HR systems, use a separate provider and schedule matched to HR data change frequency. Never use the GitHub schedule to govern an LDAP provider or metadata processor; each source can have its own cadence and sync method.

## 13. Guided Practice Exercise

Configure discovery for a Backstage portal with GitHub organization `acme`:

1. Install the GitHub catalog backend module and set up the GitHub integration with least-privilege repository read credentials.
2. Create provider ID `platformEngineering` and scan only branch `main`.
3. Use a regex accepting only repositories starting with `platform-` or `payments-`.
4. Ingest only repositories with topic `backstage-catalog`, exclude topic `experiments`, and skip archived repositories.
5. Search only `catalog-info.yaml` at root; then test glob `/services/**/catalog-info.yaml` and observe the difference.
6. Set schedule to 30 minutes, timeout 5 minutes, initialDelay 30 seconds, scope `global`.
7. Lower `pageSizes.repositories` to 10 if testing hits resource limits.
8. Compare the provider schedule with `catalog.processingInterval` and `catalog.stitchingStrategy.pollingInterval`.
9. Test removing a repository from the filter scope and observe how the provider handles the entity.
10. Test `orphanProviderStrategy: keep` in a test environment to understand the effect when a provider is unconfigured.

**Expected outcome:** learners can pick the right ingestion method, set appropriate sync schedules, bound discovered repositories and descriptors, explain the impact of provider scope, and safely handle data disappearing from sources.

## References

- [Backstage – Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage – GitHub Discovery](https://backstage.io/docs/integrations/github/discovery/)
- [Backstage – External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/)
- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [Backstage – Incremental Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/incremental-entity-providers/)
- [Backstage – SchedulerServiceTaskScheduleDefinition](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.SchedulerServiceTaskScheduleDefinition.html)
- [Backstage – GitHub Integration](https://backstage.io/docs/integrations/github/locations/)
