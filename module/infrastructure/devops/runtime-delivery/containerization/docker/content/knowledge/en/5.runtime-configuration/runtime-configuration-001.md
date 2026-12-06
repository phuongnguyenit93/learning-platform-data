# Passing Commands and Arguments When Running an Image

## 1. From Image to Container Startup Command

A Docker image contains a filesystem and default configuration to start an application. When creating a container from an image, Docker Engine combines **configuration inside the image** with **runtime parameters** to determine the executable program, argument list, and runtime settings. The startup command is typically the container's main process, so it determines both serving behavior and container lifecycle.

For example, an image containing Python can be designed to run an HTTP server on port 8000 by default. Operators can change the serving port when creating a new container without editing the Dockerfile or rebuilding the image.

Three questions must be distinguished:

1. **Which program runs?** For example, `python`, `nginx`, `java`, or `/app/server`.
2. **Which arguments are passed to that program?** For example, `--port 8080`, `--config /etc/app/config.yml`.
3. **Which runtime settings does Docker use?** For example, published ports, environment variables, mounts, networks, user, and resource limits.

Program arguments differ from Docker CLI options. Separating these two properly helps avoid errors such as `unknown flag`, the application exiting immediately, or the container running without serving on the expected port.

```mermaid
flowchart LR
    A["Image: ENTRYPOINT, CMD, and metadata"] --> D["Docker Engine"]
    B["docker run: OPTIONS"] --> D
    C["docker run: COMMAND and ARG..."] --> D
    D --> E["Container configuration + main process"]
    E --> F["Application receives argv, env, and runtime resources"]
```

## 2. `docker run` Syntax: A Critical Separator

```text
docker run [OPTIONS] IMAGE [COMMAND] [ARG...]
           ^^^^^^^       ^^^^^^^^^^^^^^^^^
           Docker options  application command/arguments
```

Different positions carry different meanings:

| Component | Example | Who handles it? |
|---|---|---|
| `docker run` | `docker run` | Docker CLI requests creating and running a container. |
| `[OPTIONS]` | `--name web -d -p 8080:80 -e APP_ENV=prod` | Used by Docker Engine/CLI to configure the container. |
| `IMAGE` | `alpine:3.20` or `demo/http-args:1` | Specifies the image used to create the container. |
| `[COMMAND]` | `sh`, `echo`, or an argument for ENTRYPOINT | Can replace the image's `CMD` configuration. |
| `[ARG...]` | `-c 'echo hi'`, `--port 9000` | Passed to the final command running inside the container. |

Example of executing a simple command:

```bash
docker run --rm alpine:3.20 echo "Xin chao Docker"
```

Here `--rm` is a Docker option: remove the container when it exits. The part `echo "Xin chao Docker"` is the command run inside the container. Because the default Alpine image has no ENTRYPOINT forcing a specific application, `echo` is used as the main program.

By contrast, the following command does **not** enable interactive mode or attach a TTY:

```bash
docker run --rm alpine:3.20 -it sh
```

Because `-it` comes **after the image name**, Docker treats it as the name of the program to run (when the image has no ENTRYPOINT), resulting in an error like `executable file not found`. Correct form:

```bash
docker run --rm -it alpine:3.20 sh
```

Options such as `-e`, `-p`, `-v`, `--mount`, `--user`, `--workdir`, and `--memory` also belong to `[OPTIONS]`, so place them before `IMAGE`. After the image is the position reserved for application commands and arguments.

## 3. Two Default Components in an Image: `CMD` and `ENTRYPOINT`

A Dockerfile commonly uses two instructions to define the startup command:

- **`CMD`** provides the **default command**, or **default arguments** for an existing `ENTRYPOINT`. The `[COMMAND] [ARG...]` part after the image name in `docker run` can replace `CMD`.
- **`ENTRYPOINT`** specifies the **default executable** that the image intends to use. When using exec form, arguments from `CMD` or from after `IMAGE` are appended to `ENTRYPOINT`.

Example:

```dockerfile
FROM python:3.13-slim
WORKDIR /app
ENTRYPOINT ["python", "-m", "http.server"]
CMD ["8000", "--bind", "0.0.0.0"]
```

When creating a container without adding a command after the image, Docker runs the equivalent of:

```text
python -m http.server 8000 --bind 0.0.0.0
```

When adding arguments after the image:

```bash
docker run --rm demo/http-args:1 9000 --bind 0.0.0.0
```

Docker uses `ENTRYPOINT` from the image and **replaces the entire default `CMD`** with the list `["9000", "--bind", "0.0.0.0"]`:

```text
python -m http.server 9000 --bind 0.0.0.0
```

It does not just replace port 8000 with 9000: **the entire CMD list is replaced**. If you only pass `9000`, the default option `--bind 0.0.0.0` is also gone, and the bind behavior falls back to the application's default.

### 3.1. Command Combination Rules Table

| `ENTRYPOINT` in image | `CMD` in image | Part after IMAGE name at runtime | Executed command (effective) |
|---|---|---|---|
| None | `["echo", "default"]` | None | `echo default` |
| None | `["echo", "default"]` | `echo new` | `echo new` |
| `["echo"]` | `["default"]` | None | `echo default` |
| `["echo"]` | `["default"]` | `new` | `echo new` |
| `["python", "-m", "http.server"]` | `["8000", "--bind", "0.0.0.0"]` | `9000 --bind 0.0.0.0` | `python -m http.server 9000 --bind 0.0.0.0` |
| `["python", "-m", "http.server"]` | `["8000"]` | `--help` | `python -m http.server --help` |

The rows above assume **exec form (JSON array)** for `ENTRYPOINT` and `CMD`. Shell form has differences that need to be examined separately in the next section.

Practical rules:

- Image with only `CMD`: you can replace **both the program and arguments** by writing a new command after `IMAGE`.
- Image with exec-form `ENTRYPOINT` and `CMD`: the part after `IMAGE` replaces **`CMD`**, and is then **appended to `ENTRYPOINT`**.
- To replace `ENTRYPOINT` completely: use the Docker option `--entrypoint` **before** the image name.
- If you need a stable startup command while allowing users to change parameters, pairing `ENTRYPOINT` for the executable with `CMD` for default values is usually convenient.

## 4. Exec Form and Shell Form: Different Ways Arguments Are Passed

Dockerfile supports two common forms:

### 4.1. Exec form — JSON array form

```dockerfile
ENTRYPOINT ["python", "-m", "http.server"]
CMD ["8000", "--bind", "0.0.0.0"]
```

Each element is **an `argv` element**, not a shell command snippet. In the example, the executable is `python`, while `-m`, `http.server`, `8000`, `--bind`, and `0.0.0.0` are separate arguments.

Advantages: spaces inside an argument can be preserved without a shell splitting tokens; the main process usually receives signals directly; clearer when inspecting with `docker inspect`.

Exec form **does not invoke a shell automatically**, so expressions like `$PORT`, `*.txt`, `&&`, or `>` are not expanded as shell syntax:

```dockerfile
# This is the literal string "$PORT" when no shell processes it.
CMD ["echo", "$PORT"]
```

The command above does not read the container's `PORT` environment variable. For the application to read `PORT`, let the application read its environment directly. Only invoke a shell explicitly if shell features are truly needed.

### 4.2. Shell form

```dockerfile
CMD echo "Start app"
```

On Linux, shell form is typically executed via `/bin/sh -c`. Thus syntax such as `$VAR`, pipelines, and redirection can be processed by the shell. However, if the shell becomes PID 1 and does not forward signals to the child application, `docker stop` may not stop the application cleanly.

```dockerfile
# Shell form: places a shell in front of the application.
ENTRYPOINT python -m http.server 8000 --bind 0.0.0.0
```

With **shell-form `ENTRYPOINT`**, arguments in `CMD` and arguments written after `IMAGE` **are not passed to the executable inside the shell the way exec-form `ENTRYPOINT` + `CMD` combines them**. Therefore, if you want to change the port using runtime arguments, write `ENTRYPOINT` in **exec form**.

To use a shell for a preparation step while still forwarding signals properly to the application, explicitly call `exec` inside a script:

```sh
#!/bin/sh
set -e
echo "Khoi dong ung dung"
exec python -m http.server "$@"
```

If this script is `ENTRYPOINT`, `"$@"` forwards **each individual argument** from `CMD` or `docker run IMAGE ARG...` to Python; `exec` replaces the shell with the Python process. This is a common pattern for entrypoint scripts, provided the image contains the script with appropriate executable permissions.

### 4.3. Notes on array syntax

```dockerfile
# Correct: JSON array uses double quotes.
CMD ["python", "app.py", "--port", "8000"]

# Not valid JSON:
# CMD ['python', 'app.py']
```

In a Linux container, if you put a path containing spaces into a single exec-form string, it remains **one argument**. Docker does not split `"app.py --port 8000"` into three arguments. As a rule, give each argument its own element in the JSON array.

## 5. Lab 1: Passing Commands Directly to an Existing Image

Prepare the Docker CLI connected to Docker Engine and permission to pull the `alpine:3.20` image if it is not already present locally.

### 5.1. Overriding the default command

```bash
docker run --rm alpine:3.20 echo hello
docker run --rm alpine:3.20 uname -s
docker run --rm alpine:3.20 sh -c 'echo first; echo second'
```

In each command, the part after `alpine:3.20` determines the program running in the container. `sh -c ...` is how you ask **the shell inside the container** to execute a sequence of commands.

`echo` or `uname` finishes very quickly, so the container transitions to a stopped state after printing its output. This is normal: a container does not have to stay running continuously like a web server.

### 5.2. Docker options and program arguments

```bash
# Docker options: -e, --workdir.
# Inside application: sh -c 'pwd; echo "$APP_ENV"'.
docker run --rm -e APP_ENV=staging --workdir /tmp \
  alpine:3.20 sh -c 'pwd; echo "$APP_ENV"'
```

Expected output:

```text
/tmp
staging
```

`--workdir /tmp` sets the process working directory. `-e APP_ENV=staging` injects the environment variable into the container configuration. The shell **inside** the container reads the `APP_ENV` variable passed in by Docker.

With Windows PowerShell, you can run a simpler example on **one line**:

```powershell
docker run --rm -e APP_ENV=staging --workdir /tmp alpine:3.20 printenv APP_ENV
```

Examples breaking lines with `\` at the end of a line use POSIX shell syntax (Linux/macOS); PowerShell does not use `\` for line continuation. For cross-platform use, prefer writing commands on a single line.

## 6. Lab 2: Creating an Image with ENTRYPOINT and CMD

This example lets learners observe how **the same image** runs an HTTP service on multiple different ports.

Create a project directory `http-args` and a `Dockerfile` as follows:

```dockerfile
FROM python:3.13-slim

WORKDIR /srv
RUN printf 'Hello from Docker image\n' > index.html

EXPOSE 8000
ENTRYPOINT ["python", "-m", "http.server"]
CMD ["8000", "--bind", "0.0.0.0"]
```

Explanation:

- `WORKDIR /srv` creates/selects the directory serving HTTP documents; `RUN` creates `index.html` inside the image.
- `ENTRYPOINT` keeps the `python -m http.server` executable fixed.
- `CMD` provides the default arguments `8000 --bind 0.0.0.0`.
- `EXPOSE 8000` is only metadata about the intended port; it **does not publish the port to the host**.
- `python:3.13-slim` is a convenient example; in deployments requiring reproducibility, pin the base image by digest and update in a controlled manner.

### 6.1. Building and inspecting image configuration

In the directory containing the Dockerfile:

```bash
docker build -t demo/http-args:1 .
docker image inspect demo/http-args:1 \
  --format 'ENTRYPOINT={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}'
```

Expected output has a structure equivalent to:

```text
ENTRYPOINT=["python","-m","http.server"] CMD=["8000","--bind","0.0.0.0"]
```

This configuration resides in the **image** before any container exists. Docker Engine combines this metadata with the options of each `docker run` invocation to create the actual process.

### 6.2. Running with default arguments

```bash
docker run -d --rm --name http-default \
  -p 127.0.0.1:8080:8000 demo/http-args:1
docker ps
curl http://127.0.0.1:8080/
```

Expected HTTP response:

```text
Hello from Docker image
```

The actual process runs `python -m http.server 8000 --bind 0.0.0.0`. The `-p 127.0.0.1:8080:8000` option belongs to Docker: it publishes container port 8000 to loopback/port 8080 on the host. It **does not change the port argument** inside Python.

In Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`; you can use `curl.exe http://127.0.0.1:8080/` or `Invoke-WebRequest` to test.

### 6.3. Overriding CMD when running the same image

```bash
docker run -d --rm --name http-custom \
  -p 127.0.0.1:8081:9000 demo/http-args:1 \
  9000 --bind 0.0.0.0
curl http://127.0.0.1:8081/
```

The command has two parts:

- `-p 127.0.0.1:8081:9000`: Docker option, mapping host port 8081 to container port 9000.
- `9000 --bind 0.0.0.0`: replaces the image's `CMD` list, appended to exec-form `ENTRYPOINT`.

Therefore, the final command inside the container is equivalent to:

```text
python -m http.server 9000 --bind 0.0.0.0
```

Both `http-default` and `http-custom` run from **the same image** and serve on two different host ports. There is no need to modify the Dockerfile to change a parameter the application exposes at runtime.

When finished:

```bash
docker stop http-default http-custom
```

Because of `--rm`, Docker removes both containers when stopped; the image remains.

## 7. Overriding ENTRYPOINT When Running a Different Program

Sometimes you need to inspect the runtime inside an image, check the interpreter version, or run a troubleshooting tool **without** using the default executable. Docker provides `--entrypoint`:

```bash
docker run --rm --entrypoint python demo/http-args:1 --version
```

Docker now uses `python` as the new executable and `--version` as its argument:

```text
python --version
```

This command does not start the HTTP server. `--entrypoint` is placed **before `IMAGE`** because it is a Docker option. The value of `--entrypoint` specifies only the executable; do not stuff an entire string `"python --version"` into this value and expect Docker to split it through a shell.

When `--entrypoint` overrides `ENTRYPOINT`, the image's default `CMD` is not preserved in the usual way; you should **explicitly specify the required arguments after the image name**.

Example of opening a shell inside the container to inspect the filesystem:

```bash
docker run --rm -it --entrypoint /bin/sh demo/http-args:1
```

The image must actually contain the `/bin/sh` executable. With minimal or *distroless* images, there may be **no shell**, and this debugging approach will fail. In that case, use appropriate diagnostic tools or observe logs/metadata instead of assuming a shell always exists.

### 7.1. How does `--entrypoint` differ from `docker exec`?

| Command | Behavior |
|---|---|
| `docker run --entrypoint ... IMAGE ...` | **Creates a new container**, starting a new executable instead of the image's `ENTRYPOINT`. |
| `docker exec CONTAINER COMMAND ...` | **Creates an additional process** inside an already running container without replacing the existing main process. |

For example, once `http-default` is running:

```bash
docker exec http-default python --version
```

This command prints the Python version inside the running container without changing the HTTP server's startup command. To change the main command, you usually must **create a new container** from the image with the corresponding runtime configuration.

## 8. When Does the Startup Command Determine Container Termination?

A container's lifecycle is tied to its **main process**. For images without an intermediate init process, the executable starts as PID 1 in the container's PID namespace. If it finishes or errors out, the container transitions to `exited`.

```mermaid
flowchart TD
    A["docker run IMAGE ..."] --> B["Resolve ENTRYPOINT + CMD/ARG"]
    B --> C["Runtime starts main process"]
    C --> D{"Process still running?"}
    D -->|Yes| E["Container running"]
    E --> D
    D -->|No| F["Container exited"]
```

For example, `docker run --rm alpine:3.20 echo hi` does not create a long-lived service: `echo` prints and exits. Conversely, an HTTP server maintains a request-handling loop so the container keeps running.

Docker typically sends `SIGTERM` to the main process on `docker stop`, and may follow up with `SIGKILL` after the timeout expires. To receive signals directly, prefer exec-form `ENTRYPOINT` or a startup script using `exec`. If the application spawns multiple child processes, consider `docker run --init ...` to use a minimal init that assists with signal forwarding and zombie reaping.

Distinguish clearly:

- **`-d`**: detaches the Docker CLI from the terminal; it does not make an application automatically background itself inside the container.
- **`-it`**: combines opening stdin and allocating a pseudo-TTY, suitable for interactive shells.
- **`--restart`**: sets Docker's restart policy for the container; does not alter the executed command.
- **`--rm`**: deletes the container upon exit; omit this option when you need to keep a failed container for investigation.

Do not start the main application with `myserver &` and let the shell exit; the container can stop even though you wanted the server to stay running long-term.

## 9. Passing Values via Arguments or Environment Variables?

Both **argv** and **environment** are process inputs, but they serve different roles:

| Passing method | Example | Characteristics |
|---|---|---|
| Application arguments | `docker run IMAGE --port 9000` | Replaces `CMD` when exec-form `ENTRYPOINT` exists; depends on the CLI defined by the application. |
| Environment variables | `docker run -e APP_ENV=staging IMAGE` | Docker injects `APP_ENV` into the process environment; the application must explicitly read this variable. |
| Working directory | `docker run --workdir /tmp IMAGE pwd` | Docker sets the working directory before running the executable. |
| Process user | `docker run --user 10001:10001 IMAGE ...` | Docker runs the program under the chosen UID/GID, provided it has permissions on required files. |
| Config file via mount | `docker run --mount ... IMAGE --config /path` | File data comes from the mount, while `--config` is an application argument. |

Example of both approaches:

```bash
# Arguments: pass port directly to http.server.
docker run --rm demo/http-args:1 9000 --bind 0.0.0.0

# Environment: Python prints the value of APP_ENV.
docker run --rm --entrypoint python -e APP_ENV=staging \
  demo/http-args:1 -c 'import os; print(os.getenv("APP_ENV"))'
```

In the second example, `-e APP_ENV=staging` must be placed **before the image**, while `-c ...` is an argument to the `python` executable selected via `--entrypoint`. If an application does not read `APP_ENV`, setting that variable does not automatically change its behavior.

### 9.1. Quoting: host shell vs. program inside the container

Before the Docker CLI receives the command, **the host shell** splits arguments and may expand environment variables. Docker then places the received argument list into the container configuration. Only if the command inside the container invokes `sh -c` is there another parsing pass by **the shell inside the container**.

Example in Bash:

```bash
docker run --rm -e MESSAGE="Xin chao" alpine:3.20 \
  sh -c 'printf "%s\n" "$MESSAGE"'
```

In this example, single quotes around the shell program prevent `$MESSAGE` from being **expanded prematurely by the host Bash**; the shell inside the container reads the variable passed in by Docker.

There is no shell in the container when using normal exec form, so `"$MESSAGE"` in `argv` will not automatically turn into the variable's value. Quoting in Windows PowerShell and `cmd.exe` has differences in how quotes are passed to native executables; for complex commands, test on the target deployment shell or put logic into a testable script.

Do not pass passwords, access tokens, or private keys as command-line arguments because they can appear in shell history, process inspection tools, or Docker metadata. Environment variables also carry risk of exposure via `docker inspect` or other tools if unprotected; secrets should be delivered using mechanisms appropriate to the platform and access controls.

## 10. Inspecting Which Command Docker Actually Runs

Compare three layers of information when a container does not behave as expected:

1. **Image defaults**: `ENTRYPOINT`/`CMD` from the Dockerfile.
2. **Created container**: overrides, environment variables, working directory, and runtime options.
3. **Actual process**: running executable, PID, arguments, and logs.

### 10.1. Inspecting image metadata

```bash
docker image inspect demo/http-args:1 \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'
```

### 10.2. Inspecting container configuration and processes

While `http-default` is running:

```bash
docker inspect http-default \
  --format 'Path={{.Path}} Args={{json .Args}}'
docker inspect http-default \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'
docker top http-default
docker logs --tail 30 http-default
```

`Path` and `Args` show the executable and argument list Docker used when starting the container. `docker top` and `docker logs` provide additional evidence of the process and application behavior. The `COMMAND` column in `docker ps` may be truncated, so do not rely solely on that column when you need to inspect exact arguments.

If the container has exited, run `docker ps -a` and `docker inspect` to see the exit code and error. Containers run with `--rm` may already be deleted, so when reproducing failures consider **omitting `--rm`** to preserve diagnostic data.

### 10.3. Checking exit codes

```bash
docker run --name one-shot alpine:3.20 sh -c 'exit 7'
docker inspect --format '{{.State.ExitCode}}' one-shot
docker rm one-shot
```

The expected inspect output is `7`, because the main process returned exit code 7. Aside from application exit codes, Docker CLI commonly uses `125` for Docker/daemon errors, `126` when the specified command cannot be invoked, and `127` when the executable cannot be found. Analyzing logs and error messages remains necessary to conclude the root cause.

## 11. Relationship to Docker Compose and Deployment Workflows

When using Compose, the `command` and `entrypoint` fields also correspond to overriding the image's `CMD` and `ENTRYPOINT`. With the `demo/http-args:1` image already built:

```yaml
services:
  web:
    image: demo/http-args:1
    command: ["9000", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:8081:9000"
```

Compose preserves the image's exec-form `ENTRYPOINT` and uses the `command` list as arguments replacing `CMD`, so the application runs on port 9000 inside the container. Compose's `entrypoint` field can replace the default executable; if setting a different entrypoint, review the corresponding `command` as well. In Compose, a string value for `command` is not automatically interpreted identically to a Dockerfile shell-form `CMD`, so when a shell is needed write `/bin/sh -c` explicitly.

In CI/CD, an image should be built and tested once, then deployed consistently by digest or approved version. Dev/staging/production environments can use **the same image contents** while choosing different runtime arguments, such as port configuration or run mode. Document `ENTRYPOINT`, `CMD`, and override mechanisms in operational documentation so others can reproduce behavior.

When changing `CMD` in a Dockerfile, you must rebuild a new image and create a new container to pick up the configuration. Changing the default command directly at runtime with `docker run IMAGE ...` does not require rebuilding; however, **previously created containers do not automatically receive new arguments**.

## 12. Common Pitfalls and Troubleshooting

| Symptom | Common mistake | How to diagnose and fix |
|---|---|---|
| Docker reports `executable file not found` | Docker option placed after image; wrong executable name or image lacks that program. | Check `IMAGE` position, binary name inside image, and `ENTRYPOINT` with `docker image inspect`. |
| Docker reports `unknown flag` from the application | Passing a Docker option like `-p` after image so it becomes an application argument. | Move Docker options before `IMAGE`; inspect actual startup command. |
| Passing `9000` causes app not to bind as expected | `9000` replaced the entire `CMD`, dropping other default arguments. | Pass the **full list** of needed parameters, e.g., `9000 --bind 0.0.0.0`. |
| `docker run IMAGE --help` prints application help | Image has `ENTRYPOINT`, so `--help` is passed as an argument to the default executable. | This may be intended; use `--entrypoint` to run another tool. |
| `--entrypoint "sh -c"` reports command not found | Docker treats the whole string as the executable name, without splitting via shell. | Write `--entrypoint sh IMAGE -c '...'` or use an explicit script. |
| `CMD` has `$PORT` but prints literal characters | Exec form does not perform shell expansion automatically. | Have the application read environment variables or invoke a shell explicitly. |
| Container exits immediately | Main command finished, invalid arguments, missing file, or missing execute permission. | Check `docker ps -a`, `docker logs`, `docker inspect`, and exit code; run in foreground to observe. |
| Container does not stop cleanly | Shell-form `ENTRYPOINT` holds PID 1 and does not forward signals to the app. | Use exec form, `exec` in entrypoint script, handle `SIGTERM`; consider `--init`. |
| HTTP server runs but is unreachable | Internal port and port mapping mismatch, app binds loopback inside container, or misplaced Docker options. | Match app `--port` argument with container port in `-p HOST:CONTAINER` and check logs. |
| Overriding `ENTRYPOINT` fails at startup | New executable missing in image; default `CMD` no longer fits. | Verify program path, pass new arguments explicitly, and inspect image contents. |
| Config changed but old container keeps prior behavior | Already-created container retains old command and arguments. | Check `docker inspect`; create a new container from the desired image/configuration. |

## 13. Self-Check Exercises

1. Given a Dockerfile with `ENTRYPOINT ["echo"]` and `CMD ["hello"]`, what is the output of `docker run IMAGE world`? Why?
2. Given a Dockerfile with only `CMD ["echo","hello"]`, what does `docker run IMAGE echo bye` replace?
3. Given `ENTRYPOINT ["python","-m","http.server"]`, why can `docker run IMAGE 9000` drop `--bind 0.0.0.0` declared in `CMD`?
4. To run `python --version` instead of the HTTP server on the example image, how should `--entrypoint` be used?
5. What is the difference between `-p 8080:8000` and application argument `8000`? Are these handled by Docker or by Python?
6. Why does `CMD ["echo","$PORT"]` not automatically print the `PORT` environment variable's value?
7. When using a shell script as `ENTRYPOINT`, how does `exec "$@"` help with signals and PID 1?
8. Why cannot `docker exec` replace the main startup command of a running container?
9. To record the exact executable and arguments of a failing container, which `docker inspect` fields should you check?

### Reference Answers

- Q1: runs `echo world` because `world` replaces `CMD` and is appended to exec-form `ENTRYPOINT`.
- Q2: runs `echo bye`; what follows the image replaces the entire default `CMD`.
- Q3: Docker replaces **the entire `CMD` list**, so you must supply all arguments you need to keep.
- Q4: `docker run --rm --entrypoint python IMAGE --version`.
- Q5: `-p` is Docker's port-publishing configuration; `8000` is the argument telling the application which port to listen on inside the container.
- Q6: exec form does not invoke a shell to expand variables.
- Q7: `exec` replaces the shell with the executable, allowing the main program to receive signals directly; `"$@"` preserves each argument boundary.
- Q8: `docker exec` starts an additional process; it does not alter the configuration used when the container was created.
- Q9: compare `Config.Entrypoint`, `Config.Cmd`, `Path`, `Args`, and actual logs/exit code.

Understanding `docker run` syntax alongside how `ENTRYPOINT` and `CMD` combine allows you to pass the right commands, arguments, and runtime configuration, deploying the same image across multiple environments with predictable startup processes and troubleshooting workflows.
