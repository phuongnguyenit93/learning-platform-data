# Checking JDK, Framework, and Java Library Support

A Spring Boot application starting up with the Datadog Java tracer does not prove that every request, query, or asynchronous job is being observed correctly. The JDK may be suitable while an HTTP client is not covered by instrumentation; the framework is supported while the application uses a special invocation pattern; a newer tracer may have different prerequisites for a runtime feature.

Checking support means checking **a specific deployment combination**: the Java runtime, operating system and architecture, tracer version, Spring Boot and the Spring Framework actually used, libraries, and the Datadog capabilities that need to be enabled.

This lesson provides a workflow to collect information, cross-check requirements, and validate with a lab application. It does not include a current version matrix because support scope changes by release. During deployment, use the official compatibility documentation and release notes for the exact product and record the verification date.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish runtime compatibility, instrumentation support, and feature readiness.
- Retrieve versions from the actual process or artifact instead of only build files.
- Build an inventory of the JDK, tracer, Spring Boot, frameworks, and key dependencies.
- Match the right HTTP, JDBC, messaging, and async integrations.
- Identify differences in servlet/reactive stacks, API namespaces, and special runtime models.
- Design an end-to-end validation test alongside application behavior.
- Record scoped support conclusions and manage upgrades.

You should know that Java runs inside a JVM, Spring Boot manages many dependencies, and a Java agent is loaded into the process using its corresponding mechanism.

## 2. Three Different Meanings of "Supported"

| Layer | Question | Example evidence |
| --- | --- | --- |
| Runtime | Can the tracer operate on this combination of JVM, OS, and architecture? | Compatibility matrix and requirements for the tracer version |
| Integration | Is the framework or library instrumented for the operations in use? | Integration entry, version range, and usage-based limitations |
| Feature | Does the additional capability you need support that combination? | Feature-specific requirements and representative tests |

A JVM successfully loading the agent only confirms part of the runtime layer. A controller having a server span does not automatically prove that the application's JDBC client, queue consumer, or coroutine/async work is also covered.

Similarly, APM support does not automatically mean support for every add-on feature such as profiling or an automated deployment mechanism. Each feature has conditions that must be verified separately.

### "Runs in the Lab" and "Supported" Complement Each Other

A combination outside the support scope may still start up or produce a few spans. That does not turn it into a committed supported configuration.

A combination listed in the matrix still needs to be tested with how the application uses libraries, representative data, and load. A matrix does not validate on behalf of a project's specific code and configuration.

## 3. Define Observability Goals Before Listing Dependencies

Write down the capabilities truly needed:

```text
Observe incoming HTTP requests.
See route templates along with response status.
See outgoing HTTP calls.
See JDBC operations or related data sources.
Propagate context across executors or async frameworks.
Observe producer/consumer if using messaging.
Correlate logs with traces if required.
Observe runtime or profiling if selected.
```

Do not check "Java is supported" and consider every item complete. Each line needs a requirement source and a verification scenario.

If the need is only initial HTTP traces, enabling all other features is not mandatory. Narrowing goals produces clear test results and controls data volume and overhead.

## 4. Inventory the Actual Environment

A minimal record:

```text
Application and environment.
JVM vendor, runtime name, and full version.
CPU architecture and operating system.
Packaging format: JAR, WAR, container, or other model.
dd-java-agent version and artifact source.
Resolved Spring Boot and Spring Framework versions.
Web stack: servlet, reactive, or other.
HTTP server/client, database driver, pool, messaging client.
Async usage or special Java features.
Other agents/SDKs loaded together.
APM Agent or receiver and shipping path.
```

Keep the Java patch/update version, not only the major version. When investigating issues, two JVMs with the same major version but different vendors or updates may have different requirements to verify.

### Build JDK May Differ from Runtime JDK

A CI machine may compile with one JDK while a container runs on another runtime. The toolchain and target bytecode configuration alone do not prove what the actual runtime in use is.

Cross-check the artifact and the deployed process. Do not just run `java -version` on a laptop and fill it into the production record.

## 5. Verify the Java Version Used by the Process

A basic check in the relevant environment:

```powershell
java -version
```

The output describes the `java` executable found by the current shell. A service, IDE, or container may use a different executable.

If you know the runtime configured for the application, invoke the exact path within permitted scope, for example:

```powershell
& 'C:\path-to-runtime\bin\java.exe' -version
```

The path is a placeholder. There is no single fixed Java location across all machines.

In a container, check the version from the exact application container using your deployment tool. Select the right container if the pod has multiple components.

### JDK and JRE Differ in Tooling Needs

A runtime can run an application without containing all diagnostic or compilation tools. Running the tracer, using add-on features, and performing a diagnostic operation have different requirements.

Do not install an entire toolchain onto production just because one check command is missing. Identify the right tools needed along with the approach supported by the platform.

### An Image Tag Does Not Replace Runtime Evidence

An image tag can change over time if its content is not pinned. Record the image digest or deployment artifact details when reproducibility is needed, while also verifying the actual runtime version.

Do not use `latest` or a generic image name as version evidence.

## 6. Check the Tracer as a Separate Artifact

Record:

- Selected Java tracer version.
- Official release source and internal distribution method.
- Appropriate checksum or artifact verification mechanism.
- Path to the JAR in the runtime environment.
- How it is loaded into the JVM.
- Configuration of enabled features.

A file named `dd-java-agent.jar` can contain different versions on two machines. The filename alone is not enough to identify its contents.

### Loading Method and JVM Option Order

An illustrative command shape:

```text
java -javaagent:/opt/observability/dd-java-agent.jar -jar app.jar
```

`-javaagent` must be recognized by the JVM as an option, placed before `-jar` and the artifact name or before the main class depending on how it is launched. If placed in the wrong position, it may not be interpreted as an agent-loading option.

The path and file must exist in the process's filesystem. A JAR on the host does not automatically exist inside a container unless provisioned by the deployment.

### Do Not Use "Latest" as a Compatibility Conclusion

A newer tracer may contain necessary fixes or additional support, but the choice must be based on runtime requirements and release notes. Older runtimes may also require a separate upgrade path according to support policy.

Choose a specific version for testing and record a baseline. If upgrading, re-evaluate related integrations and behaviors.

## 7. Spring Boot Is a Dependency Composition Bundle

Spring Boot provides configuration mechanisms and dependency version management. The tracer often interacts with the underlying execution components: Spring Framework, web server, client, driver, or async framework.

Therefore, a single line in the build file is not enough:

```text
Spring Boot version X.
```

You must know the resolved versions and how the application runs.

### Overrides Can Change the Default Combination

A project can use Boot dependency management while overriding Tomcat, Netty, an HTTP client, or a driver. In that case, do not infer that all dependencies match a default Boot application of the same version.

Inspect the dependency tree and the packaged artifact. Runtime libraries introduced via other mechanisms also need to be reviewed.

### Servlet and Reactive Are Different Paths

| Web stack | Components to confirm per application |
| --- | --- |
| Servlet | Web framework, servlet API, embedded or external container, and handler flow |
| Reactive | Reactive framework, corresponding server/client, scheduler, and how context flows through the pipeline |
| Hybrid or custom | Actual request path, adapters, and non-default boundaries |

A successful servlet controller test does not represent a reactive route if production uses a different stack.

## 8. Read Resolved Dependencies

For a Maven project with a wrapper, an example command to inspect the dependency tree in a dev/lab environment is:

```powershell
.\mvnw.cmd dependency:tree
```

The command may need to download plugins or dependencies depending on the environment. It is a project inspection action, not a command required to run on production machines.

If using Gradle or another build system, use the dependency reporting tool with the corresponding runtime configuration. What matters is the set of libraries actually present and how versions are resolved, not the tool name.

### The Running Artifact Can Differ from the Workspace

A Spring Boot JAR typically contains libraries packaged according to its mechanism. With a JDK that includes the `jar` tool, you can list the artifact contents in a test environment:

```powershell
jar tf .\app.jar | Select-String 'BOOT-INF/lib/'
```

`app.jar` is an example name. A WAR, layered image, or other packaging model has its own structure; do not conclude a library is missing just because it does not share the same `BOOT-INF/lib` path.

The dependency tree describes the build under inspection. The artifact and deployment digest help connect it to what actually runs. Both are needed when resolving differences between local and target environments.

### No Need to Put All Output in the Report

Extract the dependencies relevant to the goal along with their versions, and record the evidence source. Check for internal information before sharing the full list.

## 9. Cross-Check the Right Documentation and Point in Time

For each component, look in the official sources applicable to the Java tracer:

- Java runtime and OS/architecture requirements.
- List of instrumented frameworks and libraries.
- Supported version ranges.
- Usage-based or feature-based limitations.
- Release notes related to the selected tracer version.
- Specific requirements of add-on capabilities.

Record the verification date and scope. An overview page saying "supports Java" does not replace the matrix for a specific combination.

### Do Not Just Look for a Cell Saying "Supported"

Read the accompanying notes. They may mention minimum versions, integrations that must be enabled, an uncovered model, or specific OS conditions.

Do not assume an open-ended version range means every future release has already been verified. If the source does not clearly state the version in use, mark it unverified and look for appropriate evidence.

### Support Policy and Test Results Should Be Recorded Separately

You can create two columns:

```text
Support scope per official source.
Test results for the specific application.
```

That way, a lab trace with data is not used to deny a known support limitation, and a matrix cell is not used to ignore a specific application bug.

## 10. API Namespaces and Major Changes Must Be Checked

Platform shifts such as migrating APIs from the `javax` namespace to `jakarta`, or major upgrades of frameworks or servers, can affect how instrumentation recognizes classes and boundaries.

Do not conclude just because the product name is still Spring Boot or Tomcat that the integration behaves identically across all major versions.

Check:

- The framework and servlet API in use.
- Library compatibility among those components.
- From which version the tracer supports that combination per verified sources.
- Whether operation/resource names or attributes change with instrumentation.
- Whether other agents hook the same classes.

### The Application Must Also Be Compatible on Its Own

If the application's dependencies already conflict before adding the tracer, do not treat every startup error afterward as caused by APM.

Keep a baseline without instrumentation changes in an appropriate test environment to distinguish application errors, configuration issues, and agent interactions.

That baseline is a purposeful control check, not a requirement to disable observability in production to test.

## 11. Check by Key Library Category

### HTTP Server

There must be an appropriately scoped server span, route template, method, and outcome per the integration. Parameterized routes must be normalized so they do not create a separate resource per entity.

### HTTP Client

Check the actual library and how it is instantiated. A wrapper, custom client, or different invocation mechanism may require separate verification of spans and propagation.

### JDBC and Connection Pool

The driver, data access framework, and pool are different layers. A database span may measure specific boundaries; do not assume all connection acquisition time is included inside it.

Deeper database observability features, if needed, have different requirements from basic JDBC call tracing.

### Messaging

Check the producer, consumer, client version, batching, and context across messages according to the supported model. An API accepting work does not automatically measure when the job finishes.

### Async

Executors, futures, reactive pipelines, and other concurrency mechanisms require proper context. Having HTTP spans does not prove scope is not lost or mixed up when switching threads.

A consolidated matrix needs these rows aligned with your goals, not just a single Spring Boot row.

## 12. Special Runtimes Require Specific Questions

Models such as native image, AOT, custom runtime images, standalone application servers, or new concurrency features should not be lumped together with a standard JVM just because the source code is written in Java.

Verify:

```text
Does this deployment mechanism load a Java agent in the same way?
Which features and versions are actually supported?
Are there limitations on instrumentation or profiling?
Which diagnostic tools and runtime metadata remain available?
How does context propagate across this concurrency model?
```

Do not declare all such models supported or unsupported based on an old recalled result. Choose the documentation for the exact capability and version.

### Architecture and OS Environment

A feature that uses native components may have separate requirements for CPU architecture, operating system, or base libraries. Bytecode instrumentation support does not automatically prove add-on components share the same matrix.

Explicitly note when only APM core is verified while another feature lacks evidence.

## 13. Multiple Java Agents or SDKs Require Interaction Checks

A JVM may already load a security agent, profiler, coverage tool, or another tracing SDK. They can simultaneously affect classes, class loading, context, or export via their own mechanisms.

Record the list and loading order according to the actual configuration. Do not treat arbitrary ordering as equivalent across all combinations.

Signs to check:

- Duplicate spans for the same HTTP operation.
- Multiple root traces for the same work due to inconsistent context.
- Exceptions during class loading or transformation.
- Noticeably higher overhead compared to a representative baseline.
- Two exporters sending the same data unintentionally.

If you want to use OpenTelemetry APIs with the Datadog tracer or a bridge, verify that the interaction model is supported. Do not enable an entire second Java auto-instrumentation agent just to call a few manual APIs.

Keep changes incremental and verifiable to isolate the source of issues.

## 14. Build an Actionable Compatibility Matrix

| Component | Actual version | Required capability | Support source / check date | Lab result |
| --- | --- | --- | --- | --- |
| JDK and vendor | Fill in full details | Load tracer and run app | Fill in evidence | Startup with baseline functions |
| OS/architecture | Fill in actual | APM and selected add-on capabilities | Fill in separate evidence | Verify corresponding functions |
| Java tracer | Specific artifact version | Required integration set | Release notes and requirements | No initialization errors |
| Spring Boot/Framework | Resolved version | Handlers and lifecycle | Appropriate framework section | Correct server spans |
| Web server | Actual version | Requests, routes, and errors | Integration section | Test requests have data |
| HTTP client | Actual version | Client spans and propagation | Integration section | Connects to lab service |
| JDBC/driver/pool | Actual version | Data operations to observe | Relevant requirements | Spans and errors per contract |
| Async/messaging | Version and usage pattern | Context and completion milestones | Appropriate support section | Test thread/message handoff |

Do not mark PASS just because no errors were seen. Record which capabilities were verified.

### Conclusions Should Have Clear Statuses

- **Verified:** support evidence and tests matching the goal exist.
- **Conditional:** requires enabling configuration, using a specific version, or meeting a specific requirement.
- **Unverified:** lacks evidence of support scope or has not been tested sufficiently.
- **Outside verified support scope:** requires another option or appropriate official confirmation before relying on it.

These statuses are an internal recording convention for this lesson, not Datadog product status codes.

## 15. Design a Representative Test Application

Choose a small application that still has the exact key boundaries of the real system:

```text
A standard HTTP route.
A parameterized route.
An HTTP call to another lab service if propagation is needed.
A lab database operation if in scope.
A controlled exception branch or error result.
An async operation if production uses it.
```

You do not need to bring all production data into the lab. Use synthetic data, isolated dependencies, and a small number of requests before measuring representative load.

### Results to Cross-Check

| Test | Evidence |
| --- | --- |
| Startup | JVM loads the right tracer without errors affecting functionality |
| Successful HTTP | Server span has correct service/env/resource |
| Error HTTP | Error/status per instrumentation contract |
| Parameterized route | Resource does not unintentionally change per ID |
| Client→server | Correct context and relationship between both sides |
| Database | Appropriate operation span without exposing unnecessary data |
| Async | Correct parent/scope and end time, no context leakage |
| Concurrency | Independent requests are not unintentionally merged into one trace |

Do not just open the service page and consider the entire library matrix complete.

## 16. Validate the Data Path Separately from Compatibility

After the tracer loads properly, you still need:

```text
Application creates spans.
Tracer sends to the right receiver.
Agent receives and forwards.
Site and organization are correct.
Sampling and retention allow observing the lab tests.
User queries the right env/service/time.
```

If the tracer reports it cannot connect to the Agent, that may be address, port, or topology—not an unsupported JDK.

If the Agent receives data but historical search shows nothing, check ingestion and retention stage by stage. Do not upgrade a framework just to fix a query with the wrong `env`.

### Containers and Localhost

An application in a separate container does not see an Agent on `localhost` by default. It needs an address or socket matching the deployment model.

A test request from the host also does not confirm the container JVM shares the same DNS, network, and trust. Test from the exact place where the process runs.

Do not expose the APM port more broadly than needed or disable TLS verification just to make a test produce data.

## 17. Overhead and Application Functionality Must Be Measured Together

A supported combination still needs a budget appropriate for the workload. Evaluate in a representative environment:

- Startup time and class loading behavior.
- Application latency, throughput, and errors.
- Process CPU and memory.
- Queue/export behavior or instrumentation errors.
- Number of spans and generated attributes.
- Agent resources and data sent.

Do not quote a single generic overhead percentage as a guarantee for every application. Choose measurement conditions and keep before/after workloads comparable.

If data shrinks because the tracer fails to instrument part of the app, lower resource usage is not a successful optimization. If spans multiply due to duplicate instrumentation, higher resource usage may be an interaction design bug rather than a JDK limit.

Sampling can reduce data export, but it does not guarantee every span-creation cost drops at the same rate. Check each goal separately.

## 18. Troubleshooting: Triage Before Changing Versions

| Symptom | Initial check direction |
| --- | --- |
| JVM cannot open Java agent JAR | Path, mount, read permissions, artifact, and JVM command |
| Tracer shows no initialization info | Was it actually loaded into the right process? |
| Transform or class loading error | Compatibility, dependencies, multiple agents, and release notes |
| HTTP span exists but JDBC is missing | Driver, data access library, invocation pattern, and JDBC integration |
| Servlet lab works but reactive flow is missing | Web stack, reactive integration, and async context |
| Trace splits at thread pool | Context propagation and how the executor is used |
| Trace tree has duplicate HTTP spans | Multiple auto/manual instrumentation mechanisms or overlapping SDKs |
| Spans exist but Datadog search finds none | Agent, site, organization, sampling, retention, and query |
| Only some replicas have data | Runtime, artifact, configuration, and per-instance rollout |

Do not change the JDK, Boot, driver, and tracer all at once and then conclude a specific component fixed the issue. When possible, isolate changes in the lab and keep before/after evidence.

If official sources have not confirmed the combination, clearly record the status and what needs verification rather than using one successful startup to erase that limitation.

## 19. Upgrades Must Be Managed Like Observability Contract Changes

When upgrading the JDK, Spring Boot, libraries, or tracer:

1. Record the current combination and active capabilities.
2. Cross-check requirements and release notes for the new combination.
3. Update the resolved dependency and artifact inventory.
4. Re-run key boundary scenarios in the lab.
5. Compare service, operation, resource, errors, and context before/after.
6. Measure functionality and resources under representative conditions.
7. Roll out to a small scope following organizational process.
8. Verify that replicas received the artifact and configuration.
9. Monitor the data and dependent assets.

A newer tracer may rename spans or change span semantics per integration. Dashboards and monitors relying on old names can lose data even while the application keeps working.

Record change milestones to explain history. Spans for previously uninstrumented operations do not retroactively appear after an upgrade.

## 20. Java Compatibility Record Template

```text
Application / environment / owner:
APM goals and add-on features:

Actual runtime:
- Vendor and full Java version
- OS and architecture
- Image or artifact with digest if available
- Launch method

Tracer:
- Version, source, and artifact verification
- Loading method, effective configuration
- Coexisting Java agents or SDKs

Framework/dependencies:
- Resolved Spring Boot and Spring Framework
- Servlet/reactive/server
- HTTP client
- Driver, data access, and pool
- Messaging, async, and special runtime features

Support source and check date:
Known limitations or conditions:
Lab scenarios and results:
End-to-end trace evidence:
Measured overhead and functionality:
Dependent queries / dashboards / monitors:
Per-capability conclusions:
Re-evaluation trigger:
```

The template must not contain API keys, passwords, or user payloads. Keep only the data needed to reproduce the combination and verify conclusions.

## 21. Critical-Thinking Exercise

A project uses Boot dependency management but overrides the HTTP client and database driver. CI uses one JDK, while the runtime image uses another. A developer runs a servlet lab on a laptop successfully and concludes reactive production is fully supported. Production also has another Java tracing agent present.

Answer the following:

1. Which actual versions still need to be collected?
2. Why does the Boot version not sufficiently describe runtime dependencies?
3. Which parts of reactive production does the servlet lab result fail to prove?
4. What interactions need to be checked when multiple agents are present?
5. Which tracer and feature documentation needs to be cross-checked?
6. Which representative lab scenarios verify HTTP, database, and async?
7. If the tracer loads but fails to connect to the Agent, is there enough basis to say the JDK is unsupported?
8. What status should the matrix record for a capability lacking evidence?

A satisfactory answer checks the actually running combination, separates coverage from the shipping path, and does not use a single startup as proof for every library.

## 22. Self-Check

1. How do runtime compatibility, integration support, and feature readiness differ?
2. Why are the full Java version, vendor, OS, and architecture needed?
3. What other processes does `java -version` in a shell fail to describe on its own?
4. How do resolved dependencies and deployed artifacts complement each other as evidence?
5. How must servlet/reactive or API namespace changes be checked separately?
6. How can special runtimes and native components have different conditions from APM core?
7. What coverage and context errors can multiple agents or SDKs cause?
8. How does a support conclusion require both official sources and application tests?
9. How can upgrades affect span names and downstream assets even while the application keeps serving requests?

Answer using a concrete runtime, tracer, framework, and library combination. Compatibility checking is valuable when it clearly identifies which capabilities have evidence, which conditions still need to be met, and how to detect changes when the Java stack is upgraded.