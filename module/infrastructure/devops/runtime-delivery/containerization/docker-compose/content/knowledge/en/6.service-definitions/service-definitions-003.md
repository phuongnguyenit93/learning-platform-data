# Distinguishing List-Form Commands from Shell-Processed Commands in Docker Compose

## Learning Objectives

In the **Service Definitions** section of Docker Compose, the `command` field specifies the command run when a container starts. You can write it as a **list of arguments** or as a **string**. These two forms are easy to confuse when a command includes `&&`, `|`, `>`, or environment variables like `$VAR`.

After this lesson, you will be able to:

- Read `services.<service>.command` accurately and distinguish the **program to run** from the **arguments passed to it**.
- Choose list form when running a process directly; explicitly invoke `/bin/sh -c` when shell operators, variable expansion, or shell syntax are needed.
- Explain why `command: echo ready && sleep 10` does not execute a command chain the way you might expect.
- Distinguish variable interpolation in **Compose** from variable expansion in the **in-container shell**.
- Understand how `command` and `entrypoint` interact with image defaults, along with their effects on signals, exit codes, and testing.
- Recognize the difference between `healthcheck.test: ["CMD", ...]` and `["CMD-SHELL", ...]`.

The context here is a development or integration-testing stack with multiple services, networks, volumes, and healthchecks. Picking the right command form keeps APIs, workers, databases, and initialization processes reliable, reproducible, and easy to troubleshoot from logs.

## 1. A Container Receives a Program and an Argument List

At a simplified level, a container launches a process using the model:

~~~text
program argv[1] argv[2] argv[3] ...
~~~

For example:

~~~text
python -m http.server 8000
~~~

The program to run is `python`. The items `-m`, `http.server`, and `8000` are arguments. With direct execution, Docker does not need an intermediate shell to parse those arguments.

In Compose, the two common ways to declare this are:

~~~yaml
services:
  web:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]
~~~

and:

~~~yaml
services:
  web:
    image: python:3.12-alpine
    command: python -m http.server 8000
~~~

Both express the intent to run the Python command above. List form makes each argument boundary explicit; string form is concise for simple commands. However, **a string in Compose's `command` field does not automatically mean "run through a shell"**.

This differs from a common assumption carried over from Dockerfiles: a Dockerfile has shell-form `CMD echo hello`, whereas the Compose Specification states that a string `command` **does not implicitly use the image's `SHELL`**. If you need shell capabilities, invoke the shell explicitly.

### Quick Comparison

| Declaration | Program and arguments | Automatically evaluates `&&`, `|`, `>`, `$VAR`? |
|---|---|---|
| `command: ["echo", "ready"]` | Runs `echo` with argument `ready` | No |
| `command: echo ready` | Simple command string parsed by Compose into command/arguments | Does not automatically start a shell |
| `command: ["sh", "-c", "echo ready && echo done"]` | Runs `sh` with `-c` and one script string | Yes, handled by `sh` |
| `command: ["python", "-m", "http.server", "8000"]` | Runs Python directly with three arguments | Shell not needed |

**Rule of thumb:** If you only need to execute a program with fixed arguments, prefer **list form**. If you need shell operators or multiple chained commands, invoke a shell intentionally while keeping in mind that you have added another layer of command parsing.

## 2. List Form: Explicit About Every Argument

With a YAML list:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8000"
~~~

the elements map to the `argv` received by the process:

~~~text
argv[0] = python
argv[1] = -m
argv[2] = http.server
argv[3] = 8000
~~~

You can also write the same thing as a single-line list:

~~~yaml
command: ["python", "-m", "http.server", "8000"]
~~~

When an argument contains spaces, list form removes guesswork about word splitting:

~~~yaml
command: ["python", "-c", "print('hello Compose')"]
~~~

The string `print('hello Compose')` is passed as **one argument** to `python -c`. Spaces inside the argument do not split it into two parts.

This form suits:

- Web servers or APIs with fixed start commands: `["node", "server.js"]`, `["python", "-m", "http.server", "8000"]`.
- Workers running a single program: `["python", "worker.py", "--queue", "emails"]`.
- Commands with file paths or configuration values containing spaces.
- Services where argument passing should stay explicit for easier review and maintenance.

### List Form Does Not Evaluate Shell Syntax

For example:

~~~yaml
command: ["echo", "ready && echo done"]
~~~

the `echo` process receives the string `ready && echo done` as literal data and prints it. It does **not** interpret `&&` as "run the second command only if the first succeeds," because no shell parsed the operator.

Similarly:

~~~yaml
command: ["echo", "$$APP_NAME"]
~~~

does not automatically read the container's `APP_NAME` variable. Compose turns `$$APP_NAME` into literal `$APP_NAME` in the argument, and `echo` receives that string literally because no shell expands it further. Runtime variable expansion requires a shell, or the application itself must read environment variables through OS APIs.

## 3. When Is a Shell Actually Needed?

A shell such as `/bin/sh` is a program that parses command syntax. When running:

~~~text
/bin/sh -c 'echo ready && sleep 10'
~~~

`sh` receives the string after `-c` as a script, executes `echo ready`, and proceeds to `sleep 10` only if the preceding command succeeded.

The following features belong to the **shell**, not Docker Compose:

| Syntax | Shell behavior | Example |
|---|---|---|
| `&&` | Runs the right-hand side only if the left-hand side exits 0 | `check-config && start-server` |
| `||` | Runs the right-hand side when the left-hand side fails | `check || echo failed` |
| `;` or newline | Separates multiple statements | `echo begin; date` |
| `|` | Pipes stdout of the previous command to stdin of the next | `printf 'a\nb\n' \| grep b` |
| `>` and `>>` | Writes or appends stdout to a file | `echo ready > /tmp/state` |
| `$VAR`, `$(command)` | Expands variables and executes command substitution | `echo "$$APP_NAME"` in a Compose file |
| `*.log` | Expands glob patterns into matching filenames | `ls /var/log/*.log` |
| `for`, `if`, `while` | Shell-level control flow | `while ...; do ...; done` |

To have the shell actually process these symbols, declare it explicitly:

~~~yaml
services:
  task:
    image: alpine:3.20
    command:
      - /bin/sh
      - -c
      - |
        echo "ready"
        echo "done" > /tmp/result.txt
        cat /tmp/result.txt
~~~

This list has **three** elements: the shell path, the `-c` flag, and one multiline script string. The `|` immediately after the last `-` is YAML's **block scalar** indicator (preserving newlines), distinct from the `|` inside the script that creates a pipe.

> `/bin/sh` is not present in every image. Minimal images such as distroless may contain no shell at all. If an image lacks a shell, run the binary directly or build an image with a suitable runtime; never assume `bash` is always available. Alpine commonly uses `/bin/sh` (BusyBox/ash), which does not support Bash-specific features like `[[ ... ]]` or Bash arrays.

### Common Pitfall: Assuming a String `command` Has a Shell

The following example is **not a reliable way** to run two commands:

~~~yaml
services:
  worker:
    image: alpine:3.20
    command: echo ready && sleep 10
~~~

Compose does not implicitly invoke `sh -c`; in this case, the symbols may simply be passed as arguments to `echo`. The container prints the text and exits right away instead of waiting 10 seconds.

The right approach when you need `&&`:

~~~yaml
services:
  worker:
    image: alpine:3.20
    command: ["/bin/sh", "-c", "echo ready && exec sleep 10"]
~~~

Here `sh` interprets `&&`, and `exec sleep 10` replaces the shell with the `sleep` process at the final step. How `exec` affects the main process is explained in section 6.

## 4. Two Places That Can Evaluate `$`

A subtle mistake when writing Compose files is forgetting there are **two variable-processing stages**:

1. **Before container startup:** Compose interpolates `${NAME}` or `$NAME` from shell variables, `.env`, or whatever environment source Compose reads.
2. **Once the container runs:** If using `sh -c`, the shell inside the container expands `$NAME` from the **container's** environment variables.

These two variable environments are not necessarily the same. Variables under `services.<name>.environment` are passed into the container, whereas `.env` primarily supplies values for Compose config interpolation.

### Example Requiring Runtime Expansion

~~~yaml
services:
  show-name:
    image: alpine:3.20
    environment:
      APP_NAME: "compose-runtime"
    command: ["/bin/sh", "-c", "printf 'APP_NAME=%s\n' \"$$APP_NAME\""]
~~~

In the Compose file, `$$APP_NAME` tells Compose to leave a single `$` for the container rather than interpolating it early. The `/bin/sh -c` shell then sees `$APP_NAME` and resolves it to `compose-runtime`.

If you drop the second dollar sign:

~~~yaml
command: ["/bin/sh", "-c", "printf '%s\n' \"$APP_NAME\""]
~~~

Compose may interpolate `$APP_NAME` directly **on the machine running Compose**. If that variable is unset in the interpolation scope, the result can be an empty string with a warning, even though the service declares `environment.APP_NAME`. That fails to express the intent "read the variable when the container runs."

### Example Requiring Interpolation When Compose Reads the File

~~~yaml
services:
  web:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
~~~

`${WEB_PORT:-8080}` is **Compose** syntax, using `WEB_PORT` if set or defaulting to 8080; no in-container shell is needed. This is appropriate for configuring ports, image tags, or declarative values decided before service creation.

**Quick Reference:**

| Intent | Correct usage |
|---|---|
| Pick host port from `.env` when bringing up the stack | `${WEB_PORT:-8080}` |
| Have the container shell read `APP_NAME` from `environment` | `"$$APP_NAME"` inside a `sh -c` script |
| No variable needed; pass literal `$APP_NAME` to app | Use Compose `$$` escaping without calling a shell to expand |
| App reads `APP_NAME` directly via environment APIs | Pass `environment.APP_NAME`; directly executed commands still read it if the app supports it |

Only use a shell when genuinely required. Using a shell to concatenate untrusted input into a script string can introduce command injection vulnerabilities. Prefer passing parameters as separate list elements or reading data via environment variables inside the application rather than building dynamic command strings.

## 5. Practicing One `compose.yaml` with Both Command Forms

The following example is small enough for a development machine yet covers common multi-container patterns: a long-running web server, a direct command, and a command needing a shell. Save this into `compose.yaml`:

~~~yaml
name: command-form-lab

services:
  web:
    image: python:3.12-alpine
    working_dir: /srv
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

  direct:
    image: alpine:3.20
    profiles: ["examples"]
    command: ["echo", "hello-from-direct-list"]

  scalar:
    image: alpine:3.20
    profiles: ["examples"]
    command: echo hello-from-simple-scalar

  shell:
    image: alpine:3.20
    profiles: ["examples"]
    environment:
      APP_NAME: "compose-shell"
    command:
      - /bin/sh
      - -c
      - |
        set -eu
        printf 'APP_NAME=%s\n' "$$APP_NAME"
        printf '%s\n' api db | grep db > /tmp/selected-service.txt
        cat /tmp/selected-service.txt
~~~

### Why Use `profiles` for the Example Services?

`direct`, `scalar`, and `shell` are **short-lived tasks**: they print output and exit. If all services were started via `up -d`, those services would quickly transition to `Exited (0)`; that is normal task behavior, not an error.

Putting them in the `examples` profile lets `docker compose up -d` run only the long-lived `web` service by default. When you call `docker compose run --rm direct` (or another task name) directly, Compose can run the specified service even if its profile is not active.

### 5.1. Check the Model First

~~~bash
docker compose config
docker compose config -q
~~~

In the output, observe:

- `web.command` has the separate arguments of the Python command.
- `direct.command` is a two-element list.
- `shell.command` is a three-element list whose last item is the multiline script for the shell.
- `web.healthcheck.test` starts with `CMD`, meaning it executes the check directly without a shell.
- `web`'s host port resolves from `WEB_PORT` or defaults to 8080.

`docker compose config -q` returns exit code 0 if Compose accepts the configuration model. It does not prove the image can be pulled, the port is free, or the service works properly. To inspect the command arguments as JSON if `jq` is installed:

~~~bash
docker compose config --format json | jq '.services.shell.command'
~~~

If `environment` holds sensitive values, be careful before pasting full `config` output into issues or CI logs.

### 5.2. Run Each Task

~~~bash
docker compose run --rm direct
docker compose run --rm scalar
docker compose run --rm shell
~~~

Expected output in order:

~~~text
hello-from-direct-list
~~~

~~~text
hello-from-simple-scalar
~~~

~~~text
APP_NAME=compose-shell
db
~~~

In the `shell` service, `printf ... | grep db > /tmp/selected-service.txt` runs through the shell and actually creates a pipe and redirection. The file `/tmp/selected-service.txt` lives in the task container's ephemeral filesystem; with `run --rm`, the container is removed on exit and the file is not retained. If results must persist, mount an appropriate volume/bind mount or write to external storage.

### 5.3. Run the Long-Lived Web Service

~~~bash
docker compose up -d web
docker compose ps
docker compose logs --tail=30 web
curl -i http://127.0.0.1:8080/
~~~

The Python HTTP server serves `/srv` inside the container. Even with an empty directory, the directory listing returns HTTP `200 OK`; the goal is to verify the server is running and the host port is published. On Windows PowerShell, you can use `curl.exe -i http://127.0.0.1:8080/`.

`web` may show `starting` during the first few healthcheck intervals before reporting `healthy`. Check `docker compose ps` and logs to verify; `up -d` succeeding does not guarantee the HTTP endpoint is immediately ready.

If you set `WEB_PORT=8081` in your shell or `.env` before running, use `http://127.0.0.1:8081/` instead of the sample URL. You do not need to change the Python command inside the container, since the internal port remains 8000.

### 5.4. Finish the Lab

~~~bash
docker compose down
~~~

This stops and removes the project's containers and networks. The sample declares no named volumes; if expanded to a database with a volume, `docker compose down` preserves named volumes by default, whereas `down -v` can delete their data.

## 6. `command`, `entrypoint`, and the Main Process

A Docker image may already define `ENTRYPOINT` and `CMD`. Compose provides two related fields:

- `command` overrides the image's **default CMD**; it does not automatically clear an existing ENTRYPOINT.
- `entrypoint` overrides the image's **default ENTRYPOINT**. When you set `entrypoint` to a non-`null` value, Compose stops using the image's default `CMD`; specify any required arguments explicitly.
- If `command` is omitted (or set to `command: null`), Compose uses the image's default command when applicable. `command: []` or `command: ''` sets an empty command, unlike inheriting the default.

You can picture container startup as:

~~~text
ENTRYPOINT (if any) + COMMAND (arguments or command set by Compose)
                            |
                            v
                 container main process
~~~

Example explicitly specifying the Python program in `entrypoint`:

~~~yaml
services:
  web:
    image: python:3.12-alpine
    entrypoint: ["python"]
    command: ["-m", "http.server", "8000"]
~~~

Docker runs Python with arguments `-m http.server 8000`. When reviewing an image with an existing ENTRYPOINT, remember that `command` may be passed as **arguments to the image's ENTRYPOINT**; do not assume every image runs the first element of `command` as a standalone executable.

### Stop Signals and the Role of `exec`

Inside a container, the main process usually holds PID 1. Docker sends a stop signal (typically SIGTERM, followed later by a forced kill if needed) to this process when running `docker compose stop` or `down`.

If the service runs directly:

~~~yaml
command: ["python", "-m", "http.server", "8000"]
~~~

Python is the main process and receives Docker's signals. If run through a shell:

~~~yaml
command: ["/bin/sh", "-c", "python -m http.server 8000"]
~~~

the shell may stay as the main process and spawn Python as a child process; signal forwarding and child handling then depend on the shell/script. When a shell only prepares the environment before starting a long-running program, hand off control to that program with `exec`:

~~~yaml
command: ["/bin/sh", "-c", "echo 'starting web'; exec python -m http.server 8000"]
~~~

`exec` replaces the shell process with Python so Python becomes the main process, making shutdown and inspection cleaner. For one-off commands, a shell may need to execute several steps and return an appropriate exit code; `exec` is not mandatory for every script.

### Exit Codes and Integration Testing Implications

Tasks like `direct` or `shell` in section 5 finish and exit with code 0 on success. That is normal for short jobs. If a script runs multiple steps, allow errors to propagate instead of accidentally ending with a logging command that always succeeds. For example:

~~~yaml
command:
  - /bin/sh
  - -c
  - |
    set -eu
    ./validate-config.sh
    exec ./start-service.sh
~~~

**Illustrative example:** Both `validate-config.sh` and `start-service.sh` must actually exist in the image and be executable. `set -e` usually makes the shell stop on a failed command and `set -u` errors on unset variables, though shell syntax still has edge cases; for complex error handling, write a separately tested script. Do not copy this command into an image that lacks those two scripts.

## 7. Distinguishing Service `command` from `healthcheck.test`

A healthcheck also contains a "command," but it is not the main command that starts the application.

~~~yaml
services:
  web:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/')"]
      interval: 10s
      timeout: 5s
      retries: 3
~~~

In `healthcheck.test`:

- `["CMD", "python", "-c", "..."]` runs the check command **directly**.
- `["CMD-SHELL", "command with && or | or >"]` runs the check string through the container's default shell.
- Writing `test` as a plain **string** (not a list) also has `CMD-SHELL` semantics in Compose healthchecks.
- `["NONE"]` disables a healthcheck defined in the image (or you can use `disable: true` as supported by Compose).

Example switching a healthcheck from direct command to shell:

~~~yaml
healthcheck:
  test:
    - CMD-SHELL
    - >-
      python -c 'import urllib.request;
      urllib.request.urlopen("http://127.0.0.1:8000/", timeout=3)'
      > /dev/null 2>&1
  interval: 10s
  timeout: 5s
  retries: 3
~~~

Here `CMD-SHELL` is what makes the redirection `> /dev/null 2>&1` take effect. The Python snippet is quoted so the shell passes it as a single argument to `-c`. If redirection or shell operators are not needed, `CMD` is usually easier to read and avoids an extra parsing layer.

**Do not mix up the two rules:** a string `services.web.command` **does not automatically invoke a shell**, whereas a string `healthcheck.test` **is equivalent to CMD-SHELL**. The two fields have different contracts.

A healthcheck should verify a real readiness signal of the service, not merely whether a process exists. If a database is not ready for queries yet, `depends_on: condition: service_healthy` only helps when the dependency has a suitable healthcheck. Healthchecks also do not replace application-level retries if a connection drops after startup.

## 8. Common Errors When Choosing Command Forms

| Symptom | Likely cause | How to inspect and fix |
|---|---|---|
| Container prints `&& sleep 10` and exits | Used `command: echo ready && sleep 10` without a shell to parse `&&` | Run `/bin/sh -c` with a script string, or remove the command chain if unneeded. |
| Logs print literal `$APP_NAME` | List form passes the variable text as an argument; program does not expand it | Read the variable directly via app environment APIs, or use a shell with `"$$APP_NAME"` in Compose. |
| Variable is empty despite `environment.APP_NAME` | Compose interpolated `$APP_NAME` **before** the container received it | Use `$$APP_NAME` if runtime shell expansion is intended; check `docker compose config`. |
| `exec: "...": executable file not found` | Wrong executable name, missing package, or trying to run a multi-word string as one executable | Use a proper argument list; verify the executable exists in the image; only use a shell when needed. |
| `/bin/sh: bash: not found` or `[[: not found` | Image lacks Bash or script uses Bash-only syntax | Use POSIX `sh` syntax or install/choose an image with Bash when truly needed. |
| Container stops slowly and gets force-killed | Shell/script stays as PID 1 without forwarding signals or replacing itself with main process | Use direct execution; if a shell must initialize before launching a server, consider `exec` at the final step. |
| Command writes a file in container, missing on next run | Wrote to the container's ephemeral filesystem, then removed container with `run --rm` | Use a named volume or bind mount for data that must persist. |
| `docker compose config` passes but service is `Exited (1)` | YAML model is valid, but runtime command failed or app returned non-zero exit code | Check `docker compose ps -a`, `docker compose logs SERVICE`, and test the command directly in the image. |
| Pipeline reports success even though first step failed | Shell is not configured for error handling; final exit code masks earlier failure | Check exit codes step by step, use `set -e` carefully or well-tested scripts; for complex pipelines consider a shell supporting `pipefail` if installed. |

### Systematic Troubleshooting Steps

When editing a service's `command` field, proceed in this order:

~~~bash
docker compose config
docker compose up -d web
docker compose ps -a
docker compose logs --tail=100 web
~~~

In the example, `web` is a long-running service; for jobs under the `examples` profile, use `docker compose run --rm direct` or `docker compose run --rm shell` as in section 5. Do not expect short-lived jobs to remain `Up`.

When you need to inspect processes or variables inside a **running** container, you can use:

~~~bash
docker compose exec web ps
docker compose exec web python -c "import os; print(os.getenv('WEB_PORT', '<unset>'))"
~~~

Whether `ps` works depends on whether the image includes the `ps` utility; some minimal images do not. The `WEB_PORT` example illustrates the difference between a host-port interpolation variable and a variable **passed into the container environment**: if `WEB_PORT` is only in `.env` for `ports` interpolation, Python inside the container will typically print `<unset>` because it was never passed via `environment` or `env_file`.

## 9. Choosing Command Forms Across a Multi-Container Stack

| Service / task | Preferred declaration | Reason |
|---|---|---|
| Long-running Node.js or Python API | `command: ["node", "server.js"]` or equivalent Python list | Runs one program directly with clear arguments and signals. |
| Queue worker | `command: ["python", "worker.py", "--queue", "default"]` | Single main process; no shell needed if worker handles connections/retries. |
| Run migrations then start server | Shell script packaged in image, invoked with `["/bin/sh", "-c", "... && exec ..."]` | Sequential dependency and exit-code checks; needs error and signal handling. |
| Export report to a file | Shell when pipes/redirects are needed; volume when keeping the file | `|`/`>` are shell operators; files must be stored outside ephemeral containers. |
| Database from official image | Usually keep the image's `command`/`entrypoint` unless there is a specific reason | Image already provides an entrypoint handling initialization and config. |
| API/DB healthcheck | `test: ["CMD", ...]` if tool runs directly; `["CMD-SHELL", ...]` if shell operators are needed | Healthcheck has its own semantics and must measure readiness. |

For databases and secrets, especially avoid writing passwords directly into `sh -c` strings where they appear in configs, shell history, or logs. Use Compose `secrets` to mount files and `*_FILE` mechanisms if supported by the image; when scripts are necessary, read secret files from permitted paths and avoid debug flags that print commands containing secrets.

When multiple services coordinate, `depends_on` and `healthcheck` help orchestrate startup, while the application itself still needs timeouts and retries. How `command` is written determines **how the process starts**, not networking, persistent storage, or recovery when a dependency disconnects.

## 10. Practice Exercises

**Exercise 1 — Predict the outcome.** For each command below, state whether a shell evaluates `&&` and which program the container runs:

~~~yaml
# A
command: ["echo", "one && echo two"]

# B
command: echo one && echo two

# C
command: ["/bin/sh", "-c", "echo one && echo two"]
~~~

Expected: A prints the literal string containing `&&`; B does not implicitly spawn a shell and therefore does not execute the command chain as C does; C actually prints `one` followed by `two` upon success.

**Exercise 2 — Interpolated variable or runtime variable?** Given the service:

~~~yaml
environment:
  GREETING: "Hello"
command: ["/bin/sh", "-c", "printf '%s\n' \"$$GREETING\""]
~~~

Explain what `$$` in YAML turns into before the container starts and why the printed output comes from the container's `GREETING` variable. Then remove one `$` and run `docker compose config` to observe the difference.

**Exercise 3 — Rewrite for explicit arguments.** Convert these commands to list form, ensuring each argument is a separate element:

~~~text
python -m http.server 8000
node server.js --port 3000
~~~

**Exercise 4 — When is a shell needed?** Write a service definition using Alpine to sequentially: print `begin`, create `/tmp/status.txt` containing `ok`, and read the file back. Use `/bin/sh -c` and a YAML block scalar. Then ask yourself whether the file still exists after `docker compose run --rm` finishes; if you need to keep the file across runs, what should you add?

**Exercise 5 — Verify stopping a service.** In the lab, compare `command: ["python", "-m", "http.server", "8000"]` and `command: ["/bin/sh", "-c", "exec python -m http.server 8000"]`. Use `docker compose ps`, `logs`, and `stop` to observe. Explain the role of `exec` rather than simply concluding the two commands are "identical."

### Review Questions

1. Why is `command: echo hello && sleep 5` in Compose not equivalent to the Dockerfile shell form `CMD echo hello && sleep 5`?
2. When passing an argument containing spaces to a program, why is list form easier to verify?
3. What problem does `$$` solve in Compose when a shell inside the container needs to read an environment variable?
4. Why does a string `healthcheck.test` have different shell semantics from a string `services.web.command`?
5. When should `exec` be used in a startup script for a long-running service?
6. What types of errors can `docker compose config -q` detect, and what additional commands are needed to verify that a command actually runs successfully?

**Key takeaway:** List-form `command` explicitly defines the program and each argument. A plain string `command` does not automatically provide a shell; whenever `&&`, pipes, redirects, loops, or runtime variable expansion are needed, invoke `/bin/sh -c` explicitly. Also distinguish `$` interpolated by Compose before startup from `$$` used to pass a dollar sign to the container shell, and prefer `exec` once a shell finishes setup and launches the main process.
