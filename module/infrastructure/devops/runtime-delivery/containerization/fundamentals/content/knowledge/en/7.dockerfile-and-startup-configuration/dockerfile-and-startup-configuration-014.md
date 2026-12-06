# Declaring STOPSIGNAL Appropriate for the Application Process

> **Chapter:** Writing Dockerfiles and Startup Configuration

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. When a container needs to stop, the container engine must notify the main process so the application has a chance to finish work, close connections, and release resources.

Dockerfiles provide the **STOPSIGNAL** instruction to declare the image's default stop signal. Choosing the right signal enables the application to perform shutdown in the manner it supports. However, merely declaring a signal does not automatically make the application handle that signal; the main process, entrypoint, and application code must work together to complete a safe shutdown.

## 1. What problem does STOPSIGNAL solve?

A container normally terminates when its main process terminates. When an operator runs **docker stop**, Docker sends a signal to the main process asking it to exit. If the process does not exit within the timeout period, Docker sends **SIGKILL** to terminate it.

By default, the stop signal is **SIGTERM**. This is a suitable choice for many applications because many runtimes and frameworks handle this signal. However, individual programs may define different shutdown behaviors:

- A web server may support a specific signal to drain active connections gracefully.
- A background worker may handle SIGTERM by stopping new job intake, finishing in-flight queues, and exiting.
- A Java application may run shutdown hooks to close connection pools, flush data, and free resources upon receiving SIGTERM.
- An application that only handles SIGINT or another signal may not respond as expected if the container engine sends SIGTERM.

STOPSIGNAL allows an image to declare the signal matching how the application was designed. This instruction stores the configuration in the image so the runtime can use it when stopping the container.

## 2. Syntax and default value

Dockerfile syntax:

```dockerfile
STOPSIGNAL signal
```

The value can be a signal name, such as `SIGTERM`, `SIGINT`, or `SIGQUIT`, or the corresponding OS signal number. Example:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
STOPSIGNAL SIGTERM
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

If a Dockerfile does not declare STOPSIGNAL, the default stop signal is normally SIGTERM. Declaring it explicitly communicates the image's shutdown intent clearly, especially when the application needs a signal other than the default.

Prefer signal names over numbers. Names like `SIGTERM` express clear meaning and are easier to read than numbers like `15`. Signal numbers can vary across certain architectures or operating systems; signal names keep the Dockerfile clearer and less platform-dependent.

STOPSIGNAL is an image configuration instruction. It is not a command executed inside the container and does not register a signal handler in the application.

## 3. Distinguishing common signals

On Linux, signals commonly considered when stopping applications include:

| Signal | Common meaning | Shutdown characteristics |
|---|---|---|
| SIGTERM | Request process termination | Common default signal; applications can handle it for graceful shutdown |
| SIGINT | Interrupt process, typically corresponding to Ctrl+C | Handled by many CLI apps; behavior depends on the program |
| SIGQUIT | Request quit; used by some servers for graceful shutdown | May trigger specific behavior such as draining in-flight requests |
| SIGHUP | Hangup or reload request depending on the app | Often used by servers to reload configuration; not a universal stop signal |
| SIGKILL | Terminate process immediately | Cannot be caught, blocked, or handled; allows no application cleanup |
| SIGSTOP | Pause process | Cannot be caught or handled; not a shutdown signal |

Signal names describe the event type delivered by the kernel to the process. Actual behavior is determined by the program itself. For example, `SIGQUIT` can trigger graceful shutdown in one server while meaning something completely different in another application.

Never choose `SIGKILL` as STOPSIGNAL for an application that needs a safe shutdown. If a process receives `SIGKILL`, it cannot run shutdown hooks, flush buffers, close connections, or clean up temporary state. `SIGSTOP` is also unsuitable because it merely suspends the process.

## 4. Choosing a signal based on application behavior

The most important rule is to read the server, runtime, or framework documentation to learn which signals are supported and what each signal does. Do not pick a signal merely because its name sounds right.

### 4.1. Using SIGTERM for applications supporting standard shutdown

Many applications are designed to receive SIGTERM and initiate a shutdown sequence:

1. Stop accepting new requests or jobs.
2. Allow in-flight requests or tasks to finish within a time limit.
3. Close database connections, message brokers, and external services.
4. Flush logs or buffered data.
5. Release resources and exit the process.

Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
STOPSIGNAL SIGTERM
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

With Java applications, the JVM typically executes shutdown hooks upon receiving SIGTERM. The application should register appropriate hooks or shutdown mechanisms and ensure cleanup finishes before exiting.

### 4.2. Choosing server-specific signals

Some servers distinguish fast shutdown from graceful shutdown. Nginx on Linux is a classic example:

- `SIGQUIT` requests graceful shutdown: the master process waits for workers to finish active requests before shutting down per Nginx's mechanism.
- `SIGTERM` or `SIGINT` requests faster shutdown.
- `SIGHUP` is commonly used to reload configuration and manage workers.

If an image runs Nginx and the goal is graceful shutdown per Nginx's design, you can declare:

```dockerfile
FROM nginx:stable
STOPSIGNAL SIGQUIT
```

This choice is based on Nginx's specific behavior. Do not apply `SIGQUIT` blindly to every web server or application. Verify documentation for the exact server version being packaged.

### 4.3. With Node.js or Python applications

A Node.js application can register handlers for `SIGTERM` or `SIGINT` to stop accepting requests, close the server, and wait for in-flight work to finish. Conceptual example:

```javascript
const server = app.listen(3000);

process.on("SIGTERM", () => {
  server.close(() => {
    process.exit(0);
  });
});
```

This snippet illustrates the idea. In real applications, add timeout handling for lingering connections or tasks, close dependencies, and log cleanup errors.

In Python, you can use the `signal` module to register a handler, set a shutdown flag, and let the main loop exit cleanly. Signal handlers should avoid heavy blocking operations or calling non-async-signal-safe functions inside signal context; usually, notify the main thread to perform cleanup.

If an application already handles `SIGTERM` properly, keeping the default or explicitly declaring `STOPSIGNAL SIGTERM` is straightforward. Only switch to another signal when the application documents and implements a handler for it.

## 5. STOPSIGNAL, PID 1, and ENTRYPOINT

Stop signals are sent by the container engine to the container's main process. Inside the container's PID namespace, this process is normally PID 1. Therefore, how ENTRYPOINT and wrapper scripts are written directly determines whether the application ever receives the signal.

### 5.1. Prefer exec form

Example:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
STOPSIGNAL SIGTERM
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

With exec form, Docker launches the Java process directly as the main process. When the container receives a stop signal, the signal goes to the application process per runtime configuration.

Shell form such as:

```dockerfile
ENTRYPOINT java -jar /app/app.jar
```

can create an intermediate shell running the application as a child process. The shell does not necessarily forward signals the way the application expects. Even when STOPSIGNAL is declared accurately, the application may miss the signal or fail to shut down in time.

### 5.2. Using a wrapper script requires exec

A wrapper script can prepare directories, permissions, or configuration before starting the application. Once preparation finishes, use `exec` to replace the shell with the application:

```sh
#!/bin/sh
set -eu

# Prepare required configuration or directories
mkdir -p /var/lib/myapp

# Replace shell with the application process
exec "$@"
```

Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
COPY app.jar /app/app.jar
RUN chmod 0555 /usr/local/bin/entrypoint.sh
STOPSIGNAL SIGTERM
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["java", "-jar", "/app/app.jar"]
```

With this configuration, Docker passes the default command to the script. `exec "$@"` replaces the shell with the Java process, making Java the main process so it receives stop signals directly.

If a wrapper must continue running as a supervisor managing multiple child processes, the script must actively install signal traps, forward signals to the right processes, wait on child processes, and return an appropriate exit code. In that scenario, `exec` alone cannot fulfill multi-process supervision needs.

### 5.3. Role of a minimal init process

An application may spawn child processes without reaping them itself. You can use a minimal init like `tini` or Docker's `--init` option as PID 1 to forward signals and reap orphan processes.

When using an init process, understand which process receives signals first and how the init forwards them. Check the chosen init's documentation and test shutdown under the real runtime configuration. STOPSIGNAL must still match a signal that the main process or init can handle and forward.

## 6. How does STOPSIGNAL affect docker stop?

When running:

```bash
docker stop --time 30 api-service
```

Docker requests the container to stop using the configured stop signal. If the process exits within the timeout, the container transitions to `exited`. If the process has not exited when time expires, Docker sends `SIGKILL` to force termination.

This sequence can be visualized as:

```mermaid
sequenceDiagram
    participant U as Operator
    participant D as Docker Engine
    participant P as Main process
    participant K as Linux kernel
    U->>D: docker stop --time 30
    D->>P: Send STOPSIGNAL
    P->>P: Stop taking new work and clean up
    alt Process exits within 30 seconds
        P-->>D: Process exits
        D-->>U: Container stopped
    else Timeout expires
        D->>K: Send SIGKILL
        K-->>P: Terminate process
        D-->>U: Container stopped
    end
```

The timeout can be tuned per workload. A small web app may stop quickly; a worker finishing jobs or an application flushing large datasets may need a longer grace period. Too short a timeout forces Docker to send `SIGKILL` before cleanup finishes.

`docker kill` behaves differently from a standard graceful stop. By default, it sends `SIGKILL`; you can specify another signal for testing or direct control. Do not use it in place of a timed shutdown when the application needs to clean up.

## 7. Overriding the stop signal when running a container

STOPSIGNAL sets the default value in the image. Docker lets you adjust the signal at container creation time or in the stop command, depending on operational needs.

Override when creating a container:

```bash
docker run -d --name api-service --stop-signal SIGINT api-image:1.0
```

Override the signal for a single stop command:

```bash
docker stop --signal SIGQUIT --time 30 api-service
```

Only use override values after confirming the application supports that signal. If the Dockerfile declares `SIGTERM` yet the operational command overrides it with `SIGQUIT`, that stop operation uses the signal specified on the command.

With Docker Compose, you can declare the stop signal and grace period on the service:

```yaml
services:
  api:
    image: api-image:1.0
    stop_signal: SIGTERM
    stop_grace_period: 30s
```

`stop_signal` specifies the signal Compose uses when stopping the service; `stop_grace_period` specifies how long to wait before forcing termination. Keep Compose configuration consistent with application behavior and image config so operators never have to guess the active signal.

## 8. Inspecting stop signal in images and containers

After building an image, inspect the stop signal configuration using `docker image inspect`:

```bash
docker image inspect --format '{{.Config.StopSignal}}' api-image:1.0
```

If the image did not declare a custom value, the field may be empty or unset depending on the version and runtime formatting; in that case Docker uses the appropriate default, typically `SIGTERM`.

Inspect an existing container's configuration:

```bash
docker inspect --format 'Image={{.Config.Image}} StopSignal={{.Config.StopSignal}}' api-service
```

Container configuration reflects either the inherited image value or an override applied when creating the container. When troubleshooting, inspect both the image and container, and check the container creation command or Compose file to see if anything was overridden.

## 9. Lab: testing graceful shutdown

The following lab verifies that the chosen signal is genuinely handled by the application.

### Step 1: Prepare an application that logs when receiving a signal

Use a sample application that logs upon receiving `SIGTERM` and waits for cleanup to finish. Node.js example:

```javascript
const http = require("http");

const server = http.createServer((req, res) => {
  res.end("ok");
});

server.listen(3000, () => {
  console.log("server ready");
});

process.on("SIGTERM", () => {
  console.log("SIGTERM received; shutting down");
  server.close(() => {
    console.log("server closed");
    process.exit(0);
  });
});
```

This snippet demonstrates the concept. In real applications, add timeouts for lingering connections or tasks, close dependencies, and log cleanup errors.

### Step 2: Write the Dockerfile

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY server.js /app/server.js
STOPSIGNAL SIGTERM
EXPOSE 3000
CMD ["node", "server.js"]
```

### Step 3: Build and run

```bash
docker build -t signal-demo:1.0 .
docker run -d --name signal-demo -p 3000:3000 signal-demo:1.0
```

Check configuration:

```bash
docker image inspect --format '{{.Config.StopSignal}}' signal-demo:1.0
docker inspect --format '{{.State.Status}}' signal-demo
```

### Step 4: Send a stop request

```bash
docker stop --time 20 signal-demo
docker logs signal-demo
docker inspect --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}} FinishedAt={{.State.FinishedAt}}' signal-demo
```

Expected result: logs show the application received `SIGTERM`, closed the server, and exited before the timeout elapsed. The container transitions to `exited` with the appropriate exit code.

### Step 5: Experiment with another signal in a lab environment

If the application implements a handler for `SIGINT`, you can start a test container with `--stop-signal SIGINT` and inspect logs. Never change production signals solely for experimentation without verifying cleanup behavior and timeouts first.

After testing, remove the test container:

```bash
docker rm signal-demo
```

## 10. Choosing a grace period based on application workload

STOPSIGNAL and stop timeout are related yet distinct settings:

- STOPSIGNAL specifies which signal requests the process to exit.
- Grace period specifies how long the process has to finish before the runtime forces termination.

The right signal with too short a grace period can still end in `SIGKILL`. Conversely, a long timeout does not help if the application does not handle the signal or a wrapper fails to forward it.

When picking a grace period, consider:

| Workload type | What must finish before exiting |
|---|---|
| HTTP API | Stop accepting new requests, finish in-flight requests, close connections |
| Queue worker | Stop pulling new jobs, finish or requeue in-flight jobs |
| Java application | Run shutdown hooks, close thread pools and connection pools |
| Data-writing process | Flush buffers, complete transactions, and sync data |
| Proxy server | Stop accepting new connections, drain active connections |

Set timeouts based on measured cleanup durations and platform constraints. Measure stop durations using logs, metrics, or the interval from signal delivery until the container enters `exited`.

## 11. Common mistakes when configuring STOPSIGNAL

**Container still gets hit with SIGKILL despite declaring STOPSIGNAL.** Check whether the application has a handler for that signal, whether the process actually receives it, whether any wrapper forwards it, and whether the grace period is long enough.

**Application misses the signal despite a valid Dockerfile.** Check if ENTRYPOINT uses shell form or a wrapper script sitting at PID 1. Use exec form or `exec` inside the script where appropriate.

**Choosing SIGQUIT causes abnormal application exit.** Signal semantics vary by program. Read the server documentation and test in a lab environment before adopting it.

**Application exits immediately with no cleanup time.** Check whether the signal handler exits immediately or throws an error inside a shutdown hook. Design cleanup step by step with timeouts.

**Container stops slower than expected.** The application may be waiting on unfinished requests, jobs, or dependencies. Check shutdown logs, timeouts, and downstream dependencies. If the process is hung, find the root cause instead of raising the grace period indefinitely.

**Docker Compose config differs from the Dockerfile.** Check `stop_signal`, `stop_grace_period`, `--stop-signal` flags at container creation, and signal overrides passed to `docker stop`.

**Confusing SIGTERM with SIGKILL.** `SIGTERM` is a catchable termination request; `SIGKILL` forces the kernel to terminate the process without running handlers. No handler can catch `SIGKILL`.

## 12. Image shutdown design checklist

Before releasing an image, verify these points:

1. Consulted application documentation to identify supported shutdown signals.
2. Declared STOPSIGNAL matching the signal the application handles.
3. ENTRYPOINT uses exec form or a wrapper script that properly forwards signals.
4. Main process can finish in-flight work and close dependencies.
5. Grace period is long enough for the workload while meeting deployment timing needs.
6. Tested `docker stop` and verified logs, exit code, and shutdown duration.
7. Checked for overrides from the Docker CLI or Compose.
8. Avoided using `SIGKILL` or `SIGSTOP` as default shutdown signals.

## 13. Conclusion

STOPSIGNAL declares the signal the container runtime uses to ask the main process to exit. The common default is `SIGTERM`; select `SIGINT`, `SIGQUIT`, or another signal only when the application documents and tests that shutdown behavior explicitly.

Safe shutdown requires three pieces working together: the right signal, the main process receiving the signal, and an adequate grace period for cleanup. Use exec form or a wrapper with proper signal forwarding, inspect image and container configs with `docker inspect`, and test container shutdown in a lab environment before deploying to production.
