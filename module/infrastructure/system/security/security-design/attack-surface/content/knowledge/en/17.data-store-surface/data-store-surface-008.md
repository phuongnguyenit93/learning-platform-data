# Search engine

A search engine is a system for indexing and querying data, commonly used for full-text search, filtering, analytics, suggestions, and large-scale aggregation. Platforms such as Elasticsearch, OpenSearch, Apache Solr, and cloud-managed search services ingest data from applications, databases, message queues, log pipelines, or crawlers; then normalize, analyze, and store it in indexes to serve queries.

In managing the data-store attack surface, a search engine is a data copy that may hold sensitive information and expose multiple access paths. Risks extend beyond REST APIs or transport ports: they include cluster membership, dashboards, ingest pipelines, connectors, plugins, scripts, snapshot repositories, replicas, cross-cluster links, the cloud control plane, and search result rendering in applications. Even a non-public index can be accessed via workloads with network reachability or over-privileged credentials; an account permitted only to search can still extract large volumes of data if queries, pagination, and exports are unbounded.

The goal is to inventory clusters, nodes, endpoints, indexes, aliases, data streams, consumers, ingest sources, identities, network paths, plugins, snapshots, and replicas. Protect both the control plane and data plane, restrict permissions per index/action, isolate tenants, control indexed data, limit resource-intensive queries, manage backups/replication, and monitor changes. The inventory must link search resources to applications, source data, owners, classifications, endpoints, engines/versions, security policies, and verification evidence.

## 1. What is a search engine?

A search engine stores an indexed representation of data for efficient searching and analysis. Data is typically organized into indexes, shards, replicas, or collections depending on the product. Upon receiving documents, the engine may apply mappings, analyzers, tokenizers, ingest processors, and pipelines before persisting to storage.

Common use cases:

- Searching products, articles, profiles, or documents.
- Searching logs, events, traces, and observability data.
- Searching internal content or enterprise documents.
- Behavioral analytics, aggregations, and dashboards.
- Suggestions, autocomplete, ranking, and semantic/vector search.
- Indexing data from databases, object storage, crawlers, or message streams.

Search engines are rarely the authoritative data source. However, indexes can contain full or partial copies from source systems, including personal data, financial records, internal content, accidentally indexed tokens, or operational-only fields. Apply classification and access controls matching the sensitivity of the indexed data, not merely the label of a single source system.

## 2. Where do search engines sit in the data-store attack surface?

Search engines connect multiple system layers:

| Component | Role | Risks to Evaluate |
|---|---|---|
| REST/API endpoint | Receives queries, indexing, updates, and admin calls | Public exposure, auth bypass, excessive queries |
| Transport/cluster endpoint | Node-to-node communication | Unauthorized node access, cluster compromise |
| Cluster manager/master | Manages cluster state and shard allocation | Privileged control, quorum/configuration failure |
| Data node | Stores shards and executes queries/indexing | Data exposure, disk/resource exhaustion |
| Ingest node/pipeline | Normalizes and transforms documents | Processor abuse, data poisoning, external fetches |
| Coordinating node | Receives queries and fans out to shards | Query abuse, resource exhaustion |
| Dashboard/admin UI | Administration, data exploration, and visualizations | Privileged sessions, tenant leakage |
| Connector/ingestion agent | Ingests data from sources into indexes | Credential exposure, overcollection |
| Plugin/extension | Extends querying, analysis, or integrations | In-process code execution, supply-chain risk |
| Snapshot repository | Stores backups and snapshots | Public/share exposure, restore tampering |
| Replica/cross-cluster link | Replicates or queries remote clusters | Data duplication, trust expansion |
| Search application | Displays results to end users | Authorization gaps, stored XSS, data leakage |

A search flow may traverse browsers, API gateways, search services, coordinating nodes, data nodes, and object storage; an ingestion flow may traverse databases or Kafka, connectors, and ingest pipelines into indexes. Inventory both directions: data entering the search engine and results leaving it.

## 3. Control plane and data plane

Search engines typically separate administrative operations from data querying:

- **Control plane:** creating/deleting clusters, swapping nodes, updating cluster settings, index templates, mappings, roles, plugins, snapshot repositories, certificates, and replication.
- **Data plane:** search, get, index, update, delete, bulk ingest, aggregations, scroll, export, and document-level operations.

A principal needing only to query an index does not need permission to create roles, install plugins, alter cluster settings, or snapshot the entire cluster. Conversely, cluster admin rights can alter security controls and access far more data than standard application privileges.

```mermaid
flowchart TD
    O[Operator / CI-CD Identity] --> C[Cloud or Search Control Plane]
    C --> G[Cluster Configuration / Roles / Plugins]
    A[Application Workload Identity] --> API[Search API Endpoint]
    API --> Q[Coordinating Node]
    Q --> D1[Data Node / Shards]
    Q --> D2[Data Node / Replicas]
    I[Source Systems / Connectors] --> P[Ingest Pipeline]
    P --> D1
    D1 --> S[Snapshot Repository]
    C --> L[Audit / Monitoring]
    API --> L
```

Never grant cluster-admin or cloud-admin rights to workloads that only need search. Separate infrastructure administration, security administration, index management, ingestion, and querying by duty.

## 4. Cluster architecture and node roles

A search cluster may comprise nodes with distinct roles. Some deployments combine roles on the same nodes; larger deployments often separate nodes to isolate resources and operational privileges.

| Node Role | Function | Risks to Evaluate |
|---|---|---|
| Cluster manager/master eligible | Maintains cluster state, elects leaders, and manages topology | High admin privilege, quorum, and node discovery |
| Data node | Stores shards and runs query/index operations | Sensitive data, disk/CPU/memory pressure |
| Ingest node | Executes document processing pipelines | Complex processors, parsing, and external access |
| Coordinating node | Coordinates queries and results across shards | Query fan-out and resource exhaustion |
| ML/transform node | Runs inference, transforms, or specialized tasks | Models/artifacts, plugins, and resource usage |
| Dedicated dashboard node/service | Serves admin UI and visualizations | Sessions, saved objects, and user privileges |

Review:

- Which nodes hold cluster manager/master-eligible roles?
- Are administrative and data nodes separated as warranted by scale and threat model?
- Which nodes are permitted to accept client traffic?
- Is transport communication restricted strictly to member nodes?
- Are node roles granted minimally by need?
- Are there legacy, orphan, or unowned nodes?
- Do role or membership changes require auditing and approval?

Never allow Internet clients to connect directly to cluster transport interfaces. Clients must traverse protected endpoints/APIs; transport ports must open only to member nodes and authorized administrative mechanisms.

## 5. Endpoints, protocols, and network exposure

Search engines generally expose HTTP(S) endpoints for clients and separate transport endpoints for inter-cluster communication. Default ports vary by product, configuration, and managed service; inventory actual ports rather than relying on defaults.

Points to check:

- Is the REST endpoint public, and is public access justified?
- Are transport ports restricted solely to cluster members and administrative sources?
- Do dashboard/admin endpoints sit on dedicated management networks?
- Are test, metrics, profiling, or debug endpoints open?
- Do IPv4 and IPv6 share the same network policy?
- Do security groups, firewalls, network ACLs, and Kubernetes NetworkPolicies restrict access accurately?
- Are direct paths open from untrusted workloads or user networks?
- Do DNS, private endpoints, peering, VPNs, or transit gateways expand trust boundaries?
- Is egress from search nodes restricted by need?

Prefer private connectivity for internal traffic. If a public endpoint is needed, place it behind an approved gateway/WAF or access control layer, enforce authentication/TLS, and restrict sources. Never treat an obscure endpoint URL as a security measure.

## 6. TLS and communication protection

Search engines can use TLS across multiple paths: client-to-REST endpoints, node-to-node transport, dashboard-to-backend, connectors-to-clusters, snapshot repositories, and cross-cluster links.

Review:

- TLS enforced for client APIs and transport channels per baseline.
- Certificates match hostnames/node identities and rotate on schedule.
- Clients verify certificates/hostnames; verification is never disabled as a temporary workaround.
- Node-to-node communication authenticates peers per product model.
- Dashboards and connectors use HTTPS to backends.
- Cross-cluster connections verify remote certificates and identities.
- Private keys reside in secret/certificate managers with restricted permissions.
- TLS policies disallow weak protocols/ciphers outside approved exceptions.
- Certificate expirations and handshake failures trigger alerts.

Transport encryption does not replace authentication or authorization. A valid TLS connection from an over-privileged workload can still read data outside its need.

## 7. Authentication and identities

Search engines may support native user/password auth, certificates, SSO/SAML/OIDC, LDAP, cloud IAM, or security plugins. Choose methods appropriate for humans and workloads; avoid sharing one administrative account across components.

Principles:

- Use SSO/federation and MFA for administrators where supported.
- Issue distinct service identities for each application, connector, and automation.
- Prefer short-lived credentials or IAM-based authentication where feasible.
- Separate human admins from runtime search identities.
- Disable or replace default credentials before opening endpoints.
- Never allow anonymous access for private data.
- Maintain revocation workflows for users, tokens, certificates, and API keys.
- Monitor login failures, unusual sources, and credential usage.
- Never embed passwords or API keys in browser JavaScript, images, or repositories.

If using a reverse proxy for authentication, ensure backends cannot be reached directly in a way that bypasses proxy identity. Backends must trust identity headers solely from verified proxies and strip client-supplied identity headers.

## 8. Authorization and role-based access control

Authentication answers who is connecting; authorization decides which actions a principal may perform on clusters, indexes, documents, or dashboards. Search engines typically provide cluster-level, index-level, document-level, field-level, and saved-object permissions.

Role design:

- Query roles hold read/search access only on required indexes.
- Ingest roles write only to designated indexes/data streams.
- Index managers manage templates/aliases/lifecycles within assigned scope.
- Snapshot operators hold only required permissions on repositories and snapshots.
- Security admins manage users, roles, and policies separately from query operators.
- Cluster admin is reserved for a minimal, controlled group of operators.
- Dashboard users do not receive default access to all indexes.
- Separate read, index, update, delete, bulk, reindex, and admin permissions.

Avoid broad grants such as `all` or wildcard indexes for workloads simply to bypass permission errors. Identify exact APIs/actions required and scope by resource.

## 9. Index-level, document-level, and field-level security

Many products support limiting access by index, document, or field. These controls are critical when a cluster serves multiple applications or tenants.

Layers:

- **Index-level access:** principals can access only specific indexes.
- **Document-level security (DLS):** restricts documents via engine-supported conditions or policies.
- **Field-level security (FLS):** hides sensitive fields from specific roles.
- **Application authorization:** applications verify users are permitted to view specific documents.

Considerations:

- DLS/FLS may depend on edition, plugins, or licensing; verify exact version capabilities.
- Never rely on UI-side filters as security boundaries.
- Never trust client-supplied tenant IDs or index names without verification.
- Alias filters and routing aid query separation but do not replace security policies.
- Reindex, scroll, PIT, export, aggregations, and auxiliary APIs must also be governed.
- Treat role mappings and group memberships as security-sensitive changes.
- Test negative cases to ensure users cannot access other tenants/indexes.

If suitable DLS/FLS is unavailable, consider per-tenant clusters/indexes or enforce authorization in a controlled intermediary service. Choose the model based on isolation requirements and operational feasibility.

## 10. Indexes, aliases, data streams, and naming

Indexes are primary units of storage and access. Aliases and data streams offer stable logical names or group multiple backing indexes. Misconfiguration can route queries to unintended indexes or widen access.

Review:

- Do index naming conventions reflect application, environment, data class, and tenant?
- Do aliases point to intended indexes and filters?
- Are write indexes for aliases configured accurately?
- Are backing indexes of data streams protected under the same policies?
- Are wildcard index patterns in roles broader than needed?
- Are there legacy, test, hidden, or orphan indexes lacking owner confirmation?
- Can index templates auto-apply overly permissive mappings/settings?
- Is index-creation permission granted to clients unnecessarily?

Index names are not authorization mechanisms. If an application lets clients select indexes or aliases, the backend must validate against an allowlist and principal permissions before querying.

## 11. Multi-tenancy and tenant isolation

One search cluster can serve multiple tenants via dedicated indexes, document-level policies, field-level policies, or tenant-aware application services. Each model carries cost, performance, and isolation trade-offs.

Review:

- Are tenants isolated at the cluster, index, document, or application layer?
- Is tenant ID derived from verified identity or submitted by the client?
- Do query builders always inject tenant scope, and can raw queries bypass it?
- Can principals with index management rights modify alias filters?
- Do bulk APIs, scroll, PIT, aggregations, and exports preserve tenant scope?
- Do cache keys include necessary tenant/identity context?
- Can dashboard saved objects, alerts, and visualizations reference another tenant's data?
- Do backup/restore and cross-cluster replication preserve tenant boundaries?

Never rely on a UI filter or client-controlled `tenant_id` field as the sole defense. Enforce authorization in the service or engine using principals/policies that clients cannot arbitrarily alter.

## 12. Data ingestion and data sources

Search indexes are populated from many sources: databases, event streams, logs, object storage, crawlers, partner APIs, or file imports. Each connector has distinct credentials, read privileges, and transforms.

Inventory:

- Source systems, owners, and data classifications.
- Connectors/agents, versions, and service identities.
- Credential scopes and secret storage locations.
- Ingested fields and excluded fields.
- Transforms, enrichments, and pipeline processors.
- Retries, dead-letter queues, and temporary storage.
- Network egress and destinations.
- Target indexes/data streams and write permissions.
- Retention, deletion, and change-synchronization mechanisms.

Apply data minimization: index only fields required for search functionality. Exclude tokens, passwords, session IDs, private keys, or unnecessary data from documents. If a value is needed strictly for filtering or correlation, consider tokenization, appropriate hashing, or storing references instead of raw values.

## 13. Ingest pipelines and data poisoning

Ingest pipelines can parse, enrich, rename, redact, geolocate, extract attachments, or run processors/scripts. Unauthorized pipeline changes can corrupt data, skip masking, inject unintended fields, or exfiltrate data externally.

Review:

- Who can create/modify pipelines and processors?
- Do pipelines use custom scripts or plugins?
- Do they call URLs, external services, or enrichment endpoints?
- Are schemas and data types validated?
- Are document sizes, nesting depths, field counts, and processing times capped?
- Is incoming data authenticated at source and protected against duplicates/replay where needed?
- Does redaction/masking execute before data is persisted or logged?
- Do pipeline failures route sensitive data into dead-letter storage?

Controls:

- Review pipelines as code and version them.
- Allow only required processors; restrict scripts and external network access.
- Use field allowlists and schema validation.
- Redact sensitive data prior to indexing.
- Scope write privileges by index/data stream.
- Monitor pipeline updates, failures, and field-ratio shifts.

Never treat internal message queues or databases as inherently trusted. Internal sources may be compromised or carry user-controlled inputs.

## 14. Mappings, analyzers, and dynamic fields

Mappings define how fields are stored, analyzed, and queried. Analyzers/tokenizers process text; dynamic mapping can automatically generate fields when new documents arrive.

Risks:

- Dynamic field explosion bloating mappings, memory, and cluster state.
- Mapping conflicts causing ingest failures or inconsistent query behavior.
- Wrong field types exposing or mishandling data unexpectedly.
- Custom analyzers or plugins introducing vulnerabilities or heavy resource consumption.
- Deeply nested objects and document structures causing resource exhaustion.
- Unnecessary fields getting indexed, expanding searchable and extractable surface.

Mitigations:

- Use explicit mappings for critical data.
- Consider disabling or restricting dynamic mapping on sensitive indexes.
- Use allowlisted dynamic templates.
- Cap field counts, nesting depths, document sizes, and analyzer complexity.
- Review mapping/template changes and test in staging.
- Avoid indexing secret or internal-only fields unnecessarily.
- Monitor mapping growth and rejected documents.

## 15. Query DSL, query injection, and input handling

Search APIs typically accept JSON queries or query strings. If applications concatenate inputs into query DSL, query strings, scripts, or expressions, user data can alter query structure.

Principles:

- Use structured query builders and serialize JSON with standard libraries.
- Never concatenate strings directly into query DSL, Lucene query strings, or scripts.
- Use allowlists for field names, sort fields, indexes, analyzers, and aggregations.
- Validate data types, lengths, filter counts, and operators.
- Never let clients pick arbitrary cluster endpoints or indexes.
- Separate approved query templates from parameterized values.
- Restrict engine principal rights so queries touch only authorized resources.
- Never return raw engine errors or stack traces to clients.

Query DSL expresses complex structures. Parameterization goes beyond escaping characters; construct queries from permitted components and verify permissions before hitting the engine.

## 16. Query complexity and resource exhaustion

Search engines can exhaust CPU, memory, disk I/O, and network when handling multi-shard queries, large aggregations, wildcards, regexes, fuzzy searches, deep pagination, or scripts.

Risks:

- Unbounded-time queries or fan-out across too many indexes.
- Wildcard/prefix/regexp queries on high-cardinality fields.
- Aggregations producing very high bucket counts.
- Deep pagination or long-lived scroll/PIT contexts.
- Costly fuzzy queries or vector searches.
- Script queries and runtime fields executing repeatedly.
- Oversized bulk requests or concurrent queries exceeding capacity.
- One tenant executing costly queries that degrade other tenants.

Controls:

- Set timeouts, request/body size limits, and concurrency caps.
- Limit index counts, shards, buckets, result windows, and aggregation depths.
- Use `search_after` or PIT appropriately instead of deep offset pagination.
- Restrict unnecessary regex/wildcard and fuzzy queries.
- Constrain script contexts and disable unused features.
- Use circuit breakers, queue limits, and rate limits at gateways/services.
- Enforce quotas per user, API key, tenant, and workload.
- Monitor slow queries, rejected requests, queue depths, and heap pressure.

Do not rely solely on edge rate limits. Search services and engines also need protection against internal workloads or valid yet abused credentials.

## 17. Scripts, runtime fields, and stored scripts

Some search engines support scripts for scoring, updates, aggregations, ingestion, or runtime fields. Scripts add flexibility while widening the execution surface.

Review:

- Which script languages and execution contexts are enabled?
- Who can create or edit stored scripts?
- Are inline scripts permitted, and in which contexts?
- Which objects, parameters, or powerful APIs can scripts access?
- Are timeouts, caching, and resource limits enforced?
- Are scripts reviewed, versioned, and tested?
- Can runtime fields impose heavy query costs?

Prefer declarative queries and built-in processors when they meet requirements. When scripts are required, allow only supported languages/contexts, pass inputs as parameters, limit permissions and resources, and manage scripts as code. Never allow clients to supply arbitrary scripts merely because the engine provides a sandbox; sandboxes do not replace policies and patching.

## 18. Plugins, extensions, and supply-chain risks

Plugins can add analyzers, authentication, repositories, ingest processors, languages, or integrations. Because plugins typically run inside the search engine process or hold platform-equivalent privileges, risks can surpass standalone applications.

Controls:

- Maintain an allowlist of approved plugins/extensions.
- Verify publisher source, signatures, checksums, and engine version compatibility.
- Track CVEs, releases, maintainers, and support lifecycles.
- Never install unverified plugins in production.
- Separate plugin installation rights from query/index rights.
- Review capabilities: filesystem, network, class loading, scripting, or credential access.
- Test plugins in staging using synthetic data.
- Audit plugin installs, upgrades, and removals.
- Maintain verified node image rollbacks or rebuilds.

Plugins can alter parser, authentication, or data pipeline behavior. Include plugins in software inventories and threat models as high-privilege dependencies.

## 19. Search dashboards and saved objects

Dashboards such as Kibana or OpenSearch Dashboards provide interfaces for querying, visualization, alerting, index management, and administration. UI permissions can differ from API permissions; inspect both.

Review:

- Is the dashboard publicly exposed or restricted to management networks?
- Are SSO/MFA and session policies enforced?
- Do role mappings restrict indexes, tenants, and saved objects?
- Can users create queries, scripts, connectors, or exports?
- Do saved searches, visualizations, alerts, and data views contain sensitive info?
- Do dashboard plugins hold broad data access or API privileges?
- Can dashboards reach backends directly outside proxies?
- Are session cookies properly set with `Secure`, `HttpOnly`, and `SameSite`?
- Do audits record logins, role changes, and admin actions?

Saved objects can share queries or settings across users/teams. Never treat saved objects as benign; they can expose index names, fields, tenants, or business logic.

## 20. Search results and browser rendering

Search engines frequently store text, HTML fragments, metadata, and user- or externally generated content. When apps render titles, excerpts, highlights, or snippets, data enters the browser DOM.

Risks:

- Stored XSS if HTML content is rendered raw.
- DOM XSS when highlights or snippets are injected into HTML.
- Malicious links or URLs in search results.
- Hidden field leakage when APIs return more fields than the UI displays.
- Search suggestions/autocomplete leaking another tenant's data.
- Shared result caches across users/tenants.

Mitigations:

- Contextually encode output.
- Render plain text unless HTML is strictly required.
- When HTML highlighting is needed, use dedicated escaping/sanitizers and allow only app-generated markup.
- Validate URL schemes/hosts before rendering links.
- Return only required fields via response shaping; pair with engine-level FLS/DLS or service authorization.
- Never treat hiding fields in the frontend as data protection.
- Include tenant/identity in cache keys or avoid caching private data publicly.

## 21. Snapshot repositories and backups

Snapshots can hold full or partial indexes, mappings, settings, and data. Repositories may reside in object storage, shared filesystems, or backup services. A mis-shared snapshot can expose data even when the cluster itself is well secured.

Review:

- Where are repositories configured, and who can register/modify them?
- Are buckets/containers private and encrypted?
- Are repository credentials stored in secret stores with restricted access?
- Are snapshots copied cross-account/cross-region?
- Who can create, read, delete, or restore snapshots?
- Are snapshot retention, immutability, and deletion protection appropriate?
- Can restores overwrite live indexes or mappings?
- Do snapshots retain indexes/tenants past retention or deletion requests?
- Do restore tests verify access policies, aliases, roles, and mappings?

Separate snapshot operators from query users. Protect repositories against public access and unauthorized deletion; test restores in isolated clusters/environments before restoring production.

## 22. Replication and cross-cluster search

Replication and cross-cluster search extend trust paths across clusters. Data may be copied or queried across remote connections, cross-cluster replication, follower indexes, or data pipelines.

Review:

- Which remote clusters are trusted, and who owns them?
- How are certificates, trust settings, and credentials managed?
- Are remote search privileges restricted to specific indexes?
- Does replication copy all fields or only required subsets?
- Are cross-region/cross-account transfers occurring?
- When revoking a tenant or deleting data, how are replicas and follower indexes handled?
- Can destination clusters connect back into source clusters?
- Can failover or remote aliases point to unauthorized endpoints?

Never use a cluster-wide admin credential for remote access when only reading specific indexes is needed. Verify trust direction and privileges at both ends.

## 23. Cloud-managed search services

Cloud providers offer managed Elasticsearch/OpenSearch-compatible or proprietary search services. Providers manage parts of the infrastructure, yet customers remain responsible for domain/collection policies, endpoint exposure, IAM, encryption, data access, snapshots, and application configuration.

Areas to review:

- Does the service use a public endpoint or a private endpoint?
- Do resource/IAM policies restrict principals, actions, and sources?
- Is fine-grained access control enabled and mapped accurately?
- Are security groups, VPC endpoints, and subnets scoped properly?
- Do encryption at rest, KMS keys, and TLS policies meet baseline?
- How are snapshots/backups managed, and who can restore?
- Are audit logs, slow logs, and application logs enabled?
- Do service-linked roles hold excessive permissions?
- On what schedule and terms does the provider run upgrades/maintenance?
- Are auxiliary endpoints exposed for dashboards, metrics, or management?

Never assume managed services enable all security features automatically. Verify exact product, region, engine version, and service tier; record provider-controlled limits in the inventory and risk register.

## 24. Secrets, API keys, and credential management

Search engines may use API keys, basic auth, client certificates, cloud IAM, or connector credentials. Secrets can leak via config files, environments, dashboard saved objects, pipeline logs, or snapshot repository settings.

Principles:

- Store secrets in secret managers or approved credential stores.
- Issue distinct credentials per workload, connector, and environment.
- Scope privileges by index/action; avoid cluster-admin API keys for applications.
- Use short-lived credentials or certificates where feasible.
- Coordinate rotation and revocation with connection pools/agents.
- Never place API keys in browser bundles, query URLs, or logs.
- Never commit credentials to repositories or container images.
- Scan configs, IaC, pipeline logs, and artifacts per policy.
- Monitor credentials used from anomalous sources or times.

When frontends need search, prefer routing through a backend-for-frontend or authorizing API service rather than issuing direct cluster credentials to browsers. If architecture demands direct client access, use constrained, narrowly scoped, short-lived tokens under tested policies.

## 25. Index lifecycle, retention, and deletion

Indexes can outlive source data or business needs. Search engines commonly support lifecycle policies to rollover, shrink, migrate, freeze, or delete indexes; naming and features vary by product.

Review:

- Does every index/data stream have an owner and retention period?
- Are lifecycle policies attached to the right index templates?
- Is expired data deleted from primaries, replicas, and snapshots per policy?
- Are there legacy or orphan indexes holding sensitive data?
- Do individual data-deletion workflows cover search index copies?
- Does rollover preserve proper mappings and security policies on new indexes?
- Do warm/cold/archive tiers maintain matching permissions and encryption?
- Does snapshot retention exceed source data retention?

Deleting documents from a primary does not immediately remove them from snapshots, replicas, or backups. Define deletion/retention requirements across all copies and execute product-specific purge workflows.

## 26. Logging, auditing, and monitoring

Search engines generate critical security events across APIs, clusters, dashboards, ingestion, and storage. Logging must support investigation without storing sensitive queries/bodies.

Events to monitor:

- Authentication successes/failures, principals, and sources.
- Role, API key, certificate, and security policy changes.
- Index creation/deletion and mapping/template/alias changes.
- Bulk indexing, reindexing, delete-by-query, and large exports.
- Snapshot create/copy/share/delete/restore.
- Plugin install/upgrade and script policy changes.
- Node join/leave, cluster settings, and remote cluster changes.
- Dashboard logins, saved object shares, and admin actions.
- Cross-cluster search/replication changes.
- Slow queries, rejected requests, circuit breakers, and resource pressure.

Never log `Authorization` headers, API keys, cookies, sensitive query bodies, or full document sources without an approved need. Redact URLs/query parameters, restrict log access, and set proper retention.

Metrics and alerts:

- Request rates, latencies, errors, and rejected requests per principal/route.
- Query latency, slow queries, queue depths, and aggregation pressure.
- Heap, CPU, disk, shard counts, and mapping growth.
- Authentication failures and unusual sources.
- Index/alias/role/template changes.
- Snapshot/restore activity and repository access.
- Node membership and cluster health.
- Bulk ingest spikes and field count anomalies.
- Public endpoint/policy drift.

Correlate cloud provider audit events with engine audit logs and application logs for full traceability.

## 27. IaC, configuration drift, and policy enforcement

Clusters, roles, endpoints, index templates, snapshot repositories, and managed service policies can be provisioned via IaC or automation APIs. Manual edits cause drift and unreviewed privilege expansion.

Measures:

- Manage networking, endpoints, TLS, IAM, roles, index templates, and snapshot policies via IaC where appropriate.
- Review production changes and require owner, justification, impact, and rollback.
- Use policy-as-code to block public endpoints, anonymous access, weak TLS, and broad wildcards.
- Protect IaC state, pipeline credentials, and repositories.
- Detect drift between desired state and runtime.
- Restrict console mutations and record emergency changes.
- Version plugins, pipelines, mappings, analyzers, and dashboard configs.
- Automatically tag owner, application, environment, and data classification.
- Audit for orphan clusters, indexes, snapshots, and endpoints.

IaC does not replace verifying effective runtime permissions and the data plane. A role may look right in code while group mappings or runtime policies still grant broader access than intended.

## 28. Designing a search engine inventory

The inventory should capture clusters, endpoints, node roles, indexes, consumers, and data copies. One cluster can serve multiple applications and data classes; link records instead of storing a single resource name.

| Field Group | Suggested Fields | Purpose |
|---|---|---|
| Identification | Cluster ID, provider resource ID, environment | Identify asset |
| Ownership | Business owner, platform owner, data owner | Assign accountability |
| Engine | Product, version, edition, plugins | Manage dependencies |
| Network | Public/private, endpoint, port, VPC/VNet, source allowlist | Assess exposure |
| Topology | Node roles, shards/replicas, zones | Understand cluster boundaries |
| Data | Indexes/data streams, classification, sources, retention | Manage data |
| Consumers | Applications, dashboards, connectors, BI, user groups | Map access paths |
| Identity | Users, roles, API keys, IAM mappings, certificates | Manage privileges |
| Authorization | Index/DLS/FLS policies, tenant model, aliases | Verify isolation |
| Ingestion | Sources, pipelines, processors, credential references | Control data ingress |
| Query | API exposure, query limits, scripts, exports | Control data egress |
| Protection | TLS, encryption, snapshots, replication | Protect data and copies |
| Operations | Auditing, monitoring, patching, lifecycle | Track operations |
| Evidence | Config source, test date, `observed_at`, review date | Traceability and freshness |

Example record:

```yaml
search_cluster_id: customer-search-prod
application: customer-portal
engine:
  product: managed-search-service
  version: supported-version
  plugins:
    - approved-analysis-plugin
network:
  exposure: private
  endpoint: private-search-endpoint
  client_access: approved-application-subnets
  transport_access: cluster-members-only
identity:
  application_role: customer-search-reader
  ingest_role: customer-search-writer
  admin_access: federated_mfa
authorization:
  index_scope: customer-search-*
  tenant_isolation: enforced_by_service_policy
  field_restrictions: enabled_for_sensitive_fields
data:
  classification: confidential
  source: customer-profile-service
  retention: approved-policy
protection:
  tls_client: required
  tls_node_transport: required
  encryption_at_rest: enabled
  snapshot_repository: private-encrypted-repository
audit:
  authentication: enabled
  privilege_changes: enabled
  index_admin_actions: enabled
owner: search-platform
lifecycle_status: active
```

Values are illustrative only. Never store API keys, passwords, private keys, or document sources in the inventory; reference secret managers, IAM, and logging systems.

## 29. Scoped search engine testing

Testing must specify clusters, endpoints, indexes, principals, network sources, and allowed operations. Use synthetic data or approved fixtures; never export real customer data out of scope.

The plan should document:

- Cluster/resource ID, engine/version, and environment.
- In-scope endpoints, ports, network sources, and protocols.
- Indexes, aliases, data streams, and tenants authorized for testing.
- Test users/API keys/roles and their assigned permissions.
- Permitted APIs/actions: read, query, index test documents, read-only admin, or config review.
- Limits on query rate, concurrency, timeout, result size, and export.
- Related plugins, ingest pipelines, snapshot repositories, and remote clusters.
- Stop conditions, contacts, and rollback plan.
- Log references, config snapshots, and test-data cleanup steps.

Safe verification steps:

1. Reconcile cluster inventory with runtime configs, IaC, and cloud policies.
2. Verify REST endpoint, transport endpoint, dashboard, and metrics exposure.
3. Test TLS, certificate validation, and authentication using test principals.
4. Confirm roles access only granted indexes/actions; run negative tests on out-of-scope indexes.
5. Verify tenant boundaries via approved queries, aggregations, scroll/PIT, and exports.
6. Confirm connector/ingest identities write only to required indexes.
7. Review mappings, pipelines, scripts, plugins, and query limits.
8. Verify snapshot repositories are private, encrypted, and restrict restore rights.
9. Check cross-cluster trust and replication scope if present.
10. Correlate audit logs with logins, queries, and admin changes.
11. Test browser result rendering using safe fixtures and verify output encoding.
12. Retest after remediation and update the inventory.

Never run heavy-load queries, cluster-wide wildcards, arbitrary scripts, unverified plugins, bulk deletes, or production-overwriting restores during routine tests. Use staging, synthetic datasets, and explicit limits for query performance or failover tests.

## 30. Responding when a search engine shows signs of compromise

When public exposure, leaked credentials, anomalous queries, or unauthorized index changes are detected, coordinate across cloud control plane, engine, connectors, dashboards, and data sources.

Response workflow:

1. Identify affected clusters, endpoints, engines/versions, owners, and indexes/data streams.
2. Preserve audit logs, cloud events, network flows, connector logs, and config snapshots.
3. Determine principals, sources, timestamps, APIs/actions, queries, and potentially accessed data.
4. Restrict endpoints/networks or revoke suspected principals/tokens per incident plan.
5. Inspect role mappings, API keys, plugins, scripts, pipelines, remote clusters, and snapshot repositories.
6. Assess whether indexes were modified, deleted, poisoned, or exported; check source systems and copies.
7. Rotate related credentials/certificates/keys; never change just one user password if other API keys remain valid.
8. If needed, restore indexes from verified snapshots into a clean environment.
9. Verify authorization, TLS, networking, and ingestion pipelines before restoring service.
10. Update the inventory, alerts, role policies, retention, and operational lessons learned.

Never delete clusters or snapshots immediately upon detecting anomalies if needed for investigation. Preserve evidence and execute containment under the incident response plan; production-impacting actions must be coordinated with owners.

## 31. Risk prioritization and management metrics

Prioritize based on index sensitivity, endpoint reachability, principal privileges, number of data copies, and query/ingestion controls.

| Factor | Assessment Question |
|---|---|
| Data sensitivity | What data does the index hold, and which sensitive fields exist? |
| Exposure | Are REST, transport, dashboard, or metrics public? |
| Identity | Are there anonymous/default/shared accounts or over-privileged API keys? |
| Authorization | Do roles contain wildcard indexes/actions or lack tenant boundaries? |
| Ingestion | Can connectors/pipelines write bad data or excessive volume? |
| Query | Are queries, scripts, aggregations, and exports bounded? |
| Extensions | Are plugins controlled by source, version, and privileges? |
| Copies | Do snapshots, replicas, remote clusters, and exports share equivalent protection? |
| Lifecycle | Do retention and deletion apply across all copies? |
| Confidence | Have runtime roles, network paths, and tenant isolation been verified? |

High-priority scenarios typically include:

- Public REST or transport endpoints without appropriate controls.
- Anonymous access or default/shared admin credentials.
- Application roles holding wildcard or cluster-admin rights.
- Indexes containing sensitive data without reliable DLS/FLS or tenant enforcement.
- Public snapshot repositories or overly broad repository credentials.
- Unverified plugins/scripts/pipelines or ones with broad execution privileges.
- Unbounded queries capable of exhausting heap, CPU, or thread pools.
- Public dashboards or users able to access saved objects/datasets across tenants.
- Cross-cluster links with excessive trust and credentials.

Trackable metrics:

| Metric | Meaning |
|---|---|
| Percentage of clusters/indexes with owners and classifications | Measures inventory coverage |
| Percentage of endpoints strictly private or under approved policy | Measures network exposure |
| Percentage of workloads using least-privilege roles | Measures privilege hygiene |
| Count of indexes/roles with out-of-baseline wildcards | Detects over-privileged access |
| Percentage of sensitive indexes with tenant/field policies | Measures data isolation |
| Count of unapproved plugins/pipelines/scripts | Tracks extension risk |
| Percentage of snapshot repositories private and encrypted | Measures backup protection |
| Audit coverage rate for auth/admin/index actions | Measures traceability |
| Count of slow/rejected queries and resource circuit-breaker trips | Tracks query abuse and capacity |
| Percentage of indexes complying with retention/deletion policies | Measures lifecycle governance |
| Time to remediate critical findings | Measures remediation effectiveness |

Define scope, denominators, data sources, and cadence for every metric. Never judge security solely by private endpoint status; evaluate identities, index policies, query paths, and all data copies.

## 32. Practical example: multi-tenant search cluster

A commerce platform uses a search cluster for products and order histories. Data syncs from databases via connectors; internal dashboards use the same cluster for analytics. A review found the application used a wildcard-read API key, the query builder accepted index names from clients, the snapshot repository lived in shared object storage, and the support dashboard allowed viewing across multiple tenants.

| Observation | Risk | Remediation |
|---|---|---|
| API key reads wildcard indexes | An app bug could read data beyond need | Separate roles by index and action |
| Client sends index name | Can query another tenant's index | Map tenant from identity and allowlist indexes |
| Shared snapshot repository | Data copies exposed to cross-access | Private bucket, dedicated role, encryption, and auditing |
| Broad support dashboard scope | Cross-tenant data leakage | Apply role/DLS policies and review saved objects |
| Connector indexes unnecessary fields | Increases sensitive data in search | Data minimization and field redaction |

The team created dedicated identities for the search API, connectors, and dashboards; scoped API roles by index/action; derived tenants from verified sessions; secured the snapshot repository; and verified DLS/FLS per supported features. The query builder switched to structured queries and allowlists. Staging tests confirmed Tenant A principals cannot read Tenant B indexes/documents, connectors cannot write to unintended indexes, and support dashboards see only granted datasets. The inventory was updated with sources, consumers, roles, snapshots, and owners.

This example illustrates that a search engine is a data copy with many consumers. Securing endpoints without constraining indexes, queries, dashboards, and snapshots leaves unintended data access paths open.

## 33. Common mistakes

- **Treating search indexes as secondary data:** overlooks that indexes often replicate full sensitive datasets from source systems.
- **Protecting only REST endpoints:** misses transport, dashboards, snapshots, connectors, and the control plane.
- **Opening transport ports to the entire VPC:** lets unrelated workloads access cluster membership.
- **Sharing one API key across all applications:** prevents scoping and attributing access.
- **Using wildcard indexes/actions:** expands read, write, or admin scope beyond need.
- **Relying on alias filters or UI filters for authorization:** other APIs can bypass those filters.
- **Trusting client-supplied tenant IDs:** creates cross-tenant access vulnerabilities.
- **Indexing all fields for convenience:** expands sensitive data exposure and protection costs.
- **Allowing arbitrary scripts/plugins:** introduces code execution risk inside cluster processes.
- **Leaving query complexity unbounded:** invites resource exhaustion.
- **Neglecting snapshot repositories:** turns backups into data leakage paths.
- **Failing to control dashboard saved objects:** queries and visualizations can leak across scopes.
- **Ignoring XSS in search results:** indexed data becomes active content in browsers.
- **Not applying retention to replicas/snapshots:** deleted source data persists in copies.
- **Assuming managed services enable every control:** skips customer-owned policies, IAM, endpoints, and auditing.

## 34. Search engine management checklist

- [ ] Inventoried clusters, node roles, endpoints, ports, indexes, aliases, data streams, and owners.
- [ ] Classified indexed data and identified all sources/consumers.
- [ ] Restricted REST endpoints, dashboards, and metrics via network policies.
- [ ] Transport limited strictly to member nodes and approved administrative paths.
- [ ] TLS enforced for clients, node transport, connectors, and cross-cluster links.
- [ ] Authentication enabled; no anonymous/default/shared credentials outside approved exceptions.
- [ ] Separate identities for human admins, applications, ingestion, snapshots, and auditors.
- [ ] Roles hold only necessary cluster/index/action privileges.
- [ ] DLS/FLS or tenant isolation tested; UI filters never serve as the sole boundary.
- [ ] Clients cannot select indexes/aliases/cluster endpoints outside allowlists.
- [ ] Ingestion connectors use dedicated credentials, field minimization, and pipeline validation.
- [ ] Mappings, analyzers, dynamic fields, and document sizes are bounded.
- [ ] Query builders use safe structures; query complexity, scripts, and exports are limited.
- [ ] Plugins, extensions, scripts, and ingest processors have approved sources/versions/owners.
- [ ] Dashboards enforce SSO/MFA, role mappings, and saved object access controls.
- [ ] Search results are contextually encoded/sanitized prior to browser rendering.
- [ ] Snapshot repositories are private, encrypted, under retention, and restore-tested.
- [ ] Replica/cross-cluster trusts restrict indexes, identities, and connection directions.
- [ ] Index lifecycles, deletions, and retention apply across primaries, replicas, and snapshots per policy.
- [ ] Audits cover auth, roles, indexes, plugins, pipelines, snapshots, and control-plane changes.
- [ ] IaC, policy-as-code, drift detection, and approvals cover critical configurations.
- [ ] Testing uses defined scope, synthetic data, query limits, and stop conditions.
- [ ] Incident response covers credentials, indexes, connectors, snapshots, and cross-cluster copies.
- [ ] Inventory includes evidence, review dates, exceptions, and lifecycle status.

Search engines are data stores exposing multiple surfaces across endpoints, cluster transport, identities, indexes, ingestion, queries, dashboards, plugins, and data copies. When organizations thoroughly inventory data flows, scope permissions per index/action, isolate tenants, govern queries and plugins, protect snapshots/replicas, and monitor changes, the search engine attack surface is managed end to end from source data to displayed results.
