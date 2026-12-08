# Reading Release Notes, Breaking Changes, and Deprecations

Before every Elasticsearch upgrade, you need to determine what changes in the target version, which behaviors could cause the application or cluster to stop working, and which features currently in use will be removed in the future. Release notes describe changes per version; breaking changes describe changes that may require action from operators or applications; deprecations warn that a feature still works but already has a replacement or removal roadmap.

Reading these three sources of information systematically helps plan the upgrade, build focused regression tests, and avoid discovering issues for the first time in production.

## Objectives

After this lesson, you will be able to:

- Locate the right release notes and migration documentation for the planned upgrade path.
- Distinguish between a feature, bug fix, breaking change, deprecation, and removal.
- Evaluate a change based on the APIs, configurations, data, queries, plugins, and clients that the system actually uses.
- Collect deprecation warnings from the cluster and applications, then convert them into verifiable migration tasks.
- Build an impact matrix and pre-upgrade checklist for Elasticsearch.

## 1. Why Read Release Notes Before Upgrading?

An Elasticsearch cluster can serve multiple components at the same time: applications that write and search data, ingest pipelines, index templates, plugins, operational tools, snapshot repositories, and clients such as Java API Client or Spring Data Elasticsearch. A small change in one component can affect the entire data flow.

For example, an API may still return HTTP 200 after an upgrade, yet a query parameter has changed its default value. The application has no connection errors, but the order of results or the number of returned documents changes. Another case is a plugin incompatible with the new node version preventing the node from starting. These situations are hard to catch if you only check whether the cluster turns green.

Release notes are the record of changes for a release. They help answer:

- What does this version add, fix, or change?
- Have any APIs, settings, data formats, or behaviors changed?
- Are there deprecation warnings that must be addressed before a larger upgrade?
- Are there compatibility requirements involving plugins, clients, Kibana, or other Elastic Stack components?

Release notes do not replace upgrade guides. When release notes indicate a change affecting migration, open the breaking changes documentation, migration guide, and documentation for the relevant component to determine the supported procedure.

## 2. Distinguishing Types of Changes

| Change Type | Meaning | How to Evaluate |
| --- | --- | --- |
| Feature | New capability added | Determine whether it helps the system or requires additional configuration |
| Enhancement | Improvement to existing capability or performance | Check impact on resources, results, and operations |
| Bug fix | Correction to an identified incorrect behavior | Check whether the system currently depends on the old behavior |
| Security fix | Vulnerability fix or security hardening | Determine priority and any new security configuration requirements |
| Breaking change | Change that may make existing APIs, configurations, data, or behavior incompatible | Identify affected components and determine mandatory actions |
| Deprecation | Feature still works but is marked as discouraged for continued use | Find usage sites, replace, and complete migration before removal |
| Removal | Feature or behavior has been removed | Confirm the system has no remaining dependencies before upgrading |

Deprecation and removal are two different states. An API marked as deprecated can still work in the current version, though it may emit warnings and be removed in a later version. Once a feature has been removed, continuing to send requests or keep old configurations may lead to errors.

Breaking change and deprecation are not synonymous either. A change can be a breaking change immediately in the version that introduces it. A deprecation may not break the system in the current version, but it creates mandatory work for the next upgrade.

Do not infer safety solely from major, minor, or patch version numbers. Compatibility rules and the specific changes of each version are the deciding factors. Check the official release notes and upgrade path for the exact pair of source and target versions.

## 3. Scoping the Upgrade

Before reading release notes, record the source version, target version, and the components participating in the system. If you do not know the exact version the cluster is running, you can query Elasticsearch using the REST API:

```http
GET /
GET /_cat/nodes?v
GET /_cluster/health
GET /_nodes/plugins
GET /_cluster/settings?include_defaults=true&flat_settings=true
```

These requests check the cluster version, individual node versions, cluster health, installed plugins, and cluster settings along with default values. Save the output in the upgrade record for comparison after the change.

List all components that may be affected:

- Elasticsearch nodes, node roles, plugins, and custom extensions.
- Kibana, Logstash, Beats, Elastic Agent, and other connected Elastic Stack components.
- Java API Client, Spring Data Elasticsearch, or REST clients used by applications.
- Index templates, component templates, mappings, analyzers, ingest pipelines, and scripts.
- Query DSL, aggregations, bulk indexing, scroll, or point-in-time search.
- Security settings, TLS, authentication, authorization, and snapshot repositories.
- Deployment, monitoring, backup, restore tools, and administrative scripts.

Record behaviors the application depends on even when they are not reflected in configuration. For instance, a service might call an API directly over HTTP even though most other operations go through a Java library. If you only inventory dependencies in build files, direct API calls may be missed.

## 4. A Consistent Process for Reading Release Notes

### Step 1: Confirm the Upgrade Path

Cross-check the source and target versions against the official upgrade documentation. Some upgrade paths require passing through an intermediate version or completing a preparation step before moving across major versions. Do not assume you can upgrade directly just because two versions can communicate in some scenarios.

If upgrading across multiple versions, read the release notes of the versions between source and target, especially minor and major versions. A change introduced in an intermediate version can become a removal in the target version.

### Step 2: Read the Release Notes for Each Version

Focus on the following sections:

1. Breaking changes: identify changes that may require modifying applications, configurations, or data.
2. Deprecations: find features the system uses and when they may be removed.
3. Security: check changes related to TLS, authentication, authorization, and access privileges.
4. Bug fixes: check whether fixed bugs relate to querying, indexing, replication, or operations.
5. Features and enhancements: identify default changes, resource requirements, or opportunities to replace older solutions.
6. Known issues and upgrade notes: record known limitations, prerequisites, and post-upgrade actions.

Do not read only the headings. Open the details of every potentially relevant item to learn the scope of impact, the version where the change starts, trigger conditions, and replacements.

### Step 3: Cross-Check Against How the System Uses Elasticsearch

For each notable item, answer four questions:

- Does the system use this API, setting, data type, or behavior?
- Is the usage in the application, cluster configuration, index, plugin, or operational tooling?
- Does the change only emit a warning, alter results, or cause the operation to fail?
- What needs to be changed, and how will we prove the change is complete?

If you have not yet found evidence that the system uses a feature, mark its status as unverified. Do not mark it safe just because it does not appear in a single configuration file.

### Step 4: Read Related Migration Documentation

When release notes mention an API, setting, or data format change, open the migration documentation for that exact version. That documentation usually explains compatibility conditions, preparation steps, conversion actions, and known limitations. For changes belonging to a client or plugin, also read the compatibility documentation of the corresponding library or vendor.

### Step 5: Record Evidence and Actions

Each finding should include a link to the release notes or migration guide entry, affected components, risk level, owner, action, and verification test. This record becomes the upgrade checklist and the basis for pre-deployment review.

## 5. Analyzing Breaking Changes by Layer

Breaking changes can appear across multiple layers. When reading an item, categorize it to find the right place to inspect.

| Layer | What to Review | Signs of Impact |
| --- | --- | --- |
| REST API | Endpoints, HTTP methods, request parameters, response fields, error codes | Old requests are rejected or the client parses responses incorrectly |
| Configuration | Node settings, cluster settings, index settings, default values | Nodes fail to start, settings are rejected, or behavior changes |
| Mapping and data | Field types, index formats, mapping parameters, reindex requirements | Old indices do not meet requirements or data needs conversion |
| Query and aggregation | Query DSL, sort, scripts, analyzers, aggregations | Results, scoring, ordering, or query cost changes |
| Security | TLS, authentication, authorization, roles, and privileges | Connections are rejected or access permissions change |
| Plugins and integrations | Plugin APIs, plugin versions, client libraries, frameworks | Plugins fail to load or applications are incompatible |
| Operations | Rolling upgrades, snapshots, restores, node roles, and cluster coordination | Deployment or recovery procedures are no longer valid |

A breaking change does not necessarily cause application compilation to fail. A changed default on a setting can allow the system to keep running while producing different search results, increasing load, or altering security behavior. Therefore, testing must cover both correctness and operational characteristics.

### Assessing Impact Severity

Three levels can be used for initial classification:

- High: current operations will fail, data risks becoming inaccessible, security permissions change, or the cluster cannot start.
- Medium: the system still runs, but clients, configurations, queries, or procedures must change; results or performance may change.
- Low: no component uses it directly, or the change does not affect current configuration; verification evidence must still be recorded.

This classification helps prioritize work and does not replace environment-specific risk assessment. A small change in a test environment can become high risk if it affects a critical write path in production.

## 6. Tracking Deprecations Before Upgrading

Deprecations signal that an API, setting, or behavior is outdated and should be replaced. Addressing them early lets you break migration into small, independently testable changes instead of modifying many components at once when the feature is removed.

### Sources for Detecting Deprecations

**Deprecation warnings in HTTP responses**

Some APIs can return deprecation warnings in HTTP response headers. When testing requests, inspect headers rather than reading only the body and status code:

```bash
curl -i "$ES_URL/_search"
```

Look for warning headers and record the API, parameter, or behavior mentioned. A successful request can still contain warnings that require action.

**Deprecation logs**

Elasticsearch can write uses of deprecated features to deprecation logs. Inspect node logs over a period with realistic load, including batch jobs, scheduled tasks, and administrative workflows. A brief observation window can miss APIs that only run at end-of-day or end-of-month.

**Migration API and Kibana Upgrade Assistant**

On supported versions, you can use the Migration API to view deprecations detected by the cluster:

```http
GET /_migration/deprecations
```

Kibana Upgrade Assistant can also aggregate several issues that must be resolved before upgrading. Inspection scope and UI depend on the version in use; cross-check the output against release notes and actual logs.

**Searching application source code and configuration**

Runtime warnings only detect executed code paths. Search additionally for endpoints, parameters, settings, and libraries declared in source code, configuration files, deployment pipelines, and operational scripts. For Java applications, check both dependency versions and hand-crafted REST requests.

### Workflow for Resolving a Deprecation

1. Collect the warning, timestamp, originating node or service, and the related API/setting details.
2. Identify the caller using request logs, traces, source code, or job schedules.
3. Read the deprecation documentation to determine the replacement and planned removal version.
4. Update the caller or configuration; update the client if the change belongs to a library.
5. Write tests proving the new flow produces equivalent results or matches the new requirements.
6. Deploy to a test environment and monitor deprecation logs over a period covering scheduled tasks.
7. Confirm the warning is gone, or document any remaining warning along with the reason and remediation plan.

Do not disable deprecation logging just to clean up logs. Doing so hides signals needed for migration. If a warning repeats frequently, group by API and caller to fix the root cause rather than merely suppressing log lines.

### Deprecations Do Not Live Only in Elasticsearch

An application may not call a deprecated API directly and still be affected through a client library, framework, or plugin. For example, a library version might construct requests containing an outdated parameter. Therefore, check both code written by the development team and requests generated by libraries.

REST API compatibility mode, if supported by the version and client, can help maintain compatibility during a transition period. This is a migration aid for APIs; it does not automatically resolve changes in plugins, settings, index formats, data, or business behavior. Read the limitations of compatibility mode in the documentation for the specific version.

## 7. Example of Analyzing a Change

Suppose the release notes of the target version state that an older search endpoint has been deprecated and has a replacement endpoint. This is an example illustrating the workflow, not an announcement about a specific Elasticsearch endpoint.

| Item | Analysis Result |
| --- | --- |
| Change | The old endpoint continues to work but emits a deprecation warning |
| Potentially affected components | Backend services, batch jobs, operational scripts, and custom request-building clients |
| How to verify | Search for the endpoint in source code and configuration; inspect deprecation logs and HTTP response headers |
| Risk | Requests may fail after the endpoint is removed in a future version |
| Action | Switch callers to the replacement endpoint and update clients if needed |
| Testing | Compare responses, result counts, sorting, filters, aggregations, and errors across both flows |
| Completion criteria | No callers remain on the old endpoint; tests and logs confirm the new flow |

This example shows that a single line in release notes needs to be turned into an actionable, verifiable task. Merely noting that an endpoint is deprecated is not enough to prove the system is ready to upgrade.

## 8. Building an Impact Matrix for the Upgrade Plan

Maintain a unified tracking table for all relevant changes. You can use the following structure:

| Version | Change | Type | Using Component | Impact Level | Action | Test/Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Source → target | Summary of release notes item | Breaking/deprecation/security/... | Service, index, plugin, or setting | High/medium/low | Work required | Test, log, or comparison result | Open/Done/Blocked |

Each row should point to an official source and clearly state how to verify it. If it is not yet known which component uses an API, create a separate investigation task instead of leaving the item marked complete.

This table also helps distinguish three states:

- Unverified: not enough evidence yet on whether the system uses the change.
- Not affected: relevant callers and configurations have been checked, with evidence showing the change does not apply.
- Action required: impact has been identified and a concrete migration action exists.

## 9. Connecting Analysis Results to Testing

After categorizing changes, build tests targeting the affected layers:

- API and client: verify requests, responses, error handling, timeouts, and retries.
- Search: compare returned documents, sorting, scoring, filters, aggregations, and pagination.
- Indexing: verify mappings, analyzers, ingest pipelines, bulk requests, and failed document handling.
- Data: check old indices, reindex requirements, snapshots, and restore capability according to supported versions.
- Security: verify TLS, authentication, roles, privileges, and inter-service access.
- Plugins and integrations: confirm compatible versions, that nodes start cleanly, and that functionality works.
- Operations: verify the rolling upgrade or chosen upgrade procedure, cluster health, logs, and recovery capability.

For changes that may alter search results, use a representative dataset and pre-saved baseline queries. Compare results by business criteria such as selected documents, ordering, total hit count, and latency. Do not compare only HTTP status.

Before executing the real upgrade, confirm that a snapshot has completed and can be restored using a tested procedure. Check compatibility conditions for snapshot repositories, plugins, indices, and clients against the target version's documentation. Do not treat cluster downgrade as a default rollback option; plan recovery based on snapshots and supported procedures.

## 10. Common Mistakes

**Reading only the target version's release notes.** Changes can be introduced in intermediate versions and removed in later ones. Read all versions along the upgrade path.

**Assuming every minor or patch release is risk-free.** Review the actual changes and upgrade notes for the exact version. Do not decide based on version numbers alone.

**Ignoring deprecations because requests still succeed.** Warnings indicate the system depends on behavior that may disappear. Address them before moving to a version that removes the feature.

**Checking only cluster configuration.** Callers can reside in applications, libraries, batch jobs, or scripts. Combine runtime logs with source code search and dependency inventories.

**Treating a green cluster as a completely successful upgrade.** Cluster health does not prove queries return correct results, applications are compatible, permissions are accurate, or performance meets requirements.

**Upgrading plugins and clients by guesswork.** Verify compatible versions from the official documentation of each component and test in a staging environment.

## 11. Pre-Upgrade Checklist

- [ ] Source version, target version, and supported upgrade path are recorded.
- [ ] Release notes for all versions along the upgrade path have been reviewed.
- [ ] Related breaking changes, deprecations, migration guides, and known issues have been read.
- [ ] Nodes, plugins, clients, frameworks, index templates, pipelines, and operational scripts are inventoried.
- [ ] Each change has been cross-checked against source code, configuration, and actual logs.
- [ ] Remaining deprecations have been resolved or have an approved remediation plan.
- [ ] Clients and plugins have been updated according to the compatibility matrix.
- [ ] API, search, indexing, security, performance, and restore tests are prepared.
- [ ] A snapshot has been created and the restore procedure has been verified.
- [ ] Completion criteria, owners, and failure handling procedures are clearly documented.

## 12. References

Always select documentation matching the source and target versions. `current` pages can change with new releases; when planning for a specific cluster, switch to the documentation for that exact version.

- [Elasticsearch release notes](https://www.elastic.co/guide/en/elasticsearch/reference/current/es-release-notes.html)
- [Elasticsearch breaking changes](https://www.elastic.co/guide/en/elasticsearch/reference/current/breaking-changes.html)
- [Elasticsearch upgrade documentation](https://www.elastic.co/guide/en/elasticsearch/reference/current/setup-upgrade.html)
- [Elasticsearch Migration API](https://www.elastic.co/guide/en/elasticsearch/reference/current/migration-api.html)
- [Kibana Upgrade Assistant](https://www.elastic.co/guide/en/kibana/current/upgrade-assistant.html)

Reading release notes is only valuable when every relevant change is linked to a specific component, a migration action, and test evidence. Use this process for every upgrade to reduce compatibility risks and keep the Elasticsearch system operating reliably.
