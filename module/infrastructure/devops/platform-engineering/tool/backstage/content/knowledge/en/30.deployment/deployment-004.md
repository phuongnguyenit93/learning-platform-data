# Connecting PostgreSQL, Search Engine, and Shared TechDocs Storage

## 1. Objectives and context

When moving Backstage from development to production, the backend cannot depend on in-memory data or a single container's local filesystem. Replicas must share a consistent view of business data, search results, and generated documentation; each storage service also requires appropriate permissions, resilience, and operational practices.

This lesson designs three components:

- **PostgreSQL:** stores persistent data for backend plugins such as Catalog, Scaffolder, Auth, and internal plugins.
- **Search engine:** indexes and queries searchable documents. Can use PostgreSQL or an Elasticsearch/OpenSearch service depending on scale.
- **Shared TechDocs storage:** stores HTML, CSS, JSON, and image files produced by the TechDocs generator so all Backstage replicas can read them.

In the DEVOPS_BACKSTAGE developer portal, Software Catalog and ownership metadata combine with Software Templates, TechDocs, and DevOps integrations to deliver a self-service experience. Production configuration must ensure entities, documentation, search results, and task states persist reliably across pod restarts and replica scaling.

This lesson belongs to the **Deployment** chapter of the DEVOPS_BACKSTAGE module. After this lesson, you can:

1. Distinguish the roles and data lifecycles of PostgreSQL, Search, and TechDocs storage.
2. Connect Backstage to shared PostgreSQL and understand database-per-plugin/schema-per-plugin.
3. Choose between PostgreSQL Search and Elasticsearch/OpenSearch.
4. Register the Search backend, engine modules, and Catalog/TechDocs collators.
5. Configure TechDocs to use shared object storage such as AWS S3, Google Cloud Storage, or Azure Blob Storage.
6. Separate read permissions for the Backstage backend from write permissions for the CI publisher.
7. Design networking, TLS, connection pools, backups, restores, and post-deployment verification.

## 2. Production storage architecture

### 2.1. Three data types, three roles

| Component | What does it store? | Data source | Can it be regenerated? |
| --- | --- | --- | --- |
| PostgreSQL | Entity state, task state, plugin metadata, and business data | Backend plugins and APIs | Partially; requires backups to preserve state |
| Search index | Normalized records for keyword queries | Search collators reading Catalog, TechDocs, and other sources | Can be rebuilt from original sources |
| TechDocs object storage | Static site: HTML, CSS, JSON, images, and metadata | TechDocs CLI/CI or TechDocs backend | Can be rebuilt from docs source, but versioning/backups are recommended |

Do not treat these three locations as a single database. PostgreSQL stores application state; the Search index serves queries; TechDocs storage holds generated static documentation. Each component has distinct backup, permission, and recovery mechanisms.

### 2.2. Connection diagram

```mermaid
flowchart TD
    U["Developer"]
    LB["Ingress / Load balancer"]
    B1["Backstage replica 1"]
    B2["Backstage replica 2"]
    PG[("Shared PostgreSQL")]
    SE[("Search engine")]
    TS[("Shared TechDocs object storage")]
    CI["Repository CI/CD"]
    SRC["Git repositories: catalog-info, docs, mkdocs.yml"]
    U --> LB
    LB --> B1
    LB --> B2
    B1 --> PG
    B2 --> PG
    B1 --> SE
    B2 --> SE
    B1 --> TS
    B2 --> TS
    SRC --> CI
    CI --> TS
    B1 -. "Catalog / TechDocs collators" .-> SE
```

Backstage replicas share PostgreSQL, Search, and TechDocs storage. Each repository's CI builds its TechDocs site and publishes it to object storage. The TechDocs backend reads files from the shared store and returns content to the TechDocs Reader.

### 2.3. Design principles

- Backstage application pods are stateless; persistent state resides in external services.
- Never store production TechDocs solely on a single pod's filesystem.
- All replicas use the same endpoints, database credentials, and storage bucket/container per environment.
- Search indexes are updated via collators; never edit indexes directly as a primary data source.
- The CI publisher holds write access for docs; Backstage runtime needs only read access in the external/recommended TechDocs architecture.
- All data endpoints are reachable only over private networks or controlled connections.

## 3. Preparing PostgreSQL for Backstage

### 3.1. Using PostgreSQL outside Backstage's lifecycle

Production should use a PostgreSQL instance managed separately from the Backstage app, such as a managed database or a PostgreSQL cluster operated by the infrastructure team. As Backstage scales from one to multiple replicas, instances continue connecting to the same database service.

Before configuring:

1. Create a PostgreSQL instance/database service for the target environment.
2. Identify the hostname, port, TLS policy, and network route from the backend to the database.
3. Create a dedicated role for Backstage with appropriately scoped permissions.
4. Choose default database-per-plugin or schema-per-plugin per DBA constraints.
5. Configure backups, point-in-time recovery (PITR), retention, and storage capacity alerts.
6. Verify PostgreSQL version compatibility with your Backstage and Search module versions.

PostgreSQL uses port **5432** by default. Do not expose the database port to the public Internet; allow connections only from Backstage subnets/security groups and approved administrative tasks.

### 3.2. Installing the PostgreSQL driver

From the Backstage monorepo root:

```bash
yarn --cwd packages/backend add pg
```

The **pg** driver must be present in the packaged backend package. Do not install it only on a developer machine and expect the production container to include the dependency automatically.

### 3.3. Configuring the connection

Example base connection configuration in **app-config.production.yaml**:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      ssl:
        rejectUnauthorized: true
        ca:
          $file: /etc/backstage/certs/postgres-ca.pem
    knexConfig:
      pool:
        min: 0
        max: 5
        acquireTimeoutMillis: 60000
        idleTimeoutMillis: 30000
```

Host, port, user, and password are environment variables resolved by Backstage from the runtime environment. In actual config files, use Backstage's environment variable placeholder syntax.

Setting **ssl.rejectUnauthorized: true** enforces server certificate verification. Provide the CA bundle via a secret mount or infrastructure-managed file. Do not disable certificate verification in production just to bypass TLS errors.

Never commit passwords or private keys to the repository. Use Kubernetes Secrets, cloud secret managers, or workload identity according to your deployment platform.

### 3.4. Database-per-plugin and schema-per-plugin

Backstage Database Manager creates a separate logical database per plugin ID by default, named **backstage_plugin_<pluginId>**, such as **backstage_plugin_catalog**, **backstage_plugin_auth**, and **backstage_plugin_search**. These databases can reside on the same PostgreSQL cluster.

Advantages of database-per-plugin:

- Each plugin has an isolated data space.
- Permissions and configurations can be granted per plugin.
- Prevents table name collisions and simplifies storage tracking.

If the DBA provides only a single database and does not allow creating new databases, you can use schema-per-plugin:

```yaml
backend:
  database:
    client: pg
    pluginDivisionMode: schema
    schemaPrefix: backstage_
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
```

With this configuration, plugins are partitioned by schema inside the **backstage** database, e.g., **backstage_catalog**, **backstage_auth**, and **backstage_search**. The combined schema prefix and plugin ID must not exceed PostgreSQL's 63-byte identifier limit.

Finalize **pluginDivisionMode** and **schemaPrefix** before initializing production data. Changing modes or adding a prefix on a system with existing data does not automatically migrate tables and records to the new location; it requires a planned migration/cutover with backups and data verification.

### 3.5. Database creation and runtime permissions

Database Manager may attempt to create a logical database if it does not yet exist. If Backstage's role lacks database creation privileges, the DBA must pre-provision the databases and grant required permissions. PostgreSQL may require database metadata read access for Database Manager to check existence.

Do not use the **postgres** role or a superuser as runtime credentials. Instead:

- Use a dedicated role for Backstage.
- Grant CONNECT and schema/table permissions matching the division mode.
- Grant controlled DDL/migration privileges; if separating migration roles, run a migration job before rollout.
- Do not grant cluster administration, role creation, or server configuration privileges to the application.
- Do not share credentials across production, staging, and development.

## 4. Connection pools, HA, and PostgreSQL operations

### 4.1. Calculating total connections

Each plugin calling **coreServices.database.getClient()** receives a Knex connection pool. When Backstage runs multiple replicas, total connections scale with replica count, the number of database-using plugins, and each plugin's **pool.max**.

Upper-bound estimate: number of replicas multiplied by the sum of max pools across plugins.

For example, 3 replicas and 6 plugins with a max pool of 5 connections each: **3 x 6 x 5 = 90**.

This is a theoretical ceiling; pools do not necessarily open all connections immediately. Reserve connections for migration jobs, administration, monitoring, and other workloads sharing PostgreSQL.

### 4.2. Configuring pools per workload

You can set a default pool and override heavy plugins:

```yaml
backend:
  database:
    knexConfig:
      pool:
        min: 0
        max: 5
        acquireTimeoutMillis: 60000
        idleTimeoutMillis: 30000
    plugin:
      catalog:
        knexConfig:
          pool:
            min: 0
            max: 10
            acquireTimeoutMillis: 60000
            idleTimeoutMillis: 30000
```

PostgreSQL/MySQL pools default to a minimum of 0. Backstage does not send periodic keepalive queries for idle connections; pools can close idle connections and reopen them when needed. Enable **backend.database.keepalive: true** only if a proxy/database requires keeping connections alive.

### 4.3. High availability

Backstage can run multiple replicas behind a load balancer when all replicas use the same external database. PostgreSQL must have an appropriate HA mechanism such as managed failover or DBA-managed primary/standby.

Verify:

- Connection endpoints remain stable after failover.
- TLS certificates are valid for the endpoint hostname.
- Connection pools recover after database restarts/failovers.
- Backups/PITR can restore to the required recovery point.
- Migrations do not run concurrently without coordination during rollouts.

Do not run production PostgreSQL on a single pod/local volume without backups and failover. A single-replica Kubernetes Deployment with local hostPath is for labs, not an HA platform.

### 4.4. Backup and restore

PostgreSQL holds critical Backstage state. You need:

- Automated scheduled backups and retention policies.
- PITR if low RPO is required.
- Encrypted backups and restricted restore permissions.
- Regular restore tests in an isolated environment.
- Schema/migration versions recorded alongside releases.
- Rollback or forward-fix plans if migrations alter schemas.

A backup is only valuable once you have tested restoring it and verified the application can read the restored data.

## 5. Choosing a Search Engine

### 5.1. Search backend and search engine are two separate layers

Backstage Search integrates the search UI, collators, and the search engine. The Search backend receives documents from collators, indexes them, and handles queries. The search engine stores and queries the index.

Options supported by Backstage:

| Engine | Characteristics | Recommended usage |
| --- | --- | --- |
| Lunr | In-memory, nearly zero configuration | Development/local; not recommended for production |
| PostgreSQL | Uses database manager and existing PostgreSQL | Small/medium portals wanting fewer services to operate |
| Elasticsearch | Dedicated search service | Large indexes needing independent scaling and advanced search capabilities |
| OpenSearch | Compatible with Backstage's Elasticsearch module | Systems using AWS OpenSearch or self-managed OpenSearch clusters |

The PostgreSQL Search module requires at least PostgreSQL version 12, and Backstage documentation notes performance suited for tens of thousands of indexed documents. For larger volumes or isolated search workloads, consider Elasticsearch/OpenSearch.

Per Backstage Search's current compatibility matrix, Elasticsearch requires version 8.19 or higher; OpenSearch supports 1.x and 2.x branches. Elasticsearch 7.x is no longer supported in current documentation. Re-check the matrix when upgrading Backstage.

### 5.2. Using PostgreSQL as the Search Engine

This is a clean choice if Backstage already uses PostgreSQL and index size fits. The Search module uses Backstage's database manager, so no separate database URL needs to be declared in search config.

Install the packages:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend @backstage/plugin-search-backend-module-pg @backstage/plugin-search-backend-module-catalog @backstage/plugin-search-backend-module-techdocs
```

Register in **packages/backend/src/index.ts**:

```ts
const backend = createBackend();

// Other backend plugins...

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
```

**plugin-search-backend-module-pg** provides the Search Engine; the Catalog and TechDocs modules provide collators to collect content. The Search database is provisioned via Database Manager like other plugins, scoped to Search's plugin ID.

You can configure highlighting:

```yaml
search:
  pg:
    highlightOptions:
      useHighlight: true
      maxWord: 35
      minWord: 15
      shortWord: 3
```

Highlighting uses PostgreSQL `ts_headline`; if queries become slow, you can try disabling it:

```yaml
search:
  pg:
    highlightOptions:
      useHighlight: false
```

Do not build a custom Search index by writing tables directly into Catalog's business database. Let the Search module manage its own index structure and lifecycle.

### 5.3. Using Elasticsearch or OpenSearch

If a standalone search service is required, install the module:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend @backstage/plugin-search-backend-module-elasticsearch @backstage/plugin-search-backend-module-catalog @backstage/plugin-search-backend-module-techdocs
```

Register:

```ts
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-elasticsearch'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
```

OpenSearch connection example:

```yaml
search:
  elasticsearch:
    provider: opensearch
    node: https://search.internal.example:9200
    auth:
      username: ${SEARCH_USERNAME}
      password: ${SEARCH_PASSWORD}
```

For default Elasticsearch, you can use username/password or an API key:

```yaml
search:
  elasticsearch:
    node: https://elasticsearch.internal.example:9200
    auth:
      apiKey: ${ELASTICSEARCH_API_KEY}
```

For AWS OpenSearch Service, you can configure the `aws` provider and node endpoint; the client uses the AWS credential chain/SigV4 per module docs. Do not use self-managed OpenSearch username/password settings for the AWS provider if authentication requires SigV4.

Register only one Search Engine module per backend deployment. Do not add both PostgreSQL Search and the Elasticsearch module expecting Backstage to automatically split queries between two engines.

### 5.4. Collators and index update schedules

Collators transform source data into search documents:

- The Catalog collator indexes entity metadata, name, description, owner, and related fields.
- The TechDocs collator indexes documentation content/metadata provided by TechDocs.
- Other plugins can register custom collators for APIs, CI statuses, or internal content.

When sources change, the index does not necessarily update at the exact same instant. Configure and monitor collator schedules, indexing logs, document counts, and per-batch errors. If docs are published to S3 but search shows no results, check the TechDocs collator and Search index refresh.

The Search index is derived data; it can be rebuilt from Catalog, TechDocs, and source systems if corrupted. You can still snapshot indexes to shorten recovery times at large scale.

## 6. Designing shared TechDocs storage

### 6.1. Why is the local filesystem unsuitable for multiple replicas?

In the basic setup, the TechDocs backend generates sites and stores files in the process/container filesystem. This works locally but causes issues when:

- Pods restart or are replaced: files on ephemeral filesystems can be lost.
- Running multiple replicas: each pod may hold an out-of-sync local copy of sites.
- CI publishes docs from repositories: there is no shared location for backend replicas to read from.
- Backups, versioning, lifecycle management, and capacity scaling are needed.

Production should use shared object storage such as Amazon S3, Google Cloud Storage, or Azure Blob Storage.

### 6.2. Recommended TechDocs architecture

In the recommended model:

1. Repositories contain `docs/`, `mkdocs.yml`, and Catalog descriptors.
2. CI checks out source, runs the TechDocs generator, and produces a static site.
3. CI publishes the site to a shared bucket/container.
4. `techdocs-backend` reads the site from object storage.
5. TechDocs Reader receives static files from the backend and renders them in Backstage.

Set **techdocs.builder: external** so the backend only fetches docs already built/published by CI rather than attempting to rebuild docs when a user opens a page.

Ensure the backend has installed and registered **@backstage/plugin-techdocs-backend**. This plugin provides the API for TechDocs Reader to fetch static files from the configured publisher. The Search TechDocs collator in the previous section is a separate component for indexing docs; installing only the collator does not replace the TechDocs backend reader.

### 6.3. Choosing a provider

| Provider | Publisher type | Storage location |
| --- | --- | --- |
| Amazon S3 | `awsS3` | S3 bucket |
| Google Cloud Storage | `googleGcs` | GCS bucket |
| Azure Blob Storage | `azureBlobStorage` | Blob container |
| Local filesystem | `local` | TechDocs backend filesystem; suitable for local/basic |

Create a dedicated bucket/container for TechDocs, enable encryption at rest, set versioning/retention per policy, and block public access by default. Do not place internal documentation in a public bucket just so Backstage can display it; let the backend act as the controlled reading layer.

### 6.4. Object naming by Catalog entity

TechDocs publishes under an entity identifier path formatted as:

```text
<namespace>/<kind>/<name>/
```

Examples:

```text
default/Component/payments-api/
default/Component/developer-portal/
default/API/payments-api/
```

Identifier segments are case-sensitive in publish commands. If `namespace` is not declared in `catalog-info.yaml`, use `default`. `kind` and `name` must match the Catalog entity; do not use the repository name instead of the entity name if they differ.

## 7. Configuring TechDocs with AWS S3

### 7.1. Backstage backend configuration

Production example:

```yaml
techdocs:
  builder: external
  publisher:
    type: awsS3
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET}
      region: ${AWS_REGION}
      sse: AES256
```

If using AWS KMS, configure `sse: aws:kms` according to your organization's policy and key. The bucket must reside in the appropriate region and its endpoint must be reachable from the Backstage backend.

`builder: external` means CI/repository pipelines are responsible for generating and publishing. The backend still needs the publisher/storage configuration to read sites from the bucket.

### 7.2. Separating IAM permissions by role

With the external/recommended architecture, separate permissions:

| Component | Typical minimum permissions |
| --- | --- |
| Backstage runtime | `s3:ListBucket`, `s3:GetObject` |
| CI TechDocs publisher | `s3:ListBucket`, `s3:PutObject`, `s3:DeleteObject`, `s3:DeleteObjectVersion` |

The publisher may need delete permissions to clean up old objects when republishing sites. Do not grant bucket write permissions to the Backstage runtime if the backend only needs to read docs.

Prefer IAM roles/workload identity for EKS/ECS/EC2 over long-lived access keys. CI should use OIDC assume role if the platform supports it. Scope resource policies strictly to the TechDocs bucket and prefix.

### 7.3. CI generate and publish

In a repository containing docs, the pipeline can run:

```bash
npx @techdocs/cli generate --no-docker --source-dir . --output-dir ./site
npx @techdocs/cli publish --publisher-type awsS3 --storage-name ${TECHDOCS_S3_BUCKET} --entity default/Component/payments-api --directory ./site --skip-if-unchanged
```

Workflows should trigger on changes to documentation content or MkDocs config files, e.g., `docs/**` and `mkdocs.yml`, as well as after changes to the Catalog entity's name/kind/namespace associated with TechDocs.

When using `--no-docker`, the CI runner must have compatible Python, MkDocs, `mkdocs-techdocs-core`, and any required plugins installed. If using a different TechDocs container/generator, configure the pipeline accordingly.

`--skip-if-unchanged` lets the CLI compare content hashes/ETags and skip uploading when contents have not changed, saving time and bandwidth.

### 7.4. Google Cloud Storage and Azure Blob Storage

GCS example:

```yaml
techdocs:
  builder: external
  publisher:
    type: googleGcs
    googleGcs:
      bucketName: ${TECHDOCS_GCS_BUCKET}
      projectId: ${GCP_PROJECT_ID}
```

The GCS client can use Application Default Credentials via `GOOGLE_APPLICATION_CREDENTIALS` or platform workload identity. Avoid committing JSON service account keys.

Azure example:

```yaml
techdocs:
  builder: external
  publisher:
    type: azureBlobStorage
    azureBlobStorage:
      containerName: ${TECHDOCS_AZURE_CONTAINER}
      credentials:
        accountName: ${TECHDOCS_AZURE_STORAGE_ACCOUNT}
```

The Azure client supports `DefaultAzureCredential`, managed identities, and workload identities. Backstage runtime needs blob read access; the CI publisher needs blob write/delete access as required for publishing.

Choose one provider and align configuration between the CI publisher and Backstage reader. Never let CI publish to a different bucket/container than the one the backend reads from.

## 8. Security and network connectivity

### 8.1. Network paths

The Backstage backend needs connectivity paths to:

| Source | Destination | Purpose |
| --- | --- | --- |
| Backstage backend | PostgreSQL endpoint | Persistence and PG Search if chosen |
| Backstage backend | Elasticsearch/OpenSearch endpoint | Search query/indexing if using dedicated engine |
| Backstage backend | S3/GCS/Azure Blob endpoint | Reading TechDocs sites |
| Repository CI runner | S3/GCS/Azure Blob endpoint | Publishing TechDocs |
| Backstage backend | Git provider/API | Catalog, integrations, and related plugins |

Use private endpoints/VPC endpoints whenever possible. If object storage sits outside the VPC, open egress only to the required endpoints/providers and enable TLS.

### 8.2. Credentials and least privilege

- PostgreSQL: dedicated runtime role, never superuser.
- Search: credentials restricted to creating/reading required indexes and mappings.
- TechDocs backend: read-only object storage permission in the recommended setup.
- TechDocs CI: write permission scoped to the exact bucket/prefix.
- Secrets sourced from a secret manager or workload identity.
- Rotate credentials and audit access.

Never place tokens, passwords, or private keys in a committed `app-config.yaml`. Secrets must be injected at runtime/CI.

### 8.3. TLS and encryption

- Enable TLS to PostgreSQL and verify CA/certificates.
- Use HTTPS for Elasticsearch/OpenSearch and object storage.
- Enable encryption at rest for database volumes/snapshots, search volumes/snapshots, and object storage.
- If using SSE-KMS, ensure runtime/CI roles have appropriate KMS permissions.
- Do not disable certificate validation as a workaround for transient connection errors.

## 9. Multi-replica deployments and caching

### 9.1. Backstage replicas sharing external resources

A Kubernetes Deployment can run multiple Backstage replicas behind a Service/Ingress:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage
spec:
  replicas: 3
  selector:
    matchLabels:
      app: backstage
  template:
    metadata:
      labels:
        app: backstage
    spec:
      containers:
        - name: backstage
          image: registry.example.com/platform/backstage:release
          ports:
            - name: http
              containerPort: 7007
          envFrom:
            - secretRef:
                name: backstage-runtime-secrets
```

This is an illustrative skeleton; add `securityContext`, resource limits, and readiness/liveness probes targeting actual health endpoints configured in your backend. Do not copy a generic probe path if the app has not registered that endpoint. Never bundle PostgreSQL, Elasticsearch, or object storage inside the Backstage pod just to share lifecycles.

All replicas must share the same PostgreSQL, Search engine, and TechDocs bucket/container configuration. Do not attach separate local volumes to store production TechDocs.

### 9.2. Search and TechDocs update lag

After CI publishes docs, object storage holds the new version immediately, but the Search index may not reflect it until the next TechDocs collator run. These are two independent pipelines:

1. CI generates/publishes the site.
2. TechDocs backend reads the site from object storage.
3. Search collator fetches documents to index.
4. Search engine updates the index and serves queries.

Monitor the lag from publish time until search returns the docs. If near-real-time updates are needed, tune collator schedules or build an appropriate trigger mechanism; avoid assuming publishing to object storage updates the Search index instantaneously.

### 9.3. TechDocs caching

If object storage is far from the backend or page load latency is high, you can configure a Backstage-supported cache backend to cache TechDocs responses. Caching is an acceleration layer; object storage remains the authoritative source.

Set appropriate TTLs and invalidation so users do not continue seeing stale content for too long after CI publishes a new version. Do not rely on a pod's local cache as the sole copy.

## 10. Backup, restore, and disaster recovery

### 10.1. PostgreSQL

PostgreSQL holds business state:

- Scheduled backups/snapshots.
- PITR if point-in-time recovery is required.
- Test database restores and plugin migrations.
- Maintain retention per organizational policy.
- Verify access permissions and TLS after failover/restore.

### 10.2. Search index

The Search index can be rebuilt from Catalog, TechDocs, and collators. To shorten recovery times, you can snapshot the search cluster. After a restore, check mapping/index versions and run collators to synchronize the latest data.

Do not treat the Search index as the sole backup for Catalog entities or documentation.

### 10.3. TechDocs object storage

- Enable versioning or mechanisms to retain old objects per policy.
- Use replication/cross-region backups if RPO/RTO require them.
- Keep doc sources in Git repositories; object storage holds generated outputs.
- Monitor object counts, storage usage, access logs, and publish failures.
- Test restoring a sample entity site by `namespace/kind/name`.

TechDocs sources in Git and static outputs in object storage are two distinct layers. If a bucket is deleted, sites can be regenerated/republished from source, though recovery still requires pipelines, credentials, and build time.

### 10.4. Recovery runbook

1. Restore PostgreSQL to the appropriate snapshot/PITR point.
2. Start Backstage with a schema-compatible code/config version.
3. Verify Catalog, Auth, Scaffolder, and plugin persistence.
4. Restore or rebuild the Search index, then run collators.
5. Restore the TechDocs bucket or republish sites from repositories.
6. Run smoke tests and verify owner/entity links, TechDocs, and Search.
7. Record the last recovered data timestamp and any lost changes.

## 11. Connectivity testing and troubleshooting

### 11.1. Verification matrix

| Check | How to verify | Expected result |
| --- | --- | --- |
| PostgreSQL network | Connect from Backstage pod to host/port | TCP/TLS succeeds |
| PostgreSQL auth | Start backend and call DB-backed plugins | No authentication/permission errors |
| Plugin databases/schemas | Inspect databases/schemas per plugin ID | Data spaces created/provisioned properly |
| Connection pool | Monitor active/idle/waiting connections | No connection exhaustion under normal load |
| Search engine | Query a sample Catalog entity | Accurate results returned |
| Catalog collator | Check index after Catalog updates | New/updated entities appear |
| TechDocs publisher | Publish a test site from CI | Objects appear at the expected entity path |
| TechDocs reader | Open the page in Backstage | Documentation loads through the backend |
| Shared replicas | Open TechDocs/Search across multiple replicas | Consistent results |
| Restore | Restore a backup into a test environment | Data is readable and app starts |

### 11.2. PostgreSQL issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `ECONNREFUSED` | Wrong host/port, firewall, or database not ready | Check DNS, routing, security groups, and service |
| Password authentication failed | Wrong secret or role not provisioned | Check secret version and PostgreSQL role |
| Permission denied to create database | Role lacks database creation privilege | DBA pre-creates logical databases or grants privilege |
| TLS error | CA bundle or hostname mismatch | Update CA and verify certificate chain |
| Pool acquire timeout | Pool too small or queries/transactions hold connections too long | Monitor pool wait, optimize queries, recalculate connection budget |
| Empty plugin data after mode change | New target database/schema has no data | Check `pluginDivisionMode`/prefix and perform data migration |

### 11.3. Search issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Search still uses Lunr | Engine module not installed/registered or failed to load | Check backend registration and startup logs |
| PostgreSQL Search version error | PostgreSQL older than Search module requirement | Upgrade PostgreSQL to a supported version |
| Elasticsearch/OpenSearch cannot connect | Wrong endpoint, TLS, or credentials | Check DNS, certificates, auth, and network |
| Entities not found | Catalog collator hasn't run or indexing failed | Check collator schedule/logs and index |
| TechDocs pages not found | Site not published or TechDocs collator hasn't indexed | Check object path and collator |
| Slow search queries | Large index, resource shortage, or expensive highlighting | Monitor latency and tune engine/highlighting |

### 11.4. TechDocs storage issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `AccessDenied` on publish | CI role missing Put/Delete/List permissions | Verify IAM policy matches bucket and prefix |
| Backstage cannot read site | Runtime role missing GetObject/ListBucket | Grant read-only permissions |
| Site returns 404 | Wrong `namespace/kind/name` or unpublished | Compare Catalog entity ID with CLI entity argument |
| Pod A has docs, Pod B does not | Using local filesystem | Switch to shared object storage |
| Publish succeeded but missing in Search | Collator hasn't run or indexing error | Check TechDocs collator and Search logs |
| Page shows stale content | Cache not yet expired/invalidated | Check cache TTL and publish timestamp |
| Missing `techdocs_metadata.json` | Incompatible generator/output used | Use matching TechDocs CLI/container version |

## 12. Sample deployment workflow for DEVOPS_BACKSTAGE

Assume Backstage runs on Kubernetes with three replicas, Catalog has several thousand entities, and service repositories publish TechDocs independently:

1. Provision a managed PostgreSQL instance in a private network.
2. Configure `backend.database.client: pg`, TLS, and runtime role.
3. Use default database-per-plugin; if given only one database, choose `schema` mode before generating data.
4. Install the `pg` driver and verify plugin migrations/startup.
5. Choose PostgreSQL Search for matching index scale; install Search backend, PG engine, Catalog, and TechDocs collators.
6. If search workload is large, provision Elasticsearch/OpenSearch and replace the PG engine with the Elasticsearch module.
7. Create a dedicated S3 bucket for TechDocs, enable encryption/versioning, and block public access.
8. Configure `techdocs.builder: external` and `techdocs.publisher.type: awsS3` for Backstage.
9. Grant a read-only S3 role to Backstage runtime; grant a write role to repository CI.
10. Add `techdocs-cli generate` and `publish` to CI in repositories containing docs.
11. Scale Backstage replicas behind a load balancer; all replicas share PostgreSQL, Search, and the bucket.
12. Set up backups/PITR, object retention, Search rebuild, and smoke tests.
13. Test PostgreSQL failover, Search disconnect, object storage AccessDenied, and TechDocs recovery.

With this approach, Backstage pod lifecycles are independent of data lifecycles. During scaling or rollouts, replicas access a single consistent source of state and documentation.

## 13. Hands-on exercise

An organization deploys DEVOPS_BACKSTAGE on Kubernetes across staging and production environments. The portal includes Catalog, Scaffolder, TechDocs, CI status plugins, and roughly 20,000 documents/entities indexed in Search.

Design:

1. PostgreSQL connection config per environment, TLS, and runtime roles.
2. Database partitioning per plugin, or schema mode if the DBA provides only a single database.
3. Choice of PostgreSQL Search or OpenSearch, with rationale based on scale and operations.
4. List of backend modules and collators to register.
5. Shared TechDocs bucket/container, entity paths, and `builder: external`.
6. IAM/workload identity separating Backstage read access from CI publish access.
7. Network policies for PostgreSQL, Search, and object storage.
8. Connection budget for three replicas and multiple database-backed plugins.
9. Backup/restore plan for PostgreSQL, Search index, and TechDocs object storage.
10. Test matrix verifying Search, TechDocs, and Catalog work consistently across all replicas.

**Completion criteria:** PostgreSQL serves as the durable persistence source; the Search engine is registered and indexes from the right collators; TechDocs CI publishes to a single shared store; Backstage runtime holds only needed permissions; replicas do not depend on local filesystems; backups/restores and smoke tests are verified.

## Official references

- [Backstage – Database](https://backstage.io/docs/getting-started/config/database/)
- [Backstage – Database Service](https://backstage.io/docs/backend-system/core-services/database/)
- [Backstage – Configuring Plugin Databases](https://backstage.io/docs/tutorials/configuring-plugin-databases/)
- [Backstage – Switching Backstage from SQLite to PostgreSQL](https://backstage.io/docs/tutorials/switching-sqlite-postgres/)
- [Backstage – Search Engines](https://backstage.io/docs/features/search/search-engines/)
- [Backstage – Getting Started with Search](https://backstage.io/docs/features/search/getting-started/)
- [Backstage – TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage – TechDocs Configuration](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage – Using Cloud Storage for TechDocs](https://backstage.io/docs/features/techdocs/using-cloud-storage/)
- [Backstage – Configuring CI/CD to generate and publish TechDocs sites](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [Backstage – Scaling Backstage Deployments](https://backstage.io/docs/deployment/scaling/)
