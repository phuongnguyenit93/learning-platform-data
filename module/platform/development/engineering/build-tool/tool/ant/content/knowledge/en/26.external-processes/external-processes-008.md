# Synchronizing Wait Tasks with `waitfor` and Managing Time Limits

When an Ant build needs to use an external process, sometimes the command that starts the process has already returned, yet the service provided by that process is not ready yet. For example, a target starts a test server and then needs to wait for a TCP port to open before running integration tests. If tests run immediately, they may fail because the server has not finished initializing.

Ant's `<waitfor>` task solves this situation by periodically checking a condition until the condition becomes true or the wait limit expires. It can wait for a file to appear, a network port to become ready, or a composite condition. The timeout attribute lets the build respond clearly when the condition is not met within the allowed window.

`waitfor` only observes state and waits; it does not start services itself, manage process lifecycles, or stop processes upon expiration. The build must combine it with launch tasks, error checks, and appropriate cleanup steps.

## 1. Why Do External Tasks Need Synchronization?

A service startup command may return before the service is actually ready. Startup can take time to:

- Read configuration and load libraries.
- Open sockets or bind network ports.
- Create data directories and state files.
- Connect to a database or message broker.
- Run migrations or health checks.
- Populate caches and initialize internal components.

If the next target runs too early, the build encounters a timing-dependent bug, commonly known as a race condition. On a fast machine the error might never show up; in CI or under heavy load, the error occurs frequently.

Example flow needing synchronization:

```text
Launch test server
        |
        v
Server process starts
        |
        v
Wait for server readiness
        |
        +---- condition true ----> Run integration tests
        |
        +---- time expired ------> Report startup timeout error
```

Waiting a fixed duration with `<sleep>` does not guarantee the service is ready. If you wait too briefly, tests still run too soon; if you wait too long, the build wastes time. `waitfor` checks the actual condition and proceeds as soon as the condition is satisfied.

## 2. Basic Syntax of `<waitfor>`

`<waitfor>` takes one or more nested conditions. The task evaluates the condition, waits periodically if the result is false, and finishes when the condition becomes true or the maximum time expires.

Syntax:

```xml
<waitfor maxwait="60"
         maxwaitunit="second"
         checkevery="500"
         checkeveryunit="millisecond"
         timeoutproperty="service.startup.timeout">
    <available file="build/service.ready" type="file"/>
</waitfor>
```

Key attributes:

| Attribute | Meaning |
|---|---|
| `maxwait` | Maximum wait duration |
| `maxwaitunit` | Unit of `maxwait`, e.g., `millisecond`, `second`, `minute`, `hour`, or `day` |
| `checkevery` | Interval between condition evaluations |
| `checkeveryunit` | Unit of `checkevery` |
| `timeoutproperty` | Property name set when the wait limit expires while the condition is still false |

If omitted, Ant uses the task's default maximum wait time and polling interval. For readable builds that do not depend on defaults, explicitly specify both `maxwait` and `checkevery` in critical steps.

In the example, Ant checks for the existence of `build/service.ready` for up to 60 seconds, every 500 milliseconds. If the file appears, the task succeeds. If the file does not appear before the deadline, Ant sets the `service.startup.timeout` property.

### 2.1. Condition Met and Timeout Are Two Different Outcomes

When the condition becomes true, `<waitfor>` finishes without setting the timeout property. When time expires, the property specified by `timeoutproperty` is set so the next target can decide what to do.

The task does not automatically fail the build solely because it timed out. If a timeout is a mandatory error, check the property using `<fail>`:

```xml
<waitfor maxwait="60"
         maxwaitunit="second"
         checkevery="500"
         checkeveryunit="millisecond"
         timeoutproperty="service.startup.timeout">
    <available file="build/service.ready" type="file"/>
</waitfor>

<fail if="service.startup.timeout"
      message="Service did not create its ready marker within 60 seconds."/>
```

Here `if` checks whether the property is set. Because the timeout property is only set on expiration, this condition is appropriate for stopping the build.

Do not check timeouts with `unless="service.startup.timeout"`, because `unless` checks whether the property exists rather than evaluating its string value. If a property is set to the string `false`, it is still considered set.

### 2.2. Choosing Sensible Check Intervals

Too short a check interval increases condition evaluation overhead, while too long an interval causes the build to keep waiting after the service is already ready.

Some reference ranges:

| Situation | Suggested `maxwait` | Suggested `checkevery` |
|---|---:|---:|
| Marker file created by a local step | 10–30 seconds | 200–500 ms |
| Server starting in a test environment | 60–120 seconds | 500 ms–1 second |
| Integration service connecting multiple components | 2–5 minutes | 1–2 seconds |
| Resource from a remote environment | Per environment SLA | 1–5 seconds |

These are only starting values. Base them on actual startup times, CI load, and system limits. The timeout should be long enough to avoid false failures while still short enough to detect issues within a reasonable window.

## 3. Waiting for a File or Resource to Appear

A simple way to synchronize is waiting for a marker file created by the external process once it is ready.

Example:

```xml
<property name="service.ready.file" location="${basedir}/build/service.ready"/>

<target name="wait-service-ready">
    <waitfor maxwait="45"
             maxwaitunit="second"
             checkevery="250"
             checkeveryunit="millisecond"
             timeoutproperty="service.ready.timeout">
        <available file="${service.ready.file}" type="file"/>
    </waitfor>

    <fail if="service.ready.timeout"
          message="Service did not create ${service.ready.file} before timeout."/>
</target>
```

The `<available>` condition evaluates to true when the file exists. The `type="file"` attribute requires the resource to be a file, preventing a directory with the same name from accidentally satisfying the condition.

### 3.1. The Marker File Must Reflect True Readiness

A marker is only meaningful if the process creates it after completing all necessary initialization steps. If the process creates the marker right when it starts, the build may proceed before the service can actually accept requests.

Create the marker after:

- The server has bound the required port.
- Mandatory dependent connections are ready.
- Configuration and initial data have been loaded.
- Internal health checks have succeeded.

If the application does not support creating a marker, wait for a TCP port or a health check endpoint instead. Do not create the marker from the build itself right after the launch command, because that only proves the task ran, not that the external process is ready.

### 3.2. Cleaning Up Stale Markers Before Starting

A leftover marker from a previous run can cause `<waitfor>` to finish immediately even though the new process is not ready yet. Delete the marker before starting the process:

```xml
<target name="prepare-service-startup">
    <delete file="${service.ready.file}" quiet="true"/>
</target>
```

Then the service-starting target depends on `prepare-service-startup`, followed by the target waiting for the marker. The marker file should live inside a dedicated build directory so the `clean` target can remove it safely.

## 4. Waiting for a TCP Port with the `<socket>` Condition

If the service opens a TCP port, you can use the `<socket>` condition to wait for that port to accept connections:

```xml
<target name="wait-http-port">
    <waitfor maxwait="90"
             maxwaitunit="second"
             checkevery="500"
             checkeveryunit="millisecond"
             timeoutproperty="http.port.timeout">
        <socket server="127.0.0.1" port="8080"/>
    </waitfor>

    <fail if="http.port.timeout"
          message="The test server did not open TCP port 8080 within 90 seconds."/>
</target>
```

The `<socket>` condition attempts to connect to the specified host and port. When the connection succeeds, the condition is true and the build continues.

### 4.1. An Open Port Does Not Guarantee the Service Is Ready

An open TCP port only proves a process is accepting connections at that endpoint. It does not prove the application has finished migrations, loaded data, or is serving the right API.

For example, a server may open its HTTP port early yet return `503 Service Unavailable` during initialization. If integration tests need the API to actually work, wait for a health endpoint or a marker created after readiness checks pass.

Choose the condition matching your goal:

| Condition | What Is Verified | Limitation |
|---|---|---|
| `<available file="..."/>` | File exists | Does not verify contents or service readiness |
| `<socket server="..." port="..."/>` | TCP connection to host/port succeeds | Does not verify API or business logic works |
| HTTP condition appropriate for Ant version | Endpoint responds according to condition rules | Must check how the condition evaluates status and response |
| Application-generated marker | Application reached the readiness milestone it defines | Reliable only if created at the right moment and cleaned before the run |

### 4.2. Waiting for a Service on Another Host

`server` can be a hostname or IP address of the machine providing the service. Example:

```xml
<socket server="test-db.internal.example" port="5432"/>
```

When waiting for a remote resource, the timeout must account for DNS, network, firewall, and service load. Do not use the loopback address `127.0.0.1` if the service resides on another machine.

## 5. Combining Multiple Conditions

Ant provides logical conditions such as `<and>`, `<or>`, and `<not>`. You can use them inside `<waitfor>` to describe the target state.

### 5.1. Waiting for All Conditions to Be True

Example waiting for both a marker file and a TCP port:

```xml
<waitfor maxwait="90"
         maxwaitunit="second"
         checkevery="500"
         checkeveryunit="millisecond"
         timeoutproperty="service.ready.timeout">
    <and>
        <available file="${service.ready.file}" type="file"/>
        <socket server="127.0.0.1" port="8080"/>
    </and>
</waitfor>
```

`<and>` is true only when both conditions are true. This is useful if the marker confirms the application finished startup and the socket confirms the endpoint actually accepts connections.

### 5.2. Waiting for One of Multiple Conditions

If the service has alternative endpoints, you can use `<or>`:

```xml
<waitfor maxwait="30"
         maxwaitunit="second"
         timeoutproperty="endpoint.timeout">
    <or>
        <socket server="127.0.0.1" port="8080"/>
        <socket server="127.0.0.1" port="8081"/>
    </or>
</waitfor>
```

The condition is true when at least one port accepts connections. Only use this construct when the two endpoints are genuinely interchangeable. If the application requires both ports, use `<and>`.

### 5.3. Negating a Condition with `<not>`

`<not>` inverts the inner condition's result. Example waiting for a lock file to disappear:

```xml
<waitfor maxwait="120"
         maxwaitunit="second"
         checkevery="1"
         checkeveryunit="second"
         timeoutproperty="lock.timeout">
    <not>
        <available file="build/deploy.lock" type="file"/>
    </not>
</waitfor>
```

The build continues when `deploy.lock` no longer exists. If the lock file still remains after two minutes, the timeout property is set. Do not delete a lock file merely to make the condition pass without identifying which process owns it.

## 6. Using `waitfor` After Launching an External Process

A workflow typically has three parts: preparing state, starting the process, and waiting for readiness. The `<exec>` task can run the external program; `waitfor` then checks the condition.

Illustrative example:

```xml
<property name="service.work.dir" location="${basedir}/build/test-service"/>
<property name="service.ready.file" location="${service.work.dir}/ready.flag"/>

<target name="prepare-service">
    <delete dir="${service.work.dir}" quiet="true"/>
    <mkdir dir="${service.work.dir}"/>
</target>

<target name="start-service" depends="prepare-service">
    <exec executable="${basedir}/tools/test-server"
          dir="${service.work.dir}"
          spawn="true"
          failonerror="false">
        <arg value="--ready-file"/>
        <arg file="${service.ready.file}"/>
    </exec>
</target>

<target name="wait-service" depends="start-service">
    <waitfor maxwait="90"
             maxwaitunit="second"
             checkevery="500"
             checkeveryunit="millisecond"
             timeoutproperty="service.startup.timeout">
        <available file="${service.ready.file}" type="file"/>
    </waitfor>
    <fail if="service.startup.timeout"
          message="Test server did not become ready within 90 seconds."/>
</target>

<target name="integration-test" depends="wait-service">
    <!-- Run tests after the service is ready. -->
</target>
```

This is a skeleton example: the `tools/test-server` executable must support the `--ready-file` option and create the marker only when genuinely ready. On Windows, replace the executable with an appropriate program, such as an `.exe` or a script invoked via a shell.

### 6.1. Understanding `spawn="true"`

With `<exec spawn="true">`, Ant launches the process and does not wait for that process to terminate like a normal command. This fits when the process is a server that needs to stay running during tests.

In return, the build does not receive the final exit code of the spawned process in the usual way. If the server starts and immediately exits, the `start-service` target may still finish before `waitfor` detects the marker. Therefore, verify readiness and logs to catch startup failures.

If an external command only performs a short job and exits, do not use `spawn="true"`. Let `<exec>` wait for the command to complete and check its exit code with `failonerror="true"`.

### 6.2. `waitfor` Does Not Manage the Server Lifecycle

When `waitfor` times out, it does not automatically send a stop signal or kill the spawned process. The build needs a separate shutdown mechanism, for example:

- Calling a shutdown endpoint or control command on the test server.
- Using a wrapper script with a PID file and corresponding stop command.
- Having CI run the service inside a container or job with a managed lifecycle.
- Running a cleanup task after tests finish and ensuring cleanup also runs when tests fail.

Do not delete a PID file or marker without checking the corresponding process, as this can leave background servers running or affect other processes.

## 7. Managing Timeouts Within Targets

A timeout is a build decision: how long to wait before treating the state as an error or skipping. Distinguish `<waitfor>` timeouts from process-running task timeouts.

| Mechanism | What Does It Limit? | Example |
|---|---|---|
| `<waitfor maxwait="...">` | Time spent waiting for a condition to be met | Wait up to 90 seconds for port 8080 to open |
| `<exec timeout="...">` | Time spent waiting for an external command to finish | Migration command runs at most 5 minutes |
| `<java timeout="...">` | Runtime of a child JVM launched by the `<java>` task | Test launcher at most 10 minutes |
| CI/job/container timeout | Maximum time for the entire step or job | Pipeline stops after 20 minutes |

Do not replace a process timeout with a `waitfor` timeout. A process may hang while running a command; in that case, the condition is not the only problem. Use the timeout on the task managing the process.

### 7.1. Using the Timeout Property to Choose a Branch

You can handle timeouts with conditional targets:

```xml
<target name="wait-for-database">
    <waitfor maxwait="45"
             maxwaitunit="second"
             timeoutproperty="database.timeout">
        <socket server="127.0.0.1" port="5432"/>
    </waitfor>
</target>

<target name="database-ready"
        depends="wait-for-database"
        unless="database.timeout">
    <echo message="Database is accepting TCP connections."/>
</target>

<target name="database-not-ready"
        depends="wait-for-database"
        if="database.timeout">
    <fail message="Database startup timed out after 45 seconds."/>
</target>
```

`unless` and `if` check the existence of the timeout property. When the condition succeeds, the property is not set, so `database-ready` runs. When it times out, the property exists, so `database-not-ready` runs.

If the target needs to stop immediately after timeout, using `<fail if="database.timeout">` in the same target is usually more concise. Splitting targets is useful when separate handling branches or logs are desired.

### 7.2. Choosing a Timeout Policy

Not every timeout needs to fail the build. You can choose one of these policies:

- **Fail fast**: stop the build when a mandatory service is unavailable.
- **Retry or fallback**: switch to a backup endpoint or try another recovery workflow.
- **Skip optional step**: skip an optional step if the environment does not provide the service.
- **Collect diagnostics**: gather logs, process status, or port information before stopping.

For compile, package, or release steps, an unavailable mandatory dependency should normally fail the build. For an optional check step, skipping may be acceptable, but emit a clear message so log readers know the step did not run.

## 8. Collecting Logs on Timeout

When a service is not ready, reporting only `timeout` is usually insufficient to find the root cause. Save the process's stdout/stderr and print log locations in the error message.

Example invoking a server wrapper and saving logs:

```xml
<exec executable="${basedir}/tools/start-test-server"
      dir="${service.work.dir}"
      spawn="true"
      output="${service.work.dir}/server.out.log"
      error="${service.work.dir}/server.err.log">
    <arg value="--port"/>
    <arg value="8080"/>
</exec>
```

After the wait times out, print the log paths:

```xml
<fail if="service.startup.timeout"
      message="Server did not become ready. Inspect ${service.work.dir}/server.out.log and server.err.log."/>
```

For spawned processes, output collection depends on how `<exec>` redirects stdout/stderr and the operating system. If reliable process management, log rotation, and shutdown are required, a wrapper script or container is usually better suited than cramming all logic into the build file.

## 9. Waiting for a Health Endpoint

An open TCP port does not mean the service is serving requests successfully. For HTTP applications, a health endpoint is usually a better readiness signal.

Some Ant versions include an HTTP condition in Ant's condition library. Exact syntax and how the condition evaluates responses depend on the version, so check your Ant version's documentation before using it in a build. If no suitable condition is available, invoke a small script or program that performs an HTTP health check and returns exit code `0` when the service is ready.

Example using an endpoint-checking program in an external loop:

```xml
<exec executable="${basedir}/tools/check-health"
      dir="${basedir}"
      failonerror="true"
      timeout="10000">
    <arg value="http://127.0.0.1:8080/health/ready"/>
</exec>
```

This snippet performs only a single check. If polling is needed, place it inside a wrapper with an overall deadline or use an appropriate condition directly inside `<waitfor>`. Do not treat a single successful HTTP call as proof of readiness if the endpoint only checks that the process is alive without checking mandatory dependencies.

## 10. Avoiding Race Conditions and Flaky Timeouts

Several practices make builds less sensitive to machine speed:

1. Wait for a condition meaningful to the next step, not just a fixed duration.
2. Delete stale markers before starting a new process.
3. Use a separate working directory for each build or test run.
4. Set timeouts based on actual startup time data and CI limits.
5. Use a reasonable polling interval to avoid creating excessive connections or queries.
6. Collect logs on timeout to distinguish a server that never started, a crashed server, and an unready dependency.
7. Clean up processes and resources after tests, even when tests fail.

If multiple builds run in parallel, avoid sharing fixed ports or fixed marker files. Each run should have its own port, directory, and marker name so it does not misread another run's state.

## 11. Complete Example: Starting a Service, Waiting for Readiness, and Running Tests

The following example describes a test server started by a script that creates a marker when readiness is reached, after which Ant waits up to 90 seconds before invoking the test launcher.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="waitfor-integration" default="integration-test" basedir=".">

    <property name="build.dir" location="${basedir}/build"/>
    <property name="service.dir" location="${build.dir}/test-service"/>
    <property name="ready.file" location="${service.dir}/ready.flag"/>
    <property name="service.port" value="8080"/>

    <target name="prepare-service">
        <delete dir="${service.dir}" quiet="true"/>
        <mkdir dir="${service.dir}"/>
    </target>

    <target name="start-service" depends="prepare-service">
        <exec executable="${basedir}/tools/start-test-server"
              dir="${service.dir}"
              spawn="true"
              output="${service.dir}/server.out.log"
              error="${service.dir}/server.err.log">
            <arg value="--port"/>
            <arg value="${service.port}"/>
            <arg value="--ready-file"/>
            <arg file="${ready.file}"/>
        </exec>
    </target>

    <target name="wait-service" depends="start-service">
        <waitfor maxwait="90"
                 maxwaitunit="second"
                 checkevery="500"
                 checkeveryunit="millisecond"
                 timeoutproperty="service.startup.timeout">
            <and>
                <available file="${ready.file}" type="file"/>
                <socket server="127.0.0.1" port="${service.port}"/>
            </and>
        </waitfor>

        <fail if="service.startup.timeout"
              message="Test service did not become ready. Inspect ${service.dir}/server.out.log and server.err.log."/>
    </target>

    <target name="integration-test" depends="wait-service">
        <java classname="com.example.tests.IntegrationTestLauncher"
              fork="true"
              dir="${service.dir}"
              timeout="300000"
              failonerror="true">
            <classpath>
                <pathelement location="${build.dir}/test-classes"/>
                <pathelement location="${build.dir}/classes"/>
                <fileset dir="lib/test">
                    <include name="*.jar"/>
                </fileset>
            </classpath>
            <sysproperty key="test.base.url"
                         value="http://127.0.0.1:${service.port}"/>
            <arg value="--suite"/>
            <arg value="integration"/>
        </java>
    </target>

    <target name="clean">
        <delete dir="${build.dir}" quiet="true"/>
    </target>

</project>
```

The `start-test-server` script and server application must be implemented for the actual environment. The script must create `ready.flag` after the endpoint reaches readiness and write logs to the specified files. If the script creates the marker immediately after forking another process, the marker no longer reflects true readiness.

The `wait-service` target waits for both the marker and the socket simultaneously. If 90 seconds expire, Ant stops with a message pointing to the logs to inspect. Once the service is ready, `integration-test` runs in a child JVM with its own five-minute timeout.

The example does not show a server shutdown command. In a production build, add a cleanup target or let CI manage the service lifecycle to ensure the server does not keep running after tests end.

## 12. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `<waitfor>` finishes immediately even though server just started | Marker file from a previous run still exists | Delete the marker before launching the new server |
| Waitfor times out even though server is running | Condition checks wrong host, port, or path | Verify the endpoint, `basedir`, access permissions, and server logs |
| Port opens yet tests still get 503 errors | Socket only confirms TCP, not application readiness | Wait for a health endpoint or a marker created after health checks |
| Build continues after timeout | Declared `timeoutproperty` without checking it | Use `<fail if="...">` or a dedicated handling branch |
| Server keeps running after build fails | `waitfor` does not stop spawned processes | Add shutdown/cleanup or use a container/process supervisor |
| Random timeouts occur in CI | Startup time varies with load or dependencies | Measure actual startup time, increase `maxwait` reasonably, and check readiness properly |
| Multiple builds read the wrong marker or port | Runs share resources | Use per-build-ID or per-worker directories and ports |
| Marker file appears yet content is incomplete | Application created the file before finishing writes | Write to a temp file then rename atomically upon completion, or check content/health separately |
| Waitfor checks too frequently | `checkevery` is too small | Increase polling interval to reduce overhead |
| External command hangs unrelated to waitfor | Command has not exited or process management is improper | Use `<exec>`/`<java>` timeout or manage the process via a wrapper |

## 13. Checklist for Using `waitfor`

- [ ] Identified a condition reflecting the state to wait for.
- [ ] Condition cannot be falsely satisfied by data from a previous run.
- [ ] Selected appropriate `maxwait` and `maxwaitunit`.
- [ ] Selected `checkevery` and `checkeveryunit` balancing responsiveness and polling overhead.
- [ ] Declared `timeoutproperty` for critical steps.
- [ ] Handled timeout with `<fail>` or an intentional fallback branch.
- [ ] Distinguished an open TCP port from a truly ready application.
- [ ] External process creates marker after readiness is achieved, if using a marker file.
- [ ] Saved stdout/stderr logs for investigating timeouts.
- [ ] Set separate timeouts for external commands or child JVMs if they can hang.
- [ ] Planned process shutdown and resource cleanup after tests.
- [ ] Parallel builds use separate markers, working directories, and ports.

`waitfor` helps Ant targets synchronize with the actual state of external processes via time-bounded condition polling. When combined with appropriate conditions, timeout properties, diagnostic logs, and explicit cleanup, builds avoid race-condition failures without waiting a fixed duration longer than necessary.

References: [Apache Ant Manual — Waitfor Task](https://ant.apache.org/manual/Tasks/waitfor.html) and [Apache Ant Manual — Conditions](https://ant.apache.org/manual/Tasks/conditions.html).
