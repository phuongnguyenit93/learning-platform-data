# Compatibility Inventory for Clients, Plugins, Kibana, and Features in Use

Before upgrading Elasticsearch, you need full visibility into every component connecting to the cluster and every feature the system actually uses. A cluster may start up cleanly after an upgrade while applications still fail because a client is incompatible, a plugin has no matching release, Kibana is out of sync, an API has been removed, or a feature in use is no longer supported in the target version.

A compatibility inventory turns a generic upgrade plan into a verifiable list of tasks. The output must answer: what version the system currently runs; what version it will upgrade to; which clients, plugins, and integrations depend on it; which APIs and features are called; which items are deprecated or removed; which items require replacement, reconfiguration, reindexing, or license changes; who owns each item; and what test evidence confirms compatibility.

This lesson belongs to the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analytics—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—along with practical shard administration, query optimization, security, backups, and Java or Spring Data Elasticsearch integration. Within the **Upgrades and Migration** chapter, this lesson focuses on inventorying compatibility for clients, plugins, Kibana, and active features before choosing an upgrade path.

## 1. Inventory Objectives and Boundaries

Compatibility inventorying has three objectives:

1. **Determine the current state:** versions, topology, clients, plugins, Kibana, configurations, APIs, and features in use.
2. **Cross-check against the target version:** support status, limits, default changes, deprecated APIs, removed APIs, and license requirements.
3. **Create a remediation plan:** library upgrades, API replacements, plugin replacements, configuration updates, data migration, testing, and owner assignment.

The scope must include both components visible inside the cluster and components outside the cluster. Inspecting Elasticsearch nodes alone is not enough: Java applications, Spring Data, Python clients, Logstash, Beats/Elastic Agent, Kibana plugins, dashboards, scheduled jobs, and operational tools can all depend on legacy behavior.

### Distinguishing Compatibility Types

| Type | Question to Answer |
|---|---|
| Server compatibility | Does the source version have a supported upgrade path to the target version? |
| Client compatibility | Do the client library and transport support the target server version? |
| API compatibility | Are the APIs, requests/responses, headers, and semantics still supported? |
| Plugin compatibility | Does the plugin have a build targeting the exact target Elasticsearch or Kibana version? |
| Data compatibility | Can existing mappings, indices, snapshots, templates, and data be read or converted? |
| Feature compatibility | Do queries, aggregations, analyzers, scripts, ILM, vectors, SQL/ES\|QL, and other features still work? |
| Security compatibility | Do TLS, authentication, authorization, realms, roles, and API keys work under the new configuration? |
| License compatibility | Is the feature still covered by the current license or does it require a license change? |
| Operational compatibility | Are monitoring, alerting, backup, restore, deployment, and automation compatible? |

A component can be compatible at the protocol level yet incompatible at the feature level. For example, a client can send requests to a new server, while the specific API the application calls has changed or the feature requires a different license.

## 2. Locking In Source and Target Versions

Before building a matrix, record the exact currently running version and the planned target version. Do not use generic labels like "Elasticsearch 8" when compatibility decisions require minor/patch precision.

Collect at a minimum:

- Elasticsearch version on every node.
- Distribution, build flavor, and build hash if available.
- Kibana version.
- Versions of Logstash, Beats, Elastic Agent, APM Server, or other Elastic Stack components.
- Client versions in each application and job.
- Elasticsearch plugin and Kibana plugin versions.
- Current license and features depending on that license.
- Operating system, JDK/runtime, container base image, and deployment method.
- Source version, target version, and supported intermediate steps.

Check the cluster version:

~~~http
GET /
~~~

Check node versions and roles:

~~~http
GET _nodes?filter_path=nodes.*.name,nodes.*.version,nodes.*.roles,nodes.*.build_flavor,nodes.*.build_hash
~~~

Every node in the cluster must be in a state appropriate for the upgrade stage. During a rolling upgrade, multiple node versions may coexist temporarily according to the supported procedure; record clearly whether this is a transitional state or steady-state operation.

### Do Not Infer the Upgrade Path

Elasticsearch enforces upgrade path rules by major version and source version. Some paths require upgrading to the final minor or a minimum baseline version of the current major before moving to the next major version. Consult the Upgrade Elasticsearch documentation for the exact target version and Upgrade Assistant to determine intermediate steps.

Do not assume you can skip a major version. Do not assume snapshots from a newer version can be restored to an older version. Indices created by a newer version may not open on an older version.

Record these milestones explicitly:

| Milestone | Value to Record |
|---|---|
| Source version | Current Elasticsearch version |
| Required source baseline | Minimum version required before upgrading |
| Intermediate version | Mandatory intermediate version if any |
| Target version | Exact target version |
| Kibana target | Kibana version compatible with target Elasticsearch |
| Client target | Planned client library version |
| Plugin target | Plugin build matching target server/Kibana |
| Upgrade path evidence | Official documentation links and pre-upgrade check results |

## 3. Inventorying Clients and Connection Libraries

Every application or process connecting to Elasticsearch must have its own inventory row. Do not lump all Java clients into one entry if they have different library versions, owners, or release schedules.

### Types of Clients to Look For

- Java API Client: the modern official Java library.
- Spring Data Elasticsearch and Spring Boot starters.
- Elasticsearch REST High Level Client (HLRC) in legacy applications.
- TransportClient in very old applications.
- Official clients for JavaScript/TypeScript, Python, .NET, Go, Ruby, PHP, and other languages.
- Custom HTTP clients built on Apache HttpClient, OkHttp, WebClient, or RestTemplate.
- SQL JDBC/ODBC drivers and BI tools.
- Logstash Elasticsearch output/input plugins.
- Beats, Elastic Agent, APM integrations, and connectors.
- Admin scripts, cron jobs, ETL pipelines, notebooks, and migration tools.

### Finding Dependencies in Source Code

With Maven:

~~~bash
mvn dependency:tree
~~~

With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

With Node.js:

~~~bash
npm ls
~~~

With Python:

~~~bash
python -m pip freeze
~~~

Search repositories for indicators of legacy API or client usage:

~~~bash
rg -n "TransportClient|RestHighLevelClient|elasticsearch-rest-high-level-client|elasticsearch-java|ElasticsearchClient" .
~~~

These commands are only a starting point. Dependency trees cannot detect dynamically loaded clients, hand-written HTTP requests in scripts outside the repository, or separate workloads managed by operations teams. Cross-check connection logs, service catalogs, deployment manifests, CI/CD pipelines, and running workload lists.

### Per-Client Inventory

| Field | Content |
|---|---|
| Application/service | Application or job name |
| Owner | Responsible team |
| Runtime | Java/JDK, Node.js, Python, .NET, or other runtime |
| Client library | Artifact/package name and version |
| Framework | Spring Boot, Spring Data, or other framework |
| Transport | HTTP client, REST, JDBC/ODBC, or connector |
| Source cluster | Current cluster and version |
| Target cluster | Target cluster and version |
| Auth/TLS | Basic, API key, mTLS, CA/truststore |
| API usage | APIs called and call frequency |
| Feature usage | Query, aggregation, bulk, PIT, vector, SQL... |
| Compatibility evidence | Compatibility matrix, tests, logs, or documentation |
| Required action | Keep as-is, upgrade client, replace API, or rewrite |
| Owner/status | Assignee and status |

### Notes for Java and Spring Data

Inspect all three layers:

1. Spring Boot version.
2. Spring Data Elasticsearch version belonging to the corresponding release train.
3. Elasticsearch Java API Client or transport version selected by dependency management.

Use the Spring Boot BOM or dependency management to keep libraries aligned. Do not bump the Elasticsearch Java API Client to an arbitrary version on its own and assume Spring Data will continue working as before.

For legacy applications:

- **TransportClient** has been removed in newer Elasticsearch versions; migrate to a REST-based client.
- **RestHighLevelClient** is deprecated and needs a plan to transition to Java API Client along an appropriate upgrade path.
- Older Spring Data APIs may have renamed methods, changed return types, or changed client configuration.
- Custom serializers, `JsonpMapper`, request builders, exception handling, and bulk listeners must be retested.
- Custom queries sent via the low-level REST client must be checked against API versions and response schemas.

Do not check only whether the application compiles. Run integration tests to verify actual requests, mappings, search results, bulk partial failures, timeouts, and authentication.

### Client Compatibility Rules

Official clients typically have their own major/minor compatibility policies. A client may communicate with a newer server within certain bounds while not understanding new features or supporting new responses. Read the compatibility policy of the exact library and version; do not assume compatibility simply because an endpoint returns HTTP 200.

REST API compatibility mode, if supported by the version, can help some older clients work during a transition period. It is not a long-term fix for removed APIs and does not guarantee compatibility for every request, response, or feature.

## 4. Inventorying Elasticsearch Plugins

Plugins can provide analyzers, tokenizers, token filters, ingest processors, repositories, mappers, or integration features. An incompatible plugin can prevent a node from starting or prevent an index from opening.

### Collecting the Plugin List

From the API:

~~~http
GET _cat/plugins?v
~~~

Detailed per-node view:

~~~http
GET _nodes/plugins?filter_path=nodes.*.name,nodes.*.version,nodes.*.plugins.name,nodes.*.plugins.version,nodes.*.plugins.description
~~~

From each host/node, you can use the plugin CLI:

~~~bash
bin/elasticsearch-plugin list
~~~

Do not check only one node. In a multi-node cluster, plugins must be installed on the exact nodes whose roles and workloads use them. Record the plugin name, version, node, purpose, dependent indices/fields/pipelines, and release source.

### Categorizing Plugins

| Category | Examples | Compatibility Questions |
|---|---|---|
| Analysis | ICU, Kuromoji, phonetic, synonym-related extensions | Do the analyzer/tokenizer preserve behavior and existing indices? |
| Ingest | Attachment or third-party processors | Is the processor still supported and does output mapping change? |
| Repository | S3, Azure, GCS, or repository plugins | Can snapshot repositories be read/written after upgrading? |
| Mapper | Plugins adding field types or mappers | Can old indices open and do queries preserve semantics? |
| Security/integration | Authentication realms or extensions | Are security APIs and configurations still valid? |
| Observability | Metrics or monitoring plugins | Do dashboards/metric pipelines still receive data? |

Elasticsearch plugins typically must be built for the exact target Elasticsearch version. Check compatibility matrices and official plugin artifacts; do not assume an old plugin will run on a new server. Plugins installed on nodes must be deployed consistently according to cluster requirements.

### Inventorying Plugins That May No Longer Be Needed

Some plugins may have been superseded by built-in features, other components, or application-layer processing pipelines. Record:

- Which plugins are referenced by index settings?
- Which analyzers or tokenizers use a plugin?
- Which ingest pipelines invoke a plugin processor?
- Which snapshot repositories depend on a plugin?
- Which scripts, queries, or mappings require a plugin?
- Can it be replaced by a built-in feature?
- Would replacing it alter the token stream, data, or query results?

If you remove a plugin that provides an analyzer used to index existing data, removing it can prevent indices from opening or prevent creating that analyzer. Keep the plugin until indices have been migrated to the new mapping/analyzer and reindexing is complete.

## 5. Inventorying Kibana and Kibana Plugins

Kibana is part of the Elastic Stack and has strict version compatibility with Elasticsearch. When upgrading, plan both together, typically using the same release version to avoid unsupported states.

### Information to Inventory

- Kibana and Elasticsearch versions.
- Custom Kibana plugins and each plugin's version.
- Data views (formerly index patterns).
- Saved searches, dashboards, visualizations, and maps.
- Alerting rules, connectors, actions, and destinations.
- Reporting jobs and report schedules.
- Machine Learning jobs, data frame transforms, or transforms.
- Spaces, role mappings, feature controls, and security settings.
- Fleet policies, Elastic Agent integrations, and package versions.
- Custom-built plugins, Kibana APIs they call, and Node.js dependencies.
- Saved objects that require export/import or migration.

Check Kibana version via the Status API:

~~~http
GET /api/status
~~~

When calling Kibana APIs, some endpoints require an anti-CSRF header, for example:

~~~http
kbn-xsrf: true
~~~

The plugin list can be viewed using the CLI on the Kibana host:

~~~bash
bin/kibana-plugin list
~~~

You can also inventory via the Kibana UI under Stack Management, Integrations, Fleet, Rules and Connectors, Saved Objects, and Upgrade Assistant. Menu names may vary by version and license.

### Kibana Plugins

Custom plugins must be built and tested against the exact target Kibana version. Plugins may depend on internal APIs or packages with no cross-version compatibility guarantees. Document clearly:

- Plugin ID, version, package, and source.
- Kibana versions supported by the plugin.
- Kibana APIs called by the plugin.
- Node.js dependencies and build tools.
- UI routes, saved object types, and migration hooks.
- Maintenance status and responsible owner.
- Build, installation, and smoke test results on target Kibana.

Do not copy a plugin directory wholesale from old Kibana to new Kibana if the plugin documentation requires rebuilding/reinstalling. Any plugin without a compatible build must be treated as a blocker for dependent features.

### Saved Objects and Dashboards

Kibana stores dashboards, visualizations, data views, alerting rules, and many configurations as saved objects. When upgrading:

- Export saved objects by space or required group.
- Check whether objects reference data views, indices, fields, or plugins.
- Check for migration and import conflicts.
- Verify dashboards after index mapping changes.
- Verify alerting rules and connectors execute properly.
- Keep exported backups and a rollback plan according to procedure.

Do not edit Kibana's internal indices directly to "migrate" saved objects. Use the export/import API or UI and the supported upgrade workflow. Some saved objects migrate automatically when Kibana starts; back up and test in staging first.

## 6. Inventorying APIs and Protocols in Use

A library may be compatible while the application still depends on deprecated or removed APIs. Locate both APIs called in source code and APIs triggered by dashboards, connectors, and automation.

### API Groups to Review

- Document APIs: Index, Get, Update, Delete, Bulk.
- Search APIs: Search, Count, Explain, Validate, Profile, PIT, `search_after`.
- Mapping/settings: put mapping, index settings, templates, aliases.
- Aggregations: bucket, metric, pipeline aggregations.
- Ingest: ingest pipelines, simulate, enrich.
- Lifecycle: ILM, data streams, rollover, shrink, force merge.
- Snapshot/restore and repositories.
- Security: users, roles, API keys, realms, role mappings.
- Cluster/node APIs and cat APIs.
- Remote cluster, CCS, and CCR.
- SQL, JDBC/ODBC, and ES|QL.
- Vector search, kNN, semantic search, inference, and rank features.
- Transforms, rollups, or legacy analytics features.
- Scripts, stored scripts, and Painless contexts.

### Finding Legacy APIs in Source

Search for request paths, class names, methods, and headers across source code, configurations, dashboard exports, and operational scripts. Do not search only for client class names, because requests can be constructed dynamically via URLs or strings.

Patterns to watch for:

- Legacy endpoints or deprecated API aliases.
- Renamed or retyped request/response fields.
- Changed default behaviors.
- Queries or aggregations with changed semantics.
- Changed authentication headers or security APIs.
- APIs restricted by new licenses or privileges.
- APIs superseded by newer APIs.

### Checking Deprecations from Elasticsearch

Elasticsearch provides the Deprecation Info API:

~~~http
GET /_migration/deprecations
~~~

This API returns deprecation issues detected in the cluster, depending on version and check scope. Save results alongside the source version and resolve each item individually.

Deprecation output is not an exhaustive list of every API called by applications. It cannot detect rare requests, scheduled-only requests, unexecuted code paths, or APIs called from external clients. Combine source scanning, logs, Kibana Upgrade Assistant, and functional testing.

### Kibana Upgrade Assistant

Use Upgrade Assistant to review deprecations and version-specific changes for Elasticsearch and Kibana. Record each warning, affected index or saved object, recommended remediation, and verification status.

Do not mark a warning as complete simply because it disappears from the UI. Save evidence such as test requests, new mappings, dashboard tests, or reindex results.

## 7. Inventorying Elasticsearch Features and Configurations

An upgrade can preserve an API while changing how a feature works, its limits, default settings, or license requirements. Inventory the features actually in use, not just those enabled.

### Indices, Mappings, and Templates

Collect:

~~~http
GET _cat/indices?v
~~~

~~~http
GET _cat/aliases?v
~~~

~~~http
GET _cat/data_streams?v
~~~

~~~http
GET _index_template
~~~

~~~http
GET _component_template
~~~

~~~http
GET _template
~~~

Evaluate:

- Are any field types deprecated or changed?
- Do dynamic mappings and dynamic templates create unexpected new fields?
- Do legacy index templates need conversion to composable templates?
- Do aliases, write indices, and data streams have the expected semantics?
- Do mappings use field types provided by a plugin?
- Are there fields exceeding limits or index settings no longer supported?
- Do old indices require reindexing to use new features or formats?

### Analyzers and Normalizers

Inventory analyzers, tokenizers, character filters, and token filters:

- Built-in and custom analyzers.
- Plugin-provided tokenizers/filters.
- Inline synonyms, file-based synonyms, or synonym sets.
- Index analyzers and search analyzers.
- Normalizers on keyword fields.
- Analyzers used in templates and index patterns.
- Analyzers called directly by applications via the Analyze API.

Index-time analyzer changes can alter token streams. If the target version or plugin produces different tokens, run a golden corpus and plan a reindex. Do not treat a server upgrade as proof that tokenization remains unchanged.

### Query DSL, Aggregations, and Scripting

List queries and aggregations frequently used by applications:

- `bool`, `match`, `multi_match`, `phrase`, `fuzzy`, `wildcard`, `regexp`.
- `nested`, parent/child, geo, and `range`.
- `terms`, `date_histogram`, `composite`, and pipeline aggregations.
- Runtime fields and script fields.
- Painless scripts, stored scripts, and script contexts.
- Highlighting, suggestions, rescoring, and search pipelines.

Evaluate both syntax and semantics. A query may still parse while producing different scores, result ordering, precision, or performance after upgrading.

### Vector and Semantic Search

If vector search is used, record:

- Vector field types and dimensions.
- Similarity metrics.
- HNSW/indexing settings.
- kNN queries and filter behavior.
- Quantization or vector optimization settings.
- Inference endpoints/models and model versions.
- Hybrid search, rank fusion, and search pipelines.
- Licensing, hardware, and resource limits.

Verify that the target version supports the exact vector types, APIs, and inference integrations in use. For vector indices, re-measure recall, latency, indexing throughput, and storage size after migration; do not check only that requests succeed.

### Lifecycle, Snapshots, and Ingest

Inventory:

~~~http
GET _ilm/policy
~~~

~~~http
GET _ingest/pipeline
~~~

~~~http
GET _snapshot
~~~

~~~http
GET _cluster/settings?include_defaults=true&flat_settings=true
~~~

Evaluate ILM policies, SLM policies, rollover, data stream lifecycle, ingest pipelines, enrich policies, snapshot repositories, and secure settings. Some repository or integration configurations require plugins, credentials, or system permissions in the target version.

When collecting pipelines or settings, review and redact secrets, tokens, internal endpoints, or sensitive data before adding them to inventory reports.

### Security and Licensing

Inventory:

- Authentication realms: native, LDAP, Active Directory, SAML, OIDC, or PKI.
- Roles, role mappings, and index privileges.
- API keys, service accounts, and credential rotation.
- TLS CAs, node certificates, HTTP certificates, and client certificates.
- Audit logging and security policies.
- Document/field-level security if used.
- Current license and license-dependent features.

Do not export or store plaintext passwords, private keys, or API keys in inventory documents. Record only the credential type, owner, secret manager location, expiration date, and testing method.

## 8. Inventorying Out-of-Cluster Integrations

An Elasticsearch cluster usually sits within an ecosystem of services. Integrations can break after an upgrade even when the primary client still works.

Inventory at a minimum:

| Integration | What to Check |
|---|---|
| Logstash | Version, input/output plugins, pipeline config, templates, and authentication |
| Beats/Elastic Agent | Agent version, integration packages, ingest pipelines, and data streams |
| APM | Agent version, intake endpoint, authentication, and index templates |
| Kafka/CDC | Connectors, serialization, event schema, offsets, and retries |
| Snapshot object storage | S3/Azure/GCS plugins, IAM, repository settings, and restores |
| LDAP/AD/SAML/OIDC | Realm config, certificates, metadata, role mappings, and redirects |
| Proxy/load balancer | TLS termination, path prefixes, idle timeouts, headers, and routing |
| Monitoring/alerting | Metric names, exporters, dashboards, alert rules, and webhooks |
| BI/JDBC/ODBC | Drivers, SQL compatibility, authentication, and query behavior |
| Custom ETL/jobs | Runtime, client, API, schedule, and data transformations |

For each integration, determine the current version, target version, protocol, authentication, owner, and test evidence. An integration with no owner or unknown schedule is a risk because failures may surface days later.

## 9. Checking Licenses and Feature Dependencies

Not every feature carries the same license requirements across all versions or distributions. During an upgrade, a feature may:

- Move from beta/experimental to another status.
- Move to a different distribution or license tier.
- Change usage limits.
- Change APIs or configuration methods.
- Be deprecated or removed.
- Be replaced by another feature.

Create a dedicated table:

| Feature | Where Used | Current License | Target Conditions | Evidence |
|---|---|---|---|---|
| Security realm | Cluster auth | Record current tier | Check release/license docs | Login test |
| Alerting/connectors | Kibana spaces | Record current tier | Check feature matrix | Rule test |
| Machine Learning | ML jobs | Record current tier | Check target tier | Job validation |
| Vector/inference | Search pipeline | Record current tier | Check feature/version | Recall/latency test |
| Cross-cluster | Remote clusters | Record current tier | Check target | CCS/CCR test |

Do not infer licensing solely from feature names or because an API currently returns results. Verify the active license and official documentation for the target version.

## 10. Building the Compatibility Matrix

The compatibility matrix is the most important output of the inventory phase. Every dependency or feature must have an explicit status and action.

Recommended statuses:

- **SUPPORTED:** the target version is officially documented as supported and required tests pass.
- **SUPPORTED_WITH_LIMITS:** works, but with limitations, configuration changes, or conditions that must be documented.
- **DEPRECATED:** still works, but emits warnings; replacement needs to be planned.
- **REMOVED:** no longer present in the target version; must be replaced or removed before upgrading.
- **INCOMPATIBLE:** cannot be used with the target version.
- **UNKNOWN:** insufficient documentation or evidence to conclude.
- **NOT_USED:** verified that no workload uses it.

Example matrix:

| Component | Current | Target Requirement | Status | Action |
|---|---|---|---|---|
| Spring Boot service A | Current version | Boot/Data release compatible with target | UNKNOWN | Check BOM and integration tests |
| Java REST High Level Client | Legacy client | Java API Client | DEPRECATED | Plan API migration |
| TransportClient | Legacy client | REST-based client | REMOVED/INCOMPATIBLE depending on target | Rewrite transport |
| Elasticsearch plugin X | Old plugin | Build matching ES target | UNKNOWN | Check vendor releases |
| Kibana | Current version | Same release version as ES target | UNKNOWN | Plan synchronized upgrade |
| Kibana custom plugin Y | Old plugin | Build matching Kibana target | UNKNOWN | Build and smoke test |
| Plugin-backed analyzer | Current analyzer | Supported plugin/analyzer | UNKNOWN | Analyze corpus and reindex if needed |
| Dashboards/reports | Old saved objects | Saved object migration supported | UNKNOWN | Export, import, and regression test |
| Search API | Legacy request | API still supported | UNKNOWN | Deprecation scan and contract test |
| Snapshot repository | Current repository | Compatible plugin/credentials | UNKNOWN | Snapshot and restore drill |

Do not mark `SUPPORTED` solely because documentation states a client can connect. Verify specific features and critical business flows.

### Risk Classification

| Level | Criteria | Decision |
|---|---|---|
| Blocker | Incompatible component, removed API, missing plugin replacement, or unable to restore data | Do not upgrade production until resolved |
| High | Potential data loss, loss of business capability, wrong results, or security error | Requires remediation and mandatory testing |
| Medium | Requires configuration change, library upgrade, or controlled behavior change | Assign owner and test before cutover |
| Low | No impact or only requires updating documentation/monitoring | Address as part of release plan |

An `UNKNOWN` item can still be high risk if it touches data, security, or core business workflows. Never downgrade `UNKNOWN` to `LOW` just because no error has been observed yet.

## 11. Component Inventory Template

Use the following template for each client, plugin, integration, or feature:

~~~text
Component ID:
Component type:
Name:
Owner/team:
Current version:
Target version:
Runtime/environment:
Connection endpoint:
Authentication/TLS:
Elasticsearch/Kibana source version:
Target version:
API or feature usage:
Index/data dependency:
Plugin/dependency:
License requirement:
Deprecation/removed notices:
Official compatibility reference:
Test evidence:
Risk level:
Compatibility status:
Required change:
Migration owner:
Target completion date:
Rollback/mitigation:
Notes:
~~~

For each conclusion, store the official documentation link and documentation version. Avoid linking generically to the latest documentation page since contents can change; prefer the documentation/release notes page for the exact target version.

## 12. Ordered Inventory Collection Workflow

Execute the inventory in the following order:

1. **Lock source and target:** confirm exact versions, distribution, upgrade path, and intermediate steps.
2. **List workloads:** applications, jobs, connectors, BI tools, automation, and Kibana users.
3. **Collect client dependencies:** packages, artifacts, runtimes, transports, and versions.
4. **Collect server/plugins:** plugins per node, index settings, templates, pipelines, and cluster settings.
5. **Collect Kibana:** version, plugins, saved objects, dashboards, alerting, Fleet, and integrations.
6. **Collect API usage:** source scans, deprecation API, logs, and job schedules.
7. **Collect feature usage:** mappings, analyzers, queries, aggregations, scripts, vectors, lifecycle, security, and snapshots.
8. **Cross-check licenses:** determine current and target tiers.
9. **Build the matrix:** compatibility status, risk, owner, and action.
10. **Verify with tests:** compile, contract tests, integration tests, dashboard tests, snapshot/restore, and performance regression.
11. **Resolve blockers:** every `REMOVED`, `INCOMPATIBLE`, or high-risk `UNKNOWN` item must have a remediation before production.
12. **Freeze inventory:** record the inventory date, source version, target version, and sign-off to serve as a baseline.

Conduct the inventory in a production-like environment using read-only accounts during collection. Some APIs require administrative privileges; if you lack permissions, record the uncollected data clearly and ask an authorized owner to provide the output. Do not grant broad cluster permissions merely for inventory convenience.

## 13. Building a Layered Test Plan

Once the matrix is ready, translate each risk item into concrete tests.

### Client Contract Tests

- Connect to the target cluster using the target client.
- Verify TLS and credentials.
- Index, get, update, delete, and bulk operations.
- Test bulk item failures and retries.
- Search, sorting, pagination, and aggregations.
- PIT/`search_after` if used by the application.
- Verify error mapping, timeouts, and retry semantics.

### Plugin Tests

- Nodes start cleanly with target plugins.
- All required nodes have matching plugin versions.
- Indices using plugin analyzers or field types open properly.
- Analyze API returns token streams matching the expected corpus.
- Ingest processors and repository plugins work.
- Plugins do not alter mappings/queries unexpectedly.

### Kibana Tests

- Target Kibana connects to target Elasticsearch.
- Saved objects migrate/import cleanly.
- Data views and field lists are accurate.
- Dashboards and visualizations render properly.
- Alerting rules, connectors, and reporting work.
- Custom plugins are installed and smoke tested.
- Fleet policies and agent integrations ingest data properly.

### Feature/Data Tests

- Queries and aggregations return accurate results.
- Analyzers/normalizers/synonyms maintain expected behavior.
- Mappings and templates create new indices properly.
- ILM/SLM, data streams, and rollover work.
- Snapshots and restores succeed.
- Security roles, realms, and API keys work.
- Vector recall, search relevance, and latency stay within thresholds.

### Performance and Operations

- Compare p50/p95/p99 latencies.
- Measure indexing throughput and bulk failure rate.
- Monitor heap, CPU, disk, and thread pools.
- Verify alerts, monitoring, and logs.
- Test backup windows, recovery time, and rollback.

## 14. Snapshots, Restore, and Rollback Readiness

The inventory must record snapshot repositories, dependent plugins, snapshot schedules, retention, and feature states requiring backup.

Before upgrading:

- Confirm the latest snapshot completed successfully.
- Verify the repository is accessible from all relevant nodes.
- Run a restore drill on a test cluster.
- Identify feature states and Kibana data to protect.
- Record the version that created the snapshot.
- Cross-check snapshot/restore compatibility rules for the target version.

Snapshots are not a downgrade tool. You cannot assume a snapshot from a newer cluster can be restored to an older cluster. If rollback is needed after writes have occurred on the new cluster, have a separate strategy such as retaining the old cluster, controlled dual-write, replay from the source of truth, or write-windowed cutover.

Indices created or upgraded by a newer version may not open on an older version. Therefore, the rollback plan must specify how writes occurring after cutover are preserved and replayed.

## 15. Signs of an Incomplete Inventory

An inventory is not ready for sign-off if any of the following apply:

- It is unknown which applications connect to the cluster.
- A client or plugin has no owner.
- Actual runtime dependency versions are unknown.
- Only one node in a multi-node cluster was checked.
- Plugins or custom analyzers are unlisted.
- It is unknown which Kibana plugins and saved objects are in use.
- Scheduled jobs or out-of-repo scripts were not checked.
- Deprecation scan results are missing.
- It is unknown which features depend on licenses.
- Snapshots and restores have not been verified.
- Blocker/high-risk `UNKNOWN` items remain without a plan.
- No test evidence exists for critical business flows.

Do not use the number of inventory rows as the sole criterion. A long list without owners, versions, evidence, and actions does not reduce upgrade risk.

## 16. Compatibility Inventory Completion Checklist

- [ ] Source version, target version, and official upgrade path locked.
- [ ] All connecting applications, jobs, connectors, and tools listed.
- [ ] Client, runtime, framework, and transport versions recorded.
- [ ] Deprecated or removed clients identified.
- [ ] Plugins collected from all Elasticsearch nodes.
- [ ] Compatible plugin builds identified for the target.
- [ ] Kibana version and custom Kibana plugins recorded.
- [ ] Saved objects, dashboards, alerts, reporting, and Fleet inventoried.
- [ ] Deprecation scan and Upgrade Assistant run.
- [ ] Mappings, templates, analyzers, normalizers, and synonyms inventoried.
- [ ] Queries, aggregations, scripts, vectors, and API usage inventoried.
- [ ] ILM/SLM, ingest pipelines, data streams, and snapshot repositories inventoried.
- [ ] Security realms, TLS, roles, API keys, and licenses checked.
- [ ] Out-of-cluster integrations inventoried.
- [ ] `SUPPORTED`/`DEPRECATED`/`REMOVED`/`UNKNOWN` matrix built.
- [ ] Every blocker/high-risk item has an owner and remediation.
- [ ] Test plans exist for clients, plugins, Kibana, and features.
- [ ] Snapshot/restore and rollback have been rehearsed.
- [ ] Inventory includes update date, target version, and documentation evidence.

A compatibility inventory uncovers risks before touching the cluster. Cross-check every client, plugin, Kibana extension, API, and feature against the target version; clearly classify what is supported, deprecated, removed, and lacking evidence. Only when every item has an owner, action, test evidence, and data/rollback plan can the operations team decide to upgrade with a known blast radius.
