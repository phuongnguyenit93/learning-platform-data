# Planning Engine Updates, Base Image Updates, and Service Restarts

In the chapter **Resource Maintenance and Keeping the Practice Environment Stable**, updating Docker Engine, updating base images, and restarting services should be treated as planned changes. The Engine runs on the host and manages container lifecycles; the base image provides the application's foundational filesystem, runtime, and libraries; and restarting services directly affects active requests, jobs, connections, and in-flight data. Performing these changes ad hoc can cause compatibility errors, unexpected downtime, or inability to roll back.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, layers, runtime, namespaces, and cgroups, while practicing building, distributing, and running images as well as managing networking, storage, resources, security, and the deployment lifecycle. This lesson focuses on planning maintenance per layer, checking compatibility, preparing data and configuration, updating in a controlled manner, restarting in dependency order, and verifying or rolling back when needed.

After this lesson, learners can:

- Distinguish the blast radius of Docker Engine, base images, and running applications.
- Inventory hosts, containers, images, volumes, networks, and plugins before maintenance.
- Check compatibility among the Engine, kernel, runtime, storage/network drivers, and workloads.
- Select Engine and base image versions based on support, security, and testing policies.
- Build backup, maintenance window, notification, and rollback plans.
- Rebuild, scan, test, and publish new images by digest.
- Restart services in dependency order while limiting downtime.
- Preserve volumes, databases, and in-flight jobs during updates.
- Verify post-maintenance status via health checks, logs, events, and metrics.

## 1. Three Change Layers to Plan Separately

A maintenance cycle may involve three types of changes:

| Layer | Components | Primary Blast Radius |
|---|---|---|
| Container engine | Docker Engine, containerd, runc, plugins, daemon configuration | Host and all containers managed on that host |
| Base image | OS image, runtime image, base packages and libraries | Rebuilt images and containers created from the new image |
| Application service | Container instances, processes, connections, requests, jobs | Specific workload and its dependencies |

Docker Engine updates usually require host-level actions and can affect every container on the host. Base image updates require rebuilding application images and deploying new artifacts. Service restarts may replace a single container instance yet still impact active requests and state.

Do not bundle all three into one operation without testing and rollback plans for each layer. When changes happen simultaneously and a service fails, it becomes hard to tell whether the cause came from the Engine, base image, or application.

A clear plan records separately:

- Engine version before and after.
- Base image reference/digest before and after.
- Application image reference/digest before and after.
- Services/containers to restart.
- Execution order and halt criteria.
- Responsible owner and maintenance window.

## 2. Defining Maintenance Goals and Scope

Before choosing versions, define why the update is happening:

- Patch security vulnerabilities in the Engine or base packages.
- Support new kernels, runtimes, or architectures.
- Fix daemon, storage driver, or network behavior bugs.
- Upgrade runtimes such as Java, Node.js, Python, or Go.
- Upgrade system libraries or CA certificates.
- Standardize images under organizational lifecycle policies.
- Reduce image size or remove unneeded packages.

The goal determines testing scope. For example, a Docker Engine update may require testing the daemon, plugins, volumes, and networking; a base image update may require integration tests, TLS tests, locale, timezone, and native library tests.

Explicitly record which workloads are in scope:

- Production, staging, development, or lab environment.
- One host or a group of nodes.
- One service or an entire Compose project.
- Stateless or stateful workloads.
- Whether services have specific uptime, RTO, or RPO requirements.

Do not start by restarting all containers. First identify which components need to change and why.

## 3. Inventorying Before Making Changes

An inventory shows what the host is running and which components may be affected.

### Host and Engine Information

~~~bash
uname -a
docker version
docker info
docker compose version
docker buildx version
~~~

These commands report kernel, Docker Client/Server, storage driver, cgroups, runtime, networking, plugins, and Compose. Do not share full output externally if it contains internal hostnames, registries, proxies, or internal details; extract only needed fields.

### Containers and Images

~~~bash
docker ps -a
docker image ls --digests
docker volume ls
docker network ls
~~~

Record:

- Container IDs, names, status, restart policies.
- Currently used image tags and digests.
- Required port mappings and network attachments.
- Named volumes and bind mounts.
- Resource limits such as memory, CPU, and PIDs.
- Healthchecks and stop timeouts.

### Compose Projects

~~~bash
docker compose ps --all
docker compose images
~~~

Compose may manage multiple interdependent services. Record dependencies, replicas, profiles, and shared volumes. Resolved Compose configurations may contain secrets; do not include raw output in maintenance reports.

### Plugins and Auxiliary Runtimes

Check components actively used by the host:

- Volume plugins.
- Network plugins.
- Logging drivers.
- Custom runtimes.
- BuildKit builders.
- Registry mirrors.
- Backup or monitoring tools integrating with the Docker socket.

A new Engine version may alter compatibility or require plugin updates. The inventory must record both versions and owners for these components.

## 4. Checking Compatibility Before Upgrading Docker Engine

Docker Engine does not run in isolation. It interacts with the Linux kernel, containerd, OCI runtimes, cgroups, namespaces, storage drivers, network drivers, and plugins.

Before upgrading, check:

| Component | Question |
|---|---|
| OS distribution | Is the OS version within the Engine's supported range? |
| Kernel | Does the current kernel meet runtime and active feature requirements? |
| Architecture | Is the host AMD64, ARM64, or another architecture? |
| cgroups | Does the system use v1 or v2; do workloads depend on specific controllers? |
| containerd/runc | Are versions and packages compatible with the Engine? |
| Storage driver | Are the current driver and filesystem supported? |
| Networking | Are bridge, overlay, iptables/nftables, or plugins compatible? |
| Compose/plugins | Do plugins work with the new CLI/Engine? |
| Logging | Will drivers and log collectors continue receiving logs? |
| Registry | Will TLS, authentication, and mirrors work after the update? |

Do not assume a newer Engine version is always compatible with every older host. Check release notes, vendor support documentation, and version matrices before choosing a target version.

### Checking API Compatibility

The Docker Client talks to the daemon via the Engine API. Older clients may not understand newer features; newer daemons usually maintain an API compatibility range, though you should not rely on blanket assumptions.

Check all automation tools, SDKs, and plugins in use:

- Docker CLI and Compose plugin.
- CI runners and deployment agents.
- SDKs or API clients.
- Scripts calling the Docker Engine API directly.
- Monitoring/backup agents connecting to the Docker socket.

Test critical operations on staging before upgrading production.

## 5. Selecting a Docker Engine Version

Choose the target version based on:

- Docker/vendor and OS distribution support policies.
- Security severity and required patches.
- Release notes and breaking changes.
- Kernel/runtime requirements.
- Compatibility with existing plugins and tools.
- Ability to roll back packages and daemon configuration.

Do not simply pick the highest version number. The right version is one evaluated for the host, workloads, and operational policies.

### Recording Before and After Versions

~~~bash
docker version --format 'client={{.Client.Version}} server={{.Server.Version}}'
containerd --version
runc --version
~~~

Some distributions package containerd/runc differently. Check commands and package names can vary by OS. Record the package manager and repository source so the exact prior version can be reinstalled during rollback.

### Selecting an Update Method

Common methods:

- OS package manager.
- Official Docker repositories.
- OS vendor-maintained packages.
- Enterprise platform managed update mechanisms.

Do not mix multiple package sources on the same host without understanding dependencies and versioning policies. Choose one organization-supported source and document it in the plan.

## 6. Assessing Engine Update Impact

An Engine update may require restarting the Docker daemon. When the daemon stops or restarts:

- Some containers may continue running if `live-restore` is enabled and conditions allow.
- Containers may stop or experience disruption depending on configuration, versions, and update method.
- Docker CLI and API may be temporarily unavailable.
- Network endpoints, logging, or plugins may need reinitialization.
- Container orchestration or automation may detect the node as unavailable.

Do not assume `live-restore` eliminates all downtime. It has limitations and does not replace testing applications, networking, volumes, or plugins once the daemon returns.

Inspect current daemon configuration and `live-restore` policy if used by your organization:

~~~json
{
  "live-restore": true
}
~~~

This is an example daemon configuration. Daemon config changes must be reviewed, syntax-checked, and scheduled for daemon restart per host procedures.

## 7. Preparing Backups and Rollback Before Updating

Before the maintenance window, identify what must be protected:

- Docker daemon configuration.
- Package versions and repository sources.
- Compose files and deployment manifests.
- Registry digests of current images.
- Secret/configuration references and access permissions.
- Named volumes and bind mounts containing data.
- Database backups and transaction logs if needed.
- Network/plugin configuration.
- Logging, monitoring, and alert configuration.

### Backing Up Application Data

Not all volumes should be backed up the same way. For databases, use consistent database backup tools or supported snapshots. Raw file copies taken while a database is writing can create inconsistent backups.

For regular volumes, pause writes or use snapshot/backup mechanisms ensuring application-required consistency.

### Testing Recovery Capability

A backup file does not prove restorability. Before critical maintenance:

1. Pick a recent backup.
2. Restore into a test environment.
3. Verify data and access permissions.
4. Measure restore time.
5. Record the operator and outcome.

### Engine Rollback and Image Rollback Are Separate Plans

Rolling back the Engine may require old package versions, package repositories, and prior daemon configuration. Rolling back images requires old digests, old deployment manifests, and data compatibility.

If the application ran backward-incompatible schema migrations, merely switching the image back to the old version may not suffice. The plan must address database migrations and persistent data.

## 8. Planning the Maintenance Window and Halt Criteria

The maintenance window must allocate enough time for:

- Preflight checks and backups.
- Draining traffic/jobs.
- Updating packages or images.
- Restarting the daemon/services.
- Health checks and smoke tests.
- Verifying logs/metrics.
- Rolling back if criteria fail.

Notify relevant teams about:

- Expected start/end times.
- Affected services and environments.
- Expected downtime level.
- Client retry behavior.
- Contacts and incident channel.
- Completion or rollback criteria.

### Defining Halt Criteria Before Starting

Examples:

- Docker daemon is not active after the allowed startup window.
- Critical containers fail to start.
- Volumes or networks fail to attach.
- Error rate exceeds threshold.
- Healthchecks fail to turn healthy within the specified timeframe.
- Database fails recovery or migration fails.
- Deployed image digest cannot be verified.

Criteria require measurable thresholds, an authorized decision-maker, and next actions. Never press forward with a rollout merely because maintenance has already begun.

## 9. Updating Docker Engine on Linux Hosts

Exact procedures depend on the OS and package source. A general workflow:

1. Check OS, kernel, package source, and current versions.
2. Confirm backups, rollback packages, and maintenance window.
3. Drain workloads from the host if multiple nodes exist.
4. Stop or prepare workloads per chosen policy.
5. Update Docker Engine packages and related dependencies.
6. Restart the Docker daemon or host if required by packages/kernel.
7. Verify daemon, runtime, networking, and storage.
8. Restart workloads in dependency order.
9. Run smoke tests and monitor metrics.

Example on Debian/Ubuntu using `apt`:

~~~bash
apt-cache policy docker-ce docker-ce-cli containerd.io
sudo apt-get update
sudo apt-get install docker-ce=<TARGET_VERSION> docker-ce-cli=<TARGET_VERSION> containerd.io
~~~

Package names and version syntax depend on the repository. Replace `TARGET_VERSION` with the verified package version. Never run installation commands in production before testing with the exact same repository and dependencies on staging.

For systems using OS vendor packages, use vendor-supported tools and repositories. Do not switch package sources mid-maintenance without a separate migration plan.

### Post-Update Verification

~~~bash
sudo systemctl status docker
docker version
docker info
docker ps -a
~~~

Verify the daemon is active, server version matches expectations, container inventory is intact, and storage driver and cgroups show no abnormal errors. Continue checking networking, volumes, logging, and plugins before marking the host ready.

## 10. Updating Docker Engine on Docker Desktop

Docker Desktop provides a workstation Docker environment via an OS-dependent VM/backend. Updating Desktop can simultaneously alter Docker Engine, BuildKit, integrated Kubernetes, or auxiliary components.

Before updating:

- Record current Docker Desktop and Engine versions.
- Review release notes and OS requirements.
- Identify which local containers/volumes hold critical data.
- Back up development data that must be kept.
- Record active context and resource settings.
- Identify projects to test after updating.

After updating:

- Verify Desktop starts and the engine is running.
- Check Docker context.
- Check client/server versions.
- Check volumes, networks, and bind mounts.
- Build and run a representative workload.
- Check Buildx builders and registry logins if used.

Do not assume data inside the VM/backend is preserved across every installation or reset method. Distinguish a version update from a factory reset or data purge; perform destructive resets only with backups and proper approval.

## 11. Updating Base Images

A base image provides the minimal OS, runtime, packages, and foundational libraries for an application. Example:

~~~dockerfile
FROM debian:bookworm-slim
~~~

Or:

~~~dockerfile
FROM eclipse-temurin:21-jre
~~~

Base image updates may include:

- OS package security patches.
- `libc`, OpenSSL, and CA certificate versions.
- Runtimes such as JRE, Node.js, or Python.
- Shell, timezone database, and locales.
- Native libraries the application depends on.

Updating a base image can alter behavior or ABI. A successful image build does not guarantee the application runs properly; test on the new image.

### Choosing Tags and Digests

Tags are readable, e.g.:

~~~dockerfile
FROM debian:bookworm-slim
~~~

Tags can be updated to point to a new digest. Pinning digests locks base image content:

~~~dockerfile
FROM debian:bookworm-slim@sha256:<BASE_IMAGE_DIGEST>
~~~

For multi-platform base images, the digest may be an OCI index digest. The runtime/BuildKit selects the manifest matching the target platform from that index. Pinning a single-manifest digest describes only that specific platform.

### Update Policies

Two common approaches:

- Track a stable tag and rebuild periodically to pick up patches.
- Pin digests and update them via reviewed pull requests.

In either case, record the actual digest used. Do not record only tag names because tags can move.

## 12. Image Rebuild Workflow After Base Image Updates

A controlled workflow:

1. Identify the CVE or reason for updating.
2. Choose the new base image tag/version and digest.
3. Update the Dockerfile or build configuration.
4. Build the new image from a known source commit.
5. Scan OS packages and application dependencies.
6. Run unit/integration/smoke tests.
7. Verify runtime, TLS, timezone, locale, and native libraries.
8. Attach version/revision metadata and record the digest.
9. Publish to the registry.
10. Deploy to staging and test on a representative environment.

Example Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/service.jar /app/service.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
~~~

When updating base images, preserve security properties such as non-root users, read-only filesystem compatibility, and healthchecks if required. Never accidentally drop these settings while editing Dockerfiles.

### Checking Native Dependencies

Applications may depend on:

- OpenSSL or TLS providers.
- `libc` or `musl`.
- JNI/native libraries.
- System packages installed during build stages.
- CA bundles and trust stores.

Verify via smoke and integration tests. For Java, check trust stores and native libraries; for Node/Python, check native modules and ABIs; for C/C++, check dynamic linkers and shared libraries.

## 13. Ensuring Multi-Platform Support When Updating Base Images

If publishing images for AMD64 and ARM64, the new base image must support both platforms.

Check:

~~~bash
docker buildx imagetools inspect debian:bookworm-slim
~~~

Build:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/service:2.5.0 \
  --push \
  .
~~~

Inspect index:

~~~bash
docker buildx imagetools inspect registry.example.com/team/service:2.5.0
~~~

Do not merely check that the index contains all manifests. Run tests on native runners or evaluated emulation environments for every critical platform. A new base image can alter package availability or native dependencies per architecture.

## 14. Planning Service Restarts

Service restarts may be required after:

- Docker daemon updates.
- New image releases.
- Configuration or secret changes.
- Runtime dependency upgrades.
- Host kernel or network stack updates.

Before restarting, determine:

- Whether the service is stateless or stateful.
- Replica count and spare capacity.
- Currently active requests/jobs.
- Dependencies that must start first.
- Current readiness/healthchecks.
- Graceful shutdown signals and timeouts.
- How to roll back containers/images.

For single-replica services, restarts may cause downtime. For multi-replica services, instances can be rolled out one at a time if load balancers and applications support it.

## 15. Draining Traffic and Handling In-Flight Work

Before stopping a container:

1. Mark the instance unready for new traffic.
2. Wait for load balancers/service discovery to update.
3. Stop accepting new requests.
4. Allow in-flight requests to finish within limits.
5. Have workers stop polling new messages.
6. Complete or checkpoint in-progress jobs.
7. Close connection pools and flush telemetry.
8. Exit before the stop timeout.

Docker normally sends `SIGTERM` on stop, then sends `SIGKILL` once the grace period expires. Applications must handle signals and internal deadlines.

Example Compose configuration:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:2.5.0
    stop_signal: SIGTERM
    stop_grace_period: 45s
    restart: unless-stopped
~~~

The stop grace period must exceed drain and cleanup durations, plus a buffer. Do not set overly long timeouts that mask hung applications.

## 16. Restarting in Dependency Order

Multi-service applications typically have startup dependencies:

~~~mermaid
flowchart TD
    DB["Database"] --> MIGRATE["Migration / schema check"]
    MIGRATE --> API["API service"]
    API --> WORKER["Background worker"]
    API --> PROXY["Reverse proxy / ingress"]
    WORKER --> QUEUE["Message broker"]
~~~

This diagram illustrates common dependencies; actual ordering must follow application architecture. Some systems require the broker before workers, the database before the API, and migrations completed before opening traffic.

When restarting:

- Start dependencies before consumers.
- Confirm databases and brokers are ready.
- Run migrations following compatible procedures.
- Start the API and check readiness.
- Start workers once schemas and queues are ready.
- Open traffic once sufficient capacity is up.

When stopping:

- Stop accepting new traffic or jobs.
- Drain API and workers.
- Stop consumers before dependencies if needed.
- Keep databases and brokers running until workloads have closed connections.

Do not rely solely on Compose startup order to prove dependencies are ready. Applications still need bounded retries and readiness checks.

## 17. Restarting Services with Docker Compose

Restart a service:

~~~bash
docker compose restart api
~~~

The `restart` command reuses the existing container and does not build a new image. If the Dockerfile or base image changed, you must build a new image and recreate the container to use it.

Rebuild image:

~~~bash
docker compose build api
~~~

Recreate service:

~~~bash
docker compose up -d --no-deps api
~~~

`--no-deps` skips starting dependencies. Use only when dependencies are healthy and do not need recreation.

To apply new images/configurations across the project:

~~~bash
docker compose up -d
~~~

Compose determines which services must be created or recreated based on current images/configurations. Before running, verify image references, profiles, project name, and config changes.

### Distinguishing `restart` vs. `recreate`

| Operation | Meaning |
|---|---|
| `restart` | Stops and restarts the existing container |
| `build` | Builds an image from build context |
| `pull` | Pulls an image from a registry |
| `up -d` | Creates or recreates containers as needed per configuration |
| `down` | Stops and deletes project containers/networks |

Restarting an old container does not swap its image for a new base image. After building/pulling a new image, recreate the container to run the new image.

## 18. Rolling Restarts for Multiple Replicas

If a service has multiple replicas and load-balancer support, instances can be replaced one by one:

1. Confirm a new replica can serve load.
2. Drain one old replica.
3. Stop and recreate that replica with the new image.
4. Wait for readiness/health.
5. Add the new replica back into traffic.
6. Proceed to the next replica.

Maintain sufficient capacity throughout the rollout. If only two replicas exist and one is draining, the remaining replica must handle the increased load.

With standalone Docker Compose, multi-replica rollouts do not automatically provide full orchestrator semantics. Manage ordering and health gates manually or use an appropriate orchestration platform.

### Limiting Concurrency

Do not restart all replicas simultaneously if uptime requires continuous capacity. Define maximum unavailable instances, startup duration, and rollback thresholds.

## 19. Preserving Volumes and Databases

Containers can be recreated while data must survive outside writable layers:

- Named volumes.
- Bind mounts.
- Storage backends/plugins.
- Independent database services.

Never use `docker compose down -v` during routine updates unless intentionally deleting volumes. That option can erase Compose-managed persistent data.

Before updating databases or applications with schema changes:

1. Back up the database consistently.
2. Verify restoration.
3. Assess whether migrations are backward-compatible.
4. Determine migration and deployment order.
5. Define schema/data rollback.
6. Ensure old and new applications can coexist during rolling updates if needed.

### Expand-and-Contract Migrations

For non-backward-compatible schema changes, use a multi-step strategy:

1. Expand: add new columns/tables while the old application still works.
2. Deploy the new application capable of reading/writing the new structure.
3. Migrate data and switch traffic.
4. Contract: delete old structures only after all old versions are gone.

If a migration breaks the previous version, rolling back the image alone will not restore service. A separate data recovery plan is required.

## 20. Rollback Plan

Rollback requires clearly defined conditions and actions:

| Component | Rollback Information |
|---|---|
| Docker Engine | Previous package version, package source, daemon config, and restart procedure |
| Base image | Prior Dockerfile, old base image digest |
| Application image | Last stable registry digest |
| Compose/config | Prior deployment manifest and config variables |
| Database | Backups, migration rollback, or forward-fix |
| Plugins/network/storage | Prior compatible versions and configs |

Prefer rolling back by artifact digest rather than mutable tags:

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<PREVIOUS_DIGEST>
~~~

Engine rollback requires greater care than image rollback. Package downgrades may not be directly supported or may be incompatible with state/metadata created by the new version. Consult vendor documentation and test downgrade workflows on staging first.

If safe downgrading is impossible, restoring a host snapshot or rebuilding the host from known images/automation may be needed. Plans must specify realistic procedures rather than simply stating "rollback if error."

## 21. Post-Maintenance Monitoring and Verification

After each step, verify:

### Engine and Host

~~~bash
systemctl is-active docker
docker version
docker info
~~~

### Containers and Services

~~~bash
docker ps -a
docker compose ps --all
docker compose logs --since 10m
~~~

### Actual Running Images

~~~bash
docker inspect --format 'image={{.Config.Image}} image_id={{.Image}} state={{.State.Status}}' CONTAINER
~~~

Cross-check image ID/digest against the release manifest. Do not look only at the displayed tag.

### Health and Application Behavior

- Healthchecks turn healthy.
- Readiness endpoints return expected status.
- API smoke tests pass.
- Workers pick up and complete a test job.
- Test database queries and transactions succeed.
- Restart counts do not climb abnormally.

### Metrics

Monitor:

- Error rates and request latency.
- CPU, memory, and PIDs.
- Container restart rates.
- Disk usage and volume I/O.
- Network errors and connection counts.
- Queue depth and job failures.
- Daemon errors, plugin errors, and kernel events.

Set a post-restart observation window suited to traffic and workload cycles. One instant smoke test is insufficient to prove long-term service stability.

## 22. Sample Maintenance Plan

Example plan for updating the Engine and base image for an API service:

| Phase | Tasks | Completion Criteria |
|---|---|---|
| T-7 days | Inventory, read release notes, pick versions | Compatibility reviewed |
| T-5 days | Update Dockerfile and build new image | Build, scan, and unit tests pass |
| T-3 days | Deploy to staging | Integration and load tests pass |
| T-1 day | Backup/restore check, confirm rollback | Backup proven restorable |
| T-0 | Maintenance window, drain and update Engine | Daemon active, host healthy |
| T-0 | Rebuild/pull released image and recreate service | Correct digest, service healthy |
| T+30 min | Monitor metrics and logs | No alert thresholds breached |
| T+1 day | Review outcomes and close maintenance | No unresolved errors |

Timelines are illustrative. Critical systems may require longer staging soak times and a separate canary rollout.

### Pre-Start Checklist

- [ ] Change goals and scope defined.
- [ ] Engine/OS/kernel/plugin compatibility verified.
- [ ] New base image supports all target platforms.
- [ ] New image built, scanned, and tested.
- [ ] New digest and rollback digest recorded.
- [ ] Data and config backups completed.
- [ ] Restore test passed per requirements.
- [ ] Maintenance window and owners confirmed.
- [ ] Traffic/job draining and stop timeouts tested.
- [ ] Halt and rollback criteria agreed upon.

### Post-Completion Checklist

- [ ] Engine server version correct and daemon active.
- [ ] Runtime, storage, networking, and plugins operational.
- [ ] Containers run the exact expected image digest.
- [ ] Health/readiness checks pass.
- [ ] API, workers, and dependencies functional.
- [ ] Volumes and persistent data intact.
- [ ] Error rates, latency, and resources within bounds.
- [ ] No new restart loops or OOM events.
- [ ] Logs and events contain no unhandled new errors.
- [ ] Release manifest and maintenance record updated.

## 23. Common Mistakes During Updates

**Upgrading the Engine without checking plugins.** Volume/network plugins may be incompatible. Inventory and test on staging.

**Updating daemon, base image, and application simultaneously.** Failures become hard to isolate. Split changes into checkpointed steps.

**Running only `docker compose restart` after editing a Dockerfile.** `restart` reuses the existing container and does not build a new image. Build/pull and recreate the service.

**Deploying with the `latest` tag.** Tags can move. Record digests and deploy tested digests.

**Skipping restore tests.** Backups may be unusable. Test restoration before major maintenance.

**Restarting databases alongside all services.** Can drop transactions or trigger dependency errors. Drain applications and restart in order.

**Deleting volumes to "clean up."** Can destroy persistent data. Delete volumes only with explicit requirements and proper backups/approvals.

**Setting stop timeouts too short.** In-flight requests/jobs get killed. Measure drain duration and set grace periods with buffer.

**Equating a running container with a healthy service.** Processes can be running without serving properly. Check readiness, dependencies, and synthetic requests.

**Rolling back images while ignoring schema migrations.** Old versions may fail to read new schemas. Use backward-compatible migrations or data recovery plans.

## 24. Practice: Updating Engine and Compose Services in a Maintenance Window

Suppose a Linux host runs a Compose project with an API, worker, and database. The team needs to update Docker Engine, rebuild the API from a new base image, and restart affected services.

### Step 1: Record Pre-Change State

~~~bash
docker version
docker info
docker compose ps --all
docker image ls --digests
docker volume ls
~~~

Record Engine version, image digests, container states, and relevant volumes in the change record.

### Step 2: Check Compatibility

Read Engine and base image release notes. Check host OS/kernel, cgroups, runtime, storage driver, network plugins, and platforms. Confirm the new base image supports AMD64/ARM64 if publishing multi-architecture workloads.

### Step 3: Back Up and Prepare Rollback

Back up the database with database tools, save daemon config and Compose manifests, and record current image digests. Test-restore into an isolated environment for critical systems.

### Step 4: Build the New Image

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag registry.example.com/team/api:2.5.0 \
  --push \
  .
~~~

Run scans, unit tests, and integration tests on staging. Record the digest returned by the registry.

### Step 5: Drain the Application

Remove the API from traffic and let in-flight requests finish; instruct workers to stop polling new jobs and finish or checkpoint current jobs. Confirm the database has no active transactions that must finish before stopping dependencies.

### Step 6: Update the Engine

Run package updates following tested OS procedures. Restart the daemon/host if required. Verify Docker daemon, containerd, runc, networks, volumes, and plugins.

### Step 7: Recreate Services with the New Digest

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<NEW_IMAGE_DIGEST>
    stop_grace_period: 45s
    restart: unless-stopped
~~~

~~~bash
docker compose up -d --no-deps api
~~~

Use `--no-deps` only when dependencies are ready and unchanged.

### Step 8: Verify

Check container state, image digest, readiness, logs, API smoke tests, worker queues, and database. Monitor error rates, latency, CPU, memory, restart counts, and OOM events.

### Step 9: Decide to Proceed or Roll Back

If all criteria pass, restore traffic and continue rollout. If halt criteria trigger, keep traffic in a safe state and deploy the prior digest or execute Engine rollback per the tested runbook.

## 25. Understanding Check

Explain or perform the following scenarios:

1. Distinguish the impact of a Docker Engine update, a base image update, and a container restart.
2. Why must plugins, runtimes, and storage drivers be inventoried before upgrading the Engine?
3. Does `live-restore` eliminate all downtime during a daemon restart?
4. Why must image digests be recorded before and after maintenance?
5. How does a base image tag differ from a digest?
6. A new base image builds successfully, yet the application fails TLS. Which components should be checked?
7. Why does restarting an old container fail to apply a modified Dockerfile?
8. When must a service be recreated rather than restarted?
9. Why must database backups be consistent and restore-tested?
10. How does a backward-incompatible schema migration affect image rollback?
11. In what order should API and workers be drained before restarting dependencies?
12. What criteria should force maintenance to stop and roll back?
13. How do you verify a host runs the intended Engine version and a service runs the exact image digest?
14. Why continue monitoring error rates and restart counts even after smoke tests pass?

## 26. Key Takeaways

- Plan Engine, base image, and service lifecycle changes separately due to their different blast radii.
- Inventory hosts, runtimes, plugins, containers, images, volumes, networks, and resources before changing anything.
- Check OS/kernel, cgroups, storage/network drivers, API clients, and plugin compatibility before upgrading the Engine.
- Record package versions and installation sources to enable host recovery.
- Backups must match the data type; databases require consistent backups and restore tests.
- Base image updates require rebuilding, scanning, testing, and recording new digests.
- For multi-platform images, verify base images and output indexes across all target platforms.
- `docker compose restart` does not build new images; build/pull and recreate containers to run new artifacts.
- Drain traffic and jobs using graceful shutdown and buffered stop timeouts.
- Restart services in dependency order while preserving volumes and avoiding persistent data deletion.
- Rollback plans must cover Engine, images, configs, and schemas/data where needed.
- Post-maintenance, verify daemon, digests, health, logs, events, metrics, and application behavior.
