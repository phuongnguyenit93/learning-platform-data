# Running Application Processes Directly and Avoiding Daemonization Inside Containers

Inside a container, the main process needs to remain running in the foreground so the container runtime can track the application's lifecycle. If a program daemonizes itself, forks into the background, and lets the parent process exit, the runtime may consider the container finished and stop the remaining processes. The proper approach is to let the application run directly as the main process, receive stop signals from the runtime, write logs to stdout/stderr, and exit cleanly.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. This lesson explains the relationship between the main process and the container lifecycle, the role of PID 1, how to write ENTRYPOINT/CMD, signal handling, child process management, and configuring applications that traditionally run as daemons.

## 1. A Container Lives by Its Main Process

A container is not a mini-server that needs to boot a full init system. The container runtime creates an isolated environment and launches a single designated process as the main process. When the main process exits, the container transitions to the exited state; the runtime does not keep the container alive simply because some background process still exists.

Simplified model:

~~~text
Container runtime
       |
       | create container and launch command
       v
PID 1: main process of the container
       |
       +---- handle requests
       +---- write logs to stdout/stderr
       +---- manage child processes if any
       |
       v
Receive SIGTERM -> stop accepting work -> close resources -> exit
~~~

When the main process exits, the runtime records the exit code and the container stops. The container's writable layer and metadata remain unless configured for automatic removal, but processes inside the container do not continue running as an independent service.

This differs from traditional server administration, where a start command returns control to the shell while a daemon keeps running in the background. In a container, the runtime needs a main process with a clear lifecycle to monitor, send signals to, and collect status from.

## 2. How Do Foreground Execution and Daemonization Differ?

A program running in the **foreground** keeps its main process active and does not detach from the terminal or calling process. The runtime can monitor this process, receive its exit code, and send stop signals directly.

A **daemonized** program typically performs operations such as forking, creating a new session, closing file descriptors, or moving execution to the background. The original parent process may exit after the daemon process is spawned. This pattern fits traditional server models, but creates difficulties for the container lifecycle.

Conceptual example:

~~~text
Running in foreground:
container
  └── PID 1: app-server
        └── worker process

Daemonized:
container
  └── PID 1: launcher
        └── app-server forked to background
~~~

In the daemon model, the launcher may exit immediately after spawning app-server. When PID 1 exits, the container terminates and the runtime stops the remaining processes. If the launcher tries to stay alive solely to keep the container running, it becomes a custom process supervisor and must handle signals, exit codes, child processes, and error states properly.

Therefore, use the foreground mode provided by the application instead of asking the application to daemonize itself.

## 3. What Role Does PID 1 Have in a Container?

Each PID namespace has its own process numbering system. The first process in the namespace has PID 1 and holds a special role:

- It is the main process launched and monitored by the runtime.
- It receives stop signals sent to the container by the runtime.
- It is responsible for reaping terminated child processes when they become orphaned and are reparented to PID 1.
- It follows special signal-handling rules compared to ordinary processes in Linux.

An ordinary application process might not be designed to act as PID 1. For example, the application might not register a signal handler for SIGTERM or call wait to reap child processes. In that case, the container may stop slowly, fail to stop properly, or leave zombie processes throughout its lifetime.

A zombie is a process that has terminated, yet its entry in the process table remains because the parent process has not collected its exit status. A zombie no longer consumes CPU like a normal process, but it still occupies an entry in the process table. If an application spawns many child processes and does not reap them, the number of zombies can grow.

Not every container needs a full init system. If the application is a single process and handles signals and child processes properly on its own, it can run directly as PID 1. If the application does not handle this well, a lightweight init shim such as Docker's --init option can be used.

## 4. Using Exec Form for ENTRYPOINT and CMD

Dockerfile supports two ways of declaring commands:

- **Exec form:** uses a JSON array to specify the executable and each argument.
- **Shell form:** writes the command as a string; Docker executes the command through the default shell, usually /bin/sh -c on Linux.

Exec form example:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY service.jar /app/service.jar
USER 10001
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
~~~

Here, the Java process is launched directly as the container's main process. The runtime can send SIGTERM to that process; the JVM can receive the signal and run shutdown hooks if configured appropriately.

Shell form example:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
CMD node server.js
~~~

With shell form, Docker runs a shell as the first process, and the shell launches the child application. The process tree usually looks like:

~~~text
PID 1: /bin/sh -c node server.js
  └── node server.js
~~~

The runtime sends signals to PID 1, which is the shell. The shell does not necessarily forward signals to the Node process the way the application needs. As a result, the application may not receive SIGTERM, forcing Docker to wait out the grace period and then send SIGKILL.

Write using exec form:

~~~dockerfile
CMD ["node", "server.js"]
~~~

Then Node becomes the main process, making signal reception and exit code tracking clearer.

## 5. Combining ENTRYPOINT and CMD

ENTRYPOINT defines the main program; CMD provides the default command or arguments. When using exec form, Docker combines the two according to the rule:

~~~dockerfile
ENTRYPOINT ["node", "/app/server.js"]
CMD ["--port", "8080"]
~~~

The equivalent default command is:

~~~text
node /app/server.js --port 8080
~~~

Operators can override the default arguments when creating the container:

~~~bash
docker run --rm my-node-app --port 9090
~~~

Node remains the main process, while the port argument is replaced with the new value. This design lets the image keep a fixed executable while allowing parameters to be configured at run time.

If you need a command that can be completely replaced, CMD is suitable. If you need an executable that is always invoked with replaceable arguments, combine ENTRYPOINT and CMD. Either way, prefer exec form to avoid an unnecessary intermediate shell.

## 6. Using exec in an Entrypoint Script

Some applications need an initialization script before starting, such as creating directories, validating environment variables, rendering configuration, or waiting for mounts to be ready. In such cases, an entrypoint script can be used, but the script should replace itself with the application via the **exec** command.

Example:

~~~sh
#!/bin/sh
set -e

if [ -n "$APP_CONFIG_TEMPLATE" ]; then
  envsubst < "$APP_CONFIG_TEMPLATE" > /app/config.yml
fi

exec "$@"
~~~

Dockerfile:

~~~dockerfile
FROM alpine:3.20
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh
WORKDIR /app
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["./server"]
~~~

The exec command replaces the shell script with the specified process, so the application becomes PID 1. The shell is no longer sitting in the middle intercepting signals instead of the application.

If exec is omitted:

~~~sh
"$@"
~~~

the script remains the parent process and the application is a child process. When the runtime sends SIGTERM to the script, the script must actively forward the signal, wait for the child process to finish, and return the right exit code. If complex handling is unnecessary, using exec is simpler and more predictable.

The entrypoint script should also avoid running the application in the background with **&** and then exiting. Doing so can cause the container to terminate right after the script finishes, before the application serves work.

## 7. Handling Stop Signals and Exiting Cleanly

When running **docker stop**, Docker sends the default stop signal, SIGTERM, to the container's main process. Docker waits for a grace period; if the process has not exited yet, the engine sends SIGKILL.

Example:

~~~bash
docker stop --time 30 api-service
~~~

The application should handle SIGTERM to:

1. Stop accepting new requests or work.
2. Mark the instance as no longer accepting work if a readiness mechanism exists.
3. Complete or reject in-flight work according to policy.
4. Close database, message broker, and socket connections.
5. Flush buffers and persist necessary state.
6. Reap child processes if the application spawns workers.
7. Exit before the grace period expires.

If the application needs a different signal, the Dockerfile can declare STOPSIGNAL:

~~~dockerfile
STOPSIGNAL SIGQUIT
~~~

Only set STOPSIGNAL when the application actually understands and handles that signal. SIGTERM is a common choice; changing the signal without updating application behavior can cause shutdown to behave unexpectedly.

In orchestration systems, the grace period must be long enough for the application to finish shutting down. If the application is frequently killed with SIGKILL due to slow shutdown, investigate shutdown hooks, in-flight requests, hung connections, and wait times before simply increasing the timeout.

## 8. When Is an Init Shim Like --init Needed?

If the main process can spawn child processes but does not reap zombies or forward signals properly, a lightweight init shim can be placed at PID 1. Docker supports the **--init** option:

~~~bash
docker run --init --name worker my-worker:1.0
~~~

An init shim such as tini typically performs basic responsibilities:

- Acting as PID 1 inside the PID namespace.
- Forwarding signals to the application process.
- Reaping terminated child processes to prevent zombies.
- Monitoring the application process and reflecting its exit status.

The application then runs as a child process of the init shim:

~~~text
PID 1: init shim
  └── PID 2: application
        ├── worker child
        └── helper child
~~~

With Docker Compose, init can be enabled:

~~~yaml
services:
  worker:
    image: my-worker:1.0
    init: true
~~~

An init shim is useful when an application has many child processes or its runtime does not fully handle process reaping. It does not replace the application's responsibility to shut down properly, close resources, and return meaningful exit codes.

There is no need to add a full init system just to keep the container alive. If there is only a single application process, running it directly in the foreground is usually simpler.

## 9. Configuring Applications That Typically Run as Daemons

Many server programs have dedicated foreground options:

| Software | How to Run in a Container | Notes |
|---|---|---|
| Nginx | **nginx -g 'daemon off;'** | Do not fork into background |
| Apache HTTP Server | **httpd -DFOREGROUND** | Keep server process in foreground |
| Redis | **redis-server --daemonize no** | Disable daemon mode |
| Supervisord | **supervisord -n** | Run supervisor in foreground if multi-process management is truly needed |
| Node.js | **node server.js** | Run the Node process directly |
| Java | **java -jar app.jar** | JVM runs as the main process |
| Gunicorn | **gunicorn --workers 4 module:app** | Do not use daemonizing options |

Dockerfile example for Nginx:

~~~dockerfile
FROM nginx:alpine
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
~~~

Dockerfile example for Redis:

~~~dockerfile
FROM redis:7
CMD ["redis-server", "--daemonize", "no"]
~~~

Official images usually already configure the appropriate foreground mode. When building custom images or overriding default commands, check the documentation for your software version to select the exact foreground option.

## 10. Should One Container Run Multiple Processes?

A common principle is that each container focuses on one service or one primary role. This makes lifecycles, logs, scaling, health checks, and resources easier to manage. However, there is no absolute rule that a container is only allowed to have one process.

Some scenarios may require tightly coupled processes:

- An application needs a helper process to handle auxiliary tasks.
- The main process needs a local agent or proxy sidecar running inside the same container.
- An image packages a legacy service with multiple processes that must start together.

If running multiple processes in the same container, a suitable process supervisor or init must serve as PID 1. The supervisor must:

- Start each process with clear configuration.
- Monitor the status and exit code of each process.
- Forward stop signals to child processes.
- Wait for processes to terminate and reap them.
- Decide whether the container should exit when an essential process fails or apply an internal restart policy.
- Write logs to stdout/stderr or forward them to an observable logging system.

Do not create a shell script that starts multiple commands in the background and waits indefinitely without monitoring their status. If an essential process dies, the container may remain in the running state even though the actual service is broken.

## 11. Logs and Health Checks When Running Processes in the Foreground

Containerized applications should write operational logs to stdout and stderr so the runtime or deployment platform can collect them:

~~~bash
docker logs --follow api-service
~~~

Avoid writing logs only to files inside the writable layer without proper mounting, rotation, and collection mechanisms. When a container is removed, the writable layer can be discarded and logs lost with it.

Health checks help assess application state beyond whether the process is still alive:

~~~dockerfile
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD wget -q -O - http://127.0.0.1:8080/health || exit 1
~~~

A health check does not replace running in the foreground. The main process must still remain running and handle signals; the health check merely supplements with a signal about the application's readiness to serve.

A process may be running while the health check reports unhealthy. Conversely, a health check succeeding at one point does not guarantee the application will keep working. Combine process status, logs, health checks, and external monitoring to evaluate the service.

## 12. Hands-On Comparison: Foreground vs. Daemonization

Create a test Dockerfile:

~~~dockerfile
FROM alpine:3.20
CMD ["sh", "-c", "while true; do date; sleep 5; done"]
~~~

Build and run in the foreground:

~~~bash
docker build -t foreground-demo:1.0 .
docker run --name foreground-demo foreground-demo:1.0
~~~

The shell process keeps the container active and prints the time periodically. Open another terminal to inspect:

~~~bash
docker ps --filter name=foreground-demo
docker top foreground-demo
~~~

Stop the container:

~~~bash
docker stop --time 10 foreground-demo
~~~

For a daemonization example, use a program with a fork/background option and observe the parent process exiting. When the main process exits, the container transitions to exited; any remaining processes inside the container are not kept alive by the runtime as an independent service.

You can observe the exit code and finish timestamp:

~~~bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} finished={{.State.FinishedAt}}' \
  foreground-demo
~~~

This exercise demonstrates the relationship between the main process and container status. When finished, remove the test container and image:

~~~bash
docker rm foreground-demo
docker image rm foreground-demo:1.0
~~~

## 13. Common Errors When Applications Daemonize

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Container exits immediately after startup | Parent process daemonizes and exits | Use the application's foreground mode |
| Container is running but no service responds | Shell or wrapper remains alive while child app died | Use exec form, monitor main process exit code |
| docker stop waits until timeout then sends SIGKILL | PID 1 does not receive or forward SIGTERM | Use exec form, fix entrypoint script and signal handler |
| Many zombie processes | PID 1 does not reap child processes | Fix application or use an init shim such as --init |
| Logs do not appear in docker logs | Application writes to files or redirects logs in background | Configure logging to stdout/stderr |
| Container does not exit when application fails | Wrapper or supervisor fails to detect essential process death | Track child processes and propagate appropriate exit status |
| Shutdown loses data | Application does not handle SIGTERM or grace period is too short | Implement graceful shutdown and persist data durably |

## 14. Checklist for Preparing the Application Process

Before releasing an image, verify:

- The main command runs in the foreground and does not daemonize itself.
- ENTRYPOINT/CMD use exec form where appropriate.
- If an entrypoint script is used, it uses exec to replace itself with the application.
- The main process handles SIGTERM and exits cleanly.
- The grace period is sufficient for the application to complete shutdown.
- The application writes logs to stdout/stderr or has a clear collection mechanism.
- Child processes are reaped; use an init shim if the application does not handle this well.
- If running multiple processes, a supervisor manages status and signals.
- Health checks reflect the application's ability to serve traffic.
- Data that must persist is stored on volumes or durable storage, not dependent on the writable layer.
- Do not use a dummy process or infinite loop solely to keep the container in a running state.

## Conclusion

The container runtime monitors the main process to determine the container's lifecycle. Running the application directly in the foreground allows the runtime to send signals, capture exit codes, and track status clearly. Use exec form for ENTRYPOINT/CMD, end entrypoint scripts with exec, and configure daemons to run in the foreground to avoid intermediate shells or premature parent exit. PID 1 must handle signals and reap child processes; if the application does not handle this well, an init shim such as --init can be used. Combined with graceful shutdown, stdout/stderr logging, and health checks, the application will operate much more predictably in containers.
