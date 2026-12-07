# Sending an HTTP Request Trace from a Java Application

Total latency of an API indicates how long callers have to wait, but to observe processing operations inside the JVM, the application needs to produce tracing data. In a common Datadog model, the Java tracer sends data to the Trace Agent; the Agent then forwards the data to the configured site and organization.

This lesson creates a small Java HTTP server, loads `dd-java-agent.jar` into the JVM, and instruments the request-handling method. This approach clearly shows how an HTTP call produces a span without needing to set up a full web framework.

This is a lab for observing a single request-handling operation. With real framework applications, compatible instrumentation should be used to obtain proper HTTP semantics, route names, and distributed context propagation. Instrumenting a single method does not automatically replace all of those capabilities.

## 1. Objectives and Prerequisites

After this lesson, you will be able to:

- Diagram the two hops from the Java application to the Trace Agent and from the Agent to Datadog.
- Load the Java agent in the correct position within the JVM startup command.
- Configure `service`, `env`, `version`, and the Agent address.
- Generate HTTP requests and locate traces containing the corresponding handling operation.
- Compare a normal request with an intentionally slow request.
- Distinguish tracing data from logs and HTTP response codes.

Prerequisites:

- JDK 21 for the code example in this lesson, or a compatible toolchain verified for the lab.
- A copy of `dd-java-agent.jar` from the official release channel, with a version chosen to support the runtime in use.
- Docker and Docker Compose if using the Agent container as shown in the example.
- An organization, site, API key, and appropriate permissions to view APM data.
- A dedicated lab directory and authorized data usage allowance.

Record the JDK, Java tracer, and Agent image versions. When exact reproducibility is required, use approved versions or digests rather than relying on a mutable tag.

Maven or Gradle is not needed for this application. The API key is provided only to the Agent in the lab model and is not placed in Java code.

## 2. Path of a Trace

```mermaid
flowchart LR
    C[HTTP client on lab machine] --> J[JVM with dd-java-agent]
    J -->|Tracing HTTP to receiver| T[Trace Agent in container]
    T -->|Outbound to Datadog site| D[Target organization]
    D --> V[Search and inspect trace]
```

There are two distinct HTTP endpoints:

| Endpoint | Role in the Lab |
| --- | --- |
| `http://127.0.0.1:18081/hello` | Java application API to generate work to measure |
| `http://127.0.0.1:8126` | Agent tracing intake mapped to the lab machine's loopback |

The application returning HTTP 200 does not prove the tracer can send data. The tracer sending data to the Agent does not yet prove the Agent can deliver to the target organization. Each hop must be checked.

## 3. Preparing the Directory and Agent Configuration

Lab structure:

```text
java-http-trace-lab/
├─ .env
├─ .gitignore
├─ compose.yaml
├─ dd-java-agent.jar
├─ src/
│  └─ lab/
│     └─ HttpLab.java
└─ out/
```

`out` will be created upon compilation. Place the tracer JAR with verified origin and version at `dd-java-agent.jar`.

Create `.gitignore` before entering secrets:

```gitignore
.env
.env.*
out/
dd-java-agent.jar
```

Create `.env` according to the information provisioned for the lab:

```dotenv
DD_API_KEY=<lab-organization-api-key>
DD_SITE=datadoghq.eu
LAB_HOSTNAME=java-http-trace-lab-01
DATADOG_AGENT_IMAGE=datadog/agent:7
```

The EU site in the example should be replaced if the organization belongs to another site. `DD_SITE` takes the site name; do not enter the UI URL in this field.

The `.env` file may contain local secrets. Protect read permissions and do not put it into Git, tickets, or screenshots. If your environment has a dedicated secret management mechanism, use it to supply `DD_API_KEY` to the Agent.

Create `compose.yaml`:

```yaml
services:
  agent:
    image: '${DATADOG_AGENT_IMAGE:?Agent_image_must_be_selected}'
    environment:
      DD_API_KEY: '${DD_API_KEY:?API_key_is_required}'
      DD_SITE: '${DD_SITE:?Site_must_be_confirmed}'
      DD_HOSTNAME: '${LAB_HOSTNAME:?Lab_hostname_must_be_set}'
      DD_ENV: lab
      DD_TAGS: "project:java-http-trace-lab purpose:training"
      DD_APM_ENABLED: "true"
      DD_APM_NON_LOCAL_TRAFFIC: "true"
      DD_LOGS_ENABLED: "false"
    ports:
      - "127.0.0.1:8126:8126"
```

The JVM will run on the lab machine's host and connect through the mapped port to the container. `DD_APM_NON_LOCAL_TRAFFIC=true` enables receiving connections entering the container in this model. The published port is restricted to the host loopback.

The example does not mount the Docker socket or production data. It focuses on the tracing intake stage and does not configure full host collection.

Start the Agent from the lab directory:

```powershell
docker compose -p java-http-trace-lab config --quiet
docker compose -p java-http-trace-lab up -d
docker compose -p java-http-trace-lab exec agent agent status
```

Use the config validation mode that does not print interpolated contents because that configuration may contain the API key. Confirm the APM section is enabled and check for related errors before running the application.

## 4. Creating the Java HTTP Server

Create `src/lab/HttpLab.java`:

```java
package lab;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class HttpLab {
    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 18081), 0
        );
        ExecutorService workers = Executors.newFixedThreadPool(4);
        server.setExecutor(workers);
        server.createContext("/", HttpLab::handleRequest);
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            server.stop(1);
            workers.shutdown();
        }));
        server.start();
        System.out.println("HTTP lab listening at http://127.0.0.1:18081");
    }

    private static void handleRequest(HttpExchange exchange) throws IOException {
        long started = System.nanoTime();
        String path = exchange.getRequestURI().getPath();
        String route;
        int status;

        if ("/hello".equals(path)) {
            route = "hello";
            status = 200;
        } else if ("/slow".equals(path)) {
            route = "slow";
            status = 200;
        } else {
            route = "not_found";
            status = 404;
        }

        try {
            if ("slow".equals(route)) {
                try {
                    Thread.sleep(400);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IOException("Lab request interrupted", interrupted);
                }
            }
            String payload = "{\"route\":\"" + route
                + "\",\"status\":" + status + "}";
            byte[] body = payload.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set("Content-Type", "application/json");
            exchange.sendResponseHeaders(status, body.length);
            exchange.getResponseBody().write(body);
        } finally {
            exchange.close();
            double elapsedMs = (System.nanoTime() - started) / 1_000_000.0;
            System.out.printf(
                Locale.ROOT,
                "{\"timestamp\":\"%s\",\"service\":\"java-http-lab\","
                    + "\"env\":\"lab\",\"route\":\"%s\","
                    + "\"status_code\":%d,\"duration_ms\":%.2f}%n",
                Instant.now(), route, status, elapsedMs
            );
        }
    }
}
```

The application uses the JDK's HTTP server. Two routes help generate easily distinguishable data:

- `/hello`: normal response.
- `/slow`: waits approximately 400 ms before responding.

Other paths return 404. The wait time is simulated data for observation and does not represent a real slowness root cause.

Logs use only normalized routes and minimal information. Do not log query strings, authentication headers, or user content in the example.

Compile from the lab directory:

```powershell
javac --add-modules jdk.httpserver -d out src/lab/HttpLab.java
```

If compilation fails, resolve JDK, module, or code issues first. The tracer does not participate in this compilation step.

## 5. Selecting the Method to Instrument

In the lab, configure the Java tracer to create a span for the method:

```text
lab.HttpLab[handleRequest]
```

This is the value for `DD_TRACE_METHODS`, a method-tracing mechanism supported by the Java tracer. The package-qualified class name and method name must match the compiled code.

An HTTP request passing through `handleRequest` will produce an observable operation when the tracer configuration is in effect. If a parent span already exists from compatible instrumentation, the method span can sit inside that trace; if there is no active context, the method can initiate a trace.

### Limitations to Understand

Method tracing does not automatically describe full web semantics. Do not assume a custom span will have an HTTP route name, all HTTP tags, or trace context extraction from headers like web framework instrumentation.

In real applications, prioritize instrumentation compatible with the frameworks and libraries in use, then supplement with method tracing when needing to observe uncovered areas. Avoid instrumenting too many methods because it can increase overhead and span volume.

This lesson does not require modifying bytecode, adding annotations, or adding Datadog dependencies to the source code. The Java agent performs instrumentation when the JVM loads the relevant classes.

## 6. Starting the JVM with dd-java-agent

Open a PowerShell session in the lab directory and set the configuration for the Java process to be launched:

```powershell
$env:DD_SERVICE = 'java-http-lab'
$env:DD_ENV = 'lab'
$env:DD_VERSION = '1.0.0'
$env:DD_AGENT_HOST = '127.0.0.1'
$env:DD_TRACE_AGENT_PORT = '8126'
$env:DD_TRACE_ENABLED = 'true'
$env:DD_TRACE_METHODS = 'lab.HttpLab[handleRequest]'

java --add-modules jdk.httpserver '-javaagent:./dd-java-agent.jar' -cp out lab.HttpLab
```

Keep this terminal running to serve HTTP requests. Open a second terminal to generate requests and inspect Agent status.

### Common Mistakes in the JVM Command

`-javaagent` must be a JVM option, appearing before the main class name or before `-jar` when running a packaged application. If placed after the main class name, it may become an application argument instead of an option loading the Java agent.

The JAR path must be valid and readable by the JVM. For paths containing spaces, pass the entire `-javaagent:...` argument in quotes appropriate for your shell.

Variables set in this terminal are picked up by Java processes started from it via the environment mechanism. They do not automatically update a previously running JVM or a service started elsewhere.

### Application Configuration and Agent Configuration Differ

| Value | Where Set in Lab? | Purpose |
| --- | --- | --- |
| API key, site | Agent container | Forward data onward to Datadog |
| `DD_AGENT_HOST`, `DD_TRACE_AGENT_PORT` | Java process | Locate the Agent's tracing intake |
| `DD_SERVICE`, `DD_ENV`, `DD_VERSION` | Java process | Describe the application's tracing data |
| `DD_TRACE_METHODS` | Java process | Select the method instrumented in this lesson |

Setting `DD_SERVICE` on an Agent process does not automatically configure every JVM on the machine. Conversely, setting the site in an application shell does not automatically change the forwarding destination of the Agent container.

If the environment already has a dedicated tracing URL, such as `DD_TRACE_AGENT_URL`, check the effective configuration to avoid a separate target causing you to misunderstand the effect of the host and port just set.

## 7. Generating HTTP Requests and Recording the Timeframe

In the second terminal:

```powershell
Get-Date -Format o
Invoke-RestMethod 'http://127.0.0.1:18081/hello'
Invoke-RestMethod 'http://127.0.0.1:18081/slow'
Get-Date -Format o
```

Expected HTTP output:

```json
{"route":"hello","status":200}
```

And:

```json
{"route":"slow","status":200}
```

Record the timeframe and timezone to search for traces. Generate only a few requests in the lab; there is no need to generate heavy load.

In the application terminal, look for the two corresponding logs. The `duration_ms` value of `slow` is typically larger than `hello` due to the intentionally added delay. Actual duration also depends on scheduling and the lab machine.

This log confirms the method executed. Having the same service name in logs and traces does not automatically create trace ID linking; log correlation and shipping logs to Datadog require separate configuration in those respective lessons.

## 8. Verifying the Tracer Was Loaded

Read the startup information of the JVM and tracer. Determine:

- Whether the JVM accepted the `-javaagent` option and could read the JAR.
- Whether the tracer version matches the runtime.
- Whether the service name, environment, and Agent target are correct.
- Whether there are instrumentation or data-sending errors.

Do not rely solely on the HTTP server printing the "listening" line. The HTTP server can run normally when the Java agent option was omitted.

Do not assume every tracer version prints the exact same line or configuration fields. Read for meaning and avoid sharing full output if it contains unnecessary environment information.

If you change tracing variables or edit the method list, restart the JVM according to the lab procedure so the configuration is read properly. Simply editing variables in another terminal does not change a running process's configuration.

## 9. Verifying the Trace Agent Receives and Forwards

After making requests, check Agent status:

```powershell
docker compose -p java-http-trace-lab exec agent agent status
```

Focus on the tracing or APM section depending on version:

- Is APM intake enabled?
- Is there evidence of receiving data from the application after generating requests?
- Are there ongoing processing or forwarding errors?
- Are the Agent's site and credentials correct?

You can inspect the relevant scope of Agent logs:

```powershell
docker compose -p java-http-trace-lab logs --tail=100 agent
```

Review and redact sensitive information before sharing. Do not print the entire container environment because it contains the API key.

### When the JVM Cannot Reach the Agent

Check the mapped port, loopback address, and running container. In this lesson, Java runs on the host so `127.0.0.1:8126` points to the port published on the host.

If moving Java into another container, `127.0.0.1` inside that container is usually not the Agent in its own container. Update the configuration to match the deployment network, such as using the Agent service name on a shared network. Do not copy addresses from the host model to the container model without verifying the topology.

## 10. Finding Traces in Datadog

Open the right site and organization. In the APM trace viewer, select the timeframe when requests were generated and search by context:

```text
service:java-http-lab
env:lab
version:1.0.0
```

Use the corresponding filters provided by the UI. You do not need to rely on a fixed menu location to complete the lesson.

Open a trace containing the operation corresponding to the `handleRequest` method. The displayed operation or resource name depends on instrumentation and version. With method tracing, the name may show the class or method instead of the `/hello` URL.

Verify:

- Is the service exactly `java-http-lab`?
- Does the timestamp fall within the lab run?
- Is there a span for the configured method?
- Does the slow request have a duration matching the intentionally added wait?
- Are there parent spans or other spans created by compatible instrumentation?

One request can have multiple spans. Do not count the number of spans and treat that as the number of HTTP requests.

### Not Finding a Trace Does Not Prove the Request Did Not Happen

Instrumentation, sampling, collection policies, and retention all affect searchable data. Processing latency or wrong filters can also be factors.

Check in sequence: span generation, sending to the Agent, forwarding, organization, and search scope. If you need to change a sampling policy for a small check, understand its scope and impact; do not increase collection across all of production to test a lab issue.

## 11. Interpreting Duration Within Proper Scope

A method span measures the processing interval wrapped by instrumentation. The time seen by an HTTP client may also include connection setup, data transfer, and client-side processing.

Therefore:

```text
Method span duration
does not automatically equal the caller's entire perceived duration.
```

In the `/slow` lab path, `Thread.sleep(400)` creates a wait inside the method. It lets you observe a longer span without needing high CPU usage.

This also illustrates an investigation principle: high latency can come from waiting, not only computation. In real systems, additional data is needed to distinguish connection waits, I/O, locks, or dependent services.

Do not take a single lab trace as proof of service-wide latency percentiles. Evaluating P95 requires data and appropriate aggregation over a clearly defined request set.

## 12. HTTP Status Codes and Span Error Status Must Be Understood Separately

An application can return an error status code while method instrumentation only observes the method returning normally. Conversely, an exception can be handled at another layer before the user receives a response.

Therefore, do not assume every custom span automatically gets an HTTP status field or is marked as an error solely from the code you send via `HttpExchange`.

In real web applications, appropriate framework instrumentation attaches HTTP semantics. For custom operations, adding tags and error details must follow the supported tracing API along with application design.

This lesson verifies traces of successful and slow handling operations. Full error observation requires a separate test with clear definitions for exceptions, HTTP responses, and business outcomes.

## 13. Fault Isolation Table

| Symptom | Questions to Check |
| --- | --- |
| JVM reports cannot open agent JAR | Are the file, path, read permissions, and artifact integrity correct? |
| HTTP runs with no sign of tracer | Is `-javaagent` placed in JVM options before the main class? |
| No method span | Do class/package/method match `DD_TRACE_METHODS`, and did config reach the right JVM? |
| Tracer reports Agent connection error | Is the Agent running, port 8126 mapped, and address accurate for the topology? |
| Agent receives data but nothing in Datadog | Are site, API key, forwarding, product permissions, and organization correct? |
| Service found but recent trace missing | Are timeframe, filters, sampling, and retained data appropriate? |
| Changed variable but behavior unchanged | Which JVM or Agent needs to pick up the config again, and is an endpoint overriding it? |
| Span lacks expected HTTP route | Are you using method tracing or HTTP instrumentation with corresponding semantics? |

Changing the API key will not fix Java sending to the wrong port. Changing the Agent host will not fix an uninstrumented method. Identify the right stage before modifying configuration.

## 14. Completion Criteria and Evidence

A short lab report should include:

```text
JDK / Java tracer / Agent image:
Organization and site:
Service / env / version:
Request generation timeframe and timezone:

/hello request: HTTP result and local log
/slow request: HTTP result and local log

Evidence of Agent receiving data:
Trace or span located:
Observed duration and explanation:
Remaining instrumentation limitations:
```

You may include a trace reference ID or internal link per your organization's access rules. Do not include API keys or configurations containing secrets.

Completion is achieved when you locate the method span from the lab call in the right service and environment, explain the difference between the two requests, and identify the two data transfer hops. Containers still running or HTTP 200 alone are insufficient.

## 15. Stopping the Lab

Stop the application using the appropriate termination action in the terminal running the JVM. Give the application and tracer an opportunity to shut down cleanly via their normal mechanism; avoid force-killing immediately after making requests if you want to observe final data flushing.

Stop the Agent and project network from the lab directory:

```powershell
docker compose -p java-http-trace-lab down
```

Data already sent to Datadog remains subject to the organization's retention policy. Handle the lab API key according to secret management procedures when it is no longer needed.

Environment variables set in the terminal may still persist in that session. Close the lab session or clear the configuration before using the terminal to start another application, avoiding accidentally assigning the lesson's service and environment to another workload.

## 16. Self-Check

1. Where must `-javaagent` appear in the JVM launch command and why?
2. What is the role of `DD_TRACE_METHODS` in this application?
3. How does tracing a single method differ from HTTP framework instrumentation?
4. Why does the Java application not need an API key in the model that sends through the Agent?
5. How does the meaning of `127.0.0.1` change if Java is placed in a separate container?
6. When the Agent receives data but no trace appears, which layers should you check next?
7. Why can `/slow` produce a long span without needing high CPU?
8. Why does an error HTTP status code not automatically ensure a custom method span is marked as an error?
9. What evidence confirms the exact trace from your practice run?

Answer along the path from the HTTP request to the instrumented method, from the JVM to the Agent, and from the Agent to Datadog. This perspective helps extend to tracing libraries, dependent services, and distributed flows in later lessons.
