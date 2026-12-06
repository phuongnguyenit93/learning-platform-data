# Roles of ENTRYPOINT, CMD, and Runtime Overrides

## 1. Objectives and scope

A Dockerfile describes how an application is packaged into an image. When a container is created from an image, the runtime needs to know which process to start and what default arguments to pass to that process. The two key instructions for configuring this behavior are **ENTRYPOINT** and **CMD**.

ENTRYPOINT defines the main program the image is designed to run. CMD provides the default command or default arguments for that program. When running a container, an operator can override CMD by passing a command or arguments after the image name; when needing to replace the main program itself, the `--entrypoint` option can be used.

This lesson belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, where learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while distinguishing containers from virtual machines. Learners also practice building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. ENTRYPOINT and CMD serve as the bridge between the built image and the actual process when a container starts.

After this lesson, learners will be able to:

- Explain the purpose of ENTRYPOINT and CMD.
- Distinguish exec form from shell form.
- Predict the actual command executed when combining ENTRYPOINT, CMD, and `docker run` arguments.
- Override the default command or main program when running a container.
- Design Dockerfiles with clear startup behavior, proper signal handling, and easy operability.

## 2. ENTRYPOINT and CMD solve two different roles

### 2.1. ENTRYPOINT specifies the main program

ENTRYPOINT defines the main executable or program that the container will launch. It reflects the purpose of the image. For example:

- An API image may always launch the server.
- A worker image may always launch the message consumer process.
- A CLI tool image may always launch a CLI executable, while users pass subcommands or flags.
- An image-processing image may launch a converter binary, while arguments specify input and output files.

If an image is designed to always run a specific program, ENTRYPOINT locks that program into the image configuration.

### 2.2. CMD provides defaults

CMD has three common uses:

1. Declaring the default command if the image has no ENTRYPOINT.
2. Providing default arguments to an exec-form ENTRYPOINT.
3. Declaring a default command in shell form.

For example, a server image can declare the main program and default arguments:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--server.port=8080"]
~~~

When running the image without extra arguments, the actual command is equivalent to:

~~~bash
java -jar /app/app.jar --server.port=8080
~~~

ENTRYPOINT acts as the main program; CMD supplies default arguments. When running the container with new arguments, the default CMD arguments are replaced.

### 2.3. Comparison table

| Instruction | Main role | When running `docker run IMAGE` | When arguments follow `IMAGE` |
|---|---|---|---|
| ENTRYPOINT | Selects the main program | Executed | With exec form, still runs and receives new arguments |
| CMD | Provides default command or arguments | Used if not overridden | Replaced by user-supplied arguments |
| ENTRYPOINT + CMD | Main program and default flags | ENTRYPOINT runs with CMD arguments | ENTRYPOINT runs with new arguments replacing CMD |

You can think of ENTRYPOINT as the contract for the program the image provides, and CMD as the set of defaults users can customize per run.

## 3. Exec form and shell form

Both ENTRYPOINT and CMD can be written in exec form or shell form. The syntax directly affects how Docker spawns processes and passes arguments.

### 3.1. Exec form

Exec form uses a JSON array where each element is a separate argument:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--server.port=8080"]
~~~

Docker launches the executable directly without inserting a default shell in between. Elements are passed as independent arguments, so spaces within an element are preserved for that argument.

Exec form is usually the right choice for the container's main process because:

- The application process can become PID 1 in the PID namespace.
- Runtime signals go straight to the main process.
- There is no intermediate shell that needs to forward signals.
- Argument parsing is explicit and less shell-dependent.

Exec form does not automatically perform shell environment variable expansion or command substitution. The following example does not auto-expand `PORT`:

~~~dockerfile
CMD ["app-server", "--port", "$PORT"]
~~~

The application will receive the literal string `$PORT` unless something else expands it. If environment variables are needed, have the application read them directly or invoke a shell deliberately.

### 3.2. Shell form

Shell form writes the command as a normal string:

~~~dockerfile
ENTRYPOINT java -jar /app/app.jar
CMD java -jar /app/app.jar --server.port=8080
~~~

On Linux, shell form usually executes via `/bin/sh -c`. The shell parses the command string, supporting features like environment variables, shell operators, and redirection.

Example:

~~~dockerfile
CMD echo "Starting service on port $PORT"
~~~

Here the shell can expand the `PORT` environment variable when the container starts.

Shell form has several important consequences:

- The shell typically becomes the main process instead of the application executable.
- Signals sent to PID 1 may not be forwarded as the application expects.
- If ENTRYPOINT uses shell form, CMD and arguments passed on `docker run` will not be appended in the normal way; they are ignored.
- String syntax can depend on the shell and requires careful quoting.

Therefore, for long-running servers or workers, prefer exec form. Use shell form when shell processing is truly needed and signal forwarding has been explicitly designed.

### 3.3. Comparing the two forms

| Criterion | Exec form | Shell form |
|---|---|---|
| Syntax | `["executable", "arg1"]` | `executable arg1` |
| Intermediate shell | None by default | Yes, usually `/bin/sh -c` on Linux |
| Shell variable expansion | Not automatic | Supported |
| Signal delivery | Executable receives signals directly if PID 1 | Shell may hold PID 1 and fail to forward signals |
| Combining `docker run` args | Follows ENTRYPOINT/CMD rules | Limited; shell-form ENTRYPOINT ignores CMD and runtime args |
| Best suited for | Main processes, servers, workers, CLIs | Short commands needing shell syntax or controlled wrappers |

## 4. Rules for combining ENTRYPOINT and CMD

### 4.1. Without ENTRYPOINT

When only CMD is present, CMD defines the default command:

~~~dockerfile
FROM alpine:3.20
CMD ["date"]
~~~

Run the image:

~~~bash
docker run --rm clock-image
~~~

Docker runs `date`. If a command is passed after the image name:

~~~bash
docker run --rm clock-image echo "Hello from container"
~~~

The `echo` command replaces the default CMD. Docker does not append `echo` after `date`.

### 4.2. Exec-form ENTRYPOINT with exec-form CMD

This is the standard combination for an image with a fixed main program and default arguments:

~~~dockerfile
FROM alpine:3.20
ENTRYPOINT ["printf", "%s\n"]
CMD ["Hello from image"]
~~~

Run the image without arguments:

~~~bash
docker run --rm message-image
~~~

The actual command is equivalent to:

~~~bash
printf "%s\n" "Hello from image"
~~~

Pass a new argument:

~~~bash
docker run --rm message-image "Hello from runtime"
~~~

The actual command is equivalent to:

~~~bash
printf "%s\n" "Hello from runtime"
~~~

Arguments passed after the image name replace CMD. ENTRYPOINT is preserved and receives the new arguments.

### 4.3. Exec-form ENTRYPOINT with parameter-list CMD

A server application might use:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--server.port=8080", "--spring.profiles.active=prod"]
~~~

With default execution, Java receives both arguments. When wanting a different port:

~~~bash
docker run --rm orders-api:1.0 --server.port=9090
~~~

The runtime command replaces the entire default CMD. The result is equivalent to:

~~~bash
java -jar /app/app.jar --server.port=9090
~~~

The default `--spring.profiles.active=prod` parameter is no longer passed. If you want to keep the profile and only change the port, pass both required arguments:

~~~bash
docker run --rm orders-api:1.0 --server.port=9090 --spring.profiles.active=prod
~~~

### 4.4. Shell-form ENTRYPOINT

Example:

~~~dockerfile
ENTRYPOINT java -jar /app/app.jar
CMD ["--server.port=8080"]
~~~

Because ENTRYPOINT uses shell form, the shell runs the command string. CMD is not appended as arguments the way exec form works; Docker ignores CMD and arguments passed after the image name for a shell-form ENTRYPOINT.

If a shell is needed to expand variables or run logic, write an entrypoint script and end with `exec` to replace the shell with the application:

~~~dockerfile
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["--server.port=8080"]
~~~

Script contents:

~~~sh
#!/bin/sh
set -e

APP_HOME=/app
cd "$APP_HOME"

exec java -jar app.jar "$@"
~~~

The script receives CMD or runtime arguments via `"$@"`, then uses `exec` to replace the shell with the Java application. The application then becomes the main process and receives signals directly.

## 5. Overriding commands when running a container

There are two distinct operations: overriding default CMD arguments and replacing ENTRYPOINT.

### 5.1. Overriding CMD with arguments after the image name

Given an image:

~~~dockerfile
ENTRYPOINT ["python", "/app/worker.py"]
CMD ["--queue", "default"]
~~~

Default run:

~~~bash
docker run --rm worker-image
~~~

Equivalent to:

~~~bash
python /app/worker.py --queue default
~~~

Override arguments:

~~~bash
docker run --rm worker-image --queue priority
~~~

Equivalent to:

~~~bash
python /app/worker.py --queue priority
~~~

Docker keeps ENTRYPOINT and replaces CMD with the arguments passed after the image name. If the application needs multiple options, pass all required options explicitly.

### 5.2. Replacing ENTRYPOINT with --entrypoint

When needing to run a different program inside the image, use `--entrypoint`:

~~~bash
docker run --rm --entrypoint /bin/sh worker-image -c 'ls -la /app'
~~~

This command replaces the ENTRYPOINT declared in the image with `/bin/sh`. Arguments after the image name are passed to the replacement program—in this example, `-c` and the command string.

The `--entrypoint` option is commonly used to:

- Open a shell for debugging in images that include a shell.
- Run diagnostic tools or migrations.
- Perform a one-off maintenance task.
- Inspect the filesystem and configuration when the main application fails to start.

Minimal images may not contain `/bin/sh`, `bash`, or utilities like `ls`. In that case, use tools available in the image or an appropriate debug image.

When replacing ENTRYPOINT, explicitly pass the command/arguments to execute. Do not assume the default CMD will still combine the same way it did with the original ENTRYPOINT.

### 5.3. Distinguishing the three ways to run

Suppose an image defines:

~~~dockerfile
ENTRYPOINT ["app"]
CMD ["serve", "--port", "8080"]
~~~

| Command | Actual program and arguments |
|---|---|
| `docker run my-image` | `app serve --port 8080` |
| `docker run my-image migrate` | `app migrate` |
| `docker run my-image serve --port 9090` | `app serve --port 9090` |
| `docker run --entrypoint sh my-image -c 'echo test'` | `sh -c 'echo test'` |

Quick rule of thumb: anything after the image name replaces CMD; `--entrypoint` replaces ENTRYPOINT. Both can be used together if you want to replace both the main program and its arguments.

## 6. ENTRYPOINT and CMD across image types

### 6.1. Server application images

Servers typically have a fixed main program while flags may vary by environment:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar

ENV JAVA_OPTS=""
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--server.port=8080"]
~~~

In this example, ENTRYPOINT runs Java directly and CMD supplies the default port. Note that `JAVA_OPTS` defined as ENV is not automatically injected into the Java command in exec form. To support JVM options, use a wrapper script or declare individual arguments explicitly according to a clear design.

### 6.2. CLI images

CLI images typically set ENTRYPOINT to the tool and CMD to a default subcommand or flag:

~~~dockerfile
FROM alpine:3.20
RUN apk add --no-cache curl
ENTRYPOINT ["curl"]
CMD ["--help"]
~~~

Running with defaults displays help:

~~~bash
docker run --rm curl-tool
~~~

Pass a URL to replace CMD:

~~~bash
docker run --rm curl-tool https://example.com
~~~

This design allows the image to behave like a reusable CLI command in scripts or pipelines.

### 6.3. Worker images

Workers usually run continuously and accept queue or concurrency settings via arguments:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY worker.py .

ENTRYPOINT ["python", "/app/worker.py"]
CMD ["--queue", "default", "--concurrency", "4"]
~~~

You can spawn a worker on another queue:

~~~bash
docker run --rm worker-image --queue priority --concurrency 8
~~~

Worker applications should handle stop signals to stop polling new messages, finish or requeue in-flight messages, and close connections before the runtime grace period expires.

## 7. Overriding in Compose and Kubernetes

Beyond `docker run`, deployment platforms also allow overriding startup configuration.

### 7.1. Docker Compose

In Compose, the `entrypoint` field overrides the image's ENTRYPOINT; the `command` field overrides the image's CMD. Example:

~~~yaml
services:
  api:
    image: registry.example.com/team/orders-api:1.0
    command: ["--server.port=9090"]

  migration:
    image: registry.example.com/team/orders-api:1.0
    entrypoint: ["java", "-jar", "/app/app.jar"]
    command: ["--spring.main.web-application-type=none", "db-migrate"]
~~~

The `api` service preserves the image's main program and replaces CMD arguments. The `migration` service specifies its own main program and arguments. String and list syntax behave differently; for commands requiring exact argument control, prefer list syntax.

### 7.2. Kubernetes

In a Pod spec, the `command` field overrides the image's ENTRYPOINT and the `args` field overrides CMD. If omitted, Kubernetes uses the defaults from the image.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
spec:
  containers:
    - name: api
      image: registry.example.com/team/orders-api:1.0
      args:
        - "--server.port=9090"
~~~

Because the example sets only `args`, it preserves the image's ENTRYPOINT and replaces CMD. If `command` is specified, Kubernetes uses the new `command` instead of ENTRYPOINT. Treat `command` and `args` as two separate fields to avoid accidentally dropping the default startup program.

## 8. Inspecting image and container startup configuration

### 8.1. Inspecting image config

You can view Entrypoint and Cmd configured in an image with:

~~~bash
docker image inspect orders-api:1.0
~~~

In the JSON output, pay attention to:

- `.Config.Entrypoint`: list of executable and arguments from ENTRYPOINT.
- `.Config.Cmd`: default command or arguments from CMD.
- `.Config.WorkingDir`: default working directory.
- `.Config.User`: default process user.
- `.Config.Env`: default environment variables declared in the image.

You can query the two startup fields individually:

~~~bash
docker image inspect --format '{{json .Config.Entrypoint}}' orders-api:1.0
docker image inspect --format '{{json .Config.Cmd}}' orders-api:1.0
~~~

### 8.2. Inspecting container configuration after creation

~~~bash
docker inspect orders-api
~~~

Image config represents packaged defaults. Container config reflects the configuration when the container was created, which may have been overridden by the run command or deployment platform. When investigating the actual command executed, inspect both along with process status.

Other useful fields include `.Path` and `.Args` in container metadata depending on the Docker version, plus status, exit code, and start/finish timestamps. You can run:

~~~bash
docker inspect --format 'Path={{.Path}} Args={{json .Args}}' orders-api
~~~

### 8.3. Viewing processes inside a container

~~~bash
docker top orders-api
~~~

This command shows container processes from the host's perspective. If the image includes `ps`, you can inspect from inside:

~~~bash
docker exec orders-api ps -ef
~~~

Not every production image includes a shell or `ps`. Lacking debug tools in a minimal image is normal; use `docker top`, `inspect`, logs, or host observability tools instead.

## 9. Common design mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Arguments passed after image name have no effect | ENTRYPOINT uses shell form | Switch to exec form or a wrapper script that forwards arguments |
| Application does not receive SIGTERM | Shell became PID 1 and did not forward signal | Use exec form or end the wrapper script with `exec` |
| Environment variable appears literally as `$PORT` | Used exec form expecting shell variable expansion | Have the application read ENV directly or use a deliberate shell wrapper |
| Default arguments disappear when running container | Arguments after image name replace entire CMD | Re-pass all arguments you want to keep |
| Container runs the wrong program during debugging | `--entrypoint` replaced the main program | Use only when intending to replace ENTRYPOINT; explicitly pass command and flags |
| Entrypoint script exits before the application | Script did not use `exec` or wait on child processes | Use `exec` or manage child processes with an init/supervisor |
| CLI image is awkward with multiple subcommands | ENTRYPOINT/CMD does not match CLI interface | Set ENTRYPOINT to executable, CMD to default subcommand, or omit CMD |
| Dockerfile has multiple CMD/ENTRYPOINT lines | Only the last instruction of each kind takes effect | Keep one clear CMD and one clear ENTRYPOINT |

### Mistake 1: using shell form for a server

Dockerfile:

~~~dockerfile
ENTRYPOINT java -jar /app/app.jar
CMD ["--server.port=8080"]
~~~

The application may not receive arguments as expected because a shell-form ENTRYPOINT ignores CMD. Additionally, the shell can hold PID 1 and fail to forward signals properly. Proper fix:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--server.port=8080"]
~~~

### Mistake 2: thinking runtime arguments append to CMD

Image:

~~~dockerfile
ENTRYPOINT ["app"]
CMD ["serve", "--port", "8080"]
~~~

Command:

~~~bash
docker run my-image migrate
~~~

The result is `app migrate`, not `app serve --port 8080 migrate`. Runtime arguments replace the default CMD. If other parameters are needed, supply them completely per the application interface.

### Mistake 3: entrypoint script does not replace the shell

Script:

~~~sh
#!/bin/sh
set -e
/app/start-server
~~~

The shell remains the script process and the application runs as a child process. When the script exits or receives a signal, forwarding and waiting depend on how the script is written. If the application needs to be PID 1, use:

~~~sh
#!/bin/sh
set -e
exec /app/start-server "$@"
~~~

## 10. Workflow for designing ENTRYPOINT and CMD

When creating a new image, follow these steps:

1. **Identify the image type:** server, worker, CLI, or one-off utility image.
2. **Choose the main program:** if the image has one primary executable, declare it with exec-form ENTRYPOINT.
3. **Choose sensible defaults:** use CMD for default flags or an overridable default command.
4. **Define the override interface:** specify which arguments users pass after the image name and when `--entrypoint` is needed.
5. **Handle environment variables:** have the application read ENV or use a wrapper script if shell expansion is required.
6. **Handle signals:** ensure the main process receives SIGTERM and shuts down cleanly within the timeout; use `exec` in wrappers.
7. **Verify configuration:** inspect the image and container to confirm Entrypoint, Cmd, Path, and Args.
8. **Test runtime scenarios:** default run, argument override, replacing ENTRYPOINT, running debug commands, and stopping the container.

You can verify using a test matrix:

| Scenario | Question to confirm |
|---|---|
| `docker run IMAGE` | Does the default command run properly? |
| `docker run IMAGE ARG...` | Is CMD replaced properly and does ENTRYPOINT receive the arguments? |
| `docker run --entrypoint CMD IMAGE ARG...` | Is the main program replaced as intended? |
| Using environment variables | Do ENV values reach the application properly? |
| Sending SIGTERM | Does the main process receive the signal and shut down safely? |
| Running under Compose/Kubernetes | Do `command`/`args` or `entrypoint`/`command` override the intended fields? |

## 11. Conclusion

ENTRYPOINT defines the main program an image is designed to run; CMD supplies the default command or arguments. With exec-form ENTRYPOINT combined with exec-form CMD, Docker runs ENTRYPOINT and passes CMD as parameters. When users pass arguments after the image name, default CMD arguments are replaced. The `--entrypoint` option replaces the main program and is typically used for debugging or special tasks.

Exec form is generally preferred for main processes because it avoids an intermediate shell, keeps argument passing explicit, and delivers signals directly to the application. Shell form is useful when shell syntax or variable expansion is needed, provided signal forwarding and argument handling are accounted for. If using an entrypoint script, use `exec` to replace the shell with the application.

Well-designed ENTRYPOINT and CMD give images a consistent startup interface, straightforward deployment overrides, easy debugging, and safe shutdown. Always inspect both image and container configurations, test override scenarios, and confirm the main process receives the expected arguments and signals in a real runtime environment.
