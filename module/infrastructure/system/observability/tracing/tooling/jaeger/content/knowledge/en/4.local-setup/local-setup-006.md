# Exploring Request Flows with the HotROD Application

## Objectives

HotROD (Rides on Demand) is a multi-microservice sample application provided by the Jaeger project for practicing distributed tracing. The application simulates a ride-dispatch workflow: a UI receives requests, and the backend calls dependent services to fetch customer details, locate drivers, and compute routes. OpenTelemetry instrumentation produces spans across services, while Jaeger v2 ingests the data via OTLP and lets you observe the entire journey.

This lesson guides you through starting HotROD alongside Jaeger on your personal machine, generating traffic, finding traces, and reading spans to understand service relationships, latency, and errors. This serves as the practice environment for the `OBSERVABILITY_TRACING_TOOLING_JAEGER` module, where Jaeger v2 acts as the tracing backend, processes data through its pipeline, and provides query capabilities.

Upon completion, you will be able to:

- Launch Jaeger v2 and HotROD using Docker Compose.
- Trigger real requests in the HotROD UI and confirm traces are sent over OTLP.
- Search for traces by service, operation, and time range in the Jaeger UI.
- Read timelines, parent-child spans, attributes, events, and error statuses.
- Identify dependent services, locate slow processing segments, and understand the effect of context propagation.
- Isolate issues when the application runs but traces fail to appear in Jaeger.

## What Does HotROD Simulate?

HotROD stands for *Rides on Demand*. The application consists of multiple services instrumented with the OpenTelemetry API/SDK. It is designed for learners to inspect architecture via the dependency diagram, view request timelines and errors, locate sources of latency or lack of concurrency, and explore contextual logging and baggage propagation.

Services commonly seen in traces or the dependency view include `frontend`, `customer`, `driver`, and `route`; depending on the data flow, additional dependencies such as `mysql` or `redis-manual` may appear. `frontend` is the entry point for browser requests. Downstream services handle distinct parts of the dispatch workflow. The diagram below is a conceptual model to orient you while reading traces; exact span ordering depends on the request and the running demo version.

```mermaid
flowchart TD
    U[User Browser] --> F[frontend]
    F --> C[customer]
    C --> DB[(mysql)]
    F --> D[driver]
    D --> R[(redis or driver data)]
    F --> RT[route]
    RT --> F
    D --> F
    F --> U
```

When a user submits a dispatch request, `frontend` accepts the request and calls the required dependencies to retrieve customer info, driver data, and route details. Instrumented HTTP or RPC calls can produce client spans on the caller side and server spans on the callee side. Through context propagation, these spans link to the same trace journey, allowing operators to trace from the initial request down to a slow operation or failure.

HotROD is a demo application for instrumentation and tracing. It does not represent a complete production system, nor is it meant to teach ride-hailing business design. Focus on the observable signals: which services participate, which span invokes which, where time is spent, and how context propagates.

## Preparing the Local Environment

You need:

- Docker Desktop or Docker Engine running.
- Docker Compose v2, using the `docker compose` command.
- Git to clone the Jaeger repository containing the HotROD example.
- Internet connectivity for the initial source clone and container image pulls.
- Localhost ports `8080` (HotROD), `16686` (Jaeger UI), `4317` (OTLP gRPC), and `4318` (OTLP HTTP) free and unoccupied by other programs.

You do not need Go installed if only running the containerized HotROD build. If you wish to inspect or modify the demo source code, you will need a Go toolchain matching the source version.

### Obtaining the HotROD Example

Open PowerShell or a terminal and clone the official repository:

```powershell
git clone https://github.com/jaegertracing/jaeger.git jaeger
Set-Location .\jaeger\examples\hotrod
```

The `examples/hotrod` directory contains a Docker Compose file to run the Jaeger backend and HotROD on a shared network. The current Compose file supports `JAEGER_VERSION` and `HOTROD_VERSION` variables to select image versions. For this lesson, pin a specific Jaeger v2 version rather than relying on the `latest` tag:

```powershell
$env:JAEGER_VERSION = "2.23.0"
docker compose config
```

`docker compose config` prints the configuration with environment variables interpolated. Verify that the Jaeger image uses the desired tag and HotROD has a valid image before starting. The Compose file may default `HOTROD_VERSION` to `latest`; if strict reproducibility is needed, pick a released HotROD tag and set that variable according to the README in your checked-out source. Do not assume both images share the same version number.

If using Bash or Zsh, set the variable and inspect the config equivalently:

```bash
export JAEGER_VERSION=2.23.0
docker compose config
```

## Starting Jaeger v2 and HotROD

Inside `examples/hotrod`, run:

```powershell
docker compose up
```

Compose pulls images if not cached locally, creates a shared network, and starts Jaeger and HotROD components. HotROD is configured to send traces to the OTLP HTTP endpoint `http://jaeger:4318` over the Compose network. The name `jaeger` is resolved by Docker Compose to the service container's address.

Keep the terminal open to observe startup logs. Once containers are ready, open these two URLs:

| Component | Local Address | Purpose |
|---|---|---|
| HotROD | `http://localhost:8080` | Generate requests from the demo UI |
| Jaeger UI | `http://localhost:16686` | Search and analyze traces |

OTLP ports `4317` and `4318` are exposed so other applications on your machine can also send traces to Jaeger. Within Compose, HotROD uses the internal service name `jaeger` rather than `localhost` to call the backend. Inside a container, `localhost` refers to that container itself; misusing it is a common reason applications fail to export traces.

Check status in another terminal:

```powershell
docker compose ps
```

If a service keeps restarting or exits, inspect that service's logs:

```powershell
docker compose logs --tail 100 jaeger
docker compose logs --tail 100 hotrod
```

Service names must match those in the Compose file. If the file changes across revisions, list services with `docker compose config --services`.

## Generating Requests and Traces

1. Open `http://localhost:8080`.
2. Pick an available customer in the UI.
3. Trigger a ride dispatch action following the instructions on the page.
4. Wait for the result to display, such as the assigned driver and estimated arrival time.
5. Trigger additional requests with different customers or conditions to create multiple traces for comparison.

Each action generates a new request in `frontend`. As services invoke one another and export spans successfully, Jaeger receives those spans via OTLP and stores them in the active backend. HotROD may display a direct link from a request in the demo UI to its trace in the Jaeger UI. If that link fails because the Jaeger UI is not at its default address, check HotROD's UI URL flag (`-j`) in the HotROD README.

Do not generate just one request and conclude the whole system works. Generate multiple requests to observe varying traces, then repeat the same action to compare latencies. Traces may differ in span count because execution branches and called dependencies can vary.

## Finding Traces in the Jaeger UI

Open `http://localhost:16686` and follow these steps:

1. On the Search page, select the `frontend` service if it is the request entry point.
2. Choose a time range covering the requests just sent, such as Last 15 minutes.
3. Leave the operation blank on the first search or select an operation shown in the dropdown.
4. Click Find Traces to load results.
5. Select a trace matching the time of your recent action.
6. Open the trace and examine the timeline and individual span details.

If `frontend` does not appear, refresh the page and confirm HotROD sent requests after Jaeger became ready. Verify the service filter, time range, and exporter logs before altering backend configuration.

### Reading the Timeline

The trace view lays out spans along a time axis. Each row represents an operation; bar start position and length indicate start time and duration. Nested spans show parent-child execution relationships. When opening a span, review these fields:

- **Service and operation:** component performing the work and operation name.
- **Start time and duration:** when the span began and how long it took.
- **Span kind:** role such as server or client if provided by instrumentation.
- **Parent:** direct parent span, helping clarify call structure.
- **Attributes:** metadata such as HTTP method, route, status code, or RPC details.
- **Events and status:** events during the span lifecycle and operation status.
- **Resource:** metadata identifying the telemetry-emitting service, notably `service.name`.

Start from the root or server span in `frontend`, then trace downward through child spans. A service call typically has a client span on the caller and a server span on the callee. If context propagates properly, they connect within the same trace. When a trace has parallel branches, overlapping span bars explain why total latency is less than the sum of individual operation durations.

### Identifying Sources of Slowness

A practical analysis workflow:

1. Pick a trace with higher total duration than similar requests.
2. Identify the time segment dominating the timeline.
3. Open the longest span and inspect child spans, attributes, and events.
4. Check whether the time is internal processing, waiting on a dependency, or waiting due to lack of concurrency.
5. Compare against a faster trace of the same operation.
6. Identify the service or dependency with the clearest evidence of latency.

The longest span is not necessarily the root cause. A parent span usually encompasses the duration of its child spans; adding parent and child durations double-counts time. Examine the critical path, nesting relationships, and wait intervals before blaming a specific service.

HotROD is designed to help uncover latency sources and missing concurrency. Compare multiple traces, inspect sequential versus parallel sections, and verify specific dependencies before drawing conclusions.

## Exploring Service Dependencies

Jaeger can build a dependency view from stored spans. In HotROD, this diagram helps identify services participating in requests and calls between them. Common service names include `frontend`, `customer`, `driver`, and `route`; data dependencies like `mysql` or `redis-manual` may appear depending on instrumentation and demo config.

Use the dependency view to answer:

- Which service receives requests from the browser?
- Which services does `frontend` depend on to complete dispatch?
- Which dependencies are called across many traces?
- Does a service appear in error traces or slow traces?
- Does the dependency graph change after executing different requests?

The dependency graph is an aggregated view of observed data, not proof that every request traverses every edge. An edge represents a relationship seen in traces; open concrete traces to confirm exact call chains and ordering. If a service is absent, no request may have reached it in the retained data window, or its spans may have been sampled/filtered out.

## Baggage, Logging, and Request Context

HotROD also demonstrates baggage propagation and contextual logging. Baggage is metadata carried alongside context across service boundaries. When a baggage value is set at the entry service and downstream services receive it, learners can observe how per-request metadata travels through the system and aids in analyzing contention or processing time.

Baggage does not replace span attributes. Baggage propagates across services; span attributes describe a specific recorded operation. Include only necessary values in baggage because they travel to many components and increase wire overhead. Never put passwords, tokens, personal information, or sensitive data into baggage or spans.

Contextual logs link log messages to the service and request being handled. During investigation, use timestamps, service names, and trace context to correlate logs with spans. Do not assume every log line contains a Trace ID; logging trace context depends on how the application configures its logger.

## Guided Practice Exercises

### Exercise 1: Following a Normal Request

1. Start the stack and wait for all containers to become ready.
2. Trigger a request from HotROD.
3. Find the latest `frontend` trace in Jaeger.
4. Record the Trace ID, total duration, and list of participating services.
5. Select a client span and locate its corresponding server span in the target service.
6. Trace the path from `frontend` to dependencies using the observed spans.

**Expected outcome:** you can explain how the request is broken into operations and how context links them together.

### Exercise 2: Comparing Two Requests

1. Send two requests of the same type and note their timestamps.
2. Locate both traces and compare total durations.
3. Compare durations of key operations and span counts.
4. Identify the dependency with the largest processing time difference.
5. Formulate a hypothesis about the cause and identify evidence to inspect next.

**Expected outcome:** you distinguish long spans caused by local processing, waiting on dependencies, or parallel call structure.

### Exercise 3: Tracing Errors

HotROD supports observing requests and errors in the demo. Trigger or select an error scenario provided by the app, then find the corresponding trace. Check whether spans have an error status, events, or attributes describing the error. Identify the first service that recorded the error and walk backward through preceding spans to find the related dependency.

Do not assume every error shown in the UI necessarily sets a span status to ERROR. Status recording depends on instrumentation and where the error is handled. If no error status appears, check attributes, events, and contextual logs.

### Exercise 4: Observing Baggage Impact

1. Open traces where the demo propagates baggage across services.
2. Select one span in `frontend` and one span in a downstream service.
3. Inspect the related metadata recorded on spans or logs.
4. Distinguish which metadata was propagated versus which belongs solely to the current operation.
5. Explain how per-request context helps analyze contention.

**Expected outcome:** you understand the role of context propagation and the limits of baggage in distributed investigation.

## Troubleshooting When HotROD Sends No Traces

The application may display business results even when telemetry export fails. In that case, separate checking the HotROD UI from checking the trace export path.

| Symptom | Common Cause | How to Check |
|---|---|---|
| HotROD fails to open | Container not running or port 8080 occupied | `docker compose ps`, `hotrod` logs, and port mapping check |
| Jaeger UI fails to open | Jaeger not ready or port 16686 occupied | `docker compose ps`, `jaeger` logs, and port mapping check |
| HotROD runs but no `frontend` service appears | Exporter failed to send spans | Check `OTEL_EXPORTER_OTLP_ENDPOINT`, app logs, and Jaeger logs |
| OTLP export reports connection refused | Wrong endpoint or port, receiver not listening | Check internal endpoint `http://jaeger:4318` and Jaeger status |
| HotROD container uses `localhost:4318` | `localhost` refers to the HotROD container itself | Use Compose network service DNS `jaeger` |
| Service exists but latest trace missing | Wrong time range or service filter | Widen time range, select `frontend`, refresh results |
| Only partial services appear | Branch not executed, context propagation or export failed | Open trace, check error spans, inspect downstream service logs |
| Traces vanish after Jaeger restart | Demo uses memory storage by default | Send new requests; old data is not expected to survive restarts |

Ordered troubleshooting checklist:

1. Run `docker compose ps` to confirm both Jaeger and HotROD are running.
2. Check HotROD logs to confirm the frontend server started and received requests.
3. Check Jaeger logs for receiver, OTLP, or storage errors.
4. Inspect the Compose environment to verify HotROD sends to `http://jaeger:4318`.
5. Confirm both services share the Compose network and Jaeger exposes OTLP ports.
6. In the Jaeger UI, select the right service and widen the time range.
7. Generate a new request to verify after applying a fix.

If using the `latest` tag, Compose may keep running a stale locally cached image. Pin `JAEGER_VERSION` and `HOTROD_VERSION` to compatible releases, and explicitly pull images when updating. Never delete production volumes or storage to troubleshoot a local search issue.

## Stopping the Environment and Cleaning Up

In the terminal running `docker compose up`, press `Ctrl+C` to stop the stack. Then, inside `examples/hotrod`, run:

```powershell
docker compose down
```

This command stops and removes the containers and network created by Compose. With the default demo config using memory storage, in-process traces are not preserved after containers exit. If you modified the Compose file to attach volumes or an external backend, verify those resources before cleanup.

## Completion Criteria

- [ ] Jaeger v2 and HotROD start successfully via Docker Compose.
- [ ] HotROD UI opens on `localhost:8080`.
- [ ] Jaeger UI opens on `localhost:16686`.
- [ ] Multiple requests generated from the demo UI.
- [ ] Found `frontend` traces in Jaeger.
- [ ] Read at least one client span and its corresponding server span.
- [ ] Identified services appearing in a specific request.
- [ ] Compared latency between two traces with evidence-based observations.
- [ ] Know how to check OTLP endpoints and logs when traces do not appear.
- [ ] Stopped and cleaned up the stack with Docker Compose.

## References

- [Jaeger v2 Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/) — running Jaeger and HotROD via Docker Compose.
- [HotROD README](https://github.com/jaegertracing/jaeger/blob/main/examples/hotrod/README.md) — demo features, usage, metrics, and request-to-trace links.
- [HotROD Docker Compose](https://github.com/jaegertracing/jaeger/blob/main/examples/hotrod/docker-compose.yml) — image versions, port mappings, network, and OTLP endpoint.
- [Jaeger v2 Features](https://www.jaegertracing.io/docs/2.23/features/) — trace view, dependency graphs, and trace data analysis capabilities.
