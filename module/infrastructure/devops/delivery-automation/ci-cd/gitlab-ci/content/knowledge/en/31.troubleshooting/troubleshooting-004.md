# Command Works Locally but Fails in the CI Executor

In the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, pipelines are organized using jobs, stages, rules, and runners to automate building, testing, packaging, and deploying. A common issue is a command succeeding on a developer's machine yet failing when GitLab Runner executes the job. The cause usually lies in differences between the two environments: operating system, shell, image, tool versions, access permissions, environment variables, network, or resources.

This lesson guides you through identifying the exact environment that ran the job, collecting evidence safely, reproducing the failure under conditions close to the executor, and fixing the pipeline so results remain consistent between local machines and CI.

## 1. Understanding Why the Same Command Produces Different Results

A local machine and a CI executor do not necessarily share the same execution conditions. On a local machine, a command might rely on pre-installed tools, shell configuration in a profile, configuration files outside the repository, or previously cached credentials. CI jobs typically run in a freshly created environment, with a working directory, user account, environment variables, and resource limits determined by the runner.

Before looking for the root cause, identify the executor type:

| Executor | Execution environment | What to check |
| --- | --- | --- |
| Shell | Commands run directly on the host running GitLab Runner | Runner OS, configured shell, `PATH`, service account running the runner, and tools installed on the host |
| Docker | Job runs inside a container created from an image | Image and image version, entrypoint, container user, mounts, network, and service containers |
| Kubernetes | Job runs inside a pod on Kubernetes | Container image, pod configuration, service account, security context, DNS, network policies, resource requests/limits, and volumes |

With the Docker or Kubernetes executor, the `image` key in `.gitlab-ci.yml` determines the job's container environment. With the Shell executor, the `image` key does not change the command execution environment; the job uses the shell and tools on the runner host. Therefore, simply adding `image` to YAML will not fix a missing-tool error on a Shell runner.

A pipeline can also fail before reaching the command under investigation. Distinguish these situations:

- Job has not been picked up by a runner: check runner status, tags, rules, concurrency limits, and job eligibility.
- Job fails during environment preparation: check image pulling, pod/container creation, source checkout, volume mounts, and registry connectivity.
- Job has started `script` and a command returns a non-zero exit code: focus on the failing command, its inputs, and its environment.
- Command finishes yet a later step fails: check artifacts, cache, output paths, permissions, and dependencies between jobs.

Identifying the right phase prevents editing source code when the actual error lies in runner configuration or job initialization.

## 2. Reading Logs and Pinpointing the Failure Point

Open the job log in the pipeline and find the first command showing failure. Record the job name, stage, runner, executor if known, command line, error message, and exit code. Do not rely solely on the last line of the log: a cleanup step or summary message may appear after the initial cause.

Common error messages and investigation directions:

| Symptom | Possibilities to check |
| --- | --- |
| `command not found` | Tool not installed, different `PATH`, or command exists only in a local shell profile |
| `Permission denied` | File missing execute permission, different job user, incompatible directory or volume permissions |
| `No such file or directory` | Wrong working directory, filename case mismatch, file not checked out, or path specific to a local machine |
| `bad interpreter` or `^M` characters | Invalid shebang, shell missing from image, or script uses CRLF line endings |
| `Connection refused`, timeout, or name resolution error | Service not ready, wrong hostname/port, DNS, proxy, firewall, or network policy |
| Error appears on only one runner | Differences in image, CPU architecture, runner config, tool versions, permissions, or resources |
| Individual steps succeed yet pipeline fails | Job runs in a clean environment, missing artifacts, relies on state from a previous job, or different execution order |

If the log lacks enough information, add a brief diagnostic step to the failing job or create a diagnostic job using the same runner tags and image. Print only necessary information; do not print all environment variables because they may contain tokens, passwords, or sensitive data.

Minimal diagnostic job example:

```yaml
diagnose_executor:
  stage: test
  image: alpine:3.21
  script:
    - set -eu
    - printf 'Runner: %s\n' "${CI_RUNNER_DESCRIPTION:-unknown}"
    - printf 'Runner architecture: %s\n' "${CI_RUNNER_EXECUTABLE_ARCH:-unknown}"
    - printf 'Project directory: %s\n' "${CI_PROJECT_DIR:-unknown}"
    - printf 'Shell: %s\n' "${SHELL:-unknown}"
    - printf 'PATH: %s\n' "$PATH"
    - pwd
    - id
    - uname -a
    - cat /etc/os-release
    - command -v git || true
    - command -v bash || true
    - command -v node || true
```

Replace `image` and the tool list with the image and toolchain the actual job uses. The example above only illustrates how to collect information; it does not imply an Alpine environment matches the project's build environment. If using the Shell executor, omit `image` and run the diagnostic commands on the runner host. You can set `allow_failure: true` on a standalone diagnostic job if its sole purpose is gathering information.

Never write secret values into logs. When verifying a CI variable, check only whether it exists or print a non-sensitive value specifically designed for diagnostics. For credentials, check scope, protected status, environment scope, and access permissions rather than printing values.

## 3. Comparing Environments Systematically

Compare the local machine and the CI environment category by category. Record findings in an issue or investigation log to avoid changing multiple factors at once.

### Operating system, image, and architecture

Check OS, CPU architecture, and image. A program may run on Windows yet fail on Linux due to differences in paths, file permissions, or system utilities. An image with the same tag can also be updated over time; for pipelines requiring strict reproducibility, pin versions and consider referencing images by digest.

### Shell and command invocation

The local shell might be Bash, Zsh, PowerShell, or another shell; the runner might use Bash, `sh`, or PowerShell depending on configuration. Syntax such as `source`, `[[ ... ]]`, array handling, or `pipefail` is not supported identically across shells. Write scripts for the chosen shell and explicitly declare the interpreter with an appropriate shebang. Avoid relying on aliases, functions, or variables loaded from interactive profiles.

In POSIX `sh` scripts, you can use `.` instead of `source` to load files. If Bash-specific features are needed, ensure Bash is present in the image and invoke the script explicitly with Bash.

### Runtime and dependency versions

Check runtime, package manager, compiler, CLI, and dependency versions. A package already present on a local machine may not be installed in the CI image. An unpinned dependency can also resolve to different versions across two runs.

Use the ecosystem's lockfile, install dependencies in the job, or include the required toolchain in a shared image. Avoid relying on global installation directories on a local machine. If the pipeline needs to download dependencies, check registries, proxies, certificates, and network access as well.

### Working directory, files, and permissions

GitLab Runner provides the `CI_PROJECT_DIR` variable for the project checkout directory. Use this variable or relative paths from the project directory instead of absolute paths that exist only on a local machine.

Linux typically treats filenames as case-sensitive. `Build.sh` and `build.sh` are two different names on a Linux runner even if a local machine ignores case. Check committed files, execute permissions, and line endings. If a job invokes `./ci/test.sh`, the script needs execute permission; you can record this permission in Git with `git update-index --chmod=+x ci/test.sh`. For shell scripts, enforce line endings in `.gitattributes`, for example:

```gitattributes
*.sh text eol=lf
```

### Environment variables and credentials

Variables declared in a local terminal do not automatically appear in CI jobs. Verify variable names, environment scope, protected branch/tag conditions, and permissions of the running pipeline. Check whether variables are empty before use; failing early helps distinguish missing configuration from application errors.

Do not store secrets directly in `.gitlab-ci.yml`, the repository, or logs. Use CI/CD variables or a secrets manager suited to the deployment system, restricting their permissions and scope.

### Network, services, and input data

A job inside a container does not necessarily reach services via `localhost` like a local machine. With the Docker executor, service containers are typically reached via hostnames or aliases provided by GitLab CI; `localhost` inside the job points to the job container itself. Check aliases, ports, DNS, and service startup time. A connectivity check running too early can fail even though the service becomes ready shortly afterward.

Also check input data, submodules, Git LFS, files generated in previous steps, and environment configuration. A file existing on a local machine might be uncommitted or not downloaded into the job.

### Cache, artifacts, and state between jobs

Each job may run in a different container, pod, or runner. Do not assume files created in a previous job will automatically exist in a subsequent job. Use artifacts to pass required outputs between jobs; use cache for reproducible data to speed up runs. Caches can be refreshed or unavailable, so jobs must still succeed when the cache is empty.

Check `paths`, artifact expiration, `needs`, and artifact download configuration. If a test job requires build output, declare dependencies and pass artifacts explicitly rather than relying on an accidentally shared working directory.

### Resources and time

Runners can be constrained by CPU, RAM, disk space, or execution time. A task that runs on a powerful local machine may hit OOM, timeout, or out-of-disk errors in CI. Look for signs of processes killed by the OS, check runner/pod limits, and optimize the task before raising resource limits.

## 4. Reproducing the Failure in the Corresponding Executor

The goal of this step is to create a run sharing the key conditions of the CI job: the same source code, image, tool versions, commands, necessary configuration variables, and execute permissions. You do not need to replicate every detail of the runner at the start; begin with differences evidenced in the logs.

### With the Docker executor

Pull the exact image from the job and run the failing command in a local container. Example on Linux or macOS:

```bash
docker run --rm \
  -v "$PWD:/workspace" \
  -w /workspace \
  registry.example.com/ci/build:2.4.1 \
  sh -c './ci/test.sh'
```

Replace the image, path, and command with the project's values. If the image has a custom entrypoint, replicate how GitLab Runner launches the container. If the job runs as a non-root user, test with the same UID/GID using the `--user` option where supported. Mounting the source code can also expose file permission differences between the local machine and the runner.

If the command fails only in CI, compare runner configuration, CI variables, network, service containers, and resource limits. A local `docker run` does not automatically replicate runner network policies, volumes, or security settings.

### With the Shell executor

Identify the host machine where the runner executes jobs, the configured runner shell, and the service account used. Compare tool versions, `PATH`, directory permissions, and environment variables of that account. A command running in a personal terminal is not proof that the runner's service account has the same configuration.

Prefer declaring and managing the runner's toolchain via a repeatable provisioning process. If many jobs need the same toolset, standardize runner hosts or migrate to an image-based executor where project architecture permits.

### With the Kubernetes executor

Inspect the job pod, images, sidecar containers, volumes, service account, security context, and resource requests/limits. If the job needs to reach services in the cluster, verify DNS, namespace, network policies, and readiness status. Use job logs and pod events to separate script errors from errors when the scheduler creates or starts the pod.

## 5. Fixing the Root Cause and Stabilizing the Pipeline

Once the cause has been reproduced or confirmed, change only the relevant factor and rerun the job. Common fixes include:

1. **Missing tool:** install the tool in the job or add it to a standard image. Do not rely on packages installed manually on a local machine.
2. **Mismatched versions:** pin image, runtime, and dependency versions using immutable tags/digests or appropriate lockfiles.
3. **Wrong shell:** choose a compatible shell, fix syntax, or invoke the right interpreter. Do not rely on interactive profiles.
4. **Wrong path or permissions:** use `CI_PROJECT_DIR`, fix filename case, commit execute permissions, and normalize line endings.
5. **Missing CI variable:** declare the variable with the right scope, verify protected conditions, and fail fast when required configuration is missing.
6. **Service not ready:** use the right hostname/alias, add a readiness wait with a reasonable timeout, and inspect service logs.
7. **Missing data between jobs:** pass files via artifacts and declare dependencies; do not treat cache as storage for mandatory data.
8. **Insufficient resources:** measure duration, memory, and disk usage; optimize the task or adjust runner limits according to actual needs.

The pipeline example below pins an image to a specific version, checks the working directory, and invokes the project script. Image names are illustrative; replace them with a team-maintained toolchain image and pin by digest if strict reproducibility is required.

```yaml
stages:
  - test

test_in_ci:
  stage: test
  image: registry.example.com/ci/toolchain:2.4.1
  script:
    - set -eu
    - cd "$CI_PROJECT_DIR"
    - test -f ci/test.sh
    - ./ci/test.sh
```

If the job uses the Shell executor, configure and control the toolchain on the runner host; the `image` key in the example has no effect on that host. When a pipeline supports multiple runner types, use appropriate tags and ensure each runner satisfies the same environment contract required by the job.

## 6. Recommended Investigation Workflow

When encountering a "works locally but fails in CI" error, follow this order:

1. Identify the job, stage, and first failing command; separate runner initialization errors from script errors.
2. Identify the actual runner and executor. Record the job's image, shell, OS, architecture, and user.
3. Collect minimal diagnostics without exposing secrets. Compare against the local environment by category from Section 3.
4. Reproduce the command in the same image or on a host with matching configuration. Keep source code and inputs identical for meaningful results.
5. Change one evidenced cause, then rerun the job. If the error disappears, verify the change solved the root cause rather than merely hiding the error message.
6. Codify necessary environment configuration into the repository, image, or runner provisioning process so future runs are reproducible.
7. Rerun the pipeline from the beginning and confirm dependent jobs still receive the right artifacts, variables, and data.

Do not fix by ignoring failing commands, setting `allow_failure: true` on mandatory tests, or arbitrarily increasing timeouts without understanding the cause. Such changes can turn the pipeline green without ensuring the product was properly tested.

## 7. Comprehensive Example

Suppose `npm test` succeeds on a developer's machine, yet the GitLab CI job reports `npm: not found`. Logs show the job uses the Docker executor with a minimal image that does not contain Node.js. The local machine has Node.js installed globally, so the command works locally.

Troubleshooting process:

1. Confirm the job reached the `script` stage and failed immediately when invoking `npm`.
2. Inspect the image and verify the current image lacks Node.js using `command -v node` and `command -v npm`.
3. Select a Node.js image matching the project's version, pin the version, and use that image in the job.
4. Use the lockfile to install dependencies reproducibly, then rerun `npm test`.
5. Confirm the pipeline succeeds on the expected runner and related jobs share the same version convention.

Example configuration:

```yaml
test:
  stage: test
  image: node:22.11.0-bookworm-slim
  script:
    - node --version
    - npm --version
    - npm ci
    - npm test
```

Here, the root cause was a missing toolchain in the image. Reinstalling Node.js on the local machine does not change the CI container. Declaring the image and dependency versions in the pipeline ensures the runner has the required environment on every run.

## 8. Pre-Closure Verification Checklist

- [ ] Identified the exact runner, executor, image, or shell executing the job.
- [ ] Found the first failing command and recorded its error message/exit code.
- [ ] Compared OS, architecture, toolchain, `PATH`, user, directories, and file permissions.
- [ ] Checked CI variables, services, network, artifacts, cache, and resource limits where relevant.
- [ ] Reproduced the failure in a matching environment or gathered clear evidence of the cause.
- [ ] Fixed the root cause and reran the pipeline from the beginning.
- [ ] Did not log secrets and did not bypass mandatory tests to make the pipeline green.
- [ ] Required environment is declared or managed so subsequent runs are reproducible.

When finished, you should be able to explain why the command worked locally, which condition in the executor caused it to fail, and which change ensures the job runs reliably. This forms the foundation for reliable runner management, builds, and testing in GitLab CI/CD workflows.
