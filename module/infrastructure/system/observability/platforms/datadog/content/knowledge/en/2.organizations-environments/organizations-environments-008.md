# Preparing a lab environment and non-sensitive data

A good Datadog learning environment needs enough data to observe yet be simple enough to explain. Learners should be able to send a request, find its log, view execution traces if APM is enabled, and understand why a chart changes. Data in hands-on labs must be created specifically for learning, avoiding carrying customer information, application secrets, or unnecessary production configurations.

This lesson aims to build a clearly scoped lab foundation: a learning workload, consistent environment identification, synthetic data, bounded traffic, and a way to confirm the collection path. From this foundation, you can continue learning metrics, logs, APM, dashboards, and alerting in Datadog.

## 1. Prerequisites needed before starting lessons

An environment is considered ready when the following can be demonstrated:

1. There is a test application that the learner is allowed to start, stop, and trigger error scenarios on.
2. The workload is clearly identified as a learning environment, for example `env:lab`.
3. The target Datadog organization and site have been identified.
4. The chosen collection component or integration can receive data from the workload.
5. Sample data is intentionally generated and contains no secrets or unnecessary personal data.
6. There is a small traffic test with a clear stopping point.
7. At least one signal from the workload can be found in Datadog.
8. You know how to stop the test and shut down resources or collection paths used solely for the lesson.

Not every product needs to be enabled from the start. You can start with infrastructure metrics and logs, then add APM or profiler when runtime and environment support them.

## 2. Choose account and resource scope

### 2.1. Where to host the lab?

Common options:

| Option | Convenience | What to prepare |
| --- | --- | --- |
| Development machine or learning VM | Easy to start and inspect locally | Permission to install/run required components, log source, and outbound connectivity |
| Dedicated container or namespace | Easy to recreate and isolate workload config | Container log collection method, tags, and resource limits |
| Cloud account/project for testing | Can additionally learn cloud integrations | Data read permissions, bounded resources, and owner |
| Team's shared test environment | Can leverage existing collection paths | `service`/`env` conventions, notification destination, and allowed change scope |

Choose a scope learners can explain and restore. A small environment with one service is easier for learning the relationship between application behavior and data than a multi-component system not yet understood.

### 2.2. Define boundaries in Datadog

Record organization, site, responsible person or team, and where to view data. If the lesson shares an organization with other workloads, `env:lab` and `service` tags help categorize data.

Tags serve filtering and correlation; restricting access permissions must be done through appropriate permission mechanisms. A dashboard filtering `env:lab` does not automatically restrict viewers to accessing only lab data.

Test notifications need a dedicated test destination or appropriate scope. If no authorized destination exists yet, prepare queries and monitors in a state compliant with organizational procedures before running notification delivery tests.

### 2.3. Record a configuration contract

The following example is a design description, not a Datadog configuration file used directly:

```yaml
lab:
  owner: learning-team
  service: learning-checkout-api
  env: lab
  version: lab-v1
  organization_alias: approved-learning-organization
  site_alias: approved-datadog-site

limits:
  request_count_per_exercise: 20
  concurrent_clients: 1
  stop_after_exercise: true

telemetry:
  logs: structured-json
  metrics: selected-host-or-container-metrics
  apm: enable-in-a-later-exercise
  data_source: synthetic-only
```

The numbers are illustrative limits and can change by environment. What matters is intentional bounding and learners knowing when the test has ended.

## 3. Design a synthetic dataset

### 3.1. Prefer generating data from scratch

Purpose-built synthetic data helps control schema, values, and behavior. For instance, a checkout lesson can use a fake product and customer catalog:

```json
{
  "dataset": "observability-lab-v1",
  "customers": [
    { "customer_ref": "demo_customer_001", "segment": "standard" },
    { "customer_ref": "demo_customer_002", "segment": "premium" }
  ],
  "products": [
    { "sku": "DEMO-BOOK-01", "price_units": 120 },
    { "sku": "DEMO-BOOK-02", "price_units": 180 }
  ]
}
```

Real names, real emails, addresses, phone numbers, or payment information are not needed to learn log filtering or latency reading. Codes like `demo_customer_001` and `DEMO-BOOK-01` carry meaning only within the learning dataset.

Renaming customers while keeping real transaction contents does not guarantee non-sensitive data. A detail field, error message, or free-form string can still carry source information. Generating a small dataset from scratch is usually easier to verify than copying real data and trying to scrub parts out.

### 3.2. Keep realism in structure and relationships

Learning data still needs enough structure to practice:

- Several stable operation types, e.g., `checkout` and `health`.
- A finite set of outcomes, e.g., `success` and `dependency_error`.
- Real timestamps from the test run to find the right time window.
- A distinct identifier per operation in logs or traces when correlating data.
- Consistent service, environment, and version.
- Duration and response status with clear units.

Realism lies in how data describes system behavior, without needing real human identities.

### 3.3. Classify collected fields

| Field group | Lab example | How used |
| --- | --- | --- |
| Stable context | `service`, `env`, `version`, `scenario` | Filter and group according to each signal type's needs |
| Operation outcome | `status_code`, `outcome`, `duration_ms` | Read behavior and correlate latency/errors |
| Detailed identifiers | Fake `request_id`, `order_ref` | Find one operation in logs or traces; weigh carefully before using as metric tags |
| Data unnecessary for lesson | Request body contents, full headers | Do not collect by default |
| Operational secrets | API keys, tokens, passwords | Manage via secret mechanisms, do not put in logs or fixtures |

Detailed values can have high cardinality even when synthetically generated. Thus, "non-sensitive" and "suitable as a metric tag" are two separate criteria.

## 4. A minimal HTTP application for the lesson

The application below uses standard Node.js modules, generates synthetic data, and listens only on loopback. It has three scenarios:

| Scenario | HTTP status | Behavior |
| --- | --- | --- |
| `ok` | 200 | Returns normal synthetic result |
| `slow` | 200 | Waits intentionally before returning result |
| `error` | 503 | Returns simulated dependency error |

The code provides an HTTP source and JSON logs. It does not yet send application metrics or traces to Datadog by itself. Those parts are connected via appropriate collection and instrumentation in subsequent lessons.

Save the content as `demo-server.mjs` in a dedicated lab directory:

```javascript
import http from 'node:http';
import { randomUUID } from 'node:crypto';
import { setTimeout as wait } from 'node:timers/promises';

const context = {
  service: 'learning-checkout-api',
  env: 'lab',
  version: 'lab-v1'
};

const allowedScenarios = new Set(['ok', 'slow', 'error']);

function sendJson(response, statusCode, body) {
  response.writeHead(statusCode, {
    'content-type': 'application/json; charset=utf-8'
  });
  response.end(JSON.stringify(body));
}

const server = http.createServer(async (request, response) => {
  const url = new URL(request.url ?? '/', 'http://localhost');

  if (request.method === 'GET' && url.pathname === '/health') {
    sendJson(response, 200, { status: 'ok', env: context.env });
    return;
  }

  if (request.method !== 'GET' || url.pathname !== '/demo/checkout') {
    sendJson(response, 404, { error: 'route_not_found' });
    return;
  }

  const candidate = url.searchParams.get('scenario') ?? 'ok';
  if (!allowedScenarios.has(candidate)) {
    sendJson(response, 400, { error: 'unsupported_scenario' });
    return;
  }

  const scenario = candidate;
  const requestId = `lab-${randomUUID()}`;
  const started = performance.now();

  if (scenario === 'slow') {
    await wait(250);
  }

  const failed = scenario === 'error';
  const statusCode = failed ? 503 : 200;
  const durationMs = Number((performance.now() - started).toFixed(2));

  const record = {
    timestamp: new Date().toISOString(),
    level: failed ? 'ERROR' : 'INFO',
    ...context,
    event: 'checkout_completed',
    route: '/demo/checkout',
    scenario,
    outcome: failed ? 'dependency_error' : 'success',
    status_code: statusCode,
    duration_ms: durationMs,
    request_id: requestId,
    customer_ref: 'demo_customer_001',
    sku: 'DEMO-BOOK-01',
    message: failed
      ? 'Synthetic dependency failure'
      : 'Synthetic checkout completed'
  };

  console.log(JSON.stringify(record));

  sendJson(response, statusCode, {
    synthetic: true,
    request_id: requestId,
    outcome: record.outcome,
    scenario
  });
});

server.listen(8080, '127.0.0.1', () => {
  console.log(JSON.stringify({
    timestamp: new Date().toISOString(),
    level: 'INFO',
    ...context,
    event: 'lab_started',
    message: 'Synthetic lab listening on loopback port 8080'
  }));
});
```

Start with a Node.js version supporting the APIs used in the example:

```powershell
node .\demo-server.mjs
```

Keep the process window open to observe stdout and stop it after the exercise according to environment operations. If using containers or VMs, listening and access methods must be adjusted per permitted network design; the loopback address only allows access within the process's corresponding network scope.

### 4.1. Why does the application only log a fixed set of fields?

The code does not log the full URL, body, or headers. The `scenario` value is restricted to an allowed set. Logs use a normalized route rather than arbitrary path strings sent by the client.

This design produces enough context to learn without accidentally putting unexpected content into observability data. When extra fields are needed for a specific lesson, add them intentionally and inspect the output.

### 4.2. Understand sample duration accurately

`duration_ms` in the example measures processing inside the designated handler up to before sending the response. It does not measure the total time for the client to receive data over the network.

The `slow` scenario creates a wait using a timer rather than intentionally generating high CPU load. Therefore, slower requests while CPU barely rises is an explainable result. This is a good exercise for distinguishing elapsed wall-clock time from CPU time.

`request_id` is an application identifier in logs and responses. It is not a trace ID yet. When APM is enabled, log-to-trace correlation must be established via appropriate instrumentation and formatting.

## 5. Generate small traffic with a stopping point

Check the health endpoint first:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8080/health'
```

Then issue a normal request:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8080/demo/checkout?scenario=ok'
```

You can run a finite, sequential test loop:

```powershell
for ($labRequestIndex = 1; $labRequestIndex -le 20; $labRequestIndex++) {
    Invoke-RestMethod -Uri 'http://127.0.0.1:8080/demo/checkout?scenario=ok'
    Start-Sleep -Seconds 1
}
```

The loop uses only a single sequential client and 20 requests. It is meant to generate observation data, not peak load testing or benchmarking.

To observe the slow case, call a few times with `scenario=slow`. To generate simulated errors, call with `scenario=error`; HTTP tools may report an error on the command side because the response has status 503. That is the designed result for that scenario and should be cross-checked against the application's JSON logs.

Before sending multiple test runs, record the start timestamp and scenario. A small table helps find the right window in Datadog:

| Test run | Scenario | Expected request count | Expectation |
| --- | --- | --- | --- |
| A | `ok` | 20 | Success result logs, response 200 |
| B | `slow` | 5 | Handler duration increases around the created wait |
| C | `error` | 3 | Synthetic error logs, response 503 |

Actual timing may be higher due to scheduling and runtime environment. The count of records found at the end of the pipeline also depends on collection, sampling, and retention policies; verify before treating record count as total requests.

## 6. Connect the application to Datadog collection paths

### 6.1. Choose paths for each signal

```mermaid
flowchart LR
    A[Synthetic application] --> L[JSON logs on stdout or chosen log source]
    L --> C[Log collector]
    H[Host or container] --> G[Agent or infrastructure integration]
    A --> T[APM instrumentation when enabled]
    T --> R[Configured tracing receiver]
    C --> D[Chosen Datadog organization and site]
    G --> D
    R --> D
```

Applications running on hosts, containers, or other platforms have distinct log collection methods. Choose a source the collector can read: container stdout, a file with appropriate path and permissions, or a platform-supported mechanism.

Do not assume an application printing logs to a terminal automatically becomes a log source in Datadog. The collector must be configured along the exact path.

### 6.2. Align service, environment, and version

For the example in this lesson, application data is expected to be identified as:

```text
service:learning-checkout-api
env:lab
version:lab-v1
```

These tags must be supplied via mechanisms appropriate to the Agent, integration, or instrumentation. JSON fields emitted by the application and standard tags on the platform must be verified after processing; matching field names alone do not guarantee all signal types are linked properly.

Avoid configuring the source as `env:lab` while another deployment layer adds `env:prod`. If conflicting values appear, check where tags are applied and integration precedence rules.

### 6.3. Manage secrets for the sending path

API keys or credentials actually required for connectivity must be supplied via an appropriate secret mechanism. Do not put them into sample JSON logs, HTTP responses, learning screenshots, or repositories.

Lab documentation can use a reference name like `lab-datadog-api-key` without containing the real value. A dummy value cannot replace a valid key when verifying connectivity; managing active secrets and generating synthetic data are two separate parts.

If sharing an organization, naming keys by purpose helps management and rotation. Key names do not automatically enforce that the key can only send data carrying `env:lab`; understand the scope of the authentication mechanism in use.

### 6.4. Add APM and profiles according to learning questions

Once HTTP and logs are stable, you can add a Datadog-supported instrumentation library or method for the runtime. Check initialization, receiver, service/env/version, and log correlation capability.

For profiles, confirm runtime, profile types, and support conditions. A timer-wait test may barely highlight CPU profiles; when learning CPU or allocation profiling, use a separate scenario with corresponding behavior and clear bounds.

Do not add random data or unbounded load just to make charts look bigger. Each test needs a concrete observation question.

## 7. Verify data before sending and after ingestion

### 7.1. Verify at the source

Send one request and read the corresponding log where the application emits it. Confirm:

- Exactly one outcome record per handler design for a valid request.
- Valid JSON and one record per line if required by the collection pipeline.
- Clearly interpretable timestamp.
- Correct `service`, `env`, and `version`.
- Consistent `scenario`, `outcome`, and `status_code`.
- No headers, body, keys, or data outside the chosen schema.

An application may produce additional logs from libraries, runtimes, or deployment platforms. Therefore, check the actual configured source, not only the log line written in the sample code.

### 7.2. Verify in Datadog

Search for data in the right organization, time range, and environment. Start from the configured service, then use `request_id` from the response to find the request's log when the field is parsed and searchable per configuration.

Confirm event timestamp, log level, parsed fields, and tags. If data is missing, sequentially check the source, read permissions, collection config, outbound connectivity, pipeline, and query filters.

Missing one record is not enough to conclude the request did not occur. There may be sampling, filtering, ingestion latency, wrong timestamps, or data outside the search scope.

### 7.3. Identify differences between generated and retained data

For the 20-request test:

```text
20 requests sent
  → number of requests actually processed by the app
  → number of logs emitted by the app
  → number of logs received by the collector
  → number of logs sent and ingested
  → number of logs searchable under active policy
```

If the counts differ, find the boundary where the divergence starts. A dataset that has been sampled or selectively retained should not be interpreted as a complete record of every request without basis.

## 8. Non-sensitive data must be protected along the entire path

### 8.1. Sources prone to introducing unexpected info into telemetry

| Source | Practical risk | How to prepare |
| --- | --- | --- |
| Request headers | Tokens or cookies from HTTP client tools | Call test endpoints with minimal data, do not log full headers |
| Request body | Real content copied for testing | Use synthetic fixtures with a clear schema |
| URL strings | Unexpected identifiers or parameters | Use stable routes and an allowed parameter set |
| Exception messages | May contain queries, paths, or input data | Inspect real logs, keep only what is needed for learning |
| Environment variables | May contain credentials | Do not print full environment during diagnostics |
| Hostnames or resource labels | May reveal internal context unnecessary to share | Choose appropriate display and export scope |
| Screenshots and exports | May carry keys, identities, or other source data | Select the right scope before sharing lesson outputs |

In a lab, an effective risk reduction method is limiting data at the source and collecting only fields with a clear purpose. Filtering or masking mechanisms provide an extra processing layer per system capabilities, but must be verified against actual output.

### 8.2. Do not treat hashing as turning all data into non-sensitive data

A hashed real identifier may still be linkable or guessable under certain conditions. Renaming fields or encoding representations does not by itself change the nature of the source data.

For the learning goals of this lesson, there is no need to retain relationships with production data. Using a fresh synthetic set of identifiers removes that dependency and makes tests easy to reproduce.

### 8.3. Auxiliary data must also be reviewed

Even when the application uses synthetic fixtures, the Agent or integrations may collect metadata for hosts, containers, or cloud accounts. Know which data types are enabled and bound collection sources according to the lab environment.

When sharing lab results, select results for the lab service. Do not export a broad view containing non-lab workloads just because they sit in the same organization.

## 9. Manage resources and costs of the lab

A small lab can still generate substantial data if run in an infinite loop, logged at excessive verbosity, or attaching unique identifiers to metric tags.

The design should include:

- Finite request count and concurrency.
- Test start/end timestamps.
- A dedicated list of services and collection sources for the lab.
- A stable tag set, with a justification for each grouping dimension.
- Data policies suited to learning goals and account configuration.
- Owners for resources that remain running after the session.

Monitor actual data volume before scaling up test runs. Collection, ingestion, indexing, and retention stages may have different controls and usage impacts; reducing data at one hop does not necessarily reduce every preceding component.

With the sample lesson, `scenario` only has three values so it is easy to group by. `request_id` differs per operation, making it suitable for finding a specific log or detailed linking per design, and should be avoided from being added automatically to every metric.

## 10. Scenario to confirm environment readiness

Execute the following passes in order, recording timestamps and evidence.

### Pass 1: basic connectivity

- Call `/health` and confirm the application responds.
- Check that the collection component is running.
- View an appropriate infrastructure or container metric in Datadog if that path is enabled.

This pass confirms each basic layer. A successful HTTP response does not automatically prove the telemetry path works.

### Pass 2: searchable logs

- Send one `scenario=ok` request.
- Retrieve `request_id` from the response.
- Find the JSON log at the source and then in Datadog.
- Confirm service, environment, version, timestamp, and outcome.

If you cannot search by the custom field yet, check parsing and queryability of the log pipeline in use. Note clearly what works and what is missing.

### Pass 3: explainable latency changes

- Send a small batch of `scenario=ok`, then `scenario=slow`.
- Compare `duration_ms` in the log with client-side timing.
- If APM is enabled, inspect spans for those requests.
- Explain why the two duration measurements do not have to be equal.

### Pass 4: identifiable synthetic errors

- Send a few `scenario=error` requests.
- Confirm the 503 response and the application's `ERROR`-level log.
- If APM is enabled, check how instrumentation records responses and errors per configuration.
- Confirm error data contains no real data and triggers no notifications outside the test scope.

### Pass 5: post-test state

- Stop issuing requests.
- Confirm no unexpected loops or load-generating resources are still running.
- Record Datadog objects created for the test and their owners.
- Stop the application or keep it per plan for the next lesson.

A dashboard showing no new data after stopping the application can be an expected state. How monitors handle missing data must be designed separately, avoiding treating stopping the lab as a production incident.

## 11. Troubleshooting common situations

| Situation | Investigation direction |
| --- | --- |
| Cannot reach the application | Running process, port availability, loopback/container/VM scope, and client address |
| Get response yet no logs | Exact route/scenario, where stdout is routed, actual log source |
| Logs exist at source yet missing in Datadog | Read permissions, collection source, sending errors, right site/organization, pipeline, and time filters |
| Logs appear with wrong service or env | Tagging layers, field mapping, and integration precedence rules |
| `slow` is slow yet CPU does not rise | Timer creates wait; this is not a CPU load scenario |
| No traces despite having logs | APM not enabled or wrong instrumentation/receiver config; sample app does not auto-generate traces |
| Logs not linked with traces | Trace context not injected or not parsed properly; `request_id` is not automatically a trace ID |
| Unusual cost or volume spike | Unstopped loop, duplicate log collection, overly broad source, or high-cardinality tags |
| Non-lab data appears in shared results | Filters or export scope too broad; re-select appropriate source and objects |

## 12. Learning environment handover record

After preparation, create a brief record for learners or maintainers:

```text
Purpose: learn HTTP service observability using synthetic data
Service: learning-checkout-api
Environment: lab
Version: lab-v1
Data source: test app, no copied production data
Organization/site: selected and confirmed scope
Owner: responsible person or team
How to run/stop: paths and procedures in the actual environment
Metrics path: collection component and enabled scope
Logs path: source, collector, and how to search data
APM path: enabled or disabled, verification method if present
Test run: request count, scenarios, and test timestamps
Notification destination: lesson-specific scope if used
Gaps: capabilities not yet configured or confirmed
```

Do not record secret values in the handover record. You may record references to secret management or the person responsible for granting permissions.

The learning environment is ready when learners can generate a small behavior, accurately identify its data, and explain its path to Datadog. A synthetic dataset, clear test bounds, and consistent `service`/`env`/`version` context allow subsequent lessons to focus on observation and investigation while keeping data scope easy to control.
