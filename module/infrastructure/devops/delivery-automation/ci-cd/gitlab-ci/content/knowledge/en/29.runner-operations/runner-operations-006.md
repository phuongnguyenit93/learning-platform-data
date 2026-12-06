# Running on On-Demand Autoscaling Infrastructure

This lesson belongs to the **Runner Operations** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides learners in designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery securely.

The volume of CI jobs fluctuates over time. During waves of merge requests or release windows, dozens of jobs may enter the queue simultaneously; outside peak hours, most runner machines may sit unused. Keeping a fixed fleet large enough for peak demand increases idle costs, while maintaining a small fleet forces jobs to wait for capacity.

Autoscaling runner infrastructure solves this problem by provisioning additional machines or workers when demand rises and reclaiming them when demand drops. With GitLab Runner, you can use autoscaling-capable executors such as **Docker Autoscaler** and the **Instance executor**, paired with **Fleeting** plugins to manage cloud instance groups. A well-designed architecture balances job wait times, isolation, concurrency limits, provisioning reliability, and cost.

## 1. What Is an Autoscaling Runner?

Runner autoscaling dynamically expands or shrinks job execution capacity based on demand instead of maintaining a fixed machine count at all times. The GitLab Runner Manager accepts jobs from GitLab and orchestrates execution environment provisioning. When more capacity is needed, the autoscaler requests the underlying infrastructure platform to create instances; when machines are no longer needed, the autoscaler terminates them according to policy.

A typical architecture includes:

- **GitLab:** stores pipelines, queues jobs, and dispatches jobs to Runners.
- **Runner Manager:** the GitLab Runner process that polls jobs, calculates capacity, and coordinates workers.
- **Autoscaler/Fleeting plugin:** the adapter connecting Runner to a cloud provider's API to create, inspect, and delete instances.
- **Autoscaling resource:** a dedicated resource group, such as an AWS Auto Scaling group, Google Cloud instance group, or Azure scale set.
- **Worker instance:** a VM created to run jobs; it can execute Docker containers or run directly on the host depending on the executor.
- **Image/template:** an OS image preconfigured with Git, Docker Engine, or required dependencies.

```mermaid
flowchart TD
    A[Pipeline creates job] --> B[GitLab job queue]
    B --> C[Runner Manager]
    C --> D{Capacity available?}
    D -->|Yes| E[Select idle worker]
    D -->|No| F[Autoscaler and Fleeting plugin]
    F --> G[Cloud API / autoscaling group]
    G --> H[Provision worker instance]
    H --> I[Verify worker readiness]
    I --> E
    E --> J[Run job]
    J --> K{More demand?}
    K -->|Yes| E
    K -->|No| L[Keep idle per policy or delete worker]
```

Actual flows vary by executor and cloud provider. The key distinction is that the Runner Manager orchestrates job capacity while the provider supplies compute on demand. Make it explicit which system owns instance count changes so two separate autoscalers never fight over the same machine group.

## 2. Distinguishing Runner Manager and Worker Instances

The Runner Manager is the long-lived orchestrator. Worker instances are compute resources that can be created and deleted continuously.

| Component | Responsibility | Lifecycle |
| --- | --- | --- |
| Runner Manager | Polls jobs, schedules, computes capacity, invokes autoscaler, and tracks worker state | Runs persistently, typically in a dedicated VM or Kubernetes |
| Fleeting plugin | Communicates with cloud provider APIs to manage instance groups/scale sets | Installed alongside the Runner Manager environment |
| Worker instance | Executes one or more jobs according to `capacity_per_instance` | Created on demand and reclaimed per policy |
| Job container | Executes a single job's scripts on a worker when using Docker Autoscaler | Typically lives for the duration of the job |

With Docker Autoscaler, worker VMs require Docker Engine and are controlled by the Runner Manager to run job containers. Worker VMs do not register themselves as separate GitLab Runners; the Runner Manager remains the registered Runner in GitLab.

With the Instance executor, jobs execute directly on the worker instance. The VM image needs Git, the GitLab Runner binary, and required dependencies; the binary on the worker supports steps such as artifact/cache handling and native steps, while the worker does not register itself as an independent Runner.

Do not install or register a Runner Manager on every worker when your architecture uses an autoscaler to manage workers. Having workers self-register creates unexpected Runners and disrupts orchestration.

## 3. Choosing the Right Executor

GitLab Runner provides two primary Fleeting-based autoscaling executors:

| Executor | How Jobs Run | When Suitable | Considerations |
| --- | --- | --- | --- |
| Docker Autoscaler (`docker-autoscaler`) | Creates VMs, then runs jobs inside Docker containers on those VMs | Pipelines needing per-job images and familiar container environments | VM image needs Docker Engine; requires managing Docker daemon and container settings |
| Instance (`instance`) | Runs jobs directly on provisioned VMs | Jobs needing host, OS, or device access, or dedicated VM environments | VM image needs GitLab Runner binary and dependencies; must manage host state cleanup |
| Kubernetes executor | Creates Pods for jobs in a cluster; node autoscaler adds nodes when capacity is short | Organizations already running Kubernetes and wanting Pod/node-level scaling | Requires managing cluster autoscaler, quotas, scheduling, namespaces, and network policies |

Docker Autoscaler and the Instance executor rely on Fleeting plugins to manage cloud instances. The Kubernetes executor follows a different model: the Runner creates Pods, while the cluster autoscaler or Kubernetes node provisioner decides when to add nodes.

The legacy Docker Machine executor (`docker+machine`) relies on deprecated Docker Machine technology. For new deployments, evaluate Docker Autoscaler or the Instance executor. If operating an existing legacy setup, review upgrade and compatibility guides for your GitLab Runner version before migrating.

## 4. Fleeting Plugins and Autoscaling Resources

Fleeting is an abstraction layer enabling GitLab Runner to interact with instance-provisioning platforms. Provider plugins support platforms such as AWS, Google Cloud, or Azure. The Runner invokes the plugin to request creation, check status, connect, and delete instances.

Before configuring, prepare:

1. A Runner Manager with a GitLab Runner version supporting the target executor.
2. The provider's Fleeting plugin installed on the Runner Manager host.
3. A dedicated autoscaling resource for the Runner config, such as an Auto Scaling group, instance group, or scale set.
4. A VM image/template preinstalled with required components.
5. An IAM role, service account, or credential with least-privilege permissions to list, create, and delete instances.
6. Network reachability from the Runner Manager to workers over SSH or a supported connector protocol.
7. Sufficient quotas for projected instances, vCPUs, IPs, disks, and networking.

Each autoscaler configuration should own a dedicated autoscaling resource. Never share a single instance group across multiple Runner Managers or multiple `[[runners]]` entries, as separate controllers can make conflicting scaling decisions and desynchronize state.

On platforms where the Runner manages scaling, set the provider's autoscaling mode to manual/do-not-autoscale and avoid adding external policies that alter desired capacity. Only a single controller should manage machine counts.

## 5. Parameters Governing Capacity

In `[runners.autoscaler]`, key parameters include:

| Parameter | Meaning | Impact |
| --- | --- | --- |
| `capacity_per_instance` | Number of jobs that can run concurrently on a single instance | Raising this packs more jobs onto one VM, increasing resource contention and reducing per-job isolation |
| `max_use_count` | Number of times an instance is used before being scheduled for removal | `1` suits single-use ephemeral workers; `0` means unlimited reuse |
| `max_instances` | Maximum permitted instances, including pending, running, and deleting states | Caps fleet scale and compute costs |
| `plugin` | Name of the Fleeting plugin to use | Selects the provider adapter, such as `aws` or `googlecloud` |

Beyond those parameters, Runner configuration also includes:

- `concurrent`: limits total concurrent jobs across the entire Runner Manager process for all registered runners.
- `limit` inside each `[[runners]]` block: limits concurrent jobs handled by that specific Runner entry.
- `scale_throttle.limit` and `scale_throttle.burst`: caps instance creation rate and burst allowance during sudden demand spikes.
- `instance_acquire_timeout`: maximum time to wait while acquiring an instance.

The theoretical maximum number of jobs is bounded by these capacity layers. It can be estimated as:

\[
J_{max} = \min(C_{global}, L_{runner}, M_{max} \times K)
\]

Where:

- `C_global` is the Runner Manager's `concurrent` value.
- `L_runner` is the Runner entry's `limit` if restricted.
- `M_max` is `max_instances`.
- `K` is `capacity_per_instance`.

If the Runner entry's `limit` is unset or `0` (unlimited), treat `L_runner` as infinite in the calculation so capacity is constrained by the remaining limits.

This represents a theoretical ceiling prior to factoring in cloud quotas, policies, ready worker counts, and physical resources. If `concurrent` is lower than `max_instances × capacity_per_instance`, part of your cloud capacity will remain unused.

## 6. Choosing Jobs per Instance

`capacity_per_instance` is a critical trade-off between isolation and cost efficiency.

**One job per instance (`capacity_per_instance = 1`)**:

- Each job gets its own worker, minimizing cross-job interference across CPU, RAM, and filesystem.
- Ideal for untrusted jobs, release builds, or workloads needing strong isolation.
- Pair with `max_use_count = 1` so workers are destroyed after a single run, eliminating leftover state.
- Uses more VMs and can increase startup latency if no idle capacity is kept warm.

**Multiple jobs per instance (`capacity_per_instance > 1`)**:

- Reduces the number of VMs provisioned and can increase CPU/RAM utilization per machine.
- Fits workloads sharing the same trust level and having predictable resource limits.
- One job can affect another's performance via CPU, memory, disk, or network contention.
- Requires tighter control over cgroups, concurrency, workspaces, and cleanup.

Do not co-locate jobs from different projects or trust levels on the same VM solely to save money. For source code from untrusted forks or merge requests, prefer ephemeral workers with one job per instance.

## 7. Keeping Warm Capacity with `idle_count` and `idle_time`

Provisioning VMs strictly on demand saves money when no jobs run, yet VM boot times delay job execution. The autoscaler can keep idle capacity warm so new jobs start faster.

Inside `[[runners.autoscaler.policy]]`:

- `idle_count` specifies the target idle capacity kept available for jobs. In modern autoscaler configuration, this counts job capacity slots rather than VMs as in legacy autoscaling.
- `idle_time` sets how long an instance stays idle before being reclaimed when not needed to satisfy `idle_count`.
- `periods` defines when the policy is active using cron expressions.
- `timezone` sets the timezone used to evaluate `periods`.
- `scale_factor` dynamically scales idle capacity proportionally to active usage; `scale_factor_limit` caps that increase.
- `preemptive_mode` determines whether the Runner Manager asks GitLab for jobs only after an instance is ready, or accepts jobs first and then provisions workers.

For instance, with `capacity_per_instance = 1`, `idle_count = 2` typically keeps two workers ready. With `capacity_per_instance = 4`, idle capacity is measured in job slots; do not read `idle_count = 2` as two VMs.

**Warm capacity** shortens queue times but incurs cost while machines sit idle. **Scale from zero** eliminates idle cost but forces the first job to wait for VM boot. Choose the balance matching your job startup SLA and budget.

## 8. Scheduling Capacity by Operating Hours

CI demand often follows business-hour patterns. You can define multiple policies: keep warm capacity during the workday and scale down to zero off-hours.

Example:

```toml
[[runners.autoscaler.policy]]
  idle_count = 0
  idle_time = "0s"
  periods = ["* * * * *"]
  timezone = "Asia/Ho_Chi_Minh"

[[runners.autoscaler.policy]]
  idle_count = 2
  idle_time = "15m"
  periods = ["* 8-17 * * 1-5"]
  timezone = "Asia/Ho_Chi_Minh"
```

This example sets a fallback policy holding zero idle capacity and a weekday policy from 08:00 to 17:59 keeping at least two idle job slots with a 15-minute idle timeout. When multiple policies match simultaneously, the last matching policy declared in the file takes effect. Verify cron expressions, timezones, and boundary behavior on your deployed Runner version.

Schedules should not replace actual observability. If release teams frequently deploy after hours, provide an appropriate policy or controlled manual scaling. During sudden off-peak bursts, a small idle pool can still cause temporary queueing while the provider provisions extra machines.

## 9. Docker Autoscaler Configuration Example

The following example illustrates a GitLab Runner configuration using a Google Cloud instance group with one job per VM. This is a reference template; replace instance group names, projects, zones, plugins, and cloud permissions with real values. Provider plugins have their own schemas, so check the corresponding Fleeting documentation.

```toml
concurrent = 10

[[runners]]
  name = "docker-autoscaler-builds"
  url = "https://gitlab.example.com"
  token = "<RUNNER_AUTH_TOKEN>"
  executor = "docker-autoscaler"
  shell = "sh"

  [runners.docker]
    image = "alpine:3.20"

  [runners.autoscaler]
    plugin = "googlecloud"
    capacity_per_instance = 1
    max_use_count = 1
    max_instances = 10

    [runners.autoscaler.plugin_config]
      name = "gitlab-ci-workers"
      project = "example-project"
      zone = "asia-southeast1-b"

    [runners.autoscaler.connector_config]
      username = "runner"
      use_external_addr = false

    [[runners.autoscaler.policy]]
      idle_count = 2
      idle_time = "15m"
      periods = ["* * * * *"]
      timezone = "Asia/Ho_Chi_Minh"
```

Key takeaways:

- `executor = "docker-autoscaler"` selects the Docker Autoscaler executor.
- `plugin = "googlecloud"` selects the Fleeting plugin for Google Cloud.
- `capacity_per_instance = 1` allocates one job slot per VM.
- `max_use_count = 1` ensures each worker runs only one job before reclamation.
- `max_instances = 10` caps total instances, including creating and deleting ones.
- `idle_count = 2` keeps two job slots warm to cut wait times.
- `concurrent = 10` aligns the Runner Manager's global job limit with peak capacity in the example.

For Docker Autoscaler, the VM image needs Docker Engine configured so the Runner Manager can connect to the worker's Docker daemon. Workers do not register themselves with GitLab. Use proper IAM/service accounts and private networking between the Manager and workers.

Never commit Runner tokens, private keys, or cloud credentials directly in configuration files. Use the Runner Manager host/VM's secret store, managed identities, or provider short-lived credentials. The example shows TOML syntax only and does not replace complete provider configuration.

## 10. Instance Executor Example

The Instance executor suits jobs that must run directly on a VM—for example, builds requiring OS-level toolchains or devices not conveniently exposed inside Docker containers.

```toml
concurrent = 10

[[runners]]
  name = "instance-autoscaler-native"
  url = "https://gitlab.example.com"
  token = "<RUNNER_AUTH_TOKEN>"
  executor = "instance"
  shell = "bash"

  [runners.autoscaler]
    plugin = "googlecloud"
    capacity_per_instance = 1
    max_use_count = 1
    max_instances = 10

    [runners.autoscaler.plugin_config]
      name = "gitlab-native-workers"
      project = "example-project"
      zone = "asia-southeast1-b"

    [runners.autoscaler.connector_config]
      username = "runner"
      use_external_addr = false

    [[runners.autoscaler.policy]]
      idle_count = 1
      idle_time = "10m"

```

The VM image for the Instance executor needs Git, the GitLab Runner binary, and job dependencies. When using native steps, the GitLab Runner binary on the VM must be compatible with the Runner Manager. Keeping `capacity_per_instance = 1` and `max_use_count = 1` recreates workers after each job, minimizing leftover state or cross-job contamination.

When VM Isolation is enabled, you can use `[runners.instance].allowed_images` to restrict which images jobs may request. That option belongs specifically to VM Isolation and is not required for standard Instance executor setups.

While the Docker Autoscaler and Instance executor examples look structurally similar, they are not interchangeable without changing images, connectors, and execution behavior. Pick the executor based on execution requirements before tuning policies.

## 11. Sizing Capacity and Forecasting Instance Counts

Suppose peak hours reach up to 18 concurrent jobs. With one job per VM and `max_instances = 20`, the system can handle 18 jobs if the provider supplies machines; the remaining two slots provide headroom for idle capacity or provisioning states depending on policy. With three jobs per VM, arithmetic requires at least six VMs for 18 jobs, though each VM must have sufficient CPU, RAM, disk, and network.

Rough sizing examples:

| Scenario | Concurrent Jobs | Jobs/VM | Minimum Active Job VMs |
| --- | ---: | ---: | ---: |
| Lightweight tests | 12 | 3 | 4 |
| Medium builds | 12 | 2 | 6 |
| Isolated builds | 12 | 1 | 12 |
| Peak surge | 24 | 1 | 24 |

Actual VM counts can be higher due to idle pools, booting instances, draining workers, or provider limits. Remember that `max_instances` covers pending, running, and deleting states—not just ready VMs.

An approximate job start latency model:

\[
T_{start} \approx T_{queue} + T_{provision} + T_{connect} + T_{prepare}
\]

Where:

- `T_queue` is how long the job waits to be claimed by the Runner.
- `T_provision` is cloud VM creation and boot time.
- `T_connect` is the time for the Runner Manager to connect to the worker.
- `T_prepare` is image pull, source checkout, and environment setup time.

Idle capacity eliminates most of `T_provision` for initial jobs, though not checkout or image pull duration. Pre-baked images and dependency caching help cut `T_prepare`.

## 12. Controlling Scale-Up Speed and Cloud Quotas

When many jobs arrive together, the autoscaler may request numerous VMs in a short burst. Cloud providers impose API rate limits, vCPU quotas, regional instance quotas, or availability constraints on specific machine types.

`scale_throttle` caps instance creation rates:

```toml
[runners.autoscaler.scale_throttle]
  limit = 2
  burst = 10
```

This illustrative setting caps provisioning at 2 new instances per second with a token-bucket burst of up to 10. Tune actual values to your provider's API limits, quotas, and provisioning capacity. Too low a limit stretches job queues; too high a limit triggers provider throttling errors or API spikes.

Before raising `max_instances`, check:

- Regional/zonal vCPU and VM count quotas.
- IP, disk, load balancer, network interface, and storage quotas.
- Instance creation and autoscaling group API rate limits.
- Availability of the exact machine type or accelerator.
- Peak cost if all `max_instances` run concurrently.
- Budget policies and spend alerts.

`max_instances` is only a Runner-side cap; providers can still reject provisioning requests due to quotas or regional capacity. Plan fallback zones/regions or machine types if workloads permit.

## 13. Safe Scale-Down and Instance Reclamation

Scale-down must never terminate a worker actively running a job. The autoscaler tracks instance state and reclaims idle machines only after exceeding policy thresholds or hitting `max_use_count`.

Principles:

- Let the Runner own the lifecycle; do not run external cloud scripts that randomly terminate VMs in the group.
- Do not allow external provider autoscaling policies to scale in machines running jobs.
- Protect in-use instances against accidental scale-in.
- Use `max_use_count = 1` for workers needing ephemeral isolation; raise it only when reuse is acceptable and cleanup is reliable.
- Set `idle_time` long enough to absorb back-to-back short job bursts without keeping idle machines too long when queues empty.
- Monitor instances stuck in deleting or pending states to catch resource leaks.

For Runner-controlled AWS Auto Scaling groups, configure the provider to match the Runner autoscaler: desired/minimum capacity must allow the Runner to scale to 0, maximum capacity must be at least `max_instances`, no external scaling policy may alter desired capacity, and scale-in protection should prevent AWS from terminating busy workers. Check exact requirements against provider and plugin docs.

For Azure scale sets or Google Cloud instance groups, set autoscaling mode per GitLab guidance so the Runner remains the sole scaling controller. For example, GitLab requires manual/do-not-autoscale mode in those configurations. Never enable independent autoscaling on the same resource while the Runner manages desired capacity.

## 14. Designing VM Images for Fast Bootstrap

Worker boot time directly impacts job start latency. A well-prepared VM image eliminates repetitive setup work on every instance launch.

The image should include:

- A supported, security-patched operating system version.
- Properly configured Docker Engine if using Docker Autoscaler.
- The GitLab Runner binary if using the Instance executor or native steps requiring the binary.
- Required CA certificates and proxy configuration.
- Commonly used dependencies pre-baked without embedding credentials.
- Operational monitoring and logging agents.
- Minimal, idempotent bootstrap scripts with readiness verification.

Never bake Runner tokens, private keys, cloud access keys, or project secrets into VM images. Use managed identities or short-lived credentials issued at worker startup. Rebuild images on schedule, pin versions, and validate new images on staging Runners before promoting to production.

If a worker boots but is not yet functional, configure `instance_ready_command` to verify and prepare the machine. When that check fails, the Runner can discard the faulty instance instead of scheduling a job onto a broken machine.

## 15. Securing an Autoscaling Fleet

Autoscaling constantly creates and destroys machines, so security must span images, identities, networking, and cleanup.

- Use least-privilege IAM roles/service accounts scoped strictly to the target autoscaling resource.
- Never share account-wide admin cloud credentials across jobs.
- Separate Runner pools for untrusted pipelines versus release/deploy pipelines.
- For untrusted jobs, enforce one job per worker and `max_use_count = 1`.
- Restrict Runner Manager-to-worker connectivity to private networks or controlled management channels.
- Do not expose worker SSH/RDP to the Internet unnecessarily; limit access strictly to the Runner Manager.
- Never put secrets into images, user data/logs, or metadata accessible from jobs.
- Clean workspaces, containers, volumes, and temp files before reusing a worker.
- If reliable cleanup cannot be guaranteed, terminate VMs after each job instead of reusing them.
- Use protected Runners and protected refs for jobs with publish/deploy permissions.

Ephemeral workers are not automatically secure. If multiple jobs share one instance, they can still interfere with each other. If the VM image holds long-lived credentials or has network access to production, a job can still compromise those assets.

## 16. Caching and Artifacts in Ephemeral Environments

Workers terminated after each job lose local caches. To preserve cache benefits across workers, configure distributed caching on object storage such as S3, GCS, or Azure Blob.

Distinguish:

- **Cache:** regenerable data speeding up dependency downloads or rebuilds across runs.
- **Artifact:** job outputs meant to be retained and passed to downstream jobs or users.
- **Local workspace:** files on the worker that disappear when the worker is reclaimed.

Do not rely on local disk for anything that must outlive the worker. Scope cache keys carefully, avoid sharing caches written by untrusted pipelines with trusted release jobs, set cache/artifact expiration policies, and track object storage costs.

With `max_use_count = 1`, distributed caching becomes even more important to reuse dependencies across VMs. Still, cache effectiveness depends on network and object storage throughput; benchmark archive download/extraction times against fresh installs.

## 17. Optimizing Cost and Performance

Autoscaling cost goes beyond active job VM runtime. Factor in idle pools, boot overhead, disks, snapshots/images, network egress, and cache storage.

A simple cost model:

\[
C_{total} = C_{busy} + C_{idle} + C_{storage} + C_{network} + C_{operations}
\]

Where:

- `C_busy`: instance cost while executing jobs.
- `C_idle`: cost of warm workers sitting idle.
- `C_storage`: disks, snapshots, images, and object storage caches.
- `C_network`: data transfer, NAT, egress, or private connectivity.
- `C_operations`: operating the Runner Manager, monitoring, and image maintenance.

Optimization steps:

1. Start with a small `idle_count` and raise it based on measured queue times.
2. Use scheduled policies to cut idle capacity outside working hours.
3. Pre-bake common images and dependencies to cut bootstrap overhead.
4. Match machine types to real job CPU/RAM needs rather than over-provisioning.
5. Set `capacity_per_instance > 1` only for same-trust jobs with adequate resources.
6. Reduce checkout depth and trim caches/artifacts to shorten worker occupancy.
7. Set `max_instances` to cap worst-case spend.
8. Watch for instances sitting idle past `idle_time` or failing to delete.

Do not cut costs by dropping idle capacity to zero if SLAs demand near-instant job starts. Conversely, do not keep large idle pools around for occasional brief bursts; measure job arrival distributions and pick sensible targets.

## 18. Monitoring the Fleet and Autoscaling Efficiency

Monitor autoscaling at both GitLab Runner and the cloud provider. Useful metrics include:

| Metric | Meaning | Decision It Informs |
| --- | --- | --- |
| Job queue wait time | Time a job waits before starting | Grow idle pool or capacity if queues stay elevated |
| Provisioning duration | Time from create request until VM is ready | Optimize images, zones, bootstrap, or provider |
| Active instances | Number of VMs currently running jobs | Track real-world load and utilization |
| Idle capacity | Number of ready, unused job slots | Tune `idle_count` and `idle_time` |
| Pending/deleting instances | Machines booting or being reclaimed | Spot slow provider APIs or stuck resources |
| Job acquisition failures | Errors where Runner fails to acquire a worker | Inspect quotas, plugins, connectivity, and state sync |
| CPU/RAM/disk utilization | Worker resource consumption | Rightsize machine types and `capacity_per_instance` |
| Cost per successful job | Infrastructure spend per passing job | Compare policies, images, and caching strategies |

Watch Runner Manager logs, Fleeting plugin logs, and provider autoscaling group/instance group events. When job queues rise while instance counts stay flat, check `max_instances`, `concurrent`, `limit`, provider quotas, and scale throttling. When VMs spin up yet jobs fail to start, inspect ready/health commands, SSH/WinRM connectivity, Docker daemon status, and the executor.

## 19. Common Failures and Remediation

| Symptom | Possible Cause | Investigation / Fix |
| --- | --- | --- |
| Jobs wait long despite spare cloud quota | `concurrent`, `limit`, or `max_instances` too low | Check capacity limits from Runner down to provider |
| Runner stops creating VMs | Missing plugin permissions, misconfiguration, or exhausted quota | Check plugin logs, IAM/service account, and regional quotas |
| `instance acquire timeout` | VM fails to provision in time or never becomes ready | Inspect provider events, image boot, networking, and `instance_acquire_timeout` |
| Worker boots but Runner cannot connect | Wrong SSH/WinRM settings, firewall, or internal/external address mismatch | Check `connector_config`, routes, security groups, and username/keys |
| Worker terminated mid-job | External provider autoscaling policy scaled in | Keep Runner as sole controller; enable appropriate scale-in protection |
| VM count exceeds expectations | Multiple controllers sharing a resource or misconfigured policies | Use dedicated autoscaling resources and inspect state/provider events |
| Jobs on the same VM interfere | `capacity_per_instance` too high for available resources or trust level | Lower capacity, upsize machine type, or separate Runner pools |
| Idle workers not reclaimed | Misconfigured `idle_time`, `idle_count`, or cron policies | Check matching policies, timezone, and policy order |
| First job of the day waits too long | Scale-from-zero or zero idle pool | Increase `idle_count` during peak hours or use time-based policies |
| High after-hours costs | Idle pool kept too long or scale-down stalled | Lower idle count, shorten idle time, and check stuck instances |
| Workers retain stale state from prior jobs | VM reused without sufficient cleanup | Use `max_use_count = 1` or improve cleanup/health checks |
| Provider API throttling | Too many instances created simultaneously | Tune `scale_throttle.limit`/`burst`, ramp gradually, and verify quotas |

## 20. Autoscaling Runner Rollout Process

Roll out using these steps:

1. **Measure demand:** collect concurrent job counts, queue wait times, job durations, and peak schedules.
2. **Select executor:** pick Docker Autoscaler, Instance executor, or Kubernetes executor based on job needs.
3. **Prepare provider:** create dedicated autoscaling resources, quotas, IAM/service accounts, and networking.
4. **Build image:** install runtime/dependencies, harden OS, set up logging, and add bootstrap.
5. **Install plugin:** install the matching Fleeting plugin on the Runner Manager.
6. **Set capacity:** calculate `concurrent`, `limit`, `max_instances`, `capacity_per_instance`, and `max_use_count`.
7. **Set policies:** configure `idle_count`, `idle_time`, periods, timezone, and scale throttling.
8. **Verify security:** separate untrusted and protected runners, and restrict cloud permissions and worker access.
9. **Load test:** simulate low queues, peak bursts, long jobs, canceled jobs, and provider errors.
10. **Track costs:** monitor idle time, cost/job, queue times, and provisioning failure rates.
11. **Iterate:** tune policies using metrics, then document configuration and rollback steps.

Do not route all production pipelines directly onto a brand-new autoscaling setup on day one. Validate with an isolated Runner pool, recoverable workloads, and clear spend limits before scaling out.

## 21. Self-Check Scenarios

**Scenario 1:** A Runner has `max_instances = 10`, `capacity_per_instance = 2`, and `concurrent = 8`. What is the maximum number of concurrent jobs allowed by the Runner Manager configuration?

**Answer:** At most 8 jobs, because `concurrent` is the global limit and is lower than the theoretical capacity of 10 × 2 = 20 jobs. The provider cannot force the Runner to exceed `concurrent`.

**Scenario 2:** A new policy specifies `idle_count = 3` and `capacity_per_instance = 1`. What does this represent?

**Answer:** The Runner attempts to keep three idle job slots ready; with one job per instance, this generally corresponds to three idle VMs. In the new autoscaler, `idle_count` represents job capacity slots rather than VM count across all configurations.

**Scenario 3:** A team wants to run pipelines from untrusted forks while `capacity_per_instance = 4`. What is the primary risk?

**Answer:** Multiple jobs share the same VM and can interfere via host resources or state. Separate the Runner pools and use ephemeral workers with one job per instance for untrusted workloads.

**Scenario 4:** The job queue grows, yet VM count does not increase. Which limits should be inspected?

**Answer:** Inspect `concurrent`, `limit`, `max_instances`, `capacity_per_instance`, provider quotas, IAM permissions, scale throttling, and Fleeting plugin logs.

**Scenario 5:** The Runner keeps many idle VMs overnight despite no jobs running. How can this be adjusted?

**Answer:** Use policies with `periods` and `timezone` to reduce `idle_count` outside working hours, shorten `idle_time`, and verify no external controller is holding desired capacity or blocking scale-down.

## Conclusion

Autoscaling runner infrastructure enables GitLab CI/CD to provision additional workers during job surges and reclaim machines when demand subsides. Docker Autoscaler and the Instance executor leverage Fleeting plugins to manage instances; `capacity_per_instance`, `max_use_count`, `max_instances`, `concurrent`, `idle_count`, and `idle_time` govern throughput, isolation, and cost. Reliable deployments require a single scaling controller, hardened worker images, proper quotas, scheduled policies, externalized caching/artifacts, and monitoring over queues, provisioning, and cost. Start with a dedicated Runner pool, measure real wait times and spend, and tune capacity to match actual demand.

## References

- [GitLab Runner: Docker Autoscaler executor](https://docs.gitlab.com/runner/executors/docker_autoscaler/)
- [GitLab Runner: Instance executor](https://docs.gitlab.com/runner/executors/instance/)
- [GitLab Runner: Advanced configuration](https://docs.gitlab.com/runner/configuration/advanced-configuration/)
- [GitLab Runner: Docker Machine autoscale configuration](https://docs.gitlab.com/runner/configuration/autoscale/)
