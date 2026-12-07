# Launching the JVM with dd-java-agent.jar

To observe a Spring Boot application with Datadog APM using manual agent attachment, `dd-java-agent.jar` must be loaded into the JVM at process startup. Downloading the JAR file to disk or adding a variable to `application.yml` does not cause the JVM to automatically instrument the application.

This lesson guides you through preparing the artifact, placing JVM arguments properly, configuring service identity, and verifying data flowing from the application to Datadog. The examples use the `orders-api` application, the `dev` environment, and application version `1.4.0`. Paths, endpoints, and image names are examples that must be adjusted for your deployment target.

## 1. Distinguish the Java Agent from the Datadog Agent

These two components have similar names but run in two different places:

| Component | Where it runs | Role in the standard model |
| --- | --- | --- |
| `dd-java-agent.jar` | Inside the application's JVM | Instruments supported libraries, creates spans, and sends APM data |
| Datadog Agent | Separate process on the host or in a container environment | Receives data from the tracer and forwards it to Datadog per Agent configuration |
| Spring Boot application | Same JVM that holds the Java agent | Executes business logic and generates the activity to observe |

Minimal flow:

```text
HTTP request
    ↓
Spring Boot + dd-java-agent.jar inside JVM
    ↓ connects to trace receiver
Datadog Agent
    ↓ connects to configured Datadog site
Datadog APM
```

If the JVM loads the Java agent successfully but cannot reach the Datadog Agent, the application can still serve requests while traces fail to appear. If the Datadog Agent is running but the JVM has not loaded the Java agent, seeing the host or container in Datadog still does not prove the application has APM tracing.

In this Agent-based trace shipping model, the API key and site configuration are managed on the Datadog Agent. You do not need to put an API key in the Java startup command just to send APM data to the Agent. An agentless model in another product may have separate requirements; do not mix them with the flow in this lesson.

## 2. When Is the Java Agent Loaded?

The JVM syntax is:

```text
-javaagent:<path-to-agent.jar>
```

The JVM loads the agent during startup so the agent can participate in instrumentation before the application classes to be observed are used. This is a JVM option, so it must go into the actual JVM launch command. [Oracle java command documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html).

For a Spring Boot executable JAR, the command form is:

```bash
java -javaagent:/opt/datadog/dd-java-agent.jar -jar /opt/orders/orders-api.jar
```

The key separation point to remember:

```text
java [JVM options] -jar application.jar [application arguments]
```

Therefore, this command places the option in the wrong position:

```bash
java -jar /opt/orders/orders-api.jar -javaagent:/opt/datadog/dd-java-agent.jar
```

Anything after the application JAR name is passed to the application and is no longer the place to declare `-javaagent` to the JVM. `-Ddd.service=...` and tracer configuration system properties must also be placed in the JVM options section. [Datadog Java tracer setup guide](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/java/).

This lesson uses startup-time loading. It does not cover attaching to an already running JVM and does not treat editing a config file after startup as applying the Java agent to the current process.

## 3. Check Prerequisites Before Changing the Launch Command

Before modifying deployment configuration, verify:

| What to know | Why |
| --- | --- |
| JDK/JRE actually running the application | The terminal's runtime may differ from the service's or container's runtime |
| Spring Boot and key library versions | Auto-instrumentation scope depends on compatibility |
| Selected tracer version | Avoids silent changes across deployments |
| Current launch method | IDEs, service wrappers, containers, and scripts pass JVM options in different places |
| Process user | That user must be able to read the agent JAR and traverse parent directories |
| Trace receiver address | Must be reachable from the JVM's network environment |
| Existing instrumentation mechanism | Avoids double-loading the agent when the platform already injects it |

Check the Java version with the appropriate command in the actual runtime environment:

```bash
java -version
```

Do not infer compatibility solely from the fact that the application uses Spring Boot. You must cross-check the runtime, framework, and tracer version; if HTTP clients, JDBC, messaging, or a reactive stack are present, check those libraries as well. [Java Compatibility Requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/java/).

For a native executable compiled with GraalVM or a specialized AOT pipeline, do not copy this lesson's `java -javaagent ... -jar ...` command verbatim. That execution path requires separate compatibility guidance. An executable JAR still running on a JVM is a different case from a native binary.

## 4. Prepare dd-java-agent.jar as a Deployment Artifact

Place the agent file at a stable path separate from the application JAR, for example:

```text
/opt/datadog/dd-java-agent.jar
/opt/orders/orders-api.jar
```

On Windows, it could be:

```text
C:\Observability\dd-java-agent.jar
C:\Apps\orders-api\orders-api.jar
```

In a learning environment, after preparing the target directory and appropriate write permissions, you can download the tracer via the URL published by Datadog:

```bash
curl --fail --location \
  --output /opt/datadog/dd-java-agent.jar \
  https://dtdg.co/latest-java-tracer
```

PowerShell equivalent:

```powershell
Invoke-WebRequest `
  -Uri 'https://dtdg.co/latest-java-tracer' `
  -OutFile 'C:\Observability\dd-java-agent.jar'
```

The endpoint above selects the latest release at download time. In a deployment pipeline requiring reproducibility, select a specific tracer version from official distribution channels, test it, and place the pinned artifact into an internal repository or image build. Datadog also points to the Maven repository for fetching specific versions. [Java tracer download guide](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/java/).

Record the version, artifact source, and integrity check value per your team's process. You can compute SHA-256 locally:

```bash
sha256sum /opt/datadog/dd-java-agent.jar
```

Or:

```powershell
Get-FileHash -LiteralPath 'C:\Observability\dd-java-agent.jar' -Algorithm SHA256
```

A locally computed hash only identifies the bytes currently on disk. To verify the source or match an approved build, compare against a value obtained from a trusted source in your release process; do not invent an expected hash yourself and treat it as vendor verification.

Do not re-download the artifact every time the JVM starts. Coupling network downloads to startup makes startup time and launch reliability depend on the network as well as potentially changing artifact contents.

## 5. Configure Service Identity Before Running

Three values need to be aligned:

| Environment variable | Corresponding system property | Example |
| --- | --- | --- |
| `DD_SERVICE` | `dd.service` | `orders-api` |
| `DD_ENV` | `dd.env` | `dev` |
| `DD_VERSION` | `dd.version` | `1.4.0` |

This is the foundation of Unified Service Tagging, helping filter and correlate telemetry by service, environment, and application version. [Unified Service Tagging documentation](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Choose `service` according to the application's logical identity. Do not attach a pod ID or timestamp to the service name on every startup. `version` is the application version, not the `dd-java-agent.jar` version. Record the tracer version separately in deployment metadata so instrumentation changes can be tracked.

Example configuration:

```text
Application: orders-api
Environment: dev
Application version: 1.4.0
Tracer version: version selected and tested by the team
Trace receiver: http://127.0.0.1:8126 in the same-host example
```

Set these values in the environment of the exact process. A machine running multiple applications may need different `DD_SERVICE` values; machine-wide shared variables can easily misidentify JVMs.

## 6. Run Directly on Linux Using System Properties

Assuming the APM Agent is receiving TCP on loopback on the same host, the application can be started with:

```bash
java \
  -javaagent:/opt/datadog/dd-java-agent.jar \
  -Ddd.service=orders-api \
  -Ddd.env=dev \
  -Ddd.version=1.4.0 \
  -Ddd.trace.agent.url=http://127.0.0.1:8126 \
  -jar /opt/orders/orders-api.jar \
  --server.port=8080
```

In this command:

- `-javaagent` tells the JVM to load the agent artifact.
- The `-Ddd.*` flags are tracer configuration read from JVM system properties.
- `-jar` selects the application's executable JAR.
- `--server.port=8080` is a Spring Boot argument, so it goes after the application JAR.

If a path contains spaces, quote the entire argument so the shell passes it as a single element:

```bash
java \
  '-javaagent:/opt/observability tools/dd-java-agent.jar' \
  -Ddd.service=orders-api \
  -Ddd.env=dev \
  -jar '/opt/business apps/orders-api.jar'
```

Do not quote an entire string containing multiple JVM options as a single argument. Each option must be received separately by the launcher, unless going through a configuration mechanism with clearly defined string-splitting rules.

## 7. Run Directly with PowerShell

Assuming the same Agent model on a Windows host:

```powershell
& java `
  '-javaagent:C:\Observability\dd-java-agent.jar' `
  '-Ddd.service=orders-api' `
  '-Ddd.env=dev' `
  '-Ddd.version=1.4.0' `
  '-Ddd.trace.agent.url=http://127.0.0.1:8126' `
  -jar 'C:\Apps\orders-api\orders-api.jar' `
  '--server.port=8080'
```

PowerShell's line-continuation backtick must be the last character on the line. If copying makes whitespace hard to control, use a single command line or an argument array:

```powershell
$jvmArguments = @(
  '-javaagent:C:\Observability\dd-java-agent.jar'
  '-Ddd.service=orders-api'
  '-Ddd.env=dev'
  '-Ddd.version=1.4.0'
  '-Ddd.trace.agent.url=http://127.0.0.1:8126'
  '-jar'
  'C:\Apps\orders-api\orders-api.jar'
  '--server.port=8080'
)

& java @jvmArguments
```

An array makes the boundary of each argument clear, especially when the application JAR resides in a directory with spaces. If the service uses an absolute Java path different from the terminal, replace `java` with that exact executable so the test reflects the real runtime.

## 8. Use Environment Variables While Still Passing -javaagent Properly

Identity and endpoint settings can be moved to environment variables to keep the JVM command cleaner. Bash example, applying these variables only to the executed process:

```bash
DD_SERVICE=orders-api \
DD_ENV=dev \
DD_VERSION=1.4.0 \
DD_TRACE_AGENT_URL=http://127.0.0.1:8126 \
java -javaagent:/opt/datadog/dd-java-agent.jar \
  -jar /opt/orders/orders-api.jar
```

In PowerShell:

```powershell
$env:DD_SERVICE = 'orders-api'
$env:DD_ENV = 'dev'
$env:DD_VERSION = '1.4.0'
$env:DD_TRACE_AGENT_URL = 'http://127.0.0.1:8126'

& java '-javaagent:C:\Observability\dd-java-agent.jar' `
  -jar 'C:\Apps\orders-api\orders-api.jar'
```

The `$env:` assignments in the PowerShell example apply to the current session and child processes spawned afterward. When testing multiple applications in the same terminal, reset those values so you do not carry the previous application's identity into the next one. For services, declare them in the service's own configuration rather than relying on an interactive terminal.

If the same key is set via both a system property and an environment variable, the Java tracer prioritizes the system property. `DD_TRACE_AGENT_URL` also overrides the corresponding separate host/port settings. When effective values do not match expectations, inspect all configuration sources present. [Configuring the Java SDK documentation](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

Choosing one primary configuration method for the same key reduces conflicts. For example, do not keep `-Ddd.env=prod` in a script and expect setting `DD_ENV=dev` externally to be enough.

## 9. JAVA_TOOL_OPTIONS, JAVA_OPTS, and IDEs

### JAVA_TOOL_OPTIONS

`JAVA_TOOL_OPTIONS` is a mechanism the JVM can read to append startup options, including `-javaagent`. It is useful when editing the `java` command directly is inconvenient. [Oracle Java diagnostic tools documentation](https://docs.oracle.com/en/java/javase/13/troubleshoot/diagnostic-tools.html).

Example for a single Bash invocation:

```bash
JAVA_TOOL_OPTIONS='-javaagent:/opt/datadog/dd-java-agent.jar' \
DD_SERVICE=orders-api \
DD_ENV=dev \
DD_VERSION=1.4.0 \
DD_TRACE_AGENT_URL=http://127.0.0.1:8126 \
java -jar /opt/orders/orders-api.jar
```

Pick only one place to load the Java agent. If you already use `JAVA_TOOL_OPTIONS` for this purpose, do not also add the same `-javaagent` to the direct command. Check existing variable contents before modifying so you do not overwrite options managed by the platform.

This variable can affect child JVMs that inherit the environment. If scoped too broadly, build tools or other Java applications might unintentionally load the agent too. Process or service scope is usually easier to control than machine-wide variables.

### JAVA_OPTS

`JAVA_OPTS` is typically a convention of scripts or framework launchers. Setting this variable alone does not guarantee a plain `java -jar` command will use it. You must verify whether the launcher reads and passes it into JVM options.

Therefore, "seeing `JAVA_OPTS` in the environment" is not enough to prove the agent is loaded. The evidence is the application JVM's options and the actual tracer initialization logs.

### IDEs and Build Tools

In an IDE, place `-javaagent` in the VM options field of the application's run configuration. Place `DD_SERVICE`, `DD_ENV`, `DD_VERSION`, and the endpoint in the environment section of the same configuration. Do not put `-javaagent` in Program arguments.

If running via Maven or Gradle, determine which JVM runs the application. Passing an option to the build tool's JVM does not prove a forked application JVM received the option. Use the JVM argument forwarding mechanism supported by the plugin and version in use, then inspect the application process. This lesson does not require instrumenting the build process to get service APM.

## 10. Packaging in Containers

In a container, the agent file must exist at the path inside the application container's filesystem. A file that only exists on the host or inside the Datadog Agent container does not automatically become readable by the JVM.

An illustrative Dockerfile, using a team-approved Java base image passed via a build argument:

```dockerfile
ARG JAVA_RUNTIME_IMAGE
FROM ${JAVA_RUNTIME_IMAGE}

WORKDIR /app
COPY target/orders-api.jar /app/orders-api.jar
COPY observability/dd-java-agent.jar /opt/datadog/dd-java-agent.jar

ENTRYPOINT ["java", "-javaagent:/opt/datadog/dd-java-agent.jar", "-jar", "/app/orders-api.jar"]
```

The tracer artifact in the build context must be the selected version; do not treat the filename `dd-java-agent.jar` as proof of version. Build configuration, user, and read permissions must fit the actual runtime image. Pass `DD_SERVICE`, `DD_ENV`, `DD_VERSION`, and the endpoint at deployment time so the same image can be used across appropriate environments.

With exec-form `ENTRYPOINT`, strings in the array are not automatically shell-interpolated like a script. The pattern above uses a fixed path and lets the tracer read `DD_*` variables from the environment, avoiding the expectation that `$JAVA_OPTS` will expand inside a JSON array element.

Do not place the agent JAR onto the application classpath or pack it inside `BOOT-INF/lib` as a normal runtime dependency in place of `-javaagent`. The launcher mechanism needs to read the agent artifact at its declared location.

## 11. Choose the Endpoint from the JVM's Perspective

`127.0.0.1` always refers to loopback within the running process's network environment. It does not default to pointing at the host or another container.

| Where the JVM runs | Where the Agent receives traces | Configuration direction to check |
| --- | --- | --- |
| Same host, appropriate shared network namespace | Agent on host | Loopback may fit if the receiver listens there |
| Separate application container | Agent container on a shared private network | Use a DNS/service name resolvable from the app container |
| Application container | Agent on host | Use the host-connectivity mechanism supported by the deployment platform |
| Application pod | Agent per Kubernetes topology | Use the endpoint or socket provided by the cluster's APM setup |

Example in a container network where the name `datadog-agent` is configured and reachable:

```text
DD_TRACE_AGENT_URL=http://datadog-agent:8126
```

If the Agent must receive from other containers, the Agent's receiver configuration must also permit those connections appropriately. For the Docker Agent, Datadog provides `DD_APM_NON_LOCAL_TRAFFIC` for this scenario. Keep the receiver within a controlled deployment network; there is no need to publish the APM port to the Internet for the application to send traces. [Tracing Docker Applications documentation](https://docs.datadoghq.com/containers/docker/apm/).

Opening a TCP connection successfully only confirms part of the path. Continue checking tracer logs, Agent trace receiver status, and data in Datadog; do not substitute a TCP check for end-to-end verification.

## 12. Four-Layer Post-Launch Verification

### Layer 1: The JVM Loads the Agent File

Verify the process starts without errors reading the agent JAR and shows appropriate tracer initialization info. Record the reported actual tracer version, service, environment, and trace receiver endpoint, if the tracer version logs those details.

If errors occur before Spring Boot startup, prioritize checking the JAR file, read permissions, path, JVM options, and runtime compatibility. Editing Spring's `application.yml` usually will not fix a JVM unable to open the agent JAR.

### Layer 2: The Application Still Works

Wait for the application to become ready, then call an existing test business endpoint. Suppose the application has a read-only demo endpoint that does not mutate state:

```bash
curl --fail http://127.0.0.1:8080/api/catalog/demo
```

This is an illustrative endpoint; substitute a real route in your learning environment. Do not call a nonexistent URL and just observe a 404 to conclude business-flow instrumentation is working.

### Layer 3: The Tracer Sends to the Agent

Inspect connection warning logs, endpoint info, and the Agent's APM receiver status. For connection errors, test from the JVM's own host/container. A command run on a laptop may reach the Agent while the application container lacks the same network path.

Datadog provides separate guidance for troubleshooting tracer-to-Agent connection errors. [APM Connection Errors documentation](https://docs.datadoghq.com/tracing/troubleshooting/connection_errors/).

### Layer 4: Locate the Request in Datadog APM

Select the right site, time window near the test, environment, and service. Example query:

```text
service:orders-api env:dev
```

Open a newly generated request and verify the endpoint, application version, expected child spans, and errors if a test failure case was run. If the request does not appear, check ingestion, retention, and search mode before concluding the JVM failed to load the agent.

A successful test needs the full chain of evidence: the agent loaded, the endpoint worked, the tracer sent data, and the request was identified properly in APM.

## 13. Do Not Confuse Starting Tracing with All Observability Signals

Loading the Java agent is the foundation for automatic instrumentation of supported libraries. It does not mean every business method automatically gets its own span or every asynchronous task already propagates context properly across all libraries.

After the initial launch, check each need separately:

| Need | Next step to verify |
| --- | --- |
| HTTP and dependency tracing | Compatible integrations and actual spans |
| Business custom spans | Scoped supplemental instrumentation |
| Correlating logs and traces | Logging integration, correlation field config, and log collection pipeline |
| JVM metrics | Appropriate runtime/JMX metrics collection path |
| Profiling | Compatibility, configuration, and corresponding product usage |
| Historical trace investigation | Ingestion, retention, and ability to search needed spans |

Do not turn on every feature on the first run just to "be sure there is data." Start with a single explainable request, then expand signal by signal based on operational questions. This helps pinpoint sources of volume, cost, and issues when changes occur.

## 14. Common Startup Errors

| Symptom | Causes to check | How to handle |
| --- | --- | --- |
| JVM reports unable to open JAR or agent init error | Wrong path, missing permissions, corrupted file | Check the artifact from the JVM user's perspective |
| Spring Boot runs with no sign of tracer loading | `-javaagent` placed after `-jar` or never reached app JVM | Inspect actual launch command/VM options |
| `JAVA_OPTS` set but tracer does not run | Launcher does not use this variable | Use a launcher-supported mechanism or pass directly |
| Agent loads but logs connection errors | Wrong endpoint, DNS, receiver, or network policy | Test from inside the JVM's environment |
| Container points to `localhost:8126` while Agent is in another container | Wrong network namespace assumption | Use an endpoint reachable in the actual topology |
| Service appears in the wrong environment | Old system property overrides env or session keeps stale value | Audit all configuration sources |
| Two overlapping instrumentation sets exist | Auto-injection alongside manual agent or multiple tracers | Designate one startup owner and remove the duplicate |
| Traces appear only on some instances | Inconsistent config/version/endpoint | Check each instance group and rollout timing |
| Tracer loads but a library lacks expected spans | Integration/version or execution path unsupported | Cross-check compatibility and sample request data |
| Works in IDE, fails as a service | Different Java executable, user, working directory, or env | Compare actual runtime environments |

You can enable limited tracer debug logging when diagnosing via options supported by your Java tracer version, such as `DD_TRACE_DEBUG=true`. Capture the exact failure window, then revert to normal log levels. Do not leave debug enabled long-term across all instances just to compensate for an unformulated hypothesis.

## 15. Managing Upgrades and Rollbacks

The agent JAR is a runtime component that needs version management alongside the deployment pipeline. An application build can keep the exact same source code while changing the tracer, and instrumentation or resource usage can still change.

When upgrading:

1. Record the current runtime, framework, tracer, and Agent.
2. Select a test group of instances with representative traffic.
3. Compare startup time, startup errors, CPU, memory, and application latency after an appropriate warmup period.
4. Check critical HTTP, dependency, error, and async flows.
5. Confirm service/env/version and ingest volume do not spike unexpectedly.
6. Retain the previous artifact and configuration for rollback.

If the agent prevents the JVM from starting, rollback options include restoring the previously known-good tracer or removing the agent-attachment option per operational procedure and restarting. Simply replacing the agent file on disk while the JVM is still running does not reload instrumentation.

Do not draw performance conclusions from just a few requests right after startup. JIT compilation, caches, and library initialization can all make initial results differ from steady state.

## 16. Lab Exercise

Prepare a working Spring Boot executable JAR, an APM-receiving Datadog Agent, and a selected `dd-java-agent.jar`. Use a test environment containing no sensitive data.

Perform the following:

1. Record the Java runtime, application version, and tracer version.
2. Place the agent JAR at a stable path readable by the application user.
3. Choose one way to pass options: directly, IDE/service config, or scoped `JAVA_TOOL_OPTIONS`.
4. Launch with identified `service`, `env`, `version`, and Agent endpoint.
5. Check tracer initialization output and application status.
6. Call a test business endpoint, find the request in APM, and open the trace.
7. Trigger an application-supported test error case, then inspect the status and root-cause span.
8. Explain how the Agent endpoint changes when moving the application into its own container.
9. Document how to remove duplicate attachment mechanisms and how to roll back if a tracer upgrade fails.

The exercise is complete when you can point to which JVM loaded the agent, which artifact was loaded, where service configuration came from, and what path the test request took to reach Datadog APM.