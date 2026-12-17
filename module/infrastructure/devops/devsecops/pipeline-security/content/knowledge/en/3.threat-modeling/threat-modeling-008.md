# Risk of Runner Compromise and Cross-Job Persistence

In `DEVSECOPS_PIPELINE_SECURITY`, the runner is where build, test, scan, and deploy commands actually execute. Because runners process potentially untrusted source code, dependencies, and scripts, the runner must be treated as an independent security boundary. If a job gains control over the host or agent, malicious code can persist after the job completes and affect subsequent jobs.

**Cross-job persistence** occurs when state left behind by one job continues to influence another job. That state can be background processes, services, scheduled tasks, executables, configuration changes, credentials, workspaces, caches, images, or the configuration of the runner agent itself. The risk is especially severe when runners are shared across multiple repositories, multiple teams, or both untrusted jobs and jobs holding release permissions.

The threat model must answer three questions: which jobs can alter runner state; what state persists after a job finishes; and how to prove the next job starts in a clean environment at the right trust level.

## 1. Scope and assets to protect

Evaluating a runner is not limited to a container or working directory. Scope must include the host, operating system, agent, execution environment, network, and any state shared between runs.

| Asset | Components or state | Impact if compromised or modified |
|---|---|---|
| Runner host | Virtual machine, physical machine, Kubernetes node, or host running the agent | Attackers can control subsequent jobs, read local data, or use host network permissions. |
| Runner agent | Agent service, registration config, installation directory, and update mechanism | Spoofing jobs, accepting unexpected work, tampering with execution, or stealing registration info. |
| Workspace | Checkout directory, temporary directories, outputs, and config files | Code, scripts, or files left by a prior job are executed or read by a subsequent job. |
| Caches and toolchains | Package caches, compilers, plugins, image caches, libraries, and shared tools | Dependencies or tools are substituted, causing later builds to produce wrong artifacts or run unexpected code. |
| Processes and system configuration | Background processes, services, scheduled tasks, startup scripts, user profiles, and env vars | Malicious code keeps running after the job or restarts whenever the runner picks up new work. |
| Identities and credentials | Tokens, SSH keys, cloud credentials, registry logins, agent tokens, and temporary secrets | Stolen permissions can be used from another job or outside the pipeline. |
| Network and adjacent resources | Network interfaces, routes, DNS, sockets, metadata services, and attached volumes | The runner becomes a pivot point to internal systems or another tenant's resources. |
| Operational evidence | Agent logs, host logs, audit events, image digests, and job assignment history | Hard to determine compromise timing, affected job scope, and artifact trustworthiness. |

Owners must be identified for runner pools, base images, agent configurations, caches, networks, and credentials. If components are managed by multiple teams, the model must clearly specify who is responsible for verifying a clean state before assigning jobs.

## 2. Actors and conditions leading to compromise

Actors can be submitters of malicious pull requests, compromised repository accounts, dependency or action maintainers, users with workflow edit permissions, or a malicious process already present on the host. Not every scenario begins with an OS vulnerability: a legitimate job processing untrusted inputs with overly broad host permissions can also lead to runner compromise.

Conditions that increase risk include:

- Running code from pull requests or forks on stateful runners shared with release jobs.
- Running jobs with host administrative privileges, privileged containers, access to Docker/container sockets, or sensitive host directory mounts.
- Using long-lived runners without recreating hosts, cleaning workspaces, and controlling processes after every job.
- Sharing runner pools across repositories or teams of differing trust levels.
- Restoring caches written by low-trust jobs into higher-privilege jobs.
- Storing long-lived tokens or credentials on the host, in user profiles, config files, or agent directories.
- Allowing runners broad internal network access, cloud metadata service access, or unneeded administrative endpoints.
- Failing to control who can register runners, change labels, swap images, or alter runner group configurations.
- Lacking host logs and integrity checks so unauthorized changes go undetected.

Specifically, runner labels such as `trusted`, `release`, or `production` are merely routing metadata if the platform does not bind them to authorization policies. Do not treat a label as proof that a host is clean or that a job is permitted to use that runner.

## 3. Attack flow and persistence model

The diagram depicts a typical chain: a low-trust job runs on a shared runner, alters host state or shared data; a higher-privilege job inherits that state and creates impact on artifacts or target systems.

```mermaid
flowchart TD
    Source[Untrusted pull request or dependency] --> JobA[Job A runs on runner]
    JobA --> Host[Shared host, agent, and workspace]
    Host --> Persist[State remaining after job finishes]
    Persist --> JobB[Job B assigned afterward]
    JobB --> Cred[Job B credentials or privileges]
    Cred --> Artifact[Artifact or release action]
    Artifact --> Target[Registry or target systems]
    Host -.-> Evidence[Host logs and audit evidence]
    JobB -.-> Evidence
```

Control points lie between Job A and runner state, between runner state and Job B, and between Job B and target systems. Checking only Job A's exit code does not prove the host is clean. Deleting only the workspace also does not prove the agent, processes, system configuration, or caches have returned to a trusted state.

## 4. Common forms of persistence

| Persistence form | Examples of leftover state | How it affects subsequent jobs | Controls to consider |
|---|---|---|---|
| Workspaces and temp directories | Scripts, config files, binaries, symlinks, or old outputs | Next job reads or executes unintended files; stale files may be mistaken for new outputs. | Dedicated per-job workspace; secure deletion; ownership and path checks; ideally destroy environment after job. |
| Background processes | Processes or child processes not terminating with the job | Processes continue observing files, env vars, or communicating over the network. | Per-job process monitoring; terminate entire process tree; use independent VM/container lifecycles and destroy host on completion. |
| Services and autostart mechanisms | Services, scheduled tasks, cron, startup items, or profile hooks | Code runs again when the agent starts or when the runner picks up a new job. | Restricted host permissions; config change monitoring; immutable images; rebuild host from verified image. |
| Toolchains and package caches | Altered compilers, plugins, package caches, executables, or build configs | Later builds load or execute modified content. | Trust-domain caches; digest and source checks; forbid untrusted jobs from writing caches consumed by trusted release jobs. |
| Containers and image caches | Local images, layers, volumes, running containers, or runtime configs | Next job uses modified images/volumes or old containers retain host privileges. | Destroy containers and volumes per job; reference images by digest; avoid host sockets and privileged mode; rebuild nodes. |
| Credentials and profiles | Tokens, SSH keys, cloud configs, registry logins, or credential helpers | Subsequent jobs or background processes use higher-privilege credentials. | Short-lived credentials; issued per job; never write to shared disk; revoke after use; inspect access logs. |
| Agent configuration | Runner registration, hooks, plugins, binaries, or agent config files | New jobs are received or executed through a tampered agent. | Tight registration management; verify agent binaries and images; update from trusted sources; re-register on host rebuild. |

Some forms of persistence can result from normal operations, such as compiler caches or downloaded packages. What matters is identifying who has write access, who has read access, how content is verified, and which trust domain is allowed to reuse it. A cache is not trustworthy data merely because it resides inside the CI system.

## 5. Threat scenarios

### Scenario A: untrusted job leaves state on a long-lived runner

A self-hosted runner is used for both pull requests and release jobs. A pull request job runs scripts from an unreviewed branch. Because the runner is not destroyed after the job, state on the host or in shared directories can continue affecting subsequent jobs. If the next job has publish or deploy permissions, the blast radius extends far beyond the initial repository.

The model must determine whether the pull request job can write to shared workspaces, spawn persistent processes, alter host configurations, or access agent credentials. The priority control is never scheduling untrusted jobs and privileged jobs in the same execution domain. Use ephemeral runners for untrusted jobs and dedicated runners for releases; if long-lived runners are unavoidable, separate hosts/pools and implement mechanisms to rebuild and verify state before accepting jobs.

### Scenario B: cache moves from low-trust domain to release domain

A pull request build job writes package caches or tool caches. A subsequent release job restores that cache to save time. If the cache can contain modified content, the release job may use tools or dependencies from the wrong source.

Caches must be partitioned by repository, branch, and trust level. Do not allow untrusted jobs to write to caches read by trusted release jobs. For mandatory shared caches, verify contents by digest, source, and policy; skip caches in release jobs if integrity cannot be proven. A cache miss is usually safer than reusing unverified-origin data.

### Scenario C: runner has overly broad host privileges

A job building containers is granted access to the container engine socket or runs containers in privileged mode. In that case, the boundary between container and host may no longer be strong enough to protect the host. If the job processes untrusted code, an attacker can attempt to affect the host or host-mounted resources.

Evaluate actual privileges of the container runtime, volume mounts, capabilities, user namespaces, and networks. Prefer builders that do not require broad host privileges, sandboxes, or dedicated VMs per job. Never grant the container engine socket, host filesystem, or administrative rights merely because a build script asks for them; any exception needs an explicit owner and scope.

### Scenario D: credentials persist after a job

A runner logs in to a registry or cloud using credentials saved in a user profile or config file on disk. The job ends, yet credentials remain, allowing leftover processes or later jobs to read them again. Credentials can be used beyond their original window and purpose.

Prefer federated identities and short-lived tokens issued per job. Avoid storing credentials in base images or shared directories. Afterward, revoke or let credentials expire; also inspect authentication logs to detect usage outside expected windows. If a runner shows signs of compromise, treat every credential ever present on the host during the suspected window as compromised.

### Scenario E: runner agent or image is modified

A runner image or agent binary is updated outside change management. Subsequent jobs still get orchestrated normally yet execute on a platform no longer matching the approved state. Consequently, repository-level controls alone will not detect this change.

Manage runner images like a release component: build from controlled sources, scan and sign or record digests, approve versions, roll out in groups, and retain history. Agents must update from official sources with integrity checks and restricted installation rights. Runner configuration changes must emit audit events and be reconciled against baseline configurations.

## 6. Risk analysis using STRIDE

| Category | Manifestation on runner | Assessment questions |
|---|---|---|
| Spoofing | Fake agent or runner registration, job running under wrong identity, or spoofed runner metadata. | How does the system authenticate runners and bind identities to pools/repositories? |
| Tampering | Workspaces, toolchains, images, caches, agents, or host configs altered. | What state is verified before and after jobs? Can it be verified by digest or baseline image? |
| Repudiation | Unable to identify which job made changes or which runner executed. | Do logs link run ID, runner ID, host identity, commit, and artifact? |
| Information disclosure | Subsequent job reads leftover credentials or data from prior job. | Do credentials persist across jobs? Do workspaces, disks, and logs hold sensitive data? |
| Denial of service | Persistent processes, workload overload, or configs stopping agent from taking jobs. | Are resource limits, watchdogs, health checks, and pool eviction mechanisms in place? |
| Elevation of privilege | Low-trust job impacts host, agent, or credentials of high-privilege jobs. | What host permissions does the job hold? Do container/VM boundaries truly isolate? |

A persistence scenario commonly involves Tampering, Information disclosure, and Elevation of privilege simultaneously. Describe the concrete path from the first job to the subsequent job's privileges or data rather than recording only a single risk label.

## 7. Runner design and job lifecycle controls

### Prefer ephemeral single-use runners

For jobs processing pull requests, forks, or unreviewed code, prefer provisioning a fresh execution environment and destroying it once the job ends. A strong model spins up a VM or sandbox from a verified image, grants minimal identity for a single job, collects required logs, and then destroys the entire instance and ephemeral disk. Merely starting a new container on a shared host is not equivalent to destroying the host: containers may share the kernel, runtime, volumes, networks, or sockets with the host machine.

If the platform uses autoscaling runner pools, verify that every instance is genuinely created fresh, does not reuse disks or volumes with uncontrolled state, and manages registration credentials properly across their lifecycle. Runners should enter the pool only after passing health and image checks.

### Separate by trust tier and duty

Create distinct pools for untrusted jobs, trusted builds, publishing, and deployment. Do not rely solely on workflow-declared labels to separate privileges. Pool access rights must be configured on the runner/orchestrator administration side, bound to repository, organization, environment, and event type. Runners with network routes to production must accept only jobs requiring those routes.

Separating runners by duty reduces blast radius: build runners do not need production credentials; deploy runners do not need to run pull request build scripts; code scanning runners do not need registry write rights. If a special requirement necessitates sharing hosts, prove that user, namespace, kernel, disk, credential, and network boundaries match the risk level.

### Cleanup and state restoration

For long-lived runners, enforce a post-job teardown procedure covering process tree termination, workspace and temp directory deletion, credential revocation, container/volume removal, cache verification, and returning the host to a baseline configuration. However, cleanup scripts running inside the same host can be disabled if the host is already compromised. For jobs with untrusted inputs or high privileges, rebuilding from a clean trusted image is stronger than relying on cleanup.

If reusing runners is unavoidable, define which states are permitted to persist, who can write them, and how they are verified. Caches may be reused only when partitioned and source-verified; workspaces must not be shared across jobs of different trust domains; credentials must not be stored persistently; host configurations must undergo integrity monitoring.

### Restrict host privileges and network paths

- Run agents under non-administrative accounts where duties allow; restrict software installation and system configuration modification rights.
- Avoid privileged containers, host PID/network namespaces, broad hostPath mounts, and container socket access.
- Allow outbound access only to source control, registries, required services, and approved management endpoints; block access to metadata services or internal networks when unneeded.
- Segment runner networks and identities by repository, tenant, and environment; do not share network credentials across all jobs.
- Limit runner ability to reach the control plane, hypervisor, management services, or other runners' data.
- Enforce limits on CPU, memory, disk space, job duration, and process counts to reduce denial-of-service risks.

## 8. Controlling caches, artifacts, and credentials across jobs

Caches, artifacts, and credentials are three flows frequently confused when evaluating cross-job state. They need separate policies:

| Flow | Trust rules |
|---|---|
| Cache | Partition by source and trust level; restrict write permissions; verify digests or skip cache in releases if origin is unclear. |
| Artifact | Transfer through controlled artifact stores; identify by digest; verify repository, commit, workflow, run ID, and provenance before publish/deploy. |
| Credential | Issue per job via short-lived identities; never store in caches, workspaces, or images; revoke after use and log issuance events. |
| Logs and reports | Collect to centralized systems; mask secrets; bind run ID and runner identity; prevent later jobs from modifying earlier jobs' evidence. |

Do not use caches as a delivery channel for release artifacts. Artifacts require dedicated identifiers and provenance evidence. Nor should secrets be passed via outputs or files between jobs; let the orchestrator or identity provider issue credentials to authorized jobs when needed.

## 9. Detection, investigation, and response

### Signals to monitor

- Processes, services, scheduled tasks, or startup configurations appearing outside the runner baseline.
- Runner agent binaries, registrations, plugins, labels, or configs changing without approved requests.
- Workspaces or caches modified by the wrong identity/job; anomalous cache hits across trust domains.
- Credentials used after a job ends, from a different runner, or outside expected network scopes.
- Runners connecting to internal endpoints, metadata services, or addresses outside allowlists.
- Images, toolchains, or package digests mismatching approved versions.
- Jobs exhibiting anomalous runtimes, process trees, network egress, or file access patterns.

Logs must correlate runner ID, host identity, job/run ID, repository, commit, workflow, image digest, credential issuance times, artifact digests, and runner admin events. Collect host logs independently of the job workspace so a compromised job cannot easily erase evidence. Synchronize clocks across runners, orchestrators, and target systems to support investigations.

### Response procedure

1. **Isolate the runner.** Stop accepting new jobs and remove the runner from the pool; preserve required evidence per incident response procedures.
2. **Block credentials.** Revoke registration tokens, cloud tokens, SSH keys, registry credentials, and any secrets potentially present on the host during the suspected window.
3. **Determine scope.** Trace jobs that ran on the host, affected repositories and tenants, shared caches/workspaces, generated artifacts, and deployed environments.
4. **Preserve evidence.** Collect agent, host, network, and audit logs, image/config baselines, job metadata, and artifact digests. Do not rely on the suspected compromised workspace as the sole evidence source.
5. **Rebuild the runner.** Destroy at-risk hosts/disks and provision fresh runners from verified images. Return to the pool only after checking identity, config, network, and agent.
6. **Evaluate artifacts and target systems.** Verify or revoke artifacts with suspect build origins; check deployments during the affected window and roll back per operational procedures.
7. **Remediate root cause.** Adjust pools, permissions, caches, secrets, and partitioning policies; verify with testing before re-enabling privileged work.

Deleting suspicious files or restarting the agent is insufficient to declare a runner clean. If host state cannot be proven, treat the runner as untrusted and rebuild it. Response scope must also account for every job that ran after the runner may have been compromised.

## 10. Example ephemeral runner lifecycle

The pseudocode below illustrates orchestration-level control steps. Command names and syntax must be adapted to the actual CI/CD platform.

```text
on_job_requested(job):
    trust_tier = classify(job.repository, job.event, job.ref, job.environment)
    runner_image = approved_image_for(trust_tier)

    runner = create_fresh_runner(
        image_digest=runner_image.digest,
        network_policy=network_policy_for(trust_tier),
        identity=short_lived_identity_for(job),
        single_job=true
    )

    verify_runner_identity_and_health(runner)
    assign_exactly_one_job(runner, job)
    collect_logs_and_artifact_metadata(job, runner)
    revoke_job_credentials(job)
    destroy_runner_and_ephemeral_storage(runner)
    record_destruction_and_job_result(job, runner)
```

The key point is classifying trust tiers and selecting images/policies on the governed orchestration side. Do not let a pull request workflow self-declare that it needs a production runner. Short-lived identities must bind to the job and required scope; the runner is destroyed along with ephemeral storage once evidence is collected.

## 11. Runner threat model checklist

- [ ] Enumerated runner hosts, agents, workspaces, caches, toolchains, container runtimes, credentials, and networks.
- [ ] Identified which jobs/repositories can write to shared state and which can read it back.
- [ ] Untrusted jobs never run in the same execution domain as publish or deploy jobs.
- [ ] Ephemeral runners are created from verified images and destroyed with ephemeral disks post-job.
- [ ] Long-lived runners have baselines, integrity monitoring, restricted host privileges, and rebuild procedures.
- [ ] Processes, services, containers, volumes, and workspaces are controlled across the job lifecycle.
- [ ] Caches are partitioned by source/trust tier and do not pass unverified data into privileged jobs.
- [ ] Credentials are short-lived, per-job, never stored in workspaces/caches/images, and revoked after use.
- [ ] Runners hold no network, container, or host permissions broader than actually required.
- [ ] Agents, images, registrations, and runner configs are managed, verified, and audited.
- [ ] Logs link host identity, runner ID, job/run ID, commit, credential events, and artifact digests.
- [ ] Procedures exist to isolate runners, revoke credentials, verify artifacts, and rebuild environments after an incident.

The runner threat model must be updated whenever changing runner types, cache usage, container runtimes, host permissions, networks, or cross-repository sharing policies. Only when state from a prior job cannot silently influence a subsequent job—and verification evidence proves this—is a runner qualified to serve higher-trust workloads.
