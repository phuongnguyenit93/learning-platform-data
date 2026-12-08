# Running in Foreground to Verify the First Startup

The first startup of Apache Tomcat should be performed in foreground mode so operators can directly observe the initialization sequence. When launched with the `run` command, the Tomcat process stays attached to the current terminal; startup messages, warnings, and errors appear immediately on screen. This mode helps verify the JDK, configurations, network ports, permissions, and application loading before switching to background execution or handing over to a system service manager.

Within the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module, startup operations sit in the context of running a real servlet container: Connector configuration, servlet lifecycle, classloaders, WAR deployment, sessions, JNDI, TLS, logging, monitoring, and production troubleshooting. This lesson focuses on a controlled initial startup, interpreting its output, and isolating faults when Tomcat is not yet ready.

## 1. Why Run in Foreground the First Time?

Running in foreground keeps the process inside the terminal so operators see the initialization order. As Tomcat starts, the JVM launches, `Server` configuration is parsed, `Service` and `Connector` components initialize, and `Engine`, `Host`, `Context`, and web applications load. If a step fails, the error message usually appears right around the point of failure.

Foreground mode offers practical benefits:

- **Immediate visibility:** see Tomcat version, JVM, OS details, and Connectors beginning to listen.
- **Configuration error detection:** XML errors, invalid attributes, or uninitializable components appear during startup.
- **Port conflict detection:** bind errors typically report the exact address and port unavailable for use.
- **Application inspection:** watch WAR deployment and initialization of Contexts, listeners, and servlets.
- **Controlled shutdown:** send an interrupt signal from the terminal and observe the shutdown sequence.

The `start` command normally puts Tomcat in the background and returns control to the terminal. That mode fits certain operational workflows, but makes observation harder during initial installation verification. Therefore, use `run` for initial verification; only configure persistent background execution after passing checks.

## 2. Understanding Directories and Environment Variables Before Running

A standard Tomcat installation has a structure similar to:

```text
apache-tomcat/
├── bin/       # Startup, shutdown, and admin scripts
├── conf/      # server.xml, web.xml, logging.properties, and other configs
├── lib/       # Shared Tomcat libraries
├── logs/      # Container and application logs per config
├── temp/      # Temporary files
├── webapps/   # Deployed web applications/WARs
└── work/      # Runtime-generated files, e.g., compiled JSPs
```

The two most important environment variables when running Tomcat are `CATALINA_HOME` and `CATALINA_BASE`.

| Variable | Meaning |
|---|---|
| `CATALINA_HOME` | Directory holding the Tomcat distribution, including `bin`, libraries, and runtime files |
| `CATALINA_BASE` | Configuration and data directory for an instance: `conf`, `logs`, `temp`, `webapps`, `work` |
| `JAVA_HOME` | JDK installation directory Tomcat uses to run the JVM |
| `JRE_HOME` | Can specify a Java runtime if installation and scripts support it; in managed environments, declare the JDK explicitly via `JAVA_HOME` |

For a simple run, `CATALINA_BASE` can match `CATALINA_HOME`. When multiple instances share one set of binaries, each instance can have its own `CATALINA_BASE` to separate configs, logs, applications, and runtime data. When separating the two directories, verify `CATALINA_BASE` contains the required structure and configuration files; do not assume scripts will read `server.xml` from `CATALINA_HOME/conf` once `CATALINA_BASE` is set.

Tomcat should not be started with an arbitrary JDK just because the `java` command runs. The JDK version must fall within the support matrix of the Tomcat branch in use and remain compatible with the application. Explicitly setting `JAVA_HOME` prevents terminals, services, and pipelines from picking different Java runtimes.

## 3. Preflight Checks Before the First Startup

Before invoking the script, verify basic prerequisites. Performing these checks separates environment errors from Tomcat configuration errors.

### 3.1. Check Java

On Linux or macOS:

```bash
echo "$JAVA_HOME"
"$JAVA_HOME/bin/java" -version
```

On Windows PowerShell:

```powershell
$env:JAVA_HOME
& "$env:JAVA_HOME\bin\java.exe" -version
```

If `JAVA_HOME` is empty, points to a nonexistent directory, or runs a Java version unsupported by Tomcat, fix the environment before starting. If using multiple terminals or OS users, verify under the exact user that will run Tomcat; a login account's environment variables can differ from a service account's.

### 3.2. Check Tomcat Paths

On Linux or macOS:

```bash
export CATALINA_HOME=/opt/apache-tomcat
export CATALINA_BASE="$CATALINA_HOME"
test -x "$CATALINA_HOME/bin/catalina.sh" && echo "Tomcat script: OK"
test -f "$CATALINA_BASE/conf/server.xml" && echo "server.xml: OK"
```

Replace `/opt/apache-tomcat` with your actual installation path. If scripts lack execute permissions after extraction or copying, grant execute rights per OS security policies.

On Windows PowerShell:

```powershell
$env:CATALINA_HOME = 'C:\tools\apache-tomcat'
$env:CATALINA_BASE = $env:CATALINA_HOME
Test-Path "$env:CATALINA_HOME\bin\catalina.bat"
Test-Path "$env:CATALINA_BASE\conf\server.xml"
```

`True` confirms the files exist. If paths contain spaces, always enclose paths in quotes when invoking scripts.

### 3.3. Check Intended Ports

Read the Connector definitions in `server.xml` to determine actual listening ports and bind addresses. Default configurations typically include an HTTP Connector on `8080`, though you should not assume every environment keeps this port. There may also be HTTPS Connectors, AJP, or custom Connectors.

On Linux:

```bash
ss -ltnp
```

On Windows PowerShell, replacing `8080` with the configured port:

```powershell
Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue
```

If another process already listens on the port, identify its owner and decide whether to pick another port or stop the conflicting service per administrative procedures. Never kill unfamiliar processes just to make Tomcat start.

### 3.4. Check Write Permissions

The user running Tomcat must be able to read config files, libraries, WARs, and application resources, while also having write access to configured runtime directories, typically `logs`, `temp`, and `work`. Never run Tomcat as `root` or Administrator merely to bypass permission errors. Grant proper ownership and least-privilege permissions to the service user.

## 4. Checking Version and Configuration Before Starting

The `catalina` script provides utility subcommands to display version info and test configurations. Run these commands from a terminal configured with the same environment variables intended for startup.

### 4.1. Check Tomcat and JVM Versions

Linux or macOS:

```bash
"$CATALINA_HOME/bin/catalina.sh" version
```

Windows PowerShell:

```powershell
& "$env:CATALINA_HOME\bin\catalina.bat" version
```

Cross-check output against the downloaded Tomcat release and expected JDK. If output shows a Java runtime different from `JAVA_HOME`, check how the script selects `JAVA_HOME`/`JRE_HOME`, `setenv` files, and shell environment variables.

### 4.2. Test Configuration

If the Tomcat version provides `configtest`, run:

```bash
"$CATALINA_HOME/bin/catalina.sh" configtest
```

Or on Windows:

```powershell
& "$env:CATALINA_HOME\bin\catalina.bat" configtest
```

This command catches several configuration parsing and initialization errors, particularly issues in `server.xml`. It does not substitute for an actual startup: ports can still be occupied after the check, certificates or external resources may be unreachable, and applications may still fail during deployment.

If using `setenv.sh` or `setenv.bat` to configure heap, system properties, or JVM options, confirm the file resides in `CATALINA_BASE/bin` (or a script-supported location) and loads properly. Add only the JVM flags the application requires; avoid copying an entire flag list from another environment.

## 5. Starting Tomcat in Foreground Mode

### 5.1. Linux or macOS

From the terminal:

```bash
"$CATALINA_HOME/bin/catalina.sh" run
```

If running directly inside the installation directory without exported environment variables, you can invoke the script using a relative path:

```bash
cd /opt/apache-tomcat
bin/catalina.sh run
```

The `run` command keeps Tomcat attached to the terminal. The terminal will not return a prompt until the process exits. Do not close the terminal window while observing the first startup.

### 5.2. Windows PowerShell

```powershell
& "$env:CATALINA_HOME\bin\catalina.bat" run
```

Or open Command Prompt, change to the Tomcat directory, and run:

```bat
cd /d C:\tools\apache-tomcat
bin\catalina.bat run
```

In PowerShell, the `&` call operator executes the executable specified by a quoted path string. If the path contains spaces, do not omit the quotes.

### 5.3. Observing the Startup Sequence

During startup, watch the following log groups:

1. **Environment info:** Tomcat version, build timestamp, JVM version, OS, and architecture.
2. **Server and Service initialization:** configuration parsed, instance-level components begin initializing.
3. **Connector initialization:** each Connector binds to its address/port and starts its protocol handler.
4. **Container initialization:** Engine, Host, and Context components initialize per configuration.
5. **Application deployment:** WARs or exploded app directories are detected; listeners, filters, and servlets initialize as configured.
6. **Ready message:** Tomcat logs Server startup completion, typically formatted as `Server startup in [n] milliseconds`.

The startup completion message indicates Tomcat's startup lifecycle passed its initialization phase successfully. It does not prove every business endpoint works or all external dependencies are ready. Perform HTTP smoke tests and application checks as well.

```mermaid
flowchart TD
    A[Run catalina run] --> B[Read Java and config]
    B --> C[Initialize Server and Service]
    C --> D[Bind Connectors]
    D --> E[Initialize Engine, Host, Context]
    E --> F[Deploy applications]
    F --> G{Server startup succeeded?}
    G -->|Yes| H[HTTP smoke test and inspect logs]
    G -->|No| I[Read first error and isolate cause]
    H --> J{App meets requirements?}
    J -->|Yes| K[Stop foreground cleanly]
    J -->|No| I
```

### 5.4. Distinguishing Warnings from Startup-Breaking Errors

Not every `WARNING` line prevents Tomcat from starting. Read messages in context and locate the root failure:

- `INFO` usually describes normal progress.
- `WARNING` signals a config or condition worth attention; assess its impact.
- `SEVERE` indicates a serious component error, though you should check whether it blocked the `Server`, a `Connector`, or only a single `Context`.
- Stack traces typically reveal deeper causes in `Caused by` lines.

If a single web application fails to deploy, the Tomcat process and a Connector may still remain running. Therefore, clearly distinguish whether you are evaluating the Tomcat process, a Connector, a Context, or a business endpoint.

## 6. Verifying After Tomcat Reports Startup Completion

Once startup completes, open a second terminal to test connectivity while the first terminal keeps the foreground process running.

### 6.1. HTTP Verification

If the HTTP Connector listens on `8080`, test:

```bash
curl -i http://127.0.0.1:8080/
```

If an application is deployed at context path `/sample`, test the exact path:

```bash
curl -i http://127.0.0.1:8080/sample/
```

On Windows you can use `curl.exe` if available, or:

```powershell
Invoke-WebRequest -Uri 'http://127.0.0.1:8080/' -UseBasicParsing
```

Inspect status code and response body. `200` shows the endpoint returned content successfully per the called app. `302` can be a valid redirect. `401` or `403` indicates traffic reached the app but requires authentication or was denied. A `404` on `/` does not necessarily mean Tomcat failed to start: there may be no ROOT application or the app lives under a different context path. Test the exact deployed URL and inspect Context logs.

### 6.2. Check Listening Connectors

Linux:

```bash
ss -ltnp
```

Windows PowerShell:

```powershell
Get-NetTCPConnection -LocalPort 8080 -State Listen
```

Output should show the expected port and bind address. If Tomcat binds only to `127.0.0.1`, remote clients cannot connect directly; that may be intentional security hardening when Tomcat sits behind a reverse proxy.

### 6.3. Check Logs

Tomcat uses JULI to manage logging. Log destinations depend on `conf/logging.properties` in `CATALINA_BASE` and application configs. Under common defaults, check the `logs` directory for Catalina logs, Host logs, or access logs if `AccessLogValve` is enabled.

In `run` mode, stdout and stderr remain attached to the terminal, so do not treat `catalina.out` as the sole check. `catalina.out` normally relates to background Unix scripts redirecting output; whether the file exists and what it contains depends on launch method and configuration.

For initial verification, correlate timestamps between console output and log files, checking for `SEVERE` errors, stack traces, Context deployment errors, and Connector initialization messages. Never share raw logs externally if they might expose internal paths, credentials, tokens, or request payloads.

### 6.4. Check Applications and Dependencies

A running Tomcat process does not mean the application is ready. For each application, check:

- Was the WAR or exploded directory detected and deployed?
- Does the context path match the test URL?
- Did servlets, listeners, filters, and frameworks initialize without errors?
- Can DataSource/JNDI, databases, caches, and external services connect?
- Does the health endpoint or test page return the expected response?
- Do application logs show repeating exceptions or configuration errors?

Have a health endpoint reflecting application and required dependency status. Never rely on a static Tomcat page as sole proof of full system health.

## 7. Stopping the Foreground Process Cleanly

When verification completes, return to the terminal running Tomcat and send the OS-appropriate interrupt signal:

- Linux/macOS: press `Ctrl+C`.
- Windows terminal: press `Ctrl+C`; if terminal environments handle signals differently, watch for confirmation prompts and shutdown logs.

Wait for Tomcat to run shutdown hooks, stop components, and release resources. Do not close the terminal or immediately use `kill -9`/End Task unless necessary, as abrupt termination bypasses application shutdown and resource cleanup.

After the process exits, verify:

- The terminal prompt returned and the corresponding Java process terminated.
- Logs show shutdown messages for Server, Service, or Context.
- Connector ports are no longer in `LISTEN` state held by that Tomcat process.
- No orphaned Java processes remain from previous runs.

If `Ctrl+C` fails to stop the process, investigate threads blocking shutdown, application shutdown hooks, or terminal/supervisor holding behavior. Use force termination only under incident procedures after assessing impact.

## 8. Common Errors During First Startup

| Symptom | Possible Cause | Inspection Steps |
|---|---|---|
| Java not found or JVM fails to launch | Wrong `JAVA_HOME`, Java uninstalled, or missing execute permission | Check `JAVA_HOME`, run `java -version` directly, verify supported JDK |
| Tomcat reports unsupported Java version | JDK older or newer than the Tomcat branch's supported range | Check compatibility matrix and select an appropriate JDK |
| `Address already in use` or `BindException` | Port already occupied by another process | Identify PID listening on port; change port or handle conflicting service intentionally |
| Cannot read `server.xml` | Malformed XML, invalid config, or `CATALINA_BASE` points to wrong path | Run `configtest`, verify exact `CATALINA_BASE/conf/server.xml` |
| Cannot write logs, `temp`, or `work` | Tomcat user lacks write permissions | Check owner/ACLs and grant least-privilege write rights to service user |
| Connector fails to start | Invalid port/address, invalid protocol handler, or broken TLS config | Find first error in console and Catalina log; inspect that Connector |
| HTTPS handshake fails | Keystore, private key, certificate chain, protocol, or cipher mismatch | Check `SSLHostConfig`, cert paths, read permissions, and cert expiry |
| Tomcat starts but app is unreachable | Context failed to deploy, wrong context path, Host header, or app error | Check deploy logs, Host/Context config, and call exact URL |
| HTTP returns 404 at `/` | No ROOT application or root resource does not exist | Try app's context path; inspect deployment state |
| App starts but database fails | Wrong JNDI/DataSource, bad secret, or unreachable database | Inspect resource config, network connectivity, and app logs |

When reading stack traces, trace from the first error message down to the deepest `Caused by` lines. The final line is not always the root cause; failures can originate from an earlier configuration file or dependency.

## 9. Example of a Complete Verification Run

Suppose Tomcat is extracted at `/opt/apache-tomcat`, `inventory.war` is deployed at context path `/inventory`, and the HTTP Connector listens on port `8080`.

A verification sequence on Linux could look like:

```bash
# 1. Declare environment for the current terminal.
export CATALINA_HOME=/opt/apache-tomcat
export CATALINA_BASE="$CATALINA_HOME"
export JAVA_HOME=/usr/lib/jvm/jdk-17

# 2. Check Java and Tomcat.
"$JAVA_HOME/bin/java" -version
"$CATALINA_HOME/bin/catalina.sh" version

# 3. Test configuration.
"$CATALINA_HOME/bin/catalina.sh" configtest

# 4. Run in foreground.
"$CATALINA_HOME/bin/catalina.sh" run
```

Keep this terminal open. Once Tomcat logs startup completion, open a second terminal:

```bash
# Check listening port.
ss -ltnp | grep ':8080'

# Test application at context path.
curl -i http://127.0.0.1:8080/inventory/
```

If the response matches the application's contract and logs show no significant initialization errors, the basic verification succeeds. Return to the first terminal, press `Ctrl+C`, wait for shutdown completion, and confirm the port is released.

The example above assumes JDK 17 is compatible with the active Tomcat branch; substitute the version and path matching your real environment. Do not hardcode one JDK number across all Tomcat branches.

## 10. Completion Criteria for the First Startup

Do not mark an installation successful just because `run` did not fail immediately. A basic verification succeeds only with evidence covering:

1. The script picked the right JDK and displayed the expected Tomcat version.
2. Configurations parsed cleanly with no errors preventing `Server` initialization.
3. Required Connectors bound the intended addresses and ports.
4. The server logged startup completion.
5. HTTP/HTTPS smoke tests reached the expected endpoint or returned explainable statuses like `401`/`403`/`404` per app config.
6. Target applications deployed and mandatory dependencies are ready.
7. Logs wrote to intended destinations with no unhandled initialization errors.
8. Tomcat shut down gracefully upon operator interrupt signal.

Document Tomcat version, JDK, `CATALINA_BASE`, ports, smoke test results, log paths, and test timestamp. This creates a baseline for comparing future WAR deployments or configuration changes.

## 11. Transitioning from Verification to Long-Term Operations

Once the foreground test passes, select a suitable process management approach:

- systemd or OS service manager on Linux servers;
- Windows Service or equivalent Windows service tooling;
- container runtime or Kubernetes when Tomcat is packaged in a container image.

In these models, the Java process typically still runs in the foreground inside the supervisor/container; the supervisor handles restarts, stop signals, resource limits, and lifecycle management. Use a dedicated service config, unprivileged user, centralized logging, health checks, and clear restart policies. Avoid letting multiple supervisors manage the same Tomcat instance.

Never move directly from terminal testing to production simply by adding `startup.sh` to cron or creating an unsupervised background command. Standardize environment variables, `CATALINA_BASE`, permissions, log rotation, TLS/secrets, heap limits, and update workflows prior to long-term operation.

## 12. Practice Checklist

Before finishing the lab exercise, confirm:

- [ ] Identified the exact `CATALINA_HOME` and `CATALINA_BASE`.
- [ ] `JAVA_HOME` points to a JDK supported by the Tomcat branch.
- [ ] Checked Tomcat and JVM versions using the `version` command.
- [ ] Checked configuration with `configtest` if supported by the version.
- [ ] Identified Connectors and verified ports were not occupied.
- [ ] Ran `catalina.sh run` or `catalina.bat run` in the terminal.
- [ ] Observed initialization of Server, Service, Connectors, and applications.
- [ ] Confirmed the startup completion message.
- [ ] Called the exact URL with `curl` or an equivalent HTTP tool.
- [ ] Read console/logs and accounted for all significant errors or warnings.
- [ ] Stopped Tomcat with `Ctrl+C` and verified process/port release.

Running in foreground provides an observable, repeatable verification pass. Once you understand the Java runtime, configuration, Connectors, logs, and HTTP responses during the initial start, you have a solid foundation to proceed to WAR deployment, TLS configuration, session management, and running Tomcat under a service manager or container in a controlled manner.
