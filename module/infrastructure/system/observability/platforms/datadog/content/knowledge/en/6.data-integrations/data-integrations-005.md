# Collecting Prometheus/OpenMetrics with the Corresponding Integration

Many applications and exporters expose metrics over an HTTP endpoint in Prometheus or OpenMetrics format. The Datadog Agent can read the endpoint using the appropriate integration, convert samples into Datadog data, and send them to the configured organization.

This path lets you leverage existing instrumentation without rewriting every measurement. However, you must select the right metrics, understand data type conversion, and manage labels. An endpoint returning text does not prove data has been converted with the right names, types, and context.

This lesson uses a synthetic endpoint with two gauges to practice from source to query. Afterward, it reviews considerations when the source has counters, histograms, and many labels.

## 1. Direct scrape model

```mermaid
flowchart LR
    A[Application or exporter] -->|HTTP metrics endpoint| G[OpenMetrics or dedicated Agent integration]
    G --> T[Map names, types, and labels]
    T --> D[Datadog]
    D --> Q[Query metrics and dashboards]
```

The Agent actively reads the endpoint on the check's schedule. The source needs to listen and return data when requested.

In this model, a Prometheus server sitting in the middle is not mandatory just for the Agent to read a supported endpoint. If the system already has a Prometheus server, you must determine whether the Agent is reading the exporter directly, an intermediate endpoint, or another path. These paths should not be conflated into a single assumption.

### 1.1. Exposition format differs from query language

Prometheus/OpenMetrics describes how data samples are exported. PromQL is the query language of the Prometheus ecosystem. The `metrics` list in Agent configuration is not a place to put arbitrary PromQL expressions.

Once data enters Datadog, querying uses Datadog mechanisms and syntax appropriate to the data type. Do not assume a PromQL `rate()` or `histogram_quantile()` expression can be pasted as-is into Datadog metric queries.

### 1.2. Dedicated integration or generic OpenMetrics?

| Scenario | Direction to choose |
| --- | --- |
| Datadog has a dedicated integration supporting the source and endpoint type used | Review capabilities, mappings, and data provided by that integration |
| Application has a custom Prometheus/OpenMetrics endpoint | Generic OpenMetrics integration can be used if format and data types are supported |
| Exporter has many metrics but only a subset is needed | Select a purposeful list; check mappings and cardinality |
| Endpoint has special formatting or features | Confirm support level before using generic configuration |

Some dedicated integrations also use the OpenMetrics mechanism internally. Even so, they have their own schemas, mappings, and scopes; do not reuse configuration from another integration just because both read HTTP.

## 2. Reading a metrics endpoint

Sample payload:

```text
# HELP lab_queue_depth Number of synthetic jobs waiting.
# TYPE lab_queue_depth gauge
lab_queue_depth{queue="payment"} 7
lab_queue_depth{queue="email"} 2
# HELP lab_worker_busy Number of synthetic busy workers.
# TYPE lab_worker_busy gauge
lab_worker_busy 3
```

| Element | Meaning |
| --- | --- |
| `# HELP` | Metric description |
| `# TYPE ... gauge` | Metric type declaration |
| `lab_queue_depth` | Source metric name |
| `{queue="payment"}` | Sample labels |
| `7` | Sample value |

The two `lab_queue_depth` lines represent two different label contexts. They are not two values to be automatically summed in every query; aggregation depends on the question to answer.

The payload above illustrates the Prometheus text exposition format. OpenMetrics has its own formatting rules and content type. The endpoint must return a format supported by the integration, not just any text snippet containing metric names.

### 2.1. Source labels and destination tags

The label `queue="payment"` can become a corresponding tag on the collected metric depending on configuration and integration capabilities. Metric names may have a prefix added or be renamed.

Verify the final result. A label that gets renamed, dropped, or is unsupported along the processing path will affect queries in Datadog.

### 2.2. Scrape cadence differs from data change cadence

A source may update every second while the Agent reads at a longer interval. Gauges typically reflect only the values at read times; very brief spikes between two scrapes may not be seen.

Increasing frequency can increase detail but also increases load on the endpoint, Agent, and data pipeline. Choose according to observability requirements and source capacity.

## 3. Preparing a synthetic endpoint

You can use an existing application that has an endpoint permitted for observation. If none is available, the Node.js example below creates a local endpoint with static data containing no user information.

Save as `metrics-demo.mjs` in your practice directory:

```javascript
import http from 'node:http';

const body = [
  '# HELP lab_queue_depth Number of synthetic jobs waiting.',
  '# TYPE lab_queue_depth gauge',
  'lab_queue_depth{queue="payment"} 7',
  'lab_queue_depth{queue="email"} 2',
  '# HELP lab_worker_busy Number of synthetic busy workers.',
  '# TYPE lab_worker_busy gauge',
  'lab_worker_busy 3',
  ''
].join('\n');

const server = http.createServer((request, response) => {
  if (request.method !== 'GET' || request.url !== '/metrics') {
    response.writeHead(404);
    response.end('Not found\n');
    return;
  }

  response.writeHead(200, {
    'content-type': 'text/plain; version=0.0.4; charset=utf-8'
  });
  response.end(body);
});

server.listen(9105, '127.0.0.1', () => {
  console.log('Synthetic metrics endpoint: http://127.0.0.1:9105/metrics');
});
```

Start in an environment with Node.js supporting the APIs used in the example:

```powershell
node .\metrics-demo.mjs
```

The endpoint serves only synthetic data on loopback. The numbers 7, 2, and 3 are not read from a real queue. The goal is to test collection and mapping mechanics before replacing with a real source.

### 3.1. Test from a meaningful location

From an environment that can access the endpoint, test:

```powershell
Invoke-WebRequest -Uri 'http://127.0.0.1:9105/metrics'
```

Or with curl:

```bash
curl --fail --max-time 5 http://127.0.0.1:9105/metrics
```

Results must have an appropriate HTTP status and the exposition payload as designed. An HTML login page or reverse proxy error page is not a valid metrics endpoint even if the request returns content.

If the Agent is in a container, `127.0.0.1` inside the Agent container does not automatically point to an application running on the host or another container. Use an address and endpoint exposure method fitting the permitted network.

## 4. Configuring the OpenMetrics integration

For an Agent installed directly on Linux in the standard layout, the config file is typically organized under:

```text
/etc/datadog-agent/conf.d/openmetrics.d/conf.yaml
```

The actual path depends on OS and Agent packaging. With Helm, operators, or centralized configuration management, place contents in that tool's canonical source rather than editing a file that will be overwritten.

Example using a schema with `openmetrics_endpoint`:

```yaml
init_config: {}

instances:
  - openmetrics_endpoint: http://127.0.0.1:9105/metrics
    namespace: learning
    metrics:
      - lab_queue_depth: queue.depth
      - lab_worker_busy: worker.busy
    tags:
      - env:lab
      - service:learning-checkout-api
```

Meaning:

| Key | Role in example |
| --- | --- |
| `openmetrics_endpoint` | Address the Agent reads data from |
| `namespace` | Prefix for Datadog metric names per integration mechanism |
| `metrics` | Selected source metrics and mapped names |
| `tags` | Additional context for the instance |

The example uses gauges, so expected destination names per mapping are:

```text
lab_queue_depth → learning.queue.depth
lab_worker_busy → learning.worker.busy
```

Verify actual names via check output and received data. Do not infer names for every metric type from this simple rule, especially counters and histograms which have suffixes or type-based conversions.

### 4.1. Namespace here is not a Kubernetes namespace

`namespace: learning` in OpenMetrics configuration serves metric naming organization. It does not declare a Kubernetes namespace and does not automatically attach the workload to a deployment namespace.

If `kube_namespace` or other Kubernetes metadata is needed, there must be a source relationship and appropriate enrichment mechanism. The two concepts share the word namespace yet serve different roles.

### 4.2. Do not mix schemas across generations or integrations

OpenMetrics configuration may differ from older Prometheus/OpenMetrics mechanisms or dedicated integrations. Keys such as source URL and collection options must follow the schema actually supported by the deployed version.

The lesson example picks the `openmetrics_endpoint` configuration path; do not add a key from another mechanism just because you saw it in an old sample file. Before transferring configuration, verify the integration and corresponding capabilities.

### 4.3. Start with a small list

Two source metrics are enough to confirm the path and mapping. Selecting the entire endpoint upfront can collect thousands of unnecessary combinations or hit limits.

Once accurate data arrives, expand by question: do you need throughput, queues, errors, or resources? Every added metric should have a clear consumer and meaning.

## 5. Applying and verifying at the Agent

After placing configuration in the right management source, apply it per the Agent deployment method. Some changes require a reload or restart depending on supported capabilities; do not assume editing a file takes effect automatically.

For typical Linux installations, common diagnostic commands are:

```bash
sudo datadog-agent configcheck
sudo datadog-agent check openmetrics
sudo datadog-agent status
```

Invocation may differ on Windows or in containers. The `check` command actively reads integration targets, so use it within authorized scope and know which instances will be checked.

### 5.1. Check loaded configuration

Look for the instance with endpoint `http://127.0.0.1:9105/metrics`, the right namespace, and metric list. If missing, check file path, config generation source, YAML, and application step.

Configuration being recognized does not prove the endpoint is reachable or the payload can be parsed.

### 5.2. Check the check run

Expect to see the check read the endpoint and emit the selected gauge metrics. If errors occur, categorize them:

- Unable to connect: address, port, network namespace, or source not running.
- Unexpected HTTP response: route, authentication, reverse proxy, or source status.
- TLS failure: hostname, CA, certificate, clock, or proxy path.
- Parse failure: exposition format or content not as expected.
- No selected metrics emitted: source names and selection/mapping config.

A successful manual run must still be reconciled against the live schedule and Agent-to-Datadog delivery path.

### 5.3. Check status over more than one cycle

Ensure the check continues running without recurring errors and the Agent can ship data. If the endpoint is occasionally slow, observe timeouts and source resources rather than a single quick terminal call.

Diagnostic output may contain addresses, configurations, or infrastructure details. Share only what is necessary and never put secret values into reports.

## 6. Querying metrics in Datadog

Open metric exploration or querying in the right organization, choosing a time range after the check became active.

Find the two destination names from the example:

```text
learning.queue.depth
learning.worker.busy
```

Illustrative query:

```text
avg:learning.queue.depth{env:lab,service:learning-checkout-api} by {queue}
```

With a single lab source, expect the `payment` group near 7 and `email` near 2 at the viewed aggregation level.

Query for workers:

```text
avg:learning.worker.busy{env:lab,service:learning-checkout-api}
```

Expect a value near 3 while the source is active. Because data is static, the chart has no business fluctuation; this helps verify names, tags, and the path first.

### 6.1. Confirm labels became meaningful tags

Check that `queue` is present on the queue metric, while the worker metric does not need that label. Distinguish missing tags caused by errors from the source lacking that dimension by design.

Common Agent tags and source context may be added. If conflicting `service`/`env` values appear, find where values are assigned rather than adjusting queries to accept both.

### 6.2. Choose appropriate aggregation

If two queues are independent, summing can describe total backlog. If multiple exporters measure a shared queue, summing all series can double-count.

Know which resource each sample represents, then choose filtering, grouping, and aggregation. A gauge metric does not dictate whether `sum` or `avg` must be used for every question.

## 7. When the source has counters

Counters usually represent an increasing total and can reset when the process or source restarts. A source request-count metric may carry a `_total` suffix per exposition conventions.

The integration must convert it according to supported semantics rather than treating cumulative totals as new requests on each read. Selection rules and destination names may have suffix-handling rules depending on integration type and version.

When adding a counter:

1. Read its `TYPE` and source meaning.
2. Confirm name-selection rules, especially with suffixes like `_total`.
3. Inspect what metric and type the check actually emits.
4. Generate a finite number of events to observe the change.
5. Test behavior on source reset in a lab if that is an important requirement.
6. Use appropriate count/rate representation in queries.

Do not change a counter into a gauge just to avoid an unfamiliar suffix rule. Doing so alters semantics and can produce misleading throughput charts.

## 8. When the source has histograms or summaries

### 8.1. Histograms generate many source series

A classic histogram can export buckets along with sum and observation count. If one label set has `b` buckets, the buckets plus `_sum` and `_count` alone create many source series.

Multiplying by combinations of route, status, or other groups causes sample count to grow rapidly. This is a source metric model, not a direct Datadog billing formula.

### 8.2. Determine conversion before collecting broadly

Options for collecting buckets, converting into an appropriate data type, or keeping statistical parts depend on integration, version, and configuration. Know which questions the output supports, such as aggregated percentiles versus averages from sum/count.

Do not assume buckets automatically become a distribution queryable for any percentile as intended. Confirm conversion configuration and actual queries.

### 8.3. Summaries and percentiles cannot be naively aggregated

A summary may export quantiles computed at the source. Averaging p95 across multiple instances does not yield the system-wide p95.

If the goal is percentiles across the combined request set, you need appropriate data and aggregation mechanisms. Collecting a metric named `p95` as a gauge only preserves that number and cannot reconstruct the underlying distribution that produced it.

## 9. Controlling labels and cardinality

An endpoint can have few metric names yet very many label combinations. For example:

```text
route × status × region × customer_id
```

If `customer_id` or request ID has many values, series count can surge. Labels containing full URLs or unique codes also continually spawn new series.

### 9.1. Choose dimensions with observability value

| Label | Benefit | What to consider |
| --- | --- | --- |
| Normalized route | Groups endpoint behavior | Use `/orders/{id}` instead of every unique URL when the goal is route |
| Result/status | Distinguishes success and failure | Understand grouping level and code semantics |
| Stable queue or component | Pinpoints components | Is the value set bounded/managed? |
| Request/customer ID | Detailed investigation | Usually better suited to logs/traces; avoid putting on every metric |
| Token, email, or sensitive content | Rarely needed for metrics | Do not collect merely for convenient filtering |

### 9.2. Dropping labels can lose the ability to distinguish sources

Do not drop a label simply because it has many values without understanding what each series represents. If two distinct sources collapse into the same context, meaning can be lost or undesired aggregation behavior can occur.

Prefer reducing at the source, normalizing routes, or using supported processing options. After changes, inspect results and aggregations, not just the reduction in series count.

### 9.3. Do not assume Prometheus server labels exist

When the Agent reads an exporter directly, labels previously added by target config or relabeling in a Prometheus server may not appear automatically. Identify the source of each label and add context via an appropriate mechanism.

Having the same metric names in an exporter payload does not guarantee all previous query context is preserved when switching collection paths.

## 10. Networking, authentication, and protecting endpoints

Metrics endpoints can expose internal details about services, resources, or deployment structure. Expose only the scope required for the collection component to access.

If the source needs HTTPS or authentication, configure per integration capabilities and environment secret management. Never write real passwords/tokens into examples or use TLS-verification bypass as a default solution.

Test from where the Agent runs. A laptop calling the endpoint does not prove an Agent in another network namespace shares the same access path.

With Kubernetes or containers, automatic discovery can be used per supported mechanisms. If you simultaneously keep a static configuration pointing to the same target, check for duplicate scraping risks.

## 11. Common errors

| Symptom | Possibility to check | How to verify |
| --- | --- | --- |
| HTTP returns 200 but check parse fails | Payload is not valid exposition | Inspect content type and actual body; watch out for intermediate HTML pages |
| Check cannot connect to loopback | Agent and exporter in different network scopes | Address from Agent's environment and endpoint exposure |
| Check runs but selected metrics missing | Source name or mapping mismatch | Actual payload, type/suffix rules, check output |
| Metric has unexpected prefix | Namespace or mapping | Effective configuration and destination metric name |
| Gauge shows different value from source just observed | Multiple sources, timing, or aggregation | Split by tags, match window and aggregation |
| Counter increases at wrong rate | Misunderstood cumulative/count/rate/reset | Source contract and destination metric type |
| Group count spikes | Dynamic labels or too many selected metrics | Actual combinations and source changes |
| Duplicate data | Static scrape and discovery hitting same target | Effective instance list and source addresses |
| Logs present but no endpoint metrics | Two independent configuration paths | Inspect OpenMetrics integration separately |
| Check healthy but invisible in Datadog | Delivery path, site/organization, or query | Agent status and fresh data by tags/time |

## 12. Scaling from lab to real sources

Once the two sample gauges work:

1. Pick a real endpoint authorized for observation.
2. Take a small set of metrics tied to operational questions.
3. Record source name, type, unit, labels, and expected destination name.
4. Verify counters/histograms per integration rules rather than inferring from sample gauges.
5. Evaluate cardinality before and after collection.
6. Confirm no other path is unintentionally double-collecting.
7. Validate key dashboards or monitors with fresh data.
8. Record owner, scrape cadence, and handling when the endpoint fails.

Collecting via generic OpenMetrics may generate data falling under custom metrics depending on product and usage configuration. Inspect actual account usage rather than estimating cost solely from the number of names appearing in a source file.

When no longer using the lab source, stop the application and update check configuration per the lesson lifecycle. A check continuing to call a stopped endpoint creates errors with no operational value.

## 13. Practice exercise and completion criteria

Perform on the synthetic source or an authorized environment:

1. Read the endpoint and identify the name, type, labels, and value of each sample.
2. Configure the OpenMetrics integration with the two selected gauges.
3. Apply the change in the canonical Agent configuration source.
4. Check the instance and check execution.
5. Find destination metric names in Datadog.
6. Group `learning.queue.depth` by `queue` and explain the two source values.
7. Confirm appropriate `env`/`service` tags and source context.
8. Explain the difference between a metric namespace and a Kubernetes namespace.
9. Describe what must be verified before adding a counter or histogram.
10. Point out a label that could increase cardinality and a handling approach that preserves semantics.

Result reports should include the source endpoint, selected metrics, mapping, evidence of check execution, and queries showing fresh data. When these parts connect, you have a Prometheus/OpenMetrics collection path that can be explained, verified, and scaled to real observability needs.