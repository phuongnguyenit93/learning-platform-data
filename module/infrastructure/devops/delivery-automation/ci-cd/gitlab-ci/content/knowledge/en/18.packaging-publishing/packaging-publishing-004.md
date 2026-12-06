# Docker-in-Docker and Its Isolation and Privileged Requirements

When a pipeline needs to build Docker images, test images, or run nested containers, a job requires a Docker daemon to execute commands like `docker build`, `docker run`, and `docker push`. Docker-in-Docker (DinD) provides a dedicated daemon as a service container for the job to use. This gives each job its own Docker environment, but it requires configuring the runner in privileged mode and increases risk to the runner host.

This lesson belongs to the **Packaging and Publishing** chapter of the module **Hands-On GitLab CI/CD Pipeline Design with .gitlab-ci.yml**. Learners will understand the Docker client/daemon architecture in DinD, requirements for the Docker and Kubernetes executors, TLS configuration, the implications of `privileged`, isolation boundaries, how to narrow privileges with rootless DinD, and alternative ways to build images without a privileged daemon.

## 1. How Does Docker-in-Docker Work?

In a standard pipeline, GitLab Runner creates a container to run a job. The job container may have the Docker CLI, but it does not necessarily include a Docker daemon. With DinD, the runner also launches a service container running a Docker daemon. The Docker CLI inside the job sends requests to the service daemon over the job's internal network.

```mermaid
flowchart TD
    A[GitLab Runner on host] --> B[Job container]
    A --> C[Service container docker:dind]
    B --> D[Docker CLI]
    D -->|TLS over internal network| E[Docker daemon in service]
    E --> F[Nested build or test containers]
    E --> G[Job images and layers]
    F --> H[Registry]
    G --> H
```

The two components play distinct roles:

- **Job image** contains the Docker CLI and tools required by the script. Example: `docker:27.5.1-cli`.
- **DinD service image** runs the Docker daemon. Example: `docker:27.5.1-dind`.
- **Docker CLI** sends commands to the daemon via the service's hostname, commonly aliased as `docker`.
- **Nested Docker daemon** creates containers, images, networks, and volumes for the job.

The daemon in the service is a separate Docker Engine for the job. Concurrent jobs do not share the same container and image list as they would if all controlled a single host Docker daemon. However, this separation does not mean the runner host is protected from a job running in a privileged container.

## 2. Prerequisites for Using DinD

DinD is typically deployed with the GitLab Runner Docker executor or Kubernetes executor. Before configuring `.gitlab-ci.yml`, verify the following prerequisites:

| Component | Requirement |
|---|---|
| GitLab Runner | Uses the Docker executor or Kubernetes executor with service container support |
| Runner configuration | Permits privileged mode according to the executor's configuration |
| Job image | Includes a Docker CLI compatible with the daemon |
| Service image | Uses a Docker-in-Docker image, typically suffixed with `-dind` |
| Networking | Job reaches the service via hostname or alias and daemon port |
| TLS | Shared certificate directory between service and job when TLS is enabled |
| Storage | Runner has sufficient disk space for image layers, build contexts, and nested containers |
| Registry | Has authentication and push permissions if the pipeline publishes images |

Pin specific Docker CLI and DinD service versions and keep them compatible. For example, pair `docker:27.5.1-cli` with `docker:27.5.1-dind`. Avoid mutable tags like `latest`, because the two images can change independently, causing compatibility errors or inconsistent build behavior across runs.

DinD does not automatically install the Docker CLI into the job image. If the job image lacks the `docker` binary, the script will report command not found even if the service daemon is running.

## 3. Why Does DinD Usually Require Privileged Mode?

The Docker daemon needs to interact with namespaces, cgroups, mounts, networking, and kernel features to create containers. When the daemon runs inside a normal container, some operations are restricted by the outer container's isolation mechanisms. GitLab Runner therefore requires enabling privileged mode for standard DinD configurations.

For the Docker executor, the setting resides in the runner's `config.toml`:

```toml
[[runners]]
  executor = "docker"
  [runners.docker]
    privileged = true
```

Crucially, `privileged = true` applies to both the build container and service containers created by the runner. This setting does not grant elevated privileges solely to the `docker:dind` service; the job container receives special privileges as well.

For the Kubernetes executor, privileged mode is configured in the runner's Kubernetes section:

```toml
[[runners]]
  [runners.kubernetes]
    privileged = true
```

This privilege is configured on the runner by an administrator. A project cannot enable privileged mode simply by adding a property in job YAML. If the runner is not configured accordingly, DinD may fail to start or the daemon may be unable to perform required operations.

### Risks of Privileged Mode

A privileged container can receive very broad capabilities on the VM/host. GitLab warns that this mode weakens or disables many container protections and can lead to:

- Accessing host kernel resources and devices with elevated privileges.
- Mounting or unmounting filesystems that normal containers are not permitted to manipulate.
- Escaping container boundaries (container breakout) if a job exploits a vulnerability or weak configuration.
- Accessing the network or data belonging to the runner environment.
- Reading or stealing CI/CD variables and tokens supplied to the job.
- Impacting other projects if a long-lived runner is shared.

TLS between the Docker CLI and the daemon secures only the communication channel. TLS does not eliminate the host risks introduced by a privileged container.

## 4. Designing Isolation Boundaries for Privileged Runners

A runner executing standard DinD should be treated as a high-privilege code execution environment. Restrict who can dispatch jobs to the runner and which resources the runner can access.

Recommended measures:

1. **Use dedicated runners for building images.** Do not share privileged runners with routine lint, documentation, or test jobs.
2. **Restrict which projects can use the runner.** Lock the runner to specific projects or groups; avoid making privileged runners public instance runners.
3. **Use protected runners and protected refs.** Allow only pipelines from protected branches/tags to use runners with image push permissions or secret access.
4. **Never run untrusted code on privileged runners.** In particular, avoid exposing these runners and secrets to merge requests from forks or unreviewed branches.
5. **Prefer ephemeral environments.** Provision a fresh VM or execution machine per job and discard it upon completion.
6. **Enforce resource limits.** Set CPU, memory, disk, and concurrency limits so jobs cannot exhaust host resources.
7. **Do not mount sensitive host resources.** Avoid mounting the host Docker socket, system directories, runner credentials, or unnecessary filesystems.
8. **Do not share the host PID namespace.** Do not use `--pid=host` for ordinary build jobs, as it weakens isolation boundaries.
9. **Keep the runner and Docker Engine updated.** Patch vulnerabilities in the kernel, Docker Engine, GitLab Runner, and DinD images.
10. **Separate secrets by environment.** Do not supply production deploy tokens or signing keys to build jobs running untrusted source code.

Runner tags in `.gitlab-ci.yml` select the desired runner, but tags do not create security boundaries on their own. Administrators must still configure runner permissions, project scope, protected status, and pipeline policies.

When using the Docker Machine executor, GitLab recommends limiting each VM to a single build before destroying it by setting `MaxBuilds = 1`. This reduces the chance that a compromised VM goes on to serve subsequent jobs.

## 5. Connecting the Docker CLI to the Daemon over TLS

The Docker daemon in the service does not use the host's default socket such as `/var/run/docker.sock`. The job connects via the service hostname. With alias `docker`, a standard TLS configuration uses:

- `DOCKER_HOST=tcp://docker:2376`: daemon address.
- `DOCKER_TLS_CERTDIR=/certs`: directory where the service generates certificates.
- `DOCKER_TLS_VERIFY=1`: enforces TLS verification.
- `DOCKER_CERT_PATH=/certs/client`: directory where the Docker CLI reads client certificates.
- `HEALTHCHECK_TCP_PORT=2376`: port for the runner to check service readiness when needed.

Port 2376 is standard for TLS connections. Port 2375 is unencrypted TCP without TLS authentication. Prefer TLS, especially when the daemon is reachable over a shared container network.

Client certificates must be shared between the service and the job. With the Docker executor, the runner can mount `/certs/client` into both containers:

```toml
[[runners]]
  executor = "docker"
  [runners.docker]
    privileged = true
    volumes = ["/certs/client", "/cache"]
```

This is a simple configuration following GitLab documentation. Note that `/certs/client` may persist across multiple builds depending on how the runner manages volumes. Multiple concurrent DinD jobs could write certificates to the same location and collide. For runners with high concurrency, use per-job temporary volumes or consider a Unix socket on a volume shared strictly within a single job.

### Why Not Use localhost?

Inside the job container, `localhost` points to the job container itself. The DinD service is a separate container, so the job must connect to the service's hostname alias, such as `docker`. If the alias is wrong or the runner fails to wire the service network properly, the Docker CLI will not find the daemon.

## 6. Configuring a Runner for the Docker Executor

A minimal configuration for a Docker executor runner might look like this:

```toml
[[runners]]
  name = "protected-dind-runner"
  executor = "docker"

  [runners.docker]
    image = "docker:27.5.1-cli"
    privileged = true
    volumes = ["/certs/client", "/cache"]
    pull_policy = "always"
```

Where:

- `name` helps administrators identify the runner.
- `executor = "docker"` selects the Docker executor.
- `image` is the default image if a job does not declare its own.
- `privileged = true` allows the job and service to run with the elevated privileges needed for DinD.
- `volumes` mounts the certificate and cache directories.
- `pull_policy = "always"` instructs the runner to verify/pull images from the registry when creating containers, suitable for runners shared across trusted projects.

This configuration is only an example for a dedicated runner. In production environments, add project restrictions, protected status, tags, concurrency, resource limits, and network policies. Do not enable privileged mode on runners shared across projects of differing trust levels.

For the Kubernetes executor, the certificate directory can be mounted using an `empty_dir` volume shared between the job and service. Example runner configuration snippet:

```toml
[[runners]]
  [runners.kubernetes]
    privileged = true

  [[runners.kubernetes.volumes.empty_dir]]
    name = "docker-certs"
    mount_path = "/certs/client"
    medium = "Memory"
```

The volume name and mount path must match the job's `DOCKER_TLS_CERTDIR` and `DOCKER_CERT_PATH`. Verify pod configuration and privileged permissions against your Kubernetes cluster policies.

## 7. Example Pipeline: Building an Image and Pushing to GitLab Container Registry

The following example uses the Docker CLI in the job and the Docker daemon in the service. The job runs only on the default branch to illustrate an image publishing workflow from controlled source code.

```yaml
stages:
  - package

build_container_image:
  stage: package
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind
      alias: docker
      variables:
        HEALTHCHECK_TCP_PORT: "2376"
  tags:
    - privileged-dind
  variables:
    DOCKER_HOST: "tcp://docker:2376"
    DOCKER_TLS_CERTDIR: "/certs"
    DOCKER_TLS_VERIFY: "1"
    DOCKER_CERT_PATH: "/certs/client"
  before_script:
    - docker info
    - echo "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
  script:
    - docker build --pull --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Execution flow:

1. GitLab selects an eligible runner with the `privileged-dind` tag.
2. The runner starts the job container from `docker:27.5.1-cli`.
3. The runner starts the `docker:27.5.1-dind` service with alias `docker`.
4. The Docker daemon generates certificates in the shared directory.
5. The job runs `docker info` to verify connectivity to the daemon.
6. The job logs in to GitLab Container Registry using GitLab-provided variables.
7. The job builds the image from the Dockerfile and tags it with the commit SHA.
8. The job pushes the image to the registry.

Using the commit SHA as a tag ties the image to a specific source revision. If human-readable tags such as `latest` or version tags are desired, add them according to release policies; do not rely solely on a mutable tag as the unique identifier.

`CI_REGISTRY_USER` and `CI_REGISTRY_PASSWORD` are credentials supplied by GitLab to the job to authenticate against the project's Container Registry. Never print passwords to logs or pass these credentials into the image via Docker build arguments. If the Dockerfile needs secrets at build time, use an appropriate BuildKit secret mechanism.

The sample job pushes only on the default branch. For merge request pipelines, run lint or validation builds without pushing images or exposing release credentials. Design rules and runner permissions so unreviewed code cannot use privileged runners.

## 8. Narrowing Privileges with Rootless Docker-in-Docker

GitLab Runner supports scoped privileged settings for rootless DinD. Instead of enabling `privileged = true` for every container created by the runner, you can allow only specified rootless service images to run privileged.

Example Docker executor configuration:

```toml
[[runners]]
  executor = "docker"

  [runners.docker]
    privileged = false
    services_privileged = true
    allowed_privileged_services = [
      "docker.io/library/docker:*-dind-rootless",
      "docker.io/library/docker:dind-rootless",
      "docker:*-dind-rootless",
      "docker:dind-rootless"
    ]
```

The job then uses an allowlisted rootless DinD service:

```yaml
build_rootless_dind:
  stage: package
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind-rootless
      alias: docker
  variables:
    DOCKER_HOST: "tcp://docker:2376"
    DOCKER_TLS_CERTDIR: "/certs"
  script:
    - docker info
    - docker build --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
```

Certificate volumes and TLS must be configured according to the executor, runner version, and chosen rootless image. Only service images matching the allowlist run privileged; the job container and other services remain unprivileged.

Rootless DinD reduces the daemon's privileges and narrows the scope of containers requiring elevated rights. However, it is not an absolute security guarantee. The runner must still allow required kernel operations, the rootless image must be trusted, and jobs still need project/branch restrictions. Pin specific rootless images and test against your GitLab Runner version.

## 9. Alternatives When You Do Not Want to Enable Privileged Mode

Not every pipeline needs a full Docker daemon. GitLab supports several ways to build container images with differing security requirements:

| Option | Requires Privileged? | Characteristics | When Suitable |
|---|---|---|---|
| Standard Docker-in-Docker | Yes | Docker CLI controls a job-private daemon; familiar Docker workflow | Dedicated runners, trusted builds requiring Docker Engine |
| Scoped Rootless DinD | Allowlisted rootless service runs privileged | Narrows which containers receive elevated privileges | Need DinD compatibility while reducing privilege scope |
| Rootless BuildKit | No privileged container needed | Builds images without a Docker daemon; uses `buildctl-daemonless.sh` | Prioritize least privilege and building images from Dockerfiles |
| Rootless Buildah | Typically no privileged needed | Builds/pushes OCI images using Buildah | Want to replace Docker CLI with a rootless build tool |
| Rootless Podman | Typically no privileged needed | Runtime and build tool compatible with many OCI workflows | Linux environments supporting Podman |
| Docker socket binding | No privileged flag for the job | Job controls the host Docker daemon via socket | Only when accepting that the job has very high privileges on the host |

### Rootless BuildKit

Rootless BuildKit is a strong candidate when the goal is simply building and pushing images. It requires neither a nested Docker daemon nor a privileged container, though the runner must permit the system calls needed to create user namespaces and mounts.

Example:

```yaml
build_image_rootless:
  stage: package
  image:
    name: moby/buildkit:rootless
    entrypoint: [""]
  variables:
    BUILDKITD_FLAGS: "--oci-worker-no-process-sandbox"
  before_script:
    - mkdir -p "$HOME/.docker"
    - echo "{\"auths\":{\"$CI_REGISTRY\":{\"username\":\"$CI_REGISTRY_USER\",\"password\":\"$CI_REGISTRY_PASSWORD\"}}}" > "$HOME/.docker/config.json"
  script:
    - |
      buildctl-daemonless.sh build \
        --frontend dockerfile.v0 \
        --local context=. \
        --local dockerfile=. \
        --output type=image,name=$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA,push=true
```

Setting `entrypoint: [""]` is required for the rootless BuildKit image so the runner executes the job script rather than letting the entrypoint start an idle daemon. `BUILDKITD_FLAGS` configures BuildKit for rootless operation. Self-managed runners may need selective seccomp adjustments to permit required system calls; avoid setting `seccomp:unconfined` just to make errors disappear, as that weakens kernel protection. If runner adjustments are not possible, consider rootless Buildah.

### Docker Socket Binding

Socket binding mounts the host's Docker socket into the job, e.g., `/var/run/docker.sock`. The job can invoke the host daemon directly without a DinD service. However, anyone controlling the Docker socket can typically spawn containers with very high privileges and access host resources. Multiple jobs also share the same daemon, images, volumes, and networks; one job can interfere with another.

Therefore, socket binding is not an isolation-equivalent substitute for DinD. Use it only on dedicated runners, for trusted code, and when the organization explicitly accepts control over the host Docker daemon.

## 10. DinD Storage, Caching, and Performance

Each DinD job usually starts a fresh daemon. This avoids conflicts between jobs, but it also means layer caches inside the daemon do not persist across runs. Subsequent builds may have to re-pull base images and rebuild layers.

Operational aspects to manage:

- **Disk space:** building large images creates many layers and temporary containers; monitor disk space on the runner host and DinD service.
- **Layer caching:** if caching across jobs is needed, use BuildKit/Buildx with registry cache rather than expecting the daemon to retain layers.
- **Storage driver:** use a Docker-supported storage driver compatible with the kernel; monitor for overlay filesystem errors and disk usage.
- **Concurrency:** multiple concurrent daemons increase CPU, memory, and disk I/O; cap parallel jobs.
- **Certificate volume:** avoid a single certificate directory that multiple concurrent jobs might overwrite if the runner persists volumes across builds.
- **Cleanup:** prefer ephemeral VMs; if using long-lived hosts, establish cleanup procedures for images/containers/volumes and monitor disk usage.
- **Build context:** use `.dockerignore` to exclude `node_modules`, old build directories, log files, and unneeded data from the context.

If a runner uses a persistent TLS certificate volume with high concurrency, GitLab also documents using a Unix socket on an ephemeral volume shared between the job and the DinD service. This avoids multiple jobs writing into a persistent certificate directory. Follow the exact pattern suited to your runner version and executor.

## 11. Common Error Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `Cannot connect to the Docker daemon` | Wrong `DOCKER_HOST`, service not ready, or wrong alias | Check alias `docker`, port 2376/2375, and `docker info` |
| `x509: certificate` or TLS handshake error | Certificates not shared or mismatched TLS variables | Check `/certs/client` mount, `DOCKER_TLS_CERTDIR`, `DOCKER_CERT_PATH` |
| `permission denied` on daemon startup | Runner lacks privileged mode or incomplete rootless config | Check `config.toml`, allowed services list, and runner logs |
| `operation not permitted` with rootless BuildKit | Seccomp or kernel blocks required system calls | Check `BUILDKITD_FLAGS`, seccomp policy, and user namespaces |
| Service health check timeout | Wrong health check port or slow daemon startup | Set `HEALTHCHECK_TCP_PORT` to the correct port and check service logs |
| `no space left on device` | Image layers, build context, or temporary containers filled disk | Check runner disk and storage limits |
| `unauthorized` on push | Invalid credentials or missing registry push permission | Check `CI_REGISTRY`, `CI_REGISTRY_USER`, `CI_REGISTRY_PASSWORD`, and push rights |
| Docker CLI incompatible with daemon | CLI and DinD versions out of sync | Pin both images to the same version and check `docker version` |

During investigation, you can add non-secret diagnostic commands:

```yaml
before_script:
  - docker version
  - docker info
  - echo "Docker host: $DOCKER_HOST"
```

Never print all environment variables or certificate private keys into job logs. If service logs are needed, enable debugging only in a test environment and verify the service does not log credentials.

## 12. Hands-On Lab: Setting Up DinD with a Dedicated Runner

Perform this in a test project. Do not use shared production runners and do not supply production secrets for this lab.

**Step 1 — Check the executor.**

Determine whether the runner uses the Docker executor or Kubernetes executor. Verify runner administration access and the ability to configure privileged mode.

**Step 2 — Create a test runner.**

Configure a dedicated runner with tag `privileged-dind`. Lock the runner to the test project and restrict it to protected branches. Enable privileged mode per the executor and mount the certificate directory.

**Step 3 — Declare the job image and service.**

Use a Docker CLI image and a DinD service with matching versions. Set alias `docker` and configure `DOCKER_HOST` to TLS port 2376.

**Step 4 — Verify TLS.**

Run `docker version` and `docker info`. Confirm the client connects to the daemon. Temporarily change the port or remove the certificate mount on a test branch to observe the connection error.

**Step 5 — Build an image.**

Create a small Dockerfile and build the image tagged with the commit SHA. Run a simple test container and verify the command completes successfully.

**Step 6 — Push to a test registry.**

Log in using CI/CD variables or predefined variables. Push the image to the project's Container Registry. Verify the tag appears and no passwords were printed to logs.

**Step 7 — Verify permission boundaries.**

Trigger a pipeline from an unprotected branch or test merge request. Confirm that the privileged runner does not pick up the job and release secrets are not exposed.

**Step 8 — Try the rootless approach.**

Configure the runner with `services_privileged` and `allowed_privileged_services`, allowing only rootless DinD images. Re-run the build and compare compatibility, logs, and runner privileges.

**Step 9 — Try rootless BuildKit.**

Use `moby/buildkit:rootless` to build and push an image. Observe the runner's system call requirements and compare the configuration effort against DinD.

Upon completion, learners should be able to explain:

1. Which containers hold the Docker CLI and Docker daemon in DinD?
2. Why does the Docker executor typically require `privileged = true` to run DinD?
3. How does privileged mode alter the host's security boundaries?
4. Why does TLS not eliminate the risks of privileged mode?
5. Why must we use the `docker` alias and `DOCKER_HOST` instead of `localhost`?
6. How do `services_privileged` and `allowed_privileged_services` narrow privileges?
7. When should rootless BuildKit be chosen over DinD?
8. Why is Docker socket binding not equivalent to a dedicated daemon per job?

## 13. Design Principles

Treat privileged runners as high-security assets. Enable this privilege only when a pipeline genuinely requires a nested Docker daemon; restrict runners to trusted projects and branches; prefer ephemeral VMs; pin image versions; enforce TLS; and control secrets, networks, volumes, and host resources.

If you only need to build images from a Dockerfile, evaluate rootless BuildKit or Buildah before granting privileged mode. When a full Docker workflow is required, DinD remains practical, provided runner governance and isolation boundaries are designed as part of the CI/CD architecture.

## 14. Conclusion

Docker-in-Docker enables a job to use a Docker daemon running in a dedicated service container. Configuration typically requires the Docker or Kubernetes executor, privileged mode, service connectivity via an alias and TLS, and a shared certificate volume between client and daemon.

Privileged mode is an important technical requirement, but it increases risk to the host. Dedicate separate runners to trusted code, protect branches and secrets, prefer ephemeral environments, restrict privileged services, and consider rootless DinD or rootless BuildKit where appropriate. Configuring both Docker and runner permissions properly enables pipelines to package images reliably while keeping isolation risks under control.

## References

- [GitLab Docs: Use Docker-in-Docker](https://docs.gitlab.com/ci/docker/docker_in_docker/)
- [GitLab Docs: Docker executor](https://docs.gitlab.com/runner/executors/docker/)
- [GitLab Docs: Security for self-managed runners](https://docs.gitlab.com/runner/security/)
- [GitLab Docs: Build Docker images with BuildKit](https://docs.gitlab.com/ci/docker/using_buildkit/)
- [Docker Docs: Runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/#runtime-privilege-and-linux-capabilities)
