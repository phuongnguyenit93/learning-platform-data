# Writing Your First Dockerfile and Comparing RUN, CMD, and ENTRYPOINT

## Learning Objectives

After practicing, you will be able to:

- Write a working `Dockerfile` using `FROM`, `WORKDIR`, `COPY`, `RUN`, `ENV`, `USER`, `ENTRYPOINT`, and `CMD` in their proper roles.
- Accurately explain that **`RUN` executes during the build**, while **`CMD` and `ENTRYPOINT` define behavior when creating/running a container**.
- Prove with actual commands that passing arguments after the image name in `docker run` can **override `CMD`**, while normally **not replacing an exec-form `ENTRYPOINT`**.
- Use `docker run --entrypoint` to replace the default executable; understand that this override **clears the image's default `CMD`**.
- Distinguish **exec form JSON array** from **shell form**, including shell expansion, command chaining, PID 1 differences, and `SIGTERM` handling.
- Use `docker image inspect` and `docker container inspect` to compare `.Config.Entrypoint`, `.Config.Cmd`, `.Path`, `.Args`, build history, and runtime behavior.
- Understand the effects of parent images, multiple `CMD`/`ENTRYPOINT` directives in a Dockerfile, build cache, `ARG`/`ENV`, working directory, and user permissions.
- Build/run a small Python standard library program, observe files created by `RUN`, run different modes using `CMD`/`ENTRYPOINT`, and test stop signals.
- Experiment with a **CMD-only** image, an **ENTRYPOINT + CMD** image, a **shell-form CMD** image, and Compose overrides without touching real workloads.
- Avoid common beginner mistakes: `RUN cd ...` not persisting the working directory, running an app inside `RUN`, `CMD ["echo", "$VAR"]` not expanding variables, shell wrappers swallowing signals, confusing `EXPOSE` with port publishing, and passing secrets in build args.
- Complete a Dockerfile review checklist, reproduce results, and clean up only lab containers/images.

## 1. Real-World Problem: One Dockerfile, Three Easily Confused Moments

A beginner often writes:

~~~dockerfile
FROM alpine:3.21
RUN echo "Hello Docker"
CMD echo "Hello again"
~~~

and then wonders:

- Why does `RUN echo` appear in the build logs but **not print again** on every `docker run`?
- Why isn't `CMD echo` executed during the image build?
- If a user runs `docker run IMAGE sh`, does the `CMD` statement still apply?
- Why does `docker run IMAGE --help` pass `--help` to the main program for one image, while another reports executable not found?
- Why is an application hard to stop after writing `ENTRYPOINT sh -c "..."`?

To answer these, we must separate **three concepts**: operations that build the image filesystem, default command configuration, and the container's actual running process.

## 2. Build-Time and Run-Time Diagram

~~~mermaid
flowchart TD
    D["Dockerfile + source context"] --> B["docker build / BuildKit"]
    B --> F["FROM, COPY, RUN, WORKDIR, ENV, USER"]
    F --> I["Image: filesystem layers + config metadata"]
    I --> R["docker run creates a new container"]
    R --> C["ENTRYPOINT + CMD + runtime overrides"]
    C --> P["Container's PID 1 process"]
    P --> O["stdout, stderr, exit status, stop signal"]
~~~

| Instruction | When does it happen? | Primary purpose | Where is the result visible? |
| --- | --- | --- | --- |
| `RUN` | **Build time**. | Executes a command during the build step, creating/modifying filesystem state for the image. | Build output and image layer/cache. |
| `CMD` | **Recorded at build time, used at run time**. | Sets the default executable/arguments for the container. | Image `Config.Cmd` and the process command when running. |
| `ENTRYPOINT` | **Recorded at build time, used at run time**. | Sets the main executable/wrapper for the container. | Image `Config.Entrypoint` and the process when running. |

**Quick mnemonic:** `RUN = what to do to create the image`; `CMD = what to run by default / what args to pass`; `ENTRYPOINT = what the main program is`.

However, `CMD` and `ENTRYPOINT` have two different syntaxes, so "combining the two" must be understood **specifically for exec/shell forms**, not applied mechanically.

## 3. Image, Container, and Build Context Are Not the Same Thing

~~~text
Project on learner's machine:
  Dockerfile
  app.py
  .dockerignore
       |
       | docker build -t df002-demo:exec .
       v
Image df002-demo:exec
  - filesystem: /app/app.py, /app/build-marker.txt
  - metadata: Entrypoint, Cmd, WorkingDir, Env, User
       |
       | docker run --rm df002-demo:exec
       v
Container instance
  - executed process
  - stdout/stderr
  - temporary writable layer if writes occur
~~~

The dot at the end of `docker build ... .` is the **build context**: the directory BuildKit is allowed to use as input, governed by `.dockerignore`. It **does not mean the current Dockerfile will automatically be present inside the image**.

`COPY app.py /app/app.py` is the instruction that brings the source file from the context into the image. `RUN` operates on the build-stage filesystem; `docker run` spawns a process from the built image.

## 4. Preparation Before the Lab

### Requirements

- Docker Engine or Docker Desktop in **Linux container mode**, able to run `docker build` and `docker run`.
- Ability to pull the `python:3.12-alpine` image, or have it already present in the local cache.
- A new lab directory in a location you own, containing no production source/secrets.
- Some free disk space for the Python Alpine image and build cache.
- Do not use a production or unauthorized remote shared Engine Docker context.
- No registry account, image publishing, host ports, volumes, Docker socket, or `--privileged` access required.
- Verified that names/tags `df002-demo:*` and container `df002-signal` do not belong to anyone else's resources.

### Read-only preflight

~~~bash
docker context show
docker version
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker image ls df002-demo
docker ps -a --filter name=df002-
~~~

If the context is not a lab Engine you control, **stop performing image/container changes**. If a name is already taken, change the prefix for **all** examples; do not delete someone else's resources to free up the name.

Multi-line commands use **Bash/Zsh/WSL**; on Windows PowerShell, write Docker CLI commands on a single line or use PowerShell backticks properly.

## 5. Final Lab Layout

In a dedicated directory `dockerfile-002-lab/`, the learner will create:

~~~text
dockerfile-002-lab/
├── app.py
├── Dockerfile
├── Dockerfile.cmd-only
├── Dockerfile.shell-cmd
├── Dockerfile.shell-entry
├── compose.yaml
└── .dockerignore
~~~

**No need to create everything upfront.** Initially only `app.py`, `Dockerfile`, and `.dockerignore` are needed. The additional files in later sections are for comparing variants.

All files in this lesson are **samples the learner creates in their own lab**, not files created directly in the curriculum repository.

## 6. Choosing a Base Image and Understanding `FROM`

~~~dockerfile
FROM python:3.12-alpine
~~~

`FROM` starts a build stage with a base image, inheriting its filesystem, runtime binaries, and certain metadata. `python:3.12-alpine` includes the Python interpreter and Alpine Linux userspace, providing `/bin/sh` for shell-form demonstrations.

### Why not use `FROM scratch` for the first lesson?

`scratch` contains no shell, Python, or Unix utilities. Using it requires supplying your own binaries and appropriate runtime dependencies. It is great for certain minimal production images, but complicates explaining `RUN` and the shell.

### Base image tags are not immutable

`python:3.12-alpine` may receive patch/security updates in the registry. When reproducibility or supply-chain assurance is needed, pin/verify a platform-appropriate **base digest** and record provenance. This lab only assumes the test environment can pull the base; **do not claim the same tag always resolves to the same image digest at all times**.

## 7. `WORKDIR`: Choosing the Active Working Directory

~~~dockerfile
WORKDIR /app
~~~

`WORKDIR` sets the working directory for subsequent `RUN`, `CMD`, `ENTRYPOINT`, `COPY`, and `ADD` instructions per Dockerfile rules. Missing paths can be created. An image might also have a pre-existing `WORKDIR`, so **use an absolute path** to avoid implicit dependence on the base.

### Comparing with `RUN cd`

~~~dockerfile
# Does NOT persist the working directory for later RUN steps:
RUN cd /tmp
RUN pwd
~~~

Each `RUN` creates a separate build step/process. Changing the **shell current directory** inside one `RUN` does not automatically change the `WORKDIR` of the next step.

~~~dockerfile
# Correct: change WORKDIR or combine commands in a single RUN.
WORKDIR /tmp
RUN pwd
~~~

**Principle:** Files created by `RUN` can persist in the image; however, **the shell session/process/temporary environment variables** of a `RUN` command do not survive into the next step.

## 8. `COPY`: Bringing Code from the Build Context into the Image

~~~dockerfile
COPY app.py /app/app.py
~~~

`COPY` takes files from the build context filtered by `.dockerignore`; it does not execute the Python app. If the file does not exist or is ignored, the build may fail before creating an image.

### Why not use `COPY . .` from the start?

Copying the entire project easily accidentally includes:

- `.env`/API keys, private keys.
- `.git` history and unnecessary information.
- Local databases/caches/build outputs.
- Filesystem artifacts that vary between builds.

This lesson uses `COPY app.py /app/app.py` to focus on command semantics and reduce risk. Production can use `COPY` by file groups to optimize caching, but always review the build context and `.dockerignore`.

## 9. `RUN`: Commands Executed During Build

~~~dockerfile
RUN printf 'marker=created-by-RUN\n' > /app/build-marker.txt
~~~

This is a **shell-form** command. The builder runs it in the build environment, writing `/app/build-marker.txt` into the image filesystem snapshot/layer.

When creating three containers from the same image, **the marker file is already there**; Docker does not re-run `RUN printf` for each container.

### `RUN` is not for starting a server to handle requests

~~~dockerfile
# Wrong purpose: the server needs to run when the CONTAINER RUNS, not during image build.
RUN python /app/server.py
~~~

If the command is a long-running server, the build may hang/wait indefinitely. If it creates a temporary file and exits, those files may be kept, but **the server process no longer exists** at container runtime.

`RUN` is better suited for creating directories, installing dependencies, compiling code, and preparing artifacts. **`CMD`/`ENTRYPOINT`** describe the application invoked at run time.

## 10. `RUN` and Layers/Cache

BuildKit can reuse cache for a `RUN` if its inputs/cache keys have not changed. When you rebuild a Dockerfile and see a `RUN` line marked cached, it does not mean the command just ran again.

~~~bash
docker build --progress=plain -t df002-demo:exec .
docker build --progress=plain -t df002-demo:exec .
~~~

Inspect logs to see which steps were built fresh versus taken from cache. **Do not rely on fixed log strings**: Docker/Buildx versions may format output differently.

### Three things to remember

1. `RUN` creates filesystem changes in the **build output**; image layers/snapshots may be cached.
2. `CMD` and `ENTRYPOINT` mainly record **image config metadata**; they do not run commands during the build.
3. A `RUN` fetching external sources (e.g., downloading a URL or mutable tag) is not guaranteed to stay up to date merely by running `docker build` again.

Depending on the workload, pin dependency versions, use lockfiles, and control cache and security provenance. **Do not abuse `--no-cache` as the sole fix** for non-reproducible builds.

## 11. `CMD`: Default Executable or Arguments

For an image **with no `ENTRYPOINT` defined**:

~~~dockerfile
CMD ["python", "-u", "/app/app.py", "greet", "--name", "CmdOnly"]
~~~

Docker uses this value as the default command when running `docker run IMAGE`.

If you run:

~~~bash
docker run --rm IMAGE python -u /app/app.py inspect
~~~

the `python -u ... inspect` part after the image name **replaces the default CMD**.

### When `ENTRYPOINT` is present

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["greet", "--name", "Docker"]
~~~

In this case, `CMD` acts as the **default arguments** for the executable `python -u /app/app.py`. Users can replace the args with `docker run IMAGE inspect`, without replacing the main executable itself.

### Multiple `CMD` directives in one Dockerfile?

~~~dockerfile
CMD ["echo", "first"]
CMD ["echo", "second"]
~~~

**Only the last `CMD` takes effect** in that stage's image config. These are not two sequential commands. If you want to run multiple operations, create an appropriate script/executable instead of stacking multiple `CMD`s.

## 12. `ENTRYPOINT`: The Image's Main Executable

A common pattern for CLI-style tools:

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["greet", "--name", "Docker"]
~~~

When the user runs:

~~~bash
docker run --rm df002-demo:exec inspect
~~~

Docker keeps the executable in `ENTRYPOINT` and passes `inspect` as an argument replacing the entire default `CMD`.

### Brief comparison

- `CMD`: **easily overridden via positional args** after the image name.
- `ENTRYPOINT`: **defines the main program**; replaced via `docker run --entrypoint` or orchestration overrides.
- `ENTRYPOINT + CMD`: **fixed program + customizable default args**.

"Fixed" here means the **image default**, not a security mechanism preventing a container runner from changing the executable.

## 13. Command Execution Formula (Exec Form)

When both are in exec form:

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["greet", "--name", "Docker"]
~~~

Default combined arguments:

~~~text
python -u /app/app.py greet --name Docker
~~~

Changing the command:

~~~bash
docker run --rm df002-demo:exec inspect
~~~

Result:

~~~text
python -u /app/app.py inspect
~~~

This is the **concatenation of `ENTRYPOINT + CMD` when both use exec form**; it does not apply in all cases to a shell-form ENTRYPOINT.

### Decision table

| Image config | `docker run IMAGE` | `docker run IMAGE x y` |
| --- | --- | --- |
| Only `CMD ["prog","a"]`, no ENTRYPOINT | `prog a` | Runs executable `x` with arg `y`. |
| `ENTRYPOINT ["prog"]`, `CMD ["a"]` | `prog a` | `prog x y`. |
| `ENTRYPOINT ["prog","fixed"]`, `CMD ["a"]` | `prog fixed a` | `prog fixed x y`. |
| Shell-form `ENTRYPOINT prog fixed` | Shell runs `prog fixed`. | Args `x y` **are not automatically passed** to program `prog`. |

Without an `ENTRYPOINT`, a `CMD` containing **args without an executable** like `CMD ["--port","8080"]` cannot run by itself; that pattern requires a matching `ENTRYPOINT`. Base images may already define `CMD`/`ENTRYPOINT`, so inspect instead of looking only at the child Dockerfile.

## 14. Shell Form and Exec Form

`RUN`, `CMD`, and `ENTRYPOINT` all have two forms:

~~~dockerfile
# Shell form: executes via a shell per image/OS/SHELL directive.
RUN echo hello && echo world
CMD echo hello
ENTRYPOINT echo hello

# Exec form: JSON array; does not automatically spawn a shell.
RUN ["sh", "-c", "echo hello && echo world"]
CMD ["echo", "hello"]
ENTRYPOINT ["echo", "hello"]
~~~

### Valid JSON exec form

- Must use **double quotes** in the JSON array, not single quotes.
- Each element is an executable or an argument.
- Does not automatically parse `&&`, `|`, `>`, glob `*`, or `$VAR` variables like a shell.
- On Windows containers, backslashes in JSON strings must be escaped properly; this lab is for Linux images only.

### Shell form

- Supports variable expansion, pipes, redirection, and chains via the shell.
- On Linux, typically runs via `/bin/sh -c` (unless `SHELL` was changed).
- For long-running `CMD`/`ENTRYPOINT`, the shell may become PID 1 and **not forward stop signals** as expected.

**Recommendation:** Use exec form for `CMD`/`ENTRYPOINT` of long-running applications. Use shell form for `RUN` when you need variables, pipes/chaining, and certain build operations.

## 15. Why Does `CMD ["echo", "$APP_NAME"]` Not Expand Variables?

~~~dockerfile
ENV APP_NAME="Docker"

# Exec form, does not invoke a shell:
CMD ["echo", "$APP_NAME"]
~~~

The output is literal `$APP_NAME` (assuming the `echo` executable simply prints its arguments). It is not automatically replaced with `Docker`.

If shell expansion is needed:

~~~dockerfile
CMD ["sh", "-c", "echo \"$APP_NAME\""]
~~~

or:

~~~dockerfile
CMD echo "$APP_NAME"
~~~

**Note:** Variables from `ENV` are still present in the process environment when using exec form; Python/Node/Java code can read them directly. The fact that **shell expansion does not occur** does not mean environment variables disappear.

## 16. PID 1 and Container Stop Signals

Docker runs the container's main process as PID 1 inside its PID namespace. On `docker stop`, Docker sends the configured stop signal (default usually `SIGTERM`), waits a grace period, and then force-stops if the process has not exited.

### Exec form

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
~~~

The Python process is directly the main process; the application can receive `SIGTERM` and shut down gracefully if the code handles it properly.

### Shell form without `exec`

~~~dockerfile
ENTRYPOINT python -u /app/app.py serve
~~~

The main process is typically `/bin/sh -c ...`. By default, the shell does not forward `SIGTERM` to child processes the way many people expect; the app may never receive the stop signal and get killed after timeout.

### Shell form with `exec`

~~~dockerfile
ENTRYPOINT exec python -u /app/app.py serve
~~~

On a compatible shell, `exec` replaces the shell with the Python process, improving signal handling. However, in both practice and production Dockerfiles, **direct exec form** is usually simpler and clearer.

### Changing syntax alone is not enough

The application still needs to implement graceful shutdown, release locks, finish jobs, and not ignore signals. If the app spawns child processes, PID 1 must reap zombies or use an appropriate init (such as Docker `--init` when needed). **Exec form is a good prerequisite, not an SLO guarantee.**

## 17. How `ARG` and `ENV` Differ from RUN/CMD

~~~dockerfile
ARG BUILD_MODE=demo
ENV APP_NAME="Docker"
RUN printf 'build-mode=%s\n' "$BUILD_MODE" > /app/build-mode.txt
CMD ["greet"]
~~~

| Instruction | Timing / persistence | What is it for? |
| --- | --- | --- |
| `ARG` | Build parameter; not in the default runtime environment. | Selecting build options/versions within a Dockerfile stage. |
| `ENV` | Present in the build environment of subsequent steps and persisted in runtime image config. | Default configuration for the app/process. |
| `RUN` | Executes at build time and saves filesystem changes. | Building artifacts, installing dependencies, preparing files. |
| `CMD` | Runtime command/default args configuration. | Overridable entry command. |
| `ENTRYPOINT` | Default executable configuration. | Main program. |

`docker run -e APP_NAME=...` can override the image's `ENV` at runtime. `docker build --build-arg BUILD_MODE=...` only supplies a build arg value if the Dockerfile declares/accepts it.

**Do not use `ARG`/`ENV` to pass secrets**: values can leak via image metadata, build history, build cache, or provenance. Use BuildKit secret/SSH mounts and appropriate runtime secret management instead.

## 18. `USER` and Execution Permissions

~~~dockerfile
USER 10001:10001
~~~

Dockerfile `USER` selects the user/group for subsequent `RUN` build instructions and the runtime process (per instruction semantics). In the lab image, `USER` is placed **after `RUN` and `COPY`** so files can be created with default build privileges and the app can run as an unprivileged user.

If the app needs to write files:

- Ensure the user has write permissions to the required directory.
- Separate state into volumes/bind mounts with proper ownership.
- Never "fix" `Permission denied` with `chmod -R 777` or switching the entire container to `--privileged`.
- When using a numeric UID without an `/etc/passwd` entry, some frameworks needing a username/home directory may require additional handling; this Python demo does not.

The lab image only **reads the marker, prints logs, and sleeps waiting for signals**; it does not need root and does not mount host resources.

## 19. Observing Image Config, Runtime Config, and Build History

Three tools answer three distinct questions:

~~~bash
# 1) What does the image say it runs by default?
docker image inspect \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} Workdir={{.Config.WorkingDir}} User={{.Config.User}}' \
  df002-demo:exec

# 2) How is a specific container actually configured?
docker container inspect \
  --format 'Path={{.Path}} Args={{json .Args}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' \
  CONTAINER_NAME

# 3) Through which steps was the image built?
docker image history --no-trunc df002-demo:exec
~~~

`CONTAINER_NAME` is a placeholder: only use it once a container is created and you know its exact name/ID. An image only holds **defaults**; runtime can override config via `docker run` or Compose.

### Do not over-infer from `docker history`

History is useful to see build commands/metadata, but it does not prove a `RUN` actually executed **during the current build** if BuildKit used cache. Do not print full `history --no-trunc` into public CI logs if the image contains sensitive metadata/env.

## 20. Lab A — Create a Shared Python Program for All Variants

Inside `dockerfile-002-lab`, create `app.py`:

~~~python
import argparse
import json
import os
from pathlib import Path
import signal
import sys
import threading


parser = argparse.ArgumentParser(description="Dockerfile 002 CLI demo")
parser.add_argument(
    "action",
    nargs="?",
    choices=["greet", "inspect", "wait"],
    default="greet",
)
parser.add_argument("--name", default=os.environ.get("APP_NAME", "Learner"))
parser.add_argument("--repeat", type=int, default=1)
args = parser.parse_args()

marker_path = Path("/app/build-marker.txt")
marker = (
    marker_path.read_text(encoding="utf-8").strip()
    if marker_path.is_file()
    else "marker=missing"
)

if args.action == "greet":
    if not 1 <= args.repeat <= 5:
        parser.error("--repeat must be between 1 and 5")
    for index in range(args.repeat):
        print(
            f"greeting[{index + 1}]=Xin chao {args.name}; {marker}",
            flush=True,
        )

elif args.action == "inspect":
    print(
        json.dumps(
            {
                "pid": os.getpid(),
                "uid": os.getuid(),
                "cwd": os.getcwd(),
                "argv": sys.argv,
                "app_name": os.environ.get("APP_NAME"),
                "build_marker": marker,
            },
            ensure_ascii=False,
        ),
        flush=True,
    )

elif args.action == "wait":
    stop_requested = threading.Event()

    def on_stop(signum, frame):
        print(f"received-signal={signum}", flush=True)
        stop_requested.set()

    signal.signal(signal.SIGTERM, on_stop)
    signal.signal(signal.SIGINT, on_stop)
    print(f"started-wait pid={os.getpid()}", flush=True)
    while not stop_requested.wait(timeout=0.2):
        pass
    print("stopped-cleanly", flush=True)
~~~

### The program has three modes

| Action | Function | Runtime duration |
| --- | --- | --- |
| `greet` | Prints greeting message, name, and build marker content. | Exits immediately. |
| `inspect` | Prints `PID`, `UID`, working directory, process arguments, and env. | Exits immediately. |
| `wait` | Waits for `SIGTERM`/`SIGINT` signals, prints graceful stop message. | Runs until stopped. |

No HTTP server is run, no ports are opened, and no secrets are required. `--repeat` is capped at 5 to avoid unbounded log output from typos.

### Why is a marker file needed?

`RUN` creates `build-marker.txt` **at build time**, whereas Python only **reads that file at run time**. Seeing the same marker across multiple runs **does not prove `RUN` executed again**.

## 21. Lab B — Write Your First Dockerfile

Create `Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app

# RUN executes at build time: creates a file persisted in the image.
RUN printf 'marker=created-by-RUN\n' > /app/build-marker.txt

# COPY brings only the program to run from context into the image.
COPY app.py /app/app.py

# ENV is preserved for runtime, not a command that runs the app.
ENV PYTHONDONTWRITEBYTECODE=1 APP_NAME=ImageDefault

# Demo only needs read permissions for source/marker, not root at runtime.
USER 10001:10001

# Main program, exec form.
ENTRYPOINT ["python", "-u", "/app/app.py"]

# Default arguments for docker run IMAGE.
CMD ["greet", "--name", "Docker"]
~~~

### Sequential explanation

1. `FROM` pulls the Python runtime with Alpine userspace.
2. `WORKDIR /app` creates/selects the cwd.
3. `RUN printf` creates the marker **inside the image**.
4. `COPY` places `app.py` at `/app/app.py`.
5. `ENV` sets default variables; `PYTHONDONTWRITEBYTECODE=1` avoids unnecessary `__pycache__` writes by Python.
6. `USER` makes the runtime process run under UID/GID 10001.
7. `ENTRYPOINT` sets Python running the script as the main program.
8. `CMD` sets the default action/args.

**There is no `RUN python /app/app.py`** because the goal is to run the app **when the container is created**, not during the build.

## 22. Lab C — Restrict the Build Context with `.dockerignore`

Create `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
__pycache__/
*.pyc
*.log
*.db
*.db-*
secrets/
output/
~~~

**Do not create real secret files to test this.** `.dockerignore` reduces the risk of accidentally sending/copying sensitive content into the build context, but does not replace source control hygiene, selective Dockerfile `COPY`, and builder access controls.

### Basic check

Inside `dockerfile-002-lab`:

~~~bash
docker build --progress=plain --tag df002-demo:exec .
~~~

If you run from the parent directory, `.` will not point to the right context and `COPY app.py` may report file not found. **Always verify the context path and Dockerfile path** when debugging.

## 23. Lab D — Build the Image and Verify the Build-Time Marker

After a successful build:

~~~bash
docker image ls df002-demo

docker image inspect \
  --format 'WorkingDir={{.Config.WorkingDir}} User={{.Config.User}}' \
  df002-demo:exec

docker image inspect \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' \
  df002-demo:exec
~~~

### Expected Config output

~~~text
WorkingDir=/app User=10001:10001
Entrypoint=["python","-u","/app/app.py"] Cmd=["greet","--name","Docker"]
~~~

**Exact whitespace matching** in the output is not required. What matters is that `ENTRYPOINT` holds the interpreter + script, while `CMD` holds only arguments.

### Run a check on the file created by RUN

~~~bash
docker run --rm df002-demo:exec inspect
~~~

Partial JSON example:

~~~json
{
  "pid": 1,
  "uid": 10001,
  "cwd": "/app",
  "argv": ["/app/app.py", "inspect"],
  "app_name": "ImageDefault",
  "build_marker": "marker=created-by-RUN"
}
~~~

This is the **expected output** of the lab on Linux, not output captured from running in this lesson. `pid=1` shows that the Python process was chosen as the container's main process via exec-form ENTRYPOINT.

### Evidence that `RUN` does not run again

Run `inspect` twice: both read the marker. When `docker run` executes without a build step, **the marker creation command does not run again**; it already created the file in the image. Learners should confirm with:

~~~bash
docker image history df002-demo:exec
docker run --rm df002-demo:exec inspect
docker run --rm df002-demo:exec inspect
~~~

`history` shows the build step wrote into the image, while the two containers merely read the artifact.

## 24. Lab E — Default Run and Overriding `CMD`

### Default

~~~bash
docker run --rm df002-demo:exec
~~~

Expected:

~~~text
greeting[1]=Xin chao Docker; marker=created-by-RUN
~~~

Logical command:

~~~text
python -u /app/app.py greet --name Docker
~~~

### Override all arguments from CMD

~~~bash
docker run --rm df002-demo:exec greet --name Lan --repeat 2
~~~

Expected:

~~~text
greeting[1]=Xin chao Lan; marker=created-by-RUN
greeting[2]=Xin chao Lan; marker=created-by-RUN
~~~

Docker **does not append** `greet --name Lan --repeat 2` after `greet --name Docker`. Everything after the image name **replaces the entire CMD**, while `ENTRYPOINT ["python","-u","/app/app.py"]` remains intact.

### Run another action

~~~bash
docker run --rm df002-demo:exec inspect
docker run --rm df002-demo:exec --help
~~~

Because the entrypoint always runs the Python script, `inspect` and `--help` are passed to `app.py`'s parser. This is the advantage of the "image acting as a CLI executable" pattern.

## 25. Lab F — Test `ENV` and Program Default Arguments

The `Dockerfile` sets:

~~~dockerfile
ENV APP_NAME=ImageDefault
CMD ["greet", "--name", "Docker"]
~~~

`CMD` explicitly passes `--name Docker`, so the parser default sourced from `APP_NAME` **is not used** in default mode.

### Comparison

~~~bash
# Uses CMD: --name Docker wins over the ENV-backed parser default.
docker run --rm -e APP_NAME=FromRun df002-demo:exec

# Overrides CMD with action greet, without passing --name.
docker run --rm -e APP_NAME=FromRun df002-demo:exec greet

# Overrides name directly via the app's --name flag.
docker run --rm -e APP_NAME=FromRun df002-demo:exec greet --name Explicit
~~~

| Run invocation | Printed name | Why? |
| --- | --- | --- |
| Default CMD, `APP_NAME=FromRun` | `Docker` | `--name Docker` is already in CMD. |
| `greet`, `APP_NAME=FromRun` | `FromRun` | Parser uses default from env. |
| `greet --name Explicit` | `Explicit` | App flag takes precedence over parser default. |

**Boundary note:** Docker only provides env/arguments; the precedence order between `APP_NAME` and `--name` is **logic programmed into app.py**, not a universal rule across all applications.

## 26. Lab G — Replace the Executable with `--entrypoint`

To run a shell instead of the Python script:

~~~bash
docker run --rm \
  --entrypoint /bin/sh \
  df002-demo:exec \
  -c 'printf "override-entrypoint\n"; id; ls -la /app'
~~~

Result:

- The executable is `/bin/sh`, not the Python script from the Dockerfile.
- `-c ...` are arguments to the shell.
- `CMD ["greet","--name","Docker"]` **is not appended** to the shell command: **`docker run --entrypoint` clears the image default `CMD`**.
- The user is still UID 10001 per image config, unless a runtime `--user` override is added.
- Files from `RUN` and `COPY` remain in the image filesystem.

### Check the marker via shell

~~~bash
docker run --rm --entrypoint /bin/sh df002-demo:exec \
  -c 'cat /app/build-marker.txt'
~~~

### When should it be used?

- Diagnosing entrypoints/permissions in a **lab or authorized container**.
- Running a **designed and authorized** migration/one-shot command.
- Testing another utility already included in the image.

**Do not use `--entrypoint /bin/sh` to bypass production security policies** or run data-deletion commands. An image's `ENTRYPOINT` **is not a security boundary**; independent policies/authorization are required.

## 27. Lab H — CMD-Only Image to See the Difference

Create `Dockerfile.cmd-only`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine
WORKDIR /app
RUN printf 'marker=created-by-RUN\n' > /app/build-marker.txt
COPY app.py /app/app.py
ENV PYTHONDONTWRITEBYTECODE=1 APP_NAME=ImageDefault
USER 10001:10001

# NO ENTRYPOINT in this image.
CMD ["python", "-u", "/app/app.py", "greet", "--name", "CmdOnly"]
~~~

Build:

~~~bash
docker build \
  --file Dockerfile.cmd-only \
  --tag df002-demo:cmd-only .
~~~

### Default run

~~~bash
docker run --rm df002-demo:cmd-only
~~~

Expected:

~~~text
greeting[1]=Xin chao CmdOnly; marker=created-by-RUN
~~~

### Calling the `inspect` action requires supplying the full executable

~~~bash
docker run --rm df002-demo:cmd-only \
  python -u /app/app.py inspect
~~~

Because there is **no ENTRYPOINT**, arguments after the image name **replace the entire CMD**. If you run only:

~~~bash
docker run --rm df002-demo:cmd-only inspect
~~~

Docker will try to execute a binary named `inspect` (on `PATH`) and normally fail with `executable file not found`. It **does not automatically know `inspect` is an action of `app.py`**.

### Comparison conclusion

| Image | `docker run IMAGE inspect` |
| --- | --- |
| `df002-demo:exec` with Python ENTRYPOINT | Runs `app.py inspect`. |
| `df002-demo:cmd-only` with only CMD | Looks for executable `inspect`, usually fails. |

This is the most valuable distinction when choosing between `CMD-only` and `ENTRYPOINT + CMD`.

## 28. Lab I — Shell-Form CMD and Environment Variables

Create `Dockerfile.shell-cmd`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine
WORKDIR /app
RUN printf 'marker=created-by-RUN\n' > /app/build-marker.txt
COPY app.py /app/app.py
ENV PYTHONDONTWRITEBYTECODE=1 APP_NAME=ShellDefault
USER 10001:10001

# Shell form: /bin/sh -c performs expansion of APP_NAME.
CMD python -u /app/app.py greet --name "$APP_NAME"
~~~

Build and run:

~~~bash
docker build -f Dockerfile.shell-cmd -t df002-demo:shell-cmd .
docker run --rm df002-demo:shell-cmd
docker run --rm -e APP_NAME=RuntimeOverride df002-demo:shell-cmd
~~~

Expect the names `ShellDefault` and `RuntimeOverride` respectively, because the shell **expands `$APP_NAME` when the container runs**.

### Overriding shell-form CMD

~~~bash
docker run --rm df002-demo:shell-cmd \
  python -u /app/app.py inspect
~~~

When there is no ENTRYPOINT, the command after the image **replaces the entire shell-form CMD** with a new executable/arguments.

### PID 1 note

In the default `CMD python ...`, the shell process may be PID 1. Because this example only prints one line and exits, the risk is small. However, for a long-running server, **use exec form** or a shell wrapper using `exec` when appropriate.

## 29. Lab J — Shell-Form ENTRYPOINT and Ignored Arguments

Create `Dockerfile.shell-entry`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine
WORKDIR /app
RUN printf 'marker=created-by-RUN\n' > /app/build-marker.txt
COPY app.py /app/app.py
ENV PYTHONDONTWRITEBYTECODE=1 APP_NAME=ShellEntry
USER 10001:10001

# Intentional anti-pattern; do not use for long-running apps.
ENTRYPOINT python -u /app/app.py greet --name "$APP_NAME"
CMD ["inspect"]
~~~

Build:

~~~bash
docker build -f Dockerfile.shell-entry -t df002-demo:shell-entry .
~~~

Run both commands:

~~~bash
docker run --rm df002-demo:shell-entry
docker run --rm df002-demo:shell-entry inspect
~~~

Both typically run **`app.py greet --name ShellEntry`**, not the `inspect` action. Per the Dockerfile reference, **a shell-form ENTRYPOINT does not automatically receive `CMD` or `docker run` positional args as program arguments**.

### Why?

Docker passes the command through the shell, logically equivalent to:

~~~text
/bin/sh -c 'python -u /app/app.py greet --name "$APP_NAME"'
~~~

Extra args in the container config are not automatically forwarded by that shell script into `argv` for Python. You can write a shell wrapper that explicitly handles `"$@"`, but in a first lesson **use exec-form ENTRYPOINT**.

**This is an illustrative anti-pattern**, not a recommended pattern. BuildKit/Docker may warn against combining shell ENTRYPOINT and CMD because arguments do not work as expected.

## 30. Lab K — Inspect Exact Metadata of the Four Images

~~~bash
docker image inspect \
  --format 'Exec EP={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}' \
  df002-demo:exec

docker image inspect \
  --format 'CmdOnly EP={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}' \
  df002-demo:cmd-only

docker image inspect \
  --format 'ShellCmd EP={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}' \
  df002-demo:shell-cmd

docker image inspect \
  --format 'ShellEP EP={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}' \
  df002-demo:shell-entry
~~~

### Fill in the table after running

| Image | `Config.Entrypoint` | `Config.Cmd` | When passing args after image |
| --- | --- | --- | --- |
| `exec` | Python script array | `greet --name Docker` | Passed to Python script. |
| `cmd-only` | No ENTRYPOINT (unless base sets one) | Python executable + args | Replaces both executable + args. |
| `shell-cmd` | No ENTRYPOINT | Normalized shell command string | Replaces entire default CMD. |
| `shell-entry` | Shell command via `/bin/sh -c` | `inspect` in config but unused by entrypoint | Not automatically passed to Python. |

**Do not record guessed values as actual output.** `docker image inspect` is the source of truth for built metadata; runtime processes still require `docker container inspect`/`docker top`.

## 31. Lab L — Observing PID 1 and Graceful `docker stop`

Image `df002-demo:exec` has a `wait` action designed **purely to wait for a signal and exit cleanly**:

~~~bash
docker run -d --name df002-signal df002-demo:exec wait
docker logs --tail 10 df002-signal
docker top df002-signal
~~~

`docker top` shows processes running in the container. In the logs, expect:

~~~text
started-wait pid=1
~~~

### Stopping the container

~~~bash
docker stop --timeout 5 df002-signal
docker logs --tail 10 df002-signal
docker container inspect \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}}' \
  df002-signal
~~~

With Python `app.py` behaving as expected, the log contains:

~~~text
received-signal=15
stopped-cleanly
~~~

and the container normally reaches `Exited (0)`. A 5s stop timeout is a lab value; production needs shutdown deadlines measured against real workloads.

### Clean up the exact container

~~~bash
docker rm df002-signal
~~~

If the container is already stopped, `docker rm` suffices. **Do not use `docker rm -f`** or delete another container with a matching name without verifying ownership.

### If you still see a shell as PID 1

Check whether you actually used `df002-demo:exec`, built the right Dockerfile, and had any runtime `--entrypoint`/Compose override. Do not jump to modifying the Python signal handler before reading `.Config.Entrypoint`, `.Path`, `.Args`, and `docker top`.

## 32. Lab M — Running a Named Container to Inspect Runtime Config

When a `--rm` container exits, `docker container inspect` can no longer access that container. To read its config, create a **named one-shot container without `--rm`**, then remove it:

~~~bash
docker run --name df002-one-shot df002-demo:exec inspect

docker container inspect \
  --format 'Path={{.Path}} Args={{json .Args}}' \
  df002-one-shot

docker container inspect \
  --format 'EP={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}' \
  df002-one-shot

docker container inspect \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}}' \
  df002-one-shot
~~~

Expected:

- The container is `exited` with exit code `0`.
- `Path` points to the interpreter/entrypoint command.
- `Args` shows the arguments Docker passed to the executable.
- Runtime `Cmd` is `["inspect"]` because the command after the image **overrode the default CMD**.

After confirming this is the container just created by the lab:

~~~bash
docker rm df002-one-shot
~~~

**Distinction:** `docker image inspect` inspects defaults baked into the image; `docker container inspect` inspects configuration after runtime overrides.

## 33. Lab N — Compose Can Override `CMD` While Keeping `ENTRYPOINT`

Create `compose.yaml` in the **lab directory**:

~~~yaml
name: df002compose

services:
  demo:
    image: df002-demo:exec
    environment:
      APP_NAME: EnvFromCompose
    command: ["greet", "--name", "Compose"]
~~~

No ports, volumes, secrets, or privileged mode. The service only runs the `greet` action and exits.

### Read the Compose model

~~~bash
docker compose config
~~~

### Run one-shot

~~~bash
docker compose run --rm demo
docker compose run --rm demo inspect
docker compose run --rm demo greet --name ComposeOverride
~~~

Outputs respectively:

- Default Compose `command` → prints `Compose`.
- `inspect` placed after the service name in `docker compose run` → app receives the `inspect` action.
- `greet --name ComposeOverride` → app receives the new name.

**Explanation:** The image retains its Python exec-form `ENTRYPOINT`. Compose `command` replaces **CMD**. `docker compose run SERVICE COMMAND...` can further replace the command for a **one-off container**. Running `docker compose up` is a different workflow; for a one-shot app, the container exits after printing.

### Cleanup

~~~bash
docker compose ps -a
docker compose down
~~~

`docker compose down` here deletes no important data because the demo uses no volumes. Even so, **run it only in the exact lab project** and do not add `-v` out of habit.

## 34. Compose `command`, `entrypoint`, and `null`/Empty Values

The Docker Compose Specification allows overriding Dockerfile defaults:

~~~yaml
services:
  demo:
    image: df002-demo:exec
    command: ["inspect"]
~~~

Normal result: entrypoint from image + `inspect`.

### When using `null`

~~~yaml
services:
  demo:
    image: df002-demo:exec
    command: null
    entrypoint: null
~~~

`null` means using the **image's default** for the corresponding field.

### When using an empty array

~~~yaml
services:
  demo:
    image: df002-demo:exec
    command: []
~~~

`[]` (or an empty string where supported by Compose) means **overriding to an empty command**, different from `null`. If the image entrypoint expects arguments and has no defaults, the application parser/usage may error.

### Overriding the executable in Compose

~~~yaml
services:
  demo:
    image: df002-demo:exec
    entrypoint: ["/bin/sh", "-c"]
    command: ["id; cat /app/build-marker.txt"]
~~~

When `entrypoint` is set to **non-null**, Compose ignores the image default `CMD`; here `command` must be declared explicitly. This is a diagnostic example **for the lab**; do not override the entrypoint to run a shell in production without authorization.

**Note:** A string-form Compose `command` **does not automatically use Dockerfile `SHELL`** like shell-form `CMD`; to use shell expansion/chaining, invoke the shell explicitly, e.g., `["/bin/sh","-c","echo ..."]` in `command`.

## 35. `docker run` and Compose Command Table: Which Layer Changes?

| Scenario | What changes? | What is preserved? |
| --- | --- | --- |
| `docker run IMAGE inspect` with exec ENTRYPOINT | Replaces `CMD` with `inspect`. | Image's `ENTRYPOINT`. |
| `docker run IMAGE python ...` without ENTRYPOINT | Replaces entire CMD. | Filesystem and image env/user/workingdir defaults. |
| `docker run --entrypoint /bin/sh IMAGE -c ...` | Replaces ENTRYPOINT and clears default CMD. | Image filesystem and other configs unless overridden. |
| Compose `command: ["inspect"]` | Replaces image CMD. | Image ENTRYPOINT if `entrypoint` is not overridden. |
| Compose `entrypoint: ["/bin/sh","-c"]` | Replaces image ENTRYPOINT; image CMD default is dropped by Compose. | Image filesystem. |
| Compose `command: null` | Does not override image CMD. | Defaults from image. |
| Compose `command: []` | Overrides command to empty. | Image ENTRYPOINT if unchanged. |

### An important self-check

**When replacing ENTRYPOINT, do not expect the old CMD to remain attached.** This is where many debugging commands drop arguments. Inspect runtime `.Config.Entrypoint`, `.Config.Cmd`, `.Path`, `.Args`, and cross-check actual CLI/Compose configs.

## 36. Config Inherited from Base Images Can Be Surprising

A parent image may have set:

~~~dockerfile
ENTRYPOINT ["tool"]
CMD ["serve"]
~~~

Child Dockerfile:

~~~dockerfile
FROM example/base:1.0
CMD ["--help"]
~~~

**Illustrative only**: `example/base:1.0` is not an image required to exist. If the child image **does not reset ENTRYPOINT**, `CMD ["--help"]` will be passed as arguments to the inherited `tool` executable.

### Changing ENTRYPOINT in the child image

Per the Dockerfile reference, if a base image defines `CMD`, **defining a new ENTRYPOINT** in the child Dockerfile **resets the inherited CMD to empty**; you must redeclare CMD if you want defaults:

~~~dockerfile
FROM example/base:1.0
ENTRYPOINT ["/usr/local/bin/newtool"]
CMD ["serve"]
~~~

**Do not guess based on `FROM` or the child Dockerfile.** The final image config is the reliable source:

~~~bash
docker image inspect \
  --format 'EP={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}' \
  IMAGE_NAME
~~~

This is one reason many official images have an **entrypoint script** even when the application Dockerfile only shows `CMD`.

## 37. The `SHELL` Instruction Changes the Default Shell of Shell Forms

On Linux, shell-form instructions normally run using `/bin/sh -c`. This can be changed to:

~~~dockerfile
SHELL ["/bin/sh", "-c"]
RUN echo "running with sh"
~~~

Or on an image that includes Bash:

~~~dockerfile
# Only run if the image actually contains /bin/bash.
SHELL ["/bin/bash", "-c"]
RUN echo "running with bash"
~~~

`SHELL` only affects the **shell form** of corresponding `RUN`, `CMD`, and `ENTRYPOINT` directives; it does not make exec-form `CMD ["echo","$APP_NAME"]` perform variable expansion.

**Do not add `SHELL ["/bin/bash", "-c"]` to an Alpine image** without installing Bash. The lab uses `python:3.12-alpine`, which defaults to `/bin/sh` and needs no Bash.

## 38. Shell Script Wrappers: Always Consider `exec "$@"`

Real applications may need config initialization before running the main process:

~~~sh
#!/bin/sh
set -eu

echo "Preparing application startup..."
# Safe, idempotent, verified preparation steps...
exec "$@"
~~~

Dockerfile pattern:

~~~dockerfile
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 755 /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["python", "-u", "/app/app.py", "wait"]
~~~

This is an **architectural pattern**, not a required lab file. `exec "$@"` replaces the shell with the executable and arguments received from CMD or `docker run`. If the shell does not `exec`, Python may become a child process of the PID 1 shell and stop signals will not be forwarded properly.

### Risks from wrappers

- Script forgets a shebang or lacks the executable bit.
- Script has CRLF line endings corrupting the interpreter path.
- Distroless/scratch images lack `/bin/sh`.
- Script runs destructive migrations on every replica startup.
- `"$@"` loses its quotes and becomes `$@` or `$*`, splitting arguments improperly.
- Script starts a background process and exits, causing the container to stop while the server wants to stay running.

**Avoid letting an entrypoint script automatically run risky/non-idempotent migrations** when multiple replicas start simultaneously. Coordinate migrations separately via a runbook.

## 39. `EXPOSE` Is Not `docker run -p`

A Dockerfile for an HTTP service might contain:

~~~dockerfile
EXPOSE 8080
CMD ["python", "-u", "/app/server.py"]
~~~

`EXPOSE` is **metadata declaring the port the application intends to listen on**; by itself it does not start a service or publish ports to the host.

When running an actual HTTP server:

~~~bash
docker run --publish 127.0.0.1:18002:8080 IMAGE_NAME
~~~

`--publish` creates the host port mapping. However, the lab image in this lesson **has no HTTP server**, so **neither `EXPOSE` nor `-p` is needed**.

### Avoiding a false inference

If a container is built with:

~~~dockerfile
RUN echo "configured port 8080"
EXPOSE 8080
CMD ["sleep", "600"]
~~~

it still **does not serve HTTP requests**. `RUN` only prints to the build log, `EXPOSE` only describes metadata, and `sleep` is simply a process keeping the container alive.

## 40. Build Args Do Not Automatically Become Runtime CLI Arguments

~~~dockerfile
ARG APP_VERSION=1.0
RUN printf '%s\n' "$APP_VERSION" > /app/version.txt
CMD ["greet"]
~~~

~~~bash
docker build --build-arg APP_VERSION=2.0 -t df002-demo:versioned .
~~~

Here `--build-arg` affects the build process/file output if the Dockerfile declared/read `APP_VERSION`; **it does not automatically append `2.0` to CMD or pass it to Python argparse**.

If you want the runtime app to know the version, put the version into a **file/OCI label/ENV** per policy for the app to read, or pass `--env`/CLI args at run time. **Do not use build args to hold secrets or things that should only exist at runtime.**

### Note on the example

The Dockerfile snippet above is incomplete and cannot be built standalone without `FROM`, `WORKDIR`, `COPY`, and `ENTRYPOINT` of a full Dockerfile. Only run commands in this lesson according to a lab with complete files; do not copy illustrative snippets into production.

## 41. When to Choose CMD-Only vs. ENTRYPOINT + CMD?

| Image type | Recommended design | Example use case |
| --- | --- | --- |
| Simple Web/API service | Often `CMD ["python","-u","app.py"]` if no wrapper is needed. | Server with a clear startup command. |
| CLI tool image | `ENTRYPOINT ["tool"]` + `CMD ["default-subcommand"]` if appropriate. | Linters, migrations, command tools. |
| Image with standard init script | Exec-form `ENTRYPOINT ["/entrypoint.sh"]` with `exec "$@"`. | Generate config/run preflight checks then launch server. |
| Image for multiple tasks | One CLI ENTRYPOINT with subcommands; Compose/service command picks args. | `api`, `worker`, `migrate` from one artifact. |
| Image running one default task | `CMD ["executable","arg"]` may be enough. | Simple one-shot batch job. |

**Do not use ENTRYPOINT solely to stop users from changing the container command**: it is not a security boundary. Runtime orchestrators can still override it.

### Can a Dockerfile omit both CMD and ENTRYPOINT?

If the parent image defines one of them, the child image can inherit it. If **the final result specifies no valid executable/entrypoint/command** and the user provides no command at run time, Docker will not know what to execute. Use `docker image inspect` to check the effective config instead of assuming a Dockerfile must always write a CMD itself.

## 42. Operations That Do Not Belong to `RUN`

| Goal | Correct way of thinking |
| --- | --- |
| Download dependencies / install compiler | `RUN` at build time (pin versions, cache properly). |
| Compile binaries | `RUN` in a build stage; consider multi-stage. |
| Copy source code | `COPY`/`ADD` per purpose; do not shell-copy from host outside context. |
| Choose executable at container start | `ENTRYPOINT`/`CMD`. |
| Set env/secrets at deploy time | `docker run -e`, Compose environment/secrets, or orchestrator. |
| Run production DB migrations | Separate migration job/runbook, not default `RUN` or every entrypoint. |
| Write user/runtime data | Volume/database, not baked statically into image build. |
| Cleanly stop server on deploy | Exec-form PID 1 + signal handler + grace period. |

### Common anti-pattern

~~~dockerfile
RUN echo "ready" && sleep 3600
~~~

Once the image build finishes, `sleep` has already ended during the build. Subsequent containers still need their own `CMD`/`ENTRYPOINT`; `RUN` does not keep a process alive.

## 43. Multi-Stage Builds: Build-Stage `RUN` Differs from the Runtime Image

As a project grows, you can write:

~~~dockerfile
# Build stage
FROM alpine:3.21 AS builder
WORKDIR /src
RUN printf 'artifact-v1\n' > /src/artifact.txt

# Final runtime stage
FROM alpine:3.21
WORKDIR /app
COPY --from=builder /src/artifact.txt /app/artifact.txt
CMD ["cat", "/app/artifact.txt"]
~~~

**The `RUN` instruction in the builder stage** creates the artifact, while the final image receives only the file copied via `COPY --from`. Build tools and temporary files do not automatically appear in the final stage.

### Key points

- Each `FROM` begins a stage with its own filesystem/config.
- `RUN` belongs to the current stage.
- The **final image's `CMD`/`ENTRYPOINT`** determines the runtime command.
- If an artifact is not copied into the final stage, runtime will not see it even if the build stage created it successfully.

This is a standalone Alpine example and does not replace the Python lab Dockerfile. It illustrates that the build-time/runtime mental model still holds when BuildKit uses multi-stage builds.

## 44. Security and Supply Chain: Build-Time Commands Carry Power Too

In CI, `RUN` can execute code/scripts fetched externally or build dependencies. That introduces supply-chain risks:

- `RUN curl URL | sh` can execute unpinned/unverified content.
- Using `latest` for bases/dependencies makes rebuilds hard to control.
- Passing tokens via `ARG` can leak them into build metadata/history.
- Running builds with a privileged Docker socket on an untrusted CI runner can grant host control.
- `COPY . .` easily pulls secrets or local configs into the image.
- An ENTRYPOINT designed to run as root even when privileges are unnecessary.

### Small but effective practices

1. Select base images from trusted registries, track patches, and consider pinning digests.
2. Maintain `.dockerignore` and selective `COPY`.
3. Do not run scripts from unknown sources merely because the Dockerfile builds.
4. Use BuildKit secret mounts for build-time secrets; inject runtime secrets via orchestrator tooling.
5. Run apps as an unprivileged user whenever feasible.
6. Attach CI provenance/version metadata and verify artifact digests.
7. Use healthchecks/readiness probes beyond `CMD` when serving traffic.

**Image build success does not equal a secure or well-operated image.** This lab only verifies command semantics on a small source; it does not replace a security audit.

## 45. Troubleshooting Table for RUN, CMD, and ENTRYPOINT

| Symptom | Common cause | Verification / resolution |
| --- | --- | --- |
| `docker build` hangs indefinitely | `RUN` starts a server or sleep that never exits. | Check Dockerfile steps and build logs; put servers in CMD/ENTRYPOINT. |
| `RUN echo` appears at build time but not at run time | `RUN` only executes during build. | Check image marker/layer; distinguish from runtime logging. |
| `RUN cd /app` then `RUN pwd` is not in `/app` | Separate `RUN` commands use separate shells. | Use `WORKDIR /app` or chain inside the same RUN. |
| Second build does not print `RUN` output | BuildKit cache hit. | `docker build --progress=plain`; check cache inputs. |
| `COPY app.py` reports not found | Wrong build context or excluded by `.dockerignore`. | Check directory where `docker build ... .` runs and ignore rules. |
| Image builds OK but `docker run` reports no command | No effective CMD/ENTRYPOINT and no CLI command provided. | `docker image inspect .Config.Cmd/.Entrypoint`. |
| `docker run IMAGE inspect` says executable not found | Image has no ENTRYPOINT script; CMD was replaced by `inspect`. | Supply full executable or appropriate ENTRYPOINT. |
| `docker run IMAGE inspect` still runs `greet` | Shell-form ENTRYPOINT does not forward arguments. | Inspect entrypoint; switch to exec form. |
| `docker run IMAGE --help` does not show app help | CMD-only image tries to run `--help` as an executable. | Use a CLI ENTRYPOINT or supply executable in command. |
| `CMD ["echo","$APP_NAME"]` prints literal `$` | Exec form does not perform shell expansion. | Read env inside app or invoke `sh -c` explicitly. |
| `ENTRYPOINT` and CMD combine arguments unexpectedly | Mixed shell/exec forms, or base image has inherited metadata. | Inspect full image config; review docs matrix. |
| First `CMD` does not take effect | Multiple CMDs present; only the last applies. | Keep only one final CMD per stage. |
| Child image ignores base CMD | Defining a new ENTRYPOINT resets inherited CMD. | Re-declare CMD in the child Dockerfile. |
| `docker run --entrypoint sh` loses default args | `--entrypoint` clears image CMD. | Pass new arguments after the image name. |
| Compose `command: null` differs from `command: []` | `null` uses image default; `[]` overrides to empty. | `docker compose config`; test one-shot. |
| New Compose `entrypoint` drops image CMD | Compose non-null entrypoint ignores image CMD. | Specify `command` explicitly when overriding. |
| Slow container restart/stop | Shell PID 1 does not forward `SIGTERM`, or app lacks signal handler. | `docker top`, logs, entrypoint form, signal handler. |
| Container exits immediately though meant to stay up | One-shot app action, or shell script backgrounds and exits. | `docker ps -a`, `docker logs`, exit code. |
| Runtime `Permission denied` running script | Wrong file mode/shebang/UID or mount permissions. | `docker image inspect .Config.User`, `ls -l`, file line endings. |
| `python: can't open file` | Wrong `COPY` path, different `WORKDIR`, missing file in image. | Inspect image via authorized `--entrypoint /bin/sh`. |
| Python still sees old `ENV` variable | CLI override not applied or Compose environment override present. | `docker image inspect .Config.Env`, runtime env/Compose config. |
| `EXPOSE` is set but HTTP is unreachable | No server running or missing port publish. | Check process/listener, `docker run -p`, network policy. |
| Remote registry image differs from local | Tag mutated, or different base digest/platform. | Check image digest, registry reference, `docker version`. |
| Build ARG left secret in history | Passing secrets via ARG/ENV is unsafe. | Secret incident response, BuildKit secret mounts, rotation. |
| Lab cleanup affects other resources | Used global prune/force remove or colliding names. | Verify ownership; delete by specific name. |

### Short diagnostic commands, mostly read-only

~~~bash
docker context show
docker image inspect --format '{{json .Config.Entrypoint}}' df002-demo:exec
docker image inspect --format '{{json .Config.Cmd}}' df002-demo:exec
docker image inspect --format '{{.Config.User}}' df002-demo:exec
docker image history df002-demo:exec
docker ps -a --filter name=df002-
docker compose config
~~~

For a running container:

~~~bash
docker top CONTAINER_NAME
docker container inspect --format '{{json .Args}}' CONTAINER_NAME
docker logs --tail 30 CONTAINER_NAME
~~~

`CONTAINER_NAME` is a placeholder. `docker compose config` is only meaningful inside the right Compose project/`-f` inputs.

## 46. Case Study: A `RUN` That Looks Like It Starts a Server, Yet the Container Serves Nothing

### Scenario

Dockerfile:

~~~dockerfile
FROM python:3.12-alpine
COPY server.py /app/server.py
RUN python /app/server.py
CMD ["echo", "image-ready"]
~~~

If `server.py` runs forever, the **build** process may never finish. If it runs briefly and exits, the image still only has `CMD echo` as its startup default. The container has no server.

### Root cause

`RUN` executes commands in the build environment; it **does not keep a build-time daemon alive into runtime**. A Docker image only stores filesystem snapshots/config, not live processes.

### Fix

~~~dockerfile
FROM python:3.12-alpine
COPY server.py /app/server.py
CMD ["python", "-u", "/app/server.py"]
~~~

This is still a snippet; a production server needs ports, healthchecks, a non-root user, resource/security configs, and proper graceful signal handling.

**Verification criterion:** `docker build` finishes, `docker run` spawns the server process, endpoints/healthchecks can be verified, and stop signals are handled. Do not conclude success from build output saying "server started" alone.

## 47. Case Study: Application Misses `SIGTERM` Because of Shell-Form ENTRYPOINT

### Scenario

~~~dockerfile
ENTRYPOINT python -u /app/server.py
~~~

The container runs, but on deployment stop/recreation it waits out the entire timeout and receives `SIGKILL`. In-flight requests are aborted and the worker fails to flush state.

### Possible causes

- PID 1 is `/bin/sh -c`, with Python as a child process.
- The shell does not forward the stop signal as the program expects.
- The Python app lacks a SIGTERM handler/graceful shutdown.
- The shutdown timeout needed by the app exceeds the configured grace period.

### Verified fix

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/server.py"]
~~~

Or a wrapper script:

~~~sh
#!/bin/sh
set -eu
exec python -u /app/server.py
~~~

Then **test with `docker stop`** using finite timeouts, check logs/exit status, and test request draining in staging. **Do not assume changing syntax alone solves every graceful shutdown issue.**

## 48. Case Study: Operator Passes an Argument, Image Launches the Wrong Tool

### Scenario

A CLI image is intended to be run as:

~~~text
docker run my-cli --help
~~~

but the Dockerfile only has:

~~~dockerfile
CMD ["/usr/local/bin/my-cli", "serve"]
~~~

When calling `docker run my-cli --help`, Docker tries to find an executable named `--help`. The error may resemble "executable file not found in $PATH".

### Solution

~~~dockerfile
ENTRYPOINT ["/usr/local/bin/my-cli"]
CMD ["serve"]
~~~

Now `docker run my-cli --help` passes `--help` to the right program. Users can still use `docker run --entrypoint ...` if they genuinely need to swap the executable.

**Do not convert every server image to ENTRYPOINT reflexively**; choose the pattern based on UX goals and deployment workflow.

## 49. Case Study: Compose Overrides Command but Drops Crucial Args

### Scenario

Image:

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["greet", "--name", "Docker"]
~~~

Compose:

~~~yaml
services:
  demo:
    image: df002-demo:exec
    command: ["--name", "Compose"]
~~~

Compose `command` **replaces** CMD; it does not keep `greet` from the old CMD. The actual process runs roughly as:

~~~text
python -u /app/app.py --name Compose
~~~

With the lab's `app.py`, because `action` defaults to `greet`, this command **may still succeed**, whereas another CLI requiring a positional subcommand would fail. This illustrates why you must inspect **exact runtime argv**, rather than guessing.

### Good habits

- Write the complete argument list needed in Compose `command`.
- Use `docker compose config` to inspect the effective model.
- Run a one-shot test and inspect `Path/Args`.
- Never write a partial override assuming Docker will "merge" the image's CMD array.

## 50. Case Study: A Dockerfile Builds Successfully but Copies Secrets

### Scenario

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY . .
CMD ["python", "app.py"]
~~~

The build context happens to contain:

~~~text
.env
id_rsa
private-config.json
~~~

Without `.dockerignore` or selective `COPY` rules, those files can end up in image filesystem/layers and be distributed upon push.

### Remediation

1. Do not push an image that may contain secrets.
2. If already published, execute incident response: revoke/rotate credentials, determine image/registry cache scope, and coordinate artifact deletion per policy.
3. Use `.dockerignore`, selective `COPY`, and build-context checks.
4. For build-time secrets, use BuildKit `RUN --mount=type=secret`, not `ARG TOKEN`.
5. For runtime secrets, use a secret manager/orchestrator; do not bake tokens into the Dockerfile.

**An image that already contains a secret in an earlier layer does not become safe by adding `RUN rm /app/.env` in a later layer.** Layer history can still retain the bytes. You must rebuild from a clean source and remediate the old artifact.

## 51. Practice Evaluation Checklist for Your First Dockerfile

Before concluding you understand all three directives, fill in the evidence yourself:

| Evidence | Command/test | Pass condition |
| --- | --- | --- |
| Image builds | `docker build -t df002-demo:exec .` | Build exits 0. |
| RUN creates marker | `docker run --rm df002-demo:exec inspect` | `build_marker` has expected content. |
| Non-root user | `inspect` output | `uid=10001` in Linux lab. |
| Correct WORKDIR | `inspect` output | `cwd=/app`. |
| Exec-form entrypoint | `docker image inspect` | Python + `app.py` in `Entrypoint`. |
| Default CMD | `docker run --rm df002-demo:exec` | Prints name `Docker`. |
| Override CMD | `docker run ... greet --name Lan` | Prints name `Lan`, does not also run default. |
| ENTRYPOINT preserved on arg change | `docker run ... inspect` | Runs `app.py inspect`. |
| ENTRYPOINT override | `--entrypoint /bin/sh ... -c ...` | Shell runs, old CMD is not appended. |
| CMD-only lacks EP | `docker image inspect df002-demo:cmd-only` | Defaults match CMD-only pattern. |
| CMD-only executable override | `docker run ... python ... inspect` | Runs Python inspect. |
| Shell CMD expands env | `-e APP_NAME=RuntimeOverride` | Output contains `RuntimeOverride`. |
| Shell ENTRYPOINT ignores positional args | `docker run ...shell-entry inspect` | Does not turn into app inspect. |
| Stop signal reaches PID 1 | `docker stop df002-signal` | Logs `received-signal`/`stopped-cleanly`. |
| Compose command override | `docker compose run --rm demo` | Prints name `Compose`. |
| No leftover lab containers | `docker ps -a --filter name=df002-` | No unexpected containers remain. |

**Note:** Outputs/IDs/versions depend on the environment. This table lists expected criteria, **not a report of lab runs executed during authoring**.

## 52. Variant Exercises

### Exercise 1 — Change the default command

In `Dockerfile`, change:

~~~dockerfile
CMD ["inspect"]
~~~

Rebuild under a **new** tag `df002-demo:inspect-default`, run `docker run --rm ...`, and explain why `ENTRYPOINT` is still the Python script.

**Criterion:** Do not edit `ENTRYPOINT`, only change the default arguments.

### Exercise 2 — Change the environment variable

Keep the original Dockerfile and run:

~~~bash
docker run --rm -e APP_NAME=EnvTest df002-demo:exec greet
~~~

Explain why the name is `EnvTest`, yet:

~~~bash
docker run --rm -e APP_NAME=EnvTest df002-demo:exec
~~~

still prints `Docker`.

### Exercise 3 — Intentional shell expansion

Compare:

~~~dockerfile
CMD ["echo", "$APP_NAME"]
~~~

and:

~~~dockerfile
CMD ["sh", "-c", "echo \"$APP_NAME\""]
~~~

Predict the output yourself, then build a **CMD-only** image so the lab image's ENTRYPOINT does not add unexpected args.

### Exercise 4 — PID 1/stop

Run `df002-demo:exec wait` with a dedicated container name, observe `docker top`, stop via `docker stop`, and read logs. Try a shell-form version **only in the lab** and compare the process tree/stop behavior; do not turn the test into an infinite loop.

### Exercise 5 — Diagnose before editing the Dockerfile

An image builds successfully, but the CLI reports `executable file not found`. Before rebuilding, collect:

~~~bash
docker image inspect --format '{{json .Config.Entrypoint}}' IMAGE
docker image inspect --format '{{json .Config.Cmd}}' IMAGE
~~~

Explain whether the image has an ENTRYPOINT, what `docker run IMAGE ARG` is overriding, and where the executable actually exists.

## 53. Self-Assessment Questions

**Question 1.** Does `RUN` execute again on every `docker run`?

*Hint:* No; it is a build-time instruction.

**Question 2.** Can a file created by `RUN printf ... > /app/x` persist in the image?

*Hint:* Yes; filesystem changes are snapshotted into the image unless masked/deleted in a later step.

**Question 3.** Does `RUN cd /app` change the working directory permanently?

*Hint:* No; use `WORKDIR`.

**Question 4.** Does `CMD` execute when the builder encounters that instruction?

*Hint:* No; it defines runtime command/defaults.

**Question 5.** Can two `CMD` instructions both take effect in a single Dockerfile stage?

*Hint:* No; only the last one takes effect.

**Question 6.** With `ENTRYPOINT ["tool"]` and `CMD ["run"]`, what does `docker run IMAGE test` run?

*Hint:* `tool test`, not `tool run test`.

**Question 7.** With no ENTRYPOINT, what does `docker run IMAGE test` mean?

*Hint:* Uses `test` as the executable/command overriding CMD.

**Question 8.** Does `docker run --entrypoint /bin/sh IMAGE -c '...'` keep the default CMD?

*Hint:* No; Docker clears the default CMD.

**Question 9.** Does shell-form `ENTRYPOINT tool run` automatically forward CMD args to `tool`?

*Hint:* Not the way exec-form ENTRYPOINT does.

**Question 10.** Is the JSON array `CMD ['echo','hi']` valid?

*Hint:* No; exec form requires JSON double quotes.

**Question 11.** Does `CMD ["echo", "$HOME"]` perform shell expansion?

*Hint:* No; unless a shell is explicitly invoked.

**Question 12.** Can `RUN echo "$HOME"` expand `$HOME`?

*Hint:* Shell-form RUN on Linux invokes a shell.

**Question 13.** Why is exec-form ENTRYPOINT usually better than shell form for long-running servers?

*Hint:* The main process receives signals directly and PID 1 behavior is clearer.

**Question 14.** Does using exec form automatically make an app shut down gracefully?

*Hint:* No; the app must handle signals, child processes, and deadlines.

**Question 15.** Does `--build-arg` automatically become a runtime environment variable?

*Hint:* No; `ARG` and `ENV` are distinct.

**Question 16.** Does `ENV APP_NAME=Demo` expand `"$APP_NAME"` inside an exec-form CMD?

*Hint:* No; the variable exists in the environment, but no shell expansion occurs.

**Question 17.** Where does `COPY app.py` get the file from?

*Hint:* The build context, after applying `.dockerignore`.

**Question 18.** Why is `COPY . .` risky?

*Hint:* It can pull secrets/caches/local files into the image.

**Question 19.** Does `EXPOSE 8080` automatically create host port 8080?

*Hint:* No; port publishing/mapping and an actual listening server are required.

**Question 20.** Are Compose `command: null` and `command: []` the same?

*Hint:* No; one uses the image default, the other overrides to empty.

**Question 21.** Does a non-null Compose `entrypoint` automatically keep the image CMD?

*Hint:* No; Compose ignores the default CMD when overriding entrypoint.

**Question 22.** Why might a second `docker build` not re-execute `RUN`?

*Hint:* BuildKit cache.

**Question 23.** When a parent image has CMD and a child Dockerfile changes ENTRYPOINT, what needs to be checked?

*Hint:* Inherited CMD may be reset; redeclare CMD in the child image.

**Question 24.** Do `docker image inspect .Config.Cmd` and `docker container inspect .Args` return the same kind of data?

*Hint:* No; one shows image defaults, the other shows args of the created container.

## 54. First Dockerfile Review Checklist

- [ ] Selected a lab Docker context/Engine, not production.
- [ ] Source `app.py`, `Dockerfile`, and `.dockerignore` exist in the proper context.
- [ ] `FROM` uses a trusted base image, recognizing tags can be mutable.
- [ ] `WORKDIR` is an explicit path, not dependent on `RUN cd`.
- [ ] `COPY` brings only necessary files into the image.
- [ ] `.dockerignore` excludes secrets, repository metadata, and unnecessary local artifacts.
- [ ] `RUN` only performs build-time setup/artifact creation, not infinite server processes.
- [ ] Verified files created by RUN remain in the image after build.
- [ ] Understands BuildKit cache and does not assume build success means RUN re-executed.
- [ ] `CMD` has only one effective definition for the final stage.
- [ ] `ENTRYPOINT`/`CMD` use valid JSON exec form when clear arguments/signals are desired.
- [ ] No single quotes used inside JSON arrays.
- [ ] Knows `docker run IMAGE args...` replaces entire CMD while keeping exec ENTRYPOINT.
- [ ] Knows `docker run --entrypoint` replaces the executable and clears image default CMD.
- [ ] Distinguishes a CMD-only image from an ENTRYPOINT + CMD image.
- [ ] Shell-form CMD performs shell expansion; exec form does not auto-expand.
- [ ] Does not use shell-form ENTRYPOINT when passing positional arguments directly to the app.
- [ ] If a shell wrapper is required, considers `exec "$@"` and signal handling.
- [ ] Long-running processes have proper graceful shutdown/stop timeouts.
- [ ] Can read `docker image inspect` and `docker container inspect` to verify config.
- [ ] Understands `ENV` and `ARG` differ in runtime persistence.
- [ ] No tokens/credentials in `ARG`, `ENV`, build logs, or image layers.
- [ ] App runs non-root when feasible; files/paths have proper permissions.
- [ ] Does not confuse `EXPOSE` with host port publishing.
- [ ] Compose `command`/`entrypoint` overrides tested and inspected via `docker compose config`.
- [ ] Does not confuse `null` with `[]` in Compose command/entrypoint.
- [ ] Tested at least one default mode, one CMD override, and one ENTRYPOINT override.
- [ ] Tested `docker stop` on the demo process and read logs/exit code.
- [ ] Created no unnecessary named volumes, published ports, or Docker socket mounts for the lab.
- [ ] Checked image/user/working directory via metadata.
- [ ] Anti-pattern examples are not applied to production.
- [ ] Cleanup targets exact lab container/image names; no global prune used.
- [ ] If Dockerfile changed after build, rebuilt the right image tag/version before testing.
- [ ] Test outputs are recorded as **actually executed** or expected; not mixed together.

## 55. Cleaning Up All Lab Resources Within Scope

### Step 1 — verify ownership before deletion

~~~bash
docker ps -a --filter name=df002-
docker image ls df002-demo
~~~

If `df002-signal` or `df002-one-shot` were not cleaned up in earlier steps, verify they belong to the lesson and use `docker stop`/`docker rm` per their state; **do not use `-f` or delete containers with unclear owners**.

### Step 2 — clean up the test Compose project

Inside `dockerfile-002-lab`:

~~~bash
docker compose ps -a
docker compose down
~~~

Do not run `docker compose down -v`; the lab needs no volumes, and it is good habit to avoid data-deletion operations in case config was modified.

### Step 3 — clean up image tags created by the lab

If certain these are the tags you just created and no containers still reference them:

~~~bash
docker image rm \
  df002-demo:exec \
  df002-demo:cmd-only \
  df002-demo:shell-cmd \
  df002-demo:shell-entry
~~~

If you created extra tags `df002-demo:inspect-default` or `:versioned` for the variant exercises, delete those tags **only after verifying ownership**.

**Do not run** `docker image prune -a`, `docker system prune --volumes`, or delete the Docker data-root directly. The `python:3.12-alpine` image may be used by other projects; do not delete it arbitrarily.

### Step 4 — verify after cleanup

~~~bash
docker ps -a --filter name=df002-
docker image ls df002-demo
~~~

The `app.py`, `Dockerfile*`, `compose.yaml`, and `.dockerignore` files are **learner-created files in the lab directory**; only delete this directory yourself if it contains solely lab contents and no important files.

## 56. Summary

A reliable first Dockerfile is not just a file that "builds an image," but one that makes clear **when each instruction executes** and **which command becomes the main process**.

**`RUN` executes during build** and saves filesystem changes, making it suitable for preparing artifacts/installing dependencies. **`CMD` records the image's default command or args** and is overridden by commands/arguments after the image name in `docker run`. **`ENTRYPOINT` records the main program**; when used in exec form with an exec-form CMD, Docker combines executable + default args, whereas `--entrypoint` replaces the executable and clears the default CMD.

**Exec form and shell form are not merely stylistic differences.** Shell form supports expansion/pipes but can cause unexpected behavior with arguments and PID 1. Exec form is clearer for long-running applications and convenient for controlling graceful shutdown; the application still needs to handle signals properly.

The Python lab and four image variants let you self-verify using `docker build`, `docker run`, `docker image inspect`, `docker container inspect`, and `docker stop`. These practices form the foundation for moving into Docker Compose, BuildKit, multi-stage builds, image security, and safe deployment/recovery.

**Practice sequence to remember:** **write Dockerfile → build image → inspect defaults → run default → override CMD → override ENTRYPOINT → observe PID 1/signals → compare shell/exec → test Compose → cleanup**.

## Official References

- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `RUN`, `CMD`, `ENTRYPOINT`, shell/exec forms, and combination matrix.
- [Docker Docs — Dockerfile overview](https://docs.docker.com/build/concepts/dockerfile/): `FROM`, `WORKDIR`, `COPY`, `RUN`, `CMD`, and build context.
- [Docker Learn — Write your first Dockerfile](https://docs.docker.com/learn/content/write-your-first-dockerfile/): first Dockerfile workflow, build/run, and checking command defaults.
- [Docker Docs — Overriding container defaults](https://docs.docker.com/get-started/docker-concepts/running-containers/overriding-container-defaults/): overriding `CMD`/`ENTRYPOINT` at container run or in Compose.
- [Docker CLI — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `[COMMAND] [ARG...]`, `--entrypoint`, `--env`, `--rm`.
- [Docker Docs — Running containers](https://docs.docker.com/engine/containers/run/): default entrypoint and noting `--entrypoint` clears image CMD.
- [Docker CLI — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): `Config.Entrypoint`, `Config.Cmd`, `Config.WorkingDir`, and `Config.User`.
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): runtime `Path`, `Args`, `State`, and config.
- [Docker CLI — docker image history](https://docs.docker.com/reference/cli/docker/image/history/): build history and layer metadata.
- [Docker CLI — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/): stop signals, timeouts, and container lifecycle.
- [Docker Docs — Build variables](https://docs.docker.com/build/building/variables/): `ARG`/`ENV`, persistence, and security.
- [Docker Docs — Docker build cache](https://docs.docker.com/build/cache/): cache behavior and managing build layers.
- [Docker Docs — Build context](https://docs.docker.com/build/concepts/context/): build context, `.dockerignore`, and `COPY` sources.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): BuildKit secret mounts instead of `ARG`/`ENV`.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): separating build-stage artifacts from the final runtime image.
- [Docker Build Check — JSON args recommended](https://docs.docker.com/reference/build-checks/json-args-recommended/): signal risks from shell-form CMD/ENTRYPOINT.
- [Docker Compose Specification — Container spec command and entrypoint](https://docs.docker.com/reference/compose-file/container-spec/): `command`, `entrypoint`, `null`, and empty overrides.
- [Docker Compose Specification — Merge](https://docs.docker.com/reference/compose-file/merge/): `command`/`entrypoint` overrides when merging Compose files.
- [Docker CLI — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off service run/command overrides.
- [Docker CLI — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): checking the Compose model after merge and interpolation.
