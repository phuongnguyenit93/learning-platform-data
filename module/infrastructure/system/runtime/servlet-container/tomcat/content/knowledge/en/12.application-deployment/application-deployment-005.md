# How Do Deploy, Undeploy, Reload, and Redeploy Differ?

In Apache Tomcat, deploy, undeploy, reload, and redeploy are web application lifecycle management operations, yet they do not perform the same task. **Deploy** introduces an application into Tomcat to create and start a Context; **undeploy** removes an application from the instance; **reload** stops and reinitializes the same already-deployed application; while **redeploy** typically refers to replacing an artifact version or deployment configuration, essentially removing the old version and deploying the new one.

Additionally, Tomcat Manager provides `start` and `stop` operations: they change the running state of an already-deployed Context without necessarily deleting its definition or artifact. Understanding these operations helps select the right release strategy, minimize downtime, manage sessions and classloaders properly, and avoid confusing restarting an application with replacing a version.

## 1. Quick comparison of operations

| Operation | What happens? | Artifact and deployment configuration | When to use? |
|---|---|---|---|
| Deploy | Tomcat registers the Context, loads configuration, initializes components, and puts the app into running state if deploy succeeds | Uses the specified WAR, application directory, or Context descriptor | First-time installation or adding a new Context |
| Start | Starts a Context that is already deployed but currently stopped | Keeps the existing deployed artifact and configuration | Re-enabling an application after a stop |
| Stop | Stops a running Context and releases resources per the app lifecycle | Preserves the deployment definition and artifact so it can be started again | Temporarily pausing service without removing the application |
| Reload | Stops and reinitializes the same Context from existing config/artifact | Typically does not replace the WAR or deployment descriptor | Refreshing the app after changes needing class/config reload or resetting runtime state |
| Undeploy | Stops and removes the Context from the Host/instance | May delete artifacts under `appBase` depending on mechanism and deploy source; verify before running | Removing an application from Tomcat |
| Redeploy | Replaces the deployed application version, typically by undeploying the old version and deploying the new one | Replaces the WAR/directory or deployment descriptor | Releasing a new version |

`Redeploy` is a term for a release workflow rather than always being a standalone command with identical semantics across all tools. Tomcat Manager supports update deployments via the `update=true` parameter in certain deploy commands; pipelines may also replace a WAR and let the Host auto-detect it. Know the exact steps your chosen tool performs.

## 2. Context is the unit of application management in Tomcat

Tomcat manages each web application through a `Context`. A Context represents the application under a Host and has its own context path. Example:

```text
https://example.com/orders/       -> Context path /orders
https://example.com/catalog/      -> Context path /catalog
https://example.com/              -> Empty context path (ROOT application)
```

A Context is created from a WAR, an unpacked application directory, or a Context descriptor according to Tomcat's deployment mechanism. Throughout its lifecycle, the Context manages Servlets, Filters, Listeners, classloaders, the session manager, and application-bound resources.

```mermaid
flowchart TD
    HOST[Tomcat Host] --> CONTEXT[Context /orders]
    CONTEXT --> CONFIG[Context descriptor and web.xml]
    CONTEXT --> CLASSLOADER[Web application classloader]
    CONTEXT --> COMPONENTS[Servlets, Filters, Listeners]
    CONTEXT --> RESOURCES[JNDI resources, sessions, and app resources]
    CONTEXT --> STATE[Started / Stopped]
```

Deploy, start, stop, reload, and undeploy operations act directly on a Context. Restarting all of Tomcat has a broader impact: every Service, Host, and Context in the instance is affected.

## 3. Deploy: introducing an application into Tomcat

Deploy is the process where Tomcat receives an application definition and creates the corresponding Context. Depending on the deployment method, the input can be:

- A WAR file, such as `orders.war`.
- An unpacked application directory, such as `webapps/orders/`.
- A standalone Context descriptor, such as `conf/Catalina/localhost/orders.xml`, referencing a `docBase`.
- An artifact pushed via Tomcat Manager or deployment automation.

During deployment, Tomcat reads the deployment descriptor, creates the Context, builds the classloader, initializes resources, registers Servlets/Filters/Listeners, and runs startup steps. If there is a configuration error, missing class, missing file permission, or `ServletContextListener` failure, the Context may fail to start.

Example `appBase` structure:

```text
$CATALINA_BASE/webapps/
├── orders.war
├── catalog.war
└── ROOT.war
```

Under default deployment rules, `orders.war` typically creates Context `/orders`, `catalog.war` creates `/catalog`, and `ROOT.war` creates an application at the empty context path. Naming and mapping can be controlled via Context descriptors or specific deployment mechanisms.

A successful deployment must be verified via Context status, logs, and health endpoints. Simply seeing a WAR appear in `webapps` does not prove the application started successfully.

## 4. Start and stop: changing running state without removing the artifact

`stop` instructs Tomcat to stop a running Context. Application components go through the stop lifecycle: Servlets may receive `destroy()`, listeners receive context destruction events, and resources are released per implementation and configuration. The Context remains in the deployment configuration so it can be `start`ed again.

`start` restarts a deployed Context that is currently in the stopped state. Tomcat reloads application components according to the Context lifecycle. Depending on state and implementation, the application's classloader/resources are recreated when the Context starts.

These two operations are useful for temporarily pausing an application or bringing it back after maintenance. They do not mean replacing a WAR with a new version. If the WAR on disk has changed while the Context is already deployed, a simple `start` is not a guaranteed way for Tomcat to load the new artifact; use an appropriate reload/redeploy workflow and verify which artifact source is being used.

## 5. Reload: reinitializing the same deployed application

Reload is the process of stopping and reinitializing an existing Context, typically using the same deployment definition and artifact. Tomcat shuts down the application's runtime components and starts the Context again. This can recreate Servlet instances, Filters, Listeners, the application classloader, connection pools, and application-initialized resources.

Reload is typically suitable when:

- The application needs to reload state or configuration read only at startup.
- Runtime resources need to be freed or the application classloader recreated.
- You want to restart a single Context without restarting all of Tomcat.
- Content changes require the Context to be reloaded according to the deployment workflow.

Reload is not synonymous with updating to a new WAR version. If the artifact on disk has not changed, reload usually restarts the same version. If the WAR has been replaced, the outcome depends on the deployment mechanism, file descriptors, `autoDeploy`, and how Tomcat manages `docBase`; when releasing a new version, execute an explicit redeploy workflow rather than relying on reload.

### 5.1. Reload is not the same as restarting all of Tomcat

Reloading a Context limits the scope to that application and its direct resources. Restarting Tomcat stops and starts the entire instance, affecting all applications across all Hosts of that instance.

| Criterion | Reloading a Context | Restarting a Tomcat instance |
|---|---|---|
| Scope | One web application | All Contexts in the instance |
| Connectors | Normally continue operating | Stop and restart per instance lifecycle |
| Other applications | Typically continue serving | Disrupted during the restart |
| Instance-level server configuration | Not the target of a Context reload | Reloaded when Tomcat starts |
| Operational impact | Smaller if applications are independent | Broader; requires instance-wide planning |

If `server.xml`, Connectors, Services, or Engine/Host structures change, reloading a Context is no substitute for applying instance-level configuration. Identify which configuration changes require a Tomcat restart.

## 6. Undeploy: removing an application from Tomcat

Undeploy stops and removes the Context from the Host. After this operation, Tomcat no longer serves the application at that context path. Runtime resources of the application are released according to the stop lifecycle.

Undeploy does not mean deleting all business data of the application. Distinguish:

- **Deployment artifact:** WAR, application directory, or Context descriptor.
- **Runtime state:** Servlet instances, classloader, threads, connection pools, in-memory sessions.
- **Persistent data:** databases, object storage, uploaded files, and business data outside the artifact.

With Tomcat Manager, whether the WAR or directory is deleted depends on how the application was deployed and the `docBase` location. For artifacts inside `appBase`, Manager may delete related artifacts as part of undeploy; for external `docBase`s or special configurations, do not assume source files will be removed. Check the exact Tomcat version and deployment method before running it.

Before undeploying, verify the application is no longer receiving traffic, in-flight requests have drained, data to retain lies outside the artifact directory, and a backup/recovery option exists if needed. Never use undeploy to clean up a business data directory without verifying the exact paths affected.

## 7. Redeploy: replacing an application version

Redeploy typically consists of these steps:

1. Prepare the new-version WAR or directory.
2. Verify the artifact, checksum, configuration, and Java/Servlet API compatibility.
3. Take the old version out of service or perform an update using a supported mechanism.
4. Replace the artifact or Context descriptor.
5. Deploy the new version and start the Context.
6. Check logs, health endpoints, and critical business flows.
7. Route traffic back to the new application.
8. Retain the old artifact for rollback per release policy.

Redeploy can cause downtime if there is only one instance and traffic hits the Context being replaced. For production, combine rolling deployments, blue-green deployments, or multiple Tomcat instances behind a load balancer to minimize downtime.

### 7.1. Redeploy is not just overwriting a WAR

Overwriting a WAR currently in use by Tomcat can cause race conditions: Tomcat or a watcher may read the file mid-write, the OS may hold file locks, or the artifact may be incomplete. Different filesystems and Windows also exhibit distinct file-locking behaviors.

Upload to a staging directory, verify the checksum, and move the complete artifact into the deploy location using an appropriate rename on the same filesystem if supported. For complex pipelines, use versioned directories/names or platform deployment mechanisms so Tomcat only sees complete artifacts.

## 8. Tomcat Manager: Context management commands

Tomcat Manager provides an HTML interface and a text API. The text API suits scripts or CI/CD; the account calling the API typically needs the `manager-script` role. Never grant broader administrative roles than the task requires, and restrict Manager to administrative networks.

Common text commands:

| Command | Purpose | Key parameters |
|---|---|---|
| `/manager/text/list` | Lists Contexts and statuses | No `path` needed |
| `/manager/text/deploy` | Deploys a new Context or updates per parameters | `path`, `war`, or upload body; optionally `update=true` |
| `/manager/text/undeploy` | Removes a Context | `path` |
| `/manager/text/reload` | Reloads a deployed Context | `path` |
| `/manager/text/start` | Starts a stopped Context | `path` |
| `/manager/text/stop` | Stops a running Context | `path` |

Example listing Contexts:

```bash
curl --fail --user "$TOMCAT_USER:$TOMCAT_PASSWORD" \
  "https://tomcat-admin.example.internal/manager/text/list"
```

Example reloading the `/orders` application:

```bash
curl --fail --user "$TOMCAT_USER:$TOMCAT_PASSWORD" \
  "https://tomcat-admin.example.internal/manager/text/reload?path=/orders"
```

Example stopping and starting a Context:

```bash
curl --fail --user "$TOMCAT_USER:$TOMCAT_PASSWORD" \
  "https://tomcat-admin.example.internal/manager/text/stop?path=/orders"

curl --fail --user "$TOMCAT_USER:$TOMCAT_PASSWORD" \
  "https://tomcat-admin.example.internal/manager/text/start?path=/orders"
```

Example deploying a WAR already on the Tomcat machine's filesystem:

```bash
curl --fail --user "$TOMCAT_USER:$TOMCAT_PASSWORD" \
  "https://tomcat-admin.example.internal/manager/text/deploy?path=/orders&war=file:/srv/releases/orders.war"
```

When uploading a WAR from the pipeline machine, the Tomcat Manager text API supports a PUT request with the WAR payload:

```bash
curl --fail --user "$TOMCAT_USER:$TOMCAT_PASSWORD" \
  --upload-file build/libs/orders.war \
  "https://tomcat-admin.example.internal/manager/text/deploy?path=/orders&update=true"
```

These commands are examples for the Manager text API; verify syntax and behavior for your exact Tomcat version. Environment variables `TOMCAT_USER` and `TOMCAT_PASSWORD` must be supplied securely by a CI/CD secret store—never hardcode passwords in scripts or logs. Do not expose Manager to the Internet; use HTTPS and restrict administrative IPs/networks.

## 9. `deployOnStartup` and `autoDeploy`

A Tomcat Host has attributes determining when applications are discovered and deployed:

- `deployOnStartup`: the Host deploys applications found in `appBase` on startup.
- `autoDeploy`: the Host monitors changes and deploys applications while Tomcat is running per Host deployment rules.
- `unpackWARs`: determines whether WARs are unpacked into application directories.

Example:

```xml
<Host name="localhost"
      appBase="webapps"
      deployOnStartup="true"
      autoDeploy="true"
      unpackWARs="true" />
```

When `autoDeploy` is enabled, adding, modifying, or deleting an artifact in `appBase` can trigger deploy, reload, or undeploy depending on the change and current state. Therefore, never copy a partial WAR directly into a directory watched by the scanner. Stage the complete artifact and move it into `appBase` safely.

`deployOnStartup` and `autoDeploy` are not the same thing: one governs deployment when the Host starts, while the other governs change monitoring while Tomcat is running. In production, enabling or disabling them must match the release workflow to avoid unplanned automatic deployments.

## 10. `reloadable` and reloading on class changes

A Context has a `reloadable` attribute allowing Tomcat to watch for changes in `WEB-INF/classes` and `WEB-INF/lib`, then reload the application when changes are detected under supported mechanisms. This feature is useful in development, but should generally be disabled in production because filesystem monitoring adds overhead and can trigger reloads outside planned deployment windows.

Configuration example:

```xml
<Context reloadable="false" />
```

`reloadable="false"` is a common choice in production when the pipeline controls releases. However, disabling `reloadable` does not prevent other deploy/redeploy mechanisms such as Manager, `autoDeploy`, or restarts. Nor is `reloadable` required to invoke a reload command via Manager; they are separate mechanisms.

## 11. What happens to the classloader and resources?

When a Context is deployed or reloaded, Tomcat creates and manages a web application classloader to load classes in `WEB-INF/classes` and libraries in `WEB-INF/lib`. When the Context stops, application components are invoked through their lifecycle callbacks; Tomcat attempts to release the application's classloader and resources.

If the application spawns its own threads, registers JDBC drivers, keeps Timers, executors, `ThreadLocal`s, or callbacks in a component outliving the Context, those references can pin the old classloader after reload/undeploy. The result is memory leaks, thread leaks, or errors after repeated redeployments of the same application.

Applications must:

- Shut down application-created executors, schedulers, and threads in lifecycle callbacks.
- Close application-owned datasources/clients/resources; do not close container-managed resources unless conforming to contract.
- Unregister globally registered listeners, hooks, or callbacks.
- Clear `ThreadLocal`/MDC in `finally` blocks and never let container worker threads retain objects from the old classloader.
- Avoid holding static references to application classes or objects in server-level libraries.

One successful Context-level reload does not prove there are no classloader leaks. Monitor Tomcat logs, thread counts, heap usage, and repeated redeploys in long-running environments.

## 12. Sessions and user state during reload/redeploy

`HttpSession` can be stored in Context memory, persisted, or shared via clustering/external stores depending on configuration. Reload or redeploy can lose sessions if they are not saved and restored by the active mechanism.

Do not promise sessions are always preserved across reloads. Behavior depends on:

- The active Session Manager.
- Persistence configuration and serializability of session attributes.
- Session replication or external session store.
- Context path, application name, and version transition method.
- Tomcat version and exact deployment workflow.

Objects stored in sessions must be compatible with serialization if the system uses a persistence/replication mechanism requiring it. Never store objects tied to classloaders or runtime resources directly in sessions if they cannot be safely restored.

To reduce user impact:

- Store critical business state in a database or persistent storage, not solely in the session.
- Use an external session store or replication when continuity across multiple instances is required.
- Use sticky sessions only where appropriate and understand they do not replace persistence/replication.
- Design clients to re-authenticate or recover actions after session expiration.
- Test reload/redeploy against the exact Manager/Session Manager running in production.

## 13. Context path, docBase, and artifact names

The Context path is the URL path used to route requests to an application. `docBase` specifies the location of the WAR or application directory. The two concepts are related but distinct.

Example Context descriptor:

```xml
<Context docBase="/srv/releases/orders" />
```

If the Context descriptor resides in the Host configuration directory following Tomcat naming rules, the filename usually determines the context path. For example, `orders.xml` corresponds to Context `/orders`; `ROOT.xml` corresponds to the empty context path. Do not arbitrarily set `path` inside the descriptor when the deployment mechanism already derives the path from file location/name, as behavior may differ from expectations.

For WARs in `appBase`, the WAR filename usually determines the context path. Renaming a WAR can accidentally create a new Context instead of updating the old one. Pipelines must keep names/context paths stable or explicitly update Context descriptors.

Tomcat also supports parallel deployment using WARs with a version suffix, such as:

```text
webapps/
├── orders##001.war
└── orders##002.war
```

Parallel deployment allows multiple versions to coexist under one context path to transition requests/sessions according to Tomcat's mechanism. This is a Tomcat-specific feature requiring designed procedures to retire old versions, verify sessions, and perform cleanup. Do not use version suffixes without understanding how the Host selects application versions for new requests.

## 14. Choosing the right operation for the situation

| Situation | Appropriate operation | Reason |
|---|---|---|
| Installing an application for the first time | Deploy | No Context exists in the Host yet |
| Context is deployed but stopped | Start | Only needs to start the Context again |
| Want to pause an application while keeping config | Stop | No need to remove the artifact |
| Need to reinitialize the same artifact | Reload | Stops and starts the same Context |
| Releasing a new WAR version | Redeploy or deploy update per tooling | Need to replace the artifact and load the new version |
| Removing an application from the instance | Undeploy | Removes the Context from the Host |
| Changing a Connector or `server.xml` | Restart Tomcat as required by config | Instance-level config, not Context-level |
| Changing static files served directly | Check deploy/cache mechanism; reload may be unnecessary if read directly | Verify caching and resource handling before reloading |
| Modifying classes in `WEB-INF/classes` in production | Controlled redeploy | Artifacts should be treated as immutable after release |

Do not treat reload as a cure-all. If errors stem from Connector-level configuration, an unavailable database, permissions, or external dependencies, reloading may not fix the root cause and adds unnecessary disruption.

## 15. Controlled redeploy workflow

A baseline production workflow for a WAR application:

1. **Build:** create the WAR from an identified commit/version and record the build ID.
2. **Validate:** run tests, verify dependencies, and confirm Java/Servlet/Tomcat compatibility.
3. **Stage:** transfer the WAR to a staging directory, verify checksum and permissions.
4. **Drain:** remove the instance from the load balancer or mark readiness false; wait for in-flight requests per policy.
5. **Deploy:** replace the artifact via the chosen mechanism, such as Manager update or rolling out a new instance.
6. **Start:** ensure the new Context reaches the running state.
7. **Verify:** inspect logs, verify Context status, health endpoints, database/JNDI, and critical business flows.
8. **Route:** return the new instance to the traffic pool once readiness passes.
9. **Observe:** monitor error rates, latency, JVM, sessions, and dependencies post-release.
10. **Rollback:** if errors exceed thresholds, redeploy the prior artifact or shift traffic back to the old instance.

With multiple instances, update in small batches to preserve serving capacity. With blue-green, deploy the new version on a separate pool, verify, then switch traffic; if issues arise, shift traffic back to the old pool. With rolling deployment, drain and replace only a subset of instances at a time to avoid dropping capacity too low.

## 16. Rollback and data compatibility

Rolling back an artifact does not automatically roll back database data. If the new version ran a migration altering the schema or writing data in a new format, the old version may fail to read that data.

For safe rollbacks:

- Retain the previous-version artifact and matching configuration.
- Use backward-compatible migrations whenever possible, such as expand-and-contract.
- Never delete user data when undeploying an application.
- Store session/queue/job state where recovery policies are explicit.
- Define rollback criteria upfront: error rate, latency, health checks, business errors, or migration failures.
- Test both new deployments and rollbacks in staging.

If a migration breaks compatibility, rolling back code may make the system worse. In that case, execute a recovery migration or forward fix according to the data plan rather than merely copying the old WAR back.

## 17. Common errors and investigation steps

| Symptom | Possible cause | What to check |
|---|---|---|
| Deploy reports Context failed to start | `web.xml` error, missing class, dependency conflict, or listener init failure | Read Catalina/Host/Context logs and the first stack trace |
| WAR is in `webapps` but app is not running | `deployOnStartup`/`autoDeploy` disabled, wrong `appBase`, file permissions, or deploy error | Check Host config, file permissions, and Manager list |
| Old code still runs after reload | Artifact not replaced, Context uses different `docBase`, or stale cache/resource | Verify `docBase`, WAR checksum, classloader, and deploy logs |
| Redeploy created a different Context path | WAR filename or Context descriptor changed | Check artifact name, context path, and Host deployment rules |
| Files remain after undeploy | Artifact resides outside `appBase` or deployment method does not manage source files | Check `docBase`, Context descriptor, and artifact cleanup policy |
| Cannot delete/replace WAR on Windows | File handle or process still locking the archive | Verify Context is stopped, processes, antivirus, and file locks |
| Sessions lost after reload | Session Manager lacks persistence/replication or attributes are not serializable | Check Manager, session persistence, and serialization logs |
| Tomcat heap grows across repeated reloads | Thread/resource/classloader leaks | Check threads, `ThreadLocal`s, executors, JDBC drivers, and heap dumps |
| `autoDeploy` deployed an incomplete file | Pipeline copied WAR directly into `appBase` | Use staging and promote complete artifact safely |
| New app runs but database errors occur | Wrong JNDI/env/secrets or incompatible schema | Check resource bindings, credentials, migrations, and health checks |

When investigating, record operation timestamps, context path, artifact checksum, Context state before/after, deployment logs, and request IDs. Do not rely solely on an `OK` message from Manager; verify the application actually serves the right version.

## 18. Pre- and post-operation checklist

### Before deploy or redeploy

- Correct `CATALINA_BASE`, Host, and context path.
- Artifact has verified version, checksum, and build source.
- Java, Servlet API, and Tomcat compatibility confirmed.
- Read permission on WAR, unpack permission into `appBase`, and write permissions on `work`/`temp`/`logs` are correct.
- JNDI, secrets, environment, and TLS configurations are ready.
- Health checks and rollback artifact are prepared.
- Traffic drained if the operation may cause disruption.

### Before reload or undeploy

- Identified the exact Context to act upon.
- In-flight requests drained or covered by appropriate timeouts.
- Business data does not depend solely on Context memory.
- Evaluated sessions, async tasks, background workers, and connection pools.
- Explicitly identified which artifacts and Context descriptors to keep or delete.

### After the operation

- Manager list shows the Context in the expected state.
- Logs show no deploy/startup errors or resource binding failures.
- Health endpoints and critical business flows work.
- Application version endpoint matches the expected build ID.
- Latency, error rate, JVM, and dependencies are stable.
- Old artifacts are cleaned up only after the rollback window closes.

## 19. Knowledge self-check

1. How does `deploy` differ from `start`?
2. Does `stop` delete the WAR or Context descriptor?
3. Why is `reload` not synonymous with redeploying a new version?
4. Does `undeploy` always delete every data file the application ever used?
5. How do `autoDeploy` and `deployOnStartup` differ?
6. Why should you not copy a WAR piecemeal directly into `appBase` when `autoDeploy=true`?
7. Does reload/redeploy guarantee preserving `HttpSession`? What factors determine this?
8. Why must threads, `ThreadLocal`s, and executors be cleaned up when a Context reloads or undeploys?
9. When do you need to restart all of Tomcat instead of reloading a Context?
10. Design a redeploy and rollback workflow for two Tomcat instances behind a load balancer.

## 20. Conclusion

Deploy creates a Context from a WAR, directory, or Context descriptor; start and stop alter a Context's running state; reload reinitializes the same already-deployed application; undeploy removes a Context from Tomcat; and redeploy replaces the artifact version or deployment configuration. Choosing the right operation limits disruption scope and prevents unexpected data loss. In production, treat artifacts as immutable, use staging and drain/verify workflows, monitor sessions and classloaders, maintain rollback capability, and always verify which build is actually being served after every release.
