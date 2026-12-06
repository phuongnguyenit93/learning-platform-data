# The Docker Executor and Job Container Lifecycle

This lesson belongs to the **Executors and Isolation** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides you through designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery workflows safely.

The Docker executor is a way for GitLab Runner to execute jobs inside Docker containers. Each job gets its own runtime environment based on the selected image, can connect to service containers such as PostgreSQL or Redis, and is managed by the Runner throughout the job's lifecycle. Understanding which containers are created, which step runs in which container, and what data persists after a job helps design reproducible pipelines, control resources, and avoid confusing ephemeral containers with caches or artifacts.

## 1. What Is the Docker Executor?

GitLab Runner picks up a job from GitLab and uses an executor to determine how to run it. With the Docker executor, the Runner uses Docker Engine to create containers from configured images. The job runs inside a container based on the job's `image` or the default image in the Runner configuration.

For example, a Node.js job can run in `node:22`, a Python test job in `python:3.12`, and a packaging job in an image containing build tools. Each job can select a fitting image without installing every tool onto the Runner host machine.

The Docker executor typically creates and manages several types of containers:

| Container | Responsibility | Typical Lifecycle |
| --- | --- | --- |
| Job/build container | Runs the job's `before_script`, `script`, and `after_script` commands | Created for the job and removed when the job finishes |
| Helper container | Performs preparation and post-processing steps such as source checkout, cache restore, and artifact download/upload | Created as needed per job and cleaned up after completion |
| Service container | Provides auxiliary services such as databases, caches, or message brokers to the job | Started to serve the job and stopped/cleaned up when the job ends |

These containers are managed by the Runner, but that does not mean all data automatically disappears. Volume mounts, caches, artifacts, and data written to external systems can persist after containers are removed.

## 2. Docker Executor Configuration on the Runner Side

The Docker executor is configured in GitLab Runner's `config.toml` file. Minimal example:

```toml
[[runners]]
  name = "docker-runner"
  url = "https://gitlab.example.com"
  executor = "docker"

  [runners.docker]
    image = "alpine:3.20"
    privileged = false
    disable_cache = false
    volumes = ["/cache"]
    pull_policy = "if-not-present"
```

Meaning of key options:

- `executor = "docker"`: selects the Docker executor for the Runner.
- `image`: default image when a job does not specify its own image.
- `privileged`: enables or disables privileged mode for containers. Enable only when the workload truly requires it and risks have been assessed.
- `volumes`: declares volume mounts for containers, such as `/cache` to store cache data per Runner configuration.
- `pull_policy`: defines how the Runner pulls images—such as `always`, `if-not-present`, or `never`—depending on policy and supported version.

The Runner must be able to connect to Docker Engine. On Linux, this is typically done via the Docker socket or a configured Docker endpoint. The Runner account must have appropriate permissions for Docker Engine; access to the Docker socket is usually equivalent to host administrator privileges, so the socket and Runner host must be protected as privileged resources.

`config.toml` is Runner infrastructure configuration, whereas `.gitlab-ci.yml` is repository pipeline configuration. Job authors normally choose `image`, `services`, `script`, and `artifacts` in `.gitlab-ci.yml`; Runner administrators control the executor, volumes, privileges, and how containers are created.

## 3. Container Lifecycle of a Job

At a high level, the Docker executor performs the following stages:

```mermaid
flowchart TD
    A[Runner picks up job] --> B[Prepare environment]
    B --> C[Create network and start service containers]
    C --> D[Pre-job: helper checks out source, restores cache, downloads artifacts]
    D --> E[Job container runs before_script and script]
    E --> F[after_script]
    F --> G[Post-job: helper uploads artifacts and cache]
    G --> H[Cleanup containers and network]
```

### Prepare Environment

The Runner checks execution readiness, pulls required images according to the pull policy, creates a network if configured, and starts service containers. It then creates the job container using the target image. If it cannot pull an image, reach Docker, or create a container, the job may fail during preparation before any `script` commands execute.

### Pre-job — Preparing Source Code and Inputs

GitLab Runner uses the helper image to run preparation tasks such as fetching source code, restoring caches, and downloading artifacts from dependent jobs. This is why job logs display checkout or artifact download steps before the pipeline author's `before_script` commands begin.

### Job — Running User Commands

`before_script`, `script`, and `after_script` commands execute inside the job container. `before_script` and `script` share a shell context; `after_script` runs in a separate shell context while still operating on the job workspace. The job container can reach service containers via their configured hostname or alias.

### Post-job — Saving Results

After main execution and `after_script`, the helper container performs post-processing tasks such as uploading artifacts and cache. Consequently, files created in `after_script` can still be included in artifacts if their paths are listed in `artifacts:paths` and the upload step completes.

### Cleanup — Reclaiming Containers

Once all required steps finish, the Runner cleans up the job container, helper container, service containers, and any temporary network used by the job. If the Runner or Docker host crashes unexpectedly, cleanup may not finish; administrators must monitor orphaned resources and maintain a proper reclamation policy.

## 4. Job Container, Service Container, and Helper Container

### Job Container

This is the primary environment that runs the job's commands. A job can select its image directly in `.gitlab-ci.yml`:

```yaml
unit_tests:
  image: node:22-alpine
  script:
    - node --version
    - npm ci
    - npm test
```

The Runner pulls the `node:22-alpine` image according to the pull policy and creates a container for the job. Commands run inside this container rather than directly in the host shell. If a job needs other tools, choose an image with those tools preinstalled or build a dedicated, controlled CI image.

### Service Container

A service is an auxiliary container launched alongside the job, commonly used for databases, caches, or message brokers. A service does not run the job's `script`; it provides an endpoint for the job to connect to.

```yaml
integration_test:
  image: alpine:3.20
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app
    POSTGRES_PASSWORD: test-only-password
  script:
    - apk add --no-cache postgresql-client
    - until pg_isready -h db -U "$POSTGRES_USER"; do sleep 1; done
    - psql -h db -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c 'SELECT 1'
```

In this example, the PostgreSQL service has the alias `db`; the job connects to host `db` rather than a container IP address. The password is only a mock value for the test environment; never reuse production credentials. Service containers have a lifecycle tied to the job and are cleaned up by the Runner afterward.

The Runner normally waits for services to start based on exposed ports and feasible health checks, but the application should still verify readiness before running tests. A started container does not guarantee the database is ready to accept queries yet.

### Helper Container

The helper image is used by GitLab Runner to handle GitLab integration steps such as checking out the repository and downloading/uploading artifacts and caches. Normally `.gitlab-ci.yml` authors do not invoke the helper container directly. If logs report an error in a helper step, inspect helper image pulling, GitLab connectivity, and repository, cache, or artifact permissions rather than looking only at application scripts.

## 5. What Data Persists After Containers Terminate?

Removing a container does not mean all data created by the job is deleted. Distinguish the following data types:

| Data Type | Storage Location | Persists After Job Container Removal? |
| --- | --- | --- |
| Files only in the container's writable layer | Container filesystem layer | Typically no; data is lost when the container is deleted. |
| Files in a bind mount or Docker volume | Host path or volume mounted from outside the container | Can persist after the job, depending on volume config and cleanup actions. |
| GitLab cache | Configured cache path/volume or cache backend | Can be reused by other jobs according to cache key and configuration. |
| GitLab artifact | GitLab artifact storage | Stored per artifact configuration and expiration policy, independent of the job container. |
| External resources such as databases, cloud VMs, or namespaces | Systems outside the Docker host | Do not automatically disappear when the job container is deleted; require explicit cleanup or TTL. |

### Ephemeral Container Filesystem

Files created in container directories that are not mounted externally normally exist only for the container's lifetime. For example, if a script writes `/tmp/output.txt` and the job ends, that file is lost when the container is removed unless it is declared as an artifact or written to a longer-lived volume.

### Volumes and Bind Mounts

Volumes allow sharing data between the host and container or across multiple containers as configured. For instance, the Runner may mount `/cache` to store caches. Because volumes can persist across multiple jobs, do not store secrets or sensitive data in them without clear permission, isolation, and deletion policies.

### Caches and Artifacts

Caches are used to speed up jobs by reusing dependencies or regenerable data. Artifacts are used to pass build outputs, reports, or files to preserve from one job to another or for download. Both mechanisms are managed by GitLab at the pipeline level; they are not the same thing as a Docker container's filesystem.

## 6. Pipeline Example with Job Image, Service, Cache, and Artifact

The following example demonstrates a Node.js pipeline running on the Docker executor. The jobs use a Node image, a PostgreSQL service, dependency caching, and build artifacts:

```yaml
stages:
  - test
  - build

unit_tests:
  stage: test
  image: node:22-alpine
  services:
    - name: postgres:16-alpine
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app
    POSTGRES_PASSWORD: test-only-password
    DATABASE_HOST: db
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test

build_app:
  stage: build
  image: node:22-alpine
  cache:
    key:
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 7 days
```

When the pipeline runs:

1. The Runner creates the Docker environment for `unit_tests`, pulls the Node and PostgreSQL images, and runs the helper to check out source code and restore cache.
2. The job container runs `npm ci` and `npm test`; the PostgreSQL service is reached via alias `db`.
3. The Runner uploads the cache keyed by `package-lock.json` after the job completes.
4. `build_app` runs in a separate job container, can restore the previously created cache, and builds the `dist/` directory.
5. The Runner uploads `dist/` as an artifact. After post-processing steps complete, the job and service containers are cleaned up according to the Docker executor lifecycle.

In this example, the cache only speeds up dependency reuse to cut installation time; the `dist/` artifact is the actual build output preserved for subsequent jobs or release steps. Because each job gets its own container, files existing solely in the previous job's filesystem do not appear automatically in the next job unless transferred via artifacts, caches, or configured volumes.

## 7. Network Configuration and Inter-Container Communication

The job container needs to connect to service containers to run integration tests. The Docker executor can use a default network or a per-build network depending on Runner configuration and feature flags. When using a per-build network, containers within the same job can communicate via service aliases while other jobs remain isolated from that network.

Do not hard-code service container IP addresses because addresses can change between runs. Use the alias declared in `services` for more stable host configuration. Expose and allow only necessary connections; do not publish a test database service to the host network if the job only needs internal access inside the job network.

If a service is unreachable, check:

- Whether `services` specifies the correct image and alias.
- Whether the Runner has the Docker executor enabled and creates networks properly.
- Whether the job image includes the client or library required to connect to the service.
- Whether the service is ready to accept connections and whether service logs report startup errors.
- Whether network configuration, DNS, firewalls, or proxies are blocking the connection.

## 8. Isolation Limits and Safe Practices

The Docker executor provides a separated container environment per job, but containers still share the kernel with the host. This is not as strong an isolation boundary as a separate virtual machine. Effective isolation depends on Docker and executor configuration, user privileges, volume mounts, networking, and the host kernel.

Key points to watch:

- **Restrict privileged mode.** `privileged = true` grants broad additional privileges to the container and drastically reduces isolation. Enable it only for workloads that genuinely need it, such as certain container image builds; consider dedicated runners accepting jobs only from trusted sources.
- **Protect the Docker socket.** Mounting `/var/run/docker.sock` into a job can allow the job to control Docker Engine on the host, granting very high privileges. Never mount the socket into jobs running untrusted code.
- **Control volumes.** Do not mount host directories containing credentials, sensitive source code, or other projects' data into job containers unnecessarily.
- **Separate runners by trust level.** Use restricted runners for merge requests/forks and controlled dedicated runners for privileged builds or deployments.
- **Use trusted images.** Pin versions or digests when reproducibility is needed; update images and scan for vulnerabilities regularly.
- **Restrict network permissions.** Jobs should only reach required services and subnets. Prevent build containers running untrusted code from directly reaching control planes or production networks.
- **Clean up sensitive data.** Never bake secrets into image layers, caches, or artifacts. Use CI/CD variables or a secret manager with least-privilege scope.
- **Monitor orphaned containers.** If the Runner or Docker host stops abnormally, containers may remain undeleted. Monitor by Runner/job labels and establish a safe reclamation procedure; avoid broad prune commands that could affect other workloads.

## 9. Diagnosing Errors by Lifecycle Stage

| Log Symptom | Possible Failing Stage | Investigation Focus |
| --- | --- | --- |
| Unable to pull image | Prepare environment | Check image name/tag, registry credentials, DNS, proxy, and pull policy. |
| Unable to create container or network | Prepare environment | Check Docker daemon, socket permissions, host disk space, network driver, and executor config. |
| Checkout or artifact download failed | Pre-job | Check helper image, token, repository permissions, artifact expiration, and GitLab connectivity. |
| `script` command not found | Job | Check the job's `image` and whether the tool exists in the image. |
| Unable to connect to database service | Job/service | Check alias, readiness, port, service logs, and networking. |
| Artifact/cache not saved | Post-job | Check paths, write permissions, disk space, helper image, and cache/artifact config. |
| Containers remain after job | Cleanup | Check Runner/Docker daemon logs, running containers, volumes, and host incidents. |

When troubleshooting, identify which stage failed before changing `script`. A job that fails before `script` runs may be caused by an image or the Docker daemon; editing application commands in that case will not fix the root cause.

## 10. Self-Check Scenarios

**Scenario 1:** A job running in the `node:22-alpine` image creates `/tmp/report.txt`. The job ends and the container is deleted. Does the file still exist?

**Answer:** Usually no. Files located in the container's ephemeral filesystem are lost when the container is removed. If you need to keep it, declare it under `artifacts:paths` or write it to an appropriately managed volume.

**Scenario 2:** A job declares a PostgreSQL service with the alias `db`. Which address should the script connect to?

**Answer:** Connect to the hostname `db` on the job network instead of hard-coding the service container's IP.

**Scenario 3:** Job A creates a `dist/` directory inside its container. Job B runs in a later stage without `needs`, `dependencies`, cache, or a shared volume. Does Job B automatically see `dist/`?

**Answer:** No. Each job runs in a separate container. To pass build outputs forward, declare artifacts and configure the downstream job to download the appropriate artifacts.

**Scenario 4:** A Runner mounts `/var/run/docker.sock` into the job container to support building images. What is the main risk?

**Answer:** The job can control the host's Docker Engine, launch privileged containers, or access resources outside the intended scope. Grant this capability only to trusted runners and source code, and isolate the runner from other workloads.

**Scenario 5:** Logs show a job failed before `before_script` ran because an image could not be pulled. What should be checked first?

**Answer:** Inspect the prepare environment stage: image name and tag, registry credentials, pull policy, DNS/proxy settings, and Docker daemon connectivity.

## Conclusion

The Docker executor creates a container environment for each job and manages auxiliary containers across the execution lifecycle. The helper container handles fetching source code and transferring caches/artifacts; the job container runs user commands; service containers provide supporting services. Once the job completes, the Runner runs post-processing and cleans up temporary containers and networks. Files in the container filesystem are normally lost when the container is removed, while volumes, caches, artifacts, and external resources have their own lifecycles. When designing pipelines, distinguish data types clearly, limit Docker privileges, and troubleshoot failures according to the exact job lifecycle stage.
