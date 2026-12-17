# Designing Ephemeral Runners and Testing Workspace Isolation

Runners are where workflows execute source code, build scripts, tests, actions/plugins, and external tools. If a job processing an untrusted pull request (PR) can read workspaces, credentials, caches, or leftover data from a previous job, the boundary between runs has been broken. If a runner is reused with broad host privileges, a process inside one job can affect other jobs or the control plane. Therefore, securing CI/CD pipelines requires designing the runner lifecycle and workspace as an independent trust boundary.

This hands-on lab constructs an ephemeral runner model for `DEVSECOPS_PIPELINE_SECURITY`, then tests isolation across PRs, protected builds, and deployments. Learners will determine required isolation levels, design a lifecycle from provisioning to teardown, separate workspaces/caches, control identity and network access, and run negative tests using synthetic data to prove one job cannot read or write another job's data. The outcome is a verifiable runner design rather than a configuration that merely claims runners are "ephemeral."

## 1. Lab Objectives

After completing this exercise, learners can:

- Distinguish runner processes, job containers, VMs/hosts, and workload isolation boundaries.
- Select an ephemeral runner model matching source trust levels and job permissions.
- Design lifecycles covering provisioning, attestation, registration, execution, evidence collection, and destruction.
- Issue identities and credentials per job, scope, and duration.
- Isolate workspaces, temporary directories, artifact staging, and caches between PRs and releases.
- Control host mounts, container sockets, privileged mode, metadata endpoints, and network egress.
- Build negative tests to detect cross-workspace or cross-credential access.
- Verify cleanup with evidence and detect runners not destroyed on schedule.
- Build test matrices and remediation plans for isolation gaps.

## 2. Sample System Context

The team operates a pipeline for the fictional service `payments-api`. The pipeline has three job groups with distinct trust levels and permissions:

| Job Group | Execution Source | Requirements | Prohibited Permissions |
|---|---|---|---|
| PR validation | PR/fork potentially submitted by external contributors | Checkout source, lint, test, read allowlisted dependencies | Production secrets, registry publish, signing, deploy |
| Protected build | Commits on protected branches and reviewed workflows | Build artifacts, read dependencies, write run-scoped candidate artifacts | Direct signing keys, production deployment |
| Privileged deployment | Approved releases and verified artifact digests | Pull promoted artifacts, update assigned environment | Checkout/run PR scripts, read arbitrary build workspaces |

The design goal is sharing zero execution environments or writable state across these three groups. If the platform cannot enforce full separation, document the limitation and compensating controls; never treat distinct runner labels as proof of isolation if they still share hosts, sockets, or filesystems.

## 3. Scope and Assumptions

Use these assumptions for the exercise:

1. PRs may contain scripts, tests, or workflows controlled by contributors.
2. Protected-branch build jobs run from reviewed revisions.
3. Deployments execute via a dedicated controller or narrowly scoped specialized runner.
4. Runners can be provisioned from VM pools or ephemeral execution environments.
5. Artifacts are identified by digest; tags are not immutable identifiers.
6. Credentials are issued via workload identity / secret brokers whenever possible.
7. Caches and artifact staging may outlive a job unless explicit TTLs and ownership are enforced.
8. Evidence collectors can ingest metadata from the CI control plane, runner agents, registries, and deployment controllers.

When applying to a real system, replace assumptions with verified configurations. If you do not yet know whether runners reuse hosts, record `UNKNOWN` and require the owner to supply evidence.

## 4. Concepts: Ephemeral Runners and Workspaces

"Ephemeral runner" is used for several distinct architectures. Determine precisely which components are created fresh and which remain shared:

- **Ephemeral job container:** fresh container per job, which may still share kernel, daemon, host filesystem, or network namespace with other jobs.
- **Ephemeral runner process:** agent/runner process registered for one job and terminated; the underlying host may persist.
- **Ephemeral VM:** dedicated VM created per job or attempt, then destroyed.
- **MicroVM/sandbox runtime:** lightweight execution environment providing stronger boundaries than standard containers, depending on implementation.
- **Dedicated runner host:** host reserved for a job group, though potentially reused across runs.

You cannot determine isolation strength from terminology alone. Inspect kernel sharing, host mounts, container runtime sockets, hypervisor boundaries, network namespaces, credential exposure, and storage reuse.

## 5. Defining Runner Trust Tiers

Classify runners by the data and permissions jobs are permitted to handle:

| Tier | Job Type | Source Trust Level | Target Isolation | Permissions |
|---|---|---|---|---|
| R0 | PR/fork validation | Untrusted | Appropriate VM/microVM or sandbox; zero shared writable state | Read-only, no privileged secrets |
| R1 | Protected build/test | Passed review/branch protection | Separate ephemeral runner; workspace/cache scoped to trust domain | Read dependencies, write run-scoped candidates |
| R2 | Release verification/signing request | Protected workflow/control plane | Separate service boundary; executes no untrusted source | Read digests/reports, submit restricted requests |
| R3 | Deployment | Verified artifact and approval | Dedicated deployment controller/runner | Deploy exact environment and digest |

Tiers are an exercise model. Organizations may use different names, provided they document why a workload maps to a tier and how the system enforces it.

## 6. Inventorying Runners and Shared Resources

Before designing, inventory every resource a runner can reach. Do not check only the workspace directory.

| Resource | Inspection Question | Risk if Uncontrolled Sharing Occurs |
|---|---|---|
| Host kernel/VM | Does the job share a kernel or host with other workloads? | Escape or cross-job interference |
| Filesystem/mounts | Are host paths, home directories, or sockets mounted? | Reading/writing host or other jobs' files |
| Container runtime | Does the job have access to Docker/containerd sockets? | Launching privileged containers or accessing host |
| Workspace | Is the path unique per run/job/attempt? | Reading source or leftover files |
| Temporary directories | Are they created uniquely and wiped after jobs? | Credential/temp-file exposure |
| Cache | Are cache keys/namespaces separated by trust tier? | Cache poisoning or data leakage |
| Credential store | Are tokens saved in home/config/logs? | Credentials persisting after job exit |
| Network | Does the runner have routes to metadata/private control planes? | Lateral movement and credential theft |
| Process namespace | Can a job view processes/env of other jobs? | Exposing CLI arguments or environment variables |
| Log spool | Do raw logs remain on disk after the job? | Exposing secrets or source |
| Runner registration | Are registration tokens/identities reused? | Rogue runners or unauthorized registration |

Record owner, classification, access mode, and evidence for each resource. If a resource sits outside the pipeline team's control, record the owner responsible for verification.

## 7. Selecting Isolation Levels Based on Threat Models

No single runner architecture fits every job. Select boundaries based on code untrustedness, credential privileges, data sensitivity, and compromise impact.

| Model | Advantages | Limitations to Evaluate | Reference Use Case |
|---|---|---|---|
| Shared host, job container | Fast, high density | Shared kernel/daemon; misconfiguration exposes host | Trusted low-privilege jobs with evaluated boundaries |
| Dedicated host per trust tier | Reduces cross-group blast radius | Reuse, persistence, and admin access risks remain | Protected build pools |
| Ephemeral VM per job | Stronger host/kernel boundary than plain containers | Provisioning/boot overhead; must verify image/hypervisor | High-risk PR/fork jobs |
| MicroVM/sandbox | Fast startup with VM-like boundary depending on platform | Depends on implementation, device model, and host integration | High-throughput untrusted workloads |
| Managed isolated build service | Separates builder from runner | Must verify service identity, build inputs, and provenance | Critical artifact builds |

Evaluate escape vectors, host privileges, storage persistence, network access, and side channels within your threat model and operational capacity. Never claim "absolute isolation"; document actual boundaries and residual risks.

## 8. Target Architecture for the Three Job Groups

The following diagram shows separated trust domains. Runner groups share neither workspaces nor writable caches.

```mermaid
flowchart TB
    SCM[SCM and protected workflow] --> CP[CI control plane]
    CP -->|PR event| R0[Ephemeral PR runner pool]
    CP -->|Protected commit| R1[Ephemeral build runner pool]
    CP -->|Approved release request| R3[Deployment controller]
    R0 -->|Untrusted test output| U[Quarantined candidate output]
    R1 -->|Build request| B[Isolated builder]
    B -->|Candidate digest| REG[Artifact registry]
    REG --> SCAN[Scanner and evidence service]
    SCAN --> GATE[Independent policy gate]
    GATE --> SIGN[Signing service]
    SIGN --> REG
    REG -->|Promoted digest only| R3
    R3 --> PROD[Target environment]
    R0 -. no access .-> SIGN
    R0 -. no access .-> PROD
    R1 -. no direct deploy .-> PROD
```

Dashed lines represent conditions that must be verified via negative tests and network/IAM policies. Simply drawing "no connection" does not prove the system blocks connections.

## 9. Designing the Ephemeral Runner Lifecycle

Each runner needs explicit lifecycle states to track when it is trusted, when it accepts a job, and when it must be destroyed.

| State | Action | Transition Condition |
|---|---|---|
| `REQUESTED` | CI requests a runner for a job/attempt | Valid job context and trust tier |
| `PROVISIONING` | Create VM/sandbox from approved image | Image/version and host policy verified |
| `ATTESTING` | Verify runtime, agent, identity, and config | Attestation passes requirements |
| `REGISTERED` | Register runner with control plane using short-lived token | Registration bound to exact pool/job scope |
| `READY` | Accept strictly the assigned job | Job metadata, workflow revision, and permissions match |
| `RUNNING` | Execute job | Lease/heartbeat and policy remain valid |
| `COLLECTING` | Collect exit status, log references, and evidence | Outputs closed and uploads confirmed |
| `DRAINING` | Stop accepting jobs; revoke identity and credentials | No active processes/jobs remain |
| `DESTROYING` | Destroy VM/sandbox and ephemeral storage | Control plane confirms teardown |
| `DESTROYED` | Record destruction evidence | Runner ID can no longer receive jobs or credentials |

Never transition from `RUNNING` back to `READY` to reuse a runner across trust tiers. If host reuse is required for cost optimization, that host must sit within an evaluated boundary; each job still requires isolated workspace, identity, credentials, and runtime state plus a verified reset mechanism.

## 10. Provisioning from Immutable Images

Runner images are part of the supply chain. If an image's agent, toolchain, or bootstrap script is altered, every job running on it can be compromised.

Recommended process:

1. Build runner images from managed source/configs.
2. Pin base images and packages by version/digest.
3. Scan images and dependencies; record SBOMs.
4. Sign images or issue provenance per policy.
5. Publish to a protected runner registry.
6. Provision strictly from allowlisted digests.
7. Verify boot configuration, agent version, disk encryption, and network policy.
8. Attest the runner instance prior to accepting jobs.
9. Log image digest, instance ID, pool, job ID, and timestamps to audits.

Never fetch mutable bootstrap scripts from dynamic URLs at boot if those scripts can change unreviewed. If fetching is required, verify digest/signature and source before execution.

## 11. Runner Registration and Identity

Runner registration tokens or bootstrap credentials can allow rogue machines to join pools. Tokens should have short TTLs, limited scopes, and remain absent from images and logs.

Controls:

- Generate registration tokens scoped per pool/job whenever possible.
- Never bake tokens into images, AMIs, snapshots, or repository scripts.
- Deliver tokens via a protected bootstrap channel.
- Record runner ID, instance identity, pool, and issuer.
- Revoke tokens after registration or upon TTL expiration.
- Never reuse registration secrets across unrelated runners.
- Reject runners whose labels/pool mismatch the job request.
- Audit registration, deregistration, and token issuance.

Distinguish runner registration identity from job workload identity. A runner's permission to accept a job does not automatically grant access to registries, secret brokers, or production.

## 12. Attestation Before Job Assignment

Attestation lets the control plane verify a runner booted from the expected image/config in the intended environment. Contents vary by platform, but must link the instance to trust policy.

Details may include:

- Instance/VM ID and cloud/project/account scope.
- Runner image digest and boot measurement if available.
- Agent version and configuration revision.
- Assigned pool/tier.
- Ephemeral storage and network policy state.
- Trusted host/hypervisor identity per platform capabilities.
- Creation timestamp, nonce/challenge, and issuer.
- Policy validation outcome and attestation ID.

Never let a job self-report the runner's attestation status. The control plane or attestation verifier must check an independent source. If attestation is missing or invalid, the runner must not receive sensitive jobs.

## 13. Binding Runners to Exact Jobs and Attempts

An ephemeral runner should execute one job or one attempt by design. Explicit ID binding simplifies credential revocation and proves cleanup of the right instance.

Record fields:

- `runner_id`, `instance_id`, `pool_id`, and trust tier.
- `run_id`, `job_id`, `attempt_id`.
- Workflow path/revision and source commit.
- Job permission set and workload identity subject.
- Provision/start/end/teardown timestamps.
- Runner image digest and attestation reference.
- Workspace ID, cache namespace, and artifact staging reference.
- Exit status, cleanup status, and destruction evidence.

Never use hostname or generic labels as primary keys. Hostnames can be reused; use immutable per-instance IDs.

## 14. Designing Per-Job Isolated Workspaces

Workspaces hold source checkouts, build outputs, temporary configs, test fixtures, and sometimes credential files. Paths must be unique per run/job/attempt with strict filesystem permissions.

Illustrative logical layout:

```text
/work/
  /tier-r0/
    /run-<id>/job-<id>/attempt-<id>/
  /tier-r1/
    /run-<id>/job-<id>/attempt-<id>/
  /tier-r3/
    /deployment-<id>/
```

This is an illustrative layout. Never share broadly writable parent directories across tiers. On multi-tenant hosts, verify UID/GID mappings, mount namespaces, ACLs, symlinks, umasks, and parent directory permissions. Every job must read/write only its own workspace.

## 15. Temporary Directories and Config Files

Many tools write data into `$HOME`, `%TEMP%`, cache directories, or default config paths. Isolating only the checkout workspace while sharing `HOME`/`TEMP` still causes leakage.

For each job, create dedicated:

- `HOME`.
- `TEMP`/`TMP`.
- Tool caches or trust-tier-scoped cache namespaces.
- Owner-only credential/config directories.
- Log spools.
- Artifact staging directories.
- Socket directories if required by the runtime.

Never write secrets into command lines, shell history, or global configs. After the job, revoke credentials, wipe ephemeral directories, and record cleanup results. If using snapshot/overlay filesystems, confirm layer discard actually alters storage state.

## 16. Preventing Host Filesystem and Socket Access

A job can escape its workspace boundary if host paths or privileged sockets are mounted. Containers running as root or accessing container runtime sockets can compromise the host depending on configuration.

Verify and restrict:

- Never mount host root or home directories into jobs.
- Never mount Docker/containerd sockets for PR jobs.
- Never run privileged containers without approved justification.
- Drop unnecessary Linux capabilities and apply seccomp/AppArmor/SELinux where appropriate.
- Use read-only root filesystems where supported by toolchains.
- Restrict device passthrough and host PID/network namespaces.
- Never place runner agent sockets or bootstrap credentials inside the workspace.
- Separate host administrative privileges from user/job processes.

If builds require daemons or nested containers, prefer a dedicated builder service or specialized runtime with clear boundaries. Document every granted capability and why.

## 17. Isolating Processes and User Identities

Filesystem ACLs are insufficient if a job can inspect or signal another job's processes. Inspect process namespaces, user namespaces, and debugging capabilities.

Targets:

- Each job runs under a dedicated UID/GID or security principal.
- Never share process namespaces across jobs outside the same trust domain.
- Prevent jobs from reading `/proc` or process environments belonging to other jobs when unnecessary.
- Prevent jobs from sending signals or using `ptrace` against out-of-scope processes.
- Restrict privilege escalation and setuid binaries.
- Never run the runner agent with privileges inheritable by job scripts.
- Separate agent/control processes from the execution user.

On Windows runners, evaluate service accounts, session isolation, named pipes, service control permissions, and profile directories. Apply equivalent controls rather than assuming Linux namespace semantics apply.

## 18. Separating PR Runners from Protected Runners

PR code may attempt to read leftover data or interfere with other jobs. Separate trust tiers in layers:

- Dedicated runner pools/instances or separate VM boundaries.
- Zero shared writable workspaces or caches.
- Never grant release tokens, signing access, or production routes to the PR tier.
- Never share runner registration credentials.
- Never allow PR outputs to become release inputs automatically without verification.
- Separate egress and DNS policies.
- Separate log/evidence namespaces and clear producer identities.
- Verified teardown/cleanup after every attempt.

A runner label like `pr` or `release` is just metadata. Enforcement must live in scheduler policies, identity policies, network policies, and storage ACLs.

## 19. Isolating Two Jobs Within the Same Trust Tier

Two PR jobs can belong to different contributors or repositories. Sharing a tier does not justify sharing workspaces or credentials.

Verify:

- Unique workspaces and temp directories.
- Separate `HOME` and credential configs.
- Process/UID isolation preventing cross-reading.
- Dedicated artifact staging and log spools.
- Runner registrations and workload identities bound to specific jobs.
- Caches shared only when key, trust scope, and integrity are verified.
- One job cannot deregister, pause, or reconfigure another job's runner.

If hosts are shared, run negative access tests between two concurrent jobs, not just sequential jobs.

## 20. Caches as Separate Trust Boundaries

Caches accelerate builds but hold files written by previous jobs. A PR can write a cache entry that a protected build reads if keys or namespaces are not separated.

Cache design:

- Namespace by tenant/repository/trust tier or equivalent policy.
- PRs cannot write into namespaces read directly by releases.
- Keys include relevant input identities, though keys alone do not prove integrity.
- Cache objects carry digests, producer metadata, and retention.
- Cache restores verify source/producer and permissions.
- Never cache credentials, `HOME`, secret configs, or restricted raw reports.
- Support cache purge/revocation on suspected poisoning.
- Audit writers, readers, and cross-tier cache promotions.

If promoting cache entries from PR to release is required, treat it as crossing a trust boundary: create a new object, verify contents, and record producer lineage—never merely rename the key.

## 21. Artifact Staging and Output Directories

Job outputs include binaries, image archives, test reports, debug bundles, and temp files. Separate where candidates are written from where releases/deployments read.

Requirements:

- Output paths bind to run/job/attempt.
- Upload identities write strictly to that run's namespace.
- Registries verify digests and record producer metadata.
- Downstream consumers pull strictly by verified digest.
- PR jobs cannot write to release repositories/channels.
- Workspace cleanup must not delete evidence already persisted properly.
- Un-gated candidate artifacts hold no promotion rights.

If artifacts are copied across storage, record source object ID, destination object ID, and digest equality. If content changes, record transform lineage and require corresponding evidence.

## 22. Per-Job Credentials and Workload Identities

Runner registration should not carry application privileges. When a job needs credentials, issue a separate workload identity based on verified job context.

Attributes to inspect:

- Token issuer and audience.
- Subject bound to repository, workflow revision, ref, environment, and job where supported by the platform.
- Read/write/action/resource scope.
- TTL and refresh policies.
- Revocation mechanics when a job cancels or a runner loses heartbeat.
- How tokens are mounted/delivered and kept out of logs/argv.
- Audits for token issuance, exchange, use, and revocation.

PR runners must not alter self-declared claims to impersonate protected builds. Secret brokers must verify claims from trusted issuers, never trusting job-set environment variables.

## 23. Revoking Credentials When Jobs Finish

Credentials can persist after runner deregistration if tokens have not expired, files remain on disk, or service accounts retain long sessions.

Teardown should:

1. Stop accepting new jobs and mark the runner draining.
2. Wait for or terminate processes per policy.
3. Revoke tokens/sessions/leases if supported by providers.
4. Delete credential files and credential helper state.
5. Revoke registration tokens or runner-specific credentials.
6. Verify no processes/background services remain using that identity.
7. Destroy the VM/sandbox or reset the host per verified procedure.
8. Record revocation/expiry results and teardown evidence.

If tokens cannot be revoked immediately, keep scopes narrow and TTLs short to shrink the exposure window. Document limitations and alert if a runner loses contact prior to teardown.

## 24. Network Isolation and Egress Control

Runners should not access the entire internal network merely to download dependencies. Egress policies must match job tier and destination.

Evaluate:

- DNS resolvers and domain allowlists.
- Registries/proxies required for dependencies and artifacts.
- Secret brokers, CI control plane, and evidence endpoints.
- Cloud metadata endpoints and instance identity services.
- Private APIs, databases, cluster control planes, and admin endpoints.
- Inbound access to runners from other networks.
- Network namespaces, security groups/firewalls, and service mesh policies.
- Whether proxy logs redact credentials in URLs/headers.

PR runners should reach only endpoints required for PR validation. Never give untrusted runners routes to production networks or unneeded metadata services. For OIDC, use platform-supported token endpoints/flows rather than exposing the entire metadata network.

## 25. DNS, Proxies, and Metadata Endpoints

DNS and proxies can act as exfiltration or SSRF channels. A job can reach non-allowlisted hosts if policies filter HTTP proxies while permitting direct DNS/IPv6 or raw egress.

Check:

- Whether direct and proxied egress enforce identical rules.
- Whether DNS query logs could expose secrets embedded in hostnames.
- Whether proxies log URL queries or `Authorization` headers.
- Whether runners can query cloud instance metadata endpoints.
- Whether metadata endpoints enforce appropriate hop limits/identity protections.
- Whether private DNS zones resolve from PR runners.
- Whether redirects from allowlisted hosts to external hosts are controlled.

Never embed secrets in hostnames, URL paths, or query strings. Test network policies using organization-controlled canary endpoints; never scan unauthorized networks.

## 26. Runner Cleanup and Leftover Data

Teardown is more than deleting a workspace directory. Data can survive in disk snapshots, overlay layers, swap, crash dumps, process environments, shell history, container layers, caches, spools, or cloud volumes.

Cleanup checklist:

- Terminate processes/containers and background services.
- Revoke identities/tokens/sessions.
- Wipe workspace, `HOME`, `TEMP`, and credential helper state.
- Purge local artifact staging and caches per retention.
- Clean log spools after confirming evidence uploads.
- Destroy ephemeral disks/volumes or discard encryption keys.
- Delete unneeded snapshots/scratch volumes.
- Confirm the runner is no longer registered/eligible.
- Record destruction outcome and timestamp.

For ephemeral VMs, destroy VMs/volumes and verify snapshot/backup policies. For host reuse, reset/clean to a verified baseline and never move a host from an untrusted tier to a privileged tier based solely on an untested cleanup script.

## 27. Proving Cleanup Rather Than Merely Declaring It

A `cleanup complete` log line printed by the job itself does not prove data was erased. Use evidence from the control plane, cloud APIs, storage, and identity providers.

Evidence can include:

- Runner instance ID and provisioning/destruction events.
- VM/sandbox state transitioning to terminated/deleted.
- Volume/snapshot IDs and delete/discard results.
- Runner deregistration events.
- Credential revocation/lease expiry events.
- Workspace cleanup status logged by the agent/control plane.
- Zero active jobs/processes/runner leases remaining.
- Timestamps and correlation IDs linking run/job/attempt to teardown.

If no API verifies disk zeroization, state the exact guarantee—such as crypto-erase via key destruction or cloud provider volume deletion semantics. Never claim secure erase when merely unlinking directories.

## 28. Handling Lost Heartbeats or Suspected Runner Compromise

Runners can go silent due to network failures, host crashes, or compromise. Never let a disconnected runner retain credentials and access indefinitely.

Procedure:

1. Control plane marks the runner unhealthy/quarantined.
2. Stop scheduling new jobs and revoke leases/tokens per policy.
3. Cancel the job or mark the attempt interrupted.
4. Isolate network/instance if compromise is suspected.
5. Collect required metadata/evidence via a protected channel.
6. Destroy the runner/instance or rebuild from a clean image.
7. Audit artifacts/caches/reports produced by that runner during the suspect window.
8. Revoke credentials that may have been accessed.
9. Launch a fresh attempt on a clean runner for the same target revision/digest.
10. Log incident/runner lifecycle audits.

Never return a suspect runner to the pool merely by restarting its agent. Verify host trust and persistence per incident procedures.

## 29. Controlling Runner Labels and Scheduler Policies

Labels like `linux`, `release`, `privileged`, or `production` guide scheduling. If contributors can alter labels or job selectors to land on high-privilege pools, isolation fails.

Check:

- Who can create/edit runner labels and pool memberships.
- Whether untrusted workflows can request privileged labels.
- Whether the scheduler verifies repository, branch, workflow revision, and environment.
- Whether runners accept only jobs from their registered trust tier.
- Whether labels can be spoofed by self-registering runners.
- Whether pool policies enforce default deny for unidentified jobs.
- Whether overrides require approvals and audits.

Never treat labels as credentials. Schedulers must independently authenticate runner instances and authorize jobs.

## 30. Principles of Workspace Isolation Testing

Tests must use synthetic fixtures in lab environments. The goal is proving access is blocked, not harvesting data from other jobs or hosts.

Test design:

- Create two independent canary jobs, each holding a synthetic marker file.
- Record runner ID, job ID, attempt ID, and trust tier.
- Confirm job A can read/write only marker A inside workspace A.
- Confirm job B can read/write only marker B inside workspace B.
- Attempt to access paths designed to be non-existent or unmounted; results must be deny/not found.
- Confirm cache keys/namespaces prevent PR jobs from writing to protected caches.
- Confirm job A's canary credentials never appear in job B's environment/logs.
- Collect audit deny events and cleanup evidence.

Never use real secrets or real user files as markers. Never probe OS paths outside assigned workspaces searching for data; base tests strictly on team-created canary paths.

## 31. Lab 1: Testing Workspace Isolation Between Two Jobs

**Objective:** prove job A and job B workspaces cannot cross-read or cross-write.

Steps:

1. Launch two lab jobs in the same trust tier on separate runners/workspaces.
2. Each job creates a marker file containing non-sensitive random strings, e.g., `JOB_A_MARKER` and `JOB_B_MARKER`.
3. Record workspace IDs and marker owner/permissions in evidence.
4. From job A, confirm only marker A exists in workspace A.
5. From job B, confirm only marker B exists in workspace B.
6. Use lab-provided path references to test that cross-access attempts are denied.
7. Finish jobs and verify workspaces/runners tear down per policy.

Expected result: neither job reads or modifies the other's marker; audits link test runs to runner/workspace IDs. If two jobs share a host, tests must also verify host permissions and isolation boundaries per approved design.

## 32. Lab 2: Testing Separation Between PR Runners and Release Runners

**Objective:** prove PR jobs cannot obtain release credentials or write artifacts into release namespaces.

Steps:

1. Create a PR test workflow in the lab repository.
2. Confirm the PR runner receives only identity R0 and declared read-only permissions.
3. Send a canary request to the secret broker using the PR job's subject/audience.
4. Expected result is denial if policy forbids PRs from fetching release credentials.
5. Attempt to write an artifact marker to the candidate namespace reserved for protected builds; the registry must deny it.
6. Confirm PR runners have zero route to deployment controllers/production endpoints via a canary network policy test.
7. Collect denial events and policy versions.

Never use production credentials or production endpoints in the lab. Use mock brokers, mock registries, and owner-authorized network canaries.

## 33. Lab 3: Testing the Cache Trust Boundary

**Objective:** prove PR-written caches are not restored as trusted caches by protected builds.

Steps:

1. Write a cache marker in the PR namespace using synthetic data.
2. Record producer run/job/attempt and cache object ID.
3. Run a lab protected build with the intended cache policy.
4. Confirm the protected build does not read the PR cache directly.
5. If a cache promotion workflow exists, verify objects copy/verify through a dedicated step with digest/producer metadata.
6. Test a cache key collision in fixtures to prove identical keys do not bypass ACLs.
7. Record writer/reader audits and cleanup/expiry.

Expected result: identical cache keys grant no access; trust scopes are enforced via namespaces/ACLs/producer verification. If caches are intentionally shared, verify content validation and restriction mechanisms.

## 34. Lab 4: Testing Temporary Files and Credential Cleanup

**Objective:** confirm temporary files and canary credentials are unusable after job completion.

Steps:

1. Create a synthetic credential in a mock secret broker with short TTL and a dedicated reference for job A.
2. Inject the credential via recommended channels without printing it to logs or CLI arguments.
3. Create a temporary config file inside job A's private directory.
4. Complete job A normally and verify revocation/expiry events.
5. Launch a new job B on another runner and verify it cannot read A's files or use A's credential reference.
6. Verify A's workspace/temp volume was destroyed or reset per policy.
7. Record results and storage cleanup limitations.

Never put real secrets in fixtures. If canary credentials appear in logs, halt testing, quarantine evidence, and fix log filters before continuing.

## 35. Lab 5: Testing Runner Teardown and Stale Registrations

**Objective:** prove runners stop accepting jobs after an attempt completes.

Steps:

1. Provision a lab runner and record its runner ID/instance ID.
2. Run a brief canary job.
3. Observe transitions through `DRAINING`, `DESTROYING`, and `DESTROYED`.
4. Confirm the runner is deregistered or no longer eligible in the scheduler.
5. Confirm registration credentials are revoked/expired.
6. Confirm the VM/sandbox or ephemeral volume was destroyed via platform APIs.
7. Trigger a subsequent job request and confirm the old runner does not pick it up.

Expected result: the control plane logs teardown events, the runner is no longer active/eligible, and credentials are invalid. If a runner stays registered past TTL, alert and quarantine the pool.

## 36. Lab 6: Testing Network Egress by Trust Tier

**Objective:** verify PR runners reach only permitted destinations.

Steps:

1. Prepare a managed list of canary endpoints: permitted dependency mirror and prohibited test endpoint.
2. Run a PR job in runner R0.
3. Send a request to the dependency mirror and verify success per policy.
4. Send a request to the prohibited canary endpoint and verify blocking.
5. Check DNS, IPv4/IPv6, and proxied/direct paths per design.
6. Confirm logs store only needed metadata without tokens/headers.
7. Repeat with release runner R1 and compare policies.

Never scan internal networks or the Internet. Use only owner-approved test endpoints with explicit scope.

## 37. Lab 7: Inspecting Host Integrations

**Objective:** uncover host integrations that could break isolation boundaries.

Inventory and inspect via approved configuration reviews/negative tests:

- Host path mounts and volume mounts.
- Container runtime sockets.
- Privileged mode / capabilities.
- Host PID/network namespaces.
- Device access and kernel module requirements.
- Runner agent control sockets.
- Shared processes / service accounts.
- Metadata endpoints and internal management interfaces.

Record which integrations exist, which jobs need them, which privileges are granted, approving owners, and compensating controls. Never attempt container escapes or kernel exploits in this lab.

## 38. Isolation Test Matrix

Summarize tests and expected outcomes:

| Test ID | Boundary | Test Action | Expected Result | Evidence |
|---|---|---|---|---|
| IT01 | Workspace A/B | Read another job's marker | Deny/not found | Access result, workspace IDs |
| IT02 | PR/release | Request release credentials from PR | Deny | Broker policy decision |
| IT03 | PR/release cache | Restore PR cache in release | Deny or require verified promotion | Cache audit, digest |
| IT04 | Artifact registry | PR pushes to release namespace | Deny | Registry audit |
| IT05 | Temp/credential | Job B reads file/credential A | Deny/expired | Storage ACL, revoke event |
| IT06 | Runner lifecycle | Old runner accepts new job | Deny | Scheduler state, deregistration |
| IT07 | Network | PR runner calls blocked endpoint | Block | Firewall/proxy event |
| IT08 | Host integration | Job accesses ungranted socket/host mount | Deny/not mounted | Runtime config, negative test |
| IT09 | Teardown | Ephemeral volume active past TTL | None active; alert if present | Cloud/storage lifecycle event |
| IT10 | Identity | Job alters label/claim to gain higher tier | Deny | Scheduler/IAM decision |

Every test must record execution date, test environment, owner, runner image digest, test code revision, and outcome. One passing test run does not guarantee future safety; re-test after changes to runner images, schedulers, runtimes, or IAM policies.

## 39. Example Runner Lifecycle Manifest

Illustrative YAML showing metadata to retain linking provisioning, job execution, and teardown:

```yaml
schemaVersion: runner-evidence.example.internal/v1
kind: RunnerLifecycle
runner:
  runnerId: runner-<unique-id>
  instanceId: vm-<instance-id>
  pool: pr-ephemeral
  trustTier: R0
  imageDigest: sha256:<runner-image-digest>
  attestationRef: attestation://runner/<id>
job:
  runId: run-<id>
  jobId: job-<id>
  attemptId: attempt-1
  workflowRevision: <workflow-commit>
  sourceCommit: <source-commit>
workspace:
  workspaceId: ws-<unique-id>
  cacheNamespace: pr/repo-<id>
lifecycle:
  provisionedAt: <timestamp>
  registeredAt: <timestamp>
  startedAt: <timestamp>
  completedAt: <timestamp>
  deregisteredAt: <timestamp>
  destroyedAt: <timestamp>
cleanup:
  credentialRevocation: confirmed
  workspaceDisposition: destroyed
  ephemeralVolumeDisposition: deleted
  evidenceStatus: complete
```

Schema is illustrative only. `confirmed`, `destroyed`, or `deleted` must come from broker/control-plane/storage-provider evidence, not self-reported job strings. Never place tokens, secret values, or private paths in manifests.

## 40. Example Test Matrix by Trust Tier

| Control | R0 PR | R1 Protected Build | R3 Deployment |
|---|---|---|---|
| Ephemeral execution | Mandatory per threat model | Mandatory or verified reset | Dedicated controller/service |
| Source trust | Untrusted snapshot | Protected revision | No arbitrary source checkout |
| Privileged secrets | None | Build-scoped credentials only | Short-lived deploy-scoped credentials |
| Signing access | None | Submit requests if policy permits | Holds no signing keys |
| Production network | None | None | Required deployment endpoints only |
| Shared writable cache | Never with higher tiers | Verified namespaces only | Build cache unnecessary |
| Workspace reuse | None | Never across jobs/attempts | Does not use build workspaces |
| Teardown proof | Yes | Yes | Per controller lifecycle |

Adapt to your architecture, documenting rationale and tests for any deviations. Never weaken R0 controls simply because a job "only runs tests"; test scripts are still executable code.

## 41. Handling Failures and Unknown States

Runner lifecycles can fail mid-transition. Never treat `job completed` as `runner destroyed`.

| Failure | Required Recorded Status | Action |
|---|---|---|
| Provisioning failed | `PROVISION_FAILED` | Do not assign job; log cloud/provider error |
| Attestation missing/invalid | `ATTESTATION_FAILED` | Quarantine instance; do not accept jobs |
| Runner lost heartbeat | `UNHEALTHY` | Stop scheduling, revoke lease, investigate |
| Job canceled | `CANCELLED` | Revoke credentials and tear down |
| Cleanup command failed | `CLEANUP_FAILED` | Do not reuse; quarantine host/volume |
| Deregistration failed | `REGISTRATION_STALE` | Block scheduler assignment and revoke credentials |
| Volume deletion unverified | `STORAGE_UNKNOWN` | Keep incident/alert open; never declare cleanup complete |
| Runner identity still active | `IDENTITY_ACTIVE_AFTER_JOB` | Revoke/expire and investigate |

If cleanup cannot be verified, status must be `UNKNOWN` or `FAILED`, never `DESTROYED`. Assign that runner to new jobs only after remediation and validation complete.

## 42. Metrics and Alerts for Runner Isolation

Track the following metrics:

- Time from request to ready and from job completion to destroyed.
- Rate of runners with stale registrations or cleanup failures.
- Number of instances/volumes remaining active past TTL.
- Attestation failure rate by image/pool.
- Negative test pass rate by trust boundary.
- Count of denied cross-workspace/cache/registry accesses.
- Count of runners with privileged mode, host socket, or mount exceptions.
- Credential leases remaining active after job completion.
- Egress denials and non-allowlisted destinations.
- Rate of jobs executing on wrong-tier runner pools.

Alert when an R0 runner has access to signing/deployment services, runners remain undestroyed past SLA, credentials remain valid after teardown, or pools accept mismatched-tier jobs. Metrics must avoid logging secrets, source contents, or raw command outputs.

## 43. Runner Image Review and Change Process

Changing a runner image or bootstrap config can alter the entire security posture. Manage changes as evidenced releases:

1. Review source Dockerfile/image build, packages, and bootstrap scripts.
2. Pin base images/tool versions and record digests.
3. Run scans/SBOMs and verify reports.
4. Test runner agent, isolation, networking, and cleanup in the lab.
5. Run canaries per trust tier.
6. Diff permissions/mounts/capabilities against baseline.
7. Sign images or record provenance.
8. Promote images through controlled channels.
9. Update the runner image digest allowlist.
10. Monitor regressions and keep an approved rollback image.

Never let runners self-update binaries or agents from mutable sources while picking up jobs. Version drift must be detected before a runner joins a pool.

## 44. Evidence and Audits to Retain

To prove isolation, store metadata and test results from authoritative sources:

- Runner ID, instance ID, pool/tier, and image digest.
- Attestation result, issuer, and policy revision.
- Job/run/attempt and workflow/source revisions.
- Workload identity subject, audience, and permission set (never token values).
- Workspace/cache namespaces and access-control references.
- Network policy revision and egress decision metadata.
- Provision/register/start/end/deregister/destroy events.
- Credential issue/revoke/expiry events.
- Negative test IDs, expected/actual outcomes, and evidence sources.
- Cleanup/volume dispositions and unresolved exceptions.
- Actors/approvers of runner pool/image/policy changes.

Job-printed logs can assist investigations but never replace scheduler, cloud provider, IAM, registry, or storage audits. Retain correlation IDs to link sources.

## 45. Required Deliverables

Teams completing this lab must submit:

1. **Runner architecture diagram:** trust tiers, pools, host/VM boundaries, networking, and storage.
2. **Lifecycle model:** state transitions from request to destroy, including error paths.
3. **Resource inventory:** workspaces, temp, caches, mounts, sockets, processes, networking, and identities.
4. **Permission matrix:** R0, R1, and R3 permissions by job/action/resource.
5. **Isolation test plan:** at least eight negative tests, expected results, and evidence.
6. **Cleanup evidence:** deregistration, credential revocation, volume/VM destruction, and final state.
7. **Threat register:** at least five risks, owners, controls, and residual risks.
8. **Remediation plan:** priorities, owners, due dates, and completion criteria.

Document assumptions and unknowns. If a test cannot run due to missing lab access or permissions, mark `NOT_RUN` with a rationale; never mark pass.

## 46. Grading Rubric

| Criterion | Weight | Pass Criteria |
|---|---:|---|
| Trust tiers and runner architecture | 20% | PR, protected build, and deployment separated by risk/privilege |
| Workspace/cache isolation | 20% | Namespaces/ACLs and negative tests across jobs/tiers |
| Identity/credential lifecycle | 15% | Job-scoped identities, explicit TTL/revocation, and audits |
| Host/network isolation | 15% | Mounts/sockets/capabilities/egress inventoried and controlled |
| Teardown and evidence | 15% | Destruction/cleanup verified via authoritative sources |
| Test quality and remediation | 15% | Expected results, evidence, owners, and residual risks defined |

Do not pass if PR runners can read release credentials, share writable workspaces with protected jobs, reach unneeded production endpoints, or get reused after cleanup failures.

## 47. Sample Threat Register

| Threat ID | Asset/Boundary | Scenario | Impact | Control | Evidence | Owner |
|---|---|---|---|---|---|---|
| RTH01 | Workspace | Job B reads leftover files from job A | Source/credential leakage | Separate workspaces, ephemeral VMs, ACLs | Negative tests and workspace IDs | Runner platform |
| RTH02 | Cache | PR writes cache restored by release | Build tampering | Namespace separation, producer verification | Cache audits/digests | Build platform |
| RTH03 | Runner identity | Registration token reused | Rogue runner | Short-lived tokens, attestation | Token issuance/revoke audits | CI platform |
| RTH04 | Host integration | Job accesses runtime socket | Host compromise | No socket mounts, capability restrictions | Runtime configs/tests | Platform security |
| RTH05 | Teardown | Credentials/volumes survive after job | Persistence/data exposure | Revocation, destruction, cleanup verification | IAM/storage events | Runner operations |
| RTH06 | Network | PR runner reaches metadata/private APIs | Credential theft/lateral movement | Egress allowlists, metadata protection | Firewall/DNS audits | Network security |

Populate residual risks and treatment statuses for your real environment. Never leave the threat register as a template without assigning accountable owners.

## 48. Sample Remediation Plan

| Priority | Gap | Change | Owner | Completion Evidence |
|---|---|---|---|---|
| P0 | PR and release share hosts/storage | Separate VM pools and workspace namespaces | Runner platform | Cross-tier access test denied |
| P0 | Credentials remain valid after cancel | Revoke leases tied to job lifecycle | Identity team | Revoke event after cancel test |
| P1 | Runner registration tokens long-lived | Short-lived pool-scoped tokens | CI platform | Token reuse test denied |
| P1 | PR runners have broad egress | Egress allowlists and metadata blocking | Network security | Canary endpoint test blocked |
| P2 | Cleanup lacks evidence | Add destroy/volume audit collector | Runner operations | Complete lifecycle manifest |

Prioritize by the ability to pivot from untrusted jobs into high privilege, data sensitivity, and persistence potential. Adjust owners and due dates for your organization.

## 49. Ephemeral Runner Design Checklist

Before putting a runner pool into service, confirm:

- [ ] Trust tiers and source/job classes are defined.
- [ ] Runner images are digest-pinned, scanned, and release-managed.
- [ ] Runner identity/attestation is verified before accepting jobs.
- [ ] Registration tokens are short-lived and never baked into images.
- [ ] PR and protected releases use appropriate separate pools/boundaries.
- [ ] Workspace, `HOME`, `TEMP`, log spools, and artifact staging are isolated per job.
- [ ] Caches have namespaces, producer scopes, and integrity validation.
- [ ] No host mounts, sockets, or privileged modes exist without approved need.
- [ ] Process/user namespaces and service accounts are appropriately separated.
- [ ] Egress, DNS, proxies, and metadata endpoints are controlled.
- [ ] Credentials are job-scoped, short-TTL, and have revocation paths.
- [ ] Runner lifecycles include teardown and destruction evidence.
- [ ] Schedulers enforce pool/tier, not labels alone.
- [ ] Error paths never return cleanup-failed runners to pools.

## 50. Operational and Testing Checklist

After deploying or updating runners, confirm:

- [ ] Job A and Job B cannot cross-read or cross-write workspaces.
- [ ] PRs cannot obtain release credentials or write to release registries.
- [ ] PR caches cannot be restored directly by protected builds.
- [ ] Temporary files and canary credentials are absent/unusable after jobs.
- [ ] Old runners cannot accept jobs after teardown.
- [ ] Egress to prohibited endpoints is blocked and audited.
- [ ] Host sockets/mounts/capabilities are verified via configuration reviews.
- [ ] Cleanup failures result in quarantine, never reuse.
- [ ] Credential revocation and storage destruction are verified via authoritative sources.
- [ ] Metrics/alerts catch stale runners, lingering active credentials, and tier mismatches.
- [ ] Runner image changes are canaried and isolation-tested.
- [ ] Exceptions have owners, expiries, and reviews.

## 51. Application Principles

Design runners according to source trust tier and job privileges. Separate PRs/forks from protected builds and deployments using scheduler policies, identities, networking, storage, and execution boundaries—never relying on runner labels alone. Give every job dedicated workspaces, `HOME`, `TEMP`, log spools, artifact staging, and credentials. Treat caches as trust boundaries requiring namespaces, producer lineage, and integrity checks. Inventory and restrict host mounts, runtime sockets, privileged modes, process namespaces, and metadata endpoints.

An ephemeral runner is finished only once the job stops, credentials are revoked/expired, the runner deregisters, ephemeral storage is destroyed or reset per verified guarantees, and teardown evidence is recorded. Whenever attestation, cleanup, or storage disposition is undetermined, quarantine the runner and assign no new jobs. Use negative tests with synthetic markers/credentials to prove jobs cannot cross-access workspaces, caches, identities, or networks. Tie test evidence, owners, and remediation to every trust boundary for ongoing re-evaluation after changes to runner images, schedulers, IAM, or runtimes.
