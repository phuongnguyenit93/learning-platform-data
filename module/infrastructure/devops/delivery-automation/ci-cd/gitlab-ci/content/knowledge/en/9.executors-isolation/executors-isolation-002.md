# The Shell Executor and Consequences of Sharing a Host

## Objectives

After this lesson, you will be able to describe how GitLab Runner uses the Shell executor to run jobs directly on the host machine, identify which resources a job can access, and assess the risks when multiple projects share a single host. You will also know when the Shell executor is appropriate and how to limit blast radius using accounts, runners, access permissions, and pipeline policies.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines using `.gitlab-ci.yml`. The executor determines the environment a runner uses to run job scripts. Choosing an executor directly affects isolation level, build reproducibility, execution speed, and host operational responsibilities.

## How Does the Shell Executor Work?

With the Shell executor, GitLab Runner picks up a job from GitLab and executes the `script` commands directly using a configured shell on the machine where the runner is installed. The runner does not create a separate container or virtual machine for each job. Commands run under the operating system account used by the GitLab Runner service.

On Linux, the default service account is typically `gitlab-runner`; on Windows, jobs run under the account configured for the runner service. This account determines which files, programs, or host resources a job can read, write, execute, or access.

For example, the following job uses the Shell executor to run commands on the host:

```yaml
stages:
  - verify

host_check:
  stage: verify
  tags:
    - shell-linux
  script:
    - whoami
    - uname -a
    - node --version
    - npm ci
    - npm test
```

In this example, `whoami` prints the execution account, `uname -a` displays operating system information, and `node --version` checks the tool available on the host. The `npm` commands use the Node.js installation on the host. The job does not receive an isolated Node.js image as it would with the Docker executor.

Basic execution flow:

```mermaid
flowchart TD
    A[GitLab creates job] --> B[Runner picks up job]
    B --> C[Shell executor generates script]
    C --> D[Shell runs script on host]
    D --> E[Job uses runner account permissions]
    E --> F[Logs and status sent back to GitLab]
```

The Shell executor is suitable for simple tasks that require direct OS access or deploying onto the same machine where the runner is installed. Initial setup is relatively lightweight and does not require a container runtime service. In exchange, the runner manages the execution environment on the host and provides lower isolation than executors that create containers or virtual machines.

## A Separate Workspace Does Not Mean Security Isolation

GitLab Runner typically creates working directories per job and project. This helps organize source code, build outputs, and logs across runs. However, a separate working directory does not turn a job into an isolated security environment.

Because jobs run directly on the same operating system and under the runner service account, a job can access every resource that account is permitted to access. If multiple jobs share the same runner account, they share the same OS-level permission scope even though their build directories differ.

For example, if the runner account has read access to `/opt/deploy/config.yml`, then any job script running under that account can read that file. If the account has write access to a shared directory, a job can modify content that another job uses later.

The Shell executor does not automatically create filesystem, process, network, or kernel boundaries between jobs. Those boundaries must be engineered through OS permissions, host configuration, firewalls, separate accounts, or another isolation mechanism.

## Consequences When Multiple Projects Share a Host

When multiple projects or user groups share a Shell runner, jobs share a single host and usually run under the same service account. This introduces several consequences to account for:

| Shared Resource | Possible Consequence |
| --- | --- |
| Filesystem | Jobs can read or modify other files the runner account can access; data outside the workspace may persist after the job. |
| Process | Jobs can view or affect processes the runner account has permission to manage, such as stopping processes or consuming resources. |
| Network | Jobs can connect to services reachable from the host, including internal endpoints or management services if the network permits. |
| Tools and dependencies | Jobs use the compiler, runtime, package manager, and library versions installed on the host; environment changes can affect subsequent jobs. |
| Cache and temp directories | Multiple jobs may share caches or storage per configuration; stale data or broad permissions can cause conflicts or data leaks. |
| CPU, RAM, and disk | Concurrent jobs compete for resources, slowing builds, exhausting disk space, or impacting other services on the host. |
| Secrets and credentials | If the runner account can read keys or environment variables stored on the host, multiple jobs can reach them. |

The runner may create distinct build directories per job, but those paths must not be treated as a security boundary. Workspace cleanup depends on the Git strategy and runner configuration; changes elsewhere on the host, background processes, globally installed packages, or data in shared directories can persist.

For instance, a job running `npm install -g` can alter a global package if the runner account has write access to the installation path. A later job may pick up the new package version and produce different results. Likewise, a script writing to a shared temp directory with a fixed filename can overwrite data from a concurrently running job.

## Risks of Running Untrusted Code

CI jobs execute code supplied by the repository. If a Shell runner is shared across multiple projects, code in one project runs with the runner account's permissions on the host. A pipeline from an untrusted branch or merge request can read files accessible to the runner account, modify shared data, or call internal services reachable from the host.

Therefore, do not share a broadly privileged Shell runner between trusted source code and external code. In particular, never use a runner holding production deployment credentials to run jobs from forks or untrusted merge requests.

Before allowing jobs to run on a Shell runner, determine:

- Who has permission to trigger pipelines or push changes to the refs served by the runner?
- Which files, environment variables, SSH keys, or credentials on the host can the job read?
- Does the runner account have `sudo` access, write permissions to system directories, or permission to control services?
- Can the host connect to production, internal databases, or administrative systems?
- Do multiple projects share the same runner and the same service account?

The broader the runner account's privileges, the greater the blast radius of a malicious or compromised job.

## Safe Operational Practices

### Separate Runners by Trust Level

Prefer dedicated runners for projects or project groups with the same trust level. Separate runners serving regular builds from runners authorized for production deployment. Do not use a shared Shell runner for both public source code and tasks with access to sensitive systems.

Use tags to route jobs to the right runner—for example `shell-build` for host builds and `shell-deploy-prod` for deployment jobs. Tags are only a runner selection mechanism; combine them with runner scope, project permissions, protected runners, and branch/tag protection rules.

```yaml
build_on_shell:
  stage: build
  tags:
    - shell-build
  script:
    - ./ci/build.sh

deploy_production:
  stage: deploy
  tags:
    - shell-deploy-prod
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./ci/deploy-production.sh
```

This example illustrates routing. To protect production, you also need to configure protected branches/tags, runner usage permissions, and protected environments according to project policy. A branch condition in `rules` does not create a security boundary on its own.

### Restrict Service Account Permissions

Run GitLab Runner under a dedicated account rather than a host administrator account. Grant read/write permissions only to build directories, cache directories, and paths the job genuinely requires. Avoid granting unrestricted `sudo` or permission to modify runner configuration to ordinary jobs.

If a job needs a privileged operation, isolate that operation into a separately controlled workflow. Do not grant host admin privileges to an entire job just because one deployment step needs elevated permissions.

### Limit Resources and Network Connectivity

Place runners on dedicated CI machines whenever possible. Use firewalls to restrict outbound connections to required services, preventing runners from broadly accessing internal networks. Monitor disk space, CPU, RAM, and concurrent job count; set `concurrency` appropriate to host capacity.

For jobs that must write to a shared directory, use separate paths per project or pipeline ID, apply least-privilege permissions, and clean up data per policy. Avoid fixed filenames in temporary directories for jobs running in parallel.

### Manage Secrets and Sensitive Data

Never store SSH private keys, tokens, or passwords directly in the repository or in host files readable by all jobs. Use CI/CD variables or an integrated secret manager with appropriate access controls. Mark sensitive variables as masked/hidden where supported, use `protected` for protected refs, and supply secrets only to jobs that actually need them.

Even when a secret is injected into a single job, other jobs running under the same OS account may still have access to its processes or files if the host and OS permissions do not isolate them. Secret management must therefore go hand in hand with runner separation and OS privilege reduction.

### Clean Up and Maintain the Environment

Keep the GitLab Runner version, operating system, and build tools updated. Use reproducible installation configurations, record compiler/runtime versions, and periodically inspect build, cache, log, and temp directories. When jobs install or modify tools on the host, enforce a change management process to prevent unexpected side effects.

## When Should You Use the Shell Executor?

| Situation | Suitability | Reason |
| --- | --- | --- |
| Simple builds on a dedicated CI host running only trusted code | Suitable | Compact setup and direct use of host tools. |
| Deploying onto the same host where the runner is installed | Can be suitable | Job needs direct access to services or files on the host; deployment permissions must be restricted. |
| Multiple unrelated projects or mixed trust levels sharing one runner | High risk | Jobs share the host account and resources, making security boundaries hard to enforce. |
| Running code from forks or external merge requests | Unsuitable on broadly privileged runners | Untrusted code can access resources permitted to the runner account. |
| Need clean, reproducible, per-job isolated environments | Consider other executors | Containers or VMs can provide clearer boundaries and reproducible environments when properly configured. |

The Docker executor typically creates container environments for jobs; the Kubernetes executor runs jobs in pods; VM-based executors can provide stronger boundaries depending on configuration. However, containers and VMs also require secure configuration, patching, and privilege restrictions. Changing executors does not automatically solve every risk if secrets, volumes, or broad permissions are still shared.

## Hands-On Exercises

1. Set up a Shell runner on a test machine and identify the OS account used by the runner service.
2. Create a job that prints `whoami`, the current working directory, and the version of a tool installed on the host.
3. Create two jobs running on the same runner; observe that they share the same OS environment and assess the impact when both write to the same temporary directory.
4. Inspect tags, runner scope, the option to pick up untagged jobs, and the service account permissions.
5. Create a dedicated runner for a test deployment job; use tags and protected refs to restrict which jobs can be routed to it.
6. Inspect logs, cache, workspace, and temporary files after the job finishes; identify which data is cleaned up and which data remains on the host.

Upon completion, you will be able to decide whether the Shell executor fits a workload and explain the consequences of multiple projects sharing a host. The key control points are the OS account, host resources, allowed source code, and permissions carried by the runner.
