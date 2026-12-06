# Configuring `command` and `entrypoint` and Comparing Against Image Defaults

> **Chapter:** Service Definitions  
> **Module:** DEVOPS_DOCKER_COMPOSE — Using Docker Compose to declare, operate, and test multi-container applications.

In Docker Compose, a service can select an image and configure environment variables, networks, volumes, healthchecks, and how the main process starts. The two fields `command` and `entrypoint` determine **which program runs** and **which arguments are passed to that program**. This is easy to get wrong when an image already defines `ENTRYPOINT` and `CMD` in its Dockerfile, yet `compose.yaml` overrides one or both.

For instance, the same image might be reused for an **API server**, **worker**, **migration job**, or **integration tests** simply by changing the startup command. However, overriding the wrong entrypoint can skip environment-preparation scripts or break proper stop-signal handling. This lesson walks through inspecting image defaults, predicting the outcome of each Compose configuration, verifying on real containers, and troubleshooting common issues.

## 1. Learning Objectives and Prerequisites

After this lesson, you will be able to:

1. Explain the roles of `ENTRYPOINT` and `CMD` in an image and how they relate to `entrypoint`/`command` in Compose.
2. Determine how Compose handles an omitted field, `null`, a concrete value, an empty list `[]`, or an empty string `''`.
3. Use `docker image inspect` to read image defaults, `docker compose config` to view the Compose model, and `docker inspect` to verify the created container's configuration.
4. Distinguish string vs. list command syntax, shell invocation, Compose `$VAR` interpolation, container environment variables, and special characters.
5. Adjust commands for APIs, workers, and one-off jobs while preserving startup behavior, healthchecks, stop signals, and clean shutdown.

**Requirements:** Docker Engine or Docker Desktop running with Docker Compose V2. Check with:

```bash
docker compose version
docker version
```

`docker version` must show both **Client** and **Server**. Commands like `docker image inspect`, `docker compose create`, and `docker compose run` in this lesson require the Docker daemon; the first run may need Internet access to pull images.

## 2. Distinguishing Dockerfile Defaults from Compose Overrides

### 2.1. `CMD` Is the Default Command or Arguments

In a Dockerfile, `CMD` provides the default action when a container starts without an overriding specification. Example:

```dockerfile
FROM alpine:3.20
CMD ["/bin/echo", "Hello from image"]
```

With an image built from this Dockerfile, if there is no `ENTRYPOINT`, Docker runs `/bin/echo` with the argument `Hello from image`. If Compose specifies `command`, that value replaces the image's **CMD** rather than appending to the default CMD.

`CMD` can also hold **default arguments for ENTRYPOINT**. Consider an image designed as follows:

```dockerfile
FROM alpine:3.20
ENTRYPOINT ["/bin/echo", "PREFIX:"]
CMD ["default"]
```

With no overrides, the resulting process execution is equivalent to:

```text
/bin/echo PREFIX: default
```

If a Compose service using this image declares `command: ["new"]` without changing `entrypoint`, the equivalent command is:

```text
/bin/echo PREFIX: new
```

The two Dockerfiles above are only to explain the mechanism; the final lab uses the prebuilt `alpine:3.20` image, so no custom Dockerfile is needed.

### 2.2. `ENTRYPOINT` Selects the Startup Program

An image's `ENTRYPOINT` typically selects the main executable or an environment-setup script. Some images use this script to wait for dependencies, create directories, set permissions, load configs, and then invoke the final program. When an image has an **exec-form ENTRYPOINT**, elements from `CMD` usually become arguments placed after ENTRYPOINT:

```text
ENTRYPOINT ["/usr/local/bin/start"]
CMD        ["serve", "--port", "8080"]

=> /usr/local/bin/start serve --port 8080
```

If `/usr/local/bin/start` is a script, it must explicitly handle those arguments. Never assume every entrypoint automatically forwards all arguments or runs commands from CMD.

Dockerfiles also support **shell-form** (`ENTRYPOINT some command` or `CMD some command`). Shell form is affected by the shell configured in the image and behaves differently from exec form regarding argument passing and signals. Therefore, when inspecting a specific image, read its actual `Config.Entrypoint` and `Config.Cmd` instead of guessing from the image name.

### 2.3. Separation of Responsibilities

| Where declared | Field | Role at startup |
|---|---|---|
| Image Dockerfile | `ENTRYPOINT` | Default program or script executed |
| Image Dockerfile | `CMD` | Default command, or default argument group for ENTRYPOINT |
| Service `compose.yaml` | `entrypoint` | Overrides the image's ENTRYPOINT |
| Service `compose.yaml` | `command` | Overrides the image's CMD |

Compose does not modify the underlying image. It creates a new container whose startup configuration is merged from the image and the service fields. Thus, multiple containers can use the **same image** with different `Entrypoint`/`Cmd` values.

## 3. Precedence Matrix: Docker Image vs. Compose Service

When reading `compose.yaml`, examine the two fields **independently** yet in relation to each other:

| `entrypoint` in Compose | `command` in Compose | Behavior to understand |
|---|---|---|
| Omitted or `null` | Omitted or `null` | Uses image default ENTRYPOINT and CMD |
| Omitted or `null` | Non-empty string/list | Uses image default ENTRYPOINT, replaces CMD with Compose `command` |
| Non-empty string/list | Omitted or `null` | Uses Compose `entrypoint`; **image default CMD is ignored** |
| Non-empty string/list | Non-empty string/list | Uses Compose `entrypoint` combined with Compose `command` |
| `[]` or `''` | Omitted or `null` | Clears default entrypoint; image default CMD is also ignored when Compose `entrypoint` is non-null, so there may be no executable |
| `[]` or `''` | Non-empty string/list | Clears image ENTRYPOINT; uses Compose `command` as the main executable command |
| Omitted/`null` or set | `[]` or `''` | Clears default CMD and adds no arguments/command from `command`; whether it runs depends on the remaining entrypoint |

**Key point:** Per the Compose Specification, whenever `entrypoint` is configured to a **non-null** value, Compose ignores the image's default CMD. This rule applies both when overriding `entrypoint` with a specific string/list and when clearing it with `[]`/`''`. Writing `command: null` does not restore the image CMD if Compose `entrypoint` is set to a non-null value.

### 3.1. Omitting Fields vs. Setting `null`

```yaml
services:
  original:
    image: alpine:3.20

  explicit-default:
    image: alpine:3.20
    entrypoint: null
    command: null
```

Both services retain their respective defaults from the image. The first form is shorter; the second can be useful with Compose merge/override files to explicitly express reverting to defaults. When combining multiple files with `-f`, always check the final result using `docker compose config`.

### 3.2. Overriding CMD While Keeping ENTRYPOINT

```yaml
services:
  report:
    image: alpine:3.20
    command: ["/bin/echo", "Report executed"]
```

On this Alpine image, the result is directly visible because the image does not define a mandatory entrypoint. On another image with an entrypoint script, the new command is passed after that entrypoint. For example, an image with a database-initialization entrypoint may require specific parameters: do not assume passing an arbitrary command will always work.

### 3.3. Overriding ENTRYPOINT Without Specifying `command`

```yaml
services:
  probe:
    image: alpine:3.20
    entrypoint: ["/bin/echo", "ENTRYPOINT"]
```

Compose uses `/bin/echo` as the entrypoint and **does not automatically append Alpine's default CMD** (normally `/bin/sh`). The expected result is printing one line `ENTRYPOINT` and exiting. This case is great for verifying that an entrypoint override discards the image CMD.

### 3.4. Overriding Both

```yaml
services:
  probe:
    image: alpine:3.20
    entrypoint: ["/bin/echo", "PREFIX"]
    command: ["arg-1", "arg-2"]
```

With **exec-form lists**, the effective invocation is:

```text
/bin/echo PREFIX arg-1 arg-2
```

Here Compose completely decides the service's executable and arguments; the image's default CMD/ENTRYPOINT no longer participate.

### 3.5. `null`, `[]`, and `''` Are Not the Same

```yaml
services:
  keep-default:
    image: alpine:3.20
    command: null

  clear-command:
    image: alpine:3.20
    command: []

  clear-entrypoint:
    image: alpine:3.20
    entrypoint: []
```

- `command: null` = do not override image CMD (unless a non-null `entrypoint` config causes image CMD to be discarded).
- `command: []` or `command: ''` = override CMD to **empty**.
- `entrypoint: null` = keep image entrypoint.
- `entrypoint: []` or `entrypoint: ''` = override entrypoint to **empty**.

Do not use `[]` or `''` to "revert to default": they mean **clear**. If the final result has no valid executable, container creation/startup may fail with a missing-command error.

## 4. Checking the Real Image with `docker image inspect`

Not every image uses an ENTRYPOINT. Before modifying a service, read the metadata from the exact image/tag you intend to run:

```bash
docker pull alpine:3.20
docker image inspect --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' alpine:3.20
```

`docker pull` fetches the image if missing locally and updates the tag from the registry. `Entrypoint` and `Cmd` from `docker image inspect` show **the defaults stored in the image**, not Compose overrides.

For a typical Alpine image, you might see something like:

```text
Entrypoint=null Cmd=["/bin/sh"]
```

This is **illustrative** output for the image/tag mentioned; treat the `inspect` output on your own machine as the source of truth. Never assume a mutable tag like `latest` will always keep the same configuration.

Try inspecting another image that commonly defines an entrypoint:

```bash
docker pull nginx:alpine
docker image inspect --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' nginx:alpine
```

In many official Nginx images, you will see an entrypoint like `/docker-entrypoint.sh` and a CMD running `nginx` with flags keeping it in the foreground. That entrypoint script handles preparation steps before starting Nginx. Because images can be updated, **do not blindly copy guessed values from docs**; always inspect the exact image/tag/digest you are using.

### 4.1. Questions Before Overriding

Before adding `entrypoint` or `command` to a service, answer:

1. Does the image already have an ENTRYPOINT, and is it an executable or a script?
2. Is the image's CMD the main program or just arguments to the entrypoint?
3. If replacing `command`, will the existing entrypoint accept the new arguments?
4. If replacing `entrypoint`, what initialization steps from the image entrypoint must be preserved?
5. Does the command need a shell to handle `&&`, `|`, `$VAR`, redirection, or wildcards?
6. Should the new process stay running continuously so the service remains `running`, or is it designed to exit after a one-off job?

For self-built images, reading the Dockerfile adds context about **intent**. Still, metadata on the running image remains what you need to verify, because the image might have been built from a different commit/tag than the Dockerfile you are viewing.

## 5. Writing `command` and `entrypoint` in Compose

### 5.1. List Form: Explicit Executable and Argument Boundaries

```yaml
services:
  api:
    image: alpine:3.20
    command:
      - /bin/echo
      - "Hello from Compose"
      - "--mode=development"
```

The list has three elements: the executable and two arguments. `"Hello from Compose"` stays **a single argument**, not split on whitespace. This is the cleanest, easiest-to-verify option when shell features are unnecessary.

Equivalent inline form:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["/bin/echo", "Hello from Compose", "--mode=development"]
```

### 5.2. String Form Does Not Implicitly Invoke a Shell

Compose also supports strings:

```yaml
services:
  api:
    image: alpine:3.20
    command: /bin/echo Hello
```

**Do not assume** the string form automatically runs the command through `/bin/sh -c`. Per the Compose Specification, the shell-form of `command` **does not implicitly use the `SHELL` configured in the image** the way Dockerfile `CMD` does. Syntax such as `&&`, `|`, `>`, globs, and environment variable expansion must be explicitly passed to a shell if you want a shell to evaluate them.

Proper example for a sequence needing a shell:

```yaml
services:
  task:
    image: alpine:3.20
    command:
      - /bin/sh
      - -c
      - 'echo "Starting"; sleep 1; echo "Done"'
```

Here `/bin/sh` receives `-c` and executes the command string. The `;` is parsed by the **shell**, not executed by YAML or Compose. Use `&&` when the next command should run only if the previous one succeeds; use `;` to run sequentially regardless of exit code.

If an image is minimal and lacks `/bin/sh` (e.g., certain distroless images), shell commands will fail because the executable does not exist. In that case, invoke an existing binary directly or use an image suited for the task.

### 5.3. Using `entrypoint` When You Truly Need to Replace the Init Program

```yaml
services:
  test:
    image: alpine:3.20
    entrypoint: ["/bin/sh", "-c"]
    command:
      - 'echo "Test started"; exit 0'
```

This example works because `sh -c` takes **a single script string** right after `-c`. With `entrypoint: ["/bin/sh", "-c"]`, elements in `command` are no longer regular application arguments: the first element is the script, and subsequent elements (if any) are assigned by the shell to `$0`, `$1`, ... according to `sh -c` rules. So avoid splitting a command across multiple `command` items expecting the shell to join them into one script.

For standard applications, if you only want to change runtime flags, **prefer modifying `command`** and keeping the image entrypoint. Replace `entrypoint` when you explicitly intend to replace the startup executable/script.

## 6. Environment Variables and `$`: Compose vs. In-Container Shell

This is a subtle source of bugs: Compose can substitute `$VAR`/`${VAR}` while reading the YAML, before the container's shell ever runs. Meanwhile, `environment` supplies variables to the container process.

Suppose you want the **in-container shell** to print the value of `GREETING`:

```yaml
services:
  print-message:
    image: alpine:3.20
    environment:
      GREETING: "Hello from container"
    command:
      - /bin/sh
      - -c
      - 'printf "%s\n" "$$GREETING"'
```

Evaluation flow:

```text
YAML receives string:  printf "%s\n" "$$GREETING"
Compose processes $$:  printf "%s\n" "$GREETING"
Shell in container:    reads GREETING from environment
Output:                Hello from container
```

**Why `$$GREETING`?** The double `$$` tells Compose to preserve a literal `$` in the command passed to the container. The runtime shell then expands `$GREETING`. Single quotes **in YAML** are not enough to stop Compose interpolation.

Conversely, if you want **Compose itself to interpolate while reading the file**, use:

```yaml
services:
  print-message:
    image: alpine:3.20
    command:
      - /bin/echo
      - "${MESSAGE:-Hello default}"
```

`${MESSAGE:-...}` uses the default when the variable is unset or empty. The source can be the environment of the process invoking Compose, the project's `.env` file, or `--env-file` depending on invocation. A variable used solely for interpolation **does not automatically** appear inside the container unless passed via `environment`/`env_file` or another mechanism.

### 6.1. Do Not Mix Up Three Layers of Quoting

When looking at:

```yaml
command: ["/bin/sh", "-c", 'echo "Value: $$VALUE"']
```

distinguish:

- Outer single quotes `'...'` are **YAML quoting**, keeping internal double quotes and backslashes intact in the list item.
- `$$VALUE` is turned into `$VALUE` by **Compose**.
- Inner double quotes `"Value: $VALUE"` are processed by the **shell** after the container starts and prevent unwanted word splitting during variable expansion.

If a command contains `:` followed by whitespace, `#`, `$`, `\`, or multiline scripts, check both YAML syntax and the interpolation stage. `docker compose config` shows the resolved model, though it does not guarantee the runtime shell will succeed.

## 7. Practical Verification with a Compose Stack

This exercise uses the prebuilt `alpine:3.20` image, builds no custom image, and uses no persistent data. Create a dedicated directory, such as `compose-command-entrypoint-lab`, and a `compose.yaml` file:

```yaml
name: command-entrypoint-lab

services:
  image-default:
    image: alpine:3.20
    # No override: keeps Alpine's ENTRYPOINT and CMD.

  override-command:
    image: alpine:3.20
    command: ["/bin/echo", "CMD from Compose"]

  override-entrypoint:
    image: alpine:3.20
    entrypoint: ["/bin/echo", "ENTRYPOINT from Compose"]
    # No command: image default CMD is ignored.

  override-both:
    image: alpine:3.20
    entrypoint: ["/bin/echo", "PREFIX:"]
    command: ["compose-arg"]

  shell-variable:
    image: alpine:3.20
    environment:
      GREETING: "Hello from shell inside container"
    command:
      - /bin/sh
      - -c
      - 'printf "%s\n" "$$GREETING"'
```

### Step 1 — Inspect the Compose Model

```bash
docker compose config --quiet
docker compose config
docker compose config --services
```

- `docker compose config --quiet` validates YAML syntax and the Compose model.
- `docker compose config` prints the resolved model after Compose processing, useful for comparing `entrypoint`/`command` per service and verifying `$$GREETING` escaped interpolation.
- `docker compose config --services` should list the five services in the example.

`docker compose config` has not created containers yet and **cannot verify by itself** that the image contains the referenced executable or that the shell will succeed. If a real project contains interpolated secrets, do not post the full output of this command into tickets or public logs.

### Step 2 — Compare Image Defaults

```bash
docker compose pull
docker image inspect --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' alpine:3.20
```

Cross-check the returned values against the rules in section 3. Note that `docker image inspect` only reads the image; the Compose service `override-both` will have a different configuration once its container is created.

### Step 3 — Run Each Service as a One-Off Task

```bash
docker compose run --rm override-command
docker compose run --rm override-entrypoint
docker compose run --rm override-both
docker compose run --rm shell-variable
```

Expected output (ignoring image pull / network creation notices if any):

| Service | Expected output line | What it proves |
|---|---|---|
| `override-command` | `CMD from Compose` | Compose `command` replaces the image's CMD |
| `override-entrypoint` | `ENTRYPOINT from Compose` | Compose `entrypoint` replaces the image entrypoint and drops the image CMD |
| `override-both` | `PREFIX: compose-arg` | Compose `command` follows Compose `entrypoint` |
| `shell-variable` | `Hello from shell inside container` | `$$GREETING` was preserved for the shell to expand at runtime |

`docker compose run --rm` fits **run-and-exit** commands because it creates a one-off container and removes it upon exit. This is not how long-running API servers/workers should be run; those typically use `docker compose up -d` with healthchecks and logs.

The `image-default` service is omitted from those four commands because Alpine's default CMD normally opens `/bin/sh`, which can interact with the terminal depending on TTY/STDIN settings. Instead, inspect its image metadata as in Step 2.

### Step 4 — Inspect the Created Container Configuration

To check the **actual container configuration**, create—without starting—a container for `override-both`:

```bash
docker compose create override-both
docker compose ps -a
docker compose ps -a -q override-both
```

Take the ID returned by `docker compose ps -a -q override-both` and substitute it into:

```bash
docker inspect --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} Path={{json .Path}} Args={{json .Args}}' CONTAINER_ID
```

`Config.Entrypoint` and `Config.Cmd` reflect the **container** configuration after overrides; `Path` and `Args` show the executable and arguments synthesized by Docker. Displayed fields or normalization may vary across Docker versions; focus on whether the effective values match the expected `entrypoint`/`command`.

### Step 5 — Clean Up Lab Resources

```bash
docker compose down
```

This stops/removes project containers and Compose-managed networks. Pulled images may remain cached. Do not habitually pass `--volumes` when applying the same cleanup habit to stacks with PostgreSQL or persistent data.

## 8. Real-World Scenarios: API, Worker, Migration, and Tests

One application image can bundle the same code and dependencies to run multiple roles. Illustrative example for an image **built by your team** that provides the `node` executable and corresponding application files:

```yaml
services:
  api:
    image: example/app:1.0
    command: ["node", "server.js"]
    ports:
      - "127.0.0.1:8080:8080"

  worker:
    image: example/app:1.0
    command: ["node", "worker.js"]

  migrate:
    image: example/app:1.0
    command: ["node", "migrate.js"]
    profiles: ["tools"]
```

The image `example/app:1.0` is only an **illustrative name**. This example assumes the image either has no ENTRYPOINT blocking Node commands or has an entrypoint designed to forward arguments properly. **Before applying**, inspect the image and test each command; never assume every Node image accepts this invocation.

Here:

- `api` runs continuously to serve HTTP requests; healthchecks and proper dependency wiring should be added alongside it.
- `worker` runs a background process and usually needs stop signals to finish in-flight jobs safely.
- `migrate` is a task that exits when complete; it can be invoked explicitly via `docker compose run --rm migrate`. The `tools` profile prevents it from starting with the default stack unless selected.

If an image has an entrypoint like `/app/docker-entrypoint.sh` to set environment variables, file permissions, or secrets, overriding `command` usually preserves that preparation sequence, whereas overriding `entrypoint` may skip it. Read the script design and check whether it uses `exec "$@"` to forward the command.

**Relationship to dependencies and healthchecks:** `depends_on` can order startup or wait for a dependency to satisfy a condition like `service_healthy`, but it **does not turn a broken command into a working one**. Overriding an API command with a short-lived command that exits immediately will put the container into `exited`, preventing healthchecks and dependent services from working as expected.

## 9. Entrypoint Scripts, PID 1, and Stop Signals

### 9.1. Entrypoint Scripts Need to Forward to the Main Process

An image built by your team might use a script like:

```sh
#!/bin/sh
set -eu

echo "Preparing environment..."
# Perform required initialization steps here.

exec "$@"
```

`$@` represents the arguments received by the entrypoint (usually from image CMD or Compose `command`). `exec` replaces the current shell with the application process so the main process receives Docker signals more directly. On Linux, Docker sends stop signals to PID 1 in the container; if a script does not forward signals, the application may fail to shut down cleanly.

To use a script as an entrypoint, the file must exist in the image or be mounted at the right path, have a valid shebang, and have executable permissions when invoked directly. Scripts edited on Windows may also suffer from CRLF line endings, causing Linux to report `no such file or directory` even though the file visibly exists.

### 9.2. When to Use a Shell vs. Calling an Executable Directly

| Need | Usually suitable approach | Reason |
|---|---|---|
| Run main app with clear flags | `command: ["node", "server.js"]` or similar | Explicit executable/argv, easy to read, no extra shell |
| Run multiple conditional commands | `command: ["/bin/sh", "-c", "prepare && exec server"]` | Shell evaluates `&&`; `exec` hands control to main program |
| Image has a standard entrypoint script | Override only `command` if the script supports it | Preserves initialization steps and default logic |
| Run one-off migration/test | Separate service/job and `docker compose run --rm` | One-shot lifecycle, easy to capture exit code |
| Environment has no shell | Call binary directly with a list | Avoids depending on nonexistent `/bin/sh` |

If an image already uses an init process like `tini` or `dumb-init` as its entrypoint, overriding `entrypoint` can also accidentally remove zombie reaping and signal handling. Docker Compose provides `init: true` when an init process is needed, though exact behavior should still be verified in your target environment.

### 9.3. Signs That a Command Has Exited

A container exiting is not always an error. For `echo`, `npm test`, `migrate`, or backup scripts, exiting with code `0` may mean **success**. For an API or queue worker, exiting prematurely usually warrants investigation.

```bash
docker compose ps -a
docker compose logs --tail=100 api
```

Also run `docker inspect` on the container to inspect `State.ExitCode`, `State.OOMKilled`, and the startup configuration. Only enable `restart` on long-running services once you understand the failure cause; if a command intentionally exits immediately, an unsuitable restart policy can create a restart loop.

## 10. Three Easily Confused Compose Commands When Testing Commands

| Command | Purpose | Effect on startup configuration |
|---|---|---|
| `docker compose up [SERVICE]` | Create/start service in the stack | Uses combined `entrypoint` + `command` from the Compose model |
| `docker compose run --rm SERVICE [COMMAND] [ARGS...]` | Run a one-off container for a service | If `COMMAND` is given after the service name, overrides `command` for **that run only**; still uses service entrypoint unless `--entrypoint` is passed |
| `docker compose exec SERVICE COMMAND [ARGS...]` | Execute a program **inside a running container** | Does not alter the existing container's startup entrypoint/command |

Example of temporarily probing an image without editing the Compose file:

```bash
docker compose run --rm --entrypoint /bin/echo override-both "Temporary command"
```

In this run, `--entrypoint` replaces the entrypoint for the one-off container, while the arguments after the service name become the command for that invocation. Other `docker compose run` calls and `compose.yaml` remain unchanged.

**Note on shell quoting in the terminal:** PowerShell, Bash, and other shells each have their own quoting rules. Putting complex command strings into an explicit list in `compose.yaml` reduces escaping mistakes across operating systems.

## 11. Troubleshooting by Symptom

| Symptom | Possible cause | How to verify/fix |
|---|---|---|
| `exec: "foo": executable file not found in $PATH` | `command`/`entrypoint` calls a program missing from the image or wrong `PATH` | Inspect image, try absolute path, and confirm the executable actually exists |
| `/bin/sh: not found` | Minimal image contains no shell | Use exec-form calling an available binary, or use an image suited to the task |
| `permission denied` on script startup | Script lacks execute permission, wrong mount permissions, or container user lacks access | Check `USER`, file permissions in image, and shebang |
| `no such file or directory` even though script is in image | Wrong path, script shadowed by mount, missing shebang interpreter, or CRLF line endings | Check file, line endings, shebang, and container filesystem |
| Container exits immediately after `up -d` | Command is a short job, wrong args, or app error | `docker compose ps -a`, `docker compose logs`, `State.ExitCode` |
| Changed `command` but image still runs old script | Image has an ENTRYPOINT; Compose `command` is only arguments to it | `docker image inspect` and `docker inspect`, read entrypoint logic |
| Changed `entrypoint` and app no longer initializes config/migrations | Bypassed default init entrypoint and image CMD | Identify required init steps to keep; consider changing only `command` |
| `&&` prints as literal text or fails to chain two commands | Shell was not invoked explicitly | Use `["/bin/sh", "-c", "cmd1 && cmd2"]` if the image has a shell |
| `$VAR` is empty or replaced before container starts | Compose interpolated before runtime, or variable source differs from expectation | Use `$$VAR` for runtime shell; inspect `docker compose config` and `environment` |
| Healthcheck stays `unhealthy` after command change | New command does not open the port or initialize the checked service | Inspect effective command, port/container logs, and healthcheck definition |
| API does not stop cleanly on `compose down` | Shell wrapper fails to `exec`/forward signals; main process does not handle SIGTERM | Use exec-form or script with `exec "$@"`, check app shutdown handling |

### Repeatable Diagnostic Workflow

```text
1. docker compose config --quiet
         |
         +-- Error? --> Fix YAML, schema, or interpolation.
         |
         v
2. docker image inspect <image> (Config.Entrypoint / Config.Cmd)
         |
         v
3. docker compose config (entrypoint / command after Compose)
         |
         v
4. docker compose create <service>
         |
         v
5. docker inspect <container> (Config.Entrypoint / Config.Cmd / Path / Args)
         |
         v
6. docker compose up / run, check ps -a, logs, and exit code
```

If step 5 is correct but step 6 fails, the cause has usually shifted to **runtime**: missing executable, file permissions, shell/script issues, unready dependencies, environment variables, data, or application bugs. Do not randomly tweak YAML before reading the error output.

## 12. Pre-Deployment Checklist

- [ ] Inspected the exact image/tag/digest to know its default ENTRYPOINT and CMD.
- [ ] Determined whether to **replace CMD** or **replace the executable/entrypoint**; understand the effects of `null`, `[]`, and `''`.
- [ ] Chosen explicit list-form for executables and arguments; used a shell only when truly needed.
- [ ] Distinguished Compose-time interpolation from in-container shell environment variables.
- [ ] If the image has an init script, checked argument passing, shebang, execute permission, and `exec "$@"`/signal forwarding.
- [ ] `docker compose config --quiet` succeeds; `docker compose config` shows the expected model.
- [ ] For important changes, inspected the created container config and tested output/exit code.
- [ ] For long-running services, reviewed healthchecks, restart policy, dependencies, and clean shutdown.
- [ ] After testing, cleaned up containers/networks properly without accidentally deleting data volumes.

**Self-Check Questions**

1. An image has `ENTRYPOINT ["/bin/echo"]` and `CMD ["old"]`. If Compose only sets `command: ["new"]`, what string is printed?
2. If Compose declares `entrypoint: ["/bin/echo"]` and `command: null`, is the image's default CMD still appended?
3. Why is `entrypoint: []` different from `entrypoint: null`?
4. Why does `command: "echo one && echo two"` not guarantee running two commands through a shell?
5. How can the shell inside a container receive `$GREETING` instead of Compose interpolating it prematurely?
6. What is the lifecycle difference between `docker compose run --rm migrate` and `docker compose up -d api`?
7. Why might initialization steps stop running after overriding `entrypoint` on a PostgreSQL/Nginx or custom-built image?

## Official References

- [Compose Specification — Services: command](https://docs.docker.com/reference/compose-file/services/#command)
- [Compose Specification — Services: entrypoint](https://docs.docker.com/reference/compose-file/services/#entrypoint)
- [Dockerfile reference — CMD](https://docs.docker.com/reference/dockerfile/#cmd)
- [Dockerfile reference — ENTRYPOINT](https://docs.docker.com/reference/dockerfile/#entrypoint)
- [Docker Compose — Interpolation](https://docs.docker.com/reference/compose-file/interpolation/)
- [Docker CLI — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Compose CLI — run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Compose CLI — exec](https://docs.docker.com/reference/cli/docker/compose/exec/)

**Key takeaway:** Read **image defaults** with `docker image inspect`, read **resolved Compose values** with `docker compose config`, and read the **created container configuration** with `docker inspect`. These three viewpoints pinpoint the exact command and entrypoint Docker will use before you investigate logs, healthchecks, or inter-service dependencies.
