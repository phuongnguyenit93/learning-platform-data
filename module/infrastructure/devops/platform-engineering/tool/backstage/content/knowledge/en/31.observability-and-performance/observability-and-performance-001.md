# Collecting Structured Logs by Plugin, Request, or Scaffolder Task

## 1. Objectives and Context

DEVOPS_BACKSTAGE brings together the Software Catalog, ownership, Software Templates, TechDocs, and DevOps integrations into a single developer portal. A simple action such as opening a Component page can pass through the frontend, backend plugins, Catalog API, database, and external providers. A service-creation workflow can run multiple Scaffolder actions, call a Git provider, register a Catalog entity, and generate documentation.

When an error occurs, a log line like "request failed" is usually not enough to find the root cause. Operators need to know which plugin emitted the log, which request or task is involved, which entity is being processed, which action failed, at which step the error occurred, and how long it took.

**Structured logging** is the practice of writing logs as named, typed data fields, typically serialized as JSON. Instead of embedding all information into a single text string, each event has a short message along with metadata such as plugin, operation, requestId, taskId, entityRef, durationMs, and outcome. The logging system can filter, group, search, and trigger alerts based on those fields.

In this lesson, learners will:

1. Understand the Logger Service and Root Logger Service in the new Backstage backend system.
2. Inject a plugin-scoped logger and create child loggers with metadata.
3. Log per request, attaching a request ID to correlate HTTP processing steps.
4. Log inside a custom Scaffolder action by task ID and step ID.
5. Distinguish between backend process logs, Scaffolder task events, and audit events.
6. Configure log levels, shared metadata, JSON output, and redaction.
7. Design stable log fields, protect secrets, and avoid sensitive data.
8. Ship logs into a centralized collection system and verify log quality.

## 2. What Problem Does Structured Logging Solve?

Suppose a developer runs a template to create the Component `payment-service`. The template completes the file-rendering step, but the repository-publishing action returns an error. If the log is just a plain string:

~~~text
Failed to publish repository
~~~

the operator must guess the plugin, task, template, step, entity, and time of failure. A structured event provides additional context:

~~~json
{
  "timestamp": "2026-12-01T08:30:12.410Z",
  "level": "error",
  "service": "backstage",
  "plugin": "scaffolder",
  "component": "repository-publish",
  "message": "Repository publishing failed",
  "taskId": "task-7d91a",
  "stepId": "publish-repository",
  "actionId": "publish:github",
  "template": "create-java-service",
  "entityRef": "component:default/payment-service",
  "operation": "repository.publish",
  "outcome": "failure",
  "errorName": "IntegrationError",
  "errorCode": "PROVIDER_RATE_LIMITED"
}
~~~

This JSON illustrates a proposed log schema, not a fixed Backstage output. Field names and values must be standardized across DEVOPS_BACKSTAGE.

### 2.1. String Logs vs. Structured Logs

| Criterion | String logs | Structured logs |
| --- | --- | --- |
| Content | A free-form text sentence | Message with named metadata |
| Searching | Requires string parsing or keyword search | Filter directly by field |
| Grouping by plugin | Relies on message content | Relies on plugin |
| Correlating requests/tasks | Requires scanning ID strings in the message | Filter by requestId/taskId |
| Timing measurement | Hard to extract reliably | Can use durationMs |
| Pipeline compatibility | Requires custom parsing | Easy to ingest into log collectors and SIEMs |

Structured logging does not require the message to be a long sentence. The message describes the event; metadata describes the subject, context, and outcome.

### 2.2. Three Scopes to Distinguish

| Scope | Question to answer | Commonly used keys |
| --- | --- | --- |
| Plugin/process | Which plugin is performing what work? | plugin, component, operation |
| HTTP request | Which logs belong to the same request? | requestId, method, route |
| Scaffolder task | Which task and step are running or failing? | taskId, stepId, actionId, template |

A single log entry can carry multiple scopes at once. For example, a log from an action in the Scaffolder plugin includes `plugin=scaffolder`, `taskId`, and `stepId`. There is no need to create a separate global logger per request or task; instead, create child loggers from the logger provided by Backstage.

## 3. Backstage Backend Logging Architecture

The new backend system has two directly relevant core services:

- **Root Logger Service:** the root logger used by root services. This is where output, global metadata, log level, overrides, and redaction are configured.
- **Logger Service:** the plugin-scoped logger injected via `coreServices.logger`. This logger already attaches the plugin ID to log records.

The default plugin logger is created from the root logger by adding the `plugin` metadata. As a result, logs from the Catalog plugin can be filtered by `plugin=catalog`; logs from the Scaffolder plugin can be filtered by `plugin=scaffolder`.

~~~mermaid
flowchart TD
    ROOT["Root Logger Service"] --> META["Global metadata, level, format, redaction"]
    META --> CAT["Plugin logger: catalog"]
    META --> SCAF["Plugin logger: scaffolder"]
    META --> DEP["Plugin logger: deployment"]
    CAT --> CATC["Child logger: ingestion operation"]
    SCAF --> TASK["Child logger: taskId / stepId"]
    DEP --> REQ["Child logger: requestId / operation"]
    CATC --> OUT["JSON stdout"]
    TASK --> OUT
    REQ --> OUT
    OUT --> COL["Log collector / agent"]
    COL --> STORE["Central log store"]
    STORE --> SEARCH["Search, dashboard, alert"]
~~~

The new Logger Service provides the following methods:

| Method | Purpose |
| --- | --- |
| child(meta) | Create a child logger with additional metadata |
| debug(message, meta?) | Detailed information for investigation |
| info(message, meta?) | Normal operational events |
| warn(message, meta?) | Unusual situations that need monitoring |
| error(message, meta?) | Errors requiring investigation or remediation |

The Logger Service accepts metadata as a `JsonObject` or `Error` per its API. Pass structured data in the metadata parameter; do not concatenate objects into strings.

## 4. Injecting the Logger into a Backend Plugin

In the new backend system, declare `coreServices.logger` in the plugin's dependencies:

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
        const log = logger.child({
          component: 'deployment-inventory',
        });

        log.info('Deployment inventory plugin initialized', {
          operation: 'plugin.initialize',
          outcome: 'success',
        });
      },
    });
  },
});
~~~

In this example:

- `pluginId` is `deployment`, so the logger already carries the `plugin` metadata.
- `component` identifies the functional part emitting the log.
- `operation` describes the business operation.
- `outcome` indicates the result.

You do not need to add `plugin` to every log call because Backstage already attaches the `plugin` metadata through the plugin-scoped logger.

### 4.1. Creating Component-Scoped Child Loggers

A plugin can have multiple components:

~~~ts
const catalogSyncLogger = logger.child({
  component: 'catalog-sync',
});

const deploymentLogger = logger.child({
  component: 'deployment-status',
});

catalogSyncLogger.info('Catalog synchronization started', {
  operation: 'catalog.sync',
});

deploymentLogger.info('Deployment status refresh started', {
  operation: 'deployment.refresh',
});
~~~

Child loggers allow logs to share metadata without repeating it on every call. Use stable `component` and `operation` values; do not generate dynamic component names per entity or request.

### 4.2. Per-Event Metadata

Metadata passed into each individual log call is suitable for data that only applies at that moment:

~~~ts
logger.info('Catalog entity processed', {
  entityRef: 'component:default/payment-service',
  entityKind: 'Component',
  durationMs: 42,
  outcome: 'success',
});
~~~

Do not add `entityRef` to a plugin-level logger if that logger is reused across multiple entities. Metadata on a child logger persists for the entire lifetime of that child logger; data that varies per request should be passed on the event itself or via a short-lived child logger.

## 5. Designing a Unified Log Schema

A unified schema allows plugins to be searched in the same way. Not every log needs every field; inapplicable fields can be omitted.

### 5.1. Core Fields

| Field | Suggested type | Meaning |
| --- | --- | --- |
| timestamp | ISO 8601 | Time of the event |
| level | string | debug, info, warn, or error |
| message | string | Short description of the event |
| service | string | Backstage service name |
| plugin | string | Plugin emitting the log |
| component | string | Component within the plugin |
| operation | string | Business operation name |
| outcome | string | started, success, failure, skipped, or cancelled |
| durationMs | number | Execution duration |
| requestId | string | ID correlating logs of an HTTP request |
| taskId | string | ID of a Scaffolder task |
| stepId | string | ID of a step in a template |
| entityRef | string | Related entity |
| errorName | string | Error type |
| errorCode | string | Stable error code |

The Root Logger may add `timestamp`, `service`, and `plugin` metadata depending on configuration/implementation. When designing a schema, inspect the actual output first to avoid creating two fields with the same meaning.

### 5.2. Stable Field Names

Pick one naming convention and apply it consistently:

- Use `requestId` across all plugins instead of `request_id`, `correlation`, or `req`.
- Use `taskId` and `stepId` for Scaffolder.
- Use `entityRef` for Catalog entity references.
- Use `durationMs` for duration in milliseconds.
- Use `outcome` for the result of an operation.

Do not use the same field for two meanings. For example, `status` could mean HTTP status, task status, or deployment status; use `httpStatusCode`, `taskStatus`, and `deploymentStatus` to avoid ambiguity.

### 5.3. Event Names and Messages

Messages should describe the event that occurred:

~~~text
Catalog entity refresh started
Catalog entity refresh completed
Catalog entity refresh failed
Deployment provider request timed out
Scaffolder repository publish completed
~~~

Avoid context-free messages such as:

~~~text
Something went wrong
Done
Processing
Error
~~~

Do not embed all dynamic data into the message. Keep the message short and put data into metadata so it can be queried.

## 6. Collecting Logs by Plugin

Plugin-scoped logs help answer which plugin is causing errors or producing an abnormal volume of logs. The plugin-scoped logger automatically attaches the plugin ID; developers add `component` and `operation`.

Example of synchronizing deployment inventory:

~~~ts
import type { LoggerService } from '@backstage/backend-plugin-api';

async function refreshDeploymentInventory(
  logger: LoggerService,
): Promise<void> {
  const log = logger.child({
    component: 'deployment-inventory',
  });
  const startedAt = Date.now();

  log.info('Deployment inventory refresh started', {
    operation: 'deployment.inventory.refresh',
    outcome: 'started',
  });

  try {
    const result = await synchronizeInventory();

    log.info('Deployment inventory refresh completed', {
      operation: 'deployment.inventory.refresh',
      outcome: 'success',
      entityCount: result.entityCount,
      updatedCount: result.updatedCount,
      skippedCount: result.skippedCount,
      durationMs: Date.now() - startedAt,
    });
  } catch (error) {
    log.error('Deployment inventory refresh failed', {
      operation: 'deployment.inventory.refresh',
      outcome: 'failure',
      durationMs: Date.now() - startedAt,
      errorName: error instanceof Error ? error.name : 'UnknownError',
    });
    throw error;
  }
}
~~~

This example emits one start event and one completion or failure event. It does not emit a line per entity; instead, it logs a summary of the counts processed.

### 6.1. When to Use debug, info, warn, and error?

| Level | Example in DEVOPS_BACKSTAGE |
| --- | --- |
| debug | Pagination details while reading Catalog or request retries in progress |
| info | Start/completion of a sync run, task completion |
| warn | Slow provider, optional metadata missing, retries approaching limit |
| error | Sync failed, database write failed, provider returned unrecoverable error |

Do not use `error` for a valid business result such as an optional entity not being found. Do not use `info` for every small loop iteration in a large job, as log volume can grow very rapidly.

## 7. Collecting Logs by HTTP Request

A request typically passes through middleware, route handlers, services, and provider adapters. If each component logs without a shared key, correlating the logs becomes difficult.

A **Request ID** is a correlation key for an HTTP request. You can generate the ID at the backend boundary, return it in a response header, and attach it to the request's child logger.

Request ID does not replace trace ID. A request ID typically represents one request within a single application; a trace ID can span multiple services and multiple spans in a distributed trace.

### 7.1. Creating a Request-Scoped Logger

Example route in a deployment backend plugin:

~~~ts
import { randomUUID } from 'node:crypto';
import express from 'express';
import type { LoggerService } from '@backstage/backend-plugin-api';

export function createRouter(options: {
  logger: LoggerService;
  getDeploymentStatus: (entityRef: string) => Promise<DeploymentStatus>;
}) {
  const router = express.Router();

  router.get('/entities/:entityRef/deployment', async (req, res, next) => {
    const requestId = randomUUID();
    const startedAt = Date.now();

    res.setHeader('x-request-id', requestId);

    const requestLogger = options.logger.child({
      component: 'deployment-status',
      requestId,
      operation: 'deployment.status.read',
      httpMethod: req.method,
      route: 'GET /entities/:entityRef/deployment',
    });

    const entityRef = req.params.entityRef;

    requestLogger.info('Deployment status request started', {
      entityRef,
      outcome: 'started',
    });

    try {
      const status = await options.getDeploymentStatus(entityRef);

      requestLogger.info('Deployment status request completed', {
        entityRef,
        deploymentStatus: status.status,
        durationMs: Date.now() - startedAt,
        outcome: 'success',
      });

      res.json({ requestId, status });
    } catch (error) {
      requestLogger.error('Deployment status request failed', {
        entityRef,
        durationMs: Date.now() - startedAt,
        outcome: 'failure',
        errorName: error instanceof Error ? error.name : 'UnknownError',
      });

      next(error);
    }
  });

  return router;
}
~~~

`LoggerService` is the type of the logger injected from `coreServices.logger`. `DeploymentStatus` is a business data type defined by the plugin.

### 7.2. Why Use a Route Template?

In the log, the route is recorded as:

~~~text
GET /entities/:entityRef/deployment
~~~

Do not record the full raw URL in the `route` field because URLs can contain query strings, misplaced tokens, or user-supplied input. Using a route template groups requests to the same endpoint and reduces cardinality.

### 7.3. Request ID from Ingress/Proxy

If an ingress or API gateway has already generated a request ID, you can preserve that ID across the system when the source is trusted. You should:

- Only trust headers from configured, controlled proxies.
- Validate length and allowed characters.
- Reject arbitrary strings containing newlines or unbounded data.
- Generate a new ID on the backend if no valid ID is present.
- Return the ID in a response header so users can include it when reporting errors.

Do not directly use an untrusted client-supplied header as the sole correlation ID without validating its format and origin.

### 7.4. Request Logging and the Root HTTP Router

The Backstage Root HTTP Router includes incoming request logging middleware. This log is useful for knowing method, URL, status, and request volume. Business logs inside plugins add information such as `entityRef`, `operation`, and `provider`.

You do not need to rewrite the entire HTTP access logger just to add a field. Use a child logger inside the route for business events while configuring the root logger to tune request log levels per plugin/service.

## 8. Collecting Logs by Scaffolder Task

A Scaffolder task can run longer than an HTTP request and consist of multiple steps. The request that creates the task finishes as soon as the task is scheduled; actions continue executing in workers. Therefore, request ID and task ID are two distinct identifiers.

In a custom Scaffolder action, the context provides:

- `ctx.logger`: `LoggerService` for logging inside the action.
- `ctx.task.id`: ID of the current task.
- `ctx.step.id` and `ctx.step.name`: step information if available.
- `ctx.metadata.name`: template name from context.
- `ctx.user.ref`: entity reference of the initiating user if available.

### 8.1. Creating a Task- and Step-Scoped Logger

~~~ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

type ProvisionDeployment = (options: {
  entityRef: string;
  environment: string;
  signal?: AbortSignal;
}) => Promise<{ id: string }>;

export const createDeploymentProvisionAction = (options: {
  provisionDeployment: ProvisionDeployment;
}) =>
  createTemplateAction({
    id: 'acme:deployment:provision',
    description: 'Provision deployment resources for a component',
    schema: {
      input: {
        entityRef: z => z.string(),
        environment: z => z.string(),
      },
      output: {
        deploymentId: z => z.string(),
      },
    },
    async handler(ctx) {
      const taskLogger = ctx.logger.child({
        component: 'deployment-provision',
        taskId: ctx.task.id,
        stepId: ctx.step?.id ?? 'unknown',
        stepName: ctx.step?.name ?? 'unknown',
        actionId: 'acme:deployment:provision',
        templateName: ctx.metadata.name,
      });

      const startedAt = Date.now();
      const { entityRef, environment } = ctx.input;

      taskLogger.info('Deployment provisioning started', {
        entityRef,
        environment,
        outcome: 'started',
      });

      try {
        const deployment = await options.provisionDeployment({
          entityRef,
          environment,
          signal: ctx.signal,
        });

        taskLogger.info('Deployment provisioning completed', {
          entityRef,
          environment,
          deploymentId: deployment.id,
          durationMs: Date.now() - startedAt,
          outcome: 'success',
        });

        ctx.output('deploymentId', deployment.id);
      } catch (error) {
        taskLogger.error('Deployment provisioning failed', {
          entityRef,
          environment,
          durationMs: Date.now() - startedAt,
          outcome: 'failure',
          errorName: error instanceof Error ? error.name : 'UnknownError',
        });
        throw error;
      }
    },
  });
~~~

The schema uses the `z` callback provided by `createTemplateAction`; you do not need to import a separate `z` variable for this declaration style. The `provisionDeployment` function is passed into the action so it can be replaced with a mock in unit tests.

The child logger inherits task/step metadata for every log inside the action. This makes it easy to find all events belonging to a task or filter down to a specific step.

### 8.2. Logging Progress

For long-running actions, log meaningful milestones:

1. Starting resource processing.
2. Input and permissions validated.
3. Request sent to provider.
4. Provider returned a result.
5. Output or checkpoint saved.
6. Completed or failed.

Do not log every few milliseconds or every record if the batch is large. Log per batch with summaries:

~~~ts
taskLogger.info('Deployment batch processed', {
  batchNumber: 4,
  processedCount: 100,
  failedCount: 2,
  remainingCount: 300,
});
~~~

### 8.3. Retries and Task Recovery

If a Scaffolder task is retried or recovered, logs may appear multiple times for the same task or step. Record `attempt` or checkpoint version if your action code has that information; do not assume `taskId` implies a single execution.

For actions with side effects, use checkpoints/idempotency to avoid creating duplicate resources. Logs should distinguish "creation requested" from "provider confirmed created".

## 9. Distinguishing Backend Logs, Task Events, and Audit Events

These three data types serve different purposes.

| Type | Storage / Path | Purpose |
| --- | --- | --- |
| Backend structured log | Logger Service, stdout JSON, log collector | Diagnostics, searching, and operations |
| Scaffolder task event | Task event store and API event stream | Displaying progress/logs to the template runner |
| Audit event | Auditor Service and audit backend | Recording significant actions for auditing and traceability |

### 9.1. Backend Structured Logs

Backend logs typically include `plugin`, `component`, `level`, `message`, and `timestamp`. Logs are collected from process stdout and shipped to a centralized system such as Elasticsearch, Datadog, Splunk, or a Kubernetes logging platform.

### 9.2. Scaffolder Task Events

Scaffolder stores task events so the frontend can display progress. APIs include:

~~~http
GET /api/scaffolder/v2/tasks/{taskId}/events
GET /api/scaffolder/v2/tasks/{taskId}/eventstream
~~~

Events can contain log, completion, or cancelled events. The Scaffolder frontend uses the Scaffolder API and the `useTaskEventStream(taskId)` hook to follow task logs.

In custom actions, use `ctx.logger` to write information needed to observe the action. Do not use `console.log` or create a custom log stream unmanaged by Scaffolder.

### 9.3. Audit Events

The Scaffolder backend emits audit events for actions such as:

- Fetching parameter schemas.
- Listing actions.
- Creating, listing, and reading tasks.
- Cancelling or retrying tasks.
- Opening an event stream or fetching an event snapshot.
- Running a dry-run.
- Starting/completing real task execution.

Dry-run audit events include `isDryLog=true` metadata; `execute` events are not emitted during dry-runs. Audit logs are not the place to write every action debug step.

### 9.4. When Are All Three Needed?

When a developer creates `payment-service`:

- Backend logs show the task-creation request and what error the provider API returned.
- Scaffolder task events show the developer that the repository-publishing step failed.
- Audit events record which user created a task from which template, when, and whether it was retried or cancelled.

Never write secrets to any stream. Task events may be visible to users with permission to read the task; backend logs often have broader access scope within the organization.

## 10. Configuring the Root Logger Service

The Root Logger Service is configured via the `backend.logger` section in `app-config.yaml`.

### 10.1. Basic Configuration

~~~yaml
backend:
  logger:
    level: info
    meta:
      environment: production
      serviceName: devops-backstage
      region: ap-southeast-1
    overrides:
      - matchers:
          plugin: catalog
        level: debug
      - matchers:
          service: rootHttpRouter
          type: incomingRequest
        level: warn
~~~

Meaning:

- `level` sets the minimum log level across the backend.
- `meta` adds shared metadata to every log entry.
- `overrides` changes the log level for logs matching the matchers.
- The `LOG_LEVEL` environment variable can override the configured level.

The example above is illustrative; only enable `debug` for the Catalog plugin during targeted investigations because log volume can increase substantially.

### 10.2. Log Levels

| Level | Meaning |
| --- | --- |
| debug | Detailed information for investigation |
| info | Normal operation |
| warn | Issue that may have impact but has not caused an operation to fail |
| error | Operation failed or error requiring action |

If `level` is `info`, `debug` logs are dropped. When investigating a specific plugin, use `overrides` to increase verbosity selectively instead of enabling `debug` backend-wide.

### 10.3. JSON Output and Timestamps

In production, Backstage outputs structured JSON logs to stdout by default. JSON output includes a `timestamp` field. When overriding the Root Logger or format, preserve `format.timestamp()` alongside `format.json()` so pipelines continue receiving an explicit timestamp.

Do not parse dates from the beginning of the message string. Use the `timestamp` field.

### 10.4. Redaction

The Root Logger includes default redaction for sensitive configuration values. Preserve this mechanism when customizing the logger.

`redactAllowlist` allows specific values to bypass redaction. Only add values verified as safe; never add tokens, passwords, private keys, or secrets for "easier debugging".

If you override the root logger:

- Use a `LoggerService`-compatible implementation.
- Keep timestamps and JSON format in production.
- Keep secret redaction.
- Keep plugin metadata.
- Verify the actual output before deploying.

## 11. Security and Sensitive Data in Logs

Logs are a copy of data stored and accessed through another system. Treat logs as a controlled data surface.

### 11.1. Do Not Log the Following Data

- `Authorization` headers, bearer tokens, refresh tokens.
- Passwords, private keys, client secrets, and kubeconfigs.
- Secret values from Scaffolder parameters.
- Cookies or session IDs.
- Full request bodies if they contain personal information or secrets.
- Source files or unnecessarily large payloads.
- Sensitive user data not needed for investigation.

Do not log the entire `ctx.input`, `ctx.secrets`, or provider responses.

### 11.2. Log Minimal Data

Instead of logging the entire entity:

~~~ts
logger.info('Catalog entity processed', {
  entityRef: 'component:default/payment-service',
  entityKind: 'Component',
  outcome: 'success',
});
~~~

Do not log the full metadata/spec/annotations if you only need the entity ref and entity kind.

### 11.3. Sanitizing Input Data

Values from users, Catalog descriptors, or providers can contain newline characters and unexpected content. Structured JSON reduces the risk of breaking log structure, but you still need to:

- Limit field lengths.
- Avoid logging raw query strings.
- Avoid logging HTML content or unnecessary files.
- Standardize error codes.
- Prevent users from controlling `level`, `service`, or `plugin` fields.

### 11.4. Error Logging

Not every `Error.message` is safe to log. Providers may include URLs containing query tokens or payloads in error messages. Log `errorName`, `errorCode`, and `operation`; only log filtered `message`/`stack` at `debug` level in controlled environments.

If stack traces must be recorded, use an error-reporting mechanism with appropriate access control and retention. Do not dump full error objects containing sensitive request/config details into logs without review.

## 12. Correlation IDs and Distributed Tracing

Structured logs support filtering by ID; tracing helps understand parent-child relationships and timing across components.

### 12.1. Distinguishing IDs

| ID | Scope |
| --- | --- |
| requestId | One HTTP request at the application boundary |
| taskId | One Scaffolder task |
| stepId | One step within a template |
| traceId | One distributed trace that may span multiple services |
| spanId | One operation/span within a trace |
| entityRef | Related business entity |

Do not use `taskId` as `traceId` or `entityRef` as `requestId`.

### 12.2. Backstage Tracing Service

Backstage provides an OpenTelemetry-based Tracing Service, currently marked alpha and imported from `@backstage/backend-plugin-api/alpha`. This service creates plugin-scoped spans, supports context propagation, and can enrich spans with the principal when given a request or credentials.

The Tracing Service does not configure the OpenTelemetry SDK/exporter itself. The application must initialize the SDK, exporter, and sampler before the backend starts.

Example of creating a span in a plugin:

~~~ts
import { tracingServiceRef } from '@backstage/backend-plugin-api/alpha';

env.registerInit({
  deps: {
    tracing: tracingServiceRef,
  },
  async init({ tracing }) {
    await tracing.startActiveSpan('deployment-refresh', async span => {
      span.setAttribute(
        'deployment.environment',
        'production',
      );
      span.setAttribute(
        'deployment.operation',
        'inventory.refresh',
      );

      await refreshDeploymentInventory();
    });
  },
});
~~~

This example belongs inside the appropriate `init` block of a backend plugin. When the function finishes, the span closes automatically; if it throws, the tracing service records the exception and marks the span as errored.

### 12.3. Context Propagation

When a request passes through auto-instrumented HTTP middleware, business spans created inside are typically child spans of the HTTP span. For transports that do not automatically propagate context, plugins can use `tracing.propagation.extract` and `tracing.context.with` to restore trace context from headers.

Do not generate a new trace ID in every plugin if you want to preserve distributed traces. Use W3C trace context or your configured propagation mechanism.

### 12.4. Log Correlation

If your log pipeline supports OpenTelemetry correlation, you can add `traceId` and `spanId` to log records. Retrieve them from the active context via your configured integration; do not assume `LoggerService` automatically adds these fields in every version.

The Tracing Service is currently alpha, so check API and compatibility for your workspace's Backstage release before relying on it in long-lived code.

## 13. Log Aggregation and Centralized Querying

In containerized environments, the standard approach is to have Backstage write JSON to stdout. The container/runtime platform captures stdout/stderr; a log agent or collector gathers and forwards them to the log store.

~~~mermaid
flowchart LR
    APP["Backstage backend"] --> STDOUT["JSON stdout"]
    STDOUT --> AGENT["Node/container log agent"]
    AGENT --> COLLECTOR["Central collector"]
    COLLECTOR --> STORE["Log storage"]
    STORE --> DASH["Dashboard"]
    STORE --> ALERT["Alert rules"]
    STORE --> SEARCH["Search by request/task/entity"]
~~~

### 13.1. Target Systems

You can integrate with:

- Elasticsearch/OpenSearch.
- Datadog Logs.
- Splunk.
- Grafana Loki.
- Cloud logging services.
- OpenTelemetry Collector via an appropriate logging pipeline.

Backstage does not mandate a specific log store product. Choose based on your deployment platform and organizational requirements for retention, access control, and alerting.

### 13.2. Querying by Request

Example logical query:

~~~text
plugin = deployment
AND requestId = "req-6f81a"
~~~

### 13.3. Querying by Scaffolder Task

~~~text
plugin = scaffolder
AND taskId = "task-7d91a"
~~~

### 13.4. Querying Errors for an Entity

~~~text
entityRef = "component:default/payment-service"
AND level = "error"
~~~

This is illustrative syntax; actual syntax depends on your log store.

### 13.5. Suggested Dashboards

| Dashboard | Fields and metrics |
| --- | --- |
| Plugin health | plugin, level, error count, operation |
| HTTP requests | route, httpMethod, httpStatusCode, durationMs |
| Scaffolder | taskId, template, stepId, actionId, outcome |
| Provider integrations | provider, operation, errorCode, durationMs |
| Catalog ingestion | entityKind, outcome, entityCount, durationMs |

Do not use `requestId`, `taskId`, or `entityRef` as Prometheus metric labels because their cardinality can grow without bound. These IDs belong in logs and traces; metrics should use low-cardinality labels such as `plugin`, `operation`, `provider`, and `outcome`.

## 14. Testing Log Quality

Logs should also be tested. A feature may work while its logs omit `taskId`, leak secrets, or fail to record `outcome` on error.

### 14.1. Unit Testing a Custom Action

You can pass a logger test double into the context and verify events:

~~~ts
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import { createDeploymentProvisionAction } from './deploymentProvision';

it('logs task and step context when provisioning succeeds', async () => {
  const logger = {
    child: jest.fn().mockReturnThis(),
    info: jest.fn(),
    warn: jest.fn(),
    error: jest.fn(),
    debug: jest.fn(),
  };

  const action = createDeploymentProvisionAction({
    provisionDeployment: jest.fn().mockResolvedValue({
      id: 'deployment-test-001',
    }),
  });
  const context = createMockActionContext({
    input: {
      entityRef: 'component:default/payment-service',
      environment: 'staging',
    },
  });

  await action.handler({
    ...context,
    logger: logger as any,
    task: { id: 'task-test-001' },
    step: { id: 'provision', name: 'Provision deployment' },
    metadata: { name: 'create-payment-service' },
  });

  expect(logger.child).toHaveBeenCalledWith(
    expect.objectContaining({
      taskId: 'task-test-001',
      stepId: 'provision',
    }),
  );
});
~~~

This is an illustrative test pattern; add mocks for `provisionDeployment` and outputs according to your actual action's test harness.

### 14.2. JSON Log Integration Testing

In a backend test environment:

1. Inject a root logger writing to a test transport.
2. Call a plugin endpoint.
3. Collect the log output.
4. Parse each JSON line.
5. Verify `plugin`, `component`, `requestId`, `operation`, and `outcome` fields.
6. Verify no test token or secret appears.

### 14.3. Testing Scaffolder Task Logs

- Run a template fixture.
- Log from the custom action via `ctx.logger`.
- Read task events or the event stream.
- Verify the logs contain the required task ID and step context.
- Verify a completion event is emitted when the task finishes.
- Check task read permissions against policy.

### 14.4. Testing Redaction

Create a dummy test secret such as `TEST_TOKEN_DO_NOT_LOG` and pass it through the logging code. Verify that the value does not appear in JSON output, task events, or error messages.

## 15. Operating Logs in Production

### 15.1. Controlling Volume

- Use `info` for significant milestones.
- Use `debug` for details enabled only during investigation.
- Do not log every item inside a large loop.
- Summarize batches with counts and duration.
- Apply intentional sampling for high-volume requests.
- Rate-limit repetitive logs during widespread provider outages.

### 15.2. Retention and Access Control

Configure retention according to operational needs and data regulations. Log read access can be broader than Backstage access because centralized logs contain information from many plugins. Restrict who can access logs, audit log access, and segregate sensitive logs.

### 15.3. Alerting on Signals

Alerts should be based on rates and trends, not just raw counts:

- Abnormal spike in error rate by plugin.
- Request p95 exceeding threshold.
- Continuous increase in Scaffolder task failures.
- Increase in provider timeouts or 429s.
- Growing Catalog ingestion backlog.
- Scheduled tasks with no recent successful run.

Combine logs with metrics and traces. Logs show specific events; metrics show trends; traces show the path and timing of an operation.

### 15.4. Timestamps and Time Synchronization

Maintain ISO 8601 timestamps and synchronize clocks across backend nodes, container hosts, and logging systems. In production, Backstage JSON logs include a `timestamp` field; do not extract dates from the message to build indices.

## 16. Common Design Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Logging only free-form messages | Cannot filter by entity/task/request | Add structured metadata |
| Omitting plugin/component | Hard to trace log source | Use plugin logger and component child logger |
| Creating a global logger for all requests | Metadata leaks across requests | Create a request-scoped child logger |
| Omitting taskId/stepId | Hard to debug failed templates | Use ctx.task.id and ctx.step |
| Logging full input | Leaks secrets and personal data | Select only needed fields |
| Using error for every situation | Noisy alerts | Distinguish warn and error |
| Logging every record | High volume and cost | Log per batch |
| Using IDs as metric labels | Unbounded cardinality growth | Keep IDs in logs/traces |
| Overriding root logger without timestamp | Pipelines lose event time | Preserve timestamp and JSON format |
| Dropping redaction in custom logger | Leaks credentials | Keep secret redaction and test it |
| Confusing task events with audit events | Missing audit evidence or diagnostic logs | Use each stream for its intended purpose |
| Assuming requestId automatically links tasks | Cannot find tasks after request ends | Record taskId and link explicitly if needed |

## 17. Structured Logging Implementation Workflow for DEVOPS_BACKSTAGE

~~~mermaid
flowchart TD
    A["Select critical plugins/operations"] --> B["Define shared field schema"]
    B --> C["Inject coreServices.logger"]
    C --> D["Create component child loggers"]
    D --> E["Attach requestId or taskId/stepId"]
    E --> F["Log outcome and duration"]
    F --> G["Review for secrets/PII"]
    G --> H["Test JSON output and redaction"]
    H --> I["Configure root logger"]
    I --> J["Collect stdout into log collector"]
    J --> K["Build queries, dashboards, and alerts"]
~~~

Implementation steps:

1. Select critical flows such as Catalog ingestion, Scaffolder publish, and deployment status.
2. Standardize field names: `plugin`, `component`, `operation`, `requestId`, `taskId`, `entityRef`, `outcome`, and `durationMs`.
3. Inject `coreServices.logger` in each backend plugin.
4. Use child loggers scoped by component, request, or task.
5. Log start, completion, and error events at business boundaries.
6. Never log raw request bodies, tokens, or secrets.
7. Configure `backend.logger` level, `meta`, and `overrides`.
8. Verify JSON output, timestamps, and redaction.
9. Collect stdout through a log agent/collector.
10. Create queries by `plugin`, `requestId`, `taskId`, and `entityRef`.
11. Set up alerts for error rate, latency, and task failures.
12. Review log volume and retention after deployment.

## 18. Capstone Lab

Add structured logging for the creation and deployment flow of `payment-service`:

1. Inject `coreServices.logger` into the deployment backend plugin.
2. Create a child logger with `component=deployment-status`.
3. Add `requestId` to the deployment-status read endpoint and return the ID in a response header.
4. Record `operation`, `entityRef`, `outcome`, and `durationMs`.
5. Write the custom Scaffolder action `acme:deployment:provision`.
6. Attach `taskId`, `stepId`, `actionId`, and `templateName` to the child logger.
7. Log the start, completion, and failure milestones of the action.
8. Distinguish operational logs from task events and audit events.
9. Configure `backend.logger` with environment metadata and appropriate log levels.
10. Write a test verifying JSON logs contain the required fields.
11. Write a test verifying a dummy token does not appear in logs.
12. Collect stdout in staging and query by `requestId`/`taskId`.
13. Create a dashboard for the deployment plugin and Scaffolder.
14. Define alerts when provider error rate spikes or tasks fail consecutively.

**Expected outcome:** learners can design and implement structured logging for a Backstage backend, correlate logs by plugin/request/Scaffolder task, separate task events from audit events, protect sensitive data, and feed logs into the centralized observability system of DEVOPS_BACKSTAGE.

## References

- [Backstage – Logger Service](https://backstage.io/docs/backend-system/core-services/logger/)
- [Backstage – Root Logger Service](https://backstage.io/docs/backend-system/core-services/root-logger/)
- [Backstage – Backend Services](https://backstage.io/docs/backend-system/architecture/services/)
- [Backstage – Observability](https://backstage.io/docs/plugins/observability/)
- [Backstage – Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage – Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/)
- [Backstage – useTaskEventStream API](https://backstage.io/api/stable/functions/_backstage_plugin-scaffolder-react.index.useTaskEventStream.html)
- [Backstage – LoggerService API](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.LoggerService.html)
- [Backstage – ActionContext API](https://backstage.io/api/next/types/_backstage_plugin-scaffolder-node.index.ActionContext.html)
- [Backstage – Tracing Service](https://backstage.io/docs/backend-system/core-services/tracing/)
- [Backstage – Monitoring your deployment](https://backstage.io/docs/golden-path/deployment/monitoring/)
- [OpenTelemetry – Logs](https://opentelemetry.io/docs/concepts/signals/logs/)
