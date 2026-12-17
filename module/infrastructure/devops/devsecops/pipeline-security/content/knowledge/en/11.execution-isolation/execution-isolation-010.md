# Limits of Sandboxes When Secrets or Broad Write Permissions Are Still Granted

A sandbox restricts which resources a process or job can access. In CI/CD, sandboxes can isolate pull request code, tests, builds, or third-party tools from the runner host and other workloads. However, a sandbox does not make running code trustworthy. If a job is still granted secrets, tokens with broad write permissions, cloud access, or outbound network paths, malicious code can exploit those exact legitimate permissions from inside the isolated region.

Within **DEVSECOPS_PIPELINE_SECURITY**, sandboxes must be viewed as a containment layer inside a defense-in-depth architecture. Their effectiveness depends on resources passed into the sandbox, process privileges, shared mounts and sockets, network policies, output handling, and runner isolation levels. A tight sandbox can still leak any secret the process is permitted to read; a secretless sandbox can still inflict damage if granted repository or registry write tokens. Therefore, execution isolation must pair with least privilege, trust-tiered job separation, and verification of all outputs before use in privileged steps.

## 1. What Does a Sandbox Protect?

A sandbox is an execution environment configured to constrain a process's ability to access resources. Depending on technology, it may use namespaces, control groups, seccomp, OS policies, containers, virtual machines, or microVMs. In pipelines, common goals include:

- Limiting process visibility into host filesystems and processes.
- Capping CPU, memory, process count, and execution time.
- Restricting OS permissions and permitted syscalls.
- Separating workspaces and state across jobs.
- Restricting communication with networks or internal services.
- Reducing the chance one job affects other jobs or shared runners.

Sandboxes reduce risks of runner persistence, accidental access to another job's files, abuse of host rights, or exploiting certain execution-environment escapes. Protection levels depend on implementation. Standard containers still share the host kernel; VMs or microVMs establish a different boundary yet still require proper configuration, patching, and monitoring.

What a sandbox does not do is decide which code is permitted to read secrets, call APIs, or push to registries. Those powers come from the credentials, mounts, network routes, identity tokens, and policies that the pipeline supplies to the job.

## 2. Why Sandboxes Do Not Replace Least Privilege

Consider a job executing pull request code inside an isolated container. The container cannot see the host filesystem, yet the workflow passed a repository write token into an environment variable. Code inside the container can read that token and invoke legitimate APIs to modify branches, cut releases, or alter workflows. No container escape is needed to abuse that privilege.

Similarly, a job sandboxed at the process and filesystem layers can still read secrets mounted into its workspace, reach metadata endpoints, or exfiltrate data to the Internet if network egress is open. A sandbox only bounds access paths per configuration; it cannot protect secrets from the very process allowed to read those secrets.

| Job Configuration | What the Sandbox Reduces | Residual Risk When Job Holds Privileges |
|---|---|---|
| Isolated container with repository write token | Reduces host and cross-process access | Malicious code uses token via API to alter repositories or releases |
| Sandbox with secret in environment | Reduces access to filesystem outside sandbox | Process reads environment and exfiltrates secret over network or outputs |
| Sandbox with mounted secret file | Restricts the rest of the filesystem | Processes with mount read access still read the secret |
| Sandbox with registry write access | Reduces impact on host | Malicious code publishes unauthorized packages or images |
| Sandbox with OIDC permissions | Reduces host access | Code in job requests tokens and attempts credential exchange |
| Sandbox with broad network egress | Restricts other processes or syscalls | Data can still leave via HTTPS, DNS, or permitted endpoints |
| Sandbox sharing writable cache or workspace | Isolates processes during job run | Output data can taint subsequent runs |

Core principle: **never grant unvetted code a privilege whose abuse consequences exceed acceptable risk tolerance**, regardless of whether code runs in a container, VM, or specialized sandbox.

## 3. Secrets Passed into a Sandbox Can Still Be Read

Secrets are commonly delivered to jobs via several mechanisms:

- Environment variables.
- Configuration files or temporary files.
- Secret volumes or read-only mounts.
- Credential-providing agents or sockets.
- Tokens dynamically fetched from secret managers or OIDC issuers.
- Credentials pre-staged in Git, package manager, or cloud tool configs.

Each mechanism has trade-offs, yet none hides a secret from a process that needs to use it. If an untrusted script runs in the same security context and can read environment variables or files, the script can capture the value. Read-only mounts prevent modifying file contents, not reading them. Masking secrets in logs reduces accidental log leakage, not network or API exfiltration.

Leak paths to assess:

1. Processes reading environment variables or mounted secret files.
2. Child tools inheriting environments from parent processes.
3. Debug outputs, crash dumps, or diagnostic bundles containing authentication data.
4. Secrets written into artifacts, caches, workspaces, or config files.
5. Processes transmitting secrets to external endpoints over the network.
6. Credentials used directly to invoke APIs without ever printing raw values.

Consequently, for jobs running pull request code or unvetted dependencies, the most effective control is withholding sensitive secrets from that job altogether. When service access is needed for testing, use mock services, non-sensitive data, or narrowly scoped, rapidly revocable test credentials.

## 4. Broad Write Tokens Remain Dangerous Inside Sandboxes

Tokens represent exercisable authority over APIs. When a job holds a repository, registry, or cloud write token, a sandbox cannot prevent actions authorized by that token if the job has network reachability to the corresponding service.

Examples of write permissions requiring separation:

| Token/Permission | Abusable Actions | How to Constrain |
|---|---|---|
| Repository write | Alter branches, tags, workflows, or releases | Issue only to needed publish jobs; scope by repository and ref |
| Package registry write | Push or replace packages/images | Scope by namespace/package; verify digests and provenance |
| Cloud deployment role | Modify workloads or environment resources | Dedicated role per environment and resource; require approvals |
| Signing permission | Sign artifacts or attestations | Grant only to verified builders; sign via dedicated service/HSM/KMS |
| Secret manager read | Read additional credentials | Restrict secret paths and workload identity; deny store-wide listing |
| Infrastructure admin | Alter policies, networks, or identities | Never grant to build/test jobs; separate admin tasks from ordinary pipelines |

Never reuse a single org-wide write token across multiple jobs merely for setup convenience. Tokens should be short-lived, narrowly scoped, and issued just-in-time to the exact job. Even short-lived tokens can be abused during their validity window if untrusted code runs inside the job eligible to receive them.

## 5. Sandbox Boundary Bypass Paths in Pipelines

Sandboxes can be weakly configured or wired to external resources that negate containment. Areas to inspect include:

### 5.1. Shared Mounts, Volumes, and Workspaces

Mounting host directories, the Docker socket, credential directories, SSH agent sockets, or shared workspaces can bridge the sandbox to outside assets. Read-only volumes block writes while still permitting reads. Writable volumes can let jobs modify files consumed by later jobs or trusted host processes.

Mount only genuinely required paths. Never mount runner home directories, credential directories, admin sockets, or the Docker socket into untrusted jobs. Provision isolated workspaces per job and purge data upon completion.

### 5.2. Network Egress and Metadata Services

A sandbox may block host filesystem access while still allowing Internet or internal network access. If routes exist to secret managers, cloud metadata services, registries, or control planes, code inside the sandbox can attempt calling those endpoints using the job's permissions.

Enforce purpose-built egress policies; block host/cloud metadata endpoints when jobs do not need them; restrict DNS and proxies; keep untrusted sandboxes away from the management plane and broad-privilege internal services. Monitor requests to domains and addresses outside normal build flows.

### 5.3. Privileged Mode and Capabilities

Containers running privileged, carrying overly broad Linux capabilities, sharing host PID/network namespaces, or accessing devices can weaken isolation boundaries. Settings like sharing the Docker socket or permitting host filesystem mounts are particularly sensitive.

Never grant privileged mode or administrative capabilities to standard build/test jobs. When container image builds are required, choose builders supporting rootless or decoupled architectures; independently assess daemon/build-service privileges and cache access.

### 5.4. Shared IPC, Processes, and Agents

Shared sockets, named pipes, agents, background processes, or daemons can serve as communication channels between jobs and privileged components. A job can request an agent to act using the agent's credentials without ever reading raw keys.

Never share SSH agents, credential helpers, or signing agents with unvetted jobs. If a broker must be used, the broker must authenticate workload identity and enforce policy-bounded actions rather than accepting every request from a runner.

### 5.5. Caches and Artifacts as Cross-Trust Transfer Channels

Untrusted jobs can write data into caches or artifacts for downstream jobs to consume. If a downstream job holds secrets or publish rights, that data can influence privileged steps. Altered executables, scripts, or configs inside a cache can execute in the next run.

Partition caches by repository, branch, and trust level; prevent pull request jobs from writing caches read by trusted release jobs. Artifacts from untrusted jobs must be treated as untrusted inputs, verified by digest and provenance before promotion. Never execute artifact contents merely because of filenames or a passing run status.

## 6. Containers, VMs, and MicroVMs Provide Different Isolation Levels

No single sandbox fits all workloads. Teams must weigh threat models, code trust levels, performance demands, operational overhead, and required privileges.

| Isolation Approach | Characteristics | Limitations to Remember |
|---|---|---|
| Standard container | Separates processes, filesystems, and resources via kernel mechanisms | Shares host kernel; privileged settings, mounts, or capabilities weaken boundaries |
| Hardened container | Adds seccomp, AppArmor/SELinux, rootless, and network policies | Still depends on kernel and config; does not replace removing secrets/broad permissions |
| Sandbox runtime | Uses an intermediary runtime or syscall boundary to strengthen isolation | Compatibility and protection depend on runtime, settings, and workload type |
| VM | Dedicated guest OS and kernel, virtualization boundary between guest and host | Hypervisor, device emulation, shared folders, and agents still require protection |
| MicroVM/ephemeral VM | Lightweight VM typically spun up and destroyed per job | Requires managing images, startup, networking, metadata, and residual data |

VMs or microVMs typically establish a stronger kernel boundary than shared-kernel containers, yet do not keep credentials placed inside hidden from guest processes. If a job holds a write token or environment secret, malicious code can still wield it. Isolation choices must align with secret, identity, and permission decisions.

## 7. Designing Untrusted Jobs: Secretless and Write-Free Sandboxes

For pull requests from forks, code from new contributors, or unapproved dependencies, jobs should be designed assuming code may execute arbitrary actions inside the sandbox.

Required attributes:

- Ephemeral runner or VM, provisioned clean for each job.
- Read-only repository permissions if checking out source is needed.
- No release secrets, signing keys, cloud credentials, or write tokens.
- No OIDC permissions if the job does not need a workload identity.
- No credential mounts, Docker socket, host home, or broadly writable shared directories.
- Network egress constrained strictly to required dependency/test services.
- Workspaces, caches, and artifacts partitioned by trust level.
- Caps on CPU, memory, processes, execution time, and output size.
- Runner cleanup post-job with audit metadata stored on an independent system.

GitHub Actions example illustrating a pull request job with read-only permissions:

~~~yaml
name: untrusted-pr-checks

on:
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: isolated-ephemeral-runner
    permissions:
      contents: read
    steps:
      - name: Checkout proposed source
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          persist-credentials: false
      - name: Run tests without deployment credentials
        run: ./ci/test.sh
~~~

The runner name here is purely illustrative. Actual runner setup must guarantee ephemeral lifecycles, isolation, and absence of overly broad mounts or networking. YAML alone does not create sandboxes or egress policies. Those properties must be enforced at runner infrastructure and CI platform layers.

## 8. Separating Testing from Publishing, Signing, and Deployment

Never combine unvetted code and release privileges inside one job simply because it runs inside a sandbox. Split pipelines along functional boundaries:

1. **Untrusted validation:** run tests/lint/static analysis on proposed code; zero secrets and zero write permissions.
2. **Trusted build:** after source acceptance, build using managed builders; record commits and inputs.
3. **Artifact verification:** validate digests, provenance, scan results, and policies with independent tooling.
4. **Publish/sign:** separate job holding write rights to the exact package or requesting signing services for verified digests.
5. **Deploy:** job with dedicated identity, environment approvals, and rights scoped strictly to the target environment.

When passing artifacts between jobs, use immutable digests and verify origin. Never pass secrets via artifacts or caches. High-privilege jobs should fetch credentials directly from secret managers or workload identity once policy conditions pass, rather than inheriting credentials from prior jobs.

### 8.1. Never Pass Unverified Artifacts Directly into Privileged Jobs

An artifact built inside a sandbox can still contain malicious code. A sandbox constrains the build environment; it does not prove the artifact is safe. Consuming jobs must verify:

- Source repository and workflow.
- Commit SHA and workflow revision.
- Builder identity and input dependencies.
- Artifact digest and signatures/provenance.
- Security gate results bound to the exact digest.
- Policy authorizing the artifact for publishing or deployment.

When an artifact must run for deeper testing, run it inside a least-privilege sandbox. Never execute unverified artifacts inside jobs holding secrets or deploy privileges.

## 9. Rules for Handling Secrets When Execution in a Sandbox Is Mandatory

Occasionally a job needs test secrets to call an integration service. In those cases, mitigate risk by:

- Using dummy accounts and synthetic data or an isolated test environment.
- Issuing dedicated credentials with narrow scope and short TTLs.
- Permitting access solely to required endpoints; blocking networks to production and control planes.
- Never using secrets capable of reading additional secrets.
- Granting zero write permissions to repositories, official registries, or production.
- Capping call rates, quotas, and resources to limit abuse impact.
- Revoking credentials post-job or after the test window.
- Logging audit events and monitoring credential usage.

If a secret cannot be scoped tightly enough or the sandbox has paths to sensitive services, do not run unvetted code inside that job. Substitute mocks, service virtualization, or a separate integration stage executing approved code.

## 10. Assessing Sandbox Configurations Before Adoption

Assessment should not stop at verifying whether a container runs or a VM boots. Inspect every resource the workload can observe or invoke.

| Control Domain | Assessment Question | Required Evidence |
|---|---|---|
| Identity | Which tokens or principals can the job request or use? | Per-job permissions, trust policies, and token exchange audits |
| Secrets | Which secrets are passed or mounted? | Secret reference inventory, scopes, and consumers |
| Filesystem | Which host paths, sockets, or workspaces are mounted? | Mount policies, file permissions, and verification of zero host credentials |
| Process/kernel | Are privileged mode, capabilities, or shared namespaces present? | Runner profiles, security contexts, and runtime policies |
| Network | Which endpoints are reachable? | Egress rules, DNS/proxy logs, and required service lists |
| Cache/artifact | Can the job write data read by privileged jobs? | Cache namespaces, artifact provenance, and consumer validation |
| Resources | Can the job exhaust resources? | CPU/memory/PID/time quotas and storage limits |
| Lifecycle | Does state persist post-job? | Ephemeral runner evidence, cleanup results, and image resets |
| Audit | Are runs, jobs, principals, and resources traceable? | Centralized logs, run IDs, commit SHAs, and artifact digests |

Test using jobs simulating disallowed behavior: reading unmounted host files, hitting blocked metadata endpoints, writing to release caches, requesting unauthorized tokens, and invoking write APIs with read-only rights. Tests must run in non-production environments without real secrets or production resources.

## 11. Detecting When Sandboxes No Longer Contain Properly

Signals to monitor:

- Untrusted jobs requesting secrets, OIDC tokens, or write permissions absent from design.
- Containers or VMs attempting to access host paths, sockets, metadata services, or unneeded internal networks.
- Processes running privileged, altering capabilities, spawning background processes, or editing runner configurations.
- Caches/artifacts from untrusted jobs being read by privileged jobs.
- Jobs transmitting data to new domains/IPs or exhibiting abnormal egress volume.
- Runners failing post-job destruction or workspaces retaining data from prior runs.
- Tokens used after job completion or from unexpected principals/runners.
- Artifact digests mismatching build metadata or provenance.

Correlate logs from CI providers, runner runtimes, networks, identity providers, registries, and clouds. Logs must capture run ID, attempt, job ID, runner identity, source SHA, permissions, principal, endpoint, and artifact digest. Never log raw secrets or bearer tokens.

## 12. Responding When a Sandboxed Job Abuses Privileges

When code inside a sandbox is detected or suspected of misusing secrets/privileges:

1. Halt the job and prevent the runner from taking new work; preserve investigative metadata.
2. Revoke or rotate credentials the job could have read; block token exchanges and related sessions.
3. Disable principal write rights or constrain roles on target systems.
4. Preserve logs, runner images/versions, mounts, network telemetry, caches, and related artifacts.
5. Identify executed source revisions, workflow revisions, scripts, dependencies, and actions.
6. Inspect repositories, registries, cloud resources, and environments for unauthorized modifications.
7. Discard at-risk caches/artifacts; rebuild from verified sources and builders.
8. Fix sandbox settings, job permissions, secret scopes, or egress policies; re-test before reopening flows.

If a credential entered the job, assume the process may have read it even if no secret appears in logs. Deleting the sandbox or container does not revoke tokens sent off-host. Revoke them at issuing/target systems and investigate actions executable with those credentials.

## 13. Checklist: Is the Sandbox Being Used as the Sole Protection Layer?

- [ ] Jobs running unvetted code receive no sensitive secrets.
- [ ] Jobs hold no broad write tokens or cloud/registry admin privileges.
- [ ] OIDC permissions are granted strictly to trusted jobs needing federation.
- [ ] Runners are ephemeral and separated by trust level.
- [ ] Host home directories, credential directories, Docker sockets, and privileged agents are not mounted.
- [ ] Network egress and metadata/control-plane access are restricted.
- [ ] Privileged mode and unnecessary capabilities are disabled.
- [ ] Caches, workspaces, and artifacts are separated; data from untrusted jobs is verified before use.
- [ ] Publish, signing, and deploy execute in separate jobs with narrow principals.
- [ ] Artifacts undergo digest, provenance, and security gate verification prior to release.
- [ ] Audit logs correlate runs, jobs, principals, resources, and artifacts.
- [ ] Procedures exist to revoke credentials and handle runners upon sandbox abuse.

## Conclusion

Sandboxes constrain the execution environment without neutralizing privileges the pipeline deliberately hands to processes. If unvetted code can still read secrets, request OIDC tokens, write repositories, or publish artifacts, it can abuse those powers without needing a sandbox escape. Consequently, sandboxes must pair with withholding secrets from untrusted jobs, scoping tokens and roles per job, governing mounts/networks/caches, using ephemeral runners, and separating testing from publishing, signing, and deployment. Every artifact crossing a trust boundary must be verified by digest, provenance, and policy before entering privileged steps.
