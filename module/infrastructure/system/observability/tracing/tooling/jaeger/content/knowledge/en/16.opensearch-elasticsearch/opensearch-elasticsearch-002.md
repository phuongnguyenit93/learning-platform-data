# Naming, Index Prefixes, and Data Isolation Across Environments

When Jaeger stores traces in Elasticsearch or OpenSearch, data is written into indices managed by the storage backend. Index naming conventions and prefixes help distinguish Jaeger data from other applications' data, separate production from staging/development, scope templates and retention properly, and restrict read/write permissions per workload.

A clear prefix makes operations easier, yet an index name by itself is not a security mechanism. If the Jaeger Query Service holds credentials that can read all indices, users can still query data from other environments through the API or UI. True isolation requires coordinating storage configuration, backend permissions, Query Service endpoints, and the platform's authentication/authorization layer.

In Jaeger v2, data typically flows from OpenTelemetry/OTLP into the traces pipeline and through the storage exporter to the backend. The Query Service reads the backend to return traces to the Jaeger UI. Component names, configuration schemas, index families, and alias/rollover capabilities depend on the Jaeger v2 distribution and the packaged storage extension. Verify configurations against the running image/version; examples in this article illustrate principles and do not replace the official schema of your deployment.

## 1. What Is an Index in Elasticsearch and OpenSearch?

An index is the logical unit for storing and searching documents. Each index has mappings describing field structures, settings controlling shards/replicas, and document data. For traces, the storage backend may store spans and lookup metadata across one or more index families.

In traditional Jaeger Elasticsearch configurations, similar naming groups are commonly encountered:

- `jaeger-span-*`: span data.
- `jaeger-service-*`: metadata supporting service lists.
- `jaeger-dependencies-*`: service dependency data if dependency generation is enabled.

Actual names, splits, and suffixes depend on the storage implementation version. Some backends may use daily indices, aliases, or rollover mechanisms. Do not assume every Jaeger v2 build creates these exact three index families; inspect the actual indices after writing a test trace.

### Index Name and Index Prefix

A prefix is the stable portion of a name placed before the data-type or time component. Illustrative example:

~~~text
obs-jaeger-prod-span-2026.12.08
obs-jaeger-prod-service-2026.12.08
obs-jaeger-staging-span-2026.12.08
obs-jaeger-staging-service-2026.12.08
~~~

In the example, `obs-jaeger-prod` and `obs-jaeger-staging` are environment-scoped prefixes; `span` and `service` indicate the data family; the trailing part is the date. This is an illustrative convention, not a mandatory Jaeger index name.

A prefix should remain stable throughout an environment's lifecycle. Do not embed trace IDs, request IDs, pod UIDs, or the current date into the configured prefix. The backend or Jaeger can manage suffixes for data types, dates, or rollover policies automatically.

## 2. Designing a Naming Convention

A good convention must be readable, wildcard-filterable, compliant with index naming constraints, and independent of per-request data.

A naming pattern you can use:

~~~text
<organization>-<product>-<environment>-<data-family>-<date-or-generation>
~~~

Examples:

| Environment | Suggested prefix | Illustrative index family |
|---|---|---|
| Production | acme-jaeger-prod | acme-jaeger-prod-span-* |
| Staging | acme-jaeger-stg | acme-jaeger-stg-span-* |
| Development | acme-jaeger-dev | acme-jaeger-dev-span-* |
| QA | acme-jaeger-qa | acme-jaeger-qa-span-* |

If an organization operates multiple clusters or regions, a stable identifier can be included:

~~~text
acme-jaeger-prod-ap-southeast-1
acme-jaeger-prod-eu-west-1
~~~

Only add region/cluster when you need to separate permissions, lifecycles, capacity, or operations. If each cluster already has independent storage, repeating cluster details in every index name may add no benefit.

### Index Naming Rules

Use lowercase letters, digits, and hyphens. Elasticsearch/OpenSearch index names have specific character limits and rules; generally avoid uppercase letters, spaces, and special characters such as backslash, slash, asterisk, question mark, quotation marks, angle brackets, pipe, comma, hash, and colon. Do not start names with a hyphen, underscore, or plus sign, and do not use `.` or `..` as names.

Verify the rules of your deployed backend version before taking a prefix to production. Short, readable prefixes make wildcards, role mappings, lifecycle policies, and dashboards less complex.

### Do Not Put Request Data into Prefixes

A prefix describes storage scope, not individual requests. Avoid patterns like:

- `jaeger-user-12345`
- `jaeger-order-987654`
- `jaeger-pod-7c9d8f6b8d-abcde`
- `jaeger-2026-12-08` changed daily in writer configuration without a rollover plan.

Variable values increase index counts, complicate permissions and lifecycles, and can cause Jaeger writer/query to stop pointing to the same data.

## 3. Separating Index Names from Trace Service Names

Trace service names and index prefixes serve two different purposes:

| Component | Example | Purpose |
|---|---|---|
| Index prefix | acme-jaeger-prod | Selects the storage scope of a Jaeger deployment |
| `service.name` | order-service | Identifies the logical service producing telemetry |
| `service.namespace` | commerce | Groups services by logical domain |
| `service.version` | 2.4.1 | Application version |
| `deployment.environment.name` | production | Deployment environment |
| `k8s.namespace.name` | commerce-prod | Actual Kubernetes namespace |

Do not rename `service.name` to `order-service-prod` solely to distinguish indices if the system already uses `deployment.environment.name` for that purpose. Stable service names enable comparisons across environments and versions. Environment can be set as a resource attribute from the SDK or added by the Collector from trusted sources.

If environments write to a shared backend, the environment attribute helps with querying and analysis. However, this attribute is only metadata; it does not separate indices, enforce permissions, or prevent users from accessing data in other environments.

## 4. Levels of Data Isolation Across Environments

There are multiple ways to separate data. Choose the isolation level based on data sensitivity, compliance requirements, blast radius, and operational capacity.

### Isolation via Separate Clusters

Each environment uses its own Elasticsearch/OpenSearch cluster; for example, production has a dedicated cluster and credentials, while staging has its own cluster.

Advantages:

- Clear data and permission boundaries.
- Staging failures, query load, or indexing pressure are less likely to impact production.
- Different retention, backup, upgrade, and scaling strategies can be applied.
- Easy to restrict network paths and credentials per environment.

In return, infrastructure cost and operational effort increase. This approach fits when production requires strong isolation, has security mandates, or exhibits substantially different workloads.

### Isolation via Separate Index Prefixes and Roles

Environments share a cluster but use different prefixes. The production writer may only write to production index patterns; the staging writer only writes to staging patterns. Reader/query services are similarly scoped to their respective patterns.

Example:

~~~text
Production writer/reader:
  acme-jaeger-prod-*

Staging writer/reader:
  acme-jaeger-stg-*

Development writer/reader:
  acme-jaeger-dev-*
~~~

This is more resource-efficient than separate clusters, though environments still share cluster capacity, control plane, and failure domain. Accurate role mapping and cross-access testing are required.

### Isolation by Tenant or Document Field

Some architectures store multi-tenant data in the same index and attach a tenant/project attribute to each document. In that case, the query layer must reliably enforce tenant filters. If users can omit filters or call the Query API/backend directly, tenant metadata alone provides no secure isolation.

Use this model only when storage, the Jaeger query path, or a gateway provides verified tenant-based authorization. Do not merely add an `environment` field and treat it as a security boundary.

### Isolation via Separate Jaeger Deployments

You can run separate Jaeger v2 Query Services and ingest pipelines per environment, with each deployment using distinct endpoints, prefixes, and credentials. This clarifies ownership and reduces the risk of misconfiguring queries against the wrong backend.

If sharing a storage cluster, ensure each Jaeger deployment's role accesses only its assigned prefix. Separating processes while reusing cluster-wide credentials does not create data isolation.

## 5. Recommended Model for Production and Non-Production

For a system with production, staging, and development, you can start with this structure:

~~~text
OpenTelemetry apps - production
       |
       v
Jaeger v2 production pipeline
       |
       | writer credential: prod only
       v
acme-jaeger-prod-*  <---- production Query Service

OpenTelemetry apps - staging
       |
       v
Jaeger v2 staging pipeline
       |
       | writer credential: staging only
       v
acme-jaeger-stg-*   <---- staging Query Service

OpenTelemetry apps - development
       |
       v
Jaeger v2 development pipeline
       |
       | writer credential: dev only
       v
acme-jaeger-dev-*   <---- development Query Service
~~~

In this model, each pipeline has an appropriate storage prefix and credentials. The production Query Service only reads production data. If an organization needs a unified interface across environments, use a query layer with clear authentication and authorization; do not grant read-all-indices credentials to everyone just for search convenience.

## 6. Configuring Prefixes in Jaeger v2

Jaeger v2 uses OpenTelemetry Collector component/extension configuration. Component names, YAML paths, and field names for Elasticsearch/OpenSearch can vary across distributions and versions. Some traditional Jaeger storage setups use an option similar to `index_prefix`; do not assume that field exists with the exact same name and location in every Jaeger v2 image.

Before configuring:

1. Identify the exact Jaeger v2 image and tag/version.
2. Confirm the storage extension/exporter for Elasticsearch or OpenSearch is present in the image.
3. Read the component's configuration schema from that exact distribution.
4. Locate fields controlling prefix, alias, index date, templates, and rollover if supported.
5. Configure both writer and Query Service with the same prefix/backend.
6. Verify the actual indices created after sending a test trace.

The example below is an illustrative configuration model, not verbatim copy-pasteable YAML:

~~~yaml
# PSEUDOCONFIG: replace with the schema of the Jaeger v2 distribution in use.
storage:
  backend: elasticsearch
  endpoint: https://search-prod.example.internal
  index_prefix: acme-jaeger-prod
  credentials:
    secret_ref: jaeger-prod-storage
~~~

Do not place passwords, tokens, or private keys directly in committed configuration files. Use Kubernetes Secrets or a secret manager and grant least-privilege credentials.

### Writer and Query Service Must Agree

A common misconfiguration is having the writer write to the production prefix while the Query Service reads the staging prefix, or vice versa. In that situation:

- The Collector may report successful exports.
- New indices still appear in the cluster.
- Jaeger UI cannot find traces because the Query Service is reading a different index pattern.

Verify both configuration paths. If the Jaeger v2 deployment shares one storage extension for ingest and query, verify that extension points to the right backend and prefix. If the two components are configured separately, compare endpoints, clusters, credentials, and index namespaces.

## 7. Index Templates and Mappings

Index templates apply settings and mappings to new indices matching a pattern. For Jaeger data, templates must be compatible with the schema written by the storage implementation. An incompatible mapping can cause write failures, alter field types, or break tag-based queries.

Contents to manage in a template:

- Number of shards and replicas.
- Mappings for timestamp, duration, and identifier fields.
- Data types for indexed attributes.
- Dynamic mapping policy.
- Refresh interval suited to ingest/query.
- Compression and codec if supported by the backend.
- Lifecycle/rollover policy.

Templates should be scoped by environment-specific patterns, such as `acme-jaeger-prod-*` and `acme-jaeger-stg-*`. If all environments share one template, confirm settings and mappings are truly identical; if production needs different retention/replicas, use separate templates with explicit priority ordering.

Do not hand-craft mappings for Jaeger documents based on guesswork. Inspect templates created or provided by the storage extension, mappings of actual indices, and corresponding documentation. When upgrading Jaeger or the storage backend, verify schema compatibility before modifying templates.

## 8. Aliases, Rollover, and Time-Based Index Names

An index alias is a logical name pointing to one or more physical indices. Aliases allow applications to read/write through a stable name while the backend rolls over indices based on time or size.

Conceptual example:

~~~text
Write alias:
  acme-jaeger-prod-span-write
        |
        v
Current physical index:
  acme-jaeger-prod-span-000042

Read alias:
  acme-jaeger-prod-span-read
        |
        +--> acme-jaeger-prod-span-000041
        +--> acme-jaeger-prod-span-000042
~~~

Alias names and rollover behavior must match how the Jaeger storage implementation queries and writes data. Do not create aliases on your own and assume Jaeger will use them automatically. Check supported alias/rollover options, alias management permissions, and the rollover procedure in your running version.

During rollover, verify:

- The write alias points to the correct write index.
- The query alias or index pattern covers the data that needs to be read.
- The new index receives the right template.
- The retention policy applies to the new index.
- Jaeger Query Service continues finding older traces within the retention window.

## 9. Retention and Lifecycle by Environment

Production, staging, and development typically have different storage requirements. For example, production might need to retain traces for seven days for incident investigation, staging only two days, and development only one day. These are illustrative policies; actual values should reflect operational objectives and costs.

| Environment | Illustrative retention | Reason |
|---|---:|---|
| Production | 7–14 days | Incident and regression investigation |
| Staging | 2–3 days | Verifying recent releases |
| Development | 1 day | Short-term debugging |
| Performance test | Per test run | Benchmark comparison, then archive or delete |

Apply lifecycle policies per distinct index pattern. Elasticsearch supports Index Lifecycle Management depending on version; OpenSearch provides Index State Management or an equivalent lifecycle mechanism. Policy names, APIs, and features depend on version.

Do not attach a broad deletion policy like `acme-jaeger-*` if production and non-production require different retention windows. Verify policy ordering, pattern matching, and index rollover to avoid accidentally deleting production data.

### Retention Does Not Replace Sampling

Sampling decides which traces are sent/stored. Retention decides how long stored data remains available. Separating prefixes by environment does not reduce the trace rate; it only organizes where data is written. To reduce storage footprint, evaluate sampling, span size, retention, and index overhead together.

## 10. Access Permissions by Index Pattern

Each environment should have dedicated credentials for writers and readers if supported by the backend. Illustrative permission principle:

| Principal | Permissions | Index pattern |
|---|---|---|
| Jaeger production writer | Create/write/index as required by component | acme-jaeger-prod-* |
| Jaeger production reader | Read/search | acme-jaeger-prod-* |
| Jaeger staging writer | Create/write/index as required by component | acme-jaeger-stg-* |
| Jaeger staging reader | Read/search | acme-jaeger-stg-* |
| Jaeger development writer/reader | Only permissions needed for dev | acme-jaeger-dev-* |

Actual permissions must cover operations the storage extension performs, such as creating indices, writing documents, reading mappings, or managing aliases/templates if the component performs those actions. Do not grant cluster-admin or cluster-wide management permissions to Jaeger if it only needs to write traces.

Separating writers and readers reduces blast radius. Writers do not necessarily need to read all data; the Query Service does not necessarily need template management or index deletion permissions. However, a component may require certain management actions during initialization; verify from documentation and actual logs.

### Prefix Is Not Authorization

If a Query Service has a role reading `acme-jaeger-*`, users accessing that service can search production, staging, and development unless an authorization layer restricts scope. Selecting an environment by default in the UI does not protect the Query API from arbitrary requests.

Test by:

1. Using the production reader to call the API with a known staging trace ID.
2. Confirming the request is denied or cannot read staging data per policy.
3. Using the staging reader to query a production trace and confirming access is denied.
4. Testing both the UI and direct Query API calls.
5. Verifying storage endpoints cannot be accessed with credentials from another environment.

If the backend does not support suitable index-level permissions, use separate clusters or a verified isolated gateway/query layer.

## 11. Isolation in Kubernetes

When Jaeger v2 and OpenSearch/Elasticsearch run in Kubernetes, deployments and secrets can be organized by environment namespace:

~~~text
Namespace observability-prod
  jaeger-prod
  Secret: jaeger-prod-storage
  NetworkPolicy -> search-prod endpoint

Namespace observability-stg
  jaeger-stg
  Secret: jaeger-stg-storage
  NetworkPolicy -> search shared endpoint (stg role)
~~~

Namespaces establish Kubernetes administrative boundaries but do not automatically separate indices within a shared search cluster. Combine:

- Dedicated ServiceAccounts and Secrets.
- Least-privilege RBAC for the Kubernetes API if Jaeger needs to read metadata.
- NetworkPolicy restricting egress to the right storage endpoint.
- Index roles scoped to the prefix.
- Separate Ingress/authentication for the UI and Query API.
- Accurate environment resource attributes matching the workload.

Do not mount a single cluster-wide credential secret across all Jaeger deployments. Do not place production storage endpoints into a shared ConfigMap if staging teams can edit or read that configuration.

## 12. Verifying Indices Being Created

After deployment, send a test trace from each environment and inspect the indices in OpenSearch/Elasticsearch. The commands below are observation examples; adjust endpoints, TLS, and authentication:

~~~bash
# List production indices by prefix
curl -sS 'https://search.example.internal/_cat/indices/acme-jaeger-prod-*?v'

# List staging indices
curl -sS 'https://search.example.internal/_cat/indices/acme-jaeger-stg-*?v'

# Inspect aliases
curl -sS 'https://search.example.internal/_cat/aliases/acme-jaeger-prod-*?v'

# Inspect mappings of a specific index
curl -sS 'https://search.example.internal/acme-jaeger-prod-span-2026.12.08/_mapping'
~~~

The `_cat`, alias, and mapping API paths are similar across Elasticsearch/OpenSearch, though responses and required permissions depend on version. Do not expose real passwords/tokens in shell history; use your environment's secure credential mechanism.

Verify:

- Production traces increment only indices under the production prefix.
- Staging traces increment only indices under the staging prefix.
- New indices have mappings and settings matching the template.
- Aliases/rollover point to the right indices if used.
- Each environment's Query Service finds the trace just sent.
- Credentials of one environment cannot read another environment's index pattern.

If indices do not appear, check storage exporter, receiver, and backend logs; do not manually create empty indices to mask write errors.

## 13. Diagnosing When Jaeger Cannot Find Traces

| Symptom | Possible cause | How to check |
|---|---|---|
| Exporter writes successfully but UI is empty | Query Service uses a different prefix/backend | Compare endpoint, storage name, and prefix between writer and query |
| Indices appear under the wrong prefix | Environment config or storage prefix misconfigured | Inspect loaded config and actual rollout |
| Production traces mixed into staging | Writers share prefix/credentials or routing is wrong | Inspect index names, resource environment, and principal |
| Writer gets 403 | Role lacks create/write permissions or index pattern mismatch | Check backend audit/security logs and role mappings |
| Query returns 403 | Reader lacks search/read permissions | Check Query Service index pattern permissions |
| New index lacks template | Template pattern does not match prefix or wrong priority | Check index template matching and mappings |
| Old traces disappear | Lifecycle/retention deleted indices or alias stopped pointing to them | Check policies, index state, and retention |
| Alias points to wrong index | Rollover or bootstrap failed | Check alias membership and write index |
| One environment sees another environment's data | Reader role is too broad or query gateway lacks authorization | Test direct API calls and backend permissions |
| Service list empty after prefix change | Query Service reads new namespace while data remains in old prefix | Scope migration and historical queries |

### Investigation Sequence

1. Record the trace ID, environment, and timestamp of the test request.
2. Confirm the SDK exported OTLP and the Jaeger receiver accepted the spans.
3. Verify the storage exporter is writing to the intended cluster.
4. List indices matching the expected environment prefix.
5. Verify the document/trace exists in the corresponding index using authorized backend tools.
6. Confirm the Query Service reads the right cluster, prefix, alias, and tenant.
7. Check roles, index patterns, and HTTP responses.
8. Inspect templates, mappings, rollover, and lifecycle if the index exists yet queries fail.

Do not conclude sampling dropped traces if the data was actually written under another prefix. Nor conclude indices were deleted if the Query Service is simply reading the wrong alias or endpoint.

## 14. Changing Prefixes and Migrating Data

Changing a prefix usually causes the writer to create or use a new index namespace. Historical data does not automatically move to the new prefix. After the change, the UI may only show new traces in the new namespace while old traces remain in old indices.

Before changing a prefix:

1. Identify the reason for the change and affected environments.
2. Document current index patterns, aliases, templates, lifecycle policies, and roles.
3. Determine how long old data must be retained and trace links from tickets/logs.
4. Pick a strategy: dual-read both prefixes during transition, reindex historical data, or accept the historical cutoff.
5. Verify mappings and templates of the target index.
6. Test migrating a small dataset and verify trace ID lookups as well as service/time-range searches.
7. Update writer, Query Service, roles, and lifecycle under a coordinated plan.
8. Monitor ingest and query after cutover; delete old indices only when retention and investigation policies permit.

Do not change prefixes before confirming which pattern the Query Service reads. Do not delete old indices just because the new writer created new indices; historical data may still be needed.

## 15. Conventions for Multiple Teams or Tenants

If multiple teams share Jaeger, you can differentiate by environment and team at the deployment or tenant level. Example:

~~~text
acme-jaeger-prod-commerce-*
acme-jaeger-prod-payments-*
acme-jaeger-stg-commerce-*
acme-jaeger-stg-payments-*
~~~

Only include team in the prefix when separate storage, lifecycle, or permissions are required. If the goal is simply filtering traces by service owner, use resource attributes like `team.name` or equivalent metadata and keep a shared environment prefix. However, attributes do not replace authorization.

Avoid creating an index prefix per service if the storage implementation manages services within shared index families. Over-partitioning can create many small indices/shards, increase cluster overhead, and make aggregation harder for Jaeger Query Service. Design around how the storage extension organizes data, not solely around grouping preferences.

For true tenant isolation, verify every read path: Jaeger UI, Query API, API gateway, storage credentials, and backend management endpoints. Test cross-access using each tenant's distinct principal.

## 16. Checklist Before Putting a Naming Convention into Production

- Prefixes are stable, lowercase, and contain no per-request data.
- Clear conventions exist for environment, region/cluster, and data family.
- `service.name` is kept stable; environment is represented by a dedicated resource attribute.
- Writer and Query Service use the same endpoint, prefix/alias, and data scope.
- Index templates match patterns and the Jaeger storage implementation's schema.
- Aliases/rollover have been tested if used by the component.
- Lifecycle/retention applies to the intended prefix and will not accidentally delete production.
- Writers and readers have separate credentials with least-privilege permissions.
- The Query API is protected, not just the UI.
- Kubernetes Secrets, RBAC, and NetworkPolicies are separated by environment.
- Cross-environment trace queries have been tested and confirmed blocked.
- Test traces sent from each environment confirm indices are created under the expected prefix.
- Plans exist for backup, restore, migration, and rollback when changing prefixes.
- Components and schemas have been verified in the running Jaeger v2 image.

## 17. Principles to Remember

- Prefixes organize indices; they do not establish a security boundary by themselves.
- Use stable prefixes per environment; avoid trace IDs, pod IDs, or variable values in index names.
- Separate `service.name` from index prefixes; use distinct resource attributes for version and environment.
- Isolation can be achieved via dedicated clusters, separate prefixes/roles, tenant-aware query, or separate Jaeger deployments; choose according to required isolation.
- Writer and Query Service must read/write the same backend and namespace.
- Templates, mappings, aliases, rollover, and lifecycles must match actual index patterns.
- Grant permissions by index pattern per environment and test cross-access via both UI and API.
- Kubernetes namespaces and environment attributes do not replace backend permissions.
- Changing prefixes does not migrate historical data automatically; plan for dual-read, reindex, or historical cutoff.
- Verify storage components and schemas against the deployed Jaeger v2 distribution.

A solid index naming convention makes Jaeger data easier to manage, search, and apply environment-specific retention. Reliable isolation additionally requires proper credentials and index permissions, a properly scoped Query Service, and cross-access verification. When prefixes, templates, aliases, lifecycles, and permissions are managed consistently, production and non-production can share infrastructure in a controlled way or be split into dedicated clusters when security and availability requirements demand it.
