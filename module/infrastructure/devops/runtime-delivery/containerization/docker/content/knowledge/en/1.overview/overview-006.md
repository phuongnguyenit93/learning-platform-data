# Limits of Containers for Security, Data, and Availability

## Objectives and Context

In the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, Docker is covered from Docker Engine architecture, images, containers, networks, and volumes to Dockerfiles, BuildKit, and Compose, along with build optimization, resource control, supply chain security, and operational troubleshooting. Once you know how to run an application in a container, the next question is: **what does Docker guarantee, and what remains the responsibility of the application, operating system, infrastructure, and operations?**

After this lesson, learners will be able to:

- Explain why isolation via namespaces and cgroups does not equal complete security isolation.
- Distinguish container lifecycle from data lifecycle; choose writable layer, volume, bind mount, or `tmpfs` according to requirements.
- Distinguish automatic restarts, health checks, service recovery, and high availability.
- Read Docker/Compose configurations to spot unsafe assumptions regarding privileges, resources, data, and fault tolerance.
- Propose supplementary controls and verify them with operational evidence.

> **Core thesis:** A container is a packaging and process-isolation mechanism; it does not replace defense-in-depth security, a backup strategy, or a fault-tolerant architecture. An image running successfully on a developer machine proves only that packaging and startup work—not that the system is secure and production-ready.

## 1. Technical Boundaries of a Docker Container

On a Linux host, a container is a group of processes using the **host's kernel**. Docker Engine coordinates multiple mechanisms:

- **Namespaces** isolate views of PIDs, networking, mounts, IPC, hostname, and, when configured, user IDs.
- **Cgroups** track, limit, or allocate CPU, memory, process count, and other resources.
- **Filesystem layers** give an image read-only layers and each container its own writable layer.
- **Linux capabilities, seccomp, and AppArmor/SELinux** (depending on OS and configuration) restrict permitted operations.

These protective layers are valuable, yet they all operate atop a shared kernel. Vulnerabilities in the kernel, Docker daemon, runtime, or overly permissive configurations can weaken the boundary between a container and the host or across workloads.

```mermaid
flowchart TB
    A["Application A"] --> C1["Container A<br/>namespaces, resource limits"]
    B["Application B"] --> C2["Container B<br/>namespaces, resource limits"]
    C1 --> K["Shared Linux kernel"]
    C2 --> K
    D["Docker Engine / container runtime"] --> K
    K --> H["Host CPU, RAM, disk, network"]
    V["Named volume / bind mount"] --> H
    C2 -. "Mounted read/write path" .-> V
```

*Illustrated case: Docker Engine running directly on a Linux host.* With Docker Desktop on macOS/Windows, Linux containers typically run inside a Linux VM; they share **that VM's kernel**, rather than directly using the macOS/Windows kernel. Windows containers follow corresponding mechanisms on the Windows platform.

| Capability | What Docker containers provide | What must not be assumed |
| --- | --- | --- |
| Process isolation | Namespaces limit default visibility and interaction | Privilege escalation or container escape is impossible |
| Resource allocation | Supports setting CPU, RAM, and PID limits | Sufficient CPU, RAM, I/O, or stable latency is guaranteed |
| Software distribution | Images package code, libraries, and configuration | Images are free of vulnerabilities or leaked secrets |
| Storage | Provides writable layers and mount mechanisms | Data is backed up, encrypted, replicated, or survives host loss |
| Operations | Provides restart policies, healthchecks, and Compose | Services automatically failover to another host if a machine dies |

Three key limits require separate examination: **security**, **data**, and **availability**. They are closely intertwined: a compromised container can corrupt data; a full host disk can bring down both the application and the database.

## 2. Security Limits

### 2.1. Kernel Sharing and Docker Engine Control Privileges

When a container runs as `root` internally, that account does not automatically hold full `root` privileges on the host; Docker applies namespaces, capabilities, and other protections. However, if a workload is granted elevated privileges, mounts sensitive host paths, or encounters an isolation vulnerability, the blast radius can be severe.

An often-overlooked point is **control over the Docker daemon**. In a typical rootful installation, the daemon runs with high privileges. Any process allowed to use the Docker socket (`/var/run/docker.sock`) or an unprotected Docker API can instruct the daemon to spawn containers with powerful mounts and privileges. Consequently, mounting the socket into an app, CI job, or dashboard amounts to granting highly sensitive control over the host.

Example of a risky configuration:

```yaml
services:
  helper:
    image: example/helper:1.0
    privileged: true
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - /:/host
```

The configuration above is solely for **recognizing red flags**, not a deployment pattern. `privileged: true` broadly relaxes isolation mechanisms; the socket enables calling the Docker daemon; mounting host `/` exposes the host filesystem inside the container. A compromised container in such a setup can impact far more than the application itself.

Flags requiring strict scrutiny include `--privileged`, `--pid=host`, `--network=host`, attaching devices via `--device`, adding `CAP_SYS_ADMIN`, mounting sensitive host paths, and granting access to the Docker socket. Not every case is always wrong, but every exception must have a documented purpose, owner, and bounded scope.

### 2.2. Running Non-Root Is One Layer, Not the Complete Solution

Running an application under an unprivileged UID reduces risk if the application process has bugs or is exploited:

```dockerfile
FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --system --uid 10001 --create-home appuser \
    && chown -R 10001:10001 /app
USER 10001:10001
CMD ["python", "main.py"]
```

This example assumes a hypothetical Python app with `requirements.txt` and `main.py`; in practice, pin dependency versions, choose a maintained base image, and review which paths the app must write to. `USER` in a Dockerfile restricts the application process's privileges; it **does not turn a rootful daemon into rootless**.

Additional mitigation layers typically include:

1. **Drop privileges:** use `USER`/`user`, `cap_drop`, and `no-new-privileges`, adding only strictly necessary capabilities; avoid `privileged`.
2. **Restrict the filesystem:** set `read_only: true` on the root filesystem when supported by the app; attach dedicated `tmpfs` or volumes for writable paths; mount data read-only if only read access is needed.
3. **Preserve kernel policies:** keep default seccomp and AppArmor/SELinux profiles where supported by the platform; relax policies only for verified needs.
4. **Minimize daemon privileges:** protect the Docker socket and the group authorized to operate Docker; consider Rootless mode or `userns-remap` depending on requirements. Rootless mode runs both the daemon and containers without host root privileges via user namespaces, though it still requires kernel updates and checking compatibility limits.
5. **Infrastructure-level isolation:** separate workloads of differing trust levels; consider VMs/microVMs or dedicated hosts when the threat model demands independent kernel boundaries.

No single Docker flag replaces timely patching, host access control, and behavioral monitoring.

### 2.3. Container Networking Does Not Replace Application Security

Docker-managed bridge networks handle routing and service name resolution. Containers on the same network can communicate per network configuration; that does not mean HTTP, database, or RPC requests are authenticated. Docker does not automatically add TLS, user authorization, input validation, or per-API policies.

Points to watch:

- `ports: ["8080:8080"]` typically publishes the port on reachable host interfaces depending on configuration; if access is only needed from the host itself, bind `127.0.0.1:8080:8080`.
- Do not publish database ports if only services on the same Compose network need to connect.
- Segment networks according to communication needs; prevent applications from arbitrarily reaching unrelated internal services.
- `network_mode: host` puts the container in the host's network namespace on supported platforms, reducing intended network isolation.
- Enforce TLS, authentication, authorization, and rate limiting at the appropriate layers; verify firewall rules and actual traffic paths.

### 2.4. Images and Supply Chains Can Still Be Insecure

An image merely reproduces a built set of artifacts. It does not automatically guarantee that:

- The base image and bundled libraries are free of known CVEs.
- The source repository or registry enforces write access controls.
- Tags such as `latest` or `1.0` always point to the same content.
- The Dockerfile and pipeline did not accidentally embed tokens, SSH keys, or `.env` files into the image.
- The artifact was built from the intended source code with verified provenance.

With Dockerfiles and BuildKit, use multi-stage builds to trim runtime contents, `.dockerignore` to exclude unneeded files, pinned dependencies, and digests for reproducible builds. Use **BuildKit secret mounts** instead of `ARG`/`ENV` to provide secrets at build time:

```dockerfile
# syntax=docker/dockerfile:1
# Illustrative RUN instruction inside a Dockerfile with an appropriate build environment.
RUN --mount=type=secret,id=repo_token,required=true \
    some-package-client --token-file /run/secrets/repo_token fetch
```

`some-package-client` is a placeholder; replace it with the actual package manager. The secret is mounted only for that build step, yet a build command or script could still deliberately write the secret to output or logs; thus secret mounts are not absolute protection against a malicious build script. Additionally, scan for vulnerabilities, generate and store SBOMs, verify signatures/provenance where applicable, and maintain a rebuild-and-patch release workflow.

### 2.5. Runtime Secrets Require a Dedicated Management Model

Placing passwords in `ENV` inside a Dockerfile embeds secrets in image metadata. Runtime environment variables can also be exposed via inspection tools, processes with read access, or logs. Docker Compose provides a `secrets` mechanism that mounts files at `/run/secrets/<name>`; the application must know how to read that file. In local Compose, secrets come from host files mounted into the container; **do not assume Docker Compose provides a centralized encrypted secret vault**.

In production, define secret sources, file permissions, rotation, revocation, auditing, and safeguards against leaks in logs or backups. Never commit password files to Git.

## 3. Data Limits

### 3.1. Process Lifecycle Differs from Data Lifecycle

Images consist of immutable layers; each container has a **writable layer**. Data written to the writable layer normally survives *restarting the same container*, yet **is lost when the container is deleted and recreated**. This is a crucial difference between `docker restart` and recreating/replacing a container during an upgrade.

| Storage option | Lifecycle behavior | Best suited for | Risks to manage |
| --- | --- | --- | --- |
| Writable layer | Tied to a specific container | Temporary files not needed after recreate | Lost on container removal; awkward for long-term data |
| Named volume | Exists independently of containers; default local driver still lives on the host | Databases, uploads, state needed across recreates | Not automatically backed up, replicated, or resilient to host/disk failure |
| Bind mount | Uses a host path directly | Configs or data explicitly shared with the host | Coupled to host layout; can allow accidental host file edits/deletes |
| `tmpfs` | Held in memory; lost on unmount, stop, or host reboot | Scratch files, sensitive transient data avoiding disk writes | Non-persistent; consumes RAM |

For example, if a database writes to `/var/lib/postgresql/data` inside its writable layer without a volume, running `docker compose down` and starting a new container can wipe out the initial database state. Using an appropriate volume preserves data across container replacements, yet the data still depends on the host's storage subsystem.

Note: `docker compose down` does not remove declared named volumes by default; adding `-v` (`docker compose down -v`) **can delete volumes along with their data**. Volume cleanup commands (`docker volume rm`, `docker volume prune`) must also be tightly controlled.

### 3.2. Volumes Are Not Backups, Replication, or Consistency Mechanisms

A named volume preserves data across container replacement, yet it does not solve these failures:

- Application bugs writing bad data, accidental user deletions, or ransomware encrypting data.
- Filesystem corruption, host disk loss, host deletion, or total host unavailability.
- Two processes writing to the same file without coordination.
- Raw copying of an active database directory producing an inconsistent copy.
- Backups stored on the same failing host, or backups never tested for restoration.

For critical data, define **RPO** (maximum acceptable data loss) and **RTO** (maximum acceptable recovery time), and implement matching safeguards:

1. Place state in appropriate volumes or managed storage services; define ownership and retention periods clearly.
2. Use application-aware backups: e.g., `pg_dump`/base backups plus WAL archiving for PostgreSQL, properly coordinated snapshots, or dedicated database tools.
3. Store backups off-host, enforce access controls, encrypt where appropriate, and monitor backup job success.
4. Periodically **test restores** in an isolated environment and measure actual recovery duration; an untested backup is just an assumption.
5. When downtime or data loss must be minimized, design replication/failover at the database or storage layer; replication does not replace backups because logical corruption propagates to replicas.

### 3.3. Mounts and Write Permissions Can Cause Data Loss or Exposure

Bind mounts are writable by default unless restricted. For instance, `./config:/etc/app` lets the container process modify the corresponding host files (subject to OS permissions). For read-only config files, use `./config:/etc/app:ro`; for sensitive paths, mount only the minimal file or directory needed.

When mounting a volume over a path that already contains files in the image, the existing image content at that path can become hidden during the mount. This frequently causes "missing files" errors after adding a volume. Distinguish **data shadowed by a mount** from data actually deleted.

Beyond read/write permissions, Docker does not automatically perform encryption at rest, key management, retention policies, or secure erasure. Those requirements belong to the filesystem, disk encryption, application, storage backend, or infrastructure platform.

## 4. Performance and Availability Limits

### 4.1. Resource Limits Contain Blast Radius, Not Guarantee SLAs

Without limits, a container can contend for resources with the host and sibling containers. Memory limits prevent one workload from exhausting all RAM, yet hitting the limit can cause the process to be OOM-killed. CPU limits can cause throttling and latency spikes. PID counts, open file descriptors, network connections, disk I/O, and logs can also become bottlenecks.

| Symptom | Possible container-related cause | What to check |
| --- | --- | --- |
| Container exits abruptly | OOM-kill, app crash, termination signal | Exit code, `OOMKilled`, memory consumption |
| Latency rises while container remains `running` | CPU throttling, slow I/O, downstream dependency | `docker stats`, app metrics, host disk/network |
| Unable to write more data | Host disk full, inode exhaustion, volume error, wrong permissions | Host disk/inodes, volume, logs |
| Cannot spawn processes/connections | Out of PIDs, FDs, or kernel/app limits | `pids_limit`, ulimits, host metrics |
| One service degrades another service | Shared kernel, disk, network, or downstream service | Resource limits and shared dependencies |

Limits are part of capacity planning. Run load tests, measure real usage, reserve headroom for the host and daemon, set alerts before exhaustion thresholds, and cap log growth. Setting `mem_limit: 512m` does not prove the application has enough memory to handle peak traffic.

### 4.2. `running`, `healthy`, and `available` Are Three Distinct States

- **Running:** the container's main process is still alive. This does not prove the application responds properly.
- **Healthy:** the `HEALTHCHECK` command succeeded according to its configured rules. The reliability of this signal depends on the check logic; a simple process check can miss broken database or dependency connections.
- **Available:** end users can actually complete business operations within acceptable latency and error rates across the network and downstream dependencies.

Docker Compose can use `depends_on` with `condition: service_healthy` to wait until a dependency *passes startup readiness* before starting a dependent service. That mechanism does not handle mid-run dependency disconnects later on; the application still needs proper retries, timeouts, backoff, and reconnection logic.

**Common pitfall:** Healthchecks mark a container `unhealthy`; Docker Engine does not automatically restart a container *solely because* its healthcheck failed. Policies like `restart: always`, `unless-stopped`, and `on-failure` primarily trigger when the process/container exits under matching conditions. Health-based recovery requires an appropriate monitoring or orchestration mechanism.

### 4.3. Restart Policies Are Not High Availability

`restart: unless-stopped` helps when a process crashes or the daemon restarts under policy conditions. However, it cannot handle:

- Physical host or VM power loss, network loss, or disk failure.
- An unrecoverable Docker daemon failure on that host.
- Databases, queues, or external services going down.
- A broken release crashing in a tight restart loop.
- Traffic exceeding a single instance's capacity.

Running `docker compose up --scale api=3` does not automatically deliver HA either: replicas still reside on a single host under local Compose, and you must also design load balancing, shared state, and resource contention isolation. Surviving host loss generally requires **multiple hosts**, scheduling/failover, load balancing, health-aware routing, durable storage, and a recovery plan. Docker Swarm, Kubernetes, or another orchestrator can automate parts of this, yet they must still be configured properly and tested against real failure scenarios.

### 4.4. Relationship Between Data Safety and Availability

Suppose an application runs two containers, `api` and `db`, with the database backed by a local volume:

1. `api` crashes: restart policy can relaunch it; if database connectivity holds, recovery can be fast.
2. `db` process fails: restart policy can relaunch it; data in the volume persists if storage is intact, though consistency should be checked.
3. Host loses its disk: both containers and the local volume can become unusable; restarts do not help.
4. An operator accidentally drops a table: database and replicas may still report `healthy`, yet the data is wrong; backups or point-in-time recovery are needed.

Therefore, design **process resilience**, **infrastructure fault tolerance**, and **data recovery** together—they address distinct failure modes.

## 5. Example Controlled Docker Compose Configuration

The example below models a stateless API and stateful PostgreSQL. This is a **template for analysis**: replace `example/api:1.0.0` with a real application image and ensure it includes `/app/healthcheck`, runs as UID 10001, listens on port 8080, and reads `DB_PASSWORD_FILE` from disk. In production, verify image provenance and prefer pinning by tested digest.

```yaml
# compose.yaml
services:
  api:
    image: example/api:1.0.0
    ports:
      - "127.0.0.1:8080:8080"
    environment:
      DB_HOST: db
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    mem_limit: 512m
    cpus: "1.0"
    pids_limit: 128
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 15s
    depends_on:
      db:
        condition: service_healthy
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
    networks:
      - appnet

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 30s
    networks:
      - appnet

networks:
  appnet: {}

volumes:
  pgdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

In this template, `./secrets/db_password.txt` must be created beforehand with an appropriate secret value, restricted host read permissions, and listed in `.gitignore`. Local Compose secrets are mounted as files; this is not a centralized secret rotation system. Never put real passwords into sample configs, commits, or logs.

Reading the template assumption by assumption:

| Setting | What it achieves | Remaining limitation |
| --- | --- | --- |
| `user`, `cap_drop`, `no-new-privileges` | Narrows API process privileges | Does not eliminate application, kernel, or host vulnerabilities |
| `read_only`, `tmpfs` | Restricts root filesystem writes; gives scratch space | Volumes, secrets, and other mounts have separate lifecycles and permissions |
| `ports` bound to `127.0.0.1` | Exposes API port only on host loopback in typical setups | Public Internet traffic requires a reverse proxy plus TLS/firewall rules |
| No `ports` on `db` | Database is not published to host ports via Compose | Services on the same network must still authenticate and authorize |
| `mem_limit`, `cpus`, `pids_limit` | Partially caps API resource consumption | Does not guarantee latency; does not cap every resource or disk |
| `pgdata` | Keeps database data across container recreates | Data still lives on host storage; needs backup/replication |
| `healthcheck`, `depends_on` | Starts API after database reports ready | Does not guarantee DB stays available after API starts |
| `restart: unless-stopped` | Restarts containers when stopped/crashed | Does not move workloads to another host |
| Log limits | Prevents unbounded API log growth under this driver config | Must monitor DB logs, host disk usage, and centralized log shipping |

For inspection in a test environment, you can run:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=100 api
docker stats --no-stream
docker volume ls
docker volume inspect <actual-volume-name>
```

`docker compose config` validates how Compose merges and interpolates the configuration; it **does not verify** that the image exists, the healthcheck succeeds, or backups can restore. Only run `docker compose up -d` after replacing the illustrative image with a real image and preparing the secret file.

When the database holds real data, you can export a logical PostgreSQL dump outside the container:

```bash
# Run in an environment with appropriate DB access.
docker compose exec -T db pg_dump -U app -d appdb > appdb.sql
```

The `appdb.sql` file sits on the machine running the shell and **does not automatically become a safe backup**: it must be secured, copied off-host, scheduled, monitored for failures, and restore-tested. Systems with low RPO requirements may need physical backups combined with WAL archiving / point-in-time recovery.

## 6. Verifying a Containerized System in Practice

An architecture should only be considered compliant with requirements after observation and testing. Evidence can be grouped into three areas.

### 6.1. Security

- Verify trusted image provenance, controlled digests, scanned dependencies, and an update path when CVEs arise.
- Review `USER`, mounts, Linux capabilities, network exposure, seccomp/AppArmor/SELinux, Docker socket, and daemon privileges.
- Check whether secrets appear in Dockerfiles, image layers, logs, shell history, or repositories.
- From the actual service account and container, attempt to access an *unauthorized* resource: a host path, an unrelated network service, or an ungranted secret file.
- Ensure hardening does not break legitimate functionality; document the reason and scope of any required exception.

### 6.2. Data

- Create test data, recreate the application/database containers, and verify data state after restart.
- Verify which containers have write permissions to volumes, UID/GID ownership, capacity, filesystem type, and backup access.
- Test restoring a backup into an isolated environment; verify content, consistency, and restore duration.
- Walk through a host/disk-loss scenario: where the data lives, where the latest backup sits, and who authorizes triggering recovery.

### 6.3. Availability and Incident Handling

- Simulate abnormal API process termination in staging; measure detection and recovery time under the restart policy.
- Make the database unavailable in a controlled test; observe retries, timeouts, and API behavior when the dependency returns.
- Generate representative production load; observe memory, CPU throttling, connection pools, disk I/O, and log growth.
- Simulate losing a host **only in a testing environment** if HA is required; verify traffic rerouting and where data is restored.
- Measure service and data recovery times against defined RTO/RPO targets rather than relying on `running` status.

Docker commands for tracing behavior:

```bash
docker compose ps
docker compose logs --since=15m api db
docker stats --no-stream
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' <container-id>
docker inspect --format '{{json .State.Health}}' <container-id>
docker events --since 15m
```

`.State.Health` exists only when a healthcheck is configured, and its absence does not imply an application error. If `OOMKilled=true`, correlate RAM consumption, application load, cgroups, and kernel/host info. If data appears missing after deployment, check **whether the container was recreated, the mount target changed, or the volume name changed** before assuming data was wiped.

## 7. Synthesis Scenario: E-Commerce API and Database on a Single Host

A team packages an e-commerce API via Dockerfile and deploys the API alongside PostgreSQL using Compose on a single VM. The API runs as `root`, the database has no volume, both set `restart: always`, and the team concludes the system is "secure and HA because it runs in containers."

Analyzing each claim:

1. **Security:** running as root increases process privilege if an app vulnerability is exploited; there is no evidence of capability restrictions, mount controls, image provenance, secrets management, or Docker daemon access controls. Evaluate real trust boundaries and apply least privilege.
2. **Data:** the database writes into the container writable layer. Replacing the container during an image release can wipe old data. Move state to an appropriate volume/storage, establish consistent backups, and test restores.
3. **Availability:** a restart policy can recover from a process exit, yet both the API and PostgreSQL go down if the VM fails. Define SLA, RPO, and RTO, then evaluate multi-host deployment, replicas, durable storage, and load balancing accordingly.
4. **Operations:** there are no metrics, alerts, dependency failure tests, log rotation, or load tests. Measure resource usage and run failure drills.

After adding volumes and hardening, the single-host setup improves substantially, yet it **still lacks host fault tolerance**. Investing in a multi-host architecture depends on acceptable downtime costs, data criticality, and operational maturity—not merely on whether the app is containerized.

## 8. Architectural Selection Principles

| Practical requirement | What Docker solves | What must be added |
| --- | --- | --- |
| Consistent application deployment | Dockerfile, image, Compose, and registry | CI/CD, artifact checks, rollback |
| Containing blast radius if a service is compromised | Namespaces, non-root, capabilities, seccomp, network isolation | Kernel/host hardening, secret management, RBAC, monitoring |
| Preserving data across container replacement | Volumes or bind mounts | Backups, restore testing, schema migration control |
| Process fault tolerance | Restart policies, healthchecks, and in-app error handling | Alerting, retries/backoff, timeouts, observability |
| Host fault tolerance | Not automatic with single-host Docker Engine/Compose | Multi-host, failover, load balancing, appropriate DB/storage |
| Sustaining responsiveness under load | CPU/memory/PID limits provide partial containment | Capacity planning, appropriate autoscaling, load testing, SLOs |
| Proving compliance and artifact provenance | Can integrate SBOM, scanning, signing, provenance | Release policies, auditing, control evidence, and remediation |

When choosing an architecture, start with the **failure modes you must survive**: process crash, single container failure, database failure, disk failure, host failure, or entire zone outage. Each requirement drives a different design. Docker supports implementing that design, but it does not automatically deliver guarantees beyond the scope of its mechanisms.

## References

- [Docker Engine security](https://docs.docker.com/engine/security/) — namespaces, daemon attack surface, and protection layers.
- [Rootless mode](https://docs.docker.com/engine/security/rootless/) — running the daemon and containers without host root privileges.
- [Docker storage](https://docs.docker.com/engine/storage/) and [Volumes](https://docs.docker.com/engine/storage/volumes/) — writable layers, mounts, and data lifecycle.
- [Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/) — CPU, memory, and OOM limits.
- [Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/) — `depends_on` with `service_healthy`.
- [Restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/) — semantics of restart policies.
- [Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/) and [Build secrets](https://docs.docker.com/build/building/secrets/) — protecting secrets at runtime and build time.
