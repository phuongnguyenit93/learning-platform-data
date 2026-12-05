# Verifying Compatibility Between the Client Library and the Cluster

An application can compile cleanly yet still fail when calling the Kubernetes API. The cause may lie in a mismatch among the Java client library, Spring Boot/Spring Cloud Kubernetes version, API server, enabled resources, CRDs, authentication mechanism, or cluster CA.

"Compatible" does not merely mean the client can open a TCP connection. A client is truly compatible when it can authenticate, call the right API group/version, understand responses, handle resource states, use enabled cluster features, and operate safely within the supported version skew window.

This lesson belongs to the **Kubernetes client** chapter of the **SPRING_CLOUD_KUBERNETES** module. Its goal is to build a compatibility matrix, distinguish client version from API resource version, validate the cluster before rollout, handle discovery/auth/TLS failures, and upgrade libraries or clusters layer by layer.

## 1. Versions to Track

A Spring Cloud Kubernetes system typically spans multiple version layers:

| Layer | Example Meaning | Why It Matters |
| --- | --- | --- |
| JDK | Application runtime | Libraries may require a minimum Java level |
| Spring Boot | Framework and auto-configuration | Governs baseline APIs, properties, and lifecycles |
| Spring Cloud release train | Compatible set of Spring Cloud modules | Manages discovery/config/load balancer modules |
| Spring Cloud Kubernetes | Kubernetes integration for Spring | Selects client, properties, and resource behavior |
| Java Kubernetes client | Underlying SDK or transport | Understands APIs, auth, watches, and object models |
| Kubernetes API server | Cluster control plane | Serves specific API groups, versions, and features |
| CRD/operator | Cluster extension resources | Schemas and endpoints may belong to custom extensions |
| CA/TLS/auth | Connection and authentication setup | Client may fail handshake or receive 401/403 |

You can visualize the relationships:

~~~text
JDK
  |
  v
Spring Boot <--> Spring Cloud release train
                         |
                         v
              Spring Cloud Kubernetes
                         |
                         v
                 Java Kubernetes client
                         |
                         v
           Kubernetes API server + resources
                         |
                         v
              RBAC / TLS / CRD / feature gates
~~~

A change in one layer does not automatically make the rest compatible. Upgrading Java may let the app start without fixing an API mismatch. Upgrading the client library may add API support without installing CRDs on the cluster. Upgrading the cluster may change resource behavior without updating dependencies inside container images.

## 2. Four Types of Compatibility to Distinguish

### 2.1. Build Compatibility

Maven or Gradle resolves dependencies, code compiles, and compile-time tests pass. This is necessary but insufficient.

Common pitfalls:

- Spring Boot and Spring Cloud release train are not a supported combination.
- Two Cloud modules use different versions due to overrides.
- The client SDK requires a different Java or HTTP library version.
- A transitive dependency pulls in an older API.
- A class exists on the compile classpath but is missing at runtime.

### 2.2. Startup Compatibility

The application context instantiates beans, reads configuration, and boots without errors. This layer can fail when auto-configuration attempts to construct a client or read a ConfigMap immediately at startup.

Verify:

- Is the API server endpoint configured?
- Are CA and credentials available?
- Does the active profile enable the right integration?
- Is the ServiceAccount mounted or corresponding auth configured?
- Do mandatory resources exist?
- Does RBAC allow startup operations?

### 2.3. API Compatibility

The client calls the exact path, group, version, verb, and schema served by the API server. A resource may exist in the cluster, yet not under the API version requested by the client.

Conceptual example:

~~~text
Client requests:
  group/version/resource + verb + namespace

API server checks:
  is the resource discoverable?
  is the version served?
  is the verb supported?
  is the request schema valid?
  is the ServiceAccount authorized?
~~~

### 2.4. Operational Compatibility

The application continues working smoothly across rollouts, watch reconnects, token rotation, API throttling, graceful shutdown, and endpoint changes. A client can succeed on a single GET while still being operationally incompatible if a reset watch fails to reconnect or retries overload the API server.

## 3. Client Version Is Not API Version

A Java library has its own artifact version, whereas a Kubernetes resource declares `apiVersion` in its manifest. The two concepts are related but not identical.

| Concept | Example | Governed By |
| --- | --- | --- |
| Library version | Version of Java client or Spring Cloud Kubernetes | Build file and BOM |
| API group/version | core/v1, apps/v1, resource API version | Kubernetes API server and resources |
| Resource schema | metadata/spec/status fields | API server, conversion, and CRDs |
| Cluster version | Control plane/node version | Cluster lifecycle |
| CRD version | Served/storage versions of the CRD | CRD/operator |

Do not update a manifest's `apiVersion` just because a client library released a new version. Conversely, do not change `apiVersion` simply because the cluster was upgraded without verifying clients, controllers, and resource conversions.

API discovery is a useful verification source:

~~~text
GET /version
GET /api
GET /apis
GET /apis/apps
GET /apis/discovery.k8s.io
~~~

Client libraries typically invoke discovery under the hood or rely on known models. If an API group/resource is not served, 404 or resource-not-found errors can appear even when RBAC is correct.

## 4. API Stability and Version Skew

Kubernetes defines multiple API groups with differing stability guarantees. Stable APIs usually carry versions like v1; alpha or beta APIs follow different rules and can evolve faster. CRDs also depend on organization-specific schemas and conversion webhooks.

When assessing compatibility, document:

- Which API group/version the client calls.
- Which versions the cluster currently serves.
- Which version is preferred or storage.
- Whether the client supports version fallback.
- Whether the resource converts between versions.
- Which fields the client sends vs. which fields the server drops or rejects.
- Whether feature gates or admission policies affect behavior.

Do not infer API paths from UI resource names. For example, a concept may be exposed through a different group than the core API. Always confirm with API discovery and client documentation.

Exact version-skew guarantees depend on the Kubernetes release line and client type. When planning, consult the support matrix for your chosen client and cluster versions rather than extrapolating from one passing test. A small version skew may work for basic requests while failing on watches, subresources, or newer features.

## 5. Minimum Compatibility Matrix

Before upgrading dependencies or the cluster, build a matrix:

| Component | Current Version | Target Version | Verification Source | Check |
| --- | --- | --- | --- | --- |
| JDK | Running | Target | Runtime/library requirements | Compile, startup, tests |
| Spring Boot | In build | Target | Spring compatibility | Context tests |
| Spring Cloud | Release train | Target | Supported Boot mapping | Dependency tree |
| Spring Cloud Kubernetes | Module | Target | Release notes/reference | Discovery/config tests |
| Java Kubernetes client | Transitive/direct | Target | Client support matrix | API/watch tests |
| Kubernetes API server | Cluster | Target | Cluster lifecycle | Discovery/preflight |
| CRD/operator | Installed | Target | Operator compatibility | Apply/reconcile tests |
| CA/auth | Current | Rotation plan | Platform policy | TLS/401/403 tests |

The "Verification Source" column should never simply say "tried running it." Cite release notes, compatibility matrices, API discovery, cluster policies, or concrete test evidence. A local test without an API server cannot prove cluster compatibility.

## 6. Checking Cluster Version and API Discovery

A preflight job or diagnostic check can inspect version endpoints and API resources before rollout:

~~~text
GET /version
GET /api
GET /apis
GET /apis/apps/v1
GET /apis/discovery.k8s.io/v1
~~~

Record findings safely:

- API server major/minor version.
- Whether required API groups/versions are served.
- Whether required resources and subresources exist.
- Whether RBAC permits the required verbs.
- Never log tokens or Authorization headers.
- Never treat HTTP 200 on `/version` as proof that every feature is ready.

If using a Java client, preflight checks can run in a dedicated component or startup validator. A validator should have short timeouts, clear errors, and a narrow resource scope. Never list the entire cluster just to verify a single ConfigMap in the application namespace.

A good preflight distinguishes:

- Unable to connect to API server.
- TLS handshake failure.
- 401 due to credentials.
- 403 due to RBAC.
- 404 because group/resource is not served.
- 429 due to throttling.
- 5xx from server or proxy.

## 7. Compatibility with Spring Boot and Spring Cloud Kubernetes

Spring Cloud Kubernetes must align with the Spring Boot line and Spring Cloud release train. When selecting dependencies, let the BOM manage ecosystem modules whenever the BOM covers them. Never mix a starter from one release train with a core module from another train just because artifact names look similar.

After changing versions, check:

- Did auto-configuration conditions change?
- Did discovery/config properties change names or semantics?
- Did config import behavior change?
- Did the underlying client change transport or auth behavior?
- Did watch/cache reconnect behavior change?
- Did Actuator health indicators change startup/readiness behavior?
- Were any modules deprecated or split into separate artifacts?

If an application only calls Services via DNS, adding Spring Cloud Kubernetes discovery can introduce unnecessary dependencies and API access. Sometimes the best compatibility strategy is leaving unneeded integrations disabled.

If an application reads ConfigMaps/Secrets over the API, verify dependencies, namespace, RBAC, and reload semantics together. Successful dependency resolution does not prove the ServiceAccount has get/list/watch permissions on the right resources.

## 8. The Java Client and Underlying Transport

Spring Cloud Kubernetes may use a Java Kubernetes client through an integration or starter. The underlying client is usually responsible for:

- Building request paths.
- Serializing/deserializing resources.
- TLS and hostname verification.
- Bearer tokens or auth mechanisms.
- Connection pools and timeouts.
- Watch streams and reconnects.
- Status code handling.

When upgrading the client directly or via Spring Cloud Kubernetes, inspect both API changes and runtime behavior changes. A new transport may carry different default timeouts; a new model may drop or add fields; a new watch implementation may handle resourceVersion differently.

Do not override the Java client version individually if a release train already manages it, unless addressing a documented issue with full testing and a rollback plan. If forced to override for a vulnerability fix, verify binary compatibility and every module sharing that transport.

## 9. Authentication and TLS Compatibility

A client can match API paths yet fail to reach the cluster due to auth/TLS:

| Error | Layer to Check | What Not to Do |
| --- | --- | --- |
| Certificate unknown | CA bundle, path, projected volume, proxy | Disable TLS verification |
| Hostname mismatch | API server hostname, SNI, proxy | Skip hostname verification |
| 401 Unauthorized | Token, credential provider, expiration | Retry infinitely |
| 403 Forbidden | ServiceAccount, Role, RoleBinding | Immediately grant cluster-admin |
| Connection reset | NetworkPolicy, proxy, server idle timeout | Increase retries without bounds |
| Timeout | Routing, connect/read timeouts, API load | Set infinite timeouts |

Projected ServiceAccount tokens can rotate. Clients must support re-reading them or provide an appropriate reload mechanism. If a client caches the token once at initialization, test what happens when the old token expires.

CA rotation must also be verified. A process that loaded a CA into its SSL context may not automatically pick up new files. In such cases, lifecycle reload or controlled restarts are required. Do not wait until every request returns 5xx to discover the CA changed.

## 10. RBAC Compatibility and Client Behavior

RBAC must match actual client operations, not just feature names:

| Client Behavior | Operations Potentially Needed |
| --- | --- |
| Read one ConfigMap by name | get ConfigMap |
| List ConfigMaps and filter | list ConfigMap |
| Watch ConfigMaps | list/watch ConfigMap depending on mechanism |
| Service discovery | get/list/watch Service |
| EndpointSlice discovery | get/list/watch EndpointSlice |
| Watch multiple namespaces | Matching permissions per namespace or cluster scope |
| Read Secrets | get/list/watch Secret, only when strictly necessary |

A newer client may switch from per-resource GETs to a list/watch cache. Consequently, an upgrade can make an existing Role insufficient even though application code did not change. After upgrading, inspect audit logs or run preflight checks using the Pod's real identity.

A Role with `resourceNames` works for `get` on a known name, yet may not work for `list`/`watch`. Never assume adding `list`/`watch` with `resourceNames` satisfies every client. Verify the actual API requests issued.

## 11. CRDs and Operators

CRDs are not managed identically to built-in resources. Compatibility between client and CRD requires checking:

- Is the CRD installed?
- Is the API group/version served?
- Which version is the storage version?
- Does the schema preserve unknown fields or enforce strict validation?
- Does the conversion webhook work?
- Is the operator version compatible with the CRD?
- Which fields does the client send and which fields does the operator reconcile?
- Does RBAC cover status or finalizer subresources?

A client may call `/apis/example.io/v1` successfully only to be rejected because the CRD schema rejects a field. Conversely, a request may succeed while the operator fails to reconcile because the operator version mismatches.

Never upgrade the Java client or Spring Cloud Kubernetes assuming CRDs upgrade alongside them. CRDs/operators are platform components requiring their own versioning, migration, and rollback plans.

## 12. Resource Fields and Schema Compatibility

When a client serializes objects, fields can run into several edge cases:

- Field does not exist in older versions.
- Field is deprecated yet still served.
- Field gets defaulted by the server when omitted.
- Field is rejected by validation.
- Unknown fields get pruned.
- ResourceVersion or UID is misused on update.
- Status and spec carry separate permissions.

Reading resources is usually less risky than writing them, yet clients must still understand response schemas. For update/patch operations, use optimistic concurrency and handle conflicts.

If an application only performs discovery and read-only config, avoid adding mutation permissions and avoid using resource-writing client APIs. Shrinking the surface area simplifies compatibility by reducing exposure to admission, webhooks, and schema mutations.

## 13. Watches and Compatibility

Watches easily expose version mismatches and network behaviors. Verify:

- API version of watched resources.
- ResourceVersion semantics.
- Event types supported by the client.
- Timeouts and bookmark behavior.
- Handling `410 Gone` when resourceVersion is too old.
- Re-listing after disconnects.
- Backoff when the API server returns errors.
- Clean shutdown when a Pod receives SIGTERM.

A safe watch flow typically looks like:

~~~text
Initial resource list
      |
      v
Save resourceVersion
      |
      v
Watch from resourceVersion
      |
      +--> Added/Modified/Deleted -> update cache
      |
      +--> 410 or stream error -> re-list
      |
      +--> stop signal -> close watch
~~~

A new client release may change the informer implementation without altering the application's Java API. Therefore, tests must verify runtime behavior, not just compilation.

Never handle `410` by endlessly retrying the same resourceVersion. Re-list according to client and API server semantics.

## 14. Feature Gates and Cluster Behavior

Clusters may enable or disable feature gates, admission plugins, API priority and fairness, NetworkPolicies, or security policies. Clients must be compatible with actual cluster behavior:

- A resource or field may not be enabled.
- Requests may be mutated or rejected by admission webhooks.
- The API server may throttle based on priority.
- Policies may block specific namespaces or service accounts.
- EndpointSlice and readiness may behave differently depending on cluster configuration.
- Pod Security or admission policies may reject manifests with non-compliant tokens/mounts.

Never test on one dev cluster and assume production shares the exact same feature gates and admission rules. Run preflight against the matching cluster class, and run integration tests on critical platform behaviors.

## 15. Pre-Rollout Compatibility Checks

A multi-layer preflight may include:

~~~text
Build
  -> dependency tree and Java runtime
  -> startup context test
  -> TLS/auth smoke test
  -> API discovery
  -> RBAC with real ServiceAccount
  -> resource read/watch test
  -> readiness and shutdown test
  -> canary rollout
~~~

In detail:

1. Resolve dependencies via BOM and check overrides.
2. Verify the container image's Java runtime.
3. Boot the application with the Kubernetes profile.
4. Verify TLS to the API server.
5. Verify identity with a minimal read operation.
6. Verify required API groups/resources/versions.
7. Verify required ConfigMaps, Services, or EndpointSlices.
8. Open a test watch if production uses watches.
9. Send SIGTERM and measure client shutdown duration.
10. Run a single-replica canary before broad rollout.

Preflight should use the exact same image, profile, ServiceAccount, and NetworkPolicy as the production workload. A script run with admin privileges from a developer laptop does not prove Pod runtime compatibility.

## 16. Contract Tests for the Kubernetes Client

Tests can be organized by scope:

| Test Type | Verifies | Does Not Prove |
| --- | --- | --- |
| Unit test | Resource selection, retry, mapping logic | Real API server and real RBAC |
| Context test | Beans, auto-configuration, properties | Network and live API resources |
| Client integration test | Request/response against mock API or test cluster | Production policies if environments differ |
| API discovery test | Group/version/resource is served | End-to-end business behavior |
| RBAC test | Identity holds required verbs/resources | TLS or long-lived cache/watch stability |
| Watch test | Reconnect, 410, shutdown | Full production scale load |
| Canary test | Startup, readiness, limited live traffic | Every namespace/replica path |

A useful compatibility test records cluster version, API resources, client version, and tested operations. Never write tokens or Secrets into test artifacts.

If using a mock API server, complement it with tests against real Kubernetes or an equivalent environment to catch differences in admission, watches, throttling, and RBAC.

## 17. Ordering Client and Cluster Upgrades

Two common upgrade paths exist:

### Upgrade Client First

- Keep the current cluster.
- Upgrade Spring Cloud Kubernetes or the Java client.
- Verify API calls, RBAC, watches, and TLS.
- Roll out a canary.
- Upgrade the cluster afterward if needed.

The advantage is minimal cluster churn; the risk is that the new client may expect APIs or behaviors not yet present on the current cluster.

### Upgrade Cluster First

- Upgrade the control plane via platform procedures.
- Verify resource/API compatibility for existing workloads.
- Upgrade the client afterward to adopt new features.

The advantage is gaining new platform APIs; the risk is that the cluster may remove deprecated APIs still used by older clients.

In either path, avoid upgrading every layer simultaneously unless required. Separating changes clarifies root causes when a canary fails. If simultaneous upgrades are unavoidable, maintain an explicit test matrix and rollback plan.

## 18. Rollback and Version Pinning

Version pinning keeps builds reproducible. Never use floating version ranges for Spring Boot, Spring Cloud, or Java clients in production workloads if they allow unreviewed dependency shifts.

Rollback planning must clarify:

- Can the container image be rolled back to the older client version?
- Did cluster API/CRD changes make image-only rollback impossible?
- Do CRDs/operators perform one-way migrations?
- Were CAs or tokens rotated?
- Are ConfigMap/Secret schemas compatible with the older image?
- Do older watches/caches understand newer resource versions?

Rolling back the application after a cluster upgrade may fail if the cluster already removed an API version or resource. Therefore, compatibility planning must be bidirectional: new image on old cluster within support bounds, and old image on new cluster during the rollback window.

## 19. Observing Compatibility in Production

Signals to monitor:

- Client library version and application build revision.
- API server version recorded during preflight.
- Request count/latency by group, version, resource, and verb.
- Rates of 401, 403, 404, 409, 410, 429, and 5xx.
- Watch reconnects and cache resyncs.
- TLS handshake failures.
- Pool exhaustion and request timeouts.
- Startup/readiness failures.
- Graceful shutdown duration.
- Number of retained resources/cached entries.

Never attach tokens, Secrets, or full URLs with credentials to metric labels. Version labels are safer metadata, though label cardinality must still be bounded.

A health indicator may report whether the client is configured, yet it should never list the entire cluster on every health check. Health checks need short timeouts, small resource footprints, and clear semantics. If the Kubernetes API is temporarily unreachable, readiness/liveness decisions must reflect actual ability to serve business traffic.

## 20. Compatibility Verification Checklist

Before releasing a new image or upgrading a cluster, verify:

- JDK, Spring Boot, Spring Cloud, and Spring Cloud Kubernetes form a supported combination.
- The Java Kubernetes client is not overridden uncontrollably.
- Required API groups/versions/resources are served by the cluster.
- CRDs/operators have compatible versions and schemas.
- TLS CA, hostname, and auth providers are verified.
- The ServiceAccount holds exact required get/list/watch permissions.
- The client requests no mutation permissions if the app is read-only.
- Timeouts, connection pools, and retries match load.
- Watches handle disconnects, 410 responses, and clean shutdown.
- Caches handle stale data and enforce memory limits.
- Preflight runs using the real Pod image and identity.
- Tests do not rely solely on admin privileges or developer kubeconfigs.
- Canaries verify startup, readiness, API reads, and watches if applicable.
- Logs and metrics never expose credentials.
- Rollback accounts for application, cluster, CRDs, and Secret rotation.
- Version pinning and the dependency tree are reviewed.
- Observability clearly distinguishes 401, 403, 404, 429, TLS, and timeouts.

## 21. Self-Check

1. Why doesn't a successful build prove the client is compatible with the cluster?
2. What is the difference between a Java client version and a Kubernetes resource's `apiVersion`?
3. Which layers belong in a Spring Cloud Kubernetes application's compatibility matrix?
4. How do you distinguish TLS, authentication, authorization, and API discovery failures?
5. Why might a Role with only `get` be insufficient for an informer or watch?
6. How do CRDs/operators differ from built-in resources when verifying compatibility?
7. Why do tests run with admin privileges from a developer machine fail to represent production Pods?
8. When a watch receives `410 Gone`, how should the client respond?
9. Why does upgrading the client and cluster simultaneously make diagnosing rollbacks harder?
10. Which metrics help detect when a new client increases load on the API server?
11. How can you verify credential rotation without logging Secrets?
12. What evidence is sufficient to conclude a client release is compatible at build, API, and operational levels?

Compatibility between a client library and a cluster is a multi-layer contract: dependencies must align, APIs must be served, auth/TLS must succeed, RBAC must match, resource schemas must be compatible, and watches/caches must operate reliably. Build a version matrix, run preflight under the Pod's real identity, verify API discovery alongside live behavior, and roll out a canary before scaling wider. With Spring Cloud Kubernetes, dependable compatibility comes from structured verification rather than simply seeing the application start once.
