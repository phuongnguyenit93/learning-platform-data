# Distinguishing Durable Data, Cache, and Rebuildable Data

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** Storage and Scheduled Tasks  
> **Goal:** Choose the right storage strategy for Backstage backend plugins by distinguishing business-critical data requiring long-term retention, disposable cache data, and derived data that can be rebuilt from sources. This lesson applies to per-plugin databases, Cache Service, Scheduler Service, projections, backups, migrations, and multi-replica backend operations.

## 1. Why Classify Data Before Choosing Storage?

A backend plugin might store deployment requests, Catalog sync state, GitHub API responses, dashboard metrics, search indexes, or ownership summaries. These datasets have different lifecycles and criticality levels.

If you store everything in the database, the system incurs backup, migration, and cleanup overhead even for data that can be regenerated. If you put everything in a cache, a restart, eviction, or TTL expiration can wipe out deployment requests or business state. If you persist projections without documenting their source and rebuild procedure, operations teams will not know what needs restoring after an incident.

Before choosing where to store data, answer three questions:

1. **Who is the authoritative source?** Is this data the plugin's original record, or a copy from Git, Catalog, CI/CD, IdP, or cloud APIs?
2. **What is the impact of data loss?** Does it lose requests, approvals, audit trails, or business progress?
3. **Where can it be rebuilt from?** Do a source of truth, workflow, version, and checkpoints exist to reconstruct the data?

This is a decision about data semantics before it is a decision about storage technology.

## 2. Distinguishing Three Concepts: Durable, Cache, and Rebuildable

These three concepts do not sit strictly along a single axis:

- **Durable:** data preserved across restarts, deployments, and failures within designed backup/retention limits.
- **Cache:** a copy used to speed up reads or reduce load. The system must behave properly when the cache is empty, expired, or cleared.
- **Rebuildable:** data computed from one or more other sources with a deterministic reconstruction process.

A projection can be stored durably in PostgreSQL yet still be rebuildable data. Conversely, Redis can be configured with infrastructure-level persistence, yet data in Cache Service retains cache semantics and does not become an authoritative source of truth.

| Category | Role | On Data Loss | Typical Suitable Storage |
| --- | --- | --- | --- |
| Durable business data | Preserves original state, history, and decisions | Must restore from backup or business process | Persistent database |
| Cache | Reduces latency and upstream load | Reload from source, recompute, or return uncached result | Backstage Cache Service |
| Rebuildable projection | Serves fast queries, reports, or indexes | Re-run projection build pipeline | Database/index/object storage depending on size |
| Rebuildable artifact | Stores build/publish outputs for distribution | Rebuild from source and pipeline | Object storage or artifact store |
| Recoverable progress state | Tracks checkpoints, cursors, and processed runs | Resume from durable checkpoint | Database; cache only auxiliary |

Do not infer from the word "persistent" that data is an authoritative source. Explicitly document the source of truth, retention, rebuild procedure, and owner for each data category.

## 3. Storage Selection Decision Tree

~~~mermaid
flowchart TD
  Data["Data to store"]
  Truth{"Is it an original record or business state that must be kept?"}
  Rebuild{"Can it be fully rebuilt from an authoritative source?"}
  Hot{"Only needed for speed and disposable anytime?"}
  DB["Persistent database<br/>backup + migration"]
  Projection["Projection / index / artifact<br/>rebuild pipeline"]
  Cache["Cache<br/>TTL + miss handling"]
  Design["Design source, checkpoints, and recovery workflow"]
  Data --> Truth
  Truth -->|Yes| DB
  Truth -->|No| Rebuild
  Rebuild -->|Yes| Projection
  Rebuild -->|Unclear| Design
  Rebuild -->|No| DB
  Projection --> Hot
  Hot -->|Yes| Cache
  Hot -->|No| Projection
~~~

Interpretation:

- If losing data loses requests, approvals, history, or business progress, store it durably.
- If data is merely a copy for fast reads, use cache with a cache-miss path.
- If data is derived from other sources, define a rebuild pipeline. If fast querying is needed, persist the projection durably.
- If it is unclear which source can restore the data, do not classify that data as rebuildable yet.

## 4. Examples in a Developer Portal

| Data | Classification | Rationale |
| --- | --- | --- |
| User-submitted deploy requests | Durable source of truth | Must retain request, requester, and processing state |
| Production approval history | Durable source of truth | Holds audit value and cannot be accurately inferred from current state |
| Integration tokens/secrets | Secret/configuration management | Should not be stored plaintext in caches or business tables |
| GitHub repository fetch results | Cache or derived snapshot | Can be re-fetched from GitHub; needs bounded TTL and freshness tracking |
| Component list for an overview page | Cache or projection | Can be re-queried from Catalog |
| Search index | Rebuildable projection | Can be built from Catalog, TechDocs, and collators |
| Built TechDocs site | Rebuildable artifact | Can be rebuilt from source docs and configuration |
| Deployment count report by team | Rebuildable projection | Derived from deployment records and Catalog ownership |
| Sync cursor from CI/CD | Durable checkpoint if safe resumption is needed | Losing the cursor can cause duplicate processing or missed events |
| Dashboard computation cached for a few minutes | Cache | Can be recomputed on a cache miss |

One domain item may span two layers: the deployment request is an original record; the aggregated deployment dashboard is a projection; the latest rendered dashboard metrics can be cached. Each layer needs its own keys, retention, and recovery workflow.

## 5. Durable Data: What to Keep and Why

Durable data is data the plugin must preserve per business requirements. Common examples:

- User-created requests and requester identity.
- Approval/rejection decisions and rationales.
- Audit records for sensitive operations.
- Workflow state that cannot be fully derived from external systems.
- Processed idempotency keys to avoid executing an action twice.
- Checkpoints needed to resume syncing after restarts.
- Business configuration administered inside the plugin when no other authoritative source exists.

For this data, define:

- Stable primary keys.
- Unique constraints and record relationships.
- Valid states and state transitions.
- Creation/update timestamps and acting actors.
- Retention, backup, and restore.
- Schema migrations across plugin versions.
- Transaction handling across multi-table writes.

Never write the sole record of an approval decision into a cache and treat that cache as an audit log. Caches can expire, evict, or be flushed during operations.

## 6. Using Backstage's Database Service

The New Backend System provides `coreServices.database`. Plugins obtain a Knex client through this service. Databases are scoped per plugin so plugins have isolated logical databases and avoid table name collisions.

Example injecting the database service:

~~~typescript
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',

  register(env) {
    env.registerInit({
      deps: {
        database: coreServices.database,
        logger: coreServices.logger,
      },

      async init({ database, logger }) {
        await database.getClient();
        logger.info('Deployment database initialized');
      },
    });
  },
});
~~~

An important detail: if `backend.database` is not configured, Database Service may default to providing in-memory SQLite to plugins. Contents of that database are lost when the backend restarts. That fits certain development/test setups, but does not meet durable production data requirements.

Backstage recommends PostgreSQL for production. Each plugin gets its own logical database; plugins should not query each other's tables directly. When one plugin needs data from another plugin, use published APIs/service contracts.

## 7. Production Database Configuration and Per-Plugin Databases

Example PostgreSQL configuration:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
    knexConfig:
      pool:
        min: 0
        max: 10
        idleTimeoutMillis: 30000
~~~

Connection details should come from a secret manager or environment variables. Do not commit passwords to the repository.

You can override configuration for a specific plugin:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage

    plugin:
      deployment:
        connection:
          host: ${DEPLOYMENT_DB_HOST}
          user: ${DEPLOYMENT_DB_USER}
          password: ${DEPLOYMENT_DB_PASSWORD}
          database: deployment
~~~

Actual configuration must match your Backstage version's schema and environment database privileges. If multiple Backstage deployments share a cluster, consider a database name prefix or separate configuration to prevent logical database name collisions.

## 8. Migrations Are Part of Durable Data

When a plugin owns business tables, manage the schema via migrations. Database Service supplies the Knex client; the plugin is responsible for running migrations and maintaining compatibility order.

Example:

~~~typescript
import {
  coreServices,
  createBackendPlugin,
  resolvePackagePath,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',

  register(env) {
    env.registerInit({
      deps: {
        database: coreServices.database,
      },

      async init({ database }) {
        const client = await database.getClient();

        if (!database.migrations?.skip) {
          await client.migrate.latest({
            directory: resolvePackagePath(
              '@internal/plugin-deployment-backend',
              'migrations',
            ),
            tableName: 'deployment__knex_migrations',
          });
        }
      },
    });
  },
});
~~~

Migration bookkeeping table names should carry a plugin/package prefix to avoid colliding with migration tables of other components sharing a logical database. When a module extends another plugin's database, choosing a distinct table prefix is even more critical because the module and plugin share the same database instance.

Migration rules:

- Write evolutionary migrations that avoid breaking concurrently running backend versions.
- Deploy new schemas before new code depends on them.
- Use expand/contract phases when renaming or dropping columns.
- Never edit migrations that have already run in production.
- Verify backups before high-risk migrations.
- Have a tested rollback or forward-fix plan.
- Do not assume Backstage runs migrations automatically for every plugin table.

## 9. Example: Storing Deployment Requests Durably

Deployment requests are business data. If a user submits a request and the backend restarts, the request must persist and remain resumable.

Example migration creating the table:

~~~typescript
import type { Knex } from 'knex';

export async function up(knex: Knex): Promise<void> {
  await knex.schema.createTable('deployment_requests', table => {
    table.uuid('id').primary();
    table.string('component_ref', 250).notNullable();
    table.string('environment', 32).notNullable();
    table.string('version', 64).notNullable();
    table.string('status', 32).notNullable();
    table.string('requested_by', 250).notNullable();
    table.timestamp('created_at').notNullable();
    table.timestamp('updated_at').notNullable();
  });
}

export async function down(knex: Knex): Promise<void> {
  await knex.schema.dropTable('deployment_requests');
}
~~~

Example saving a request:

~~~typescript
import type { Knex } from 'knex';

type CreateDeploymentRequest = {
  id: string;
  componentRef: string;
  environment: 'development' | 'staging' | 'production';
  version: string;
  requestedBy: string;
};

export async function saveDeploymentRequest(
  client: Knex,
  input: CreateDeploymentRequest,
): Promise<void> {
  const now = new Date();

  await client('deployment_requests').insert({
    id: input.id,
    component_ref: input.componentRef,
    environment: input.environment,
    version: input.version,
    status: 'requested',
    requested_by: input.requestedBy,
    created_at: now,
    updated_at: now,
  });
}
~~~

In a production implementation, add transactions, unique/idempotency keys, status constraints, and duplicate-request handling. The original request and audit events should be durably persisted before dispatching jobs to deployment systems.

If final deployment status is managed by Argo CD, GitHub Actions, or Kubernetes, that external system is the authoritative source for runtime status. Backstage tables can store the request and latest snapshot; clearly mark that snapshot as synced data rather than authoritative state.

## 10. Cache: Time-Bounded Copies for Acceleration

Caches hold data that can be discarded and reloaded. Examples:

- Catalog entity reads for rendering dashboards.
- Repository metadata fetched from GitHub.
- Expensive statistical query results.
- Short-lived exchanged tokens when cache design and security allow.
- Parsed configuration data from authoritative sources.

A cache entry needs:

- A stable key containing sufficient identifiers and data version.
- A TTL matching how frequently the source changes.
- Cache miss handling.
- Handling for stale data or unavailable upstreams.
- Bounded key size and cardinality.
- Rules preventing unnecessary storage of secrets or sensitive payloads.

If the cache is flushed, the plugin must be able to re-read the source or recompute the value. If it cannot, that data is unsuitable for cache-only storage.

## 11. Using Backstage's Cache Service

The New Backend System provides `coreServices.cache`. Cache Service is scoped per plugin; each plugin operates in its own namespace. `get` returns `undefined` on a miss, and `set` supports TTL.

Cache-aside example:

~~~typescript
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

type RepositorySummary = {
  defaultBranch: string;
  openPullRequests: number;
  fetchedAt: string;
};

export const scmSummaryPlugin = createBackendPlugin({
  pluginId: 'scm-summary',

  register(env) {
    env.registerInit({
      deps: {
        cache: coreServices.cache,
        logger: coreServices.logger,
      },

      async init({ cache, logger }) {
        async function getSummary(
          repository: string,
        ): Promise<RepositorySummary> {
          const key = 'repository-summary:' + repository;
          const cached = await cache.get<RepositorySummary>(key);

          if (cached !== undefined) {
            return cached;
          }

          const summary = await fetchRepositorySummary(repository);

          await cache.set(key, summary, {
            ttl: 60_000,
          });

          logger.debug('Repository summary cache refreshed', {
            repository,
          });

          return summary;
        }

        // Inject getSummary into the plugin service/router here.
        void getSummary;
      },
    });
  },
});
~~~

A TTL of `60_000` is 60 seconds. Choose TTL based on required freshness, upstream rate limits, and query cost. Do not apply one blanket TTL across all data types.

Cache Service holds copies for performance. When `get` returns `undefined`, code must fetch the source and repopulate the entry. If the upstream temporarily fails, deciding whether to return an error or a stale value must be explicit; never treat stale values as fresh data.

## 12. Configuring Shared Cache Across Backend Replicas

Cache Service may default to an in-memory store. When running multiple backend replicas, each process's in-memory cache does not sync automatically with other replicas. When a shared cache is needed, configure an external store such as Redis or Valkey according to your Backstage version's capabilities.

Redis example:

~~~yaml
backend:
  cache:
    store: redis
    connection: ${REDIS_URL}
    redis:
      client:
        namespace: devops-backstage
        keyPrefixSeparator: ':'
~~~

With Redis/Valkey, namespaces help isolate environments or instances. Cache Service can also be configured with Memcache and Infinispan depending on version and dependencies.

Even if the cache backend offers infrastructure-level persistence, the application must still handle cache misses and evictions. Never use a Redis cache as the sole store for deployment requests, approvals, or audits.

## 13. Cache Invalidation and Stale Data

TTL is a simple way to bound data age, though not always sufficient. When the source changes, caches can serve outdated copies until TTL expires.

Common strategies:

| Strategy | When Appropriate | Trade-off |
| --- | --- | --- |
| Short TTL | Data changes frequently | Increases requests to source |
| Long TTL | Data rarely changes, expensive source | Results may stay stale longer |
| Versioned keys | Data has explicit version/ETag | Requires managing old keys |
| Event invalidation | Source emits reliable events | Must handle missed/duplicate events |
| Stale-while-revalidate | Acceptable to show recent data while refreshing | Must indicate freshness and handle refresh errors |
| Cache-aside | Read-heavy, source can be re-queried | Must protect against cache stampede |

When many concurrent requests miss the same cache key, they can all hit the upstream together. Use single-flight/scoped locks or concurrency limits to prevent cache stampedes. If the backend runs multiple replicas, in-memory locks coordinate only within one process; use a distributed mechanism if cluster-wide coordination is required.

## 14. Rebuildable Data: Projections, Indexes, and Artifacts

Rebuildable data is derived from other sources. It can be persisted durably for fast querying, provided there is a documented rebuild and verification procedure.

Examples:

- Search indexes built from Catalog, TechDocs, and collators.
- Summary tables of Component counts by owner.
- Snapshot tables of deployment statuses pulled from CI/CD or Kubernetes.
- Metadata quality reports computed from current entities.
- TechDocs outputs built from Markdown, `mkdocs` configuration, and pipelines.
- Materialized dependency maps or graphs for fast queries.

Projections should store source metadata:

- `source_system`: authoritative system.
- `source_version` or `watermark`: processed source checkpoint.
- `generated_at`: timestamp when the projection was created.
- `schema_version`: projection structure version.
- `build_id`: build run identifier.
- `last_successful_build_at`: timestamp of the latest successful rebuild.

When a projection is wrong or lost, operators must know how to re-run it from source. Never let a projection turn into the sole source of truth simply because it sits in PostgreSQL.

## 15. Rebuilding Projections Safely Without Dropping Live Data

A safe implementation builds a fresh snapshot separately, validates it, and only then swaps it into active service:

~~~mermaid
flowchart TD
  Source["Authoritative source"]
  Fetch["Fetch all pages / events"]
  Validate["Validate and normalize"]
  Stage["Write staging projection"]
  Check{"Snapshot complete and valid?"}
  Swap["Swap version / update active pointer"]
  Keep["Keep currently active projection"]
  Monitor["Record build metadata and metrics"]

  Source --> Fetch --> Validate --> Stage --> Check
  Check -->|Yes| Swap --> Monitor
  Check -->|No| Keep
~~~

Recommended workflow:

1. Read snapshot from the authoritative source.
2. Follow pagination or event checkpoints to completion.
3. Validate counts, schema, uniqueness, and timestamps.
4. Write into a staging table or new versioned namespace.
5. Run total-count, checksum, and business invariant checks.
6. Switch the active pointer or swap tables within a transaction only if the snapshot passes validation.
7. Retain the prior version during a rollback window if storage allows.
8. Record `last_successful_build_at` after successful commit.

Never truncate the live serving table before finishing the snapshot fetch. If the upstream returns an empty list due to a permission error or timeout, do not treat that as a valid empty snapshot replacing live data.

## 16. Scheduled Tasks for Refreshing and Rebuilding

Backstage Scheduler Service lets plugins run scheduled jobs across backend instances. The Scheduler is the work coordination mechanism; business data, checkpoints, and rebuild outputs belong in appropriate storage.

Example registering a projection refresh task:

~~~typescript
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',

  register(env) {
    env.registerInit({
      deps: {
        scheduler: coreServices.scheduler,
        database: coreServices.database,
        logger: coreServices.logger,
      },

      async init({ scheduler, database, logger }) {
        const client = await database.getClient();

        await scheduler.scheduleTask({
          id: 'refresh-deployment-summary',
          frequency: { minutes: 15 },
          timeout: { minutes: 5 },

          fn: async () => {
            logger.info('Starting deployment summary refresh');

            await rebuildDeploymentSummary(client);

            logger.info('Deployment summary refresh completed');
          },
        });
      },
    });
  },
});
~~~

In this example, the task calls a service to rebuild the projection. The projection table holds derived data; deployment requests and approval records remain in separate business tables.

Do not use `setInterval` inside a plugin to replace Scheduler Service for production tasks requiring multi-replica coordination. The Scheduler is built for distributed tasks with observable run states.

## 17. Distinguishing `local` and `global` Tasks in Multi-Replica Setups

The Scheduler reports task `scope` in task status:

| Scope | Behavior | Use Case |
| --- | --- | --- |
| `local` | Every worker node can run the task; overlap possible | Work strictly specific to a node or designed for repeated execution |
| `global` | One worker node runs at a time; no simultaneous execution across nodes | Rebuilding a shared projection, syncing full inventory |

When a task updates a shared table or calls a rate-limited upstream API, explicitly specify `scope`. With `local`, the same task can run on multiple replicas and generate duplicate updates. Even with `global`, handlers should remain idempotent because timeouts, retries, restarts, or network errors can cause parts of the work to rerun.

A task timeout is not a transaction rollback for all side effects. Design commits/checkpoints so an interrupted run can safely resume or rerun.

## 18. Checkpoints and Idempotency for Long Tasks

For large sources, a task may span many pages or thousands of events. Do not hold all progress solely in memory if the task must resume after a restart.

A checkpoint table might include:

| Field | Purpose |
| --- | --- |
| `job_name` | Stable task name |
| `source_cursor` | Next cursor/page token |
| `source_watermark` | Processed event/time boundary |
| `run_id` | Run identifier |
| `status` | `running`, `succeeded`, `failed` |
| `started_at` | Start timestamp |
| `completed_at` | Completion timestamp |
| `last_error` | Sanitized error details |

Rules:

- Save checkpoints after page/event data has committed.
- Upsert by stable source key so reruns do not create duplicates.
- Advance the cursor only after a successful commit.
- Process events with at-least-once semantics if the source can redeliver them.
- Use idempotency keys for external resource creation.
- Distinguish failed runs from the currently published snapshot.
- Never store the sole cursor or business state inside a cache.

If the source lacks durable cursors, consider a watermark combining timestamp plus unique ID, while handling late-arriving and duplicate events.

## 19. Observing Freshness and Rebuild Status

A projection is useful only when operators know whether it is fresh. Record and expose at a minimum:

- Last successful rebuild timestamp.
- Latest source change timestamp if provided by upstream.
- Which `build_id` the active projection serves.
- Runtime duration and records read/written.
- Skipped records or validation errors.
- Latest error and retry count.
- Projection age relative to its freshness SLO.

The metric names below are illustrative custom metrics instrumented by an organization, not built-in Backstage metrics:

~~~text
projection_last_success_timestamp
projection_build_duration_seconds
projection_build_failures_total
projection_source_records_seen
projection_records_written
projection_source_age_seconds
cache_hit_total
cache_miss_total
cache_load_duration_seconds
~~~

Set alerts when projections breach freshness SLOs, rebuilds fail repeatedly, snapshot counts drop anomalously, or cache misses spike. Low cache hit rates may signal overly short TTLs, high key cardinality, or overly frequent invalidations.

## 20. Backup, Restore, and Disaster Recovery

Backups are meaningful only once you define which data needs recovery and acceptable recovery times.

| Data Type | Back Up? | Recovery |
| --- | --- | --- |
| Durable business records | Yes | Restore database and verify integrity |
| Approval/audit history | Yes, per retention policy | Restore and reconcile audit trail |
| Cache | Usually unnecessary | Allow cache misses and reload |
| Rebuildable projection | Depends on rebuild time and cost | Rebuild from source; backup snapshots can shorten RTO |
| Search index | Usually rebuildable | Reindex from Catalog/TechDocs/collators |
| Generated artifacts | Per retention and build cost | Rebuild or fetch from artifact store |
| Checkpoints | Yes if safe resumption is required | Restore checkpoint and resume; if lost, run full reconciliation |

For durable databases:

- Define RPO/RTO per data group.
- Maintain automated backups with proper retention.
- Verify backups are restorable, not merely that backup jobs reported success.
- Test recovery in an isolated environment.
- Verify migration compatibility post-restore.
- Document startup ordering for plugins depending on data.
- Plan secret/connection config recovery from the secret manager.

If a projection rebuilds in minutes, backing it up may be unnecessary. If rebuilding takes hours and upstreams have strict rate limits, keeping backup snapshots can shrink recovery time.

## 21. Retention, Deletion, and Protecting Sensitive Information

Durable data does not mean keeping everything forever. Each table needs a retention policy aligned with purpose and audit requirements.

Examples:

- Deployment requests: retain per organizational audit period.
- Audit events: retain per compliance policy and access controls.
- Completed checkpoints: retain briefly for investigation, then prune.
- Cache: short TTL, expires automatically.
- Projections: retain active version and optionally a few prior versions for rollback.
- Generated artifacts: retain based on operational need and storage cost.

Never store secrets, tokens, or private keys in caches/projections purely for convenience. Never log payloads containing PII or credentials when rebuilds fail. When source records are deleted, identify related projections/caches requiring invalidation or rebuild; otherwise deleted data may linger on dashboards.

## 22. Common Design Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Requests lost after restart | Storing business state in memory or in-memory SQLite | Switch to a persistent database and check `backend.database` |
| Cache lost after deploy | Using in-memory cache or expired TTL | Accept cache misses and reload; use Redis/Valkey if sharing across replicas |
| Two replicas return different data | Each process holds its own cache | Use shared cache or accept eventual consistency via TTL |
| Dashboard shows stale numbers | Projection fails to rebuild or lacks freshness metadata | Track last successful build and enforce an SLO |
| Projection table empty after failed job | Truncating active table before fetch completes | Build a staging snapshot and swap only after validation passes |
| Task runs twice | `local` task on multiple replicas or retry | Use `global` where appropriate and design idempotently |
| Progress lost after restart | Cursor/checkpoint kept only in memory | Persist checkpoints after each commit |
| Migration collisions | Sharing migration table name inside logical DB | Prefix table name with package/plugin |
| Plugin data accessed directly by another plugin | Violating plugin boundaries | Use published HTTP APIs or service contracts |
| Plugin fails to start after DB restore | Incompatible schema/code versions | Test migrations, rollouts, and restores by version |
| Cache stampede | Concurrent requests missing the same key | Single-flight, concurrency limits, or distributed locks |
| Deleted data still visible on dashboard | Cache/projection not invalidated or rebuilt | Invalidate keys and run reconciliation |

## 23. Practice Lab: Designing Storage for a Deployment Dashboard

### Scenario

DEVOPS_BACKSTAGE needs an overview page displaying latest deployments by Component, environment, and owning team. Users can submit deploy requests; CI/CD provides runtime statuses; the dashboard must load quickly yet recover cleanly on backend restarts.

### Step 1 — Classify Data

| Data | Choice | Source |
| --- | --- | --- |
| Deployment request | Durable table | Backstage users |
| Approval decision | Durable table/audit | Permission/approval workflow |
| CI/CD run status snapshot | Projection | GitHub Actions/Argo CD |
| Component owner/team map | Projection or cache | Software Catalog |
| Dashboard query result | Cache | Projection + Catalog |
| Rebuild cursor | Durable checkpoint | CI/CD API |
| Dashboard UI artifact | Frontend build artifact | Source repository |

### Step 2 — Design Tables

Create separate tables:

- `deployment_requests`: original request and requester.
- `deployment_approvals`: decision, actor, timestamp, and reason.
- `deployment_status_projection`: snapshot from CI/CD.
- `deployment_projection_runs`: `build_id`, source watermark, and rebuild status.
- `deployment_sync_checkpoints`: upstream cursor/watermark.

Do not merge approval audits into the projection, because projections can be wiped and rebuilt.

### Step 3 — Design Cache

- Cache the component owner map keyed by entity ref.
- Use a short TTL for the latest deployment status.
- Include environment and Component ref in cache keys.
- Cache misses query the projection/database or Catalog API.
- When a CI/CD event is processed successfully, invalidate matching keys or wait for TTL per freshness SLO.

### Step 4 — Design the Rebuild Task

- Scheduler runs projection refreshes on a schedule.
- Task reads all pages/events from CI/CD.
- Each page is validated and upserted by source run ID.
- Cursor advances only after transaction commit.
- Snapshot is validated before switching the active version.
- Task logs record counts and processing duration.
- On upstream failure, retain the previous active projection and mark it stale.

### Step 5 — Failure Testing

| Scenario | Expected Outcome |
| --- | --- |
| Backend restart | Deployment requests and approvals remain intact |
| Cache cleared | Dashboard reloads from projection/database |
| Redis unavailable | Business requests still use durable database; cache falls back per policy |
| CI/CD API returns 429/5xx | Rebuild fails with retry/back-off; active projection is not wiped |
| Task reruns same cursor | Idempotent upsert creates no duplicates |
| Two backend replicas | Appropriate task scope; no competing snapshots created |
| New migration fails | Schema/version not marked successful; recovery path exists |
| Projection rebuild succeeds | Active version and freshness timestamp update |
| Entity owner changes | Projection updates after Catalog sync |
| Audit record deletion requested per policy | Executed via controlled retention/approval workflow |

### Completion Criteria

- Requests and approvals are durable records.
- CI/CD status and dashboard summaries are marked as projections.
- Caches define TTL, cache-miss path, and invalidation strategy.
- Production database does not use in-memory SQLite.
- Migrations carry a prefix and are tested.
- Scheduled tasks have stable IDs, timeouts, and status visibility.
- Rebuilds are idempotent and checkpointed.
- New snapshots publish only after validation.
- Backup/restore plans exist for durable data.
- Freshness SLOs and alerts exist for stale projections.

## 24. Pre-Production Storage Checklist

- [ ] Classified source of truth, durable state, cache, and projections.
- [ ] Every dataset has an owner and retention policy.
- [ ] Business state is not stored solely in memory/cache.
- [ ] `backend.database` is configured for production.
- [ ] Verified in-memory SQLite is not used for durable records.
- [ ] Uses `coreServices.database` and plugin-scoped logical databases.
- [ ] Plugins do not read another plugin's tables directly.
- [ ] Migrations are versioned, prefixed, and tested.
- [ ] Backups have retention policies and restore drills.
- [ ] Cache misses do not break business workflows.
- [ ] TTLs match freshness goals and upstream load.
- [ ] Cache keys use namespaces and bounded cardinality.
- [ ] Multi-replica setups use shared cache if cross-replica consistency is needed.
- [ ] Projections track source, watermark, build ID, and schema version.
- [ ] Rebuilds never delete the live snapshot before the new snapshot validates.
- [ ] Checkpoints commit alongside processed data.
- [ ] Scheduled tasks have stable IDs and timeouts.
- [ ] `local`/`global` scope aligns with multi-replica behavior.
- [ ] Task handlers are idempotent and safe to rerun.
- [ ] Tasks handle cancellation/timeouts within implementation limits.
- [ ] Metrics cover freshness, duration, failures, and record counts.
- [ ] Invalidation plan covers source updates and deleted records.
- [ ] Secrets and PII are excluded from cache keys, logs, and unnecessary projections.
- [ ] Tests cover restarts, cache loss, upstream failures, and rebuild recovery.

## References

- [Backstage — Database Service](https://backstage.io/docs/backend-system/core-services/database/): `coreServices.database`, Knex client, plugin scope, and migrations.
- [Backstage — Cache Service](https://backstage.io/docs/next/backend-system/core-services/cache/): cache namespaces, memory/Redis/Valkey/Memcache/Infinispan, and TTL.
- [Backstage — Scheduler Service](https://backstage.io/docs/backend-system/core-services/scheduler/): scheduled tasks, `local`/`global` scopes, task state, trigger/cancel, and testing.
- [Backstage — Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/): plugin isolation, horizontal scalability, and database state.
- [Backstage — Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/): per-plugin database connections and production setup.
- [Backstage — Backend Services](https://backstage.io/docs/backend-system/architecture/services/): service scopes and core services architecture.
- [Backstage — Building Backend Plugins and Modules](https://backstage.io/docs/next/backend-system/building-plugins-and-modules/): backend plugins, modules, and database access.

> **Version note:** Examples use the New Backend System, `coreServices.database`, `coreServices.cache`, and `coreServices.scheduler`. Supported cache backends and database options may vary by Backstage release. Cross-check config schemas and package APIs in your lockfile before applying to a production portal.
