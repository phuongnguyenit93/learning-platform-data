# Designing Startup When a Database or Dependent Service Is Not Ready

## Why should applications not assume dependencies are always ready?

An application typically depends on a database, cache, message broker, authentication service, internal APIs, or storage systems. When a Pod is created, these components may not have finished starting, may be recovering from an incident, rolling out, or temporarily unreachable.

In Kubernetes, having a Pod scheduled and its container running does not mean every service the application needs is ready. Deployments for the API, database, and message broker are usually managed by independent controllers. Kubernetes does not start them in business-dependency order by default. The application may be created before the database; DNS may already resolve the Service name while the database is not yet accepting connections; or the Service may exist with no Ready endpoints.

If an application exits immediately when a database connection fails, the kubelet may repeatedly restart the container. That creates a restart loop while the database is recovering and slows down startup across the whole system. If the application still reports Ready even though it cannot handle requests requiring the database, the Service may send traffic to a failing Pod.

Good design must distinguish **process started**, **application able to accept requests**, and **dependencies operating**. Applications should have a way to retry connections, report readiness accurately according to serving capability, and handle dependency failures after they are already running.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to design workload startup lifecycles when a database or dependent service is not ready, coordinate application retries with Kubernetes probes, and diagnose DNS, Service, network, authentication, or dependency state errors.

## Distinguishing dependency states

Do not lump every "cannot connect" situation into the same error. A dependency can be in several states:

- **Not yet created:** The Service or database workload does not exist yet.
- **Starting up:** The Pod is running, but the database is replaying logs, opening files, or recovering data.
- **No Ready endpoints:** The Service exists, but target Pods have not reached readiness.
- **Endpoint exists but not serving:** The port is open, but the application has not finished initializing or is not accepting queries yet.
- **Temporarily disrupted:** Node, network, DNS, storage, or service is transitioning states.
- **Misconfigured or incompatible:** Wrong hostname, missing Secret, incorrect password, expired certificate, un-upgraded schema, or incompatible protocol.

These states require different handling. Timeout or connection refused errors may be transient and suited to retries. Wrong credentials or hostnames usually will not resolve by waiting; the application needs to report clear configuration errors so operators can fix them.

A successful TCP connection also does not prove a dependency is ready in business terms. A database may accept TCP connections while rejecting logins, lacking a schema, or operating in read-only mode. Health checks must reflect the exact level of capability the application requires.

## Kubernetes does not guarantee startup order between Deployments

Each Deployment has its own controller. When applying manifests for multiple Deployments, Kubernetes does not automatically infer that the database must be Ready before the API, or that the message broker must work before the worker. YAML file order, resource order in a single apply command, or Pod creation order is not a dependency readiness contract.

~~~mermaid
flowchart TD
    Apply[Apply manifests] --> DB[Database Deployment]
    Apply --> API[API Deployment]
    Apply --> Worker[Worker Deployment]
    DB --> DBPod[Database Pod starts]
    API --> APIPod[API Pod starts]
    Worker --> WorkerPod[Worker Pod starts]
    DBPod --> DBReady[Database Ready]
    APIPod --> APICheck[API checks dependency]
    WorkerPod --> WorkerCheck[Worker checks broker/database]
    DBReady --> APICheck
    DBReady --> WorkerCheck
~~~

Pods can be created and started in parallel. The application must handle unready dependencies on its own, through reconnection logic, readiness, and, if needed, a bounded wait step.

Even when the database is Ready before the API, the dependency can still lose connectivity later. Therefore, a single successful check before startup does not replace recovery mechanisms throughout the application lifecycle.

## Preferred design: keep the process running, retry dependencies, and reflect serving ability in readiness

For most services, the flexible approach is to let the application process start, load configuration, and begin attempting dependency connections in the background. When a required dependency is not ready, the application stays unready and keeps retrying. Once connections and required initialization steps succeed, readiness transitions to passing.

This flow keeps containers from restarting just because a database starts slowly:

1. The process reads configuration, validates required values, and opens health endpoints.
2. The connection manager attempts to connect to the database or dependent service.
3. On transient errors, the application waits and retries according to a backoff policy.
4. Readiness returns an unready state while required dependencies are unmet.
5. Once dependencies work and initialization completes, readiness switches to ready.
6. If a dependency is disrupted later, the application handles reconnects and updates readiness per the serving contract.

~~~mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Connecting: Load config and open health endpoints
    Connecting --> Waiting: Dependency not ready
    Waiting --> Connecting: Retry after backoff
    Connecting --> Ready: Connection and initialization succeeded
    Ready --> Degraded: Required dependency disrupted
    Degraded --> Ready: Reconnect and recovery succeeded
    Starting --> Failed: Invalid config or unrecoverable error
    Connecting --> Failed: Permanent error requiring intervention
~~~

Specific implementation depends on the application. Some frameworks create connection pools in the background; others need to defer consumer registration or module initialization. What matters is that the application does not report Ready before it can perform the functions that the Service routes to it.

### Retries with backoff and jitter

Do not retry connections continuously in a loop with no wait interval. If dozens of Pods start together and the database is not ready, they can simultaneously generate a surge of connections in a short period. This is the thundering herd phenomenon.

A retry policy typically includes:

- **Per-attempt connection timeout:** limits how long a single attempt waits.
- **Exponential backoff:** increases wait time after each failure.
- **Jitter:** adds randomness so Pods do not retry at the exact same moment.
- **Maximum backoff cap:** avoids waiting too long between attempts.
- **Error classification:** retries transient errors; reports clear errors for misconfigurations or unrecoverable failures.
- **Connection budget:** limits concurrent connections and reconnect rates.

Example pseudocode:

~~~text
delay = initialDelay
while application_is_running:
    try:
        connection = connect(timeout=connectionTimeout)
        validate_required_database_state(connection)
        mark_dependency_ready()
        maintain_connection_pool()
    catch transient_error:
        mark_dependency_not_ready()
        sleep(delay + random_jitter())
        delay = min(delay * 2, maximumDelay)
    catch permanent_configuration_error:
        report_configuration_error()
        stop_or_wait_for_operator_action()
~~~

This is an illustrative model, not runnable code. Applications need to classify errors according to their specific drivers and dependencies. When connectivity recovers, reset the backoff so future disruptions do not inherit an overly long wait time.

Not every dependency should make an application unready. If a cache is only a performance optimization and the application can work when the cache is absent, the application can continue serving in degraded mode. If a database stores mandatory transaction state, readiness generally needs to reflect the inability to handle requests requiring that database.

## Distinguishing startup, liveness, and readiness when dependencies fail

Kubernetes probes check containers for distinct purposes. Misusing probes can turn a dependency incident into a restart loop.

| Probe | Goal | Handling unready dependencies |
| --- | --- | --- |
| Startup | Confirm the application has finished its startup phase | Can reflect required initialization steps if the app cannot finish startup without a dependency; set an appropriate budget |
| Liveness | Determine whether the process is still alive and able to self-recover | Usually should not fail merely because a database or external API is temporarily unreachable |
| Readiness | Determine whether the Pod can accept requests per the serving contract | Should fail when a required dependency prevents the application from processing requests |

In a model where the application starts independently and retries in the background, the startup probe can check that the process and internal components have initialized; readiness checks serving ability; liveness checks internal health where a restart actually helps.

If the application cannot open its listener or complete startup steps before a required dependency is available, the startup probe can check that condition. In that case, `failureThreshold` and `periodSeconds` must allow a reasonable recovery window. Avoid setting liveness too early so it does not restart the container while the startup probe is still waiting.

Example Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: commerce
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      containers:
        - name: api
          image: registry.example.com/commerce/order-api:v3.2.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: DATABASE_HOST
              value: postgres.data.svc.cluster.local
            - name: DATABASE_PORT
              value: "5432"
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 60
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
~~~

In this example, the application exposes three separate endpoints. The `/startup` path reflects that internal initialization is complete; `/live` reflects that the process is still healthy; `/ready` only returns success when the API can handle requests requiring the database. The application continues retrying connections in the background while readiness is failing.

The startup budget in this example is approximately 300 seconds based on the configured period and threshold. If the application starts independently of the database, there is no need to prolong startup just to wait for the database; readiness can keep the Pod out of the Service until the dependency is ready.

Liveness should not query the database on every check. If the database is overloaded or under maintenance, all API Pods could be restarted simultaneously, losing connection pools, creating additional startup load, and making it harder for the database to recover.

## When should init containers be used to wait for a dependency?

Init containers run before application containers in the same Pod. They are useful when there is a genuine prerequisite that must complete before the application starts, such as downloading a required artifact or waiting for a checkable endpoint.

An init container can wait for the database to open its port and accept connections before the application container starts. However, this is a startup-time wait step and does not guarantee the database will remain available afterward. The application must still implement retries and disconnect handling at runtime.

The following example uses a PostgreSQL client image with the `pg_isready` tool. This image should be selected and version-controlled in real environments:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-api
  namespace: analytics
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-api
  template:
    metadata:
      labels:
        app: report-api
    spec:
      initContainers:
        - name: wait-for-database
          image: postgres:16
          command:
            - /bin/sh
            - -c
            - |
              attempts=0
              until pg_isready -h postgres.data.svc.cluster.local -p 5432 -t 2; do
                attempts=$((attempts + 1))
                if [ "$attempts" -ge 60 ]; then
                  echo "Database did not become ready within the wait window"
                  exit 1
                fi
                sleep 5
              done
      containers:
        - name: api
          image: registry.example.com/analytics/report-api:v1.4.0
          ports:
            - name: http
              containerPort: 8080
~~~

The init container tries up to 60 times, 5 seconds apart, with a short connection timeout. If attempts are exhausted, the init container exits with an error and the Pod does not start the application container. Kubelet may retry the init container according to the Pod lifecycle; therefore, the limit in the script applies per run, not as an overall Pod deadline.

The `pg_isready` tool confirms PostgreSQL is accepting connections at the server level, but does not prove application credentials are correct, the database/schema is ready, or business queries succeed. Authentication and schema must be verified at the appropriate step.

Init containers have limitations to consider:

- The Pod cannot become Ready until the init container completes.
- If the dependency never becomes ready, the rollout can be blocked.
- Waiting successfully once does not protect the application against dependency failures that occur later.
- DNS configuration, NetworkPolicies, and the init container's client image must also work.
- New Pods may wait together and generate load on the dependency right as it recovers.

Only use an init container when waiting before running the application is truly necessary. If the application can start and retry in the background, the readiness model is usually more flexible.

## Do not run database migrations concurrently from every replica

A common form of dependency is the database schema. The new application version requires new columns or tables, but the existing database has not been migrated yet. If every replica runs migrations on startup, lock contention, duplicate execution, or unpredictable rollouts can occur.

Migrations should be separated into a distinct deployment step, typically a Job controlled by a pipeline or release process:

1. Verify the database is ready and migration credentials are valid.
2. Run a migration Job with the minimum required privileges.
3. The migration uses locks or serialization mechanisms to prevent concurrent runs.
4. Check the result and schema version.
5. Deploy the application version requiring the new schema only after the migration completes.
6. Maintain backward compatibility during the rollout if old and new versions may run concurrently.

Illustrative migration Job example:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: order-schema-migration
  namespace: commerce
spec:
  backoffLimit: 2
  activeDeadlineSeconds: 600
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: migrate
          image: registry.example.com/commerce/order-api:v3.2.0
          command:
            - /app/migrate
          env:
            - name: DATABASE_HOST
              value: postgres.data.svc.cluster.local
            - name: DATABASE_PORT
              value: "5432"
~~~

This example only illustrates a migration Job. In production, provide credentials via a Secret or secret manager, restrict database privileges, and configure connections, logging, and migration locking. Do not put passwords directly in manifests.

For major schema changes, the **expand-and-contract** pattern enables safe rollouts: add new structures compatible with the old version, deploy an application able to use both structures, migrate data, and only remove the old structures in a later release. Do not deploy breaking migrations while old replicas are still serving.

## Service discovery and dependency readiness

Applications should connect to a stable Service name rather than Pod IP addresses. For example, `postgres.data.svc.cluster.local` is the fully qualified DNS name for the `postgres` Service in the `data` namespace under the commonly used default cluster domain. Clusters may configure a different domain.

However, three things must be distinguished:

1. **DNS resolves:** The Service name has an appropriate record.
2. **Service has endpoints:** The EndpointSlice reflects selected target Pods and endpoint status.
3. **Dependency is business-ready:** The database or service is actually accepting and processing required requests.

Successful DNS resolution does not mean the database is ready. A ClusterIP Service can exist when its EndpointSlice has no Ready endpoints. A TCP port can be open while login or queries still fail.

When inspecting a dependency, verify the name, namespace, port, protocol, selector, endpoints, NetworkPolicy, TLS, and credentials. Do not use fixed Pod IPs because Pods can be replaced and receive new addresses.

## Required dependencies vs. optional dependencies

Not all dependencies have the same importance. Applications should classify them before deciding readiness behavior.

| Dependency type | Example | Appropriate startup behavior |
| --- | --- | --- |
| Required to serve core functionality | Transaction database, mandatory authentication service | Controlled retries; readiness stays failing until core functionality works |
| Important but degradable | Cache, auxiliary search index | Start in degraded mode if the application has a safe fallback; monitor and recover in the background |
| Optional or single-feature only | Recommendation service, asynchronous analytics | Do not block the entire application; disable or degrade only the dependent feature |
| Needed only during a deployment step | Schema migration, seed data | Run via a Job or separate release process; do not let every replica run it |

If the cache is unavailable but the application can read directly from the database, readiness can remain passing while monitoring the cache miss rate. If the transactional database is unreachable and the API cannot write orders, API readiness should generally fail so the Service stops routing new requests to that Pod.

For applications where only a few endpoints depend on an optional service, Pod-wide readiness should reflect the contract of the whole Service. If fine-grained feature-level control is needed, use metrics or separate health endpoints; avoid marking the entire Pod NotReady just because an auxiliary feature is down while core functions still serve properly.

## Avoiding startup dependency cycles

Another design flaw is services waiting on each other:

- API A only starts when API B is Ready.
- API B only starts when API A is Ready.

Neither Pod can reach readiness, even though both processes may be running normally. This creates a startup-level deadlock.

Determine whether a dependency is truly required for the process to start or only needed when processing a specific request type. Some principles:

- Avoid having two services wait on each other's readiness before opening listeners.
- Start minimal foundational components first, then connect to dependencies asynchronously.
- Use queues or events to decouple initialization steps that do not need to be synchronous.
- Set timeouts and retries on all network connections.
- Expose a clear degraded state instead of waiting indefinitely without observability signals.
- Design readiness around serving capability, not a list of every service the application ever calls.

A clear dependency graph helps determine migration, bootstrap, and release order. However, a graph does not eliminate the need for retries because dependencies can be disrupted at any time after the system is running.

## Rollout when a dependency is not ready

Readiness directly affects Deployment rollouts. New Pods that are not Ready will not count as available replicas and will not receive normal traffic through the Service. The Deployment controller waits according to the rollout strategy, `maxSurge`, `maxUnavailable`, and `progressDeadlineSeconds`.

If the database is not ready, all new Pods may remain NotReady. The rollout may make no progress and eventually report `ProgressDeadlineExceeded`. That alone does not prove the new image is broken; inspect dependencies, events, and application logs.

Deployment principles:

- Ensure required dependencies and schemas are ready before rolling out an application version that depends on them.
- Use readiness to prevent new Pods from receiving requests before they can serve.
- Choose `maxUnavailable` and `maxSurge` appropriately to preserve sufficient capacity while new Pods wait for dependencies.
- Set `progressDeadlineSeconds` long enough for reasonable startup and recovery, while still detecting stuck rollouts.
- Keep schemas compatible with the old version during the rollout.
- Monitor Ready Pod counts, EndpointSlices, and request error rates throughout deployment.

Commands to monitor rollout:

~~~bash
kubectl rollout status deployment/order-api -n commerce
kubectl rollout history deployment/order-api -n commerce
kubectl get pods -n commerce -o wide
kubectl get endpointslices -n commerce -l kubernetes.io/service-name=order-api
~~~

If a rollout is blocked, do not immediately increase timeouts or delete Pods. First identify which dependency the application is waiting on and whether the issue lies in DNS, networking, authentication, database recovery, or schema.

## Diagnosing an application that fails to start

Investigating layer by layer helps avoid changing multiple configurations at once:

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `CrashLoopBackOff` when database is not up | Application exits immediately on connection error or startup/liveness is too strict | Check previous logs, exit code, retry logic, and probes |
| Pod `Running` but `NotReady` | Readiness is waiting on a dependency or endpoint fails | Describe Pod, check app logs, health endpoint, and conditions |
| Could not resolve host | Wrong DNS, Service name, or namespace | Check Service, DNS config, and resolution from Pod |
| Connection refused | Service has no backend, Pod is not listening, or wrong port | Check Service, EndpointSlice, `targetPort`, and container port |
| Timeout | NetworkPolicy, route, firewall, overloaded dependency, or packet loss | Check ingress/egress policies, network path, and metrics |
| 401 or password authentication failed | Wrong credentials, stale Secret, or missing database permissions | Check Secret reference, rotation, and database roles |
| TLS certificate error | Incorrect CA, hostname, SAN, or certificate expiration | Check trust bundle and TLS configuration |
| Connection succeeds but queries fail | Unmigrated schema, read-only database, or missing permissions | Check schema version, roles, and database state |
| Rollout `ProgressDeadlineExceeded` | New Pods fail to reach Ready or rollout is blocked | Check rollout status, events, probes, and dependency graph |

Useful commands:

~~~bash
# Check Pods, events, and logs
kubectl get pods -n commerce -o wide
kubectl describe pod <pod-name> -n commerce
kubectl logs <pod-name> -n commerce -c api
kubectl logs <pod-name> -n commerce -c api --previous
kubectl get events -n commerce --sort-by=.lastTimestamp

# Check Service and EndpointSlice of the dependency
kubectl get svc -n data
kubectl get endpointslices -n data
kubectl describe svc postgres -n data

# Check NetworkPolicies and rollout
kubectl get networkpolicy -A
kubectl rollout status deployment/order-api -n commerce
kubectl describe deployment order-api -n commerce
~~~

If the container has the appropriate tools, test DNS resolution and port reachability directly from the Pod:

~~~bash
kubectl exec -n commerce <pod-name> -- nslookup postgres.data.svc.cluster.local
kubectl exec -n commerce <pod-name> -- nc -vz postgres.data.svc.cluster.local 5432
~~~

Not every production image contains `nslookup` or `nc`. An organization-approved debug Pod in the same namespace can be used, but apply the appropriate NetworkPolicy and ServiceAccount so results reflect the application's actual network path.

## Design checklist before deploying an application to the cluster

1. List required dependencies, optional dependencies, and deployment-step-only dependencies.
2. Define conditions for considering a process started and conditions for considering the application Ready.
3. Design retries with timeouts, exponential backoff, jitter, and connection limits.
4. Separate transient errors from configuration or unrecoverable errors.
5. Do not let liveness fail solely because an external dependency is temporarily disconnected.
6. Use readiness to prevent traffic from reaching Pods unable to serve core functionality.
7. Only use init containers when a prerequisite is needed before running the application; runtime reconnects are still required.
8. Separate schema migrations into a controlled Job or release step; avoid having every replica run migrations together.
9. Use stable Service DNS, and verify EndpointSlices, ports, NetworkPolicies, and TLS.
10. Test slow database startup, post-startup disconnections, invalid credentials, and dependency recovery.
11. Monitor logs, connection metrics, retry counts, readiness, rollouts, and business errors.
12. Rehearse rollouts when dependencies are unavailable and verify the application recovers when dependencies return.

Applications in Kubernetes must treat dependencies as components that can become slow, disrupted, or change state at any time. Retries help applications restore connections; readiness prevents Pods from receiving traffic when unable to serve; liveness should only trigger restarts when the process genuinely needs restarting. Init containers and migration Jobs support controlled prerequisites, but do not replace runtime reconnection capabilities. Designing these mechanisms together keeps rollouts stable and reduces cascading incidents when a database or dependent service is not ready.
