# Connecting Applications to the Trace Agent

To get traces into Datadog APM, the application must create spans and forward data to the configured tracing intake path. In the common model used in this lesson, the tracer inside the application sends to the Trace Agent component of a Datadog Agent deployment; the Agent then forwards data to Datadog.

A running Agent does not prove the tracer has initialized. An open TCP connection to the receiver port also does not prove requests are creating spans. Conversely, a tracer reporting created spans is not enough if it is sending to loopback inside the wrong container.

This lesson guides you through identifying the right address, configuring both sides, and verifying each boundary with a test operation. The examples focus on the path through the Agent, not agentless submission models or every possible OpenTelemetry export path.

## 1. Separating the Two Connection Legs

```mermaid
flowchart LR
    R[Request or task in application] --> T[Tracer creates and finishes spans]
    T -->|Appropriate tracing protocol| A[Trace Agent]
    A -->|Outbound path to Datadog| D[Datadog APM]
    D --> Q[Query traces per permissions and data policies]
```

| Path | Key Configuration to Identify |
| --- | --- |
| Application → Trace Agent | Tracer, address/port or socket, protocol, reachability |
| Agent → Datadog | Site, Agent credentials, endpoint, proxy/TLS, and network |

Normally, the tracer does not need a Datadog API key just to send to a local/internal Trace Agent in this model. The key and site belong to the Agent's outbound leg. Do not put keys into logs, trace tags, or application URLs to fix an addressing error.

### 1.1. Trace Agent is different from DogStatsD

DogStatsD typically uses a UDP 8125 receiver for metrics per corresponding configuration. The Trace Agent typically receives tracer data over TCP/HTTP on port 8126 or a supported socket mechanism.

Sending tracer data to the DogStatsD port or sending DogStatsD messages to the APM receiver does not produce the same type of data. Specific ports can be changed, so confirm on the actual deployment.

### 1.2. Internal port is not Datadog's intake port

Port 8126 in the example is the receiver between the application and the Agent. It does not mean the Agent sends traces out to the Internet on that port. Outbound endpoints to Datadog have separate routes and configurations per site/feature.

Do not open just one leg and conclude the entire pipeline is connected.

## 2. Prerequisites

You need:

- A lab application with an operation permitted to trigger and observe.
- A tracer or instrumentation method supporting the runtime/framework in use.
- A Datadog Agent with appropriate APM capabilities.
- A receiver address that the application can actually reach.
- An Agent able to send to the right Datadog organization/site.
- APM view permissions and a clear test time window.

Use an example context:

```text
service:learning-checkout-api
env:lab
version:lab-v1
```

Keep values stable to locate data. Do not generate a new service name per request or container ID.

### The application must actually be instrumented

A running HTTP app does not automatically emit spans just because the Agent has APM enabled. Depending on the language, you must load the library before the application, add startup options, or use a supported injection mechanism.

Having the tracer in a dependency manifest also does not prove it initialized at the right time. Check the live process, startup state, and an operation the tracer can observe.

## 3. Receiver Configuration at the Agent

An illustrative `datadog.yaml` snippet:

```yaml
apm_config:
  enabled: true
```

In Agent deployments supporting environment variables, the corresponding setting may be:

```text
DD_APM_ENABLED=true
```

This is not a complete Agent installation configuration. The Agent still needs site, authentication, permissions, and appropriate networking.

### 3.1. Local traffic and non-local traffic

If the application is in the same network scope as the Agent, loopback may suffice. If the tracer runs in a different container/machine, the receiver must listen within the designed scope.

A configuration snippet for receiving outside loopback:

```yaml
apm_config:
  enabled: true
  apm_non_local_traffic: true
```

Common environment-variable form in supported deployments:

```text
DD_APM_ENABLED=true
DD_APM_NON_LOCAL_TRAFFIC=true
```

Enabling non-local traffic does not automatically create routes, publish ports, or bypass firewalls. It can also widen reachability, so combine it with internal networking and policies allowing only needed sources to connect.

There is no need to expose the tracing receiver port to the Internet to complete this lesson.

### 3.2. Changes must enter the right Agent environment

Variables set in a learner's terminal do not automatically apply to an Agent running as a service or in another container. Update the Agent's configuration source and apply it using the supported deployment mechanism.

After changes, check runtime status. A YAML file in a repository does not prove the Agent loaded those values.

### 3.3. Ports or sockets may differ from examples

If your organization changed ports or uses a Unix domain socket, the tracer must receive the matching settings. Do not add a second Agent on the default port just because existing configuration was not checked.

## 4. Application-Side Tracer Configuration

Many Datadog libraries support context and Agent address settings, though scope and precedence must be confirmed per language/version.

Example for a tracer supporting an endpoint URL:

```text
DD_SERVICE=learning-checkout-api
DD_ENV=lab
DD_VERSION=lab-v1
DD_TRACE_AGENT_URL=http://127.0.0.1:8126
```

The address above is valid only when `127.0.0.1` from the application points to the intended Agent receiver. Do not use it unchanged across two containers in separate network namespaces.

### 4.1. The URL is the Agent address, not the Datadog site

`DD_TRACE_AGENT_URL` in the example points to the tracer receiver. Do not replace it with the Datadog web UI URL or guess an intake path suffix.

The Agent's site handles the downstream destination. The two settings belong to two different hops.

### 4.2. Host and port are another way to express it

Some tracers support `DD_AGENT_HOST` and a corresponding tracing port variable. If using this approach, confirm which variables the library reads, the default port, and precedence when a full URL is also set.

Avoid setting multiple conflicting declarations and guessing which wins. Choose one clear configuration source and check startup diagnostics when supported.

### 4.3. Environment variables do not replace loading the tracer

For example, with Java, one way to load the tracer is a JVM startup option:

```bash
java -javaagent:/opt/tracing/dd-java-agent.jar -jar /opt/app/application.jar
```

The path is an example and must point to the provisioned artifact of the right version. Service/env/version/Agent URL variables must be passed into the Java process environment using a tracer-supported mechanism.

Do not download an unpinned artifact on every startup and consider the environment reproducibly versioned. Managing the tracing library is a distinct part of application deployment.

Other runtimes initialize differently. Do not apply Java options to Node.js, Python, or .NET just because they send to the same Agent.

## 5. Case: Application and Agent on the Same Host

Simple model:

```text
Application on host
  → http://127.0.0.1:8126
  → Trace Agent on same host
```

Things to verify:

1. Agent has APM enabled.
2. Receiver is listening on the right port/address.
3. Tracer is loaded inside the application process.
4. Application is not running in a different network namespace than assumed.
5. No proxy or endpoint setting unintentionally alters local routing.

A machine hosting VMs, containers, or isolated environments still has multiple loopback scopes. "Same physical machine" is not enough to conclude `localhost` refers to the same destination.

### Endpoint check test if supported

When the Trace Agent provides the corresponding info endpoint and `curl` is allowed in the environment:

```bash
curl --fail --max-time 3 http://127.0.0.1:8126/info
```

The output helps verify the path to the receiver and the metadata it exposes. It does not create a trace and does not prove the application sends valid payloads or that the Agent sends to Datadog successfully.

If the endpoint is not exposed by the deployment, use appropriate status/diagnostic tools. Do not treat a missing path as proof that all tracing is broken.

## 6. Case: Docker — Address From the Application Container

Suppose the application and Agent are two containers on a network permitting communication:

```text
app container
  → Agent internal DNS name:8126
  → Agent container
```

Example application environment section:

```yaml
environment:
  DD_SERVICE: learning-checkout-api
  DD_ENV: lab
  DD_VERSION: lab-v1
  DD_TRACE_AGENT_URL: http://datadog-agent:8126
```

`datadog-agent` must be resolvable on the network the application joins. This is only the application environment snippet, not a complete Compose file.

### 6.1. Agent must accept connections from other containers

The receiver, network, and policies must align. If listening only on loopback inside the Agent container, the right DNS name is still insufficient.

Do not assume `ports` published to the host are mandatory for two containers on the same network. Distinguish internal container communication from host port publishing.

### 6.2. Application on host, Agent in container

The path differs from two containers on the same network. If using a published port, confirm the host port, bind address, and container port match the design.

Avoid treating a Docker platform-specific special hostname as a universal assumption across all OSes/environments. Determine the address reachable from where the application actually runs.

### 6.3. Agent on host, application in container

`127.0.0.1` inside the application is usually that container itself. You need a platform/network-supported way to reach the host and an appropriately configured Agent receiver.

Test from the application container or a location sharing the same network context, not just from the host terminal.

## 7. Case: Kubernetes — Choosing an Agent Access Model

Deployments can use node addresses, sockets, or supported service/injection mechanisms. Do not mix pieces of multiple models without a network map.

### 7.1. Tracer sending to Agent on the node

One approach provides the node IP to the application container via the Downward API:

```yaml
env:
  - name: DD_AGENT_HOST
    valueFrom:
      fieldRef:
        fieldPath: status.hostIP
  - name: DD_SERVICE
    value: learning-checkout-api
  - name: DD_ENV
    value: lab
  - name: DD_VERSION
    value: lab-v1
```

This example assumes the tracer supports this host setting and the tracing port is properly determined. The Agent must actually be reachable via the node IP per network/port configuration and corresponding listener scope.

`status.hostIP` does not automatically open the Agent port. Verify how the Agent is installed, network policies, and traffic paths from the Pod.

### 7.2. Using an internal service

If the design targets a Kubernetes Service, know which Workers/Agents the service selects, which port it uses, and whether that model is configured and supported.

A resolvable DNS name does not prove Agent backends are ready to receive. Do not insert a load-balanced service to replace all node-local routes without understanding the collection design.

### 7.3. Admission/injection

A deployed admission or injection mechanism can help supply configuration/instrumentation to workloads. Inspect the actual created Pod, environment variables, mounts, and startup—not just source annotations/templates.

An injected library still needs instrumented requests or tasks to emit spans. Check each hop just like the manual model.

## 8. Using Unix Domain Sockets When Appropriate

Some tracers and Agent deployments support Unix domain sockets for tracing. The application-side URL may look like:

```text
unix:///var/run/datadog/apm.socket
```

Use this only when the tracer, Agent, and environment support the mechanism. The path in the example does not exist automatically.

Confirm:

- The Agent creates the socket at the configured location.
- The application sees the right socket via filesystem/mounts.
- Application process permissions allow connecting.
- Both sides interpret the path identically within their respective environments.
- Socket configuration is placed in the canonical deployment source.

Do not pass a `unix://` URL to a library that only supports TCP and expect it to switch protocols automatically. Check the tracer's actual endpoint diagnostics.

A socket also does not guarantee final data retention in Datadog. The Agent→Datadog leg still requires verification.

## 9. Verifying From Source to Searchable Trace

```mermaid
flowchart TD
    A[Application has instrumented operation] --> B[Tracer initializes properly]
    B --> C[Receiver address is right and reachable]
    C --> D[Trace Agent receives data]
    D --> E[Agent forwards to Datadog]
    E --> F[Matching trace available to query]
```

### Step 1: trigger a finite operation

Record the timestamp, `service`/`env`/`version`, and tested endpoint or job. Generate a few synthetic requests rather than unbounded load.

Not every endpoint is observed or retained identically by the tracer. Pick an operation with supported instrumentation that is not excluded by known configuration.

### Step 2: check that the tracer is active

Read startup or diagnostic output per library capabilities: version, service, Agent endpoint, and sending errors if any. Keep verbose diagnostics limited to the needed scope and duration.

Do not print the entire environment or headers containing secrets just to diagnose one endpoint variable.

### Step 3: check network/protocol

Verify hostname resolution, port connectivity, and correct endpoint type. A TCP handshake proves only one layer; it does not confirm tracing payloads are processed.

For UDS, check socket, mount, and permissions. For containers/Kubernetes, test from the right network/filesystem context.

### Step 4: check the Trace Agent

On a typical Linux Agent:

```bash
sudo datadog-agent status
```

Inspect the APM/trace receiver section along with related sending errors provided by the deployment. Invocation differs on Windows/containers.

If the environment hosts multiple applications, rising aggregate counters are not enough to prove spans from your test run arrived. Combine service, timestamp, and specific traces when diagnostics allow.

### Step 5: search in Datadog APM

Select the right organization and environment, and search for service `learning-checkout-api`, the test time range, and the matching resource.

Open the new trace and verify version, operation, and timing. Old data in a wide window does not prove a newly configured path is healthy.

### Step 6: record limitations

Traces may be affected by sampling, retention choices, ingestion delay, and permissions. Not finding a single specific request does not prove the Agent is disconnected.

Conversely, one appearing trace only proves that case went through; it does not automatically confirm all requests or instances work.

## 10. Isolating Errors by Boundary

| Symptom | Priority Investigation Direction |
| --- | --- |
| No sign of tracer initialization | Library, startup, load order, and runtime support |
| Tracer reports connection refused | Address/port, Agent listening state, and receiver scope |
| Tracer timeout | DNS, route, network policy, proxy, or busy receiver |
| Socket missing / permission denied | Agent socket config, mount, and application permissions |
| Host metrics present but no traces | APM enablement and separate tracer path |
| Agent receives traces but UI shows none | Outbound path to Datadog, service/env, time range, sampling/retention, and permissions |
| One Pod has traces, another does not | Rollout config, node/Agent state, tracer, and per-group network path |
| Wrong service name | Effective tracer config and identity-providing layers |
| Traces from two services disconnected | Context propagation, not just Agent connectivity |
| Logs have request ID but no trace link | Log injection/parsing; request ID is not automatically trace ID |

Do not edit the Agent API key to fix a tracer pointing to the wrong loopback, and do not enable non-local traffic to fix an unloaded tracer.

## 11. Proxies, TLS, and Connectivity Policies

### 11.1. Local paths should not accidentally pass through an inappropriate proxy

An application with proxy environment variables or HTTP libraries can affect certain connections. Understand how the tracer handles proxies and exceptions per supported behavior.

Do not assume every tracer reads the same proxy variables or CA store. Check the exact component.

### 11.2. Agent outbound routes to Datadog must use the right endpoints

Metrics, logs, and tracing have distinct components/outbound paths. Allowing a web or metrics endpoint does not automatically prove traces can be sent.

Check site, configured endpoints, and corresponding output errors once the Trace Agent has received data.

### 11.3. Keep receiver exposure minimal

An internal network receiver should be protected per environment design. Do not expose it broadly just to bypass an uninvestigated network policy error.

If using supported TLS or proxy layers, validate destination identity and trust chains; do not disable verification as a default workaround.

## 12. Buffering, Flushing, and Application Lifecycle

Tracers can batch spans and send asynchronously. A newly created span may not yet be finished or flushed at the moment a user checks.

For short-lived jobs or shutdowns, follow the lifecycle mechanisms supported by the library. Choose an appropriate finite timeout rather than letting telemetry block application exit indefinitely.

Do not assume every tracer durably persists all data when the Agent loses connectivity. Buffering, retries, and dropped data depend on the library, Agent, and configuration.

Delays before a trace appears can include waiting for span completion, flushing, Agent processing, transport, and query availability. Record timestamps of observed evidence rather than promising a fixed latency.

## 13. Trace Connectivity Is Different From Distributed Context Propagation

Two applications both sending successfully to the Agent can still generate two separate traces if context is not passed across requests/messages.

```text
App A creates spans and sends to Agent: works
App B creates spans and sends to Agent: works
A calls B without linking context: distributed trace incomplete
```

Once the connectivity step passes, continue verifying propagation and parent relationships in the distributed tracing lessons. Do not rename all services to the same name just to make two traces look combined.

Log correlation is also a separate layer: trace/span context must be injected into logging and fields must be recognized properly. Logs do not have to work in order to send traces, though combining them improves investigation.

## 14. Handover-Ready Connection Record

| Item | What to Record |
| --- | --- |
| Application | Runtime, tracer version, and loading method |
| Identity | Service/env/version |
| Tracer location | Host/container/Pod and network scope |
| Agent endpoint | Actual TCP URL or socket, without secrets |
| Receiver | APM configuration and listening scope |
| Outbound path to Datadog | Agent/site and configuration owner |
| Verification | Timestamp, test operation, fresh data, and per-hop evidence |
| Limitations | Sampling, retention, unverified groups |
| Lifecycle | Flush/shutdown and change process |

After changing tracers, images, Agent, or network models, re-run the test. A previously verified connection can change across rollouts.

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Installing Agent and expecting apps to emit traces automatically | No span source | Load instrumentation for the right runtime |
| Using localhost between two containers | Sends to wrong place | Address according to application network context |
| Confusing 8125 and 8126 | Wrong signal/protocol | Distinguish DogStatsD and Trace Agent |
| Enabling non-local without a route | Connection still fails | Check receiver along with network/port/policy |
| Setting variables in a shell separate from the process | Config has no effect | Supply via the actual deployment source |
| Using Datadog site URL as Agent URL | Sends to wrong endpoint | Separate the two connection hops |
| Assuming healthy Agent metrics mean healthy APM | Misses separate tracing path | Verify trace receiver and output |
| Treating an old trace as fresh evidence | Fails to spot a broken path | Trigger operations after the change timestamp |
| Treating a missing individual trace as total failure | Ignores sampling/retention/filters | Combine per-hop evidence |

## 16. Practice Exercise: Connecting an Application

In an authorized environment:

1. Diagram tracer → Trace Agent → Datadog along with each process location.
2. Confirm the tracer supports the runtime and actual loading method.
3. Enable/verify the APM receiver for the chosen scope.
4. Choose supported TCP or UDS and provide the right configuration to the application process.
5. Set stable `service`/`env`/`version`.
6. Check connectivity from the application context and Agent status.
7. Generate a finite set of synthetic requests/jobs.
8. Find the fresh trace in Datadog and cross-check operation/timing.
9. Name one failure per hop and the evidence that distinguishes it.
10. Record sampling/retention limits along with unverified instances.

This lesson is complete when you can prove spans are created in the application, delivered to the right Trace Agent, and appear with proper context in Datadog. Separating the two connection legs and verifying by boundary helps troubleshoot addressing, instrumentation, or transport systematically before moving on to correlation and distributed tracing.
