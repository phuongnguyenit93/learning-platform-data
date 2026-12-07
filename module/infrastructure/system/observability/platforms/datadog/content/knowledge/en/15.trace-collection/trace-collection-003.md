# Installing Datadog SDKs by Language and Runtime

To collect traces, the Datadog SDK must be placed into the right application process and appropriate instrumentation must be enabled. Simply installing the Datadog Agent on a host or adding a package to dependencies is not enough to prove the application is generating spans.

This guide walks through choosing an installation method by language, runtime, operating system, and deployment model. The main examples use the flow **Application with SDK → Datadog Agent → Datadog APM**. The commands below are lab instructions and have not been executed inside this article.

The goal upon completion is to verify four things: the SDK is the right version, it is loaded at the right time, it can send to the Agent, and it produces meaningful traces when the application processes work.

## 1. Distinguishing Agent, SDK, and Instrumentation

| Component | Role in the Learning Flow |
|---|---|
| Datadog Agent | Receives telemetry from applications and forwards it to Datadog per configuration |
| Datadog SDK in application | Creates and manages spans, trace context, and sending configuration |
| Instrumentation | Attaches span creation to frameworks, libraries, or application code |
| Datadog APM | Displays and supports analyzing received data |

Automatic instrumentation can generate spans for supported libraries when the SDK is properly loaded. Custom logic requiring extra visibility can use custom instrumentation. [Application Instrumentation documentation](https://docs.datadoghq.com/tracing/trace_collection/)

Example:

```mermaid
flowchart LR
    R["Test HTTP request"] --> A["Application and SDK"]
    A --> G["Agent receives traces"]
    G --> D["Datadog APM"]
```

An application can run normally even if the SDK failed to load properly or cannot send traces. Therefore, verifying application functionality and verifying telemetry are two separate steps.

### "SDK installed" is not the same as "SDK active"

Possible situations include:

- The package exists in the build environment but is missing from the runtime image.
- The SDK is in a different virtual environment than the Python interpreter being executed.
- The JAR exists on disk, but the JVM did not load it with `-javaagent`.
- Node.js loaded the framework before initializing the tracer.
- The PHP extension is loaded only in CLI, not in PHP-FPM.
- .NET does not have the profiler enabled for the actual serving process.
- The Go binary was not built with the chosen instrumentation.

Each language needs a corresponding way to prove SDK loading; there is no single universal command for all runtimes.

## 2. Document the Supported Combination

Before installing, create a short profile:

```text
Language and actual runtime version
Web or worker framework
HTTP, database, cache, and messaging libraries
Operating system and CPU architecture
If Linux: glibc or musl, when native components are involved
Packaging: VM, container, Kubernetes, serverless
Actual startup command
Existing instrumentation mechanisms
Agent version and APM connection path
```

Example:

```text
Runtime: Python of the runtime image
Framework: Flask
Run environment: Linux container
Entrypoint: python app.py
Current instrumentation: none
Trace transport: Agent via internal hostname
Lab goal: observe an HTTP request to /work
```

Use the compatibility page for the exact language to cross-check supported runtimes, frameworks, and SDK branches. Do not check only the language name. [Compatibility Requirements documentation](https://docs.datadoghq.com/tracing/trace_collection/compatibility/)

### Distinguishing three version types

| Version | Question |
|---|---|
| Runtime | Does the SDK support the Python, Node, JVM, or .NET version being run? |
| SDK | Is this branch still supported and does it include the needed integrations? |
| Framework or library | Does instrumentation support the library version in use? |

A tracing library working on a runtime does not mean every database driver in the application has auto instrumentation.

When a framework is not automatically supported, do not assume the SDK is completely useless. A different integration or custom spans may be needed, and that design must be explicitly decided.

## 3. Choosing How to Inject the SDK into the Application

Two common approaches:

| Approach | Characteristics |
|---|---|
| Single Step Instrumentation | Installs and manages the SDK through Datadog-supported instrumentation mechanisms for the environment |
| Self-managed SDK | Application or build process manages the package, JAR, extension, profiler, or build tool |

Datadog provides Single Step Instrumentation as well as the self-managed SDK approach. Choose based on supported environments and version-control needs. [Application Instrumentation documentation](https://docs.datadoghq.com/tracing/trace_collection/)

This lesson uses the self-managed approach to make each step explicit; it does not require migrating every environment to that method.

### Avoid loading two mechanisms without checking

Before adding a package or javaagent, verify whether the application is already having an SDK injected via deployment, admission controller, SSI, or another APM.

A plan should record:

```text
Who is responsible for loading the SDK?
Where does the version come from?
Is it loaded at build time or at start time?
Where does environment configuration come from?
How do we know the process is using the right version?
```

Do not treat reinstalling as the default fix when instrumentation already exists but traces are missing. The issue may lie in load order, integrations, or connectivity.

## 4. Preparing the Agent Path and Service Identity

In this lesson's Agent flow, the application needs access to the Agent's APM endpoint. The documentation describes an HTTP listener commonly using port 8126 and supports configuring URLs or sockets suited to each environment. [Add the Datadog SDK documentation](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/)

General configuration in terms of intent:

```text
DD_ENV=lab
DD_SERVICE=checkout-api
DD_VERSION=lab-v1
DD_TRACE_AGENT_URL=http://datadog-agent:8126
```

`datadog-agent` is only a sample hostname. If the application and Agent share a host, run in different containers, or use a Unix domain socket, replace it with an address reachable from the application process itself per the corresponding SDK guide.

In containers, `localhost` usually points to the running container, not automatically the Agent container. Test connectivity from the application environment, not just from a personal machine.

### Keep env, service, and version consistent

Unified Service Tagging uses `env`, `service`, and `version` to link views across traces, metrics, and logs. [Unified Service Tagging documentation](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

Example:

| Field | Lab Value | Meaning |
|---|---|---|
| env | lab | Test environment |
| service | checkout-api | Stable service identity |
| version | lab-v1 | Running deployment release |

Do not put request IDs into service names or versions. Values that change per request make searching and comparing services harder.

In the SDK-to-Agent flow, authentication credentials and the site for the Agent to send to Datadog are configured on the Agent per deployment. Do not add an API key to the application just to try fixing a wrong Agent URL. Direct-submission or serverless modes have separate instructions outside this example flow.

## 5. Installation Map by Ecosystem

| Ecosystem | Typical Artifact or Mechanism | Points to Check |
|---|---|---|
| Python | `ddtrace` package, startup wrapper | Right interpreter, environment, and entrypoint |
| Node.js | `dd-trace` package, preload or early init | CommonJS, ESM, and bundler |
| Java/JVM | `dd-java-agent.jar` | JVM loads javaagent before application |
| .NET | Tracer bundle with CLR profiler | OS, architecture, process hosting model |
| Go | Compile-time instrumentation or SDK integrations | Binary built properly |
| Ruby | `datadog` gem and framework integration | Gem config and `require` timing |
| PHP | Tracing extension | Right PHP binary, SAPI, and ini files |
| Other ecosystems | Follow corresponding SDK and compatibility pages | Do not apply commands from another language |

This table guides branch selection. The following sections provide examples and official links for each branch without requiring installing all SDKs into the same application.

## 6. Python: Install in the Right Environment and Update Entrypoint

Datadog instructs installing the `ddtrace` package and using `ddtrace-run` before the application startup command. [Tracing Python Applications documentation](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/python/)

In a selected lab virtual environment:

```bash
python -m pip install ddtrace flask
```

Using the same `python` executable to install and run reduces environment mismatches. When moving to a real project, pick a verified version and pin it in dependencies or lockfiles using the project's tooling rather than letting every build pull an arbitrary latest release.

A minimal Flask application:

```python
from time import sleep
from flask import Flask, jsonify

app = Flask(__name__)

@app.get("/work")
def work():
    sleep(0.05)
    return jsonify(result="ok", scenario="trace-sdk-lab")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
```

Assuming the file is `app.py` and environment variables are provided to the process:

```bash
ddtrace-run python app.py
```

Send a lab request:

```bash
curl http://localhost:8080/work
```

This is a test server for verifying tracing, not a production Flask deployment configuration.

### When using Gunicorn or a process manager

Update the actual start command. If deployment runs Gunicorn while you only wrap a `python app.py` command in another terminal, the production process is still not instrumented by that test.

Also check:

```text
Entrypoint in image
Command overridden by deployment
Wrapper scripts
Activated virtual environment
Process manager and child workers
```

You can use:

```bash
ddtrace-run --info
```

This command helps inspect configuration details, but does not reflect every runtime code change and does not replace running a request and checking the trace. [Tracing Python Applications documentation](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/python/)

Cross-check the Python SDK branch, runtime, and Agent before a major upgrade; branches differ in support levels and Agent requirements. [Python Compatibility Requirements documentation](https://docs.datadoghq.com/tracing/trace_collection/compatibility/python/)

## 7. Node.js: Load the Tracer Before Instrumented Modules

Install the package in a lab Node project:

```bash
npm install dd-trace
```

For CommonJS, you can preload:

```bash
node --require dd-trace/init app.cjs
```

The SDK must be initialized before modules requiring auto instrumentation; installing the dependency but loading it too late can produce missing or fragmented traces. [Tracing Node.js Applications documentation](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/nodejs/)

CommonJS lab application:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  if (req.url !== "/work") {
    res.writeHead(404);
    res.end("not found");
    return;
  }

  setTimeout(() => {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ result: "ok", scenario: "trace-sdk-lab" }));
  }, 50);
});

server.listen(8080);
```

Preloading ensures the tracer loads before this application code.

### ESM requires the appropriate loader mechanism

Do not copy CommonJS initialization verbatim into every ESM application. Per documentation, compatible Node runtimes use combined loading such as:

```bash
node --import dd-trace/initialize.mjs app.mjs
```

This example requires the runtime to satisfy the loader requirements described in the documentation, including Node version requirements for `--import`. For other runtimes or frameworks, choose the appropriate documentation branch. [Node.js SDK ESM documentation](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/nodejs/#esm-applications-only-import-the-loader)

### Bundlers are part of the tracing environment

A TypeScript application or framework using a build bundler may not preserve the same module loading behavior as running source directly.

When verifying:

- Does the bundle keep the SDK in the right place?
- Does the framework require specific flags or initialization hooks?
- Are native dependencies packaged properly?
- Are you testing the actual built artifact rather than just source on a dev machine?

Do not conclude "the SDK works" from a request run via a command different from the deployed artifact's entrypoint.

## 8. Java: Pass javaagent to the JVM, Not Just Application Dependencies

Download the `dd-java-agent.jar` artifact from official sources and manage its version appropriately. The documentation provides direct download links and repositories for specific versions. [Tracing Java Applications documentation](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/java/)

Assuming the artifact is placed at `/opt/datadog/dd-java-agent.jar` and the application is built as `checkout.jar`:

```bash
java -javaagent:/opt/datadog/dd-java-agent.jar -jar checkout.jar
```

`-javaagent` is a JVM option and must appear before `-jar`. Do not add the tracer JAR to the classpath like a regular application library. [Tracing Java Applications documentation](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/java/)

Incorrect argument position example:

```text
java -jar checkout.jar -javaagent:/opt/datadog/dd-java-agent.jar
```

In this form, anything after the JAR may be treated as an application argument rather than JVM configuration as intended.

### Verify the right JVM serving the application

With Tomcat, JBoss, or a custom launcher, JVM options must be placed in the corresponding start mechanism. Having a variable set in a terminal does not ensure the service receives it.

A lab record should note:

```text
Actual JVM
Tracer artifact path
Artifact version
Process javaagent option
DD_ENV, DD_SERVICE, DD_VERSION
Agent URL or socket
```

Distinguish `dd-java-agent.jar` from the Datadog Agent service running on the host. Both components include the word "agent," yet sit at different places in the trace path.

## 9. .NET: Verify Profiler, OS, and Hosting Model

.NET auto instrumentation relies on the CLR Profiling API. Machine-wide and application-local installation methods exist; choose the right guide for Windows, Linux, IIS, service, or container. Simply adding an API package to write spans does not prove auto instrumentation is enabled. [Tracing .NET Core Applications documentation](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/dotnet-core/)

Common variables seen in the Linux branch of the guide:

```text
CORECLR_ENABLE_PROFILING=1
CORECLR_PROFILER={846F5F1C-F9AE-4B07-969E-05C26BC060D8}
CORECLR_PROFILER_PATH=/opt/datadog/Datadog.Trace.ClrProfiler.Native.so
DD_DOTNET_TRACER_HOME=/opt/datadog
```

This is an illustrative excerpt after installing the appropriate tracer bundle. Paths, architecture, and libc must match the actual artifact; do not apply these Linux paths to Windows.

Cases to separate:

| Hosting Model | Points to Confirm |
|---|---|
| IIS | Loading mechanism and proper restart per IIS instructions |
| Windows service | Service process receives the proper environment |
| Linux service | Unit or start environment includes profiler settings |
| Container | Native library exists in final image with correct path |
| Special builds like trimmed builds | Specific support and requirements of the SDK branch |

Do not enable two competing APM profilers in the same process without evaluating compatibility.

Cross-check runtime, OS, and architecture on the compatibility page. A successful run on a dev machine does not automatically prove a Linux image or different architecture is supported. [.NET Compatibility Requirements documentation](https://docs.datadoghq.com/tracing/trace_collection/compatibility/dotnet-core/)

## 10. Go: Decide Instrumentation at Build Time

Go offers compile-time instrumentation via Orchestrion or an SDK approach with in-code integrations. Do not apply the JVM JAR-attachment model to a Go binary. [Tracing Go Applications documentation](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/go/)

A compile-time flow per the documentation:

```bash
go install github.com/DataDog/orchestrion@latest
orchestrion pin
orchestrion go build .
```

The first command is the getting-started approach presented in the documentation. In projects with managed builds, select and pin a verified tool version and commit required dependency changes per project workflow.

Three points to check:

1. The runtime/toolchain in use meets the tool's requirements.
2. CI commands actually build with instrumentation.
3. The final image uses the exact binary just built.

If the image still copies an old binary built with a regular command, runtime environment variables will not turn that binary into an instrumented artifact.

### When choosing the SDK and manual integrations

You must start the tracer, use appropriate integrations for servers/clients needing visibility, and shut down the tracer according to the application lifecycle per documentation for your branch.

Document added integrations explicitly. Do not treat a standalone tracer start call as automatic instrumentation for every framework and database driver.

When mixing compile-time and in-code integrations, check for duplicate spans or coverage changes after upgrades. Choose an explainable design rather than stacking multiple layers "just to be sure traces appear."

## 11. Ruby and PHP: Load into the Right Serving Runtime

### Ruby

Current documentation uses the `datadog` gem. For Rails or Hanami, one way to declare it is:

```ruby
gem 'datadog', require: 'datadog/auto_instrument'
```

Then install the bundle and configure per framework. For other Ruby applications, `require` order must follow specific guidelines; do not mechanically apply Node.js early-loading rules across every ecosystem. [Tracing Ruby Applications documentation](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/ruby/)

Check:

```text
Is the gem in the bundle used at runtime?
Does the service manager run the right bundle?
Do the framework and libraries have integrations enabled?
Do background workers receive the same configuration as web processes?
```

### PHP

PHP uses a tracing extension with an installer and matching binary selection. The guide distinguishes PHP CLI, PHP-FPM, and Apache SAPI; after installation, apply the appropriate process lifecycle. [Tracing PHP Applications documentation](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/php/)

An easily misleading check:

```text
php --ri ddtrace
```

The CLI output checks that CLI runtime. It does not automatically prove the PHP-FPM process serving the website loaded the same extension and configuration.

Cross-check the binary, PHP version, loaded ini files, and actual serving process. Select only the APM capabilities needed; profiling or application security options are separate feature scopes and do not all need to be enabled just to get the first trace.

## 12. Containers and Serverless Change Where Installation Lives

In containers, separate the build stage from the runtime stage:

```text
Build stage:
Resolve dependencies, build binary or bundle

Runtime stage:
Application artifact, required SDK/native libraries,
environment variables, and actual entrypoint
```

Common packaging mistakes:

| Mistake | Consequence |
|---|---|
| SDK present only in build stage | Final process cannot load it |
| Native artifact has wrong architecture | Cannot load profiler or extension |
| Base image changes glibc/musl | Old artifact may no longer be compatible |
| Dependency placed in dev group then pruned | Package missing at runtime |
| Kubernetes overrides command | Tracing wrapper in Dockerfile is skipped |
| App and Agent in different network namespaces | `localhost` URL is wrong |
| Secrets or environment variables set only on Agent | Application lacks required SDK configuration |

All configuration variables must reach the right process. Do not set identical variables on every container blindly; place them according to role and SDK instructions.

For Lambda, Azure Functions, and other serverless environments, follow Datadog's corresponding guides instead of copying a traditional host-with-Agent diagram verbatim. The Add the Datadog SDK page links to supported environment branches. [Add the Datadog SDK documentation](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/)

## 13. Verifying Installation Across Four Layers

### Layer 1 — Artifact exists in the runtime environment

Confirm package name, resolved version, and artifact in the runtime.

Example questions:

```text
Which Python binary is running?
Is the npm package inside the final node_modules?
Can the JVM read the right JAR?
Where does .NET load the native profiler from?
Which extension does PHP-FPM use?
Was the Go binary built by the right pipeline?
```

### Layer 2 — SDK is actually loaded

Inspect startup logs or SDK diagnostic tools. Startup logs can report effective configuration, versions, and connection errors depending on the language. Do not assume every SDK outputs the same field names or log locations. [Tracer Startup Logs documentation](https://docs.datadoghq.com/tracing/troubleshooting/tracer_startup_logs/)

Record:

```text
SDK version
Runtime version
Effective service/env/version
Effective Agent endpoint
Integrations to verify
Startup errors or warnings
```

### Layer 3 — Path to the Agent

If connection errors appear, check from the application's environment: hostname, port, socket, access permissions, and Agent listener.

An open TCP connection proves only one network layer; it does not prove the tracer produces valid payloads or that the Agent forwards data to Datadog.

The connection errors documentation provides language-specific diagnostics, such as Java's sample trace generator tool. A connection-diagnostic sample does not replace a request through the application's real framework. [APM Connection Errors documentation](https://docs.datadoghq.com/tracing/troubleshooting/connection_errors/)

### Layer 4 — Traces for real work

Run a few lab requests through an instrumented endpoint. Then inspect the right environment, service, and time window in APM.

Sample criteria:

| Criterion | Evidence to Inspect |
|---|---|
| Request span exists | Appropriate root or entry span |
| Correct service/env/version | Effective metadata on the data |
| Correct endpoint | Resource/route matching instrumentation |
| Meaningful latency | Matches test task and observed steps |
| No obvious duplicates | Not multiple spans with identical meaning from stacked loaders |
| No sending errors | Clean startup/runtime diagnostics |

Do not use a health endpoint that bypasses the desired framework as sole proof of business API coverage.

## 14. When Traces Exist but Data Is Incomplete

The first trace only confirms one path works. It does not confirm every database call, background job, or downstream request is observed.

A useful verification matrix:

| Flow | How to Trigger Test | What to Observe |
|---|---|---|
| Inbound HTTP | Call `/work` | Framework server span |
| Outbound HTTP | Request a test service | Client span if integration supports it |
| Database | Perform lab database operation | Corresponding driver span |
| Background task | Enqueue a test job | Entry span and appropriate context |
| Custom logic | Run code path to measure | Custom span when designed |

If a column is missing, revisit compatibility, integrations, and loading method before modifying sampling.

Do not conclude "the SDK isn't installed" just because one integration didn't emit spans. Likewise, do not conclude "everything is covered" from a single HTTP server span.

### Limits on trace counts

Data may be subject to configured sampling and retention. A missing request in a search window is not enough to prove the SDK isn't running.

Combine startup diagnostics, Agent status, and identifiable lab requests to isolate which layer failed. Do not expect displayed trace counts to always equal sent requests without verifying the relevant policies.

## 15. Reproducible Version Management and Upgrades

A repeatable installation should record:

```text
Runtime
OS/CPU and base image
SDK version
Framework and primary integrations
SDK loading method
Entrypoint
Agent version
Transport path
Service/env/version
Verification results for representative flows
```

For package dependencies, store versions via the project's dependency management mechanism. For JARs, extensions, or native tracers, keep artifacts and versions explicit enough to rebuild deterministically.

When upgrading:

1. Read the compatibility and migration guides for the new branch.
2. Separate major SDK upgrades from major runtime changes when possible.
3. Build the final artifact.
4. Re-run representative flows.
5. Cross-check service naming, spans, errors, and application performance.
6. Document intentional differences.
7. Roll out per the organization's operational process.

Do not use "install latest command succeeded" as compatibility verification. A package manager installing a package does not prove every application code path works properly with instrumentation.

Also do not enable dozens of non-tracing capabilities to troubleshoot missing traces. Keep the initial goal narrow: the SDK loads and representative flows produce meaningful data.

## 16. Exercises and Self-Check

### Exercise A — Wrong Python environment

`ddtrace` was installed in Python on the host, but the application runs inside a container. Before reinstalling, what should you check?

Check the container's runtime image, interpreter, dependencies, and entrypoint. Installing on the host does not put the SDK inside the container environment.

### Exercise B — Late Node loading

The application imports the framework first and then calls tracer init. The server still returns HTTP 200, yet traces lack routes or library spans.

Investigate load order, module system, and build entrypoint. Do not start by adding an API key to the application.

### Exercise C — Wrong Java argument placement

What is wrong with this command?

```text
java -jar checkout.jar -javaagent:/opt/datadog/dd-java-agent.jar
```

The `javaagent` option must be placed as a JVM option before `-jar`, as shown in the lesson example.

### Exercise D — Uninstrumented Go build

CI installs Orchestrion, yet the final build command still compiles the binary via another path. Runtime has `DD_SERVICE` set properly. Is that enough to say the binary is instrumented?

No. You must verify the build command and actual artifact; runtime variables do not replace compile-time instrumentation steps.

### Exercise E — .NET or PHP differs from serving runtime

A diagnostic tool in the shell shows the tracer is present, yet the website produces no traces. Which process must be checked?

The actual serving process, the environment it receives, the native artifact or extension, and the corresponding restart/hosting mechanism. Shell and service can use different configurations.

### Self-check questions

1. Where do the Agent and SDK sit in the trace collection path?
2. What must compatibility check besides language name?
3. How do SSI and self-managed SDK differ in responsibility?
4. Why is a package on disk insufficient proof that it is loaded?
5. How do Python wrappers, Node preloading, and Java javaagent differ?
6. How can CommonJS and ESM require different loading methods?
7. Why must .NET and PHP verify against the actual serving runtime?
8. How can Go instrumentation depend on the build step?
9. How do startup logs and live traces complement each other?
10. What information should be kept so future upgrades can be compared?

You have mastered this topic when you can select the right installation branch for a specific application, load the SDK via the appropriate mechanism, and verify traces from the process actually serving the work.
