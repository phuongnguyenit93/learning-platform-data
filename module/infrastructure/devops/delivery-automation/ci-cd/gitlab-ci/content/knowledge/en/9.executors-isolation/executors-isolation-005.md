# Choosing an Executor by Operating System, Tools, and Isolation Level

GitLab Runner picks up jobs from GitLab and hands the work to an executor to run. The executor determines where a job runs, which environment it uses, and how thoroughly it is isolated from other jobs. Choosing the right executor ensures the pipeline has the necessary operating system and tools, produces reproducible build results, and limits blast radius when a job fails or executes untrusted code.

In the GitLab CI/CD module, the executor is part of pipeline design alongside jobs, stages, Runner tags, images, artifacts, and secrets. This lesson compares common options, shows how to match them to project requirements, and highlights security boundaries to understand before putting a pipeline into use.

## 1. Distinguishing GitLab Runner, Executor, and Job Image

These three components serve distinct roles:

- **GitLab Runner** is the agent that connects to GitLab, picks up jobs, and manages execution.
- **Executor** is the mechanism the Runner uses to create the job execution environment, such as Shell, Docker, or Kubernetes.
- **Job image** is the image containing the user-space operating system and tools used by the job when the executor supports images, such as Docker or Kubernetes.

For example, a Runner can be configured to use the Docker executor. One job selects the `node:22-alpine` image to run Node.js; another job on the same Runner selects the `python:3.12` image to run Python. The executor remains Docker, while the image changes according to each job's needs.

~~~yaml
stages:
  - test

test-node:
  stage: test
  image: node:22-alpine
  tags:
    - linux-docker
  script:
    - node --version
    - npm --version

test-python:
  stage: test
  image: python:3.12
  tags:
    - linux-docker
  script:
    - python --version
~~~

Two jobs can be routed to the same Runner group while using two different images. The `image` attribute does not convert a Shell executor into a Docker executor; the executor must be configured on the Runner first. On executors that do not support images, such as Shell, declaring `image` does not create a new container for the job.

Runner tags also have a distinct role. A tag on a job is a selection criterion to pick a Runner carrying that tag; tags do not change the executor. For instance, the tag `linux-docker` is a convention for routing to Runners configured with the Docker executor on Linux.

## 2. Factors to Identify Before Choosing an Executor

Before configuring Runners, clarify the following requirements:

1. **Operating system and architecture:** does the job need Linux, Windows, or macOS; `amd64` or `arm64`; or specific kernel or driver dependencies?
2. **Tools and versions:** which compilers, SDKs, package managers, browsers, database clients, or native tools are required? Can they be packaged into an image or must they be installed on the host?
3. **Isolation level:** is the code in the job trusted? Do multiple teams or untrusted projects share Runner hosts? Does the job need access to the Docker socket, hardware devices, or internal networks?
4. **Reproducibility:** does each run require a clean environment and pinned tool versions? Does state or cache need to persist across jobs?
5. **Capacity and cost:** are startup time, CPU, RAM, disk space, network throughput, and virtual machine costs acceptable?
6. **Operations:** can the team manage Docker, Kubernetes, virtual machines, autoscaling, and operating system patching?

There is no single best executor for all jobs. A project can use multiple Runners with different executors and route each job to the right environment using tags.

## 3. Comparing Common Executors

| Executor | Execution Environment | Strengths | Limitations to Consider |
| --- | --- | --- | --- |
| Shell | Runs directly on the host machine using a configured shell | Simple, direct access to tools and devices installed on the host | Jobs share the host and can interfere with one another; depends on host state |
| Docker | Containers for the job and related services | Images package tools, consistent environments, containers cleaned up after job | Containers share the host kernel; requires managing images, volumes, and Docker permissions |
| Kubernetes | Pods created inside a cluster per job | Fits container infrastructure, scales with the cluster, enforces resource limits | Requires cluster operations, RBAC, namespaces, network policies, and pod configuration |
| SSH | Runs commands on a remote machine over SSH | Reuses existing machines or environments | Environments are usually long-lived; requires manual cleanup and isolation management |
| VirtualBox or Parallels | Virtual machines created from base configs or images | Can run a dedicated OS and provide VM boundaries | Resource-heavy, slower startup, and requires hypervisor operations |
| Instance | Provisions a dedicated instance per job via supported autoscaling | Can dedicate a VM per run and reclaim it afterward | Depends on provider, autoscaling plugin, provisioning latency, and cost |
| Docker Autoscaler | Provisions an instance and runs jobs with Docker on that instance | Combines machine autoscaling with container environments | Requires configuring the autoscaler, images, access rights, and instance lifecycle |
| Custom | Uses administrator-implemented scripts to create and run environments | Integrates with specialized infrastructure | Team owns correctness, security, and lifecycle maintenance |

The exact list and support level depend on the GitLab Runner version and deployment platform. For VM or autoscaling executors, verify which providers and plugins your Runner version supports before designing infrastructure.

## 4. Shell Executor: When Native Host Tools Are Needed

The Shell executor runs `script` directly on the Runner machine via a configured shell. It is a straightforward option when a job needs tools installed on the machine, directly attached hardware, or native build workflows tied to the host OS.

For instance, a Windows Runner using PowerShell can handle Windows application builds:

~~~yaml
windows-native-build:
  stage: build
  tags:
    - windows-shell
  script:
    - Write-Output "Build with tools installed on the Windows host"
    - dotnet --info
~~~

The advantage of the Shell executor is minimal indirection and easy access to native tools. The downside is that jobs can share the filesystem, execution user, processes, and resources on the host. A job that leaves files behind, changes settings, or consumes excessive resources can disrupt subsequent jobs.

The Shell executor is typically suitable for:

- Builds requiring native SDKs or toolchains installed on the machine.
- Internal work with trusted source code and trusted users.
- Jobs needing access to devices or host resources that containers cannot conveniently expose.

Do not use a shared Shell Runner for untrusted code from multiple projects. Restrict permissions of the account running the Runner, use dedicated hosts for trusted groups, control access rights, and clean up workspaces appropriately. The Shell executor does not automatically provision a clean environment per job.

## 5. Docker Executor: Packaging Tools in Images

The Docker executor runs jobs in containers. A job can select an image containing the required runtime and tools; GitLab Runner creates a container for the job, optionally creates service containers, and cleans up containers following the job lifecycle.

Example Runner configuration in `config.toml`:

~~~toml
[[runners]]
  name = "linux-docker-runner"
  executor = "docker"

  [runners.docker]
    image = "alpine:3.20"
    privileged = false
    volumes = ["/cache"]
~~~

Jobs can select their own image:

~~~yaml
container-build:
  stage: build
  image: node:22-alpine
  tags:
    - linux-docker
  script:
    - npm ci
    - npm run build
~~~

Packaging tools inside images makes runtime and dependency versions easier to control than manual host installation. You can use language-official images, dedicated build images, or internally vetted images.

The Docker executor fits well when:

- Jobs can run inside Linux or Windows containers supported by the host configuration.
- Tools can be packaged as images.
- A relatively clean per-job environment and auxiliary services like databases or caches are needed.
- You want to minimize environment drift between developer machines and CI.

Containers are not virtual machines. Standard containers share the host kernel; container isolation bounds many resources and process spaces but does not equal a separate kernel boundary. Exercise caution when running untrusted code, especially if `privileged` is enabled, the Docker socket is mounted, or sensitive host directories are attached into containers.

Enable privileged mode only when a workflow strictly requires it and risks have been assessed. For instance, Docker-in-Docker may require special configuration, but granting broad privileges to all jobs drastically undermines Runner isolation. Prefer dedicated Runners for high-privilege jobs and restrict which projects, refs, and users can use them.

## 6. Kubernetes Executor: Running Jobs as Pods

The Kubernetes executor creates a pod in a cluster for each job. A pod typically contains the job container, a helper container, and any service containers declared by the job. Kubernetes manages scheduling, resources, and pod lifecycles per Runner configuration.

Simplified `config.toml` example:

~~~toml
[[runners]]
  name = "kubernetes-runner"
  executor = "kubernetes"

  [runners.kubernetes]
    namespace = "ci"
    image = "alpine:3.20"
~~~

Jobs can specify images just as with the Docker executor:

~~~yaml
integration-tests:
  stage: test
  image: python:3.12
  tags:
    - kubernetes
  script:
    - python -m unittest
~~~

The Kubernetes executor suits organizations already operating clusters that want to manage CI jobs like containerized workloads. You can use namespaces, resource requests/limits, node selectors, service accounts, RBAC, and network policies to govern placement, resource usage, and permissions.

Pods provide useful operational boundaries, yet containers inside a pod still share the node's kernel. Separate namespaces do not automatically create absolute security boundaries. Configure Pod Security, least-privilege service accounts, network policies, resource limits, and secret access controls. If strong isolation between untrusted groups is required, consider dedicated nodes or virtual machines rather than relying solely on namespaces.

The Kubernetes executor also demands cluster operational expertise. Image pull failures, quotas, node shortages, RBAC errors, or pod misconfigurations can leave jobs pending or failing before `script` ever runs.

## 7. SSH, Virtual Machine, and Custom Executors

The **SSH executor** connects to a remote machine and runs commands on it. It is helpful when leveraging pre-existing build hosts or legacy systems, but it does not create separate containers or VMs per job. Jobs can leave state behind on the remote machine; design restricted accounts, workspaces, cleanup, and SSH access controls carefully.

**VirtualBox and Parallels executors** use virtual machines to provide dedicated environments. VMs have their own kernel and operating system, providing stronger boundaries than containers when hypervisor and guest configurations are properly managed. In return, booting VMs and maintaining base images consumes more resources. Choose them only when supported by your platform and Runner version, and when the team can patch, update, and manage VM images.

The **Instance executor** and **Docker Autoscaler executor** serve on-demand machine provisioning models. The Instance executor provides a dedicated instance per job; Docker Autoscaler provisions an instance and runs jobs with Docker on it. These models reduce long-lived host sharing, but require provider/autoscaler integration, machine lifecycle handling, cost control, and guaranteed reclamation even when jobs are canceled.

The **Custom executor** lets administrators define their own environment preparation, execution, and cleanup commands. It is an option for specialized infrastructure that built-in executors cannot serve. A Custom executor is not automatically more secure; isolation quality depends entirely on the lifecycle scripts, system permissions, and cleanup mechanisms implemented by the team.

## 8. Isolation Levels and Trust Boundaries

Isolation does not depend solely on the executor name. It also depends on host configuration, process permissions, images, volumes, service accounts, networking, and how Runners are shared.

| Model | Primary Boundary | Risks to Control |
| --- | --- | --- |
| Shell/SSH on a shared host | Host user accounts and permissions | Jobs can read or modify files, processes, and configs accessible to the account. |
| Docker container | Namespaces/cgroups and container config on host kernel | Privileged mode, Docker socket, host mounts, and kernel/runtime vulnerabilities. |
| Kubernetes pod | Pod, namespace, RBAC, and cluster policies | Service account permissions, pod settings, networking, and shared node kernel. |
| Dedicated VM | Guest OS and hypervisor | Hypervisor vulnerabilities, base image hygiene, admin privileges, and VM reclamation. |
| Ephemeral instance | Lifecycle of the instance provisioned for the job | Autoscaler configuration, cloud credentials, leftover data, and failed cleanup. |

Classify workloads by trust level:

- Build and test jobs from protected internal branches can use a hardened shared Runner pool.
- Jobs running code from forks or external contributions require separate Runners, least privilege, and no sensitive secrets.
- Production release jobs require protected Runners, protected refs/environments, and restricted deployment permissions.
- Jobs requiring privileged mode, the Docker socket, or infrastructure access should run in a specialized Runner pool with clear ownership and access controls.

Tags only perform routing. They are not an authorization mechanism and do not guarantee untrusted code cannot reach the host. Combine Runner protection, protected branches/tags, protected environments, project permission limits, secret management, and network policies.

## 9. Choosing an Executor by Scenario

| Requirement | Commonly Suitable Choice | Reason |
| --- | --- | --- |
| Native Windows build requiring PowerShell and host-installed SDKs | Shell on a dedicated Windows Runner | Direct access to native toolchains. |
| Testing Node/Python apps with pinned versions | Docker | Packages runtime and dependencies inside images. |
| Running many container jobs on an existing cluster | Kubernetes | Leverages cluster scheduling and resource policies. |
| Maintaining pipelines for a remote legacy build host | SSH within a trusted scope | Reuses the existing environment, though cleanup must be managed manually. |
| Running jobs requiring a dedicated OS or VM boundary | Supported VM/Instance executor | Gives each job its own guest environment per configuration. |
| Integrating with a specialized build system | Custom executor | Implements custom lifecycle hooks matching specialized infrastructure. |

A practical selection workflow:

1. Identify required operating system, architecture, and mandatory tools.
2. Determine whether tools can be packaged in an image or require host access.
3. Classify the trust level of the code and the permissions the job needs.
4. Choose an executor meeting those requirements with acceptable operational complexity.
5. Create Runner groups and tags that accurately reflect actual capabilities.
6. Test the pipeline on representative jobs; verify environment, cleanup, artifacts, and access permissions.
7. Monitor startup time, runtime, resource usage, and cost to tune further.

## 10. Common Mistakes When Choosing an Executor

- **Declaring `image` while using the Shell executor:** `image` does not create a container on Shell; install tools on the host or route the job to an image-capable Runner.
- **Tag mismatch with Runners:** GitLab cannot find a Runner satisfying all tags; verify tags on both the job and Runner.
- **Selecting the wrong OS:** scripts using PowerShell commands routed to a Linux Runner, or vice versa; separate tags by OS and verify shells.
- **Assuming containers have their own kernels:** containers share the host kernel; assess risks and avoid running untrusted code on poorly controlled shared Runners.
- **Enabling privileged mode for all jobs:** this greatly expands host impact; enable only on specialized Runners when strictly necessary.
- **Leaving workspaces or sensitive data behind:** design cleanup, restrict volumes, and avoid sharing unnecessary host directories.
- **Not setting resource limits:** jobs can exhaust CPU, RAM, or disk; set limits per executor and platform.
- **Sharing Runners across all trust levels:** separate Runner pools by project, environment, and risk level; protect release Runners.

When a job fails before running `script`, inspect Runner logs and environment provisioning errors: image pulls, registry permissions, Kubernetes quotas, SSH connectivity, VM provisioning, or executor errors. When the job starts but commands fail, check the shell, tools, and versions inside the actual environment.

## 11. Practice

Design three representative jobs for a single project:

1. `windows-native-build` running PowerShell and a .NET SDK installed on a Windows host using the Shell executor.
2. `linux-container-test` using the Docker executor with a Linux image containing Python or Node.js.
3. `cluster-integration-test` using the Kubernetes executor with a test image and appropriate resource limits.

Assign distinct tags to each Runner group, declare tags in the jobs, and run the pipeline. Inspect logs to confirm the operating system, shell, tool versions, and executor used. Try changing tags or images to observe how GitLab routes jobs and how the environment affects outcomes.

Next, evaluate the isolation level of each job. Identify which jobs run trusted code, which may run code from merge requests/forks, and which need secrets. Propose dedicated Runner groups, protected settings, least-privilege permissions, and cleanup strategies accordingly. Do not enable privileged mode or expose the Docker socket just to make an example pass.

Finally, document the rationale for each executor choice across four criteria: operating system, tools, isolation level, and operational cost. Explain the trade-offs of migrating a job from Shell to Docker or from Docker to VM/Instance executors.

## References

- [GitLab Docs: Executors](https://docs.gitlab.com/runner/executors/)
- [GitLab Docs: Docker executor](https://docs.gitlab.com/runner/executors/docker/)
- [GitLab Docs: Kubernetes executor](https://docs.gitlab.com/runner/executors/kubernetes/)
- [GitLab Docs: Runner security](https://docs.gitlab.com/runner/security/)
