# Monitoring Health Endpoints and Critical Dependencies

## Learning Objectives

After this lesson, you will be able to:

- Distinguish between liveness, readiness, and startup probes.
- Identify the built-in health endpoints in the new Backstage backend.
- Configure Kubernetes probes for Backstage.
- Classify dependencies by criticality to request serving.
- Design health checks for PostgreSQL, caches, identity providers, SCMs, and CI/CD services.
- Customize the Root Health Service when custom dependency evaluation is needed.
- Prevent health checks from becoming a source of load or triggering cascading restarts.
- Monitor metrics, traces, and structured logs with OpenTelemetry.
- Set up alerts and runbooks to handle dependency failures.

## 1. Why Monitor Health Endpoints?

Backstage is a developer portal connecting many systems: Software Catalog, PostgreSQL, identity providers, Git providers, CI/CD, container registries, object storage, and internal plugins. An instance may still have its Node.js process running while several capabilities can no longer serve users.

For example:

- The backend process is alive but cannot connect to PostgreSQL.
- Catalog still accepts requests, but the ingestion queue has a backlog.
- Entity pages open, but TechDocs fails to load from object storage.
- The CI/CD plugin returns errors because an API token expired.
- New sign-ins fail because the identity provider is unresponsive.
- A slow dependency exhausts the connection pool, causing other requests to time out.

Health endpoints tell the orchestrator whether an instance can accept traffic or needs to be restarted. Monitoring adds information on dependencies, latency, errors, and backlogs so operators can find the root cause.

In **DEVOPS_BACKSTAGE**, you must monitor both the health of the portal itself and its DevOps integrations. An endpoint returning HTTP 200 does not mean every capability of the developer portal is healthy.

## 2. Distinguishing Liveness, Readiness, and Startup

The three probe types serve different purposes:

| Probe | Question | When it fails |
| --- | --- | --- |
| Liveness | Is the process still running and not severely wedged? | The orchestrator may restart the container |
| Readiness | Can the instance currently accept new requests? | The orchestrator stops sending traffic to the instance |
| Startup | Has the application finished starting up? | The orchestrator keeps waiting; liveness/readiness are not yet applied |

### 2.1. Liveness

Liveness reflects whether the process is alive. The endpoint should check local, fast, and stable conditions such as:

- The HTTP server is still responding.
- The event loop is not blocked to the point of being unable to process requests.
- The backend has not entered a shutdown state.

Do not make liveness depend directly on PostgreSQL, Git providers, or CI/CD APIs. If PostgreSQL temporarily loses connectivity, restarting all Backstage replicas rarely fixes the cause; on the contrary, repeated restarts can slow recovery.

### 2.2. Readiness

Readiness indicates whether an instance can accept traffic. It can evaluate dependencies truly required to serve core requests.

For example:

- PostgreSQL is a mandatory dependency for a backend that reads/writes data.
- An identity provider may be needed for new logins, but does not necessarily need to stop the entire portal from accepting requests if existing sessions still work.
- A Git provider can affect Catalog refresh or source reading, but does not necessarily stop already-cached Catalog pages from serving.
- A CI/CD API failure may degrade the deployment plugin while Catalog and TechDocs plugins continue operating.

Therefore, clearly identify which dependencies genuinely prevent an instance from serving core requests. If an integration affects only one plugin, expose a degraded status for that plugin instead of marking the entire backend not ready.

### 2.3. Startup

Startup probes give applications with long initialization times room to start without being restarted prematurely by the liveness probe. Until the startup probe succeeds, Kubernetes does not run readiness and liveness probes for that container.

With Backstage, you can use the liveness endpoint as the startup probe because the goal is to wait for the HTTP backend to start responding. Once startup succeeds, readiness determines when the instance can accept traffic.

## 3. Built-in Health Endpoints in Backstage

With the New Backend System starting from Backstage v1.29.0, the Root Health Service provides two endpoints on the root HTTP router:

| Endpoint | Purpose |
| --- | --- |
| `/.backstage/health/v1/readiness` | Check whether the backend is ready to serve traffic |
| `/.backstage/health/v1/liveness` | Check whether the backend process is still alive |

Example calls:

~~~bash
curl -i http://localhost:7007/.backstage/health/v1/readiness
curl -i http://localhost:7007/.backstage/health/v1/liveness
~~~

The Root Health Service returns an HTTP status and JSON payload according to the active implementation. By default, the root HTTP router exposes these routes. You can swap the implementation by providing a service factory for `coreServices.rootHealth`. [Root Health Service](https://backstage.io/docs/backend-system/core-services/root-health/)

**Do not assume the default endpoints automatically check every external system.** They reflect the state of backend services according to the Root Health Service implementation. If your organization needs to check a specific dependency such as a database or cache, configure an appropriate health service or create a dedicated dependency health endpoint.

### 3.1. Distinguishing Backend Versions

| Backend | Health check approach |
| --- | --- |
| New Backend from v1.29.0 | Uses Root Health Service with readiness/liveness endpoints |
| New Backend before v1.29.0 | May need to register custom health check routes |
| Legacy Backend | May use `/healthcheck` or an application-defined route |

Do not copy legacy backend endpoints into a new application without checking the version and backend system. [Observability — Health Checks](https://backstage.io/docs/plugins/observability/)

## 4. Configuring Kubernetes Probes

Example deployment for the Backstage New Backend:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage
spec:
  replicas: 3
  selector:
    matchLabels:
      app: backstage
  template:
    metadata:
      labels:
        app: backstage
    spec:
      containers:
        - name: backstage
          image: registry.example.internal/platform/backstage:1.0.0
          ports:
            - name: http
              containerPort: 7007
          startupProbe:
            httpGet:
              path: /.backstage/health/v1/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /.backstage/health/v1/readiness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /.backstage/health/v1/liveness
              port: http
            periodSeconds: 20
            timeoutSeconds: 2
            failureThreshold: 3
~~~

The values in the example are only a starting point. Measure Backstage's actual startup duration and latency before choosing timeout, period, and failure threshold values.

### 4.1. Understanding Probe Parameters

| Parameter | Meaning |
| --- | --- |
| `periodSeconds` | Interval between probes |
| `timeoutSeconds` | Maximum time to wait for a single probe |
| `failureThreshold` | Consecutive failures before the probe is considered failed |
| `successThreshold` | Consecutive successes required to restore readiness |
| `initialDelaySeconds` | Wait time before the first probe if startup probe is not used |

The startup probe threshold should be large enough to cover normal startup time plus predictable variance. If it is too short, the container may be restarted before the backend finishes initializing plugins or database connections.

### 4.2. Readiness and Liveness Should Not Share the Same Logic

A failing dependency may cause readiness to fail, but should not cause liveness to fail. For example, when PostgreSQL is temporarily unresponsive:

- Readiness can transition to unhealthy if the instance cannot serve critical requests.
- Liveness remains healthy because the process is still alive and can recover once the database returns.
- Monitoring fires alerts on database connection failures and latency.

If both readiness and liveness check PostgreSQL, Kubernetes may restart all replicas while the database is experiencing an incident, creating a restart storm.

## 5. Classifying Critical Dependencies

Not every integration has the same criticality. Build a dependency inventory by function:

| Dependency | Affected functionality | Role in readiness |
| --- | --- | --- |
| PostgreSQL | Catalog, plugin state, auth/session, or backend data | Typically critical if backend cannot serve when database is lost |
| Cache | Request acceleration, caching, or coordination depending on plugin | Critical only if plugins have no safe fallback |
| Identity provider | Login and identity refresh | Typically monitored separately; consider impact on existing sessions |
| Git provider / SCM | Catalog ingestion, reading source, TechDocs source | Typically degraded per integration feature |
| CI/CD API | Build status, deployment actions | Degraded for the CI/CD plugin |
| Object storage | TechDocs, files, or artifacts | Degraded for storage-dependent features |
| Search engine | Search experience | Degraded for search; Catalog can continue operating |
| Metrics/trace collector | Telemetry export | Should usually not fail readiness; avoid losing portal availability due to telemetry loss |

### 5.1. Creating a Dependency Inventory

For each dependency, document:

- Service name and owner.
- Backstage plugin or feature using it.
- Protocol, host, and port.
- Authentication mechanism.
- Timeout and retry policy.
- Criticality level.
- Fallback when the dependency fails.
- Metrics to monitor.
- Remediation runbook.

Example:

| Dependency | Criticality | Target timeout | Fallback |
| --- | --- | --- | --- |
| PostgreSQL primary | Critical | 500–1000 ms for health query | Reject write requests; fail readiness if unable to serve |
| SCM API | Feature-critical | 1–3 s per API call | Serve existing Catalog data, report stale ingestion |
| CI/CD API | Feature-critical | 2–5 s per API call | Display last known status and stale warning |
| TechDocs object storage | Feature-critical | 1–3 s per request | Return an error scoped to TechDocs |
| OTLP collector | Observability | Bounded async export | Buffer/drop per config; do not block primary requests |

These numbers are examples for designing SLOs; adjust them to match each system's latency, network, and SLA.

## 6. Bounded Dependency Checks

Health checks must be fast, have timeouts, and avoid putting heavy load on dependencies.

### 6.1. PostgreSQL

A database check typically runs a lightweight query such as `SELECT 1` through the existing connection pool. Do not run migrations, full table scans, or heavy business queries inside a health endpoint.

When evaluating PostgreSQL, also monitor:

- Ability to acquire a connection from the pool.
- Query latency.
- Active/idle connections.
- Connection acquisition timeouts.
- Database availability and failover state.
- Transaction errors and lock waits.

A succeeding health query does not prove the database has sufficient capacity, replicas are in sync, or all business queries are performing well. Dedicated metrics and alerts are needed for those conditions.

### 6.2. Cache

If the cache is solely an acceleration layer, losing it may increase latency without necessarily making the entire portal unavailable. If a plugin relies on the cache for coordination or mandatory state, clearly define the impact and fallback before including it in readiness.

Avoid flushing caches or running expensive commands inside probes. Use a lightweight ping or inspect client state according to your cache system's capabilities.

### 6.3. SCM and CI/CD APIs

Do not call Git provider or CI/CD APIs continuously on every Kubernetes probe run. Doing so can generate dozens of requests per minute across multiple replicas, consume rate limits, and increase upstream pressure during an outage.

Instead:

- Use a periodic health monitor with a sensible interval.
- Cache the latest result and timestamp.
- Monitor latency, timeouts, and HTTP error rates of business requests.
- Surface per-plugin health status.
- Retain the most recent data if the product permits stale reads.

### 6.4. Identity Provider

Testing new logins or token exchange should be a separate synthetic check using a test account with minimal permissions. Do not perform a full OAuth login inside every readiness probe.

Monitor token refresh failures, discovery endpoint availability, and authentication error rates. Do not log tokens or credentials.

## 7. Customizing the Root Health Service

The New Backend allows replacing the Root Health Service implementation via a service factory. The interface provides two methods:

- `getLiveness()` returns the HTTP status and payload for liveness.
- `getReadiness()` returns the HTTP status and payload for readiness.

Skeleton example:

~~~ts
import {
  coreServices,
  createServiceFactory,
  type RootHealthService,
} from '@backstage/backend-plugin-api';
import { createBackend } from '@backstage/backend-defaults';

class PortalRootHealthService implements RootHealthService {
  async getLiveness() {
    return {
      status: 200,
      payload: { status: 'ok' },
    };
  }

  async getReadiness() {
    const checks = await checkCriticalDependencies();
    const ready = checks.every(check => check.status === 'ok');

    return {
      status: ready ? 200 : 503,
      payload: {
        status: ready ? 'ok' : 'not_ready',
        checks,
      },
    };
  }
}

const backend = createBackend();

backend.add(
  createServiceFactory({
    service: coreServices.rootHealth,
    deps: {},
    async factory() {
      return new PortalRootHealthService();
    },
  }),
);
~~~

`checkCriticalDependencies` is an application-implemented adapter, not a built-in Backstage API. Provide it with application-managed clients/health checkers, enforce timeouts, and limit the number of dependencies checked. Do not open new connections or make unbounded external API calls on each probe.

### 7.1. Bounding Probe Execution Time

Each checker should have an independent timeout. Pseudocode example:

~~~ts
type CheckResult = {
  name: string;
  status: 'ok' | 'error';
  durationMs: number;
};

async function runCheck(
  name: string,
  check: (signal: AbortSignal) => Promise<void>,
): Promise<CheckResult> {
  const startedAt = Date.now();
  const controller = new AbortController();
  let timeout: NodeJS.Timeout | undefined;
  const timeoutPromise = new Promise<never>((_resolve, reject) => {
    timeout = setTimeout(() => {
      controller.abort();
      reject(new Error('Dependency check timed out'));
    }, 800);
  });

  try {
    await Promise.race([check(controller.signal), timeoutPromise]);
    return {
      name,
      status: 'ok',
      durationMs: Date.now() - startedAt,
    };
  } catch {
    return {
      name,
      status: 'error',
      durationMs: Date.now() - startedAt,
    };
  } finally {
    if (timeout) {
      clearTimeout(timeout);
    }
  }
}
~~~

The checker must honor `AbortSignal` or configure a timeout on the driver/API client itself. `AbortController` will not automatically cancel a library that does not support cancellation. If a checker cannot be cancelled, limit concurrency and use a circuit breaker/cache to prevent hanging calls from accumulating.

### 7.2. Useful Payload Structure

The readiness payload should tell operators which dependency is failing without exposing secrets:

~~~json
{
  "status": "not_ready",
  "checks": [
    {
      "name": "postgres",
      "status": "ok",
      "durationMs": 12
    },
    {
      "name": "catalog-storage",
      "status": "error",
      "durationMs": 801
    }
  ]
}
~~~

Do not return internal hostnames, connection strings, tokens, stack traces, or sensitive infrastructure information on a public health endpoint. Keep details in access-controlled structured logs and metrics.

## 8. Custom Endpoint for Dependency Health

If you do not want to replace the entire Root Health Service, you can create a dedicated endpoint for dependency status. Use the root HTTP router to register a route at the root:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const dependencyHealthPlugin = createBackendPlugin({
  pluginId: 'dependency-health',
  register(env) {
    env.registerInit({
      deps: {
        rootHttpRouter: coreServices.rootHttpRouter,
      },
      async init({ rootHttpRouter }) {
        rootHttpRouter.use('/health/dependencies', async (_req, res) => {
          try {
            const checks = await checkCriticalDependencies();
            const healthy = checks.every(check => check.status === 'ok');

            res.status(healthy ? 200 : 503).json({
              status: healthy ? 'ok' : 'degraded',
              checks,
            });
          } catch {
            res.status(503).json({ status: 'error' });
          }
        });
      },
    });
  },
});
~~~

This is a skeleton; the dependency-checking function must be implemented and injected appropriately. If used for Kubernetes readiness, ensure the plugin is registered before probes start and that the path does not conflict with other routes.

Health endpoints must be protected according to your network architecture. If left unauthenticated for Kubernetes or a load balancer to call, return minimal data and restrict access via network policies, security groups, or ingress rules. The default Root Health endpoint should not become a public endpoint exposing detailed internal information.

## 9. Configuring Health Endpoint Identification Headers

The Root HTTP Router supports adding response headers for health checks via configuration:

~~~yaml
backend:
  health:
    headers:
      service-name: backstage-production
      x-envoy-upstream-healthchecked-cluster: backstage
~~~

Identifying headers are helpful in environments with multiple services, reverse proxies, or Envoy. They confirm that probes are hitting the intended service rather than a wrong route or different upstream. [Root Health Service — Custom Headers](https://backstage.io/docs/backend-system/core-services/root-health/)

## 10. Monitoring Metrics, Traces, and Logs

Health endpoints report status at probe time. To diagnose root causes, combine all three signals:

| Signal | Question answered |
| --- | --- |
| Metrics | How slow or error-prone is the system? |
| Traces | Which plugins and dependencies did a request traverse? |
| Logs | What specific event or error occurred? |

Backstage supports OpenTelemetry on the backend. You can export metrics to Prometheus and traces via OTLP to Jaeger or a compatible collector. [Setup OpenTelemetry](https://backstage.io/docs/tutorials/setup-opentelemetry/)

### 10.1. Installing OpenTelemetry Packages

Example installing dependencies in the backend package:

~~~bash
yarn --cwd packages/backend add \
  @opentelemetry/api \
  @opentelemetry/sdk-node \
  @opentelemetry/auto-instrumentations-node \
  @opentelemetry/exporter-prometheus \
  @opentelemetry/exporter-trace-otlp-http
~~~

### 10.2. Initializing the SDK Before Importing the Backend

Create `packages/backend/src/instrumentation.js`:

~~~js
const { isMainThread } = require('node:worker_threads');

if (isMainThread) {
  const { NodeSDK } = require('@opentelemetry/sdk-node');
  const {
    getNodeAutoInstrumentations,
  } = require('@opentelemetry/auto-instrumentations-node');
  const {
    PrometheusExporter,
  } = require('@opentelemetry/exporter-prometheus');
  const {
    OTLPTraceExporter,
  } = require('@opentelemetry/exporter-trace-otlp-http');

  const prometheusExporter = new PrometheusExporter({
    host: '0.0.0.0',
  });

  const traceExporter = new OTLPTraceExporter({
    url: 'http://otel-collector:4318/v1/traces',
  });

  const sdk = new NodeSDK({
    metricReaders: [prometheusExporter],
    traceExporter,
    instrumentations: [getNodeAutoInstrumentations()],
  });

  sdk.start();
}
~~~

Load the instrumentation before the backend imports the libraries to be instrumented. Example in `packages/backend/package.json`:

~~~json
{
  "scripts": {
    "start": "backstage-cli package start --require ./src/instrumentation.js"
  }
}
~~~

By default, the Prometheus exporter listens only on localhost; the example uses `0.0.0.0` so Prometheus running in another container/host can scrape it. If bound on all network interfaces, restrict access with a Kubernetes Service, NetworkPolicy, or firewall. Never expose metrics endpoints to the Internet. [Setup OpenTelemetry](https://backstage.io/docs/tutorials/setup-opentelemetry/)

## 11. Selecting Metrics to Monitor

Backstage plugins emit metrics for operations and performance. Exact metric names may vary by plugin and version.

Examples cited in Backstage's monitoring documentation:

| Metric | Meaning | Signs to watch |
| --- | --- | --- |
| `catalog_entities_count` | Total number of entities in the Catalog | Unexpected drop or spike |
| `catalog.processed.entities.count` | Number of entities processed | Ingestion not progressing |
| `catalog.processing.duration` | Entity processing time | Increasing processing time |
| `scaffolder.task.count` | Number of Scaffolder tasks | Rising task volume or failures |
| `scaffolder.task.duration` | Task execution duration | Slow tasks or backlog |

In addition to Backstage metrics, monitor:

- HTTP request rate, error rate, and latency by route/plugin.
- PostgreSQL connection pool usage, query latency, and connection errors.
- Cache hit ratio, timeouts, and connection count.
- Outbound request latency/error rate to SCM, CI/CD, and identity providers.
- Catalog processing backlog and stale entities.
- Scaffolder task queue depth and failure rate.
- Event loop lag, CPU, memory, heap, and garbage collection.
- OTLP exporter queue/drops and collector availability.

Avoid high-cardinality labels such as user ID, entity ref, or raw URL on metrics. Use traces/logs for per-request details; metrics should only use labels with bounded value sets.

## 12. Using Traces to Find Slow Dependencies

A request to open an entity page may call:

1. Catalog API to fetch the entity.
2. CI/CD plugin to fetch build status.
3. Kubernetes plugin to fetch deployment state.
4. TechDocs backend to fetch documentation metadata.

Traces reveal the duration of each span, pinpointing which dependency is slowing down or failing the request. When instrumenting:

- Propagate trace context across HTTP calls when upstream supports it.
- Attach plugin name and operation name.
- Record exceptions and span status.
- Do not put tokens, passwords, or sensitive data into span attributes.
- Use appropriate sampling to avoid excessive telemetry cost and volume.

Backstage's Tracing Service is currently marked alpha in the Backend System; check version and API stability before using it in production plugins. You can use OpenTelemetry auto-instrumentation and standard APIs when the new service abstraction is not yet needed. [Tracing Service](https://backstage.io/docs/backend-system/core-services/tracing/)

## 13. Structured Logs and Correlation

The new backend provides a plugin-scoped logger service and a root logger. Logs should carry enough context to find the related request:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
      },
      async init({ logger }) {
        const taskLogger = logger.child({
          component: 'deployment-refresh',
          entityRef: 'component:default/orders-api',
        });

        taskLogger.info('Refreshing deployment status');
      },
    });
  },
});
~~~

This is an example of structured logging; do not log access tokens, connection strings, or full request bodies. Use a trace ID or request ID to link logs with distributed traces when instrumentation provides that context.

Backstage backend emits structured JSON logs to stdout by default. Fields such as `service`, `plugin`, `level`, and `message` help log aggregation systems classify logs by plugin. [Monitoring your deployment](https://backstage.io/docs/golden-path/deployment/monitoring/)

## 14. Designing Symptom-Based Alerts

Do not alert on a single failed probe. Use time windows, consecutive counts, and corroborating signals to reduce false alarms.

| Symptom | Signal | Action |
| --- | --- | --- |
| All replicas NotReady | Readiness and dependency metrics | Check PostgreSQL, startup, and network |
| Container restarting repeatedly | Liveness failures, restart count | Check event loop, OOM, and crash logs |
| Slow Catalog updates | Processing duration/backlog | Check SCM, database, and scheduler |
| Scaffolder task duration rising | Task duration and queue | Check workers, SCM API, and task steps |
| CI/CD plugin degraded | Outbound API errors | Check tokens, rate limits, and upstream status |
| TechDocs not loading | Object storage latency/errors | Check credentials, bucket, and network |
| Increasing login failures | Auth error rate | Check identity provider and token refresh |
| Rising backend latency | HTTP p95/p99 and traces | Find slow plugin or dependency span |

### 14.1. Suggested SLOs

Base SLOs on user experience rather than process state alone:

- Catalog API request success ratio.
- p95/p99 latency for entity pages.
- Percentage of Scaffolder tasks completing within the target time.
- TechDocs page load success ratio.
- Time for Catalog to process an SCM change.
- Login success ratio.

Every SLO needs a service owner, measurement window, error budget, and runbook. Do not use a single SLO across all plugins when dependencies and criticality differ.

## 15. Troubleshooting Health and Dependencies

| Symptom | Common cause | How to check |
| --- | --- | --- |
| Readiness returns 503 | Backend service or critical dependency not ready | Inspect health payload and logs |
| Liveness returns 503 | Process/backend lifecycle error or overly strict custom liveness check | Check crashes, event loop, and shutdown |
| Readiness fails when SCM is down | SCM was placed in global readiness despite affecting only one plugin | Review criticality and separate plugin health |
| Containers restart when PostgreSQL is down | Liveness depends on the database | Move database check to readiness/monitoring |
| Probe timeouts | Low timeout or health check runs heavy queries | Measure probe latency, reduce query cost, set timeouts |
| All replicas fail probes simultaneously | Shared dependency or network outage | Check central dependencies and network |
| Catalog stale while readiness is healthy | Readiness does not check ingestion freshness | Monitor Catalog processing metrics and last-success timestamp |
| Metrics not appearing | SDK initialized too late or exporter endpoint misconfigured | Check instrumentation preload and exporter logs |
| Prometheus cannot scrape | Exporter only listens on localhost or network blocked | Check bind address, port, and NetworkPolicy |
| Traces missing outbound spans | Context not propagated or client uninstrumented | Check HTTP instrumentation and propagators |
| Health endpoint leaks internal info | Payload returns host, stack, or sensitive config | Trim payload and restrict network access |

## 16. Production Checklist

Before deploying Backstage:

- [ ] Identify the backend system and health endpoint version.
- [ ] Use readiness and liveness for their intended purposes.
- [ ] Configure a startup probe if startup takes a long time.
- [ ] Keep liveness independent of external services.
- [ ] Have readiness check only truly critical dependencies.
- [ ] Enforce timeouts and concurrency limits on dependency checks.
- [ ] Avoid opening connections or making expensive requests on every probe.
- [ ] Maintain metric dashboards for Catalog, Scaffolder, and backend runtime.
- [ ] Have traces available to analyze slow requests across plugins.
- [ ] Ensure structured logs include plugin/component context and contain no secrets.
- [ ] Keep metrics endpoints non-public.
- [ ] Ensure health payloads do not leak internal details.
- [ ] Define alerts, owners, and runbooks for critical dependencies.
- [ ] Rehearse database, SCM, and identity provider outages.

## 17. Reference Implementation Workflow

1. **Check backend version:** identify whether it is the New Backend or Legacy Backend and note the corresponding endpoints.
2. **Set up probes:** configure startup, readiness, and liveness in Kubernetes.
3. **Create a dependency inventory:** list databases, caches, identity, SCM, CI/CD, storage, and search.
4. **Classify criticality:** determine which dependencies affect the entire instance and which affect only a single plugin.
5. **Design checks:** use lightweight queries/APIs, timeouts, caching, and concurrency limits.
6. **Customize health service:** override Root Health Service only when additional logic is needed.
7. **Enable telemetry:** configure the OpenTelemetry SDK, metrics exporter, and trace exporter.
8. **Standardize logs:** add plugin/component context and correlation IDs.
9. **Build dashboards:** track health, dependency latency, errors, backlogs, and resource usage.
10. **Set up alerts:** attach owners, thresholds, SLOs, and runbooks.
11. **Run failure drills:** simulate loss of database, cache, SCM, CI/CD, and object storage.

## 18. Hands-On Exercises

### Exercise A — Configuring Health Probes

Backstage New Backend runs on Kubernetes with 3 replicas.

Requirements:

1. Configure a startup probe using the liveness endpoint.
2. Configure separate readiness and liveness endpoints.
3. Explain when Kubernetes restarts the container versus when it only stops sending traffic.
4. Choose a failure threshold based on actual startup time.

### Exercise B — Classifying Dependencies

The portal uses PostgreSQL, Redis, GitHub, Jenkins, Keycloak, and S3-compatible storage.

Requirements:

1. Classify critical and feature-critical dependencies.
2. Determine which dependencies belong in global readiness.
3. Propose fallbacks when GitHub or Jenkins is unresponsive.
4. Define metrics and alerts for each dependency.

### Exercise C — Customizing Readiness

The application must check PostgreSQL and cache before accepting traffic.

Requirements:

1. Implement a custom Root Health Service or a dependency health endpoint.
2. Bound the timeout for each checker.
3. Return HTTP 503 when a critical dependency is unavailable.
4. Prevent an SCM outage from failing liveness.

### Exercise D — Enabling OpenTelemetry

The Backstage backend does not yet export metrics or traces.

Requirements:

1. Install the OpenTelemetry Node SDK and exporters.
2. Load instrumentation prior to backend startup.
3. Export metrics to Prometheus and traces to an OTLP collector.
4. Protect the metrics endpoint with a network policy.
5. Verify Catalog and Scaffolder metrics.

### Exercise E — Dependency Outage Drill

Simulate a PostgreSQL outage and a CI/CD API outage.

Requirements:

1. Observe readiness, liveness, and restart count.
2. Confirm a PostgreSQL outage does not trigger a restart storm.
3. Confirm a CI/CD outage only degrades CI/CD features while core capabilities continue working.
4. Use metrics, traces, and logs to identify the root cause.
5. Write a recovery runbook and incident closure criteria.

## 19. Key Takeaways

Health endpoints and dependency monitoring have two distinct roles. Liveness confirms the process is alive; readiness confirms the instance can accept traffic; startup probes give the application time to boot. Backstage New Backend from v1.29 provides the Root Health Service with readiness and liveness endpoints.

Classify dependencies according to actual impact. Include only mandatory dependencies in global readiness; monitor remaining integrations through plugin health, metrics, traces, and logs. Probes must be fast, bounded by timeouts, and avoid generating heavy load. Combine health checks with OpenTelemetry, alerts, and runbooks to detect issues early without triggering cascading restarts.

## Official Reference Documentation

- [Backstage Root Health Service](https://backstage.io/docs/backend-system/core-services/root-health/)
- [Backstage Monitoring your deployment](https://backstage.io/docs/golden-path/deployment/monitoring/)
- [Backstage Setup OpenTelemetry](https://backstage.io/docs/tutorials/setup-opentelemetry/)
- [Backstage Observability — Health Checks](https://backstage.io/docs/plugins/observability/)
- [Backstage Root HTTP Router](https://backstage.io/docs/backend-system/core-services/root-http-router/)
- [Backstage Metrics Service](https://backstage.io/docs/backend-system/core-services/metrics/)
- [Backstage Tracing Service](https://backstage.io/docs/backend-system/core-services/tracing/)
- [Kubernetes Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)
