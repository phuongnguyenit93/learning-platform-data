# The Executor Determines the Job's Execution Environment

This lesson belongs to the **Executors and Isolation** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides you through designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery workflows safely.

When a job is queued, GitLab Runner needs a specific way to prepare the environment and run the commands in `script`. That mechanism is called an **executor**. The executor determines whether the job runs directly on the host machine, inside a container, in Kubernetes, or in an environment provided by a custom system. This choice affects startup time, reproducibility, isolation level, how images and auxiliary services are used, as well as the risks when running untrusted code.

After this lesson, you will be able to:

- Distinguish between GitLab Runner, an executor, a runner tag, and a job's `image`.
- Describe the preparation, execution, and cleanup stages of a job.
- Compare Shell, Docker, and Kubernetes executors by environment, isolation level, and use cases.
- Identify what is shared between jobs and the security boundaries of containers.
- Choose an executor suited to the project's workload type, security requirements, and infrastructure.

## 1. Runners and Executors Have Different Roles

GitLab manages pipelines and schedules jobs. GitLab Runner is the program that picks up jobs from GitLab and orchestrates execution. The executor is the component in the Runner configuration that defines **where a job runs and how its environment is created**.

A Runner can be configured with one executor type. When registering or configuring a Runner, the administrator selects the executor and its corresponding parameters in the `config.toml` configuration. When a job arrives, the Runner uses that configuration to prepare the environment.

Related concepts:

| Component | Role | Example |
|---|---|---|
| GitLab Runner | Picks up jobs, prepares execution, collects results, and reports status back to GitLab. | A Runner installed on a Linux host or deployed in Kubernetes. |
| Executor | Defines the job execution environment and how that environment is created. | `shell`, `docker`, `kubernetes`. |
| Runner tag | Label used by GitLab to select a suitable Runner for a job. | `linux`, `docker`, `gpu`. |
| Job `image` | Selects the container image as the job environment for executors that support images. | `alpine:3.20`, `node:22`. |
| `script` | Commands that the Runner executes inside the job environment. | `npm test`, `./build.sh`. |

A Runner tag is not an executor. For example, a `docker` tag is simply a label assigned to a Runner by an administrator; it does not automatically turn the Runner into a Docker executor. A job with `tags: [docker]` is routed to a Runner carrying that tag. The actual executor is still determined by the Runner's configuration.

Similarly, `image` is not an executor selection. The `image` field requests a container environment on executors that support it, such as Docker or Kubernetes. With the Shell executor, the job runs in a shell on the host machine and the `image` field does not create a new container.

## 2. What Stages Does a Job Go Through?

After the Runner picks up a job, it executes a sequence of steps. Detailed step names can vary by executor, but the general flow consists of:

1. **Prepare:** prepares the execution environment. With Shell, the Runner selects the shell and working directory on the host. With Docker, the Runner creates the container and configures networking and volumes. With Kubernetes, the Runner creates a Pod for the job.
2. **Pre-job:** prepares source code and input data. Depending on configuration, the Runner checks out the repository, restores cache, and downloads artifacts from previous jobs.
3. **Job:** runs the `before_script` and `script` commands in the prepared environment. Commands use the tools, environment variables, and services provided to the job.
4. **Post-job:** uploads artifacts and cache to storage, collects results, and cleans up execution resources.

~~~mermaid
flowchart TD
    A[GitLab schedules job] --> B[Runner picks up job]
    B --> C[Prepare: executor creates environment]
    C --> D[Pre-job: checkout, cache, artifact]
    D --> E[Job: before_script and script]
    E --> F[Post-job: upload artifact/cache]
    F --> G[Cleanup and report status]
~~~

In the Docker executor, pre-job and post-job steps may run in a helper container, while user commands run in the job container. With the Kubernetes executor, the Runner creates a Pod and containers serving the workload. Implementation details differ, but the goal remains providing source code, executing scripts, and saving outputs.

A successful job does not only mean the final command in `script` succeeded. If uploading artifacts or cache during the post-job stage fails, the job can be marked failed even after the build commands have completed. When investigating, review the log from start to finish to identify which stage caused the failure.

## 3. Shell Executor: Running Directly on the Runner Host

The Shell executor runs commands in a configured shell on the machine where GitLab Runner is installed. The job uses the tools and operating system already available on that machine.

~~~yaml
lint_on_host:
  stage: test
  tags:
    - shell-linux
  script:
    - git --version
    - shellcheck --version
    - shellcheck scripts/*.sh
~~~

In the example, the job requires a Runner with the `shell-linux` tag. The actual executor is Shell, as configured by the administrator for that Runner. Commands run directly on the host under the user environment used by the Runner.

**Advantages of the Shell executor:**

- Fast startup because there is no need to create a container or Pod for each job.
- Easy access to tools, devices, or hardware installed on the Runner host.
- Suitable for host administration tasks, work requiring interaction with the host environment, or specialized workloads.

**Limitations and risks:**

- Jobs share the operating system and many resources of the Runner host.
- Leftover files, processes, or configurations from a previous job can affect subsequent jobs if not properly cleaned up.
- A job running untrusted code can read or modify data that the Runner account is permitted to access.
- Ensuring identical compiler, SDK, and dependency versions across runs depends on host management.

The Shell executor typically provides lower isolation than containers or dedicated virtual machines. Do not share a single Shell Runner host across untrusted jobs from multiple teams or projects with different security boundaries. If its use is unavoidable, restrict the Runner account's permissions, separate hosts by trust level, and manage the workspace after each job.

## 4. Docker Executor: Running Jobs in Containers

The Docker executor creates containers to run jobs. The administrator configures the Docker executor on the Runner, while a job can select an image using the `image` field.

~~~yaml
unit_test:
  stage: test
  tags:
    - docker-linux
  image: node:22
  script:
    - node --version
    - npm ci
    - npm test
~~~

The job is routed to a Runner with the `docker-linux` tag. If that Runner uses the Docker executor, the Runner creates a container from the `node:22` image and executes the script inside the container. The tag selects the Runner; `image` selects the container environment supported by the Runner.

The Docker executor can also create additional service containers to provide databases or auxiliary services for the job:

~~~yaml
integration_test:
  stage: test
  tags:
    - docker-linux
  image: node:22
  services:
    - name: postgres:16
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app
    POSTGRES_PASSWORD: test-only-password
    DB_HOST: db
  script:
    - npm ci
    - npm run test:integration
~~~

The example illustrates how to configure a PostgreSQL service for testing. In real projects, use appropriate test credentials and do not reuse production passwords. Service networking and environment variable configuration must match the Runner and executor version in use.

**Advantages of the Docker executor:**

- Job environments are easily reproducible using versioned images.
- Jobs typically run in separate containers, reducing file and process interference between jobs.
- Easy to provide different toolchains without installing everything on the Runner host.
- Supports service containers for integration tests.

**Limitations and risks:**

- Requires Docker Engine or a compatible container runtime along with resources to create containers.
- Images must be pulled from a registry or cached locally; pulling images increases startup time.
- Containers still share the host kernel, so they are not equivalent to virtual machines with their own kernel.
- Volumes, the Docker socket, privileged mode, and shared caches can weaken isolation boundaries.

Using a separate container per job does not automatically guarantee absolute security. You must also examine daemon permissions, network configuration, mounted volumes, and registry access permissions.

## 5. Kubernetes Executor: Running Jobs in Pods

The Kubernetes executor creates a Pod in a cluster to run each job. The Runner connects to the Kubernetes API using its configured identity and permissions, then creates a Pod with the required containers.

~~~yaml
build_in_cluster:
  stage: build
  tags:
    - kubernetes
  image: golang:1.23
  script:
    - go version
    - go test ./...
    - go build -o dist/app ./cmd/app
  artifacts:
    paths:
      - dist/app
~~~

If the job is routed to a Runner using the Kubernetes executor, the `image` field selects the image for the build container inside the Pod. The Pod lifecycle is tied to the job; when the job finishes, the Runner collects results and cleans up resources according to its configuration.

**Advantages of the Kubernetes executor:**

- Leverages Kubernetes scheduling, quotas, and autoscaling capabilities.
- Can provision job environments on demand instead of maintaining a single host that runs all jobs.
- Well suited for container-native workloads and organizations already operating Kubernetes.
- Can enforce cluster policies such as network policies, service accounts, resource limits, and admission control.

**Limitations and risks:**

- Requires managing the cluster, Kubernetes API permissions, namespaces, service accounts, and quotas.
- Jobs may wait for a Pod to be scheduled or for images to be pulled.
- Pod, volume, network, and service account configurations directly impact the isolation level.
- Pods from multiple jobs in the same cluster still depend on cluster and node security configurations.

Containers within the same Pod share certain scopes such as the network namespace and volumes attached to the Pod. Therefore, do not place containers with different trust levels into the same Pod if they do not need to share resources.

## 6. Comparing Executors and Choosing by Workload

| Criterion | Shell | Docker | Kubernetes |
|---|---|---|---|
| Where script runs | Directly on the Runner host | Inside a job container | Inside a container within a Pod |
| `image` field | Does not create an image environment | Selects the job image | Selects the image for the job container |
| Service containers | Not provided via the Docker/Kubernetes services mechanism | Supported | Can configure containers/services in the Pod per executor |
| Isolation between jobs | Low; depends on host account and host configuration | Container separation, but shares the host kernel | Pod separation, but still shares node and cluster |
| Preparation time | Usually low | May need to pull images and create containers | May wait for Pod scheduling and image pulls |
| Suitable workloads | Host tools, specialized hardware, admin tasks | Builds/tests needing packaged, consistent environments | Container-native workloads, scale and orchestration via cluster |
| Operational requirements | Host machine and Runner account | Docker Engine and image/daemon management | Kubernetes cluster and API permissions |

No single executor fits every job. Choose based on:

- **Workload characteristics:** does the job need host tools, specialized hardware, a container image, or cluster scheduling?
- **Code trust level:** does the job come from a protected branch, an internal merge request, or external code?
- **Reproducibility:** how strictly do OS, compiler, and dependency versions need to be pinned?
- **Resources and time:** is container/Pod startup overhead acceptable, and does the job need to run in parallel at large scale?
- **Operational capability:** does the team have the capacity to manage Docker or Kubernetes, update images, and secure the infrastructure?

For example, a small lint job using host tools may fit a dedicated Shell Runner. A Node.js test suite can use a version-pinned Docker image. Many container build jobs on a platform already running Kubernetes can use the Kubernetes executor.

## 7. How Do Executor, Image, Service, and Tag Work Together?

When reading a job definition, distinguish four fields:

~~~yaml
integration_test:
  stage: test
  tags:
    - docker-linux
  image: python:3.12
  services:
    - name: redis:7
      alias: cache
  script:
    - python --version
    - pytest
~~~

- `tags` requests a Runner carrying the `docker-linux` tag.
- That Runner's executor determines how the environment is created. In this assumed example, the Runner uses the Docker executor.
- `image` selects the Python image for the container running the script.
- `services` requests a Redis service to support the job; the job can reach the service via the hostname alias `cache` according to the executor's network configuration.

If the job is sent to a Shell Runner that shares the same tag, the Runner still executes using the Shell executor. `image` and `services` do not automatically switch it to Docker. This can cause the job to run in the wrong environment or lack required services if Runner tags are assigned inconsistently.

Therefore, name tags after the Runner's actual capabilities and policies—for example `docker-linux`, `shell-linux`, `kubernetes`—rather than using one vague shared tag across multiple executor types.

## 8. Isolation Does Not Depend Only on the Executor

The executor heavily influences environment boundaries, but Runner configuration and job permissions are equally important. A container can gain expanded access to the host through mounted volumes or sockets. A Pod can access cluster resources if its service account has overly broad permissions.

### Points to Check

| Component | Risk | Control Measure |
|---|---|---|
| Shell Runner account | Job can read or modify files the account is permitted to access. | Use a dedicated least-privilege account, a dedicated host, and clean up the workspace. |
| Docker privileged mode | Container has elevated privileges on the host; isolation boundaries drop significantly. | Disable `privileged` unless genuinely required; isolate dedicated Runners when workloads need it. |
| Docker socket mount | Job can control the host Docker daemon and spawn containers with broad privileges. | Avoid mounting the socket into untrusted jobs; restrict Runners and access rights. |
| Shared volumes | Job can read or write data from other jobs or the host. | Mount only necessary paths; avoid sharing sensitive directories. |
| Kubernetes service account | Job can call the Kubernetes API with the service account's permissions. | Use a dedicated least-privilege service account and disable API access when unneeded. |
| Network and services | Job can reach internal services or data beyond its required scope. | Restrict networks, namespaces, ingress/egress, and secrets provided to the Pod. |
| Cache and artifacts | Data may contain code or sensitive information reused across jobs. | Separate keys/scopes, access permissions, and retention periods; never store secrets in artifacts or caches. |

### Untrusted Jobs Need Separate Runners

Merge requests from forks or code submitted by external contributors can modify `.gitlab-ci.yml` and scripts. If such a job runs on a Runner with access to internal networks, the Docker socket, production secrets, or shared directories, malicious code can exploit the Runner's privileges.

For untrusted code:

- Use dedicated Runners or Runners configured without access to sensitive resources.
- Do not expose protected variables or deploy credentials to untrusted pipelines.
- Disable privileged mode and unnecessary volume mounts.
- Restrict network access, Kubernetes permissions, and registry access.
- Configure protected Runners so they only accept jobs from protected refs when workloads require elevated permissions.

Never treat a container or Pod as an absolute security boundary. The effective boundary also depends on the kernel, daemon, node, account permissions, network configuration, and how secrets are supplied.

## 9. Process for Selecting and Verifying an Executor

When onboarding a new workload to GitLab CI/CD:

1. **Describe job requirements:** identify the required OS, tools, image, hardware, services, and resources.
2. **Determine trust level:** classify the job by code origin and required access permissions.
3. **Select the executor:** use Shell for tasks requiring the host, Docker for isolated container environments, Kubernetes for cluster-orchestrated workloads; consider other executors if infrastructure requires them.
4. **Configure the Runner:** set the appropriate executor, permissions, concurrency, network, and volumes. Only authorized administrators should modify this configuration.
5. **Assign meaningful tags:** ensure jobs are picked up only by Runners with the right capabilities and policies.
6. **Declare `image`/`services`:** use these fields only when supported by the executor and pick explicitly versioned images.
7. **Verify the lifecycle:** inspect prepare, checkout, cache/artifact, script, and cleanup logs; confirm no unexpected data remains afterward.
8. **Verify boundaries:** confirm the job cannot access secrets, sockets, volumes, namespaces, or networks outside its required scope.

If a job remains in the `pending` state, verify that a Runner is online, has matching tags, and is permitted to pick up the job. If the job runs but misses commands or dependencies, verify the actual executor and image used. If the job works on a local machine but fails on a Runner, compare the OS, shell, image, tool versions, file permissions, and environment variables.

## 10. Self-Check

**Scenario 1:** A job declares `tags: [docker-linux]` and `image: node:22`. Can you conclude its executor is definitely Docker?

Answer: No. A tag only routes the job to a Runner with the matching tag. The executor is determined by the Runner's configuration. If the Runner carrying that tag uses the Shell executor, the `image` field does not create a Node.js container.

**Scenario 2:** Why is the Shell executor risky when running multiple jobs with different trust levels on a single host?

Answer: Jobs run directly on the host and use the Runner's account. A job can access files, processes, or resources that the account is permitted to use; leftover data can also affect subsequent jobs.

**Scenario 3:** The Docker executor creates a separate container for each job. Does that mean the container has its own kernel?

Answer: No. Containers share the host kernel. Separate containers isolate environments and filesystems per configuration, but are not equivalent to virtual machines with dedicated kernels.

**Scenario 4:** A job needs PostgreSQL for integration testing. With the Docker executor, which field is typically used to declare the service?

Answer: `services`. The Runner creates a service container and connects it to the job according to network configuration; the job uses the hostname alias to connect.

**Scenario 5:** Can a job in the Kubernetes executor access the cluster API simply because it runs inside a Pod?

Answer: Not necessarily. Access depends on the service account, mounted token, and Kubernetes permission configuration. Use least privilege and disable API access when unnecessary.

Once you understand that the executor defines how a Runner creates the execution environment, you can choose the right place to run each job and evaluate risks from host, container, Pod, network, and secret permissions. This forms the foundation for building pipelines with consistent environments that are easy to operate and matched to the source code's trust level.
