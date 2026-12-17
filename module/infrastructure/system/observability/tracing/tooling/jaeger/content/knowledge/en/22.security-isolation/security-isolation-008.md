# Isolating Multi-Team Data via Tenancy Configuration and Backend Capabilities

When multiple teams or customers share a Jaeger platform, tagging traces with a tenant label only identifies the data; it does not create a security boundary. Data isolation must be designed end to end—from applications sending OTLP, through the gateway and Jaeger Query, down to the storage backend. Every request must be authenticated, the tenant must be determined from a trusted identity, data must be written and read within permitted scopes, and direct access paths must be restricted.

Jaeger v2 is built on the OpenTelemetry Collector, using YAML to configure receivers, processors, exporters, connectors, and Jaeger extensions. Jaeger Query reads traces from storage declared under `jaeger_storage`. Some releases include a tenancy mechanism at the query layer to require a tenant header and restrict accepted tenants against a list. However, a tenant header is not a credential, an allowlist does not replace authentication, and sending a header does not automatically ensure the backend returns only that tenant's data. Achieving true isolation requires combining backend capabilities with appropriate routing architecture, access permissions, and deployment topology.

## 1. Tenancy and Isolation Levels

Tenancy is how a single system serves multiple user groups or customers on a shared platform while controlling the data and resources each group may use. In a tracing system, a tenant may represent a customer, business unit, product team, or environment with distinct authorization requirements.

Three concepts must be distinguished:

- **Tenant identification:** knowing which group a trace or request belongs to. This can use a tenant ID, header, Resource attribute, or metadata stamped by a gateway.
- **Data partitioning:** writing and querying data within tenant scope, such as separate indices, aliases, keyspaces, databases, or storage endpoints.
- **Access authorization:** verifying whether the caller has permission to read/write the requested tenant.

A `tenant.id` field on a span is merely metadata. If all users can query the entire storage, they can ignore this field and read another team's data. Likewise, an `x-tenant: team-a` header is simply a client-supplied value; unless the gateway authenticates and binds that value to the caller's identity, the client can change it to `team-b`.

### 1.1. Isolation Levels

| Level | Model | Primary Boundary | When Appropriate |
| --- | --- | --- | --- |
| Metadata-only | Attach tenant ID to Resource/span attributes | No security boundary if backend does not filter | Internal analysis; not for data requiring authorization |
| Query filtering | Query layer or interceptor filters by tenant | API/query service | When every query path goes through a verified filtering layer |
| Backend logical isolation | Indices, aliases, keyspaces, databases, or backend permissions separated by tenant | Storage backend | Multiple tenants sharing a backend cluster yet needing access limits |
| Separate Jaeger deployment | Each tenant or trust group has dedicated ingest/query and storage | Network, workloads, credentials, and storage | Tenants with strong isolation requirements or independent lifecycles |

Choose the isolation level based on data sensitivity, compliance requirements, tenant count, trace volume, operational cost, and inter-team trust. Never call a design "multi-tenant secure" merely because traces carry a tenant tag or the API accepts a tenant header.

## 2. Boundaries to Protect Along the Trace Path

A trace crosses multiple boundaries. Protecting only the Jaeger UI while leaving the OTLP receiver or storage directly reachable allows tenants to write data into unauthorized scopes or access data via another path.

~~~mermaid
flowchart LR
    A[Tenant application] -->|OTLP| G[Identity-authenticating gateway]
    G -->|Trusted tenant context| I[Jaeger v2 ingest]
    I -->|Write to right scope| S[(Storage backend)]
    U[Tenant user] -->|SSO / identity| P[Identity-aware proxy]
    P -->|Authorized tenant| Q[Jaeger Query]
    Q -->|Scoped query| S
    S --> Q
    Q --> UI[Jaeger UI / API]
~~~

Critical boundaries:

1. **Application → OTLP receiver:** authenticate workloads or clients; restrict endpoints, protocols, TLS, and send permissions.
2. **Gateway → Jaeger ingest:** derive the tenant from verified credentials or identity; never trust client-set tenant headers.
3. **Jaeger ingest → storage:** write credentials carry only needed permissions; data must be routed to the proper partition.
4. **User → Jaeger Query/UI:** authenticate users and map identity to authorized tenants.
5. **Jaeger Query → storage:** restrict read permissions and ensure queries cannot cross tenant scope.
6. **Admin and debug paths:** restrict access permissions, as these endpoints can expose configuration or trace data.

Every path capable of reading traces must fall within the control model. Never let users bypass the proxy by directly hitting Pod IPs, NodePorts, Query gRPC, or storage endpoints.

## 3. Configuring Tenancy in Jaeger Query

Some Jaeger v2 versions provide a `multi_tenancy` configuration under `jaeger_query`. This mechanism can require requests to carry a tenant header—typically `x-tenant` by default—and validate the tenant against an allowlist if configured. Check the exact schema and scope of applicability for your deployed release; do not copy configuration from Jaeger v1 docs or development branches onto images of a different version.

Conceptual example:

~~~yaml
extensions:
  jaeger_query:
    multi_tenancy:
      enabled: true
      header: x-tenant
      tenants:
        - team-a
        - team-b

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

The snippet above illustrates the tenant gate structure; verify field names, list types, and supported route scopes in the configuration of the actual Jaeger v2 release before deploying. Do not treat this example as proof that every endpoint or storage backend automatically filters data by tenant.

Understand these limitations clearly:

- A tenant header declares which tenant the request is asking for; it does not prove the caller has permission for that tenant.
- An allowlist restricts accepted values. If the list is empty or unconfigured, some implementations may accept any non-empty value; verify exact release behavior.
- The header only takes effect on endpoints where the component integrates the tenancy guard. Never assume all APIs, UI routes, gRPC services, MCP endpoints, or storage calls behave identically.
- A tenant header does not automatically route OTLP ingest into the corresponding index/keyspace.
- If Query reads a backend containing all tenants' data without corresponding filters or backend permissions, the header does not turn the backend into a partitioned store.

Therefore, use `multi_tenancy` as an additional request-checking layer when supported by the release, combined with an authenticating proxy and data-plane isolation in the backend. Never rely on it as the sole mechanism protecting multi-team data.

## 4. Authenticating and Establishing Tenant Context at the Gateway

A gateway or identity-aware proxy is the right place to authenticate callers and map identities to tenants. You can use an OIDC-enabled ingress, service mesh, API gateway, or internal proxy matching organizational infrastructure.

Recommended processing flow:

1. Client sends credentials such as mTLS identity, OAuth access token, or managed session.
2. Gateway verifies credentials with the identity provider.
3. Gateway resolves user/workload permissions and determines authorized tenants.
4. Gateway strips any tenant header sent earlier by the client.
5. Gateway sets a trusted tenant header based on the authorization outcome.
6. Gateway forwards requests only to authorized Jaeger endpoints and backend routes.
7. Query/storage layers continue enforcing tenant scope; do not rely solely on the gateway if any other access path exists.

Conceptual example:

~~~text
Client request:
  Authorization: Bearer <access-token>
  x-tenant: team-b

Gateway:
  1. Verify access token -> subject=alice
  2. Resolve memberships -> [team-a]
  3. Remove client-supplied x-tenant
  4. Set trusted x-tenant: team-a
  5. Forward to Jaeger Query
~~~

In this example, the client attempts to request `team-b`, but the gateway permits only `team-a`, so the request is forwarded with the gateway-verified tenant context. If a user belongs to multiple tenants, tenant selection in the UI must be validated by the gateway against membership before setting the header.

Never rely on a plaintext header as identity if clients can access the Query port directly. If Query trusts proxy-injected headers, restrict the network so only the proxy can connect; the proxy must strip incoming headers of the same name and overwrite them with verified values. If these conditions cannot be guaranteed, use signed tokens or mTLS identities verified server-side.

## 5. Passing Tenant Context into the Ingest Path

Data isolation is not solely about Query. The OTLP receiver is also a write path. If every tenant sends traces into the same pipeline and the exporter writes all of them into one partition, a UI filter creates no isolation against direct queries or other APIs.

Three common implementation approaches:

### 5.1. Dedicated Ingest Endpoint per Tenant

Create a separate endpoint or gateway route for each tenant. The gateway authenticates the workload identity and sends data to a Jaeger ingest deployment or pipeline bound to that tenant's storage.

~~~mermaid
flowchart TB
    A[Workload team-a] --> GA[OTLP gateway A]
    B[Workload team-b] --> GB[OTLP gateway B]
    GA --> JA[Jaeger ingest A]
    GB --> JB[Jaeger ingest B]
    JA --> SA[(Storage A)]
    JB --> SB[(Storage B)]
~~~

Pros: straightforward routing and isolated storage credentials. Cons: the number of endpoints, pipelines, or deployments scales with tenant count; requires automating configuration, rollouts, and monitoring.

### 5.2. Gateway Classification and Routing

A Collector gateway can authenticate workloads, derive the tenant from a trusted identity, and route traces to the corresponding exporter/backend if components and pipelines support it. Verify that the routing component actually exists in the distribution, how trace context preservation behaves, and how invalid tenants are handled.

Never use an application-sent span attribute as the sole basis for routing data. If a client can set `tenant.id=team-b`, it can write data into another partition. The tenant must be resolved at the trust boundary before the gateway attaches metadata or selects a pipeline.

### 5.3. Shared Jaeger Ingest with Custom Storage Routing

You can build a custom component or remote storage service to route by tenant. This reduces the number of Jaeger deployments while increasing code, schema, and testing complexity. Ensure tenant context passes securely from receiver to storage writer and cannot be altered by span payloads.

Jaeger v2 supports the Remote Storage API for integrating external backends. A remote storage service can perform tenant-aware routing, yet authorization and partitioning logic remain that service's responsibility. Pursue this route only after clearly defining the tenant contract, identity propagation, backend permissions, and operations for the custom service.

## 6. Isolation at the Storage Backend

The backend is where trace data is persisted long-term. Isolation capabilities depend on the storage type, security configuration, how Jaeger accesses it, and how tenants are routed into the backend.

| Backend | Partitioning Options to Consider | Points to Verify |
| --- | --- | --- |
| Elasticsearch | Per-tenant indices or aliases; role/index privileges; document-level security if license and config support it | Whether Jaeger exporter/query actually selects the right index per tenant; whether aliases and templates stay synchronized |
| OpenSearch | Separate indices, role-based index permissions, and document-level security per plugin/config | Security plugin, tenant context, read/write permissions, and query filters |
| Cassandra | Dedicated keyspaces or clusters; per-keyspace roles and permissions | Jaeger schema, replication, TTL, create/read/write permissions, and keyspace config |
| ClickHouse | Separate databases/tables and per-user/role access permissions | Jaeger release support status; backend may be experimental |
| Memory/Badger | Separate instances or volumes | Memory is ephemeral; Badger is tied to process/disk and not natively suited for multiple replicas |
| Remote Storage | Custom service partitioning by tenant | AuthN/AuthZ, tenant propagation, routing, backups, and isolation testing |

Not all backends support the same authorization mechanisms. Check backend versions, security plugins, Jaeger storage drivers, and how indices/schemas are created in the running release.

### 6.1. Elasticsearch and OpenSearch

You can use separate indices or aliases per tenant, for example:

~~~text
traces-team-a-*
traces-team-b-*
~~~

Create roles granting read/write permissions only to indices belonging to the corresponding tenant. If the backend supports document-level security, you can filter on a tenant field, but you must verify features, licensing, performance, and how Jaeger Query constructs queries.

The critical point is that the Jaeger storage exporter and query extension must genuinely operate within the right scope. If Jaeger is configured with a single shared index prefix and one credential holding permissions over all indices, adding `tenant.id` to spans does not restrict users from reading data. Index naming conventions are only data organization; backend permissions are part of the security boundary.

### 6.2. Cassandra

Separate keyspaces can provide clearer data boundaries when each tenant has its own schema and credentials. However, verify that Jaeger storage config can target the corresponding keyspace and the query service uses the right keyspace. Check replication strategy, TTL, migrations, and CQL permissions. If multiple tenants share one Jaeger process, a tested mechanism to select keyspaces per tenant is required; a static keyspace config does not switch dynamically per request header.

### 6.3. ClickHouse and Extensible Backends

If using ClickHouse, confirm the Jaeger release support level because some versions may mark this backend as experimental. Separate databases/tables and per-user permissions can aid partitioning, yet query paths, schemas, migrations, and scalability must be verified.

The Remote Storage API allows implementing a backend over gRPC. It is an extension point for custom tenant routing, not an automatic partitioning feature built into Jaeger. The remote storage service must verify the tenant, authenticate callers, and return only data belonging to authorized partitions.

## 7. Reference Deployment Models

### 7.1. Dedicated Jaeger Deployment per Tenant

Each tenant has its own receiver, query service, storage credentials, and backend. You can use the same Jaeger v2 image deployed with distinct ConfigMaps/Secrets and namespaces.

~~~mermaid
flowchart TB
    subgraph TenantA[Namespace team-a]
      IA[Jaeger ingest A]
      QA[Jaeger query A]
      SA[(Storage A)]
      IA --> SA
      QA --> SA
    end
    subgraph TenantB[Namespace team-b]
      IB[Jaeger ingest B]
      QB[Jaeger query B]
      SB[(Storage B)]
      IB --> SB
      QB --> SB
    end
    GA[Identity-aware gateway] --> IA
    GB[Identity-aware gateway] --> IB
    UA[Users team-a] --> QA
    UB[Users team-b] --> QB
~~~

Pros:

- Clear boundaries for network, ServiceAccounts, Secrets, and storage credentials.
- Independent retention, sampling, quotas, and upgrade schedules can be applied.
- An incident in one tenant does not necessarily impact another tenant's Query directly.

Cons:

- Higher resource consumption and more workloads to operate.
- Requires automating namespaces, storage, backups, certificates, and upgrades.
- Must avoid sharing administrative credentials or storage endpoints across tenants.

This model suits strict isolation requirements or customers with independent operational lifecycles.

### 7.2. Separate Ingest and Query, Shared Partitioned Storage

A Jaeger cluster can separate collector and query roles. The storage backend uses separate indices/keyspaces/databases per tenant; gateways and custom routing ensure each request writes/reads within the right scope.

This model saves resources, but security boundaries are more complex. You must prove that both ingest and query apply identical tenant mappings and that no query path uses credentials broader than needed.

### 7.3. Shared Backend with UI-Only Filtering

This is the weakest model. Simply adding a tenant variable to dashboards or hiding traces in the UI lets users call APIs directly or access storage if credentials are available. Never use UI filters as a security boundary.

## 8. Sample Configuration and Required Constraints

A Jaeger Query configuration can enable the tenancy gate and point to a defined storage backend. Conceptual example:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      team_a:
        elasticsearch:
          # Endpoint and index/alias managed separately for team-a
          server_urls:
            - https://es-team-a.example.internal:9200
      team_b:
        elasticsearch:
          # Endpoint and index/alias managed separately for team-b
          server_urls:
            - https://es-team-b.example.internal:9200

  jaeger_query:
    storage:
      traces: team_a
    multi_tenancy:
      enabled: true
      header: x-tenant
      tenants: [team-a]

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

This configuration illustrates a Query instance bound to backend `team_a` and accepting only the `team-a` tenant header if the release supports the corresponding tenancy fields. It is not an example of a single Query instance dynamically switching between `team_a` and `team_b`. Serving both requires implemented and verified routing/selection logic, or running a separate Query instance per tenant. Never add `team_b` to the allowlist while Query still reads `team_a`'s backend and assume two-way isolation exists.

In real deployments, also include:

- Authenticators or proxies verifying users/workloads.
- TLS/mTLS for connections crossing trust boundaries.
- Least-privilege storage credentials.
- NetworkPolicies preventing direct Query/storage access outside permitted paths.
- Separate retention, backups, indices/keyspaces, and quotas as needed.
- Cross-tenant testing across UI, REST API, gRPC, and reachable auxiliary endpoints.

## 9. Independent Read and Write Permissions

A sound tenancy design does not share a single administrative credential across all components.

| Component | Recommended Least Privilege |
| --- | --- |
| Tenant OTLP gateway | Send data to assigned ingest route; no query permissions |
| Jaeger ingest | Write to the tenant's partition; no need to read other tenants |
| Jaeger Query | Read authorized partitions; no storage admin permissions |
| Backup job | Read or snapshot within approved scope; not for querying |
| Tenant user | Call only gateway-authorized Query routes/endpoints |
| Platform operator | Role-based admin permissions; actions audited at platform layer |

If the backend cannot separate read/write permissions by index or keyspace, consider separate credentials or clusters. Never grant admin privileges to Jaeger merely to simplify deployment. Storage credentials must be supplied via Secrets/secret managers and never appear in spans, logs, or public manifests.

## 10. Testing Tenant Isolation

Tests must prove tenant A cannot read or write tenant B's data, even when intentionally altering headers or calling endpoints directly.

### 10.1. Test Dataset

Create two tenants with non-sensitive identifying markers on traces:

- Tenant A sends traces with attribute `test.case=tenant-a`.
- Tenant B sends traces with attribute `test.case=tenant-b`.
- Each trace has a distinct Trace ID and service name following tenant conventions.
- Never use production data or personal information.

### 10.2. Test Matrix

| Test Case | Expected Result |
| --- | --- |
| Workload A sends trace via endpoint A | Trace is written to storage partition A |
| Workload B sends trace via endpoint B | Trace is written to storage partition B |
| User A queries trace A | Succeeds |
| User A queries B's Trace ID | Does not return B's data |
| User A changes header to tenant B | Gateway rejects or overwrites back to tenant A |
| Request missing tenant header when tenancy gate is enabled | Rejected per release behavior |
| Request with tenant outside allowlist | Rejected per configuration |
| Client calls Query Pod/NodePort directly | Blocked by network policy or equivalent auth requirement |
| Ingest credential A attempts to write to partition B | Backend denies |
| Query credential A attempts to read partition B | Backend denies or query layer returns empty per design |
| User A calls alternative APIs instead of UI | Tenant scope remains enforced |
| Backup/restore of tenant A | Does not leak or mix tenant B data |

Test trace-by-ID lookup APIs, search by service/operation, gRPC if enabled, MCP endpoints if deployed, and direct storage paths. Testing only the UI is insufficient.

### 10.3. Negative Testing and Permission Change Testing

Run these scenarios:

1. Send a client-forged tenant header.
2. Send a request without a tenant header.
3. Send a non-existent tenant.
4. Use a valid token for tenant A while requesting tenant B.
5. Attempt to query trace B using a known Trace ID.
6. Attempt to use A's storage credentials against index/keyspace B.
7. Revoke a user's membership and retry with the old session.
8. Attempt direct access paths to Pods or backends.

Record results as statuses, audit events, and evidence that no out-of-scope spans were returned. Whenever proxies, query interceptors, or backend policies change, rerun the entire matrix.

## 11. Monitoring and Operating Multi-Tenant Environments

Data isolation must also be operated continuously. Per-tenant monitoring helps detect tenants sending excessive spans, storage nearing capacity, or anomalous query behavior.

Signals to monitor:

- Spans received and successfully written per tenant.
- Export failures, queue pressure, retries, and rejected spans.
- Storage usage, index/keyspace growth, and retention.
- Query latency, query counts, and authorization errors per tenant.
- Sampling rates, dropped traces, and ingest-to-query latency.
- Changes to memberships, policies, credentials, and tenant configuration.
- Denied access attempts or cross-tenant query attempts.

Do not attach Trace IDs, Span IDs, or user IDs as metric labels due to high cardinality. Tenant ID can be a dimension if tenant count is bounded and cardinality has been evaluated; if there are very many tenants, use logs/audits or a dedicated billing system for granular analysis.

Retention and quotas can vary by tenant, yet they must be enforced in a backend or pipeline capable of applying distinct policies. A Resource attribute value does not automatically enforce independent quotas or TTLs.

## 12. Common Design Mistakes

| Mistake | Why It Is Insecure | Fix |
| --- | --- | --- |
| Only adding `tenant.id` to spans | Metadata is not access control | Route and filter at trusted gateway/query/storage |
| Trusting client-sent `x-tenant` | Clients can spoof another tenant | Authenticate identity, strip incoming header, and overwrite at proxy |
| Treating a tenant allowlist as authentication | Allowlist only checks tenant names | Combine with SSO/OIDC, mTLS, or authenticators |
| One Query credential reading all indices | A query filter bug can expose all data | Backend role/index permissions or dedicated deployments |
| Using UI filters as a boundary | REST/gRPC APIs can bypass the UI | Enforce controls on every query path |
| Allowing direct Pod/storage access | Bypasses gateway and tenant mapping | NetworkPolicy, private Services, mTLS, and RBAC |
| Isolating ingest only | Query can still read other tenants' data | Protect both write path and read path |
| Sharing memory/Badger backend across replicas | Hard to scale and may lack access boundaries | Distributed backend with auth or dedicated storage |
| Sharing admin credentials | One compromised workload impacts all tenants | Separate credentials, least privilege, and rotation |
| Not testing auxiliary APIs | Missed access paths may remain | Test UI, REST, gRPC, MCP, and storage |

## 13. Design and Implementation Workflow

1. **Classify data and tenants:** identify groups, sensitive data, retention, compliance requirements, and isolation level.
2. **Select model:** metadata-only for non-sensitive analytics; backend partitioning or separate deployments when security boundaries are needed.
3. **Verify Jaeger release capabilities:** inspect `multi_tenancy` config, protected endpoints, and query-layer limitations.
4. **Select backend:** confirm index/keyspace/database isolation, read/write permissions, schemas, retention, and migrations.
5. **Design identity mapping:** authenticate workloads/users and map identities to tenants.
6. **Protect ingest:** route OTLP through trusted gateways; never let clients choose partitions directly.
7. **Protect query:** place proxies/authenticators in front of UI/APIs, enforcing tenant scope on every endpoint.
8. **Restrict storage access:** per-tenant or per-role credentials, private networking, and TLS.
9. **Negative testing:** test cross-tenant access via UI, API, gRPC, and backend.
10. **Canary rollout:** start with one test tenant, observing errors and performance.
11. **Controlled scaling:** automate tenant onboarding, key rotation, quotas, backups, and retention.
12. **Periodic review:** audit policy drift, excess permissions, decommissioned tenants, and new access paths.

## 14. Isolation Assessment Checklist

- [ ] Tenant is derived from verified identity, never trusting client-supplied span attributes or headers directly.
- [ ] Gateway strips and overwrites incoming tenant headers based on verified memberships.
- [ ] Scope of the Jaeger release's `multi_tenancy` has been verified; request gates are not confused with backend row-level isolation.
- [ ] Query UI, REST, gRPC, and auxiliary endpoints are protected consistently.
- [ ] OTLP ingest accepts traffic only from authorized workloads/gateways.
- [ ] Storage backend has appropriate per-tenant partitioning or read/write policies.
- [ ] Jaeger Query and exporters point to the right backends/partitions.
- [ ] No direct access path bypasses proxies or policies.
- [ ] Credentials are separated by role/tenant and have rotation procedures.
- [ ] TLS/mTLS, RBAC, and NetworkPolicies are enabled along trust boundaries.
- [ ] Retention, backups, quotas, and auditing are clearly defined.
- [ ] Test matrix proves tenant A cannot read/write tenant B's data.
- [ ] Changes to backends, query interceptors, proxies, or Jaeger versions trigger re-running isolation tests.

## 15. References

- [Jaeger v2 Security — Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/) — connections across SDK, Collector, storage, Query, and TLS/authentication mechanisms; review the release's tenant header scope carefully.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — YAML configuration, `jaeger_storage`, `jaeger_query`, and storage exporters.
- [Jaeger v2 Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/) — supported backends and the Remote Storage API.
- [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/) — collector, query, ingester roles, and deployment topologies.
- [Jaeger Security Threat Model](https://github.com/jaegertracing/jaeger/blob/main/docs/security/threat-model.md) — trust boundaries and limitations of protection mechanisms in v2 binaries; cross-check source revision against the deployed release.
- Official security documentation of the deployed Elasticsearch, OpenSearch, or Cassandra version — verify index/row/keyspace permissions, TLS, authentication, and document-level security features.

Multi-team isolation in Jaeger v2 must be treated as a property of the whole system, not a label attached to traces. Only when tenant identity is authenticated, ingest and query paths are restricted, the backend enforces data partitioning, and cross-tenant testing passes does the platform have a sound basis to serve multiple groups safely on shared infrastructure.
