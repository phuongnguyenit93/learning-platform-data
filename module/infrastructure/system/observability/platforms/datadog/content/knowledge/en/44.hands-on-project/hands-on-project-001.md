# Observing a Spring Boot Application with PostgreSQL, Redis, and Kafka

A slow API response can be caused by a PostgreSQL query, an ineffective Redis cache, a Kafka producer waiting for an acknowledgment, or background work falling behind. Looking only at application CPU or a single aggregate latency chart makes it hard to tell these causes apart.

The hands-on lab in the **Hands-on Project** chapter builds an observability path for a Spring Boot application along with its three dependencies. Learners need to connect metrics, logs, and APM to go from symptom to evidence, test several scoped faults, and explain the impact on the user experience.

This is a deployment guide for an authorized lab environment. The YAML snippets are per-component configurations, not a complete runnable application repository. Learners need to prepare the application according to the functional contract below, choose compatible versions, and replace placeholders before applying. This guide does not require running commands or changing production systems.

## 1. Required outcomes and deliverable scope

After the lab, you must be able to demonstrate:

| Capability | Evidence |
|---|---|
| API observability | Requests, errors, and latency for the lab endpoints |
| PostgreSQL observability | Agent check connects and reports appropriate metrics |
| Redis observability | Memory or activity metrics, along with application-level cache hit/miss evidence |
| Kafka observability | Distinguishing broker metrics from consumer group lag |
| Signal correlation | Moving from a request or order to the related logs and trace |
| Fault investigation | Timeline, hypotheses, distinguishing evidence, and recovery verification |
| Data governance | Stable tags, no per-order IDs as metric tags, bounded lab load |

The mandatory scope includes application APM, application logs, and the appropriate standard Agent integrations. Database Monitoring, Data Streams Monitoring, Kafka Console, and Continuous Profiler can be separate extensions if the environment has the permissions and need; they are not required to complete the core lab path.

Do not assume an account has every feature enabled by default. Before starting, verify permissions to view data, create lab assets, and use the allowed products.

The final deliverable is a reproducible evidence package: topology, chosen configurations, version inventory, a lab dashboard, proposed or created monitors within allowed scope, and reports for the test scenarios.

A pretty Service Map screenshot alone does not replace connection checks and end-to-end data evidence.

## 2. Designing two testable business flows

Use two application processes from the same codebase if convenient:

- `orders-api`: serves HTTP, reads cache, and creates orders.
- `orders-worker`: receives Kafka events and completes a processing step.

Functional contract:

| Endpoint or job | Required behavior |
|---|---|
| `GET /products/{id}` | Read Redis; on miss, read PostgreSQL and write cache with a TTL |
| `POST /orders` | Create order, persist status, and publish a Kafka event according to the defined outcome |
| `GET /orders/{id}` | Read current status from PostgreSQL |
| Consumer group `orders-worker-lab` | Consume events and update status to processed |
| Lab health/readiness | Report application readiness according to lab policy |

Example order statuses:

```text
PENDING -> PUBLISHED -> PROCESSED
           or
        PUBLISH_FAILED
```

HTTP responses must be defined according to actual outcomes: accepting an order does not mean the background work has finished.

Writing to PostgreSQL and publishing to Kafka do not automatically form a distributed transaction. In the lab, you must explicitly document how publish failures, retries, and idempotency are handled. You can use an existing outbox implementation or a simple design with explicit error states; do not claim exactly-once guarantees just because the happy path succeeded once.

The `order_id` identifier helps correlate business steps in logs. It must not be used as a dimension on every custom metric.

The cache read flow and the order placement flow answer two different questions: where is the synchronous API slow, and is background work piling up?

## 3. Drawing topology and separating the business path from the telemetry path

```mermaid
flowchart LR
    U[Lab client] --> A[Spring Boot orders-api]
    A --> R[Redis cache]
    A --> P[PostgreSQL]
    A --> K[Kafka topic orders-created]
    K --> W[Spring Boot orders-worker]
    W --> P
    A -. traces and logs .-> D[Datadog Agent]
    W -. traces and logs .-> D
    P -. Agent check .-> D
    R -. Agent check .-> D
    K -. JMX and offsets .-> D
    D --> DD[Lab Datadog site]
```

Solid lines represent application work; dashed lines represent observability collection. Whether the PostgreSQL check can connect is not the same question as whether the application has permission to read business tables.

The proposed lab topology uses a dedicated container network with the following names:

```text
orders-api
orders-worker
postgres
redis
kafka
datadog-agent
```

Internal network addresses:

| Target | Illustrative address |
|---|---|
| PostgreSQL | `postgres:5432` |
| Redis | `redis:6379` |
| Kafka client listener | `kafka:9092` |
| Kafka JMX endpoint | `kafka:9999`, if configured appropriately |
| Trace receiver | `datadog-agent:8126` |

Names and ports are lab choices. They are only valid when the actual configuration matches.

Do not use `localhost` inside an application container to point to another PostgreSQL or Agent container. It usually refers to that process's own network namespace.

Kafka requires an advertised listener reachable by both the application and the Agent collecting offsets. An open bootstrap address is not enough if the broker returns a different address unreachable from the lab network.

## 4. Preparing versions, credentials, and sample data

Create a version inventory table first:

| Component | Information to record |
|---|---|
| Java runtime | Exact version and architecture |
| Spring Boot | Exact version and BOM-managed dependencies |
| Datadog Java SDK | Pinned JAR version |
| Datadog Agent | Exact image or package; JMX capability if used |
| PostgreSQL, Redis, Kafka | Versions and deployment method |
| Client libraries | JDBC, Redis client, and Kafka client |
| Logging | JSON encoder or logging configuration in use |

Cross-check the runtime, framework, and clients against Datadog's Java compatibility matrix. Do not merely confirm "Java is present" and assume all instrumentation is compatible. [Java Compatibility Requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/java/).

Prepare separate application identities and Agent identities for PostgreSQL, Redis, or Kafka when authentication is required. Do not use application admin privileges for all monitoring accounts.

Sample data should be small and free of personal information:

```text
Products:
  LAB-P001, LAB-P002, LAB-P003

Orders:
  application-generated IDs

Kafka topic:
  orders-created

Consumer group:
  orders-worker-lab

Cache keys:
  lab:product:<product-id>
```

Define how to reset only the lab data. Do not run commands that flush an entire cache or database on a shared service.

Record load limits, lab duration, and allowed usage levels. A lab can incur ingestion usage; choose a small volume sufficient to produce evidence—you do not need high load to learn how to correlate signals.

## 5. Standardizing service, env, version, and tags

Use a consistent set of identifiers:

| Entity | Suggested service | Env |
|---|---|---|
| API | orders-api | lab |
| Worker | orders-worker | lab |
| PostgreSQL integration | orders-postgres | lab |
| Redis integration | orders-redis | lab |
| Kafka integration | orders-kafka | lab |

A dependency span's service may be set by the tracer according to instrumentation rules. Do not rename it arbitrarily just to match the table; record the mapping between application services, dependencies, and actual integration sources.

Suggested governance dimensions:

```text
env:lab
team:learning
project:orders-observability
version:<specific application version>
```

In the example, `version` for API/worker is the application version, not the Agent version.

Tags must support stable querying. Avoid `order_id`, `request_id`, full SQL, or Kafka payloads in metric tags. Detailed identifiers can live in logs or span attributes according to appropriate data policies.

Define minimum verification queries:

```text
service:orders-api env:lab
service:orders-worker env:lab
project:orders-observability env:lab
```

Check the exact tag search semantics for each product. A log having a `project` tag does not prove all metrics and spans have the same tag.

A small mapping table helps when comparing API, worker, and dependency timelines. Avoid creating a different service name for every lab run; use stable identifiers and distinguish runs with a scoped attribute when needed.

## 6. Configuring the Agent APM receiver and log collection

The following Compose snippet describes only the Agent; the other services and the lab network must be declared accordingly:

```yaml
services:
  datadog-agent:
    image: registry.datadoghq.com/agent:<PINNED_VERSION>-jmx
    environment:
      DD_API_KEY: "<loaded from lab secrets mechanism>"
      DD_SITE: "<organization site>"
      DD_APM_ENABLED: "true"
      DD_APM_NON_LOCAL_TRAFFIC: "true"
      DD_LOGS_ENABLED: "true"
      DD_LOGS_CONFIG_CONTAINER_COLLECT_ALL: "false"
      DD_TAGS: "env:lab team:learning project:orders-observability"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - /var/lib/docker/containers:/var/lib/docker/containers:ro
      - ./conf.d:/etc/datadog-agent/conf.d:ro
    networks:
      - lab
```

This is an illustrative snippet for Docker on Linux. Add mounts and settings matching your actual host/container collection method; do not use Linux paths verbatim on Windows or macOS.

Applications in other containers must reach the Agent on the same network. `DD_APM_NON_LOCAL_TRAFFIC` lets the receiver accept traffic from outside loopback; there is no need to publish the APM port to the entire host outside the lab network just for two containers to communicate. [Tracing Docker Applications](https://docs.datadoghq.com/containers/docker/apm/).

Container log collection requires enabling collection and configuring selected sources. In this lab, do not collect all containers by default; select API/worker logs and add dependencies when needed. Collection mechanics also depend on the log driver, mounts, and platform. [Docker Log Collection](https://docs.datadoghq.com/containers/docker/log/).

The Kafka JMX path requires an Agent with JVM tooling. The JMX-enabled image uses the `-jmx` suffix per Datadog guidance; choose a specific verified tag. [Autodiscovery with JMX](https://docs.datadoghq.com/containers/guide/autodiscovery-with-jmx/).

Never store real API keys in examples or commits. Provision secrets through an authorized mechanism and verify the Agent sends to the right organization and site.

## 7. Attaching the Java SDK to the API and worker

Choose the manual approach to see the configuration path clearly. Prepare `dd-java-agent.jar` of a specific verified version; there is no need to bundle the SDK into business code.

Example startup:

```bash
java -javaagent:/opt/datadog/dd-java-agent.jar   -jar /app/orders.jar
```

Environment variables for the API:

```text
DD_AGENT_HOST=datadog-agent
DD_TRACE_AGENT_PORT=8126
DD_SERVICE=orders-api
DD_ENV=lab
DD_VERSION=<application-version>
DD_LOGS_INJECTION=true
```

The worker uses the same transport path with `DD_SERVICE=orders-worker`.

Datadog supports attaching the Java SDK via `-javaagent` along with tracing configuration. Choose one explicit instrumentation method and verify the actual version; do not simultaneously add another injection method without a clear design. [Tracing Java Applications](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/java/).

Illustrative Spring Boot configuration; replace secrets and apply appropriately per process:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://postgres:5432/orders_lab
    username: "<APP_DB_USER>"
    password: "<APP_DB_PASSWORD>"
  data:
    redis:
      host: redis
      port: 6379
      username: "<APP_REDIS_USER>"
      password: "<APP_REDIS_PASSWORD>"
  kafka:
    bootstrap-servers: kafka:9092
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
    consumer:
      group-id: orders-worker-lab
      enable-auto-commit: false
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
    listener:
      ack-mode: record
```

The example uses JSON payloads serialized by the application as strings. Producer and consumer must agree on the schema. The Kafka configuration above does not replace application error handling, retries, and idempotency requirements.

In this lab, the worker updates order status before finishing record processing successfully. You must know the exact commit/error handler policy of the chosen Spring Kafka version; do not use an ack option to claim duplicates or lost processing are impossible.

Call a small endpoint, verify the API service appears with fresh data, and only then move on to flows with dependencies.

If host metrics are present but APM is not, check that the SDK loaded, the Agent address, container networking, and startup logs. Host metrics do not prove the SDK successfully sent traces.

## 8. Collecting JSON logs and correlating with traces

The application should emit structured logs, for example this lab event payload:

```json
{
  "event_type": "order_publish_completed",
  "service": "orders-api",
  "env": "lab",
  "version": "lab-build-a",
  "order_id": "LAB-ORDER-042",
  "outcome": "success",
  "duration_ms": 18,
  "message": "Order event accepted by broker",
  "dd.trace_id": "<ID provided by tracer>",
  "dd.span_id": "<ID provided by tracer>"
}
```

This is the expected output schema, not an instruction to generate trace IDs manually. The logging encoder must actually emit the correlation values from the active context.

The Java tracer supports correlation injection with supported logging frameworks. Log collection must still be configured, and if the trace ID field sits at a different path, proper mapping is required for Datadog to recognize it. A log outside an active span may not have valid correlation IDs. [Correlating Java Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/java/).

Example labels on the API container:

```yaml
labels:
  com.datadoghq.ad.logs: >-
    [{"source":"java","service":"orders-api"}]
  com.datadoghq.tags.env: "lab"
  com.datadoghq.tags.service: "orders-api"
  com.datadoghq.tags.version: "lab-build-a"
```

The worker changes `service` to `orders-worker`. Verify that labels are actually present on the created containers and that the Agent can discover the log sources.

Verify by following one order:

1. Record the UTC timestamp and order ID.
2. Search API logs using `service:orders-api env:lab`.
3. Inspect the trace ID field with the right data type.
4. Open the related trace when the trace has been collected and retained.
5. Find the worker log by order ID to follow the asynchronous business step.

Do not assume every log with a trace ID has an accessible trace; retention and keep decisions must be reviewed separately. Order ID is complementary business evidence, not a replacement for context propagation.

Do not log passwords, authorization headers, full SQL parameters, or user payloads just to make the lab easier to search. Keep fields that serve the investigation questions and lab data.

## 9. Collecting PostgreSQL metrics with the standard integration

Prepare a dedicated monitoring account. For modern PostgreSQL following the documentation, the standard integration's required permissions include the monitoring role and statistics access; do not default to superuser. Verify using the actual user the Agent uses. [Postgres integration](https://docs.datadoghq.com/integrations/postgres/).

Example `postgres.d/conf.yaml` for the lab:

```yaml
init_config: {}
instances:
  - host: postgres
    port: 5432
    dbname: orders_lab
    username: datadog
    password: "<PG_MONITOR_PASSWORD>"
    tags:
      - env:lab
      - service:orders-postgres
      - project:orders-observability
```

Placeholders must be replaced or loaded via a configured secrets mechanism; the Agent will not resolve them automatically.

Verification checks:

| Step | Evidence |
|---|---|
| Network | Agent reaches the right PostgreSQL instance inside the lab network |
| Authentication | Monitoring user can log in |
| Permissions | Required statistics queries are not denied |
| Agent status | `postgres` instance shows an appropriate status |
| Datadog | Metrics have fresh points with confirmed tags |

Initial signals to inspect include `postgresql.connections` and the `postgres.can_connect` service check. Metric coverage also depends on configuration; the standard integration does not automatically provide all query-level features of Database Monitoring. [Postgres integration](https://docs.datadoghq.com/integrations/postgres/).

Compare the two paths:

- APM JDBC spans show calls from the application within a request.
- The integration shows PostgreSQL state within the collected scope.

A slow JDBC span does not by itself prove high PostgreSQL CPU or lock contention. Gather supporting evidence before concluding a root cause.

Do not attach a shared database to multiple duplicate check sources without a clear purpose.

## 10. Collecting Redis metrics and isolating application cache hit/miss

Example `redisdb.d/conf.yaml`:

```yaml
init_config: {}
instances:
  - host: redis
    port: 6379
    username: "<REDIS_MONITOR_USER>"
    password: "<REDIS_MONITOR_PASSWORD>"
    tags:
      - env:lab
      - service:orders-redis
      - project:orders-observability
```

The account and ACLs must cover the operations the integration uses; do not test only a `PING` command. The Redis integration collects groups such as memory, clients, keys, and persistence. `redis.mem.used` is one metric you can start with for memory observation. [Redis integration](https://docs.datadoghq.com/integrations/redis/).

Verification:

1. Agent check connects without permission errors.
2. Redis metric points appear during the lab window.
3. Call the same product multiple times.
4. Application logs record cache miss/hit as designed.
5. The miss trace shows the PostgreSQL read path if implemented properly.
6. The hit trace does not need the same database query as the cache miss.

Server-side cache metrics do not always equal endpoint request counts. Redis may serve other keys and clients; analyze according to the question at hand.

Consider emitting an application event:

```text
event_type=product_lookup
cache_result=hit|miss|error
product_id=<lab id>
duration_ms=<duration>
```

If creating a custom metric from this event, use only necessary dimensions such as `service`, `env`, `cache_result`, and `operation`. Do not use `product_id` if its value set is unbounded or unnecessary for aggregation.

Distinguish normal cache misses from Redis connection errors. An application with good fallback may still return 2xx when Redis errors, while latency and PostgreSQL load increase. That is an observability scenario to explain, not merely count HTTP errors.

## 11. Collecting Kafka broker metrics and consumer lag separately

The Kafka Broker integration uses JMX/JMXFetch, while the Kafka Consumer integration reads offsets to compute lag. The two checks answer different questions: is the broker operating properly, and how far behind is the consumer group? [Kafka Broker](https://docs.datadoghq.com/integrations/kafka/), [Kafka Consumer](https://docs.datadoghq.com/integrations/kafka-consumer/).

Example `kafka.d/conf.yaml` for a prepared JMX endpoint:

```yaml
init_config:
  is_jmx: true
  collect_default_metrics: true
instances:
  - host: kafka
    port: 9999
    tags:
      - env:lab
      - service:orders-kafka
      - project:orders-observability
```

JMX/RMI must advertise an address and ports that the Agent can actually reach. An open JMX port is not enough if RMI returns a different hostname or an unreachable port. Keep the endpoint inside the lab network and apply appropriate authentication when the environment requires it.

Example `kafka_consumer.d/conf.yaml`:

```yaml
init_config: {}
instances:
  - kafka_connect_str: kafka:9092
    consumer_groups:
      orders-worker-lab: {}
    tags:
      - env:lab
      - service:orders-kafka
      - project:orders-observability
```

Add TLS/SASL according to your actual broker configuration if used. Do not treat an unauthenticated snippet as a production configuration.

The Kafka Consumer integration provides `kafka.consumer_lag` per matching group; it is lag measured in messages, not seconds of delay. Avoid unintentionally running multiple Agents executing the same offsets check. [Kafka Consumer](https://docs.datadoghq.com/integrations/kafka-consumer/).

Verification checks:

- JMXFetch initializes the Kafka check properly.
- Broker metrics show fresh data points.
- The lab group actually exists and commits offsets.
- Lag reports data for the right group.
- Topics and partitions are observed as configured.
- The Kafka client in the API/worker can connect to the advertised listener.

Do not use lag 0 as proof that every order was processed correctly. A consumer can commit offsets while business logic fails; cross-check order statuses and worker logs.

## 12. Proving the asynchronous flow with order ID and context

After establishing a baseline, execute one lab order:

```text
POST /orders
  -> PostgreSQL writes status
  -> producer publishes orders-created
  -> worker receives event
  -> PostgreSQL updates PROCESSED
```

The Java tracer supports Kafka clients and context propagation via message headers in supported versions. Check compatibility and the client path in use; wrappers or custom transport mechanisms must be verified separately. [Java Compatibility Requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/java/).

Evidence sheet for a single order:

| Step | Evidence |
|---|---|
| HTTP received | Status and request timestamp |
| Database write | Defined status in the application |
| Publish | Broker acknowledgment outcome per implementation |
| Consumer received | Worker log with order ID |
| Consumer completed | Log or `PROCESSED` status |
| APM | Producer/consumer spans and verified context relationship |
| Lag | Group behavior during the same window |

Do not force every version to render a trace in the exact same visual layout. Verify context relationship along with timestamps, services, and order ID. Business correlation via logs remains valuable even if part of the traces is not retained.

A trace does not replace business-processing verification. A worker showing a successful span without updating order status is a scenario that needs separate investigation.

For retries, use order ID or event ID per the idempotency design. Record retry attempts in structured logs, but do not turn each retry attempt into a new metric name.

This step is complete when the learner can explain where an order traveled and which evidence confirms each stage.

## 13. Running a small workload and recording a pre-fault baseline

Start the workload only after the application and checks are ready. Do not treat container `running` status as a substitute for readiness checks.

Example HTTP requests per the lab application contract:

```http
GET /products/LAB-P001 HTTP/1.1
Host: 127.0.0.1:8080
```

```http
POST /orders HTTP/1.1
Host: 127.0.0.1:8080
Content-Type: application/json

{"product_id":"LAB-P001","quantity":1}
```

The API must be implemented to accept this exact payload, or the learner must document the corresponding alternative schema. Read the order ID from the response and use `GET /orders/{id}` per the defined contract.

Illustrative load plan:

| Phase | Activity |
|---|---|
| Smoke check | One product lookup and one order |
| Read baseline | A small number of repeated requests across three products |
| Write baseline | A small number of orders, enough to give the consumer work |
| Settle | Let the worker finish processing and verify data arrival |
| Reconcile | Save timestamps, load volume, and results |

You do not need high requests/second. The goal is generating enough data to distinguish cache hit/miss and observe the asynchronous flow.

Record the baseline with units:

```text
UTC window:
Requests and endpoint breakdown:
HTTP errors:
API latency:
Accepted orders count:
PROCESSED orders count per design:
Cache hit/miss/error:
PostgreSQL and Redis metrics:
Kafka lag:
Agent/integration status:
Data freshness:
```

A rate calculated from a very small sample must be interpreted within its limits. One error in ten requests is 10%, which does not represent the long-term reliability of a real system.

Keep the same load pattern during fault tests if you want before/after comparison. If you increase load and change a dependency at the same time, record that clearly so you do not attribute every change to one factor.

## 14. Building a dashboard around investigation questions

Create a lab dashboard with `env` and `service` template variables as appropriate, and verify query values after applying variables.

Suggested layout:

| Row | Content | Question |
|---|---|---|
| API | Traffic, errors, and latency by endpoint | What caller-facing symptom is occurring? |
| Traces | Slow resources and dependencies | Where is time spent? |
| PostgreSQL | Connections, service checks, and collected signals | Is there related database-state evidence? |
| Redis | Memory and application cache outcomes | Is cache reducing database reads? |
| Kafka | Broker health and lag by group/topic/partition | Is data arriving and is the worker keeping up? |
| Telemetry | Agent/check errors and freshness | Can we trust the numbers we are seeing? |

Do not put one label "orders latency" on both HTTP latency and end-to-end time from order receipt to `PROCESSED`. Those two indicators have different endpoints.

An optional business custom metric can be specified as:

```text
Application-designed name:
  orders.lab.processed

Type:
  count of clearly defined business completions

Dimensions:
  env, service, outcome

Do not use as tags:
  order_id, payload, verbatim exception message
```

This is not a built-in Datadog metric. Use it only after the learner emits the metric through a configured path and verifies its count and unit.

When numbers diverge, inspect numerator/denominator, time window, and data source first. A dashboard built from indexed logs does not automatically represent all requests if indexing policies differ.

Add links to a log query and APM view for the same time range. The goal is moving quickly from symptom to evidence, not cramming every metric from all four components onto one page.

Verify the dashboard with a known order and a product lookup. The reader should be able to point out where to inspect the API, dependencies, and worker.

## 15. Setting monitors and a meaningful SLI

Choose a small set of monitors with runbooks:

| Proposed monitor | Condition to define | Remediation path |
|---|---|---|
| API error/latency | Source, window, endpoint, and lab threshold | Open sample traces and matching logs |
| PostgreSQL connectivity | Instance and no-data behavior | Check user, permissions, network, and server |
| Redis connectivity or cache errors | Distinguish cache error from miss | Check fallback and database load |
| Consumer lag | Group, topic, partition, and duration | Inspect worker, commits, and processing speed |
| Missing telemetry | Expected sources and wait duration | Verify Agent and data path |

Thresholds should be chosen from the lab baseline and goals; do not treat an arbitrary number as a production recommendation.

A useful alert message includes `env`, `service`, time, scope, an investigation query, and the first action. Saying only "Kafka lag high" leaves the responder unaware of which group is affected or whether business processing is impacted.

Two distinct SLIs can be proposed:

```text
API SLI:
  fraction of eligible requests meeting defined HTTP criteria

Order-processing SLI:
  fraction of eligible orders completing within the defined business deadline
```

The second SLI requires data actually measured from receipt to completion. Do not use HTTP 202 as proof that an order was processed on time.

If implementing a Metric-based SLO, you need good/bad counts covering the eligible event set—do not average bucket ratios as a substitute across cases. The definition must match the prepared metric source. [Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/).

With a small workload, you can submit the definition and verification calculation instead of creating a long-term SLO without sufficient data. If the environment allows creating one, confirm the query has real data and the chosen timeframe is meaningful.

Do not create monitors or SLOs just to hit an asset count. Every asset needs a question and someone who knows how to respond.

## 16. Testing three scoped fault scenarios

Change only one factor at a time in the lab, record UTC timestamps, keep the defined load steady, and restore before moving to the next scenario.

### Slow PostgreSQL on the read path

One lab option is adding a controlled query delay via JDBC in a dedicated test endpoint. If using SQL such as `SELECT pg_sleep(...)`, bound the request count and delay value within the authorized lab, then remove or disable it after testing.

Distinguish carefully:

- Sleeping in Java before the query is application time.
- An actual delayed query over JDBC is a database call on the test path.
- The two ways of injecting latency are not identical evidence about PostgreSQL.

Investigation expectations:

| Evidence | What to look for |
|---|---|
| API latency | Increases on the specific test endpoint |
| Trace | JDBC step or application segment depending on how delay was injected |
| Logs | Request/order with duration and outcome |
| PostgreSQL integration | Connection status and relevant metrics |

An intentional sleep query does not automatically make CPU or connection counts spike dramatically. Learners must describe what is actually observed rather than inventing an unsupported cause.

After disabling the fault, use new requests to verify latency and traces return to the measured baseline range.

### Cold or failing Redis cache

Start with a cold cache: wait for TTL expiration or delete the specific known lab key, then call the product again.

Expect the first request to miss with a PostgreSQL read path, and subsequent requests to hit per implementation. Cross-check cache outcome logs and traces rather than inferring solely from short/long latency.

Next, if permitted, simulate a Redis access failure within lab scope. Document the application's policy: fail the request or fall back to the database?

An application with fallback may still return 2xx. Signs may include rising cache errors, more frequent JDBC paths, and altered latency. You do not need HTTP errors to conclude the cache has an issue.

Restore Redis and verify connectivity, hit/miss behavior, and database load. Do not run `FLUSHALL` on a shared Redis instance.

### Slow Kafka worker processing

Keep the broker and producer healthy, and increase worker processing time using a bounded lab mechanism. Monitor so the consumer continues operating appropriately within poll, commit, and retry settings; a worker leaving the group is a different scenario from a running but slow worker.

Expectations:

- The API may still accept orders if publishing succeeds.
- Business completion status arrives late.
- Lag may grow when ingress rate exceeds processing rate.
- Broker metrics do not necessarily show broker errors.
- Worker logs and traces help identify the slow processing step.

Lag in messages does not directly translate to seconds of wait time. Do not convert 100 messages into 100 seconds without throughput and processing distribution data.

Restore worker speed, and observe lag alongside `PROCESSED` order counts. Falling lag alone does not prove every order succeeded; verify business outcomes and retry handling.

## 17. Writing an evidence-based investigation report

For each scenario, use a consistent structure:

```text
Objective:
Lab fault mechanism:
Scope and time window:
API or business symptom:
Metrics evidence:
Logs evidence:
APM evidence:
Hypotheses confirmed or ruled out:
Recovery action:
Post-recovery fresh flow evidence:
Limits and unverified items:
```

Example of an evidence-backed conclusion:

> During the test window, the worker was slowed in its lab processing step while the broker continued accepting messages. The API published successfully, but orders completed late and consumer group lag increased. After disabling the delay, the worker caught up and sample order statuses were verified. High load and production durability were not evaluated.

Do not write "Kafka is slow" just because lag exists. Kafka broker, network, producer, and consumer have different roles; state which step was slowed and which evidence confirms it.

A final reconciliation checklist:

| Question | Where to get evidence |
|---|---|
| What did the user see? | HTTP responses and order status |
| Where did the time go? | Traces and log timestamps |
| What was the dependency state? | Integration metrics/service checks |
| Is the data complete enough to conclude? | Agent/check status and retention/query scope |
| Did recovery succeed? | Fresh samples and business outcomes |
| Is before/after comparable? | Load, window, version, and configuration |

If a signal is missing, record "not collected" or "not verified" instead of `0`. A blank dashboard does not prove a dependency had no errors.

Keep order IDs in the lab report so others can trace them, but do not promote those identifiers into long-term metric dimensions.

Submitted deliverables should show both a healthy flow and the fault flows. Screenshots taken only during a fault without a baseline make it hard to prove the magnitude of change.

## 18. Completion criteria and wrapping up the lab

The lab is complete when the following items have evidence within the assigned scope:

| Item | Required result |
|---|---|
| Inventory | Clear versions, topology, and addresses |
| Agent | Correct site, receiving APM, and collecting targeted log sources |
| PostgreSQL | Standard check and fresh data confirmed |
| Redis | Working check and cache outcomes explained |
| Kafka | Broker JMX distinguished from consumer lag |
| Applications | API and worker have appropriate `service`/`env`/`version` |
| Correlation | One order traced through logs and APM with real evidence |
| Dashboard | Answers API/dependency/worker questions |
| Monitor/SLI | Appropriate definitions, sources, and runbooks |
| Fault scenarios | Root causes, evidence, and recovery verification |
| Usage | Load and collection scope documented |
| Lab cleanup | Temporary changes properly concluded within scope |

When finishing up:

- Disable all lab latency or fault mechanisms.
- Return the worker and application to verified normal configurations.
- Stop temporary workloads, debug settings, or sampling overrides per plan.
- Save required submission evidence in an authorized location.
- Stop unused lab resources and assets according to the lab checklist.
- Confirm you did not accidentally delete out-of-scope data or monitors.

You do not need to keep an application running continuously just to preserve screenshots. The report must document observed results and their limits.

The hands-on lab achieves its goal when the learner can explain how a request and an order travel through Spring Boot, PostgreSQL, Redis, and Kafka; knows how to use metrics to detect, traces to localize, and logs to add context; and verifies business outcomes after recovery.
