# Managing Connectors via REST API: Create, Update Config, and Check Status

In the **KAFKA** module, learners build event streaming systems with Apache Kafka; understand topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implement Java/Spring Kafka event flows handling retries, ordering, and transactions; integrate Kafka Connect/Streams; and monitor, optimize, and recover clusters. This lesson guides you through managing Kafka Connect connectors via the REST API: creating connectors, updating configurations, monitoring connector/task status, pausing, resuming, restarting, and deleting connectors.

Kafka Connect exposes an HTTP REST API on its workers to administer source and sink integration flows. This API manages connector configurations and lifecycles; actual data is still read from external systems by source connectors or written to destination systems by sink connectors. In distributed mode, configurations are shared through Kafka and tasks can run on different workers. Therefore, a successful REST command only confirms the administrative action was accepted or completed by the endpoint; you must check task status and output data to verify the pipeline is working.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain the role of the Kafka Connect REST API and distinguish it from the Kafka Admin API.
- Identify Connect worker REST endpoints and how to invoke them in distributed mode.
- List connectors and view current configurations.
- Create connectors with `POST /connectors`.
- Inspect plugins and validate configurations prior to creation.
- Replace entire connector configurations with `PUT /connectors/{name}/config`.
- Monitor connector status, task status, and errors via the REST API.
- Pause, resume, restart, and delete connectors properly.
- Handle HTTP status codes, timeouts, plugin errors, and worker errors.
- Invoke the REST API using `curl`, Java `HttpClient`, and Spring `RestClient`.
- Secure the REST API, manage secrets, and configure Kafka permissions for Connect workers.
- Establish an administrative workflow with auditing, desired-state verification, and post-change data checks.

## 2. Where does the Kafka Connect REST API live?

Kafka Connect workers start an HTTP REST server to accept administrative commands. The default port is usually 8083, though it can be changed in worker configuration.

Examples:

~~~text
http://connect-1:8083
http://connect-2:8083
~~~

In distributed mode, multiple workers join the same Connect cluster. Each worker has its own REST endpoint; operations requiring cluster coordination are handled and forwarded to the appropriate coordinating worker. Thus, administrative clients can typically call any active worker REST endpoint rather than manually locating where a task is running.

~~~mermaid
flowchart TD
    A[Admin UI / CI pipeline] --> R[Connect REST API]
    R --> W1[Worker 1]
    R --> W2[Worker 2]
    W1 <--> K[(Kafka Connect internal topics)]
    W2 <--> K
    W1 --> T1[Connector / tasks]
    W2 --> T2[Connector / tasks]
    T1 --> S[Source system or sink system]
    T2 --> S
~~~

In the diagram, internal topics store configs, offsets, and status for the Connect cluster. Workers coordinate to distribute connectors/tasks and recover state when a worker stops.

### 2.1. Distributed mode and standalone mode

| Characteristic | Standalone mode | Distributed mode |
|---|---|---|
| Workers | Single process managing connectors locally | Multiple workers belonging to the same Connect cluster |
| Configuration | Typically passed via files or worker launch command | Managed via REST API and stored in the config topic |
| Task placement | Inside the standalone worker | Can be distributed across multiple workers |
| Fault tolerance | Process stopping stops connectors | Remaining workers can take over tasks after cluster rebalance |
| REST API | Manages local worker/connectors | REST API coordinates configs across the entire cluster |

This lesson focuses on the distributed mode REST API because it is standard for multi-worker deployments. Many endpoints also work in standalone mode, though distribution and state persistence differ.

### 2.2. Configuring the REST listener

Workers need listener and advertised address configurations suitable for their environment. Exact host, port, and advertised address properties depend on the Kafka Connect version and deployment setup.

Illustrative config example:

~~~properties
rest.host.name=0.0.0.0
rest.port=8083
rest.advertised.host.name=connect-1.internal
rest.advertised.port=8083
~~~

Do not advertise a hostname that only resolves inside one container if other workers or clients on different networks need to reach it. Verify DNS, firewalls, service discovery, and routing between workers.

### 2.3. The REST API is not the data plane

The REST API is used to manage connectors:

- Create and update configurations.
- Inspect connector/task status.
- Pause, resume, restart, and delete.

The REST API does not carry source/sink records through the admin HTTP client. Connector tasks are the components reading or writing data per configuration. Do not use REST endpoints to replace Kafka producers/consumers or the Kafka broker protocol.

## 3. Common connector management endpoints

Assume the Connect REST base URL is `http://localhost:8083`.

| HTTP method | Endpoint | Purpose |
|---|---|---|
| GET | `/connectors` | List connectors |
| POST | `/connectors` | Create a connector |
| GET | `/connectors/{name}` | View connector info and tasks |
| GET | `/connectors/{name}/config` | View connector configuration |
| PUT | `/connectors/{name}/config` | Replace connector configuration |
| GET | `/connectors/{name}/status` | View connector and task status |
| GET | `/connectors/{name}/tasks` | List connector tasks |
| GET | `/connectors/{name}/tasks/{taskId}/status` | View status of a single task |
| PUT | `/connectors/{name}/pause` | Pause connector |
| PUT | `/connectors/{name}/resume` | Resume connector |
| POST | `/connectors/{name}/restart` | Restart connector |
| DELETE | `/connectors/{name}` | Delete connector |
| GET | `/connector-plugins` | List connector plugins |
| PUT | `/connector-plugins/{connectorType}/config/validate` | Validate config against plugin |

Endpoints and query parameters can vary by Kafka Connect version. Consult the REST API reference for the exact worker version before automating.

## 4. Checking workers and plugins before creating a connector

Before submitting a configuration, confirm the worker REST API is reachable and the required plugin is installed.

### 4.1. Checking the REST endpoint

~~~bash
curl -i http://localhost:8083/
~~~

If the connection fails:

- Check whether the worker process is running.
- Check the REST port and bind address.
- Check DNS, network policies, firewalls, or container port mappings.
- Check TLS and authentication if the endpoint is protected.
- Check worker startup logs for configuration errors.

Some deployments do not return meaningful administrative info on the root endpoint. You can query the connectors listing endpoint directly:

~~~bash
curl -i http://localhost:8083/connectors
~~~

### 4.2. Listing plugins

~~~bash
curl -s http://localhost:8083/connector-plugins
~~~

Example output:

~~~json
[
  {
    "class": "org.apache.kafka.connect.file.FileStreamSourceConnector",
    "type": "source",
    "version": "3.8.0"
  },
  {
    "class": "org.apache.kafka.connect.file.FileStreamSinkConnector",
    "type": "sink",
    "version": "3.8.0"
  }
]
~~~

Actual output depends on installed plugins and versions. If the connector class does not appear, the worker has not loaded the plugin or the plugin is not inside `plugin.path`.

In distributed mode, install the same plugin and compatible version on every worker that can receive tasks. If only one worker has the plugin, tasks may be assigned to another worker and fail with class-not-found errors.

### 4.3. Plugin path

Workers use `plugin.path` to locate connector, converter, and transform plugins.

~~~properties
plugin.path=/opt/kafka/plugins,/usr/local/share/kafka/plugins
~~~

After installing or updating a plugin, restart workers following your deployment procedure. Check logs to confirm the plugin was discovered without dependency conflicts.

For example, the `FileStream` connector in hands-on exercises requires the corresponding plugin to be present in the Kafka Connect distribution or installed into `plugin.path`. File paths must exist on whichever worker is assigned the task; in multi-worker clusters, use consistently deployed volumes or filesystems.

## 5. Creating a connector with `POST /connectors`

To create a connector, send a `POST` to `/connectors` with JSON containing two fields:

- `name`: unique identifier for the connector in the Connect cluster.
- `config`: connector configuration map as string key/value pairs.

Example creating a FileStream Source Connector reading a file and writing to topic `orders.raw`:

~~~json
{
  "name": "orders-file-source",
  "config": {
    "connector.class": "org.apache.kafka.connect.file.FileStreamSourceConnector",
    "tasks.max": "1",
    "file": "/tmp/orders.txt",
    "topic": "orders.raw"
  }
}
~~~

Call the REST API:

~~~bash
curl -i -X POST -H "Content-Type: application/json" --data-binary @orders-file-source.json http://localhost:8083/connectors
~~~

On Windows PowerShell, use `curl.exe` when calling the actual `curl` binary:

~~~powershell
curl.exe -i -X POST -H "Content-Type: application/json" --data-binary "@orders-file-source.json" http://localhost:8083/connectors
~~~

On success, the REST API typically returns `HTTP 201 Created` and the connector details. If the name already exists, the request usually returns a conflict. Inspect the existing connector before deciding to update.

### 5.1. Configuration fields

| Property | Meaning |
|---|---|
| `name` | Connector name managed inside the Connect cluster. |
| `connector.class` | Class name implementing the connector plugin. |
| `tasks.max` | Maximum number of tasks requested for the connector. |
| `file` | Path of the file read by `FileStreamSourceConnector`. |
| `topic` | Target Kafka topic for source records. |

This is a sample configuration for learning the REST API, not a production configuration for file integration. Real connectors may require database endpoints, credentials, schemas, converters, topic mappings, or various plugin-specific parameters.

### 5.2. `tasks.max` does not guarantee an exact task count

`tasks.max` is the desired upper limit on tasks. The connector decides how many tasks it can divide work into based on plugin type, number of data sources, and configuration.

For example, a connector may create only one task even when `tasks.max` is set to 8. Inspect the `tasks` and `status` endpoints to see the actual task count.

### 5.3. Idempotent connector creation at the admin layer

`POST /connectors` is not an upsert. If the name already exists:

1. `GET /connectors/{name}/config`.
2. Compare against the desired config.
3. If changes are needed, use `PUT /connectors/{name}/config`.
4. `GET /connectors/{name}/status` to verify tasks are running again.

Do not delete and recreate a connector just to change one property when the config update API handles it.

## 6. Validating configuration before creation

Kafka Connect provides a configuration validation endpoint per connector plugin:

~~~text
PUT /connector-plugins/{connectorType}/config/validate
~~~

Example:

~~~bash
curl -i -X PUT -H "Content-Type: application/json" --data-binary @orders-file-source-config.json http://localhost:8083/connector-plugins/org.apache.kafka.connect.file.FileStreamSourceConnector/config/validate
~~~

The body is the connector config map itself, without the outer `name` and `config` wrapper used in `POST /connectors`.

Example body:

~~~json
{
  "connector.class": "org.apache.kafka.connect.file.FileStreamSourceConnector",
  "tasks.max": "1",
  "file": "/tmp/orders.txt",
  "topic": "orders.raw"
}
~~~

The validation output typically contains:

- Recognized config keys.
- Current values.
- Valid status.
- List of error messages.
- Dependent fields or recommended values per plugin.

Validation catches missing required fields, wrong data types, or invalid values. However, validation does not prove that databases, files, APIs, or Kafka topics are reachable when tasks run.

## 7. Listing and viewing connector info

### 7.1. Listing connector names

~~~bash
curl -s http://localhost:8083/connectors
~~~

Example output:

~~~json
[
  "orders-file-source",
  "payments-jdbc-source",
  "shipments-sink"
]
~~~

The list of names helps locate existing connectors before creating or updating.

### 7.2. Viewing connector information

~~~bash
curl -s http://localhost:8083/connectors/orders-file-source
~~~

This endpoint returns connector details and tasks declared in the current configuration. To fetch only the configuration map, use the `config` endpoint.

### 7.3. Viewing connector configuration

~~~bash
curl -s http://localhost:8083/connectors/orders-file-source/config
~~~

The result is a configuration map:

~~~json
{
  "connector.class": "org.apache.kafka.connect.file.FileStreamSourceConnector",
  "tasks.max": "1",
  "file": "/tmp/orders.txt",
  "topic": "orders.raw"
}
~~~

Returned configurations may mask or substitute sensitive values depending on worker version masking or `ConfigProvider`. Do not assume `GET config` always returns plaintext secrets or can be reused verbatim as a backup without verification.

## 8. Updating configuration with `PUT /connectors/{name}/config`

To update configuration, send a `PUT` to:

~~~text
PUT /connectors/orders-file-source/config
~~~

The body is the complete new configuration map, without the `name`/`config` wrapper.

~~~json
{
  "connector.class": "org.apache.kafka.connect.file.FileStreamSourceConnector",
  "tasks.max": "2",
  "file": "/data/orders-current.txt",
  "topic": "orders.raw"
}
~~~

`curl` command:

~~~bash
curl -i -X PUT -H "Content-Type: application/json" --data-binary @orders-file-source-config.json http://localhost:8083/connectors/orders-file-source/config
~~~

### 8.1. `PUT` replaces the entire config

`PUT /config` replaces the connector's configuration with the submitted map. Do not treat it as a `PATCH` updating a single field.

When updating, include all required fields:

- `connector.class`.
- `tasks.max`.
- Required plugin fields.
- Optional fields the application needs to keep.
- Converters, transforms, or security settings if present in connector config.

If you send only `tasks.max` and omit `file`, `topic`, or JDBC URL, the new config will lack required fields and the connector will transition to `FAILED` or fail to start.

### 8.2. Updates can recreate tasks

When config changes, the Connect cluster may stop and recreate tasks with the new config, and redistribute tasks across workers.

Impact depends on connector type and changed fields:

- Tasks may pause processing temporarily.
- Sources may resume from saved offsets.
- Sinks may re-read uncommitted or unacknowledged records.
- Changing topic mappings or database queries can alter data scope.
- Changing task counts can alter parallelism and processing order.

Before updating production, assess connector semantics, offset behavior, and replay safety. For sinks, destination systems should support idempotency or upserts if connectors may retry records.

### 8.3. Post-update verification

After a successful `PUT`:

1. `GET /connectors/{name}/config` to verify the saved configuration.
2. `GET /connectors/{name}/status` to inspect the connector and tasks.
3. Inspect worker logs if any task is `FAILED`.
4. Check source/sink metrics and actual data.
5. Monitor lag or throughput after tasks are redistributed.

Do not treat `HTTP 200` as proof that all tasks are `RUNNING` and data is flowing through the pipeline.

## 9. Viewing connector and task status

Key endpoint:

~~~text
GET /connectors/{name}/status
~~~

Example:

~~~bash
curl -s http://localhost:8083/connectors/orders-file-source/status
~~~

Illustrative output:

~~~json
{
  "name": "orders-file-source",
  "connector": {
    "state": "RUNNING",
    "worker_id": "connect-1:8083"
  },
  "tasks": [
    {
      "id": 0,
      "state": "RUNNING",
      "worker_id": "connect-2:8083"
    }
  ],
  "type": "source"
}
~~~

Key fields:

| Field | Meaning |
|---|---|
| `name` | Connector name. |
| `connector.state` | Connector instance state. |
| `connector.worker_id` | Worker running the connector instance. |
| `tasks` | List of tasks and each task's state. |
| `tasks[].id` | Task ID within the connector. |
| `tasks[].state` | Task state. |
| `tasks[].worker_id` | Worker running the task. |
| `type` | Connector type, usually `source` or `sink`. |

When `FAILED`, the response may include a `trace` or error details depending on version. Retrieve the corresponding worker logs for the full stack trace.

### 9.1. Common states

| State | General meaning |
|---|---|
| `RUNNING` | Connector or task is running. |
| `PAUSED` | Connector/task is paused. |
| `FAILED` | Connector/task has failed. |
| `UNASSIGNED` | Not yet assigned to a worker or distribution incomplete. |
| `RESTARTING` | Currently restarting if the version displays this state. |

Intermediate names and states can vary by Connect version. Interpret state together with component type and observation timing.

### 9.2. Connector `RUNNING` while task is `FAILED`

The connector instance can report `RUNNING` while one or more tasks are `FAILED`. Therefore, inspect every task rather than reading `connector.state` alone.

~~~text
Connector: RUNNING
Task 0: RUNNING
Task 1: FAILED
Task 2: RUNNING
~~~

In this situation, the pipeline processes only the portion of work owned by surviving tasks. A connector whose overall state is `RUNNING` does not mean all data is being synchronized.

### 9.3. Inspecting individual tasks

~~~bash
curl -s http://localhost:8083/connectors/orders-file-source/tasks
~~~

Inspect status of task 0:

~~~bash
curl -s http://localhost:8083/connectors/orders-file-source/tasks/0/status
~~~

These endpoints are helpful when a connector has many tasks and you need to identify which worker is running a failing task.

## 10. Pausing and resuming a connector

Pausing halts connector execution and its associated tasks:

~~~bash
curl -i -X PUT http://localhost:8083/connectors/orders-file-source/pause
~~~

Resuming restarts execution:

~~~bash
curl -i -X PUT http://localhost:8083/connectors/orders-file-source/resume
~~~

Pausing is useful when:

- The destination system is under maintenance.
- A sink must pause prior to a schema change.
- Investigating data errors.
- Temporarily pausing a source while inspecting upstream.
- Controlling load prior to deploying changes.

### 10.1. Pause does not mean delete

Pausing preserves connector configuration and managed state in the Connect cluster. Resuming can continue from the connector's saved offsets, depending on connector semantics.

Pausing does not:

- Delete the connector.
- Delete Kafka topics.
- Delete connector offsets.
- Delete data in source or destination systems.

Do not use pause as a substitute for backups or configuration changes.

### 10.2. Checking status after pause/resume

Pause/resume commands may return before all tasks finish transitioning states. Poll the `status` endpoint until the connector and tasks reach the desired state or hit an operational timeout.

Example:

~~~bash
curl -s http://localhost:8083/connectors/orders-file-source/status
~~~

If tasks remain `RUNNING` after pausing, wait within a reasonable bound, then check worker logs and connector status. Avoid sending repeated pause/resume requests back-to-back, which complicates observing task lifecycles.

## 11. Restarting a connector or task

When a task is `FAILED` due to a transient error that has been resolved, it can be restarted.

Restart connector:

~~~bash
curl -i -X POST http://localhost:8083/connectors/orders-file-source/restart
~~~

Some versions support query parameters to also restart tasks and target only `FAILED` components:

~~~bash
curl -i -X POST "http://localhost:8083/connectors/orders-file-source/restart?includeTasks=true&onlyFailed=true"
~~~

Common meanings:

- `includeTasks=true`: requests restarting tasks belonging to the connector too.
- `onlyFailed=true`: restarts only `FAILED` components rather than all of them.

Confirm query parameter support in your running Connect version. After restarting, re-check connector status and task statuses.

### 11.1. Restarting does not fix root causes

If a task is `FAILED` due to:

- Wrong database credentials.
- Missing plugin dependencies.
- Incompatible schemas.
- Missing topics or missing ACLs.
- Bad database queries.
- Destination API returning permanent data errors.

Then restarting will cause the task to fail again immediately. Before restarting, inspect the error trace and fix the relevant configuration or dependency.

### 11.2. Restarting an individual task

Some versions expose a task restart endpoint:

~~~text
POST /connectors/{name}/tasks/{taskId}/restart
~~~

Example:

~~~bash
curl -i -X POST http://localhost:8083/connectors/orders-file-source/tasks/0/restart
~~~

Verify the API reference for your exact version before using. After restart, a task may be reassigned and its `worker_id` can change.

## 12. Deleting a connector with `DELETE`

Delete connector:

~~~bash
curl -i -X DELETE http://localhost:8083/connectors/orders-file-source
~~~

This tells Connect to remove the connector configuration and stop associated tasks. It does not delete Kafka topics, database tables, or data in external systems.

Before deleting:

1. Verify the target Connect cluster.
2. Verify the exact connector name.
3. Check whether the connector serves a production pipeline.
4. Determine whether downstream systems still depend on the data.
5. Save configs and required operational details.
6. Confirm change/decommission approval.
7. Log an audit trail of requester and outcome.

Connector offsets are stored separately in the offset storage topic. Do not assume `DELETE` on a connector erases all offsets or source/destination data. Offset management/reset behavior has separate APIs and depends on Connect version and connector type.

### 12.1. Post-delete verification

After `DELETE`:

- `GET /connectors` to confirm the name is gone from the list.
- Confirm tasks have stopped.
- Confirm source/sink no longer generates requests.
- Verify topics and destination data under separate retention policies.
- Archive configs, offsets, or audit records if required by process.

If the client times out during `DELETE`, re-check the list and status before retrying. The request may have succeeded even if the response was lost.

## 13. HTTP status codes and REST error handling

Common codes:

| HTTP status | Common meaning | How to handle |
|---|---|---|
| `200 OK` | `GET` or update returned successfully | Read body and verify state. |
| `201 Created` | Connector created | Record name and check status. |
| `202 Accepted` | Pause, resume, or restart accepted for processing | Poll status to confirm state transition. |
| `204 No Content` | Deletion succeeded, no body | Re-check connector list. |
| `400 Bad Request` | Invalid JSON or connector config | Read error message and validation result. |
| `401 Unauthorized` | Missing or invalid authentication credentials | Check REST endpoint auth. |
| `403 Forbidden` | Principal lacks permission for REST operation | Check REST authorization policy. |
| `404 Not Found` | Connector, task, or endpoint does not exist | Check name and API version. |
| `409 Conflict` | Connector name already exists or state forbids operation | `GET` connector and decide `PUT`/retry. |
| `5xx` | Worker, plugin, broker, or cluster error | Check worker logs, broker health, and retry with control. |

Exact codes can vary by endpoint and version. Never rely solely on status code; read the response body for the error message.

### 13.1. Timeouts and ambiguous outcomes

If an HTTP client times out after sending `POST` or `PUT`, the server may have already processed the request. Before resending:

- `GET /connectors`.
- `GET /connectors/{name}/config`.
- `GET /connectors/{name}/status`.
- Compare desired config against actual state.

For `POST` create, blind retries may hit a conflict because the connector was already created. For `PUT`, resending the same desired config is usually more controllable, though reconfiguration impacts must still be considered.

### 13.2. Retrying REST requests

Do not retry every error code:

- `400`: fix request/config first.
- `401`/`403`: fix authentication/authorization.
- `404`: check connector name or endpoint.
- `409`: inspect current state.
- `429`: respect `Retry-After` if returned by a proxy/API gateway.
- `5xx` or network timeout: bounded retries with exponential backoff and jitter after checking operation state.

For `DELETE` and restarts, always verify state before retrying because these operations have side effects.

## 14. Example managing connectors with Java `HttpClient`

Java 11+ includes `HttpClient` to call the REST API without external HTTP libraries.

Example creating a connector:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ConnectRestClient {

    private final HttpClient client;
    private final String baseUrl;

    public ConnectRestClient(String baseUrl) {
        this.baseUrl = baseUrl;

        this.client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .build();
    }

    public HttpResponse<String> createConnector(
        String connectorJson
    ) throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(baseUrl + "/connectors"))
            .timeout(Duration.ofSeconds(15))
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                connectorJson,
                StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (response.statusCode() != 201) {
            throw new IllegalStateException(
                "Create connector failed: HTTP "
                + response.statusCode()
                + " body=" + response.body()
            );
        }

        return response;
    }

    public HttpResponse<String> getStatus(
        String connectorName
    ) throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                baseUrl + "/connectors/" + connectorName + "/status"
            ))
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        return client.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );
    }

    public HttpResponse<String> updateConfig(
        String connectorName,
        String configJson
    ) throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                baseUrl + "/connectors/" + connectorName + "/config"
            ))
            .timeout(Duration.ofSeconds(15))
            .header("Content-Type", "application/json")
            .PUT(HttpRequest.BodyPublishers.ofString(
                configJson,
                StandardCharsets.UTF_8
            ))
            .build();

        return client.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );
    }
}
~~~

Usage:

~~~java
String connectorJson = """
{
  "name": "orders-file-source",
  "config": {
    "connector.class": "org.apache.kafka.connect.file.FileStreamSourceConnector",
    "tasks.max": "1",
    "file": "/tmp/orders.txt",
    "topic": "orders.raw"
  }
}
""";

ConnectRestClient connect =
    new ConnectRestClient("http://localhost:8083");

var created = connect.createConnector(connectorJson);
System.out.println(created.body());

var status = connect.getStatus("orders-file-source");
System.out.println(status.statusCode());
System.out.println(status.body());
~~~

This example uses unencrypted HTTP for lab purposes. Production requires configuring TLS and authentication according to the REST security layer. Also URL-encode connector names if names can contain special characters; restrict names using a simple naming convention.

## 15. Spring integration with `RestClient`

In Spring Framework 6.1 / Spring Boot 3.2+, `RestClient` can be used to invoke the Connect REST API.

Base URL configuration:

~~~yaml
kafka:
  connect:
    base-url: http://connect-1.internal:8083
~~~

Bean declaration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.web.client.RestClient;

@Configuration
public class ConnectRestConfiguration {

    @Bean
    RestClient connectRestClient(
        RestClient.Builder builder,
        Environment environment
    ) {
        String baseUrl =
            environment.getRequiredProperty("kafka.connect.base-url");

        return builder
            .baseUrl(baseUrl)
            .build();
    }
}
~~~

Service calling the API:

~~~java
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

import java.util.Map;

@Service
public class ConnectManagementService {

    private final RestClient restClient;

    public ConnectManagementService(RestClient restClient) {
        this.restClient = restClient;
    }

    public String createConnector(
        Map<String, Object> request
    ) {
        return restClient.post()
            .uri("/connectors")
            .contentType(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(String.class);
    }

    public String getConnectorStatus(String name) {
        return restClient.get()
            .uri("/connectors/{name}/status", name)
            .retrieve()
            .body(String.class);
    }

    public void pauseConnector(String name) {
        restClient.put()
            .uri("/connectors/{name}/pause", name)
            .retrieve()
            .toBodilessEntity();
    }

    public void resumeConnector(String name) {
        restClient.put()
            .uri("/connectors/{name}/resume", name)
            .retrieve()
            .toBodilessEntity();
    }
}
~~~

In real applications, use DTOs instead of `Map` to validate requests, classify responses, and prevent callers from passing arbitrary connector classes or sensitive configs. Configure authentication, TLS, timeouts, and error handlers on `RestClient` per environment.

If using older Spring versions, `RestTemplate` or `WebClient` can be used. The REST client only calls the management API; it does not replace Kafka Connect workers and does not execute connector tasks.

## 16. Secrets and REST API security

Connector configs can hold database passwords, API tokens, private keys, or destination system credentials. The REST API is a sensitive management surface: anyone permitted to edit connectors can alter data flows, read source data, or write data to other systems.

Principles:

- Do not expose the Connect REST API directly to the Internet.
- Place REST endpoints inside an internal admin network or behind a protected gateway.
- Use TLS to encrypt connections.
- Enable authentication/authorization via a REST protection mechanism suited to your deployment.
- Use REST extensions or a controlled reverse proxy if identity integration is needed.
- Restrict create/update/delete connector permissions by role.
- Audit all config changes, pauses, resumes, restarts, and deletions.
- Never log verbatim secrets or entire sensitive configs.
- Use `ConfigProvider` to fetch secrets from files/secret managers instead of sending plaintext passwords in JSON.
- Protect Kafka broker ACLs for the principal used by Connect workers.

Securing Kafka brokers does not automatically secure the HTTP REST endpoint. Both layers must be configured separately.

### 16.1. Kafka ACLs for Connect workers

Connect workers need permissions on:

- Internal config topic.
- Internal offset topic.
- Internal status topic.
- Kafka topics written to by source connectors.
- Kafka topics read by sink connectors.
- Other resources depending on connectors, converters, and plugins.

Use a dedicated principal for Connect workers and grant permissions tailored to each connector workload. Avoid using a superuser for all connectors unless necessary.

### 16.2. Internal topics in distributed mode

Distributed workers use internal topics:

| Worker config | Purpose |
|---|---|
| `config.storage.topic` | Stores connector and task configs. |
| `offset.storage.topic` | Stores source connector offsets. |
| `status.storage.topic` | Stores connector/task statuses. |

These topics must be configured for durability, replication, and compaction. In production, pre-create them with an appropriate replication factor, such as 3 when the cluster has enough brokers and failure domains.

Never manually delete or edit these internal topics while the Connect cluster is running. Doing so can cause workers to lose configs, offsets, or status and require a dedicated recovery procedure.

## 17. Observing status is not enough to verify data

REST status reports what state the connector/tasks are in, but it does not prove records are successfully reaching the destination system.

For example, both connector and tasks can be `RUNNING` while:

- The source has no new data.
- The file path is not being updated.
- A JDBC query returns 0 rows.
- The sink is slowed by downstream throttling.
- Records fail in converters or SMTs.
- No consumer is verifying the target topic.

Combine status with:

- Worker logs and task error traces.
- Connect JMX metrics.
- Source record poll rate.
- Sink record write rate.
- Error/retry/dead-letter metrics if supported by the plugin.
- Kafka topic offsets and consumer lag.
- Actual data checks at the source or destination.

### 17.1. Checklist for verifying a `RUNNING` connector

1. Connector state is `RUNNING`.
2. All expected tasks are `RUNNING`.
3. `worker_id` is expected and that worker is healthy.
4. Source/sink metrics show appropriate activity.
5. No recurring errors in worker logs.
6. Kafka topic or destination system shows new data.
7. Offsets advance as expected.
8. No steadily growing backlog or retries.

If tasks are `RUNNING` but data is not moving, investigate connector-specific behavior rather than restarting repeatedly.

## 18. Safe connector change workflow

An administrative workflow suitable for CI/CD or internal admin portals:

~~~mermaid
flowchart TD
    A[Receive change request] --> B[Check Connect cluster]
    B --> C[GET connector config and status]
    C --> D[Validate plugin config]
    D --> E{Config valid?}
    E -->|No| F[Return error and stop]
    E -->|Yes| G[PUT full connector config]
    G --> H[Poll connector/task status]
    H --> I{All required tasks RUNNING?}
    I -->|No| J[Read worker logs and error trace]
    I -->|Yes| K[Verify actual records/offsets]
    K --> L{Data flow healthy?}
    L -->|No| J
    L -->|Yes| M[Record audit and complete]
~~~

Concrete steps:

1. Record the requester, connector name, and environment.
2. `GET` current config/status.
3. Save a config snapshot per security policy.
4. Validate the new config via the plugin validation endpoint.
5. Assess the impact of changed fields.
6. `PUT` the full new config.
7. Poll status with a bounded timeout.
8. Inspect tasks, logs, and actual data.
9. On failure, decide whether to roll back config or address root cause.
10. Log audit outcome and timestamp of change.

Rolling back by `PUT`ting the old config is only safe if connector semantics allow it and offsets/source state were not unexpectedly affected. Do not assume a config rollback reverts data already written to Kafka or the destination system.

## 19. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| REST API connection refused | Worker not running, wrong port, or bind address. | Check process, `rest.port`, network, and firewall. |
| `POST /connectors` returns `409` | Connector name already exists. | `GET` config/status and use `PUT` if updating. |
| `POST` returns `400` | Missing config, wrong type, or invalid plugin field. | Call config validation and read response body. |
| Plugin class not found | Plugin not installed or wrong `plugin.path` on assigned worker. | Install plugin uniformly and restart workers per procedure. |
| Connector `RUNNING` but task `FAILED` | Task cannot access source/sink or data error. | Check task status, error trace, and worker logs. |
| After `PUT` config, task not `RUNNING` | Config missing fields or task reconfiguration failed. | `GET` config, validate, and check logs. |
| Pause succeeds but task still `RUNNING` | State transition incomplete or worker still finishing. | Poll status and check logs before issuing further commands. |
| Resume does not recover `FAILED` task | Root cause not fixed. | Fix config/dependency, then restart per policy. |
| Immediately `FAILED` after restart | Plugin, auth, schema, or downstream error persists. | Investigate root cause; avoid endless restart loops. |
| `DELETE` timeout | Server may have processed it but response was lost. | `GET /connectors` to verify before retrying. |
| Task keeps moving across workers | Worker restarts, rebalances, or unstable cluster. | Check worker health, group membership, and internal topics. |
| REST API reachable but broker ACL error | REST authentication and Kafka broker ACLs are separate layers. | Check Connect worker's Kafka principal and permissions. |
| Status `RUNNING` but no data | Source has no records or sink fails to write expected data. | Check metrics, connector logs, offsets, and source/destination systems. |

## 20. Production checklist

Before managing production connectors, verify:

1. Are you targeting the right Connect cluster and REST endpoint?
2. Is the plugin class present on all workers capable of running tasks?
3. Are plugin versions compatible across workers?
4. Does the connector name follow naming conventions?
5. Was the configuration validated prior to creation/update?
6. Does the `PUT` request include the complete required config?
7. Are secrets retrieved via `ConfigProvider` or secret manager?
8. Does the REST API enforce TLS and proper authentication/authorization?
9. Do Connect worker Kafka ACLs follow least privilege?
10. Do config, offset, and status internal topics have proper replication/compaction?
11. Are config snapshots and audit logs captured prior to changes?
12. After `PUT`, are the connector and every task `RUNNING`?
13. Have actual records in Kafka or the destination system been verified?
14. Are timeouts and backoff configured when polling status?
15. Is there a rollback plan for the new configuration?
16. Is `DELETE` protected by confirmation and a connector allowlist?
17. Are worker logs, JMX metrics, and task error traces monitored?

## 21. Hands-on exercises

### Exercise 1: Listing plugins and connectors

1. Start Kafka Connect in distributed mode.
2. Call `GET /connector-plugins`.
3. Call `GET /connectors`.
4. Record plugin classes, versions, and existing connectors.
5. Identify the plugin needed for the exercises.
6. Verify whether the plugin exists on every worker.

### Exercise 2: Creating a `FileStream` Source Connector

1. Prepare an `orders.txt` file at a path readable by the Connect worker.
2. Create JSON config for `FileStreamSourceConnector`.
3. Call the config validation endpoint.
4. Call `POST /connectors`.
5. Call `GET /connectors/orders-file-source/status`.
6. Append lines to the file.
7. Check topic `orders.raw` for new records.
8. Explain why task `RUNNING` alone is insufficient proof that records were written.

### Exercise 3: Updating configuration

1. `GET /connectors/orders-file-source/config`.
2. Change the file path or `tasks.max` in the desired config.
3. Send `PUT /connectors/orders-file-source/config` with the full config.
4. Poll status until tasks stabilize.
5. Verify records continue being read per connector semantics.
6. Observe logs and `worker_id` if tasks were redistributed.

### Exercise 4: Pause and resume

1. Call `PUT /connectors/orders-file-source/pause`.
2. Poll status and verify connector/tasks are `PAUSED`.
3. Append data to the source file.
4. Verify data is not transferred while paused.
5. Call `PUT /connectors/orders-file-source/resume`.
6. Verify records are processed afterward.

### Exercise 5: Restarting a failed task

1. Intentionally configure a wrong file path or topic in the lab environment.
2. Observe connector/task status.
3. Read error trace and worker logs.
4. Fix the configuration.
5. Restart the connector or task per your running version's API.
6. Verify tasks return to `RUNNING` and data flow recovers.

### Exercise 6: Deleting the lab connector

1. `GET` config/status to save a snapshot.
2. Confirm the connector name is the lab connector.
3. Call `DELETE /connectors/orders-file-source`.
4. `GET /connectors` to confirm the connector is gone.
5. Verify the `orders.raw` topic still exists.
6. Explain why deleting a connector does not delete topics or already-written data.

## 22. Self-check questions

1. Which component runs the Kafka Connect REST API?
2. How does the REST API differ from the Kafka Admin API?
3. In distributed mode, why can you call one worker's REST endpoint to manage connectors?
4. Which JSON fields does `POST /connectors` require?
5. Does `tasks.max` guarantee the connector creates that exact number of tasks?
6. Which endpoint lists connector plugins?
7. What structure does the config validation endpoint body expect?
8. Does `PUT /connectors/{name}/config` update one field or replace the entire config?
9. Why should you `GET` config and status after a `PUT`?
10. What does it mean when a connector is `RUNNING` while a task is `FAILED`?
11. How does pausing a connector differ from deleting it?
12. Can restarting a task fix a bad configuration?
13. Does `DELETE` on a connector delete Kafka topics or destination data?
14. Why must REST authentication and Kafka ACLs be configured separately?
15. How should secrets be supplied in connector configs?
16. Why must plugins be present on every worker that can receive tasks?
17. Does `HTTP 202` after pause/resume prove tasks have transitioned state?
18. If `POST` times out, how do you avoid creating duplicate connectors?
19. Why does `RUNNING` status not prove data is actively flowing?
20. What should be checked before deleting a production connector?

## Conclusion

The Kafka Connect REST API is the administrative interface for connectors and tasks on Connect workers. `POST /connectors` creates a connector, `PUT /connectors/{name}/config` replaces the full configuration, and `GET /connectors/{name}/status` reports the state of the connector and each task. Endpoints for pause, resume, restart, and `DELETE` manage connector lifecycles.

In distributed mode, configs and statuses are coordinated through internal topics while tasks can run across multiple workers. Plugins must be installed uniformly on every worker that can receive tasks. After every administrative action, inspect configs, connector/task status, worker logs, and actual data.

Because the REST API is an administrative surface capable of altering data flows, it requires TLS, authentication/authorization, Kafka ACLs, secret management, and auditing. For production, validate configs, save snapshots, apply changes through a controlled workflow, and verify data flow before closing out the operation.

## Key terms to remember

| Term | Meaning |
|---|---|
| Kafka Connect REST API | HTTP API managing connectors and tasks on Connect workers. |
| Connect worker | Process executing connectors and tasks. |
| Distributed mode | Mode where multiple workers coordinate via Kafka internal topics. |
| Connector | Plugin defining how to read from a source or write to a sink. |
| Task | Execution unit of work for a connector. |
| `connector.class` | Plugin class name implementing the connector. |
| `tasks.max` | Maximum number of tasks requested for the connector to create. |
| `POST /connectors` | Endpoint to create a connector. |
| `PUT /connectors/{name}/config` | Endpoint to replace a connector's configuration. |
| `GET /connectors/{name}/status` | Endpoint to view connector and task status. |
| Pause / Resume | Temporarily halt or continue a connector. |
| Restart | Restart a connector or task. |
| Config validation | Validate config against the connector plugin before creating/updating. |
| `plugin.path` | List of paths workers scan to locate plugins. |
| `config.storage.topic` | Internal topic storing connector/task configs. |
| `offset.storage.topic` | Internal topic storing source connector offsets. |
| `status.storage.topic` | Internal topic storing connector/task statuses. |
| `ConfigProvider` | Mechanism fetching secrets or config values from external sources. |
| Worker ID | Identifier of the worker running a connector or task. |
| REST authorization | Mechanism controlling who may invoke the management REST API. |
