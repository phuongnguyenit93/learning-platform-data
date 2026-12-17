# Shell form vs. direct exec form in containers

## 1. Why does the same command work in a terminal yet fail in a container?

An engineer types a command in a terminal:

```sh
echo "$HOME" && ls /app | head -n 3
```

It works because the terminal's **shell** understands `$HOME`, `&&`, and `|`. Yet when the same string is placed into an **argument list** of a container runtime, those symbols do not automatically become environment variables, command chaining, or pipelines. The program may receive literal `$HOME`, or the runtime may try to locate a nonexistent executable name.

Containers organize commands in two very different ways:

1. **Shell form**: a shell such as `/bin/sh`, Bash, CMD, or PowerShell is launched to interpret a **command string**.
2. **Direct execution form (*exec form*)**: the container runtime receives an **executable and separate arguments** and launches them **without implicitly wrapping a shell**.

These two forms differ in far more than syntax. They determine **who performs variable expansion, who interprets redirection operators, which application receives signals, which process holds PID 1, how arguments are assembled, and what the final exit code represents**.

This lesson belongs to the **Remote Environments** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. The module focuses on mastering shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripts, processes, and `PATH`, while distinguishing Bash from PowerShell for safe, testable automation. Here, those concepts apply to **Dockerfiles, Docker/Compose commands, Kubernetes, and container sessions on remote hosts**. These are general shell and process principles, **not tied exclusively to any single programming language**.

### 1.1. Learning objectives

After studying this lesson, you will be able to:

- Distinguish **shell form** from **exec form** in Dockerfile `RUN`, `CMD`, and `ENTRYPOINT`.
- Explain which process is the shell, and why exec form does not automatically provide `|`, `&&`, `>`, or `$VAR` expansion.
- Understand the relationship between image `ENTRYPOINT`, `CMD`, `docker run` arguments, and the main container process.
- Invoke commands inside running containers via `docker exec` with accurate shell/argv boundaries.
- Distinguish **Compose `command`/`entrypoint`** and **Kubernetes `command`/`args`** from Dockerfiles without assuming they run through a shell automatically.
- Trace variable expansion across **caller shell → deployment tool → container environment → inner container shell**.
- Understand the impact of PID 1, `exec` in entrypoint scripts, shutdown signals, and child cleanup.
- Recognize shell-less images, Windows images needing CMD/PowerShell, and nuances when running Docker on remote hosts.
- Avoid shell injection, secret leaks, bad quoting, and confused stdout/stderr streams and exit codes.
- Self-test using small experiments, error matrices, and exercises with answers.

### 1.2. Core principle

**A string that looks like a shell command is not automatically parsed as a shell command.** There must be **an actual shell launched**—either via Dockerfile shell form, runtime configuration, or explicitly invoking `sh -c`/`bash -c`/`powershell -Command`.

Conversely, an exec-form directive can still launch a shell **explicitly**, for example:

```dockerfile
ENTRYPOINT ["/bin/sh", "-c", "exec my-service"]
```

Syntactically in the Dockerfile this is still **exec form**, yet the invoked executable happens to be a **shell**. What matters is **whether Docker/runtime implicitly adds a shell**, not "a container can never contain a shell".

## 2. Three layers to separate: terminal, container tool, and inner process

When running a Docker command from a developer machine, multiple interpretation layers may exist:

```mermaid
flowchart TD
    A["User types command"] --> B["Caller machine shell: Bash/PowerShell/CMD"]
    B --> C["Docker/Compose/kubectl client"]
    C --> D["Container runtime / server host"]
    D --> E{"Does spec invoke an inner shell?"}
    E -->|"No"| F["Invoke executable + argv directly"]
    E -->|"Yes"| G["Launch sh/cmd/powershell to parse string"]
    G --> H["Commands/script executed by shell"]
    F --> I["stdout, stderr, exit status"]
    H --> I
```

**Layer 1 — Caller machine shell:** before Docker sees any arguments, your terminal shell may process quotes, variables, wildcards, redirects, or pipelines. For instance, Bash expands `"$HOME"` if you use double quotes on the command line.

**Layer 2 — Client/deployment spec:** Docker CLI, Compose, or Kubernetes apply **their own** syntax rules. Compose interpolates variables from the project environment; Kubernetes substitutes select variable references in `command`/`args`.

**Layer 3 — Process inside the container:** if the process is `/bin/sh -c`, the inner shell parses the command further. If the process is `/usr/local/bin/server`, shell characters are untouched by the runtime unless **the server itself** interprets them.

A classic bug is **expanding variables at the wrong layer**: a variable meant to be read inside the container expands on the laptop instead; or an author expects Compose to substitute `$VAR` in an argument list when the value passes through verbatim.

### 2.1. Quick comparison

| Question | Shell form | Direct execution (exec form) |
| --- | --- | --- |
| Typical input | One **command string** for a shell to parse | Executable + array of arguments |
| Chaining operators, pipelines, redirects | Take effect if shell supports and syntax is valid | Have no automatic shell effect |
| `$HOME` | Expanded by shell in appropriate context | Passed as literal text if just an argument |
| Globbing `*.log` | Expanded by shell | Not expanded automatically |
| Shell process spawned | Yes | No, unless the chosen executable is itself a shell |
| PID 1 | May be a shell wrapper | Often the main executable if it starts the container |
| Signals/cleanup | Depends on wrapper and `exec`/forwarding | Main process receives runtime signals directly |
| Shell injection risk | Higher when concatenating untrusted strings | Lower with argument lists; still validate inputs |

**Do not treat exec form as a security sandbox by itself.** The invoked program still runs with the container's permissions, filesystem, network, and capabilities. It simply avoids an **implicit shell-parsing layer**.

## 3. Dockerfile: shell form vs. exec form of `RUN`

`RUN` defines a step executed **while building the image**, not an application command that runs on every container start. `RUN` has two primary forms.

### 3.1. Shell form of `RUN`

```dockerfile
# Linux image with /bin/sh; only an illustrative base tag.
FROM alpine:3
RUN echo "Build starting" && mkdir -p /opt/demo
```

In a **Linux Dockerfile** with the default shell, this shell form conceptually runs as:

```text
/bin/sh -c 'echo "Build starting" && mkdir -p /opt/demo'
```

The shell interprets `&&`, quotes, and shell expansions. If the first command exits unsuccessfully, `&&` skips the second command.

**Reproducibility note:** `alpine:3` is an illustrative tag not pinned to a specific patch/digest; production images should pin versions/digests and use maintained bases per policy. These examples do not require running real builds to understand the concept.

### 3.2. Exec form of `RUN`

```dockerfile
FROM alpine:3
RUN ["mkdir", "-p", "/opt/demo"]
```

This is a **JSON array**: the first item is the executable, and remaining items are arguments. The Dockerfile does not insert `/bin/sh -c` to parse shell operators.

**Non-equivalent** example:

```dockerfile
# WRONG if expecting && to execute as a shell operator.
RUN ["echo", "hello", "&&", "mkdir", "/opt/demo"]
```

Here `echo` merely prints all arguments, including `&&`. No separate `mkdir` command is run by a shell.

### 3.3. Need shell syntax inside exec form? Invoke the shell explicitly

```dockerfile
FROM alpine:3
RUN ["/bin/sh", "-c", "echo build && mkdir -p /opt/demo"]
```

This is **Dockerfile exec form**, yet it launches a **shell** as the executable. The inner shell receives the string after `-c` and parses `&&`.

Thus:

- *Shell form* = Dockerfile automatically applies the configured shell.
- *Exec form running a shell* = you explicitly request `sh`/`bash`/`cmd`/`powershell` as the executable.
- *Exec form running a tool directly* = no added shell.

### 3.4. `RUN` does not set the container's default runtime command

`RUN` executes during **the build stage**, and its filesystem result becomes part of the image layer/build output. The default command at **runtime** is set by `CMD`/`ENTRYPOINT` plus runtime/orchestrator overrides.

Do not expect `RUN echo "Hello"` to print again on `docker run`; that was **build** output.

### 3.5. Shell form and build cache/secrets

Because shell form supports interpolation, never use it to embed tokens or passwords on command lines. Secrets can leak through build logs, history, environment, image layers, or cache if `ARG`/`ENV`/files are misused.

When builds need secrets, use builder-supported secret mounts/credentials with clear scoping and cleanup. **Exec form does not make a command containing secrets safe either.**

## 4. Dockerfile: `CMD` is the default command, `ENTRYPOINT` defines the main program

These two instructions belong to **container runtime configuration**, distinct from build-time `RUN`. They interact closely with each other and with `docker run` arguments.

### 4.1. `CMD` in shell form

```dockerfile
FROM alpine:3
CMD echo "Container started"; date
```

On Linux with the default Dockerfile shell, this invokes the shell to run the string. Because of `;`, both `echo` and `date` run sequentially even if the first fails. The shell's final exit status will not necessarily preserve an earlier failure.

**Do not assume two equal main processes exist:** the shell interprets those commands inside a single process tree with its own lifecycle and signal behavior.

### 4.2. `CMD` in exec form

```dockerfile
FROM alpine:3
CMD ["/bin/sleep", "60"]
```

The goal is launching `/bin/sleep` directly with argument `60`, with zero shell parsing. In Alpine, `sleep` may be provided by BusyBox and the real path should be verified when running; here the JSON structure and intent are the focus.

If the binary is absent in the image or incompatible with container architecture, the container **fails to start** even though the JSON syntax is valid.

### 4.3. Exec-form `ENTRYPOINT`: fixed app, `CMD` as default parameters

```dockerfile
FROM alpine:3
ENTRYPOINT ["/bin/echo"]
CMD ["default", "message"]
```

With no overriding arguments, the main process corresponds to:

```text
/bin/echo default message
```

If the user runs:

```bash
docker run --rm demo-image hello world
```

and the image was built with the config above, `hello` and `world` replace the **CMD arguments** and get appended after the exec-form `ENTRYPOINT`:

```text
/bin/echo hello world
```

`demo-image` is a **fictional pre-built image name**, not a public image to pull directly.

### 4.4. `CMD` and `ENTRYPOINT` are not two sequential commands

Beginners sometimes imagine Docker runs `ENTRYPOINT`, waits for it to finish, and then runs `CMD`. With **exec-form `ENTRYPOINT`**, `CMD` normally provides **default arguments** to `ENTRYPOINT`, not an independent second step.

Rules to remember:

| Image config | Run with no overrides | Run with extra args on `docker run` |
| --- | --- | --- |
| Exec-form `CMD` only | Runs CMD executable/args | Usually replaces CMD with runtime command/args |
| Exec-form `ENTRYPOINT` only | Runs ENTRYPOINT | Usually appends runtime args after ENTRYPOINT |
| Exec-form `ENTRYPOINT` + exec-form `CMD` | ENTRYPOINT + CMD as default args | Runtime args replace default CMD portion |
| Shell-form `ENTRYPOINT` | Shell interprets ENTRYPOINT string | Never expect CMD/runtime args to append like a normal argv array |

With shell-form `ENTRYPOINT`, Docker documentation warns that **`CMD` arguments** and `docker run` arguments do not behave like exec form; inspect the exact shell invocation rules and never build a CLI interface assuming natural argument appending.

### 4.5. Watch out for shell-form `ENTRYPOINT`

```dockerfile
FROM alpine:3
ENTRYPOINT echo "Starting" && sleep 120
```

Docker usually starts a shell to interpret that string. Unless the shell uses `exec` to replace itself with the final process, `sleep` runs as a child and **does not directly receive stop signals** sent by the runtime to the main process.

For long-running applications, exec form usually provides a cleaner lifecycle:

```dockerfile
FROM alpine:3
ENTRYPOINT ["/bin/sleep", "120"]
```

Exec form alone does not make every app handle signals properly; the executable itself must also implement proper shutdown handling.

### 4.6. Using `CMD` for default flags

A common pattern:

```dockerfile
ENTRYPOINT ["/usr/local/bin/report-service"]
CMD ["--config", "/etc/report/service.yaml"]
```

This is an illustrative layout, working only if that binary and file exist in the image. It lets `docker run image --config /etc/report/other.yaml` swap default `CMD` flags while keeping the main executable.

**Note:** when overriding `CMD`, you must supply **all required arguments**; Docker does not merge two flag arrays by key.

## 5. JSON exec form: one element equals one argument

Dockerfile exec form uses a **JSON array**, not an arbitrarily split shell string. The first element is the program; the rest pass as separate arguments through the runtime interface.

### 5.1. Whitespace inside an argument

```dockerfile
ENTRYPOINT ["/usr/local/bin/converter"]
CMD ["--input", "/data/My Reports/file.csv", "--output", "/output/result.json"]
```

`/data/My Reports/file.csv` is **one array element**, even with spaces. Never add extra shell quotes **inside** JSON strings:

```dockerfile
# DO NOT DO THIS: quote characters become part of the data if written like this.
CMD ["--input", "\"/data/My Reports/file.csv\""]
```

Unless the binary explicitly wants literal quotes in the filename, it will look for a path containing **actual quote characters**.

### 5.2. `$VAR` is not automatically expanded by a shell

Suppose an image has:

```dockerfile
ENV DATA_DIR=/data
CMD ["echo", "$DATA_DIR"]
```

Exec form sends literal `$DATA_DIR` to `echo`. No `sh` substitutes `/data`.

If shell expansion is desired:

```dockerfile
ENV DATA_DIR=/data
CMD ["/bin/sh", "-c", "printf '%s\\n' \"$DATA_DIR\""]
```

Or better yet for code you own: have the application **read environment variables via its language API**, rather than wrapping it in a shell just to interpolate one parameter.

### 5.3. `|`, `&&`, `>`, and `*` are not operators inside argv

```dockerfile
# NOT a pipeline:
CMD ["cat", "/data/input.txt", "|", "head", "-n", "3"]
```

`cat` tries to open files named `|`, `head`, `-n`, and `3`; output depends on `cat`. Docker has no reason to launch `head` as a second process.

For a pipeline, a shell is required:

```dockerfile
CMD ["/bin/sh", "-c", "cat /data/input.txt | head -n 3"]
```

Yet pipelines bring their own exit-code contract: with `/bin/sh` instead of Bash, never assume `pipefail` exists; standard pipeline status reflects the last command and can hide a `cat` failure.

### 5.4. JSON requires double quotes and proper escaping

```dockerfile
# Valid Dockerfile JSON exec form:
CMD ["echo", "hello"]

# Invalid JSON:
# CMD ['echo', 'hello']
```

JSON requires **double quotes** for strings. Inside JSON, backslashes must be escaped per JSON rules—critical for Windows paths or shell snippets containing `\`.

Conceptual JSON array with a Windows path:

```dockerfile
# Windows container illustration:
CMD ["C:\\Program Files\\Example\\app.exe", "--mode", "batch"]
```

The image must actually be a Windows container and the binary must exist at that path. Never copy Windows examples into a Linux container expecting the path to work.

### 5.5. Exec form does not eliminate the application's own parser

A CLI may still parse `--input=x`, `--`, response files, regexes, or internal wildcards implemented by **itself**. Exec form merely avoids **implicit shell parsing**; special characters can still have meaning inside the application.

With untrusted input, still guard against option injection (e.g., filenames starting with `-`), path traversal, permissions, and executable behavior.

## 6. PID 1 in containers: how shell wrappers affect signals and shutdown

In a Linux container with its own PID namespace, the container's main process is normally **PID 1** inside that namespace. This process plays a critical **lifecycle** role, receiving stop signals from the container runtime and potentially reaping child processes. Shell form can leave the **shell**, instead of your server, sitting at PID 1.

### 6.1. Shell form with a long-running program

```dockerfile
FROM alpine:3
ENTRYPOINT /usr/local/bin/my-server --port 8080
```

This is a **hypothetical snippet** because `my-server` was not copied in. In Linux shell form, the runtime essentially invokes:

```text
/bin/sh -c '/usr/local/bin/my-server --port 8080'
```

If the shell launches `my-server` as a child and stays as the main process, `docker stop` sends the stop signal to **shell PID 1**, not directly to `my-server`. Some shells optimize by exec'ing the final command, yet **never rely on that optimization for shutdown design**.

### 6.2. Exec form puts the application in the main process slot

```dockerfile
FROM alpine:3
ENTRYPOINT ["/usr/local/bin/my-server", "--port", "8080"]
```

With standard images/runtimes, `my-server` becomes the main process and can receive runtime signals directly.

**However, "exec form = automatic graceful shutdown" is false.** The program itself must catch incoming signals, stop accepting requests, close sockets, flush state, and exit before the deadline. An app ignoring `SIGTERM` will still be forcibly killed.

### 6.3. Using a shell script for setup followed by `exec "$@"`

Sometimes an app needs setup before starting: creating directories, checking permissions, rendering a config file, or waiting on dependencies. An entrypoint script can help:

```sh
#!/bin/sh
set -eu

printf 'Starting application\n' >&2
# Safe, error-checked setup; never execute untrusted sources.

exec "$@"
```

Corresponding Dockerfile:

```dockerfile
FROM alpine:3
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["/usr/local/bin/my-server", "--port", "8080"]
```

In this setup:

1. Runtime launches the script (via its shebang interpreter).
2. The script performs preparation.
3. `"$@"` keeps every parameter as a **separate argument**, even with spaces.
4. Shell `exec` **replaces the shell process with the target command**, rather than spawning a child and waiting.
5. If the target command is long-running, it becomes the main process and aligns better with runtime signals.

**This is only a design template:** `my-server` must exist in the image, the script needs valid line endings/permissions/shebang, and setup steps must avoid uncontrolled side effects.

### 6.4. `exec "$@"` vs. `"$@"`

In a shell:

```sh
"$@"
```

**invokes the command as a child process** in most situations, leaving the shell alive waiting for exit status. Whereas:

```sh
exec "$@"
```

tells the shell to replace itself with the target process. Both preserve argument boundaries when quoted properly, yet **process lifecycle** differs.

Never replace `"$@"` with `$*` or `eval "$*"`. Joining arguments into a string and re-parsing breaks paths containing spaces and introduces **shell injection**.

### 6.5. PID 1 also relates to orphans and zombies

Inside a Linux PID namespace, PID 1 handles signals and child reaping specially. A server or shell wrapper spawning subprocesses without waiting on them leaves **zombie processes**.

Depending on the system, you can:

- Have the application **wait/reap** all children it spawns.
- Use a minimal init wrapper like `tini` when supported by the image/runtime.
- Use `docker run --init` in supporting environments to provide an init process handling signals/reaping per runtime contract.

When using an init wrapper, **PID 1 is the init process**, not the app directly; init receives signals and forwards them per its rules. Thus the goal is not "every container must make the app PID 1", but **proper process supervision**.

### 6.6. `docker stop` and stop deadlines

Normally `docker stop` asks the main process to exit via the configured signal (typically `SIGTERM` or the image's `STOPSIGNAL` on Linux), waits a grace period, and forcibly kills it if still alive.

Never assume every OS, Docker version, and runtime uses one **fixed number of seconds**, or that Windows containers mirror Unix signals. Check stop signal/timeout configs in your target environment.

### 6.7. Shell scripts spawning background children must manage them

If an entrypoint runs:

```sh
worker &
main-server
```

without signal forwarding, `wait`, and cleanup, `worker` may not stop cleanly when the container exits. Use a proper supervisor/entrypoint when running multiple processes, rather than launching two background jobs expecting Docker to supervise the whole tree.

Containers are usually simpler to manage with **one main service** having a clear lifecycle, though that is an operational pattern rather than a hard rule prohibiting multi-process containers.

## 7. Variable expansion rules: Dockerfile shell form, exec form, and `ENV`

Consider this Dockerfile:

```dockerfile
FROM alpine:3
ENV APP_MODE=production
ENV APP_ROOT=/srv/app
```

`ENV` lines create environment variables for build/runtime steps per Dockerfile semantics. Yet **reading** them behaves differently across shell form vs. exec form.

### 7.1. Shell form: shell processes `$APP_MODE`

```dockerfile
CMD echo "mode=$APP_MODE"
```

With the default Linux shell, `sh -c` expands `$APP_MODE` inside the **shell process running inside the container**.

If runtime overrides `APP_MODE`, the shell sees the runtime value at launch. The Dockerfile does **not freeze `CMD` into a constant literal at build time** as beginners sometimes assume.

### 7.2. Exec form: no automatic shell expansion

```dockerfile
CMD ["/bin/echo", "mode=$APP_MODE"]
```

`echo` receives the literal argument `mode=$APP_MODE`. If your application calls an environment API (such as `getenv("APP_MODE")`), it reads the runtime value, yet the runtime never substitutes `$APP_MODE` inside argv.

### 7.3. Want expansion while keeping PID 1 clean: `exec` inside shell command

```dockerfile
CMD ["/bin/sh", "-c", "exec /usr/local/bin/my-server --mode \"$APP_MODE\""]
```

The shell expands `APP_MODE` and then **`exec`s** the server. However, passing extra runtime arguments cleanly into a fixed shell `-c` string is awkward. An entrypoint script forwarding `"$@"` or letting the server read env directly is easier to test.

**Never build shell strings from untrusted data** just to expand variables. If variables contain special characters and quoting is imperfect, arguments split improperly; with `eval`, risk escalates further.

### 7.4. Other Dockerfile instructions have their own variable substitution

Instructions such as `WORKDIR`, `COPY`, `ENV`, and `ARG` support variable substitution implemented by the **Dockerfile builder**. That **does not mean** JSON exec form expands shell variables automatically. Know **which instruction, which stage, and who processes the string**.

### 7.5. Build `ARG` and runtime `ENV` are distinct

`ARG` relates to stage-scoped build arguments; `ENV` sets environment carried into image/runtime per Docker rules. Never assume `ARG SECRET=...` is safe or persists at runtime like `ENV`.

Do not place credentials into build args/env thinking only shell form leaks them. Build metadata, history, cache, and logs can record them depending on mechanism and version.

## 8. `docker run`: command and arguments when creating a container

`docker run` creates a new container from an image. Words after the image name either replace the default command or become arguments to an exec-form `ENTRYPOINT`. They **do not automatically spawn a shell inside the container**.

### 8.1. Running an executable directly

```bash
docker run --rm alpine:3 printf '%s\n' hello
```

With Docker runtime and the image present, the client requests running `printf` with separate arguments. Single quotes belong to **host Bash**, keeping `%s\n` as one argument.

`alpine:3` is illustrative; practicing may pull an image over the network. In production, use trusted images, pinned versions/digests, and explicit runtime permissions.

### 8.2. Pipelines outside vs. inside the container

```bash
docker run --rm alpine:3 printf '%s\n' hello | wc -c
```

In host Bash, `| wc -c` is handled by the **host shell**. `wc` runs on the Docker client host, not inside the container.

To run both stages **inside** the container:

```bash
docker run --rm alpine:3 sh -c 'printf "a\nb\n" | wc -l'
```

The host shell keeps `printf ... | wc -l` intact with single quotes; `sh` inside the container parses the pipeline. This assumes the image includes `sh` and `wc`; minimal images may have no shell.

### 8.3. Tokens after the image name depend on `ENTRYPOINT`

Suppose image A has:

```dockerfile
ENTRYPOINT ["/usr/local/bin/my-server"]
CMD ["--port", "8080"]
```

Running `docker run --rm image-a --port 9090` replaces the default `CMD` portion and appends `--port 9090` after the exec-form `ENTRYPOINT`.

By contrast, image B has only:

```dockerfile
CMD ["/usr/local/bin/my-server", "--port", "8080"]
```

Running `docker run --rm image-b /bin/sh` replaces the default command with `/bin/sh` if the image has that shell. These are **hypothetical images**; no real `image-a` or `image-b` exists.

### 8.4. Overriding `ENTRYPOINT` can skip initialization

```bash
docker run --rm --entrypoint /bin/sh image-a -c 'echo diagnostic'
```

`--entrypoint` swaps the entrypoint binary. Doing so can **bypass setup**, permission checks, config generation, or signal logic in the original entrypoint; if the image lacks `/bin/sh`, it fails. Use only for authorized diagnostics, never to circumvent image policy.

### 8.5. Docker options belong before the image name

```bash
# Docker option:
docker run --rm --workdir /tmp alpine:3 pwd

# --workdir after the image is an argument to echo:
docker run --rm alpine:3 echo --workdir /tmp
```

Distinguish **Docker client** arguments from **container process** arguments. An option-like token belongs to different parsers depending on position.

## 9. `docker exec`: creating an extra process in a running container

`docker exec` differs from `docker run`: it starts **a new process inside an already-running container**, without creating a new container or re-running image `ENTRYPOINT`. Processes started by `docker exec` do not become PID 1 of that container.

### 9.1. Direct form

```bash
docker exec my-container ls -l /app
```

Docker runtime invokes `ls` with its arguments. `my-container` is illustrative; substitute an actually **running** container that contains `ls` and grants permissions.

### 9.2. A multi-word string is not an argument array

```bash
# WRONG if expecting Docker to split this string into echo and hello:
docker exec my-container "echo hello"
```

Host Bash passes `echo hello` as **one single argument**. Docker looks for an executable whose filename literally contains a space, and fails with not found.

Correct for direct execution:

```bash
docker exec my-container echo hello
```

Correct when shell syntax is needed:

```bash
docker exec my-container sh -c 'echo hello && pwd'
```

The second command requires `sh` in the image, and the container shell evaluates `&&`.

### 9.3. `docker exec` and host pipelines

```bash
docker exec my-container cat /app/log.txt | head -n 5
```

`|` sits **outside** Docker's arguments, so `head` runs on the host in that Bash terminal. That is perfectly valid when the caller wants local post-processing.

For an in-container pipeline:

```bash
docker exec my-container sh -c 'cat /app/log.txt | head -n 5'
```

The two differ in where `head` runs, required tools, locale/encoding, bytes crossing Docker client, exit codes, and signal handling.

### 9.4. `-i` and `-t` are more than visual polish

```bash
docker exec -it my-container sh
```

- `-i` keeps stdin open.
- `-t` requests pseudo-TTY allocation when supported.
- The container must be running and contain `sh`.

A PTY can change buffering, newline translation, colors, and stdout/stderr separation. **If the caller needs machine-readable output or separate stdout/stderr, avoid `-t` by default.** Some CI environments also lack a TTY to allocate.

### 9.5. `docker exec` does not start a login shell automatically

```bash
docker exec my-container printenv DEMO_MODE
```

If the image has `printenv`, this checks **a demo variable** in the exec'd process. It does not mean Docker started login Bash or sourced `.bashrc`/startup files.

`docker exec -e DEMO_MODE=test my-container printenv DEMO_MODE` sets the variable for **the exec'd process** without updating image config or modifying the already-running PID 1's environment.

**Never dump raw unparameterized `env`/`printenv` from production containers**: output may expose tokens and sensitive data.

### 9.6. A `docker exec` failure does not prove `ENTRYPOINT` is broken

Common reasons `docker exec` fails:

- Executable missing from the image or lacks execute permissions.
- Script shebang points to a missing interpreter.
- Container is stopped, paused, or runtime forbids exec.
- User, working directory, or permission policy denies it.
- Remote Docker daemon/context lost connectivity.

Separate **failures spawning an auxiliary process** from failures of the main container process. A healthy container may intentionally lack `sh`, `bash`, `ls`, or `ps`.

## 10. Variables and quoting: who expands values first?

A classic mistake is intending to use `$HOME` **inside the container** while letting the host shell replace it with the laptop's home directory.

### 10.1. Double quotes in host Bash expand too early

```bash
docker exec my-container sh -c "printf '%s\n' \"$HOME\""
```

When run from **host Bash**, `$HOME` expands before Docker receives arguments. The container shell sees a string already containing the **host's** home path.

### 10.2. Single quotes on host preserve variables for the container shell

```bash
docker exec my-container sh -c 'printf "%s\n" "$HOME"'
```

Host Bash/POSIX shells do not expand variables inside single quotes. Container `sh` evaluates `"$HOME"` using that process's environment.

Quoting rules in **PowerShell and CMD differ from Bash**; never copy Bash commands blindly into CMD. PowerShell has single-quoted strings yet native argument passing varies by version; CMD does not treat single quotes as protective delimiters like Bash.

### 10.3. Passing untrusted data into `sh -c` via positional parameters

Never concatenate user data into scripts:

```bash
# UNSAFE:
# docker exec my-container sh -c "cat $user_path"
```

Pass data as arguments so it never becomes shell syntax:

```bash
docker exec my-container sh -c 'printf "Arg: <%s>\n" "$1"' sh "$user_path"
```

In `sh -c script sh "$user_path"`:

- `sh` after the script sets `$0` inside the shell script.
- `$user_path` is quoted by host Bash and passed as one argument.
- Inside the container shell, `"$1"` stays a data argument and never executes as shell code.

This snippet only prints text and opens no files. If the target app accepts direct argument lists, **dropping the shell wrapper entirely** is even simpler.

### 10.4. Three escaping layers in one workflow

1. Host shell parses quotes and variables.
2. Docker CLI, Compose, or Kubernetes parses its own format.
3. Container shell (if any) parses the `-c` script.

`\`, `"`, and `$` mean different things at each layer. When debugging, inspect **the argv the client received** and **the argv/script the runtime sent**, rather than stacking random escapes until it "seems to work".

## 11. Docker Compose: a `command` string does not mean it runs under a shell

A Compose file defines services in YAML. `command` can be written as a **string** or a **list**; `entrypoint` can also be specified. However, **never assume "string" means Compose automatically wraps every command in `/bin/sh -c`**.

### 11.1. List form makes arguments explicit

```yaml
services:
  demo:
    image: alpine:3
    command: ["echo", "Hello from Compose"]
```

With an image containing `echo`, the command is two elements: executable and a space-containing argument. No shell is needed to print a string.

**Caveat:** if the image already defines an exec-form `ENTRYPOINT`, `command` entries become **arguments to `ENTRYPOINT`**, rather than replacing the executable. Always check the image's `ENTRYPOINT`/`CMD` before applying to real images.

### 11.2. Do not assume string form enables shell operators

```yaml
services:
  demo:
    image: alpine:3
    command: echo alpha && echo beta
```

In Compose, scalar `command` is not guaranteed to run under the Dockerfile `SHELL` the way Dockerfile shell-form `CMD` does. Never expect `&&` to act as a shell operator just because it sits on one YAML line.

When a shell is genuinely needed, specify the executable explicitly:

```yaml
services:
  demo:
    image: alpine:3
    command: ["/bin/sh", "-c", "echo alpha && echo beta"]
```

Here you explicitly request launching `/bin/sh` with an argument list. The image still needs that shell installed.

### 11.3. Compose interpolation differs from container shell expansion

Example:

```yaml
services:
  demo:
    image: alpine:3
    command:
      - /bin/sh
      - -c
      - 'printf "inside=%s\n" "$$HOME"'
```

In Compose versions supporting `$$`, double dollar signs tell Compose to **leave one literal dollar sign** for the command after config interpolation. The container shell then expands `$HOME`.

Writing a single `$HOME` in Compose lets **Compose interpolate it from the Compose host/project environment** before the container is created—a classic cause of getting host values or empty strings instead of container variables.

The `$$` convention is **Compose-specific**, not universal YAML or Dockerfile syntax. When invoking Compose from a host shell, command-line quoting still follows the host shell.

### 11.4. Compose `entrypoint` and `command` interaction with images

Example:

```yaml
services:
  demo:
    image: alpine:3
    entrypoint: ["/bin/sh", "-c"]
    command: ['printf "Hello from container\n"']
```

Combined, `printf ...` becomes the script argument to the shell. If you swap `entrypoint` to a non-shell executable, that string is no longer parsed as shell code.

**Be careful overriding:** Compose assigns special semantics to `null`, empty strings/lists, and image defaults; one form keeps image defaults while another clears them. Never assume omitting `command` and `command: []` behave identically; consult your Compose version's schema/docs.

### 11.5. `env_file`, `environment`, and shell form are three separate things

In Compose:

- `env_file`/`environment` define environment variables passed into the **container process** per Compose rules.
- `.env` used for **Compose interpolation** does not automatically inject all its variables into the container.
- Shell form vs. exec form decides whether a **shell process parses the command**.

If the container receives `APP_MODE=ci` from Compose, an exec-form app still reads it through environment APIs; it needs no shell expanding `$APP_MODE` unless constructing a text argument.

### 11.6. Inspecting before running

With Compose, `docker compose config` lets you preview the **interpolated and merged configuration** in supporting versions prior to creating containers.

However, output can contain URLs, environment values, or sensitive information. **Never paste raw rendered config into public channels**; redact sensitive values. Rendered config also **does not prove the process will start cleanly** if the binary is absent or `CMD`/`ENTRYPOINT` interact differently.

## 12. Kubernetes: `command`/`args` are not Dockerfile shell form

In Pod specs, `containers[].command` and `containers[].args` take **lists of strings**:

- `command` generally corresponds to **overriding the image `ENTRYPOINT`**.
- `args` generally corresponds to **overriding the image `CMD`**.

The container runtime does not automatically insert a shell to interpret `|`, `&&`, or `>` inside argument strings.

### 12.1. Invoking an executable directly in a Pod

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-direct
spec:
  restartPolicy: Never
  containers:
    - name: demo
      image: alpine:3
      command: ["/bin/echo"]
      args: ["hello", "from Kubernetes"]
```

In a cluster permitting Pod creation, this runs `/bin/echo` with two arguments. `restartPolicy: Never` governs Pod restarts and **does not turn the command into a shell command**.

This is a format example, not a request to create real Pods in production clusters. Use test namespaces with scoped permissions if practicing.

### 12.2. When a shell is needed in a Pod, declare it explicitly

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-shell
spec:
  restartPolicy: Never
  containers:
    - name: demo
      image: alpine:3
      command: ["/bin/sh", "-c"]
      args:
        - 'echo begin; printf "host=%s\n" "$HOSTNAME"'
```

Here the requested executable is `/bin/sh`. The shell evaluates `;` and `$HOSTNAME` **inside the container**, assuming the shell and variable exist.

With an image lacking `/bin/sh`, the Pod cannot run this command. Never add a shell to production images merely to support an unsuitable debug command.

### 12.3. Kubernetes has its own variable substitution in `command`/`args`

Kubernetes supports variable references inside container `command`/`args`, typically written `$(VAR_NAME)` against the container's defined environment.

Illustrative example:

```yaml
containers:
  - name: demo
    image: alpine:3
    env:
      - name: DEMO_VALUE
        value: "hello"
    command: ["/bin/echo"]
    args: ["value=$(DEMO_VALUE)"]
```

This substitution happens in **Kubernetes while preparing arguments**, not shell `$VAR` expansion. If the variable is undefined or escaping mismatches, it can stay literal or resolve per Kubernetes rules; **do not reason from POSIX shell rules**.

For apps capable of reading environment directly, having the binary read `DEMO_VALUE` from process env is usually cleaner than building command strings.

### 12.4. Overriding `command` while keeping `args` can break compatibility

If an image has `CMD` arguments tailored to its original entrypoint, overriding only `command` may feed incompatible flags to the new executable. Conversely, overriding only `args` alters the image entrypoint's behavior.

**Inspect the `command`/`args` pair together with the image config**, rather than reading one YAML field in isolation.

### 12.5. `kubectl exec` also adds no shell automatically

```bash
kubectl exec demo-pod -- ls -l /app
```

This runs `ls` with its arguments inside the selected container; `--` separates `kubectl` options from the command/arguments for the exec'd process.

To use shell operators:

```bash
kubectl exec demo-pod -- sh -c 'echo ready && pwd'
```

The image must include `sh`. In multi-container Pods, select the right container explicitly via `-c`; never assume commands run in whichever container you had in mind.

### 12.6. `kubectl exec -it` shares the same TTY caveats

`kubectl exec -it ... -- sh` requests stdin/TTY for interaction. In automation needing separate stdout/stderr, generally omit `-t` unless genuinely required. TTYs and interactive shells can inject colors, prompts, or unwanted newlines.

### 12.7. Kubernetes Pod termination differs from `kubectl exec`

When a Pod/container stops per Kubernetes lifecycle, runtime manages the main container process and grace period per configuration. A process launched via `kubectl exec` is **auxiliary** and does not replace the container `ENTRYPOINT`. Never treat `kubectl exec` exiting 0 as proof the main application process is healthy; use readiness/liveness/status/logs.

## 13. Linux containers and Windows containers use different default shells

Not every container uses `/bin/sh`. Default Dockerfile shell form depends on the **image platform** and can be altered with `SHELL`.

### 13.1. Default Linux shells and Bash

In Linux Dockerfiles, shell form typically defaults to `/bin/sh -c`. **Never assume `/bin/sh` is Bash**:

- `sh` on Alpine is usually BusyBox ash.
- `/bin/sh` on Ubuntu/Debian is often `dash`.
- Custom images may use another shell or none at all.

Bash-specific syntax:

```bash
[[ -n "$NAME" ]] && echo set
```

is not guaranteed to run under `/bin/sh` on every Linux image. For portable scripts, use POSIX `[ -n "$NAME" ]` where suitable; when Bash is genuinely needed, ensure Bash is installed and **invoke Bash explicitly**.

### 13.2. `SHELL` alters how shell-form instructions are interpreted

```dockerfile
FROM alpine:3
SHELL ["/bin/sh", "-c"]
RUN echo "Executed by configured shell"
```

In a Linux image with Bash installed:

```dockerfile
# Only if /bin/bash exists in the chosen image:
SHELL ["/bin/bash", "-c"]
RUN echo "This uses Bash"
```

`SHELL` affects **shell form of applicable instructions such as `RUN`, `CMD`, and `ENTRYPOINT`** per supported Dockerfile frontend rules. It **does not turn exec form into shell form**:

```dockerfile
SHELL ["/bin/bash", "-c"]
RUN ["/bin/echo", "$HOME"]
```

In exec-form `RUN`, `$HOME` stays a literal argument to `echo` unless the executable itself interprets it.

### 13.3. Windows Dockerfiles typically default to CMD

In Windows containers, Dockerfile shell form typically defaults to `cmd /S /C` per Docker semantics, not `/bin/sh -c`. `%PATH%` variables and CMD operators/quoting **differ from Bash syntax**.

Example **for Windows containers only**:

```dockerfile
# Windows base image required; generic syntax illustration.
RUN echo Hello from CMD
```

This will not run in a Linux image; base image and daemon must support Windows containers.

### 13.4. Windows `SHELL` can select PowerShell

```dockerfile
# Windows container, with PowerShell available:
SHELL ["powershell", "-NoProfile", "-Command"]
RUN Write-Output 'Hello from PowerShell'
```

After this directive, shell-form `RUN` uses PowerShell per that array in supporting environments. If the image lacks PowerShell or the executable cannot be found, the build fails.

**PowerShell syntax** like `$env:PATH`, `;`, `|`, and quoting differs from CMD and Bash. Never put `bash -c '...'` into a Windows image assuming Bash is installed.

### 13.5. Windows paths in JSON exec form

Inside Dockerfile JSON arrays, Windows backslashes must be JSON-escaped:

```dockerfile
# Example for Windows image with corresponding executable:
ENTRYPOINT ["C:\\Program Files\\Example\\service.exe", "--config", "C:\\app\\config.json"]
```

Command and argument paths must exist **inside the Windows container**, not on a Linux host or a remote control machine's C: drive.

Do not confuse `C:\app` on the Windows host with `C:\app` inside the container; filesystem isolation keeps them separate unless a volume is mounted.

### 13.6. Windows signals are not POSIX signals

Windows containers do not share Linux containers' `SIGTERM`/`SIGKILL`, shell `trap`, and POSIX signal-handling model. CMD/PowerShell and Windows services have distinct process/shutdown controls.

Never drop a Bash `trap 'exit 143' TERM` script into a Windows container expecting POSIX shutdown behavior. Check the runtime/OS, app host, and supported APIs.

## 14. Shell-less images: `sh -c` fails if the executable is absent

Minimal or **distroless** images package only the application and required runtime libraries, omitting `/bin/sh`, `bash`, and utilities like `ls`/`cat`/`ps`.

### 14.1. Common failure

```bash
docker exec production-container sh
```

can fail **not because the container is broken**, but because `sh` does not exist. Likewise, an image built `FROM scratch` has no `/bin/sh` to run Dockerfile shell-form commands.

### 14.2. Exec form is the natural fit for minimal images

Structural example:

```dockerfile
FROM scratch
COPY my-static-app /my-static-app
ENTRYPOINT ["/my-static-app"]
```

Illustrative: `my-static-app` must be a binary **matching the architecture/OS**, statically linked or accompanied by required libraries, executable, and independent of missing interpreters.

It cannot run if `my-static-app` is a shell script with `#!/bin/sh` when `/bin/sh` is absent.

### 14.3. "No shell" is an intentional design choice, not a defect

Removing unnecessary binaries shrinks image size and attack surface. The tradeoff is that habitual `docker exec -it ... sh` debugging no longer works.

Instead, you can:

- Inspect main process **stdout/stderr** via proper logging.
- Query application-supported diagnostics/health endpoints.
- Check container/pod metadata from runtime/orchestrator.
- Use separate debug tooling or policy-approved ephemeral debug containers where authorized.
- Reproduce issues in a separate debug image instead of modifying a running production image.

**Never install shells or network tools into production images just to rescue one `docker exec`** when less invasive diagnostics exist.

### 14.4. Direct executables still need matching interpreters and loaders

An existing file reporting `not found` can result from:

- A shebang pointing to `/usr/bin/env bash` when `env`/`bash` is missing.
- A missing dynamic linker/libc required by the binary.
- ELF/PE mismatch for OS or CPU architecture.
- CRLF line endings on the shebang line appending a carriage return to the interpreter path.
- Missing execute permissions.

Never verify `ls file` alone and assume the runtime can exec it.

## 15. Remote container hosts: where do commands execute?

Docker CLI can talk to a **daemon on another machine** via Docker contexts/transports. Kubernetes `kubectl` likewise controls **remote clusters**. In those cases:

- The shell where you type `docker` may be on your laptop.
- The Docker client talks to a daemon on another server.
- Container processes run inside the container host's OS/namespace.
- A shell started via `sh -c` runs **inside the container**, if present.
- Pipes placed outside the `docker` command run **on your laptop**.

### 15.1. Three-location example

```mermaid
flowchart LR
    A["Laptop: Bash/PowerShell"] -->|"docker CLI/API"| B["Docker daemon on server"]
    B -->|"container runtime"| C["Container: /usr/local/bin/app"]
    C -->|"stdout/stderr"| B
    B -->|"API stream"| A
    A -->|"host pipe"| D["Output processing tool on laptop"]
```

When a user types:

```bash
docker exec my-container cat /data/report.txt | grep ERROR
```

in laptop Bash, `grep` runs on the **laptop**, while `cat` inside the container runs on the server. `/data/report.txt` is a **container path**, not a laptop file.

### 15.2. Docker contexts can change where identical commands go

Docker CLI supports switching contexts:

```bash
docker context show
```

Checking the active context helps prevent running operations on an unintended daemon. **Never run `docker run`, `docker rm`, or `docker exec` on an unverified context**, especially if it points to production.

Mount paths, volumes, secrets, and permissions on a remote daemon apply to the **target host/container**, not local client paths. Certain Docker CLI commands upload build contexts/files, yet **never assume every path is auto-uploaded**.

### 15.3. Docker socket/API access is high privilege

Control over the Docker daemon generally grants substantial power over the host and containers. Even an `exec` call can run programs inside containers with their granted permissions, read secrets, or alter data.

Never expose `docker exec ... sh -c "$untrusted_input"` to unauthenticated user requests. Enforce proper authentication, action allowlists, isolation, and auditing.

### 15.4. Losing client connection differs from container process exit

If the SSH/API link between laptop and daemon drops, **do not assume the container process died**. Depending on session/TTY/attach/exec type and runtime policy, it may keep running or be affected.

For tasks needing reliable outcomes:

- Assign a job/operation ID inside the orchestrator.
- Observe status independently after reconnecting.
- Distinguish network errors from executable exit codes.
- Never blindly retry operations with side effects after a client disconnect.

### 15.5. Remote logs and exit codes are two separate signals

A container may write stdout to a log driver while exiting nonzero. Conversely, a `docker exec` process might exit 0 while the main container process is unhealthy.

Check **which process, which container, which invocation, which stream, and the exit status of the exact target**. Never treat text logs as a full substitute for exit status or health checks.

## 16. Security: shell strings are code, direct argv is structured data

A shell command string is **code executed by an interpreter**. An argument string is **data passed to an executable**. Concatenating untrusted input into a `-c` script promotes data into a **position that creates syntax**.

### 16.1. Shell injection via path example

Pattern to avoid:

```python
# DO NOT RUN: user_path may contain shell control characters.
# command = "cat " + user_path
# subprocess.run(["docker", "exec", "demo", "sh", "-c", command])
```

Input containing `;`, `&&`, `$()`, or quotes alters the shell command beyond intent. Safely, when only one executable is needed:

```python
import subprocess

# Programmatic example; requires a trusted running container.
subprocess.run(
    ["docker", "exec", "demo", "cat", "--", user_path],
    shell=False,
    check=True,
)
```

`cat` inside the container gets a **separate path argument**, rather than a path spliced into shell code. `--` follows option-parsing conventions where supported; check each program, as not all CLIs recognize `--`.

**Remaining boundaries:** the Docker client must be trusted, the container must be the right target, file read permissions still matter, and users must not pick arbitrary executables when exposed as a service API.

### 16.2. `sh -c` is valid when code is static and data passes separately

When conditionals/pipelines are required, use a **predefined** script and pass data via positional parameters:

```bash
docker exec demo sh -c '
    if [ -f "$1" ]; then
        printf "exists: %s\n" "$1"
    else
        printf "missing: %s\n" "$1" >&2
        exit 2
    fi
' sh "$container_path"
```

Assumes host Bash and `container_path` as an **in-container** path. Shell code sees no untrusted syntax; data sits in `"$1"`. File read permissions and path validation must still be enforced.

### 16.3. Never use `eval` to "solve all escaping"

In shells, `eval` instructs the shell to **parse content as code an extra time**. If strings contain user input, previously quoted characters can be re-evaluated.

Never replace `exec "$@"` with:

```sh
# NEVER USE with untrusted data:
# eval "$*"
```

For multi-step flows, write a **reviewed static script** accepting explicit arguments and environment, never rebuilding shell code from strings.

### 16.4. Exec form does not automatically neutralize option injection

Suppose an app lets a user supply a filename and runs:

```text
["my-tool", "--input", "-delete-all"]
```

There is no shell injection, yet the executable may **interpret a string starting with `-` as an option** depending on its parser. Know how the tool separates options and data, use `--` or `--input=<value>` when supported, and validate input domains.

### 16.5. Secrets on command lines or environment

Writing:

```bash
docker run --rm -e API_TOKEN=secret-value my-image
```

in real runs can expose the credential via **shell history, process listings, Docker/container metadata, logs, or admin access** depending on environment. There is no guarantee `-e` is safe merely because the token is absent from `CMD`.

In production, use secret managers, secret mounts, credential helpers, or policy-supported runtime/orchestrator mechanisms. Never bake secrets into Dockerfile `ENV`/`ARG` or `RUN` without appropriate protections.

### 16.6. Host mount paths vs. container paths

A container command reading `/data/input.txt` cannot automatically read `/home/user/data/input.txt` on your laptop. Paths must reside in the container filesystem or be properly mounted at runtime; host mounts must be authorized and scoped.

Never mount the entire host filesystem just to fix a `file not found` error. Every mount defines a **data-access boundary**.

### 16.7. Docker daemon and cluster credentials

Letting untrusted users specify arbitrary containers, commands, or shell strings against an API with Docker/Kubernetes access creates a severe **code execution surface**. You need:

- Authentication/authorization scoped by action, namespace, and resource.
- Allowlisted executables or operations.
- Restricted process/container privileges and resources.
- Secret-free auditing.
- Timeouts, output quotas, and cleanup for exec'd processes.
- Separation of production infrastructure from test environments.

Never assume putting commands in exec form makes an arbitrary-command endpoint safe.

## 17. Execution results: stdin/stdout/stderr, exit codes, and signals

A command running via a shell can spawn **multiple processes** with a combined exit code distinct from direct invocation. Automation callers must understand which process they are observing.

### 17.1. Shell operators alter exit status semantics

Example:

```sh
false; true
```

In standard POSIX shells, final status reflects **`true`**, masking the earlier `false` failure.

With:

```sh
false && true
```

the second command does not run; status reflects `false`'s failure. This is **shell semantics**, not Docker-specific. When using Dockerfile shell form or `sh -c`, callers observe the **shell invocation's** status under those rules.

### 17.2. Pipelines can mask producer errors

```sh
producer | consumer
```

In many POSIX shells, default pipeline exit status reflects the **last command**; if consumer exits 0 while producer fails, callers see 0. Some shells (like Bash) offer `pipefail`, yet **POSIX `sh` does not guarantee `pipefail`**.

Exec form avoids **implicit shell pipelines**; when pipelines are required, use a shell with an explicit error contract or spawn two processes connected via API pipes checking each exit code.

### 17.3. `docker exec` status differs from PID 1 status

`docker exec demo ls /app` returning 0 only shows **that exec'd `ls` process** exited cleanly. It never proves PID 1 is healthy.

Conversely, `docker exec demo sh` failing with missing shell does not mean the main app is broken. Inspect health/readiness/status/logs of the **actual target object**.

### 17.4. Docker client exit status can represent infrastructure errors

Docker commands can fail due to **unreachable Docker daemon, missing image, denied permissions, or stopped container** before the target binary ever starts.

Never attribute every nonzero exit code from Docker CLI to **the container application's exit code**. Classify at least:

```text
client_or_runtime_error
container_process_started_and_exited_nonzero
container_process_exited_zero
client_disconnected_or_timed_out
```

With some APIs, process status and transport errors are returned separately; with Docker CLI alone, follow its exit-code contract and read diagnostics rather than guessing from raw numbers.

### 17.5. TTYs can blur stdout and stderr

A command may write JSON to stdout and warnings to stderr. Over normal pipes, orchestrators capture both streams independently. With a pseudo-TTY, output merges into a **terminal-like stream** with colors/prompts/newlines.

In CI, log parsers, and JSON consumers, **avoid `-t` unless interaction is needed**, handling output and exit codes per contract. Never infer from text appearing together in one terminal that the process had only one file descriptor.

### 17.6. Stop signals differ from canceling an `exec` session

`docker stop` targets the **main container process** and container lifecycle. `docker exec` spawns an auxiliary process; interrupting the attached exec terminal may affect only that exec session depending on runtime/TTY mechanics.

Never conflate "stopping the container", "canceling an exec command", "closing the network connection", and "killing the main process". For tasks with side effects, verify state after disconnects.

## 18. Choosing the right form: decision matrix by goal

| Need | Form to consider | Why |
| --- | --- | --- |
| Run main server with clean signal delivery | Exec-form `ENTRYPOINT` | Avoids unnecessary shell wrapper |
| Run a CLI with whitespace in arguments | Exec form / argument list | Clear argument boundaries |
| Build running multiple chained commands with `&&` | Shell-form `RUN` or explicit shell | Needs shell operators |
| Build running a single binary | Exec-form `RUN` | No shell parsing needed |
| Prep work then run main app | Entrypoint script + `exec "$@"` | Setup first, replace shell with main process |
| Expand `$VAR` via shell | Properly quoted `sh -c` | Explicit shell handling |
| App reads env natively | Direct exec form | No shell overhead |
| Pipeline inside container | Explicit `sh -c` | Needs pipeline syntax |
| Pipeline on host | Pipe outside `docker exec/run` | Consumer runs on host |
| Compose command + operators | `command: ["/bin/sh","-c", "..."]` | Compose does not guarantee shell parsing |
| Kubernetes + operators | `command: ["/bin/sh","-c"]`, `args: ["..."]` | API declares shell explicitly |
| Distroless container without shell | Invoke binary directly | `/bin/sh` may not exist |
| Windows container PowerShell syntax | Select PowerShell explicitly or `SHELL` | Avoid POSIX syntax in CMD |
| Production debugging | Logs/health/diagnostics; exec only when authorized | Avoid altering entrypoint or leaking secrets |
| User-supplied data | Argument list + validation | Reduces shell injection; still check options/paths |

**Key decision question:** *Do I need a shell to interpret syntax, or simply launch an executable with arguments?* If only the latter, **do not add a shell "just in case"**.

## 19. Troubleshooting when a container command "does not run"

Do not immediately edit the Dockerfile or switch to `/bin/sh -c` on every nonzero exit. First distinguish **stage**, **target**, **argument passing**, and **error source**.

### 19.1. Symptoms and verification steps

| Symptom | Potential cause | How to analyze |
| --- | --- | --- |
| `exec: "sh": executable file not found` | Image lacks shell or missing in PATH | Inspect image and binary path; never install shell in prod casually |
| `exec: "echo hello": not found` | Multi-word string passed as executable name | Separate executable and arguments, or invoke shell explicitly |
| `&&` printed verbatim | Exec form performs no shell parsing | Use explicit shell only if operators are truly needed |
| `$HOME` printed verbatim | Exec form passed literal argument | Have app read env or use explicit shell expansion |
| `$HOME` prints laptop path | Host shell expanded too early | Check host quoting or Compose interpolation |
| Container reads wrong config path | Container cwd/volume/path differs from host | Check `WORKDIR`, mounts, and permissions |
| `/bin/sh` runs yet `[[ ... ]]` fails | Script uses Bash syntax under sh | Write POSIX sh or install/invoke Bash explicitly |
| `/bin/bash: not found` | Image has only `/bin/sh` | Verify binary; never assume Bash exists |
| `RUN` succeeds, container does not run app | `RUN` is build-time only | Check `CMD`/`ENTRYPOINT`/runtime overrides |
| `CMD` seems "ignored" | Runtime/Compose/Kubernetes override | Inspect image config and deployment manifest |
| `docker run image --flag` gives unknown command | Image has no ENTRYPOINT or CMD replaced | Verify `ENTRYPOINT`/`CMD` pairing |
| Stop signal misses server | Shell PID 1 missing `exec`/forwarding | Exec-form ENTRYPOINT, `exec` wrapper, or init |
| Container killed after stop timeout | Process fails to exit within grace period | Check signal handler, timeouts, child cleanup |
| Shell pipeline returns 0 despite producer fail | Status comes from last command | Enforce error contract or check each stage |
| `docker exec` says container not running | Container exited | Check lifecycle/status before exec |
| Pod `command` list has `\|` yet no pipeline runs | K8s invokes binary directly | Use explicit `sh -c` when needed |
| Compose scalar `command` ignores `&&` | Compose does not apply Dockerfile SHELL | Use array with explicit shell |
| Compose gets wrong `$VAR` | Interpolation ran on Compose side | Use Compose `$$` escaping when container shell expansion is intended |
| Script reports `bad interpreter` | Bad shebang, CRLF, missing interpreter | Check encoding/line endings/path and permissions |
| `exec format error` | Wrong CPU arch/OS/binary format | Check image platform vs. binary |
| Windows command prints `$VAR` literally | Running CMD instead of POSIX shell | Verify actual `SHELL`/interpreter |
| Stdout shows escape codes or weird CRLF | TTY/console mode altering output | Omit `-t` for machine-readable data |
| Docker CLI times out yet app keeps writing | Network/session drop does not stop child | Query job/status independently; idempotency on retry |

### 19.2. Ordered investigation workflow

1. **Identify the target environment:** which container/image/Pod, which host runtime, which context/namespace?
2. **Identify the stage:** build `RUN`, startup `ENTRYPOINT`/`CMD`, or `exec` call?
3. **Check the exact binary:** does it exist, match architecture, have execute rights, and valid interpreter/loader?
4. **Determine shell involvement:** shell form, explicit `sh -c`, or direct argv?
5. **Inspect argument boundaries:** exact executable and each separate argument, not just a printed string.
6. **Check expansion source:** host shell, Compose, Kubernetes, or container shell?
7. **Verify cwd/env/user/mounts:** are configs and permissions valid in container context?
8. **Separate stderr/exit/transport errors:** which command failed and where?
9. **Test minimally and safely:** run an effect-free binary in a test environment.
10. **Fix one layer at a time**, re-verify, and record findings.

Never jump straight to `--privileged`, root user, full host mounts, or disabling security just because a file was not found.

### 19.3. Selectively inspecting image configuration

If the image exists locally and you have metadata access:

```bash
docker image inspect --format '{{json .Config.Entrypoint}}' my-image
docker image inspect --format '{{json .Config.Cmd}}' my-image
```

This illustrates Docker CLI Go templates for a built/pulled `my-image`. It shows the **image's entrypoint/CMD settings**, without proving runtime did not override them.

Never dump entire `docker image inspect` or `docker inspect` output publicly; metadata can expose environment, mount paths, and sensitive details.

### 19.4. Seeing container config does not show every wrapper

Runtime stores the container's entrypoint/CMD config, yet an entrypoint script may `exec` into another binary. Configured command and **actual running PID 1** can differ.

When diagnosing signals, observe PID 1/process tree via methods allowed by image/host. An image lacking `ps` does not authorize installing arbitrary tools; use admin-approved runtime/host tools.

### 19.5. "Permission denied" has multiple root causes

The same error can mean:

- Missing execute bit on the binary/script.
- Container user lacks read rights on files/scripts/working directory.
- Volume mount enforces security labels or policies.
- Runtime security profile/capabilities block the operation.
- Invoked interpreter lacks permissions or does not exist.

Never run a production container as root for a "quick test"; verify the root cause and minimal needed permission first.

### 19.6. Gathering evidence without leaking secrets

A helpful report might record:

```yaml
# Simulated template, not real system output
container_platform: linux
launcher: docker-cli
context_checked: true
image_entrypoint: ["/usr/local/bin/app"]
image_cmd: ["--port", "8080"]
runtime_override: false
invocation_mode: exec-form
shell_inside_container: not-required
observed_error: "argument rejected"
secrets_redacted: true
```

Record only **verified** facts. If you could not verify whether a shell ran or how arguments crossed layers, mark `unknown` instead of presenting a guess as fact.

## 20. Safe hands-on lab on demo images

These examples are **not commands to run blindly on real servers**. If Docker CLI/daemon is installed, authorized, and uses trusted images, you can try them in a dev environment. Some commands pull images if uncached; never run them against a production Docker context. For Compose/Kubernetes, focus on **reading and analyzing YAML** without deploying to clusters.

### 20.1. Experiment A — Direct Docker vs. with a shell

```bash
docker run --rm alpine:3 echo hello
docker run --rm alpine:3 sh -c 'echo hello'
```

Both print `hello`, yet execution differs:

- Line 1 runs `echo` directly with one argument.
- Line 2 starts `sh`, passing `echo hello` to the shell to parse.

Never assume two forms are equivalent just because simple output matches. Adding `&&`, `$VAR`, pipelines, or special paths exposes the difference immediately.

### 20.2. Experiment B — Shell operators are literal text in direct argv

```bash
docker run --rm alpine:3 echo hello '&&' echo again
```

With an image containing `echo`, expected output is `hello && echo again`; no second `echo again` executes via a container shell.

Compare with:

```bash
docker run --rm alpine:3 sh -c 'echo hello && echo again'
```

Here the shell handles `&&`, printing two lines: `hello` and `again`.

### 20.3. Experiment C — Literal environment text vs. expansion

```bash
docker run --rm -e DEMO_VALUE=inside alpine:3 echo '$DEMO_VALUE'
docker run --rm -e DEMO_VALUE=inside alpine:3 sh -c 'echo "$DEMO_VALUE"'
```

In host Bash, both single-quoted strings pass unexpanded past the host. However:

- Line 1 passes literal `$DEMO_VALUE` to `echo`.
- Line 2 passes `$DEMO_VALUE` into the container shell, where `DEMO_VALUE=inside` expands.

Expected outputs differ despite identical runtime env.

### 20.4. Experiment D — Where does the pipeline run?

```bash
docker run --rm alpine:3 printf 'abc\n' | wc -c
docker run --rm alpine:3 sh -c 'printf "abc\n" | wc -c'
```

In host Bash, line 1 runs `wc` outside the container; line 2 runs `wc` inside the container. Both yield the same byte count yet differ in execution location and dependencies.

If the host lacks `wc`, line 1 fails even though the container has `wc`. If the image lacks `wc`, line 2 fails even though the host has `wc`.

### 20.5. Experiment E — Using a Dockerfile to understand `ENTRYPOINT` + `CMD`

Consider a minimal Dockerfile:

```dockerfile
FROM alpine:3
ENTRYPOINT ["/bin/echo"]
CMD ["default", "parameters"]
```

If you build a demo image named `demo-entrypoint` in an exercise folder and run:

```bash
docker run --rm demo-entrypoint
docker run --rm demo-entrypoint custom parameters
```

Expected output:

```text
default parameters
custom parameters
```

This is a theoretical example; no actual Dockerfile/build is needed to answer. The second invocation **replaces `CMD` arguments**, keeping `/bin/echo` from exec-form `ENTRYPOINT`.

### 20.6. Experiment F — Shell form lacks the same argument contract

Compare against:

```dockerfile
FROM alpine:3
ENTRYPOINT echo "fixed output"
CMD ["default", "parameters"]
```

Do not expect arguments from `docker run image custom parameters` to append to `echo` like exec-form `ENTRYPOINT` in section 20.5. Shell-form `ENTRYPOINT` runs the **fixed string** under the shell, and `CMD`/runtime argument handling does not match an exec-form argv array.

This is another reason never to use shell-form `ENTRYPOINT` for CLI images expecting predictable subcommands and flags.

### 20.7. Experiment G — Compose interpolation on paper

Given Compose file:

```yaml
services:
  demo:
    image: alpine:3
    environment:
      DEMO_VALUE: "container"
    command:
      - /bin/sh
      - -c
      - 'printf "%s\n" "$$DEMO_VALUE"'
```

Trace the steps:

1. Compose reads YAML and resolves `$$` per Compose rules.
2. Container process receives a script string containing `$DEMO_VALUE`.
3. Container shell expands `$DEMO_VALUE` from its process environment.
4. `printf` prints `container`.

Replacing `$$DEMO_VALUE` with `$DEMO_VALUE` in YAML causes Compose to interpolate from the **Compose-side environment** before container launch. This experiment is especially instructive when host and container share a **variable name with different values**.

### 20.8. Experiment H — Kubernetes direct vs. shell wrapper

These two `command`/`args` blocks behave differently:

```yaml
# A: direct argv
command: ["/bin/echo"]
args: ["hello", "&&", "echo", "again"]
```

```yaml
# B: explicit shell
command: ["/bin/sh", "-c"]
args: ["echo hello && echo again"]
```

In A, `&&` is a literal argument to `echo`. In B, `&&` is interpreted by `sh` to run the second command if the first succeeds.

Never stuff `"echo hello && echo again"` as the first element of `command` expecting Kubernetes to split executable and options automatically.

### 20.9. Experiment I — `sh -c` and positional parameters

In an image with a shell, analyze:

```bash
docker run --rm alpine:3 sh -c 'printf "zero=%s first=%s\n" "$0" "$1"' label 'two words'
```

Expected output:

```text
zero=label first=two words
```

`sh -c` assigns the first argument **after the script string** to `$0`; the next becomes `$1`. Placing an intentional `label` keeps the first real data argument from accidentally becoming `$0`.

If run from PowerShell, verify native argument quoting on your actual version; this snippet is written for a Bash host.

### 20.10. Experiment J — Inspecting pipeline output/exit status

Consider:

```dockerfile
FROM alpine:3
CMD ["/bin/sh", "-c", "false | true"]
```

A standard POSIX shell returns status 0 because the last pipeline command `true` succeeds, despite `false` failing. This demonstrates **shell pipeline exit-code contracts**, not Docker hiding errors.

Never build health checks like this: use it solely for analysis. Real jobs need producer error handling and output protection, via Bash `pipefail` if Bash is available or explicit per-process API checks.

### 20.11. Form hypotheses before experimenting

For each example, note:

- Which shell parses the string, if any?
- What are the final executable and each argument?
- Where are variables substituted: host, Compose/Kubernetes, or container shell?
- Which process can be PID 1, and which is auxiliary?
- Are stdout/stderr consumed on the host or inside the container?
- Does the exit status reflect a binary or a shell pipeline?
- On interrupt, which process must stop and what resources remain?

If you cannot answer those yet merely see "right-looking" text in a terminal, you may still be operating on the **wrong layer or wrong container**.

## 21. Self-check exercises with answers

### Exercise A — How do shell form and exec form differ?

**Question:** Are `CMD echo "$HOME"` and `CMD ["echo","$HOME"]` equivalent?

**Answer:** no. In a Linux Dockerfile with a compatible shell, the first runs through a shell and expands `$HOME` in the container's environment. The second passes literal `$HOME` to `echo`, unless the binary itself interprets it.

### Exercise B — Does an array containing `&&` run two commands?

```dockerfile
RUN ["echo", "first", "&&", "echo", "second"]
```

**Answer:** no. Exec form does not interpret `&&`; `echo` prints those tokens verbatim. To chain commands conditionally, use shell form or exec form invoking a shell `["/bin/sh","-c","echo first && echo second"]`.

### Exercise C — Do `RUN` and `CMD` run at the same time?

**Answer:** no. `RUN` runs at **build time**. `CMD` defines the **default command/arguments at container startup**, which can be overridden. Never use `RUN` to launch a daemon expected to keep running at runtime.

### Exercise D — Exec-form `ENTRYPOINT` and `docker run` arguments

Image has:

```dockerfile
ENTRYPOINT ["/bin/echo"]
CMD ["old"]
```

Running `docker run image new`, what does `echo` receive?

**Answer:** normally it receives argument `new`, replacing `CMD`'s `old`. `ENTRYPOINT` stays `/bin/echo`. There is no separate "run `CMD` after `ENTRYPOINT` finishes" step.

### Exercise E — Shell-form `ENTRYPOINT` and signals

An image sets `ENTRYPOINT my-service`, and the service needs stop signals. Can you assume `my-service` is always PID 1?

**Answer:** no. Shell form normally spawns a shell process; never rely on implicit shell `exec` optimization. Use exec-form `ENTRYPOINT` or an `exec "$@"` script wrapper, and ensure the app handles signals/shutdown properly.

### Exercise F — What does `exec "$@"` do?

**Answer:** `"$@"` preserves each positional argument separately when forwarding commands; `exec` replaces the shell process with that executable rather than keeping a shell wrapper waiting on a child. This lets the main process receive signals directly. Never use `eval "$*"` to "unpack" arguments.

### Exercise G — `PATH` and executables inside containers

`docker exec demo bash` reports `bash` not found. Does that prove the container is broken?

**Answer:** no. The image may contain only `/bin/sh` or no shell at all. Inspect executables inside the **image/container** rather than assuming binaries on the host exist inside the container.

### Exercise H — Where is the pipe?

```bash
docker exec demo cat /app/data.txt | grep invalid
```

**Answer:** in host Bash, `grep` runs on the **host**, reading stdout from `docker exec`. To run both commands inside the container, use an explicit shell, e.g., `docker exec demo sh -c 'cat /app/data.txt | grep invalid'` when shell and grep exist.

### Exercise I — A single string `echo hello` after `docker exec`

**Answer:** `docker exec demo "echo hello"` passes one executable token containing a space instead of splitting `echo` + `hello`. Use `docker exec demo echo hello` for direct invocation.

### Exercise J — Why is `docker exec -it` poor for JSON parsers?

**Answer:** `-t` attaches a pseudo-TTY, altering newlines, buffering, colors, and stream presentation. For clean JSON stdout and separate stderr, use non-TTY process I/O and inspect exit codes.

### Exercise K — Host variable expanded accidentally

In host Bash you run:

```bash
docker exec demo sh -c "echo $HOME"
```

Output prints `/home/developer` while the container's HOME is `/root`. Why?

**Answer:** **Host** Bash substituted `$HOME` before Docker received the command. To let the container shell expand it, quote so the host keeps the text literal, such as `docker exec demo sh -c 'echo "$HOME"'` in host Bash.

### Exercise L — Does a Compose `command` string automatically execute `&&`?

```yaml
command: echo A && echo B
```

**Answer:** do not assume so. Scalar Compose `command` does not automatically behave like Dockerfile shell-form `CMD` using the image `SHELL`. When shell operators are needed, write `command: ["/bin/sh", "-c", "echo A && echo B"]` explicitly if the image has a shell.

### Exercise M — What is `$$VAR` in Compose for?

A Compose service defines `command: ["/bin/sh","-c",'echo "$$APP_MODE"']`.

**Answer:** in Compose versions supporting it, `$$` prevents Compose from interpolating the variable on the Compose side so literal `$` passes to the container shell. The container shell then reads `APP_MODE` from its received environment.

Never transfer `$$` to Kubernetes or Dockerfiles expecting it to be a universal rule.

### Exercise N — Kubernetes `command` and `args`

A Pod defines:

```yaml
command: ["/bin/echo"]
args: ["first", "&&", "second"]
```

**Answer:** no shell is declared. `&&` is a literal argument. For shell syntax, set `command: ["/bin/sh","-c"]` and put a script string in `args`.

### Exercise O — Is Kubernetes `$(VAR)` the same as shell `$VAR`?

**Answer:** no. Kubernetes supports `$(VAR)` variable-reference substitution in `command`/`args` using the container environment. It differs from shell `$VAR` expansion and runs during process preparation, even when launching executables directly.

### Exercise P — Which shell does Windows Dockerfile `RUN echo` use?

**Answer:** depends on the **image platform** and `SHELL` instruction. On Windows containers, Dockerfile shell form defaults to CMD unless switched to PowerShell or another shell; on Linux it defaults to `/bin/sh -c`. Never apply Bash quoting or variable syntax to CMD.

### Exercise Q — Image without `/bin/sh`

An app runs fine in a distroless image, yet `docker exec demo sh -c 'echo ok'` fails.

**Answer:** no shell is packaged in the image, which is not necessarily an app bug. Use real executables, logs, health endpoints, or orchestrator-supported debugging. Never modify production images to install shells without reviewing security and lifecycle impact.

### Exercise R — Remote Docker context and host pipe

You connect to a remote server's Docker daemon via context and run:

```bash
docker exec demo cat /data/log | wc -l
```

**Answer:** the shell **on the machine running the Docker client** parses `| wc -l`. `cat` runs inside the remote daemon's container; `wc` runs on the calling machine, not the daemon or container—unless you typed the command inside an SSH shell already on that server.

### Exercise S — Docker CLI reports a connection error; did the container app exit nonzero?

**Answer:** no. That can be a **client/transport/runtime error** before the app even ran. Separate infrastructure failures from container process exit codes, and never retry operations with side effects blindly without verifying remote state.

### Exercise T — Choosing startup form for a production server

You have a server that reads `PORT` from environment, handles stop signals, and needs no shell operators. Should you choose:

```dockerfile
# A
ENTRYPOINT /usr/local/bin/server

# B
ENTRYPOINT ["/usr/local/bin/server"]
```

**Answer:** normally prefer **B (exec form)** to avoid an unnecessary shell wrapper. Since the server reads environment natively, `sh -c` is unneeded to expand `$PORT`. Ensure the server still implements signal handling, child reaping/lifecycle, timeouts, and clean logging; exec form does not supply cleanup automatically.

### 21.1. Real-world reflection questions

For a container you manage, answer:

1. Which binary is the main process? Was it launched through a shell?
2. Are image `ENTRYPOINT` and `CMD` overridden by Compose/Kubernetes/runtime?
3. Which variables expand on the host, Compose/Kubernetes, and container shell?
4. When running `docker exec`, is the new process PID 1?
5. When stopping the container, which process receives the signal and who handles cleanup?
6. If the Docker client drops connection, how do you verify whether the remote command finished?

If your answers rely only on seeing expected text in a terminal without understanding processes/argv, workflows can still break in CI, on Windows, or on shell-less images.

## 22. Operational checklist: shell form vs. exec form

### 22.1. Before choosing a command form

- **Stage:** is this build `RUN`, runtime `CMD`/`ENTRYPOINT`, or `exec` into a running container?
- **Goal:** simply running one binary, or needing `&&`, `|`, `>`, expansion, globs, and shell built-ins?
- **Image:** is the base Linux or Windows, and which shells exist inside?
- **Default shell:** does Dockerfile `SHELL` change the default, and is the instruction shell form?
- **argv:** can executable and arguments be written as an explicit array?
- **Paths:** do files/executables exist inside the **container filesystem**, not just on the host?
- **Working directory:** do relative paths and configs resolve against the right cwd?
- **Architecture:** do executable/interpreter/loader match OS and CPU architecture?
- **Lifecycle purpose:** is the command a long-running server, a batch job, or a short diagnostic?

### 22.2. When authoring Dockerfiles

- **`RUN`:** clearly separated build-time steps from container-start commands?
- **`CMD`:** accounted for users overriding default commands/args?
- **`ENTRYPOINT`:** understood exec form + `CMD` forming executable and default args?
- **Shell `ENTRYPOINT`:** avoided unnecessary shell wrappers or used `exec` for signal forwarding?
- **JSON:** accurate double quotes and backslash escaping, especially for Windows paths?
- **Variables:** avoided mistakenly expecting `$ENV_VAR` shell expansion inside exec form?
- **PID 1:** main process/supervisor handles signals, child reaping, and graceful shutdown?
- **Build secrets:** kept credentials out of `ARG`/`ENV`/`RUN` and image layers/logs?
- **`SHELL`:** remembered it never converts exec-form commands?

### 22.3. When running via Docker CLI or remote hosts

- **Host shell:** accounted for quotes/pipes/variables processed on the host before Docker sees them?
- **Context:** verified Docker context targets the intended daemon/cluster?
- **`docker run`:** Docker options placed before the image name, container command/args after?
- **`docker exec`:** container running, binary present, user/workdir appropriate?
- **No TTY:** avoided `-t` for JSON/logs needing clean stdout/stderr separation?
- **Env:** distinguished host terminal variables from the exec'd process's environment?
- **Mounts:** host paths and container paths verified accurately?
- **Transport:** avoided confusing client/disconnect errors with app exit codes?
- **Policy:** production actions authorized and audited?

### 22.4. When deploying with Compose/Kubernetes

- **Compose `command`:** used explicit shell when operators are needed rather than assuming scalar strings invoke `SHELL`?
- **Compose interpolation:** distinguished Compose `$VAR` from `$$VAR` preserved for container shells?
- **Compose env:** verified `env_file`/`environment` actually inject variables per config?
- **Image defaults:** verified whether command/entrypoint overrides alter `CMD`/`ENTRYPOINT` as intended?
- **Kubernetes:** treated `command`/`args` as executable and arguments, not auto-parsed scripts?
- **K8s variables:** distinguished Kubernetes `$(VAR)` substitution from shell `$VAR`?
- **Container selection:** targeted the right container in multi-container Pods via `kubectl exec`?
- **Graceful stop:** verified app honors lifecycle, grace periods, and cleanup?

### 22.5. Security and testability

- **No shell injection:** passed user data as arguments/env rather than splicing into shell strings?
- **Option injection:** checked parsers and validation against paths starting with `-`?
- **Trusted executables:** verified image/path/version provenance and execute permissions?
- **Least privilege:** scoped container user, mounts, capabilities, and Docker API access?
- **No leaked secrets:** protected command lines, build logs, environments, and diagnostics?
- **Stdout/stderr:** kept machine-readable output clean, separated status/infra errors, and avoided TTY mixing?
- **Timeouts/retries:** distinguished disconnects from child completion and implemented idempotency?
- **Validation:** checked text logs, exit codes, and health of the exact target process independently?
- **Both forms tested:** tested direct argv, explicit shell, whitespace in variables, and shell-less images?

## 23. Summary: what matters is who interprets the command string

**Shell form** invokes a shell to interpret a command string, enabling `&&`, `|`, `>`, globbing, and shell variables using that shell's syntax. **Exec form** invokes an executable with separate arguments and no implicit shell; this is usually more predictable and fits server applications managing PID 1, signals, and argv.

Dockerfile `RUN` runs at build time; `CMD` and `ENTRYPOINT` define runtime startup commands and default arguments. In `docker run` or `docker exec`, text is first processed by the caller machine's shell before Docker sees it; an **in-container** shell exists only when config or arguments explicitly invoke one. Compose and Kubernetes have their own command/variable rules and **do not implicitly run a shell** just because a command looks like a string. Linux and Windows containers have different shells, quoting, and signal models; minimal images may contain no shell at all.

**Practice rule:** before every command, ask **where the shell is, which executable runs, what argv contains, which layer expands variables, and which process receives signals/exit status**. Use exec form when invoking programs directly; invoke a shell **explicitly and safely** only when shell syntax is needed; never mix untrusted data into `-c` scripts. Following these rules makes Docker, Compose, Kubernetes, and remote workflows **safer, easier to debug, easier to automate, and consistent**.
