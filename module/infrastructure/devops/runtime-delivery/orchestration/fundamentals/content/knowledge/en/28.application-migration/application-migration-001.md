# Surveying Configuration, Data, and Dependencies Before Moving an Application to a Cluster

Moving an application onto a container cluster changes its execution environment, how configuration is supplied, where data is stored, and how connections reach surrounding services. If you simply package source code into an image and deploy it, the application might start yet fail to log in to the database, fail to find saved files, fail to call external APIs, or lose data when a container is recreated.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners explore how workloads are orchestrated on a cluster through desired state, scheduling, discovery, storage, and workload lifecycle. Therefore, before choosing a Deployment, StatefulSet, Service, or PersistentVolumeClaim, you need to understand how the application currently runs and what conditions it needs to continue operating reliably on the cluster.

A pre-deployment survey produces a verifiable picture across three areas of information: configuration that governs application behavior, data that the application reads and writes, and dependencies required to complete a processing flow. The survey results serve as input for designing workloads, networking, storage, security, and the migration plan.

## 1. Defining Scope and Current Application State

First, determine exactly which components will be moved to the cluster. A system commonly referred to as a single application may consist of a web UI, APIs, background workers, databases, caches, message brokers, and scheduled jobs. Some components may be migrated together; others may continue to be provided by external systems.

For each component, record:

- Name, function, and the team responsible for operations.
- Source code version, runtime, system libraries, and CPU architecture in use.
- Build command, startup command, working directory, listening ports, and serving protocols.
- Number of running processes or instances; which components run continuously and which run on a schedule or by event.
- Current environment, deployment method, how versions are updated, and how rollbacks are performed when a deployment fails.
- Existing observability sources such as logs, metrics, traces, monitoring configuration, and incident history.

You can start from the repository, Dockerfile, deployment configuration files, CI/CD pipelines, and operational documentation. Then cross-check against the running environment. Configuration files may be outdated; actual environment variables or connections sometimes appear only in host or deployment-platform configuration.

The survey scope must also include components that do not reside inside the image. For example, an API may depend on an externally managed PostgreSQL database, a shared Redis instance, an email delivery service, and a payment gateway. Moving the API to the cluster does not automatically move these services along with it.

## 2. Surveying Configuration

Configuration consists of values that control application behavior and typically vary across development, testing, and production environments without requiring source code changes. You must look for configuration in files, environment variables, command-line arguments, server settings, database-stored configuration, and values supplied by the deployment platform.

### 2.1. Classifying Configuration

| Category | Examples to Find | Survey Questions |
|---|---|---|
| Runtime environment | `APP_ENV`, debug mode, timezone, locale | Which values vary by environment? |
| Service connections | hostname, port, URL, database name, topic or queue | Where does the service live and how is its name resolved? |
| Authentication | username, password, token, API key, certificate | How are secrets provisioned, rotated, and revoked? |
| Features | feature flags, business limits, integration modes | Can features be toggled without rebuilding the image? |
| Resources and performance | worker count, connection pool, cache size, timeout | Do the values fit the CPU and memory limits on the cluster? |
| Files and paths | upload directory, temp directory, certificate path | Which paths need write access and what data must survive container replacement? |
| Operations | log level, monitoring endpoints, tracing config | Can observability levels be changed safely while the app is running? |

Do not record only variable names. For each item, record the value source, data type, default value, whether it is required, applicable environments, owner, and how to verify it. You must determine precedence if the application reads the same configuration from multiple sources—for example, a config file overridden by an environment variable.

### 2.2. Separating Regular Configuration from Secret Data

In Kubernetes, a ConfigMap is suitable for non-sensitive configuration data such as environment names, service addresses, or log levels. A Secret is intended for sensitive information such as passwords, tokens, and access keys. Putting a value into a Secret does not automatically satisfy all security requirements: you must control read access with RBAC, configure encryption at rest for cluster storage, limit access scope, and maintain a secret rotation process.

Do not place real passwords, private keys, or tokens into Git, Dockerfiles, images, logs, or example configurations. For production systems, you can use an external secret manager with an appropriate synchronization mechanism to supply secrets to workloads. You must check whether the application reloads secrets when updated or requires a restart.

Example of non-sensitive configuration for an orders API:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api-config
data:
  APP_ENV: "production"
  LOG_LEVEL: "info"
  DB_HOST: "orders-db.example.internal"
  DB_PORT: "5432"
```

The manifest above only illustrates how to represent regular configuration. Connection values in a real environment must be confirmed with the service administrator. Database credentials are managed separately as secrets, not added to a ConfigMap.

### 2.3. Checking Configuration Compatibility

When changing environments, the hostname `localhost` is often a red flag to inspect: inside a container, `localhost` points to that container itself. If the database runs in another workload or system, the application must use the appropriate service name or address. Similarly, hardcoded IP addresses, file paths on legacy hosts, default timezones, proxies, CA certificates, and environment variables specific to the old platform can all cause failures.

For every configuration item, verify at least three things: whether the application receives the value; whether the value is correct for the target environment; and whether changing the value requires rebuilding the image or restarting the workload. Required configuration should be validated at startup and return a clear error if missing, rather than letting the application run partially and fail later in a business flow.

## 3. Surveying Data and State

Containers have an ephemeral lifecycle: a Pod can be replaced during updates, self-healing, or rescheduling to another node. Data that exists only in the container's filesystem can be lost when the container is recreated. Therefore, you must distinguish temporary data from data that must be persisted before deciding how to deploy.

### 3.1. Mapping Data

For each type of data, identify its current storage location, owning component, read/write pattern, criticality, and retention period. Commonly overlooked locations include upload directories, exported report files, session files, queue data, lock files, search indexes, and local application caches/copies.

| Data Type | Characteristics | Survey Direction When Moving to a Cluster |
|---|---|---|
| Business data in a database | Requires durability and consistency | Identify target database, schema, permissions, backups, and data migration plan |
| User or business files | Can be large, require long-term access | Identify object storage or volume, access permissions, and retention policy |
| Cache | Can be regenerated, but loss impacts performance | Identify TTL, warm-up/rebuilding capability, and degree of cache dependency |
| Queue or stream | May contain unprocessed work | Identify durability, retention, ordering, consumer groups, and backlog handling |
| Temporary and intermediate files | Usually can be regenerated | Identify size, lifetime, and appropriate temporary write location |
| In-memory session or state | May be tied to a single instance | Identify how to share it or move to a shared state store |

Measure current size and growth rate, and examine read/write load, record or file sizes, peak load periods, and latency requirements. For databases, you need to know the version, engine, schema, extensions, collation, replication mechanism, application accounts, and maintenance jobs. For files, you need to know ownership, permissions, directory structure, and whether multiple instances need to read or write the same content.

### 3.2. Determining Storage Requirements on the Cluster

A PersistentVolume (PV) represents a storage resource in the cluster; a PersistentVolumeClaim (PVC) is a workload's request to use storage resources. A StorageClass describes how the system provisions volumes. During the survey, determine capacity, access mode, performance, expansion capability, snapshots, backups, availability zones, and volume reclaim/retention policy.

Not every volume can be written to concurrently by multiple Pods. You must match data-sharing requirements against access modes and the actual capabilities of the storage backend. If the application only needs to store temporary files, you can use Pod ephemeral storage with an appropriate size limit. If data must survive Pod replacement, you need a persistent storage mechanism or an external storage service.

You should not run a production database inside a plain container by default just because the application has been containerized. If moving a database to the cluster, you must separately survey requirements for StatefulSets, volumes, backups, recovery, replication, upgrades, and operations. If the database remains outside the cluster, you must verify network paths, DNS, certificates, access permissions, and connection capacity from nodes or Pods.

### 3.3. Planning Data Migration

A data migration plan must answer: what data is moved, from where to where, with what tools, how long it takes, how completeness is verified, and how to roll back. Common approaches include backup and restore, batch export/import, continuous change synchronization, or combining an initial data load with a change-catch-up mechanism.

Before migrating, determine the write-freeze window or mechanism for keeping data synchronized during cutover. Test record counts, checksums, or business-level reconciliation; verify encoding, timezones, foreign keys, sequences, and permissions. You must test restoring from backups, because an untested backup file does not prove that data can be recovered. Clearly document the RPO (acceptable data loss) and RTO (target recovery time) if the system has continuity requirements.

## 4. Surveying Dependencies

Dependencies are external components or conditions that an application needs to start up or process a request. They may reside in the same cluster, on the internal network, on a cloud platform, or be operated by a third-party provider.

### 4.1. Identifying Dependency Categories

- **Runtime and operating system:** language version, native libraries, system binaries, fonts, timezone database, CA bundle, and CPU architecture.
- **Data services:** databases, caches, search engines, object storage, message brokers, and file storage services.
- **Business services:** authentication, payments, email/SMS delivery, maps, partners, and external APIs.
- **Networking and identity:** DNS, hostname, port, protocol, proxy, firewall, NetworkPolicy, TLS, certificates, and identity provisioning mechanisms.
- **Background jobs:** workers, schedulers, cron jobs, consumers, webhooks, and periodic processing tasks.
- **Operations:** logging, metrics, tracing, alerting, secret management, and deployment systems.

For each dependency, record the provider, purpose, location, protocol, port, authentication method, connection direction, criticality, and owner. Determine which dependencies must be available before the application starts, which are needed only when handling a specific feature, and which can be temporarily unavailable.

### 4.2. Diagramming Connection Flows

A bare list of hostnames does not capture the full flow. Describe the caller, callee, protocol, port, purpose, and security conditions. For example:

```mermaid
flowchart LR
    U[User] -->|HTTPS| Ingress[Ingress]
    Ingress -->|HTTP| API[Orders API]
    API -->|TCP 5432| DB[(PostgreSQL)]
    API -->|TCP 6379| Cache[(Redis)]
    API -->|AMQP| MQ[Message broker]
    API -->|HTTPS| Pay[Payment API]
    Worker[Orders worker] -->|AMQP| MQ
    Worker -->|TCP 5432| DB
    API -->|HTTPS| Store[Object storage]
```

This diagram is only an example of an ordering application. When surveying a real system, verify every connection using configuration, logs, traces, documentation, or permitted traffic observation. Do not assume two components can connect merely because they are in the same cluster.

On Kubernetes, a Service provides a stable access point for workloads inside the cluster; internal DNS helps components locate Services by name. For external services, determine hostnames and egress paths from the cluster. NetworkPolicies can restrict inbound/outbound traffic if the CNI supports the corresponding policies. You also need to check firewalls, routes, proxies, TLS, and IP allowlists on the target system. If an external provider allows only a specific range of source IPs, identify the appropriate egress mechanism for the cluster.

### 4.3. Checking Behavior When Dependencies Fail

Document timeouts, retries, backoff, circuit breakers, and connection pool limits. Unbounded retries can increase load on a failing service. For non-idempotent operations such as payments or order creation, retries must include safeguards against duplicate execution. Determine whether the application can continue serving partially when a cache, email service, or analytics system is unavailable.

Distinguish DNS errors, TCP connection errors, TLS errors, authentication errors, and business logic errors. Each category requires different diagnostics. Verify both outbound and inbound flows, including webhooks or callbacks from partners to the application.

## 5. Recording Operational Characteristics That Affect Workloads

Survey findings must provide enough detail for the deployment team to select appropriate workload types and lifecycle settings:

- **Process:** startup command, PID 1, how stop signals are received, shutdown duration, and ability to complete in-flight work.
- **Health:** startup, readiness, and liveness check endpoints or commands; conditions indicating the application is ready to receive traffic.
- **Resources:** CPU and memory usage under normal load, peak load, startup, and background tasks; burst requirements.
- **Scaling:** whether multiple replicas can run concurrently; presence of local state, lock files, singleton tasks, or consumer count limits.
- **Filesystem and permissions:** writable directories, UID/GID, access permissions, requirements for privileged mode, hostPath, or host networking.
- **Logging and monitoring:** whether logs can write to stdout/stderr; whether metrics, traces, and request identifiers are preserved across multiple replicas.

This information connects directly to scheduling, self-healing, and autoscaling. For example, an application that stores sessions in per-Pod memory may fail when a subsequent request is routed to another replica. A worker that does not handle stop signals may be killed mid-update. A container that writes persistent files to its local filesystem will lose data when the Pod is replaced.

## 6. An Applicable Survey Process

Follow a repeatable sequence and preserve evidence for every conclusion:

1. **List components.** Enumerate APIs, UIs, workers, schedulers, databases, and related services; define migration scope.
2. **Collect configuration.** Read deployment files, environment variables, startup flags, and current platform configuration. Cross-check against actual values the application receives.
3. **Map data.** Locate databases, volumes, writable directories, caches, queues, and sessions; classify data as persistent, temporary, or regenerable.
4. **Map dependencies.** Trace key business flows end to end; record internal and external connections, protocols, authentication, and network requirements.
5. **Observe at runtime.** Use logs, metrics, traces, and permitted connectivity checks to uncover hidden dependencies or undocumented configuration.
6. **Confirm with owners.** Consult development, data, networking, security, and operations teams regarding requirements, limits, maintenance schedules, and recovery procedures.
7. **Verify in a test environment.** Use configuration close to the target environment; confirm the application starts, accesses data, reaches required services, and handles temporary dependency failures.
8. **Finalize the survey record.** Document unverified assumptions, risks, decisions needed, and responsible owners before designing the deployment.

Do not collect secrets by copying them into survey documents. Record only reference names, where they are managed, owners, and provisioning procedures. When running verification commands, use a least-privilege account and comply with environment access controls.

## 7. Example: Surveying an Ordering Service

Suppose a system has `orders-api` receiving requests, `orders-worker` processing orders asynchronously, PostgreSQL storing business data, Redis storing cache, and a message broker dispatching work. The API also calls a payment gateway and object storage.

| Component | Configuration to Verify | Data or Dependencies | Pre-Migration Questions |
|---|---|---|---|
| `orders-api` | port, log level, database URL, timeout | PostgreSQL, Redis, broker, payment API, object storage | Can it run multiple replicas? What conditions determine readiness? |
| `orders-worker` | worker count, concurrency, shutdown timeout | broker, PostgreSQL | When a Pod stops, how are in-flight messages acked or redelivered? |
| PostgreSQL | hostname, port, database, TLS, pool size | orders and transaction history | Is the database outside or inside the cluster? Who owns backups and cutover? |
| Redis | endpoint, TTL, namespace | cache or session | Can the data be regenerated? Does losing cache break business logic? |
| Payment API | URL, API key, certificate, timeout | payment provider | Is egress allowed? Can retries cause duplicate payments? |
| Object storage | endpoint, bucket, region, permissions | invoices and attachments | Do existing files need to be migrated? Are permissions and integrity verified? |

In this example, `APP_ENV`, `LOG_LEVEL`, and service hostnames can be regular configuration; payment API keys and database credentials are secrets. Orders in PostgreSQL and invoices in object storage must be preserved. Redis cache can be regenerated if the system confirms it does not hold unique business state. Pending messages in flight must be accounted for at cutover time to avoid losing or duplicating work.

If both the API and worker access PostgreSQL, moving only the API to the cluster still requires a secure connection path from the cluster to the database. If the worker runs multiple replicas, you must verify consumer group or locking mechanisms so a job is not processed concurrently by mistake. Deployment decisions should be finalized only after these conditions are verified.

## 8. Output Record and Survey Completion Criteria

A survey record reusable across design and deployment should include:

- Component inventory with versions, runtimes, startup commands, and owners.
- Configuration table with value source, data type, environment, sensitivity level, and update method.
- Data map with storage location, size, growth rate, durability requirements, backups, and migration plan.
- Dependency diagram showing connection direction, protocol, port, authentication, and network requirements.
- Operational characteristics: ports, health checks, shutdown, CPU/memory, system permissions, and multi-replica capability.
- List of assumptions, risks, unverified items, decisions needing owner sign-off, and responsible persons.

A survey is considered sufficient to proceed to design when every in-scope component has an owner; required configuration and secrets are identified; data requiring preservation has a target storage and migration plan; critical dependencies have verified connection paths; key operational requirements are recorded; and all open questions have an assigned owner responsible for resolution.

Survey quality determines the reliability of subsequent steps. Only when you clearly understand what configuration the application needs, what data must persist, and what dependencies must be reachable can the deployment team choose appropriate workloads, Services, volumes, network policies, and migration procedures on the cluster.
