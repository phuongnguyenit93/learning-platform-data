# Classloaders, Multiple Agents, and Integration Conflicts

OpenTelemetry Java Agent automatically observes applications by intercepting class loading and transforming bytecode. This integration approach collects telemetry from HTTP servers, HTTP clients, JDBC, messaging, and many libraries without modifying individual calls in business code. However, a real JVM may contain multiple classloaders, multiple library versions, and multiple Java Agents running together. If components cannot see the same classes, transform the same methods, or initialize multiple instrumentation pipelines, the application may hit startup failures, class linkage errors, duplicate spans, or duplicated logs.

In module OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY, the Java Agent is one way to integrate OpenTelemetry into Java/Spring Boot applications. Stable operation requires understanding classloader boundaries, agent ordering, the scope of each instrumentation, and how to avoid two mechanisms instrumenting the same library.

## 1. Where Does the Java Agent Operate in the JVM Lifecycle?

The Java Agent uses the Java Instrumentation API to obtain permission to observe and transform classes in the JVM. The agent is declared with the -javaagent option on the command line. The JVM invokes the agent's premain method before invoking the application's main method.

Launch example:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar application.jar
~~~

During startup, the agent can:

- Initialize agent configuration and runtime components.
- Register ClassFileTransformers to inspect bytecode when classes are defined.
- Identify classes/methods belonging to libraries supported by instrumentation.
- Transform bytecode to add instrumentation calls.
- Initialize exporters and send telemetry as configured.
- Provide mechanisms for instrumentation to emit spans, metrics, and logs as supported by the agent version.

The Java Agent does not need source code edits or bundling instrumentation logic directly into application classes. It operates at the JVM level and can observe third-party libraries as well when the agent version includes compatible instrumentation.

## 2. Classloaders in Java

The JVM does not have just a single classloader. A class is uniquely identified by its fully qualified name and the defining classloader. Two classes with the same name defined by two different classloaders are still two distinct types to the JVM.

Common classloader tiers include:

- **Bootstrap classloader:** loads core Java platform classes.
- **Platform classloader:** loads platform modules/libraries assigned to this tier.
- **Application classloader:** loads classes from the application's classpath or module path.
- **Custom classloader:** created by frameworks, plugin systems, application servers, or runtime environments to isolate applications and libraries.

Simplified model:

~~~mermaid
flowchart TD
    A["Bootstrap classloader"] --> B["Platform classloader"]
    B --> C["Application classloader"]
    C --> D["Application classes"]
    C --> E["Frameworks and dependencies"]
    F["Custom / plugin classloader"] --> G["Plugin or isolated deployment"]
    H["Java Agent runtime"] --> I["Instrumentation helpers"]
    I -. "interacts via agent mechanism" .-> C
    I -. "may support target classes" .-> F
~~~

This is a conceptual diagram. Exact classloader structures depend on the JVM, agent, and framework. The Java Agent may use a dedicated classloader for internal code while relying on helper mechanisms so necessary helpers are visible wherever transformed bytecode invokes them.

## 3. Why Do Classloaders Matter to Instrumentation?

Instrumentation does not just need to locate the right class by name. Inserted bytecode must also be able to reference the helper classes, interfaces, and methods it calls.

Suppose the agent transforms a method of an HTTP library to call a helper:

~~~java
public Response execute(Request request) {
    // Agent-transformed bytecode may invoke helpers before/after the original call.
    return originalExecute(request);
}
~~~

If the target class sees the helper through a different classloader than the classloader defining the helper, the JVM may fail to link the bytecode.

Errors that may occur:

| Error | Possible Cause |
|---|---|
| ClassNotFoundException | The classloader used to look up the class cannot see the required class |
| NoClassDefFoundError | The class was previously found or referenced but cannot be defined/linked at current use, or earlier initialization failed |
| ClassCastException between two identically named classes | Two classes were defined by different classloaders |
| LinkageError | Conflict in class definitions, signatures, or linkage constraints |
| NoSuchMethodError | Bytecode compiled against a signature not matching the actual class version |
| IllegalAccessError | Class/member access restricted by visibility or module boundaries |

A message like `com.example.Type cannot be cast to com.example.Type` usually indicates two copies of Type came from two different classloaders. Checking the class name alone is insufficient; inspect the defining classloaders as well.

## 4. Agent Classloader Isolation

The Java Agent typically packages internal libraries and instrumentations separately. This isolation reduces the risk of agent dependencies directly colliding with dependencies used by the application.

Depending on design and version, the agent may:

- Load most internal code via its own isolated classloader.
- Use helper classes injected into a classloader tier visible to transformed classes.
- Use APIs or bridges to exchange data between application code and agent runtime.
- Shade certain internal dependencies to reduce class name collisions.

Do not assume all agent classes reside in the application classloader or all helpers reside in the bootstrap classloader. Implementation details are internal to the agent and can change across versions.

When writing custom extensions or instrumentations, verify which classloader loads which class, whether target classes can see helpers, and which dependencies are shared across that boundary.

## 5. Classloaders in Spring Boot and Application Servers

Spring Boot applications running via executable JARs typically use the launcher's custom library loading mechanism. Some environments also use custom classloaders for nested JARs, plugins, or DevTools restarts.

In application servers such as Tomcat, Jetty, or Jakarta EE servers, each deployment may have its own classloader. Some servers apply parent-first, while others support child-first or package-specific policies for shared packages.

Situations requiring attention:

- Two applications on the same server package two versions of a library.
- A library is provided by the server in a shared classloader while also bundled inside a WAR.
- Plugins or modules load classes using the thread context classloader.
- DevTools creates a restart classloader to reload application code.
- Undeploy/redeploy leaks the old classloader if threads, static registries, or listeners retain references to deployment classes.

When the agent instruments a shared library, check whether it is loaded in the shared loader or each application's loader. If each deployment has its own classloader, telemetry must preserve the right Resource/service identity to distinguish services or applications.

## 6. Parent-First and Child-First Delegation

In the parent-first model, a classloader delegates to its parent before searching locally. This encourages sharing platform classes and common libraries.

In the child-first model, a classloader searches its own scope first. This supports dependency isolation but can create multiple copies of the same API or library.

| Model | General Behavior | Risks to Watch |
|---|---|---|
| Parent-first | Prefers classes from parent | App may receive shared version instead of packaged version |
| Child-first | Prefers classes from child | Same API can exist across multiple loaders |
| Package-specific delegation | Certain packages follow custom rules | Unpredictable without knowing server policy |

If the OpenTelemetry API or instrumentation libraries appear in multiple classloaders, static globals, context storage, or registries may not be shared as expected. Avoid bundling duplicate unnecessary dependencies and verify runtime classloader policies.

## 7. Module System and Class Access Permissions

Since Java 9, the Java Platform Module System adds access boundaries between modules. An instrumentation may need to access classes or members not exported/opened to the agent's module.

Common symptoms are reflective access failures or IllegalAccessError when transformed bytecode calls restricted APIs.

Evidence-based handling:

- Identify the exact blocked module and package.
- Check whether the Java Agent version supports the target JDK and framework.
- Add module-opening flags only when agent documentation or runtime errors explicitly indicate the requirement.
- Keep opened scope at the minimal necessary package/module level.
- Re-verify after upgrading the JDK or agent because access requirements may change.

Do not add sweeping flags opening all modules just to mask errors. Overly broad access weakens isolation and makes root causes harder to diagnose.

## 8. Bytecode Transformers and Class Load Timing

The Java Instrumentation API allows agents to register ClassFileTransformers. When the JVM defines a class, transformers can receive bytecode and return transformed bytecode.

General process:

~~~mermaid
sequenceDiagram
    participant JVM
    participant A as Agent A transformer
    participant O as OpenTelemetry transformer
    participant C as Classloader
    JVM->>A: Original bytecode
    A-->>JVM: Transformed bytecode
    JVM->>O: Output from previous step
    O-->>JVM: Further transformed bytecode
    JVM->>C: Define class
    C-->>JVM: Class ready for execution
~~~

This diagram illustrates a transformer chain. The JVM invokes transformers according to transformer capabilities and registration order; details also depend on retransformation support and how agents register transformers.

Instrumentation typically must accurately identify:

- Class and package name.
- Interfaces or superclasses.
- Method signatures.
- Library version.
- Defining classloader.
- Runtime conditions or relevant modules.

If a class was already loaded before the transformer registered, the agent may need retransformation/redefinition if supported by the JVM and transformer. Not all classes can be retransformed; constraints apply to class schema changes and transformer capabilities.

## 9. Multiple Java Agents in the Same JVM

A Java process can launch with multiple agents:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -javaagent:/opt/security/security-agent.jar \
  -javaagent:/opt/profiler/profiler-agent.jar \
  -jar application.jar
~~~

Agents can serve different purposes:

- OpenTelemetry collects traces, metrics, and logs.
- Security agents inspect behavior or detect threats.
- Profilers measure CPU, allocations, or lock contention.
- Code coverage agents measure test coverage.
- Other APM agents auto-instrument libraries and send telemetry to proprietary platforms.

Each agent can register transformers, inject helpers, use its own classloader, and alter the behavior of the same library. Multiple agents coexisting is not inherently wrong, but compatibility must be tested.

The order of -javaagent flags on the command line affects premain initialization order and can affect transformer registration order. Consequently, order can change the final bytecode. There is no single order guaranteed for every agent combination; test with the exact versions and configuration planned for production.

## 10. Conflicts When Multiple Agents Instrument the Same Library

Two agents may instrument the same method of an HTTP client, servlet container, JDBC driver, or framework. If both transform bytecode, the outcome depends on transformer cooperation and each agent's assumptions.

Conflict types:

1. **Overlapping transformations:** two transformers modify the same method or bytecode region.
2. **Helper visibility:** one agent's bytecode references helpers invisible to the target classloader.
3. **Ordering assumptions:** a later agent assumes bytecode has not been altered by an earlier agent.
4. **Retransformation:** an agent attempts to retransform classes already altered by another agent.
5. **Dependency mismatch:** an agent brings dependencies of a different version than application libraries.
6. **Duplicate instrumentation:** both agents emit spans or logs for the same activity.

Symptoms include application startup failures, verifier errors, LinkageError, hung requests, increased latency, or duplicated telemetry.

If a conflict occurs only when two agents run together, test each agent independently to isolate the interaction. Do not prematurely blame OpenTelemetry or the other agent without a minimal reproduction.

## 11. Conflicts Between OpenTelemetry Java Agent and In-App SDK/Starters

An application can be instrumented in multiple ways:

- OpenTelemetry Java Agent auto-instruments frameworks.
- OpenTelemetry Spring Boot starter or instrumentation starter configures the SDK and instrumentation.
- The application manually creates an SDK and exporter.
- Instrumentation libraries are added directly to dependencies.
- Business code manually creates spans via the OpenTelemetry API.

These approaches can cooperate, but if they instrument the same library or initialize overlapping pipelines, duplication occurs.

For example, the agent already creates a SERVER span for a Spring MVC request, while the application installs another instrumentation that also creates a SERVER span for the same request. The trace may show two spans representing a single request arrival.

Another case is the agent exporting via OTLP while an application-created SDK also exports the same spans or logs through a second exporter. The backend may receive duplicate data or inconsistent service identities.

Implementation principles:

- Pick one mechanism to own auto-instrumentation per library/framework.
- When using the Java Agent, custom code normally needs only the OpenTelemetry API and obtains the configured instance via the agent-supported mechanism.
- Do not create a second SDK/exporter if the agent or starter already owns the pipeline, unless an explicit multi-pipeline architecture is designed.
- Inspect the dependency tree to avoid accidentally adding multiple API/SDK/instrumentation versions.
- Compare span counts, parentage, and exporter traffic before/after adding starters or instrumentation libraries.

## 12. Using the OpenTelemetry API for Manual Instrumentation

When the Java Agent already auto-instruments HTTP servers, HTTP clients, or JDBC, the application can still create custom business spans using the OpenTelemetry API.

Example:

~~~java
OpenTelemetry openTelemetry = GlobalOpenTelemetry.get();
Tracer tracer = openTelemetry.getTracer("com.example.orders");

Span span = tracer.spanBuilder("order.validate")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    validateOrder(order);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
~~~

This business span adds visibility for the validation activity. It does not replace or repeat the SERVER span created by the agent.

When using the Java Agent, verify how to access the agent-provided OpenTelemetry instance and compatible API version. Avoid calling SDK builders to create a new provider just to get a tracer. Creating a separate SDK can split context, Resource, and exporters away from the agent-managed pipeline.

## 13. Avoiding Duplicate Spans and Duplicate Telemetry

Duplicate spans can appear when the same activity is instrumented at multiple layers. Examples:

- Java Agent and Spring starter both instrument Spring MVC.
- Java Agent and manual HTTP client instrumentation both create CLIENT spans.
- Two APM agents both instrument JDBC.
- An OpenTelemetry appender and a Collector file receiver both send the same log event.
- Two MeterProviders export the same metric instrument.

Signs to look for:

| Sign | How to Check |
|---|---|
| Two SERVER spans for one request | Compare span name, kind, start time, and parent |
| Two CLIENT spans for the same outbound call | Check agent instrumentation and added client libraries |
| Trace has two nearly identical branches | Check for multiple agents or recreated context |
| Metrics/logs double after integration | Check providers, exporters, appenders, and receivers |
| Two service identities for the same process | Check Resources created across multiple SDKs/providers |

The fix is typically disabling one specific instrumentation, removing the overlapping integration, or unifying the export pipeline. Disable flag names may vary across agent versions; check configuration docs for the exact running release before applying.

## 14. Java Agent Extensions and Custom Instrumentation

When built-in instrumentation does not yet support a custom library or behavior, you can write an extension for the OpenTelemetry Java Agent. Extensions can add instrumentation, configuration, or integration components via the agent's supported extension mechanism.

Extensions must be built against the exact extension API/SPI and version compatible with the agent. Verify:

- Extension API version and agent version.
- Which dependencies are packaged with the extension.
- Which classloader loads the extension and helpers.
- Which packages are instrumented.
- Whether built-in instrumentation already covers the same library.
- Whether helper class visibility or module access is required.
- How the extension is configured and deployed at runtime.

Do not add the entire agent JAR as an application dependency to use an extension. An extension is a separate artifact loaded by the agent through its configuration mechanism. Keep dependencies minimal and avoid bundling duplicate internal agent libraries.

## 15. Classloader Leaks on Application Redeploy

In application servers or environments supporting hot reload, an application's classloader should be garbage-collected after undeploy. If a thread or static registry still holds references to classes from the old deployment, the classloader cannot be reclaimed by the garbage collector.

Common reference-holding sources:

- Threads created by the application that were not stopped.
- ThreadLocals still holding deployment objects.
- Uncanceled scheduled tasks.
- Static singletons or registries storing callbacks from the old classloader.
- Unregistered logging appenders or listeners.
- Unremoved MBeans or service registrations.
- Agent extensions holding caches tied to the application classloader.

Consequences include rising memory usage across redeploys, lingering old classloaders, or memory leak warnings when the server stops the application.

When writing instrumentation or extensions, avoid storing Classes, ClassLoaders, or application objects in long-lived static caches without cleanup mechanisms. Tie the lifecycle of listeners, hooks, and tasks to the corresponding deployment.

## 16. Agent Configuration and Launch Ordering

A minimal startup configuration for Spring Boot:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc

java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar application.jar
~~~

When another agent is required, add agents to the command line in a tested order:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -javaagent:/opt/security/security-agent.jar \
  -jar application.jar
~~~

Useful settings:

| Setting | Purpose |
|---|---|
| OTEL_SERVICE_NAME | Sets service.name for the Resource |
| OTEL_EXPORTER_OTLP_ENDPOINT | Collector or OTLP endpoint address |
| OTEL_EXPORTER_OTLP_PROTOCOL | Selects the appropriate OTLP protocol |
| OTEL_TRACES_SAMPLER | Selects trace sampling strategy |
| OTEL_LOG_LEVEL | Adjusts log level for OpenTelemetry components supporting this setting |
| OTEL_JAVAAGENT_EXTENSIONS | Specifies extension JARs via agent-supported mechanism |
| otel.javaagent.debug | Enables detailed Java Agent diagnostic logs |

Environment variable names and support depend on the agent version. For extension or debug settings, consult documentation for the exact deployed version. Do not put credentials or tokens on the command line if the environment may expose process arguments.

## 17. Diagnosing Classloader and Agent Conflict Errors

When an application fails after adding the Java Agent, collect evidence layer by layer.

### 17.1. Checking Configuration and Versions

Record:

- JDK version and vendor.
- OpenTelemetry Java Agent version.
- Spring Boot and core framework versions.
- Complete list of -javaagent flags in exact order.
- Extension JARs.
- Application server classloader configuration.
- Dependency versions of OpenTelemetry API/SDK and manual instrumentation.

Do not merely check whether the agent file exists; confirm the exact file loaded by the JVM.

### 17.2. Reading Agent Startup Logs

Startup logs verify that the agent initialized, exporters were configured, and which instrumentations were enabled or disabled. Enable debug via the mechanism supported by the agent version to gather details.

If the agent does not appear in logs, check the command line, JAR read permissions, JDK compatibility, and premain errors.

### 17.3. Inspecting Class Loading

On modern JDKs, you can enable class loading logs to see where classes are loaded from and by which classloader:

~~~bash
java -Xlog:class+load=info \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar application.jar
~~~

This log can be very large. Use it in test environments or filter by the package/class under investigation. On older JDKs, verbose class options can provide similar information.

### 17.4. Isolating Agents to Find Interactions

Test sequentially:

1. Run the application with no agents to confirm baseline.
2. Enable only OpenTelemetry Java Agent.
3. Enable only the other agent.
4. Enable both in the first order.
5. Reverse agent order in the test environment.
6. Disable specific instrumentation if an overlap is identified.
7. Compare startup errors, class loading, span counts, and exporter traffic.

Changing one factor at a time isolates the faulty interaction. Do not strip out all agents or dependencies before identifying which component caused the issue.

## 18. Pre-Production Compatibility Testing

A compatibility test should cover both the JVM and telemetry data.

- Launch the application with the exact production JDK, agent, and command line.
- Verify Spring context initialization and core endpoints function.
- Send a request across multiple services and verify trace context.
- Confirm no unintended duplicate SERVER/CLIENT spans appear.
- Check Resource and service.name.
- Confirm logs include trace ID/span ID when inside a span scope.
- Verify metrics are not exported from multiple unintended providers.
- Test classloaders/plugins/deployments if the runtime uses them.
- Perform redeploys if running on an application server and check that old classloaders are released.
- Monitor startup time, CPU, memory, and latency when enabling each agent.

Run smoke tests after every upgrade to JDK, OpenTelemetry Agent, Spring Boot, frameworks, or other agents. Bytecode and classloader issues often surface only in specific version combinations.

## 19. Multi-Agent Operations Checklist

- [ ] Identified all Java Agents loaded in the JVM.
- [ ] Tested -javaagent ordering with exact production versions.
- [ ] Verified OpenTelemetry Agent is compatible with JDK and framework.
- [ ] Understood application, plugin, and application server classloaders.
- [ ] Avoided unintended duplicate API/SDK/instrumentation packaging.
- [ ] Ensured only one auto-instrumentation mechanism owns each library/framework.
- [ ] Custom instrumentation uses a compatible API and does not create an unintended second SDK/exporter.
- [ ] Extensions are built against the matching agent version.
- [ ] Helper classes are visible from target classloaders.
- [ ] Module access is opened only where specifically required.
- [ ] Checked for duplicate spans, metrics, and logs.
- [ ] Threads, listeners, appenders, and caches are cleaned up on undeploy.
- [ ] Startup logs and class loading logs are available for diagnostics.
- [ ] Smoke tests run against the real agent and JDK combination.

## 20. Conclusion

OpenTelemetry Java Agent uses the Java Instrumentation API and classloaders to automatically add telemetry to applications. In JVMs with multiple classloaders, plugins, or application servers, class identity, helper visibility, and module access directly impact whether transformed bytecode links properly.

When multiple Java Agents run together, transformers can modify the same classes or methods; launch order and each agent's assumptions can cause linkage errors or duplicate telemetry. Clearly establish which agent owns auto-instrumentation, use one consistent SDK/exporter pipeline, match extensions to the agent version, and test the JDK/framework/agent combination before production. With deliberate classloader and instrumentation management, the Java Agent can provide observability while keeping Spring Boot applications stable.
