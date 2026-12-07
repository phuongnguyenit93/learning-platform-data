# Testing the Collector Pipeline with Deterministic Inputs

## Learning objectives

After this lesson, you will be able to:

- Define inputs, transformations, and expected outputs for a Collector pipeline.
- Create fixed OTLP fixtures for traces, metrics, and logs.
- Distinguish configuration validation, component testing, integration testing, and end-to-end testing.
- Use `otelcol validate`, OTLP/HTTP, and the debug exporter to test pipelines locally.
- Build assertions based on trace ID, span ID, attributes, metric points, and log records.
- Distinguish data accepted by the receiver from data sent by the exporter and stored by the backend.
- Test filtering, transforms, batching, sampling, retries, and partial success.
- Use `telemetrygen` for smoke/load testing and understand the limits of dynamically generated data when golden outputs are needed.
- Design repeatable CI test suites without depending on a production backend.

## 1. Why use deterministic inputs?

The OpenTelemetry Collector receives traces, metrics, and logs, routing data through a chain of receivers, processors, connectors, and exporters. A minor configuration change can drop spans, alter resource attributes, change metric dimensions, or strip trace context from log records.

Testing with deterministic inputs answers specific questions:

- Does the receiver accept the right signals and protocols?
- Do processors add, modify, delete, or filter the right attributes?
- Does the batch processor emit data after the wait timeout?
- Does a connector convert data as expected?
- Does the exporter receive post-processed data?
- When input is malformed or the backend is unavailable, does the pipeline respond per its contract?

A good fixture has controlled values: service name, trace ID, span ID, span name, timestamps, metric values, log body, and attributes. Re-running the same fixture on the same configuration must yield semantically equivalent results.

~~~text
Fixed fixture
      |
      v
OTLP receiver
      |
      v
Processor / Connector
      |
      v
Exporter
      |
      v
Test sink / mock backend
      |
      v
Assertions
      |
      +---- PASS: data and transformations are accurate
      |
      +---- FAIL: missing, extra, or corrupted data
~~~

Do not use a large volume of random telemetry to verify a simple transformation. Start with a small fixture that can be inspected record by record; only afterward run smoke tests and load tests.

## 2. Collector pipeline testing layers

| Test type | Scope | Example |
|---|---|---|
| Configuration validation | Configuration structure and whether components are supported by the binary | `otelcol validate` |
| Component test | A single receiver, processor, exporter, or connector | Verify the attributes processor deletes a sensitive field |
| Pipeline integration test | Multiple connected components | OTLP receiver → resource processor → debug exporter |
| End-to-end test | Source sends telemetry to a test sink/backend | Send OTLP fixture, receive data at mock OTLP backend |
| Failure test | Behavior under errors | Invalid payload, exporter timeout, full queue |
| Performance/stability test | Throughput, latency, resources, and endurance | Telemetry bursts, soak tests |

`otelcol validate` does not replace integration testing. It does not prove backend endpoints are reachable, credentials are valid, or post-processed data meets business requirements.

## 3. Choosing tools by goal

Common tools:

- **`otelcol validate`:** validates configuration using the exact Collector distribution being deployed.
- **OTLP/HTTP fixtures:** sends JSON/protobuf payloads with fixed values into the receiver.
- **debug exporter:** inspects data the Collector passes to exporters.
- **Mock OTLP backend:** receives and stores exported data for automated test assertions.
- **`telemetrygen`:** generates synthetic telemetry for smoke tests, ingestion checks, and load generation.
- **Collector Testbed:** framework for end-to-end, correctness, benchmark, and stability testing in Collector/component development.

Each tool serves a different purpose. Fixed fixtures fit golden assertions; `telemetrygen` fits quick traffic generation; mock backends prove data actually traverses exporters; Testbed targets Collector and component developers.

## 4. Designing deterministic fixtures

A fixture should:

1. Use stable identifiers for every record.
2. Use fixed timestamps rather than generating current wall-clock time in golden tests.
3. Use known service/resource attributes.
4. Include both fields to keep and fields to transform/remove.
5. Keep record counts small so assertions are easy to read.
6. Be checked into version control alongside tests.
7. Contain no real tokens, customer data, or production secrets.

Example trace fixture with fixed trace ID and span ID:

~~~json
{
  "resourceSpans": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": { "stringValue": "checkout-api" }
          }
        ]
      },
      "scopeSpans": [
        {
          "scope": {
            "name": "pipeline-fixture",
            "version": "1.0.0"
          },
          "spans": [
            {
              "traceId": "5B8EFFF798038103D269B633813FC60C",
              "spanId": "EEE19B7EC3C1B174",
              "name": "POST /orders",
              "kind": 2,
              "startTimeUnixNano": "1700000000000000000",
              "endTimeUnixNano": "1700000000123000000",
              "attributes": [
                {
                  "key": "http.request.method",
                  "value": { "stringValue": "POST" }
                },
                {
                  "key": "http.route",
                  "value": { "stringValue": "/orders" }
                },
                {
                  "key": "test.secret",
                  "value": { "stringValue": "FIXTURE_SECRET_REMOVE" }
                }
              ],
              "status": { "code": 1 }
            }
          ]
        }
      ]
    }
  ]
}
~~~

This is OTLP/HTTP JSON mapping: field names use lowerCamelCase, trace ID/span ID are hex strings, 64-bit timestamps are decimal strings, and enums are integers. `kind` equal to `2` is `SERVER`; status `code` equal to `1` is `OK`.

The fixture intentionally includes `test.secret` to test processor field deletion. Use this synthetic string only in test environments.

## 5. Fixtures for metrics and logs

To test all three signals, you can share the same resource and scope. The following metric fixture records a cumulative monotonic sum with a fixed value:

~~~json
{
  "resourceMetrics": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": { "stringValue": "checkout-api" }
          }
        ]
      },
      "scopeMetrics": [
        {
          "scope": {
            "name": "pipeline-fixture",
            "version": "1.0.0"
          },
          "metrics": [
            {
              "name": "checkout.requests",
              "description": "Requests in fixture",
              "unit": "{request}",
              "sum": {
                "aggregationTemporality": 2,
                "isMonotonic": true,
                "dataPoints": [
                  {
                    "startTimeUnixNano": "1700000000000000000",
                    "timeUnixNano": "1700000001000000000",
                    "asInt": "3",
                    "attributes": [
                      {
                        "key": "http.route",
                        "value": { "stringValue": "/orders" }
                      }
                    ]
                  }
                ]
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

`aggregationTemporality` equal to `2` denotes `CUMULATIVE`. The metric fixture uses fixed timestamps and values so tests do not depend on execution time.

The log fixture shares the trace ID/span ID from the trace fixture to test correlation:

~~~json
{
  "resourceLogs": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": { "stringValue": "checkout-api" }
          }
        ]
      },
      "scopeLogs": [
        {
          "scope": {
            "name": "pipeline-fixture",
            "version": "1.0.0"
          },
          "logRecords": [
            {
              "timeUnixNano": "1700000000123000000",
              "severityNumber": 9,
              "severityText": "INFO",
              "body": {
                "stringValue": "checkout completed"
              },
              "attributes": [
                {
                  "key": "event.name",
                  "value": { "stringValue": "checkout.completed" }
                }
              ],
              "traceId": "5B8EFFF798038103D269B633813FC60C",
              "spanId": "EEE19B7EC3C1B174"
            }
          ]
        }
      ]
    }
  ]
}
~~~

When testing, verify the log record preserves trace ID/span ID, severity, body, and resource attributes as expected. Do not expect the Collector to fabricate correlation if the fixture omits trace context or the pipeline lacks a processor that performs correlation.

## 6. Minimal test pipeline configuration

A test pipeline can receive OTLP/HTTP, add a fixed resource attribute, batch records, and print them via the debug exporter:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  resource/test:
    attributes:
      - key: deployment.environment.name
        value: test
        action: upsert

  attributes/redact:
    actions:
      - key: test.secret
        action: delete

  batch/test:
    timeout: 1s
    send_batch_size: 10

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resource/test, attributes/redact, batch/test]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [resource/test, batch/test]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [resource/test, attributes/redact, batch/test]
      exporters: [debug]
~~~

This is an illustrative configuration for a Collector distribution that includes the OTLP receiver, resource/attributes/batch processors, and debug exporter. Verify the schema against your exact version. Here, the attributes processor deletes `test.secret` from spans/log records; the metric fixture does not contain this field.

For test pipelines, bind the receiver to loopback only. Do not use a verbose debug exporter configuration as a production pipeline without evaluating data privacy and log volume.

## 7. Validating configuration before running

Use the binary matching your installed distribution:

~~~bash
otelcol validate --config=collector-test.yaml
~~~

If using the Contrib distribution, the binary name may be `otelcol-contrib`:

~~~bash
otelcol-contrib validate --config=collector-test.yaml
~~~

After validation succeeds, launch the Collector:

~~~bash
otelcol --config=collector-test.yaml
~~~

The `validate` command checks configuration syntax and component initialization for the current binary. It does not validate fixture payloads, external backend connectivity, or final exported content.

If a component does not exist in the distribution, `validate` fails with a component creation error. This commonly happens when running the Core distribution against a configuration requiring a Contrib-only component.

## 8. Sending fixtures via OTLP/HTTP

OTLP/HTTP uses `POST` with default paths:

- Traces: `/v1/traces`
- Metrics: `/v1/metrics`
- Logs: `/v1/logs`

Send the three fixtures saved as `traces.json`, `metrics.json`, and `logs.json`:

~~~bash
curl -i -X POST http://127.0.0.1:4318/v1/traces \
  -H "Content-Type: application/json" \
  --data-binary @traces.json

curl -i -X POST http://127.0.0.1:4318/v1/metrics \
  -H "Content-Type: application/json" \
  --data-binary @metrics.json

curl -i -X POST http://127.0.0.1:4318/v1/logs \
  -H "Content-Type: application/json" \
  --data-binary @logs.json
~~~

The OTLP/HTTP Collector receiver defaults to port `4318` if the endpoint is unchanged. When an entire request succeeds, the receiver returns HTTP 200. If the response includes `partial_success`, inspect the rejected record count rather than checking only the HTTP status code.

OTLP JSON is the protobuf JSON mapping, not arbitrary JSON. Enums use integers, 64-bit timestamps normally use decimal strings, and field names use lowerCamelCase. When a fixture is rejected, check schema and data types before blaming processors.

## 9. What should output assertions check?

For the trace fixture:

- Exact trace ID and span ID sent.
- Span name is `POST /orders`.
- Span kind is `SERVER`.
- Resource contains `service.name=checkout-api`.
- Processor added `deployment.environment.name=test`.
- `test.secret` is gone after the attributes processor.
- Status and timestamps remain intact.

For the metric fixture:

- Metric `checkout.requests` is present.
- Unit is `{request}`.
- Sum has cumulative temporality and monotonic flag.
- Datapoint has value `3`.
- Attribute `http.route=/orders` remains intact.
- Resource has `deployment.environment.name=test`.

For the log fixture:

- Body is `checkout completed`.
- Severity number/text are preserved.
- `event.name=checkout.completed` remains intact.
- Trace ID/span ID match the trace fixture.
- Resource attribute was added properly.

Do not only assert record counts. A pipeline can export the right number of records while losing resources, changing types, stripping the wrong attributes, or corrupting trace context.

## 10. Using the debug exporter and its limitations

The debug exporter prints telemetry that the Collector delivers to exporters. It is useful for:

- Inspecting data after receivers and processors.
- Confirming attributes were added or removed.
- Checking span names, IDs, metric points, and log bodies.
- Comparing raw input against transformed output.

However, the debug exporter only proves data reached the debug exporter branch. It does not prove another OTLP exporter transmitted data to a backend, that the backend persisted it reliably, or that the data is queryable.

When end-to-end export verification is needed, configure a mock OTLP backend as the exporter target. The mock backend should receive requests, decode payloads, and store records for automated test assertions. You can run the mock server in the test process or in a separate container.

## 11. Integration testing with a mock backend

An integration test can follow this sequence:

1. Start a mock OTLP backend on a random port.
2. Generate a Collector config with an OTLP receiver and an OTLP exporter pointing to the mock backend.
3. Launch the Collector process using the exact distribution binary.
4. Send fixed fixtures to the OTLP receiver.
5. Wait until the mock backend receives all expected records or times out.
6. Decode requests and normalize the data.
7. Compare against expected output.
8. Stop the Collector and mock backend, releasing the port.

The mock backend should verify:

- Signals hit the right endpoints `/v1/traces`, `/v1/metrics`, `/v1/logs`.
- Accurate Resource and scope.
- Expected record counts.
- Accurate post-processor attributes.
- Absence of data requested for deletion.
- Retries may generate multiple HTTP requests for one batch; assertions must distinguish request count from logical records.

If testing with an HTTP mock backend, check OTLP/HTTP responses per protobuf JSON/binary semantics. If using gRPC, the mock server must implement the corresponding OTLP service.

## 12. Golden tests and result normalization

Golden tests compare actual output against a stored expected fixture. They fit transformations with stable semantics.

Before comparing:

- Sort attributes by key if ordering carries no meaning.
- Normalize resource/scope groups when ordering is not guaranteed.
- Keep trace ID, span ID, and metric values untouched so real regressions are caught.
- Exclude or replace timestamps only when a processor intentionally generates new timestamps.
- Do not ignore all attributes or status, as that weakens regression detection.
- Do not compare raw debug log text if formatting can change across versions.

Store golden outputs as OTLP fixtures or decoded data structures, independent of whitespace and map ordering in log text.

If a test involves processors generating dynamic values such as current timestamps, random IDs, or host resource detection, inject fixed values or normalize only those dynamic fields. Do not normalize so broadly that important discrepancies are masked.

## 13. Distinguishing telemetrygen from fixed fixtures

`telemetrygen` generates synthetic telemetry to verify Collector ingestion and generate load. Example sending traces to OTLP/gRPC:

~~~bash
telemetrygen traces \
  --otlp-endpoint localhost:4317 \
  --otlp-insecure \
  --traces 3
~~~

Flags may vary across `telemetrygen` versions; check `telemetrygen traces --help` before embedding into CI scripts.

`telemetrygen` is suited for:

- Smoke tests after starting the Collector.
- Checking whether an OTLP endpoint accepts traffic.
- Generating many spans/metrics/log records for throughput experiments.
- Short or extended load tests.

Fixed OTLP fixtures are better suited for:

- Golden assertions.
- Verifying exact trace IDs/span IDs.
- Verifying processors add/remove attributes.
- Checking metric values, temporality, and log correlation.
- Reproducing bugs with specific payloads.

Do not assume `telemetrygen` produces identical IDs or payloads across runs. When exact comparison is needed, use fixed fixtures; when volume is needed, use a generator.

## 14. Testing filters and transforms

Suppose the pipeline must delete `test.secret` and add `deployment.environment.name=test`.

Assertions:

| Input | Expected result |
|---|---|
| Span with `test.secret` | Attribute is removed |
| Span with `http.route` | Attribute is preserved |
| Resource without environment | `deployment.environment.name=test` is added |
| Resource with `environment=staging` | `upsert` replaces it with `test` |
| Log body | Unchanged if processor does not touch body |

Test both positive and negative cases. For example, a test checking only that `test.secret` vanished might miss a bug where the processor accidentally deleted `http.route` as well.

For a filter processor, send at least one record matching the drop rule and one record not matching. Assertions must confirm the right record is dropped, the right record is retained, and counts change accordingly.

## 15. Testing batching and flush timing

The batch processor may emit data only when hitting a size threshold or when its timeout expires. Tests should wait on a bounded condition rather than long fixed sleeps.

Example scenario:

- Send 3 spans when `send_batch_size` is 10.
- Acknowledge data may not appear immediately.
- Wait past the configured timeout.
- Confirm the exporter received all 3 spans.
- Send 10 spans in another burst.
- Confirm the batch flushes upon reaching the threshold.

`send_batch_size` is a flush trigger threshold, not a hard upper cap on records in a batch. If you need to test hard batch size caps, configure `send_batch_max_size` and assert per the semantics of your Collector version.

Avoid assertions overly sensitive to scheduler timing. Use polling with an overall timeout allowing reasonable jitter. Tests must fail explicitly if no data arrives by the deadline.

## 16. Testing sampling and connectors

Sampling changes the number of spans reaching downstream stages. When testing:

- Use fixtures with a fixed trace count.
- Set explicit sampler types and rates.
- When exact output is required, use 100% sampling or an appropriate deterministic sampler.
- With probabilistic sampling, do not expect a small sample to match the exact percentage.
- Verify whether the connector receives spans before or after tail sampling.
- Check output metrics and sampling metadata if supported by the connector.

With tail sampling, wait for the configured decision window before asserting. A test that stops too early may inspect before the sampler releases retained traces.

## 17. Testing errors and partial success

Pipelines must be tested against both invalid inputs and downstream failures:

| Scenario | How to induce | What to verify |
|---|---|---|
| Invalid JSON schema | Missing required field or wrong type | Receiver returns appropriate error without corrupt output |
| Payload too large | Send request exceeding test body limit | Receiver rejects per limit |
| Partial success | Use a receiver/test sink that rejects part of a batch | Rejected count and error message are surfaced |
| Exporter unavailable | Stop mock backend | Retry/queue operates per config |
| Exporter recovers | Restart mock backend | Queue drains and records reach destination |
| Queue full | Lower queue capacity in test | Enqueue failures/refused data are observable |
| Bad TLS/credentials | Use invalid test cert or synthetic token | Export fails without logging secrets |

OTLP can return HTTP 200 with `partial_success` when only part of the telemetry is accepted. Do not treat HTTP 200 alone as proof that every span, datapoint, or log record was accepted.

## 18. Testing dropped and duplicated data

Two failure modes are often hard to spot:

- **Drop:** records discarded by filters, sampling, queue overflow, or export failures after retry budget exhaustion.
- **Duplicate:** exporter retries after a timeout even though the backend already accepted the request before the response was lost.

To detect them:

1. Assign stable IDs to fixtures.
2. Count logical records at source and sink.
3. Inspect trace IDs/span IDs or fixture keys.
4. Check for duplicate IDs at the sink.
5. Compare intentionally filtered record counts against actual counts.
6. Monitor Collector self-telemetry for refused, failed, and dropped data.

Do not compare only HTTP request counts. One request may carry multiple records; a retry may resend the same batch; the batch processor may merge multiple sources into one request.

## 19. Testing configuration against the exact distribution

Collector Core and Contrib do not ship the same set of components. A configuration using a receiver, processor, or exporter exclusive to Contrib will not run on the Core binary.

In CI:

- Use the exact image/binary distribution and version deployed in production.
- Pin explicit versions; avoid `latest` in golden tests.
- Run `validate` with that binary.
- Start a real Collector process in integration tests.
- Record version/build metadata in test artifacts.
- For custom components, test with the binary built with those components.

`validate` catches missing components, schema errors, and invalid pipeline references. Starting the Collector and sending fixtures verifies the receiver binds ports and the pipeline processes data.

## 20. Collector Testbed for Collector developers

The OpenTelemetry Collector Testbed is a framework for end-to-end correctness tests, benchmarks, stability tests, and stress tests. It provides abstractions such as:

- `DataProvider` generating traces/metrics/logs.
- `DataSender` sending data to the Collector.
- `DataReceiver` receiving data from the Collector.
- `OtelcolRunner` starting and stopping Collector processes or instances in tests.
- `MockBackend` retaining data for validator comparisons.

Testbed is especially suited when developing receivers/exporters or modifying Collector internals. It targets the Go ecosystem and requires writing tests against the API of the active dependency version.

Java/Spring Boot application teams do not necessarily need Testbed. A local Collector process paired with OTLP fixtures and a mock backend is usually sufficient to test deployed pipeline configurations.

## 21. Organizing the test suite in CI

A CI pipeline can follow these stages:

~~~text
Commit / Pull Request
        |
        v
1. Lint fixtures and YAML
        |
        v
2. Collector validate
        |
        v
3. Start Collector + mock backend
        |
        v
4. Send deterministic OTLP fixtures
        |
        v
5. Wait for output with deadline
        |
        v
6. Normalize and compare golden output
        |
        v
7. Stop services and collect failure logs
        |
        v
      PASS / FAIL
~~~

Separate fast tests from long tests:

- Pull requests: `validate`, fixture integration tests, and brief failure tests.
- Scheduled CI: throughput, burst, queue recovery, and stability tests.
- Pre-release: verify against the exact Collector image/version and production-candidate config.

Every test must enforce timeouts and cleanup so failed tests never leave orphaned Collector processes, occupied ports, or background containers.

## 22. Example test matrix

| Test case | Input | Key assertions |
|---|---|---|
| Trace happy path | One fixed server span | ID, name, kind, and status preserved |
| Resource enrichment | Trace/metric/log fixtures | Environment attribute added |
| Attribute redaction | Span with `test.secret` | Synthetic secret deleted |
| Metrics correctness | Sum datapoint with value 3 | Name, unit, temporality, and value accurate |
| Log correlation | Log fixture sharing trace/span ID | IDs preserved intact |
| Filter | One matching and one non-matching record | Only expected record dropped |
| Batch flush | Below threshold and at threshold | Output appears per timeout/size |
| Export retry | Mock backend temporarily stopped | Queuing/retries and draining work properly |
| Partial success | Sink rejects partial batch | Rejected count detected |
| Duplicate check | Simulated lost response | Sink detects duplicate logical IDs |

A good test suite goes beyond the happy path. Include at least one invalid payload case, one filter/drop case, and one exporter failure case.

## 23. Common pitfalls

| Symptom | Possible cause | Fix |
|---|---|---|
| `validate` passes but test receives no data | Receiver failed to bind port or wrong protocol/path | Start Collector and send real requests |
| OTLP/HTTP returns 404 | Wrong path or receiver enabled gRPC only | Use `/v1/traces`, `/v1/metrics`, `/v1/logs` and enable HTTP |
| HTTP 200 yet missing records | Partial success or processor/filter dropped data | Check `partial_success` and post-processor output |
| Debug exporter has data but backend empty | Only tested debug branch; backend exporter failing | Point mock backend to the actual exporter under test |
| Flaky golden test | Dynamic timestamps, IDs, or ordering | Use fixed fixtures and normalize unstable fields |
| Test misses stripped attribute | Assertions checked record count only | Check attributes, resource, status, and type |
| `telemetrygen` output varies each run | Generator creates dynamic data | Use OTLP fixtures for golden tests |
| Random batch test timeouts | Not polling for flush or deadline too tight | Poll output with a sufficient overall timeout |
| Flaky sampling test | Probabilistic rate on tiny sample | Use deterministic fixtures or statistical bounds |
| CI port conflicts or hung processes | Cleanup skipped on failure | Use random ports and teardown in all branches |
| Checking request count only | One request holds multiple records or retries | Count logical record IDs at sink |

## 24. Principles for Java/Spring Boot teams

Collector pipeline tests should use small OTLP fixtures with fixed IDs and timestamps to verify exact trace, metric, and log transformations. Use `otelcol validate` for configuration checks, the debug exporter to view post-processor data, and a mock OTLP backend to prove exporters actually deliver data. `telemetrygen` helps with smoke/load tests but does not replace fixtures when golden assertions are required.

In CI, pin the Collector distribution/version, send fixtures over the exact transport, check both record counts and content, test partial success, retries, drops, and duplicates, and clean up processes/ports after every test. HTTP 200 only confirms the receiver accepted the request per OTLP semantics; inspect the sink or backend to prove data traversed the pipeline to its destination.

## References

- [OpenTelemetry Collector — Configuration and Validation](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector — Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/)
- [OpenTelemetry Collector — Quick Start](https://opentelemetry.io/docs/collector/quick-start/)
- [OpenTelemetry Protocol — OTLP Specification](https://opentelemetry.io/docs/specs/otlp/)
- [OTLP Receiver — HTTP/JSON endpoints](https://go.opentelemetry.io/collector/receiver/otlpreceiver)
- [OpenTelemetry Collector Testbed](https://pkg.go.dev/go.opentelemetry.io/collector/testbed)

## Conclusion

Deterministic inputs make Collector pipeline testing repeatable and explainable. Use fixed OTLP fixtures to verify traces, metrics, logs, and transformations; use `otelcol validate` for configuration; use the debug exporter to inspect internal output; and use a mock backend to prove exporters deliver data to their destination. `telemetrygen` suits smoke/load tests, whereas golden tests need stable IDs, timestamps, and values. Test partial success, filtering, retries, drops, and duplicates so tests accurately reflect operational behavior.
