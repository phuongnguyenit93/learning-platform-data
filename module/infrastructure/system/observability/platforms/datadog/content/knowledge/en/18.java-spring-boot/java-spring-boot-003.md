# Configuring DD_SERVICE, DD_ENV, DD_VERSION, and Agent Address

A Java application may generate traces yet appear under an unwanted service name or send them to an Agent that does not exist in its network namespace. When that happens, data is hard to correlate with logs and metrics, or fails to arrive altogether.

The four configuration groups to clarify are service identity, environment, artifact version, and receiver address. **`DD_SERVICE`, `DD_ENV`, and `DD_VERSION` are supplied to the exact application JVM**, while the Agent address must reflect the topology the JVM actually uses.

This lesson uses the Datadog Java tracer loaded via a Java agent. Other SDKs or OpenTelemetry paths have their own configuration; do not assume they read the variables in this lesson the same way.

## 1. Learning Objectives

After this lesson, you can:

- Choose a stable service name along with a clear environment and version.
- Pass configuration via environment variables or Java system properties.
- Identify overridden values and variables that exist only in another shell.
- Distinguish the Java→Trace Agent hop from the Agent→Datadog hop.
- Choose host, port, or Unix domain socket based on the deployment model.
- Apply configuration on the actual container or pod, not only on the Agent.
- Verify traces carry the right identity along the end-to-end shipping path.

Prepare a built Java/Spring Boot lab application, compatible JDK and Java tracer, and an Agent permitted to receive APM. No business logic changes are needed to learn configuration.

## 2. Two Different Configuration Planes

```mermaid
flowchart LR
    J[Application JVM with Java tracer] -->|Agent address: appropriate TCP or socket| A[Trace Agent]
    A -->|Site, API key, and forwarding target| D[Datadog organization]
    I[Application service / env / version] --> J
    C[Agent configuration] --> A
```

| Component | Relevant configuration within lesson scope |
| --- | --- |
| Application JVM | `DD_SERVICE`, `DD_ENV`, `DD_VERSION`, tracing address to the Agent |
| Agent | APM receiver, listen scope, site, API key, and forwarding path |
| Datadog | Product permissions, ingestion, retention, query, and viewer scope |

Setting `DD_SITE` properly on the Agent does not fix Java sending to `localhost` inside a different container. Setting `DD_SERVICE` on the Agent also does not automatically pass that value into every JVM running on the node.

In the Agent-based model, the application does not need to carry an organization API key just to send tracing locally to the Agent. Keys are managed on the component that actually forwards data to Datadog by design.

## 3. DD_SERVICE: Logical Identity of the Application

Example:

```text
DD_SERVICE=checkout-api
```

The name should remain stable across replicas, pods, and versions of the same service. It helps operators locate the service, inspect errors/latency, and correlate signals with matching context.

| Choice | Assessment per illustrative design |
| --- | --- |
| `checkout-api` | Clear and stable service identity |
| `checkout-api-pod-7c9d` | Changes per running instance, fragments the service |
| `checkout-api-2.4.0` | Mixes identity with version |
| `checkout-request-123` | Mixes service with individual requests |

Different conventions may exist in your organization, provided queries and downstream dependencies are understood. Do not rename a service just to match an example in this lesson if a naming contract is already in use.

### Service Is Not Route

An API can have multiple resources such as `GET /products` and `POST /orders`. You do not need to change `service` per endpoint. Resource and operation differentiate work within the service.

### Application Service Differs from All Dependency Spans

Some integrations have their own naming or mapping rules for dependencies. When setting `service` on the JVM, inspect server spans and related spans per tracer behavior rather than assuming every node in a trace becomes the same service.

If service mapping is needed, that is a separate configuration to design alongside dependency identity. Do not use mapping to mask unisolated multi-naming errors.

## 4. DD_ENV: Environment of Application Data

Example:

```text
DD_ENV=staging
```

Choose a standardized value set, such as `lab`, `staging`, `production` by convention. `prod` and `production` are two different strings; they are not automatically merged just because they mean the same thing to humans.

One service can keep the same name across multiple environments:

```text
service:checkout-api env:staging
service:checkout-api env:production
```

When investigating, always keep the right environment scoped. Test errors in staging can skew production assessments if queries omit `env`.

### Env Does Not Select the Organization

`DD_ENV=production` does not route data to a production organization or site. The destination depends on the Agent, its credentials, and the shipping path configuration.

Nor should `env` be used as an enforcement claim for access control. Data access permissions must be governed by appropriate product mechanisms.

## 5. DD_VERSION: Running Artifact Version

Example:

```text
DD_VERSION=2.4.0
```

Version should trace back to an artifact, commit, or release per organizational convention. It should not change per request or use the current timestamp on each call.

Formats that may be chosen per internal contract:

```text
2.4.0
git-a1b2c3d
release-2026-11-29-01
```

No single format is mandatory for every project. What matters is that the value is stable, supplied from the deployment source, and clearly meaningful.

### Version Belongs to Each Specific Service

If checkout version 2.4.0 calls payment version 7.1.0, the two services have their own versions. Tracing context connects the request relationship; it does not require copying checkout's version onto payment.

### Version Differs from Replica or Rollout Instance

Multiple pods can run the same artifact. If you need to track a specific rollout batch, use appropriate metadata and do not confuse it with code identity.

An image tag overwritten with different contents may not sufficiently identify the artifact. Keep the digest or build record as needed for reproducibility, then pass the corresponding version into application telemetry.

## 6. The Trio Connects Signals but Does Not Create Every Link Automatically

`env`, `service`, and `version` form the basis of unified service tagging in Datadog. When applied consistently, they enable rollout comparisons and switching across data sources within the same scope.

However:

- The tracer must receive configuration on the JVM.
- Logs must have matching metadata or pipelines.
- Metrics need tags via supported source mechanisms and enrichment.
- Container or pod labels must be supplied in the right places.

Setting the three variables in one JVM does not automatically configure every log source or custom metric on the host.

To jump from a log to the trace of the exact request, you also need compatible context/IDs and the trace data actually retained. Matching `service`/`env` only narrows the set; it does not uniquely identify one execution.

## 7. Configuring with Environment Variables in PowerShell

In the directory containing the lab application and selected Java tracer:

```powershell
$env:DD_SERVICE = 'checkout-api'
$env:DD_ENV = 'lab'
$env:DD_VERSION = '2.4.0-lab'
$env:DD_AGENT_HOST = '127.0.0.1'
$env:DD_TRACE_AGENT_PORT = '8126'

java '-javaagent:./dd-java-agent.jar' -jar './app.jar'
```

`app.jar` and `dd-java-agent.jar` are sample artifact names; use your actual lab paths. The config assumes the Trace Agent can actually receive on loopback TCP 8126 from this JVM.

### Variable Scope

These values belong to the current shell session and child processes spawned with its environment. They do not automatically change the environment of:

```text
A JVM started earlier.
A Windows service started via the service manager.
A run configuration in an IDE that did not inherit that environment.
A container created separately.
A pod on a cluster.
```

Setting variables and then sending an HTTP call to an already running service does not test the new configuration. You must restart or update the exact workload via the deployment mechanism.

### Avoid Unintended Broad Scope

If `DD_SERVICE` is set machine-wide, multiple Java applications launched later may unintentionally receive the same name. Prefer process, service, or workload scope by design.

When finished with the lab, close the session or clean up test variables per your environment management practices before launching another application.

## 8. Configuring with Java System Properties

A corresponding form for the Java tracer:

```text
java -Ddd.service=checkout-api -Ddd.env=lab -Ddd.version=2.4.0-lab -Ddd.agent.host=127.0.0.1 -Ddd.trace.agent.port=8126 -javaagent:/opt/observability/dd-java-agent.jar -jar /app/app.jar
```

This is an illustrative command line. Adjust paths for your actual OS and environment; quote entire options when the shell must protect spaces.

JVM options must appear before `-jar` and the artifact. Arguments placed after the JAR name may be passed to the application instead of becoming JVM system properties.

### Configuration Precedence Must Be Understood

For supported Java tracer settings, Java system properties can take precedence over corresponding environment variables. Thus, if the environment sets `DD_SERVICE=checkout-api` while the JVM command has `-Ddd.service=legacy-api`, check the effective value rather than only env.

There may also be other configuration sources or remote management capabilities for supported options. Order and updatability must follow the specific tracer version and option.

A simple operational rule is to manage each value from one clear source and avoid conflicting duplicates.

## 9. Spring application.yml Does Not Replace JVM Startup Tracer Config

An application may contain:

```yaml
spring:
  application:
    name: checkout-api
```

This Spring property serves a purpose inside the application. Do not assume every tracer version uses it as `DD_SERVICE` or that any `dd.*` key placed in `application.yml` automatically becomes a Java system property.

The Java agent loads during the JVM lifecycle; Spring reads application configuration during the framework lifecycle. The two mechanisms can interact via supported capabilities, but they are not a single namespace.

For clear results, supply `service`/`env`/`version` through a supported Java tracer mechanism and verify the final value. If relying on an automatic fallback, document the verified conditions and versions explicitly.

### Spring Profiles Differ from DD_ENV

`spring.profiles.active=staging` selects Spring configuration. It does not prove tracing has `env:staging`.

If you want the two values synchronized, emit them from the same deployment source by convention and verify each separately. Do not treat a profile name as a Datadog routing mechanism.

## 10. JAVA_TOOL_OPTIONS Needs Intentional Scope

An environment may use `JAVA_TOOL_OPTIONS` to append JVM options via the standard Java mechanism. This may be used by a deployment platform or tool to inject an agent into processes automatically.

Verify:

- Which JVMs inherit that variable?
- Is a Java agent already added there?
- Does the application command also add the same agent again?
- Do legacy system properties override the desired trio?
- Does startup output expose unnecessary values?

Do not overwrite all of `JAVA_TOOL_OPTIONS` in a shared environment just to add a lab tracer. It may contain other required options.

If the platform already injects the tracer, verify the effective configuration before adding anything manually to avoid duplicate instrumentation.

## 11. Agent Address via TCP

A commonly used configuration pair in the Java tracer:

```text
DD_AGENT_HOST=127.0.0.1
DD_TRACE_AGENT_PORT=8126
```

This is the address as seen from the JVM. Port 8126 is the common APM intake port, not a guarantee every Agent listens there.

### Do Not Confuse Inputs

| Address or value | Role |
| --- | --- |
| APM receiver host/port | JVM sends tracing data to the Agent |
| DogStatsD port, typically UDP 8125 in corresponding deployments | Custom metrics input over a different protocol |
| Agent's `DD_SITE` | Selects the Datadog site for the forwarding path per config |
| Datadog UI URL | Opened by users in a web browser |

Do not put the UI URL into `DD_AGENT_HOST`. Do not send tracing to the DogStatsD port just because it belongs to the same Agent.

`DD_AGENT_HOST` may also be used by other clients or features per their configuration. In this lesson, explicitly verify the tracing intake with its matching port or URL.

## 12. Use DD_TRACE_AGENT_URL When an Explicit Target URL Is Needed

The Java tracer supports configuring the Agent URL for supported paths, for example TCP:

```text
DD_TRACE_AGENT_URL=http://127.0.0.1:8126
```

The target URL can take precedence over the corresponding host/port pair per Java tracer configuration. If a stale URL remains present, changing `DD_AGENT_HOST` may not change where the JVM actually sends data.

Before editing, check the URL system property, URL env var, and effective sources. Do not leave conflicting options around and rely on readers remembering precedence order.

### A Custom URL Does Not Mean Direct to Datadog API

In this model, the URL points to a Trace Agent or supported receiver—not arbitrarily swapping in the cloud intake API and placing an API key inside the JVM.

If a different architecture is needed, follow that architecture's contract. Do not switch collection models with a hostname change that ignores protocol, authentication, and processing capabilities.

### TLS or Proxy by Design

A path through a proxy or TLS-enabled receiver requires compatible supported configuration. Do not bypass target verification just to make a connection error disappear.

Do not embed credentials in the URL if the mechanism does not require or properly manage them; URLs can appear in logs and configuration output.

## 13. Unix Domain Socket Is a Platform-Dependent Option

On supported environments and versions, an example socket URL:

```text
DD_TRACE_AGENT_URL=unix:///var/run/datadog/apm.socket
```

All of the following are required:

- The Agent is configured to create and listen on that socket.
- The JVM sees the exact socket via filesystem or mount.
- Appropriate permissions exist.
- The runtime and tracer support that mechanism.
- Socket lifecycle across containers/pods is managed properly.

Do not simply create an empty file with that name and treat it as a working socket. Do not pass a path that exists only inside the Agent container to another JVM unless it is shared.

### A Socket Does Not Replace Other Requirements

It replaces the local connection path in an appropriate model, but it does not fix an Agent API key, site, retention, or missing instrumentation.

If the Agent restarts and recreates the socket, verify the application can still reconnect via the supported mechanism. Do not use a single file-existence check as proof traces are being delivered.

## 14. Host, Container, and Pod: Localhost Means Different Things

| Topology | Address to evaluate | Required conditions |
| --- | --- | --- |
| Java and Agent in the same host network namespace | Loopback and receiver port | Agent is listening and JVM can reach it |
| Java on host, Agent in container | Published port on host per config | Correct protocol and publish scope |
| Java and Agent in two containers on same network | Agent service name and port on that network | Matching DNS, listener, and network policy |
| Java in same pod as Agent sidecar | Loopback may fit due to shared network namespace | Sidecar receiver enabled properly |
| Node-level Agent | Node receiver mechanism, socket, or deployment-supported path | Pod finds the right Agent and network policy allows it |

`localhost` inside a separate container typically points to that container's own network namespace, not automatically to another Agent container.

The name `agent` in Compose is only meaningful when that network has a matching service. Do not use it as a universal hostname across every cluster.

### Do Not Widen Listeners by Guessing Fixes

If the Agent needs to receive from other workloads, configure the listen scope and network according to the architecture. An option such as accepting non-local APM traffic should be evaluated on the Agent itself.

Do not publish the receiver publicly just to test an address. Keep connectivity scoped as needed and authenticate relevant layers by design.

## 15. Application Container Configuration Example

Illustrative Compose fragment, assuming the image already contains the app and Java tracer at the stated paths:

```yaml
services:
  app:
    image: '<approved-built-app-image>'
    command:
      - java
      - -javaagent:/opt/observability/dd-java-agent.jar
      - -jar
      - /app/app.jar
    environment:
      DD_SERVICE: checkout-api
      DD_ENV: lab
      DD_VERSION: "2.4.0-lab"
      DD_AGENT_HOST: agent
      DD_TRACE_AGENT_PORT: "8126"
```

This is not a complete Compose file. The Agent service must exist on the matching network, the APM receiver must accept connections, and the forwarding path must be configured.

Do not pass a Datadog API key to the app in this Agent-based model. Secrets belonging to the Agent are provisioned separately per deployment mechanism.

### Updating Env Requires the Workload to Pick It Up

Editing a Compose file does not automatically alter a running container's environment. You must update or recreate the workload per your workflow, then verify the new configuration.

Restarting an old container may still keep the environment attached when the container was created. Do not just look at the edited file to mark the change complete.

## 16. Kubernetes Example from Labels to JVM

Illustrative pod template fragment showing how to unify the trio:

```yaml
spec:
  template:
    metadata:
      labels:
        tags.datadoghq.com/service: checkout-api
        tags.datadoghq.com/env: staging
        tags.datadoghq.com/version: "2.4.0"
    spec:
      containers:
        - name: app
          env:
            - name: DD_SERVICE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/service']
            - name: DD_ENV
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/env']
            - name: DD_VERSION
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/version']
```

The fragment omits the image, tracer loading method, and Agent address. Those parts must follow the chosen node/sidecar/socket model.

Placing labels on the pod template ensures new pods receive the metadata. Placing labels only on the outer Deployment metadata does not automatically apply those same labels to pods.

### Auto-Injection Mechanisms May Already Handle Part of This

If using an admission controller or deployment tool to inject the tracer and variables into workloads, inspect the actual pod after mutation. Do not add the same values manually if doing so causes unintended conflicts.

An address derived from node IP is only useful when the Agent actually has a receiver reachable in that topology. An IP field does not automatically open a port or grant network permissions.

Process environment variables do not update automatically just because a label or Secret changes. Verify how the workload rolls out and picks up configuration.

## 17. Inspect Configuration Without Exposing Secrets

In a lab shell, inspect only the needed fields:

```powershell
[pscustomobject]@{
    Service = $env:DD_SERVICE
    Environment = $env:DD_ENV
    Version = $env:DD_VERSION
    AgentHost = $env:DD_AGENT_HOST
    TraceAgentPort = $env:DD_TRACE_AGENT_PORT
    TraceAgentUrlProvided = -not [string]::IsNullOrWhiteSpace($env:DD_TRACE_AGENT_URL)
}
```

This output only shows this shell's environment, not the effective configuration of another JVM. System properties or other sources may still take precedence.

Inspect tracer initialization info, permitted command/run configuration, and workload state to cross-check. Do not dump all env vars or JVM properties if they might contain application credentials.

### The Trio Should Not Carry Secrets

Service, env, and version are metadata widely used for searching and sharing. Do not put tokens, user emails, or personal data in them.

The Agent address should also be shared only within an appropriate scope; if an endpoint string contains sensitive data, redact it before including it in a report.

## 18. Validate with Fresh Requests

A workflow:

1. Record the artifact, version, and process under test.
2. Confirm the tracer loaded with the effective configuration set.
3. Confirm the Agent receiver matches the topology.
4. Generate a few lab requests with clear timestamps.
5. Check for related connection or export errors.
6. Verify the Agent receives and forwards APM data.
7. Search traces in the right organization, site, and time range.
8. Inspect `service`, `env`, `version` on the application span to confirm.
9. Check `resource` and `operation` so you do not mistakenly pick a dependency span.

An illustrative scope query:

```text
service:checkout-api env:lab version:2.4.0-lab
```

Use the corresponding filters supported by the search tool. If nothing appears, narrow suspected mismatched filters step by step and inspect the actual values on the span.

Do not raise sampling across all of production just to test a lab configuration. Define a collection policy suited to the test scope along with any limits that may affect request visibility.

### HTTP Success Is Not Telemetry Success

A request can return 200 when the tracer is not loaded or cannot reach the Agent. Verify the final telemetry data, not only HTTP behavior.

Conversely, if the Agent already received data but indexed search lacks it, check live/ingestion/retention and permissions before changing a hostname that is already correct.

## 19. Common Configuration Mistakes

| Symptom | Check direction |
| --- | --- |
| Service still shows old name | System properties, actual JVM env, injection config, or process has not picked up changes |
| Env is right on Agent but wrong on Java | Two processes receive separate configurations |
| Version unchanged after rollout | Build/deploy source, actual pod, and values still being overridden |
| Changed host yet JVM still sends to old target | Separate Agent URL or system property taking precedence |
| Java container sends to loopback while Agent is in another container | Network namespace, service name, and reachable receiver |
| Socket path exists yet fails to send | Socket type, mount, permissions, Agent config, and runtime support |
| APM fails when pointing to port 8125 | Confusing DogStatsD intake with tracing intake |
| Tracer present but no traces | Instrumentation, real requests, sampling, export, and query |
| Trace tree has mixed services/versions | Overly broad config scope or misassigned source identity |
| Spring profile is right but APM env is wrong | Two mechanisms not synchronized by design |

Do not rotate an API key to fix a wrong `localhost` inside a container. Do not rename a service to make an endpoint reachable.

## 20. Changes to the Trio Require Checking Downstream Assets

Changing `service` can split old and new data into two identities. Changing `env` can stop production dashboards from receiving new data. A wrong `version` leaves rollout comparisons without a baseline.

Audit:

- Queries and saved views.
- Dashboards and monitors.
- Logs/metrics sharing the same context.
- Deployment records.
- Service mappings or name-based sampling rules.
- Investigation docs relying on the old names.

Record change timestamps and rollout scope. Historical data does not automatically re-tag itself to the new configuration.

If you increase the number of service names or put dynamic IDs into `version`, evaluate data catalogs and generated metrics. Do not estimate exact cost from a single tag, yet do not treat metadata as zero-impact just because it sits on traces.

## 21. JVM Configuration Contract Template

```text
Application / environment / owner:
JDK, Java tracer, and artifact:
Tracer loading method:

Canonical service:
Canonical env:
Version and build/deploy source:
Configuration source: env / system properties / other mechanism
Places where overrides can occur:
How the process picks up updates:

JVM → Agent topology:
Effective host/port or URL/socket:
Agent receiver and listen scope:
Required network or filesystem permissions:
Agent → site/organization, recorded via non-secret reference:

Lab requests and UTC window:
Confirmed trace and trio values:
Remaining errors or limitations:
Dependent downstream assets:
Change milestone and owner:
```

The template must not contain API keys or passwords. It helps others locate the exact process and data path instead of guessing from a single config file.

## 22. Critical-Thinking Exercise

An app container has `DD_SERVICE=checkout-api`, yet the JVM command has `-Ddd.service=legacy-api`. The Agent is in another container on the same network. The application uses `DD_AGENT_HOST=127.0.0.1` while `DD_TRACE_AGENT_URL` still points to an old address. The operator edits `spring.application.name` and restarts the old container, then concludes Datadog does not accept the new service.

Answer the following:

1. Which configuration sources can determine the final service?
2. Why is editing the Spring property insufficient to verify tracer configuration?
3. How can the stale Agent URL affect the host/port pair?
4. Does loopback inside the app container point to the right Agent?
5. How must the deployment source be changed and configuration applied to the workload?
6. Why does setting `DD_ENV` on the Agent not automatically configure the JVM's env?
7. Which scopes and fields will you check on a new trace?
8. Which dashboards, sampling rules, or logs might still depend on the old name?

A satisfactory answer distinguishes processes, configuration precedence, and topology rather than merely editing names that look similar.

## 23. Self-Check

1. Which three identification questions do `DD_SERVICE`, `DD_ENV`, and `DD_VERSION` answer?
2. Why should pod IDs or request IDs not be put into the service name?
3. Does the caller's version get assigned to every downstream service in a trace?
4. How do `env`, Spring profile, and `site` differ in purpose?
5. How can system properties and environment variables create conflicts?
6. At what scope should `JAVA_TOOL_OPTIONS` be managed to avoid duplicate loading or changing other JVMs unintentionally?
7. How does `DD_TRACE_AGENT_URL` differ from host/port in target selection and precedence checks?
8. When is loopback, service name, or Unix socket the right choice?
9. What evidence confirms both the right identity and that traces traveled all the way to Datadog?

Answer using a concrete JVM, effective configuration, and fresh trace. The identity trio and Agent address only have value when the exact process receives them and actual data reflects the deployment environment.