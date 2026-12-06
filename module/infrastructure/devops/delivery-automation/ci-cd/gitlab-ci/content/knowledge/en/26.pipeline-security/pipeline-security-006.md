# Isolating the Docker Socket, Host Resources, and Internal Networks

This lesson belongs to the **Pipeline Security** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides learners through designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery securely.

GitLab Runner typically runs jobs in containers to provide a consistent build environment. However, containers do not automatically create an absolute security boundary. If a job has the host Docker socket mounted, runs in privileged mode, mounts host directories, or can reach internal networks, pipeline commands can break out of intended boundaries and impact the host, data, or other services.

Pipeline isolation requires controlling three dimensions simultaneously: container runtime control, host resources, and network connectivity. The isolation level must match the trustworthiness of the source code, especially for pipelines running from uncontrolled merge requests or forks.

## 1. Security Boundaries of a CI Job

A CI job can interact with multiple infrastructure layers:

1. **Processes inside the job:** scripts, compilers, test runners, and build tools.
2. **Container runtime:** Docker Engine, containerd, or the runtime used by the executor.
3. **Runner host:** kernel, filesystem, CPU, RAM, devices, and other containers.
4. **Network:** GitLab, registries, test services, internal APIs, databases, and cloud endpoints.
5. **Credentials:** tokens, registry credentials, SSH keys, and secrets granted to the job.

When a job runs untrusted code, assume that code may try to read files, scan the network, exhaust resources, or exploit permissions provided by the environment. The goal of isolation is to confine the job's blast radius to its workspace and authorized services.

```mermaid
flowchart TD
    A[GitLab pipeline job] --> B[Container or executor]
    B --> C[Docker socket / runtime API]
    B --> D[Host kernel and filesystem]
    B --> E[CPU, RAM, PID, and disk]
    B --> F[Network and internal services]
    C --> G[Other containers or host]
    D --> H[Files and credentials on Runner]
    F --> I[Registry, database, API, metadata]
```

The diagram shows that a job container can still impact external layers if given corresponding access paths. Isolation is not just picking `image:` in `.gitlab-ci.yml`; you must also configure the Runner, executor, host, and network.

## 2. Why Is the Docker Socket a Highly Sensitive Privilege?

The Docker daemon typically listens on the Unix socket `/var/run/docker.sock`. The Docker CLI connects to the socket to instruct the daemon to create, run, stop, or remove containers, networks, volumes, and images.

When configuring a Runner to mount the host socket into job containers:

```toml
[runners.docker]
  volumes = ["/var/run/docker.sock:/var/run/docker.sock", "/cache"]
```

This is an unsafe Runner configuration for untrusted jobs; `volumes` is declared in the Runner's `config.toml`, not as a per-job keyword in `.gitlab-ci.yml`. The job can send commands to the host's Docker daemon. Anyone able to control the daemon can typically create a new container with high privileges, mount the host filesystem, and access data outside the workspace. Thus, access to the Docker socket is generally equivalent to very high administrative privilege on the Runner host.

Key risks include:

- Reading or modifying files on the host via newly created containers with bind mounts.
- Accessing filesystems, networks, or other containers managed by the same daemon.
- Deleting shared containers, volumes, images, or networks, disrupting other jobs.
- Reading cached data, credentials, or artifacts left on the host if an access path exists.
- Creating privileged containers or attaching devices to escalate privileges on the host.

Adding a job user to the `docker` group can grant equivalent daemon control. Do not treat the socket as an ordinary file whose read/write permissions merely need tuning; permission to send commands over the socket is permission to control the runtime.

## 3. Avoid Mounting the Docker Socket into Untrusted Jobs

The safe rule is never to mount `/var/run/docker.sock` into jobs running untrusted code. In particular, never grant a shared Runner's socket to merge request pipelines from forks or unreviewed branches.

If a tool needs to build container images, choose build methods that do not require controlling the host Docker daemon, such as:

- BuildKit in rootless mode.
- Buildah or Podman in rootless mode when the Runner environment supports the required user namespaces and storage drivers.
- A separate remote builder using scoped credentials and accepting requests only from authorized pipelines.
- A dedicated, ephemeral build service destroyed after each pipeline.

Choosing a builder requires checking kernel, user namespace, storage, seccomp, and executor permission requirements. Rootless reduces the privilege scope of the daemon/build process but does not eliminate all risks; jobs still need resource, network, and credential restrictions.

### Example: Building Images with Rootless BuildKit

The following example produces an OCI image archive as an artifact without mounting the host Docker socket:

```yaml
build_container_image:
  stage: build
  image:
    name: moby/buildkit:rootless
    entrypoint: [""]
  script:
    - |
      buildctl-daemonless.sh build \
        --frontend dockerfile.v0 \
        --local context=. \
        --local dockerfile=. \
        --output type=oci,dest=image.tar
  artifacts:
    paths:
      - image.tar
    expire_in: 1 day
```

This example assumes the Runner supports rootless BuildKit's requirements. When pushing to a registry is needed, configure authentication using short-lived credentials or a Docker config file created securely inside the job; never put tokens in Dockerfiles, visible command lines, or artifacts. Pin the builder image by digest in production pipelines and test the configuration with your active GitLab Runner version.

## 4. Docker-in-Docker and Privileged Mode

Docker-in-Docker (DinD) runs a separate Docker daemon in a service container so the job can point the Docker CLI at that daemon. Traditional configurations typically require the DinD service to run in privileged mode:

```yaml
build_image_dind:
  image: docker:27-cli
  services:
    - name: docker:27-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
  script:
    - docker info
    - docker build -t "$CI_PROJECT_PATH:$CI_COMMIT_SHA" .
```

This `.gitlab-ci.yml` snippet only illustrates the client connecting to the DinD service. For TLS to work, the Runner must share the client certificate directory `/certs/client` in the Docker executor configuration. The Runner must also be configured to allow privileged services under appropriate policy; never enable `privileged = true` on a Runner shared with untrusted source code.

Example volume entry required in the Docker executor configuration when using DinD's client certificate mechanism:

```toml
[runners.docker]
  volumes = ["/certs/client", "/cache"]
```

The `/certs/client` path is shared between the job container and the service container so the Docker CLI can read the certificates. This setting is only one part of a DinD setup; privileged permissions must still be restricted to approved Runners/services.

Privileged mode significantly weakens container isolation layers, granting extra capabilities and device access. If a job can control a privileged DinD service, risks to the host increase. DinD also requires proper TLS or isolated networking to prevent unintended clients from controlling the daemon.

If an organization must use DinD:

- Use dedicated, ephemeral Runners accepting jobs only from trusted projects/refs.
- Restrict privileged services to an allowlist of approved images if the Runner version supports `services_privileged` and `allowed_privileged_services`.
- Never use that Runner for merge requests from forks or unreviewed code.
- Enable TLS for client-daemon connections and never expose the daemon port externally.
- Destroy the VM/host or worker after the pipeline to eliminate leftover state.
- Restrict registry access permissions and secrets to only the jobs that require them.

DinD should not be the default choice merely for the convenience of running `docker build`. Compare it against rootless builders or remote builders with narrower privilege scopes.

## 5. Do Not Mount Unnecessary Host Directories and Devices

Docker bind mounts allow containers direct access to paths on the host. For example:

```toml
[runners.docker]
  volumes = ["/cache", "/:/host:ro"]
```

Even a read-only mount can expose sensitive data such as system configuration, usernames, metadata, or files containing credentials. Read-write mounts also permit modifying host data. Never mount the root filesystem `/`, the Runner's home directory, the Docker configuration directory, or directories holding private keys into regular jobs.

Mount only genuinely required paths, such as separately partitioned caches containing no secrets. Job workspaces should be managed by the Runner with appropriate permissions and cleaned up upon completion.

Similarly, do not grant `/dev`, host devices, `/proc`, or `/sys` broadly unless a job has an explicit requirement. Never enable `network_mode = "host"`, `pid_mode = "host"`, or share host namespaces for standard pipelines. These settings weaken the boundary between the container and the host.

## 6. Isolating Host Resources and Container Limits

Without limits, a job can consume excessive CPU, RAM, processes, or disk, causing other jobs on the same Runner to slow down or fail. Linux cgroups help limit and meter CPU, memory, and process counts for a process group/container. Disk requires filesystem quotas or bounded volumes; network requires firewalls, network policies, or egress proxies. These control layers work together to stop a job from exhausting host resources or reaching out-of-scope services.

Important limit categories:

| Resource | Risk if unlimited | Mitigation |
| --- | --- | --- |
| CPU | Infinite loops or parallel compilation starve host CPU | CPU quota/limits, concurrency limits |
| Memory | OOM impacts other jobs or the host | Memory limits, swap policy, and OOM monitoring |
| Process/PID | Fork bombs or spawning excessive processes | PID limits and user/process limits |
| Disk and inode | Logs, caches, or temp files fill the filesystem | Ephemeral volumes, quotas, cleanup, and artifact limits |
| Network | Flooding or excessive data transfers | Egress policies, rate limits, and concurrency limits |
| Shared memory | Consuming `/dev/shm` beyond requirements | Set an appropriate `shm_size` |

Example Docker executor configuration in `config.toml`:

```toml
[[runners]]
  executor = "docker"

  [runners.docker]
    image = "alpine:3.20"
    privileged = false
    volumes = ["/cache"]
    cpus = "2"
    memory = "2g"
    pids_limit = 256
```

This is an illustrative configuration; verify exact option names and value types against your GitLab Runner version. Container limits do not replace host-wide limits. Set Runner concurrency appropriately for total CPU/RAM, monitor disk usage, and avoid letting many jobs contend over a small shared test service.

### Restricting Filesystem and Process Privileges

If build tools permit, run containers as a non-root user with a read-only filesystem and provide only a writable temporary directory. Example with Docker CLI when managing containers directly:

```bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=256m \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --memory 2g \
  --cpus 2 \
  --pids-limit 256 \
  my-build-image@sha256:${APPROVED_IMAGE_DIGEST}
```

These flags illustrate hardening principles; adapt them to your application's file-writing requirements, user ID, cache directories, and capabilities. `APPROVED_IMAGE_DIGEST` must hold a verified image digest, not a mutable tag. Do not copy settings without testing, as some tools need write access outside `/tmp` or specific capabilities.

## 7. Comparing Executors and Isolation Levels

The executor determines how the Runner runs jobs. Isolation levels differ by type:

| Executor | Model | Security notes |
| --- | --- | --- |
| Shell | Scripts run directly on the Runner host | Low isolation; jobs can access resources per Runner user privileges |
| Docker | Each job runs in a container | Has namespaces/cgroups, but shares the host kernel; must restrict mounts, privileged mode, and sockets |
| Kubernetes | Jobs run in a Pod | Can use namespaces, securityContext, resource quotas, and NetworkPolicy; requires proper cluster configuration |
| Instance/VM executor | Jobs run in separate virtual machines | Can provide a stronger boundary if VMs are ephemeral and share no credentials/volumes |

The Docker executor does not mean a job is completely safe. Containers share a kernel with the host; kernel/runtime vulnerabilities or misconfigured mounts/privileged flags can allow boundary escapes. For pipelines from untrusted sources, ephemeral VMs or segregated runners are often more suitable than shared containers on critical hosts.

The Shell executor requires particular caution: a job can read or modify any file accessible to the Runner user. Never run jobs from forks or unreviewed code on Shell Runners holding credentials, source checkouts, or internal system access.

## 8. Grouping Runners by Trust Level

Do not use the same high-privilege Runner for every pipeline type. You can segregate by purpose:

- **Untrusted validation runner:** runs lint/tests for untrusted merge requests; has no production secrets, no Docker socket, no privileged mode, and only necessary egress.
- **Trusted build runner:** runs builds from reviewed/protected branches, with narrowly scoped permissions to push packages or images.
- **Deployment runner:** accepts only approved deployment jobs, with connectivity to target environments and corresponding credentials.

Example using tags to route jobs:

```yaml
lint_untrusted:
  stage: test
  tags:
    - untrusted-docker
  script:
    - ./scripts/lint.sh

publish_image:
  stage: publish
  tags:
    - protected-builder
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-image.sh
```

Tags only select a matching Runner; they do not protect jobs on their own. Configure Runners as protected where appropriate, restrict allowed projects, disable untagged jobs if unneeded, and audit who can edit pipeline/runner settings. Never allow untrusted pipelines to choose tags that route onto high-privilege Runners.

## 9. Isolating Internal Networks

CI jobs typically need to reach GitLab, registries, package repositories, and certain test services. However, if a Runner has broad network connectivity, job code can probe or call other internal services such as production databases, control planes, metadata endpoints, or admin interfaces.

Principles:

- Allow jobs to connect only to required endpoints.
- Never place untrusted Runners on the same flat network as production databases or control planes.
- Use firewalls, security groups, Kubernetes NetworkPolicy, or egress proxies to restrict outbound traffic.
- Never enable host networking or mount sockets just to simplify connectivity.
- Isolate networks per build/job if supported by the executor.
- Restrict access to cloud metadata services and admin endpoints from untrusted jobs.
- Use proper DNS and TLS; never disable certificate verification to work around connection errors.

### Example Permitted Network Flow

```mermaid
flowchart LR
    A[Untrusted Runner] -->|HTTPS allowlist| B[GitLab and dependency registry]
    A -->|DNS and TCP test port| C[Ephemeral test service]
    A -.->|Blocked| D[Production database]
    A -.->|Blocked| E[Cloud metadata/control plane]
    F[Protected deploy Runner] -->|Policy controlled| G[Deployment target]
```

Runners used for merge requests only need access to registries and ephemeral test services. Production connectivity belongs exclusively to protected deploy runners governed by separate policies and credentials.

## 10. Test Services in GitLab CI

GitLab CI can declare `services` to run databases, Redis, or auxiliary services for a job. Service containers are typically placed on the job's network per Runner configuration and accessed via aliases.

Example:

```yaml
integration_tests:
  stage: test
  image: node:22-alpine
  services:
    - name: postgres:16-alpine
      alias: db
    - name: redis:7-alpine
      alias: cache
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: test_user
    POSTGRES_PASSWORD: test-only-password
    DB_HOST: db
    REDIS_HOST: cache
  script:
    - ./scripts/integration-tests.sh
```

This illustrates service aliases; `test-only-password` is strictly for the ephemeral pipeline database and must match the test application's configuration. Test services must use ephemeral data and never point to production databases. Never pass production credentials into job variables just so integration tests can connect.

For the Docker executor, you can enable network-per-build so containers in a job get an isolated network. Verify Runner support and DNS/network configuration. Never share networks containing trusted containers and untrusted jobs if jobs can scan ports or reach out-of-scope services.

## 11. Managing Egress and Sensitive Endpoints

Even when a job cannot connect directly to a production database, it can still try to reach sensitive services via outbound internet or private networks. Explicitly define the list of required destinations:

- GitLab API and GitLab Container Registry.
- Package registries or dependency mirrors.
- Ephemeral test services.
- Deployment endpoints restricted to deploy runners only.
- Secret managers or identity providers when authentication is required.

If using an egress proxy, configure allowlists by hostname/IP and port, log access, and restrict DNS resolution to prevent bypasses. Cloud service IPs can change; prefer private endpoints, service tags, or platform-supported policy mechanisms over stale hardcoded IP ranges.

Do not allow an entire internal subnet just because one job needs one API. If a test database is needed, spin up a dedicated test database/service and open ports only from the corresponding runner/job network.

## 12. Combining Socket, Resource, and Network Security in GitLab CI/CD

A secure pipeline requires both job configuration and Runner infrastructure configuration. Example:

```yaml
stages:
  - validate
  - test
  - build

default:
  image: alpine:3.20
  tags:
    - untrusted-docker

lint:
  stage: validate
  script:
    - ./scripts/lint.sh

unit_tests:
  stage: test
  script:
    - ./scripts/unit-tests.sh

build_archive:
  stage: build
  script:
    - ./scripts/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 1 day
```

This YAML does not mount the Docker socket, request privileged services, or inject deployment credentials into validate/test jobs. The `untrusted-docker` runner tag must be separately configured with minimal volumes, resource limits, and appropriate network policies. If a build job needs to produce a container image, use a rootless builder or hand off to a dedicated runner with restricted permissions.

For production pipelines, create a dedicated deploy job using a protected Runner, protected environment, and credentials scoped strictly to the target environment. Do not use `default` to inject production secrets into every job.

## 13. Handling Caches, Workspaces, and Leftover Data

Caches and workspaces can contain source code, dependencies, build files, and sometimes credentials if scripts mishandle them. On shared Runners, prevent subsequent jobs from reading sensitive data left by previous jobs.

- Use ephemeral workspaces and volumes per job; clean up after job completion.
- Never cache directories containing `.docker/config.json`, `settings.xml` with passwords, SSH keys, or secret files.
- Cache dependencies using controlled keys; never use caches writable by untrusted pipelines and read by trusted release jobs.
- Separate caches by project/ref or trust level where appropriate.
- Cap cache and artifact sizes; set expiration and cleanup policies.
- Use artifacts to pass verified outputs between jobs rather than relying on shared workspaces.

Cache poisoning can occur when an untrusted job writes content that a trusted job restores and executes. Therefore, caches are not merely a performance optimization; they are also a data channel requiring trust boundaries.

## 14. Runner Configuration Inspection Checklist

When reviewing a Runner used for pipelines, verify:

1. Does the executor match the trustworthiness of the source code?
2. Is `privileged` disabled unless genuinely required?
3. Are the Docker socket, root filesystem, home directories, or host credentials mounted?
4. Are mounted volumes properly scoped with least privilege?
5. Are CPU, memory, PID, disk, and concurrency limits enforced?
6. Do containers run as a non-root user when feasible?
7. Are host networking, host PID, and unnecessary host devices avoided?
8. Are untrusted Runners blocked from reaching production networks and metadata endpoints?
9. Do protected Runners accept jobs only from permitted refs/projects?
10. Are workspaces, caches, and volumes cleaned up after jobs?
11. Are images and builders pinned by version/digest and kept patched?
12. Are logs/audits in place to investigate unusual socket, network, and resource access?

## 15. Common Issues and Remediation

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Job accesses other containers | Shared Docker socket or host network | Remove socket mount, isolate daemons/networks, and use dedicated runners |
| Job can read host files | Broad bind mounts or Shell executor running with privileged user | Remove unnecessary mounts; use Docker/VM/Kubernetes executors with restricted permissions |
| DinD job can impact host | Runner enables privileged on a shared machine | Switch to rootless builders or dedicated ephemeral runners |
| One job causes others to OOM | Missing memory limits or concurrency too high | Set cgroups limits, lower concurrency, and monitor memory |
| Runner runs out of disk | Caches, workspaces, images, or artifacts not cleaned | Use ephemeral volumes, quotas, expiration, and cleanup |
| MR job reaches production database | Runner has overly broad internal network routes | Segregate networks/runners, apply egress allowlists, and use dedicated test databases |
| Job accesses cloud metadata | Metadata endpoint is unblocked | Enforce network policies and infrastructure metadata protection |
| Rootless builder fails to run | Kernel/user namespace/storage requirements unmet | Check Runner configuration, kernel, and builder requirements; never enable privileged globally to fix errors |
| Job cannot find test service | Misconfigured network-per-build, alias, or service config | Check aliases, DNS, and Runner service configuration |
| Cache contains old credentials | Accidentally cached settings directory or Docker config | Revoke/rotate credentials, purge affected caches, and exclude secret files from caches |

## 16. Self-Check Scenarios

**Scenario 1:** A Docker job has write permission to `/var/run/docker.sock`. Why can this permission equal host administrative access?

**Answer:** The job can control the host's Docker daemon, create containers with high privileges, and mount the host filesystem. Therefore, controlling the socket can lead to reading or modifying data on the Runner host.

**Scenario 2:** A team wants to use DinD for every merge request, including forks. What is the biggest risk?

**Answer:** Traditional DinD typically requires a privileged service. Untrusted code can exploit those broad privileges and affect the host or other resources. Use rootless builders or dedicated ephemeral Runners for trusted pipelines.

**Scenario 3:** A Runner runs 16 concurrent jobs without per-job memory limits. One job runs an allocation loop causing many other jobs to OOM. What controls are needed?

**Answer:** Set memory limits via cgroups for each container, cap concurrency based on host RAM, and monitor OOM events. Add PID and CPU limits to mitigate other resource-exhaustion vectors.

**Scenario 4:** A lint job from a merge request can connect to the production database over a private subnet. How should this be redesigned?

**Answer:** Place the job on a separate untrusted Runner/network allowing egress only to GitLab, registries, and test services; block production subnets and metadata endpoints. Test jobs need ephemeral databases instead of production databases.

**Scenario 5:** Rootless BuildKit fails because the kernel environment lacks user namespaces. Should privileged mode be enabled across all Runners?

**Answer:** No. Verify kernel requirements and executor settings, choose a builder or dedicated VM meeting the requirements, and grant privileged mode only to dedicated Runners if truly needed. Do not broaden permissions for other pipelines.

## Conclusion

Pipeline isolation requires protecting the Docker socket, host filesystem, host resources, and internal networks as distinct boundaries. Never mount the Docker socket or broad host directories into untrusted jobs; avoid shared privileged mode and DinD; prefer rootless builders or ephemeral Runners. Use cgroups to cap CPU, RAM, PIDs, and disk, segregate Runners by trust level, restrict egress, and provide ephemeral test services. Combining `.gitlab-ci.yml` configuration with infrastructure Runner and network policies lets pipelines run builds/tests without granting excess privileges.
