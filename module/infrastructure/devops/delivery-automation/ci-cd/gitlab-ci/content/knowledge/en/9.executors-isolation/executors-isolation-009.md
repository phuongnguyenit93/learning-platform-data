# Ephemeral Runners vs. Persistent Runners: Operational Trade-offs

GitLab Runner picks up jobs from GitLab and executes pipeline commands. How a team provisions and reclaims job-execution infrastructure directly affects queue wait times, cost, isolation level, and operational overhead. An always-on Runner host can pick up jobs quickly and reuse cached images; an ephemeral environment created per job reduces leftover state between runs but requires startup time and automated provisioning.

These two patterns are commonly called ephemeral runners and persistent runners. It is important to distinguish the lifecycle of the Runner manager process from the lifecycle of the job execution environment. A runner manager may run continuously to poll for work while each job executes inside a newly provisioned virtual machine or container that is destroyed afterward. Similarly, the Kubernetes executor can create a fresh pod for every job even though the cluster and runner manager persist long-term.

This lesson belongs to the module on hands-on GitLab CI/CD pipeline design with `.gitlab-ci.yml`. Learners will compare both models, identify infrastructure layers with distinct lifecycles, evaluate trade-offs in security, performance, cost, and reliability, and select implementations fitted to each job type.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish the runner manager, registered Runner, executor, and job execution environment.
- Explain ephemeral and persistent runners in terms of machine or execution environment lifecycles.
- Compare both models across isolation, speed, cost, scalability, and operational effort.
- Identify risks when sharing a host or reusing workspaces across jobs.
- Design Runner selection using tags and appropriate protection policies.
- Propose a hybrid model for testing, building, and production deployment jobs.

## Distinguishing Components and Lifecycles

In GitLab CI/CD, the word "Runner" is sometimes used to refer to different layers. When evaluating operational models, separate:

- **Runner manager:** the running GitLab Runner process that contacts GitLab to pick up jobs and orchestrate the executor. The manager may run continuously on a machine or inside a service pod.
- **Registered Runner:** the Runner identity and configuration GitLab uses to determine scope, tags, permissions, and eligibility to pick up jobs.
- **Executor:** the job execution mechanism, such as Shell, Docker, or Kubernetes. The executor decides whether jobs run directly on a host, inside containers, or inside pods.
- **Execution environment:** the machine, container, or pod that actually runs the job script. This environment can be reused or freshly created depending on operations.

A Runner can use an executor that creates a separate container per job while running on a fixed host. In that setup, containers are short-lived while the host and runner manager remain long-lived. Conversely, a runner manager can request infrastructure to automatically spin up a fresh virtual machine per job and destroy it upon completion.

~~~mermaid
flowchart TB
    G["GitLab"] --> M["Runner manager"]
    M --> E["Executor"]
    E --> J1["Environment for job A"]
    E --> J2["Environment for job B"]
    J1 --> X1["Reclaimed after job"]
    J2 --> X2["Retained or reused"]
~~~

The diagram shows two lifecycle choices for job environments. It does not mean every executor creates an independent machine: Docker normally creates containers on an existing host, Kubernetes normally creates pods inside a cluster, and autoscaling executors can provision new machines or instances.

## What Is an Ephemeral Runner?

An ephemeral runner model provisions the execution environment for a short period—typically a single job or bounded run—and then destroys it. The goal is starting every job from a clean environment and minimizing leftover state from earlier work.

A common implementation keeps a long-lived runner manager that uses autoscaling to spin up a new virtual machine or instance whenever a job arrives. The new machine is prepared with required tools, executes the job, sends results back to GitLab, and is reclaimed. Another approach uses the Kubernetes executor to create a separate pod per job; the pod is deleted when the job finishes while the cluster continues serving other jobs.

Provisioning flow for ephemeral execution machines can be pictured as follows:

~~~mermaid
flowchart TD
    A["GitLab assigns job"] --> B["Runner manager picks up job"]
    B --> C["Provision new machine or environment"]
    C --> D["Prepare image and tools"]
    D --> E["Run job script"]
    E --> F["Send logs and status"]
    F --> G["Reclaim environment"]
~~~

The main benefit is that every job gets a fresh, more predictable environment. When machines are properly destroyed, temp files, stray processes, and system changes from previous jobs do not carry over into the same environment. The model can also scale machines up or down with demand, avoiding paying for many idle hosts.

In return, provisioning machines, booting operating systems, pulling images, installing tools, and establishing networking add startup overhead. Autoscaling systems also depend on cloud provider quotas, cluster capacity, image registries, and orchestration services. Without warm reserve capacity, jobs can wait while new environments spin up.

## What Is a Persistent Runner?

Persistent runners typically operate on physical machines, virtual machines, or fixed hosts maintained continuously. The runner manager and execution infrastructure handle many jobs over time. Teams patch the OS, Runner, executor, and build tools on an operational schedule.

For example, a Linux VM running the Docker executor can process many jobs. Each job runs inside its own container, yet the VM, Docker daemon, pulled images, and some local caches are preserved across runs. With the Shell executor, scripts run directly on the host and can affect shared files, processes, or tools.

The advantage of this model is that the environment is always ready—images and dependencies may already be cached locally—so jobs typically start faster. Fixed infrastructure is also straightforward to budget for and can leverage specialized machines, fast disks, or dedicated hardware.

The downside is that teams must maintain hosts even during low job volume, monitor disk usage, apply security patches, clean workspaces, handle host failures, and manage capacity when many jobs run concurrently. If jobs are not properly isolated or cleaned up, leftover files, processes, credentials, or configs can affect subsequent jobs.

## Comparing the Two Models

| Criterion | Ephemeral Runner | Persistent Runner |
|---|---|---|
| Job environment lifecycle | Created fresh per job or run, then reclaimed | Host is retained and serves many jobs |
| State between jobs | Minimal local state reused when infrastructure is cleanly destroyed | May retain local images, caches, files, or configurations |
| Startup time | Can be higher due to environment provisioning and setup | Usually lower when host and tools are already ready |
| Scalability | Can scale up/down automatically with load, depending on infrastructure | Usually requires pre-provisioning and adding hosts or concurrency |
| Cost | Usage-based billing can save money under variable loads; incurs startup and transient resource costs | Carries idle-capacity costs; predictable budgeting for steady loads |
| Isolation | Helps reduce cross-job impact when each job gets a separate machine/environment properly destroyed | Depends on executor, host config, permissions, and cleanup procedures |
| Operations | Must manage autoscaling, base images, quotas, and provisioning failures | Must manage patching, monitoring, cleanup, upgrades, and host disk space |
| Local cache | Limited opportunity to reuse caches on destroyed machines | Can leverage local caches and pre-pulled images |
| Suitable use cases | Untrusted jobs, bursty traffic, builds requiring clean environments | Steady loads, specialized tools, jobs needing always-ready resources |

Neither model automatically guarantees strong security or optimal performance. Outcomes depend on effective isolation, secret management, job privileges, executor settings, and operational discipline.

## Isolation and Security Risks

### Ephemeral Environments Reduce Leftover State

If each job receives a dedicated virtual machine that is destroyed afterward, the next job does not reuse the previous machine's filesystem or processes. This reduces the chance of accidentally reading leftover data or disrupting a shared environment.

However, merely creating a new container on the same host does not equal virtual machine-level isolation. Containers share the host kernel. If jobs receive privileged access, mount sensitive directories, reach the Docker socket, or use host networking, protective boundaries weaken significantly. Evaluate execution settings alongside the code's trust level.

### Persistent Runners Require Partitioning by Trust Level

A single host shared across multiple projects or across both internal and external code can create cross-access paths if permissions and executors are not restricted. Risk is especially high with the Shell executor because scripts execute directly on the host, able to read files permitted to the Runner service account and interfere with shared processes.

For persistent runners:

- Separate Runners by project, group, or workload trust level.
- Never run untrusted jobs on hosts holding secrets or production deployment rights.
- Use least-privilege OS accounts and restrict filesystem access.
- Clean workspaces and temp data after jobs; never rely on the previous job cleaning up after itself.
- Avoid mounting the Docker socket or enabling `privileged` without a clear justification.
- Patch the operating system, GitLab Runner, executors, and base images regularly.

### Tags Are Not a Security Boundary

Jobs select Runners using `tags`, yet tags only match jobs to Runners. Having a `production` tag on a job does not prove only authorized users can run that job. Combine protected Runner settings, protected branches or tags, pipeline execution permissions, protected environments, and deployment approval rules.

## Performance, Caching, and Cost

Ephemeral runners incur startup time for each new environment. Optimize using lean base images, pre-baked tool images, placing Runners close to registries and supporting services, or maintaining a small pool of warm capacity when infrastructure supports it. Warm capacity reduces wait times at the expense of higher cost and some retained shared state.

Persistent runners leverage pulled images and local caches, though caches still require proper keys and scoping. Never use caches to hold credentials or sensitive data. Caches can be invalidated or evicted; artifacts remain the right mechanism for transferring required outputs between jobs.

When comparing costs, look beyond CPU minutes alone. Factor in idle machine hours, disk capacity, registry and network transfer fees, autoscaling overhead, engineering maintenance time, and queue-wait impact. Under highly bursty workloads, ephemeral machines can eliminate idle capacity waste. Under steady, continuous workloads, fixed hosts often achieve better utilization.

Measure these metrics:

- Time from pipeline creation to job start.
- Environment preparation duration versus actual script execution time.
- Percentage of jobs queued due to missing Runners or autoscaling capacity.
- Cache hit rate and image/dependency pull duration.
- Cost per successful job, project, or workload group.
- Failure rates caused by hosts, images, quotas, networks, or unclean environments.

## Choosing the Right Executor and Lifecycle Model

Executor choice and infrastructure lifecycle are related but distinct decisions. For example:

| Setup | Execution Environment | Host or Cluster |
|---|---|---|
| Shell executor on a fixed VM | Scripts run directly on the host | Typically persistent |
| Docker executor on a fixed VM | Separate container per job | Host and Docker daemon are persistent |
| Kubernetes executor | Separate pod per job | Cluster and runner manager may be persistent |
| Executor with autoscaling | Fresh machine or instance per job | Execution machines are ephemeral; manager may run continuously |

Therefore, do not conclude an environment is ephemeral or persistent from the executor name alone. Ask: which components are freshly created, which are reused, what data survives the job, and who can access it?

### Docker Executor on a Persistent Host

This setup fits teams wanting containerized jobs while utilizing a fixed VM. Containers package the job environment, while the host supplies the Docker daemon and compute resources. Configure policy-driven cleanup for containers, images, and volumes; avoid sharing volumes containing sensitive data across jobs.

### Kubernetes Executor

The Kubernetes executor typically creates a pod per job. Pods can be configured with resource requests/limits, service accounts, network policies, volumes, and security constraints. Pods are deleted after jobs per configuration, while nodes, the cluster, storage, image caches, and control-plane components have their own lifecycles. Separate pods do not guarantee complete isolation if workloads share nodes or receive overly broad permissions.

### Ephemeral Virtual Machines per Job

This model creates stronger boundaries than containers sharing a host when each job runs on its own VM and the VM is destroyed afterward. In return, booting VMs takes longer and requires managing base images, Runner registration, quotas, networking, logging, and destruction workflows. Ensure VMs are reclaimed even when jobs time out or are canceled mid-run.

## Combining Ephemeral and Persistent Runners in One Project

Teams do not need to force an entire pipeline into one model. You can use ephemeral Runners for testing untrusted code or builds requiring clean environments, alongside dedicated persistent Runners for internal work requiring specialized tools. Production deployment jobs should run on protected Runners receiving workloads solely from authorized refs, users, and environments.

Example Runner selection using tags:

~~~yaml
stages:
  - test
  - build
  - deploy

unit_test:
  stage: test
  tags:
    - linux
    - ephemeral
  script:
    - ./scripts/test.sh

build_internal:
  stage: build
  tags:
    - linux
    - persistent
  script:
    - ./scripts/build.sh

deploy_production:
  stage: deploy
  tags:
    - linux
    - production
  environment:
    name: production
  script:
    - ./scripts/deploy.sh
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
    - when: never
~~~

This example only shows Runner selection by tags; it does not provision or destroy machines by itself. Administrators must configure the corresponding Runners in GitLab and infrastructure. Runners tagged `ephemeral` must be backed by ephemeral provisioning and reclamation; `persistent` Runners use long-lived hosts; `production` Runners must be protected and restricted by project/ref per policy.

A `production` tag does not replace a protected Runner or protected environment. Ensure only authorized pipelines can reach deployment Runners and only authorized users can trigger manual jobs in the production environment.

## Example Model Decisions by Workload Type

| Workload | Commonly Suitable Model | Rationale and Conditions |
|---|---|---|
| Testing merge requests from untrusted sources | Ephemeral environment, restricted permissions | Reduces leftover state; no production secrets; requires network and access controls |
| Common application builds, steady traffic | Persistent Runner or autoscaling with warm capacity | Leverages cached images and dependencies; choose based on utilization and idle cost |
| Builds needing clean environments and high parallelism | Ephemeral Runner | Scales with demand and minimizes cross-job contamination |
| Builds needing specialized hardware or tooling | Dedicated persistent Runner | Specialized hardware and environments can be impractical to spin up per job |
| Staging deployment | Environment-matched Runner, often automatable | Supplies strictly staging credentials and environment scoping |
| Production deployment | Protected, isolated, tightly controlled Runner | Combines protected refs, deploy rights, and approvals; lifecycle can be ephemeral or persistent depending on infra |

This is a starting point for evaluation rather than a rigid rule. Source code trust level, compliance needs, traffic profile, autoscaling maturity, and organizational tooling determine the final choice.

## Selection and Operations Process

When designing Runner infrastructure for a project, follow these steps:

1. **Classify workloads:** identify whether jobs originate from branches, merge requests, tags, or schedules; assess source trust level and required privileges.
2. **Identify environment requirements:** OS, CPU architecture, memory, hardware, tools, networking, and service access.
3. **Choose isolation boundaries:** decide whether to create containers, pods, VMs, or use hosts directly; identify what gets reused.
4. **Estimate load and cost:** measure concurrent jobs, queue times, startup latency, resource usage, and host idle time.
5. **Separate Runners by purpose:** assign clear tags, project restrictions, protected status, and concurrency matching real capacity.
6. **Manage state:** define cleanup for workspaces, containers, volumes, temp files, and credentials; decide which caches are shared.
7. **Verify reclamation:** confirm machines or pods are deleted whether jobs succeed, fail, time out, or are canceled.
8. **Monitor and tune:** track queue times, failure rates, cost, cache hits, resource pressure, and security incidents to adjust capacity or models as needed.

## Common Operational Mistakes

### Assuming a New Container Means a New Host

The Docker executor can launch a fresh container per job on the same VM. Containers isolate filesystems and processes to a degree, yet the kernel, daemon, and several resources remain shared. When strong isolation is required, evaluate dedicated VMs or hardened Kubernetes/host setups.

### Letting Untrusted Jobs Run on Runners with Secrets

Code in a merge request can alter scripts and read variables injected into the job. Never expose production credentials to untrusted pipelines; separate Runners, protected variables, and permissions by ref and environment.

### Reusing Workspaces Without Cleanup

Leftover files or processes can make subsequent job results non-deterministic or leak data. Use ephemeral environments or reliable cleanup configurations; never assume scripts always clean up after themselves.

### Treating Cache as Mandatory Output

Caches can be lost or overwritten. Use artifacts for outputs that must move between jobs or be stored per pipeline; scope cache keys and boundaries to prevent sharing sensitive data.

### Autoscaling Without Capacity or Quota Headroom

When many jobs arrive together, providers may throttle machine counts or creation speed. Monitor queue time, quotas, and provisioning errors; set appropriate concurrency and plan fallback handling when the autoscaler cannot provision environments.

### Failing to Reclaim Machines When Jobs Are Canceled

Job timeouts or cancellations can leave ephemeral machines running if cleanup workflows do not handle all termination states. Implement timeouts, scan for orphaned instances, and reclaim them using job tags or identifiers.

## Key Takeaways

- Runner manager, registered Runner, executor, and execution environment are distinct layers that can have different lifecycles.
- Ephemeral runners provision fresh job environments and reclaim them afterward; persistent runners reuse hosts across many jobs.
- A fresh container or pod does not necessarily mean a fresh host or cluster.
- Ephemeral environments reduce leftover state but can increase startup times and depend on autoscaling.
- Persistent runners make better use of images and caches, yet require patching, cleanup, and trust-level partitioning.
- Tags only select suitable Runners; combine protected Runners, protected refs, protected environments, and proper permissions to protect deployments.
- A hybrid model often works best: match lifecycle to trust level, environment requirements, traffic profile, and privileges of each job group.

## Self-Check Questions

1. Why can a runner manager run persistently while the job execution environment remains ephemeral?
2. How does the Docker executor on a fixed VM differ from ephemeral per-job virtual machines?
3. State two operational benefits and two operational costs of ephemeral Runners.
4. Why should the Shell executor on a shared Runner be restricted from untrusted source code?
5. Are tags sufficient to protect a production deployment job? Which mechanisms must be combined with them?
