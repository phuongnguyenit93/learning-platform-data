# Writing a Custom Agent Check When No Suitable Integration Exists

An internal system may expose useful status over HTTP or a custom interface without having a Datadog integration that meets your exact needs. A custom Agent check lets you add collection logic inside the Agent: reading the source, validating data, emitting metrics, and recording whether collection succeeded.

A custom check also introduces code that must be operated. It needs a data contract, time limits, error handling, testing, and an owner. The goal is to add an explainable observability path, not turn the Agent into a runner for arbitrary business tasks.

This lesson builds a small check reading queue depth from HTTP JSON. Sample data is generated synthetically in a lab environment.

## 1. When is a custom check needed?

Before writing code, check existing options:

| Source capability | Option to consider |
| --- | --- |
| Suitable integration already exists | Use and configure that integration per its actual capabilities |
| Has a Prometheus/OpenMetrics endpoint | Can use the corresponding integration rather than re-parsing manually |
| Application actively emits business metrics | DogStatsD or a supported intake API may fit |
| Has HTTP JSON or custom interface to turn into metrics | A custom check may be the right choice |
| Need to trace request paths | Needs tracing/instrumentation, not just a periodic check |

A good custom check usually has a small scope, stable source data, and bounded collection work. Do not put heavy data processing, business mutations, or unbounded system-wide scans inside an Agent check loop.

## 2. Example data flow

```mermaid
flowchart LR
    S[Synthetic JSON endpoint] --> C[Custom Agent check]
    C --> V[Validate schema and values]
    V --> M[Gauge: number of waiting jobs]
    V --> H[Service check: whether data could be collected]
    M --> A[Agent sending pipeline]
    H --> A
    A --> D[Datadog]
```

Sample source returns:

```json
{
  "depth": 7
}
```

Contract:

| Item | Specification |
| --- | --- |
| Method | HTTP GET |
| Content | JSON object |
| Required field | `depth` |
| Value type | Non-negative integer; booleans rejected |
| Meaning | Number of jobs waiting at the time the source measured |
| Unit | Jobs |
| Side effect | Read-only status; does not create or delete jobs |

The `depth` field is not a cumulative total of completed jobs, so it is emitted as a gauge. If the source changes semantics to a cumulative number, you must revisit the metric type and conversion logic.

## 3. Components to prepare

A file-based custom check typically has two parts:

```text
checks.d/
└─ learning_queue.py

conf.d/
└─ learning_queue.d/
   └─ conf.yaml
```

For common Linux Agent installations, these usually reside under `/etc/datadog-agent`. On Windows, configuration folders usually sit under `%ProgramData%\Datadog`. Containers or deployment management systems provide files through their own mechanisms.

The check module name and config directory must match per the Agent's check-loading mechanism. The example uses `learning_queue` in both places.

### 3.1. The Agent's Python environment

A custom check runs in the environment used by the Agent, with check APIs and libraries bundled with that installation. Do not assume your terminal's Python environment matches that environment.

Running the file directly with a system Python is not equivalent to running through the Agent. Also do not install arbitrary packages into the system environment and assume the Agent can import them.

The example uses the `AgentCheck` API and HTTP wrapper from the Agent's library suite. Confirm compatibility with your deployed Agent version. If extra dependencies are needed, manage them via supported, reproducible mechanisms.

### 3.2. Permissions and source location

The Agent must be able to read the check file, configuration file, and access the endpoint from its network environment. The account running the Agent may differ from the learner's terminal account.

`127.0.0.1` is valid only when the endpoint is reachable via the Agent environment's own loopback. If the source lives in another container or machine, use an address permitted by the network design.

## 4. Creating a synthetic JSON source

If no test endpoint exists yet, you can create a source with Node.js in your practice environment. Save as `queue-source.mjs`:

```javascript
import http from 'node:http';

const server = http.createServer((request, response) => {
  if (request.method !== 'GET' || request.url !== '/status') {
    response.writeHead(404);
    response.end();
    return;
  }

  response.writeHead(200, {
    'content-type': 'application/json; charset=utf-8'
  });
  response.end(JSON.stringify({ depth: 7 }));
});

server.listen(9106, '127.0.0.1', () => {
  console.log('Synthetic queue source: http://127.0.0.1:9106/status');
});
```

Start with a Node.js environment supporting the example's APIs:

```powershell
node .\queue-source.mjs
```

Test the source from an appropriate environment:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:9106/status'
```

The source returns only a fixed synthetic value, not a real queue system. Use it to prove the check reads, validates, and emits data accurately before connecting a more complex source.

## 5. Writing learning_queue.py

Illustrative content:

```python
import math

from requests.exceptions import RequestException

from datadog_checks.base import AgentCheck


class LearningQueueCheck(AgentCheck):
    SERVICE_CHECK_NAME = "learning.queue.source.can_collect"
    METRIC_NAME = "learning.queue.depth"

    def check(self, instance):
        url = instance.get("url")
        queue = instance.get("queue")
        timeout = instance.get("timeout", 2)
        configured_tags = instance.get("tags", [])

        if not isinstance(url, str) or not url.strip():
            raise ValueError("A non-empty url is required")

        if not isinstance(queue, str) or not queue.strip():
            raise ValueError("A non-empty queue is required")

        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError("timeout must be a positive finite number")

        if not isinstance(configured_tags, list) or not all(
            isinstance(tag, str) for tag in configured_tags
        ):
            raise ValueError("tags must be a list of strings")

        tags = list(configured_tags)
        tags.append("queue:{}".format(queue))

        try:
            response = self.http.get(url, timeout=timeout)
            response.raise_for_status()
            payload = response.json()

            if not isinstance(payload, dict):
                raise ValueError("Response must be a JSON object")

            depth = payload.get("depth")
            if (
                isinstance(depth, bool)
                or not isinstance(depth, int)
                or depth < 0
            ):
                raise ValueError("depth must be a non-negative integer")

        except (RequestException, ValueError) as error:
            self.service_check(
                self.SERVICE_CHECK_NAME,
                AgentCheck.CRITICAL,
                tags=tags,
                message="Queue status collection failed",
            )
            self.log.warning(
                "Queue status collection failed (%s)",
                type(error).__name__,
            )
            return

        self.gauge(self.METRIC_NAME, depth, tags=tags)
        self.service_check(
            self.SERVICE_CHECK_NAME,
            AgentCheck.OK,
            tags=tags,
        )
```

This is a small-scoped check for learning the mechanics. Before moving to operations, additionally evaluate endpoint contracts, authentication, response size, retry handling, and environment compatibility.

### 5.1. Why inherit from AgentCheck?

`AgentCheck` provides the interface for the Agent to run the check and receive emitted data. `self.gauge` sends a gauge measurement into the Agent's metrics pipeline; `self.service_check` emits a service check status.

The check does not need to craft HTTP requests to Datadog intake or manage a Datadog API key itself. It uses the already-configured Agent sending path.

### 5.2. Why use the HTTP wrapper?

`self.http` provides the HTTP mechanism of the Agent's check library. It lets you leverage supported configuration options and environment behaviors instead of building an unstandardized network layer.

Understand the wrapper's actual integration options when adding auth, proxies, TLS, or retries. Do not copy a key from another library and assume the wrapper accepts it.

### 5.3. Why check boolean type explicitly?

In Python, booleans have a type relationship with integers (`bool` is a subclass of `int`). If you only check `isinstance(depth, int)`, JSON `true` could be accepted as a number.

The queue depth contract requires a non-negative integer. Explicitly excluding booleans prevents a schema-violating source from silently turning into metric `1` or `0`.

### 5.4. Why not send 0 when reading fails?

A data fetch failure does not mean the queue is empty. Sending `0` on timeout or malformed JSON turns a blind spot into a false healthy signal.

The example only emits the gauge when data is valid. When collection fails, it emits a service check reporting collection failure. Monitors on queue depth need an appropriate missing-data policy if no fresh gauge points follow.

### 5.5. This service check measures collectability

The name `learning.queue.source.can_collect` and its statuses mean:

| Status | Meaning in example |
| --- | --- |
| `OK` | Valid response was read and measurement emitted |
| `CRITICAL` | Failed to retrieve status matching the contract on that run |

`OK` does not mean queue depth is at an acceptable level. A queue could have 100,000 jobs and still return valid JSON. Backlog thresholds must be evaluated separately against capacity and operational requirements.

Conversely, `CRITICAL` does not prove the queue itself is broken. Networking, authentication, the endpoint, or the schema might be at fault.

### 5.6. Why do error messages exclude the full response?

Responses or exceptions may contain URLs, data, or credentials beyond what is needed. The example logs a stable message and error class name instead of printing the entire body or instance configuration.

If more diagnostics are needed, select purposeful fields and inspect real data safely. Do not enable logging of the full environment or headers just to fix a single bug.

## 6. Configuring an instance for the check

Create configuration in the actual Agent management source with content like:

```yaml
init_config: {}

instances:
  - url: http://127.0.0.1:9106/status
    queue: payment
    timeout: 2
    min_collection_interval: 15
    tags:
      - env:lab
      - service:learning-checkout-api
      - team:learning
```

Meaning:

| Key | Role |
| --- | --- |
| `url` | Source endpoint read by custom code |
| `queue` | Stable queue name added as a tag |
| `timeout` | Wait timeout value for the HTTP call in the check |
| `min_collection_interval` | Sets minimum cadence per supported check mechanism |
| `tags` | Context emitted alongside the metric and service check |

`url`, `queue`, and `timeout` are read by the example code. Scheduling settings belong to general Agent capabilities and should be confirmed on the deployed version. Do not add arbitrary keys to YAML expecting code to pick them up automatically.

### 6.1. Each instance is a meaningful target

You can add instances for other queues if the source and logic fit. Each instance needs a clear target, tags, and owner.

Do not deploy the same check across every node reading a single shared queue value without designing deduplication or aggregation handling. Two Agents sending the same gauge can create two source series; summing them could double the observed value.

### 6.2. Keep tags within a stable value set

`queue:payment`, `env:lab`, and service name aid filtering. A request ID or a fresh ID on every run does not belong on this metric.

The queue name is deliberately taken from instance configuration, not from an arbitrary response field that could expand tags unboundedly. When multiple queues need emission, manage the target set and cardinality.

## 7. Loading and running the check through the Agent

After placing code and config in the right spots, apply per the Agent installation method. For common Linux setups, diagnostic commands look like:

```bash
sudo datadog-agent configcheck
sudo datadog-agent check learning_queue
sudo datadog-agent status
```

Invocations differ across Windows, containers, or management tools. Running `check` actively accesses configured endpoints, so use it within authorized scope.

### 7.1. Verify the module is found

If the Agent fails to load the check, verify:

- `learning_queue.py` is in the exact checks directory being used.
- Config name matches the module.
- Python syntax fits the Agent environment.
- File is readable by the account running the Agent.
- Imports are available in the installation.
- Filename does not accidentally shadow another module like `json.py`, `http.py`, or `requests.py`.

You do not need to turn the file into a standalone shell script just for the Agent to import it. Permissions and paths must follow the actual packaging.

### 7.2. Verify the instance is loaded

Configuration can be valid YAML yet miss a field required by code. In the example, a missing `url` or `queue` produces a configuration error at runtime instead of emitting a dummy value.

Inspect the configuration recognized by the Agent, not just the file in the repository. With containers or centralized configuration management, the source file may not yet have rolled out to the process.

### 7.3. Verify output

With the sample source running, expect:

```text
Metric: learning.queue.depth
Value: 7
Tags: env:lab, service:learning-checkout-api, team:learning, queue:payment

Service check: learning.queue.source.can_collect
Status: OK
```

The Agent may attach source context per configuration. Concrete results should be viewed during the check run and afterward in Datadog.

A single successful manual run does not prove automatic collection scheduling and the delivery path are healthy. Check `status` after scheduled execution, then search for fresh data at the destination.

## 8. Finding data in Datadog

Select the right organization/site and a time range after the check became active. Search for metric:

```text
learning.queue.depth
```

Illustrative query:

```text
avg:learning.queue.depth{env:lab,service:learning-checkout-api} by {queue}
```

With a single synthetic source, expect queue `payment` near `7` at the viewed aggregation level.

Verify tags, units, and source. If multiple Agents measure the same queue, understand series count and aggregation before concluding a system-wide value.

Service check is a separate status signal type; do not assume it appears as a gauge metric with the same name. Use supported service-check viewing or monitor creation tools to inspect its status.

### Testing source failure

In the lab, stop the JSON source and wait for a new check run. Expect no fresh valid gauge measurements and the service check indicating collection failed.

Previous gauge data may still show on charts or be rendered by query interpolation. Do not interpret a still-visible old line as proof the check can still read the source.

Restart the source and confirm both fresh measurements and `OK` status. This tests recovery of the collection path, not just initial startup.

## 9. Designing timeouts, retries, and bounded work

A check running inside the Agent should finish bounded work. Account for the total duration of the whole run, not just a single timeout value in code.

Depending on the library, an HTTP timeout may apply to phases like connect or read, rather than an absolute deadline across all calls and retries. Adding multiple calls, pagination, or backoff can make total duration longer than expected.

When extending a check, specify:

- Maximum targets and requests in one run.
- How pagination is handled.
- Contracted response size and how to avoid unbounded reads.
- Behavior when one target fails while others are healthy.
- Whether the schedule fits source latency.
- CPU, memory, and network usage when the fleet runs the check together.

Do not retry infinitely inside a check run. If the source stays broken, emit a collection failure signal and let operational workflows respond rather than keeping the Agent busy indefinitely.

## 10. Meaningful logic testing

Before using outside the lab, test scenarios against the contract. Write unit tests with mocked HTTP responses or fixtures fitting the check development environment.

| Scenario | Result to verify |
| --- | --- |
| `{"depth": 7}` | Emits gauge `7` and collection status `OK` |
| `{"depth": 0}` | Emits gauge `0`; this is a valid measurement |
| `{"depth": -1}` | Does not send gauge; reports collection failure |
| `{"depth": true}` | Rejects boolean as a count |
| Missing `depth` | Does not invent an arbitrary fallback value |
| JSON is an array or string | Rejects invalid schema |
| HTTP 503 or timeout | Reports unable to collect; does not send `0` |
| Missing `url` or `queue` | Visible configuration error |
| Wrongly typed `tags` | Configuration error; no unpredictable context emitted |
| Source recovers | Gauge and `OK` status return when valid data arrives |

Logic tests should focus on emission behavior, error types, and context. Running the Agent against a lab source adds evidence for imports, configuration, permissions, and networking.

Finally, an end-to-end test is still required to prove data reaches Datadog with the right name, tags, and timestamp.

## 11. Protecting data and credentials

Real sources may require authentication or HTTPS. Integrate those requirements via supported mechanisms of the environment and check library, keeping secrets out of code and source control history.

Do not put tokens into metric names or tags. Avoid logging full URLs if query parameters contain secrets, and never print raw instance configs during diagnostics.

TLS must be verified properly against hostname and trust chain. Certificate errors should be fixed at the root cause rather than bypassing verification by default.

Source permissions should suffice only for reading status. A custom check observing a queue does not need permissions to create, delete, or process jobs if the contract only calls for reading.

## 12. Packaging and operating custom checks

### 12.1. Manage code alongside configuration

Store code, schema, metric descriptions, and tests in a managed source with an owner. Deploy via a reproducible process rather than editing files manually on many machines without knowing which version runs where.

Check code and Agent versions have compatibility relationships. When upgrading the Agent, include custom checks in post-change verification lists.

### 12.2. Roll out in a small scope first

Choose one instance or a pilot group of Agents; verify source, metrics, service checks, and resource usage. Only expand once backed by evidence.

If multiple Agents can read a shared source, define collection ownership and failover clearly. Do not accidentally create duplicate measurements just because the same config file is distributed to the entire fleet.

### 12.3. Monitor the check itself

Watch recurring errors, execution duration if available, metric volume, and resource impact. A custom check can become a noise source if an endpoint is retired while configuration lingers.

Document who handles schema changes at the source or library incompatibilities. When the workload retires, remove the check, monitors, and related docs according to plan.

### 12.4. Consider graduating to a packaged integration

If a check sees wide use, gains multiple dependencies, or needs independent versioned releases, a single standalone file may no longer suffice for long-term management. Consider packaging and testing it as an integration per the supported ecosystem.

Base that decision on usage scope and maintenance needs rather than adding complexity on your very first practice check.

## 13. Common errors

| Symptom | Possibility to inspect |
| --- | --- |
| Agent reports check not found | Module name, directory, read permissions, or deployment source |
| Import error | Agent dependencies/environment, syntax, or filename shadowing a module |
| Works in terminal yet fails in Agent | Different user, environment, network, or CA store |
| Check runs yet metric is always `0` | Might be substituting a wrong default when source is missing |
| Check `OK` yet application still has issues | `OK` only measures collectability, not all business conditions |
| Gauge shows multiple sources | Multiple Agents/instances reading the same target |
| Data missing expected tags | Code did not pass tags, wrong config, or conflicting context |
| Agent CPU/memory rises | Work too heavy, huge responses, loops, or unbounded retries |
| Metric exists yet service check missing as gauge | Two different signal types needing appropriate viewers |
| Custom check fails after Agent upgrade | Code, API, or dependency compatibility needs checking |

## 14. Complete practice exercise

In an authorized environment:

1. Write a JSON contract for a non-sensitive source.
2. Run the synthetic source and test from a location meaningful to the Agent.
3. Place the check file and instance config in the right management source.
4. Run through the Agent; verify import, config, and output.
5. Find the gauge along with tags in Datadog.
6. Inspect the service check status via the supported viewer.
7. Trigger at least one schema error and one connectivity error in the lab.
8. Confirm errors are not turned into a `0` gauge.
9. Restore the source; verify fresh data and return to `OK` status.
10. Document owner, deployment method, tests, and limits of the check.

The lesson is complete when you can explain which source is read, which values are valid enough to emit metrics, and which signal indicates collection failure. A custom Agent check with clear scope, a contracted payload, and verified operations fills observability gaps while keeping the Agent manageable.