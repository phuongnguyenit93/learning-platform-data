# Distinguishing Changes Requiring a Restart from Changes Supporting Reload

When operating Apache Tomcat, not every configuration change requires restarting the entire process. Some changes only take effect when a web application is reloaded or redeployed; some operations can apply immediately via JMX or the application's dynamic configuration mechanism; whereas changes tied to the JVM and server structure generally require a Tomcat restart.

Properly classifying change scope reduces downtime, avoids unnecessary reloads, and limits the risk of dropping requests or sessions. This lesson distinguishes four operations: runtime update, Context reload, application redeploy, and full Tomcat restart; then provides a decision table and a safe deployment workflow.

## 1. Four Levels of Applying Changes

Before editing configuration, determine which scope the change belongs to.

| Operation | Impact scope | What happens |
|---|---|---|
| **Runtime update** | A running attribute or feature | Change is applied via JMX, admin API, or dynamic config mechanism without stopping Context or JVM |
| **Context reload** | One web application | Tomcat stops and restarts the Context, recreates its classloader, and reinitializes application components |
| **Application redeploy** | One web application and deployment artifact | Tomcat removes the old application and deploys the new WAR/directory or Context descriptor |
| **Tomcat restart** | An entire instance | Stops the Tomcat JVM and launches it again, reloading server configuration, JVM options, and all applications |

### 1.1. Runtime Update

A runtime update is a change applied to a running object without restarting. Examples:

- Changing a logger's log level via JMX or a logging framework API.
- Toggling a feature flag if the application supports reading dynamic configuration.
- Updating certain connection pool attributes when the pool implementation supports runtime changes.
- Reloading TLS configuration of an `SSLHostConfig` via a JMX operation supported by the Tomcat version.

Runtime updates depend on the specific component. An attribute appearing in `server.xml` or being exposed as a JMX attribute does not guarantee it can be safely changed while running. Check documentation for the exact version, Connector type, pool, or logging framework.

A change via JMX usually alters only in-memory state. If you do not update the persistent configuration source, the next restart may revert to the old value.

### 1.2. Context Reload

A Context is a web application deployed in Tomcat. Reloading a Context means stopping that application and starting it again inside the same Tomcat JVM.

During a reload, Tomcat typically:

1. Stops accepting new requests for the Context per lifecycle rules.
2. Invokes application shutdown callbacks and releases resources.
3. Stops servlets, filters, listeners, and related components.
4. Releases the web application's old classloader.
5. Re-reads application configuration and creates a new classloader.
6. Reinitializes application components and returns the Context to serving state.

Connectors, the Engine, and other Contexts in the same instance keep running. However, in-flight requests inside the reloaded application may be disrupted; users may have to retry requests.

Reloading is suitable when re-reading configuration or classes for a single application without restarting all of Tomcat. It remains a disruptive operation for that application itself.

### 1.3. Application Redeploy

Redeploy means deploying the application anew. This process typically removes the old Context and deploys a new artifact or new Context descriptor.

Redeploy is usually needed when replacing:

- A new WAR.
- The application's set of classes or JARs.
- Application directory structure.
- Context descriptor or deployment metadata.
- Files packaged in the artifact that the application reads at initialization.

Reload and redeploy can look similar from a user's perspective because both make the application unavailable briefly. The main difference is the source being reloaded: reload restarts the existing Context; redeploy can swap both the artifact and deployment configuration.

### 1.4. Tomcat Restart

Restart means stopping and starting the Tomcat process again. The entire JVM and container tree are rebuilt.

Restart is usually required when changing:

- JVM, Java runtime, or JVM arguments.
- `CATALINA_HOME` or core Tomcat libraries.
- Server/Service/Connector/Engine/Host-level configuration in `server.xml`.
- Properties read only during the bootstrap phase.
- Startup configuration, environment variables, or paths read by the process only at start.

If multiple applications share one instance, a restart affects all applications in that instance. In a multi-node cluster, disruption can be reduced by restarting nodes one at a time after removing each node from the load balancer.

## 2. At Which Stage Is Configuration Read?

Tomcat does not have a single mechanism that automatically reloads every configuration file. Each configuration type is read at a different time and by a different component.

They can be grouped into three categories:

1. **Bootstrap and JVM:** read when the process launches.
2. **Server and Context configuration:** read when Tomcat builds the container tree or creates a web application.
3. **Application runtime configuration:** managed by the application, libraries, or a configuration service.

~~~mermaid
flowchart TD
    A["Launch JVM process"] --> B["Read Java, JVM options, CATALINA_HOME/BASE"]
    B --> C["Bootstrap Tomcat"]
    C --> D["Read server.xml and create Server/Service/Connector/Engine/Host"]
    D --> E["Deploy Context"]
    E --> F["Read Context descriptor, web.xml, annotations, classes, and JARs"]
    F --> G["Initialize servlets, filters, listeners, and resources"]
    G --> H["Application serves requests"]
    H --> I["Runtime update if component supports it"]
    H --> J["Context reload or redeploy"]
    H --> K["Tomcat restart"]
    I --> H
    J --> E
    K --> A
~~~

This diagram shows conceptually when configuration is read. Exact watcher, deployer, and runtime update capabilities depend on the Tomcat version and instance configuration.

### 2.1. JVM and Bootstrap Configuration

The following are typically determined before or during process launch:

- `JAVA_HOME`, Java executable path, and Java version.
- `JAVA_OPTS`, `CATALINA_OPTS`, and JVM arguments such as `-Xms`, `-Xmx`, GC options.
- System properties passed with `-D`.
- `CATALINA_HOME`, `CATALINA_BASE`, and startup paths.
- Core libraries in `CATALINA_HOME` and the bootstrap classpath.
- Bootstrap configuration such as `catalina.properties`.

If you change `setenv.sh`, `setenv.bat`, or service environment variables, the running process does not automatically pick up the new values. A restart is required for a new JVM to receive those parameters.

### 2.2. Server-Level Configuration

`conf/server.xml` describes the container tree of an instance: Server, Service, Connector, Engine, Host, Realm, Valve, and related components.

Tomcat reads this file when initializing the instance. Therefore, editing `server.xml` on disk does not mean a running Connector or Host changes automatically.

Examples of changes usually requiring restart:

- Changing a Connector's port.
- Adding or removing a Connector.
- Changing `ProtocolHandler`.
- Changing Service or Engine structure.
- Changing Executor configuration used by a Connector.
- Changing Host structure or container components created only at bootstrap.

Some attributes can be updated via JMX or runtime setters in certain versions and components. In those cases, distinguish two things: whether the in-memory value changed, and whether the configuration on disk was updated. If only changed at runtime, the next restart may restore values from `server.xml`.

### 2.3. Default Configuration for Web Applications

Two files commonly seen at the instance level:

- `conf/web.xml`: default deployment descriptor applied as baseline configuration for web applications.
- `conf/context.xml`: default Context configuration used when creating Contexts.

These are inputs to the application creation process. When editing these default files, already-running Contexts do not necessarily re-read them immediately. Affected Contexts must be reloaded or redeployed; with multiple applications, list the affected scope before executing.

How Tomcat detects changes and triggers redeployment depends on `autoDeploy`, Host settings, watched resources, and version. Do not rely on editing a file and waiting without verifying application state.

### 2.4. Per-Context Configuration

An application can have its own Context descriptor, typically placed in the Host configuration directory, e.g.:

~~~text
CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

An application can also package a Context descriptor in `META-INF/context.xml`, depending on the deployment method.

Context attributes are typically read when the Context is created. Changing the descriptor requires recreating or redeploying the Context to ensure it takes effect. If the Host has descriptor watching enabled, Tomcat may automatically redeploy when changes are detected; otherwise, execute it in a controlled manner via admin tools or an appropriate restart.

### 2.5. Configuration Inside the Application

The following belong to the application scope:

- `WEB-INF/web.xml`.
- Servlet/filter/listener annotations.
- `WEB-INF/classes/`.
- `WEB-INF/lib/`.
- Config files read by the application inside `init()` or at startup.
- Framework configuration and resources created during Context initialization.

These components are usually read when the application is deployed or reloaded. If replacing classes or JARs, a reload/redeploy is needed so a new classloader loads the new version. You cannot replace a class already loaded by the JVM and expect the running instance to swap bytecode on its own.

Some frameworks have their own refresh mechanism for beans or configuration. That capability is a feature of the framework and application; it does not mean Tomcat automatically refreshes the entire application context.

## 3. Decision Table: Restart, Reload, or Runtime Update?

The following table is a general operational guide. Always check documentation for the exact Tomcat version and component before applying.

| Change type | Common application method | Scope |
|---|---|---|
| Java runtime or JDK version | Restart process | Entire instance |
| JAVA_OPTS, CATALINA_OPTS, heap, GC | Restart process | Entire instance |
| setenv.sh / setenv.bat | Restart process | Entire instance |
| CATALINA_HOME or Tomcat libraries | Switch installation and restart | Instances using that installation |
| conf/server.xml | Restart, except attributes confirmed to support runtime updates | Entire instance or server component |
| conf/catalina.properties | Restart | Entire instance/classloader |
| conf/logging.properties at bootstrap level | Restart to apply fully; log levels can be changed via JMX if supported | Logger/instance |
| Connector port, ProtocolHandler | Restart is usually the safe option | Connector/instance |
| TLS certificate/keystore | Reload `SSLHostConfig` via JMX if supported by version; otherwise restart per docs | HTTPS Connector/Host |
| conf/web.xml | Reload/redeploy affected Contexts | Multiple applications |
| Default conf/context.xml | Reload/redeploy affected Contexts | Multiple applications |
| Custom Context descriptor | Redeploy or reload Context | Single application |
| WEB-INF/web.xml | Reload/redeploy Context | Single application |
| Servlet/filter/listener class or annotation | Reload/redeploy Context | Single application |
| JAR in WEB-INF/lib | Redeploy/reload Context | Single application |
| File in WEB-INF/classes | Reload/redeploy; automatic only if reload mechanism is configured | Single application |
| New WAR | Redeploy | Single application |
| JSP in exploded deployment | Can be recompiled by Jasper depending on config and operating mode | Single application |
| Static resource in exploded deployment | Can be served from the new file; check caching | Application resources |
| Feature flag via config service | Runtime update if application supports refresh | Application feature |
| Log level of logger supporting JMX/API | Runtime update | Logger |
| Connection pool | Runtime update if pool supports it; otherwise reload Context | Resource/application |
| Config info read only in `init()` | Reload/redeploy Context | Single application |

### 3.1. Why Not Treat the Table as an Absolute Rule?

The same type of change can have different application methods depending on version and configuration. For example:

- A Connector attribute might have a JMX setter, yet changing its value while serving requests still requires impact assessment.
- A pool might allow raising connection limits while running, whereas changing the JDBC driver or DataSource construction may require reloading the Context.
- An application logging file might be auto-watched by its framework, while bootstrap-level JULI configuration is read on a different lifecycle.
- Tomcat might auto-redeploy a WAR when `autoDeploy` is on, yet changes in `server.xml` are not automatically applied.

Without evidence that a component safely supports runtime updates, choose reload/redeploy or restart according to the scope at which the configuration is read.

## 4. Reloading a Context in Tomcat

### 4.1. When Should You Reload?

Reloading is appropriate when:

- Context configuration or application configuration needs to be re-read.
- New servlets, filters, listeners, or classes need to be loaded.
- A DataSource or resource initialized alongside the application needs to be recreated.
- Faulty application state needs to be cleared without restarting the whole instance.
- Applying changes in one web application while other Contexts continue running.

Reloading is inappropriate when changes involve the JVM, `CATALINA_HOME`, `server.xml`, or bootstrap components.

### 4.2. Using Tomcat Manager

If the Manager application is installed and permitted, you can use its admin UI or text API to reload a Context. For example, a text API endpoint looks like:

~~~text
/manager/text/reload?path=/orders
~~~

Here `/orders` is the application's context path. Actual paths depend on deployment; the ROOT application uses an empty context path.

Only operators with appropriate permissions should invoke this action. Do not expose Manager to the Internet; restrict access via an administrative network, authentication, and authorization. Before reloading, ensure the load balancer or gateway can stop routing requests to the application for the required duration.

### 4.3. Reloading via JMX

Tomcat exposes many MBeans for observing and managing the container. Depending on the version, you can invoke operations on the Context MBean or corresponding component to reload the application.

When using JMX:

- Identify the exact MBean and operation in the documentation for the running version.
- Verify the target is the intended Context.
- Protect JMX with authentication, authorization, and an administrative network.
- Record the change and operation result.
- Verify the Context returns to ready state after the operation.

JMX is not a mechanism that automatically persists all changes back to configuration files. If changing a runtime attribute, update the authoritative configuration source so the value is not lost on restart.

### 4.4. reloadable and Automatic Reload

Tomcat has the Context attribute `reloadable`. When enabled, Tomcat monitors changes in certain locations like `WEB-INF/classes` and `WEB-INF/lib`, and reloads the application when relevant changes are detected.

This attribute is helpful in development environments, but can add file-watching overhead and trigger unexpected reloads. In production, it is generally better to deploy versioned artifacts and explicitly control when reload/redeploy happens.

Host's `autoDeploy` and `deployOnStartup` are application deployment mechanisms. They relate to Tomcat discovering WARs, application directories, or Context descriptors; do not confuse them with a mechanism that reloads all Tomcat configuration.

## 5. Changes That Can Be Applied Dynamically

### 5.1. Changing Logging Levels

If the logging backend supports changing log levels at runtime, operators can raise a package from `INFO` to `DEBUG` via JMX or the framework's API without reloading the application.

Illustrative example with hypothetical runtime configuration:

~~~text
com.example.orders = DEBUG
org.apache.catalina = INFO
root logger = WARN
~~~

Logger names and change mechanisms depend on the logging system. Once investigation is complete, restore appropriate log levels to avoid excessive log volume, performance impact, or logging sensitive data.

If you want the log level to persist across restarts, update the configuration file or authoritative logging config system.

### 5.2. Changing Feature Flags and Business Configuration

An application can read feature flags from a database, config server, or configuration management service. If the application has a refresh mechanism, changes can take effect without reloading the Context.

Examples:

- Enabling a feature for a pilot user group.
- Changing a business limit polled periodically.
- Changing a downstream service endpoint if the client supports configuration updates.
- Changing alerting thresholds in a monitoring system.

This capability is designed into the application. If the application only reads a file in `init()` or builds a client once at startup, editing the file or environment variable will not automatically update the running object.

### 5.3. Changing Connection Pool Configuration

Some connection pools provide MBeans or APIs to adjust attributes such as active connection limits, idle connections, or wait timeouts while running.

Before changing, check:

- Pool implementation and version.
- Whether the attribute supports a runtime setter.
- Whether the new value takes effect immediately or only for newly created connections.
- Whether old connections need to be closed.
- Database load and total connection limits across the entire system.

If changing the driver, connection URL, credentials, factory, or DataSource structure, the resource usually needs to be recreated; reloading the Context is the clearer approach.

### 5.4. Reloading TLS Certificates

Some Tomcat versions provide JMX operations to reload a Connector's `SSLHostConfig` settings, such as `reloadSslHostConfig` or operations to reload SSL host configs. Exact capabilities depend on version and Connector.

General workflow:

1. Install the new certificate and private key/keystore in the right path, permissions, and format.
2. Verify the certificate chain, hostname, expiration, and keystore configuration.
3. Run the reload operation supported by the version or restart per documentation.
4. Test the handshake from a client and inspect the actual certificate presented by the server.
5. Monitor TLS logs and retain a rollback option to the previous certificate.

Merely replacing the keystore file on disk does not guarantee the running Connector will automatically re-read it. Do not pass private keys or keystore passwords into logs or shell commands that are easily recorded.

## 6. JSPs and Static Resources: Easily Confused Cases

### 6.1. JSPs in Exploded Deployment

JSPs are translated by Jasper into Java servlets and compiled. In development environments, Jasper can check timestamps and recompile JSPs when files change, depending on settings like development mode and checking intervals.

This does not mean every change in the application is automatically reloaded. Changing Java classes, JARs, or deployment descriptors still requires an appropriate reload/redeploy mechanism.

In production, use a controlled build and release process; JSPs can be precompiled if required by the workflow.

### 6.2. Static Resources in Unpacked Directories

With exploded deployment, CSS, JavaScript, or image files may be read from the filesystem. File edits may appear on subsequent requests if Tomcat and caches are not holding stale versions.

Check all caching layers:

- Tomcat's resource cache.
- Reverse proxy or CDN caches.
- Browser cache.
- Cache versioning in URLs or filenames.

For applications packaged as WARs, editing contents directly inside the WAR file is not a safe deployment practice. Build a new artifact and redeploy.

## 7. Sessions, In-Flight Requests, and Reload Impact

Reload/redeploy is a user-impacting operation. Before executing, understand the risks:

- In-flight requests may fail or be aborted.
- WebSocket connections or async tasks tied to the Context may be closed.
- Sessions may be lost or restored depending on the Manager, persistence/replication settings, and serializability of session data.
- Non-serializable objects in sessions may not survive shutdown or redeploy.
- Threads, executors, or connections created by the application and not properly released can pin the old classloader and cause memory leaks.

Never assume a Context reload always preserves sessions. Design the application so sessions can be recovered or users can re-authenticate if needed.

In multi-node systems:

1. Remove the node undergoing change from the load balancer or mark it not to accept new requests.
2. Wait for in-flight requests to finish within the configured drain window.
3. Reload/redeploy or restart the node.
4. Check health endpoints, logs, and downstream connections.
5. Return the node to the load balancer.
6. Repeat for the next node.

If there is only a single instance, choose a maintenance window and communicate proportionally to the impact.

## 8. Decision Workflow Before Applying a Change

A short workflow prevents most mistakes caused by choosing the wrong operation.

### Step 1: Identify the Configuration Source

Note where the change lives:

- JVM/service environment.
- `CATALINA_HOME`.
- `CATALINA_BASE/conf/server.xml`.
- Default configuration in `conf`.
- Context descriptor.
- Files or artifacts inside the application.
- Dynamic configuration of a framework or config service.
- JMX attribute or operation.

Do not rely on filename alone. Know which component reads that file and when it reads it.

### Step 2: Determine Read Timing and Scope

Ask yourself:

- Is the value read only at JVM start?
- Is the value read when Tomcat creates the Server or Connector?
- Is the value read when the Context deploys?
- Does the application have its own refresh mechanism?
- Is there an MBean or API documented to support runtime updates?

If unclear, check documentation for the exact version or test in a staging environment.

### Step 3: Choose the Smallest Safely Applicable Operation

- Runtime update if explicitly supported and tested.
- Context reload if only one application needs to reload configuration/classes.
- Redeploy if the artifact or deployment metadata changed.
- Restart if the change involves the JVM, bootstrap, or Server structure.

Choosing a smaller operation reduces blast radius, but never sacrifice consistency or rollback capability.

### Step 4: Prepare and Execute

Before making the change:

- Save the current configuration and artifact version.
- Validate configuration syntax; `configtest` helps catch several issues in Tomcat configuration.
- Record health checks, logs, and baseline metrics.
- Define traffic draining and the deployment window.
- Prepare the corresponding rollback action.

Target the exact Context, Connector, or instance identified. Avoid restarting an entire cluster when only one application on one node needs an update.

### Step 5: Verify After the Change

Do not stop merely because the reload or restart command returned success. Check:

1. The process and Connectors are active.
2. The Context is in ready state.
3. Health endpoints return expected results.
4. Logs contain no deployment, classloading, or resource initialization errors.
5. Real requests hit the right application version.
6. TLS certificates, loggers, pools, or runtime attributes reflect the new values.
7. Latency, error rates, CPU, heap, and connection pools have not degraded.

If verification fails, halt the rollout and execute the planned rollback.

## 9. Real-World Scenarios

### Scenario A: Changing HTTP Port from 8080 to 8081

The change is in `conf/server.xml`, Connector `port` attribute.

- The file is read when Tomcat initializes the Connector.
- Editing the file does not automatically move the listening socket to the new port.
- Requires restarting the instance or using a Connector replacement mechanism supported and tested for your version.
- After restarting, verify the new port, firewall, reverse proxy, and health checks.

### Scenario B: Fixing a Servlet Class in the orders Application

The change is in `WEB-INF/classes`.

- Classes already loaded in the old classloader are not automatically replaced by new class files.
- Requires reloading or redeploying the `orders` Context.
- Other Contexts in the same Tomcat do not need restarting if unaffected.
- Verify the new class is loaded, requests return the updated behavior, and logs show no linkage errors.

### Scenario C: Changing Log Level of a Business Package

If the logging framework supports changing logger levels at runtime:

- Use JMX or the framework's admin API.
- No need to reload the Context or restart Tomcat.
- Update the source configuration so the value persists across restarts.
- Reset the log level once investigation finishes.

### Scenario D: Increasing Heap from 1 GB to 2 GB

The change is in JVM options, such as `-Xmx`.

- An already-running JVM cannot adopt a new maximum heap size simply by editing `setenv.sh`.
- Requires restarting the Tomcat process.
- Check host RAM, native memory, instance count, GC pauses, and startup stability after the change.
- If running multiple nodes, restart them one by one.

### Scenario E: Updating an HTTPS Keystore

Replacing the keystore file does not guarantee the running Connector automatically reads the new contents.

- Check whether your version and Connector support reloading `SSLHostConfig` via JMX.
- If yes, execute reload per documentation and verify the certificate via TLS handshake.
- If not, schedule an appropriate restart.
- Keep the old certificate for rollback in case handshake or chain validation fails.

### Scenario F: Modifying Default conf/web.xml

This file affects baseline configuration across multiple web applications.

- Running Contexts do not necessarily re-read it automatically.
- Identify affected applications.
- Reload/redeploy those Contexts or restart the instance if the change is broad and process dictates.
- Verify servlets, filters, and security constraints after applying.

## 10. Common Operational Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Edited server.xml but port did not change | Not restarted yet or attribute does not support runtime update | Verify active config and restart as planned |
| Reloaded Context but old classes still run | Reloaded wrong Context, old artifact, or old classloader retained | Verify Context path, WAR, and deploy logs |
| Edited setenv.sh but heap did not change | Running JVM does not re-read startup variables | Restart and inspect new JVM command line |
| Changed log level but reverted after restart | Only updated runtime state without updating source config | Update authoritative file or config service |
| New keystore deployed but clients see old certificate | Connector has not reloaded `SSLHostConfig` or reloaded wrong Host | Check MBean, SNI/Host, and actual certificate |
| autoDeploy enabled but change not picked up | Change is outside watched resources or deployer did not detect it | Check Host config, `autoDeploy`, watched resources, and logs |
| Continuous reloads spike CPU | `reloadable` or watchers triggering too frequently | Disable unneeded watchers, use controlled deploys |
| Application throws class errors after reload | Incompatible dependencies or old classloader retained | Check JARs, threads, `ThreadLocal`, and unclosed resources |
| Sessions lost after deploy | Session persistence/replication not configured or attributes non-serializable | Design independent sessions and test rollout procedure |

## 11. Lab: Comparing Restart and Reload

The objective is to observe the difference between JVM changes, Context changes, and runtime changes.

### Step 1: Prepare the Application

Deploy a test application having:

- A `/health` endpoint returning the application version.
- A servlet logging in `init()` and `destroy()`.
- A feature flag read at application initialization.
- A logger whose level can be adjusted via the framework if supported.

Record startup timestamp, Context state, heap, and initial response.

### Step 2: Change Application Configuration

Change the feature flag in the file the application reads only at initialization.

- Call the endpoint before reload and record the response.
- Reload the Context.
- Call the endpoint after reload.
- Compare `init()`/`destroy()` logs and responses.

Expected result: the Context restarts and reads the new value; other Contexts continue serving.

### Step 3: Try a Runtime Update

If the application has an API to refresh the feature flag, change the value through that API.

- Call the endpoint before and after the change.
- Do not reload the Context.
- Check when the application picks up the new value.

Expected result: the value changes per the refresh mechanism implemented by the application. If the application has no such mechanism, editing a file does not automatically trigger a runtime update.

### Step 4: Try Changing a JVM Option

Change `-Xmx` in the lab environment's startup configuration.

- Record current max heap.
- Edit only the JVM option file and check the running process: the value has not changed.
- Restart Tomcat.
- Check max heap of the new JVM.

Expected result: the change takes effect only after creating a new JVM.

### Step 5: Record Results

Create a table for each change:

| Change | Mechanism used | Disruption scope | Verification result |
|---|---|---|---|
| Feature flag via API | Runtime update | No Context stop | New value is read |
| Application config file | Context reload | Single Context | `init()` runs again |
| JVM heap option | Tomcat restart | Entire instance | New JVM has new max heap |

Do not run experiments in production or use real data in the lab.

## 12. Learning Outcomes

After completing this lesson, learners should be able to:

- Distinguish runtime update, Context reload, application redeploy, and Tomcat restart.
- Determine whether a configuration file is read during JVM bootstrap, server startup, or Context deployment.
- Identify changes belonging to the JVM, `server.xml`, Context descriptors, and the application.
- Know when JMX, Manager, or application refresh mechanisms can be used.
- Understand the limits of `autoDeploy`, `reloadable`, and watched resources.
- Assess impacts on in-flight requests, sessions, WebSockets, and resources.
- Plan execution, verification, and rollback of changes in an instance or cluster.

The operational principle is to identify the component reading the configuration, when it reads it, and the blast radius before choosing an operation. When a change is documented as supporting runtime updates, check both in-memory state and the persistent configuration source. For changes requiring reload or restart, proactively drain traffic, verify health afterward, and preserve rollback capability.
