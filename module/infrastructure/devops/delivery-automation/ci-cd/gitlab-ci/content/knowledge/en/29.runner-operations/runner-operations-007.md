# Updating Runner Images, Tools, and Host Operating Systems

GitLab Runner executes CI/CD jobs on hosts, containers, or pods. Over time, runners must be updated to receive security patches, maintain compatibility with GitLab and runtimes, and keep build tools on supported releases. A runner spans multiple software layers. Updating the wrong layer can leave jobs running stale tools, cause helper image incompatibilities, or wipe configuration when containers are replaced.

This lesson belongs to the **Runner Operations** chapter of the **Designing GitLab CI/CD Pipelines with `.gitlab-ci.yml`** module. Learners will distinguish the runner manager, host operating system, executor, helper image, and job image; plan layer-by-layer updates; upgrade package-based or Dockerized runners; update operating systems and toolchains; validate on canary runners; and roll back when a new version introduces failures.

## 1. A Runner Has Multiple Layers Requiring Updates

The phrase "runner image" is often used loosely for several different images, each serving a distinct role.

| Layer | Component | Purpose | Where Updated |
|---|---|---|---|
| Runner manager | `gitlab-runner` binary or container | Connects to GitLab, picks up jobs, orchestrates executor | Package manager, binary, or `gitlab/gitlab-runner` image |
| Host OS | Linux, Windows, or macOS on the runner machine | Kernel, drivers, system libraries, services, and runtimes | OS management tools or VM images |
| Executor/runtime | Docker Engine, Kubernetes, Shell, SSH | Creates the job execution environment | Host packages, cluster, or executor config |
| Helper image | Image used by GitLab Runner for cloning source, caching, and artifacts | Runs pre-script and post-script steps | Corresponding helper package or configured image |
| Job image | Image declared in `.gitlab-ci.yml` | Provides shell, compilers, SDKs, and job tools | Registry and toolchain Dockerfile |
| Service image | Database, cache, or auxiliary service image | Provides companion services for jobs | Registry and `services` configuration |
| Machine image | VM image or template for autoscaled hosts | Provisions new job machines | Packer, cloud images, autoscaler, or node templates |

For example, a runner manager runs inside an Ubuntu container on a Linux host. It uses the Docker executor to spin up a Node.js job container and a PostgreSQL service container. Updating Node.js in the job image leaves Docker Engine and the host OS untouched. Updating the runner manager container likewise does not automatically change the Node.js image declared in `.gitlab-ci.yml`.

With the Shell executor, job commands run directly on the host. Compilers, SDKs, Git, Node.js, and other tools are typically installed on the host OS. Updating a toolchain on a Shell executor machine can affect multiple projects simultaneously.

With Docker or Kubernetes executors, jobs run in their own image userland yet still depend on the host/node kernel, runtime, networking, filesystem, and resources. Containers do not eliminate the need to patch the underlying host OS.

## 2. Determining Versions and Compatibility Scope

GitLab recommends keeping GitLab Runner's **major.minor** version aligned with your GitLab instance's major.minor version. Older runners can sometimes still connect to newer GitLab servers, though certain features may not work. Install the latest patch releases within the appropriate branch to receive bug and security fixes.

For instance, if the GitLab instance runs on the `19.2` branch, keep Runners on the `19.2.x` branch and track patch releases. Avoid jumping across multiple major versions automatically just because a package repository published a newer release.

If repositories are hosted on GitLab.com, the platform upgrades continuously. Self-managed runners must stay on current compatible versions rather than falling far behind and upgrading across many major versions at once.

Before updating, build an inventory table:

| Information | Details to Record |
|---|---|
| Runner manager | Version, revision, installation method, and service status |
| GitLab instance | Version or GitLab.com offering |
| Executor | Shell, Docker, Kubernetes, SSH, or autoscaler |
| Host | OS, release version, CPU architecture, and kernel |
| Runtime | Docker Engine, containerd, Kubernetes version |
| Helper image | Version, architecture, OS variant, and registry |
| Job images | Image/tag/digest, languages, and toolchains |
| Configuration | `config.toml`, certificates, volumes, caches, and runner tags |
| Job scope | Projects, environments, and workload types |

Also verify CPU architecture. An `amd64` image cannot run natively on an `arm64` host unless the registry supplies a multi-architecture manifest or the runtime supports emulation.

`config.toml` may contain runner authentication tokens and connection details. Restrict file read permissions, encrypt backups per organizational policy, and never put tokens into tickets, logs, or repositories.

### Checking Versions on the Machine

For package- or binary-installed runners:

```bash
gitlab-runner --version
gitlab-runner status
systemctl status gitlab-runner
```

For runners running in Docker:

```bash
docker exec gitlab-runner gitlab-runner --version
docker inspect gitlab-runner
docker logs --tail 100 gitlab-runner
```

In Docker executor jobs, `CI_RUNNER_VERSION` reports the Runner version that executed the job. Commands such as `uname -a` or reading `/etc/os-release` inside a job typically describe the job container environment rather than the host OS.

## 3. Pinning Version Tags and Image Digests

Image tags identify versions, yet a tag can be overwritten to point to different contents. The `latest` tag is especially prone to changing unexpectedly over time.

In production:

- Use explicit versioned tags instead of `latest`.
- For critical images, use digests to lock down exact tested contents.
- When using version tags, configure registries to disallow overwriting published tags.
- Record digests, build sources, and release timestamps.
- Update runner images and job images in separate changes.

Example in `.gitlab-ci.yml`:

```yaml
build_application:
  image:
    name: registry.example.com/ci/node-toolchain:2026.12
  script:
    - node --version
    - npm --version
    - npm ci
    - npm run build
```

Tag `2026.12` is managed internally by the organization. To guarantee immutability, lock tags in the registry or reference verified image digests.

Do not swap tags like `node:22` or `docker:stable` across all repositories without testing. A new major or minor toolchain release can alter compiler outputs, dependency resolution, TLS behavior, or artifact formats.

## 4. Planning Phased Updates

Updating a runner is an infrastructure change. A sound update requires a baseline, a test group, verification steps, and a rollback path.

Recommended process:

1. **Inventory the fleet.** Group runners by OS, executor, architecture, version, tags, and consuming projects.
2. **Define the target.** Specify clearly whether you are updating the Runner, host OS, Docker Engine, helper image, or job toolchain.
3. **Read release notes and support policies.** Check breaking changes, runtimes, OS lifecycles, and helper images.
4. **Capture current state.** Back up configs, package versions, image digests, certificates, volume mappings, and machine specs.
5. **Select a canary runner.** Pick a test runner with dedicated tags that handles no production jobs.
6. **Drain the runner.** Pause the runner so it stops accepting new jobs and wait for running jobs to finish before modifying software or rebooting.
7. **Update one layer.** Avoid changing the Runner, OS, Docker Engine, and job image simultaneously unless explicitly justified.
8. **Run smoke tests.** Test source cloning, shell execution, caching, artifacts, service containers, registries, certificates, and networking.
9. **Roll out in waves.** Update a small runner batch, monitor, and then advance to the next batch.
10. **Verify and record.** Log versions, digests, test outcomes, and deployment timestamps.

```mermaid
flowchart TD
    A[Inventory runners and versions] --> B[Read release notes and support matrix]
    B --> C[Back up config, certs, digests]
    C --> D[Pause canary runner]
    D --> E[Drain running jobs]
    E --> F[Update one software layer]
    F --> G[Run smoke tests]
    G --> H{All checks pass?}
    H -- No --> I[Roll back version or image]
    I --> J[Investigate and fix]
    H -- Yes --> K[Unpause canary runner]
    K --> L[Update runner batches incrementally]
    L --> M[Monitor and document]
```

Do not update all runners simultaneously if pipelines must remain continuously available. Maintain adequate capacity while draining each batch. If only a single runner exists, schedule a maintenance window or spin up a temporary replacement runner.

## 5. Updating Package-Installed GitLab Runner on Linux

For Debian or Ubuntu, GitLab provides packages via official repositories. Before updating, inspect installed and available repository versions:

```bash
sudo apt update
apt-cache madison gitlab-runner
gitlab-runner --version
```

To install a specific patch release, select the version from the repository and install the matching helper images package if required by that version:

```bash
sudo apt install gitlab-runner=<VERSION>-1 gitlab-runner-helper-images=<VERSION>-1
```

Package suffixes vary by release and repository. Use the exact version string shown by `apt-cache madison`. When pinning a specific version is unnecessary and compatibility has been verified:

```bash
sudo apt update
sudo apt install gitlab-runner
```

On RHEL, Fedora, or Amazon Linux, use the official RPM repository and matching package manager:

```bash
sudo dnf check-update
sudo dnf list gitlab-runner --showduplicates
sudo dnf install gitlab-runner
```

On systems using `yum`, run equivalent commands for your distribution version. In production, specify explicit package versions and manage package locks per system policy.

When pinning a specific RPM version, pick the exact package version listed by the repository, for example:

~~~bash
sudo dnf install gitlab-runner-<VERSION>
~~~

After updating:

```bash
sudo systemctl restart gitlab-runner
sudo systemctl status gitlab-runner
gitlab-runner --version
sudo journalctl -u gitlab-runner -n 100 --no-pager
```

Updating the Runner package does not upgrade the entire OS. Perform OS patching in a separate change so you can easily isolate the root cause if jobs start failing.

### Notes on the Helper Image Package

The helper image is used by the Runner to clone/fetch repositories, download artifacts, restore caches, and upload outputs. When installing a specific Runner version on some Debian systems, the `gitlab-runner-helper-images` package must match the exact version. If the two packages diverge, the package manager may report dependency conflicts or jobs may fail in pre-job/post-job steps.

If using a custom helper image, verify its version, revision, architecture, and OS variant match the Runner. Push the new helper image to your registry before switching Runners onto the version requiring it.

## 6. Updating Dockerized GitLab Runner

When the Runner manager runs in a container, update by replacing the container image. Configuration must reside on a persistent volume or bind mount rather than solely inside the container's ephemeral filesystem.

Initial setup example:

```bash
docker run -d --name gitlab-runner --restart always \
  -v /srv/gitlab-runner/config:/etc/gitlab-runner \
  -v /var/run/docker.sock:/var/run/docker.sock \
  gitlab/gitlab-runner:<VERSION_TAG>
```

In production, replace `<VERSION_TAG>` with a tested explicit tag. Record exact volume mappings, certificate paths, environment variables, ports, and other mounts from the current container.

Mounting `/var/run/docker.sock` into the runner container gives the Runner process control over the host Docker daemon. Use this setup only for trusted runners and projects; isolate runners handling untrusted workloads onto separate infrastructure and restrict socket access.

Upgrade workflow:

```bash
docker pull gitlab/gitlab-runner:<NEW_VERSION_TAG>
docker stop gitlab-runner
docker rm gitlab-runner

docker run -d --name gitlab-runner --restart always \
  -v /srv/gitlab-runner/config:/etc/gitlab-runner \
  -v /var/run/docker.sock:/var/run/docker.sock \
  gitlab/gitlab-runner:<NEW_VERSION_TAG>

docker exec gitlab-runner gitlab-runner --version
docker logs --tail 100 gitlab-runner
```

These commands are templates. Preserve all mounts from the existing runner, including certificates, session server ports, or autoscaler storage if present. If you forget to mount `/etc/gitlab-runner`, the new container will boot without the registered runner configuration.

The Docker Engine version does not need to match the Runner container version. However, keep Docker Engine on a supported stable release and verify compatibility with the host OS, executor, and workloads.

### Building a Custom Runner Image to Patch the Base OS

An organization may need to patch base OS packages inside the Runner image before GitLab publishes a new image. Build an internal image anchored to a fixed Runner tag:

```dockerfile
ARG RUNNER_IMAGE_TAG
FROM gitlab/gitlab-runner:$RUNNER_IMAGE_TAG

RUN apk update && apk upgrade --no-cache
```

Build from the chosen Runner version, scan for vulnerabilities, verify the matching helper image, and push to an internal registry. Example build command with a pinned tag:

~~~bash
docker build --build-arg RUNNER_IMAGE_TAG=<VERSION_TAG> \
  -t registry.example.com/infra/gitlab-runner:<VERSION_TAG> .
~~~

If the base image uses Ubuntu instead of Alpine, use the corresponding package manager such as `apt-get`.

Never update only the `gitlab-runner` image while ignoring the helper image. The helper image is an integral part of job execution. When using a custom helper image, build and publish the matching helper before upgrading the Runner manager.

## 7. Updating Runner Host Operating Systems

OS patching can cover security updates, kernels, system libraries, drivers, CA certificates, systemd, and container runtimes. Distinguish routine package updates from major OS release upgrades.

### Linux Hosts

On Debian/Ubuntu:

```bash
sudo apt update
sudo apt list --upgradable
sudo apt upgrade
```

On RHEL/Fedora/Amazon Linux using DNF:

```bash
sudo dnf check-update
sudo dnf upgrade
```

When kernel or reboot-requiring updates are applied:

1. Pause the runner and wait for active jobs to finish.
2. Record the current kernel using `uname -r`.
3. Install updates per OS patching policy.
4. Reboot during a maintenance window.
5. Verify the new kernel, Runner service, Docker/container runtime, and network.
6. Run a smoke test before unpausing the runner for jobs.

If an OS has reached end-of-life, installing package updates alone will not fix support gaps. Plan a migration to a distribution/release actively supported by the vendor and GitLab Runner.

### Windows Hosts

GitLab Runner supports Windows Server editions aligned with Microsoft's lifecycle. With the Docker executor using Windows containers, container image versions must be compatible with the host OS and isolation mode.

According to GitLab's current support list, common Windows Server LTSC versions include:

| Host OS | Version |
|---|---|
| Windows Server 2019 | 1809 |
| Windows Server 2022 | 21H2 |
| Windows Server 2025 | 24H2 |

Do not upgrade a Windows host without checking compatibility for helper images and job images. Windows containers have strict compatibility rules; newer hosts can run older images under certain isolation modes, but not every combination is valid.

Example controlled Runner binary update on Windows:

```powershell
Stop-Service gitlab-runner

Copy-Item .\gitlab-runner.exe .\gitlab-runner.exe.previous
# Replace binary with downloaded and checksum-verified version.

Start-Service gitlab-runner
Get-Service gitlab-runner
.\gitlab-runner.exe --version
```

Perform binary replacements using an appropriately privileged account. Restrict write permissions on the Runner directory and executable so regular users cannot replace a high-privilege binary.

### Autoscaled Runners and Kubernetes

If runners launch ephemeral machines via an autoscaler, update the source image/template used to create new machines. Do not patch only a running worker, as subsequent machines will still boot from the old image.

For the Kubernetes executor, track separately:

- Runner manager image or chart/operator.
- Helper image used by the Runner.
- Job and service pod images.
- Node pool OS/kernel.
- Kubernetes version, container runtime, CNI, and storage drivers.

Update node pools using a rolling strategy, preserve spare capacity, and verify job pods schedule onto new nodes. Updating the Runner manager image does not update job pod images.

## 8. Updating Tool and Toolchain Images for Jobs

Toolchains typically live inside images declared in `.gitlab-ci.yml` or in Dockerfiles maintained by development teams. Images provide Node.js, Java, Go, .NET SDK, compilers, package managers, Git, Docker CLI, or testing tools.

Avoid reinstalling the latest tools at the start of every job using unpinned `apt-get install` or `npm install -g` commands. That causes the exact same commit to execute against different environments at different times.

Build a versioned toolchain image:

```dockerfile
FROM node:<VERSION>-bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       git \
       curl \
    && rm -rf /var/lib/apt/lists/

WORKDIR /workspace
```

Toolchain image update workflow:

1. Select the new runtime/compiler version.
2. Update the Dockerfile and lockfiles.
3. Build the new image with a distinct tag.
4. Scan for CVEs and verify base image provenance.
5. Run tests, builds, and packaging inside the new image.
6. Push the image to the internal registry.
7. Migrate a pilot group of jobs to the new tag.
8. Monitor before updating remaining projects.

Example using the new toolchain image:

```yaml
unit_tests:
  image: registry.example.com/ci/node-toolchain:2026.12
  script:
    - node --version
    - npm --version
    - npm ci
    - npm test

build_application:
  image: registry.example.com/ci/node-toolchain:2026.12
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

Tags in the example illustrate versioning conventions. Ensure the registry blocks overwriting published tags or reference verified image digests.

### Updating Service Images

Jobs may use databases or companion services:

```yaml
integration_tests:
  image: registry.example.com/ci/test-toolchain:2026.12
  services:
    - name: postgres:<VERSION>
      alias: db
    - name: redis:<VERSION>
      alias: cache
  script:
    - ./ci/wait-for-services.sh
    - ./ci/integration-tests.sh
```

Service images must also have pinned versions. When upgrading PostgreSQL, Redis, or other services, verify schema, protocol, health check, and client library compatibility. Do not change toolchain and service images simultaneously if you want straightforward regression isolation.

## 9. Verifying Images, Tools, and OS After Updates

A runner can report online yet still fail to execute jobs properly. Smoke tests must validate both connectivity and actual functionality.

Diagnostic job example:

```yaml
runner_smoke_test:
  stage: test
  image: registry.example.com/ci/diagnostic-tools:2026.12
  script:
    - echo "Runner version: $CI_RUNNER_VERSION"
    - echo "Architecture: $CI_RUNNER_EXECUTABLE_ARCH"
    - uname -a
    - cat /etc/os-release
    - git --version
    - curl --version
    - ./ci/check-registry-access.sh
    - ./ci/check-artifact-upload.sh
```

This example targets Linux job images. For Windows jobs, use PowerShell and equivalent version checks. Under the Shell executor, OS commands reflect the host; under Docker/Kubernetes executors, they generally reflect the job container.

Verification checklist:

| Area | Check | Expected Outcome |
|---|---|---|
| Runner manager | Version and service status | Matches target version, service healthy |
| GitLab connection | Runner accepts jobs and sends traces | No TLS, token, or network errors |
| Executor | Creates containers/pods/shells | Jobs run in expected environment |
| Helper image | Clones source, downloads caches and artifacts | No helper image errors |
| Toolchain | Runtime/compiler/package manager | Versions comply with policy |
| Registry | Pulls images and pushes if needed | Valid permissions and connectivity |
| Artifacts | Upload/download | Downstream jobs receive expected files |
| Cache | Restore and save | No permission or storage errors |
| OS/runtime | Kernel, Docker, Kubernetes, services | Supported versions and healthy services |
| Security | CAs, permissions, secret masking | No leaked tokens or certificates |

Run at least one build job, one job using cache/artifacts, one job with service containers, and one job on each affected executor and architecture.

## 10. Common Post-Update Issues

| Symptom | Possible Cause | Investigation and Fix |
|---|---|---|
| Runner online but jobs fail in pre-job | Missing or incompatible helper image | Check runner logs, helper image version, architecture, and OS variant |
| Package update reports dependency conflict | Runner and helper image packages out of sync | Install matching package versions together |
| New container starts but accepts no jobs | Lost `config.toml`, certificates, or mounts | Check persistent volumes and container logs |
| Job reports `shell not found` | Job image lacks a shell supported by the Runner | Add sh, bash, or appropriate PowerShell |
| Docker executor fails to create containers | Docker Engine, socket, permissions, or SELinux changed | Check Docker daemon, socket mounts, and SELinux policies |
| Image pull fails | Missing tag, registry auth, or pull policy issue | Check image reference, credentials, and pull logs |
| Jobs incompatible after OS upgrade | Runtime, kernel, libraries, or architecture changed | Cross-check support matrix and validate via canary |
| Windows job fails with `unsupported Windows Version` | Host/container/helper image mismatch | Verify Windows build, isolation mode, and helper image |
| Shell job runs a different tool version | Host package changed or PATH altered | Check host toolchains and service account environment |
| Jobs fail certificate validation | CA bundle not updated or not mounted into runner | Verify trusted certificate paths and CA chain |
| Jobs lose cache/artifacts | Volume, permissions, or post-job helper error | Check upload/download logs, storage, and directory permissions |
| New autoscaled machines still run old OS | Template or machine image was not updated | Inspect image ID of newly launched machines and update template |

If a runner uses a custom helper image, GitLab Runner must find that image before processing jobs. Prepare the new helper image in the registry before upgrading Runners; otherwise, jobs will fail reporting missing helper images.

## 11. Rolling Back When a New Version Breaks

Before upgrading, know how to revert to the prior version. Rollback steps depend on which layer changed:

| Layer | Rollback Method |
|---|---|
| Runner package | Reinstall the previous package version and matching helper package |
| Runner container | Re-launch the previous image tag/digest with the same persistent volume |
| Job/toolchain image | Revert `.gitlab-ci.yml` to the prior tag/digest |
| OS package patch | Downgrade packages per OS procedure; reboot if required |
| OS major release | Restore pre-upgrade VM snapshot or machine image |
| Autoscale image | Revert to the old template/image ID and recycle instances |
| Docker/Kubernetes runtime | Revert to a supported runtime version after verifying compatibility |

Do not delete old images, packages, or snapshots until canary validation and full rollout finish. For containerized runners, preserve the persistent configuration volume; rolling back an image cannot recover lost configs or certificates.

If a new job image breaks builds while the runner manager works fine, roll back the toolchain image first. There is no reason to downgrade the Runner manager when the regression sits inside job compilers or dependencies.

If a major OS upgrade breaks the runtime, a VM snapshot or machine image is usually a far more reliable rollback path than downgrading individual packages. Verify disk, cache, and machine state consistency before restoring snapshots.

## 12. Establishing a Regular Update Cadence

Do not wait until runners hit end-of-life or suffer critical vulnerabilities before updating. Establish a recurring schedule:

- Track GitLab Runner releases and security advisories.
- Track support lifecycles for base image distributions.
- Check Docker Engine/Kubernetes support and compatibility.
- Apply OS patches on a cadence matching organizational security policy.
- Rebuild toolchain images when runtimes/compilers release patches or reach end-of-life.
- Scan images and record digests of published releases.
- Validate on canary runners and roll out batch by batch.

A note on lifecycles: GitLab Runner container images are based on Alpine, Ubuntu, or UBI and follow each base distribution's lifecycle. According to GitLab's current support matrix at the time of writing, Alpine 3.21 passed its image end-of-life date on November 22, 2026. When creating new images, consult the live support matrix and pick a base OS actively receiving security updates.

## 13. Hands-On Exercise: Updating a Canary Runner

Perform this exercise on a test runner. Never upgrade all production runners simultaneously.

**Step 1 — Record baseline.**

Record versions of GitLab Runner, OS, kernel, executor, Docker/Kubernetes, helper image, toolchain image, and runner tags. Securely back up configurations along with required volume/certificate details.

**Step 2 — Select one change.**

Pick a single objective, such as upgrading the GitLab Runner patch version or migrating jobs to a new toolchain image. Document the reason and target version.

**Step 3 — Verify compatibility.**

Cross-check GitLab major/minor, Runner version, OS support, architecture, executor, helper image, and runtime. Confirm a rollback path exists.

**Step 4 — Drain the runner.**

Pause the canary runner, wait for running jobs to complete, and confirm no jobs remain active on the machine. Note maintenance start time.

**Step 5 — Apply the update.**

Swap the package, binary, container image, OS package, or job image matching the target goal. Preserve runner configuration, certificates, volumes, and required permissions.

**Step 6 — Run smoke tests.**

Verify repository cloning, shell execution, runtime versions, image pulls, service containers, caching, artifacts, registries, and TLS.

**Step 7 — Run representative workloads.**

Run a build/test pipeline with dependencies, an artifact-producing job, and a job needing specialized runtimes or services. Inspect outputs and execution durations.

**Step 8 — Evaluate.**

Compare job duration, error rates, queue times, resource usage, and logs against baseline. If checks pass, unpause the canary runner.

**Step 9 — Roll out in batches.**

Update a small group of runners while retaining spare capacity, and monitor before proceeding to the next group.

**Step 10 — Document.**

Record versions, image digests, OS builds, update timestamp, smoke test results, and rollback procedure.

Upon completion, you should be able to explain:

1. How does the Runner manager image differ from the job image and helper image?
2. Why should Runner major/minor versions match the GitLab instance?
3. Why does updating the Runner package not update the host OS?
4. How does the Shell executor differ from the Docker executor regarding where toolchains are installed?
5. Why must the helper image match Runner version, revision, and architecture?
6. Why should you pause and drain a runner before rebooting or replacing images?
7. Why should `latest` not be used for production runner images?
8. When must autoscaler machine images be updated?
9. Which checks belong in a smoke test?
10. When should you roll back a toolchain image instead of rolling back the Runner manager?

## 14. Operational Principles

Manage versions separately across the Runner, host OS, runtime, helper image, and job toolchain. Keep Runner major/minor aligned with GitLab and apply patch updates carefully. Pin images and record digests, avoiding floating tags in production. With the Shell executor, manage toolchains on the host; with Docker/Kubernetes executors, manage job images and helper images alongside host dependencies.

Roll out via canary and rolling batches. Pause, drain, update one layer, run smoke tests, and only then expand. Keep configs, certificates, helper images, and prior images ready for rollback. Periodically review OS lifecycles, runtime compatibility, and toolchain vulnerabilities so your runner fleet remains supported.

## 15. Conclusion

Updating GitLab CI/CD execution hosts involves far more than swapping the GitLab Runner version. Runner manager, host OS, executor/runtime, helper image, job image, service image, and machine templates each have distinct lifecycles and update methods. Identifying the right layer prevents unintended changes and speeds up root-cause analysis when jobs fail.

Keep Runners compatible with GitLab, pin images, patch OSes according to lifecycle, test toolchain updates, and roll out through canaries. When something breaks, roll back the exact layer that changed. This operational approach keeps runners stable, secure, and capable of delivering reproducible build environments.

## References

- [GitLab Docs: GitLab Runner versions](https://docs.gitlab.com/runner/)
- [GitLab Docs: Install GitLab Runner using official repositories](https://docs.gitlab.com/runner/install/linux-repository/)
- [GitLab Docs: Run GitLab Runner in a container](https://docs.gitlab.com/runner/install/docker/)
- [GitLab Docs: GitLab Runner support policy](https://docs.gitlab.com/runner/install/support-policy/)
- [GitLab Docs: Docker executor](https://docs.gitlab.com/runner/executors/docker/)
- [GitLab Docs: Advanced Runner configuration](https://docs.gitlab.com/runner/configuration/advanced-configuration/)
- [GitLab Docs: Install GitLab Runner on Windows](https://docs.gitlab.com/runner/install/windows/)
