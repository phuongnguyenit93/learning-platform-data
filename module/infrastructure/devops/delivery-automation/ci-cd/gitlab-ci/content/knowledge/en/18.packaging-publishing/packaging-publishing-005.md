# Unprivileged Image Building Options by Environment

Pipelines frequently need to build container images from a Dockerfile and push them to a registry for deployment. A familiar approach is Docker-in-Docker (DinD), but this model typically requires enabling `privileged` mode on the Runner. That mode relaxes container isolation boundaries and increases the impact if code inside the job is compromised or exploited.

GitLab CI/CD offers ways to build images without enabling `privileged`, notably rootless BuildKit and Buildah. Some environments can also use rootless Podman or a host Docker daemon, though access to the daemon must be evaluated as equivalent to host control. The right choice depends on the executor, kernel policies, user namespace support, credential management, and source code trust level.

This lesson belongs to the module on designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, covering jobs, stages, rules, and runners through to building, testing, packaging, and deploying. Within the Packaging and Publishing chapter, learners compare image-building approaches by environment, configure builders, push images to registries, and identify cases where disabling `privileged` still leaves elevated risk.

## Learning Objectives

After this lesson, learners can:

- Explain why Docker-in-Docker typically requires `privileged` mode and the risks of that privilege.
- Distinguish daemonless/rootless builders from using a host Docker daemon.
- Choose between rootless BuildKit, Buildah, or Podman based on the executor and environment policies.
- Configure jobs to build and push images to the GitLab Container Registry.
- Identify requirements around user namespaces, seccomp, AppArmor, and storage drivers.
- Distinguish `privileged: false` from a true security boundary.
- Manage credentials, caches, and Dockerfiles to reduce secret exposure during builds.

## Understanding Privileged Mode and Docker-in-Docker

Docker-in-Docker typically runs a Docker daemon inside a job-associated container. For this daemon to spawn containers, manage namespaces, and mount filesystems and devices, the Runner usually must grant privileged mode to the DinD service. A common configuration looks like:

~~~yaml
image: docker:cli
services:
  - name: docker:dind
    command: ["--tls=false"]
variables:
  DOCKER_HOST: tcp://docker:2375
  DOCKER_TLS_CERTDIR: ""
build_image:
  script:
    - docker build -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
~~~

The YAML snippet above merely illustrates the DinD model; to work, the Runner must be configured by an administrator to permit privileged containers. Enabling this privilege resides in the Runner configuration, not as an attribute a job can toggle on or off via `.gitlab-ci.yml`.

`privileged` grants containers access much closer to the host than standard containers. A malicious Dockerfile or script could attempt to exploit the daemon, kernel, or exposed devices. Consequently, shared privileged Runners should not be used for source code from forks or untrusted merge requests.

Disabling `privileged` is not automatically safe either. If the host's Docker socket is mounted into a job, the job can instruct the host daemon to launch containers with elevated rights or mount host filesystems. Access to the Docker socket is generally equivalent to controlling the host. Distinguish carefully among:

- **Daemonless/rootless builders:** build images within the job environment using mechanisms that do not require a privileged Docker daemon.
- **Docker socket binding:** the job uses the host Docker daemon via a socket; the job container does not need privileged enabled, yet daemon control remains very powerful.
- **Shell executor:** Docker commands run directly under the Runner's OS user account; that account's permissions determine control over the daemon.

## Environment Selection Map

| Runner Environment | Commonly Considered Options | Prerequisites and Caveats |
|---|---|---|
| Docker executor on Linux | Rootless BuildKit or rootless Buildah | Without privileged enabled; Runner must still allow required syscalls/user namespaces |
| Kubernetes executor on Linux | Rootless BuildKit or rootless Buildah inside pods | Check Pod Security, seccomp, AppArmor, user namespaces, volumes, and storage |
| Shell executor on Linux | Rootless BuildKit, rootless Podman, or Buildah run directly | Configure host user permissions and storage; isolate Runner from untrusted workloads |
| Docker executor with Docker socket | Docker CLI connecting to host daemon | No privileged flag needed, but the socket grants very high access; use only on dedicated, trusted Runners |
| Windows Runner | Docker CLI via Docker Engine named pipe | Does not use the Linux rootless model; pipe access can also grant control over the host daemon |

The two options directly documented by GitLab for building images without privileged mode are rootless BuildKit and Buildah. Rootless Podman can be suitable when an organization has standardized on Podman, provided user namespace and storage configurations are verified on the specific Runner.

## Rootless BuildKit

BuildKit is the image-building engine used by Docker. Rootless mode runs the builder without a Docker daemon and without requiring privileged mode on the job container. It is well-suited when you want to continue using Dockerfiles, registries, and caches within existing workflows.

### Environment Prerequisites

Rootless BuildKit requires a kernel and security policies that allow features used by the rootless builder, including user namespaces and certain mount operations. On self-managed Docker executors, seccomp or AppArmor profiles may block required syscalls even when privileged is off.

GitLab provides examples using the `moby/buildkit:rootless` image, the `BUILDKITD_FLAGS` variable, and the `buildctl-daemonless.sh` command. Depending on the environment, the `--oci-worker-no-process-sandbox` flag may be needed to run the builder inside a container. This flag partially reduces process isolation inside the worker; use it only when you understand the impact and run code matching the Runner's trust level.

If BuildKit reports `operation not permitted`, check blocked syscalls, user namespaces, Runner configuration, and AppArmor. Do not resolve this broadly by setting `seccomp:unconfined`; adjust profiles selectively or pick a builder compatible with current policies.

### Example Build and Push to GitLab Container Registry

GitLab provides `CI_REGISTRY`, `CI_REGISTRY_IMAGE`, `CI_REGISTRY_USER`, and `CI_REGISTRY_PASSWORD` for jobs to authenticate with the project's Container Registry. The following example uses rootless BuildKit:

~~~yaml
build_image:
  stage: build
  image:
    name: moby/buildkit:rootless
    entrypoint: [""]
  variables:
    BUILDKITD_FLAGS: --oci-worker-no-process-sandbox
  script:
    - |
      set +x
      mkdir -p "$HOME/.docker"
      auth="$(printf '%s:%s' "$CI_REGISTRY_USER" "$CI_REGISTRY_PASSWORD" | base64 | tr -d '\n')"
      printf '{"auths":{"%s":{"auth":"%s"}}}\n' "$CI_REGISTRY" "$auth" > "$HOME/.docker/config.json"

      buildctl-daemonless.sh build \
        --frontend dockerfile.v0 \
        --local context=. \
        --local dockerfile=. \
        --output "type=image,name=${CI_REGISTRY_IMAGE}:${CI_COMMIT_SHA},push=true"
~~~

Key steps:

1. Use the rootless BuildKit image and clear its default entrypoint so GitLab Runner executes the job script.
2. Create a Docker config in the job's home directory so BuildKit can authenticate with the registry.
3. Invoke `buildctl-daemonless.sh` to start the builder for the build and exit afterward.
4. Read the Dockerfile and build context from the project directory.
5. Push the image tagged with the commit SHA so every commit has a distinct identifier.

`CI_REGISTRY_PASSWORD` is a short-lived job-scoped credential; do not print its value or the config file to logs. If using an external registry, store credentials in protected CI/CD variables or use workload identity mechanisms supported by the registry. For pipelines from forks, do not supply push credentials for internal registries when the source code is untrusted.

### Caching and Multi-Platform Builds

BuildKit supports caching and multi-platform builds. Caches can be exported to a registry or an environment-appropriate cache backend. Scope cache keys by project, branch, or purpose, avoiding sharing incompatible build data across workloads with different trust levels.

Multi-platform builds may require QEMU/binfmt or builders supporting the target architectures. These components sometimes require host or cluster configuration. Do not assume adding `--platform` alone enables every Runner to build for other architectures.

## Rootless Buildah

Buildah creates OCI/Docker images without a Docker daemon. Buildah can be used in the Docker executor or Kubernetes executor, provided the environment permits user namespaces and required storage operations.

With nested container Runners, the `vfs` storage driver is often more compatible than overlay-on-overlay. `vfs` can consume more disk space and run slower, but it avoids issues when the builder's filesystem sits atop the host's overlay filesystem. If the environment supports `fuse-overlayfs` or suitable rootless overlay, evaluate it to improve performance.

### Example Build and Push

~~~yaml
build_with_buildah:
  stage: build
  image: quay.io/buildah/stable
  variables:
    STORAGE_DRIVER: vfs
    BUILDAH_FORMAT: docker
  script:
    - |
      set +x
      image_tag="$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
      printf '%s' "$CI_REGISTRY_PASSWORD" |
        buildah login --username "$CI_REGISTRY_USER" --password-stdin "$CI_REGISTRY"
      buildah bud --format "$BUILDAH_FORMAT" -t "$image_tag" .
      buildah push "$image_tag"
~~~

The job logs in to the registry passing the password via stdin, builds the image from the Dockerfile at the repository root, and pushes it to the registry. In production environments, pin the builder image by tested version or digest rather than relying on a mutable tag.

### When to Choose Buildah?

Buildah is suitable if a team wants a daemonless tool that works directly with OCI images and pairs naturally with the Podman ecosystem. Verify host or pod rootless configuration, UID/GID mappings, storage driver, and storage directory permissions. If the environment lacks user namespace or required mount support, builds can fail even without privileged enabled.

## Rootless Podman

Podman can build and push images without a central daemon. In rootless mode, Podman relies on user namespaces and per-user storage. This is a natural choice if operations teams have already standardized on Podman across developer workstations and build hosts.

Example job commands when the builder image includes Podman and the host is prepared for rootless operation:

~~~sh
set +x
printf '%s' "$CI_REGISTRY_PASSWORD" |
  podman login --username "$CI_REGISTRY_USER" --password-stdin "$CI_REGISTRY"
podman build --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
podman push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
~~~

Rootless Podman requires user namespaces, subordinate UID/GID ranges (subuid/subgid), and a compatible storage driver. In a container executor, this setup does not appear automatically just because the image contains the `podman` binary. Administrators must prepare the Runner and host; test building a representative Dockerfile before rolling out across projects.

## Using a Docker Socket or Shell Executor

Some organizations want to keep standard `docker build` commands and use the Docker daemon already installed on the host. This can be done in two ways:

- **Docker socket binding:** mount `/var/run/docker.sock` from the host into the job container, then use the Docker CLI to send commands to the daemon.
- **Shell executor:** install the Docker CLI on the Runner host and grant the `gitlab-runner` account access to the Docker daemon.

Example Runner configuration for socket binding (set by an administrator in `config.toml`, not in `.gitlab-ci.yml`):

~~~toml
[runners.docker]
  privileged = false
  volumes = ["/var/run/docker.sock:/var/run/docker.sock", "/cache"]
~~~

Jobs can run `docker build` and `docker push` using the CLI. Even though `privileged = false`, the socket allows the job to control the host daemon. A job with this access can ask the daemon to mount host filesystems or launch containers with dangerous configurations. Hence, socket binding is not a rootless solution and is unsuitable for Runners accepting untrusted code.

With the Shell executor, the Runner account typically needs Docker socket access or membership in the `docker` group. Group membership is usually equivalent to root privileges on the host. Use it only on dedicated machines, segregate projects by trust level, do not run merge requests from untrusted sources, and clean workspaces regularly.

## Kubernetes Executor

The Kubernetes executor creates a pod for each job. Pods can run rootless BuildKit or Buildah without requiring privileged pods, but the cluster must allow the builder to perform necessary operations.

Before deploying, check:

- Whether Pod Security Admission or equivalent policies allow user namespaces and the required security context settings.
- Whether seccomp and AppArmor block syscalls or mounts required by the builder.
- Whether `runAsNonRoot`, `runAsUser`, `allowPrivilegeEscalation`, and capabilities are compatible with the builder image.
- Whether volumes and storage provide sufficient space, write permissions, and post-job cleanup.
- Whether network policies allow pulling base images and pushing to the target registry.

Do not fix failures by setting pods to `privileged: true` or stripping all security profiles without evaluation. If cluster policies cannot accommodate a builder's requirements, select a compatible builder or a dedicated Runner group with appropriate security boundaries.

## Windows Runner

On Windows, the typical approach is the Docker CLI connecting to Docker Engine via a named pipe. This differs from Linux rootless BuildKit. A job may not require `privileged` in the Linux sense, yet pipe access can still grant control over the daemon on the Windows host.

If you need to build Windows container images, use a Windows Runner and a Docker Engine compatible with the target container type. Grant pipe access only to dedicated Runners and trusted projects; do not treat the absence of a privileged flag as an isolation guarantee.

## Comparing Builders

| Option | Docker Daemon | Job Requires Privileged? | Strengths | Limits to Check |
|---|---|---|---|---|
| Rootless BuildKit | No | No | Supports Dockerfiles, caching, multi-platform builds | User namespaces, syscalls, seccomp/AppArmor; no-process-sandbox flag reduces process isolation |
| Rootless Buildah | No | No | Daemonless, supports OCI images, fits Podman ecosystem | UID/GID mapping, storage driver; `vfs` can be slow and storage-heavy |
| Rootless Podman | No central daemon | No | Familiar build/push CLI, fits Podman ecosystem | Requires host or pod preparation for user namespaces and storage |
| Docker socket binding | Yes, host daemon | No privileged flag needed | Preserves existing Docker CLI workflow | Socket grants very high host privileges; not for untrusted workloads |
| Shell executor + Docker | Yes, host daemon | No job container to mark privileged | Simple if host already runs Docker | Runner account's Docker privileges nearly equal root |
| Docker-in-Docker | Daemon in service container | Usually yes | Familiar Docker workflow, per-job daemon | Requires privileged on Runner; larger attack surface |

No builder is automatically secure in every configuration. Security boundaries also depend on the Runner host, kernel, user namespaces, syscall profiles, registry access rights, Dockerfile contents, and commit trust level.

## Note on Kaniko

Kaniko used to be a popular option for building images from Dockerfiles without a Docker daemon or privileged mode. However, the original `GoogleContainerTools/kaniko` repository was archived on June 3, 2025, and placed in read-only mode. Therefore, do not default to old upstream images for new projects without evaluating maintenance status and security updates.

Maintained forks exist, each with its own release cadence, image source, and support policy. If systems currently use Kaniko, inventory versions, image sources, security patches, and migration plans. For new deployments, evaluate rootless BuildKit or Buildah per current GitLab documentation.

## Managing Credentials and Build Content

Unprivileged builders can still leak secrets if Dockerfiles, scripts, or logs handle them improperly. Core principles:

- Use `CI_REGISTRY_USER` and `CI_REGISTRY_PASSWORD` or protected credentials to log in to registries.
- Do not write passwords, tokens, or auth file contents to logs.
- Do not pass secrets via `ARG` or `ENV` in a Dockerfile, as values can appear in image metadata or layers.
- With BuildKit, use secret mounts for data needed only during a single build step, such as `.npmrc` or dependency-download credentials.
- Use `.dockerignore` to exclude `.env` files, private keys, `.git` directories, and unneeded data from the build context.
- Pin base images by digest or tested version to reduce unexpected changes.
- Allow pushing release tags only from protected branches or protected tags.
- Scan images and inspect components before promoting to deployment environments.

Example BuildKit secret mount in a Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22
WORKDIR /app
COPY package*.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci
COPY . .
RUN npm run build
~~~

The build command must pass the secret file using BuildKit syntax, e.g., `--secret id=npmrc,src="$NPMRC_FILE"`. The secret mount exists only during the specified `RUN` step and is not persisted into a layer like a regular `COPY`. Even so, scripts inside that step could still print or copy the secret; trust the Dockerfile and restrict job permissions.

## Choosing an Option Based on Requirements

Use the following questions to select a builder:

1. **Does the Runner permit user namespaces and required syscalls?** If yes, try rootless BuildKit first; if not, evaluate rootless Buildah or adjust the Runner in a controlled manner.
2. **Does the project need full Dockerfile compatibility and advanced caching?** BuildKit is usually a good fit.
3. **Does the organization already use Podman/Buildah?** Sharing tooling reduces differences between developer machines and CI.
4. **Are Windows containers required?** Use a Windows Runner and an appropriate Docker Engine; control named pipe permissions.
5. **Is untrusted code present in the pipeline?** Never expose Docker sockets, Shell host daemons, or sensitive push credentials to those jobs.
6. **Is keeping the Docker CLI mandatory?** Socket binding can preserve legacy workflows, but only on dedicated and trusted Runners.

## Safe Rollout Procedure

When migrating away from privileged DinD to another option, proceed in order:

1. Document the current executor, Runner version, OS, kernel, and storage setup.
2. Classify pipelines by trust level across branches, merge requests, forks, and release tags.
3. Choose a builder and check requirements for user namespaces, seccomp, AppArmor, UID/GID mapping, and storage.
4. Provision a test Runner without privileged enabled, locked to a project, and without a mounted Docker socket.
5. Build a representative image, including Dockerfile steps with mounts, caching, or dependency fetching.
6. Authenticate against the registry with short-lived credentials; verify image tags and digests after pushing.
7. Inspect logs, layers, and image metadata to ensure no secrets were written into the image.
8. Test failed builds, cache misses, parallel builds, and builds from unprotected refs.
9. Measure build times, CPU/memory/disk usage, and failure rates before scaling out.
10. Migrate projects in waves and decommission legacy privileged configurations once no jobs require them.

## Common Errors and Troubleshooting

### Rootless BuildKit Reports operation not permitted

Check user namespaces, seccomp, AppArmor, and required syscalls. Verify `BUILDKITD_FLAGS` for your environment. Do not use `seccomp:unconfined` as a default fix; permit needed syscalls with a selective profile or try another builder.

### Buildah Storage or Overlay Errors

In nested container environments, try `STORAGE_DRIVER: vfs`. Check disk space and write permissions. If better performance is needed, evaluate `fuse-overlayfs` or a host-supported storage driver.

### Unable to Push Image

Check `CI_REGISTRY`, `CI_REGISTRY_USER`, `CI_REGISTRY_PASSWORD`, project push permissions, and image path. Ensure the registry config is properly formatted and not printed to logs.

### Image Builds Successfully but Misses Files

Check the build context, `COPY`, `.dockerignore`, and working directory. Files outside the build context cannot be referenced normally by a Dockerfile.

### Unprivileged Job Still Has Host Access

Check whether the Runner mounts the Docker socket, host paths, or sensitive devices. Check Shell executor account permissions. Remove socket binding from Runners handling untrusted workloads.

### Secret Appears in Image Layer or Logs

Do not use `ARG`/`ENV` to pass secrets. Use BuildKit secret mounts or appropriate secret mechanisms. If credentials were exposed, revoke or rotate them and audit images/tags/artifacts containing copies.

## Key Takeaways

- Docker-in-Docker typically requires a privileged Runner; this is a Runner-level setting, not an option a job can enable itself.
- Rootless BuildKit and Buildah can build/push images without a privileged Docker daemon.
- Rootless builders still require compatible kernels, user namespaces, storage, and syscall profiles.
- Docker socket binding does not enable the privileged flag yet grants very high access to the host daemon; never use it for untrusted code.
- Shell executors carry Docker privileges nearly equivalent to root if the Runner account controls the daemon.
- Kubernetes requires verifying Pod Security, seccomp, AppArmor, volumes, and network policies.
- Upstream `GoogleContainerTools/kaniko` was archived in June 2025; evaluate maintenance status before continuing to use it.
- Never pass secrets via Dockerfile `ARG`/`ENV`; use secret mounts, restrict build contexts, and control push permissions.

## Self-Check Questions

1. Why does Docker-in-Docker typically require privileged mode, and what are the risks of this configuration?
2. How does rootless BuildKit differ from Docker socket binding in terms of security boundaries?
3. When rootless BuildKit reports `operation not permitted`, which configuration layers should be checked?
4. Why does Buildah often use `vfs` in nested container environments, and what is the trade-off of this choice?
5. A job has `privileged: false` yet has the Docker socket mounted. Why does that job still wield very high privileges on the host?

## References

- [GitLab: Build Docker images with BuildKit](https://docs.gitlab.com/ci/docker/using_buildkit/)
- [GitLab: Use Docker to build Docker images](https://docs.gitlab.com/ci/docker/using_docker_build/)
- [GoogleContainerTools/kaniko: repository archive notice](https://github.com/GoogleContainerTools/kaniko)
