# How Entrypoints and Startup Commands Affect Scripts

This lesson belongs to the **Images and services** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides you through designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

A job can use the right image and still fail to run its script as expected. The cause often lies in how the image starts up: Docker `ENTRYPOINT`, `CMD`, default shell, working directory, or default user. GitLab Runner needs to pass the script it generates into the job's environment. If the image's startup program does not accept that command, the job can stop before reaching the first script line. For service containers, the entrypoint and command also determine which service starts and whether it becomes available to the job.

After this lesson, you will be able to:

- Distinguish the roles of `ENTRYPOINT` and `CMD` in a Docker image.
- Explain how the Docker executor starts an image and passes the job's script into the container.
- Override an image's entrypoint using the `image` configuration in `.gitlab-ci.yml`.
- Distinguish a job container's entrypoint from a service container's entrypoint and command.
- Recognize the effects of default shell, `WORKDIR`, `USER`, and environment variables on scripts.
- Diagnose jobs that fail to start, lack a shell, have wrong permissions, or depend on unready services.

## 1. An image is an environment with its own startup behavior

A container image does not just hold the programs a job needs. It also carries metadata that determines how the container starts, including:

- **ENTRYPOINT:** the main program launched when the container starts.
- **CMD:** the default command or default arguments for `ENTRYPOINT` when no other command is provided.
- **WORKDIR:** the default working directory for the process inside the container.
- **USER:** the default user running the process.
- **ENV:** default environment variables set inside the image.

These settings are defined in the Dockerfile and become part of the image. When a job uses an image, the Runner creates an environment from it. Consequently, an image designed to run an application such as a web server may not be suitable for running CI scripts if its entrypoint simply starts the server and does not accept commands from the Runner.

Example Dockerfile:

~~~dockerfile
FROM alpine:3.20

WORKDIR /workspace
ENV APP_MODE=ci
COPY ci-entrypoint.sh /usr/local/bin/ci-entrypoint
RUN chmod +x /usr/local/bin/ci-entrypoint
USER root

ENTRYPOINT ["/usr/local/bin/ci-entrypoint"]
CMD ["/bin/sh"]
~~~

In this example:

- `WORKDIR` sets the default working directory to `/workspace`.
- `APP_MODE` has a default value of `ci`.
- `USER` selects the `root` account for the process.
- `ENTRYPOINT` specifies the startup program for the container.
- `CMD` provides the default command if the runtime does not pass another command.

In real CI environments, prefer a non-privileged account if the workload allows it, while ensuring the working directory and write permissions match what the Runner expects.

## 2. Distinguishing ENTRYPOINT and CMD

`ENTRYPOINT` defines the primary executable of the container. `CMD` supplies the default command or default arguments to that executable. When the runtime passes a new command, the default `CMD` can be replaced; `ENTRYPOINT` is usually preserved unless the runtime configuration overrides it.

Two common forms in a Dockerfile:

~~~dockerfile
# Exec form: the program is invoked directly
ENTRYPOINT ["/usr/local/bin/ci-entrypoint"]
CMD ["--mode", "ci"]
~~~

~~~dockerfile
# Shell form: the command runs through the image's default shell
ENTRYPOINT /usr/local/bin/ci-entrypoint
~~~

For CI images, exec form is usually easier to control. It avoids an unintended intermediate shell layer and lets the process receive stop signals more directly. Shell form runs the command via `/bin/sh -c`; in this form, Docker does not forward `CMD` arguments or runtime commands the way exec form does. As a result, a shell-form `ENTRYPOINT` can ignore commands passed by the Runner. Shell form can also cause the process to run as a child of the shell, affecting signal handling and cleanup when the container exits.

Consider an image with:

~~~dockerfile
ENTRYPOINT ["/usr/local/bin/ci-entrypoint"]
CMD ["serve"]
~~~

When running the application normally, the container might start `ci-entrypoint` with the `serve` argument. In a CI job, the Runner provides a command to execute the script. If the entrypoint is not designed to accept and forward commands supplied by the Runner, it may keep running the application, misinterpret the arguments, or exit with an error. In that case, the job's script will not execute as expected.

Key point: `ENTRYPOINT` is not a GitLab `script` field. `ENTRYPOINT` is the image's startup behavior. The Runner remains responsible for preparing and running CI commands in the environment created by the executor.

## 3. How does the Docker executor pass a job's script into an image?

With the Docker executor, the Runner creates a container from the image selected for the job, then prepares the shell and script to execute inside the container. A job image needs a shell compatible with the Runner's configuration, typically `sh` or `bash` on Linux. If the image has an `ENTRYPOINT`, the entrypoint must be compatible with how the Runner launches the shell and job commands, or it must be overridden.

Example job using a tool image:

~~~yaml
build_app:
  stage: build
  image: node:22
  script:
    - node --version
    - npm ci
    - npm run build
~~~

The `node:22` image has the Node.js environment and a suitable shell to run these commands. The Runner starts the container, brings the source code into the workspace, and executes the script. If an image is customized with its own entrypoint, verify whether that entrypoint allows the Runner to launch a shell.

### Overriding ENTRYPOINT with `image:entrypoint`

GitLab supports setting an image entrypoint directly in the job configuration. With the Docker executor, an array containing an empty string clears the entrypoint declared by the image:

~~~yaml
build_with_custom_image:
  stage: build
  image:
    name: registry.example.com/ci/build-tools:1.4
    entrypoint: [""]
  script:
    - ./ci/build.sh
    - ./ci/package.sh
~~~

In this example, the Runner uses the `build-tools:1.4` image but bypasses the image's default `ENTRYPOINT`. The Runner can launch a shell to execute the script according to the Docker executor mechanism. The image must still contain a compatible shell; clearing the entrypoint cannot add a shell if the image does not have one.

Only override an entrypoint when you understand the image's startup behavior. If the entrypoint performs required initialization—such as generating certificates, preparing directory permissions, or waiting for resources—clearing it can leave the environment misconfigured. In that case, update the entrypoint so it supports CI commands or build a dedicated image for the pipeline.

### Keeping the entrypoint while forwarding commands

If you need to keep initialization steps, design the entrypoint to complete setup and then hand control over to the command passed by the Runner. A simple shell entrypoint can look like this:

~~~sh
#!/bin/sh
set -eu

if [ -x /usr/local/bin/prepare-ci ]; then
  /usr/local/bin/prepare-ci
fi

exec "$@"
~~~

The `exec "$@"` command replaces the entrypoint process with the received command. Thus, after preparation, the shell and script requested by the Runner can proceed. If an entrypoint ignores arguments, runs a daemon in the foreground, or fails to forward commands, the job can hang or exit before the script begins.

An entrypoint should be short, safe to run repeatedly, return a clear exit code when initialization fails, and never print secrets. Do not run long builds or tests inside the entrypoint; put that work in `before_script` or `script` so job status and logs accurately reflect execution steps.

## 4. How Shell, WORKDIR, USER, and ENV affect scripts

Even when the entrypoint does not get in the way, other image metadata can still cause scripts to behave differently than expected.

| Image setting | Effect on job | Common error symptoms |
|---|---|---|
| Available shell | The Runner needs a compatible shell to execute scripts. | `sh` or `bash` not found; job fails to start. |
| WORKDIR | Determines the initial working directory of the process. | Commands using relative paths cannot find files. |
| USER | Determines default permissions when running commands. | `Permission denied` when installing dependencies, writing cache, or creating artifacts. |
| ENV | Provides default environment variables for processes in the container. | Script uses the wrong default endpoint, mode, or path. |
| ENTRYPOINT | Determines the startup program and how commands are received. | Script does not run, container exits, or job hangs. |
| CMD | Provides the default command/arguments when no runtime command overrides it. | Image runs an unintended default mode when used outside CI. |

### Shell must be compatible

A minimal image might contain only a compiled application without a shell. `scratch`-based images or some distroless images usually cannot run shell scripts in the normal way. In such cases, pick a CI image that has a shell, build a dedicated image containing the required tools and shell, or design an execution approach compatible with your executor and Runner.

Do not assume every Linux image has `bash`. Many small images only include `/bin/sh`. If your script uses Bash-specific syntax, ensure Bash is installed in the image and the Runner is configured to use Bash; otherwise, write POSIX `sh`-compatible scripts.

### WORKDIR and relative paths

The Runner prepares the project workspace inside the container and may set the job's working directory according to the executor configuration. `WORKDIR` in the image is the image's default, but you should not assume it is always the final directory when the script starts because the Runner can specify its own working directory. To avoid depending on the default directory, check `pwd` and the workspace layout when debugging. Consistently use paths relative to the repository.

### USER and write permissions

An image may declare `USER` as a non-root account. This is usually good for security, but that account needs proper permissions to read source code, install dependencies into allowed locations, and create artifact files. Do not switch to `root` just to hide a permission error; adjust the owner, group, or required writable paths instead.

### ENV and CI/CD variables

`ENV` in an image provides default values. GitLab Runner also passes CI/CD variables into the job. When the same variable name appears at multiple levels, the outcome follows GitLab's variable precedence rules and execution environment behavior. Avoid setting image defaults for variables that control release environments or credentials. Sensitive values should be managed with CI/CD variables or a secret provider.

## 5. Entrypoint and command of service containers

Job images and service images play different roles:

- **Job image** provides the environment where the job's script runs.
- **Service image** runs an auxiliary service, such as PostgreSQL, Redis, or a mock API for testing.

A service container does not receive the job's script. It must start the service process and keep running so the job can connect to it. If a service's entrypoint or command exits immediately, the job will not have a service to use.

Example:

~~~yaml
integration_test:
  stage: test
  image: postgres:16
  services:
    - name: postgres:16
      alias: db
      command: ["postgres", "-c", "max_connections=100"]
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app
    POSTGRES_PASSWORD: test-only-password
    DB_HOST: db
  script:
    - pg_isready -h "$DB_HOST" -p 5432
    - ./run-integration-tests.sh
~~~

In this example, the service starts PostgreSQL with additional configuration parameters. The job image is also `postgres:16` so that `pg_isready` is available to illustrate checking the service. For a real application, you can use a dedicated image containing the appropriate test runner and client tools.

GitLab Runner has a mechanism to check a service container after startup, but a running container does not guarantee the application inside is ready to accept connections. Check readiness with an appropriate client or health check before running tests. If you need to override a service's startup program, you can specify `entrypoint` in the service declaration on supported executors:

~~~yaml
services:
  - name: registry.example.com/ci/test-db:16
    alias: db
    entrypoint: ["/usr/local/bin/start-test-db"]
    command: ["--listen-address=0.0.0.0"]
~~~

`entrypoint` specifies the startup program for the service; `command` supplies the command or arguments passed to that program. Verify syntax and support in the GitLab Runner/executor version you use. Do not use service configuration to replace the job's `script`.

## 6. `before_script` is not `ENTRYPOINT`

These two mechanisms can both perform setup work, but they operate at different layers:

| Mechanism | Who executes it? | Timing | Purpose |
|---|---|---|---|
| ENTRYPOINT | Container runtime launches the program in the image | When the container starts | Prepare the process or environment before the main command runs |
| before_script | GitLab Runner runs it in the job's shell | After the job environment is prepared | Perform job-specific preparation steps |
| script | GitLab Runner runs it in the job's shell | Main work phase | Build, test, package, or deploy |
| after_script | GitLab Runner runs it in a separate shell for this step | After `script` in the job lifecycle | Clean up or collect additional information |

Example:

~~~yaml
build_app:
  image:
    name: registry.example.com/ci/node:22
    entrypoint: [""]
  before_script:
    - node --version
    - npm ci
  script:
    - npm run build
~~~

Here, the Runner clears the image's default entrypoint and then launches a shell. `before_script` installs dependencies before the main work; `script` performs the build. If you put `npm ci` inside `ENTRYPOINT`, the installation step becomes tied to the container lifecycle and harder to observe, reuse, or control per job.

Do not use `ENTRYPOINT` to replace pipeline conditions such as `rules`, `needs`, or `when`. Those conditions are evaluated by GitLab before the Runner creates the execution environment.

## 7. Common errors and how to diagnose them

| Symptom | Possible cause | Resolution |
|---|---|---|
| Job cannot run a shell or reports `sh`/`bash` not found. | The image does not contain the shell the Runner needs. | Choose a CI image with a shell or build a dedicated image. |
| Container exits immediately; script never appears in logs. | `ENTRYPOINT` runs an app and exits, or does not accept commands passed by the Runner. | Check the Dockerfile; override using `image:entrypoint` or update the entrypoint to forward via `exec "$@"`. |
| Job hangs before the first command. | `ENTRYPOINT` runs a foreground process, waits on a signal, or does not forward to a shell. | Inspect prepare logs, test overriding the entrypoint in a test job, and check the main process. |
| Relative-path command reports file not found. | `WORKDIR` or workspace is not as expected. | Print `pwd`, inspect the directory structure, and use appropriate paths. |
| Command writing artifacts or cache reports `Permission denied`. | The image's `USER` lacks write permission to the workspace or target directory. | Check UID/GID, owner, and directory permissions; grant minimum required permissions. |
| Script uses the wrong mode or endpoint. | `ENV` in the image supplies an unsuitable default or conflicts with CI/CD variables. | Inspect variables passed into the job and set explicit values at the proper level. |
| Service container runs but tests cannot connect. | Service is not ready, wrong alias/port, or wrong startup command. | Check service logs, alias, port, and readiness before running tests. |
| Service exits right after starting. | `ENTRYPOINT`/command finishes, or a daemon backgrounds itself and PID 1 exits. | Configure the service to run in the foreground and inspect the PID 1 process. |

When investigating, determine whether the error occurs during container creation, entrypoint startup, shell launch, script execution, or service startup. Do not read only the last error line; the prepare logs and messages right before the first command usually show how far the container got during startup.

## 8. Checklist for validating a CI image

Before introducing a new image into a pipeline:

1. **Inspect image metadata:** check `ENTRYPOINT`, `CMD`, `WORKDIR`, `USER`, `ENV`, and available shells.
2. **Verify how the Runner uses the image:** identify the executor and shell the Runner uses; do not infer the executor from a tag or image name.
3. **Run a small test job:** print the shell and required tool versions, and verify the first script command actually executes.
4. **Test the entrypoint:** if the image has a custom entrypoint, confirm it accepts Runner commands or configure an intentional override.
5. **Check permissions:** create a file in the workspace and verify the job can read/write within the expected scope.
6. **Test services separately:** check entrypoint, command, port, and readiness for each service container.
7. **Pin image versions:** use explicit version tags or digests when environment reproducibility is required; avoid relying on the floating `latest` tag.
8. **Read the full log:** distinguish image startup failures from failures inside `before_script` or `script`.

Example image inspection job:

~~~yaml
inspect_ci_image:
  stage: validate
  image:
    name: registry.example.com/ci/build-tools:1.4
    entrypoint: [""]
  script:
    - echo "Shell and toolchain check"
    - pwd
    - id
    - command -v sh
    - command -v bash || true
    - git --version
    - touch image-write-check.tmp
    - test -f image-write-check.tmp
~~~

This is an illustrative diagnostic job. The `command -v` commands confirm that the shell and tools are in `PATH`; `touch` and `test` confirm that the workspace is writable. Remove the test file afterward if the job continues using that workspace.

## 9. Self-check

**Scenario 1:** An image has an `ENTRYPOINT` that launches a web server in the foreground. When using that image for a CI job, the script never starts. What should you check?

Answer: check whether `ENTRYPOINT` accepts the shell command passed by the Runner. If the image does not need that initialization step in CI, you can override the entrypoint with `image:entrypoint: [""]` in the job. If initialization must be kept, update the entrypoint to finish setup and then `exec` the received command.

**Scenario 2:** You put `CMD ["serve"]` in the Dockerfile. When the Runner runs a job, can you assume the container will always run the `serve` command?

Answer: no. `CMD` is the default command or arguments and can be replaced by the command supplied by the runtime. The Runner needs to run the CI script, so do not rely on `CMD` to execute the main work of the job.

**Scenario 3:** An image sets `USER app` and the script cannot create artifacts. What is a likely cause?

Answer: the `app` account does not have write permissions to the workspace or output directory. Check the UID/GID, owner, and directory permissions; grant only the necessary permissions rather than defaulting to running the entire job as `root`.

**Scenario 4:** A PostgreSQL service container is up, but tests report `connection refused`. Does that prove the image is wrong?

Answer: not yet. The container may be running while PostgreSQL is not ready yet, not listening on the right port, or misconfigured via its command/entrypoint. Check service logs, hostname alias, port, and readiness before drawing a conclusion.

**Scenario 5:** Why is `before_script` usually a better fit for job-specific dependency installation?

Answer: `before_script` runs in the job's shell context, is captured in job logs, and can vary per job. `ENTRYPOINT` belongs to the image, runs when the container starts, and is typically used for common setup needed before the Runner executes the script.

By understanding `ENTRYPOINT`, `CMD`, and default image settings, you can choose or build images compatible with GitLab Runner. A job container must properly hand control to the shell and script; a service container must keep the service process running and ready to accept connections. Distinguishing these two startup flows helps prevent errors before scripts start and keeps pipelines running reliably.
