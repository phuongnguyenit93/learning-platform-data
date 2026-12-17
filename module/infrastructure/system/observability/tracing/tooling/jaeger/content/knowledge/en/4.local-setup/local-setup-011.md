# Capturing Versions, Configurations, and Sample Data to Reproduce Results

An observation is only useful if others can rebuild the environment and verify the same behavior. When testing Jaeger v2 on a personal machine, record the Jaeger version, image digest, actual configuration, trace-generation tool, runtime parameters, and query evidence. Simply noting "ran Jaeger with Docker and sent a few traces" means the next run might pull a different image, bind the receiver to a different address, or send different data, leading to incomparable results.

This lesson establishes a repeatable local workflow for Jaeger v2: launching all-in-one via Docker, sending sample traces over OTLP, verifying data in the Jaeger UI/API, and packaging version metadata alongside evidence. The all-in-one environment uses memory storage, making it suitable for learning, quick validation, and short-term bug reproduction. Trace data is lost when the process stops or restarts; use persistent storage if the test requires retaining data across multiple sessions.

## 1. Defining Scope and Reproduction Conditions

Before running, state the exact question to test. For example:

- Does Jaeger v2 receive OTLP/gRPC traces from a local application?
- Does the `service.name` resource attribute appear properly in the service list?
- Does the trace contain the expected spans, attributes, status, and parent-child relationships?
- Does changing the receiver endpoint or batch configuration alter ingest outcomes?
- Does an export error occur at the collector or inside the application?

Each test run should have one primary objective, one input dataset, and clear PASS/FAIL criteria. Do not change multiple variables at once when isolating root cause. For example, when testing an OTLP connectivity issue, keep the image and generator fixed and only vary the endpoint or protocol.

A minimal reproduction bundle should record:

| Information Group | Details to Record |
|---|---|
| Test host | OS, CPU architecture, Docker Engine/Desktop version, and Go version if using telemetrygen |
| Jaeger | Release tag, registry, image digest, command/args, and role |
| Configuration | Complete YAML file or confirmation of embedded all-in-one config, `--set` flags, and SHA-256 |
| Input data | Trace-generation tool, version, trace count, rate, service name, and attributes |
| Connectivity | OTLP protocol, endpoint, port, TLS/authentication, and network path |
| Results | Run timestamp, trace IDs, service/operation, span count, status, and screenshots/logs/API responses |
| Limitations | Sampling, memory storage, retention, resource limits, and factors that may alter outcomes |

Distinguish two goals. **Reproducing the same scenario** means using the same version, config, and parameters to produce similarly shaped data. **Reproducing the exact same trace** also requires keeping trace IDs, span IDs, timestamps, attributes, and data order identical; standard random generators do not emit identical IDs across runs.

## 2. Pinning Versions and Gathering Host Details

Do not use the `latest` tag in a test intended for long-term comparison. Tags can move to a newer image on the next pull. Pick a concrete release, such as `2.23.0`, and record the digest of the pulled image. If using another release, replace the tag across all commands and record the exact actual values.

Example pulling Jaeger v2:

~~~bash
docker pull cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
~~~

Record tool and image versions:

~~~bash
docker version
docker image inspect cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 \
  --format '{{json .RepoDigests}}'
~~~

If using Docker Compose, also record `docker compose version`. If using `telemetrygen`, record `go version` and the installed module version. In Windows PowerShell you can run:

~~~powershell
docker version
docker image inspect cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 --format '{{json .RepoDigests}}'
go version
~~~

The image tag documents the chosen release; the digest identifies the exact pulled image content. Save both so others see the deployment intent and can verify the actual binary/image. Also record the UTC timestamp, machine or runner identifier per team convention, CPU architecture, and OS version. Never place tokens, passwords, or secret environment variables into evidence manifests.

## 3. Starting Jaeger v2 All-in-One

All-in-one is suited for verifying the basic path. One process combines collector and query functions while using in-memory storage. The default UI is reachable at `http://localhost:16686`; OTLP/gRPC listens on `4317`, and OTLP/HTTP listens on `4318`.

Start the container in the background with a pinned release image:

~~~bash
docker run -d --name jaeger \
  -p 16686:16686 \
  -p 4317:4317 \
  -p 4318:4318 \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 \
  --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317 \
  --set=receivers.otlp.protocols.http.endpoint=0.0.0.0:4318
~~~

The two `--set` flags bind receivers to all interfaces inside the container so published ports can accept connections from the host. This is an important check when an app sends to `localhost` on the same machine yet the container reports no data. Even when using a release whose embedded config already binds properly, still record the effective configuration and exact command executed.

In PowerShell, you can run the same command on one line:

~~~powershell
docker run -d --name jaeger -p 16686:16686 -p 4317:4317 -p 4318:4318 cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317 --set=receivers.otlp.protocols.http.endpoint=0.0.0.0:4318
~~~

Inspect container status and startup logs:

~~~bash
docker ps --filter name=jaeger
docker logs --timestamps jaeger
docker inspect jaeger --format '{{.Config.Image}} {{json .Config.Cmd}}'
~~~

Visit `http://localhost:16686`. If the UI fails to open, verify that the container is running, the host port is not occupied by another process, and the query HTTP endpoint binds the right interface. Do not conclude Jaeger is broken just because the browser fails to connect; the collector may be healthy while the query endpoint is unpublished or misconfigured.

## 4. Saving a Dedicated YAML File When Config Control Is Needed

The embedded all-in-one config is convenient for initial trials. When you need to modify receivers, processors, or storage, save the configuration to a file so it can be diffed and hashed. Jaeger v2 uses OpenTelemetry Collector-format YAML defining enabled receivers, processors, exporters, and extensions.

Example local config with OTLP receiver and memory storage:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      local:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: local
    http:
      endpoint: 0.0.0.0:16686

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  jaeger_storage_exporter:
    trace_storage: local

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

Save as `jaeger-local.yaml`. The memory backend holds traces only in process memory up to the trace limit; data does not survive restarts. This config is for local tests. When switching backends, follow that storage component's schema and verify indexing, credentials, TLS, retention, disk space, and permission requirements.

Run with the configuration file:

~~~bash
docker run -d --name jaeger \
  -p 16686:16686 \
  -p 4317:4317 \
  -p 4318:4318 \
  -v "$PWD/jaeger-local.yaml:/etc/jaeger/config.yaml:ro" \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 \
  --config /etc/jaeger/config.yaml
~~~

In PowerShell, use a bind mount with the full path:

~~~powershell
docker run -d --name jaeger -p 16686:16686 -p 4317:4317 -p 4318:4318 --mount "type=bind,source=$((Get-Location).Path)\jaeger-local.yaml,target=/etc/jaeger/config.yaml,readonly" cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 --config /etc/jaeger/config.yaml
~~~

Inspect logs to verify the file loaded, components exist, and the pipeline started cleanly. A component specified in YAML that is not compiled into the image will cause the process to reject the config. Whenever editing YAML, save the new hash and document what changed before re-running.

Generate a SHA-256 hash for the config file:

~~~bash
sha256sum jaeger-local.yaml
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash .\jaeger-local.yaml -Algorithm SHA256
~~~

## 5. Generating Sample Trace Data with `telemetrygen`

`telemetrygen` is a synthetic telemetry generator from OpenTelemetry Collector Contrib. It can emit a fixed number of traces or run for a set duration at a configured rate. Pin the tool version to reduce variance across runs.

Install a specific version:

~~~bash
go install github.com/open-telemetry/opentelemetry-collector-contrib/cmd/telemetrygen@v0.149.0
~~~

Confirm the command is in `PATH`:

~~~bash
telemetrygen traces --help
~~~

Send five traces to Jaeger over OTLP/gRPC:

~~~bash
telemetrygen traces \
  --otlp-endpoint localhost:4317 \
  --otlp-insecure \
  --traces 5 \
  --service checkout-demo \
  --otlp-attributes 'deployment.environment.name="local"' \
  --telemetry-attributes 'http.request.method="GET"' \
  --telemetry-attributes 'http.response.status_code=200'
~~~

Resource attributes like `service.name` and `deployment.environment.name` describe the telemetry source. Span attributes like `http.request.method` and `http.response.status_code` attach to spans. You can change the service name or add attributes to check how Jaeger displays and filters data. Keep parameters unchanged across runs if comparing the exact same workload.

To test OTLP/HTTP, use `telemetrygen`'s HTTP mode and endpoint `localhost:4318`; check `telemetrygen traces --help` for your exact version to confirm HTTP flags and OTLP paths. Never send HTTP protocol requests to the gRPC port or vice versa.

The generator typically creates new trace IDs, span IDs, and timestamps on each execution. Consequently, trace counts, service names, and attributes are repeatable, whereas specific IDs differ. If you need to verify the exact same trace, store an OTLP fixture or use a test app with controlled data and IDs; record the new trace IDs from each run for correlation.

## 6. Using a Demo App for Multi-Service Traces

`telemetrygen` is great for testing receivers and service discovery. When you need to observe multi-service relationships, cross-step latency, or the dependency graph, using an instrumented demo app yields data closer to real traffic.

Jaeger provides the HotROD app featuring multiple microservices and OpenTelemetry instrumentation. Run it per the Jaeger repository instructions:

~~~bash
git clone https://github.com/jaegertracing/jaeger.git
cd jaeger/examples/hotrod
docker compose up
~~~

The demo environment may evolve along repository branches. For results that must stay reproducible over time, check out the tag or commit matching your chosen release, and save the commit SHA, Compose file, and service image digests. Do not use a moving development branch as a multi-month baseline without recording the commit.

HotROD is well suited for exploring service dependencies, request timelines, errors, and latency sources. Record the user actions performed in the app (such as selecting a route or triggering a request), run timestamps, and resulting trace IDs. Identical UI actions can generate new IDs and timestamps each time.

## 7. Verifying Data Was Ingested and Queried

After the generator finishes, open the Jaeger UI at `http://localhost:16686`:

1. Select `checkout-demo` from the service dropdown.
2. Search within the time window covering the run.
3. Open a trace and check trace ID, span count, operation, duration, and attributes.
4. Cross-check resource attributes against the sent service name and environment.
5. Record the trace ID and expected findings in the test log.

You can check the service list via the Query API:

~~~bash
curl -fsS http://localhost:16686/api/services
~~~

In Windows PowerShell, use `curl.exe` to invoke the curl binary:

~~~powershell
curl.exe -fsS http://localhost:16686/api/services
~~~

The response should list the service that emitted traces. The API returning the service list does not prove every span is intact; still open a trace and inspect details. If the service is missing, check generator logs, OTLP endpoint, receiver bind address, container logs, and samplers before altering storage.

A PASS run can be defined as follows:

| Condition | Expected Result |
|---|---|
| Jaeger process | Container running and logs free of critical config errors |
| OTLP endpoint | Generator sent cleanly with no connection or export errors |
| Service discovery | `checkout-demo` appears in UI/API |
| Trace lookup | Trace found within the test time window |
| Span inspection | Expected spans and configured attributes present |
| Evidence | Trace ID, timestamp, command, image digest, and config hash recorded |

## 8. Packaging Evidence from a Run

Each run should have its own directory with a unique ID, such as `run-20261208-153000`. Do not overwrite previous run results. Suggested layout:

~~~text
evidence/
└── run-20261208-153000/
    ├── manifest.yaml
    ├── jaeger-local.yaml
    ├── jaeger-config.sha256
    ├── commands.txt
    ├── jaeger-image.txt
    ├── jaeger.log
    ├── telemetrygen.log
    ├── trace-ids.txt
    ├── services-response.json
    └── observations.md
~~~

`manifest.yaml` can follow this structure:

~~~yaml
run:
  id: run-20261208-153000
  started_at_utc: "2026-12-08T08:30:00Z"
  purpose: "Verify OTLP ingestion into local Jaeger v2"

host:
  os: "Windows 11"
  architecture: "amd64"
  docker_engine: "record exact version"

jaeger:
  image: "cr.jaegertracing.io/jaegertracing/jaeger:2.23.0"
  digest: "record RepoDigest"
  role: "all-in-one"
  storage: "memory"
  ui: "http://localhost:16686"
  otlp_grpc: "localhost:4317"
  otlp_http: "localhost:4318"
  config_sha256: "record hash or embedded-default"

generator:
  name: "telemetrygen"
  version: "v0.149.0"
  protocol: "otlp-grpc"
  service: "checkout-demo"
  traces: 5
  attributes:
    deployment.environment.name: "local"
    http.request.method: "GET"
    http.response.status_code: 200

result:
  status: "PASS or FAIL"
  trace_ids:
    - "record trace ID from Jaeger UI"
  notes: "record observed span count and differences"
~~~

The values in the example are placeholders. Replace them with data collected from the actual test machine; do not leave placeholder strings in published records. If using the embedded config, record `embedded-default` along with all `--set` overrides instead of fabricating a config file.

Capture these artifacts:

- Image tag and digest; actual container command/args.
- Docker version, OS/architecture, and `telemetrygen` version.
- Mounted YAML or embedded config info with overrides.
- SHA-256 hash of the configuration file.
- Jaeger startup logs and trace generator logs.
- Trace IDs, service name, span count, attributes, and query outputs.
- UI screenshots if helpful for illustration; note timestamp and matching trace ID.

Before sharing the bundle, review logs and manifests to scrub tokens, passwords, private endpoints, or business data. Never commit secrets to a repository alongside test configs.

## 9. Distinguishing Effective Config from Intended Config

A YAML file on disk is not necessarily the file the running process read. A container might mount the wrong path, run a stale image, or execute a different command. To verify effective configuration, cross-check three sources:

1. **Host file:** YAML contents, path, and hash.
2. **Container runtime:** image, digest, command, args, mounts, and port mappings.
3. **Startup logs:** loaded config file, initialized components, and listening endpoints.

Example runtime inspection commands:

~~~bash
docker inspect jaeger --format '{{.Config.Image}}'
docker inspect jaeger --format '{{json .Config.Cmd}}'
docker inspect jaeger --format '{{json .Mounts}}'
docker port jaeger
docker logs --timestamps jaeger
~~~

If using Docker Compose, save both the Compose file and the output of `docker compose config` after variable resolution. Be careful because resolved configs may contain sensitive values; archive only sanitized output. If using environment variables in YAML, record variable names and value sources without recording raw secrets.

## 10. Troubleshooting When Results Fail to Reproduce

| Symptom | Check First | How to Verify |
|---|---|---|
| Container fails to start | Image tag, command, YAML, and components included in build | `docker logs jaeger`; check parse errors or missing components |
| UI fails to open | Port mapping, host port, query endpoint, and container state | `docker ps`, `docker port jaeger`, query extension logs |
| Generator reports connection refused | OTLP receiver, bind address, port, and protocol | Compare generator endpoint with port mapping and receiver logs |
| Generator succeeds yet service missing | Sampling, exporter, resource `service.name`, and query window | Check generator logs, `/api/services`, and trace time range |
| Service appears yet trace misses spans | Sampling, batching, processor/filter, and export errors | Open trace, verify span count and collector logs |
| Traces vanish after restart | Memory storage was recreated | Confirm storage type; use persistent backend if retention is needed |
| Results differ between two machines | Image digest, config hash, generator version, clock, and run args | Diff manifests from both runs |
| Host sends fine yet another container fails | Network addressing and inter-container DNS | Use service name on shared Docker network; verify network and ports |

When comparing timestamps across spans, synchronize host and container clocks. Clock skew can make display ordering or durations confusing. Also select the same time range in the Jaeger UI; data may have ingested properly yet sit outside the search window.

If traces do not appear, follow the path from start to finish: app creates spans, SDK exports OTLP, receiver accepts requests, processors do not drop them, exporter writes storage, and query reads storage. Do not remove the container or alter config before saving logs and manifests from the failed run.

## 11. Controlled Cleanup and Re-Running

After saving evidence:

~~~bash
docker stop jaeger
docker rm jaeger
~~~

With memory storage, stopping the process clears test data in RAM. To re-run, use the exact same image digest, configuration, and generator parameters; create a new run ID and save new trace IDs. If changing one factor, document the independent variable changed so readers understand why results differ.

Do not use `docker system prune` as a default cleanup step for a single lab; that command can delete images or volumes unrelated to the current test. Stopping and removing just the Jaeger container is enough for the example above.

## 12. Checklist to Complete a Test Run

Before marking a result as reproducible, confirm:

- Jaeger release tag is pinned and image digest is saved.
- OS, CPU architecture, Docker Engine, and generator versions are recorded.
- Actual YAML is saved, or embedded config and override flags are documented.
- Configuration hash and container command/args are saved.
- Container is running, receivers listen on proper interfaces, and query UI is reachable.
- `telemetrygen` version, protocol, endpoint, trace count, and attributes are pinned.
- Service, trace ID, spans, and attributes are verified in Jaeger.
- Startup logs, generator logs, API responses, and observations are saved.
- Memory storage, sampling, time range, and test limitations are clearly noted.
- Secrets are removed from the bundle before sharing.

Local results are only reliably comparable when versions, configurations, inputs, and execution conditions are all recorded. Jaeger v2 all-in-one gives a fast test path from OTLP to UI; `telemetrygen` creates repeatable workloads by count and attributes; manifests paired with logs and trace IDs enable others to verify results. For testing that requires durable data or identical per-ID traces, pair with a suitable persistent storage backend or controlled OTLP fixtures.

## References

- [Jaeger v2.23 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [Jaeger — Configuration](https://www.jaegertracing.io/docs/2.dev/deployment/configuration/)
- [OpenTelemetry Collector Contrib — telemetrygen](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/cmd/telemetrygen)
- [Jaeger — HotROD demo](https://github.com/jaegertracing/jaeger/tree/main/examples/hotrod)
