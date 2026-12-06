# Shell Form, Exec Form, and Variable Expansion in Instructions

## 1. Why does Dockerfile syntax change how an application runs?

The two Dockerfiles below appear to ask to run the same program:

```dockerfile
# Example A: shell form
CMD echo "$APP_MODE"
```

```dockerfile
# Example B: exec form
CMD ["echo", "$APP_MODE"]
```

Yet they **do not necessarily print the same value**. On standard Linux environments, Example A runs through a shell, which can expand `$APP_MODE`. Example B passes the literal string `$APP_MODE` directly as an argument to `echo`, with no shell substituting the variable. This distinction also determines how a container receives stop signals, which process becomes PID 1, shutdown timing, and logging behavior.

This lesson belongs to the **Dockerfile** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Understanding shell form, exec form, and variable expansion rules helps you build images accurately with Dockerfiles/BuildKit, run them in Compose, manage runtime configuration, strengthen security, and troubleshoot bugs like "variables aren't expanding," "container won't stop," or "wrong command ran."

After this lesson, you will be able to:

- Distinguish **shell form** from **exec form** for `RUN`, `CMD`, and `ENTRYPOINT`.
- Explain the difference between commands running **at image build time** versus **at container startup**.
- Identify whether a variable is expanded by the **Dockerfile builder** or by a **shell** inside the executing process.
- Scope `ARG` and `ENV` properly, understanding `docker build --build-arg` and `docker run -e`.
- Write `ENTRYPOINT`/`CMD` so applications receive signals and arguments predictably.
- Verify behavior with `docker build`, `docker run`, `docker image inspect`, and resolve quoting/escaping errors.

> **Scope:** Examples focus on Linux containers with `/bin/sh -c` as the default shell when the base image provides one. Windows containers typically have a different default shell and path/variable semantics; verify platform rules before applying Linux examples verbatim.

## 2. Three processing layers: Dockerfile parser, build process, and container runtime

To know where a string like `$HOME` gets replaced, distinguish three layers:

1. **Dockerfile frontend/builder**: reads and parses instructions. For instructions supporting variable replacement, the builder substitutes `$NAME` or `${NAME}` using active `ARG`/`ENV` values at that point.
2. **Shell during the build process**: when a shell-form `RUN` executes, a shell runs inside the build environment and expands environment variables, wildcards, command chaining, redirections, or pipelines.
3. **Process at container runtime**: `CMD`/`ENTRYPOINT` supplies default commands or executables/arguments. If a shell is involved, it expands variables **at container start**; if using exec form without a shell, Docker passes literal strings.

```mermaid
flowchart TB
    D["Dockerfile"] --> P["Dockerfile frontend / builder"]
    P --> B["ARG and ENV in build scope"]
    P --> I["Image config + filesystem layers"]
    B --> R["RUN: executes during build"]
    R --> I
    I --> C["docker run / Compose: creates container"]
    C --> E{"CMD/ENTRYPOINT at runtime"}
    E -->|Shell form| S["Shell expands variables and executes command"]
    E -->|Exec form| X["Executes executable + argv directly"]
    S --> PROC["Application process"]
    X --> PROC
```

**Two questions to ask when reading any Dockerfile:** "Who is reading this expression?" and "Does it happen at build time or run time?" Not every `$VAR` uses the same expansion mechanism.

## 3. Shell form and exec form: general rules

### 3.1. Shell form is a command string

Example:

```dockerfile
RUN echo "building..."
CMD echo "starting..."
ENTRYPOINT echo "starting..."
```

On Linux with standard shell defaults, shell form runs via `/bin/sh -c`. Because a shell runs, syntax like `$VAR`, `&&`, `|`, `>`, `*`, and shell quoting follow that shell's rules.

**Never assume the shell is Bash.** On some images, `/bin/sh` is `dash` or BusyBox `ash`. Bash-only features such as `[[ ... ]]`, `source`, or `set -o pipefail` may fail in the default shell.

### 3.2. Exec form is a JSON array

Example:

```dockerfile
RUN ["echo", "building..."]
CMD ["echo", "starting..."]
ENTRYPOINT ["/app/server", "--port", "8080"]
```

Exec form must be valid JSON syntax, **using double quotes** and comma-separated elements. The first element is the executable or command resolved by the runtime/build environment; remaining elements are arguments.

Exec form **does not invoke a shell** by default. Therefore:

- No automatic shell expansion occurs for `$VAR` or `${VAR}` inside arguments.
- `&&`, `|`, and `>` do not act as command chaining, pipes, or redirections.
- JSON syntax processes escapes like `\"` or `\\` before the program receives the argument.
- In exec-form `ENTRYPOINT`, the application process generally receives stop signals directly rather than through a shell wrapper.

### 3.3. Same words, different behavior

| Intent | Shell form | Exec form | Key takeaway |
| --- | --- | --- | --- |
| Print variable | `RUN echo "$COLOR"` | `RUN ["echo", "$COLOR"]` | Shell expands; exec passes literal unless you invoke a shell |
| Chain commands | `RUN cmd1 && cmd2` | `RUN ["cmd1", "&&", "cmd2"]` | Exec treats `&&` as an argument, not command chaining |
| Redirect output | `RUN echo hi > /tmp/a` | `RUN ["echo", "hi", ">", "/tmp/a"]` | Exec will not create a file merely from `>` |
| Run long-lived program | `ENTRYPOINT /app/server` | `ENTRYPOINT ["/app/server"]` | Exec form is usually better so app receives stop signals |
| Interactive shell / complex logic | `CMD echo "$COLOR"` | `CMD ["sh", "-c", "echo \\"$COLOR\\""]` | Exec form can **explicitly** invoke a shell |

The last row's exec column intentionally invokes `sh`. That does not contradict "exec form has no automatic shell": **a shell runs solely because you placed it in the array**.

## 4. `RUN`: both shell and exec forms execute at build time

`RUN` executes **during the build** to produce filesystem/layer changes or build outputs. It is not the default command run later when containers launch from the image.

### 4.1. `RUN` shell form

```dockerfile
FROM alpine:3.21

ARG BUILD_LABEL=local
RUN echo "Built for $BUILD_LABEL" > /build-info.txt

CMD ["cat", "/build-info.txt"]
```

At build time, the shell expands `$BUILD_LABEL` and writes `/build-info.txt`. That file goes into the image filesystem; at container runtime, `CMD` simply reads the pre-built file.

If running:

```bash
docker build --build-arg BUILD_LABEL=ci -t shell-lab:1 .
docker run --rm shell-lab:1
```

output should contain `Built for ci`. Passing `BUILD_LABEL` via `docker run -e` later does not change `/build-info.txt` already baked during the build.

Shell form fits naturally when chaining multi-step setup:

```dockerfile
RUN mkdir -p /opt/app \
    && printf 'ready\n' > /opt/app/status.txt \
    && chmod 644 /opt/app/status.txt
```

All `&&`, `>` redirections, and escaping here are handled by the shell.

### 4.2. `RUN` exec form

```dockerfile
FROM alpine:3.21
ARG BUILD_LABEL=local
RUN ["echo", "$BUILD_LABEL"]
```

Here, `echo` receives the **literal argument** `$BUILD_LABEL`. There is no `/bin/sh -c` to substitute `local`.

If you truly need shell expansion while keeping exec form:

```dockerfile
FROM alpine:3.21
ARG BUILD_LABEL=local
RUN ["/bin/sh", "-c", "echo \"$BUILD_LABEL\" > /build-info.txt"]
```

This remains exec form at the Dockerfile level, yet element 0 invokes `/bin/sh`, so the shell parses the command string. `\"` in JSON preserves double quotes *inside the argument* passed to the shell.

### 4.3. Two common pitfalls with `RUN`

First, `RUN` happens at **build time**, not container start. For example, `RUN export APP_MODE=prod` sets a variable only for that single `RUN` shell. It **does not persist into subsequent `RUN` steps or container runtime**. Use `ENV` to save variables into image config.

Second, a successful build does not prove the startup command works. Docker builds cleanly even when `CMD`/`ENTRYPOINT` is misconfigured; test with `docker run` afterward.

## 5. `CMD`: default command at container runtime

`CMD` declares the container's default command/arguments. A Dockerfile can have multiple `CMD` instructions, yet **only the last `CMD` takes effect**. Unlike `RUN`, it does not run during build.

### 5.1. Shell-form CMD: variables expand at run time

```dockerfile
FROM alpine:3.21
ENV APP_MODE=dev
CMD echo "mode=$APP_MODE"
```

When the container starts, the shell runs `echo "mode=$APP_MODE"` using the active runtime environment.

```bash
docker build -t cmd-shell-lab:1 .
docker run --rm cmd-shell-lab:1
docker run --rm -e APP_MODE=prod cmd-shell-lab:1
```

Expected outputs are `mode=dev` and `mode=prod` respectively. `docker run -e` overrides the container's runtime environment, and the shell sees the updated value.

### 5.2. Exec-form CMD: arguments are literal

```dockerfile
FROM alpine:3.21
ENV APP_MODE=dev
CMD ["echo", "mode=$APP_MODE"]
```

Running the container prints **`mode=$APP_MODE`** rather than `mode=dev`: no shell expands `$APP_MODE` inside the argument.

To keep exec form while still expanding via a shell:

```dockerfile
FROM alpine:3.21
ENV APP_MODE=dev
CMD ["/bin/sh", "-c", "echo \"mode=$APP_MODE\""]
```

This runs a shell *at container startup*, expanding `APP_MODE` from the runtime environment. For real services using a shell wrapper, consider PID 1 and `exec` so stop signals forward properly.

### 5.3. Users can override `CMD`

Suppose an image has:

```dockerfile
FROM alpine:3.21
CMD ["echo", "default"]
```

Commands:

```bash
docker run --rm image-name
docker run --rm image-name echo override
```

normally print `default` first and `override` second. Anything after the image name in `docker run IMAGE COMMAND ARG...` **replaces default CMD**. When an image also sets `ENTRYPOINT`, see section 6 for how commands and arguments combine.

## 6. `ENTRYPOINT` and how it combines with `CMD`

`ENTRYPOINT` sets the container's primary executable. `CMD` normally supplies **default arguments** to that executable. The clearest pattern for long-running apps uses **exec form for both**.

### 6.1. Exec-form ENTRYPOINT + exec-form CMD

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--spring.profiles.active=prod"]
```

The final line provides default arguments; at container startup, the effective command corresponds to:

```text
java -jar /app/app.jar --spring.profiles.active=prod
```

Operators can swap arguments while keeping the executable:

```bash
docker run --rm image-name --spring.profiles.active=dev
```

Here `CMD` is replaced by the CLI arguments while exec-form `ENTRYPOINT` remains intact. This assumes `app.jar` exists in the **build context**; it illustrates syntax and will not build without that file.

### 6.2. Why does shell-form ENTRYPOINT cause confusion?

```dockerfile
ENTRYPOINT java -jar /app/app.jar
```

On Linux, shell form runs via `/bin/sh -c`. The shell can occupy PID 1 and fail to forward `SIGTERM`/`SIGINT` cleanly to the JVM; the container may fail to exit within its grace period and get force-killed.

Furthermore, with shell-form `ENTRYPOINT`, Docker does not append `CMD` or `docker run IMAGE ...` arguments intuitively as with exec form; trailing arguments may be ignored by the shell command. Avoid ambiguous configs and prefer exec form:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--spring.profiles.active=prod"]
```

### 6.3. What if you need a shell to expand runtime variables?

Invoke the shell **explicitly** in exec form and use `exec` so the shell replaces itself with the application process:

```dockerfile
FROM alpine:3.21
ENV GREETING=hello

ENTRYPOINT ["/bin/sh", "-c", "exec echo \"$GREETING\""]
```

This short example exits after printing `echo`. For long-running services, `exec /app/server` makes the server the main process after the shell expands variables.

**Critical trap:** With `ENTRYPOINT ["sh","-c","..."]`, extra arguments appended from `CMD` follow `sh -c` positional semantics (e.g., the first extra argument after the command string becomes `$0`, the next becomes `$1`...). They are **not automatically appended inside the command string**. To accept flexible arguments, write an entrypoint script ending with `exec /app/server "$@"` or use exec form directly.

### 6.4. ENTRYPOINT and CMD combination table

| Configuration | Typical executed command | Primary behavior |
| --- | --- | --- |
| Only `CMD ["echo","hi"]` | `echo hi` | CMD provides the default executable |
| `ENTRYPOINT ["echo"]` + `CMD ["hi"]` | `echo hi` | CMD supplies arguments |
| Same two lines + `docker run IMAGE bye` | `echo bye` | `bye` replaces CMD; ENTRYPOINT stays |
| `ENTRYPOINT echo hi` (shell form) | `/bin/sh -c "echo hi"` | Shell wraps execution; trailing args may not behave as expected |
| `ENTRYPOINT ["/bin/sh","-c","exec echo \"$X\""]` | Shell expands `X` then runs echo | Shell runs because explicitly invoked; mind `sh -c` positional args |

To override the main executable regardless of `ENTRYPOINT`, Docker CLI offers `--entrypoint`; watch how remaining CMD args interact. Always test startup commands live rather than relying solely on reading the Dockerfile.

## 7. Variable expansion: builder replacement vs. shell expansion

A variable like `$APP_HOME` can be expanded by **two distinct mechanisms**:

1. **Builder environment replacement**: the Dockerfile frontend substitutes `ARG`/`ENV` values in supported instructions such as `WORKDIR`, `COPY`, `ADD`, `USER`, or `EXPOSE` per supported syntax.
2. **Shell expansion**: a running shell evaluates `$NAME`, `${NAME}`, or other shell expressions, such as in `RUN echo "$NAME"`.

Exec-form `RUN`/`CMD`/`ENTRYPOINT` does not auto-expand variables merely because it is written in JSON.

### 7.1. Builder replacement in WORKDIR and COPY

Example:

```dockerfile
FROM alpine:3.21
ENV APP_HOME=/opt/demo
WORKDIR ${APP_HOME}

COPY ./message.txt ${APP_HOME}/message.txt
CMD ["cat", "/opt/demo/message.txt"]
```

Assumes `message.txt` exists in the build context. The builder substitutes `${APP_HOME}` in `WORKDIR` and `COPY` while parsing the Dockerfile; **no running shell is needed for this**.

Variables in `COPY` must already be declared and in scope when the Dockerfile frontend reads that line. Do not confuse build context sources with host paths outside the context: variable expansion **never grants access to files outside the build context**.

### 7.2. Shell expansion in RUN and CMD

```dockerfile
FROM alpine:3.21
ENV APP_MODE=dev

# RUN: shell expands at BUILD TIME.
RUN echo "$APP_MODE" > /mode-at-build.txt

# CMD: shell expands at CONTAINER START.
CMD echo "runtime=$APP_MODE"; cat /mode-at-build.txt
```

If built with `APP_MODE=dev` and run with:

```bash
docker run --rm -e APP_MODE=prod image-name
```

runtime output prints `runtime=prod`, while `/mode-at-build.txt` still contains `dev`. These are **two different points in time**. The right explanation isn't "Docker expands `$VAR` everywhere," but rather that each phase's shell expands variables at its own execution time.

### 7.3. Quickly spotting who expands an expression

| Dockerfile | Who handles `$VAR`? | Timing |
| --- | --- | --- |
| `WORKDIR $APP_HOME` | Dockerfile builder | Build |
| `COPY $SOURCE /app/` | Dockerfile builder | Build |
| `RUN echo "$APP_MODE"` | Default shell of RUN | Build |
| `RUN ["echo", "$APP_MODE"]` | No automatic shell expansion | Build; literal argument |
| `RUN ["sh", "-c", "echo \"$APP_MODE\""]` | Explicitly invoked shell | Build |
| `CMD echo "$APP_MODE"` | Shell of shell-form CMD | Container start |
| `CMD ["echo", "$APP_MODE"]` | No automatic shell expansion | Container start; literal |
| `ENTRYPOINT ["/app/server", "$APP_MODE"]` | No automatic shell expansion | Container start; literal |
| `ENTRYPOINT ["sh","-c","exec /app/server \"$APP_MODE\""]` | Explicitly invoked shell | Container start |

Never assume the Dockerfile builder expands variables inside every string of every instruction. **Exec-form `RUN`/`CMD`/`ENTRYPOINT` arguments are classic cases with no automatic shell expansion.**

## 8. `ARG`, `ENV`, and variable scope

The same variable name can appear in `ARG`, `ENV`, `docker build`, and `docker run`, yet their lifecycles differ.

### 8.1. ARG: build-time parameter

```dockerfile
FROM alpine:3.21
ARG BUILD_CHANNEL=local

RUN echo "channel=$BUILD_CHANNEL" > /channel.txt
CMD ["cat", "/channel.txt"]
```

Default value of `BUILD_CHANNEL` is `local`. Builders can override it:

```bash
docker build --build-arg BUILD_CHANNEL=ci -t arg-demo:1 .
docker run --rm arg-demo:1
```

`RUN` wrote `channel=ci` into the file during **build time**. `ARG` does not automatically become a runtime container environment variable. If the running app needs a value at runtime, supply it via runtime config or intentionally promote it to `ENV`.

**Security note:** Never pass passwords, API tokens, or private keys via `ARG`. Build arg values can leak in metadata, build history, provenance, cache, or logs depending on the pipeline. Use BuildKit secrets for build-time credentials instead of treating `ARG` or `ENV` as secret storage.

### 8.2. ENV: configuration stored in image and containers

```dockerfile
FROM alpine:3.21
ENV APP_MODE=development

RUN echo "building with mode=$APP_MODE"
CMD ["/bin/sh", "-c", "echo \"running with mode=$APP_MODE\""]
```

`ENV` takes effect for subsequent steps in the stage and persists in image config for containers at runtime. Operators can override values at runtime:

```bash
docker build -t env-demo:1 .
docker run --rm env-demo:1
docker run --rm -e APP_MODE=production env-demo:1
```

Runtime output changes with `-e`; this **does not rebuild the image**. `ENV` values are readable with `docker image inspect`, making them unsuitable for secrets as well.

### 8.3. When ARG and ENV share the same name

```dockerfile
FROM alpine:3.21
ARG APP_MODE=build-default
ENV APP_MODE=runtime-default

RUN echo "mode=$APP_MODE"
CMD ["sh", "-c", "echo \"mode=$APP_MODE\""]
```

Even when running `docker build --build-arg APP_MODE=ci ...`, after `ENV APP_MODE=runtime-default`, steps using the environment see `runtime-default`. `ENV` overrides the same-named `ARG`.

To intentionally carry a build arg into image config:

```dockerfile
ARG APP_MODE=development
ENV APP_MODE=${APP_MODE}
```

Operators can **still** override `APP_MODE` at runtime using `docker run -e APP_MODE=...`. Keep clear which values are image defaults and which belong to deployment configuration.

### 8.4. ARG before FROM and stage scoping

A Dockerfile can declare `ARG` before `FROM` to pick base images:

```dockerfile
ARG BASE_IMAGE=alpine:3.21
FROM ${BASE_IMAGE}

# Redeclare to use the global ARG value inside this stage.
ARG BASE_IMAGE
RUN echo "selected base=$BASE_IMAGE"

CMD ["true"]
```

`BASE_IMAGE` is resolved when the builder parses `FROM`. To reference that same ARG **inside the stage**, redeclare `ARG BASE_IMAGE` after `FROM`. Never assume global ARGs are automatically visible inside every stage.

In multi-stage builds, ARG/ENV have **stage scope** and inheritance along stage chains. A new stage starting from an independent base image does not automatically inherit variables declared in an earlier stage. Keep `ARG` near where it's used and read `FROM` order carefully to avoid missing variables or wrong platforms.

### 8.5. RUN export is not equivalent to ENV

A common misconception:

```dockerfile
FROM alpine:3.21
RUN export TEMP_FLAG=hello
RUN echo "TEMP_FLAG=$TEMP_FLAG"
```

Each `RUN` runs in a separate build step, so shell variables exported in the first step **do not carry over as environment variables** into the next `RUN`. To persist for later steps:

```dockerfile
FROM alpine:3.21
ENV TEMP_FLAG=hello
RUN echo "TEMP_FLAG=$TEMP_FLAG"
```

If the value is only needed for **one** step, scope it within that single `RUN` so image config isn't polluted unintentionally:

```dockerfile
RUN TEMP_FLAG=hello sh -c 'echo "$TEMP_FLAG"'
```

## 9. Dockerfile variable substitution rules: timing and order

### 9.1. `$NAME` and `${NAME}` expressions

For instructions supporting builder environment replacement, two common syntaxes are:

```dockerfile
FROM alpine:3.21
ENV APP_DIR=/opt/demo

WORKDIR $APP_DIR
WORKDIR ${APP_DIR}/runtime
```

Curly braces delimit variable names cleanly: `${APP_DIR}/runtime` avoids ambiguity when joining variables with adjacent text. Depending on the instruction and Dockerfile syntax/frontend version, defaults or alternate forms like `${NAME:-default}` / `${NAME:+alternative}` may be supported. Never assume full Bash features like string slicing, regexes, or command substitution work in builder replacement.

**Distinguish:** in shell-form `RUN echo "${NAME:-default}"`, the **shell** handles the expression; in `WORKDIR ${NAME:-default}`, when supported, the **builder** performs substitution. Both look identical in syntax yet are processed by different engines.

### 9.2. A single ENV instruction uses prior values across multiple assignments

An important Dockerfile edge case:

```dockerfile
FROM alpine:3.21

ENV COLOR=blue
ENV COLOR=green PREVIOUS_COLOR=$COLOR
ENV CURRENT_COLOR=$COLOR
```

After builder evaluation, values are typically:

```text
COLOR=green
PREVIOUS_COLOR=blue
CURRENT_COLOR=green
```

Reason: variable substitutions **within a single ENV instruction** evaluate against the environment active **before that instruction**. On the second line, `PREVIOUS_COLOR=$COLOR` reads `blue`; only the next `ENV` instruction sees `green`.

If you have dependent variables, split them across separate ordered `ENV` instructions or write literal values. Never assume an earlier assignment on the same `ENV` line is visible to later assignments on that same line.

### 9.3. Build-time and runtime variables operate at different times

Example:

```dockerfile
FROM alpine:3.21
ARG BUILD_LABEL=local
ENV RUNTIME_LABEL=default

RUN echo "$BUILD_LABEL" > /build-label.txt
CMD ["sh", "-c", "echo \"runtime=$RUNTIME_LABEL\"; cat /build-label.txt"]
```

When building:

```bash
docker build --build-arg BUILD_LABEL=ci -t timeline-demo:1 .
```

and running:

```bash
docker run --rm -e RUNTIME_LABEL=prod timeline-demo:1
```

output is `runtime=prod` and `ci` from `/build-label.txt`. Runtime env overrides never update files generated at build time; changing ARG and rebuilding creates a different artifact if build outputs/config differ.

### 9.4. Variables in COPY/WORKDIR never read runtime shell env

```dockerfile
FROM alpine:3.21
ARG OUTPUT_DIR=/opt/app
WORKDIR ${OUTPUT_DIR}
COPY ./app.txt ${OUTPUT_DIR}/app.txt
```

The builder resolves paths **during the build**; it cannot wait for `docker run -e OUTPUT_DIR=...` to decide where to copy files. Runtime variables never relocate paths calculated during image creation.

A Dockerfile cannot use `COPY ../private.txt /app` simply by storing `..` in a variable: sources are bounded by the build context and builder rules. Use `.dockerignore`, BuildKit contexts, and proper access controls to manage inputs; never treat variable substitution as a bypass around context boundaries.

## 10. Quoting, escaping, JSON, and the SHELL instruction

### 10.1. Distinguish JSON quoting from shell quoting

In shell form:

```dockerfile
RUN echo "$APP_MODE"
```

Double quotes are **shell** syntax. They normally allow variable expansion while keeping spaces intact without word splitting.

In exec form:

```dockerfile
RUN ["echo", "$APP_MODE"]
```

Double quotes are **JSON** syntax, spawning no shell. `$APP_MODE` is a literal string.

When calling a shell via JSON:

```dockerfile
RUN ["/bin/sh", "-c", "echo \"$APP_MODE\""]
```

you must escape double quotes **inside the JSON string** as `\"` so the shell receives `echo "$APP_MODE"`. Missing escapes produce invalid JSON and parser errors during build.

### 10.2. Single quotes in shell protect literal strings

In a shell, single quotes normally prevent variable expansion:

```dockerfile
FROM alpine:3.21
ENV APP_MODE=dev
RUN echo '$APP_MODE' > /literal.txt
RUN echo "$APP_MODE" > /expanded.txt
CMD ["sh", "-c", "cat /literal.txt; cat /expanded.txt"]
```

`/literal.txt` receives literal `$APP_MODE`; `/expanded.txt` receives `dev`. Yet in **non-shell Dockerfile instructions** using builder replacement, quotes do not automatically follow shell quoting rules; always check who evaluates each instruction.

### 10.3. JSON escaping for paths and backslashes

In exec form, `\` is JSON's escape character. For example, on Windows, passing backslash paths inside a **JSON string** normally requires doubling backslashes:

```dockerfile
# Windows JSON path syntax example; does not run on Linux images.
RUN ["powershell", "-Command", "Write-Output C:\\temp\\file.txt"]
```

Writing `C:\temp\file.txt` unescaped inside JSON turns `\t` into tab and `\f` into form feed rather than path separators. On Linux, prefer forward-slash paths like `/opt/app` to avoid escaping headaches.

### 10.4. SHELL changes the default shell for shell-form instructions

On Linux, the standard Dockerfile default shell is `["/bin/sh", "-c"]`. The `SHELL` instruction changes the shell used by subsequent shell-form instructions.

Example on Alpine after installing Bash:

```dockerfile
FROM alpine:3.21
RUN apk add --no-cache bash

SHELL ["/bin/bash", "-o", "pipefail", "-c"]
RUN echo "Bash version: $BASH_VERSION"
RUN set -e; false | true
```

Here, shell-form `RUN` invokes Bash. With `pipefail`, a failing command in a pipeline propagates failure, so `false | true` fails the build step. This reflects shell behavior, not Docker natively parsing pipeline operators.

**Never assume Bash is pre-installed**: Alpine defaults to BusyBox `ash`; this example installs Bash before switching `SHELL`.

`SHELL` affects **shell form** only for applicable instructions (`RUN`, `CMD`, `ENTRYPOINT`) following it. An exec-form `RUN ["echo", "$X"]` still will not auto-expand under Bash merely because `SHELL ["/bin/bash", ...]` was set.

### 10.5. SHELL does not solve PID 1 signal issues

Switching `SHELL` to Bash does not guarantee Docker signals reach the application if `ENTRYPOINT` is written in shell form. For long-running service processes, prefer:

```dockerfile
ENTRYPOINT ["/app/server"]
```

Or if a startup script is needed:

```sh
#!/bin/sh
set -eu

# Prepare runtime config/environment only if genuinely needed.
exec /app/server "$@"
```

Along with the Dockerfile:

```dockerfile
COPY entrypoint.sh /usr/local/bin/entrypoint
RUN chmod +x /usr/local/bin/entrypoint
ENTRYPOINT ["/usr/local/bin/entrypoint"]
CMD ["--port", "8080"]
```

`exec` in the script replaces the shell with the server process so Docker tracks the real process, delivering `SIGTERM` cleanly for shutdown within the grace period. The script must have a valid shebang and actually be copied into the image as executable; Docker does not conjure scripts merely because a Dockerfile names them.

## 11. End-to-end example: observing build-time and runtime expansion

Create `Dockerfile.lab` in a practice directory with Docker Engine and Docker CLI. The example intentionally uses Alpine and standard tools without needing a complex app project.

```dockerfile
FROM alpine:3.21

# BUILD_LABEL takes effect at build time.
ARG BUILD_LABEL=local

# APP_MODE persists in image config and can be overridden at runtime.
ENV APP_MODE=dev
ENV APP_HOME=/opt/demo

# WORKDIR is expanded by the builder, without needing a shell.
WORKDIR ${APP_HOME}

# RUN's shell expands BUILD_LABEL at build time.
RUN printf 'build=%s\n' "$BUILD_LABEL" > build.txt

# Exec form explicitly invokes a shell to expand APP_MODE when container runs.
CMD ["/bin/sh", "-c", "echo \"runtime=$APP_MODE\"; cat build.txt"]
```

Build:

```bash
docker build -f Dockerfile.lab \
  --build-arg BUILD_LABEL=ci \
  -t dockerfile-expansion-lab:1 .
```

First run:

```bash
docker run --rm dockerfile-expansion-lab:1
```

Expected output:

```text
runtime=dev
build=ci
```

Second run with a new runtime environment variable:

```bash
docker run --rm \
  -e APP_MODE=prod \
  dockerfile-expansion-lab:1
```

Expected output:

```text
runtime=prod
build=ci
```

**Explanation:** `BUILD_LABEL` shaped the file written during the build, so it does not change on `docker run`; `APP_MODE` is read by the CMD shell at runtime, so `-e` changes the output.

### 11.1. Try switching CMD to exec form without a shell

Change the last line to:

```dockerfile
CMD ["echo", "runtime=$APP_MODE"]
```

Rebuild under another tag:

```bash
docker build -f Dockerfile.lab -t dockerfile-expansion-lab:literal .
docker run --rm -e APP_MODE=prod dockerfile-expansion-lab:literal
```

Output is:

```text
runtime=$APP_MODE
```

Even with `APP_MODE=prod` inside the container environment, `echo` does not expand variables. Changing from shell invocation to direct executable completely changes the output.

### 11.2. Inspect actual image configuration

```bash
docker image inspect \
  --format 'env={{json .Config.Env}} cmd={{json .Config.Cmd}}' \
  dockerfile-expansion-lab:1

docker image inspect \
  --format 'entrypoint={{json .Config.Entrypoint}}' \
  dockerfile-expansion-lab:1

docker image history --no-trunc dockerfile-expansion-lab:1
```

`docker image inspect` reveals `ENV`, `CMD`, and `ENTRYPOINT` stored in image config. `docker image history` helps audit build steps, though it may omit runtime details and can expose build values that should never enter Dockerfiles.

Remove the lab image tags when no containers use them:

```bash
docker image rm dockerfile-expansion-lab:1
docker image rm dockerfile-expansion-lab:literal
```

These are the two tags specific to this lab. If Docker reports an image is in use, inspect referencing containers first rather than force-deleting artifacts belonging to other work.

## 12. Common errors and troubleshooting

| Symptom | Common cause | How to check / fix |
| --- | --- | --- |
| `CMD ["echo","$HOME"]` prints literal `$HOME` | Exec form invokes no shell | Use shell form or `CMD ["sh","-c","echo \"$HOME\""]` when expansion is needed |
| `RUN ["echo","$COLOR"]` doesn't substitute variable | No shell in exec form | Invoke shell explicitly or use shell form |
| Build fails on `&&` in exec form | `&&` passed as a literal argument | Use `RUN cmd1 && cmd2` or `RUN ["sh","-c","cmd1 && cmd2"]` |
| `COPY $SRC /app` uses wrong path | Undeclared/out-of-scope variable or missing context file | Check `ARG`/`ENV` before instruction and context files |
| `RUN export FOO=bar` yet `RUN echo "$FOO"` is empty | Shell env does not persist across separate RUN steps | Use `ENV` or combine commands in one RUN |
| `docker run -e APP_MODE=prod` yet file still says `dev` | File generated at build time from old value | Distinguish build artifacts from runtime expansion |
| First `CMD` vanished after adding second CMD | Only the last CMD takes effect | Consolidate intended commands instead of conflicting CMDs |
| `docker run IMAGE arg` doesn't reach app | Shell-form ENTRYPOINT or wrong `sh -c` positional handling | Use exec ENTRYPOINT + exec CMD, or entrypoint script with `exec "$@"` |
| Container fails to stop cleanly on `docker stop` | Shell PID 1 fails to forward signals, or app ignores SIGTERM | Use exec-form ENTRYPOINT/script with `exec`; check timeout and app logs |
| `RUN [[ ... ]]` fails with command not found | Default shell is `/bin/sh`, not Bash | Use POSIX syntax or install/specify Bash |
| JSON exec form fails with escape/parse error | Single quotes in JSON, unescaped double quotes, or bad backslashes | Use JSON double quotes and `\\` for literal backslashes |
| Pipeline exits 0 even though first command failed | Shell lacks `pipefail` | Use a shell supporting pipefail and verify pipeline exit status |
| `ARG` works in `FROM` yet `RUN` sees empty | Global ARG not redeclared in stage | Add `ARG NAME` after `FROM` before reading it |
| Secret exposed in `docker inspect`/history | Used `ENV`/`ARG` for secrets | Switch to BuildKit secrets or appropriate runtime secrets |
| Variable retains stale value after build | Cache or unexpected ARG/ENV scope | Inspect build inputs, instruction order, `docker image history`, and runtime output |

### 12.1. Three-step debugging workflow

**Step 1 — Inspect data saved in image config:**

```bash
docker image inspect \
  --format 'env={{json .Config.Env}} cmd={{json .Config.Cmd}} entrypoint={{json .Config.Entrypoint}}' \
  IMAGE_NAME
```

**Step 2 — Determine when the variable should expand:** builder in `COPY/WORKDIR`, shell in `RUN` at build time, or shell/app in `CMD/ENTRYPOINT` at container startup. Verify `ARG`, `ENV`, and `docker run -e` at the exact right stage.

**Step 3 — Run a minimal test and observe actual arguments:** use a tiny test image (such as Alpine) to print variables or log arguments; avoid editing the Dockerfile, Compose, and entrypoint simultaneously because it hides the root cause.

If you edit the Dockerfile while an old container is running, rebuild the image and create a new container. `docker restart` never updates the image or configuration of an existing container.

## 13. Design practice and self-check questions

### Exercise A — Predict variable outputs

Given this Dockerfile:

```dockerfile
FROM alpine:3.21
ARG LABEL=from-build
ENV COLOR=blue

RUN echo "$LABEL" > /label.txt
CMD ["sh", "-c", "echo \"COLOR=$COLOR\"; cat /label.txt"]
```

Question: If built with `--build-arg LABEL=ci` and run with `-e COLOR=red`, what is the output? If `CMD` is changed to `["echo","COLOR=$COLOR"]`, how does the output change? Explain who expands each variable.

### Exercise B — Fix signal handling

An API Dockerfile uses:

```dockerfile
ENTRYPOINT java -jar /app/app.jar
CMD --server.port=8080
```

State two risks: PID 1 / `SIGTERM` forwarding and how `CMD` arguments are passed. Rewrite as:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--server.port=8080"]
```

Explain why two JSON arrays are easier to manage for a long-running service.

### Exercise C — Builder replacement and scope

Given this Dockerfile:

```dockerfile
ARG BASE=alpine:3.21
FROM ${BASE}
ENV OUT=/opt/results
WORKDIR ${OUT}
RUN echo hello > message.txt
```

Question: Which values are substituted by the builder during the build? If you later run a container with `-e OUT=/tmp`, does `message.txt` automatically move from `/opt/results` to `/tmp`? Why or why not?

### Review questions

1. How do shell form and exec form differ in syntax and execution?
2. At which phase in the image/container lifecycle do `RUN`, `CMD`, and `ENTRYPOINT` run?
3. Why does `RUN ["echo","$HOME"]` usually print a literal string instead of the variable's value?
4. How can you use exec form while still deliberately invoking shell expansion?
5. How do `ARG` and `ENV` differ in scope and runtime availability?
6. Why is `RUN export FOO=bar` not equivalent to `ENV FOO=bar`?
7. Across `ENV COLOR=blue` and `ENV COLOR=green OLD=$COLOR`, which value does `OLD` receive, and why?
8. Why must an `ARG` declared before `FROM` sometimes be redeclared inside a stage?
9. When pairing `CMD` with an exec-form `ENTRYPOINT`, how do arguments in `docker run IMAGE ...` behave?
10. Why can shell-form `ENTRYPOINT` prevent an app from receiving `SIGTERM` properly?
11. Does setting `SHELL ["/bin/bash", ...]` cause exec-form `CMD` to auto-expand variables?
12. Why does JSON exec form require escaping backslashes and double quotes?
13. Why is `ENV API_TOKEN=...` not a secure way to store secrets?
14. When a variable fails to expand, in what order do you inspect the Dockerfile parser, build shell, and runtime shell?

**Applied exercise:** Pick an application Dockerfile you are studying (Java, Node.js, or Python). Rewrite `CMD`/`ENTRYPOINT` in exec form, explain each parameter, use `ARG` for one build-only choice and `ENV` for one runtime default. Verify with `docker image inspect` and test overriding with `docker run -e`. Document how the app receives stop signals and how secrets are kept out.

**Remember:** **Shell form** invokes a shell to parse syntax, variables, and operators; **exec form** passes the executable/arguments directly without automatic shell expansion. `RUN` runs at build time, while `CMD`/`ENTRYPOINT` take effect at container start. Instructions like `WORKDIR`/`COPY` use **builder** variable replacement prior to execution; `ARG` serves the build and `ENV` persists into runtime. Mastering these processing layers gives predictable builds, clean startups, and safe shutdowns.
