# GitLab Runner Configuration and Controlled Change Management

This lesson belongs to the **Runner Operations** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module provides hands-on guidance for designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate the software delivery process securely.

GitLab Runner is the component that executes jobs defined in `.gitlab-ci.yml`. As the number of projects, job types, and resource demands grows, runner operations must be managed like dedicated CI infrastructure: choosing the right runner scope, executor, tags, concurrency, access permissions, connection certificates, caching, monitoring, and upgrade processes. A small change such as enabling Docker privileged mode, increasing concurrency, or changing the default image can affect the security and stability of many pipelines.

This lesson guides you through designing runner pools, registering runners with authentication tokens, configuring `config.toml`, selecting executors, restricting which jobs are allowed to run, verifying status, and rolling out changes step by step in a controllable and reversible manner.

## 1. Where Does GitLab Runner Fit in CI/CD?

GitLab manages repositories, pipeline graphs, job states, and artifact metadata. GitLab Runner picks up matching jobs, prepares the execution environment, runs scripts, collects logs/artifacts, and reports results back to GitLab.

```mermaid
flowchart LR
    A[Developer pushes or creates MR] --> B[GitLab creates pipeline]
    B --> C[Job waits for matching runner]
    C --> D[Runner picks up job]
    D --> E[Executor creates environment]
    E --> F[Checkout and run script]
    F --> G[Upload artifacts and logs]
    G --> H[GitLab updates job state]
```

A runner does not decide on its own which jobs are allowed to release. Pipeline rules, ref protection, project permissions, protected environments, and secrets policies must still be configured in GitLab. The runner provides execution capacity and environment boundaries; misconfiguring a runner can weaken the remaining layers of protection.

### Components to Manage

| Component | Responsibility | Operational Question |
| --- | --- | --- |
| GitLab instance/project | Stores pipelines, jobs, runner assignments, and permissions | Which projects/groups is the runner allowed to serve? |
| Runner manager/service | Polls jobs, manages executors and processes | Is the runner healthy, up to date, and reliably connected? |
| Executor | Creates the job execution environment | Which isolation level suits Shell, Docker, or Kubernetes? |
| Runner configuration | Token, URL, locally relevant tags, concurrency, executor settings | Is the configuration backed up, reviewed, and deployed in a controlled manner? |
| Runner host/cluster | CPU, RAM, disk, network, and container/VM runtime | Are resources sufficient and properly isolated? |
| Cache/artifact backend | Stores dependency caches and job outputs | Are trusted data separation and retention policies properly configured? |

## 2. Choosing Runner Scope: Instance, Group, and Project

GitLab supports runners at different scopes. Choosing the smallest scope that meets your needs reduces the number of projects that can submit jobs to the runner.

| Scope | Who Can Use It? | Suitable Use Case |
| --- | --- | --- |
| Instance runner | Multiple projects on the GitLab instance, per administrative configuration | Shared CI infrastructure for multiple teams requiring centralized operational policy |
| Group runner | Permitted projects within a group or subgroup | A business unit with its own runner pool and resource requirements |
| Project runner | The project attached to the runner | Specialized jobs, dedicated credentials/networks, or workloads requiring isolation |

For example:

- A general-purpose Linux runner can be a group runner for multiple repositories sharing the same build standard.
- A runner with access to internal systems should be restricted to the group/project that needs that access.
- A production release runner should be separated from runners handling merge requests from forks.
- A runner requiring GPUs or ARM architecture should have a dedicated pool with tags representing its capabilities.

Do not register a privileged runner at the instance level if only one project needs it. When a runner serves multiple projects, any project permitted to send jobs to the runner may affect the host and shared data depending on the actual executor and configuration.

### Runner Locked to Project and Usage Permissions

When creating a project runner, configure the appropriate scope and lock state so the runner is not assigned unintentionally. For group/instance runners, administrators must control which projects are allowed to use them. Review runner assignments periodically, especially after moving projects between groups or changing member permissions.

## 3. Choosing an Executor by Isolation Level and Workload Type

The executor determines where a job runs and how the environment is created. There is no single best executor for all workloads.

| Executor | How It Runs | Advantages | Limitations and Considerations |
| --- | --- | --- | --- |
| Shell | Runs commands directly on the runner host | Simple, minimal overhead, suitable for fixed internal tools | Weak isolation; jobs can access the runner user's files/processes and host according to granted permissions |
| Docker | Creates a container for the job | Consistent environment, easy to pin images and clean up containers after jobs | Containers are not an absolute security boundary; privileged mode and Docker socket mounting significantly expand privileges |
| Kubernetes | Creates a pod for the job in a cluster | Easy to scale, leverages Kubernetes quotas/namespaces and scheduling | Requires managing RBAC, network policies, pod security, storage, and cluster capacity |
| Instance / Docker Autoscaler | Provisions machines or instances on demand | Can create ephemeral environments and scale dynamically with load | Requires managing cloud IAM, images/templates, lifecycle, cost, and cleaning up failed machines |
| SSH | Runs jobs on a remote host | Works with existing infrastructure | Hard to isolate and manage state; requires strict control over credentials and hosts |
| Custom | Integrates an executor using custom logic | Flexible for specialized platforms | The organization is responsible for implementing, maintaining, and securing the executor |

### Choosing an Executor Based on Code Trust

- The Shell executor should only run trusted workloads with restricted host permissions and must not be shared with code from forks.
- The Docker executor suits general-purpose jobs, but privileged mode should be disabled unless explicitly required.
- The Kubernetes executor fits multi-team environments if namespaces, service accounts, RBAC, and network policies are properly designed.
- Ephemeral/autoscaled runners suit untrusted workloads or jobs needing per-job isolation, though base images and cloud permissions must still be controlled.
- Release/deploy runners with production access should use dedicated pools, dedicated tags, and strict project/ref policies.

## 4. Creating a Runner and Registering with an Authentication Token

The standard workflow is to create a runner in the GitLab UI or via API, selecting its scope, tags, and options such as run untagged/protected. GitLab provides a runner authentication token so the runner manager can register and authenticate.

On a host with GitLab Runner installed, register the runner using the issued token:

```bash
sudo gitlab-runner register \
  --url "https://gitlab.example.com" \
  --token "$RUNNER_AUTH_TOKEN" \
  --executor "docker" \
  --docker-image "alpine:3.20" \
  --description "linux-docker-build"
```

In this example, `RUNNER_AUTH_TOKEN` is obtained from GitLab's runner creation workflow and passed safely into the shell. Do not hardcode tokens directly into scripts, shared command histories, tickets, or repositories. Flag names and interactive prompts may vary by GitLab Runner version; run `gitlab-runner register --help` on the installed version to confirm.

### Authentication Token vs. Registration Token

GitLab uses the new runner creation workflow and runner authentication tokens. Older guides may use registration tokens at the instance/group/project level. For new deployments, prefer the runner creation workflow and authentication tokens supported by the GitLab version in operation; do not design new systems around legacy registration tokens if the instance has moved to the new workflow.

An authentication token is the credential of a runner manager. Anyone holding the token can register or connect the corresponding runner within its granted scope. Protect the token like a secret: restrict access, do not print it in logs, do not commit it, and rotate/revoke it if exposure is suspected.

### Post-Registration Verification

```bash
sudo gitlab-runner list
sudo gitlab-runner verify
sudo gitlab-runner status
```

- `list` displays the runners configured on the host.
- `verify` checks whether registered runners can connect to GitLab.
- `status` reports the status of the runner service on the host.

After verifying, run a smoke test pipeline with a job carrying matching tags to confirm the runner actually picks up the job, creates the executor environment, and uploads logs/artifacts.

## 5. Configuring `config.toml`

GitLab Runner stores its local configuration in `config.toml`. On Linux installed via package, the file is typically located at `/etc/gitlab-runner/config.toml`; the path may differ if the runner is installed in user mode or passed the `--config` flag.

Example Docker runner configuration:

```toml
concurrent = 4
check_interval = 3
log_level = "info"

[[runners]]
  name = "linux-docker-build"
  url = "https://gitlab.example.com"
  token = "REDACTED_RUNNER_AUTH_TOKEN"
  executor = "docker"
  limit = 4
  request_concurrency = 2

  [runners.docker]
    image = "alpine:3.20"
    privileged = false
    disable_cache = false
    volumes = ["/cache"]
    shm_size = 0
```

`REDACTED_RUNNER_AUTH_TOKEN` is only a placeholder to illustrate structure; the actual file contains the runner credential and must have its access permissions protected.

### Key Parameters

| Parameter | Scope | Meaning |
| --- | --- | --- |
| `concurrent` | Entire runner process | Maximum total number of jobs the runner process can handle concurrently across all configured runners |
| `check_interval` | Entire runner process | Wait interval between job checks when not using the corresponding long polling mechanism |
| `log_level` | Entire runner process | Operational log verbosity level |
| `limit` | Single runner entry | Limits the number of concurrent jobs for that specific runner entry |
| `request_concurrency` | Single runner entry | Number of concurrent requests used to fetch jobs from GitLab; affects long polling utilization |
| `executor` | Single runner entry | Type of job execution environment |
| `image` | Docker executor | Default image when a job does not specify another image |
| `privileged` | Docker executor | Whether to grant privileged mode to the container |
| `volumes` | Docker executor | Mounts volumes into job/service containers |

`concurrent` is a process-wide limit, not a per-runner job limit. `limit` restricts a single runner entry individually. If `concurrent` is 8 while a runner entry has `limit = 2`, that entry will not accept more than two jobs at once; other entries remain subject to the total `concurrent` limit.

### Do Not Put Real Tokens in Examples or Repositories

`config.toml` contains the runner authentication token. Do not commit the real file to Git, attach it to artifacts, or send it via chat/tickets. Backups must reside in a secret store with proper ACLs; if configuration needs to be stored in a configuration management system, separate the token from non-sensitive configuration or use the platform's secret injection mechanism.

## 6. Tags, Untagged Jobs, and Protected Runners

Runner tags determine which job types a runner can pick up. A job that declares `tags` requires a runner that has all of the listed tags.

Job example:

```yaml
build-linux:
  stage: build
  tags:
    - linux
    - docker
  image: alpine:3.20
  script:
    - ./scripts/build.sh

deploy-production:
  stage: deploy
  tags:
    - release
    - protected
  script:
    - ./scripts/deploy-production.sh
```

The runner for the build job must have both `linux` and `docker`. The deploy runner must have both `release` and `protected`. Tags are a matching condition, not a strong authorization control if anyone with permission to modify the pipeline can request those tags.

### Run Untagged Jobs

A runner has an option to allow or disallow jobs that do not declare tags. If `run untagged` is enabled on a runner, it can pick up untagged jobs when other conditions match. For dedicated or privileged runners, it is usually best to disable accepting untagged jobs so general jobs are not routed to them by mistake.

### Protected Runners

A protected runner is configured to accept jobs only from protected branches/tags according to GitLab policy. This serves as an additional layer when a runner has access to sensitive resources. Combine:

- Protected runners serving only workloads that require trust.
- Protected branches/tags controlling which refs can be updated or created.
- Job rules restricting pipeline sources and ref types.
- Protected environments restricting who can deploy.
- Secrets granted only to jobs that need them.

Do not use a tag named `protected` as proof that a ref is protected. Runner tags are only routing labels; protected status must be enforced using GitLab configuration and, where necessary, `CI_COMMIT_REF_PROTECTED`.

## 7. Securing the Docker Executor

The Docker executor creates containers to run jobs. Certain settings significantly increase a job's privileges:

- `privileged = true` grants the container elevated privileges, often needed for certain Docker-in-Docker workflows.
- Mounting `/var/run/docker.sock` allows the container to control the host's Docker daemon.
- Mounting host directories containing credentials, source code, or sockets can expose data across jobs.
- Using the `latest` image tag causes the build environment to change over time.

Minimal example configuration for jobs that do not require privileged mode:

```toml
[[runners]]
  name = "docker-unprivileged"
  url = "https://gitlab.example.com"
  token = "REDACTED_RUNNER_AUTH_TOKEN"
  executor = "docker"
  [runners.docker]
    image = "alpine:3.20"
    privileged = false
    volumes = ["/cache"]
    pull_policy = ["if-not-present"]
```

Pin images by version or digest for a reproducible environment. `if-not-present` can reuse images already cached on the host; for stricter control requirements, consider appropriate pull policies and registry trust to avoid running stale or unexpectedly modified images.

### Docker-in-Docker

Some jobs need to build container images using Docker-in-Docker (DinD). DinD typically requires compatible service and runner configuration; some setups require privileged mode. Do not enable privileged mode across the entire runner pool if only a subset of jobs needs it.

Create a dedicated runner for DinD, restrict projects/refs, do not use it for untrusted MRs, and control image/service versions. If your organization supports unprivileged builders, consider using them as an alternative to reduce host privileges.

### Containers Are Not an Absolute Security Boundary

Docker containers share the host kernel. A misconfiguration, kernel vulnerability, privileged mode, or socket mount can allow a job to affect the host or other containers. For untrusted code, ephemeral/VM-isolated runners or dedicated Kubernetes node pools may be more appropriate than shared containers on a long-lived host.

## 8. Kubernetes Executor and Workload-Based Runner Pools

The Kubernetes executor creates pods for jobs inside a cluster. This model supports Kubernetes scheduling and resource limits, but requires dedicated permission and network design.

Elements to control:

- Dedicated namespaces for runners or workload groups.
- Service accounts with only the minimum required RBAC permissions.
- Appropriate pod security context, `runAsNonRoot`, and capabilities.
- CPU and memory resource requests/limits.
- Network policies restricting access to GitLab, registries, artifact stores, and required services.
- Storage classes and workspace/cache lifecycles.
- Avoiding mounting service account tokens if jobs do not need to call the Kubernetes API.
- Separating node pools for trusted and untrusted workloads when security requirements differ.

Runner pools should be designed around workload characteristics rather than strictly by team:

| Pool | Suggested Tags | Executor | Usage Scope |
| --- | --- | --- | --- |
| General Linux build | `linux`, `docker` | Docker unprivileged | Linting, unit tests, standard builds |
| Windows build | `windows`, `build` | Suitable Shell/VM | .NET or Windows tooling builds |
| Container build | `image-build`, `release` | Dedicated builder | Building/pushing images on protected refs |
| Production deploy | `deploy`, `production`, `protected` | Dedicated VM/agent | Deploying to sensitive environments |
| Untrusted MR | `mr`, `ephemeral` | Ephemeral VM/container | Running untrusted code without production secrets |

Do not let the MR pool share credentials, caches, or filesystems with the production pool. If physical infrastructure must be shared, virtualization boundaries and IAM must be strong enough to prevent a job from reading data belonging to another workload.

## 9. Concurrency, Throughput, and Long Polling

Runner capacity directly impacts pipeline wait times. Increasing concurrency does not always make pipelines faster: CPU, RAM, disk I/O, network, and registries can become bottlenecks.

### Distinguishing the Three Limits

- `concurrent`: total number of jobs the runner process handles simultaneously.
- `limit`: maximum number of jobs for a single runner entry.
- `request_concurrency`: number of concurrent requests a runner entry makes to fetch jobs from GitLab.

Example:

```toml
concurrent = 8

[[runners]]
  name = "docker-small"
  url = "https://gitlab.example.com"
  token = "REDACTED_TOKEN_A"
  executor = "docker"
  limit = 4
  request_concurrency = 2

[[runners]]
  name = "docker-large"
  url = "https://gitlab.example.com"
  token = "REDACTED_TOKEN_B"
  executor = "docker"
  limit = 4
  request_concurrency = 2
```

The process can run up to eight jobs in total; each runner entry can run up to four. Request concurrency controls job-fetching capacity, not CPU limits or the number of currently executing jobs.

### Tuning Based on Metrics

Monitor:

- Job pending duration before a runner picks it up.
- Number of concurrent running jobs and runner utilization rate.
- CPU, RAM, disk space, disk I/O, and network.
- Image pull time, source clone time, dependency download time, and artifact upload time.
- Cache hit/miss rates and cache size.
- Job failures caused by timeouts, out-of-memory errors, or executor unavailability.
- Long polling warnings and request queues, if any.

Increase concurrency incrementally while observing host load and pending time. If runners frequently run out of RAM, increasing concurrency will cause more failures. If CPU has headroom while jobs remain pending, you may need to add more runners, adjust request concurrency, or fix tags/scopes rather than blindly raising `concurrent`.

### Optimizing Cache and Disk

Caching reduces dependency download times, but it is not a place to store release artifacts. Use a distributed cache when multiple runner hosts need to share caches; partition caches by project/branch/trust boundary when needed. Clean up caches according to policy to prevent disks from filling up, without deleting caches actively in use by running jobs.

Do not share writable caches between untrusted and protected pipelines if the cache could contain scripts/binaries executed in subsequent runs. For data requiring integrity and traceability, use artifacts or a package registry instead of cache.

## 10. Network, TLS, and Access Permissions

The runner manager needs connectivity to GitLab to receive jobs and report status. Executors may additionally need access to registries, artifact storage, dependency repositories, cloud APIs, or internal services.

Network checklist:

- DNS properly resolves the GitLab URL and registry/artifact endpoints.
- Outbound HTTPS is allowed to required endpoints.
- Proxies are configured consistently for both the runner manager and job containers where needed.
- CA certificates for GitLab/self-managed registries are installed in all components that need to trust them.
- Firewalls do not open broad inbound access solely for the runner to receive jobs unless required by the architecture.
- Untrusted jobs cannot reach metadata endpoints, production networks, or internal control planes beyond their requirements.
- Egress is restricted by workload and environment.

### TLS Certificates

For self-managed GitLab using an internal CA, both the runner manager and executor images may need the corresponding trust chain. Installing a CA on the runner host does not automatically mean every job container trusts that CA; certificates must be configured in the appropriate locations depending on the executor and image. Do not disable TLS verification as a temporary workaround for certificate errors.

### OS Permissions

Run the runner service under a dedicated user rather than root if the executor and architecture permit. Restrict read permissions on config directories, tokens, SSH keys, cloud credentials, and sockets. Do not mount the host's home directory into jobs without a clear reason.

## 11. Protecting Runner Tokens and Credentials

The runner authentication token identifies the runner manager to GitLab. If the token is exposed, others could attempt to use that credential to connect a runner with the granted permissions.

Best practices:

- Store `config.toml` with restricted file permissions, such as readable only by root and the runner user depending on the installation method.
- Do not place tokens in source control, Docker images, logs, issues, or artifacts.
- Restrict host administrative access and read permissions on configuration files.
- Use narrow runner scopes and protected runners for privileged workloads.
- Rotate/revoke tokens when exposure is suspected or when ownership changes according to policy.
- Do not reuse a single token across multiple runner managers if your workflow allows creating independent runners.
- Do not share SSH keys, cloud keys, or deploy credentials between untrusted pools and release pools.
- Prefer OIDC/short-lived credentials for jobs when target systems support them.

If a runner host is compromised, treat any credentials readable on that host as exposed. Stop the runner, revoke/rotate the token and accessible credentials, inspect jobs/logs/audits, then provision a clean host and register a new runner through a controlled process.

## 12. Installing, Starting, and Checking the Service

On Linux using systemd, the service is typically managed with `gitlab-runner`:

```bash
sudo gitlab-runner status
sudo gitlab-runner verify
sudo systemctl status gitlab-runner
sudo journalctl -u gitlab-runner -n 100 --no-pager
```

When configuration has been modified and a restart is required:

```bash
sudo systemctl restart gitlab-runner
sudo systemctl status gitlab-runner
sudo gitlab-runner verify
```

Service names, installation methods, and management commands may differ on Windows, macOS, or user-mode installations. For a Windows service, use Service Control Manager or PowerShell according to your installation method. Before restarting a runner that is processing jobs, check active jobs and plan to pause/drain to avoid disruption.

### Viewing Logs When a Runner Is Not Picking Up Jobs

```bash
sudo journalctl -u gitlab-runner --since "30 minutes ago" --no-pager
```

Look for indicators such as authentication failures, TLS certificate errors, DNS/network failures, long polling issues, executor unavailability, an unreachable Docker daemon, or insufficient disk space. Do not share raw logs if they may contain internal URLs, tokens, or sensitive data; filter and redact sensitive information before sharing.

## 13. Controlled Runner Change Management

Runners are shared infrastructure, so configuration changes should have an owner, rationale, impact scope, verification steps, and a rollback plan. Do not modify multiple parameters simultaneously across the entire runner pool and only observe afterward.

### Change Management Workflow

```mermaid
flowchart TD
    A[Propose change] --> B[Assess impact and risk]
    B --> C[Back up current config]
    C --> D[Test on canary runner]
    D --> E{Smoke test and metrics pass?}
    E -- No --> F[Rollback canary]
    E -- Yes --> G[Roll out pool by pool]
    G --> H[Monitor queue, errors, and resources]
    H --> I{Stable?}
    I -- No --> J[Pause rollout and rollback]
    I -- Yes --> K[Update inventory and change record]
```

### W1: Record Current State

Before making changes, record:

- Runner ID/name, project/group/instance scope, and tags.
- Executor, default image, privileged setting, volume mounts, and network settings.
- `concurrent`, `limit`, and `request_concurrency`.
- Runner version and host/cluster image version.
- Cache backend, disk usage, certificate, and proxy settings.
- Protected/run-untagged/locked settings in GitLab.
- Currently running jobs/pipelines and current queue time.

Do not include runner tokens in the change record. You can store the `config.toml` backup in a secret store with appropriate ACLs; do not attach files containing tokens to regular tickets.

### W2: Assess and Approve the Change

Clearly describe:

- The problem to solve and the reason for the change.
- Affected runners/projects/pools.
- Parameters being changed and before/after values.
- Impact on security, capacity, cost, and running jobs.
- Success test criteria and rollout stop conditions.
- Implementer and approver according to organizational process.
- Rollback method and expected rollback duration.

For example, increasing `concurrent` from 4 to 6 requires CPU/RAM and queue time metrics proving the host has headroom; do not raise it simply because jobs appeared pending briefly.

### W3: Back Up and Prepare Rollback

Before editing:

- Back up the current config and any required service override files.
- Record the runner version and package/container image digest.
- Record certificate, proxy, and autoscaler settings needed for restoration.
- Confirm the backup is readable by responsible personnel without exposing tokens.
- Prepare restore and restart commands.

Example backup on Linux:

```bash
sudo cp -a /etc/gitlab-runner/config.toml \
  "/etc/gitlab-runner/config.toml.backup-$(date +%Y%m%d-%H%M%S)"
```

The backup file still contains the token; keep its access permissions as strict as the original file and do not commit it to a repository.

### W4: Test on a Canary Runner

Create or select a canary runner with dedicated tags, such as `ci-canary`. Test representative jobs:

- A small job to confirm the runner picks up jobs and runs scripts.
- A build job that downloads dependencies and produces artifacts.
- A container/service job if the executor must support services.
- A job with caching to confirm the cache backend works.
- A job timeout/cancel test if the change affects lifecycle handling.
- A job on a protected ref if the change involves runner protection.

Do not use a canary with production permissions just to test general executor changes. Keep the canary isolated with permissions and resources suited to the test objective.

### W5: Roll Out Pool by Pool

After the canary passes:

1. Pause the target runner or pool to stop accepting new jobs.
2. Wait for running jobs to finish or handle them within a maintenance window.
3. Deploy the change to a small runner/pool.
4. Verify connectivity and run a smoke pipeline.
5. Monitor queue time, failure rate, resources, and logs.
6. Continue rolling out to the next pool if criteria remain satisfied.

Pausing a runner generally stops it from accepting new jobs but does not necessarily terminate jobs already running. Confirm active job status before restarting or replacing the host.

### W6: Roll Back on Failure

Roll back if the runner fails to connect, job failures increase, isolation is degraded, queue times worsen, or resources exceed thresholds. Restore the backed-up configuration/version, restart the service if needed, re-verify, and run a smoke pipeline. Document what was rolled back and why so the next attempt has data to work from.

## 14. Controlled GitLab Runner Upgrades

The runner version affects compatibility with the GitLab server, executors, helper images, and new CI features. Do not upgrade the entire pool at once when a canary rollout is possible.

Recommended process:

1. Check the GitLab server version, current runner version, and compatibility notes.
2. Read the release notes for changes affecting executors, configuration, and security.
3. Choose a canary runner that does not handle critical production workloads.
4. Back up the configuration, package version, and host image.
5. Upgrade the canary, restart the service, and run verify/smoke jobs.
6. Monitor helper images, Docker/Kubernetes compatibility, artifact uploads, and caching.
7. Roll out pool by pool, keeping the ability to revert to the previous version per policy.
8. Update the inventory and end-of-support timeline for the old version.

Do not upgrade by swapping binaries without a plan while the runner is actively processing jobs. For autoscaled/ephemeral runners, update the source image/template, spin up new instances, and verify them before retiring the old template.

## 15. Daily Monitoring and Operations

A healthy runner pool requires monitoring connectivity, capacity, and execution quality.

| Metric/Signal | Warning Sign | Action |
| --- | --- | --- |
| Runner online/offline | Runner stays disconnected for an extended period | Check service, token, DNS, TLS, and outbound network |
| Pending duration | Jobs wait a long time even though pipelines are created | Check tags, scope, concurrency, runner capacity, and protected status |
| Job failure rate | Spike in executor errors, timeouts, OOMs | Check version, resources, images, and service dependencies |
| CPU/RAM | Saturation or OOM kills | Lower concurrency, increase host capacity, or separate workloads |
| Disk usage | Workspace/cache/logs grow continuously | Check cleanup, cache retention, and volume capacity |
| Artifact/cache latency | Slow or failing uploads/downloads | Check network, object storage, credentials, and backend |
| Runner version drift | Pool has unintended mixed versions | Standardize rollout and inventory |
| Security events | Token misuse, unusual runner host access | Pause/disable runner, rotate credentials, and investigate audit logs |

### Runner Not Picking Up Jobs: Check in Order

1. Is the runner online in GitLab and is the service running on the host?
2. Is the runner in the correct project/group/instance scope?
3. Do the job tags match all of the runner's tags?
4. Is the job untagged while the runner has `run untagged` disabled?
5. Is the ref protected while the runner only accepts protected jobs, or vice versa?
6. Is the runner paused, locked, or at its limit?
7. Are `concurrent`, `limit`, and `request_concurrency` exhausting the runner's capacity to pick up jobs?
8. Are there authentication, TLS, DNS, proxy, or long polling errors?
9. Can the executor create the environment (for example, are the Docker daemon or Kubernetes API available)?

## 16. Troubleshooting and Safe Maintenance

### Runner Offline

- Check service status and processes.
- Check outbound connectivity to GitLab.
- Verify the token is still valid and the runner has not been deleted or disabled.
- Check clock/time sync, TLS certificates, and proxy settings.
- Read service logs, redacting tokens and sensitive details before sharing.

### Job Pending Despite Runner Online

- Compare job tags against runner tags.
- Check project assignment and runner scope.
- Check `run untagged` and `protected` settings.
- Check whether the runner is paused, as well as `limit`, `concurrent`, and host resources.
- Check whether the job requires an executor, image, or architecture that the pool does not support.

### Executor Fails to Create Job Environment

- Docker: daemon, disk, image pull, registry credentials, privileged/cgroup settings, and volume mounts.
- Kubernetes: API connectivity, RBAC, namespace quota, pod scheduling, image pull, and storage.
- Shell: user permissions, path, host dependencies, and leftover processes.
- Autoscaler: cloud IAM, quotas, image template, instance startup, and cleanup.

### Compromised Token or Runner Host

1. Pause/disable the runner to prevent it from picking up new jobs.
2. Revoke/rotate the runner authentication token per GitLab's procedure.
3. Rotate credentials readable by the host or jobs: deploy tokens, cloud keys, registry secrets, SSH keys.
4. Inspect recent jobs, logs, audit events, and artifacts/caches that may have been accessed.
5. Provision a clean host/instance from a trusted image; do not merely delete a suspicious file.
6. Register a new runner, verify tags/scope/protection, and run a smoke test.
7. Document the incident and update policies to prevent recurrence.

Do not continue using a compromised host for release jobs simply because the runner came back online. The host may still contain persistence mechanisms or unrevoked credentials.

## 17. Example Job Testing Runner Pools via Tags

A pipeline can include a smoke test job that runs on each pool after configuration changes:

```yaml
stages:
  - runner-check

smoke-linux-canary:
  stage: runner-check
  tags:
    - ci-canary
    - linux
  image: alpine:3.20
  script:
    - echo "Runner smoke test"
    - uname -a
    - df -h
    - ./scripts/runner-smoke-test.sh
  artifacts:
    when: always
    paths:
      - runner-smoke.log
    expire_in: 3 days
```

The `runner-smoke-test.sh` script is a project tool; it should verify actually required capabilities such as DNS, registry access, or caching. Do not output secrets into log artifacts. For production runners, only run smoke jobs from protected refs and do not use this job to test permissions beyond policy.

## 18. Controlled Runner Management Checklist

- The runner has a clear owner, scope, and intended purpose.
- The executor matches the trust level of the code and workload.
- Privileged runners are separated from pools handling untrusted MRs.
- Authentication tokens are protected and never committed or logged.
- Tags describe capabilities; protected runners and ref protection are configured separately.
- `run untagged` is enabled or disabled according to the pool's purpose.
- Docker privileged mode, sockets, and host volumes are enabled only with an approved justification.
- Kubernetes RBAC, namespaces, pod security, and network policies follow least privilege.
- `concurrent`, `limit`, and `request_concurrency` are tuned using metrics.
- Caches are separated by trust boundary; artifact/package registries are used for data requiring traceability.
- TLS, proxies, DNS, and egress are controlled.
- Config backups do not expose tokens; rollback commands are prepared in advance.
- Changes are tested on a canary before rollout.
- Runners are appropriately paused/drained prior to maintenance.
- Upgrades proceed pool by pool with post-upgrade smoke tests and metrics checks.
- Monitoring is in place for offline status, pending duration, failure rate, CPU/RAM/disk, and security events.
- Procedures exist for handling leaked tokens, host compromises, and abandoned runners.

Effective GitLab Runner operations combine technical configuration with change discipline. Runner pools with clear scopes and trust levels, least-privilege executors, metric-driven concurrency, and changes validated through canary testing, monitoring, and rollback plans keep pipelines stable while protecting source code, secrets, and release environments.
