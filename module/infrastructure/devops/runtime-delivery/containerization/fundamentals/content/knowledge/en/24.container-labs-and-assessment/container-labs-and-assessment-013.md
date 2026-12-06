# Assessment Designing Image, Network, Storage, and Resource Limits for an Application

This assessment requires designing how to package and operate a web/API application using containers on a Docker host with finite resources. Learners must select appropriate images, segment networks, decide which data needs persistence, configure volumes and CPU/memory/PID limits, and explain how to verify the configuration. A passing design balances runnability, maintainability, security, and resource usage; simply writing a syntactically valid Compose file is not enough.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners learn how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. This assessment synthesizes those competencies into a concrete scenario complete with requirements, deliverables, acceptance criteria, and a self-evaluation rubric.

## 1. Assessment Objectives

After completing this assessment, learners will be able to:

- Select images and base images based on runtime, dependencies, platform, support lifecycle, and attack surface.
- Design networks that expose only required endpoints.
- Distinguish temporary data, persistent data, named volumes, and bind mounts.
- Configure data ownership matching the container runtime user.
- Allocate CPU, memory, and PID limits within a host budget.
- Write readable, inspectable, and operable Compose configurations.
- Verify images, networks, mounts, and resource limits after container creation.
- Explain trade-offs and assumptions that still require validation via load testing.

## 2. Scenario

You are tasked with deploying an internal order-management application named `order-api`. The architecture consists of a reverse proxy, an API, and PostgreSQL. The API is written in Java 21 / Spring Boot; the database stores order state; users upload attachments.

Deployment environment specifications:

| Component | Requirement or Constraint |
|---|---|
| Docker host | Linux, 4 vCPUs, 8 GiB RAM |
| System budget | Reserve roughly 2 GiB for OS, Docker daemon, monitoring, and operational headroom |
| Application | A Spring Boot API running on Java 21 |
| Database | PostgreSQL, current dataset roughly 50 GiB |
| File uploads | Uploaded attachments must survive API container recreation |
| Access | Users connect through an HTTPS reverse proxy |
| Network | Database must not be directly reachable from external clients |
| Image | Must be traceable to source revision and image digest |
| Security | Application process runs as an unprivileged user; secrets must not be stored in images |
| Resources | No single container may consume unbounded CPU or memory on the shared host |
| Recovery | Database and uploaded files must have backups per organizational policy |

You may assume the Docker Compose plugin and Docker Engine are installed on the host. No benchmark results have been provided yet, so all initial resource limits must be treated as starting baselines requiring measurement-based validation.

## 3. Target Architecture Diagram

The minimum design includes three services:

~~~text
Client
  |
  | HTTPS
  v
Reverse proxy
  |
  | network edge
  v
Order API
  |
  | network data
  v
PostgreSQL

Persistent data:
  PostgreSQL  -> named volume db_data
  Uploads     -> named volume api_uploads
~~~

Initial principles:

- Only the reverse proxy receives traffic from the host or ingress.
- The API accepts requests only from the reverse proxy and communicates with the database.
- PostgreSQL participates only in the data network.
- The database publishes no ports to the host.
- Database data and uploaded files do not reside in container writable layers.
- Secrets are supplied at runtime via an appropriate mechanism.
- Each service has resource limits aligned with its role.

You may propose a different architecture if you explain how it satisfies every requirement.

## 4. Part A — Image Selection

### 4.1. Tasks

Select images for:

1. `order-api`.
2. PostgreSQL.
3. Reverse proxy.

For each image, specify:

- Proposed repository and tag.
- OS/architecture or platform.
- Required runtime.
- Why that base image was chosen.
- Components excluded from the runtime image.
- How to pin images by digest in release environments.
- How to apply security patches without losing traceability.

### 4.2. Selection Criteria

For the Java API:

- Use a JRE runtime image if the app only runs a JAR; exclude Maven/JDK from the runtime stage unless required.
- Prefer maintained base images from trusted publishers.
- Match the exact Java major version and CPU architecture.
- Run with an unprivileged UID/GID.
- Use multi-stage builds to separate compile/test from runtime.
- Do not copy `.env`, private keys, credentials, or `.git` directories into the image.

For PostgreSQL:

- Select a major version supported by the application.
- Define a minor/patch release update policy.
- Use the official image or an organization-approved source.
- Store the data directory in a dedicated volume.
- Never use `latest` as a release identifier.

For the reverse proxy:

- Choose an image supporting TLS, routing configuration, and required logging.
- Keep configuration in managed files or versioned images.
- Expose only required ports.

### 4.3. Sample Dockerfile for the API

The snippet below illustrates a multi-stage build. JAR paths, Maven version, and base images must match the actual repository:

~~~dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml .
COPY src ./src
RUN mvn -B -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
RUN useradd --system --uid 10001 --create-home app
COPY --from=build /workspace/target/*.jar /app/app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

In release pipelines, replace base image tags with verified references pinned by digest. Tests must execute before the release build or against the exact image digest to be released. Do not rebuild a different image after testing and assume it is the same artifact.

Minimum `.dockerignore` to consider:

~~~text
.git
.env
.env.*
target
*.log
secrets/
~~~

Ignore only paths the Dockerfile does not need. If the project uses the Maven Wrapper, `.mvn` and `mvnw` may need to stay in the build context.

## 5. Part B — Network Design

### 5.1. Tasks

Draw a network topology and show which services join each network. Specify:

- Which host ports are published.
- Which ports exist only on internal networks.
- Which services can resolve which service DNS names.
- Whether the database can accept connections from external clients.
- Whether HTTPS traffic terminates at the reverse proxy or the API.

### 5.2. Recommended Design

Create two user-defined bridge networks:

- `edge`: connects the reverse proxy to the API.
- `data`: connects the API to PostgreSQL, configured with `internal: true` if the database network needs no outbound connectivity.

The reverse proxy joins only `edge`. The API joins both `edge` and `data`. PostgreSQL joins only `data`.

~~~text
                 Host / Ingress
                       |
                127.0.0.1:8443
                       |
                 +-----------+
                 |  proxy    |
                 +-----------+
                       |
                 network edge
                       |
                 +-----------+
                 | order-api |
                 +-----------+
                       |
                 network data
                       |
                 +-----------+
                 | postgres  |
                 +-----------+
~~~

The API reaches the database via DNS service name `db` on network `data`. External clients have no direct path to the database as long as no ports are published and host firewall/policies open no alternative paths.

### 5.3. Published Ports

Publish only the reverse proxy port per actual topology. For example:

~~~yaml
ports:
  - "127.0.0.1:8443:443"
~~~

Loopback binding suits setups with an ingress or load balancer on the same host. If clients connect directly to the host, bind to an authorized interface address and configure firewall rules accordingly. Do not publish `8080:8080` for the API or `5432:5432` for PostgreSQL by default.

`EXPOSE` in a Dockerfile is metadata describing the application port; it does not automatically publish ports on the host.

## 6. Part C — Storage Selection and Data Ownership

### 6.1. Tasks

Classify data into:

- Data that must survive container recreation.
- Temporary regenerable data.
- Configuration and secrets.
- Logs and observability data.

For each group, select writable layer, named volume, bind mount, `tmpfs`, or external storage, and explain why.

### 6.2. Recommended Design

| Data | Storage Location | Rationale |
|---|---|---|
| PostgreSQL data directory | Named volume `db_data` | Decouples data from container lifecycle |
| Uploaded files | Named volume `api_uploads` | Preserves files when API container is replaced |
| Proxy configuration | Read-only bind mount or dedicated config image | Easy version control and prevents writes |
| Database password | Runtime secret | Never baked into images or committed to Git |
| Temporary files | `tmpfs` or container temp directory | Does not require long-term retention |
| Application logs | `stdout`/`stderr` and logging driver | Easy collection, rotation, and monitoring |

Never place database data in the writable layer. Do not use anonymous volumes for important data when explicit lifecycle management is required.

### 6.3. Ownership

In the example, the API image runs as UID/GID `10001:10001`. The upload volume must allow that identity to read/write the required directory. The PostgreSQL image uses its own user; never `chown` the database volume to the API's UID.

On Linux hosts, access permissions are enforced by numeric UID/GID, mode bits, ACLs, and policies such as SELinux. Container usernames do not automatically match host usernames.

For new named volumes, verify actual ownership after initial creation. For pre-existing volumes, changes to the Dockerfile do not automatically alter existing volume metadata.

### 6.4. Backup and Recovery

The design must specify:

- PostgreSQL native backup tools or an appropriate physical backup approach.
- How uploaded files are backed up.
- How consistency between database metadata and uploaded files is maintained.
- An independent backup storage location off the Docker host.
- Retention, encryption, checksums, and designated owners.
- Restore testing and restoration sequence.

If the database stores metadata referencing uploaded files, database backups and upload backups must share a consistent point-in-time or reconciliation procedure. Two backups taken at different timestamps can leave database metadata referencing files missing from the upload snapshot.

## 7. Part D — Resource Limits

### 7.1. Tasks

Propose CPU, memory, and PID limits for each service. The total budget must preserve headroom for the OS, Docker daemon, monitoring, page cache, and operational tasks.

### 7.2. Host Budget

The host has 4 vCPUs and 8 GiB RAM. Assume roughly 2 GiB is reserved for the OS, daemon, monitoring, and baseline overhead. The remainder is the maximum reference budget for workloads; avoid allocating all of it as hard limits if other workloads may run.

A starting configuration could be:

| Service | Starting CPU Limit | Starting Memory Limit | Starting PID Limit |
|---|---:|---:|---:|
| Reverse proxy | 0.25 CPU | 256 MiB | 64 |
| Order API | 1 CPU | 1.5 GiB | 128 |
| PostgreSQL | 1.5 CPU | 2.5 GiB | 256 |
| Total | 2.75 CPU | 4.25 GiB | 448 |

These figures are initial assumptions to begin evaluation, not proven production sizing. Benchmark and monitor peak memory, CPU throttling, thread/process counts, connection counts, and database caching to tune them.

### 7.3. Meaning of Limits

- `cpus`: caps CPU time equivalent to the specified number of CPUs; not a CPU reservation.
- `mem_limit` or corresponding memory limit: hard limit; exceeding it can trigger OOM kill.
- `pids_limit`: caps process/task count in the cgroup per runtime/kernel semantics.
- CPU shares/weight: relative weight during CPU contention, not equivalent to a hard quota.
- Memory reservation: soft threshold/relative guarantee depending on runtime; does not replace hard limits.

Do not size memory limits solely around average usage. Account for startup peaks, heap, native memory, thread stacks, caches, and replica counts.

## 8. Part E — Finalizing the Compose Configuration

This is a reference configuration for learners to refine. Image references must be replaced with built/tested artifacts pinned to verified tags/digests; secret files must exist; proxy configs and the API healthcheck must match the application.

~~~yaml
services:
  proxy:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8443:443"
    volumes:
      - ./deploy/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./deploy/tls:/etc/nginx/tls:ro
    networks:
      - edge
    cpus: "0.25"
    mem_limit: 256m
    pids_limit: 64
    depends_on:
      api:
        condition: service_healthy

  api:
    image: registry.example.com/team/order-api:1.0
    user: "10001:10001"
    environment:
      SPRING_CONFIG_IMPORT: optional:configtree:/run/secrets/
      SPRING_DATASOURCE_URL: jdbc:postgresql://db:5432/orders
      SPRING_DATASOURCE_USERNAME: orders_app
    secrets:
      - source: db_password
        target: spring.datasource.password
    volumes:
      - api_uploads:/var/lib/order-api/uploads
    networks:
      - edge
      - data
    depends_on:
      db:
        condition: service_healthy
    cpus: "1.0"
    mem_limit: 1536m
    pids_limit: 128
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 30s

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders_app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - data
    cpus: "1.5"
    mem_limit: 2560m
    pids_limit: 256
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders_app -d orders"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 20s

volumes:
  db_data:
  api_uploads:

networks:
  edge:
    driver: bridge
  data:
    driver: bridge
    internal: true

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Items to finalize before use:

- Replace example images with built API images and verified proxy/database images; pin digests for releases.
- Ensure `deploy/nginx.conf`, `deploy/tls`, and the secret file exist in the Compose environment.
- `/app/healthcheck` must be an actual program present inside the API image that checks true readiness. Otherwise, replace it with an appropriate healthcheck; never keep an assumed command.
- Spring Boot must support reading configuration from a config tree. `SPRING_CONFIG_IMPORT` requires a secret property file matching `spring.datasource.password`.
- TLS certificates must be provisioned and rotated through a separate lifecycle process.
- If the ingress host is not the same machine, change the host binding to an approved interface and apply firewall rules.
- Validate the Compose syntax against your installed Docker Compose version; do not assume all resource properties behave identically across all runtimes.

The database has no `ports` mapping. Nor does the API publish ports directly to the host. The API receives traffic solely from the proxy over the `edge` network and reaches the database over the `data` network.

## 9. Part F — Design Verification

Learners must provide commands or equivalent evidence demonstrating the design works.

### 9.1. Configuration Validation

~~~bash
docker compose config
~~~

Confirm images, volumes, networks, secrets, and resource limits render cleanly. Never share raw output if it contains secrets.

### 9.2. Pulling Images and Checking Metadata

~~~bash
docker compose pull
docker image inspect registry.example.com/team/order-api:1.0
~~~

Verify OS, architecture, digest, user, entrypoint, command, and labels. In pipelines, record exact digests.

### 9.3. Starting and Checking Status

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=100
~~~

Verify the database is `healthy` before the API serves traffic. Check API and proxy healthchecks.

### 9.4. Verifying Networks and Ports

~~~bash
docker network ls
docker network inspect <project>_edge
docker network inspect <project>_data
docker port <proxy-container>
~~~

Demonstrate:

- The host publishes only the proxy port.
- The API has no host port bindings.
- PostgreSQL has no host port bindings.
- The API resolves `db` on the `data` network.
- Containers outside a network cannot reach internal endpoints per design.

### 9.5. Verifying Volumes

~~~bash
docker volume ls
docker volume inspect <project>_db_data
docker volume inspect <project>_api_uploads
docker inspect --format '{{json .Mounts}}' <api-container>
~~~

Create a test upload file, recreate the API container, and verify the file persists. Perform this on test data, never directly on production data.

### 9.6. Verifying Resources

~~~bash
docker stats --no-stream
docker inspect --format '{{.HostConfig.NanoCpus}} {{.HostConfig.Memory}} {{.HostConfig.PidsLimit}}' <api-container>
~~~

Compare actual values against expected configuration. Then run load tests and monitor CPU throttling, peak memory, OOM events, PID usage, and latency.

## 10. Deliverable Requirements

Submit a design package containing:

1. An image selection table for proxy, API, and database, with rationale and digest-pinning strategy.
2. A network diagram showing service membership, published ports, and database access paths.
3. A table classifying data, mount types, backup methods, and data owners.
4. A table of CPU, memory, and PID limits per service, with budget calculations.
5. A complete Compose file or equivalent configuration.
6. A list of preflight and post-deployment verification commands.
7. An explanation of assumptions, risks, and remaining measurements needed.

Never include real passwords, private keys, or actual secrets in submissions. Use mock values and explain how secrets are injected at runtime.

## 11. Acceptance Criteria

The design is considered passing when:

- Images match runtime and platform, and never use `latest` as a release identifier.
- The API runs as an unprivileged user.
- Images are traceable to source revisions and digests.
- Only the reverse proxy publishes ports within the requested scope.
- The database is not published directly to the host.
- Networks separate `edge` and `data` traffic.
- Database data and uploads reside in persistent storage.
- Secrets are not baked into images or committed directly to repositories.
- Resource limits are set per service and the total budget preserves headroom.
- Health checks and dependency readiness are properly configured.
- Backup/restore plans exist for both database and uploaded files.
- Commands or evidence exist to verify ports, mounts, and resource limits post-deployment.

## 12. Grading Rubric

| Category | Points | Required Evidence |
|---|---:|---|
| Image and runtime | 20 | Suitable base image, multi-stage, non-root, digests, and metadata |
| Network | 20 | `edge`/`data` segmentation, only proxy published, database unexposed |
| Storage and ownership | 20 | Suitable named volumes, proper permissions, backup/restore, and retention |
| Resource limits | 20 | Justified CPU, memory, PIDs and sensible total budget |
| Verification and explanation | 20 | `compose config`, `inspect`, health, `stats`, trade-offs, and risks |
| **Total** | **100** | |

Suggested scoring tiers:

- **90–100:** Consistent, verifiable design with clear trade-off explanations and operational planning.
- **75–89:** Meets primary requirements; lacks some verification details or optimization explanations.
- **60–74:** Runs at a basic level but has gaps in networking, storage, resource limits, or verification.
- **Below 60:** Misses one or more core requirements or introduces significant operational risk.

## 13. Post-Completion Analysis Questions

1. If the API upgrades from Java 21 to Java 25, which image layers change and what must be retested?
2. Why should the database not publish ports merely for debugging convenience? How can administrators safely access the database?
3. If the API scales to three replicas, are local named volumes still suitable for uploads? When are object storage or shared storage required?
4. When the database container is recreated, what ensures data persists?
5. If the API memory limit drops from 1.5 GiB to 512 MiB, which metrics should be monitored to decide if it is viable?
6. How does CPU quota differ from CPU shares/weight?
7. If a container is `OOMKilled`, which logs, `inspect` fields, and cgroup metrics should be examined?
8. Why can `docker compose down -v` be dangerous for database data?
9. If the host had only 2 vCPUs and 4 GiB RAM, how would you adjust the topology or resource budget?
10. If the reverse proxy and API shared a single bridge network alongside the database, what are the risks and trade-offs?

## 14. Extended Scenarios

### Scenario A — API Needs Horizontal Scaling

Traffic rises and three API replicas are needed. Evaluate:

- How the reverse proxy load-balances requests.
- Whether the API is truly stateless.
- Where user sessions are stored.
- Whether uploads need shared access across replicas.
- Database connection pools and total connection counts.
- Total CPU/memory budget multiplied across replicas.

If uploads reside in a container-local named volume, a file written by replica A may be unavailable to replica B. Propose suitable object storage or shared storage and explain consistency guarantees.

### Scenario B — Rapid Database Growth

Data grows from 50 GiB to 300 GiB. Evaluate:

- Filesystem capacity and quotas.
- IOPS/throughput and latency.
- Backup windows and restore durations.
- Snapshots/replication.
- Retention and storage costs.
- Migration plan to appropriate storage.

Do not try to solve disk capacity limits merely by increasing memory limits.

### Scenario C — Host Memory Exhaustion

The host begins experiencing OOM events when API and database are under simultaneous load. Collect:

- `docker stats`.
- Container state and `OOMKilled`.
- `memory.current`/`memory.max` in cgroups.
- JVM heap and native memory.
- PostgreSQL shared buffers/cache.
- Total memory across services and host.

Propose evidence-based adjustments; never raise limits beyond physical RAM without evaluating overcommit.

### Scenario D — Recovering from Accidental Volume Deletion

The database volume is deleted while backups still exist. Plan:

1. Identify backup ID, timestamp, and database version.
2. Verify checksums and encryption keys.
3. Create a new volume.
4. Restore using the native method.
5. Validate consistency and business data.
6. Reconnect the application in an isolated environment.
7. Shift traffic after confirmation.

State realistic RPO/RTO and potential data loss.

## 15. Design Decision Report Template

Learners may use the following structure:

~~~text
Application:
Source revision:
Image references and digests:

Image decisions:
- Proxy:
- API:
- Database:

Network:
- Published host ports:
- Internal networks:
- Service-to-service paths:

Storage:
- Database volume:
- Upload volume:
- Config/secrets:
- Backup and restore:
- Data owner:

Resource budget:
- Proxy CPU / memory / PIDs:
- API CPU / memory / PIDs:
- Database CPU / memory / PIDs:
- Host headroom:

Validation:
- Compose config:
- Image inspect:
- Network inspect:
- Volume inspect:
- Health:
- Resource observations:

Risks and assumptions:
Next measurements:
~~~

## 16. Pre-Submission Self-Check

Before submitting, ask yourself:

- Can I explain why each image was selected?
- Can I point to the exact ports exposed on the host?
- Does the database have any direct access path from external clients?
- If the API container is removed/recreated, do uploads persist?
- If the database container is replaced, does data remain in the volume?
- Do I know who owns the data and how to restore it?
- Do total resource limits fit the host with headroom?
- Did I inspect the actual rendered Compose configuration?
- Do I have runtime evidence matching the design?
- Can I explain trade-offs and what needs benchmarking next?

## Conclusion

This assessment requires producing a container design that is explainable and verifiable from image to runtime. Images must match runtime and platform with traceable digests; networks must restrict access paths and keep the database unexposed; volumes must persist data across container lifecycles with clear ownership and backups; and CPU, memory, and PID limits must align with host budgets and real measurements. A solid design does not merely start cleanly—it can also be inspected, updated, restored, and scaled without losing data or granting excessive privileges.
