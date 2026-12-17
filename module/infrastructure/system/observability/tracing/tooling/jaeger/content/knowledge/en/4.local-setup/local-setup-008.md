# Running Jaeger and a Test Application with Docker Compose

Docker Compose lets you stand up a local Jaeger v2 environment in just a few commands: one Jaeger container receiving traces via OpenTelemetry Protocol (OTLP), one test application generating spans, and a dedicated Docker network connecting the two services. This lab uses Jaeger all-in-one with in-memory storage and a small Python application with two endpoints to produce either successful traces or error traces.

The goal is to test the full lifecycle of a trace: the application creates spans, the exporter sends them over OTLP, Jaeger ingests and stores the data, and the Jaeger UI queries the trace. This setup is ideal for learning, testing instrumentation, and verifying connectivity. Data in memory storage is lost when Jaeger stops or restarts; production requires a persistent storage backend and dedicated operational configuration.

## 1. Test Environment Architecture

Compose creates a default network for the services. The application calls Jaeger using the **jaeger** service name and internal container port. Users access the application and Jaeger UI via ports published on the host machine.

~~~text
Development machine
    |
    | http://localhost:8080/hello
    v
  demo-app container
    |
    | OTLP/HTTP to http://jaeger:4318/v1/traces
    v
  jaeger container
    |
    +---- memory trace storage
    |
    +---- Jaeger Query / UI
                 |
                 v
        http://localhost:16686
~~~

Ports used in this lesson:

| Port | Protocol/Function | Purpose |
| --- | --- | --- |
| **4317** | OTLP/gRPC | Endpoint for receiving traces over gRPC |
| **4318** | OTLP/HTTP | Endpoint for receiving traces over HTTP/protobuf |
| **16686** | HTTP | Jaeger Query API and Web UI |
| **8080** | Demo app HTTP | Send requests to generate traces |

Inside a container, **localhost** always points to that container itself. Therefore, the application uses **http://jaeger:4318/v1/traces** to send data across the Compose network; **http://localhost:4318** only works when the exporter runs directly on the host machine and the port is published.

## 2. Preparing the Directory

Install Docker Desktop or Docker Engine with the Docker Compose plugin. Verify the commands:

~~~bash
docker --version
docker compose version
~~~

Create the directory layout for the lab:

~~~text
jaeger-compose/
├── compose.yaml
└── app/
    ├── Dockerfile
    ├── requirements.txt
    └── app.py
~~~

Open a terminal inside **jaeger-compose**. Subsequent Docker Compose commands must run here so Compose finds **compose.yaml** and the **./app** build context.

## 3. Declaring Jaeger and the Application in Compose

Create **compose.yaml** in the root directory:

~~~yaml
services:
  jaeger:
    image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
    ports:
      - "127.0.0.1:16686:16686"
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
    restart: unless-stopped

  demo-app:
    build:
      context: ./app
    environment:
      OTEL_SERVICE_NAME: demo-orders
      OTEL_EXPORTER_OTLP_TRACES_ENDPOINT: http://jaeger:4318/v1/traces
    ports:
      - "127.0.0.1:8080:8080"
    restart: unless-stopped
~~~

Jaeger uses the official 2.23.0 release image. Pinning the version tag ensures subsequent runs use the same image build; when upgrading, intentionally change the tag and verify configuration compatibility. Jaeger's three ports bind only to loopback **127.0.0.1**, so test endpoints are not exposed on every network interface of the machine.

Compose automatically creates an internal network and DNS. The **demo-app** service can resolve **jaeger** without hardcoding an IP address. The OTLP/HTTP endpoint includes **/v1/traces** because the exporter in this example sends traces directly over HTTP/protobuf.

Do not add **depends_on** assuming Jaeger is immediately ready to ingest telemetry as soon as its container starts. Compose can start dependent services before the process inside completes initialization. In this lab, start Jaeger first, wait for the UI to respond, and then start the application.

## 4. Creating the Trace-Generating Python App

Inside **app**, create **requirements.txt**:

~~~text
opentelemetry-api>=1.27,<2.0
opentelemetry-sdk>=1.27,<2.0
opentelemetry-exporter-otlp-proto-http>=1.27,<2.0
~~~

These packages include the span-creation API, the SDK managing span lifecycles, and the OTLP/HTTP exporter to send traces to Jaeger. Capping the major version below 2 keeps the example compatible with 1.x APIs; in real projects, pin dependency versions with a lock file for reproducible builds.

Create **Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

EXPOSE 8080
CMD ["python", "app.py"]
~~~

Create **app.py**:

~~~python
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
    OTLPSpanExporter,
)
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.trace import Status, StatusCode


service_name = os.getenv("OTEL_SERVICE_NAME", "demo-orders")
otlp_endpoint = os.getenv(
    "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT",
    "http://localhost:4318/v1/traces",
)

provider = TracerProvider(
    resource=Resource.create({"service.name": service_name})
)
provider.add_span_processor(
    SimpleSpanProcessor(OTLPSpanExporter(endpoint=otlp_endpoint))
)
trace.set_tracer_provider(provider)
tracer = trace.get_tracer("demo.orders")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        status_code = 200
        response_body = b"hello from demo-orders\n"

        with tracer.start_as_current_span(f"GET {path}") as span:
            span.set_attribute("http.request.method", "GET")
            span.set_attribute("url.path", path)

            with tracer.start_as_current_span("inventory.lookup") as child:
                child.set_attribute("inventory.sku", "SKU-001")
                time.sleep(0.05)

            if path == "/error":
                try:
                    raise RuntimeError("simulated inventory failure")
                except RuntimeError as exc:
                    span.record_exception(exc)
                    span.set_attribute("error.type", type(exc).__name__)
                    span.set_status(
                        Status(StatusCode.ERROR, "simulated failure")
                    )
                status_code = 500
                response_body = b"simulated failure\n"
            elif path != "/hello":
                status_code = 404
                response_body = b"not found\n"

            span.set_attribute("http.response.status_code", status_code)

        self.send_response(status_code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(response_body)


if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", 8080), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        provider.shutdown()
~~~

The application creates a root span for each HTTP request and a child span **inventory.lookup**. The Resource attaches **service.name=demo-orders** so Jaeger groups traces under the proper service name. The **/hello** endpoint produces a successful request; the **/error** endpoint records an exception event, **error.type** attribute, and **ERROR** status to supply failure data for analysis.

The example uses **SimpleSpanProcessor** to export spans immediately upon ending for quick observation in a learning environment. Synchronous export adds request latency and is unsuitable for production workloads; real systems typically use **BatchSpanProcessor** to buffer and ship spans in batches.

## 5. Starting in the Right Order

First, pull the image and start Jaeger alone:

~~~bash
docker compose pull jaeger
docker compose up -d jaeger
docker compose ps
~~~

Wait for Jaeger to finish starting, then open **http://localhost:16686**. If the UI is unreachable, inspect logs:

~~~bash
docker compose logs --tail=100 jaeger
~~~

Once Jaeger is ready, build and start the application:

~~~bash
docker compose build demo-app
docker compose up -d demo-app
docker compose ps
~~~

Compose builds the image from **app/Dockerfile**, installs dependencies, and launches the HTTP server on port 8080 inside the container. This port is published at **http://localhost:8080** on the host machine.

## 6. Generating Traces and Inspecting in the Jaeger UI

Send one successful request and one error request:

~~~bash
curl.exe http://localhost:8080/hello
curl.exe -i http://localhost:8080/error
~~~

The first request returns a greeting body. The second returns HTTP 500 and creates a span with **ERROR** status and an exception event. The exporter sends traces via OTLP/HTTP to Jaeger. In Windows PowerShell, use **curl.exe** to invoke the actual curl executable instead of PowerShell's **curl** alias.

In the Jaeger UI:

1. Open **http://localhost:16686**.
2. Select **demo-orders** in the Service dropdown.
3. Choose the latest time window and click Find Traces.
4. Open the created trace and examine the root span alongside the **inventory.lookup** child span.
5. Open the **/error** request span to inspect status, attributes, and the **exception** event.
6. Compare the **/hello** trace with the **/error** trace to see the differences between successful and failed operations.

If traces do not appear right away, confirm requests reached the app, check exporter logs, and verify the selected service and time window. Even with SimpleSpanProcessor, wait briefly for processing and querying before retrying.

## 7. Inspecting Logs and Container Lifecycle

View logs for both services:

~~~bash
docker compose logs --tail=100 jaeger demo-app
~~~

Stream logs continuously while sending requests:

~~~bash
docker compose logs -f jaeger demo-app
~~~

Check container status and published ports:

~~~bash
docker compose ps
docker compose port jaeger 4318
docker compose port jaeger 16686
~~~

Common management commands:

| Command | Effect |
| --- | --- |
| **docker compose stop** | Stops containers while keeping containers and config to restart |
| **docker compose start** | Starts previously stopped containers |
| **docker compose restart jaeger** | Restarts only Jaeger |
| **docker compose build --no-cache demo-app** | Rebuilds the app without build cache |
| **docker compose down** | Stops and removes containers and networks created by Compose |
| **docker compose down --rmi local** | Removes containers, networks, and locally built Compose images |

Default Jaeger in this lesson uses memory storage. When the Jaeger process stops or restarts, traces stored in memory are lost. Running **docker compose down** followed by **up** starts a new process and does not restore previous traces. Keeping containers or images does not make in-memory data persistent either.

## 8. Troubleshooting Common Errors

| Symptom | Common Cause | Check and Resolution |
| --- | --- | --- |
| UI unreachable on port 16686 | Jaeger not running, not ready yet, or host port occupied | Check **docker compose ps**, Jaeger logs, and published ports |
| App fails to send traces | Wrong OTLP endpoint, wrong protocol, or Jaeger not ready | Verify endpoint matches **http://jaeger:4318/v1/traces** and inspect both services' logs |
| DNS **jaeger** fails to resolve | Containers not on same Compose network or service named differently | Inspect **docker compose config** and network configuration |
| Using **localhost:4318** in containerized app | **localhost** resolves to the app container itself | Use service name **jaeger** and container port 4318 |
| Jaeger receives requests but UI shows no traces | Wrong service/time range selected or exporter error | Verify **service.name**, request timestamp, and Jaeger logs |
| Trace shows only the root span | App code did not create child spans or lacks active context | Check **start_as_current_span** nesting and span creation order |
| Exception event missing | Error branch did not call **record_exception** or inspecting wrong span | Call **/error**, open the request span, and check Events |
| Traces vanish after Jaeger restart | Memory storage is ephemeral | Expected behavior; use an external storage backend if persistence is needed |
| App build fails | Dependency download failed or Docker build context error | Check build logs, file names, and re-run **docker compose build demo-app** |

You can inspect the merged Compose configuration before running:

~~~bash
docker compose config
~~~

This command catches YAML errors, variable substitution issues, or invalid build context paths. If the OTLP endpoint is wrong, distinguish host port from container port: apps inside the Compose network use **jaeger:4318**; the host uses **localhost:4318** because Compose publishes that port.

## 9. Extending the Lab

Once basic traces appear in the UI, try these variations:

- Change **OTEL_SERVICE_NAME** to another service name and send new requests. Observe how Jaeger groups traces by Resource.
- Add another child span such as **payment.authorize** or **database.query** to represent an extra processing step.
- Attach attributes such as product category, dependency name, or retry duration. Never place tokens, passwords, or personal data into traces.
- Issue several consecutive requests and search traces by service and time range.
- Switch the exporter to OTLP/gRPC using endpoint **jaeger:4317** and the matching gRPC exporter. Ensure the app and Jaeger use the same protocol.
- Create a custom Jaeger v2 config file and mount it into the container to experiment with receiver, processor, or storage changes. When running a custom config, pass **--config** per the image version's docs.

For shared or production environments, add authentication, TLS, UI/API access controls, persistent storage, resource limits, collector monitoring, and retention policies. Never expose OTLP ports to broad networks without proper access control. Also use BatchSpanProcessor, sampling, and attribute limits to control telemetry costs.

## 10. Complete Lab Walkthrough

Follow these steps in order and record evidence from the terminal and Jaeger UI:

1. Create the three application files and one Compose file as instructed.
2. Start Jaeger, confirm the UI works, and then start the demo application.
3. Send at least three **/hello** requests and one **/error** request.
4. Locate the **demo-orders** service, open one successful trace and one error trace.
5. Identify the root span, child span, Resource attribute **service.name**, **exception** event, **error.type**, and **ERROR** status.
6. Restart Jaeger, send new requests, and observe old versus new data in memory storage.
7. Stop the app, inspect Jaeger logs, and tear down the entire environment with **docker compose down**.

You have completed the lab when you can explain the OTLP path from app to Jaeger, distinguish host networking addresses from Compose service DNS, locate traces and exception events in the UI, and explain why memory storage loses data upon process restart.

## 11. References

- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): running Jaeger locally, sending traces, and opening the UI.
- [Jaeger v2.23 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): images, configuration, and Jaeger deployment modes.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): YAML configuration and pipeline components.
- [OpenTelemetry – OTLP Exporter Configuration](https://opentelemetry.io/docs/specs/otel/protocol/exporter/): endpoints, protocols, and exporting telemetry via OTLP.
- [OpenTelemetry Python – Instrumentation](https://opentelemetry.io/docs/languages/python/instrumentation/): creating tracers, spans, attributes, and events in Python applications.
- [Docker Compose – Getting Started](https://docs.docker.com/compose/gettingstarted/): defining services, building images, networking, and Compose lifecycle.
