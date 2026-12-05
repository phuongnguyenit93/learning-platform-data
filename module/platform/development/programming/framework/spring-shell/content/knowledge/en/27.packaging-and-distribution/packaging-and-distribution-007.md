# Running in a Container With or Without an Interactive Terminal

A Spring Shell application can be distributed as a container image and run in two ways: opening a REPL session for users to type multiple commands, or executing a single command/script and exiting for CI, cron jobs, or data pipelines. The same image can support both modes if the shell runners and input/output wiring are configured properly.

When running in Docker, two configuration layers must be distinguished. Docker determines whether the container receives `STDIN` and has a pseudo-terminal (TTY). Spring Shell determines whether to use the interactive runner, non-interactive runner, or script runner. `-it` attaches the host terminal to the container, but by itself does not enable Spring Shell's interactive runner. Conversely, enabling the interactive runner inside the application cannot conjure a keyboard or TTY if the container is not allocated those streams.

This article uses Spring Shell 3.4.x, Spring Boot, and Docker/OCI. Examples focus on CLI container images, `ENTRYPOINT`, `STDIN`/`STDOUT`/`STDERR`, TTY, interactive/non-interactive/script runners, exit codes, and container lifecycle.

## Three Concepts to Separate

A terminal application involves three related but non-equivalent factors:

1. **STDIN** is the input data stream. Docker `-i` keeps this stream open so the container can receive input from a keyboard or pipe.
2. **TTY/PTY** is a pseudo-terminal. Docker `-t` allocates a pseudo-terminal so programs can use features like cursor control, resizing, colors, and disabling echo when entering secrets.
3. **Interaction mode** is Spring Shell's execution mode. The interactive runner keeps a REPL running across multiple commands; the non-interactive runner runs a command passed at startup and exits; the script runner reads a command file and exits.

| Docker Configuration | STDIN | PTY Present | Common Use Case |
| --- | --- | --- | --- |
| Neither `-i` nor `-t` | Not kept open | No | Single command or job running in CI |
| `-i` | Kept open | No | Piping data or receiving text input without a terminal |
| `-t` | Input not guaranteed | Yes | Programs needing terminal formatting without input |
| `-it` | Kept open | Yes | Interactive keyboard REPL session |

Therefore, choose Docker flags based on how the container receives input, then choose the Spring Shell runner based on the process's goal. A container without a TTY can still run non-interactive commands successfully; a container with a TTY can still run a single command and exit if the application is configured that way.

## Configuring Spring Shell 3.4.x Runners

Spring Shell 3.4.x has three primary runners:

| Runner | Role | Configuration |
| --- | --- | --- |
| `InteractiveShellRunner` | Starts the REPL and waits for the user to enter multiple commands | `spring.shell.interactive.enabled=true` |
| `NonInteractiveShellRunner` | Executes a command from process arguments and exits | `spring.shell.noninteractive.enabled=true` |
| `ScriptShellRunner` | Reads a script file passed as an argument starting with `@` and exits | `spring.shell.script.enabled=true` |

Starting with Spring Shell 3.3.x, only `NonInteractiveShellRunner` is enabled by default. The interactive and script runners are disabled by default. Therefore, if you want the same image to support both a REPL and batch runs, enable the needed runners in the application configuration:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
    script:
      enabled: true
```

`noninteractive.enabled` defaults to `true` in 3.4.x auto-configuration, though stating it explicitly in deployment config makes the intent clear to operators. If the image is used strictly for batch jobs, you can keep the interactive runner disabled to reduce the chance that a command missing arguments hangs waiting at a prompt.

Spring Shell 3.4.x also provides `ShellContext` to read the mode and terminal capabilities:

```java
import org.springframework.shell.context.ShellContext;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class RuntimeCommands {

    private final ShellContext shellContext;

    public RuntimeCommands(ShellContext shellContext) {
        this.shellContext = shellContext;
    }

    @ShellMethod(key = "runtime mode", value = "Display the current execution mode")
    public String mode() {
        return "interaction=" + shellContext.getInteractionMode()
                + ", pty=" + shellContext.hasPty();
    }
}
```

`getInteractionMode()` indicates whether the shell is in `INTERACTIVE` or `NONINTERACTIVE`. `hasPty()` indicates whether the terminal has a pseudo-terminal. These two values can differ: a command can run non-interactively in a session with a TTY, or an interactive shell can be started in an environment without a PTY. Do not use `hasPty()` alone to infer which runner is active.

## Packaging the Application as a Docker Image

A CLI container typically only needs a JRE and the executable JAR. A multi-stage build keeps Maven and source code in the build stage, while the final image contains only the runtime and JAR.

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml .
COPY src ./src
RUN mvn -B package

FROM eclipse-temurin:21-jre-jammy

RUN groupadd --system app \
    && useradd --system --gid app --create-home app

WORKDIR /app
COPY --from=build --chown=app:app \
    /workspace/target/spring-shell-app.jar /app/app.jar

USER app:app
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Replace `spring-shell-app.jar` with your project's actual artifact name. The JDK in the build stage and the JRE in the runtime stage must be compatible with `maven.compiler.release`/the Java version used by the application. For multi-module Maven builds, copy the required POMs/modules before running `mvn package`.

Key points in the Dockerfile:

- `ENTRYPOINT` uses exec form (JSON array) so the JVM becomes the container's main process and receives signals from Docker.
- `USER app:app` runs the application as a non-root user.
- `EXPOSE` is unnecessary if the application is strictly a CLI and opens no network ports.
- Do not bake scripts, input data, or credentials into the image if they vary by environment; mount or pass them at runtime.
- `mvn package` runs lifecycle-bound tests before building the artifact. You can separate testing and image building in CI, but do not skip tests without an equivalent verification step.

Exclude build artifacts and development files from the build context using `.dockerignore`:

```text
.git
.idea
.vscode
target
*.log
```

Build the image:

```bash
docker build -t spring-shell-cli:1.0 .
```

If using a registry for distribution, tag by registry/project/version and push:

```bash
docker tag spring-shell-cli:1.0 registry.example.com/tools/spring-shell-cli:1.0
docker push registry.example.com/tools/spring-shell-cli:1.0
```

Machines running the image can `docker pull` it by the published tag. Use specific version tags for production workflows; the `latest` tag is insufficient to reproduce a past run reliably.

## `ENTRYPOINT`, `CMD`, and Command Arguments

For an image used as an executable CLI, `ENTRYPOINT` fixes the JVM and JAR:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Arguments placed after the image name in `docker run` are appended to the exec-form `ENTRYPOINT`. Thus:

```bash
docker run --rm spring-shell-cli:1.0 artifact download --source /data/input.csv
```

effectively runs:

```bash
java -jar /app/app.jar artifact download --source /data/input.csv
```

Spring Shell receives the arguments and `NonInteractiveShellRunner` executes the command. The container exits when the command finishes. Neither a TTY nor an open STDIN stream is needed here.

You can use `CMD` to supply overridable default arguments, but avoid setting a specific business command as the default if the image serves multiple commands. When a user passes another command in `docker run`, the `CMD` portion is replaced while the exec-form `ENTRYPOINT` is preserved.

Avoid shell-form `ENTRYPOINT` like this:

```dockerfile
ENTRYPOINT java -jar /app/app.jar
```

Shell form runs through `/bin/sh -c`; the Java process may not become PID 1 and may not receive `SIGTERM` directly when Docker stops the container. If a startup script is needed, it must end with `exec java -jar /app/app.jar "$@"` to replace the shell with the JVM.

## Running a REPL with an Interactive Terminal

When users need to open a prompt and type multiple commands, enable the interactive runner in Spring Shell's configuration and run the container in the foreground with both `-i` and `-t`:

```bash
docker run --rm -it --name spring-shell spring-shell-cli:1.0
```

Example session:

```text
shell:> help
shell:> remote connect staging
shell:> artifact list
shell:> quit
```

`-i` keeps STDIN open so JLine receives keystrokes. `-t` allocates a pseudo-terminal for line editing, cursor movement, resizing, colors, and other terminal features. `--rm` removes the container after the user exits.

If running the container detached with `-d`, no terminal is attached directly to your current window. For an interactive REPL, running in the foreground is usually easier. If you intentionally run detached with `-dit`, you can attach to the primary terminal session using `docker attach <container>`; `docker exec -it <container> sh` only opens a separate shell process inside the container and does not connect to the running Spring Shell session.

In Docker Compose, the corresponding properties are:

```yaml
services:
  shell:
    image: spring-shell-cli:1.0
    stdin_open: true
    tty: true
```

Only enable `stdin_open` and `tty` for services where users need direct interactive access.

## Running a Single Command Without a TTY

For a batch command, pass the command and options after the image name. Do not add `-it`:

```bash
docker run --rm \
  --mount type=bind,src="$PWD/input",dst=/input,readonly \
  --mount type=bind,src="$PWD/output",dst=/output \
  spring-shell-cli:1.0 \
  artifact import --file /input/customers.csv --report /output/import-report.json
```

The container reads input files from the read-only mount and writes the report to the output mount. Data does not need to be packaged inside the image, and results remain on the host after the container is removed.

For a non-interactive command:

- Do not invoke `StringInput`, `ConfirmationInput`, or `TerminalUI` to wait for user keystrokes.
- Accept required data via positional arguments or validated options.
- Use line-oriented messages that are easy to read and parse.
- Return a non-zero exit code when the command fails.
- Write diagnostic information to `STDERR` or a logger; reserve `STDOUT` for output that scripts can consume.

Do not enable a TTY solely for colored output. In CI or when output is piped to a file, terminal control characters can make logs hard to read. If you want to show progress, check `ShellContext.hasPty()` and fall back to milestone log messages when no PTY is present.

## Passing Data via STDIN

`-i` is useful when a command needs to read data from a pipe instead of a mounted file. Example:

```bash
cat ./input/customers.csv | docker run --rm -i spring-shell-cli:1.0 artifact import --stdin
```

Here the container receives data via STDIN; there is no PTY. The `artifact import --stdin` command must actively read `System.in` or an application-managed `InputStream`. `-i` only keeps the input stream open; it does not turn piped data into Spring Shell commands and does not activate the REPL.

Do not use `-t` when transferring binary data or when piped bytes must remain unaltered. A pseudo-terminal can apply line discipline processing and terminal behaviors unsuitable for raw data. For binary data, mounted files or streams without a PTY are the proper choice.

## Running a Script File Without a Terminal

Spring Shell 3.4.x includes `ScriptShellRunner`. When enabled via `spring.shell.script.enabled=true`, the runner looks for an argument starting with `@`, treats the remainder as a script path, executes the commands in the file, and exits.

Example `nightly.shell` file:

```text
// Connect to the staging environment
remote connect staging

// Sync data and generate report
artifact sync --source /data/incoming --target /data/archive
report generate --output /data/reports/nightly.json
```

Mount the script and data directories into the container, then pass the script path:

```bash
docker run --rm \
  --mount type=bind,src="$PWD/scripts",dst=/scripts,readonly \
  --mount type=bind,src="$PWD/data",dst=/data \
  spring-shell-cli:1.0 @/scripts/nightly.shell
```

The runner executes each line as a shell command and exits after processing the script. Neither `-i` nor `-t` is needed just to read a script file. The script file must reside on a filesystem visible to the container; host paths do not appear inside the container unless mounted.

If you are inside an interactive REPL and want to run a file, the built-in `script` command can also read a command file. That is invoked from within a shell session; `@/path/file` invokes `ScriptShellRunner` from process arguments.

## Choosing Runners and Docker Flags by Scenario

| Goal | Spring Shell | Docker | Outcome |
| --- | --- | --- | --- |
| Open a REPL for operators | Enable `interactive` | `docker run -it` | Prompt and multiple commands in the same session |
| Run a single command in CI | Enable `noninteractive` | `docker run --rm image command ...` | Executes and returns exit code |
| Run a predefined command sequence | Enable `script` | `docker run --rm image @/scripts/job.shell` | Reads script and exits |
| Import CSV from pipe | Command reads STDIN directly | `docker run --rm -i` | Receives data without a PTY |
| Log output only | Non-interactive | Neither `-i` nor `-t` | Output sent via stdout/stderr |

A common configuration mistake is enabling `interactive.enabled=true` and assuming the container automatically gets a terminal. Without `-i`, users cannot type input; without `-t`, JLine lacks full PTY features. Conversely, adding `-it` while the interactive runner remains disabled will not produce a REPL either.

## Managing History and the Container Filesystem

Spring Shell can save command history to a file. History is enabled by default, and the file is written into the current configuration directory or working directory. This must be accounted for when the image runs as a non-root user or with a read-only root filesystem.

If a batch container does not need to store history, disable it:

```yaml
spring:
  shell:
    history:
      enabled: false
```

If a REPL needs to preserve history across restarts, configure `spring.shell.config.location` to point to a writable directory and mount a volume at that path. Do not grant write access to the entire filesystem solely to save history.

For production containers, you can use a read-only root filesystem and mount volumes only for writable data:

```bash
docker run --rm --read-only \
  --tmpfs /tmp \
  --mount type=bind,src="$PWD/output",dst=/output \
  spring-shell-cli:1.0 artifact export --output /output/result.json
```

The application must be configured to write temporary files to `/tmp` and results to `/output`. If Java, Spring, or dependent libraries need to write to another directory, provide a narrowly scoped mount for that directory. Verify file ownership on the host since the container runs with the `app` user's UID/GID.

Never embed passwords, tokens, or private keys in a Dockerfile using `ENV`, `ARG`, or `COPY`. Supply secrets at runtime via a secret store or the deployment platform's secret management mechanism; avoid passing secrets in command arguments because they can appear in process listings and logs.

## Logs and Exit Codes

Docker captures content written to `STDOUT` and `STDERR`. For containers running detached or without an attached terminal, inspect logs with:

```bash
docker logs --follow <container-name>
```

With a `docker run --rm` command, output is usually displayed directly in the invoking terminal. To save logs, redirect output on the host or configure an appropriate logging driver.

In non-interactive mode, the process exit code signals to CI or scripts how to proceed. A successful command should return 0; argument errors, business errors, or system errors should return non-zero codes per the application's contract. Never catch an exception, merely print "failed", and still return 0, as pipelines will misinterpret the job as successful.

Example checking the result in a shell:

```bash
docker run --rm spring-shell-cli:1.0 artifact import --file /input/missing.csv
status=$?

if [ "$status" -ne 0 ]; then
  echo "Import failed with exit code $status" >&2
  exit "$status"
fi
```

In PowerShell, check `$LASTEXITCODE` immediately after the Docker command. If a command outputs data to be piped into another program, reserve `STDOUT` for data and send diagnostic messages to `STDERR` so the output format is not corrupted.

## Stopping Containers and Handling Signals

When a user exits the REPL with `quit`/`exit`, Spring Shell closes the session and the Spring application context shuts down. When Docker stops a container, Docker sends `SIGTERM` to the main process and, after a timeout, sends `SIGKILL` if the process has not exited.

Exec-form `ENTRYPOINT` lets the JVM receive signals directly. Spring Boot can run shutdown hooks to close the context and lifecycle-managed beans. If a command is writing files, holding database connections, or calling external services, use proper `try/finally`, transactions, and cleanup to avoid leaving partial data behind.

Example instructing Docker to wait longer for a task that needs time to shut down cleanly:

```bash
docker stop --timeout 30 spring-shell-job
```

Do not use `docker kill` as the routine way to stop containers if the application needs an opportunity to run shutdown handlers. If the image spawns child processes or uses complex wrappers, consider `docker run --init` to include an init process that forwards signals and reaps zombie processes.

A CLI that runs one command and exits typically does not need a `HEALTHCHECK` like a long-running service. The container exits with an exit code representing the job's status. If the application is deployed as a continuous worker, a health check must measure the worker's operational readiness rather than just checking whether the JVM is alive.

## Testing the Image Before Distribution

JUnit tests inside the JVM are not sufficient to prove that an image works in a container. Run the built image both with and without a TTY:

| Test | Command or Action | What to Verify |
| --- | --- | --- |
| Start REPL | `docker run --rm -it image` | Prompt appears, commands can be typed, and exit works |
| Run a single command | `docker run --rm image help` | Command runs and process exits |
| Successful command | `docker run --rm image artifact list` | Exit code is 0 and output is accurate |
| Failing command | Pass a nonexistent file | Exit code is non-zero and error is clearly reported |
| Run script | `docker run --rm image @/scripts/job.shell` | Script is read, executed in order, and process exits |
| Pipe STDIN | `cat input.csv | docker run --rm -i image data import --stdin` | All data is read without requiring a PTY |
| Without PTY | Run in CI or redirect output | No waiting prompts, spinners, or noisy control codes |
| Output mount | Mount results directory | File is created and readable on the host |
| Read-only root | Run with `--read-only` | Only explicitly permitted directories are written to |
| Shutdown | Send `docker stop` while running | Application receives SIGTERM and stops within timeout |

For the REPL, test at least `help`, a business command, a recoverable error, and `quit`. For batch mode, check stdout, stderr, and exit codes. For scripts, check what happens when a command fails mid-file and clarify the policy: stop immediately, continue, or log the error and process subsequent lines.

## Common Errors

| Error | Cause | Resolution |
| --- | --- | --- |
| Container shows no prompt | Interactive runner is disabled or STDIN is closed | Enable `spring.shell.interactive.enabled` and run with `-it` |
| Prompt appears but cannot type | STDIN not kept open or terminal not attached | Use `-i`; for a normal REPL use `-it` |
| CI hangs waiting for input | Interactive runner or input prompt component invoked in batch mode | Use non-interactive runner and pass all required options |
| `-it` passed yet app runs one command and exits | Docker TTY does not control the Spring Shell runner | Check `spring.shell.interactive.enabled` |
| Script is not executed | Script runner disabled or path does not exist inside container | Enable `spring.shell.script.enabled`, mount the file, and pass `@/path/file` |
| Script exists on host but not inside container | Directory not mounted or wrong destination path | Mount directory and pass the container path |
| Data corrupted when piping | TTY allocated for raw data stream or command does not read STDIN | Use `-i` without `-t` and implement the STDIN reading branch |
| Output contains control characters in CI | Application assumes an interactive terminal | Check `hasPty()` and use line-based output |
| `docker stop` waits until timeout | Shell-form ENTRYPOINT does not forward signals to JVM | Use exec-form or `exec` in the entrypoint script |
| Cannot write history | Non-root user or read-only filesystem | Disable history or mount a writable config directory |
| Output files owned by root or unreadable | Container runs with mismatched UID/GID | Run as an explicit user and check mount permissions |
| Job fails yet pipeline stays green | Command returns exit code 0 despite errors | Map errors to non-zero exit codes and check Docker's exit code |
| `docker logs` lacks expected output | Application logs to a file or logging driver cannot read it | Log to stdout/stderr or use the configured logging backend |

## Container Release Workflow for Spring Shell

1. Choose the supported modes: REPL, single non-interactive command, script, or a combination.
2. Enable the right Spring Shell runners in `application.yml` or environment configuration.
3. Write a multi-stage Dockerfile with an appropriate JRE, non-root user, and exec-form `ENTRYPOINT`.
4. Build the image, inspect the artifact, and tag with a specific version.
5. Test the REPL using `docker run -it`.
6. Run batch commands and scripts without a TTY; verify output and exit codes.
7. Verify data mounts, history, write permissions, and shutdown behavior.
8. Push the image to the registry, pull it back by the published tag, and run smoke tests on the pushed image.

A single Spring Shell container can serve both human operators and automated pipelines. Docker provides or omits a TTY depending on the goal; Spring Shell selects the corresponding runner to maintain a REPL, run a single command, or execute a script. Keeping these two layers separate makes image design, data passing, logging, and exit codes predictable across both interactive terminals and CI environments.

## Notes When Upgrading to Spring Shell 4.x

The runner properties and examples in this article are written for Spring Shell 3.4.x. Spring Shell 4 changes the default: applications are interactive by default; to run non-interactively, set `spring.shell.interactive.enabled=false`. In 4.x, `InteractionMode` has been removed and commands are no longer marked specifically as interactive-only or non-interactive-only. Therefore, do not copy the 3.4.x `ShellContext.getInteractionMode()` snippet into 4.x; review the migration guide and version-specific APIs before building the image.

This difference does not change the meaning of Docker flags: `-i` still keeps STDIN open and `-t` still allocates a PTY. Whether using Spring Shell 3.4 or 4.x, the container's TTY remains an I/O configuration independent of the application's runner mode.

## References

- [Execution – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/execution.html)
- [Shell Context – Spring Shell 3.4.2](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/shellcontext.html)
- [ScriptShellRunner API – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/docs/3.4.x/api/org/springframework/shell/jline/ScriptShellRunner.html)
- [ShellRunnerAutoConfiguration API – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/docs/3.4.x/api/org/springframework/shell/boot/ShellRunnerAutoConfiguration.NonePrimaryCommandConfiguration.html)
- [Spring Shell 4 migration guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [History – Spring Shell](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/history.html)
- [docker run – Docker Docs](https://docs.docker.com/reference/cli/docker/container/run/)
- [Dockerfile reference – Docker Docs](https://docs.docker.com/reference/dockerfile/)
- [docker logs – Docker Docs](https://docs.docker.com/reference/cli/docker/container/logs/)
- [View container logs – Docker Docs](https://docs.docker.com/engine/logging/)
