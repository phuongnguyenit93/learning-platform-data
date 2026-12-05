# Kubernetes Client Lifecycle and Connection Reuse

A Spring Cloud Kubernetes application can call the Kubernetes API to read Services, EndpointSlices, ConfigMaps, or Secrets. You should not create a new Kubernetes client for every API call and discard it afterward. A client typically manages HTTP transport, connection pools, TLS, credentials, timeouts, and sometimes watches or caches. Creating a client per request increases socket counts, TLS handshakes, CPU usage, and load on the API server.

Good design distinguishes three concepts:

| Concept | Role | Lifecycle to Consider |
| --- | --- | --- |
| Kubernetes client | Sends requests to the Kubernetes API server | Usually lives alongside the application context |
| HTTP connection/connection pool | Maintains and reuses connections to a host | Managed by the client's transport |
| Request/watch | A single operation or resource watch stream | Has its own timeout, retry, and closing mechanism |

Spring Cloud Kubernetes may use an underlying client for discovery or reading configuration. An application may also use a Kubernetes client directly for a specific need. Whichever integration approach is chosen, the principle remains the same: manage the client as a dependency with a clear lifecycle, limit access scope, and never turn each business request into a fresh transport initialization.

This lesson belongs to the **Kubernetes client** chapter of the **SPRING_CLOUD_KUBERNETES** module. Its goal is to understand client lifecycles, safe connection reuse, differences between short requests and long-lived watches, and decisions around caching, RBAC, timeouts, retries, and shutdown.

## 1. What Does a Kubernetes Client Do?

A Kubernetes client typically handles several layers of work:

1. Chooses how to connect to the API server.
2. Reads the API server address, CA, and credentials.
3. Creates the HTTP transport and connection pool.
4. Sends requests targeting a resource and namespace.
5. Deserializes responses into Java objects.
6. Watches resources or maintains a cache if enabled.
7. Closes streams, pools, and executors when the application stops.

Conceptual flow:

~~~text
Spring application context
          |
          v
Kubernetes client singleton
          |
          +--> TLS configuration
          +--> ServiceAccount credential
          +--> HTTP connection pool
          +--> request executor
          |
          v
Kubernetes API server
~~~

The API server client differs from an HTTP client calling business endpoints through a Kubernetes Service. A WebClient calling http://catalog-api does not replace a Kubernetes client reading ConfigMaps. Conversely, the Kubernetes client is not meant for calling business endpoints on catalog-api.

Do not mix these two types of credentials:

- Tokens used to call the Kubernetes API must be protected and scoped via RBAC.
- Business credentials used to call databases or other services have different lifecycles and scopes.
- Kubernetes API tokens must not be sent to business Services.
- Application Secrets should not be used to authenticate in place of a ServiceAccount when the design requires in-cluster identity.

## 2. Why Reuse the Client?

A request to the API server can reuse an open connection from a pool or must establish a new connection. When an application creates a new client per request, it can cause:

- Repeated TLS handshakes.
- Many small connection pools that are rarely reused.
- Growth in sockets and file descriptors.
- Growth in threads or executors.
- Repeatedly reading tokens, CAs, and configuration.
- Unnecessary repeated discovery requests.
- Spiky load on the Kubernetes API server.
- Unpredictable shutdown because temporary clients remain unclosed.

Pattern to avoid:

~~~java
public ServiceInfo readService(String name) {
    KubernetesClient client = createClientForEveryCall();
    return client.services()
            .inNamespace("shop")
            .withName(name)
            .get();
}
~~~

A better pattern creates the client at a configuration boundary and injects it into components that use it:

~~~java
@Service
public class ServiceReader {

    private final KubernetesClient client;

    public ServiceReader(KubernetesClient client) {
        this.client = client;
    }

    public ServiceInfo readService(String name) {
        return client.services()
                .inNamespace("shop")
                .withName(name)
                .get();
    }
}
~~~

The snippet only illustrates the concept, and APIs may differ by client library. The key point is that KubernetesClient is not instantiated inside every readService call. Spring manages the bean, while the client manages the underlying pool and transport.

Reuse does not mean letting a request hang indefinitely. A shared client still needs per-request timeouts, pool limits, error handling, and a shutdown mechanism when the application context stops.

## 3. Where Should the Client Live in Spring?

In a Spring application, the client is usually created in a @Configuration class or provided by a starter/integration. If you create the client manually, establish clear ownership: which bean creates it, which bean closes it, and who may use it.

Conceptual example:

~~~java
@Configuration
public class KubernetesClientConfiguration {

    @Bean
    KubernetesClient kubernetesClient() {
        return createInClusterOrConfiguredClient();
    }
}
~~~

If the client library implements Closeable, AutoCloseable, or its own shutdown mechanism, Spring can invoke lifecycle callbacks when the context stops depending on how the bean is declared. Check ownership when a bean is built via a library factory:

- If Spring creates the object, Spring can usually manage the destruction callback.
- If a starter creates the client internally, do not create a second client unnecessarily.
- If the client is provided by an SDK with a global singleton, understand how the SDK closes resources.
- If a client is injected from another module, do not call close from a child service that does not own it.

Do not keep multiple identical clients in the same JVM merely because each service calls `new`. Separate clients may be warranted when endpoints, credentials, namespaces, or policies differ, but that must be an intentional, bounded decision.

## 4. Creating Clients Inside and Outside the Cluster

Inside the cluster, the client typically reads the API server address and credentials from the in-cluster environment. Components may include:

- Kubernetes API server address.
- CA certificate for verifying TLS.
- ServiceAccount token or cluster-supported credential mechanism.
- Default namespace or application-configured namespace.
- Environment-specific timeouts and proxy settings.

Outside the cluster, the client can use kubeconfig, a configured endpoint, or development environment credentials. Never embed a developer machine's kubeconfig in a production image.

The configuration selection flow should be explicit:

~~~text
Local profile
  -> kubeconfig or mock client
  -> never use production in-cluster tokens

Kubernetes profile
  -> in-cluster API server
  -> CA + ServiceAccount or approved authentication mechanism
  -> workload-scoped RBAC
~~~

Do not infer a profile solely from the presence of an environment variable and thereby grant broader permissions. A profile only selects configuration; the API server and RBAC must still be verified.

If the client fails to connect locally, use a mock or test configuration rather than swallowing errors or faking a production-like client with unknown credentials. If the client fails to connect in production, classify the failure clearly as DNS, TLS, authentication, authorization, timeout, or API response.

## 5. Connection Pools and Keep-Alive

HTTP transport usually maintains a connection pool keyed by host, scheme, and TLS configuration. Keep-alive connections can be reused for requests to the same API server when both server and client allow it.

Parameters to consider:

| Parameter | Effect | Risk if Misconfigured |
| --- | --- | --- |
| Max connections | Limits concurrent connections | Too low causes queuing; too high strains API server |
| Per-host limit | Caps connections per API server | Misaligned when using multiple endpoints or proxies |
| Idle timeout | Closes idle connections | Too short loses keep-alive benefits |
| Connect timeout | Caps time to open a connection | Too long blocks threads when routes fail |
| Read/response timeout | Caps time waiting for a response | Too long stalls requests and exhausts the pool |
| TLS settings | Verifies API server identity | Wrong CA causes handshake errors or tempts disabling verification |
| Retry policy | Retries transient errors | Wrong retries amplify load or repeat unsafe operations |

Never disable TLS verification to "fix" certificate errors. Inspect the CA, hostname, proxy, and system clock. A shared client with broken TLS causes every Kubernetes feature in the JVM to fail together.

An oversized pool does not make the API server faster. Set limits based on real concurrency, operation types, and cluster quotas. Discovery polling, config watches, and business API server requests must be accounted for together.

## 6. Short Requests and Long Watches Have Two Lifecycles

A GET request for a resource starts, receives a response, and finishes. A watch is a longer-lived stream that waits for change events and can be interrupted by network issues, timeouts, the API server, or stale resource versions.

~~~text
Short request:
open or acquire connection -> send -> receive response -> return to pool

Watch:
open connection -> hold stream -> receive multiple events
       -> reconnect when needed -> close when context stops
~~~

Do not apply the same timeout strategy to short requests and watches:

- A request reading a ConfigMap needs a bounded response timeout.
- A watch needs appropriate stream/read timeouts and reconnect handling.
- Watches must close when the application stops.
- Reconnects must use backoff and handle resource versions.
- Watches should not instantiate a brand-new client on every reconnect if transport can be reused.

If a watch drops, the client may need to re-list resources or obtain a fresh resource version before resuming. This logic usually belongs to an informer/cache library. Do not stitch streams together by ignoring all errors or spinning in a tight loop.

A stalled watch must not consume the application's entire thread pool. Use a separate executor or appropriate async configuration if supported by the library. Also limit the number of watches per namespace and resource.

## 7. Caching and Informers Reduce API Server Load

Discovery or config integrations can use caches to avoid querying the API server on every request. A cache typically follows this flow:

~~~text
initial resource list
        |
        v
watch changes
        |
        v
update local cache
        |
        v
application reads cache
~~~

Benefits:

- Reduces repeated GET calls.
- Lowers lookup latency.
- Can serve instance lists faster.
- Reduces load on the API server when many business requests need metadata.

Trade-offs:

- Caches introduce lag and can be temporarily stale.
- Watches can disconnect or reset.
- Memory grows with the number of cached resources.
- RBAC must permit list/watch.
- When the cache fails, the application must decide whether to fail, refresh, or serve stale data.

A cache must never be treated as an eternal source of truth. If traffic routes to a Pod that was just deleted, the client must still handle connection failures and retry safely. A discovery cache reflects recent state; it does not eliminate the race window between picking an endpoint and connecting.

For Secrets, caching requires stricter scrutiny because sensitive data stays in heap memory longer. Cache Secrets only when genuinely required, limit scope, and keep values out of logs and metrics.

## 8. Namespaces and Client Scope

A shared client can be configured with a default namespace while still allowing individual operations to specify a namespace explicitly. Never let the service layer concatenate namespace strings from user input without validation.

Three common scopes:

| Scope | When Appropriate | Requirements |
| --- | --- | --- |
| Single namespace | App only manages its own resources | Namespaced Role and fixed namespace |
| Selected multiple namespaces | Platform service tracks several namespaces | Explicit RBAC and filtering per namespace |
| Cluster-wide | Infrastructure component genuinely requires it | Narrow ClusterRole, strict auditing, and quotas |

A client can talk to the same API server without having cluster-wide permissions by default. A default namespace in client config does not enforce RBAC; Role/RoleBinding governs effective permissions.

If an application only needs to read ConfigMaps in the shop namespace, configure that namespace and a scoped Role. If discovery must observe Services across namespaces, document why and check for colliding resource names.

## 9. RBAC Tied to Client Operations

A Kubernetes client can invoke various verbs:

- get: read a single resource by name.
- list: retrieve a list of resources.
- watch: receive resource change events.
- create/update/patch/delete: mutate resources; use only when clearly needed.

Example Role for reading a known ConfigMap by name:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-config-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["order-settings"]
    verbs: ["get"]
~~~

An informer or watch typically needs list and watch, not just get. A discovery client may need to read Service and EndpointSlice depending on the implementation. Do not guess permissions from class names; inspect the actual resources and operations the code invokes.

RoleBinding binds the Role to the Pod's ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: shop
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-config-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: order-api
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-config-reader
~~~

If the Kubernetes client runs in a separate workload such as Configuration Watcher or Discovery Server, permissions must be bound to that workload's ServiceAccount. Do not widen the business application's Role when the component actually receiving 403 is the watcher.

## 10. Tokens, CAs, and Credential Rotation

A Kubernetes client typically needs credentials and a CA to call the API server. This data has a lifecycle:

- Tokens can be rotated or replaced.
- CAs can change when the cluster is re-managed.
- The API server endpoint can change across environments.
- Proxies or NetworkPolicies can change.
- Kubelet can update files mounted from Secrets/ServiceAccounts.

A client that reads a token once at initialization might not automatically pick up new values. Reload capability depends on the token type, library, and configuration. If the cluster uses projected tokens or credential rotation, verify whether the client re-reads files, supports refresh, or requires safe reinitialization.

Do not copy tokens into a global string variable longer than necessary or log tokens for debugging. If the client must keep credentials in memory to send requests, minimize scope, protect logs, and understand that the JVM heap may retain data until garbage collection.

CA certificates must never be bypassed with trust-all or disabled hostname verification. If TLS errors appear after rotation, inspect the CA file, volume projection, path, file permissions, and HTTP transport lifecycle.

When recreating a client to pick up fresh credentials, never construct a new client before every request. Use a bounded lifecycle controller: build the new client, switch traffic, and close the old client once in-flight requests/watches finish.

## 11. Timeouts, Retries, and Idempotency

The Kubernetes API server can be slow, rate-limited, or temporarily unreachable. Clients require deliberate timeouts and retries.

| Error Type | Retryable? | Notes |
| --- | --- | --- |
| Transient DNS/TCP timeout | Possible | Use backoff, retry caps, and check load |
| TLS certificate error | Do not retry blindly | Fix CA/hostname/configuration |
| 401 Unauthorized | Do not retry infinitely | Inspect token or credentials |
| 403 Forbidden | Do not retry blindly | Inspect RBAC and resource |
| 404 Not Found | Depends on semantics | Resource may be deleted or wrong namespace |
| 409 Conflict | Possible with read-modify-write | Use resourceVersion and handle contention |
| 429 Too Many Requests | Possible | Respect Retry-After/backoff and quotas |
| 5xx API server | Possible | Use backoff, circuit breaking, and observability |

GETs are usually safer to retry than mutations, though limits still apply. PATCH or update operations may need resourceVersion to avoid overwriting changes from another component. Never repeat creates without handling AlreadyExists or idempotency.

Watch retries must differ from request retries. When reconnecting, use jittered backoff so multiple replicas do not reconnect simultaneously. If every Pod opens a new watch after the exact same fixed delay, the API server can get hit by a sudden burst.

Timeouts must cover both connection establishment and response waiting appropriately. Infinite timeouts mask API server failures and exhaust thread/connection pools.

## 12. Thread Safety and Sharing the Client

Many modern Kubernetes clients are designed for concurrent use, but you should not assume every object in an SDK is thread-safe. Distinguish:

- The client or HTTP transport can be shared.
- Builders should typically only be used during client construction.
- Request builders or operation objects may hold state and should not be shared arbitrarily.
- Returned model objects can be mutated in memory; do not share mutable objects across threads unnecessarily.
- Caches/informers have internal synchronization, but application callbacks must still be thread-safe.

A safe rule is to share the application-level client, build fresh operation/request chains per operation, and avoid storing mutable request objects in shared singletons.

If the client uses async callbacks, callbacks must not run heavy work on the event-receiving thread. Offload work to a bounded executor and handle backpressure. If a callback throws an exception, check whether the library stops the watch, retries, or merely logs it.

## 13. Closing the Client on Application Shutdown

When the Spring context stops due to a rollout, SIGTERM, or scale-down, the client needs to release:

- HTTP connection pools.
- Watch streams.
- Scheduled tasks.
- Executors.
- Timers and callbacks.
- Files or resources tied to TLS/credentials if managed separately by the library.

A clean shutdown should follow this sequence:

~~~text
Receive stop signal
      |
      v
Stop accepting new requests/watches
      |
      v
Wait for in-flight operations within a bounded period
      |
      v
Close watches and client transport
      |
      v
Exit container
~~~

Kubernetes sends SIGTERM and waits for the configured termination grace period. If the client closes too late, the Pod may be killed before streams or connections are released. If it closes too early, active business requests may fail.

Do not call close() from a request handler or child service when the client is a shared singleton. Delegate closing to the owning bean or application context lifecycle.

If the client library does not integrate automatically with Spring's lifecycle, wrap it in a bean with @PreDestroy, DisposableBean, or an equivalent lifecycle hook after checking the library's actual API.

## 14. One Kubernetes Client or Multiple Clients?

A single shared client is usually enough when:

- Same API server.
- Same credentials.
- Same TLS policy.
- Same limits and logical namespace boundaries.
- Operations can share a pool.

Separate clients may be considered when:

- Two different API servers.
- Different credentials and tenants.
- Different TLS/proxy settings.
- A workload must strictly isolate permissions or quotas.
- Long-lived watches need dedicated transport so they do not occupy the request pool.
- Timeout policies differ dramatically and cannot be configured per operation.

Multiple clients add cost and complexity. Each client may allocate its own pool, executor, watches, and metrics. If creating a separate client only for a different namespace against the same API server and credentials, check whether operation-level namespace scoping and RBAC are already sufficient.

If separating clients for security, separate the ServiceAccount/workload too when needed. Simply instantiating two Java objects in the same JVM does not create an RBAC boundary; both still share the Pod's identity when calling the API in-cluster.

## 15. Caches, Stale Data, and Race Conditions

A discovery client can read an endpoint from cache and then call a Pod that has already been replaced. This is a normal race condition in distributed systems:

~~~text
T0: cache sees Pod A
T1: application selects Pod A
T2: Kubernetes removes Pod A from Service
T3: request to Pod A fails
T4: client refreshes or picks another target
~~~

The design must handle the failure at T3. Never treat a cache as a guarantee that an endpoint is still alive. Timeouts, safe retries, load balancing, and readiness only shrink the probability; they do not eliminate the race window.

When using Service DNS, Kubernetes's Service layer can route to current endpoints, though keep-alive connections or DNS caches also have their own semantics. The HTTP client must handle connection resets and retry requests only when business semantics allow.

When using EndpointSlice directly, understand ready, serving, and terminating conditions according to the client/library mechanism. Do not invent naive endpoint filters that ignore rollout or termination state.

## 16. Performance Checks and API Server Load

Before scaling up application replicas, estimate client load:

| Load Source | Example |
| --- | --- |
| Discovery requests | Reading the Service list on every request |
| Config polling | Each Pod periodically GETs a ConfigMap |
| Watches | Each Pod or workload holds a resource stream |
| Reconnects | Watches reconnect after network/API errors |
| Startup | Every replica lists/gets resources during rollout |
| Retries | Repeated requests on timeouts or 429 |

Connection reuse eliminates handshakes, not request counts. Caching and watches can reduce polling, though watches require RBAC and reconnect management. An application with hundreds of replicas must not have every business request call the API server to look up the same Service.

Monitor:

- Latency to the Kubernetes API.
- Rates of 401/403/404/409/429/5xx.
- Request counts by resource and verb.
- Open and idle connection counts.
- Active watches and reconnect counts.
- Cache size and data age.
- Shutdown wait duration.
- Pod readiness failures caused by client initialization failures.

## 17. Example Client Design in Spring

The example below illustrates ownership boundaries without tying to a specific SDK:

~~~java
@Configuration
public class KubernetesClientConfig {

    @Bean(destroyMethod = "close")
    KubernetesClient kubernetesClient() {
        return createClientFromApplicationConfiguration();
    }
}

@Service
public class ConfigMapReader {

    private final KubernetesClient client;

    public ConfigMapReader(KubernetesClient client) {
        this.client = client;
    }

    public String readOrderLimit() {
        ConfigMap configMap = client.configMaps()
                .inNamespace("shop")
                .withName("order-settings")
                .get();

        if (configMap == null || configMap.getData() == null) {
            throw new IllegalStateException("Required ConfigMap is missing");
        }

        return configMap.getData().get("ORDER_MAX_ITEMS");
    }
}
~~~

Type and method names in the example should be adapted to the actual SDK. The design intent is:

- The client bean is created once per application context.
- Services inject the client instead of instantiating their own.
- Resource lookups specify namespace and name explicitly.
- Required data is validated.
- Client shutdown lifecycle belongs to the owning bean.

If the SDK does not use a `close` method or a Spring starter already owns the client, do not blindly add `destroyMethod`. Doing so can close the client twice or close a client still used by other beans. Determine ownership before configuring shutdown.

## 18. Diagnosing Client Lifecycle Failures

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Connections grow with requests | Client created inside service method | Client creation path, pool metrics, heap/threads |
| API server hit by repeated GETs | No cache or polling interval too short | Request rate, discovery/config strategy |
| Continuous watch reconnects | Timeout, network, resourceVersion, or bad backoff | Watch logs, API responses, jitter |
| 403 right after startup | Incorrect ServiceAccount/RoleBinding | Pod identity, namespace, verbs/resources |
| TLS handshake error | Wrong CA, hostname, or proxy | CA path, certificate chain, system time |
| Slow app shutdown | Watch/executor/client not closed | SIGTERM logs, termination grace period |
| Stale config after rotation | Client reads token/config only once | Reload semantics, file mounts, client lifecycle |
| Retries amplify load | No backoff or retrying non-retryable errors | Status codes, retry budget, jitter |
| Local tries to use in-cluster config | Wrong profile or environment detection | Active profiles, environment, kubeconfig |

When an error occurs, pinpoint its layer: client creation, TLS, authentication, authorization, transport, API semantics, cache/watch, or shutdown. A 403 error is not fixed by enlarging the connection pool; a pool exhaustion error is not fixed by loosening RBAC.

## 19. Design Checklist

Before introducing a Kubernetes client into a Spring application, verify:

- The client is created at an explicit lifecycle boundary.
- No new client is instantiated per request.
- Connection pool, timeouts, and concurrency limits fit real load.
- Short requests and long watches use distinct timeout/reconnect semantics.
- Watches close when the application context stops.
- Retries use backoff, jitter, budgets, and status-code classification.
- Mutations handle conflicts and idempotency.
- Clients and operation objects are shared according to SDK thread-safety rules.
- Namespace and resource scopes are restricted.
- ServiceAccount, Role, and RoleBinding belong to the right workload.
- Token, CA, and credential rotation are accounted for.
- TLS verification is never disabled to bypass certificate errors.
- Caches enforce age/memory bounds and handle stale data.
- Discovery does not call the API server on every business request when cache/Service suffices.
- Secrets never leak into logs, metrics, dumps, or exceptions.
- The client is closed exactly once by its owner.
- Readiness and shutdown accurately reflect client readiness.

## 20. Self-Check

1. Why does creating a Kubernetes client per request harm connection pools and the API server?
2. What is the difference between a Kubernetes client and an HTTP client calling a Service?
3. When should a singleton client be used in Spring?
4. Why do watches require different lifecycle and retry handling than GET requests?
5. Under what circumstances can a discovery cache return stale data?
6. Why can a client with a valid token still receive 403?
7. When are multiple clients needed instead of one shared client?
8. Why is disabling TLS verification the wrong way to resolve CA errors?
9. What must a client do when a token or CA is rotated?
10. When a Pod receives SIGTERM, which resources must be closed before the process exits?
11. Why does increasing the connection pool size not fix RBAC errors?
12. What evidence shows that a client is being reused rather than created per request?

A Kubernetes client should be treated as an infrastructure component with its own connection pool, credentials, cache, and lifecycle. Instantiate the client at the application level, reuse its transport, restrict namespaces and RBAC, manage watches and retries with proper semantics, and close the client cleanly when Spring shuts down. With Spring Cloud Kubernetes, this design lets discovery and configuration reduce API server load while properly handling stale data, credential rotation, and real-world network errors.
