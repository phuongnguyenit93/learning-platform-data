# Runner Versions, Executors, and GitLab Compatibility

GitLab Runner is the component that executes pipeline jobs. The GitLab server schedules jobs and dispatches work via API; the Runner receives jobs, prepares the environment, runs scripts, uploads artifacts, and sends status updates back to the server. A pipeline may run reliably for a long time, yet upgrading GitLab, the Runner, Docker Engine, Kubernetes, or the operating system can alter how jobs execute. Therefore, Runner operations require managing versions and executors as a compatible combination.

This lesson belongs to the **Runner Operations** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module teaches how to design GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also need to know how to manage artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely. This lesson focuses on the relationship between the versions of GitLab, GitLab Runner, executors, and execution components such as the helper image, Docker Engine, or Kubernetes.

## Objectives

After this lesson, you will be able to:

- Describe the roles of the GitLab server, Runner manager, executor, and job environment.
- Distinguish the GitLab Runner version from executor, Docker/Kubernetes, and helper image versions.
- Read the Runner version and identify the compatibility combinations that must be verified.
- Choose an executor suited to isolation level, operating system, workload, and operational model.
- Understand the key differences among Shell, Docker, Kubernetes, and VM-based executors.
- Plan Runner upgrades in batches with verification and rollback capability.
- Verify connectivity, registration, configuration, and job execution after an upgrade.
- Troubleshoot failures caused by version mismatches or unsupported executor features.

## 1. Components Along a Job's Execution Path

A job passes through multiple components. When an error occurs, you must pinpoint which component is responsible rather than blaming everything on `.gitlab-ci.yml`.

```text
Developer pushes code / starts pipeline
                |
                v
          GitLab server
     (pipeline, scheduler, API)
                |
        job request over HTTPS
                |
                v
        GitLab Runner manager
       (polls and accepts jobs)
                |
                v
             Executor
    (Shell / Docker / Kubernetes / VM)
                |
                v
       Job environment + helper
 (checkout, cache, artifacts, script)
                |
                v
      status and job output to GitLab
```

Core roles:

- **GitLab server:** parses `.gitlab-ci.yml`, creates pipelines, schedules jobs, manages state, and serves the API.
- **GitLab Runner:** the service or process that receives jobs, prepares the execution environment, and reports results back to GitLab.
- **Executor:** the mechanism the Runner uses to run jobs, such as directly on the host, in a container, or in a Kubernetes pod.
- **Job image/runtime:** the environment in which scripts run, determined by the executor and job configuration.
- **Runner helper:** the component assisting with operations such as source checkout and downloading/saving caches and artifacts; the helper image must be compatible with the Runner using it.
- **Host platform:** the operating system, CPU architecture, container runtime, kernel, and resources where the Runner/executor runs.

A job can be scheduled successfully by GitLab yet still fail when the Runner prepares a container, fails to pull the helper image, the executor does not support a setting, or the host lacks resources.

## 2. Distinguishing Versions to Manage

When referring to "upgrading the Runner," you need to identify clearly which component will change.

| Component | What the Version Represents | Check Example |
| --- | --- | --- |
| GitLab server | Version of the self-managed instance or what GitLab.com provides | Help/About page or instance admin details |
| GitLab Runner binary | The agent receiving jobs and orchestrating the executor | `gitlab-runner --version` |
| Runner Helm chart | Deployment package for the Runner manager on Kubernetes | `helm list` and chart metadata |
| Executor/runtime | Docker Engine, Kubernetes API, autoscaler plugin, or VM environment | Platform CLI/API version |
| Helper image | Image supporting checkout, cache, and artifact operations in executors requiring a helper image | Image tag selected by the Runner and shown in job logs |
| Job image | Image declared in `.gitlab-ci.yml` via `image:` | Job image name/tag/digest |
| Operating system/architecture | Host platform and job environment | OS release, `uname`, architecture |

The Runner version is not the same as the Docker image version in which a job runs. For instance, the Runner may be `17.x`, the job image `node:22`, the helper image tagged to match the Runner, and Docker Engine on its own separate version. Upgrading one component does not automatically upgrade the others.

## 3. Compatibility Between GitLab Server and Runner

GitLab Runner communicates with GitLab over the API. GitLab and Runner are released along aligned version lines, yet you should not assume that every version combination is supported.

Operational principles:

- Prefer matching the GitLab Runner version with the GitLab server version or following the official compatibility recommendation for your running version.
- Check the compatibility policy and release notes for the exact version before upgrading.
- Older Runners may not understand or fully implement newer server features.
- Newer Runners talking to older servers may encounter API or behavioral differences; do not treat "newer" as a guarantee of compatibility.
- If GitLab is a SaaS offering, the provider upgrades the server on their schedule; your team must still monitor its Runners and verify the current compatibility matrix.
- Do not mix multiple Runner generations in the same pool without a clear reason, labels, and a control plan.

No single rule replaces GitLab's compatibility matrix. For each upgrade, document the current GitLab server version, current Runner version, target version, and published limitations. If the server is significantly newer than the Runner, plan to upgrade the Runner before relying on new pipeline features.

## 4. What Can Change Across Runner Versions

The Runner version affects how jobs are picked up, prepared, and executed. Changes may involve:

- API support and communication behavior with the GitLab server.
- Configuration options in `config.toml` and default values.
- New executors, deprecated executors, or behavioral changes.
- How containers/pods are created, volumes are mounted, and networks are set up.
- How helper images are pulled and how caches/artifacts are handled.
- Feature flags and environment variables controlling Runner behavior.
- Security, Runner authentication, token handling, and bug fixes.
- Operating system, CPU architecture, and runtime support.

A pipeline may remain unchanged yet produce different outcomes after a Runner upgrade because execution behavior changed. Therefore, test representative workloads rather than merely checking that the Runner service started.

## 5. Helper Image Must Match the Runner

Certain executors, particularly Docker and Kubernetes, use a helper image to perform supporting tasks such as checking out repositories and handling caches and artifacts. The Runner usually selects a helper image matching the Runner's version and architecture.

Principles:

- Let the Runner choose the default helper image unless there is a specific, verified requirement.
- Do not arbitrarily override the helper image with one from a different version.
- Verify that any registry mirror carries the exact tags and architectures needed.
- If a job reports failing to pull the helper image, inspect the image name, tag, registry credentials, network, and host architecture.
- If overriding the helper image, consult the Runner documentation for that version and test checkout, cache, and artifacts end-to-end.

The helper image is not the job's `image:`. `image:` determines the environment where scripts execute; the helper image assists the Runner with auxiliary steps. A job image can be working fine while an incompatible helper image causes the job to fail before the script even starts.

## 6. The Executor Determines Where Jobs Run

The executor is the mechanism the Runner uses to provision the job environment. Each executor offers different isolation guarantees, operational overhead, and supported capabilities.

| Executor | Job Execution Environment | Strengths | Limitations to Consider |
| --- | --- | --- | --- |
| Shell | Directly on the Runner host | Simple, leverages pre-installed tools, easy to start | Jobs share the host; depends on machine state and requires strict permission control |
| Docker | Container on Docker Engine | Consistent environment, per-job images, reproducible | Requires managing Docker daemon, volumes, networks, and socket permissions |
| Kubernetes | Pod in a Kubernetes cluster | Scales with the cluster, jobs can be isolated per pod | Requires proper RBAC, quotas, networking, image pulls, and cluster configuration |
| Instance | Virtual machine/instance provisioned per job | Machine-level isolation, suited for workloads needing dedicated hosts | Provisioning latency and requires managing cloud/autoscaler |
| Docker Autoscaler | Docker workloads on on-demand provisioned instances | Combines containers with elastic infrastructure | Requires compatible plugin/driver and autoscaling configuration |
| Custom | Environment prepared by custom integration scripts | Flexible for specialized platforms | Operations team owns more logic and security responsibility |

Runner also supports other executors/drivers depending on version and platform. Some legacy options may be deprecated or require a migration plan. Before choosing, check the list of supported executors in the documentation for your target Runner version.

## 7. Choosing an Executor by Workload

There is no single best executor for every job. Start from execution requirements:

| Requirement | Commonly Suitable Choice | Questions to Answer |
| --- | --- | --- |
| Standard Linux build/test with packaged dependencies | Docker | Does the image include all tools? Are volumes or Docker-in-Docker needed? |
| Resource-heavy jobs or isolated environments | Kubernetes or instance-based | Are quotas, autoscaling, and cost limits in place? |
| Fixed toolchain on a dedicated host | Shell | Can a job read files or credentials belonging to another job? |
| Testing Windows applications | Shell on Windows or Windows Docker if supported | Are host and container versions compatible? |
| Workloads needing a fresh machine per job | Instance or Docker Autoscaler | Are provisioning times, cleanup, and cloud limits clear? |
| Specialized internal execution platform | Custom | Are preparation and cleanup scripts idempotent and safe? |

Key evaluation criteria include:

- **Isolation:** Can one job read another job's files, processes, credentials, or network traffic?
- **Reproducibility:** Is the job environment defined by an explicit image/version?
- **Performance:** Are runner wait times, provisioning times, and caching acceptable?
- **Compatibility:** Does the executor support the OS, architecture, images, and CI features needed?
- **Operations:** Who updates the host, runtime, plugins, and charts, and handles incidents?
- **Security:** Can untrusted jobs access the Docker socket, host paths, or metadata services?
- **Cost:** Do the cluster or VMs enforce concurrency limits and automatic resource cleanup?

## 8. Shell Executor

The Shell executor runs scripts directly on the machine where the Runner is installed. It suits dedicated hosts with a managed toolchain and workloads requiring access to host hardware or tools.

Example Runner declaration in `config.toml`:

```toml
[[runners]]
  name = "linux-shell-build"
  executor = "shell"
  shell = "bash"
```

Jobs run under the OS account used by the Runner service. If multiple jobs share the same host, consider:

- Read/write permissions on workspaces and temporary directories.
- Leftover files after a job finishes.
- Background processes or services started by jobs.
- Credentials stored in the home directory.
- Toolchain changes across jobs.
- Potential for a malicious job to read data from another job.

Do not use a shared Shell Runner for both untrusted fork code and production deployments. If the Shell executor is needed, prefer dedicated hosts, least-privilege accounts, workspace cleanup, and grouping jobs with matching trust levels.

The Shell executor does not provide a separate container environment per job. Therefore, declaring `image:` in a job does not create a container when using the Shell executor.

## 9. Docker Executor

The Docker executor runs jobs inside containers created by Docker Engine. The image is declared in the job or the Runner configuration.

Job example:

```yaml
unit_tests:
  image: node:22
  script:
    - npm ci
    - npm test
```

Abbreviated Runner configuration example:

```toml
[[runners]]
  name = "linux-docker"
  executor = "docker"
  [runners.docker]
    image = "alpine:3.21"
    privileged = false
    volumes = ["/cache"]
```

`image` in `config.toml` serves as the default image when a job does not specify one. `privileged` should remain `false` unless the workload requires elevated privileges. Enabling privileged mode can substantially expand container privileges; enable it only on dedicated, protected runners after a risk assessment.

Components to check:

- Docker Engine and API versions supported by the Runner.
- Registry authentication and image pull policy.
- Helper image matching the Runner version and architecture.
- Volume mounts not exposing host paths or the Docker socket unnecessarily.
- Network isolation and access to internal services.
- Scheduled cleanup of containers, volumes, and images.
- CPU, memory, disk, and concurrency limits.

Do not mount `/var/run/docker.sock` for untrusted jobs. Once a job can control the host's Docker daemon, container boundaries may no longer protect the host.

## 10. Kubernetes Executor

The Kubernetes executor creates pods for jobs inside a cluster. The Runner manager communicates with the Kubernetes API to create pods, monitor status, stream logs, and clean up resources.

Abbreviated configuration example:

```toml
[[runners]]
  name = "kubernetes-ci"
  executor = "kubernetes"
  [runners.kubernetes]
    namespace = "ci-jobs"
    image = "alpine:3.21"
    privileged = false
```

This is only an illustrative snippet; cluster connectivity, service accounts, RBAC, helper image, pod security contexts, volumes, node selectors, and resource requests/limits must be configured for the actual environment.

When upgrading the Runner or Kubernetes, check:

- Kubernetes API version and the APIs used by the Runner.
- Service account permissions to create, monitor, and delete pods.
- Pod security admission, security contexts, and cluster policies.
- CNI/network policies and DNS.
- Storage classes/PVCs if jobs require persistent volumes.
- Image registry access from nodes.
- Resource quotas, limit ranges, and node capacity.
- Helper image and node architecture.

The Runner manager and job pods are separate objects. The Runner manager may be healthy while job pods still fail to be created due to RBAC, quotas, or image pulls. Inspect pod events and Runner logs to pinpoint the real cause.

## 11. VM-Based and Autoscaling Executors

Some executors create instances or virtual machines to run jobs, optionally combined with Docker on the instance. This approach is helpful when each job needs a fresh environment or when avoiding host sharing between workloads with different trust levels.

Before deploying, determine:

- How instances are provisioned and which cloud identity is used.
- Base image, operating system, and architecture of the instances.
- Docker or runtime version installed on the instance.
- How the Runner helper image and job images are pulled.
- Boot time, instance count limits, and cloud quotas.
- Shutdown/cleanup policy when a job completes or is canceled.
- Handling hung instances or provisioning failures.
- Network permissions and access to the VM metadata service.

Docker Autoscaler and the Instance executor may require dedicated plugins/drivers. Check Runner version, plugin, cloud API, and `config.toml` requirements in the documentation for your exact version. If you are using a legacy autoscaling mechanism, review deprecation/migration paths before upgrading the Runner.

## 12. Executor, Job Image, and Shell Are Not the Same Concept

Three settings are frequently confused:

- `executor` is in the Runner configuration and dictates how the job environment is provisioned.
- `image:` in `.gitlab-ci.yml` selects the container image for the job when the executor supports images.
- `shell` specifies which shell runs the scripts, such as Bash or PowerShell.

Example of the same job:

```yaml
build:
  image: alpine:3.21
  script:
    - echo "Build started"
```

With the Docker executor, the job runs inside an Alpine container. With the Shell executor, the `image:` line does not turn the host into a container; scripts run in the host's configured shell. With the Kubernetes executor, the Runner creates a pod using the corresponding container image.

Therefore, when a job reports `command not found`, inspect the actual executor and image. The image might not have been applied, the host shell might lack the binary, or the container image might not contain the needed tool.

## 13. Compatibility Between Runner and Helper Image

The helper image is used by the Runner for internal operations. With Docker/Kubernetes executors, the helper image is usually chosen based on the Runner's version and matching architecture.

When upgrading the Runner:

1. Verify the Runner can pull the target helper image from the registry or mirror.
2. Verify the image matches the host/node architecture.
3. Do not pin an older helper image if the new Runner requires the corresponding helper version.
4. If using a mirror, sync the required tags before shifting traffic to the new Runner.
5. Run a test job covering checkout, cache restore/save, and artifact upload/download.

Helper image errors can appear before the first `script` line. Job logs usually show which image was pulled and which operation failed. Do not try to fix the issue by changing the job image if the root cause is the helper image.

## 14. Operating System and Architecture Compatibility

The Runner manager and job environment may run on different platforms, but not every combination supports every executor.

Factors to check include:

- Linux distribution and libc version.
- Windows Server version and Windows container isolation type.
- CPU architecture: `amd64`, `arm64`, or other architectures.
- Kernel capabilities, cgroup version, and container runtime.
- Default shell: Bash, PowerShell, or supported shells.
- Compiled native dependencies stored in caches.
- Whether the helper image is published for that architecture.

Caches containing native binaries must be separated by OS, architecture, and toolchain. Do not share compiler caches between Linux and Windows or between `amd64` and `arm64` unless the tools guarantee compatibility.

## 15. `config.toml` Configuration Compatibility

`config.toml` stores Runner settings such as name, URL, executor, tags, concurrency, Docker/Kubernetes options, and caching. Configuration schemas can change across versions; older keys may be deprecated, have changed defaults, or no longer be supported.

Minimal example:

```toml
concurrent = 4
check_interval = 3

[[runners]]
  name = "linux-docker-ci"
  url = "https://gitlab.example.com"
  executor = "docker"
  [runners.docker]
    image = "alpine:3.21"
    privileged = false
    volumes = ["/cache"]
```

This is an illustrative snippet, not a complete production file. Do not copy URLs, tokens, or credentials from examples. Runner tokens are managed according to GitLab's registration and rotation workflows; do not commit tokens to repositories.

When upgrading:

- Back up `config.toml` and record its ownership and file permissions.
- Read the release notes for changed or deprecated keys.
- Validate the configuration with the target Runner binary and inspect startup logs.
- Do not automatically delete unfamiliar keys just because the new version does not recognize them; determine their impact first.
- Verify service accounts, token files, certificates, and credential helpers.
- Retain the pre-upgrade configuration for a controlled rollback.

Do not share a single `config.toml` containing a token across multiple hosts if your deployment architecture requires separate Runner identities or distinct tokens. Manage tokens and config files as secrets.

## 16. Tracking Runner Versions

Before upgrading, you must know exactly which Runner is running on each host/manager. You can run the following commands on a machine where the Runner is installed:

```sh
gitlab-runner --version
gitlab-runner list
gitlab-runner verify
```

- `--version` prints the version of the binary being invoked.
- `list` displays the Runners configured on the machine.
- `verify` checks whether the Runners can verify with GitLab using the current configuration; the output should be read alongside logs and service status.

On Linux using systemd, check the service and logs with system tools:

```sh
sudo systemctl status gitlab-runner
sudo journalctl -u gitlab-runner --since "30 minutes ago"
```

On Windows, check service status via Services or PowerShell and inspect logs according to your organization's Runner deployment method. Administrative commands depend on the OS and installation method; do not assume every Runner runs as a systemd service.

Do not inspect only one host if you have multiple Runner managers. Maintain an inventory listing hostname, Runner ID/description, version, executor, OS/architecture, tags, protected status, and owner.

## 17. Planning an Upgrade

Upgrading all Runners simultaneously can disrupt many pipelines at once. A safer approach is upgrading in batches, starting with a small group as a canary.

Recommended workflow:

1. **Inventory:** record versions of GitLab, Runner, executor/runtime, helper image, OS, and configuration.
2. **Review:** read release notes, compatibility notes, deprecations, and security fixes for the target version.
3. **Select canary:** choose a Runner with low-criticality jobs, representative workloads, and rollback capability.
4. **Prepare:** back up config, pin image/package versions, and verify the helper image and runtime.
5. **Upgrade canary:** upgrade the Runner binary or image, verify the service starts, and confirm registration with GitLab.
6. **Test workloads:** run representative jobs testing checkout, cache, artifacts, services, variables, cancellation, and executor-specific features.
7. **Observe:** monitor job failures, queue time, provisioning, resource usage, and logs.
8. **Expand:** upgrade Runner groups incrementally, keeping an older pool during the transition if the compatibility matrix allows.
9. **Close:** update the inventory, documentation, and maintenance schedule; retire the old version per plan.

Do not change the GitLab server, Runner, Docker Engine, and Kubernetes at the same time if they can be separated. Changing one layer at a time makes it easier to isolate the cause when a regression occurs.

## 18. Updating Package-Installed Runners

For Runners installed via a package manager, the workflow typically involves:

1. Check the current package version.
2. Back up `config.toml` and confirm the package repository provides the exact target version.
3. Review configuration/dependency changes in the release notes.
4. Place the Runner into maintenance mode or stop it from accepting new jobs per your organization's process.
5. Update the package using the OS package manager.
6. Restart the service if the package upgrade does not do so automatically.
7. Verify the version, service status, GitLab connectivity, and a test job.

Do not use one distribution's package manager commands on another distribution. Check the official installation documentation and package repositories for your active platform.

## 19. Updating Containerized Runners

For Runner managers running in containers, pin image tags instead of using `latest` in production. When upgrading:

- Select the image tag matching the target Runner version and appropriate base image.
- Back up or preserve the volume holding `config.toml` and required state.
- Check UID/GID, file permissions, and mounts.
- Pull the new image before replacing the container.
- Start the new container and inspect its logs.
- Run a canary job covering checkout, cache, and artifacts.
- Keep the previous image available for rollback if compatibility and policy permit.

Specific image tags may follow conventions like Alpine or Ubuntu variants. Pick the exact tag published for the Runner version rather than guessing tag names. Do not confuse the Runner manager image with job images or helper images.

## 20. Updating Helm-Deployed Runners on Kubernetes

When the Runner manager is deployed via Helm, distinguish between the chart version and the Runner application image version. The chart manages Kubernetes resources; the image contains the Runner binary. These two versions are related but do not necessarily share the same version number.

Before upgrading:

- Read the chart changelog and application image release notes.
- Inspect current values with `helm get values` and `helm get manifest`.
- Save the values file and deployed release revision.
- Check service account/RBAC, namespace, secrets, and volumes.
- Specify the target Runner image explicitly and verify the helper image.
- Check Kubernetes version and API compatibility with the chart.
- Test in a canary namespace or release if possible.

After upgrading, verify the Runner manager pod is Ready, logs show no auth/API errors, the runner is recognized by GitLab, and job pods are created and deleted cleanly.

Do not upgrade the chart and overhaul all values simultaneously unless necessary. Save the rendered manifests so you can diff them if behavior changes.

## 21. Maintenance and Upgrades Without Losing Jobs

Before stopping or replacing a Runner, understand active jobs and how the Runner behaves on service restart. Stopping the manager can interrupt running jobs or force retries depending on timing and executor.

Controlled maintenance workflow:

1. Reduce or disable accepting new jobs using the appropriate pause/maintenance mechanism.
2. Wait for running jobs to complete if possible.
3. Check the queue and status of actively executing jobs.
4. Back up configuration and required state data.
5. Upgrade a single manager or a small batch.
6. Verify new jobs and observe before restoring full capacity.

If using autoscaling, inspect provisioned instances as well. Upgrading the manager does not guarantee all VMs or job images are updated; base images or plugins may need separate updates.

## 22. Post-Upgrade Verification

A Runner is considered operational after an upgrade only when it not only runs as a service but also executes the required workloads correctly.

Verification checklist:

- The Runner binary reports the exact target version.
- The service or pod is healthy.
- The Runner authenticates with GitLab and picks up jobs.
- Tags, protected status, scope, and concurrency are accurate.
- The executor creates the expected job environment.
- The helper image pulls successfully and is compatible.
- Repository checkout succeeds.
- Cache restore and save work.
- Artifact upload and download work.
- Job variables, services, and cancellation work.
- Network/DNS and registry access comply with policy.
- Resource limits and cleanup leave no orphaned containers/pods/instances.
- No regressions in wait time, job duration, or failure rate.

A minimal smoke test job can verify the runtime:

```yaml
runner_smoke_test:
  stage: test
  script:
    - echo "runner smoke test"
    - uname -a
    - id
    - echo "$CI_RUNNER_DESCRIPTION"
  tags:
    - runner-canary
```

This is only a basic smoke test. Do not print the entire environment as it may contain secrets. Add separate jobs to test caching, artifacts, service containers, and executor-specific behaviors used by actual pipelines.

## 23. Rolling Back a Faulty Upgrade

If the new Runner causes failures, restore via a controlled procedure:

1. Stop migrating additional Runners to the new version.
2. Determine whether the failure lies in the Runner binary, helper image, executor/runtime, config, or GitLab server.
3. Collect logs and version details before making further changes.
4. Restore the previous Runner package/image and config if that combination remains compatible with the GitLab server.
5. Restart and verify the Runner picks up jobs.
6. Re-run the smoke test and representative workloads.
7. Document the root cause and open a remediation plan before retrying.

Rolling back a Runner is not always safe if the GitLab server has already upgraded and requires newer APIs or features. Check the compatibility matrix before downgrading. Keeping older packages/images speeds up action, though it does not replace verifying compatibility.

## 24. Investigating Common Compatibility Issues

| Symptom | Possible Cause | Investigation Path |
| --- | --- | --- |
| Runner does not pick up jobs | Runner offline, invalid token, network/API issue, or scope/tag mismatch | Check `verify`, service logs, token, and tags |
| Job pending despite Runner online | Runner lacks matching tags, protected ref mismatch, or concurrency full | Check job tags, Runner scope/protected settings, and capacity |
| Job fails before running script | Helper image cannot be pulled or executor fails to create environment | Read job preparation output, helper image, registry, and executor logs |
| `image:` is ignored | Executor does not support job images as expected, common with Shell | Confirm executor type and job environment logs |
| Docker executor fails to create container | Incompatible Docker Engine/API, daemon unavailable, or socket permissions | Check Docker version, daemon, permissions, and Runner logs |
| Kubernetes job pod not created | RBAC, quota, admission policy, or API incompatibility | Check pod events, service account, and Kubernetes API |
| Checkout/cache/artifact fails after upgrade | Helper image, object storage, network, or config changed | Check helper version, credentials, endpoints, and transfer logs |
| Job runs but lacks tools | Different job image than before or Shell host changed | Check image digest and actual environment |
| Windows job fails to start | Incompatible Windows host/container version, shell, or image | Check OS build, container isolation mode, and shell |
| New Runner fails to parse config | Deprecated keys, invalid structure, or file permissions | Read config parse logs and release notes |
| Autoscaling fails to provision machines | Plugin/driver, cloud credentials, quota, or API error | Check plugin version, cloud logs, and provisioning limits |

During investigation, record at least: GitLab version, Runner version, executor, helper image, job image, OS/architecture, runtime version, and when the issue started. This information helps distinguish upgrade regressions from source code or dependency errors.

## 25. Sample Inventory Matrix and Upgrade Plan

A simple inventory table helps the team see all distinct combinations:

| Pool | Runner Version | Executor | Host/Runtime | Primary Workload | Status |
| --- | --- | --- | --- | --- | --- |
| linux-docker-canary | Target version | Docker | Linux + Docker | Smoke/build/test | Canary |
| linux-docker-main | Current version | Docker | Linux + Docker | Standard CI | Pending upgrade |
| k8s-ci | Current version | Kubernetes | Kubernetes cluster | Parallel tests | Pending API check |
| windows-build | Current version | Shell/Windows | Windows Server | Windows builds | Pending dedicated testing |
| production-deploy | Approved version | Shell or dedicated executor | Isolated host | Deployments | Protected |

Replace placeholder values with your actual inventory. Do not store tokens, URLs containing credentials, or secrets in version tracking tables.

## 26. Long-Term Operational Rules

- Monitor GitLab Runner release notes and security advisories.
- Maintain a regular upgrade cadence rather than letting Runners drift too far behind.
- Pin Runner manager and job image versions that need stability; upgrade with testing.
- Control helper images and registry mirrors.
- Separate Runners by executor, trust level, and workload type.
- Never allow untrusted jobs to use privileged Runners or deployment Runners.
- Keep concurrency and resource limits aligned with host/cluster capacity.
- Monitor job failure rates, pending times, provisioning times, and runner availability.
- Delete or rotate unused Runners following token management procedures.
- Record versions and configuration changes to support auditing and rollbacks.

## Completion Checklist

- [ ] Describe the flow: GitLab server → Runner → executor → job environment.
- [ ] Distinguish server, Runner, chart, runtime, helper image, and job image versions.
- [ ] Review compatibility notes before selecting a Runner version.
- [ ] Choose an executor based on isolation, platform, workload, and cost.
- [ ] Understand differences among Shell, Docker, Kubernetes, and instance-based executors.
- [ ] Back up `config.toml` and inventory before upgrading.
- [ ] Upgrade Runners via canary and test representative workloads.
- [ ] Verify helper image, checkout, cache, artifacts, and networking.
- [ ] Verify service status, tokens, tags, protected status, and concurrency.
- [ ] Maintain a rollback plan verified for compatibility with the GitLab server.
- [ ] Record versions and configurations to troubleshoot post-upgrade issues.

By managing GitLab Runner versions alongside executors and runtimes, teams can upgrade incrementally, catch compatibility issues early, and keep pipeline execution consistent across diverse runner pools.
