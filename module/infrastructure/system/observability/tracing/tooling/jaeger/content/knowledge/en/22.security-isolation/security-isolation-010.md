# Trace Read Permissions, Trace Write Permissions, and Storage Administration Permissions

In a Jaeger v2 system, multiple groups need access to the same tracing data, yet they should not hold the same permissions. Applications and Collectors need to send spans; operations engineers need to search and read traces; storage administrators need to create indices, manage mappings, retention, snapshots, and restore data. If a single account with full privileges is shared, a misconfiguration or leaked credential could allow an application to read another service's traces, delete data, or alter storage policies.

A secure design must separate at least three permission domains: **trace writing**, **trace reading**, and **storage administration**. Jaeger ingests and queries traces; OpenSearch/Elasticsearch or another backend stores the data; Kubernetes and gateways protect networks, workload identities, and secrets. Each layer must enforce the permissions within its responsibility. Never assume enabling authentication in storage automatically protects all Jaeger APIs, or that Jaeger UI natively provides fine-grained RBAC unless the deployment includes the corresponding authorization layer.

This article covers the permission model, OTLP authentication flows, Query permissions, storage admin permissions, applying least privilege on Kubernetes, tenant and audit controls, and verification procedures to ensure users can perform only assigned operations.

## 1. Separating Three Permission Domains

The three primary permission groups serve distinct goals:

- **Trace writer:** applications, agents, or Collectors sending spans via OTLP; requires permission to send data to receivers and write to storage through pipelines.
- **Trace reader:** engineers, SREs, or incident-investigation systems searching traces and viewing spans and service dependencies; requires permission to call the Query API/UI and read corresponding data.
- **Storage administrator:** manages indices, shards, mappings, templates, lifecycle policies, snapshots, restores, cluster settings, and roles; requires backend admin permissions within assigned scope.

```mermaid
flowchart TB
    APP["Application / SDK"] -->|OTLP with writer identity| GW["Gateway / Collector"]
    GW -->|Write storage credential| STORE["OpenSearch / Elasticsearch"]
    USER["Engineer / SRE"] -->|Reader identity| AUTH["Proxy / Query API"]
    AUTH --> QUERY["Jaeger Query"]
    QUERY -->|Read-only credential| STORE
    ADMIN["Storage administrator"] -->|Separate admin account| STORE
```

Separating permissions limits blast radius if a credential leaks. If an application can only send OTLP to the Collector, it does not need the storage password. If an engineer only needs to read traces, they do not need permission to write documents or delete indices. If a storage administrator needs to change mappings, they should not use the same credential Query uses.

In some architectures, the Collector writes directly to storage. In architectures with Kafka, the Collector writes messages to Kafka and the Ingester writes to storage. In that setup, you must also separate Kafka producer, Kafka consumer, and storage writer permissions. Each credential must be used solely for its exact pipeline hop.

## 2. Authentication and Authorization Are Two Separate Things

**Authentication** answers the caller's identity: who is sending the request? For example, an OTLP request comes from the `checkout` workload, an engineer logs in via OIDC, or an admin process presents a client certificate.

**Authorization** decides what that identity can do and on which resources. For example, the `checkout` workload can send telemetry to the Collector but cannot access Query; the SRE team can search traces in the `commerce` tenant but cannot delete indices; storage administrators can manage Jaeger indices without cluster-wide admin privileges outside scope.

TLS encrypts the transport channel and authenticates the server; mTLS can also authenticate the client via certificates. However, TLS does not decide whether a user may read or write traces. Identity must be combined with policies at the gateway, Query/API, and storage.

A secure flow must clearly answer:

1. Is the caller a workload or a human?
2. How is identity verified—token, certificate, OIDC session, or another mechanism?
3. Which policy maps identity to roles?
4. Which endpoints is the role allowed to call?
5. Does the storage backend re-verify permissions or merely trust Query/Collector credentials?
6. Which logs record the action and actor?

Avoid using a single shared secret for all applications when per-workload identities can be issued. Shared credentials eliminate per-service revocation and make identifying request sources in audits difficult.

## 3. Trace Write Permissions via OTLP

Applications typically send traces over OTLP/gRPC or OTLP/HTTP to a Jaeger v2 Collector or OpenTelemetry Collector gateway. The receiver endpoint should reside on an internal network and accept traffic only from authorized workloads.

Writer permissions typically cover:

- Connecting to the right OTLP endpoint and port.
- Authenticating via token, mTLS, or gateway-supported mechanism.
- Sending the trace signal over enabled protocols.
- Operating within workload-appropriate quotas/rate limits.
- Not calling the Query API unless a read requirement exists.
- Not connecting directly to OpenSearch/Elasticsearch with application credentials.

Illustrative environment variables for an application:

```text
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-gateway.observability.svc:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_SERVICE_NAME=checkout
```

This example illustrates only the endpoint and protocol. How tokens, client certificates, or auth headers are passed depends on the SDK, exporter, and gateway. Never embed real tokens in images, source code, ConfigMaps, or logs. Use Secrets or workload identity suited to the platform.

If the Collector receiver does not natively support the desired authentication mechanism, place an authenticating gateway or proxy in front of the receiver. Open OTLP endpoints only on required network scopes. NetworkPolicy can restrict source namespaces/pods, yet network policies do not replace application-layer identity authentication.

## 4. Writers Should Not Have Query or Storage Admin Permissions

Applications only need to send telemetry. Granting direct storage permissions to applications dramatically widens the attack surface and risks breaking schemas managed by Jaeger storage plugins.

Writers should not be granted:

- Permission to call Jaeger Query or read another service's traces.
- OpenSearch/Elasticsearch credentials.
- Permission to create/delete indices or modify mappings.
- Cluster, snapshot repository, or lifecycle policy administration rights.
- Permission to read raw trace data from the backend.
- Permission to modify Collector configs or other workloads' Secrets.

In a direct-write Collector model, storage writer credentials exist only inside the Collector. In a Kafka model, the Collector needs only topic produce permission; the Ingester holds storage write credentials. This reduces the number of workloads holding backend credentials.

If a Collector runs pipelines for multiple tenants, define how tenant identity is authenticated and preserved across processors. Never trust a client-set tenant header unless the gateway verifies the caller has permission to write into that tenant. If the backend or Jaeger deployment lacks per-tenant isolation, do not advertise adding a tenant header as a complete security boundary.

## 5. Trace Read Permissions via Jaeger Query and UI

Trace readers need to search traces by service, operation, time, tags, or trace ID, then inspect spans, attributes, events, and service relationships. They do not need permissions to write documents or modify indices.

A reader model may include:

- Logging in via OIDC or organizational identity provider.
- Gateway/proxy validating sessions or access tokens.
- Authorization policies permitting teams or tenants to query.
- Query service using read-only backend credentials.
- Audits recording identity, endpoint, timestamp, and query scope per policy.

Check the actual authorization capabilities of your Jaeger v2 version and UI/API deployment. Jaeger Query provides query functionality, yet do not assume every deployment offers fine-grained RBAC by service, tenant, or trace. If core Query does not enforce the desired policy, place a reverse proxy/API gateway or appropriate authorization layer in front of Query.

Protect both the UI and APIs. Requiring login solely on the UI page is insufficient if API endpoints remain directly reachable from the user network. Audit alternative access paths, internal ports, other ingresses, and service mesh routes. Never expose the Query port publicly when access is intended to go exclusively through an authenticated gateway.

## 6. Read Permissions in OpenSearch and Elasticsearch

Query needs to read indices used by the Jaeger storage plugin. Query's backend account should hold necessary read permissions—such as search and document retrieval on Jaeger index prefixes, plus metadata operations required by the plugin. Do not grant index administration permissions when Query only performs searches.

Read permissions should typically be scoped by:

- Index patterns or aliases belonging to Jaeger.
- Tenants or data partitions if genuinely supported by the backend.
- Necessary search/get and metadata APIs.
- Disallowing index, update, delete, or cluster administration unless needed.

Specific permission names differ between OpenSearch Security and Elasticsearch security across versions. Consult the exact documentation for the running backend and test using the reader account. Never copy role or action names from the other product solely because APIs look similar.

Note that a Query service sharing one backend credential can read all data that credential is permitted to read. If end users need per-tenant or per-service authorization, policies must be enforced at Query/gateway or via corresponding separate backend roles/credentials. Hiding services in the UI or adding browser-side filters is not authorization.

## 7. Storage Write Permissions for Collector or Ingester

The storage writer is a more trusted workload than applications. It receives spans after pipeline processing and writes documents according to the Jaeger schema. This account needs permissions to create/write to Jaeger indices and perform metadata/template operations required by the storage plugin during startup or runtime.

Permission principles:

- Restrict index patterns to prefixes used by Jaeger.
- Grant only `create`/`index`/`bulk` or corresponding actions actually required by the plugin.
- Avoid `delete index` permissions if the writer process does not manage retention.
- Separate template/mapping creation rights from runtime write rights where possible.
- Never grant `cluster-admin` to application or Collector accounts.
- Test permissions at startup and during index rollover.

Some storage plugins automatically create index templates or mappings. If startup admin rights are disabled, provision templates/indices via a separate administrative procedure before running the Collector. This reduces runtime privileges, though it must be tested when new indices are created and during schema upgrades.

In a Kafka architecture, only the Ingester needs storage writer credentials. The Collector needs only topic produce permissions. If Collector and Ingester run in the same process or share Secrets, permission separation weakens; separate workloads and Secrets when security requirements demand it.

## 8. Storage Administration Permissions

Storage administrators manage data lifecycles and backend availability. Permissions may include creating index templates, changing shards/replicas, mappings, lifecycle policies, rollovers, snapshots, restores, users/roles, and cluster settings.

These are high-impact privileges. Deleting an index or altering mappings can cause trace loss or prevent Jaeger Query from reading data. Therefore:

- Use dedicated admin accounts, never runtime credentials.
- Enable MFA/SSO if supported by the platform.
- Restrict who may perform destructive operations.
- Require approval/change management for index deletion, restores, and critical cluster settings.
- Record audit logs and retain change history.
- Test policies, templates, and restores in staging.
- Take snapshots before risky changes.
- Revoke temporary privileges once work completes.

Jaeger administrators and storage administrators may be distinct roles. Jaeger admins modify Collector pipelines or Query deployments; storage admins manage clusters, indices, and snapshots. You do not need to grant Kubernetes `cluster-admin` to someone who only updates a Jaeger ConfigMap or views pod logs.

## 9. Reference Permission Matrix

| Role | OTLP ingest | Jaeger Query/UI | Storage read | Storage write | Index/cluster admin |
|---|---:|---:|---:|---:|---:|
| Instrumented application | Yes, to assigned endpoint | No by default | No | No | No |
| Collector | Receive from authorized workloads | No by default | No by default | Yes, if writing directly | No or minimal init only |
| Ingester | No need to receive from apps | No | No by default | Yes, if writing from Kafka | No |
| Engineer/SRE reader | No | Yes per policy | Read-only Query credential | No | No |
| Storage operator | No | No by default | Yes | Yes when needed | Yes within admin scope |
| Jaeger platform operator | Manage endpoints/config | Manage deployments/gateway | As needed for task | As needed for task | No by default |

This is a conceptual matrix. Actual permissions depend on architecture, storage plugins, backend security models, and authorization layers in front of Query. Never grant permissions merely because a role name sounds right; verify the exact actions called by the process.

## 10. Authorization by Tenant and Environment

If multiple teams or environments share Jaeger, define clear data boundaries. Separation can use distinct clusters, separate backends, index prefixes, tenant-aware gateways, or multi-tenancy mechanisms supported by storage/plugins.

Options offer varying isolation levels:

- **Dedicated clusters:** stronger boundary, simpler separation of rights and retention, higher cost.
- **Dedicated backend tenants/indices:** lower cost, yet relies on backend security and how Jaeger Query selects tenants.
- **Gateway-injected tenant:** viable when identities are authenticated and tenant mapping is decided server-side.
- **Filter by service/environment:** useful for search, yet secure only if server-enforced and callers cannot bypass filters.

Never trust client-supplied tenant or environment values without validation. An application must not swap tenant headers to write into another data zone. Likewise, a reader must not edit query parameters to read out-of-scope tenants.

If Query uses a single credential able to read all tenants, the gateway must check per-request permissions before forwarding. Verify every API endpoint, including trace lookup, search, service list, operation list, and dependency queries. An unprotected auxiliary endpoint can leak metadata even when trace details are filtered.

## 11. Protecting Workload Identities on Kubernetes

Kubernetes provides mechanisms to identify and constrain workload privileges:

- **ServiceAccount:** Pod identity when calling the Kubernetes API or integrated systems.
- **RBAC:** restricts ServiceAccount permissions over Kubernetes resources.
- **NetworkPolicy:** restricts which Pods can connect to OTLP, Query, and storage.
- **Secret:** distributes credentials, tokens, and certificates.
- **Pod security context:** restricts Linux privileges inside containers.
- **Workload identity:** can issue short-lived identities to cloud secret managers or auth systems if supported by the cluster.

Do not confuse Kubernetes RBAC with trace read/write permissions. A ServiceAccount allowed to read Pod metadata does not automatically gain permission to query Jaeger. Conversely, storage roles do not replace NetworkPolicy. Combine identity, authorization, and network boundaries.

Each workload should have a dedicated ServiceAccount if it needs API access or workload identity. Do not use a broad-privilege `default` ServiceAccount for all Pods. Disable token automounting if the workload does not need the Kubernetes API and the platform allows it. If the Kubernetes attributes processor needs Pod metadata, grant minimal `get`/`list`/`watch` on required resources and scope by namespace where possible.

## 12. Secrets, TLS, and Credential Rotation

Storage credentials should not reside in ConfigMaps or repository-committed files. Use encrypted-at-rest Secrets, external secret managers, or workload identities per platform capabilities.

Required practices:

1. Separate writer, reader, and administrator credentials.
2. Issue distinct credentials per environment and workload.
3. Use TLS to Collector, gateway, Query, and storage whenever traffic crosses trust boundaries.
4. Use mTLS when transport-layer workload authentication is required.
5. Verify CA, hostname, and certificate validity.
6. Rotate credentials with brief overlap to prevent downtime.
7. Revoke old credentials after confirming Pods are using new ones.
8. Never log tokens, passwords, authorization headers, or private keys.

During rotation, updating a Secret may not cause immediate process reload. If credentials are injected via environment variables, roll out Pods to pick up new values. If mounted as files, verify whether the component auto-reloads; if not, perform a controlled restart. Monitor authentication failures throughout the transition.

## 13. Protecting Query and API Paths

Jaeger UI typically calls Query APIs. Protection must cover the entire request path, not just web pages. A reverse proxy can authenticate OIDC, verify group claims, and forward to internal Query. If authorization depends on tenant or service, the proxy must enforce policy server-side.

Reference network topology:

```mermaid
flowchart TB
    DEV["Engineer / SRE"] --> IDP["Identity provider"]
    IDP --> PROXY["Authenticated gateway"]
    PROXY --> UI["Jaeger UI / Query API"]
    UI --> Q["Jaeger Query"]
    Q -->|Read-only credential| OS["Storage backend"]
    APP["Application"] -->|mTLS / token| COL["OTLP Collector"]
    COL -->|Write credential| OS
    ADMIN["Storage admin"] -->|Privileged path + audit| OS
```

The Query service should reside on an internal network; the gateway is the authorized user access path. Never expose storage endpoints directly to browsers or applications. If internal CLI access is needed, use an equivalently authenticated and audited path.

Check WebSockets, auxiliary API paths, health endpoints, and debug ports. Health endpoints may lack traces yet still expose internal state; restrict access per policy. CORS is not authorization and does not stop non-browser clients from calling APIs.

## 14. Auditing and Monitoring Access Behavior

Auditing helps answer who read, wrote, or modified data. Depending on the system, logs can originate from identity providers, gateways, Jaeger, Collectors, OpenSearch/Elasticsearch, and Kubernetes audit logs.

Record:

- Identity or workload principal.
- Applied role/group.
- Timestamp and called endpoint.
- Tenant/index scope if applicable.
- Allow/deny outcome.
- Administrative operations and modified targets.
- Request/correlation ID to tie logs across layers.

Never log full trace payloads into audit logs; traces can hold sensitive info and inflate log volumes rapidly. Record sufficient access metadata with separate audit retention and read permissions.

Alerting should cover spikes in authentication failures, requests from unauthorized workloads, cross-tenant query attempts, delete/restore operations, role changes, direct storage access, and credentials used from unusual namespaces. Correlate backend audits with Kubernetes audits to identify who modified Secrets, Deployments, NetworkPolicies, or Services.

## 15. Testing Permissions with Positive and Negative Tests

Do not test only that valid users can connect. You must also test prohibited operations.

| Test Identity | Operation | Expected Result |
|---|---|---|
| Valid writer | Send OTLP to Collector | Succeeds |
| Valid writer | Call Query API | Denied unless granted read permission |
| Valid writer | Connect directly to storage | Blocked or lacks credentials |
| Valid reader | Search traces within granted scope | Succeeds |
| Valid reader | Write documents or delete indices | Denied |
| Reader outside tenant | Query another tenant's traces | Denied at server |
| Query service | Read Jaeger indices | Succeeds |
| Query service | Create/delete indices or alter mappings | Denied |
| Storage administrator | Administer within assigned scope | Succeeds and audited |
| Unauthorized workload | Send OTLP or access Query | Blocked |

Use dedicated test accounts; never test using superuser accounts and extrapolate runtime policies. Test access via internal Services, ingresses, port-forwards, and direct endpoints alike. Negative tests must verify no data is returned, not just that the UI hides buttons.

After modifying roles, repeat tests for both API and UI. If policy is enforced only at the gateway, test calling Query from a pod bypassing the gateway to confirm NetworkPolicy truly blocks bypass paths.

## 16. Troubleshooting Authorization Errors

| Symptom | Probable Cause | How to Check |
|---|---|---|
| OTLP returns 401 | Missing or invalid token/certificate | Check issuer, audience, CA, and writer credentials |
| OTLP returns 403 | Valid identity disallowed by policy | Check role, namespace, endpoint, and quota |
| Collector receives yet storage returns 403 | Storage writer lacks index/bulk rights | Check backend role and index pattern |
| Query returns 401/403 | Wrong gateway session/token or Query credential | Distinguish gateway errors from backend errors |
| Reader sees services yet sees no traces | Policy filters trace details or Query/backend scope differs | Check endpoint authorization and tenant mapping |
| Reader can call API directly | Query port exposed or network boundary missing | Check Service type, ingress, and NetworkPolicy |
| Collector writes to any index | Writer role overly broad | Restrict index pattern and remove cluster admin |
| Secret rotation causes outage | Pod lacks new credential or backend revoked old one early | Check rollout, mounted secret, and authentication logs |
| Kubernetes attributes processor fails | ServiceAccount lacks metadata read permissions | Check RBAC get/list/watch on right resources |
| Audit cannot identify caller | Shared credential used or proxy omits principal | Issue distinct identities and log verified principals |

When resolving 403 errors, never grant administrator permissions "just to make it work." Pinpoint the exact denied action, relevant index/endpoint, and required role addition. After fixing, rerun negative tests to verify new permissions did not expand scope unexpectedly.

## 17. Pre-Production Authorization Checklist

- Separate writer, reader, and storage administrator roles.
- Applications only send OTLP to assigned endpoints; never hold storage credentials.
- Collector/Ingester holds least-privilege storage write roles.
- Query uses a read-only storage role.
- Reader authentication and authorization are enforced server-side for both UI and APIs.
- Do not assume Jaeger core natively provides fine-grained RBAC without verifying the release.
- Tenant mapping is server-verified; never trust client-set headers.
- Storage index patterns and cluster permissions are restricted.
- Storage administrators use separate accounts, MFA, and auditing where available.
- Kubernetes ServiceAccounts, RBAC, and NetworkPolicies follow least privilege.
- Secrets are encrypted, environment-separated, and rotated.
- TLS/mTLS verifies CAs and hostnames.
- Never expose storage directly to the Internet or unneeded workloads.
- Positive and negative tests exist for every role.
- Audits record principal, endpoint, outcome, and admin actions.
- Credential revocation and secret-leak incident procedures are in place.

Separating trace read permissions, trace write permissions, and storage administration permissions limits the impact of leaked credentials and operator mistakes. Applications need only send OTLP; Collectors or Ingesters hold storage write rights; Query uses read credentials; backend operators use separate administrative accounts. Jaeger, gateways, Kubernetes, and OpenSearch/Elasticsearch must work together to enforce authentication, authorization, and network boundaries. Verifying both allowed and prohibited operations, protecting both UI and APIs, and retaining full audit logs are essential steps before bringing a tracing system into production.
