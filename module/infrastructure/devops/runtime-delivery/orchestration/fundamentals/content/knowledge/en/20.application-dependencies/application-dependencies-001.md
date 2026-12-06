# Distinguishing Resource Creation Order from Dependency Readiness

An application typically requires multiple components to operate: a database, message broker, cache, authentication service, external APIs, and configuration. Creating Kubernetes objects in a specific order does not guarantee those components are ready when the application starts. A Deployment may be created before the database, yet the database Pod is still starting up; a Service may already have a ClusterIP but no Ready endpoints; DNS may resolve a service name while the application behind it is not yet accepting requests.

To handle this properly, it is necessary to distinguish between **resources declared**, **workload running**, **dependency ready**, and **application ready to serve**. Kubernetes orchestrates objects using multiple independent controllers and gradually converges toward the desired state. The application must still manage connections to dependencies throughout its lifecycle, because a dependency can lose connectivity after startup has completed.

## 1. Creating a resource does not mean the dependency is ready

When running `kubectl apply`, the API server validates and persists the submitted objects. Controllers then watch those objects and perform their work. A successful apply command only indicates that the API server accepted the object; it does not mean the Pod has been scheduled, the image has finished pulling, the container is running, or the application has successfully connected to dependent systems.

Consider an application consisting of a database and an API:

1. A manifest creates a Secret containing connection details.
2. A manifest creates a Service for the database.
3. A StatefulSet creates the database Pod.
4. A manifest creates a Deployment for the API.
5. The API Pod is placed onto a node by the scheduler and the container starts running.
6. The database is still recovering or not yet accepting connections; the API receives connection errors even though all objects already exist.

Kubernetes does not provide a general-purpose dependency attribute like "only create this Deployment after that Deployment is Ready." The file order in `kubectl apply -f` or the object creation order in a script is not a mechanism that guarantees readiness. Controllers operate asynchronously; resources can be created, updated, and recovered at different times.

### Four states to keep distinct

| State | Question | Example |
| --- | --- | --- |
| Resource exists | Has the object been persisted by the API server? | The `orders-db` Service exists |
| Workload scheduled/running | Has the Pod been assigned a node and is the container running? | The database Pod is in `Running` state |
| Dependency accepting connections | Is the component actually accepting connections and able to handle required requests? | The database has finished recovery and accepts logins |
| Application ready | Has the application finished initializing and can it serve requests? | The API has opened its listener, has valid configuration, and required dependencies are working |

A `Running` Pod is not necessarily `Ready`. A Service with a ClusterIP does not necessarily have ready endpoints. A successful DNS lookup does not prove the target service can handle requests.

## 2. Dependency graphs and startup order

Before deploying, list all dependencies and define the required conditions for each component. For example:

```mermaid
flowchart TD
    U[Client] --> G[Ingress / Gateway]
    G --> A[Orders API]
    A --> D[(Orders Database)]
    A --> C[(Cache)]
    A --> Q[Message Broker]
    A --> I[Identity Provider]
    W[Background Worker] --> Q
    W --> D
```

In the diagram, the database is a required dependency for the transaction flow; the cache may be an optional dependency if the API has a fallback to read from the database. The API may need the broker to publish events and the identity provider to verify tokens. The worker needs the broker to receive jobs and the database to write results. Each edge is a dependency relationship that requires policies for startup, timeout, retry, and handling dependency disconnection.

### Classifying dependencies

| Type | Meaning | Example | Handling approach |
| --- | --- | --- | --- |
| Hard dependency | Core functionality cannot be performed without it | Database storing transaction data | Not Ready if unable to serve; bounded retries and clear status reporting |
| Soft/optional dependency | Can operate with reduced functionality | Cache, recommendation service, analytics | Allow degraded mode, fallback, or skip secondary tasks |
| Startup-only dependency | Needed during initialization but not called regularly afterward | Loading schema or bootstrap metadata | Wait for completion with a bound, store required state, and validate |
| Runtime dependency | Needed while processing requests or background tasks | Database, broker, payment API | Manage reconnects, timeouts, retries, and continuous recovery |
| Control-plane/config dependency | Provides configuration or identity | Secret provider, config service, identity provider | Define caching, refresh, and response when the source is unreachable |

Not every dependency should cause a Pod to become NotReady when disconnected. If the cache is not required, the application can continue reading directly from the database. If the identity provider is temporarily unavailable but tokens are already verified and cached keys remain valid, some requests may still be processed according to security policy. Decisions must be based on application semantics and data safety requirements.

### Avoiding dependency cycles

If A is only Ready when B is Ready, and B is only Ready when A is Ready, both can wait for each other indefinitely. The dependency graph should be inspected to detect dependency cycles. For components that need to discover each other, separate the condition "can start and participate in discovery" from the condition "ready to serve user traffic."

For example, database members need to find each other before the cluster completes bootstrap. A headless Service can publish member addresses according to an appropriate policy; the database application performs quorum/election and only reports readiness when the cluster meets serving conditions. Do not make readiness depend on a peer that is waiting for that same Pod to become Ready.

## 3. Services and DNS: finding an address does not mean the service is healthy

A Kubernetes Service provides a stable address and DNS name for a group of Pods. Within the same namespace, applications typically call a Service by a name like `orders-db`; across namespaces, they can use `orders-db.data.svc.cluster.local`.

Different Service types have different discovery behaviors:

| Type | Discovery | What to understand |
| --- | --- | --- |
| ClusterIP | DNS usually points to the Service's ClusterIP | Connections to the ClusterIP are forwarded by the dataplane to appropriate endpoints |
| Headless (`clusterIP: None`) | DNS can return Pod endpoint IP addresses | Clients can see individual endpoints and must handle the address list |
| ExternalName | DNS CNAME to an external hostname | Kubernetes does not check the health of the target hostname |
| NodePort/LoadBalancer | Provides access from outside the cluster | Still requires ready backend endpoints and proper network configuration |

Service DNS can exist immediately after the Service object is created. EndpointSlices are updated by the controller when Pods match the selector and readiness state changes. If no Pod is Ready yet, the ClusterIP Service still exists, but it has no ready endpoints to forward requests to under normal behavior.

With a headless Service, DNS can publish Pod addresses according to the published endpoints. By default, readiness affects whether an endpoint is considered ready; `publishNotReadyAddresses: true` changes endpoint publication behavior to support certain discovery protocols, commonly seen with StatefulSets. Only enable it when clients know how to distinguish an initializing member from a member capable of serving.

### DNS caching and endpoint changes

A Service's DNS name is more stable than Pod IPs, but the underlying endpoints can change when Pods are recreated, scaled, or moved across nodes. Clients should not store fixed Pod IPs in long-term configuration. With a headless Service, clients must handle multiple addresses and update the list when DNS changes.

DNS caching can cause clients to continue using stale addresses for a period of time. Applications need connection timeouts, reconnects, and discovery refreshes according to an appropriate TTL. Do not assume that one successful DNS resolution means every returned address is currently serving.

## 4. Readiness is the signal that an application can serve

Readiness probes are executed by the kubelet, and their results help determine whether a Pod has `Ready=True`. The readiness endpoint is defined by the application; Kubernetes does not automatically know which database or broker is a required dependency.

Example of an API that requires a database to serve transaction requests:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: example.com/commerce/orders-api:1.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
```

The application can implement `/readyz` to check the listener, database connection pool state, and other necessary conditions. If the database is required for all core requests, readiness can return an error when the pool cannot serve. If the cache is only an optimization, losing the cache does not necessarily need to make the API NotReady.

### Readiness, liveness, and startup do not replace each other

| Probe | Question | On failure |
| --- | --- | --- |
| Startup | Has the application finished starting up? | Kubelet may terminate the container when the failure threshold is exceeded |
| Readiness | Can the Pod receive requests right now? | The Pod transitions to NotReady and its endpoint is removed from normal Services |
| Liveness | Is the process still alive and able to self-recover? | Kubelet terminates the container; the restart policy determines whether it restarts |

Do not make liveness depend directly on a database or external API. If the database loses connectivity for one minute, a liveness probe checking the database can cause all API Pods to restart simultaneously, creating a restart storm even though the processes could still reconnect on their own. Readiness is more appropriate for temporarily pausing traffic to Pods that cannot serve.

Readiness also does not replace application-level retries. A Pod may be Ready at the moment of the check and lose connectivity to a dependency immediately afterward. Every request still needs timeouts and connection error handling.

## 5. Init containers: waiting for conditions before application containers start

Init containers run sequentially and must complete successfully before application containers in the Pod start. An init container can be used to prepare files, validate configuration, or wait for a basic dependency to appear.

Example of waiting for DNS and the database port to become reachable:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-runner
spec:
  initContainers:
    - name: wait-for-db
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          host="orders-db.data.svc.cluster.local"
          port="5432"
          deadline=$(( $(date +%s) + 120 ))
          until nc -z "$host" "$port"; do
            if [ "$(date +%s)" -ge "$deadline" ]; then
              echo "database did not become reachable before timeout" >&2
              exit 1
            fi
            echo "database port is not reachable yet"
            sleep 3
          done
  containers:
    - name: report
      image: example.com/analytics/report:2.0
```

This example only checks the TCP port and stops waiting after a maximum of 120 seconds. An open port does not prove the database has finished recovery, can authenticate users, or is ready to execute queries. If deeper verification is needed, use a health endpoint or an appropriate database check command while bounding wait time and protecting credentials.

### When should init containers be used?

- Creating directories or setting file permissions needed before the application runs.
- Downloading small artifacts or validated configuration into a shared volume within the Pod.
- Waiting for a dependency with a simple bootstrap condition before running a finite task.
- Running a short preflight check with a clear deadline.

### Limitations of init containers

- An init container does not create dependency ordering between two Kubernetes controllers; it only delays application containers within the same Pod.
- If the dependency never becomes ready, the Pod remains stuck in the init state and does not run the main container.
- If both sides wait for each other, a deadlock can occur.
- An init container only runs during Pod initialization; it does not manage connections after the application has started.
- Waiting indefinitely hides configuration errors and keeps the Pod in a non-serving state with no deadline.

If using an init container to wait, include an overall timeout, clear logs, retries with backoff, and alerts when time runs out. The application must still handle dependency disconnections after startup.

## 6. Waiting for dependencies with scripts: checking the right condition

Different check types provide different depths of verification:

| Check | What does it prove? | What does it not prove? |
| --- | --- | --- |
| DNS lookup | The name can be resolved at the time of the check | Whether the endpoint accepts connections or handles requests |
| TCP connect | A process is accepting connections at the host/port | Whether protocol handshake, authentication, or queries succeed |
| HTTP health endpoint | The target application returns a health response per contract | Whether all business functions work |
| Database query | Credentials and a specific query operation succeed | Whether all transactions or replicas are healthy |
| End-to-end business check | A sample business flow works | Whether all data and all code paths are error-free |

Choose a check level proportional to the purpose. There is no need to run a real write transaction on every readiness probe; doing so can create junk data or load on the database. Use a lightweight health endpoint with clear semantics and bounded response time.

Example wait script with a deadline:

```sh
#!/bin/sh
set -eu

host="orders-db.data.svc.cluster.local"
port="5432"
deadline=$(( $(date +%s) + 120 ))
delay=2

while ! nc -z "$host" "$port"; do
  now=$(date +%s)
  if [ "$now" -ge "$deadline" ]; then
    echo "database did not become reachable before timeout" >&2
    exit 1
  fi
  echo "waiting for database endpoint"
  sleep "$delay"
  if [ "$delay" -lt 10 ]; then
    delay=$(( delay + 2 ))
  fi
done
```

This script uses a maximum wait time of 120 seconds and increases the sleep interval up to 10 seconds. In production, confirm the image contains `sh`, `date`, and `nc`, and consider jitter if multiple Pods might start simultaneously. A TCP wait script does not replace database protocol checks in the application.

## 7. Applications must retry dependencies throughout runtime

Init containers can help avoid starting too early, but dependencies can still lose connectivity later due to restarts, failover, network partitions, DNS updates, credential rotation, or overload. Therefore, the application client needs to handle reconnects and transient errors.

A resilient client typically has:

- **Connection timeout:** limits the time to establish a connection.
- **Request/read timeout:** limits the time waiting for a response.
- **Selective retries:** retries only errors that are likely transient.
- **Exponential backoff and jitter:** reduces retry frequency and prevents multiple clients from retrying simultaneously.
- **Retry budget:** limits the number of attempts or total retry time.
- **Circuit breaker:** temporarily stops sending requests when a dependency fails repeatedly, then probes in a controlled manner.
- **Connection pool recovery:** removes broken connections and creates new ones after failover.
- **Idempotency:** avoids duplicate side effects when write requests are resent.

### Which errors should be retried?

| Error | Typically appropriate behavior |
| --- | --- |
| TCP reset, connect timeout, transient DNS timeout | Retry with backoff and deadline |
| HTTP 429 or 503 | Respect `Retry-After` if present, bound retries, and reduce load |
| HTTP 5xx | Can retry if the request is safe and the error is likely transient |
| HTTP 400 or validation error | Do not retry the same request; fix the data or contract |
| HTTP 401 | Refresh token/credentials via a valid mechanism; do not loop indefinitely with the same credentials |
| HTTP 403 | Check permissions; retrying only helps if policy or identity changes |
| Database constraint violation | Usually do not retry the same data; handle business logic |
| Connection pool exhausted | Reduce concurrency, check for leaks, and bound connections; aggressive retries can worsen it |

Do not retry all errors using a single blanket rule. Retrying a write operation requires an idempotency key or transaction semantics to ensure a prior attempt did not partially succeed.

### Avoiding retry storms

If 100 Pods lose database connectivity at once and retry every second, the database can become overloaded even while recovering. Use backoff, jitter, connection limits, circuit breakers, and retry budgets to reduce pressure. Do not let both the liveness probe and the application trigger simultaneous restarts and reconnects.

## 8. Graceful degradation when optional dependencies are unavailable

Not every dependency needs to stop the entire application from serving. If a product recommendation service fails, the catalog API can return product data without recommendations. If the cache fails, the application can read from the database with an appropriate rate limit. If the analytics broker is unavailable, the application can write events to an outbox to send later.

Common patterns:

| Pattern | How it works | Risks to control |
| --- | --- | --- |
| Fallback | Use a default result or alternative data source | Data may be stale or less complete |
| Cache/stale data | Serve stored data while the dependency fails | Must bound staleness and protect sensitive data |
| Circuit breaker | Stop calling a failing dependency for a period, then retry | Misconfiguration can keep the circuit open too long or flap |
| Bulkhead | Isolate threads, connections, or concurrency per dependency | Must size pools and limits sufficiently to avoid blocking the main flow |
| Queue/outbox | Store work to process after the dependency recovers | Requires retention, idempotency, and backlog limits |
| Feature degradation | Disable secondary features while keeping core features | Must communicate status clearly to users and emit metrics |

Readiness should reflect a Pod's ability to perform its core function. If every optional dependency is included in readiness, a secondary outage can remove all replicas from the Service and take down core functions that still work.

## 9. Migrations and deployment-time dependencies

An application may need a new database schema before the new version runs. If migrations are executed by each API Pod on startup, multiple replicas may run migrations simultaneously or a new replica may break compatibility for the old version.

For critical migrations, consider a separate Job running before rollout or a controlled migration pipeline:

1. Back up and verify restore capability.
2. Run a backward-compatible migration step (expand): add new tables/columns/indexes or fields so the old version continues working.
3. Deploy the new application capable of reading/writing according to the new schema.
4. Shift traffic and verify.
5. After all old versions are removed, execute the contract step to drop the old schema.

A migration Job has `Complete`/`Failed` conditions and can limit retries and deadlines. However, migrations must be idempotent or use a version/lock table to prevent duplicate execution. Do not rely solely on `kubectl apply` order to guarantee a migration completes before API Pods start.

If using a Helm hook or pipeline stage to run migrations before rollout, that is orchestration by the deployment tool. You must check that the Job succeeded and handle rollbacks; a Kubernetes Deployment by itself does not wait for an unreferenced Job.

## 10. StatefulSets and Pod creation order

StatefulSet has `podManagementPolicy` to control how Pods are created and deleted:

- `OrderedReady` is the default: creates Pods in ordinal order and waits for the previous Pod to become Ready before continuing; when scaling down, deletes in reverse order.
- `Parallel`: creates or deletes Pods in parallel without waiting for each Pod to become Ready in order.

This ordering manages Pods within the same StatefulSet. It does not create dependency ordering between a StatefulSet and another Deployment, Service, ConfigMap, or database. It can also cause a deadlock if `db-0`'s readiness waits for peer `db-1`, which has not been created yet due to the `OrderedReady` policy. For clustered applications whose members must appear together to bootstrap, choose management and readiness settings that match the application protocol.

A headless Service is commonly used with StatefulSets to provide stable DNS by ordinal. If members must discover each other before becoming Ready, `publishNotReadyAddresses` can be considered, but the application must determine on its own which members have actually joined the cluster.

## 11. ConfigMaps, Secrets, and configuration dependencies

Applications often depend on endpoints, usernames, passwords, CA certificates, or feature flags. Kubernetes can provide these values via ConfigMaps and Secrets, but the objects must exist in the right namespace and contain the keys referenced by the Pod.

| Method of injecting configuration into a Pod | Behavior when the object changes |
| --- | --- |
| Environment variable | Values are captured when the container starts; requires restart/rollout to pick up new values |
| ConfigMap/Secret volume | Kubelet updates contents via eventual consistency; the application must re-read files or reload |
| Volume mount via `subPath` | Does not receive automatic updates like standard volume projections |

If a Secret is missing, a Pod may fail to start or containers may not receive required data. If a password has rotated while the application still uses an old environment variable, a Pod restart or proper reload mechanism is required. Do not log Secret values while troubleshooting.

Credential rotation is also a dependency change. Systems should have a transition window when possible, allowing the new credential version to be loaded and verified before revoking the old value.

## 12. Dependency failures and cascading impact

A shared dependency can affect multiple workloads at once. For example, a slow database causes API requests to time out; API retries send even more requests to the database; readiness turns false, concentrating traffic onto remaining replicas; HPA may spin up more Pods, each opening a new connection pool. All of this can overload the database even further.

To reduce propagation:

- Set timeouts shorter than external callers' deadlines.
- Bound retries and use backoff/jitter.
- Bound connection pool size across the maximum total replicas.
- Use circuit breakers and bulkheads for high-risk dependencies.
- Do not scale indefinitely when the dependency is the bottleneck.
- Distinguish required vs. optional dependency failures in readiness.
- Alert on latency, error rate, saturation, and backlog—not just Pod Ready status.
- Prepare failover runbooks for databases, brokers, DNS, and storage.

HPA increasing Pod count does not automatically increase database or external API capacity. If each Pod opens 20 connections and HPA scales from 3 to 30 replicas, the database may receive up to 600 connections from this application. Set `maxReplicas`, pool sizes, and concurrency limits according to dependency capacity.

## 13. Diagnosing when an application starts before its dependency

When a Pod is running but cannot connect to a dependency, inspect from configuration through the network path to application state.

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Pod `Running` but API returns 503 | Dependency not ready or readiness endpoint reports NotReady | Check Pod conditions, readiness events, and application logs |
| DNS `NXDOMAIN` | Wrong Service name/namespace, Service does not exist, or DNS record not yet created | Check Service, namespace, and CoreDNS |
| DNS resolves but connect times out | No endpoints, network policy, route, or dependency not listening | Check EndpointSlice, NetworkPolicy, Pod/Service ports, and target logs |
| Service exists but has no endpoints | Selector does not match Pods or Pods are not Ready | `kubectl describe service`; check labels and EndpointSlice conditions |
| Init container waits indefinitely | Dependency never becomes ready, wrong name/port, or missing timeout | `kubectl describe pod`; inspect init container logs and events |
| TCP connect succeeds but query fails | Database has not finished recovery, bad auth, or schema not ready | Check protocol-level health/query, credentials, and database logs |
| Application works after restart but fails later | Poor runtime reconnect, DNS refresh, or connection pool recovery | Check retries, timeouts, pool, DNS cache, and dependency failover |
| Multiple Pods restart together on DB disconnect | Liveness depends on database or retry/reconnect storm | Check liveness config, restart count, retry rate, and connection count |
| Migration Job Complete but API still hits schema errors | Incompatible migration, wrong database/schema, or app version mismatch | Check migration version, connection target, and compatibility |

Observation commands:

```bash
# View Services, Pods, and EndpointSlices
kubectl get services,pods -n data -o wide
kubectl get endpointslices -l kubernetes.io/service-name=orders-db -n data -o yaml

# View Pod and init container details
kubectl describe pod <pod-name> -n commerce
kubectl logs <pod-name> -c wait-for-db -n commerce
kubectl logs <pod-name> -c api -n commerce

# Check DNS from a debug Pod with appropriate tools
kubectl exec -n commerce <pod-name> -- nslookup orders-db.data.svc.cluster.local

# Check rollout and migration Job
kubectl rollout status deployment/orders-api -n commerce
kubectl get jobs,pods -n data
kubectl describe job orders-schema-migration -n data

# View recent events
kubectl get events -n commerce --sort-by=.metadata.creationTimestamp
kubectl get events -n data --sort-by=.metadata.creationTimestamp
```

The `kubectl exec` command requires `nslookup` in the image; many minimal production images lack a shell or DNS utilities. In that case, use an approved debug Pod in the same network context and remove it after verification. Avoid dumping Secrets or printing credentials to terminal logs.

## 14. Process for designing resilient dependencies

For each dependency, document the following items in operational documentation:

1. **Owner and endpoint:** owning team, DNS name, port, protocol, and namespace.
2. **Criticality:** hard, soft, startup-only, or runtime dependency.
3. **Readiness conditions:** which DNS, TCP, health endpoint, query, or business condition must be met.
4. **Startup behavior:** whether an init container or startup probe is needed, or application self-retry suffices.
5. **Runtime behavior:** timeouts, retryable errors, backoff, jitter, retry budget, and circuit breaker.
6. **Readiness policy:** when the dependency is lost, which core functions cannot be served and should the Pod become NotReady?
7. **Degraded mode:** is there caching, fallback, queuing, or read-only mode?
8. **Capacity:** connection pool, concurrency, max replicas, and dependency quotas.
9. **Recovery:** reconnect, DNS refresh, credential refresh, failover, and recovery verification.
10. **Observability:** metrics, logs, traces, alerts, and runbooks.

### Pre-deployment checklist

- Service and DNS names have the correct namespace, port, and selector.
- Secrets/ConfigMaps exist and contain the expected keys.
- Dependencies have appropriate health checks or verification conditions.
- Init containers (if used) have timeouts and do not create dependency cycles.
- Readiness reflects core serving capability; liveness does not arbitrarily depend on external systems.
- Applications implement timeouts, retries/backoff, and reconnect handling when runtime dependencies drop.
- Write operations have idempotency or transaction semantics.
- HPA/`maxReplicas` and connection pools do not exceed dependency capacity.
- Migrations have a compatibility process and are verified before rollout.
- Dependency unavailability, restarts, DNS changes, and failover have been tested in an appropriate environment.

## 15. Common misconceptions

- **Creating the database object before the API means the API will wait for the database:** incorrect. `kubectl apply` does not guarantee that a dependency workload is Ready before a dependent workload starts.
- **Database Pod `Running` means queries work:** incorrect. The database may still be recovering, not accepting authentication yet, or not finished bootstrapping.
- **A Service having a ClusterIP means healthy backends exist:** incorrect. A Service can exist while its EndpointSlice has no Ready endpoints.
- **Successful DNS resolution means the dependency works:** incorrect. DNS only provides address information; connectivity and protocol health must be checked separately.
- **Init containers solve all dependencies:** incorrect. They only block startup of containers in the same Pod and do not handle runtime outages.
- **Waiting once at startup is enough:** insufficient. A dependency can lose connectivity at any time after the application becomes Ready.
- **Failing readiness restarts the application:** incorrect. Readiness removes the endpoint from normal traffic; liveness/startup probes are what can cause kubelet to terminate a container.
- **Every dependency must be in readiness:** incorrect. Optional dependencies can be handled via fallback or degraded mode.
- **Continuous retries help a dependency recover faster:** incorrect. A retry storm can further overload a failing system.
- **HPA increasing replicas increases total system capacity:** incorrect if a database, broker, or external API is the bottleneck.
- **A CronJob/Job migration listed earlier in the same apply file is guaranteed to finish before the Deployment:** incorrect. Orchestration must wait for the Job's `Complete` status in the pipeline or deployment mechanism.
- **StatefulSet `OrderedReady` controls the order of all dependencies:** incorrect. It only controls Pod ordering within that same StatefulSet.

## Self-check

**Scenario 1:** A manifest creates a database Service and an API Deployment in the same `kubectl apply`. Why can the API still start before the database accepts queries? Distinguish resource exists, Pod `Running`, and dependency ready.

**Scenario 2:** DNS for `orders-db.data.svc.cluster.local` resolves successfully, but the API gets a connect timeout. Which layers should be checked next?

**Scenario 3:** A Pod has an init container waiting for the database. The database only transitions to Ready after connecting to the API to register a schema; the API in turn waits for the database. What is wrong with this dependency cycle and how should it be redesigned?

**Scenario 4:** The cache loses connectivity, but the API can still read from the database. Should readiness fail? Explain in terms of hard/soft dependencies.

**Scenario 5:** A database failover resets existing connections. Why does an init container not help the running application? What runtime mechanisms are needed?

**Scenario 6:** HPA scales the API from 5 to 25 replicas, and each Pod opens 15 database connections. What risks may arise and what needs to be bounded?

**Scenario 7:** A migration Job completes (`Complete`), yet the API rollout still fails due to schema issues. What conditions must be verified before considering a migration ready for the new version?

Suggested answers:

1. The API server only persists objects; controllers and kubelet process them asynchronously. The database Service can exist before the Pod, and the Pod can be `Running` while the database is still recovering. The API needs readiness and retries based on whether the database actually accepts connections and queries.
2. Check the Service selector, EndpointSlice, Pod Ready status, `targetPort`, NetworkPolicy, CNI/routes, database listener, and protocol handshake. DNS only confirms the name can be resolved.
3. This is a dependency cycle that can deadlock. Decouple schema bootstrap from readiness by using an independent migration Job or a one-way bootstrap process; the API should not wait for database readiness based on a condition that depends back on the API.
4. If the cache is a soft dependency and the API can serve using the database, it is not necessary to make the Pod NotReady. Use a fallback, rate-limit database load, and monitor cache status separately.
5. Init containers only run before application containers start. Applications need connection timeouts, retries with backoff/jitter, pool recovery, DNS refresh, and transaction/idempotency handling after failover.
6. Up to 375 connections can be opened from the API, exceeding database limits. Bound `maxReplicas`, pool size, and concurrency, and use connection pooling/proxies if appropriate; verify database capacity before scaling.
7. Verify that the migration ran against the right database/schema, the version was recorded, no incomplete transactions remain, the schema is backward-compatible with running versions, and the new application can execute required queries.

Good dependency design does not rely on object creation order. Define real readiness conditions, let applications check and connect in a bounded way, and maintain resilience throughout runtime. Init containers and probes support the startup phase; timeouts, retries, circuit breakers, fallbacks, and observability keep applications operating when dependencies change or suffer disruptions.
