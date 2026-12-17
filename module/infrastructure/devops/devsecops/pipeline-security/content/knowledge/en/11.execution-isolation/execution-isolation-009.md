# Auxiliary Job Services and Data Sharing Scope

A CI/CD job does not run only its primary script. For testing or building, a job may spin up databases, caches, message brokers, mock services, browser automation, proxies, or helper containers. These components are commonly called auxiliary services, service containers, or sidecars. They help create realistic test environments, yet also introduce extra paths for network access, data, credentials, and runner resources.

Within **DEVSECOPS_PIPELINE_SECURITY**, teams must determine precisely what auxiliary services share with the job and with other jobs. A service container may share a network with the job, expose data over mapped ports, or mount volumes if settings permit. Steps within the same job may share workspaces, environment variables, or caches. Self-managed runners may retain data after a job finishes. Therefore, never treat a sidecar as an automatic security boundary; real isolation depends on platform and runner configuration.

## 1. What Are Auxiliary Services in a Job?

Auxiliary services are processes or infrastructure components launched to support a test, build, or deployment step. Common examples:

- **Test databases:** PostgreSQL, MySQL, or compatible databases for running migrations and integration tests.
- **Caches or key-value stores:** Redis or similar services for testing caching, sessions, and queues.
- **Message brokers:** components receiving and publishing events to test asynchronous processing.
- **Mock services:** mock APIs, emulators, or stubs simulating external systems.
- **Browser/test services:** browser automation, Selenium/WebDriver, or UI testing services.
- **Proxies and gateways:** components supporting connectivity, authentication, or routing tests.
- **Auxiliary agents:** scanners, collectors, telemetry agents, or inspection tools running alongside the job.

These components may run as containers, host processes on the runner, Kubernetes Pods, or external shared services. Clearly distinguish deployment models because network sharing, filesystems, and lifecycles differ.

| Type | How It Operates | Scope to Inspect |
|---|---|---|
| Service container/sidecar | Helper container started by the CI platform alongside the job. | Network namespace, port mappings, image, user, volumes, capabilities, and lifecycle. |
| Local process on runner | Job spawns a daemon or executable directly on the execution machine. | OS user, process tree, sockets, temp files, listening ports, and leftover data. |
| External shared service | Job connects to a database, cache, broker, or API on separate infrastructure. | Connection identity, network policy, tenant, shared data, and cross-access permissions. |
| Auxiliary Pod or workload | Job interacts with containers/pods provisioned by an orchestrator. | Namespace, service account, network policy, volumes, RBAC, and cluster permissions. |

## 2. Mapping Sharing Boundaries Before Configuring

For each auxiliary service, identify these boundaries:

1. **Process boundary:** which processes can send signals/commands, read environment variables, or control the service?
2. **Network boundary:** do the job and service share a network namespace or connect over mapped ports? Can ports be reached from the host or other jobs?
3. **Filesystem boundary:** does the service mount the workspace, home directory, sockets, or host paths? Can the job read the service's config files?
4. **Data boundary:** which job's data resides in the database, cache, or broker? Are namespaces, databases/schemas, key prefixes, or tenants isolated?
5. **Identity boundary:** under which user/service account does the service run? Which credentials are issued and who can read them?
6. **Lifecycle boundary:** when is the service created and destroyed? Do volumes, logs, snapshots, or data persist post-job?
7. **Resource boundary:** does the service have CPU, memory, disk, process, and network limits? Can one job degrade the runner or other jobs?

Diagrams should show both data flows and privilege flows. For example, a job might reach a database over `localhost` or a service name on a private network while database credentials are injected via environment variables. Those two flows may carry different sharing scopes.

## 3. Network and Port Sharing Scope

Service containers usually need to talk to the main job. Some platforms create a dedicated network for the job and services; others map container ports onto the host; routing depends on the runner and configuration. Verify real behavior rather than assuming only the intended job can reach the service.

Controls to apply:

- Expose only ports needed by the job; avoid publishing database or broker ports to broad networks unnecessarily.
- Prefer per-job private networks or isolated namespaces with policies restricting sources and destinations.
- Never use host networking or share network namespaces without clear justification.
- Bind services to appropriate interfaces; avoid binding all interfaces when only local/internal access is needed.
- Restrict outbound networks of both services and jobs to required destination lists.
- Prevent auxiliary services from reaching management networks, metadata endpoints, or production systems unnecessarily.
- Verify mapped ports do not collide and cannot be claimed or accessed unexpectedly by other jobs.
- Use TLS and authentication when data or credentials traverse observable networks; never rely solely on ports residing on an internal network.

Never share a single open-port test database across multiple jobs on a shared runner without isolating and authenticating each client. When shared services are unavoidable, enforce separate tenants/databases, separate credentials, network policies, and explicit data cleanup.

## 4. Filesystem, Workspace, and Volume Scope

Service containers do not automatically gain read access to a job's workspace. That access arises via volume mounts, shared sockets, or running processes on the same host. Broad mounts can expose source code, config files, temporary secrets, or artifacts to the service; conversely, the job could tamper with files used by the service.

Review:

- Is the entire workspace mounted into the service, or only a required data directory?
- Are volumes writable? Can configs and static inputs use read-only mounts?
- Are `/var/run/docker.sock`, container runtime sockets, host root, or home directories mounted?
- Are secret files inside mounted directories or readable by the service?
- Can the service create symlinks or files outside expected paths?
- Are volumes deleted post-job or retained across runs?
- Does runner cleanup genuinely remove volumes, containers, processes, and temp files?

Mount only necessary paths. Never share host filesystems or administrative sockets with ordinary auxiliary services. When data sharing is required, create a dedicated directory with least privilege and omit out-of-scope secrets. Use per-job ephemeral volumes and delete them upon completion.

Workspaces across steps in the same job are normally shared to pass code and build outputs. Therefore, an early step executing untrusted code can leave files, scripts, or configs affecting later steps. For jobs holding secrets or release privileges, move untrusted-code steps to a separate job and transfer needed data via verified artifacts.

## 5. Data Sharing Scope in Databases, Caches, and Brokers

Auxiliary services can hold sensitive data even when serving only tests. Sample data may include personal data, dummy tokens, production-copied dumps, or test results containing internal details.

### Test Databases

- Create a separate database/schema per job or run whenever possible.
- Use a dedicated user with rights strictly on that database/schema; never use shared admin accounts.
- Prefer synthetic or anonymized data; never copy production data without approval and protective controls.
- Run migrations with short-lived required rights; the test application account does not need server admin rights.
- Delete databases or volumes post-job; never reuse data across different repositories or trust levels.
- Avoid writing full connection strings or sensitive data into test logs.

### Caches and Key-Value Stores

- Separate namespaces, database indexes, or key prefixes by job/repository; scope read/write credentials accordingly.
- Never store real tokens, sessions, or secrets in caches potentially shared across jobs.
- Govern who can write caches; data created by untrusted jobs must never be automatically trusted in release jobs.
- Set TTLs and deletion policies; never retain sensitive data longer than required.

### Message Brokers

- Partition topics, queues, or virtual hosts by job/environment.
- Issue separate publish/consume credentials restricted strictly to needed topics.
- Never place production data or real credentials into test messages.
- Purge queues and messages after tests; set short retention and restrict log read access.

## 6. Identities and Secrets for Auxiliary Services

Service containers may require initialization passwords, API tokens, or resource credentials. Never hardcode static secrets in Dockerfiles, images, command lines, committed config files, or image defaults. Use a secret manager or CI secret injection to supply narrowly scoped, short-lived test credentials.

Core principles:

- Each job or run gets unique credentials; avoid shared passwords across repositories or environments.
- Issue credentials strictly to initialization or test steps that genuinely need them.
- If a service does not need cloud or registry calls, grant no workload identity/OIDC.
- If the service must authenticate with the job, use dedicated credentials scoped strictly to that service and destroy post-job.
- Never pass secrets to unneeded actions/plugins or untrusted pull request code.
- Disable config logs that may print environment variables, passwords, or tokens.
- Never embed secrets in health check commands, labels, annotations, URLs, or container names.
- Revoke credentials at job completion where supported; otherwise use self-expiring test credentials valid only inside ephemeral environments.

A service and job may share a network without sharing an identity. The fact that a job accesses a test database does not mean the database service needs repository read rights or cloud API permissions.

## 7. Selecting Images and Hardening Service Configurations

Service images are code executed on runners. If an image is tampered with or bundles unnecessary tools, it can impact jobs, data, and networking. Apply supply chain controls comparable to application build images:

- Pull images from approved registries and verify release provenance.
- Pin images by immutable digests rather than mutable tags in sensitive pipelines.
- Scan for vulnerabilities and update images periodically; assign owners to shared images.
- Run as a non-root user when supported by the service.
- Use read-only filesystems where suitable; attach separate writable volumes for needed data.
- Drop unnecessary Linux capabilities, disable privileged mode, and never mount host sockets.
- Cap CPU, memory, disk, processes, and lifetime.
- Never download unverified initialization scripts and run them with elevated privileges.

If service images are internally maintained, govern Dockerfiles, dependencies, build workflows, digests, and release processes like any software artifact. When images change, review impacts on permissions, ports, volumes, and shared data.

## 8. Health Checks, Initialization, and Execution Ordering

Jobs can start before services are ready. When test scripts connect too early, teams often raise timeouts or retries; however, uncontrolled retries can mask broken services or overload runners.

- Use health checks verifying actual service readiness, not merely process existence.
- Wait for healthy state before running tests.
- Configure bounded timeouts and retry counts with appropriate backoff.
- Initialize databases/schemas via idempotent migrations and record schema versions.
- Keep secrets out of health check payloads and startup logs.
- When a service fails readiness, abort the job with messages free of sensitive data.
- Define which service stops first, which volumes delete, and which logs persist as evidence.

Never treat a passing health check as proof a service is secure. Health checks report only operational liveness; privileges, images, networks, and data still require independent controls.

## 9. Isolation Across Jobs, Repositories, and Trust Levels

A shared runner executes multiple jobs over time. If services, volumes, networks, or caches are not cleaned properly, data from an earlier job can taint the next. Risk rises when fork jobs and trusted release jobs share infrastructure.

Apply:

- Single-use runners or fresh VMs/containers for jobs handling untrusted code and jobs holding secrets.
- Separate runner pools by repository or trust level when access requirements differ.
- Provision dedicated services, networks, and volumes per job; avoid fixed names or ports that collide.
- Never share auxiliary services between fork pull requests and release jobs.
- Clean up containers, networks, volumes, processes, and temporary files post-job, including on failure or cancellation.
- Verify cleanup when runners disconnect or jobs terminate abnormally.
- Never feed caches or artifacts from untrusted jobs into privileged jobs as executable input without verifying digests and origin.

If an external service must be shared, enforce separate tenants or schemas, distinct credentials, network policies, and quota caps. Periodically verify one job's data cannot be read or altered by another.

## 10. Resource Limits and Cross-Impact Prevention

Auxiliary services can exhaust resources or disrupt runners. Buggy tests, heavy queries, message loops, or unbounded logs can degrade other jobs and stall releases.

- Set CPU, memory, disk, and process limits per service.
- Cap job duration and service lifetime.
- Cap log sizes, test artifacts, and seed data.
- Enforce per-tenant quotas on shared databases, caches, and brokers.
- Monitor resource utilization and alert on threshold breaches.
- Limit concurrency to stop multiple jobs from spinning up heavy services simultaneously on one runner.
- Use bounded retries and avoid infinite loops when services are unavailable.

Never allow test services to reach or disrupt production systems due to shared networks or credentials. Separate accounts, networks, and quotas by environment.

## 11. Example Job Model with an Auxiliary Database

The diagram below illustrates an integration test job with an ephemeral database. The database serves only that job, receives dedicated test credentials, and cannot reach production. Artifacts or reports leave only after sensitive data is sanitized.

```mermaid
flowchart TD
    A[CI job starts] --> B[Create isolated runner context]
    B --> C[Start pinned database service]
    C --> D[Private job network + mapped internal port]
    D --> E[Create per-job database and test user]
    E --> F[Run integration tests]
    F --> G[Sanitize test output]
    G --> H[Publish test report]
    H --> I[Stop service and delete volume/network]
    I --> J[Runner cleanup and audit]
```

Conceptual configuration example:

```yaml
job:
  runner: ephemeral
  services:
    database:
      image: approved-registry/database@sha256:fixed-digest
      user: non-root
      network: job-private
      ports:
        - internal: 5432
      volumes:
        data: per-job-temporary-volume
      limits:
        memory: bounded
        cpu: bounded
      credentials:
        source: short-lived-test-secret
  steps:
    - create-per-job-schema
    - run-integration-tests
    - sanitize-and-upload-report
  cleanup:
    always:
      - stop-service
      - remove-volume-and-network
      - remove-temporary-credentials
```

This is an illustrative structure, not a schema executable directly on a specific CI platform. In actual deployments, verify how the platform provisions networks, maps ports, mounts volumes, injects secrets, and enforces cleanup. If cleanup does not execute on job cancellation, enforce resource garbage collection at the runner/orchestrator layer.

## 12. Inspecting Data Sharing Scope

For each service, verify these questions:

1. Which jobs can connect to the service and over which ports?
2. Which networks or endpoints can the service reach outbound?
3. Are any volumes, sockets, or host paths shared?
4. What data is written to databases, caches, queues, logs, or volumes?
5. Can other jobs or repositories read that data?
6. Which secrets and identities do the service or job use?
7. Does the image have a clear origin, pinned digest, and scan coverage?
8. Under which user and capabilities does the service run; are resource limits enforced?
9. When are data and credentials deleted or expired?
10. Does cleanup operate on job failure, timeout, cancellation, or runner disconnect?

Test using synthetic data and dummy credentials. Create two distinct jobs with separate identifiers to confirm one cannot access the other's database, volume, or cache. Never use customer data or production credentials to test boundaries.

## 13. Auxiliary Job Service Checklist

- [ ] Inventoried databases, caches, brokers, mock services, proxies, and helper agents.
- [ ] Every service has a clear purpose, owner, image/source, and consuming jobs.
- [ ] Images are digest-pinned where suitable, scanned, and run with least privilege.
- [ ] Networks and ports open solely to required jobs; no arbitrary host networking.
- [ ] Outbound networking is constrained; services do not reach production or metadata endpoints unnecessarily.
- [ ] Volumes mount only required directories; no shared host sockets or broad filesystems.
- [ ] Databases/caches/brokers have per-job namespaces or isolated data.
- [ ] Test data is synthetic/anonymized; no unapproved production copies.
- [ ] Credentials are unique, narrowly scoped, short-lived, and issued only to needed steps.
- [ ] Jobs handling untrusted code never share services or runners holding release secrets.
- [ ] CPU, memory, disk, processes, logs, and runtime are bounded.
- [ ] Health checks and timeouts are configured; retries are bounded.
- [ ] Cleanup stops services, removes volumes/networks, and revokes credentials even on job failure.
- [ ] Caches, artifacts, logs, and reports contain no unexpected secrets or sensitive data.
- [ ] Negative cross-job/cross-repository access tests and audit evidence exist.

## 14. Records to Retain for Auditing

For each auxiliary service, retain records covering:

1. **Service inventory:** name, function, owner, image/digest or installation source, consuming jobs, and repositories.
2. **Network map:** networks, ports, permitted sources/destinations, outbound policies, and authentication mechanisms.
3. **Data map:** volumes, databases/schemas, cache namespaces, queues/topics, logs, retention, and cleanup.
4. **Identities and permissions:** user/service accounts, secret references, scopes, lifetimes, and revocation procedures.
5. **Isolation settings:** runner pools, network/volume policies, capabilities, resource limits, and lifecycles.
6. **Verification evidence:** image scan results, health checks, negative access tests, cleanup tests, and audit logs.
7. **Exceptions:** justification for shared services, blast radius, approver, compensating controls, and review date.

Revalidate when changing images, adding ports, mounting volumes, changing runners, sharing caches, or transitioning from ephemeral to shared services. Auxiliary services remain secure only when network, filesystem, data, identity, and lifecycle sharing boundaries are explicitly defined, bounded, and verified.
