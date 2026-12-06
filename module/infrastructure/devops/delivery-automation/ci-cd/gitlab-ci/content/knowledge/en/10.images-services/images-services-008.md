# Resource Limits and Inspecting Service Logs When Integration Fails

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides hands-on design of GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

In GitLab CI/CD, a job container may rely on companion service containers such as PostgreSQL, Redis, Elasticsearch, or a mock API service. These containers participate in integration testing or builds. If a service lacks CPU/RAM, starts slowly, is terminated, or is not ready when the script begins, the job can fail even when the application code has no bugs.

After this lesson, learners will be able to identify the resources consumed by jobs and services, configure limits for Docker or Kubernetes executors, distinguish startup failures from application bugs, enable service logs for investigation, and troubleshoot integration failures using a repeatable workflow.

## 1. Job containers and service containers

In GitLab CI/CD configuration, `image` defines the primary environment running the job's script. `services` declares auxiliary containers started alongside the job to provide services over the network.

Example test job needing PostgreSQL and Redis:

```yaml
integration-test:
  image: node:22-bookworm
  services:
    - name: postgres:16
      alias: db
    - name: redis:7
      alias: cache
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: runner
    POSTGRES_PASSWORD: "ci-only-password"
  script:
    - npm ci
    - npm run test:integration
```

The job runs inside the Node image. PostgreSQL and Redis run in separate service containers. Scripts can reach PostgreSQL via hostname `db` and Redis via hostname `cache` on the network established by the Runner for the job. The example uses an illustrative password meant solely for a single-use CI environment; do not use hardcoded passwords like this in real environments.

Service containers are not child processes inside the job container. They have their own lifecycles, filesystems, and resource limits. Therefore, when investigating failures, inspect both the job logs and the logs of each service.

```mermaid
flowchart TD
    A[GitLab Runner receives job] --> B[Initialize job container]
    A --> C[Initialize PostgreSQL service]
    A --> D[Initialize Redis service]
    B --> E[Job and services network]
    C --> E
    D --> E
    E --> F[Job checks readiness and runs integration tests]
    F --> G[Collect logs and results]
```

## 2. Resources to monitor

Service containers consume resources independently of the job container. Key limits to watch include:

| Resource | Symptoms when constrained | Investigation direction |
| --- | --- | --- |
| CPU | Service starts slowly, responds slowly to queries, times out, or suffers CPU throttling | Check CPU usage, CPU limits, and processing time |
| RAM | Service is OOM-killed, restarts, or drops connections abruptly | Check memory usage, memory limits, and OOM logs |
| Disk/ephemeral storage | Database cannot write data, logs, or temp files; container/pod may be evicted | Check volume capacity, writable layer, and ephemeral storage |
| Network | Flaky connections, timeouts, or DNS/aliases failing to resolve | Check aliases, ports, network policies, firewalls, and service status |
| Processes/file descriptors | Cannot open new connections/processes; system resource errors | Check process limits, file descriptor limits, and service logs |

Do not simply increase memory whenever a job times out. Timeouts can stem from an unready service, wrong hostname/port, slow migrations, exhausted connection pools, or blocked networking. Identify which resource or step is the bottleneck before changing limits.

### Jobs and services have separate limits

The job container typically runs build/test tools and scripts; service containers run databases, caches, or supporting systems. A job might have plenty of RAM while its service has a limit that is too low, or vice versa. Setting limits on the job container does not automatically mean service containers receive the same limits.

In many setups, service limits are managed at the Runner/executor level rather than declared directly under `services:` in `.gitlab-ci.yml`. This lets administrators control resources on shared infrastructure and prevents pipelines from allocating unbounded resources.

## 3. Resource limits with the Docker executor

With the Docker executor, GitLab Runner creates separate containers for the job and each service. Administrators can set default limits in the Runner's `config.toml`. Common options under `[runners.docker]` include:

| Option | Applies to | Meaning |
| --- | --- | --- |
| `memory` | Job container | Memory limit for the container running the job |
| `cpus` | Job container | CPU limit the job container can use |
| `service_memory` | Service container | Memory limit for each service container |
| `service_cpus` | Service container | CPU limit for a service container |
| `memory_swap` / `service_memory_swap` | Job/service | Controls memory-plus-swap limit per Docker configuration |
| `memory_reservation` / `service_memory_reservation` | Job/service | Memory reservation level per Docker mechanics |

Illustrative Docker executor configuration in `config.toml`:

```toml
[[runners]]
  name = "docker-ci-runner"
  executor = "docker"
  [runners.docker]
    image = "alpine:3.21"
    memory = "2g"
    cpus = "2"
    service_memory = "1g"
    service_cpus = "1"
```

In this example, the job container has its own configured limits and each service container has service limits applied. Actual values should be based on concurrent job counts, image consumption, and host capacity. Exact syntax and available options depend on the GitLab Runner and Docker versions; administrators should verify against the deployed Runner configuration.

Do not set limits so low that databases lack enough RAM to start, nor allocate excessively high limits to every service. If a runner executes multiple jobs concurrently, the combined demand across all running jobs and services can exceed host capacity even when each individual container has limits.

## 4. Resource limits with the Kubernetes executor

The Kubernetes executor creates a pod for the job. The pod can contain the build container, helper container, and service containers. Kubernetes manages resources using `requests` and `limits`:

- `requests` is the amount of CPU/RAM declared for the scheduler to place the pod on a node and to guarantee baseline resources.
- `limits` is the maximum threshold a container is allowed to use. Exceeding CPU limits typically causes throttling; exceeding memory limits can trigger an OOM kill.

GitLab Runner's Kubernetes executor provides separate settings for build container and service container resources, such as `cpu_request`, `memory_request`, `cpu_limit`, `memory_limit`, and corresponding `service_*` options. These values are configured in the Runner settings managed by administrators.

Illustrative example:

```toml
[[runners]]
  executor = "kubernetes"
  [runners.kubernetes]
    cpu_request = "500m"
    memory_request = "512Mi"
    cpu_limit = "2"
    memory_limit = "2Gi"
    service_cpu_request = "250m"
    service_memory_request = "256Mi"
    service_cpu_limit = "1"
    service_memory_limit = "1Gi"
```

The values above illustrate separating build and service resources. Real configurations also depend on Runner version, namespace quotas, admission policies, node types, and cluster-wide limits. If a service is OOM-killed, inspect `limits.memory`, pod events, and container logs instead of merely raising the build container's limits.

With Kubernetes, also consider `ephemeral-storage` limits if a service writes substantial data to a temporary filesystem. Test database data should reside in an appropriate volume if it needs to persist across steps within the same job; typically, CI service containers should use ephemeral data and not rely on state surviving between jobs.

## 5. Service readiness and health checks

A container in the `running` state does not guarantee the application inside is ready to accept connections. A database might still be initializing its data directory, running recovery, applying settings, or creating schemas. Redis might be loading data; a mock API service might not have opened its port yet.

GitLab Runner has a mechanism to wait for services to start depending on the executor. With the Docker executor, the Runner typically checks ports exposed by the image; if no suitable port is detected, the job log may show a service health check warning. This mechanism only tests connectivity at the port level—it does not prove SQL queries or business APIs are working properly.

Therefore, the job should include its own readiness step tailored to the service. For example, the job image can install the PostgreSQL client to use `pg_isready`:

```yaml
integration-test:
  image: node:22-bookworm
  services:
    - name: postgres:16
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: runner
    POSTGRES_PASSWORD: "ci-only-password"
  script:
    - apt-get update && apt-get install -y --no-install-recommends postgresql-client
    - until pg_isready -h db -p 5432 -U runner; do echo "Waiting for PostgreSQL"; sleep 2; done
    - npm ci
    - npm run test:integration
```

`pg_isready` checks whether PostgreSQL is accepting connections. In real pipelines, cap the wait time so the job cannot loop forever:

```bash
for attempt in $(seq 1 30); do
  if pg_isready -h db -p 5432 -U runner; then
    exit 0
  fi
  sleep 2
done
echo "PostgreSQL did not become ready in time"
exit 1
```

This sets a maximum wait time of roughly one minute. Choose a threshold matching the service's normal startup time. If the service does not become ready, the job should fail with a clear message so the logs help pinpoint the cause.

## 6. Inspecting service logs when integration fails

When integration tests fail, the job log often only shows that the application could not connect or a query timed out. Service logs can reveal the deeper cause: misconfiguration, missing permissions, out-of-memory conditions, data initialization errors, port conflicts, or refused connections.

### Reading service logs in the job trace

When a service fails to start or a health check fails, GitLab Runner may write diagnostic details and service logs into the job trace. Look for sections referencing the service name, health check, ports, startup errors, and the timestamp when the job began its script.

You can enable the `CI_DEBUG_SERVICES` variable to instruct the Runner to stream service logs into the job trace:

```yaml
integration-test:
  variables:
    CI_DEBUG_SERVICES: "true"
  services:
    - name: postgres:16
      alias: db
  script:
    - ./scripts/wait-for-db.sh
    - npm run test:integration
```

Enable this mode only during controlled investigations and turn it off once finished. Service logs can contain sensitive data, tokens, connection strings, or environment variable contents. Because service logs can interleave with job logs, variable masking is not guaranteed to prevent every form of leakage if data is split or transformed. Never enable service debugging on untrusted pipelines or production services holding real data.

### Reading logs on the Docker host

If an administrator has access to the host running the Docker executor, they can inspect containers and logs directly on the host:

```bash
docker ps -a
docker logs <service-container-id>
docker inspect <service-container-id>
```

`docker ps -a` lists containers, including stopped ones. `docker logs` displays stdout/stderr from the service. `docker inspect` provides status, exit code, network configuration, and mount/resource info. The container name or ID must come from the actual runner environment; do not assume a container always persists after a job finishes, as the Runner may have already cleaned it up.

Do not mount or grant the Docker socket to jobs just to run `docker logs`. Access to the host Docker daemon gives the job very broad privileges. If host logs are needed, the Runner administrator should collect them from the host and share sanitized portions with secrets removed.

### Reading logs on Kubernetes

With the Kubernetes executor, administrators can locate the job's pod in the namespace used by the Runner, then read logs from each container:

```bash
kubectl get pods -n <runner-namespace>
kubectl describe pod <job-pod> -n <runner-namespace>
kubectl logs <job-pod> -n <runner-namespace> -c <service-container>
kubectl logs <job-pod> -n <runner-namespace> -c <service-container> --previous
```

`describe pod` shows container states, scheduling events, image pulls, probes, evictions, and OOMs. `logs --previous` fetches logs from the previous container run if the container restarted and the runtime still retains them. The service container name depends on how the Runner creates pods and the job configuration.

Permission to read pods and logs depends on RBAC. Do not grant cluster-admin permissions to jobs just to debug services; let administrators or an observability account with least-privilege access perform these checks.

## 7. Interpreting common signs in logs

| Sign | Possible cause | Remediation direction |
| --- | --- | --- |
| `connection refused` | Service has not opened port, failed to start, or wrong port/alias | Inspect startup logs, readiness, port, and hostname |
| `could not translate host name` | Wrong service alias/DNS or containers not on the same network | Check `services:alias`, executor networking, and hostnames in app config |
| `timeout` on connection | Service overloaded, slow startup, blocked network, or too-short timeout | Check CPU/RAM, readiness, network, and wait duration |
| `OOMKilled` or exit code `137` | Container exceeded memory limit or node ran out of memory | Check memory limits, memory usage, pod events, and logs before termination |
| `no space left on device` | Out of disk, writable layer, or ephemeral storage | Check host/node disk capacity, volumes, logs, and temp data |
| `too many connections` | Database ran out of connection slots or app opened too many connections | Check connection pool, worker count, and service connection limits |
| `permission denied` | Service user cannot write to data directory or volume | Check UID/GID, owner, mode, security context, and mounts |
| Health check timeout | Port not ready or image does not expose a port for Runner to probe | Check ports, service logs, and explicit readiness checks in `script` |

When reading logs, note the timestamps. If the service crashed before `script` even started, application errors in the job are merely downstream symptoms. If the service remained running yet queries failed, inspect database config, schema, credentials, and test data.

## 8. Troubleshooting workflow for integration failures

An ordered workflow prevents random changes to resources or configuration:

1. **Identify involved services.** Read the `services` config, aliases, images, ports, and environment variables used by the job.
2. **Pinpoint when the failure occurred.** Did the service fail to pull the image, fail to start, hit a health check timeout, or fail after tests started?
3. **Check readiness and connectivity.** Verify hostname/alias, port, and the internal state of the service application.
4. **Read service logs.** Look for config errors, permission issues, data initialization failures, crashes, OOMs, or out-of-disk errors.
5. **Check resource usage against limits.** Inspect CPU/RAM/disk limits of the service container and host/node capacity.
6. **Review Runner/executor configuration.** Confirm Docker vs. Kubernetes executor, service limits, and network/volume policies.
7. **Retry with one small change.** Adjust a single factor backed by evidence, re-run the job, and compare before/after logs.
8. **Disable debugging and revoke exposed sensitive data.** Remove `CI_DEBUG_SERVICES`, avoid saving logs with secrets as artifacts, and restrict log access.

```mermaid
flowchart TD
    A[Integration test failed] --> B{Did the service start?}
    B -- No --> C[Check image pull, config, and service logs]
    B -- Yes --> D{Is the service ready and reachable?}
    D -- No --> E[Check alias, port, health check, and network]
    D -- Yes --> F{Are there signs of resource exhaustion?}
    F -- Yes --> G[Check CPU, RAM, disk, and OOM/eviction]
    F -- No --> H[Check schema, credentials, data, and application]
    C --> I[Make controlled change and re-run]
    E --> I
    G --> I
    H --> I
```

## 9. Sizing resources appropriately

There is no single CPU/RAM number that fits every service. Measure usage during normal runs and under peak load, then set limits with headroom.

- For PostgreSQL, RAM needs depend on shared buffers settings, connection counts, test data size, and migration/indexing operations.
- For Redis, memory depends on dataset size, eviction policy, and persistence settings.
- For Elasticsearch or JVM services, account for heap plus native memory and container overhead; the container limit should never equal only the heap size.
- For mock API services, resource needs may be lower, though enough CPU is needed to handle concurrent tests.

When multiple jobs run in parallel, total demand across all jobs and services must fit within host capacity or Kubernetes quotas. A runner may have enough resources for one job yet overload when multiple pipelines run concurrently. Tune concurrency alongside container limits rather than only raising individual service limits.

## 10. Key takeaways when debugging services

- `image` runs the job's script; `services` provides auxiliary containers with independent lifecycles and resources.
- Jobs and services require separate CPU/RAM controls under Docker or Kubernetes executors.
- A running container does not mean the application inside is ready; check application-level readiness before running tests.
- Read both the job trace and service logs to distinguish connection errors, startup errors, application bugs, and resource exhaustion.
- `CI_DEBUG_SERVICES` is useful for investigation but can expose sensitive data in logs; enable it only temporarily on trusted pipelines.
- Do not grant the Docker socket or broad cluster permissions to jobs just to inspect logs; administrators can observe infrastructure from outside.
- Tune limits based on metrics and test one controlled change at a time.

By combining proper resource limits, readiness checks, and disciplined service log inspection, development teams can separate application bugs from integration infrastructure issues, shorten troubleshooting time, and keep concurrent pipelines stable.
